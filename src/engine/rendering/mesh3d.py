"""3D mesh layer rendering and mask/mesh/curver child traversal helpers."""
from __future__ import annotations

import math
from typing import Callable

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPainterPath, QPen, QPolygonF, QTransform

from src.core.interpolation.evaluator import evaluate_layer_transform, evaluate_track
from src.core.math.numpy_ops import batch_rotate_mesh_3d
from src.core.math.proj3d import DEFAULT_FOV, project_point_3d
from src.core.model.layers import BoneLayer, GroupLayer, ImageLayer, Layer, Mesh3DLayer, SwitchLayer, VectorLayer
from src.core.rigging.curver import build_curver_pairs_for_layer
from src.core.rigging.mesh import compute_quad_homography, eval_mesh_quad_points
from src.core.rigging.solver import BoneWorldPose
from src.engine.rendering.context import RenderPassContext
from src.engine.rendering.vector_brushes import _build_qpath


def _render_mesh3d_layer(
    painter: QPainter,
    layer: Mesh3DLayer,
    tf,
    extra_yaw: float = 0.0,
    extra_pitch: float = 0.0,
    scene_lights: list | None = None,
    frame: float = 0.0,
) -> None:
    """Render a 3D Mesh / Primitive in true 3D space with perspective projection & directional shading."""
    if not layer.vertices or not layer.faces:
        return
    cache_meta = getattr(layer, "_np_verts_meta", None)
    cur_meta = (id(layer.vertices), len(layer.vertices))
    if cache_meta != cur_meta:
        np_verts = np.asarray(layer.vertices, dtype=np.float64)
        setattr(layer, "_np_verts_cache", np_verts)
        setattr(layer, "_np_verts_meta", cur_meta)
    else:
        np_verts = getattr(layer, "_np_verts_cache")

    rot_arr, proj_arr = batch_rotate_mesh_3d(
        np_verts, tf.rotate_x, tf.rotate_y, extra_pitch, extra_yaw, DEFAULT_FOV
    )
    rot_verts = rot_arr.tolist()
    proj = proj_arr.tolist()

    fcolors = getattr(layer, "face_colors", None) or []
    mat = str(getattr(layer, "material_preset", "plastic") or "plastic").lower()
    rough = max(0.05, min(1.0, float(getattr(layer, "roughness", 0.35))))
    metal = max(0.0, min(1.0, float(getattr(layer, "metallic", 1.0 if mat == "metal" else 0.0))))
    laz = math.radians(float(getattr(layer, "light_azimuth", 35.0)))
    lel = math.radians(float(getattr(layer, "light_elevation", 55.0)))
    linten = max(0.1, min(2.5, float(getattr(layer, "light_intensity", 1.0))))
    light_rgb = (1.0, 0.98, 0.94)
    if scene_lights:
        # Use active LightLayer (Spotlight / Campfire / Point) to drive live 3D shading direction & color
        best_l = None
        best_d2 = 1e18
        for l_item in scene_lights:
            ltf_l = evaluate_layer_transform(l_item, frame)
            lx = float(getattr(l_item, "light_x", 0.0)) + ltf_l.x
            ly = float(getattr(l_item, "light_y", 0.0)) + ltf_l.y
            d2 = (lx - tf.x) ** 2 + (ly - tf.y) ** 2
            if d2 < best_d2:
                best_d2 = d2
                best_l = (l_item, lx, ly)
        if best_l is not None:
            l_item, lx, ly = best_l
            dx_l = lx - tf.x
            dy_l = ly - tf.y
            dz_l = max(80.0, float(getattr(l_item, "radius", 260.0)) * 0.55)
            d3 = max(1e-4, math.sqrt(dx_l * dx_l + dy_l * dy_l + dz_l * dz_l))
            light_dir = (dx_l / d3, dy_l / d3, dz_l / d3)
            rad_l = max(60.0, float(getattr(l_item, "radius", 260.0)))
            falloff = max(0.35, 1.35 - math.sqrt(best_d2) / (rad_l * 1.9))
            linten = max(0.25, min(2.8, float(getattr(l_item, "intensity", 1.0)) * falloff * 1.25))
            lc = QColor(str(getattr(l_item, "color", "#FFF4D2") or "#FFF4D2"))
            light_rgb = (lc.redF(), lc.greenF(), lc.blueF())
        else:
            light_dir = (math.cos(lel) * math.sin(laz), -math.sin(lel), math.cos(lel) * math.cos(laz))
    else:
        light_dir = (
            math.cos(lel) * math.sin(laz),
            -math.sin(lel),
            math.cos(lel) * math.cos(laz),
        )
    half_vec = (light_dir[0], light_dir[1], light_dir[2] + 1.0)
    hn = max(1e-6, math.sqrt(half_vec[0] ** 2 + half_vec[1] ** 2 + half_vec[2] ** 2))
    half_vec = (half_vec[0] / hn, half_vec[1] / hn, half_vec[2] / hn)
    shininess = max(4.0, (1.0 - rough) * 64.0)
    face_alpha = 145 if mat == "glass" else 255

    face_items: list[tuple[float, QPolygonF, QColor]] = []
    for fi, face in enumerate(layer.faces):
        if len(face) < 3 or any(i >= len(proj) for i in face):
            continue
        v0, v1, v2 = rot_verts[face[0]], rot_verts[face[1]], rot_verts[face[2]]
        e1 = (v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2])
        e2 = (v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2])
        nx = e1[1] * e2[2] - e1[2] * e2[1]
        ny = e1[2] * e2[0] - e1[0] * e2[2]
        nz = e1[0] * e2[1] - e1[1] * e2[0]
        nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
        if nlen < 1e-6:
            continue
        nx, ny, nz = nx / nlen, ny / nlen, nz / nlen
        ndotl = max(0.0, nx * light_dir[0] + ny * light_dir[1] + nz * light_dir[2])
        back_rim = max(0.0, 1.0 - abs(nz)) ** 2.0
        hemi = 0.5 + 0.5 * (-ny)  # Sky/ground hemisphere ambient fill
        ndoth = abs(nx * half_vec[0] + ny * half_vec[1] + nz * half_vec[2])
        spec = (ndoth ** shininess) * (0.90 if mat in ("metal", "glass") else (1.0 - rough) * 0.50) * linten
        rim = back_rim * (0.28 + 0.25 * (1.0 - rough)) * linten
        shade = max(0.24, min(1.38, (0.26 + 0.18 * hemi + 0.72 * ndotl) * linten))
        col_hex = fcolors[fi] if fi < len(fcolors) else layer.face_color
        base_c = QColor(col_hex or "#90CAF9")
        if mat == "wood":
            grain = 0.86 + 0.16 * math.sin((v0[1] + v0[0] * 0.25) * 0.12)
            base_c = QColor(
                max(0, min(255, int(base_c.red() * grain * 0.95 + 18))),
                max(0, min(255, int(base_c.green() * grain * 0.78 + 8))),
                max(0, min(255, int(base_c.blue() * grain * 0.55))),
            )
        # Warm key tint + cool sky hemisphere fill + Fresnel rim for richer 3D realism
        r_c = int(base_c.red() * shade * (1.0 - 0.22 * metal) * light_rgb[0] + 255 * spec * (0.65 + 0.35 * metal) * light_rgb[0] + 185 * rim)
        g_c = int(base_c.green() * shade * (1.0 - 0.22 * metal) * light_rgb[1] + 250 * spec * (0.65 + 0.35 * metal) * light_rgb[1] + 210 * rim)
        b_c = int(base_c.blue() * shade * (1.0 - 0.22 * metal) * light_rgb[2] + 245 * spec * (0.65 + 0.35 * metal) * light_rgb[2] + 240 * rim)
        col = QColor(max(0, min(255, r_c)), max(0, min(255, g_c)), max(0, min(255, b_c)), face_alpha)
        avg_z = sum(proj[i][2] for i in face) / len(face)
        pts2d = [QPointF(proj[i][0], proj[i][1]) for i in face]
        face_items.append((avg_z, QPolygonF(pts2d), col))

    face_items.sort(key=lambda item: item[0])
    painter.save()
    if getattr(layer, "cast_shadow", False) and len(proj_arr) > 0:
        min_px, max_px = float(proj_arr[:, 0].min()), float(proj_arr[:, 0].max())
        max_py = float(proj_arr[:, 1].max())
        sh_cx = (min_px + max_px) * 0.5 + math.sin(laz) * 18.0
        sh_cy = max_py + 12.0
        sh_rx = max(14.0, (max_px - min_px) * 0.52)
        sh_ry = max(6.0, sh_rx * 0.22)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(0, 0, 0, 75)))
        painter.drawEllipse(QPointF(sh_cx, sh_cy), sh_rx, sh_ry)
    edge_alpha = 90 if mat == "glass" else 180
    dense_mesh = len(layer.faces) > 400
    for _z, poly, col in face_items:
        painter.setBrush(QBrush(col))
        if dense_mesh:
            painter.setPen(QPen(col, 0.5))
        else:
            e_col = col.darker(135)
            e_col.setAlpha(edge_alpha)
            painter.setPen(QPen(e_col, 0.8))
        painter.drawPolygon(poly)
    map_path = str(getattr(layer, "map_art_path", "") or "").strip()
    if map_path and len(proj_arr) > 0:
        art = QImage(map_path)
        if not art.isNull():
            min_px, max_px = float(proj_arr[:, 0].min()), float(proj_arr[:, 0].max())
            min_py, max_py = float(proj_arr[:, 1].min()), float(proj_arr[:, 1].max())
            w_p = max(8.0, max_px - min_px)
            h_p = max(8.0, max_py - min_py)
            rect = QRectF(min_px + w_p * 0.15, min_py + h_p * 0.15, w_p * 0.7, h_p * 0.7)
            painter.setOpacity(painter.opacity() * 0.88)
            painter.drawImage(rect, art)
    painter.restore()


