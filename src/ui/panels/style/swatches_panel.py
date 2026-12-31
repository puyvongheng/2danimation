"""Swatches panel with built-in palettes and Moho swatch PNG presets."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget
)

from src.state.studio_state import StudioState
from src.ui.modern_icons import make_studio_icon

_PALETTE_CACHE: dict[str, list[str]] = {}


_DEFAULT_SWATCHES = [
    "#ffffff", "#000000", "#ef4444", "#f97316", "#f59e0b", "#eab308", "#84cc16", "#22c55e",
    "#10b981", "#14b8a6", "#06b6d4", "#0ea5e9", "#3b82f6", "#6366f1", "#8b5cf6", "#a855f7",
    "#d946ef", "#ec4899", "#f43f5e", "#d6d3d1", "#a8a29e", "#78716c", "#57534e", "#292524",
    "#1e293b", "#334155", "#475569", "#64748b", "#94a3b8", "#cbd5e1", "#e2e8f0", "#f1f5f9",
]


class SwatchesPanel(QWidget):
    """Illustrator-style Swatches panel with Recent Colors and Swatch Tiles grid."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._target = "fill"
        self._recent: list[str] = ["#4fc3f7", "#ff7043", "#ffffff", "#000000"]

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        # Target toggle (Fill / Stroke)
        t_row = QHBoxLayout()
        t_row.setSpacing(6)
        t_lbl = QLabel("Apply to:")
        t_lbl.setStyleSheet("font-size: 11px; font-weight: 600;")
        t_row.addWidget(t_lbl)
        self._fill_t = QPushButton("Fill")
        self._fill_t.setIcon(make_studio_icon("color_tag", size=12))
        self._fill_t.setIconSize(QSize(12, 12))
        self._stroke_t = QPushButton("Stroke")
        self._stroke_t.setIcon(make_studio_icon("sliders", size=12))
        self._stroke_t.setIconSize(QSize(12, 12))
        for b, tgt in ((self._fill_t, "fill"), (self._stroke_t, "stroke")):
            b.setCheckable(True)
            b.setFixedHeight(22)
            b.clicked.connect(lambda _c=False, t=tgt: self._set_target(t))
            t_row.addWidget(b)
        self._fill_t.setChecked(True)
        t_grp = QButtonGroup(self)
        t_grp.setExclusive(True)
        t_grp.addButton(self._fill_t)
        t_grp.addButton(self._stroke_t)
        t_row.addStretch()
        root.addLayout(t_row)

        rec_lbl = QLabel("Recent Colors")
        rec_lbl.setStyleSheet("font-size: 11px; font-weight: 600;")
        root.addWidget(rec_lbl)

        self._recent_row = QHBoxLayout()
        self._recent_row.setSpacing(4)
        root.addLayout(self._recent_row)
        self._rebuild_recent()

        sw_row = QHBoxLayout()
        sw_lbl = QLabel("Palette:")
        sw_lbl.setStyleSheet("font-size: 11px; font-weight: 600;")
        sw_row.addWidget(sw_lbl)
        self._palette_cb = QComboBox()
        self._palette_cb.setFixedHeight(22)
        self._palette_cb.addItem("Default", "")
        res_root = Path(__file__).resolve().parents[4] / "assets" / "Resources" / "Support"
        for sub in ("Common/Swatches", "Pro/Swatches"):
            sdir = res_root / sub
            if sdir.is_dir():
                for png in sorted(sdir.glob("*.png")):
                    self._palette_cb.addItem(png.stem, str(png))
        self._palette_cb.currentIndexChanged.connect(lambda _i: self._rebuild_swatch_grid())
        sw_row.addWidget(self._palette_cb, 1)
        pin_btn = QPushButton()
        pin_btn.setIcon(make_studio_icon("plus", size=12))
        pin_btn.setIconSize(QSize(12, 12))
        pin_btn.setFixedSize(24, 22)
        pin_btn.setToolTip("Pin active Fill/Stroke color to Recent Colors")
        pin_btn.clicked.connect(self._pin_active_color)
        sw_row.addWidget(pin_btn)
        root.addLayout(sw_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        grid_host = QWidget()
        self._swatch_grid = QGridLayout(grid_host)
        self._swatch_grid.setContentsMargins(2, 2, 2, 2)
        self._swatch_grid.setSpacing(3)
        self._rebuild_swatch_grid()

        scroll.setWidget(grid_host)
        root.addWidget(scroll, 1)

    def _pin_active_color(self) -> None:
        hx = (
            self._state.active_stroke_color
            if self._target == "stroke"
            else self._state.active_fill_color
        )
        if hx:
            if hx in self._recent:
                self._recent.remove(hx)
            self._recent.insert(0, hx)
            self._recent = self._recent[:8]
            self._rebuild_recent()

    def _sample_swatch_image(self, path_str: str) -> list[str]:
        if not path_str:
            return list(_DEFAULT_SWATCHES)
        cached = _PALETTE_CACHE.get(path_str)
        if cached is not None:
            return cached
        img = QImage(path_str)
        if img.isNull():
            return list(_DEFAULT_SWATCHES)
        colors: list[str] = []
        seen: set[str] = set()
        cols = min(8, max(1, img.width()))
        rows = min(8, max(1, img.height()))
        for r in range(rows):
            y = int((r + 0.5) * img.height() / rows)
            for c in range(cols):
                x = int((c + 0.5) * img.width() / cols)
                qc = img.pixelColor(x, y)
                if qc.alpha() > 20:
                    hx = qc.name()
                    if hx not in seen:
                        seen.add(hx)
                        colors.append(hx)
                        if len(colors) >= 32:
                            _PALETTE_CACHE[path_str] = colors
                            return colors
        result = colors or list(_DEFAULT_SWATCHES)
        _PALETTE_CACHE[path_str] = result
        return result

    def _rebuild_swatch_grid(self) -> None:
        while self._swatch_grid.count():
            it = self._swatch_grid.takeAt(0)
            if it.widget() is not None:
                it.widget().deleteLater()

        none_btn = QPushButton("/")
        none_btn.setFixedSize(22, 22)
        none_btn.setToolTip("None (Transparent)")
        none_btn.setStyleSheet(
            "background: #ffffff; color: #e53935; font-weight: bold; border: 1px solid #64748b; padding: 0px;"
        )
        none_btn.clicked.connect(lambda: self._state.set_color_mode_on_selection("none", self._target))
        self._swatch_grid.addWidget(none_btn, 0, 0)

        swatches = self._sample_swatch_image(str(self._palette_cb.currentData() or ""))
        for idx, hex_col in enumerate(swatches, start=1):
            btn = QPushButton()
            btn.setFixedSize(22, 22)
            btn.setToolTip(hex_col)
            btn.setStyleSheet(
                f"background-color: {hex_col}; border: 1px solid #475569; border-radius: 0px; padding: 0px;"
            )
            btn.clicked.connect(lambda _c=False, c=hex_col: self._apply_swatch(c))
            self._swatch_grid.addWidget(btn, idx // 8, idx % 8)

    def _set_target(self, target: str) -> None:
        self._target = target

    def _apply_swatch(self, hex_col: str) -> None:
        self._state.apply_color_to_selection(hex_col, target=self._target)
        if hex_col in self._recent:
            self._recent.remove(hex_col)
        self._recent.insert(0, hex_col)
        self._recent = self._recent[:8]
        self._rebuild_recent()

    def _rebuild_recent(self) -> None:
        while self._recent_row.count():
            it = self._recent_row.takeAt(0)
            if it.widget() is not None:
                it.widget().deleteLater()
        for hex_col in self._recent:
            b = QPushButton()
            b.setFixedSize(22, 22)
            b.setToolTip(hex_col)
            b.setStyleSheet(f"background-color: {hex_col}; border: 1px solid #475569; border-radius: 0px; padding: 0px;")
            b.clicked.connect(lambda _c=False, c=hex_col: self._apply_swatch(c))
            self._recent_row.addWidget(b)
        self._recent_row.addStretch()
