from __future__ import annotations

import math

import numpy as np

from src.core.math.numpy_ops import _GLOBAL_BUFFER_POOL
from src.core.math.vec2 import Vec2, normalize_angle_deg


def solve_two_bone_ik(
    root: Vec2,
    mid: Vec2,
    end: Vec2,
    len1: float,
    len2: float,
    target: Vec2,
    bend_dir: float | None = None,
) -> list[Vec2]:
    """Exact analytical 2-bone 2D IK using the Law of Cosines.

    Preserves the natural elbow/knee bend direction, avoids straight-limb
    collinear lock, and converges in O(1) without iteration jitter.
    """
    l1 = max(1e-4, float(len1))
    l2 = max(1e-4, float(len2))
    to_target = target - root
    dist = to_target.length()
    max_reach = l1 + l2
    min_reach = abs(l1 - l2)

    if dist < 1e-6:
        base_dir = (mid - root).normalized()
        if base_dir.length_squared() < 1e-9:
            base_dir = Vec2(1.0, 0.0)
        new_mid = root + base_dir * l1
        new_end = new_mid - base_dir * l2
        return [root, new_mid, new_end]

    base_angle = math.atan2(to_target.y, to_target.x)

    # Unreachable (too far): extend straight toward target
    if dist >= max_reach - 1e-4:
        d_norm = to_target * (1.0 / dist)
        new_mid = root + d_norm * l1
        new_end = new_mid + d_norm * l2
        return [root, new_mid, new_end]

    # Too close (inside inner deadzone): fold neatly back
    if dist <= min_reach + 1e-4:
        d_norm = to_target * (1.0 / dist)
        new_mid = root + d_norm * l1
        new_end = new_mid - d_norm * l2
        return [root, new_mid, new_end]

    # Determine bend sign (+1 or -1) from current pose if not explicitly provided
    if bend_dir is None or abs(bend_dir) < 1e-6:
        v1 = mid - root
        v2 = end - mid
        cross = v1.x * v2.y - v1.y * v2.x
        bend_sign = 1.0 if cross >= 0.0 else -1.0
    else:
        bend_sign = 1.0 if bend_dir >= 0.0 else -1.0

    # Law of Cosines for angle at root between target line and bone 1
    cos_a = max(-1.0, min(1.0, (l1 * l1 + dist * dist - l2 * l2) / (2.0 * l1 * dist)))
    angle_a = math.acos(cos_a)

    # Choosing -bend_sign keeps the elbow/knee on the same side as cross(v1, v2)
    theta1 = base_angle - bend_sign * angle_a
    new_mid = Vec2(root.x + math.cos(theta1) * l1, root.y + math.sin(theta1) * l1)
    to_end = target - new_mid
    end_len = to_end.length()
    if end_len > 1e-6:
        new_end = new_mid + to_end * (l2 / end_len)
    else:
        new_end = target
    return [root, new_mid, new_end]


def clamp_angle_deg(angle: float, min_a: float | None, max_a: float | None) -> float:
    """Clamp angle (degrees) into [min_a, max_a] with 360° wraparound & swapped-bounds safety."""
    if min_a is None and max_a is None:
        return angle
    if min_a is not None and max_a is not None:
        lo, hi = (min_a, max_a) if min_a <= max_a else (max_a, min_a)
        if hi - lo < 360.0:
            mid = 0.5 * (lo + hi)
            a = mid + ((angle - mid + 180.0) % 360.0 - 180.0)
            if a < lo:
                return lo
            if a > hi:
                return hi
            return a
        if angle < lo:
            return lo
        if angle > hi:
            return hi
        return angle
    if min_a is not None:
        a = min_a + ((angle - min_a + 180.0) % 360.0 - 180.0)
        return min_a if a < min_a else a
    a = max_a + ((angle - max_a + 180.0) % 360.0 - 180.0)
    return max_a if a > max_a else a


def _clamp_local_deg(angle: float, min_a: float | None, max_a: float | None) -> float:
    return clamp_angle_deg(angle, min_a, max_a)