def _collect_mask_clip_path(
    mask_layers: list[Layer],
    frame: float,
    rest_poses: dict[str, BoneWorldPose] | None,
    curr_poses: dict[str, BoneWorldPose] | None,
) -> QPainterPath:
    """Build combined QPainterPath from mask source layers in parent-local space."""
    combined = QPainterPath()
    for m in mask_layers:
        qtf = QTransform()
        if m.bound_bone_id and curr_poses and m.bound_bone_id in curr_poses:
            bp = curr_poses[m.bound_bone_id]
            qtf.translate(bp.origin.x, bp.origin.y)
            qtf.rotate(bp.world_angle)
            sx_f = -1.0 if getattr(bp, "flip_h", False) else 1.0
            sy_f = -1.0 if getattr(bp, "flip_v", False) else 1.0
            qtf.scale(bp.stretch * sx_f, bp.squash_y * sy_f)
        mtf = evaluate_layer_transform(m, frame)
        qtf.translate(mtf.x, mtf.y)
        qtf.rotate(mtf.rotation)
        qtf.scale(mtf.scale_x, mtf.scale_y)
        if isinstance(m, VectorLayer):
            for vp in m.paths:
                qp = _build_qpath(vp, rest_poses, curr_poses, m.point_tracks, frame)
                combined.addPath(qtf.map(qp))
        elif m.children:
            sub = _collect_mask_clip_path(m.children, frame, rest_poses, curr_poses)
            combined.addPath(qtf.map(sub))
    return combined


