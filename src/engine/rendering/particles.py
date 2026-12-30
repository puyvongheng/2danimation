from __future__ import annotations

import math
import random
from typing import Callable

import numpy as np

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPainterPath, QPen, QTransform

from src.core.interpolation.evaluator import evaluate_layer_transform
from src.core.model.document import Document
from src.core.model.layers import ImageLayer, Layer, ParticleLayer, VectorLayer


def _child_local_bbox_approx(ch: Layer, frame: float = 0.0) -> tuple[float, float, float, float] | None:
    """Estimate local (min_x, min_y, max_x, max_y) of *ch* for sprite baking."""
    xs: list[float] = []
    ys: list[float] = []

    def _walk(lyr: Layer, qtf: QTransform) -> None:
        if not getattr(lyr, "visible", True):
            return
        cur = qtf * _layer_local_qtf(lyr, frame)
        if isinstance(lyr, VectorLayer) and lyr.paths:
            for vp in lyr.paths:
                for pt in vp.points:
                    mp = cur.map(QPointF(pt.pos.x, pt.pos.y))
                    xs.append(mp.x())
                    ys.append(mp.y())
        elif isinstance(lyr, ImageLayer) and lyr.width > 0 and lyr.height > 0:
            for cx_l, cy_l in ((0.0, 0.0), (float(lyr.width), 0.0), (float(lyr.width), float(lyr.height)), (0.0, float(lyr.height))):
                mp = cur.map(QPointF(cx_l, cy_l))
                xs.append(mp.x())
                ys.append(mp.y())
        for sub in (getattr(lyr, "children", None) or []):
            _walk(sub, cur)

    _walk(ch, QTransform())
    if not xs or not ys:
        return None
    pad = 48.0
    return (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)


