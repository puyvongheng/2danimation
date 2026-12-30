"""Lightweight floating ToastNotification widget."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLabel, QWidget


class ToastNotification(QLabel):
    """Auto-hiding floating status pill inside a parent window."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet(
            "background:rgba(30, 41, 59, 230); color:#f8fafc; "
            "border:1px solid #3b82f6; border-radius:0px; "
            "padding:6px 14px; font-size:12px; font-weight:600;"
        )
        self.hide()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def show_message(self, text: str, duration_ms: int = 2000) -> None:
        self.setText(text)
        self.adjustSize()
        p = self.parentWidget()
        if p is not None:
            x = max(12, (p.width() - self.width()) // 2)
            y = max(12, p.height() - self.height() - 28)
            self.move(x, y)
        self.show()
        self.raise_()
        self._timer.start(duration_ms)
