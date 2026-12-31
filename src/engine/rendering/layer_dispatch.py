"""Unified per-layer render pipeline: matte, mask brush, repeat, style FX, and type dispatch."""
from __future__ import annotations

import math
import zlib

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QTransform,
)

from src.core.interpolation.evaluator import evaluate_layer_transform, evaluate_track
from src.core.math.proj3d import DEFAULT_FOV, resolve_angle_switch_view
from src.core.math.vec2 import Vec2
from src.core.model.layers import (
    AudioVisualizerLayer,
    BoneLayer,
    FilterLayer,
    GroupLayer,
    ImageLayer,
    Layer,
    LightLayer,
    Mesh3DLayer,
    ParticleLayer,
    PatchLayer,
    ReferenceLayer,
    SubtitleLayer,
    SwitchLayer,
    TextLayer,
    VectorLayer,
    VideoLayer,
    WindLayer,
)
from src.core.rigging.mesh import parse_grid_mesh_dims
from src.core.rigging.physics import simulate_physics_group
from src.core.rigging.puppet_warp import solve_puppet_mesh_vertices
from src.core.rigging.solver import (
    BoneWorldPose,
    collect_wind_layers_for_target,
    compute_audio_bone_angle_offsets,
    evaluate_smart_bone_overrides,
    evaluate_smart_bone_point_deltas,
    get_layer_bound_bone_at_frame,
    solve_bone_layer_poses,
)
from src.engine.rendering.audio_visualizer import render_audio_visualizer_layer as _ext_render_audio_visualizer_layer
from src.engine.rendering.context import RenderPassContext, _BLEND_MODES
from src.engine.rendering.artistic_fx_vector import (
    VECTOR_NATIVE_ART_STYLES,
    draw_vector_art_style_overlay,
)
from src.engine.rendering.layer_fx import has_layer_style_fx, render_layer_with_style_fx

_CLIP_PATH_CACHE: dict[tuple, QPainterPath] = {}
_CLIP_PATH_CACHE_MAX = 96


def invalidate_clip_path_cache(layer_id: str | None = None) -> None:
    if layer_id is None:
        _CLIP_PATH_CACHE.clear()
    else:
        for k in [k for k in _CLIP_PATH_CACHE if k and k[0] == layer_id]:
            _CLIP_PATH_CACHE.pop(k, None)
from src.engine.rendering.lighting import render_light_layer as _ext_render_light_layer
from src.engine.rendering.media_cache import _apply_media_fx, _apply_toon_effect, _get_cached_image, _get_cached_image_lod, _get_video_frame_qimage
from src.engine.rendering.mesh3d import _render_masked_children, _render_mesh3d_layer
from src.engine.rendering.particles import render_particle_layer as _ext_render_particle_layer
from src.engine.rendering.rig_overlay import _apply_bone_binding_transform, _draw_bone_overlay, _render_wind_layer
from src.engine.rendering.text_renderer import render_text_layer as _ext_render_text_layer
from src.engine.rendering.vector_brushes import _build_qpath
from src.engine.rendering.vector_layer import render_vector_layer


def _render_video_layer(painter: QPainter, layer: VideoLayer, frame: float, ctx: RenderPassContext) -> None:
    doc_fps = float(ctx.doc_ref.fps) if ctx.doc_ref is not None else 24.0
    base_f = max(float(getattr(layer, "start_frame", 0)), float(getattr(layer, "clip_start_frame", 0)))
    rel_f = float(frame) - base_f
    if rel_f < 0.0:
        return
    v_fps = float(getattr(layer, "fps", 24.0) or 24.0)
    src_off = max(0, int(getattr(layer, "source_start_frame", 0)))
    vid_idx = src_off + int(round(rel_f * (v_fps / max(1.0, doc_fps))))
    dur_f = int(getattr(layer, "duration_frames", 0))
    if dur_f > 0:
        if getattr(layer, "loop", False):
            vid_idx = vid_idx % dur_f
        elif vid_idx >= dur_f:
            vid_idx = dur_f - 1
    v_img = _get_video_frame_qimage(layer.video_path, vid_idx) if ctx.show_images else None
    if v_img is not None:
        v_img = _apply_media_fx(v_img, layer, frame, smart_cur_deltas=ctx.smart_cur_deltas)
        w = layer.width if layer.width > 0 else float(v_img.width())
        h = layer.height if layer.height > 0 else float(v_img.height())
        painter.drawImage(QRectF(0.0, 0.0, w, h), v_img)


def _render_subtitle_layer(painter: QPainter, layer: SubtitleLayer, frame: float, ctx: RenderPassContext) -> None:
    if ctx.doc_ref is None or not ctx.doc_ref.subtitles:
        return
    f_int = int(frame)
    active_text = next((txt for sf, ef, txt in ctx.doc_ref.subtitles if sf <= f_int <= ef), None)
    if not active_text:
        return
    painter.save()
    font = QFont(layer.font_family or "Khmer OS Battambang", max(10, int(layer.font_size)))
    font.setBold(True)
    painter.setFont(font)
    w = max(80.0, float(layer.width))
    h = max(36.0, float(layer.height))
    fm = QFontMetricsF(font)
    br = fm.boundingRect(
        QRectF(0.0, 0.0, max(40.0, w - 32.0), 600.0),
        Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
        active_text,
    )
    need_h = max(h, float(br.height()) + 28.0)
    y0 = h - need_h
    rect = QRectF(0.0, y0, w, need_h)
    bg_c = QColor(layer.bg_color or "#111111")
    bg_c.setAlpha(max(0, min(255, int(layer.bg_alpha))))
    painter.setBrush(bg_c)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(rect, 12.0, 12.0)
    painter.setPen(QColor(layer.text_color or "#FFFFFF"))
    painter.drawText(
        QRectF(14.0, y0 + 10.0, max(20.0, w - 28.0), max(20.0, need_h - 20.0)),
        Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
        active_text,
    )
    painter.restore()


def _draw_triangulated_image_mesh(
    painter: QPainter,
    img: QImage,
    w: float,
    h: float,
    r_pts: list[Vec2],
    c_pts: list[Vec2],
    tris: list[tuple[int, int, int]],
) -> None:
    """Render *img* warped across triangles (r_pts -> c_pts) with subpixel seam padding."""
    from PySide6.QtCore import QRect

    n_rp = min(len(r_pts), len(c_pts))
    if n_rp == 0 or not tris:
        painter.drawImage(QRectF(0.0, 0.0, float(w), float(h)), img)
        return
    # Fast-path: when mesh vertices are at rest (<0.05px delta), draw single crisp quad in ~0.2ms
    if all(abs(c_pts[i].x - r_pts[i].x) < 0.05 and abs(c_pts[i].y - r_pts[i].y) < 0.05 for i in range(n_rp)):
        painter.drawImage(QRectF(0.0, 0.0, float(w), float(h)), img)
        return

    iw_i, ih_i = img.width(), img.height()
    iw, ih = float(iw_i), float(ih_i)
    sx_i, sy_i = iw / max(1e-6, w), ih / max(1e-6, h)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    for ia, ib, ic in tris:
        if ia >= n_rp or ib >= n_rp or ic >= n_rp:
            continue
        rx0, ry0 = r_pts[ia].x * sx_i, r_pts[ia].y * sy_i
        rx1, ry1 = r_pts[ib].x * sx_i, r_pts[ib].y * sy_i
        rx2, ry2 = r_pts[ic].x * sx_i, r_pts[ic].y * sy_i
        dx0, dy0 = c_pts[ia].x, c_pts[ia].y
        dx1, dy1 = c_pts[ib].x, c_pts[ib].y
        dx2, dy2 = c_pts[ic].x, c_pts[ic].y
        det = rx0 * (ry1 - ry2) - ry0 * (rx1 - rx2) + (rx1 * ry2 - rx2 * ry1)
        if abs(det) < 1e-6:
            continue
        inv_det = 1.0 / det
        m11 = (dx0 * (ry1 - ry2) + dx1 * (ry2 - ry0) + dx2 * (ry0 - ry1)) * inv_det
        m21 = (dx0 * (rx2 - rx1) + dx1 * (rx0 - rx2) + dx2 * (rx1 - rx0)) * inv_det
        m31 = (dx0 * (rx1 * ry2 - rx2 * ry1) + dx1 * (rx2 * ry0 - rx0 * ry2) + dx2 * (rx0 * ry1 - rx1 * ry0)) * inv_det
        m12 = (dy0 * (ry1 - ry2) + dy1 * (ry2 - ry0) + dy2 * (ry0 - ry1)) * inv_det
        m22 = (dy0 * (rx2 - rx1) + dy1 * (rx0 - rx2) + dy2 * (rx1 - rx0)) * inv_det
        m32 = (dy0 * (rx1 * ry2 - rx2 * ry1) + dy1 * (rx2 * ry0 - rx0 * ry2) + dy2 * (rx0 * ry1 - rx1 * ry0)) * inv_det
        aff = QTransform(m11, m12, m21, m22, m31, m32)
        # Push clip corners outward ~0.45px from triangle centroid to prevent hairline AA seams
        gcx, gcy = (dx0 + dx1 + dx2) / 3.0, (dy0 + dy1 + dy2) / 3.0
        pad_pts = []
        for vx, vy in ((dx0, dy0), (dx1, dy1), (dx2, dy2)):
            ux, uy = vx - gcx, vy - gcy
            ul = math.hypot(ux, uy)
            k = 0.45 / ul if ul > 1e-4 else 0.0
            pad_pts.append((vx + ux * k, vy + uy * k))
        clip_tri = QPainterPath()
        clip_tri.moveTo(pad_pts[0][0], pad_pts[0][1])
        clip_tri.lineTo(pad_pts[1][0], pad_pts[1][1])
        clip_tri.lineTo(pad_pts[2][0], pad_pts[2][1])
        clip_tri.closeSubpath()
        # Tight source sub-rect avoids transforming the entire full-res QImage 300x per frame
        sx0 = max(0, int(math.floor(min(rx0, rx1, rx2))) - 2)
        sy0 = max(0, int(math.floor(min(ry0, ry1, ry2))) - 2)
        sx1 = min(iw_i, int(math.ceil(max(rx0, rx1, rx2))) + 2)
        sy1 = min(ih_i, int(math.ceil(max(ry0, ry1, ry2))) + 2)
        if sx1 <= sx0 or sy1 <= sy0:
            continue
        painter.save()
        painter.setClipPath(clip_tri, Qt.ClipOperation.IntersectClip)
        painter.setTransform(aff, True)
        painter.drawImage(QPointF(float(sx0), float(sy0)), img, QRect(sx0, sy0, sx1 - sx0, sy1 - sy0))
        painter.restore()
    painter.restore()


def _resolve_image_flexi_poses(
    layer: Layer,
    frame: float,
    rest_poses: dict[str, BoneWorldPose] | None,
    curr_poses: dict[str, BoneWorldPose] | None,
    curver_map: dict[str, list] | None = None,
    mesh_map: dict[str, tuple] | None = None,
    in_bone_layer: bool = True,
) -> tuple[dict[str, BoneWorldPose], dict[str, BoneWorldPose]] | None:
    """Return (sub_rest, sub_curr) when ImageLayer should flexi-warp via Bone Strength."""
    if not isinstance(layer, ImageLayer) or not bool(getattr(layer, "warp_using_bones", True)):
        return None
    if not rest_poses or not curr_poses:
        return None
    if curver_map and ((layer.curver_layer_id and curver_map.get(layer.curver_layer_id)) or curver_map.get(f"__auto_for__{layer.id}")):
        return None
    if mesh_map and ((layer.mesh_layer_id and mesh_map.get(layer.mesh_layer_id)) or mesh_map.get(f"__auto_for__{layer.id}")):
        return None
    eff_bid = get_layer_bound_bone_at_frame(layer, frame) or getattr(layer, "bound_bone_id", None)
    if eff_bid:
        if eff_bid not in rest_poses or eff_bid not in curr_poses:
            return None
        desc_ids: set[str] = {eff_bid}
        added = True
        while added:
            added = False
            for bid, pose in rest_poses.items():
                if bid not in desc_ids and pose.bone.parent_id in desc_ids:
                    desc_ids.add(bid)
                    added = True
        if len(desc_ids) <= 1:
            return None
        sub_rest = {bid: rest_poses[bid] for bid in desc_ids if bid in rest_poses}
        sub_curr = {bid: curr_poses[bid] for bid in desc_ids if bid in curr_poses}
        has_child_motion = any(
            bid != eff_bid
            and bid in sub_curr
            and sub_rest[bid].bone.strength > 1e-4
            and (
                sub_rest[bid].origin.distance_to(sub_curr[bid].origin) > 0.1
                or abs(sub_rest[bid].world_angle - sub_curr[bid].world_angle) > 0.1
                or abs(sub_rest[bid].stretch - sub_curr[bid].stretch) > 0.01
            )
            for bid in sub_rest
        )
        if not has_child_motion:
            return None
        return sub_rest, sub_curr
    if not in_bone_layer:
        return None
    has_motion = any(
        bid in curr_poses
        and rest_poses[bid].bone.strength > 1e-4
        and (
            rest_poses[bid].origin.distance_to(curr_poses[bid].origin) > 0.1
            or abs(rest_poses[bid].world_angle - curr_poses[bid].world_angle) > 0.1
            or abs(rest_poses[bid].stretch - curr_poses[bid].stretch) > 0.01
        )
        for bid in rest_poses
    )
    return (rest_poses, curr_poses) if has_motion else None


