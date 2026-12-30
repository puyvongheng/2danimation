from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import (
    BoneLayer,
    Layer,
    SwitchLayer,
    VectorLayer,
)
from src.core.model.shapes import (
    VectorPath,
    VectorPoint,
    make_ellipse_path,
    make_rectangle_path,
)
from src.core.model.types import AudioTrack, InterpolationType, ShapeStyle


def _default_camera_tracks() -> dict[str, KeyframeTrack]:
    return {
        "x": KeyframeTrack("x", 0.0),
        "y": KeyframeTrack("y", 0.0),
        "zoom": KeyframeTrack("zoom", 1.0),
        "rotation": KeyframeTrack("rotation", 0.0),
        "pitch_x": KeyframeTrack("pitch_x", 0.0),
        "yaw_y": KeyframeTrack("yaw_y", 0.0),
        "noise_amp": KeyframeTrack("noise_amp", 0.0),
    }


def _default_lighting_tracks() -> dict[str, KeyframeTrack]:
    return {
        "darkness": KeyframeTrack("darkness", 0.0),
        "tint_r": KeyframeTrack("tint_r", 10.0),
        "tint_g": KeyframeTrack("tint_g", 16.0),
        "tint_b": KeyframeTrack("tint_b", 42.0),
    }


@dataclass
class Document:
    """Root 2D animation project document."""

    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    name: str = "Untitled Animation"
    width: int = 1280
    height: int = 720
    fps: int = 24
    total_frames: int = 1440
    background_color: str = "#F5F7FA"
    layers: list[Layer] = field(default_factory=list)
    camera_tracks: dict[str, KeyframeTrack] = field(default_factory=_default_camera_tracks)
    lighting_tracks: dict[str, KeyframeTrack] = field(default_factory=_default_lighting_tracks)
    layer_order_track: KeyframeTrack = field(default_factory=lambda: KeyframeTrack("layer_order", ""))
    audio_tracks: list[AudioTrack] = field(default_factory=list)
    subtitles: list[tuple[int, int, str]] = field(default_factory=list)  # (start_frame, end_frame, text)
    subtitle_speakers: dict[int, str] = field(default_factory=dict)  # cue_idx -> character layer_id
    subtitle_switches: dict[int, str] = field(default_factory=dict)  # cue_idx -> SwitchLayer id for lip-sync
    subtitle_voices: dict[int, str] = field(default_factory=dict)  # cue_idx -> TTS voice_id
    markers: dict[int, str] = field(default_factory=dict)  # frame -> marker label
    beat_frames: list[int] = field(default_factory=list)  # Auto-detected audio beat frame indices
    dof_enabled: bool = False
    dof_focus_z: float = 0.0
    dof_range: float = 250.0
    video_volume: float = 1.0
    voice_volume: float = 1.0
    bg_volume: float = 1.0
    sfx_volume: float = 1.0

    def find_layer(self, layer_id: str) -> Layer | None:
        def _search(items: list[Layer]) -> Layer | None:
            for layer in items:
                if layer.id == layer_id:
                    return layer
                found = _search(layer.children)
                if found is not None:
                    return found
            return None

        return _search(self.layers)


