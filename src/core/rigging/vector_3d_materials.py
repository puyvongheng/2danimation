"""Illustrator-style 3D & Materials geometry builders (Extrude & Bevel, Revolve, Inflate, Twist, Taper).

Pure Python + NumPy (zero PySide6 imports).
"""
from __future__ import annotations

import math
from typing import Sequence

import numpy as np


def _point_in_poly(px: float, py: float, poly: Sequence[tuple[float, float]]) -> bool:
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / ((yj - yi) if abs(yj - yi) > 1e-9 else 1e-9) + xi):
            inside = not inside
        j = i
    return inside


def _dist_to_poly_edges(px: float, py: float, poly: Sequence[tuple[float, float]]) -> float:
    best = 1e9
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        abx, aby = bx - ax, by - ay
        denom = abx * abx + aby * aby
        if denom < 1e-9:
            d = math.hypot(px - ax, py - ay)
        else:
            t = max(0.0, min(1.0, ((px - ax) * abx + (py - ay) * aby) / denom))
            d = math.hypot(px - (ax + t * abx), py - (ay + t * aby))
        if d < best:
            best = d
    return best


def _triangulate_polygon(pts: Sequence[tuple[float, float]]) -> list[tuple[int, int, int]]:
    """Simple ear-clipping triangulation for arbitrary 2D simple polygons."""
    n = len(pts)
    if n < 3:
        return []
    # Ensure CCW winding for ear clipping
    area2 = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    indices = list(range(n)) if area2 >= 0.0 else list(reversed(range(n)))

    def _cross(o: int, a: int, b: int) -> float:
        return (pts[a][0] - pts[o][0]) * (pts[b][1] - pts[o][1]) - (pts[a][1] - pts[o][1]) * (pts[b][0] - pts[o][0])

    def _in_tri(p_idx: int, a_idx: int, b_idx: int, c_idx: int) -> bool:
        px, py = pts[p_idx]
        ax, ay = pts[a_idx]
        bx, by = pts[b_idx]
        cx, cy = pts[c_idx]
        c1 = (bx - ax) * (py - ay) - (by - ay) * (px - ax)
        c2 = (cx - bx) * (py - by) - (cy - by) * (px - bx)
        c3 = (ax - cx) * (py - cy) - (ay - cy) * (px - cx)
        return c1 >= -1e-6 and c2 >= -1e-6 and c3 >= -1e-6

    tris: list[tuple[int, int, int]] = []
    guard = 0
    while len(indices) > 3 and guard < n * n + 10:
        guard += 1
        ear_found = False
        m = len(indices)
        for i in range(m):
            i0 = indices[(i - 1) % m]
            i1 = indices[i]
            i2 = indices[(i + 1) % m]
            if _cross(i0, i1, i2) <= 1e-7:
                continue
            if any(_in_tri(other, i0, i1, i2) for other in indices if other not in (i0, i1, i2)):
                continue
            tris.append((i0, i1, i2))
            indices.pop(i)
            ear_found = True
            break
        if not ear_found:
            break
    if len(indices) == 3:
        tris.append((indices[0], indices[1], indices[2]))
    elif len(indices) > 3:
        # Fallback fan
        for i in range(1, len(indices) - 1):
            tris.append((indices[0], indices[i], indices[i + 1]))
    return tris


def _apply_twist_taper(
    x: float,
    y: float,
    t_norm: float,
    twist_deg: float,
    taper: float,
) -> tuple[float, float]:
    """Apply progressive Twist (deg) and Taper (-0.8..0.8) along normalized axis t_norm in [0, 1]."""
    sc = max(0.12, 1.0 + taper * (t_norm - 0.5) * 2.0)
    ang = math.radians(twist_deg * (t_norm - 0.5))
    ca, sa = math.cos(ang), math.sin(ang)
    xs, ys = x * sc, y * sc
    return xs * ca - ys * sa, xs * sa + ys * ca


