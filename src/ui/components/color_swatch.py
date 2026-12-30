"""Color swatch button components.

ColorSwatchButton   — simple colored square button (opens QColorDialog on click).
DraggableColorButton — same, but also supports drag & drop of hex color onto canvas.
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QMimeData, QPoint, Qt, Signal
from PySide6.QtGui import QColor, QDrag, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QPushButton, QWidget


class ColorSwatchButton(QPushButton):
    """Colored square button that shows QColorDialog on click.

    ``get_color`` → callable returning current hex color string (e.g. "#ff0000").
    ``set_color`` → callable accepting new hex color string.

    Usage::

        swatch = ColorSwatchButton(
            get_color=lambda: state.fill_color,
            set_color=lambda c: state.set_fill_color(c),
        )
    """

    color_changed = Signal(str)   # emits new hex color string

    def __init__(
        self,
        get_color: Callable[[], str],
        set_color: Callable[[str], None] | None = None,
        size: int = 22,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._get_color = get_color
        self._set_color = set_color
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked.connect(self._on_click)
        self.refresh()

    def refresh(self) -> None:
        """Re-draw the swatch with the current color."""
        hex_col = self._get_color()
        self.setStyleSheet(
            f"QPushButton {{ background:{hex_col}; border:1.5px solid #4a5080; "
            f"border-radius:0px; }}"
        )

    def _on_click(self) -> None:
        from PySide6.QtWidgets import QColorDialog
        c = QColorDialog.getColor(QColor(self._get_color()), self, "Pick color")
        if c.isValid():
            hex_col = c.name()
            if self._set_color:
                self._set_color(hex_col)
            self.color_changed.emit(hex_col)
            self.refresh()


class DraggableColorButton(QPushButton):
    """Color swatch that opens ColorDialog on click AND supports drag & drop (hex).

    Dragging the swatch deposits ``application/x-color-hex`` onto drop targets
    (e.g. the canvas viewport).

    Usage::

        btn = DraggableColorButton(get_color=lambda: state.fill_color)
        btn.clicked.connect(open_color_dialog)
    """

    def __init__(
        self,
        get_color: Callable[[], str],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._get_color = get_color
        self._press_pos: QPoint | None = None

    # ------------------------------------------------------------------
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if (
            self._press_pos is not None
            and (event.buttons() & Qt.MouseButton.LeftButton)
            and (
                event.position().toPoint() - self._press_pos
            ).manhattanLength() >= QApplication.startDragDistance()
        ):
            hex_col = self._get_color()
            mime = QMimeData()
            mime.setData("application/x-color-hex", hex_col.encode("utf-8"))
            mime.setText(hex_col)
            drag = QDrag(self)
            drag.setMimeData(mime)
            pm = QPixmap(18, 18)
            pm.fill(QColor(hex_col))
            drag.setPixmap(pm)
            self._press_pos = None
            self.setDown(False)
            drag.exec(Qt.DropAction.CopyAction)
            return
        super().mouseMoveEvent(event)
