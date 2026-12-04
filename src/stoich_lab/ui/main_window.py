from __future__ import annotations

from copy import deepcopy
import csv
from pathlib import Path

from PySide6.QtCore import QModelIndex, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QSpinBox,
    QSplitter,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from stoich_lab.core.chemistry import ReactionParseError, parse_reaction_equation
from stoich_lab.core.simulation import (
    SimulationParams,
    SimulationResult,
    SpeciesRole,
    TranslatableMessage,
    get_presets,
    run_simulation,
)
from stoich_lab.i18n.translations import Language, Translator
from stoich_lab.ui.charts import MassComparisonChartWidget, ReactionTrajectoryWidget
from stoich_lab.ui.delegates import MassShareDelegate, RoleComboDelegate
from stoich_lab.ui.models import (
    SpeciesColumn,
    SpeciesSortFilterProxyModel,
    SpeciesTableModel,
)
from stoich_lab.ui.resources import load_app_icon
from stoich_lab.ui.styles import build_app_stylesheet


class StoichMainWindow(QMainWindow):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._translator = Translator(Language.EN)
        self.setWindowIcon(load_app_icon())
        self.resize(1380, 880)
        self.setMinimumSize(1020, 700)
        self.setStyleSheet(build_app_stylesheet())

        self._presets = get_presets()
        self._active_preset_id: str = next(iter(self._presets))
        self._params: SimulationParams = deepcopy(self._presets[self._active_preset_id])
        self._result: SimulationResult | None = None
        self._current_step: int = self._params.steps
        self._ephemeral_error: TranslatableMessage | None = None
        self._status_override: TranslatableMessage | None = None
        self._updating_controls = False

        self._play_timer = QTimer(self)
        self._play_timer.setInterval(80)
        self._play_timer.timeout.connect(self._advance_playback_step)

        self._build_menu()
        self._build_ui()
        self._populate_preset_combo()
        self._sync_controls_from_params()
        self._retranslate_ui()
        self._recompute_simulation(jump_to_end=True)

    @property
    def translator(self) -> Translator:
        return self._translator

    def _build_menu(self) -> None:
        self.fileMenu = self.menuBar().addMenu("")
        self.exportAction = QAction(self)
        self.exportAction.setShortcut(QKeySequence("Ctrl+S"))
        self.exportAction.triggered.connect(self._export_csv)
        self.fileMenu.addAction(self.exportAction)

        self.resetAction = QAction(self)
        self.resetAction.setShortcut(QKeySequence("Ctrl+R"))
        self.resetAction.triggered.connect(self._reset_preset)
        self.fileMenu.addAction(self.resetAction)

        self.fileMenu.addSeparator()
        self.quitAction = QAction(self)
        self.quitAction.setShortcut(QKeySequence("Ctrl+Q"))
        self.quitAction.triggered.connect(self.close)
        self.fileMenu.addAction(self.quitAction)

        self.settingsMenu = self.menuBar().addMenu("")
        self.languageMenu = self.settingsMenu.addMenu("")

        self.langGroup = QActionGroup(self)
        self.langGroup.setExclusive(True)

        self.langEnAction = QAction("English", self, checkable=True)
        self.langEnAction.setChecked(True)
        self.langEnAction.triggered.connect(lambda: self.set_language(Language.EN))
        self.langGroup.addAction(self.langEnAction)
        self.languageMenu.addAction(self.langEnAction)

        self.langDeAction = QAction("Deutsch", self, checkable=True)
        self.langDeAction.triggered.connect(lambda: self.set_language(Language.DE))
        self.langGroup.addAction(self.langDeAction)
        self.languageMenu.addAction(self.langDeAction)

    def _build_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(14, 12, 14, 10)
        root_layout.setSpacing(10)

        controls_frame = QFrame(self)
        controls_frame.setObjectName("cardFrame")
        controls_layout = QVBoxLayout(controls_frame)
        controls_layout.setContentsMargins(12, 10, 12, 10)
        controls_layout.setSpacing(8)

        row_params = QHBoxLayout()
        row_params.setSpacing(10)

        self.presetLabel = QLabel()
        row_params.addWidget(self.presetLabel)
        self.presetCombo = QComboBox()
        self.presetCombo.setMinimumWidth(260)
        self.presetCombo.currentIndexChanged.connect(self._on_preset_index_changed)
        row_params.addWidget(self.presetCombo)

        self.resetBtn = QPushButton()
        self.resetBtn.clicked.connect(self._reset_preset)
        row_params.addWidget(self.resetBtn)

        row_params.addSpacing(12)

        self.forwardRateLabel = QLabel()
        row_params.addWidget(self.forwardRateLabel)
        self.forwardRateSpin = QDoubleSpinBox()
        self.forwardRateSpin.setRange(0.0, 100.0)
        self.forwardRateSpin.setDecimals(1)
        self.forwardRateSpin.setSingleStep(5.0)
        self.forwardRateSpin.setMinimumWidth(112)
        self.forwardRateSpin.valueChanged.connect(self._on_rate_or_steps_changed)
        row_params.addWidget(self.forwardRateSpin)

        self.reverseRateLabel = QLabel()
        row_params.addWidget(self.reverseRateLabel)
        self.reverseRateSpin = QDoubleSpinBox()
        self.reverseRateSpin.setRange(0.0, 100.0)
        self.reverseRateSpin.setDecimals(1)
        self.reverseRateSpin.setSingleStep(5.0)
        self.reverseRateSpin.setMinimumWidth(112)
        self.reverseRateSpin.valueChanged.connect(self._on_rate_or_steps_changed)
        row_params.addWidget(self.reverseRateSpin)

        self.totalStepsLabel = QLabel()
        row_params.addWidget(self.totalStepsLabel)
        self.stepsSpin = QSpinBox()
        self.stepsSpin.setRange(1, 1000)
        self.stepsSpin.setMinimumWidth(104)
        self.stepsSpin.valueChanged.connect(self._on_rate_or_steps_changed)
        row_params.addWidget(self.stepsSpin)

        row_params.addStretch(1)
        controls_layout.addLayout(row_params)

        row_equation = QHBoxLayout()
        row_equation.setSpacing(10)

        self.equationInputLabel = QLabel()
        row_equation.addWidget(self.equationInputLabel)
        self.equationInput = QLineEdit()
        self.equationInput.setClearButtonEnabled(True)
        self.equationInput.returnPressed.connect(self._apply_custom_equation)
        row_equation.addWidget(self.equationInput, stretch=1)

        self.parseEquationBtn = QPushButton()
        self.parseEquationBtn.clicked.connect(self._apply_custom_equation)
        row_equation.addWidget(self.parseEquationBtn)

        controls_layout.addLayout(row_equation)

        row_scrubber = QHBoxLayout()
        row_scrubber.setSpacing(10)

        self.playBtn = QPushButton()
        self.playBtn.setObjectName("primaryButton")
        self.playBtn.setCheckable(True)
        self.playBtn.setMinimumWidth(88)
        self.playBtn.toggled.connect(self._on_play_toggled)
        row_scrubber.addWidget(self.playBtn)

        self.inspectStepLabel = QLabel()
        row_scrubber.addWidget(self.inspectStepLabel)
        self.stepSlider = QSlider(Qt.Orientation.Horizontal)
        self.stepSlider.setRange(0, self._params.steps)
        self.stepSlider.valueChanged.connect(self._on_step_changed)
        row_scrubber.addWidget(self.stepSlider, stretch=1)

        self.stepSpin = QSpinBox()
        self.stepSpin.setRange(0, self._params.steps)
        self.stepSpin.setMinimumWidth(78)
        self.stepSpin.valueChanged.connect(self._on_step_changed)
        row_scrubber.addWidget(self.stepSpin)

        self.stepZeroBtn = QPushButton()
        self.stepZeroBtn.clicked.connect(lambda: self._set_step(0))
        row_scrubber.addWidget(self.stepZeroBtn)

        self.stepEndBtn = QPushButton()
        self.stepEndBtn.clicked.connect(lambda: self._set_step(self._params.steps))
        row_scrubber.addWidget(self.stepEndBtn)

        controls_layout.addLayout(row_scrubber)
        root_layout.addWidget(controls_frame)

        banner_frame = QFrame(self)
        banner_frame.setObjectName("cardFrame")
        banner_layout = QHBoxLayout(banner_frame)
        banner_layout.setContentsMargins(14, 9, 14, 9)
        banner_layout.setSpacing(14)

        eq_col = QVBoxLayout()
        eq_col.setSpacing(2)
        self.equationLabel = QLabel()
        self.equationLabel.setStyleSheet("font-size: 15px; font-weight: 700; color: #0F172A;")
        self.limitingLabel = QLabel()
        self.limitingLabel.setStyleSheet("font-size: 12px; color: #475569;")
        eq_col.addWidget(self.equationLabel)
        eq_col.addWidget(self.limitingLabel)
        banner_layout.addLayout(eq_col, stretch=1)

        self.kpiInputLabel = QLabel()
        self.kpiOutputLabel = QLabel()
        self.kpiDeltaLabel = QLabel()
        for lbl in (self.kpiInputLabel, self.kpiOutputLabel, self.kpiDeltaLabel):
            lbl.setStyleSheet(
                "background-color: #F8FAFC; border: 1px solid #E2E8F0; "
                "border-radius: 6px; padding: 5px 10px; font-weight: 600; color: #1E293B;"
            )
            banner_layout.addWidget(lbl)

        self.conservationBadge = QLabel()
        self.conservationBadge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.conservationBadge.setMinimumWidth(175)
        banner_layout.addWidget(self.conservationBadge)

        root_layout.addWidget(banner_frame)

        self.feedbackBanner = QLabel()
        self.feedbackBanner.setWordWrap(True)
        self.feedbackBanner.setVisible(False)
        root_layout.addWidget(self.feedbackBanner)

        splitter = QSplitter(Qt.Orientation.Vertical, self)
        splitter.setHandleWidth(8)

        top_widget = QWidget()
        top_layout = QVBoxLayout(top_widget)
        top_layout.setContentsMargins(0, 0, 0, 4)
        top_layout.setSpacing(8)

        table_toolbar = QHBoxLayout()
        table_toolbar.setSpacing(8)

        self.searchEdit = QLineEdit()
        self.searchEdit.setClearButtonEnabled(True)
        self.searchEdit.textChanged.connect(self._on_filter_changed)
        table_toolbar.addWidget(self.searchEdit, stretch=1)

        self.roleFilterCombo = QComboBox()
        self.roleFilterCombo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.roleFilterCombo.setMinimumWidth(108)
        self.roleFilterCombo.addItem("", "All")
        self.roleFilterCombo.addItem("", SpeciesRole.REACTANT.value)
        self.roleFilterCombo.addItem("", SpeciesRole.PRODUCT.value)
        self.roleFilterCombo.currentIndexChanged.connect(self._on_filter_changed)
        table_toolbar.addWidget(self.roleFilterCombo)

        self.addSpeciesBtn = QPushButton()
        self.addSpeciesBtn.clicked.connect(self._add_species)
        table_toolbar.addWidget(self.addSpeciesBtn)

        self.removeSpeciesBtn = QPushButton()
        self.removeSpeciesBtn.clicked.connect(self._remove_selected_species)
        table_toolbar.addWidget(self.removeSpeciesBtn)

        self.resetSortBtn = QPushButton()
        self.resetSortBtn.clicked.connect(self._reset_table_sort)
        table_toolbar.addWidget(self.resetSortBtn)

        self.exportCsvBtn = QPushButton()
        self.exportCsvBtn.clicked.connect(self._export_csv)
        table_toolbar.addWidget(self.exportCsvBtn)

        top_layout.addLayout(table_toolbar)

        self.tableModel = SpeciesTableModel(self._params, self._translator, self)
        self.tableModel.parametersChanged.connect(self._on_table_parameters_changed)
        self.tableModel.parseErrorOccurred.connect(self._on_parse_error)

        self.proxyModel = SpeciesSortFilterProxyModel(self._translator, self)
        self.proxyModel.setSourceModel(self.tableModel)

        self.speciesTable = QTableView(self)
        self.speciesTable.setModel(self.proxyModel)
        self.speciesTable.setSortingEnabled(True)
        self.speciesTable.sortByColumn(-1, Qt.SortOrder.AscendingOrder)
        self.speciesTable.setAlternatingRowColors(True)
        self.speciesTable.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.speciesTable.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.speciesTable.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked
            | QAbstractItemView.EditTrigger.EditKeyPressed
            | QAbstractItemView.EditTrigger.SelectedClicked
        )
        self.speciesTable.verticalHeader().setDefaultSectionSize(32)
        self.speciesTable.horizontalHeader().setStretchLastSection(True)
        self.speciesTable.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)

        self._roleDelegate = RoleComboDelegate(self._translator, self.speciesTable)
        self._shareDelegate = MassShareDelegate(self.speciesTable)
        self.speciesTable.setItemDelegateForColumn(SpeciesColumn.ROLE, self._roleDelegate)
        self.speciesTable.setItemDelegateForColumn(SpeciesColumn.MASS_SHARE, self._shareDelegate)
        self.speciesTable.selectionModel().currentRowChanged.connect(self._on_selected_row_changed)

        top_layout.addWidget(self.speciesTable, stretch=1)

        self.hintLabel = QLabel()
        self.hintLabel.setStyleSheet("font-size: 11px; color: #64748B;")
        top_layout.addWidget(self.hintLabel)

        totals_bar = QFrame(self)
        totals_bar.setObjectName("totalsBar")
        totals_layout = QHBoxLayout(totals_bar)
        totals_layout.setContentsMargins(12, 8, 12, 8)
        totals_layout.setSpacing(20)

        self.totalInputSummary = QLabel()
        self.totalOutputSummary = QLabel()
        self.totalDeltaSummary = QLabel()
        self.stoichBalanceSummary = QLabel()
        for lbl in (
            self.totalInputSummary,
            self.totalOutputSummary,
            self.totalDeltaSummary,
            self.stoichBalanceSummary,
        ):
            lbl.setStyleSheet("font-weight: 600; color: #1E293B; font-size: 12px;")
            totals_layout.addWidget(lbl)
        totals_layout.addStretch(1)

        top_layout.addWidget(totals_bar)
        splitter.addWidget(top_widget)

        bottom_splitter = QSplitter(Qt.Orientation.Horizontal, self)
        bottom_splitter.setHandleWidth(8)

        self.trajectoryChart = ReactionTrajectoryWidget(self._translator, self)
        self.trajectoryChart.stepSelected.connect(self._set_step)
        bottom_splitter.addWidget(self.trajectoryChart)

        self.comparisonChart = MassComparisonChartWidget(self._translator, self)
        bottom_splitter.addWidget(self.comparisonChart)

        self.inspectorGroup = QGroupBox(self)
        inspector_grid = QGridLayout(self.inspectorGroup)
        inspector_grid.setHorizontalSpacing(12)
        inspector_grid.setVerticalSpacing(8)

        self.inspTitle = QLabel()
        self.inspTitle.setStyleSheet("font-size: 13px; font-weight: 700; color: #0F172A;")
        self.inspTitle.setWordWrap(True)
        self.inspRatio = QLabel()
        self.inspMass = QLabel()
        self.inspMoles = QLabel()
        self.inspDelta = QLabel()
        self.inspDelta.setWordWrap(True)
        self.inspStatus = QLabel()

        inspector_grid.addWidget(self.inspTitle, 0, 0, 1, 2)
        inspector_grid.addWidget(self.inspRatio, 1, 0, 1, 2)
        inspector_grid.addWidget(self.inspStatus, 2, 0, 1, 2)
        inspector_grid.addWidget(self.inspMass, 3, 0, 1, 2)
        inspector_grid.addWidget(self.inspMoles, 4, 0, 1, 2)
        inspector_grid.addWidget(self.inspDelta, 5, 0, 1, 2)
        inspector_grid.setRowStretch(6, 1)
        bottom_splitter.addWidget(self.inspectorGroup)
        bottom_splitter.setSizes([520, 440, 360])

        splitter.addWidget(bottom_splitter)
        splitter.setSizes([340, 340])
        root_layout.addWidget(splitter, stretch=1)

        self._resize_table_columns()

    def _populate_preset_combo(self) -> None:
        self._updating_controls = True
        try:
            self.presetCombo.clear()
            for preset_id in self._presets:
                self.presetCombo.addItem(self._translator.tr(f"preset_{preset_id}"), preset_id)
            self.presetCombo.addItem(self._translator.tr("preset_custom"), "custom")
            idx = self.presetCombo.findData(self._active_preset_id)
            if idx >= 0:
                self.presetCombo.setCurrentIndex(idx)
        finally:
            self._updating_controls = False

    def set_language(self, language: Language) -> None:
        if self._translator.language == language:
            return
        self._translator.set_language(language)
        self.langEnAction.setChecked(language == Language.EN)
        self.langDeAction.setChecked(language == Language.DE)
        self._retranslate_ui()

    def _retranslate_ui(self) -> None:
        tr = self._translator.tr
        self.setWindowTitle(tr("window_title"))

        self.fileMenu.setTitle(tr("menu_file"))
        self.exportAction.setText(tr("action_export_csv"))
        self.resetAction.setText(tr("action_reset_preset"))
        self.quitAction.setText(tr("action_quit"))
        self.settingsMenu.setTitle(tr("menu_settings"))
        self.languageMenu.setTitle(tr("menu_language"))
        self.langEnAction.setText(tr("lang_english"))
        self.langDeAction.setText(tr("lang_german"))

        self.presetLabel.setText(tr("label_preset"))
        for i in range(self.presetCombo.count()):
            pid = self.presetCombo.itemData(i)
            self.presetCombo.setItemText(i, tr(f"preset_{pid}"))

        self.resetBtn.setText(tr("btn_reset"))
        self.resetBtn.setToolTip(tr("tip_reset"))
        self.forwardRateLabel.setText(tr("label_forward_rate"))
        self.forwardRateSpin.setToolTip(tr("tip_forward_rate"))
        self.forwardRateSpin.setSuffix(tr("suffix_pct_step"))
        self.reverseRateLabel.setText(tr("label_reverse_rate"))
        self.reverseRateSpin.setToolTip(tr("tip_reverse_rate"))
        self.reverseRateSpin.setSuffix(tr("suffix_pct_step"))
        self.totalStepsLabel.setText(tr("label_total_steps"))
        self.stepsSpin.setSuffix(tr("suffix_steps"))

        self.equationInputLabel.setText(tr("label_equation_input"))
        self.equationInput.setPlaceholderText(tr("placeholder_equation"))
        self.equationInput.setToolTip(tr("tip_equation"))
        self.parseEquationBtn.setText(tr("btn_parse_equation"))

        self.playBtn.setText(tr("btn_pause") if self.playBtn.isChecked() else tr("btn_play"))
        self.inspectStepLabel.setText(tr("label_inspect_step"))
        self.stepZeroBtn.setText(tr("btn_step_zero"))
        self.stepZeroBtn.setToolTip(tr("tip_step_zero"))
        self.stepEndBtn.setText(tr("btn_step_final"))
        self.stepEndBtn.setToolTip(tr("tip_step_final"))

        self.searchEdit.setPlaceholderText(tr("placeholder_filter"))
        self.roleFilterCombo.setItemText(0, tr("filter_all"))
        self.roleFilterCombo.setItemText(1, tr("filter_reactant"))
        self.roleFilterCombo.setItemText(2, tr("filter_product"))
        self.addSpeciesBtn.setText(tr("btn_add_species"))
        self.removeSpeciesBtn.setText(tr("btn_remove_species"))
        self.resetSortBtn.setText(tr("btn_natural_order"))
        self.resetSortBtn.setToolTip(tr("tip_natural_order"))
        self.exportCsvBtn.setText(tr("btn_export_csv"))
        self.hintLabel.setText(tr("hint_table"))
        self.inspectorGroup.setTitle(tr("insp_group"))

        self.tableModel.refresh_translations()
        self._refresh_step_displays()
        self._update_feedback_banner()
        self.trajectoryChart.update()
        self.comparisonChart.update()

    def _resize_table_columns(self) -> None:
        widths = {
            SpeciesColumn.SYMBOL: 88,
            SpeciesColumn.ROLE: 98,
            SpeciesColumn.STOICH_COEFF: 88,
            SpeciesColumn.STOICH_RATIO: 112,
            SpeciesColumn.MOLAR_MASS: 140,
            SpeciesColumn.INPUT_MASS: 138,
            SpeciesColumn.OUTPUT_MASS: 138,
            SpeciesColumn.DELTA_MASS: 108,
            SpeciesColumn.OUTPUT_MOLES: 115,
            SpeciesColumn.MASS_SHARE: 125,
        }
        for col, width in widths.items():
            self.speciesTable.setColumnWidth(col, width)

    def _sync_controls_from_params(self) -> None:
        self._updating_controls = True
        try:
            self.forwardRateSpin.setValue(self._params.forward_rate_pct)
            self.reverseRateSpin.setValue(self._params.reverse_rate_pct)
            self.stepsSpin.setValue(self._params.steps)
            self.stepSlider.setRange(0, self._params.steps)
            self.stepSpin.setRange(0, self._params.steps)
        finally:
            self._updating_controls = False

    def _on_preset_index_changed(self, idx: int) -> None:
        if self._updating_controls or idx < 0:
            return
        preset_id = self.presetCombo.itemData(idx)
        if preset_id not in self._presets:
            return
        self._load_preset(preset_id)

    def _load_preset(self, preset_id: str) -> None:
        self.playBtn.setChecked(False)
        self._active_preset_id = preset_id
        self._params = deepcopy(self._presets[preset_id])
        self._ephemeral_error = None
        self._status_override = None
        self._sync_controls_from_params()
        self._recompute_simulation(jump_to_end=True)

    def _reset_preset(self) -> None:
        preset_id = self._active_preset_id if self._active_preset_id in self._presets else next(iter(self._presets))
        self._updating_controls = True
        try:
            idx = self.presetCombo.findData(preset_id)
            if idx >= 0:
                self.presetCombo.setCurrentIndex(idx)
        finally:
            self._updating_controls = False
        self._load_preset(preset_id)

    def _apply_custom_equation(self) -> None:
        raw_eq = self.equationInput.text().strip()
        try:
            parsed_params = parse_reaction_equation(raw_eq)
        except ReactionParseError as exc:
            self._ephemeral_error = TranslatableMessage(exc.key, **exc.kwargs)
            self._update_feedback_banner()
            self.statusBar().showMessage(self._translator.tr_msg(self._ephemeral_error), 5000)
            return

        self.playBtn.setChecked(False)
        self._active_preset_id = "custom"
        self._params = parsed_params
        self._ephemeral_error = None

        self._updating_controls = True
        try:
            custom_idx = self.presetCombo.findData("custom")
            if custom_idx >= 0:
                self.presetCombo.setCurrentIndex(custom_idx)
        finally:
            self._updating_controls = False

        self._sync_controls_from_params()
        self._recompute_simulation(jump_to_end=True)

        if self._result and self._result.step_summaries:
            eq_str = self._result.step_summaries[-1].reaction_equation
            self._status_override = TranslatableMessage("msg_parsed_equation", eq=eq_str)
            self.statusBar().showMessage(self._translator.tr_msg(self._status_override), 5000)

    def _on_rate_or_steps_changed(self) -> None:
        if self._updating_controls:
            return
        self._params.forward_rate_pct = self.forwardRateSpin.value()
        self._params.reverse_rate_pct = self.reverseRateSpin.value()
        new_steps = self.stepsSpin.value()
        was_at_end = self._current_step >= self._params.steps
        self._params.steps = new_steps

        self._updating_controls = True
        try:
            self.stepSlider.setRange(0, new_steps)
            self.stepSpin.setRange(0, new_steps)
        finally:
            self._updating_controls = False

        self._recompute_simulation(jump_to_end=was_at_end)

    def _on_table_parameters_changed(self) -> None:
        self._ephemeral_error = None
        self._status_override = None
        self._recompute_simulation(jump_to_end=False)

    def _on_parse_error(self, message: object) -> None:
        if isinstance(message, TranslatableMessage):
            self._ephemeral_error = message
            self._update_feedback_banner()
            self.statusBar().showMessage(self._translator.tr_msg(message), 5000)

    def _on_filter_changed(self) -> None:
        role_data = self.roleFilterCombo.currentData()
        role_val = str(role_data) if role_data else "All"
        self.proxyModel.set_role_filter(role_val)
        self.proxyModel.set_search_text(self.searchEdit.text())
        self._refresh_inspector()

    def _reset_table_sort(self) -> None:
        self.speciesTable.sortByColumn(-1, Qt.SortOrder.AscendingOrder)

    def _add_species(self) -> None:
        row = self.tableModel.add_species()
        proxy_idx = self.proxyModel.mapFromSource(self.tableModel.index(row, SpeciesColumn.SYMBOL))
        if proxy_idx.isValid():
            self.speciesTable.selectRow(proxy_idx.row())

    def _remove_selected_species(self) -> None:
        if self.tableModel.rowCount() <= 2:
            QMessageBox.information(
                self,
                self._translator.tr("dlg_min_species_title"),
                self._translator.tr("dlg_min_species_body"),
            )
            return
        current = self.speciesTable.currentIndex()
        if not current.isValid():
            return
        source_row = self.proxyModel.mapToSource(current).row()
        self.tableModel.remove_species(source_row)

    def _on_play_toggled(self, playing: bool) -> None:
        if playing:
            if self._current_step >= self._params.steps:
                self._set_step(0)
            self.playBtn.setText(self._translator.tr("btn_pause"))
            self._play_timer.start()
        else:
            self._play_timer.stop()
            self.playBtn.setText(self._translator.tr("btn_play"))

    def _advance_playback_step(self) -> None:
        if self._current_step < self._params.steps:
            self._set_step(self._current_step + 1)
        else:
            self.playBtn.setChecked(False)

    def _on_step_changed(self, step: int) -> None:
        if self._updating_controls:
            return
        self._set_step(step)

    def _set_step(self, step: int) -> None:
        clamped = max(0, min(self._params.steps, step))
        self._current_step = clamped
        self._updating_controls = True
        try:
            self.stepSlider.setValue(clamped)
            self.stepSpin.setValue(clamped)
        finally:
            self._updating_controls = False

        self.tableModel.set_step_index(clamped)
        self.trajectoryChart.set_current_step(clamped)
        self._refresh_step_displays()

    def _recompute_simulation(self, jump_to_end: bool) -> None:
        self._result = run_simulation(self._params)
        if jump_to_end:
            self._current_step = self._params.steps
        else:
            self._current_step = min(self._current_step, self._params.steps)

        self._updating_controls = True
        try:
            self.stepSlider.setValue(self._current_step)
            self.stepSpin.setValue(self._current_step)
        finally:
            self._updating_controls = False

        self.tableModel.set_simulation_state(self._params, self._result, self._current_step)
        self.trajectoryChart.set_data(self._result, self._current_step)
        self._refresh_step_displays()
        self._update_feedback_banner()

        if not self.speciesTable.currentIndex().isValid() and self.proxyModel.rowCount() > 0:
            self.speciesTable.selectRow(0)

    def _refresh_step_displays(self) -> None:
        tr = self._translator.tr
        if self._result is None or not self._result.is_valid or not self._result.step_summaries:
            self.equationLabel.setText(tr("eq_invalid"))
            self.limitingLabel.setText(tr("limiting_fmt", val="—"))
            self.kpiInputLabel.setText(tr("kpi_input_empty"))
            self.kpiOutputLabel.setText(tr("kpi_output_empty"))
            self.kpiDeltaLabel.setText(tr("kpi_delta_empty"))
            self.totalInputSummary.setText(tr("total_in_empty"))
            self.totalOutputSummary.setText(tr("total_out_empty"))
            self.totalDeltaSummary.setText(tr("total_delta_empty"))
            self.stoichBalanceSummary.setText(tr("stoich_balance_empty"))
            self._set_badge(tr("badge_invalid"), "#FEE2E2", "#B91C1C", "#FCA5A5")
            self.comparisonChart.clear()
            self._refresh_inspector()
            return

        clamped = min(self._current_step, len(self._result.step_summaries) - 1)
        summary = self._result.step_summaries[clamped]
        states = self._result.step_states[clamped]

        self.equationLabel.setText(
            tr("eq_step_fmt", eq=summary.reaction_equation, step=summary.step_index, total=summary.total_steps)
        )
        if summary.is_limiting_stoichiometric:
            lim_text = tr("limiting_stoich")
        elif summary.limiting_reactant:
            lim_text = summary.limiting_reactant
        else:
            lim_text = "—"
        self.limitingLabel.setText(tr("limiting_fmt", val=lim_text))

        self.kpiInputLabel.setText(tr("kpi_input_fmt", val=summary.total_input_mass))
        self.kpiOutputLabel.setText(tr("kpi_output_fmt", val=summary.total_output_mass))
        self.kpiDeltaLabel.setText(tr("kpi_delta_fmt", val=summary.mass_residual, pct=summary.mass_residual_pct))

        self.totalInputSummary.setText(tr("total_in_fmt", val=summary.total_input_mass))
        self.totalOutputSummary.setText(tr("total_out_fmt", val=summary.total_output_mass))
        self.totalDeltaSummary.setText(
            tr("total_delta_fmt", val=summary.mass_residual, pct=summary.mass_residual_pct)
        )
        self.stoichBalanceSummary.setText(
            tr("stoich_balance_fmt", r=summary.reactant_stoich_mass, p=summary.product_stoich_mass)
        )

        if summary.is_mass_conserved and summary.is_equation_balanced:
            self._set_badge(tr("badge_conserved"), "#DCFCE7", "#166534", "#86EFAC")
        elif not summary.is_equation_balanced:
            self._set_badge(tr("badge_stoich_imbalance"), "#FEF3C7", "#92400E", "#FCD34D")
        else:
            self._set_badge(tr("badge_mass_imbalance"), "#FEE2E2", "#B91C1C", "#FCA5A5")

        self.comparisonChart.set_step_data(
            states,
            summary.total_input_mass,
            summary.total_output_mass,
            summary.is_mass_conserved,
        )
        self._refresh_inspector()

        if self._status_override is not None:
            self.statusBar().showMessage(self._translator.tr_msg(self._status_override))
        else:
            self.statusBar().showMessage(self._translator.tr_msg(summary.status_message))

    def _set_badge(self, text: str, bg: str, fg: str, border: str) -> None:
        self.conservationBadge.setText(text)
        self.conservationBadge.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: 1px solid {border}; "
            "border-radius: 6px; padding: 6px 12px; font-weight: 700; font-size: 12px;"
        )

    def _update_feedback_banner(self) -> None:
        tr = self._translator.tr
        tr_msg = self._translator.tr_msg
        messages: list[str] = []
        is_error = False

        if self._ephemeral_error is not None:
            messages.append(tr("prefix_input_error", msg=tr_msg(self._ephemeral_error)))
            is_error = True

        if self._result is not None:
            if self._result.validation_errors:
                is_error = True
                messages.extend(tr("prefix_error", msg=tr_msg(err)) for err in self._result.validation_errors)
            elif self._result.validation_warnings:
                messages.extend(tr("prefix_warning", msg=tr_msg(warn)) for warn in self._result.validation_warnings)

        if not messages:
            self.feedbackBanner.setVisible(False)
            return

        self.feedbackBanner.setText("  |  ".join(messages))
        if is_error:
            self.feedbackBanner.setStyleSheet(
                "background-color: #FEF2F2; color: #991B1B; border: 1px solid #FCA5A5; "
                "border-radius: 6px; padding: 7px 12px; font-weight: 600;"
            )
        else:
            self.feedbackBanner.setStyleSheet(
                "background-color: #FFFBEB; color: #92400E; border: 1px solid #FCD34D; "
                "border-radius: 6px; padding: 7px 12px; font-weight: 600;"
            )
        self.feedbackBanner.setVisible(True)

    def _on_selected_row_changed(self, current: QModelIndex, _previous: QModelIndex) -> None:
        self._refresh_inspector()

    def _refresh_inspector(self) -> None:
        tr = self._translator.tr
        current = self.speciesTable.currentIndex()
        if not current.isValid():
            self.inspTitle.setText(tr("insp_select_prompt"))
            self.inspRatio.setText(tr("insp_ratio_empty"))
            self.inspMass.setText(tr("insp_mass_empty"))
            self.inspMoles.setText(tr("insp_moles_empty"))
            self.inspDelta.setText(tr("insp_delta_empty"))
            self.inspStatus.setText(tr("insp_status_empty"))
            return

        source_row = self.proxyModel.mapToSource(current).row()
        if not (0 <= source_row < len(self._params.species)):
            return

        sp = self._params.species[source_row]
        state = self.tableModel.species_state(source_row)
        role_label = self._translator.tr_role(sp.role)
        self.inspTitle.setText(f"{sp.symbol} — {sp.name} ({role_label})")

        if state is None:
            self.inspRatio.setText(tr("insp_coeff_only", coeff=f"{sp.stoich_coeff:g}"))
            self.inspMass.setText(tr("insp_input_mass_only", in_m=sp.input_mass))
            self.inspMoles.setText(tr("insp_moles_empty"))
            self.inspDelta.setText(tr("insp_delta_empty"))
            self.inspStatus.setText(tr("insp_invalid_status"))
            return

        self.inspRatio.setText(tr("insp_ratio_fmt", coeff=f"{state.stoich_coeff:g}", ratio=state.stoich_ratio))
        self.inspMass.setText(tr("insp_mass_fmt", in_m=state.input_mass, out_m=state.output_mass))
        self.inspMoles.setText(tr("insp_moles_fmt", in_mol=state.input_moles, out_mol=state.output_moles))
        self.inspDelta.setText(
            tr("insp_delta_fmt", delta=state.delta_mass, share=state.mass_fraction_pct, mm=state.molar_mass)
        )
        self.inspStatus.setText(tr("insp_status_fmt", status=self._translator.tr_status(state.status_code)))

    def _export_csv(self) -> None:
        tr = self._translator.tr
        if self._result is None or not self._result.is_valid:
            QMessageBox.warning(self, tr("dlg_cannot_export_title"), tr("dlg_cannot_export_body"))
            return

        path_str, _ = QFileDialog.getSaveFileName(
            self,
            tr("dlg_export_title"),
            str(Path.home() / "stoichiometry_mass_balance.csv"),
            "CSV Files (*.csv)",
        )
        if not path_str:
            return

        clamped = min(self._current_step, len(self._result.step_states) - 1)
        states = self._result.step_states[clamped]
        summary = self._result.step_summaries[clamped]

        with open(path_str, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                [
                    "Symbol",
                    "Name",
                    "Role",
                    "Stoich_Coeff",
                    "Stoich_Ratio",
                    "Molar_Mass_g_per_mol",
                    "Input_Mass_g",
                    "Output_Mass_g",
                    "Delta_Mass_g",
                    "Input_Moles_mol",
                    "Output_Moles_mol",
                    "Mass_Share_pct",
                    "Status",
                ]
            )
            for s in states:
                writer.writerow(
                    [
                        s.symbol,
                        s.name,
                        self._translator.tr_role(s.role),
                        f"{s.stoich_coeff:.4f}",
                        f"{s.stoich_ratio:.4f}",
                        f"{s.molar_mass:.4f}",
                        f"{s.input_mass:.4f}",
                        f"{s.output_mass:.4f}",
                        f"{s.delta_mass:.4f}",
                        f"{s.input_moles:.6f}",
                        f"{s.output_moles:.6f}",
                        f"{s.mass_fraction_pct:.2f}",
                        self._translator.tr_status(s.status_code),
                    ]
                )
            writer.writerow([])
            writer.writerow(["Step", summary.step_index, "Total_Steps", summary.total_steps])
            writer.writerow(["Total_Input_Mass_g", f"{summary.total_input_mass:.4f}"])
            writer.writerow(["Total_Output_Mass_g", f"{summary.total_output_mass:.4f}"])
            writer.writerow(["Mass_Residual_g", f"{summary.mass_residual:.6f}"])
            writer.writerow(["Mass_Conserved", summary.is_mass_conserved])

        self.statusBar().showMessage(tr("msg_exported", path=path_str), 5000)