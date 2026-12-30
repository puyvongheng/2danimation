"""Ultra-detailed 100% pure VectorLayer trees (11 species) — infinite zoom, zero pixelation.

Pure Python + NumPy (ZERO PySide6 imports — complies with AGENTS.md).
Every tree has its trunk base planted cleanly at local `(0, 0)` with canopy rising into
negative `y`, so placement aligns to any ground line and wind rotation sways from the roots.
"""
from __future__ import annotations

import math

import numpy as np

from src.core.math.vec2 import Vec2
from src.core.model.layers import VectorLayer
from src.core.model.shapes import VectorPath, VectorPoint
from src.core.model.types import InterpolationType, ShapeStyle


def _st(
    fill: str,
    stroke: str = "#1E1610",
    sw: float = 0.0,
    *,
    fill_on: bool = True,
    opacity: float = 1.0,
) -> ShapeStyle:
    return ShapeStyle(
        fill_color=fill,
        fill_enabled=fill_on,
        stroke_color=stroke,
        stroke_width=sw,
        stroke_enabled=sw > 0.05,
        stroke_cap="round",
        stroke_join="round",
        opacity=opacity,
    )


def _poly(pts: list[tuple[float, float]], style: ShapeStyle, name: str = "P", closed: bool = True) -> VectorPath:
    return VectorPath(
        name=name,
        closed=closed,
        style=style,
        points=[VectorPoint(Vec2(float(x), float(y))) for x, y in pts],
    )


def _smooth(
    pts: list[tuple[float, float]],
    style: ShapeStyle,
    name: str = "S",
    closed: bool = True,
    tension: float = 0.22,
) -> VectorPath:
    vp = _poly(pts, style, name, closed=closed)
    n = len(vp.points)
    if n < 2:
        return vp
    for i in range(n):
        if closed:
            pp = vp.points[(i - 1) % n].pos
            pn = vp.points[(i + 1) % n].pos
            tan = (pn - pp) * tension
            vp.points[i].handle_in = vp.points[i].pos - tan
            vp.points[i].handle_out = vp.points[i].pos + tan
        elif i == 0:
            tan = (vp.points[1].pos - vp.points[0].pos) * tension
            vp.points[i].handle_out = vp.points[0].pos + tan
        elif i == n - 1:
            tan = (vp.points[n - 1].pos - vp.points[n - 2].pos) * tension
            vp.points[i].handle_in = vp.points[n - 1].pos - tan
        else:
            tan = (vp.points[i + 1].pos - vp.points[i - 1].pos) * tension
            vp.points[i].handle_in = vp.points[i].pos - tan
            vp.points[i].handle_out = vp.points[i].pos + tan
    return vp


def _ellipse_vp(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    style: ShapeStyle,
    name: str = "E",
    ang_rad: float = 0.0,
) -> VectorPath:
    """Crisp 4-point cubic-Bezier ellipse (lightweight, exact at infinite zoom!)."""
    k = 0.55228475
    ca, sa = math.cos(ang_rad), math.sin(ang_rad)

    def _xf(lx: float, ly: float) -> Vec2:
        return Vec2(cx + lx * ca - ly * sa, cy + lx * sa + ly * ca)

    pts = [
        VectorPoint(_xf(0, -ry), handle_in=_xf(-rx * k, -ry), handle_out=_xf(rx * k, -ry)),
        VectorPoint(_xf(rx, 0), handle_in=_xf(rx, -ry * k), handle_out=_xf(rx, ry * k)),
        VectorPoint(_xf(0, ry), handle_in=_xf(rx * k, ry), handle_out=_xf(-rx * k, ry)),
        VectorPoint(_xf(-rx, 0), handle_in=_xf(-rx, ry * k), handle_out=_xf(-rx, -ry * k)),
    ]
    return VectorPath(name=name, closed=True, style=style, points=pts)


def _puff_vp(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    style: ShapeStyle,
    rng: np.random.Generator,
    name: str = "Puff",
    lobes: int = 7,
    bump: float = 0.24,
) -> VectorPath:
    """Organic scalloped Bezier leaf-cluster cloud (crisp & painterly at 400%+ zoom!)."""
    pts: list[VectorPoint] = []
    phase = float(rng.uniform(0.0, math.tau))
    total = lobes * 2
    for i in range(total):
        a = phase + (i / float(total)) * math.tau
        is_crest = (i % 2 == 0)
        r_mul = (1.0 + bump * float(rng.uniform(0.65, 1.25))) if is_crest else (1.0 - bump * float(rng.uniform(0.35, 0.70)))
        px = cx + math.cos(a) * rx * r_mul
        py = cy + math.sin(a) * ry * r_mul
        tx = -math.sin(a) * rx
        ty = math.cos(a) * ry
        mag = 0.20 if is_crest else 0.14
        v = Vec2(px, py)
        t = Vec2(tx * mag, ty * mag)
        pts.append(VectorPoint(v, handle_in=v - t, handle_out=v + t))
    return VectorPath(name=name, closed=True, style=style, points=pts)


