"""Tag and status-label pill components.

TagPill   — clickable coloured pill (filter tags, layer labels, etc.)
StatusTag — read-only status badge (like "Active", "Draft", "Done")
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLabel, QPushButton, QWidget


class TagPill(QPushButton):
    """Rounded, selectable tag pill button.

    Usage::

        tag = TagPill("Motion Blur", color="#7aa2f7")
        tag.toggled.connect(on_tag_toggle)
    """

    def __init__(
        self,
        text: str,
        color: str = "#7aa2f7",
        selected: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self.setObjectName("TagPill")
        self.setCheckable(True)
        self.setChecked(selected)
        self._color = color
        self._apply_style()
        self.toggled.connect(lambda _: self._apply_style())

    def _apply_style(self) -> None:
        if self.isChecked():
            self.setStyleSheet(
                f"QPushButton#TagPill {{ background:{self._color}; color:#0d0f1a; "
                f"border:none; border-radius:0px; padding:2px 10px; "
                f"font-size:10px; font-weight:600; }}"
            )
        else:
            self.setStyleSheet(
                f"QPushButton#TagPill {{ background:transparent; color:{self._color}; "
                f"border:1px solid {self._color}; border-radius:0px; padding:2px 10px; "
                f"font-size:10px; font-weight:600; }}"
            )

    def set_color(self, color: str) -> None:
        self._color = color
        self._apply_style()


class StatusTag(QLabel):
    """Non-interactive read-only status badge.

    Example colour presets:
        "done"    → green   (#22c55e)
        "draft"   → yellow  (#facc15)
        "review"  → blue    (#7aa2f7)
        "blocked" → red     (#f87171)
        custom hex string also accepted.

    Usage::

        badge = StatusTag("Published", status="done")
    """

    _PRESETS: dict[str, tuple[str, str]] = {
        "done":    ("#22c55e", "#052e16"),
        "draft":   ("#facc15", "#1a1600"),
        "review":  ("#7aa2f7", "#0d1740"),
        "blocked": ("#f87171", "#1a0000"),
        "active":  ("#34d399", "#022c22"),
        "paused":  ("#94a3b8", "#1e293b"),
    }

    def __init__(
        self,
        text: str,
        status: str = "draft",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self.setObjectName("StatusTag")
        self._status = status
        self._apply_style()

    def _apply_style(self) -> None:
        bg, fg = self._PRESETS.get(self._status, (self._status, "#ffffff"))
        self.setStyleSheet(
            f"QLabel#StatusTag {{ background:{bg}; color:{fg}; "
            f"border-radius:0px; padding:2px 9px; "
            f"font-size:10px; font-weight:600; }}"
        )
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def set_status(self, status: str) -> None:
        self._status = status
        self._apply_style()

    def set_text_and_status(self, text: str, status: str) -> None:
        self.setText(text)
        self.set_status(status)