def build_extrude_bevel_mesh(
    pts: Sequence[tuple[float, float]],
    depth_px: float = 80.0,
    bevel_size: float = 10.0,
    bevel_steps: int = 3,
    bevel_shape: str = "round",
    twist_deg: float = 0.0,
    taper: float = 0.0,
    color: str = "#38BDF8",
) -> tuple[list[tuple[float, float, float]], list[list[int]], list[str]]:
    """Extrude a 2D polygon into a 3D mesh with Bevel, Twist, and Taper."""
    if len(pts) < 3:
        return [], [], []
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    cx = (min(xs) + max(xs)) * 0.5
    cy = (min(ys) + max(ys)) * 0.5
    local_pts = [(p[0] - cx, p[1] - cy) for p in pts]
    n = len(local_pts)
    tris = _triangulate_polygon(local_pts)
    if not tris:
        return [], [], []

    depth = max(4.0, float(depth_px))
    half_d = depth * 0.5
    max_r = max(8.0, min(max(xs) - min(xs), max(ys) - min(ys)) * 0.35)
    bev = max(0.0, min(max_r, float(bevel_size), half_d * 0.45))
    b_steps = max(1, int(bevel_steps)) if bev > 0.5 else 0
    mid_steps = 8 if (abs(twist_deg) > 1.0 or abs(taper) > 0.02) else 1

    # Build Z slices: (z, inset_px)
    slices: list[tuple[float, float]] = []
    if b_steps > 0:
        for i in range(b_steps + 1):
            u = i / b_steps  # 0 at front cap -> 1 at full width
            if bevel_shape == "chamfer":
                inset = bev * (1.0 - u)
            else:
                inset = bev * (1.0 - math.sin(u * math.pi * 0.5))
            z = half_d - bev * (1.0 - math.cos(u * math.pi * 0.5)) if bevel_shape == "round" else half_d - bev * u
            slices.append((z, inset))
        z_top_body = slices[-1][0]
        z_bot_body = -z_top_body
        for j in range(1, mid_steps):
            t_m = j / mid_steps
            slices.append((z_top_body + (z_bot_body - z_top_body) * t_m, 0.0))
        for i in range(b_steps, -1, -1):
            u = i / b_steps
            if bevel_shape == "chamfer":
                inset = bev * (1.0 - u)
            else:
                inset = bev * (1.0 - math.sin(u * math.pi * 0.5))
            z = -(half_d - bev * (1.0 - math.cos(u * math.pi * 0.5))) if bevel_shape == "round" else -(half_d - bev * u)
            slices.append((z, inset))
    else:
        for j in range(mid_steps + 1):
            t_m = j / mid_steps
            slices.append((half_d - depth * t_m, 0.0))

    verts: list[tuple[float, float, float]] = []
    faces: list[list[int]] = []
    fcols: list[str] = []
    num_slices = len(slices)

    for s_idx, (z_val, inset) in enumerate(slices):
        t_norm = s_idx / max(1, num_slices - 1)
        for px, py in local_pts:
            plen = math.hypot(px, py)
            if plen > 1e-6 and inset > 0.0:
                scale_in = max(0.25, (plen - inset) / plen)
                ix, iy = px * scale_in, py * scale_in
            else:
                ix, iy = px, py
            tx, ty = _apply_twist_taper(ix, iy, t_norm, twist_deg, taper)
            verts.append((tx, ty, z_val))

    # Front cap (slice 0)
    for a, b, c in tris:
        faces.append([a, b, c])
        fcols.append(color)
    # Back cap (last slice)
    off_last = (num_slices - 1) * n
    for a, b, c in tris:
        faces.append([off_last + c, off_last + b, off_last + a])
        fcols.append(color)
    # Side quads
    for s_idx in range(num_slices - 1):
        o0 = s_idx * n
        o1 = (s_idx + 1) * n
        for i in range(n):
            ni = (i + 1) % n
            faces.append([o0 + i, o1 + i, o1 + ni, o0 + ni])
            fcols.append(color)

    return verts, faces, fcols