def _lance_leaf(
    x0: float,
    y0: float,
    ang_rad: float,
    length: float,
    width: float,
    droop: float,
    style: ShapeStyle,
    name: str = "Leaf",
) -> VectorPath:
    """Gracefully arched tapered lance/leaflet blade using curved Bezier control points."""
    ca, sa = math.cos(ang_rad), math.sin(ang_rad)
    nx, ny = -sa, ca
    tip_x = x0 + ca * length
    tip_y = y0 + sa * length + droop
    mid_x = x0 + ca * length * 0.44
    mid_y = y0 + sa * length * 0.44 + droop * 0.30
    hw = width * 0.5
    p0 = Vec2(x0, y0)
    pl = Vec2(mid_x + nx * hw, mid_y + ny * hw)
    pt = Vec2(tip_x, tip_y)
    pr = Vec2(mid_x - nx * hw, mid_y - ny * hw)
    pts = [
        VectorPoint(p0, handle_out=Vec2(x0 + ca * length * 0.20 + nx * hw * 0.65, y0 + sa * length * 0.20 + ny * hw * 0.65 + droop * 0.10)),
        VectorPoint(pl, handle_in=Vec2(mid_x - ca * length * 0.14 + nx * hw, mid_y - sa * length * 0.14 + ny * hw),
                    handle_out=Vec2(mid_x + ca * length * 0.20 + nx * hw * 0.55, mid_y + sa * length * 0.20 + ny * hw * 0.55 + droop * 0.24)),
        VectorPoint(pt),
        VectorPoint(pr, handle_in=Vec2(mid_x + ca * length * 0.20 - nx * hw * 0.55, mid_y + sa * length * 0.20 - ny * hw * 0.55 + droop * 0.24),
                    handle_out=Vec2(mid_x - ca * length * 0.14 - nx * hw, mid_y - sa * length * 0.14 - ny * hw)),
    ]
    return VectorPath(name=name, closed=True, style=style, points=pts)


def _apply_sway(lyr: VectorLayer, x: float, y: float, sway_deg: float) -> VectorLayer:
    lyr.origin_x = 0.0
    lyr.origin_y = 0.0
    lyr.tracks["x"].default_value = float(x)
    lyr.tracks["y"].default_value = float(y)
    if sway_deg > 0.01:
        lyr.tracks["rotation"].set_keyframe(0, -sway_deg, InterpolationType.SMOOTH)
        lyr.tracks["rotation"].set_keyframe(52, sway_deg, InterpolationType.SMOOTH)
        lyr.tracks["rotation"].loop_mode = "pingpong"
    return lyr


def _buttress_roots(
    paths: list[VectorPath],
    trunk_w: float,
    bark_dark: str,
    bark_mid: str,
    bark_lit: str,
    *,
    wide: float = 1.0,
) -> None:
    """Natural concave flared buttress root base seamlessly blended into the lower trunk."""
    hw = trunk_w * 0.5
    spread = hw * 1.90 * wide
    # Tuck top gently inside the trunk contour (zero horizontal shelf step!)
    sil = [
        (-hw * 0.72, -74.0),
        (-hw * 0.88, -42.0),
        (-hw * 1.22 * wide, -15.0),
        (-spread, 1.5),
        (-hw * 0.96, 2.8),
        (-hw * 0.36, -3.5),
        (-hw * 0.12, 3.0),
        (hw * 0.28, 3.0),
        (hw * 0.58, -3.5),
        (hw * 1.00, 2.8),
        (spread * 1.02, 1.5),
        (hw * 1.20 * wide, -15.0),
        (hw * 0.88, -42.0),
        (hw * 0.72, -74.0),
    ]
    paths.append(_poly(sil, _st(bark_mid, bark_dark, 0.0), "RootButtress"))
    # Outer left/right flared edges stroked cleanly without a top horizontal cap line
    paths.append(_smooth(
        [(hw * 0.76, -54.0), (hw * 0.94, -28.0), (spread * 0.98, 1.2)],
        _st(bark_dark, bark_dark, 1.0, fill_on=False, opacity=0.85),
        "RootEdgeR",
        closed=False,
    ))
    paths.append(_smooth(
        [(-hw * 0.76, -54.0), (-hw * 0.94, -28.0), (-spread * 0.96, 1.2)],
        _st(bark_dark, bark_dark, 1.0, fill_on=False, opacity=0.85),
        "RootEdgeL",
        closed=False,
    ))
    # Sunlit right root slope & shadow left root slope
    paths.append(_smooth(
        [(hw * 0.34, -56.0), (hw * 0.62, -26.0), (spread * 0.82, 0.0)],
        _st(bark_lit, bark_lit, max(2.2, trunk_w * 0.10), fill_on=False, opacity=0.72),
        "RootLit",
        closed=False,
    ))
    paths.append(_smooth(
        [(-hw * 0.42, -52.0), (-hw * 0.72, -24.0), (-spread * 0.78, 0.0)],
        _st(bark_dark, bark_dark, max(2.2, trunk_w * 0.11), fill_on=False, opacity=0.78),
        "RootSh",
        closed=False,
    ))
    paths.append(_smooth(
        [(0.0, -34.0), (-hw * 0.08, -14.0), (-hw * 0.04, 1.0)],
        _st(bark_dark, bark_dark, max(1.6, trunk_w * 0.07), fill_on=False, opacity=0.62),
        "RootCrevice",
        closed=False,
    ))


