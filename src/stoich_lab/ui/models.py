from __future__ import annotations

from dataclasses import replace
from enum import IntEnum
import math
from typing import Any

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QPersistentModelIndex,
    QSortFilterProxyModel,
    Qt,
    Signal,
)
from PySide6.QtGui import QBrush, QColor, QFont

from stoich_lab.core.simulation import (
    SimulationParams,
    SimulationResult,
    SpeciesRole,
    SpeciesSpec,
    SpeciesStatusCode,
    SpeciesStepState,
    TranslatableMessage,
)
from stoich_lab.i18n.translations import Translator


class SpeciesColumn(IntEnum):
    SYMBOL = 0
    ROLE = 1
    STOICH_COEFF = 2
    STOICH_RATIO = 3
    MOLAR_MASS = 4
    INPUT_MASS = 5
    OUTPUT_MASS = 6
    DELTA_MASS = 7
    OUTPUT_MOLES = 8
    MASS_SHARE = 9
    STATUS = 10


COLUMN_KEYS: tuple[str, ...] = (
    "col_symbol",
    "col_role",
    "col_stoich_coeff",
    "col_stoich_ratio",
    "col_molar_mass",
    "col_input_mass",
    "col_output_mass",
    "col_delta_mass",
    "col_output_moles",
    "col_mass_share",
    "col_status",
)

COLUMN_TOOLTIP_KEYS: tuple[str, ...] = (
    "tip_col_symbol",
    "tip_col_role",
    "tip_col_stoich_coeff",
    "tip_col_stoich_ratio",
    "tip_col_molar_mass",
    "tip_col_input_mass",
    "tip_col_output_mass",
    "tip_col_delta_mass",
    "tip_col_output_moles",
    "tip_col_mass_share",
    "tip_col_status",
)

EDITABLE_COLUMNS: frozenset[int] = frozenset(
    {
        SpeciesColumn.SYMBOL,
        SpeciesColumn.ROLE,
        SpeciesColumn.STOICH_COEFF,
        SpeciesColumn.MOLAR_MASS,
        SpeciesColumn.INPUT_MASS,
    }
)