def _render_image_layer(
    painter: QPainter,
    layer: ImageLayer,
    frame: float,
    curver_map: dict[str, list] | None,
    mesh_map: dict[str, tuple] | None,
    ctx: RenderPassContext,
    rest_poses: dict[str, BoneWorldPose] | None = None,
    curr_poses: dict[str, BoneWorldPose] | None = None,
    _bone_space_qtf: QTransform | None = None,
) -> None:
    if not getattr(layer, "show_images", True) or (not ctx.is_export and getattr(layer, "hide_in_editing", False)):
        return
    img_base = _get_cached_image(layer.image_path) if ctx.show_images else None
    if img_base is None:
        return
    w = layer.width if layer.width > 0 else img_base.width()
    h = layer.height if layer.height > 0 else img_base.height()
    wt_im = painter.worldTransform()
    scr_max = max(
        math.hypot(wt_im.m11(), wt_im.m12()) * float(w),
        math.hypot(wt_im.m21(), wt_im.m22()) * float(h),
    )
    img = _get_cached_image_lod(layer.image_path, scr_max) or img_base
    img = _apply_media_fx(img, layer, frame, smart_cur_deltas=ctx.smart_cur_deltas)
    if getattr(layer, "premultiplied_alpha", False) and img.format() != QImage.Format.Format_ARGB32_Premultiplied:
        img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    if getattr(layer, "toon_effect", False):
        img = _apply_toon_effect(img, layer)

    painter.save()
    painter.setRenderHint(
        QPainter.RenderHint.SmoothPixmapTransform,
        not bool(getattr(layer, "nearest_neighbor", False)),
    )
    warp_ok = bool(getattr(layer, "warp_using_bones", True))
    _flexi_pair = _resolve_image_flexi_poses(layer, frame, rest_poses, curr_poses, curver_map, mesh_map, in_bone_layer=ctx.in_bone_layer)
    _flexi_bone_warp = _flexi_pair is not None
    if getattr(layer, "crop_rect", None) is not None and not _flexi_bone_warp:
        u0, v0, u1, v1 = layer.crop_rect
        painter.setClipRect(QRectF(u0 * w, v0 * h, max(2.0, (u1 - u0) * w), max(2.0, (v1 - v0) * h)), Qt.ClipOperation.IntersectClip)
    c_pairs = (
        (
            curver_map.get(layer.curver_layer_id) if (curver_map and layer.curver_layer_id)
            else (curver_map.get(f"__auto_for__{layer.id}") if curver_map else None)
        )
        if warp_ok
        else None
    )
    m_data = (
        (
            mesh_map.get(layer.mesh_layer_id) if (mesh_map and layer.mesh_layer_id)
            else (mesh_map.get(f"__auto_for__{layer.id}") if mesh_map else None)
        )
        if warp_ok
        else None
    )
    m_layer = ctx.doc_ref.find_layer(layer.mesh_layer_id) if (ctx.doc_ref and layer.mesh_layer_id) else None
    m_has_bone_weights = isinstance(m_layer, VectorLayer) and any(
        pt.bone_weights for vp in m_layer.paths for pt in vp.points
    )
    pm = getattr(layer, "puppet_mesh", None)
    if warp_ok and pm is not None and pm.enabled and pm.pins and pm.triangles:
        use_rest = None if (m_data is not None and m_has_bone_weights) else rest_poses
        use_curr = None if (m_data is not None and m_has_bone_weights) else curr_poses
        p_rest, p_def, p_tris, _ = solve_puppet_mesh_vertices(layer, frame, rest_poses=use_rest, curr_poses=use_curr)
        if p_tris and len(p_rest) == len(p_def):
            final_def = p_def
            if m_data is not None and len(m_data[0]) == len(p_rest) and len(m_data[1]) == len(p_rest):
                r_m, c_m, _ = m_data
                final_def = [
                    Vec2(p_def[i].x + (c_m[i].x - r_m[i].x), p_def[i].y + (c_m[i].y - r_m[i].y))
                    for i in range(len(p_rest))
                ]
            _draw_triangulated_image_mesh(painter, img, float(w), float(h), p_rest, final_def, p_tris)
            painter.restore()
            return
    if m_data is not None and len(m_data[0]) == 4 and len(m_data[1]) == 4:
        r_pts, c_pts, _ = m_data
        src_poly = QPolygonF([QPointF(p.x, p.y) for p in r_pts])
        dst_poly = QPolygonF([QPointF(p.x, p.y) for p in c_pts])
        q_persp = QTransform()
        if QTransform.quadToQuad(src_poly, dst_poly, q_persp):
            painter.save()
            painter.setTransform(q_persp, True)
            painter.drawImage(QRectF(0.0, 0.0, float(w), float(h)), img)
            painter.restore()
        else:
            painter.drawImage(QRectF(0.0, 0.0, float(w), float(h)), img)
    elif m_data is not None and len(m_data[0]) > 4 and len(m_data[0]) == len(m_data[1]):
        r_pts, c_pts, _ = m_data
        m_tris = (
            getattr(m_layer.paths[0], "triangles", None)
            if (isinstance(m_layer, VectorLayer) and m_layer.paths)
            else None
        )
        gdims = parse_grid_mesh_dims(m_layer.paths[0].name) if (isinstance(m_layer, VectorLayer) and m_layer.paths) else None
        if m_tris:
            _draw_triangulated_image_mesh(painter, img, float(w), float(h), r_pts, c_pts, m_tris)
        else:
            if gdims is None:
                n_sq = int(round(math.sqrt(len(r_pts)))) - 1
                gdims = (n_sq, n_sq) if n_sq >= 1 and (n_sq + 1) ** 2 == len(r_pts) else None
            if gdims is not None:
                cols_g, rows_g = gdims
                iw, ih = float(img.width()), float(img.height())
                for r_g in range(rows_g):
                    for c_g in range(cols_g):
                        i00 = r_g * (cols_g + 1) + c_g
                        i10 = i00 + 1
                        i01 = i00 + (cols_g + 1)
                        i11 = i01 + 1
                        src_poly = QPolygonF([QPointF(r_pts[i].x, r_pts[i].y) for i in (i00, i10, i11, i01)])
                        dst_poly = QPolygonF([QPointF(c_pts[i].x, c_pts[i].y) for i in (i00, i10, i11, i01)])
                        q_persp = QTransform()
                        if QTransform.quadToQuad(src_poly, dst_poly, q_persp):
                            src_rect = QRectF(c_g * iw / cols_g, r_g * ih / rows_g, iw / cols_g, ih / rows_g)
                            dst_rect = QRectF(
                                r_pts[i00].x,
                                r_pts[i00].y,
                                max(1.0, r_pts[i10].x - r_pts[i00].x),
                                max(1.0, r_pts[i01].y - r_pts[i00].y),
                            ).adjusted(-0.4, -0.4, 0.4, 0.4)
                            painter.save()
                            painter.setTransform(q_persp, True)
                            painter.drawImage(dst_rect, img, src_rect)
                            painter.restore()
            else:
                painter.drawImage(0, 0, img.scaled(int(w), int(h)))
    elif c_pairs:
        from src.core.rigging.curver import deform_point_by_curver_pairs

        def _local_qt2d(lyr: Layer) -> QTransform:
            t = evaluate_layer_transform(lyr, frame)
            qt = QTransform()
            qt.translate(t.x + lyr.origin_x, t.y + lyr.origin_y)
            qt.rotate(t.rotation)
            qt.scale(t.scale_x, t.scale_y)
            qt.translate(-lyr.origin_x, -lyr.origin_y)
            return qt

        def _world_qt2d(target_id: str) -> QTransform | None:
            if ctx.doc_ref is None:
                return None
            def _walk(lyrs: list[Layer], acc: QTransform) -> QTransform | None:
                for ch in lyrs:
                    cur = _local_qt2d(ch) * acc
                    if ch.id == target_id:
                        return cur
                    if getattr(ch, "children", None):
                        found = _walk(ch.children, cur)
                        if found is not None:
                            return found
                return None
            return _walk(ctx.doc_ref.layers, QTransform())

        c_layer_id = layer.curver_layer_id or (
            curver_map.get(f"__auto_src__{layer.id}", [None])[0] if curver_map else None
        )
        to_curver = QTransform()
        from_curver = QTransform()
        if c_layer_id and ctx.doc_ref is not None:
            w_img = _world_qt2d(layer.id)
            w_curv = _world_qt2d(c_layer_id)
            if w_img is not None and w_curv is not None:
                inv_curv, ok_c = w_curv.inverted()
                if ok_c:
                    to_curver = w_img * inv_curv
                    inv_tc, ok_tc = to_curver.inverted()
                    if ok_tc:
                        from_curver = inv_tc

        cols_g = 18 if getattr(layer, "higher_quality_rendering", False) else 14
        rows_g = cols_g
        iw, ih = float(img.width()), float(img.height())
        wf, hf = float(w), float(h)
        src_pts: list[QPointF] = []
        dst_pts: list[QPointF] = []
        for rg in range(rows_g + 1):
            vy = rg * hf / rows_g
            for cg in range(cols_g + 1):
                vx = cg * wf / cols_g
                src_pts.append(QPointF(vx, vy))
                cp = to_curver.map(QPointF(vx, vy))
                dp = deform_point_by_curver_pairs(Vec2(cp.x(), cp.y()), c_pairs)
                lp = from_curver.map(QPointF(dp.x, dp.y))
                dst_pts.append(lp)

        for rg in range(rows_g):
            for cg in range(cols_g):
                i00 = rg * (cols_g + 1) + cg
                i10 = i00 + 1
                i01 = i00 + (cols_g + 1)
                i11 = i01 + 1
                src_poly = QPolygonF([src_pts[i00], src_pts[i10], src_pts[i11], src_pts[i01]])
                dst_poly = QPolygonF([dst_pts[i00], dst_pts[i10], dst_pts[i11], dst_pts[i01]])
                q_persp = QTransform()
                if QTransform.quadToQuad(src_poly, dst_poly, q_persp):
                    src_rect = QRectF(cg * iw / cols_g, rg * ih / rows_g, iw / cols_g, ih / rows_g)
                    dst_rect = QRectF(
                        src_pts[i00].x(),
                        src_pts[i00].y(),
                        max(1.0, src_pts[i10].x() - src_pts[i00].x()),
                        max(1.0, src_pts[i01].y() - src_pts[i00].y()),
                    ).adjusted(-0.4, -0.4, 0.4, 0.4)
                    painter.save()
                    painter.setTransform(q_persp, True)
                    painter.drawImage(dst_rect, img, src_rect)
                    painter.restore()
    elif _flexi_bone_warp and _flexi_pair is not None:
        from src.core.rigging.solver import deform_points_flexi_by_strength_np

        sub_rest_poses, sub_curr_poses = _flexi_pair

        def _local_qt2d_b(lyr: Layer) -> QTransform:
            t = evaluate_layer_transform(lyr, frame)
            qt = QTransform()
            qt.translate(t.x + lyr.origin_x, t.y + lyr.origin_y)
            qt.rotate(t.rotation)
            qt.scale(t.scale_x, t.scale_y)
            qt.translate(-lyr.origin_x, -lyr.origin_y)
            return qt

        def _walk_to_bone(lyrs: list[Layer], acc: QTransform | None) -> QTransform | None:
            for ch in lyrs:
                if isinstance(ch, BoneLayer):
                    if getattr(ch, "children", None):
                        found = _walk_to_bone(ch.children, QTransform())
                        if found is not None:
                            return found
                    continue
                cur = (_local_qt2d_b(ch) * acc) if acc is not None else None
                if ch.id == layer.id and cur is not None:
                    return cur
                if getattr(ch, "children", None):
                    found = _walk_to_bone(ch.children, cur)
                    if found is not None:
                        return found
            return None

        to_bone = (
            _walk_to_bone(ctx.doc_ref.layers, None)
            if ctx.doc_ref is not None
            else None
        ) or _local_qt2d_b(layer)
        eff_bid_f = get_layer_bound_bone_at_frame(layer, frame) or getattr(layer, "bound_bone_id", None)
        if eff_bid_f and eff_bid_f in sub_rest_poses:
            bp_r = sub_rest_poses[eff_bid_f]
            qm_r = QTransform()
            qm_r.translate(bp_r.origin.x, bp_r.origin.y)
            qm_r.rotate(bp_r.world_angle)
            sxf_r = -1.0 if getattr(bp_r, "flip_h", False) else 1.0
            syf_r = -1.0 if getattr(bp_r, "flip_v", False) else 1.0
            qm_r.scale(bp_r.stretch * sxf_r, bp_r.squash_y * syf_r)
            to_bone = to_bone * qm_r
        inv_bone, ok_b = to_bone.inverted()
        from_bone = inv_bone if ok_b else QTransform()

        iw, ih = float(img.width()), float(img.height())
        wf, hf = float(w), float(h)
        cr = getattr(layer, "crop_rect", None)
        u0, v0, u1, v1 = cr if cr is not None else (0.0, 0.0, 1.0, 1.0)
        x_lo, y_lo, x_hi, y_hi = u0 * wf, v0 * hf, u1 * wf, v1 * hf
        sx_lo, sy_lo, sx_hi, sy_hi = u0 * iw, v0 * ih, u1 * iw, v1 * ih
        cols_n = 20 if getattr(layer, "higher_quality_rendering", False) else 16
        src_pts_b: list[QPointF] = []
        bone_pts: list[tuple[float, float]] = []
        for rg in range(cols_n + 1):
            vy = y_lo + (y_hi - y_lo) * (rg / cols_n)
            for cg in range(cols_n + 1):
                vx = x_lo + (x_hi - x_lo) * (cg / cols_n)
                src_pts_b.append(QPointF(vx, vy))
                bp = to_bone.map(QPointF(vx, vy))
                bone_pts.append((bp.x(), bp.y()))
        import numpy as _np
        bone_np = _np.asarray(bone_pts, dtype=_np.float64)
        def_arr = deform_points_flexi_by_strength_np(bone_np, sub_rest_poses, sub_curr_poses)
        dst_pts_b: list[QPointF] | None = None
        if float(_np.max(_np.abs(def_arr - bone_np))) > 1e-4:
            cand_dst = [from_bone.map(QPointF(float(x), float(y))) for x, y in def_arr]
            if max(max(abs(d.x() - s.x()), abs(d.y() - s.y())) for d, s in zip(cand_dst, src_pts_b)) > 0.15:
                dst_pts_b = cand_dst
        if dst_pts_b is None:
            painter.drawImage(QRectF(0.0, 0.0, float(w), float(h)), img)
        else:
            prev_aa = painter.testRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
            cw_l = max(1e-4, (x_hi - x_lo) / cols_n)
            ch_l = max(1e-4, (y_hi - y_lo) / cols_n)
            cw_s = (sx_hi - sx_lo) / cols_n
            ch_s = (sy_hi - sy_lo) / cols_n
            for rg in range(cols_n):
                for cg in range(cols_n):
                    i00 = rg * (cols_n + 1) + cg
                    i10 = i00 + 1
                    i01 = i00 + (cols_n + 1)
                    i11 = i01 + 1
                    # Fast path for rigid/undeformed grid cell: draw single rect without clipping 2 triangles
                    if all(
                        abs(dst_pts_b[idx_c].x() - src_pts_b[idx_c].x()) <= 0.15
                        and abs(dst_pts_b[idx_c].y() - src_pts_b[idx_c].y()) <= 0.15
                        for idx_c in (i00, i10, i01, i11)
                    ):
                        cx0_l, cy0_l = src_pts_b[i00].x(), src_pts_b[i00].y()
                        cx1_l, cy1_l = src_pts_b[i11].x(), src_pts_b[i11].y()
                        csx0 = sx_lo + ((cx0_l - x_lo) / max(1e-4, x_hi - x_lo)) * (sx_hi - sx_lo)
                        csy0 = sy_lo + ((cy0_l - y_lo) / max(1e-4, y_hi - y_lo)) * (sy_hi - sy_lo)
                        csx1 = sx_lo + ((cx1_l - x_lo) / max(1e-4, x_hi - x_lo)) * (sx_hi - sx_lo)
                        csy1 = sy_lo + ((cy1_l - y_lo) / max(1e-4, y_hi - y_lo)) * (sy_hi - sy_lo)
                        painter.drawImage(
                            QRectF(cx0_l, cy0_l, max(0.5, cx1_l - cx0_l), max(0.5, cy1_l - cy0_l)),
                            img,
                            QRectF(csx0, csy0, max(0.5, csx1 - csx0), max(0.5, csy1 - csy0)),
                        )
                        continue
                    # Pad source & dest rects proportionally so SmoothPixmapTransform never bleeds cell edges
                    pad_l = 1.5
                    dx0 = max(x_lo, src_pts_b[i00].x() - pad_l)
                    dy0 = max(y_lo, src_pts_b[i00].y() - pad_l)
                    dx1 = min(x_hi, src_pts_b[i10].x() + pad_l)
                    dy1 = min(y_hi, src_pts_b[i01].y() + pad_l)
                    sx0 = sx_lo + ((dx0 - x_lo) / max(1e-4, x_hi - x_lo)) * (sx_hi - sx_lo)
                    sy0 = sy_lo + ((dy0 - y_lo) / max(1e-4, y_hi - y_lo)) * (sy_hi - sy_lo)
                    sx1 = sx_lo + ((dx1 - x_lo) / max(1e-4, x_hi - x_lo)) * (sx_hi - sx_lo)
                    sy1 = sy_lo + ((dy1 - y_lo) / max(1e-4, y_hi - y_lo)) * (sy_hi - sy_lo)
                    s_rect_c = QRectF(sx0, sy0, max(0.5, sx1 - sx0), max(0.5, sy1 - sy0))
                    d_rect_c = QRectF(dx0, dy0, max(0.5, dx1 - dx0), max(0.5, dy1 - dy0))
                    for a_i, b_i, c_i in ((i00, i10, i11), (i00, i11, i01)):
                        s0, s1, s2 = src_pts_b[a_i], src_pts_b[b_i], src_pts_b[c_i]
                        d0, d1, d2 = dst_pts_b[a_i], dst_pts_b[b_i], dst_pts_b[c_i]
                        dx1, dy1 = s1.x() - s0.x(), s1.y() - s0.y()
                        dx2, dy2 = s2.x() - s0.x(), s2.y() - s0.y()
                        det = dx1 * dy2 - dx2 * dy1
                        if abs(det) < 1e-6:
                            continue
                        inv_det = 1.0 / det
                        ux1, uy1 = d1.x() - d0.x(), d1.y() - d0.y()
                        ux2, uy2 = d2.x() - d0.x(), d2.y() - d0.y()
                        m11 = (ux1 * dy2 - ux2 * dy1) * inv_det
                        m21 = (ux2 * dx1 - ux1 * dx2) * inv_det
                        m12 = (uy1 * dy2 - uy2 * dy1) * inv_det
                        m22 = (uy2 * dx1 - uy1 * dx2) * inv_det
                        m31 = d0.x() - m11 * s0.x() - m21 * s0.y()
                        m32 = d0.y() - m12 * s0.x() - m22 * s0.y()
                        aff_t = QTransform(m11, m12, m21, m22, m31, m32)
                        cx_t = (d0.x() + d1.x() + d2.x()) / 3.0
                        cy_t = (d0.y() + d1.y() + d2.y()) / 3.0
                        tri_p = QPainterPath()
                        for k_p, pt_d in enumerate((d0, d1, d2)):
                            vx_p, vy_p = pt_d.x() - cx_t, pt_d.y() - cy_t
                            vl_p = math.hypot(vx_p, vy_p)
                            px_p = pt_d.x() + (vx_p / vl_p * 0.9 if vl_p > 1e-5 else 0.0)
                            py_p = pt_d.y() + (vy_p / vl_p * 0.9 if vl_p > 1e-5 else 0.0)
                            if k_p == 0:
                                tri_p.moveTo(px_p, py_p)
                            else:
                                tri_p.lineTo(px_p, py_p)
                        tri_p.closeSubpath()
                        painter.save()
                        painter.setClipPath(tri_p, Qt.ClipOperation.IntersectClip)
                        painter.setTransform(aff_t, True)
                        painter.drawImage(d_rect_c, img, s_rect_c)
                        painter.restore()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, prev_aa)
    else:
        painter.drawImage(QRectF(0.0, 0.0, float(w), float(h)), img)
    painter.restore()


