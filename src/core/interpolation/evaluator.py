from __future__ import annotations

import math
from typing import Any

from src.core.model.document import Document
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import Layer
from src.core.model.types import CameraState, InterpolationType, Transform2D


def _cubic_bezier_1d(p0: float, p1: float, p2: float, p3: float, t: float) -> float:
    u = 1.0 - t
    return (u * u * u) * p0 + 3 * (u * u) * t * p1 + 3 * u * (t * t) * p2 + (t * t * t) * p3


def apply_easing(
    t: float,
    mode: InterpolationType,
    handles: tuple[float, float, float, float] = (0.42, 0.0, 0.58, 1.0),
    *,
    bounce_count: int = 4,
    bounce_scale: float = 0.50,
    backwards: bool = False,
) -> float:
    """Map normalized time t in [0, 1] according to interpolation mode."""
    t = max(0.0, min(1.0, t))
    if mode == InterpolationType.STEP:
        return 0.0
    if mode == InterpolationType.LINEAR:
        return t
    if mode == InterpolationType.SMOOTH:
        # Smoothstep (cubic Hermite ease-in-out)
        return t * t * (3.0 - 2.0 * t)
    if mode == InterpolationType.BEZIER:
        _, y1, _, y2 = handles
        return _cubic_bezier_1d(0.0, y1, y2, 1.0, t)
    if mode == InterpolationType.EASE_IN:
        return t * t * t
    if mode == InterpolationType.EASE_OUT:
        u = 1.0 - t
        return 1.0 - u * u * u
    if mode == InterpolationType.EASE_IN_OUT:
        return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0
    if mode == InterpolationType.BACK_IN:
        c1 = 1.70158
        c3 = c1 + 1.0
        return c3 * t * t * t - c1 * t * t
    if mode == InterpolationType.BACK_OUT:
        c1 = 1.70158
        c3 = c1 + 1.0
        u = t - 1.0
        return 1.0 + c3 * u * u * u + c1 * u * u
    if mode == InterpolationType.BOUNCE_1:
        if t <= 0.0:
            return 0.0
        if t >= 1.0:
            return 1.0
        # Rising stepped wave bounces from 0 -> 1
        return max(0.0, min(1.0, t + 0.13 * math.sin(t * 8.0 * math.pi)))
    if mode == InterpolationType.BOUNCE_2:
        if t <= 0.0:
            return 0.0
        if t >= 1.0:
            return 1.0
        # Rapid bounces hitting top ceiling & settling at 1.0
        return 1.0 - abs(math.cos(t * 4.5 * math.pi)) * ((1.0 - t) ** 1.15)
    if mode == InterpolationType.BOUNCE_3:
        if t <= 0.0:
            return 0.0
        if t >= 1.0:
            return 1.0
        # Full-amplitude energetic spring oscillation 0 <-> 1
        return 0.5 - 0.5 * math.cos(t * 7.0 * math.pi)
    if mode == InterpolationType.BOUNCE_4:
        if t <= 0.0:
            return 0.0
        if t >= 1.0:
            return 1.0
        # Bounce-In at start, then smooth Ease-Out arch to 1.0
        if t < 0.38:
            u = t / 0.38
            return abs(math.sin(u * 3.0 * math.pi)) * (0.28 * u)
        u = (t - 0.38) / 0.62
        return 1.0 - ((1.0 - u) ** 2.4)
    if mode == InterpolationType.BOUNCE_5:
        if t <= 0.0:
            return 0.0
        if t >= 1.0:
            return 1.0
        # Bounce-In + crisp rise + Bounce-Out at top
        if t < 0.32:
            u = t / 0.32
            return abs(math.sin(u * 2.5 * math.pi)) * (0.26 * u)
        if t < 0.68:
            return (t - 0.32) / 0.36
        u = (t - 0.68) / 0.32
        return 1.0 - abs(math.sin(u * 2.5 * math.pi)) * (0.26 * (1.0 - u))
    if mode == InterpolationType.BOUNCE_6:
        if t <= 0.0:
            return 0.0
        if t >= 1.0:
            return 1.0
        # Smooth Ease-In climb, then small bounces settling at top
        if t < 0.62:
            u = t / 0.62
            return u ** 2.4
        u = (t - 0.62) / 0.38
        return 1.0 - abs(math.sin(u * 3.0 * math.pi)) * (0.28 * (1.0 - u))
    if mode == InterpolationType.BOUNCE:
        if t <= 0.0:
            return 0.0
        if t >= 1.0:
            return 1.0
        u = (1.0 - t) if backwards else t
        b_cnt = max(1, int(bounce_count))
        b_sc = max(0.05, float(bounce_scale))
        res = 1.0 - abs(math.cos(u * b_cnt * math.pi)) * ((1.0 - u) ** 1.6) * (b_sc * 2.0)
        return (1.0 - res) if backwards else res
    if mode == InterpolationType.ELASTIC:
        if t <= 0.0:
            return 0.0
        if t >= 1.0:
            return 1.0
        u = (1.0 - t) if backwards else t
        b_cnt = max(1, int(bounce_count))
        b_sc = max(0.05, float(bounce_scale))
        freq = (b_cnt + 0.5) * math.pi * 2.0
        res = 1.0 - math.exp(-6.0 * u) * math.cos(u * freq) * (b_sc * 1.4)
        return (1.0 - res) if backwards else res
    if mode == InterpolationType.NOISY:
        if t <= 0.0:
            return 0.0
        if t >= 1.0:
            return 1.0
        noise = math.sin(t * 37.0) * 0.08 + math.cos(t * 83.0) * 0.05
        return max(0.0, min(1.0, t + noise))
    if mode == InterpolationType.STAGGER:
        if t <= 0.0:
            return 0.0
        if t >= 1.0:
            return 1.0
        steps = 6
        idx = int(t * steps)
        base = idx / float(steps)
        jitter = 0.08 * (1.0 if idx % 2 == 0 else -1.0) if 0 < idx < steps else 0.0
        return max(0.0, min(1.0, base + jitter))
    return t


