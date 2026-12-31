"""Coordinate transforms, bounds calculation, point deformation, and picking geometry for ViewportWidget."""

from __future__ import annotations

import math
import os
from typing import TYPE_CHECKING

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QImage, QPainterPath, QPainterPathStroker, QPolygonF, QTransform

from src.core.interpolation.evaluator import evaluate_camera, evaluate_layer_transform, evaluate_track
from src.core.math.proj3d import DEFAULT_FOV, project_layer_quad_3d, project_point_3d
from src.core.math.vec2 import Vec2
from src.core.model.types import ToolType
from src.core.model.layers import (
    AudioVisualizerLayer,
    BoneLayer,
    ImageLayer,
    Layer,
    LightLayer,
    Mesh3DLayer,
    ParticleLayer,
    SubtitleLayer,
    SwitchLayer,
    TextLayer,
    VectorLayer,
    VideoLayer,
    WindLayer,
)
from src.core.model.shapes import VectorPath, VectorPoint
from src.core.rigging.solver import (
    BoneWorldPose,
    collect_wind_layers_for_target,
    deform_layer_local_point_with_bones,
    deform_point_with_bones,
    solve_bone_layer_poses,
)

if TYPE_CHECKING:
    from src.ui.viewport.widget import ViewportWidget


class ViewportGeometry:
    """Encapsulates stage/layer transforms, bounding-box calculation, bone deformation, and hit picking."""

    def __init__(self, viewport: ViewportWidget) -> None:
        self._vp = viewport
        self._cache_epoch: tuple = ()
        self._pose_cache: dict[tuple, dict[str, BoneWorldPose]] = {}
        self._enclosing_bl_cache: dict[str, BoneLayer | None] = {}
        self._has_weights_cache: dict[str, bool] = {}
        self._puppet_solve_cache: dict[tuple, tuple] = {}
        self._world_qtf_cache: dict[tuple, QTransform] = {}
        self._bounds_cache: dict[tuple, QRectF | None] = {}

    def _ensure_frame_caches(self, _frame: float = 0.0) -> bool:
        vp = self._vp
        state = vp._state
        in_paint = bool(getattr(vp, "_in_paint_pass", False))
        pass_id = getattr(vp, "_paint_pass_id", 0) if in_paint else -1
        epoch = (id(state.doc), getattr(vp, "_scene_rev", 0), pass_id, round(float(state.current_frame), 4), len(state.doc.layers))
        if epoch != self._cache_epoch:
            self._cache_epoch = epoch
            self._pose_cache.clear()
            self._enclosing_bl_cache.clear()
            self._has_weights_cache.clear()
            self._puppet_solve_cache.clear()
            self._world_qtf_cache.clear()
            self._bounds_cache.clear()
        return in_paint

    def get_cached_bone_poses(
        self,
        bl: BoneLayer,
        frame: float,
        *,
        use_rest_pose: bool = False,
    ) -> dict[str, BoneWorldPose]:
        self._ensure_frame_caches(frame)
        b0 = bl.bones[0] if bl.bones else None
        sig = (
            bl.id,
            0.0 if use_rest_pose else round(float(frame), 4),
            use_rest_pose,
            len(bl.bones),
            round(b0.angle, 3) if b0 is not None else 0.0,
            round(b0.position.x, 2) if b0 is not None else 0.0,
            len(bl.bone_tracks),
        )
        hit = self._pose_cache.get(sig)
        if hit is not None:
            return hit
        if use_rest_pose:
            poses = solve_bone_layer_poses(bl, 0.0, use_rest_pose=True)
        else:
            w_sc = collect_wind_layers_for_target(self._vp._state.doc.layers, bl.id) or None
            poses = solve_bone_layer_poses(bl, frame, use_rest_pose=False, wind_layers=w_sc)
        self._pose_cache[sig] = poses
        return poses

    def _get_cached_enclosing_bl(self, layer_id: str, frame: float) -> tuple[BoneLayer | None, tuple[Layer, ...]]:
        self._ensure_frame_caches(frame)
        if layer_id in self._enclosing_bl_cache:
            return self._enclosing_bl_cache[layer_id]
        chain = self.find_layer_chain(layer_id)
        bl_idx = -1
        bl: BoneLayer | None = None
        for i, lyr in enumerate(chain[:-1] if chain else ()):
            if isinstance(lyr, BoneLayer):
                bl_idx = i
                bl = lyr
        anc = tuple(chain[bl_idx + 1 : -1]) if (bl is not None and bl_idx + 1 < len(chain) - 1) else ()
        res = (bl, anc)
        self._enclosing_bl_cache[layer_id] = res
        return res

    def _layer_has_bone_weights(self, layer: VectorLayer, frame: float) -> bool:
        self._ensure_frame_caches(frame)
        hit = self._has_weights_cache.get(layer.id)
        if hit is not None:
            return hit
        val = any(pt.bone_weights for vp_it in layer.paths for pt in vp_it.points)
        self._has_weights_cache[layer.id] = val
        return val

    def find_layer_chain(self, target_id: str) -> list[Layer]:
        def _dfs(items: list[Layer], path: list[Layer]) -> list[Layer] | None:
            for lyr in items:
                curr = path + [lyr]
                if lyr.id == target_id:
                    return curr
                res = _dfs(lyr.children, curr)
                if res is not None:
                    return res
            return None

        return _dfs(self._vp._state.doc.layers, []) or []

    def iter_layers(self, items):
        for it in items:
            yield it
            if getattr(it, "children", None):
                yield from self.iter_layers(it.children)

    def get_layer_parent_qtransform(self, layer: Layer, frame: float) -> QTransform:
        """World QTransform up to `layer`'s parent + bound bone, just before `layer`'s own transform."""
        return self.get_layer_world_qtransform(layer, frame, include_self=False)

    def compute_layer_persp_qtransform(self, root_layer: Layer, frame: float) -> QTransform:
        """Compute the exact 3D perspective QTransform used by renderer.py for a root layer."""
        state = self._vp._state
        doc = state.doc
        cx, cy = doc.width / 2.0, doc.height / 2.0
        cam = evaluate_camera(doc, frame)
        v3d_p = max(0.0, min(1.0, float(state.view_3d_progress))) if state.view_3d_enabled else 0.0
        is_exploded_3d = v3d_p > 1e-4
        is_3d_cam = is_exploded_3d or abs(cam.pitch_x) > 1e-4 or abs(cam.yaw_y) > 1e-4
        eff_yaw = (cam.yaw_y + (state.view_3d_yaw * v3d_p)) if is_3d_cam else 0.0
        eff_pitch = (cam.pitch_x + (state.view_3d_pitch * v3d_p)) if is_3d_cam else 0.0
        ltf_b = evaluate_layer_transform(root_layer, frame)
        z_eff = float(ltf_b.z)
        if is_exploded_3d:
            explode_amt = float(getattr(state, "view_3d_explode", 0.0))
            if explode_amt > 1e-4 and root_layer in doc.layers:
                idx = doc.layers.index(root_layer)
                n_layers = len(doc.layers)
                z_eff += (idx - (n_layers - 1) * 0.5) * 180.0 * explode_amt * v3d_p
        has_local_3d = not isinstance(root_layer, Mesh3DLayer) and (
            abs(ltf_b.rotate_x) > 1e-4 or abs(ltf_b.rotate_y) > 1e-4
        )
        if not is_3d_cam and not has_local_3d:
            return QTransform()
        if isinstance(root_layer, Mesh3DLayer):
            ax_m, ay_m = ltf_b.x, ltf_b.y
            px_m, py_m, z_rot_m = project_point_3d(ax_m, ay_m, z_eff, cx, cy, eff_yaw, eff_pitch, DEFAULT_FOV)
            sc_m = float(DEFAULT_FOV) / max(120.0, float(DEFAULT_FOV) - z_rot_m)
            q_persp = QTransform()
            q_persp.translate(px_m, py_m)
            q_persp.scale(sc_m, sc_m)
            q_persp.translate(-ax_m, -ay_m)
            return q_persp
        fc_mode = str(getattr(root_layer, "face_camera_mode", "none"))
        if fc_mode not in ("none", "x_axis", "y_axis", "all_axes"):
            fc_mode = "y_axis" if bool(getattr(root_layer, "face_camera", False)) else "none"
        elif fc_mode == "none" and bool(getattr(root_layer, "face_camera", False)):
            fc_mode = "y_axis"
        is_angle_sw = isinstance(root_layer, SwitchLayer) and getattr(root_layer, "angle_switch_enabled", False)
        if fc_mode != "none" or is_angle_sw:
            if is_angle_sw and fc_mode == "none":
                fc_mode = "all_axes"
            if abs(root_layer.origin_x) > 1e-3 or abs(root_layer.origin_y) > 1e-3:
                ax_b, ay_b = root_layer.origin_x + ltf_b.x, root_layer.origin_y + ltf_b.y
            elif abs(ltf_b.x) > 1e-3 or abs(ltf_b.y) > 1e-3:
                ax_b, ay_b = ltf_b.x, ltf_b.y
            else:
                ax_b, ay_b = cx, cy
            if is_exploded_3d and v3d_p > 0.04:
                cam_dist_b = 360.0 / max(0.35, min(3.0, float(cam.zoom)))
                ry_c, rx_c = math.radians(-float(cam.yaw_y)), math.radians(-float(cam.pitch_x))
                y1_c = -cam_dist_b * math.sin(rx_c)
                z1_c = cam_dist_b * math.cos(rx_c)
                ex_b = cx + float(cam.x) + z1_c * math.sin(ry_c)
                ey_b = cy + float(cam.y) + y1_c
                ez_b = z1_c * math.cos(ry_c)
                dz_b = ez_b - z_eff
                horiz_b = math.hypot(ex_b - ax_b, dz_b)
                yaw_b = math.atan2(ex_b - ax_b, dz_b) if fc_mode in ("y_axis", "all_axes") else 0.0
                pitch_b = -math.atan2(ey_b - ay_b, max(1.0, horiz_b)) if fc_mode in ("x_axis", "all_axes") else 0.0
            else:
                yaw_b = math.radians(-eff_yaw) if fc_mode in ("y_axis", "all_axes") else 0.0
                pitch_b = math.radians(-eff_pitch) if fc_mode in ("x_axis", "all_axes") else 0.0
            cb_p, sb_p = math.cos(pitch_b), math.sin(pitch_b)
            cb_y, sb_y = math.cos(yaw_b), math.sin(yaw_b)
            src_poly_b = QPolygonF([
                QPointF(0.0, 0.0),
                QPointF(float(doc.width), 0.0),
                QPointF(float(doc.width), float(doc.height)),
                QPointF(0.0, float(doc.height)),
            ])
            dst_pts_b = []
            for cu, cv in ((0.0, 0.0), (float(doc.width), 0.0), (float(doc.width), float(doc.height)), (0.0, float(doc.height))):
                dx_l, dy_l = cu - ax_b, cv - ay_b
                y1, z1 = dy_l * cb_p, dy_l * sb_p
                x2, z2 = dx_l * cb_y + z1 * sb_y, -dx_l * sb_y + z1 * cb_y
                px_3, py_3, _ = project_point_3d(ax_b + x2, ay_b + y1, z_eff + z2, cx, cy, eff_yaw, eff_pitch, DEFAULT_FOV)
                dst_pts_b.append((px_3, py_3))
            dst_poly_b = QPolygonF([QPointF(px, py) for px, py in dst_pts_b])
            q_persp = QTransform()
            if QTransform.quadToQuad(src_poly_b, dst_poly_b, q_persp):
                return q_persp
            return QTransform()
        src_poly = QPolygonF([
            QPointF(0.0, 0.0),
            QPointF(float(doc.width), 0.0),
            QPointF(float(doc.width), float(doc.height)),
            QPointF(0.0, float(doc.height)),
        ])
        if has_local_3d:
            px0 = root_layer.origin_x if abs(root_layer.origin_x) > 1e-3 else cx
            py0 = root_layer.origin_y if abs(root_layer.origin_y) > 1e-3 else cy
            piv_x = px0 + ltf_b.x
            piv_y = py0 + ltf_b.y
            lrx = math.radians(ltf_b.rotate_x)
            lry = math.radians(ltf_b.rotate_y)
            lcx_r, lsx_r = math.cos(lrx), math.sin(lrx)
            lcy_r, lsy_r = math.cos(lry), math.sin(lry)
            dst_pts = []
            for cu, cv in ((0.0, 0.0), (float(doc.width), 0.0), (float(doc.width), float(doc.height)), (0.0, float(doc.height))):
                dx_l = cu - piv_x
                dy_l = cv - piv_y
                y1 = dy_l * lcx_r
                z1 = dy_l * lsx_r
                x2 = dx_l * lcy_r + z1 * lsy_r
                z2 = -dx_l * lsy_r + z1 * lcy_r
                px_3, py_3, _ = project_point_3d(piv_x + x2, piv_y + y1, z_eff + z2, cx, cy, eff_yaw, eff_pitch, DEFAULT_FOV)
                dst_pts.append((px_3, py_3))
        else:
            dst_pts, _ = project_layer_quad_3d(doc.width, doc.height, z_eff, cx, cy, eff_yaw, eff_pitch, DEFAULT_FOV)
        dst_poly = QPolygonF([QPointF(px, py) for px, py in dst_pts])
        q_persp = QTransform()
        if QTransform.quadToQuad(src_poly, dst_poly, q_persp):
            return q_persp
        return QTransform()

    def get_layer_world_qtransform(self, layer: Layer, frame: float, include_self: bool = True) -> QTransform:
        in_paint = self._ensure_frame_caches(frame)
        ckey = (layer.id, round(float(frame), 4), include_self)
        if in_paint and ckey in self._world_qtf_cache:
            return QTransform(self._world_qtf_cache[ckey])
        chain = self.find_layer_chain(layer.id) or [layer]
        state = self._vp._state
        cam = evaluate_camera(state.doc, frame)
        v3d_p = max(0.0, min(1.0, float(state.view_3d_progress))) if state.view_3d_enabled else 0.0
        is_3d_cam = v3d_p > 1e-4 or abs(cam.pitch_x) > 1e-4 or abs(cam.yaw_y) > 1e-4
        qtf = QTransform()
        parent_poses = None
        for idx, lyr in enumerate(chain):
            if lyr.bound_bone_id and parent_poses and lyr.bound_bone_id in parent_poses:
                bp = parent_poses[lyr.bound_bone_id]
                qtf.translate(bp.origin.x, bp.origin.y)
                qtf.rotate(bp.world_angle)
                qtf.scale(bp.stretch, bp.squash_y)
            if not include_self and lyr.id == layer.id:
                break
            if isinstance(lyr, WindLayer) and lyr.id != layer.id:
                continue
            tf = evaluate_layer_transform(lyr, frame)
            qtf.translate(tf.x + lyr.origin_x, tf.y + lyr.origin_y)
            if not is_3d_cam and abs(tf.z) > 1e-4 and not getattr(lyr, "auto_scale_z", False):
                z_scale = max(0.2, min(3.0, DEFAULT_FOV / max(180.0, DEFAULT_FOV - tf.z)))
                qtf.scale(z_scale, z_scale)
            if idx > 0 and not isinstance(lyr, Mesh3DLayer) and (abs(tf.rotate_x) > 1e-4 or abs(tf.rotate_y) > 1e-4):
                qt3d = QTransform()
                qt3d.rotate(tf.rotate_x, Qt.Axis.XAxis)
                qt3d.rotate(tf.rotate_y, Qt.Axis.YAxis)
                qtf = qt3d * qtf
            qtf.rotate(tf.rotation)
            shx_tr = lyr.tracks.get("shear_x")
            shy_tr = lyr.tracks.get("shear_y")
            if shx_tr is not None or shy_tr is not None:
                qtf.shear(
                    float(evaluate_track(shx_tr, frame)) if shx_tr else 0.0,
                    float(evaluate_track(shy_tr, frame)) if shy_tr else 0.0,
                )
            qtf.scale(tf.scale_x, tf.scale_y)
            qtf.translate(-lyr.origin_x, -lyr.origin_y)
            if isinstance(lyr, BoneLayer):
                parent_poses = self.get_cached_bone_poses(lyr, frame, use_rest_pose=False)
        if include_self or len(chain) > 1:
            q_persp = self.compute_layer_persp_qtransform(chain[0], frame)
            if not q_persp.isIdentity():
                qtf = qtf * q_persp
        if in_paint:
            self._world_qtf_cache[ckey] = QTransform(qtf)
        return qtf

    def vector_point_raw_local_pos(self, layer: VectorLayer, vpath: VectorPath, idx: int, frame: float) -> QPointF:
        pt = vpath.points[idx]
        tx = layer.point_tracks.get(f"{vpath.id}:{idx}:x")
        ty = layer.point_tracks.get(f"{vpath.id}:{idx}:y")
        px = float(evaluate_track(tx, frame)) if tx is not None else pt.pos.x
        py = float(evaluate_track(ty, frame)) if ty is not None else pt.pos.y
        return QPointF(px, py)

    def vector_point_local_pos(self, layer: VectorLayer, vpath: VectorPath, idx: int, frame: float) -> QPointF:
        state = self._vp._state
        raw = self.vector_point_raw_local_pos(layer, vpath, idx, frame)
        px, py = float(raw.x()), float(raw.y())
        pt = vpath.points[idx]
        if frame > 0.0 and pt.bone_weights and not getattr(layer, "bound_bone_id", None):
            bl, anc_below = self._get_cached_enclosing_bl(layer.id, frame)
            if bl is not None and bl.bones:
                rest_poses = self.get_cached_bone_poses(bl, 0.0, use_rest_pose=True)
                curr_poses = self.get_cached_bone_poses(bl, frame, use_rest_pose=False)
                dp = deform_layer_local_point_with_bones(
                    Vec2(px, py), pt.bone_weights, layer, frame, rest_poses, curr_poses, ancestors_below_bone=anc_below
                )
                px, py = float(dp.x), float(dp.y)
        if str(getattr(vpath, "name", "") or "").startswith("TriMesh:Puppet"):
            has_bone_weights = self._layer_has_bone_weights(layer, frame)
            pkey = (layer.id, has_bone_weights)
            psolved = self._puppet_solve_cache.get(pkey)
            if psolved is None:
                owner = state._find_puppet_mesh_owner(layer.id)
                pm = getattr(owner, "puppet_mesh", None) if owner is not None else None
                if owner is not None and pm is not None and pm.enabled and pm.pins:
                    from src.core.rigging.puppet_warp import solve_puppet_mesh_vertices

                    rest_p, curr_p = (None, None) if has_bone_weights else self._vp._get_puppet_bone_poses(owner, frame)
                    p_rest, p_def, _, _ = solve_puppet_mesh_vertices(owner, frame, rest_poses=rest_p, curr_poses=curr_p)
                    psolved = (p_rest, p_def)
                else:
                    psolved = ([], [])
                self._puppet_solve_cache[pkey] = psolved
            p_rest, p_def = psolved
            if idx < len(p_rest) and idx < len(p_def):
                px += p_def[idx].x - p_rest[idx].x
                py += p_def[idx].y - p_rest[idx].y
        return QPointF(px, py)

    def deform_handle_local(self, layer: VectorLayer, vpath: VectorPath, idx: int, raw_h: Vec2, frame: float) -> QPointF:
        pt = vpath.points[idx]
        raw_pt = self.vector_point_raw_local_pos(layer, vpath, idx, frame)
        dx_h = raw_h.x - pt.pos.x
        dy_h = raw_h.y - pt.pos.y
        kind = (
            "hin"
            if (pt.handle_in is not None and abs(raw_h.x - pt.handle_in.x) < 1e-6 and abs(raw_h.y - pt.handle_in.y) < 1e-6)
            else (
                "hout"
                if (pt.handle_out is not None and abs(raw_h.x - pt.handle_out.x) < 1e-6 and abs(raw_h.y - pt.handle_out.y) < 1e-6)
                else ""
            )
        )
        if kind and getattr(layer, "point_tracks", None):
            tdx = layer.point_tracks.get(f"{vpath.id}:{idx}:{kind}_dx")
            tdy = layer.point_tracks.get(f"{vpath.id}:{idx}:{kind}_dy")
            if tdx is not None:
                dx_h = float(evaluate_track(tdx, frame))
            if tdy is not None:
                dy_h = float(evaluate_track(tdy, frame))
        hx = raw_pt.x() + dx_h
        hy = raw_pt.y() + dy_h
        if frame > 0.0 and pt.bone_weights and not getattr(layer, "bound_bone_id", None):
            bl, anc_below = self._get_cached_enclosing_bl(layer.id, frame)
            if bl is not None and bl.bones:
                rest_poses = self.get_cached_bone_poses(bl, 0.0, use_rest_pose=True)
                curr_poses = self.get_cached_bone_poses(bl, frame, use_rest_pose=False)
                dp = deform_layer_local_point_with_bones(
                    Vec2(hx, hy), pt.bone_weights, layer, frame, rest_poses, curr_poses, ancestors_below_bone=anc_below
                )
                return QPointF(dp.x, dp.y)
        return QPointF(hx, hy)

    def undeform_handle_local(self, layer: VectorLayer, vpath: VectorPath, idx: int, local_deformed: Vec2, frame: float) -> Vec2:
        pt = vpath.points[idx]
        def_pt = self.vector_point_local_pos(layer, vpath, idx, frame)
        raw_pt = self.vector_point_raw_local_pos(layer, vpath, idx, frame)
        rel = Vec2(local_deformed.x - def_pt.x(), local_deformed.y - def_pt.y())
        if frame > 0.0 and pt.bone_weights and not getattr(layer, "bound_bone_id", None):
            bl, _anc_below = self._get_cached_enclosing_bl(layer.id, frame)
            if bl is not None and bl.bones:
                rest_poses = self.get_cached_bone_poses(bl, 0.0, use_rest_pose=True)
                curr_poses = self.get_cached_bone_poses(bl, frame, use_rest_pose=False)
                dom_bid = max(pt.bone_weights, key=pt.bone_weights.get)
                if dom_bid in rest_poses and dom_bid in curr_poses:
                    d_ang = curr_poses[dom_bid].world_angle - rest_poses[dom_bid].world_angle
                    rel = rel.rotated_deg(-d_ang)
        return Vec2(pt.pos.x + rel.x - (raw_pt.x() - pt.pos.x) * 0.0, pt.pos.y + rel.y)

    def build_animated_local_qpath(self, layer: VectorLayer, vp: VectorPath, frame: float) -> QPainterPath:
        """Build a local-space QPainterPath for *vp* evaluated at *frame* (including point & bone deformation)."""
        qp = QPainterPath()
        n = len(vp.points)
        if n == 0:
            return qp
        loc_pts = [self.vector_point_local_pos(layer, vp, i, frame) for i in range(n)]
        qp.moveTo(loc_pts[0])
        if n > 1:
            for i in range(1, n):
                prev, cur = vp.points[i - 1], vp.points[i]
                c1 = self.deform_handle_local(layer, vp, i - 1, prev.handle_out, frame) if prev.handle_out is not None else loc_pts[i - 1]
                c2 = self.deform_handle_local(layer, vp, i, cur.handle_in, frame) if cur.handle_in is not None else loc_pts[i]
                qp.cubicTo(c1, c2, loc_pts[i])
            if vp.closed:
                prev, cur = vp.points[-1], vp.points[0]
                c1 = self.deform_handle_local(layer, vp, n - 1, prev.handle_out, frame) if prev.handle_out is not None else loc_pts[-1]
                c2 = self.deform_handle_local(layer, vp, 0, cur.handle_in, frame) if cur.handle_in is not None else loc_pts[0]
                qp.cubicTo(c1, c2, loc_pts[0])
                qp.closeSubpath()
        return qp

    def vector_layer_local_rect(self, layer: VectorLayer, frame: float) -> QRectF | None:
        """Tight local-space bounding rect of a VectorLayer's curves (including bone/point deformation & stroke)."""
        state = self._vp._state
        if not layer.paths:
            return None
        pidx = state.selected_path_idx
        sel_single = (
            state.active_tool != ToolType.TRANSFORM
            and layer.id == state.selected_layer_id
            and pidx is not None
            and 0 <= pidx < len(layer.paths)
        )
        paths_to_measure = [layer.paths[pidx]] if sel_single else layer.paths

        # Persistent local-space bbox cache for static VectorLayers (avoids re-scanning 10k+ pts every repaint/drag!)
        has_dyn = bool(
            layer.point_tracks
            or getattr(layer, "mesh_layer_id", None)
            or getattr(layer, "puppet_mesh", None) and getattr(layer.puppet_mesh, "enabled", False) and getattr(layer.puppet_mesh, "pins", None)
            or getattr(layer, "wavy_noise", False)
            or self._layer_has_bone_weights(layer, frame)
        )
        bbox_key: tuple | None = None
        if not has_dyn:
            vp = self._vp
            if not hasattr(vp, "_vec_local_bbox_cache"):
                vp._vec_local_bbox_cache = {}
            n_p = len(paths_to_measure)
            total_pts = sum(len(p.points) for p in paths_to_measure)
            p_first = paths_to_measure[0]
            p_mid = paths_to_measure[n_p // 2]
            p_last = paths_to_measure[-1]
            def _pt_sig(path_obj):
                pts = path_obj.points
                if not pts:
                    return (path_obj.id, 0, 0.0, 0.0, 0.0, 0.0, 0.0)
                return (
                    path_obj.id,
                    len(pts),
                    round(pts[0].pos.x, 2),
                    round(pts[0].pos.y, 2),
                    round(pts[-1].pos.x, 2),
                    round(pts[-1].pos.y, 2),
                    round(float(getattr(path_obj, "stroke_width", 0.0)), 2),
                )
            bbox_key = (layer.id, pidx if sel_single else -1, n_p, total_pts, _pt_sig(p_first), _pt_sig(p_mid), _pt_sig(p_last))
            hit = vp._vec_local_bbox_cache.get(bbox_key)
            if hit is not None:
                return QRectF(hit)

        qp = QPainterPath()
        max_sw = 0.0
        has_pts = False
        for p in paths_to_measure:
            pts = p.points
            n = len(pts)
            if n == 0:
                continue
            has_pts = True
            if getattr(p, "enable_stroke", True) and float(getattr(p, "stroke_width", 0.0)) > 0.0:
                max_sw = max(max_sw, float(p.stroke_width))
            if not has_dyn:
                # Fast path: no bone/point deformation needed
                qp.moveTo(pts[0].pos.x, pts[0].pos.y)
                seg_count = n if p.closed else (n - 1)
                for i in range(seg_count):
                    j = (i + 1) % n
                    pt_a, pt_b = pts[i], pts[j]
                    if pt_a.handle_out is not None or pt_b.handle_in is not None:
                        c1 = pt_a.handle_out if pt_a.handle_out is not None else pt_a.pos
                        c2 = pt_b.handle_in if pt_b.handle_in is not None else pt_b.pos
                        qp.cubicTo(c1.x, c1.y, c2.x, c2.y, pt_b.pos.x, pt_b.pos.y)
                    else:
                        qp.lineTo(pt_b.pos.x, pt_b.pos.y)
            else:
                loc_pts = [self.vector_point_local_pos(layer, p, i, frame) for i in range(n)]
                qp.moveTo(loc_pts[0])
                seg_count = n if p.closed else (n - 1)
                for i in range(seg_count):
                    j = (i + 1) % n
                    pt_a, pt_b = pts[i], pts[j]
                    pa, pb = loc_pts[i], loc_pts[j]
                    if pt_a.handle_out is not None or pt_b.handle_in is not None:
                        c1 = self.deform_handle_local(layer, p, i, pt_a.handle_out, frame) if pt_a.handle_out is not None else pa
                        c2 = self.deform_handle_local(layer, p, j, pt_b.handle_in, frame) if pt_b.handle_in is not None else pb
                        qp.cubicTo(c1, c2, pb)
                    else:
                        qp.lineTo(pb)
            if p.closed:
                qp.closeSubpath()
        if not has_pts:
            return None
        rect = qp.boundingRect()
        pad = max_sw * 0.5
        if pad > 0.0:
            rect = rect.adjusted(-pad, -pad, pad, pad)
        if rect.width() < 10.0:
            cx = rect.center().x()
            rect.setLeft(cx - 5.0)
            rect.setRight(cx + 5.0)
        if rect.height() < 10.0:
            cy = rect.center().y()
            rect.setTop(cy - 5.0)
            rect.setBottom(cy + 5.0)
        if bbox_key is not None:
            cache = self._vp._vec_local_bbox_cache
            if len(cache) > 128:
                cache.clear()
            cache[bbox_key] = QRectF(rect)
        return rect

    def visible_children_for_bounds(self, layer: Layer, frame: float) -> list[Layer]:
        if not layer.children:
            return []
        if isinstance(layer, SwitchLayer):
            tr_sw = getattr(layer, "active_child_track", None) or layer.tracks.get("active_child")
            active_name = ""
            if tr_sw is not None:
                val = evaluate_track(tr_sw, frame) if tr_sw.keyframes else getattr(tr_sw, "default_value", "")
                if isinstance(val, str) and val:
                    active_name = val
            active_ch = next((c for c in layer.children if c.name == active_name and c.visible), None)
            if active_ch is not None:
                return [active_ch]
            first_vis = next((c for c in layer.children if c.visible), None)
            return [first_vis] if first_vis is not None else []
        return [c for c in layer.children if c.visible]

    def image_layer_local_rect(self, layer: ImageLayer) -> QRectF:
        """Return tight local-space rect for ImageLayer respecting crop_rect and non-transparent alpha bounds."""
        vp = self._vp
        w = max(10.0, float(layer.width))
        h = max(10.0, float(layer.height))
        cr = getattr(layer, "crop_rect", None)
        if cr is not None and len(cr) == 4:
            u0 = max(0.0, min(1.0, float(cr[0])))
            v0 = max(0.0, min(1.0, float(cr[1])))
            u1 = max(u0 + 1e-4, min(1.0, float(cr[2])))
            v1 = max(v0 + 1e-4, min(1.0, float(cr[3])))
        else:
            u0, v0, u1, v1 = 0.0, 0.0, 1.0, 1.0
        fallback = QRectF(u0 * w, v0 * h, max(8.0, (u1 - u0) * w), max(8.0, (v1 - v0) * h))

        img_path = str(getattr(layer, "image_path", "") or "")
        if not img_path:
            return fallback
        if not hasattr(vp, "_image_alpha_bbox_cache"):
            vp._image_alpha_bbox_cache = {}
        try:
            mtime = os.path.getmtime(img_path) if os.path.isfile(img_path) else 0.0
        except OSError:
            mtime = 0.0
        cache_key = (img_path, round(mtime, 3), round(u0, 4), round(v0, 4), round(u1, 4), round(v1, 4), round(w, 2), round(h, 2))
        cached = vp._image_alpha_bbox_cache.get(cache_key)
        if cached is not None:
            return QRectF(cached)

        from src.engine.renderer import _get_cached_image
        img = _get_cached_image(img_path)
        rect = fallback
        if img is not None and not img.isNull() and img.hasAlphaChannel():
            iw, ih = img.width(), img.height()
            if iw >= 2 and ih >= 2:
                conv = img.convertToFormat(QImage.Format.Format_ARGB32)
                arr = np.frombuffer(conv.bits(), dtype=np.uint8).reshape((ih, conv.bytesPerLine() // 4, 4))[:, :iw, 3]
                ix0 = max(0, min(iw - 1, int(math.floor(u0 * iw))))
                ix1 = max(ix0 + 1, min(iw, int(math.ceil(u1 * iw))))
                iy0 = max(0, min(ih - 1, int(math.floor(v0 * ih))))
                iy1 = max(iy0 + 1, min(ih, int(math.ceil(v1 * ih))))
                ys, xs = np.where(arr[iy0:iy1, ix0:ix1] > 12)
                if xs.size > 0 and ys.size > 0:
                    bx0 = ((ix0 + int(xs.min())) / float(iw)) * w
                    bx1 = ((ix0 + int(xs.max()) + 1) / float(iw)) * w
                    by0 = ((iy0 + int(ys.min())) / float(ih)) * h
                    by1 = ((iy0 + int(ys.max()) + 1) / float(ih)) * h
                    rect = QRectF(bx0, by0, max(8.0, bx1 - bx0), max(8.0, by1 - by0))

        if len(vp._image_alpha_bbox_cache) > 256:
            vp._image_alpha_bbox_cache.clear()
        vp._image_alpha_bbox_cache[cache_key] = QRectF(rect)
        return rect

    def _particle_layer_local_rect(self, layer: ParticleLayer, frame: float) -> QRectF:
        ew = max(120.0, float(getattr(layer, "emitter_width", 640.0)))
        eh_raw = max(0.0, float(getattr(layer, "emitter_height", 0.0)))
        vis_ch = [ch for ch in (getattr(layer, "children", None) or []) if ch.visible]
        if vis_ch:
            inv_qtf, ok = self.get_layer_world_qtransform(layer, frame).inverted()
            cw, ch_sz = 0.0, 0.0
            if ok:
                for ch in vis_ch:
                    cb = self.compute_layer_bounds(ch, frame)
                    if cb is not None:
                        lb = inv_qtf.mapRect(cb)
                        cw = max(cw, lb.width())
                        ch_sz = max(ch_sz, lb.height())
            if bool(getattr(layer, "tile_mode", False)) and cw > 0.0:
                cnt = max(1, min(5000, int(getattr(layer, "particle_count", 60))))
                margin = float(getattr(layer, "tile_margin", 0.0))
                step = max(1.0, cw + margin)
                total_w = max(120.0, (cnt - 1) * step + cw)
            else:
                total_w = ew + cw
            total_h = max(40.0, eh_raw + ch_sz)
            return QRectF(-total_w * 0.5, -total_h * 0.5, total_w, total_h)
        eh = max(120.0, eh_raw, float(self._vp._state.doc.height) * 0.65)
        if getattr(layer, "particle_preset", "rain") in ("rain", "snow", "birds"):
            return QRectF(0.0, -40.0, ew, eh)
        return QRectF(-ew * 0.5, -eh * 0.5, ew, eh)

    def compute_layer_bounds(self, layer: Layer, frame: float) -> QRectF | None:
        in_paint = self._ensure_frame_caches(frame)
        bkey = (layer.id, round(float(frame), 4))
        if in_paint and bkey in self._bounds_cache:
            cached_r = self._bounds_cache[bkey]
            return QRectF(cached_r) if cached_r is not None else None
        res = self._compute_layer_bounds_uncached(layer, frame)
        if in_paint:
            self._bounds_cache[bkey] = QRectF(res) if res is not None else None
        return res

    def _compute_layer_bounds_uncached(self, layer: Layer, frame: float) -> QRectF | None:
        state = self._vp._state
        qtf = self.get_layer_world_qtransform(layer, frame)
        if isinstance(layer, VectorLayer) and layer.paths:
            lrect = self.vector_layer_local_rect(layer, frame)
            if lrect is not None:
                return qtf.mapRect(lrect)
        if isinstance(layer, ImageLayer):
            return qtf.mapRect(self.image_layer_local_rect(layer))
        if isinstance(layer, VideoLayer):
            w = max(10.0, float(layer.width))
            h = max(10.0, float(layer.height))
            cr = getattr(layer, "crop_rect", None)
            if cr is not None:
                u0, v0, u1, v1 = cr
                return qtf.mapRect(QRectF(u0 * w, v0 * h, max(8.0, (u1 - u0) * w), max(8.0, (v1 - v0) * h)))
            return qtf.mapRect(QRectF(0.0, 0.0, w, h))
        if isinstance(layer, SubtitleLayer):
            return qtf.mapRect(QRectF(0.0, 0.0, max(80.0, float(layer.width)), max(32.0, float(layer.height))))
        if isinstance(layer, TextLayer):
            from src.engine.rendering.text_renderer import compute_text_layer_local_rect
            return qtf.mapRect(compute_text_layer_local_rect(layer, frame))
        if isinstance(layer, Mesh3DLayer):
            if layer.vertices:
                tf3 = evaluate_layer_transform(layer, frame)
                lrx = math.radians(tf3.rotate_x)
                lry = math.radians(tf3.rotate_y)
                lcx, lsx = math.cos(lrx), math.sin(lrx)
                lcy, lsy = math.cos(lry), math.sin(lry)
                fov = 900.0
                pxs: list[float] = []
                pys: list[float] = []
                for vx, vy, vz in layer.vertices:
                    x1 = vx * lcy + vz * lsy
                    z1 = -vx * lsy + vz * lcy
                    y2 = vy * lcx - z1 * lsx
                    z2 = vy * lsx + z1 * lcx
                    persp = fov / max(120.0, fov - z2)
                    pxs.append(x1 * persp)
                    pys.append(y2 * persp)
                if pxs and pys:
                    lrect = QRectF(min(pxs), min(pys), max(16.0, max(pxs) - min(pxs)), max(16.0, max(pys) - min(pys)))
                    return qtf.mapRect(lrect)
            return qtf.mapRect(QRectF(-40.0, -40.0, 80.0, 80.0))
        if isinstance(layer, ParticleLayer):
            return qtf.mapRect(self._particle_layer_local_rect(layer, frame))
        if isinstance(layer, WindLayer):
            r_w = max(36.0, float(getattr(layer, "wind_radius", 280.0)))
            return qtf.mapRect(QRectF(-r_w, -r_w, r_w * 2.0, r_w * 2.0))
        if isinstance(layer, AudioVisualizerLayer):
            dw = float(state.doc.width)
            dh = float(state.doc.height)
            cx_v, cy_v = dw * 0.5, dh * 0.5
            bh_v = max(10.0, float(getattr(layer, "bar_height", 110.0)))
            if getattr(layer, "vis_style", "circle") == "circle":
                half = max(20.0, float(getattr(layer, "radius", 130.0))) + bh_v
                return qtf.mapRect(QRectF(cx_v - half, cy_v - half, half * 2.0, half * 2.0))
            n_b = max(8, int(getattr(layer, "bar_count", 64)))
            bw_v = max(1.5, float(getattr(layer, "bar_width", 6.0)))
            half_w = min(dw * 0.88, max(320.0, n_b * bw_v * 1.8)) * 0.5
            half_h = bh_v * 0.85
            return qtf.mapRect(QRectF(cx_v - half_w, cy_v - half_h, half_w * 2.0, half_h * 2.0))
        if isinstance(layer, BoneLayer):
            merged: QRectF | None = None
            for ch in self.visible_children_for_bounds(layer, frame):
                cb = self.compute_layer_bounds(ch, frame)
                if cb is not None:
                    merged = cb if merged is None else merged.united(cb)
            if layer.bones:
                poses = self.get_cached_bone_poses(layer, frame, use_rest_pose=False)
                xs = [p.origin.x for p in poses.values()] + [p.tip.x for p in poses.values()]
                ys = [p.origin.y for p in poses.values()] + [p.tip.y for p in poses.values()]
                if xs and ys:
                    br = qtf.mapRect(QRectF(min(xs), min(ys), max(20.0, max(xs) - min(xs)), max(20.0, max(ys) - min(ys))))
                    merged = br if merged is None else merged.united(br)
            return merged
        if isinstance(layer, LightLayer):
            t_x = layer.tracks.get("light_x")
            t_y = layer.tracks.get("light_y")
            t_r = layer.tracks.get("radius")
            lx = float(evaluate_track(t_x, frame)) if (t_x is not None and t_x.keyframes) else float(layer.light_x)
            ly = float(evaluate_track(t_y, frame)) if (t_y is not None and t_y.keyframes) else float(layer.light_y)
            r = max(40.0, float(evaluate_track(t_r, frame)) if (t_r is not None and t_r.keyframes) else float(layer.radius))
            return qtf.mapRect(QRectF(lx - r * 0.6, ly - r * 0.6, r * 1.2, r * 1.2))
        if layer.children:
            merged = None
            for ch in self.visible_children_for_bounds(layer, frame):
                cb = self.compute_layer_bounds(ch, frame)
                if cb is not None:
                    merged = cb if merged is None else merged.united(cb)
            return merged
        return None

    def compute_layer_oriented_box(self, layer: Layer, frame: float) -> tuple[QRectF, float] | None:
        """Return (unrotated_world_rect_centered_at_world_center, world_rot_deg) so TransformBox rotates with layer."""
        state = self._vp._state
        qtf = self.get_layer_world_qtransform(layer, frame)
        world_rot = math.degrees(math.atan2(qtf.m12(), qtf.m11()))
        sx = math.hypot(qtf.m11(), qtf.m12())
        sy = math.hypot(qtf.m21(), qtf.m22())
        local_rect: QRectF | None = None
        if isinstance(layer, VectorLayer) and layer.paths:
            local_rect = self.vector_layer_local_rect(layer, frame)
        elif isinstance(layer, ImageLayer):
            local_rect = self.image_layer_local_rect(layer)
        elif isinstance(layer, VideoLayer):
            w = max(10.0, float(layer.width))
            h = max(10.0, float(layer.height))
            cr = getattr(layer, "crop_rect", None)
            if cr is not None:
                u0, v0, u1, v1 = cr
                local_rect = QRectF(u0 * w, v0 * h, max(8.0, (u1 - u0) * w), max(8.0, (v1 - v0) * h))
            else:
                local_rect = QRectF(0.0, 0.0, w, h)
        elif isinstance(layer, SubtitleLayer):
            local_rect = QRectF(0.0, 0.0, max(80.0, float(layer.width)), max(32.0, float(layer.height)))
        elif isinstance(layer, TextLayer):
            from src.engine.rendering.text_renderer import compute_text_layer_local_rect
            local_rect = compute_text_layer_local_rect(layer, frame)
        elif isinstance(layer, ParticleLayer):
            local_rect = self._particle_layer_local_rect(layer, frame)
        elif isinstance(layer, BoneLayer) or layer.children:
            inv_qtf, ok = qtf.inverted()
            xs: list[float] = []
            ys: list[float] = []
            if isinstance(layer, BoneLayer) and layer.bones:
                poses = solve_bone_layer_poses(layer, frame)
                for p in poses.values():
                    xs.extend((p.origin.x, p.tip.x))
                    ys.extend((p.origin.y, p.tip.y))
            if ok:
                for ch in self.visible_children_for_bounds(layer, frame):
                    cb = self.compute_layer_bounds(ch, frame)
                    if cb is not None:
                        for corner in (cb.topLeft(), cb.topRight(), cb.bottomLeft(), cb.bottomRight()):
                            lp = inv_qtf.map(corner)
                            xs.append(lp.x())
                            ys.append(lp.y())
            if xs and ys:
                local_rect = QRectF(min(xs), min(ys), max(20.0, max(xs) - min(xs)), max(20.0, max(ys) - min(ys)))
        if local_rect is not None and sx > 1e-4 and sy > 1e-4:
            if not qtf.isAffine():
                c_loc = local_rect.center()
                p_c = qtf.map(c_loc)
                p_dx = qtf.map(QPointF(c_loc.x() + 1.0, c_loc.y()))
                world_rot = math.degrees(math.atan2(p_dx.y() - p_c.y(), p_dx.x() - p_c.x()))
            dot = abs(qtf.m11() * qtf.m21() + qtf.m12() * qtf.m22())
            has_shear = (dot / (sx * sy)) > 1e-3
            if has_shear or not qtf.isAffine():
                rad = math.radians(-world_rot)
                ca, sa = math.cos(rad), math.sin(rad)
                rot_tf = QTransform()
                rot_tf.rotate(-world_rot)
                if isinstance(layer, VectorLayer) and layer.paths:
                    pidx = state.selected_path_idx
                    paths_m = (
                        [layer.paths[pidx]]
                        if (
                            state.active_tool != ToolType.TRANSFORM
                            and layer.id == state.selected_layer_id
                            and pidx is not None
                            and 0 <= pidx < len(layer.paths)
                        )
                        else layer.paths
                    )
                    qp = QPainterPath()
                    max_sw = 0.0
                    for p in paths_m:
                        pts = p.points
                        n = len(pts)
                        if n == 0:
                            continue
                        if getattr(p, "enable_stroke", True) and float(getattr(p, "stroke_width", 0.0)) > 0.0:
                            max_sw = max(max_sw, float(p.stroke_width))
                        lpts = [self.vector_point_local_pos(layer, p, i, frame) for i in range(n)]
                        qp.moveTo(lpts[0])
                        for i in range(n if p.closed else n - 1):
                            j = (i + 1) % n
                            pa, pb = lpts[i], lpts[j]
                            if pts[i].handle_out is not None or pts[j].handle_in is not None:
                                c1 = self.deform_handle_local(layer, p, i, pts[i].handle_out, frame) if pts[i].handle_out is not None else pa
                                c2 = self.deform_handle_local(layer, p, j, pts[j].handle_in, frame) if pts[j].handle_in is not None else pb
                                qp.cubicTo(c1, c2, pb)
                            else:
                                qp.lineTo(pb)
                        if p.closed:
                            qp.closeSubpath()
                    r_rot = rot_tf.map(qtf.map(qp)).boundingRect()
                    pad = max_sw * 0.5 * max(sx, sy)
                    r_rot = r_rot.adjusted(-pad, -pad, pad, pad)
                else:
                    w_corners = [qtf.map(c) for c in (local_rect.topLeft(), local_rect.topRight(), local_rect.bottomLeft(), local_rect.bottomRight())]
                    rxs = [p.x() * ca - p.y() * sa for p in w_corners]
                    rys = [p.x() * sa + p.y() * ca for p in w_corners]
                    r_rot = QRectF(min(rxs), min(rys), max(10.0, max(rxs) - min(rxs)), max(10.0, max(rys) - min(rys)))
                rc = r_rot.center()
                ca2, sa2 = math.cos(math.radians(world_rot)), math.sin(math.radians(world_rot))
                wc = QPointF(rc.x() * ca2 - rc.y() * sa2, rc.x() * sa2 + rc.y() * ca2)
                w = max(10.0, r_rot.width())
                h = max(10.0, r_rot.height())
                return QRectF(wc.x() - w * 0.5, wc.y() - h * 0.5, w, h), world_rot
            wc = qtf.map(local_rect.center())
            w = max(10.0, local_rect.width() * sx)
            h = max(10.0, local_rect.height() * sy)
            return QRectF(wc.x() - w * 0.5, wc.y() - h * 0.5, w, h), world_rot
        aabb = self.compute_layer_bounds(layer, frame)
        if aabb is None:
            return None
        return aabb, 0.0

    def rot_handle_points(self, box: QRectF, cx_pt: QPointF, inv_zoom: float) -> tuple[QPointF, QPointF]:
        pos = getattr(self._vp._state, "rot_handle_pos", "top")
        off = 24.0 * inv_zoom
        if pos == "bottom":
            stem = QPointF(box.center().x(), box.bottom())
            return stem, QPointF(stem.x(), stem.y() + off)
        if pos == "left":
            stem = QPointF(box.left(), box.center().y())
            return stem, QPointF(stem.x() - off, stem.y())
        if pos == "right":
            stem = QPointF(box.right(), box.center().y())
            return stem, QPointF(stem.x() + off, stem.y())
        if pos == "center":
            return cx_pt, QPointF(cx_pt.x(), cx_pt.y() - 22.0 * inv_zoom)
        stem = QPointF(box.center().x(), box.top())
        return stem, QPointF(stem.x(), stem.y() - off)

    def _child_local_rect_for_center(self, ch: Layer, frame: float) -> QRectF | None:
        if isinstance(ch, VectorLayer) and ch.paths:
            return self.vector_layer_local_rect(ch, frame)
        if isinstance(ch, ImageLayer):
            return self.image_layer_local_rect(ch)
        if isinstance(ch, TextLayer):
            from src.engine.rendering.text_renderer import compute_text_layer_local_rect
            return compute_text_layer_local_rect(ch, frame)
        if isinstance(ch, VideoLayer):
            w = max(10.0, float(ch.width))
            h = max(10.0, float(ch.height))
            cr = getattr(ch, "crop_rect", None)
            if cr is not None:
                u0, v0, u1, v1 = cr
                return QRectF(u0 * w, v0 * h, max(8.0, (u1 - u0) * w), max(8.0, (v1 - v0) * h))
            return QRectF(0.0, 0.0, w, h)
        if isinstance(ch, SubtitleLayer):
            return QRectF(0.0, 0.0, max(80.0, float(ch.width)), max(32.0, float(ch.height)))
        if isinstance(ch, ParticleLayer):
            return self._particle_layer_local_rect(ch, frame)
        if isinstance(ch, SwitchLayer) or (hasattr(ch, "children") and ch.children):
            xs: list[float] = []
            ys: list[float] = []
            bone_poses = (
                self.get_cached_bone_poses(ch, frame, use_rest_pose=False)
                if isinstance(ch, BoneLayer) and ch.bones
                else {}
            )
            for p in bone_poses.values():
                xs.extend((p.origin.x, p.tip.x))
                ys.extend((p.origin.y, p.tip.y))
            for sub in self.visible_children_for_bounds(ch, frame):
                sr = self._child_local_rect_for_center(sub, frame)
                stf = evaluate_layer_transform(sub, frame)
                sqm = QTransform()
                if sub.bound_bone_id and sub.bound_bone_id in bone_poses:
                    bp = bone_poses[sub.bound_bone_id]
                    sqm.translate(bp.origin.x, bp.origin.y)
                    sqm.rotate(bp.world_angle)
                    sqm.scale(bp.stretch, bp.squash_y)
                sqm.translate(stf.x + sub.origin_x, stf.y + sub.origin_y)
                sqm.rotate(stf.rotation)
                sqm.scale(stf.scale_x, stf.scale_y)
                sqm.translate(-sub.origin_x, -sub.origin_y)
                if sr is not None:
                    for corner in (sr.topLeft(), sr.topRight(), sr.bottomLeft(), sr.bottomRight()):
                        mp = sqm.map(corner)
                        xs.append(mp.x())
                        ys.append(mp.y())
            if xs and ys:
                return QRectF(min(xs), min(ys), max(1.0, max(xs) - min(xs)), max(1.0, max(ys) - min(ys)))
        return None

    def layer_local_center_offset(self, layer: Layer, frame: float) -> QPointF:
        state = self._vp._state
        if isinstance(layer, VectorLayer) and layer.paths:
            lrect = self.vector_layer_local_rect(layer, frame)
            if lrect is not None:
                return lrect.center()
        if isinstance(layer, ImageLayer):
            return self.image_layer_local_rect(layer).center()
        if isinstance(layer, TextLayer):
            from src.engine.rendering.text_renderer import compute_text_layer_local_rect
            return compute_text_layer_local_rect(layer, frame).center()
        if isinstance(layer, AudioVisualizerLayer):
            return QPointF(float(state.doc.width) * 0.5, float(state.doc.height) * 0.5)
        if isinstance(layer, Mesh3DLayer):
            return QPointF(0.0, 0.0)
        if isinstance(layer, BoneLayer) or (hasattr(layer, "children") and layer.children):
            xs: list[float] = []
            ys: list[float] = []
            bone_poses = (
                self.get_cached_bone_poses(layer, frame, use_rest_pose=False)
                if isinstance(layer, BoneLayer) and layer.bones
                else {}
            )
            for p in bone_poses.values():
                xs.extend((p.origin.x, p.tip.x))
                ys.extend((p.origin.y, p.tip.y))
            for ch in self.visible_children_for_bounds(layer, frame):
                c_rect = self._child_local_rect_for_center(ch, frame)
                ctf = evaluate_layer_transform(ch, frame)
                qm = QTransform()
                if ch.bound_bone_id and ch.bound_bone_id in bone_poses:
                    bp = bone_poses[ch.bound_bone_id]
                    qm.translate(bp.origin.x, bp.origin.y)
                    qm.rotate(bp.world_angle)
                    qm.scale(bp.stretch, bp.squash_y)
                qm.translate(ctf.x + ch.origin_x, ctf.y + ch.origin_y)
                qm.rotate(ctf.rotation)
                qm.scale(ctf.scale_x, ctf.scale_y)
                qm.translate(-ch.origin_x, -ch.origin_y)
                if c_rect is not None:
                    for corner in (c_rect.topLeft(), c_rect.topRight(), c_rect.bottomLeft(), c_rect.bottomRight()):
                        mapped = qm.map(corner)
                        xs.append(mapped.x())
                        ys.append(mapped.y())
                else:
                    mapped = qm.map(self.layer_local_center_offset(ch, frame))
                    xs.append(mapped.x())
                    ys.append(mapped.y())
            if xs and ys:
                return QPointF((min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5)
        return QPointF(float(getattr(layer, "origin_x", 0.0)), float(getattr(layer, "origin_y", 0.0)))

    def is_layer_visible_at_frame(self, lyr: Layer, frame: float) -> bool:
        """Return True iff *lyr* is actually visible at *frame* (respects clip range & opacity track)."""
        if not lyr.visible:
            return False
        cs = getattr(lyr, "clip_start_frame", 0)
        ce = getattr(lyr, "clip_end_frame", 0)
        if cs > 0 and frame < cs:
            return False
        if ce > 0 and frame > ce:
            return False
        tr_op = lyr.tracks.get("opacity") if getattr(lyr, "tracks", None) else None
        if tr_op is not None and float(evaluate_track(tr_op, frame)) <= 0.002:
            return False
        return True

    @staticmethod
    def active_switch_children(sw: SwitchLayer, frame: float) -> list[Layer]:
        """Return the currently active child of a SwitchLayer at *frame* (matching renderer.py)."""
        if not sw.children:
            return []
        active_id = str(evaluate_track(sw.active_child_track, frame))
        target = next((c for c in sw.children if c.id == active_id or c.name == active_id), None)
        return [target if target is not None else sw.children[0]]

    def pick_layer_at(self, stage_pt: Vec2) -> Layer | None:
        vp = self._vp
        frame = float(vp._state.current_frame)

        def _walk(layers: list[Layer]) -> Layer | None:
            for lyr in reversed(layers):
                if lyr.locked or not self.is_layer_visible_at_frame(lyr, frame):
                    continue
                if lyr.children:
                    sub = self.active_switch_children(lyr, frame) if isinstance(lyr, SwitchLayer) else lyr.children
                    hit_child = _walk(sub)
                    if hit_child is not None:
                        return hit_child
                rect = self.compute_layer_bounds(lyr, frame)
                if not getattr(lyr, "ignored_by_layer_selector", False) and rect is not None and rect.adjusted(-6, -6, 6, 6).contains(QPointF(stage_pt.x, stage_pt.y)):
                    return lyr
            return None

        return _walk(vp._state.doc.layers)

    def pick_deepest_vector_at(
        self,
        stage_pt: Vec2,
        allow_open_interior: bool = False,
    ) -> tuple[VectorLayer, int] | None:
        vp = self._vp
        pt = QPointF(stage_pt.x, stage_pt.y)
        frame = float(vp._state.current_frame)

        def _search(layers: list[Layer]) -> tuple[VectorLayer, int] | None:
            for lyr in reversed(layers):
                if lyr.locked or not self.is_layer_visible_at_frame(lyr, frame):
                    continue
                if lyr.children:
                    sub = self.active_switch_children(lyr, frame) if isinstance(lyr, SwitchLayer) else lyr.children
                    res = _search(sub)
                    if res is not None:
                        return res
                if not getattr(lyr, "ignored_by_layer_selector", False) and isinstance(lyr, VectorLayer) and lyr.paths:
                    qtf = self.get_layer_world_qtransform(lyr, frame)
                    inv_q, ok = qtf.inverted()
                    lpt = inv_q.map(pt) if ok else pt
                    hit_pad = max(12.0 / max(0.1, vp._view_zoom), 8.0)
                    for p_idx in range(len(lyr.paths) - 1, -1, -1):
                        vpath = lyr.paths[p_idx]
                        if len(vpath.points) < 2 or int(frame + 1e-6) < getattr(vpath, "start_frame", 0):
                            continue
                        qp = self.build_animated_local_qpath(lyr, vpath, frame)
                        if vpath.closed and qp.contains(lpt):
                            return (lyr, p_idx)
                        if allow_open_interior and not vpath.closed and len(vpath.points) >= 3:
                            qp_c = QPainterPath(qp)
                            qp_c.closeSubpath()
                            if qp_c.contains(lpt):
                                return (lyr, p_idx)
                        stroker = QPainterPathStroker()
                        stroker.setWidth(max(hit_pad, float(vpath.style.stroke_width) + 8.0))
                        stroker.setCapStyle(Qt.PenCapStyle.RoundCap)
                        stroker.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                        if stroker.createStroke(qp).contains(lpt):
                            return (lyr, p_idx)
            return None

        return _search(vp._state.doc.layers)
