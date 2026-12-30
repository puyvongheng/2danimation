"""Fast, consistent hover tooltip helper for all tools, buttons, and dock title buttons."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QAbstractButton, QApplication, QToolTip, QWidget

from src.ui.i18n import get_saved_language, localize_text

_BUILTIN_OBJECT_TIPS: dict[str, tuple[str, str]] = {
    "qt_dockwidget_closebutton": ("Close Panel", "បិទផ្ទាំង"),
    "qt_dockwidget_floatbutton": ("Float / Dock Panel", "ផ្តាច់ / ភ្ជាប់ផ្ទាំង"),
}


class ToolTipHelper(QObject):
    """Global event filter that shows crisp hover tooltips after 160ms on any tool/button."""

    def __init__(self, delay_ms: int = 160, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._delay_ms = delay_ms
        self._target: QWidget | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._show_now)

    @staticmethod
    def resolve_tooltip(w: QWidget) -> str:
        cur: QWidget | None = w
        lang = get_saved_language()
        while cur is not None:
            oname = cur.objectName()
            if oname in _BUILTIN_OBJECT_TIPS:
                en, km = _BUILTIN_OBJECT_TIPS[oname]
                if lang == "en":
                    return en
                if lang == "km":
                    return km
                return f"{en} ({km})"
            tip = cur.toolTip().strip()
            if tip:
                return localize_text(tip, lang)
            if isinstance(cur, QAbstractButton):
                txt = cur.text().replace("&", "").lstrip("▾▸ ").strip()
                if txt and len(txt) <= 48:
                    return localize_text(txt, lang)
            cur = cur.parentWidget()
        return ""

    def _show_now(self) -> None:
        w = self._target
        if w is None or not w.isVisible() or not w.underMouse():
            return
        tip = self.resolve_tooltip(w)
        if tip:
            QToolTip.showText(QCursor.pos(), tip, w)

    _ENTER_EVENTS = frozenset((QEvent.Type.Enter, QEvent.Type.HoverEnter))
    _LEAVE_EVENTS = frozenset((QEvent.Type.Leave, QEvent.Type.HoverLeave, QEvent.Type.MouseButtonPress, QEvent.Type.Hide))
    _TOOLTIP_EVENT = QEvent.Type.ToolTip
    _WATCHED_EVENTS = _ENTER_EVENTS | _LEAVE_EVENTS | frozenset((_TOOLTIP_EVENT,))

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        etype = event.type()
        if etype in self._WATCHED_EVENTS and isinstance(obj, QWidget):
            if etype in self._ENTER_EVENTS:
                if self.resolve_tooltip(obj):
                    self._target = obj
                    self._timer.start(self._delay_ms)
            elif etype in self._LEAVE_EVENTS:
                if self._target is obj:
                    self._timer.stop()
                    self._target = None
                QToolTip.hideText()
            elif etype == self._TOOLTIP_EVENT:
                tip = self.resolve_tooltip(obj)
                if tip:
                    QToolTip.showText(QCursor.pos(), tip, obj)
                    return True
        return super().eventFilter(obj, event)


def install_tooltip_helper(app: QApplication | None = None, delay_ms: int = 160) -> ToolTipHelper | None:
    """Install a singleton ToolTipHelper on the QApplication."""
    qapp = app or QApplication.instance()
    if qapp is None:
        return None
    existing = qapp.findChild(ToolTipHelper, "_global_tooltip_helper")
    if existing is not None:
        return existing
    helper = ToolTipHelper(delay_ms=delay_ms, parent=qapp)
    helper.setObjectName("_global_tooltip_helper")
    qapp.installEventFilter(helper)
    return helper
