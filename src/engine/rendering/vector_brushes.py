"""Vector path building, liquid boolean shapes, ABR brush tinting, and variable strokes."""
from __future__ import annotations

from collections import OrderedDict
import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPainterPath, QPen, QPolygonF, QTransform

from src.core.interpolation.evaluator import evaluate_track
from src.core.math.vec2 import Vec2
from src.core.model.layers import VectorLayer
from src.core.model.shapes import VectorPath, VectorPoint
from src.core.rigging.curver import deform_point_by_curver_pairs
from src.core.rigging.mesh import deform_point_by_mesh
from src.core.rigging.puppet_warp import deform_point_by_puppet_mesh
from src.core.rigging.solver import (
    BoneWorldPose,
    deform_layer_local_point_with_bones,
    deform_layer_local_xy_with_bones,
    deform_xy_with_bones,
    precompute_layer_bone_xform,
)
from src.engine.rendering.natural_brush_renderer import (
    build_normal_offset_qpath,
    clear_natural_stroke_cache,
    configure_natural_stroke_cache,
    draw_natural_media_runs,
    draw_tapered_ink_run,
    group_continuous_runs,
    merge_run_to_qpath,
)

_ABR_QIMAGE_CACHE: OrderedDict[tuple[str, int, int, int], QImage] = OrderedDict()
_ABR_QIMAGE_CACHE_MAX: int = 96


def configure_abr_cache_limits(low_ram: bool) -> None:
    global _ABR_QIMAGE_CACHE_MAX
    _ABR_QIMAGE_CACHE_MAX = 48 if low_ram else 96
    while len(_ABR_QIMAGE_CACHE) > _ABR_QIMAGE_CACHE_MAX:
        _ABR_QIMAGE_CACHE.popitem(last=False)
    configure_natural_stroke_cache(low_ram)


def clear_abr_cache() -> None:
    _ABR_QIMAGE_CACHE.clear()
    clear_natural_stroke_cache()


def _noisify_qpath(
    qp: QPainterPath,
    offset_px: float,
    scale_px: float,
    seed: float = 0.5,
    extra_sketchy: bool = False,
) -> QPainterPath:
    """Subdivide and displace a QPainterPath along its normal for Moho Pro Noise Settings."""
    total_len = qp.length()
    if total_len < 4.0 or offset_px <= 0.05:
        return qp
    step = max(4.0, min(18.0, scale_px * 0.28))
    n_steps = max(12, min(260, int(total_len / step)))
    freq = max(1.5, total_len / max(12.0, scale_px))
    amp = offset_px * (1.45 if extra_sketchy else 0.75)
    out = QPainterPath()
    for i in range(n_steps + 1):
        pct = min(1.0, i / n_steps)
        pt = qp.pointAtPercent(pct)
        ang_deg = qp.angleAtPercent(pct)
        rad = math.radians(ang_deg + 90.0)
        n = (
            math.sin(pct * freq * math.tau + seed) * 0.6
            + math.cos(pct * freq * 1.7 * math.tau + seed * 1.3) * 0.4
        ) * amp
        nx, ny = pt.x() + math.cos(rad) * n, pt.y() - math.sin(rad) * n
        if i == 0:
            out.moveTo(nx, ny)
        else:
            out.lineTo(nx, ny)
    return out


def _warp_qpt_helper(
    qpt: QPointF,
    curver_pairs: list | None,
    mesh_data: tuple | None,
    puppet_layer,
    frame: float,
    rest_poses: dict[str, BoneWorldPose] | None,
    curr_poses: dict[str, BoneWorldPose] | None,
) -> QPointF:
    px, py = qpt.x(), qpt.y()
    if curver_pairs:
        dp = deform_point_by_curver_pairs(Vec2(px, py), curver_pairs)
        px, py = dp.x, dp.y
    if mesh_data is not None:
        r_pts, c_pts, H = mesh_data
        mp = deform_point_by_mesh(Vec2(px, py), r_pts, c_pts, H)
        px, py = mp.x, mp.y
    if puppet_layer is not None:
        pp = deform_point_by_puppet_mesh(puppet_layer, Vec2(px, py), frame, rest_poses=rest_poses, curr_poses=curr_poses)
        px, py = pp.x, pp.y
    return QPointF(px, py)


def _deform_pre_warp_helper(
    raw_v: Vec2,
    pt: VectorPoint,
    idx: int,
    vpath_id: str,
    point_tracks: dict | None,
    smart_pts: dict | None,
    rest_poses: dict[str, BoneWorldPose] | None,
    curr_poses: dict[str, BoneWorldPose] | None,
    layer,
    frame: float,
    boil: bool,
    include_tracks: bool = True,
    layer_bone_xform=None,
) -> QPointF:
    px, py = raw_v.x, raw_v.y
    if include_tracks and point_tracks:
        tx = point_tracks.get(f"{vpath_id}:{idx}:x")
        ty = point_tracks.get(f"{vpath_id}:{idx}:y")
        if tx is not None:
            px += float(evaluate_track(tx, frame)) - pt.pos.x
        if ty is not None:
            py += float(evaluate_track(ty, frame)) - pt.pos.y
    if smart_pts:
        sd = smart_pts.get(f"{vpath_id}:{idx}")
        if sd is not None:
            px += sd.x
            py += sd.y
    if rest_poses and curr_poses and pt.bone_weights:
        if layer_bone_xform is not None:
            px, py = deform_layer_local_xy_with_bones(px, py, pt.bone_weights, rest_poses, curr_poses, layer_bone_xform)
        elif layer is not None:
            p = deform_layer_local_point_with_bones(Vec2(px, py), pt.bone_weights, layer, frame, rest_poses, curr_poses)
            px, py = p.x, p.y
        else:
            px, py = deform_xy_with_bones(px, py, pt.bone_weights, rest_poses, curr_poses)
    if boil:
        f_step = int(frame)
        px += math.sin(f_step * 1.9 + idx * 2.7) * 1.8
        py += math.cos(f_step * 2.3 + idx * 3.1) * 1.8
    return QPointF(px, py)