def _find_ancestors_below_bone(doc_ref, layer_id: str) -> tuple[Layer, ...]:
    if doc_ref is None:
        return ()
    from src.core.model.layers import BoneLayer

    def _dfs(items: list[Layer], stack: list[Layer]) -> list[Layer] | None:
        for it in items:
            cur = stack + [it]
            if it.id == layer_id:
                return cur
            ch = getattr(it, "children", None)
            if ch:
                res = _dfs(ch, cur)
                if res is not None:
                    return res
        return None

    chain = _dfs(doc_ref.layers, [])
    if not chain or len(chain) < 3:
        return ()
    bone_idx = -1
    for i, lyr in enumerate(chain[:-1]):
        if isinstance(lyr, BoneLayer):
            bone_idx = i
    if bone_idx < 0 or bone_idx + 1 >= len(chain) - 1:
        return ()
    return tuple(chain[bone_idx + 1 : -1])


def _collect_meshes_and_curvers(
    layers_list: list[Layer],
    frame: float,
    rest_poses: dict[str, BoneWorldPose] | None,
    curr_poses: dict[str, BoneWorldPose] | None,
    curver_map: dict[str, list] | None = None,
    mesh_map: dict[str, tuple] | None = None,
    doc_ref=None,
) -> tuple[dict[str, list] | None, dict[str, tuple] | None]:
    """Collect active Curver and Smart Warp Mesh deformations for a list of sibling layers."""
    local_curvers: dict[str, list] = dict(curver_map) if curver_map else {}
    local_meshes: dict[str, tuple] = dict(mesh_map) if mesh_map else {}
    pending_curver = None
    pending_curver_id: str | None = None
    pending_mesh = None
    for ch in reversed(layers_list):
        if isinstance(ch, VectorLayer) and ch.visible and (ch.curver_enabled or ch.mesh_enabled):
            if ch.curver_enabled and frame > 0.0:
                pairs = build_curver_pairs_for_layer(ch, frame, rest_poses, curr_poses)
                if pairs:
                    local_curvers[ch.id] = pairs
                    pending_curver = pairs
                    pending_curver_id = ch.id
            if ch.mesh_enabled:
                use_rp = rest_poses if frame > 0.0 else None
                use_cp = curr_poses if frame > 0.0 else None
                anc_below = _find_ancestors_below_bone(doc_ref, ch.id) if (use_rp and use_cp) else ()
                r_pts, c_pts = eval_mesh_quad_points(ch, frame, use_rp, use_cp, ancestors_below_bone=anc_below)
                has_deform = any(
                    r.distance_to(c) > 1e-4 for r, c in zip(r_pts, c_pts)
                )
                if len(r_pts) >= 3 and has_deform:
                    H = compute_quad_homography(r_pts, c_pts) if len(r_pts) == 4 else None
                    m_tup = (r_pts, c_pts, H)
                    local_meshes[ch.id] = m_tup
                    pending_mesh = m_tup
        else:
            if pending_curver is not None:
                local_curvers.setdefault(f"__auto_for__{ch.id}", pending_curver)
                if pending_curver_id is not None:
                    local_curvers.setdefault(f"__auto_src__{ch.id}", [pending_curver_id])
            if pending_mesh is not None:
                local_meshes.setdefault(f"__auto_for__{ch.id}", pending_mesh)
    return (local_curvers or None), (local_meshes or None)