def apply_stagger_modifier(raw_t: float, eased_t: float) -> float:
    """Apply Moho-style alternating stepped stagger tremor across a keyframe span."""
    if raw_t <= 0.0:
        return 0.0
    if raw_t >= 1.0:
        return 1.0
    steps = 6
    idx = int(raw_t * steps)
    jitter = 0.08 * (1.0 if idx % 2 == 0 else -1.0) if 0 < idx < steps else 0.0
    return max(0.0, min(1.0, eased_t + jitter))


def evaluate_custom_curve(points: list[tuple[float, float]], t: float) -> float:
    """Evaluate a CapCut-style multi-point easing curve [(t_i, v_i), ...] with smooth Hermite segments."""
    if not points:
        return max(0.0, min(1.0, float(t)))
    pts = sorted(((max(0.0, min(1.0, float(x))), float(y)) for x, y in points), key=lambda p: p[0])
    if len(pts) == 1:
        return pts[0][1]
    tc = max(0.0, min(1.0, float(t)))
    if tc <= pts[0][0]:
        return pts[0][1]
    if tc >= pts[-1][0]:
        return pts[-1][1]
    n = len(pts)
    # Find active segment
    seg = 0
    for i in range(n - 1):
        if pts[i][0] <= tc <= pts[i + 1][0]:
            seg = i
            break
    x0, y0 = pts[seg]
    x1, y1 = pts[seg + 1]
    dx = x1 - x0
    if dx <= 1e-6:
        return y1
    # Compute smooth Fritsch-Carlson / local-extremum-safe slopes
    def _slope(idx: int) -> float:
        if idx == 0:
            d = pts[1][0] - pts[0][0]
            return (pts[1][1] - pts[0][1]) / d if d > 1e-6 else 0.0
        if idx == n - 1:
            d = pts[-1][0] - pts[-2][0]
            return (pts[-1][1] - pts[-2][1]) / d if d > 1e-6 else 0.0
        dl = pts[idx][0] - pts[idx - 1][0]
        dr = pts[idx + 1][0] - pts[idx][0]
        sl = (pts[idx][1] - pts[idx - 1][1]) / dl if dl > 1e-6 else 0.0
        sr = (pts[idx + 1][1] - pts[idx][1]) / dr if dr > 1e-6 else 0.0
        # Zero slope at local peaks/valleys so bounce cusps stay crisp without overshoot
        if sl * sr <= 0.0:
            return 0.0
        return 0.5 * (sl + sr)

    m0 = _slope(seg)
    m1 = _slope(seg + 1)
    u = (tc - x0) / dx
    u2 = u * u
    u3 = u2 * u
    h00 = 2.0 * u3 - 3.0 * u2 + 1.0
    h10 = u3 - 2.0 * u2 + u
    h01 = -2.0 * u3 + 3.0 * u2
    h11 = u3 - u2
    return h00 * y0 + h10 * dx * m0 + h01 * y1 + h11 * dx * m1