def _grow_branch_vec(
    paths: list[VectorPath],
    x0: float,
    y0: float,
    ang_rad: float,
    length: float,
    thickness: float,
    depth: int,
    rng: np.random.Generator,
    bark_dark: str,
    bark_mid: str,
    bark_lit: str,
    tips_out: list[tuple[float, float, float]],
    *,
    spread: float = 0.50,
    len_decay: float = 0.72,
    aerial_roots: bool = False,
    flatten_y: float = 0.0,
) -> None:
    segs = 3 if depth >= 3 else 2
    cx, cy = x0, y0
    ang = ang_rad
    cur_t = thickness
    pts_l: list[tuple[float, float]] = []
    pts_r: list[tuple[float, float]] = []
    seg_len = length / segs
    for s in range(segs + 1):
        nx, ny = -math.sin(ang), math.cos(ang)
        hw = max(1.0, cur_t * 0.5)
        pts_l.append((cx + nx * hw, cy + ny * hw))
        pts_r.append((cx - nx * hw, cy - ny * hw))
        if s < segs:
            ang += float(rng.uniform(-0.12, 0.12))
            if flatten_y > 0.0 and depth <= 2:
                # Encourage horizontal umbrella spread (e.g. Acacia / Banyan)
                ang += (math.pi if math.cos(ang) < 0 else 0.0 - ang) * flatten_y * 0.12
                ang = max(-math.pi + 0.18, min(-0.18, ang))
            cx += math.cos(ang) * seg_len
            cy += math.sin(ang) * seg_len
            cur_t *= 0.82

    paths.append(_smooth(pts_l + list(reversed(pts_r)), _st(bark_mid, bark_dark, 0.8 if depth >= 2 else 0.0), "Branch", tension=0.16))
    if thickness >= 6.5:
        paths.append(_smooth(pts_r, _st(bark_lit, bark_lit, max(1.2, thickness * 0.16), fill_on=False, opacity=0.76), "BarkLit", closed=False, tension=0.16))
        paths.append(_smooth(pts_l, _st(bark_dark, bark_dark, max(1.2, thickness * 0.20), fill_on=False, opacity=0.78), "BarkSh", closed=False, tension=0.16))

    # Gnarled hanging banyan aerial roots dropping straight from wide outer boughs
    if aerial_roots and depth in (1, 2) and abs(cx) > 38.0 and rng.random() < 0.58:
        rx = cx + float(rng.uniform(-6, 6))
        rw = float(rng.uniform(1.8, 3.8))
        sw_x = float(rng.uniform(-6, 6))
        paths.append(_smooth(
            [(rx - rw * 0.45, cy), (rx + sw_x - rw * 0.35, cy * 0.45), (rx + sw_x - rw * 0.58, 1.0),
             (rx + sw_x + rw * 0.58, 1.0), (rx + sw_x + rw * 0.35, cy * 0.45), (rx + rw * 0.45, cy)],
            _st(bark_mid, bark_dark, 0.5, opacity=0.88),
            "AerialRoot",
            tension=0.14,
        ))

    if depth <= 0 or length < 22.0:
        tips_out.append((cx, cy, max(28.0, length * 1.45)))
        return

    # Only add foliage hubs on upper sub-branches (never on the bare trunk fork!)
    if depth == 1:
        tips_out.append((cx, cy, max(30.0, length * 1.15)))

    n_ch = 2 if depth <= 2 else int(rng.integers(2, 4))
    for ci in range(n_ch):
        off = (-spread if ci == 0 else spread) if n_ch == 2 else (-spread * 1.12 + (ci / (n_ch - 1)) * spread * 2.24)
        off += float(rng.uniform(-0.12, 0.12))
        _grow_branch_vec(
            paths, cx, cy, ang + off,
            length * len_decay * float(rng.uniform(0.88, 1.08)),
            max(2.2, cur_t * 0.67),
            depth - 1, rng, bark_dark, bark_mid, bark_lit, tips_out,
            spread=spread * 0.96, len_decay=len_decay, aerial_roots=aerial_roots,
            flatten_y=flatten_y,
        )


def _add_leaf_clouds(
    paths: list[VectorPath],
    tips: list[tuple[float, float, float]],
    rng: np.random.Generator,
    pal_dark: str,
    pal_mid: str,
    pal_lit: str,
    pal_rim: str,
    *,
    per_tip: int = 3,
    leaf_rx: float = 28.0,
    leaf_ry: float = 19.0,
    y_squash: float = 0.70,
    fruits: str | None = None,
    falling_petals: bool = False,
) -> None:
    """3-pass AO scalloped foliage clouds: deep shadow -> rich mid canopy -> sunlit rim clusters."""
    sh_paths: list[VectorPath] = []
    mid_paths: list[VectorPath] = []
    lit_paths: list[VectorPath] = []
    accent_paths: list[VectorPath] = []
    for tx, ty, rad in tips:
        rr = rad * 0.72
        for _ in range(max(2, per_tip)):
            a = float(rng.uniform(0, math.tau))
            r = rr * (float(rng.random()) ** 0.62)
            lx = tx + math.cos(a) * r
            ly = ty + math.sin(a) * r * y_squash + rad * 0.22
            sh_paths.append(_puff_vp(lx, ly, leaf_rx * float(rng.uniform(0.95, 1.32)), leaf_ry * float(rng.uniform(0.88, 1.24)),
                                     _st(pal_dark, opacity=0.95), rng, "LeafSh", lobes=7, bump=0.22))
        for _ in range(per_tip + 1):
            a = float(rng.uniform(0, math.tau))
            r = rr * (float(rng.random()) ** 0.66)
            lx = tx + math.cos(a) * r
            ly = ty + math.sin(a) * r * y_squash
            mid_paths.append(_puff_vp(lx, ly, leaf_rx * float(rng.uniform(0.76, 1.18)), leaf_ry * float(rng.uniform(0.72, 1.14)),
                                      _st(pal_mid, opacity=0.96), rng, "LeafMid", lobes=7, bump=0.24))
        for _ in range(max(2, per_tip)):
            a = float(rng.uniform(-math.pi * 0.92, 0.20))
            r = rr * float(rng.uniform(0.10, 0.88))
            lx = tx + math.cos(a) * r + rad * 0.14
            ly = ty + math.sin(a) * r * y_squash - rad * 0.18
            col = pal_rim if rng.random() < 0.42 else pal_lit
            lit_paths.append(_puff_vp(lx, ly, leaf_rx * float(rng.uniform(0.58, 0.92)), leaf_ry * float(rng.uniform(0.54, 0.88)),
                                      _st(col, opacity=0.96), rng, "LeafLit", lobes=6, bump=0.26))
        if fruits and rng.random() < 0.48:
            for _ in range(int(rng.integers(1, 3))):
                fx = tx + float(rng.uniform(-rr * 0.65, rr * 0.65))
                fy = ty + float(rng.uniform(0.0, rr * 0.55))
                accent_paths.append(_ellipse_vp(fx, fy, 5.2, 7.0, _st(fruits, "#8A5205", 0.85), "Fruit", float(rng.uniform(-0.25, 0.25))))
                accent_paths.append(_ellipse_vp(fx + 1.6, fy - 2.0, 1.4, 2.2, _st("#FFF2A6", opacity=0.85), "FruitHi"))

    if falling_petals:
        xs = [t[0] for t in tips]
        ys = [t[1] for t in tips]
        if xs and ys:
            for _ in range(14):
                px = float(rng.uniform(min(xs) - 20, max(xs) + 35))
                py = float(rng.uniform(max(ys) + 18, -26.0))
                col = pal_rim if rng.random() < 0.55 else pal_lit
                accent_paths.append(_ellipse_vp(px, py, 3.8, 2.2, _st(col, opacity=0.88), "Petal", float(rng.uniform(-1.0, 1.0))))

    paths.extend(sh_paths)
    paths.extend(mid_paths)
    paths.extend(lit_paths)
    paths.extend(accent_paths)


