"""Pure-Python demo character animation specs and articulated 2D pose evaluator.

Zero PySide6 imports — used by the Actions & Animation Preview studio panel
and headless tests.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field


EASING_MODES: tuple[str, ...] = ("Smooth", "Linear", "Ease In", "Ease Out", "Bounce")


@dataclass(frozen=True)
class DemoActionSpec:
    id: str
    label: str
    rig_name: str
    duration: int = 60
    bone_count: int = 42
    keyframes: tuple[int, ...] = (0, 15, 30, 45, 60)
    default_frame: int = 0
    default_easing: str = "Smooth"
    default_stiffness: int = 85
    default_weight: int = 60
    loop: bool = True
    description: str = ""


DEMO_ACTION_SPECS: tuple[DemoActionSpec, ...] = (
    DemoActionSpec(
        id="idle",
        label="Idle (ដកដង្ហើម)",
        rig_name="Hero_Idle_Demo",
        keyframes=(0, 15, 30, 45, 60),
        default_frame=18,
        default_stiffness=80,
        default_weight=45,
        description="Gentle breathing cycle with subtle shoulder lift and blinking.",
    ),
    DemoActionSpec(
        id="walk",
        label="Walk (ដើរ)",
        rig_name="Hero_Walk_Demo",
        keyframes=(0, 15, 30, 38, 45, 52, 60),
        default_frame=32,
        default_stiffness=85,
        default_weight=60,
        description="Classic contact/down/passing/up walk cycle with arm swing.",
    ),
    DemoActionSpec(
        id="run",
        label="Run (រត់)",
        rig_name="Hero_Run_Demo",
        keyframes=(0, 10, 20, 30, 40, 50, 60),
        default_frame=14,
        default_stiffness=90,
        default_weight=75,
        description="Energetic forward-leaning sprint with airborne stride.",
    ),
    DemoActionSpec(
        id="jump",
        label="Jump (លោត)",
        rig_name="Hero_Jump_Demo",
        keyframes=(0, 12, 26, 40, 50, 60),
        default_frame=28,
        default_stiffness=82,
        default_weight=70,
        description="Anticipation crouch, airborne apex, and landing squash.",
    ),
    DemoActionSpec(
        id="wave",
        label="Wave (គ្រវីដៃ)",
        rig_name="Hero_Wave_Demo",
        keyframes=(0, 12, 24, 36, 48, 60),
        default_frame=20,
        default_stiffness=75,
        default_weight=40,
        description="Friendly raised-hand greeting wave with head tilt.",
    ),
    DemoActionSpec(
        id="talk",
        label="Talk (និយាយ)",
        rig_name="Hero_Talk_Demo",
        keyframes=(0, 8, 18, 28, 38, 50, 60),
        default_frame=22,
        default_stiffness=72,
        default_weight=42,
        description="Expressive conversation gestures with rhythmic lip movement.",
    ),
    DemoActionSpec(
        id="eat",
        label="Eat (ញ៉ាំអាហារ)",
        rig_name="Hero_Eat_Demo",
        keyframes=(0, 14, 28, 42, 60),
        default_frame=26,
        default_stiffness=78,
        default_weight=50,
        description="Hand bringing a snack to mouth with happy chewing bounce.",
    ),
    DemoActionSpec(
        id="sit",
        label="Sit (អង្គុយ)",
        rig_name="Hero_Sit_Demo",
        keyframes=(0, 20, 40, 60),
        default_frame=30,
        default_stiffness=88,
        default_weight=65,
        description="Relaxed seated pose with subtle breathing and knee sway.",
    ),
    DemoActionSpec(
        id="laugh",
        label="Laugh (សើច)",
        rig_name="Hero_Laugh_Demo",
        keyframes=(0, 10, 20, 30, 40, 50, 60),
        default_frame=16,
        default_stiffness=68,
        default_weight=55,
        description="Joyful belly laugh with head tilt back and bouncing shoulders.",
    ),
    DemoActionSpec(
        id="cry",
        label="Cry (យំ)",
        rig_name="Hero_Cry_Demo",
        keyframes=(0, 12, 24, 36, 48, 60),
        default_frame=24,
        default_stiffness=60,
        default_weight=62,
        description="Sad sobbing motion wiping tears with slumped shoulders.",
    ),
    DemoActionSpec(
        id="fall",
        label="Fall / Faint (ដួល)",
        rig_name="Hero_Fall_Demo",
        keyframes=(0, 14, 28, 40, 60),
        default_frame=44,
        default_stiffness=70,
        default_weight=85,
        description="Comic dizzy sway collapsing smoothly flat onto the ground.",
    ),
    DemoActionSpec(
        id="think",
        label="Think (គិត)",
        rig_name="Hero_Think_Demo",
        keyframes=(0, 18, 36, 60),
        default_frame=30,
        default_stiffness=84,
        default_weight=48,
        description="Contemplative pose with hand on chin and gentle head nod.",
    ),
)

DEMO_ACTION_MAP: dict[str, DemoActionSpec] = {s.id: s for s in DEMO_ACTION_SPECS}
DEMO_ACTION_IDS: tuple[str, ...] = tuple(s.id for s in DEMO_ACTION_SPECS)


def get_demo_action_spec(action_id: str) -> DemoActionSpec:
    """Return spec for action_id, falling back to 'walk' if unknown."""
    return DEMO_ACTION_MAP.get(action_id, DEMO_ACTION_MAP["walk"])


def apply_demo_easing(t: float, mode: str) -> float:
    """Map normalized progress [0, 1] through the selected studio easing curve."""
    u = max(0.0, min(1.0, float(t)))
    if mode == "Linear":
        return u
    if mode == "Ease In":
        return u * u * u
    if mode == "Ease Out":
        inv = 1.0 - u
        return 1.0 - inv * inv * inv
    if mode == "Bounce":
        n1 = 7.5625
        d1 = 2.75
        if u < 1.0 / d1:
            return n1 * u * u
        if u < 2.0 / d1:
            v = u - 1.5 / d1
            return n1 * v * v + 0.75
        if u < 2.5 / d1:
            v = u - 2.25 / d1
            return n1 * v * v + 0.9375
        v = u - 2.625 / d1
        return n1 * v * v + 0.984375
    # Default: Smooth (smoothstep)
    return u * u * (3.0 - 2.0 * u)


@dataclass
class DemoCharacterPose:
    """Articulated 2D joint coordinates (origin = floor center, -Y = up)."""

    action_id: str
    frame: float
    hip: tuple[float, float] = (0.0, -74.0)
    chest: tuple[float, float] = (0.0, -118.0)
    neck: tuple[float, float] = (0.0, -132.0)
    head: tuple[float, float] = (0.0, -166.0)
    head_angle: float = 0.0
    torso_angle: float = 0.0
    facing: float = 1.0
    shoulder_l: tuple[float, float] = (-22.0, -120.0)
    elbow_l: tuple[float, float] = (-38.0, -90.0)
    hand_l: tuple[float, float] = (-46.0, -64.0)
    shoulder_r: tuple[float, float] = (22.0, -120.0)
    elbow_r: tuple[float, float] = (38.0, -90.0)
    hand_r: tuple[float, float] = (46.0, -64.0)
    hip_l: tuple[float, float] = (-11.0, -72.0)
    knee_l: tuple[float, float] = (-12.0, -38.0)
    ankle_l: tuple[float, float] = (-12.0, -6.0)
    toe_l: tuple[float, float] = (4.0, -4.0)
    hip_r: tuple[float, float] = (11.0, -72.0)
    knee_r: tuple[float, float] = (12.0, -38.0)
    ankle_r: tuple[float, float] = (12.0, -6.0)
    toe_r: tuple[float, float] = (28.0, -4.0)
    mouth_mode: str = "smile"
    eye_mode: str = "open"
    show_prop: str = ""
    prop_phase: float = 0.0
    body_rotation: float = 0.0
    shadow_scale: float = 1.0
    shadow_x: float = 0.0
    motion_arcs: list[tuple[tuple[float, float], tuple[float, float], tuple[float, float], bool]] = field(
        default_factory=list
    )


def _limb_chain(
    origin: tuple[float, float],
    upper_len: float,
    upper_deg: float,
    lower_len: float,
    lower_deg: float,
) -> tuple[tuple[float, float], tuple[float, float]]:
    """Forward kinematics helper: 0 deg = straight down (+Y), positive = forward (+X)."""
    r1 = math.radians(upper_deg)
    j1 = (origin[0] + math.sin(r1) * upper_len, origin[1] + math.cos(r1) * upper_len)
    r2 = math.radians(upper_deg + lower_deg)
    j2 = (j1[0] + math.sin(r2) * lower_len, j1[1] + math.cos(r2) * lower_len)
    return j1, j2


def _rot_pt(pt: tuple[float, float], pivot: tuple[float, float], deg: float) -> tuple[float, float]:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    dx, dy = pt[0] - pivot[0], pt[1] - pivot[1]
    return (pivot[0] + dx * c - dy * s, pivot[1] + dx * s + dy * c)


def _wave_phase(u: float, easing: str, cycles: float = 1.0) -> float:
    """Convert normalized time [0, 1] into eased cyclic angle in radians."""
    raw = (u * cycles) % 1.0
    if easing == "Linear":
        eased = raw
    elif easing == "Smooth":
        eased = raw
    else:
        # Apply easing within each half-cycle so peaks/valleys respond clearly to easing mode.
        half = raw * 2.0
        if half <= 1.0:
            eased = apply_demo_easing(half, easing) * 0.5
        else:
            eased = 0.5 + apply_demo_easing(half - 1.0, easing) * 0.5
    return eased * math.tau


def evaluate_demo_pose(
    action_id: str,
    frame: float,
    *,
    easing: str = "Smooth",
    stiffness: float = 0.85,
    weight: float = 0.60,
    total_frames: int = 60,
) -> DemoCharacterPose:
    """Evaluate a stylized 2D character pose for the given demo action & frame."""
    dur = max(1.0, float(total_frames))
    f = float(frame) % dur
    u = f / dur
    # Amplitude multiplier responds smoothly to stiffness (looser = bigger motion, stiffer = tighter)
    stiff = max(0.0, min(1.0, float(stiffness)))
    wt = max(0.0, min(1.0, float(weight)))
    amp = 0.68 + (1.0 - stiff) * 0.62
    wt_mul = 0.55 + wt * 0.85

    spec = get_demo_action_spec(action_id)
    aid = spec.id

    hip_x, hip_y = 0.0, -76.0
    torso_deg = 0.0
    head_deg = 0.0
    # Upper/lower angles (0 = straight down, + = forward/right)
    arm_l = (-14.0, 12.0)
    arm_r = (14.0, -12.0)
    leg_l = (-4.0, 2.0)
    leg_r = (6.0, 2.0)
    foot_l_ang = 86.0
    foot_r_ang = 86.0
    mouth = "smile"
    eye = "open"
    prop = ""
    prop_phase = u
    body_rot = 0.0
    shadow_scale = 1.0
    shadow_x = 0.0
    arcs: list[tuple[tuple[float, float], tuple[float, float], tuple[float, float], bool]] = []

    blink = (52.0 <= f <= 56.0) or (20.0 <= f <= 22.0 and aid == "idle")

    if aid == "idle":
        ph = _wave_phase(u, easing, cycles=2.0)
        breath = math.sin(ph)
        hip_y = -76.0 - breath * 2.5 * wt_mul
        torso_deg = breath * 2.2 * amp
        head_deg = -breath * 3.0 * amp
        arm_l = (-18.0 - breath * 3.0 * amp, 18.0 + breath * 2.0)
        arm_r = (18.0 + breath * 3.0 * amp, -18.0 - breath * 2.0)
        leg_l = (-6.0, 4.0)
        leg_r = (6.0, 4.0)
        eye = "blink" if blink else "open"
        mouth = "smile"

    elif aid == "walk":
        ph = _wave_phase(u, easing, cycles=2.0)
        s = math.sin(ph)
        c = math.cos(ph)
        # Double-frequency vertical bob for Contact/Down/Passing/Up feel
        hip_y = -74.0 + math.cos(2.0 * ph) * 6.0 * wt_mul
        torso_deg = 5.5 + abs(s) * 2.0 * wt_mul
        head_deg = -3.0 - math.cos(2.0 * ph) * 2.5 * amp
        stride = 34.0 * amp
        arm_swing = 36.0 * amp
        leg_l = (s * stride, max(0.0, -c) * 28.0 * amp + 8.0)
        leg_r = (-s * stride, max(0.0, c) * 28.0 * amp + 8.0)
        foot_l_ang = 86.0 - s * 16.0
        foot_r_ang = 86.0 + s * 16.0
        arm_l = (-s * arm_swing - 6.0, 22.0 + max(0.0, s) * 22.0 * amp)
        arm_r = (s * arm_swing + 6.0, 22.0 + max(0.0, -s) * 22.0 * amp)
        eye = "blink" if blink else "open"
        mouth = "smile"
        # Expressive dashed motion arcs matching the reference preview mockup
        arcs = [
            ((-64.0, -118.0), (-82.0, -82.0), (-64.0, -48.0), False),
            ((48.0, -124.0), (80.0, -96.0), (74.0, -56.0), True),
            ((-54.0, -28.0), (-42.0, -8.0), (-18.0, -4.0), False),
            ((40.0, -46.0), (66.0, -34.0), (74.0, -12.0), True),
        ]

    elif aid == "run":
        ph = _wave_phase(u, easing, cycles=3.0)
        s = math.sin(ph)
        c = math.cos(ph)
        air = max(0.0, abs(s) - 0.3)
        hip_y = -76.0 - air * 20.0 * wt_mul + max(0.0, -abs(s) + 0.35) * 14.0 * wt_mul
        torso_deg = 22.0 + wt * 6.0
        head_deg = -14.0 + math.sin(2.0 * ph) * 3.0
        stride = 52.0 * amp
        leg_l = (s * stride + 6.0, 28.0 + max(0.0, -c) * 44.0 * amp)
        leg_r = (-s * stride + 6.0, 28.0 + max(0.0, c) * 44.0 * amp)
        foot_l_ang = 82.0 - s * 28.0
        foot_r_ang = 82.0 + s * 28.0
        arm_l = (-s * 54.0 * amp, 76.0)
        arm_r = (s * 54.0 * amp, 76.0)
        mouth = "open"
        eye = "happy" if air > 0.35 else "open"
        prop = "speed_lines"
        shadow_scale = max(0.62, 1.0 - air * 0.45)
        arcs = [
            ((-66.0, -108.0), (-92.0, -76.0), (-72.0, -44.0), False),
            ((52.0, -54.0), (88.0, -34.0), (74.0, -8.0), True),
        ]

    elif aid == "jump":
        # 0..0.22 crouch, 0.22..0.76 airborne arc, 0.76..1.0 landing squash
        if u < 0.22:
            k = apply_demo_easing(u / 0.22, easing)
            hip_y = -76.0 + k * 24.0 * wt_mul
            torso_deg = 16.0 * k
            head_deg = -8.0 * k
            leg_l = (26.0 * k, 46.0 * k)
            leg_r = (20.0 * k, 46.0 * k)
            arm_l = (-48.0 * k, 20.0)
            arm_r = (-40.0 * k, 20.0)
            mouth = "smile"
        elif u < 0.76:
            k = (u - 0.22) / 0.54
            parabola = 4.0 * k * (1.0 - k)
            hip_y = -76.0 - parabola * 74.0 * amp
            torso_deg = -6.0 * parabola
            head_deg = -6.0 * parabola
            leg_l = (-28.0 * parabola, 44.0 * parabola + 10.0)
            leg_r = (24.0 * parabola, 34.0 * parabola + 12.0)
            arm_l = (-142.0 * parabola - 16.0, 20.0)
            arm_r = (142.0 * parabola + 16.0, -20.0)
            shadow_scale = max(0.45, 1.0 - parabola * 0.55)
            mouth = "laugh"
            eye = "happy"
            arcs = [
                ((-58.0, -20.0), (-82.0, -86.0), (-54.0, -158.0), True),
                ((58.0, -20.0), (82.0, -86.0), (54.0, -158.0), True),
            ]
        else:
            k = apply_demo_easing((u - 0.76) / 0.24, easing)
            squash = math.sin(k * math.pi)
            hip_y = -76.0 + squash * 22.0 * wt_mul
            torso_deg = squash * 14.0
            leg_l = (18.0 * squash, 42.0 * squash)
            leg_r = (14.0 * squash, 42.0 * squash)
            arm_l = (-34.0, 24.0)
            arm_r = (34.0, -24.0)
            mouth = "open" if squash > 0.3 else "smile"

    elif aid == "wave":
        ph = _wave_phase(u, easing, cycles=3.0)
        wv = math.sin(ph)
        breath = math.sin(_wave_phase(u, "Smooth", cycles=1.0))
        hip_y = -76.0 - breath * 2.5
        torso_deg = -4.0 + wv * 3.0 * amp
        head_deg = -8.0 + wv * 5.0 * amp
        arm_l = (-18.0, 14.0)
        arm_r = (128.0 + wv * 14.0 * amp, 32.0 + wv * 24.0 * amp)
        leg_l = (-8.0, 4.0)
        leg_r = (8.0, 4.0)
        eye = "happy"
        mouth = "smile"
        arcs = [
            ((56.0, -198.0), (76.0, -172.0), (72.0, -144.0), True),
        ]

    elif aid == "talk":
        ph = _wave_phase(u, easing, cycles=3.0)
        g = math.sin(ph)
        g2 = math.cos(ph * 1.5)
        hip_y = -76.0 - abs(g) * 2.5 * wt_mul
        torso_deg = g * 4.5 * amp
        head_deg = g2 * 7.5 * amp
        arm_l = (-26.0 - g * 18.0 * amp, 54.0 + g2 * 22.0 * amp)
        arm_r = (48.0 + g2 * 26.0 * amp, 62.0 - g * 24.0 * amp)
        leg_l = (-7.0, 4.0)
        leg_r = (7.0, 4.0)
        mouth = "talk" if (math.sin(u * math.tau * 5.0) > -0.15) else "smile"
        eye = "blink" if blink else "open"
        prop = "speech"
        arcs = [
            ((46.0, -148.0), (66.0, -124.0), (54.0, -96.0), True),
        ]

    elif aid == "eat":
        ph = _wave_phase(u, easing, cycles=2.0)
        lift = 0.5 + 0.5 * math.sin(ph)
        chew = math.sin(u * math.tau * 6.0)
        hip_y = -76.0 - abs(chew) * 1.8 * wt_mul
        torso_deg = 4.0 + lift * 4.0
        head_deg = 10.0 * lift + chew * 3.0
        arm_l = (-18.0, 18.0)
        arm_r = (58.0 + lift * 32.0 * amp, 86.0 + lift * 38.0 * amp)
        leg_l = (-6.0, 3.0)
        leg_r = (7.0, 3.0)
        mouth = "eat" if (lift > 0.45 or chew > 0.2) else "smile"
        eye = "happy" if lift > 0.55 else "open"
        prop = "apple"
        prop_phase = lift

    elif aid == "sit":
        ph = _wave_phase(u, easing, cycles=1.5)
        sway = math.sin(ph)
        hip_y = -46.0 - sway * 2.0 * wt_mul
        torso_deg = -4.0 + sway * 3.0 * amp
        head_deg = sway * 3.5 * amp
        leg_l = (78.0, -82.0)
        leg_r = (86.0, -84.0)
        arm_l = (-8.0, 48.0)
        arm_r = (16.0, 56.0 + sway * 8.0 * amp)
        foot_l_ang = 88.0
        foot_r_ang = 88.0
        eye = "blink" if blink else "open"
        mouth = "smile"
        shadow_scale = 1.15

    elif aid == "laugh":
        ph = _wave_phase(u, easing, cycles=4.0)
        b = math.sin(ph)
        hip_y = -76.0 - abs(b) * 8.0 * wt_mul
        torso_deg = -10.0 - abs(b) * 8.0 * amp
        head_deg = -16.0 + b * 9.0 * amp
        arm_l = (-34.0 - b * 10.0, 72.0)
        arm_r = (36.0 + b * 10.0, 72.0)
        leg_l = (-9.0, 8.0)
        leg_r = (9.0, 8.0)
        mouth = "laugh"
        eye = "happy"
        arcs = [
            ((-44.0, -162.0), (-58.0, -142.0), (-46.0, -122.0), False),
            ((44.0, -162.0), (58.0, -142.0), (46.0, -122.0), False),
        ]

    elif aid == "cry":
        ph = _wave_phase(u, easing, cycles=3.0)
        sob = math.sin(ph)
        hip_y = -74.0 + abs(sob) * 5.0 * wt_mul
        torso_deg = 12.0 + abs(sob) * 5.0 * amp
        head_deg = 18.0 + sob * 5.0 * amp
        arm_l = (-34.0, -108.0 + sob * 8.0 * amp)
        arm_r = (34.0, 108.0 - sob * 8.0 * amp)
        leg_l = (-8.0, 8.0)
        leg_r = (8.0, 8.0)
        mouth = "cry"
        eye = "cry"
        prop = "tear"
        prop_phase = (u * 3.0) % 1.0

    elif aid == "fall":
        if u < 0.25:
            k = apply_demo_easing(u / 0.25, easing)
            sway = math.sin(k * math.pi * 2.0) * 10.0
            body_rot = sway
            hip_y = -76.0
            arm_l = (-64.0, 26.0)
            arm_r = (64.0, -26.0)
            mouth = "dizzy"
            eye = "dizzy"
            prop = "stars"
        elif u < 0.55:
            k = apply_demo_easing((u - 0.25) / 0.30, easing)
            body_rot = -86.0 * k
            hip_y = -76.0 + k * 54.0 * max(0.7, wt_mul)
            shadow_x = -k * 28.0
            shadow_scale = 1.0 + k * 0.55
            arm_l = (-108.0 * k - 20.0, 20.0)
            arm_r = (92.0 * k + 20.0, -15.0)
            leg_l = (-10.0, 16.0 * k)
            leg_r = (14.0, 26.0 * k)
            mouth = "dizzy"
            eye = "dizzy"
            prop = "stars"
        else:
            bounce = math.sin(((u - 0.55) / 0.45) * math.pi * 2.0) * math.exp(-3.5 * (u - 0.55))
            body_rot = -86.0 - bounce * 6.0 * (1.0 - stiff * 0.5)
            hip_y = -22.0
            shadow_x = -28.0
            shadow_scale = 1.62
            arm_l = (-124.0, 22.0)
            arm_r = (108.0, -14.0)
            leg_l = (-12.0, 14.0)
            leg_r = (12.0, 24.0)
            mouth = "dizzy"
            eye = "dizzy"
            prop = "stars"

    elif aid == "think":
        ph = _wave_phase(u, easing, cycles=1.5)
        nod = math.sin(ph)
        hip_y = -76.0
        torso_deg = -3.0 + nod * 2.0
        head_deg = -9.0 + nod * 4.5 * amp
        arm_l = (-12.0, 62.0)
        arm_r = (48.0, 96.0 + nod * 4.0)
        leg_l = (-8.0, 3.0)
        leg_r = (8.0, 3.0)
        mouth = "think"
        eye = "up"
        prop = "thought"
        prop_phase = u

    # Build world coordinates from hip upward & downward
    hip = (hip_x, hip_y)
    t_rad = math.radians(torso_deg)
    chest = (hip[0] + math.sin(t_rad) * 44.0, hip[1] - math.cos(t_rad) * 44.0)
    neck = (chest[0] + math.sin(t_rad) * 14.0, chest[1] - math.cos(t_rad) * 14.0)
    h_rad = math.radians(torso_deg + head_deg)
    head = (neck[0] + math.sin(h_rad) * 32.0, neck[1] - math.cos(h_rad) * 32.0)

    # Shoulder attachments
    px, py = math.cos(t_rad), math.sin(t_rad)
    shoulder_l = (chest[0] - px * 20.0, chest[1] - py * 20.0 + 4.0)
    shoulder_r = (chest[0] + px * 20.0, chest[1] + py * 20.0 + 4.0)

    elbow_l, hand_l = _limb_chain(shoulder_l, 29.0, arm_l[0] - torso_deg * 0.5, 27.0, arm_l[1])
    elbow_r, hand_r = _limb_chain(shoulder_r, 29.0, arm_r[0] - torso_deg * 0.5, 27.0, arm_r[1])

    hip_l = (hip[0] - 9.0, hip[1] + 2.0)
    hip_r = (hip[0] + 9.0, hip[1] + 2.0)
    knee_l, ankle_l = _limb_chain(hip_l, 34.0, leg_l[0], 34.0, -abs(leg_l[1]) if leg_l[1] >= 0 else leg_l[1])
    knee_r, ankle_r = _limb_chain(hip_r, 34.0, leg_r[0], 34.0, -abs(leg_r[1]) if leg_r[1] >= 0 else leg_r[1])

    fl_rad = math.radians(foot_l_ang)
    fr_rad = math.radians(foot_r_ang)
    toe_l = (ankle_l[0] + math.sin(fl_rad) * 17.0, ankle_l[1] + math.cos(fl_rad) * 17.0)
    toe_r = (ankle_r[0] + math.sin(fr_rad) * 17.0, ankle_r[1] + math.cos(fr_rad) * 17.0)

    if abs(body_rot) > 0.01:
        pivot = (hip[0], hip[1] + 10.0)
        hip = _rot_pt(hip, pivot, body_rot)
        chest = _rot_pt(chest, pivot, body_rot)
        neck = _rot_pt(neck, pivot, body_rot)
        head = _rot_pt(head, pivot, body_rot)
        shoulder_l = _rot_pt(shoulder_l, pivot, body_rot)
        elbow_l = _rot_pt(elbow_l, pivot, body_rot)
        hand_l = _rot_pt(hand_l, pivot, body_rot)
        shoulder_r = _rot_pt(shoulder_r, pivot, body_rot)
        elbow_r = _rot_pt(elbow_r, pivot, body_rot)
        hand_r = _rot_pt(hand_r, pivot, body_rot)
        hip_l = _rot_pt(hip_l, pivot, body_rot)
        knee_l = _rot_pt(knee_l, pivot, body_rot)
        ankle_l = _rot_pt(ankle_l, pivot, body_rot)
        toe_l = _rot_pt(toe_l, pivot, body_rot)
        hip_r = _rot_pt(hip_r, pivot, body_rot)
        knee_r = _rot_pt(knee_r, pivot, body_rot)
        ankle_r = _rot_pt(ankle_r, pivot, body_rot)
        toe_r = _rot_pt(toe_r, pivot, body_rot)
        torso_deg += body_rot

    return DemoCharacterPose(
        action_id=aid,
        frame=f,
        hip=hip,
        chest=chest,
        neck=neck,
        head=head,
        head_angle=head_deg,
        torso_angle=torso_deg,
        shoulder_l=shoulder_l,
        elbow_l=elbow_l,
        hand_l=hand_l,
        shoulder_r=shoulder_r,
        elbow_r=elbow_r,
        hand_r=hand_r,
        hip_l=hip_l,
        knee_l=knee_l,
        ankle_l=ankle_l,
        toe_l=toe_l,
        hip_r=hip_r,
        knee_r=knee_r,
        ankle_r=ankle_r,
        toe_r=toe_r,
        mouth_mode=mouth,
        eye_mode=eye,
        show_prop=prop,
        prop_phase=prop_phase,
        body_rotation=body_rot,
        shadow_scale=shadow_scale,
        shadow_x=shadow_x,
        motion_arcs=arcs,
    )
