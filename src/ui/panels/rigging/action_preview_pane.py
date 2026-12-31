"""Composite center + right preview studio pane for Actions & Animation Preview."""
from __future__ import annotations

import time

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.core.presets.demo_actions import get_demo_action_spec
from src.ui.modern_icons import make_studio_icon
from src.ui.panels.rigging.action_preview_controls import (
    ActionTimelineScrubber,
    AnimationParametersPanel,
)
from src.ui.panels.rigging.action_preview_stage import ActionPreviewStage
from src.ui.theme import is_light_mode


class ActionPreviewPane(QWidget):
    """Center preview stage with header, stage toolbar, collapsible inspector & scrubber."""

    apply_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._action_id: str = "walk"
        self._total_frames: int = 60
        self._frame_f: float = 32.0
        self._fps: int = 24
        self._speed: float = 1.0
        self._loop: bool = True
        self._playing: bool = False
        self._last_tick: float = time.monotonic()

        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._on_tick)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header Bar
        self._header_bar = QFrame()
        self._header_bar.setObjectName("PreviewHeaderBar")
        hdr = QHBoxLayout(self._header_bar)
        hdr.setContentsMargins(10, 6, 10, 6)
        self._title_lbl = QLabel("Demo Character Animation Preview — Walk (ដើរ)")
        self._title_lbl.setObjectName("PreviewHeaderTitle")
        hdr.addWidget(self._title_lbl)
        hdr.addStretch()
        self._apply_rig_btn = QPushButton("Apply to Rig")
        self._apply_rig_btn.setIcon(make_studio_icon("bolt", size=13))
        self._apply_rig_btn.setIconSize(QSize(13, 13))
        self._apply_rig_btn.setToolTip("Apply this animation preset directly onto the active Bone Character")
        self._apply_rig_btn.clicked.connect(lambda: self.apply_requested.emit(self._action_id))
        hdr.addWidget(self._apply_rig_btn)
        root.addWidget(self._header_bar)

        # Stage Toolbar
        self._stage_toolbar = QFrame()
        self._stage_toolbar.setObjectName("PreviewStageBar")
        tb = QHBoxLayout(self._stage_toolbar)
        tb.setContentsMargins(8, 4, 8, 4)
        tb.setSpacing(5)

        self._fps_combo = QComboBox()
        self._fps_combo.addItems(["12 FPS", "24 FPS", "30 FPS", "60 FPS"])
        self._fps_combo.setCurrentText("24 FPS")
        self._fps_combo.currentTextChanged.connect(self._on_fps_changed)
        tb.addWidget(self._fps_combo)

        self._loop_top_btn = QPushButton("Loop")
        self._loop_top_btn.setIcon(make_studio_icon("loop", size=13))
        self._loop_top_btn.setIconSize(QSize(13, 13))
        self._loop_top_btn.setCheckable(True)
        self._loop_top_btn.setChecked(True)
        self._loop_top_btn.toggled.connect(self.set_loop)
        tb.addWidget(self._loop_top_btn)

        tb.addStretch()

        self._bones_btn = QPushButton("Show Bones")
        self._bones_btn.setIcon(make_studio_icon("bone", size=13))
        self._bones_btn.setIconSize(QSize(13, 13))
        self._bones_btn.setCheckable(True)
        self._bones_btn.setChecked(True)
        self._bones_btn.toggled.connect(self._on_bones_toggled)
        tb.addWidget(self._bones_btn)

        self._onion_btn = QPushButton("Onion Skin")
        self._onion_btn.setIcon(make_studio_icon("layers", size=13))
        self._onion_btn.setIconSize(QSize(13, 13))
        self._onion_btn.setCheckable(True)
        self._onion_btn.setChecked(False)
        self._onion_btn.toggled.connect(self._on_onion_toggled)
        tb.addWidget(self._onion_btn)

        self._grid_btn = QPushButton("3D Stage Grid")
        self._grid_btn.setIcon(make_studio_icon("grid", size=13))
        self._grid_btn.setIconSize(QSize(13, 13))
        self._grid_btn.setCheckable(True)
        self._grid_btn.setChecked(True)
        self._grid_btn.toggled.connect(self._on_grid_toggled)
        tb.addWidget(self._grid_btn)

        self._fit_btn = QPushButton("Fit View")
        self._fit_btn.setIcon(make_studio_icon("fit", size=13))
        self._fit_btn.setIconSize(QSize(13, 13))
        self._fit_btn.clicked.connect(lambda: self._stage.fit_view())
        tb.addWidget(self._fit_btn)

        self._settings_btn = QPushButton("Settings")
        self._settings_btn.setIcon(make_studio_icon("sliders", size=13))
        self._settings_btn.setIconSize(QSize(13, 13))
        self._settings_btn.setCheckable(True)
        self._settings_btn.setChecked(True)
        self._settings_btn.setToolTip("Show / hide Animation Parameters inspector")
        self._settings_btn.toggled.connect(self._on_settings_toggled)
        tb.addWidget(self._settings_btn)

        root.addWidget(self._stage_toolbar)

        # Viewport Area with Right Collapsible Inspector inside preview canvas
        vp_wrap = QWidget()
        vp_layout = QHBoxLayout(vp_wrap)
        vp_layout.setContentsMargins(0, 0, 0, 0)
        vp_layout.setSpacing(0)

        self._stage = ActionPreviewStage(vp_wrap)
        vp_layout.addWidget(self._stage, stretch=1)

        self._params_wrap = QFrame()
        self._params_wrap.setObjectName("PreviewParamsWrap")
        pw_lay = QVBoxLayout(self._params_wrap)
        pw_lay.setContentsMargins(6, 10, 8, 8)
        pw_lay.setSpacing(0)
        self._params_panel = AnimationParametersPanel(self._params_wrap)
        pw_lay.addWidget(self._params_panel)
        pw_lay.addStretch()
        vp_layout.addWidget(self._params_wrap)

        root.addWidget(vp_wrap, stretch=1)

        # Bottom Scrubber & Transport Bar
        self._transport_wrap = QFrame()
        self._transport_wrap.setObjectName("PreviewTransportWrap")
        tr_root = QVBoxLayout(self._transport_wrap)
        tr_root.setContentsMargins(0, 0, 0, 6)
        tr_root.setSpacing(4)

        self._scrubber = ActionTimelineScrubber(self._transport_wrap)
        self._scrubber.frame_scrubbed.connect(self._on_scrubbed)
        tr_root.addWidget(self._scrubber)

        ctrl = QHBoxLayout()
        ctrl.setContentsMargins(8, 0, 8, 0)
        ctrl.setSpacing(4)
        ctrl.addStretch()

        self._first_btn = self._make_transport_btn("skip_start", "First Frame (0)", self._go_first)
        self._play_btn = self._make_transport_btn("play", "Play / Pause Preview", self.toggle_playback)
        self._step_back_btn = self._make_transport_btn("step_back", "Step Back 1 Frame", lambda: self._step(-1))
        self._step_fwd_btn = self._make_transport_btn("step_fwd", "Step Forward 1 Frame", lambda: self._step(1))
        self._last_btn = self._make_transport_btn("skip_end", "Last Frame", self._go_last)

        for b in (self._first_btn, self._play_btn, self._step_back_btn, self._step_fwd_btn, self._last_btn):
            ctrl.addWidget(b)

        self._loop_bot_btn = QPushButton()
        self._loop_bot_btn.setIcon(make_studio_icon("loop", size=14))
        self._loop_bot_btn.setIconSize(QSize(14, 14))
        self._loop_bot_btn.setFixedSize(28, 24)
        self._loop_bot_btn.setCheckable(True)
        self._loop_bot_btn.setChecked(True)
        self._loop_bot_btn.setObjectName("LoopPillBtn")
        self._loop_bot_btn.setToolTip("Toggle Loop Playback")
        self._loop_bot_btn.toggled.connect(self.set_loop)
        ctrl.addWidget(self._loop_bot_btn)

        self._speed_combo = QComboBox()
        self._speed_combo.addItems(["0.25x", "0.5x", "1.0x", "1.5x", "2.0x", "3.0x"])
        self._speed_combo.setCurrentText("1.0x")
        self._speed_combo.currentTextChanged.connect(self._on_speed_combo)
        ctrl.addWidget(self._speed_combo)

        ctrl.addStretch()
        tr_root.addLayout(ctrl)
        root.addWidget(self._transport_wrap)

        # Wire Parameters Panel -> Stage & Scrubber
        self._params_panel.speed_changed.connect(self._on_speed_slider)
        self._params_panel.easing_changed.connect(self._stage.set_easing)
        self._params_panel.stiffness_changed.connect(self._stage.set_stiffness)
        self._params_panel.weight_changed.connect(self._stage.set_weight)
        self._params_panel.keyframe_clicked.connect(self.set_frame)

        # Initial load (matches mockup: Walk at frame 32)
        self.set_action("walk", reset_and_play=False, initial_frame=32)
        self.apply_theme_styles()

    def _make_transport_btn(self, icon_name: str, tip: str, slot) -> QPushButton:
        b = QPushButton()
        b.setIcon(make_studio_icon(icon_name, size=14))
        b.setIconSize(QSize(14, 14))
        b.setFixedSize(28, 24)
        b.setToolTip(tip)
        b.clicked.connect(slot)
        return b

    def apply_theme_styles(self) -> None:
        light = is_light_mode()
        bar_bg = "#F1F5F9" if light else "#181D26"
        canvas_bg = "#E2E8F0" if light else "#0F131A"
        btn_bg = "#FFFFFF" if light else "#222936"
        btn_hover = "#E2E8F0" if light else "#2C3545"
        border = "#CBD5E1" if light else "#2A3240"
        fg = "#0F172A" if light else "#E2E8F0"
        self.setStyleSheet(
            f"#PreviewHeaderBar, #PreviewStageBar, #PreviewTransportWrap {{ background-color: {bar_bg}; border-bottom: 1px solid {border}; }}"
            f"#PreviewTransportWrap {{ border-top: 1px solid {border}; border-bottom: none; }}"
            f"#PreviewParamsWrap {{ background-color: {canvas_bg}; border-left: 1px solid {border}; }}"
            f"#PreviewHeaderTitle {{ color: {fg}; font-family: 'Inter', 'Kantumruy Pro', sans-serif; font-size: 12px; font-weight: 600; }}"
            f"QPushButton {{ background-color: {btn_bg}; color: {fg}; border: 1px solid {border}; border-radius: 4px; padding: 3px 8px; font-size: 11px; }}"
            f"QPushButton:hover {{ background-color: {btn_hover}; }}"
            "QPushButton:checked { background-color: #2563EB; color: #FFFFFF; border-color: #3B82F6; }"
            f"QComboBox {{ background-color: {btn_bg}; color: {fg}; border: 1px solid {border}; border-radius: 4px; padding: 2px 6px; font-family: 'JetBrains Mono', 'Consolas', monospace; font-size: 11px; }}"
            f"QComboBox QAbstractItemView {{ background-color: {btn_bg}; color: {fg}; selection-background-color: #2563EB; selection-color: #FFFFFF; }}"
        )
        self._params_panel.apply_theme_styles()
        self._scrubber.update()
        self._stage.update()

    def set_action(
        self,
        action_id: str,
        label_override: str | None = None,
        *,
        reset_and_play: bool = True,
        initial_frame: int | None = None,
    ) -> None:
        spec = get_demo_action_spec(action_id)
        self._action_id = spec.id
        self._total_frames = spec.duration
        display = label_override or spec.label
        self._title_lbl.setText(f"Demo Character Animation Preview — {display}")
        self._stage.set_action(spec.id)
        self._stage.set_easing(spec.default_easing)
        self._stage.set_stiffness(spec.default_stiffness)
        self._stage.set_weight(spec.default_weight)
        self._params_panel.set_easing(spec.default_easing)
        self._params_panel.set_stiffness(spec.default_stiffness)
        self._params_panel.set_weight(spec.default_weight)
        self._scrubber.set_range(spec.duration)
        self._scrubber.set_keyframes(spec.keyframes)

        if initial_frame is not None:
            start_f = max(0, min(spec.duration, int(initial_frame)))
        elif reset_and_play:
            start_f = 0
        else:
            start_f = spec.default_frame

        self._frame_f = float(start_f)
        self._sync_frame_ui(start_f)
        self._params_panel.set_keyframes(spec.keyframes, spec.duration, start_f)

        if reset_and_play:
            self.start_playback()

    def set_frame(self, frame: int) -> None:
        f = max(0, min(self._total_frames, int(frame)))
        self._frame_f = float(f)
        self._sync_frame_ui(f)

    def _sync_frame_ui(self, f_int: int) -> None:
        self._stage.set_frame(self._frame_f)
        self._scrubber.set_frame(f_int)
        self._params_panel.set_current_frame(f_int)

    def start_playback(self) -> None:
        self._playing = True
        self._last_tick = time.monotonic()
        self._play_btn.setIcon(make_studio_icon("pause", size=14))
        if not self._timer.isActive():
            self._timer.start()

    def pause_playback(self) -> None:
        self._playing = False
        self._play_btn.setIcon(make_studio_icon("play", size=14))
        if self._timer.isActive():
            self._timer.stop()

    def toggle_playback(self) -> None:
        if self._playing:
            self.pause_playback()
        else:
            self.start_playback()

    def set_loop(self, enabled: bool) -> None:
        val = bool(enabled)
        self._loop = val
        for btn in (self._loop_top_btn, self._loop_bot_btn):
            btn.blockSignals(True)
            btn.setChecked(val)
            btn.blockSignals(False)

    def _on_fps_changed(self, text: str) -> None:
        try:
            fps = int(text.split()[0])
        except (ValueError, IndexError):
            fps = 24
        self._fps = max(1, fps)
        self._stage.set_fps(self._fps)

    def _on_speed_combo(self, text: str) -> None:
        try:
            spd = float(text.rstrip("x"))
        except ValueError:
            spd = 1.0
        self._speed = max(0.1, min(3.0, spd))
        self._params_panel.set_speed(self._speed)

    def _on_speed_slider(self, spd: float) -> None:
        self._speed = max(0.1, min(3.0, float(spd)))
        target_lbl = f"{self._speed:.1f}x"
        self._speed_combo.blockSignals(True)
        idx = self._speed_combo.findText(target_lbl)
        if idx >= 0:
            self._speed_combo.setCurrentIndex(idx)
        self._speed_combo.blockSignals(False)

    def _on_bones_toggled(self, checked: bool) -> None:
        self._stage.set_show_bones(checked)

    def _on_onion_toggled(self, checked: bool) -> None:
        self._stage.set_onion_skin(checked)

    def _on_grid_toggled(self, checked: bool) -> None:
        self._stage.set_show_grid(checked)

    def _on_settings_toggled(self, checked: bool) -> None:
        self._params_wrap.setVisible(bool(checked))

    def _on_scrubbed(self, frame: int) -> None:
        self._frame_f = float(frame)
        self._sync_frame_ui(frame)

    def _go_first(self) -> None:
        self.set_frame(0)

    def _go_last(self) -> None:
        self.set_frame(self._total_frames)

    def _step(self, delta: int) -> None:
        self.pause_playback()
        self.set_frame((int(round(self._frame_f)) + delta) % (self._total_frames + 1))

    def _on_tick(self) -> None:
        now = time.monotonic()
        dt = min(0.1, max(0.0, now - self._last_tick))
        self._last_tick = now
        self._frame_f += dt * self._fps * self._speed
        if self._frame_f > self._total_frames:
            if self._loop:
                self._frame_f = self._frame_f % max(1, self._total_frames)
            else:
                self._frame_f = float(self._total_frames)
                self.pause_playback()
        self._sync_frame_ui(int(round(self._frame_f)))

    def hideEvent(self, event) -> None:  # noqa: N802
        if self._timer.isActive():
            self._timer.stop()
        super().hideEvent(event)

    def showEvent(self, event) -> None:  # noqa: N802
        if self._playing and not self._timer.isActive():
            self._last_tick = time.monotonic()
            self._timer.start()
        super().showEvent(event)

    def get_state_snapshot(self) -> dict:
        """Compact state snapshot for tests and diagnostics."""
        return {
            "action_id": self._action_id,
            "title": self._title_lbl.text(),
            "frame": int(round(self._frame_f)),
            "fps": self._fps,
            "speed": self._speed,
            "loop": self._loop,
            "playing": self._playing,
            "show_bones": self._bones_btn.isChecked(),
            "onion_skin": self._onion_btn.isChecked(),
            "show_grid": self._grid_btn.isChecked(),
            "params_visible": self._params_wrap.isVisible(),
        }
