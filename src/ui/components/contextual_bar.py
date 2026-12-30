"""Isolation Banner overlaid cleanly on ViewportWidget."""
from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget


class IsolationBanner(QFrame):
    """Top breadcrumb bar shown when inside Group/Bone Isolation Mode."""

    def __init__(self, state, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self.setObjectName("IsolationBanner")
        self.setStyleSheet(
            "QFrame#IsolationBanner { "
            "  background: rgba(14, 116, 144, 232); border: 1px solid #38BDF8; border-radius: 0px; "
            "}"
            "QLabel { color: #F8FAFC; font-weight: bold; font-size: 11px; }"
            "QPushButton { background: #0F172A; color: #F8FAFC; border: 1px solid #38BDF8; border-radius: 0px; padding: 1px 8px; font-size: 10px; font-weight: bold; }"
            "QPushButton:hover { background: #EF4444; border-color: #FCA5A5; }"
        )
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 3, 8, 3)
        lay.setSpacing(8)
        from PySide6.QtCore import QSize
        from src.ui.modern_icons import make_studio_icon
        self._lbl = QLabel("Isolation Mode")
        lay.addWidget(self._lbl)
        exit_b = QPushButton("Exit [Esc]")
        exit_b.setIcon(make_studio_icon("close", color="#FFFFFF", size=11))
        exit_b.setIconSize(QSize(11, 11))
        exit_b.clicked.connect(lambda: self._state.set_isolation_group(None))
        lay.addWidget(exit_b)
        self.adjustSize()
        self.hide()

    def set_group_name(self, name: str) -> None:
        self._lbl.setText(f"Isolated: {name}")
        self.adjustSize()
