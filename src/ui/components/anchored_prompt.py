"""Reusable anchored popup text prompt (replaces screen-centered QInputDialog.getText)."""
from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QDialog, QLabel, QLineEdit, QVBoxLayout, QWidget


class AnchoredTextPrompt(QDialog):
    """Lightweight popup dialog anchored directly below its trigger widget (never jumps to screen center)."""

    def __init__(
        self,
        parent: QWidget,
        prompt_label: str,
        default_text: str = "",
        placeholder: str = "",
        object_name: str = "anchoredTextPrompt",
    ) -> None:
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName(object_name)
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        bg = "#FFFFFF" if light else "#1B1F27"
        bdr = "#2563EB" if light else "#3B82F6"
        fg = "#475569" if light else "#9DA5B4"
        self.setStyleSheet(
            f"#{object_name} {{ background: {bg}; border: 1px solid {bdr}; border-radius: 0px; }}"
            f"QLabel {{ color: {fg}; font-size: 11px; background: transparent; }}"
            "QLineEdit { padding: 4px 6px; }"
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 8)
        lay.setSpacing(4)
        lay.addWidget(QLabel(prompt_label))

        self._edit = QLineEdit(default_text)
        if placeholder:
            self._edit.setPlaceholderText(placeholder)
        self._edit.setMinimumWidth(260)
        self._edit.selectAll()
        self._edit.returnPressed.connect(self.accept)
        lay.addWidget(self._edit)

    def position_near(self, anchor_widget: QWidget | None, fallback_pos: QPoint | None = None) -> None:
        """Position the popup neatly under anchor_widget while clamping within the available screen."""
        self.adjustSize()
        if anchor_widget is not None and anchor_widget.isVisible():
            pos = anchor_widget.mapToGlobal(QPoint(0, anchor_widget.height() + 2))
        elif fallback_pos is not None:
            pos = QPoint(fallback_pos)
        else:
            p = self.parentWidget()
            pos = p.mapToGlobal(QPoint(40, 40)) if p is not None else QPoint(100, 100)

        p_win = self.parentWidget()
        screen = p_win.screen().availableGeometry() if (p_win is not None and p_win.screen() is not None) else None
        if screen is not None:
            pos.setX(max(screen.left(), min(pos.x(), screen.right() - self.width())))
            pos.setY(max(screen.top(), min(pos.y(), screen.bottom() - self.height())))
        self.move(pos)

    @classmethod
    def ask(
        cls,
        parent: QWidget,
        prompt_label: str,
        default_text: str = "",
        *,
        anchor_widget: QWidget | None = None,
        fallback_pos: QPoint | None = None,
        placeholder: str = "",
        allow_empty: bool = False,
        object_name: str = "anchoredTextPrompt",
    ) -> str | None:
        """Show an anchored text prompt and return the entered string, or None if cancelled."""
        dlg = cls(
            parent,
            prompt_label,
            default_text=default_text,
            placeholder=placeholder,
            object_name=object_name,
        )
        dlg.position_near(anchor_widget, fallback_pos=fallback_pos)
        dlg._edit.setFocus()
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None
        val = dlg._edit.text().strip()
        if not val and not allow_empty:
            return default_text.strip() or None
        return val
