"""Thin separator line widgets — horizontal and vertical.

Usage::

    layout.addWidget(HSeparator())          # full-width 1px line
    layout.addWidget(HSeparator(color="#3b4166", margin=6))

    hbox.addWidget(VSeparator())            # vertical 1px line in an HBox
"""
from __future__ import annotations

from PySide6.QtWidgets import QFrame, QWidget


class HSeparator(QFrame):
    """1-pixel horizontal divider line."""

    def __init__(
        self,
        color: str = "#3b4166",
        margin: int = 0,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.HLine)
        self.setFrameShadow(QFrame.Shadow.Plain)
        self.setStyleSheet(f"color:{color}; margin-left:{margin}px; margin-right:{margin}px;")
        self.setFixedHeight(1)


class VSeparator(QFrame):
    """1-pixel vertical divider line."""

    def __init__(
        self,
        color: str = "#3b4166",
        margin: int = 0,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.VLine)
        self.setFrameShadow(QFrame.Shadow.Plain)
        self.setStyleSheet(f"color:{color}; margin-top:{margin}px; margin-bottom:{margin}px;")
        self.setFixedWidth(1)
