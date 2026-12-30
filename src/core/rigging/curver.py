from __future__ import annotations

import math
from dataclasses import dataclass

from src.core.interpolation.evaluator import evaluate_track
from src.core.math.vec2 import Vec2
from src.core.model.layers import VectorLayer
from src.core.model.shapes import VectorPath, VectorPoint
from src.core.rigging.solver import BoneWorldPose, deform_point_with_bones


@dataclass
class CurverSample:
    pos: Vec2
    normal: Vec2
    arc_len: float
    s_norm: float
    width: float = 1.0
    param_u: float = 0.0


def _eval_cubic(p0: Vec2, c1: Vec2, c2: Vec2, p1: Vec2, t: float) -> Vec2:
    u = 1.0 - t
    return (
        p0 * (u * u * u)
        + c1 * (3.0 * u * u * t)
        + c2 * (3.0 * u * t * t)
        + p1 * (t * t * t)
    )


def _eval_cubic_deriv(p0: Vec2, c1: Vec2, c2: Vec2, p1: Vec2, t: float) -> Vec2:
    u = 1.0 - t
    return (
        (c1 - p0) * (3.0 * u * u)
        + (c2 - c1) * (6.0 * u * t)
        + (p1 - c2) * (3.0 * t * t)
    )


def sample_curver_path(
    vpath: VectorPath,
    point_tracks: dict | None = None,
    frame: float = 0.0,
    rest_poses: dict[str, BoneWorldPose] | None = None,
    curr_poses: dict[str, BoneWorldPose] | None = None,
    samples_per_seg: int = 16,
    use_rest: bool = False,
) -> list[CurverSample]:
    """Sample a Curver VectorPath into arc-length-parameterized frames with normals and widths."""
    pts = vpath.points
    n = len(pts)
    if n < 2:
        return []

    eval_f = 0.0 if use_rest else frame

    def _pt_pos(idx: int) -> Vec2:
        pt = pts[idx]
        if use_rest:
            return pt.pos
        px, py = pt.pos.x, pt.pos.y
        if point_tracks:
            tx = point_tracks.get(f"{vpath.id}:{idx}:x")
            ty = point_tracks.get(f"{vpath.id}:{idx}:y")
            if tx is not None:
                px = float(evaluate_track(tx, frame))
            if ty is not None:
                py = float(evaluate_track(ty, frame))
        if rest_poses and curr_poses and pt.bone_weights:
            return deform_point_with_bones(VectorPoint(Vec2(px, py), bone_weights=pt.bone_weights), rest_poses, curr_poses)
        return Vec2(px, py)

    sw_mult = 1.0
    if not use_rest and point_tracks:
        sw_tr = point_tracks.get(f"{vpath.id}:stroke_width")
        if sw_tr is not None and vpath.style.stroke_width > 1e-4:
            sw_mult = max(0.1, float(evaluate_track(sw_tr, frame)) / vpath.style.stroke_width)

    def _pt_width(idx: int) -> float:
        pt = pts[idx]
        if use_rest:
            return pt.width
        w = pt.width
        if point_tracks:
            tw = point_tracks.get(f"{vpath.id}:{idx}:width")
            if tw is not None:
                w = float(evaluate_track(tw, frame))
        return max(0.03, w * sw_mult)

    curv_tr = point_tracks.get(f"{vpath.id}:curvature") if point_tracks else None
    curvature = max(0.0, min(1.0, float(evaluate_track(curv_tr, eval_f)))) if curv_tr is not None else None

    pos_list = [_pt_pos(i) for i in range(n)]
    w_list = [_pt_width(i) for i in range(n)]

    def _handle_pt(pt: VectorPoint, idx: int, kind: str, q_pos: Vec2) -> Vec2:
        raw_h = pt.handle_in if kind == "hin" else pt.handle_out
        if raw_h is None:
            return q_pos
        hx, hy = raw_h.x, raw_h.y
        if point_tracks and not use_rest:
            tdx = point_tracks.get(f"{vpath.id}:{idx}:{kind}_dx")
            tdy = point_tracks.get(f"{vpath.id}:{idx}:{kind}_dy")
            if tdx is not None:
                hx = pt.pos.x + float(evaluate_track(tdx, frame))
            if tdy is not None:
                hy = pt.pos.y + float(evaluate_track(tdy, frame))
        return Vec2(hx, hy) + (q_pos - pt.pos)

    raw_pts: list[tuple[Vec2, Vec2, float, float]] = []
    limit = n if vpath.closed else n - 1
    last_tang = Vec2(1.0, 0.0)
    for i in range(limit):
        j = (i + 1) % n
        p0, p1 = pts[i], pts[j]
        q0, q1 = pos_list[i], pos_list[j]
        w0, w1 = w_list[i], w_list[j]
        use_cubic = False
        c1, c2 = q0, q1
        if curvature is not None and n >= 3:
            prev_p = pos_list[(i - 1) % n] if (vpath.closed or i > 0) else q0
            next_p = pos_list[(j + 1) % n] if (vpath.closed or j + 1 < n) else q1
            k = 0.25 * curvature
            c1 = q0 + (q1 - prev_p) * k
            c2 = q1 - (next_p - q0) * k
            use_cubic = True
        elif p0.handle_out is not None or p1.handle_in is not None:
            c1 = _handle_pt(p0, i, "hout", q0) if p0.handle_out is not None else q0
            c2 = _handle_pt(p1, j, "hin", q1) if p1.handle_in is not None else q1
            use_cubic = True

        chord_t = (q1 - q0).normalized()
        if chord_t.length() > 1e-4:
            last_tang = chord_t

        steps = max(2, samples_per_seg)
        for s in range(steps):
            t = s / steps
            if use_cubic:
                pos = _eval_cubic(q0, c1, c2, q1, t)
                tang = _eval_cubic_deriv(q0, c1, c2, q1, t)
                if tang.length() < 1e-4:
                    tang = last_tang
                else:
                    tang = tang.normalized()
                    last_tang = tang
            else:
                pos = q0.lerp(q1, t)
                tang = last_tang
            raw_pts.append((pos, tang, w0 + (w1 - w0) * t, float(i) + t))

    end_idx = 0 if vpath.closed else -1
    raw_pts.append((pos_list[end_idx], last_tang, w_list[end_idx], float(limit)))

    arc = 0.0
    arcs = [0.0]
    for i in range(1, len(raw_pts)):
        arc += raw_pts[i][0].distance_to(raw_pts[i - 1][0])
        arcs.append(arc)
    total_len = max(1e-4, arc)

    out: list[CurverSample] = []
    for i, (pos, tang, width, pu) in enumerate(raw_pts):
        norm = Vec2(-tang.y, tang.x)
        out.append(CurverSample(pos=pos, normal=norm, arc_len=arcs[i], s_norm=arcs[i] / total_len, width=width, param_u=pu))
    return out