def _build_broadleaf_vector(
    name: str,
    seed: int,
    bark: tuple[str, str, str],
    pal: tuple[str, str, str, str],
    *,
    trunk_h: float = 148.0,
    trunk_w: float = 42.0,
    depth: int = 4,
    spread: float = 0.52,
    len_decay: float = 0.72,
    per_tip: int = 3,
    leaf_rx: float = 28.0,
    leaf_ry: float = 19.0,
    y_squash: float = 0.70,
    aerial_roots: bool = False,
    root_wide: float = 1.0,
    flatten_y: float = 0.0,
    fruits: str | None = None,
    falling_petals: bool = False,
    sway: float = 0.9,
    x: float = 640.0,
    y: float = 520.0,
) -> VectorLayer:
    rng = np.random.default_rng(seed)
    paths: list[VectorPath] = []
    # Soft grounded root shadow & natural flared buttress roots (drawn before trunk!)
    paths.append(_ellipse_vp(0.0, 2.0, 62.0 * root_wide, 10.0, _st("#1A1410", opacity=0.25), "GroundShadow"))
    tips: list[tuple[float, float, float]] = []
    _buttress_roots(paths, trunk_w, bark[0], bark[1], bark[2], wide=root_wide)
    _grow_branch_vec(
        paths, 0.0, 0.0, -math.pi * 0.5 + float(rng.uniform(-0.04, 0.04)),
        trunk_h, trunk_w, depth, rng, bark[0], bark[1], bark[2], tips,
        spread=spread, len_decay=len_decay, aerial_roots=aerial_roots, flatten_y=flatten_y,
    )
    _add_leaf_clouds(
        paths, tips, rng, pal[0], pal[1], pal[2], pal[3],
        per_tip=per_tip, leaf_rx=leaf_rx, leaf_ry=leaf_ry, y_squash=y_squash,
        fruits=fruits, falling_petals=falling_petals,
    )
    return _apply_sway(VectorLayer(name=name, paths=paths), x, y, sway)


def build_vec_pine(x: float = 640.0, y: float = 520.0) -> VectorLayer:
    rng = np.random.default_rng(107)
    paths: list[VectorPath] = [_ellipse_vp(0, 2, 74, 11, _st("#181C14", opacity=0.28), "GroundShadow")]
    # Exposed lower trunk with flared roots
    _buttress_roots(paths, 34.0, "#2B1C12", "#523826", "#7C583E", wide=1.12)
    paths.append(_poly([(-16, 0), (-3.5, -535), (3.5, -535), (16, 0)], _st("#523826", "#2B1C12", 0.9), "Trunk"))
    paths.append(_poly([(5, 0), (1.2, -495), (3.5, -495), (12, 0)], _st("#7C583E", opacity=0.78), "TrunkLit"))

    tiers = 16
    for ti in range(tiers):
        u = ti / float(tiers - 1)
        ty = -525.0 + u * 448.0
        span = 18.0 + (u ** 0.92) * 198.0
        bh = 22.0 + u * 30.0
        # Jagged drooping conifer bough tier with shadowed underside
        b_pts = [
            (0.0, ty - bh * 0.80),
            (span * 0.34, ty - bh * 0.12),
            (span * 0.72, ty + bh * 0.18),
            (span * 1.00, ty + bh * 0.72),
            (span * 0.66, ty + bh * 0.44),
            (span * 0.48, ty + bh * 0.76),
            (span * 0.22, ty + bh * 0.46),
            (0.0, ty + bh * 0.70),
            (-span * 0.22, ty + bh * 0.46),
            (-span * 0.48, ty + bh * 0.76),
            (-span * 0.66, ty + bh * 0.44),
            (-span * 1.00, ty + bh * 0.72),
            (-span * 0.72, ty + bh * 0.18),
            (-span * 0.34, ty - bh * 0.12),
        ]
        paths.append(_poly(b_pts, _st("#152E1E" if ti % 2 == 0 else "#1B3B26"), f"Bough_{ti}"))
        # Mid alpine blue-green foliage clusters
        for _ in range(int(3 + u * 5)):
            sx = float(rng.uniform(-span * 0.82, span * 0.82))
            sy = ty + abs(sx) * 0.18 + float(rng.uniform(-4, 10))
            paths.append(_puff_vp(sx, sy, float(rng.uniform(14, 24)), float(rng.uniform(8, 12)), _st("#2B5836", opacity=0.94), rng, "Tuft", lobes=5, bump=0.22))
        # Sunlit warm-emerald rim needle tufts (right / upper side)
        for _ in range(int(2 + u * 4)):
            sx = float(rng.uniform(-span * 0.15, span * 0.86))
            sy = ty + abs(sx) * 0.14 + float(rng.uniform(-9, 2))
            paths.append(_puff_vp(sx, sy, float(rng.uniform(10, 18)), float(rng.uniform(6, 9)), _st("#5D8E4A", opacity=0.92), rng, "RimTuft", lobes=5, bump=0.24))
    return _apply_sway(VectorLayer(name="🌲 Alpine Pine (Vector)", paths=paths), x, y, 0.7)