def build_revolve_mesh(
    pts: Sequence[tuple[float, float]],
    angle_deg: float = 360.0,
    segments: int = 28,
    axis_side: str = "left",
    twist_deg: float = 0.0,
    taper: float = 0.0,
    color: str = "#38BDF8",
) -> tuple[list[tuple[float, float, float]], list[list[int]], list[str]]:
    """Revolve a 2D vector profile around a vertical axis (0..360 deg) into a 3D mesh."""
    if len(pts) < 2:
        return [], [], []
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    if axis_side == "right":
        axis_x = max(xs)
    elif axis_side == "center":
        axis_x = (min(xs) + max(xs)) * 0.5
    else:
        axis_x = min(xs)
    cy = (min(ys) + max(ys)) * 0.5
    h_span = max(1.0, max(ys) - min(ys))

    prof = [(p[0] - axis_x, p[1] - cy) for p in pts]
    n_p = len(prof)
    segs = max(8, min(64, int(segments)))
    ang_total = math.radians(max(15.0, min(360.0, float(angle_deg))))
    full_360 = ang_total >= math.radians(359.5)
    ring_count = segs if full_360 else (segs + 1)

    verts: list[tuple[float, float, float]] = []
    faces: list[list[int]] = []
    fcols: list[str] = []

    for r_i in range(ring_count):
        theta = (2.0 * math.pi * r_i / segs) if full_360 else (ang_total * r_i / segs)
        ct, st = math.cos(theta), math.sin(theta)
        for p_i, (rx, ry) in enumerate(prof):
            t_y = (ry + h_span * 0.5) / h_span
            sc = max(0.15, 1.0 + taper * (t_y - 0.5) * 2.0)
            tw = math.radians(twist_deg * (t_y - 0.5))
            r_eff = rx * sc
            vx = r_eff * math.cos(theta + tw)
            vz = r_eff * math.sin(theta + tw)
            verts.append((vx, ry, vz))

    for r_i in range(segs):
        r_next = ((r_i + 1) % segs) if full_360 else (r_i + 1)
        o0 = r_i * n_p
        o1 = r_next * n_p
        for p_i in range(n_p - 1):
            faces.append([o0 + p_i, o1 + p_i, o1 + p_i + 1, o0 + p_i + 1])
            fcols.append(color)

    if not full_360 and n_p >= 3:
        tris = _triangulate_polygon(prof)
        for a, b, c in tris:
            faces.append([a, b, c])
            fcols.append(color)
        o_end = (ring_count - 1) * n_p
        for a, b, c in tris:
            faces.append([o_end + c, o_end + b, o_end + a])
            fcols.append(color)

    return verts, faces, fcols


def build_inflate_mesh(
    pts: Sequence[tuple[float, float]],
    depth_px: float = 55.0,
    both_sides: bool = True,
    twist_deg: float = 0.0,
    taper: float = 0.0,
    color: str = "#38BDF8",
) -> tuple[list[tuple[float, float, float]], list[list[int]], list[str]]:
    """Inflate a 2D closed polygon into a puffy 3D pillow/balloon mesh."""
    if len(pts) < 3:
        return [], [], []
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    cx = (min_x + max_x) * 0.5
    cy = (min_y + max_y) * 0.5
    local_pts = [(p[0] - cx, p[1] - cy) for p in pts]
    w_span = max(8.0, max_x - min_x)
    h_span = max(8.0, max_y - min_y)
    depth = max(6.0, float(depth_px))

    # Build concentric rings from boundary (t=0) toward interior centroid (t=1)
    n = len(local_pts)
    rings = 6
    max_edge_d = max(
        1.0,
        _dist_to_poly_edges(0.0, 0.0, local_pts) if _point_in_poly(0.0, 0.0, local_pts) else min(w_span, h_span) * 0.35,
    )

    verts: list[tuple[float, float, float]] = []
    faces: list[list[int]] = []
    fcols: list[str] = []

    def _build_dome(sign: float) -> int:
        base_idx = len(verts)
        for r_i in range(rings):
            u = r_i / rings  # 0 at rim, <1 near center
            shrink = 1.0 - u
            for px, py in local_pts:
                ix, iy = px * shrink, py * shrink
                d_edge = _dist_to_poly_edges(ix, iy, local_pts)
                d_norm = max(0.0, min(1.0, d_edge / max_edge_d))
                z_val = sign * depth * math.sin(d_norm * math.pi * 0.5)
                tx, ty = _apply_twist_taper(ix, iy, 0.5 + 0.5 * sign * (1.0 - u), twist_deg, taper)
                verts.append((tx, ty, z_val))
        # Center apex vertex
        apex_idx = len(verts)
        apex_x, apex_y = _apply_twist_taper(0.0, 0.0, 0.5 + 0.5 * sign, twist_deg, taper)
        verts.append((apex_x, apex_y, sign * depth))

        for r_i in range(rings - 1):
            o0 = base_idx + r_i * n
            o1 = base_idx + (r_i + 1) * n
            for i in range(n):
                ni = (i + 1) % n
                if sign > 0:
                    faces.append([o0 + i, o0 + ni, o1 + ni, o1 + i])
                else:
                    faces.append([o0 + i, o1 + i, o1 + ni, o0 + ni])
                fcols.append(color)
        o_last = base_idx + (rings - 1) * n
        for i in range(n):
            ni = (i + 1) % n
            if sign > 0:
                faces.append([o_last + i, o_last + ni, apex_idx])
            else:
                faces.append([o_last + ni, o_last + i, apex_idx])
            fcols.append(color)
        return base_idx

    _build_dome(1.0)
    if both_sides:
        _build_dome(-1.0)
    else:
        tris = _triangulate_polygon(local_pts)
        for a, b, c in tris:
            faces.append([c, b, a])
            fcols.append(color)

    return verts, faces, fcols