def _render_bone_layer(
    painter: QPainter,
    layer: BoneLayer,
    frame: float,
    show_bones: bool,
    selected_bone_id: str | None,
    rest_poses: dict[str, BoneWorldPose] | None,
    curr_poses: dict[str, BoneWorldPose] | None,
    ctx: RenderPassContext,
) -> None:
    turn_bid = getattr(layer, "camera_turn_bone_id", None)
    cam_turn_offsets: dict[str, float] = {}
    if turn_bid and abs(ctx.cam_3d_angles[0]) > 1e-4:
        cam_turn_offsets[turn_bid] = ctx.cam_3d_angles[0] * float(getattr(layer, "camera_turn_sensitivity", 1.0))

    if rest_poses is not None and curr_poses is not None and all(b.id in rest_poses and b.id in curr_poses for b in layer.bones):
        child_rest = {b.id: rest_poses[b.id] for b in layer.bones}
        child_curr = {b.id: curr_poses[b.id] for b in layer.bones}
    else:
        ang_offsets = dict(compute_audio_bone_angle_offsets(ctx.doc_ref, layer.id, frame) or {})
        for bid, off in cam_turn_offsets.items():
            ang_offsets[bid] = ang_offsets.get(bid, 0.0) + off
        _win_lyrs = collect_wind_layers_for_target(ctx.doc_ref.layers, layer.id) if ctx.doc_ref is not None else []
        child_rest = solve_bone_layer_poses(layer, frame, use_rest_pose=True)
        child_curr = solve_bone_layer_poses(
            layer,
            frame,
            use_rest_pose=False,
            audio_angle_offsets=ang_offsets or None,
            wind_layers=_win_lyrs or None,
        )
    sw_ov, lyr_ov, _ = (
        evaluate_smart_bone_overrides(layer, frame, extra_angle_offsets=cam_turn_offsets or None)
        if layer.smart_actions
        else ({}, {}, {})
    )
    prev_spd = ctx.smart_point_deltas
    prev_in_bone = ctx.in_bone_layer
    ctx.in_bone_layer = True
    ctx.smart_point_deltas = (
        evaluate_smart_bone_point_deltas(layer, frame, extra_angle_offsets=cam_turn_offsets or None)
        if layer.smart_actions
        else {}
    )
    merged_rest = {**(rest_poses or {}), **child_rest}
    merged_curr = {**(curr_poses or {}), **child_curr}
    _render_masked_children(
        painter, layer, layer.children, frame,
        show_bones=show_bones, selected_bone_id=selected_bone_id,
        rest_poses=merged_rest, curr_poses=merged_curr,
        smart_switches=sw_ov or None, smart_layer_deltas=lyr_ov or None,
        _bone_space_qtf=painter.worldTransform(),
        render_layer_fn=render_layer_node,
        ctx=ctx,
    )
    ctx.in_bone_layer = prev_in_bone
    ctx.smart_point_deltas = prev_spd
    if show_bones and getattr(ctx, "outline_pass", None) is None:
        s_labels = {sa.bone_id: sa.name.upper() for sa in layer.smart_actions} if layer.smart_actions else None
        _draw_bone_overlay(
            painter,
            child_curr,
            selected_bone_id=selected_bone_id,
            smart_labels=s_labels,
            selected_bone_ids=ctx.selected_bone_ids,
        )


def _render_text_node(
    painter: QPainter,
    layer: TextLayer,
    frame: float,
    tf,
    ctx: RenderPassContext,
) -> None:
    guide_qp = None
    tp_id = getattr(layer, "text_path_layer_id", None)
    if tp_id and ctx.doc_ref is not None:
        tp_lyr = ctx.doc_ref.find_layer(tp_id)
        if isinstance(tp_lyr, VectorLayer) and tp_lyr.paths:
            raw_qp = _build_qpath(tp_lyr.paths[0], None, None, tp_lyr.point_tracks, frame)
            if not raw_qp.isEmpty():
                dw_t = float(ctx.doc_ref.width)
                dh_t = float(ctx.doc_ref.height)
                ptf = evaluate_layer_transform(tp_lyr, frame)
                qm_p = QTransform()
                px = tp_lyr.origin_x if abs(tp_lyr.origin_x) > 1e-3 else dw_t * 0.5
                py = tp_lyr.origin_y if abs(tp_lyr.origin_y) > 1e-3 else dh_t * 0.5
                qm_p.translate(px + ptf.x, py + ptf.y)
                qm_p.rotate(ptf.rotation)
                qm_p.scale(ptf.scale_x, ptf.scale_y)
                qm_p.translate(-px, -py)

                qm_l = QTransform()
                lx = layer.origin_x if abs(layer.origin_x) > 1e-3 else dw_t * 0.5
                ly = layer.origin_y if abs(layer.origin_y) > 1e-3 else dh_t * 0.5
                qm_l.translate(lx + tf.x, ly + tf.y)
                qm_l.rotate(tf.rotation)
                qm_l.scale(tf.scale_x, tf.scale_y)
                qm_l.translate(-lx, -ly)
                inv_l, ok_l = qm_l.inverted()
                guide_qp = (qm_p * inv_l).map(raw_qp) if ok_l else raw_qp
    _ext_render_text_layer(
        painter,
        layer,
        frame,
        cam_3d_angles=ctx.cam_3d_angles,
        layer_rot_xy=(tf.rotate_x, tf.rotate_y),
        guide_qpath=guide_qp,
        skip_2d_extrude=(layer.id in ctx.skip_2d_extrude_ids),
    )


def _has_only_vector_descendants(layer: Layer, *, is_export: bool = False) -> bool:
    """Return True if *layer* and its visible descendants render purely as VectorLayers."""
    if isinstance(layer, VectorLayer):
        return True
    if isinstance(layer, (GroupLayer, BoneLayer, SwitchLayer)):
        if getattr(layer, "masking_mode", "none") != "none":
            return False
        vis_children = [
            c for c in getattr(layer, "children", ())
            if getattr(c, "visible", True) and (is_export or not getattr(c, "hide_in_editing", False))
        ]
        return bool(vis_children) and all(_has_only_vector_descendants(c, is_export=is_export) for c in vis_children)
    return False


def _collect_unified_vector_path(
    painter: QPainter,
    ctx: RenderPassContext,
    width_px: float,
    render_fn,
    *,
    fast_clip: bool = False,
    cache_key: tuple | None = None,
) -> QPainterPath | None:
    """Collect and combine vector paths from *render_fn* into *painter*'s local space.

    When *fast_clip* is True (clipping masks / interior overlays), merges subpaths
    with `WindingFill` `addPath()` (~100x faster than pairwise `.united()` on dense
    400+ shape vector trees while staying 100% pure resolution-independent vector).
    """
    if cache_key is not None and cache_key in _CLIP_PATH_CACHE:
        return _CLIP_PATH_CACHE[cache_key]

    prev_ol = ctx.outline_pass
    prev_col = getattr(ctx, "outline_collector", None)
    ctx.outline_pass = ("#000000", float(width_px))
    collector: list[QPainterPath] = []
    ctx.outline_collector = collector
    try:
        render_fn(painter)
    finally:
        ctx.outline_pass = prev_ol
        ctx.outline_collector = prev_col
    if not collector:
        return None
    if len(collector) == 1:
        merged = collector[0]
    elif fast_clip:
        merged = QPainterPath()
        merged.setFillRule(Qt.FillRule.WindingFill)
        for p in collector:
            merged.addPath(p)
    else:
        cur = collector
        while len(cur) > 1:
            nxt: list[QPainterPath] = []
            for i in range(0, len(cur), 2):
                if i + 1 < len(cur):
                    nxt.append(cur[i].united(cur[i + 1]))
                else:
                    nxt.append(cur[i])
            cur = nxt
        merged = cur[0]
    inv_wt, ok = painter.worldTransform().inverted()
    if not ok:
        return None
    local_res = inv_wt.map(merged)
    if cache_key is not None:
        if len(_CLIP_PATH_CACHE) >= _CLIP_PATH_CACHE_MAX:
            _CLIP_PATH_CACHE.pop(next(iter(_CLIP_PATH_CACHE)))
        _CLIP_PATH_CACHE[cache_key] = local_res
    return local_res


