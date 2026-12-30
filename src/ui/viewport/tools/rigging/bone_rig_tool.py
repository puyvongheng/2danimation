"""Bone rigging, posing, IK, point binding, and Force Dynamics viewport tools."""

from __future__ import annotations

import copy
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPainterPath, QPen, QPolygonF

from src.core.interpolation.evaluator import evaluate_layer_transform, evaluate_track
from src.core.math.ik import clamp_angle_deg
from src.core.math.vec2 import Vec2, normalize_angle_deg
from src.core.model.keyframes import Keyframe, KeyframeTrack
from src.core.model.layers import BoneLayer, Layer, VectorLayer
from src.core.model.types import ToolType
from src.core.rigging.solver import normalize_angle_deg as rig_norm_deg, solve_bone_layer_poses
from src.ui.viewport.tools.base import BaseViewportTool


class RiggingToolMixin:
    """ViewportWidget mixin owning bone hit-testing, picking, moving/resizing/rotating, and binding."""

    def _bind_selected_points_action(self) -> bool:
        """Bind selected vector points, Puppet Pins, OR selected object layer(s) to the active bone."""
        bl = self._find_active_bone_layer()
        bid = self._state.selected_bone_id
        if not isinstance(bl, BoneLayer) or not bid:
            return False
        bound_any = False
        sel_pins: set[str] = set(getattr(self, "_selected_bind_pin_ids", set()) or set())
        if sel_pins:
            owner = self._get_puppet_target_layer(ensure_mesh=False)
            pm = getattr(owner, "puppet_mesh", None) if owner is not None else None
            if owner is not None and pm is not None:
                self._state.begin_undo_transaction("Bind Puppet Pins to Bone")
                for pin in pm.pins:
                    if pin.id in sel_pins:
                        pin.bound_bone_id = bid
                        bound_any = True
                if bound_any:
                    pm.enabled = True
                    owner.bound_bone_id = None
                self._state.commit_undo_transaction()
                self._state.scene_dirty.emit()
        vlayer = self._get_editable_vector_layer()
        if isinstance(vlayer, VectorLayer) and self._selected_vector_points:
            pts = set(self._selected_vector_points)
            count = self._state.bind_point_subset_to_bone(vlayer.id, pts, bl.id, bid)
            self._editing_vector_layer_id = vlayer.id
            self._selected_vector_points = pts
            self.update()
            return count > 0 or bound_any
        if bound_any:
            self.update()
            return True
        # When editing a mesh_enabled deformer layer with 0 selected points/pins, do NOT fall back to rigid Bind Layer
        if isinstance(vlayer, VectorLayer) and getattr(vlayer, "mesh_enabled", False):
            return False
        obj_layers = self._state.get_selected_object_layers()
        if obj_layers:
            any_ok = False
            for obj in obj_layers:
                if self._state.bind_layer_to_specific_bone(obj.id, bl.id, bid):
                    any_ok = True
            self.update()
            return any_ok
        return False

    def _unbind_selected_points_action(self) -> bool:
        """Unbind selected vector points, Puppet Pins, OR selected object layer(s) from bones."""
        bl = self._find_active_bone_layer()
        if not isinstance(bl, BoneLayer):
            return False
        unbound_any = False
        sel_pins: set[str] = set(getattr(self, "_selected_bind_pin_ids", set()) or set())
        if sel_pins:
            owner = self._get_puppet_target_layer(ensure_mesh=False)
            pm = getattr(owner, "puppet_mesh", None) if owner is not None else None
            if owner is not None and pm is not None:
                self._state.begin_undo_transaction("Unbind Puppet Pins")
                for pin in pm.pins:
                    if pin.id in sel_pins and pin.bound_bone_id is not None:
                        pin.bound_bone_id = None
                        unbound_any = True
                self._state.commit_undo_transaction()
                self._state.scene_dirty.emit()
        vlayer = self._get_editable_vector_layer()
        if isinstance(vlayer, VectorLayer) and self._selected_vector_points:
            pts = set(self._selected_vector_points)
            count = self._state.bind_point_subset_to_bone(vlayer.id, pts, bl.id, None)
            self._editing_vector_layer_id = vlayer.id
            self._selected_vector_points = pts
            self.update()
            return count > 0 or unbound_any
        if unbound_any:
            self.update()
            return True
        obj_layers = self._state.get_selected_object_layers()
        if obj_layers:
            any_ok = False
            for obj in obj_layers:
                if self._state.bind_layer_to_specific_bone(obj.id, bl.id, None):
                    any_ok = True
            self.update()
            return any_ok
        return False

    def _find_active_bone_layer(self) -> BoneLayer | None:
        layer = self._state.get_selected_layer()
        if isinstance(layer, BoneLayer):
            return layer
        if layer is not None:
            enc = self._state._find_enclosing_bone_layer(layer.id)
            if enc is not None:
                return enc
        return next((l for l in self._state.doc.layers if isinstance(l, BoneLayer)), None)

    def _hit_test_any_bone(self, stage_pt: Vec2) -> tuple[BoneLayer, str] | None:
        thresh = 14.0 / max(0.1, self._view_zoom)
        best: tuple[float, BoneLayer, str] | None = None

        def _walk(layers: list[Layer]) -> None:
            nonlocal best
            for lyr in reversed(layers):
                if not lyr.visible:
                    continue
                if isinstance(lyr, BoneLayer) and lyr.bones:
                    tf = evaluate_layer_transform(lyr, float(self._state.current_frame))
                    local_pt = Vec2(stage_pt.x - tf.x, stage_pt.y - tf.y)
                    poses = self._geom.get_cached_bone_poses(lyr, float(self._state.current_frame), use_rest_pose=False)
                    for bid, pose in poses.items():
                        if pose.bone.shy:
                            continue
                        a, b = pose.origin, pose.tip
                        ab = b - a
                        l2 = ab.x * ab.x + ab.y * ab.y
                        t = 0.0 if l2 <= 1e-6 else max(0.0, min(1.0, ((local_pt.x - a.x) * ab.x + (local_pt.y - a.y) * ab.y) / l2))
                        d = local_pt.distance_to(Vec2(a.x + ab.x * t, a.y + ab.y * t))
                        if d < thresh and (best is None or d < best[0]):
                            best = (d, lyr, bid)
                if getattr(lyr, "children", None):
                    _walk(lyr.children)

        _walk(self._state.doc.layers)
        return (best[1], best[2]) if best is not None else None

    def _pick_bone_at(self, stage_pt: Vec2, append: bool = False) -> None:
        layer = self._find_active_bone_layer()
        if layer is None:
            return
        inv, inv_ok = self._get_layer_world_qtransform(layer, float(self._state.current_frame)).inverted()
        if not inv_ok:
            return
        lp_q = inv.map(QPointF(stage_pt.x, stage_pt.y))
        local_pt = Vec2(lp_q.x(), lp_q.y())
        poses = self._geom.get_cached_bone_poses(layer, float(self._state.current_frame), use_rest_pose=False)
        best_id = None
        best_d = 18.0 / max(0.1, self._view_zoom)
        for bid, pose in poses.items():
            a, b = pose.origin, pose.tip
            ab = b - a
            l2 = ab.x * ab.x + ab.y * ab.y
            t = 0.0 if l2 <= 1e-6 else max(0.0, min(1.0, ((local_pt.x - a.x) * ab.x + (local_pt.y - a.y) * ab.y) / l2))
            d = local_pt.distance_to(Vec2(a.x + ab.x * t, a.y + ab.y * t))
            if d < best_d:
                best_d = d
                best_id = bid
        if best_id:
            self._state.select_bone(best_id, append=append)
        elif not append:
            self._state.selected_bone_id = None
            self._state.selected_bone_ids = []

    def _hit_test_selected_bone_base(self, stage_pt: Vec2) -> bool:
        bid = self._state.selected_bone_id
        layer = self._find_active_bone_layer()
        if not bid or layer is None:
            return False
        tf = evaluate_layer_transform(layer, float(self._state.current_frame))
        local_pt = Vec2(stage_pt.x - tf.x, stage_pt.y - tf.y)
        poses = solve_bone_layer_poses(layer, self._state.current_frame)
        pose = poses.get(bid)
        if pose is None or pose.bone.locked:
            return False
        thresh = 14.0 / max(0.1, self._view_zoom)
        if pose.bone.is_pin:
            return local_pt.distance_to(pose.origin) <= thresh
        base_pt = pose.origin + (pose.tip - pose.origin) * 0.08
        return local_pt.distance_to(base_pt) <= thresh or local_pt.distance_to(pose.origin) <= thresh

    def _move_bone_base_toward(self, layer: BoneLayer, bone_id: str, stage_pt: Vec2, snap: bool = True, emit_dirty: bool = True) -> None:
        if self._bone_drag_start_pos is None:
            return
        bone = layer.get_bone(bone_id)
        if bone is None or bone.locked:
            return
        delta = stage_pt - self._drag_start_stage
        poses = solve_bone_layer_poses(layer, self._state.current_frame)
        snap_thresh = 12.0 / max(0.1, self._view_zoom)
        if bone.parent_id and bone.parent_id in poses:
            delta = delta.rotated_deg(-poses[bone.parent_id].world_angle)
            new_pos = self._bone_drag_start_pos + delta
            if snap and new_pos.length() <= snap_thresh:
                new_pos = Vec2(0.0, 0.0)
        else:
            new_pos = self._bone_drag_start_pos + delta
            if snap:
                for oid, opose in poses.items():
                    if oid == bone_id:
                        continue
                    if new_pos.distance_to(opose.tip) <= snap_thresh:
                        new_pos = Vec2(opose.tip.x, opose.tip.y)
                        break
                    if new_pos.distance_to(opose.origin) <= snap_thresh:
                        new_pos = Vec2(opose.origin.x, opose.origin.y)
                        break
        self._state.set_bone_position(layer, bone_id, new_pos.x, new_pos.y, emit_dirty=emit_dirty)

    def _hit_test_selected_bone_tip(self, stage_pt: Vec2) -> bool:
        bid = self._state.selected_bone_id
        layer = self._find_active_bone_layer()
        if not bid or layer is None:
            return False
        tf = evaluate_layer_transform(layer, float(self._state.current_frame))
        local_pt = Vec2(stage_pt.x - tf.x, stage_pt.y - tf.y)
        poses = solve_bone_layer_poses(layer, self._state.current_frame)
        pose = poses.get(bid)
        if pose is None or pose.bone.is_pin or pose.bone.locked:
            return False
        thresh = 14.0 / max(0.1, self._view_zoom)
        tip_dot = pose.origin + (pose.tip - pose.origin) * 0.92
        return local_pt.distance_to(pose.tip) <= thresh or local_pt.distance_to(tip_dot) <= thresh

    def _resize_bone_tip_toward(self, layer: BoneLayer, bone_id: str, stage_pt: Vec2, emit_dirty: bool = True) -> None:
        tf = evaluate_layer_transform(layer, float(self._state.current_frame))
        local_pt = Vec2(stage_pt.x - tf.x, stage_pt.y - tf.y)
        poses = solve_bone_layer_poses(layer, self._state.current_frame)
        pose = poses.get(bone_id)
        if pose is None or pose.bone.is_pin or pose.bone.locked:
            return
        new_len = max(8.0, local_pt.distance_to(pose.origin))
        self._state.set_bone_length(layer, bone_id, new_len, emit_dirty=emit_dirty)

    def _collect_bones_matching(self, predicate) -> None:
        """Select all non-shy bones in the active BoneLayer whose segment matches *predicate(world_pts)*."""
        bl = self._find_active_bone_layer()
        if not isinstance(bl, BoneLayer):
            return
        frame = float(self._state.current_frame)
        poses = solve_bone_layer_poses(bl, frame)
        qtf = self._get_layer_world_qtransform(bl, frame)
        sel = list(self._marquee_base_bones)
        for bid, pose in poses.items():
            if pose.bone.shy:
                continue
            p_a = qtf.map(QPointF(pose.origin.x, pose.origin.y))
            p_b = qtf.map(QPointF(pose.tip.x, pose.tip.y))
            dx, dy = p_b.x() - p_a.x(), p_b.y() - p_a.y()
            samples = (
                p_a,
                QPointF(p_a.x() + 0.25 * dx, p_a.y() + 0.25 * dy),
                QPointF(p_a.x() + 0.50 * dx, p_a.y() + 0.50 * dy),
                QPointF(p_a.x() + 0.75 * dx, p_a.y() + 0.75 * dy),
                p_b,
            )
            if any(predicate(pt) for pt in samples):
                if bid not in sel:
                    sel.append(bid)
        self._state.selected_bone_ids = sel
        self._state.selected_bone_id = sel[-1] if sel else None
        self._state.selection_changed.emit()

    def _update_marquee_bone_selection(self, p0: Vec2, p1: Vec2) -> None:
        rect = QRectF(min(p0.x, p1.x), min(p0.y, p1.y), abs(p1.x - p0.x), abs(p1.y - p0.y))
        self._collect_bones_matching(rect.contains)

    def _update_lasso_bone_selection(self) -> None:
        if len(self._lasso_points) < 3:
            return
        poly = QPolygonF([QPointF(p.x, p.y) for p in self._lasso_points])
        self._collect_bones_matching(lambda pt: poly.containsPoint(pt, Qt.FillRule.OddEvenFill))

    def _rotate_bone_toward(self, layer: BoneLayer, bone_id: str, stage_pt: Vec2, emit_dirty: bool = True, snap_45: bool = False) -> None:
        tf = evaluate_layer_transform(layer, float(self._state.current_frame))
        local_pt = Vec2(stage_pt.x - tf.x, stage_pt.y - tf.y)
        poses = solve_bone_layer_poses(layer, self._state.current_frame)
        if bone_id not in poses:
            return
        pose = poses[bone_id]
        if pose.bone.locked:
            return
        if pose.bone.is_pin:
            if pose.bone.parent_id and pose.bone.parent_id in poses:
                p_pose = poses[pose.bone.parent_id]
                new_local = (local_pt - p_pose.tip).rotated_deg(-p_pose.world_angle)
            else:
                new_local = local_pt
            self._state.set_bone_position(layer, bone_id, new_local.x, new_local.y, emit_dirty=emit_dirty)
            return
        target_world_angle = math.degrees(math.atan2(local_pt.y - pose.origin.y, local_pt.x - pose.origin.x))
        if snap_45:
            target_world_angle = round(target_world_angle / 45.0) * 45.0
        if pose.bone.independent_angle or not pose.bone.parent_id or pose.bone.parent_id not in poses:
            local_ang = normalize_angle_deg(target_world_angle)
        else:
            p_pose = poses[pose.bone.parent_id]
            delta = normalize_angle_deg(target_world_angle - p_pose.world_angle)
            local_ang = -delta if bool(p_pose.flip_h ^ p_pose.flip_v) else delta
        local_ang = clamp_angle_deg(local_ang, pose.bone.min_angle, pose.bone.max_angle)
        self._state.set_bone_angle(layer, bone_id, local_ang, emit_dirty=emit_dirty)