def _render_masked_children(
    painter: QPainter,
    parent_layer: Layer,
    children: list[Layer],
    frame: float,
    show_bones: bool,
    selected_bone_id: str | None,
    rest_poses: dict[str, BoneWorldPose] | None,
    curr_poses: dict[str, BoneWorldPose] | None,
    smart_switches: dict[str, str] | None = None,
    smart_layer_deltas: dict[str, dict[str, float]] | None = None,
    curver_map: dict[str, list] | None = None,
    mesh_map: dict[str, tuple] | None = None,
    physics_offsets: dict | None = None,
    _active_bound_bone_id: str | None = None,
    _bone_space_qtf: QTransform | None = None,
    render_layer_fn: Callable[..., None] | None = None,
    ctx: RenderPassContext | None = None,
) -> None:
    if render_layer_fn is None:
        return
    eff_curvers, eff_meshes = _collect_meshes_and_curvers(
        children,
        frame,
        rest_poses,
        curr_poses,
        curver_map=curver_map,
        mesh_map=mesh_map,
        doc_ref=ctx.doc_ref if ctx is not None else None,
    )

    if parent_layer.animated_layer_order and parent_layer.layer_order_track.keyframes:
        order_str = str(evaluate_track(parent_layer.layer_order_track, frame))
        if order_str:
            by_id = {c.id: c for c in children}
            ordered = [by_id[cid] for cid in order_str.split(",") if cid in by_id]
            for c in children:
                if c not in ordered:
                    ordered.append(c)
            children = ordered

    if getattr(parent_layer, "sort_layers_by_depth", False) and len(children) > 1:
        use_true = bool(getattr(parent_layer, "sort_by_true_distance", False))
        cam_dist = 1000.0
        if use_true:
            def _depth_key(item: tuple[int, Layer]) -> tuple[float, int]:
                idx_c, ch = item
                tf_c = evaluate_layer_transform(ch, frame)
                return (-math.hypot(tf_c.x, tf_c.y, cam_dist - tf_c.z), idx_c)
        else:
            def _depth_key(item: tuple[int, Layer]) -> tuple[float, int]:
                idx_c, ch = item
                return (float(evaluate_layer_transform(ch, frame).z), idx_c)
        children = [ch for _i, ch in sorted(enumerate(children), key=_depth_key)]

    def _call_child(ch: Layer, use_curvers=eff_curvers, use_meshes=eff_meshes) -> None:
        allow_nested = bool(getattr(parent_layer, "allow_nested_control", True)) if isinstance(parent_layer, BoneLayer) else True
        ch_rest = rest_poses if (allow_nested or not isinstance(ch, (BoneLayer, GroupLayer, SwitchLayer))) else None
        ch_curr = curr_poses if (allow_nested or not isinstance(ch, (BoneLayer, GroupLayer, SwitchLayer))) else None
        render_layer_fn(
            painter, ch, frame,
            show_bones=show_bones, selected_bone_id=selected_bone_id,
            rest_poses=ch_rest, curr_poses=ch_curr,
            smart_switches=smart_switches, smart_layer_deltas=smart_layer_deltas,
            curver_map=use_curvers, mesh_map=use_meshes,
            physics_offsets=physics_offsets,
            _active_bound_bone_id=_active_bound_bone_id,
            _bone_space_qtf=_bone_space_qtf,
            ctx=ctx,
        )

    cam_angles = ctx.cam_3d_angles if ctx is not None else (0.0, 0.0)
    if not bool(getattr(parent_layer, "show_masking", True)) or parent_layer.mask_mode not in ("hide_all", "reveal_all") or not children:
        if getattr(parent_layer, "clip_children", False) and len(children) >= 2:
            frame_lyr = children[0]
            _call_child(frame_lyr)
            frame_clip = _collect_mask_clip_path([frame_lyr], frame, rest_poses, curr_poses)
            has_clip = not frame_clip.isEmpty()
            if has_clip:
                painter.save()
                painter.setClipPath(frame_clip, Qt.ClipOperation.IntersectClip)
            for child in children[1:]:
                _call_child(child)
            if has_clip:
                painter.restore()
            return
        has_3d_ang = abs(cam_angles[0]) > 1e-4 or abs(cam_angles[1]) > 1e-4
        if has_3d_ang and not getattr(parent_layer, "face_camera", False) and len(children) > 0:
            y_r = math.radians(cam_angles[0])
            x_r = math.radians(cam_angles[1])
            cos_y, sin_y = math.cos(y_r), math.sin(y_r)
            cos_x, sin_x = math.cos(x_r), math.sin(x_r)
            denom_x = cos_y if abs(cos_y) > 0.35 else (0.35 if cos_y >= 0.0 else -0.35)
            denom_y = cos_x if abs(cos_x) > 0.35 else (0.35 if cos_x >= 0.0 else -0.35)
            child_z_entries = []
            for idx, child in enumerate(children):
                cz = float(evaluate_layer_transform(child, frame).z)
                z_rot_c = cz * cos_y * cos_x
                child_z_entries.append((z_rot_c, idx, cz, child))
            child_z_entries.sort(key=lambda item: (item[0], item[1]))
            for _zrot, _idx, cz, child in child_z_entries:
                px_off = cz * sin_y / denom_x
                py_off = -cz * cos_y * sin_x / denom_y
                has_shift = abs(px_off) > 1e-4 or abs(py_off) > 1e-4
                if has_shift:
                    painter.save()
                    painter.translate(px_off, py_off)
                _call_child(child)
                if has_shift:
                    painter.restore()
            return
        for child in children:
            _call_child(child)
        return

    mask_modes_all = ("mask", "mask_invisible", "subtract_invisible", "clear_add", "clear_add_invisible")
    invisible_mask_modes = ("mask_invisible", "subtract_invisible", "clear_add_invisible")
    mask_layers = [c for c in children if getattr(c, "mask_mode", "none") in mask_modes_all]
    if not mask_layers:
        mask_layers = [children[0]]
    clip_path = QPainterPath()
    for m in mask_layers:
        mm = getattr(m, "mask_mode", "none")
        m_qp = _collect_mask_clip_path([m], frame, rest_poses, curr_poses)
        if m_qp.isEmpty():
            continue
        if mm in ("clear_add", "clear_add_invisible"):
            clip_path = m_qp
        elif mm == "subtract_invisible":
            clip_path = clip_path.subtracted(m_qp) if not clip_path.isEmpty() else QPainterPath()
        else:
            clip_path = m_qp if clip_path.isEmpty() else clip_path.united(m_qp)

    if not clip_path.isEmpty() and (
        bool(getattr(parent_layer, "expand_mask_pixel", False))
        or any(bool(getattr(m, "expand_mask_pixel", False)) for m in mask_layers)
    ):
        from PySide6.QtGui import QPainterPathStroker
        stroker = QPainterPathStroker()
        stroker.setWidth(2.0)
        stroker.setCapStyle(Qt.PenCapStyle.RoundCap)
        stroker.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        clip_path = clip_path.united(stroker.createStroke(clip_path))

    for m in mask_layers:
        if getattr(m, "mask_mode", "none") in invisible_mask_modes:
            continue
        _call_child(m, use_curvers=curver_map, use_meshes=mesh_map)

    painter.save()
    if not clip_path.isEmpty():
        if parent_layer.mask_mode == "hide_all":
            painter.setClipPath(clip_path, Qt.ClipOperation.IntersectClip)
        else:
            inv_path = QPainterPath()
            inv_path.setFillRule(Qt.FillRule.OddEvenFill)
            inv_path.addRect(QRectF(-10000, -10000, 20000, 20000))
            inv_path.addPath(clip_path)
            painter.setClipPath(inv_path, Qt.ClipOperation.IntersectClip)

    for child in children:
        if child in mask_layers or getattr(child, "mask_mode", "none") == "do_not_mask":
            continue
        _call_child(child)
    painter.restore()

    for child in children:
        if child not in mask_layers and getattr(child, "mask_mode", "none") == "do_not_mask":
            _call_child(child)


