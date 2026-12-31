"""Shared widget factories and common transform/3D/repeat/color controls for ToolOptionsBar."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QLabel,
    QPushButton,
    QSlider,
)
from PySide6.QtGui import QColor

from src.core.interpolation.evaluator import evaluate_layer_transform
from src.core.model.layers import BoneLayer, Mesh3DLayer, SwitchLayer, VectorLayer
from src.core.model.shapes import build_rounded_box_points, detect_box_corners
from src.core.model.types import ToolType
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox


class ToolOptionsWidgetsMixin:
    """Reusable option-bar controls, live transform spinbox sync, 3D/repeat/color bars."""

    def _clear(self) -> None:
        self._line_width_spin = None
        self._tf_spins = None
        self._orient_offset_spin = None
        self._orient_dir_combo = None
        self._orient_dir_presets = None
        self._orient_layer_id = None
        while self._layout.count():
            item = self._layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()

    def _lbl(self, text: str, bold: bool = False) -> QLabel:
        lbl = QLabel(text)
        if bold:
            lbl.setStyleSheet("color: #3B82F6; font-weight: bold; font-size: 11px;")
        return lbl

    def _btn(self, text: str, slot) -> QPushButton:
        b = QPushButton(text)
        b.setFixedHeight(22)
        b.setStyleSheet("padding: 1px 8px; font-size: 11px;")
        b.clicked.connect(slot)
        return b

    def _icon_btn(self, icon_key: str, tip: str, slot) -> QPushButton:
        from src.ui.icons import make_action_icon

        b = QPushButton()
        b.setIcon(make_action_icon(icon_key))
        b.setIconSize(QSize(16, 16))
        b.setFixedSize(24, 22)
        b.setToolTip(tip)
        b.setStyleSheet("padding: 0px;")
        b.clicked.connect(slot)
        return b

    def _num_spin(self, val: float, lo: float, hi: float, step: float, slot) -> QDoubleSpinBox:
        s = QDoubleSpinBox()
        s.setRange(lo, hi)
        s.setSingleStep(step)
        s.setDecimals(2)
        s.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        s.setStyleSheet(
            "QDoubleSpinBox { padding: 1px 4px; font-size: 11px; }"
            "QDoubleSpinBox::up-button, QDoubleSpinBox::down-button { width: 0px; border: none; }"
        )
        if s.lineEdit() is not None:
            s.lineEdit().setStyleSheet("border: none; padding: 0px; margin: 0px; background: transparent; font-size: 11px;")
        s.setFixedSize(60, 22)
        s.setValue(val)
        s.valueChanged.connect(slot)
        return s

    def sync_transform_spinboxes(self) -> None:
        """Update Position/Scale/Angle and 3D Workspace Pan/Tilt spinboxes live without rebuilding widgets."""
        from src.core.interpolation.evaluator import evaluate_track

        if self._state.active_tool == ToolType.PANTILT_WORKSPACE:
            for attr, val in (("_ws_3d_yaw_sp", float(self._state.view_3d_yaw)), ("_ws_3d_pitch_sp", float(self._state.view_3d_pitch))):
                sp = getattr(self, attr, None)
                if sp is not None:
                    try:
                        if not sp.hasFocus() and abs(sp.value() - val) > 1e-3:
                            sp.blockSignals(True)
                            sp.setValue(val)
                            sp.blockSignals(False)
                    except RuntimeError:
                        pass
            return
        if self._state.active_tool in (ToolType.MOTION_PATH, ToolType.MOTION_ADD_POINT):
            off_sp = getattr(self, "_orient_offset_spin", None)
            dir_cb = getattr(self, "_orient_dir_combo", None)
            presets = getattr(self, "_orient_dir_presets", None)
            lyr_o = self._state.get_selected_layer()
            if (
                off_sp is not None
                and lyr_o is not None
                and lyr_o.id == getattr(self, "_orient_layer_id", None)
            ):
                tr_o = lyr_o.tracks.get("orient_angle_offset")
                cur_off = (
                    float(evaluate_track(tr_o, float(self._state.current_frame)))
                    if (tr_o is not None and tr_o.keyframes)
                    else float(getattr(lyr_o, "orient_angle_offset", 0.0))
                )
                try:
                    if not off_sp.hasFocus() and abs(off_sp.value() - cur_off) > 1e-3:
                        off_sp.blockSignals(True)
                        off_sp.setValue(cur_off)
                        off_sp.blockSignals(False)
                    if dir_cb is not None and presets:
                        m_idx = next(
                            (i for i, (_, a) in enumerate(presets) if a is not None and abs(a - cur_off) < 0.5),
                            len(presets) - 1,
                        )
                        if dir_cb.currentIndex() != m_idx:
                            dir_cb.blockSignals(True)
                            dir_cb.setCurrentIndex(m_idx)
                            dir_cb.blockSignals(False)
                except RuntimeError:
                    self._orient_offset_spin = None
                    self._orient_dir_combo = None
            return
        spins = getattr(self, "_tf_spins", None)
        if not spins:
            return
        lyr = self._state.get_selected_layer()
        if lyr is None or lyr.id != spins.get("layer_id"):
            return

        def _set_spin(key: str, val: float) -> None:
            sp = spins.get(key)
            if sp is None:
                return
            try:
                if sp.hasFocus():
                    return
                if abs(sp.value() - val) > 1e-3:
                    sp.blockSignals(True)
                    sp.setValue(val)
                    sp.blockSignals(False)
            except RuntimeError:
                self._tf_spins = None

        if (
            spins.get("mode") != "points"
            and self._state.active_tool == ToolType.TRANSFORM_POINTS
            and isinstance(lyr, VectorLayer)
            and self._viewport is not None
            and self._viewport.get_selected_points_transform_info(lyr) is not None
        ):
            self.rebuild()
            return
        if spins.get("mode") == "bone":
            if not isinstance(lyr, BoneLayer):
                return
            bone = lyr.get_bone(str(spins.get("bone_id") or ""))
            if bone is None:
                return
            frame = float(self._state.current_frame)
            tx = lyr.bone_tracks.get(f"{bone.id}:x")
            ty = lyr.bone_tracks.get(f"{bone.id}:y")
            ta = lyr.bone_tracks.get(f"{bone.id}:angle")
            tl = lyr.bone_tracks.get(f"{bone.id}:length")
            bx = float(evaluate_track(tx, frame)) if tx else bone.position.x
            by = float(evaluate_track(ty, frame)) if ty else bone.position.y
            bangle = float(evaluate_track(ta, frame)) if ta else bone.angle
            blen = max(3.0, float(evaluate_track(tl, frame)) if tl else bone.length)
            rest_len = max(1.0, bone.rest_length if bone.rest_length else bone.length)
            _set_spin("x", bx)
            _set_spin("y", by)
            _set_spin("len", blen)
            _set_spin("scale", blen / rest_len)
            _set_spin("ang", bangle)
        elif spins.get("mode") == "points":
            if not isinstance(lyr, VectorLayer) or self._viewport is None:
                return
            info = self._viewport.get_selected_points_transform_info(lyr)
            if info is None:
                return
            _set_spin("x", float(info["x"]))
            _set_spin("y", float(info["y"]))
            _set_spin("sx", float(info["sx"]) * 100.0)
            _set_spin("sy", float(info["sy"]) * 100.0)
            _set_spin("ang", float(info["angle"]))
        else:
            tf = evaluate_layer_transform(lyr, float(self._state.current_frame))
            _set_spin("x", float(tf.x))
            _set_spin("y", float(tf.y))
            _set_spin("z", float(tf.z))
            _set_spin("sx", float(tf.scale_x) * 100.0)
            _set_spin("sy", float(tf.scale_y) * 100.0)
            _set_spin("ang", float(tf.rotation))

    def _add_stroke_size_stepper(self, initial_val: float, on_change, label: str = "Size:") -> None:
        """Add compact < [ num px ] > stroke size stepper controls to the Options Bar."""
        self._layout.addWidget(self._lbl(label))
        dec_btn = QPushButton("<")
        dec_btn.setFixedSize(20, 22)
        dec_btn.setStyleSheet("QPushButton { padding: 0px; font-weight: bold; }")
        dec_btn.setToolTip("Decrease Stroke Size (-1 px)")
        self._layout.addWidget(dec_btn)

        sw_spin = self._num_spin(float(initial_val), 0.0, 200.0, 1.0, on_change)
        sw_spin.setDecimals(1)
        sw_spin.setSuffix(" px")
        sw_spin.setFixedSize(62, 22)
        sw_spin.setToolTip("Stroke Size (type a number or click < / >)")
        self._layout.addWidget(sw_spin)

        inc_btn = QPushButton(">")
        inc_btn.setFixedSize(20, 22)
        inc_btn.setStyleSheet("QPushButton { padding: 0px; font-weight: bold; }")
        inc_btn.setToolTip("Increase Stroke Size (+1 px)")
        self._layout.addWidget(inc_btn)

        dec_btn.clicked.connect(lambda _c=False, sp=sw_spin: sp.setValue(max(0.0, sp.value() - 1.0)))
        inc_btn.clicked.connect(lambda _c=False, sp=sw_spin: sp.setValue(min(200.0, sp.value() + 1.0)))

    def _add_3d_orbit_controls(self, include_camera_reset: bool = True) -> None:
        """Add 2.5D Layer Space + 3D Orbit controls: Front 2D, 3D Grid, Explode slider, Z, Rot X/Y/Z, 3D Thick."""
        self._layout.addWidget(self._btn("Front 2D", self._state.reset_view_3d))

        grid_chk = QCheckBox("3D Grid")
        grid_chk.setChecked(bool(getattr(self._state, "view_3d_show_grid", True)))
        grid_chk.setToolTip("Show 3D Floor Grid & X/Z reference axes while orbiting")
        grid_chk.toggled.connect(lambda c: (setattr(self._state, "view_3d_show_grid", bool(c)), self._state.scene_dirty.emit()))
        self._layout.addWidget(grid_chk)

        planes_chk = QCheckBox("Planes")
        planes_chk.setChecked(bool(getattr(self._state, "view_3d_show_planes", False)))
        planes_chk.setToolTip("Show/hide white layer boundary planes in 3D view")
        planes_chk.toggled.connect(lambda c: (setattr(self._state, "view_3d_show_planes", bool(c)), self._state.scene_dirty.emit()))
        self._layout.addWidget(planes_chk)

        self._layout.addWidget(self._lbl("Explode:"))
        exp_val = int(round(max(0.0, min(1.0, float(getattr(self._state, "view_3d_explode", 0.0)))) * 100.0))
        exp_sl = QSlider(Qt.Orientation.Horizontal)
        exp_sl.setRange(0, 100)
        exp_sl.setValue(exp_val)
        exp_sl.setFixedSize(78, 18)
        exp_sl.setToolTip("Temporarily separate all layers evenly along Z to inspect depth in 3D")
        exp_lbl = self._lbl(f"{exp_val}%")
        exp_lbl.setFixedWidth(34)

        def _on_explode_changed(v: int) -> None:
            self._state.view_3d_explode = float(v) / 100.0
            exp_lbl.setText(f"{v}%")
            if v > 0 and not self._state.view_3d_enabled:
                self._state.set_view_3d_orbit(
                    self._state.view_3d_yaw if abs(self._state.view_3d_yaw) > 1.0 else -25.0,
                    self._state.view_3d_pitch if abs(self._state.view_3d_pitch) > 1.0 else 30.0,
                    enable=True,
                )
            self._state.scene_dirty.emit()
            if self._viewport is not None:
                self._viewport.update()

        exp_sl.valueChanged.connect(_on_explode_changed)
        self._layout.addWidget(exp_sl)
        self._layout.addWidget(exp_lbl)

        apply_z_btn = self._btn("Apply Z", lambda: self._state.apply_exploded_z_to_layers(100.0))
        apply_z_btn.setToolTip("Commit evenly spaced Z depths (0, 100, 200...) permanently to layers")
        self._layout.addWidget(apply_z_btn)

        lyr = self._state.get_selected_layer()
        if lyr is not None:
            tf = evaluate_layer_transform(lyr, float(self._state.current_frame))
            self._layout.addWidget(self._lbl("Z:"))
            z_sp = self._num_spin(tf.z, -4000.0, 4000.0, 10.0, lambda v, l=lyr: self._state.set_layer_property_keyframe(l, "z", v))
            z_sp.setFixedSize(56, 22)
            self._layout.addWidget(z_sp)

            self._layout.addWidget(self._lbl("Rot X:"))
            rx_sp = self._num_spin(tf.rotate_x, -360.0, 360.0, 2.0, lambda v, l=lyr: self._state.set_layer_property_keyframe(l, "rotate_x", v))
            rx_sp.setSuffix("°")
            rx_sp.setFixedSize(54, 22)
            self._layout.addWidget(rx_sp)

            self._layout.addWidget(self._lbl("Y:"))
            ry_sp = self._num_spin(tf.rotate_y, -360.0, 360.0, 2.0, lambda v, l=lyr: self._state.set_layer_property_keyframe(l, "rotate_y", v))
            ry_sp.setSuffix("°")
            ry_sp.setFixedSize(54, 22)
            self._layout.addWidget(ry_sp)

            self._layout.addWidget(self._lbl("Z°:"))
            rz_sp = self._num_spin(tf.rotation, -360.0, 360.0, 2.0, lambda v, l=lyr: self._state.set_layer_property_keyframe(l, "rotation", v))
            rz_sp.setSuffix("°")
            rz_sp.setFixedSize(54, 22)
            self._layout.addWidget(rz_sp)

            def _set_extrude(v: float, target=lyr) -> None:
                own_tx = self._state.begin_undo_transaction("3D Thickness")
                target.extrude_3d_depth = max(0.0, float(v))
                if own_tx:
                    self._state.commit_undo_transaction()
                self._state.scene_dirty.emit()

            self._layout.addWidget(self._lbl("Thick Z:"))
            ex_sp = self._num_spin(float(getattr(lyr, "extrude_3d_depth", 0.0)), 0.0, 500.0, 1.0, _set_extrude)
            ex_sp.setDecimals(1)
            ex_sp.setSuffix(" px")
            ex_sp.setFixedSize(62, 22)
            ex_sp.setToolTip("3D Z-Thickness (e.g. 1-2 px for cardstock, 15-30 px for 1cm book/wall)")
            self._layout.addWidget(ex_sp)

            face_chk = QCheckBox("Face Cam")
            face_chk.setChecked(bool(getattr(lyr, "face_camera", False)))
            face_chk.setToolTip("Face Camera (Billboard): keep this layer facing the 3D camera at all orbit angles")

            def _toggle_face_cam(checked: bool, target=lyr) -> None:
                own_tx = self._state.begin_undo_transaction("Face Camera")
                target.face_camera = bool(checked)
                if own_tx:
                    self._state.commit_undo_transaction()
                self._state.scene_dirty.emit()
                if self._viewport is not None:
                    self._viewport.update()

            face_chk.toggled.connect(_toggle_face_cam)
            self._layout.addWidget(face_chk)

            if isinstance(lyr, SwitchLayer):
                ang_chk = QCheckBox("Angle Switch")
                ang_chk.setChecked(bool(getattr(lyr, "angle_switch_enabled", False)))
                ang_chk.setToolTip("Auto Angle Switch: automatically select Front/3-4/Side/Back child layer from 3D camera yaw")
                mir_chk = QCheckBox("Mirror L")
                mir_chk.setChecked(bool(getattr(lyr, "angle_switch_mirror", True)))
                mir_chk.setToolTip("Auto flip horizontally for negative/left camera angles")

                def _toggle_angle_sw(checked: bool, target=lyr) -> None:
                    own_tx = self._state.begin_undo_transaction("Angle Switch")
                    target.angle_switch_enabled = bool(checked)
                    if own_tx:
                        self._state.commit_undo_transaction()
                    self._state.scene_dirty.emit()
                    if self._viewport is not None:
                        self._viewport.update()

                def _toggle_angle_mir(checked: bool, target=lyr) -> None:
                    own_tx = self._state.begin_undo_transaction("Angle Mirror")
                    target.angle_switch_mirror = bool(checked)
                    if own_tx:
                        self._state.commit_undo_transaction()
                    self._state.scene_dirty.emit()
                    if self._viewport is not None:
                        self._viewport.update()

                ang_chk.toggled.connect(_toggle_angle_sw)
                mir_chk.toggled.connect(_toggle_angle_mir)
                self._layout.addWidget(ang_chk)
                self._layout.addWidget(mir_chk)

            if isinstance(lyr, BoneLayer):
                self._layout.addWidget(self._lbl("Turn Bone:"))
                tb_combo = QComboBox()
                tb_combo.setFixedHeight(22)
                tb_combo.setMinimumWidth(90)
                tb_combo.addItem("(None)", None)
                cur_tb = getattr(lyr, "camera_turn_bone_id", None)
                sel_idx = 0
                for b_idx, b in enumerate(lyr.bones, start=1):
                    tb_combo.addItem(b.name, b.id)
                    if b.id == cur_tb:
                        sel_idx = b_idx
                tb_combo.setCurrentIndex(sel_idx)
                tb_combo.setToolTip("Drive this bone (and its Smart Bone turn action) automatically from 3D camera yaw")

                def _on_turn_bone(idx: int, target=lyr, cb=tb_combo) -> None:
                    own_tx = self._state.begin_undo_transaction("Camera Turn Bone")
                    target.camera_turn_bone_id = cb.itemData(idx)
                    if own_tx:
                        self._state.commit_undo_transaction()
                    self._state.scene_dirty.emit()
                    if self._viewport is not None:
                        self._viewport.update()

                tb_combo.currentIndexChanged.connect(_on_turn_bone)
                self._layout.addWidget(tb_combo)

        if include_camera_reset:
            self._layout.addWidget(self._btn("Reset View", self._viewport.reset_view))

    def _add_box_corner_radius_control(self) -> None:
        """Add a numeric Corner R spinbox when a rectangular/rounded-box VectorPath is active."""
        if len(self._state.selected_layer_ids or []) > 1:
            return
        lyr = self._state.get_selected_layer()
        if not isinstance(lyr, VectorLayer) or not lyr.visible or lyr.locked or not lyr.paths:
            return
        p_idx: int | None = None
        sp = self._state.selected_path_idx
        if sp is not None and 0 <= sp < len(lyr.paths):
            p_idx = sp
        elif self._viewport is not None and getattr(self._viewport, "_selected_vector_points", None):
            p_set = {pi for (pi, _pti) in self._viewport._selected_vector_points if 0 <= pi < len(lyr.paths)}
            if len(p_set) == 1:
                p_idx = next(iter(p_set))
        if p_idx is None:
            if self._viewport is not None:
                ep = getattr(self._viewport, "_editing_path_idx", None)
                if ep is not None and 0 <= ep < len(lyr.paths):
                    p_idx = ep
            if p_idx is None and len(lyr.paths) == 1:
                p_idx = 0
        if p_idx is None:
            return
        vp = lyr.paths[p_idx]
        detected = detect_box_corners(vp)
        if detected is None:
            return
        x0, y0, x1, y1, radii = detected
        max_r = max(0.0, min(x1 - x0, y1 - y0) * 0.5 - 0.5)
        active_corners: set[int] = set()
        if (
            self._viewport is not None
            and getattr(self._viewport, "_active_live_corner_target", None) == (lyr.id, p_idx)
        ):
            active_corners = set(getattr(self._viewport, "_active_live_corners", set()))

        if active_corners:
            labels = ("TL", "TR", "BR", "BL")
            lbl_txt = "+".join(labels[i] for i in sorted(active_corners)) + " R:"
            avg_r = round(sum(radii[i] for i in active_corners) / len(active_corners), 1)
        else:
            lbl_txt = "Corner R:"
            avg_r = round(sum(radii) / 4.0, 1)

        def _apply_radius(
            val: float,
            target_lyr=lyr,
            path_i=p_idx,
            rect=(x0, y0, x1, y1),
            sel_corners=frozenset(active_corners),
        ) -> None:
            if not (0 <= path_i < len(target_lyr.paths)):
                return
            path = target_lyr.paths[path_i]
            own_tx = self._state.begin_undo_transaction("Corner Radius")
            if sel_corners:
                cur_det = detect_box_corners(path)
                base_r = cur_det[4] if cur_det is not None else radii
                new_r = (
                    float(val if 0 in sel_corners else base_r[0]),
                    float(val if 1 in sel_corners else base_r[1]),
                    float(val if 2 in sel_corners else base_r[2]),
                    float(val if 3 in sel_corners else base_r[3]),
                )
            else:
                new_r = (val, val, val, val)
            path.points = build_rounded_box_points(rect[0], rect[1], rect[2], rect[3], new_r)
            path.closed = True
            if self._viewport is not None:
                n_pts = len(path.points)
                self._viewport._selected_vector_points = {
                    (pi, pti) for (pi, pti) in self._viewport._selected_vector_points if pi != path_i or pti < n_pts
                }
                if self._viewport._active_vector_point is not None and self._viewport._active_vector_point[0] == path_i:
                    if self._viewport._active_vector_point[1] >= n_pts:
                        self._viewport._active_vector_point = None
                self._viewport.update()
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()

        self._layout.addWidget(self._lbl(lbl_txt))
        r_spin = self._num_spin(avg_r, 0.0, max_r, 1.0, _apply_radius)
        r_spin.setDecimals(1)
        r_spin.setSuffix(" px")
        r_spin.setFixedSize(72, 22)
        r_spin.setToolTip(
            "Box Corner Radius — click a ⊙ corner dot to activate 1 corner (Shift+click for multiple), or drag directly for all 4"
        )
        self._layout.addWidget(r_spin)

    def _add_scene3d_stage_controls(self) -> None:
        """Add Moho Pro 3D Mesh primitives, live Vector Extrude, 3D transform & 3D Orbit controls on Main Stage."""
        prim_cb = QComboBox()
        prim_cb.setFixedHeight(22)
        for lbl, key in [
            ("🏠 House", "house"),
            ("🧊 Cube", "cube"),
            ("🔺 Roof", "roof"),
            ("🏢 Tower", "building"),
            ("⛰️ Mountain", "mountain"),
            ("🌲 Tree", "tree"),
            ("🔵 Sphere", "sphere"),
            ("🛢️ Cylinder", "cylinder"),
            ("🔼 Cone", "cone"),
        ]:
            prim_cb.addItem(lbl, key)
        p_idx = prim_cb.findData(getattr(self._state, "mesh3d_active_kind", "house"))
        if p_idx >= 0:
            prim_cb.setCurrentIndex(p_idx)
        prim_cb.currentIndexChanged.connect(
            lambda i, c=prim_cb: setattr(self._state, "mesh3d_active_kind", str(c.itemData(i) or "house"))
        )
        self._layout.addWidget(prim_cb)

        add_m_btn = self._btn(
            "+ Add 3D",
            lambda _c=False, c=prim_cb: self._state.add_primitive_mesh3d_layer(str(c.currentData() or "house")),
        )
        add_m_btn.setToolTip("Add live 3D MeshLayer directly to Main Stage & Layers panel")
        self._layout.addWidget(add_m_btn)

        vbox_btn = self._btn("+ 3D Vector Box", lambda: self._state.add_vector_3d_box(220.0))
        vbox_btn.setToolTip("Create a 6-sided 3D Box made of editable Vector layers (Front, Back, Left/Right parallel to Z, Top, Bottom)")
        self._layout.addWidget(vbox_btn)

        lyr = self._state.get_selected_layer()
        if lyr is not None and not isinstance(lyr, Mesh3DLayer):
            def _orient_plane(rx: float, ry: float, target=lyr) -> None:
                own_tx = self._state.begin_undo_transaction("Orient 3D Plane")
                self._state.set_layer_property_keyframe(target, "rotate_x", rx)
                self._state.set_layer_property_keyframe(target, "rotate_y", ry)
                if own_tx:
                    self._state.commit_undo_transaction()
                self._state.view_3d_enabled = True
                self._state.view_3d_progress = 1.0
                self._state.scene_dirty.emit()
            for plbl, prx, pry, ptip in (
                ("XY", 0.0, 0.0, "Align layer to XY Front plane (rotX=0°, rotY=0°)"),
                ("YZ (Z)", 0.0, 90.0, "Rotate layer 90° parallel to Z axis (Side Wall)"),
                ("XZ", 90.0, 0.0, "Rotate layer 90° flat on XZ Floor/Roof plane"),
            ):
                pb = self._btn(plbl, lambda _c=False, rx=prx, ry=pry: _orient_plane(rx, ry))
                pb.setToolTip(ptip)
                self._layout.addWidget(pb)
        if isinstance(lyr, VectorLayer):
            v2m_btn = self._btn("Vector→Mesh3D", self._state.extrude_selected_vector_to_mesh3d)
            v2m_btn.setToolTip("Convert selected Vector shape into a true 3D Mesh3DLayer on Main Stage")
            self._layout.addWidget(v2m_btn)
        if isinstance(lyr, (VectorLayer, Mesh3DLayer)):
            def _open_v3d_dialog(_c=False) -> None:
                from src.ui.dialogs.vector_3d_dialog import Vector3DMaterialsDialog
                dlg = getattr(self, "_v3d_dlg", None)
                if dlg is None:
                    dlg = Vector3DMaterialsDialog(self._state, self)
                    self._v3d_dlg = dlg
                dlg.show()
                dlg.raise_()
                dlg.activateWindow()
            v3d_btn = self._btn("✨ 3D & Materials", _open_v3d_dialog)
            v3d_btn.setToolTip("Illustrator-style 3D: Extrude & Bevel, Revolve 360°, Inflate, Twist/Taper, Materials & Map Art")
            self._layout.addWidget(v3d_btn)

        if lyr is not None:
            tf = evaluate_layer_transform(lyr, float(self._state.current_frame))
            for cap, prop, lo, hi, step in [
                ("X:", "x", -4000.0, 4000.0, 5.0),
                ("Y:", "y", -4000.0, 4000.0, 5.0),
                ("Z:", "z", -4000.0, 4000.0, 20.0),
                ("RotX:", "rotate_x", -360.0, 360.0, 5.0),
                ("RotY:", "rotate_y", -360.0, 360.0, 5.0),
            ]:
                self._layout.addWidget(self._lbl(cap))
                sp = self._num_spin(float(getattr(tf, prop)), lo, hi, step, lambda v, p=prop, l=lyr: self._state.set_layer_property_keyframe(l, p, v))
                sp.setFixedSize(52, 22)
                self._layout.addWidget(sp)

            if not isinstance(lyr, Mesh3DLayer):
                self._layout.addWidget(self._lbl("Thick Z:"))
                ex_val = float(getattr(lyr, "extrude_3d_depth", 0.0) or 0.0)
                if isinstance(lyr, VectorLayer) and getattr(lyr, "vector_3d_mode", "none") == "extrude":
                    ex_val = max(ex_val, float(getattr(lyr, "vector_3d_depth", 0.0) or 0.0))

                def _set_vec_ext(v: float, target=lyr) -> None:
                    own_tx = self._state.begin_undo_transaction("Set 3D Thickness")
                    val = max(0.0, float(v))
                    target.extrude_3d_depth = val
                    if isinstance(target, VectorLayer):
                        target.vector_3d_mode = "extrude" if val > 0.2 else "none"
                        target.vector_3d_depth = val
                    if own_tx:
                        self._state.commit_undo_transaction()
                    self._state.scene_dirty.emit()

                ex_sp = self._num_spin(ex_val, 0.0, 500.0, 1.0, _set_vec_ext)
                ex_sp.setDecimals(1)
                ex_sp.setSuffix(" px")
                ex_sp.setFixedSize(62, 22)
                ex_sp.setToolTip("3D Z-Thickness (e.g. 1-2 px for cardstock, 15-30 px for 1cm book/wall)")
                self._layout.addWidget(ex_sp)

            if isinstance(lyr, Mesh3DLayer):
                col_btn = QPushButton()
                col_btn.setFixedSize(22, 22)
                col_btn.setStyleSheet(f"background: {lyr.face_color}; border: 1px solid #64748B; border-radius: 0px;")
                def _pick_mcol(_c=False, target=lyr, b=col_btn) -> None:
                    col = QColorDialog.getColor(QColor(target.face_color), self, "3D Mesh Color")
                    if col.isValid():
                        own_tx = self._state.begin_undo_transaction("Set 3D Mesh Color")
                        target.face_color = col.name()
                        if target.face_colors:
                            target.face_colors = [col.name()] * len(target.face_colors)
                        if own_tx:
                            self._state.commit_undo_transaction()
                        b.setStyleSheet(f"background: {col.name()}; border: 1px solid #64748B; border-radius: 0px;")
                        self._state.scene_dirty.emit()
                col_btn.clicked.connect(_pick_mcol)
                self._layout.addWidget(col_btn)

        grid_chk = QCheckBox("3D Grid")
        grid_chk.setChecked(bool(getattr(self._state, "view_3d_show_grid", True)))
        grid_chk.toggled.connect(lambda ch: (setattr(self._state, "view_3d_show_grid", bool(ch)), self._state.scene_dirty.emit()))
        self._layout.addWidget(grid_chk)

        self._layout.addWidget(self._btn("Front 2D", self._state.reset_view_3d))

    def _pick_bar_color(self, target: str) -> None:
        from src.ui.components.color_widget import pick_color_with_alpha
        cur = self._state.active_stroke_color if target == "stroke" else self._state.active_fill_color
        hx = pick_color_with_alpha(cur, self, f"{target.title()} Color")
        if hx is not None:
            self._state.apply_color_to_selection(hx, target=target)
            self.rebuild()

    def _add_point_transform_controls(self, lyr: VectorLayer) -> None:
        """Selected-object / points Position, Scale, and Angle controls synced two-way with StageViewport."""
        info = self._viewport.get_selected_points_transform_info(lyr) if self._viewport is not None else None
        if info is None:
            self._add_layer_transform_controls(lyr)
            return
        multi = int(info["count"]) >= 2
        self._layout.addWidget(self._lbl("Position  X:"))
        sp_x = self._num_spin(
            float(info["x"]), -9999, 9999, 1.0,
            lambda v, l=lyr: self._viewport and self._viewport.set_selected_points_position(
                l, v, float((self._viewport.get_selected_points_transform_info(l) or info)["y"])
            ),
        )
        self._layout.addWidget(sp_x)
        self._layout.addWidget(self._lbl("Y:"))
        sp_y = self._num_spin(
            float(info["y"]), -9999, 9999, 1.0,
            lambda v, l=lyr: self._viewport and self._viewport.set_selected_points_position(
                l, float((self._viewport.get_selected_points_transform_info(l) or info)["x"]), v
            ),
        )
        self._layout.addWidget(sp_y)
        self._layout.addWidget(self._lbl("Z:"))
        sp_z = self._num_spin(0.0, -9999, 9999, 0.1, lambda _v: None)
        sp_z.setEnabled(False)
        self._layout.addWidget(sp_z)
        self._layout.addWidget(self._btn("Reset", lambda _=False, l=lyr: self._viewport and self._viewport.reset_selected_points_position(l)))

        self._layout.addWidget(self._lbl("Scale  X:"))
        sp_sx = self._num_spin(
            float(info["sx"]) * 100.0, 1.0, 5000.0, 5.0,
            lambda v, l=lyr: self._viewport and self._viewport.set_selected_points_scale(
                l, v / 100.0, float((self._viewport.get_selected_points_transform_info(l) or info)["sy"])
            ),
        )
        sp_sx.setSuffix("%")
        sp_sx.setEnabled(multi)
        self._layout.addWidget(sp_sx)
        self._layout.addWidget(self._lbl("Y:"))
        sp_sy = self._num_spin(
            float(info["sy"]) * 100.0, 1.0, 5000.0, 5.0,
            lambda v, l=lyr: self._viewport and self._viewport.set_selected_points_scale(
                l, float((self._viewport.get_selected_points_transform_info(l) or info)["sx"]), v / 100.0
            ),
        )
        sp_sy.setSuffix("%")
        sp_sy.setEnabled(multi)
        self._layout.addWidget(sp_sy)
        self._layout.addWidget(self._lbl("Z:"))
        sz_sp = self._num_spin(100.0, 1.0, 5000.0, 5.0, lambda _v: None)
        sz_sp.setSuffix("%")
        sz_sp.setEnabled(False)
        self._layout.addWidget(sz_sp)
        reset_sc_btn = self._btn("Reset", lambda _=False, l=lyr: self._viewport and self._viewport.set_selected_points_scale(l, 1.0, 1.0))
        reset_sc_btn.setEnabled(multi)
        self._layout.addWidget(reset_sc_btn)

        self._layout.addWidget(self._lbl("Angle:"))
        sp_ang = self._num_spin(
            float(info["angle"]), -3600, 3600, 1.0,
            lambda v, l=lyr: self._viewport and self._viewport.set_selected_points_angle(l, v),
        )
        sp_ang.setSuffix("°")
        sp_ang.setEnabled(multi)
        self._layout.addWidget(sp_ang)
        reset_ang_btn = self._btn("Reset", lambda _=False, l=lyr: self._viewport and self._viewport.set_selected_points_angle(l, 0.0))
        reset_ang_btn.setEnabled(multi)
        self._layout.addWidget(reset_ang_btn)

        self._tf_spins = {
            "mode": "points",
            "layer_id": lyr.id,
            "x": sp_x,
            "y": sp_y,
            "sx": sp_sx,
            "sy": sp_sy,
            "ang": sp_ang,
        }

        show_path = QCheckBox("Show path")
        show_path.setChecked(self._state.show_motion_path)
        show_path.toggled.connect(lambda c: (setattr(self._state, "show_motion_path", c), self._state.scene_dirty.emit()))
        self._layout.addWidget(show_path)
        self._layout.addWidget(self._icon_btn("flip_h", "Flip Selection / Layer Horizontally", lambda: self._flip_selection_or_layer(True)))
        self._layout.addWidget(self._icon_btn("flip_v", "Flip Selection / Layer Vertically", lambda: self._flip_selection_or_layer(False)))
        self._add_handle_position_combo()

    def _add_layer_transform_controls(self, lyr) -> None:
        if lyr is not None:
            tf = evaluate_layer_transform(lyr, float(self._state.current_frame))
            self._layout.addWidget(self._lbl("Position  X:"))
            sp_x = self._num_spin(tf.x, -9999, 9999, 1.0, lambda v, l=lyr: self._state.set_layer_property_keyframe(l, "x", v))
            self._layout.addWidget(sp_x)
            self._layout.addWidget(self._lbl("Y:"))
            sp_y = self._num_spin(tf.y, -9999, 9999, 1.0, lambda v, l=lyr: self._state.set_layer_property_keyframe(l, "y", v))
            self._layout.addWidget(sp_y)
            self._layout.addWidget(self._lbl("Z:"))
            sp_z = self._num_spin(tf.z, -9999, 9999, 0.1, lambda v, l=lyr: self._state.set_layer_property_keyframe(l, "z", v))
            self._layout.addWidget(sp_z)
            self._layout.addWidget(self._btn("Reset", lambda _=False, l=lyr: (
                self._state.set_layer_property_keyframe(l, "x", 0.0),
                self._state.set_layer_property_keyframe(l, "y", 0.0),
                self._state.set_layer_property_keyframe(l, "z", 0.0),
            )))
            self._layout.addWidget(self._lbl("Scale  X:"))
            sx_sp = self._num_spin(tf.scale_x * 100.0, 1.0, 5000.0, 5.0, lambda v, l=lyr: self._state.set_layer_property_keyframe(l, "scale_x", v / 100.0))
            sx_sp.setSuffix("%")
            self._layout.addWidget(sx_sp)
            self._layout.addWidget(self._lbl("Y:"))
            sy_sp = self._num_spin(tf.scale_y * 100.0, 1.0, 5000.0, 5.0, lambda v, l=lyr: self._state.set_layer_property_keyframe(l, "scale_y", v / 100.0))
            sy_sp.setSuffix("%")
            self._layout.addWidget(sy_sp)
            self._layout.addWidget(self._lbl("Z:"))
            sz_sp = self._num_spin(100.0, 1.0, 5000.0, 5.0, lambda _v: None)
            sz_sp.setSuffix("%")
            sz_sp.setEnabled(False)
            self._layout.addWidget(sz_sp)
            self._layout.addWidget(self._btn("Reset", lambda _=False, l=lyr: (
                self._state.set_layer_property_keyframe(l, "scale_x", 1.0),
                self._state.set_layer_property_keyframe(l, "scale_y", 1.0),
            )))
            self._layout.addWidget(self._lbl("Angle:"))
            ang_sp = self._num_spin(tf.rotation, -3600, 3600, 1.0, lambda v, l=lyr: self._state.set_layer_property_keyframe(l, "rotation", v))
            ang_sp.setSuffix("°")
            self._layout.addWidget(ang_sp)
            self._layout.addWidget(self._btn("Reset", lambda _=False, l=lyr: self._state.set_layer_property_keyframe(l, "rotation", 0.0)))
            self._tf_spins = {
                "mode": "layer",
                "layer_id": lyr.id,
                "x": sp_x,
                "y": sp_y,
                "z": sp_z,
                "sx": sx_sp,
                "sy": sy_sp,
                "ang": ang_sp,
            }
            show_path = QCheckBox("Show path")
            show_path.setChecked(self._state.show_motion_path)
            show_path.toggled.connect(lambda c: (setattr(self._state, "show_motion_path", c), self._state.scene_dirty.emit()))
            self._layout.addWidget(show_path)
        self._layout.addWidget(self._icon_btn("flip_h", "Flip Selection / Layer Horizontally", lambda: self._flip_selection_or_layer(True)))
        self._layout.addWidget(self._icon_btn("flip_v", "Flip Selection / Layer Vertically", lambda: self._flip_selection_or_layer(False)))
        self._add_handle_position_combo()

    def _add_handle_position_combo(self) -> None:
        self._layout.addWidget(self._lbl("Handle:"))
        h_cb = QComboBox()
        h_cb.setFixedHeight(22)
        for h_lbl, h_key in [("Top", "top"), ("Bottom", "bottom"), ("Center", "center"), ("Left", "left"), ("Right", "right")]:
            h_cb.addItem(h_lbl, h_key)
        h_idx = h_cb.findData(getattr(self._state, "rot_handle_pos", "top"))
        if h_idx >= 0:
            h_cb.setCurrentIndex(h_idx)
        h_cb.currentIndexChanged.connect(
            lambda i, c=h_cb: (setattr(self._state, "rot_handle_pos", str(c.itemData(i) or "top")), self._state.scene_dirty.emit())
        )
        self._layout.addWidget(h_cb)

    def _add_repeat_controls(self) -> None:
        sel_rep = self._state.get_selected_layer()
        if sel_rep is None or getattr(sel_rep, "repeat_mode", "none") == "none":
            return
        rm = sel_rep.repeat_mode
        self._layout.addWidget(self._lbl(f"🔁 Repeat ({rm.title()}):"))
        if rm == "radial":
            self._layout.addWidget(self._lbl("Count:"))
            self._layout.addWidget(self._num_spin(float(getattr(sel_rep, "repeat_count", 8)), 2.0, 64.0, 1.0, lambda v, l=sel_rep: (setattr(l, "repeat_count", int(v)), self._state.scene_dirty.emit())))
            self._layout.addWidget(self._lbl("Radius:"))
            self._layout.addWidget(self._num_spin(float(getattr(sel_rep, "repeat_radius", 0.0)), -400.0, 400.0, 5.0, lambda v, l=sel_rep: (setattr(l, "repeat_radius", float(v)), self._state.scene_dirty.emit())))
        elif rm == "grid":
            self._layout.addWidget(self._lbl("Cols:"))
            self._layout.addWidget(self._num_spin(float(getattr(sel_rep, "repeat_cols", 3)), 1.0, 20.0, 1.0, lambda v, l=sel_rep: (setattr(l, "repeat_cols", int(v)), self._state.scene_dirty.emit())))
            self._layout.addWidget(self._lbl("Rows:"))
            self._layout.addWidget(self._num_spin(float(getattr(sel_rep, "repeat_rows", 3)), 1.0, 20.0, 1.0, lambda v, l=sel_rep: (setattr(l, "repeat_rows", int(v)), self._state.scene_dirty.emit())))
            self._layout.addWidget(self._lbl("Gap:"))
            self._layout.addWidget(self._num_spin(float(getattr(sel_rep, "repeat_spacing_x", 160.0)), 10.0, 800.0, 10.0, lambda v, l=sel_rep: (setattr(l, "repeat_spacing_x", float(v)), setattr(l, "repeat_spacing_y", float(v)), self._state.scene_dirty.emit())))
        elif rm == "mirror":
            ax_cb = QComboBox()
            ax_cb.setFixedHeight(22)
            for aid, albl in [("x", "Left-Right ↔"), ("y", "Top-Bottom ↕"), ("both", "4-Way ✛")]:
                ax_cb.addItem(albl, aid)
            ai = ax_cb.findData(getattr(sel_rep, "repeat_mirror_axis", "x"))
            if ai >= 0:
                ax_cb.setCurrentIndex(ai)
            ax_cb.currentIndexChanged.connect(lambda _i, cb=ax_cb, l=sel_rep: (setattr(l, "repeat_mirror_axis", str(cb.currentData() or "x")), self._state.scene_dirty.emit()))
            self._layout.addWidget(ax_cb)
        self._layout.addWidget(self._btn("Off", lambda: self._state.set_repeat_mode("none")))

    def _add_color_and_size_controls(self) -> None:
        disp_fill = self._state.active_fill_color
        disp_stroke = self._state.active_stroke_color
        disp_sw = float(getattr(self._state, "active_stroke_width", 3.0))
        sel_lyr = self._state.get_selected_layer()
        if isinstance(sel_lyr, VectorLayer):
            p_idx = self._state.selected_path_idx
            if p_idx is None and self._viewport is not None and getattr(self._viewport, "_selected_vector_points", None):
                p_idx = next(iter(self._viewport._selected_vector_points))[0]
            if p_idx is not None and 0 <= p_idx < len(sel_lyr.paths):
                st = sel_lyr.paths[p_idx].style
                disp_fill = st.fill_color
                disp_stroke = st.stroke_color
                disp_sw = float(st.stroke_width)
                self._state.active_fill_color = disp_fill
                self._state.active_stroke_color = disp_stroke
                self._state.active_stroke_width = disp_sw

        self._layout.addWidget(self._lbl("Fill:"))
        fill_btn = QPushButton()
        fill_btn.setFixedSize(22, 20)
        fill_btn.setToolTip("Fill Color (ពណ៌ខាងក្នុង)")
        fill_btn.setStyleSheet(
            f"background-color: {disp_fill}; border: 1px solid #94a3b8; border-radius: 0px; padding: 0px;"
        )
        fill_btn.clicked.connect(lambda: self._pick_bar_color("fill"))
        self._layout.addWidget(fill_btn)

        self._layout.addWidget(self._lbl("Stroke:"))
        stroke_btn = QPushButton()
        stroke_btn.setFixedSize(22, 20)
        stroke_btn.setToolTip("Stroke Color (ពណ៌ស៊ុមខាងក្រៅ)")
        stroke_btn.setStyleSheet(
            f"background-color: {disp_stroke}; border: 1px solid #94a3b8; border-radius: 0px; padding: 0px;"
        )
        stroke_btn.clicked.connect(lambda: self._pick_bar_color("stroke"))
        self._layout.addWidget(stroke_btn)

        self._add_stroke_size_stepper(disp_sw, lambda v: self._state.apply_stroke_width_to_selection(v))