def build_vec_palm(name: str, seed: int, *, coconut: bool, x: float = 640.0, y: float = 520.0) -> VectorLayer:
    rng = np.random.default_rng(seed)
    paths: list[VectorPath] = [_ellipse_vp(0, 2, 52, 9.5, _st("#1A1410", opacity=0.26), "GroundShadow")]
    lean_x = 112.0 if coconut else -28.0
    tx_top, ty_top = lean_x, (-495.0 if coconut else -525.0)
    w_base = 24.0 if coconut else 28.0
    w_top = 9.0 if coconut else 11.5

    # Continuous graceful curved trunk silhouette + subtle ring scars (no gaps!)
    n_seg = 24
    left_pts: list[tuple[float, float]] = []
    right_pts: list[tuple[float, float]] = []
    lit_pts: list[tuple[float, float]] = []
    ring_segs: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for i in range(n_seg + 1):
        u = i / float(n_seg)
        cx = lean_x * (u ** 1.48)
        cy = ty_top * u
        hw = w_base * (1.0 - u) + w_top * u
        # Gentle flared base root swell
        if u < 0.14:
            hw += ((0.14 - u) / 0.14) ** 2 * 15.0
        left_pts.append((cx - hw, cy))
        right_pts.append((cx + hw, cy))
        lit_pts.append((cx + hw * 0.42, cy))
        if 1 <= i < n_seg:
            ring_segs.append(((cx - hw * 0.92, cy + 1.5), (cx + hw * 0.92, cy - 1.5)))

    trunk_fill = "#6D5640" if coconut else "#5B4A3C"
    trunk_dark = "#3B2D22" if coconut else "#332820"
    trunk_lit = "#A28864" if coconut else "#87725E"
    paths.append(_smooth(left_pts + list(reversed(right_pts)), _st(trunk_fill, trunk_dark, 0.9), "PalmTrunk", tension=0.14))
    paths.append(_smooth(lit_pts + list(reversed(right_pts)), _st(trunk_lit, opacity=0.72), "PalmTrunkLit", tension=0.14))
    for p_l, p_r in ring_segs:
        paths.append(_poly([p_l, p_r], _st(trunk_dark, trunk_dark, 1.8, fill_on=False, opacity=0.55), "Ring", closed=False))

    # Fruits tucked snugly under crown
    if coconut:
        for fx_o, fy_o in [(-14, 18), (-2, 24), (10, 17), (-8, 12), (6, 10), (14, 24)]:
            paths.append(_ellipse_vp(tx_top + fx_o, ty_top + fy_o, 8.8, 10.2, _st("#6F8A32", "#2C3B14", 0.9), "Coconut"))
            paths.append(_ellipse_vp(tx_top + fx_o + 2.4, ty_top + fy_o - 2.6, 2.6, 3.6, _st("#A8C456", opacity=0.80), "CocoHi"))
    else:
        for fx_o, fy_o in [(-18, 22), (-6, 28), (8, 26), (18, 20), (-11, 16), (4, 18)]:
            paths.append(_ellipse_vp(tx_top + fx_o, ty_top + fy_o, 9.8, 10.6, _st("#34242A", "#1A1216", 0.9), "PalmFruit"))
            paths.append(_ellipse_vp(tx_top + fx_o + 2.8, ty_top + fy_o - 2.8, 2.8, 3.2, _st("#6B4E58", opacity=0.72), "PalmFruitHi"))

    if coconut:
        # 13 lush gracefully drooping arched feather fronds
        frond_angles = [-198, -172, -148, -124, -100, -76, -52, -26, 2, -162, -112, -62, -14]
        for fi, deg in enumerate(frond_angles):
            is_back = fi >= 9
            base_ang = math.radians(deg + float(rng.uniform(-4, 4)))
            flen = float(rng.uniform(172, 224)) if not is_back else float(rng.uniform(145, 185))
            side_sign = 1.0 if math.cos(base_ang) >= -0.05 else -1.0
            steps = 12
            prev = (tx_top, ty_top)
            rib_pts = [prev]
            for si in range(1, steps + 1):
                u = si / float(steps)
                # Graceful downward arch along frond length
                ang = base_ang + 1.02 * (u ** 1.38) * side_sign
                seg = flen / steps
                nx = prev[0] + math.cos(ang) * seg
                ny = prev[1] + math.sin(ang) * seg
                rib_pts.append((nx, ny))
                leaf_len = 62.0 * math.sin(u * math.pi) + 12.0
                if si <= steps - 1:
                    # Underside dark leaflet + sunlit upper blade
                    for s_i in (-1, 1):
                        droop_ang = ang + s_i * 0.72
                        # Make leaflets sweep naturally downward under gravity
                        if math.sin(droop_ang) < 0.15:
                            droop_ang += 0.52 * (1.0 if math.cos(ang) >= 0 else -1.0)
                        c = "#214A1D" if (is_back or s_i < 0) else ("#7EB042" if si % 2 == 0 else "#46822E")
                        paths.append(_lance_leaf(nx, ny, droop_ang, leaf_len, 7.6, 24.0 * u + 8.0, _st(c, opacity=0.95), "Leaflet"))
                prev = (nx, ny)
            paths.append(_smooth(rib_pts, _st("#3F6A26", "#3F6A26", 4.6 if not is_back else 3.6, fill_on=False), "FrondRib", closed=False))
    else:
        # Iconic Cambodian Sugar Palm (ដើមត្នោត): cohesive fibrous crown + 21 lush fan fronds!
        paths.append(_puff_vp(tx_top, ty_top - 4.0, 26.0, 22.0, _st("#2C3B20", "#1A2412", 0.6), rng, "CrownHeart", lobes=6, bump=0.18))
        rings = [
            (9, 86.0, 16.0, "#193D1A", "#3D702A"),   # Outer lower draping fans
            (7, 56.0, -6.0, "#255222", "#5A8E34"),   # Mid full sunburst fans
            (5, 28.0, -22.0, "#386B2B", "#84B444"),  # Top sunlit upright crown fans
        ]
        for r_idx, (count, stalk_l, y_bias, c_dark, c_lit) in enumerate(rings):
            for fi in range(count):
                a_deg = (fi * (360.0 / count) + r_idx * 24.0) + float(rng.uniform(-6, 6))
                ang = math.radians(a_deg)
                sl = stalk_l * float(rng.uniform(0.86, 1.12))
                ex = tx_top + math.cos(ang) * sl
                ey = ty_top + math.sin(ang) * sl * 0.86 + y_bias * 0.35
                paths.append(_smooth([(tx_top, ty_top + 4.0), (ex, ey)], _st("#4A632C", "#4A632C", 5.2 - r_idx * 0.6, fill_on=False), "Petiole", closed=False))
                # Solid inner webbed fan disc so palm fan never looks skeletal
                fan_rays = 11
                pts_fan: list[tuple[float, float]] = [(ex, ey)]
                for ray in range(fan_rays):
                    ra = ang + math.radians(-62.0 + ray * (124.0 / (fan_rays - 1)))
                    rl = float(rng.uniform(62, 82)) if r_idx == 0 else (float(rng.uniform(54, 72)) if r_idx == 1 else float(rng.uniform(44, 58)))
                    # Outer jagged tip
                    pts_fan.append((ex + math.cos(ra) * rl, ey + math.sin(ra) * rl))
                    # Inner pleat notch
                    if ray < fan_rays - 1:
                        rna = ang + math.radians(-62.0 + (ray + 0.5) * (124.0 / (fan_rays - 1)))
                        rnl = rl * 0.62
                        pts_fan.append((ex + math.cos(rna) * rnl, ey + math.sin(rna) * rnl))
                paths.append(_poly(pts_fan, _st(c_dark, "#122B12", 0.5), f"Fan_{r_idx}_{fi}"))
                # Sunlit pleat ridge blades
                for ray in range(0, fan_rays, 2):
                    ra = ang + math.radians(-58.0 + ray * (116.0 / (fan_rays - 1)))
                    rl = 58.0 if r_idx == 0 else 50.0
                    paths.append(_lance_leaf(ex, ey, ra, rl, 7.5, 4.0 if math.sin(ra) > 0 else -2.0, _st(c_lit, opacity=0.90), "FanPleat"))
    return _apply_sway(VectorLayer(name=name, paths=paths), x, y, 1.1 if coconut else 0.9)


