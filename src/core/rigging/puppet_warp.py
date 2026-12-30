"""Pure-Python/NumPy Photoshop-style Puppet Warp mesh generator and Moving Least Squares (MLS) solver."""

from __future__ import annotations

import heapq
import math
from pathlib import Path

import numpy as np

from src.core.interpolation.evaluator import evaluate_layer_transform, evaluate_track
from src.core.math.vec2 import Vec2, normalize_angle_deg
from src.core.model.layers import BoneLayer, ImageLayer, Layer, PuppetMesh, PuppetPin, VectorLayer
from src.core.model.shapes import VectorPath, VectorPoint
from src.core.model.types import ShapeStyle
from src.core.rigging.solver import (
    BoneWorldPose,
    _point_to_segment_distance,
    auto_bind_vector_layer_to_bones,
    deform_point_with_bones,
    solve_bone_layer_poses,
)

_DENSITY_PARAMS: dict[str, tuple[int, float]] = {
    "fewer": (6, 0.16),
    "normal": (10, 0.10),
    "more": (15, 0.065),
}


def _build_staggered_grid_trimesh(
    x0: float,
    y0: float,
    w: float,
    h: float,
    cols: int,
    rows: int,
) -> tuple[list[tuple[float, float]], list[tuple[int, int, int]]]:
    """Build a triangulated staggered mesh covering [x0, x0+w] x [y0, y0+h]."""
    cols = max(2, cols)
    rows = max(2, rows)
    pts: list[tuple[float, float]] = []
    for r in range(rows + 1):
        v = y0 + h * (r / float(rows))
        for c in range(cols + 1):
            u = x0 + w * (c / float(cols))
            pts.append((float(u), float(v)))

    # Add cell centers for isotropic 4-triangle quads (avoids diagonal bias on bends)
    center_start = len(pts)
    for r in range(rows):
        cy = y0 + h * ((r + 0.5) / float(rows))
        for c in range(cols):
            cx = x0 + w * ((c + 0.5) / float(cols))
            pts.append((float(cx), float(cy)))

    tris: list[tuple[int, int, int]] = []
    stride = cols + 1
    for r in range(rows):
        for c in range(cols):
            i00 = r * stride + c
            i10 = i00 + 1
            i01 = i00 + stride
            i11 = i01 + 1
            ic = center_start + r * cols + c
            tris.append((i00, i10, ic))
            tris.append((i10, i11, ic))
            tris.append((i11, i01, ic))
            tris.append((i01, i00, ic))
    return pts, tris


