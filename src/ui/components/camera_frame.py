"""Reusable Camera Frame overlay component (passepartout mask and corner brackets).

Extracted from viewport.py so camera frame appearance and guides live in one place.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen


class CameraFrameOverlay:
    """Draws the Moho-style camera frame (thin slate-blue rectangle + 4 L-shaped corner brackets)."""

    BORDER_COLOR = QColor(126, 132, 184, 170)
    CORNER_COLOR = QColor("#7E84B8")
    MASK_COLOR = QColor(12, 14, 18, 215)

    @classmethod
    def draw(
        cls,
        painter: QPainter,
        doc_width: float,
        doc_height: float,
        cam,
        inv_zoom: float,
        *,
        preview_mode: bool = False,
    ) -> None:
        """Render the Moho-style camera frame border and 4 corner brackets."""
        w, h = float(doc_width), float(doc_height)
        painter.save()

        if preview_mode:
            outer_path = QPainterPath()
            outer_path.addRect(QRectF(-20000.0, -20000.0, 40000.0, 40000.0))
            cam_hole = QPainterPath()
            cam_hole.addRect(QRectF(0, 0, w, h))
            painter.fillPath(outer_path.subtracted(cam_hole), cls.MASK_COLOR)

        border_pen = QPen(cls.BORDER_COLOR, 1.0)
        border_pen.setCosmetic(True)
        painter.setPen(border_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(QRectF(0, 0, w, h))

        corner_pen = QPen(cls.CORNER_COLOR, 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin)
        corner_pen.setCosmetic(True)
        painter.setPen(corner_pen)
        leg = min(14.0 * inv_zoom, w * 0.25, h * 0.25)

        # Top-left
        painter.drawLine(QPointF(0, leg), QPointF(0, 0))
        painter.drawLine(QPointF(0, 0), QPointF(leg, 0))
        # Top-right
        painter.drawLine(QPointF(w - leg, 0), QPointF(w, 0))
        painter.drawLine(QPointF(w, 0), QPointF(w, leg))
        # Bottom-right
        painter.drawLine(QPointF(w, h - leg), QPointF(w, h))
        painter.drawLine(QPointF(w, h), QPointF(w - leg, h))
        # Bottom-left
        painter.drawLine(QPointF(leg, h), QPointF(0, h))
        painter.drawLine(QPointF(0, h), QPointF(0, h - leg))

        painter.restore()