def build_vec_willow(x: float = 640.0, y: float = 520.0) -> VectorLayer:
    rng = np.random.default_rng(110)
    paths: list[VectorPath] = [_ellipse_vp(0, 2, 72, 11, _st("#1A1410", opacity=0.25), "GroundShadow")]
    tips: list[tuple[float, float, float]] = []
    _buttress_roots(paths, 42.0, "#2E241A", "#584632", "#846C4E", wide=1.18)
    _grow_branch_vec(paths, 0.0, 0.0, -math.pi * 0.5, 148.0, 42.0, 3, rng, "#2E241A", "#584632", "#846C4E", tips, spread=0.58, len_decay=0.76)

    # Full soft upper canopy dome over the branches (3-tone AO + sunlit rim!)
    for tx, ty, rad in tips:
        paths.append(_puff_vp(tx, ty - 4.0, rad * 0.94, rad * 0.56, _st("#23471E", opacity=0.95), rng, "DomeSh", lobes=7, bump=0.22))
    for tx, ty, rad in tips:
        paths.append(_puff_vp(tx + 2.0, ty - 14.0, rad * 0.80, rad * 0.48, _st("#467630", opacity=0.95), rng, "DomeMid", lobes=7, bump=0.24))
    for tx, ty, rad in tips:
        paths.append(_puff_vp(tx + 6.0, ty - 24.0, rad * 0.56, rad * 0.34, _st("#82AD4A", opacity=0.92), rng, "DomeLit", lobes=6, bump=0.25))

    # Graceful cascading curtain vines with paired slender drooping willow leaves (zero beads!)
    for tx, ty, rad in tips:
        for _ in range(9):
            vx = tx + float(rng.uniform(-rad * 0.88, rad * 0.88))
            vy = ty + float(rng.uniform(-rad * 0.32, rad * 0.20))
            vlen = float(rng.uniform(135, 285))
            sw = math.sin(vx * 0.035) * 14.0
            end_y = min(-4.0, vy + vlen)
            c = "#8FB452" if rng.random() < 0.34 else ("#3F6E2C" if rng.random() < 0.48 else "#5E8E3E")
            paths.append(_smooth(
                [(vx, vy), (vx + sw, vy + (end_y - vy) * 0.48), (vx + sw * 0.42, end_y)],
                _st(c, c, 2.2, fill_on=False, opacity=0.88),
                "Vine",
                closed=False,
            ))
            for k in (0.18, 0.36, 0.54, 0.72, 0.88):
                py = vy + (end_y - vy) * k
                px = vx + sw * math.sin(k * math.pi) * 0.75
                side = 1 if int(k * 10) % 2 == 0 else -1
                paths.append(_lance_leaf(px, py, math.radians(90 - side * 26), 19.0, 4.4, 5.0, _st(c, opacity=0.92), "WillowLeaf"))
    return _apply_sway(VectorLayer(name="🌿 Weeping Willow (Vector)", paths=paths), x, y, 1.0)


