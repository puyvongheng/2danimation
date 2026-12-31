from __future__ import annotations

import math
from collections import OrderedDict
from dataclasses import dataclass, field

from src.core.interpolation.evaluator import evaluate_layer_transform, evaluate_track
from src.core.math.ik import solve_fabrik, solve_two_bone_ik
from src.core.math.vec2 import Vec2, normalize_angle_deg
from src.core.model.bones import Bone
from src.core.model.layers import BoneLayer, Layer, VectorLayer
from src.core.model.shapes import VectorPoint


@dataclass
class BoneWorldPose:
    """World-space pose of a single bone at a given frame."""

    bone: Bone
    origin: Vec2
    tip: Vec2
    world_angle: float
    stretch: float = 1.0
    squash_y: float = 1.0
    flip_h: bool = False
    flip_v: bool = False
    cos_w: float = field(init=False, repr=False)
    sin_w: float = field(init=False, repr=False)

    def __post_init__(self) -> None:
        rad = math.radians(self.world_angle)
        object.__setattr__(self, "cos_w", math.cos(rad))
        object.__setattr__(self, "sin_w", math.sin(rad))


from src.core.math.ik import clamp_angle_deg as _clamp_angle_deg


def _clamp_angle(angle: float, min_angle: float | None, max_angle: float | None) -> float:
    return _clamp_angle_deg(angle, min_angle, max_angle)


def _get_bone_raw_angle(
    bone_layer: BoneLayer,
    bone_id: str,
    frame: float,
    bone_map: dict[str, Bone] | None = None,
) -> float:
    bone = bone_map.get(bone_id) if bone_map is not None else bone_layer.get_bone(bone_id)
    if bone is None:
        return 0.0
    ta = bone_layer.bone_tracks.get(f"{bone.id}:angle")
    raw = float(evaluate_track(ta, frame)) if (ta is not None and ta.keyframes) else bone.angle
    return _clamp_angle_deg(raw, bone.min_angle, bone.max_angle)


def evaluate_smart_bone_overrides(
    bone_layer: BoneLayer,
    frame: float,
    extra_angle_offsets: dict[str, float] | None = None,
) -> tuple[dict[str, str], dict[str, dict[str, float]], dict[str, float]]:
    """Evaluate SmartBoneActions at frame -> (switch_overrides, layer_prop_deltas, bone_angle_deltas)."""
    switch_overrides: dict[str, str] = {}
    layer_deltas: dict[str, dict[str, float]] = {}
    bone_deltas: dict[str, float] = {}

    for sa in bone_layer.smart_actions:
        ang = _get_bone_raw_angle(bone_layer, sa.bone_id, frame)
        if extra_angle_offsets and sa.bone_id in extra_angle_offsets:
            b_obj = next((b for b in bone_layer.bones if b.id == sa.bone_id), None)
            ang = _clamp_angle(
                ang + float(extra_angle_offsets[sa.bone_id]),
                b_obj.min_angle if b_obj else None,
                b_obj.max_angle if b_obj else None,
            )
        span = sa.max_angle - sa.min_angle
        t = 0.0 if abs(span) < 1e-4 else max(0.0, min(1.0, (ang - sa.min_angle) / span))
        if sa.target_type == "switch" and sa.switch_ids:
            idx = min(len(sa.switch_ids) - 1, int(t * len(sa.switch_ids)))
            if t > 1e-4 or sa.target_id not in switch_overrides:
                switch_overrides[sa.target_id] = sa.switch_ids[idx]
        elif sa.target_type == "layer_prop" and sa.target_id and sa.prop_name:
            val = sa.val_min + (sa.val_max - sa.val_min) * t
            ld = layer_deltas.setdefault(sa.target_id, {})
            ld[sa.prop_name] = ld.get(sa.prop_name, 0.0) + val
        elif sa.target_type == "bone_angle" and sa.target_id:
            val = sa.val_min + (sa.val_max - sa.val_min) * t
            bone_deltas[sa.target_id] = bone_deltas.get(sa.target_id, 0.0) + val
        for ob_id, d_ang in getattr(sa, "bone_angle_deltas", {}).items():
            if ob_id != sa.bone_id and abs(d_ang) > 1e-4:
                bone_deltas[ob_id] = bone_deltas.get(ob_id, 0.0) + d_ang * t
        for lid, pmap in getattr(sa, "layer_prop_deltas", {}).items():
            if t <= 1e-4:
                continue
            ld = layer_deltas.setdefault(lid, {})
            for pname, delta_v in pmap.items():
                ld[pname] = ld.get(pname, 0.0) + float(delta_v) * t
        if t >= 0.5:
            for sw_id, child_id in getattr(sa, "switch_deltas", {}).items():
                if child_id:
                    switch_overrides[sw_id] = child_id

    return switch_overrides, layer_deltas, bone_deltas


def evaluate_smart_bone_point_deltas(
    bone_layer: BoneLayer,
    frame: float,
    extra_angle_offsets: dict[str, float] | None = None,
) -> dict[str, dict[str, Vec2]]:
    """Evaluate SmartBoneActions point morph deltas -> {vector_layer_id: {'path_id:pt_idx': Vec2(dx, dy)}}."""
    out: dict[str, dict[str, Vec2]] = {}
    for sa in bone_layer.smart_actions:
        if not sa.point_deltas:
            continue
        ang = _get_bone_raw_angle(bone_layer, sa.bone_id, frame)
        if extra_angle_offsets and sa.bone_id in extra_angle_offsets:
            b_obj = next((b for b in bone_layer.bones if b.id == sa.bone_id), None)
            ang = _clamp_angle(
                ang + float(extra_angle_offsets[sa.bone_id]),
                b_obj.min_angle if b_obj else None,
                b_obj.max_angle if b_obj else None,
            )
        span = sa.max_angle - sa.min_angle
        t = 0.0 if abs(span) < 1e-4 else max(0.0, min(1.0, (ang - sa.min_angle) / span))
        if t <= 1e-4:
            continue
        for lid, pmap in sa.point_deltas.items():
            dst = out.setdefault(lid, {})
            for key, dxy in pmap.items():
                if len(dxy) >= 2:
                    prev = dst.get(key, Vec2(0.0, 0.0))
                    dst[key] = prev + Vec2(dxy[0] * t, dxy[1] * t)
    return out


