"""VectorLayer rendering subsystem (shapes, blurs, glows, fills, 3D extrude, strokes)."""
from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QConicalGradient,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QPolygonF,
    QRadialGradient,
    QTransform,
)

from src.core.interpolation.evaluator import evaluate_track
from src.core.math.vec2 import Vec2
from src.core.model.layers import VectorLayer
from src.core.model.shapes import VectorPath, VectorPoint
from src.core.rigging.mesh import parse_grid_mesh_dims
from src.core.rigging.solver import BoneWorldPose, deform_layer_local_point_with_bones, deform_point_with_bones
from src.engine.rendering.context import RenderPassContext
from src.engine.rendering.media_cache import _get_cached_image
from src.engine.rendering.vector_brushes import (
    _build_liquid_qpath,
    _build_qpath,
    _draw_variable_brush_stroke,
    _effective_hidden_edges,
    _noisify_qpath,
)


def _draw_backdrop_blur(
    painter: QPainter,
    layer: VectorLayer,
    frame: float,
    rest_poses: dict[str, BoneWorldPose] | None,
    curr_poses: dict[str, BoneWorldPose] | None,
) -> None:
    b_blur = float(getattr(layer, "backdrop_blur", 0.0))
    if b_blur <= 0.5 or not layer.paths or not isinstance(painter.device(), QImage):
        return
    dev_img: QImage = painter.device()
    union_qp = QPainterPath()
    for vp in layer.paths:
        union_qp.addPath(_build_qpath(vp, rest_poses, curr_poses, layer.point_tracks, frame, layer=layer))
    if union_qp.isEmpty():
        return
    dpr = max(1.0, float(dev_img.devicePixelRatio()))
    log_rect = painter.worldTransform().mapRect(union_qp.boundingRect()).toAlignedRect()
    phys_rect = QRect(
        int(log_rect.x() * dpr),
        int(log_rect.y() * dpr),
        int(log_rect.width() * dpr),
        int(log_rect.height() * dpr),
    ).intersected(dev_img.rect())
    if phys_rect.width() < 4 or phys_rect.height() < 4:
        return
    sub = dev_img.copy(phys_rect)
    factor = max(6, min(28, int(round(b_blur * 0.9))))
    sw = max(2, phys_rect.width() // factor)
    sh = max(2, phys_rect.height() // factor)
    blurred = sub.scaled(sw, sh, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).scaled(
        phys_rect.width(), phys_rect.height(), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
    )
    painter.save()
    painter.setClipPath(union_qp, Qt.ClipOperation.IntersectClip)
    painter.resetTransform()
    painter.drawImage(QRectF(phys_rect.x() / dpr, phys_rect.y() / dpr, phys_rect.width() / dpr, phys_rect.height() / dpr), blurred)
    painter.fillRect(QRectF(phys_rect.x() / dpr, phys_rect.y() / dpr, phys_rect.width() / dpr, phys_rect.height() / dpr), QColor(255, 255, 255, 42))
    painter.restore()


def _draw_triangulated_mesh_wireframe(
    painter: QPainter,
    layer: VectorLayer,
    vp: VectorPath,
    tris: list,
    frame: float,
    rest_poses: dict[str, BoneWorldPose] | None,
    curr_poses: dict[str, BoneWorldPose] | None,
) -> None:
    pts_t: list[QPointF] = []
    for idx_t, pt_t in enumerate(vp.points):
        tx_val, ty_val = pt_t.pos.x, pt_t.pos.y
        if layer.point_tracks:
            tx = layer.point_tracks.get(f"{vp.id}:{idx_t}:x")
            ty = layer.point_tracks.get(f"{vp.id}:{idx_t}:y")
            if tx is not None:
                tx_val = float(evaluate_track(tx, frame))
            if ty is not None:
                ty_val = float(evaluate_track(ty, frame))
        if frame > 0.0 and rest_poses and curr_poses and pt_t.bone_weights:
            dp_t = deform_layer_local_point_with_bones(Vec2(tx_val, ty_val), pt_t.bone_weights, layer, frame, rest_poses, curr_poses)
            tx_val, ty_val = dp_t.x, dp_t.y
        pts_t.append(QPointF(tx_val, ty_val))
    edge_counts: dict[tuple[int, int], int] = {}
    tri_path = QPainterPath()
    n_pts_t = len(pts_t)
    for a, b, c in tris:
        if a >= n_pts_t or b >= n_pts_t or c >= n_pts_t:
            continue
        tri_path.moveTo(pts_t[a])
        tri_path.lineTo(pts_t[b])
        tri_path.lineTo(pts_t[c])
        tri_path.closeSubpath()
        for u, v in ((a, b), (b, c), (c, a)):
            e = (u, v) if u < v else (v, u)
            edge_counts[e] = edge_counts.get(e, 0) + 1
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(QColor(59, 130, 246, 20)))
    painter.drawPath(tri_path)
    inner_pen = QPen(QColor("#14B8A6"), 1.0)
    inner_pen.setCosmetic(True)
    outer_pen = QPen(QColor("#2563EB"), 1.7)
    outer_pen.setCosmetic(True)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(inner_pen)
    for (u, v), cnt in edge_counts.items():
        if cnt > 1:
            painter.drawLine(pts_t[u], pts_t[v])
    painter.setPen(outer_pen)
    for (u, v), cnt in edge_counts.items():
        if cnt == 1:
            painter.drawLine(pts_t[u], pts_t[v])
    painter.restore()


def _draw_gaussian_outer_glow(painter: QPainter, qp: QPainterPath, vpath: VectorPath, st) -> None:
    br_g = qp.boundingRect()
    if br_g.width() < 0.5 and br_g.height() < 0.5:
        return
    gw = max(0.0, float(st.glow_width))
    gb = max(0.0, float(getattr(st, "glow_blur", 16.0)))
    gi = max(0.0, min(2.5, float(getattr(st, "glow_intensity", 1.0))))
    gs = max(0.0, min(1.0, float(getattr(st, "glow_spread", 0.0))))
    eff_blur = max(1.0, gb + gw * 0.65 * (1.0 - gs * 0.55))
    core_w = max(1.0, float(st.stroke_width) + gw * (0.25 + gs * 1.15))
    pad = math.ceil(core_w * 0.5 + eff_blur * 2.2 + 6.0)
    dst_rect = QRectF(
        br_g.left() - pad,
        br_g.top() - pad,
        br_g.width() + 2.0 * pad,
        br_g.height() + 2.0 * pad,
    )
    max_dim = max(dst_rect.width(), dst_rect.height(), 1.0)
    sc = min(1.0, 384.0 / max_dim)
    iw = max(4, int(math.ceil(dst_rect.width() * sc)))
    ih = max(4, int(math.ceil(dst_rect.height() * sc)))
    mask_img = QImage(iw, ih, QImage.Format.Format_RGBA8888)
    mask_img.fill(Qt.GlobalColor.transparent)
    mp = QPainter(mask_img)
    mp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    mp.scale(sc, sc)
    mp.translate(-dst_rect.left(), -dst_rect.top())
    mp.setBrush(QBrush(QColor(255, 255, 255, 255)) if (vpath.closed and st.fill_enabled) else Qt.BrushStyle.NoBrush)
    gpen = QPen(QColor(255, 255, 255, 255), core_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    mp.setPen(gpen)
    mp.drawPath(qp)
    mp.end()

    buf = mask_img.constBits()
    arr = np.frombuffer(buf, dtype=np.uint8).reshape((ih, iw, 4))
    alpha = arr[:, :, 3].astype(np.float32)
    r_px = max(1, int(round(eff_blur * sc * 0.55)))
    for _ in range(3):
        k = 2 * r_px + 1
        ph = np.pad(alpha, ((0, 0), (r_px, r_px)), mode="constant")
        cs = np.cumsum(ph, axis=1)
        cs = np.concatenate([np.zeros((ih, 1), dtype=np.float32), cs], axis=1)
        alpha = (cs[:, k:] - cs[:, :-k]) / float(k)
        pv = np.pad(alpha, ((r_px, r_px), (0, 0)), mode="constant")
        cs = np.cumsum(pv, axis=0)
        cs = np.concatenate([np.zeros((1, iw), dtype=np.float32), cs], axis=0)
        alpha = (cs[k:, :] - cs[:-k, :]) / float(k)

    gl_col = QColor(st.glow_color)
    a_scale = gi * gl_col.alphaF()
    out_rgba = np.empty((ih, iw, 4), dtype=np.uint8)
    out_rgba[:, :, 0] = gl_col.red()
    out_rgba[:, :, 1] = gl_col.green()
    out_rgba[:, :, 2] = gl_col.blue()
    out_rgba[:, :, 3] = np.clip(alpha * a_scale, 0.0, 255.0).astype(np.uint8)
    glow_qimg = QImage(out_rgba.data, iw, ih, iw * 4, QImage.Format.Format_RGBA8888).copy()
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    painter.drawImage(dst_rect, glow_qimg)
    painter.restore()


def _blur_qimage_box(src_img: QImage, blur_rad: float) -> QImage:
    if blur_rad <= 0.5 or src_img.isNull():
        return src_img
    w, h = src_img.width(), src_img.height()
    if w < 2 or h < 2:
        return src_img
    shrink = max(1.5, min(28.0, 1.0 + float(blur_rad) * 0.45))
    sw = max(2, int(round(w / shrink)))
    sh = max(2, int(round(h / shrink)))
    if sw >= w and sh >= h:
        return src_img
    small = src_img.scaled(sw, sh, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    return small.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)


_VEC_IMG_CACHE: "OrderedDict[tuple, tuple[float, float, float, float, QImage]]" = None  # initialized lazily
_VEC_IMG_CACHE_ENTRY_BYTES: dict[tuple, int] = {}
_VEC_IMG_CACHE_BYTES: int = 0
_VEC_IMG_CACHE_MAX = 32
_VEC_IMG_CACHE_MAX_BYTES = 64 * 1024 * 1024


def _trim_vec_img_cache() -> None:
    global _VEC_IMG_CACHE_BYTES
    if _VEC_IMG_CACHE is None:
        return
    while len(_VEC_IMG_CACHE) > _VEC_IMG_CACHE_MAX or _VEC_IMG_CACHE_BYTES > _VEC_IMG_CACHE_MAX_BYTES:
        if not _VEC_IMG_CACHE:
            _VEC_IMG_CACHE_BYTES = 0
            _VEC_IMG_CACHE_ENTRY_BYTES.clear()
            break
        old_k, _ = _VEC_IMG_CACHE.popitem(last=False)
        _VEC_IMG_CACHE_BYTES = max(0, _VEC_IMG_CACHE_BYTES - _VEC_IMG_CACHE_ENTRY_BYTES.pop(old_k, 0))


def configure_vector_cache_limits(low_ram: bool) -> None:
    """Tune dense VectorLayer raster cache budget for normal vs. Low-RAM mode."""
    global _VEC_IMG_CACHE_MAX, _VEC_IMG_CACHE_MAX_BYTES
    if low_ram:
        _VEC_IMG_CACHE_MAX = 16
        _VEC_IMG_CACHE_MAX_BYTES = 24 * 1024 * 1024
    else:
        _VEC_IMG_CACHE_MAX = 32
        _VEC_IMG_CACHE_MAX_BYTES = 64 * 1024 * 1024
    _trim_vec_img_cache()


def get_vector_cache_bytes() -> int:
    return _VEC_IMG_CACHE_BYTES


def invalidate_vector_layer_cache(layer_id: str | None = None) -> None:
    """Clear cached dense VectorLayer raster snapshots."""
    global _VEC_IMG_CACHE, _VEC_IMG_CACHE_BYTES
    if _VEC_IMG_CACHE is None:
        return
    if layer_id is None:
        _VEC_IMG_CACHE.clear()
        _VEC_IMG_CACHE_ENTRY_BYTES.clear()
        _VEC_IMG_CACHE_BYTES = 0
        return
    dead = [k for k in _VEC_IMG_CACHE if len(k) > 0 and k[0] == layer_id]
    for k in dead:
        _VEC_IMG_CACHE.pop(k, None)
        _VEC_IMG_CACHE_BYTES = max(0, _VEC_IMG_CACHE_BYTES - _VEC_IMG_CACHE_ENTRY_BYTES.pop(k, 0))


def _has_any_bone_weights(paths) -> bool:
    for vp in paths:
        for pt in vp.points:
            if pt.bone_weights:
                return True
    return False


def render_vector_layer(
    painter: QPainter,
    layer: VectorLayer,
    frame: float,
    tf,
    show_bones: bool,
    rest_poses: dict[str, BoneWorldPose] | None,
    curr_poses: dict[str, BoneWorldPose] | None,
    curver_map: dict[str, list] | None,
    mesh_map: dict[str, tuple] | None,
    ctx: RenderPassContext,
    outline_pass: tuple[str, float] | None = None,
) -> None:
    """Render a VectorLayer's backdrop blur, mesh/curver guides, fills, effects, and strokes."""
    if outline_pass is None and ctx is not None:
        outline_pass = getattr(ctx, "outline_pass", None)
    if not ctx.is_export and getattr(layer, "hide_in_editing", False):
        return
    if outline_pass is None:
        _draw_backdrop_blur(painter, layer, frame, rest_poses, curr_poses)

    if layer.curver_enabled or (layer.mesh_enabled and not any(getattr(vp, "triangles", None) for vp in layer.paths)):
        if show_bones and getattr(layer, "show_paths", True):
            from src.core.rigging.curver import sample_curver_path

            painter.save()
            for vp in layer.paths:
                qp = _build_qpath(vp, rest_poses, curr_poses, layer.point_tracks, frame, layer=layer)
                if layer.curver_enabled:
                    ribbon_w = max(40.0, float(getattr(layer, "curver_width", 140.0)))
                    samples = sample_curver_path(
                        vp,
                        point_tracks=layer.point_tracks,
                        frame=frame,
                        rest_poses=rest_poses,
                        curr_poses=curr_poses,
                        samples_per_seg=16,
                        use_rest=False,
                    )
                    if len(samples) >= 2:
                        left_pts = [
                            QPointF(s.pos.x + s.normal.x * (ribbon_w * 0.5 * s.width), s.pos.y + s.normal.y * (ribbon_w * 0.5 * s.width))
                            for s in samples
                        ]
                        right_pts = [
                            QPointF(s.pos.x - s.normal.x * (ribbon_w * 0.5 * s.width), s.pos.y - s.normal.y * (ribbon_w * 0.5 * s.width))
                            for s in reversed(samples)
                        ]
                        poly = QPolygonF(left_pts + right_pts)
                        painter.setBrush(QColor(45, 212, 191, 45))
                        painter.setPen(QPen(QColor(45, 212, 191, 110), 1.0, Qt.PenStyle.DashLine))
                        painter.drawPolygon(poly)
                    else:
                        painter.setBrush(Qt.BrushStyle.NoBrush)
                        band_pen = QPen(QColor(45, 212, 191, 45), ribbon_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.RoundJoin)
                        painter.setPen(band_pen)
                        painter.drawPath(qp)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    core_pen = QPen(QColor("#2DD4BF"), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
                    painter.setPen(core_pen)
                    painter.drawPath(qp)
                else:
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    pen = QPen(QColor("#FFB74D"), 2.0, Qt.PenStyle.DashLine)
                    painter.setPen(pen)
                    painter.drawPath(qp)
            painter.restore()
        return

    c_pairs = (
        curver_map.get(layer.curver_layer_id) if (curver_map and layer.curver_layer_id)
        else (curver_map.get(f"__auto_for__{layer.id}") if curver_map else None)
    )
    m_data = (
        mesh_map.get(layer.mesh_layer_id) if (mesh_map and layer.mesh_layer_id)
        else (mesh_map.get(f"__auto_for__{layer.id}") if mesh_map else None)
    )
    sp_map = ctx.smart_point_deltas.get(layer.id) if ctx.smart_point_deltas else None
    pm = getattr(layer, "puppet_mesh", None)
    p_lyr = layer if (pm is not None and pm.enabled and pm.pins) else None

    # Fast-path QImage cache for dense VectorLayers (e.g. 500-2000+ SVG paths)
    global _VEC_IMG_CACHE
    if _VEC_IMG_CACHE is None:
        from collections import OrderedDict
        _VEC_IMG_CACHE = OrderedDict()
    total_pts = sum(len(vp.points) for vp in layer.paths)
    ctm = painter.combinedTransform()
    raw_s = max(math.hypot(ctm.m11(), ctm.m12()), math.hypot(ctm.m21(), ctm.m22()))
    use_vec_cache = (
        outline_pass is None
        and raw_s <= 3.2
        and (len(layer.paths) >= 40 or total_pts >= 400)
        and ctx.display_quality != "outline"
        and not layer.liquid_shapes_enabled
        and not any(float(getattr(vp.style, "backdrop_blur", 0.0) or 0.0) > 0.5 for vp in layer.paths)
    )
    vec_cache_key = None
    vec_ox = vec_oy = vec_bw = vec_bh = 0.0
    vec_px_scale = 1.0
    vec_outer_painter = painter
    vec_img: QImage | None = None
    use_aa = bool(getattr(layer, "antialiasing", True))
    show_brushes = bool(getattr(layer, "show_brushes", True))
    show_shape_fx = bool(getattr(layer, "show_shape_effects", True))
    use_gap_fill = bool(getattr(layer, "gap_filling", False))
    scale_comp = bool(getattr(layer, "scale_compensation", True))
    inv_stroke_scale = 1.0
    if not scale_comp:
        avg_sc = math.sqrt(max(1e-4, abs(float(tf.scale_x) * float(tf.scale_y))))
        inv_stroke_scale = 1.0 / max(0.05, avg_sc)
    if use_vec_cache:
        if raw_s <= 1.15:
            vec_px_scale = 1.0
        elif raw_s <= 1.75:
            vec_px_scale = 1.5
        elif raw_s <= 2.35:
            vec_px_scale = 2.0
        else:
            vec_px_scale = 3.0
        has_trim_tracks = any(
            (layer.tracks.get(k) is not None and bool(layer.tracks[k].keyframes))
            for k in ("stroke_exposure", "stroke_start", "stroke_offset")
        )
        has_start_frames = any(int(getattr(vp, "start_frame", 0) or 0) > 0 for vp in layer.paths)
        smart_cur_key = (
            tuple(sorted((k, round(float(v), 3)) for k, v in ctx.smart_cur_deltas.items() if isinstance(v, (int, float))))
            if ctx.smart_cur_deltas
            else None
        )
        has_dyn = bool(
            layer.point_tracks
            or layer.wavy_noise
            or c_pairs
            or m_data is not None
            or sp_map
            or p_lyr is not None
            or has_trim_tracks
            or has_start_frames
            or smart_cur_key is not None
            or (curr_poses and _has_any_bone_weights(layer.paths))
        )
        vec_cache_key = (
            layer.id,
            len(layer.paths),
            total_pts,
            layer.paths[0].id if layer.paths else "",
            layer.paths[-1].id if layer.paths else "",
            ctx.show_fills,
            ctx.show_strokes,
            use_aa,
            show_brushes,
            show_shape_fx,
            use_gap_fill,
            scale_comp,
            round(inv_stroke_scale, 3) if not scale_comp else 1.0,
            ctx.display_quality,
            round(vec_px_scale, 2),
            smart_cur_key,
            round(frame, 2) if has_dyn else 0,
        )
        hit = _VEC_IMG_CACHE.get(vec_cache_key)
        if hit is not None:
            _VEC_IMG_CACHE.move_to_end(vec_cache_key)
            ox_c, oy_c, bw_c, bh_c, qim_c = hit
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            painter.drawImage(QRectF(ox_c, oy_c, bw_c, bh_c), qim_c)
            painter.restore()
            return
    liquid_clip_path: QPainterPath | None = None
    if layer.liquid_shapes_enabled and len(layer.paths) >= 1:
        base_qp = _build_liquid_qpath(layer, rest_poses, curr_poses, frame)
        liquid_clip_path = base_qp
        render_items = [(base_qp, layer.paths[0])]
        for vp_clip in layer.paths[1:]:
            if vp_clip.liquid_op == "clip" and int(frame + 1e-6) >= getattr(vp_clip, "start_frame", 0):
                render_items.append((_build_qpath(vp_clip, rest_poses, curr_poses, layer.point_tracks, frame, curver_pairs=c_pairs, mesh_data=m_data, boil=layer.wavy_noise, smart_pts=sp_map, puppet_layer=p_lyr, layer=layer), vp_clip))
    else:
        vis_paths = [vp for vp in layer.paths if int(frame + 1e-6) >= getattr(vp, "start_frame", 0)]
        render_items = []
        for vp in vis_paths:
            tris = getattr(vp, "triangles", None)
            if tris and len(vp.points) >= 3:
                # VectorOverlay renders the active mesh layer's single crisp wireframe & pin dots;
                # skip stage-baked mesh wireframes so two grids never stack on top of each other.
                continue
            is_active_sel = (ctx.selected_layer_id == layer.id) if ctx is not None else False
            gdims = parse_grid_mesh_dims(vp.name) if (layer.mesh_enabled and show_bones) else None
            if layer.mesh_enabled and gdims is not None and not is_active_sel:
                continue
            if gdims is not None and len(vp.points) == (gdims[0] + 1) * (gdims[1] + 1):
                cols_g, rows_g = gdims
                qp_g = QPainterPath()
                pts_g = []
                for idx_g, pt_g in enumerate(vp.points):
                    gx, gy = pt_g.pos.x, pt_g.pos.y
                    if layer.point_tracks:
                        tx = layer.point_tracks.get(f"{vp.id}:{idx_g}:x")
                        ty = layer.point_tracks.get(f"{vp.id}:{idx_g}:y")
                        if tx is not None:
                            gx = float(evaluate_track(tx, frame))
                        if ty is not None:
                            gy = float(evaluate_track(ty, frame))
                    if frame > 0.0 and rest_poses and curr_poses and pt_g.bone_weights:
                        dp_g = deform_layer_local_point_with_bones(Vec2(gx, gy), pt_g.bone_weights, layer, frame, rest_poses, curr_poses)
                        gx, gy = dp_g.x, dp_g.y
                    pts_g.append(QPointF(gx, gy))
                for r_g in range(rows_g + 1):
                    row_off = r_g * (cols_g + 1)
                    qp_g.moveTo(pts_g[row_off])
                    for c_g in range(1, cols_g + 1):
                        qp_g.lineTo(pts_g[row_off + c_g])
                for c_g in range(cols_g + 1):
                    qp_g.moveTo(pts_g[c_g])
                    for r_g in range(1, rows_g + 1):
                        qp_g.lineTo(pts_g[r_g * (cols_g + 1) + c_g])
                render_items.append((qp_g, vp))
            else:
                render_items.append((_build_qpath(vp, rest_poses, curr_poses, layer.point_tracks, frame, curver_pairs=c_pairs, mesh_data=m_data, boil=layer.wavy_noise, smart_pts=sp_map, puppet_layer=p_lyr, layer=layer), vp))

    cap_map = {
        "butt": Qt.PenCapStyle.FlatCap,
        "round": Qt.PenCapStyle.RoundCap,
        "square": Qt.PenCapStyle.SquareCap,
    }
    join_map = {
        "miter": Qt.PenJoinStyle.MiterJoin,
        "round": Qt.PenJoinStyle.RoundJoin,
        "bevel": Qt.PenJoinStyle.BevelJoin,
    }

    if vec_cache_key is not None and render_items:
        u_rect = QRectF()
        max_sw = 2.0
        for r_qp, r_vp in render_items:
            if not r_qp.isEmpty():
                u_rect = u_rect.united(r_qp.boundingRect())
            max_sw = max(max_sw, float(getattr(r_vp.style, "stroke_width", 0.0) or 0.0))
        if not u_rect.isEmpty():
            pad = max(12.0, max_sw * 1.5 + 8.0)
            vec_ox = u_rect.left() - pad
            vec_oy = u_rect.top() - pad
            vec_bw = u_rect.width() + pad * 2.0
            vec_bh = u_rect.height() + pad * 2.0
            pw_v = max(4, min(2800, int(math.ceil(vec_bw * vec_px_scale))))
            ph_v = max(4, min(2800, int(math.ceil(vec_bh * vec_px_scale))))
            eff_sx = pw_v / max(1e-3, vec_bw)
            eff_sy = ph_v / max(1e-3, vec_bh)
            vec_img = QImage(pw_v, ph_v, QImage.Format.Format_ARGB32_Premultiplied)
            vec_img.fill(Qt.GlobalColor.transparent)
            vp_painter = QPainter(vec_img)
            vp_painter.setRenderHint(QPainter.RenderHint.Antialiasing, use_aa)
            vp_painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            vp_painter.scale(eff_sx, eff_sy)
            vp_painter.translate(-vec_ox, -vec_oy)
            painter = vp_painter

    for qp, vpath in render_items:
        st = vpath.style
        painter.save()
        if not use_aa:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setOpacity(painter.opacity() * st.opacity)
        if liquid_clip_path is not None and vpath.liquid_op == "clip":
            painter.setClipPath(liquid_clip_path, Qt.ClipOperation.IntersectClip)

        if show_shape_fx and st.shadow_enabled:
            painter.save()
            painter.translate(st.shadow_offset_x, st.shadow_offset_y)
            for spread, alpha in [(8.0, 28), (4.0, 45), (0.0, 75)]:
                sh_col = QColor(st.shadow_color)
                sh_col.setAlpha(alpha)
                painter.setBrush(QBrush(sh_col))
                painter.setPen(QPen(sh_col, spread) if spread > 0 else Qt.PenStyle.NoPen)
                painter.drawPath(qp)
            painter.restore()

        if outline_pass is None and show_shape_fx and st.glow_enabled:
            _draw_gaussian_outer_glow(painter, qp, vpath, st)

        sw_tr = layer.point_tracks.get(f"{vpath.id}:stroke_width")
        raw_stroke_w = max(0.0, float(evaluate_track(sw_tr, frame))) if sw_tr is not None else st.stroke_width
        eff_stroke_w = raw_stroke_w * inv_stroke_scale
        fc_tr = layer.point_tracks.get(f"{vpath.id}:fill_color")
        eff_fill_col = str(evaluate_track(fc_tr, frame)) if fc_tr is not None else st.fill_color
        sc_tr = layer.point_tracks.get(f"{vpath.id}:stroke_color")
        eff_stroke_col = str(evaluate_track(sc_tr, frame)) if sc_tr is not None else st.stroke_color
        exp_tr = layer.point_tracks.get(f"{vpath.id}:exposure") or layer.tracks.get("stroke_exposure")
        trim_start_tr = layer.tracks.get("stroke_start")
        trim_off_tr = layer.tracks.get("stroke_offset")
        trim_start = max(0.0, min(1.0, float(evaluate_track(trim_start_tr, frame)))) if trim_start_tr is not None else 0.0
        exposure = max(0.0, min(1.0, float(evaluate_track(exp_tr, frame)))) if exp_tr is not None else 1.0
        if ctx.smart_cur_deltas and "stroke_exposure" in ctx.smart_cur_deltas:
            exposure = max(0.0, min(1.0, exposure + float(ctx.smart_cur_deltas["stroke_exposure"])))
        trim_offset = float(evaluate_track(trim_off_tr, frame)) if trim_off_tr is not None else 0.0
        has_trim = (trim_start > 0.001 or exposure < 0.999 or abs(trim_offset) > 0.001)
        trim_span = max(0.0, exposure - trim_start)

        def _make_gradient_brush(gqp: QPainterPath, base_hex: str) -> QBrush:
            br = gqp.boundingRect()
            cx_g, cy_g = br.center().x(), br.center().y()
            half = max(10.0, 0.5 * max(br.width(), br.height()))
            gtype = getattr(st, "gradient_type", "linear")

            ga_tr = layer.point_tracks.get(f"{vpath.id}:gradient_angle")
            eff_ang = float(evaluate_track(ga_tr, frame)) if ga_tr is not None else float(st.gradient_angle)

            p1x_tr = layer.point_tracks.get(f"{vpath.id}:gradient_p1x")
            p1y_tr = layer.point_tracks.get(f"{vpath.id}:gradient_p1y")
            p2x_tr = layer.point_tracks.get(f"{vpath.id}:gradient_p2x")
            p2y_tr = layer.point_tracks.get(f"{vpath.id}:gradient_p2y")
            gp1 = getattr(st, "gradient_p1", None)
            gp2 = getattr(st, "gradient_p2", None)
            has_p12 = (gp1 is not None and gp2 is not None) or (p1x_tr is not None and p2x_tr is not None)
            if has_p12:
                x1 = float(evaluate_track(p1x_tr, frame)) if p1x_tr is not None else float(gp1[0])
                y1 = float(evaluate_track(p1y_tr, frame)) if p1y_tr is not None else float(gp1[1])
                x2 = float(evaluate_track(p2x_tr, frame)) if p2x_tr is not None else float(gp2[0])
                y2 = float(evaluate_track(p2y_tr, frame)) if p2y_tr is not None else float(gp2[1])
                if gtype == "radial":
                    grad = QRadialGradient(QPointF(x1, y1), max(4.0, math.hypot(x2 - x1, y2 - y1)))
                elif gtype == "conical":
                    ang_c = math.degrees(math.atan2(-(y2 - y1), x2 - x1))
                    grad = QConicalGradient(QPointF(x1, y1), ang_c)
                else:
                    grad = QLinearGradient(QPointF(x1, y1), QPointF(x2, y2))
            else:
                if gtype == "radial":
                    grad = QRadialGradient(cx_g, cy_g, half)
                elif gtype == "conical":
                    grad = QConicalGradient(cx_g, cy_g, eff_ang)
                else:
                    rad = math.radians(eff_ang)
                    dx_g, dy_g = math.cos(rad) * half, math.sin(rad) * half
                    grad = QLinearGradient(cx_g - dx_g, cy_g - dy_g, cx_g + dx_g, cy_g + dy_g)

            gc2_tr = layer.point_tracks.get(f"{vpath.id}:gradient_color2")
            eff_c2 = str(evaluate_track(gc2_tr, frame)) if gc2_tr is not None else st.gradient_color2
            stops = getattr(st, "gradient_stops", None) or []
            if len(stops) >= 2:
                eval_stops: list[tuple[float, str]] = []
                for idx_s, (pos, col) in enumerate(stops):
                    sp_tr = layer.point_tracks.get(f"{vpath.id}:gradient_stop_{idx_s}:pos")
                    sc_s_tr = layer.point_tracks.get(f"{vpath.id}:gradient_stop_{idx_s}:color")
                    epos = float(evaluate_track(sp_tr, frame)) if sp_tr is not None else float(pos)
                    if sc_s_tr is not None:
                        ecol = str(evaluate_track(sc_s_tr, frame))
                    elif idx_s == 0 and fc_tr is not None:
                        ecol = base_hex
                    elif idx_s == len(stops) - 1 and gc2_tr is not None:
                        ecol = eff_c2
                    else:
                        ecol = str(col)
                    eval_stops.append((max(0.0, min(1.0, epos)), ecol))
                for pos, col in sorted(eval_stops, key=lambda s: s[0]):
                    grad.setColorAt(pos, QColor(col))
            else:
                grad.setColorAt(0.0, QColor(base_hex))
                grad.setColorAt(1.0, QColor(eff_c2))
            return QBrush(grad)

        drew_dont_repeat_tex = False

        def _fill_brush() -> QBrush:
            if drew_dont_repeat_tex or not st.fill_enabled or (st.glow_enabled and getattr(st, "halo_only", False)):
                return QBrush(Qt.BrushStyle.NoBrush)
            if st.texture_path and st.texture_repeat == "tile":
                tex = _get_cached_image(st.texture_path)
                if tex is not None:
                    b = QBrush(tex)
                    t_tf = QTransform()
                    t_tf.translate(
                        float(getattr(st, "texture_offset_x", 0.0)),
                        float(getattr(st, "texture_offset_y", 0.0)),
                    )
                    t_tf.rotate(st.texture_rotation)
                    sc = max(0.05, st.texture_scale)
                    t_tf.scale(sc, sc)
                    b.setTransform(t_tf)
                    return b
            pt_cols = [(i, pt.point_color) for i, pt in enumerate(vpath.points) if pt.point_color]
            if pt_cols and len(vpath.points) >= 2:
                p_first = vpath.points[pt_cols[0][0]].pos
                p_last = vpath.points[pt_cols[-1][0]].pos if len(pt_cols) > 1 else vpath.points[-1].pos
                pgrad = QLinearGradient(QPointF(p_first.x, p_first.y), QPointF(p_last.x, p_last.y))
                for k_i, (_pt_idx, col_hex) in enumerate(pt_cols):
                    stop = k_i / max(1, len(pt_cols) - 1) if len(pt_cols) > 1 else 0.0
                    pgrad.setColorAt(stop, QColor(col_hex))
                if len(pt_cols) == 1:
                    pgrad.setColorAt(1.0, QColor(st.fill_color))
                return QBrush(pgrad)
            ge_tr = layer.point_tracks.get(f"{vpath.id}:gradient_enabled")
            eff_grad_on = bool(float(evaluate_track(ge_tr, frame)) > 0.5) if ge_tr is not None else st.gradient_enabled
            if show_shape_fx and eff_grad_on:
                return _make_gradient_brush(qp, eff_fill_col)
            return QBrush(QColor(eff_fill_col))

        def _draw_fill_effects(p_target: QPainter, eff_qp: QPainterPath) -> None:
            if not show_shape_fx:
                return
            effs = {
                str(getattr(st, "fill_effect", "plain") or "plain"),
                str(getattr(st, "fill_effect2", "plain") or "plain"),
            }
            br = eff_qp.boundingRect()
            if br.width() < 2.0 or br.height() < 2.0:
                return
            base_c = QColor(eff_fill_col)
            seed_base = sum(ord(ch) for ch in str(vpath.id))
            if "shaded" in effs:
                ang = math.radians(float(getattr(st, "shaded_angle", 135.0)))
                off = float(getattr(st, "shaded_offset", 16.0))
                ox, oy = math.cos(ang) * off, math.sin(ang) * off
                p_target.save()
                p_target.setClipPath(eff_qp, Qt.ClipOperation.IntersectClip)
                shade_path = QPainterPath()
                shade_path.addRect(br.adjusted(-off * 2, -off * 2, off * 2, off * 2))
                shifted_qp = eff_qp.translated(ox, oy)
                shade_path = shade_path.subtracted(shifted_qp)
                p_target.setPen(Qt.PenStyle.NoPen)
                p_target.setBrush(QBrush(QColor(0, 0, 0, 75)))
                p_target.drawPath(shade_path)
                p_target.restore()
            if "splotchy" in effs:
                sc_val = max(12.0, float(getattr(st, "splotchy_scale", 48.0)))
                p_target.save()
                p_target.setClipPath(eff_qp, Qt.ClipOperation.IntersectClip)
                p_target.setPen(Qt.PenStyle.NoPen)
                rng = np.random.default_rng(seed_base + 17)
                n_blobs = max(10, min(48, int((br.width() * br.height()) / max(200.0, sc_val * sc_val))))
                for _bi in range(n_blobs):
                    bx = float(br.left() + rng.random() * br.width())
                    by = float(br.top() + rng.random() * br.height())
                    rx = float(sc_val * (0.35 + rng.random() * 0.65))
                    ry = float(sc_val * (0.30 + rng.random() * 0.60))
                    blob_c = base_c.lighter(130) if rng.random() > 0.45 else base_c.darker(135)
                    blob_c.setAlpha(int(45 + rng.random() * 55))
                    p_target.setBrush(QBrush(blob_c))
                    p_target.drawEllipse(QPointF(bx, by), rx, ry)
                p_target.restore()
            if "spots" in effs:
                sp_val = max(10.0, float(getattr(st, "spots_scale", 36.0)))
                step = sp_val * 1.45
                dot_r = max(2.5, sp_val * 0.28)
                p_target.save()
                p_target.setClipPath(eff_qp, Qt.ClipOperation.IntersectClip)
                p_target.setPen(Qt.PenStyle.NoPen)
                spot_c = base_c.darker(145)
                spot_c.setAlpha(120)
                p_target.setBrush(QBrush(spot_c))
                row_i = 0
                yy = br.top()
                while yy <= br.bottom() + dot_r:
                    xx = br.left() + (step * 0.5 if row_i % 2 else 0.0)
                    while xx <= br.right() + dot_r:
                        p_target.drawEllipse(QPointF(xx, yy), dot_r, dot_r)
                        xx += step
                    yy += step * 0.85
                    row_i += 1
                p_target.restore()
            if "crayon" in effs:
                dens = max(10, int(getattr(st, "crayon_density", 90)))
                lw = max(1.0, float(getattr(st, "crayon_line_width", 4.0)))
                p_target.save()
                p_target.setClipPath(eff_qp, Qt.ClipOperation.IntersectClip)
                rng = np.random.default_rng(seed_base + 53)
                n_strokes = max(16, min(90, int(dens * 0.7)))
                for _ci in range(n_strokes):
                    sx = float(br.left() + rng.random() * br.width())
                    sy = float(br.top() + rng.random() * br.height())
                    dx = float((rng.random() - 0.5) * lw * 5.0)
                    dy = float((rng.random() - 0.5) * lw * 5.0)
                    cc = base_c.darker(130) if rng.random() > 0.35 else base_c.lighter(135)
                    cc.setAlpha(int(55 + rng.random() * 75))
                    p_target.setPen(QPen(cc, max(1.0, lw * 0.45), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                    p_target.drawLine(QPointF(sx, sy), QPointF(sx + dx, sy + dy))
                p_target.restore()

        blur_rad = float(getattr(st, "soft_edge", 0.0) or 0.0) if show_shape_fx else 0.0
        blur_img: QImage | None = None
        blur_origin = QPointF(0.0, 0.0)
        outer_painter = painter
        if outline_pass is None and blur_rad > 0.5 and ctx.display_quality != "outline":
            b_rect = qp.boundingRect()
            pad = max(8, int(math.ceil(blur_rad * 1.8 + eff_stroke_w)))
            bw = max(4, min(2400, int(math.ceil(b_rect.width())) + pad * 2))
            bh = max(4, min(2400, int(math.ceil(b_rect.height())) + pad * 2))
            blur_origin = QPointF(b_rect.left() - pad, b_rect.top() - pad)
            blur_img = QImage(bw, bh, QImage.Format.Format_ARGB32_Premultiplied)
            blur_img.fill(Qt.GlobalColor.transparent)
            painter = QPainter(blur_img)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, use_aa)
            painter.translate(-blur_origin.x(), -blur_origin.y())

        def _draw_dont_repeat_texture(p_tgt: QPainter) -> bool:
            if not (st.texture_path and st.texture_repeat == "dont_repeat" and st.fill_enabled):
                return False
            tex = _get_cached_image(st.texture_path)
            if tex is None:
                return False
            p_tgt.save()
            p_tgt.setPen(Qt.PenStyle.NoPen)
            p_tgt.setBrush(_fill_brush())
            p_tgt.drawPath(qp)
            p_tgt.setClipPath(qp, Qt.ClipOperation.IntersectClip)

            eval_pts: list[QPointF] = []
            for pi_t, pt_t in enumerate(vpath.points):
                px_t, py_t = pt_t.pos.x, pt_t.pos.y
                if layer.point_tracks:
                    tx_t = layer.point_tracks.get(f"{vpath.id}:{pi_t}:x")
                    ty_t = layer.point_tracks.get(f"{vpath.id}:{pi_t}:y")
                    if tx_t is not None:
                        px_t = float(evaluate_track(tx_t, frame))
                    if ty_t is not None:
                        py_t = float(evaluate_track(ty_t, frame))
                if sp_map and (vpath.id, pi_t) in sp_map:
                    sdx_t, sdy_t = sp_map[(vpath.id, pi_t)]
                    px_t += sdx_t
                    py_t += sdy_t
                if rest_poses and curr_poses and pt_t.bone_weights:
                    dp_t = deform_point_with_bones(VectorPoint(Vec2(px_t, py_t), bone_weights=pt_t.bone_weights), rest_poses, curr_poses)
                    px_t, py_t = dp_t.x, dp_t.y
                eval_pts.append(QPointF(px_t, py_t))

            def _line_intersect(a1: QPointF, a2: QPointF, b1: QPointF, b2: QPointF) -> QPointF | None:
                dx1, dy1 = a2.x() - a1.x(), a2.y() - a1.y()
                dx2, dy2 = b2.x() - b1.x(), b2.y() - b1.y()
                den = dx1 * dy2 - dy1 * dx2
                if abs(den) < 1e-4:
                    return None
                t = ((b1.x() - a1.x()) * dy2 - (b1.y() - a1.y()) * dx2) / den
                return QPointF(a1.x() + t * dx1, a1.y() + t * dy1)

            dst_quad: list[QPointF] | None = None
            if len(eval_pts) == 4:
                dst_quad = eval_pts
            elif len(eval_pts) == 8:
                tl = _line_intersect(eval_pts[6], eval_pts[7], eval_pts[0], eval_pts[1])
                tr = _line_intersect(eval_pts[0], eval_pts[1], eval_pts[2], eval_pts[3])
                br_c = _line_intersect(eval_pts[2], eval_pts[3], eval_pts[4], eval_pts[5])
                bl = _line_intersect(eval_pts[4], eval_pts[5], eval_pts[6], eval_pts[7])
                if tl is not None and tr is not None and br_c is not None and bl is not None:
                    dst_quad = [tl, tr, br_c, bl]

            sc = max(0.05, st.texture_scale)
            tw, th = tex.width() * sc, tex.height() * sc
            ox = float(getattr(st, "texture_offset_x", 0.0))
            oy = float(getattr(st, "texture_offset_y", 0.0))

            mapped_quad = False
            if dst_quad is not None:
                qw = max(2.0, 0.5 * (
                    math.hypot(dst_quad[1].x() - dst_quad[0].x(), dst_quad[1].y() - dst_quad[0].y())
                    + math.hypot(dst_quad[2].x() - dst_quad[3].x(), dst_quad[2].y() - dst_quad[3].y())
                ))
                qh = max(2.0, 0.5 * (
                    math.hypot(dst_quad[3].x() - dst_quad[0].x(), dst_quad[3].y() - dst_quad[0].y())
                    + math.hypot(dst_quad[2].x() - dst_quad[1].x(), dst_quad[2].y() - dst_quad[1].y())
                ))
                src_poly = QPolygonF([QPointF(0.0, 0.0), QPointF(qw, 0.0), QPointF(qw, qh), QPointF(0.0, qh)])
                dst_poly = QPolygonF(dst_quad)
                q_persp = QTransform()
                if QTransform.quadToQuad(src_poly, dst_poly, q_persp):
                    p_tgt.setTransform(q_persp, True)
                    p_tgt.translate(qw * 0.5 + ox, qh * 0.5 + oy)
                    p_tgt.rotate(st.texture_rotation)
                    p_tgt.drawImage(QRectF(-tw / 2.0, -th / 2.0, tw, th), tex)
                    mapped_quad = True

            if not mapped_quad:
                br = qp.boundingRect()
                p_tgt.translate(br.center().x() + ox, br.center().y() + oy)
                p_tgt.rotate(st.texture_rotation)
                p_tgt.drawImage(QRectF(-tw / 2.0, -th / 2.0, tw, th), tex)
            p_tgt.restore()
            return True

        if ctx.display_quality == "outline":
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#60A5FA"), 1.2))
            painter.drawPath(qp)
            painter.restore()
            continue

        n_off = float(getattr(layer, "noise_offset", 6.0))
        n_sc = max(6.0, float(getattr(layer, "noise_scale", 48.0)))
        n_sketchy = bool(getattr(layer, "noise_extra_sketchy", False))
        n_intv = max(1, int(getattr(layer, "noise_interval", 1)))
        n_seed = 0.5 + (int(frame) // n_intv) * 1.7 if getattr(layer, "noise_animated", False) else 0.5
        qp_fill = _noisify_qpath(qp, n_off, n_sc, n_seed, n_sketchy) if getattr(layer, "noisy_fills", False) else qp

        is_liquid_composite = bool(
            layer.liquid_shapes_enabled
            and layer.paths
            and vpath is layer.paths[0]
        )

        def _build_stroke_qpath() -> QPainterPath:
            hidden_set = _effective_hidden_edges(vpath, layer.point_tracks, frame)
            if not is_liquid_composite and hidden_set and len(vpath.points) >= 2:
                sqp = _build_qpath(
                    vpath, rest_poses, curr_poses, layer.point_tracks, frame,
                    curver_pairs=c_pairs, mesh_data=m_data, boil=layer.wavy_noise,
                    smart_pts=sp_map, puppet_layer=p_lyr, skip_hidden_edges=True, layer=layer,
                )
            else:
                sqp = qp
            if has_trim and not qp.isEmpty():
                trim_sqp = QPainterPath()
                steps = 72
                a_raw = trim_start + trim_offset
                b_raw = exposure + trim_offset
                if vpath.closed:
                    a_mod = a_raw % 1.0
                    span_m = min(1.0, max(0.0, b_raw - a_raw))
                    segs = (
                        [(a_mod, a_mod + span_m)]
                        if a_mod + span_m <= 1.0
                        else [(a_mod, 1.0), (0.0, (a_mod + span_m) - 1.0)]
                    )
                else:
                    a_c = max(0.0, min(1.0, a_raw))
                    b_c = max(0.0, min(1.0, b_raw))
                    segs = [(a_c, b_c)] if b_c > a_c + 1e-4 else []
                for s_a, s_b in segs:
                    n_sub = max(4, int(round(steps * max(0.05, s_b - s_a))))
                    trim_sqp.moveTo(qp.pointAtPercent(max(0.0, min(1.0, s_a))))
                    for s_i in range(1, n_sub + 1):
                        u = max(0.0, min(1.0, s_a + (s_b - s_a) * (s_i / float(n_sub))))
                        trim_sqp.lineTo(qp.pointAtPercent(u))
                return trim_sqp
            return sqp

        def _draw_single_stroke(stroke_qp: QPainterPath, s_col: str, s_w: float, s_dash: bool, s_cap: str, s_join: str, allow_grad: bool = False) -> None:
            pen = QPen(
                QColor(s_col),
                max(0.2, float(s_w)),
                Qt.PenStyle.DashLine if s_dash else Qt.PenStyle.SolidLine,
            )
            if allow_grad and getattr(st, "stroke_effect", "plain") == "gradient":
                pen.setBrush(_make_gradient_brush(stroke_qp, s_col))
            pen.setCapStyle(cap_map.get(s_cap, Qt.PenCapStyle.RoundCap))
            pen.setJoinStyle(join_map.get(s_join, Qt.PenJoinStyle.RoundJoin))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(pen)
            if getattr(layer, "wavy_noise", False):
                n_lines = max(1, min(5, int(getattr(layer, "noise_line_count", 1))))
                for lc in range(n_lines):
                    painter.drawPath(_noisify_qpath(stroke_qp, n_off, n_sc, n_seed + lc * 1.3, n_sketchy))
            else:
                painter.drawPath(stroke_qp)

        def _draw_extra_strokes(stroke_qp: QPainterPath) -> None:
            for es in reversed(getattr(st, "extra_strokes", []) or []):
                if not isinstance(es, dict) or not es.get("enabled", True):
                    continue
                _draw_single_stroke(
                    stroke_qp,
                    str(es.get("color", "#FFFFFF")),
                    float(es.get("width", eff_stroke_w + 4.0)),
                    bool(es.get("dashed", False)),
                    str(es.get("cap", "round")),
                    str(es.get("join", "round")),
                    allow_grad=False,
                )

        if outline_pass is not None:
            ol_col = QColor(outline_pass[0])
            ol_w = max(0.0, float(outline_pass[1]))
            ol_pen_join = Qt.PenJoinStyle.RoundJoin
            ol_pen_cap = Qt.PenCapStyle.RoundCap
            collector = getattr(ctx, "outline_collector", None) if ctx is not None else None
            if collector is not None:
                wt = painter.worldTransform()
                if ctx.show_fills and st.fill_enabled:
                    collector.append(wt.map(qp_fill))
                    if ol_w > 0.01:
                        st_f = QPainterPathStroker()
                        st_f.setWidth(ol_w * 2.0)
                        st_f.setCapStyle(ol_pen_cap)
                        st_f.setJoinStyle(ol_pen_join)
                        collector.append(wt.map(st_f.createStroke(qp_fill)))
                if ctx.show_strokes and st.stroke_enabled and trim_span > 0.005:
                    stroke_qp = _build_stroke_qpath()
                    st_s = QPainterPathStroker()
                    st_s.setWidth(eff_stroke_w + ol_w * 2.0)
                    st_s.setCapStyle(ol_pen_cap)
                    st_s.setJoinStyle(ol_pen_join)
                    collector.append(wt.map(st_s.createStroke(stroke_qp)))
            else:
                if ctx.show_fills and st.fill_enabled:
                    painter.setBrush(QBrush(ol_col))
                    if ol_w > 0.01:
                        painter.setPen(QPen(ol_col, ol_w * 2.0, Qt.PenStyle.SolidLine, ol_pen_cap, ol_pen_join))
                    else:
                        painter.setPen(Qt.PenStyle.NoPen)
                    painter.drawPath(qp_fill)
                if ctx.show_strokes and st.stroke_enabled and trim_span > 0.005:
                    stroke_qp = _build_stroke_qpath()
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.setPen(QPen(ol_col, eff_stroke_w + ol_w * 2.0, Qt.PenStyle.SolidLine, ol_pen_cap, ol_pen_join))
                    painter.drawPath(stroke_qp)
            painter.restore()
            continue

        has_width_track = bool(
            layer.point_tracks
            and any(k.startswith(f"{vpath.id}:") and k.endswith(":width") for k in layer.point_tracks)
        )
        has_brush_variation = show_brushes and st.stroke_enabled and len(vpath.points) >= 2 and (
            has_width_track
            or st.brush_preset not in ("", "none", "solid", "ink")
            or any(
                abs(pt.width - 1.0) > 1e-3 or pt.opacity < 0.999 or pt.color_drift > 1e-3
                for pt in vpath.points
            )
        )
        if has_brush_variation and not is_liquid_composite and getattr(st, "stroke_effect", "plain") != "gradient":
            if ctx.show_fills and st.fill_enabled:
                fb_preset = getattr(st, "fill_brush_preset", "none") or "none"
                if show_brushes and fb_preset not in ("", "none", "solid"):
                    br_fb = qp_fill.boundingRect()
                    if br_fb.width() > 2.0 and br_fb.height() > 2.0:
                        from src.core.model.types import ShapeStyle as _ShapeStyle
                        painter.save()
                        painter.setClipPath(qp_fill, Qt.ClipOperation.IntersectClip)
                        step_fb = max(8.0, min(br_fb.width(), br_fb.height()) * 0.14)
                        fb_style = _ShapeStyle(
                            fill_enabled=False,
                            stroke_enabled=True,
                            stroke_color=st.fill_color,
                            stroke_width=step_fb * 0.95,
                            opacity=st.opacity,
                            brush_preset=fb_preset,
                            drift_color=st.drift_color,
                        )
                        span = br_fb.width() + br_fb.height()
                        d = -br_fb.height()
                        while d <= span:
                            p_a = Vec2(br_fb.left() + d, br_fb.bottom() + step_fb)
                            p_b = Vec2(br_fb.left() + d + br_fb.height(), br_fb.top() - step_fb)
                            _draw_variable_brush_stroke(
                                painter,
                                VectorPath(points=[VectorPoint(p_a), VectorPoint(p_b)], closed=False, style=fb_style),
                                None,
                                None,
                                None,
                                0.0,
                            )
                            d += step_fb * 0.85
                        painter.restore()
                else:
                    drew_dont_repeat_tex = _draw_dont_repeat_texture(painter)
                    if not drew_dont_repeat_tex:
                        painter.setBrush(_fill_brush())
                        if use_gap_fill and vpath.closed:
                            painter.setPen(QPen(QColor(eff_fill_col), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                        else:
                            painter.setPen(Qt.PenStyle.NoPen)
                        painter.drawPath(qp_fill)
                _draw_fill_effects(painter, qp_fill)
            if ctx.show_strokes and exposure > 0.005:
                if getattr(st, "extra_strokes", None):
                    _draw_extra_strokes(_build_stroke_qpath())
                _draw_variable_brush_stroke(
                    painter, vpath, rest_poses, curr_poses, layer.point_tracks, frame,
                    smart_pts=sp_map, trim_start=trim_start, exposure=exposure, trim_offset=trim_offset,
                    curver_pairs=c_pairs, mesh_data=m_data, boil=layer.wavy_noise, puppet_layer=p_lyr, layer=layer,
                    stroke_color_override=eff_stroke_col,
                    stroke_width_override=eff_stroke_w,
                )
        else:
            ext_depth = 0.0 if layer.id in ctx.skip_2d_extrude_ids else max(
                float(layer.vector_3d_depth) if layer.vector_3d_mode == "extrude" else 0.0,
                float(getattr(layer, "extrude_3d_depth", 0.0)),
            )
            if ctx.show_fills and ext_depth > 0.5:
                depth = ext_depth
                steps = max(4, min(18, int(depth / 2.5)))
                base_c = QColor(st.fill_color if st.fill_enabled else st.stroke_color)
                side_c = base_c.darker(155)
                ang_y = tf.rotate_y + ctx.cam_3d_angles[0]
                ang_x = tf.rotate_x + ctx.cam_3d_angles[1]
                dx_step = (math.sin(math.radians(ang_y)) * depth + depth * 0.25) / steps
                dy_step = (-math.sin(math.radians(ang_x)) * depth + depth * 0.25) / steps
                painter.save()
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(side_c))
                for si in range(steps, 0, -1):
                    painter.save()
                    painter.translate(dx_step * si, dy_step * si)
                    painter.drawPath(qp)
                    painter.restore()
                painter.restore()
            if ctx.show_fills and st.fill_enabled:
                fb_preset = getattr(st, "fill_brush_preset", "none") or "none"
                if show_brushes and fb_preset not in ("", "none", "solid"):
                    br_fb = qp_fill.boundingRect()
                    if br_fb.width() > 2.0 and br_fb.height() > 2.0:
                        from src.core.model.types import ShapeStyle as _ShapeStyle
                        painter.save()
                        painter.setClipPath(qp_fill, Qt.ClipOperation.IntersectClip)
                        step_fb = max(8.0, min(br_fb.width(), br_fb.height()) * 0.14)
                        fb_style = _ShapeStyle(
                            fill_enabled=False,
                            stroke_enabled=True,
                            stroke_color=st.fill_color,
                            stroke_width=step_fb * 0.95,
                            opacity=st.opacity,
                            brush_preset=fb_preset,
                            drift_color=st.drift_color,
                        )
                        span = br_fb.width() + br_fb.height()
                        d = -br_fb.height()
                        while d <= span:
                            p_a = Vec2(br_fb.left() + d, br_fb.bottom() + step_fb)
                            p_b = Vec2(br_fb.left() + d + br_fb.height(), br_fb.top() - step_fb)
                            _draw_variable_brush_stroke(
                                painter,
                                VectorPath(points=[VectorPoint(p_a), VectorPoint(p_b)], closed=False, style=fb_style),
                                None,
                                None,
                                None,
                                0.0,
                            )
                            d += step_fb * 0.85
                        painter.restore()
                else:
                    drew_dont_repeat_tex = _draw_dont_repeat_texture(painter)
                    if not drew_dont_repeat_tex:
                        painter.setBrush(_fill_brush())
                        if use_gap_fill and vpath.closed:
                            painter.setPen(QPen(QColor(eff_fill_col), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                        else:
                            painter.setPen(Qt.PenStyle.NoPen)
                        painter.drawPath(qp_fill)
                _draw_fill_effects(painter, qp_fill)
            if ctx.show_fills and layer.vector_3d_mode in ("inflate", "lathe") and st.fill_enabled:
                br = qp.boundingRect()
                if br.width() > 2 and br.height() > 2:
                    painter.save()
                    painter.setClipPath(qp, Qt.ClipOperation.IntersectClip)
                    grad3d = QLinearGradient(br.topLeft(), br.bottomRight())
                    has_tex = bool(st.texture_path)
                    base_c = QColor(st.fill_color)
                    if layer.vector_3d_mode == "lathe":
                        grad3d = QLinearGradient(QPointF(br.left(), br.center().y()), QPointF(br.right(), br.center().y()))
                        if has_tex:
                            grad3d.setColorAt(0.0, QColor(0, 0, 0, 115))
                            grad3d.setColorAt(0.35, QColor(255, 255, 255, 95))
                            grad3d.setColorAt(0.75, QColor(0, 0, 0, 0))
                            grad3d.setColorAt(1.0, QColor(0, 0, 0, 130))
                        else:
                            grad3d.setColorAt(0.0, base_c.darker(160))
                            grad3d.setColorAt(0.35, base_c.lighter(145))
                            grad3d.setColorAt(0.75, base_c)
                            grad3d.setColorAt(1.0, base_c.darker(180))
                    else:
                        if has_tex:
                            grad3d.setColorAt(0.0, QColor(255, 255, 255, 95))
                            grad3d.setColorAt(0.55, QColor(0, 0, 0, 0))
                            grad3d.setColorAt(1.0, QColor(0, 0, 0, 115))
                        else:
                            grad3d.setColorAt(0.0, base_c.lighter(150))
                            grad3d.setColorAt(0.55, base_c)
                            grad3d.setColorAt(1.0, base_c.darker(165))
                    painter.setBrush(QBrush(grad3d))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.drawPath(qp)
                    painter.restore()
            if ctx.show_strokes and st.stroke_enabled and trim_span > 0.005:
                stroke_qp = _build_stroke_qpath()
                _draw_extra_strokes(stroke_qp)
                _draw_single_stroke(
                    stroke_qp,
                    eff_stroke_col,
                    eff_stroke_w,
                    bool(getattr(st, "stroke_dashed", False)),
                    getattr(st, "stroke_cap", "round"),
                    getattr(st, "stroke_join", "round"),
                    allow_grad=True,
                )
        if blur_img is not None:
            painter.end()
            painter = outer_painter
            painter.drawImage(blur_origin, _blur_qimage_box(blur_img, blur_rad))
        painter.restore()
    if vec_img is not None and vec_cache_key is not None:
        global _VEC_IMG_CACHE_BYTES
        if painter.isActive():
            painter.end()
        painter = vec_outer_painter
        try:
            vb = int(vec_img.sizeInBytes())
        except Exception:
            vb = int(vec_img.bytesPerLine() * max(0, vec_img.height()))
        prev_vb = _VEC_IMG_CACHE_ENTRY_BYTES.pop(vec_cache_key, 0)
        if prev_vb:
            _VEC_IMG_CACHE_BYTES = max(0, _VEC_IMG_CACHE_BYTES - prev_vb)
        _VEC_IMG_CACHE.pop(vec_cache_key, None)
        if vb <= _VEC_IMG_CACHE_MAX_BYTES:
            _VEC_IMG_CACHE[vec_cache_key] = (vec_ox, vec_oy, vec_bw, vec_bh, vec_img)
            _VEC_IMG_CACHE_ENTRY_BYTES[vec_cache_key] = vb
            _VEC_IMG_CACHE_BYTES += vb
            _VEC_IMG_CACHE.move_to_end(vec_cache_key)
            _trim_vec_img_cache()
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.drawImage(QRectF(vec_ox, vec_oy, vec_bw, vec_bh), vec_img)
        painter.restore()
