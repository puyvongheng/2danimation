"""Bone rigging, bind points, force dynamics, and wind-field option builders."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.core.interpolation.evaluator import evaluate_track
from src.core.model.keyframes import Keyframe, KeyframeTrack
from src.core.model.layers import BoneLayer, VectorLayer, WindLayer
from src.core.model.types import ToolType
from src.core.rigging.solver import get_bone_parent_at_frame, get_layer_bound_bone_at_frame
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox


class RigToolOptionsMixin:
    """Option builders for Bone, Bind Points, Force, and Wind Field tools."""

    def _build_rig_tool_options(self, tool: ToolType) -> bool:
        if tool == ToolType.SELECT_BONE:
            self._build_select_bone_options()
            return True
        if tool == ToolType.ADD_BONE:
            self._build_add_bone_options()
            return True
        if tool == ToolType.BONE_STRENGTH:
            self._build_bone_strength_options()
            return True
        if tool == ToolType.SKETCH_BONES:
            self._build_sketch_bones_options()
            return True
        if tool == ToolType.OFFSET_BONE:
            self._build_offset_bone_options()
            return True
        if tool == ToolType.BIND_POINTS:
            self._build_bind_points_tool_options()
            return True
        if tool in (ToolType.POSE_BONE, ToolType.IK_POSE, ToolType.REPARENT_BONE):
            self._build_bone_tool_options()
            return True
        if tool == ToolType.FORCE:
            self._build_force_options()
            return True
        if tool == ToolType.WIND_FIELD:
            self._build_wind_field_options()
            return True
        return False

    def _open_bone_constraints(self, bone_layer: BoneLayer | None, bone, anchor=None) -> None:
        if bone_layer is None or bone is None:
            return
        from src.ui.dialogs.bone_constraints_dialog import BoneConstraintsDialog
        dlg = BoneConstraintsDialog(self._state, bone_layer, bone, self)
        if anchor is not None:
            dlg.move(anchor.mapToGlobal(anchor.rect().bottomLeft()))
        dlg.exec()

    def _active_bone_layer(self) -> BoneLayer | None:
        lyr = self._state.get_selected_layer()
        bl = lyr if isinstance(lyr, BoneLayer) else self._state._find_enclosing_bone_layer(self._state.selected_layer_id)
        if bl is None:
            bl = next((l for l in self._state.doc.layers if isinstance(l, BoneLayer)), None)
        return bl

    def _make_bone_selector(self, bone_layer: BoneLayer | None) -> QComboBox:
        bone_cb = QComboBox()
        bone_cb.setFixedHeight(22)
        bone_cb.setMinimumWidth(110)
        bone_cb.addItem("Select Bone", "")
        if bone_layer is not None:
            for b in bone_layer.bones:
                bone_cb.addItem(b.name, b.id)
            if self._state.selected_bone_id:
                idx = bone_cb.findData(self._state.selected_bone_id)
                if idx >= 0:
                    bone_cb.setCurrentIndex(idx)
        bone_cb.currentIndexChanged.connect(
            lambda i, c=bone_cb: self._state.select_bone(str(c.itemData(i) or "") or None)
        )
        return bone_cb

    def _build_bone_strength_options(self) -> None:
        """Moho Bone Strength bar: Select Bone + Bone strength spinbox + Fit buttons + Select All."""
        from src.core.model.bones import default_bone_strength

        bone_layer = self._active_bone_layer()
        sel_ids = list(self._state.selected_bone_ids or ([] if not self._state.selected_bone_id else [self._state.selected_bone_id]))
        if self._state.selected_bone_id and self._state.selected_bone_id not in sel_ids:
            sel_ids.insert(0, self._state.selected_bone_id)
        sel_bones = (
            [b for bid in sel_ids if (b := bone_layer.get_bone(bid)) is not None]
            if bone_layer is not None
            else []
        )
        bone = bone_layer.get_bone(self._state.selected_bone_id) if (bone_layer is not None and self._state.selected_bone_id) else (sel_bones[0] if sel_bones else None)
        self._layout.addWidget(self._make_bone_selector(bone_layer))
        self._layout.addWidget(self._lbl("Bone strength:"))
        if bone is not None and sel_bones:
            def _set_sel_strength(v: float, targets=sel_bones) -> None:
                for b_t in targets:
                    if not b_t.locked:
                        b_t.strength = v
                self._state.scene_dirty.emit()

            self._layout.addWidget(
                self._num_spin(bone.strength, 0.0, 1000.0, 2.0, _set_sel_strength)
            )
            def _fit_selected(_c=False, targets=sel_bones) -> None:
                self._state.begin_undo_transaction("Fit Bone Strength")
                for b_t in targets:
                    if not b_t.locked:
                        b_t.strength = default_bone_strength(b_t.length, b_t.is_pin)
                self._state.commit_undo_transaction()
                self._state.scene_dirty.emit()
                self.rebuild()
            fit_lbl = f"Fit Selected ({len(sel_bones)})" if len(sel_bones) > 1 else "Fit Bone"
            self._layout.addWidget(self._btn(fit_lbl, _fit_selected))
        else:
            s = self._num_spin(0.0, 0.0, 1000.0, 2.0, lambda _v: None)
            s.setEnabled(False)
            self._layout.addWidget(s)
        if bone_layer is not None and bone_layer.bones:
            def _fit_all(_c=False, bl=bone_layer) -> None:
                self._state.begin_undo_transaction("Fit All Bone Strengths")
                for b_it in bl.bones:
                    if b_it.strength > 0.0 and not b_it.locked:
                        b_it.strength = default_bone_strength(b_it.length, b_it.is_pin)
                self._state.commit_undo_transaction()
                self._state.scene_dirty.emit()
                self.rebuild()
            self._layout.addWidget(self._btn("Fit All", _fit_all))

            def _select_all_bones(_c=False, bl=bone_layer) -> None:
                ids = [b_it.id for b_it in bl.bones if not b_it.shy]
                self._state.selected_bone_ids = ids
                self._state.selected_bone_id = ids[0] if ids else None
                self._state.selection_changed.emit()
            self._layout.addWidget(self._btn("Select All", _select_all_bones))

    def _build_sketch_bones_options(self) -> None:
        """Moho Sketch Bones bar: New bone length (0.10) + Scale bones."""
        is_f0 = self._state.current_frame == 0
        self._layout.addWidget(self._lbl("New bone length:"))
        cur_len = float(getattr(self._state, "sketch_bone_length", 0.10))
        sp = self._num_spin(cur_len, 0.02, 2.00, 0.02, lambda v: setattr(self._state, "sketch_bone_length", v))
        sp.setDecimals(2)
        sp.setEnabled(is_f0)
        self._layout.addWidget(sp)
        scale_chk = QCheckBox("Scale bones")
        scale_chk.setChecked(bool(getattr(self._state, "sketch_scale_bones", False)))
        scale_chk.setEnabled(not is_f0)
        scale_chk.toggled.connect(lambda c: setattr(self._state, "sketch_scale_bones", c))
        self._layout.addWidget(scale_chk)

    def _build_offset_bone_options(self) -> None:
        """Moho Offset Bone bar: Select Bone + Animation offset X/Y + Reset."""
        bone_layer = self._active_bone_layer()
        bone = bone_layer.get_bone(self._state.selected_bone_id) if (bone_layer is not None and self._state.selected_bone_id) else None
        self._layout.addWidget(self._make_bone_selector(bone_layer))
        self._layout.addWidget(self._lbl("Animation offset  X:"))
        if bone is not None:
            self._layout.addWidget(
                self._num_spin(bone.offset_x, -9999.0, 9999.0, 2.0, lambda v, b=bone: (setattr(b, "offset_x", v), self._state.scene_dirty.emit()))
            )
            self._layout.addWidget(self._lbl("Y:"))
            self._layout.addWidget(
                self._num_spin(bone.offset_y, -9999.0, 9999.0, 2.0, lambda v, b=bone: (setattr(b, "offset_y", v), self._state.scene_dirty.emit()))
            )
            self._layout.addWidget(
                self._btn("Reset", lambda _=False, b=bone: (setattr(b, "offset_x", 0.0), setattr(b, "offset_y", 0.0), self._state.scene_dirty.emit()))
            )
        else:
            for lbl_txt in (None, "Y:"):
                if lbl_txt:
                    self._layout.addWidget(self._lbl(lbl_txt))
                s = self._num_spin(0.0, -9999.0, 9999.0, 2.0, lambda _v: None)
                s.setEnabled(False)
                self._layout.addWidget(s)

    def _build_add_bone_options(self) -> None:
        """Build Moho-style Add Bone options: Select Bone dropdown + Bone Name input."""
        bone_layer = self._active_bone_layer()
        bone = bone_layer.get_bone(self._state.selected_bone_id) if (bone_layer is not None and self._state.selected_bone_id) else None

        bone_cb = self._make_bone_selector(bone_layer)
        self._layout.addWidget(bone_cb)

        name_edit = QLineEdit(bone.name if bone is not None else "")
        name_edit.setFixedSize(96, 22)
        name_edit.setStyleSheet("QLineEdit { padding: 0px 5px; font-size: 11px; }")
        name_edit.setPlaceholderText("Bone Name")
        name_edit.setEnabled(bone is not None)
        if bone is not None:
            name_edit.editingFinished.connect(
                lambda b=bone, ed=name_edit: (setattr(b, "name", ed.text().strip() or b.name), self._state.scene_dirty.emit())
            )
        self._layout.addWidget(name_edit)

        show_b = QCheckBox("Show Bones")
        show_b.setChecked(self._state.show_bones)
        show_b.toggled.connect(lambda c: (setattr(self._state, "show_bones", c), self._state.scene_dirty.emit()))
        self._layout.addWidget(show_b)

        auto_bind = QCheckBox("Auto Bind Object")
        auto_bind.setChecked(bool(getattr(self._state, "auto_bind_on_add_bone", True)))
        auto_bind.setToolTip("Automatically bind the object/shape under a newly drawn bone")
        auto_bind.toggled.connect(lambda c: setattr(self._state, "auto_bind_on_add_bone", bool(c)))
        self._layout.addWidget(auto_bind)

    def _build_select_bone_options(self) -> None:
        """Build Moho-style Select Bone options."""
        bone_layer = self._active_bone_layer()
        bone = bone_layer.get_bone(self._state.selected_bone_id) if (bone_layer is not None and self._state.selected_bone_id) else None

        constr_btn = self._btn("Bone Constraints ▼", lambda: None)
        constr_btn.clicked.connect(lambda _=False, bl=bone_layer, b=bone, btn=constr_btn: self._open_bone_constraints(bl, b, btn))
        constr_btn.setEnabled(bone_layer is not None and bone is not None)
        self._layout.addWidget(constr_btn)

        bone_cb = QComboBox()
        bone_cb.setFixedHeight(22)
        bone_cb.setMinimumWidth(105)
        bone_cb.addItem("Select Bone", "")
        if bone_layer is not None:
            for b in bone_layer.bones:
                bone_cb.addItem(b.name, b.id)
            if self._state.selected_bone_id:
                idx = bone_cb.findData(self._state.selected_bone_id)
                if idx >= 0:
                    bone_cb.setCurrentIndex(idx)
        bone_cb.currentIndexChanged.connect(
            lambda i, c=bone_cb: self._state.select_bone(str(c.itemData(i) or "") or None)
        )
        self._layout.addWidget(bone_cb)

        name_edit = QLineEdit(bone.name if bone is not None else "")
        name_edit.setFixedSize(88, 22)
        name_edit.setStyleSheet("QLineEdit { padding: 0px 5px; font-size: 11px; }")
        name_edit.setPlaceholderText("Bone Name")
        name_edit.setEnabled(bone is not None)
        if bone is not None:
            name_edit.editingFinished.connect(
                lambda b=bone, ed=name_edit: (setattr(b, "name", ed.text().strip() or b.name), self._state.scene_dirty.emit())
            )
        self._layout.addWidget(name_edit)

        sel_ids = list(getattr(self._state, "selected_bone_ids", []) or [])
        sel_bones = [b for b in (bone_layer.bones if bone_layer is not None else []) if b.id in sel_ids]
        if bone is not None and bone not in sel_bones:
            sel_bones = [bone] + sel_bones

        def _set_bones(attr: str, val) -> None:
            for tb in sel_bones:
                setattr(tb, attr, val)
            self._state.scene_dirty.emit()

        lock_chk = QCheckBox("Lock bone")
        lock_chk.setEnabled(bone is not None)
        lock_chk.setChecked(bone.locked if bone is not None else False)
        if bone is not None:
            lock_chk.toggled.connect(lambda c: _set_bones("locked", c))
        self._layout.addWidget(lock_chk)

        lasso_chk = QCheckBox("Lasso mode")
        lasso_chk.setChecked(self._state.bone_lasso_mode)
        lasso_chk.toggled.connect(lambda c: setattr(self._state, "bone_lasso_mode", c))
        self._layout.addWidget(lasso_chk)

        self._layout.addWidget(self._lbl("Color:"))
        col_cb = QComboBox()
        col_cb.setFixedHeight(22)
        col_cb.setEnabled(bone is not None)
        for cname, cval in [
            ("Plain", "#FFB74D"), ("Red", "#EF4444"), ("Orange", "#F97316"),
            ("Yellow", "#EAB308"), ("Green", "#22C55E"), ("Blue", "#3B82F6"),
            ("Purple", "#A855F7"), ("Pink", "#EC4899"),
        ]:
            col_cb.addItem(cname, cval)
        if bone is not None:
            cidx = col_cb.findData(bone.color)
            if cidx >= 0:
                col_cb.setCurrentIndex(cidx)
            col_cb.currentIndexChanged.connect(
                lambda i, c=col_cb: _set_bones("color", str(c.itemData(i) or "#FFB74D"))
            )
        self._layout.addWidget(col_cb)

        lbl_chk = QCheckBox("Show label")
        lbl_chk.setEnabled(bone is not None)
        lbl_chk.setChecked(bone.show_label if bone is not None else False)
        if bone is not None:
            lbl_chk.toggled.connect(lambda c: _set_bones("show_label", c))
        self._layout.addWidget(lbl_chk)

        shy_chk = QCheckBox("Shy bone")
        shy_chk.setEnabled(bone is not None)
        shy_chk.setChecked(bone.shy if bone is not None else False)
        if bone is not None:
            shy_chk.toggled.connect(lambda c: _set_bones("shy", c))
        self._layout.addWidget(shy_chk)

        if bone_layer is not None and bone is not None:
            self._layout.addWidget(self._icon_btn("flip_h", "Flip Bone Horizontally (around bone base)", lambda _=False, bl=bone_layer, targets=list(sel_bones): [
                self._state.toggle_bone_flip(bl.id, tb.id, "h") for tb in targets
            ]))
            self._layout.addWidget(self._icon_btn("flip_v", "Flip Bone Vertically (around bone base)", lambda _=False, bl=bone_layer, targets=list(sel_bones): [
                self._state.toggle_bone_flip(bl.id, tb.id, "v") for tb in targets
            ]))

        self._layout.addWidget(self._btn("Link Bones", lambda: self._state.set_tool(ToolType.REPARENT_BONE)))
        self._add_attach_bone_joint_button(bone_layer, bone)
        self._add_bind_object_button(bone_layer, bone)

    def _add_attach_bone_joint_button(self, bone_layer, bone) -> None:
        if bone_layer is None or bone is None:
            return
        cur_f = float(self._state.current_frame)
        cur_pid = get_bone_parent_at_frame(bone_layer, bone.id, cur_f)
        lbl = f"Joint: {bone_layer.get_bone(cur_pid).name}" if (cur_pid and bone_layer.get_bone(cur_pid)) else "Attach Joint"
        btn = QPushButton(f"{lbl} ▾")
        btn.setFixedHeight(22)
        btn.setStyleSheet("padding: 1px 8px; font-size: 11px;")
        btn.setToolTip("Attach this bone to another bone at current frame (animated Grab/Attach if Frame > 0, no jump!)")
        menu = QMenu(btn)
        if cur_pid is not None:
            menu.addAction(
                f"Detach from {bone_layer.get_bone(cur_pid).name if bone_layer.get_bone(cur_pid) else 'Parent'} (Release Here)",
                lambda _c=False, bl=bone_layer, bid=bone.id: self._state.reparent_bone(bl, bid, None),
            )
            menu.addSeparator()
        for candidate in bone_layer.bones:
            if candidate.id == bone.id:
                continue
            act = menu.addAction(f"Attach to {candidate.name}")
            act.setCheckable(True)
            act.setChecked(cur_pid == candidate.id)
            act.triggered.connect(
                lambda _chk, bl=bone_layer, cid=bone.id, pid=candidate.id: self._state.reparent_bone(bl, cid, pid)
            )
        btn.setMenu(menu)
        self._layout.addWidget(btn)

    def _add_attach_layer_to_joint_button(self) -> None:
        lyr = self._state.get_selected_layer()
        if lyr is None or isinstance(lyr, BoneLayer):
            return
        bone_layers = []
        def _collect_bls(items):
            for it in items:
                if isinstance(it, BoneLayer) and it.bones:
                    bone_layers.append(it)
                if getattr(it, "children", None):
                    _collect_bls(it.children)
        _collect_bls(self._state.doc.layers)
        if not bone_layers:
            return
        cur_f = float(self._state.current_frame)
        cur_bid = get_layer_bound_bone_at_frame(lyr, cur_f)
        cur_bname = ""
        if cur_bid:
            for bl in bone_layers:
                b = bl.get_bone(cur_bid)
                if b is not None:
                    cur_bname = b.name
                    break
        btn = QPushButton(f"Joint: {cur_bname} ▾" if cur_bname else "Attach Joint ▾")
        btn.setFixedHeight(22)
        btn.setStyleSheet("padding: 1px 8px; font-size: 11px;")
        btn.setToolTip("Grab / Attach this object to a bone joint at current frame (or Release at frame > 0 with 0px jump)")
        menu = QMenu(btn)
        if cur_bid:
            menu.addAction(
                f"Release / Detach from {cur_bname or 'Bone'} Here",
                lambda _c=False, lid=lyr.id: self._state.bind_layer_to_specific_bone(lid, None, None),
            )
            menu.addSeparator()
        for bl in bone_layers:
            if len(bone_layers) > 1:
                hdr = menu.addAction(f"— {bl.name} —")
                hdr.setEnabled(False)
            for b in bl.bones:
                act = menu.addAction(f"{b.name} ({bl.name})" if len(bone_layers) > 1 else b.name)
                act.setCheckable(True)
                act.setChecked(cur_bid == b.id)
                act.triggered.connect(
                    lambda checked, lid=lyr.id, blid=bl.id, bid=b.id: self._state.bind_layer_to_specific_bone(
                        lid, blid, bid if checked else None
                    )
                )
        btn.setMenu(menu)
        self._layout.addWidget(btn)

    def _add_bind_object_button(self, bone_layer, bone) -> None:
        if bone_layer is None or bone is None:
            return
        cur_f = float(self._state.current_frame)
        bind_obj_btn = QPushButton("Attach Object ▾")
        bind_obj_btn.setFixedHeight(22)
        bind_obj_btn.setStyleSheet("padding: 1px 8px; font-size: 11px;")
        bind_obj_btn.setToolTip("1-Click: Grab / Attach or Release an Object Layer to this selected bone at current frame")
        obj_menu = QMenu(bind_obj_btn)

        def _walk_objs(items):
            out = []
            for it in items:
                if not isinstance(it, BoneLayer):
                    out.append(it)
                if it.children:
                    out.extend(_walk_objs(it.children))
            return out

        for obj in _walk_objs(self._state.doc.layers):
            act = obj_menu.addAction(obj.name)
            act.setCheckable(True)
            act.setChecked(get_layer_bound_bone_at_frame(obj, cur_f) == bone.id)
            act.triggered.connect(
                lambda checked, oid=obj.id, blid=bone_layer.id, bid=bone.id: self._state.bind_layer_to_specific_bone(
                    oid, blid, bid if checked else None
                )
            )
        bind_obj_btn.setMenu(obj_menu)
        self._layout.addWidget(bind_obj_btn)

    def _add_bind_points_button(self) -> None:
        """Add 1-Click 'Bind Points ▾' dropdown for binding selected vector points to any bone."""
        def _collect_bone_layers(items):
            out = []
            for it in items:
                if isinstance(it, BoneLayer):
                    out.append(it)
                if getattr(it, "children", None):
                    out.extend(_collect_bone_layers(it.children))
            return out

        bone_layers = _collect_bone_layers(self._state.doc.layers)
        if not any(bl.bones for bl in bone_layers):
            return

        btn = QPushButton("Bind Points ▾")
        btn.setFixedHeight(22)
        btn.setStyleSheet("padding: 1px 8px; font-size: 11px;")
        btn.setToolTip("Select points first, then click here to bind ONLY those points to a Bone")
        menu = QMenu(btn)

        def _populate() -> None:
            menu.clear()
            sel_pts = set(getattr(self._viewport, "_selected_vector_points", set()))
            lyr = self._state.get_selected_layer()
            if not isinstance(lyr, VectorLayer) or not sel_pts:
                act = menu.addAction("Select points on Vector Layer first (G)")
                act.setEnabled(False)
                return
            hdr = menu.addAction(f"Bind {len(sel_pts)} selected point(s) to:")
            hdr.setEnabled(False)
            menu.addSeparator()
            for bl in _collect_bone_layers(self._state.doc.layers):
                for b in bl.bones:
                    menu.addAction(
                        f"{bl.name} → {b.name}",
                        lambda _c=False, lid=lyr.id, pts=sel_pts, blid=bl.id, bid=b.id: (
                            self._state.bind_point_subset_to_bone(lid, pts, blid, bid)
                        ),
                    )
            bls_now = _collect_bone_layers(self._state.doc.layers)
            used_bids = {
                bid
                for s_i, p_i in sel_pts
                if 0 <= s_i < len(lyr.paths) and 0 <= p_i < len(lyr.paths[s_i].points)
                for bid in lyr.paths[s_i].points[p_i].bone_weights.keys()
            }
            owner_bl = next((bl for bl in bls_now if any(b.id in used_bids for b in bl.bones)), bls_now[0] if bls_now else None)
            if owner_bl is not None:
                menu.addSeparator()
                menu.addAction(
                    "Unbind Selected Points",
                    lambda _c=False, lid=lyr.id, pts=sel_pts, blid=owner_bl.id: (
                        self._state.bind_point_subset_to_bone(lid, pts, blid, None)
                    ),
                )

        menu.aboutToShow.connect(_populate)
        btn.setMenu(menu)
        self._layout.addWidget(btn)

    def _add_bone_bind_panel_button(self) -> None:
        """Add '🦴 Bone Bind ▾' dropdown showing each bone, what is bound to it, and quick bind/panel actions."""
        from PySide6.QtCore import QSize
        from src.ui.modern_icons import make_studio_icon
        btn = QPushButton("Bone Bind ▾")
        btn.setIcon(make_studio_icon("bone", size=12))
        btn.setIconSize(QSize(12, 12))
        btn.setFixedHeight(22)
        from src.ui.theme import is_light_mode
        _bb_lt = is_light_mode()
        btn.setStyleSheet(
            f"QPushButton {{ padding: 1px 8px; font-size: 11px; "
            f"background-color: {'#DBEAFE' if _bb_lt else '#1e3a5f'}; "
            f"border: 1px solid {'#2563EB' if _bb_lt else '#3b82f6'}; border-radius: 0px; "
            f"color: {'#1D4ED8' if _bb_lt else '#e2e8f0'}; }}"
            "QPushButton:hover { background-color: #2563eb; color: #ffffff; }"
        )
        btn.setToolTip("មើលឆ្អឹងនីមួយៗថាមាន Object/Points ណាខ្លះជារបស់វា ឬភ្ជាប់ឆ្អឹងភ្លាមៗ")
        menu = QMenu(btn)

        def _walk_all(items):
            for it in items:
                yield it
                children = getattr(it, "children", None)
                if children:
                    yield from _walk_all(children)

        def _populate() -> None:
            menu.clear()
            all_layers = list(_walk_all(self._state.doc.layers))
            bone_layers = [lyr for lyr in all_layers if isinstance(lyr, BoneLayer)]
            sel_bone_id = self._state.selected_bone_id
            sel_pts = set(getattr(self._viewport, "_selected_vector_points", set()) or set())
            edit_id = getattr(self._viewport, "_editing_vector_layer_id", None)
            pts_layer = self._state.doc.find_layer(edit_id) if edit_id else self._state.get_selected_layer()
            has_pts = isinstance(pts_layer, VectorLayer) and bool(sel_pts)
            cur_obj = self._state.get_selected_layer()
            has_obj = cur_obj is not None and not isinstance(cur_obj, BoneLayer)

            if not any(bl.bones for bl in bone_layers):
                empty = menu.addAction("No bones in document yet")
                empty.setEnabled(False)
            else:
                for bl in bone_layers:
                    for bone in bl.bones:
                        bound_layers = [
                            lyr for lyr in all_layers
                            if not isinstance(lyr, BoneLayer) and lyr.bound_bone_id == bone.id
                        ]
                        bound_point_groups: list[tuple[VectorLayer, set[tuple[int, int]]]] = []
                        for lyr in all_layers:
                            if isinstance(lyr, VectorLayer):
                                pts = {
                                    (s_i, p_i)
                                    for s_i, path in enumerate(lyr.paths)
                                    for p_i, pt in enumerate(path.points)
                                    if pt.bone_weights.get(bone.id, 0.0) > 0.0
                                }
                                if pts:
                                    bound_point_groups.append((lyr, pts))

                        summary_parts = []
                        if bound_layers:
                            summary_parts.append(f"{len(bound_layers)} layer")
                        if bound_point_groups:
                            total_pts = sum(len(pts) for _, pts in bound_point_groups)
                            summary_parts.append(f"{total_pts} pts")
                        summary = f" [{', '.join(summary_parts)}]" if summary_parts else " [Empty]"
                        prefix = "✓ " if bone.id == sel_bone_id else ""
                        sub = menu.addMenu(f"{prefix}🦴 {bone.name} ({bl.name}){summary}")

                        sub.addAction(
                            f"Select Bone \"{bone.name}\"",
                            lambda _c=False, blid=bl.id, bid=bone.id: (
                                self._state.select_layer(blid),
                                self._state.select_bone(bid),
                            ),
                        )
                        if has_pts:
                            sub.addAction(
                                f"✓ Bind {len(sel_pts)} Selected Point(s) → {bone.name}",
                                lambda _c=False, lid=pts_layer.id, pts=set(sel_pts), blid=bl.id, bid=bone.id: (
                                    self._state.bind_point_subset_to_bone(lid, pts, blid, bid)
                                ),
                            )
                        elif has_obj:
                            sub.addAction(
                                f"✓ Bind Layer \"{cur_obj.name}\" → {bone.name}",
                                lambda _c=False, lid=cur_obj.id, blid=bl.id, bid=bone.id: (
                                    self._state.bind_layer_to_specific_bone(lid, blid, bid)
                                ),
                            )

                        if bound_layers or bound_point_groups:
                            sub.addSeparator()
                            hdr = sub.addAction("ជារបស់ឆ្អឹងនេះ (Bound):")
                            hdr.setEnabled(False)
                            for lyr in bound_layers:
                                sub.addAction(
                                    f"📦 {lyr.name} (Select Layer)",
                                    lambda _c=False, lid=lyr.id: (
                                        self._state.select_layer(lid),
                                        self._state.set_tool(ToolType.TRANSFORM),
                                    ),
                                )
                            for v_lyr, pts in bound_point_groups:
                                sub.addAction(
                                    f"📍 {v_lyr.name} — {len(pts)} pt(s) (Show Points)",
                                    lambda _c=False, lid=v_lyr.id, pset=set(pts): self._show_bound_points(lid, pset),
                                )
                                sub.addAction(
                                    f"✕ Unbind {v_lyr.name} ({len(pts)} pts)",
                                    lambda _c=False, lid=v_lyr.id, pset=set(pts), blid=bl.id: (
                                        self._state.bind_point_subset_to_bone(lid, pset, blid, None)
                                    ),
                                )

            menu.addSeparator()
            menu.addAction("🔧 Open Bone Bind Panel...", self._open_bone_bind_panel)

        menu.aboutToShow.connect(_populate)
        btn.setMenu(menu)
        self._layout.addWidget(btn)

    def _show_bound_points(self, layer_id: str, point_keys: set[tuple[int, int]]) -> None:
        self._state.select_layer(layer_id)
        self._state.set_tool(ToolType.SELECT)
        if self._viewport is not None:
            self._viewport._editing_vector_layer_id = layer_id
            self._viewport._selected_vector_points = set(point_keys)
            self._viewport._active_vector_point = next(iter(point_keys), None)
            self._viewport.update()

    def _open_bone_bind_panel(self) -> None:
        win = self.window()
        dock = getattr(win, "bone_bind_dock", None)
        if dock is not None:
            dock.show()
            dock.raise_()
        panel = getattr(win, "bone_bind_panel", None)
        if panel is not None and hasattr(panel, "_force_refresh"):
            panel._force_refresh()

    def _build_force_options(self) -> None:
        """Moho Pro Force tool options bar: Wind Settings & Gravity Settings."""
        layer = self._state.get_selected_layer()
        bl = layer if isinstance(layer, BoneLayer) else (
            self._state._find_enclosing_bone_layer(layer.id) if layer is not None else None
        )
        if bl is None:
            bl = next((l for l in self._state.doc.layers if isinstance(l, BoneLayer)), None)
        f = float(self._state.current_frame)

        def _val(name: str, default: float) -> float:
            if bl is not None and name in bl.tracks:
                return float(evaluate_track(bl.tracks[name], f))
            return default

        def _set_track(name: str, val: float) -> None:
            if bl is None or name not in bl.tracks:
                return
            own_tx = self._state.begin_undo_transaction("Edit Force Setting")
            trk = bl.tracks[name]
            fr = int(self._state.current_frame)
            if fr == 0:
                trk.default_value = float(val)
            else:
                if all(kf.frame != 0 for kf in trk.keyframes):
                    trk.keyframes.append(Keyframe(frame=0, value=float(trk.default_value)))
                existing = next((kf for kf in trk.keyframes if kf.frame == fr), None)
                if existing is not None:
                    existing.value = float(val)
                else:
                    trk.keyframes.append(Keyframe(frame=fr, value=float(val)))
                trk.keyframes.sort(key=lambda k: k.frame)
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.document_changed.emit()
            self._state.scene_dirty.emit()

        def _add_spin(label_txt: str, track_name: str, default: float, lo: float, hi: float, suffix: str = "", dec: int = 1, width: int = 62) -> None:
            from src.ui.theme import is_light_mode
            lbl = QLabel(label_txt)
            lbl.setStyleSheet(f"color: {'#334155' if is_light_mode() else '#B8BFC9'}; font-size: 11px;")
            self._layout.addWidget(lbl)
            sp = QDoubleSpinBox()
            sp.setRange(lo, hi)
            sp.setDecimals(dec)
            if suffix:
                sp.setSuffix(suffix)
            sp.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            sp.setStyleSheet(
                "QDoubleSpinBox { padding: 1px 5px; font-size: 11px; }"
                "QDoubleSpinBox::up-button, QDoubleSpinBox::down-button { width: 0px; border: none; }"
            )
            if sp.lineEdit() is not None:
                sp.lineEdit().setStyleSheet("border: none; padding: 0px; margin: 0px; background: transparent; font-size: 11px;")
            sp.setFixedSize(width, 22)
            sp.blockSignals(True)
            sp.setValue(_val(track_name, default))
            sp.blockSignals(False)
            sp.valueChanged.connect(lambda v, tn=track_name: _set_track(tn, float(v)))
            self._layout.addWidget(sp)
            self._layout.addSpacing(4)

        force_on = bool(getattr(bl, "force_enabled", False)) if bl is not None else False
        on_btn = QPushButton("Force: ON" if force_on else "Force: OFF")
        on_btn.setCheckable(True)
        on_btn.setChecked(force_on)
        on_btn.setFixedHeight(22)
        on_btn.setToolTip("Turn Wind & Gravity Force On/Off for this Bone Layer (Default: OFF)")
        on_btn.setStyleSheet(
            "QPushButton { padding: 1px 8px; font-size: 11px; font-weight: 600; }"
            "QPushButton:checked { background: #0284C7; color: #FFFFFF; border: 1px solid #38BDF8; }"
        )

        def _toggle_force(checked: bool) -> None:
            if bl is not None:
                own_tx = self._state.begin_undo_transaction("Toggle Force")
                bl.force_enabled = bool(checked)
                if own_tx:
                    self._state.commit_undo_transaction()
                on_btn.setText("Force: ON" if checked else "Force: OFF")
                self._state.document_changed.emit()
                self._state.scene_dirty.emit()

        on_btn.toggled.connect(_toggle_force)
        self._layout.addWidget(on_btn)
        self._layout.addWidget(self._lbl("|"))

        from src.ui.theme import is_light_mode
        _lt_force = is_light_mode()
        wind_lbl = QLabel("Wind:")
        wind_lbl.setStyleSheet(f"color: {'#0369A1' if _lt_force else '#38BDF8'}; font-weight: 600; font-size: 11px;")
        self._layout.addWidget(wind_lbl)
        _add_spin("Direction:", "wind_direction", 0.0, -360.0, 360.0, "°", 1)
        _add_spin("Strength:", "wind_strength", 0.0, 0.0, 200.0, "", 1)
        _add_spin("Turbulent amp:", "wind_turbulent_amp", 40.0, 0.0, 200.0, "", 1)
        _add_spin("Turbulent freq:", "wind_turbulent_freq", 20.0, 0.0, 200.0, "", 1)

        self._layout.addWidget(self._lbl("|"))
        grav_lbl = QLabel("Gravity:")
        grav_lbl.setStyleSheet(f"color: {'#B45309' if _lt_force else '#FBBF24'}; font-weight: 600; font-size: 11px;")
        self._layout.addWidget(grav_lbl)
        _add_spin("Strength:", "gravity_strength", 0.0, 0.0, 500.0, "%", 0)
        _add_spin("Direction:", "gravity_direction", 270.0, -360.0, 360.0, "°", 1)

        def _reset_force() -> None:
            own_tx = self._state.begin_undo_transaction("Reset Force")
            if bl is not None:
                bl.force_enabled = False
            _set_track("wind_strength", 0.0)
            _set_track("gravity_strength", 0.0)
            if own_tx:
                self._state.commit_undo_transaction()
            self.rebuild()

        self._layout.addWidget(self._btn("Off (0)", _reset_force))

    def _build_wind_field_options(self) -> None:
        """Dedicated ToolOptionsBar for WindLayer (Wind Field / ខ្យល់)."""
        lyr = self._state.get_selected_layer()
        if not isinstance(lyr, WindLayer):
            lyr = next((l for l in self._state.doc.layers if isinstance(l, WindLayer)), None)
        if not isinstance(lyr, WindLayer):
            self.setFixedHeight(30)
            self._layout.addWidget(self._btn("+ New Wind", lambda: (self._state.add_wind_layer(), self.rebuild())))
            self._layout.addWidget(self._lbl("Click/drag on Stage to place a Wind Layer!"))
            return

        fr = int(self._state.current_frame)

        def _val(prop: str, default: float) -> float:
            tr = lyr.tracks.get(prop)
            if tr is not None and tr.keyframes:
                return float(evaluate_track(tr, float(fr)))
            return float(getattr(lyr, prop, default))

        def _set_prop(prop: str, val: float) -> None:
            own_tx = self._state.begin_undo_transaction("Edit Wind Field")
            setattr(lyr, prop, float(val))
            tr = lyr.tracks.get(prop)
            if tr is None:
                tr = KeyframeTrack(prop, float(val))
                lyr.tracks[prop] = tr
            if fr == 0:
                tr.default_value = float(val)
            else:
                if all(k.frame != 0 for k in tr.keyframes):
                    tr.keyframes.append(Keyframe(frame=0, value=float(tr.default_value)))
                kf = next((k for k in tr.keyframes if k.frame == fr), None)
                if kf is not None:
                    kf.value = float(val)
                else:
                    tr.keyframes.append(Keyframe(frame=fr, value=float(val)))
                tr.keyframes.sort(key=lambda k: k.frame)
            if own_tx:
                self._state.commit_undo_transaction()
            if self._viewport is not None:
                self._viewport._scene_rev += 1
            self._state.scene_dirty.emit()

        wrap = QWidget()
        v = QVBoxLayout(wrap)
        v.setContentsMargins(0, 1, 0, 1)
        v.setSpacing(4)
        r1 = QHBoxLayout()
        r1.setContentsMargins(0, 0, 0, 0)
        r1.setSpacing(6)
        r2 = QHBoxLayout()
        r2.setContentsMargins(0, 0, 0, 0)
        r2.setSpacing(6)
        v.addLayout(r1)
        v.addLayout(r2)
        self._layout.addWidget(wrap)

        r1.addWidget(self._btn("+ New Wind", lambda: (self._state.add_wind_layer(), self.rebuild())))
        r1.addSpacing(4)

        r1.addWidget(self._lbl("Flow:"))
        pat_cb = QComboBox()
        pat_cb.setFixedHeight(22)
        pat_cb.setMinimumWidth(148)
        pat_cb.setToolTip("Wind Flow Pattern (លំហូរខ្យល់)")
        for pid, plbl in [
            ("flow", "Flow Lines (ខ្សែខ្យល់)"),
            ("arrows", "Wind Arrows (ព្រួញខ្យល់)"),
            ("circular", "Circular Flow (វិលជារង្វង់)"),
            ("up_down", "Up & Down (ឡើងលើ-ចុះក្រោម)"),
            ("wave_curve", "Wave & Curve (រលក-ខ្សែកោង)"),
        ]:
            pat_cb.addItem(plbl, pid)
        cur_pat = str(getattr(lyr, "wind_pattern", "flow") or "flow")
        p_idx = pat_cb.findData(cur_pat)
        if p_idx >= 0:
            pat_cb.setCurrentIndex(p_idx)

        def _pick_pattern(idx: int) -> None:
            own_tx = self._state.begin_undo_transaction("Change Wind Pattern")
            setattr(lyr, "wind_pattern", str(pat_cb.itemData(idx) or "flow"))
            if own_tx:
                self._state.commit_undo_transaction()
            if self._viewport is not None:
                self._viewport._scene_rev += 1
            self._state.scene_dirty.emit()

        pat_cb.currentIndexChanged.connect(_pick_pattern)
        r1.addWidget(pat_cb)
        r1.addSpacing(6)

        def _sp(
            target_row: QHBoxLayout,
            lbl_txt: str,
            prop: str,
            lo: float,
            hi: float,
            suffix: str = "",
            dec: int = 1,
            width: int = 64,
            tip: str = "",
            default: float = 0.0,
        ) -> None:
            lbl = self._lbl(lbl_txt)
            if tip:
                lbl.setToolTip(tip)
            target_row.addWidget(lbl)
            sp = QDoubleSpinBox()
            sp.setRange(lo, hi)
            sp.setDecimals(dec)
            if suffix:
                sp.setSuffix(suffix)
            if tip:
                sp.setToolTip(tip)
            sp.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            sp.setStyleSheet(
                "QDoubleSpinBox { padding: 1px 6px; font-size: 11px; }"
                "QDoubleSpinBox::up-button, QDoubleSpinBox::down-button { width: 0px; border: none; }"
            )
            if sp.lineEdit() is not None:
                sp.lineEdit().setStyleSheet("border: none; padding: 0px; margin: 0px; background: transparent; font-size: 11px;")
            sp.setFixedSize(width, 22)
            sp.blockSignals(True)
            sp.setValue(_val(prop, default))
            sp.blockSignals(False)
            sp.valueChanged.connect(lambda v, p=prop: _set_prop(p, int(round(v)) if prop == "stream_count" else float(v)))
            target_row.addWidget(sp)
            target_row.addSpacing(6)

        _sp(r1, "Dir:", "wind_angle", -360.0, 360.0, "°", 1, width=64, tip="Wind Direction (ទិសខ្យល់)")
        _sp(r1, "Str:", "wind_strength", 0.0, 200.0, "", 1, width=58, tip="Wind Strength (កម្លាំងខ្យល់)", default=65.0)
        _sp(r1, "Rad:", "wind_radius", 24.0, 2000.0, "px", 0, width=70, tip="Wind Zone Radius", default=280.0)

        glob_chk = QCheckBox("Global")
        glob_chk.setChecked(bool(lyr.global_wind))
        glob_chk.setToolTip("Blow across entire scene (when unchecked, affects only layers inside this Wind folder)")
        glob_chk.toggled.connect(lambda c: (setattr(lyr, "global_wind", bool(c)), self._state.scene_dirty.emit()))
        r1.addWidget(glob_chk)
        r1.addSpacing(4)

        fx_chk = QCheckBox("Show FX")
        fx_chk.setChecked(bool(lyr.show_wind_fx))
        fx_chk.setToolTip("Show/Hide animated airflow lines")
        fx_chk.toggled.connect(lambda c: (setattr(lyr, "show_wind_fx", bool(c)), self._state.scene_dirty.emit()))
        r1.addWidget(fx_chk)
        r1.addStretch()

        _sp(r2, "Lines:", "stream_count", 1.0, 40.0, "", 0, width=52, tip="Number of wind lines (ចំនួនខ្សែខ្យល់)", default=8.0)
        _sp(r2, "Curve:", "wind_curve", 0.0, 100.0, "%", 0, width=60, tip="Curvature of wind lines (ខ្សែកោងនៃខ្យល់)", default=35.0)
        _sp(r2, "Rand:", "wind_random", 0.0, 100.0, "%", 0, width=60, tip="Randomness of wind lines & gusts (Random)", default=0.0)
        _sp(r2, "Turb:", "turbulence", 0.0, 100.0, "%", 0, width=60, tip="Gust turbulence (ភាពរំញ័រខ្យល់)", default=35.0)
        _sp(r2, "Freq:", "frequency", 1.0, 100.0, "", 0, width=54, tip="Wave speed (ល្បឿនរលកខ្យល់)", default=18.0)
        r2.addWidget(self._lbl("|"))
        r2.addSpacing(4)

        for lbl, st_v, tu_v in (("Breeze", 35.0, 25.0), ("Gust", 95.0, 50.0), ("Storm", 165.0, 80.0)):
            r2.addWidget(self._btn(lbl, lambda s=st_v, t=tu_v: (_set_prop("wind_strength", s), _set_prop("turbulence", t), self.rebuild())))
        r2.addStretch()

    def _build_bind_points_tool_options(self) -> None:
        """Moho-style Bind Points (I) options bar: Select Bone, Bind/Un-Bind, Show Bound, Bound Items ▾, Unbind Bone."""
        def _walk_layers(items):
            for it in items:
                yield it
                ch = getattr(it, "children", None)
                if ch:
                    yield from _walk_layers(ch)

        all_layers = list(_walk_layers(self._state.doc.layers))
        bone_layers = [l for l in all_layers if isinstance(l, BoneLayer)]
        sel_bid = self._state.selected_bone_id
        sel_bone_name = None
        for bl in bone_layers:
            for b in bl.bones:
                if b.id == sel_bid:
                    sel_bone_name = b.name
                    break

        from PySide6.QtCore import QSize
        from src.ui.modern_icons import make_studio_icon
        bone_btn = QPushButton(f"{sel_bone_name} ▾" if sel_bone_name else "Select Bone ▾")
        bone_btn.setIcon(make_studio_icon("bone", size=12))
        bone_btn.setIconSize(QSize(12, 12))
        bone_btn.setFixedHeight(22)
        bone_btn.setStyleSheet("padding: 1px 8px; font-size: 11px;")
        bone_menu = QMenu(bone_btn)
        self._bind_bone_btn = bone_btn

        def _populate_bones() -> None:
            bone_menu.clear()
            cur_bid = self._state.selected_bone_id
            if not any(bl.bones for bl in bone_layers):
                a = bone_menu.addAction("No bones in document")
                a.setEnabled(False)
                return
            for bl in bone_layers:
                for b in bl.bones:
                    act = bone_menu.addAction(f"{b.name} ({bl.name})")
                    act.setCheckable(True)
                    act.setChecked(b.id == cur_bid)
                    act.triggered.connect(
                        lambda _c=False, blid=bl.id, bid=b.id: self._pick_bone_for_bind_points(blid, bid)
                    )

        bone_menu.aboutToShow.connect(_populate_bones)
        bone_btn.setMenu(bone_menu)
        self._layout.addWidget(bone_btn)

        from src.ui.theme import is_light_mode
        _bl = is_light_mode()
        target_lbl = QLabel("No target")
        target_lbl.setStyleSheet(
            f"padding: 1px 6px; font-size: 11px; color: {'#475569' if _bl else '#94a3b8'}; "
            f"background: {'#E2E8F0' if _bl else '#1e293b'}; border-radius: 0px;"
        )
        self._layout.addWidget(target_lbl)
        self._bind_target_lbl = target_lbl

        bind_btn = QPushButton("Bind Points")
        bind_btn.setFixedHeight(22)
        bind_btn.setStyleSheet(
            "QPushButton { padding: 1px 10px; font-size: 11px; background-color: #2563eb; "
            "color: #ffffff; font-weight: bold; border-radius: 0px; }"
            "QPushButton:hover { background-color: #1d4ed8; }"
            f"QPushButton:disabled {{ background-color: {'#E2E8F0' if _bl else '#334155'}; "
            f"color: {'#94A3B8' if _bl else '#64748b'}; border: 1px solid {'#CBD5E1' if _bl else '#475569'}; }}"
        )
        bind_btn.setToolTip("ភ្ជាប់ Points ដែលបានរើសទៅឆ្អឹង (Space)")
        bind_btn.clicked.connect(lambda: self._bind_points_tool_action(bind=True))
        self._layout.addWidget(bind_btn)
        self._bind_pts_btn = bind_btn

        unbind_btn = QPushButton("Un-Bind Points")
        unbind_btn.setFixedHeight(22)
        unbind_btn.setStyleSheet(
            "QPushButton { padding: 1px 8px; font-size: 11px; }"
            "QPushButton:disabled { color: #64748b; }"
        )
        unbind_btn.setToolTip("ដកការភ្ជាប់ Points ដែលបានរើស")
        unbind_btn.clicked.connect(lambda: self._bind_points_tool_action(bind=False))
        self._layout.addWidget(unbind_btn)
        self._unbind_pts_btn = unbind_btn
        self._sync_bind_points_buttons()

        show_bound_cb = QCheckBox("Show Bound")
        show_bound_cb.setChecked(bool(getattr(self._viewport, "_show_bound_overlay", True)))
        show_bound_cb.setToolTip("បង្ហាញ Points ឬ Object ដែលបានភ្ជាប់លើ Canvas")
        show_bound_cb.toggled.connect(self._toggle_show_bound_overlay)
        self._layout.addWidget(show_bound_cb)

        lasso_cb = QCheckBox("Lasso (Ctrl)")
        lasso_cb.setChecked(bool(getattr(self._viewport, "_lasso_mode", False)))
        lasso_cb.setToolTip("គូរវង់ជុំវិញ Points ដូចប៊ិច (ឬសង្កត់ Ctrl + អូស)")
        lasso_cb.toggled.connect(lambda c: setattr(self._viewport, "_lasso_mode", c) if self._viewport else None)
        self._layout.addWidget(lasso_cb)

        bound_btn = QPushButton("Bound Items ▾")
        bound_btn.setFixedHeight(22)
        bound_btn.setStyleSheet("padding: 1px 8px; font-size: 11px;")
        bound_btn.setToolTip("មើល Points ឬ Object ដែលបានភ្ជាប់ ហើយអាចចុច Show ឬ Unbind បានភ្លាម")
        bound_menu = QMenu(bound_btn)

        def _populate_bound() -> None:
            bound_menu.clear()
            cur_layers = list(_walk_layers(self._state.doc.layers))
            cur_bls = [l for l in cur_layers if isinstance(l, BoneLayer)]
            cur_bid = self._state.selected_bone_id
            target_bones = []
            for bl in cur_bls:
                for b in bl.bones:
                    if cur_bid is None or b.id == cur_bid:
                        target_bones.append((bl, b))
            if not target_bones:
                a = bound_menu.addAction("Select a bone first")
                a.setEnabled(False)
                return
            any_item = False
            for bl, b in target_bones:
                hdr = bound_menu.addAction(f"🦴 {b.name} ({bl.name})")
                hdr.setEnabled(False)
                for lyr in cur_layers:
                    if isinstance(lyr, BoneLayer):
                        continue
                    if get_layer_bound_bone_at_frame(lyr, float(self._state.current_frame)) == b.id:
                        any_item = True
                        bound_menu.addAction(
                            f"  📦 {lyr.name} (Whole Layer) — Click to Unbind",
                            lambda _c=False, lid=lyr.id, blid=bl.id: self._state.bind_layer_to_specific_bone(lid, blid, None),
                        )
                    if isinstance(lyr, VectorLayer):
                        pts = {
                            (s_i, p_i)
                            for s_i, path in enumerate(lyr.paths)
                            for p_i, pt in enumerate(path.points)
                            if pt.bone_weights.get(b.id, 0.0) > 0.0
                        }
                        if pts:
                            any_item = True
                            bound_menu.addAction(
                                f"  📍 {lyr.name} — {len(pts)} pt(s) (Show on Canvas)",
                                lambda _c=False, lid=lyr.id, pset=set(pts): self._show_bound_points(lid, pset),
                            )
                            bound_menu.addAction(
                                f"  ✕ Unbind {len(pts)} pt(s) from {lyr.name}",
                                lambda _c=False, lid=lyr.id, pset=set(pts), blid=bl.id: self._state.bind_point_subset_to_bone(lid, pset, blid, None),
                            )
                bound_menu.addSeparator()
            if not any_item:
                empty = bound_menu.addAction("មិនទាន់មាន Object ឬ Points ភ្ជាប់ទេ")
                empty.setEnabled(False)

        bound_menu.aboutToShow.connect(_populate_bound)
        bound_btn.setMenu(bound_menu)
        self._layout.addWidget(bound_btn)

        _ub_fg = "#B91C1C" if _bl else "#FCA5A5"
        unbind_bone_btn = QPushButton("Unbind Bone")
        unbind_bone_btn.setIcon(make_studio_icon("close", color=_ub_fg, size=11))
        unbind_bone_btn.setIconSize(QSize(11, 11))
        unbind_bone_btn.setFixedHeight(22)
        unbind_bone_btn.setStyleSheet(
            f"QPushButton {{ padding: 1px 8px; font-size: 11px; color: {_ub_fg}; }}"
            f"QPushButton:hover {{ background-color: {'#DC2626' if _bl else '#7f1d1d'}; color: #ffffff; }}"
        )
        unbind_bone_btn.setToolTip("ដកការភ្ជាប់ Objects និង Points ទាំងអស់ចេញពីឆ្អឹងដែលកំពុងរើស")
        unbind_bone_btn.clicked.connect(self._unbind_active_bone_all)
        self._layout.addWidget(unbind_bone_btn)

    def _toggle_show_bound_overlay(self, checked: bool) -> None:
        if self._viewport is not None:
            self._viewport._show_bound_overlay = checked
            self._viewport.update()

    def _unbind_active_bone_all(self) -> None:
        bid = self._state.selected_bone_id
        if not bid:
            return
        def _walk(items):
            for it in items:
                yield it
                ch = getattr(it, "children", None)
                if ch:
                    yield from _walk(ch)
        all_layers = list(_walk(self._state.doc.layers))
        bone_layers = [l for l in all_layers if isinstance(l, BoneLayer)]
        bl_id = bone_layers[0].id if bone_layers else None
        for bl in bone_layers:
            if any(b.id == bid for b in bl.bones):
                bl_id = bl.id
                break
        if not bl_id:
            return
        for lyr in all_layers:
            if isinstance(lyr, BoneLayer):
                continue
            if lyr.bound_bone_id == bid:
                self._state.bind_layer_to_specific_bone(lyr.id, bl_id, None)
            if isinstance(lyr, VectorLayer):
                pts = {
                    (s_i, p_i)
                    for s_i, path in enumerate(lyr.paths)
                    for p_i, pt in enumerate(path.points)
                    if pt.bone_weights.get(bid, 0.0) > 0.0
                }
                if pts:
                    self._state.bind_point_subset_to_bone(lyr.id, pts, bl_id, None)
        if self._viewport is not None:
            self._viewport.update()

    def _pick_bone_for_bind_points(self, bone_layer_id: str, bone_id: str) -> None:
        self._state.select_bone(bone_id)
        if self._viewport is not None:
            vlayer = self._viewport._get_editable_vector_layer()
            if isinstance(vlayer, VectorLayer):
                pts = {
                    (s_i, p_i)
                    for s_i, path in enumerate(vlayer.paths)
                    for p_i, pt in enumerate(path.points)
                    if pt.bone_weights.get(bone_id, 0.0) > 0.0
                }
                self._viewport._selected_vector_points = pts
                self._viewport._active_vector_point = next(iter(pts), None)
            self._viewport.update()

    def _sync_bind_points_buttons(self) -> None:
        if self._state.active_tool != ToolType.BIND_POINTS:
            return
        bind_btn = self._bind_pts_btn
        unbind_btn = self._unbind_pts_btn
        if bind_btn is None or unbind_btn is None or self._viewport is None:
            return
        try:
            _ = bind_btn.isVisible()
        except RuntimeError:
            self._bind_pts_btn = None
            self._unbind_pts_btn = None
            return

        sel_bid = self._state.selected_bone_id or (self._state.selected_bone_ids[0] if self._state.selected_bone_ids else None)
        bone_btn = self._bind_bone_btn
        if bone_btn is not None:
            bname = None
            if sel_bid:
                for lyr in self._state.doc.layers:
                    if isinstance(lyr, BoneLayer):
                        b = lyr.get_bone(sel_bid)
                        if b is not None:
                            bname = b.name
                            break
            bone_btn.setText(f"{bname} ▾" if bname else "Select Bone ▾")

        sel_pts = set(getattr(self._viewport, "_selected_vector_points", set()) or set())
        vlayer = self._viewport._get_editable_vector_layer()
        pts_objs = []
        if isinstance(vlayer, VectorLayer) and sel_pts:
            for s_i, p_i in sel_pts:
                if 0 <= s_i < len(vlayer.paths) and 0 <= p_i < len(vlayer.paths[s_i].points):
                    pts_objs.append(vlayer.paths[s_i].points[p_i])

        sel_pins = set(getattr(self._viewport, "_selected_bind_pin_ids", set()) or set())
        pin_owner = self._viewport._get_puppet_target_layer(ensure_mesh=False) if sel_pins else None
        pin_pm = getattr(pin_owner, "puppet_mesh", None) if pin_owner is not None else None
        pin_objs = [p for p in getattr(pin_pm, "pins", []) if p.id in sel_pins] if pin_pm is not None else []

        has_pts = bool(pts_objs)
        has_pins = bool(pin_objs)
        obj_layers = self._state.get_selected_object_layers()
        target_lbl = self._bind_target_lbl
        from src.ui.theme import is_light_mode
        _bl = is_light_mode()
        _info_css = (
            f"padding: 1px 6px; font-size: 11px; color: {'#1D4ED8' if _bl else '#bae6fd'}; "
            f"background: {'#DBEAFE' if _bl else '#0c4a6e'}; border-radius: 0px;"
        )
        _warn_css = (
            f"padding: 1px 6px; font-size: 11px; color: {'#92400E' if _bl else '#fde68a'}; "
            f"background: {'#FEF3C7' if _bl else '#1e293b'}; border-radius: 0px;"
        )
        _idle_css = (
            f"padding: 1px 6px; font-size: 11px; color: {'#475569' if _bl else '#94a3b8'}; "
            f"background: {'#E2E8F0' if _bl else '#1e293b'}; border-radius: 0px;"
        )
        if target_lbl is not None:
            if has_pts:
                target_lbl.setText(f"{len(pts_objs)} pts ({vlayer.name})")
                target_lbl.setStyleSheet(_info_css)
            elif has_pins and pin_owner is not None:
                target_lbl.setText(f"{len(pin_objs)} Pins ({pin_owner.name})")
                target_lbl.setStyleSheet(_info_css)
            elif len(obj_layers) > 1:
                target_lbl.setText(f"{len(obj_layers)} Layers")
                target_lbl.setStyleSheet(_info_css)
            elif isinstance(vlayer, VectorLayer) and getattr(vlayer, "mesh_enabled", False):
                target_lbl.setText(f"Select Points ({vlayer.name})")
                target_lbl.setStyleSheet(_warn_css)
            elif obj_layers:
                target_lbl.setText(f"{obj_layers[0].name}")
                target_lbl.setStyleSheet(_info_css)
            else:
                target_lbl.setText("Select Layer/Points")
                target_lbl.setStyleSheet(_idle_css)

        _bound_style = (
            f"QPushButton:disabled {{ padding: 1px 10px; font-size: 11px; font-weight: bold; border-radius: 0px; "
            f"background-color: {'#DCFCE7' if _bl else '#0f291e'}; color: {'#166534' if _bl else '#34d399'}; "
            f"border: 1px solid {'#16A34A' if _bl else '#10b981'}; }}"
        )
        _normal_style = (
            "QPushButton { padding: 1px 10px; font-size: 11px; background-color: #2563eb; "
            "color: #ffffff; font-weight: bold; border-radius: 0px; }"
            "QPushButton:hover { background-color: #1d4ed8; }"
            f"QPushButton:disabled {{ background-color: {'#E2E8F0' if _bl else '#334155'}; "
            f"color: {'#94A3B8' if _bl else '#64748b'}; border: 1px solid {'#CBD5E1' if _bl else '#475569'}; }}"
        )
        if has_pts:
            all_bound_to_sel = bool(sel_bid and all(pt.bone_weights.get(sel_bid, 0.0) > 0.0 for pt in pts_objs))
            any_bound = any(pt.bone_weights for pt in pts_objs)
            if all_bound_to_sel:
                bind_btn.setText("✓ Bound")
                bind_btn.setStyleSheet(_bound_style)
                bind_btn.setEnabled(False)
                bind_btn.setToolTip("Points ទាំងនេះបានភ្ជាប់រួចហើយ")
            else:
                bind_btn.setText("Bind Points")
                bind_btn.setStyleSheet(_normal_style)
                bind_btn.setEnabled(bool(sel_bid))
                bind_btn.setToolTip("ភ្ជាប់ Points ដែលបានរើសទៅឆ្អឹង (Space)")
            unbind_btn.setText("Un-Bind Points")
            unbind_btn.setEnabled(any_bound)
        elif has_pins:
            all_pins_bound = bool(sel_bid and all(getattr(p, "bound_bone_id", None) == sel_bid for p in pin_objs))
            any_pin_bound = any(getattr(p, "bound_bone_id", None) for p in pin_objs)
            if all_pins_bound:
                bind_btn.setText("✓ Bound")
                bind_btn.setStyleSheet(_bound_style)
                bind_btn.setEnabled(False)
                bind_btn.setToolTip("Pins ទាំងនេះបានភ្ជាប់រួចហើយ")
            else:
                bind_btn.setText("Bind Pins")
                bind_btn.setStyleSheet(_normal_style)
                bind_btn.setEnabled(bool(sel_bid))
                bind_btn.setToolTip("ភ្ជាប់ Puppet Pins ដែលបានរើសទៅឆ្អឹង (Space)")
            unbind_btn.setText("Un-Bind Pins")
            unbind_btn.setEnabled(any_pin_bound)
        elif isinstance(vlayer, VectorLayer) and getattr(vlayer, "mesh_enabled", False):
            any_mesh_bound = any(pt.bone_weights for vp in vlayer.paths for pt in vp.points) or bool(vlayer.bound_bone_id)
            bind_btn.setText("Bind Points")
            bind_btn.setStyleSheet(_normal_style)
            bind_btn.setEnabled(False)
            bind_btn.setToolTip("អូសរើសចំណុច (Points) លើក្រឡាសំណាញ់ជាមុនសិន រួចចុច Bind Points (Space)")
            unbind_btn.setText("Un-Bind Points")
            unbind_btn.setEnabled(any_mesh_bound)
        elif obj_layers:
            all_bound_to_sel = bool(sel_bid and all(o.bound_bone_id == sel_bid for o in obj_layers))
            any_bound = any(o.bound_bone_id is not None for o in obj_layers)
            if all_bound_to_sel:
                bind_btn.setText("✓ Bound")
                bind_btn.setStyleSheet(_bound_style)
                bind_btn.setEnabled(False)
                bind_btn.setToolTip("Layer/Object ទាំងនេះបានភ្ជាប់រួចហើយ")
            else:
                bind_btn.setText("Bind Layer" if len(obj_layers) == 1 else f"Bind {len(obj_layers)} Layers")
                bind_btn.setStyleSheet(_normal_style)
                bind_btn.setEnabled(bool(sel_bid))
                bind_btn.setToolTip("ភ្ជាប់ Image / Object Layer ដែលបានរើសទៅឆ្អឹង (Space)")
            unbind_btn.setText("Un-Bind Layer")
            unbind_btn.setEnabled(any_bound)
        else:
            bind_btn.setText("Bind Points")
            bind_btn.setStyleSheet(_normal_style)
            bind_btn.setEnabled(False)
            unbind_btn.setText("Un-Bind Points")
            unbind_btn.setEnabled(False)

    def _bind_points_tool_action(self, bind: bool = True) -> None:
        if self._viewport is None:
            return
        if bind:
            self._viewport._bind_selected_points_action()
        else:
            self._viewport._unbind_selected_points_action()
        self._sync_bind_points_buttons()

    def _build_bone_tool_options(self) -> None:
        """Build Moho-style Bone tool options: Select Bone, Position X/Y/Length, Scale, Angle, Show path, Flip H/V."""
        bone_layer = self._active_bone_layer()
        self._layout.addWidget(self._make_bone_selector(bone_layer))

        bone = bone_layer.get_bone(self._state.selected_bone_id) if (bone_layer is not None and self._state.selected_bone_id) else None
        if bone_layer is not None and bone is not None:
            frame = float(self._state.current_frame)
            tx = bone_layer.bone_tracks.get(f"{bone.id}:x")
            ty = bone_layer.bone_tracks.get(f"{bone.id}:y")
            ta = bone_layer.bone_tracks.get(f"{bone.id}:angle")
            tl = bone_layer.bone_tracks.get(f"{bone.id}:length")
            bx = float(evaluate_track(tx, frame)) if tx else bone.position.x
            by = float(evaluate_track(ty, frame)) if ty else bone.position.y
            bangle = float(evaluate_track(ta, frame)) if ta else bone.angle
            blen = max(3.0, float(evaluate_track(tl, frame)) if tl else bone.length)
            rest_len = max(1.0, bone.rest_length if bone.rest_length else bone.length)
            bscale = blen / rest_len

            self._layout.addWidget(self._lbl("Angle:"))
            sp_bang = self._num_spin(bangle, -3600, 3600, 1.0, lambda v, bl=bone_layer, bid=bone.id: self._state.set_bone_angle(bl, bid, v))
            sp_bang.setSuffix("°")
            self._layout.addWidget(sp_bang)
            self._layout.addWidget(self._btn("Reset", lambda _=False, bl=bone_layer, b=bone: self._state.set_bone_angle(bl, b.id, b.angle)))

            self._layout.addWidget(self._lbl("Position  X:"))
            sp_bx = self._num_spin(bx, -9999, 9999, 1.0, lambda v, bl=bone_layer, bid=bone.id, cy=by: self._state.set_bone_position(bl, bid, v, cy))
            self._layout.addWidget(sp_bx)
            self._layout.addWidget(self._lbl("Y:"))
            sp_by = self._num_spin(by, -9999, 9999, 1.0, lambda v, bl=bone_layer, bid=bone.id, cx=bx: self._state.set_bone_position(bl, bid, cx, v))
            self._layout.addWidget(sp_by)
            self._layout.addWidget(self._lbl("Length:"))
            sp_blen = self._num_spin(blen, 3.0, 2000.0, 2.0, lambda v, bl=bone_layer, bid=bone.id: self._state.set_bone_length(bl, bid, v))
            self._layout.addWidget(sp_blen)
            self._layout.addWidget(self._btn("Reset", lambda _=False, bl=bone_layer, b=bone: (
                self._state.set_bone_position(bl, b.id, b.position.x if self._state.current_frame > 0 else 0.0, b.position.y if self._state.current_frame > 0 else 0.0),
                self._state.set_bone_length(bl, b.id, b.rest_length or b.length),
            )))

            self._layout.addWidget(self._lbl("Scale:"))
            sp_bscale = self._num_spin(bscale, 0.1, 10.0, 0.05, lambda v, bl=bone_layer, bid=bone.id, rl=rest_len: self._state.set_bone_length(bl, bid, rl * v))
            self._layout.addWidget(sp_bscale)
            self._layout.addWidget(self._btn("Reset", lambda _=False, bl=bone_layer, bid=bone.id, rl=rest_len: self._state.set_bone_length(bl, bid, rl)))

            self._tf_spins = {
                "mode": "bone",
                "layer_id": bone_layer.id,
                "bone_id": bone.id,
                "x": sp_bx,
                "y": sp_by,
                "len": sp_blen,
                "scale": sp_bscale,
                "ang": sp_bang,
            }

            show_path = QCheckBox("Show path")
            show_path.setChecked(self._state.show_motion_path)
            show_path.toggled.connect(lambda c: (setattr(self._state, "show_motion_path", c), self._state.scene_dirty.emit()))
            self._layout.addWidget(show_path)

            self._layout.addWidget(self._icon_btn("flip_h", "Flip Bone Horizontally", lambda _=False, bl=bone_layer, bid=bone.id, a=bangle, px=bx, py=by: (
                self._state.set_bone_angle(bl, bid, 180.0 - a),
                self._state.set_bone_position(bl, bid, -px, py),
            )))
            self._layout.addWidget(self._icon_btn("flip_v", "Flip Bone Vertically", lambda _=False, bl=bone_layer, bid=bone.id, a=bangle, px=bx, py=by: (
                self._state.set_bone_angle(bl, bid, -a),
                self._state.set_bone_position(bl, bid, px, -py),
            )))

        show_b = QCheckBox("Show Bones")
        show_b.setChecked(self._state.show_bones)
        show_b.toggled.connect(lambda c: (setattr(self._state, "show_bones", c), self._state.scene_dirty.emit()))
        self._layout.addWidget(show_b)

        auto_bind = QCheckBox("Auto Bind Object")
        auto_bind.setChecked(bool(getattr(self._state, "auto_bind_on_add_bone", True)))
        auto_bind.setToolTip("Automatically bind the object/shape under a newly drawn bone")
        auto_bind.toggled.connect(lambda c: setattr(self._state, "auto_bind_on_add_bone", bool(c)))
        self._layout.addWidget(auto_bind)
        self._layout.addWidget(self._btn("Auto Flexi-Bind", self._state.auto_bind_selected_layer))
        self._add_bind_object_button(bone_layer, bone)
        flip_ik_btn = self._icon_btn("flip_x", "1-Click Flip IK Knee / Elbow Bend Direction (Left ↔ Right)", self._state.flip_selected_bone_ik_bend)
        flip_ik_btn.setText(" Flip")
        flip_ik_btn.setFixedWidth(56)
        self._layout.addWidget(flip_ik_btn)
        self._layout.addWidget(self._btn("Smart Dial", self._state.make_smart_bone_dial))
