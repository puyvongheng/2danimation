"""Point & path selection, marquee/lasso selection, transform box, and numeric point transform helpers."""

from __future__ import annotations

import copy
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPen, QPolygonF

from src.core.interpolation.evaluator import evaluate_track
from src.core.math.vec2 import Vec2
from src.core.model.layers import BoneLayer, VectorLayer
from src.core.model.shapes import VectorPath
from src.core.model.types import ToolType
from src.ui.components.transform_box import MohoTransformBox
from src.ui.viewport.tools.base import BaseViewportTool


class DrawSelectPointsMixin:
    """ViewportWidget mixin owning vector point/path selection and the 9-handle point transform box."""

    def select_all_points(self) -> bool:
        if self._state.active_tool in (
            ToolType.SELECT_BONE,
            ToolType.POSE_BONE,
            ToolType.IK_POSE,
            ToolType.BONE_STRENGTH,
            ToolType.OFFSET_BONE,
            ToolType.REPARENT_BONE,
            ToolType.ADD_BONE,
            ToolType.SKETCH_BONES,
        ):
            bl = self._find_active_bone_layer()
            if isinstance(bl, BoneLayer) and bl.bones:
                self._state.selected_bone_ids = [b.id for b in bl.bones if not b.shy]
                self._state.selected_bone_id = self._state.selected_bone_ids[0] if self._state.selected_bone_ids else None
                self._state.selection_changed.emit()
                self.update()
                return True
        layer = self._get_editable_vector_layer()
        if layer is None:
            return False
        self._editing_vector_layer_id = layer.id
        active_pidx = self._editing_path_idx if self._editing_path_idx is not None else self._state.selected_path_idx
        pts: set[tuple[int, int]] = set()
        for p_idx, vp in enumerate(layer.paths):
            if active_pidx is not None and p_idx != active_pidx:
                continue
            for pt_idx in range(len(vp.points)):
                pts.add((p_idx, pt_idx))
        self._selected_vector_points = pts
        self._active_vector_point = next(iter(pts), None)
        self._sync_selected_path_indices_from_points(layer)
        self.update()
        return True

    def clear_point_selection(self) -> None:
        self._selected_vector_points.clear()
        self._active_vector_point = None
        self._active_vector_handle = None
        self._pt_box_pivot = None
        self._sync_selected_path_indices_from_points(None)
        self.update()

    def invert_selected_points(self) -> bool:
        layer = self._get_editable_vector_layer()
        if layer is None:
            return False
        self._editing_vector_layer_id = layer.id
        active_pidx = self._editing_path_idx if self._editing_path_idx is not None else self._state.selected_path_idx
        all_pts: set[tuple[int, int]] = set()
        for p_idx, vp in enumerate(layer.paths):
            if active_pidx is not None and p_idx != active_pidx:
                continue
            for pt_idx in range(len(vp.points)):
                all_pts.add((p_idx, pt_idx))
        self._selected_vector_points = all_pts - self._selected_vector_points
        self._active_vector_point = next(iter(self._selected_vector_points), None)
        self._pt_box_pivot = None
        self._sync_selected_path_indices_from_points(layer)
        self.update()
        return True

    def delete_selected_points(self) -> bool:
        """Delete currently selected vector points (Moho Backspace/Delete behavior)."""
        if not self._selected_vector_points:
            return False
        layer = self._get_editable_vector_layer()
        if not isinstance(layer, VectorLayer):
            return False
        by_path: dict[int, set[int]] = {}
        for p_idx, pt_idx in self._selected_vector_points:
            if 0 <= p_idx < len(layer.paths) and 0 <= pt_idx < len(layer.paths[p_idx].points):
                by_path.setdefault(p_idx, set()).add(pt_idx)
        if not by_path:
            return False
        own_tx = self._state.begin_undo_transaction("Delete Points")
        for p_idx in sorted(by_path.keys(), reverse=True):
            vp = layer.paths[p_idx]
            del_idxs = by_path[p_idx]
            new_pts = [pt for i, pt in enumerate(vp.points) if i not in del_idxs]
            if len(new_pts) < 2:
                layer.paths.pop(p_idx)
            else:
                vp.points = new_pts
                if len(new_pts) == 2:
                    vp.closed = False
                if vp.hidden_edges:
                    vp.hidden_edges = [e for e in vp.hidden_edges if e < len(new_pts)]
        self._selected_vector_points.clear()
        self._active_vector_point = None
        self._active_vector_handle = None
        self._pt_box_handle = None
        self._pt_box_start_bounds = None
        self._pt_box_snapshot.clear()
        self._pt_box_rot_deg = 0.0
        if own_tx:
            self._state.commit_undo_transaction()
        self._sync_selected_path_indices_from_points(layer)
        self._scene_rev += 1
        self._state.scene_dirty.emit()
        self.update()
        return True

    def _selected_points_raw_bounds(self, layer: VectorLayer, frame: float) -> QRectF | None:
        """Compute raw world-space bounding rect of the currently selected vector points."""
        if len(self._selected_vector_points) < 2:
            return None
        qtf = self._get_layer_world_qtransform(layer, frame)
        xs: list[float] = []
        ys: list[float] = []
        for p_idx, pt_idx in self._selected_vector_points:
            if 0 <= p_idx < len(layer.paths):
                vpath = layer.paths[p_idx]
                if int(frame + 1e-6) >= getattr(vpath, "start_frame", 0) and 0 <= pt_idx < len(vpath.points):
                    wp = qtf.map(self._vector_point_local_pos(layer, vpath, pt_idx, frame))
                    xs.append(wp.x())
                    ys.append(wp.y())
        if len(xs) < 2:
            return None
        return QRectF(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))

    def _selected_points_oriented_box(self, layer: VectorLayer, frame: float) -> tuple[QRectF, float] | None:
        """Return (unrotated_world_rect_centered_at_obb_center, rot_deg) so Transform Points follows rotated shapes."""
        if len(self._selected_vector_points) < 2:
            return None
        qtf = self._get_layer_world_qtransform(layer, frame)
        pts_map: dict[tuple[int, int], QPointF] = {}
        xs: list[float] = []
        ys: list[float] = []
        for p_idx, pt_idx in self._selected_vector_points:
            if 0 <= p_idx < len(layer.paths):
                vpath = layer.paths[p_idx]
                if int(frame + 1e-6) >= getattr(vpath, "start_frame", 0) and 0 <= pt_idx < len(vpath.points):
                    wp = qtf.map(self._vector_point_local_pos(layer, vpath, pt_idx, frame))
                    pts_map[(p_idx, pt_idx)] = wp
                    xs.append(wp.x())
                    ys.append(wp.y())
        if len(xs) < 2:
            return None
        w_pts = list(pts_map.values())
        by_path: dict[int, list[int]] = {}
        for pi, pti in pts_map:
            by_path.setdefault(pi, []).append(pti)

        fit_pts: list[QPointF] = list(w_pts)
        straight_cands: list[float] = []
        for pi, idxs in by_path.items():
            vpath = layer.paths[pi]
            n_vp = len(vpath.points)
            if len(idxs) == n_vp and n_vp >= 2:
                qp_w = qtf.map(self._build_animated_local_qpath(layer, vpath, frame))
                if not qp_w.isEmpty():
                    for sk in range(33):
                        fit_pts.append(qp_w.pointAtPercent(sk / 32.0))
            else:
                idx_set = set(idxs)
                for pti in sorted(idxs):
                    nxt = (pti + 1) % n_vp
                    if nxt in idx_set and (vpath.closed or pti + 1 < n_vp):
                        pa_w = pts_map[(pi, pti)]
                        pb_w = pts_map[(pi, nxt)]
                        pt_a, pt_b = vpath.points[pti], vpath.points[nxt]
                        if pt_a.handle_out is not None or pt_b.handle_in is not None:
                            c1 = qtf.map(self._deform_handle_local(layer, vpath, pti, pt_a.handle_out, frame)) if pt_a.handle_out is not None else pa_w
                            c2 = qtf.map(self._deform_handle_local(layer, vpath, nxt, pt_b.handle_in, frame)) if pt_b.handle_in is not None else pb_w
                            for t_s in (0.2, 0.4, 0.5, 0.6, 0.8):
                                u = 1.0 - t_s
                                bx = (u**3) * pa_w.x() + 3 * (u**2) * t_s * c1.x() + 3 * u * (t_s**2) * c2.x() + (t_s**3) * pb_w.x()
                                by = (u**3) * pa_w.y() + 3 * (u**2) * t_s * c1.y() + 3 * u * (t_s**2) * c2.y() + (t_s**3) * pb_w.y()
                                fit_pts.append(QPointF(bx, by))
                        else:
                            dx, dy = pb_w.x() - pa_w.x(), pb_w.y() - pa_w.y()
                            if math.hypot(dx, dy) > 4.0:
                                ang = math.degrees(math.atan2(dy, dx))
                                while ang <= -45.0:
                                    ang += 90.0
                                while ang > 45.0:
                                    ang -= 90.0
                                if abs(ang) > 1.0 and not any(abs(ang - c) < 1.0 for c in straight_cands):
                                    straight_cands.append(ang)
            if len(idxs) >= 3:
                idx_set = set(idxs)
                for pti in sorted(idxs):
                    nxt = (pti + 1) % n_vp
                    if nxt in idx_set and (vpath.closed or pti + 1 < n_vp):
                        pt_a, pt_b = vpath.points[pti], vpath.points[nxt]
                        if pt_a.handle_out is None and pt_b.handle_in is None:
                            pa_w, pb_w = pts_map[(pi, pti)], pts_map[(pi, nxt)]
                            dx, dy = pb_w.x() - pa_w.x(), pb_w.y() - pa_w.y()
                            if math.hypot(dx, dy) > 4.0:
                                ang = math.degrees(math.atan2(dy, dx))
                                while ang <= -45.0:
                                    ang += 90.0
                                while ang > 45.0:
                                    ang -= 90.0
                                if abs(ang) > 1.0 and not any(abs(ang - c) < 1.0 for c in straight_cands):
                                    straight_cands.append(ang)

        fxs = [p.x() for p in fit_pts]
        fys = [p.y() for p in fit_pts]
        aabb = QRectF(min(fxs), min(fys), max(fxs) - min(fxs), max(fys) - min(fys))
        aabb_cx, aabb_cy = aabb.center().x(), aabb.center().y()

        sel_key = (layer.id, frozenset(pts_map.keys()))
        rot_deg: float | None = self._pt_box_persistent_rot.get(sel_key)
        if rot_deg is None:
            cands = list(straight_cands)
            # Principal axis (PCA) of actual curve points — aligns OBB cleanly to rotated ovals/limbs
            if len(fit_pts) >= 4:
                mx = sum(fxs) / len(fit_pts)
                my = sum(fys) / len(fit_pts)
                cxx = sum((x - mx) * (x - mx) for x in fxs)
                cyy = sum((y - my) * (y - my) for y in fys)
                cxy = sum((x - mx) * (y - my) for x, y in zip(fxs, fys))
                if abs(cxx - cyy) > 1e-3 or abs(cxy) > 1e-3:
                    pca_ang = 0.5 * math.degrees(math.atan2(2.0 * cxy, cxx - cyy))
                    while pca_ang <= -45.0:
                        pca_ang += 90.0
                    while pca_ang > 45.0:
                        pca_ang -= 90.0
                    if abs(pca_ang) > 1.0 and not any(abs(pca_ang - c) < 1.0 for c in cands):
                        cands.append(pca_ang)
            aabb_area = max(1.0, aabb.width()) * max(1.0, aabb.height())
            best_ang = 0.0
            best_area = aabb_area * 0.92
            for ang in cands:
                rad = math.radians(-ang)
                ca, sa = math.cos(rad), math.sin(rad)
                uxs = [(p.x() - aabb_cx) * ca - (p.y() - aabb_cy) * sa for p in fit_pts]
                uys = [(p.x() - aabb_cx) * sa + (p.y() - aabb_cy) * ca for p in fit_pts]
                area = max(1.0, max(uxs) - min(uxs)) * max(1.0, max(uys) - min(uys))
                if area < best_area:
                    best_area = area
                    best_ang = ang
            rot_deg = best_ang

        if abs(rot_deg) <= 1e-4:
            return aabb, 0.0

        rad = math.radians(-rot_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        uxs = [(p.x() - aabb_cx) * ca - (p.y() - aabb_cy) * sa for p in fit_pts]
        uys = [(p.x() - aabb_cx) * sa + (p.y() - aabb_cy) * ca for p in fit_pts]
        min_ux, max_ux = min(uxs), max(uxs)
        min_uy, max_uy = min(uys), max(uys)
        w = max(10.0, max_ux - min_ux)
        h = max(10.0, max_uy - min_uy)
        ucx = 0.5 * (min_ux + max_ux)
        ucy = 0.5 * (min_uy + max_uy)
        rad_p = math.radians(rot_deg)
        cp, sp = math.cos(rad_p), math.sin(rad_p)
        wc_x = aabb_cx + ucx * cp - ucy * sp
        wc_y = aabb_cy + ucx * sp + ucy * cp
        return QRectF(wc_x - w * 0.5, wc_y - h * 0.5, w, h), rot_deg

    @staticmethod
    def _rotate_xy_deg(x: float, y: float, cx: float, cy: float, deg: float) -> tuple[float, float]:
        if abs(deg) <= 1e-6:
            return x, y
        r = math.radians(deg)
        c, s = math.cos(r), math.sin(r)
        dx, dy = x - cx, y - cy
        return cx + dx * c - dy * s, cy + dx * s + dy * c

    def _clone_selected_paths_for_drag(self, layer: VectorLayer) -> None:
        """Clone selected vector path(s) in-place on <Alt>+drag so the user drags the duplicate."""
        path_indices = sorted({p_i for (p_i, _pt_i) in self._selected_vector_points if 0 <= p_i < len(layer.paths)})
        if not path_indices:
            return
        new_sel: set[tuple[int, int]] = set()
        new_p_indices: list[int] = []
        for p_i in path_indices:
            cloned = copy.deepcopy(layer.paths[p_i])
            cloned.id = VectorPath().id
            cloned.name = f"{cloned.name}_copy"
            layer.paths.append(cloned)
            new_pi = len(layer.paths) - 1
            new_p_indices.append(new_pi)
            for pt_i in range(len(cloned.points)):
                if (p_i, pt_i) in self._selected_vector_points:
                    new_sel.add((new_pi, pt_i))
        self._selected_vector_points = new_sel
        self._state.selected_path_indices = new_p_indices
        self._state.selected_path_idx = new_p_indices[-1] if new_p_indices else None
        self._state.scene_dirty.emit()

    def _hit_test_point_transform_box(self, stage_pt: Vec2) -> str | None:
        if self._state.active_tool != ToolType.TRANSFORM_POINTS:
            return None
        layer = self._get_editable_vector_layer()
        if layer is None:
            return None
        obb = self._selected_points_oriented_box(layer, float(self._state.current_frame))
        if obb is None:
            return None
        raw_box, rot_deg = obb
        self._last_hover_box_rot = float(rot_deg) + float(self._view_rotation)
        inv_zoom = 1.0 / max(0.1, self._view_zoom)
        bc = raw_box.center()
        hx, hy = self._rotate_xy_deg(stage_pt.x, stage_pt.y, bc.x(), bc.y(), -rot_deg)
        if self._pt_box_pivot is not None:
            px, py = self._rotate_xy_deg(self._pt_box_pivot.x, self._pt_box_pivot.y, bc.x(), bc.y(), -rot_deg)
            center_pt = QPointF(px, py)
        else:
            center_pt = None
        return MohoTransformBox.hit_test(
            hx,
            hy,
            raw_box,
            inv_zoom,
            center_pt=center_pt,
            center_hit_name="PIVOT",
            inside_hit_name="MOVE",
            tol_px=8.0,
        )

    def _snapshot_point_box(self, layer: VectorLayer) -> QRectF | None:
        frame = float(self._state.current_frame)
        qtf = self._get_layer_world_qtransform(layer, frame)
        snap: dict[tuple[int, int], tuple[Vec2, Vec2 | None, Vec2 | None, Vec2]] = {}
        for p_idx, pt_idx in self._selected_vector_points:
            if 0 <= p_idx < len(layer.paths):
                vpath = layer.paths[p_idx]
                if int(frame + 1e-6) >= getattr(vpath, "start_frame", 0) and 0 <= pt_idx < len(vpath.points):
                    pt = vpath.points[pt_idx]
                    lpos = self._vector_point_local_pos(layer, vpath, pt_idx, frame)
                    wp = qtf.map(lpos)
                    wh_in = qtf.map(self._deform_handle_local(layer, vpath, pt_idx, pt.handle_in, frame)) if pt.handle_in is not None else None
                    wh_out = qtf.map(self._deform_handle_local(layer, vpath, pt_idx, pt.handle_out, frame)) if pt.handle_out is not None else None
                    wpos = Vec2(wp.x(), wp.y())
                    snap[(p_idx, pt_idx)] = (
                        wpos,
                        Vec2(wh_in.x(), wh_in.y()) if wh_in is not None else None,
                        Vec2(wh_out.x(), wh_out.y()) if wh_out is not None else None,
                        Vec2(lpos.x(), lpos.y()),
                    )
        self._pt_box_snapshot = snap
        self._pt_box_stroke_widths: dict[int, float] = {}
        self._pt_box_pt_widths: dict[tuple[int, int], float] = {}
        for p_idx, vpath in enumerate(layer.paths):
            if vpath.points and all((p_idx, k) in snap for k in range(len(vpath.points))):
                sw_tr = layer.point_tracks.get(f"{vpath.id}:stroke_width")
                base_sw = float(evaluate_track(sw_tr, frame)) if sw_tr is not None else float(vpath.style.stroke_width)
                self._pt_box_stroke_widths[p_idx] = base_sw
                for pt_idx, pt in enumerate(vpath.points):
                    pw = getattr(pt, "width", None)
                    if pw is not None:
                        self._pt_box_pt_widths[(p_idx, pt_idx)] = float(pw)
        obb = self._selected_points_oriented_box(layer, frame)
        if obb is None:
            self._pt_box_start_bounds = None
            return None
        bounds, base_rot = obb
        self._pt_box_start_bounds = bounds
        self._pt_box_base_rot_deg = base_rot
        self._pt_box_rot_deg = base_rot
        sel_key = (layer.id, frozenset(snap.keys()))
        self._pt_box_base_scale = self._pt_box_persistent_scale.get(sel_key, (1.0, 1.0))
        self._pt_box_pivot_start = Vec2(self._pt_box_pivot.x, self._pt_box_pivot.y) if self._pt_box_pivot is not None else None
        return bounds

    def _apply_point_box_transform(self, layer: VectorLayer, stage_pt: Vec2, modifiers: Qt.KeyboardModifier) -> None:
        if not self._pt_box_handle:
            return
        if self._pt_box_handle == "PIVOT":
            alt = bool(modifiers & Qt.KeyboardModifier.AltModifier)
            snapped = self._snap_stage_point_to_guides(stage_pt, alt)
            self._pt_box_pivot = Vec2(snapped.x, snapped.y)
            self.update()
            return
        if not self._pt_box_snapshot or self._pt_box_start_bounds is None:
            return
        frame = float(self._state.current_frame)
        inv, inv_ok = self._get_layer_world_qtransform(layer, frame).inverted()
        if not inv_ok:
            return
        box = self._pt_box_start_bounds
        handle = self._pt_box_handle
        cx, cy = box.center().x(), box.center().y()
        piv_x = self._pt_box_pivot.x if self._pt_box_pivot is not None else cx
        piv_y = self._pt_box_pivot.y if self._pt_box_pivot is not None else cy
        alt = bool(modifiers & Qt.KeyboardModifier.AltModifier)

        def _write_pt(p_idx: int, pt_idx: int, w_pos: Vec2, w_in: Vec2 | None, w_out: Vec2 | None) -> None:
            lp = inv.map(QPointF(w_pos.x, w_pos.y))
            new_lpos = Vec2(lp.x(), lp.y())
            self._state.set_vector_point_pos(layer, p_idx, pt_idx, new_lpos, emit_dirty=False)
            if 0 <= p_idx < len(layer.paths) and 0 <= pt_idx < len(layer.paths[p_idx].points):
                vpath = layer.paths[p_idx]
                pt = vpath.points[pt_idx]
                lin_v = None
                lout_v = None
                if w_in is not None and pt.handle_in is not None:
                    lin_q = inv.map(QPointF(w_in.x, w_in.y))
                    lin_v = self._undeform_handle_local(layer, vpath, pt_idx, Vec2(lin_q.x(), lin_q.y()), frame) if frame > 0 else Vec2(lin_q.x(), lin_q.y())
                    if frame > 0:
                        raw_p = self._vector_point_raw_local_pos(layer, vpath, pt_idx, frame)
                        lin_v = Vec2(raw_p.x() + (lin_v.x - pt.pos.x), raw_p.y() + (lin_v.y - pt.pos.y))
                if w_out is not None and pt.handle_out is not None:
                    lout_q = inv.map(QPointF(w_out.x, w_out.y))
                    lout_v = self._undeform_handle_local(layer, vpath, pt_idx, Vec2(lout_q.x(), lout_q.y()), frame) if frame > 0 else Vec2(lout_q.x(), lout_q.y())
                    if frame > 0:
                        raw_p = self._vector_point_raw_local_pos(layer, vpath, pt_idx, frame)
                        lout_v = Vec2(raw_p.x() + (lout_v.x - pt.pos.x), raw_p.y() + (lout_v.y - pt.pos.y))
                if lin_v is not None or lout_v is not None:
                    self._state.set_vector_point_handles(layer, p_idx, pt_idx, lin_v, lout_v, emit_dirty=False)

        if handle == "MOVE":
            raw_dx = stage_pt.x - self._drag_start_stage.x
            raw_dy = stage_pt.y - self._drag_start_stage.y
            moved_path_ids = {p_i for (p_i, _pt_i) in self._pt_box_snapshot.keys()}
            sib_rects: list[QRectF] = []
            qtf_layer = self._get_layer_world_qtransform(layer, frame)
            for p_i, vp_sib in enumerate(layer.paths):
                if p_i in moved_path_ids or int(frame + 1e-6) < getattr(vp_sib, "start_frame", 0) or not vp_sib.points:
                    continue
                qp_sib = self._build_animated_local_qpath(layer, vp_sib, frame)
                if not qp_sib.isEmpty():
                    sib_rects.append(qtf_layer.map(qp_sib).boundingRect())
            sib_rects.extend(self._collect_sibling_layer_rects({layer.id}))
            snapped_dx, snapped_dy = self._snap_rect_move_to_guides(
                0.0, 0.0, box, raw_dx, raw_dy, sib_rects, disabled=alt
            )
            delta = Vec2(snapped_dx, snapped_dy)
            self._hud_text = f"dx: {delta.x:+.0f}  dy: {delta.y:+.0f}"
            if self._pt_box_pivot_start is not None:
                self._pt_box_pivot = self._pt_box_pivot_start + delta
            for (p_idx, pt_idx), (wp, wh_in, wh_out, _lp) in self._pt_box_snapshot.items():
                _write_pt(p_idx, pt_idx, wp + delta, wh_in + delta if wh_in else None, wh_out + delta if wh_out else None)
        elif handle == "ROT":
            a0 = math.atan2(self._drag_start_stage.y - piv_y, self._drag_start_stage.x - piv_x)
            a1 = math.atan2(stage_pt.y - piv_y, stage_pt.x - piv_x)
            ang = a1 - a0
            self._pt_box_rot_deg = self._pt_box_base_rot_deg + math.degrees(ang)
            sel_key = (layer.id, frozenset(self._pt_box_snapshot.keys()))
            self._pt_box_persistent_rot[sel_key] = self._pt_box_rot_deg
            cos_a, sin_a = math.cos(ang), math.sin(ang)

            def _rot(v: Vec2) -> Vec2:
                rx, ry = v.x - piv_x, v.y - piv_y
                return Vec2(piv_x + rx * cos_a - ry * sin_a, piv_y + rx * sin_a + ry * cos_a)

            for (p_idx, pt_idx), (wp, wh_in, wh_out, _lp) in self._pt_box_snapshot.items():
                _write_pt(p_idx, pt_idx, _rot(wp), _rot(wh_in) if wh_in else None, _rot(wh_out) if wh_out else None)
        else:
            b_deg = self._pt_box_base_rot_deg
            lp_sx, lp_sy = self._rotate_xy_deg(stage_pt.x, stage_pt.y, cx, cy, -b_deg)
            lp_px, lp_py = self._rotate_xy_deg(piv_x, piv_y, cx, cy, -b_deg)
            use_piv = alt or (self._pt_box_pivot is not None)
            ax = lp_px if use_piv else (box.right() if "L" in handle else (box.left() if "R" in handle else lp_px))
            ay = lp_py if use_piv else (box.bottom() if "T" in handle else (box.top() if "B" in handle else lp_py))
            hx0 = box.left() if "L" in handle else (box.right() if "R" in handle else cx)
            hy0 = box.top() if "T" in handle else (box.bottom() if "B" in handle else cy)
            dx0, dy0 = hx0 - ax, hy0 - ay
            sx = 1.0
            sy = 1.0
            has_x = ("L" in handle or "R" in handle) and abs(dx0) > 1e-3
            has_y = ("T" in handle or "B" in handle) and abs(dy0) > 1e-3
            if has_x and has_y and not alt:
                d2 = dx0 * dx0 + dy0 * dy0
                factor = ((lp_sx - ax) * dx0 + (lp_sy - ay) * dy0) / max(1e-6, d2)
                if abs(factor) < 0.02:
                    factor = 0.02 if factor >= 0 else -0.02
                sx = sy = factor
            else:
                if has_x:
                    sx = (lp_sx - ax) / dx0
                    if abs(sx) < 0.02:
                        sx = 0.02 if sx >= 0 else -0.02
                if has_y:
                    sy = (lp_sy - ay) / dy0
                    if abs(sy) < 0.02:
                        sy = 0.02 if sy >= 0 else -0.02
            if abs(b_deg) < 1.0:
                sel_p_idxs = {p_idx for (p_idx, _pt_idx) in self._pt_box_snapshot.keys()}
                sx, sy = self._snap_resize_scales(
                    box,
                    ax,
                    ay,
                    sx,
                    sy,
                    has_x,
                    has_y,
                    handle,
                    exclude_path_indices=sel_p_idxs,
                    disabled=bool(modifiers & Qt.KeyboardModifier.ControlModifier),
                    keep_aspect=(has_x and has_y and not alt),
                )
            self._hud_text = f"W: {box.width() * abs(sx):.0f}  H: {box.height() * abs(sy):.0f}"
            sel_key = (layer.id, frozenset(self._pt_box_snapshot.keys()))
            self._pt_box_persistent_scale[sel_key] = (
                self._pt_box_base_scale[0] * sx,
                self._pt_box_base_scale[1] * sy,
            )
            for (p_idx, pt_idx), (wp, wh_in, wh_out, _lp) in self._pt_box_snapshot.items():
                def _sc(v: Vec2) -> Vec2:
                    vx, vy = self._rotate_xy_deg(v.x, v.y, cx, cy, -b_deg)
                    nx, ny = ax + (vx - ax) * sx, ay + (vy - ay) * sy
                    rx, ry = self._rotate_xy_deg(nx, ny, cx, cy, b_deg)
                    return Vec2(rx, ry)
                _write_pt(p_idx, pt_idx, _sc(wp), _sc(wh_in) if wh_in else None, _sc(wh_out) if wh_out else None)

            if getattr(self._state, "scale_strokes_with_points", False):
                stroke_scale = max(0.05, (abs(sx) + abs(sy)) * 0.5)
                for p_idx, base_sw in getattr(self, "_pt_box_stroke_widths", {}).items():
                    if 0 <= p_idx < len(layer.paths) and base_sw > 0.0:
                        vp = layer.paths[p_idx]
                        new_sw = max(0.1, round(base_sw * stroke_scale, 3))
                        if frame <= 0.0:
                            vp.style.stroke_width = new_sw
                            sw_tr = layer.point_tracks.get(f"{vp.id}:stroke_width")
                            if sw_tr is not None:
                                sw_tr.default_value = new_sw
                                if sw_tr.keyframes:
                                    sw_tr.set_keyframe(0, new_sw)
                        else:
                            from src.core.model.keyframes import KeyframeTrack as _KfTrack
                            tkey = f"{vp.id}:stroke_width"
                            sw_tr = layer.point_tracks.get(tkey)
                            if sw_tr is None:
                                sw_tr = _KfTrack(property_name=tkey, default_value=float(vp.style.stroke_width))
                                sw_tr.set_keyframe(0, float(vp.style.stroke_width))
                                layer.point_tracks[tkey] = sw_tr
                            sw_tr.set_keyframe(int(round(frame)), new_sw)
                for (p_idx, pt_idx), base_pw in getattr(self, "_pt_box_pt_widths", {}).items():
                    if 0 <= p_idx < len(layer.paths) and 0 <= pt_idx < len(layer.paths[p_idx].points):
                        layer.paths[p_idx].points[pt_idx].width = max(0.1, round(base_pw * stroke_scale, 3))

        self._point_drag_dirty = True
        self._scene_rev += 1
        self._state.live_transform_changed.emit()
        self.update()

    def get_selected_points_transform_info(self, layer: VectorLayer) -> dict[str, float | int] | None:
        """Return live Position (X, Y), Scale (sx, sy), and Angle (deg) for selected points/object in layer."""
        if not isinstance(layer, VectorLayer) or not self._selected_vector_points:
            return None
        frame = float(self._state.current_frame)
        valid_pts = [
            (p_idx, pt_idx)
            for (p_idx, pt_idx) in self._selected_vector_points
            if 0 <= p_idx < len(layer.paths)
            and int(frame + 1e-6) >= getattr(layer.paths[p_idx], "start_frame", 0)
            and 0 <= pt_idx < len(layer.paths[p_idx].points)
        ]
        if not valid_pts:
            return None
        qtf = self._get_layer_world_qtransform(layer, frame)
        if len(valid_pts) == 1:
            p_idx, pt_idx = valid_pts[0]
            wp = qtf.map(self._vector_point_local_pos(layer, layer.paths[p_idx], pt_idx, frame))
            return {"count": 1, "x": float(wp.x()), "y": float(wp.y()), "sx": 1.0, "sy": 1.0, "angle": 0.0}

        sel_key = (layer.id, frozenset(valid_pts))
        if self._pt_box_handle == "ROT" and self._pt_box_start_bounds is not None:
            base_box = self._pt_box_start_bounds
            rot_deg = float(self._pt_box_rot_deg)
            delta_deg = rot_deg - self._pt_box_base_rot_deg
            if self._pt_box_pivot is not None and abs(delta_deg) > 1e-6:
                cx, cy = self._rotate_xy_deg(
                    base_box.center().x(), base_box.center().y(),
                    self._pt_box_pivot.x, self._pt_box_pivot.y, delta_deg,
                )
            else:
                cx, cy = base_box.center().x(), base_box.center().y()
        else:
            obb = self._selected_points_oriented_box(layer, frame)
            if obb is None:
                return None
            raw_box, rot_deg = obb
            cx, cy = raw_box.center().x(), raw_box.center().y()
        sx, sy = self._pt_box_persistent_scale.get(sel_key, (1.0, 1.0))
        return {
            "count": len(valid_pts),
            "x": float(cx),
            "y": float(cy),
            "sx": float(sx),
            "sy": float(sy),
            "angle": float(rot_deg),
        }

    def _transform_selected_points_numeric(self, layer: VectorLayer, label: str, map_world_pt) -> bool:
        """Apply a numeric world-space transform (move/scale/rotate) to selected vector points + handles."""
        if not isinstance(layer, VectorLayer) or not self._selected_vector_points:
            return False
        frame = float(self._state.current_frame)
        qtf = self._get_layer_world_qtransform(layer, frame)
        inv, inv_ok = qtf.inverted()
        if not inv_ok:
            return False
        snap: list[tuple[int, int, Vec2, Vec2 | None, Vec2 | None]] = []
        for p_idx, pt_idx in sorted(self._selected_vector_points):
            if 0 <= p_idx < len(layer.paths):
                vpath = layer.paths[p_idx]
                if int(frame + 1e-6) >= getattr(vpath, "start_frame", 0) and 0 <= pt_idx < len(vpath.points):
                    pt = vpath.points[pt_idx]
                    wp = qtf.map(self._vector_point_local_pos(layer, vpath, pt_idx, frame))
                    wh_in = qtf.map(self._deform_handle_local(layer, vpath, pt_idx, pt.handle_in, frame)) if pt.handle_in is not None else None
                    wh_out = qtf.map(self._deform_handle_local(layer, vpath, pt_idx, pt.handle_out, frame)) if pt.handle_out is not None else None
                    snap.append((
                        p_idx,
                        pt_idx,
                        Vec2(wp.x(), wp.y()),
                        Vec2(wh_in.x(), wh_in.y()) if wh_in is not None else None,
                        Vec2(wh_out.x(), wh_out.y()) if wh_out is not None else None,
                    ))
        if not snap:
            return False
        own_tx = self._state.begin_undo_transaction(label)
        for p_idx, pt_idx, wp, wh_in, wh_out in snap:
            nw = map_world_pt(wp)
            lp = inv.map(QPointF(nw.x, nw.y))
            self._state.set_vector_point_pos(layer, p_idx, pt_idx, Vec2(lp.x(), lp.y()), emit_dirty=False)
            vpath = layer.paths[p_idx]
            pt = vpath.points[pt_idx]
            lin_v = None
            lout_v = None
            if wh_in is not None and pt.handle_in is not None:
                nwi = map_world_pt(wh_in)
                lin_q = inv.map(QPointF(nwi.x, nwi.y))
                lin_v = self._undeform_handle_local(layer, vpath, pt_idx, Vec2(lin_q.x(), lin_q.y()), frame) if frame > 0 else Vec2(lin_q.x(), lin_q.y())
                if frame > 0:
                    raw_p = self._vector_point_raw_local_pos(layer, vpath, pt_idx, frame)
                    lin_v = Vec2(raw_p.x() + (lin_v.x - pt.pos.x), raw_p.y() + (lin_v.y - pt.pos.y))
            if wh_out is not None and pt.handle_out is not None:
                nwo = map_world_pt(wh_out)
                lout_q = inv.map(QPointF(nwo.x, nwo.y))
                lout_v = self._undeform_handle_local(layer, vpath, pt_idx, Vec2(lout_q.x(), lout_q.y()), frame) if frame > 0 else Vec2(lout_q.x(), lout_q.y())
                if frame > 0:
                    raw_p = self._vector_point_raw_local_pos(layer, vpath, pt_idx, frame)
                    lout_v = Vec2(raw_p.x() + (lout_v.x - pt.pos.x), raw_p.y() + (lout_v.y - pt.pos.y))
            if lin_v is not None or lout_v is not None:
                self._state.set_vector_point_handles(layer, p_idx, pt_idx, lin_v, lout_v, emit_dirty=False)
        if own_tx:
            self._state.commit_undo_transaction()
        self._scene_rev += 1
        self._state.live_transform_changed.emit()
        self._state.scene_dirty.emit()
        self.update()
        return True

    def set_selected_points_position(self, layer: VectorLayer, new_x: float, new_y: float) -> bool:
        info = self.get_selected_points_transform_info(layer)
        if info is None:
            return False
        dx = float(new_x) - float(info["x"])
        dy = float(new_y) - float(info["y"])
        if abs(dx) < 1e-6 and abs(dy) < 1e-6:
            return False
        if self._pt_box_pivot is not None:
            self._pt_box_pivot = Vec2(self._pt_box_pivot.x + dx, self._pt_box_pivot.y + dy)
        return self._transform_selected_points_numeric(layer, "Move Selected Points", lambda v: Vec2(v.x + dx, v.y + dy))

    def set_selected_points_scale(self, layer: VectorLayer, new_sx: float, new_sy: float) -> bool:
        info = self.get_selected_points_transform_info(layer)
        if info is None or int(info["count"]) < 2:
            return False
        cur_sx = float(info["sx"])
        cur_sy = float(info["sy"])
        if abs(cur_sx) < 1e-4:
            cur_sx = 1.0
        if abs(cur_sy) < 1e-4:
            cur_sy = 1.0
        rx = max(0.01, float(new_sx)) / cur_sx
        ry = max(0.01, float(new_sy)) / cur_sy
        if abs(rx - 1.0) < 1e-6 and abs(ry - 1.0) < 1e-6:
            return False
        cx, cy = float(info["x"]), float(info["y"])
        piv_x = self._pt_box_pivot.x if self._pt_box_pivot is not None else cx
        piv_y = self._pt_box_pivot.y if self._pt_box_pivot is not None else cy
        ang = float(info["angle"])
        frame = float(self._state.current_frame)
        valid_pts = [
            (p_idx, pt_idx)
            for (p_idx, pt_idx) in self._selected_vector_points
            if 0 <= p_idx < len(layer.paths)
            and int(frame + 1e-6) >= getattr(layer.paths[p_idx], "start_frame", 0)
            and 0 <= pt_idx < len(layer.paths[p_idx].points)
        ]
        sel_key = (layer.id, frozenset(valid_pts))
        self._pt_box_persistent_scale[sel_key] = (max(0.01, float(new_sx)), max(0.01, float(new_sy)))

        def _sc(v: Vec2) -> Vec2:
            vx, vy = self._rotate_xy_deg(v.x, v.y, piv_x, piv_y, -ang)
            nx = piv_x + (vx - piv_x) * rx
            ny = piv_y + (vy - piv_y) * ry
            ox, oy = self._rotate_xy_deg(nx, ny, piv_x, piv_y, ang)
            return Vec2(ox, oy)

        return self._transform_selected_points_numeric(layer, "Scale Selected Points", _sc)

    def set_selected_points_angle(self, layer: VectorLayer, new_angle_deg: float) -> bool:
        info = self.get_selected_points_transform_info(layer)
        if info is None or int(info["count"]) < 2:
            return False
        cur_ang = float(info["angle"])
        delta_deg = float(new_angle_deg) - cur_ang
        if abs(delta_deg) < 1e-6:
            return False
        cx, cy = float(info["x"]), float(info["y"])
        piv_x = self._pt_box_pivot.x if self._pt_box_pivot is not None else cx
        piv_y = self._pt_box_pivot.y if self._pt_box_pivot is not None else cy
        frame = float(self._state.current_frame)
        valid_pts = [
            (p_idx, pt_idx)
            for (p_idx, pt_idx) in self._selected_vector_points
            if 0 <= p_idx < len(layer.paths)
            and int(frame + 1e-6) >= getattr(layer.paths[p_idx], "start_frame", 0)
            and 0 <= pt_idx < len(layer.paths[p_idx].points)
        ]
        sel_key = (layer.id, frozenset(valid_pts))
        self._pt_box_rot_deg = float(new_angle_deg)
        self._pt_box_persistent_rot[sel_key] = float(new_angle_deg)
        rad = math.radians(delta_deg)
        cos_a, sin_a = math.cos(rad), math.sin(rad)

        def _rot(v: Vec2) -> Vec2:
            dx, dy = v.x - piv_x, v.y - piv_y
            return Vec2(piv_x + dx * cos_a - dy * sin_a, piv_y + dx * sin_a + dy * cos_a)

        return self._transform_selected_points_numeric(layer, "Rotate Selected Points", _rot)

    def reset_selected_points_position(self, layer: VectorLayer) -> bool:
        if not isinstance(layer, VectorLayer) or not self._selected_vector_points:
            return False
        if self._state.current_frame > 0:
            own_tx = self._state.begin_undo_transaction("Reset Points Position")
            changed = False
            for p_idx, pt_idx in sorted(self._selected_vector_points):
                if 0 <= p_idx < len(layer.paths) and 0 <= pt_idx < len(layer.paths[p_idx].points):
                    pt = layer.paths[p_idx].points[pt_idx]
                    self._state.set_vector_point_pos(layer, p_idx, pt_idx, Vec2(pt.pos.x, pt.pos.y), emit_dirty=False)
                    changed = True
            if own_tx:
                self._state.commit_undo_transaction()
            if changed:
                self._scene_rev += 1
                self._state.live_transform_changed.emit()
                self._state.scene_dirty.emit()
                self.update()
            return changed
        return self.set_selected_points_position(layer, self._state.doc.width * 0.5, self._state.doc.height * 0.5)

    def _cache_marquee_world_points(self, layer: VectorLayer) -> None:
        frame = float(self._state.current_frame)
        qtf = self._get_layer_world_qtransform(layer, frame)
        active_pidx = self._editing_path_idx if self._editing_path_idx is not None else self._state.selected_path_idx
        cache: list[tuple[tuple[int, int], QPointF]] = []
        for p_idx, vpath in enumerate(layer.paths):
            if active_pidx is not None and p_idx != active_pidx:
                continue
            if int(frame + 1e-6) < getattr(vpath, "start_frame", 0):
                continue
            for pt_idx in range(len(vpath.points)):
                wp = qtf.map(self._vector_point_local_pos(layer, vpath, pt_idx, frame))
                cache.append(((p_idx, pt_idx), wp))
        self._marquee_world_pts_cache = cache

    def _snapshot_selected_vector_points(self, layer: VectorLayer) -> None:
        frame = float(self._state.current_frame)
        self._point_drag_orig_pos.clear()
        for p_idx, pt_idx in self._selected_vector_points:
            if 0 <= p_idx < len(layer.paths) and 0 <= pt_idx < len(layer.paths[p_idx].points):
                qp = self._vector_point_raw_local_pos(layer, layer.paths[p_idx], pt_idx, frame)
                self._point_drag_orig_pos[(p_idx, pt_idx)] = Vec2(qp.x(), qp.y())

    def _move_selected_vector_points(self, layer: VectorLayer, stage_pt: Vec2, alt_off: bool) -> None:
        snapped_pt = self._snap_stage_point_to_guides(stage_pt, alt_off)
        inv, inv_ok = self._get_layer_world_qtransform(layer, float(self._state.current_frame)).inverted()
        if not inv_ok:
            return
        if self._point_drag_orig_pos:
            loc_start = inv.map(QPointF(self._drag_start_stage.x, self._drag_start_stage.y))
            loc_curr = inv.map(QPointF(snapped_pt.x, snapped_pt.y))
            delta = Vec2(loc_curr.x() - loc_start.x(), loc_curr.y() - loc_start.y())
            for (p_idx, pt_idx), orig in self._point_drag_orig_pos.items():
                self._state.set_vector_point_pos(layer, p_idx, pt_idx, orig + delta, emit_dirty=False)
            self._point_drag_dirty = True
            self._scene_rev += 1
            self._state.live_transform_changed.emit()
            self.update()
        elif self._active_vector_point is not None:
            p_idx, pt_idx = self._active_vector_point
            local_pt = inv.map(QPointF(snapped_pt.x, snapped_pt.y))
            self._state.set_vector_point_pos(layer, p_idx, pt_idx, Vec2(local_pt.x(), local_pt.y()), emit_dirty=False)
            self._point_drag_dirty = True
            self._scene_rev += 1
            self._state.live_transform_changed.emit()
            self.update()

    def _update_marquee_point_selection(self, layer: VectorLayer, p0: Vec2, p1: Vec2) -> None:
        eps = 1e-2
        rect = QRectF(min(p0.x, p1.x) - eps, min(p0.y, p1.y) - eps, abs(p1.x - p0.x) + 2 * eps, abs(p1.y - p0.y) + 2 * eps)
        if not self._marquee_world_pts_cache:
            self._cache_marquee_world_points(layer)
        selected = set(self._marquee_base_points)
        for key, wp in self._marquee_world_pts_cache:
            if rect.contains(wp):
                selected.add(key)
        self._selected_vector_points = selected
        self._active_vector_point = next(iter(selected), None)
        self._sync_selected_path_indices_from_points(layer)
        if self._state.active_tool == ToolType.BIND_POINTS:
            self._select_puppet_pins_in_region(rect.contains)

    def _update_lasso_point_selection(self, layer: VectorLayer) -> None:
        if len(self._lasso_points) < 3:
            return
        poly = QPolygonF([QPointF(p.x, p.y) for p in self._lasso_points])
        if not self._marquee_world_pts_cache:
            self._cache_marquee_world_points(layer)
        selected = set(self._marquee_base_points)
        for key, wp in self._marquee_world_pts_cache:
            if poly.containsPoint(wp, Qt.FillRule.OddEvenFill):
                selected.add(key)
        self._selected_vector_points = selected
        self._active_vector_point = next(iter(selected), None)
        self._sync_selected_path_indices_from_points(layer)
        if self._state.active_tool == ToolType.BIND_POINTS:
            self._select_puppet_pins_in_region(lambda pt: poly.containsPoint(pt, Qt.FillRule.OddEvenFill))

    def _select_puppet_pins_in_region(self, predicate) -> None:
        from src.core.rigging.puppet_warp import eval_puppet_pin_state

        owner = self._get_puppet_target_layer(ensure_mesh=False)
        pm = getattr(owner, "puppet_mesh", None) if owner is not None else None
        if owner is None or pm is None or not pm.pins:
            return
        frame = float(self._state.current_frame)
        qtf = self._get_layer_world_qtransform(owner, frame)
        rest_p, curr_p = self._get_puppet_bone_poses(owner, frame)
        sel_pins = set(getattr(self, "_marquee_base_bind_pins", set()))
        for pin in pm.pins:
            px, py, _, _ = eval_puppet_pin_state(owner, pin, frame, rest_poses=rest_p, curr_poses=curr_p)
            if predicate(qtf.map(QPointF(px, py))):
                sel_pins.add(pin.id)
        self._selected_bind_pin_ids = sel_pins

    def _hit_test_vector_handle(self, stage_pt: Vec2) -> tuple[int, int, str] | None:
        layer = self._get_editable_vector_layer()
        if layer is None:
            return None
        frame = float(self._state.current_frame)
        qtf = self._get_layer_world_qtransform(layer, frame)
        tol = 11.0 / max(0.1, self._view_zoom)
        active_pidx = self._editing_path_idx if self._editing_path_idx is not None else self._state.selected_path_idx
        fallback: tuple[int, int, str] | None = None
        for p_idx, vpath in enumerate(layer.paths):
            if active_pidx is not None and p_idx != active_pidx:
                continue
            if int(frame + 1e-6) < getattr(vpath, "start_frame", 0):
                continue
            for pt_idx, pt in enumerate(vpath.points):
                for which, hv in (("in", pt.handle_in), ("out", pt.handle_out)):
                    if hv is None or hv.distance_to(pt.pos) <= 1.0:
                        continue
                    wh = qtf.map(self._deform_handle_local(layer, vpath, pt_idx, hv, frame))
                    if math.hypot(stage_pt.x - wh.x(), stage_pt.y - wh.y()) <= tol:
                        if (p_idx, pt_idx) in self._selected_vector_points:
                            return (p_idx, pt_idx, which)
                        if fallback is None:
                            fallback = (p_idx, pt_idx, which)
        return fallback

    def _hit_test_vector_point(self, stage_pt: Vec2) -> tuple[int, int] | None:
        layer = self._get_editable_vector_layer()
        if layer is None:
            return None
        frame = float(self._state.current_frame)
        qtf = self._get_layer_world_qtransform(layer, frame)
        tol = 12.0 / max(0.1, self._view_zoom)
        active_pidx = self._editing_path_idx if self._editing_path_idx is not None else self._state.selected_path_idx
        for p_idx, vpath in enumerate(layer.paths):
            if active_pidx is not None and p_idx != active_pidx:
                continue
            if int(frame + 1e-6) < getattr(vpath, "start_frame", 0):
                continue
            for pt_idx in range(len(vpath.points)):
                wp = qtf.map(self._vector_point_local_pos(layer, vpath, pt_idx, frame))
                if math.hypot(stage_pt.x - wp.x(), stage_pt.y - wp.y()) <= tol:
                    return (p_idx, pt_idx)
        return None

    def _press_select_or_bind_points(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> None:
        """Shared press handler for Select Points (G) and Bind Points (I)."""
        self._smart_bone_drag = False
        vlayer = self._get_editable_vector_layer()
        if tool == ToolType.BIND_POINTS:
            alt = bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)
            shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            ctrl = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
            if not hasattr(self, "_selected_bind_pin_ids"):
                self._selected_bind_pin_ids = set()
            self._marquee_base_bind_pins = set(self._selected_bind_pin_ids) if shift else set()
            owner_p = self._get_puppet_target_layer(ensure_mesh=False)
            hit_pin = (
                self._hit_test_puppet_pin(owner_p, stage_pt, float(self._state.current_frame))
                if (owner_p is not None and not alt and not ctrl)
                else None
            )
            if hit_pin is not None:
                if shift:
                    if hit_pin.id in self._selected_bind_pin_ids:
                        self._selected_bind_pin_ids.remove(hit_pin.id)
                    else:
                        self._selected_bind_pin_ids.add(hit_pin.id)
                else:
                    self._selected_bind_pin_ids = {hit_pin.id}
                    self._selected_vector_points.clear()
                    self._active_vector_point = None
                self._marquee_selecting_points = False
                self._set_dragging(False)
                self.update()
                self._state.selection_changed.emit()
                return
            hit_pt = self._hit_test_vector_point(stage_pt) if (vlayer is not None and not alt and not ctrl) else None
            if hit_pt is None and not shift and not ctrl:
                hit_b = self._hit_test_any_bone(stage_pt)
                if hit_b is not None:
                    bl, bid = hit_b
                    self._state.select_bone(bid)
                    cur_sel = self._state.get_selected_layer()
                    # Only auto-select a child VectorLayer when a BoneLayer itself is active;
                    # NEVER hijack selection away from a user-selected ImageLayer or Mesh layer!
                    if isinstance(cur_sel, BoneLayer):
                        hit_lyr = self._pick_layer_at(stage_pt)
                        if isinstance(hit_lyr, VectorLayer):
                            vlayer = hit_lyr
                            self._state.select_layer(vlayer.id)
                    if isinstance(vlayer, VectorLayer):
                        self._editing_vector_layer_id = vlayer.id
                        pts = {
                            (s_i, p_i)
                            for s_i, path in enumerate(vlayer.paths)
                            for p_i, pt in enumerate(path.points)
                            if pt.bone_weights.get(bid, 0.0) > 0.0
                        }
                        self._selected_vector_points = pts
                        self._active_vector_point = next(iter(pts), None)
                    owner_b = self._get_puppet_target_layer(ensure_mesh=False)
                    pm_b = getattr(owner_b, "puppet_mesh", None) if owner_b is not None else None
                    if pm_b is not None:
                        self._selected_bind_pin_ids = {p.id for p in pm_b.pins if getattr(p, "bound_bone_id", None) == bid}
                    self._marquee_selecting_points = False
                    self._set_dragging(False)
                    self.update()
                    return
                if isinstance(self._state.get_selected_layer(), BoneLayer):
                    hit_lyr = self._pick_layer_at(stage_pt)
                    if isinstance(hit_lyr, VectorLayer) and hit_lyr.id != self._state.selected_layer_id:
                        self._state.select_layer(hit_lyr.id)
                        vlayer = hit_lyr
        if vlayer is None:
            hit = self._pick_layer_at(stage_pt)
            if isinstance(hit, VectorLayer):
                if tool != ToolType.BIND_POINTS:
                    self._state.select_bone(None)
                if hit.id != self._state.selected_layer_id:
                    self._state.select_layer(hit.id)
                vlayer = hit
        if vlayer is not None:
            self._editing_vector_layer_id = vlayer.id
            shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            self._marquee_base_points = set(self._selected_vector_points) if shift else set()
            self._cache_marquee_world_points(vlayer)
            ctrl = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
            hit_pt = self._hit_test_vector_point(stage_pt) if not (tool in (ToolType.SELECT, ToolType.BIND_POINTS) and ctrl) else None
            if hit_pt is not None:
                if shift:
                    if hit_pt in self._selected_vector_points:
                        self._selected_vector_points.remove(hit_pt)
                        self._active_vector_point = next(iter(self._selected_vector_points), None)
                    else:
                        self._selected_vector_points.add(hit_pt)
                        self._active_vector_point = hit_pt
                else:
                    self._selected_vector_points = {hit_pt}
                    self._active_vector_point = hit_pt
                self._marquee_selecting_points = False
                self._sync_selected_path_indices_from_points(vlayer)
            else:
                self._active_lasso_drag = bool(self._lasso_mode ^ ctrl)
                self._lasso_points = [stage_pt] if self._active_lasso_drag else []
                self._marquee_selecting_points = True
                if not shift:
                    self._selected_vector_points.clear()
                    self._active_vector_point = None
                    if hasattr(self, "_selected_bind_pin_ids"):
                        self._selected_bind_pin_ids.clear()
                    self._sync_selected_path_indices_from_points(None)
            self.update()

    def _move_point_marquee_or_lasso(self, event: QMouseEvent, stage_pt: Vec2) -> None:
        vlayer = self._get_editable_vector_layer()
        if vlayer is None:
            return
        if not self._marquee_selecting_points and (event.position() - self._drag_start_screen).manhattanLength() >= 3.0:
            ctrl = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
            self._active_lasso_drag = bool(self._lasso_mode ^ ctrl)
            self._lasso_points = [self._drag_start_stage, stage_pt] if self._active_lasso_drag else []
            self._marquee_selecting_points = True
        if self._marquee_selecting_points:
            if self._active_lasso_drag:
                if not self._lasso_points or self._lasso_points[-1].distance_to(stage_pt) >= 2.0 / max(0.1, self._view_zoom):
                    self._lasso_points.append(stage_pt)
                self._update_lasso_point_selection(vlayer)
            else:
                self._update_marquee_point_selection(vlayer, self._drag_start_stage, stage_pt)
        self.update()

    def _draw_point_marquee_preview(self, painter: QPainter) -> None:
        if not (self._dragging and self._marquee_selecting_points):
            return
        painter.save()
        if self._active_lasso_drag and len(self._lasso_points) >= 2:
            lpen = QPen(QColor("#FF2A85"), 1.3, Qt.PenStyle.DashLine)
            lpen.setCosmetic(True)
            painter.setPen(lpen)
            painter.setBrush(QColor(255, 42, 133, 24))
            painter.drawPolygon(QPolygonF([QPointF(p.x, p.y) for p in self._lasso_points]))
        else:
            mpen = QPen(QColor("#FF3B30"), 1.1, Qt.PenStyle.DashLine)
            mpen.setCosmetic(True)
            painter.setPen(mpen)
            painter.setBrush(QColor(255, 59, 48, 20))
            p0, p1 = self._drag_start_stage, self._drag_curr_stage
            painter.drawRect(QRectF(min(p0.x, p1.x), min(p0.y, p1.y), abs(p1.x - p0.x), abs(p1.y - p0.y)))
        painter.restore()


class DrawSelectTool(BaseViewportTool):
    """Handles Select Points (G) with click, marquee, and lasso modes."""

    handled_tools = (ToolType.SELECT,)

    def on_hover(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        self._vp._update_hover_layer_highlight(event, stage_pt)
        return False

    def on_press(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        self._vp._press_select_or_bind_points(event, stage_pt, tool)
        return True

    def on_move(self, event: QMouseEvent, stage_pt: Vec2, delta_stage: Vec2, tool: ToolType) -> bool:
        self._vp._move_point_marquee_or_lasso(event, stage_pt)
        return True

    def draw_preview(self, painter: QPainter, tool: ToolType) -> None:
        self._vp._draw_point_marquee_preview(painter)
