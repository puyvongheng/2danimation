"""Jointless continuous-ribbon & cached Natural Media canvas stroke renderer.

Bridges `src/core/brushes/natural_media_synth.py` (pure NumPy/SciPy, single source
of truth shared with preview thumbnails) to Qt `QPainter` with LRU caching so
live canvas strokes match their dropdown/panel previews with zero polka-dot joints.
"""
from __future__ import annotations

from collections import OrderedDict
import hashlib
import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPainterPath, QPen, QPolygonF

from src.core.brushes.natural_media import NaturalBrushSpec
from src.core.brushes.natural_media_synth import apply_natural_media_texture

_NAT_CACHE: OrderedDict[tuple, tuple[QRectF, QImage]] = OrderedDict()
_NAT_CACHE_MAX = 96

# Taper profile per stroke_kind: (min_end_scale, sin_power, is_nib_angle)
_TAPER_PROFILES: dict[str, tuple[float, float, bool]] = {
    "micro_ink": (0.72, 0.35, False),
    "tech_pencil": (0.68, 0.35, False),
    "dip_nib": (0.14, 0.55, True),
    "sable_rigger": (0.08, 0.65, False),
    "script_liner": (0.10, 0.62, False),
    "detail_sable": (0.10, 0.60, False),
    "wc_sable": (0.16, 0.55, False),
    "wc_granulate": (0.20, 0.48, False),
    "wc_mop": (0.28, 0.42, False),
    "wc_bloom": (0.28, 0.42, False),
    "wc_pool": (0.28, 0.42, False),
    "wc_splat": (0.20, 0.48, False),
    "oil_bristle": (0.24, 0.44, False),
    "oil_impasto": (0.22, 0.44, False),
    "oil_filbert": (0.26, 0.46, False),
    "oil_fan": (0.24, 0.44, False),
    "oil_knife": (0.24, 0.40, False),
    "oil_blend": (0.32, 0.42, False),
    "pencil_grain": (0.18, 0.52, False),
    "graphite_soft": (0.22, 0.48, False),
    "side_shade": (0.26, 0.42, False),
    "crosshatch": (0.22, 0.46, False),
    "charcoal_vine": (0.24, 0.44, False),
    "chalk_pastel": (0.24, 0.44, False),
    "dry_bristle": (0.22, 0.45, False),
    "conte_crayon": (0.24, 0.44, False),
    "smudge_soft": (0.32, 0.42, False),
    "smudge_wet": (0.32, 0.42, False),
    "smudge_finger": (0.34, 0.42, False),
}


def configure_natural_stroke_cache(low_ram: bool) -> None:
    global _NAT_CACHE_MAX
    _NAT_CACHE_MAX = 48 if low_ram else 96
    while len(_NAT_CACHE) > _NAT_CACHE_MAX:
        _NAT_CACHE.popitem(last=False)


def clear_natural_stroke_cache() -> None:
    _NAT_CACHE.clear()


def group_continuous_runs(draw_list: list) -> list[list]:
    """Split draw_list into connected runs where end(seg_i) == start(seg_{i+1})."""
    if not draw_list:
        return []
    runs: list[list] = [[draw_list[0]]]
    for item in draw_list[1:]:
        prev_seg = runs[-1][-1][1]
        cur_seg = item[1]
        p_end = prev_seg.pointAtPercent(1.0)
        p_start = cur_seg.pointAtPercent(0.0)
        if math.hypot(p_end.x() - p_start.x(), p_end.y() - p_start.y()) <= 1.2:
            runs[-1].append(item)
        else:
            runs.append([item])
    return runs


def merge_run_to_qpath(run: list) -> QPainterPath:
    """Merge connected QPainterPath segments into one single continuous QPainterPath."""
    out = QPainterPath()
    first = True
    for item in run:
        seg: QPainterPath = item[1]
        n_el = seg.elementCount()
        idx = 0
        while idx < n_el:
            el = seg.elementAt(idx)
            if el.type == QPainterPath.ElementType.MoveToElement:
                if first:
                    out.moveTo(el.x, el.y)
                    first = False
                idx += 1
            elif el.type == QPainterPath.ElementType.LineToElement:
                if first:
                    out.moveTo(el.x, el.y)
                    first = False
                else:
                    out.lineTo(el.x, el.y)
                idx += 1
            elif el.type == QPainterPath.ElementType.CurveToElement and idx + 2 < n_el:
                c1 = el
                c2 = seg.elementAt(idx + 1)
                ep = seg.elementAt(idx + 2)
                if first:
                    out.moveTo(ep.x, ep.y)
                    first = False
                else:
                    out.cubicTo(c1.x, c1.y, c2.x, c2.y, ep.x, ep.y)
                idx += 3
            else:
                idx += 1
    return out


