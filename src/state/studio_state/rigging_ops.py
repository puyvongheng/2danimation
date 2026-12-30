"""Bone hierarchy, IK, layer/point binding, smart-bone actions & joints."""
from __future__ import annotations

import copy

from src.core.interpolation.evaluator import evaluate_layer_transform
from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import BoneLayer
from src.core.model.layers import ImageLayer
from src.core.model.layers import Layer
from src.core.model.layers import SwitchLayer
from src.core.model.layers import VectorLayer
from src.core.model.types import InterpolationType
from src.core.rigging.solver import auto_bind_vector_layer_to_bones
from src.core.rigging.solver import bind_points_to_bone
from src.core.rigging.solver import get_bone_parent_at_frame
from src.core.rigging.solver import get_layer_bound_bone_at_frame
from src.core.rigging.solver import solve_ik_for_bone_chain
from src.state.studio_state.commands import _AddBoneCommand
from src.state.studio_state.commands import _SMART_TRACKED_PROPS


class RiggingOpsMixin:
    """Bone hierarchy, IK, layer/point binding, smart-bone actions & joints."""

    def select_bone(self, bone_id: str | None, append: bool = False) -> None:
        if append and bone_id:
            if bone_id in self.selected_bone_ids:
                self.selected_bone_ids.remove(bone_id)
            else:
                self.selected_bone_ids.append(bone_id)
            self.selected_bone_id = bone_id
        else:
            self.selected_bone_id = bone_id
            self.selected_bone_ids = [bone_id] if bone_id else []
        self.selection_changed.emit()
        self.scene_dirty.emit()

    def add_bone(
        self,
        bone_layer: BoneLayer,
        origin: Vec2,
        angle: float,
        length: float,
        is_pin: bool = False,
    ) -> Bone:
        from src.core.model.bones import default_bone_strength

        eff_len = 0.0 if is_pin else max(3.0, length)
        bone = Bone(
            name=f"{'Pin' if is_pin else 'Bone'} {len(bone_layer.bones) + 1}",
            parent_id=self.selected_bone_id if bone_layer.get_bone(self.selected_bone_id or "") else None,
            position=origin,
            angle=angle,
            length=eff_len,
            strength=default_bone_strength(eff_len, is_pin=is_pin),
            is_pin=is_pin,
        )
        self.undo_stack.push(_AddBoneCommand(bone_layer, bone, self))
        if getattr(self, "auto_bind_on_add_bone", False) and not is_pin:
            self._auto_bind_object_under_bone(bone_layer, bone)
        return bone

    def _auto_bind_object_under_bone(self, bone_layer: BoneLayer, bone: Bone) -> bool:
        """Auto-bind an ImageLayer or VectorLayer/shape under a newly drawn bone."""
        from PySide6.QtCore import QPointF
        from src.core.rigging.solver import solve_bone_layer_poses

        poses = solve_bone_layer_poses(bone_layer, float(self.current_frame), use_rest_pose=True)
        bp = poses.get(bone.id)
        if bp is not None:
            p_start = bp.origin
            p_end = bp.tip
        else:
            import math

            rad = math.radians(bone.angle)
            p_start = bone.position
            p_end = Vec2(p_start.x + math.cos(rad) * bone.length, p_start.y + math.sin(rad) * bone.length)
        p_mid = Vec2(0.5 * (p_start.x + p_end.x), 0.5 * (p_start.y + p_end.y))
        probes = (p_mid, p_start, p_end)

        def _hit_box(bx0: float, by0: float, bx1: float, by1: float, pad: float = 12.0) -> bool:
            return any(bx0 - pad <= pt.x <= bx1 + pad and by0 - pad <= pt.y <= by1 + pad for pt in probes)

        candidates: list[Layer] = []
        def _collect(items: list[Layer]) -> None:
            for item in items:
                if isinstance(item, (ImageLayer, VectorLayer)) and not getattr(item, "mesh_enabled", False):
                    candidates.append(item)
                if hasattr(item, "children") and item.children:
                    _collect(item.children)
        _collect(bone_layer.children or self.doc.layers)

        bound_any = False
        f_val = float(self.current_frame)
        for lyr in candidates:
            qtf = self._compute_layer_world_qtransform(lyr.id, f_val)
            if isinstance(lyr, ImageLayer):
                if lyr.bound_bone_id:
                    continue
                w = lyr.width if lyr.width > 0 else 200.0
                h = lyr.height if lyr.height > 0 else 200.0
                corners = [qtf.map(QPointF(cx, cy)) for cx, cy in ((0, 0), (w, 0), (w, h), (0, h))]
                xs = [c.x() for c in corners]
                ys = [c.y() for c in corners]
                if _hit_box(min(xs), min(ys), max(xs), max(ys)):
                    self.bind_layer_to_specific_bone(lyr.id, bone_layer.id, bone.id)
                    bound_any = True
            elif isinstance(lyr, VectorLayer) and lyr.paths:
                if len(lyr.paths) == 1:
                    if lyr.bound_bone_id:
                        continue
                    pts = [qtf.map(QPointF(pt.pos.x, pt.pos.y)) for pt in lyr.paths[0].points]
                    if pts:
                        xs = [p.x() for p in pts]
                        ys = [p.y() for p in pts]
                        if _hit_box(min(xs), min(ys), max(xs), max(ys)):
                            self.bind_layer_to_specific_bone(lyr.id, bone_layer.id, bone.id)
                            bound_any = True
                else:
                    for vp in lyr.paths:
                        if not vp.points:
                            continue
                        if any(pt.bone_weights for pt in vp.points):
                            continue
                        pts = [qtf.map(QPointF(pt.pos.x, pt.pos.y)) for pt in vp.points]
                        xs = [p.x() for p in pts]
                        ys = [p.y() for p in pts]
                        if _hit_box(min(xs), min(ys), max(xs), max(ys)):
                            for pt in vp.points:
                                pt.bone_weights = {bone.id: 1.0}
                            bound_any = True
        if bound_any:
            self.scene_dirty.emit()
            self.selection_changed.emit()
        return bound_any

    def set_bone_angle(self, bone_layer: BoneLayer, bone_id: str, angle: float, emit_dirty: bool = True) -> None:
        from src.core.interpolation.evaluator import evaluate_track
        from src.core.math.ik import clamp_angle_deg
        key = f"{bone_id}:angle"
        bone = bone_layer.get_bone(bone_id)
        if bone is None:
            return
        angle = float(angle)
        if bone.min_angle is None and bone.max_angle is None:
            # Keep rotation continuous across +-180 deg branch cut so motion paths take the shortest arc
            tr_ref = bone_layer.bone_tracks.get(key)
            ref_ang = float(evaluate_track(tr_ref, float(self.current_frame))) if (tr_ref is not None and self.current_frame > 0) else float(bone.angle)
            angle = ref_ang + (((angle - ref_ang + 180.0) % 360.0) - 180.0)
        angle = clamp_angle_deg(angle, bone.min_angle, bone.max_angle)
        if self.current_frame == 0:
            bone.angle = angle
            if key in bone_layer.bone_tracks:
                tr = bone_layer.bone_tracks[key]
                tr.default_value = angle
                if tr.keyframes:
                    tr.set_keyframe(0, angle, InterpolationType.SMOOTH)
        else:
            if key not in bone_layer.bone_tracks:
                bone_layer.bone_tracks[key] = KeyframeTrack(key, bone.angle)
            tr = bone_layer.bone_tracks[key]
            if not tr.keyframes or all(kf.frame != 0 for kf in tr.keyframes):
                tr.set_keyframe(0, bone.angle, InterpolationType.SMOOTH)
            tr.set_keyframe(self.current_frame, angle, InterpolationType.SMOOTH)
        self._sync_affected_target_bones(bone_layer, bone_id)
        if emit_dirty:
            self.scene_dirty.emit()

    def _sync_affected_target_bones(self, bone_layer: BoneLayer, rotated_bone_id: str) -> None:
        """Keep Target Bones aligned with the new FK tip when rotating a target-bound bone or its ancestor."""
        id_map = {b.id: b for b in bone_layer.bones}
        affected: list[tuple[Bone, Bone]] = []
        for b in bone_layer.bones:
            tid = getattr(b, "target_bone_id", None)
            if not tid or tid not in id_map:
                continue
            cur: Bone | None = b
            seen: set[str] = set()
            while cur is not None and cur.id not in seen:
                seen.add(cur.id)
                if cur.id == rotated_bone_id:
                    affected.append((b, id_map[tid]))
                    break
                cur = id_map.get(cur.parent_id) if cur.parent_id else None
        if not affected:
            return
        from src.core.rigging.solver import solve_bone_layer_poses
        saved = [(b, b.target_bone_id) for b, _ in affected]
        try:
            for b, _ in affected:
                b.target_bone_id = None
            poses = solve_bone_layer_poses(bone_layer, float(self.current_frame), use_rest_pose=False)
        finally:
            for b, orig_tid in saved:
                b.target_bone_id = orig_tid
        for b, tb in affected:
            if b.id not in poses:
                continue
            new_tip = poses[b.id].tip
            if tb.parent_id and tb.parent_id in poses:
                pp = poses[tb.parent_id]
                loc = (new_tip - pp.tip).rotated_deg(-pp.world_angle)
            else:
                loc = new_tip
            self.set_bone_position(bone_layer, tb.id, loc.x, loc.y, emit_dirty=False)

    def set_bone_length(self, bone_layer: BoneLayer, bone_id: str, length: float, emit_dirty: bool = True) -> None:
        key = f"{bone_id}:length"
        bone = bone_layer.get_bone(bone_id)
        if bone is None:
            return
        length = max(3.0, length)
        if self.current_frame == 0:
            bone.length = length
            if key in bone_layer.bone_tracks:
                tr = bone_layer.bone_tracks[key]
                tr.default_value = length
                if tr.keyframes:
                    tr.set_keyframe(0, length, InterpolationType.SMOOTH)
        else:
            rest_len = bone.rest_length or bone.length
            if key not in bone_layer.bone_tracks:
                bone_layer.bone_tracks[key] = KeyframeTrack(key, rest_len)
            tr = bone_layer.bone_tracks[key]
            if not tr.keyframes or all(kf.frame != 0 for kf in tr.keyframes):
                tr.set_keyframe(0, rest_len, InterpolationType.SMOOTH)
            tr.set_keyframe(self.current_frame, length, InterpolationType.SMOOTH)
        if emit_dirty:
            self.scene_dirty.emit()

    def set_bone_position(self, bone_layer: BoneLayer, bone_id: str, x: float, y: float, emit_dirty: bool = True) -> None:
        bone = bone_layer.get_bone(bone_id)
        if bone is None:
            return
        kx, ky = f"{bone_id}:x", f"{bone_id}:y"
        if self.current_frame == 0:
            bone.position = Vec2(x, y)
            for k, val in ((kx, x), (ky, y)):
                if k in bone_layer.bone_tracks:
                    tr = bone_layer.bone_tracks[k]
                    tr.default_value = val
                    if tr.keyframes:
                        tr.set_keyframe(0, val, InterpolationType.SMOOTH)
        else:
            for k, rest_v, val in ((kx, bone.position.x, x), (ky, bone.position.y, y)):
                if k not in bone_layer.bone_tracks:
                    bone_layer.bone_tracks[k] = KeyframeTrack(k, rest_v)
                tr = bone_layer.bone_tracks[k]
                if not tr.keyframes or all(kf.frame != 0 for kf in tr.keyframes):
                    tr.set_keyframe(0, rest_v, InterpolationType.SMOOTH)
                tr.set_keyframe(self.current_frame, val, InterpolationType.SMOOTH)
        if emit_dirty:
            self.scene_dirty.emit()

    def apply_ik_pose(self, bone_layer: BoneLayer, end_bone_id: str, target_local: Vec2, emit_dirty: bool = True) -> None:
        new_angles = solve_ik_for_bone_chain(bone_layer, end_bone_id, target_local, float(self.current_frame))
        if not new_angles:
            return
        for bid, angle in new_angles.items():
            self.set_bone_angle(bone_layer, bid, angle, emit_dirty=False)
        if emit_dirty:
            self.scene_dirty.emit()

    def _find_bone_layer_for_layer(self, layer: Layer) -> BoneLayer | None:
        bone_layer = self._find_enclosing_bone_layer(layer)
        if bone_layer is None:
            bone_layer = next((l for l in self.doc.layers if isinstance(l, BoneLayer)), None)
        return bone_layer

    def _place_companion_mesh_above_owner(self, owner: Layer, mesh_layer: VectorLayer) -> None:
        """Keep *mesh_layer* directly above *owner* inside the exact same parent container."""
        def _pop_item(items: list[Layer], lid: str) -> bool:
            for i, it in enumerate(items):
                if it.id == lid:
                    items.pop(i)
                    return True
                ch = getattr(it, "children", None)
                if ch and _pop_item(ch, lid):
                    return True
            return False

        def _same_parent_already(items: list[Layer]) -> bool:
            for i, it in enumerate(items):
                if it.id == owner.id:
                    return (i + 1 < len(items)) and items[i + 1].id == mesh_layer.id
                ch = getattr(it, "children", None)
                if ch and _same_parent_already(ch):
                    return True
            return False

        if _same_parent_already(self.doc.layers):
            return
        _pop_item(self.doc.layers, mesh_layer.id)
        self._insert_sibling_above(owner.id, mesh_layer)

    def _prepare_layer_and_owner_for_point_binding(self, layer: VectorLayer, bone_layer: BoneLayer) -> None:
        """Move *layer* (and its mesh *owner* if `mesh_enabled`) into *bone_layer* and clear rigid bind with 0px jump."""
        owner = self._find_puppet_mesh_owner(layer.id) if getattr(layer, "mesh_enabled", False) else None
        prev_rigid_bid = (
            (getattr(owner, "bound_bone_id", None) if owner is not None else None)
            or getattr(layer, "bound_bone_id", None)
        )
        had_any_weights = any(pt.bone_weights for vp in layer.paths for pt in vp.points)
        if owner is not None:
            self._reparent_into_bone_layer_preserving_world(owner, bone_layer, clear_rigid_bind=True)
            self._place_companion_mesh_above_owner(owner, layer)
            layer.bound_bone_id = None
            tr_bb = layer.tracks.get("bound_bone")
            if tr_bb is not None:
                tr_bb.default_value = ""
                tr_bb.keyframes.clear()
            self._sync_companion_mesh_transform(owner, layer, copy_bound_bone=False)
        else:
            self._reparent_into_bone_layer_preserving_world(layer, bone_layer, clear_rigid_bind=True)
        # If the image/mesh was previously rigid-bound to a single bone and had 0 point weights yet,
        # seed unweighted points to that bone so binding a subset at frame > 0 never snaps the rest of the image!
        if prev_rigid_bid and not had_any_weights and bone_layer.get_bone(prev_rigid_bid) is not None:
            for vp in layer.paths:
                for pt in vp.points:
                    if not pt.bone_weights:
                        pt.bone_weights = {prev_rigid_bid: 1.0}

    def auto_bind_selected_layer(self, allowed_bone_ids: set[str] | None = None) -> int:
        layer = self.get_selected_layer()
        if not isinstance(layer, VectorLayer):
            return 0
        bone_layer = self._find_bone_layer_for_layer(layer)
        if bone_layer is None:
            return 0
        prev_sel_id = layer.id
        self._prepare_layer_and_owner_for_point_binding(layer, bone_layer)
        self.selected_layer_id = prev_sel_id
        self.selected_layer_ids = [prev_sel_id]
        count = auto_bind_vector_layer_to_bones(layer, bone_layer, allowed_bone_ids=allowed_bone_ids)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return count

    def _reparent_into_bone_layer_preserving_world(
        self,
        layer: Layer,
        bone_layer: BoneLayer,
        *,
        clear_rigid_bind: bool = True,
    ) -> None:
        """Move *layer* into *bone_layer* (if not already inside) and clear rigid bind with 0.0px jump."""
        prev_bone_id = self.selected_bone_id
        prev_bone_ids = list(self.selected_bone_ids)
        prev_sel_id = self.selected_layer_id
        prev_sel_ids = list(self.selected_layer_ids)
        enclosing = self._find_enclosing_bone_layer(layer.id)
        needs_move = enclosing is None or enclosing.id != bone_layer.id
        needs_unbind = bool(clear_rigid_bind and getattr(layer, "bound_bone_id", None) is not None)
        if not needs_move and not needs_unbind:
            return
        cur_f = float(max(0, int(self.current_frame)))
        w_qtf_0 = self._compute_layer_world_qtransform(layer.id, 0.0)
        w_qtf_cur = self._compute_layer_world_qtransform(layer.id, cur_f) if cur_f > 0.0 else None
        if needs_move:
            self.move_layer_into(layer.id, bone_layer.id)
            self.selected_layer_id = prev_sel_id
            self.selected_layer_ids = prev_sel_ids
            if prev_bone_id:
                self.selected_bone_id = prev_bone_id
                self.selected_bone_ids = prev_bone_ids or [prev_bone_id]
        if needs_unbind:
            layer.bound_bone_id = None
            tr_bb = layer.tracks.get("bound_bone")
            if tr_bb is not None:
                tr_bb.default_value = ""
                tr_bb.keyframes.clear()
        self._apply_world_qtransform_to_layer(layer, w_qtf_0, frame=0.0)
        if w_qtf_cur is not None and any(
            (layer.tracks.get(k) is not None and bool(layer.tracks[k].keyframes))
            for k in ("x", "y", "rotation", "scale_x", "scale_y")
        ):
            self._apply_world_qtransform_to_layer(layer, w_qtf_cur, frame=cur_f)

    @staticmethod
    def _sync_companion_mesh_transform(
        target: Layer,
        mesh_layer: VectorLayer,
        *,
        copy_bound_bone: bool = True,
    ) -> None:
        """Copy *target*'s origin, bound_bone_id, & transform tracks to *mesh_layer* so both align 1-to-1."""
        import copy

        mesh_layer.origin_x = float(getattr(target, "origin_x", 0.0))
        mesh_layer.origin_y = float(getattr(target, "origin_y", 0.0))
        for k in ("x", "y", "z", "rotation", "rotate_x", "rotate_y", "scale_x", "scale_y"):
            src_tr = target.tracks.get(k)
            if src_tr is not None:
                mesh_layer.tracks[k] = copy.deepcopy(src_tr)
        if copy_bound_bone:
            has_pt_weights = any(pt.bone_weights for vp in mesh_layer.paths for pt in vp.points)
            if not has_pt_weights:
                mesh_layer.bound_bone_id = getattr(target, "bound_bone_id", None)
                bb_tr = target.tracks.get("bound_bone")
                if bb_tr is not None:
                    mesh_layer.tracks["bound_bone"] = copy.deepcopy(bb_tr)
                elif "bound_bone" in mesh_layer.tracks:
                    del mesh_layer.tracks["bound_bone"]

    def bind_point_subset_to_bone(
        self,
        layer_id: str,
        point_keys: set[tuple[int, int]],
        bone_layer_id: str,
        bone_id: str | None,
    ) -> int:
        """Bind only *point_keys* ((path_idx, pt_idx)) of a VectorLayer 100% to *bone_id*."""
        layer = self.doc.find_layer(layer_id)
        bl = self.doc.find_layer(bone_layer_id)
        if not isinstance(layer, VectorLayer) or not isinstance(bl, BoneLayer) or not point_keys:
            return 0
        own_tx = self.begin_undo_transaction("Bind Points to Bone" if bone_id else "Unbind Points")
        prev_sel_id = self.selected_layer_id
        prev_sel_ids = list(self.selected_layer_ids)
        if bone_id:
            self._prepare_layer_and_owner_for_point_binding(layer, bl)
        elif layer.bound_bone_id is not None:
            w0 = self._compute_layer_world_qtransform(layer_id, 0.0)
            layer.bound_bone_id = None
            self._apply_world_qtransform_to_layer(layer, w0, frame=0.0)
        self.selected_layer_id = prev_sel_id
        self.selected_layer_ids = prev_sel_ids
        updated = 0
        for p_idx, pt_idx in point_keys:
            if 0 <= p_idx < len(layer.paths) and 0 <= pt_idx < len(layer.paths[p_idx].points):
                layer.paths[p_idx].points[pt_idx].bone_weights = {bone_id: 1.0} if bone_id else {}
                updated += 1
        if own_tx:
            self.commit_undo_transaction()
        self.document_changed.emit()
        self.scene_dirty.emit()
        from src.ui.panels.console import log_action
        log_action("Bind Points" if bone_id else "Unbind Points", updated > 0, f"layer={layer.name}, pts={updated}, bone={bone_id}")
        return updated

    def use_selected_bones_for_flexi_binding(self) -> int:
        """Moho-style: bind selected VectorLayer only to the selected bone(s) (or Image/Group to primary bone)."""
        layer = self.get_selected_layer()
        if layer is None or isinstance(layer, BoneLayer):
            return 0
        bids = list(self.selected_bone_ids) or ([self.selected_bone_id] if self.selected_bone_id else [])
        if not bids:
            return 0
        if isinstance(layer, VectorLayer):
            return self.auto_bind_selected_layer(allowed_bone_ids=set(bids))
        layer.bound_bone_id = bids[0]
        self.scene_dirty.emit()
        return 1

    def bind_selected_layer_to_bone(self) -> bool:
        """Rigidly bind the entire selected Layer (including GroupLayer) to selected_bone_id without jumping."""
        layer = self.get_selected_layer()
        if layer is None or isinstance(layer, BoneLayer) or not self.selected_bone_id:
            return False
        bl = self._find_enclosing_bone_layer(layer.id)
        if bl is None:
            bl = next(
                (l for l in self.doc.layers if isinstance(l, BoneLayer) and l.get_bone(self.selected_bone_id) is not None),
                None,
            )
        if bl is None:
            return False
        return self.bind_layer_to_specific_bone(layer.id, bl.id, self.selected_bone_id)

    def _layer_parent_and_bone_qtransform(self, layer_id: str, frame: float = 0.0):
        """Return (parent_qtf, bone_qtf, layer) for *layer_id* at *frame* matching renderer.py."""
        import math
        from PySide6.QtGui import QTransform
        from src.core.interpolation.evaluator import evaluate_layer_transform
        from src.core.rigging.solver import solve_bone_layer_poses

        path: list[Layer] = []
        def _find_path(layers: list[Layer]) -> bool:
            for lyr in layers:
                path.append(lyr)
                if lyr.id == layer_id:
                    return True
                ch = getattr(lyr, "children", None)
                if ch and _find_path(ch):
                    return True
                path.pop()
            return False

        if not _find_path(self.doc.layers) or not path:
            return QTransform(), QTransform(), None

        target = path[-1]
        ancestors = path[:-1]
        parent_qtf = QTransform()
        curr_poses = None
        active_bound_id: str | None = None

        def _pose_qtf(bpose) -> QTransform:
            qm = QTransform()
            qm.translate(bpose.origin.x, bpose.origin.y)
            qm.rotate(bpose.world_angle)
            sxf = -1.0 if getattr(bpose, "flip_h", False) else 1.0
            syf = -1.0 if getattr(bpose, "flip_v", False) else 1.0
            qm.scale(bpose.stretch * sxf, bpose.squash_y * syf)
            return qm

        for anc in ancestors:
            anc_bid = get_layer_bound_bone_at_frame(anc, frame)
            if anc_bid and curr_poses and anc_bid in curr_poses:
                if active_bound_id and active_bound_id in curr_poses:
                    inv_p, ok_p = _pose_qtf(curr_poses[active_bound_id]).inverted()
                    if ok_p:
                        parent_qtf = inv_p * parent_qtf
                parent_qtf = _pose_qtf(curr_poses[anc_bid]) * parent_qtf
                active_bound_id = anc_bid
            tf = evaluate_layer_transform(anc, frame)
            parent_qtf.translate(tf.x + anc.origin_x, tf.y + anc.origin_y)
            parent_qtf.rotate(tf.rotation)
            parent_qtf.scale(tf.scale_x, tf.scale_y)
            parent_qtf.translate(-anc.origin_x, -anc.origin_y)
            if isinstance(anc, BoneLayer):
                curr_poses = solve_bone_layer_poses(anc, frame)
                active_bound_id = None

        tgt_bid = get_layer_bound_bone_at_frame(target, frame)
        if tgt_bid and (curr_poses is None or tgt_bid not in curr_poses):
            doc_poses: dict[str, object] = dict(curr_poses or {})
            def _collect_bl(items):
                for it in items:
                    if isinstance(it, BoneLayer):
                        doc_poses.update(solve_bone_layer_poses(it, frame))
                    if getattr(it, "children", None):
                        _collect_bl(it.children)
            _collect_bl(self.doc.layers)
            curr_poses = doc_poses

        bone_qtf = QTransform()
        if tgt_bid and curr_poses and tgt_bid in curr_poses:
            if active_bound_id and active_bound_id in curr_poses:
                inv_p, ok_p = _pose_qtf(curr_poses[active_bound_id]).inverted()
                if ok_p:
                    bone_qtf = bone_qtf * inv_p
            bone_qtf = _pose_qtf(curr_poses[tgt_bid]) * bone_qtf
        return parent_qtf, bone_qtf, target

    def _compute_layer_world_qtransform(self, layer_id: str, frame: float = 0.0):
        from PySide6.QtGui import QTransform
        from src.core.interpolation.evaluator import evaluate_layer_transform
        parent_qtf, bone_qtf, target = self._layer_parent_and_bone_qtransform(layer_id, frame)
        if target is None:
            return QTransform()
        tf = evaluate_layer_transform(target, frame)
        m = QTransform(parent_qtf)
        m = bone_qtf * m
        m_loc = QTransform()
        m_loc.translate(tf.x + target.origin_x, tf.y + target.origin_y)
        m_loc.rotate(tf.rotation)
        m_loc.scale(tf.scale_x, tf.scale_y)
        m_loc.translate(-target.origin_x, -target.origin_y)
        return m_loc * m

    def _apply_world_qtransform_to_layer(self, layer: Layer, world_qtf, frame: float = 0.0) -> None:
        """Update *layer*'s transform (x, y, rotation, scale_x, scale_y) at *frame* so it matches *world_qtf*."""
        import math
        from src.core.interpolation.evaluator import evaluate_track
        f_int = max(0, int(round(frame)))
        parent_qtf, bone_qtf, _ = self._layer_parent_and_bone_qtransform(layer.id, float(f_int))
        base_qtf = bone_qtf * parent_qtf
        inv_base, ok = base_qtf.inverted()
        if not ok:
            return
        local_qtf = world_qtf * inv_base
        u = local_qtf
        u.translate(layer.origin_x, layer.origin_y)
        new_x = u.dx() - layer.origin_x
        new_y = u.dy() - layer.origin_y
        new_rot = math.degrees(math.atan2(u.m12(), u.m11()))
        new_sx = math.hypot(u.m11(), u.m12())
        det = u.m11() * u.m22() - u.m12() * u.m21()
        new_sy = math.hypot(u.m21(), u.m22()) * (-1.0 if det < 0.0 else 1.0)
        for k, val in (("x", new_x), ("y", new_y), ("rotation", new_rot), ("scale_x", new_sx), ("scale_y", new_sy)):
            tr = layer.tracks.get(k)
            if tr is None:
                def_v = 1.0 if k in ("scale_x", "scale_y") else 0.0
                tr = KeyframeTrack(k, def_v)
                layer.tracks[k] = tr
            if f_int == 0:
                tr.default_value = float(val)
                if tr.keyframes:
                    tr.set_keyframe(0, float(val), InterpolationType.SMOOTH)
            else:
                if not tr.keyframes:
                    tr.set_keyframe(0, float(tr.default_value), InterpolationType.SMOOTH)
                tr.set_keyframe(f_int, float(val), InterpolationType.SMOOTH)

    def bind_layer_to_specific_bone(self, layer_id: str, bone_layer_id: str | None, bone_id: str | None) -> bool:
        """Bind/attach or detach *layer_id* to *bone_id* without jumping (keyframed dynamically when frame > 0)."""
        from src.core.interpolation.evaluator import evaluate_track
        layer = self.doc.find_layer(layer_id)
        bl = self.doc.find_layer(bone_layer_id) if bone_layer_id else None
        if layer is None or isinstance(layer, BoneLayer):
            return False
        if bone_id and not isinstance(bl, BoneLayer):
            return False
        # If called on a companion mesh layer, bind its owner layer so Image + Mesh never split!
        orig_sel_id = self.selected_layer_id
        orig_sel_ids = list(self.selected_layer_ids)
        if isinstance(layer, VectorLayer) and getattr(layer, "mesh_enabled", False):
            owner_for_mesh = self._find_puppet_mesh_owner(layer.id)
            if owner_for_mesh is not None:
                layer = owner_for_mesh
                layer_id = layer.id
        comp_mesh = (
            self.doc.find_layer(layer.mesh_layer_id)
            if getattr(layer, "mesh_layer_id", None)
            else None
        )
        if not (isinstance(comp_mesh, VectorLayer) and getattr(comp_mesh, "mesh_enabled", False)):
            comp_mesh = None

        cur_f = max(0, int(self.current_frame))
        own_tx = self.begin_undo_transaction(
            ("Attach Layer to Bone" if cur_f > 0 else "Bind Layer to Bone")
            if bone_id
            else ("Detach Layer from Bone" if cur_f > 0 else "Unbind Layer")
        )
        prev_bone_id = self.selected_bone_id
        prev_bone_ids = list(self.selected_bone_ids)
        old_world_qtf = self._compute_layer_world_qtransform(layer_id, float(cur_f))
        if cur_f <= 0:
            if bone_id and isinstance(bl, BoneLayer):
                enclosing = self._find_enclosing_bone_layer(layer_id)
                if enclosing is None or enclosing.id != bl.id:
                    self.move_layer_into(layer_id, bl.id)
                    if prev_bone_id:
                        self.selected_bone_id = prev_bone_id
                        self.selected_bone_ids = prev_bone_ids or [prev_bone_id]
                if isinstance(layer, VectorLayer):
                    bind_points_to_bone(layer, None)
                layer.bound_bone_id = bone_id
            else:
                layer.bound_bone_id = None
            tr_bb = layer.tracks.get("bound_bone")
            if tr_bb is not None:
                tr_bb.default_value = bone_id or ""
                if tr_bb.keyframes:
                    tr_bb.set_keyframe(0, bone_id or "", InterpolationType.STEP)
            self._apply_world_qtransform_to_layer(layer, old_world_qtf, frame=0.0)
        else:
            # Preserve pre-attach world coordinates cleanly up to (cur_f - 1)
            for k in ("x", "y", "rotation", "scale_x", "scale_y"):
                tr = layer.tracks.get(k)
                if tr is None:
                    tr = KeyframeTrack(k, 1.0 if k in ("scale_x", "scale_y") else 0.0)
                    layer.tracks[k] = tr
                if not tr.keyframes:
                    tr.set_keyframe(0, float(tr.default_value), InterpolationType.SMOOTH)
                if not any(kf.frame == cur_f - 1 for kf in tr.keyframes):
                    tr.set_keyframe(cur_f - 1, float(evaluate_track(tr, float(cur_f - 1))), InterpolationType.STEP)
            tr_bb = layer.tracks.get("bound_bone")
            if tr_bb is None:
                tr_bb = KeyframeTrack("bound_bone", layer.bound_bone_id or "")
                layer.tracks["bound_bone"] = tr_bb
            if not tr_bb.keyframes:
                tr_bb.set_keyframe(0, layer.bound_bone_id or "", InterpolationType.STEP)
            tr_bb.set_keyframe(cur_f, bone_id or "", InterpolationType.STEP)
            self._apply_world_qtransform_to_layer(layer, old_world_qtf, frame=float(cur_f))

        # Keep companion mesh layer locked 1-to-1 above owner with identical parent, bound_bone_id & transform
        if comp_mesh is not None:
            if bone_id:
                bind_points_to_bone(comp_mesh, None)
            self._place_companion_mesh_above_owner(layer, comp_mesh)
            self._sync_companion_mesh_transform(layer, comp_mesh, copy_bound_bone=True)

        if orig_sel_id:
            self.selected_layer_id = orig_sel_id
            self.selected_layer_ids = orig_sel_ids
        if own_tx:
            self.commit_undo_transaction()
        self.document_changed.emit()
        self.scene_dirty.emit()
        from src.ui.panels.console import log_action
        log_action("Attach Layer to Bone" if bone_id else "Detach Layer", True, f"layer={layer.name}, bone={bone_id}, f={cur_f}")
        return True

    def bind_selected_points_to_bone(self) -> int:
        """Bind VectorLayer points 100% to selected_bone_id for sharp/armpit precision."""
        layer = self.get_selected_layer()
        if not isinstance(layer, VectorLayer) or not self.selected_bone_id:
            return 0
        bl = self._find_bone_layer_for_layer(layer)
        if bl is not None:
            prev_sel_id = layer.id
            self._prepare_layer_and_owner_for_point_binding(layer, bl)
            self.selected_layer_id = prev_sel_id
            self.selected_layer_ids = [prev_sel_id]
        else:
            layer.bound_bone_id = None
        count = bind_points_to_bone(layer, self.selected_bone_id)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return count

    def release_layer_and_points(self) -> None:
        layer = self.get_selected_layer()
        if layer is None:
            return
        w0 = self._compute_layer_world_qtransform(layer.id, 0.0) if layer.bound_bone_id else None
        layer.bound_bone_id = None
        if w0 is not None:
            self._apply_world_qtransform_to_layer(layer, w0, frame=0.0)
        if isinstance(layer, VectorLayer):
            bind_points_to_bone(layer, None)
            owner = self._find_puppet_mesh_owner(layer.id) if getattr(layer, "mesh_enabled", False) else None
            if owner is not None and owner.bound_bone_id:
                wo = self._compute_layer_world_qtransform(owner.id, 0.0)
                owner.bound_bone_id = None
                self._apply_world_qtransform_to_layer(owner, wo, frame=0.0)
                self._sync_companion_mesh_transform(owner, layer, copy_bound_bone=True)
        self.scene_dirty.emit()

    def freeze_pose(self) -> int:
        """Freeze all bone angles (or all VectorLayer points) at current_frame (Ctrl+F)."""
        from src.core.interpolation.evaluator import evaluate_track
        layer = self.get_selected_layer()
        if layer is None:
            return 0
        f = self.current_frame
        count = 0
        if isinstance(layer, BoneLayer):
            for bone in layer.bones:
                key = f"{bone.id}:angle"
                if key not in layer.bone_tracks:
                    layer.bone_tracks[key] = KeyframeTrack(key, bone.angle)
                val = float(evaluate_track(layer.bone_tracks[key], float(f)))
                layer.bone_tracks[key].set_keyframe(f, val, InterpolationType.SMOOTH)
                count += 1
        elif isinstance(layer, VectorLayer):
            for vp in layer.paths:
                for idx, pt in enumerate(vp.points):
                    for axis, dval in (("x", pt.pos.x), ("y", pt.pos.y)):
                        k = f"{vp.id}:{idx}:{axis}"
                        if k not in layer.point_tracks:
                            layer.point_tracks[k] = KeyframeTrack(k, dval)
                        layer.point_tracks[k].set_keyframe(f, float(evaluate_track(layer.point_tracks[k], float(f))))
                        count += 1
        self.scene_dirty.emit()
        return count

    def reset_selected_bone(self) -> bool:
        """Reset selected bone back to its Frame 0 rest angle."""
        layer = self.get_selected_layer()
        if not isinstance(layer, BoneLayer) or not self.selected_bone_id:
            return False
        bone = layer.get_bone(self.selected_bone_id)
        if bone is None:
            return False
        self.set_bone_angle(layer, bone.id, bone.angle)
        return True

    def reset_selected_layer_transform(self) -> bool:
        """Reset the selected layer's transform tracks to neutral rest values at current frame."""
        layer = self.get_selected_layer()
        if layer is None:
            return False
        defaults = {
            "x": 0.0,
            "y": 0.0,
            "z": 0.0,
            "rotation": 0.0,
            "rotate_x": 0.0,
            "rotate_y": 0.0,
            "shear_x": 0.0,
            "shear_y": 0.0,
            "scale_x": 1.0,
            "scale_y": 1.0,
            "opacity": 1.0,
        }
        own_tx = self.begin_undo_transaction("Reset Layer Transform")
        f = int(self.current_frame)
        for key, dval in defaults.items():
            trk = layer.tracks.get(key)
            if trk is None:
                continue
            if f == 0:
                trk.default_value = dval
                trk.keyframes = [k for k in trk.keyframes if int(k.frame) != 0]
            else:
                trk.set_keyframe(f, dval)
        if own_tx:
            self.commit_undo_transaction()
        self.scene_dirty.emit()
        return True

    def reset_all_rigging(self) -> int:
        """Reset all bones in the active BoneLayer back to their Frame 0 rest angles."""
        layer = self.get_selected_layer()
        if not isinstance(layer, BoneLayer):
            layer = next((l for l in self.doc.layers if isinstance(l, BoneLayer)), None)
        if layer is None:
            return 0
        for b in layer.bones:
            self.set_bone_angle(layer, b.id, b.angle)
        return len(layer.bones)

    def reset_visible_points_and_bones(self) -> int:
        """Moho Reset Visible Points/Bones: reset visible bone poses & vector points to Frame 0 rest state."""
        own_tx = self.begin_undo_transaction("Reset Visible Points/Bones")
        count = 0

        def _walk(items: list[Layer]) -> None:
            nonlocal count
            for lyr in items:
                if not lyr.visible or lyr.locked:
                    continue
                if isinstance(lyr, BoneLayer):
                    for b in lyr.bones:
                        if b.locked or b.shy:
                            continue
                        self.set_bone_angle(lyr, b.id, b.angle, emit_dirty=False)
                        self.set_bone_position(lyr, b.id, b.position.x, b.position.y, emit_dirty=False)
                        self.set_bone_length(lyr, b.id, b.length, emit_dirty=False)
                        count += 1
                elif isinstance(lyr, VectorLayer) and lyr.point_tracks:
                    for vp in lyr.paths:
                        for pti, pt in enumerate(vp.points):
                            kx = f"{vp.id}:{pti}:x"
                            ky = f"{vp.id}:{pti}:y"
                            kw = f"{vp.id}:{pti}:width"
                            if kx in lyr.point_tracks or ky in lyr.point_tracks:
                                self.set_vector_point_pos(lyr, lyr.paths.index(vp), pti, pt.pos, emit_dirty=False)
                                count += 1
                            if kw in lyr.point_tracks:
                                self.set_vector_point_width(lyr, lyr.paths.index(vp), pti, pt.width, emit_dirty=False)
                if lyr.children:
                    _walk(lyr.children)

        _walk(self.doc.layers)
        if own_tx:
            self.commit_undo_transaction()
        self.scene_dirty.emit()
        return count

    def create_smooth_joint(self) -> "Layer | None":
        """Create a smooth-joint PatchLayer at the junction of 2 selected bones."""
        from src.core.model.layers import PatchLayer
        from src.core.rigging.solver import solve_bone_layer_poses
        layer = self.get_selected_layer()
        if not isinstance(layer, BoneLayer):
            return None
        bids = list(self.selected_bone_ids)
        if len(bids) < 2 and self.selected_bone_id:
            b = next((bn for bn in layer.bones if bn.id == self.selected_bone_id), None)
            if b and b.parent_id:
                bids = [b.parent_id, b.id]
        if len(bids) < 2:
            return None
        wb = solve_bone_layer_poses(layer, float(self.current_frame))
        b_a, b_b = wb.get(bids[0]), wb.get(bids[1])
        if b_a is None or b_b is None:
            return None
        raw_b = next((bn for bn in layer.bones if bn.id == bids[1]), None)
        raw_a = next((bn for bn in layer.bones if bn.id == bids[0]), None)
        if raw_b and raw_b.parent_id == bids[0]:
            jx, jy = b_b.origin.x, b_b.origin.y
        elif raw_a and raw_a.parent_id == bids[1]:
            jx, jy = b_a.origin.x, b_a.origin.y
        else:
            jx = (b_a.tip.x + b_b.origin.x) * 0.5
            jy = (b_a.tip.y + b_b.origin.y) * 0.5
        target_child = next((c for c in layer.children if c.bound_bone_id in bids), None)
        patch = PatchLayer(
            name=f"SmoothJoint_{bids[0][:4]}",
            target_layer_id=target_child.id if target_child else "",
            patch_radius=28.0,
            bound_bone_id=bids[0],
        )
        patch.tracks["x"].default_value = jx
        patch.tracks["y"].default_value = jy
        layer.children.append(patch)
        self.select_layer(patch.id)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return patch

    def toggle_bone_flip(self, layer_id: str, bone_id: str, axis: str = "h") -> bool:
        """Flip a bone horizontally ('h') or vertically ('v') around its base/origin (Moho Pro)."""
        from src.core.interpolation.evaluator import evaluate_track
        from src.core.model.keyframes import Keyframe, KeyframeTrack
        from src.core.model.types import InterpolationType
        bl = self.doc.find_layer(layer_id)
        if not isinstance(bl, BoneLayer):
            return False
        b = bl.get_bone(bone_id)
        if b is None or b.locked:
            return False
        attr = "flip_h" if axis == "h" else "flip_v"
        tkey = f"{bone_id}:{attr}"
        fr = int(self.current_frame)
        if fr == 0:
            new_val = not bool(getattr(b, attr, False))
            setattr(b, attr, new_val)
            if tkey in bl.bone_tracks:
                bl.bone_tracks[tkey].default_value = 1.0 if new_val else 0.0
        else:
            tr = bl.bone_tracks.get(tkey)
            if tr is None:
                base_val = 1.0 if bool(getattr(b, attr, False)) else 0.0
                tr = KeyframeTrack(property_name=tkey, default_value=base_val)
                bl.bone_tracks[tkey] = tr
            cur_on = evaluate_track(tr, float(fr)) > 0.5
            new_fval = 0.0 if cur_on else 1.0
            ex = next((k for k in tr.keyframes if k.frame == fr), None)
            if ex is not None:
                ex.value = new_fval
                ex.interpolation = InterpolationType.STEP
            else:
                tr.keyframes.append(Keyframe(frame=fr, value=new_fval, interpolation=InterpolationType.STEP))
                tr.keyframes.sort(key=lambda k: k.frame)
        self.document_changed.emit()
        self.selection_changed.emit()
        self.scene_dirty.emit()
        return True

    def make_smart_bone_dial(self) -> bool:
        """Convert the selected bone into a bidirectional Smart Bone Dial with 2 actions (+90° & -90°)."""
        from src.core.model.bones import SmartBoneAction
        from src.core.model.keyframes import Keyframe, KeyframeTrack

        layer = self.get_selected_layer()
        if not isinstance(layer, BoneLayer) or not self.selected_bone_id:
            return False
        bone = layer.get_bone(self.selected_bone_id)
        if bone is None:
            return False

        own_tx = self.begin_undo_transaction("Make Smart Bone Dial")
        try:
            bone.min_angle = -90.0
            bone.max_angle = 90.0
            bone.strength = 0.0
            bone.color = "#00E5FF"
            base_name = bone.name or "SmartDial"
            existing_names = {s.name for s in layer.smart_actions}
            name_1 = base_name
            if any(s.bone_id == bone.id for s in layer.smart_actions):
                sa_first = next(s for s in layer.smart_actions if s.bone_id == bone.id)
                name_1 = sa_first.name
            else:
                if name_1 in existing_names:
                    idx = 2
                    while f"{base_name} {idx}" in existing_names:
                        idx += 1
                    name_1 = f"{base_name} {idx}"
                existing_names.add(name_1)
                sa_1 = SmartBoneAction(
                    name=name_1,
                    bone_id=bone.id,
                    min_angle=float(bone.angle),
                    max_angle=float(bone.angle) + 90.0,
                    target_type="vector_morph",
                    action_bone_tracks={
                        f"{bone.id}:angle": KeyframeTrack(
                            property_name=f"{bone.id}:angle",
                            default_value=float(bone.angle),
                            keyframes=[Keyframe(0, float(bone.angle)), Keyframe(100, float(bone.angle) + 90.0)],
                        )
                    },
                )
                layer.smart_actions.append(sa_1)

                name_2 = f"{base_name} 2"
                if name_2 in existing_names:
                    idx = 3
                    while f"{base_name} {idx}" in existing_names:
                        idx += 1
                    name_2 = f"{base_name} {idx}"
                sa_2 = SmartBoneAction(
                    name=name_2,
                    bone_id=bone.id,
                    min_angle=float(bone.angle),
                    max_angle=float(bone.angle) - 90.0,
                    target_type="vector_morph",
                    action_bone_tracks={
                        f"{bone.id}:angle": KeyframeTrack(
                            property_name=f"{bone.id}:angle",
                            default_value=float(bone.angle),
                            keyframes=[Keyframe(0, float(bone.angle)), Keyframe(100, float(bone.angle) - 90.0)],
                        )
                    },
                )
                layer.smart_actions.append(sa_2)
        finally:
            if own_tx:
                self.commit_undo_transaction("Make Smart Bone Dial")

        self.enter_smart_bone_action(name_1, create_new=False)
        self.set_frame(100)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return True

    def reparent_bone(self, layer: BoneLayer, child_id: str, new_parent_id: str | None) -> bool:
        """Set *child_id*'s parent to *new_parent_id* (animated STEP keyframe at frame > 0 with 0px jump)."""
        from src.core.interpolation.evaluator import evaluate_track
        from src.core.rigging.solver import normalize_angle_deg, solve_bone_layer_poses
        child = layer.get_bone(child_id)
        if child is None or child_id == new_parent_id:
            return False
        cur_f = max(0, int(self.current_frame))
        if new_parent_id is not None:
            if layer.get_bone(new_parent_id) is None:
                return False
            # Prevent cycle at active frame
            cur: str | None = new_parent_id
            seen: set[str] = set()
            while cur is not None and cur not in seen:
                if cur == child_id:
                    return False
                seen.add(cur)
                cur = get_bone_parent_at_frame(layer, cur, float(cur_f), use_rest_pose=(cur_f == 0))
        own_tx = self.begin_undo_transaction("Attach Bone Joint" if (cur_f > 0 and new_parent_id) else ("Detach Bone Joint" if cur_f > 0 else "Reparent Bone"))
        if cur_f <= 0:
            poses = solve_bone_layer_poses(layer, 0.0, use_rest_pose=True, _apply_dynamics=False)
            c_pose = poses.get(child_id)
            child.parent_id = new_parent_id
            p_trk = layer.bone_tracks.get(f"{child_id}:parent")
            if p_trk is not None:
                p_trk.default_value = new_parent_id or ""
                if p_trk.keyframes:
                    p_trk.set_keyframe(0, new_parent_id or "", InterpolationType.STEP)
            if c_pose is not None:
                if new_parent_id is not None and new_parent_id in poses:
                    p_pose = poses[new_parent_id]
                    child.position = (c_pose.origin - p_pose.tip).rotated_deg(-p_pose.world_angle)
                    child.angle = normalize_angle_deg(c_pose.world_angle - p_pose.world_angle)
                else:
                    child.position = Vec2(c_pose.origin.x, c_pose.origin.y)
                    child.angle = c_pose.world_angle
        else:
            poses = solve_bone_layer_poses(layer, float(cur_f), use_rest_pose=False, _apply_dynamics=False)
            c_pose = poses.get(child_id)
            if c_pose is None:
                if own_tx:
                    self.commit_undo_transaction()
                return False
            # Freeze local x, y, angle cleanly at (cur_f - 1) before switching parent coordinate space
            for suf, def_val in (("x", child.position.x), ("y", child.position.y), ("angle", child.angle)):
                tkey = f"{child_id}:{suf}"
                tr = layer.bone_tracks.get(tkey)
                if tr is None:
                    tr = KeyframeTrack(tkey, float(def_val))
                    layer.bone_tracks[tkey] = tr
                if not tr.keyframes:
                    tr.set_keyframe(0, float(tr.default_value), InterpolationType.SMOOTH)
                if not any(kf.frame == cur_f - 1 for kf in tr.keyframes):
                    tr.set_keyframe(cur_f - 1, float(evaluate_track(tr, float(cur_f - 1))), InterpolationType.STEP)

            p_trk = layer.bone_tracks.get(f"{child_id}:parent")
            if p_trk is None:
                p_trk = KeyframeTrack(f"{child_id}:parent", child.parent_id or "")
                layer.bone_tracks[f"{child_id}:parent"] = p_trk
            if not p_trk.keyframes:
                p_trk.set_keyframe(0, child.parent_id or "", InterpolationType.STEP)
            p_trk.set_keyframe(cur_f, new_parent_id or "", InterpolationType.STEP)

            if new_parent_id is not None and new_parent_id in poses:
                p_pose = poses[new_parent_id]
                rel = (c_pose.origin - p_pose.tip).rotated_deg(-p_pose.world_angle)
                if p_pose.flip_h:
                    rel = Vec2(-rel.x, rel.y)
                if p_pose.flip_v:
                    rel = Vec2(rel.x, -rel.y)
                new_lx = rel.x - child.offset_x
                new_ly = rel.y - child.offset_y
                ang_diff = normalize_angle_deg(c_pose.world_angle - p_pose.world_angle)
                new_la = -ang_diff if (p_pose.flip_h ^ p_pose.flip_v) else ang_diff
            else:
                new_lx = c_pose.origin.x - child.offset_x
                new_ly = c_pose.origin.y - child.offset_y
                new_la = c_pose.world_angle

            layer.bone_tracks[f"{child_id}:x"].set_keyframe(cur_f, float(new_lx), InterpolationType.SMOOTH)
            layer.bone_tracks[f"{child_id}:y"].set_keyframe(cur_f, float(new_ly), InterpolationType.SMOOTH)
            layer.bone_tracks[f"{child_id}:angle"].set_keyframe(cur_f, float(new_la), InterpolationType.SMOOTH)
        if own_tx:
            self.commit_undo_transaction()
        self.select_bone(child_id)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return True

    def flip_selected_bone_ik_bend(self) -> bool:
        """1-click flip of IK knee/elbow bend direction (Left <-> Right) for the selected bone or target bone."""
        lyr = self.get_selected_layer()
        bl = lyr if isinstance(lyr, BoneLayer) else (self._find_enclosing_bone_layer(lyr.id) if lyr is not None else None)
        if bl is None:
            bl = next((l for l in self.doc.layers if isinstance(l, BoneLayer)), None)
        if bl is None or not self.selected_bone_id:
            return False
        sel_id = self.selected_bone_id
        # If the user selected an IK Target Bone (e.g. foot target), find the shin bone(s) targeting it
        driven = [b for b in bl.bones if b.target_bone_id == sel_id]
        if not driven:
            child_driven = [b for b in bl.bones if b.parent_id == sel_id and b.target_bone_id]
            if child_driven:
                driven = child_driven
            else:
                b_sel = bl.get_bone(sel_id)
                if b_sel is not None:
                    driven = [b_sel]
        if not driven:
            return False

        from src.core.interpolation.evaluator import evaluate_track
        from src.core.rigging.solver import solve_bone_layer_poses
        f = float(self.current_frame)
        poses = solve_bone_layer_poses(bl, f, use_rest_pose=False)
        own_tx = self.begin_undo_transaction("Flip IK Bend Direction")
        for b in driven:
            t_bd = bl.bone_tracks.get(f"{b.id}:ik_bend_dir")
            cur_dir = int(round(float(evaluate_track(t_bd, f)))) if (t_bd is not None and t_bd.keyframes) else int(getattr(b, "ik_bend_dir", 0))
            if cur_dir == 0:
                if b.parent_id and b.parent_id in poses and b.id in poses:
                    pp = poses[b.parent_id]
                    cp = poses[b.id]
                    v1 = pp.tip - pp.origin
                    v2 = cp.tip - cp.origin
                    cross = v1.x * v2.y - v1.y * v2.x
                    cur_dir = 1 if cross >= 0.0 else -1
                else:
                    cur_dir = 1
            new_dir = -1 if cur_dir > 0 else 1
            if int(self.current_frame) == 0 and (t_bd is None or not t_bd.keyframes):
                b.ik_bend_dir = new_dir
            else:
                if t_bd is None:
                    t_bd = KeyframeTrack(f"{b.id}:ik_bend_dir", float(cur_dir))
                    t_bd.set_keyframe(0, float(cur_dir), InterpolationType.STEP)
                    bl.bone_tracks[f"{b.id}:ik_bend_dir"] = t_bd
                t_bd.set_keyframe(int(self.current_frame), float(new_dir), InterpolationType.STEP)
                if int(self.current_frame) == 0:
                    b.ik_bend_dir = new_dir
            if not b.target_bone_id and b.parent_id:
                ta = bl.bone_tracks.get(f"{b.id}:angle")
                cur_a = float(evaluate_track(ta, f)) if (ta is not None and ta.keyframes) else float(b.angle)
                if abs(cur_a) > 1.0:
                    self.set_bone_angle(bl, b.id, -cur_a, emit_dirty=False)
        if own_tx:
            self.commit_undo_transaction()
        self.scene_dirty.emit()
        return True

    def enter_smart_bone_action(self, name: str | None = None, create_new: bool = False):
        """Enter isolated Smart Bone Action editing mode (Moho-style) without touching Mainline."""
        import copy
        from src.core.model.bones import SmartBoneAction
        if self.editing_action_name:
            self.exit_regular_action()
        layer = self.get_selected_layer()
        if not isinstance(layer, BoneLayer):
            layer = self._find_enclosing_bone_layer(layer.id if layer else None)
        if not isinstance(layer, BoneLayer) or not self.selected_bone_id:
            return None
        bone = layer.get_bone(self.selected_bone_id)
        if bone is None:
            return None
        base_name = name or bone.name
        existing_names = {s.name for s in layer.smart_actions}
        if create_new:
            action_name = base_name
            idx_num = 2
            while action_name in existing_names:
                action_name = f"{base_name} {idx_num}"
                idx_num += 1
            sa = None
        else:
            action_name = base_name
            sa = next((s for s in layer.smart_actions if s.bone_id == bone.id and s.name == action_name), None)
        if sa is None:
            is_second = any(s.bone_id == bone.id for s in layer.smart_actions)
            sa = SmartBoneAction(
                name=action_name,
                bone_id=bone.id,
                min_angle=bone.angle,
                max_angle=bone.angle + (-90.0 if is_second else 90.0),
                target_type="vector_morph",
            )
            layer.smart_actions.append(sa)
        if self.editing_smart_action_id and self.editing_smart_action_id != sa.id:
            self.exit_smart_bone_action()
        if not self.editing_smart_action_id:
            self._smart_mainline_bone_tracks = copy.deepcopy(layer.bone_tracks)
            self._smart_mainline_point_tracks: dict[str, dict] = {}
            self._smart_mainline_layer_tracks: dict[str, dict] = {}
            self._smart_mainline_switch_tracks: dict[str, object] = {}
            self._smart_rest_props: dict[str, dict[str, float]] = {}
            self._smart_mainline_frame = int(self.current_frame)
            if f"{sa.bone_id}:angle" not in getattr(sa, "action_bone_tracks", {}):
                from src.core.model.keyframes import Keyframe as _Kf, KeyframeTrack as _KfTrack
                sa.action_bone_tracks[f"{sa.bone_id}:angle"] = _KfTrack(
                    property_name=f"{sa.bone_id}:angle",
                    default_value=float(sa.min_angle),
                    keyframes=[_Kf(0, float(sa.min_angle)), _Kf(48, float(sa.max_angle))],
                )
            if sa.target_type == "switch" and sa.target_id and sa.switch_ids and sa.target_id not in getattr(sa, "action_switch_tracks", {}):
                from src.core.model.keyframes import Keyframe as _Kf, KeyframeTrack as _KfTrack
                from src.core.model.types import InterpolationType as _Interp
                n_sw = len(sa.switch_ids)
                sw_kfs = [
                    _Kf(int(round(48.0 * i / max(1, n_sw - 1))), sid, _Interp.STEP)
                    for i, sid in enumerate(sa.switch_ids)
                ]
                sa.action_switch_tracks[sa.target_id] = _KfTrack(
                    property_name="active_child",
                    default_value=sa.switch_ids[0],
                    keyframes=sw_kfs,
                )
            layer.bone_tracks = copy.deepcopy(getattr(sa, "action_bone_tracks", {}))
        self.editing_smart_action_id = sa.id
        self._smart_edit_layer_id = layer.id
        # Snapshot rest points & ALL child-layer properties/tracks inside the BoneLayer
        self._smart_rest_pts = {}
        from src.core.interpolation.evaluator import evaluate_track as _eval_trk
        def _snap(layers: list[Layer]) -> None:
            for lyr in layers:
                # 1) Universal property + track isolation for ANY layer type
                base_props: dict[str, float] = {}
                for pname in _SMART_TRACKED_PROPS:
                    trk_p = lyr.tracks.get(pname)
                    if trk_p is not None:
                        base_props[pname] = float(_eval_trk(trk_p, 0.0))
                    elif hasattr(lyr, pname) and isinstance(getattr(lyr, pname), (int, float)):
                        base_props[pname] = float(getattr(lyr, pname))
                base_props["visible"] = 1.0 if getattr(lyr, "visible", True) else 0.0
                if lyr.id not in self._smart_rest_props:
                    self._smart_rest_props[lyr.id] = base_props
                if lyr.id not in self._smart_mainline_layer_tracks:
                    self._smart_mainline_layer_tracks[lyr.id] = copy.deepcopy(lyr.tracks)
                saved_lt = getattr(sa, "action_layer_tracks", {}).get(lyr.id)
                if saved_lt is not None:
                    lyr.tracks = copy.deepcopy(saved_lt)
                else:
                    clean_tracks = {}
                    for k_tr, tr_obj in lyr.tracks.items():
                        tr_cp = copy.deepcopy(tr_obj)
                        tr_cp.keyframes = []
                        clean_tracks[k_tr] = tr_cp
                    prop_deltas = getattr(sa, "layer_prop_deltas", {}).get(lyr.id, {})
                    if prop_deltas:
                        from src.core.model.keyframes import Keyframe as _Kf, KeyframeTrack as _KfTrack
                        for pname_d, dv in prop_deltas.items():
                            base_v = float(base_props.get(pname_d, 0.0))
                            tr_d = clean_tracks.get(pname_d) or _KfTrack(property_name=pname_d, default_value=base_v)
                            tr_d.keyframes = [_Kf(0, base_v), _Kf(48, base_v + float(dv))]
                            clean_tracks[pname_d] = tr_d
                    lyr.tracks = clean_tracks
                if isinstance(lyr, SwitchLayer):
                    if lyr.id not in self._smart_mainline_switch_tracks:
                        self._smart_mainline_switch_tracks[lyr.id] = copy.deepcopy(lyr.active_child_track)
                    saved_sw = getattr(sa, "action_switch_tracks", {}).get(lyr.id)
                    if saved_sw is not None:
                        lyr.active_child_track = copy.deepcopy(saved_sw)
                # 2) Vector point morph isolation
                if isinstance(lyr, VectorLayer):
                    pm: dict[str, tuple[float, float]] = {}
                    for vp in lyr.paths:
                        for idx, pt in enumerate(vp.points):
                            pm[f"{vp.id}:{idx}"] = (pt.pos.x, pt.pos.y)
                    self._smart_rest_pts[lyr.id] = pm
                    if lyr.id not in self._smart_mainline_point_tracks:
                        self._smart_mainline_point_tracks[lyr.id] = copy.deepcopy(lyr.point_tracks)
                    lyr.point_tracks = copy.deepcopy(getattr(sa, "action_point_tracks", {}).get(lyr.id, {}))
                if getattr(lyr, "children", None):
                    _snap(lyr.children)
        _snap(layer.children)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return sa

    def create_smart_bone_pair(self) -> tuple | None:
        """Create Moho-style Left/Right Smart Bone Action pair (e.g. 'Bone 2' +90° and 'Bone 2 2' -90°)."""
        from src.core.model.bones import SmartBoneAction
        layer = self.get_selected_layer()
        if not isinstance(layer, BoneLayer):
            layer = self._find_enclosing_bone_layer(layer.id if layer else None)
        if not isinstance(layer, BoneLayer) or not self.selected_bone_id:
            return None
        bone = layer.get_bone(self.selected_bone_id)
        if bone is None:
            return None
        sa_pos = next((s for s in layer.smart_actions if s.bone_id == bone.id and s.name == bone.name), None)
        if sa_pos is None:
            sa_pos = SmartBoneAction(
                name=bone.name,
                bone_id=bone.id,
                min_angle=bone.angle,
                max_angle=bone.angle + 90.0,
                target_type="vector_morph",
            )
            layer.smart_actions.append(sa_pos)
        neg_name = f"{bone.name} 2"
        sa_neg = next((s for s in layer.smart_actions if s.bone_id == bone.id and s.name == neg_name), None)
        if sa_neg is None:
            sa_neg = SmartBoneAction(
                name=neg_name,
                bone_id=bone.id,
                min_angle=bone.angle,
                max_angle=bone.angle - 90.0,
                target_type="vector_morph",
            )
            layer.smart_actions.append(sa_neg)
        self.enter_smart_bone_action(sa_pos.name)
        return sa_pos, sa_neg

    def exit_smart_bone_action(self) -> int:
        """Save isolated SmartBoneAction tracks/deltas and restore clean Mainline tracks."""
        import copy
        if not self.editing_smart_action_id or not self._smart_edit_layer_id:
            return 0
        blayer = self.doc.find_layer(self._smart_edit_layer_id)
        if not isinstance(blayer, BoneLayer):
            self.editing_smart_action_id = None
            return 0
        sa = next((s for s in blayer.smart_actions if s.id == self.editing_smart_action_id), None)
        captured = 0
        if sa is not None:
            from src.core.interpolation.evaluator import evaluate_track
            sa.action_bone_tracks = copy.deepcopy(blayer.bone_tracks)
            sa.action_point_tracks = {}
            sa.action_layer_tracks = {}
            sa.action_switch_tracks = {}
            sa.layer_prop_deltas = {}
            sa.switch_deltas = {}
            bone = blayer.get_bone(sa.bone_id)
            eval_f = float(self.current_frame)
            tr = None
            if bone is not None:
                tr = blayer.bone_tracks.get(f"{bone.id}:angle")
                if tr and tr.keyframes:
                    eval_f = float(max(kf.frame for kf in tr.keyframes))
                ang = float(evaluate_track(tr, eval_f)) if tr else bone.angle
                if abs(ang - sa.min_angle) > 1.0:
                    sa.max_angle = ang
            sa.bone_angle_deltas = {}
            for ob in blayer.bones:
                if ob.id == sa.bone_id:
                    continue
                otr = blayer.bone_tracks.get(f"{ob.id}:angle")
                if otr and otr.keyframes:
                    o_eval = eval_f if (tr and tr.keyframes) else float(max(kf.frame for kf in otr.keyframes))
                    o_ang = float(evaluate_track(otr, o_eval))
                    d_ang = o_ang - ob.angle
                    if abs(d_ang) > 0.1:
                        sa.bone_angle_deltas[ob.id] = d_ang

            def _capture(layers: list[Layer]) -> None:
                nonlocal captured
                for lyr in layers:
                    # 1) Save & diff ALL layer tracks & properties (Light, Particle, Text, Image, Vector, Filter, Group, Audio...)
                    sa.action_layer_tracks[lyr.id] = copy.deepcopy(lyr.tracks)
                    rest_props = getattr(self, "_smart_rest_props", {}).get(lyr.id, {})
                    all_prop_names = list(dict.fromkeys(list(rest_props.keys()) + list(lyr.tracks.keys())))
                    if all_prop_names:
                        all_kf_frames = [kf.frame for t_obj in lyr.tracks.values() for kf in t_obj.keyframes]
                        lyr_eval_f = float(max(all_kf_frames)) if all_kf_frames else eval_f
                        p_deltas: dict[str, float] = {}
                        for pname in all_prop_names:
                            if pname == "visible":
                                r_val = rest_props.get("visible", 1.0)
                                cur_v = 1.0 if getattr(lyr, "visible", True) else 0.0
                                if abs(cur_v - r_val) > 0.5:
                                    p_deltas["visible"] = cur_v - r_val
                                    captured += 1
                                lyr.visible = bool(r_val >= 0.5)
                                continue
                            trk_p = lyr.tracks.get(pname)
                            raw_def = trk_p.default_value if trk_p is not None else 0.0
                            if trk_p is not None and (not isinstance(raw_def, (int, float)) or isinstance(raw_def, bool)):
                                continue
                            r_val = rest_props[pname] if pname in rest_props else float(raw_def)
                            if trk_p is not None and trk_p.keyframes:
                                ev = evaluate_track(trk_p, lyr_eval_f)
                                if not isinstance(ev, (int, float)) or isinstance(ev, bool):
                                    continue
                                cur_v = float(ev)
                            elif hasattr(lyr, pname) and isinstance(getattr(lyr, pname), (int, float)):
                                cur_v = float(getattr(lyr, pname))
                            elif trk_p is not None:
                                cur_v = float(raw_def)
                            else:
                                cur_v = r_val
                            dv = cur_v - r_val
                            if abs(dv) > 1e-4:
                                p_deltas[pname] = dv
                                captured += 1
                            if hasattr(lyr, pname) and isinstance(getattr(lyr, pname), (int, float)):
                                setattr(lyr, pname, r_val)
                        if p_deltas:
                            sa.layer_prop_deltas[lyr.id] = p_deltas
                    if lyr.id in getattr(self, "_smart_mainline_layer_tracks", {}):
                        lyr.tracks = self._smart_mainline_layer_tracks[lyr.id]

                    if isinstance(lyr, SwitchLayer):
                        sa.action_switch_tracks[lyr.id] = copy.deepcopy(lyr.active_child_track)
                        sw_tr = lyr.active_child_track
                        if sw_tr.keyframes:
                            sw_f = float(max(kf.frame for kf in sw_tr.keyframes))
                            act_cid = str(evaluate_track(sw_tr, sw_f))
                            if act_cid:
                                sa.switch_deltas[lyr.id] = act_cid
                                captured += 1
                        if lyr.id in getattr(self, "_smart_mainline_switch_tracks", {}):
                            lyr.active_child_track = self._smart_mainline_switch_tracks[lyr.id]

                    # 2) Vector point morph deltas
                    if isinstance(lyr, VectorLayer):
                        sa.action_point_tracks[lyr.id] = copy.deepcopy(lyr.point_tracks)
                        if lyr.id in self._smart_rest_pts:
                            rest_pm = self._smart_rest_pts[lyr.id]
                            deltas: dict[str, list[float]] = {}
                            for vp in lyr.paths:
                                for idx, pt in enumerate(vp.points):
                                    key = f"{vp.id}:{idx}"
                                    if key in rest_pm:
                                        rx, ry = rest_pm[key]
                                        tx = lyr.point_tracks.get(f"{vp.id}:{idx}:x")
                                        ty = lyr.point_tracks.get(f"{vp.id}:{idx}:y")
                                        pt_eval_f = eval_f
                                        if pt_eval_f == 0.0:
                                            all_f = [kf.frame for t in (tx, ty) if t for kf in t.keyframes]
                                            if all_f:
                                                pt_eval_f = float(max(all_f))
                                        cx = float(evaluate_track(tx, pt_eval_f)) if tx is not None else pt.pos.x
                                        cy = float(evaluate_track(ty, pt_eval_f)) if ty is not None else pt.pos.y
                                        dx, dy = cx - rx, cy - ry
                                        if abs(dx) > 0.1 or abs(dy) > 0.1:
                                            deltas[key] = [dx, dy]
                                            captured += 1
                                        pt.pos = Vec2(rx, ry)
                            if deltas:
                                sa.point_deltas[lyr.id] = deltas
                        if lyr.id in getattr(self, "_smart_mainline_point_tracks", {}):
                            lyr.point_tracks = self._smart_mainline_point_tracks[lyr.id]
                    if getattr(lyr, "children", None):
                        _capture(lyr.children)
            _capture(blayer.children)
        if hasattr(self, "_smart_mainline_bone_tracks"):
            blayer.bone_tracks = self._smart_mainline_bone_tracks
            del self._smart_mainline_bone_tracks
        self._smart_mainline_point_tracks = {}
        self._smart_mainline_layer_tracks = {}
        self._smart_mainline_switch_tracks = {}
        self._smart_rest_props = {}
        self.editing_smart_action_id = None
        self._smart_edit_layer_id = None
        self._smart_rest_pts = {}
        self.document_changed.emit()
        self.scene_dirty.emit()
        return captured

    def enter_regular_action(self, bone_layer_id: str, action_id: str, action_data: dict | None = None, is_library: bool = False) -> None:
        """Enter an isolated Moho Pro Action Timeline without showing or modifying Mainline."""
        import copy
        if self.editing_smart_action_id:
            self.exit_smart_bone_action()
        if self.editing_action_name:
            self.exit_regular_action()
        bl = self.doc.find_layer(bone_layer_id)
        if not isinstance(bl, BoneLayer):
            return
        self._mainline_bone_tracks_backup[bl.id] = copy.deepcopy(bl.bone_tracks)
        self._mainline_layer_tracks_backup[bl.id] = copy.deepcopy(bl.tracks)
        self._mainline_action_clips_backup[bl.id] = copy.deepcopy(getattr(bl, "action_clips", []))
        self._mainline_frame_backup = int(self.current_frame)
        bl.bone_tracks = {}
        bl.action_clips = []
        for tr in bl.tracks.values():
            tr.keyframes.clear()
        if action_data is not None:
            from src.core.rigging.actions import insert_saved_action_to_bone_layer
            insert_saved_action_to_bone_layer(bl, action_data, 0)
        elif is_library:
            from src.core.rigging.actions import apply_action_to_bone_layer
            apply_action_to_bone_layer(bl, action_id, 0, end_frame=None)
        self.editing_action_name = action_id
        self.set_frame(1 if self.doc.total_frames > 1 else 0)
        self.document_changed.emit()
        self.selection_changed.emit()
        self.scene_dirty.emit()

    def exit_regular_action(self) -> None:
        """Return from an Action Timeline to Mainline, restoring Mainline keyframes & clips."""
        if not self.editing_action_name:
            return
        for lid, saved_tracks in list(self._mainline_bone_tracks_backup.items()):
            bl = self.doc.find_layer(lid)
            if isinstance(bl, BoneLayer):
                bl.bone_tracks = saved_tracks
        for lid, saved_ltrks in list(self._mainline_layer_tracks_backup.items()):
            bl = self.doc.find_layer(lid)
            if isinstance(bl, BoneLayer):
                bl.tracks = saved_ltrks
        for lid, saved_clips in list(self._mainline_action_clips_backup.items()):
            bl = self.doc.find_layer(lid)
            if isinstance(bl, BoneLayer):
                bl.action_clips = saved_clips
        self._mainline_bone_tracks_backup.clear()
        self._mainline_layer_tracks_backup.clear()
        self._mainline_action_clips_backup.clear()
        self.editing_action_name = None
        self.set_frame(self._mainline_frame_backup)
        self.document_changed.emit()
        self.selection_changed.emit()
        self.scene_dirty.emit()

    def _find_puppet_mesh_owner(self, mesh_layer_id: str) -> Layer | None:
        """Find the ImageLayer or VectorLayer linked to *mesh_layer_id* via `mesh_layer_id`."""
        def _walk(items: list[Layer]) -> Layer | None:
            for it in items:
                if getattr(it, "mesh_layer_id", None) == mesh_layer_id and isinstance(it, (ImageLayer, VectorLayer)):
                    return it
                ch = getattr(it, "children", None)
                if ch:
                    hit = _walk(ch)
                    if hit is not None:
                        return hit
            return None
        return _walk(self.doc.layers)

    def _insert_sibling_above(self, anchor_layer_id: str, new_layer: Layer) -> bool:
        """Insert *new_layer* immediately above *anchor_layer_id* in the same parent container."""
        def _walk(items: list[Layer]) -> bool:
            for idx, it in enumerate(items):
                if it.id == anchor_layer_id:
                    items.insert(idx + 1, new_layer)
                    return True
                ch = getattr(it, "children", None)
                if ch and _walk(ch):
                    return True
            return False
        if _walk(self.doc.layers):
            return True
        self.doc.layers.append(new_layer)
        return False

    def _resolve_puppet_target_and_bone_layer(self, layer_id: str | None = None) -> tuple[Layer | None, BoneLayer | None]:
        """Resolve an Image/Vector layer for Puppet Warp plus its enclosing/active BoneLayer."""
        cand = self.doc.find_layer(layer_id) if layer_id else self.get_selected_layer()
        if isinstance(cand, VectorLayer) and getattr(cand, "mesh_enabled", False):
            owner = self._find_puppet_mesh_owner(cand.id)
            if owner is not None:
                cand = owner
        if isinstance(cand, BoneLayer):
            def _pick_child(items: list[Layer]) -> Layer | None:
                for it in reversed(items):
                    if isinstance(it, (ImageLayer, VectorLayer)) and not getattr(it, "mesh_enabled", False) and getattr(it, "puppet_mesh", None) is not None:
                        return it
                for it in reversed(items):
                    if isinstance(it, (ImageLayer, VectorLayer)) and not getattr(it, "mesh_enabled", False) and it.visible:
                        return it
                    ch = getattr(it, "children", None)
                    if ch:
                        hit = _pick_child(ch)
                        if hit is not None:
                            return hit
                return None
            cand = _pick_child(cand.children)
        if not isinstance(cand, (ImageLayer, VectorLayer)) or getattr(cand, "mesh_enabled", False):
            return None, None
        return cand, self._find_bone_layer_for_layer(cand)

    def ensure_puppet_companion_mesh_layer(
        self,
        layer_id: str | None = None,
        *,
        auto_bind: bool = True,
        sync_existing: bool = False,
    ) -> VectorLayer | None:
        """Auto-create/link a companion TriMesh layer directly above the Puppet Warp target (like Create Grid Mesh)."""
        from src.core.rigging.puppet_warp import puppet_mesh_to_vector_mesh_layer

        target, bone_layer = self._resolve_puppet_target_and_bone_layer(layer_id)
        if target is None:
            return None

        existing = self.doc.find_layer(target.mesh_layer_id) if getattr(target, "mesh_layer_id", None) else None
        if not isinstance(existing, VectorLayer) or not getattr(existing, "mesh_enabled", False):
            # Adopt any existing unlinked sibling `Puppet Mesh (<target.name>)` instead of creating duplicates
            expected_name = f"Puppet Mesh ({target.name})"
            enclosing_bl = self._find_enclosing_bone_layer(target.id)
            container = enclosing_bl.children if enclosing_bl is not None else self.doc.layers
            existing = next(
                (
                    it
                    for it in container
                    if isinstance(it, VectorLayer)
                    and getattr(it, "mesh_enabled", False)
                    and it.name == expected_name
                    and self._find_puppet_mesh_owner(it.id) is None
                ),
                None,
            )
            if existing is not None:
                target.mesh_layer_id = existing.id

        if isinstance(existing, VectorLayer) and getattr(existing, "mesh_enabled", False):
            self._sync_companion_mesh_transform(target, existing)
            if sync_existing:
                self.sync_puppet_companion_mesh_layer(target.id, auto_bind=auto_bind)
            return existing

        enclosing_only = self._find_enclosing_bone_layer(target.id)
        eff_bl = enclosing_only if (enclosing_only is not None and enclosing_only.bones) else None
        will_auto_bind = bool(auto_bind and eff_bl is not None)
        # If target was rigid-bound to a single bone and we are switching it to flexi-bound mesh points,
        # unbind rigid bone FIRST (preserving world transform!) so auto_bind uses BoneLayer-space coords!
        if will_auto_bind and getattr(target, "bound_bone_id", None):
            self._reparent_into_bone_layer_preserving_world(target, eff_bl, clear_rigid_bind=True)
        mesh_layer = puppet_mesh_to_vector_mesh_layer(
            target,
            bone_layer=eff_bl,
            frame=float(self.current_frame),
            auto_bind=will_auto_bind,
        )
        if mesh_layer is None:
            return None

        self._insert_sibling_above(target.id, mesh_layer)
        target.mesh_layer_id = mesh_layer.id
        self._sync_companion_mesh_transform(target, mesh_layer, copy_bound_bone=not will_auto_bind)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return mesh_layer

    def sync_puppet_companion_mesh_layer(self, layer_id: str | None = None, *, auto_bind: bool = True) -> bool:
        """Rebuild the companion `TriMesh:Puppet` layer points & triangles to match `target.puppet_mesh`."""
        from src.core.rigging.puppet_warp import puppet_mesh_to_vector_mesh_layer

        target, bone_layer = self._resolve_puppet_target_and_bone_layer(layer_id)
        if target is None or not getattr(target, "mesh_layer_id", None):
            return False
        existing = self.doc.find_layer(target.mesh_layer_id)
        if not isinstance(existing, VectorLayer) or not getattr(existing, "mesh_enabled", False):
            return False
        if existing.paths and not str(existing.paths[0].name or "").startswith("TriMesh:Puppet"):
            self._sync_companion_mesh_transform(target, existing)
            if auto_bind and bone_layer is not None and bone_layer.bones:
                auto_bind_vector_layer_to_bones(existing, bone_layer)
            return True
        self._sync_companion_mesh_transform(target, existing)
        eff_bl = self._find_enclosing_bone_layer(target.id) or bone_layer
        rebuilt = puppet_mesh_to_vector_mesh_layer(
            target,
            bone_layer=eff_bl,
            frame=float(self.current_frame),
            auto_bind=bool(auto_bind and eff_bl is not None and eff_bl.bones),
        )
        if rebuilt is None:
            return False
        existing.paths = rebuilt.paths
        existing.point_tracks.clear()
        self.scene_dirty.emit()
        return True

    def auto_bind_puppet_pins_to_bones(self, layer_id: str | None = None) -> int:
        """Bind every PuppetPin on the target layer's PuppetMesh to its nearest Bone without jumping."""
        from src.core.rigging.puppet_warp import auto_bind_puppet_pins_to_bones as _bind_pins

        target, bone_layer = self._resolve_puppet_target_and_bone_layer(layer_id)
        if target is None or bone_layer is None or not bone_layer.bones:
            return 0
        own_tx = self.begin_undo_transaction("Auto-Bind Puppet Pins to Bones")
        self._reparent_into_bone_layer_preserving_world(target, bone_layer, clear_rigid_bind=True)
        mesh_id = getattr(target, "mesh_layer_id", None)
        mesh_lyr = self.doc.find_layer(mesh_id) if mesh_id else None
        if isinstance(mesh_lyr, VectorLayer) and getattr(mesh_lyr, "mesh_enabled", False):
            if self._find_enclosing_bone_layer(mesh_lyr.id) is not bone_layer:
                prev_b = self.selected_bone_id
                prev_bs = list(self.selected_bone_ids)
                self.move_layer_into(mesh_lyr.id, bone_layer.id)
                if prev_b:
                    self.selected_bone_id = prev_b
                    self.selected_bone_ids = prev_bs or [prev_b]
            self._sync_companion_mesh_transform(target, mesh_lyr)
        count = _bind_pins(target, bone_layer)
        if own_tx:
            self.commit_undo_transaction()
        self.selection_changed.emit()
        self.scene_dirty.emit()
        return count

    def convert_puppet_mesh_to_bone_mesh(
        self,
        layer_id: str | None = None,
        auto_bind: bool = True,
    ) -> VectorLayer | None:
        """Select & auto-bind the companion TriMesh layer above *target* and open Bind Points with 0px jump."""
        from src.core.model.types import ToolType

        target, bone_layer = self._resolve_puppet_target_and_bone_layer(layer_id)
        if target is None:
            return None
        own_tx = self.begin_undo_transaction("Convert Puppet Mesh to Bone TriMesh")
        prev_bone_id = self.selected_bone_id
        if bone_layer is not None:
            self._reparent_into_bone_layer_preserving_world(target, bone_layer, clear_rigid_bind=True)
        mesh_layer = self.ensure_puppet_companion_mesh_layer(
            target.id,
            auto_bind=False,
            sync_existing=False,
        )
        if mesh_layer is None:
            if own_tx:
                self._undo_tx = None
            return None
        if bone_layer is not None and self._find_enclosing_bone_layer(mesh_layer.id) is not bone_layer:
            # Keep mesh_layer positioned directly above target inside bone_layer
            def _pop_lyr(items: list[Layer], lid: str) -> bool:
                for i, it in enumerate(items):
                    if it.id == lid:
                        items.pop(i)
                        return True
                    ch = getattr(it, "children", None)
                    if ch and _pop_lyr(ch, lid):
                        return True
                return False

            _pop_lyr(self.doc.layers, mesh_layer.id)
            self._insert_sibling_above(target.id, mesh_layer)
        mesh_layer.bound_bone_id = None
        self._sync_companion_mesh_transform(target, mesh_layer)
        self.sync_puppet_companion_mesh_layer(target.id, auto_bind=bool(auto_bind and bone_layer is not None and bone_layer.bones))
        if getattr(target, "puppet_mesh", None) is not None and not target.puppet_mesh.pins:
            target.puppet_mesh.enabled = False
        self.select_layer(mesh_layer.id)
        if prev_bone_id and bone_layer is not None and bone_layer.get_bone(prev_bone_id) is not None:
            self.selected_bone_id = prev_bone_id
            if prev_bone_id not in self.selected_bone_ids:
                self.selected_bone_ids = [prev_bone_id]
        self.set_tool(ToolType.BIND_POINTS if (bone_layer is not None and bone_layer.bones) else ToolType.TRANSFORM_POINTS)
        if own_tx:
            self.commit_undo_transaction()
        self.document_changed.emit()
        self.scene_dirty.emit()
        return mesh_layer