def _try_build_image_silhouette_mesh(
    image_path: str,
    target_w: float,
    target_h: float,
    density: str,
    expansion: float,
    crop_rect: tuple[float, float, float, float] | None = None,
) -> tuple[list[tuple[float, float]], list[tuple[int, int, int]]] | None:
    """Build a dilated alpha-silhouette Delaunay TriMesh matching Photoshop Puppet Warp."""
    p = Path(image_path)
    if not p.exists():
        return None
    try:
        import cv2
        from PIL import Image
        from scipy.spatial import Delaunay
    except ImportError:
        return None

    with Image.open(p) as im:
        rgba = np.asarray(im.convert("RGBA"), dtype=np.uint8)
    orig_h, orig_w = rgba.shape[:2]
    if orig_h < 4 or orig_w < 4:
        return None
    alpha = rgba[..., 3]
    if not (np.any(alpha <= 12) and np.any(alpha > 12)):
        return None

    divs, edge_frac = _DENSITY_PARAMS.get(density, _DENSITY_PARAMS["normal"])
    max_dim = max(orig_w, orig_h)
    work_scale = min(1.0, 420.0 / float(max_dim))
    if work_scale < 1.0:
        mw = max(8, int(round(orig_w * work_scale)))
        mh = max(8, int(round(orig_h * work_scale)))
        alpha_work = cv2.resize(alpha, (mw, mh), interpolation=cv2.INTER_AREA)
    else:
        mw, mh = orig_w, orig_h
        alpha_work = alpha

    mask = (alpha_work > 12).astype(np.uint8) * 255
    px_per_stage_x = float(mw) / max(1.0, float(target_w))
    px_per_stage_y = float(mh) / max(1.0, float(target_h))
    exp_px = max(1, int(round(max(0.0, expansion) * 0.5 * (px_per_stage_x + px_per_stage_y))))
    pad = exp_px + 4
    padded = cv2.copyMakeBorder(mask, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
    ksize = exp_px * 2 + 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ksize, ksize))
    dilated = cv2.dilate(padded, kernel, iterations=1)

    contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None

    kept_contours = [c for c in contours if cv2.contourArea(c) >= 16.0]
    if not kept_contours:
        return None

    max_edge = max(8.0, min(mw, mh) * edge_frac)
    pts_2d: list[tuple[float, float]] = []
    cnt_polys: list[np.ndarray] = []
    bx0, by0 = float("inf"), float("inf")
    bx1, by1 = float("-inf"), float("-inf")

    for cnt in kept_contours:
        perim = cv2.arcLength(cnt, True)
        eps = max(1.2, 0.0045 * perim)
        approx = cv2.approxPolyDP(cnt, eps, True).reshape(-1, 2)
        if len(approx) < 5:
            continue
        poly_shifted = approx.astype(np.float32) - float(pad)
        cnt_polys.append(poly_shifted)
        n_b = len(poly_shifted)
        for i in range(n_b):
            x0, y0 = float(poly_shifted[i][0]), float(poly_shifted[i][1])
            x1, y1 = float(poly_shifted[(i + 1) % n_b][0]), float(poly_shifted[(i + 1) % n_b][1])
            pts_2d.append((x0, y0))
            bx0, by0 = min(bx0, x0), min(by0, y0)
            bx1, by1 = max(bx1, x0), max(by1, y0)
            d = float(math.hypot(x1 - x0, y1 - y0))
            if d > max_edge:
                steps = int(math.ceil(d / max_edge))
                for s in range(1, steps):
                    t = s / float(steps)
                    pts_2d.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))

    if not cnt_polys or len(pts_2d) < 5:
        return None

    bw = max(1.0, bx1 - bx0)
    bh = max(1.0, by1 - by0)
    rows_int = max(3, int(round(divs * bh / max(1.0, bw))))
    cols_int = max(3, divs)
    step_x = bw / float(cols_int + 1)
    step_y = bh / float(rows_int + 1)
    min_clear = max(3.0, min(step_x, step_y) * 0.42)

    for r in range(1, rows_int + 1):
        gy = by0 + step_y * r
        x_off = (0.5 * step_x) if (r % 2 == 1) else 0.0
        for c in range(1, cols_int + 1):
            gx = bx0 + step_x * c + x_off
            if gx >= bx1 - 1.0:
                continue
            inside = any(cv2.pointPolygonTest(poly, (float(gx), float(gy)), True) >= min_clear for poly in cnt_polys)
            if inside:
                pts_2d.append((float(gx), float(gy)))

    arr_pts = np.asarray(pts_2d, dtype=np.float64)
    if len(arr_pts) < 3:
        return None
    tri = Delaunay(arr_pts)
    kept_tris: list[tuple[int, int, int]] = []
    for a, b, c in tri.simplices:
        cx = float((arr_pts[a, 0] + arr_pts[b, 0] + arr_pts[c, 0]) / 3.0)
        cy = float((arr_pts[a, 1] + arr_pts[b, 1] + arr_pts[c, 1]) / 3.0)
        if any(cv2.pointPolygonTest(poly, (cx, cy), False) >= 0.0 for poly in cnt_polys):
            kept_tris.append((int(a), int(b), int(c)))

    if not kept_tris:
        return None

    sx = float(target_w) / float(mw)
    sy = float(target_h) / float(mh)
    rest_pts = [(float(px * sx), float(py * sy)) for px, py in pts_2d]
    return rest_pts, kept_tris


