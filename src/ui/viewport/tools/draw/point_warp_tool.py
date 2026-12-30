"""Point Transform Box, Perspective/Shear/Bend Warp, Magnet, and Noise tools."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPen

from src.core.math.vec2 import Vec2
from src.core.math.vector_ops import warp_vec2
from src.core.model.layers import VectorLayer
from src.core.model.types import ToolType
from src.ui.viewport.tools.base import BaseViewportTool


class DrawPointWarpMixin:
    """ViewportWidget mixin owning vector noise, warp snapshot/apply helpers."""

    def _apply_live_noise(self, layer: VectorLayer, amp: float) -> None:
        for (pi, pti), (orig_p, orig_in, orig_out) in self._noise_orig_pts.items():
            if 0 <= pi < len(layer.paths) and 0 <= pti < len(layer.paths[pi].points):
                pt = layer.paths[pi].points[pti]
                jx = math.sin(pti * 12.9898 + pi * 78.233) * amp
                jy = math.cos(pti * 93.9898 + pi * 45.164) * amp
                delta = Vec2(jx, jy)
                pt.pos = orig_p + delta
                pt.handle_in = (orig_in + delta) if orig_in is not None else None
                pt.handle_out = (orig_out + delta) if orig_out is not None else None
        self._scene_rev += 1
        self._clear_frame_lru_cache()
        self._state.scene_dirty.emit()
        self.update()

    def _snapshot_vector_warp(self) -> None:
        layer = self._state.get_selected_layer()
        if not isinstance(layer, VectorLayer) or not layer.paths:
            self._warp_orig_pts = None
            self._warp_bounds = None
            return
        fr = float(self._state.current_frame)
        xs, ys = [], []
        snap = []
        for vp in layer.paths:
            p_snap = []
            for pt_i, pt in enumerate(vp.points):
                rq = self._vector_point_raw_local_pos(layer, vp, pt_i, fr)
                cur_v = Vec2(rq.x(), rq.y())
                xs.append(cur_v.x)
                ys.append(cur_v.y)
                h_in = Vec2(cur_v.x + (pt.handle_in.x - pt.pos.x), cur_v.y + (pt.handle_in.y - pt.pos.y)) if pt.handle_in else None
                h_out = Vec2(cur_v.x + (pt.handle_out.x - pt.pos.x), cur_v.y + (pt.handle_out.y - pt.pos.y)) if pt.handle_out else None
                p_snap.append((cur_v, h_in, h_out))
            snap.append(p_snap)
        self._warp_orig_pts = snap
        self._warp_bounds = ((min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0, max(10.0, (max(xs) - min(xs)) / 2.0), max(10.0, (max(ys) - min(ys)) / 2.0))

    def _apply_vector_warp(self, layer: VectorLayer, stage_pt: Vec2, modifiers: Qt.KeyboardModifier) -> None:
        if not self._warp_orig_pts or not self._warp_bounds or len(self._warp_orig_pts) != len(layer.paths):
            return
        cx, cy, hw, hh = self._warp_bounds
        dx = stage_pt.x - self._drag_start_stage.x
        dy = stage_pt.y - self._drag_start_stage.y
        tool = self._state.active_tool

        def _xform(p: Vec2) -> Vec2:
            if tool == ToolType.TRANSFORM_POINTS:
                if modifiers & Qt.KeyboardModifier.ShiftModifier:
                    sc = max(0.1, 1.0 + (dx + dy) / (2.0 * max(hw, hh)))
                    return Vec2(cx + (p.x - cx) * sc, cy + (p.y - cy) * sc)
                if modifiers & Qt.KeyboardModifier.AltModifier:
                    return Vec2(cx, cy) + (p - Vec2(cx, cy)).rotated(dx * 0.015)
                return Vec2(p.x + dx, p.y + dy)
            mode_map = {ToolType.PERSPECTIVE_POINTS: "perspective", ToolType.SHEAR_POINTS: "shear", ToolType.BEND_POINTS: "bend"}
            return warp_vec2(p, cx, cy, hw, hh, mode_map.get(tool, "shear"), dx, dy)

        for p_i, (vp, p_snap) in enumerate(zip(layer.paths, self._warp_orig_pts)):
            for pt_i, (op, oin, oout) in enumerate(p_snap):
                self._state.set_vector_point_pos(layer, p_i, pt_i, _xform(op), emit_dirty=False)
                if oin is not None or oout is not None:
                    self._state.set_vector_point_handles(
                        layer,
                        p_i,
                        pt_i,
                        _xform(oin) if oin is not None else None,
                        _xform(oout) if oout is not None else None,
                        emit_dirty=False,
                    )
        self._scene_rev += 1
        self._clear_frame_lru_cache()
        self._state.scene_dirty.emit()
        self.update()


class PointWarpTool(BaseViewportTool):
    """Handles Transform Points, Perspective/Shear/Bend Points, Magnet, and Noise."""

    handled_tools = (
        ToolType.TRANSFORM_POINTS,
        ToolType.PERSPECTIVE_POINTS,
        ToolType.SHEAR_POINTS,
        ToolType.BEND_POINTS,
        ToolType.MAGNET,
        ToolType.NOISE,
    )

    def on_hover(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.TRANSFORM_POINTS:
            hovered = vp._hit_test_point_transform_box(stage_pt)
            vp._apply_hover_cursor(
                "PIVOT" if hovered == "MOVE" else hovered,
                getattr(vp, "_last_hover_box_rot", 0.0),
            )
            return True
        if tool in (ToolType.MAGNET, ToolType.NOISE):
            vp._apply_tool_cursor()
            vp.update()
            return True
        return False

    def on_press(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool in (ToolType.TRANSFORM_POINTS, ToolType.PERSPECTIVE_POINTS, ToolType.SHEAR_POINTS, ToolType.BEND_POINTS):
            layer = self.state.get_selected_layer()
            if isinstance(layer, VectorLayer) and not vp._editing_vector_layer_id:
                vp._editing_vector_layer_id = layer.id
            if tool == ToolType.TRANSFORM_POINTS:
                box_hit = vp._hit_test_point_transform_box(stage_pt)
                if box_hit == "PIVOT":
                    if isinstance(layer, VectorLayer) and vp._snapshot_point_box(layer) is not None:
                        vp._pt_box_handle = "PIVOT"
                        return True
                if box_hit in ("TL", "T", "TR", "R", "BR", "B", "BL", "L", "ROT"):
                    if isinstance(layer, VectorLayer) and vp._snapshot_point_box(layer) is not None:
                        vp._pt_box_handle = box_hit
                        return True
                hit_h = vp._hit_test_vector_handle(stage_pt)
                if hit_h is not None and (hit_h[0], hit_h[1]) in vp._selected_vector_points:
                    vp._active_vector_handle = hit_h
                    return True
                hit_pt = vp._hit_test_vector_point(stage_pt)
                if hit_pt is not None and hit_pt not in vp._selected_vector_points:
                    vp._selected_vector_points = {hit_pt}
                    vp._active_vector_point = hit_pt
                    if isinstance(layer, VectorLayer):
                        vp._snapshot_selected_vector_points(layer)
                    self.state.selection_changed.emit()
                    vp.update()
                    return True
                if box_hit == "MOVE":
                    if isinstance(layer, VectorLayer):
                        if event.modifiers() & Qt.KeyboardModifier.AltModifier:
                            vp._clone_selected_paths_for_drag(layer)
                        if vp._snapshot_point_box(layer) is not None:
                            vp._pt_box_handle = "MOVE"
                            return True
                if hit_h is not None:
                    vp._active_vector_handle = hit_h
                    return True
                if hit_pt is not None:
                    vp._active_vector_point = hit_pt
                    if isinstance(layer, VectorLayer):
                        vp._snapshot_selected_vector_points(layer)
                    vp.update()
                    return True
                deep = vp._pick_deepest_vector_at(stage_pt)
                if deep is not None:
                    v_layer, p_idx = deep
                    if v_layer.id != self.state.selected_layer_id:
                        self.state.select_layer(v_layer.id)
                    vp._editing_vector_layer_id = v_layer.id
                    pts_set = {(p_idx, pt_i) for pt_i in range(len(v_layer.paths[p_idx].points))}
                    if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                        vp._selected_vector_points.update(pts_set)
                        if p_idx not in self.state.selected_path_indices:
                            self.state.selected_path_indices.append(p_idx)
                    else:
                        vp._selected_vector_points = pts_set
                        self.state.selected_path_indices = [p_idx]
                    self.state.selected_path_idx = p_idx
                    vp._active_vector_point = None
                    if event.modifiers() & Qt.KeyboardModifier.AltModifier:
                        vp._clone_selected_paths_for_drag(v_layer)
                    if vp._snapshot_point_box(v_layer) is not None:
                        vp._pt_box_handle = "MOVE"
                    self.state.selection_changed.emit()
                    vp.update()
                    return True
                if not (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                    vp._selected_vector_points.clear()
                    self.state.selected_path_indices = []
                    self.state.selected_path_idx = None
                    self.state.selection_changed.emit()
                    vp._active_vector_point = None
                    vp._active_vector_handle = None
                    vp._pt_box_handle = None
                    vp._pt_box_start_bounds = None
                    vp._pt_box_snapshot.clear()
                    vp._pt_box_rot_deg = 0.0
                    vp.update()
                    return True
            vp._snapshot_vector_warp()
            return True

        if tool == ToolType.MAGNET:
            vp._prev_stage_pt = stage_pt
            p0 = vp._last_tablet_pressure if vp._last_tablet_pressure is not None else 0.65
            vp._brush_temp_mode = None
            vp._brush_points = [stage_pt]
            vp._brush_pressures = [p0]
            vp._brush_raw_pt = stage_pt
            layer = self.state.get_selected_layer()
            vp._magnet_drag_pts = {}
            vp._magnet_undo_open = False
            if isinstance(layer, VectorLayer) and not layer.locked:
                fr = float(self.state.current_frame)
                inv, ok = vp._get_layer_world_qtransform(layer, fr).inverted()
                if not ok:
                    return True
                p_loc_q = inv.map(QPointF(stage_pt.x, stage_pt.y))
                p_loc = Vec2(p_loc_q.x(), p_loc_q.y())
                rad = max(5.0, float(getattr(self.state, "magnet_radius", 60.0)))
                sel_only = bool(getattr(self.state, "magnet_selected_only", False))
                for p_i, vpath in enumerate(layer.paths):
                    for pt_i, pt in enumerate(vpath.points):
                        if sel_only and vp._selected_vector_points and (p_i, pt_i) not in vp._selected_vector_points:
                            continue
                        raw_q = vp._vector_point_raw_local_pos(layer, vpath, pt_i, fr)
                        cur_v = Vec2(raw_q.x(), raw_q.y())
                        dist = cur_v.distance_to(p_loc)
                        if dist <= rad:
                            w = (1.0 - dist / rad) ** 2
                            h_in = Vec2(cur_v.x + (pt.handle_in.x - pt.pos.x), cur_v.y + (pt.handle_in.y - pt.pos.y)) if pt.handle_in is not None else None
                            h_out = Vec2(cur_v.x + (pt.handle_out.x - pt.pos.x), cur_v.y + (pt.handle_out.y - pt.pos.y)) if pt.handle_out is not None else None
                            vp._magnet_drag_pts[(p_i, pt_i)] = (cur_v, h_in, h_out, w)
                if vp._magnet_drag_pts:
                    self.state.begin_undo_transaction("Magnet Warp")
                    vp._magnet_undo_open = True
            return True

        if tool == ToolType.NOISE:
            layer = self.state.get_selected_layer()
            vp._noise_orig_pts.clear()
            if isinstance(layer, VectorLayer):
                targets = set(vp._selected_vector_points) if vp._selected_vector_points else {
                    (pi, pti) for pi, vpath in enumerate(layer.paths) for pti in range(len(vpath.points))
                }
                for pi, pti in targets:
                    if 0 <= pi < len(layer.paths) and 0 <= pti < len(layer.paths[pi].points):
                        pt = layer.paths[pi].points[pti]
                        vp._noise_orig_pts[(pi, pti)] = (
                            Vec2(pt.pos.x, pt.pos.y),
                            Vec2(pt.handle_in.x, pt.handle_in.y) if pt.handle_in else None,
                            Vec2(pt.handle_out.x, pt.handle_out.y) if pt.handle_out else None,
                        )
                vp._apply_live_noise(layer, max(2.0, self.state.brush_size * 0.35))
            return True

        return False

    def on_move(self, event: QMouseEvent, stage_pt: Vec2, delta_stage: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.NOISE and vp._noise_orig_pts:
            layer = self.state.get_selected_layer()
            if isinstance(layer, VectorLayer):
                amp = max(1.0, abs(stage_pt.x - vp._drag_start_stage.x) * 0.25 + self.state.brush_size * 0.2)
                vp._apply_live_noise(layer, amp)
            return True

        if tool == ToolType.MAGNET:
            layer = self.state.get_selected_layer()
            if isinstance(layer, VectorLayer) and not layer.locked:
                fr = float(self.state.current_frame)
                inv, ok = vp._get_layer_world_qtransform(layer, fr).inverted()
                if not ok:
                    return True
                p0_q = inv.map(QPointF(vp._drag_start_stage.x, vp._drag_start_stage.y))
                p1_q = inv.map(QPointF(stage_pt.x, stage_pt.y))
                d_tot = Vec2(p1_q.x() - p0_q.x(), p1_q.y() - p0_q.y())
                snap_map = getattr(vp, "_magnet_drag_pts", None)
                if snap_map:
                    for (p_i, pt_i), (orig_p, orig_in, orig_out, w) in snap_map.items():
                        delta = d_tot * w
                        self.state.set_vector_point_pos(layer, p_i, pt_i, orig_p + delta, emit_dirty=False)
                        if orig_in is not None or orig_out is not None:
                            self.state.set_vector_point_handles(
                                layer,
                                p_i,
                                pt_i,
                                (orig_in + delta) if orig_in is not None else None,
                                (orig_out + delta) if orig_out is not None else None,
                                emit_dirty=False,
                            )
                else:
                    p_prev = inv.map(QPointF(vp._prev_stage_pt.x, vp._prev_stage_pt.y))
                    d_loc = Vec2(p1_q.x() - p_prev.x(), p1_q.y() - p_prev.y())
                    rad = max(5.0, float(getattr(self.state, "magnet_radius", 60.0)))
                    sel_only = bool(getattr(self.state, "magnet_selected_only", False))
                    for p_i, vpath in enumerate(layer.paths):
                        for pt_i, _pt in enumerate(vpath.points):
                            if sel_only and vp._selected_vector_points and (p_i, pt_i) not in vp._selected_vector_points:
                                continue
                            raw_q = vp._vector_point_raw_local_pos(layer, vpath, pt_i, fr)
                            cur_v = Vec2(raw_q.x(), raw_q.y())
                            dist = cur_v.distance_to(Vec2(p_prev.x(), p_prev.y()))
                            if dist <= rad:
                                w = (1.0 - dist / rad) ** 2
                                self.state.set_vector_point_pos(layer, p_i, pt_i, cur_v + d_loc * w, emit_dirty=False)
                vp._prev_stage_pt = stage_pt
                vp._scene_rev += 1
                vp._clear_frame_lru_cache()
                self.state.scene_dirty.emit()
                vp.update()
            return True

        if tool in (ToolType.TRANSFORM_POINTS, ToolType.PERSPECTIVE_POINTS, ToolType.SHEAR_POINTS, ToolType.BEND_POINTS):
            layer = self.state.get_selected_layer()
            if isinstance(layer, VectorLayer):
                if tool == ToolType.TRANSFORM_POINTS and vp._active_vector_handle is not None:
                    p_idx, pt_idx, which = vp._active_vector_handle
                    if 0 <= p_idx < len(layer.paths) and 0 <= pt_idx < len(layer.paths[p_idx].points):
                        inv, ok = vp._get_layer_world_qtransform(layer, float(self.state.current_frame)).inverted()
                        if not ok:
                            return True
                        loc = inv.map(QPointF(stage_pt.x, stage_pt.y))
                        lp = vp._undeform_handle_local(
                            layer, layer.paths[p_idx], pt_idx, Vec2(loc.x(), loc.y()), float(self.state.current_frame)
                        )
                        pt = layer.paths[p_idx].points[pt_idx]
                        if which == "in":
                            pt.handle_in = lp
                            if not (event.modifiers() & Qt.KeyboardModifier.AltModifier):
                                pt.handle_out = pt.pos * 2.0 - lp
                        else:
                            pt.handle_out = lp
                            if not (event.modifiers() & Qt.KeyboardModifier.AltModifier):
                                pt.handle_in = pt.pos * 2.0 - lp
                        vp._scene_rev += 1
                        self.state.scene_dirty.emit()
                elif tool == ToolType.TRANSFORM_POINTS and vp._pt_box_handle is not None:
                    vp._apply_point_box_transform(layer, stage_pt, event.modifiers())
                elif tool == ToolType.TRANSFORM_POINTS and vp._active_vector_point is not None:
                    move_pt = stage_pt
                    if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                        tot_pt = stage_pt - vp._drag_start_stage
                        if abs(tot_pt.x) >= abs(tot_pt.y):
                            move_pt = Vec2(stage_pt.x, vp._drag_start_stage.y)
                        else:
                            move_pt = Vec2(vp._drag_start_stage.x, stage_pt.y)
                    vp._move_selected_vector_points(layer, move_pt, bool(event.modifiers() & Qt.KeyboardModifier.AltModifier))
                else:
                    vp._apply_vector_warp(layer, stage_pt, event.modifiers())
                vp.update()
            return True

        return False

    def on_release(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.MAGNET:
            vp._brush_points.clear()
            vp._brush_pressures.clear()
            if getattr(vp, "_magnet_undo_open", False):
                vp._magnet_undo_open = False
                self.state.commit_undo_transaction()
            if getattr(vp, "_magnet_drag_pts", None):
                vp._magnet_drag_pts.clear()
            vp._scene_rev += 1
            vp._clear_frame_lru_cache()
        return False

    def draw_preview(self, painter: QPainter, tool: ToolType) -> None:
        vp = self._vp
        if vp._hover_stage_pt is not None and tool in (ToolType.MAGNET, ToolType.NOISE):
            rad = float(getattr(self.state, "magnet_radius", 60.0)) if tool == ToolType.MAGNET else max(8.0, self.state.brush_size * 1.4)
            hp = vp._hover_stage_pt
            painter.save()
            outer_pen = QPen(QColor("#0F172A"), 1.6)
            outer_pen.setCosmetic(True)
            painter.setPen(outer_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(hp.x, hp.y), rad, rad)
            inner_pen = QPen(QColor("#38BDF8"), 1.1)
            inner_pen.setCosmetic(True)
            painter.setPen(inner_pen)
            painter.drawEllipse(QPointF(hp.x, hp.y), rad, rad)
            painter.restore()
