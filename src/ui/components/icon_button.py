"""Icon-only and tool-specific button components.

IconButton  — small square button with a QIcon, tooltip, and optional shortcut label.
ToolButton  — subclass for toolbar tool slots; tracks ToolType, fires on_advanced callback.
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QPushButton, QWidget


class IconButton(QPushButton):
    """Small icon-only button with a tooltip.

    Usage::

        btn = IconButton(icon=make_tool_icon("select"), tooltip="Select (V)",
                         size=32, checkable=True)
    """

    def __init__(
        self,
        icon: QIcon | None = None,
        tooltip: str = "",
        size: int = 32,
        checkable: bool = False,
        callback: Callable | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        if icon:
            self.setIcon(icon)
        self.setIconSize(QSize(size - 8, size - 8))
        self.setFixedSize(size, size)
        self.setCheckable(checkable)
        self.setToolTip(tooltip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFlat(True)
        if callback:
            self.clicked.connect(callback)


class ToolButton(QPushButton):
    """Toolbar tool button — double-click or right-click opens advanced options.

    Tracks a ``ToolType`` value and an ``on_advanced`` callback (opens a dialog
    or flyout menu for the tool).

    If ``flyout_items`` are provided the button will show an Illustrator-style
    flyout instead of on_advanced when long-pressed (> 400 ms) or right-clicked.
    """

    # small triangle indicator drawn at bottom-right if has flyout
    _HAS_FLYOUT_INDICATOR = True

    def __init__(
        self,
        tool,                              # ToolType
        on_advanced: Callable,
        flyout_items=None,                 # list[FlyoutItem] | None
        has_flyout: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._tool = tool
        self._on_advanced = on_advanced
        self._flyout_items = flyout_items or []
        self._has_flyout = has_flyout or bool(flyout_items)
        self._press_timer: QTimer | None = None

    # ------------------------------------------------------------------
    @property
    def tool(self):
        return self._tool

    def mousePressEvent(self, event) -> None:
        super().mousePressEvent(event)
        if event.button() == Qt.MouseButton.LeftButton and self._has_flyout:
            self._press_timer = QTimer(self)
            self._press_timer.setSingleShot(True)
            self._press_timer.timeout.connect(self._show_flyout)
            self._press_timer.start(400)

    def mouseReleaseEvent(self, event) -> None:
        if self._press_timer and self._press_timer.isActive():
            self._press_timer.stop()
            self._press_timer = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        super().mouseDoubleClickEvent(event)
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_advanced(self._tool)

    def contextMenuEvent(self, event) -> None:
        if self._has_flyout:
            self._show_flyout()
        else:
            self._on_advanced(self._tool)

    # ------------------------------------------------------------------
    def _show_flyout(self) -> None:
        from src.ui.components.dropdown import FlyoutMenu
        if not self._flyout_items:
            self._on_advanced(self._tool)
            return
        menu = FlyoutMenu(self._flyout_items, parent=None)
        pos = self.mapToGlobal(self.rect().topRight())
        menu.popup(pos, active_index=0)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if not self._has_flyout:
            return
        from PySide6.QtGui import QPainter
        from PySide6.QtCore import QPoint
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Draw small ▶ triangle indicator at bottom-right corner
        r = self.rect()
        size = 5
        x, y = r.right() - 1, r.bottom() - 1
        from PySide6.QtGui import QPolygon, QColor
        triangle = QPolygon([
            QPoint(x - size, y),
            QPoint(x, y - size),
            QPoint(x, y),
        ])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#aaaaaa"))
        p.drawPolygon(triangle)
        p.end()