def _lerp_normal_safe(n0: Vec2, n1: Vec2, t: float) -> Vec2:
    nv = n0.lerp(n1, t)
    if nv.length_squared() < 1e-8:
        return n0 if n0.length_squared() >= 1e-8 else Vec2(0.0, 1.0)
    return nv.normalized()


def _interp_sample(samples: list[CurverSample], target_u: float, by_arc: bool = False, by_param: bool = False) -> CurverSample:
    if not samples:
        return CurverSample(Vec2(), Vec2(0.0, 1.0), 0.0, 0.0, 1.0, 0.0)
    if by_param:
        if target_u <= samples[0].param_u:
            return samples[0]
        if target_u >= samples[-1].param_u:
            return samples[-1]
        for i in range(len(samples) - 1):
            a, b = samples[i], samples[i + 1]
            if a.param_u <= target_u <= b.param_u:
                span = max(1e-6, b.param_u - a.param_u)
                t = (target_u - a.param_u) / span
                return CurverSample(
                    pos=a.pos.lerp(b.pos, t),
                    normal=_lerp_normal_safe(a.normal, b.normal, t),
                    arc_len=a.arc_len + (b.arc_len - a.arc_len) * t,
                    s_norm=a.s_norm + (b.s_norm - a.s_norm) * t,
                    width=a.width + (b.width - a.width) * t,
                    param_u=target_u,
                )
        return samples[-1]
    if by_arc:
        if target_u <= samples[0].arc_len:
            return samples[0]
        if target_u >= samples[-1].arc_len:
            return samples[-1]
        for i in range(len(samples) - 1):
            a, b = samples[i], samples[i + 1]
            if a.arc_len <= target_u <= b.arc_len:
                span = max(1e-6, b.arc_len - a.arc_len)
                t = (target_u - a.arc_len) / span
                return CurverSample(
                    pos=a.pos.lerp(b.pos, t),
                    normal=_lerp_normal_safe(a.normal, b.normal, t),
                    arc_len=target_u,
                    s_norm=a.s_norm + (b.s_norm - a.s_norm) * t,
                    width=a.width + (b.width - a.width) * t,
                )
        return samples[-1]

    target_u = max(0.0, min(1.0, target_u))
    for i in range(len(samples) - 1):
        a, b = samples[i], samples[i + 1]
        if a.s_norm <= target_u <= b.s_norm:
            span = max(1e-6, b.s_norm - a.s_norm)
            t = (target_u - a.s_norm) / span
            return CurverSample(
                pos=a.pos.lerp(b.pos, t),
                normal=_lerp_normal_safe(a.normal, b.normal, t),
                arc_len=a.arc_len + (b.arc_len - a.arc_len) * t,
                s_norm=target_u,
                width=a.width + (b.width - a.width) * t,
            )
    return samples[-1]


