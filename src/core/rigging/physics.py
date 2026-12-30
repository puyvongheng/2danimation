from __future__ import annotations

import math
from dataclasses import dataclass

from src.core.interpolation.evaluator import evaluate_layer_transform
from src.core.model.layers import GroupLayer, Layer


@dataclass
class PhysicsOffset:
    dx: float = 0.0
    dy: float = 0.0
    drot: float = 0.0


def simulate_physics_group(
    group: GroupLayer,
    frame: float,
    floor_y: float = 620.0,
) -> dict[str, PhysicsOffset]:
    """Deterministic 2D gravity, floor bounce, and body-to-body collision for a Physics GroupLayer."""
    if not group.physics_enabled or frame <= 0.0:
        return {}

    bodies = [c for c in group.children if c.visible and c.physics_mode in ("dynamic", "static")]
    if not bodies:
        return {}

    steps = min(240, max(1, int(round(frame))))
    pos: dict[str, list[float]] = {}
    vel: dict[str, list[float]] = {}
    rest: dict[str, tuple[float, float]] = {}
    radii: dict[str, float] = {}

    for b in bodies:
        tf = evaluate_layer_transform(b, 0.0)
        rest[b.id] = (tf.x, tf.y)
        pos[b.id] = [tf.x, tf.y]
        vel[b.id] = [0.0, 0.0]
        radii[b.id] = 32.0

    grav = group.physics_gravity
    for _step in range(steps):
        for b in bodies:
            if b.physics_mode != "dynamic":
                continue
            vel[b.id][1] += grav
            pos[b.id][0] += vel[b.id][0]
            pos[b.id][1] += vel[b.id][1]
            # Floor bounce
            r = radii[b.id]
            if pos[b.id][1] + r > floor_y:
                pos[b.id][1] = floor_y - r
                vel[b.id][1] = -vel[b.id][1] * b.physics_bounce
                vel[b.id][0] *= 0.92
                if abs(vel[b.id][1]) < 0.8:
                    vel[b.id][1] = 0.0

        # Pairwise circle collision between bodies
        n = len(bodies)
        for i in range(n):
            for j in range(i + 1, n):
                a, b = bodies[i], bodies[j]
                if a.physics_mode == "static" and b.physics_mode == "static":
                    continue
                ax, ay = pos[a.id]
                bx, by = pos[b.id]
                dx, dy = bx - ax, by - ay
                min_d = radii[a.id] + radii[b.id]
                d_sq = dx * dx + dy * dy
                if 1e-6 < d_sq < min_d * min_d:
                    d = math.sqrt(d_sq)
                    nx, ny = dx / d, dy / d
                    overlap = min_d - d
                    if a.physics_mode == "dynamic" and b.physics_mode == "dynamic":
                        pos[a.id][0] -= nx * overlap * 0.5
                        pos[a.id][1] -= ny * overlap * 0.5
                        pos[b.id][0] += nx * overlap * 0.5
                        pos[b.id][1] += ny * overlap * 0.5
                        vn = (vel[b.id][0] - vel[a.id][0]) * nx + (vel[b.id][1] - vel[a.id][1]) * ny
                        if vn < 0:
                            imp = -(1.0 + min(a.physics_bounce, b.physics_bounce)) * vn * 0.5
                            vel[a.id][0] -= imp * nx
                            vel[a.id][1] -= imp * ny
                            vel[b.id][0] += imp * nx
                            vel[b.id][1] += imp * ny
                    elif a.physics_mode == "dynamic":
                        pos[a.id][0] -= nx * overlap
                        pos[a.id][1] -= ny * overlap
                        vn = vel[a.id][0] * nx + vel[a.id][1] * ny
                        if vn > 0:
                            vel[a.id][0] -= (1.0 + a.physics_bounce) * vn * nx
                            vel[a.id][1] -= (1.0 + a.physics_bounce) * vn * ny
                    else:
                        pos[b.id][0] += nx * overlap
                        pos[b.id][1] += ny * overlap
                        vn = vel[b.id][0] * nx + vel[b.id][1] * ny
                        if vn < 0:
                            vel[b.id][0] -= (1.0 + b.physics_bounce) * vn * nx
                            vel[b.id][1] -= (1.0 + b.physics_bounce) * vn * ny

    return {
        b.id: PhysicsOffset(
            dx=pos[b.id][0] - rest[b.id][0],
            dy=pos[b.id][1] - rest[b.id][1],
            drot=vel[b.id][0] * 2.5,
        )
        for b in bodies
        if b.physics_mode == "dynamic"
    }
