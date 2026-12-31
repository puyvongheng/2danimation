"""Custom studio list delegate painting play icon, bilingual label, loop badge, and pose thumbnail."""
from __future__ import annotations

from PySide6.QtCore import QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QStyle, QStyledItemDelegate, QStyleOptionViewItem

from src.core.presets.demo_actions import DEMO_ACTION_MAP
from src.ui.panels.rigging.action_preview_stage import render_demo_pose_thumbnail
from src.ui.theme import is_light_mode


class ActionRowDelegate(QStyledItemDelegate):
    """Paints Dark/Light DCC action rows with far-right character pose thumbnails."""

    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:  # noqa: N802
        data = index.data(Qt.ItemDataRole.UserRole)
        if data and data[0] == "mainline":
            return QSize(option.rect.width(), 28)
        return QSize(option.rect.width(), 38)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:  # noqa: N802
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = option.rect
        light = is_light_mode()

        data = index.data(Qt.ItemDataRole.UserRole) or ("", "")
        cat, eid = str(data[0]), str(data[1])
        is_mainline = cat == "mainline"
        is_active = bool(index.data(Qt.ItemDataRole.UserRole + 1))
        is_bone_match = bool(index.data(Qt.ItemDataRole.UserRole + 2))
        is_selected = bool(option.state & QStyle.StateFlag.State_Selected)
        is_hover = bool(option.state & QStyle.StateFlag.State_MouseOver)

        # Row background
        if is_active or (is_selected and not is_mainline):
            bg = QColor("#2563EB")
            fg = QColor("#FFFFFF")
            sub_fg = QColor("#DBEAFE")
        elif is_bone_match:
            bg = QColor("#1E3A5F")
            fg = QColor("#ECFEFF")
            sub_fg = QColor("#BAE6FD")
        elif is_hover:
            bg = QColor("#E2E8F0") if light else QColor("#232B38")
            fg = QColor("#0F172A") if light else QColor("#F1F5F9")
            sub_fg = QColor("#475569") if light else QColor("#94A3B8")
        else:
            bg = QColor("#FFFFFF") if light else QColor("#151A23")
            fg = QColor("#1E293B") if light else QColor("#E2E8F0")
            sub_fg = QColor("#64748B") if light else QColor("#94A3B8")

        painter.fillRect(rect, bg)
        # Hairline bottom divider
        painter.setPen(QPen(QColor("#E2E8F0") if light else QColor("#1F2633"), 1.0))
        painter.drawLine(rect.left(), rect.bottom(), rect.right(), rect.bottom())

        raw_text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        clean_text = raw_text.lstrip("▸ ").strip()

        if is_mainline:
            f = QFont("Inter", 9)
            f.setFamilies(["Inter", "Kantumruy Pro", "Segoe UI"])
            f.setBold(True)
            painter.setFont(f)
            painter.setPen(QColor("#FFFFFF") if is_active else fg)
            # Small play chevron
            tri = QPolygonF([
                QPointF(rect.left() + 10, rect.center().y() - 4),
                QPointF(rect.left() + 16, rect.center().y()),
                QPointF(rect.left() + 10, rect.center().y() + 4),
            ])
            painter.setBrush(QColor("#FFFFFF") if is_active else sub_fg)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPolygon(tri)
            painter.setPen(QColor("#FFFFFF") if is_active else fg)
            painter.drawText(
                QRect(rect.left() + 20, rect.top(), rect.width() - 26, rect.height()),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                clean_text,
            )
            painter.restore()
            return

        # Play triangle icon on left
        cy = rect.center().y()
        tri_col = QColor("#FFFFFF") if (is_active or is_selected) else (QColor("#2563EB") if cat == "Demo Anim" else sub_fg)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(tri_col)
        tri = QPolygonF([
            QPointF(rect.left() + 12, cy - 4.5),
            QPointF(rect.left() + 20, cy),
            QPointF(rect.left() + 12, cy + 4.5),
        ])
        painter.drawPolygon(tri)

        # Far-right pose thumbnail for demo actions
        right_edge = rect.right() - 8
        thumb_key = eid if eid in DEMO_ACTION_MAP else None
        if thumb_key is not None and rect.width() > 140:
            th_sz = 28
            tx = right_edge - th_sz
            ty = rect.top() + (rect.height() - th_sz) // 2
            pm = render_demo_pose_thumbnail(thumb_key, th_sz)
            painter.drawPixmap(tx, ty, pm)
            right_edge = tx - 8

        # Loop icon (↻) on the active row
        if is_active or is_selected:
            loop_rect = QRectF(right_edge - 16, cy - 8, 16, 16)
            painter.setPen(QPen(QColor("#FFFFFF"), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawArc(loop_rect.adjusted(2, 2, -2, -2), 40 * 16, 260 * 16)
            # Tiny arrowheads
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#FFFFFF"))
            painter.drawPolygon(QPolygonF([
                QPointF(loop_rect.right() - 2.0, cy - 4.0),
                QPointF(loop_rect.right() - 6.0, cy - 4.0),
                QPointF(loop_rect.right() - 3.0, cy - 0.5),
            ]))
            right_edge -= 22

        # Bilingual action label
        f = QFont("Inter", 9)
        f.setFamilies(["Inter", "Kantumruy Pro", "Segoe UI"])
        f.setBold(is_active or is_selected)
        painter.setFont(f)
        painter.setPen(fg)
        text_rect = QRect(rect.left() + 28, rect.top(), max(20, right_edge - (rect.left() + 28)), rect.height())
        elided = painter.fontMetrics().elidedText(clean_text, Qt.TextElideMode.ElideRight, text_rect.width())
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided)
        painter.restore()