def deform_point_by_curver_pairs(
    pt: Vec2,
    curver_pairs: list[tuple[list[CurverSample], list[CurverSample], bool] | tuple[list[CurverSample], list[CurverSample], bool, float]],
) -> Vec2:
    """Deform a 2D point using the nearest Curver spline in curver_pairs within its influence ribbon."""
    if not curver_pairs:
        return pt
    best_dist_sq = float("inf")
    best_pair = None
    best_proj: CurverSample | None = None
    best_perp = 0.0

    for item in curver_pairs:
        if len(item) >= 4:
            rest_s, curr_s, comp, half_w = item[0], item[1], item[2], float(item[3])
        else:
            rest_s, curr_s, comp = item[0], item[1], item[2]
            half_w = 70.0
        if len(rest_s) < 2 or len(curr_s) < 2:
            continue
        for i in range(len(rest_s) - 1):
            a, b = rest_s[i], rest_s[i + 1]
            ab = b.pos - a.pos
            ab_len = ab.length()
            ab_len_sq = ab_len * ab_len
            t = 0.0 if ab_len_sq < 1e-6 else max(0.0, min(1.0, (pt - a.pos).dot(ab) / ab_len_sq))
            proj_pos = a.pos.lerp(b.pos, t)
            d = (pt - proj_pos).length()
            d_sq = d * d
            if d_sq < best_dist_sq:
                best_dist_sq = d_sq
                best_pair = (rest_s, curr_s, comp, half_w)
                n_vec = _lerp_normal_safe(a.normal, b.normal, t)
                best_proj = CurverSample(
                    pos=proj_pos,
                    normal=n_vec,
                    arc_len=a.arc_len + (b.arc_len - a.arc_len) * t,
                    s_norm=a.s_norm + (b.s_norm - a.s_norm) * t,
                    width=a.width + (b.width - a.width) * t,
                    param_u=a.param_u + (b.param_u - a.param_u) * t,
                )
                best_perp = (pt - proj_pos).dot(n_vec)

    if best_pair is None or best_proj is None:
        return pt
    _rest_s, curr_s, comp, half_w = best_pair
    inf_r = max(10.0, half_w * max(0.03, best_proj.width))
    dist = math.sqrt(best_dist_sq)
    if dist >= inf_r:
        return pt

    if comp:
        dst = _interp_sample(curr_s, best_proj.param_u, by_param=True)
    else:
        dst = _interp_sample(curr_s, best_proj.arc_len, by_arc=True)
    w_ratio = dst.width / max(0.1, best_proj.width)
    deformed = dst.pos + dst.normal * (best_perp * w_ratio)
    inner_r = 0.78 * inf_r
    if dist <= inner_r:
        return deformed
    u = max(0.0, min(1.0, (dist - inner_r) / max(1e-4, inf_r - inner_r)))
    alpha = 1.0 - (3.0 * u * u - 2.0 * u * u * u)
    return pt.lerp(deformed, alpha)


def build_curver_pairs_for_layer(
    curver_layer: VectorLayer,
    frame: float,
    rest_poses: dict[str, BoneWorldPose] | None = None,
    curr_poses: dict[str, BoneWorldPose] | None = None,
) -> list[tuple[list[CurverSample], list[CurverSample], bool, float]]:
    pairs: list[tuple[list[CurverSample], list[CurverSample], bool, float]] = []
    half_w = max(20.0, float(getattr(curver_layer, "curver_width", 140.0))) * 0.5
    for vp in curver_layer.paths:
        rest_s = sample_curver_path(vp, point_tracks=curver_layer.point_tracks, frame=0.0, use_rest=True)
        curr_s = sample_curver_path(
            vp,
            point_tracks=curver_layer.point_tracks,
            frame=frame,
            rest_poses=rest_poses,
            curr_poses=curr_poses,
            use_rest=False,
        )
        if len(rest_s) >= 2 and len(curr_s) >= 2:
            pairs.append((rest_s, curr_s, curver_layer.compressible_curver, half_w))
    return pairs