def render_layer_3d_extrusion(
    painter: QPainter,
    layer: Layer,
    ltf_b,
    doc_w: float,
    doc_h: float,
    z_eff: float,
    eff_yaw: float,
    eff_pitch: float,
    thick_z: float,
    frame: float,
    rest_poses: dict[str, BoneWorldPose] | None,
    curr_poses: dict[str, BoneWorldPose] | None,
    src_poly: QPolygonF,
    render_flat_cb: Callable[[QPainter], None],
) -> QTransform | None:
    """Render true 3D Z-thickness extrusion (back cap + shaded 3D side walls) and return the front-face QTransform."""
    cx, cy = doc_w * 0.5, doc_h * 0.5
    px0 = layer.origin_x if abs(layer.origin_x) > 1e-3 else cx
    py0 = layer.origin_y if abs(layer.origin_y) > 1e-3 else cy
    piv_x, piv_y = px0 + ltf_b.x, py0 + ltf_b.y
    lrx, lry = math.radians(ltf_b.rotate_x), math.radians(ltf_b.rotate_y)
    lcx_r, lsx_r = math.cos(lrx), math.sin(lrx)
    lcy_r, lsy_r = math.cos(lry), math.sin(lry)

    def _proj(cu: float, cv: float, lz: float) -> tuple[float, float, float]:
        dx_l, dy_l = cu - piv_x, cv - piv_y
        y1 = dy_l * lcx_r - lz * lsx_r
        z1 = dy_l * lsx_r + lz * lcx_r
        x2 = dx_l * lcy_r + z1 * lsy_r
        z2 = -dx_l * lsy_r + z1 * lcy_r
        return project_point_3d(piv_x + x2, piv_y + y1, z_eff + z2, cx, cy, eff_yaw, eff_pitch, DEFAULT_FOV)

    def _quad_for_lz(lz: float) -> QTransform | None:
        dst_pts = [
            _proj(cu, cv, lz)[:2]
            for cu, cv in ((0.0, 0.0), (doc_w, 0.0), (doc_w, doc_h), (0.0, doc_h))
        ]
        dst_poly = QPolygonF([QPointF(px, py) for px, py in dst_pts])
        q_p = QTransform()
        return q_p if QTransform.quadToQuad(src_poly, dst_poly, q_p) else None

    half_t = 0.5 * thick_z
    _, _, z_pos = _proj(piv_x, piv_y, half_t)
    _, _, z_neg = _proj(piv_x, piv_y, -half_t)
    lz_near, lz_far = (half_t, -half_t) if z_pos >= z_neg else (-half_t, half_t)

    if isinstance(layer, VectorLayer):
        q2d = QTransform()
        q2d.translate(layer.origin_x + ltf_b.x, layer.origin_y + ltf_b.y)
        q2d.rotate(ltf_b.rotation)
        shx_tr = layer.tracks.get("shear_x")
        shy_tr = layer.tracks.get("shear_y")
        if shx_tr is not None or shy_tr is not None:
            q2d.shear(
                float(evaluate_track(shx_tr, frame)) if shx_tr else 0.0,
                float(evaluate_track(shy_tr, frame)) if shy_tr else 0.0,
            )
        q2d.scale(ltf_b.scale_x, ltf_b.scale_y)
        q2d.translate(-layer.origin_x, -layer.origin_y)

        side_quads: list[tuple[float, QPolygonF, QColor, QPen]] = []
        back_polys: list[tuple[QPolygonF, QColor, QPen]] = []
        f_int = int(frame + 1e-6)
        for vpath in layer.paths:
            if f_int < getattr(vpath, "start_frame", 0) or len(vpath.points) < 2:
                continue
            qp = _build_qpath(vpath, rest_poses, curr_poses, layer.point_tracks, frame, layer=layer)
            if qp.isEmpty():
                continue
            st = vpath.style
            base_col = QColor(st.fill_color if st.fill_enabled else st.stroke_color)
            if not base_col.isValid():
                base_col = QColor("#64748B")
            if st.stroke_enabled:
                s_pen = QPen(QColor(st.stroke_color), max(0.6, min(1.8, float(st.stroke_width) * 0.45)))
            else:
                s_pen = QPen(base_col.darker(160), 0.7)
            s_pen.setCosmetic(True)
            s_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            back_col = base_col.darker(165)

            for sub_poly in q2d.map(qp).toSubpathPolygons():
                n_v = sub_poly.count()
                if n_v < 2:
                    continue
                b_pts: list[QPointF] = []
                for vi in range(n_v):
                    pt_v = sub_poly.at(vi)
                    bx, by, _ = _proj(pt_v.x(), pt_v.y(), lz_far)
                    b_pts.append(QPointF(bx, by))
                if st.fill_enabled and len(b_pts) >= 3:
                    back_polys.append((QPolygonF(b_pts), back_col, s_pen))

                limit_e = n_v if (vpath.closed or (n_v >= 3 and sub_poly.isClosed())) else n_v - 1
                for ei in range(limit_e):
                    p0 = sub_poly.at(ei)
                    p1 = sub_poly.at((ei + 1) % n_v)
                    ex, ey = p1.x() - p0.x(), p1.y() - p0.y()
                    elen = math.hypot(ex, ey)
                    if elen < 1e-3:
                        continue
                    fa = _proj(p0.x(), p0.y(), lz_far)
                    fb = _proj(p1.x(), p1.y(), lz_far)
                    nb = _proj(p1.x(), p1.y(), lz_near)
                    na = _proj(p0.x(), p0.y(), lz_near)
                    z_avg = 0.25 * (fa[2] + fb[2] + nb[2] + na[2])
                    # Directional shading by edge orientation (top/left lighter, bottom/right darker)
                    nx, ny = -ey / elen, ex / elen
                    shade = 0.5 + 0.5 * max(-1.0, min(1.0, nx * -0.55 + ny * -0.83))
                    dark_fac = int(168 - shade * 48)
                    q_col = base_col.darker(dark_fac)
                    quad = QPolygonF([
                        QPointF(fa[0], fa[1]),
                        QPointF(fb[0], fb[1]),
                        QPointF(nb[0], nb[1]),
                        QPointF(na[0], na[1]),
                    ])
                    side_quads.append((z_avg, quad, q_col, s_pen))

        painter.save()
        painter.setOpacity(painter.opacity() * max(0.0, min(1.0, float(ltf_b.opacity))))
        for bp, bcol, bpen in back_polys:
            painter.setPen(bpen)
            painter.setBrush(QBrush(bcol))
            painter.drawPolygon(bp)
        side_quads.sort(key=lambda item: item[0])
        for _za, quad, qcol, qpen in side_quads:
            painter.setPen(qpen)
            painter.setBrush(QBrush(qcol))
            painter.drawPolygon(quad)
        painter.restore()
        return _quad_for_lz(lz_near)

    # Non-Vector layers (ImageLayer, TextLayer, GroupLayer, etc.): cached single-render slices + edge walls
    iw, ih = max(1, int(round(doc_w))), max(1, int(round(doc_h)))
    slice_img = QImage(iw, ih, QImage.Format.Format_ARGB32_Premultiplied)
    slice_img.fill(Qt.GlobalColor.transparent)
    sp = QPainter(slice_img)
    sp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    sp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    render_flat_cb(sp)
    sp.end()

    side_img = slice_img.copy()
    dp = QPainter(side_img)
    dp.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)
    dp.fillRect(side_img.rect(), QColor(15, 23, 42, 95))
    dp.end()

    n_slices = max(4, min(20, int(math.ceil(thick_z / 2.2))))
    for si in range(n_slices):
        t = si / float(n_slices)
        lz = lz_far + (lz_near - lz_far) * t
        q_s = _quad_for_lz(lz)
        if q_s is None:
            continue
        painter.save()
        painter.setTransform(q_s, True)
        painter.drawImage(0, 0, side_img)
        painter.restore()

    return _quad_for_lz(lz_near)
