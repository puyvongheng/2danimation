from __future__ import annotations

import math
import random

from src.core.math.vec2 import Vec2
from src.core.model.shapes import VectorPath, VectorPoint
from src.core.model.types import ShapeStyle


def _perp_dist(pt: Vec2, a: Vec2, b: Vec2) -> float:
    dx, dy = b.x - a.x, b.y - a.y
    len_sq = dx * dx + dy * dy
    if len_sq <= 1e-9:
        return pt.distance_to(a)
    t = max(0.0, min(1.0, ((pt.x - a.x) * dx + (pt.y - a.y) * dy) / len_sq))
    proj = Vec2(a.x + t * dx, a.y + t * dy)
    return pt.distance_to(proj)


def simplify_points_rdp(points: list[VectorPoint], tolerance: float) -> list[VectorPoint]:
    """Simplify a sequence of VectorPoints using Ramer-Douglas-Peucker."""
    if len(points) <= 2 or tolerance <= 0.0:
        return list(points)
    max_d = -1.0
    max_idx = 0
    a = points[0].pos
    b = points[-1].pos
    for i in range(1, len(points) - 1):
        d = _perp_dist(points[i].pos, a, b)
        if d > max_d:
            max_d = d
            max_idx = i
    if max_d > tolerance:
        left = simplify_points_rdp(points[: max_idx + 1], tolerance)
        right = simplify_points_rdp(points[max_idx:], tolerance)
        return left[:-1] + right
    return [points[0], points[-1]]


def get_point_curvature(path: VectorPath, idx: int) -> float:
    """Estimate current normalized curvature factor (0.0 = peak, ~1.0 = smooth) at point `idx`."""
    n = len(path.points)
    if n < 2 or not (0 <= idx < n):
        return 0.0
    pt = path.points[idx]
    if pt.handle_in is None and pt.handle_out is None:
        return 0.0
    prev_idx = (idx - 1) % n if path.closed else max(0, idx - 1)
    next_idx = (idx + 1) % n if path.closed else min(n - 1, idx + 1)
    p_prev = path.points[prev_idx].pos
    p_next = path.points[next_idx].pos
    ratios: list[float] = []
    d_prev = pt.pos.distance_to(p_prev) * 0.35
    d_next = pt.pos.distance_to(p_next) * 0.35
    if pt.handle_in is not None and d_prev > 1e-5:
        ratios.append(pt.pos.distance_to(pt.handle_in) / d_prev)
    if pt.handle_out is not None and d_next > 1e-5:
        ratios.append(pt.pos.distance_to(pt.handle_out) / d_next)
    if not ratios:
        return 0.0
    return max(0.0, min(1.5, sum(ratios) / len(ratios)))


def set_point_curvature(path: VectorPath, idx: int, smooth_factor: float) -> None:
    """Adjust Bezier handles at point `idx` (`0.0` = sharp peak, `>0` = smooth curve)."""
    n = len(path.points)
    if n < 2 or not (0 <= idx < n):
        return
    pt = path.points[idx]
    if smooth_factor <= 0.02:
        pt.handle_in = None
        pt.handle_out = None
        return
    prev_idx = (idx - 1) % n if path.closed else max(0, idx - 1)
    next_idx = (idx + 1) % n if path.closed else min(n - 1, idx + 1)
    p_prev = path.points[prev_idx].pos
    p_next = path.points[next_idx].pos
    tangent = p_next - p_prev
    t_len = tangent.length()
    if t_len <= 1e-5:
        return
    tx, ty = tangent.x / t_len, tangent.y / t_len
    d_in = pt.pos.distance_to(p_prev) * 0.35 * min(1.5, smooth_factor)
    d_out = pt.pos.distance_to(p_next) * 0.35 * min(1.5, smooth_factor)
    pt.handle_in = Vec2(pt.pos.x - tx * d_in, pt.pos.y - ty * d_in) if (path.closed or idx > 0) else None
    pt.handle_out = Vec2(pt.pos.x + tx * d_out, pt.pos.y + ty * d_out) if (path.closed or idx < n - 1) else None


def make_blob_contour(
    stroke_pts: list[Vec2],
    radius: float,
    style: ShapeStyle,
    name: str = "Blob",
) -> VectorPath:
    """Build a closed filled outline polygon around a freehand stroke (Moho Blob Brush)."""
    if len(stroke_pts) < 2:
        c = stroke_pts[0] if stroke_pts else Vec2()
        from src.core.model.shapes import make_ellipse_path

        st = ShapeStyle(**vars(style))
        st.fill_enabled = True
        st.stroke_enabled = False
        return make_ellipse_path(c.x, c.y, radius, radius, st, name=name)

    left_pts: list[Vec2] = []
    right_pts: list[Vec2] = []
    n = len(stroke_pts)
    for i, p in enumerate(stroke_pts):
        p_prev = stroke_pts[max(0, i - 1)]
        p_next = stroke_pts[min(n - 1, i + 1)]
        tang = p_next - p_prev
        t_len = tang.length()
        if t_len <= 1e-5:
            nx, ny = 0.0, -1.0
        else:
            nx, ny = -tang.y / t_len, tang.x / t_len
        left_pts.append(Vec2(p.x + nx * radius, p.y + ny * radius))
        right_pts.append(Vec2(p.x - nx * radius, p.y - ny * radius))

    # Rounded end caps
    start_tang = stroke_pts[1] - stroke_pts[0]
    s_ang = math.atan2(start_tang.y, start_tang.x)
    start_cap = [
        Vec2(
            stroke_pts[0].x + math.cos(s_ang + math.pi / 2 + a) * radius,
            stroke_pts[0].y + math.sin(s_ang + math.pi / 2 + a) * radius,
        )
        for a in (math.pi * 0.25, math.pi * 0.5, math.pi * 0.75)
    ]
    end_tang = stroke_pts[-1] - stroke_pts[-2]
    e_ang = math.atan2(end_tang.y, end_tang.x)
    end_cap = [
        Vec2(
            stroke_pts[-1].x + math.cos(e_ang - math.pi / 2 + a) * radius,
            stroke_pts[-1].y + math.sin(e_ang - math.pi / 2 + a) * radius,
        )
        for a in (math.pi * 0.25, math.pi * 0.5, math.pi * 0.75)
    ]
    contour = left_pts + end_cap + list(reversed(right_pts)) + start_cap
    st = ShapeStyle(**vars(style))
    st.fill_enabled = True
    st.stroke_enabled = False
    vpts = [VectorPoint(p) for p in contour]
    vpts = simplify_points_rdp(vpts, max(1.0, radius * 0.12))
    path = VectorPath(name=name, points=vpts, closed=True, style=st)
    for i in range(len(path.points)):
        set_point_curvature(path, i, 0.75)
    return path


