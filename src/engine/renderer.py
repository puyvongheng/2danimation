"""Document stage renderer facade delegating to modular subsystems in `src.engine.rendering`."""
from __future__ import annotations

import copy
import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QImage, QPainter, QPen, QPolygonF, QTransform

from src.core.interpolation.evaluator import (
    evaluate_camera,
    evaluate_layer_transform,
    evaluate_track,
)
from src.core.math.proj3d import (
    DEFAULT_FOV,
    generate_floor_grid_segments_3d,
    project_layer_quad_3d,
    project_point_3d,
    sort_layers_by_depth_3d,
)
from src.core.model.document import Document
from src.core.model.layers import (
    BoneLayer,
    ImageLayer,
    Layer,
    LightLayer,
    Mesh3DLayer,
    SubtitleLayer,
    SwitchLayer,
    VectorLayer,
    WindLayer,
)
from src.core.rigging.solver import (
    BoneWorldPose,
    compute_audio_bone_angle_offsets,
    solve_bone_layer_poses,
)
from src.engine.rendering import (
    RenderPassContext,
    _apply_media_fx,
    _build_liquid_qpath,
    _build_qpath,
    _collect_mask_clip_path,
    _collect_meshes_and_curvers,
    _draw_bone_overlay,
    _draw_variable_brush_stroke,
    _effective_hidden_edges,
    _get_abr_tinted_qimage,
    _get_cached_image,
    _get_cached_image_lod,
    _get_video_frame_qimage,
    _noisify_qpath,
    _render_mesh3d_layer,
    _render_wind_layer,
    invalidate_image_cache,
    invalidate_layer_fx_cache,
    render_layer_node,
    render_light_layer_3d_gizmo,
)


def _render_layer(
    painter: QPainter,
    layer: Layer,
    frame: float,
    show_bones: bool = True,
    selected_bone_id: str | None = None,
    rest_poses: dict[str, BoneWorldPose] | None = None,
    curr_poses: dict[str, BoneWorldPose] | None = None,
    smart_switches: dict[str, str] | None = None,
    smart_layer_deltas: dict[str, dict[str, float]] | None = None,
    curver_map: dict[str, list] | None = None,
    mesh_map: dict[str, tuple] | None = None,
    physics_offsets: dict | None = None,
    _skip_fx: bool = False,
    _skip_repeat: bool = False,
    _active_bound_bone_id: str | None = None,
    _bone_space_qtf: QTransform | None = None,
    _skip_z_scale: bool = False,
    _skip_matte: bool = False,
    _as_matte_source: bool = False,
    _skip_mask_brush: bool = False,
    _skip_3d_xy_rot: bool = False,
    ctx: RenderPassContext | None = None,
) -> None:
    render_layer_node(
        painter,
        layer,
        frame,
        show_bones=show_bones,
        selected_bone_id=selected_bone_id,
        rest_poses=rest_poses,
        curr_poses=curr_poses,
        smart_switches=smart_switches,
        smart_layer_deltas=smart_layer_deltas,
        curver_map=curver_map,
        mesh_map=mesh_map,
        physics_offsets=physics_offsets,
        _skip_fx=_skip_fx,
        _skip_repeat=_skip_repeat,
        _active_bound_bone_id=_active_bound_bone_id,
        _bone_space_qtf=_bone_space_qtf,
        _skip_z_scale=_skip_z_scale,
        _skip_matte=_skip_matte,
        _as_matte_source=_as_matte_source,
        _skip_mask_brush=_skip_mask_brush,
        _skip_3d_xy_rot=_skip_3d_xy_rot,
        ctx=ctx,
    )


def _collect_branch_ids(root_items: list[Layer], target_fn) -> set[str] | None:
    allowed: set[str] = set()
    found = False

    def _add_desc(node: Layer) -> None:
        allowed.add(node.id)
        for ch in getattr(node, "children", []) or []:
            _add_desc(ch)

    def _walk_b(items: list[Layer], anc: list[str]) -> None:
        nonlocal found
        for it in items:
            if target_fn(it):
                found = True
                for aid in anc:
                    allowed.add(aid)
                _add_desc(it)
            elif getattr(it, "children", None):
                _walk_b(it.children, anc + [it.id])

    _walk_b(root_items, [])
    return allowed if found else None


def _collect_global_wind_layers(layers_list: list[Layer]) -> list[WindLayer]:
    found: list[WindLayer] = []
    for it in layers_list:
        if isinstance(it, WindLayer) and it.visible and getattr(it, "global_wind", False):
            found.append(it)
        if getattr(it, "children", None):
            found.extend(_collect_global_wind_layers(it.children))
    return found


