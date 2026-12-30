"""FlowLayout — responsive wrapping layout (like CSS flex-wrap / Flutter Wrap).

Items flow left-to-right and wrap to the next line when the row is full.
No horizontal scrollbar needed.

Usage::

    container = QWidget()
    layout = FlowLayout(container, margin=4, spacing=6)
    for chip in chips:
        layout.addWidget(chip)
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QLayout, QWidget


class FlowLayout(QLayout):
    """Responsive wrapping layout — zero horizontal scrolling needed."""

    def __init__(
        self,
        parent: QWidget | None = None,
        margin: int = 0,
        spacing: int = 4,
    ) -> None:
        super().__init__(parent)
        self.setContentsMargins(margin, margin, margin, margin)
        self._spacing = spacing
        self._items: list = []

    # QLayout interface -------------------------------------------------
    def addItem(self, item) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self) -> Qt.Orientation:
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize(0, 0)
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        size += QSize(m.left() + m.right(), m.top() + m.bottom())
        return size

    # ------------------------------------------------------------------
    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        m = self.contentsMargins()
        eff = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line_h = eff.x(), eff.y(), 0
        row_items: list[tuple] = []

        def _flush_row(ry: int, rh: int, items: list[tuple]) -> None:
            if test_only:
                return
            for it, ix, isz in items:
                iy = ry + max(0, (rh - isz.height()) // 2)
                it.setGeometry(QRect(QPoint(ix, iy), isz))

        for item in self._items:
            sz = item.sizeHint()
            next_x = x + sz.width() + self._spacing
            if next_x - self._spacing > eff.right() and line_h > 0:
                _flush_row(y, line_h, row_items)
                row_items.clear()
                x = eff.x()
                y += line_h + self._spacing
                next_x = x + sz.width() + self._spacing
                line_h = 0
            row_items.append((item, x, sz))
            x = next_x
            line_h = max(line_h, sz.height())
        _flush_row(y, line_h, row_items)
        return y + line_h - rect.y() + m.bottom()