def create_demo_rig_document() -> Document:
    """Create a sample rigged & animated cartoon character for immediate testing."""
    doc = Document(name="Cartoon Rig Demo", width=1280, height=720, fps=24, total_frames=1440)

    # Background ground
    bg_layer = VectorLayer(name="Background")
    bg_layer.paths.append(
        make_rectangle_path(
            0, 560, 1280, 160,
            style=ShapeStyle(fill_color="#A5D6A7", stroke_enabled=False),
            name="Grass",
        )
    )
    doc.layers.append(bg_layer)

    # Character Bone Rig
    rig = BoneLayer(name="Hero Rig")
    rig.tracks["x"].default_value = 640.0
    rig.tracks["y"].default_value = 420.0

    b_torso = Bone(id="b_torso", name="Torso", parent_id=None, position=Vec2(0, 40), angle=-90, length=110)
    b_head = Bone(id="b_head", name="Head", parent_id="b_torso", position=Vec2(0, 0), angle=0, length=70)
    b_arm_l = Bone(id="b_arm_l", name="Arm_L", parent_id="b_torso", position=Vec2(-10, -20), angle=-140, length=75)
    b_arm_r = Bone(id="b_arm_r", name="Arm_R", parent_id="b_torso", position=Vec2(-10, 20), angle=140, length=75)
    rig.bones = [b_torso, b_head, b_arm_l, b_arm_r]

    # Animate waving right arm + subtle head nod
    arm_track = KeyframeTrack("b_arm_r:angle", 140.0)
    arm_track.set_keyframe(0, 140.0, InterpolationType.SMOOTH)
    arm_track.set_keyframe(18, 45.0, InterpolationType.SMOOTH)
    arm_track.set_keyframe(36, 75.0, InterpolationType.SMOOTH)
    arm_track.set_keyframe(54, 45.0, InterpolationType.SMOOTH)
    arm_track.set_keyframe(72, 140.0, InterpolationType.SMOOTH)
    rig.bone_tracks["b_arm_r:angle"] = arm_track

    head_track = KeyframeTrack("b_head:angle", 0.0)
    head_track.set_keyframe(0, -6.0, InterpolationType.SMOOTH)
    head_track.set_keyframe(24, 8.0, InterpolationType.SMOOTH)
    head_track.set_keyframe(48, -6.0, InterpolationType.SMOOTH)
    rig.bone_tracks["b_head:angle"] = head_track

    # Body parts bound to bones
    torso_layer = VectorLayer(name="Torso", bound_bone_id="b_torso")
    torso_layer.paths.append(
        make_ellipse_path(55, 0, 58, 38, ShapeStyle(fill_color="#42A5F5"), name="TorsoShape")
    )

    arm_l_layer = VectorLayer(name="Left Arm", bound_bone_id="b_arm_l")
    arm_l_layer.paths.append(
        make_ellipse_path(38, 0, 42, 13, ShapeStyle(fill_color="#FFCC80"), name="ArmLShape")
    )

    arm_r_layer = VectorLayer(name="Right Arm", bound_bone_id="b_arm_r")
    arm_r_layer.paths.append(
        make_ellipse_path(38, 0, 42, 13, ShapeStyle(fill_color="#FFCC80"), name="ArmRShape")
    )

    head_layer = VectorLayer(name="Head", bound_bone_id="b_head")
    head_layer.paths.extend([
        make_ellipse_path(45, 0, 48, 46, ShapeStyle(fill_color="#FFE0B2"), name="HeadBase"),
        make_ellipse_path(58, -14, 7, 9, ShapeStyle(fill_color="#263238", stroke_enabled=False), name="EyeL"),
        make_ellipse_path(58, 14, 7, 9, ShapeStyle(fill_color="#263238", stroke_enabled=False), name="EyeR"),
    ])

    # Mouth Switch Layer for lip-sync
    mouth_switch = SwitchLayer(name="Mouth Switch", bound_bone_id="b_head")
    mouth_closed = VectorLayer(name="Rest")
    mouth_closed.paths.append(
        VectorPath(
            name="Smile",
            points=[VectorPoint(Vec2(24, -12)), VectorPoint(Vec2(18, 0)), VectorPoint(Vec2(24, 12))],
            closed=False,
            style=ShapeStyle(fill_enabled=False, stroke_color="#B71C1C", stroke_width=3.5),
        )
    )
    mouth_open = VectorLayer(name="Open")
    mouth_open.paths.append(
        make_ellipse_path(20, 0, 9, 13, ShapeStyle(fill_color="#C62828", stroke_color="#4A0000"), name="OpenMouth")
    )
    mouth_switch.children = [mouth_closed, mouth_open]
    mouth_switch.active_child_track.default_value = mouth_closed.id
    mouth_switch.active_child_track.set_keyframe(0, mouth_closed.id, InterpolationType.STEP)
    mouth_switch.active_child_track.set_keyframe(16, mouth_open.id, InterpolationType.STEP)
    mouth_switch.active_child_track.set_keyframe(28, mouth_closed.id, InterpolationType.STEP)
    mouth_switch.active_child_track.set_keyframe(40, mouth_open.id, InterpolationType.STEP)
    mouth_switch.active_child_track.set_keyframe(52, mouth_closed.id, InterpolationType.STEP)

    rig.children = [arm_l_layer, torso_layer, head_layer, mouth_switch, arm_r_layer]
    doc.layers.append(rig)
    return doc