def render_document_frame(
    painter: QPainter,
    doc: Document,
    frame: float,
    show_bones: bool = True,
    onion_skin: bool = False,
    selected_bone_id: str | None = None,
    show_subtitles: bool = False,
    display_quality: str = "full",
    show_fills: bool = True,
    show_strokes: bool = True,
    show_images: bool = True,
    fade_unselected_layers: bool = False,
    selected_layer_id: str | None = None,
    selected_bone_ids: list[str] | set[str] | None = None,
    view_3d_progress: float = 0.0,
    view_3d_pitch: float = 35.0,
    view_3d_yaw: float = -25.0,
    view_3d_explode: float = 0.0,
    view_3d_show_grid: bool = False,
    view_3d_show_planes: bool = False,
    onion_before: int = 2,
    onion_after: int = 1,
    onion_step: int = 1,
    onion_opacity: float = 0.28,
    onion_outlines_only: bool = False,
    onion_colored_fills: bool = True,
    onion_selected_layer_only: bool = False,
    onion_draw_behind: bool = True,
    onion_before_color: str = "#D9383A",
    onion_after_color: str = "#4ADE80",
    pattern_preview: bool = False,
    isolated_group_id: str | None = None,
    layer_slice: tuple[str, str] | None = None,
    draw_stage_bg: bool = True,
    is_export: bool = False,
) -> None:
    """Render the full Document stage at the specified frame."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    if draw_stage_bg and str(doc.background_color).lower() != "transparent" and float(view_3d_progress) <= 0.04:
        painter.fillRect(0, 0, doc.width, doc.height, QColor(doc.background_color))

    cam = evaluate_camera(doc, frame)
    cx, cy = doc.width / 2.0, doc.height / 2.0
    v3d_p = max(0.0, min(1.0, float(view_3d_progress)))
    is_exploded_3d = v3d_p > 1e-4
    is_3d_cam = is_exploded_3d or abs(cam.pitch_x) > 1e-4 or abs(cam.yaw_y) > 1e-4
    if not is_3d_cam:
        for lyr_c in doc.layers:
            if float(getattr(lyr_c, "extrude_3d_depth", 0.0) or 0.0) > 0.2 or (
                isinstance(lyr_c, VectorLayer)
                and getattr(lyr_c, "vector_3d_mode", "none") == "extrude"
                and float(getattr(lyr_c, "vector_3d_depth", 0.0) or 0.0) > 0.2
            ):
                ltf_c = evaluate_layer_transform(lyr_c, frame)
                if abs(ltf_c.rotate_x) > 1e-4 or abs(ltf_c.rotate_y) > 1e-4:
                    is_3d_cam = True
                    break
    eff_yaw = cam.yaw_y + (view_3d_yaw * v3d_p)
    eff_pitch = cam.pitch_x + (view_3d_pitch * v3d_p)

    def _collect_lights(layers_list: list[Layer]) -> list:
        out_l = []
        for l_item in layers_list:
            if isinstance(l_item, LightLayer) and l_item.visible:
                out_l.append(l_item)
            ch_l = getattr(l_item, "children", None)
            if ch_l:
                out_l.extend(_collect_lights(ch_l))
        return out_l

    ctx = RenderPassContext(
        doc_ref=doc,
        display_quality=display_quality,
        show_fills=show_fills,
        show_strokes=show_strokes,
        show_images=show_images,
        fade_unselected=fade_unselected_layers,
        selected_layer_id=selected_layer_id,
        selected_bone_ids=set(selected_bone_ids) if selected_bone_ids else set(),
        is_export=bool(is_export),
        solo_branch_ids=_collect_branch_ids(
            doc.layers,
            lambda l: bool(getattr(l, "solo", False)) and bool(getattr(l, "visible", True)),
        ),
        isolated_branch_ids=(
            _collect_branch_ids(doc.layers, lambda l: l.id == isolated_group_id)
            if isolated_group_id
            else None
        ),
        cam_pre_qtf=painter.worldTransform(),
        cam_3d_angles=(eff_yaw, eff_pitch) if is_3d_cam else (0.0, 0.0),
        in_3d_orbit=bool(is_exploded_3d and v3d_p > 0.04),
        scene_lights=_collect_lights(doc.layers),
    )

    global_wind_layers = _collect_global_wind_layers(doc.layers)

    def _collect_doc_bone_poses(f_val: float) -> tuple[dict[str, BoneWorldPose], dict[str, BoneWorldPose]]:
        r_all: dict[str, BoneWorldPose] = {}
        c_all: dict[str, BoneWorldPose] = {}

        def _walk(layers_list: list[Layer], wind_ancestors: list[WindLayer]) -> None:
            for lyr in layers_list:
                if isinstance(lyr, BoneLayer):
                    ang_offsets = dict(compute_audio_bone_angle_offsets(doc, lyr.id, f_val) or {})
                    turn_bid = getattr(lyr, "camera_turn_bone_id", None)
                    if turn_bid and abs(eff_yaw) > 1e-4:
                        ang_offsets[turn_bid] = ang_offsets.get(turn_bid, 0.0) + (
                            eff_yaw * float(getattr(lyr, "camera_turn_sensitivity", 1.0))
                        )
                    scoped_winds: list[WindLayer] = list(wind_ancestors)
                    seen_wid = {w.id for w in scoped_winds}
                    for gw in global_wind_layers:
                        if gw.id not in seen_wid:
                            seen_wid.add(gw.id)
                            scoped_winds.append(gw)
                    r_all.update(solve_bone_layer_poses(lyr, f_val, use_rest_pose=True))
                    c_all.update(solve_bone_layer_poses(
                        lyr,
                        f_val,
                        use_rest_pose=False,
                        audio_angle_offsets=ang_offsets or None,
                        wind_layers=scoped_winds or None,
                    ))
                if hasattr(lyr, "children") and lyr.children:
                    next_winds = wind_ancestors + ([lyr] if isinstance(lyr, WindLayer) and lyr.visible else [])
                    _walk(lyr.children, next_winds)

        _walk(doc.layers, [])
        return r_all, c_all

    def _render_scene_layers(
        f_val: float,
        alpha_scale: float = 1.0,
        bones_flag: bool = True,
        fills_override: bool | None = None,
        only_layer_id: str | None = None,
    ) -> None:
        if fills_override is not None:
            ctx.show_fills = fills_override
        else:
            ctx.show_fills = show_fills
        if only_layer_id:
            ctx.isolated_branch_ids = _collect_branch_ids(doc.layers, lambda l: l.id == only_layer_id)
        else:
            ctx.isolated_branch_ids = (
                _collect_branch_ids(doc.layers, lambda l: l.id == isolated_group_id)
                if isolated_group_id
                else None
            )
        doc_rest_poses, doc_curr_poses = _collect_doc_bone_poses(f_val)
        d_rest = doc_rest_poses or None
        d_curr = doc_curr_poses or None
        root_layers = list(doc.layers)
        if getattr(doc, "layer_order_track", None) is not None and doc.layer_order_track.keyframes:
            order_str = str(evaluate_track(doc.layer_order_track, f_val))
            if order_str:
                by_id = {lyr.id: lyr for lyr in root_layers}
                ordered = [by_id[cid] for cid in order_str.split(",") if cid in by_id]
                for lyr in root_layers:
                    if lyr not in ordered:
                        ordered.append(lyr)
                root_layers = ordered
        d_curvers, d_meshes = _collect_meshes_and_curvers(root_layers, f_val, d_rest, d_curr)
        render_targets = root_layers
        if layer_slice is not None and not is_3d_cam:
            s_kind, s_id = layer_slice
            s_idx = next((i for i, l in enumerate(root_layers) if l.id == s_id), -1)
            if s_idx >= 0:
                if s_kind == "before":
                    render_targets = root_layers[:s_idx]
                elif s_kind == "only":
                    render_targets = [root_layers[s_idx]]
                elif s_kind == "after":
                    render_targets = root_layers[s_idx + 1 :]

        if not is_3d_cam:
            z_vals = [(evaluate_layer_transform(lyr, f_val).z, idx, lyr) for idx, lyr in enumerate(render_targets)]
            has_z = any(abs(z) > 1e-4 for z, _, _ in z_vals)
            if not has_z:
                for layer in render_targets:
                    imm_cam = bool(getattr(layer, "immune_to_camera", False))
                    imm_dof = bool(getattr(layer, "immune_to_dof", False))
                    painter.save()
                    if not imm_cam:
                        painter.translate(cx, cy)
                        painter.scale(cam.zoom, cam.zoom)
                        painter.rotate(-cam.rotation)
                        painter.translate(-cx - cam.x, -cy - cam.y)
                    if alpha_scale < 1.0:
                        painter.setOpacity(painter.opacity() * alpha_scale)
                    if doc.dof_enabled and not imm_dof:
                        dist_z = max(0.0, abs(0.0 - doc.dof_focus_z) - doc.dof_range)
                        if dist_z > 0.0:
                            painter.setOpacity(painter.opacity() * max(0.32, 1.0 - min(0.65, dist_z * 0.0012)))
                    ctx.stage_root_qtf = painter.worldTransform()
                    render_layer_node(
                        painter,
                        layer,
                        f_val,
                        show_bones=bones_flag,
                        selected_bone_id=selected_bone_id,
                        rest_poses=d_rest,
                        curr_poses=d_curr,
                        curver_map=d_curvers,
                        mesh_map=d_meshes,
                        ctx=ctx,
                    )
                    painter.restore()
                return

            cam_z = 360.0 / max(0.35, min(3.0, float(cam.zoom)))
            z_vals.sort(key=lambda item: (item[0], item[1]))
            for z_val, _idx, layer in z_vals:
                imm_cam = bool(getattr(layer, "immune_to_camera", False))
                imm_dof = bool(getattr(layer, "immune_to_dof", False))
                if not imm_cam and z_val >= cam_z - 15.0:
                    continue
                p_factor = max(0.15, min(2.5, 1.0 / (1.0 - z_val / 1400.0)))
                painter.save()
                if not imm_cam:
                    painter.translate(cx, cy)
                    painter.scale(cam.zoom, cam.zoom)
                    painter.rotate(-cam.rotation)
                    painter.translate(-cx - cam.x * p_factor, -cy - cam.y * p_factor)
                if alpha_scale < 1.0:
                    painter.setOpacity(painter.opacity() * alpha_scale)
                if doc.dof_enabled and not imm_dof:
                    dist_z = max(0.0, abs(z_val - doc.dof_focus_z) - doc.dof_range)
                    if dist_z > 0.0:
                        painter.setOpacity(painter.opacity() * max(0.32, 1.0 - min(0.65, dist_z * 0.0012)))
                ctx.stage_root_qtf = painter.worldTransform()
                render_layer_node(
                    painter,
                    layer,
                    f_val,
                    show_bones=bones_flag,
                    selected_bone_id=selected_bone_id,
                    rest_poses=d_rest,
                    curr_poses=d_curr,
                    curver_map=d_curvers,
                    mesh_map=d_meshes,
                    ctx=ctx,
                )
                painter.restore()
            return

        if is_exploded_3d and view_3d_show_grid and v3d_p > 0.04:
            grid_segs = generate_floor_grid_segments_3d(doc.width, doc.height, eff_yaw, eff_pitch, DEFAULT_FOV)
            painter.save()
            painter.translate(cx, cy)
            painter.scale(cam.zoom, cam.zoom)
            painter.rotate(-cam.rotation)
            painter.translate(-cx - cam.x, -cy - cam.y)
            for (x0_g, y0_g), (x1_g, y1_g), tag in grid_segs:
                if tag == "axis_x":
                    gpen = QPen(QColor(239, 68, 68, int(175 * v3d_p)), 1.6)
                elif tag == "axis_z":
                    gpen = QPen(QColor(56, 189, 248, int(175 * v3d_p)), 1.6)
                else:
                    gpen = QPen(QColor(148, 163, 184, int(75 * v3d_p)), 1.0)
                gpen.setCosmetic(True)
                painter.setPen(gpen)
                painter.drawLine(QPointF(x0_g, y0_g), QPointF(x1_g, y1_g))
            painter.restore()

        render_target_ids = {id(l) for l in render_targets}
        n_layers = max(1, len(root_layers))
        explode_k = max(0.0, float(view_3d_explode)) * 160.0 * v3d_p
        depth_entries: list[tuple[float, float, float, int, Layer]] = []
        for idx, layer in enumerate(root_layers):
            if id(layer) not in render_target_ids:
                continue
            ltf = evaluate_layer_transform(layer, f_val)
            explode_off = (idx - (n_layers - 1) * 0.5) * explode_k if explode_k > 1e-4 else 0.0
            z_eff = ltf.z + explode_off
            if isinstance(layer, Mesh3DLayer):
                depth_entries.append((ltf.x, ltf.y, z_eff, idx, layer))
            else:
                depth_entries.append((cx, cy, z_eff, idx, layer))

        sorted_planes = sort_layers_by_depth_3d(depth_entries, cx, cy, eff_yaw, eff_pitch)
        src_poly = QPolygonF([
            QPointF(0.0, 0.0),
            QPointF(float(doc.width), 0.0),
            QPointF(float(doc.width), float(doc.height)),
            QPointF(0.0, float(doc.height)),
        ])

        for _z_rot, z_eff, _orig_idx, layer in sorted_planes:
            ltf_b = evaluate_layer_transform(layer, f_val)
            thick_z = 0.0
            q_persp: QTransform | None = None
            if isinstance(layer, Mesh3DLayer):
                ax_m, ay_m = ltf_b.x, ltf_b.y
                px_m, py_m, z_rot_m = project_point_3d(ax_m, ay_m, z_eff, cx, cy, eff_yaw, eff_pitch, DEFAULT_FOV)
                sc_m = float(DEFAULT_FOV) / max(120.0, float(DEFAULT_FOV) - z_rot_m)
                q_persp = QTransform()
                q_persp.translate(px_m, py_m)
                q_persp.scale(sc_m, sc_m)
                q_persp.translate(-ax_m, -ay_m)
            else:
                fc_mode = str(getattr(layer, "face_camera_mode", "none"))
                if fc_mode not in ("none", "x_axis", "y_axis", "all_axes"):
                    fc_mode = "y_axis" if bool(getattr(layer, "face_camera", False)) else "none"
                elif fc_mode == "none" and bool(getattr(layer, "face_camera", False)):
                    fc_mode = "y_axis"
                is_angle_sw = isinstance(layer, SwitchLayer) and getattr(layer, "angle_switch_enabled", False)
                if fc_mode != "none" or is_angle_sw:
                    if is_angle_sw and fc_mode == "none":
                        fc_mode = "all_axes"
                    if abs(layer.origin_x) > 1e-3 or abs(layer.origin_y) > 1e-3:
                        ax_b, ay_b = layer.origin_x + ltf_b.x, layer.origin_y + ltf_b.y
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
                    dst_pts = []
                    for cu, cv in ((0.0, 0.0), (float(doc.width), 0.0), (float(doc.width), float(doc.height)), (0.0, float(doc.height))):
                        dx_l, dy_l = cu - ax_b, cv - ay_b
                        y1, z1 = dy_l * cb_p, dy_l * sb_p
                        x2, z2 = dx_l * cb_y + z1 * sb_y, -dx_l * sb_y + z1 * cb_y
                        px_3, py_3, _ = project_point_3d(ax_b + x2, ay_b + y1, z_eff + z2, cx, cy, eff_yaw, eff_pitch, DEFAULT_FOV)
                        dst_pts.append((px_3, py_3))
                    dst_poly = QPolygonF([QPointF(px, py) for px, py in dst_pts])
                    q_persp = QTransform()
                    if not QTransform.quadToQuad(src_poly, dst_poly, q_persp):
                        continue
                else:
                    thick_z = float(getattr(layer, "extrude_3d_depth", 0.0) or 0.0)
                    if isinstance(layer, VectorLayer) and getattr(layer, "vector_3d_mode", "none") == "extrude":
                        thick_z = max(thick_z, float(getattr(layer, "vector_3d_depth", 0.0) or 0.0))
                    if thick_z <= 0.2:
                        has_local_3d = abs(ltf_b.rotate_x) > 1e-4 or abs(ltf_b.rotate_y) > 1e-4
                        if has_local_3d:
                            px0 = layer.origin_x if abs(layer.origin_x) > 1e-3 else cx
                            py0 = layer.origin_y if abs(layer.origin_y) > 1e-3 else cy
                            piv_x, piv_y = px0 + ltf_b.x, py0 + ltf_b.y
                            lrx, lry = math.radians(ltf_b.rotate_x), math.radians(ltf_b.rotate_y)
                            lcx_r, lsx_r = math.cos(lrx), math.sin(lrx)
                            lcy_r, lsy_r = math.cos(lry), math.sin(lry)
                            dst_pts = []
                            for cu, cv in ((0.0, 0.0), (float(doc.width), 0.0), (float(doc.width), float(doc.height)), (0.0, float(doc.height))):
                                dx_l, dy_l = cu - piv_x, cv - piv_y
                                y1, z1 = dy_l * lcx_r, dy_l * lsx_r
                                x2, z2 = dx_l * lcy_r + z1 * lsy_r, -dx_l * lsy_r + z1 * lcy_r
                                px_3, py_3, _ = project_point_3d(piv_x + x2, piv_y + y1, z_eff + z2, cx, cy, eff_yaw, eff_pitch, DEFAULT_FOV)
                                dst_pts.append((px_3, py_3))
                        else:
                            dst_pts, _ = project_layer_quad_3d(doc.width, doc.height, z_eff, cx, cy, eff_yaw, eff_pitch, DEFAULT_FOV)
                        dst_poly = QPolygonF([QPointF(px, py) for px, py in dst_pts])
                        q_persp = QTransform()
                        if not QTransform.quadToQuad(src_poly, dst_poly, q_persp):
                            continue
            painter.save()
            if alpha_scale < 1.0:
                painter.setOpacity(painter.opacity() * alpha_scale)
            if doc.dof_enabled and not bool(getattr(layer, "immune_to_dof", False)):
                dist_z = max(0.0, abs(z_eff - doc.dof_focus_z) - doc.dof_range)
                if dist_z > 0.0:
                    painter.setOpacity(painter.opacity() * max(0.32, 1.0 - min(0.65, dist_z * 0.0012)))
            painter.translate(cx, cy)
            painter.scale(cam.zoom, cam.zoom)
            painter.rotate(-cam.rotation)
            painter.translate(-cx - cam.x, -cy - cam.y)
            if thick_z > 0.2:
                from src.engine.rendering.mesh3d import render_layer_3d_extrusion
                ctx.skip_2d_extrude_ids.add(layer.id)
                q_persp = render_layer_3d_extrusion(
                    painter,
                    layer,
                    ltf_b,
                    float(doc.width),
                    float(doc.height),
                    z_eff,
                    eff_yaw,
                    eff_pitch,
                    thick_z,
                    f_val,
                    d_rest,
                    d_curr,
                    src_poly,
                    lambda sp, _lyr=layer: render_layer_node(
                        sp,
                        _lyr,
                        f_val,
                        show_bones=bones_flag,
                        selected_bone_id=selected_bone_id,
                        rest_poses=d_rest,
                        curr_poses=d_curr,
                        curver_map=d_curvers,
                        mesh_map=d_meshes,
                        _skip_z_scale=True,
                        _skip_3d_xy_rot=True,
                        ctx=ctx,
                    ),
                )
                if q_persp is None:
                    painter.restore()
                    continue
            painter.setTransform(q_persp, True)
            if is_exploded_3d and v3d_p > 0.04 and view_3d_show_planes:
                is_sel = (layer.id == selected_layer_id)
                painter.save()
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(QColor(15, 23, 42, int(22 * v3d_p))))
                painter.drawRoundedRect(QRectF(12, 12, doc.width, doc.height), 6, 6)
                painter.setBrush(QBrush(QColor(255, 255, 255, int((20 if is_sel else 10) * v3d_p))))
                b_pen = QPen(QColor(56, 189, 248, int(220 * v3d_p)) if is_sel else QColor(148, 163, 184, int(110 * v3d_p)), 2.2 if is_sel else 1.2)
                b_pen.setCosmetic(True)
                painter.setPen(b_pen)
                painter.drawRoundedRect(QRectF(0, 0, doc.width, doc.height), 6, 6)
                painter.restore()
            ctx.stage_root_qtf = painter.worldTransform()
            render_layer_node(
                painter,
                layer,
                f_val,
                show_bones=bones_flag,
                selected_bone_id=selected_bone_id,
                rest_poses=d_rest,
                curr_poses=d_curr,
                curver_map=d_curvers,
                mesh_map=d_meshes,
                _skip_z_scale=True,
                _skip_3d_xy_rot=True,
                ctx=ctx,
            )
            painter.restore()

        if is_exploded_3d and v3d_p > 0.04 and alpha_scale >= 0.99:
            cam_dist = 360.0 / max(0.35, min(3.0, float(cam.zoom)))
            cam_len = 135.0
            aspect = float(doc.height) / max(1.0, float(doc.width))
            hw, hh = 96.0, 96.0 * aspect
            ex, ey = cx + float(cam.x), cy + float(cam.y)
            r_roll, r_yaw, r_pitch = math.radians(float(cam.rotation)), math.radians(-float(cam.yaw_y)), math.radians(-float(cam.pitch_x))
            cr, sr = math.cos(r_roll), math.sin(r_roll)
            cyw, syw = math.cos(r_yaw), math.sin(r_yaw)
            cpw, spw = math.cos(r_pitch), math.sin(r_pitch)

            def _cam_proj(lx: float, ly: float, lz: float) -> QPointF:
                x1, y1 = lx * cr - ly * sr, lx * sr + ly * cr
                y2, z2 = y1 * cpw - lz * spw, y1 * spw + lz * cpw
                x3, z3 = x1 * cyw + z2 * syw, -x1 * syw + z2 * cyw
                px, py, _ = project_point_3d(ex + x3, ey + y2, z3, cx, cy, eff_yaw, eff_pitch, DEFAULT_FOV)
                return QPointF(px, py)

            p_apex = _cam_proj(0.0, 0.0, cam_dist)
            p_tl, p_tr, p_br, p_bl = _cam_proj(-hw, -hh, cam_dist - cam_len), _cam_proj(hw, -hh, cam_dist - cam_len), _cam_proj(hw, hh, cam_dist - cam_len), _cam_proj(-hw, hh, cam_dist - cam_len)
            u_l, u_r, u_t = _cam_proj(-hw * 0.56, -hh - 14.0, cam_dist - cam_len), _cam_proj(hw * 0.56, -hh - 14.0, cam_dist - cam_len), _cam_proj(0.0, -hh - 64.0, cam_dist - cam_len)
            s_tl, s_tr, s_br, s_bl = _cam_proj(-hw * 2.2, -hh * 2.2, 0.0), _cam_proj(hw * 2.2, -hh * 2.2, 0.0), _cam_proj(hw * 2.2, hh * 2.2, 0.0), _cam_proj(-hw * 2.2, hh * 2.2, 0.0)

            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.translate(cx, cy)
            painter.scale(cam.zoom, cam.zoom)
            painter.rotate(-cam.rotation)
            painter.translate(-cx - cam.x, -cy - cam.y)
            fpen = QPen(QColor(148, 163, 184, int(90 * v3d_p)), 1.0, Qt.PenStyle.DashLine)
            fpen.setCosmetic(True)
            painter.setPen(fpen)
            for a, b in (
                (p_tl, s_tl), (p_tr, s_tr), (p_br, s_br), (p_bl, s_bl),
                (s_tl, s_tr), (s_tr, s_br), (s_br, s_bl), (s_bl, s_tl),
            ):
                painter.drawLine(a, b)
            rim_pen = QPen(QColor(226, 232, 240, int(190 * v3d_p)), 2.2)
            rim_pen.setCosmetic(True)
            wire_pen = QPen(QColor(15, 23, 42, int(245 * v3d_p)), 1.35)
            wire_pen.setCosmetic(True)
            edges = (
                (p_apex, p_tl), (p_apex, p_tr), (p_apex, p_br), (p_apex, p_bl),
                (p_tl, p_tr), (p_tr, p_br), (p_br, p_bl), (p_bl, p_tl),
            )
            for pen_i in (rim_pen, wire_pen):
                painter.setPen(pen_i)
                for a, b in edges:
                    painter.drawLine(a, b)
            up_pen = QPen(QColor(226, 232, 240, int(180 * v3d_p)), 1.2)
            up_pen.setCosmetic(True)
            painter.setPen(up_pen)
            painter.setBrush(QBrush(QColor(15, 23, 42, int(240 * v3d_p))))
            painter.drawPolygon(QPolygonF([u_l, u_r, u_t]))
            for _z_rot, z_eff_l, _orig_idx, lyr_l in sorted_planes:
                if isinstance(lyr_l, LightLayer) and lyr_l.visible:
                    if ctx.solo_branch_ids is not None and lyr_l.id not in ctx.solo_branch_ids:
                        continue
                    render_light_layer_3d_gizmo(
                        painter,
                        lyr_l,
                        f_val,
                        doc,
                        cx,
                        cy,
                        eff_yaw,
                        eff_pitch,
                        z_eff_l,
                        v3d_p,
                        is_selected=(lyr_l.id == selected_layer_id),
                    )
            painter.restore()

    def _draw_onion_ghosts() -> None:
        step = max(1, int(onion_step))
        n_before = max(0, int(onion_before))
        n_after = max(0, int(onion_after))
        max_a = max(0.05, min(0.95, float(onion_opacity)))
        ghost_frames: list[tuple[float, float, str]] = []
        for idx in range(n_before, 0, -1):
            gf = frame - idx * step
            if gf >= 0:
                ghost_frames.append((gf, max_a * (n_before - idx + 1) / max(1, n_before), onion_before_color))
        for idx in range(n_after, 0, -1):
            gf = frame + idx * step
            if gf <= float(doc.total_frames):
                ghost_frames.append((gf, max_a * (n_after - idx + 1) / max(1, n_after), onion_after_color))
        only_lid = selected_layer_id if onion_selected_layer_only else None
        fills_ov = False if onion_outlines_only else None
        for gf, a, tint_hex in ghost_frames:
            if onion_colored_fills and doc.width > 0 and doc.height > 0:
                g_img = QImage(doc.width, doc.height, QImage.Format.Format_ARGB32_Premultiplied)
                g_img.fill(Qt.GlobalColor.transparent)
                gp = QPainter(g_img)
                try:
                    _prev_p = painter
                    # Render ghost frame in document space
                    gp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                    gp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
                    g_ctx = RenderPassContext(
                        doc_ref=doc,
                        display_quality=display_quality,
                        show_fills=False if onion_outlines_only else show_fills,
                        show_strokes=show_strokes,
                        show_images=show_images,
                        fade_unselected=False,
                        selected_layer_id=selected_layer_id,
                        isolated_branch_ids=_collect_branch_ids(doc.layers, lambda l: l.id == only_lid) if only_lid else ctx.isolated_branch_ids,
                        cam_pre_qtf=gp.worldTransform(),
                    )
                    g_rest, g_curr = _collect_doc_bone_poses(gf)
                    g_curvers, g_meshes = _collect_meshes_and_curvers(doc.layers, gf, g_rest or None, g_curr or None)
                    for lyr in doc.layers:
                        if only_lid and only_lid not in _collect_branch_ids([lyr], lambda l: l.id == only_lid):
                            continue
                        render_layer_node(
                            gp, lyr, gf, show_bones=False, selected_bone_id=None,
                            rest_poses=g_rest or None, curr_poses=g_curr or None,
                            curver_map=g_curvers, mesh_map=g_meshes, ctx=g_ctx,
                        )
                    gp.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)
                    gp.fillRect(0, 0, doc.width, doc.height, QColor(tint_hex))
                finally:
                    if gp.isActive():
                        gp.end()
                painter.save()
                painter.setOpacity(painter.opacity() * a)
                painter.drawImage(0, 0, g_img)
                painter.restore()
            else:
                _render_scene_layers(gf, alpha_scale=a, bones_flag=False, fills_override=fills_ov, only_layer_id=only_lid)

    if onion_skin and onion_draw_behind:
        _draw_onion_ghosts()

    _render_scene_layers(frame, alpha_scale=1.0, bones_flag=show_bones)

    if onion_skin and not onion_draw_behind:
        _draw_onion_ghosts()

    if pattern_preview:
        for tx in (-doc.width, 0, doc.width):
            for ty in (-doc.height, 0, doc.height):
                if tx == 0 and ty == 0:
                    continue
                painter.save()
                painter.translate(float(tx), float(ty))
                _render_scene_layers(frame, alpha_scale=0.85, bones_flag=False)
                painter.restore()

    painter.restore()

    if doc.lighting_tracks:
        dark_tr = doc.lighting_tracks.get("darkness")
        darkness = max(0.0, min(0.92, float(evaluate_track(dark_tr, frame)) if dark_tr else 0.0))
        if darkness > 0.005:
            tr_r = doc.lighting_tracks.get("tint_r")
            tr_g = doc.lighting_tracks.get("tint_g")
            tr_b = doc.lighting_tracks.get("tint_b")
            r = int(max(0, min(255, float(evaluate_track(tr_r, frame)) if tr_r else 10)))
            g = int(max(0, min(255, float(evaluate_track(tr_g, frame)) if tr_g else 16)))
            b = int(max(0, min(255, float(evaluate_track(tr_b, frame)) if tr_b else 42)))
            painter.save()
            painter.fillRect(0, 0, doc.width, doc.height, QColor(r, g, b, int(darkness * 255)))
            painter.restore()

    has_cc_layer = any(isinstance(l, SubtitleLayer) for l in doc.layers)
    if show_subtitles and doc.subtitles and not has_cc_layer:
        f_int = int(frame)
        active_text = next((txt for sf, ef, txt in doc.subtitles if sf <= f_int <= ef), None)
        if active_text:
            painter.save()
            font = QFont("Khmer OS Battambang", max(18, int(doc.height * 0.032)))
            font.setBold(True)
            painter.setFont(font)
            box_w = doc.width * 0.84
            box_h = max(48.0, doc.height * 0.09)
            rect = QRectF((doc.width - box_w) / 2.0, doc.height - box_h - 24.0, box_w, box_h)
            painter.setBrush(QColor(17, 17, 17, 195))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(rect, 10.0, 10.0)
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, active_text)
            painter.restore()


def render_to_qimage(
    doc: Document,
    frame: float,
    show_bones: bool = False,
    show_subtitles: bool = False,
    out_width: int | None = None,
    out_height: int | None = None,
    transparent_bg: bool = False,
    is_export: bool = True,
) -> QImage:
    """Render a single frame offscreen to an RGBA8888 QImage at the target resolution."""
    w = out_width or doc.width
    h = out_height or doc.height
    img = QImage(w, h, QImage.Format.Format_RGBA8888)
    orig_bg = doc.background_color
    if transparent_bg:
        img.fill(Qt.GlobalColor.transparent)
        doc.background_color = "transparent"
    else:
        img.fill(QColor(orig_bg))
    painter = QPainter(img)
    try:
        if w != doc.width or h != doc.height:
            painter.scale(w / max(1, doc.width), h / max(1, doc.height))
        render_document_frame(
            painter,
            doc,
            frame,
            show_bones=show_bones,
            onion_skin=False,
            show_subtitles=show_subtitles,
            is_export=is_export,
        )
    finally:
        painter.end()
        doc.background_color = orig_bg
    return img


def rasterize_layer_to_brush_rgba(
    layer: Layer,
    path_idx: int | None = None,
    frame: float = 0.0,
    size: int = 256,
) -> "np.ndarray | None":
    """Render a selected VectorLayer (or single VectorPath) / ImageLayer into an (H, W, 4) uint8 RGBA stamp."""
    if isinstance(layer, ImageLayer) and layer.image_path:
        src = _get_cached_image(layer.image_path)
        if src is None or src.isNull():
            return None
        qimg = src.convertToFormat(QImage.Format.Format_RGBA8888)
        return np.frombuffer(qimg.constBits(), dtype=np.uint8).reshape((qimg.height(), qimg.width(), 4)).copy()

    if not isinstance(layer, VectorLayer) or not layer.paths:
        return None
    paths = [layer.paths[path_idx]] if (path_idx is not None and 0 <= path_idx < len(layer.paths)) else layer.paths
    xs = [pt.pos.x for vp in paths for pt in vp.points]
    ys = [pt.pos.y for vp in paths for pt in vp.points]
    if not xs or not ys:
        return None
    pad = max(12.0, max((vp.style.stroke_width for vp in paths), default=4.0))
    bx0, by0 = min(xs) - pad, min(ys) - pad
    bw = max(8.0, max(xs) - min(xs) + pad * 2.0)
    bh = max(8.0, max(ys) - min(ys) + pad * 2.0)
    scale = (size - 8) / max(bw, bh)
    iw = max(16, int(round(bw * scale)) + 8)
    ih = max(16, int(round(bh * scale)) + 8)

    clone = VectorLayer(name="BrushSrc", paths=[copy.deepcopy(vp) for vp in paths], visible=True)
    img = QImage(iw, ih, QImage.Format.Format_RGBA8888)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.translate(4.0, 4.0)
    p.scale(scale, scale)
    p.translate(-bx0, -by0)
    _render_layer(p, clone, frame, show_bones=False)
    p.end()
    return np.frombuffer(img.constBits(), dtype=np.uint8).reshape((ih, iw, 4)).copy()


def rasterize_layer_to_brush_alpha(
    layer: Layer,
    path_idx: int | None = None,
    frame: float = 0.0,
    size: int = 256,
) -> "np.ndarray | None":
    """Render a selected VectorLayer (or single VectorPath) / ImageLayer into a tight uint8 alpha mask."""
    arr = rasterize_layer_to_brush_rgba(layer, path_idx=path_idx, frame=frame, size=size)
    if arr is None:
        return None
    alpha = arr[..., 3]
    if isinstance(layer, ImageLayer) and not np.any(alpha < 250):
        lum = (0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]).astype(np.uint8)
        alpha = (255 - lum).astype(np.uint8)
    return alpha


__all__ = [
    "RenderPassContext",
    "_apply_media_fx",
    "_build_liquid_qpath",
    "_build_qpath",
    "_collect_mask_clip_path",
    "_collect_meshes_and_curvers",
    "_draw_bone_overlay",
    "_draw_variable_brush_stroke",
    "_effective_hidden_edges",
    "_get_abr_tinted_qimage",
    "_get_cached_image",
    "_get_cached_image_lod",
    "_get_video_frame_qimage",
    "_noisify_qpath",
    "_render_layer",
    "_render_mesh3d_layer",
    "_render_wind_layer",
    "invalidate_image_cache",
    "invalidate_layer_fx_cache",
    "rasterize_layer_to_brush_alpha",
    "rasterize_layer_to_brush_rgba",
    "render_document_frame",
    "render_to_qimage",
]