class BoneRiggingTool(BaseViewportTool):
    """Handles Add/Select/Pose/IK/Strength/Offset/Reparent/Sketch Bone, Bind Points, and Force Dynamics."""

    handled_tools = (
        ToolType.ADD_BONE,
        ToolType.SELECT_BONE,
        ToolType.POSE_BONE,
        ToolType.IK_POSE,
        ToolType.BONE_STRENGTH,
        ToolType.OFFSET_BONE,
        ToolType.REPARENT_BONE,
        ToolType.SKETCH_BONES,
        ToolType.BIND_POINTS,
        ToolType.FORCE,
    )

    def on_hover(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.POSE_BONE:
            if vp._hit_test_selected_bone_base(stage_pt):
                vp._apply_hover_cursor("PIVOT")
            elif vp._hit_test_selected_bone_tip(stage_pt):
                vp._apply_hover_cursor("TL")
            elif vp._hit_test_any_bone(stage_pt) is not None or self.state.selected_bone_id is not None:
                vp._apply_hover_cursor("ROT")
            else:
                vp._apply_hover_cursor(None)
            return True
        return False

    def on_press(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.BIND_POINTS:
            vp._press_select_or_bind_points(event, stage_pt, tool)
            return True

        if tool == ToolType.SKETCH_BONES:
            vp._prev_stage_pt = stage_pt
            p0 = vp._last_tablet_pressure if vp._last_tablet_pressure is not None else 0.65
            vp._brush_temp_mode = None
            if event.modifiers() & Qt.KeyboardModifier.AltModifier:
                vp._brush_temp_mode = "pick_bone"
                vp._brush_points = []
                vp._brush_pressures = []
                vp._pick_bone_at(stage_pt, append=False)
            else:
                vp._brush_points = [stage_pt]
                vp._brush_pressures = [p0]
                vp._brush_raw_pt = stage_pt
            return True

        if tool == ToolType.SELECT_BONE:
            vp._drag_bone_tip = False
            vp._bone_drag_handle = None
            mods = event.modifiers()
            ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
            shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)
            prev_sel = list(self.state.selected_bone_ids)
            if not ctrl:
                if not shift:
                    self.state.selected_bone_id = None
                vp._pick_bone_at(stage_pt, append=shift)
            if ctrl or self.state.selected_bone_id is None:
                vp._active_lasso_drag = bool(getattr(self.state, "bone_lasso_mode", False) ^ ctrl)
                vp._lasso_points = [stage_pt] if vp._active_lasso_drag else []
                vp._marquee_selecting_bones = True
                vp._marquee_base_bones = list(prev_sel) if shift else []
                if not shift:
                    self.state.selected_bone_ids = []
                    self.state.selected_bone_id = None
                    self.state.selection_changed.emit()
            vp.update()
            return True

        if tool in (ToolType.BONE_STRENGTH, ToolType.OFFSET_BONE, ToolType.POSE_BONE, ToolType.IK_POSE):
            layer = vp._find_active_bone_layer()
            if tool == ToolType.POSE_BONE and vp._hit_test_selected_bone_base(stage_pt):
                vp._drag_bone_tip = False
                vp._bone_drag_handle = "base"
            elif tool == ToolType.POSE_BONE and vp._hit_test_selected_bone_tip(stage_pt):
                vp._drag_bone_tip = True
                vp._bone_drag_handle = "tip"
            else:
                vp._drag_bone_tip = False
                vp._bone_drag_handle = "rotate"
                mods = event.modifiers()
                ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
                shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)
                append = bool(mods & (Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.ControlModifier))
                prev_sel = list(self.state.selected_bone_ids)
                if tool == ToolType.BONE_STRENGTH and ctrl:
                    vp._active_lasso_drag = bool(getattr(self.state, "bone_lasso_mode", False) ^ ctrl)
                    vp._lasso_points = [stage_pt] if vp._active_lasso_drag else []
                    vp._marquee_selecting_bones = True
                    vp._marquee_base_bones = list(prev_sel) if shift else []
                    if not shift:
                        self.state.selected_bone_ids = []
                        self.state.selected_bone_id = None
                        self.state.selection_changed.emit()
                    vp.update()
                    return True
                vp._pick_bone_at(stage_pt, append=append)
                hit_bid = self.state.selected_bone_id
                if tool == ToolType.BONE_STRENGTH and hit_bid is None:
                    vp._active_lasso_drag = bool(getattr(self.state, "bone_lasso_mode", False))
                    vp._lasso_points = [stage_pt] if vp._active_lasso_drag else []
                    vp._marquee_selecting_bones = True
                    vp._marquee_base_bones = list(prev_sel) if shift else []
                    if not shift:
                        self.state.selected_bone_ids = []
                        self.state.selected_bone_id = None
                        self.state.selection_changed.emit()
                    vp.update()
                    return True
                if (
                    tool == ToolType.IK_POSE
                    and layer is not None
                    and hit_bid
                    and not (event.modifiers() & Qt.KeyboardModifier.AltModifier)
                ):
                    hb = layer.get_bone(hit_bid)
                    tgt_id = getattr(hb, "target_bone_id", None) if hb is not None else None
                    if not tgt_id and hb is not None:
                        ch_tgts = [cb.target_bone_id for cb in layer.bones if cb.parent_id == hb.id and cb.target_bone_id]
                        if len(ch_tgts) == 1:
                            tgt_id = ch_tgts[0]
                    if tgt_id and layer.get_bone(tgt_id) is not None:
                        hit_bid = tgt_id
                        self.state.selected_bone_id = tgt_id
                        self.state.selected_bone_ids = [tgt_id]
                        self.state.selection_changed.emit()
                if not append and hit_bid and hit_bid in prev_sel and len(prev_sel) > 1:
                    self.state.selected_bone_ids = prev_sel
                    self.state.selected_bone_id = hit_bid
                    self.state.selection_changed.emit()
            b = layer.get_bone(self.state.selected_bone_id) if (layer is not None and self.state.selected_bone_id) else None
            if layer is not None and b is not None:
                if tool == ToolType.IK_POSE and self.state.current_frame == 0:
                    bones_snap = {bn.id: (bn.position.x, bn.position.y, bn.angle) for bn in layer.bones}
                    tracks_snap = copy.deepcopy(layer.bone_tracks)
                    vp._ik_test_mode_snapshot = (layer, bones_snap, tracks_snap)
                    vp._hud_text = "Frame 0 Test Mode — Release to snap back (Use Transform Bone [T] to edit rig)"
                else:
                    vp._ik_test_mode_snapshot = None
                fr = float(self.state.current_frame)
                bx = float(evaluate_track(layer.bone_tracks[f"{b.id}:x"], fr)) if f"{b.id}:x" in layer.bone_tracks else b.position.x
                by = float(evaluate_track(layer.bone_tracks[f"{b.id}:y"], fr)) if f"{b.id}:y" in layer.bone_tracks else b.position.y
                vp._bone_drag_start_pos = Vec2(bx, by)
                vp._bone_drag_start_strength = float(b.strength)
                sel_ids_s = list(self.state.selected_bone_ids or [b.id])
                if b.id not in sel_ids_s:
                    sel_ids_s.append(b.id)
                vp._bone_drag_start_strengths = {
                    bid: float(bn.strength)
                    for bid in sel_ids_s
                    if (bn := layer.get_bone(bid)) is not None and not bn.locked
                }
                vp._bone_drag_start_offset = Vec2(float(b.offset_x), float(b.offset_y))
                tf0 = evaluate_layer_transform(layer, fr)
                loc0 = Vec2(stage_pt.x - tf0.x, stage_pt.y - tf0.y)
                poses0 = solve_bone_layer_poses(layer, fr)
                if b.id in poses0:
                    p0 = poses0[b.id]
                    vp._ik_drag_tip_offset = p0.tip - loc0
                    click_ang = math.degrees(math.atan2(loc0.y - p0.origin.y, loc0.x - p0.origin.x))
                    vp._bone_rot_angle_offset = normalize_angle_deg(p0.world_angle - click_ang)
                else:
                    vp._ik_drag_tip_offset = Vec2(0.0, 0.0)
                    vp._bone_rot_angle_offset = 0.0
            return True

        if tool == ToolType.REPARENT_BONE:
            mods = event.modifiers()
            prev_ids = list(self.state.selected_bone_ids or ([] if not self.state.selected_bone_id else [self.state.selected_bone_id]))
            vp._reparent_prev_selected = self.state.selected_bone_id
            vp._reparent_prev_selected_ids = prev_ids
            if mods & Qt.KeyboardModifier.ControlModifier:
                vp._marquee_selecting_bones = True
                vp._active_lasso_drag = True
                vp._lasso_points = [stage_pt]
                vp._marquee_base_bones = set(prev_ids) if (mods & Qt.KeyboardModifier.ShiftModifier) else set()
                vp._reparent_child_id = None
                vp.update()
                return True
            is_append = bool(mods & (Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.AltModifier))
            if is_append:
                vp._pick_bone_at(stage_pt, append=True)
                vp._reparent_child_id = self.state.selected_bone_id
                return True
            self.state.selected_bone_id = None
            vp._pick_bone_at(stage_pt, append=False)
            hit_bid = self.state.selected_bone_id
            vp._reparent_child_id = hit_bid
            if hit_bid and hit_bid in prev_ids and len(prev_ids) > 1:
                self.state.selected_bone_ids = prev_ids
                self.state.selected_bone_id = hit_bid
                self.state.selection_changed.emit()
            return True

        if tool in (ToolType.ADD_BONE, ToolType.FORCE):
            return True

        return False

    def on_move(self, event: QMouseEvent, stage_pt: Vec2, delta_stage: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.BIND_POINTS:
            vp._move_point_marquee_or_lasso(event, stage_pt)
            return True

        if tool == ToolType.REPARENT_BONE and vp._marquee_selecting_bones and vp._active_lasso_drag:
            layer = vp._find_active_bone_layer()
            if layer is not None:
                if not vp._lasso_points or vp._lasso_points[-1].distance_to(stage_pt) >= 2.0 / max(0.1, vp._view_zoom):
                    vp._lasso_points.append(stage_pt)
                vp._update_lasso_bone_selection()
                vp.update()
            return True

        if tool == ToolType.SKETCH_BONES:
            vp._brush_raw_pt = stage_pt
            p_val = vp._last_tablet_pressure if vp._last_tablet_pressure is not None else 0.72
            if vp._brush_points:
                if vp._brush_points[-1].distance_to(stage_pt) > 2.2:
                    vp._brush_points.append(stage_pt)
                    vp._brush_pressures.append(p_val)
            else:
                vp._brush_points.append(stage_pt)
                vp._brush_pressures.append(p_val)
            vp.update()
            return True

        if tool == ToolType.SELECT_BONE:
            if not vp._marquee_selecting_bones and (event.position() - vp._drag_start_screen).manhattanLength() >= 3.0:
                mods = event.modifiers()
                ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
                shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)
                vp._active_lasso_drag = bool(getattr(self.state, "bone_lasso_mode", False) ^ ctrl)
                vp._lasso_points = [vp._drag_start_stage, stage_pt] if vp._active_lasso_drag else []
                vp._marquee_selecting_bones = True
                vp._marquee_base_bones = list(self.state.selected_bone_ids) if shift else []
            if vp._marquee_selecting_bones:
                if vp._active_lasso_drag:
                    if not vp._lasso_points or vp._lasso_points[-1].distance_to(stage_pt) >= 2.0 / max(0.1, vp._view_zoom):
                        vp._lasso_points.append(stage_pt)
                    vp._update_lasso_bone_selection()
                else:
                    vp._update_marquee_bone_selection(vp._drag_start_stage, stage_pt)
            vp.update()
            return True

        if tool == ToolType.POSE_BONE and self.state.selected_bone_id:
            layer = vp._find_active_bone_layer()
            if layer is not None:
                mods = event.modifiers()
                b_cur = layer.get_bone(self.state.selected_bone_id)
                is_pin_b = bool(b_cur and (b_cur.is_pin or b_cur.length <= 4.0))
                alt_held = bool(mods & Qt.KeyboardModifier.AltModifier)
                ctrl_held = bool(mods & Qt.KeyboardModifier.ControlModifier)
                shift_held = bool(mods & Qt.KeyboardModifier.ShiftModifier)
                if ctrl_held or vp._drag_bone_tip:
                    vp._resize_bone_tip_toward(layer, self.state.selected_bone_id, stage_pt, emit_dirty=False)
                elif ((alt_held and not is_pin_b) or (is_pin_b and not alt_held) or vp._bone_drag_handle == "base") and vp._bone_drag_start_pos is not None:
                    vp._move_bone_base_toward(layer, self.state.selected_bone_id, stage_pt, emit_dirty=False)
                else:
                    vp._rotate_bone_toward(layer, self.state.selected_bone_id, stage_pt, emit_dirty=False, snap_45=shift_held)
                vp._scene_rev += 1
                self.state.live_transform_changed.emit()
                vp.update()
            return True

        if tool == ToolType.IK_POSE and self.state.selected_bone_id:
            layer = vp._find_active_bone_layer()
            if layer is not None:
                bone = next((b for b in layer.bones if b.id == self.state.selected_bone_id), None)
                is_smart_dial = (
                    bone is not None
                    and bone.parent_id is None
                    and not any(ob.target_bone_id == bone.id for ob in layer.bones)
                    and (
                        any(getattr(sa, "bone_id", None) == bone.id for sa in getattr(layer, "smart_actions", []))
                        or "smart" in bone.name.lower()
                    )
                )
                if (event.modifiers() & Qt.KeyboardModifier.AltModifier) or is_smart_dial:
                    vp._rotate_bone_toward(layer, self.state.selected_bone_id, stage_pt, emit_dirty=False)
                elif bone is not None and bone.parent_id is None:
                    vp._move_bone_base_toward(layer, self.state.selected_bone_id, stage_pt, emit_dirty=False)
                else:
                    tf = evaluate_layer_transform(layer, float(self.state.current_frame))
                    tip_off = getattr(vp, "_ik_drag_tip_offset", None) or Vec2(0.0, 0.0)
                    target_local = Vec2(stage_pt.x - tf.x + tip_off.x, stage_pt.y - tf.y + tip_off.y)
                    self.state.apply_ik_pose(layer, self.state.selected_bone_id, target_local, emit_dirty=False)
                vp._scene_rev += 1
                self.state.live_transform_changed.emit()
                vp.update()
            return True

        if tool == ToolType.BONE_STRENGTH:
            if vp._marquee_selecting_bones:
                if vp._active_lasso_drag:
                    if not vp._lasso_points or vp._lasso_points[-1].distance_to(stage_pt) >= 2.0 / max(0.1, vp._view_zoom):
                        vp._lasso_points.append(stage_pt)
                    vp._update_lasso_bone_selection()
                else:
                    vp._update_marquee_bone_selection(vp._drag_start_stage, stage_pt)
                vp.update()
                return True
            if self.state.selected_bone_id:
                layer = vp._find_active_bone_layer()
                if layer is not None:
                    dx_scr = event.position().x() - vp._drag_start_screen.x()
                    starts = getattr(vp, "_bone_drag_start_strengths", None) or {
                        self.state.selected_bone_id: float(getattr(vp, "_bone_drag_start_strength", 0.0))
                    }
                    changed = False
                    for bid, s0 in starts.items():
                        bn = layer.get_bone(bid)
                        if bn is not None and not bn.locked:
                            bn.strength = max(0.0, min(1000.0, round(s0 + dx_scr * 0.6, 1)))
                            changed = True
                    if changed:
                        vp._scene_rev += 1
                        self.state.scene_dirty.emit()
                        vp.update()
                return True

        if tool == ToolType.OFFSET_BONE and self.state.selected_bone_id:
            layer = vp._find_active_bone_layer()
            bone = layer.get_bone(self.state.selected_bone_id) if layer is not None else None
            if layer is not None and bone is not None and not bone.locked:
                delta = stage_pt - vp._drag_start_stage
                if bone.parent_id:
                    poses = solve_bone_layer_poses(layer, self.state.current_frame)
                    if bone.parent_id in poses:
                        delta = delta.rotated_deg(-poses[bone.parent_id].world_angle)
                bone.offset_x = round(vp._bone_drag_start_offset.x + delta.x, 2)
                bone.offset_y = round(vp._bone_drag_start_offset.y + delta.y, 2)
                vp._scene_rev += 1
                self.state.scene_dirty.emit()
                vp.update()
            return True

        if tool == ToolType.FORCE:
            layer = vp._find_active_bone_layer()
            if isinstance(layer, BoneLayer):
                fr = int(self.state.current_frame)
                dx = stage_pt.x - vp._drag_start_stage.x
                dy = stage_pt.y - vp._drag_start_stage.y
                ang = math.degrees(math.atan2(-dy, dx))
                if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    ang = round(ang / 15.0) * 15.0
                dist = math.hypot(dx, dy)
                strength = round(max(0.0, min(200.0, dist / 1.4)), 1)
                if dist > 4.0 and not getattr(layer, "force_enabled", False):
                    layer.force_enabled = True
                for tn, val in (("wind_direction", round(ang, 1)), ("wind_strength", strength)):
                    trk = layer.tracks.get(tn)
                    if trk is None:
                        trk = KeyframeTrack(tn, 0.0)
                        layer.tracks[tn] = trk
                    if fr == 0:
                        trk.default_value = float(val)
                    else:
                        kf = next((k for k in trk.keyframes if k.frame == fr), None)
                        if kf is not None:
                            kf.value = float(val)
                        else:
                            trk.keyframes.append(Keyframe(frame=fr, value=float(val)))
                            trk.keyframes.sort(key=lambda k: k.frame)
                vp._hud_text = f"Force Wind: {ang:.1f}°  Str: {strength:.1f}"
                vp._scene_rev += 1
                vp._clear_frame_lru_cache()
                self.state.scene_dirty.emit()
                vp.update()
            return True

        if tool in (ToolType.ADD_BONE, ToolType.REPARENT_BONE):
            vp.update()
            return True

        return False

    def on_release(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.SKETCH_BONES and len(vp._brush_points) >= 2 and getattr(vp, "_brush_temp_mode", None) != "pick_bone":
            self._finish_sketch_bones()
        elif tool == ToolType.REPARENT_BONE:
            if vp._marquee_selecting_bones:
                vp._marquee_selecting_bones = False
                vp._active_lasso_drag = False
                vp._lasso_points = []
                vp.update()
                return False
            mods = event.modifiers()
            drag_dist = stage_pt.distance_to(vp._drag_start_stage)
            prev_sel = getattr(vp, "_reparent_prev_selected", None)
            prev_ids = list(getattr(vp, "_reparent_prev_selected_ids", []) or [])
            child_id = vp._reparent_child_id
            vp._reparent_child_id = None
            vp._reparent_prev_selected = None
            vp._reparent_prev_selected_ids = []
            layer = vp._find_active_bone_layer()
            if layer is not None:
                if mods & (Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.AltModifier):
                    pass  # Multi-select toggle already handled in on_press
                elif drag_dist < 6.0 and prev_ids and child_id != prev_sel and (child_id is None or child_id not in prev_ids):
                    for cid in prev_ids:
                        if cid != child_id:
                            self.state.reparent_bone(layer, cid, child_id)
                elif child_id:
                    self.state.selected_bone_id = None
                    vp._pick_bone_at(stage_pt, append=False)
                    target_id = self.state.selected_bone_id
                    batch = prev_ids if (child_id in prev_ids and len(prev_ids) > 1) else [child_id]
                    for cid in batch:
                        if cid != target_id:
                            self.state.reparent_bone(layer, cid, target_id if target_id != cid else None)
                    if len(batch) > 1:
                        self.state.selected_bone_ids = batch
                        self.state.selected_bone_id = child_id
                        self.state.selection_changed.emit()
        elif tool == ToolType.ADD_BONE:
            self._finish_add_bone(event, stage_pt)
        elif tool == ToolType.FORCE:
            vp._wind_drag_layer_id = None
            vp._scene_rev += 1
            vp._clear_frame_lru_cache()
            self.state.selection_changed.emit()
        return False

    def _finish_sketch_bones(self) -> None:
        vp = self._vp
        layer = vp._find_active_bone_layer() or self.state.ensure_bone_layer()
        if isinstance(layer, BoneLayer):
            fr = int(self.state.current_frame)
            tf = evaluate_layer_transform(layer, float(fr))
            if fr > 0 and self.state.selected_bone_id:
                chain = []
                cur_bid = self.state.selected_bone_id
                visited: set[str] = set()
                while cur_bid and cur_bid not in visited:
                    visited.add(cur_bid)
                    cb = layer.get_bone(cur_bid)
                    if cb is None:
                        break
                    chain.append(cb)
                    nxt = next((x for x in layer.bones if x.parent_id == cb.id), None)
                    cur_bid = nxt.id if nxt is not None else None
                if chain:
                    pts_l = [Vec2(p.x - tf.x, p.y - tf.y) for p in vp._brush_points]
                    cum = [0.0]
                    for p0, p1 in zip(pts_l, pts_l[1:]):
                        cum.append(cum[-1] + p0.distance_to(p1))
                    total_arc = max(1e-4, cum[-1])

                    def _sample_arc(s: float) -> Vec2:
                        s = max(0.0, min(total_arc, s))
                        for idx in range(len(cum) - 1):
                            if cum[idx + 1] >= s:
                                span = max(1e-6, cum[idx + 1] - cum[idx])
                                t = (s - cum[idx]) / span
                                return Vec2(
                                    pts_l[idx].x + (pts_l[idx + 1].x - pts_l[idx].x) * t,
                                    pts_l[idx].y + (pts_l[idx + 1].y - pts_l[idx].y) * t,
                                )
                        return pts_l[-1]

                    scale_bones = bool(getattr(self.state, "sketch_scale_bones", False))
                    total_chain_len = sum(max(1.0, cb.length) for cb in chain)
                    ratio = (total_arc / total_chain_len) if scale_bones else 1.0
                    poses0 = solve_bone_layer_poses(layer, float(fr))
                    parent_world_ang = 0.0
                    if chain[0].parent_id and chain[0].parent_id in poses0:
                        parent_world_ang = poses0[chain[0].parent_id].world_angle
                    s_cur = 0.0
                    for cb in chain:
                        seg = max(1.0, cb.length) * ratio
                        p_a = _sample_arc(s_cur)
                        p_b = _sample_arc(min(total_arc, s_cur + seg))
                        s_cur += seg
                        if p_a.distance_to(p_b) < 1.0:
                            break
                        world_ang = (p_b - p_a).angle_deg()
                        local_ang = rig_norm_deg(world_ang - parent_world_ang)
                        self.state.set_bone_angle(layer, cb.id, local_ang, emit_dirty=False)
                        if scale_bones and (cb.rest_length or cb.length) > 1e-4:
                            base_len = float(cb.rest_length or cb.length)
                            self.state.set_bone_length(layer, cb.id, max(3.0, base_len * max(0.2, min(4.0, ratio))), emit_dirty=False)
                        parent_world_ang = world_ang
                    vp._scene_rev += 1
                    self.state.scene_dirty.emit()
            else:
                raw_len = float(getattr(self.state, "sketch_bone_length", 0.10))
                seg_len = max(12.0, raw_len * 360.0 if raw_len <= 5.0 else raw_len)
                way = [vp._brush_points[0]]
                for pt in vp._brush_points[1:]:
                    while way[-1].distance_to(pt) >= seg_len:
                        dvec = pt - way[-1]
                        dlen = max(1e-6, dvec.length())
                        way.append(Vec2(way[-1].x + dvec.x * (seg_len / dlen), way[-1].y + dvec.y * (seg_len / dlen)))
                if len(way) == 1 or way[-1].distance_to(vp._brush_points[-1]) >= 14.0:
                    way.append(vp._brush_points[-1])
                for a, b in zip(way, way[1:]):
                    diff = b - a
                    if diff.length() < 8.0:
                        continue
                    world_start = Vec2(a.x - tf.x, a.y - tf.y)
                    poses = solve_bone_layer_poses(layer, self.state.current_frame)
                    parent_id = self.state.selected_bone_id
                    if parent_id and parent_id in poses:
                        p_pose = poses[parent_id]
                        local_pos = (world_start - p_pose.tip).rotated_deg(-p_pose.world_angle)
                        local_angle = normalize_angle_deg(diff.angle_deg() - p_pose.world_angle)
                        self.state.add_bone(layer, local_pos, local_angle, diff.length(), is_pin=False)
                    else:
                        self.state.add_bone(layer, world_start, diff.angle_deg(), diff.length(), is_pin=False)
        vp._brush_points.clear()
        vp._brush_pressures.clear()

    def _finish_add_bone(self, event: QMouseEvent, stage_pt: Vec2) -> None:
        vp = self._vp
        layer = vp._find_active_bone_layer() or self.state.ensure_bone_layer()
        if isinstance(layer, BoneLayer):
            qtf = vp._get_layer_world_qtransform(layer, self.state.current_frame)
            inv_qtf, ok = qtf.inverted()
            if ok:
                qp0 = inv_qtf.map(QPointF(vp._drag_start_stage.x, vp._drag_start_stage.y))
                qp1 = inv_qtf.map(QPointF(stage_pt.x, stage_pt.y))
                world_start = Vec2(qp0.x(), qp0.y())
                diff = Vec2(qp1.x() - qp0.x(), qp1.y() - qp0.y())
            else:
                tf = evaluate_layer_transform(layer, self.state.current_frame)
                world_start = Vec2(vp._drag_start_stage.x - tf.x, vp._drag_start_stage.y - tf.y)
                diff = stage_pt - vp._drag_start_stage
            pin_thresh = min(10.0, 8.0 / max(0.1, vp._view_zoom))
            is_pin = diff.length() <= pin_thresh
            if not is_pin and (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                snapped_a = round(math.degrees(math.atan2(diff.y, diff.x)) / 45.0) * 45.0
                diff = Vec2.from_angle_deg(snapped_a, diff.length())
            poses = solve_bone_layer_poses(layer, self.state.current_frame)
            parent_id = self.state.selected_bone_id
            if parent_id and parent_id in poses:
                p_pose = poses[parent_id]
                local_pos = (world_start - p_pose.tip).rotated_deg(-p_pose.world_angle)
                local_angle = 0.0 if is_pin else normalize_angle_deg(diff.angle_deg() - p_pose.world_angle)
                self.state.add_bone(layer, local_pos, local_angle, diff.length(), is_pin=is_pin)
            else:
                self.state.add_bone(layer, world_start, 0.0 if is_pin else diff.angle_deg(), diff.length(), is_pin=is_pin)

    def draw_preview(self, painter: QPainter, tool: ToolType) -> None:
        vp = self._vp
        if tool == ToolType.BIND_POINTS:
            vp._draw_point_marquee_preview(painter)
            return
        if vp._dragging and vp._marquee_selecting_bones:
            painter.save()
            if vp._active_lasso_drag and len(vp._lasso_points) >= 2:
                lpen = QPen(QColor("#FF2A85"), 1.3, Qt.PenStyle.DashLine)
                lpen.setCosmetic(True)
                painter.setPen(lpen)
                painter.setBrush(QColor(255, 42, 133, 24))
                painter.drawPolygon(QPolygonF([QPointF(p.x, p.y) for p in vp._lasso_points]))
            else:
                mpen = QPen(QColor("#FF3B30"), 1.1, Qt.PenStyle.DashLine)
                mpen.setCosmetic(True)
                painter.setPen(mpen)
                painter.setBrush(QColor(255, 59, 48, 20))
                p0, p1 = vp._drag_start_stage, vp._drag_curr_stage
                painter.drawRect(QRectF(min(p0.x, p1.x), min(p0.y, p1.y), abs(p1.x - p0.x), abs(p1.y - p0.y)))
            painter.restore()
        elif vp._dragging and tool == ToolType.ADD_BONE:
            p0, p1 = vp._drag_start_stage, vp._drag_curr_stage
            diff = p1 - p0
            length = diff.length()
            inv_z = 1.0 / max(0.1, vp._view_zoom)
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            bpen = QPen(QColor("#FF3B30"), 1.5)
            bpen.setCosmetic(True)
            painter.setPen(bpen)
            painter.setBrush(QColor(255, 59, 48, 35))
            pin_thresh = min(10.0, 8.0 * inv_z)
            if length <= pin_thresh:
                r_pin = 7.0 * inv_z
                painter.drawEllipse(QPointF(p0.x, p0.y), r_pin, r_pin)
            else:
                ux, uy = diff.x / length, diff.y / length
                nx, ny = -uy, ux
                sh_dist = min(length * 0.14, 14.0)
                half_w = min(5.5, max(0.35, min(length * 0.070, max(1.5 * inv_z, length * 0.052))))
                sx, sy = p0.x + ux * sh_dist, p0.y + uy * sh_dist
                q_base = QPointF(p0.x, p0.y)
                q_tip = QPointF(p1.x, p1.y)
                q_left = QPointF(sx + nx * half_w, sy + ny * half_w)
                q_right = QPointF(sx - nx * half_w, sy - ny * half_w)
                painter.drawPolygon(QPolygonF([q_base, q_left, q_tip, q_right]))
                r_tip = min(2.4 * inv_z, max(0.8 * inv_z, half_w * 0.65))
                painter.setBrush(QColor("#FFFFFF"))
                painter.drawEllipse(q_tip, r_tip, r_tip)
            painter.restore()
        elif vp._dragging and tool == ToolType.SKETCH_BONES and len(vp._brush_points) >= 2:
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            spen = QPen(QColor("#FF3B30"), 2.0, Qt.PenStyle.DashLine)
            spen.setCosmetic(True)
            painter.setPen(spen)
            qp = QPainterPath()
            qp.moveTo(vp._brush_points[0].x, vp._brush_points[0].y)
            for pt in vp._brush_points[1:]:
                qp.lineTo(pt.x, pt.y)
            painter.drawPath(qp)
            painter.restore()
