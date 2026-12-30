"""Pen (Add Point), Curvature, and Delete Edge draw tools."""

from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPen, QTransform

from src.core.math.vec2 import Vec2
from src.core.math.vector_ops import get_point_curvature, set_point_curvature
from src.core.model.layers import VectorLayer
from src.core.model.shapes import VectorPath, VectorPoint
from src.core.model.types import ShapeStyle, ToolType
from src.ui.viewport.tools.base import BaseViewportTool


class DrawPenMixin:
    """ViewportWidget mixin owning Pen path creation and vector segment hit-testing."""

    def _stage_to_target_vector_local(self, pt: Vec2) -> Vec2:
        target = self._state.ensure_vector_layer()
        inv, ok = self._get_layer_world_qtransform(target, float(self._state.current_frame)).inverted()
        if not ok:
            return pt
        lp = inv.map(QPointF(pt.x, pt.y))
        return Vec2(lp.x(), lp.y())

    def _transform_path_stage_to_target_local(self, vp: VectorPath) -> VectorPath:
        """Map every vertex and Bezier handle of a stage-space VectorPath into target VectorLayer local space."""
        target = self._state.ensure_vector_layer()
        inv, ok = self._get_layer_world_qtransform(target, float(self._state.current_frame)).inverted()
        if not ok:
            return vp
        for pt in vp.points:
            lp = inv.map(QPointF(pt.pos.x, pt.pos.y))
            pt.pos = Vec2(lp.x(), lp.y())
            if pt.handle_in is not None:
                hi = inv.map(QPointF(pt.handle_in.x, pt.handle_in.y))
                pt.handle_in = Vec2(hi.x(), hi.y())
            if pt.handle_out is not None:
                ho = inv.map(QPointF(pt.handle_out.x, pt.handle_out.y))
                pt.handle_out = Vec2(ho.x(), ho.y())
        return vp

    def _layer_local_point(self, layer: VectorLayer, stage_pt: Vec2) -> Vec2:
        inv, ok = self._get_layer_world_qtransform(layer, float(self._state.current_frame)).inverted()
        if not ok:
            return stage_pt
        lp = inv.map(QPointF(stage_pt.x, stage_pt.y))
        return Vec2(lp.x(), lp.y())

    def _new_pen_style(self, closed: bool) -> ShapeStyle:
        st = self._current_style()
        st.fill_enabled = closed and bool(getattr(self._state, "draw_auto_fill", True))
        st.stroke_enabled = bool(getattr(self._state, "draw_auto_stroke", True))
        return st

    @staticmethod
    def _auto_smooth_pen_point(vp: VectorPath, idx: int, tension: float = 0.28) -> None:
        """Compute smooth Catmull-Rom Bezier handles for point idx on vp."""
        n = len(vp.points)
        if n < 3 or not (0 <= idx < n):
            return
        pt = vp.points[idx]
        p_prev = vp.points[idx - 1].pos if idx > 0 else (vp.points[-1].pos if vp.closed else None)
        p_next = vp.points[idx + 1].pos if idx < n - 1 else (vp.points[0].pos if vp.closed else None)
        if p_prev is not None and p_next is not None:
            tang = p_next - p_prev
            pt.handle_in = pt.pos - tang * tension
            pt.handle_out = pt.pos + tang * tension

    def _promote_pen_start_to_path(self, layer: VectorLayer, stage_pt: Vec2, drag_handles: bool = False) -> None:
        if len(self._pen_points) != 1:
            return
        p0_loc = self._layer_local_point(layer, self._pen_points[0].pos)
        p1_loc = self._layer_local_point(layer, stage_pt)
        vp = VectorPath(
            name="PenPath",
            points=[VectorPoint(pos=p0_loc), VectorPoint(pos=p1_loc)],
            closed=False,
            style=self._new_pen_style(closed=False),
        )
        self._state.add_shape(vp)
        p_idx = len(layer.paths) - 1
        self._pen_points.clear()
        self._pen_active_path = (p_idx, 1)
        self._pen_dragging_handles = drag_handles
        self._selected_vector_points = {(p_idx, 1)}
        self._active_vector_point = (p_idx, 1)
        self._snapshot_selected_vector_points(layer)
        self.update()

    def _handle_pen_mouse_press(self, stage_pt: Vec2, modifiers: Qt.KeyboardModifier = Qt.KeyboardModifier.NoModifier) -> None:
        layer = self._get_editable_vector_layer() or self._state.ensure_vector_layer()
        self._editing_vector_layer_id = layer.id
        ctrl_mode = bool(getattr(self._state, "pen_ctrl_to_curve", False))
        ctrl_held = bool(modifiers & Qt.KeyboardModifier.ControlModifier)
        hit_pt = self._hit_test_vector_point(stage_pt)

        # 1. Close active open curve or continue from an existing open endpoint
        if hit_pt is not None:
            hp_idx, hpt_idx = hit_pt
            if self._pen_active_path is not None:
                ap_idx, a_end = self._pen_active_path
                if hp_idx == ap_idx and 0 <= ap_idx < len(layer.paths):
                    vp = layer.paths[ap_idx]
                    opp_idx = 0 if a_end > 0 else len(vp.points) - 1
                    if not vp.closed and len(vp.points) >= 3 and hpt_idx == opp_idx:
                        vp.closed = True
                        vp.style.fill_enabled = bool(getattr(self._state, "draw_auto_fill", True))
                        self._pen_active_path = None
                        self._pen_points.clear()
                        self._selected_vector_points = {hit_pt}
                        self._active_vector_point = None
                        self._state.scene_dirty.emit()
                        self.update()
                        return
            if 0 <= hp_idx < len(layer.paths):
                vp = layer.paths[hp_idx]
                if not vp.closed and hpt_idx in (0, len(vp.points) - 1):
                    self._pen_active_path = hit_pt
                    self._pen_points.clear()
                    self._selected_vector_points = {hit_pt}
                    self._active_vector_point = None
                    self.update()
                    return
                self._pen_active_path = None
                self._pen_points.clear()
                self._selected_vector_points = {hit_pt}
                self._active_vector_point = hit_pt
                self._snapshot_selected_vector_points(layer)
                self.update()
                return

        # 2. Clicking on an existing curve segment inserts a point on that curve
        if hit_pt is None:
            seg_hit = self._find_nearest_segment_with_t(layer, stage_pt, max_dist=11.0)
            if seg_hit is not None:
                p_idx, seg_idx, t = seg_hit
                ins_idx = self._state.insert_point_on_segment(layer, p_idx, seg_idx, t)
                if ins_idx is not None:
                    self._pen_active_path = None
                    self._pen_points.clear()
                    self._selected_vector_points = {(p_idx, ins_idx)}
                    self._active_vector_point = (p_idx, ins_idx)
                    self._snapshot_selected_vector_points(layer)
                    self.update()
                    return

        # 3. Empty canvas -> extend active open curve or create a brand new curve
        local_pt = self._layer_local_point(layer, stage_pt)
        if self._pen_active_path is not None:
            ap_idx, a_end = self._pen_active_path
            if 0 <= ap_idx < len(layer.paths) and not layer.paths[ap_idx].closed and layer.paths[ap_idx].points:
                vp = layer.paths[ap_idx]
                new_pt = VectorPoint(pos=local_pt)
                if a_end == 0:
                    vp.points.insert(0, new_pt)
                    if layer.point_tracks:
                        prefix = f"{vp.id}:"
                        shifted = {}
                        for tk, tv in layer.point_tracks.items():
                            if tk.startswith(prefix):
                                parts = tk.split(":", 2)
                                if len(parts) == 3 and parts[1].isdigit():
                                    shifted[f"{prefix}{int(parts[1]) + 1}:{parts[2]}"] = tv
                                    continue
                            shifted[tk] = tv
                        layer.point_tracks = shifted
                    new_idx = 0
                    nbr_idx = 1
                else:
                    vp.points.append(new_pt)
                    new_idx = len(vp.points) - 1
                    nbr_idx = new_idx - 1
                if not getattr(self._state, "pen_sharp_corners", False) and (not ctrl_mode or ctrl_held):
                    self._auto_smooth_pen_point(vp, nbr_idx)
                self._pen_active_path = (ap_idx, new_idx)
                self._pen_dragging_handles = (not ctrl_mode) or ctrl_held
                self._selected_vector_points = {(ap_idx, new_idx)}
                self._active_vector_point = (ap_idx, new_idx)
                self._snapshot_selected_vector_points(layer)
                self._state.scene_dirty.emit()
                self.update()
                return
            self._pen_active_path = None

        if len(self._pen_points) == 1:
            self._promote_pen_start_to_path(layer, stage_pt, drag_handles=(not ctrl_mode or ctrl_held))
            return

        self._pen_points = [VectorPoint(pos=stage_pt, handle_in=stage_pt, handle_out=stage_pt)]
        self._selected_vector_points.clear()
        self._active_vector_point = None
        self.update()

    def _finish_pen_path(self, closed: bool = False) -> None:
        if len(self._pen_points) >= 2:
            pts = [
                VectorPoint(
                    self._stage_to_target_vector_local(pt.pos),
                    handle_in=self._stage_to_target_vector_local(pt.handle_in) if pt.handle_in else None,
                    handle_out=self._stage_to_target_vector_local(pt.handle_out) if pt.handle_out else None,
                )
                for pt in self._pen_points
            ]
            self._state.add_shape(VectorPath(name="PenPath", points=pts, closed=closed, style=self._new_pen_style(closed)))
        self._pen_points.clear()
        self._pen_active_path = None
        self.update()

    def _eval_segment_world_point(
        self, layer: VectorLayer, vp: VectorPath, s_idx: int, t: float, frame: float, qtf: QTransform
    ) -> Vec2:
        n = len(vp.points)
        j = (s_idx + 1) % n
        pa, pb = vp.points[s_idx], vp.points[j]
        qa = qtf.map(self._vector_point_local_pos(layer, vp, s_idx, frame))
        qb = qtf.map(self._vector_point_local_pos(layer, vp, j, frame))
        a, b = Vec2(qa.x(), qa.y()), Vec2(qb.x(), qb.y())
        if pa.handle_out is not None or pb.handle_in is not None:
            hc1 = qtf.map(QPointF(pa.handle_out.x, pa.handle_out.y)) if pa.handle_out else qa
            hc2 = qtf.map(QPointF(pb.handle_in.x, pb.handle_in.y)) if pb.handle_in else qb
            c1, c2 = Vec2(hc1.x(), hc1.y()), Vec2(hc2.x(), hc2.y())
            return (
                a * ((1.0 - t) ** 3)
                + c1 * (3.0 * (1.0 - t) ** 2 * t)
                + c2 * (3.0 * (1.0 - t) * t ** 2)
                + b * (t ** 3)
            )
        return a * (1.0 - t) + b * t

    def _find_nearest_segment_with_t(
        self, layer: VectorLayer, stage_pt: Vec2, max_dist: float = 16.0
    ) -> tuple[int, int, float] | None:
        frame = float(self._state.current_frame)
        qtf = self._get_layer_world_qtransform(layer, frame)
        best: tuple[int, int, float] | None = None
        best_d = max_dist / max(0.1, self._view_zoom)
        for p_idx, vp in enumerate(layer.paths):
            if int(frame + 1e-6) < getattr(vp, "start_frame", 0):
                continue
            n = len(vp.points)
            for s_idx in range(n if vp.closed else n - 1):
                j = (s_idx + 1) % n
                pa, pb = vp.points[s_idx], vp.points[j]
                if pa.handle_out is not None or pb.handle_in is not None:
                    for k in range(21):
                        t = k / 20.0
                        d = stage_pt.distance_to(self._eval_segment_world_point(layer, vp, s_idx, t, frame, qtf))
                        if d < best_d:
                            best_d, best = d, (p_idx, s_idx, t)
                else:
                    qa = qtf.map(self._vector_point_local_pos(layer, vp, s_idx, frame))
                    qb = qtf.map(self._vector_point_local_pos(layer, vp, j, frame))
                    a, b = Vec2(qa.x(), qa.y()), Vec2(qb.x(), qb.y())
                    dx, dy = b.x - a.x, b.y - a.y
                    l2 = dx * dx + dy * dy
                    t = 0.0 if l2 <= 1e-6 else max(0.0, min(1.0, ((stage_pt.x - a.x) * dx + (stage_pt.y - a.y) * dy) / l2))
                    d = stage_pt.distance_to(Vec2(a.x + t * dx, a.y + t * dy))
                    if d < best_d:
                        best_d, best = d, (p_idx, s_idx, t)
        return best

    def _find_nearest_segment(self, layer: VectorLayer, stage_pt: Vec2, max_dist: float = 16.0) -> tuple[int, int] | None:
        hit = self._find_nearest_segment_with_t(layer, stage_pt, max_dist=max_dist)
        return (hit[0], hit[1]) if hit is not None else None


