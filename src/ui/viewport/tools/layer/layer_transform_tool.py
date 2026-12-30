"""Layer transform, multi-layer box, origin pivot, rotate XY, shear, and follow-path tools."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPen

from src.core.interpolation.evaluator import evaluate_layer_transform, evaluate_track
from src.core.math.vec2 import Vec2
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import Layer, VectorLayer
from src.core.model.types import InterpolationType, ToolType
from src.ui.components.transform_box import MohoTransformBox
from src.ui.viewport.tools.base import BaseViewportTool


class LayerTransformMixin:
    """ViewportWidget mixin owning layer bounds/selection box, pivot adjustment, multi-layer transform, and path helpers."""

    def _update_hover_layer_highlight(self, event: QMouseEvent, stage_pt: Vec2) -> None:
        lp = getattr(self, "_last_hover_pick_pos", None)
        if lp is None or math.hypot(event.position().x() - lp.x(), event.position().y() - lp.y()) >= 4.0:
            self._last_hover_pick_pos = event.position()
            hl = self._pick_layer_at(stage_pt)
            if hl is not None and hl.id != self._state.selected_layer_id:
                hb = self._compute_layer_bounds(hl, float(self._state.current_frame))
                if hb != self._hover_layer_rect or hl.id != self._hover_layer_id:
                    self._hover_layer_rect = hb
                    self._hover_layer_name = hl.name
                    self._hover_layer_id = hl.id
                    self.update()
            elif self._hover_layer_rect is not None or self._hover_layer_id is not None:
                self._hover_layer_rect = None
                self._hover_layer_name = ""
                self._hover_layer_id = None
                self.update()

    def _project_stage_to_follow_path(self, target_lyr: VectorLayer, stage_pt: Vec2) -> tuple[float, float]:
        from src.engine.renderer import _build_qpath

        fr = float(self._state.current_frame)
        qp = _build_qpath(target_lyr.paths[0], None, None, target_lyr.point_tracks, fr)
        if qp.isEmpty():
            return 0.0, 1e9
        ptf = evaluate_layer_transform(target_lyr, fr)
        best_t = 0.0
        best_d = 1e9
        steps = 80
        for i in range(steps + 1):
            t = i / steps
            pt = qp.pointAtPercent(t)
            wx = ptf.x + pt.x()
            wy = ptf.y + pt.y()
            d = math.hypot(stage_pt.x - wx, stage_pt.y - wy)
            if d < best_d:
                best_d = d
                best_t = t
        return best_t, best_d

    def _move_layer_pivot_preserving_position(self, layer: Layer, stage_pt: Vec2) -> None:
        """Move layer's (origin_x, origin_y) to stage_pt while keeping the layer visually locked in place."""
        frame = float(self._state.current_frame)
        qtf_old = self._get_layer_world_qtransform(layer, frame)
        pqtf = self._get_parent_world_qtransform(layer, frame)
        inv_qtf, ok_q = qtf_old.inverted()
        inv_pq, ok_p = pqtf.inverted()
        if not ok_q or not ok_p:
            return
        pt_q = QPointF(float(stage_pt.x), float(stage_pt.y))
        local_pt = inv_qtf.map(pt_q)
        parent_pt = inv_pq.map(pt_q)
        new_ox = float(local_pt.x())
        new_oy = float(local_pt.y())
        tf = evaluate_layer_transform(layer, frame)
        dx = (float(parent_pt.x()) - new_ox) - float(tf.x)
        dy = (float(parent_pt.y()) - new_oy) - float(tf.y)
        layer.origin_x = new_ox
        layer.origin_y = new_oy
        if abs(dx) > 1e-6 or abs(dy) > 1e-6:
            for prop, delta in (("x", dx), ("y", dy)):
                tr = layer.tracks.get(prop)
                if tr is None:
                    tr = KeyframeTrack(prop, 0.0)
                    layer.tracks[prop] = tr
                tr.default_value = float(tr.default_value) + delta
                for kf in tr.keyframes:
                    if isinstance(kf.value, (int, float)):
                        kf.value = float(kf.value) + delta
        mid = getattr(layer, "mesh_layer_id", None)
        partner = self._state.doc.find_layer(mid) if mid else (
            self._state._find_puppet_mesh_owner(layer.id)
            if isinstance(layer, VectorLayer) and getattr(layer, "mesh_enabled", False)
            else None
        )
        if partner is not None and partner.id != layer.id:
            if isinstance(partner, VectorLayer) and getattr(partner, "mesh_enabled", False):
                self._state._sync_companion_mesh_transform(layer, partner)
            elif isinstance(layer, VectorLayer) and getattr(layer, "mesh_enabled", False):
                partner.origin_x = new_ox
                partner.origin_y = new_oy
                for k in ("x", "y"):
                    if k in layer.tracks:
                        import copy
                        partner.tracks[k] = copy.deepcopy(layer.tracks[k])

    def _get_selected_transform_layers(self) -> list[Layer]:
        """Return visible, unlocked selected layers (excluding descendants whose ancestor is also selected)."""
        ids = list(self._state.selected_layer_ids) if getattr(self._state, "selected_layer_ids", None) else []
        if not ids and self._state.selected_layer_id:
            ids = [self._state.selected_layer_id]
        id_set = set(ids)
        out: list[Layer] = []
        for lid in ids:
            lyr = self._state.doc.find_layer(lid)
            if lyr is None or not lyr.visible or lyr.locked:
                continue
            chain = self._find_layer_chain(lid) or []
            if any(anc.id != lid and anc.id in id_set for anc in chain):
                continue
            out.append(lyr)
        return out

    def _compute_selection_box(self, frame: float) -> tuple[QRectF, float, list[Layer]] | None:
        """Return (bounds, world_rot, selected_layers) — oriented single box or union group box for 2+ layers."""
        sel = self._get_selected_transform_layers()
        if not sel:
            return None
        if len(sel) == 1:
            obb = self._compute_layer_oriented_box(sel[0], frame)
            if obb is None:
                return None
            return obb[0], obb[1], sel
        merged: QRectF | None = None
        for lyr in sel:
            cb = self._compute_layer_bounds(lyr, frame)
            if cb is not None:
                merged = cb if merged is None else merged.united(cb)
        if merged is None:
            return None
        return merged, 0.0, sel

    def _snapshot_multi_layer_transform(self, layers: list[Layer], frame: float) -> None:
        snaps = []
        for lyr in layers:
            tf = evaluate_layer_transform(lyr, frame)
            b = self._compute_layer_bounds(lyr, frame)
            bc = b.center() if b is not None else QPointF(tf.x, tf.y)
            snaps.append((lyr, float(tf.x), float(tf.y), float(tf.scale_x), float(tf.scale_y), float(tf.rotation), bc))
        self._multi_tf_start = snaps

    def _apply_multi_layer_group_transform(
        self,
        *,
        dx_world: float = 0.0,
        dy_world: float = 0.0,
        fx: float = 1.0,
        fy: float = 1.0,
        d_rot_deg: float = 0.0,
    ) -> None:
        snaps = getattr(self, "_multi_tf_start", None)
        if not snaps:
            return
        frame = float(self._state.current_frame)
        c_grp = self._scale_start_bounds.center() if self._scale_start_bounds is not None else QPointF(0.0, 0.0)
        rad = math.radians(d_rot_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        for lyr, x0, y0, sx0, sy0, r0, bc0 in snaps:
            inv_p, ok_p = self._get_layer_parent_qtransform(lyr, frame).inverted()
            if not ok_p:
                continue
            vx = (bc0.x() - c_grp.x()) * fx
            vy = (bc0.y() - c_grp.y()) * fy
            rx = vx * ca - vy * sa
            ry = vx * sa + vy * ca
            target_bc_w = QPointF(c_grp.x() + rx + dx_world, c_grp.y() + ry + dy_world)
            if abs(fx - 1.0) > 1e-5:
                self._state.set_layer_property_keyframe(lyr, "scale_x", sx0 * fx, emit_dirty=False)
            if abs(fy - 1.0) > 1e-5:
                self._state.set_layer_property_keyframe(lyr, "scale_y", sy0 * fy, emit_dirty=False)
            if abs(d_rot_deg) > 1e-5:
                self._state.set_layer_property_keyframe(lyr, "rotation", r0 + d_rot_deg, emit_dirty=False)
            if abs(fx - 1.0) > 1e-5 or abs(fy - 1.0) > 1e-5 or abs(d_rot_deg) > 1e-5:
                self._state.set_layer_property_keyframe(lyr, "x", x0, emit_dirty=False)
                self._state.set_layer_property_keyframe(lyr, "y", y0, emit_dirty=False)
                cur_b = self._compute_layer_bounds(lyr, frame)
                cur_bc_w = cur_b.center() if cur_b is not None else bc0
                p0 = inv_p.map(cur_bc_w)
                p1 = inv_p.map(target_bc_w)
                self._state.set_layer_property_keyframe(lyr, "x", x0 + (p1.x() - p0.x()), emit_dirty=False)
                self._state.set_layer_property_keyframe(lyr, "y", y0 + (p1.y() - p0.y()), emit_dirty=False)
            else:
                p0 = inv_p.map(QPointF(0.0, 0.0))
                p1 = inv_p.map(QPointF(dx_world, dy_world))
                self._state.set_layer_property_keyframe(lyr, "x", x0 + (p1.x() - p0.x()), emit_dirty=False)
                self._state.set_layer_property_keyframe(lyr, "y", y0 + (p1.y() - p0.y()), emit_dirty=False)

    def _hit_test_selection_handle(self, stage_pt: Vec2) -> str | None:
        frame = float(self._state.current_frame)
        sbox = self._compute_selection_box(frame)
        if sbox is None:
            return None
        bounds, world_rot, sel_layers = sbox
        self._last_hover_box_rot = float(world_rot) + float(self._view_rotation)
        layer = sel_layers[0]
        inv_zoom = 1.0 / max(0.1, self._view_zoom)
        hx, hy = stage_pt.x, stage_pt.y
        bc = bounds.center()
        if abs(world_rot) > 1e-4:
            rad = math.radians(-world_rot)
            ca, sa = math.cos(rad), math.sin(rad)
            dx, dy = hx - bc.x(), hy - bc.y()
            hx = bc.x() + dx * ca - dy * sa
            hy = bc.y() + dx * sa + dy * ca
        piv_pt: QPointF | None = None
        if len(sel_layers) == 1 and (abs(layer.origin_x) > 1e-4 or abs(layer.origin_y) > 1e-4):
            ltf = evaluate_layer_transform(layer, frame)
            pqtf = self._get_parent_world_qtransform(layer, frame)
            pw = pqtf.map(QPointF(ltf.x + layer.origin_x, ltf.y + layer.origin_y))
            if abs(world_rot) > 1e-4:
                rad = math.radians(-world_rot)
                ca, sa = math.cos(rad), math.sin(rad)
                dx, dy = pw.x() - bc.x(), pw.y() - bc.y()
                piv_pt = QPointF(bc.x() + dx * ca - dy * sa, bc.y() + dx * sa + dy * ca)
            else:
                piv_pt = pw
        return MohoTransformBox.hit_test(
            hx,
            hy,
            bounds,
            inv_zoom,
            center_pt=piv_pt,
            center_hit_name="PIVOT",
            inside_hit_name=None,
            tol_px=10.0,
        )

    def _apply_layer_scale_rot_around_center(
        self, layer: Layer, new_sx: float, new_sy: float, new_rot: float
    ) -> None:
        """Scale/rotate a layer while keeping its visual center fixed when origin is (0, 0)."""
        self._state.set_layer_property_keyframe(layer, "scale_x", new_sx, emit_dirty=False)
        self._state.set_layer_property_keyframe(layer, "scale_y", new_sy, emit_dirty=False)
        self._state.set_layer_property_keyframe(layer, "rotation", new_rot, emit_dirty=False)
        if (
            self._scale_start_bounds is not None
            and abs(layer.origin_x) <= 1e-4
            and abs(layer.origin_y) <= 1e-4
        ):
            frame = float(self._state.current_frame)
            inv_p, ok_p = self._get_layer_parent_qtransform(layer, frame).inverted()
            if not ok_p:
                return
            c_parent = inv_p.map(self._scale_start_bounds.center())
            tx0, ty0 = self._scale_start_xy
            dx0, dy0 = c_parent.x() - tx0, c_parent.y() - ty0
            r0 = math.radians(self._scale_start_rot)
            c0, s0 = math.cos(-r0), math.sin(-r0)
            ux0 = dx0 * c0 - dy0 * s0
            uy0 = dx0 * s0 + dy0 * c0
            sx0 = self._scale_start_sx if abs(self._scale_start_sx) > 1e-6 else 1.0
            sy0 = self._scale_start_sy if abs(self._scale_start_sy) > 1e-6 else 1.0
            lx, ly = ux0 / sx0, uy0 / sy0
            r1 = math.radians(new_rot)
            c1, s1 = math.cos(r1), math.sin(r1)
            rx = lx * new_sx * c1 - ly * new_sy * s1
            ry = lx * new_sx * s1 + ly * new_sy * c1
            self._state.set_layer_property_keyframe(layer, "x", c_parent.x() - rx, emit_dirty=False)
            self._state.set_layer_property_keyframe(layer, "y", c_parent.y() - ry, emit_dirty=False)


class LayerTransformTool(BaseViewportTool):
    """Handles Transform Layer, Set Origin, Rotate XY, Shear Layer, and Follow Path tools."""

    handled_tools = (
        ToolType.TRANSFORM,
        ToolType.SET_ORIGIN,
        ToolType.ROTATE_LAYER_XY,
        ToolType.SHEAR_LAYER,
        ToolType.FOLLOW_PATH,
    )

    def on_hover(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.TRANSFORM:
            vp._update_hover_layer_highlight(event, stage_pt)
            hovered = vp._hit_test_selection_handle(stage_pt)
            vp._apply_hover_cursor(hovered, getattr(vp, "_last_hover_box_rot", 0.0))
            return True
        return False

    def on_press(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.TRANSFORM:
            self._press_transform(event, stage_pt)
            return True
        if tool == ToolType.SET_ORIGIN:
            layer = self.state.get_selected_layer()
            if layer is not None:
                vp._move_layer_pivot_preserving_position(layer, stage_pt)
                vp._scene_rev += 1
                self.state.scene_dirty.emit()
                vp.update()
            return True
        if tool == ToolType.FOLLOW_PATH:
            layer = self.state.get_selected_layer()
            if layer is not None and not layer.locked:
                tol = 28.0 / max(0.1, vp._view_zoom)
                best_lyr = None
                best_t = 0.0
                best_d = tol
                for dl in vp._iter_layers(self.state.doc.layers):
                    if dl.id != layer.id and dl.visible and isinstance(dl, VectorLayer) and dl.paths:
                        t_val, d_val = vp._project_stage_to_follow_path(dl, stage_pt)
                        if d_val <= best_d:
                            best_d = d_val
                            best_t = t_val
                            best_lyr = dl
                if best_lyr is not None:
                    layer.follow_path_layer_id = best_lyr.id
                    tr = layer.tracks.setdefault("path_progress", KeyframeTrack("path_progress", 0.0))
                    if self.state.current_frame > 0 and not tr.keyframes:
                        tr.set_keyframe(0, float(tr.default_value), InterpolationType.SMOOTH)
                    tr.set_keyframe(self.state.current_frame, best_t, InterpolationType.SMOOTH)
                    vp._scene_rev += 1
                    self.state.selection_changed.emit()
                    self.state.scene_dirty.emit()
                    vp.update()
                elif layer.follow_path_layer_id:
                    p_lyr = self.state.doc.find_layer(layer.follow_path_layer_id)
                    if isinstance(p_lyr, VectorLayer) and p_lyr.paths:
                        best_t, _ = vp._project_stage_to_follow_path(p_lyr, stage_pt)
                        tr = layer.tracks.setdefault("path_progress", KeyframeTrack("path_progress", 0.0))
                        if self.state.current_frame > 0 and not tr.keyframes:
                            tr.set_keyframe(0, float(tr.default_value), InterpolationType.SMOOTH)
                        tr.set_keyframe(self.state.current_frame, best_t, InterpolationType.SMOOTH)
                        vp._scene_rev += 1
                        self.state.scene_dirty.emit()
                        vp.update()
            return True
        return False

    def _press_transform(self, event: QMouseEvent, stage_pt: Vec2) -> None:
        vp = self._vp
        frame = float(self.state.current_frame)
        handle = vp._hit_test_selection_handle(stage_pt)
        if handle is not None and not (
            handle in ("MOVE", "PIVOT") and bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)
        ):
            sbox = vp._compute_selection_box(frame)
            layer = self.state.get_selected_layer()
            if sbox is not None and layer is not None:
                sel_bounds, _srot, sel_layers = sbox
                tf = evaluate_layer_transform(layer, self.state.current_frame)
                vp._active_scale_handle = handle
                vp._scale_start_bounds = sel_bounds if len(sel_layers) >= 2 else vp._compute_layer_bounds(layer, frame)
                vp._scale_start_xy = (tf.x, tf.y)
                vp._scale_start_sx = tf.scale_x
                vp._scale_start_sy = tf.scale_y
                vp._scale_start_rot = tf.rotation
                if len(sel_layers) >= 2:
                    vp._snapshot_multi_layer_transform(sel_layers, frame)
                else:
                    vp._multi_tf_start = None
                    vp._snapshot_selected_path(layer)
                return

        vp._marquee_selecting_layers = False
        vp._smart_bone_drag = False
        shift_or_ctrl = bool(event.modifiers() & (Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.ControlModifier))
        if shift_or_ctrl:
            hit = vp._pick_layer_at(stage_pt)
            if hit is not None:
                self.state.select_bone(None)
                cur_ids = list(self.state.selected_layer_ids or ([self.state.selected_layer_id] if self.state.selected_layer_id else []))
                if hit.id in cur_ids and len(cur_ids) > 1:
                    cur_ids.remove(hit.id)
                    self.state.selected_layer_id = cur_ids[-1]
                elif hit.id not in cur_ids:
                    cur_ids.append(hit.id)
                    self.state.selected_layer_id = hit.id
                self.state.selected_layer_ids = cur_ids
                self.state.selection_changed.emit()
            else:
                vp._marquee_selecting_layers = True
                vp._marquee_base_layers = list(self.state.selected_layer_ids or ([self.state.selected_layer_id] if self.state.selected_layer_id else []))
                vp._multi_tf_start = None
                vp._drag_layer_start_xy = None
                vp._drag_layer_start_bounds = None
                vp.update()
                return
        else:
            keep_current = False
            sbox_cur = vp._compute_selection_box(frame)
            if sbox_cur is not None and sbox_cur[0].adjusted(-6, -6, 6, 6).contains(QPointF(stage_pt.x, stage_pt.y)):
                keep_current = True
            if not keep_current:
                hit = vp._pick_layer_at(stage_pt)
                if hit is not None:
                    self.state.select_bone(None)
                    if hit.id != self.state.selected_layer_id or len(self.state.selected_layer_ids) > 1:
                        self.state.select_layer(hit.id)
                    else:
                        self.state.selection_changed.emit()
                else:
                    vp._marquee_selecting_layers = True
                    vp._marquee_base_layers = []
                    vp._multi_tf_start = None
                    vp._drag_layer_start_xy = None
                    vp._drag_layer_start_bounds = None
                    vp.update()
                    return
            else:
                self.state.select_bone(None)
                self.state.selection_changed.emit()

        cur_lyr = self.state.get_selected_layer()
        sel_layers = vp._get_selected_transform_layers()
        if bool(event.modifiers() & Qt.KeyboardModifier.AltModifier):
            if len(sel_layers) >= 2:
                dups = []
                for src_l in sel_layers:
                    d = self.state.duplicate_layer(src_l.id, select_new=False)
                    if d is not None:
                        dups.append(d)
                if dups:
                    sel_layers = dups
                    cur_lyr = dups[-1]
                    self.state.selected_layer_ids = [d.id for d in dups]
                    self.state.selected_layer_id = dups[-1].id
                    self.state.selection_changed.emit()
            elif cur_lyr is not None and len(sel_layers) == 1:
                dup = self.state.duplicate_layer(cur_lyr.id, select_new=True)
                if dup is not None:
                    cur_lyr = dup
                    sel_layers = [dup]
        if len(sel_layers) >= 2:
            sbox_now = vp._compute_selection_box(frame)
            vp._snapshot_multi_layer_transform(sel_layers, frame)
            vp._drag_layer_start_xy = (0.0, 0.0)
            vp._drag_layer_start_bounds = sbox_now[0] if sbox_now is not None else None
        elif cur_lyr is not None:
            vp._multi_tf_start = None
            vp._snapshot_selected_path(cur_lyr)
            cur_tf = evaluate_layer_transform(cur_lyr, frame)
            vp._drag_layer_start_xy = (cur_tf.x, cur_tf.y)
            vp._drag_layer_start_bounds = vp._compute_layer_bounds(cur_lyr, frame)
        else:
            vp._multi_tf_start = None
            vp._drag_layer_start_xy = None
            vp._drag_layer_start_bounds = None

    def on_move(self, event: QMouseEvent, stage_pt: Vec2, delta_stage: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.TRANSFORM:
            self._move_transform(event, stage_pt, delta_stage)
            return True
        if tool == ToolType.ROTATE_LAYER_XY:
            layer = self.state.get_selected_layer()
            if layer is not None and not layer.locked:
                tf = evaluate_layer_transform(layer, float(self.state.current_frame))
                self.state.set_layer_property_keyframe(layer, "rotate_y", tf.rotate_y + delta_stage.x * 0.35, emit_dirty=False)
                self.state.set_layer_property_keyframe(layer, "rotate_x", tf.rotate_x - delta_stage.y * 0.35, emit_dirty=False)
                vp._scene_rev += 1
                self.state.live_transform_changed.emit()
                vp.update()
            return True
        if tool == ToolType.SHEAR_LAYER:
            layer = self.state.get_selected_layer()
            if layer is not None and not layer.locked:
                fr = float(self.state.current_frame)
                sx = float(evaluate_track(layer.tracks["shear_x"], fr)) if "shear_x" in layer.tracks else 0.0
                sy = float(evaluate_track(layer.tracks["shear_y"], fr)) if "shear_y" in layer.tracks else 0.0
                self.state.set_layer_property_keyframe(layer, "shear_x", sx + delta_stage.x * 0.005, emit_dirty=False)
                self.state.set_layer_property_keyframe(layer, "shear_y", sy + delta_stage.y * 0.005, emit_dirty=False)
                vp._scene_rev += 1
                self.state.live_transform_changed.emit()
                vp.update()
            return True
        if tool == ToolType.FOLLOW_PATH:
            layer = self.state.get_selected_layer()
            if layer is not None and not layer.locked and layer.follow_path_layer_id:
                p_lyr = self.state.doc.find_layer(layer.follow_path_layer_id)
                if isinstance(p_lyr, VectorLayer) and p_lyr.paths:
                    best_t, _ = vp._project_stage_to_follow_path(p_lyr, stage_pt)
                    tr = layer.tracks.setdefault("path_progress", KeyframeTrack("path_progress", 0.0))
                    if self.state.current_frame > 0 and not tr.keyframes:
                        tr.set_keyframe(0, float(tr.default_value), InterpolationType.SMOOTH)
                    tr.set_keyframe(self.state.current_frame, best_t, InterpolationType.SMOOTH)
                    vp._scene_rev += 1
                    vp.update()
            return True
        return False

    def _move_transform(self, event: QMouseEvent, stage_pt: Vec2, delta_stage: Vec2) -> None:
        vp = self._vp
        if getattr(vp, "_marquee_selecting_layers", False):
            p0, p1 = vp._drag_start_stage, stage_pt
            mrect = QRectF(min(p0.x, p1.x), min(p0.y, p1.y), abs(p1.x - p0.x), abs(p1.y - p0.y))
            if mrect.width() >= 3.0 or mrect.height() >= 3.0:
                dw, dh = float(self.state.doc.width), float(self.state.doc.height)
                cf = float(self.state.current_frame)
                picked: list[str] = list(getattr(vp, "_marquee_base_layers", []))
                for lyr in self.state.doc.layers:
                    if not lyr.visible or lyr.locked or lyr.id in picked:
                        continue
                    if getattr(lyr, "layer_type", None) and lyr.layer_type.value in ("light", "particle", "audio_visualizer"):
                        continue
                    lb = vp._compute_layer_bounds(lyr, cf)
                    if lb is None or (lb.width() >= dw * 0.94 and lb.height() >= dh * 0.94):
                        continue
                    if mrect.intersects(lb):
                        picked.append(lyr.id)
                if picked != list(self.state.selected_layer_ids or []):
                    self.state.selected_layer_ids = picked
                    self.state.selected_layer_id = picked[-1] if picked else None
                    self.state.selection_changed.emit()
            vp.update()
            return

        layer = self.state.get_selected_layer()
        if layer is not None:
            if vp._active_scale_handle == "PIVOT":
                vp._move_layer_pivot_preserving_position(layer, stage_pt)
                self.state.scene_dirty.emit()
            elif vp._active_scale_handle == "ROT" and vp._scale_start_bounds is not None:
                center = vp._scale_start_bounds.center()
                a0 = math.degrees(math.atan2(vp._drag_start_stage.y - center.y(), vp._drag_start_stage.x - center.x()))
                a1 = math.degrees(math.atan2(stage_pt.y - center.y(), stage_pt.x - center.x()))
                if getattr(vp, "_multi_tf_start", None):
                    vp._apply_multi_layer_group_transform(d_rot_deg=a1 - a0)
                elif not vp._transform_selected_path(layer, stage_pt, rotate_deg=a1 - a0):
                    vp._apply_layer_scale_rot_around_center(
                        layer, vp._scale_start_sx, vp._scale_start_sy, vp._scale_start_rot + (a1 - a0)
                    )
            elif vp._active_scale_handle == "RADIUS" and isinstance(layer, VectorLayer) and layer.paths:
                vp._apply_live_corner_radius(layer, stage_pt)
            elif vp._active_scale_handle and vp._scale_start_bounds is not None:
                bw = max(10.0, vp._scale_start_bounds.width())
                bh = max(10.0, vp._scale_start_bounds.height())
                dx = stage_pt.x - vp._drag_start_stage.x
                dy = stage_pt.y - vp._drag_start_stage.y
                sx_sign = -1.0 if "L" in vp._active_scale_handle else (1.0 if "R" in vp._active_scale_handle else 0.0)
                sy_sign = -1.0 if "T" in vp._active_scale_handle else (1.0 if "B" in vp._active_scale_handle else 0.0)
                if sx_sign != 0.0 and sy_sign != 0.0 and not (event.modifiers() & Qt.KeyboardModifier.AltModifier):
                    c = vp._scale_start_bounds.center()
                    v0x, v0y = vp._drag_start_stage.x - c.x(), vp._drag_start_stage.y - c.y()
                    v1x, v1y = stage_pt.x - c.x(), stage_pt.y - c.y()
                    len2 = v0x * v0x + v0y * v0y
                    if len2 > 1e-4:
                        factor = max(0.05, (v1x * v0x + v1y * v0y) / len2)
                    else:
                        factor = max(0.05, 1.0 + ((dx * sx_sign) / bw + (dy * sy_sign) / bh))
                    if getattr(vp, "_multi_tf_start", None):
                        vp._apply_multi_layer_group_transform(fx=factor, fy=factor)
                    elif not vp._transform_selected_path(layer, stage_pt, scale_xy=(factor, factor)):
                        vp._apply_layer_scale_rot_around_center(
                            layer, vp._scale_start_sx * factor, vp._scale_start_sy * factor, vp._scale_start_rot
                        )
                else:
                    fx = max(0.05, 1.0 + 2.0 * (dx * sx_sign) / bw) if sx_sign != 0.0 else 1.0
                    fy = max(0.05, 1.0 + 2.0 * (dy * sy_sign) / bh) if sy_sign != 0.0 else 1.0
                    if getattr(vp, "_multi_tf_start", None):
                        vp._apply_multi_layer_group_transform(fx=fx, fy=fy)
                    elif not vp._transform_selected_path(layer, stage_pt, scale_xy=(fx, fy)):
                        vp._apply_layer_scale_rot_around_center(
                            layer,
                            vp._scale_start_sx * fx if sx_sign != 0.0 else vp._scale_start_sx,
                            vp._scale_start_sy * fy if sy_sign != 0.0 else vp._scale_start_sy,
                            vp._scale_start_rot,
                        )
            else:
                if getattr(vp, "_multi_tf_start", None):
                    alt_off = bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)
                    raw_dx = stage_pt.x - vp._drag_start_stage.x
                    raw_dy = stage_pt.y - vp._drag_start_stage.y
                    snapped_x, snapped_y = vp._snap_layer_move_to_guides(
                        0.0, 0.0, vp._drag_layer_start_bounds, raw_dx, raw_dy, disabled=alt_off
                    )
                    vp._apply_multi_layer_group_transform(dx_world=snapped_x, dy_world=snapped_y)
                elif not vp._transform_selected_path(layer, stage_pt, move=True):
                    alt_off = bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)
                    if vp._drag_layer_start_xy is not None:
                        sx, sy = vp._drag_layer_start_xy
                        raw_dx = stage_pt.x - vp._drag_start_stage.x
                        raw_dy = stage_pt.y - vp._drag_start_stage.y
                        snapped_x, snapped_y = vp._snap_layer_move_to_guides(
                            0.0, 0.0, vp._drag_layer_start_bounds, raw_dx, raw_dy, disabled=alt_off
                        )
                        vp._hud_text = f"dx: {snapped_x:+.0f}  dy: {snapped_y:+.0f}"
                        inv_p, ok_p = vp._get_layer_parent_qtransform(layer, float(self.state.current_frame)).inverted()
                        if ok_p:
                            p0 = inv_p.map(QPointF(vp._drag_start_stage.x, vp._drag_start_stage.y))
                            p1 = inv_p.map(QPointF(vp._drag_start_stage.x + snapped_x, vp._drag_start_stage.y + snapped_y))
                            self.state.set_layer_property_keyframe(layer, "x", sx + (p1.x() - p0.x()), emit_dirty=False)
                            self.state.set_layer_property_keyframe(layer, "y", sy + (p1.y() - p0.y()), emit_dirty=False)
                    elif event.modifiers() & Qt.KeyboardModifier.AltModifier:
                        tf = evaluate_layer_transform(layer, self.state.current_frame)
                        new_z = round(float(tf.z) - delta_stage.y * 1.2, 1)
                        self.state.set_layer_property_keyframe(layer, "z", new_z, emit_dirty=False)
                        vp._hud_text = f"Z Depth: {new_z:+.1f}"
                    else:
                        tf = evaluate_layer_transform(layer, self.state.current_frame)
                        self.state.set_layer_property_keyframe(layer, "x", tf.x + delta_stage.x, emit_dirty=False)
                        self.state.set_layer_property_keyframe(layer, "y", tf.y + delta_stage.y, emit_dirty=False)
            vp._scene_rev += 1
            self.state.live_transform_changed.emit()
        vp.update()

    def draw_preview(self, painter: QPainter, tool: ToolType) -> None:
        vp = self._vp
        if tool == ToolType.TRANSFORM and vp._dragging and getattr(vp, "_marquee_selecting_layers", False):
            painter.save()
            mpen = QPen(QColor("#FF2A85"), 1.3, Qt.PenStyle.SolidLine)
            mpen.setCosmetic(True)
            painter.setPen(mpen)
            painter.setBrush(QColor(255, 42, 133, 28))
            p0, p1 = vp._drag_start_stage, vp._drag_curr_stage
            painter.drawRect(QRectF(min(p0.x, p1.x), min(p0.y, p1.y), abs(p1.x - p0.x), abs(p1.y - p0.y)))
            painter.restore()