def build_vec_bamboo(x: float = 640.0, y: float = 520.0) -> VectorLayer:
    rng = np.random.default_rng(111)
    paths: list[VectorPath] = [_ellipse_vp(0, 2, 132, 11, _st("#161E12", opacity=0.26), "GroundShadow")]

    # (bx, height, base_width, lean, is_bg) — varied heights, never flat-cut!
    culms = [
        (-112, 425, 10.0, -34, True),
        (-28, 495, 11.0, 24, True),
        (58, 448, 10.5, -20, True),
        (126, 405, 9.5, 36, True),
        (-136, 465, 13.0, -48, False),
        (-74, 558, 15.0, -24, False),
        (-14, 595, 16.5, 16, False),
        (36, 530, 14.5, 32, False),
        (94, 572, 15.5, 42, False),
        (146, 482, 13.0, 56, False),
    ]
    for ci, (bx, ch, bw, lean, is_bg) in enumerate(culms):
        c_mid = "#396130" if is_bg else ("#508032" if ci % 2 == 0 else "#42702B")
        c_lit = "#5E8B46" if is_bg else "#9EC85E"
        c_node = "#233B1D" if is_bg else "#2A441C"
        c_leaf_d = "#2B5626" if is_bg else "#326B28"
        c_leaf_l = "#5A8D44" if is_bg else "#82B448"
        segs = 11
        for s in range(segs):
            u0, u1 = s / float(segs), (s + 1) / float(segs)
            x0, y0 = bx + lean * (u0 ** 1.38), -u0 * ch
            x1, y1 = bx + lean * (u1 ** 1.38), -u1 * ch
            # Natural smooth taper toward slender bamboo tip
            w0 = bw * (1.0 - u0 * 0.68)
            w1 = bw * (1.0 - u1 * 0.68)
            paths.append(_poly([(x0 - w0 * 0.5, y0), (x0 + w0 * 0.5, y0), (x1 + w1 * 0.5, y1), (x1 - w1 * 0.5, y1)], _st(c_mid), "Culm"))
            paths.append(_poly([(x0 + w0 * 0.14, y0), (x0 + w0 * 0.46, y0), (x1 + w1 * 0.46, y1), (x1 + w1 * 0.14, y1)], _st(c_lit, opacity=0.80), "CulmLit"))
            paths.append(_poly([(x1 - w1 * 0.68, y1 + 1.2), (x1 + w1 * 0.68, y1 + 1.2)], _st(c_node, c_node, max(1.6, w1 * 0.24), fill_on=False), "Node", closed=False))
            # Arched bamboo twigs + feathered lance-leaf sprays on upper nodes
            if s >= 3:
                n_sprays = 2 if s < 8 else 3
                for _ in range(n_sprays):
                    side = -1 if rng.random() < 0.5 else 1
                    tx_end = x1 + side * float(rng.uniform(18, 42))
                    ty_end = y1 - float(rng.uniform(8, 28))
                    paths.append(_poly([(x1, y1), (tx_end, ty_end)], _st(c_node, c_node, 1.3, fill_on=False, opacity=0.72), "Twig", closed=False))
                    for li in range(3 if not is_bg else 2):
                        la = math.radians(side * float(rng.uniform(12, 68)) + (165 if side < 0 else 0) + (li - 1) * 18)
                        ll = float(rng.uniform(34, 58)) * (0.85 if is_bg else 1.0)
                        lc = c_leaf_l if (li == 2 or rng.random() < 0.35) else c_leaf_d
                        paths.append(_lance_leaf(tx_end, ty_end, la, ll, 7.2, 12.0, _st(lc, opacity=0.92 if not is_bg else 0.78), "BambooLeaf"))
        # Soft crown plume at the very tip of each culm (never a flat cut post!)
        tx, ty = bx + lean, -ch
        for ti in range(4):
            ang = math.radians(-115 + ti * 38 + float(rng.uniform(-10, 10)))
            paths.append(_lance_leaf(tx, ty, ang, float(rng.uniform(38, 62)), 7.6, 14.0, _st(c_leaf_l if ti % 2 == 0 else c_leaf_d, opacity=0.94), "TopLeaf"))

    return _apply_sway(VectorLayer(name="🎋 Bamboo Grove (Vector)", paths=paths), x, y, 1.2)


