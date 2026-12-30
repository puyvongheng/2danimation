"""Reusable Card and ThumbnailCard components for dashboards, libraries, and galleries."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget


class Card(QFrame):
    """Clickable container card with title, subtitle, and hover border."""

    clicked = Signal()

    def __init__(
        self,
        title: str = "",
        subtitle: str = "",
        on_click: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setObjectName("UiCard")
        self.apply_theme_styles()
        self.vbox = QVBoxLayout(self)
        self.vbox.setContentsMargins(8, 8, 8, 8)
        self.vbox.setSpacing(4)
        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet("font-weight:600; font-size:12px; background:transparent;")
        self.sub_lbl = QLabel(subtitle)
        self.sub_lbl.setObjectName("UiCardSub")
        self.sub_lbl.setWordWrap(True)
        if title:
            self.vbox.addWidget(self.title_lbl)
        if subtitle:
            self.vbox.addWidget(self.sub_lbl)
        if on_click:
            self.clicked.connect(on_click)

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        bdr = "#CBD5E1" if light else "#334155"
        bg = "#FFFFFF" if light else "#181C24"
        sub = "#64748B" if light else "#94A3B8"
        self.setStyleSheet(
            f"QFrame#UiCard {{ background:{bg}; border:1px solid {bdr}; border-radius:0px; padding:6px; }}"
            "QFrame#UiCard:hover { border-color:#3B82F6; }"
            f"QLabel#UiCardSub {{ color:{sub}; font-size:10px; background:transparent; }}"
        )

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class ThumbnailCard(Card):
    """Card with a 16:9 cover image preview above title & subtitle."""

    def __init__(
        self,
        title: str = "",
        subtitle: str = "",
        pixmap: QPixmap | None = None,
        on_click: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(title, subtitle, on_click, parent)
        self.cover_lbl = QLabel()
        self.cover_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover_lbl.setMinimumHeight(90)
        self.cover_lbl.setObjectName("UiCardCover")
        from src.ui.theme import is_light_mode
        self.cover_lbl.setStyleSheet(
            f"background:{'#E2E8F0' if is_light_mode() else '#0f172a'}; border-radius:0px;"
        )
        if pixmap and not pixmap.isNull():
            self.set_pixmap(pixmap)
        self.vbox.insertWidget(0, self.cover_lbl)

    def set_pixmap(self, pm: QPixmap) -> None:
        self.cover_lbl.setPixmap(pm.scaled(220, 124, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