def build_puppet_mesh_for_layer(
    layer: Layer,
    *,
    density: str = "normal",
    expansion: float = 4.0,
    mode: str = "normal",
    show_mesh: bool = True,
    preserve_pins: list[PuppetPin] | None = None,
) -> PuppetMesh:
    """Create or rebuild a Photoshop-style PuppetMesh tailored to *layer*."""
    divs, _ = _DENSITY_PARAMS.get(density, _DENSITY_PARAMS["normal"])
    exp = max(0.0, min(40.0, float(expansion)))

    pts: list[tuple[float, float]] = []
    tris: list[tuple[int, int, int]] = []

    if isinstance(layer, ImageLayer):
        w = float(layer.width if layer.width > 0 else 400.0)
        h = float(layer.height if layer.height > 0 else 400.0)
        if layer.image_path:
            sil = _try_build_image_silhouette_mesh(
                layer.image_path, w, h, density, exp, getattr(layer, "crop_rect", None)
            )
            if sil is not None:
                pts, tris = sil
        if not tris:
            rows = max(3, int(round(divs * h / max(1.0, w))))
            pts, tris = _build_staggered_grid_trimesh(-exp, -exp, w + 2.0 * exp, h + 2.0 * exp, divs, rows)
    elif isinstance(layer, VectorLayer):
        xs: list[float] = []
        ys: list[float] = []
        for vp in layer.paths:
            for pt in vp.points:
                xs.append(float(pt.pos.x))
                ys.append(float(pt.pos.y))
                if pt.handle_in is not None:
                    xs.append(float(pt.handle_in.x))
                    ys.append(float(pt.handle_in.y))
                if pt.handle_out is not None:
                    xs.append(float(pt.handle_out.x))
                    ys.append(float(pt.handle_out.y))
        if xs and ys:
            pad_v = exp + 10.0
            x0, y0 = min(xs) - pad_v, min(ys) - pad_v
            w = max(40.0, max(xs) - min(xs) + 2.0 * pad_v)
            h = max(40.0, max(ys) - min(ys) + 2.0 * pad_v)
        else:
            x0, y0, w, h = 0.0, 0.0, 400.0, 400.0
        rows = max(3, int(round(divs * h / max(1.0, w))))
        pts, tris = _build_staggered_grid_trimesh(x0, y0, w, h, divs, rows)
    else:
        pts, tris = _build_staggered_grid_trimesh(0.0, 0.0, 320.0, 320.0, divs, divs)

    pins = [
        PuppetPin(
            id=p.id,
            rest_x=float(p.rest_x),
            rest_y=float(p.rest_y),
            x=float(p.x),
            y=float(p.y),
            rotation=float(p.rotation),
            depth=float(p.depth),
        )
        for p in (preserve_pins or [])
    ]
    return PuppetMesh(
        enabled=True,
        mode=mode,
        density=density,
        expansion=exp,
        show_mesh=show_mesh,
        rest_points=pts,
        triangles=tris,
        pins=pins,
    )


def _layer_local_to_bone_space(pt: Vec2, layer: Layer, frame: float) -> Vec2:
    """Convert layer-local coordinate into enclosing BoneLayer coordinate space."""
    tf = evaluate_layer_transform(layer, frame)
    ox, oy = float(getattr(layer, "origin_x", 0.0)), float(getattr(layer, "origin_y", 0.0))
    lx = (pt.x - ox) * tf.scale_x
    ly = (pt.y - oy) * tf.scale_y
    if abs(tf.rotation) > 1e-6:
        rad = math.radians(tf.rotation)
        ca, sa = math.cos(rad), math.sin(rad)
        rx, ry = lx * ca - ly * sa, lx * sa + ly * ca
    else:
        rx, ry = lx, ly
    return Vec2(rx + ox + tf.x, ry + oy + tf.y)


def _bone_space_to_layer_local(pt: Vec2, layer: Layer, frame: float) -> Vec2:
    """Convert enclosing BoneLayer coordinate back into *layer*-local space."""
    tf = evaluate_layer_transform(layer, frame)
    ox, oy = float(getattr(layer, "origin_x", 0.0)), float(getattr(layer, "origin_y", 0.0))
    vx, vy = pt.x - ox - tf.x, pt.y - oy - tf.y
    if abs(tf.rotation) > 1e-6:
        rad = math.radians(-tf.rotation)
        ca, sa = math.cos(rad), math.sin(rad)
        rx, ry = vx * ca - vy * sa, vx * sa + vy * ca
    else:
        rx, ry = vx, vy
    sx = tf.scale_x if abs(tf.scale_x) > 1e-6 else 1.0
    sy = tf.scale_y if abs(tf.scale_y) > 1e-6 else 1.0
    return Vec2(rx / sx + ox, ry / sy + oy)


def eval_puppet_pin_state(
    layer: Layer,
    pin: PuppetPin,
    frame: float,
    rest_poses: dict[str, BoneWorldPose] | None = None,
    curr_poses: dict[str, BoneWorldPose] | None = None,
) -> tuple[float, float, float, float]:
    """Evaluate animated (x, y, rotation, depth) for a PuppetPin at *frame* (including bound bone)."""
    tracks = getattr(layer, "tracks", None) or {}
    tx = tracks.get(f"puppet:{pin.id}:x")
    ty = tracks.get(f"puppet:{pin.id}:y")
    tr = tracks.get(f"puppet:{pin.id}:rot")
    td = tracks.get(f"puppet:{pin.id}:depth")
    x = float(evaluate_track(tx, frame)) if tx is not None else float(pin.x)
    y = float(evaluate_track(ty, frame)) if ty is not None else float(pin.y)
    rot = float(evaluate_track(tr, frame)) if tr is not None else float(pin.rotation)
    depth = float(evaluate_track(td, frame)) if td is not None else float(pin.depth)
    bid = getattr(pin, "bound_bone_id", None)
    if bid and rest_poses and curr_poses and bid in rest_poses and bid in curr_poses:
        rp = rest_poses[bid]
        cp = curr_poses[bid]
        bone_pt = _layer_local_to_bone_space(Vec2(x, y), layer, frame)
        def_bone_pt = deform_point_with_bones(VectorPoint(bone_pt, bone_weights={bid: 1.0}), rest_poses, curr_poses)
        loc_pt = _bone_space_to_layer_local(def_bone_pt, layer, frame)
        x, y = float(loc_pt.x), float(loc_pt.y)
        rot += normalize_angle_deg(cp.world_angle - rp.world_angle)
    return x, y, rot, depth


