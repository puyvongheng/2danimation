"""Pure Python + NumPy 360° Equirectangular Video & 3D Table Surface Tracker."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np


@dataclass
class TrackedFrame360:
    frame_idx: int
    anchor_uv: tuple[float, float]
    yaw_deg: float
    pitch_deg: float
    roll_deg: float
    stage_x: float
    stage_y: float
    scale_factor: float
    rotate_y_deg: float
    marker_uvs: list[tuple[float, float]] = field(default_factory=list)


def equirect_uv_to_ray(u: float, v: float) -> np.ndarray:
    """Convert normalized equirectangular (u, v) in [0, 1]^2 to a 3D unit ray (x, y, z)."""
    lon = (float(u) - 0.5) * (2.0 * math.pi)
    lat = (0.5 - float(v)) * math.pi
    cl = math.cos(lat)
    return np.array([cl * math.sin(lon), math.sin(lat), cl * math.cos(lon)], dtype=np.float64)


def ray_to_equirect_uv(ray: np.ndarray) -> tuple[float, float]:
    """Convert a 3D direction vector to normalized equirectangular (u, v) in [0, 1]^2."""
    n = float(np.linalg.norm(ray))
    if n < 1e-8:
        return (0.5, 0.5)
    rx, ry, rz = float(ray[0] / n), float(ray[1] / n), float(ray[2] / n)
    lon = math.atan2(rx, rz)
    lat = math.asin(max(-1.0, min(1.0, ry)))
    u = (lon / (2.0 * math.pi) + 0.5) % 1.0
    v = max(0.0, min(1.0, 0.5 - lat / math.pi))
    return (u, v)


def _sample_tangent_patch(gray: np.ndarray, u: float, v: float, patch_rad: int = 10, fov_rad: float = 0.24) -> np.ndarray:
    """Sample a distortion-free rectilinear tangent patch around equirectangular (u, v)."""
    h, w = gray.shape[:2]
    ray = equirect_uv_to_ray(u, v)
    up = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    right = np.cross(up, ray)
    rn = float(np.linalg.norm(right))
    if rn < 1e-5:
        right = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    else:
        right /= rn
    true_up = np.cross(ray, right)

    sz = 2 * patch_rad + 1
    offs = np.linspace(-fov_rad, fov_rad, sz)
    ox, oy = np.meshgrid(offs, -offs)
    dirs = (
        ray[None, None, :]
        + ox[:, :, None] * right[None, None, :]
        + oy[:, :, None] * true_up[None, None, :]
    )
    norms = np.linalg.norm(dirs, axis=2, keepdims=True)
    dirs = dirs / np.maximum(norms, 1e-8)

    lon = np.arctan2(dirs[:, :, 0], dirs[:, :, 2])
    lat = np.arcsin(np.clip(dirs[:, :, 1], -1.0, 1.0))
    px = ((lon / (2.0 * math.pi) + 0.5) % 1.0) * (w - 1)
    py = np.clip(0.5 - lat / math.pi, 0.0, 1.0) * (h - 1)
    ix = np.clip(np.round(px).astype(np.int32), 0, w - 1)
    iy = np.clip(np.round(py).astype(np.int32), 0, h - 1)
    return gray[iy, ix].astype(np.float32)


def detect_table_markers(gray: np.ndarray, center_uv: tuple[float, float], count: int = 6) -> list[tuple[float, float]]:
    """Detect high-contrast feature points near the table anchor in an equirectangular frame."""
    h, w = gray.shape[:2]
    cu, cv = center_uv
    gy, gx = np.gradient(gray.astype(np.float32))
    energy = gx * gx + gy * gy

    r_u = 0.14
    r_v = 0.10
    u0 = int(max(0, (cu - r_u) * w))
    u1 = int(min(w, (cu + r_u) * w))
    v0 = int(max(0, (cv - r_v) * h))
    v1 = int(min(h, (cv + r_v) * h))
    if u1 <= u0 + 4 or v1 <= v0 + 4:
        return [center_uv]

    sub = energy[v0:v1, u0:u1].copy()
    markers: list[tuple[float, float]] = [center_uv]
    sup_r = max(4, min(sub.shape[0], sub.shape[1]) // 6)
    for _ in range(max(0, count - 1)):
        idx = int(np.argmax(sub))
        sy, sx = divmod(idx, sub.shape[1])
        if sub[sy, sx] <= 1.0:
            break
        mu = ((u0 + sx) / float(w)) % 1.0
        mv = (v0 + sy) / float(h)
        markers.append((mu, mv))
        y_a, y_b = max(0, sy - sup_r), min(sub.shape[0], sy + sup_r + 1)
        x_a, x_b = max(0, sx - sup_r), min(sub.shape[1], sx + sup_r + 1)
        sub[y_a:y_b, x_a:x_b] = 0.0
    return markers


def _ncc_track_point(prev_gray: np.ndarray, next_gray: np.ndarray, uv: tuple[float, float]) -> tuple[float, float]:
    """Track a single 360° point from prev_gray to next_gray via tangent-patch NCC."""
    tpl = _sample_tangent_patch(prev_gray, uv[0], uv[1], patch_rad=7, fov_rad=0.14)
    tpl_m = tpl - float(tpl.mean())
    tpl_std = float(np.linalg.norm(tpl_m))
    if tpl_std < 1e-4:
        return uv

    best_score = -1.0
    best_uv = uv
    search_du = np.linspace(-0.045, 0.045, 9)
    search_dv = np.linspace(-0.030, 0.030, 7)
    for dv in search_dv:
        nv = max(0.05, min(0.95, uv[1] + float(dv)))
        for du in search_du:
            nu = (uv[0] + float(du)) % 1.0
            cand = _sample_tangent_patch(next_gray, nu, nv, patch_rad=7, fov_rad=0.14)
            cm = cand - float(cand.mean())
            c_std = float(np.linalg.norm(cm))
            if c_std < 1e-4:
                continue
            score = float(np.sum(tpl_m * cm)) / (tpl_std * c_std)
            if score > best_score:
                best_score = score
                best_uv = (nu, nv)
    return best_uv


def track_equirect_frames_360(
    frames_gray: list[np.ndarray],
    anchor_uv: tuple[float, float],
    stage_w: float = 1280.0,
    stage_h: float = 720.0,
    reframe_16_9: bool = False,
) -> list[TrackedFrame360]:
    """Track a 360° equirectangular video sequence and solve 3D table-plane projection per frame."""
    if not frames_gray:
        return []
    markers = detect_table_markers(frames_gray[0], anchor_uv, count=6)
    init_rays = [equirect_uv_to_ray(u, v) for (u, v) in markers]
    init_anchor_ray = init_rays[0]

    # Reference camera angles at frame 0
    yaw0 = math.degrees(math.atan2(float(init_anchor_ray[0]), float(init_anchor_ray[2])))
    pitch0 = math.degrees(math.asin(max(-1.0, min(1.0, float(init_anchor_ray[1])))))

    results: list[TrackedFrame360] = []
    cur_markers = list(markers)

    for fi, gray in enumerate(frames_gray):
        if fi > 0:
            prev = frames_gray[fi - 1]
            cur_markers = [_ncc_track_point(prev, gray, m) for m in cur_markers]

        au, av = cur_markers[0]
        cur_ray = equirect_uv_to_ray(au, av)
        yaw = math.degrees(math.atan2(float(cur_ray[0]), float(cur_ray[2])))
        pitch = math.degrees(math.asin(max(-1.0, min(1.0, float(cur_ray[1])))))

        # Estimate subtle camera roll from secondary markers relative to anchor
        roll_deg = 0.0
        if len(cur_markers) >= 2:
            du0 = ((markers[1][0] - markers[0][0] + 0.5) % 1.0) - 0.5
            dv0 = markers[1][1] - markers[0][1]
            du1 = ((cur_markers[1][0] - au + 0.5) % 1.0) - 0.5
            dv1 = cur_markers[1][1] - av
            if math.hypot(du0, dv0) > 1e-3 and math.hypot(du1, dv1) > 1e-3:
                ang0 = math.atan2(dv0, du0)
                ang1 = math.atan2(dv1, du1)
                roll_deg = max(-25.0, min(25.0, math.degrees(ang1 - ang0)))

        # Perspective scale compensation based on pitch/elevation onto the table
        elev = max(0.25, math.cos(math.radians(pitch - pitch0)))
        scale_f = max(0.45, min(1.8, 1.0 / elev if reframe_16_9 else (0.85 + 0.15 * elev)))

        if reframe_16_9:
            # In 16:9 OverCapture mode, camera pans to follow the table center
            sx = stage_w * 0.5
            sy = stage_h * 0.58
        else:
            sx = au * stage_w
            sy = av * stage_h

        dyaw = ((yaw - yaw0 + 180.0) % 360.0) - 180.0
        results.append(
            TrackedFrame360(
                frame_idx=fi,
                anchor_uv=(au, av),
                yaw_deg=yaw,
                pitch_deg=pitch,
                roll_deg=roll_deg,
                stage_x=sx,
                stage_y=sy,
                scale_factor=scale_f,
                rotate_y_deg=dyaw * 0.35 if not reframe_16_9 else 0.0,
                marker_uvs=list(cur_markers),
            )
        )
    return results


def generate_synthetic_360_table_frames(
    num_frames: int = 24,
    width: int = 320,
    height: int = 160,
) -> list[np.ndarray]:
    """Generate a synthetic 360° equirectangular orbit sequence around a patterned table."""
    frames: list[np.ndarray] = []
    # Table pattern points in 3D world space (table at y = -0.35, radius 1.2)
    rng = np.random.default_rng(42)
    pts_3d = []
    for _ in range(60):
        ang = float(rng.uniform(0.0, 2.0 * math.pi))
        rad = float(rng.uniform(0.15, 0.85))
        pts_3d.append((rad * math.cos(ang), -0.32, 1.4 + rad * math.sin(ang), int(rng.integers(30, 110))))

    for fi in range(num_frames):
        img = np.full((height, width, 3), (38, 44, 54), dtype=np.uint8)
        # Horizon & table surface band
        img[int(height * 0.45):, :] = (165, 138, 108)
        img[int(height * 0.44):int(height * 0.46), :] = (90, 110, 130)

        orbit_ang = (fi / max(1, num_frames - 1)) * 0.55 - 0.275
        ca, sa = math.cos(orbit_ang), math.sin(orbit_ang)
        for wx, wy, wz, col in pts_3d:
            # Rotate world around table center (0, -0.32, 1.4)
            dx, dz = wx, wz - 1.4
            rx = dx * ca - dz * sa
            rz = dx * sa + dz * ca + 1.4
            u, v = ray_to_equirect_uv(np.array([rx, wy, rz], dtype=np.float64))
            px, py = int(u * (width - 1)), int(v * (height - 1))
            r = 3
            y0, y1 = max(0, py - r), min(height, py + r + 1)
            x0, x1 = max(0, px - r), min(width, px + r + 1)
            img[y0:y1, x0:x1] = (col, col + 15, col + 25)
        frames.append(img)
    return frames
