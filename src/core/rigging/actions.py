from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from src.core.interpolation.evaluator import evaluate_track
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import BoneLayer, SwitchLayer
from src.core.model.types import InterpolationType

ACTION_LIBRARY: list[tuple[str, str]] = [
    ("idle", "Idle (ដកដង្ហើម)"),
    ("walk", "Walk (ដើរ)"),
    ("run", "Run (រត់)"),
    ("jump", "Jump (លោត)"),
    ("wave", "Wave (គ្រវីដៃ)"),
    ("talk", "Talk (និយាយ)"),
    ("eat", "Eat (ញ៉ាំអាហារ)"),
    ("sit", "Sit (អង្គុយ)"),
    ("laugh", "Laugh (សើច)"),
    ("cry", "Cry (យំ)"),
    ("fall", "Fall / Faint (ដួល)"),
    ("think", "Think (គិត)"),
    ("scared", "Scared / Shake (ភ័យញ័រ)"),
    ("ghost_float", "Ghost Float (ខ្មោចហោះ)"),
    ("angry_stomp", "Angry Stomp (ខឹង)"),
    ("fly", "Fly / Flap Wings (ហោះ / ទះស្លាប)"),
    ("swim", "Swim (ហែលទឹក)"),
    ("wag_tail", "Wag Tail / Happy (គ្រវីកន្ទុយ / សប្បាយ)"),
    ("hop", "Hop / Bounce (លោតកញ្ឆេង)"),
    ("sampeah", "Sampeah / Bow (សំពះ / គោរព)"),
    ("dance", "Dance / Groove (រាំ / ញាក់ខ្លួន)"),
    ("clap", "Clap Hands (ទះដៃ)"),
    ("point", "Point Forward (ចង្អុលទៅមុខ)"),
    ("nod_yes", "Nod Yes (ងក់ក្បាលយល់ព្រម)"),
    ("shake_no", "Shake No (គ្រវីក្បាលបដិសេធ)"),
    ("shrug", "Shrug / Don't Know (ញាក់ស្មា / មិនដឹង)"),
    ("cheer", "Cheer / Victory (ហ៊ោរអបអរ / ឈ្នះ)"),
    ("punch", "Punch (ដាល់)"),
    ("kick", "Kick (ទាត់)"),
    ("sneak", "Sneak / Tiptoe (លបដើរ)"),
    ("sleep", "Sleep / Snore (ដេក / ស្រមុក)"),
    ("surprised", "Surprised / Shock (ភ្ញាក់ផ្អើល)"),
    ("tired", "Tired / Exhausted (ហត់ / អស់កម្លាំង)"),
    ("push", "Push Heavy (រុញរបស់ធ្ងន់)"),
    ("gallop", "Gallop / 4-Leg Sprint (រត់ផ្លោះ 4 ជើង)"),
    ("leap_arc", "Leap Arc (លោតរំលងស្ទឹង + Squash)"),
    ("crouch", "Crouch / Stalk (ក្រាប / លប)"),
    ("tail_wind_wave", "Tail Wind Wave (កន្ទុយបក់តាមខ្យល់)"),
]


def _find_bone_id(bone_layer: BoneLayer, *keywords: str) -> str | None:
    for b in bone_layer.bones:
        low = b.name.lower()
        ok = True
        for k in keywords:
            kl = k.lower()
            if kl in ("l", "r"):
                if not (
                    low.startswith(f"{kl}_")
                    or low.endswith(f"_{kl}")
                    or f"_{kl}_" in low
                ):
                    ok = False
                    break
            elif kl not in low:
                ok = False
                break
        if ok:
            return b.id
    return None


def _kf_bone(
    bone_layer: BoneLayer,
    bone_id: str | None,
    frame: int,
    angle: float,
    *,
    cycle_span: int | None = None,
) -> int:
    if not bone_id:
        return 0
    bone = bone_layer.get_bone(bone_id)
    if bone is None:
        return 0
    key = f"{bone_id}:angle"
    if key not in bone_layer.bone_tracks:
        bone_layer.bone_tracks[key] = KeyframeTrack(key, bone.angle)
    interp = InterpolationType.CYCLE if cycle_span is not None else InterpolationType.SMOOTH
    kf = bone_layer.bone_tracks[key].set_keyframe(frame, angle, interp)
    if cycle_span is not None:
        kf.cycle_mode = "relative"
        kf.cycle_target = max(1, int(cycle_span))
        kf.cycle_additive = False
    return 1


def _kf_layer(
    bone_layer: BoneLayer,
    prop: str,
    frame: int,
    val: float,
    *,
    cycle_span: int | None = None,
    cycle_additive: bool = False,
    interp_override: InterpolationType | None = None,
) -> int:
    tr = bone_layer.tracks.get(prop)
    if tr is None:
        return 0
    interp = (
        InterpolationType.CYCLE
        if cycle_span is not None
        else (interp_override if interp_override is not None else InterpolationType.SMOOTH)
    )
    kf = tr.set_keyframe(frame, val, interp)
    if cycle_span is not None:
        kf.cycle_mode = "relative"
        kf.cycle_target = max(1, int(cycle_span))
        kf.cycle_additive = bool(cycle_additive)
    return 1


def _resolve_character_limbs(bone_layer: BoneLayer) -> dict[str, str | None]:
    """Find head/spine/arms/legs by English/Khmer names, with geometric fallback for generic Bone 1..N rigs."""
    head = _find_bone_id(bone_layer, "head") or _find_bone_id(bone_layer, "ក្បាល")
    spine = _find_bone_id(bone_layer, "spine") or _find_bone_id(bone_layer, "torso") or _find_bone_id(bone_layer, "ខ្លួន")
    arm_l = _find_bone_id(bone_layer, "upperarm", "l") or _find_bone_id(bone_layer, "arm", "l") or _find_bone_id(bone_layer, "ដៃ", "l")
    arm_r = _find_bone_id(bone_layer, "upperarm", "r") or _find_bone_id(bone_layer, "arm", "r") or _find_bone_id(bone_layer, "ដៃ", "r")
    leg_l = _find_bone_id(bone_layer, "thigh", "l") or _find_bone_id(bone_layer, "leg", "l") or _find_bone_id(bone_layer, "ជើង", "l")
    leg_r = _find_bone_id(bone_layer, "thigh", "r") or _find_bone_id(bone_layer, "leg", "r") or _find_bone_id(bone_layer, "ជើង", "r")

    if (leg_l is None and leg_r is None) or (arm_l is None and arm_r is None):
        if len(bone_layer.bones) >= 3:
            from src.core.rigging.solver import solve_bone_layer_poses
            poses = solve_bone_layer_poses(bone_layer, 0.0)
            xs = [p.origin.x for p in poses.values()]
            ys = [p.origin.y for p in poses.values()]
            if xs and ys:
                mid_x = 0.5 * (min(xs) + max(xs))
                mid_y = 0.5 * (min(ys) + max(ys))
                used = {x for x in (head, spine, arm_l, arm_r, leg_l, leg_r) if x}
                # Downward-pointing bones in lower half -> legs; upper half off-center -> arms
                lower = []
                upper = []
                for b in bone_layer.bones:
                    if b.id in used or b.is_pin or b.length < 4.0 or b.id not in poses:
                        continue
                    po = poses[b.id]
                    if po.tip.y > po.origin.y + 4.0:
                        if po.origin.y >= mid_y - 12.0:
                            lower.append((po.origin.x, po.origin.y, b.id))
                        else:
                            upper.append((po.origin.x, po.origin.y, b.id))
                if leg_l is None and leg_r is None and len(lower) >= 2:
                    lower.sort(key=lambda item: item[0])
                    leg_l = lower[0][2]
                    leg_r = lower[-1][2]
                if arm_l is None and arm_r is None and len(upper) >= 2:
                    upper.sort(key=lambda item: item[0])
                    if abs(upper[0][0] - mid_x) > 4.0 and abs(upper[-1][0] - mid_x) > 4.0:
                        arm_l = upper[0][2]
                        arm_r = upper[-1][2]

    def _first_child(parent_id: str | None) -> str | None:
        if not parent_id:
            return None
        for b in bone_layer.bones:
            if b.parent_id == parent_id and not b.is_pin:
                return b.id
        return None

    forearm_l = (
        _find_bone_id(bone_layer, "forearm", "l")
        or _find_bone_id(bone_layer, "lowerarm", "l")
        or _first_child(arm_l)
    )
    forearm_r = (
        _find_bone_id(bone_layer, "forearm", "r")
        or _find_bone_id(bone_layer, "lowerarm", "r")
        or _first_child(arm_r)
    )
    shin_l = (
        _find_bone_id(bone_layer, "shin", "l")
        or _find_bone_id(bone_layer, "calf", "l")
        or _find_bone_id(bone_layer, "lowerleg", "l")
        or _first_child(leg_l)
    )
    shin_r = (
        _find_bone_id(bone_layer, "shin", "r")
        or _find_bone_id(bone_layer, "calf", "r")
        or _find_bone_id(bone_layer, "lowerleg", "r")
        or _first_child(leg_r)
    )
    foot_l = _find_bone_id(bone_layer, "foot", "l") or _first_child(shin_l)
    foot_r = _find_bone_id(bone_layer, "foot", "r") or _first_child(shin_r)

    # Creature / Animal / Secondary bones (Quadrupeds, Birds, Fish, Elephants, Dragons, Kids, Robots)
    pelvis = _find_bone_id(bone_layer, "pelvis")
    spine_1 = _find_bone_id(bone_layer, "spine_1")
    spine_2 = _find_bone_id(bone_layer, "spine_2")
    neck = _find_bone_id(bone_layer, "neck")
    leg_bl = _find_bone_id(bone_layer, "thigh_b_near") or _find_bone_id(bone_layer, "leg_bl") or _find_bone_id(bone_layer, "backleg", "l")
    leg_br = _find_bone_id(bone_layer, "thigh_b_far") or _find_bone_id(bone_layer, "leg_br") or _find_bone_id(bone_layer, "backleg", "r")
    thigh_fn = _find_bone_id(bone_layer, "thigh_f_near") or leg_l
    thigh_ff = _find_bone_id(bone_layer, "thigh_f_far") or leg_r
    shin_fn = _find_bone_id(bone_layer, "shin_f_near") or _first_child(thigh_fn)
    shin_ff = _find_bone_id(bone_layer, "shin_f_far") or _first_child(thigh_ff)
    paw_fn = _find_bone_id(bone_layer, "paw_f_near") or _first_child(shin_fn)
    paw_ff = _find_bone_id(bone_layer, "paw_f_far") or _first_child(shin_ff)
    shin_bn = _find_bone_id(bone_layer, "shin_b_near") or _first_child(leg_bl)
    shin_bf = _find_bone_id(bone_layer, "shin_b_far") or _first_child(leg_br)
    paw_bn = _find_bone_id(bone_layer, "paw_b_near") or _first_child(shin_bn)
    paw_bf = _find_bone_id(bone_layer, "paw_b_far") or _first_child(shin_bf)
    tail_1 = _find_bone_id(bone_layer, "tail_1") or _find_bone_id(bone_layer, "tail")
    tail_2 = _find_bone_id(bone_layer, "tail_2") or _first_child(tail_1)
    tail_3 = _find_bone_id(bone_layer, "tail_3") or _first_child(tail_2)
    wing_l = _find_bone_id(bone_layer, "wing", "l")
    wing_r = _find_bone_id(bone_layer, "wing", "r")
    fin_top = _find_bone_id(bone_layer, "fin_top") or _find_bone_id(bone_layer, "fin")
    fin_bot = _find_bone_id(bone_layer, "fin_bot")
    ear_l = _find_bone_id(bone_layer, "ear_near") or _find_bone_id(bone_layer, "ear", "l")
    ear_r = _find_bone_id(bone_layer, "ear_far") or _find_bone_id(bone_layer, "ear", "r")
    trunk_1 = _find_bone_id(bone_layer, "trunk_1") or _find_bone_id(bone_layer, "trunk")
    trunk_2 = _find_bone_id(bone_layer, "trunk_2") or _first_child(trunk_1)
    jaw = _find_bone_id(bone_layer, "jaw") or _find_bone_id(bone_layer, "beak")
    extra = _find_bone_id(bone_layer, "ponytail") or _find_bone_id(bone_layer, "antenna")

    return {
        "head": head,
        "spine": spine,
        "pelvis": pelvis,
        "spine_1": spine_1,
        "spine_2": spine_2,
        "neck": neck,
        "arm_l": arm_l,
        "arm_r": arm_r,
        "forearm_l": forearm_l,
        "forearm_r": forearm_r,
        "leg_l": leg_l,
        "leg_r": leg_r,
        "shin_l": shin_l,
        "shin_r": shin_r,
        "foot_l": foot_l,
        "foot_r": foot_r,
        "leg_bl": leg_bl,
        "leg_br": leg_br,
        "thigh_fn": thigh_fn,
        "thigh_ff": thigh_ff,
        "shin_fn": shin_fn,
        "shin_ff": shin_ff,
        "paw_fn": paw_fn,
        "paw_ff": paw_ff,
        "shin_bn": shin_bn,
        "shin_bf": shin_bf,
        "paw_bn": paw_bn,
        "paw_bf": paw_bf,
        "tail_1": tail_1,
        "tail_2": tail_2,
        "tail_3": tail_3,
        "wing_l": wing_l,
        "wing_r": wing_r,
        "fin_top": fin_top,
        "fin_bot": fin_bot,
        "ear_l": ear_l,
        "ear_r": ear_r,
        "trunk_1": trunk_1,
        "trunk_2": trunk_2,
        "jaw": jaw,
        "extra": extra,
    }


