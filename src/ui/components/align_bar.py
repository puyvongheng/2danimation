"""Illustrator-style alignment icon factory and reusable AlignBarWidget."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget


def make_align_icon(kind: str) -> QIcon:
    """Draw an Illustrator-style 18x18 vector align icon."""
    pm = QPixmap(18, 18)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    fg = QColor("#d0d5dd")
    accent = QColor("#7aa2f7")
    p.setPen(QPen(accent, 1.5))
    if kind == "left":
        p.drawLine(3, 2, 3, 16)
        p.fillRect(5, 4, 9, 4, fg)
        p.fillRect(5, 10, 6, 4, fg)
    elif kind == "hcenter":
        p.drawLine(9, 2, 9, 16)
        p.fillRect(4, 4, 10, 4, fg)
        p.fillRect(6, 10, 6, 4, fg)
    elif kind == "right":
        p.drawLine(15, 2, 15, 16)
        p.fillRect(4, 4, 9, 4, fg)
        p.fillRect(7, 10, 6, 4, fg)
    elif kind == "top":
        p.drawLine(2, 3, 16, 3)
        p.fillRect(4, 5, 4, 9, fg)
        p.fillRect(10, 5, 4, 6, fg)
    elif kind == "vcenter":
        p.drawLine(2, 9, 16, 9)
        p.fillRect(4, 4, 4, 10, fg)
        p.fillRect(10, 6, 4, 6, fg)
    elif kind == "bottom":
        p.drawLine(2, 15, 16, 15)
        p.fillRect(4, 4, 4, 9, fg)
        p.fillRect(10, 7, 4, 6, fg)
    p.end()
    return QIcon(pm)


class AlignBarWidget(QWidget):
    """6-button Illustrator-style Horizontal/Vertical Align bar."""

    _MODES = [
        ("left", "Align Left to Stage"),
        ("hcenter", "Align Horizontal Center"),
        ("right", "Align Right to Stage"),
        ("top", "Align Top to Stage"),
        ("vcenter", "Align Vertical Center"),
        ("bottom", "Align Bottom to Stage"),
    ]

    def __init__(self, on_align: Callable[[str], None], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(3)
        for kind, tip in self._MODES:
            b = QPushButton()
            b.setIcon(make_align_icon(kind))
            b.setIconSize(QSize(16, 16))
            b.setFixedSize(26, 24)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, k=kind: on_align(k))
            row.addWidget(b)
        row.addStretch()
