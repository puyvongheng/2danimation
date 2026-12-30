from __future__ import annotations

import math
from typing import TypeVar

DEFAULT_FOV: float = 1200.0

T = TypeVar("T")


def rotate_point_3d(
    px: float,
    py: float,
    pz: float,
    yaw_deg: float,
    pitch_deg: float,
) -> tuple[float, float, float]:
    """Rotate 3D point around Y (yaw) then X (pitch) around origin."""
    ry = math.radians(float(yaw_deg))
    rx = math.radians(float(pitch_deg))
    cos_y, sin_y = math.cos(ry), math.sin(ry)
    cos_x, sin_x = math.cos(rx), math.sin(rx)

    # Yaw around Y axis
    x1 = px * cos_y + pz * sin_y
    z1 = -px * sin_y + pz * cos_y

    # Pitch around X axis
    y2 = py * cos_x - z1 * sin_x
    z2 = py * sin_x + z1 * cos_x
    return (x1, y2, z2)


def project_point_3d(
    x: float,
    y: float,
    z: float,
    cx: float,
    cy: float,
    yaw_deg: float,
    pitch_deg: float,
    fov: float = DEFAULT_FOV,
) -> tuple[float, float, float]:
    """Project a 3D world point onto 2D stage coordinates plus rotated Z depth.

    Camera is placed at +fov looking toward z = 0, so larger +z points are
    closer to the viewer and appear larger.
    """
    px = float(x) - float(cx)
    py = float(y) - float(cy)
    pz = float(z)
    x_rot, y_rot, z_rot = rotate_point_3d(px, py, pz, yaw_deg, pitch_deg)
    scale = float(fov) / max(120.0, float(fov) - z_rot)
    return (float(cx) + x_rot * scale, float(cy) + y_rot * scale, z_rot)


def project_layer_quad_3d(
    width: float,
    height: float,
    z: float,
    cx: float,
    cy: float,
    yaw_deg: float,
    pitch_deg: float,
    fov: float = DEFAULT_FOV,
) -> tuple[list[tuple[float, float]], float]:
    """Project the 4 stage corners of a layer plane at depth *z* to 2D points."""
    w = float(width)
    h = float(height)
    corners = ((0.0, 0.0), (w, 0.0), (w, h), (0.0, h))
    dst: list[tuple[float, float]] = []
    for x, y in corners:
        px, py, _ = project_point_3d(x, y, z, cx, cy, yaw_deg, pitch_deg, fov)
        dst.append((px, py))
    _, _, center_z_rot = project_point_3d(cx, cy, z, cx, cy, yaw_deg, pitch_deg, fov)
    return (dst, center_z_rot)


def sort_layers_by_depth_3d(
    entries: list[tuple[float, float, float, int, T]],
    cx: float,
    cy: float,
    yaw_deg: float,
    pitch_deg: float,
) -> list[tuple[float, float, int, T]]:
    """Sort layers back-to-front using Painter's Algorithm for the active camera angle.

    Each input entry is ``(anchor_x, anchor_y, z_eff, orig_idx, layer)``.
    Returns ``[(z_rot, z_eff, orig_idx, layer), ...]`` sorted ascending by ``(z_rot, orig_idx)``.
    """
    scored: list[tuple[float, float, int, T]] = []
    for ax, ay, z_eff, orig_idx, layer in entries:
        _, _, z_rot = rotate_point_3d(float(ax) - float(cx), float(ay) - float(cy), float(z_eff), yaw_deg, pitch_deg)
        scored.append((z_rot, float(z_eff), int(orig_idx), layer))
    scored.sort(key=lambda item: (item[0], item[2]))
    return scored


def generate_floor_grid_segments_3d(
    width: float,
    height: float,
    yaw_deg: float,
    pitch_deg: float,
    fov: float = DEFAULT_FOV,
    z_half: float = 600.0,
    step: float = 120.0,
) -> list[tuple[tuple[float, float], tuple[float, float], str]]:
    """Generate projected 2D floor grid segments on y = height centered horizontally."""
    w = max(64.0, float(width))
    h = float(height)
    cx, cy = w * 0.5, h * 0.5
    s = max(24.0, float(step))
    zh = max(s, float(z_half))

    x_min = -w * 0.5
    x_max = w * 1.5
    segments: list[tuple[tuple[float, float], tuple[float, float], str]] = []

    # Lines along X (varying Z)
    nz = int(round(zh / s))
    for iz in range(-nz, nz + 1):
        z = iz * s
        p0x, p0y, _ = project_point_3d(x_min, h, z, cx, cy, yaw_deg, pitch_deg, fov)
        p1x, p1y, _ = project_point_3d(x_max, h, z, cx, cy, yaw_deg, pitch_deg, fov)
        tag = "axis_x" if iz == 0 else "grid"
        segments.append(((p0x, p0y), (p1x, p1y), tag))

    # Lines along Z (varying X)
    x_count_half = int(round((x_max - cx) / s))
    for ix in range(-x_count_half, x_count_half + 1):
        x = cx + ix * s
        if x < x_min - 1e-3 or x > x_max + 1e-3:
            continue
        p0x, p0y, _ = project_point_3d(x, h, -zh, cx, cy, yaw_deg, pitch_deg, fov)
        p1x, p1y, _ = project_point_3d(x, h, zh, cx, cy, yaw_deg, pitch_deg, fov)
        tag = "axis_z" if ix == 0 else "grid"
        segments.append(((p0x, p0y), (p1x, p1y), tag))

    return segments