def _rest_angle(bone_layer: BoneLayer, bone_id: str | None, fallback: float = 0.0) -> float:
    if not bone_id:
        return fallback
    bone = bone_layer.get_bone(bone_id)
    return bone.angle if bone is not None else fallback


class _ActionSequencer:
    """OOP helper encapsulating cycle timing, rest-angle offsets, and additive forward travel."""

    def __init__(self, bone_layer: BoneLayer, start_frame: int, end_frame: int | None) -> None:
        self.layer = bone_layer
        self.start = max(0, int(start_frame))
        self.end = int(end_frame) if (end_frame is not None and int(end_frame) > self.start) else None
        self.base_x = float(evaluate_track(bone_layer.tracks["x"], float(self.start)))
        self.base_y = float(evaluate_track(bone_layer.tracks["y"], float(self.start)))
        self.count = 0

    def cycle_timing(self, cycle_len: int, min_span: int = 6) -> tuple[int, int | None, bool]:
        use_cycle = (self.end is None) or (self.end >= self.start + cycle_len)
        span = cycle_len if use_cycle else max(min_span, self.end - self.start)
        return span, (cycle_len if use_cycle else None), use_cycle

    def add_forward_travel(self, cycle_len: int, stride_per_cycle: float, min_span: int = 6) -> tuple[int, int | None]:
        span, c_span, _ = self.cycle_timing(cycle_len, min_span=min_span)
        dir_sign = -1.0 if float(evaluate_track(self.layer.tracks["scale_x"], float(self.start))) < 0.0 else 1.0
        self.count += _kf_layer(self.layer, "x", self.start, self.base_x, interp_override=InterpolationType.LINEAR)
        self.count += _kf_layer(
            self.layer,
            "x",
            self.start + span,
            self.base_x + stride_per_cycle * (span / float(cycle_len)) * dir_sign,
            cycle_span=c_span,
            cycle_additive=True,
            interp_override=InterpolationType.LINEAR,
        )
        return span, c_span