def _child_local_center(ch: Layer) -> tuple[float, float]:
    if isinstance(ch, VectorLayer) and ch.paths:
        xs = [pt.pos.x for vp in ch.paths for pt in vp.points]
        ys = [pt.pos.y for vp in ch.paths for pt in vp.points]
        if xs and ys:
            return (min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5
    if isinstance(ch, ImageLayer) and ch.width > 0 and ch.height > 0:
        return ch.width * 0.5, ch.height * 0.5
    return 0.0, 0.0


def _child_local_width(ch: Layer, frame: float = 0.0) -> float:
    tf = evaluate_layer_transform(ch, frame)
    sx = abs(float(tf.scale_x))
    if isinstance(ch, VectorLayer) and ch.paths:
        xs = [pt.pos.x for vp in ch.paths for pt in vp.points]
        if xs:
            return max(1.0, (max(xs) - min(xs)) * sx)
    if isinstance(ch, ImageLayer) and ch.width > 0:
        return max(1.0, float(ch.width) * sx)
    return max(1.0, 200.0 * sx)


def _layer_local_qtf(lyr: Layer, frame: float) -> QTransform:
    """Compute *lyr*'s local-to-parent 2D QTransform at *frame*."""
    tf = evaluate_layer_transform(lyr, frame)
    q = QTransform()
    q.translate(float(lyr.origin_x) + tf.x, float(lyr.origin_y) + tf.y)
    if abs(tf.rotation) > 1e-6:
        q.rotate(tf.rotation)
    if abs(tf.scale_x - 1.0) > 1e-6 or abs(tf.scale_y - 1.0) > 1e-6:
        q.scale(tf.scale_x, tf.scale_y)
    q.translate(-float(lyr.origin_x), -float(lyr.origin_y))
    return q


def _vector_path_to_qpath(vp) -> QPainterPath:
    qp = QPainterPath()
    pts = vp.points
    if not pts:
        return qp
    qp.moveTo(pts[0].pos.x, pts[0].pos.y)
    n = len(pts)
    limit = n if vp.closed else n - 1
    for i in range(limit):
        p0 = pts[i]
        p1 = pts[(i + 1) % n]
        c1 = (p0.pos + p0.handle_out) if p0.handle_out is not None else p0.pos
        c2 = (p1.pos + p1.handle_in) if p1.handle_in is not None else p1.pos
        qp.cubicTo(c1.x, c1.y, c2.x, c2.y, p1.pos.x, p1.pos.y)
    if vp.closed:
        qp.closeSubpath()
    return qp


def _gather_surface_segments(
    doc: Document,
    target_layer: ParticleLayer,
    frame: float,
) -> list[tuple[float, float, float, float, float]]:
    """Collect surface segments (xa, ya, xb, yb, slope) in *target_layer* local coordinates."""
    pl_qtf: QTransform | None = None
    raw_items: list[tuple[Layer, QTransform]] = []

    def _walk(lyrs: list[Layer], parent_qtf: QTransform) -> None:
        nonlocal pl_qtf
        for lyr in lyrs:
            if not lyr.visible or getattr(lyr, "dont_render", False):
                continue
            cur_qtf = parent_qtf * _layer_local_qtf(lyr, frame)
            if lyr is target_layer:
                pl_qtf = cur_qtf
                continue
            if isinstance(lyr, (VectorLayer, ImageLayer)):
                raw_items.append((lyr, cur_qtf))
            if getattr(lyr, "children", None):
                _walk(lyr.children, cur_qtf)

    _walk(doc.layers, QTransform())
    if pl_qtf is None:
        pl_qtf = _layer_local_qtf(target_layer, frame)
    inv_pl, ok = pl_qtf.inverted()
    if not ok:
        inv_pl = QTransform()

    segs: list[tuple[float, float, float, float, float]] = []

    def _add_seg(p0: QPointF, p1: QPointF) -> None:
        dx = p1.x() - p0.x()
        if abs(dx) < 0.25:
            return
        if dx < 0.0:
            p0, p1 = p1, p0
            dx = -dx
        dy = p1.y() - p0.y()
        segs.append((p0.x(), p0.y(), p1.x(), p1.y(), dy / dx))

    for lyr, wqtf in raw_items:
        to_local = wqtf * inv_pl
        if isinstance(lyr, VectorLayer) and lyr.paths:
            for vp in lyr.paths:
                if int(frame + 1e-6) < getattr(vp, "start_frame", 0) or len(vp.points) < 2:
                    continue
                mapped_qp = to_local.map(_vector_path_to_qpath(vp))
                for poly in mapped_qp.toSubpathPolygons():
                    for k in range(len(poly) - 1):
                        _add_seg(poly[k], poly[k + 1])
        elif isinstance(lyr, ImageLayer) and lyr.width > 0 and lyr.height > 0:
            _add_seg(to_local.map(QPointF(0.0, 0.0)), to_local.map(QPointF(float(lyr.width), 0.0)))

    # Ground floor collider in ParticleLayer local space
    g_y = float(doc.height) * 0.88
    _add_seg(inv_pl.map(QPointF(0.0, g_y)), inv_pl.map(QPointF(float(doc.width), g_y)))
    return segs


def _find_surface_hits_batch(
    x0_arr: np.ndarray,
    y0_arr: np.ndarray,
    px_arr: np.ndarray,
    py_arr: np.ndarray,
    segs: list[tuple[float, float, float, float, float]],
) -> list[tuple[float, float, float, float, float] | None]:
    """Vectorized surface intersection for N drops against S surface segments."""
    n = len(x0_arr)
    if not segs or n == 0:
        return [None] * n
    seg_np = np.asarray(segs, dtype=np.float64)  # (S, 5): xa, ya, xb, yb, slope
    xa = seg_np[:, 0][None, :]
    ya = seg_np[:, 1][None, :]
    xb = seg_np[:, 2][None, :]
    slope = seg_np[:, 4][None, :]

    x0 = x0_arr[:, None]
    y0 = y0_arr[:, None]
    px = px_arr[:, None]
    py = py_arr[:, None]

    dx_drop = px - x0
    dy_drop = py - y0
    min_x = np.minimum(x0, px)
    max_x = np.maximum(x0, px)

    denom = dy_drop - slope * dx_drop
    valid = (py > y0) & (max_x >= xa) & (min_x <= xb) & (denom > 1e-4)
    safe_denom = np.where(valid, denom, 1.0)
    t = np.where(valid, (ya + slope * (x0 - xa) - y0) / safe_denom, 2.0)
    valid &= (t >= 0.0) & (t <= 1.0)
    hx = x0 + t * dx_drop
    valid &= (hx >= xa - 0.5) & (hx <= xb + 0.5)

    t_masked = np.where(valid, t, 2.0)
    best_j = np.argmin(t_masked, axis=1)
    best_t = t_masked[np.arange(n), best_j]

    hits: list[tuple[float, float, float, float, float] | None] = [None] * n
    hit_indices = np.flatnonzero(best_t <= 1.0)
    for i in hit_indices:
        j = int(best_j[i])
        s_xa, s_ya, s_xb, _, s_slope = segs[j]
        hx_val = float(x0_arr[i] + best_t[i] * (px_arr[i] - x0_arr[i]))
        hy_val = s_ya + s_slope * (hx_val - s_xa)
        hits[int(i)] = (hx_val, hy_val, s_slope, s_xa, s_xb)
    return hits


def render_particle_layer(
    painter: QPainter,
    layer: ParticleLayer,
    frame: float,
    doc: Document | None,
    render_child_fn: Callable[..., None] | None = None,
    cam_3d_angles: tuple[float, float] = (0.0, 0.0),
    in_3d_orbit: bool = False,
) -> None:
    """Render ParticleLayer: child-layer instances or procedural Rain/Smoke/Fire/Snow/Sparkles/Birds."""
    vis_children = [ch for ch in (getattr(layer, "children", None) or []) if ch.visible]
    if not getattr(layer, "particles_on", True):
        if render_child_fn is not None:
            for ch in vis_children:
                render_child_fn(painter, ch, frame, show_bones=False)
        return
    start_f = float(getattr(layer, "clip_start_frame", 0) or 0)
    if not getattr(layer, "on_at_start", True) and frame <= start_f:
        return
    full_speed_start = bool(getattr(layer, "full_speed_start", True))

    count = max(1, min(5000, layer.particle_count))
    infinite_life = layer.lifetime <= 0.0
    life = 48.0 if infinite_life else max(1.0, layer.lifetime)
    c0 = QColor(layer.color_start)
    c1 = QColor(layer.color_end)
    base_rad = math.radians(layer.direction)
    eff_spread = min(layer.spread, 3.0) if (not vis_children and layer.particle_preset == "rain") else layer.spread
    spread_rad = math.radians(eff_spread)
    ew = max(1.0, layer.emitter_width)
    eh = max(0.0, getattr(layer, "emitter_height", 0.0))
    vel_spread = max(0.0, float(getattr(layer, "velocity_spread", 0.25)))
    damp = max(0.0, min(0.95, float(getattr(layer, "damping", 0.0))))
    acc_rad = math.radians(float(getattr(layer, "accel_angle", 90.0)))
    acc_x = math.cos(acc_rad) * layer.gravity * 0.25
    acc_y = math.sin(acc_rad) * layer.gravity * 0.25
    evenly = bool(getattr(layer, "evenly_spaced", False))
    orient = bool(getattr(layer, "orient_particles", False))
    static_mode = bool(getattr(layer, "static_mode", False))
    tile_mode = bool(getattr(layer, "tile_mode", False))
    tile_margin = float(getattr(layer, "tile_margin", 0.0))
    depth_sort = bool(getattr(layer, "depth_sort", True))
    ed = max(0.0, float(getattr(layer, "emitter_depth", 0.25)))
    z_spread = max(0.0, float(getattr(layer, "z_spread", 0.0)))
    rand_phase = bool(getattr(layer, "randomize_phase", False)) and not static_mode
    child_centers = [_child_local_center(ch) for ch in vis_children]
    child_widths = [_child_local_width(ch, frame) for ch in vis_children]

    # Pre-resolve plain ImageLayer children once so 60-500 tiled copies blit directly
    # without re-running render_layer_node / LOD lookup / FX checks per copy.
    from src.engine.rendering import has_layer_style_fx
    from src.engine.rendering.media_cache import _get_cached_image_lod

    fast_img_children: list[tuple[object, float, float, float, float, float, float, float, float, float, float] | None] = []
    sprite_cache: dict[tuple[int, int], tuple[QImage, float, float, float, float] | None] = {}
    wt_cur = painter.worldTransform()
    view_sc = max(0.1, math.hypot(wt_cur.m11(), wt_cur.m12()), math.hypot(wt_cur.m21(), wt_cur.m22()))
    for ch in vis_children:
        if (
            isinstance(ch, ImageLayer)
            and getattr(ch, "image_path", "")
            and getattr(ch, "crop_rect", None) is None
            and not getattr(ch, "curver_layer_id", None)
            and not getattr(ch, "mesh_layer_id", None)
            and not getattr(ch, "flip_h", False)
            and not getattr(ch, "flip_v", False)
            and getattr(ch, "blend_mode", "normal") == "normal"
            and not has_layer_style_fx(ch)
        ):
            ctf = evaluate_layer_transform(ch, frame)
            if ctf.opacity <= 1e-4:
                fast_img_children.append(None)
                continue
            cw_f = float(ch.width) if ch.width > 0 else 100.0
            ch_f = float(ch.height) if ch.height > 0 else 100.0
            max_scr = max(cw_f * abs(ctf.scale_x), ch_f * abs(ctf.scale_y)) * view_sc
            qim = _get_cached_image_lod(ch.image_path, max_scr)
            if qim is not None and not qim.isNull():
                fast_img_children.append((
                    qim,
                    float(ch.origin_x),
                    float(ch.origin_y),
                    ctf.x,
                    ctf.y,
                    ctf.rotation,
                    ctf.scale_x,
                    ctf.scale_y,
                    ctf.opacity,
                    cw_f,
                    ch_f,
                ))
                continue
        fast_img_children.append(None)

    def _get_sprite_for(c_i: int, ch_l: Layer, eff_f: float, p_bucket: int) -> tuple[QImage, float, float, float, float] | None:
        if count < 3 or render_child_fn is None:
            return None
        skey = (c_i, p_bucket)
        if skey in sprite_cache:
            return sprite_cache[skey]
        bbox = _child_local_bbox_approx(ch_l, eff_f)
        entry: tuple[QImage, float, float, float, float] | None = None
        if bbox is not None:
            bx0, by0, bx1, by1 = bbox
            bw, bh = max(8.0, bx1 - bx0), max(8.0, by1 - by0)
            if bw <= 2048.0 and bh <= 2048.0:
                sp_sc = max(0.5, min(2.0, view_sc))
                sp_w = max(8, int(math.ceil(bw * sp_sc)))
                sp_h = max(8, int(math.ceil(bh * sp_sc)))
                sp_img = QImage(sp_w, sp_h, QImage.Format.Format_ARGB32_Premultiplied)
                sp_img.fill(Qt.GlobalColor.transparent)
                sp_p = QPainter(sp_img)
                sp_p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                sp_p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
                if abs(sp_sc - 1.0) > 1e-3:
                    sp_p.scale(sp_sc, sp_sc)
                sp_p.translate(-bx0, -by0)
                render_child_fn(sp_p, ch_l, eff_f, show_bones=False)
                sp_p.end()
                entry = (sp_img, bx0, by0, bw, bh)
        sprite_cache[skey] = entry
        return entry

    segs: list[tuple[float, float, float, float, float]] = []
    if not static_mode and layer.particle_preset == "rain" and doc is not None:
        segs = _gather_surface_segments(doc, layer, frame)

    p_seed = int(getattr(layer, "seed", 0))
    rng = random.Random()
    samples: list[tuple[float, float, float, float, float, float, float, float]] = []
    for i in range(count):
        rng.seed(hash((layer.id, p_seed, i)) & 0xFFFFFFFF)
        if static_mode:
            age = 0.0
            u = 0.0
        elif infinite_life:
            age = frame
            u = 0.0
        elif not full_speed_start:
            phase = (i / float(count)) * life if evenly else rng.uniform(0.0, life)
            rel_f = frame - start_f
            if rel_f < phase:
                continue
            age = (rel_f - phase) % life
            u = age / life
        else:
            phase = (i / float(count)) * life if evenly else rng.uniform(0.0, life)
            age = (frame + phase) % life
            u = age / life
        if vis_children:
            if tile_mode:
                unit_w = child_widths[i % len(child_widths)]
                step = max(1.0, unit_w + tile_margin)
                x0 = (i - (count - 1) * 0.5) * step
                y0 = 0.0 if eh <= 1e-4 else rng.uniform(-eh * 0.5, eh * 0.5)
            elif evenly:
                x0 = 0.0 if count == 1 else (-ew * 0.5 + ((i + 0.5) / float(count)) * ew)
                y0 = 0.0 if eh <= 1e-4 else rng.uniform(-eh * 0.5, eh * 0.5)
            else:
                x0 = rng.uniform(-ew * 0.5, ew * 0.5)
                y0 = rng.uniform(-eh * 0.5, eh * 0.5)
        else:
            if evenly and layer.particle_preset in ("rain", "snow", "birds"):
                x0 = ((i + 0.5) / float(count)) * ew
            else:
                x0 = rng.uniform(0.0, ew) if layer.particle_preset in ("rain", "snow", "birds") else rng.uniform(-30.0, 30.0)
            y0 = rng.uniform(-60.0, 20.0) if layer.particle_preset in ("rain", "snow") else rng.uniform(-15.0, 15.0)
        if static_mode:
            vx_cur, vy_cur = 0.0, 0.0
            px, py = x0, y0
        else:
            ang = base_rad + rng.uniform(-0.5, 0.5) * spread_rad
            spd = layer.velocity * rng.uniform(max(0.1, 1.0 - vel_spread), 1.0 + vel_spread)
            eff_age = age * (1.0 - 0.5 * damp * u) if damp > 0.0 else age
            vx_cur = math.cos(ang) * spd + acc_x * age
            vy_cur = math.sin(ang) * spd + acc_y * age
            px = x0 + math.cos(ang) * spd * eff_age + 0.5 * acc_x * (age * age)
            py = y0 + math.sin(ang) * spd * eff_age + 0.5 * acc_y * (age * age)
        samples.append((x0, y0, px, py, age, u, vx_cur, vy_cur))

    if not samples:
        return
    n_samp = len(samples)
    if segs and layer.particle_preset == "rain":
        hits = _find_surface_hits_batch(
            np.array([s[0] for s in samples], dtype=np.float64),
            np.array([s[1] for s in samples], dtype=np.float64),
            np.array([s[2] for s in samples], dtype=np.float64),
            np.array([s[3] for s in samples], dtype=np.float64),
            segs,
        )
    else:
        hits = [None] * n_samp

    if depth_sort and vis_children:
        order = sorted(range(n_samp), key=lambda idx: (samples[idx][3], idx))
    else:
        order = list(range(n_samp))

    painter.save()
    dev = painter.device()
    dev_w = dev.width() if dev is not None else 0
    dev_h = dev.height() if dev is not None else 0
    wt = painter.worldTransform()
    can_cull = bool(vis_children and dev_w > 0 and dev_h > 0 and wt.isAffine())
    child_half_spans = [
        (max(64.0, child_widths[k] * 0.65), max(64.0, (float(getattr(ch, "height", 0.0)) or child_widths[k]) * 0.85))
        for k, ch in enumerate(vis_children)
    ] if can_cull else []
    for i in order:
        x0, y0, px, py, age, u, vx_cur, vy_cur = samples[i]
        hit = hits[i]

        if vis_children and render_child_fn is not None:
            c_idx = i % len(vis_children)
            ch = vis_children[c_idx]
            cx, cy = child_centers[c_idx]
            if can_cull and hit is None:
                hw_c, hh_c = child_half_spans[c_idx]
                wrect = wt.mapRect(QRectF(px - hw_c, py - hh_c, hw_c * 2.0, hh_c * 2.0))
                if wrect.right() < -20.0 or wrect.left() > dev_w + 20.0 or wrect.bottom() < -20.0 or wrect.top() > dev_h + 20.0:
                    continue
            if hit is not None:
                hx, hy, slope, s_xa, s_xb = hit
                t_frac = (hy - y0) / max(1e-3, py - y0)
                dt = max(0.0, age * (1.0 - t_frac))
                if dt <= 10.0:
                    flow_dir = 1.0 if slope >= 0.0 else -1.0
                    fx = max(s_xa, min(s_xb, hx + flow_dir * dt * 2.2 * min(1.5, abs(slope))))
                    fy = hy + (fx - hx) * slope
                    painter.save()
                    painter.setOpacity(painter.opacity() * max(0.0, 1.0 - dt / 10.0))
                    painter.translate(fx, fy)
                    painter.scale(1.0 + dt * 0.06, max(0.3, 0.7 - dt * 0.05))
                    painter.translate(-cx, -cy)
                    render_child_fn(painter, ch, frame, show_bones=False)
                    painter.restore()
                continue
            painter.save()
            if u > 1e-4:
                painter.setOpacity(painter.opacity() * max(0.08, 1.0 - u * 0.75))
            eff_px, eff_py = px, py
            d_sc = 1.0
            if eh > 1e-4:
                depth_t = max(0.0, min(1.0, (y0 + eh * 0.5) / eh))
            elif tile_mode:
                depth_t = 0.5
            else:
                depth_t = (i / float(max(1, count - 1))) if count > 1 else 0.5
            if z_spread > 1e-4:
                z_i = (depth_t - 0.5) * z_spread
                z_sc = 900.0 / max(120.0, 900.0 - z_i)
                d_sc *= z_sc
                if in_3d_orbit or abs(cam_3d_angles[0]) > 1e-4 or abs(cam_3d_angles[1]) > 1e-4:
                    yaw_r = math.radians(cam_3d_angles[0])
                    pitch_r = math.radians(cam_3d_angles[1])
                    eff_px += z_i * math.sin(yaw_r)
                    eff_py -= z_i * math.sin(pitch_r)
                else:
                    eff_px *= z_sc
                    eff_py *= z_sc
            if ed > 1e-4 and eh > 1e-4:
                d_sc *= max(0.25, 1.0 + (depth_t - 0.5) * min(1.5, ed))
            painter.translate(eff_px, eff_py)
            if abs(d_sc - 1.0) > 1e-4:
                painter.scale(d_sc, d_sc)
            if orient and (abs(vx_cur) > 1e-4 or abs(vy_cur) > 1e-4):
                painter.rotate(math.degrees(math.atan2(vy_cur, vx_cur)))
            painter.translate(-cx, -cy)
            fast_entry = fast_img_children[c_idx]
            p_bucket = ((hash((layer.id, p_seed, i)) & 7) if rand_phase else 0)
            eff_f = frame + p_bucket * 3.0
            sprite_entry = _get_sprite_for(c_idx, ch, eff_f, p_bucket) if fast_entry is None else None
            if fast_entry is not None:
                qim, ox_c, oy_c, tx_c, ty_c, rot_c, sx_c, sy_c, op_c, cw_f, ch_f = fast_entry
                if op_c < 0.999:
                    painter.setOpacity(painter.opacity() * op_c)
                if abs(ox_c + tx_c) > 1e-4 or abs(oy_c + ty_c) > 1e-4:
                    painter.translate(ox_c + tx_c, oy_c + ty_c)
                if abs(rot_c) > 1e-4:
                    painter.rotate(rot_c)
                if abs(sx_c - 1.0) > 1e-4 or abs(sy_c - 1.0) > 1e-4:
                    painter.scale(sx_c, sy_c)
                if abs(ox_c) > 1e-4 or abs(oy_c) > 1e-4:
                    painter.translate(-ox_c, -oy_c)
                painter.drawImage(QRectF(0.0, 0.0, cw_f, ch_f), qim)
            elif sprite_entry is not None:
                sp_img, bx0, by0, bw, bh = sprite_entry
                painter.drawImage(QRectF(bx0, by0, bw, bh), sp_img)
            else:
                render_child_fn(painter, ch, eff_f, show_bones=False)
            painter.restore()
            continue

        r = int(c0.red() + (c1.red() - c0.red()) * u)
        g = int(c0.green() + (c1.green() - c0.green()) * u)
        b = int(c0.blue() + (c1.blue() - c0.blue()) * u)
        alpha = max(0, min(255, int(255 * (1.0 - u * 0.85))))
        col = QColor(r, g, b, alpha)
        sz = max(1.5, layer.particle_size * (1.0 + u * 1.4 if layer.particle_preset == "smoke" else 1.0 - u * 0.4))

        if layer.particle_preset == "rain":
            if hit is not None:
                hx, hy, slope, s_xa, s_xb = hit
                t_frac = (hy - y0) / max(1e-3, py - y0)
                dt = max(0.0, age * (1.0 - t_frac))
                # 1. Multi-droplet splash crown + ripple (0..8 frames after impact)
                if dt <= 8.0:
                    s_fade = max(0.0, 1.0 - dt / 8.0)
                    scol = QColor(r, g, b, int(alpha * s_fade))
                    painter.setPen(QPen(scol, max(1.1, sz * 0.25), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    sp_w = 2.0 + dt * 1.6
                    sp_h = max(0.5, (5.5 - dt * 0.55) * (0.6 + sz * 0.08))
                    # Surface normal bounce
                    nx, ny = -slope, 1.0
                    nlen = max(1e-4, math.hypot(nx, ny))
                    nx, ny = nx / nlen, -ny / nlen
                    painter.drawLine(QPointF(hx, hy), QPointF(hx - sp_w + nx * sp_h * 0.4, hy - sp_h))
                    painter.drawLine(QPointF(hx, hy), QPointF(hx + sp_w + nx * sp_h * 0.4, hy - sp_h))
                    painter.drawLine(QPointF(hx, hy), QPointF(hx + nx * sp_h * 1.1, hy + ny * sp_h * 1.1))
                    painter.drawEllipse(QPointF(hx, hy), sp_w * 0.85, 1.5)
                # 2. Downhill water trickle flowing along sloped surface (0..14 frames)
                if dt <= 14.0 and abs(slope) > 0.04:
                    f_fade = max(0.0, 1.0 - dt / 14.0)
                    flow_dir = 1.0 if slope >= 0.0 else -1.0
                    flow_spd = 2.4 * min(1.8, 0.4 + abs(slope))
                    fx1 = max(s_xa, min(s_xb, hx + flow_dir * dt * flow_spd))
                    fy1 = hy + (fx1 - hx) * slope
                    fx0 = max(s_xa, min(s_xb, fx1 - flow_dir * min(10.0, dt * 1.6)))
                    fy0 = hy + (fx0 - hx) * slope
                    fcol = QColor(r, g, b, int(alpha * 0.85 * f_fade))
                    painter.setPen(QPen(fcol, max(1.3, sz * 0.35), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                    painter.drawLine(QPointF(fx0, fy0), QPointF(fx1, fy1))
            else:
                painter.setPen(QPen(col, max(1.2, sz * 0.3)))
                painter.drawLine(QPointF(px, py), QPointF(px + math.cos(ang) * sz * 2.6, py + math.sin(ang) * sz * 2.6))
        elif layer.particle_preset == "fog":
            from PySide6.QtGui import QRadialGradient
            fog_r = max(24.0, sz * (4.5 + u * 3.0))
            fog_a = int(max(6, min(95, alpha * 0.38 * math.sin(u * math.pi))))
            fx = (x0 + (px - x0) * 0.45) % max(1.0, ew)
            fy = (y0 + (py - y0) * 0.35) % max(1.0, eh if eh > 1.0 else 720.0)
            rg = QRadialGradient(QPointF(fx, fy), fog_r)
            rg.setColorAt(0.0, QColor(r, g, b, fog_a))
            rg.setColorAt(0.55, QColor(r, g, b, int(fog_a * 0.45)))
            rg.setColorAt(1.0, QColor(r, g, b, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(rg))
            painter.drawEllipse(QPointF(fx, fy), fog_r * 1.25, fog_r * 0.82)
        elif layer.particle_preset == "birds":
            flap = math.sin((frame * 0.45) + i) * sz * 0.7
            painter.setPen(QPen(col, 2.0))
            painter.drawLine(QPointF(px - sz, py - flap), QPointF(px, py))
            painter.drawLine(QPointF(px, py), QPointF(px + sz, py - flap))
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(col))
            painter.drawEllipse(QPointF(px, py), sz, sz)
    painter.restore()
