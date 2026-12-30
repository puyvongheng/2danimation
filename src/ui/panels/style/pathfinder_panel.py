"""Illustrator-style Pathfinder panel for boolean vector path operations."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from src.state.studio_state import StudioState


def _make_pathfinder_icon(kind: str) -> QIcon:
    from src.ui.theme import is_light_mode
    light = is_light_mode()
    pm = QPixmap(26, 22)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    fg = QColor("#64748B" if light else "#94a3b8")
    hi = QColor("#0F172A" if light else "#cbd5e1")
    bg_cut = QColor("#F8FAFC" if light else "#1f242d")
    acc = QColor("#2563EB" if light else "#38BDF8")
    p.setPen(QPen(hi, 1.2))
    if kind == "unite":
        p.setBrush(fg)
        p.drawRect(4, 4, 11, 10)
        p.drawRect(11, 8, 11, 10)
    elif kind == "subtract":
        p.setBrush(fg)
        p.drawRect(4, 4, 11, 10)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(11, 8, 11, 10)
    elif kind == "intersect":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(4, 4, 11, 10)
        p.drawRect(11, 8, 11, 10)
        p.fillRect(11, 8, 4, 6, hi)
    elif kind == "exclude":
        p.setBrush(fg)
        p.drawRect(4, 4, 11, 10)
        p.drawRect(11, 8, 11, 10)
        p.fillRect(11, 8, 4, 6, bg_cut)
    elif kind == "weld":
        # Two crossing curves welded at center node
        p.setPen(QPen(hi, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(5, 5, 21, 17)
        p.drawLine(21, 5, 5, 17)
        p.setPen(QPen(bg_cut, 1.0))
        p.setBrush(acc)
        p.drawEllipse(10, 8, 6, 6)
    elif kind == "split":
        # Curve with added midpoint anchor dots
        from PySide6.QtGui import QPainterPath
        qp = QPainterPath()
        qp.moveTo(4, 15)
        qp.quadTo(13, 3, 22, 15)
        p.setPen(QPen(hi, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(qp)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(acc)
        for px, py in [(4, 15), (13, 9), (22, 15)]:
            p.drawEllipse(px - 2, py - 2, 4, 4)
    elif kind == "raise":
        # Stacked shapes + accent UP arrow (Bring Forward)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(fg, 1.2))
        p.drawRect(4, 9, 9, 8)
        p.setBrush(fg)
        p.setPen(QPen(hi, 1.2))
        p.drawRect(8, 5, 9, 8)
        p.setPen(QPen(acc, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawLine(21, 16, 21, 5)
        p.drawLine(18, 8, 21, 5)
        p.drawLine(24, 8, 21, 5)
    elif kind == "lower":
        # Stacked shapes + accent DOWN arrow (Send Backward)
        p.setBrush(fg)
        p.setPen(QPen(hi, 1.2))
        p.drawRect(4, 9, 9, 8)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(fg, 1.2))
        p.drawRect(8, 5, 9, 8)
        p.setPen(QPen(acc, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawLine(21, 5, 21, 16)
        p.drawLine(18, 13, 21, 16)
        p.drawLine(24, 13, 21, 16)
    p.end()
    return QIcon(pm)


class PathfinderPanel(QWidget):
    """Illustrator-style Pathfinder panel with Shape Modes & Pathfinders."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._icon_btns: list[tuple[QPushButton, str]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        sm_lbl = QLabel("Shape Modes:")
        sm_lbl.setStyleSheet("font-size: 11px; font-weight: 600;")
        root.addWidget(sm_lbl)

        sm_row = QHBoxLayout()
        sm_row.setSpacing(6)
        for kind, tip, op in [
            ("unite", "Unite (Join Shapes / ផ្សារភ្ជាប់រូបរាង)", "unite"),
            ("subtract", "Minus Front (Subtract / កាត់រូបរាង)", "subtract"),
            ("intersect", "Intersect (យកចំណុចប្រសព្វ)", "intersect"),
            ("exclude", "Exclude (XOR / ដកចំណុចប្រសព្វ)", "exclude"),
        ]:
            b = QPushButton()
            b.setIcon(_make_pathfinder_icon(kind))
            b.setIconSize(QSize(24, 20))
            b.setFixedSize(36, 30)
            b.setToolTip(tip)
            b.clicked.connect(lambda _c=False, o=op: self._state.boolean_merge_selected_layer(o))
            self._icon_btns.append((b, kind))
            sm_row.addWidget(b)
        sm_row.addStretch()
        root.addLayout(sm_row)

        pf_lbl = QLabel("Pathfinders:")
        pf_lbl.setStyleSheet("font-size: 11px; font-weight: 600;")
        root.addWidget(pf_lbl)

        pf_row = QHBoxLayout()
        pf_row.setSpacing(6)
        for kind, tip, slot in [
            ("weld", "Weld Crossings (កាត់ភ្ជាប់បន្ទាត់ខ្វែង)", self._state.weld_crossings_on_selected_layer),
            ("split", "Split Curve (បំបែកខ្សែកោង)", self._state.split_curve_on_selected_layer),
            ("raise", "Raise Shape (លើករាងឡើងលើ)", lambda: self._state.reorder_selected_shape(1)),
            ("lower", "Lower Shape (ទម្លាក់រាងចុះក្រោម)", lambda: self._state.reorder_selected_shape(-1)),
        ]:
            b = QPushButton()
            b.setIcon(_make_pathfinder_icon(kind))
            b.setIconSize(QSize(24, 20))
            b.setFixedSize(36, 30)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            self._icon_btns.append((b, kind))
            pf_row.addWidget(b)
        pf_row.addStretch()
        root.addLayout(pf_row)
        root.addStretch()

    def apply_theme_styles(self) -> None:
        for btn, kind in self._icon_btns:
            btn.setIcon(_make_pathfinder_icon(kind))