class PenCurvatureTool(BaseViewportTool):
    """Handles Add Point / Pen, Curvature, and Delete Edge."""

    handled_tools = (
        ToolType.PEN,
        ToolType.CURVATURE,
        ToolType.DELETE_EDGE,
    )

    def on_hover(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        if tool == ToolType.PEN:
            self._vp._apply_tool_cursor()
            self._vp.update()
            return True
        return False

    def on_press(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.PEN:
            vp._handle_pen_mouse_press(stage_pt, event.modifiers())
            return True
        if tool == ToolType.CURVATURE:
            self._press_curvature(event, stage_pt)
            return True
        if tool == ToolType.DELETE_EDGE:
            layer = self.state.get_selected_layer()
            if isinstance(layer, VectorLayer):
                seg = vp._find_nearest_segment(layer, stage_pt)
                if seg is not None:
                    self.state.delete_edge_at(layer, seg[0], seg[1])
                    vp._scene_rev += 1
                    vp.update()
            return True
        return False

    def _press_curvature(self, event: QMouseEvent, stage_pt: Vec2) -> None:
        vp = self._vp
        layer = vp._get_editable_vector_layer()
        if isinstance(layer, VectorLayer):
            vp._editing_vector_layer_id = layer.id
        vp._prev_stage_pt = stage_pt
        vp._curvature_ctrl_selecting = False
        ctrl = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if not ctrl and getattr(self.state, "curvature_show_handles", True):
            h_hit = vp._hit_test_vector_handle(stage_pt)
            if h_hit is not None:
                vp._active_vector_handle = h_hit
                vp._curvature_start_vals.clear()
                vp.update()
                return
        hit_pt = vp._hit_test_vector_point(stage_pt)
        if ctrl and hit_pt is None and isinstance(layer, VectorLayer):
            vp._curvature_ctrl_selecting = True
            vp._curvature_start_vals.clear()
            vp._active_vector_handle = None
            vp._active_vector_point = None
            vp._marquee_base_points = set(vp._selected_vector_points) if shift else set()
            if not shift:
                vp._selected_vector_points.clear()
            vp._cache_marquee_world_points(layer)
            vp._marquee_selecting_points = False
            vp._active_lasso_drag = False
            vp._lasso_points = []
            vp.update()
            return
        if hit_pt is not None:
            if ctrl:
                if hit_pt in vp._selected_vector_points:
                    vp._selected_vector_points.remove(hit_pt)
                else:
                    vp._selected_vector_points.add(hit_pt)
            elif shift:
                vp._selected_vector_points.add(hit_pt)
            elif hit_pt not in vp._selected_vector_points:
                vp._selected_vector_points = {hit_pt}
            vp._active_vector_point = hit_pt
        vp._curvature_start_vals.clear()
        if isinstance(layer, VectorLayer) and not ctrl:
            targets = set(vp._selected_vector_points) if vp._selected_vector_points else ({hit_pt} if hit_pt else set())
            for p_idx, pt_idx in targets:
                if 0 <= p_idx < len(layer.paths) and 0 <= pt_idx < len(layer.paths[p_idx].points):
                    vp._curvature_start_vals[(p_idx, pt_idx)] = get_point_curvature(layer.paths[p_idx], pt_idx)
        vp.update()

    def on_move(self, event: QMouseEvent, stage_pt: Vec2, delta_stage: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.CURVATURE:
            layer = vp._get_editable_vector_layer()
            if getattr(vp, "_curvature_ctrl_selecting", False) and isinstance(layer, VectorLayer):
                if not vp._marquee_selecting_points and (event.position() - vp._drag_start_screen).manhattanLength() >= 3.0:
                    vp._active_lasso_drag = bool(vp._lasso_mode)
                    vp._lasso_points = [vp._drag_start_stage, stage_pt] if vp._active_lasso_drag else []
                    vp._marquee_selecting_points = True
                if vp._marquee_selecting_points:
                    if vp._active_lasso_drag:
                        if not vp._lasso_points or vp._lasso_points[-1].distance_to(stage_pt) >= 2.0 / max(0.1, vp._view_zoom):
                            vp._lasso_points.append(stage_pt)
                        vp._update_lasso_point_selection(layer)
                    else:
                        vp._update_marquee_point_selection(layer, vp._drag_start_stage, stage_pt)
                vp.update()
                return True
            if isinstance(layer, VectorLayer) and vp._active_vector_handle is not None:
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
                    vp.update()
            elif vp._curvature_start_vals and isinstance(layer, VectorLayer):
                delta = (event.position().x() - vp._drag_start_screen.x()) * 0.008
                for (p_idx, pt_idx), orig_k in vp._curvature_start_vals.items():
                    if 0 <= p_idx < len(layer.paths) and 0 <= pt_idx < len(layer.paths[p_idx].points):
                        smooth = max(0.0, min(2.0, orig_k + delta))
                        set_point_curvature(layer.paths[p_idx], pt_idx, smooth)
                vp._scene_rev += 1
                self.state.scene_dirty.emit()
                vp.update()
            return True

        if tool == ToolType.PEN:
            layer = vp._get_editable_vector_layer()
            if isinstance(layer, VectorLayer):
                ctrl_mode = bool(getattr(self.state, "pen_ctrl_to_curve", False))
                ctrl_held = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
                if len(vp._pen_points) == 1 and (event.position() - vp._drag_start_screen).manhattanLength() >= 6.0:
                    vp._promote_pen_start_to_path(layer, stage_pt, drag_handles=(not ctrl_mode or ctrl_held))
                elif (
                    (vp._pen_dragging_handles and (not ctrl_mode or ctrl_held))
                    or (ctrl_mode and ctrl_held and vp._pen_active_path is not None)
                ) and vp._active_vector_point is not None:
                    p_idx, pt_idx = vp._active_vector_point
                    if 0 <= p_idx < len(layer.paths) and 0 <= pt_idx < len(layer.paths[p_idx].points):
                        pt = layer.paths[p_idx].points[pt_idx]
                        lp = vp._layer_local_point(layer, stage_pt)
                        pt.handle_out = lp
                        if not (event.modifiers() & Qt.KeyboardModifier.AltModifier):
                            pt.handle_in = pt.pos * 2.0 - lp
                        vp._scene_rev += 1
                        self.state.scene_dirty.emit()
                        vp.update()
                elif vp._active_vector_point is not None and not (ctrl_mode and vp._pen_dragging_handles):
                    vp._move_selected_vector_points(layer, stage_pt, bool(event.modifiers() & Qt.KeyboardModifier.AltModifier))
            return True

        return False

    def on_release(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.CURVATURE:
            vp._active_vector_handle = None
            vp._curvature_start_vals.clear()
            vp._curvature_ctrl_selecting = False
        return False

    def draw_preview(self, painter: QPainter, tool: ToolType) -> None:
        vp = self._vp
        if tool != ToolType.PEN:
            return
        inv_z = 1.0 / max(0.1, vp._view_zoom)
        if len(vp._pen_points) == 1:
            p0 = vp._pen_points[0].pos
            painter.save()
            if vp._hover_stage_pt is not None:
                rpen = QPen(QColor("#2DD4BF"), 1.2, Qt.PenStyle.DashLine)
                rpen.setCosmetic(True)
                painter.setPen(rpen)
                painter.drawLine(QPointF(p0.x, p0.y), QPointF(vp._hover_stage_pt.x, vp._hover_stage_pt.y))
            dpen = QPen(QColor("#0F172A"), 0.8)
            dpen.setCosmetic(True)
            painter.setPen(dpen)
            painter.setBrush(QColor("#FF1E1E"))
            painter.drawEllipse(QPointF(p0.x, p0.y), 3.6 * inv_z, 3.6 * inv_z)
            painter.restore()
        elif not vp._dragging and vp._hover_stage_pt is not None:
            vlayer = vp._get_editable_vector_layer()
            if vlayer is not None:
                frame = float(self.state.current_frame)
                qtf = vp._get_layer_world_qtransform(vlayer, frame)
                if vp._pen_active_path is not None:
                    ap_idx, a_end = vp._pen_active_path
                    if 0 <= ap_idx < len(vlayer.paths):
                        vpath = vlayer.paths[ap_idx]
                        if not vpath.closed and 0 <= a_end < len(vpath.points):
                            ep = qtf.map(vp._vector_point_local_pos(vlayer, vpath, a_end, frame))
                            painter.save()
                            rpen = QPen(QColor(45, 212, 191, 180), 1.1, Qt.PenStyle.DashLine)
                            rpen.setCosmetic(True)
                            painter.setPen(rpen)
                            painter.drawLine(ep, QPointF(vp._hover_stage_pt.x, vp._hover_stage_pt.y))
                            painter.restore()
                elif vp._hit_test_vector_point(vp._hover_stage_pt) is None:
                    seg_hit = vp._find_nearest_segment_with_t(vlayer, vp._hover_stage_pt, max_dist=11.0)
                    if seg_hit is not None:
                        p_i, s_i, st_t = seg_hit
                        pt_w = vp._eval_segment_world_point(vlayer, vlayer.paths[p_i], s_i, st_t, frame, qtf)
                        painter.save()
                        hpen = QPen(QColor("#0F172A"), 1.0)
                        hpen.setCosmetic(True)
                        painter.setPen(hpen)
                        painter.setBrush(QColor("#22C55E"))
                        painter.drawEllipse(QPointF(pt_w.x, pt_w.y), 3.5 * inv_z, 3.5 * inv_z)
                        painter.restore()