def apply_action_to_bone_layer(
    bone_layer: BoneLayer,
    action_id: str,
    start_frame: int = 0,
    end_frame: int | None = None,
) -> int:
    """Insert procedural keyframes for a reusable character action from start_frame (optionally up to end_frame)."""
    limbs = _resolve_character_limbs(bone_layer)
    head = limbs["head"]
    spine = limbs["spine"]
    arm_l = limbs["arm_l"]
    arm_r = limbs["arm_r"]
    forearm_l = limbs["forearm_l"]
    forearm_r = limbs["forearm_r"]
    leg_l = limbs["leg_l"]
    leg_r = limbs["leg_r"]
    shin_l = limbs["shin_l"]
    shin_r = limbs["shin_r"]
    foot_l = limbs["foot_l"]
    foot_r = limbs["foot_r"]
    leg_bl = limbs["leg_bl"]
    leg_br = limbs["leg_br"]
    tail_1 = limbs["tail_1"]
    tail_2 = limbs["tail_2"]
    wing_l = limbs["wing_l"]
    wing_r = limbs["wing_r"]
    fin_top = limbs["fin_top"]
    fin_bot = limbs["fin_bot"]
    ear_l = limbs["ear_l"]
    ear_r = limbs["ear_r"]
    trunk_1 = limbs["trunk_1"]
    trunk_2 = limbs["trunk_2"]
    jaw = limbs["jaw"]
    extra = limbs["extra"]

    seq = _ActionSequencer(bone_layer, start_frame, end_frame)
    f = seq.start
    end_f = seq.end

    base_x = seq.base_x
    base_y = seq.base_y
    rest_leg_l = _rest_angle(bone_layer, leg_l, 180.0)
    rest_leg_r = _rest_angle(bone_layer, leg_r, 180.0)
    rest_shin_l = _rest_angle(bone_layer, shin_l, 0.0)
    rest_shin_r = _rest_angle(bone_layer, shin_r, 0.0)
    rest_foot_l = _rest_angle(bone_layer, foot_l, 0.0)
    rest_foot_r = _rest_angle(bone_layer, foot_r, 0.0)
    rest_arm_l = _rest_angle(bone_layer, arm_l, -145.0)
    rest_arm_r = _rest_angle(bone_layer, arm_r, 145.0)
    rest_fa_l = _rest_angle(bone_layer, forearm_l, 0.0)
    rest_fa_r = _rest_angle(bone_layer, forearm_r, 0.0)
    rest_spine = _rest_angle(bone_layer, spine, 0.0)
    rest_head = _rest_angle(bone_layer, head, 0.0)
    rest_leg_bl = _rest_angle(bone_layer, leg_bl, 0.0)
    rest_leg_br = _rest_angle(bone_layer, leg_br, 0.0)
    rest_tail_1 = _rest_angle(bone_layer, tail_1, 0.0)
    rest_tail_2 = _rest_angle(bone_layer, tail_2, 0.0)
    rest_wing_l = _rest_angle(bone_layer, wing_l, 0.0)
    rest_wing_r = _rest_angle(bone_layer, wing_r, 0.0)
    rest_fin_top = _rest_angle(bone_layer, fin_top, 0.0)
    rest_fin_bot = _rest_angle(bone_layer, fin_bot, 0.0)
    rest_ear_l = _rest_angle(bone_layer, ear_l, 0.0)
    rest_ear_r = _rest_angle(bone_layer, ear_r, 0.0)
    rest_trunk_1 = _rest_angle(bone_layer, trunk_1, 0.0)
    rest_trunk_2 = _rest_angle(bone_layer, trunk_2, 0.0)
    rest_jaw = _rest_angle(bone_layer, jaw, 0.0)
    rest_extra = _rest_angle(bone_layer, extra, 0.0)
    count = 0

    def _steps(step_len: int, default_steps: int) -> int:
        if end_f is None:
            return default_steps
        return max(2, (end_f - f) // step_len + 1)

    if action_id == "idle":
        cycle_len = 24
        if end_f is not None and end_f < f + cycle_len:
            mid_t = f + max(1, (end_f - f) // 2)
            count += _kf_layer(bone_layer, "y", f, base_y)
            count += _kf_bone(bone_layer, head, f, rest_head + 3.0)
            count += _kf_layer(bone_layer, "y", mid_t, base_y - 5.0)
            count += _kf_bone(bone_layer, head, mid_t, rest_head - 3.0)
            count += _kf_layer(bone_layer, "y", end_f, base_y)
            count += _kf_bone(bone_layer, head, end_f, rest_head)
        else:
            count += _kf_layer(bone_layer, "y", f, base_y)
            count += _kf_bone(bone_layer, head, f, rest_head + 3.0)
            count += _kf_bone(bone_layer, tail_1, f, rest_tail_1 - 8.0)
            count += _kf_bone(bone_layer, tail_2, f, rest_tail_2 - 12.0)
            count += _kf_bone(bone_layer, wing_l, f, rest_wing_l - 5.0)
            count += _kf_bone(bone_layer, wing_r, f, rest_wing_r + 5.0)
            count += _kf_bone(bone_layer, fin_top, f, rest_fin_top - 6.0)
            count += _kf_bone(bone_layer, ear_l, f, rest_ear_l - 4.0)
            count += _kf_bone(bone_layer, ear_r, f, rest_ear_r + 4.0)
            count += _kf_bone(bone_layer, trunk_1, f, rest_trunk_1 - 5.0)
            count += _kf_bone(bone_layer, extra, f, rest_extra - 5.0)
            count += _kf_layer(bone_layer, "y", f + 12, base_y - 5.0)
            count += _kf_bone(bone_layer, head, f + 12, rest_head - 3.0)
            count += _kf_bone(bone_layer, tail_1, f + 12, rest_tail_1 + 10.0)
            count += _kf_bone(bone_layer, tail_2, f + 12, rest_tail_2 + 14.0)
            count += _kf_bone(bone_layer, wing_l, f + 12, rest_wing_l + 6.0)
            count += _kf_bone(bone_layer, wing_r, f + 12, rest_wing_r - 6.0)
            count += _kf_bone(bone_layer, fin_top, f + 12, rest_fin_top + 6.0)
            count += _kf_bone(bone_layer, ear_l, f + 12, rest_ear_l + 4.0)
            count += _kf_bone(bone_layer, ear_r, f + 12, rest_ear_r - 4.0)
            count += _kf_bone(bone_layer, trunk_1, f + 12, rest_trunk_1 + 6.0)
            count += _kf_bone(bone_layer, extra, f + 12, rest_extra + 5.0)
            count += _kf_layer(bone_layer, "y", f + cycle_len, base_y, cycle_span=cycle_len)
            count += _kf_bone(bone_layer, head, f + cycle_len, rest_head + 3.0, cycle_span=cycle_len)
            count += _kf_bone(bone_layer, tail_1, f + cycle_len, rest_tail_1 - 8.0, cycle_span=cycle_len)
            count += _kf_bone(bone_layer, tail_2, f + cycle_len, rest_tail_2 - 12.0, cycle_span=cycle_len)
            count += _kf_bone(bone_layer, wing_l, f + cycle_len, rest_wing_l - 5.0, cycle_span=cycle_len)
            count += _kf_bone(bone_layer, wing_r, f + cycle_len, rest_wing_r + 5.0, cycle_span=cycle_len)
            count += _kf_bone(bone_layer, fin_top, f + cycle_len, rest_fin_top - 6.0, cycle_span=cycle_len)
            count += _kf_bone(bone_layer, ear_l, f + cycle_len, rest_ear_l - 4.0, cycle_span=cycle_len)
            count += _kf_bone(bone_layer, ear_r, f + cycle_len, rest_ear_r + 4.0, cycle_span=cycle_len)
            count += _kf_bone(bone_layer, trunk_1, f + cycle_len, rest_trunk_1 - 5.0, cycle_span=cycle_len)
            count += _kf_bone(bone_layer, extra, f + cycle_len, rest_extra - 5.0, cycle_span=cycle_len)
            if end_f is not None and end_f > f + cycle_len:
                count += _kf_layer(bone_layer, "y", end_f, base_y)
                count += _kf_bone(bone_layer, head, end_f, rest_head)

    elif action_id == "walk":
        # Natural 24-frame 8-pose Disney/Richard Williams Walk Cycle
        # Contact -> Down (Recoil) -> Passing -> Up (High Point) x2 with knee bend, forearm follow-through,
        # subtle torso lean, head counter-nod, and smooth additive forward travel.
        cycle_len = 24
        use_cycle = (end_f is None) or (end_f >= f + cycle_len)
        span = cycle_len if use_cycle else max(8, end_f - f)
        c_span = cycle_len if use_cycle else None
        dir_sign = -1.0 if float(evaluate_track(bone_layer.tracks["scale_x"], float(f))) < 0.0 else 1.0
        stride_x = 136.0 * (span / float(cycle_len)) * dir_sign

        t_end = f + span
        count += _kf_layer(bone_layer, "x", f, base_x, interp_override=InterpolationType.LINEAR)
        count += _kf_layer(
            bone_layer,
            "x",
            t_end,
            base_x + stride_x,
            cycle_span=c_span,
            cycle_additive=True,
            interp_override=InterpolationType.LINEAR,
        )

        # (frac, dy, legL, legR, shinL, shinR, footL, footR, armL, armR, faL, faR, spine_lean, head_nod)
        # Positive leg angle = forward swing; positive shin angle = backward knee bend
        poses_8 = [
            (0.000,  0.0,  22.0, -20.0,  4.0, 14.0, -10.0,  16.0, -18.0,  18.0,  -8.0, -18.0,  4.0, -2.0),  # 0: Contact L
            (0.125,  6.0,  16.0, -14.0, 16.0, 26.0,   0.0,  22.0, -21.0,  21.0,  -6.0, -22.0,  5.5, -3.0),  # 1: Down (Recoil)
            (0.250, -1.0,   0.0,   4.0,  6.0, 38.0,   0.0,  10.0,  -3.0,   3.0, -14.0, -12.0,  3.5, -1.0),  # 2: Passing R
            (0.375, -8.0, -13.0,  19.0,  4.0, 18.0,  12.0,  -6.0,  13.0, -13.0, -18.0,  -6.0,  2.5,  0.5),  # 3: Up (High)
            (0.500,  0.0, -20.0,  22.0, 14.0,  4.0,  16.0, -10.0,  18.0, -18.0, -18.0,  -8.0,  4.0, -2.0),  # 4: Contact R
            (0.625,  6.0, -14.0,  16.0, 26.0, 16.0,  22.0,   0.0,  21.0, -21.0, -22.0,  -6.0,  5.5, -3.0),  # 5: Down (Recoil)
            (0.750, -1.0,   4.0,   0.0, 38.0,  6.0,  10.0,   0.0,   3.0,  -3.0, -12.0, -14.0,  3.5, -1.0),  # 6: Passing L
            (0.875, -8.0,  19.0, -13.0, 18.0,  4.0,  -6.0,  12.0, -13.0,  13.0,  -6.0, -18.0,  2.5,  0.5),  # 7: Up (High)
            (1.000,  0.0,  22.0, -20.0,  4.0, 14.0, -10.0,  16.0, -18.0,  18.0,  -8.0, -18.0,  4.0, -2.0),  # 8: Loop close
        ]
        for idx_p, (frac, dy, ll, lr, sl, sr, fl, fr, al, ar, fal, far, sp_l, hd_n) in enumerate(poses_8):
            t = f + int(round(span * frac))
            is_last = idx_p == len(poses_8) - 1
            cyc = c_span if is_last else None
            if is_last and not use_cycle:
                dy = ll = lr = sl = sr = fl = fr = al = ar = fal = far = sp_l = hd_n = 0.0
            count += _kf_layer(bone_layer, "y", t, base_y + dy, cycle_span=cyc)
            count += _kf_bone(bone_layer, spine, t, rest_spine + sp_l, cycle_span=cyc)
            count += _kf_bone(bone_layer, head, t, rest_head + hd_n, cycle_span=cyc)
            # Quadruped back legs (diagonal pair trot), tails, ears, wings, fins, trunk, ponytail/antenna
            count += _kf_bone(bone_layer, leg_bl, t, rest_leg_bl + lr * 0.9, cycle_span=cyc)
            count += _kf_bone(bone_layer, leg_br, t, rest_leg_br + ll * 0.9, cycle_span=cyc)
            count += _kf_bone(bone_layer, tail_1, t, rest_tail_1 + ll * 0.65, cycle_span=cyc)
            count += _kf_bone(bone_layer, tail_2, t, rest_tail_2 + lr * 0.85, cycle_span=cyc)
            count += _kf_bone(bone_layer, ear_l, t, rest_ear_l + dy * 1.4, cycle_span=cyc)
            count += _kf_bone(bone_layer, ear_r, t, rest_ear_r - dy * 1.4, cycle_span=cyc)
            count += _kf_bone(bone_layer, wing_l, t, rest_wing_l + dy * 3.0, cycle_span=cyc)
            count += _kf_bone(bone_layer, wing_r, t, rest_wing_r - dy * 3.0, cycle_span=cyc)
            count += _kf_bone(bone_layer, fin_top, t, rest_fin_top + ll * 0.5, cycle_span=cyc)
            count += _kf_bone(bone_layer, fin_bot, t, rest_fin_bot - ll * 0.5, cycle_span=cyc)
            count += _kf_bone(bone_layer, trunk_1, t, rest_trunk_1 + dy * 1.6, cycle_span=cyc)
            count += _kf_bone(bone_layer, trunk_2, t, rest_trunk_2 - dy * 2.0, cycle_span=cyc)
            count += _kf_bone(bone_layer, extra, t, rest_extra + dy * 1.8, cycle_span=cyc)
            count += _kf_bone(bone_layer, leg_l, t, rest_leg_l + ll, cycle_span=cyc)
            count += _kf_bone(bone_layer, leg_r, t, rest_leg_r + lr, cycle_span=cyc)
            count += _kf_bone(bone_layer, shin_l, t, rest_shin_l + sl, cycle_span=cyc)
            count += _kf_bone(bone_layer, shin_r, t, rest_shin_r + sr, cycle_span=cyc)
            count += _kf_bone(bone_layer, foot_l, t, rest_foot_l + fl, cycle_span=cyc)
            count += _kf_bone(bone_layer, foot_r, t, rest_foot_r + fr, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_l, t, rest_arm_l + al, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_r, t, rest_arm_r + ar, cycle_span=cyc)
            count += _kf_bone(bone_layer, forearm_l, t, rest_fa_l + fal, cycle_span=cyc)
            count += _kf_bone(bone_layer, forearm_r, t, rest_fa_r + far, cycle_span=cyc)
        if end_f is not None and end_f > t_end:
            end_x = base_x + stride_x * ((end_f - f) / float(span))
            count += _kf_layer(bone_layer, "x", end_f, end_x)
            count += _kf_layer(bone_layer, "y", end_f, base_y)
            for bid, r_ang in (
                (spine, rest_spine), (head, rest_head),
                (leg_l, rest_leg_l), (leg_r, rest_leg_r),
                (shin_l, rest_shin_l), (shin_r, rest_shin_r),
                (foot_l, rest_foot_l), (foot_r, rest_foot_r),
                (arm_l, rest_arm_l), (arm_r, rest_arm_r),
                (forearm_l, rest_fa_l), (forearm_r, rest_fa_r),
            ):
                count += _kf_bone(bone_layer, bid, end_f, r_ang)

    elif action_id == "run":
        # Energetic 16-frame 8-pose Run Cycle with knee lift, elbow pump, forward lean & additive travel
        cycle_len = 16
        use_cycle = (end_f is None) or (end_f >= f + cycle_len)
        span = cycle_len if use_cycle else max(8, end_f - f)
        c_span = cycle_len if use_cycle else None
        dir_sign = -1.0 if float(evaluate_track(bone_layer.tracks["scale_x"], float(f))) < 0.0 else 1.0
        stride_x = 220.0 * (span / float(cycle_len)) * dir_sign

        t_end = f + span
        count += _kf_layer(bone_layer, "x", f, base_x, interp_override=InterpolationType.LINEAR)
        count += _kf_layer(
            bone_layer,
            "x",
            t_end,
            base_x + stride_x,
            cycle_span=c_span,
            cycle_additive=True,
            interp_override=InterpolationType.LINEAR,
        )

        poses_r8 = [
            (0.000,   0.0,  38.0, -34.0, 12.0, 48.0, -14.0,  24.0, -34.0,  36.0, -32.0, -52.0, 12.0, -5.0),
            (0.125,   9.0,  26.0, -24.0, 30.0, 62.0,   0.0,  28.0, -38.0,  40.0, -28.0, -58.0, 14.0, -6.0),
            (0.250,  -4.0,  -2.0,  14.0, 14.0, 68.0,   8.0,  12.0,  -4.0,   4.0, -44.0, -36.0, 11.0, -4.0),
            (0.375, -16.0, -26.0,  38.0, 26.0, 32.0,  20.0,  -8.0,  28.0, -28.0, -52.0, -26.0, 10.0, -3.0),
            (0.500,   0.0, -34.0,  38.0, 48.0, 12.0,  24.0, -14.0,  36.0, -34.0, -52.0, -32.0, 12.0, -5.0),
            (0.625,   9.0, -24.0,  26.0, 62.0, 30.0,  28.0,   0.0,  40.0, -38.0, -58.0, -28.0, 14.0, -6.0),
            (0.750,  -4.0,  14.0,  -2.0, 68.0, 14.0,  12.0,   8.0,   4.0,  -4.0, -36.0, -44.0, 11.0, -4.0),
            (0.875, -16.0,  38.0, -26.0, 32.0, 26.0,  -8.0,  20.0, -28.0,  28.0, -26.0, -52.0, 10.0, -3.0),
            (1.000,   0.0,  38.0, -34.0, 12.0, 48.0, -14.0,  24.0, -34.0,  36.0, -32.0, -52.0, 12.0, -5.0),
        ]
        for idx_p, (frac, dy, ll, lr, sl, sr, fl, fr, al, ar, fal, far, sp_l, hd_n) in enumerate(poses_r8):
            t = f + int(round(span * frac))
            is_last = idx_p == len(poses_r8) - 1
            cyc = c_span if is_last else None
            if is_last and not use_cycle:
                dy = ll = lr = sl = sr = fl = fr = al = ar = fal = far = sp_l = hd_n = 0.0
            count += _kf_layer(bone_layer, "y", t, base_y + dy, cycle_span=cyc)
            count += _kf_bone(bone_layer, spine, t, rest_spine + sp_l, cycle_span=cyc)
            count += _kf_bone(bone_layer, head, t, rest_head + hd_n, cycle_span=cyc)
            # Quadruped back legs (diagonal pair trot), tails, ears, wings, fins, trunk, ponytail/antenna
            count += _kf_bone(bone_layer, leg_bl, t, rest_leg_bl + lr * 0.9, cycle_span=cyc)
            count += _kf_bone(bone_layer, leg_br, t, rest_leg_br + ll * 0.9, cycle_span=cyc)
            count += _kf_bone(bone_layer, tail_1, t, rest_tail_1 + ll * 0.65, cycle_span=cyc)
            count += _kf_bone(bone_layer, tail_2, t, rest_tail_2 + lr * 0.85, cycle_span=cyc)
            count += _kf_bone(bone_layer, ear_l, t, rest_ear_l + dy * 1.4, cycle_span=cyc)
            count += _kf_bone(bone_layer, ear_r, t, rest_ear_r - dy * 1.4, cycle_span=cyc)
            count += _kf_bone(bone_layer, wing_l, t, rest_wing_l + dy * 3.0, cycle_span=cyc)
            count += _kf_bone(bone_layer, wing_r, t, rest_wing_r - dy * 3.0, cycle_span=cyc)
            count += _kf_bone(bone_layer, fin_top, t, rest_fin_top + ll * 0.5, cycle_span=cyc)
            count += _kf_bone(bone_layer, fin_bot, t, rest_fin_bot - ll * 0.5, cycle_span=cyc)
            count += _kf_bone(bone_layer, trunk_1, t, rest_trunk_1 + dy * 1.6, cycle_span=cyc)
            count += _kf_bone(bone_layer, trunk_2, t, rest_trunk_2 - dy * 2.0, cycle_span=cyc)
            count += _kf_bone(bone_layer, extra, t, rest_extra + dy * 1.8, cycle_span=cyc)
            count += _kf_bone(bone_layer, leg_l, t, rest_leg_l + ll, cycle_span=cyc)
            count += _kf_bone(bone_layer, leg_r, t, rest_leg_r + lr, cycle_span=cyc)
            count += _kf_bone(bone_layer, shin_l, t, rest_shin_l + sl, cycle_span=cyc)
            count += _kf_bone(bone_layer, shin_r, t, rest_shin_r + sr, cycle_span=cyc)
            count += _kf_bone(bone_layer, foot_l, t, rest_foot_l + fl, cycle_span=cyc)
            count += _kf_bone(bone_layer, foot_r, t, rest_foot_r + fr, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_l, t, rest_arm_l + al, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_r, t, rest_arm_r + ar, cycle_span=cyc)
            count += _kf_bone(bone_layer, forearm_l, t, rest_fa_l + fal, cycle_span=cyc)
            count += _kf_bone(bone_layer, forearm_r, t, rest_fa_r + far, cycle_span=cyc)
        if end_f is not None and end_f > t_end:
            end_x = base_x + stride_x * ((end_f - f) / float(span))
            count += _kf_layer(bone_layer, "x", end_f, end_x)
            count += _kf_layer(bone_layer, "y", end_f, base_y)
            for bid, r_ang in (
                (spine, rest_spine), (head, rest_head),
                (leg_l, rest_leg_l), (leg_r, rest_leg_r),
                (shin_l, rest_shin_l), (shin_r, rest_shin_r),
                (foot_l, rest_foot_l), (foot_r, rest_foot_r),
                (arm_l, rest_arm_l), (arm_r, rest_arm_r),
                (forearm_l, rest_fa_l), (forearm_r, rest_fa_r),
            ):
                count += _kf_bone(bone_layer, bid, end_f, r_ang)

    elif action_id == "jump":
        for dt, dy, rot_arm in [(0, 0, rest_arm_r), (6, 12, rest_arm_r + 20), (14, -95, rest_arm_r - 105), (22, 0, rest_arm_r)]:
            t = f + dt
            if end_f is not None and t > end_f:
                t = end_f
            count += _kf_layer(bone_layer, "y", t, base_y + dy)
            count += _kf_bone(bone_layer, arm_r, t, rot_arm)
            count += _kf_bone(bone_layer, arm_l, t, -rot_arm)

    elif action_id == "wave":
        n = _steps(8, 6)
        wave_bone = arm_r or wing_l or leg_l or fin_top or tail_1 or head
        rest_w = _rest_angle(bone_layer, wave_bone, 0.0)
        for i in range(n):
            t = min(end_f, f + i * 8) if end_f is not None else f + i * 8
            if arm_r is not None:
                ang = rest_arm_r if (i == 0 or i == n - 1) else (45.0 if i % 2 else 75.0)
                count += _kf_bone(bone_layer, arm_r, t, ang)
            else:
                delta_w = 0.0 if (i == 0 or i == n - 1) else (-28.0 if i % 2 else 18.0)
                count += _kf_bone(bone_layer, wave_bone, t, rest_w + delta_w)
            count += _kf_bone(bone_layer, head, t, rest_head + (6.0 if i % 2 else -4.0))

    elif action_id == "talk":
        n = _steps(6, 5)
        for i in range(n):
            t = min(end_f, f + i * 6) if end_f is not None else f + i * 6
            count += _kf_bone(bone_layer, head, t, rest_head + (7.0 if i % 2 else -5.0))
            count += _kf_bone(bone_layer, arm_r, t, 95.0 if i % 2 else 125.0)
            count += _kf_bone(bone_layer, jaw, t, rest_jaw + (18.0 if i % 2 else 0.0))

    elif action_id == "eat":
        n = _steps(7, 5)
        for i in range(n):
            t = min(end_f, f + i * 7) if end_f is not None else f + i * 7
            count += _kf_bone(bone_layer, arm_r, t, 35.0 if i % 2 else 95.0)
            count += _kf_bone(bone_layer, head, t, rest_head + (10.0 if i % 2 else -4.0))
            count += _kf_bone(bone_layer, jaw, t, rest_jaw + (24.0 if i % 2 else 0.0))
            count += _kf_bone(bone_layer, trunk_1, t, rest_trunk_1 + (-28.0 if i % 2 else 12.0))
            count += _kf_bone(bone_layer, trunk_2, t, rest_trunk_2 + (-35.0 if i % 2 else 8.0))

    elif action_id == "sit":
        count += _kf_layer(bone_layer, "y", f, base_y)
        count += _kf_layer(bone_layer, "y", f + 10, base_y + 45)
        count += _kf_bone(bone_layer, leg_l, f + 10, 95.0)
        count += _kf_bone(bone_layer, leg_r, f + 10, 95.0)

    elif action_id == "laugh":
        for i in range(6):
            t = f + i * 4
            count += _kf_layer(bone_layer, "y", t, base_y - (10 if i % 2 else 0))
            count += _kf_bone(bone_layer, head, t, -14.0 if i % 2 else 4.0)
            count += _kf_bone(bone_layer, spine, t, -8.0 if i % 2 else 2.0)

    elif action_id == "cry":
        for i in range(5):
            t = f + i * 6
            count += _kf_bone(bone_layer, head, t, rest_head + 18.0)
            count += _kf_bone(bone_layer, arm_l, t, -45.0 if i % 2 else -55.0)
            count += _kf_bone(bone_layer, arm_r, t, 45.0 if i % 2 else 55.0)
            count += _kf_bone(bone_layer, ear_l, t, rest_ear_l + (18.0 if i % 2 else 12.0))
            count += _kf_bone(bone_layer, tail_1, t, rest_tail_1 - 15.0)
            count += _kf_layer(bone_layer, "y", t, base_y + (4.0 if i % 2 else 0.0))

    elif action_id == "fall":
        count += _kf_layer(bone_layer, "rotation", f, 0.0)
        count += _kf_layer(bone_layer, "rotation", f + 12, -90.0)
        count += _kf_layer(bone_layer, "y", f + 12, base_y + 65.0)

    elif action_id == "think":
        count += _kf_bone(bone_layer, head, f + 8, rest_head - 12.0)
        count += _kf_bone(bone_layer, arm_r, f + 8, 42.0)
        count += _kf_bone(bone_layer, ear_l, f + 8, rest_ear_l - 14.0)
        count += _kf_bone(bone_layer, tail_1, f + 8, rest_tail_1 + 10.0)
        count += _kf_layer(bone_layer, "y", f + 8, base_y - 3.0)

    elif action_id == "scared":
        for i in range(8):
            t = f + i * 3
            count += _kf_layer(bone_layer, "x", t, base_x + (-8 if i % 2 else 8))
            count += _kf_bone(bone_layer, arm_l, t, -35.0)
            count += _kf_bone(bone_layer, arm_r, t, 35.0)

    elif action_id == "ghost_float":
        for i, dy in enumerate([0, -35, -10, -40, 0]):
            count += _kf_layer(bone_layer, "y", f + i * 12, base_y + dy)
            count += _kf_bone(bone_layer, arm_l, f + i * 12, -110.0)
            count += _kf_bone(bone_layer, arm_r, f + i * 12, 110.0)

    elif action_id == "angry_stomp":
        for i in range(4):
            t = f + i * 6
            count += _kf_layer(bone_layer, "y", t, base_y - (18 if i % 2 else 0))
            count += _kf_bone(bone_layer, leg_r, t, 145.0 if i % 2 else 180.0)
            count += _kf_bone(bone_layer, head, t, 12.0)

    elif action_id == "fly":
        # Smooth 16-frame looping wing flap + buoyant forward flight (Bird, Dragon, Ghost)
        span, c_span = seq.add_forward_travel(16, 150.0)
        count += seq.count
        seq.count = 0
        for idx_p, (frac, dy, wl, wr, tl, hd) in enumerate([
            (0.00,   0.0, -34.0,  34.0, -10.0, -4.0),
            (0.25, -16.0,  36.0, -36.0,  14.0,  3.0),
            (0.50,  -4.0,  22.0, -22.0,   8.0,  2.0),
            (0.75,  10.0, -28.0,  28.0, -12.0, -5.0),
            (1.00,   0.0, -34.0,  34.0, -10.0, -4.0),
        ]):
            t = f + int(round(span * frac))
            cyc = c_span if idx_p == 4 else None
            count += _kf_layer(bone_layer, "y", t, base_y + dy, cycle_span=cyc)
            count += _kf_bone(bone_layer, wing_l, t, rest_wing_l + wl, cycle_span=cyc)
            count += _kf_bone(bone_layer, wing_r, t, rest_wing_r + wr, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_l, t, rest_arm_l + wl * 0.7, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_r, t, rest_arm_r + wr * 0.7, cycle_span=cyc)
            count += _kf_bone(bone_layer, tail_1, t, rest_tail_1 + tl, cycle_span=cyc)
            count += _kf_bone(bone_layer, tail_2, t, rest_tail_2 + tl * 1.2, cycle_span=cyc)
            count += _kf_bone(bone_layer, head, t, rest_head + hd, cycle_span=cyc)

    elif action_id == "swim":
        # Smooth 20-frame looping S-wave tail swim + fin flutter + forward glide (Fish & aquatic)
        span, c_span = seq.add_forward_travel(20, 120.0)
        count += seq.count
        seq.count = 0
        for idx_p, (frac, dy, t1, t2, ft, fb) in enumerate([
            (0.00,  0.0,  22.0, -14.0,  14.0, -14.0),
            (0.25, -8.0,   0.0,  28.0, -12.0,  12.0),
            (0.50,  0.0, -22.0,  14.0, -14.0,  14.0),
            (0.75,  8.0,   0.0, -28.0,  12.0, -12.0),
            (1.00,  0.0,  22.0, -14.0,  14.0, -14.0),
        ]):
            t = f + int(round(span * frac))
            cyc = c_span if idx_p == 4 else None
            count += _kf_layer(bone_layer, "y", t, base_y + dy, cycle_span=cyc)
            count += _kf_bone(bone_layer, tail_1, t, rest_tail_1 + t1, cycle_span=cyc)
            count += _kf_bone(bone_layer, tail_2, t, rest_tail_2 + t2, cycle_span=cyc)
            count += _kf_bone(bone_layer, fin_top, t, rest_fin_top + ft, cycle_span=cyc)
            count += _kf_bone(bone_layer, fin_bot, t, rest_fin_bot + fb, cycle_span=cyc)
            count += _kf_bone(bone_layer, head, t, rest_head - t1 * 0.25, cycle_span=cyc)

    elif action_id == "wag_tail":
        # Happy 12-frame looping tail wag + ear bounce + trunk/antenna wiggle (Dog, Cat, Rabbit, Elephant, Dragon)
        span, c_span, _ = seq.cycle_timing(12, min_span=4)
        for idx_p, (frac, dy, t1, t2, ear, hd, trk) in enumerate([
            (0.00,  0.0, -26.0, -34.0, -10.0, -6.0, -14.0),
            (0.25, -5.0,   0.0, -12.0,   6.0,  0.0,   4.0),
            (0.50,  0.0,  26.0,  34.0,  10.0,  6.0,  16.0),
            (0.75, -5.0,   0.0,  12.0,  -6.0,  0.0,  -4.0),
            (1.00,  0.0, -26.0, -34.0, -10.0, -6.0, -14.0),
        ]):
            t = f + int(round(span * frac))
            cyc = c_span if idx_p == 4 else None
            count += _kf_layer(bone_layer, "y", t, base_y + dy, cycle_span=cyc)
            count += _kf_bone(bone_layer, tail_1, t, rest_tail_1 + t1, cycle_span=cyc)
            count += _kf_bone(bone_layer, tail_2, t, rest_tail_2 + t2, cycle_span=cyc)
            count += _kf_bone(bone_layer, ear_l, t, rest_ear_l + ear, cycle_span=cyc)
            count += _kf_bone(bone_layer, ear_r, t, rest_ear_r - ear, cycle_span=cyc)
            count += _kf_bone(bone_layer, head, t, rest_head + hd, cycle_span=cyc)
            count += _kf_bone(bone_layer, trunk_1, t, rest_trunk_1 + trk, cycle_span=cyc)
            count += _kf_bone(bone_layer, trunk_2, t, rest_trunk_2 + trk * 1.2, cycle_span=cyc)
            count += _kf_bone(bone_layer, extra, t, rest_extra + t1 * 0.6, cycle_span=cyc)

    elif action_id == "hop":
        # Cute 18-frame looping hop cycle + ear flop + forward travel (Rabbit, Dog, Cat, Kids)
        span, c_span = seq.add_forward_travel(18, 110.0)
        count += seq.count
        seq.count = 0
        for idx_p, (frac, dy, lg, arm, ear, sp) in enumerate([
            (0.00,   0.0,   0.0,   0.0,   0.0,   0.0),
            (0.20,  14.0,  26.0, -20.0,  14.0,  10.0),  # Crouch anticipation
            (0.50, -58.0, -24.0,  34.0, -24.0,  -8.0),  # Apex
            (0.80,  10.0,  20.0, -14.0,  18.0,   8.0),  # Land squash
            (1.00,   0.0,   0.0,   0.0,   0.0,   0.0),
        ]):
            t = f + int(round(span * frac))
            cyc = c_span if idx_p == 4 else None
            count += _kf_layer(bone_layer, "y", t, base_y + dy, cycle_span=cyc)
            count += _kf_bone(bone_layer, leg_l, t, rest_leg_l + lg, cycle_span=cyc)
            count += _kf_bone(bone_layer, leg_r, t, rest_leg_r + lg, cycle_span=cyc)
            count += _kf_bone(bone_layer, leg_bl, t, rest_leg_bl + lg, cycle_span=cyc)
            count += _kf_bone(bone_layer, leg_br, t, rest_leg_br + lg, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_l, t, rest_arm_l + arm, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_r, t, rest_arm_r - arm, cycle_span=cyc)
            count += _kf_bone(bone_layer, ear_l, t, rest_ear_l + ear, cycle_span=cyc)
            count += _kf_bone(bone_layer, ear_r, t, rest_ear_r - ear, cycle_span=cyc)
            count += _kf_bone(bone_layer, spine, t, rest_spine + sp, cycle_span=cyc)

    elif action_id == "sampeah":
        # Respectful Khmer Sampeah / Bow: hands together at chest, spine & head bow smoothly
        for dt, dy, sp, hd, al, ar, fal, far in [
            (0,   0.0,  0.0,  0.0,   0.0,   0.0,   0.0,   0.0),
            (8,   4.0, 14.0, 16.0,  38.0, -38.0,  55.0, -55.0),
            (18,  5.0, 18.0, 22.0,  42.0, -42.0,  62.0, -62.0),
            (28,  0.0,  0.0,  0.0,   0.0,   0.0,   0.0,   0.0),
        ]:
            t = f + dt
            count += _kf_layer(bone_layer, "y", t, base_y + dy)
            count += _kf_bone(bone_layer, spine, t, rest_spine + sp)
            count += _kf_bone(bone_layer, head, t, rest_head + hd)
            count += _kf_bone(bone_layer, arm_l, t, rest_arm_l + al)
            count += _kf_bone(bone_layer, arm_r, t, rest_arm_r + ar)
            count += _kf_bone(bone_layer, forearm_l, t, rest_fa_l + fal)
            count += _kf_bone(bone_layer, forearm_r, t, rest_fa_r + far)

    elif action_id == "dance":
        # Joyful 24-frame looping dance groove with hip bounce, arm swing, head bob, tail/ear rhythm
        span, c_span, _ = seq.cycle_timing(24, min_span=8)
        for idx_p, (frac, dy, sp, hd, al, ar, fal, far, lg) in enumerate([
            (0.00,   0.0,  -8.0,  6.0, -45.0,  55.0, -30.0,  35.0,  10.0),
            (0.25, -14.0,   0.0, -6.0, -70.0,  25.0, -45.0,  15.0, -10.0),
            (0.50,   0.0,   8.0,  6.0,  55.0, -45.0,  35.0, -30.0, -10.0),
            (0.75, -14.0,   0.0, -6.0,  25.0, -70.0,  15.0, -45.0,  10.0),
            (1.00,   0.0,  -8.0,  6.0, -45.0,  55.0, -30.0,  35.0,  10.0),
        ]):
            t = f + int(round(span * frac))
            cyc = c_span if idx_p == 4 else None
            count += _kf_layer(bone_layer, "y", t, base_y + dy, cycle_span=cyc)
            count += _kf_bone(bone_layer, spine, t, rest_spine + sp, cycle_span=cyc)
            count += _kf_bone(bone_layer, head, t, rest_head + hd, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_l, t, rest_arm_l + al, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_r, t, rest_arm_r + ar, cycle_span=cyc)
            count += _kf_bone(bone_layer, forearm_l, t, rest_fa_l + fal, cycle_span=cyc)
            count += _kf_bone(bone_layer, forearm_r, t, rest_fa_r + far, cycle_span=cyc)
            count += _kf_bone(bone_layer, leg_l, t, rest_leg_l + lg, cycle_span=cyc)
            count += _kf_bone(bone_layer, leg_r, t, rest_leg_r - lg, cycle_span=cyc)
            count += _kf_bone(bone_layer, tail_1, t, rest_tail_1 + sp * 2.5, cycle_span=cyc)
            count += _kf_bone(bone_layer, ear_l, t, rest_ear_l + dy, cycle_span=cyc)
            count += _kf_bone(bone_layer, ear_r, t, rest_ear_r - dy, cycle_span=cyc)
            count += _kf_bone(bone_layer, extra, t, rest_extra + sp * 2.0, cycle_span=cyc)

    elif action_id == "clap":
        # 16-frame looping clap hands with cheerful head nod
        span, c_span, _ = seq.cycle_timing(16, min_span=6)
        for idx_p, (frac, dy, al, ar, fal, far, hd) in enumerate([
            (0.00,  0.0,  20.0, -20.0,  35.0, -35.0,  0.0),
            (0.25, -4.0,  46.0, -46.0,  68.0, -68.0,  5.0),
            (0.50,  0.0,  22.0, -22.0,  30.0, -30.0, -3.0),
            (0.75, -4.0,  46.0, -46.0,  68.0, -68.0,  5.0),
            (1.00,  0.0,  20.0, -20.0,  35.0, -35.0,  0.0),
        ]):
            t = f + int(round(span * frac))
            cyc = c_span if idx_p == 4 else None
            count += _kf_layer(bone_layer, "y", t, base_y + dy, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_l, t, rest_arm_l + al, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_r, t, rest_arm_r + ar, cycle_span=cyc)
            count += _kf_bone(bone_layer, forearm_l, t, rest_fa_l + fal, cycle_span=cyc)
            count += _kf_bone(bone_layer, forearm_r, t, rest_fa_r + far, cycle_span=cyc)
            count += _kf_bone(bone_layer, head, t, rest_head + hd, cycle_span=cyc)
            count += _kf_bone(bone_layer, wing_l, t, rest_wing_l + al * 0.5, cycle_span=cyc)
            count += _kf_bone(bone_layer, wing_r, t, rest_wing_r + ar * 0.5, cycle_span=cyc)

    elif action_id == "point":
        # Point forward decisively
        for dt, sp, hd, ar, far in [
            (0,   0.0,  0.0,   0.0,   0.0),
            (7,   6.0, -4.0, -78.0, -12.0),
            (18,  6.0, -2.0, -82.0,  -8.0),
            (26,  0.0,  0.0,   0.0,   0.0),
        ]:
            t = f + dt
            count += _kf_bone(bone_layer, spine, t, rest_spine + sp)
            count += _kf_bone(bone_layer, head, t, rest_head + hd)
            count += _kf_bone(bone_layer, arm_r, t, rest_arm_r + ar)
            count += _kf_bone(bone_layer, forearm_r, t, rest_fa_r + far)
            count += _kf_bone(bone_layer, trunk_1, t, rest_trunk_1 + ar * 0.4)
            count += _kf_layer(bone_layer, "y", t, base_y - (3.0 if dt in (7, 18) else 0.0))

    elif action_id == "nod_yes":
        # 16-frame looping friendly head nod
        cycle_len = 16
        use_cycle = (end_f is None) or (end_f >= f + cycle_len)
        span = cycle_len if use_cycle else max(6, end_f - f)
        c_span = cycle_len if use_cycle else None
        for idx_p, (frac, hd, sp) in enumerate([
            (0.00,  -4.0, -1.0),
            (0.25,  16.0,  3.0),
            (0.50,  -4.0, -1.0),
            (0.75,  14.0,  2.5),
            (1.00,  -4.0, -1.0),
        ]):
            t = f + int(round(span * frac))
            cyc = c_span if idx_p == 4 else None
            count += _kf_bone(bone_layer, head, t, rest_head + hd, cycle_span=cyc)
            count += _kf_bone(bone_layer, spine, t, rest_spine + sp, cycle_span=cyc)
            count += _kf_bone(bone_layer, ear_l, t, rest_ear_l + hd * 0.6, cycle_span=cyc)
            count += _kf_layer(bone_layer, "y", t, base_y + (2.0 if hd > 0 else 0.0), cycle_span=cyc)

    elif action_id == "shake_no":
        # 16-frame looping refusal shake
        cycle_len = 16
        use_cycle = (end_f is None) or (end_f >= f + cycle_len)
        span = cycle_len if use_cycle else max(6, end_f - f)
        c_span = cycle_len if use_cycle else None
        for idx_p, (frac, dx, hd, ar) in enumerate([
            (0.00,  0.0,   0.0,  -35.0),
            (0.25, -4.0, -16.0,  -55.0),
            (0.50,  0.0,   0.0,  -35.0),
            (0.75,  4.0,  16.0,  -15.0),
            (1.00,  0.0,   0.0,  -35.0),
        ]):
            t = f + int(round(span * frac))
            cyc = c_span if idx_p == 4 else None
            count += _kf_layer(bone_layer, "x", t, base_x + dx, cycle_span=cyc)
            count += _kf_bone(bone_layer, head, t, rest_head + hd, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_r, t, rest_arm_r + ar, cycle_span=cyc)
            count += _kf_bone(bone_layer, tail_1, t, rest_tail_1 + hd, cycle_span=cyc)

    elif action_id == "shrug":
        # Shrug shoulders / "I don't know"
        for dt, dy, hd, al, ar, fal, far in [
            (0,   0.0,   0.0,   0.0,   0.0,   0.0,   0.0),
            (8,  -8.0,  14.0, -36.0,  36.0, -62.0,  62.0),
            (18, -8.0,  16.0, -38.0,  38.0, -64.0,  64.0),
            (26,  0.0,   0.0,   0.0,   0.0,   0.0,   0.0),
        ]:
            t = f + dt
            count += _kf_layer(bone_layer, "y", t, base_y + dy)
            count += _kf_bone(bone_layer, head, t, rest_head + hd)
            count += _kf_bone(bone_layer, arm_l, t, rest_arm_l + al)
            count += _kf_bone(bone_layer, arm_r, t, rest_arm_r + ar)
            count += _kf_bone(bone_layer, forearm_l, t, rest_fa_l + fal)
            count += _kf_bone(bone_layer, forearm_r, t, rest_fa_r + far)

    elif action_id == "cheer":
        # 16-frame looping victory cheer jump with both arms up!
        cycle_len = 16
        use_cycle = (end_f is None) or (end_f >= f + cycle_len)
        span = cycle_len if use_cycle else max(6, end_f - f)
        c_span = cycle_len if use_cycle else None
        for idx_p, (frac, dy, al, ar, hd, tl) in enumerate([
            (0.00,   0.0, -110.0, 110.0,  -6.0, -18.0),
            (0.25,  10.0,  -90.0,  90.0,   4.0,   8.0),
            (0.55, -42.0, -145.0, 145.0, -12.0,  26.0),
            (0.85,   6.0, -105.0, 105.0,   2.0, -10.0),
            (1.00,   0.0, -110.0, 110.0,  -6.0, -18.0),
        ]):
            t = f + int(round(span * frac))
            cyc = c_span if idx_p == 4 else None
            count += _kf_layer(bone_layer, "y", t, base_y + dy, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_l, t, rest_arm_l + al, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_r, t, rest_arm_r + ar, cycle_span=cyc)
            count += _kf_bone(bone_layer, wing_l, t, rest_wing_l - 30.0 if dy < 0 else rest_wing_l + 15.0, cycle_span=cyc)
            count += _kf_bone(bone_layer, wing_r, t, rest_wing_r + 30.0 if dy < 0 else rest_wing_r - 15.0, cycle_span=cyc)
            count += _kf_bone(bone_layer, head, t, rest_head + hd, cycle_span=cyc)
            count += _kf_bone(bone_layer, tail_1, t, rest_tail_1 + tl, cycle_span=cyc)

    elif action_id == "punch":
        # Anticipation -> fast punch strike -> follow-through -> return
        for dt, dx, sp, hd, al, ar, fal, far in [
            (0,   0.0,   0.0,  0.0,   0.0,   0.0,   0.0,   0.0),
            (5, -14.0, -14.0, -6.0,  20.0,  48.0,  35.0,  75.0),  # Wind-up
            (9,  24.0,  18.0, -4.0, -30.0, -88.0, -25.0,   0.0),  # Strike!
            (13, 18.0,  14.0, -2.0, -24.0, -82.0, -20.0,  -6.0),  # Hold impact
            (20,  0.0,   0.0,  0.0,   0.0,   0.0,   0.0,   0.0),  # Recover
        ]:
            t = f + dt
            count += _kf_layer(bone_layer, "x", t, base_x + dx)
            count += _kf_bone(bone_layer, spine, t, rest_spine + sp)
            count += _kf_bone(bone_layer, head, t, rest_head + hd)
            count += _kf_bone(bone_layer, arm_l, t, rest_arm_l + al)
            count += _kf_bone(bone_layer, arm_r, t, rest_arm_r + ar)
            count += _kf_bone(bone_layer, forearm_l, t, rest_fa_l + fal)
            count += _kf_bone(bone_layer, forearm_r, t, rest_fa_r + far)

    elif action_id == "kick":
        # Wind-up -> high kick -> recover
        for dt, dy, sp, lr, sr, al, ar in [
            (0,   0.0,   0.0,   0.0,  0.0,   0.0,   0.0),
            (5,   6.0,   8.0, -24.0, 55.0,  22.0, -22.0),  # Chamber knee
            (10, -8.0, -18.0,  78.0,  0.0, -45.0,  45.0),  # High kick!
            (14, -4.0, -14.0,  68.0,  8.0, -35.0,  35.0),
            (21,  0.0,   0.0,   0.0,  0.0,   0.0,   0.0),
        ]:
            t = f + dt
            count += _kf_layer(bone_layer, "y", t, base_y + dy)
            count += _kf_bone(bone_layer, spine, t, rest_spine + sp)
            count += _kf_bone(bone_layer, leg_r, t, rest_leg_r + lr)
            count += _kf_bone(bone_layer, shin_r, t, rest_shin_r + sr)
            count += _kf_bone(bone_layer, arm_l, t, rest_arm_l + al)
            count += _kf_bone(bone_layer, arm_r, t, rest_arm_r + ar)

    elif action_id == "sneak":
        # 32-frame looping sneaky crouched tiptoe walk with additive forward travel
        span, c_span = seq.add_forward_travel(32, 76.0, min_span=8)
        count += seq.count
        seq.count = 0
        for idx_p, (frac, dy, ll, lr, sl, sr, sp, hd) in enumerate([
            (0.00, 14.0,  18.0, -14.0, 26.0, 32.0, 18.0, -12.0),
            (0.25,  4.0,  -4.0,  26.0, 18.0, 52.0, 14.0,  -8.0),
            (0.50, 14.0, -14.0,  18.0, 32.0, 26.0, 18.0, -12.0),
            (0.75,  4.0,  26.0,  -4.0, 52.0, 18.0, 14.0,  -8.0),
            (1.00, 14.0,  18.0, -14.0, 26.0, 32.0, 18.0, -12.0),
        ]):
            t = f + int(round(span * frac))
            cyc = c_span if idx_p == 4 else None
            count += _kf_layer(bone_layer, "y", t, base_y + dy, cycle_span=cyc)
            count += _kf_bone(bone_layer, leg_l, t, rest_leg_l + ll, cycle_span=cyc)
            count += _kf_bone(bone_layer, leg_r, t, rest_leg_r + lr, cycle_span=cyc)
            count += _kf_bone(bone_layer, shin_l, t, rest_shin_l + sl, cycle_span=cyc)
            count += _kf_bone(bone_layer, shin_r, t, rest_shin_r + sr, cycle_span=cyc)
            count += _kf_bone(bone_layer, leg_bl, t, rest_leg_bl + lr * 0.8, cycle_span=cyc)
            count += _kf_bone(bone_layer, leg_br, t, rest_leg_br + ll * 0.8, cycle_span=cyc)
            count += _kf_bone(bone_layer, spine, t, rest_spine + sp, cycle_span=cyc)
            count += _kf_bone(bone_layer, head, t, rest_head + hd, cycle_span=cyc)

    elif action_id == "sleep":
        # 36-frame slow looping sleep / snoring breathing
        cycle_len = 36
        use_cycle = (end_f is None) or (end_f >= f + cycle_len)
        span = cycle_len if use_cycle else max(8, end_f - f)
        c_span = cycle_len if use_cycle else None
        for idx_p, (frac, dy, sp, hd, jw) in enumerate([
            (0.00, 20.0,  8.0, 22.0,  0.0),
            (0.50, 15.0,  4.0, 16.0, 12.0),
            (1.00, 20.0,  8.0, 22.0,  0.0),
        ]):
            t = f + int(round(span * frac))
            cyc = c_span if idx_p == 2 else None
            count += _kf_layer(bone_layer, "y", t, base_y + dy, cycle_span=cyc)
            count += _kf_bone(bone_layer, spine, t, rest_spine + sp, cycle_span=cyc)
            count += _kf_bone(bone_layer, head, t, rest_head + hd, cycle_span=cyc)
            count += _kf_bone(bone_layer, jaw, t, rest_jaw + jw, cycle_span=cyc)

    elif action_id == "surprised":
        # Sudden shock jump + arms flung wide + settle
        for dt, dy, sp, hd, al, ar, ear in [
            (0,   0.0,   0.0,   0.0,   0.0,   0.0,   0.0),
            (4, -36.0, -14.0, -16.0, -95.0,  95.0, -28.0),
            (9, -24.0, -10.0, -12.0, -85.0,  85.0, -20.0),
            (16,  6.0,   4.0,   4.0, -20.0,  20.0,   8.0),
            (22,  0.0,   0.0,   0.0,   0.0,   0.0,   0.0),
        ]:
            t = f + dt
            count += _kf_layer(bone_layer, "y", t, base_y + dy)
            count += _kf_bone(bone_layer, spine, t, rest_spine + sp)
            count += _kf_bone(bone_layer, head, t, rest_head + hd)
            count += _kf_bone(bone_layer, arm_l, t, rest_arm_l + al)
            count += _kf_bone(bone_layer, arm_r, t, rest_arm_r + ar)
            count += _kf_bone(bone_layer, ear_l, t, rest_ear_l + ear)
            count += _kf_bone(bone_layer, ear_r, t, rest_ear_r - ear)
            count += _kf_bone(bone_layer, jaw, t, rest_jaw + (22.0 if dt in (4, 9) else 0.0))

    elif action_id == "tired":
        # 28-frame looping heavy panting & slumped posture
        cycle_len = 28
        use_cycle = (end_f is None) or (end_f >= f + cycle_len)
        span = cycle_len if use_cycle else max(8, end_f - f)
        c_span = cycle_len if use_cycle else None
        for idx_p, (frac, dy, sp, hd, al, ar) in enumerate([
            (0.00, 12.0, 22.0, 18.0,  18.0, -18.0),
            (0.50,  5.0, 14.0, 10.0,  10.0, -10.0),
            (1.00, 12.0, 22.0, 18.0,  18.0, -18.0),
        ]):
            t = f + int(round(span * frac))
            cyc = c_span if idx_p == 2 else None
            count += _kf_layer(bone_layer, "y", t, base_y + dy, cycle_span=cyc)
            count += _kf_bone(bone_layer, spine, t, rest_spine + sp, cycle_span=cyc)
            count += _kf_bone(bone_layer, head, t, rest_head + hd, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_l, t, rest_arm_l + al, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_r, t, rest_arm_r + ar, cycle_span=cyc)
            count += _kf_bone(bone_layer, ear_l, t, rest_ear_l + 20.0, cycle_span=cyc)
            count += _kf_bone(bone_layer, tail_1, t, rest_tail_1 - 18.0, cycle_span=cyc)

    elif action_id == "push":
        # 20-frame looping heavy push forward
        cycle_len = 20
        use_cycle = (end_f is None) or (end_f >= f + cycle_len)
        span = cycle_len if use_cycle else max(6, end_f - f)
        c_span = cycle_len if use_cycle else None
        for idx_p, (frac, dx, dy, sp, al, ar, ll, lr) in enumerate([
            (0.00,  0.0,  8.0, 24.0, -70.0, -70.0,  22.0, -24.0),
            (0.50, 10.0, 12.0, 30.0, -82.0, -82.0,  28.0, -30.0),
            (1.00,  0.0,  8.0, 24.0, -70.0, -70.0,  22.0, -24.0),
        ]):
            t = f + int(round(span * frac))
            cyc = c_span if idx_p == 2 else None
            count += _kf_layer(bone_layer, "x", t, base_x + dx, cycle_span=cyc)
            count += _kf_layer(bone_layer, "y", t, base_y + dy, cycle_span=cyc)
            count += _kf_bone(bone_layer, spine, t, rest_spine + sp, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_l, t, rest_arm_l + al, cycle_span=cyc)
            count += _kf_bone(bone_layer, arm_r, t, rest_arm_r + ar, cycle_span=cyc)
            count += _kf_bone(bone_layer, leg_l, t, rest_leg_l + ll, cycle_span=cyc)
            count += _kf_bone(bone_layer, leg_r, t, rest_leg_r + lr, cycle_span=cyc)

    elif action_id == "gallop":
        # Authentic 20-frame looping rotary quadruped gallop (coil -> push-off -> extend -> strike)
        span, c_span = seq.add_forward_travel(20, 220.0, min_span=8)
        count += seq.count
        seq.count = 0
        pelvis = limbs["pelvis"]
        sp1, sp2, nk = limbs["spine_1"], limbs["spine_2"], limbs["neck"]
        tfn, tff = limbs["thigh_fn"], limbs["thigh_ff"]
        sfn, sff = limbs["shin_fn"], limbs["shin_ff"]
        pfn, pff = limbs["paw_fn"], limbs["paw_ff"]
        tbn, tbf = limbs["leg_bl"], limbs["leg_br"]
        sbn, sbf = limbs["shin_bn"], limbs["shin_bf"]
        pbn, pbf = limbs["paw_bn"], limbs["paw_bf"]
        t3 = limbs["tail_3"]
        r = lambda bid: _rest_angle(bone_layer, bid, 0.0)
        # (frac, dy, pelv, s1, s2, nk, hd, t1, t2, t3, ear, fn, sn, ff, sf, bn, sb_n, bf, sb_f)
        # Tail points LEFT (-X): +deg lifts UP, -deg curls DOWN!
        poses = [
            (0.00,  10.0,  12.0, -18.0,  20.0,  14.0, -12.0,  14.0,   8.0,   4.0,  10.0,  38.0, -52.0,  28.0, -44.0, -44.0,  56.0, -34.0,  48.0),
            (0.25, -18.0,  -8.0,   8.0,  -8.0,  -8.0,   6.0,  20.0,  12.0,   6.0,  -8.0, -46.0,  18.0, -36.0,  24.0,  34.0,  -8.0,  46.0, -18.0),
            (0.50, -30.0, -10.0,  14.0, -14.0, -14.0,  10.0,  24.0,  16.0,   8.0, -14.0, -52.0,  14.0, -42.0,  20.0,  52.0, -16.0,  42.0, -12.0),
            (0.75,   2.0,   6.0,  -8.0,   8.0,   8.0,  -4.0,   6.0,  -6.0,  -4.0,   4.0,   8.0,  24.0,  16.0,  18.0, -18.0,  34.0, -12.0,  28.0),
            (1.00,  10.0,  12.0, -18.0,  20.0,  14.0, -12.0,  14.0,   8.0,   4.0,  10.0,  38.0, -52.0,  28.0, -44.0, -44.0,  56.0, -34.0,  48.0),
        ]
        for idx_p, row in enumerate(poses):
            (frac, dy, pv, v_s1, v_s2, v_nk, v_hd, v_t1, v_t2, v_t3, v_ear,
             v_fn, v_sn, v_ff, v_sf, v_bn, v_sbn, v_bf, v_sbf) = row
            t = f + int(round(span * frac))
            cyc = c_span if idx_p == 4 else None
            count += _kf_layer(bone_layer, "y", t, base_y + dy, cycle_span=cyc)
            count += _kf_bone(bone_layer, pelvis, t, r(pelvis) + pv, cycle_span=cyc)
            count += _kf_bone(bone_layer, sp1 or spine, t, r(sp1 or spine) + v_s1, cycle_span=cyc)
            count += _kf_bone(bone_layer, sp2, t, r(sp2) + v_s2, cycle_span=cyc)
            count += _kf_bone(bone_layer, nk, t, r(nk) + v_nk, cycle_span=cyc)
            count += _kf_bone(bone_layer, head, t, rest_head + v_hd, cycle_span=cyc)
            count += _kf_bone(bone_layer, tail_1, t, rest_tail_1 + v_t1, cycle_span=cyc)
            count += _kf_bone(bone_layer, tail_2, t, rest_tail_2 + v_t2, cycle_span=cyc)
            count += _kf_bone(bone_layer, t3, t, r(t3) + v_t3, cycle_span=cyc)
            count += _kf_bone(bone_layer, ear_l, t, rest_ear_l + v_ear, cycle_span=cyc)
            count += _kf_bone(bone_layer, ear_r, t, rest_ear_r + v_ear * 0.8, cycle_span=cyc)
            count += _kf_bone(bone_layer, tfn, t, r(tfn) + v_fn, cycle_span=cyc)
            count += _kf_bone(bone_layer, sfn, t, r(sfn) + v_sn, cycle_span=cyc)
            count += _kf_bone(bone_layer, pfn, t, r(pfn) - v_sn * 0.35, cycle_span=cyc)
            count += _kf_bone(bone_layer, tff, t, r(tff) + v_ff, cycle_span=cyc)
            count += _kf_bone(bone_layer, sff, t, r(sff) + v_sf, cycle_span=cyc)
            count += _kf_bone(bone_layer, pff, t, r(pff) - v_sf * 0.35, cycle_span=cyc)
            count += _kf_bone(bone_layer, tbn, t, r(tbn) + v_bn, cycle_span=cyc)
            count += _kf_bone(bone_layer, sbn, t, r(sbn) + v_sbn, cycle_span=cyc)
            count += _kf_bone(bone_layer, pbn, t, r(pbn) - v_sbn * 0.35, cycle_span=cyc)
            count += _kf_bone(bone_layer, tbf, t, r(tbf) + v_bf, cycle_span=cyc)
            count += _kf_bone(bone_layer, sbf, t, r(sbf) + v_sbf, cycle_span=cyc)
            count += _kf_bone(bone_layer, pbf, t, r(pbf) - v_sbf * 0.35, cycle_span=cyc)

    elif action_id == "leap_arc":
        # 28-frame dramatic quadruped leap arc: anticipation crouch -> launch -> apex -> landing squash -> recover
        pelvis = limbs["pelvis"]
        sp1, sp2, nk = limbs["spine_1"], limbs["spine_2"], limbs["neck"]
        tfn, tff = limbs["thigh_fn"], limbs["thigh_ff"]
        sfn, sff = limbs["shin_fn"], limbs["shin_ff"]
        tbn, tbf = limbs["leg_bl"], limbs["leg_br"]
        sbn, sbf = limbs["shin_bn"], limbs["shin_bf"]
        t3 = limbs["tail_3"]
        r = lambda bid: _rest_angle(bone_layer, bid, 0.0)
        dir_sign = -1.0 if float(evaluate_track(bone_layer.tracks["scale_x"], float(f))) < 0.0 else 1.0
        base_sx = float(evaluate_track(bone_layer.tracks["scale_x"], float(f)))
        base_sy = float(evaluate_track(bone_layer.tracks["scale_y"], float(f)))
        keys = [
            (0,   0.0,   0.0, 1.00, 1.00,   0.0,   0.0,   0.0,   0.0,   0.0,   0.0,   0.0,   0.0,   0.0,   0.0,   0.0),
            (5,  14.0,  20.0, 1.08, 0.90,  12.0, -20.0,  22.0,  18.0, -14.0,  -8.0,  34.0, -48.0, -44.0,  58.0,  18.0),  # Anticipation squash
            (9,  76.0, -34.0, 0.94, 1.08, -20.0,  12.0, -12.0, -16.0,  10.0,  18.0, -54.0,  16.0,  52.0, -14.0, -18.0),  # Launch stretch
            (15, 175.0, -82.0, 1.06, 0.95, -10.0,  14.0, -16.0, -20.0,  12.0,  24.0, -64.0,  18.0,  58.0, -18.0, -24.0),  # Soaring apex!
            (22, 268.0,  18.0, 1.10, 0.88,  14.0, -16.0,  18.0,  22.0, -12.0,  14.0, -28.0,  46.0,  18.0, -34.0,  22.0),  # Landing squash
            (28, 290.0,   0.0, 1.00, 1.00,   0.0,   0.0,   0.0,   0.0,   0.0,   0.0,   0.0,   0.0,   0.0,   0.0,   0.0),  # Settle
        ]
        for dt, dx, dy, sx_m, sy_m, pv, v_s1, v_s2, v_nk, v_hd, v_t1, v_fn, v_sn, v_bn, v_sbn, v_ear in keys:
            t = f + dt
            count += _kf_layer(bone_layer, "x", t, base_x + dx * dir_sign)
            count += _kf_layer(bone_layer, "y", t, base_y + dy)
            count += _kf_layer(bone_layer, "scale_x", t, base_sx * sx_m)
            count += _kf_layer(bone_layer, "scale_y", t, base_sy * sy_m)
            count += _kf_bone(bone_layer, pelvis, t, r(pelvis) + pv)
            count += _kf_bone(bone_layer, sp1 or spine, t, r(sp1 or spine) + v_s1)
            count += _kf_bone(bone_layer, sp2, t, r(sp2) + v_s2)
            count += _kf_bone(bone_layer, nk, t, r(nk) + v_nk)
            count += _kf_bone(bone_layer, head, t, rest_head + v_hd)
            count += _kf_bone(bone_layer, tail_1, t, rest_tail_1 + v_t1)
            count += _kf_bone(bone_layer, tail_2, t, rest_tail_2 + v_t1 * 0.75)
            count += _kf_bone(bone_layer, t3, t, r(t3) + v_t1 * 0.55)
            count += _kf_bone(bone_layer, ear_l, t, rest_ear_l + v_ear)
            count += _kf_bone(bone_layer, ear_r, t, rest_ear_r + v_ear * 0.8)
            count += _kf_bone(bone_layer, tfn, t, r(tfn) + v_fn)
            count += _kf_bone(bone_layer, sfn, t, r(sfn) + v_sn)
            count += _kf_bone(bone_layer, tff, t, r(tff) + v_fn * 0.85)
            count += _kf_bone(bone_layer, sff, t, r(sff) + v_sn * 0.85)
            count += _kf_bone(bone_layer, tbn, t, r(tbn) + v_bn)
            count += _kf_bone(bone_layer, sbn, t, r(sbn) + v_sbn)
            count += _kf_bone(bone_layer, tbf, t, r(tbf) + v_bn * 0.85)
            count += _kf_bone(bone_layer, sbf, t, r(sbf) + v_sbn * 0.85)

    elif action_id == "crouch":
        # Low predator stalk / crouch anticipation
        pelvis = limbs["pelvis"]
        sp1, sp2, nk = limbs["spine_1"], limbs["spine_2"], limbs["neck"]
        tfn, tff = limbs["thigh_fn"], limbs["thigh_ff"]
        sfn, sff = limbs["shin_fn"], limbs["shin_ff"]
        tbn, tbf = limbs["leg_bl"], limbs["leg_br"]
        sbn, sbf = limbs["shin_bn"], limbs["shin_bf"]
        t3 = limbs["tail_3"]
        r = lambda bid: _rest_angle(bone_layer, bid, 0.0)
        for dt, dy, s_mul in [(0, 0.0, 0.0), (10, 26.0, 1.0), (24, 24.0, 0.94)]:
            t = f + dt
            count += _kf_layer(bone_layer, "y", t, base_y + dy)
            count += _kf_bone(bone_layer, pelvis, t, r(pelvis) + 6.0 * s_mul)
            count += _kf_bone(bone_layer, sp1 or spine, t, r(sp1 or spine) - 10.0 * s_mul)
            count += _kf_bone(bone_layer, sp2, t, r(sp2) + 12.0 * s_mul)
            count += _kf_bone(bone_layer, nk, t, r(nk) + 26.0 * s_mul)
            count += _kf_bone(bone_layer, head, t, rest_head - 24.0 * s_mul)
            count += _kf_bone(bone_layer, tail_1, t, rest_tail_1 + 14.0 * s_mul)
            count += _kf_bone(bone_layer, tail_2, t, rest_tail_2 + 10.0 * s_mul)
            count += _kf_bone(bone_layer, t3, t, r(t3) + 6.0 * s_mul)
            count += _kf_bone(bone_layer, tfn, t, r(tfn) - 40.0 * s_mul)
            count += _kf_bone(bone_layer, sfn, t, r(sfn) + 62.0 * s_mul)
            count += _kf_bone(bone_layer, tff, t, r(tff) - 34.0 * s_mul)
            count += _kf_bone(bone_layer, sff, t, r(sff) + 56.0 * s_mul)
            count += _kf_bone(bone_layer, tbn, t, r(tbn) - 42.0 * s_mul)
            count += _kf_bone(bone_layer, sbn, t, r(sbn) + 64.0 * s_mul)
            count += _kf_bone(bone_layer, tbf, t, r(tbf) - 36.0 * s_mul)
            count += _kf_bone(bone_layer, sbf, t, r(sbf) + 58.0 * s_mul)

    elif action_id == "tail_wind_wave":
        # 24-frame looping overlapping sine wave across 3 tail segments + gentle ear flutter
        span, c_span, _ = seq.cycle_timing(24, min_span=6)
        t3 = limbs["tail_3"]
        r = lambda bid: _rest_angle(bone_layer, bid, 0.0)
        for idx_p, (frac, w1, w2, w3, ear) in enumerate([
            (0.00,  14.0,  -4.0, -18.0, -4.0),
            (0.25,   0.0,  20.0,   6.0,  6.0),
            (0.50, -14.0,   4.0,  22.0, -2.0),
            (0.75,   0.0, -20.0,  -6.0,  4.0),
            (1.00,  14.0,  -4.0, -18.0, -4.0),
        ]):
            t = f + int(round(span * frac))
            cyc = c_span if idx_p == 4 else None
            count += _kf_bone(bone_layer, tail_1, t, rest_tail_1 + w1, cycle_span=cyc)
            count += _kf_bone(bone_layer, tail_2, t, rest_tail_2 + w2, cycle_span=cyc)
            count += _kf_bone(bone_layer, t3, t, r(t3) + w3, cycle_span=cyc)
            count += _kf_bone(bone_layer, ear_l, t, rest_ear_l + ear, cycle_span=cyc)
            count += _kf_bone(bone_layer, ear_r, t, rest_ear_r + ear * 0.7, cycle_span=cyc)

    count += _sync_target_bones_for_action(bone_layer, f, end_f)
    return count


def _sync_target_bones_for_action(
    bone_layer: BoneLayer,
    start_frame: int,
    end_frame: int | None,
) -> int:
    """Sync unparented IK Target Bones (e.g. Target_L/Target_R) to solved FK ankle positions during actions."""
    from src.core.rigging.solver import solve_bone_layer_poses

    id_map = {b.id: b for b in bone_layer.bones}
    targeted: list[tuple[Any, Any]] = []
    for b in bone_layer.bones:
        tid = getattr(b, "target_bone_id", None)
        if tid and tid in id_map and id_map[tid].parent_id is None:
            targeted.append((b, id_map[tid]))
    if not targeted:
        return 0

    frames_set: set[int] = set()
    cycle_info: dict[str, tuple[int, int]] = {}  # bone_id -> (last_frame, cycle_target)
    for b, _tb in targeted:
        chain = [b.id]
        if b.parent_id:
            chain.append(b.parent_id)
            gp = id_map.get(b.parent_id)
            if gp and gp.parent_id:
                chain.append(gp.parent_id)
        for cid in chain:
            for suffix in ("angle", "x", "y"):
                tr = bone_layer.bone_tracks.get(f"{cid}:{suffix}")
                if not tr:
                    continue
                for kf in tr.keyframes:
                    if kf.frame >= start_frame and (end_frame is None or kf.frame <= end_frame):
                        frames_set.add(kf.frame)
                        if kf.interpolation == InterpolationType.CYCLE:
                            cycle_info[b.id] = (kf.frame, int(getattr(kf, "cycle_target", 24)))
    if not frames_set:
        return 0

    saved_targets = [(b, b.target_bone_id) for b, _ in targeted]
    added = 0
    try:
        for b, _ in targeted:
            b.target_bone_id = None
        sorted_frames = sorted(frames_set)
        for fr in sorted_frames:
            poses = solve_bone_layer_poses(bone_layer, float(fr), use_rest_pose=False)
            for b, tb in targeted:
                if b.id not in poses:
                    continue
                tip = poses[b.id].tip
                interp = InterpolationType.SMOOTH
                c_target: int | None = None
                if b.id in cycle_info and fr == cycle_info[b.id][0]:
                    interp = InterpolationType.CYCLE
                    c_target = cycle_info[b.id][1]
                for prop, val, default_v in (("x", tip.x, tb.position.x), ("y", tip.y, tb.position.y)):
                    key = f"{tb.id}:{prop}"
                    tr = bone_layer.bone_tracks.get(key)
                    if tr is None:
                        tr = KeyframeTrack(property_name=key, default_value=float(default_v))
                        bone_layer.bone_tracks[key] = tr
                    tr.set_keyframe(fr, float(val), interp)
                    if c_target is not None:
                        kf = next((k for k in tr.keyframes if k.frame == fr), None)
                        if kf is not None:
                            kf.cycle_mode = "relative"
                            kf.cycle_target = c_target
                            kf.cycle_additive = False
                    added += 1
    finally:
        for b, orig_tid in saved_targets:
            b.target_bone_id = orig_tid
    return added


def get_saved_actions_root(root: Path | None = None) -> Path:
    """Return folder storing reusable saved Actions (library/actions)."""
    base = (
        root
        if root is not None
        else Path(__file__).resolve().parent.parent.parent.parent / "library" / "actions"
    )
    base.mkdir(parents=True, exist_ok=True)
    return base


def _iter_rig_switches(bone_layer: BoneLayer) -> list[SwitchLayer]:
    """Recursively collect SwitchLayers controlled by bone_layer, stopping at nested BoneLayers."""
    found: list[SwitchLayer] = []

    def _walk(children: list[Any]) -> None:
        for ch in children:
            if isinstance(ch, SwitchLayer):
                found.append(ch)
            if isinstance(ch, BoneLayer):
                continue
            if getattr(ch, "children", None):
                _walk(ch.children)

    _walk(bone_layer.children)
    return found


def _pack_cycle_meta(kf: Any, sf: int, rel: int) -> dict[str, Any]:
    cmode = str(getattr(kf, "cycle_mode", "relative"))
    raw_tgt = int(getattr(kf, "cycle_target", max(1, rel)))
    stored_tgt = (raw_tgt - sf) if cmode == "absolute" else raw_tgt
    return {
        "cycle_mode": cmode,
        "cycle_target": stored_tgt,
        "cycle_additive": bool(getattr(kf, "cycle_additive", False)),
    }


def _apply_cycle_meta(kf: Any, meta: dict[str, Any] | None, sf: int, rel_f: int) -> None:
    if meta:
        cmode = str(meta.get("cycle_mode", "relative"))
        raw_tgt = int(meta.get("cycle_target", max(1, rel_f)))
        kf.cycle_mode = cmode
        kf.cycle_target = max(0, sf + raw_tgt) if cmode == "absolute" else raw_tgt
        kf.cycle_additive = bool(meta.get("cycle_additive", False))
    else:
        kf.cycle_mode = "relative"
        kf.cycle_target = max(1, rel_f)
        kf.cycle_additive = False


def extract_action_from_bone_layer(
    bone_layer: BoneLayer,
    name: str,
    start_frame: int = 0,
    end_frame: int | None = None,
) -> dict[str, Any]:
    """Extract bone, switch, and layer-transform keyframes keyed by exact Bone.name."""
    sf = max(0, int(start_frame))
    ef = int(end_frame) if (end_frame is not None and int(end_frame) >= sf) else None

    def _in_range(fr: int) -> bool:
        return fr >= sf and (ef is None or fr <= ef)

    id_to_bone = {b.id: b for b in bone_layer.bones}
    bone_hierarchy: dict[str, str | None] = {
        b.name: (id_to_bone[b.parent_id].name if (b.parent_id and b.parent_id in id_to_bone) else None)
        for b in bone_layer.bones
    }

    bones_data: dict[str, dict[str, list[list[Any]]]] = {}
    max_rel = 0
    for b in bone_layer.bones:
        b_tracks: dict[str, list[list[Any]]] = {}
        for suffix, rest_val in (("angle", b.angle), ("x", b.position.x), ("y", b.position.y)):
            tr = bone_layer.bone_tracks.get(f"{b.id}:{suffix}")
            if not tr or not tr.keyframes:
                continue
            pts = []
            for kf in tr.keyframes:
                if _in_range(kf.frame):
                    rel = kf.frame - sf
                    max_rel = max(max_rel, rel)
                    entry = [rel, float(kf.value) - float(rest_val), kf.interpolation.value]
                    if kf.interpolation == InterpolationType.CYCLE:
                        entry.append(_pack_cycle_meta(kf, sf, rel))
                    pts.append(entry)
            if pts:
                b_tracks[suffix] = pts
        if b_tracks:
            bones_data[b.name] = b_tracks

    layer_tracks: dict[str, list[list[Any]]] = {}
    for prop in ("x", "y", "z", "rotation", "scale_x", "scale_y"):
        tr = bone_layer.tracks.get(prop)
        if not tr or not tr.keyframes:
            continue
        base_val = float(evaluate_track(tr, float(sf)))
        pts = []
        for kf in tr.keyframes:
            if _in_range(kf.frame):
                rel = kf.frame - sf
                max_rel = max(max_rel, rel)
                entry = [rel, float(kf.value) - base_val, kf.interpolation.value]
                if kf.interpolation == InterpolationType.CYCLE:
                    entry.append(_pack_cycle_meta(kf, sf, rel))
                pts.append(entry)
        if pts:
            layer_tracks[prop] = pts

    switches_data: dict[str, list[list[Any]]] = {}
    for child in _iter_rig_switches(bone_layer):
        if child.active_child_track.keyframes:
            cid_to_name = {c.id: c.name for c in child.children}
            sw_pts = []
            for kf in child.active_child_track.keyframes:
                if _in_range(kf.frame):
                    cname = cid_to_name.get(str(kf.value))
                    if cname:
                        rel = kf.frame - sf
                        max_rel = max(max_rel, rel)
                        sw_pts.append([rel, cname])
            if sw_pts:
                switches_data[child.name] = sw_pts

    return {
        "version": 1,
        "name": name,
        "duration": max_rel,
        "bone_hierarchy": bone_hierarchy,
        "bones": bones_data,
        "layer_tracks": layer_tracks,
        "switches": switches_data,
    }


def insert_saved_action_to_bone_layer(
    bone_layer: BoneLayer,
    action_data: dict[str, Any],
    start_frame: int = 0,
) -> tuple[int, list[str]]:
    """Insert a saved Action onto bone_layer matching bones by exact Bone.name.

    Returns (inserted_keyframe_count, missing_bone_names).
    """
    sf = max(0, int(start_frame))
    name_to_bone = {b.name: b for b in bone_layer.bones}
    missing_bones: list[str] = []
    count = 0

    for bname, b_tracks in action_data.get("bones", {}).items():
        dst_bone = name_to_bone.get(bname)
        if dst_bone is None:
            missing_bones.append(bname)
            continue
        for suffix, rest_val in (("angle", dst_bone.angle), ("x", dst_bone.position.x), ("y", dst_bone.position.y)):
            pts = b_tracks.get(suffix)
            if not pts:
                continue
            key = f"{dst_bone.id}:{suffix}"
            if key not in bone_layer.bone_tracks:
                bone_layer.bone_tracks[key] = KeyframeTrack(key, rest_val)
            tr = bone_layer.bone_tracks[key]
            for item in pts:
                rel_f, delta_v, interp_str = item[0], item[1], item[2]
                meta = item[3] if len(item) > 3 and isinstance(item[3], dict) else None
                try:
                    interp = InterpolationType(interp_str)
                except ValueError:
                    interp = InterpolationType.SMOOTH
                kf = tr.set_keyframe(sf + int(rel_f), float(rest_val) + float(delta_v), interp)
                if interp == InterpolationType.CYCLE:
                    _apply_cycle_meta(kf, meta, sf, int(rel_f))
                count += 1

    for prop, pts in action_data.get("layer_tracks", {}).items():
        tr = bone_layer.tracks.get(prop)
        if tr is None:
            continue
        base_val = float(evaluate_track(tr, float(sf)))
        for item in pts:
            rel_f, delta_v, interp_str = item[0], item[1], item[2]
            meta = item[3] if len(item) > 3 and isinstance(item[3], dict) else None
            try:
                interp = InterpolationType(interp_str)
            except ValueError:
                interp = InterpolationType.SMOOTH
            kf = tr.set_keyframe(sf + int(rel_f), base_val + float(delta_v), interp)
            if interp == InterpolationType.CYCLE:
                _apply_cycle_meta(kf, meta, sf, int(rel_f))
            count += 1

    sw_by_name = {c.name: c for c in _iter_rig_switches(bone_layer)}
    for sw_name, sw_pts in action_data.get("switches", {}).items():
        sw = sw_by_name.get(sw_name)
        if sw is None:
            continue
        cname_to_id = {c.name: c.id for c in sw.children}
        for rel_f, cname in sw_pts:
            cid = cname_to_id.get(cname)
            if cid:
                sw.active_child_track.set_keyframe(sf + int(rel_f), cid, InterpolationType.STEP)
                count += 1

    return count, missing_bones


def save_action_file(action_data: dict[str, Any], root: Path | None = None) -> Path:
    """Persist an extracted Action dictionary to library/actions/<name>.action.json."""
    folder = get_saved_actions_root(root)
    raw_name = str(action_data.get("name", "Action")).strip() or "Action"
    safe = re.sub(r'[<>:"/\\|?*]+', "_", raw_name).strip(". ") or "Action"
    path = folder / f"{safe}.action.json"
    path.write_text(json.dumps(action_data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def list_saved_actions(root: Path | None = None) -> list[tuple[str, Path, dict[str, Any]]]:
    """List all saved .action.json files in library/actions."""
    folder = get_saved_actions_root(root)
    items: list[tuple[str, Path, dict[str, Any]]] = []
    for p in sorted(folder.glob("*.action.json"), key=lambda x: x.stem.lower()):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            items.append((str(data.get("name") or p.stem), p, data))
        except Exception:
            continue
    return items


def delete_saved_action(path: Path) -> None:
    if path.exists():
        path.unlink()


def ensure_default_template_actions(root: Path | None = None) -> None:
    """Seed standard reusable Template Actions (Walk, Run, Blink, HeadTurn, Talk) if library/actions is empty."""
    folder = get_saved_actions_root(root)
    if any(folder.glob("*.action.json")):
        return
    defaults: list[dict[str, Any]] = [
        {
            "version": 1,
            "name": "Template_Walk",
            "duration": 32,
            "bones": {
                "L_Thigh": {"angle": [[0, 25.0, "smooth"], [8, -25.0, "smooth"], [16, 25.0, "smooth"], [24, -25.0, "smooth"], [32, 0.0, "smooth"]]},
                "R_Thigh": {"angle": [[0, -25.0, "smooth"], [8, 25.0, "smooth"], [16, -25.0, "smooth"], [24, 25.0, "smooth"], [32, 0.0, "smooth"]]},
                "L_UpperArm": {"angle": [[0, -18.0, "smooth"], [8, 18.0, "smooth"], [16, -18.0, "smooth"], [24, 18.0, "smooth"], [32, 0.0, "smooth"]]},
                "R_UpperArm": {"angle": [[0, 18.0, "smooth"], [8, -18.0, "smooth"], [16, 18.0, "smooth"], [24, -18.0, "smooth"], [32, 0.0, "smooth"]]},
            },
            "layer_tracks": {"x": [[0, 0.0, "linear"], [32, 128.0, "linear"]]},
            "switches": {},
        },
        {
            "version": 1,
            "name": "Template_Run",
            "duration": 20,
            "bones": {
                "Torso": {"angle": [[0, 10.0, "smooth"], [20, 0.0, "smooth"]]},
                "L_Thigh": {"angle": [[0, 40.0, "smooth"], [5, -40.0, "smooth"], [10, 40.0, "smooth"], [15, -40.0, "smooth"], [20, 0.0, "smooth"]]},
                "R_Thigh": {"angle": [[0, -40.0, "smooth"], [5, 40.0, "smooth"], [10, -40.0, "smooth"], [15, 40.0, "smooth"], [20, 0.0, "smooth"]]},
                "L_UpperArm": {"angle": [[0, -35.0, "smooth"], [5, 35.0, "smooth"], [10, -35.0, "smooth"], [15, 35.0, "smooth"], [20, 0.0, "smooth"]]},
                "R_UpperArm": {"angle": [[0, 35.0, "smooth"], [5, -35.0, "smooth"], [10, 35.0, "smooth"], [15, -35.0, "smooth"], [20, 0.0, "smooth"]]},
            },
            "layer_tracks": {"x": [[0, 0.0, "linear"], [20, 160.0, "linear"]]},
            "switches": {},
        },
        {
            "version": 1,
            "name": "Template_Blink",
            "duration": 6,
            "bones": {},
            "layer_tracks": {},
            "switches": {"Eyes Switch": [[0, "Eyes Open"], [2, "Eyes Closed"], [6, "Eyes Open"]]},
        },
        {
            "version": 1,
            "name": "Template_HeadTurn",
            "duration": 24,
            "bones": {
                "Smart_HeadTurn": {"angle": [[0, 0.0, "smooth"], [12, 90.0, "smooth"], [24, 0.0, "smooth"]]},
                "Head": {"angle": [[0, 0.0, "smooth"], [12, 6.0, "smooth"], [24, 0.0, "smooth"]]},
            },
            "layer_tracks": {},
            "switches": {},
        },
        {
            "version": 1,
            "name": "Template_TalkWave",
            "duration": 24,
            "bones": {
                "Head": {"angle": [[0, 0.0, "smooth"], [6, 6.0, "smooth"], [12, -5.0, "smooth"], [18, 5.0, "smooth"], [24, 0.0, "smooth"]]},
                "R_UpperArm": {"angle": [[0, 0.0, "smooth"], [8, 45.0, "smooth"], [16, 30.0, "smooth"], [24, 0.0, "smooth"]]},
                "R_ForeArm": {"angle": [[0, 0.0, "smooth"], [8, -45.0, "smooth"], [16, -20.0, "smooth"], [24, 0.0, "smooth"]]},
            },
            "layer_tracks": {},
            "switches": {"Mouth Switch": [[0, "Rest"], [4, "Open (Ah)"], [10, "Rest"], [14, "Open (Ah)"], [22, "Rest"]]},
        },
    ]
    for d in defaults:
        save_action_file(d, folder)
