"""Layer transform, motion path, special FX, camera, and workspace option builders."""
from __future__ import annotations

import math
import random

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QLabel,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from src.core.interpolation.evaluator import evaluate_camera, evaluate_layer_transform, evaluate_track
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import AudioVisualizerLayer, ImageLayer, ParticleLayer, VectorLayer
from src.core.model.types import InterpolationType, ToolType
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox, MathSpinBox as QSpinBox
from src.ui.icons import make_tool_icon


class LayerCameraToolOptionsMixin:
    """Option builders for Layer, Special, Motion Path, 3D Scene, Camera & Workspace tools."""

    def _build_layer_camera_tool_options(self, tool: ToolType) -> bool:
        if tool == ToolType.TRANSFORM:
            sel_lyr = self._state.get_selected_layer()
            self._add_layer_transform_controls(sel_lyr)
            if isinstance(sel_lyr, ImageLayer):
                self._layout.addWidget(self._btn("✨ Image → Vector", lambda l=sel_lyr: self._open_unlimited_svg_for_layer(l)))
                sp_btn = self._btn("✂ Split Parts", lambda l=sel_lyr: self._state.split_image_layer_connected_components(l.id))
                sp_btn.setToolTip("បំបែកដុំរូបភាពដាច់ៗពីគ្នាជា PNG Layer (Connected Components / Sprite Slicing)")
                self._layout.addWidget(sp_btn)
            if sel_lyr is not None:
                from PySide6.QtCore import QSize
                from PySide6.QtWidgets import QToolButton
                from src.ui.modern_icons import make_studio_icon
                align_btn = QToolButton()
                align_btn.setText("Align")
                align_btn.setIcon(make_studio_icon("align_left", size=12))
                align_btn.setIconSize(QSize(12, 12))
                align_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                align_btn.setFixedHeight(22)
                align_btn.setToolTip("Align & Distribute Selected Layer(s) — តម្រឹម និងចែកចន្លោះ")
                align_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
                am = QMenu(align_btn)
                bp = self._viewport._compute_layer_bounds if self._viewport is not None else None
                for albl, amode in [
                    ("⇤ Align Left", "left"),
                    ("⇹ Align Center H", "center_x"),
                    ("⇥ Align Right", "right"),
                    ("⤒ Align Top", "top"),
                    ("⇳ Align Middle V", "center_y"),
                    ("⤓ Align Bottom", "bottom"),
                ]:
                    am.addAction(albl, lambda _=False, m=amode, f=bp: self._state.align_selected_layers(m, f))
                am.addSeparator()
                am.addAction("⫼ Distribute Horizontally (3+ Layers)", lambda _=False, f=bp: self._state.distribute_selected_layers("h", f))
                am.addAction("☰ Distribute Vertically (3+ Layers)", lambda _=False, f=bp: self._state.distribute_selected_layers("v", f))
                align_btn.setMenu(am)
                self._layout.addWidget(align_btn)
            return True

        if tool == ToolType.SET_ORIGIN:
            self._build_set_origin_options()
            return True
        if tool == ToolType.ROTATE_LAYER_XY:
            self._build_rotate_xy_options()
            return True
        if tool == ToolType.SHEAR_LAYER:
            self._build_shear_layer_options()
            return True
        if tool == ToolType.FOLLOW_PATH:
            self._build_follow_path_options()
            return True
        if tool == ToolType.MOTION_SPACING:
            self._build_motion_spacing_options()
            return True
        if tool in (ToolType.MOTION_PATH, ToolType.MOTION_ADD_POINT):
            from PySide6.QtCore import QSize
            from src.ui.modern_icons import make_studio_icon
            b_pk = self._btn("Peak", lambda: self._apply_curvature(0.0))
            b_pk.setIcon(make_studio_icon("peak", size=12))
            b_pk.setIconSize(QSize(12, 12))
            self._layout.addWidget(b_pk)
            b_sm = self._btn("Smooth", lambda: self._apply_curvature(0.55))
            b_sm.setIcon(make_studio_icon("smooth_curve", size=12))
            b_sm.setIconSize(QSize(12, 12))
            self._layout.addWidget(b_sm)
            if tool == ToolType.MOTION_PATH and self._viewport is not None:
                b_addf = self._btn("Add Frame", lambda: self._viewport.add_motion_frames(1))
                b_addf.setIcon(make_studio_icon("plus", size=12))
                b_addf.setIconSize(QSize(12, 12))
                self._layout.addWidget(b_addf)
                b_delf = self._btn("Delete Selected", self._viewport.delete_selected_motion_frames)
                b_delf.setIcon(make_studio_icon("trash", size=12))
                b_delf.setIconSize(QSize(12, 12))
                self._layout.addWidget(b_delf)
            show_chk = QCheckBox("Show Path")
            show_chk.setChecked(bool(getattr(self._state, "show_motion_path", True)))
            show_chk.toggled.connect(
                lambda c: (setattr(self._state, "show_motion_path", c), self._viewport.update() if self._viewport else None)
            )
            self._layout.addWidget(show_chk)

            sel_lyr = self._state.get_selected_layer()
            orient_chk = QCheckBox("Auto-Orient (បង្វិលក្បាលតាមខ្សែ)")
            orient_chk.setToolTip("បង្វិលក្បាល Object ឱ្យរត់តាមទិសដៅខ្សែ Motion Path ដោយស្វ័យប្រវត្តិ (ឧ. កាំជ្រួច, យន្តហោះ, ព្រួញ)")
            orient_chk.setEnabled(sel_lyr is not None)
            orient_chk.setChecked(bool(getattr(sel_lyr, "orient_to_motion_path", False)) if sel_lyr is not None else False)

            dir_cb = QComboBox()
            dir_cb.setFixedHeight(22)
            dir_cb.setToolTip("ទិសក្បាលរូបដើម (Original Nose Direction)")
            dir_presets = [
                ("→ Right (0°)", 0.0),
                ("↑ Up (+90°)", 90.0),
                ("← Left (180°)", 180.0),
                ("↓ Down (-90°)", -90.0),
                ("Custom", None),
            ]
            for d_lbl, d_ang in dir_presets:
                dir_cb.addItem(d_lbl, d_ang)
            def _get_orient_offset(lyr: Layer | None, frame: float) -> float:
                if lyr is None:
                    return 0.0
                tr_o = lyr.tracks.get("orient_angle_offset")
                if tr_o is not None and tr_o.keyframes:
                    return float(evaluate_track(tr_o, frame))
                return float(getattr(lyr, "orient_angle_offset", 0.0))

            cur_off = _get_orient_offset(sel_lyr, float(self._state.current_frame))

            def _sync_dir_combo(val: float) -> None:
                m_idx = next(
                    (i for i, (_, a) in enumerate(dir_presets) if a is not None and abs(a - val) < 0.5),
                    len(dir_presets) - 1,
                )
                dir_cb.blockSignals(True)
                dir_cb.setCurrentIndex(m_idx)
                dir_cb.blockSignals(False)

            _sync_dir_combo(cur_off)

            def _set_orient_offset(val: float) -> None:
                l = self._state.get_selected_layer()
                if l is None:
                    return
                own_tx = self._state.begin_undo_transaction("Set Auto-Orient Offset")
                fr = int(self._state.current_frame)
                tr_o = l.tracks.get("orient_angle_offset")
                if tr_o is None:
                    tr_o = KeyframeTrack("orient_angle_offset", float(getattr(l, "orient_angle_offset", 0.0)))
                    l.tracks["orient_angle_offset"] = tr_o
                if fr == 0:
                    l.orient_angle_offset = float(val)
                    tr_o.default_value = float(val)
                    if tr_o.keyframes:
                        tr_o.set_keyframe(0, float(val), InterpolationType.SMOOTH)
                else:
                    if all(kf.frame != 0 for kf in tr_o.keyframes):
                        tr_o.set_keyframe(0, float(tr_o.default_value), InterpolationType.SMOOTH)
                    tr_o.set_keyframe(fr, float(val), InterpolationType.SMOOTH)
                if own_tx:
                    self._state.commit_undo_transaction()
                _sync_dir_combo(float(val))
                self._state.scene_dirty.emit()
                if self._viewport is not None:
                    self._viewport.update()

            off_sp = self._num_spin(cur_off, -360.0, 360.0, 15.0, _set_orient_offset)
            off_sp.setFixedWidth(68)
            off_sp.setDecimals(1)
            off_sp.setSuffix("°")
            off_sp.setToolTip("កែមុំក្បាល Object តាម Frame នីមួយៗ (Keyframeable Heading Angle Offset)")
            self._orient_offset_spin = off_sp
            self._orient_dir_combo = dir_cb
            self._orient_dir_presets = dir_presets
            self._orient_layer_id = sel_lyr.id if sel_lyr is not None else None

            def _on_dir_preset(_i: int) -> None:
                ang = dir_cb.currentData()
                if ang is not None:
                    off_sp.setValue(float(ang))

            dir_cb.currentIndexChanged.connect(_on_dir_preset)

            def _on_orient_toggled(checked: bool) -> None:
                l = self._state.get_selected_layer()
                if l is None:
                    return
                own_tx = self._state.begin_undo_transaction("Toggle Auto-Orient")
                if checked and abs(float(getattr(l, "origin_x", 0.0))) < 1e-4 and abs(float(getattr(l, "origin_y", 0.0))) < 1e-4:
                    tf_cur = evaluate_layer_transform(l, float(self._state.current_frame))
                    if abs(tf_cur.rotation) < 1e-3 and abs(tf_cur.scale_x - 1.0) < 1e-3 and abs(tf_cur.scale_y - 1.0) < 1e-3 and self._viewport is not None:
                        lc = self._viewport._layer_local_center_offset(l, float(self._state.current_frame))
                        if abs(lc.x()) > 1e-3 or abs(lc.y()) > 1e-3:
                            l.origin_x = float(lc.x())
                            l.origin_y = float(lc.y())
                l.orient_to_motion_path = bool(checked)
                if own_tx:
                    self._state.commit_undo_transaction()
                dir_cb.setEnabled(bool(checked))
                off_sp.setEnabled(bool(checked))
                self._state.scene_dirty.emit()
                if self._viewport is not None:
                    self._viewport.update()

            is_on = orient_chk.isChecked() and (sel_lyr is not None)
            dir_cb.setEnabled(is_on)
            off_sp.setEnabled(is_on)
            orient_chk.toggled.connect(_on_orient_toggled)

            self._layout.addWidget(orient_chk)
            self._layout.addWidget(self._lbl("Head:"))
            self._layout.addWidget(dir_cb)
            self._layout.addWidget(off_sp)
            return True

        if tool == ToolType.CROP_IMAGE:
            self._build_crop_image_options()
            self._layout.addWidget(self._btn("✨ Auto Remove BG (1-Click)", lambda: self._state.remove_image_background()))
            self._layout.addWidget(self._btn("✨ Image → Vector", lambda: self._open_unlimited_svg_for_layer(self._state.get_selected_layer())))
            return True
        if tool == ToolType.MAGIC_WAND:
            from PySide6.QtGui import QColor
            from PySide6.QtWidgets import QColorDialog

            self._layout.addWidget(self._lbl("🪄 Click BG color on Image to remove:"))
            self._layout.addWidget(self._lbl("Tol %:"))
            tol_sp = self._num_spin(round(float(getattr(self._state, "wand_tolerance", 0.18)) * 100.0), 2.0, 75.0, 2.0, lambda v: setattr(self._state, "wand_tolerance", float(v) / 100.0))
            tol_sp.setSuffix("%")
            self._layout.addWidget(tol_sp)
            self._layout.addWidget(self._lbl("Feather:"))
            f_sp = self._num_spin(float(getattr(self._state, "wand_feather", 1.5)), 0.0, 12.0, 0.5, lambda v: setattr(self._state, "wand_feather", float(v)))
            f_sp.setSuffix(" px")
            self._layout.addWidget(f_sp)

            contig_chk = QCheckBox("Contiguous")
            contig_chk.setToolTip("OFF = remove all matching BG color everywhere (great for fences/trees) | ON = flood-fill only connected region")
            contig_chk.setChecked(bool(getattr(self._state, "wand_contiguous", False)))
            contig_chk.toggled.connect(lambda c: setattr(self._state, "wand_contiguous", c))
            self._layout.addWidget(contig_chk)

            bg_hex = str(getattr(self._state, "wand_target_hex", "#FFFFFF") or "#FFFFFF")
            col_btn = QPushButton("  ")
            col_btn.setFixedWidth(28)
            col_btn.setToolTip("Pick exact background color to remove (Photoshop Color Range)")
            col_btn.setStyleSheet(f"QPushButton {{ background: {bg_hex}; border: 1px solid #64748B; border-radius: 0px; }}")

            def _pick_bg_col() -> None:
                cur_hex = str(getattr(self._state, "wand_target_hex", "#FFFFFF") or "#FFFFFF")
                picked = QColorDialog.getColor(QColor(cur_hex), self, "Select Background Color to Remove")
                if picked.isValid():
                    hx = picked.name()
                    setattr(self._state, "wand_target_hex", hx)
                    col_btn.setStyleSheet(f"QPushButton {{ background: {hx}; border: 1px solid #64748B; border-radius: 0px; }}")

            col_btn.clicked.connect(_pick_bg_col)
            self._layout.addWidget(col_btn)

            def _remove_picked_color() -> None:
                qc = QColor(str(getattr(self._state, "wand_target_hex", "#FFFFFF") or "#FFFFFF"))
                self._state.remove_image_background(
                    contiguous=False,
                    target_color=(qc.red(), qc.green(), qc.blue()),
                )

            self._layout.addWidget(self._btn("Remove Color", _remove_picked_color))
            self._layout.addWidget(self._btn("✨ Auto Remove BG", lambda: self._state.remove_image_background()))
            self._layout.addWidget(self._btn("✨ Image → Vector", lambda: self._open_unlimited_svg_for_layer(self._state.get_selected_layer())))
            return True
        if tool == ToolType.PUPPET_WARP:
            self._build_puppet_warp_options()
            return True
        if tool == ToolType.IMAGE_MASK:
            self._build_image_mask_options()
            return True
        if tool == ToolType.PARTICLE_TOOL:
            self._build_particle_tool_options()
            return True
        if tool == ToolType.AUDIO_VISUALIZER:
            from src.ui.dialogs.audio_visualizer_dialog import AudioVisualizerDialog
            lyr = self._state.get_selected_layer()
            if isinstance(lyr, AudioVisualizerLayer):
                self._layout.addWidget(self._btn("Song & Settings...", lambda l=lyr: AudioVisualizerDialog(self._state, l, self).exec()))
                scb = QComboBox()
                scb.setFixedHeight(22)
                for lbl, key in [("Circle", "circle"), ("Bars", "bars"), ("Mirror", "mirror"), ("Wave", "wave")]:
                    scb.addItem(lbl, key)
                idx = scb.findData(lyr.vis_style)
                if idx >= 0:
                    scb.setCurrentIndex(idx)
                scb.currentIndexChanged.connect(lambda _i, l=lyr, c=scb: (setattr(l, "vis_style", str(c.currentData() or "circle")), self._state.scene_dirty.emit()))
                self._layout.addWidget(scb)
            return True

        if tool in (
            ToolType.CAMERA, ToolType.ZOOM_CAMERA, ToolType.ROLL_CAMERA, ToolType.PANTILT_CAMERA,
            ToolType.ORBIT_CAMERA, ToolType.DOLLY_CAMERA, ToolType.FOCUS_CAMERA, ToolType.FLY_CAMERA,
        ):
            self._build_camera_options(tool)
            return True
        if tool == ToolType.ORBIT_WORKSPACE:
            self._add_3d_orbit_controls(include_camera_reset=False)
            return True
        if tool == ToolType.PANTILT_WORKSPACE:
            self._build_pantilt_workspace_options(tool)
            return True
        if tool in self._state.SCENE3D_TOOLS:
            self._add_scene3d_stage_controls()
            return True
        if tool in (ToolType.HAND, ToolType.ZOOM_WORKSPACE, ToolType.ROTATE_WORKSPACE):
            icon_lbl = QLabel()
            icon_lbl.setPixmap(make_tool_icon(tool).pixmap(18, 18))
            self._layout.addWidget(icon_lbl)
            self._layout.addWidget(self._btn("Reset View", self._viewport.reset_view))
            return True

        return False

    def _build_motion_spacing_options(self) -> None:
        def _set_spacing(gamma: float | None) -> None:
            lyr = self._state.get_selected_layer()
            if lyr is None:
                return
            from src.core.interpolation.evaluator import get_motion_key_frames
            kfs = get_motion_key_frames(lyr)
            if len(kfs) < 2:
                return
            cur_f = float(self._state.current_frame)
            seg_f0 = kfs[0]
            for i in range(len(kfs) - 1):
                if kfs[i] <= cur_f <= kfs[i + 1]:
                    seg_f0 = kfs[i]
                    break
            if gamma is None:
                if seg_f0 not in lyr.motion_timing:
                    return
                own_tx = self._state.begin_undo_transaction("Motion Path Spacing")
                lyr.motion_timing.pop(seg_f0, None)
            else:
                own_tx = self._state.begin_undo_transaction("Motion Path Spacing")
                lyr.motion_timing[seg_f0] = float(gamma)
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()
            if self._viewport is not None:
                self._viewport.update()

        self._layout.addWidget(self._btn("Dense Start (ញឹកដើម)", lambda: _set_spacing(2.4)))
        self._layout.addWidget(self._btn("Even (ស្មើ)", lambda: _set_spacing(None)))
        self._layout.addWidget(self._btn("Dense End (ញឹកចុង)", lambda: _set_spacing(0.42)))
        show_chk = QCheckBox("Show Path")
        show_chk.setChecked(bool(getattr(self._state, "show_motion_path", True)))
        show_chk.toggled.connect(
            lambda c: (setattr(self._state, "show_motion_path", c), self._viewport.update() if self._viewport else None)
        )
        self._layout.addWidget(show_chk)

    def _build_pantilt_workspace_options(self, tool: ToolType) -> None:
        icon_lbl = QLabel()
        icon_lbl.setPixmap(make_tool_icon(tool).pixmap(18, 18))
        self._layout.addWidget(icon_lbl)
        self._layout.addWidget(self._lbl("3D Pan:"))

        def _set_ws_yaw(v: float) -> None:
            self._state.view_3d_enabled = True
            self._state.view_3d_progress = 1.0
            self._state.view_3d_yaw = float(v)
            self._state.scene_dirty.emit()

        def _set_ws_pitch(v: float) -> None:
            self._state.view_3d_enabled = True
            self._state.view_3d_progress = 1.0
            self._state.view_3d_pitch = float(v)
            self._state.scene_dirty.emit()

        sp_yaw = self._num_spin(float(self._state.view_3d_yaw), -180.0, 180.0, 1.0, _set_ws_yaw)
        sp_yaw.setFixedWidth(66)
        sp_yaw.setDecimals(1)
        sp_yaw.setSuffix("°")
        self._ws_3d_yaw_sp = sp_yaw
        self._layout.addWidget(sp_yaw)
        self._layout.addWidget(self._lbl("3D Tilt:"))
        sp_pitch = self._num_spin(float(self._state.view_3d_pitch), -180.0, 180.0, 1.0, _set_ws_pitch)
        sp_pitch.setFixedWidth(66)
        sp_pitch.setDecimals(1)
        sp_pitch.setSuffix("°")
        self._ws_3d_pitch_sp = sp_pitch
        self._layout.addWidget(sp_pitch)
        grid_chk = QCheckBox("3D Grid")
        grid_chk.setChecked(bool(getattr(self._state, "view_3d_show_grid", True)))
        grid_chk.toggled.connect(lambda c: (setattr(self._state, "view_3d_show_grid", bool(c)), self._state.scene_dirty.emit()))
        self._layout.addWidget(grid_chk)

        def _reset_ws_3d() -> None:
            self._state.view_3d_yaw = 0.0
            self._state.view_3d_pitch = 0.0
            self._state.view_3d_enabled = False
            self._state.view_3d_progress = 0.0
            self._state.scene_dirty.emit()
            self.rebuild()

        self._layout.addWidget(self._btn("Reset 3D View", _reset_ws_3d))

    def _build_particle_tool_options(self) -> None:
        """Moho Particle Layer bar: Particles on, Particle Options ▼ popup, Randomize."""
        lyr = self._state.get_selected_layer()
        if not isinstance(lyr, ParticleLayer):
            self._layout.addWidget(self._lbl("Select a Particle Layer to configure particles"))
            return

        on_chk = QCheckBox("Particles on")
        on_chk.setChecked(bool(getattr(lyr, "particles_on", True)))
        on_chk.toggled.connect(lambda ch, l=lyr: (setattr(l, "particles_on", ch), self._state.scene_dirty.emit()))
        self._layout.addWidget(on_chk)

        opt_btn = QPushButton("Particle Options ▾")
        opt_btn.setFixedHeight(22)
        opt_btn.setStyleSheet("padding: 1px 10px; font-size: 11px;")
        menu = QMenu(opt_btn)
        wa = QWidgetAction(menu)
        panel = QWidget()
        grid = QGridLayout(panel)
        grid.setContentsMargins(10, 8, 10, 8)
        grid.setSpacing(6)

        left_form = QFormLayout()
        left_form.setSpacing(4)
        cnt_sp = QSpinBox()
        cnt_sp.setRange(1, 10000)
        cnt_sp.setValue(int(lyr.particle_count))
        cnt_sp.valueChanged.connect(lambda v, l=lyr: (setattr(l, "particle_count", int(v)), self._state.scene_dirty.emit()))
        life_sp = self._num_spin(float(lyr.lifetime), 0.0, 100000.0, 1.0, lambda v, l=lyr: (setattr(l, "lifetime", float(v)), self._state.scene_dirty.emit()))
        life_sp.setDecimals(0)
        life_sp.setSuffix(" fr")
        ew_sp = self._num_spin(float(lyr.emitter_width), 0.0, 100000.0, 20.0, lambda v, l=lyr: (setattr(l, "emitter_width", float(v)), self._state.scene_dirty.emit()))
        margin_sp = self._num_spin(float(getattr(lyr, "tile_margin", 0.0)), -5000.0, 5000.0, 2.0, lambda v, l=lyr: (setattr(l, "tile_margin", float(v)), self._state.scene_dirty.emit()))
        margin_sp.setSuffix(" px")
        eh_sp = self._num_spin(float(getattr(lyr, "emitter_height", 0.0)), 0.0, 100000.0, 20.0, lambda v, l=lyr: (setattr(l, "emitter_height", float(v)), self._state.scene_dirty.emit()))
        ed_sp = self._num_spin(float(getattr(lyr, "emitter_depth", 0.25)), 0.0, 100.0, 0.05, lambda v, l=lyr: (setattr(l, "emitter_depth", float(v)), self._state.scene_dirty.emit()))
        zs_sp = self._num_spin(float(getattr(lyr, "z_spread", 0.0)), 0.0, 10000.0, 20.0, lambda v, l=lyr: (setattr(l, "z_spread", float(v)), self._state.scene_dirty.emit()))
        zs_sp.setSuffix(" px")
        vel_sp = self._num_spin(float(lyr.velocity), 0.0, 200.0, 0.5, lambda v, l=lyr: (setattr(l, "velocity", float(v)), self._state.scene_dirty.emit()))
        vs_sp = self._num_spin(float(getattr(lyr, "velocity_spread", 0.25)), 0.0, 2.0, 0.05, lambda v, l=lyr: (setattr(l, "velocity_spread", float(v)), self._state.scene_dirty.emit()))
        damp_sp = self._num_spin(float(getattr(lyr, "damping", 0.0)), 0.0, 0.95, 0.05, lambda v, l=lyr: (setattr(l, "damping", float(v)), self._state.scene_dirty.emit()))
        left_form.addRow("Particle count", cnt_sp)
        left_form.addRow("Lifetime", life_sp)
        left_form.addRow("Source width", ew_sp)
        left_form.addRow("Tile margin", margin_sp)
        left_form.addRow("Source height", eh_sp)
        left_form.addRow("Source depth", ed_sp)
        left_form.addRow("2.5D Z-Spacing", zs_sp)
        left_form.addRow("Velocity", vel_sp)
        left_form.addRow("Velocity spread", vs_sp)
        left_form.addRow("Damping", damp_sp)
        grid.addLayout(left_form, 0, 0)

        right_box = QVBoxLayout()
        right_box.setSpacing(4)
        for lbl_txt, attr in [
            ("On at start", "on_at_start"),
            ("Full speed start", "full_speed_start"),
            ("Orient particles", "orient_particles"),
            ("Evenly spaced", "evenly_spaced"),
            ("Modular / Tileable", "tile_mode"),
            ("Static (Freeze F0)", "static_mode"),
            ("Depth sort (Z)", "depth_sort"),
            ("Randomize timing", "randomize_phase"),
        ]:
            chk = QCheckBox(lbl_txt)
            chk.setChecked(bool(getattr(lyr, attr, False)))
            chk.toggled.connect(lambda ch, a=attr, l=lyr: (setattr(l, a, ch), self._state.scene_dirty.emit()))
            right_box.addWidget(chk)
        right_box.addStretch(1)
        grid.addLayout(right_box, 0, 1)

        bot_form = QFormLayout()
        bot_form.setSpacing(4)
        from PySide6.QtWidgets import QHBoxLayout as _QHBoxLayout
        dir_row = _QHBoxLayout()
        dir_sp = self._num_spin(float(lyr.direction), -360.0, 360.0, 5.0, lambda v, l=lyr: (setattr(l, "direction", float(v)), self._state.scene_dirty.emit()))
        dir_sp.setSuffix("°")
        spr_sp = self._num_spin(float(lyr.spread), 0.0, 360.0, 5.0, lambda v, l=lyr: (setattr(l, "spread", float(v)), self._state.scene_dirty.emit()))
        spr_sp.setSuffix("°")
        dir_row.addWidget(dir_sp)
        dir_row.addWidget(self._lbl("Spread"))
        dir_row.addWidget(spr_sp)
        bot_form.addRow("Direction", dir_row)

        acc_row = _QHBoxLayout()
        acc_sp = self._num_spin(float(getattr(lyr, "accel_angle", 90.0)), -360.0, 360.0, 5.0, lambda v, l=lyr: (setattr(l, "accel_angle", float(v)), self._state.scene_dirty.emit()))
        acc_sp.setSuffix("°")
        rate_sp = self._num_spin(float(lyr.gravity), 0.0, 20.0, 0.05, lambda v, l=lyr: (setattr(l, "gravity", float(v)), self._state.scene_dirty.emit()))
        acc_row.addWidget(acc_sp)
        acc_row.addWidget(self._lbl("Rate"))
        acc_row.addWidget(rate_sp)
        bot_form.addRow("Acceleration", acc_row)
        grid.addLayout(bot_form, 1, 0, 1, 2)

        def _reset_opts() -> None:
            lyr.particle_count = 48
            lyr.lifetime = 0.0
            lyr.velocity = 8.0
            lyr.velocity_spread = 0.25
            lyr.damping = 0.0
            lyr.direction = 90.0
            lyr.spread = 35.0
            lyr.accel_angle = 90.0
            lyr.gravity = 0.25
            self._state.scene_dirty.emit()
            menu.close()

        rst_btn = QPushButton("Reset")
        rst_btn.clicked.connect(_reset_opts)
        grid.addWidget(rst_btn, 2, 0, 1, 2)

        wa.setDefaultWidget(panel)
        menu.addAction(wa)
        opt_btn.setMenu(menu)
        self._layout.addWidget(opt_btn)
        self._layout.addWidget(self._btn("Randomize", lambda: (setattr(lyr, "seed", random.randint(1, 999999)), self._state.scene_dirty.emit())))

    def _open_unlimited_svg_for_layer(self, layer) -> None:
        from src.ui.dialogs.unlimited_svg_dialog import UnlimitedSvgDialog

        UnlimitedSvgDialog(self._state, self.window() or self, image_layer=layer if isinstance(layer, ImageLayer) else None).exec()

    def _build_crop_image_options(self) -> None:
        """Moho Crop (C) bar: Reset Crop, Center Image, and instructions."""
        lyr = self._state.get_selected_layer()
        if not isinstance(lyr, ImageLayer):
            self._layout.addWidget(self._lbl("Select an Image Layer to crop"))
            return

        def _reset_crop() -> None:
            if lyr.crop_rect is None:
                return
            own_tx = self._state.begin_undo_transaction("Reset Image Crop")
            lyr.crop_rect = None
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()

        def _center_img() -> None:
            w = lyr.width if lyr.width > 0 else 400.0
            h = lyr.height if lyr.height > 0 else 400.0
            if lyr.crop_rect is not None:
                u0, v0, u1, v1 = lyr.crop_rect
                cx = (u0 + u1) * 0.5 * w
                cy = (v0 + v1) * 0.5 * h
            else:
                cx, cy = w * 0.5, h * 0.5
            own_tx = self._state.begin_undo_transaction("Center Image")
            self._state.set_layer_property_keyframe(lyr, "x", self._state.doc.width * 0.5 - cx - lyr.origin_x, emit_dirty=False)
            self._state.set_layer_property_keyframe(lyr, "y", self._state.doc.height * 0.5 - cy - lyr.origin_y, emit_dirty=False)
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()

        self._layout.addWidget(self._btn("Reset Crop", _reset_crop))
        self._layout.addWidget(self._btn("Center Image", _center_img))
        self._layout.addWidget(self._lbl("Drag cropping handles to crop the selected image"))

    def _build_image_mask_options(self) -> None:
        """Universal Layer Mask / Soft Eraser Brush bar: Mode, Size, Softness (Blur), Opacity, Clear."""
        lyr = self._state.get_selected_layer()
        if lyr is None:
            self._layout.addWidget(self._lbl("Select any Layer to erase / mask"))
            return

        cur_mode = str(getattr(self._viewport, "_image_mask_mode", "erase"))
        btn_erase = QPushButton("Erase")
        btn_erase.setCheckable(True)
        btn_erase.setFixedHeight(22)
        btn_erase.setChecked(cur_mode == "erase")
        btn_restore = QPushButton("Restore")
        btn_restore.setCheckable(True)
        btn_restore.setFixedHeight(22)
        btn_restore.setChecked(cur_mode == "restore")

        def _set_mode(m: str) -> None:
            setattr(self._viewport, "_image_mask_mode", m)
            btn_erase.setChecked(m == "erase")
            btn_restore.setChecked(m == "restore")
            if self._viewport is not None:
                self._viewport.update()

        btn_erase.clicked.connect(lambda: _set_mode("erase"))
        btn_restore.clicked.connect(lambda: _set_mode("restore"))
        self._layout.addWidget(btn_erase)
        self._layout.addWidget(btn_restore)

        self._layout.addWidget(self._lbl("Size:"))
        cur_r = float(getattr(self._viewport, "_image_mask_radius", 28.0))
        sp_r = self._num_spin(cur_r, 4.0, 250.0, 2.0, lambda v: (setattr(self._viewport, "_image_mask_radius", float(v)), self._viewport.update() if self._viewport else None))
        sp_r.setDecimals(0)
        sp_r.setSuffix("px")
        self._layout.addWidget(sp_r)

        self._layout.addWidget(self._lbl("Softness:"))
        cur_s = float(getattr(self._viewport, "_image_mask_softness", 0.55)) * 100.0
        sp_s = self._num_spin(cur_s, 0.0, 100.0, 5.0, lambda v: (setattr(self._viewport, "_image_mask_softness", float(v) / 100.0), self._viewport.update() if self._viewport else None))
        sp_s.setDecimals(0)
        sp_s.setSuffix("%")
        self._layout.addWidget(sp_s)

        self._layout.addWidget(self._lbl("Opacity:"))
        cur_o = float(getattr(self._viewport, "_image_mask_opacity", 1.0)) * 100.0
        sp_o = self._num_spin(cur_o, 5.0, 100.0, 5.0, lambda v: setattr(self._viewport, "_image_mask_opacity", float(v) / 100.0))
        sp_o.setDecimals(0)
        sp_o.setSuffix("%")
        self._layout.addWidget(sp_o)

        def _clear_mask() -> None:
            if not lyr.mask_strokes:
                return
            own_tx = self._state.begin_undo_transaction("Clear Layer Mask")
            lyr.mask_strokes.clear()
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()

        self._layout.addWidget(self._btn("Clear Mask", _clear_mask))

    def _build_follow_path_options(self) -> None:
        """Moho Follow Path bar: target VectorLayer path, Path %, Rotate to Path, Clear."""
        lyr = self._state.get_selected_layer()
        self._layout.addWidget(self._lbl("Follow Path:"))
        if lyr is None:
            self._layout.addWidget(self._lbl("Select a layer first"))
            return
        cb = QComboBox()
        cb.setFixedHeight(22)
        cb.addItem("(Click a Vector Path on Canvas)", None)

        def _walk(items):
            for it in items:
                yield it
                if getattr(it, "children", None):
                    yield from _walk(it.children)

        sel_idx = 0
        for dl in _walk(self._state.doc.layers):
            if dl.id != lyr.id and isinstance(dl, VectorLayer) and dl.paths:
                cb.addItem(dl.name, dl.id)
                if dl.id == lyr.follow_path_layer_id:
                    sel_idx = cb.count() - 1
        cb.setCurrentIndex(sel_idx)
        def _on_follow_target(_i: int, c=cb, l=lyr) -> None:
            own_tx = self._state.begin_undo_transaction("Set Follow Path")
            setattr(l, "follow_path_layer_id", c.currentData())
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()

        cb.currentIndexChanged.connect(_on_follow_target)
        self._layout.addWidget(cb)

        self._layout.addWidget(self._lbl("Position %:"))
        prog_tr = lyr.tracks.get("path_progress")
        cur_pct = (float(evaluate_track(prog_tr, float(self._state.current_frame))) if prog_tr else 0.0) * 100.0

        def _on_pct(val: float) -> None:
            own_tx = self._state.begin_undo_transaction("Set Follow Path Progress")
            if "path_progress" not in lyr.tracks:
                lyr.tracks["path_progress"] = KeyframeTrack("path_progress", 0.0)
            tr = lyr.tracks["path_progress"]
            if self._state.current_frame > 0 and all(kf.frame != 0 for kf in tr.keyframes):
                tr.set_keyframe(0, tr.default_value, InterpolationType.SMOOTH)
            tr.set_keyframe(self._state.current_frame, max(0.0, min(1.0, val / 100.0)), InterpolationType.SMOOTH)
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()

        sp = self._num_spin(cur_pct, 0.0, 100.0, 1.0, _on_pct)
        sp.setSuffix("%")
        self._layout.addWidget(sp)

        def _on_follow_rot(ch: bool, l=lyr) -> None:
            own_tx = self._state.begin_undo_transaction("Toggle Follow Path Rotate")
            setattr(l, "follow_path_rotate", ch)
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()

        rot_chk = QCheckBox("Rotate to Follow Path")
        rot_chk.setChecked(bool(lyr.follow_path_rotate))
        rot_chk.toggled.connect(_on_follow_rot)
        self._layout.addWidget(rot_chk)

        def _clear_follow(_=False, l=lyr) -> None:
            own_tx = self._state.begin_undo_transaction("Clear Follow Path")
            setattr(l, "follow_path_layer_id", None)
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.selection_changed.emit()
            self._state.scene_dirty.emit()

        self._layout.addWidget(self._btn("Clear", _clear_follow))

    def _build_shear_layer_options(self) -> None:
        """Moho Shear Layer bar: Shear X / Y / Z + Reset."""
        lyr = self._state.get_selected_layer()
        self._layout.addWidget(self._lbl("Shear:"))
        if lyr is not None:
            fr = float(self._state.current_frame)
            sx = float(evaluate_track(lyr.tracks["shear_x"], fr)) if "shear_x" in lyr.tracks else 0.0
            sy = float(evaluate_track(lyr.tracks["shear_y"], fr)) if "shear_y" in lyr.tracks else 0.0
            self._layout.addWidget(self._lbl("X:"))
            self._layout.addWidget(self._num_spin(sx, -10.0, 10.0, 0.05, lambda v, l=lyr: self._state.set_layer_property_keyframe(l, "shear_x", v)))
            self._layout.addWidget(self._lbl("Y:"))
            self._layout.addWidget(self._num_spin(sy, -10.0, 10.0, 0.05, lambda v, l=lyr: self._state.set_layer_property_keyframe(l, "shear_y", v)))
            self._layout.addWidget(self._lbl("Z:"))
            sz = self._num_spin(0.0, -10.0, 10.0, 0.05, lambda _v: None)
            sz.setEnabled(False)
            self._layout.addWidget(sz)
            def _reset_shear(_=False, l=lyr) -> None:
                own_tx = self._state.begin_undo_transaction("Reset Shear")
                self._state.set_layer_property_keyframe(l, "shear_x", 0.0)
                self._state.set_layer_property_keyframe(l, "shear_y", 0.0)
                if own_tx:
                    self._state.commit_undo_transaction()

            self._layout.addWidget(self._btn("Reset", _reset_shear))
        else:
            for txt in ("X:", "Y:", "Z:"):
                self._layout.addWidget(self._lbl(txt))
                s = self._num_spin(0.0, -10.0, 10.0, 0.05, lambda _v: None)
                s.setEnabled(False)
                self._layout.addWidget(s)

    def _build_rotate_xy_options(self) -> None:
        """Moho Rotate Layer XY bar: X rotation + Y rotation + Reset."""
        lyr = self._state.get_selected_layer()
        if lyr is not None:
            tf = evaluate_layer_transform(lyr, float(self._state.current_frame))
            self._layout.addWidget(self._lbl("X rotation:"))
            rx = self._num_spin(tf.rotate_x, -3600.0, 3600.0, 1.0, lambda v, l=lyr: self._state.set_layer_property_keyframe(l, "rotate_x", v))
            rx.setSuffix("°")
            self._layout.addWidget(rx)
            self._layout.addWidget(self._lbl("Y rotation:"))
            ry = self._num_spin(tf.rotate_y, -3600.0, 3600.0, 1.0, lambda v, l=lyr: self._state.set_layer_property_keyframe(l, "rotate_y", v))
            ry.setSuffix("°")
            self._layout.addWidget(ry)
            def _reset_rot_xy(_=False, l=lyr) -> None:
                own_tx = self._state.begin_undo_transaction("Reset Layer XY Rotation")
                self._state.set_layer_property_keyframe(l, "rotate_x", 0.0)
                self._state.set_layer_property_keyframe(l, "rotate_y", 0.0)
                if own_tx:
                    self._state.commit_undo_transaction()

            self._layout.addWidget(self._btn("Reset", _reset_rot_xy))
        else:
            for txt in ("X rotation:", "Y rotation:"):
                self._layout.addWidget(self._lbl(txt))
                s = self._num_spin(0.0, -3600.0, 3600.0, 1.0, lambda _v: None)
                s.setSuffix("°")
                s.setEnabled(False)
                self._layout.addWidget(s)

    def _build_set_origin_options(self) -> None:
        """Moho Set Origin (O) bar: Origin X/Y + Reset + Flip H/V."""
        lyr = self._state.get_selected_layer()
        self._layout.addWidget(self._lbl("Origin  X:"))
        if lyr is not None:
            def _set_origin_axis(axis: str, v: float, l=lyr) -> None:
                own_tx = self._state.begin_undo_transaction("Set Layer Origin")
                setattr(l, axis, v)
                if own_tx:
                    self._state.commit_undo_transaction()
                self._state.scene_dirty.emit()

            def _reset_origin(_=False, l=lyr) -> None:
                own_tx = self._state.begin_undo_transaction("Reset Layer Origin")
                setattr(l, "origin_x", 0.0)
                setattr(l, "origin_y", 0.0)
                if own_tx:
                    self._state.commit_undo_transaction()
                self._state.scene_dirty.emit()

            self._layout.addWidget(
                self._num_spin(lyr.origin_x, -9999.0, 9999.0, 1.0, lambda v: _set_origin_axis("origin_x", v))
            )
            self._layout.addWidget(self._lbl("Y:"))
            self._layout.addWidget(
                self._num_spin(lyr.origin_y, -9999.0, 9999.0, 1.0, lambda v: _set_origin_axis("origin_y", v))
            )
            self._layout.addWidget(self._btn("Reset", _reset_origin))
        else:
            for lbl_txt in (None, "Y:"):
                if lbl_txt:
                    self._layout.addWidget(self._lbl(lbl_txt))
                s = self._num_spin(0.0, -9999.0, 9999.0, 1.0, lambda _v: None)
                s.setEnabled(False)
                self._layout.addWidget(s)
        self._layout.addWidget(self._icon_btn("flip_h", "Flip Selection / Layer Horizontally", lambda: self._flip_selection_or_layer(True)))
        self._layout.addWidget(self._icon_btn("flip_v", "Flip Selection / Layer Vertically", lambda: self._flip_selection_or_layer(False)))

    def _build_camera_options(self, tool: ToolType) -> None:
        """Build Moho-style tool options bar for Track, Zoom, Roll, and Pan/Tilt Camera."""
        icon_lbl = QLabel()
        icon_lbl.setPixmap(make_tool_icon(tool).pixmap(18, 18))
        self._layout.addWidget(icon_lbl)

        frame = float(self._state.current_frame)
        cam = evaluate_camera(self._state.doc, frame)

        def _cam_track_val(key: str, default: float) -> float:
            tr = self._state.doc.camera_tracks.get(key)
            return float(evaluate_track(tr, frame)) if tr is not None else default

        def _set_cam(prop: str, val: float) -> None:
            own_tx = self._state.begin_undo_transaction("Edit Camera")
            self._state.set_camera_property_keyframe(prop, val)
            if own_tx:
                self._state.commit_undo_transaction()
            self._viewport.update()

        def _cam_spin(val: float, lo: float, hi: float, step: float, slot, *, decimals: int = 4, suffix: str = "", width: int = 72) -> QDoubleSpinBox:
            s = self._num_spin(val, lo, hi, step, slot)
            s.blockSignals(True)
            s.setDecimals(decimals)
            if suffix:
                s.setSuffix(suffix)
            s.setFixedSize(width, 22)
            s.setValue(val)
            s.blockSignals(False)
            return s

        def _add_axis_mode_buttons() -> None:
            cur_ax = str(getattr(self._state, "camera_orbit_axis", "free"))
            self._layout.addWidget(self._lbl("Axis:"))
            ax_btns: list[tuple[str, QPushButton]] = []
            for key, lbl, tip in (
                ("free", "Free XY", "Rotate freely on both X and Y axes"),
                ("y", "Y Only", "Rotate only Y axis (Left/Right Yaw)"),
                ("x", "X Only", "Rotate only X axis (Up/Down Pitch)"),
                ("pan", "Move", "Move camera X/Y position"),
                ("roll", "Roll Z", "Roll camera around Z axis"),
            ):
                b = QPushButton(lbl)
                b.setCheckable(True)
                b.setChecked(cur_ax == key)
                b.setFixedHeight(22)
                b.setToolTip(tip)
                b.setStyleSheet(
                    "QPushButton { padding: 1px 6px; font-size: 11px; }"
                    "QPushButton:checked { background: #1e6091; color: #ffffff; border: 1px solid #38bdf8; }"
                )
                ax_btns.append((key, b))
                self._layout.addWidget(b)

            def _pick_ax(k: str) -> None:
                self._state.camera_orbit_axis = k
                for bk, bb in ax_btns:
                    bb.blockSignals(True)
                    bb.setChecked(bk == k)
                    bb.blockSignals(False)

            for key, b in ax_btns:
                b.clicked.connect(lambda _c, k=key: _pick_ax(k))

        if tool == ToolType.CAMERA:
            self._layout.addWidget(self._lbl("Position"))
            self._layout.addWidget(self._lbl("X:"))
            self._layout.addWidget(_cam_spin(cam.x, -50000.0, 50000.0, 5.0, lambda v: _set_cam("x", v)))
            self._layout.addWidget(self._lbl("Y:"))
            self._layout.addWidget(_cam_spin(cam.y, -50000.0, 50000.0, 5.0, lambda v: _set_cam("y", v)))
            self._layout.addWidget(self._lbl("Z:"))
            self._layout.addWidget(_cam_spin(_cam_track_val("z", 0.0), -50000.0, 50000.0, 5.0, lambda v: _set_cam("z", v)))
            self._layout.addWidget(self._btn("Reset", lambda: self._reset_camera_props(("x", 0.0), ("y", 0.0), ("z", 0.0))))
            show_path = QCheckBox("Show path")
            show_path.setChecked(bool(getattr(self._viewport, "_show_camera_path", False)))
            show_path.toggled.connect(lambda c: (setattr(self._viewport, "_show_camera_path", c), self._viewport.update()))
            self._layout.addWidget(show_path)

        elif tool == ToolType.ZOOM_CAMERA:
            tan15 = math.tan(math.radians(15.0))
            fov_deg = max(0.01, min(179.9, 2.0 * math.degrees(math.atan(tan15 / max(1e-4, cam.zoom)))))
            focal_mm = 12.0 / max(1e-5, math.tan(math.radians(fov_deg * 0.5)))
            self._layout.addWidget(self._lbl("Vertical field of view (degrees):"))
            self._layout.addWidget(_cam_spin(
                fov_deg, 0.01, 179.9, 1.0,
                lambda f: _set_cam("zoom", max(0.001, min(1000.0, tan15 / max(1e-5, math.tan(math.radians(f * 0.5)))))),
                decimals=2, suffix="°", width=62,
            ))
            self._layout.addWidget(self._lbl("Focal length (35mm equiv):"))
            self._layout.addWidget(_cam_spin(
                focal_mm, 0.1, 100000.0, 1.0,
                lambda fl: _set_cam("zoom", max(0.001, min(1000.0, tan15 / (12.0 / max(0.1, fl))))),
                decimals=4, width=82,
            ))
            self._layout.addWidget(self._btn("Reset", lambda: self._reset_camera_props(("zoom", 1.0))))

        elif tool == ToolType.ROLL_CAMERA:
            self._layout.addWidget(self._lbl("Roll:"))
            self._layout.addWidget(_cam_spin(
                cam.rotation, -3600.0, 3600.0, 1.0,
                lambda v: _set_cam("rotation", v),
                decimals=1, suffix="°", width=66,
            ))
            self._layout.addWidget(self._btn("Reset", lambda: self._reset_camera_props(("rotation", 0.0))))

        elif tool == ToolType.PANTILT_CAMERA:
            _add_axis_mode_buttons()
            self._layout.addWidget(self._lbl("Pan:"))
            self._layout.addWidget(_cam_spin(
                cam.yaw_y, -180.0, 180.0, 1.0,
                lambda v: _set_cam("yaw_y", v),
                decimals=1, suffix="°", width=66,
            ))
            self._layout.addWidget(self._lbl("Tilt:"))
            self._layout.addWidget(_cam_spin(
                cam.pitch_x, -180.0, 180.0, 1.0,
                lambda v: _set_cam("pitch_x", v),
                decimals=1, suffix="°", width=66,
            ))
            self._layout.addWidget(self._btn("Reset", lambda: self._reset_camera_props(("yaw_y", 0.0), ("pitch_x", 0.0))))
            self._layout.addWidget(self._lbl("|"))
            self._layout.addWidget(self._lbl("Orbit radius:"))
            self._layout.addWidget(_cam_spin(
                _cam_track_val("orbit_radius", 0.0010), 0.0, 10000.0, 0.1,
                lambda v: _set_cam("orbit_radius", v),
                decimals=4, width=72,
            ))

        elif tool == ToolType.ORBIT_CAMERA:
            _add_axis_mode_buttons()
            self._layout.addWidget(self._lbl("Yaw:"))
            self._layout.addWidget(_cam_spin(cam.yaw_y, -180.0, 180.0, 1.0, lambda v: _set_cam("yaw_y", v), decimals=1, suffix="°", width=66))
            self._layout.addWidget(self._lbl("Pitch:"))
            self._layout.addWidget(_cam_spin(cam.pitch_x, -89.0, 89.0, 1.0, lambda v: _set_cam("pitch_x", v), decimals=1, suffix="°", width=66))
            self._layout.addWidget(self._lbl("Zoom:"))
            self._layout.addWidget(_cam_spin(cam.zoom, 0.05, 100.0, 0.05, lambda v: _set_cam("zoom", v), decimals=2, suffix="x", width=64))
            for label, yv, pv in (("Front", 0.0, 0.0), ("3/4 L", -32.0, 14.0), ("3/4 R", 32.0, 14.0), ("Top", 0.0, 75.0), ("Side", 90.0, 0.0)):
                self._layout.addWidget(self._btn(label, lambda y=yv, p=pv: self._reset_camera_props(("yaw_y", y), ("pitch_x", p))))
            self._layout.addWidget(self._btn("Reset All", self._reset_camera))

        elif tool == ToolType.DOLLY_CAMERA:
            tan15 = math.tan(math.radians(15.0))
            fov_deg = max(0.01, min(179.9, 2.0 * math.degrees(math.atan(tan15 / max(1e-4, cam.zoom)))))
            focal_mm = 12.0 / max(1e-5, math.tan(math.radians(fov_deg * 0.5)))
            self._layout.addWidget(self._lbl("Dolly Zoom:"))
            self._layout.addWidget(_cam_spin(cam.zoom, 0.05, 100.0, 0.05, lambda v: _set_cam("zoom", v), decimals=2, suffix="x", width=66))
            self._layout.addWidget(self._lbl("Focal (mm):"))
            self._layout.addWidget(_cam_spin(focal_mm, 0.1, 100000.0, 1.0, lambda fl: _set_cam("zoom", max(0.001, min(1000.0, tan15 / (12.0 / max(0.1, fl))))), decimals=2, width=70))
            self._layout.addWidget(self._lbl("Shake:"))
            self._layout.addWidget(_cam_spin(_cam_track_val("noise_amp", 0.0), 0.0, 200.0, 1.0, lambda v: _set_cam("noise_amp", v), decimals=1, width=60))
            self._layout.addWidget(self._btn("Reset", lambda: self._reset_camera_props(("zoom", 1.0), ("noise_amp", 0.0))))

        elif tool == ToolType.FOCUS_CAMERA:
            if self._viewport is not None:
                self._layout.addWidget(self._btn("Focus Selected", lambda: self._viewport.focus_camera_on_layer(None, auto_zoom=True)))
            self._layout.addWidget(self._lbl("X:"))
            self._layout.addWidget(_cam_spin(cam.x, -50000.0, 50000.0, 5.0, lambda v: _set_cam("x", v), decimals=1, width=68))
            self._layout.addWidget(self._lbl("Y:"))
            self._layout.addWidget(_cam_spin(cam.y, -50000.0, 50000.0, 5.0, lambda v: _set_cam("y", v), decimals=1, width=68))
            self._layout.addWidget(self._lbl("Yaw:"))
            self._layout.addWidget(_cam_spin(cam.yaw_y, -180.0, 180.0, 1.0, lambda v: _set_cam("yaw_y", v), decimals=1, suffix="°", width=64))
            self._layout.addWidget(self._lbl("Pitch:"))
            self._layout.addWidget(_cam_spin(cam.pitch_x, -89.0, 89.0, 1.0, lambda v: _set_cam("pitch_x", v), decimals=1, suffix="°", width=64))
            self._layout.addWidget(self._btn("Reset All", self._reset_camera))

        elif tool == ToolType.FLY_CAMERA:
            self._layout.addWidget(self._lbl("X:"))
            self._layout.addWidget(_cam_spin(cam.x, -50000.0, 50000.0, 5.0, lambda v: _set_cam("x", v), decimals=1, width=66))
            self._layout.addWidget(self._lbl("Y:"))
            self._layout.addWidget(_cam_spin(cam.y, -50000.0, 50000.0, 5.0, lambda v: _set_cam("y", v), decimals=1, width=66))
            self._layout.addWidget(self._lbl("Zoom:"))
            self._layout.addWidget(_cam_spin(cam.zoom, 0.05, 100.0, 0.05, lambda v: _set_cam("zoom", v), decimals=2, suffix="x", width=62))
            self._layout.addWidget(self._lbl("Yaw:"))
            self._layout.addWidget(_cam_spin(cam.yaw_y, -180.0, 180.0, 1.0, lambda v: _set_cam("yaw_y", v), decimals=1, suffix="°", width=62))
            self._layout.addWidget(self._lbl("Pitch:"))
            self._layout.addWidget(_cam_spin(cam.pitch_x, -89.0, 89.0, 1.0, lambda v: _set_cam("pitch_x", v), decimals=1, suffix="°", width=62))
            self._layout.addWidget(self._btn("Reset All", self._reset_camera))

    def _reset_camera_props(self, *pairs: tuple[str, float]) -> None:
        self._state.begin_undo_transaction("Reset Camera")
        for k, val in pairs:
            self._state.set_camera_property_keyframe(k, val)
        self._state.commit_undo_transaction()
        self._viewport.update()
        self.rebuild()

    def _reset_camera(self) -> None:
        self._state.begin_undo_transaction("Reset Camera")
        for k, val in (("x", 0.0), ("y", 0.0), ("zoom", 1.0), ("rotation", 0.0), ("pitch_x", 0.0), ("yaw_y", 0.0)):
            self._state.set_camera_property_keyframe(k, val)
        self._state.commit_undo_transaction()
        self._viewport.update()
        self.rebuild()

    def _build_puppet_warp_options(self) -> None:
        vp = self._viewport
        if vp is None:
            return
        from src.core.rigging.puppet_warp import eval_puppet_pin_state

        lyr = vp._get_puppet_target_layer(ensure_mesh=True)
        pm = getattr(lyr, "puppet_mesh", None) if lyr is not None else None
        if lyr is None or pm is None:
            self._layout.addWidget(self._lbl("Select an Image or Vector layer to enable Puppet Warp Mesh"))
            return

        self._layout.addWidget(self._lbl("Mode:"))
        mode_cb = QComboBox()
        mode_cb.setFixedHeight(22)
        for m_id, m_lbl in (("rigid", "Rigid"), ("normal", "Normal"), ("distort", "Distort")):
            mode_cb.addItem(m_lbl, m_id)
        m_idx = mode_cb.findData(pm.mode)
        if m_idx >= 0:
            mode_cb.setCurrentIndex(m_idx)
        mode_cb.currentIndexChanged.connect(
            lambda _i: (
                setattr(pm, "mode", str(mode_cb.currentData() or "normal")),
                setattr(vp, "_scene_rev", vp._scene_rev + 1),
                vp._clear_frame_lru_cache(),
                self._state.scene_dirty.emit(),
                vp.update(),
            )
        )
        self._layout.addWidget(mode_cb)

        self._layout.addWidget(self._lbl("Density:"))
        dens_cb = QComboBox()
        dens_cb.setFixedHeight(22)
        for d_id, d_lbl in (("fewer", "Fewer"), ("normal", "Normal"), ("more", "More")):
            dens_cb.addItem(d_lbl, d_id)
        d_idx = dens_cb.findData(pm.density)
        if d_idx >= 0:
            dens_cb.setCurrentIndex(d_idx)
        dens_cb.currentIndexChanged.connect(
            lambda _i: vp.rebuild_puppet_mesh(density=str(dens_cb.currentData() or "normal"))
        )
        self._layout.addWidget(dens_cb)

        self._layout.addWidget(self._lbl("Expand:"))
        exp_sp = self._num_spin(float(pm.expansion), 0.0, 30.0, 1.0, lambda v: vp.rebuild_puppet_mesh(expansion=float(v)))
        exp_sp.setSuffix(" px")
        exp_sp.setMinimumWidth(70)
        self._layout.addWidget(exp_sp)

        show_chk = QCheckBox("Show Mesh")
        show_chk.setChecked(bool(pm.show_mesh))
        show_chk.toggled.connect(lambda c: (setattr(pm, "show_mesh", bool(c)), vp.update()))
        self._layout.addWidget(show_chk)

        active_id = getattr(vp, "_active_puppet_pin_id", None)
        pin = next((p for p in pm.pins if p.id == active_id), None)
        bone_layer = self._state._find_bone_layer_for_layer(lyr)
        if pin is not None:
            fr = float(self._state.current_frame)
            rest_poses, curr_poses = vp._get_puppet_bone_poses(lyr, fr)
            _px, _py, prot, pdepth = eval_puppet_pin_state(lyr, pin, fr, rest_poses=rest_poses, curr_poses=curr_poses)
            self._layout.addWidget(self._lbl("|"))
            self._layout.addWidget(self._lbl("Pin Rot:"))
            rot_sp = self._num_spin(
                float(prot), -360.0, 360.0, 2.0,
                lambda v, pid=pin.id: vp.set_puppet_pin_values(pid, rotation=float(v)),
            )
            rot_sp.setDecimals(1)
            rot_sp.setSuffix("°")
            rot_sp.setMinimumWidth(72)
            self._layout.addWidget(rot_sp)

            self._layout.addWidget(self._lbl("Depth:"))
            dep_sp = self._num_spin(
                float(pdepth), -100.0, 100.0, 1.0,
                lambda v, pid=pin.id: vp.set_puppet_pin_values(pid, depth=float(v)),
            )
            dep_sp.setDecimals(1)
            dep_sp.setMinimumWidth(64)
            self._layout.addWidget(dep_sp)
            if bone_layer is not None and bone_layer.bones:
                self._layout.addWidget(self._lbl("Bone:"))
                pin_bone_cb = QComboBox()
                pin_bone_cb.setFixedHeight(22)
                pin_bone_cb.setMinimumWidth(96)
                pin_bone_cb.addItem("Unbound", "")
                for bn in bone_layer.bones:
                    pin_bone_cb.addItem(bn.name, bn.id)
                cur_bidx = pin_bone_cb.findData(getattr(pin, "bound_bone_id", None) or "")
                if cur_bidx >= 0:
                    pin_bone_cb.setCurrentIndex(cur_bidx)
                pin_bone_cb.currentIndexChanged.connect(
                    lambda _i, pid=pin.id, cb=pin_bone_cb: vp.set_puppet_pin_values(
                        pid, bound_bone_id=(str(cb.currentData() or "") or None)
                    )
                )
                self._layout.addWidget(pin_bone_cb)
            self._layout.addWidget(self._btn("Delete Pin", vp.delete_selected_puppet_pin))

        if bone_layer is not None and bone_layer.bones and pm.pins:
            self._layout.addWidget(self._btn("Auto-Bind Pins", lambda _=False, lid=lyr.id: self._state.auto_bind_puppet_pins_to_bones(lid)))
        to_mesh_btn = self._btn("Bind Mesh Points [I]", lambda _=False, lid=lyr.id: self._state.convert_puppet_mesh_to_bone_mesh(lid, auto_bind=True))
        to_mesh_btn.setToolTip("Select the auto-created TriMesh layer above this layer and bind individual mesh points to Bones [I] (like Create Grid Mesh)")
        self._layout.addWidget(to_mesh_btn)

        self._layout.addWidget(self._lbl(f"Pins: {len(pm.pins)}"))
        self._layout.addWidget(self._btn("Reset", lambda: vp.reset_puppet_pins(clear_pins=False)))
        self._layout.addWidget(self._btn("Clear", lambda: vp.reset_puppet_pins(clear_pins=True)))
