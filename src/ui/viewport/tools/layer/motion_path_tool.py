"""Motion Path, Motion Add Point, and Motion Spacing viewport tools & helpers."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPen

from src.core.interpolation.evaluator import _cubic_bezier_1d, apply_easing, evaluate_layer_transform, evaluate_track
from src.core.math.vec2 import Vec2
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import BoneLayer, Layer
from src.core.model.types import InterpolationType, ToolType
from src.core.rigging.solver import solve_bone_layer_poses
from src.ui.viewport.tools.base import BaseViewportTool


class MotionPathMixin:
    """ViewportWidget mixin owning motion-path hit-testing, handle/spacing dragging, curvature, and keyframe timing."""

    def _hit_test_motion_path(self, stage_pt: Vec2 | QPointF) -> tuple | None:
        if not getattr(self._state, "show_motion_path", True):
            return None
        layer = self._state.get_selected_layer()
        if layer is None or layer.locked:
            return None
        sx = float(stage_pt.x() if isinstance(stage_pt, QPointF) else stage_pt.x)
        sy = float(stage_pt.y() if isinstance(stage_pt, QPointF) else stage_pt.y)
        hr = 10.0 / max(0.1, self._view_zoom)
        for sf0, sf1, h_idx, hpt in self._motion_handle_pts:
            if math.hypot(sx - hpt.x(), sy - hpt.y()) <= hr:
                return ("handle", sf0, sf1, h_idx)
        for mk_kind, kf, kpt in self._motion_key_pts:
            if math.hypot(sx - kpt.x(), sy - kpt.y()) <= hr:
                return ("key_layer" if mk_kind == "layer" else "key_bone", kf, kf, 0)
        xr = 8.0 / max(0.1, self._view_zoom)
        if self._state.active_tool not in (ToolType.CURVATURE, ToolType.MOTION_ADD_POINT):
            for mk_kind, sf0, sf1, f_x, xpt in self._motion_x_pts:
                if math.hypot(sx - xpt.x(), sy - xpt.y()) <= xr:
                    return ("x_layer" if mk_kind == "layer" else "x_bone", sf0, sf1, f_x)
        cr = 9.0 / max(0.1, self._view_zoom)
        for samples, curve_kind in (
            (self._motion_path_samples, "curve"),
            (self._bone_motion_samples, "bone_curve"),
        ):
            for i in range(len(samples) - 1):
                sf0, sf1, f0_s, p0 = samples[i]
                sf0b, sf1b, f1_s, p1 = samples[i + 1]
                if (sf0, sf1) != (sf0b, sf1b):
                    continue
                vx, vy = p1.x() - p0.x(), p1.y() - p0.y()
                l2 = vx * vx + vy * vy
                t = 0.0 if l2 < 1e-6 else max(0.0, min(1.0, ((sx - p0.x()) * vx + (sy - p0.y()) * vy) / l2))
                px, py = p0.x() + t * vx, p0.y() + t * vy
                if math.hypot(sx - px, sy - py) <= cr:
                    f_hit = int(round(f0_s + t * (f1_s - f0_s)))
                    return (curve_kind, sf0, sf1, f_hit)
        return None

    def _try_press_motion_path(self, event: QMouseEvent, stage_pt: Vec2) -> bool:
        """Intercept left click on motion path curves, handles, keyframes, or 'x' ticks."""
        if self._space_held or self._state.active_tool not in (
            ToolType.TRANSFORM,
            ToolType.SELECT,
            ToolType.TRANSFORM_POINTS,
            ToolType.PEN,
            ToolType.CURVATURE,
            ToolType.MOTION_PATH,
            ToolType.MOTION_ADD_POINT,
            ToolType.MOTION_SPACING,
            ToolType.DELETE_EDGE,
            ToolType.ERASER,
            ToolType.POSE_BONE,
            ToolType.SELECT_BONE,
            ToolType.IK_POSE,
        ):
            return False
        mhit = self._hit_test_motion_path(stage_pt)
        if mhit is None:
            return False

        mkind, sf0, sf1, f_hit = mhit
        if mkind in ("x_layer", "x_bone"):
            x_key = ("layer" if mkind == "x_layer" else "bone", int(f_hit))
            self._selected_motion_keyframe = None
            if self._state.active_tool in (ToolType.DELETE_EDGE, ToolType.ERASER):
                self._selected_motion_x_frames = {x_key}
                self.delete_selected_motion_frames()
                return True
            if bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                if x_key in self._selected_motion_x_frames:
                    self._selected_motion_x_frames.remove(x_key)
                else:
                    self._selected_motion_x_frames.add(x_key)
                self.update()
                return True
            self._selected_motion_x_frames = {x_key}
            if mkind == "x_layer":
                mkind = "spacing" if self._state.active_tool == ToolType.MOTION_SPACING else "curve"
                mhit = (mkind, sf0, sf1, int(f_hit))
            elif mkind == "x_bone":
                self._state.set_frame(int(f_hit))
                self.update()
                return True
            else:
                self.update()
                return True
        else:
            self._selected_motion_x_frames.clear()

        if mkind == "bone_curve":
            layer = self._state.get_selected_layer()
            if isinstance(layer, BoneLayer) and self._state.selected_bone_id:
                bid = self._state.selected_bone_id
                bone = next((b for b in layer.bones if b.id == bid), None)
                if bone is not None:
                    akey = f"{bid}:angle"
                    cur_ang = float(evaluate_track(layer.bone_tracks.get(akey), float(f_hit))) if akey in layer.bone_tracks else bone.angle
                    if akey not in layer.bone_tracks:
                        layer.bone_tracks[akey] = KeyframeTrack(akey, bone.angle)
                    layer.bone_tracks[akey].set_keyframe(int(f_hit), cur_ang, InterpolationType.SMOOTH)
                    mhit = ("key_bone", int(f_hit), int(f_hit), 0)
                    self._state.scene_dirty.emit()
        elif mkind == "curve" and self._state.active_tool == ToolType.MOTION_SPACING:
            mkind = "spacing"
            mhit = ("spacing", sf0, sf1, int(f_hit))
        elif mkind == "curve" and (
            self._state.active_tool in (ToolType.PEN, ToolType.MOTION_ADD_POINT)
            or bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        ):
            layer = self._state.get_selected_layer()
            if layer is not None and not layer.locked:
                tr_x = layer.tracks.setdefault("x", KeyframeTrack("x", 0.0))
                tr_y = layer.tracks.setdefault("y", KeyframeTrack("y", 0.0))
                tr_x.set_keyframe(int(f_hit), float(evaluate_track(tr_x, float(f_hit))), InterpolationType.SMOOTH)
                tr_y.set_keyframe(int(f_hit), float(evaluate_track(tr_y, float(f_hit))), InterpolationType.SMOOTH)
                mhit = ("key_layer", int(f_hit), int(f_hit), 0)
                self._state.scene_dirty.emit()

        if mhit[0] in ("key_layer", "key_bone"):
            self._selected_motion_keyframe = int(mhit[1])
            self._motion_curv_base = 0.55
        if mhit[0] == "curve":
            layer = self._state.get_selected_layer()
            if layer is not None:
                _sf0, _sf1 = int(mhit[1]), int(mhit[2])
                _tx, _ty = layer.tracks.get("x"), layer.tracks.get("y")
                _x0 = float(evaluate_track(_tx, float(_sf0))) if _tx else 0.0
                _y0 = float(evaluate_track(_ty, float(_sf0))) if _ty else 0.0
                _x1 = float(evaluate_track(_tx, float(_sf1))) if _tx else 0.0
                _y1 = float(evaluate_track(_ty, float(_sf1))) if _ty else 0.0
                self._motion_curve_drag_base = layer.motion_handles.get(
                    _sf0, ((_x1 - _x0) / 3.0, (_y1 - _y0) / 3.0, -(_x1 - _x0) / 3.0, -(_y1 - _y0) / 3.0)
                )
            else:
                self._motion_curve_drag_base = None
        else:
            self._motion_curve_drag_base = None
        self._active_motion_edit = mhit
        self._set_dragging(True)
        self._drag_start_stage = stage_pt
        self.setCursor(Qt.CursorShape.ClosedHandCursor)
        self.update()
        return True

    def _apply_motion_path_drag(self, stage_pt: Vec2) -> None:
        if self._active_motion_edit is None:
            return
        layer = self._state.get_selected_layer()
        if layer is None or layer.locked:
            return
        kind, sf0, sf1, h_idx = self._active_motion_edit
        if kind == "key_bone":
            if isinstance(layer, BoneLayer) and self._state.selected_bone_id:
                bid = self._state.selected_bone_id
                bone = next((b for b in layer.bones if b.id == bid), None)
                if bone is None:
                    return
                qtf = self._get_layer_world_qtransform(layer, float(sf0))
                inv_q, ok = qtf.inverted()
                loc_q = inv_q.map(QPointF(stage_pt.x, stage_pt.y)) if ok else QPointF(stage_pt.x, stage_pt.y)
                poses = solve_bone_layer_poses(layer, float(sf0))
                pose = poses.get(bid)
                if pose is None:
                    return
                dx = loc_q.x() - pose.origin.x
                dy = loc_q.y() - pose.origin.y
                if math.hypot(dx, dy) > 1e-3:
                    world_deg = math.degrees(math.atan2(dy, dx))
                    parent_deg = poses[bone.parent_id].world_angle if (bone.parent_id and bone.parent_id in poses) else 0.0
                    local_deg = world_deg - parent_deg
                    akey = f"{bid}:angle"
                    if akey not in layer.bone_tracks:
                        layer.bone_tracks[akey] = KeyframeTrack(akey, bone.angle)
                    layer.bone_tracks[akey].set_keyframe(int(sf0), local_deg, InterpolationType.SMOOTH)
            return

        tr_x = layer.tracks.get("x")
        tr_y = layer.tracks.get("y")
        x0 = float(evaluate_track(tr_x, float(sf0))) if tr_x else 0.0
        y0 = float(evaluate_track(tr_y, float(sf0))) if tr_y else 0.0
        x1 = float(evaluate_track(tr_x, float(sf1))) if tr_x else 0.0
        y1 = float(evaluate_track(tr_y, float(sf1))) if tr_y else 0.0

        f_ref = float(max(sf0, min(sf1, h_idx))) if kind in ("curve", "spacing") else float(sf0 if h_idx == 0 else sf1)
        qtf = self._get_layer_world_qtransform(layer, f_ref)
        c_ref = qtf.map(self._layer_local_center_offset(layer, f_ref))
        chain_m = self._geom.find_layer_chain(layer.id) or [layer]
        pq_ref = self._get_parent_world_qtransform(layer, f_ref)
        if len(chain_m) == 1:
            qp_ref = self._compute_layer_persp_qtransform(chain_m[0], f_ref)
            if not qp_ref.isIdentity():
                pq_ref = pq_ref * qp_ref
        tf_ref = evaluate_layer_transform(layer, f_ref)
        anchor_stage = pq_ref.map(QPointF(tf_ref.x, tf_ref.y))
        visual_delta = c_ref - anchor_stage
        inv_pq, ok = pq_ref.inverted()
        target_parent = inv_pq.map(QPointF(stage_pt.x, stage_pt.y) - visual_delta) if ok else QPointF(stage_pt.x, stage_pt.y) - visual_delta

        if kind == "handle":
            dx1, dy1, dx2, dy2 = layer.motion_handles.get(sf0, (0.0, 0.0, 0.0, 0.0))
            if h_idx == 0:
                dx1 = target_parent.x() - x0
                dy1 = target_parent.y() - y0
            else:
                dx2 = target_parent.x() - x1
                dy2 = target_parent.y() - y1
            layer.motion_handles[sf0] = (dx1, dy1, dx2, dy2)
        elif kind == "key_layer":
            if self._state.active_tool == ToolType.CURVATURE:
                smooth = max(0.0, min(1.2, self._motion_curv_base + (stage_pt.x - self._drag_start_stage.x) / 140.0))
                self.set_motion_keyframe_curvature(layer, int(sf0), smooth)
                return
            if tr_x is None:
                tr_x = KeyframeTrack("x", 0.0)
                layer.tracks["x"] = tr_x
            if tr_y is None:
                tr_y = KeyframeTrack("y", 0.0)
                layer.tracks["y"] = tr_y
            tr_x.set_keyframe(int(sf0), float(target_parent.x()), InterpolationType.SMOOTH)
            tr_y.set_keyframe(int(sf0), float(target_parent.y()), InterpolationType.SMOOTH)
        elif kind == "spacing":
            raw_t = (float(h_idx) - float(sf0)) / max(1.0, float(sf1 - sf0))
            mode = InterpolationType.LINEAR
            if tr_x is not None:
                kx = next((k for k in tr_x.keyframes if k.frame == sf0), None)
                if kx is not None and kx.interpolation == InterpolationType.SMOOTH:
                    mode = InterpolationType.SMOOTH
            if mode == InterpolationType.LINEAR and tr_y is not None:
                ky = next((k for k in tr_y.keyframes if k.frame == sf0), None)
                if ky is not None and ky.interpolation == InterpolationType.SMOOTH:
                    mode = InterpolationType.SMOOTH
            t_hit = max(0.05, min(0.95, float(apply_easing(max(0.0, min(1.0, raw_t)), mode))))
            in_h = sf0 in layer.motion_handles
            dx1, dy1, dx2, dy2 = layer.motion_handles.get(sf0, (0.0, 0.0, 0.0, 0.0))
            best_u = t_hit
            best_d2 = float("inf")
            tx_p, ty_p = float(target_parent.x()), float(target_parent.y())
            steps = 60
            for i in range(1, steps):
                u = i / float(steps)
                if in_h:
                    cx = _cubic_bezier_1d(x0, x0 + dx1, x1 + dx2, x1, u)
                    cy = _cubic_bezier_1d(y0, y0 + dy1, y1 + dy2, y1, u)
                else:
                    cx = x0 + (x1 - x0) * u
                    cy = y0 + (y1 - y0) * u
                d2 = (tx_p - cx) ** 2 + (ty_p - cy) ** 2
                if d2 < best_d2:
                    best_d2 = d2
                    best_u = u
            u_clamped = max(0.03, min(0.97, best_u))
            gamma = max(0.15, min(6.5, math.log(u_clamped) / math.log(t_hit)))
            layer.motion_timing[sf0] = gamma
        elif kind == "curve":
            vx, vy = x1 - x0, y1 - y0
            base = getattr(self, "_motion_curve_drag_base", None)
            if base is None:
                dx1_0, dy1_0, dx2_0, dy2_0 = layer.motion_handles.get(
                    sf0, (vx / 3.0, vy / 3.0, -vx / 3.0, -vy / 3.0)
                )
            else:
                dx1_0, dy1_0, dx2_0, dy2_0 = base
            raw_t = (float(h_idx) - float(sf0)) / max(1.0, float(sf1 - sf0))
            mode = InterpolationType.LINEAR
            if tr_x is not None:
                kx = next((k for k in tr_x.keyframes if k.frame == sf0), None)
                if kx is not None and kx.interpolation == InterpolationType.SMOOTH:
                    mode = InterpolationType.SMOOTH
            if mode == InterpolationType.LINEAR and tr_y is not None:
                ky = next((k for k in tr_y.keyframes if k.frame == sf0), None)
                if ky is not None and ky.interpolation == InterpolationType.SMOOTH:
                    mode = InterpolationType.SMOOTH
            t = max(0.12, min(0.88, float(apply_easing(max(0.0, min(1.0, raw_t)), mode))))
            omt = 1.0 - t
            b0 = omt * omt * omt
            b1 = 3.0 * omt * omt * t
            b2 = 3.0 * omt * t * t
            b3 = t * t * t
            bx0 = b0 * x0 + b1 * (x0 + dx1_0) + b2 * (x1 + dx2_0) + b3 * x1
            by0 = b0 * y0 + b1 * (y0 + dy1_0) + b2 * (y1 + dy2_0) + b3 * y1
            err_x = target_parent.x() - bx0
            err_y = target_parent.y() - by0
            w1, w2 = omt, t
            denom = max(1e-4, b1 * w1 + b2 * w2)
            layer.motion_handles[sf0] = (
                dx1_0 + (w1 / denom) * err_x,
                dy1_0 + (w1 / denom) * err_y,
                dx2_0 + (w2 / denom) * err_x,
                dy2_0 + (w2 / denom) * err_y,
            )

    def set_motion_keyframe_curvature(self, layer: Layer, kf_frame: int, smooth: float) -> bool:
        """Set Peak (0.0) or Smooth (>0) Bezier motion_handles around a motion-path keyframe."""
        tr_x = layer.tracks.get("x")
        tr_y = layer.tracks.get("y")
        kfs = sorted({
            kf.frame
            for tr in (tr_x, tr_y)
            if tr is not None
            for kf in tr.keyframes
        })
        if len(kfs) < 2 or kf_frame not in kfs:
            return False
        idx = kfs.index(kf_frame)
        s = max(0.0, min(1.2, float(smooth)))
        if s <= 1e-4:
            if idx > 0:
                f_prev = kfs[idx - 1]
                if f_prev in layer.motion_handles:
                    dx1, dy1, _, _ = layer.motion_handles[f_prev]
                    layer.motion_handles[f_prev] = (dx1, dy1, 0.0, 0.0)
            if idx < len(kfs) - 1 and kf_frame in layer.motion_handles:
                _, _, dx2, dy2 = layer.motion_handles[kf_frame]
                layer.motion_handles[kf_frame] = (0.0, 0.0, dx2, dy2)
            return True

        def _xy(f: int) -> tuple[float, float]:
            px = float(evaluate_track(tr_x, float(f))) if tr_x else 0.0
            py = float(evaluate_track(tr_y, float(f))) if tr_y else 0.0
            return px, py

        x_cur, y_cur = _xy(kf_frame)
        x_prev, y_prev = _xy(kfs[idx - 1]) if idx > 0 else (x_cur, y_cur)
        x_next, y_next = _xy(kfs[idx + 1]) if idx < len(kfs) - 1 else (x_cur, y_cur)
        tx, ty = x_next - x_prev, y_next - y_prev
        t_len = math.hypot(tx, ty)
        if t_len < 1e-6:
            return False
        ux, uy = tx / t_len, ty / t_len
        if idx > 0:
            f_prev = kfs[idx - 1]
            d_prev = math.hypot(x_cur - x_prev, y_cur - y_prev)
            h_in_x = -ux * d_prev * s * 0.5
            h_in_y = -uy * d_prev * s * 0.5
            dx1, dy1, _, _ = layer.motion_handles.get(f_prev, (0.0, 0.0, 0.0, 0.0))
            layer.motion_handles[f_prev] = (dx1, dy1, h_in_x, h_in_y)
        if idx < len(kfs) - 1:
            d_next = math.hypot(x_next - x_cur, y_next - y_cur)
            h_out_x = ux * d_next * s * 0.5
            h_out_y = uy * d_next * s * 0.5
            _, _, dx2, dy2 = layer.motion_handles.get(kf_frame, (0.0, 0.0, 0.0, 0.0))
            layer.motion_handles[kf_frame] = (h_out_x, h_out_y, dx2, dy2)
        return True

    def apply_motion_keyframe_curvature(self, smooth: float) -> bool:
        """Apply Peak/Smooth curvature to the selected motion-path keyframe (if any)."""
        layer = self._state.get_selected_layer()
        if layer is None or self._selected_motion_keyframe is None:
            return False
        own_tx = self._state.begin_undo_transaction("Motion Keyframe Curvature")
        ok = self.set_motion_keyframe_curvature(layer, self._selected_motion_keyframe, smooth)
        if ok:
            if own_tx:
                self._state.commit_undo_transaction()
            self._scene_rev += 1
            self._state.scene_dirty.emit()
            self.update()
        elif own_tx:
            self._state._undo_tx = None
        return ok

    def delete_selected_motion_frames(self) -> bool:
        """Delete selected 'x' frame steps (shortening segment timing) or selected motion keyframe."""
        layer = self._state.get_selected_layer()
        if layer is None or layer.locked:
            return False
        own_tx = self._state.begin_undo_transaction("Delete Motion Frames")
        changed = False

        if self._selected_motion_x_frames:
            layer_xs = sorted({f for k, f in self._selected_motion_x_frames if k == "layer"}, reverse=True)
            bone_xs = sorted({f for k, f in self._selected_motion_x_frames if k == "bone"}, reverse=True)

            if layer_xs:
                tr_x = layer.tracks.get("x")
                tr_y = layer.tracks.get("y")
                for f_x in layer_xs:
                    kfs = sorted({
                        kf.frame
                        for tr in (tr_x, tr_y)
                        if tr is not None
                        for kf in tr.keyframes
                    })
                    seg = next(((kfs[i], kfs[i + 1]) for i in range(len(kfs) - 1) if kfs[i] < f_x < kfs[i + 1]), None)
                    if seg is None or seg[1] - seg[0] <= 1:
                        continue
                    sf1 = seg[1]
                    for tr in (tr_x, tr_y):
                        if tr is not None:
                            for kf in tr.keyframes:
                                if kf.frame >= sf1:
                                    kf.frame -= 1
                            tr.keyframes.sort(key=lambda k: k.frame)
                    if getattr(layer, "motion_handles", None):
                        layer.motion_handles = {
                            (k - 1 if k >= sf1 else k): v
                            for k, v in layer.motion_handles.items()
                        }
                    if getattr(layer, "motion_timing", None):
                        layer.motion_timing = {
                            (k - 1 if k >= sf1 else k): v
                            for k, v in layer.motion_timing.items()
                        }
                    changed = True

            if bone_xs and isinstance(layer, BoneLayer) and self._state.selected_bone_id:
                bid = self._state.selected_bone_id
                prefix = f"{bid}:"
                for f_x in bone_xs:
                    kfs = sorted({
                        kf.frame
                        for tk, tr in layer.bone_tracks.items()
                        if tk.startswith(prefix)
                        for kf in tr.keyframes
                    })
                    seg = next(((kfs[i], kfs[i + 1]) for i in range(len(kfs) - 1) if kfs[i] < f_x < kfs[i + 1]), None)
                    if seg is None or seg[1] - seg[0] <= 1:
                        continue
                    sf1 = seg[1]
                    for tk, tr in layer.bone_tracks.items():
                        if tk.startswith(prefix):
                            for kf in tr.keyframes:
                                if kf.frame >= sf1:
                                    kf.frame -= 1
                            tr.keyframes.sort(key=lambda k: k.frame)
                    changed = True

            self._selected_motion_x_frames.clear()

        elif self._selected_motion_keyframe is not None:
            kf_del = int(self._selected_motion_keyframe)
            if isinstance(layer, BoneLayer) and self._state.selected_bone_id:
                prefix = f"{self._state.selected_bone_id}:"
                b_kfs = sorted({
                    kf.frame
                    for tk, tr in layer.bone_tracks.items()
                    if tk.startswith(prefix)
                    for kf in tr.keyframes
                })
                if len(b_kfs) > 1 and kf_del in b_kfs:
                    for tk, tr in layer.bone_tracks.items():
                        if tk.startswith(prefix):
                            tr.keyframes = [kf for kf in tr.keyframes if kf.frame != kf_del]
                    changed = True
            else:
                tr_x = layer.tracks.get("x")
                tr_y = layer.tracks.get("y")
                l_kfs = sorted({
                    kf.frame
                    for tr in (tr_x, tr_y)
                    if tr is not None
                    for kf in tr.keyframes
                })
                if len(l_kfs) > 1 and kf_del in l_kfs:
                    for tr in (tr_x, tr_y):
                        if tr is not None:
                            tr.keyframes = [kf for kf in tr.keyframes if kf.frame != kf_del]
                    if getattr(layer, "motion_handles", None):
                        layer.motion_handles.pop(kf_del, None)
                    if getattr(layer, "motion_timing", None):
                        layer.motion_timing.pop(kf_del, None)
                    changed = True
            self._selected_motion_keyframe = None

        if changed:
            if own_tx:
                self._state.commit_undo_transaction()
            self._scene_rev += 1
            self._state.document_changed.emit()
            self._state.scene_dirty.emit()
            self.update()
        elif own_tx:
            self._state._undo_tx = None
        return changed

    def add_motion_frames(self, count: int = 1) -> bool:
        """Insert extra 'x' frames into the selected motion-path segment(s), slowing down timing."""
        layer = self._state.get_selected_layer()
        if layer is None or layer.locked or count < 1:
            return False
        own_tx = self._state.begin_undo_transaction("Add Motion Frames")
        changed = False
        is_bone = isinstance(layer, BoneLayer) and bool(self._state.selected_bone_id)

        layer_targets: list[int] = sorted({f for k, f in self._selected_motion_x_frames if k == "layer"})
        bone_targets: list[int] = sorted({f for k, f in self._selected_motion_x_frames if k == "bone"})
        if not layer_targets and not bone_targets:
            ref_f = self._selected_motion_keyframe if self._selected_motion_keyframe is not None else int(self._state.current_frame)
            if is_bone:
                bone_targets = [ref_f]
            else:
                layer_targets = [ref_f]

        if layer_targets:
            tr_x = layer.tracks.get("x")
            tr_y = layer.tracks.get("y")
            kfs = sorted({
                kf.frame
                for tr in (tr_x, tr_y)
                if tr is not None
                for kf in tr.keyframes
            })
            if len(kfs) >= 2:
                segs: set[int] = set()
                for f_ref in layer_targets:
                    for i in range(len(kfs) - 1):
                        if kfs[i] <= f_ref < kfs[i + 1]:
                            segs.add(kfs[i + 1])
                            break
                for sf1 in sorted(segs, reverse=True):
                    for tr in (tr_x, tr_y):
                        if tr is not None:
                            for kf in tr.keyframes:
                                if kf.frame >= sf1:
                                    kf.frame += count
                            tr.keyframes.sort(key=lambda k: k.frame)
                    if getattr(layer, "motion_handles", None):
                        layer.motion_handles = {
                            (k + count if k >= sf1 else k): v
                            for k, v in layer.motion_handles.items()
                        }
                    if getattr(layer, "motion_timing", None):
                        layer.motion_timing = {
                            (k + count if k >= sf1 else k): v
                            for k, v in layer.motion_timing.items()
                        }
                    changed = True

        if bone_targets and isinstance(layer, BoneLayer) and self._state.selected_bone_id:
            prefix = f"{self._state.selected_bone_id}:"
            kfs = sorted({
                kf.frame
                for tk, tr in layer.bone_tracks.items()
                if tk.startswith(prefix)
                for kf in tr.keyframes
            })
            if len(kfs) >= 2:
                segs = set()
                for f_ref in bone_targets:
                    for i in range(len(kfs) - 1):
                        if kfs[i] <= f_ref < kfs[i + 1]:
                            segs.add(kfs[i + 1])
                            break
                for sf1 in sorted(segs, reverse=True):
                    for tk, tr in layer.bone_tracks.items():
                        if tk.startswith(prefix):
                            for kf in tr.keyframes:
                                if kf.frame >= sf1:
                                    kf.frame += count
                            tr.keyframes.sort(key=lambda k: k.frame)
                    changed = True

        if changed:
            if own_tx:
                self._state.commit_undo_transaction()
            self._scene_rev += 1
            self._state.document_changed.emit()
            self._state.scene_dirty.emit()
            self.update()
        elif own_tx:
            self._state._undo_tx = None
        return changed


class MotionPathTool(BaseViewportTool):
    """Handles Motion Path, Motion Add Point, and Motion Spacing selection."""

    handled_tools = (
        ToolType.MOTION_PATH,
        ToolType.MOTION_ADD_POINT,
        ToolType.MOTION_SPACING,
    )

    def on_press(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.MOTION_PATH:
            shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            vp._marquee_selecting_motion_x = True
            vp._marquee_base_motion_x = set(vp._selected_motion_x_frames) if shift else set()
            if not shift:
                vp._selected_motion_x_frames.clear()
                vp._selected_motion_keyframe = None
            vp.update()
            return True
        return False

    def on_move(self, event: QMouseEvent, stage_pt: Vec2, delta_stage: Vec2, tool: ToolType) -> bool:
        return False

    def draw_preview(self, painter: QPainter, tool: ToolType) -> None:
        vp = self._vp
        if vp._dragging and vp._marquee_selecting_motion_x:
            painter.save()
            mpen = QPen(QColor("#FF3B30"), 1.1, Qt.PenStyle.DashLine)
            mpen.setCosmetic(True)
            painter.setPen(mpen)
            painter.setBrush(QColor(255, 59, 48, 20))
            p0, p1 = vp._drag_start_stage, vp._drag_curr_stage
            painter.drawRect(QRectF(min(p0.x, p1.x), min(p0.y, p1.y), abs(p1.x - p0.x), abs(p1.y - p0.y)))
            painter.restore()