_GEO_DIST_CACHE: dict[tuple, np.ndarray] = {}


def _compute_geodesic_distances(
    rest_arr: np.ndarray,
    tris: list[tuple[int, int, int]],
    pins: list[PuppetPin],
) -> np.ndarray:
    """Compute shortest-path graph distance from each pin along mesh edges to every vertex."""
    n_verts = len(rest_arr)
    cache_key = (
        n_verts,
        round(float(rest_arr[0, 0]), 2) if n_verts > 0 else 0.0,
        round(float(rest_arr[-1, 1]), 2) if n_verts > 0 else 0.0,
        len(tris),
        tris[0] if tris else (),
        tuple((round(float(p.rest_x), 3), round(float(p.rest_y), 3)) for p in pins),
    )
    cached = _GEO_DIST_CACHE.get(cache_key)
    if cached is not None and cached.shape == (n_verts, len(pins)):
        return cached

    adj: list[list[tuple[int, float]]] = [[] for _ in range(n_verts)]
    seen_edges: set[tuple[int, int]] = set()
    for a, b, c in tris:
        if a >= n_verts or b >= n_verts or c >= n_verts:
            continue
        for u, v in ((a, b), (b, c), (c, a)):
            e = (u, v) if u < v else (v, u)
            if e in seen_edges:
                continue
            seen_edges.add(e)
            d = float(math.hypot(rest_arr[v, 0] - rest_arr[u, 0], rest_arr[v, 1] - rest_arr[u, 1]))
            adj[u].append((v, d))
            adj[v].append((u, d))

    xs = rest_arr[:, 0]
    ys = rest_arr[:, 1]
    diag = float(math.hypot(float(xs.max() - xs.min()), float(ys.max() - ys.min()))) if n_verts > 0 else 100.0

    dist_mat = np.empty((n_verts, len(pins)), dtype=np.float64)
    for k, pin in enumerate(pins):
        dx = xs - float(pin.rest_x)
        dy = ys - float(pin.rest_y)
        euclid = np.hypot(dx, dy)
        # Seed top 3 nearest vertices to the pin for smooth isotropic distances inside triangles
        seed_count = min(3, n_verts)
        seeds = np.argpartition(euclid, seed_count - 1)[:seed_count] if n_verts > 0 else []
        d_arr = [float("inf")] * n_verts
        pq: list[tuple[float, int]] = []
        for s_idx in seeds:
            si = int(s_idx)
            sd = float(euclid[si])
            d_arr[si] = sd
            heapq.heappush(pq, (sd, si))
        while pq:
            cur_d, u = heapq.heappop(pq)
            if cur_d > d_arr[u] + 1e-9:
                continue
            for v, w in adj[u]:
                nd = cur_d + w
                if nd < d_arr[v]:
                    d_arr[v] = nd
                    heapq.heappush(pq, (nd, v))
        d_np = np.asarray(d_arr, dtype=np.float64)
        inf_mask = ~np.isfinite(d_np)
        if np.any(inf_mask):
            d_np[inf_mask] = euclid[inf_mask] * 3.0 + max(100.0, diag)
        dist_mat[:, k] = d_np
    if len(_GEO_DIST_CACHE) >= 24:
        _GEO_DIST_CACHE.pop(next(iter(_GEO_DIST_CACHE)))
    _GEO_DIST_CACHE[cache_key] = dist_mat
    return dist_mat


