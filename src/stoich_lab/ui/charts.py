from __future__ import annotations

import math
from typing import Sequence

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPainterPath, QPaintEvent, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from stoich_lab.core.simulation import SimulationResult, SpeciesStepState
from stoich_lab.i18n.translations import Translator

SERIES_PALETTE: tuple[QColor, ...] = (
    QColor("#2563EB"),  # blue
    QColor("#059669"),  # emerald
    QColor("#D97706"),  # amber
    QColor("#7C3AED"),  # violet
    QColor("#DC2626"),  # red
    QColor("#0891B2"),  # cyan
    QColor("#DB2777"),  # pink
)


class ReactionTrajectoryWidget(QWidget):
    stepSelected = Signal(int)

    def __init__(self, translator: Translator, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._translator = translator
        self._result: SimulationResult | None = None
        self._current_step: int = 0
        self._hover_step: int | None = None
        self._plot_rect = QRectF()
        self.setMouseTracking(True)
        self.setMinimumHeight(210)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_data(self, result: SimulationResult | None, current_step: int) -> None:
        self._result = result
        self._current_step = max(0, current_step)
        self.update()

    def set_current_step(self, step: int) -> None:
        self._current_step = max(0, step)
        self.update()

    def _step_from_x(self, x: float) -> int | None:
        if self._result is None or not self._result.is_valid or len(self._result.time_points) < 2:
            return None
        if not self._plot_rect.contains(QPointF(x, self._plot_rect.center().y())):
            return None
        max_step = self._result.time_points[-1]
        ratio = (x - self._plot_rect.left()) / max(1.0, self._plot_rect.width())
        step = int(round(ratio * max_step))
        return max(0, min(max_step, step))

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        step = self._step_from_x(event.position().x())
        if step != self._hover_step:
            self._hover_step = step
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event: object) -> None:
        if self._hover_step is not None:
            self._hover_step = None
            self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            step = self._step_from_x(event.position().x())
            if step is not None:
                self.stepSelected.emit(step)
        super().mousePressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)

        painter.setBrush(QColor("#FFFFFF"))
        painter.setPen(QPen(QColor("#E2E8F0"), 1))
        painter.drawRoundedRect(rect, 8, 8)

        title_font = QFont(self.font())
        title_font.setBold(True)
        title_font.setPointSize(10)
        painter.setFont(title_font)
        painter.setPen(QColor("#0F172A"))
        painter.drawText(
            QRectF(rect.left() + 14, rect.top() + 8, rect.width() - 28, 22),
            self._translator.tr("chart_traj_title"),
        )

        if self._result is None or not self._result.is_valid or not self._result.time_points:
            painter.setFont(self.font())
            painter.setPen(QColor("#64748B"))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self._translator.tr("chart_traj_empty"))
            return

        times = self._result.time_points
        history = self._result.species_mass_history
        species_names = list(history.keys())
        all_vals = [v for series in history.values() for v in series]
        max_y = max(all_vals) if all_vals else 1.0
        if max_y <= 0.0:
            max_y = 1.0
        max_y *= 1.10
        max_x = max(times[-1], 1)

        left_pad, right_pad, top_pad, bottom_pad = 58.0, 18.0, 40.0, 48.0
        self._plot_rect = QRectF(
            rect.left() + left_pad,
            rect.top() + top_pad,
            max(40.0, rect.width() - left_pad - right_pad),
            max(40.0, rect.height() - top_pad - bottom_pad),
        )
        plot = self._plot_rect

        small_font = QFont(self.font())
        small_font.setPointSize(8)
        painter.setFont(small_font)
        grid_ticks = 4
        for i in range(grid_ticks + 1):
            frac = i / grid_ticks
            y = plot.bottom() - frac * plot.height()
            val = frac * max_y
            painter.setPen(QPen(QColor("#F1F5F9") if i > 0 else QColor("#CBD5E1"), 1))
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setPen(QColor("#64748B"))
            label = f"{val:.1f}" if max_y < 100 else f"{val:.0f}"
            painter.drawText(
                QRectF(rect.left() + 4, y - 9, left_pad - 10, 18),
                int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                label,
            )

        x_ticks = min(5, max_x)
        for i in range(x_ticks + 1):
            step_val = int(round((i / max(1, x_ticks)) * max_x))
            x = plot.left() + (step_val / max_x) * plot.width()
            painter.setPen(QPen(QColor("#E2E8F0"), 1))
            painter.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))
            painter.setPen(QColor("#64748B"))
            painter.drawText(
                QRectF(x - 20, plot.bottom() + 4, 40, 16),
                int(Qt.AlignmentFlag.AlignCenter),
                str(step_val),
            )

        painter.setPen(QColor("#475569"))
        painter.drawText(
            QRectF(plot.left(), rect.bottom() - 20, plot.width(), 16),
            int(Qt.AlignmentFlag.AlignCenter),
            self._translator.tr("chart_traj_xlabel"),
        )

        def _to_point(step_idx: int, mass_val: float) -> QPointF:
            px = plot.left() + (step_idx / max_x) * plot.width()
            py = plot.bottom() - (mass_val / max_y) * plot.height()
            return QPointF(px, py)

        for idx, sym in enumerate(species_names):
            color = SERIES_PALETTE[idx % len(SERIES_PALETTE)]
            series = history[sym]
            if not series:
                continue
            path = QPainterPath()
            path.moveTo(_to_point(times[0], series[0]))
            for t_val, y_val in zip(times[1:], series[1:]):
                path.lineTo(_to_point(t_val, y_val))
            painter.setPen(QPen(color, 2.2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)

        legend_x = rect.right() - 14
        for idx in range(len(species_names) - 1, -1, -1):
            sym = species_names[idx]
            color = SERIES_PALETTE[idx % len(SERIES_PALETTE)]
            text_w = painter.fontMetrics().horizontalAdvance(sym) + 18
            legend_x -= text_w
            if legend_x < rect.left() + 220:
                break
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(legend_x, rect.top() + 14, 10, 10), 2, 2)
            painter.setPen(QColor("#334155"))
            painter.drawText(QRectF(legend_x + 14, rect.top() + 9, text_w - 14, 20), sym)

        clamped_step = min(self._current_step, len(times) - 1)
        marker_x = plot.left() + (clamped_step / max_x) * plot.width()
        painter.setPen(QPen(QColor("#0F172A"), 1.3, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(marker_x, plot.top()), QPointF(marker_x, plot.bottom()))

        for idx, sym in enumerate(species_names):
            color = SERIES_PALETTE[idx % len(SERIES_PALETTE)]
            pt = _to_point(clamped_step, history[sym][clamped_step])
            painter.setBrush(QColor("#FFFFFF"))
            painter.setPen(QPen(color, 2.2))
            painter.drawEllipse(pt, 4.0, 4.0)

        inspect_step = self._hover_step if self._hover_step is not None else None
        if inspect_step is not None and inspect_step < len(times):
            hx = plot.left() + (inspect_step / max_x) * plot.width()
            painter.setPen(QPen(QColor("#94A3B8"), 1, Qt.PenStyle.DotLine))
            painter.drawLine(QPointF(hx, plot.top()), QPointF(hx, plot.bottom()))

            lines = [self._translator.tr("chart_traj_hover_step", step=inspect_step)]
            total_m = 0.0
            for sym in species_names:
                val = history[sym][inspect_step]
                total_m += val
                lines.append(f"{sym}: {val:.2f} g")
            lines.append(self._translator.tr("chart_traj_hover_total", val=total_m))

            box_w = 142.0
            box_h = 16.0 * len(lines) + 10.0
            bx = hx + 10.0 if hx + 10.0 + box_w < plot.right() else hx - box_w - 10.0
            by = plot.top() + 6.0
            box_rect = QRectF(bx, by, box_w, box_h)
            painter.setBrush(QColor(15, 23, 42, 230))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(box_rect, 6, 6)

            painter.setPen(QColor("#F8FAFC"))
            for line_idx, line in enumerate(lines):
                painter.drawText(
                    QRectF(bx + 8, by + 5 + line_idx * 16, box_w - 16, 16),
                    line,
                )


class MassComparisonChartWidget(QWidget):
    def __init__(self, translator: Translator, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._translator = translator
        self._states: Sequence[SpeciesStepState] = ()
        self._total_in: float = 0.0
        self._total_out: float = 0.0
        self._conserved: bool = True
        self.setMinimumHeight(175)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    def set_step_data(
        self,
        states: Sequence[SpeciesStepState],
        total_input: float,
        total_output: float,
        is_conserved: bool,
    ) -> None:
        self._states = list(states)
        self._total_in = total_input
        self._total_out = total_output
        self._conserved = is_conserved
        self.update()

    def clear(self) -> None:
        self._states = ()
        self._total_in = 0.0
        self._total_out = 0.0
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)

        painter.setBrush(QColor("#FFFFFF"))
        painter.setPen(QPen(QColor("#E2E8F0"), 1))
        painter.drawRoundedRect(rect, 8, 8)

        title_font = QFont(self.font())
        title_font.setBold(True)
        title_font.setPointSize(10)
        painter.setFont(title_font)
        painter.setPen(QColor("#0F172A"))
        painter.drawText(
            QRectF(rect.left() + 14, rect.top() + 8, rect.width() - 28, 22),
            self._translator.tr("chart_comp_title"),
        )

        small_font = QFont(self.font())
        small_font.setPointSize(8)
        painter.setFont(small_font)
        in_lbl = self._translator.tr("chart_comp_input")
        out_lbl = self._translator.tr("chart_comp_output")
        in_w = painter.fontMetrics().horizontalAdvance(in_lbl) + 18
        out_w = painter.fontMetrics().horizontalAdvance(out_lbl) + 18
        lx = rect.right() - (in_w + out_w + 14)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#94A3B8"))
        painter.drawRoundedRect(QRectF(lx, rect.top() + 14, 10, 10), 2, 2)
        painter.setPen(QColor("#334155"))
        painter.drawText(QRectF(lx + 14, rect.top() + 9, in_w - 10, 20), in_lbl)

        lx2 = lx + in_w + 6
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#2563EB"))
        painter.drawRoundedRect(QRectF(lx2, rect.top() + 14, 10, 10), 2, 2)
        painter.setPen(QColor("#334155"))
        painter.drawText(QRectF(lx2 + 14, rect.top() + 9, out_w - 10, 20), out_lbl)

        if not self._states:
            painter.setPen(QColor("#64748B"))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self._translator.tr("chart_comp_empty"))
            return

        groups: list[tuple[str, float, float, bool]] = [
            (s.symbol, s.input_mass, s.output_mass, False) for s in self._states
        ]
        groups.append((self._translator.tr("chart_comp_total"), self._total_in, self._total_out, True))

        max_val = max((max(in_m, out_m) for _, in_m, out_m, _ in groups), default=1.0)
        if not math.isfinite(max_val) or max_val <= 0.0:
            max_val = 1.0
        max_val *= 1.15

        plot = QRectF(rect.left() + 18, rect.top() + 38, rect.width() - 36, rect.height() - 68)
        painter.setPen(QPen(QColor("#CBD5E1"), 1))
        painter.drawLine(QPointF(plot.left(), plot.bottom()), QPointF(plot.right(), plot.bottom()))

        group_w = plot.width() / max(1, len(groups))
        bar_w = min(24.0, max(8.0, (group_w - 18.0) / 2.0))

        small_val_font = QFont(self.font())
        small_val_font.setPointSize(7)

        for idx, (label, in_m, out_m, is_total) in enumerate(groups):
            cx = plot.left() + (idx + 0.5) * group_w
            in_h = (in_m / max_val) * plot.height()
            out_h = (out_m / max_val) * plot.height()

            in_rect = QRectF(cx - bar_w - 2, plot.bottom() - in_h, bar_w, in_h)
            out_rect = QRectF(cx + 2, plot.bottom() - out_h, bar_w, out_h)

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#94A3B8"))
            painter.drawRoundedRect(in_rect, 3, 3)

            out_color = (
                QColor("#059669")
                if (is_total and self._conserved)
                else (QColor("#DC2626") if is_total else QColor("#2563EB"))
            )
            painter.setBrush(out_color)
            painter.drawRoundedRect(out_rect, 3, 3)

            painter.setFont(small_font)
            painter.setPen(QColor("#0F172A") if is_total else QColor("#334155"))
            painter.drawText(
                QRectF(cx - group_w / 2.0, plot.bottom() + 4, group_w, 18),
                int(Qt.AlignmentFlag.AlignCenter),
                label,
            )

            painter.setFont(small_val_font)
            in_label_y = max(plot.top() - 4, in_rect.top() - 14)
            painter.setPen(QColor("#64748B"))
            painter.drawText(
                QRectF(in_rect.center().x() - 22, in_label_y, 44, 13),
                int(Qt.AlignmentFlag.AlignCenter),
                f"{in_m:.1f}",
            )

            out_label_y = max(plot.top() - 4, out_rect.top() - 14)
            if abs(in_rect.top() - out_rect.top()) < 12 and in_h > 0:
                out_label_y = max(plot.top() - 14, out_label_y - 11)
            painter.setPen(out_color.darker(115))
            painter.drawText(
                QRectF(out_rect.center().x() - 22, out_label_y, 44, 13),
                int(Qt.AlignmentFlag.AlignCenter),
                f"{out_m:.1f}",
            )