def create_controlled_bones_demo_document() -> Document:
    """Create a Moho-style Controlled Bones demo (Master Control Bone driving mirrored & delayed bones)."""
    doc = Document(name="Controlled Bones Demo (Moho Part 29)", total_frames=120, fps=24)

    rig = BoneLayer(name="Controlled Rig")
    rig.tracks["x"].default_value = 640.0
    rig.tracks["y"].default_value = 430.0

    # Master Control Bone B1 on the left side
    b_master = Bone(
        id="b_ctrl_master", name="B1 (Master)", parent_id=None,
        position=Vec2(-240, 0), angle=-90.0, length=120.0, strength=0.0, color="#22C55E",
    )
    b_center = Bone(
        id="b_body_root", name="Body Root", parent_id=None,
        position=Vec2(0, 60), angle=-90.0, length=90.0, strength=130.0, color="#94A3B8",
    )
    # Mirrored wings driven by B1 (+100% and -100%)
    b_wing_l = Bone(
        id="b_wing_l", name="Wing L (+100%)", parent_id="b_body_root",
        position=Vec2(-20, -10), angle=-55.0, length=130.0, strength=140.0, color="#38BDF8",
        angle_control_bone_id="b_ctrl_master", angle_control_scale=1.0, angle_control_delay=0.0,
    )
    b_wing_r = Bone(
        id="b_wing_r", name="Wing R (-100% Mirror)", parent_id="b_body_root",
        position=Vec2(20, 10), angle=55.0, length=130.0, strength=140.0, color="#38BDF8",
        angle_control_bone_id="b_ctrl_master", angle_control_scale=-1.0, angle_control_delay=0.0,
    )
    # Delayed wave tentacle driven by B1 (Delay +4fr and +8fr)
    b_tent1 = Bone(
        id="b_tent1", name="Tentacle Base (Delay 4fr)", parent_id="b_body_root",
        position=Vec2(0, 0), angle=-20.0, length=95.0, strength=110.0, color="#A855F7",
        angle_control_bone_id="b_ctrl_master", angle_control_scale=0.8, angle_control_delay=4.0,
        dynamics_enabled=True, torque_force=2.0, spring_force=2.5, damping_force=1.2,
    )
    b_tent2 = Bone(
        id="b_tent2", name="Tentacle Tip (Delay 8fr)", parent_id="b_tent1",
        position=Vec2(0, 0), angle=15.0, length=85.0, strength=100.0, color="#EC4899",
        angle_control_bone_id="b_ctrl_master", angle_control_scale=1.2, angle_control_delay=8.0,
        dynamics_enabled=True, torque_force=2.5, spring_force=2.0, damping_force=1.0,
    )
    rig.bones = [b_master, b_center, b_wing_l, b_wing_r, b_tent1, b_tent2]

    # Animate Master Control Bone B1 oscillating smoothly
    ctrl_ang = KeyframeTrack("b_ctrl_master:angle", -90.0)
    for fr, ang in [(0, -90.0), (20, -135.0), (45, -45.0), (70, -135.0), (95, -45.0), (120, -90.0)]:
        ctrl_ang.set_keyframe(fr, ang, InterpolationType.SMOOTH)
    rig.bone_tracks["b_ctrl_master:angle"] = ctrl_ang

    body_v = VectorLayer(name="Body", bound_bone_id="b_body_root")
    body_v.paths.append(make_ellipse_path(45, 0, 52, 42, ShapeStyle(fill_color="#8B5CF6", stroke_color="#3B0764", stroke_width=3.0), "BodyOval"))

    wing_l_v = VectorLayer(name="Wing L", bound_bone_id="b_wing_l")
    wing_l_v.paths.append(make_ellipse_path(65, 0, 68, 22, ShapeStyle(fill_color="#38BDF8", stroke_color="#0C4A6E", stroke_width=2.5), "WingLShape"))

    wing_r_v = VectorLayer(name="Wing R", bound_bone_id="b_wing_r")
    wing_r_v.paths.append(make_ellipse_path(65, 0, 68, 22, ShapeStyle(fill_color="#38BDF8", stroke_color="#0C4A6E", stroke_width=2.5), "WingRShape"))

    tent1_v = VectorLayer(name="Tentacle 1", bound_bone_id="b_tent1")
    tent1_v.paths.append(make_ellipse_path(48, 0, 50, 18, ShapeStyle(fill_color="#C084FC", stroke_color="#581C87", stroke_width=2.5), "Tent1Shape"))

    tent2_v = VectorLayer(name="Tentacle 2", bound_bone_id="b_tent2")
    tent2_v.paths.append(make_ellipse_path(42, 0, 44, 14, ShapeStyle(fill_color="#F472B6", stroke_color="#831843", stroke_width=2.5), "Tent2Shape"))

    rig.children = [wing_l_v, wing_r_v, tent1_v, tent2_v, body_v]
    doc.layers.append(rig)
    return doc