def _build_qpath(
    vpath: VectorPath,
    rest_poses: dict[str, BoneWorldPose] | None = None,
    curr_poses: dict[str, BoneWorldPose] | None = None,
    point_tracks: dict | None = None,
    frame: float = 0.0,
    curver_pairs: list | None = None,
    mesh_data: tuple | None = None,
    boil: bool = False,
    smart_pts: dict | None = None,
    puppet_layer=None,
    skip_hidden_edges: bool = False,
    layer=None,
) -> QPainterPath:
    qp = QPainterPath()
    pts = vpath.points
    if not pts:
        return qp

    has_spatial_warp = bool(curver_pairs or mesh_data is not None or puppet_layer is not None)
    layer_bone_xform = (
        precompute_layer_bone_xform(layer, frame)
        if (layer is not None and rest_poses and curr_poses)
        else None
    )

    def _warp_qpt(qpt: QPointF) -> QPointF:
        return _warp_qpt_helper(qpt, curver_pairs, mesh_data, puppet_layer, frame, rest_poses, curr_poses)

    def _deform_pre_warp(raw_v: Vec2, pt: VectorPoint, idx: int, include_tracks: bool = True) -> QPointF:
        return _deform_pre_warp_helper(
            raw_v, pt, idx, vpath.id, point_tracks, smart_pts, rest_poses, curr_poses, layer, frame, boil, include_tracks,
            layer_bone_xform=layer_bone_xform,
        )

    def _pt_pos(idx: int) -> QPointF:
        pt = pts[idx]
        return _deform_pre_warp(pt.pos, pt, idx, include_tracks=True)

    if getattr(vpath, "subpaths", None):
        qp.setFillRule(Qt.FillRule.OddEvenFill)
        for sp_pts in vpath.subpaths:
            if not sp_pts:
                continue
            sp_pos = [_deform_pre_warp(p_it.pos, p_it, i_it, include_tracks=False) for i_it, p_it in enumerate(sp_pts)]
            qp.moveTo(sp_pos[0])
            n_sp = len(sp_pts)
            lim_sp = n_sp if vpath.closed else n_sp - 1
            for i in range(lim_sp):
                j = (i + 1) % n_sp
                p0, p1 = sp_pts[i], sp_pts[j]
                end_pt = sp_pos[j]
                if p0.handle_out is not None or p1.handle_in is not None:
                    c1 = _deform_pre_warp(p0.handle_out, p0, i, include_tracks=False) if p0.handle_out else sp_pos[i]
                    c2 = _deform_pre_warp(p1.handle_in, p1, j, include_tracks=False) if p1.handle_in else end_pt
                    qp.cubicTo(c1, c2, end_pt)
                else:
                    qp.lineTo(end_pt)
            if vpath.closed:
                qp.closeSubpath()
    else:
        hidden_set = _effective_hidden_edges(vpath, point_tracks, frame) if skip_hidden_edges else set()
        count = len(pts)
        limit = count if vpath.closed else count - 1
        curv_tr = point_tracks.get(f"{vpath.id}:curvature") if point_tracks else None
        curvature = max(0.0, min(1.0, float(evaluate_track(curv_tr, frame)))) if curv_tr is not None else None
        pos_cache = [_pt_pos(idx) for idx in range(count)]

        def _handle_qpt(pt: VectorPoint, idx: int, kind: str) -> QPointF:
            raw_h = pt.handle_in if kind == "hin" else pt.handle_out
            if raw_h is None:
                return pos_cache[idx]
            hx, hy = raw_h.x, raw_h.y
            if point_tracks:
                tdx = point_tracks.get(f"{vpath.id}:{idx}:{kind}_dx")
                tdy = point_tracks.get(f"{vpath.id}:{idx}:{kind}_dy")
                if tdx is not None:
                    hx = pt.pos.x + float(evaluate_track(tdx, frame))
                if tdy is not None:
                    hy = pt.pos.y + float(evaluate_track(tdy, frame))
            return _deform_pre_warp(Vec2(hx, hy), pt, idx, include_tracks=True)

        if not hidden_set:
            qp.moveTo(pos_cache[0])
        need_move = bool(hidden_set)
        for i in range(limit):
            if i in hidden_set:
                need_move = True
                continue
            j = (i + 1) % count
            if need_move:
                qp.moveTo(pos_cache[i])
                need_move = False
            p0 = pts[i]
            p1 = pts[j]
            end_pt = pos_cache[j]
            if curvature is not None and count >= 3:
                prev_p = pos_cache[(i - 1) % count] if (vpath.closed or i > 0) else pos_cache[i]
                next_p = pos_cache[(j + 1) % count] if (vpath.closed or j + 1 < count) else pos_cache[j]
                k = 0.25 * curvature
                c1 = pos_cache[i] + (pos_cache[j] - prev_p) * k
                c2 = pos_cache[j] - (next_p - pos_cache[i]) * k
                qp.cubicTo(c1, c2, end_pt)
            elif p0.handle_out is not None or p1.handle_in is not None:
                c1 = _handle_qpt(p0, i, "hout") if p0.handle_out else pos_cache[i]
                c2 = _handle_qpt(p1, j, "hin") if p1.handle_in else end_pt
                qp.cubicTo(c1, c2, end_pt)
            else:
                qp.lineTo(end_pt)

        if vpath.closed and not hidden_set:
            qp.closeSubpath()

    if not has_spatial_warp:
        return qp

    warped = QPainterPath()
    warped.setFillRule(qp.fillRule())
    n_el = qp.elementCount()
    idx_el = 0
    cur_pt = QPointF(0.0, 0.0)
    while idx_el < n_el:
        el = qp.elementAt(idx_el)
        if el.type == QPainterPath.ElementType.MoveToElement:
            cur_pt = QPointF(el.x, el.y)
            warped.moveTo(_warp_qpt(cur_pt))
            idx_el += 1
        elif el.type == QPainterPath.ElementType.LineToElement:
            end_pt = QPointF(el.x, el.y)
            dist = math.hypot(end_pt.x() - cur_pt.x(), end_pt.y() - cur_pt.y())
            n_sub = max(1, min(48, int(math.ceil(dist / 14.0))))
            for s_i in range(1, n_sub + 1):
                t = s_i / float(n_sub)
                sp = QPointF(cur_pt.x() + (end_pt.x() - cur_pt.x()) * t, cur_pt.y() + (end_pt.y() - cur_pt.y()) * t)
                warped.lineTo(_warp_qpt(sp))
            cur_pt = end_pt
            idx_el += 1
        elif el.type == QPainterPath.ElementType.CurveToElement and idx_el + 2 < n_el:
            c1_el = el
            c2_el = qp.elementAt(idx_el + 1)
            end_el = qp.elementAt(idx_el + 2)
            p0 = cur_pt
            c1 = QPointF(c1_el.x, c1_el.y)
            c2 = QPointF(c2_el.x, c2_el.y)
            p3 = QPointF(end_el.x, end_el.y)
            chord = (
                math.hypot(c1.x() - p0.x(), c1.y() - p0.y())
                + math.hypot(c2.x() - c1.x(), c2.y() - c1.y())
                + math.hypot(p3.x() - c2.x(), p3.y() - c2.y())
            )
            n_sub = max(3, min(48, int(math.ceil(chord / 14.0))))
            for s_i in range(1, n_sub + 1):
                t = s_i / float(n_sub)
                mt = 1.0 - t
                bx = (mt * mt * mt) * p0.x() + 3.0 * (mt * mt * t) * c1.x() + 3.0 * (mt * t * t) * c2.x() + (t * t * t) * p3.x()
                by = (mt * mt * mt) * p0.y() + 3.0 * (mt * mt * t) * c1.y() + 3.0 * (mt * t * t) * c2.y() + (t * t * t) * p3.y()
                warped.lineTo(_warp_qpt(QPointF(bx, by)))
            cur_pt = p3
            idx_el += 3
        else:
            idx_el += 1
    if vpath.closed and not (skip_hidden_edges and _effective_hidden_edges(vpath, point_tracks, frame)):
        warped.closeSubpath()
    return warped


def _build_liquid_qpath(
    layer: VectorLayer,
    rest_poses: dict[str, BoneWorldPose] | None,
    curr_poses: dict[str, BoneWorldPose] | None,
    frame: float,
) -> QPainterPath:
    """Combine, Subtract, Intersect, or Blend paths in a Liquid Shapes VectorLayer."""
    acc = _build_qpath(layer.paths[0], rest_poses, curr_poses, layer.point_tracks, frame)
    for vp in layer.paths[1:]:
        if int(frame + 1e-6) < getattr(vp, "start_frame", 0):
            continue
        op = vp.liquid_op
        if op == "clip":
            continue
        qp = _build_qpath(vp, rest_poses, curr_poses, layer.point_tracks, frame)
        if op == "subtract":
            acc = acc.subtracted(qp)
        elif op == "intersect":
            acc = acc.intersected(qp)
        elif op == "blend":
            r0 = acc.boundingRect()
            r1 = qp.boundingRect()
            c0, c1 = r0.center(), r1.center()
            dist = math.hypot(c1.x() - c0.x(), c1.y() - c0.y())
            rad = max(6.0, min(r0.width(), r0.height(), r1.width(), r1.height()) * 0.35)
            if 1.0 < dist < (r0.width() + r1.width()) * 1.1:
                nx, ny = -(c1.y() - c0.y()) / dist, (c1.x() - c0.x()) / dist
                mid = QPointF(0.5 * (c0.x() + c1.x()), 0.5 * (c0.y() + c1.y()))
                bridge = QPainterPath(QPointF(c0.x() + nx * rad, c0.y() + ny * rad))
                bridge.quadTo(QPointF(mid.x() + nx * rad * 0.35, mid.y() + ny * rad * 0.35), QPointF(c1.x() + nx * rad, c1.y() + ny * rad))
                bridge.lineTo(QPointF(c1.x() - nx * rad, c1.y() - ny * rad))
                bridge.quadTo(QPointF(mid.x() - nx * rad * 0.35, mid.y() - ny * rad * 0.35), QPointF(c0.x() - nx * rad, c0.y() - ny * rad))
                bridge.closeSubpath()
                acc = acc.united(bridge)
            acc = acc.united(qp)
        else:
            acc = acc.united(qp)
    return acc.simplified()