def solve_fabrik(
    joints: list[Vec2],
    lengths: list[float],
    target: Vec2,
    tolerance: float = 0.5,
    max_iterations: int = 20,
    angle_limits: list[tuple[float | None, float | None]] | None = None,
    root_parent_angle: float = 0.0,
) -> list[Vec2]:
    """Solve 2D Inverse Kinematics for a joint chain using FABRIK.

    Includes collinearity perturbation (prevents straight-limb lock) and
    optional per-bone local angle limits so parent bones compensate when
    a child joint hits its constraint.
    """
    if len(joints) < 2 or len(lengths) != len(joints) - 1:
        return list(joints)

    result = list(joints)
    root = result[0]
    total_length = sum(lengths)
    dist_to_target = root.distance_to(target)

    # Unreachable target: stretch chain straight toward target
    if dist_to_target >= total_length and not angle_limits:
        direction = (target - root).normalized()
        if direction.length_squared() < 1e-9:
            direction = Vec2(1.0, 0.0)
        for i in range(len(lengths)):
            result[i + 1] = result[i] + direction * lengths[i]
        return result

    # Break exact collinearity when target lies on the current straight chain line
    if len(lengths) >= 2 and dist_to_target < total_length - 1e-3:
        chain_dir = (result[-1] - root).normalized()
        if chain_dir.length_squared() > 1e-9:
            perp = Vec2(-chain_dir.y, chain_dir.x)
            max_dev = max(
                abs((p - root).x * perp.x + (p - root).y * perp.y)
                for p in result[1:-1]
            )
            if max_dev < 1e-3:
                for i in range(1, len(result) - 1):
                    result[i] = result[i] + perp * 0.5

    has_limits = bool(angle_limits and any(lo is not None or hi is not None for lo, hi in angle_limits))
    n_j = len(result)
    pts = _GLOBAL_BUFFER_POOL.get("ik_joints", (n_j, 2), np.float64)
    for i, jpt in enumerate(result):
        pts[i, 0] = jpt.x
        pts[i, 1] = jpt.y
    tx, ty = float(target.x), float(target.y)
    rx, ry = float(root.x), float(root.y)
    tol_sq = tolerance * tolerance

    for _ in range(max_iterations):
        dx_t = pts[-1, 0] - tx
        dy_t = pts[-1, 1] - ty
        if dx_t * dx_t + dy_t * dy_t <= tol_sq:
            break

        # Forward reaching: pull end-effector to target
        pts[-1, 0] = tx
        pts[-1, 1] = ty
        for i in range(len(lengths) - 1, -1, -1):
            vx = pts[i, 0] - pts[i + 1, 0]
            vy = pts[i, 1] - pts[i + 1, 1]
            d = math.hypot(vx, vy)
            if d < 1e-9:
                ux, uy = -1.0, 0.0
            else:
                inv_d = 1.0 / d
                ux, uy = vx * inv_d, vy * inv_d
            li = lengths[i]
            pts[i, 0] = pts[i + 1, 0] + ux * li
            pts[i, 1] = pts[i + 1, 1] + uy * li

        # Backward reaching: anchor root back to original position (+ enforce angle constraints)
        pts[0, 0] = rx
        pts[0, 1] = ry
        prev_ang = root_parent_angle
        for i in range(len(lengths)):
            sx = pts[i + 1, 0] - pts[i, 0]
            sy = pts[i + 1, 1] - pts[i, 1]
            if sx * sx + sy * sy < 1e-9:
                world_ang = prev_ang
            else:
                world_ang = math.degrees(math.atan2(sy, sx))
            if has_limits and angle_limits is not None and i < len(angle_limits):
                lo, hi = angle_limits[i]
                local_a = normalize_angle_deg(world_ang - prev_ang)
                world_ang = prev_ang + _clamp_local_deg(local_a, lo, hi)
            rad = math.radians(world_ang)
            li = lengths[i]
            pts[i + 1, 0] = pts[i, 0] + math.cos(rad) * li
            pts[i + 1, 1] = pts[i, 1] + math.sin(rad) * li
            prev_ang = world_ang

    return [Vec2(float(pts[i, 0]), float(pts[i, 1])) for i in range(n_j)]