def compute_audio_bone_angle_offsets(doc, bone_layer_id: str, frame: float) -> dict[str, float]:
    """Compute per-bone angle offsets (degrees) driven by AudioVisualizerLayer beat bindings."""
    if doc is None:
        return {}
    from src.core.model.layers import AudioVisualizerLayer
    offsets: dict[str, float] = {}

    def _walk(layers) -> None:
        for lyr in layers:
            if isinstance(lyr, AudioVisualizerLayer) and getattr(lyr, "visible", True) and getattr(lyr, "bone_bindings", None):
                cs = getattr(lyr, "clip_start_frame", 0)
                ce = getattr(lyr, "clip_end_frame", 0)
                if (cs > 0 and frame < cs) or (ce > 0 and frame > ce):
                    continue
                if not lyr.spectrum_frames:
                    continue
                f_idx = int(round(frame)) - int(getattr(lyr, "start_frame", 0))
                if not (0 <= f_idx < len(lyr.spectrum_frames)):
                    continue
                bands = lyr.spectrum_frames[f_idx]
                n_b = len(bands)
                if n_b == 0:
                    continue
                sens = max(0.1, float(getattr(lyr, "sensitivity", 1.4)))
                for bind in lyr.bone_bindings:
                    if bind.get("bone_layer_id") != bone_layer_id:
                        continue
                    bid = bind.get("bone_id")
                    if not bid:
                        continue
                    b_kind = str(bind.get("band", "bass"))
                    if b_kind == "bass":
                        sl = bands[: max(1, n_b // 4)]
                    elif b_kind == "mid":
                        sl = bands[max(1, n_b // 4) : max(2, (n_b * 2) // 3)]
                    elif b_kind == "treble":
                        sl = bands[max(2, (n_b * 2) // 3) :]
                    else:
                        sl = bands
                    energy = min(1.0, (sum(sl) / max(1, len(sl))) * sens)
                    amt = float(bind.get("amount", 25.0))
                    mode = str(bind.get("mode", "tap"))
                    if mode == "sway":
                        delta = math.sin(frame * 0.45) * energy * amt
                    elif mode == "bounce":
                        delta = (energy ** 1.35) * amt
                    else:
                        delta = energy * amt
                    offsets[bid] = offsets.get(bid, 0.0) + delta
            if getattr(lyr, "children", None):
                _walk(lyr.children)

    _walk(getattr(doc, "layers", []))
    return offsets


def get_bone_parent_at_frame(
    bone_layer: BoneLayer,
    bone_id: str,
    frame: float,
    use_rest_pose: bool = False,
    bone_map: dict[str, Bone] | None = None,
    has_parent_tracks: bool | None = None,
) -> str | None:
    """Return active parent bone id for *bone_id* at *frame* (supports animated dynamic parenting)."""
    bone = bone_map.get(bone_id) if bone_map is not None else bone_layer.get_bone(bone_id)
    if bone is None:
        return None
    if use_rest_pose or has_parent_tracks is False:
        return bone.parent_id
    tr = bone_layer.bone_tracks.get(f"{bone_id}:parent")
    if tr is not None and tr.keyframes:
        val = str(evaluate_track(tr, frame) or "").strip()
        return val if val else None
    return bone.parent_id


def get_layer_bound_bone_at_frame(layer: Layer, frame: float) -> str | None:
    """Return active bound bone id for *layer* at *frame* (supports animated attach/release)."""
    tracks = getattr(layer, "tracks", None)
    if tracks:
        tr = tracks.get("bound_bone")
        if tr is not None and tr.keyframes:
            val = str(evaluate_track(tr, frame) or "").strip()
            return val if val else None
    return getattr(layer, "bound_bone_id", None)


def collect_wind_layers_for_target(layers_list: list, target_layer_id: str) -> list:
    """Collect visible WindLayers that affect `target_layer_id` (enclosing Wind folders + global WindLayers)."""
    from src.core.model.layers import WindLayer

    scoped: list[WindLayer] = []
    seen: set[str] = set()

    def _walk(items: list, ancestors: list[WindLayer]) -> bool:
        found = False
        for it in items:
            next_anc = ancestors + ([it] if isinstance(it, WindLayer) and it.visible else [])
            if getattr(it, "id", None) == target_layer_id:
                for wl in ancestors:
                    if wl.id not in seen:
                        seen.add(wl.id)
                        scoped.append(wl)
                found = True
            if getattr(it, "children", None):
                if _walk(it.children, next_anc):
                    found = True
        return found

    def _collect_globals(items: list) -> None:
        for it in items:
            if isinstance(it, WindLayer) and it.visible and getattr(it, "global_wind", False):
                if it.id not in seen:
                    seen.add(it.id)
                    scoped.append(it)
            if getattr(it, "children", None):
                _collect_globals(it.children)

    _walk(layers_list, [])
    _collect_globals(layers_list)
    return scoped


def compute_wind_layers_force_at(
    wind_layers: list | None,
    world_pt: Vec2,
    frame: float,
    seed: int = 0,
) -> Vec2:
    """Evaluate total directional wind velocity vector from active WindLayer fields at `world_pt`."""
    if not wind_layers:
        return Vec2()
    from src.core.interpolation.evaluator import evaluate_layer_transform

    total = Vec2()
    for wl in wind_layers:
        if not getattr(wl, "visible", True):
            continue
        tf = evaluate_layer_transform(wl, frame)
        tr = getattr(wl, "tracks", None) or {}
        ang = float(evaluate_track(tr["wind_angle"], frame)) if "wind_angle" in tr and tr["wind_angle"].keyframes else float(getattr(wl, "wind_angle", 0.0))
        strength = float(evaluate_track(tr["wind_strength"], frame)) if "wind_strength" in tr and tr["wind_strength"].keyframes else float(getattr(wl, "wind_strength", 65.0))
        if strength <= 1e-4:
            continue
        radius = float(evaluate_track(tr["wind_radius"], frame)) if "wind_radius" in tr and tr["wind_radius"].keyframes else float(getattr(wl, "wind_radius", 280.0))
        turb = float(evaluate_track(tr["turbulence"], frame)) if "turbulence" in tr and tr["turbulence"].keyframes else float(getattr(wl, "turbulence", 35.0))
        freq = float(evaluate_track(tr["frequency"], frame)) if "frequency" in tr and tr["frequency"].keyframes else float(getattr(wl, "frequency", 18.0))
        rand_pct = float(evaluate_track(tr["wind_random"], frame)) if "wind_random" in tr and tr["wind_random"].keyframes else float(getattr(wl, "wind_random", 0.0))
        w_curve = float(evaluate_track(tr["wind_curve"], frame)) if "wind_curve" in tr and tr["wind_curve"].keyframes else float(getattr(wl, "wind_curve", 35.0))
        pattern = str(getattr(wl, "wind_pattern", "flow") or "flow")
        if getattr(wl, "global_wind", False):
            falloff = 1.0
        else:
            r_eff = max(20.0, radius)
            d = world_pt.distance_to(Vec2(tf.x, tf.y))
            if d >= r_eff:
                continue
            falloff = (1.0 - d / r_eff) ** 2
        r01 = max(0.0, min(1.0, rand_pct / 100.0))
        rand_gust = 1.0 + r01 * 0.45 * math.sin(frame * 0.37 + seed * 2.13)
        rand_ang = r01 * 18.0 * math.cos(frame * 0.23 + seed * 1.71)
        wave = 1.0 + (turb / 100.0) * math.sin(frame * max(0.03, freq * 0.025) + seed * 0.7)
        gust = strength * 0.055 * falloff * wave * rand_gust
        if pattern == "circular":
            dx_c = world_pt.x - tf.x
            dy_c = world_pt.y - tf.y
            d_c = math.hypot(dx_c, dy_c)
            if d_c > 1e-4:
                cw_sign = -1.0 if math.cos(math.radians(ang)) < 0.0 else 1.0
                tx = (-dy_c / d_c) * cw_sign
                ty = (dx_c / d_c) * cw_sign
                total = total + Vec2(tx * gust, ty * gust)
                continue
        elif pattern == "up_down":
            osc = math.sin(frame * max(0.05, freq * 0.03) + seed * 0.8 + r01 * 2.5)
            total = total + Vec2(0.0, -gust * osc)
            continue
        elif pattern == "wave_curve":
            ang = ang + (max(0.0, w_curve) / 100.0) * 28.0 * math.sin(frame * max(0.04, freq * 0.025) + seed * 0.9)
        w_rad = math.radians(ang + rand_ang)
        total = total + Vec2(math.cos(w_rad) * gust, -math.sin(w_rad) * gust)
    return total


_REST_POSE_CACHE: OrderedDict[tuple, dict[str, BoneWorldPose]] = OrderedDict()
_REST_POSE_CACHE_MAX = 64


def solve_bone_layer_poses(
    bone_layer: BoneLayer,
    frame: float,
    use_rest_pose: bool = False,
    _apply_dynamics: bool = True,
    audio_angle_offsets: dict[str, float] | None = None,
    wind_layers: list | None = None,
    _precomputed: tuple | None = None,
) -> dict[str, BoneWorldPose]:
    """Compute world-space origin, tip, and angle for all bones in a BoneLayer (with Moho 14 Bone Dynamics)."""
    _rest_key = None
    if use_rest_pose:
        _rest_key = (
            bone_layer.id,
            tuple(
                (
                    id(b),
                    b.id,
                    b.parent_id,
                    b.position.x,
                    b.position.y,
                    b.angle,
                    b.length,
                    b.rest_length,
                    bool(b.flip_h),
                    bool(b.flip_v),
                    bool(getattr(b, "independent_angle", False)),
                )
                for b in bone_layer.bones
            ),
        )
        cached_rest = _REST_POSE_CACHE.get(_rest_key)
        if cached_rest is not None:
            _REST_POSE_CACHE.move_to_end(_rest_key)
            return dict(cached_rest)
    poses: dict[str, BoneWorldPose] = {}
    bone_tracks = bone_layer.bone_tracks
    if _precomputed is not None:
        bone_map, has_parent_tracks, has_flip_tracks, b_track_map = _precomputed
    else:
        bone_map = {b.id: b for b in bone_layer.bones}
        has_parent_tracks = bool(bone_tracks) and any(k.endswith(":parent") for k in bone_tracks)
        has_flip_tracks = bool(bone_tracks) and any(k.endswith(":flip_h") or k.endswith(":flip_v") for k in bone_tracks)
        # Pre-index per-bone track references once to avoid repeated f-string allocations.
        b_track_map = {
            b.id: (
                bone_tracks.get(b.id + ":x"),
                bone_tracks.get(b.id + ":y"),
                bone_tracks.get(b.id + ":angle"),
                bone_tracks.get(b.id + ":length"),
                bone_tracks.get(b.id + ":flip_h") if has_flip_tracks else None,
                bone_tracks.get(b.id + ":flip_v") if has_flip_tracks else None,
            )
            for b in bone_layer.bones
        } if bone_tracks else {}
        _precomputed = (bone_map, has_parent_tracks, has_flip_tracks, b_track_map)
    bone_deltas: dict[str, float] = {}
    if not use_rest_pose and bone_layer.smart_actions:
        _, _, bone_deltas = evaluate_smart_bone_overrides(bone_layer, frame)

    dyn_bones = [b for b in bone_layer.bones if b.dynamics_enabled] if (_apply_dynamics and not use_rest_pose and frame > 0.0) else []
    dyn_ang_off: dict[str, float] = {}
    dyn_stretch_off: dict[str, float] = {}
    dyn_pos_off: dict[str, Vec2] = {}
    if dyn_bones:
        # Deterministic 2nd-order spring simulation over a short lookback window
        from src.core.interpolation.evaluator import evaluate_layer_transform
        lookback = 12
        start_f = max(0, int(frame) - lookback)
        l_tracks = bone_layer.tracks
        w_dir_trk = l_tracks.get("wind_direction")
        w_str_trk = l_tracks.get("wind_strength")
        w_amp_trk = l_tracks.get("wind_turbulent_amp")
        w_frq_trk = l_tracks.get("wind_turbulent_freq")
        g_str_trk = l_tracks.get("gravity_strength")
        g_dir_trk = l_tracks.get("gravity_direction")
        force_on = bool(getattr(bone_layer, "force_enabled", False))
        prev_poses = solve_bone_layer_poses(
            bone_layer, max(0.0, float(start_f - 1)), use_rest_pose=False, _apply_dynamics=False, _precomputed=_precomputed
        )
        prev_tf = evaluate_layer_transform(bone_layer, max(0.0, float(start_f - 1)))
        ang_state = {b.id: [0.0, 0.0] for b in dyn_bones}       # [offset_deg, vel_deg]
        scale_state = {b.id: [0.0, 0.0] for b in dyn_bones}     # [stretch_off, vel_stretch]
        pos_state = {b.id: [Vec2(), Vec2()] for b in dyn_bones} # [pos_off, vel_pos]
        for sf in range(start_f, int(frame) + 1):
            cur_poses = solve_bone_layer_poses(
                bone_layer, float(sf), use_rest_pose=False, _apply_dynamics=False, _precomputed=_precomputed
            )
            cur_tf = evaluate_layer_transform(bone_layer, float(sf))
            layer_vel = Vec2(cur_tf.x - prev_tf.x, cur_tf.y - prev_tf.y)
            f_sf = float(sf)
            l_w_dir = evaluate_track(w_dir_trk, f_sf) if w_dir_trk else -9.2
            l_w_str = evaluate_track(w_str_trk, f_sf) if w_str_trk else 0.0
            l_w_amp = evaluate_track(w_amp_trk, f_sf) if w_amp_trk else 40.0
            l_w_frq = evaluate_track(w_frq_trk, f_sf) if w_frq_trk else 20.0
            l_g_str = evaluate_track(g_str_trk, f_sf) if g_str_trk else 0.0
            l_g_dir = evaluate_track(g_dir_trk, f_sf) if g_dir_trk else 270.0
            for b in dyn_bones:
                p_prev = prev_poses.get(b.id)
                p_cur = cur_poses.get(b.id)
                if p_prev is None or p_cur is None:
                    continue
                vel_world = (p_cur.origin - p_prev.origin) + layer_vel
                d_ang = normalize_angle_deg(p_cur.world_angle - p_prev.world_angle)
                k_t = max(0.1, b.torque_force) * 0.14
                k_s = max(0.0, b.spring_force) * 0.14
                damp = max(0.05, min(0.95, 1.0 - b.damping_force * 0.14))
                w_mass = max(0.2, b.weight)

                # Rotation follow-through + gravity pull + Wind Dynamics (Force Tool)
                g_rad = math.radians(l_g_dir)
                g_mag = (b.gravity * (l_g_str / 100.0) * 3.0 * w_mass) if force_on else 0.0
                grav_vec = Vec2(math.cos(g_rad) * g_mag, -math.sin(g_rad) * g_mag)
                rad_w = math.radians(p_cur.world_angle)
                grav_pull = (grav_vec.x * -math.sin(rad_w) + grav_vec.y * math.cos(rad_w)) * 2.2
                wind_torque = 0.0
                wind_vec = Vec2()
                layer_wind_on = force_on and (w_str_trk is not None and l_w_str > 1e-4)
                if b.wind_strength > 1e-4 or layer_wind_on:
                    w_scale = (b.wind_strength / 2.0) if b.wind_strength > 1e-4 else 1.0
                    eff_w_str = (l_w_str * 0.045 * w_scale) if layer_wind_on else b.wind_strength
                    eff_w_dir = l_w_dir if w_dir_trk else b.wind_direction
                    turb = 1.0 + (l_w_amp / 100.0) * math.sin(sf * max(0.04, l_w_frq * 0.022) + len(b.name) * 0.7)
                    gust = eff_w_str * turb
                    w_rad = math.radians(eff_w_dir)
                    wind_vec = Vec2(math.cos(w_rad) * gust, -math.sin(w_rad) * gust)
                if wind_layers:
                    mid_w = Vec2((p_cur.origin.x + p_cur.tip.x) * 0.5 + cur_tf.x, (p_cur.origin.y + p_cur.tip.y) * 0.5 + cur_tf.y)
                    wl_vec = compute_wind_layers_force_at(wind_layers, mid_w, f_sf, seed=len(b.name))
                    wind_vec = wind_vec + wl_vec
                if wind_vec.length_squared() > 1e-8:
                    wind_torque = (wind_vec.x * -math.sin(rad_w) + wind_vec.y * math.cos(rad_w)) * 1.4
                drag_torque = (vel_world.x * math.sin(rad_w) - vel_world.y * math.cos(rad_w)) * 0.35 * w_mass
                if getattr(b, "dyn_angle_enabled", True):
                    a_ang = (-d_ang * w_mass * 0.65 + grav_pull + wind_torque + drag_torque) - k_t * ang_state[b.id][0]
                    ang_state[b.id][1] = (ang_state[b.id][1] + a_ang) * damp
                    ang_state[b.id][0] = max(-55.0, min(55.0, ang_state[b.id][0] + ang_state[b.id][1]))

                # Scale squash & stretch overlap (enabled by Scale dynamics checkbox or squash_stretch)
                if getattr(b, "dyn_scale_enabled", False) or b.squash_stretch:
                    s_t = max(0.1, float(getattr(b, "scale_torque_force", 2.0))) * 0.14
                    s_k = max(0.0, float(getattr(b, "scale_spring_force", 2.0))) * 0.14
                    s_d = max(0.05, min(0.95, 1.0 - float(getattr(b, "scale_damping_force", 1.0)) * 0.14))
                    s_m = max(0.2, float(getattr(b, "scale_weight", 1.0)))
                    speed = vel_world.length()
                    a_sc = (speed * 0.008 * s_m) - (s_k + s_t * 0.5) * scale_state[b.id][0]
                    scale_state[b.id][1] = (scale_state[b.id][1] + a_sc) * s_d
                    scale_state[b.id][0] = max(-0.35, min(0.45, scale_state[b.id][0] + scale_state[b.id][1]))

                # Translation overlap (Position dynamics checkbox — applies cleanly to free bones)
                if getattr(b, "dyn_pos_enabled", False):
                    p_t = max(0.0, float(getattr(b, "pos_torque_force", 2.0))) * 0.14
                    p_k = max(0.1, float(getattr(b, "pos_spring_force", 2.0))) * 0.14 + p_t * 0.35
                    p_d = max(0.05, min(0.95, 1.0 - float(getattr(b, "pos_damping_force", 1.0)) * 0.14))
                    p_m = max(0.2, float(getattr(b, "pos_weight", 1.0)))
                    acc_pos = Vec2(
                        -vel_world.x * 0.16 * p_m + grav_vec.x * 0.6 + wind_vec.x * 0.35,
                        -vel_world.y * 0.16 * p_m + grav_vec.y * 0.6 + wind_vec.y * 0.35,
                    ) - pos_state[b.id][0] * p_k
                    pos_state[b.id][1] = (pos_state[b.id][1] + acc_pos) * p_d
                    pos_state[b.id][0] = pos_state[b.id][0] + pos_state[b.id][1]
            prev_poses = cur_poses
            prev_tf = cur_tf
        for b in dyn_bones:
            dyn_ang_off[b.id] = ang_state[b.id][0]
            dyn_stretch_off[b.id] = scale_state[b.id][0]
            dyn_pos_off[b.id] = pos_state[b.id][0]

    visiting: set[str] = set()

    def _solve_bone(bone_id: str) -> BoneWorldPose:
        if bone_id in poses:
            return poses[bone_id]
        if bone_id in visiting:
            b_cyc = bone_map[bone_id]
            return BoneWorldPose(
                bone=b_cyc,
                origin=b_cyc.position,
                tip=b_cyc.position + Vec2.from_angle_deg(b_cyc.angle, b_cyc.length),
                world_angle=b_cyc.angle,
                stretch=1.0,
                squash_y=1.0,
                flip_h=bool(getattr(b_cyc, "flip_h", False)),
                flip_v=bool(getattr(b_cyc, "flip_v", False)),
            )
        visiting.add(bone_id)
        bone = bone_map[bone_id]

        bt = b_track_map.get(bone_id) if not use_rest_pose else None
        if use_rest_pose:
            local_pos = bone.position
            local_angle = bone.angle
            curr_len = bone.rest_length if bone.rest_length else bone.length
        else:
            if bt is not None:
                tx, ty, ta, tl, tfh, tfv = bt
            else:
                tx = ty = ta = tl = tfh = tfv = None
            lx = (float(evaluate_track(tx, frame)) if tx else bone.position.x) + bone.offset_x
            ly = (float(evaluate_track(ty, frame)) if ty else bone.position.y) + bone.offset_y
            local_pos = Vec2(lx, ly)
            if bone.pos_control_bone_id and bone.pos_control_bone_id in bone_map and bone.pos_control_bone_id != bone.id:
                cb = bone_map[bone.pos_control_bone_id]
                ef = max(0.0, frame - bone.pos_control_delay)
                ctx = bone_layer.bone_tracks.get(f"{cb.id}:x")
                cty = bone_layer.bone_tracks.get(f"{cb.id}:y")
                cx = float(evaluate_track(ctx, ef)) if ctx else cb.position.x
                cy = float(evaluate_track(cty, ef)) if cty else cb.position.y
                local_pos = local_pos + Vec2(
                    (cx - cb.position.x) * bone.pos_control_scale_x,
                    (cy - cb.position.y) * bone.pos_control_scale_y,
                )
            raw_angle = float(evaluate_track(ta, frame)) if ta else bone.angle
            if bone.angle_control_bone_id and bone.angle_control_bone_id in bone_map and bone.angle_control_bone_id != bone.id:
                ctrl_bone = bone_map[bone.angle_control_bone_id]
                eval_f = max(0.0, frame - bone.angle_control_delay)
                ctrl_ang = _get_bone_raw_angle(bone_layer, ctrl_bone.id, eval_f, bone_map=bone_map)
                raw_angle += (ctrl_ang - ctrl_bone.angle) * bone.angle_control_scale
            raw_angle += bone_deltas.get(bone.id, 0.0) + dyn_ang_off.get(bone.id, 0.0)
            if audio_angle_offsets:
                raw_angle += audio_angle_offsets.get(bone.id, 0.0)
            local_angle = _clamp_angle(raw_angle, bone.min_angle, bone.max_angle)
            curr_len = max(8.0, float(evaluate_track(tl, frame)) if tl else bone.length)
            if bone.scale_control_bone_id and bone.scale_control_bone_id in bone_map and bone.scale_control_bone_id != bone.id:
                sb = bone_map[bone.scale_control_bone_id]
                sf = max(0.0, frame - bone.scale_control_delay)
                stl = bone_layer.bone_tracks.get(f"{sb.id}:length")
                s_len = max(8.0, float(evaluate_track(stl, sf)) if stl else sb.length)
                s_rest = max(1.0, sb.rest_length if sb.rest_length else sb.length)
                curr_len = max(8.0, curr_len * (1.0 + ((s_len / s_rest) - 1.0) * bone.scale_control_scale))

        rest_len = max(1.0, bone.rest_length if bone.rest_length else bone.length)
        stretch = max(0.35, (curr_len / rest_len) + dyn_stretch_off.get(bone.id, 0.0))
        # Volume-preserving jelly squash & stretch
        squash_y = 1.0 / math.sqrt(max(0.25, stretch))

        if use_rest_pose:
            own_fh = bool(bone.flip_h)
            own_fv = bool(bone.flip_v)
        elif has_flip_tracks and bt is not None:
            tfh, tfv = bt[4], bt[5]
            own_fh = (evaluate_track(tfh, frame) > 0.5) if tfh is not None else bool(bone.flip_h)
            own_fv = (evaluate_track(tfv, frame) > 0.5) if tfv is not None else bool(bone.flip_v)
        else:
            own_fh = bool(bone.flip_h)
            own_fv = bool(bone.flip_v)

        eff_parent_id = (
            bone.parent_id
            if (use_rest_pose or not has_parent_tracks)
            else get_bone_parent_at_frame(bone_layer, bone_id, frame, use_rest_pose=False, bone_map=bone_map, has_parent_tracks=True)
        )
        if eff_parent_id and eff_parent_id in bone_map and eff_parent_id != bone_id:
            parent_pose = _solve_bone(eff_parent_id)
            px = -local_pos.x if parent_pose.flip_h else local_pos.x
            py = -local_pos.y if parent_pose.flip_v else local_pos.y
            p_rad = parent_pose.world_angle * 0.017453292519943295
            p_ca = math.cos(p_rad)
            p_sa = math.sin(p_rad)
            origin = Vec2(
                parent_pose.tip.x + px * p_ca - py * p_sa,
                parent_pose.tip.y + px * p_sa + py * p_ca,
            )
            world_angle = local_angle if bone.independent_angle else (parent_pose.world_angle + (-local_angle if (parent_pose.flip_h ^ parent_pose.flip_v) else local_angle))
            eff_fh = bool(parent_pose.flip_h ^ own_fh)
            eff_fv = bool(parent_pose.flip_v ^ own_fv)
        else:
            d_po = dyn_pos_off.get(bone_id) if dyn_pos_off else None
            origin = (local_pos + d_po) if d_po is not None else local_pos
            world_angle = local_angle
            eff_fh = own_fh
            eff_fv = own_fv

        if own_fh:
            world_angle = normalize_angle_deg(180.0 - world_angle)
        if own_fv:
            world_angle = normalize_angle_deg(-world_angle)

        w_rad = world_angle * 0.017453292519943295
        tip = Vec2(origin.x + math.cos(w_rad) * curr_len, origin.y + math.sin(w_rad) * curr_len)
        pose = BoneWorldPose(
            bone=bone,
            origin=origin,
            tip=tip,
            world_angle=world_angle,
            stretch=stretch,
            squash_y=squash_y,
            flip_h=eff_fh,
            flip_v=eff_fv,
        )
        poses[bone_id] = pose
        visiting.discard(bone_id)
        return pose

    for b in bone_layer.bones:
        _solve_bone(b.id)

    # Target Bone (IK Target) pass: aim bone (and parent chain) toward target_bone_id's origin
    if not use_rest_pose and any(b.target_bone_id for b in bone_layer.bones):
        parent_of = {
            b.id: (
                get_bone_parent_at_frame(bone_layer, b.id, frame, bone_map=bone_map, has_parent_tracks=True)
                if has_parent_tracks
                else b.parent_id
            )
            for b in bone_layer.bones
        }
        children_by_parent: dict[str, list[Bone]] = {}
        for cb in bone_layer.bones:
            pid = parent_of.get(cb.id)
            if pid:
                children_by_parent.setdefault(pid, []).append(cb)
        for b in bone_layer.bones:
            if b.target_bone_id and b.target_bone_id in poses and b.id in poses:
                target_pt = poses[b.target_bone_id].origin
                eff_p_id = parent_of.get(b.id)
                parent_ok = (
                    eff_p_id
                    and eff_p_id in poses
                    and not getattr(poses[eff_p_id].bone, "ignored_by_ik", False)
                )
                chain_ids = [eff_p_id, b.id] if parent_ok else [b.id]
                pts = [poses[cid].origin for cid in chain_ids] + [poses[b.id].tip]
                lengths = [poses[cid].origin.distance_to(poses[cid].tip) for cid in chain_ids]
                max_st = max(1.0, float(getattr(b, "max_ik_stretch", 1.0)))
                tot_l = sum(lengths)
                dist_t = pts[0].distance_to(target_pt)
                if max_st > 1.0 and tot_l > 1e-4 and dist_t > tot_l:
                    sc = min(max_st, dist_t / tot_l)
                    lengths = [l * sc for l in lengths]
                if len(chain_ids) == 2:
                    t_bd = bone_layer.bone_tracks.get(f"{b.id}:ik_bend_dir")
                    b_dir = int(round(float(evaluate_track(t_bd, frame)))) if (t_bd is not None and t_bd.keyframes) else int(getattr(b, "ik_bend_dir", 0))
                    if b_dir == 0:
                        tb = poses[b.target_bone_id].bone
                        t_tbd = bone_layer.bone_tracks.get(f"{tb.id}:ik_bend_dir")
                        b_dir = int(round(float(evaluate_track(t_tbd, frame)))) if (t_tbd is not None and t_tbd.keyframes) else int(getattr(tb, "ik_bend_dir", 0))
                    solved = solve_two_bone_ik(
                        pts[0], pts[1], pts[2],
                        lengths[0], lengths[1],
                        target_pt,
                        bend_dir=float(b_dir) if b_dir != 0 else None,
                    )
                else:
                    solved = solve_fabrik(pts, lengths, target_pt)
                for idx, cid in enumerate(chain_ids):
                    p_cur = poses[cid]
                    new_orig = solved[idx]
                    new_tip = solved[idx + 1]
                    poses[cid] = BoneWorldPose(
                        bone=p_cur.bone,
                        origin=new_orig,
                        tip=new_tip,
                        world_angle=(new_tip - new_orig).angle_deg(),
                        stretch=p_cur.stretch,
                        squash_y=p_cur.squash_y,
                        flip_h=p_cur.flip_h,
                        flip_v=p_cur.flip_v,
                    )
                # Propagate updated tip transform to all descendants (e.g. Foot -> Toe / held props)
                queue = list(children_by_parent.get(b.id, ()))
                seen_desc: set[str] = set(chain_ids)
                while queue:
                    child_b = queue.pop(0)
                    if child_b.id in seen_desc or child_b.id not in poses:
                        continue
                    seen_desc.add(child_b.id)
                    p_id = parent_of.get(child_b.id)
                    if not p_id or p_id not in poses:
                        continue
                    pp = poses[p_id]
                    cp = poses[child_b.id]
                    ctx = bone_layer.bone_tracks.get(f"{child_b.id}:x")
                    cty = bone_layer.bone_tracks.get(f"{child_b.id}:y")
                    cta = bone_layer.bone_tracks.get(f"{child_b.id}:angle")
                    c_lx = (float(evaluate_track(ctx, frame)) if ctx else child_b.position.x) + child_b.offset_x
                    c_ly = (float(evaluate_track(cty, frame)) if cty else child_b.position.y) + child_b.offset_y
                    if pp.flip_h:
                        c_lx = -c_lx
                    if pp.flip_v:
                        c_ly = -c_ly
                    c_la = float(evaluate_track(cta, frame)) if cta else child_b.angle
                    new_orig = pp.tip + Vec2(c_lx, c_ly).rotated_deg(pp.world_angle)
                    c_len = cp.origin.distance_to(cp.tip)
                    own_fh_c = bool(cp.flip_h ^ pp.flip_h)
                    own_fv_c = bool(cp.flip_v ^ pp.flip_v)
                    if child_b.independent_angle:
                        c_ang = cp.world_angle
                    else:
                        c_ang = pp.world_angle + (-c_la if (pp.flip_h ^ pp.flip_v) else c_la)
                        if own_fh_c:
                            c_ang = normalize_angle_deg(180.0 - c_ang)
                        if own_fv_c:
                            c_ang = normalize_angle_deg(-c_ang)
                    poses[child_b.id] = BoneWorldPose(
                        bone=cp.bone,
                        origin=new_orig,
                        tip=new_orig + Vec2.from_angle_deg(c_ang, c_len),
                        world_angle=c_ang,
                        stretch=cp.stretch,
                        squash_y=cp.squash_y,
                        flip_h=cp.flip_h,
                        flip_v=cp.flip_v,
                    )
                    queue.extend(children_by_parent.get(child_b.id, ()))

    if _rest_key is not None:
        _REST_POSE_CACHE[_rest_key] = dict(poses)
        if len(_REST_POSE_CACHE) > _REST_POSE_CACHE_MAX:
            _REST_POSE_CACHE.popitem(last=False)
    return poses


def solve_ik_for_bone_chain(
    bone_layer: BoneLayer,
    end_bone_id: str,
    target_local_pos: Vec2,
    frame: float,
    max_chain_len: int = 3,
) -> dict[str, float]:
    """Solve FABRIK IK for the bone chain ending at end_bone_id.

    Returns a mapping of {bone_id: new_local_angle_deg} for each bone in the chain.
    """
    poses = solve_bone_layer_poses(bone_layer, frame, use_rest_pose=False)
    if end_bone_id not in poses:
        return {}

    end_pose = poses[end_bone_id]
    use_arc = bool(getattr(end_pose.bone, "arc_ik", False))
    eff_max_len = 12 if use_arc else max_chain_len

    # Count direct children per bone so IK chains stop before branching hubs (e.g. Hip -> Spine + Legs, Torso -> Neck + Arms)
    child_counts: dict[str, int] = {}
    for b in bone_layer.bones:
        pid = get_bone_parent_at_frame(bone_layer, b.id, frame)
        if pid:
            child_counts[pid] = child_counts.get(pid, 0) + 1

    chain: list[BoneWorldPose] = []
    seen_chain: set[str] = set()
    curr_id: str | None = end_bone_id
    while curr_id and curr_id in poses and curr_id not in seen_chain and len(chain) < eff_max_len:
        seen_chain.add(curr_id)
        p_curr = poses[curr_id]
        if curr_id != end_bone_id:
            if getattr(p_curr.bone, "ignored_by_ik", False):
                break
            if not use_arc:
                if child_counts.get(curr_id, 0) >= 2:
                    break
                if get_bone_parent_at_frame(bone_layer, curr_id, frame) is None:
                    bname_l = p_curr.bone.name.lower()
                    if any(k in bname_l for k in ("hip", "root", "pelvis", "cog")):
                        break
        chain.append(p_curr)
        if curr_id == end_bone_id and p_curr.bone.independent_angle and not use_arc:
            break
        curr_id = get_bone_parent_at_frame(bone_layer, curr_id, frame)
    chain.reverse()

    if not chain:
        return {}

    joints = [chain[0].origin] + [p.tip for p in chain]
    lengths = [max(1.0, p.origin.distance_to(p.tip)) for p in chain]
    max_st = max(1.0, float(getattr(end_pose.bone, "max_ik_stretch", 1.0)))
    tot_l = sum(lengths)
    dist_t = joints[0].distance_to(target_local_pos)
    if max_st > 1.0 and tot_l > 1e-4 and dist_t > tot_l:
        sc = min(max_st, dist_t / tot_l)
        lengths = [l * sc for l in lengths]

    root_parent_angle = 0.0
    root_parent_flipped = False
    root_pid = get_bone_parent_at_frame(bone_layer, chain[0].bone.id, frame)
    if root_pid and root_pid in poses:
        rp = poses[root_pid]
        root_parent_angle = rp.world_angle
        root_parent_flipped = bool(rp.flip_h ^ rp.flip_v)

    angle_limits: list[tuple[float | None, float | None]] = [
        (p.bone.min_angle, p.bone.max_angle) for p in chain
    ]
    has_limits = any(lo is not None or hi is not None for lo, hi in angle_limits)

    # Exact O(1) analytical Law-of-Cosines IK for 2-bone limbs (arms/legs)
    if len(chain) == 2 and not use_arc:
        bend_pref: float | None = None
        end_b = chain[1].bone
        t_bd = bone_layer.bone_tracks.get(f"{end_b.id}:ik_bend_dir")
        exp_dir = int(round(float(evaluate_track(t_bd, frame)))) if (t_bd is not None and t_bd.keyframes) else int(getattr(end_b, "ik_bend_dir", 0))
        if exp_dir != 0:
            bend_pref = float(exp_dir)
        else:
            lo1, hi1 = angle_limits[1]
            if lo1 is not None and lo1 >= 0.0:
                bend_pref = 1.0
            elif hi1 is not None and hi1 <= 0.0:
                bend_pref = -1.0
        solved_joints = solve_two_bone_ik(
            joints[0], joints[1], joints[2],
            lengths[0], lengths[1],
            target_local_pos,
            bend_dir=bend_pref,
        )
        # If the 2-bone chain has tight joint limits that analytical IK violated, refine with constrained FABRIK
        if has_limits:
            w0 = (solved_joints[1] - solved_joints[0]).angle_deg()
            w1 = (solved_joints[2] - solved_joints[1]).angle_deg()
            l0 = normalize_angle_deg(w0 - root_parent_angle)
            l1 = normalize_angle_deg(w1 - w0)
            c0 = _clamp_angle(l0, angle_limits[0][0], angle_limits[0][1])
            c1 = _clamp_angle(l1, angle_limits[1][0], angle_limits[1][1])
            out0 = abs(normalize_angle_deg(l0 - c0)) > 0.1
            out1 = abs(normalize_angle_deg(l1 - c1)) > 0.1
            if out0 or out1:
                solved_joints = solve_fabrik(
                    solved_joints, lengths, target_local_pos,
                    angle_limits=angle_limits,
                    root_parent_angle=root_parent_angle,
                )
    else:
        solved_joints = solve_fabrik(
            joints,
            lengths,
            target_local_pos,
            angle_limits=angle_limits if has_limits else None,
            root_parent_angle=root_parent_angle,
        )

    new_angles: dict[str, float] = {}
    prev_world_angle = root_parent_angle
    prev_flipped = root_parent_flipped
    raw_locals: list[float] = []
    for i, pose in enumerate(chain):
        world_dir = solved_joints[i + 1] - solved_joints[i]
        world_angle = world_dir.angle_deg()
        if pose.bone.independent_angle:
            local_angle = normalize_angle_deg(world_angle)
        else:
            delta = normalize_angle_deg(world_angle - prev_world_angle)
            local_angle = -delta if prev_flipped else delta
        local_angle = _clamp_angle(local_angle, pose.bone.min_angle, pose.bone.max_angle)
        raw_locals.append(local_angle)
        if pose.bone.independent_angle:
            prev_world_angle = local_angle
        else:
            prev_world_angle = prev_world_angle + (-local_angle if prev_flipped else local_angle)
        prev_flipped = bool(pose.flip_h ^ pose.flip_v)

    # Arc IK solver: distribute progressive smooth curve along multi-bone chains (C-curve / tail)
    if use_arc and len(raw_locals) >= 3:
        avg_bend = sum(raw_locals[1:]) / len(raw_locals[1:])
        smoothed = [raw_locals[0]] + [
            _clamp_angle(0.45 * a + 0.55 * avg_bend, chain[idx + 1].bone.min_angle, chain[idx + 1].bone.max_angle)
            for idx, a in enumerate(raw_locals[1:])
        ]
        raw_locals = smoothed

    for pose, la in zip(chain, raw_locals):
        new_angles[pose.bone.id] = la

    return new_angles


def _point_to_segment_distance(p: Vec2, a: Vec2, b: Vec2) -> float:
    ab = b - a
    ab_len_sq = ab.length_squared()
    if ab_len_sq < 1e-6:
        return p.distance_to(a)
    t = max(0.0, min(1.0, (p - a).dot(ab) / ab_len_sq))
    proj = a + ab * t
    return p.distance_to(proj)


def _single_layer_to_parent(pt: Vec2, layer: Layer, frame: float) -> Vec2:
    tf = evaluate_layer_transform(layer, frame)
    if (
        abs(tf.x) <= 1e-6
        and abs(tf.y) <= 1e-6
        and abs(tf.rotation) <= 1e-6
        and abs(tf.scale_x - 1.0) <= 1e-6
        and abs(tf.scale_y - 1.0) <= 1e-6
    ):
        return pt
    ox = float(getattr(layer, "origin_x", 0.0))
    oy = float(getattr(layer, "origin_y", 0.0))
    lx = (pt.x - ox) * tf.scale_x
    ly = (pt.y - oy) * tf.scale_y
    if abs(tf.rotation) > 1e-6:
        rad = math.radians(tf.rotation)
        ca, sa = math.cos(rad), math.sin(rad)
        rx, ry = lx * ca - ly * sa, lx * sa + ly * ca
    else:
        rx, ry = lx, ly
    return Vec2(rx + ox + tf.x, ry + oy + tf.y)


def _parent_to_single_layer(pt: Vec2, layer: Layer, frame: float) -> Vec2:
    tf = evaluate_layer_transform(layer, frame)
    if (
        abs(tf.x) <= 1e-6
        and abs(tf.y) <= 1e-6
        and abs(tf.rotation) <= 1e-6
        and abs(tf.scale_x - 1.0) <= 1e-6
        and abs(tf.scale_y - 1.0) <= 1e-6
    ):
        return pt
    ox = float(getattr(layer, "origin_x", 0.0))
    oy = float(getattr(layer, "origin_y", 0.0))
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


def layer_local_to_bone_space(
    pt: Vec2,
    layer: Layer | None,
    frame: float = 0.0,
    ancestors_below_bone: list[Layer] | tuple[Layer, ...] | None = None,
) -> Vec2:
    """Map a point from *layer*-local space into its enclosing BoneLayer coordinate space."""
    if layer is None:
        return pt
    cur = _single_layer_to_parent(pt, layer, frame)
    if ancestors_below_bone:
        for anc in reversed(ancestors_below_bone):
            cur = _single_layer_to_parent(cur, anc, frame)
    return cur


def bone_space_to_layer_local(
    pt: Vec2,
    layer: Layer | None,
    frame: float = 0.0,
    ancestors_below_bone: list[Layer] | tuple[Layer, ...] | None = None,
) -> Vec2:
    """Map a point from enclosing BoneLayer coordinate space back into *layer*-local space."""
    if layer is None:
        return pt
    cur = pt
    if ancestors_below_bone:
        for anc in ancestors_below_bone:
            cur = _parent_to_single_layer(cur, anc, frame)
    return _parent_to_single_layer(cur, layer, frame)


def deform_layer_local_point_with_bones(
    pt: Vec2,
    bone_weights: dict[str, float],
    layer: Layer | None,
    frame: float,
    rest_poses: dict[str, BoneWorldPose],
    current_poses: dict[str, BoneWorldPose],
    ancestors_below_bone: list[Layer] | tuple[Layer, ...] | None = None,
) -> Vec2:
    """Deform a *layer*-local point via *bone_weights* while respecting *layer* & group transforms."""
    if not bone_weights:
        return pt
    b_pt = layer_local_to_bone_space(pt, layer, 0.0, ancestors_below_bone=ancestors_below_bone)
    nx, ny = deform_xy_with_bones(b_pt.x, b_pt.y, bone_weights, rest_poses, current_poses)
    return bone_space_to_layer_local(Vec2(nx, ny), layer, frame, ancestors_below_bone=ancestors_below_bone)


def precompute_layer_bone_xform(
    layer: Layer | None,
    frame: float,
) -> tuple[tuple[float, float, float, float, float, float] | None, tuple[float, float, float, float, float, float] | None]:
    """Precompute affine (layer_to_bone@0, bone_to_layer@frame) for fast per-point skinning."""
    if layer is None:
        return (None, None)
    ox = float(getattr(layer, "origin_x", 0.0))
    oy = float(getattr(layer, "origin_y", 0.0))
    tf0 = evaluate_layer_transform(layer, 0.0)
    if (
        abs(tf0.x) <= 1e-6
        and abs(tf0.y) <= 1e-6
        and abs(tf0.rotation) <= 1e-6
        and abs(tf0.scale_x - 1.0) <= 1e-6
        and abs(tf0.scale_y - 1.0) <= 1e-6
    ):
        fwd = None
    else:
        if abs(tf0.rotation) > 1e-6:
            rad = math.radians(tf0.rotation)
            ca, sa = math.cos(rad), math.sin(rad)
        else:
            ca, sa = 1.0, 0.0
        a = ca * tf0.scale_x
        b = -sa * tf0.scale_y
        c = sa * tf0.scale_x
        d = ca * tf0.scale_y
        fwd = (a, b, ox + tf0.x - ox * a - oy * b, c, d, oy + tf0.y - ox * c - oy * d)

    tff = evaluate_layer_transform(layer, frame)
    if (
        abs(tff.x) <= 1e-6
        and abs(tff.y) <= 1e-6
        and abs(tff.rotation) <= 1e-6
        and abs(tff.scale_x - 1.0) <= 1e-6
        and abs(tff.scale_y - 1.0) <= 1e-6
    ):
        inv = None
    else:
        if abs(tff.rotation) > 1e-6:
            rad = math.radians(-tff.rotation)
            ca, sa = math.cos(rad), math.sin(rad)
        else:
            ca, sa = 1.0, 0.0
        isx = 1.0 / (tff.scale_x if abs(tff.scale_x) > 1e-6 else 1.0)
        isy = 1.0 / (tff.scale_y if abs(tff.scale_y) > 1e-6 else 1.0)
        oxf = ox + tff.x
        oyf = oy + tff.y
        a = ca * isx
        b = -sa * isx
        c = sa * isy
        d = ca * isy
        inv = (a, b, ox - oxf * a - oyf * b, c, d, oy - oxf * c - oyf * d)
    return (fwd, inv)


def deform_layer_local_xy_with_bones(
    px: float,
    py: float,
    bone_weights: dict[str, float],
    rest_poses: dict[str, BoneWorldPose],
    current_poses: dict[str, BoneWorldPose],
    layer_bone_xform: tuple[tuple[float, float, float, float, float, float] | None, tuple[float, float, float, float, float, float] | None],
) -> tuple[float, float]:
    """Allocation-free bone skinning using precomputed layer_bone_xform."""
    if not bone_weights:
        return px, py
    fwd, inv = layer_bone_xform
    if fwd is not None:
        a, b, tx, c, d, ty = fwd
        px, py = a * px + b * py + tx, c * px + d * py + ty
    px, py = deform_xy_with_bones(px, py, bone_weights, rest_poses, current_poses)
    if inv is not None:
        a, b, tx, c, d, ty = inv
        px, py = a * px + b * py + tx, c * px + d * py + ty
    return px, py


def auto_bind_vector_layer_to_bones(
    vector_layer: VectorLayer,
    bone_layer: BoneLayer,
    allowed_bone_ids: set[str] | None = None,
) -> int:
    """Assign flexi-binding bone_weights to all points in vector_layer based on bone strength.

    When allowed_bone_ids is provided ("Use Selected Bones for Flexi-Binding"),
    only those bones influence the layer so unrelated limbs never pull it.
    """
    rest_poses = solve_bone_layer_poses(bone_layer, 0.0, use_rest_pose=True)
    if allowed_bone_ids:
        rest_poses = {bid: p for bid, p in rest_poses.items() if bid in allowed_bone_ids}
    if not rest_poses:
        return 0

    def _iter_vpath_points(vp_it):
        seen_ids: set[int] = set()
        for p_it in vp_it.points:
            seen_ids.add(id(p_it))
            yield p_it
        for sp_it in getattr(vp_it, "subpaths", None) or ():
            for p_it in sp_it:
                if id(p_it) not in seen_ids:
                    seen_ids.add(id(p_it))
                    yield p_it

    active_poses = {bid: p for bid, p in rest_poses.items() if p.bone.strength > 1e-4} or rest_poses
    updated = 0
    for vpath in vector_layer.paths:
        for pt in _iter_vpath_points(vpath):
            pt_bone = layer_local_to_bone_space(pt.pos, vector_layer, 0.0)
            dists: list[tuple[float, str, float]] = []
            for bid, pose in active_poses.items():
                dist = _point_to_segment_distance(pt_bone, pose.origin, pose.tip)
                strength = max(16.0, pose.bone.strength)
                dists.append((dist, bid, strength))
            if not dists:
                continue
            dists.sort(key=lambda item: item[0])
            min_d = dists[0][0]
            max_s = max(d[2] for d in dists)
            cutoff = max(max_s * 1.85, min_d * 1.65)
            weights: dict[str, float] = {}
            for dist, bid, st in dists[:3]:
                if dist <= cutoff:
                    sigma = max(20.0, st * 0.65)
                    w = math.exp(-((dist - min_d) ** 2) / (2.0 * sigma * sigma)) * (1.0 / (1.0 + (dist / sigma) ** 2))
                    if w > 1e-4:
                        weights[bid] = w
            total = sum(weights.values())
            if total > 1e-8:
                pt.bone_weights = {k: round(v / total, 4) for k, v in weights.items()}
            updated += 1
    return updated


def bind_points_to_bone(vector_layer: VectorLayer, bone_id: str | None) -> int:
    """Bind all points in vector_layer 100% to a single bone (or release if bone_id is None)."""
    updated = 0
    for vpath in vector_layer.paths:
        seen_ids: set[int] = set()
        for pt in vpath.points:
            seen_ids.add(id(pt))
            pt.bone_weights = {bone_id: 1.0} if bone_id else {}
            updated += 1
        for sp in getattr(vpath, "subpaths", None) or ():
            for pt in sp:
                if id(pt) not in seen_ids:
                    seen_ids.add(id(pt))
                    pt.bone_weights = {bone_id: 1.0} if bone_id else {}
                    updated += 1
    return updated


def deform_xy_with_bones(
    px: float,
    py: float,
    bone_weights: dict[str, float],
    rest_poses: dict[str, BoneWorldPose],
    current_poses: dict[str, BoneWorldPose],
) -> tuple[float, float]:
    """Allocation-free linear blend skinning for scalar (px, py) coordinates."""
    if not bone_weights:
        return px, py
    total_weight = 0.0
    ax = 0.0
    ay = 0.0
    for bone_id, weight in bone_weights.items():
        if weight <= 0.0:
            continue
        rest = rest_poses.get(bone_id)
        curr = current_poses.get(bone_id)
        if rest is None or curr is None:
            continue
        dx = px - rest.origin.x
        dy = py - rest.origin.y
        cr, sr = rest.cos_w, -rest.sin_w
        lx = (dx * cr - dy * sr) * curr.stretch
        ly = (dx * sr + dy * cr) * curr.squash_y
        cc, sc = curr.cos_w, curr.sin_w
        ax += (curr.origin.x + (lx * cc - ly * sc)) * weight
        ay += (curr.origin.y + (lx * sc + ly * cc)) * weight
        total_weight += weight
    if total_weight <= 1e-6:
        return px, py
    return ax / total_weight, ay / total_weight


def deform_point_with_bones(
    point: VectorPoint,
    rest_poses: dict[str, BoneWorldPose],
    current_poses: dict[str, BoneWorldPose],
) -> Vec2:
    """Deform a VectorPoint using linear blend skinning from its bone_weights."""
    if not point.bone_weights:
        return point.pos
    nx, ny = deform_xy_with_bones(point.pos.x, point.pos.y, point.bone_weights, rest_poses, current_poses)
    return Vec2(nx, ny)


def deform_points_flexi_by_strength_np(
    pts: "np.ndarray",
    rest_poses: dict[str, BoneWorldPose],
    current_poses: dict[str, BoneWorldPose],
) -> "np.ndarray":
    """Vectorized :func:`deform_point_flexi_by_strength` for an ``(N, 2)`` array of points.

    Produces the same result as the scalar version (same bone selection, weights, 2D DQS
    blending and stretch/squash) but evaluates all points at once with NumPy.
    """
    import numpy as _np

    P = _np.asarray(pts, dtype=_np.float64).reshape(-1, 2)
    n = P.shape[0]
    out = P.copy()
    bids = [b for b, ps in rest_poses.items() if b in current_poses and ps.bone.strength > 1e-4]
    if n == 0 or not bids:
        return out
    nb = len(bids)
    r_org = _np.array([[rest_poses[b].origin.x, rest_poses[b].origin.y] for b in bids])
    r_tip = _np.array([[rest_poses[b].tip.x, rest_poses[b].tip.y] for b in bids])
    r_ang = _np.array([rest_poses[b].world_angle for b in bids])
    strength = _np.array([float(rest_poses[b].bone.strength) for b in bids])
    c_org = _np.array([[current_poses[b].origin.x, current_poses[b].origin.y] for b in bids])
    c_ang = _np.array([current_poses[b].world_angle for b in bids])
    c_sx = _np.array([current_poses[b].stretch for b in bids])
    c_sy = _np.array([current_poses[b].squash_y for b in bids])

    # Point -> segment distances (N, B)
    ab = r_tip - r_org
    ab_len_sq = (ab * ab).sum(axis=1)
    ap = P[:, None, :] - r_org[None, :, :]
    safe = _np.where(ab_len_sq < 1e-6, 1.0, ab_len_sq)
    t = _np.clip((ap * ab[None, :, :]).sum(axis=2) / safe[None, :], 0.0, 1.0)
    t = _np.where((ab_len_sq < 1e-6)[None, :], 0.0, t)
    proj = r_org[None, :, :] + ab[None, :, :] * t[:, :, None]
    dist = _np.linalg.norm(P[:, None, :] - proj, axis=2)

    order = _np.argsort(dist, axis=1, kind="stable")
    k = min(3, nb)
    idx = order[:, :k]
    rows = _np.arange(n)[:, None]
    d_k = dist[rows, idx]
    st_k = strength[idx]
    min_d = d_k[:, 0]
    max_s = strength.max()
    cutoff = _np.maximum(max_s * 1.9, min_d * 1.65)
    sigma = _np.maximum(14.0, st_k * 0.60)
    w = _np.exp(-((d_k - min_d[:, None]) ** 2) / (2.0 * sigma * sigma)) * (1.0 / (1.0 + (d_k / sigma) ** 2))
    w = _np.where((d_k <= cutoff[:, None]) & (w > 1e-4), w, 0.0)
    total = w.sum(axis=1)
    valid = total > 1e-8
    if not valid.any():
        return out
    wn = w / _np.where(valid, total, 1.0)[:, None]

    # Per-bone rigid transform terms
    da = _np.radians(c_ang - r_ang)
    qw_b, qz_b = _np.cos(0.5 * da), _np.sin(0.5 * da)
    ca, sa = _np.cos(da), _np.sin(da)
    tx_b = c_org[:, 0] - (ca * r_org[:, 0] - sa * r_org[:, 1])
    ty_b = c_org[:, 1] - (sa * r_org[:, 0] + ca * r_org[:, 1])
    dqx_b = 0.5 * (tx_b * qw_b + ty_b * qz_b)
    dqy_b = 0.5 * (ty_b * qw_b - tx_b * qz_b)

    qw_k, qz_k = qw_b[idx], qz_b[idx]
    ref_col = _np.argmax(wn > 0.0, axis=1)
    ref_qw = qw_k[_np.arange(n), ref_col]
    ref_qz = qz_k[_np.arange(n), ref_col]
    sign = _np.where((qw_k * ref_qw[:, None] + qz_k * ref_qz[:, None]) < 0.0, -1.0, 1.0)
    ws = wn * sign
    qw_sum = (ws * qw_k).sum(axis=1)
    qz_sum = (ws * qz_k).sum(axis=1)
    dx_sum = (ws * dqx_b[idx]).sum(axis=1)
    dy_sum = (ws * dqy_b[idx]).sum(axis=1)
    sx_avg = (wn * c_sx[idx]).sum(axis=1)
    sy_avg = (wn * c_sy[idx]).sum(axis=1)

    q_len = _np.hypot(qw_sum, qz_sum)
    ok = valid & (q_len > 1e-8)
    ql = _np.where(ok, q_len, 1.0)
    qw_n, qz_n = qw_sum / ql, qz_sum / ql
    dx_n, dy_n = dx_sum / ql, dy_sum / ql
    ang_b = 2.0 * _np.arctan2(qz_n, qw_n)
    cb, sb = _np.cos(ang_b), _np.sin(ang_b)
    tb_x = 2.0 * (dx_n * qw_n - dy_n * qz_n)
    tb_y = 2.0 * (dy_n * qw_n + dx_n * qz_n)

    px, py = P[:, 0].copy(), P[:, 1].copy()
    need_ss = ok & ((_np.abs(sx_avg - 1.0) > 1e-3) | (_np.abs(sy_avg - 1.0) > 1e-3))
    if need_ss.any():
        prim_col = _np.argmax(wn, axis=1)
        prim = idx[_np.arange(n), prim_col]
        o = r_org[prim]
        a = _np.radians(r_ang[prim])
        cp, sp = _np.cos(a), _np.sin(a)
        lx0, ly0 = P[:, 0] - o[:, 0], P[:, 1] - o[:, 1]
        lx = lx0 * cp + ly0 * sp          # rotate by -angle
        ly = -lx0 * sp + ly0 * cp
        lx, ly = lx * sx_avg, ly * sy_avg
        ex = o[:, 0] + lx * cp - ly * sp  # rotate back by +angle
        ey = o[:, 1] + lx * sp + ly * cp
        px = _np.where(need_ss, ex, px)
        py = _np.where(need_ss, ey, py)

    res_x = cb * px - sb * py + tb_x
    res_y = sb * px + cb * py + tb_y
    out[ok, 0] = res_x[ok]
    out[ok, 1] = res_y[ok]
    # Rare degenerate quaternion blend: fall back to scalar linear-blend skinning
    for i in _np.nonzero(valid & ~ok)[0]:
        bw = {bids[int(idx[i, j])]: float(wn[i, j]) for j in range(k) if wn[i, j] > 0.0}
        v = deform_point_with_bones(VectorPoint(Vec2(float(P[i, 0]), float(P[i, 1])), bone_weights=bw), rest_poses, current_poses)
        out[i, 0], out[i, 1] = v.x, v.y
    return out


def deform_point_flexi_by_strength(
    pt: Vec2,
    rest_poses: dict[str, BoneWorldPose],
    current_poses: dict[str, BoneWorldPose],
) -> Vec2:
    """Flexi-bind and deform a 2D point using active Bone Strength envelopes (2D DQS)."""
    dists: list[tuple[float, str, float]] = []
    for bid, pose in rest_poses.items():
        if bid not in current_poses or pose.bone.strength <= 1e-4:
            continue
        dist = _point_to_segment_distance(pt, pose.origin, pose.tip)
        dists.append((dist, bid, float(pose.bone.strength)))
    if not dists:
        return pt
    dists.sort(key=lambda item: item[0])
    min_d = dists[0][0]
    max_s = max(d[2] for d in dists)
    cutoff = max(max_s * 1.9, min_d * 1.65)
    weights: dict[str, float] = {}
    for dist, bid, st in dists[:3]:
        if dist <= cutoff:
            sigma = max(14.0, st * 0.60)
            w = math.exp(-((dist - min_d) ** 2) / (2.0 * sigma * sigma)) * (1.0 / (1.0 + (dist / sigma) ** 2))
            if w > 1e-4:
                weights[bid] = w
    total = sum(weights.values())
    if total <= 1e-8:
        return pt
    norm_w = {k: v / total for k, v in weights.items()}

    # 2D Dual-Quaternion Skinning prevents volume/length collapse on sharp >90deg bends
    qw_sum = 0.0
    qz_sum = 0.0
    dx_sum = 0.0
    dy_sum = 0.0
    ref_qw = 0.0
    ref_qz = 0.0
    has_ref = False
    sx_avg = 0.0
    sy_avg = 0.0
    for bid, w in norm_w.items():
        rest = rest_poses[bid]
        curr = current_poses[bid]
        da = math.radians(curr.world_angle - rest.world_angle)
        half = 0.5 * da
        qw = math.cos(half)
        qz = math.sin(half)
        if not has_ref:
            ref_qw, ref_qz = qw, qz
            has_ref = True
        elif (qw * ref_qw + qz * ref_qz) < 0.0:
            qw, qz = -qw, -qz
        # Rigid translation t = curr.origin - R(da) * rest.origin
        ca = math.cos(da)
        sa = math.sin(da)
        tx = curr.origin.x - (ca * rest.origin.x - sa * rest.origin.y)
        ty = curr.origin.y - (sa * rest.origin.x + ca * rest.origin.y)
        # Dual quaternion part d = 0.5 * t * q
        dqx = 0.5 * (tx * qw + ty * qz)
        dqy = 0.5 * (ty * qw - tx * qz)
        qw_sum += w * qw
        qz_sum += w * qz
        dx_sum += w * dqx
        dy_sum += w * dqy
        sx_avg += w * curr.stretch
        sy_avg += w * curr.squash_y

    q_len = math.hypot(qw_sum, qz_sum)
    if q_len <= 1e-8:
        return deform_point_with_bones(VectorPoint(pt, bone_weights=norm_w), rest_poses, current_poses)
    qw_n = qw_sum / q_len
    qz_n = qz_sum / q_len
    dx_n = dx_sum / q_len
    dy_n = dy_sum / q_len
    # Extract blended rotation angle and translation
    ang_b = 2.0 * math.atan2(qz_n, qw_n)
    cb = math.cos(ang_b)
    sb = math.sin(ang_b)
    tb_x = 2.0 * (dx_n * qw_n - dy_n * qz_n)
    tb_y = 2.0 * (dy_n * qw_n + dx_n * qz_n)
    # Apply stretch/squash in primary rest bone frame if non-unit
    p_eff = pt
    if abs(sx_avg - 1.0) > 1e-3 or abs(sy_avg - 1.0) > 1e-3:
        primary_id = max(norm_w, key=lambda k: norm_w[k])
        pr = rest_poses[primary_id]
        loc = (pt - pr.origin).rotated_deg(-pr.world_angle)
        p_eff = pr.origin + Vec2(loc.x * sx_avg, loc.y * sy_avg).rotated_deg(pr.world_angle)
    return Vec2(
        cb * p_eff.x - sb * p_eff.y + tb_x,
        sb * p_eff.x + cb * p_eff.y + tb_y,
    )