_BUCKET_ORDER = ("front", "three_quarter", "side", "back_3_4", "back")
_BUCKET_FALLBACKS: dict[str, tuple[str, ...]] = {
    "front": ("front", "three_quarter", "side", "back_3_4", "back"),
    "three_quarter": ("three_quarter", "front", "side", "back_3_4", "back"),
    "side": ("side", "three_quarter", "back_3_4", "front", "back"),
    "back_3_4": ("back_3_4", "side", "back", "three_quarter", "front"),
    "back": ("back", "back_3_4", "side", "three_quarter", "front"),
}


def _classify_angle_bucket(name_lower: str) -> str | None:
    if any(k in name_lower for k in ("back_3_4", "back-3/4", "back 3/4", "back3/4", "back 3-4", "back_quarter", "135")):
        return "back_3_4"
    if any(k in name_lower for k in ("3/4", "3_4", "3-4", "three_quarter", "three-quarter", "quarter", "45")):
        return "three_quarter"
    if any(k in name_lower for k in ("back", "rear", "behind", "180")):
        return "back"
    if any(k in name_lower for k in ("side", "profile", "90")):
        return "side"
    if any(k in name_lower for k in ("front", "forward", "center", "default", "0")):
        return "front"
    return None


def _detect_side_tag(name_lower: str) -> str | None:
    import re
    if "left" in name_lower or re.search(r"(^|[_\-\s.])l($|[_\-\s.])", name_lower):
        return "left"
    if "right" in name_lower or re.search(r"(^|[_\-\s.])r($|[_\-\s.])", name_lower):
        return "right"
    return None


def resolve_angle_switch_view(
    yaw_deg: float,
    child_names: list[str],
    auto_mirror: bool = True,
) -> tuple[int, bool]:
    """Select child index and horizontal mirror flag for 360-degree 2.5D character turning."""
    if not child_names:
        return 0, False

    yaw = ((float(yaw_deg) + 180.0) % 360.0) - 180.0
    abs_yaw = abs(yaw)
    target_side = "left" if yaw < -1e-6 else ("right" if yaw > 1e-6 else None)

    if abs_yaw <= 25.0:
        bucket = "front"
    elif abs_yaw <= 70.0:
        bucket = "three_quarter"
    elif abs_yaw <= 110.0:
        bucket = "side"
    elif abs_yaw <= 155.0:
        bucket = "back_3_4"
    else:
        bucket = "back"

    parsed = [
        (idx, _classify_angle_bucket(name.lower()), _detect_side_tag(name.lower()))
        for idx, name in enumerate(child_names)
    ]
    any_keyword = any(b is not None for _, b, _ in parsed)

    if not any_keyword:
        t = min(1.0, max(0.0, abs_yaw / 180.0))
        idx = min(len(child_names) - 1, int(round(t * (len(child_names) - 1))))
        flip_h = bool(auto_mirror and target_side == "left" and 25.0 < abs_yaw < 155.0)
        return idx, flip_h

    for cand_bucket in _BUCKET_FALLBACKS[bucket]:
        matches = [(idx, side) for idx, b, side in parsed if b == cand_bucket]
        if not matches:
            continue
        # 1. Exact side match (e.g. explicit Left child when orbiting left) -> no flip needed
        if target_side is not None:
            exact = [idx for idx, side in matches if side == target_side]
            if exact:
                return exact[0], False
        # 2. Neutral (no explicit left/right tag) or right-side canonical view
        neutral = [idx for idx, side in matches if side is None]
        if neutral:
            flip_h = bool(auto_mirror and target_side == "left" and 25.0 < abs_yaw < 155.0)
            return neutral[0], flip_h
        # 3. Only opposite-side labeled child exists
        chosen_idx, chosen_side = matches[0]
        flip_h = bool(
            auto_mirror
            and 25.0 < abs_yaw < 155.0
            and target_side is not None
            and chosen_side != target_side
        )
        return chosen_idx, flip_h

    return 0, False

