from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)
from src.ui.components.spinner import MathSpinBox as QSpinBox

from src.core.model.layers import BoneLayer, SwitchLayer, VectorLayer
from src.core.model.types import InterpolationType
from src.core.rigging.actions import apply_action_to_bone_layer
from src.engine.playback import PlaybackController
from src.state.studio_state import StudioState
from src.ui.icons import make_action_icon

try:
    from PySide6.QtCore import QUrl
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
    _HAS_MULTIMEDIA = True
except Exception:
    _HAS_MULTIMEDIA = False


from src.ui.components.dope_sheet import (
    DopeSheetWidget as _DopeSheetWidget,
    KeyframeGraphWidget as _KeyframeGraphWidget,
)


def _make_tl_icon(kind: str) -> "QIcon":
    from src.ui.modern_icons import make_studio_icon
    return make_studio_icon("graphs" if kind == "graph" else kind, size=16)


class TimelinePanel(QWidget):
    """Bottom timeline dock with playback controls, dope sheet keyframes, and scrubbing."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self.setAcceptDrops(True)
        self._playback = PlaybackController(state.doc.fps, state.doc.total_frames, self)
        self._video_audio_player = None
        self._video_audio_output = None
        self._last_audio_sync_frame: int | None = None
        self._player_pool: list[tuple[object, object]] = []
        self._active_players: dict[str, tuple[object, object]] = {}
        if _HAS_MULTIMEDIA:
            self._video_audio_output = QAudioOutput(self)
            self._video_audio_player = QMediaPlayer(self)
            self._video_audio_player.setAudioOutput(self._video_audio_output)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.setObjectName("ModernTimelinePanel")
        self.apply_theme_styles()

        from src.ui.theme import FlowLayout
        controls_widget = QWidget()
        controls_widget.setObjectName("TimelineToolbar")
        controls_flow = FlowLayout(controls_widget, margin=4, spacing=4)

        class _FlowAdapter:
            def __init__(self, fl: FlowLayout) -> None:
                self._fl = fl
            def addWidget(self, w: QWidget) -> None:
                self._fl.addWidget(w)
            def addStretch(self) -> None:
                return

        controls = _FlowAdapter(controls_flow)
        controls2 = controls
        self._tl_icon_btns: list[QPushButton] = []

        def _tl_icon_btn(icon_key: str, tip: str, *, checkable: bool = False, checked: bool = False, custom_tl: bool = False) -> QPushButton:
            b = QPushButton()
            b.setIcon(_make_tl_icon(icon_key) if custom_tl else make_action_icon(icon_key))
            b.setIconSize(QSize(18, 18))
            b.setFixedSize(26, 24)
            b.setToolTip(tip)
            if checkable:
                b.setCheckable(True)
                b.setChecked(checked)
            self._tl_icon_btns.append(b)
            return b
        self._tl_icon_btn = _tl_icon_btn
        self._last_nonzero_frame = 1

        # 1. Jump / Toggle Frame 0 (highlighted active when at Frame 0)
        self._zero_btn = _tl_icon_btn(
            "zero",
            "Toggle Frame 0 / Return to Current Frame",
            checkable=True,
            checked=(self._state.current_frame == 0),
            custom_tl=True,
        )
        self._zero_btn.clicked.connect(self._toggle_frame_zero)
        controls2.addWidget(self._zero_btn)

        # 2. Channels / Sequencer exclusive mode buttons
        self._mode_channels_btn = _tl_icon_btn("channels", "Channels View (Dope Sheet)", checkable=True, checked=True, custom_tl=True)
        self._mode_seq_btn = _tl_icon_btn("sequencer", "Sequencer View", checkable=True, custom_tl=True)
        self._mode_channels_btn.clicked.connect(lambda: self._set_timeline_mode("channels"))
        self._mode_seq_btn.clicked.connect(lambda: self._set_timeline_mode("sequencer"))
        controls2.addWidget(self._mode_channels_btn)
        controls2.addWidget(self._mode_seq_btn)

        # 3. Enable Onion Skins + Onion Skins dropdown
        self._onion_chk = _tl_icon_btn("onion_skin", "Enable Onion Skins [Double-click for Options]", checkable=True)
        self._onion_chk.setChecked(bool(self._state.onion_skin))
        self._onion_chk.toggled.connect(self._on_onion_toggled)
        self._onion_chk.installEventFilter(self)
        controls2.addWidget(self._onion_chk)

        onion_menu_btn = QToolButton()
        onion_menu_btn.setObjectName("ComboDropdownBtn")
        onion_menu_btn.setText("Onion Skins")
        onion_menu_btn.setFixedHeight(24)
        onion_menu_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        om = QMenu(onion_menu_btn)
        om_panel = QWidget(om)
        self._onion_menu_panel = om_panel
        self._onion_chk_svg = (Path(__file__).resolve().parents[4] / "assets" / "icons" / "check_teal.svg").as_posix()
        om_lay = QVBoxLayout(om_panel)
        om_lay.setContentsMargins(10, 8, 10, 8)
        om_lay.setSpacing(4)

        chk_en_m = QCheckBox("Enable Onion Skins")
        chk_en_m.setChecked(bool(self._state.onion_skin))
        chk_en_m.toggled.connect(self._onion_chk.setChecked)
        self._onion_chk.toggled.connect(chk_en_m.setChecked)
        om_lay.addWidget(chk_en_m)

        self._state_sync_bindings: list[tuple[QCheckBox, str, bool]] = []
        self._swatch_refreshers: list[object] = []

        def _make_onion_chk(label: str, attr: str, default: bool) -> QCheckBox:
            cb = QCheckBox(label)
            cb.setChecked(bool(getattr(self._state, attr, default)))
            cb.toggled.connect(lambda c, a=attr: (setattr(self._state, a, bool(c)), self._state.save_onion_skin_settings(), self._state.scene_dirty.emit()))
            om_lay.addWidget(cb)
            self._state_sync_bindings.append((cb, attr, default))
            return cb

        _make_onion_chk("Outlines only", "onion_outlines_only", False)
        _make_onion_chk("Colored fills", "onion_colored_fills", True)
        _make_onion_chk("Relative frames", "onion_relative_frames", True)
        _make_onion_chk("Selected layer only", "onion_selected_layer_only", False)
        _make_onion_chk("Draw behind", "onion_draw_behind", True)

        om_lay.addSpacing(4)
        om_lay.addWidget(QLabel("Before/after colors:"))
        swatch_row = QHBoxLayout()
        swatch_row.setContentsMargins(0, 2, 0, 4)
        swatch_row.setSpacing(8)
        swatch_row.addStretch(1)

        def _make_swatch(attr: str, fallback: str) -> QPushButton:
            sw = QPushButton()
            sw.setFixedSize(24, 24)
            def _refresh_sw() -> None:
                hx = str(getattr(self._state, attr, fallback))
                sw.setStyleSheet(f"QPushButton {{ background: {hx}; border: 1px solid #141414; border-radius: 0px; padding: 0px; }}")
            _refresh_sw()
            def _pick() -> None:
                col = QColorDialog.getColor(QColor(str(getattr(self._state, attr, fallback))), self, "Onion Skin Color")
                if col.isValid():
                    setattr(self._state, attr, col.name())
                    _refresh_sw()
                    self._state.save_onion_skin_settings()
                    self._state.scene_dirty.emit()
            sw.clicked.connect(_pick)
            self._swatch_refreshers.append(_refresh_sw)
            return sw

        swatch_row.addWidget(_make_swatch("onion_before_color", "#D9383A"))
        swatch_row.addWidget(_make_swatch("onion_after_color", "#4ADE80"))
        swatch_row.addStretch(1)
        om_lay.addLayout(swatch_row)

        clear_btn = QPushButton("Clear All Onion Skins")
        def _clear_onion() -> None:
            self._onion_chk.setChecked(False)
            self._state.onion_skin = False
            self._state.save_onion_skin_settings()
            self._state.scene_dirty.emit()
            om.close()
        clear_btn.clicked.connect(_clear_onion)
        om_lay.addWidget(clear_btn)

        wa = QWidgetAction(om)
        wa.setDefaultWidget(om_panel)
        om.addAction(wa)
        om.addSeparator()
        om.addAction("Onion Skin Settings...", self._open_onion_skin_options)
        om.addAction("+ FBF Frame (Blank Drawing)", self._add_fbf_frame)
        onion_menu_btn.setMenu(om)
        controls2.addWidget(onion_menu_btn)

        # 4. Relative Keyframing | Auto-Freeze Keys | Freeze Visible | Reset Visible
        self._rel_kf_btn = _tl_icon_btn("relative", "Relative Keyframing", checkable=True, custom_tl=True)
        controls2.addWidget(self._rel_kf_btn)
        self._autofreeze_btn = _tl_icon_btn("autofreeze", "Auto-Freeze Keys", checkable=True, custom_tl=True)
        controls2.addWidget(self._autofreeze_btn)
        freeze_btn = _tl_icon_btn("freeze", "Freeze Visible Points/Bones", custom_tl=True)
        freeze_btn.clicked.connect(self._state.keyframe_current_layer)
        controls2.addWidget(freeze_btn)
        reset_vis_btn = _tl_icon_btn("reset", "Reset Visible Points/Bones", custom_tl=True)
        reset_vis_btn.clicked.connect(self._state.reset_visible_points_and_bones)
        controls2.addWidget(reset_vis_btn)

        from src.ui.modern_icons import make_studio_icon
        add_kf_btn = QPushButton("Key")
        add_kf_btn.setIcon(make_studio_icon("plus_key", color="#FFFFFF", size=14))
        add_kf_btn.setIconSize(QSize(14, 14))
        add_kf_btn.setFixedHeight(24)
        add_kf_btn.setToolTip("Add Keyframe at Current Frame (បន្ថែម Keyframe នៅ Frame បច្ចុប្បន្ន)")
        add_kf_btn.setStyleSheet(
            "QPushButton { padding: 1px 10px; font-weight: 700; background: #2563EB; border: 1px solid #3B82F6; color: #FFFFFF; }"
            "QPushButton:hover { background: #1D4ED8; border-color: #60A5FA; }"
        )
        add_kf_btn.clicked.connect(self._add_keyframe_at_current_frame)
        controls2.addWidget(add_kf_btn)

        # 5. Interpolation + Interval + Keyframe Details (Moho Pro order)
        from src.ui.components.keyframe_dialog import INTERPOLATION_TOOLTIPS, MOHO_INTERPOLATION_ITEMS
        self._easing_combo = QComboBox()
        self._easing_combo.setFixedHeight(24)
        self._easing_combo.setToolTip("Keyframe Interpolation (Moho Pro)")
        for mode, lbl in MOHO_INTERPOLATION_ITEMS:
            self._easing_combo.addItem(lbl, mode)
            if mode in INTERPOLATION_TOOLTIPS:
                self._easing_combo.setItemData(
                    self._easing_combo.count() - 1,
                    INTERPOLATION_TOOLTIPS[mode],
                    Qt.ItemDataRole.ToolTipRole,
                )
        self._easing_combo.currentIndexChanged.connect(self._on_easing_combo_changed)
        controls2.addWidget(self._easing_combo)

        self._graphs_btn = QPushButton("Graphs")
        self._graphs_btn.setIcon(make_studio_icon("graphs", color="#38BDF8", size=14))
        self._graphs_btn.setIconSize(QSize(14, 14))
        self._graphs_btn.setFixedHeight(24)
        self._graphs_btn.setToolTip("Place playhead between two keyframes to open Motion Graphs")
        self._graphs_btn.setStyleSheet(
            "QPushButton { padding: 0px 8px; font-size: 11px; color: #38BDF8; border: 1px solid #2A3F5F; background: #142236; font-weight: 600; }"
            "QPushButton:hover { background: #1E3A5F; border-color: #38BDF8; color: #FFFFFF; }"
            "QPushButton:disabled { color: #475569; border-color: #282E3A; background: #14171D; }"
        )
        self._graphs_btn.clicked.connect(self._open_motion_graphs)
        controls2.addWidget(self._graphs_btn)

        self._interval_spin = QSpinBox()
        self._interval_spin.setFixedSize(46, 24)
        self._interval_spin.setRange(1, 12)
        self._interval_spin.setValue(1)
        self._interval_spin.setToolTip("Keyframe Step / Interval (1s, 2s, 3s...)")
        self._interval_spin.valueChanged.connect(self._on_interval_changed)
        controls2.addWidget(self._interval_spin)

        kf_det_btn = _tl_icon_btn("kf_details", "Keyframe Details", custom_tl=True)
        kf_det_btn.clicked.connect(self._open_keyframe_details)
        controls2.addWidget(kf_det_btn)

        # 6. Push Frames Left / Right + step count
        push_l_btn = _tl_icon_btn("push_left", "Push Frames Left", custom_tl=True)
        push_l_btn.clicked.connect(lambda: self._push_keyframes(-1))
        controls2.addWidget(push_l_btn)
        push_r_btn = _tl_icon_btn("push_right", "Push Frames Right", custom_tl=True)
        push_r_btn.clicked.connect(lambda: self._push_keyframes(1))
        controls2.addWidget(push_r_btn)
        self._push_spin = QSpinBox()
        self._push_spin.setFixedSize(44, 24)
        self._push_spin.setRange(1, 120)
        self._push_spin.setValue(2)
        self._push_spin.setToolTip("Push Frames Step Count")
        controls2.addWidget(self._push_spin)

        # 7. Add Marker | Beats | Clip Trim | Transitions | Consolidate | Display
        mkr_btn = _tl_icon_btn("marker", "Add Marker", custom_tl=True)
        mkr_btn.clicked.connect(self._add_timeline_marker)
        controls2.addWidget(mkr_btn)

        beats_btn = QToolButton()
        beats_btn.setObjectName("ComboDropdownBtn")
        beats_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        beats_btn.setIcon(make_studio_icon("beats", color="#38BDF8", size=14))
        beats_btn.setIconSize(QSize(14, 14))
        beats_btn.setText("Beats")
        beats_btn.setFixedHeight(24)
        beats_btn.setToolTip("Auto-detect Audio Beat Markers on Timeline (រកចង្វាក់ភ្លេងស្វ័យប្រវត្តិ)")
        beats_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        bm = QMenu(beats_btn)
        bm.addAction("⚡ Detect Beats from BGM", lambda: (self._state.detect_audio_beats(), self._dope_sheet.update()))
        bm.addAction("⏭ Jump to Next Beat", self._jump_next_beat)
        bm.addAction("⏮ Jump to Prev Beat", self._jump_prev_beat)
        bm.addSeparator()
        bm.addAction("Clear Beat Markers", self._clear_beat_markers)
        beats_btn.setMenu(bm)
        controls2.addWidget(beats_btn)

        clip_btn = QToolButton()
        clip_btn.setObjectName("ComboDropdownBtn")
        clip_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        clip_btn.setIcon(make_studio_icon("clip_trim", size=14))
        clip_btn.setIconSize(QSize(14, 14))
        clip_btn.setText("Clip")
        clip_btn.setFixedHeight(24)
        clip_btn.setToolTip("Trim Layer Clip In / Out at Playhead (កាត់ Start–End របស់ Layer)")
        clip_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        cm = QMenu(clip_btn)
        cm.addAction("✂ Set Clip Start (In) @ Playhead", lambda: (self._state.trim_selected_layer_clip("in"), self._dope_sheet.update()))
        cm.addAction("✂ Set Clip End (Out) @ Playhead", lambda: (self._state.trim_selected_layer_clip("out"), self._dope_sheet.update()))
        cm.addSeparator()
        cm.addAction("↺ Reset Clip In / Out", lambda: (self._state.trim_selected_layer_clip("reset"), self._dope_sheet.update()))
        cm.addSeparator()
        retime_m = cm.addMenu("Retime Keyframes")
        retime_m.addAction("Reverse Keyframes (បញ្ច្រាសចលនា)", lambda: (self._state.reverse_selected_layer_keyframes(True), self._dope_sheet.update()))
        retime_m.addAction("Speed Up 2x (0.5x Duration)", lambda: (self._state.scale_selected_layer_timing(0.5, True), self._dope_sheet.update()))
        retime_m.addAction("Slow Down 0.5x (2.0x Duration)", lambda: (self._state.scale_selected_layer_timing(2.0, True), self._dope_sheet.update()))
        retime_m.addAction("Bake Ping-Pong Loop (ទៅ-មកស្មើ)", lambda: (self._state.ping_pong_selected_layer_keyframes(True), self._dope_sheet.update()))
        retime_m.addSeparator()
        retime_m.addAction("Snap to 2s (12fps Cel Look)", lambda: (self._state.quantize_selected_layer_keyframes(2, set_step_interpolation=True), self._dope_sheet.update()))
        retime_m.addAction("Snap to 3s (8fps Hold)", lambda: (self._state.quantize_selected_layer_keyframes(3, set_step_interpolation=True), self._dope_sheet.update()))
        retime_m.addSeparator()
        retime_m.addAction("Stagger Children (+2f Cascade)", lambda: (self._state.stagger_selected_group_children(2), self._dope_sheet.update()))
        retime_m.addAction("Stagger Children (+4f Cascade)", lambda: (self._state.stagger_selected_group_children(4), self._dope_sheet.update()))
        retime_m.addAction("Stagger Children (Reverse +2f)", lambda: (self._state.stagger_selected_group_children(2, reverse=True), self._dope_sheet.update()))
        retime_m.addSeparator()
        retime_m.addAction("Simplify Redundant Keyframes (លុប Key លើស)", lambda: (self._state.simplify_selected_layer_keyframes(0.05, True), self._dope_sheet.update()))
        clip_btn.setMenu(cm)
        controls2.addWidget(clip_btn)

        trans_btn = QToolButton()
        trans_btn.setObjectName("ComboDropdownBtn")
        trans_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        trans_btn.setIcon(make_studio_icon("fx_sparkles", color="#F59E0B", size=14))
        trans_btn.setIconSize(QSize(14, 14))
        trans_btn.setText("FX")
        trans_btn.setFixedHeight(24)
        trans_btn.setToolTip("1-Click Scene Transitions at Playhead")
        trans_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        tm = QMenu(trans_btn)
        for tlbl, tkind in [
            ("🌅 Cross-Fade In", "fade_in"),
            ("🌆 Cross-Fade Out", "fade_out"),
            ("💨 Whip Pan Left", "whip_left"),
            ("💨 Whip Pan Right", "whip_right"),
            ("⬆ Slide Up In", "slide_up"),
            ("💥 Zoom Burst In", "zoom_burst"),
            ("⚡ Glitch Cut", "glitch_cut"),
        ]:
            tm.addAction(tlbl, lambda _=False, k=tkind: (self._state.apply_scene_transition(k), self._dope_sheet.update()))
        trans_btn.setMenu(tm)
        controls2.addWidget(trans_btn)

        cam_btn = QToolButton()
        cam_btn.setObjectName("ComboDropdownBtn")
        cam_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        cam_btn.setIcon(make_studio_icon("camera_preset", color="#C084FC", size=14))
        cam_btn.setIconSize(QSize(14, 14))
        cam_btn.setText("Cam")
        cam_btn.setFixedHeight(24)
        cam_btn.setToolTip("1-Click Camera Motion Presets at Playhead (ចលនាកាមេរ៉ា)")
        cam_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        cmm = QMenu(cam_btn)
        for clbl, ckind in [
            ("🔍 Zoom In", "zoom_in"),
            ("🔎 Zoom Out", "zoom_out"),
            ("⬅ Pan Left", "pan_left"),
            ("➡ Pan Right", "pan_right"),
            ("💥 Impact Shake", "shake_hit"),
            ("📹 Handheld Drift", "handheld"),
            ("↺ Reset Camera", "reset"),
        ]:
            cmm.addAction(clbl, lambda _=False, k=ckind: (self._state.apply_camera_preset(k), self._dope_sheet.update()))
        cam_btn.setMenu(cmm)
        controls2.addWidget(cam_btn)

        self._cons_btn = _tl_icon_btn("consolidate", "Consolidate Layer Channels", checkable=True, custom_tl=True)
        self._cons_btn.toggled.connect(self._toggle_consolidate)
        controls2.addWidget(self._cons_btn)

        # Context controls: Sequencer & Motion Graph
        self._seq_ctx_widget = QWidget()
        sq_lay = QHBoxLayout(self._seq_ctx_widget)
        sq_lay.setContentsMargins(2, 0, 2, 0)
        sq_lay.setSpacing(4)
        rst_aud = QPushButton("Restart Audio")
        rst_aud.setFixedHeight(24)
        rst_aud.clicked.connect(lambda: self._playback.set_frame(0))
        sq_lay.addWidget(rst_aud)
        self._seq_ctx_widget.setVisible(False)
        controls2.addWidget(self._seq_ctx_widget)

        self._graph_ctx_widget = QWidget()
        gr_lay = QHBoxLayout(self._graph_ctx_widget)
        gr_lay.setContentsMargins(2, 0, 2, 0)
        gr_lay.setSpacing(4)
        gr_lay.addWidget(QLabel("Scale"))
        self._graph_scale_spin = QSpinBox()
        self._graph_scale_spin.setRange(1, 100)
        self._graph_scale_spin.setValue(6)
        self._graph_scale_spin.setFixedSize(44, 24)
        gr_lay.addWidget(self._graph_scale_spin)
        gr_lay.addWidget(QLabel("Center"))
        self._graph_center_spin = QSpinBox()
        self._graph_center_spin.setRange(-999, 999)
        self._graph_center_spin.setValue(0)
        self._graph_center_spin.setFixedSize(44, 24)
        gr_lay.addWidget(self._graph_center_spin)
        auto_z = QPushButton("Auto Zoom")
        auto_z.setFixedHeight(24)
        auto_z.clicked.connect(lambda: self._graph_widget.update())
        gr_lay.addWidget(auto_z)
        self._graph_ctx_widget.setVisible(False)
        controls2.addWidget(self._graph_ctx_widget)

        # Keep Display & Quality compactly accessible
        self._display_btn = QToolButton()
        self._display_btn.setObjectName("ComboDropdownBtn")
        self._display_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self._display_btn.setIcon(make_studio_icon("display", size=14))
        self._display_btn.setIconSize(QSize(14, 14))
        self._display_btn.setText("Display")
        self._display_btn.setFixedHeight(24)
        self._display_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        disp_menu = QMenu(self._display_btn)
        from src.ui.icons import make_layer_type_icon
        from src.ui.modern_tool_icons import make_modern_tool_icon
        from src.core.model.types import ToolType
        self._disp_menu_cbs: list[tuple[QCheckBox, object]] = []
        for label, attr, mk_ico in [
            ("Show Bones", "show_bones", lambda: make_studio_icon("bone", size=15)),
            ("Subtitles (CC)", "show_subtitles", lambda: make_layer_type_icon("subtitle")),
            ("Motion Path", "show_motion_path", lambda: make_studio_icon("motion_diamond", size=15)),
            ("Fills", "show_fills", lambda: make_modern_tool_icon(ToolType.PAINT_BUCKET)),
            ("Strokes", "show_strokes", lambda: make_modern_tool_icon(ToolType.PEN)),
            ("Images", "show_images", lambda: make_studio_icon("image_file", size=15)),
            ("Labels", "show_labels", lambda: make_modern_tool_icon(ToolType.TEXT)),
            ("Fade unselected layers", "fade_unselected_layers", lambda: make_studio_icon("layers", size=15)),
        ]:
            wa = QWidgetAction(disp_menu)
            cb = QCheckBox(label, disp_menu)
            cb.setIcon(mk_ico())
            cb.setIconSize(QSize(16, 16))
            cb.setChecked(bool(getattr(self._state, attr, True)))
            cb.setStyleSheet(
                "QCheckBox { padding: 4px 10px; spacing: 8px; color: #E6EDF3; background: transparent; }"
                "QCheckBox:hover { background: #2563EB; color: #FFFFFF; border-radius: 0px; }"
            )
            cb.toggled.connect(lambda checked, a=attr: (setattr(self._state, a, checked), self._state.scene_dirty.emit()))
            self._state_sync_bindings.append((cb, attr, True))
            self._disp_menu_cbs.append((cb, mk_ico))
            wa.setDefaultWidget(cb)
            disp_menu.addAction(wa)
        disp_menu.addSeparator()
        _vp_guide_cbs: list[tuple[QCheckBox, str]] = []
        for glbl, gattr, gmk in [
            ("Rule of Thirds (3×3)", "_show_rule_of_thirds", lambda: make_studio_icon("grid", size=15)),
            ("Action/Title Safe", "_show_safe_margins", lambda: make_studio_icon("display", size=15)),
            ("Center Crosshair (+)", "_show_center_crosshair", lambda: make_studio_icon("target", size=15)),
            ("Snap To Grid", "_snap_to_grid", lambda: make_studio_icon("grid", size=15)),
            ("Camera Path", "_show_camera_path", lambda: make_studio_icon("motion_diamond", size=15)),
        ]:
            gwa = QWidgetAction(disp_menu)
            gcb = QCheckBox(glbl, disp_menu)
            gcb.setIcon(gmk())
            gcb.setIconSize(QSize(15, 15))
            gcb.setStyleSheet(
                "QCheckBox { padding: 4px 10px; spacing: 8px; color: #E6EDF3; background: transparent; }"
                "QCheckBox:hover { background: #2563EB; color: #FFFFFF; border-radius: 0px; }"
            )
            def _toggle_vp_guide(checked: bool, attr_name: str = gattr) -> None:
                win = self.window()
                vp = getattr(win, "viewport", None)
                act_map = {
                    "_show_rule_of_thirds": "_rule_of_thirds_act",
                    "_show_safe_margins": "_safe_margins_act",
                    "_show_center_crosshair": "_center_crosshair_act",
                    "_snap_to_grid": "_snap_grid_act",
                }
                act = getattr(win, act_map.get(attr_name, ""), None)
                if act is not None:
                    act.setChecked(checked)
                elif vp is not None:
                    setattr(vp, attr_name, checked)
                    vp.update()
            gcb.toggled.connect(_toggle_vp_guide)
            _vp_guide_cbs.append((gcb, gattr))
            self._disp_menu_cbs.append((gcb, gmk))
            gwa.setDefaultWidget(gcb)
            disp_menu.addAction(gwa)
        def _sync_vp_guides() -> None:
            vp = getattr(self.window(), "viewport", None)
            if vp is None:
                return
            for gcb, gattr in _vp_guide_cbs:
                gcb.blockSignals(True)
                gcb.setChecked(bool(getattr(vp, gattr, False)))
                gcb.blockSignals(False)
        disp_menu.aboutToShow.connect(_sync_vp_guides)
        self._display_btn.setMenu(disp_menu)
        controls2.addWidget(self._display_btn)

        # Ruler unit toggle: Both (Frames + min/s) / Time Only (min, s) / Frames Only
        self._time_unit_btn = QPushButton("s + F")
        self._time_unit_btn.setFixedHeight(24)
        self._time_unit_btn.setToolTip("Switch Timeline Ruler: Frame + Time (s/min) / Time Only (min, s) / Frames Only")
        self._time_unit_btn.setStyleSheet(
            "QPushButton { padding: 0px 7px; font-size: 11px; color: #5EEAD4; border: 1px solid #2D4A48; border-radius: 0px; background: #1A2E2E; }"
            "QPushButton:hover { background: #234242; border-color: #5EEAD4; }"
        )
        self._time_unit_btn.clicked.connect(self._cycle_ruler_time_mode)
        controls2.addWidget(self._time_unit_btn)

        # Far-right Zoom Out / Zoom In
        zoom_out_btn = _tl_icon_btn("zoom_out", "Zoom Out Timeline")
        zoom_out_btn.clicked.connect(lambda: self._dope_sheet.zoom_by(0.75))
        controls2.addWidget(zoom_out_btn)
        zoom_in_btn = _tl_icon_btn("zoom_in", "Zoom In Timeline")
        zoom_in_btn.clicked.connect(lambda: self._dope_sheet.zoom_by(1.33))
        controls2.addWidget(zoom_in_btn)

        controls2.addStretch()
        layout.addWidget(controls_widget)

        self._graph_widget = _KeyframeGraphWidget(state, self)
        self._graph_widget.setVisible(False)
        layout.addWidget(self._graph_widget)

        self._dope_sheet = _DopeSheetWidget(state, self._playback, self)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._scroll.setWidget(self._dope_sheet)
        layout.addWidget(self._scroll)

        self._playback.frame_changed.connect(self._state.set_frame)
        self._state.frame_changed.connect(self._playback.set_frame)
        self._playback.playback_state_changed.connect(self._on_playback_state)
        self._state.frame_changed.connect(self._sync_audio_players_at_frame)
        self._state.frame_changed.connect(self._sync_frame_ui)
        self._state.selection_changed.connect(self._sync_graphs_btn_state)
        self._state.scene_dirty.connect(self._sync_graphs_btn_state)
        self._state.scene_dirty.connect(self._sync_timeline_state_controls)
        self._dope_sheet.kfSelectionChanged.connect(self._sync_graphs_btn_state)
        self._state.document_changed.connect(self._sync_doc_settings)
        self._update_duration_label()
        self._sync_graphs_btn_state()
        self.apply_theme_styles()

    def _sync_timeline_state_controls(self) -> None:
        if hasattr(self, "_onion_chk"):
            self._onion_chk.blockSignals(True)
            self._onion_chk.setChecked(bool(self._state.onion_skin))
            self._onion_chk.blockSignals(False)
        for cb, attr, default in getattr(self, "_state_sync_bindings", []):
            cb.blockSignals(True)
            cb.setChecked(bool(getattr(self._state, attr, default)))
            cb.blockSignals(False)
        for fn in getattr(self, "_swatch_refreshers", []):
            fn()

    def _update_duration_label(self) -> None:
        return

    def _collect_active_tracks(self, mode: InterpolationType | None = None) -> tuple[list, str]:
        sel_kfs = getattr(self._dope_sheet, "_selected_kfs", None) if hasattr(self, "_dope_sheet") else None
        if sel_kfs and mode != InterpolationType.CYCLE:
            sel_uids = {uid for uid, _ in sel_kfs}
            rows = self._dope_sheet._collect_rows()
            sel_tracks: list = []
            seen_ids: set[int] = set()
            labels: list[str] = []
            for row in rows:
                if self._dope_sheet._row_uid(row) in sel_uids:
                    labels.append(row.label.strip())
                    for tr in self._dope_sheet._row_tracks(row):
                        if id(tr) not in seen_ids:
                            seen_ids.add(id(tr))
                            sel_tracks.append(tr)
            if sel_tracks:
                lbl = labels[0] if len(labels) == 1 else f"{len(labels)} Channels"
                return sel_tracks, lbl
        if not sel_kfs and mode != InterpolationType.CYCLE and hasattr(self, "_dope_sheet"):
            act_uid = getattr(self._dope_sheet, "_active_row_uid", None)
            if act_uid:
                for row in self._dope_sheet._collect_rows():
                    if self._dope_sheet._row_uid(row) == act_uid:
                        r_tracks = self._dope_sheet._row_tracks(row)
                        if r_tracks:
                            return r_tracks, row.label.strip()
        if getattr(self._state, "active_timeline_row_kind", "") == "camera":
            return list(self._state.doc.camera_tracks.values()), "Camera"
        layer = self._state.get_selected_layer()
        if layer is None:
            return [], ""
        tracks = list(layer.tracks.values())
        target_lbl = layer.name
        if isinstance(layer, VectorLayer) and layer.point_tracks:
            tracks.extend(layer.point_tracks.values())
        if isinstance(layer, BoneLayer):
            if mode == InterpolationType.CYCLE or not self._state.selected_bone_id:
                tracks.extend(layer.bone_tracks.values())
            else:
                bid = self._state.selected_bone_id
                bone = layer.get_bone(bid)
                if bone is not None:
                    target_lbl = f"{layer.name} — {bone.name}"
                for s in ("angle", "x", "y", "length"):
                    tr = layer.bone_tracks.get(f"{bid}:{s}")
                    if tr is not None:
                        tracks.append(tr)
        return tracks, target_lbl

    def _active_keyframe_span(self) -> tuple[int, int, str, InterpolationType] | None:
        """Return (start_f, end_f, target_label, mode) if 2+ keyframes are selected OR playhead is between two keyframes."""
        tracks, target_lbl = self._collect_active_tracks()
        if not tracks:
            return None
        # 1. Explicit selection of 2+ keyframes on the Dope Sheet
        sel_kfs = getattr(self._dope_sheet, "_selected_kfs", None)
        if sel_kfs:
            sel_frames = sorted({int(f) for _uid, f in sel_kfs})
            if len(sel_frames) >= 2:
                sf, ef = sel_frames[0], sel_frames[-1]
                cur_mode = InterpolationType.SMOOTH
                for tr in tracks:
                    kf0 = next((k for k in tr.keyframes if k.frame == sf), None)
                    if kf0 is not None:
                        cur_mode = kf0.interpolation
                        break
                return sf, ef, target_lbl, cur_mode
        # 2. Playhead strictly between two keyframes
        cur_f = int(self._state.current_frame)
        best: tuple[int, int, InterpolationType] | None = None
        for tr in tracks:
            kfs = tr.keyframes
            for i in range(len(kfs) - 1):
                if kfs[i].frame < cur_f < kfs[i + 1].frame:
                    span = (kfs[i].frame, kfs[i + 1].frame, kfs[i].interpolation)
                    if best is None or (span[1] - span[0]) < (best[1] - best[0]):
                        best = span
                    break
        if best is None:
            return None
        return best[0], best[1], target_lbl, best[2]

    def _sync_graphs_btn_state(self) -> None:
        if not hasattr(self, "_graphs_btn"):
            return
        span = self._active_keyframe_span()
        enabled = span is not None
        self._graphs_btn.setEnabled(enabled)
        if span is not None:
            sf, ef, tlbl, _m = span
            self._graphs_btn.setToolTip(f"Motion Graphs for {tlbl}: Frame {sf} → Frame {ef}")
        else:
            self._graphs_btn.setToolTip("Select 2 keyframes or place playhead between two keyframes to choose Motion Graphs")
        if hasattr(self, "_easing_combo"):
            detected_mode: InterpolationType | None = None
            sel_kfs = getattr(self._dope_sheet, "_selected_kfs", None) if hasattr(self, "_dope_sheet") else None
            tracks, _ = self._collect_active_tracks()
            if sel_kfs and tracks:
                sel_fs = {int(f) for _u, f in sel_kfs}
                for tr in tracks:
                    for kf in tr.keyframes:
                        if kf.frame in sel_fs:
                            detected_mode = kf.interpolation
                            break
                    if detected_mode is not None:
                        break
            elif tracks:
                cur_f = int(self._state.current_frame)
                for tr in tracks:
                    for kf in tr.keyframes:
                        if kf.frame == cur_f:
                            detected_mode = kf.interpolation
                            break
                    if detected_mode is not None:
                        break
            if detected_mode is None and span is not None:
                detected_mode = span[3]
            if detected_mode is not None:
                idx = self._easing_combo.findData(detected_mode)
                if idx >= 0 and self._easing_combo.currentIndex() != idx:
                    self._easing_combo.blockSignals(True)
                    self._easing_combo.setCurrentIndex(idx)
                    self._easing_combo.blockSignals(False)

    def _sync_frame_ui(self, frame: int) -> None:
        self._update_duration_label()
        if hasattr(self, "_zero_btn"):
            self._zero_btn.blockSignals(True)
            self._zero_btn.setChecked(int(frame) == 0)
            self._zero_btn.blockSignals(False)
        self._sync_graphs_btn_state()

    def _sync_doc_settings(self) -> None:
        self._playback.configure(self._state.doc.fps, self._state.doc.total_frames)
        self._dope_sheet._recompute_size()
        self._update_duration_label()

    def _add_new_scene_tab(self) -> None:
        win = self.window()
        sc = getattr(win, "stage_container", None)
        if sc is not None and hasattr(sc, "open_new_blank_tab"):
            sc.open_new_blank_tab()

    def _apply_timeline_preset(self) -> None:
        layer = self._state.get_selected_layer()
        bone_layer = layer if isinstance(layer, BoneLayer) else None
        if bone_layer is None and layer is not None:
            for top in self._state.doc.layers:
                if isinstance(top, BoneLayer) and layer in top.children:
                    bone_layer = top
                    break
        if bone_layer is None:
            bone_layer = next((l for l in self._state.doc.layers if isinstance(l, BoneLayer)), None)
        if bone_layer is None:
            return
        action_id = str(self._preset_combo.currentData() or "walk")
        start_f = self._state.current_frame
        end_f = self._preset_end_spin.value()
        if end_f <= start_f:
            end_f = min(self._state.doc.total_frames - 1, start_f + 48)
        apply_action_to_bone_layer(bone_layer, action_id, start_f, end_frame=end_f)
        self._state.select_layer(bone_layer.id)
        self._state.scene_dirty.emit()

    def _add_fbf_frame(self) -> None:
        from src.core.model.types import ToolType
        layer = self._state.get_selected_layer()
        sw = layer if isinstance(layer, SwitchLayer) else None
        if sw is None and layer is not None:
            for top in self._state.doc.layers:
                if isinstance(top, SwitchLayer) and layer in top.children:
                    sw = top
                    break
        if sw is None:
            own_tx = self._state.begin_undo_transaction("Add FBF Frame")
            sw = SwitchLayer(name="🎞️ FBF Drawing")
            f0 = VectorLayer(name="Frame 0")
            sw.children.append(f0)
            sw.active_child_track.default_value = f0.id
            sw.active_child_track.set_keyframe(0, f0.id, InterpolationType.STEP)
            self._state.doc.layers.append(sw)
            next_f = self._state.current_frame
            if own_tx:
                self._state.commit_undo_transaction()
        else:
            own_tx = self._state.begin_undo_transaction("Add FBF Frame")
            step = max(1, self._interval_spin.value())
            next_f = min(max(0, self._state.doc.total_frames - 1), self._state.current_frame + step)
            fn = VectorLayer(name=f"Frame {next_f}")
            sw.children.append(fn)
            sw.active_child_track.set_keyframe(next_f, fn.id, InterpolationType.STEP)
            if own_tx:
                self._state.commit_undo_transaction()
        self._state.select_layer(sw.id)
        self._state.onion_skin = True
        self._state.set_tool(ToolType.BRUSH)
        self._playback.set_frame(next_f)
        self._state.set_frame(next_f)
        self._state.document_changed.emit()

    def _clear_beat_markers(self) -> None:
        if not self._state.doc.beat_frames:
            return
        own_tx = self._state.begin_undo_transaction("Clear Beat Markers")
        self._state.doc.beat_frames.clear()
        if own_tx:
            self._state.commit_undo_transaction()
        self._dope_sheet.update()

    def _add_timeline_marker(self) -> None:
        from PySide6.QtWidgets import QInputDialog
        f = self._state.current_frame
        cur = self._state.doc.markers.get(f, "")
        txt, ok = QInputDialog.getText(self, "Timeline Marker", f"Marker label at frame {f} (leave empty to remove):", text=cur)
        if not ok:
            return
        own_tx = self._state.begin_undo_transaction("Edit Timeline Marker")
        if txt.strip():
            self._state.doc.markers[f] = txt.strip()
        else:
            self._state.doc.markers.pop(f, None)
        if own_tx:
            self._state.commit_undo_transaction()
        self._dope_sheet.update()

    def _jump_next_beat(self) -> None:
        beats = sorted(getattr(self._state.doc, "beat_frames", None) or [])
        if not beats:
            beats = self._state.detect_audio_beats()
        cur = int(self._state.current_frame)
        nxt = next((b for b in beats if b > cur), None)
        if nxt is not None:
            self._go_to_frame(nxt)

    def _jump_prev_beat(self) -> None:
        beats = sorted(getattr(self._state.doc, "beat_frames", None) or [])
        if not beats:
            beats = self._state.detect_audio_beats()
        cur = int(self._state.current_frame)
        prev = next((b for b in reversed(beats) if b < cur), None)
        if prev is not None:
            self._go_to_frame(prev)

    def _on_fps_changed(self, fps: int) -> None:
        self._state.doc.fps = fps
        self._playback.configure(fps, self._state.doc.total_frames)

    def _on_onion_toggled(self, checked: bool) -> None:
        self._state.onion_skin = checked
        self._state.save_onion_skin_settings()
        self._state.scene_dirty.emit()

    def eventFilter(self, obj, event) -> bool:
        from PySide6.QtCore import QEvent
        if obj is getattr(self, "_onion_chk", None) and event.type() == QEvent.Type.MouseButtonDblClick:
            self._open_onion_skin_options()
            return True
        return super().eventFilter(obj, event)

    def _open_onion_skin_options(self) -> None:
        from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QPushButton, QSpinBox
        dlg = QDialog(self)
        dlg.setWindowTitle("Onion Skin Options")
        dlg.setMinimumWidth(290)
        form = QFormLayout(dlg)

        chk_en = QCheckBox("Enable Onion Skins")
        chk_en.setChecked(bool(self._state.onion_skin))
        form.addRow(chk_en)

        sp_before = QSpinBox()
        sp_before.setRange(0, 15)
        sp_before.setValue(int(getattr(self._state, "onion_before", 2)))
        form.addRow("Frames Before (ស្រទាប់មុន):", sp_before)

        sp_after = QSpinBox()
        sp_after.setRange(0, 15)
        sp_after.setValue(int(getattr(self._state, "onion_after", 1)))
        form.addRow("Frames After (ស្រទាប់ក្រោយ):", sp_after)

        sp_step = QSpinBox()
        sp_step.setRange(1, 24)
        sp_step.setValue(int(getattr(self._state, "onion_step", 1)))
        form.addRow("Frame Step (ចន្លោះ Frame):", sp_step)

        sp_op = QSpinBox()
        sp_op.setRange(5, 95)
        sp_op.setSuffix("%")
        sp_op.setValue(int(round(float(getattr(self._state, "onion_opacity", 0.28)) * 100)))
        form.addRow("Opacity (ភាពច្បាស់):", sp_op)

        def _apply() -> None:
            self._state.onion_skin = chk_en.isChecked()
            self._state.onion_before = sp_before.value()
            self._state.onion_after = sp_after.value()
            self._state.onion_step = sp_step.value()
            self._state.onion_opacity = sp_op.value() / 100.0
            self._onion_chk.blockSignals(True)
            self._onion_chk.setChecked(self._state.onion_skin)
            self._onion_chk.blockSignals(False)
            self._state.save_onion_skin_settings()
            self._state.scene_dirty.emit()

        for w in (sp_before, sp_after, sp_step, sp_op):
            w.valueChanged.connect(lambda _v: _apply())
        chk_en.toggled.connect(lambda _c: _apply())

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        rst = QPushButton("Reset")
        rst.clicked.connect(lambda: (
            chk_en.setChecked(True), sp_before.setValue(2), sp_after.setValue(1),
            sp_step.setValue(1), sp_op.setValue(28),
        ))
        btns.addButton(rst, QDialogButtonBox.ButtonRole.ResetRole)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        form.addRow(btns)
        dlg.exec()

    def _on_bones_toggled(self, checked: bool) -> None:
        self._state.show_bones = checked
        self._state.scene_dirty.emit()

    def _on_cc_toggled(self, checked: bool) -> None:
        self._state.show_subtitles = checked
        self._state.scene_dirty.emit()

    def _on_motion_path_toggled(self, checked: bool) -> None:
        self._state.show_motion_path = checked
        self._state.scene_dirty.emit()

    def _toggle_frame_zero(self) -> None:
        cur = self._state.current_frame
        if cur != 0:
            self._last_nonzero_frame = cur
            self._go_to_frame(0)
        else:
            self._go_to_frame(max(1, self._last_nonzero_frame))

    def _set_timeline_mode(self, mode: str) -> None:
        if mode == "graph":
            mode = "channels"
        self._mode_channels_btn.setChecked(mode == "channels")
        self._mode_seq_btn.setChecked(mode == "sequencer")
        self._dope_sheet._sequencer_mode = (mode == "sequencer")
        self._seq_ctx_widget.setVisible(mode == "sequencer")
        self._graph_ctx_widget.setVisible(False)
        self._graph_widget.setVisible(False)
        self._scroll.setVisible(True)
        self._dope_sheet.update()

    def _push_keyframes(self, direction: int) -> None:
        step = max(1, self._push_spin.value()) * direction
        cur_f = self._state.current_frame
        layer = self._state.get_selected_layer()
        tracks = list(self._state.doc.camera_tracks.values())
        if layer is not None:
            tracks.extend(layer.tracks.values())
            if isinstance(layer, BoneLayer):
                tracks.extend(layer.bone_tracks.values())
            if hasattr(layer, "point_tracks"):
                tracks.extend(layer.point_tracks.values())
        moved = False
        own_tx = self._state.begin_undo_transaction("Push Keyframes")
        for tr in tracks:
            for kf in tr.keyframes:
                if kf.frame >= cur_f and kf.frame > 0:
                    kf.frame = max(1, kf.frame + step)
                    moved = True
            tr.keyframes.sort(key=lambda k: k.frame)
        if own_tx:
            self._state.commit_undo_transaction()
        if moved:
            self._state.scene_dirty.emit()
            self._dope_sheet.update()

    def _open_keyframe_details(self) -> None:
        from src.ui.components.keyframe_dialog import KeyframeInspectorDialog
        tracks = self._selected_tracks()
        if not tracks:
            return
        cur_f = self._state.current_frame
        target_tr = tracks[0]
        target_kf = next((k for k in target_tr.keyframes if k.frame == cur_f), None)
        if target_kf is None:
            for tr in tracks:
                kf = next((k for k in tr.keyframes if k.frame == cur_f), None)
                if kf is not None:
                    target_tr, target_kf = tr, kf
                    break
        if target_kf is None and target_tr.keyframes:
            target_kf = target_tr.keyframes[-1]
        if target_kf is not None:
            t_frame = target_kf.frame
            kfs_at_frame = [k for tr in tracks for k in tr.keyframes if k.frame == t_frame]
            if not kfs_at_frame:
                kfs_at_frame = [target_kf]
            def _live_refresh() -> None:
                self._state.scene_dirty.emit()
                self._dope_sheet.update()
                self._graph_widget.update()
            dlg = KeyframeInspectorDialog(
                t_frame,
                kfs_at_frame,
                on_changed=_live_refresh,
                parent=self,
            )
            dlg.exec()
            _live_refresh()

    def _toggle_consolidate(self, checked: bool) -> None:
        self._dope_sheet._consolidated = bool(checked)
        self._dope_sheet._recompute_size()

    def _on_graph_toggled(self, checked: bool) -> None:
        self._set_timeline_mode("graph" if checked else "channels")

    def toggle_effects_graph(self) -> None:
        self._open_motion_graphs()

    def _add_keyframe_at_current_frame(self) -> None:
        cur_f = int(self._state.current_frame)
        row = None
        sel_cell = getattr(self._dope_sheet, "_selected_cell", None)
        if sel_cell is not None:
            rows = self._dope_sheet._collect_rows()
            r_idx = sel_cell[0]
            if 0 <= r_idx < len(rows):
                row = rows[r_idx]
        if row is not None:
            self._dope_sheet._add_kf_at_frame(row, cur_f)
        else:
            self._state.keyframe_current_layer()
            self._dope_sheet._add_kf_at_frame(None, cur_f)
        self._dope_sheet.update()

    def _open_motion_graphs(self) -> None:
        span = self._active_keyframe_span()
        if span is None:
            return
        sf, ef, tlbl, cur_mode = span
        from src.ui.components.motion_graphs_dialog import MotionGraphsDialog

        tracks, _ = self._collect_active_tracks()
        init_custom: list[tuple[float, float]] | None = None
        for tr in tracks:
            kf0 = next((k for k in tr.keyframes if k.frame == sf), None)
            if kf0 is not None and getattr(kf0, "custom_curve", None):
                init_custom = list(kf0.custom_curve)
                break

        def _on_pick(mode: InterpolationType) -> None:
            own_tx = self._state.begin_undo_transaction("Change Motion Graph")
            # Clear any custom_curve on the span start keyframe(s) when choosing a preset
            for tr in tracks:
                for kf in tr.keyframes:
                    if kf.frame == sf:
                        kf.custom_curve = []
            idx = self._easing_combo.findData(mode)
            if idx >= 0:
                self._easing_combo.blockSignals(True)
                self._easing_combo.setCurrentIndex(idx)
                self._easing_combo.blockSignals(False)
            self.apply_easing_mode(mode)
            if own_tx:
                self._state.commit_undo_transaction()

        def _on_custom_curve(pts: list[tuple[float, float]]) -> None:
            own_tx = self._state.begin_undo_transaction("Edit Custom Motion Curve")
            changed = False
            for tr in tracks:
                for kf in tr.keyframes:
                    if kf.frame == sf:
                        kf.custom_curve = list(pts)
                        changed = True
            if own_tx:
                self._state.commit_undo_transaction()
            if changed:
                self._state.scene_dirty.emit()
                self._dope_sheet.update()
                self._graph_widget.update()

        fps = max(1, int(getattr(self._state.doc, "fps", 24) or 24))
        dlg = MotionGraphsDialog(
            current_mode=cur_mode,
            on_pick=_on_pick,
            span_info=(sf, ef, tlbl, fps),
            parent=self,
            initial_custom_curve=init_custom,
            on_custom_curve=_on_custom_curve,
        )
        dlg.exec()

    def _on_easing_combo_changed(self, idx: int) -> None:
        mode = self._easing_combo.itemData(idx)
        if isinstance(mode, InterpolationType):
            self.apply_easing_mode(mode, prompt_cycle=(mode == InterpolationType.CYCLE))

    def apply_easing_mode(self, mode: InterpolationType, *, prompt_cycle: bool = False) -> None:
        cur_f = self._state.current_frame
        tracks, _lbl = self._collect_active_tracks(mode)
        if not tracks:
            return
        changed = False
        # 0. Explicit selection of 2+ keyframes on the Dope Sheet (span [sel[0]..sel[-1]])
        sel_kfs = getattr(self._dope_sheet, "_selected_kfs", None)
        sel_frames = sorted({int(f) for _uid, f in sel_kfs}) if sel_kfs else []
        targets: list[tuple] = []
        if len(sel_frames) >= 2:
            target_fs = {sel_frames[-1]} if mode == InterpolationType.CYCLE else set(sel_frames[:-1])
            targets = [(tr, kf) for tr in tracks for kf in tr.keyframes if kf.frame in target_fs]
        if not targets:
            # 1. Exact keyframes at current frame
            at_curr = [(tr, kf) for tr in tracks for kf in tr.keyframes if kf.frame == cur_f]
            # 2. If playhead is BETWEEN two keyframes (span [k0, k1)), target k0 of that span (except Cycle which targets last kf)
            if not at_curr:
                if mode == InterpolationType.CYCLE:
                    targets = [(tr, tr.keyframes[-1]) for tr in tracks if len(tr.keyframes) >= 2]
                else:
                    span_starts = []
                    for tr in tracks:
                        kfs = tr.keyframes
                        for i in range(len(kfs) - 1):
                            if kfs[i].frame <= cur_f < kfs[i + 1].frame:
                                span_starts.append((tr, kfs[i]))
                                break
                    targets = span_starts if span_starts else [(tr, kf) for tr in tracks for kf in tr.keyframes]
            else:
                targets = at_curr

        if not targets:
            return

        if mode == InterpolationType.CYCLE:
            cycle_targets = [(tr, kf) for tr, kf in targets if kf.frame > 0]
            if not cycle_targets:
                return
            # Smart Moho Pro default: loop back to the first keyframe of the cycle (e.g. frame 1 or 0)
            rep_tr, rep_kf = cycle_targets[0]
            first_f = rep_tr.keyframes[0].frame if rep_tr.keyframes else 0
            default_target = max(0, min(rep_kf.frame - 1, first_f))
            cycle_kfs = []
            for _tr, kf in cycle_targets:
                if kf.interpolation != InterpolationType.CYCLE:
                    kf.cycle_mode = "absolute"
                    kf.cycle_target = default_target
                kf.interpolation = InterpolationType.CYCLE
                cycle_kfs.append(kf)
                changed = True

            def _live_refresh() -> None:
                self._state.scene_dirty.emit()
                self._dope_sheet.update()
                self._graph_widget.update()

            _live_refresh()
            if prompt_cycle:
                from src.ui.components.keyframe_dialog import KeyframeInspectorDialog
                dlg = KeyframeInspectorDialog(
                    rep_kf.frame,
                    cycle_kfs,
                    on_changed=_live_refresh,
                    parent=self,
                )
                dlg.exec()
                _live_refresh()
            return
        else:
            for _tr, kf in targets:
                kf.interpolation = mode
                changed = True
        if changed:
            self._state.scene_dirty.emit()
            self._dope_sheet.update()
            self._graph_widget.update()

    def _selected_tracks(self) -> list:
        layer = self._state.get_selected_layer()
        if layer is None:
            return []
        tracks = [tr for tr in layer.tracks.values() if tr.keyframes]
        if isinstance(layer, BoneLayer) and self._state.selected_bone_id:
            bid = self._state.selected_bone_id
            for s in ("angle", "x", "y", "length"):
                tr = layer.bone_tracks.get(f"{bid}:{s}")
                if tr is not None and tr.keyframes:
                    tracks.append(tr)
        return tracks

    def _on_cycle_changed(self, idx: int) -> None:
        mode = str(self._cycle_combo.itemData(idx) or "none")
        for tr in self._selected_tracks():
            tr.loop_mode = mode
        self._state.scene_dirty.emit()

    def _on_interval_changed(self, val: int) -> None:
        tracks = self._selected_tracks()
        if not tracks:
            return
        own_tx = self._state.begin_undo_transaction("Change Keyframe Interval")
        for tr in tracks:
            tr.interval = val
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()

    def _toggle_half_height(self) -> None:
        win = self.window()
        dock = self.parentWidget()
        if win is not None and dock is not None and hasattr(win, "resizeDocks"):
            from PySide6.QtWidgets import QDockWidget
            if isinstance(dock, QDockWidget):
                target_h = 200 if dock.height() > win.height() * 0.38 else int(win.height() * 0.5)
                win.resizeDocks([dock], [target_h], Qt.Orientation.Vertical)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dropEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            for u in event.mimeData().urls():
                if u.isLocalFile():
                    self._state.import_media_file(u.toLocalFile(), start_frame=self._state.current_frame)
            event.acceptProposedAction()
        else:
            super().dropEvent(event)

    def _scroll_to_frame(self, frame: int) -> None:
        if not hasattr(self, "_scroll") or not hasattr(self, "_dope_sheet"):
            return
        hbar = self._scroll.horizontalScrollBar()
        if hbar is None:
            return
        if int(frame) <= 0:
            hbar.setValue(0)
            return
        label_w = int(getattr(self._dope_sheet, "LABEL_W", 165))
        fw = float(getattr(self._dope_sheet, "_frame_w", 12.0))
        x = int(label_w + float(frame) * fw)
        vp_w = max(1, self._scroll.viewport().width())
        cur_scroll = hbar.value()
        if x < cur_scroll + label_w + 24 or x > cur_scroll + vp_w - 40:
            hbar.setValue(max(0, min(hbar.maximum(), x - vp_w // 2)))

    def _go_to_frame(self, f: int) -> None:
        clamped = max(0, min(self._state.doc.total_frames - 1, f))
        self._playback.set_frame(clamped)
        self._state.set_frame(clamped)
        self._scroll_to_frame(clamped)

    def _cycle_ruler_time_mode(self) -> None:
        order = ("both", "time", "frames")
        labels = {"both": "⏱ s + F", "time": "⏱ min/s", "frames": "# Frames"}
        cur = getattr(self._dope_sheet, "_ruler_time_mode", "both")
        nxt = order[(order.index(cur) + 1) % len(order)] if cur in order else "both"
        self._dope_sheet._ruler_time_mode = nxt
        if hasattr(self, "_time_unit_btn"):
            self._time_unit_btn.setText(labels[nxt])
        self._dope_sheet.update()

    def _cycle_display_quality(self) -> None:
        order = ("full", "fast", "outline")
        cur = getattr(self._state, "display_quality", "full")
        nxt = order[(order.index(cur) + 1) % len(order)] if cur in order else "full"
        self._state.set_display_quality(nxt)

    def sync_mixer_volumes(self) -> None:
        doc = self._state.doc
        if self._video_audio_output is not None:
            self._video_audio_output.setVolume(max(0.0, min(1.0, float(getattr(doc, "video_volume", 1.0)))))
        for idx, tr in enumerate(doc.audio_tracks):
            key = f"{idx}:{getattr(tr, 'id', '') or tr.file_path}"
            pair = self._active_players.get(key)
            if pair is None:
                continue
            _player, out = pair
            cat = str(getattr(tr, "category", "voice") or "voice").lower()
            v_cat = "bg" if cat in ("bg", "bg_music") else cat
            vol = float(getattr(tr, "volume", 1.0)) * float(getattr(doc, f"{v_cat}_volume", 1.0))
            out.setVolume(max(0.0, min(1.0, vol)))

    def _is_music_track(self, tr) -> bool:
        cat = str(getattr(tr, "category", "voice") or "voice").lower()
        return cat in ("bg", "bg_music") or str(getattr(tr, "id", "")).startswith("vis_")

    def _find_active_audio_track(self, frame: int, want_music: bool):
        for tr in self._state.doc.audio_tracks:
            if self._is_music_track(tr) != want_music or not getattr(tr, "file_path", ""):
                continue
            sf = max(0, int(tr.start_frame))
            dur = max(8, len(getattr(tr, "waveform_peaks", []) or []))
            if sf <= frame < sf + dur:
                return tr
        return None

    def _find_all_active_audio_tracks(self, frame: int) -> dict[str, object]:
        active: dict[str, object] = {}
        for idx, tr in enumerate(self._state.doc.audio_tracks):
            if not getattr(tr, "file_path", ""):
                continue
            sf = max(0, int(tr.start_frame))
            dur = max(8, len(getattr(tr, "waveform_peaks", []) or []))
            if sf <= frame < sf + dur:
                key = f"{idx}:{getattr(tr, 'id', '') or tr.file_path}"
                active[key] = tr
        return active

    def _acquire_player_pair(self):
        if self._player_pool:
            return self._player_pool.pop()
        if not _HAS_MULTIMEDIA:
            return None
        out = QAudioOutput(self)
        player = QMediaPlayer(self)
        player.setAudioOutput(out)
        return (player, out)

    def _stop_scrub_audio(self) -> None:
        if self._state.is_playing:
            return
        for key in list(self._active_players.keys()):
            player, out = self._active_players.pop(key)
            player.pause()
            self._player_pool.append((player, out))

    def _sync_audio_players_at_frame(self, frame: int, force_seek: bool = False) -> None:
        is_scrub = not self._state.is_playing
        fps = max(1, self._state.doc.fps)
        jumped = (
            is_scrub
            or self._last_audio_sync_frame is None
            or frame < self._last_audio_sync_frame
            or frame > self._last_audio_sync_frame + max(4, fps // 4)
        )
        self._last_audio_sync_frame = frame
        active_by_key = self._find_all_active_audio_tracks(frame)

        # Pause and recycle players whose tracks are no longer active at this frame
        for key in list(self._active_players.keys()):
            if key not in active_by_key:
                player, out = self._active_players.pop(key)
                player.pause()
                self._player_pool.append((player, out))

        # Start or seek every active track simultaneously (Voice, BG Music, SFX, overlapping clips)
        for key, tr in active_by_key.items():
            pair = self._active_players.get(key)
            is_new = pair is None
            if is_new:
                pair = self._acquire_player_pair()
                if pair is None:
                    continue
                self._active_players[key] = pair
            player, _out = pair
            if is_new or force_seek or jumped:
                src = QUrl.fromLocalFile(tr.file_path)
                if player.source() != src:
                    player.setSource(src)
                rel_f = max(0, frame - tr.start_frame)
                player.setPosition(int((rel_f / fps) * 1000))
                player.play()
        self.sync_mixer_volumes()
        if is_scrub and active_by_key:
            tmr = getattr(self, "_scrub_stop_timer", None)
            if tmr is None:
                from PySide6.QtCore import QTimer
                tmr = QTimer(self)
                tmr.setSingleShot(True)
                tmr.timeout.connect(self._stop_scrub_audio)
                self._scrub_stop_timer = tmr
            tmr.start(95)

    def _on_playback_state(self, playing: bool) -> None:
        self._state.is_playing = bool(playing)
        self.sync_mixer_volumes()
        fps = max(1, self._state.doc.fps)
        if playing:
            self._sync_audio_players_at_frame(self._state.current_frame, force_seek=True)
        else:
            self._last_audio_sync_frame = None
            for key in list(self._active_players.keys()):
                player, out = self._active_players.pop(key)
                player.pause()
                self._player_pool.append((player, out))
        if self._video_audio_player is not None:
            from src.core.model.types import LayerType
            vlayers = [l for l in self._state.doc.layers if l.layer_type == LayerType.VIDEO and getattr(l, "visible", True) and getattr(l, "video_path", "")]
            if playing and vlayers:
                vl = vlayers[0]
                if self._video_audio_player.source() != QUrl.fromLocalFile(vl.video_path):
                    self._video_audio_player.setSource(QUrl.fromLocalFile(vl.video_path))
                rel_f = max(0, self._state.current_frame - getattr(vl, "start_frame", 0))
                self._video_audio_player.setPosition(int((rel_f / fps) * 1000))
                self._video_audio_player.play()
            else:
                self._video_audio_player.pause()

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        bg = "#F8FAFC" if light else "#14171D"
        bar = "#E8ECF1" if light else "#1C2029"
        bdr = "#CBD5E1" if light else "#282E3A"
        in_bg = "#FFFFFF" if light else "#11141A"
        in_bdr = "#CBD5E1" if light else "#2A313F"
        fg = "#0F172A" if light else "#E2E8F0"
        handle = "#CBD5E1" if light else "#2E3646"
        self.setStyleSheet(
            f"""
            QWidget#ModernTimelinePanel {{ background-color: {bg}; }}
            QWidget#TimelineToolbar {{ background-color: {bar}; border-bottom: 1px solid {bdr}; color: {fg}; }}
            QWidget#ModernTimelinePanel QComboBox,
            QWidget#ModernTimelinePanel QSpinBox,
            QWidget#ModernTimelinePanel QToolButton#ComboDropdownBtn {{
                background-color: {in_bg};
                border: 1px solid {in_bdr};
                color: {fg};
                padding: 1px 6px;
                font-size: 11px;
            }}
            QWidget#ModernTimelinePanel QComboBox:hover,
            QWidget#ModernTimelinePanel QSpinBox:hover,
            QWidget#ModernTimelinePanel QToolButton#ComboDropdownBtn:hover {{ border-color: #3B82F6; }}
            QWidget#ModernTimelinePanel QScrollBar:horizontal {{ background: {bg}; height: 10px; margin: 0px; border-top: 1px solid {bdr}; }}
            QWidget#ModernTimelinePanel QScrollBar::handle:horizontal {{ background: {handle}; min-width: 28px; margin: 2px; }}
            QWidget#ModernTimelinePanel QScrollBar::handle:horizontal:hover {{ background: #3B82F6; }}
            QWidget#ModernTimelinePanel QScrollBar:vertical {{ background: {bg}; width: 10px; margin: 0px; border-left: 1px solid {bdr}; }}
            QWidget#ModernTimelinePanel QScrollBar::handle:vertical {{ background: {handle}; min-height: 24px; margin: 2px; }}
            QWidget#ModernTimelinePanel QScrollBar::handle:vertical:hover {{ background: #3B82F6; }}
            QWidget#ModernTimelinePanel QScrollBar::add-line,
            QWidget#ModernTimelinePanel QScrollBar::sub-line {{ width: 0px; height: 0px; background: transparent; }}
            QWidget#ModernTimelinePanel QScrollBar::add-page,
            QWidget#ModernTimelinePanel QScrollBar::sub-page {{ background: transparent; }}
            QWidget#ModernTimelinePanel QAbstractScrollArea::corner {{ background: {bg}; }}
            """
        )
        if hasattr(self, "_graphs_btn"):
            g_fg = "#0369A1" if light else "#38BDF8"
            g_bg = "#E0F2FE" if light else "#142236"
            g_bd = "#0284C7" if light else "#2A3F5F"
            g_dis_fg = "#94A3B8" if light else "#475569"
            g_dis_bg = "#F1F5F9" if light else "#14171D"
            self._graphs_btn.setStyleSheet(
                f"QPushButton {{ padding: 0px 8px; font-size: 11px; color: {g_fg}; border: 1px solid {g_bd}; background: {g_bg}; font-weight: 600; }}"
                "QPushButton:hover { background: #0284C7; border-color: #38BDF8; color: #FFFFFF; }"
                f"QPushButton:disabled {{ color: {g_dis_fg}; border-color: {bdr}; background: {g_dis_bg}; }}"
            )
        if hasattr(self, "_time_unit_btn"):
            t_fg = "#0F766E" if light else "#5EEAD4"
            t_bg = "#CCFBF1" if light else "#1A2E2E"
            t_bd = "#0D9488" if light else "#2D4A48"
            t_hv = "#99F6E4" if light else "#234242"
            self._time_unit_btn.setStyleSheet(
                f"QPushButton {{ padding: 0px 7px; font-size: 11px; color: {t_fg}; border: 1px solid {t_bd}; border-radius: 0px; background: {t_bg}; }}"
                f"QPushButton:hover {{ background: {t_hv}; border-color: {t_fg}; }}"
            )
        if hasattr(self, "_tl_icon_btns"):
            chk_bg = "#DBEAFE" if light else "#1E3A8A"
            chk_bd = "#2563EB" if light else "#3B82F6"
            chk_fg = "#1D4ED8" if light else "#FFFFFF"
            btn_css = (
                f"QPushButton, QToolButton {{ background: transparent; border: 1px solid transparent; padding: 0px 3px; margin: 0px; color: {fg}; }}"
                f"QPushButton:hover, QToolButton:hover {{ background: rgba(148, 163, 184, 0.20); border: 1px solid {bdr}; }}"
                f"QPushButton:checked, QToolButton:checked {{ background: {chk_bg}; border: 1px solid {chk_bd}; color: {chk_fg}; }}"
            )
            for b in self._tl_icon_btns:
                b.setStyleSheet(btn_css)
        if hasattr(self, "_onion_menu_panel"):
            om_bg = "#FFFFFF" if light else "#1C2029"
            om_btn = "#F1F5F9" if light else "#242424"
            om_hov = "#E2E8F0" if light else "#343434"
            om_acc = "#2563EB" if light else "#5CC8D7"
            _cs = getattr(self, "_onion_chk_svg", "")
            self._onion_menu_panel.setStyleSheet(
                f"QWidget {{ background: {om_bg}; color: {fg}; }}"
                "QCheckBox { spacing: 8px; font-size: 11px; padding: 3px 4px; background: transparent; }"
                f"QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {bdr}; border-radius: 0px; background: {in_bg}; }}"
                f'QCheckBox::indicator:checked {{ background: {in_bg}; border: 1px solid {om_acc}; image: url("{_cs}"); }}'
                f"QLabel {{ font-size: 11px; color: {fg}; background: transparent; }}"
                f"QPushButton {{ background: {om_btn}; border: 1px solid {bdr}; border-radius: 0px; color: {fg}; padding: 4px 10px; font-size: 11px; }}"
                f"QPushButton:hover {{ background: {om_hov}; border-color: {om_acc}; }}"
            )
        if hasattr(self, "_disp_menu_cbs"):
            dm_css = (
                f"QCheckBox {{ padding: 4px 10px; spacing: 8px; color: {fg}; background: transparent; }}"
                "QCheckBox:hover { background: #2563EB; color: #FFFFFF; border-radius: 0px; }"
            )
            for _dcb, _mk_ico in self._disp_menu_cbs:
                _dcb.setStyleSheet(dm_css)
                _dcb.setIcon(_mk_ico())

    def refresh_icons(self) -> None:
        from src.ui.modern_icons import make_studio_icon
        if hasattr(self, "_graphs_btn"):
            from src.ui.theme import is_light_mode
            self._graphs_btn.setIcon(make_studio_icon("graphs", color="#1D4ED8" if is_light_mode() else "#38BDF8", size=14))
        if hasattr(self, "_display_btn"):
            self._display_btn.setIcon(make_studio_icon("display", size=14))
        if hasattr(self, "_dope_sheet"):
            self._dope_sheet.update()
        self.update()