def build_normal_offset_qpath(src: QPainterPath, offset: float) -> QPainterPath:
    """Offset a continuous QPainterPath along its true local curve normal."""
    total_len = float(src.length())
    if total_len < 1.0 or abs(offset) < 1e-3:
        return src
    n_steps = max(8, min(140, int(math.ceil(total_len / 6.0))))
    out = QPainterPath()
    for i in range(n_steps + 1):
        t = i / float(n_steps)
        pt = src.pointAtPercent(t)
        ang = math.radians(-src.angleAtPercent(t) + 90.0)
        ox = pt.x() + math.cos(ang) * offset
        oy = pt.y() + math.sin(ang) * offset
        if i == 0:
            out.moveTo(ox, oy)
        else:
            out.lineTo(ox, oy)
    return out


def _sample_run_points(
    run: list,
    base_stroke_w: float,
    is_closed: bool,
    stroke_kind: str,
    width_mul: float = 1.0,
) -> tuple[list[tuple[float, float, float]], float, tuple[int, int, int], float]:
    """Sample a connected run into (x, y, half_w) points spanning u in [0, 1]."""
    raw_pts: list[tuple[float, float, float, float]] = []  # (x, y, w_mul_pt, op)
    r_sum = g_sum = b_sum = 0.0
    op_sum = 0.0
    w_vals: list[float] = []
    for item in run:
        _sidx, seg, r, g, b, op, _w_avg, w0, w1 = item
        slen = max(1.0, float(seg.length()))
        n_sub = max(3, min(32, int(math.ceil(slen / 5.0))))
        start_k = 0 if not raw_pts else 1
        for k in range(start_k, n_sub + 1):
            t = k / float(n_sub)
            pt = seg.pointAtPercent(t)
            wm_pt = w0 * (1.0 - t) + w1 * t
            raw_pts.append((float(pt.x()), float(pt.y()), float(wm_pt), float(op)))
            w_vals.append(float(wm_pt))
        r_sum += r
        g_sum += g
        b_sum += b
        op_sum += op
    cnt = max(1, len(run))
    avg_rgb = (int(round(r_sum / cnt)), int(round(g_sum / cnt)), int(round(b_sum / cnt)))
    avg_op = max(0.03, min(1.0, op_sum / cnt))
    if len(raw_pts) < 2:
        return [], max(1.0, base_stroke_w), avg_rgb, avg_op

    # Cumulative arc-length for smooth end-taper across the ENTIRE stroke run
    cum: list[float] = [0.0]
    for i in range(1, len(raw_pts)):
        d = math.hypot(raw_pts[i][0] - raw_pts[i - 1][0], raw_pts[i][1] - raw_pts[i - 1][1])
        cum.append(cum[-1] + d)
    total_len = max(1e-4, cum[-1])

    uniform_w = (max(w_vals) - min(w_vals)) < 0.06
    taper_cfg = _TAPER_PROFILES.get(stroke_kind, (0.24, 0.46, False))
    min_end, pwr, is_nib = taper_cfg
    eff_base_w = max(1.0, float(base_stroke_w) * float(width_mul))
    if stroke_kind == "micro_ink":
        eff_base_w = max(0.8, min(3.2, float(base_stroke_w) * 0.34))
    elif stroke_kind == "tech_pencil":
        eff_base_w = max(1.0, min(4.2, float(base_stroke_w) * 0.46))

    samples: list[tuple[float, float, float]] = []
    for i, (px, py, wm_pt, _op_i) in enumerate(raw_pts):
        u = cum[i] / total_len
        taper = 1.0
        if not is_closed and uniform_w:
            taper = min_end + (1.0 - min_end) * (math.sin(max(0.0, min(1.0, u)) * math.pi) ** pwr)
        nib_mul = 1.0
        if is_nib:
            pa = raw_pts[max(0, i - 1)]
            pb = raw_pts[min(len(raw_pts) - 1, i + 1)]
            ang = math.atan2(pb[1] - pa[1], pb[0] - pa[0])
            nib_mul = 0.24 + 0.96 * abs(math.sin(ang + math.pi * 0.25))
        hw = max(0.35, eff_base_w * 0.5 * wm_pt * taper * nib_mul)
        samples.append((px, py, hw))
    return samples, eff_base_w, avg_rgb, avg_op


