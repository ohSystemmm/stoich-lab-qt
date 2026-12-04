from __future__ import annotations

from typing import Any

from PySide6.QtCore import QAbstractItemModel, QModelIndex, QPersistentModelIndex, QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QWidget,
)

from stoich_lab.core.simulation import SpeciesRole
from stoich_lab.i18n.translations import Translator


class RoleComboDelegate(QStyledItemDelegate):
    def __init__(self, translator: Translator, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._translator = translator

    def createEditor(
        self,
        parent: QWidget,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> QWidget:
        combo = QComboBox(parent)
        combo.addItem(self._translator.tr_role(SpeciesRole.REACTANT), SpeciesRole.REACTANT.value)
        combo.addItem(self._translator.tr_role(SpeciesRole.PRODUCT), SpeciesRole.PRODUCT.value)
        combo.activated.connect(lambda _idx: self.commitData.emit(combo))
        return combo

    def setEditorData(
        self,
        editor: QWidget,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        if isinstance(editor, QComboBox):
            current = str(index.data(Qt.ItemDataRole.EditRole) or SpeciesRole.REACTANT.value)
            pos = editor.findData(current)
            if pos >= 0:
                editor.setCurrentIndex(pos)

    def setModelData(
        self,
        editor: QWidget,
        model: QAbstractItemModel,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        if isinstance(editor, QComboBox):
            model.setData(index, editor.currentData(), Qt.ItemDataRole.EditRole)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        painter.save()
        if option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(option.rect, option.palette.highlight())
        else:
            bg = index.data(Qt.ItemDataRole.BackgroundRole)
            if bg is not None:
                painter.fillRect(option.rect, bg)

        role_text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        raw_role = str(index.data(Qt.ItemDataRole.EditRole) or SpeciesRole.REACTANT.value)
        is_reactant = raw_role == SpeciesRole.REACTANT.value

        pill_rect = option.rect.adjusted(6, 5, -6, -5)
        bg_color = QColor(219, 234, 254) if is_reactant else QColor(209, 250, 229)
        fg_color = QColor(30, 64, 175) if is_reactant else QColor(6, 95, 70)
        border_color = QColor(147, 197, 253) if is_reactant else QColor(110, 231, 183)

        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setBrush(bg_color)
        painter.setPen(QPen(border_color, 1))
        painter.drawRoundedRect(pill_rect, 6, 6)

        painter.setPen(fg_color)
        font = option.font
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, role_text)
        painter.restore()


class MassShareDelegate(QStyledItemDelegate):
    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        painter.save()
        if option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(option.rect, option.palette.highlight())

        pct_raw: Any = index.data(Qt.ItemDataRole.UserRole)
        pct = max(0.0, min(100.0, float(pct_raw))) if isinstance(pct_raw, (int, float)) else 0.0
        text = str(index.data(Qt.ItemDataRole.DisplayRole) or "—")

        bar_area = option.rect.adjusted(6, 6, -6, -6)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(226, 232, 240))
        painter.drawRoundedRect(bar_area, 4, 4)

        fill_width = int(round(bar_area.width() * (pct / 100.0)))
        if fill_width > 0:
            fill_rect = QRect(bar_area.left(), bar_area.top(), fill_width, bar_area.height())
            painter.setBrush(QColor(59, 130, 246, 150))
            painter.drawRoundedRect(fill_rect, 4, 4)

        text_color = (
            option.palette.highlightedText().color()
            if (option.state & QStyle.StateFlag.State_Selected)
            else QColor(15, 23, 42)
        )
        painter.setPen(text_color)
        painter.drawText(
            option.rect.adjusted(8, 0, -10, 0),
            int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
            text,
        )
        painter.restore()