def _render_pure_vector_silhouette(
    painter: QPainter,
    ctx: RenderPassContext,
    color_str: str,
    width_px: float,
    opacity: float,
    render_fn,
) -> None:
    """Draw a pure-vector silhouette pass; unites paths when opacity < 1.0 to avoid overlap."""
    op = max(0.0, min(1.0, float(opacity)))
    if op <= 0.001:
        return
    if op >= 0.999:
        prev_ol = ctx.outline_pass
        prev_col = getattr(ctx, "outline_collector", None)
        ctx.outline_pass = (color_str, float(width_px))
        ctx.outline_collector = None
        try:
            render_fn(painter)
        finally:
            ctx.outline_pass = prev_ol
            ctx.outline_collector = prev_col
        return

    local_qp = _collect_unified_vector_path(painter, ctx, width_px, render_fn)
    if local_qp is None:
        return
    painter.save()
    painter.setOpacity(painter.opacity() * op)
    painter.setBrush(QBrush(QColor(color_str)))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawPath(local_qp)
    painter.restore()


def _draw_pure_vector_soft_silhouette(
    painter: QPainter,
    ctx: RenderPassContext,
    color_str: str,
    blur_radius: float,
    opacity: float,
    render_fn,
    *,
    use_screen: bool = False,
) -> None:
    """Draw a soft feathered pure-vector silhouette (for soft Drop Shadow & Outer Glow) without QImage."""
    op = max(0.0, min(1.0, float(opacity)))
    if op <= 0.001:
        return
    sil = _collect_unified_vector_path(painter, ctx, 0.0, render_fn)
    if sil is None or sil.isEmpty():
        return
    col = QColor(color_str)
    n_steps = 10
    per_op = 1.0 - (1.0 - min(0.98, op)) ** (1.0 / n_steps)
    painter.save()
    if use_screen:
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
    base_op = painter.opacity()
    max_w = max(1.0, float(blur_radius) * 1.6)
    for i in range(n_steps):
        t = 1.0 - (i / float(n_steps - 1)) if n_steps > 1 else 0.0
        w = max_w * (t ** 1.25)
        painter.setOpacity(base_op * per_op)
        painter.setBrush(QBrush(col))
        if w > 0.05:
            painter.setPen(QPen(col, w * 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        else:
            painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(sil)
    painter.restore()


def _draw_pure_vector_inside_fx(
    painter: QPainter,
    layer: Layer,
    ctx: RenderPassContext,
    render_fn,
    *,
    frame: float = 0.0,
    clip_cache_key: tuple | None = None,
) -> None:
    """Draw all inside Style FX (Fill/Gradient, Art Style, Inner Glow, Shading, Rim) in 100% pure vector."""
    art_st = str(getattr(layer, "art_style", "none") or "none").lower().strip()
    has_art = art_st in VECTOR_NATIVE_ART_STYLES and float(getattr(layer, "art_style_strength", 0.0)) > 0.01
    need_union = bool(
        getattr(layer, "fill_overlay_enabled", False)
        or getattr(layer, "gradient_overlay_enabled", False)
        or getattr(layer, "inner_glow_enabled", False)
        or getattr(layer, "shading_enabled", False)
        or getattr(layer, "rim_light_enabled", False)
    )
    sil = _collect_unified_vector_path(
        painter,
        ctx,
        0.0,
        render_fn,
        fast_clip=not need_union,
        cache_key=clip_cache_key,
    )
    if sil is None or sil.isEmpty():
        return

    if has_art:
        a_seed = (
            zlib.crc32(f"{layer.id}:{int(frame) // max(1, int(getattr(layer, 'art_style_interval', 2)))}".encode("utf-8"))
            if bool(getattr(layer, "art_style_animate", False))
            else zlib.crc32(str(layer.id).encode("utf-8"))
        )
        draw_vector_art_style_overlay(
            painter,
            sil,
            art_st,
            strength=float(getattr(layer, "art_style_strength", 0.72)),
            scale=float(getattr(layer, "art_style_scale", 1.0)),
            seed=a_seed,
            layer_id=layer.id,
            clip_cache_sig=clip_cache_key,
        )

    if getattr(layer, "fill_overlay_enabled", False):
        f_col = QColor(str(getattr(layer, "fill_overlay_color", "#38BDF8") or "#38BDF8"))
        f_op = max(0.0, min(1.0, float(getattr(layer, "fill_overlay_opacity", 0.70))))
        f_mode = str(getattr(layer, "fill_overlay_mode", "normal")).lower()
        painter.save()
        if f_mode in _BLEND_MODES and f_mode != "normal":
            painter.setCompositionMode(_BLEND_MODES[f_mode])
        painter.setOpacity(painter.opacity() * f_op)
        painter.setBrush(QBrush(f_col))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(sil)
        painter.restore()

    if getattr(layer, "gradient_overlay_enabled", False):
        from PySide6.QtGui import QLinearGradient
        br = sil.boundingRect()
        g_ang = math.radians(float(getattr(layer, "gradient_overlay_angle", 90.0)))
        g_op = max(0.0, min(1.0, float(getattr(layer, "gradient_overlay_opacity", 0.65))))
        c0 = QColor(str(getattr(layer, "gradient_overlay_start", "#38BDF8") or "#38BDF8"))
        c1 = QColor(str(getattr(layer, "gradient_overlay_end", "#8B5CF6") or "#8B5CF6"))
        cx_b, cy_b = br.center().x(), br.center().y()
        half = max(10.0, 0.5 * math.hypot(br.width(), br.height()))
        gx, gy = math.cos(g_ang) * half, -math.sin(g_ang) * half
        grad = QLinearGradient(QPointF(cx_b - gx, cy_b - gy), QPointF(cx_b + gx, cy_b + gy))
        grad.setColorAt(0.0, c0)
        grad.setColorAt(1.0, c1)
        painter.save()
        painter.setOpacity(painter.opacity() * g_op)
        painter.setBrush(QBrush(grad))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(sil)
        painter.restore()

    if getattr(layer, "inner_glow_enabled", False):
        ig_rad = max(1.0, float(getattr(layer, "inner_glow_radius", 12.0)))
        ig_int = max(0.0, min(1.5, float(getattr(layer, "inner_glow_intensity", 0.65))))
        ig_col = QColor(str(getattr(layer, "inner_glow_color", "#FFFFFF") or "#FFFFFF"))
        n_steps = 8
        per_op = 1.0 - (1.0 - min(0.98, ig_int)) ** (1.0 / n_steps)
        painter.save()
        painter.setClipPath(sil, Qt.ClipOperation.IntersectClip)
        if ig_col.lightness() >= 90:
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        base_op = painter.opacity()
        for i in range(n_steps):
            t = 1.0 - (i / float(n_steps))
            w = ig_rad * 2.0 * (t ** 1.15)
            painter.setOpacity(base_op * per_op)
            painter.setPen(QPen(ig_col, max(0.5, w), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(sil)
        painter.restore()

    if getattr(layer, "shading_enabled", False):
        sd_off = float(getattr(layer, "shading_offset", 18.0))
        sd_ang = math.radians(float(getattr(layer, "shading_direction", 315.0)))
        sign = -1.0 if bool(getattr(layer, "shading_inverted", False)) else 1.0
        dx = math.cos(sd_ang) * sd_off * sign
        dy = -math.sin(sd_ang) * sd_off * sign
        sd_col = QColor(str(getattr(layer, "shading_color", "#000000") or "#000000"))
        sd_alpha = sd_col.alpha() / 255.0 if sd_col.alpha() < 255 else (155.0 / 255.0)
        sd_col.setAlpha(255)
        sd_blur = float(getattr(layer, "shading_blur", 10.0))
        painter.save()
        if sd_col.lightness() > 140:
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
        painter.setBrush(QBrush(sd_col))
        painter.setPen(Qt.PenStyle.NoPen)
        if sd_blur <= 0.5:
            painter.setOpacity(painter.opacity() * sd_alpha)
            painter.drawPath(sil.subtracted(sil.translated(dx, dy)))
        else:
            n_steps = 8
            per_op = 1.0 - (1.0 - min(0.98, sd_alpha)) ** (1.0 / n_steps)
            base_op = painter.opacity()
            ux, uy = (dx / max(1e-4, abs(sd_off))), (dy / max(1e-4, abs(sd_off)))
            for i in range(n_steps):
                t = (i / float(n_steps - 1)) - 0.5
                step_dx = dx + ux * (sd_blur * 1.3 * t)
                step_dy = dy + uy * (sd_blur * 1.3 * t)
                painter.setOpacity(base_op * per_op)
                painter.drawPath(sil.subtracted(sil.translated(step_dx, step_dy)))
        painter.restore()

    if getattr(layer, "rim_light_enabled", False):
        rl_w = max(1.0, float(getattr(layer, "rim_light_width", 10.0)))
        rl_ang = math.radians(float(getattr(layer, "rim_light_angle", 135.0)))
        rl_int = max(0.0, min(1.5, float(getattr(layer, "rim_light_intensity", 0.85))))
        rl_col = QColor(str(getattr(layer, "rim_light_color", "#FFF3B0") or "#FFF3B0"))
        rl_blur = float(getattr(layer, "rim_light_blur", 8.0))
        dx = -math.cos(rl_ang) * rl_w
        dy = math.sin(rl_ang) * rl_w
        painter.save()
        if rl_col.lightness() >= 80:
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
        painter.setBrush(QBrush(rl_col))
        painter.setPen(Qt.PenStyle.NoPen)
        if rl_blur <= 0.5:
            painter.setOpacity(painter.opacity() * min(1.0, rl_int))
            painter.drawPath(sil.subtracted(sil.translated(dx, dy)))
        else:
            n_steps = 8
            per_op = 1.0 - (1.0 - min(0.98, rl_int)) ** (1.0 / n_steps)
            base_op = painter.opacity()
            ux, uy = -math.cos(rl_ang), math.sin(rl_ang)
            for i in range(n_steps):
                t = (i / float(n_steps - 1)) - 0.5
                w_i = max(0.5, rl_w + rl_blur * 1.2 * t)
                painter.setOpacity(base_op * per_op)
                painter.drawPath(sil.subtracted(sil.translated(ux * w_i, uy * w_i)))
        painter.restore()


def _estimate_layer_local_bounds(
    layer: Layer,
    frame: float,
    rest_poses: dict[str, BoneWorldPose] | None = None,
    curr_poses: dict[str, BoneWorldPose] | None = None,
) -> QRectF | None:
    """Fast local bounding rect for Ground / Contact Shadow placement."""
    if isinstance(layer, VectorLayer):
        xs = [pt.pos.x for vp in layer.paths if int(frame + 1e-6) >= getattr(vp, "start_frame", 0) for pt in vp.points]
        ys = [pt.pos.y for vp in layer.paths if int(frame + 1e-6) >= getattr(vp, "start_frame", 0) for pt in vp.points]
        if xs and ys:
            return QRectF(min(xs), min(ys), max(2.0, max(xs) - min(xs)), max(2.0, max(ys) - min(ys)))
    elif isinstance(layer, ImageLayer):
        if layer.width > 1.0 and layer.height > 1.0:
            return QRectF(0.0, 0.0, float(layer.width), float(layer.height))
    elif isinstance(layer, Mesh3DLayer):
        if layer.vertices:
            xs = [v[0] for v in layer.vertices]
            ys = [v[1] for v in layer.vertices]
            return QRectF(min(xs), min(ys), max(2.0, max(xs) - min(xs)), max(2.0, max(ys) - min(ys)))
    elif isinstance(layer, TextLayer):
        fs = max(12.0, float(getattr(layer, "font_size", 36.0)))
        lines = (layer.text or "").splitlines() or [""]
        mw = max(len(ln) for ln in lines) * fs * 0.55
        mh = len(lines) * fs * 1.25
        return QRectF(0.0, -fs, max(20.0, mw), max(16.0, mh))
    elif hasattr(layer, "children") and layer.children:
        rect: QRectF | None = None
        for ch in layer.children:
            if not getattr(ch, "visible", True):
                continue
            cb = _estimate_layer_local_bounds(ch, frame, rest_poses=rest_poses, curr_poses=curr_poses)
            if cb is not None:
                ctf = evaluate_layer_transform(ch, frame)
                cb = cb.translated(ctf.x, ctf.y)
                bid = get_layer_bound_bone_at_frame(ch, frame) if isinstance(layer, BoneLayer) else None
                if bid and curr_poses and bid in curr_poses:
                    bp = curr_poses[bid]
                    qm = QTransform()
                    qm.translate(bp.origin.x, bp.origin.y)
                    qm.rotate(bp.world_angle)
                    sxf = -1.0 if getattr(bp, "flip_h", False) else 1.0
                    syf = -1.0 if getattr(bp, "flip_v", False) else 1.0
                    qm.scale(bp.stretch * sxf, bp.squash_y * syf)
                    cb = qm.mapRect(cb)
                rect = cb if rect is None else rect.united(cb)
        return rect
    return None


def render_layer_node(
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
    """Render any Layer subclass recursively with matte, mask brush, repeat, and style FX."""
    if ctx is None:
        ctx = RenderPassContext()
    if not layer.visible and not _as_matte_source:
        return
    if not _as_matte_source and ctx.is_export and getattr(layer, "dont_render", False):
        return
    if not _as_matte_source and not ctx.is_export and getattr(layer, "hide_in_editing", False):
        return
    if not _as_matte_source and ctx.solo_branch_ids is not None and layer.id not in ctx.solo_branch_ids:
        return
    cs = getattr(layer, "clip_start_frame", 0)
    ce = getattr(layer, "clip_end_frame", 0)
    if cs > 0 and frame < cs:
        return
    if ce > 0 and frame > ce:
        return
    if not _skip_fx:
        tr_op = layer.tracks.get("opacity")
        op_val = float(evaluate_track(tr_op, frame)) if tr_op is not None else 1.0
        if smart_layer_deltas and layer.id in smart_layer_deltas and "opacity" in smart_layer_deltas[layer.id]:
            op_val = max(0.0, min(1.0, op_val + smart_layer_deltas[layer.id]["opacity"]))
        if op_val <= 0.002:
            return
    if smart_layer_deltas and layer.id in smart_layer_deltas:
        vis_val = smart_layer_deltas[layer.id].get("visible")
        if vis_val is not None and vis_val < 0.5:
            return

    if isinstance(layer, LightLayer):
        if ctx.in_3d_orbit:
            return
        sd = smart_layer_deltas.get(layer.id) if smart_layer_deltas else None
        eqtf: QTransform | None = None
        painter.save()
        if not _skip_fx and layer.blend_mode in _BLEND_MODES and layer.blend_mode != "normal":
            painter.setCompositionMode(_BLEND_MODES[layer.blend_mode])
        if ctx.isolated_branch_ids is not None and layer.id not in ctx.isolated_branch_ids:
            painter.setOpacity(painter.opacity() * 0.16)
        _apply_bone_binding_transform(painter, layer, rest_poses, curr_poses, _active_bound_bone_id, _bone_space_qtf, frame=frame)
        light_base_qtf = ctx.cam_pre_qtf if ctx.cam_pre_qtf is not None else ctx.stage_root_qtf
        if light_base_qtf is not None:
            inv_st, ok_st = light_base_qtf.inverted()
            if ok_st:
                cand_q = painter.worldTransform() * inv_st
                if not cand_q.isIdentity():
                    eqtf = cand_q
            painter.setWorldTransform(light_base_qtf, False)
        _ext_render_light_layer(painter, layer, frame, ctx.doc_ref, smart_deltas=sd, extra_qtf=eqtf)
        painter.restore()
        return

    # Track Matte (Alpha / Inverted Alpha)
    matte_mode = getattr(layer, "matte_mode", "none")
    matte_id = getattr(layer, "matte_layer_id", None)
    if not _skip_matte and matte_mode in ("alpha", "alpha_inv") and matte_id and ctx.doc_ref is not None:
        matte_lyr = ctx.doc_ref.find_layer(matte_id)
        if matte_lyr is not None and matte_lyr is not layer and painter.device() is not None:
            dev = painter.device()
            dpr = max(1.0, float(dev.devicePixelRatioF()))
            pw = max(1, int(round(dev.width() * dpr)))
            ph = max(1, int(round(dev.height() * dpr)))
            src_img = QImage(pw, ph, QImage.Format.Format_ARGB32_Premultiplied)
            src_img.setDevicePixelRatio(dpr)
            src_img.fill(Qt.GlobalColor.transparent)
            src_p = QPainter(src_img)
            src_p.setRenderHints(painter.renderHints())
            src_p.setWorldTransform(painter.worldTransform())
            render_layer_node(
                src_p, layer, frame,
                show_bones=False, selected_bone_id=None,
                rest_poses=rest_poses, curr_poses=curr_poses,
                smart_switches=smart_switches, smart_layer_deltas=smart_layer_deltas,
                curver_map=curver_map, mesh_map=mesh_map,
                physics_offsets=physics_offsets,
                _skip_fx=_skip_fx, _skip_repeat=_skip_repeat,
                _active_bound_bone_id=_active_bound_bone_id,
                _bone_space_qtf=_bone_space_qtf,
                _skip_z_scale=_skip_z_scale,
                _skip_matte=True,
                ctx=ctx,
            )
            src_p.end()

            mat_img = QImage(pw, ph, QImage.Format.Format_ARGB32_Premultiplied)
            mat_img.setDevicePixelRatio(dpr)
            mat_img.fill(Qt.GlobalColor.transparent)
            mat_p = QPainter(mat_img)
            mat_p.setRenderHints(painter.renderHints())
            mat_p.setWorldTransform(painter.worldTransform())
            render_layer_node(
                mat_p, matte_lyr, frame,
                show_bones=False, selected_bone_id=None,
                rest_poses=rest_poses, curr_poses=curr_poses,
                smart_switches=smart_switches, smart_layer_deltas=smart_layer_deltas,
                curver_map=curver_map, mesh_map=mesh_map,
                physics_offsets=physics_offsets,
                _skip_matte=True,
                _as_matte_source=True,
                ctx=ctx,
            )
            mat_p.end()

            comp_p = QPainter(src_img)
            comp_p.setCompositionMode(
                QPainter.CompositionMode.CompositionMode_DestinationIn
                if matte_mode == "alpha"
                else QPainter.CompositionMode.CompositionMode_DestinationOut
            )
            comp_p.drawImage(0, 0, mat_img)
            comp_p.end()

            painter.save()
            painter.resetTransform()
            painter.drawImage(0, 0, src_img)
            painter.restore()
            return

    # Universal Non-Destructive Layer Mask / Soft Eraser Brush
    if not _skip_mask_brush and getattr(layer, "mask_strokes", None) and painter.device() is not None:
        dev = painter.device()
        dpr = max(1.0, float(dev.devicePixelRatioF()))
        pw = max(1, int(round(dev.width() * dpr)))
        ph = max(1, int(round(dev.height() * dpr)))
        src_img = QImage(pw, ph, QImage.Format.Format_ARGB32_Premultiplied)
        src_img.setDevicePixelRatio(dpr)
        src_img.fill(Qt.GlobalColor.transparent)
        src_p = QPainter(src_img)
        src_p.setRenderHints(painter.renderHints())
        src_p.setWorldTransform(painter.worldTransform())
        render_layer_node(
            src_p, layer, frame,
            show_bones=show_bones, selected_bone_id=selected_bone_id,
            rest_poses=rest_poses, curr_poses=curr_poses,
            smart_switches=smart_switches, smart_layer_deltas=smart_layer_deltas,
            curver_map=curver_map, mesh_map=mesh_map,
            physics_offsets=physics_offsets,
            _skip_fx=_skip_fx, _skip_repeat=_skip_repeat,
            _active_bound_bone_id=_active_bound_bone_id,
            _bone_space_qtf=_bone_space_qtf,
            _skip_z_scale=_skip_z_scale,
            _skip_matte=True,
            _as_matte_source=_as_matte_source,
            _skip_mask_brush=True,
            ctx=ctx,
        )
        src_p.end()

        mask_img = QImage(pw, ph, QImage.Format.Format_ARGB32_Premultiplied)
        mask_img.setDevicePixelRatio(dpr)
        mask_img.fill(QColor(255, 255, 255, 255))
        mp = QPainter(mask_img)
        mp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        mp.setWorldTransform(painter.worldTransform())
        _apply_bone_binding_transform(mp, layer, rest_poses, curr_poses, _active_bound_bone_id, _bone_space_qtf, frame=frame)
        tf_m = evaluate_layer_transform(layer, frame)
        if physics_offsets and layer.id in physics_offsets:
            po_m = physics_offsets[layer.id]
            tf_m.x += po_m.dx
            tf_m.y += po_m.dy
            tf_m.rotation += po_m.drot
        sd_m = smart_layer_deltas.get(layer.id) if smart_layer_deltas else None
        if sd_m:
            tf_m.x += sd_m.get("x", 0.0)
            tf_m.y += sd_m.get("y", 0.0)
            tf_m.rotation += sd_m.get("rotation", 0.0)
            tf_m.scale_x += sd_m.get("scale_x", 0.0)
            tf_m.scale_y += sd_m.get("scale_y", 0.0)
        mp.translate(tf_m.x + layer.origin_x, tf_m.y + layer.origin_y)
        mp.rotate(tf_m.rotation)
        mp.scale(tf_m.scale_x, tf_m.scale_y)
        mp.translate(-layer.origin_x, -layer.origin_y)
        mp.setPen(Qt.PenStyle.NoPen)
        for st in layer.mask_strokes:
            if not isinstance(st, (list, tuple)) or len(st) < 4:
                continue
            mx, my = float(st[0]), float(st[1])
            rad = max(1.0, float(st[2]))
            is_erase = bool(st[3])
            softness = max(0.0, min(1.0, float(st[4]) if len(st) > 4 else 0.0))
            opacity = max(0.02, min(1.0, float(st[5]) if len(st) > 5 else 1.0))
            a_max = int(round(opacity * 255))
            mp.setCompositionMode(
                QPainter.CompositionMode.CompositionMode_DestinationOut
                if is_erase
                else QPainter.CompositionMode.CompositionMode_SourceOver
            )
            if softness <= 0.02:
                mp.setBrush(QBrush(QColor(255, 255, 255, a_max)))
            else:
                rg = QRadialGradient(mx, my, rad) if False else None
                from PySide6.QtGui import QRadialGradient as _QRG
                rg = _QRG(mx, my, rad)
                hard_stop = max(0.0, min(0.98, 1.0 - softness))
                rg.setColorAt(0.0, QColor(255, 255, 255, a_max))
                rg.setColorAt(hard_stop, QColor(255, 255, 255, a_max))
                rg.setColorAt(1.0, QColor(255, 255, 255, 0))
                mp.setBrush(QBrush(rg))
            mp.drawEllipse(QPointF(mx, my), rad, rad)
        mp.end()

        comp_p = QPainter(src_img)
        comp_p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        comp_p.drawImage(0, 0, mask_img)
        comp_p.end()

        painter.save()
        painter.resetTransform()
        painter.drawImage(0, 0, src_img)
        painter.restore()
        return

    # Live Repeat (Radial, Grid, Mirror)
    rep_mode = getattr(layer, "repeat_mode", "none")
    if not _skip_repeat and rep_mode in ("radial", "grid", "mirror"):
        doc_w = float(ctx.doc_ref.width) if ctx.doc_ref is not None else 1280.0
        doc_h = float(ctx.doc_ref.height) if ctx.doc_ref is not None else 720.0
        cx_r = layer.origin_x if abs(layer.origin_x) > 1e-3 else doc_w * 0.5
        cy_r = layer.origin_y if abs(layer.origin_y) > 1e-3 else doc_h * 0.5
        kw = dict(
            show_bones=show_bones, selected_bone_id=selected_bone_id,
            rest_poses=rest_poses, curr_poses=curr_poses,
            smart_switches=smart_switches, smart_layer_deltas=smart_layer_deltas,
            curver_map=curver_map, mesh_map=mesh_map, physics_offsets=physics_offsets,
            _skip_fx=_skip_fx, _skip_repeat=True, ctx=ctx,
        )
        if rep_mode == "radial":
            cnt = max(2, min(64, int(getattr(layer, "repeat_count", 8))))
            rad = float(getattr(layer, "repeat_radius", 0.0))
            for i in range(cnt):
                painter.save()
                painter.translate(cx_r, cy_r)
                painter.rotate(i * (360.0 / cnt))
                painter.translate(-cx_r, -cy_r - rad)
                render_layer_node(painter, layer, frame, **kw)
                painter.restore()
            return
        if rep_mode == "grid":
            cols = max(1, min(20, int(getattr(layer, "repeat_cols", 3))))
            rows = max(1, min(20, int(getattr(layer, "repeat_rows", 3))))
            sx = float(getattr(layer, "repeat_spacing_x", 160.0))
            sy = float(getattr(layer, "repeat_spacing_y", 160.0))
            for r in range(rows):
                for c in range(cols):
                    painter.save()
                    painter.translate(c * sx, r * sy)
                    render_layer_node(painter, layer, frame, **kw)
                    painter.restore()
            return
        if rep_mode == "mirror":
            axis = str(getattr(layer, "repeat_mirror_axis", "x"))
            render_layer_node(painter, layer, frame, **kw)
            if axis in ("x", "both"):
                painter.save()
                painter.translate(cx_r, cy_r)
                painter.scale(-1.0, 1.0)
                painter.translate(-cx_r, -cy_r)
                render_layer_node(painter, layer, frame, **kw)
                painter.restore()
            if axis in ("y", "both"):
                painter.save()
                painter.translate(cx_r, cy_r)
                painter.scale(1.0, -1.0)
                painter.translate(-cx_r, -cy_r)
                render_layer_node(painter, layer, frame, **kw)
                painter.restore()
            if axis == "both":
                painter.save()
                painter.translate(cx_r, cy_r)
                painter.scale(-1.0, -1.0)
                painter.translate(-cx_r, -cy_r)
                render_layer_node(painter, layer, frame, **kw)
                painter.restore()
            return

    # Motion Blur
    if not _skip_fx and layer.motion_blur and frame > 0.5:
        for dt, alpha_m in [(-1.0, 0.18), (-0.5, 0.30)]:
            painter.save()
            painter.setOpacity(painter.opacity() * alpha_m)
            render_layer_node(
                painter, layer, max(0.0, frame + dt),
                show_bones=False, selected_bone_id=None,
                rest_poses=rest_poses, curr_poses=curr_poses,
                smart_switches=smart_switches, smart_layer_deltas=smart_layer_deltas,
                curver_map=curver_map, mesh_map=mesh_map, physics_offsets=physics_offsets,
                _skip_fx=True, ctx=ctx,
            )
            painter.restore()

    # Evaluate animated Layer Settings / Effects tracks on *layer* for *frame*
    _anim_skip_props = {"x", "y", "z", "rotation", "scale_x", "scale_y", "opacity", "orient_angle_offset"}
    _saved_track_attrs: list[tuple[str, object]] = []
    if not _skip_fx and getattr(layer, "tracks", None):
        for _tk, _tr in layer.tracks.items():
            if _tk in _anim_skip_props or not _tr.keyframes or not hasattr(layer, _tk):
                continue
            _cur_attr = getattr(layer, _tk)
            _eval_v = evaluate_track(_tr, frame)
            _saved_track_attrs.append((_tk, _cur_attr))
            if isinstance(_cur_attr, bool):
                setattr(layer, _tk, bool(round(float(_eval_v))) if isinstance(_eval_v, (int, float)) else bool(_eval_v))
            elif isinstance(_cur_attr, int):
                setattr(layer, _tk, int(round(float(_eval_v))) if isinstance(_eval_v, (int, float)) else _eval_v)
            elif isinstance(_cur_attr, float) and isinstance(_eval_v, (int, float)):
                setattr(layer, _tk, float(_eval_v))
            else:
                setattr(layer, _tk, _eval_v)
    if not layer.visible and not (ctx.isolated_branch_ids and layer.id in ctx.isolated_branch_ids):
        for _tk, _old_a in _saved_track_attrs:
            setattr(layer, _tk, _old_a)
        return

    _vec_inside_fn = None
    # Layer Style FX & Perspective Shadow (unified offscreen pass)
    if ctx.display_quality == "full" and not _skip_fx:
        if layer.perspective_shadow:
            ps_scale = max(0.1, float(getattr(layer, "perspective_shadow_scale", 1.0)))
            ps_shear = float(getattr(layer, "perspective_shadow_shear", 0.0))
            ps_blur = max(0.0, float(getattr(layer, "perspective_shadow_blur", 8.9)))
            painter.save()
            painter.translate(24.0, 45.0)
            painter.scale(1.0, 0.35 * ps_scale)
            painter.shear(-0.35 + ps_shear, 0.0)
            blur_alpha = max(0.08, 0.22 / (1.0 + ps_blur * 0.03))
            painter.setOpacity(painter.opacity() * blur_alpha)
            render_layer_node(
                painter, layer, frame,
                show_bones=False, selected_bone_id=None,
                rest_poses=rest_poses, curr_poses=curr_poses,
                smart_switches=smart_switches, smart_layer_deltas=smart_layer_deltas,
                curver_map=curver_map, mesh_map=mesh_map, physics_offsets=physics_offsets,
                _skip_fx=True, ctx=ctx,
            )
            painter.restore()
        if getattr(ctx, "outline_pass", None) is not None and not isinstance(layer, (VectorLayer, GroupLayer, BoneLayer, SwitchLayer)):
            return
        is_vec_desc = _has_only_vector_descendants(layer, is_export=ctx.is_export)
        layer_fx_on = bool(getattr(layer, "show_layer_effects", True))
        can_vec_outline = (
            layer_fx_on
            and bool(getattr(layer, "outline_enabled", False))
            and float(getattr(layer, "outline_width", 5.0)) > 0.2
            and float(getattr(layer, "outline_opacity", 1.0)) > 0.001
            and float(getattr(layer, "layer_blur", 0.0)) <= 0.5
            and is_vec_desc
        )
        can_vec_hard_shadow = (
            layer_fx_on
            and bool(getattr(layer, "drop_shadow", False))
            and float(getattr(layer, "shadow_blur", 12.0)) <= 0.5
            and float(getattr(layer, "layer_blur", 0.0)) <= 0.5
            and is_vec_desc
        )
        can_vec_fill_ov = layer_fx_on and bool(getattr(layer, "fill_overlay_enabled", False)) and is_vec_desc
        can_vec_grad_ov = layer_fx_on and bool(getattr(layer, "gradient_overlay_enabled", False)) and is_vec_desc
        can_vec_hard_shading = (
            layer_fx_on
            and bool(getattr(layer, "shading_enabled", False))
            and float(getattr(layer, "shading_blur", 10.0)) <= 0.5
            and int(getattr(layer, "auto_shading_threshold", 0)) <= 0
            and abs(float(getattr(layer, "shading_contraction", 0.0))) <= 0.5
            and is_vec_desc
        )
        can_vec_hard_rim = layer_fx_on and bool(getattr(layer, "rim_light_enabled", False)) and float(getattr(layer, "rim_light_blur", 8.0)) <= 0.5 and is_vec_desc
        _art_id_chk = str(getattr(layer, "art_style", "none") or "none").lower().strip()
        can_vec_art_style = (
            layer_fx_on
            and _art_id_chk in VECTOR_NATIVE_ART_STYLES
            and float(getattr(layer, "art_style_strength", 0.0)) > 0.01
            and is_vec_desc
        )
        has_vec_inside = can_vec_fill_ov or can_vec_grad_ov or can_vec_hard_shading or can_vec_hard_rim or can_vec_art_style
        pure_vec_only = (
            (can_vec_outline or can_vec_hard_shadow or has_vec_inside)
            and (not getattr(layer, "outline_enabled", False) or can_vec_outline)
            and (not getattr(layer, "drop_shadow", False) or can_vec_hard_shadow)
            and (not getattr(layer, "shading_enabled", False) or can_vec_hard_shading)
            and (not getattr(layer, "rim_light_enabled", False) or can_vec_hard_rim)
            and float(getattr(layer, "layer_blur", 0.0)) <= 0.5
            and float(getattr(layer, "backdrop_blur", 0.0)) <= 0.5
            and int(getattr(layer, "comp_noise", 0)) <= 0
            and int(getattr(layer, "pixelation", 0)) <= 1
            and (_art_id_chk in ("", "none") or can_vec_art_style)
            and str(getattr(layer, "blend_mode", "normal")) == "normal"
            and not (
                getattr(layer, "outer_glow_enabled", False)
                or getattr(layer, "inner_glow_enabled", False)
            )
        )
        def _run_raw_vector_node(sp: QPainter) -> None:
            render_layer_node(
                sp, layer, frame,
                show_bones=False, selected_bone_id=None,
                rest_poses=rest_poses, curr_poses=curr_poses,
                smart_switches=smart_switches, smart_layer_deltas=smart_layer_deltas,
                curver_map=curver_map, mesh_map=mesh_map, physics_offsets=physics_offsets,
                _skip_fx=True, _skip_repeat=True,
                _active_bound_bone_id=_active_bound_bone_id,
                _bone_space_qtf=_bone_space_qtf,
                _skip_z_scale=_skip_z_scale,
                ctx=ctx,
            )

        if pure_vec_only:
            if can_vec_hard_shadow:
                sh_off = float(getattr(layer, "shadow_offset", 14.0))
                sh_ang = math.radians(float(getattr(layer, "shadow_direction", -45.0)))
                sh_op = max(0.0, min(1.0, float(getattr(layer, "shadow_opacity", 0.45))))
                sh_col = str(getattr(layer, "shadow_color", "#000000") or "#000000")
                sh_dx = math.cos(sh_ang) * sh_off
                sh_dy = -math.sin(sh_ang) * sh_off
                painter.save()
                painter.translate(sh_dx, sh_dy)
                _render_pure_vector_silhouette(painter, ctx, sh_col, 0.0, sh_op, _run_raw_vector_node)
                painter.restore()
            if can_vec_outline:
                _render_pure_vector_silhouette(
                    painter,
                    ctx,
                    str(getattr(layer, "outline_color", "#FFFFFF") or "#FFFFFF"),
                    float(getattr(layer, "outline_width", 5.0)),
                    float(getattr(layer, "outline_opacity", 1.0)),
                    _run_raw_vector_node,
                )
            if has_vec_inside:
                _need_exact_union = bool(
                    can_vec_fill_ov or can_vec_grad_ov or can_vec_hard_shading or can_vec_hard_rim
                )
                _vec_clip_key = None
                if isinstance(layer, VectorLayer) and not getattr(layer, "point_tracks", None) and not _active_bound_bone_id:
                    _tf_ck = evaluate_layer_transform(layer, frame)
                    _vec_clip_key = (
                        layer.id,
                        len(layer.paths),
                        id(layer.paths),
                        round(_tf_ck.x, 1),
                        round(_tf_ck.y, 1),
                        round(_tf_ck.rotation, 2),
                        round(_tf_ck.scale_x, 3),
                        round(_tf_ck.scale_y, 3),
                        round(layer.origin_x, 1),
                        round(layer.origin_y, 1),
                        _need_exact_union,
                    )
                _vec_inside_fn = lambda sp, _fr=frame, _ck=_vec_clip_key: _draw_pure_vector_inside_fx(
                    sp, layer, ctx, _run_raw_vector_node, frame=_fr, clip_cache_key=_ck
                )
        if layer_fx_on and has_layer_style_fx(layer) and not pure_vec_only:
            doc_w = max(16, int(getattr(ctx.doc_ref, "width", 1280)))
            doc_h = max(16, int(getattr(ctx.doc_ref, "height", 720)))
            tf_fx = evaluate_layer_transform(layer, frame)
            if physics_offsets and layer.id in physics_offsets:
                po_fx = physics_offsets[layer.id]
                tf_fx.x += po_fx.dx
                tf_fx.y += po_fx.dy
                tf_fx.rotation += po_fx.drot
            sd_fx = smart_layer_deltas.get(layer.id) if smart_layer_deltas else None
            if sd_fx:
                tf_fx.x += sd_fx.get("x", 0.0)
                tf_fx.y += sd_fx.get("y", 0.0)
                tf_fx.z += sd_fx.get("z", 0.0)
                tf_fx.rotation += sd_fx.get("rotation", 0.0)
                tf_fx.scale_x += sd_fx.get("scale_x", 0.0)
                tf_fx.scale_y += sd_fx.get("scale_y", 0.0)
                tf_fx.opacity += sd_fx.get("opacity", 0.0)
            style_sig = (
                bool(getattr(layer, "drop_shadow", False)),
                float(getattr(layer, "shadow_offset", 14.0)),
                float(getattr(layer, "shadow_blur", 12.0)),
                float(getattr(layer, "shadow_direction", -45.0)),
                float(getattr(layer, "shadow_opacity", 0.45)),
                str(getattr(layer, "shadow_color", "#000000")),
                float(getattr(layer, "layer_blur", 0.0)),
                bool(getattr(layer, "shading_enabled", False)),
                float(getattr(layer, "shading_offset", 18.0)),
                float(getattr(layer, "shading_direction", 315.0)),
                bool(getattr(layer, "shading_inverted", False)),
                str(getattr(layer, "shading_color", "#000000")),
                float(getattr(layer, "shading_blur", 10.0)),
                float(getattr(layer, "shading_contraction", 0.0)),
                bool(getattr(layer, "outline_enabled", False)),
                float(getattr(layer, "outline_width", 5.0)),
                str(getattr(layer, "outline_color", "#FFFFFF")),
                float(getattr(layer, "outline_opacity", 1.0)),
                bool(getattr(layer, "fill_overlay_enabled", False)),
                str(getattr(layer, "fill_overlay_color", "#38BDF8")),
                float(getattr(layer, "fill_overlay_opacity", 0.70)),
                str(getattr(layer, "fill_overlay_mode", "normal")),
                bool(getattr(layer, "gradient_overlay_enabled", False)),
                float(getattr(layer, "gradient_overlay_angle", 90.0)),
                str(getattr(layer, "gradient_overlay_start", "#38BDF8")),
                str(getattr(layer, "gradient_overlay_end", "#8B5CF6")),
                float(getattr(layer, "gradient_overlay_opacity", 0.65)),
                bool(getattr(layer, "outer_glow_enabled", False)),
                float(getattr(layer, "outer_glow_radius", 18.0)),
                float(getattr(layer, "outer_glow_intensity", 0.85)),
                str(getattr(layer, "outer_glow_color", "#38BDF8")),
                bool(getattr(layer, "rim_light_enabled", False)),
                float(getattr(layer, "rim_light_width", 10.0)),
                float(getattr(layer, "rim_light_angle", 135.0)),
                float(getattr(layer, "rim_light_blur", 8.0)),
                float(getattr(layer, "rim_light_intensity", 0.85)),
                str(getattr(layer, "rim_light_color", "#FFF3B0")),
                bool(getattr(layer, "inner_glow_enabled", False)),
                float(getattr(layer, "inner_glow_radius", 12.0)),
                float(getattr(layer, "inner_glow_intensity", 0.65)),
                str(getattr(layer, "inner_glow_color", "#FFFFFF")),
                str(getattr(layer, "blend_mode", "normal")),
                int(getattr(layer, "auto_shading_threshold", 0)),
                int(getattr(layer, "comp_noise", 0)),
                int(getattr(layer, "pixelation", 0)),
                bool(getattr(layer, "art_noise_color", False)),
                str(getattr(layer, "art_style", "none") or "none").lower().strip(),
                round(float(getattr(layer, "art_style_strength", 0.72)), 3),
                round(float(getattr(layer, "art_style_scale", 1.0)), 3),
                bool(getattr(layer, "art_style_animate", False)),
                int(getattr(layer, "art_style_interval", 2)),
                int(frame) if int(getattr(layer, "comp_noise", 0)) > 0 else 0,
                (
                    int(frame) // max(1, int(getattr(layer, "art_style_interval", 2)))
                    if (
                        bool(getattr(layer, "art_style_animate", False))
                        and str(getattr(layer, "art_style", "none") or "none").lower().strip() not in ("", "none")
                    )
                    else 0
                ),
            )
            if isinstance(layer, VectorLayer):
                content_sig = (
                    len(layer.paths),
                    tuple(
                        (
                            vp.id,
                            len(vp.points),
                            round(vp.points[0].pos.x, 1) if vp.points else 0.0,
                            round(vp.points[-1].pos.y, 1) if vp.points else 0.0,
                            vp.style.fill_color,
                            vp.style.stroke_color,
                            round(float(vp.style.stroke_width), 2),
                            round(float(vp.style.opacity), 3),
                        )
                        for vp in layer.paths
                    ),
                    ctx.show_fills,
                    ctx.show_strokes,
                    bool(getattr(layer, "scale_compensation", True)),
                    bool(getattr(layer, "gap_filling", False)),
                    bool(getattr(layer, "antialiasing", True)),
                    bool(getattr(layer, "show_brushes", True)),
                    bool(getattr(layer, "show_shape_effects", True)),
                    bool(getattr(layer, "liquid_shapes_enabled", False)),
                )
            elif isinstance(layer, TextLayer):
                content_sig = (
                    layer.text,
                    layer.font_family,
                    float(layer.font_size),
                    bool(getattr(layer, "bold", True)),
                    bool(getattr(layer, "italic", False)),
                    str(getattr(layer, "align", "left")),
                    str(getattr(layer, "text_color", "#FFFFFF")),
                    str(getattr(layer, "outline_color", "#1A1A2E")),
                    float(getattr(layer, "outline_width", 0.0)),
                    float(getattr(layer, "letter_spacing", 0.0)),
                    float(getattr(layer, "line_spacing", 1.2)),
                    bool(getattr(layer, "gradient_enabled", False)),
                    str(getattr(layer, "gradient_color_end", "#38BDF8")),
                    float(getattr(layer, "gradient_angle", 0.0)),
                    str(getattr(layer, "motion_mode", "typing")),
                    int(getattr(layer, "typing_start_frame", 0)),
                    int(getattr(layer, "end_frame", -1)),
                    float(getattr(layer, "typing_speed", 0.5)),
                    bool(getattr(layer, "box_enabled", False)),
                    str(getattr(layer, "box_style", "solid")),
                    str(getattr(layer, "box_color", "#0F172A")),
                    int(getattr(layer, "box_alpha", 215)),
                    str(getattr(layer, "box_border_color", "#38BDF8")),
                    float(getattr(layer, "box_border_width", 1.8)),
                    str(getattr(layer, "text_style_preset", "none")),
                    str(getattr(layer, "text_extrude_color", "")),
                    float(getattr(layer, "extrude_3d_depth", 0.0)),
                    str(getattr(layer, "text_glow_color", "")),
                    float(getattr(layer, "text_glow_radius", 0.0)),
                    float(getattr(layer, "text_rgb_split", 0.0)),
                    bool(getattr(layer, "text_hollow", False)),
                    getattr(layer, "text_path_layer_id", None),
                    float(getattr(layer, "path_offset", 0.0)),
                    round(frame, 2) if str(getattr(layer, "motion_mode", "none")) not in ("", "none") else 0,
                )
            elif isinstance(layer, ImageLayer):
                content_sig = (
                    layer.image_path,
                    float(layer.width),
                    float(layer.height),
                    tuple(round(float(v), 4) for v in layer.crop_rect) if getattr(layer, "crop_rect", None) else None,
                    ctx.show_images,
                    bool(getattr(layer, "warp_using_bones", True)),
                    bool(getattr(layer, "nearest_neighbor", False)),
                    bool(getattr(layer, "premultiplied_alpha", False)),
                    bool(getattr(layer, "toon_effect", False)),
                    int(getattr(layer, "toon_edge_level", 216)),
                    int(getattr(layer, "toon_gray_level", 96)),
                    int(getattr(layer, "toon_black_level", 32)),
                    int(getattr(layer, "toon_saturation", 60)),
                    int(getattr(layer, "toon_lightness", 0)),
                    int(getattr(layer, "toon_quantization", 6)),
                )
            else:
                content_sig = (type(layer).__name__, round(frame, 2))
            extra_tr_sig = tuple(
                (k, round(float(v), 3) if isinstance(v, (int, float)) else str(v))
                for k, v in sorted((k, evaluate_track(tr, frame)) for k, tr in layer.tracks.items() if k not in ("x", "y"))
            )
            b_sig = None
            eff_bid = get_layer_bound_bone_at_frame(layer, frame) or _active_bound_bone_id
            if eff_bid and curr_poses and eff_bid in curr_poses:
                bp_s = curr_poses[eff_bid]
                b_sig = (eff_bid, round(bp_s.origin.x, 1), round(bp_s.origin.y, 1), round(bp_s.world_angle, 2), round(bp_s.stretch, 3), round(bp_s.squash_y, 3))
            elif isinstance(layer, ImageLayer) and curr_poses:
                b_sig = tuple((bid, round(p.world_angle, 1)) for bid, p in sorted(curr_poses.items()))
            if isinstance(layer, ImageLayer) and eff_bid and curr_poses and _resolve_image_flexi_poses(layer, frame, rest_poses, curr_poses, curver_map, mesh_map) is not None:
                b_sig = (b_sig, tuple((bid, round(p.world_angle, 1)) for bid, p in sorted(curr_poses.items())))
            dyn_frame = round(frame, 2) if (
                getattr(layer, "point_tracks", None)
                or sd_fx
                or ctx.smart_point_deltas
                or curver_map
                or mesh_map
                or (isinstance(layer, ImageLayer) and bool(rest_poses and curr_poses))
                or isinstance(layer, (BoneLayer, GroupLayer, SwitchLayer, ParticleLayer, VideoLayer, AudioVisualizerLayer, Mesh3DLayer, ReferenceLayer, PatchLayer, WindLayer))
            ) else 0
            wt = painter.worldTransform()
            parent_qtf: QTransform | None = None
            if ctx.stage_root_qtf is not None:
                inv_st, ok_st = ctx.stage_root_qtf.inverted()
                if ok_st:
                    rel = wt * inv_st
                    if not rel.isIdentity():
                        parent_qtf = rel
            p_scale = max(math.hypot(wt.m11(), wt.m12()), math.hypot(wt.m21(), wt.m22()))
            fx_scale = 0.5 if ctx.display_quality in ("low", "medium") else max(1.0, min(4.0, round(p_scale, 2)))
            fx_cache_key = None if float(getattr(layer, "backdrop_blur", 0.0)) > 0.5 else (
                layer.id,
                doc_w,
                doc_h,
                fx_scale,
                (round(parent_qtf.dx(), 1), round(parent_qtf.dy(), 1), round(parent_qtf.m11(), 3), round(parent_qtf.m22(), 3)) if parent_qtf is not None else None,
                round(layer.origin_x, 2),
                round(layer.origin_y, 2),
                round(tf_fx.z, 2),
                round(tf_fx.rotation, 2),
                round(tf_fx.rotate_x, 2),
                round(tf_fx.rotate_y, 2),
                round(tf_fx.scale_x, 3),
                round(tf_fx.scale_y, 3),
                round(tf_fx.opacity, 3),
                (ctx.fade_unselected and ctx.selected_layer_id != layer.id),
                (ctx.isolated_branch_ids is not None and layer.id not in ctx.isolated_branch_ids),
                style_sig,
                content_sig,
                extra_tr_sig,
                b_sig,
                tuple(sorted(sd_fx.items())) if sd_fx else None,
                dyn_frame,
            )

            def _draw_base(sp: QPainter) -> None:
                render_layer_node(
                    sp, layer, frame,
                    show_bones=False, selected_bone_id=None,
                    rest_poses=rest_poses, curr_poses=curr_poses,
                    smart_switches=smart_switches, smart_layer_deltas=smart_layer_deltas,
                    curver_map=curver_map, mesh_map=mesh_map, physics_offsets=physics_offsets,
                    _skip_fx=True, _skip_repeat=True,
                    _active_bound_bone_id=_active_bound_bone_id,
                    _bone_space_qtf=None,
                    _skip_z_scale=_skip_z_scale,
                    ctx=ctx,
                )

            def _draw_pure_vector_outline(sp: QPainter) -> None:
                _render_pure_vector_silhouette(
                    sp,
                    ctx,
                    str(getattr(layer, "outline_color", "#FFFFFF") or "#FFFFFF"),
                    float(getattr(layer, "outline_width", 5.0)),
                    float(getattr(layer, "outline_opacity", 1.0)),
                    _run_raw_vector_node,
                )

            render_layer_with_style_fx(
                painter,
                layer,
                doc_w,
                doc_h,
                _draw_base,
                _BLEND_MODES,
                cache_key=fx_cache_key,
                translate_xy=(tf_fx.x, tf_fx.y),
                fx_scale=fx_scale,
                render_vec_outline_fn=_draw_pure_vector_outline if can_vec_outline else None,
                get_vec_clip_path_fn=(
                    (lambda sp, _lid=layer.id, _n=(len(layer.paths) if isinstance(layer, VectorLayer) else -1): _collect_unified_vector_path(
                        sp,
                        ctx,
                        0.0,
                        _run_raw_vector_node,
                        fast_clip=True,
                        cache_key=(_lid, _n, "fx_clip", round(tf_fx.x, 1), round(tf_fx.y, 1), round(tf_fx.rotation, 2), round(tf_fx.scale_x, 3), round(tf_fx.scale_y, 3)) if (isinstance(layer, VectorLayer) and not getattr(layer, "point_tracks", None) and not curr_poses) else None,
                    ))
                    if is_vec_desc
                    else None
                ),
                parent_qtf=parent_qtf,
                noise_seed=zlib.crc32(f"{layer.id}:{int(frame)}".encode("utf-8")) if int(getattr(layer, "comp_noise", 0)) > 0 else 0,
                art_seed=(
                    zlib.crc32(f"{layer.id}:{int(frame) // max(1, int(getattr(layer, 'art_style_interval', 2)))}".encode("utf-8"))
                    if bool(getattr(layer, "art_style_animate", False))
                    else zlib.crc32(str(layer.id).encode("utf-8"))
                ),
            )
            if show_bones and isinstance(layer, BoneLayer):
                tf_b = evaluate_layer_transform(layer, frame)
                if layer.follow_path_layer_id and ctx.doc_ref is not None:
                    p_lyr_b = ctx.doc_ref.find_layer(layer.follow_path_layer_id)
                    if isinstance(p_lyr_b, VectorLayer) and p_lyr_b.paths:
                        qp_fp_b = _build_qpath(p_lyr_b.paths[0], None, None, p_lyr_b.point_tracks, frame)
                        if not qp_fp_b.isEmpty():
                            ptf_b = evaluate_layer_transform(p_lyr_b, frame)
                            prog_tr_b = layer.tracks.get("path_progress")
                            prog_b = max(0.0, min(1.0, float(evaluate_track(prog_tr_b, frame)) if prog_tr_b else 0.0))
                            fp_pt_b = qp_fp_b.pointAtPercent(prog_b)
                            tf_b.x += ptf_b.x + fp_pt_b.x()
                            tf_b.y += ptf_b.y + fp_pt_b.y()
                            if layer.follow_path_rotate:
                                tf_b.rotation += -qp_fp_b.angleAtPercent(prog_b)
                if physics_offsets and layer.id in physics_offsets:
                    po_b = physics_offsets[layer.id]
                    tf_b.x += po_b.dx
                    tf_b.y += po_b.dy
                    tf_b.rotation += po_b.drot
                if sd_fx:
                    tf_b.x += sd_fx.get("x", 0.0)
                    tf_b.y += sd_fx.get("y", 0.0)
                    tf_b.rotation += sd_fx.get("rotation", 0.0)
                    tf_b.scale_x += sd_fx.get("scale_x", 0.0)
                    tf_b.scale_y += sd_fx.get("scale_y", 0.0)
                painter.save()
                painter.translate(tf_b.x + layer.origin_x, tf_b.y + layer.origin_y)
                painter.rotate(tf_b.rotation)
                painter.scale(tf_b.scale_x, tf_b.scale_y)
                painter.translate(-layer.origin_x, -layer.origin_y)
                b_poses = (
                    {b.id: curr_poses[b.id] for b in layer.bones}
                    if (curr_poses is not None and all(b.id in curr_poses for b in layer.bones))
                    else solve_bone_layer_poses(layer, frame, use_rest_pose=False)
                )
                s_lbls = {sa.bone_id: sa.name.upper() for sa in layer.smart_actions} if layer.smart_actions else None
                _draw_bone_overlay(
                    painter,
                    b_poses,
                    selected_bone_id=selected_bone_id,
                    smart_labels=s_lbls,
                    selected_bone_ids=ctx.selected_bone_ids,
                )
                painter.restore()
            for _tk, _old_a in _saved_track_attrs:
                setattr(layer, _tk, _old_a)
            return

    tf = evaluate_layer_transform(layer, frame)
    if layer.follow_path_layer_id and ctx.doc_ref is not None:
        p_lyr = ctx.doc_ref.find_layer(layer.follow_path_layer_id)
        if isinstance(p_lyr, VectorLayer) and p_lyr.paths:
            qp_fp = _build_qpath(p_lyr.paths[0], None, None, p_lyr.point_tracks, frame)
            if not qp_fp.isEmpty():
                ptf = evaluate_layer_transform(p_lyr, frame)
                prog_tr = layer.tracks.get("path_progress")
                prog = max(0.0, min(1.0, float(evaluate_track(prog_tr, frame)) if prog_tr else 0.0))
                fp_pt = qp_fp.pointAtPercent(prog)
                tf.x += ptf.x + fp_pt.x()
                tf.y += ptf.y + fp_pt.y()
                if layer.follow_path_rotate:
                    tf.rotation += -qp_fp.angleAtPercent(prog)
    if layer.wavy_noise:
        tf.x += math.sin(frame * 0.65) * 3.5
        tf.y += math.cos(frame * 0.85) * 2.5
        tf.rotation += math.sin(frame * 0.5) * 1.2
    if physics_offsets and layer.id in physics_offsets:
        po = physics_offsets[layer.id]
        tf.x += po.dx
        tf.y += po.dy
        tf.rotation += po.drot
    if smart_layer_deltas and layer.id in smart_layer_deltas:
        d = smart_layer_deltas[layer.id]
        tf.x += d.get("x", 0.0)
        tf.y += d.get("y", 0.0)
        tf.z += d.get("z", 0.0)
        tf.rotation += d.get("rotation", 0.0)
        tf.scale_x += d.get("scale_x", 0.0)
        tf.scale_y += d.get("scale_y", 0.0)
        tf.opacity += d.get("opacity", 0.0)

    painter.save()
    if not _skip_fx and layer.blend_mode in _BLEND_MODES and layer.blend_mode != "normal":
        painter.setCompositionMode(_BLEND_MODES[layer.blend_mode])
    if ctx.fade_unselected and ctx.selected_layer_id and layer.id != ctx.selected_layer_id and isinstance(layer, (VectorLayer, ImageLayer)):
        painter.setOpacity(painter.opacity() * 0.35)
    if ctx.isolated_branch_ids is not None and layer.id not in ctx.isolated_branch_ids:
        painter.setOpacity(painter.opacity() * 0.16)

    if _resolve_image_flexi_poses(layer, frame, rest_poses, curr_poses, curver_map, mesh_map, in_bone_layer=ctx.in_bone_layer) is None:
        _apply_bone_binding_transform(painter, layer, rest_poses, curr_poses, _active_bound_bone_id, _bone_space_qtf, frame=frame)
    else:
        _apply_bone_binding_transform(painter, layer, rest_poses, rest_poses, _active_bound_bone_id, _bone_space_qtf, frame=frame)

    _tf_skip_props = {"x", "y", "z", "rotation", "scale_x", "scale_y", "opacity", "visible"}
    _saved_smart_attrs: list[tuple[str, float]] = []
    _prev_cur_sd = ctx.smart_cur_deltas
    _sd_for_layer = smart_layer_deltas.get(layer.id) if smart_layer_deltas else None
    if _sd_for_layer:
        ctx.smart_cur_deltas = _sd_for_layer
        for _pk, _dv in _sd_for_layer.items():
            if _pk in _tf_skip_props or not isinstance(_dv, (int, float)):
                continue
            if hasattr(layer, _pk):
                _old = getattr(layer, _pk)
                if isinstance(_old, (int, float)) and not isinstance(_old, bool):
                    _saved_smart_attrs.append((_pk, float(_old)))
                    _nv = float(_old) + float(_dv)
                    if _pk in ("layer_blur", "width", "height"):
                        _nv = max(0.0, _nv)
                    elif _pk == "font_size":
                        _nv = max(1.0, _nv)
                    elif _pk == "particle_size":
                        _nv = max(0.5, _nv)
                    elif _pk == "stroke_exposure":
                        _nv = max(0.0, min(1.0, _nv))
                    setattr(layer, _pk, int(round(_nv)) if isinstance(_old, int) else _nv)
    pre_wind_qtf = painter.worldTransform() if isinstance(layer, WindLayer) else None
    try:
        painter.translate(tf.x + layer.origin_x, tf.y + layer.origin_y)
        if not _skip_z_scale and abs(tf.z) > 1e-4 and not layer.auto_scale_z:
            z_scale = max(0.2, min(3.0, DEFAULT_FOV / max(180.0, DEFAULT_FOV - tf.z)))
            painter.scale(z_scale, z_scale)
        if not _skip_3d_xy_rot and not isinstance(layer, Mesh3DLayer):
            fc_m = str(getattr(layer, "face_camera_mode", "none"))
            if fc_m not in ("none", "x_axis", "y_axis", "all_axes"):
                fc_m = "y_axis" if bool(getattr(layer, "face_camera", False)) else "none"
            elif fc_m == "none" and bool(getattr(layer, "face_camera", False)):
                fc_m = "y_axis"
            cy_3d, cp_3d = ctx.cam_3d_angles
            if fc_m != "none" and (abs(cy_3d) > 1e-4 or abs(cp_3d) > 1e-4):
                qt_fc = QTransform()
                if fc_m in ("x_axis", "all_axes") and abs(cp_3d) > 1e-4:
                    qt_fc.rotate(-cp_3d, Qt.Axis.XAxis)
                if fc_m in ("y_axis", "all_axes") and abs(cy_3d) > 1e-4:
                    qt_fc.rotate(-cy_3d, Qt.Axis.YAxis)
                painter.setTransform(qt_fc, True)
            if abs(tf.rotate_x) > 1e-4 or abs(tf.rotate_y) > 1e-4:
                qt3d = QTransform()
                qt3d.rotate(tf.rotate_x, Qt.Axis.XAxis)
                qt3d.rotate(tf.rotate_y, Qt.Axis.YAxis)
                painter.setTransform(qt3d, True)
        painter.rotate(tf.rotation)
        shx_tr = layer.tracks.get("shear_x")
        shy_tr = layer.tracks.get("shear_y")
        if shx_tr is not None or shy_tr is not None:
            painter.shear(float(evaluate_track(shx_tr, frame)) if shx_tr else 0.0, float(evaluate_track(shy_tr, frame)) if shy_tr else 0.0)
        painter.scale(tf.scale_x, tf.scale_y)
        painter.translate(-layer.origin_x, -layer.origin_y)
        painter.setOpacity(painter.opacity() * max(0.0, min(1.0, tf.opacity)))

        if not _skip_fx and ctx.display_quality == "full" and getattr(layer, "contact_shadow_enabled", False):
            from PySide6.QtGui import QRadialGradient
            b_cs = _estimate_layer_local_bounds(layer, frame, rest_poses=rest_poses, curr_poses=curr_poses)
            if b_cs is not None and b_cs.width() > 1.0 and b_cs.height() > 1.0:
                cs_cx = b_cs.center().x() + float(getattr(layer, "contact_shadow_offset_x", 0.0))
                cs_cy = b_cs.bottom() + float(getattr(layer, "contact_shadow_offset_y", 6.0))
                cs_rx = max(6.0, b_cs.width() * 0.5 * float(getattr(layer, "contact_shadow_scale_x", 1.0)))
                cs_ry = max(3.0, b_cs.width() * 0.5 * float(getattr(layer, "contact_shadow_scale_y", 0.25)))
            else:
                cs_cx = float(getattr(layer, "contact_shadow_offset_x", 0.0))
                cs_cy = 80.0 + float(getattr(layer, "contact_shadow_offset_y", 6.0))
                cs_rx = 80.0 * float(getattr(layer, "contact_shadow_scale_x", 1.0))
                cs_ry = 80.0 * float(getattr(layer, "contact_shadow_scale_y", 0.25))
            cs_col = QColor(str(getattr(layer, "contact_shadow_color", "#000000") or "#000000"))
            cs_op = max(0.0, min(1.0, float(getattr(layer, "contact_shadow_opacity", 0.38))))
            cs_blur = max(0.0, float(getattr(layer, "contact_shadow_blur", 0.0)))
            eff_bid = get_layer_bound_bone_at_frame(layer, frame)
            painter.save()
            if eff_bid and curr_poses and eff_bid in curr_poses and b_cs is not None:
                # Keep oval shadow horizontal relative to the stage even if the bound bone is rotated (e.g. Head/Arm at -90°)
                bp_sh = curr_poses[eff_bid]
                c_b = b_cs.center()
                w_rot = QTransform().rotate(bp_sh.world_angle)
                rot_b = w_rot.mapRect(b_cs)
                cs_rx = max(6.0, rot_b.width() * 0.5 * float(getattr(layer, "contact_shadow_scale_x", 1.0)))
                cs_ry = max(3.0, rot_b.width() * 0.5 * float(getattr(layer, "contact_shadow_scale_y", 0.25)))
                painter.translate(c_b.x(), c_b.y())
                painter.rotate(-bp_sh.world_angle)
                cs_cx = float(getattr(layer, "contact_shadow_offset_x", 0.0))
                cs_cy = rot_b.height() * 0.5 + float(getattr(layer, "contact_shadow_offset_y", 6.0))
            painter.setPen(Qt.PenStyle.NoPen)
            if cs_blur <= 0.5:
                cs_col.setAlphaF(cs_op)
                painter.setBrush(QBrush(cs_col))
                painter.drawEllipse(QPointF(cs_cx, cs_cy), cs_rx, cs_ry)
            else:
                painter.translate(cs_cx, cs_cy)
                painter.scale(1.0, cs_ry / max(1.0, cs_rx))
                grad_r = cs_rx + cs_blur
                rg = QRadialGradient(QPointF(0.0, 0.0), grad_r)
                core_stop = max(0.0, min(0.95, (cs_rx - cs_blur * 0.25) / max(1.0, grad_r)))
                c_in = QColor(cs_col); c_in.setAlphaF(cs_op)
                c_out = QColor(cs_col); c_out.setAlphaF(0.0)
                rg.setColorAt(0.0, c_in)
                if core_stop > 0.05:
                    rg.setColorAt(core_stop, c_in)
                rg.setColorAt(1.0, c_out)
                painter.setBrush(QBrush(rg))
                painter.drawEllipse(QPointF(0.0, 0.0), grad_r, grad_r)
            painter.restore()

        if isinstance(layer, VectorLayer):
            render_vector_layer(painter, layer, frame, tf, show_bones, rest_poses, curr_poses, curver_map, mesh_map, ctx)
        elif isinstance(layer, VideoLayer):
            _render_video_layer(painter, layer, frame, ctx)
        elif isinstance(layer, SubtitleLayer):
            _render_subtitle_layer(painter, layer, frame, ctx)
        elif isinstance(layer, ImageLayer):
            _render_image_layer(painter, layer, frame, curver_map, mesh_map, ctx, rest_poses=rest_poses, curr_poses=curr_poses, _bone_space_qtf=_bone_space_qtf)
        elif isinstance(layer, BoneLayer):
            _render_bone_layer(painter, layer, frame, show_bones, selected_bone_id, rest_poses, curr_poses, ctx)
        elif isinstance(layer, SwitchLayer):
            flip_h = False
            if smart_switches and layer.id in smart_switches:
                active_id = smart_switches[layer.id]
                target_child = next((c for c in layer.children if c.id == active_id), None)
            elif getattr(layer, "angle_switch_enabled", False) and layer.children:
                c_idx, flip_h = resolve_angle_switch_view(
                    ctx.cam_3d_angles[0],
                    [c.name for c in layer.children],
                    auto_mirror=bool(getattr(layer, "angle_switch_mirror", True)),
                )
                target_child = layer.children[c_idx]
            else:
                active_id = str(evaluate_track(layer.active_child_track, frame))
                target_child = next((c for c in layer.children if c.id == active_id), None)
            if target_child is None and layer.children:
                target_child = layer.children[0]
            if target_child is not None:
                if flip_h:
                    doc_w = float(ctx.doc_ref.width) if ctx.doc_ref is not None else 1280.0
                    piv_x = layer.origin_x if abs(layer.origin_x) > 1e-3 else doc_w * 0.5
                    painter.save()
                    painter.translate(piv_x, 0.0)
                    painter.scale(-1.0, 1.0)
                    painter.translate(-piv_x, 0.0)
                render_layer_node(
                    painter,
                    target_child,
                    frame,
                    show_bones=show_bones,
                    selected_bone_id=selected_bone_id,
                    rest_poses=rest_poses,
                    curr_poses=curr_poses,
                    smart_switches=smart_switches,
                    smart_layer_deltas=smart_layer_deltas,
                    _active_bound_bone_id=get_layer_bound_bone_at_frame(layer, frame) or _active_bound_bone_id,
                    _bone_space_qtf=_bone_space_qtf,
                    ctx=ctx,
                )
                if flip_h:
                    painter.restore()
        elif isinstance(layer, GroupLayer):
            phys = simulate_physics_group(layer, frame) if layer.physics_enabled else None
            _render_masked_children(
                painter, layer, layer.children, frame,
                show_bones=show_bones, selected_bone_id=selected_bone_id,
                rest_poses=rest_poses, curr_poses=curr_poses,
                physics_offsets=phys or None,
                _active_bound_bone_id=get_layer_bound_bone_at_frame(layer, frame) or _active_bound_bone_id,
                _bone_space_qtf=_bone_space_qtf,
                render_layer_fn=render_layer_node,
                ctx=ctx,
            )
        elif isinstance(layer, ParticleLayer):
            _ext_render_particle_layer(
                painter,
                layer,
                frame,
                ctx.doc_ref,
                render_child_fn=lambda p, l, f, **kw: render_layer_node(p, l, f, ctx=ctx, **kw),
                cam_3d_angles=ctx.cam_3d_angles,
                in_3d_orbit=ctx.in_3d_orbit,
            )
        elif isinstance(layer, AudioVisualizerLayer):
            _ext_render_audio_visualizer_layer(
                painter,
                layer,
                frame,
                ctx.doc_ref,
                render_child_fn=lambda p, l, f, **kw: render_layer_node(p, l, f, ctx=ctx, **kw),
            )
        elif isinstance(layer, Mesh3DLayer):
            _render_mesh3d_layer(
                painter,
                layer,
                tf,
                extra_yaw=ctx.cam_3d_angles[0],
                extra_pitch=ctx.cam_3d_angles[1],
                scene_lights=getattr(ctx, "scene_lights", None),
                frame=frame,
            )
        elif isinstance(layer, WindLayer):
            if layer.children and pre_wind_qtf is not None:
                painter.save()
                painter.setWorldTransform(pre_wind_qtf)
                _render_masked_children(
                    painter, layer, layer.children, frame,
                    show_bones=show_bones, selected_bone_id=selected_bone_id,
                    rest_poses=rest_poses, curr_poses=curr_poses,
                    smart_switches=smart_switches, smart_layer_deltas=smart_layer_deltas,
                    _active_bound_bone_id=get_layer_bound_bone_at_frame(layer, frame) or _active_bound_bone_id,
                    _bone_space_qtf=_bone_space_qtf,
                    render_layer_fn=render_layer_node,
                    ctx=ctx,
                )
                painter.restore()
            _render_wind_layer(painter, layer, frame, show_bones=show_bones, selected_layer_id=ctx.selected_layer_id)
        elif isinstance(layer, FilterLayer):
            dev = painter.device()
            if isinstance(dev, QImage) and not dev.isNull():
                graded = _apply_media_fx(dev, layer, frame, smart_cur_deltas=ctx.smart_cur_deltas)
                if graded is not dev:
                    graded.setDevicePixelRatio(max(1.0, float(dev.devicePixelRatio())))
                    painter.save()
                    painter.resetTransform()
                    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
                    painter.drawImage(0, 0, graded)
                    painter.restore()
        elif isinstance(layer, TextLayer):
            _render_text_node(painter, layer, frame, tf, ctx)
        elif isinstance(layer, ReferenceLayer) and ctx.doc_ref is not None and layer.source_layer_id:
            src = ctx.doc_ref.find_layer(layer.source_layer_id)
            if src is not None and src is not layer and not isinstance(src, ReferenceLayer):
                render_layer_node(
                    painter, src, frame,
                    show_bones=False, selected_bone_id=None,
                    rest_poses=rest_poses, curr_poses=curr_poses,
                    smart_switches=smart_switches, smart_layer_deltas=smart_layer_deltas,
                    curver_map=curver_map, mesh_map=mesh_map, physics_offsets=physics_offsets,
                    ctx=ctx,
                )
        elif isinstance(layer, PatchLayer) and ctx.doc_ref is not None and layer.target_layer_id:
            tgt = ctx.doc_ref.find_layer(layer.target_layer_id)
            if tgt is not None and tgt is not layer:
                clip = QPainterPath()
                r = max(4.0, layer.patch_radius)
                clip.addEllipse(QPointF(0.0, 0.0), r, r)
                painter.save()
                painter.setClipPath(clip, Qt.ClipOperation.IntersectClip)
                render_layer_node(
                    painter, tgt, frame,
                    show_bones=False, selected_bone_id=None,
                    rest_poses=rest_poses, curr_poses=curr_poses,
                    smart_switches=smart_switches, smart_layer_deltas=smart_layer_deltas,
                    curver_map=curver_map, mesh_map=mesh_map, physics_offsets=physics_offsets,
                    ctx=ctx,
                )
                painter.restore()
    finally:
        for _pk, _old_v in _saved_smart_attrs:
            setattr(layer, _pk, int(round(_old_v)) if isinstance(getattr(layer, _pk, None), int) else _old_v)
        ctx.smart_cur_deltas = _prev_cur_sd

    for _tk, _old_a in _saved_track_attrs:
        setattr(layer, _tk, _old_a)
    painter.restore()
    if _vec_inside_fn is not None:
        _vec_inside_fn(painter)