def _build_ribbon_qpath(samples: list[tuple[float, float, float]], is_closed: bool = False) -> QPainterPath:
    """Build a razor-smooth anti-aliased variable-width polygon ribbon QPainterPath."""
    n = len(samples)
    if n < 2:
        return QPainterPath()
    left: list[QPointF] = []
    right: list[QPointF] = []
    for i in range(n):
        x, y, hw = samples[i]
        xa, ya, _ = samples[(i - 1) % n] if is_closed else samples[max(0, i - 1)]
        xb, yb, _ = samples[(i + 1) % n] if is_closed else samples[min(n - 1, i + 1)]
        dx, dy = xb - xa, yb - ya
        ln = math.hypot(dx, dy)
        nx, ny = (-dy / ln, dx / ln) if ln > 1e-5 else (0.0, 1.0)
        left.append(QPointF(x + nx * hw, y + ny * hw))
        right.append(QPointF(x - nx * hw, y - ny * hw))

    qp = QPainterPath()
    if is_closed:
        qp.setFillRule(Qt.FillRule.WindingFill)
        qp.moveTo(left[0])
        for pt in left[1:]:
            qp.lineTo(pt)
        qp.closeSubpath()
        qp.moveTo(right[-1])
        for pt in reversed(right[:-1]):
            qp.lineTo(pt)
        qp.closeSubpath()
    else:
        qp.moveTo(left[0])
        for pt in left[1:]:
            qp.lineTo(pt)
        for pt in reversed(right):
            qp.lineTo(pt)
        qp.closeSubpath()
    return qp


def draw_tapered_ink_run(
    painter: QPainter,
    run: list,
    base_stroke_w: float,
    is_closed: bool,
    stroke_kind: str = "detail_sable",
) -> None:
    """Draw a crisp jointless tapered variable-width ink ribbon (zero per-segment seams)."""
    samples, _eff_w, avg_rgb, avg_op = _sample_run_points(run, base_stroke_w, is_closed, stroke_kind, 1.0)
    if len(samples) < 2:
        return
    ribbon = _build_ribbon_qpath(samples, is_closed=is_closed)
    col = QColor(avg_rgb[0], avg_rgb[1], avg_rgb[2], int(255 * avg_op))
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(col))
    painter.drawPath(ribbon)
    painter.restore()


