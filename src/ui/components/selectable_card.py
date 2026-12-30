"""Shared modern dark rounded selectable card base widget.

Reused by:
- MotionGraphsDialog (_MotionGraphCard)
- CanvasRatioDialog (_RatioCard)
- LayerMotionDialog (_MotionPresetCard)
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget


class SelectableCardBase(QWidget):
    """Hoverable, selectable dark rounded card with a custom icon area and bottom label."""

    card_clicked = Signal(object)

    def __init__(
        self,
        payload: object,
        label: str,
        *,
        width: int = 96,
        height: int = 104,
        selected: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.payload = payload
        self.label = label
        self._selected = selected
        self._hovered = False
        self.setFixedSize(width, height)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_selected(self, sel: bool) -> None:
        if self._selected != sel:
            self._selected = sel
            self.update()

    def enterEvent(self, _event) -> None:
        self._hovered = True
        self.update()

    def leaveEvent(self, _event) -> None:
        self._hovered = False
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.card_clicked.emit(self.payload)

    def paint_card_frame(
        self,
        painter: QPainter,
        box: QRectF,
        *,
        radius: float = 0.0,
        selected_bg: str | None = None,
        selected_border: str | None = None,
    ) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        sel_bg = selected_bg or ("#DBEAFE" if light else "#1E3A5F")
        sel_bd = selected_border or ("#2563EB" if light else "#38BDF8")
        hov_bg = "#E2E8F0" if light else "#2A303C"
        idle_bg = "#FFFFFF" if light else "#232730"
        hov_bd = "#64748B" if light else "#64748B"
        idle_bd = "#CBD5E1" if light else "#334155"
        bg = QColor(sel_bg if self._selected else (hov_bg if self._hovered else idle_bg))
        border = QColor(sel_bd if self._selected else (hov_bd if self._hovered else idle_bd))
        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(border, 2.0 if self._selected else 1.0))
        painter.drawRect(box)

    def paint_card_label(
        self,
        painter: QPainter,
        top_y: float,
        *,
        font_size: int = 8,
        selected_color: str | None = None,
    ) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        sel_col = selected_color or ("#1D4ED8" if light else "#38BDF8")
        idle_col = "#334155" if light else "#CBD5E1"
        f = QFont("Segoe UI", font_size)
        f.setBold(self._selected)
        painter.setFont(f)
        painter.setPen(QColor(sel_col) if self._selected else QColor(idle_col))
        painter.drawText(
            QRectF(2.0, top_y, self.width() - 4.0, max(16.0, self.height() - top_y - 2.0)),
            Qt.AlignmentFlag.AlignCenter,
            self.label,
        )
