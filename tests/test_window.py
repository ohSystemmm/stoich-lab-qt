from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
import pytest  # noqa: E402

from stoich_lab.i18n.translations import Language  # noqa: E402
from stoich_lab.ui.main_window import StoichMainWindow  # noqa: E402
from stoich_lab.ui.models import SpeciesColumn  # noqa: E402


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _select_preset(win: StoichMainWindow, preset_id: str) -> None:
    idx = win.presetCombo.findData(preset_id)
    assert idx >= 0
    win.presetCombo.setCurrentIndex(idx)


def test_window_defaults_to_english_with_icon_and_presets(qapp: QApplication) -> None:
    win = StoichMainWindow()
    assert win.translator.language == Language.EN
    assert not win.windowIcon().isNull()
    assert win.tableModel.rowCount() == 2
    assert win.conservationBadge.text() == "MASS CONSERVED"
    assert "200.000 g" in win.kpiInputLabel.text()
    assert "200.000 g" in win.kpiOutputLabel.text()

    actions = win.menuBar().actions()
    assert len(actions) >= 2
    assert "File" in actions[0].text()
    assert "Settings" in actions[1].text()

    _select_preset(win, "methane_combustion")
    assert win.proxyModel.rowCount() == 4
    assert win.conservationBadge.text() == "MASS CONSERVED"
    assert "160.000 g" in win.kpiInputLabel.text()
    win.close()


def test_language_switcher_translates_ui_and_does_not_persist(qapp: QApplication) -> None:
    win = StoichMainWindow()
    win.langDeAction.trigger()

    assert win.translator.language == Language.DE
    assert win.fileMenu.title() == "&Datei"
    assert win.settingsMenu.title() == "&Einstellungen"
    assert win.conservationBadge.text() == "MASSE ERHALTEN"
    assert win.resetBtn.text() == "Zurücksetzen"
    assert "Spezies" in str(win.tableModel.headerData(SpeciesColumn.SYMBOL, Qt.Orientation.Horizontal))

    win.langEnAction.trigger()
    assert win.translator.language == Language.EN
    assert win.conservationBadge.text() == "MASS CONSERVED"
    win.close()

    win2 = StoichMainWindow()
    assert win2.translator.language == Language.EN
    assert win2.fileMenu.title() == "&File"
    win2.close()


def test_custom_reaction_equation_input(qapp: QApplication) -> None:
    win = StoichMainWindow()
    win.show()
    win.equationInput.setText("2 Al + 3 Cl2 -> 2 AlCl3")
    win.parseEquationBtn.click()

    assert win.tableModel.rowCount() == 3
    assert win.tableModel.index(0, SpeciesColumn.SYMBOL).data() == "Al"
    assert win.tableModel.index(1, SpeciesColumn.SYMBOL).data() == "Cl₂"
    assert win.tableModel.index(2, SpeciesColumn.SYMBOL).data() == "AlCl₃"
    assert win.conservationBadge.text() == "MASS CONSERVED"
    assert not win.feedbackBanner.isVisible()

    win.equationInput.setText("2 Unknownium -> Foo")
    win.parseEquationBtn.click()
    assert win.feedbackBanner.isVisible()
    assert "Unknownium" in win.feedbackBanner.text() or "Un" in win.feedbackBanner.text()
    win.close()


def test_table_sorting_and_filtering(qapp: QApplication) -> None:
    win = StoichMainWindow()
    _select_preset(win, "methane_combustion")

    win.speciesTable.sortByColumn(SpeciesColumn.INPUT_MASS, Qt.SortOrder.DescendingOrder)
    top_symbol = win.proxyModel.index(0, SpeciesColumn.SYMBOL).data(Qt.ItemDataRole.DisplayRole)
    assert top_symbol == "O₂"

    win.roleFilterCombo.setCurrentIndex(2)
    assert win.proxyModel.rowCount() == 2

    win.roleFilterCombo.setCurrentIndex(0)
    win.searchEdit.setText("CO₂")
    assert win.proxyModel.rowCount() == 1
    assert win.proxyModel.index(0, SpeciesColumn.SYMBOL).data() == "CO₂"
    win.close()


def test_inline_editing_and_invalid_input_feedback(qapp: QApplication) -> None:
    win = StoichMainWindow()
    win.show()
    _select_preset(win, "water_synthesis")

    idx_in = win.tableModel.index(0, SpeciesColumn.INPUT_MASS)
    assert win.tableModel.setData(idx_in, "20", Qt.ItemDataRole.EditRole)
    assert "84.000 g" in win.kpiInputLabel.text()
    assert not win.feedbackBanner.isVisible()

    assert win.tableModel.setData(idx_in, "-5", Qt.ItemDataRole.EditRole)
    assert win.feedbackBanner.isVisible()
    assert "negative" in win.feedbackBanner.text().lower()
    assert win.conservationBadge.text() == "INVALID INPUT"

    assert not win.tableModel.setData(idx_in, "abc", Qt.ItemDataRole.EditRole)
    assert "abc" in win.feedbackBanner.text()
    win.close()


def test_step_scrubber_and_add_remove_species(qapp: QApplication) -> None:
    win = StoichMainWindow()
    win.show()

    win.stepZeroBtn.click()
    assert win.stepSpin.value() == 0
    assert "Step 0 / 30" in win.equationLabel.text()
    assert "+0.000" in win.tableModel.index(0, SpeciesColumn.DELTA_MASS).data()

    win.stepEndBtn.click()
    assert win.stepSpin.value() == 30
    assert "Step 30 / 30" in win.equationLabel.text()

    initial_rows = win.tableModel.rowCount()
    win.addSpeciesBtn.click()
    assert win.tableModel.rowCount() == initial_rows + 1
    win.removeSpeciesBtn.click()
    assert win.tableModel.rowCount() == initial_rows
    win.close()