def _render_natural_run_cached(
    run: list,
    spec: NaturalBrushSpec,
    base_stroke_w: float,
    is_closed: bool,
    vpath_id: str,
) -> tuple[QRectF, QImage] | None:
    # Preview stroke_kind uses slightly gentler width_mul on canvas so 8px stays near 8-12px
    w_mul = max(0.55, min(1.55, 0.55 + spec.width_mul * 0.48))
    samples, eff_w, avg_rgb, avg_op = _sample_run_points(run, base_stroke_w, is_closed, spec.stroke_kind, w_mul)
    if len(samples) < 2:
        return None
    sk = spec.stroke_kind
    # Fine-tip ink renders razor-sharp directly as vector ribbon without raster overhead
    if sk in ("micro_ink", "sable_rigger", "script_liner", "detail_sable"):
        return None

    # Compute tight bounding box + soft feather/splatter padding
    xs = [s[0] for s in samples]
    ys = [s[1] for s in samples]
    max_hw = max(s[2] for s in samples)
    extra_pad = max(8.0, eff_w * (1.85 if sk == "wc_splat" else (1.1 if sk.startswith(("wc_", "smudge_")) else 0.7)))
    x0 = min(xs) - max_hw - extra_pad
    y0 = min(ys) - max_hw - extra_pad
    x1 = max(xs) + max_hw + extra_pad
    y1 = max(ys) + max_hw + extra_pad
    dst_rect = QRectF(x0, y0, max(4.0, x1 - x0), max(4.0, y1 - y0))

    # Build deterministic compact LRU cache key
    h_in = "|".join(f"{s[0]:.1f},{s[1]:.1f},{s[2]:.2f}" for s in samples[:: max(1, len(samples) // 24)])
    geo_sig = hashlib.blake2b(f"{len(samples)}|{h_in}|{x0:.1f},{y0:.1f}".encode("ascii"), digest_size=8).hexdigest()
    key = (spec.preset_id, geo_sig, avg_rgb, round(avg_op, 2), round(eff_w, 1), is_closed, vpath_id)
    cached = _NAT_CACHE.get(key)
    if cached is not None:
        _NAT_CACHE.move_to_end(key)
        return cached

    max_dim = max(dst_rect.width(), dst_rect.height(), 1.0)
    sc = min(1.0, 512.0 / max_dim)
    iw = max(4, int(math.ceil(dst_rect.width() * sc)))
    ih = max(4, int(math.ceil(dst_rect.height() * sc)))

    mask_img = QImage(iw, ih, QImage.Format.Format_RGBA8888)
    mask_img.fill(Qt.GlobalColor.transparent)
    mp = QPainter(mask_img)
    mp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    mp.scale(sc, sc)
    mp.translate(-dst_rect.left(), -dst_rect.top())
    mp.setPen(Qt.PenStyle.NoPen)
    mp.setBrush(QBrush(QColor(255, 255, 255, 255)))
    ribbon = _build_ribbon_qpath(samples, is_closed=is_closed)
    mp.drawPath(ribbon)

    # Organic delicate micro-splatter droplets ONLY for Watercolor Splatter
    if sk == "wc_splat":
        seed_i = int.from_bytes(hashlib.blake2b(str(vpath_id).encode("utf-8"), digest_size=4).digest(), "little")
        rng = np.random.default_rng(seed_i)
        n_drops = max(6, min(28, len(samples) // 3))
        for _ in range(n_drops):
            si = int(rng.integers(0, len(samples)))
            sx, sy, shw = samples[si]
            ox = float(rng.normal(0.0, max(5.0, eff_w * 0.95)))
            oy = float(rng.normal(0.0, max(5.0, eff_w * 0.95)))
            rr = max(0.9, float(rng.uniform(0.10, 0.34)) * eff_w)
            al = int(rng.integers(150, 255))
            mp.setBrush(QBrush(QColor(255, 255, 255, al)))
            mp.drawEllipse(QPointF(sx + ox, sy + oy), rr, rr)
    mp.end()

    buf = mask_img.constBits()
    arr = np.frombuffer(buf, dtype=np.uint8).reshape((ih, iw, 4))
    coverage = arr[:, :, 3].astype(np.float32) / 255.0

    rgba = apply_natural_media_texture(
        coverage,
        avg_rgb,
        avg_op,
        sk,
        stroke_w_px=max(2.0, eff_w * sc),
        world_offset=(int(math.floor(dst_rect.left() * sc)), int(math.floor(dst_rect.top() * sc))),
        is_preview=False,
    )
    rgba_c = np.ascontiguousarray(rgba, dtype=np.uint8)
    qimg = QImage(rgba_c.data, iw, ih, iw * 4, QImage.Format.Format_RGBA8888).copy()

    entry = (dst_rect, qimg)
    _NAT_CACHE[key] = entry
    _NAT_CACHE.move_to_end(key)
    while len(_NAT_CACHE) > _NAT_CACHE_MAX:
        _NAT_CACHE.popitem(last=False)
    return entry


def draw_natural_media_runs(
    painter: QPainter,
    runs: list[list],
    spec: NaturalBrushSpec,
    base_stroke_w: float,
    is_closed: bool,
    vpath_id: str,
) -> None:
    """Render all connected runs of a Natural Media brush preset onto `painter`."""
    sk = spec.stroke_kind
    for ri, run in enumerate(runs):
        if sk in ("micro_ink", "sable_rigger", "script_liner", "detail_sable"):
            draw_tapered_ink_run(painter, run, base_stroke_w, is_closed, stroke_kind=sk)
            continue
        rendered = _render_natural_run_cached(run, spec, base_stroke_w, is_closed, f"{vpath_id}:{ri}")
        if rendered is None:
            draw_tapered_ink_run(painter, run, base_stroke_w, is_closed, stroke_kind=sk)
            continue
        dst_rect, qimg = rendered
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.drawImage(dst_rect, qimg)
        painter.restore()