class SpeciesTableModel(QAbstractTableModel):
    parametersChanged = Signal()
    parseErrorOccurred = Signal(object)

    def __init__(self, params: SimulationParams, translator: Translator, parent: Any = None) -> None:
        super().__init__(parent)
        self._params = params
        self._translator = translator
        self._result: SimulationResult | None = None
        self._step_index = 0

    @property
    def params(self) -> SimulationParams:
        return self._params

    def refresh_translations(self) -> None:
        self.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, self.columnCount() - 1)
        if self.rowCount() > 0:
            self.dataChanged.emit(
                self.index(0, 0),
                self.index(self.rowCount() - 1, self.columnCount() - 1),
            )

    def set_simulation_state(
        self,
        params: SimulationParams,
        result: SimulationResult | None,
        step_index: int,
    ) -> None:
        same_count = len(params.species) == len(self._params.species)
        self._params = params
        self._result = result
        self._step_index = max(0, step_index)

        if same_count and self.rowCount() > 0:
            top_left = self.index(0, 0)
            bottom_right = self.index(self.rowCount() - 1, self.columnCount() - 1)
            self.dataChanged.emit(top_left, bottom_right)
        else:
            self.beginResetModel()
            self.endResetModel()

    def set_step_index(self, step_index: int) -> None:
        self._step_index = max(0, step_index)
        if self.rowCount() > 0:
            top_left = self.index(0, SpeciesColumn.OUTPUT_MASS)
            bottom_right = self.index(self.rowCount() - 1, SpeciesColumn.STATUS)
            self.dataChanged.emit(top_left, bottom_right)

    def add_species(self) -> int:
        existing = {sp.symbol.lower() for sp in self._params.species}
        idx = len(self._params.species) + 1
        symbol = f"X{idx}"
        while symbol.lower() in existing:
            idx += 1
            symbol = f"X{idx}"

        new_row = len(self._params.species)
        self.beginInsertRows(QModelIndex(), new_row, new_row)
        self._params.species.append(
            SpeciesSpec(
                symbol=symbol,
                name=symbol,
                role=SpeciesRole.PRODUCT,
                stoich_coeff=1.0,
                molar_mass=18.0,
                input_mass=0.0,
            )
        )
        self.endInsertRows()
        self.parametersChanged.emit()
        return new_row

    def remove_species(self, row: int) -> bool:
        if not (0 <= row < len(self._params.species)):
            return False
        self.beginRemoveRows(QModelIndex(), row, row)
        self._params.species.pop(row)
        self.endRemoveRows()
        self.parametersChanged.emit()
        return True

    def rowCount(self, parent: QModelIndex | QPersistentModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self._params.species)

    def columnCount(self, parent: QModelIndex | QPersistentModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(COLUMN_KEYS)

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        if orientation == Qt.Orientation.Horizontal and 0 <= section < len(COLUMN_KEYS):
            if role == Qt.ItemDataRole.DisplayRole:
                title = self._translator.tr(COLUMN_KEYS[section])
                suffix = " ✎" if section in EDITABLE_COLUMNS else ""
                return f"{title}{suffix}"
            if role == Qt.ItemDataRole.ToolTipRole:
                return self._translator.tr(COLUMN_TOOLTIP_KEYS[section])
        elif orientation == Qt.Orientation.Vertical and role == Qt.ItemDataRole.DisplayRole:
            return str(section + 1)
        return None

    def flags(self, index: QModelIndex | QPersistentModelIndex) -> Qt.ItemFlag:
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        base = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        if index.column() in EDITABLE_COLUMNS:
            return base | Qt.ItemFlag.ItemIsEditable
        return base

    def _state_for_row(self, row: int) -> SpeciesStepState | None:
        if self._result is None or not self._result.is_valid:
            return None
        if not self._result.step_states:
            return None
        clamped = min(self._step_index, len(self._result.step_states) - 1)
        states = self._result.step_states[clamped]
        if 0 <= row < len(states):
            return states[row]
        return None

    def _is_cell_invalid(self, row: int, col: int) -> str | None:
        sp = self._params.species[row]
        sym = sp.symbol.strip()
        label = sym if sym else f"#{row + 1}"
        if col == SpeciesColumn.SYMBOL:
            if not sym:
                return self._translator.tr("err_empty_symbol", row=row + 1)
            dupes = sum(1 for other in self._params.species if other.symbol.strip().lower() == sym.lower())
            if dupes > 1:
                return self._translator.tr("err_duplicate_symbol", row=row + 1, symbol=sym)
        elif col == SpeciesColumn.STOICH_COEFF:
            if not math.isfinite(sp.stoich_coeff) or sp.stoich_coeff <= 0.0:
                return self._translator.tr("err_invalid_coeff", symbol=label)
        elif col == SpeciesColumn.MOLAR_MASS:
            if not math.isfinite(sp.molar_mass) or sp.molar_mass <= 0.0:
                return self._translator.tr("err_invalid_molar_mass", symbol=label)
        elif col == SpeciesColumn.INPUT_MASS:
            if not math.isfinite(sp.input_mass) or sp.input_mass < 0.0:
                return self._translator.tr("err_negative_mass", symbol=label)
        return None

    def species_state(self, row: int) -> SpeciesStepState | None:
        return self._state_for_row(row)

    def data(self, index: QModelIndex | QPersistentModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid():
            return None
        row = index.row()
        col = index.column()
        if not (0 <= row < len(self._params.species)):
            return None

        sp = self._params.species[row]
        state = self._state_for_row(row)
        cell_err = self._is_cell_invalid(row, col)

        if role == Qt.ItemDataRole.TextAlignmentRole:
            if col in (
                SpeciesColumn.STOICH_COEFF,
                SpeciesColumn.STOICH_RATIO,
                SpeciesColumn.MOLAR_MASS,
                SpeciesColumn.INPUT_MASS,
                SpeciesColumn.OUTPUT_MASS,
                SpeciesColumn.DELTA_MASS,
                SpeciesColumn.OUTPUT_MOLES,
                SpeciesColumn.MASS_SHARE,
            ):
                return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if col == SpeciesColumn.ROLE:
                return int(Qt.AlignmentFlag.AlignCenter)
            return int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        if role == Qt.ItemDataRole.BackgroundRole:
            if cell_err is not None:
                return QBrush(QColor(254, 226, 226))
            if col in EDITABLE_COLUMNS:
                return QBrush(QColor(248, 250, 252))
            return None

        if role == Qt.ItemDataRole.ForegroundRole:
            if cell_err is not None:
                return QBrush(QColor(185, 28, 28))
            if col == SpeciesColumn.DELTA_MASS and state is not None:
                if state.delta_mass > 1e-6:
                    return QBrush(QColor(21, 128, 61))
                if state.delta_mass < -1e-6:
                    return QBrush(QColor(185, 28, 28))
                return QBrush(QColor(100, 116, 139))
            if col == SpeciesColumn.STATUS and state is not None:
                if state.status_code in (
                    SpeciesStatusCode.LIMITING_REACTANT,
                    SpeciesStatusCode.DEPLETED_LIMITING,
                ):
                    return QBrush(QColor(180, 83, 9))
                if state.status_code in (
                    SpeciesStatusCode.PRODUCT,
                    SpeciesStatusCode.EQUILIBRIUM_PRODUCT,
                ):
                    return QBrush(QColor(29, 78, 216))
            return None

        if role == Qt.ItemDataRole.FontRole:
            if col in (SpeciesColumn.SYMBOL, SpeciesColumn.OUTPUT_MASS):
                font = QFont()
                font.setBold(True)
                return font
            return None

        if role == Qt.ItemDataRole.ToolTipRole:
            if cell_err is not None:
                return self._translator.tr("prefix_input_error", msg=cell_err)
            if state is not None:
                role_lbl = self._translator.tr_role(state.role)
                return (
                    f"{state.name} ({state.symbol}) — {role_lbl}\n"
                    f"{self._translator.tr('insp_ratio_fmt', coeff=f'{state.stoich_coeff:g}', ratio=state.stoich_ratio)}\n"
                    f"{self._translator.tr('insp_mass_fmt', in_m=state.input_mass, out_m=state.output_mass)}\n"
                    f"{self._translator.tr('insp_moles_fmt', in_mol=state.input_moles, out_mol=state.output_moles)}\n"
                    f"Δ: {state.delta_mass:+.4f} g"
                )
            return sp.name

        if role == Qt.ItemDataRole.EditRole:
            if col == SpeciesColumn.SYMBOL:
                return sp.symbol
            if col == SpeciesColumn.ROLE:
                return sp.role.value
            if col == SpeciesColumn.STOICH_COEFF:
                return f"{sp.stoich_coeff:g}"
            if col == SpeciesColumn.MOLAR_MASS:
                return f"{sp.molar_mass:.4g}" if sp.molar_mass >= 1 else f"{sp.molar_mass:g}"
            if col == SpeciesColumn.INPUT_MASS:
                return f"{sp.input_mass:.4f}".rstrip("0").rstrip(".") or "0"
            return None

        if role == Qt.ItemDataRole.UserRole:
            if col == SpeciesColumn.SYMBOL:
                return sp.symbol.lower()
            if col == SpeciesColumn.ROLE:
                return self._translator.tr_role(sp.role)
            if col == SpeciesColumn.STOICH_COEFF:
                return float(sp.stoich_coeff)
            if col == SpeciesColumn.STOICH_RATIO:
                if state is not None:
                    return float(state.stoich_ratio)
                valid_coeffs = [s.stoich_coeff for s in self._params.species if s.stoich_coeff > 0]
                min_c = min(valid_coeffs) if valid_coeffs else 1.0
                return float(sp.stoich_coeff / min_c)
            if col == SpeciesColumn.MOLAR_MASS:
                return float(sp.molar_mass)
            if col == SpeciesColumn.INPUT_MASS:
                return float(sp.input_mass)
            if col == SpeciesColumn.OUTPUT_MASS:
                return float(state.output_mass) if state else -1.0
            if col == SpeciesColumn.DELTA_MASS:
                return float(state.delta_mass) if state else 0.0
            if col == SpeciesColumn.OUTPUT_MOLES:
                return float(state.output_moles) if state else -1.0
            if col == SpeciesColumn.MASS_SHARE:
                return float(state.mass_fraction_pct) if state else 0.0
            if col == SpeciesColumn.STATUS:
                return self._translator.tr_status(state.status_code) if state else self._translator.tr("status_invalid")
            return None

        if role == Qt.ItemDataRole.DisplayRole:
            if col == SpeciesColumn.SYMBOL:
                return sp.symbol
            if col == SpeciesColumn.ROLE:
                return self._translator.tr_role(sp.role)
            if col == SpeciesColumn.STOICH_COEFF:
                return f"{sp.stoich_coeff:g}"
            if col == SpeciesColumn.STOICH_RATIO:
                valid_coeffs = [s.stoich_coeff for s in self._params.species if s.stoich_coeff > 0]
                min_c = min(valid_coeffs) if valid_coeffs else 1.0
                ratio = state.stoich_ratio if state else (sp.stoich_coeff / min_c)
                return f"{ratio:.2f} : 1"
            if col == SpeciesColumn.MOLAR_MASS:
                return f"{sp.molar_mass:.3f}"
            if col == SpeciesColumn.INPUT_MASS:
                return f"{sp.input_mass:.3f}"
            if state is None:
                return "—"
            if col == SpeciesColumn.OUTPUT_MASS:
                return f"{state.output_mass:.3f}"
            if col == SpeciesColumn.DELTA_MASS:
                return f"{state.delta_mass:+.3f}"
            if col == SpeciesColumn.OUTPUT_MOLES:
                return f"{state.output_moles:.4f}"
            if col == SpeciesColumn.MASS_SHARE:
                return f"{state.mass_fraction_pct:.1f}%"
            if col == SpeciesColumn.STATUS:
                return self._translator.tr_status(state.status_code)

        return None

    def setData(
        self,
        index: QModelIndex | QPersistentModelIndex,
        value: Any,
        role: int = Qt.ItemDataRole.EditRole,
    ) -> bool:
        if not index.isValid() or role != Qt.ItemDataRole.EditRole:
            return False

        row = index.row()
        col = index.column()
        if not (0 <= row < len(self._params.species)) or col not in EDITABLE_COLUMNS:
            return False

        sp = self._params.species[row]
        updated = sp

        if col == SpeciesColumn.SYMBOL:
            new_sym = str(value).strip()
            updated = replace(sp, symbol=new_sym, name=sp.name if sp.name != sp.symbol else new_sym)
        elif col == SpeciesColumn.ROLE:
            role_str = str(value).strip()
            new_role = SpeciesRole.REACTANT if role_str == SpeciesRole.REACTANT.value else SpeciesRole.PRODUCT
            updated = replace(sp, role=new_role)
        else:
            raw_text = str(value).strip().replace(",", ".")
            try:
                parsed = float(raw_text)
            except ValueError:
                col_key = COLUMN_KEYS[col]
                self.parseErrorOccurred.emit(
                    TranslatableMessage(
                        "err_parse_number",
                        val=str(value),
                        symbol=sp.symbol,
                        col=self._translator.tr(col_key),
                    )
                )
                return False

            if col == SpeciesColumn.STOICH_COEFF:
                updated = replace(sp, stoich_coeff=parsed)
            elif col == SpeciesColumn.MOLAR_MASS:
                updated = replace(sp, molar_mass=parsed)
            elif col == SpeciesColumn.INPUT_MASS:
                updated = replace(sp, input_mass=parsed)

        self._params.species[row] = updated
        self.dataChanged.emit(index, index)
        self.parametersChanged.emit()
        return True


class SpeciesSortFilterProxyModel(QSortFilterProxyModel):

    def __init__(self, translator: Translator, parent: Any = None) -> None:
        super().__init__(parent)
        self._translator = translator
        self._role_filter: str = "All"
        self._search_text: str = ""
        self.setSortRole(Qt.ItemDataRole.UserRole)
        self.setDynamicSortFilter(True)

    def set_role_filter(self, role_filter: str) -> None:
        if self._role_filter != role_filter:
            self.beginFilterChange()
            self._role_filter = role_filter
            self.endFilterChange(QSortFilterProxyModel.Direction.Rows)

    def set_search_text(self, text: str) -> None:
        cleaned = text.strip().lower()
        if self._search_text != cleaned:
            self.beginFilterChange()
            self._search_text = cleaned
            self.endFilterChange(QSortFilterProxyModel.Direction.Rows)

    def filterAcceptsRow(
        self,
        source_row: int,
        source_parent: QModelIndex | QPersistentModelIndex,
    ) -> bool:
        model = self.sourceModel()
        if not isinstance(model, SpeciesTableModel):
            return True

        sp = model.params.species[source_row]
        if self._role_filter != "All" and sp.role.value != self._role_filter:
            return False

        if self._search_text:
            state = model.species_state(source_row)
            role_txt = self._translator.tr_role(sp.role)
            status_txt = self._translator.tr_status(state.status_code) if state else ""
            haystack = f"{sp.symbol} {sp.name} {role_txt} {status_txt}".lower()
            if self._search_text not in haystack:
                return False

        return True

    def lessThan(
        self,
        source_left: QModelIndex | QPersistentModelIndex,
        source_right: QModelIndex | QPersistentModelIndex,
    ) -> bool:
        left_val = self.sourceModel().data(source_left, Qt.ItemDataRole.UserRole)
        right_val = self.sourceModel().data(source_right, Qt.ItemDataRole.UserRole)

        if isinstance(left_val, (int, float)) and isinstance(right_val, (int, float)):
            return float(left_val) < float(right_val)

        return str(left_val or "").lower() < str(right_val or "").lower()