"""Dropdown and flyout menu components.

DropdownMenu  — a styled QComboBox-like popup (can hold arbitrary widgets).
FlyoutMenu    — Illustrator-style long-press tool flyout (vertical list of tool rows).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from PySide6.QtCore import QPoint, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QFontMetrics, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


# ---------------------------------------------------------------------------
# DropdownMenu — lightweight styled popup list
# ---------------------------------------------------------------------------


class DropdownMenu(QWidget):
    """A frameless popup that shows a list of labelled action buttons.

    Example::

        menu = DropdownMenu([
            ("Rename",  rename_fn),
            ("Delete",  delete_fn),
            ("---",     None),          # separator
            ("Export",  export_fn),
        ], parent=self)
        menu.popup(self.mapToGlobal(self.rect().bottomLeft()))
    """

    def __init__(
        self,
        items: list[tuple[str, Callable | None]],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        d_bg = "#FFFFFF" if light else "#12151B"
        d_bd = "#CBD5E1" if light else "#2E3440"
        d_fg = "#0F172A" if light else "#E6EDF3"
        d_sep = "#E2E8F0" if light else "#3b4166"
        d_hov = "#DBEAFE" if light else "#1E3A8A"
        d_hfg = "#1E3A8A" if light else "#FFFFFF"
        self.setStyleSheet(f"""
            QWidget#DropdownBody {{
                background: {d_bg};
                border: 1px solid {d_bd};
                border-radius: 0px;
            }}
            QPushButton#DropItem {{
                background: transparent;
                color: {d_fg};
                text-align: left;
                padding: 5px 12px;
                border: none;
                border-radius: 0px;
                font-size: 12px;
            }}
            QPushButton#DropItem:hover {{ background: {d_hov}; color: {d_hfg}; }}
        """)

        body = QWidget(self)
        body.setObjectName("DropdownBody")
        vbox = QVBoxLayout(body)
        vbox.setContentsMargins(4, 6, 4, 6)
        vbox.setSpacing(1)

        for label, callback in items:
            if label == "---":
                sep = QWidget()
                sep.setFixedHeight(1)
                sep.setStyleSheet(f"background:{d_sep};")
                vbox.addWidget(sep)
            else:
                btn = QPushButton(label)
                btn.setObjectName("DropItem")
                btn.setFlat(True)
                if callback:
                    btn.clicked.connect(lambda _=False, cb=callback: (cb(), self.close()))
                else:
                    btn.setEnabled(False)
                vbox.addWidget(btn)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(body)
        self.adjustSize()

    def popup(self, global_pos: QPoint) -> None:
        """Show the menu at a global screen position."""
        self.move(global_pos)
        self.show()
        self.raise_()


# ---------------------------------------------------------------------------
# FlyoutMenu — Illustrator-style tool flyout (long-press or right-click)
# ---------------------------------------------------------------------------


@dataclass
class FlyoutItem:
    """One row in a tool flyout."""
    label: str
    shortcut: str = ""
    icon: QIcon | QPixmap | None = None
    callback: Callable | None = None


class FlyoutMenu(QWidget):
    """Adobe Illustrator-style vertical tool flyout popup.

    Shows on long-press (> 400 ms) or right-click on a tool button.
    Each row: [icon] [label]  [(shortcut)] with an orange dot on the active row.

    Example::

        flyout = FlyoutMenu([
            FlyoutItem("Eraser Tool",        "(Shift+E)", callback=lambda: state.set_tool(ERASER)),
            FlyoutItem("Scissors Tool",      "(C)",       callback=lambda: state.set_tool(DELETE_EDGE)),
            FlyoutItem("Knife",              "",          callback=...),
        ])
        flyout.popup(global_pos, active_index=0)
    """

    _ITEM_H = 30
    _WIDTH = 220

    def __init__(
        self,
        items: list[FlyoutItem],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._items = items
        self._active = 0

        from src.ui.theme import is_light_mode
        light = is_light_mode()
        f_bg = "#FFFFFF" if light else "#1e2130"
        f_bd = "#CBD5E1" if light else "#4a5080"
        f_fg = "#0F172A" if light else "#d0d5dd"
        f_hov = "#DBEAFE" if light else "#2d3560"
        f_hfg = "#1E3A8A" if light else "#ffffff"
        f_act = "#C2410C" if light else "#ff8c00"
        self.setStyleSheet(f"""
            QWidget#FlyoutBody {{
                background: {f_bg};
                border: 1px solid {f_bd};
                border-radius: 0px;
            }}
            QPushButton#FlyRow {{
                background: transparent;
                color: {f_fg};
                text-align: left;
                padding: 4px 12px 4px 10px;
                border: none;
                border-radius: 0px;
                font-size: 12px;
            }}
            QPushButton#FlyRow:hover {{ background: {f_hov}; color: {f_hfg}; }}
            QPushButton#FlyRow[active="true"] {{ color: {f_act}; font-weight: 600; }}
        """)

        body = QWidget(self)
        body.setObjectName("FlyoutBody")
        body.setFixedWidth(self._WIDTH)
        vbox = QVBoxLayout(body)
        vbox.setContentsMargins(4, 6, 4, 6)
        vbox.setSpacing(1)

        self._btns: list[QPushButton] = []
        for i, item in enumerate(items):
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(0)

            btn = QPushButton()
            btn.setObjectName("FlyRow")
            btn.setFlat(True)
            btn.setFixedHeight(self._ITEM_H)
            if item.icon is not None:
                btn.setIcon(QIcon(item.icon) if isinstance(item.icon, QPixmap) else item.icon)
                btn.setIconSize(QSize(18, 18))
            if item.shortcut:
                btn.setText(f"  {item.label}   {item.shortcut}")
            else:
                btn.setText(f"  {item.label}")

            if item.callback:
                btn.clicked.connect(lambda _=False, cb=item.callback: (cb(), self.close()))

            self._btns.append(btn)
            vbox.addWidget(btn)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(body)
        self.adjustSize()

    def popup(self, global_pos: QPoint, active_index: int = 0) -> None:
        """Show flyout at global_pos, highlighting active_index row in orange."""
        self._active = active_index
        for i, btn in enumerate(self._btns):
            btn.setProperty("active", i == active_index)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.move(global_pos)
        self.show()
        self.raise_()
        self.activateWindow()

    def set_active(self, index: int) -> None:
        self._active = index
        for i, btn in enumerate(self._btns):
            btn.setProperty("active", i == index)
            btn.style().unpolish(btn)
            btn.style().polish(btn)


class DropdownButton(QPushButton):
    """Sharp-bordered dropdown button matching the active Dark/Light theme."""

    def __init__(
        self,
        label: str,
        items: list[tuple[str, Callable | None]],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(label, parent)
        self._items = items
        self.setFixedHeight(24)
        self.apply_theme_styles()
        self.clicked.connect(self._open_popup)

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        bg = "#FFFFFF" if light else "#12151B"
        bdr = "#CBD5E1" if light else "#2E3440"
        fg = "#0F172A" if light else "#E6EDF3"
        self.setStyleSheet(
            f"QPushButton {{ background-color: {bg}; border: 1px solid {bdr}; "
            f"border-radius: 0px; padding: 0px 26px 0px 8px; font-size: 11px; color: {fg}; text-align: left; }}"
            "QPushButton:hover { border-color: #3B82F6; }"
        )

    def set_label(self, label: str) -> None:
        self.setText(label)

    def paintEvent(self, event) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        sep_x = w - 20
        p.setPen(QPen(QColor("#CBD5E1" if light else "#232834"), 1.0))
        p.drawLine(sep_x, 2, sep_x, h - 3)
        cx = w - 10.0
        cy = h * 0.5 + 1.5
        p.setPen(QPen(QColor("#475569" if light else "#CBD5E1"), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawLine(QPoint(int(cx - 4), int(cy - 3)), QPoint(int(cx), int(cy + 1)))
        p.drawLine(QPoint(int(cx), int(cy + 1)), QPoint(int(cx + 4), int(cy - 3)))
        p.end()

    def _open_popup(self) -> None:
        menu = DropdownMenu(self._items, parent=self)
        menu.popup(self.mapToGlobal(self.rect().bottomLeft()))
