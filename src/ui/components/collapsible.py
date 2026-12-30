"""Collapsible section widget — click header to expand/collapse body content."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget


class CollapsibleSection(QWidget):
    """Reusable collapsible panel section with clickable ▾/▸ header.

    Usage::

        sec = CollapsibleSection("Transform", expanded=True)
        layout = QVBoxLayout(sec.content)
        layout.addWidget(some_widget)
    """

    def __init__(
        self,
        title: str,
        expanded: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._title_text = title
        self._expanded = expanded

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 2)
        root.setSpacing(2)

        self.header_btn = QPushButton()
        self.header_btn.setObjectName("CollapsibleHeader")
        self.header_btn.setCheckable(True)
        self.header_btn.setChecked(expanded)
        self.header_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.header_btn.toggled.connect(self.set_expanded)
        root.addWidget(self.header_btn)

        self.content = QWidget()
        self.content.setVisible(expanded)
        root.addWidget(self.content)
        self._sync_title()

    # ------------------------------------------------------------------
    def _sync_title(self) -> None:
        arrow = "▾" if self._expanded else "▸"
        self.header_btn.setText(f"{arrow} {self._title_text}")

    def set_expanded(self, expanded: bool) -> None:
        self._expanded = expanded
        self.content.setVisible(expanded)
        self._sync_title()

    def toggle(self) -> None:
        self.set_expanded(not self._expanded)

    @property
    def is_expanded(self) -> bool:
        return self._expanded