def _get_abr_tinted_qimage(preset_id: str, r: int, g: int, b: int) -> QImage | None:
    """Return a cached tinted RGBA QImage for a Photoshop .abr brush tip."""
    key = (preset_id, r, g, b)
    cached = _ABR_QIMAGE_CACHE.get(key)
    if cached is not None:
        _ABR_QIMAGE_CACHE.move_to_end(key)
        return cached
    from src.core.brushes.abr_loader import get_abr_tip

    tip = get_abr_tip(preset_id)
    if tip is None:
        return None
    if getattr(tip, "rgba", None) is not None:
        rgba_key = (preset_id, -1, -1, -1)
        hit_rgba = _ABR_QIMAGE_CACHE.get(rgba_key)
        if hit_rgba is not None:
            _ABR_QIMAGE_CACHE.move_to_end(rgba_key)
            return hit_rgba
        src_rgba = np.ascontiguousarray(tip.rgba, dtype=np.uint8)
        rh, rw = src_rgba.shape[:2]
        qimg = QImage(src_rgba.data, rw, rh, rw * 4, QImage.Format.Format_RGBA8888).copy()
        _ABR_QIMAGE_CACHE[rgba_key] = qimg
        _ABR_QIMAGE_CACHE.move_to_end(rgba_key)
        while len(_ABR_QIMAGE_CACHE) > _ABR_QIMAGE_CACHE_MAX:
            _ABR_QIMAGE_CACHE.popitem(last=False)
        return qimg
    alpha = tip.alpha
    h, w = alpha.shape[:2]
    rgba = np.empty((h, w, 4), dtype=np.uint8)
    rgba[..., 0] = r
    rgba[..., 1] = g
    rgba[..., 2] = b
    rgba[..., 3] = alpha
    qimg = QImage(rgba.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
    _ABR_QIMAGE_CACHE[key] = qimg
    _ABR_QIMAGE_CACHE.move_to_end(key)
    while len(_ABR_QIMAGE_CACHE) > _ABR_QIMAGE_CACHE_MAX:
        _ABR_QIMAGE_CACHE.popitem(last=False)
    return qimg


def _effective_hidden_edges(vpath: VectorPath, point_tracks: dict | None, frame: float) -> set[int]:
    """Return the set of hidden segment indices for vpath at frame, combining static + animated :hide_edge tracks."""
    hidden_set = set(getattr(vpath, "hidden_edges", ()))
    if point_tracks:
        prefix = f"{vpath.id}:"
        suffix = ":hide_edge"
        for k, tr in point_tracks.items():
            if k.startswith(prefix) and k.endswith(suffix):
                mid = k[len(prefix) : -len(suffix)]
                if mid.isdigit():
                    seg_i = int(mid)
                    if float(evaluate_track(tr, frame)) >= 0.5:
                        hidden_set.add(seg_i)
                    else:
                        hidden_set.discard(seg_i)
    return hidden_set


def _draw_variable_brush_stroke(
    painter: QPainter,
    vpath: VectorPath,
    rest_poses: dict[str, BoneWorldPose] | None,
    curr_poses: dict[str, BoneWorldPose] | None,
    point_tracks: dict | None,
    frame: float,
    smart_pts: dict[str, Vec2] | None = None,
    trim_start: float = 0.0,
    exposure: float = 1.0,
    trim_offset: float = 0.0,
    curver_pairs: list | None = None,
    mesh_data: tuple | None = None,
    boil: bool = False,
    puppet_layer=None,
    layer=None,
    stroke_color_override: str | None = None,
    stroke_width_override: float | None = None,
) -> None:
    """Render Moho 14.3-style vector brush strokes with per-point width, opacity & color drift."""
    pts = vpath.points
    count = len(pts)
    if count < 2:
        return
    st = vpath.style
    eff_sc = stroke_color_override if stroke_color_override is not None else st.stroke_color
    eff_sw = float(stroke_width_override) if stroke_width_override is not None else float(st.stroke_width)
    c_base = QColor(eff_sc)
    if not c_base.isValid():
        c_base = QColor("#000000")
    c_drift = QColor(st.drift_color)
    if not c_drift.isValid():
        c_drift = QColor(c_base)
    has_spatial_warp = bool(curver_pairs or mesh_data is not None or puppet_layer is not None)

    def _warp_qpt_s(qpt: QPointF) -> QPointF:
        return _warp_qpt_helper(qpt, curver_pairs, mesh_data, puppet_layer, frame, rest_poses, curr_poses)

    def _deform_vec_s(raw_v: Vec2, pt: VectorPoint, idx: int) -> QPointF:
        return _deform_pre_warp_helper(
            raw_v, pt, idx, vpath.id, point_tracks, smart_pts, rest_poses, curr_poses, layer, frame, boil, True,
        )

    def _pt_pos(idx: int) -> QPointF:
        return _deform_vec_s(pts[idx].pos, pts[idx], idx)

    def _pt_width(idx: int) -> float:
        if point_tracks:
            tw = point_tracks.get(f"{vpath.id}:{idx}:width")
            if tw is not None:
                return float(evaluate_track(tw, frame))
        return pts[idx].width

    limit = count if vpath.closed else count - 1
    hidden_set = _effective_hidden_edges(vpath, point_tracks, frame)
    has_trim = (trim_start > 0.001 or exposure < 0.999 or abs(trim_offset) > 0.001)
    trim_span = max(0.0, exposure - trim_start)
    if has_trim and trim_span <= 0.001:
        return

    raw_segs: list[tuple[int, int, QPainterPath, float, int, int, int, float, float, float, float]] = []
    total_len = 0.0
    for i in range(limit):
        if i in hidden_set:
            continue
        j = (i + 1) % count
        p0, p1 = pts[i], pts[j]
        q0, q1 = _pt_pos(i), _pt_pos(j)
        w0, w1 = _pt_width(i), _pt_width(j)

        drift = max(0.0, min(1.0, 0.5 * (p0.color_drift + p1.color_drift)))
        r = int(c_base.red() + (c_drift.red() - c_base.red()) * drift)
        g = int(c_base.green() + (c_drift.green() - c_base.green()) * drift)
        b = int(c_base.blue() + (c_drift.blue() - c_base.blue()) * drift)
        op = max(0.03, min(1.0, 0.5 * (p0.opacity + p1.opacity)))
        w = max(0.5, eff_sw * 0.5 * (w0 + w1))

        seg = QPainterPath(q0)
        if p0.handle_out is not None or p1.handle_in is not None:
            def _h_s(pt_s: VectorPoint, idx_s: int, kind_s: str, fb: QPointF) -> QPointF:
                rh = pt_s.handle_in if kind_s == "hin" else pt_s.handle_out
                if rh is None:
                    return fb
                hx, hy = rh.x, rh.y
                if point_tracks:
                    tdx = point_tracks.get(f"{vpath.id}:{idx_s}:{kind_s}_dx")
                    tdy = point_tracks.get(f"{vpath.id}:{idx_s}:{kind_s}_dy")
                    if tdx is not None:
                        hx = pt_s.pos.x + float(evaluate_track(tdx, frame))
                    if tdy is not None:
                        hy = pt_s.pos.y + float(evaluate_track(tdy, frame))
                return _deform_vec_s(Vec2(hx, hy), pt_s, idx_s)

            c1 = _h_s(p0, i, "hout", q0) if p0.handle_out else q0
            c2 = _h_s(p1, j, "hin", q1) if p1.handle_in else q1
            if has_spatial_warp:
                chord = (
                    math.hypot(c1.x() - q0.x(), c1.y() - q0.y())
                    + math.hypot(c2.x() - c1.x(), c2.y() - c1.y())
                    + math.hypot(q1.x() - c2.x(), q1.y() - c2.y())
                )
                n_sub = max(3, min(48, int(math.ceil(chord / 14.0))))
                seg = QPainterPath(_warp_qpt_s(q0))
                for s_i in range(1, n_sub + 1):
                    t = s_i / float(n_sub)
                    mt = 1.0 - t
                    bx = (mt * mt * mt) * q0.x() + 3.0 * (mt * mt * t) * c1.x() + 3.0 * (mt * t * t) * c2.x() + (t * t * t) * q1.x()
                    by = (mt * mt * mt) * q0.y() + 3.0 * (mt * mt * t) * c1.y() + 3.0 * (mt * t * t) * c2.y() + (t * t * t) * q1.y()
                    seg.lineTo(_warp_qpt_s(QPointF(bx, by)))
            else:
                seg.cubicTo(c1, c2, q1)
        else:
            if has_spatial_warp:
                dist = math.hypot(q1.x() - q0.x(), q1.y() - q0.y())
                n_sub = max(1, min(48, int(math.ceil(dist / 14.0))))
                seg = QPainterPath(_warp_qpt_s(q0))
                for s_i in range(1, n_sub + 1):
                    t = s_i / float(n_sub)
                    sp = QPointF(q0.x() + (q1.x() - q0.x()) * t, q0.y() + (q1.y() - q0.y()) * t)
                    seg.lineTo(_warp_qpt_s(sp))
            else:
                seg.lineTo(q1)
        slen = max(1e-4, float(seg.length()))
        raw_segs.append((i, j, seg, slen, r, g, b, op, w, w0, w1))
        total_len += slen

    if not raw_segs or total_len <= 1e-4:
        return

    if has_trim:
        a_raw = trim_start + trim_offset
        b_raw = exposure + trim_offset
        if vpath.closed:
            a_mod = a_raw % 1.0
            span_m = min(1.0, max(0.0, b_raw - a_raw))
            vis_intervals = (
                [(a_mod, a_mod + span_m)]
                if a_mod + span_m <= 1.0
                else [(a_mod, 1.0), (0.0, (a_mod + span_m) - 1.0)]
            )
        else:
            vis_intervals = [(max(0.0, a_raw), min(1.0, b_raw))]
    else:
        vis_intervals = [(0.0, 1.0)]

    def _slice_seg(src_seg: QPainterPath, t0: float, t1: float) -> QPainterPath:
        if t0 <= 1e-4 and t1 >= 1.0 - 1e-4:
            return src_seg
        steps = max(4, int(round((t1 - t0) * 28)))
        out_p = QPainterPath(src_seg.pointAtPercent(t0))
        for k_s in range(1, steps + 1):
            tk = t0 + (t1 - t0) * (k_s / float(steps))
            out_p.lineTo(src_seg.pointAtPercent(min(1.0, max(0.0, tk))))
        return out_p

    draw_list: list[tuple[int, QPainterPath, int, int, int, float, float, float, float]] = []
    acc_len = 0.0
    for seg_idx, _j, seg, slen, r, g, b, op, w, w0, w1 in raw_segs:
        u0 = acc_len / total_len
        u1 = (acc_len + slen) / total_len
        acc_len += slen
        if not has_trim:
            draw_list.append((seg_idx, seg, r, g, b, op, w, w0, w1))
            continue
        du = max(1e-6, u1 - u0)
        for va, vb in vis_intervals:
            ov0 = max(u0, va)
            ov1 = min(u1, vb)
            if ov1 - ov0 > 1e-5:
                t0 = max(0.0, min(1.0, (ov0 - u0) / du))
                t1 = max(0.0, min(1.0, (ov1 - u0) / du))
                draw_list.append((seg_idx, _slice_seg(seg, t0, t1), r, g, b, op, w, w0, w1))

    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)

    # 1. Unified Natural Media Brush Engine (single source of truth with previews, zero joint dots)
    from src.core.brushes.natural_media import get_natural_brush_spec
    nat_spec = get_natural_brush_spec(st.brush_preset)
    if nat_spec is not None and draw_list:
        runs = group_continuous_runs(draw_list)
        draw_natural_media_runs(painter, runs, nat_spec, st.stroke_width, vpath.closed, str(vpath.id))
        painter.restore()
        return

    # 2. Unified Continuous-Run Legacy Presets (eliminates overlapping semi-transparent round caps!)
    _CONTINUOUS_PRESETS = {
        "neon", "dotted", "dashed", "calligraphy", "charcoal", "chalk", "pencil",
        "marker", "airbrush", "watercolor", "oil_paint", "dry_brush", "crayon",
        "sumi_e", "fan_bristle", "rough_bristle", "erodible_sketch", "wet_bleed",
        "pencil_sketchy_01", "pencil_sketchy_02", "pencil_flat", "pencil_shader",
        "stitch", "double_line", "hatched_pen", "stipple_wash", "fountain_pen",
    }
    if st.brush_preset in _CONTINUOUS_PRESETS and draw_list:
        runs = group_continuous_runs(draw_list)
        for run in runs:
            full_qp = merge_run_to_qpath(run)
            cnt_r = max(1, len(run))
            r = int(round(sum(it[2] for it in run) / cnt_r))
            g = int(round(sum(it[3] for it in run) / cnt_r))
            b = int(round(sum(it[4] for it in run) / cnt_r))
            op = max(0.03, min(1.0, sum(it[5] for it in run) / cnt_r))
            w = max(0.6, sum(it[6] for it in run) / cnt_r)
            col = QColor(r, g, b, int(255 * op))
            pr = st.brush_preset

            if pr == "fountain_pen":
                draw_tapered_ink_run(painter, run, st.stroke_width, vpath.closed, stroke_kind="dip_nib")
            elif pr == "neon":
                for mult, alpha in ((2.4, 45), (1.6, 105)):
                    painter.setPen(QPen(QColor(r, g, b, alpha), w * mult, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                    painter.drawPath(full_qp)
                painter.setPen(QPen(QColor(255, 255, 255, int(245 * op)), max(1.0, w * 0.45), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPath(full_qp)
            elif pr == "dotted":
                painter.setPen(QPen(col, w * 0.9, Qt.PenStyle.DotLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPath(full_qp)
            elif pr == "dashed":
                painter.setPen(QPen(col, w * 0.9, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPath(full_qp)
            elif pr == "stitch":
                st_pen = QPen(col, max(1.2, w * 0.6), Qt.PenStyle.DashLine, Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.RoundJoin)
                st_pen.setDashPattern([3.0, 2.5])
                painter.setPen(st_pen)
                painter.drawPath(full_qp)
            elif pr == "calligraphy":
                painter.setPen(QPen(col, w * 1.15, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.MiterJoin))
                painter.drawPath(full_qp)
            elif pr in ("charcoal", "chalk"):
                painter.setPen(QPen(QColor(r, g, b, int(92 * op)), w * 1.15, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPath(full_qp)
                painter.setPen(QPen(col, w * 0.85, Qt.PenStyle.DotLine if pr == "chalk" else Qt.PenStyle.DashDotLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPath(full_qp)
            elif pr == "pencil":
                painter.setPen(QPen(QColor(r, g, b, int(215 * op)), max(0.8, w * 0.65), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPath(full_qp)
                painter.setPen(QPen(QColor(r, g, b, int(105 * op)), max(0.8, w * 0.85), Qt.PenStyle.DotLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPath(full_qp.translated(0.6, -0.5))
            elif pr == "marker":
                painter.setPen(QPen(QColor(r, g, b, int(175 * op)), w * 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.BevelJoin))
                painter.drawPath(full_qp)
            elif pr == "airbrush":
                for mult, a_frac in ((2.6, 0.14), (1.85, 0.26), (1.15, 0.55)):
                    painter.setPen(QPen(QColor(r, g, b, int(255 * op * a_frac)), max(1.0, w * mult), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                    painter.drawPath(full_qp)
            elif pr == "watercolor":
                for mult, a_frac, n_off in ((1.85, 0.22, 0.0), (1.28, 0.34, w * 0.14), (0.85, 0.44, -w * 0.10)):
                    qp_o = build_normal_offset_qpath(full_qp, n_off) if abs(n_off) > 0.1 else full_qp
                    painter.setPen(QPen(QColor(r, g, b, int(255 * op * a_frac)), max(1.0, w * mult), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                    painter.drawPath(qp_o)
            elif pr == "wet_bleed":
                painter.setPen(QPen(QColor(r, g, b, int(68 * op)), max(2.0, w * 1.85), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPath(full_qp)
                painter.setPen(QPen(QColor(max(0, r - 25), max(0, g - 25), max(0, b - 25), int(148 * op)), max(1.2, w * 1.25), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPath(full_qp)
                painter.setPen(QPen(QColor(r, g, b, int(118 * op)), max(1.0, w * 0.78), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPath(full_qp)
            elif pr == "oil_paint":
                for idx_b, (n_off, a_f, wm) in enumerate(((-0.30, 0.65, 0.54), (0.0, 0.95, 0.70), (0.30, 0.70, 0.54))):
                    br_c = QColor(min(255, r + (14 if idx_b == 0 else (-12 if idx_b == 2 else 0))), min(255, g + (10 if idx_b == 0 else 0)), b, int(255 * op * a_f))
                    qp_o = build_normal_offset_qpath(full_qp, n_off * w)
                    painter.setPen(QPen(br_c, max(1.0, w * wm), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                    painter.drawPath(qp_o)
            elif pr == "dry_brush":
                for n_off, ls_b, wm in ((-0.32, Qt.PenStyle.DashLine, 0.34), (0.0, Qt.PenStyle.DashDotLine, 0.54), (0.32, Qt.PenStyle.DotLine, 0.30)):
                    painter.setPen(QPen(QColor(r, g, b, int(220 * op)), max(0.8, w * wm), ls_b, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                    painter.drawPath(build_normal_offset_qpath(full_qp, n_off * w))
            elif pr == "crayon":
                painter.setPen(QPen(QColor(r, g, b, int(138 * op)), w * 1.15, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPath(full_qp)
                painter.setPen(QPen(QColor(r, g, b, int(215 * op)), max(1.0, w * 0.42), Qt.PenStyle.DotLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPath(build_normal_offset_qpath(full_qp, -w * 0.22))
                painter.drawPath(build_normal_offset_qpath(full_qp, w * 0.22))
            elif pr == "sumi_e":
                for mult, k_abs in ((1.80, 0.22), (1.32, 0.42), (0.94, 0.78), (0.54, 0.96)):
                    painter.setPen(QPen(QColor(r, g, b, int(255 * op * k_abs)), max(1.0, w * mult), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                    painter.drawPath(full_qp)
            elif pr == "fan_bristle":
                for k in range(-3, 4):
                    off_n = (k / 3.0) * w * 0.52
                    fb_pen = QPen(QColor(r, g, b, int(255 * op * (0.85 - 0.14 * abs(k)))), max(0.7, w * 0.16), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
                    if abs(k) >= 2:
                        fb_pen.setStyle(Qt.PenStyle.DashLine)
                        fb_pen.setDashPattern([4.0 + abs(k), 2.0 + abs(k) * 0.8])
                    painter.setPen(fb_pen)
                    painter.drawPath(build_normal_offset_qpath(full_qp, off_n))
            elif pr == "rough_bristle":
                for k in range(5):
                    dy_j = ((k - 2) / 2.0) * w * 0.34
                    rb_pen = QPen(QColor(r, g, b, int(255 * op * (0.48 + 0.10 * (k % 4)))), max(0.8, w * (0.28 + 0.06 * k)), Qt.PenStyle.DashDotLine if k % 2 else Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
                    painter.setPen(rb_pen)
                    painter.drawPath(build_normal_offset_qpath(full_qp, dy_j))
            elif pr == "erodible_sketch":
                for off_e, a_e, ls_e in ((0.0, 0.85, Qt.PenStyle.SolidLine), (0.24, 0.44, Qt.PenStyle.DotLine), (-0.22, 0.40, Qt.PenStyle.DashLine)):
                    painter.setPen(QPen(QColor(r, g, b, int(255 * op * a_e)), max(0.7, w * 0.48), ls_e, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                    painter.drawPath(build_normal_offset_qpath(full_qp, off_e * w))
            elif pr == "pencil_sketchy_01":
                painter.setPen(QPen(QColor(r, g, b, int(220 * op)), max(0.7, w * 0.62), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPath(full_qp)
                painter.setPen(QPen(QColor(r, g, b, int(115 * op)), max(0.6, w * 0.35), Qt.PenStyle.DotLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPath(build_normal_offset_qpath(full_qp, w * 0.18))
            elif pr == "pencil_sketchy_02":
                for off_p, wm, a_f in ((0.0, 0.76, 0.84), (-0.22, 0.52, 0.46), (0.22, 0.46, 0.42)):
                    painter.setPen(QPen(QColor(r, g, b, int(255 * op * a_f)), max(0.7, w * wm), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                    painter.drawPath(build_normal_offset_qpath(full_qp, off_p * w))
            elif pr == "pencil_flat":
                for k in (-2, -1, 0, 1, 2):
                    off_f = (k / 2.0) * w * 0.40
                    ls_f = Qt.PenStyle.DotLine if abs(k) == 2 else Qt.PenStyle.SolidLine
                    painter.setPen(QPen(QColor(r, g, b, int(255 * op * (0.56 - 0.10 * abs(k)))), max(0.8, w * 0.44), ls_f, Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.RoundJoin))
                    painter.drawPath(build_normal_offset_qpath(full_qp, off_f))
            elif pr == "pencil_shader":
                for mult, a_frac in ((2.3, 0.14), (1.65, 0.25), (1.12, 0.42), (0.65, 0.62)):
                    painter.setPen(QPen(QColor(r, g, b, int(255 * op * a_frac)), max(1.0, w * mult), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                    painter.drawPath(full_qp)
            elif pr == "double_line":
                off_d = max(1.5, w * 0.46)
                painter.setPen(QPen(col, max(1.0, w * 0.34), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPath(build_normal_offset_qpath(full_qp, -off_d))
                painter.drawPath(build_normal_offset_qpath(full_qp, off_d))
            elif pr == "hatched_pen":
                # Subtle graphite core + short diagonal shading ticks contained inside the stroke!
                painter.setPen(QPen(QColor(r, g, b, int(195 * op)), max(0.9, w * 0.56), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPath(full_qp)
                tot_l = max(1.0, float(full_qp.length()))
                n_h = max(4, min(140, int(tot_l / max(3.0, w * 0.48))))
                painter.setPen(QPen(QColor(r, g, b, int(125 * op)), max(0.6, w * 0.15), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                for k in range(n_h + 1):
                    t_p = k / float(max(1, n_h))
                    pt_s = full_qp.pointAtPercent(t_p)
                    ang_r = math.radians(-full_qp.angleAtPercent(t_p) + 46.0)
                    hl = w * 0.38
                    painter.drawLine(QPointF(pt_s.x() - math.cos(ang_r) * hl, pt_s.y() - math.sin(ang_r) * hl),
                                     QPointF(pt_s.x() + math.cos(ang_r) * hl, pt_s.y() + math.sin(ang_r) * hl))
            elif pr == "stipple_wash":
                painter.setPen(QPen(QColor(r, g, b, int(92 * op)), max(1.5, w * 1.4), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPath(full_qp)
                tot_l = max(1.0, float(full_qp.length()))
                n_st = max(8, min(180, int(tot_l / max(2.2, w * 0.28))))
                painter.setPen(Qt.PenStyle.NoPen)
                for k in range(n_st):
                    pt_s = full_qp.pointAtPercent(k / float(max(1, n_st - 1)))
                    hv = (k * 2531011 + 214013) & 0xFFFFFF
                    ox = (((hv % 21) - 10) / 10.0) * w * 0.56
                    oy = ((((hv >> 5) % 21) - 10) / 10.0) * w * 0.56
                    a_st = int(255 * op * (0.28 + 0.38 * ((hv >> 10) % 10) / 10.0))
                    painter.setBrush(QBrush(QColor(r, g, b, a_st)))
                    painter.drawEllipse(QPointF(pt_s.x() + ox, pt_s.y() + oy), max(0.65, w * 0.12), max(0.65, w * 0.12))
                painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.restore()
        return

    if st.brush_preset.startswith("abr:") and draw_list:
        _r0, _g0, _b0, _op0, _w0 = draw_list[0][2], draw_list[0][3], draw_list[0][4], draw_list[0][5], draw_list[0][6]
        stamp = _get_abr_tinted_qimage(st.brush_preset, _r0, _g0, _b0)
        _preset_l = st.brush_preset.lower()
        _is_scatter_tip = any(k in _preset_l for k in ("spray", "mist", "granular", "splatter", "scatter", "stipple", "chalk", "dust", "grain"))
        if stamp is not None and not _is_scatter_tip and stamp.width() >= 1.8 * max(1, stamp.height()):
            # Art / Curl Stroke Brush: stretch & bend the brush image smoothly along the entire stroke!
            full_pts: list[tuple[QPointF, float]] = []
            for _sidx, seg, _r, _g, _b, _op, w, _w0_s, _w1_s in draw_list:
                n_sub = max(4, min(28, int(math.ceil(max(1.0, seg.length()) / 8.0))))
                start_k = 0 if not full_pts else 1
                for k_s in range(start_k, n_sub + 1):
                    t_p = k_s / float(n_sub)
                    full_pts.append((seg.pointAtPercent(t_p), max(2.0, w * 1.45)))
            if len(full_pts) >= 2:
                painter.save()
                painter.setOpacity(painter.opacity() * _op0)
                painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
                iw, ih = float(stamp.width()), float(stamp.height())
                n_sl = len(full_pts) - 1
                norms: list[QPointF] = []
                for k in range(len(full_pts)):
                    p_a = full_pts[max(0, k - 1)][0]
                    p_b = full_pts[min(len(full_pts) - 1, k + 1)][0]
                    dx, dy = p_b.x() - p_a.x(), p_b.y() - p_a.y()
                    ln = math.hypot(dx, dy)
                    if ln < 1e-4:
                        norms.append(QPointF(0.0, 1.0))
                    else:
                        norms.append(QPointF(-dy / ln, dx / ln))
                for k in range(n_sl):
                    pt0, h0 = full_pts[k]
                    pt1, h1 = full_pts[k + 1]
                    n0, n1 = norms[k], norms[k + 1]
                    top0 = QPointF(pt0.x() + n0.x() * h0 * 0.5, pt0.y() + n0.y() * h0 * 0.5)
                    bot0 = QPointF(pt0.x() - n0.x() * h0 * 0.5, pt0.y() - n0.y() * h0 * 0.5)
                    top1 = QPointF(pt1.x() + n1.x() * h1 * 0.5, pt1.y() + n1.y() * h1 * 0.5)
                    bot1 = QPointF(pt1.x() - n1.x() * h1 * 0.5, pt1.y() - n1.y() * h1 * 0.5)
                    sx = k * iw / n_sl
                    sw_s = iw / n_sl
                    src_rect = QRectF(sx, 0.0, sw_s, ih)
                    src_poly = QPolygonF([
                        QPointF(sx, 0.0), QPointF(sx + sw_s, 0.0),
                        QPointF(sx + sw_s, ih), QPointF(sx, ih),
                    ])
                    dst_poly = QPolygonF([top0, top1, bot1, bot0])
                    qt_m = QTransform()
                    if QTransform.quadToQuad(src_poly, dst_poly, qt_m):
                        painter.save()
                        painter.setTransform(qt_m, True)
                        painter.drawImage(src_rect.adjusted(-0.2, 0.0, 0.2, 0.0), stamp, src_rect)
                        painter.restore()
                painter.restore()
                painter.restore()
                return

    for seg_idx, seg, r, g, b, op, w, w0, w1 in draw_list:
        col = QColor(r, g, b, int(255 * op))

        if st.brush_preset.startswith("abr:"):
            stamp = _get_abr_tinted_qimage(st.brush_preset, r, g, b)
            if stamp is not None:
                from src.core.brushes.abr_loader import get_abr_tip

                tip = get_abr_tip(st.brush_preset)
                spacing = float(getattr(st, "brush_spacing", 0.0)) or (tip.spacing if tip is not None else 0.28)
                seg_len = max(1.0, seg.length())
                aspect = stamp.width() / max(1.0, float(stamp.height()))
                sh = max(2.0, w * 1.45)
                sw = sh * aspect
                step = max(2.0, sh * max(0.12, spacing))
                n_stamps = max(1, min(300, int(math.ceil(seg_len / step))))
                painter.save()
                painter.setOpacity(painter.opacity() * op)
                painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
                align_c = bool(getattr(st, "brush_align_to_curve", True))
                for k in range(n_stamps + 1):
                    t_pct = k / float(n_stamps)
                    pt_s = seg.pointAtPercent(t_pct)
                    ang = -seg.angleAtPercent(t_pct) if align_c else 0.0
                    painter.save()
                    painter.translate(pt_s)
                    painter.rotate(ang)
                    painter.drawImage(QRectF(-sw * 0.5, -sh * 0.5, sw, sh), stamp)
                    painter.restore()
                painter.restore()
            else:
                pen = QPen(col, w)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                painter.setPen(pen)
                painter.drawPath(seg)
        elif st.brush_preset == "neon":
            for mult, alpha in [(2.4, 45), (1.6, 105)]:
                g_col = QColor(r, g, b, alpha)
                g_pen = QPen(g_col, w * mult)
                g_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                painter.setPen(g_pen)
                painter.drawPath(seg)
            c_pen = QPen(QColor(255, 255, 255, int(245 * op)), max(1.0, w * 0.45))
            c_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(c_pen)
            painter.drawPath(seg)
        elif st.brush_preset == "dotted":
            pen = QPen(col, w * 0.9, Qt.PenStyle.DotLine)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawPath(seg)
        elif st.brush_preset == "dashed":
            pen = QPen(col, w * 0.9, Qt.PenStyle.DashLine)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawPath(seg)
        elif st.brush_preset == "calligraphy":
            pen = QPen(col, w * 1.15)
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
            painter.setPen(pen)
            painter.drawPath(seg)
        elif st.brush_preset == "sparkle":
            pen = QPen(QColor(r, g, b, int(140 * op)), max(1.0, w * 0.55))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawPath(seg)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(255, 245, 157, int(230 * op))))
            mid = seg.pointAtPercent(0.5)
            painter.drawEllipse(mid, max(1.5, w * 0.35), max(1.5, w * 0.35))
            painter.setBrush(Qt.BrushStyle.NoBrush)
        elif st.brush_preset in ("charcoal", "chalk"):
            pen = QPen(col, w * 0.85, Qt.PenStyle.DotLine if st.brush_preset == "chalk" else Qt.PenStyle.DashDotLine)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawPath(seg)
            soft_col = QColor(r, g, b, int(95 * op))
            soft_pen = QPen(soft_col, w * 1.15)
            soft_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(soft_pen)
            painter.drawPath(seg)
        elif st.brush_preset == "pencil":
            p_core = QPen(QColor(r, g, b, int(215 * op)), max(0.8, w * 0.65), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(p_core)
            painter.drawPath(seg)
            p_grain = QPen(QColor(r, g, b, int(115 * op)), max(0.8, w * 0.9), Qt.PenStyle.DotLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(p_grain)
            painter.drawPath(seg.translated(0.7, -0.5))
        elif st.brush_preset == "marker":
            m_pen = QPen(QColor(r, g, b, int(175 * op)), w * 1.45, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.BevelJoin)
            painter.setPen(m_pen)
            painter.drawPath(seg)
        elif st.brush_preset == "airbrush":
            for mult, a_frac in [(2.6, 0.14), (1.85, 0.26), (1.15, 0.55)]:
                ab_pen = QPen(QColor(r, g, b, int(255 * op * a_frac)), max(1.0, w * mult), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
                painter.setPen(ab_pen)
                painter.drawPath(seg)
        elif st.brush_preset == "watercolor":
            for mult, a_frac, dy_o in [(1.9, 0.22, 0.0), (1.25, 0.35, w * 0.18), (0.85, 0.45, -w * 0.12)]:
                wc_pen = QPen(QColor(r, g, b, int(255 * op * a_frac)), max(1.0, w * mult), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
                painter.setPen(wc_pen)
                painter.drawPath(seg.translated(0.0, dy_o))
        elif st.brush_preset == "oil_paint":
            for idx_b, (dy_b, a_f, wm) in enumerate([(-0.32, 0.65, 0.55), (0.0, 0.95, 0.72), (0.32, 0.7, 0.55)]):
                br_c = QColor(min(255, r + (14 if idx_b == 0 else (-12 if idx_b == 2 else 0))), min(255, g + (10 if idx_b == 0 else 0)), b, int(255 * op * a_f))
                op_pen = QPen(br_c, max(1.0, w * wm), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
                painter.setPen(op_pen)
                painter.drawPath(seg.translated(0.0, dy_b * w))
        elif st.brush_preset == "dry_brush":
            for dy_b, ls_b, wm in [(-0.35, Qt.PenStyle.DashLine, 0.35), (0.0, Qt.PenStyle.DashDotLine, 0.55), (0.35, Qt.PenStyle.DotLine, 0.32)]:
                db_pen = QPen(QColor(r, g, b, int(220 * op)), max(0.8, w * wm), ls_b, Qt.PenCapStyle.RoundCap)
                painter.setPen(db_pen)
                painter.drawPath(seg.translated(0.0, dy_b * w))
        elif st.brush_preset == "crayon":
            c_base_pen = QPen(QColor(r, g, b, int(135 * op)), w * 1.15, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(c_base_pen)
            painter.drawPath(seg)
            c_dot = QPen(QColor(r, g, b, int(225 * op)), max(1.0, w * 0.45), Qt.PenStyle.DotLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(c_dot)
            painter.drawPath(seg.translated(0.0, -w * 0.22))
            painter.drawPath(seg.translated(0.0, w * 0.22))
        elif st.brush_preset == "fountain_pen":
            fp_w = max(0.8, w * (1.25 if abs(w0 - w1) > 0.05 else 0.95))
            fp_pen = QPen(col, fp_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.MiterJoin)
            painter.setPen(fp_pen)
            painter.drawPath(seg)
        elif st.brush_preset == "rainbow":
            hue = (seg_idx * 28 + int(seg.length())) % 360
            rc = QColor.fromHsv(hue, 220, 245, int(255 * op))
            rb_pen = QPen(rc, w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(rb_pen)
            painter.drawPath(seg)
        elif st.brush_preset == "spray":
            seg_len = max(1.0, seg.length())
            n_sp = max(4, min(90, int(seg_len / max(2.5, w * 0.35))))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(r, g, b, int(190 * op))))
            for k in range(n_sp):
                pt_s = seg.pointAtPercent(k / float(max(1, n_sp - 1)))
                h_v = (seg_idx * 97 + k * 53)
                ox = (((h_v % 11) - 5) / 5.0) * w * 1.1
                oy = ((((h_v // 11) % 11) - 5) / 5.0) * w * 1.1
                rad_s = max(0.9, w * (0.12 + ((h_v % 5) * 0.04)))
                painter.drawEllipse(QPointF(pt_s.x() + ox, pt_s.y() + oy), rad_s, rad_s)
            painter.setBrush(Qt.BrushStyle.NoBrush)
        elif st.brush_preset in ("stars", "hearts", "leaves", "cloud", "fur", "chain"):
            seg_len = max(1.0, seg.length())
            step_m = 0.55 if st.brush_preset in ("fur", "cloud") else 1.35
            n_st = max(1, min(120, int(seg_len / max(4.0, w * step_m))))
            for k in range(n_st + 1):
                t_pct = k / float(max(1, n_st))
                pt_s = seg.pointAtPercent(t_pct)
                ang = -seg.angleAtPercent(t_pct)
                painter.save()
                painter.translate(pt_s)
                if st.brush_preset == "cloud":
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(QColor(r, g, b, int(135 * op))))
                    r_c = max(2.5, w * (0.75 + 0.25 * math.sin(k * 1.7)))
                    painter.drawEllipse(QPointF(0.0, 0.0), r_c * 1.25, r_c)
                elif st.brush_preset == "fur":
                    painter.rotate(ang + 62.0 + ((k * 17) % 19 - 9))
                    painter.setPen(QPen(QColor(r, g, b, int(225 * op)), max(1.0, w * 0.22), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                    painter.drawLine(QPointF(0.0, 0.0), QPointF(w * 1.35, 0.0))
                elif st.brush_preset == "leaves":
                    painter.rotate(ang + (-42.0 if k % 2 == 0 else 42.0))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(QColor(r, g, b, int(230 * op))))
                    painter.drawEllipse(QPointF(w * 0.55, 0.0), max(2.5, w * 0.75), max(1.4, w * 0.36))
                elif st.brush_preset == "stars":
                    painter.rotate(ang + k * 24.0)
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(QColor(r, g, b, int(240 * op))))
                    r_o = max(2.5, w * 0.75)
                    r_i = r_o * 0.38
                    poly = QPolygonF()
                    for s_k in range(10):
                        sa = s_k * (math.pi / 5.0)
                        sr = r_o if (s_k % 2 == 0) else r_i
                        poly.append(QPointF(math.cos(sa) * sr, math.sin(sa) * sr))
                    painter.drawPolygon(poly)
                elif st.brush_preset == "hearts":
                    painter.rotate(ang)
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(QColor(r, g, b, int(235 * op))))
                    hs = max(2.2, w * 0.45)
                    painter.drawEllipse(QPointF(-hs * 0.65, -hs * 0.35), hs * 0.72, hs * 0.72)
                    painter.drawEllipse(QPointF(hs * 0.65, -hs * 0.35), hs * 0.72, hs * 0.72)
                    painter.drawPolygon(QPolygonF([QPointF(-hs * 1.3, -hs * 0.1), QPointF(hs * 1.3, -hs * 0.1), QPointF(0.0, hs * 1.45)]))
                elif st.brush_preset == "chain":
                    painter.rotate(ang)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.setPen(QPen(col, max(1.2, w * 0.28)))
                    painter.drawEllipse(QPointF(0.0, 0.0), max(3.0, w * 0.85), max(1.6, w * 0.42))
                painter.restore()
            painter.setBrush(Qt.BrushStyle.NoBrush)
        elif st.brush_preset == "stitch":
            st_pen = QPen(col, max(1.2, w * 0.6), Qt.PenStyle.DashLine, Qt.PenCapStyle.FlatCap)
            st_pen.setDashPattern([3.0, 2.5])
            painter.setPen(st_pen)
            painter.drawPath(seg)
        elif st.brush_preset == "zigzag":
            seg_len = max(1.0, seg.length())
            n_z = max(3, min(80, int(seg_len / max(4.0, w * 0.9))))
            zp = QPainterPath()
            for k in range(n_z + 1):
                t_pct = k / float(n_z)
                pt_s = seg.pointAtPercent(t_pct)
                ang_r = math.radians(-seg.angleAtPercent(t_pct) + 90.0)
                amp_z = (w * 0.75) * (1.0 if k % 2 == 0 else -1.0)
                p_off = QPointF(pt_s.x() + math.cos(ang_r) * amp_z, pt_s.y() + math.sin(ang_r) * amp_z)
                if k == 0:
                    zp.moveTo(p_off)
                else:
                    zp.lineTo(p_off)
            painter.setPen(QPen(col, max(1.0, w * 0.48), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(zp)
        elif st.brush_preset == "double_line":
            off_d = max(1.5, w * 0.48)
            dl_pen = QPen(col, max(1.0, w * 0.36), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(dl_pen)
            painter.drawPath(seg.translated(0.0, -off_d))
            painter.drawPath(seg.translated(0.0, off_d))
        elif st.brush_preset == "sumi_e":
            # Beer-Lambert multi-band ink wash with Gaussian radial falloff + dry-edge modulation
            for mult, k_abs in ((1.85, 0.22), (1.35, 0.44), (0.95, 0.78), (0.55, 0.96)):
                a_val = int(255 * op * k_abs)
                painter.setPen(QPen(QColor(r, g, b, a_val), max(1.0, w * mult), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                painter.drawPath(seg)
        elif st.brush_preset == "pointed_nib":
            # Angle-sensitive calligraphic nib width: w(θ) = w * (0.25 + 0.95 * |sin(θ - π/4)|)
            steps_n = 24
            for si in range(steps_n):
                t0, t1 = si / float(steps_n), (si + 1) / float(steps_n)
                p_a = seg.pointAtPercent(t0)
                p_b = seg.pointAtPercent(t1)
                ang_r = math.radians(seg.angleAtPercent((t0 + t1) * 0.5))
                nib_w = max(0.7, w * (0.25 + 0.95 * abs(math.sin(ang_r - math.pi * 0.25))))
                painter.setPen(QPen(col, nib_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                painter.drawLine(p_a, p_b)
        elif st.brush_preset == "fan_bristle":
            # 7-strand harmonic fan bristle bundle with phase-shifted dry-paper breaks
            for k in range(-3, 4):
                off_n = (k / 3.0) * w * 0.55
                a_f = int(255 * op * (0.85 - 0.14 * abs(k)))
                fb_pen = QPen(QColor(r, g, b, a_f), max(0.7, w * 0.16), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
                if abs(k) >= 2:
                    fb_pen.setStyle(Qt.PenStyle.DashLine)
                    fb_pen.setDashPattern([4.0 + abs(k), 2.0 + abs(k) * 0.8])
                painter.setPen(fb_pen)
                painter.drawPath(seg.translated(off_n * 0.35, off_n))
        elif st.brush_preset == "rough_bristle":
            # Multi-fiber LCG-jittered bristle strands
            for k in range(5):
                hv = (seg_idx * 131 + k * 73) & 0xFFFF
                dy_j = (((hv % 21) - 10) / 10.0) * w * 0.45
                dx_j = (((hv // 21 % 11) - 5) / 10.0) * w * 0.25
                a_j = int(255 * op * (0.45 + 0.12 * (k % 4)))
                rb_pen = QPen(QColor(r, g, b, a_j), max(0.8, w * (0.28 + 0.08 * k)), Qt.PenStyle.DashDotLine if k % 2 else Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
                painter.setPen(rb_pen)
                painter.drawPath(seg.translated(dx_j, dy_j))
        elif st.brush_preset == "dirty_ink":
            # Heavy ink core + inverse-square radial splatter droplets
            painter.setPen(QPen(QColor(r, g, b, int(235 * op)), max(1.2, w * 0.95), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawPath(seg)
            seg_len = max(1.0, seg.length())
            n_sp = max(4, min(100, int(seg_len / max(3.0, w * 0.45))))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(r, g, b, int(210 * op))))
            for k in range(n_sp):
                pt_s = seg.pointAtPercent(k / float(max(1, n_sp - 1)))
                hv = (seg_idx * 1664525 + k * 1013904223) & 0xFFFFFF
                ang_s = (hv % 360) * (math.pi / 180.0)
                u_r = max(0.05, ((hv >> 8) % 100) / 100.0)
                dist_s = w * (0.35 + 1.15 * (u_r * u_r))
                rad_s = max(0.7, w * (0.09 + 0.16 * (1.0 - u_r)))
                painter.drawEllipse(QPointF(pt_s.x() + math.cos(ang_s) * dist_s, pt_s.y() + math.sin(ang_s) * dist_s), rad_s, rad_s)
            painter.setBrush(Qt.BrushStyle.NoBrush)
        elif st.brush_preset == "ink_spray":
            # Box-Muller Gaussian radial ink mist
            seg_len = max(1.0, seg.length())
            n_sp = max(8, min(160, int(seg_len / max(1.8, w * 0.22))))
            painter.setPen(Qt.PenStyle.NoPen)
            for k in range(n_sp):
                pt_s = seg.pointAtPercent(k / float(max(1, n_sp - 1)))
                hv = (seg_idx * 1103515245 + k * 12345 + 97) & 0xFFFFFF
                u1 = max(0.02, ((hv % 97) + 1) / 99.0)
                u2 = ((hv >> 7) % 100) / 100.0
                r_g = w * 0.52 * math.sqrt(-2.0 * math.log(u1))
                theta_g = 2.0 * math.pi * u2
                a_g = int(255 * op * max(0.18, min(0.85, 1.0 - r_g / max(1.0, w * 1.6))))
                painter.setBrush(QBrush(QColor(r, g, b, a_g)))
                rad_g = max(0.6, w * 0.10)
                painter.drawEllipse(QPointF(pt_s.x() + r_g * math.cos(theta_g), pt_s.y() + r_g * math.sin(theta_g)), rad_g, rad_g)
            painter.setBrush(Qt.BrushStyle.NoBrush)
        elif st.brush_preset == "erodible_sketch":
            # Layered fine graphite/ink sketch lines with micro-grain offset
            for dx_e, dy_e, a_e, ls_e in ((0.0, 0.0, 0.85, Qt.PenStyle.SolidLine), (0.6, -0.7, 0.45, Qt.PenStyle.DotLine), (-0.5, 0.7, 0.40, Qt.PenStyle.DashLine)):
                es_pen = QPen(QColor(r, g, b, int(255 * op * a_e)), max(0.7, w * 0.48), ls_e, Qt.PenCapStyle.RoundCap)
                painter.setPen(es_pen)
                painter.drawPath(seg.translated(dx_e * w * 0.25, dy_e * w * 0.25))
        elif st.brush_preset == "flat_angle":
            # Fixed 45-deg flat chisel ribbon projection
            steps_f = 20
            for si in range(steps_f):
                t0, t1 = si / float(steps_f), (si + 1) / float(steps_f)
                ang_r = math.radians(seg.angleAtPercent((t0 + t1) * 0.5))
                w_eff = max(1.0, w * (0.35 + 0.95 * abs(math.sin(ang_r - math.pi * 0.25))))
                painter.setPen(QPen(col, w_eff, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.BevelJoin))
                painter.drawLine(seg.pointAtPercent(t0), seg.pointAtPercent(t1))
        elif st.brush_preset == "stipple_wash":
            # Handled by continuous-run renderer above
            pass
        else:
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
            cap_style = cap_map.get(getattr(st, "stroke_cap", "round"), Qt.PenCapStyle.RoundCap)
            join_style = join_map.get(getattr(st, "stroke_join", "round"), Qt.PenJoinStyle.RoundJoin)
            line_style = Qt.PenStyle.DashLine if getattr(st, "stroke_dashed", False) else Qt.PenStyle.SolidLine
            if abs(w0 - w1) > 0.04 and not getattr(st, "stroke_dashed", False):
                sub_steps = 36
                for si in range(sub_steps):
                    t0 = si / sub_steps
                    t1 = (si + 1) / sub_steps
                    tm = 0.5 * (t0 + t1)
                    wi = max(0.3, st.stroke_width * (w0 * (1.0 - tm) + w1 * tm))
                    sub = QPainterPath(seg.pointAtPercent(t0))
                    sub.lineTo(seg.pointAtPercent(t1))
                    spen = QPen(col, wi, Qt.PenStyle.SolidLine)
                    spen.setCapStyle(cap_style)
                    spen.setJoinStyle(join_style)
                    painter.setPen(spen)
                    painter.drawPath(sub)
            else:
                pen = QPen(col, w, line_style)
                pen.setCapStyle(cap_style)
                pen.setJoinStyle(join_style)
                painter.setPen(pen)
                painter.drawPath(seg)
    painter.restore()