def apply_noise_to_path(path: VectorPath, amplitude: float, seed: int | None = None) -> None:
    """Jitter vector points and handles to create a hand-drawn / noisy outline."""
    rng = random.Random(seed)
    for pt in path.points:
        dx = rng.uniform(-amplitude, amplitude)
        dy = rng.uniform(-amplitude, amplitude)
        pt.pos = Vec2(pt.pos.x + dx, pt.pos.y + dy)
        if pt.handle_in is not None:
            pt.handle_in = Vec2(pt.handle_in.x + dx, pt.handle_in.y + dy)
        if pt.handle_out is not None:
            pt.handle_out = Vec2(pt.handle_out.x + dx, pt.handle_out.y + dy)


def warp_vec2(
    pt: Vec2,
    cx: float,
    cy: float,
    half_w: float,
    half_h: float,
    mode: str,
    dx: float,
    dy: float,
) -> Vec2:
    """Apply Shear, Bend, or Perspective warp to a point relative to selection bounds."""
    rx = pt.x - cx
    ry = pt.y - cy
    hw = max(10.0, half_w)
    hh = max(10.0, half_h)
    nx = rx / hw
    ny = ry / hh
    if mode == "shear":
        return Vec2(pt.x + ny * dx, pt.y + nx * dy)
    if mode == "bend":
        bend_y = -dy * (nx * nx) * 0.8
        bend_x = dx * (ny * ny) * 0.8
        return Vec2(pt.x + bend_x, pt.y + bend_y)
    if mode == "perspective":
        scale_x = max(0.2, 1.0 + ny * (dx / (hw * 2.0)))
        scale_y = max(0.2, 1.0 + nx * (dy / (hh * 2.0)))
        return Vec2(cx + rx * scale_x, cy + ry * scale_y)
    return pt


def offset_vector_path(vpath: VectorPath, offset_px: float) -> VectorPath:
    """Create a uniformly expanded (+offset_px) or shrunk (-offset_px) copy of a VectorPath (Sticker Outline)."""
    import copy as _cp
    import uuid as _uuid

    out = _cp.deepcopy(vpath)
    out.id = _uuid.uuid4().hex[:8]
    pts = out.points
    n = len(pts)
    if n < 2 or abs(offset_px) < 1e-4:
        return out

    # Shoelace signed area to orient outward normals consistently
    area2 = 0.0
    for i in range(n):
        j = (i + 1) % n
        area2 += pts[i].pos.x * pts[j].pos.y - pts[j].pos.x * pts[i].pos.y
    sign = 1.0 if area2 >= 0.0 else -1.0

    deltas: list[Vec2] = []
    for i in range(n):
        p_prev = pts[(i - 1) % n].pos
        p_curr = pts[i].pos
        p_next = pts[(i + 1) % n].pos
        e1 = p_curr - p_prev
        e2 = p_next - p_curr
        l1, l2 = e1.length(), e2.length()
        if l1 < 1e-6 and l2 < 1e-6:
            deltas.append(Vec2(0.0, 0.0))
            continue
        n1 = Vec2(sign * e1.y / l1, -sign * e1.x / l1) if l1 >= 1e-6 else Vec2(0.0, 0.0)
        n2 = Vec2(sign * e2.y / l2, -sign * e2.x / l2) if l2 >= 1e-6 else Vec2(0.0, 0.0)
        if not out.closed:
            if i == 0:
                n1 = n2
            elif i == n - 1:
                n2 = n1
        bis = n1 + n2
        bl = bis.length()
        if bl < 1e-6:
            n_dir = n1 if l1 >= 1e-6 else n2
            miter = 1.0
        else:
            n_dir = bis * (1.0 / bl)
            dot = max(0.35, n_dir.x * n2.x + n_dir.y * n2.y) if l2 >= 1e-6 else 1.0
            miter = min(2.5, 1.0 / dot)
        deltas.append(n_dir * (offset_px * miter))

    for i, vp in enumerate(pts):
        d = deltas[i]
        vp.pos = vp.pos + d
        if vp.handle_in is not None:
            vp.handle_in = vp.handle_in + d
        if vp.handle_out is not None:
            vp.handle_out = vp.handle_out + d
    return out