def _is_hex_color(val: Any) -> bool:
    return isinstance(val, str) and val.startswith("#") and len(val) in (7, 9)


def _lerp_hex_color(c0: str, c1: str, t: float) -> str:
    try:
        has_a = (len(c0) == 9 or len(c1) == 9)
        if len(c0) == 9:
            a0, r0, g0, b0 = int(c0[1:3], 16), int(c0[3:5], 16), int(c0[5:7], 16), int(c0[7:9], 16)
        else:
            a0, r0, g0, b0 = 255, int(c0[1:3], 16), int(c0[3:5], 16), int(c0[5:7], 16)
        if len(c1) == 9:
            a1, r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16), int(c1[7:9], 16)
        else:
            a1, r1, g1, b1 = 255, int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
        r = max(0, min(255, round(r0 + (r1 - r0) * t)))
        g = max(0, min(255, round(g0 + (g1 - g0) * t)))
        b = max(0, min(255, round(b0 + (b1 - b0) * t)))
        if has_a:
            a = max(0, min(255, round(a0 + (a1 - a0) * t)))
            return f"#{a:02X}{r:02X}{g:02X}{b:02X}"
        return f"#{r:02X}{g:02X}{b:02X}"
    except ValueError:
        return c0


def evaluate_track(track: KeyframeTrack, frame: float) -> Any:
    """Evaluate a KeyframeTrack at an integer or fractional frame (with Cycles, Additive & 2s/3s Intervals)."""
    kfs = track.keyframes
    n_kfs = len(kfs)
    if n_kfs == 0:
        return track.default_value
    iv = track.interval
    if iv > 1:
        frame = float((int(frame) // iv) * iv)
    if frame <= kfs[0].frame:
        return kfs[0].value
    additive_offset = 0.0
    # Check Moho-style per-keyframe Cycle (requires idx_c > 0 and frame > kfs[idx_c].frame).
    if n_kfs > 1 and frame > kfs[1].frame:
        for idx_c in range(n_kfs - 1, 0, -1):
            kc = kfs[idx_c]
            if kc.interpolation == InterpolationType.CYCLE and frame > kc.frame:
                if idx_c < n_kfs - 1 and frame >= kfs[idx_c + 1].frame:
                    continue
                raw_target = kc.cycle_target if kc.cycle_mode == "absolute" else (kc.frame - kc.cycle_target)
                target_f = max(kfs[0].frame, min(kc.frame - 1, int(raw_target)))
                span = kc.frame - target_f
                if span > 0:
                    if kc.cycle_additive and isinstance(kc.value, (int, float)):
                        base_val = evaluate_track(
                            KeyframeTrack(track.property_name, track.default_value, kfs[:idx_c]),
                            float(target_f),
                        )
                        if isinstance(base_val, (int, float)):
                            cycles = int((frame - target_f) // span)
                            additive_offset += cycles * (float(kc.value) - float(base_val))
                    frame = float(target_f) + ((frame - float(target_f)) % float(span))
                break

    last_kf = kfs[-1]
    if frame >= last_kf.frame and additive_offset == 0.0:
        span = last_kf.frame - kfs[0].frame
        lm = track.loop_mode
        if lm == "cycle" and span > 0:
            frame = kfs[0].frame + ((frame - kfs[0].frame) % span)
        elif lm == "pingpong" and span > 0:
            pos = (frame - kfs[0].frame) % (2.0 * span)
            frame = kfs[0].frame + (pos if pos <= span else (2.0 * span - pos))
        elif lm == "additive" and span > 0 and isinstance(kfs[0].value, (int, float)) and isinstance(last_kf.value, (int, float)):
            cycles = int((frame - kfs[0].frame) // span)
            additive_offset = cycles * (float(last_kf.value) - float(kfs[0].value))
            frame = kfs[0].frame + ((frame - kfs[0].frame) % span)
        else:
            return last_kf.value

    # Binary search for the active segment [kfs[i], kfs[i + 1]) in O(log N)
    lo, hi = 0, n_kfs - 1
    while lo < hi - 1:
        mid = (lo + hi) >> 1
        if kfs[mid].frame <= frame:
            lo = mid
        else:
            hi = mid
    if lo < n_kfs - 1:
        k0 = kfs[lo]
        k1 = kfs[lo + 1]
        if k0.frame <= frame < k1.frame:
            hold = k0.hold_duration if k0.hold_duration > 0 else 0
            k_iv = k0.interval
            eff_frame = float(k0.frame + ((int(frame - k0.frame) // k_iv) * k_iv)) if k_iv > 1 else frame
            if k0.interpolation == InterpolationType.STEP or k1.frame == k0.frame or eff_frame <= k0.frame + hold:
                return k0.value + additive_offset if isinstance(k0.value, (int, float)) else k0.value
            is_color_pair = _is_hex_color(k0.value) and _is_hex_color(k1.value)
            # Non-numeric, non-color values (e.g., SwitchLayer child IDs) always step
            if not is_color_pair and (not isinstance(k0.value, (int, float)) or not isinstance(k1.value, (int, float))):
                return k0.value
            start_f = k0.frame + hold
            denom = max(1e-6, float(k1.frame - start_f))
            raw_t = max(0.0, min(1.0, (eff_frame - start_f) / denom))
            c_curve = k0.custom_curve
            if c_curve and len(c_curve) >= 2:
                eased_t = evaluate_custom_curve(c_curve, raw_t)
            else:
                eased_t = apply_easing(
                    raw_t,
                    k0.interpolation,
                    k0.bezier_handles,
                    bounce_count=k0.bounce_count,
                    bounce_scale=k0.bounce_scale,
                    backwards=bool(k0.backwards),
                )
            if k0.stagger and k0.interpolation != InterpolationType.STAGGER:
                eased_t = apply_stagger_modifier(raw_t, eased_t)
            if is_color_pair:
                return _lerp_hex_color(k0.value, k1.value, eased_t)
            return float(k0.value) + (float(k1.value) - float(k0.value)) * eased_t + additive_offset

    return kfs[-1].value + additive_offset if isinstance(kfs[-1].value, (int, float)) else kfs[-1].value


def get_motion_key_frames(layer: Layer) -> list[int]:
    """Return sorted keyframe frames where layer X or Y position is keyframed."""
    frames: set[int] = set()
    for key in ("x", "y"):
        tr = layer.tracks.get(key)
        if tr:
            frames.update(tr.keyframe_frames())
    return sorted(frames)


def _evaluate_layer_xy(layer: Layer, frame: float, xy_frames: list[int] | None = None) -> tuple[float, float]:
    """Evaluate layer (x, y) including Bezier motion handles and timing spacing."""
    tr_x = layer.tracks.get("x")
    tr_y = layer.tracks.get("y")
    x_val = float(evaluate_track(tr_x, frame)) if tr_x is not None else 0.0
    y_val = float(evaluate_track(tr_y, frame)) if tr_y is not None else 0.0

    has_handles = bool(layer.motion_handles)
    has_timing = bool(getattr(layer, "motion_timing", None))
    if has_handles or has_timing:
        if xy_frames is None:
            xy_frames = get_motion_key_frames(layer)
        if len(xy_frames) >= 2:
            for i in range(len(xy_frames) - 1):
                f0, f1 = xy_frames[i], xy_frames[i + 1]
                in_h = has_handles and f0 in layer.motion_handles
                in_t = has_timing and f0 in layer.motion_timing
                if f0 <= frame <= f1 and (in_h or in_t) and f1 > f0:
                    x0 = float(evaluate_track(tr_x, float(f0))) if tr_x else 0.0
                    y0 = float(evaluate_track(tr_y, float(f0))) if tr_y else 0.0
                    x1 = float(evaluate_track(tr_x, float(f1))) if tr_x else 0.0
                    y1 = float(evaluate_track(tr_y, float(f1))) if tr_y else 0.0
                    raw_t = (frame - f0) / (f1 - f0)
                    mode = InterpolationType.LINEAR
                    k_ease = None
                    if tr_x:
                        kx = next((k for k in tr_x.keyframes if k.frame == f0), None)
                        if kx is not None and kx.interpolation != InterpolationType.LINEAR:
                            mode = kx.interpolation
                            k_ease = kx
                    if k_ease is None and tr_y:
                        ky = next((k for k in tr_y.keyframes if k.frame == f0), None)
                        if ky is not None and ky.interpolation != InterpolationType.LINEAR:
                            mode = ky.interpolation
                            k_ease = ky
                    if k_ease is not None and k_ease.custom_curve and len(k_ease.custom_curve) >= 2:
                        t = evaluate_custom_curve(k_ease.custom_curve, raw_t)
                    elif k_ease is not None:
                        t = apply_easing(
                            raw_t,
                            mode,
                            k_ease.bezier_handles,
                            bounce_count=k_ease.bounce_count,
                            bounce_scale=k_ease.bounce_scale,
                            backwards=bool(k_ease.backwards),
                        )
                    else:
                        t = apply_easing(raw_t, mode)
                    if k_ease is not None and k_ease.stagger and mode != InterpolationType.STAGGER:
                        t = apply_stagger_modifier(raw_t, t)
                    if in_t and 0.0 < t < 1.0:
                        gamma = max(0.12, min(8.0, float(layer.motion_timing[f0])))
                        t = t ** gamma
                    if in_h:
                        dx1, dy1, dx2, dy2 = layer.motion_handles[f0]
                        x_val = _cubic_bezier_1d(x0, x0 + dx1, x1 + dx2, x1, t)
                        y_val = _cubic_bezier_1d(y0, y0 + dy1, y1 + dy2, y1, t)
                    else:
                        x_val = x0 + (x1 - x0) * t
                        y_val = y0 + (y1 - y0) * t
                    break
    return x_val, y_val


def evaluate_layer_transform(layer: Layer, frame: float) -> Transform2D:
    """Evaluate a layer's Transform2D (including 3D Z-depth, Pitch, Yaw, Bezier Motion Path, and Auto-Orient) at the given frame."""
    tracks = layer.tracks
    orient = bool(getattr(layer, "orient_to_motion_path", False))
    use_motion = orient or bool(layer.motion_handles) or bool(getattr(layer, "motion_timing", None))
    xy_frames = get_motion_key_frames(layer) if use_motion else None
    if xy_frames is None:
        tx = tracks.get("x")
        ty = tracks.get("y")
        x_val = float(evaluate_track(tx, frame)) if (tx is not None and tx.keyframes) else (float(tx.default_value) if tx is not None else 0.0)
        y_val = float(evaluate_track(ty, frame)) if (ty is not None and ty.keyframes) else (float(ty.default_value) if ty is not None else 0.0)
    else:
        x_val, y_val = _evaluate_layer_xy(layer, frame, xy_frames)

    tr_rot = tracks.get("rotation")
    rot_val = float(evaluate_track(tr_rot, frame)) if (tr_rot is not None and tr_rot.keyframes) else (float(tr_rot.default_value) if tr_rot is not None else 0.0)

    if orient and xy_frames and len(xy_frames) >= 2:
        f_min, f_max = float(xy_frames[0]), float(xy_frames[-1])
        fc = max(f_min, min(f_max, float(frame)))
        dx = dy = 0.0
        for eps in (0.25, 0.75, 2.0):
            fa = max(f_min, fc - eps)
            fb = min(f_max, fc + eps)
            if fb - fa <= 1e-4:
                continue
            xa, ya = _evaluate_layer_xy(layer, fa, xy_frames)
            xb, yb = _evaluate_layer_xy(layer, fb, xy_frames)
            dx, dy = xb - xa, yb - ya
            if math.hypot(dx, dy) > 1e-3:
                break
        if math.hypot(dx, dy) > 1e-3:
            tr_off = tracks.get("orient_angle_offset")
            off_val = (
                float(evaluate_track(tr_off, frame))
                if (tr_off is not None and tr_off.keyframes)
                else float(getattr(layer, "orient_angle_offset", 0.0))
            )
            rot_val = math.degrees(math.atan2(dy, dx)) + off_val

    tz = tracks.get("z")
    trx = tracks.get("rotate_x")
    try_ = tracks.get("rotate_y")
    tsx = tracks.get("scale_x")
    tsy = tracks.get("scale_y")
    top = tracks.get("opacity")
    return Transform2D(
        x=x_val,
        y=y_val,
        z=float(evaluate_track(tz, frame)) if (tz is not None and tz.keyframes) else (float(tz.default_value) if tz is not None else 0.0),
        rotation=rot_val,
        rotate_x=float(evaluate_track(trx, frame)) if (trx is not None and trx.keyframes) else (float(trx.default_value) if trx is not None else 0.0),
        rotate_y=float(evaluate_track(try_, frame)) if (try_ is not None and try_.keyframes) else (float(try_.default_value) if try_ is not None else 0.0),
        scale_x=float(evaluate_track(tsx, frame)) if (tsx is not None and tsx.keyframes) else (float(tsx.default_value) if tsx is not None else 1.0),
        scale_y=float(evaluate_track(tsy, frame)) if (tsy is not None and tsy.keyframes) else (float(tsy.default_value) if tsy is not None else 1.0),
        opacity=float(evaluate_track(top, frame)) if (top is not None and top.keyframes) else (float(top.default_value) if top is not None else 1.0),
    )


def smooth_layer_motion_path(layer: Layer) -> bool:
    """Convert all motion path segments of a layer into smooth Catmull-Rom Bezier curves."""
    xy_frames = get_motion_key_frames(layer)
    if len(xy_frames) < 2:
        return False
    tr_x = layer.tracks.get("x")
    tr_y = layer.tracks.get("y")
    pts = [
        (
            float(evaluate_track(tr_x, float(f))) if tr_x else 0.0,
            float(evaluate_track(tr_y, float(f))) if tr_y else 0.0,
        )
        for f in xy_frames
    ]
    n = len(pts)
    for i in range(n - 1):
        f0 = xy_frames[i]
        p_prev = pts[max(0, i - 1)]
        p0 = pts[i]
        p1 = pts[i + 1]
        p_next = pts[min(n - 1, i + 2)]
        if n == 2:
            # Gentle S-arc for 2-keyframe path so it is immediately curved & editable
            vx, vy = p1[0] - p0[0], p1[1] - p0[1]
            nx, ny = -vy * 0.22, vx * 0.22
            dx1, dy1 = vx / 3.0 + nx, vy / 3.0 + ny
            dx2, dy2 = -vx / 3.0 + nx, -vy / 3.0 + ny
        else:
            dx1 = (p1[0] - p_prev[0]) / 6.0
            dy1 = (p1[1] - p_prev[1]) / 6.0
            dx2 = -(p_next[0] - p0[0]) / 6.0
            dy2 = -(p_next[1] - p0[1]) / 6.0
        layer.motion_handles[f0] = (dx1, dy1, dx2, dy2)
    return True


def evaluate_camera(doc: Document, frame: float) -> CameraState:
    """Evaluate the 2D/3D CameraState at the given frame."""
    def _cval(key: str, default: float) -> float:
        tr = doc.camera_tracks.get(key)
        return float(evaluate_track(tr, frame)) if tr is not None else default

    cx = _cval("x", 0.0)
    cy = _cval("y", 0.0)
    rot = _cval("rotation", 0.0)
    noise_amp = _cval("noise_amp", 0.0)
    if noise_amp > 1e-4:
        cx += (math.sin(frame * 1.7) * 0.6 + math.sin(frame * 4.3) * 0.4) * noise_amp
        cy += (math.cos(frame * 1.4) * 0.6 + math.cos(frame * 3.9) * 0.4) * noise_amp
        rot += math.sin(frame * 2.1) * noise_amp * 0.06

    return CameraState(
        x=cx,
        y=cy,
        zoom=max(0.001, _cval("zoom", 1.0)),
        rotation=rot,
        pitch_x=_cval("pitch_x", 0.0),
        yaw_y=_cval("yaw_y", 0.0),
    )
