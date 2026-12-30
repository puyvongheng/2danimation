"""Stroke & per-point style tools matching the Toolbar Fill section (Hide Edge, Line Width, Stroke Exposure, Curve Profile, Color Points)."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QMouseEvent, QPainter

from src.core.interpolation.evaluator import evaluate_track
from src.core.math.vec2 import Vec2
from src.core.model.layers import VectorLayer
from src.core.model.types import ToolType
from src.ui.viewport.tools.base import BaseViewportTool


class StrokeStyleTool(BaseViewportTool):
    """Handles Hide Edge, Line Width, Stroke Exposure, Curve Profile, and Color Points."""

    handled_tools = (
        ToolType.HIDE_EDGE,
        ToolType.LINE_WIDTH,
        ToolType.STROKE_EXPOSURE,
        ToolType.CURVE_PROFILE,
        ToolType.COLOR_POINTS,
    )

    def draw_preview(self, painter: QPainter, tool: ToolType) -> None:
        if tool == ToolType.LINE_WIDTH:
            self._vp._draw_point_marquee_preview(painter)

    def on_hover(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        return False

    def on_press(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.HIDE_EDGE:
            layer = self.state.get_selected_layer()
            if isinstance(layer, VectorLayer):
                seg = vp._find_nearest_segment(layer, stage_pt)
                if seg is not None:
                    self.state.toggle_hide_edge(layer, seg[0], seg[1])
                    vp._scene_rev += 1
                    vp.update()
            return True

        if tool == ToolType.COLOR_POINTS:
            layer = self.state.get_selected_layer()
            if isinstance(layer, VectorLayer):
                inv_q, ok = vp._get_layer_world_qtransform(layer, float(self.state.current_frame)).inverted()
                if not ok:
                    return True
                loc = inv_q.map(QPointF(stage_pt.x, stage_pt.y))
                lp = Vec2(loc.x(), loc.y())
                for vpath in layer.paths:
                    for pt in vpath.points:
                        if pt.pos.distance_to(lp) <= 22.0:
                            own_tx = self.state.begin_undo_transaction("Color Point")
                            pt.point_color = self.state.active_fill_color
                            if own_tx:
                                self.state.commit_undo_transaction()
                            vp._scene_rev += 1
                            self.state.scene_dirty.emit()
                            vp.update()
                            return True
            return True

        if tool == ToolType.CURVE_PROFILE:
            deep = vp._pick_deepest_vector_at(stage_pt)
            if deep is not None:
                v_layer, p_idx = deep
                self.state.select_layer(v_layer.id)
                self.state.selected_path_idx = p_idx
            self.state.apply_stroke_width_profile("taper_both")
            vp._scene_rev += 1
            vp.update()
            return True

        if tool == ToolType.STROKE_EXPOSURE:
            vp._prev_stage_pt = stage_pt
            return True

        if tool == ToolType.LINE_WIDTH:
            vp._prev_stage_pt = stage_pt
            layer = self.state.get_selected_layer()
            vp._active_vector_point = None
            if isinstance(layer, VectorLayer):
                vp._editing_vector_layer_id = layer.id
                hit = vp._hit_test_vector_point(stage_pt)
                if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                    if hit is not None:
                        if hit in vp._selected_vector_points:
                            vp._selected_vector_points.discard(hit)
                        else:
                            vp._selected_vector_points.add(hit)
                        self.state.selection_changed.emit()
                        vp.update()
                    else:
                        shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
                        vp._cache_marquee_world_points(layer)
                        vp._marquee_selecting_points = True
                        vp._active_lasso_drag = True
                        vp._lasso_points = [stage_pt]
                        vp._marquee_base_points = set(vp._selected_vector_points) if shift else set()
                        if not shift:
                            vp._selected_vector_points.clear()
                        vp.update()
                    return True
                if hit is not None:
                    vp._active_vector_point = hit
                    if hit not in vp._selected_vector_points:
                        vp._selected_vector_points = {hit}
                    self.state.selection_changed.emit()
                    vp.update()
                elif getattr(self.state, "line_width_magnet", False):
                    vp._active_vector_point = (-1, -1)
                elif vp._selected_vector_points:
                    vp._active_vector_point = next(iter(vp._selected_vector_points))
            return True

        return False

    def on_move(self, event: QMouseEvent, stage_pt: Vec2, delta_stage: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.STROKE_EXPOSURE:
            layer = self.state.get_selected_layer()
            if isinstance(layer, VectorLayer):
                dx = stage_pt.x - vp._prev_stage_pt.x
                cur = float(evaluate_track(layer.tracks["stroke_exposure"], float(self.state.current_frame))) if "stroke_exposure" in layer.tracks else 1.0
                self.state.set_layer_property_keyframe(layer, "stroke_exposure", max(0.0, min(1.0, cur + dx * 0.005)))
                vp._prev_stage_pt = stage_pt
                vp.update()
            return True

        if tool == ToolType.LINE_WIDTH and vp._marquee_selecting_points and vp._active_lasso_drag:
            layer = self.state.get_selected_layer()
            if isinstance(layer, VectorLayer):
                if not vp._lasso_points or vp._lasso_points[-1].distance_to(stage_pt) >= 2.0 / max(0.1, vp._view_zoom):
                    vp._lasso_points.append(stage_pt)
                vp._update_lasso_point_selection(layer)
                vp.update()
            return True

        if tool == ToolType.LINE_WIDTH and vp._active_vector_point is not None:
            layer = self.state.get_selected_layer()
            if isinstance(layer, VectorLayer):
                dx = stage_pt.x - vp._prev_stage_pt.x
                dy = stage_pt.y - vp._prev_stage_pt.y
                delta = dx - dy
                use_magnet = bool(getattr(self.state, "line_width_magnet", False))
                mag_rad = max(8.0, float(getattr(self.state, "line_width_magnet_radius", 2.20)) * 40.0)
                qtf = vp._get_layer_world_qtransform(layer, float(self.state.current_frame))
                if use_magnet:
                    targets_w: list[tuple[int, int, float]] = []
                    for p_i, vpath in enumerate(layer.paths):
                        for pt_i, _pt in enumerate(vpath.points):
                            wp = qtf.map(vp._vector_point_local_pos(layer, vpath, pt_i, float(self.state.current_frame)))
                            d = math.hypot(wp.x() - vp._drag_start_stage.x, wp.y() - vp._drag_start_stage.y)
                            if d <= mag_rad:
                                targets_w.append((p_i, pt_i, 1.0 - (d / mag_rad)))
                else:
                    raw_t = (
                        set(vp._selected_vector_points)
                        if vp._active_vector_point in vp._selected_vector_points and len(vp._selected_vector_points) > 1
                        else {vp._active_vector_point}
                    )
                    targets_w = [(p_i, pt_i, 1.0) for (p_i, pt_i) in raw_t]
                changed = False
                for p_i, pt_i, falloff in targets_w:
                    if 0 <= p_i < len(layer.paths) and 0 <= pt_i < len(layer.paths[p_i].points):
                        vpath = layer.paths[p_i]
                        pt = vpath.points[pt_i]
                        kw = f"{vpath.id}:{pt_i}:width"
                        cur_w = (
                            float(evaluate_track(layer.point_tracks[kw], float(self.state.current_frame)))
                            if kw in layer.point_tracks
                            else pt.width
                        )
                        new_w = max(0.03, min(10.0, cur_w + delta * 0.015 * falloff))
                        self.state.set_vector_point_width(layer, p_i, pt_i, new_w, emit_dirty=False)
                        changed = True
                if changed:
                    vp._prev_stage_pt = stage_pt
                    vp._scene_rev += 1
                    self.state.scene_dirty.emit()
                    vp.update()
            return True

        return False
