from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QVariantAnimation
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabBar,
    QVBoxLayout,
    QWidget,
)

from src.core.model.document import Document
from src.core.model.layers import BoneLayer, VectorLayer
from src.state.studio_state import StudioState
from src.ui.components.spinner import MathSpinBox as QSpinBox
from src.ui.icons import make_action_icon
from src.ui.modern_icons import make_studio_icon
from src.ui.tool_options_bar import ToolHintBar, ToolOptionsBar

class StageContainerWidget(QWidget):
    """Framed Stage Panel with Chrome-style project tabs, header bar, and ViewportWidget."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._open_docs: list[Document] = [state.doc]
        self._tab_export_pct: dict[str, int] = {}
        self._switching_tab = False
        from src.ui.viewport import ViewportWidget
        self.viewport = ViewportWidget(state, self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)

        self.top_nav_widget = QWidget(self)
        self.top_nav_widget.setObjectName("ModernTopNav")
        self.top_nav_widget.setStyleSheet(
            "QWidget#ModernTopNav { background-color: #14171D; border-bottom: 1px solid #282E3A; }"
        )
        top_nav_layout = QVBoxLayout(self.top_nav_widget)
        top_nav_layout.setContentsMargins(0, 0, 0, 0)
        top_nav_layout.setSpacing(0)

        tab_row = QHBoxLayout()
        tab_row.setContentsMargins(4, 2, 4, 0)
        tab_row.setSpacing(4)
        self.home_btn = QPushButton("Home")
        self.home_btn.setIcon(make_studio_icon("home", size=14))
        self.home_btn.setIconSize(QSize(14, 14))
        self.home_btn.setFixedHeight(24)
        self.home_btn.setToolTip("Open Home Dashboard")
        tab_row.addWidget(self.home_btn)

        self.tab_bar = QTabBar()
        self.tab_bar.setTabsClosable(True)
        self.tab_bar.setMovable(True)
        self.tab_bar.setExpanding(False)
        self.tab_bar.setUsesScrollButtons(True)
        self.tab_bar.addTab(state.doc.name)
        self.tab_bar.currentChanged.connect(self._on_tab_changed)
        self.tab_bar.tabCloseRequested.connect(self._on_tab_closed)
        self.tab_bar.tabMoved.connect(self._on_tab_moved)
        tab_row.addWidget(self.tab_bar)

        new_tab_btn = QPushButton()
        self.new_tab_btn = new_tab_btn
        new_tab_btn.setIcon(make_studio_icon("plus", size=14))
        new_tab_btn.setIconSize(QSize(14, 14))
        new_tab_btn.setFixedSize(26, 24)
        new_tab_btn.setStyleSheet("padding: 0px;")
        new_tab_btn.setToolTip("New Project Tab (Ctrl+N)")
        new_tab_btn.clicked.connect(self.open_new_blank_tab)
        tab_row.addWidget(new_tab_btn)
        tab_row.addStretch()

        from src.ui.theme import is_light_mode
        self._quick_search_btn = QPushButton()
        self._quick_search_btn.setFixedSize(26, 24)
        self._quick_search_btn.setStyleSheet("padding: 0px;")
        self._quick_search_btn.setToolTip("Command Palette (Ctrl+K) — Search Tools, Panels & Actions")
        self._quick_search_btn.setIcon(make_studio_icon("search", size=14))
        self._quick_search_btn.setIconSize(QSize(14, 14))
        self._quick_search_btn.clicked.connect(lambda: getattr(self.window(), "_open_command_palette", lambda: None)())
        tab_row.addWidget(self._quick_search_btn)

        self._quick_theme_btn = QPushButton()
        self._quick_theme_btn.setFixedSize(26, 24)
        self._quick_theme_btn.setStyleSheet("padding: 0px;")
        self._quick_theme_btn.setToolTip("Toggle Dark / Light Theme (ប្តូរផ្ទៃងងឹត/ភ្លឺ)")
        self._quick_theme_btn.setIcon(make_studio_icon("theme_sun" if not is_light_mode() else "theme_moon", size=14))
        self._quick_theme_btn.setIconSize(QSize(14, 14))
        self._quick_theme_btn.clicked.connect(self._toggle_app_theme)
        tab_row.addWidget(self._quick_theme_btn)

        top_nav_layout.addLayout(tab_row)
        self._state.document_changed.connect(self._sync_active_tab)

        self._stage_footer = QWidget()
        self._stage_footer.setObjectName("ModernStageFooter")
        self._stage_footer.setStyleSheet(
            "QWidget#ModernStageFooter { background-color: #191D26; border-top: 1px solid #282E3A; }"
        )
        self._stage_footer_layout = QVBoxLayout(self._stage_footer)
        self._stage_footer_layout.setContentsMargins(6, 3, 6, 3)
        self._stage_footer_layout.setSpacing(2)

        self._stage_row_top = QHBoxLayout()
        self._stage_row_top.setContentsMargins(0, 0, 0, 0)
        self._stage_row_top.setSpacing(6)
        self._stage_row_bottom = QHBoxLayout()
        self._stage_row_bottom.setContentsMargins(0, 0, 0, 0)
        self._stage_row_bottom.setSpacing(6)
        self._stage_footer_layout.addLayout(self._stage_row_top)
        self._stage_footer_layout.addLayout(self._stage_row_bottom)

        self._stage_title_lbl = QLabel("Stage")
        self._stage_title_lbl.setToolTip("Space+Drag: Pan | Wheel: Zoom")
        self._stage_title_lbl.setStyleSheet("font-weight: bold;")

        self._transport_widget = QWidget()
        self._transport_layout = QHBoxLayout(self._transport_widget)
        self._transport_layout.setContentsMargins(0, 0, 0, 0)
        self._transport_layout.setSpacing(2)

        self._playback = None
        self._frame_tools_widget = QWidget()
        frame_tools_layout = QHBoxLayout(self._frame_tools_widget)
        frame_tools_layout.setContentsMargins(0, 0, 0, 0)
        frame_tools_layout.setSpacing(4)

        self._frame_spin = QSpinBox()
        self._frame_spin.setFixedHeight(22)
        self._frame_spin.setRange(0, max(0, state.doc.total_frames - 1))
        self._frame_spin.setValue(state.current_frame)
        self._frame_spin.valueChanged.connect(self._on_stage_spin_frame)
        frame_tools_layout.addWidget(QLabel("Frame:"))
        frame_tools_layout.addWidget(self._frame_spin)

        self._total_spin = QSpinBox()
        self._total_spin.setFixedHeight(22)
        self._total_spin.setRange(12, 1000000)
        self._total_spin.setValue(state.doc.total_frames)
        self._total_spin.setToolTip("Total Frames in Timeline (1440f = 1 min @ 24fps)")
        self._total_spin.valueChanged.connect(self._on_stage_total_frames_changed)
        frame_tools_layout.addWidget(QLabel("Total:"))
        frame_tools_layout.addWidget(self._total_spin)

        from src.ui.components.canvas_ratio_dialog import detect_ratio_label
        self._canvas_ratio_btn = QPushButton()
        self._canvas_ratio_btn.setFixedHeight(22)
        self._canvas_ratio_btn.setToolTip("Canvas Size & Aspect Ratio (Custom, 9:16, 16:9, 1:1, 4:3, 3:4, 2.35:1)")
        self._canvas_ratio_btn.setStyleSheet(
            "QPushButton { padding: 0px 8px; font-size: 11px; color: #E2E8F0; background: #11141A; border: 1px solid #2A313F; border-radius: 0px; }"
            "QPushButton:hover { background: #1E2532; border-color: #38BDF8; color: #38BDF8; }"
        )
        self._canvas_ratio_btn.setIcon(make_studio_icon("ratio", size=14))
        self._canvas_ratio_btn.setIconSize(QSize(14, 14))
        def _sync_ratio_btn() -> None:
            dw, dh = int(self._state.doc.width), int(self._state.doc.height)
            rlbl = detect_ratio_label(dw, dh)
            self._canvas_ratio_btn.setText(f"{rlbl} ({dw}×{dh})")

        def _open_canvas_ratio_dlg() -> None:
            from src.ui.components.canvas_ratio_dialog import CanvasRatioDialog
            dlg = CanvasRatioDialog(self._state, self.viewport, self.window())
            dlg.exec()
            _sync_ratio_btn()

        self._sync_ratio_btn = _sync_ratio_btn
        self._canvas_ratio_btn.clicked.connect(_open_canvas_ratio_dlg)
        _sync_ratio_btn()
        self._state.document_changed.connect(_sync_ratio_btn)
        frame_tools_layout.addWidget(self._canvas_ratio_btn)

        self._view_preset_combo = QComboBox()
        self._view_preset_combo.setFixedHeight(22)
        self._view_preset_combo.setToolTip("ប្តូរមុំមើលឆាក (Front / Top / Back / Left / Right / Bottom / 3D Orbit)")
        self._view_preset_combo.setStyleSheet(
            "QComboBox { padding: 0px 6px; font-size: 11px; color: #E2E8F0; background: #11141A; border: 1px solid #2A313F; border-radius: 0px; }"
            "QComboBox:hover { border-color: #38BDF8; }"
        )
        self._view_presets = [
            ("Front (មុខ)", None),
            ("Top (លើ)", (0.0, 85.0)),
            ("Bottom (ក្រោម)", (0.0, -85.0)),
            ("Left (ឆ្វេង)", (90.0, 0.0)),
            ("Right (ស្តាំ)", (-90.0, 0.0)),
            ("Back (ក្រោយ)", (180.0, 0.0)),
            ("3D Orbit", (-25.0, 35.0)),
        ]
        for lbl, _ang in self._view_presets:
            self._view_preset_combo.addItem(lbl)
        self._view_preset_combo.currentIndexChanged.connect(self._on_view_preset_changed)
        frame_tools_layout.addWidget(self._view_preset_combo)

        self._view_3d_btn = QPushButton("3D Orbit")
        self._view_3d_btn.setIcon(make_studio_icon("orbit_3d", size=14))
        self._view_3d_btn.setIconSize(QSize(14, 14))
        self._view_3d_btn.setCheckable(True)
        self._view_3d_btn.setChecked(bool(state.view_3d_enabled))
        self._view_3d_btn.setFixedHeight(22)
        self._view_3d_btn.setToolTip("Toggle 2.5D Layer Space + 3D Orbit Preview (or use Orbit tool [9] / Alt+Drag in 3D)")
        self._view_3d_btn.setStyleSheet(
            "QPushButton { padding: 0px 8px; font-size: 11px; color: #E2E8F0; background: #11141A; border: 1px solid #2A313F; border-radius: 0px; }"
            "QPushButton:hover { border-color: #38BDF8; }"
            "QPushButton:checked { background: #0C4A6E; border-color: #38BDF8; color: #38BDF8; font-weight: bold; }"
        )
        self._view_3d_btn.toggled.connect(self._on_toggle_view_3d)
        frame_tools_layout.addWidget(self._view_3d_btn)

        self._front_2d_btn = QPushButton("Front 2D")
        self._front_2d_btn.setIcon(make_studio_icon("front_2d", size=14))
        self._front_2d_btn.setIconSize(QSize(14, 14))
        self._front_2d_btn.setFixedHeight(22)
        self._front_2d_btn.setToolTip("Reset 3D Orbit back to straight Front 2D view")
        self._front_2d_btn.setStyleSheet(
            "QPushButton { padding: 0px 8px; font-size: 11px; color: #F8FAFC; background: #1E293B; border: 1px solid #384357; border-radius: 0px; }"
            "QPushButton:hover { border-color: #5EEAD4; color: #5EEAD4; }"
        )
        self._front_2d_btn.setVisible(bool(state.view_3d_enabled))
        self._front_2d_btn.clicked.connect(self._on_reset_front_2d)
        frame_tools_layout.addWidget(self._front_2d_btn)

        self._stage_bar_compact: bool | None = None
        self._update_stage_bar_layout()

        self._state.frame_changed.connect(self._sync_stage_frame_spin)
        self._state.document_changed.connect(self._sync_stage_doc_controls)
        self._state.scene_dirty.connect(self._sync_stage_3d_buttons)
        self._state.selection_changed.connect(self._sync_stage_3d_buttons)
        self._view_3d_anim = None

        self.tool_options_bar = ToolOptionsBar(state, self.viewport, self.top_nav_widget)
        top_nav_layout.addWidget(self.tool_options_bar)
        self.tool_hint_bar = ToolHintBar(state, self.top_nav_widget)
        top_nav_layout.addWidget(self.tool_hint_bar)
        layout.addWidget(self.top_nav_widget)
        layout.addWidget(self.viewport, stretch=1)
        layout.addWidget(self._stage_footer)
        self.apply_theme_styles()

    def _clear_hbox_items(self, box: QHBoxLayout) -> None:
        while box.count():
            box.takeAt(0)

    def _update_stage_bar_layout(self) -> None:
        """Place transport + frame tools on one row when wide, or stack play on top and frames on bottom when narrow."""
        needed = (
            self._stage_title_lbl.sizeHint().width()
            + self._transport_widget.sizeHint().width()
            + self._frame_tools_widget.sizeHint().width()
            + 40
        )
        compact = self.width() > 0 and self.width() < max(560, needed)
        if compact == self._stage_bar_compact:
            return
        self._stage_bar_compact = compact

        self._clear_hbox_items(self._stage_row_top)
        self._clear_hbox_items(self._stage_row_bottom)

        if compact:
            self._stage_row_top.addStretch(1)
            self._stage_row_top.addWidget(self._transport_widget)
            self._stage_row_top.addStretch(1)

            self._stage_row_bottom.addWidget(self._stage_title_lbl)
            self._stage_row_bottom.addStretch(1)
            self._stage_row_bottom.addWidget(self._frame_tools_widget)
        else:
            self._stage_row_top.addWidget(self._stage_title_lbl)
            self._stage_row_top.addStretch(1)
            self._stage_row_top.addWidget(self._transport_widget)
            self._stage_row_top.addStretch(1)
            self._stage_row_top.addWidget(self._frame_tools_widget)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_stage_bar_layout()

    def _on_stage_spin_frame(self, val: int) -> None:
        if self._playback is not None:
            self._playback.set_frame(val)
        self._state.set_frame(val)

    def _on_stage_total_frames_changed(self, total: int) -> None:
        self._state.doc.total_frames = max(12, total)
        self._sync_stage_doc_controls()
        self._state.document_changed.emit()

    def _sync_stage_frame_spin(self, frame: int) -> None:
        self._frame_spin.blockSignals(True)
        self._frame_spin.setValue(frame)
        self._frame_spin.blockSignals(False)

    def _sync_stage_doc_controls(self) -> None:
        self._frame_spin.setRange(0, max(0, self._state.doc.total_frames - 1))
        self._total_spin.blockSignals(True)
        self._total_spin.setValue(self._state.doc.total_frames)
        self._total_spin.blockSignals(False)
        if self._playback is not None:
            self._playback.configure(self._state.doc.fps, self._state.doc.total_frames)

    def attach_playback(self, playback) -> None:
        """Mount Play/Transport controls and mm:ss duration label onto the Stage Control Bar."""
        from src.ui.icons import make_action_icon
        self._playback = playback
        while self._transport_layout.count():
            it = self._transport_layout.takeAt(0)
            if it.widget() is not None:
                it.widget().deleteLater()

        def _go(frame: int) -> None:
            clamped = max(0, min(self._state.doc.total_frames - 1, frame))
            playback.set_frame(clamped)
            self._state.set_frame(clamped)

        start_btn = QPushButton()
        self._start_btn = start_btn
        start_btn.setIcon(make_studio_icon("skip_start", size=14))
        start_btn.setIconSize(QSize(14, 14))
        start_btn.setToolTip("Jump to Start / Frame 0 (Home)")
        start_btn.setShortcut("Home")
        start_btn.setFixedSize(26, 22)
        start_btn.setStyleSheet("padding: 0px;")
        start_btn.clicked.connect(lambda: _go(0))
        self._transport_layout.addWidget(start_btn)

        back_btn = QPushButton()
        self._back_btn = back_btn
        back_btn.setIcon(make_studio_icon("step_back", size=14))
        back_btn.setIconSize(QSize(14, 14))
        back_btn.setToolTip("Step Back 1 Frame (Shift+Left)")
        back_btn.setShortcut("Shift+Left")
        back_btn.setFixedSize(24, 22)
        back_btn.setStyleSheet("padding: 0px;")
        back_btn.clicked.connect(lambda: _go(self._state.current_frame - 1))
        self._transport_layout.addWidget(back_btn)

        self._play_btn = QPushButton("Play")
        self._play_btn.setIcon(make_studio_icon("play", color="#FFFFFF", size=14))
        self._play_btn.setIconSize(QSize(14, 14))
        self._play_btn.setFixedHeight(22)
        self._play_btn.setMinimumWidth(68)
        self._play_btn.setStyleSheet(
            "QPushButton { background: #2563EB; border: 1px solid #3B82F6; color: #FFFFFF; font-weight: 700; padding: 0px 10px; border-radius: 0px; }"
            "QPushButton:hover { background: #1D4ED8; border-color: #60A5FA; }"
        )
        self._play_btn.clicked.connect(playback.toggle)
        self._transport_layout.addWidget(self._play_btn)

        self._stop_btn = QPushButton()
        self._stop_btn.setIcon(make_studio_icon("stop_square", size=12))
        self._stop_btn.setIconSize(QSize(12, 12))
        self._stop_btn.setToolTip("Stop & Return to Frame 0")
        self._stop_btn.setFixedSize(24, 22)
        self._stop_btn.setStyleSheet("padding: 0px;")
        self._stop_btn.clicked.connect(playback.stop)
        self._transport_layout.addWidget(self._stop_btn)

        fwd_btn = QPushButton()
        self._fwd_btn = fwd_btn
        fwd_btn.setIcon(make_studio_icon("step_fwd", size=14))
        fwd_btn.setIconSize(QSize(14, 14))
        fwd_btn.setToolTip("Step Forward 1 Frame (Shift+Right)")
        fwd_btn.setShortcut("Shift+Right")
        fwd_btn.setFixedSize(24, 22)
        fwd_btn.setStyleSheet("padding: 0px;")
        fwd_btn.clicked.connect(lambda: _go(self._state.current_frame + 1))
        self._transport_layout.addWidget(fwd_btn)

        end_btn = QPushButton()
        self._end_btn = end_btn
        end_btn.setIcon(make_studio_icon("skip_end", size=14))
        end_btn.setIconSize(QSize(14, 14))
        end_btn.setToolTip("Jump to End Frame (End)")
        end_btn.setShortcut("End")
        end_btn.setFixedSize(26, 22)
        end_btn.setStyleSheet("padding: 0px;")
        end_btn.clicked.connect(lambda: _go(self._state.doc.total_frames - 1))
        self._transport_layout.addWidget(end_btn)

        self._loop_btn = QPushButton()
        self._loop_btn.setIcon(make_studio_icon("loop", size=14))
        self._loop_btn.setIconSize(QSize(14, 14))
        self._loop_btn.setCheckable(True)
        self._loop_btn.setChecked(True)
        self._loop_btn.setFixedSize(26, 22)
        self._loop_btn.setStyleSheet("padding: 0px;")
        self._loop_btn.setToolTip("Loop Playback Toggle")
        self._loop_btn.toggled.connect(playback.set_loop)
        self._transport_layout.addWidget(self._loop_btn)

        self._speed_combo = QComboBox()
        for slbl, sval in (("0.25×", 0.25), ("0.5×", 0.5), ("1×", 1.0), ("1.5×", 1.5), ("2×", 2.0)):
            self._speed_combo.addItem(slbl, sval)
        self._speed_combo.setCurrentIndex(2)
        self._speed_combo.setFixedHeight(22)
        self._speed_combo.setFixedWidth(56)
        self._speed_combo.setToolTip("Playback Speed")
        self._speed_combo.currentIndexChanged.connect(
            lambda _i: playback.set_speed(float(self._speed_combo.currentData() or 1.0))
        )
        self._transport_layout.addWidget(self._speed_combo)

        self._duration_lbl = QLabel("00:00 / 01:00")
        self._duration_lbl.setToolTip("Current Time / Total Video Duration (mm:ss)")
        self._transport_layout.addWidget(self._duration_lbl)
        self.apply_theme_styles()

        def _sync_dur(*_a) -> None:
            fps = max(1, self._state.doc.fps)
            cur_s = int(self._state.current_frame / fps)
            tot_s = int(self._state.doc.total_frames / fps)
            self._duration_lbl.setText(f"{cur_s // 60:02d}:{cur_s % 60:02d} / {tot_s // 60:02d}:{tot_s % 60:02d}")

        def _sync_play(playing: bool) -> None:
            self._play_btn.setText("Pause" if playing else "Play")
            self._play_btn.setIcon(make_action_icon("pause" if playing else "play"))

        playback.playback_state_changed.connect(_sync_play)
        self._state.frame_changed.connect(_sync_dur)
        self._state.document_changed.connect(_sync_dur)
        self._state.scene_dirty.connect(_sync_dur)
        _sync_dur()
        self._stage_bar_compact = None
        self._update_stage_bar_layout()

    def open_document_in_tab(self, doc: Document) -> None:
        for i, existing in enumerate(self._open_docs):
            if existing is doc or existing.id == doc.id:
                self.tab_bar.setCurrentIndex(i)
                return
        self._open_docs.append(doc)
        self._switching_tab = True
        self.tab_bar.addTab(doc.name)
        self.tab_bar.setCurrentIndex(len(self._open_docs) - 1)
        self._switching_tab = False
        self._state.set_document(doc)

    def open_new_blank_tab(self, project_name: str | None = None) -> None:
        from src.core.serialization.project_io import sanitize_project_folder_name

        raw_title = (project_name or "").strip() or self._state.suggest_new_project_name(len(self._open_docs) + 1)
        title = sanitize_project_folder_name(raw_title)
        doc = Document(name=title, layers=[VectorLayer(name="Vector Layer")])
        self.open_document_in_tab(doc)

    def set_tab_export_progress(self, doc_id: str, pct: int | None) -> None:
        if pct is None:
            self._tab_export_pct.pop(doc_id, None)
        else:
            self._tab_export_pct[doc_id] = max(0, min(100, int(pct)))
        for i, d in enumerate(self._open_docs):
            if d.id == doc_id:
                p = self._tab_export_pct.get(doc_id)
                self.tab_bar.setTabText(i, f"⏳ {p}% {d.name}" if p is not None else d.name)
                break

    def _sync_active_tab(self) -> None:
        idx = self.tab_bar.currentIndex()
        if 0 <= idx < len(self._open_docs):
            self._open_docs[idx] = self._state.doc
            p = self._tab_export_pct.get(self._state.doc.id)
            self.tab_bar.setTabText(idx, f"⏳ {p}% {self._state.doc.name}" if p is not None else self._state.doc.name)

    def _on_tab_changed(self, idx: int) -> None:
        if self._switching_tab or not (0 <= idx < len(self._open_docs)):
            return
        self._state.set_document(self._open_docs[idx])

    def _on_tab_closed(self, idx: int) -> None:
        if not (0 <= idx < len(self._open_docs)):
            return
        closed_doc = self._open_docs.pop(idx)
        vp = getattr(self, "viewport", None)
        if vp is not None and hasattr(vp, "evict_doc_view_memory"):
            vp.evict_doc_view_memory(id(closed_doc))
        self._switching_tab = True
        self.tab_bar.removeTab(idx)
        self._switching_tab = False
        if not self._open_docs:
            self.open_new_blank_tab()
        else:
            new_idx = min(idx, len(self._open_docs) - 1)
            self.tab_bar.setCurrentIndex(new_idx)
            self._state.set_document(self._open_docs[new_idx])
        if hasattr(self._state, "free_memory"):
            self._state.free_memory()

    def _on_tab_moved(self, from_idx: int, to_idx: int) -> None:
        if 0 <= from_idx < len(self._open_docs) and 0 <= to_idx < len(self._open_docs):
            doc = self._open_docs.pop(from_idx)
            self._open_docs.insert(to_idx, doc)

    def _on_cam_preset_selected(self, idx: int) -> None:
        cb = getattr(self, "cam_view_combo", None)
        if cb is None:
            return
        data = cb.itemData(idx)
        if data is not None:
            yaw, pitch = data
            own_tx = self._state.begin_undo_transaction("Camera Preset")
            self._state.set_camera_property_keyframe("yaw_y", yaw)
            self._state.set_camera_property_keyframe("pitch_x", pitch)
            if own_tx:
                self._state.commit_undo_transaction()

    def _on_char_view_selected(self, idx: int) -> None:
        cb = getattr(self, "char_view_combo", None)
        if cb is None:
            return
        view_id = cb.itemData(idx)
        if not view_id:
            return
        layer = self._state.get_selected_layer()
        if not isinstance(layer, BoneLayer):
            layer = self._state._find_enclosing_bone_layer(layer.id) if layer is not None else None
        if not isinstance(layer, BoneLayer):
            layer = next((l for l in self._state.doc.layers if isinstance(l, BoneLayer)), None)
        if isinstance(layer, BoneLayer):
            from src.core.rigging.turnaround import apply_turnaround_view

            own_tx = self._state.begin_undo_transaction("Switch Character View")
            changed = apply_turnaround_view(layer, view_id, self._state.current_frame)
            if own_tx:
                self._state.commit_undo_transaction()
            if changed:
                self._state.select_layer(layer.id)
                self._state.document_changed.emit()
                self._state.scene_dirty.emit()

    def _on_toggle_transparent_bg(self, checked: bool) -> None:
        if checked:
            self._prev_bg = self._state.doc.background_color if self._state.doc.background_color != "transparent" else "#FFFFFF"
            target_bg = "transparent"
        else:
            target_bg = getattr(self, "_prev_bg", "#FFFFFF")
        self._state.set_background_color(target_bg, label="Toggle Transparent Background")
        self.viewport.update()

    def _on_pick_stage_bg(self) -> None:
        from PySide6.QtGui import QColor
        from PySide6.QtWidgets import QColorDialog
        cur = self._state.doc.background_color
        col = QColorDialog.getColor(QColor("#FFFFFF" if cur == "transparent" else cur), self, "Stage Background Color")
        if col.isValid():
            self._state.set_background_color(col.name(), label="Stage Background Color")
            self.viewport.update()

    def _on_toggle_view_3d(self, enabled: bool) -> None:
        from PySide6.QtCore import QEasingCurve, QVariantAnimation

        self._state.view_3d_enabled = bool(enabled)
        if enabled:
            self._state.view_3d_pitch = 35.0
            self._state.view_3d_yaw = -25.0
        if self._view_3d_anim is not None:
            self._view_3d_anim.stop()
        anim = QVariantAnimation(self)
        anim.setDuration(320)
        anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        anim.setStartValue(float(self._state.view_3d_progress))
        anim.setEndValue(1.0 if enabled else 0.0)

        def _on_val(val) -> None:
            self._state.view_3d_progress = float(val)
            self.viewport.update()

        anim.valueChanged.connect(_on_val)
        anim.start()
        self._view_3d_anim = anim
        self._sync_stage_3d_buttons()
        self._state.selection_changed.emit()

    def _on_view_preset_changed(self, idx: int) -> None:
        if idx < 0 or idx >= len(getattr(self, "_view_presets", [])):
            return
        _lbl, angles = self._view_presets[idx]
        if angles is None:
            self._on_reset_front_2d()
            return
        from PySide6.QtCore import QEasingCurve, QVariantAnimation

        yaw, pitch = angles
        self._state.view_3d_enabled = True
        self._state.view_3d_yaw = float(yaw)
        self._state.view_3d_pitch = float(pitch)
        if self._view_3d_anim is not None:
            self._view_3d_anim.stop()
        if float(self._state.view_3d_progress) < 0.99:
            anim = QVariantAnimation(self)
            anim.setDuration(260)
            anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
            anim.setStartValue(float(self._state.view_3d_progress))
            anim.setEndValue(1.0)
            anim.valueChanged.connect(lambda val: (setattr(self._state, "view_3d_progress", float(val)), self.viewport.update()))
            anim.start()
            self._view_3d_anim = anim
        else:
            self.viewport.update()
        self._sync_stage_3d_buttons()
        self._state.selection_changed.emit()

    def _on_reset_front_2d(self) -> None:
        if self._view_3d_anim is not None:
            self._view_3d_anim.stop()
        self._state.reset_view_3d()
        self._sync_stage_3d_buttons()
        self.viewport.update()

    def _sync_stage_3d_buttons(self) -> None:
        en = bool(getattr(self._state, "view_3d_enabled", False))
        if hasattr(self, "_view_3d_btn"):
            self._view_3d_btn.blockSignals(True)
            self._view_3d_btn.setChecked(en)
            self._view_3d_btn.blockSignals(False)
        if hasattr(self, "_front_2d_btn"):
            self._front_2d_btn.setVisible(en)
        if hasattr(self, "_view_preset_combo"):
            target_idx = 0
            if en:
                cur_y = float(getattr(self._state, "view_3d_yaw", -25.0))
                cur_p = float(getattr(self._state, "view_3d_pitch", 35.0))
                target_idx = len(self._view_presets) - 1
                for i, (_lbl, ang) in enumerate(self._view_presets):
                    if ang is not None and abs(ang[0] - cur_y) < 1.0 and abs(ang[1] - cur_p) < 1.0:
                        target_idx = i
                        break
            self._view_preset_combo.blockSignals(True)
            self._view_preset_combo.setCurrentIndex(target_idx)
            self._view_preset_combo.blockSignals(False)

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        nav_bg = "#F1F5F9" if light else "#14171D"
        ft_bg = "#E8ECF1" if light else "#191D26"
        bdr = "#CBD5E1" if light else "#282E3A"
        in_bg = "#FFFFFF" if light else "#11141A"
        in_bdr = "#CBD5E1" if light else "#2A313F"
        fg = "#0F172A" if light else "#E2E8F0"
        self.top_nav_widget.setStyleSheet(
            f"QWidget#ModernTopNav {{ background-color: {nav_bg}; border-bottom: 1px solid {bdr}; }}"
        )
        tab_sel_bg = "#FFFFFF" if light else "#1C2029"
        tab_idle_bg = "#E2E8F0" if light else "#14171D"
        self.tab_bar.setStyleSheet(
            f"QTabBar::tab {{ background: {tab_idle_bg}; color: {fg}; border: 1px solid {bdr}; padding: 3px 10px; }}"
            f"QTabBar::tab:selected {{ background: {tab_sel_bg}; border-bottom: 2px solid #2563EB; font-weight: 600; }}"
        )
        self._stage_footer.setStyleSheet(
            f"QWidget#ModernStageFooter {{ background-color: {ft_bg}; border-top: 1px solid {bdr}; color: {fg}; }}"
            f"QWidget#ModernStageFooter QLabel {{ color: {fg}; background: transparent; }}"
        )
        ctl_css = (
            f"QPushButton {{ padding: 0px 8px; font-size: 11px; color: {fg}; background: {in_bg}; border: 1px solid {in_bdr}; border-radius: 0px; }}"
            "QPushButton:hover { border-color: #2563EB; }"
            "QPushButton:checked { background: #0C4A6E; border-color: #38BDF8; color: #FFFFFF; font-weight: bold; }"
        )
        self._canvas_ratio_btn.setStyleSheet(ctl_css)
        self._view_3d_btn.setStyleSheet(ctl_css)
        self._front_2d_btn.setStyleSheet(ctl_css)
        self._view_preset_combo.setStyleSheet(
            f"QComboBox {{ padding: 0px 6px; font-size: 11px; color: {fg}; background: {in_bg}; border: 1px solid {in_bdr}; border-radius: 0px; }}"
            "QComboBox:hover { border-color: #38BDF8; }"
        )
        if hasattr(self, "_duration_lbl"):
            d_fg = "#0369A1" if light else "#38BDF8"
            self._duration_lbl.setStyleSheet(
                f"color: {d_fg}; font-weight: 700; font-size: 11px; padding: 0 6px; background: {in_bg}; border: 1px solid {in_bdr};"
            )

    def refresh_icons(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        self.home_btn.setIcon(make_studio_icon("home", size=14))
        self.new_tab_btn.setIcon(make_studio_icon("plus", size=14))
        if hasattr(self, "_quick_search_btn"):
            self._quick_search_btn.setIcon(make_studio_icon("search", size=14))
        if hasattr(self, "_quick_theme_btn"):
            self._quick_theme_btn.setIcon(make_studio_icon("theme_moon" if light else "theme_sun", size=14))
        self._canvas_ratio_btn.setIcon(make_studio_icon("ratio", size=14))
        self._view_3d_btn.setIcon(make_studio_icon("orbit_3d", size=14))
        self._front_2d_btn.setIcon(make_studio_icon("front_2d", size=14))
        for attr, nm in (("_start_btn", "skip_start"), ("_back_btn", "step_back"), ("_fwd_btn", "step_fwd"), ("_end_btn", "skip_end"), ("_loop_btn", "loop")):
            w = getattr(self, attr, None)
            if w is not None:
                w.setIcon(make_studio_icon(nm, size=14))
        if getattr(self, "_play_btn", None) is not None:
            is_pl = bool(self._playback is not None and getattr(self._playback, "is_playing", False))
            self._play_btn.setIcon(make_studio_icon("pause" if is_pl else "play", color="#FFFFFF", size=14))

    def _toggle_app_theme(self) -> None:
        from PySide6.QtWidgets import QApplication
        from src.ui.theme import apply_theme, get_saved_theme

        app = QApplication.instance()
        if isinstance(app, QApplication):
            next_mode = "light" if get_saved_theme() == "dark" else "dark"
            apply_theme(app, next_mode)
            win = self.window()
            act = getattr(win, "_theme_act", None)
            if act is not None:
                act.blockSignals(True)
                act.setChecked(next_mode == "light")
                act.blockSignals(False)

    def _sync_stage_size_combo(self) -> None:
        wh = f"{int(self._state.doc.width)}x{int(self._state.doc.height)}"
        self.stage_size_combo.blockSignals(True)
        idx = self.stage_size_combo.findData(wh)
        if idx >= 0:
            self.stage_size_combo.setCurrentIndex(idx)
        self.stage_size_combo.blockSignals(False)

    def _on_stage_size_selected(self, idx: int) -> None:
        data = self.stage_size_combo.itemData(idx)
        if isinstance(data, str) and "x" in data:
            w, h = (int(x) for x in data.split("x", 1))
            self._state.set_stage_size(w, h)
            self.viewport.fit_to_view()
