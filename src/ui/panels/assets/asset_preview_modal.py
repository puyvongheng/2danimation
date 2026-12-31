"""Dedicated Live Preview & Motion Inspector Modal for Library Animated Assets."""
from __future__ import annotations

import time

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from src.core.presets.asset_motion_specs import AssetMotionSpec
from src.ui.modern_icons import make_studio_icon
from src.ui.panels.assets.live_asset_canvas import PREVIEW_BACKGROUNDS, LiveAssetCanvas
from src.ui.theme import is_light_mode


class AssetPreviewModal(QDialog):
    """Modal inspector showing live motion preview, backgrounds, fine speed, and CSS keyframes."""

    add_requested = Signal(str)

    def __init__(
        self,
        key: str,
        label: str,
        spec: AssetMotionSpec | None,
        fallback_pixmap: QPixmap | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._key = key
        self._spec = spec
        self._playing = True
        self._speed = 1.0
        self._phase = 0.0
        self._last_tick = time.monotonic()

        self.setWindowTitle(f"Live Preview & Motion Inspector — {label}")
        self.setModal(True)
        self.resize(740, 520)

        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._on_tick)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # Header row: title + description + close button
        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self._title_lbl = QLabel(label)
        self._title_lbl.setObjectName("InspectorTitle")
        title_col.addWidget(self._title_lbl)
        desc = spec.description if spec is not None else "Static studio asset preview."
        self._desc_lbl = QLabel(desc)
        self._desc_lbl.setObjectName("InspectorDesc")
        self._desc_lbl.setWordWrap(True)
        title_col.addWidget(self._desc_lbl)
        hdr.addLayout(title_col, stretch=1)

        close_btn = QPushButton()
        close_btn.setIcon(make_studio_icon("close", size=14))
        close_btn.setFixedSize(28, 28)
        close_btn.setToolTip("Close Inspector")
        close_btn.clicked.connect(self.reject)
        hdr.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignTop)
        root.addLayout(hdr)

        # Main live preview stage frame
        stage_frame = QFrame()
        stage_frame.setObjectName("InspectorStageFrame")
        sf_lay = QVBoxLayout(stage_frame)
        sf_lay.setContentsMargins(0, 0, 0, 0)
        self._canvas = LiveAssetCanvas(
            kind=spec.kind if spec is not None else None,
            fallback_pixmap=fallback_pixmap,
            background="Dark",
            scale_mul=1.0,
            parent=stage_frame,
        )
        self._canvas.setMinimumHeight(250)
        sf_lay.addWidget(self._canvas)
        root.addWidget(stage_frame, stretch=1)

        # Controls bar: Pause/Play | Speed slider (0.2x - 3.0x) | Background switcher
        ctrl = QHBoxLayout()
        ctrl.setSpacing(8)

        self._play_btn = QPushButton("Pause")
        self._play_btn.setIcon(make_studio_icon("pause", size=13))
        self._play_btn.setIconSize(QSize(13, 13))
        self._play_btn.setCheckable(True)
        self._play_btn.setChecked(True)
        self._play_btn.clicked.connect(self._toggle_play)
        ctrl.addWidget(self._play_btn)

        ctrl.addWidget(QLabel("Speed:"))
        self._speed_slider = QSlider(Qt.Orientation.Horizontal)
        self._speed_slider.setRange(2, 30)  # 0.2x .. 3.0x
        self._speed_slider.setValue(10)
        self._speed_slider.setFixedWidth(150)
        self._speed_slider.valueChanged.connect(self._on_speed_changed)
        ctrl.addWidget(self._speed_slider)

        self._speed_lbl = QLabel("1.0x")
        self._speed_lbl.setObjectName("SpeedReadout")
        self._speed_lbl.setFixedWidth(38)
        ctrl.addWidget(self._speed_lbl)

        ctrl.addStretch()

        self._bg_btns: dict[str, QPushButton] = {}
        for mode in PREVIEW_BACKGROUNDS:
            b = QPushButton(mode)
            b.setCheckable(True)
            b.setChecked(mode == "Dark")
            b.clicked.connect(lambda _c=False, m=mode: self._set_background(m))
            self._bg_btns[mode] = b
            ctrl.addWidget(b)
        root.addLayout(ctrl)

        # CSS Keyframes readout
        css_text = (
            spec.css_keyframes
            if (spec is not None and spec.css_keyframes)
            else "/* Static asset — no looping CSS keyframes defined. */"
        )
        self._css_edit = QPlainTextEdit()
        self._css_edit.setObjectName("CssKeyframesBox")
        self._css_edit.setReadOnly(True)
        self._css_edit.setPlainText(css_text)
        self._css_edit.setFixedHeight(112)
        root.addWidget(self._css_edit)

        # Footer buttons: Add to Scene | Copy CSS Keyframes
        foot = QHBoxLayout()
        add_btn = QPushButton("Add to Scene")
        add_btn.setIcon(make_studio_icon("plus", size=14))
        add_btn.setIconSize(QSize(14, 14))
        add_btn.clicked.connect(self._on_add_clicked)
        foot.addWidget(add_btn)
        foot.addStretch()

        self._copy_btn = QPushButton("Copy CSS Keyframes")
        self._copy_btn.setObjectName("CopyCssBtn")
        self._copy_btn.setIcon(make_studio_icon("copy", size=14))
        self._copy_btn.setIconSize(QSize(14, 14))
        self._copy_btn.clicked.connect(self._copy_css)
        foot.addWidget(self._copy_btn)
        root.addLayout(foot)

        self._apply_styles()
        self._timer.start()

    def _apply_styles(self) -> None:
        light = is_light_mode()
        bg = "#F8FAFC" if light else "#141922"
        panel = "#FFFFFF" if light else "#1A202C"
        btn_bg = "#FFFFFF" if light else "#222936"
        border = "#CBD5E1" if light else "#2A3240"
        fg = "#0F172A" if light else "#F1F5F9"
        sub = "#475569" if light else "#94A3B8"
        self.setStyleSheet(
            f"QDialog {{ background-color: {bg}; color: {fg}; }}"
            f"#InspectorTitle {{ font-family: 'Inter', 'Kantumruy Pro', sans-serif; font-size: 15px; font-weight: 700; color: {fg}; }}"
            f"#InspectorDesc {{ font-family: 'Inter', 'Kantumruy Pro', sans-serif; font-size: 12px; color: {sub}; }}"
            f"#InspectorStageFrame {{ border: 1px solid {border}; border-radius: 6px; background-color: #0F131A; }}"
            f"#SpeedReadout {{ color: #60A5FA; font-family: 'JetBrains Mono', 'Consolas', monospace; font-size: 12px; font-weight: 600; }}"
            f"QLabel {{ color: {sub}; font-size: 12px; }}"
            f"QPushButton {{ background-color: {btn_bg}; color: {fg}; border: 1px solid {border}; border-radius: 5px; padding: 5px 10px; font-size: 12px; }}"
            "QPushButton:hover { border-color: #3B82F6; }"
            "QPushButton:checked { background-color: #2563EB; color: #FFFFFF; border-color: #3B82F6; font-weight: 600; }"
            f"QPlainTextEdit#CssKeyframesBox {{ background-color: {panel}; color: {'#0F172A' if light else '#E2E8F0'}; border: 1px solid {border}; border-radius: 6px; font-family: 'JetBrains Mono', 'Consolas', monospace; font-size: 11px; padding: 6px; }}"
            "QSlider::groove:horizontal { height: 5px; background: #2A3240; border-radius: 2px; }"
            "QSlider::sub-page:horizontal { background: #2563EB; border-radius: 2px; }"
            "QSlider::handle:horizontal { width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; background: #3B82F6; border: 1px solid #93C5FD; }"
        )

    def _toggle_play(self) -> None:
        self._playing = self._play_btn.isChecked()
        self._play_btn.setText("Pause" if self._playing else "Play")
        self._play_btn.setIcon(make_studio_icon("pause" if self._playing else "play", size=13))
        self._last_tick = time.monotonic()

    def _on_speed_changed(self, raw: int) -> None:
        self._speed = max(0.2, min(3.0, raw / 10.0))
        self._speed_lbl.setText(f"{self._speed:.1f}x")

    def _set_background(self, mode: str) -> None:
        for m, btn in self._bg_btns.items():
            btn.setChecked(m == mode)
        self._canvas.set_background(mode)

    def _copy_css(self) -> None:
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(self._css_edit.toPlainText())
        self._copy_btn.setText("Copied!")
        self._copy_btn.setIcon(make_studio_icon("check", size=14))
        QTimer.singleShot(1400, self, self._restore_copy_label)

    def _restore_copy_label(self) -> None:
        self._copy_btn.setText("Copy CSS Keyframes")
        self._copy_btn.setIcon(make_studio_icon("copy", size=14))

    def _on_add_clicked(self) -> None:
        self.add_requested.emit(self._key)
        self.accept()

    def _on_tick(self) -> None:
        now = time.monotonic()
        dt = min(0.1, max(0.0, now - self._last_tick))
        self._last_tick = now
        if self._playing:
            self._phase += dt * self._speed
            self._canvas.set_phase(self._phase)

    def closeEvent(self, event) -> None:  # noqa: N802
        self._timer.stop()
        super().closeEvent(event)

    def reject(self) -> None:
        self._timer.stop()
        super().reject()

    def accept(self) -> None:
        self._timer.stop()
        super().accept()