def _mls_deform_points(
    query_pts: np.ndarray,
    rest_arr: np.ndarray,
    tris: list[tuple[int, int, int]],
    pins: list[PuppetPin],
    pin_states: list[tuple[float, float, float, float]],
    mode: str,
    geo_cache: np.ndarray | None = None,
) -> np.ndarray:
    """Deform *query_pts* (M, 2) by Moving Least Squares (Rigid/Normal/Distort) anchored on pins."""
    if len(query_pts) == 0 or not pins:
        return query_pts.copy()

    if len(pins) == 1:
        p0 = pins[0]
        qx, qy, rot_deg, _ = pin_states[0]
        rad = math.radians(rot_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        dvx = query_pts[:, 0] - float(p0.rest_x)
        dvy = query_pts[:, 1] - float(p0.rest_y)
        out = np.empty_like(query_pts)
        out[:, 0] = float(qx) + dvx * ca - dvy * sa
        out[:, 1] = float(qy) + dvx * sa + dvy * ca
        return out

    power = {"rigid": 2.8, "normal": 2.0, "distort": 1.6}.get(mode, 2.0)

    # Expand any rotated pin into a tiny 2-point symmetric dipole so MLS honors local pin twist
    eff_rest: list[tuple[float, float]] = []
    eff_curr: list[tuple[float, float]] = []
    src_pin_idx: list[int] = []
    dipole_half = 4.0
    for k, (pin, (qx, qy, rot_deg, _)) in enumerate(zip(pins, pin_states)):
        if abs(rot_deg) > 1e-3:
            rad = math.radians(rot_deg)
            ca, sa = math.cos(rad), math.sin(rad)
            for sgn in (-1.0, 1.0):
                ox, oy = sgn * dipole_half, 0.0
                eff_rest.append((float(pin.rest_x) + ox, float(pin.rest_y) + oy))
                eff_curr.append((float(qx) + ox * ca, float(qy) + ox * sa))
                src_pin_idx.append(k)
        else:
            eff_rest.append((float(pin.rest_x), float(pin.rest_y)))
            eff_curr.append((float(qx), float(qy)))
            src_pin_idx.append(k)

    p_rest = np.asarray(eff_rest, dtype=np.float64)
    q_curr = np.asarray(eff_curr, dtype=np.float64)

    if geo_cache is not None and len(query_pts) == len(rest_arr) and np.shares_memory(query_pts, rest_arr):
        d_pins = geo_cache
    elif geo_cache is not None and len(query_pts) == len(rest_arr) and query_pts is rest_arr:
        d_pins = geo_cache
    else:
        # Interpolate geodesic distance from nearest mesh vertex if we have mesh vertices, or Euclidean fallback
        p_raw = np.asarray([[float(p.rest_x), float(p.rest_y)] for p in pins], dtype=np.float64)
        d_euclid = np.hypot(query_pts[:, 0:1] - p_raw[None, :, 0], query_pts[:, 1:2] - p_raw[None, :, 1])
        if geo_cache is not None and len(rest_arr) > 0:
            # Smooth k-NN IDW interpolation of geodesic distances so vector outlines never zigzag across Voronoi boundaries
            diff_v = query_pts[:, None, :] - rest_arr[None, :, :]
            v_d2 = np.sum(diff_v * diff_v, axis=2)
            k_nn = min(4, len(rest_arr))
            nn_idx = np.argpartition(v_d2, k_nn - 1, axis=1)[:, :k_nn] if k_nn < len(rest_arr) else np.broadcast_to(np.arange(len(rest_arr)), (len(query_pts), len(rest_arr)))
            nn_d2 = np.take_along_axis(v_d2, nn_idx, axis=1)
            nn_w = 1.0 / (nn_d2 + 1e-4)
            nn_w /= np.sum(nn_w, axis=1, keepdims=True)
            d_geo = np.sum(nn_w[:, :, None] * geo_cache[nn_idx, :], axis=1)
            min_dist = np.sqrt(np.min(nn_d2, axis=1))[:, None]
            ext_off = np.maximum(0.0, min_dist - 12.0)
            d_pins = np.where(d_euclid < 8.0, d_euclid, d_geo + ext_off)
        else:
            d_pins = d_euclid

    d_eff = d_pins[:, src_pin_idx]
    w_mat = 1.0 / (np.maximum(d_eff, 1e-4) ** power)
    # Give rotated dipoles half weight each so sum equals single pin weight
    for col_i, k_src in enumerate(src_pin_idx):
        if abs(pin_states[k_src][2]) > 1e-3:
            w_mat[:, col_i] *= 0.5

    w_sum = np.sum(w_mat, axis=1, keepdims=True)
    w_norm = w_mat / np.maximum(w_sum, 1e-12)

    p_star = w_norm @ p_rest  # (M, 2)
    q_star = w_norm @ q_curr  # (M, 2)

    ph = p_rest[None, :, :] - p_star[:, None, :]
    qh = q_curr[None, :, :] - q_star[:, None, :]

    A = np.sum(w_mat * (ph[:, :, 0] * qh[:, :, 0] + ph[:, :, 1] * qh[:, :, 1]), axis=1)
    B = np.sum(w_mat * (ph[:, :, 0] * qh[:, :, 1] - ph[:, :, 1] * qh[:, :, 0]), axis=1)
    norm = np.hypot(A, B)

    cos_a = np.where(norm > 1e-9, A / np.maximum(norm, 1e-12), 1.0)
    sin_a = np.where(norm > 1e-9, B / np.maximum(norm, 1e-12), 0.0)

    if mode == "distort":
        mu = np.sum(w_mat * (ph[:, :, 0] ** 2 + ph[:, :, 1] ** 2), axis=1)
        scale = np.clip(norm / np.maximum(mu, 1e-6), 0.35, 3.0)
        cos_a = cos_a * scale
        sin_a = sin_a * scale

    dv = query_pts - p_star
    out = np.empty_like(query_pts)
    out[:, 0] = q_star[:, 0] + dv[:, 0] * cos_a - dv[:, 1] * sin_a
    out[:, 1] = q_star[:, 1] + dv[:, 0] * sin_a + dv[:, 1] * cos_a

    # Enforce exact pin lock at zero-distance hits
    p_raw = np.asarray([[float(p.rest_x), float(p.rest_y)] for p in pins], dtype=np.float64)
    q_raw = np.asarray([[float(s[0]), float(s[1])] for s in pin_states], dtype=np.float64)
    d_exact = np.hypot(query_pts[:, 0:1] - p_raw[None, :, 0], query_pts[:, 1:2] - p_raw[None, :, 1])
    min_k = np.argmin(d_exact, axis=1)
    exact_mask = d_exact[np.arange(len(query_pts)), min_k] < 1e-4
    if np.any(exact_mask):
        out[exact_mask] = q_raw[min_k[exact_mask]]

    return out


_GEO_CACHE: dict[tuple, tuple[np.ndarray, np.ndarray]] = {}


def clear_puppet_caches() -> None:
    """Clear cached geodesic distance matrices for Puppet Warp meshes."""
    _GEO_DIST_CACHE.clear()
    _GEO_CACHE.clear()


def _get_puppet_geo_cache(pm: PuppetMesh) -> tuple[np.ndarray, np.ndarray]:
    """Return cached `(rest_arr, geo_cache)` for *pm* keyed by mesh geometry and pin rest positions."""
    key = (
        id(pm),
        len(pm.rest_points),
        len(pm.triangles),
        tuple((round(float(p.rest_x), 3), round(float(p.rest_y), 3)) for p in pm.pins),
    )
    hit = _GEO_CACHE.get(key)
    if hit is not None:
        return hit
    rest_arr = np.asarray(pm.rest_points, dtype=np.float64)
    geo_cache = _compute_geodesic_distances(rest_arr, pm.triangles, pm.pins)
    if len(_GEO_CACHE) > 64:
        _GEO_CACHE.clear()
    _GEO_CACHE[key] = (rest_arr, geo_cache)
    return rest_arr, geo_cache


def solve_puppet_mesh_vertices(
    layer: Layer,
    frame: float,
    rest_poses: dict[str, BoneWorldPose] | None = None,
    curr_poses: dict[str, BoneWorldPose] | None = None,
) -> tuple[list[Vec2], list[Vec2], list[tuple[int, int, int]], list[float]]:
    """Solve deformed vertex positions and per-triangle depths for *layer.puppet_mesh* at *frame*.

    Returns `(rest_vecs, deformed_vecs, ordered_triangles, vertex_depths)`.
    """
    pm: PuppetMesh | None = getattr(layer, "puppet_mesh", None)
    if pm is None or not pm.enabled or not pm.rest_points:
        return [], [], [], []

    rest_arr = np.asarray(pm.rest_points, dtype=np.float64)
    rest_vecs = [Vec2(float(x), float(y)) for x, y in pm.rest_points]

    if not pm.pins:
        return rest_vecs, list(rest_vecs), list(pm.triangles), [0.0] * len(rest_vecs)

    pin_states = [eval_puppet_pin_state(layer, p, frame, rest_poses=rest_poses, curr_poses=curr_poses) for p in pm.pins]
    has_motion = any(
        abs(s[0] - p.rest_x) > 1e-4
        or abs(s[1] - p.rest_y) > 1e-4
        or abs(s[2]) > 1e-4
        for p, s in zip(pm.pins, pin_states)
    )
    _, geo_cache = _get_puppet_geo_cache(pm)
    if has_motion:
        def_arr = _mls_deform_points(rest_arr, rest_arr, pm.triangles, pm.pins, pin_states, pm.mode, geo_cache=geo_cache)
        def_vecs = [Vec2(float(x), float(y)) for x, y in def_arr]
    else:
        def_vecs = list(rest_vecs)

    # Interpolate pin depths across vertices for back-to-front triangle draw sorting
    has_depth = any(abs(s[3]) > 1e-4 for s in pin_states)
    if has_depth:
        depths_p = np.asarray([s[3] for s in pin_states], dtype=np.float64)
        w_d = 1.0 / (np.maximum(geo_cache, 1e-3) ** 2.0)
        v_depths = ((w_d @ depths_p) / np.maximum(np.sum(w_d, axis=1), 1e-9)).tolist()
        tris = sorted(
            pm.triangles,
            key=lambda t: (v_depths[t[0]] + v_depths[t[1]] + v_depths[t[2]]) / 3.0,
        )
    else:
        v_depths = [0.0] * len(rest_vecs)
        tris = list(pm.triangles)

    return rest_vecs, def_vecs, tris, v_depths


def deform_point_by_puppet_mesh(
    layer: Layer,
    pt: Vec2,
    frame: float,
    rest_poses: dict[str, BoneWorldPose] | None = None,
    curr_poses: dict[str, BoneWorldPose] | None = None,
) -> Vec2:
    """Deform an arbitrary local-space point on *layer* using its active PuppetMesh."""
    pm: PuppetMesh | None = getattr(layer, "puppet_mesh", None)
    if pm is None or not pm.enabled or not pm.pins or not pm.rest_points:
        return pt
    pin_states = [eval_puppet_pin_state(layer, p, frame, rest_poses=rest_poses, curr_poses=curr_poses) for p in pm.pins]
    if not any(
        abs(s[0] - p.rest_x) > 1e-4 or abs(s[1] - p.rest_y) > 1e-4 or abs(s[2]) > 1e-4
        for p, s in zip(pm.pins, pin_states)
    ):
        return pt
    rest_arr, geo_cache = _get_puppet_geo_cache(pm)
    q_arr = np.asarray([[float(pt.x), float(pt.y)]], dtype=np.float64)
    out = _mls_deform_points(q_arr, rest_arr, pm.triangles, pm.pins, pin_states, pm.mode, geo_cache=geo_cache)
    return Vec2(float(out[0, 0]), float(out[0, 1]))


def unwarp_point_to_puppet_rest(
    layer: Layer,
    deformed_pt: Vec2,
    frame: float,
    rest_poses: dict[str, BoneWorldPose] | None = None,
    curr_poses: dict[str, BoneWorldPose] | None = None,
) -> tuple[float, float]:
    """Map a clicked deformed local-space point back to its rest coordinate on the PuppetMesh."""
    pm: PuppetMesh | None = getattr(layer, "puppet_mesh", None)
    if pm is None or not pm.pins or not pm.rest_points or not pm.triangles:
        return float(deformed_pt.x), float(deformed_pt.y)
    rest_vecs, def_vecs, tris, _ = solve_puppet_mesh_vertices(layer, frame, rest_poses=rest_poses, curr_poses=curr_poses)
    if not rest_vecs or len(rest_vecs) != len(def_vecs):
        return float(deformed_pt.x), float(deformed_pt.y)

    px, py = float(deformed_pt.x), float(deformed_pt.y)
    best_margin = -0.15
    best_rest: tuple[float, float] | None = None

    # Check triangle containment in deformed space (last-drawn/topmost wins ties)
    for a, b, c in reversed(tris):
        ax, ay = def_vecs[a].x, def_vecs[a].y
        bx, by = def_vecs[b].x, def_vecs[b].y
        cx, cy = def_vecs[c].x, def_vecs[c].y
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-8:
            continue
        u = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / den
        v = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / den
        w = 1.0 - u - v
        margin = min(u, v, w)
        if margin >= best_margin:
            best_margin = margin
            rx = u * rest_vecs[a].x + v * rest_vecs[b].x + w * rest_vecs[c].x
            ry = u * rest_vecs[a].y + v * rest_vecs[b].y + w * rest_vecs[c].y
            best_rest = (float(rx), float(ry))
            if margin >= 0.0:
                return best_rest

    if best_rest is not None:
        return best_rest

    # Outside triangles: invert displacement of nearest deformed vertex
    best_d2 = float("inf")
    best_idx = 0
    for idx, dv in enumerate(def_vecs):
        d2 = (px - dv.x) ** 2 + (py - dv.y) ** 2
        if d2 < best_d2:
            best_d2 = d2
            best_idx = idx
    rv = rest_vecs[best_idx]
    dv = def_vecs[best_idx]
    return float(px - (dv.x - rv.x)), float(py - (dv.y - rv.y))


def point_in_puppet_mesh(
    layer: Layer,
    deformed_pt: Vec2,
    frame: float,
    pad: float = 18.0,
    rest_poses: dict[str, BoneWorldPose] | None = None,
    curr_poses: dict[str, BoneWorldPose] | None = None,
) -> bool:
    """Return True if *deformed_pt* is inside or within *pad* px of *layer*'s PuppetMesh triangles."""
    pm: PuppetMesh | None = getattr(layer, "puppet_mesh", None)
    if pm is None or not pm.rest_points or not pm.triangles:
        return False
    _rv, def_vecs, tris, _ = solve_puppet_mesh_vertices(layer, frame, rest_poses=rest_poses, curr_poses=curr_poses)
    if not def_vecs:
        return False
    px, py = float(deformed_pt.x), float(deformed_pt.y)
    for a, b, c in tris:
        ax, ay = def_vecs[a].x, def_vecs[a].y
        bx, by = def_vecs[b].x, def_vecs[b].y
        cx, cy = def_vecs[c].x, def_vecs[c].y
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-8:
            continue
        u = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / den
        v = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / den
        w = 1.0 - u - v
        if min(u, v, w) >= -0.1:
            return True
    pad2 = pad * pad
    return any(((px - dv.x) ** 2 + (py - dv.y) ** 2) <= pad2 for dv in def_vecs)


def auto_bind_puppet_pins_to_bones(layer: Layer, bone_layer: BoneLayer) -> int:
    """Bind each PuppetPin on *layer.puppet_mesh* to the closest bone in *bone_layer*."""
    pm: PuppetMesh | None = getattr(layer, "puppet_mesh", None)
    if pm is None or not pm.pins or not bone_layer.bones:
        return 0
    rest_poses = solve_bone_layer_poses(bone_layer, 0.0, use_rest_pose=True)
    if not rest_poses:
        return 0
    active_poses = {bid: p for bid, p in rest_poses.items() if p.bone.strength > 1e-4} or rest_poses
    bound_count = 0
    for pin in pm.pins:
        b_pt = _layer_local_to_bone_space(Vec2(float(pin.rest_x), float(pin.rest_y)), layer, 0.0)
        best_id: str | None = None
        best_d = float("inf")
        for bid, pose in active_poses.items():
            d = _point_to_segment_distance(b_pt, pose.origin, pose.tip)
            if d < best_d:
                best_d = d
                best_id = bid
        if best_id is not None:
            pin.bound_bone_id = best_id
            bound_count += 1
    return bound_count


def puppet_mesh_to_vector_mesh_layer(
    target_layer: Layer,
    bone_layer: BoneLayer | None = None,
    frame: float = 0.0,
    auto_bind: bool = True,
) -> VectorLayer | None:
    """Convert *target_layer.puppet_mesh* into an editable Moho TriMesh VectorLayer for bone & point binding."""
    pm: PuppetMesh | None = getattr(target_layer, "puppet_mesh", None)
    if pm is None or not pm.rest_points or not pm.triangles:
        pm = build_puppet_mesh_for_layer(target_layer)
        target_layer.puppet_mesh = pm
    if not pm.rest_points or not pm.triangles:
        return None

    rest_pts = [Vec2(float(x), float(y)) for x, y in pm.rest_points]
    vpts = [VectorPoint(pos=Vec2(p.x, p.y)) for p in rest_pts]
    mesh_path = VectorPath(
        name="TriMesh:Puppet",
        points=vpts,
        closed=False,
        triangles=[tuple(t) for t in pm.triangles],
        rest_points=list(rest_pts),
        style=ShapeStyle(fill_enabled=False, stroke_color="#2563EB", stroke_width=1.4),
    )
    mesh_layer = VectorLayer(
        name=f"Puppet Mesh ({target_layer.name})",
        mesh_enabled=True,
        origin_x=float(getattr(target_layer, "origin_x", 0.0)),
        origin_y=float(getattr(target_layer, "origin_y", 0.0)),
        paths=[mesh_path],
    )
    for k in ("x", "y", "rotation", "scale_x", "scale_y"):
        if k in target_layer.tracks and k in mesh_layer.tracks:
            mesh_layer.tracks[k].default_value = target_layer.tracks[k].default_value
            mesh_layer.tracks[k].keyframes = list(target_layer.tracks[k].keyframes)
    if bone_layer is not None and auto_bind and bone_layer.bones:
        auto_bind_vector_layer_to_bones(mesh_layer, bone_layer)
    return mesh_layer
