"""CapCut-style Canvas Aspect Ratio & Size Picker Dialog."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.state.studio_state import StudioState
from src.ui.components.selectable_card import SelectableCardBase
from src.ui.components.spinner import MathSpinBox


# (key, label, width, height, icon_w_ratio, icon_h_ratio)
CANVAS_RATIO_PRESETS: list[tuple[str, str, int, int, float, float]] = [
    ("custom", "Custom", 0, 0, 1.0, 1.0),
    ("9:16", "9:16", 1080, 1920, 0.56, 1.0),
    ("16:9", "16:9", 1280, 720, 1.0, 0.58),
    ("1:1", "1:1", 1080, 1080, 0.80, 0.80),
    ("4:3", "4:3", 1440, 1080, 0.92, 0.70),
    ("3:4", "3:4", 1080, 1440, 0.70, 0.92),
    ("2.35:1", "2.35:1", 1920, 816, 1.08, 0.46),
]


def detect_ratio_label(width: int, height: int) -> str:
    """Return friendly ratio badge like '16:9' or 'Custom' for a canvas size."""
    if width <= 0 or height <= 0:
        return "Custom"
    r = width / float(height)
    checks = [
        ("9:16", 9.0 / 16.0),
        ("16:9", 16.0 / 9.0),
        ("1:1", 1.0),
        ("4:3", 4.0 / 3.0),
        ("3:4", 3.0 / 4.0),
        ("2.35:1", 2.35),
    ]
    for lbl, target in checks:
        if abs(r - target) < 0.04:
            return lbl
    return "Custom"


class _RatioCard(SelectableCardBase):
    """Theme-aware sharp square card with aspect-ratio icon (CapCut Ratio bar style)."""

    def __init__(
        self,
        key: str,
        label: str,
        iw: float,
        ih: float,
        selected: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(key, label, width=76, height=94, selected=selected, parent=parent)
        self.key = key
        self._iw = iw
        self._ih = ih

    def paintEvent(self, _e) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        card = QRectF(5.0, 5.0, 66.0, 66.0)
        self.paint_card_frame(
            p,
            card,
            selected_bg="#DBEAFE" if light else "#232730",
            selected_border="#2563EB" if light else "#E6EDF3",
        )

        cx, cy = card.center().x(), card.center().y()
        if light:
            fg = QColor("#1D4ED8") if self._selected else QColor("#334155")
        else:
            fg = QColor("#FFFFFF") if self._selected else QColor("#CBD5E1")
        p.setPen(QPen(fg, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)

        if self.key == "custom":
            s, c = 8.5, 4.0
            for sx, sy in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
                px, py = cx + sx * s, cy + sy * s
                p.drawLine(QPointF(px, py), QPointF(px - sx * c, py))
                p.drawLine(QPointF(px, py), QPointF(px, py - sy * c))
            p.drawLine(QPointF(cx - 4.0, cy + 4.0), QPointF(cx + 4.0, cy - 4.0))
        else:
            rw, rh = 22.0 * self._iw, 22.0 * self._ih
            p.drawRect(QRectF(cx - rw * 0.5, cy - rh * 0.5, rw, rh))

        self.paint_card_label(
            p,
            74.0,
            font_size=9,
            selected_color="#1D4ED8" if light else "#FFFFFF",
        )
        p.end()


class CanvasRatioDialog(QDialog):
    """Visual Canvas Size & Aspect Ratio selector with live apply."""

    def __init__(self, state: StudioState, viewport=None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._viewport = viewport
        self._syncing = False
        self.setWindowTitle("📐 Canvas Size & Aspect Ratio (ទំហំផ្ទាំង Canvas)")
        self.setFixedWidth(590)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(4)
        cur_ratio = detect_ratio_label(state.doc.width, state.doc.height)
        self._cards: dict[str, _RatioCard] = {}
        for key, lbl, _w, _h, iw, ih in CANVAS_RATIO_PRESETS:
            card = _RatioCard(key, lbl, iw, ih, selected=(key.lower() == cur_ratio.lower()))
            card.card_clicked.connect(self._on_pick_ratio)
            cards_row.addWidget(card)
            self._cards[key] = card
        root.addLayout(cards_row)

        # Custom Width x Height + Quick HD/FHD/4K toggle
        dim_row = QHBoxLayout()
        dim_row.addWidget(QLabel("Width:"))
        self._w_spin = MathSpinBox()
        self._w_spin.setRange(128, 7680)
        self._w_spin.setSingleStep(16)
        self._w_spin.setSuffix(" px")
        self._w_spin.setValue(int(state.doc.width))
        self._w_spin.valueChanged.connect(self._on_custom_dim_changed)
        dim_row.addWidget(self._w_spin)

        dim_row.addWidget(QLabel("Height:"))
        self._h_spin = MathSpinBox()
        self._h_spin.setRange(128, 7680)
        self._h_spin.setSingleStep(16)
        self._h_spin.setSuffix(" px")
        self._h_spin.setValue(int(state.doc.height))
        self._h_spin.valueChanged.connect(self._on_custom_dim_changed)
        dim_row.addWidget(self._h_spin)

        btn_swap = QPushButton("⇄ Swap")
        btn_swap.setToolTip("Swap Width and Height (Portrait ↔ Landscape)")
        btn_swap.clicked.connect(self._swap_dims)
        dim_row.addWidget(btn_swap)

        from PySide6.QtCore import QSize
        from src.ui.modern_icons import make_studio_icon
        btn_ok = QPushButton("Done")
        btn_ok.setIcon(make_studio_icon("check", color="#FFFFFF", size=13))
        btn_ok.setIconSize(QSize(13, 13))
        btn_ok.setStyleSheet(
            "QPushButton { background: #2563EB; color: #FFFFFF; font-weight: bold; padding: 4px 14px; border-radius: 0px; }"
            "QPushButton:hover { background: #3B82F6; }"
        )
        btn_ok.clicked.connect(self.accept)
        dim_row.addWidget(btn_ok)
        root.addLayout(dim_row)
        self.apply_theme_styles()

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        bg = "#F8FAFC" if light else "#14171D"
        fg = "#0F172A" if light else "#E6EDF3"
        self.setStyleSheet(f"QDialog {{ background: {bg}; color: {fg}; }} QLabel {{ color: {fg}; background: transparent; }}")
        for card in self._cards.values():
            card.update()

    def _apply_size(self, w: int, h: int) -> None:
        self._state.doc.width = max(128, int(w))
        self._state.doc.height = max(128, int(h))
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()
        if self._viewport is not None and hasattr(self._viewport, "reset_view"):
            self._viewport.reset_view()

    def _on_pick_ratio(self, key: str) -> None:
        for k, card in self._cards.items():
            card.set_selected(k == key)
        if key == "custom":
            self._w_spin.setFocus()
            return
        for k, _lbl, pw, ph, _iw, _ih in CANVAS_RATIO_PRESETS:
            if k == key and pw > 0 and ph > 0:
                self._syncing = True
                self._w_spin.setValue(pw)
                self._h_spin.setValue(ph)
                self._syncing = False
                self._apply_size(pw, ph)
                break

    def _on_custom_dim_changed(self) -> None:
        if self._syncing:
            return
        w, h = int(self._w_spin.value()), int(self._h_spin.value())
        det = detect_ratio_label(w, h)
        for k, card in self._cards.items():
            card.set_selected(k.lower() == det.lower())
        self._apply_size(w, h)

    def _swap_dims(self) -> None:
        w, h = int(self._w_spin.value()), int(self._h_spin.value())
        self._syncing = True
        self._w_spin.setValue(h)
        self._h_spin.setValue(w)
        self._syncing = False
        self._on_custom_dim_changed()