def build_all_vector_tree_entries(cx: float, cy: float) -> list[tuple[str, str, str, callable]]:
    """Return `(key, label, thumb_filename, factory)` for all 11 pure VectorLayer trees."""
    return [
        ("cine_tree_banyan", "🌳 ដើមពោធិ៍/ជ្រៃ (Ancient Banyan Vector)", "tree_banyan.png",
         lambda: _build_broadleaf_vector("🌳 Ancient Banyan (Vector)", 101, ("#302218", "#563E2C", "#84664A"), ("#18341A", "#305C28", "#588A38", "#92B84E"), trunk_h=142, trunk_w=54, depth=4, spread=0.60, root_wide=1.28, flatten_y=0.35, leaf_rx=32.0, leaf_ry=20.0, aerial_roots=True, sway=0.8, x=cx, y=cy)),
        ("cine_tree_mango", "🌳 ដើមស្វាយ (Mango Tree Vector)", "tree_mango.png",
         lambda: _build_broadleaf_vector("🌳 Mango Tree (Vector)", 102, ("#342418", "#5C422C", "#8A6C4C"), ("#1A3E1C", "#34702A", "#609C38", "#9CC64C"), trunk_h=138, trunk_w=46, depth=4, spread=0.54, root_wide=1.08, leaf_rx=30.0, leaf_ry=21.0, fruits="#F2C230", sway=1.0, x=cx, y=cy)),
        ("cine_tree_oak", "🌳 ដើមឈើព្រៃធំ (Oak Tree Vector)", "tree_oak.png",
         lambda: _build_broadleaf_vector("🌳 Oak Tree (Vector)", 103, ("#2C2016", "#523C2A", "#7C6046"), ("#1E381C", "#3E682C", "#70943E", "#A8C256"), trunk_h=148, trunk_w=50, depth=4, spread=0.52, root_wide=1.18, leaf_rx=31.0, leaf_ry=21.0, sway=0.9, x=cx, y=cy)),
        ("cine_tree_sakura", "🌸 ដើមសាគូរ៉ា (Cherry Blossom Vector)", "tree_sakura.png",
         lambda: _build_broadleaf_vector("🌸 Cherry Blossom (Vector)", 104, ("#2C1E1E", "#4E3834", "#7A5C54"), ("#BA6B89", "#EDA1BC", "#FCD0DE", "#FFEEF3"), trunk_h=142, trunk_w=40, depth=4, spread=0.58, per_tip=4, leaf_rx=26.0, leaf_ry=19.0, falling_petals=True, sway=1.1, x=cx, y=cy)),
        ("cine_tree_maple", "🍁 ដើមម៉េផល (Autumn Maple Vector)", "tree_maple.png",
         lambda: _build_broadleaf_vector("🍁 Autumn Maple (Vector)", 105, ("#301E16", "#563A28", "#845C40"), ("#7E2416", "#C04A1C", "#EC8626", "#FCC644"), trunk_h=146, trunk_w=44, depth=4, spread=0.54, root_wide=1.10, leaf_rx=29.0, leaf_ry=20.0, falling_petals=True, sway=1.0, x=cx, y=cy)),
        ("cine_tree_acacia", "🌿 ដើមឆ័ត្រថ្ងៃលិច (Savanna Acacia Vector)", "tree_acacia.png",
         lambda: _build_broadleaf_vector("🌿 Savanna Acacia (Vector)", 106, ("#2C2016", "#4C3826", "#7E6242"), ("#2A3618", "#4E5C22", "#7C8A30", "#BABC4C"), trunk_h=150, trunk_w=36, depth=4, spread=0.62, len_decay=0.68, flatten_y=0.95, y_squash=0.38, leaf_rx=38.0, leaf_ry=12.0, sway=0.9, x=cx, y=cy)),
        ("cine_tree_pine", "🌲 ដើមស្រល់ (Alpine Pine Vector)", "tree_pine.png", lambda: build_vec_pine(cx, cy)),
        ("cine_tree_coconut", "🥥 ដើមដូងសមុទ្រ (Coconut Palm Vector)", "tree_coconut.png", lambda: build_vec_palm("🥥 Coconut Palm (Vector)", 108, coconut=True, x=cx, y=cy)),
        ("cine_tree_sugar_palm", "🌴 ដើមត្នោតខ្មែរពិត (Sugar Palm Vector)", "tree_sugar_palm.png", lambda: build_vec_palm("🌴 Sugar Palm (Vector)", 109, coconut=False, x=cx, y=cy)),
        ("cine_tree_willow", "🌿 ដើមស្លឹកយំមាត់ទឹក (Weeping Willow Vector)", "tree_willow.png", lambda: build_vec_willow(cx, cy)),
        ("cine_tree_bamboo", "🎋 គុម្ពឫស្សីក្រាស់ (Bamboo Grove Vector)", "tree_bamboo.png", lambda: build_vec_bamboo(cx, cy)),
    ]
