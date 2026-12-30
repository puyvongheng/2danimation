from __future__ import annotations

from pathlib import Path

from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone
from src.core.model.document import Document
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import BoneLayer, GroupLayer, ImageLayer, SwitchLayer, VectorLayer
from src.core.model.shapes import make_ellipse_path, make_rectangle_path
from src.core.model.types import InterpolationType, ShapeStyle


def _img_part(
    png_dir: Path,
    filename: str,
    name: str,
    bound_bone_id: str | None,
    scale: float,
    x: float,
    y: float,
    rotation: float,
) -> ImageLayer:
    lyr = ImageLayer(
        name=name,
        bound_bone_id=bound_bone_id,
        image_path=str(png_dir / filename),
        width=2048.0,
        height=2048.0,
    )
    lyr.tracks["scale_x"].default_value = scale
    lyr.tracks["scale_y"].default_value = scale
    lyr.tracks["x"].default_value = x
    lyr.tracks["y"].default_value = y
    lyr.tracks["rotation"].default_value = rotation
    return lyr


def create_khmer_modular_rig(
    character_dir: Path,
    name: str = "តួអង្គខ្មែរ HD",
    x: float = 640.0,
    y: float = 420.0,
    scale: float = 0.13,
) -> BoneLayer:
    """Assemble the 2048x2048 modular Khmer PNG parts into a full 12-bone rig."""
    png_dir = character_dir / "PNG"
    rig = BoneLayer(name=name)
    rig.tracks["x"].default_value = x
    rig.tracks["y"].default_value = y

    # 12-bone hierarchy
    b_torso = Bone(id="km_torso", name="Torso", parent_id=None, position=Vec2(0, 0), angle=-90.0, length=1250 * scale)
    b_head = Bone(id="km_head", name="Head", parent_id="km_torso", position=Vec2(10 * scale, 0), angle=0.0, length=1300 * scale)

    b_uarm_l = Bone(id="km_uarm_l", name="UpperArm_L", parent_id="km_torso", position=Vec2(-180 * scale, -320 * scale), angle=-155.0, length=620 * scale)
    b_farm_l = Bone(id="km_farm_l", name="Forearm_L", parent_id="km_uarm_l", position=Vec2(0, 0), angle=-15.0, length=680 * scale)
    b_hand_l = Bone(id="km_hand_l", name="Hand_L", parent_id="km_farm_l", position=Vec2(0, 0), angle=0.0, length=420 * scale)

    b_uarm_r = Bone(id="km_uarm_r", name="UpperArm_R", parent_id="km_torso", position=Vec2(-180 * scale, 320 * scale), angle=155.0, length=620 * scale)
    b_farm_r = Bone(id="km_farm_r", name="Forearm_R", parent_id="km_uarm_r", position=Vec2(0, 0), angle=15.0, length=680 * scale)
    b_hand_r = Bone(id="km_hand_r", name="Hand_R", parent_id="km_farm_r", position=Vec2(0, 0), angle=0.0, length=420 * scale)

    b_thigh_l = Bone(id="km_thigh_l", name="Thigh_L", parent_id=None, position=Vec2(-180 * scale, 20 * scale), angle=96.0, length=780 * scale)
    b_shin_l = Bone(id="km_shin_l", name="Shin_L", parent_id="km_thigh_l", position=Vec2(0, 0), angle=-6.0, length=740 * scale)
    b_foot_l = Bone(id="km_foot_l", name="Foot_L", parent_id="km_shin_l", position=Vec2(0, 0), angle=-10.0, length=360 * scale)

    b_thigh_r = Bone(id="km_thigh_r", name="Thigh_R", parent_id=None, position=Vec2(180 * scale, 20 * scale), angle=84.0, length=780 * scale)
    b_shin_r = Bone(id="km_shin_r", name="Shin_R", parent_id="km_thigh_r", position=Vec2(0, 0), angle=6.0, length=740 * scale)
    b_foot_r = Bone(id="km_foot_r", name="Foot_R", parent_id="km_shin_r", position=Vec2(0, 0), angle=10.0, length=360 * scale)

    rig.bones = [
        b_torso, b_head,
        b_uarm_l, b_farm_l, b_hand_l,
        b_uarm_r, b_farm_r, b_hand_r,
        b_thigh_l, b_shin_l, b_foot_l,
        b_thigh_r, b_shin_r, b_foot_r,
    ]

    # Limb alignment helpers (downward PNGs rotated -90 deg, upward Torso/Head rotated +90 deg)
    def _limb(fname: str, label: str, bid: str, pivot_y: float) -> ImageLayer:
        return _img_part(png_dir, fname, label, bid, scale, -pivot_y * scale, 1024 * scale, -90.0)

    def _up(fname: str, label: str, bid: str | None, pivot_y: float) -> ImageLayer:
        return _img_part(png_dir, fname, label, bid, scale, pivot_y * scale, -1024 * scale, 90.0)

    # Head Group (all 2048x2048 face parts share the exact same canvas)
    head_y = 1660.0
    eyes_open = GroupLayer(name="Eyes Open")
    eyes_open.children = [
        _up("ភ្នែកស_ឆ្វេង.png", "EyeWhite_L", None, head_y),
        _up("ភ្នែកស_ស្តាំ.png", "EyeWhite_R", None, head_y),
        _up("គ្រាប់ភ្នែក_ឆ្វេង.png", "Pupil_L", None, head_y),
        _up("គ្រាប់ភ្នែក_ស្តាំ.png", "Pupil_R", None, head_y),
    ]
    eyes_closed = GroupLayer(name="Eyes Closed")
    eyes_closed.children = [
        _up("ភ្នែកបិទ_ឆ្វេង.png", "EyeClosed_L", None, head_y),
        _up("ភ្នែកបិទ_ស្តាំ.png", "EyeClosed_R", None, head_y),
    ]
    eyes_switch = SwitchLayer(name="Eyes Switch", bound_bone_id="km_head")
    eyes_switch.children = [eyes_open, eyes_closed]
    eyes_switch.active_child_track.default_value = eyes_open.id
    eyes_switch.active_child_track.set_keyframe(0, eyes_open.id, InterpolationType.STEP)
    eyes_switch.active_child_track.set_keyframe(36, eyes_closed.id, InterpolationType.STEP)
    eyes_switch.active_child_track.set_keyframe(40, eyes_open.id, InterpolationType.STEP)

    mouth_switch = SwitchLayer(name="Mouth Switch", bound_bone_id="km_head")
    m_closed = _up("មាត់បិទ.png", "Rest", None, head_y)
    m_open = _up("មាត់អា.png", "Open (Ah)", None, head_y)
    m_smile = _up("មាត់ញញឹម.png", "Smile", None, head_y)
    m_ee = _up("មាត់អ៊ី.png", "Ee", None, head_y)
    m_oo = _up("មាត់អូ.png", "Oo", None, head_y)
    mouth_switch.children = [m_closed, m_open, m_smile, m_ee, m_oo]
    mouth_switch.active_child_track.default_value = m_smile.id
    mouth_switch.active_child_track.set_keyframe(0, m_smile.id, InterpolationType.STEP)

    # Order layers back-to-front
    rig.children = [
        # Back hair & neck
        _up("សក់ខាងក្រោយ.png", "Back Hair", "km_head", head_y),
        _up("ក.png", "Neck", "km_torso", 1500.0),
        # Left arm (behind torso)
        _limb("ដើមដៃ_ឆ្វេង.png", "UpperArm_L", "km_uarm_l", 280.0),
        _limb("កំភួនដៃ_ឆ្វេង.png", "Forearm_L", "km_farm_l", 290.0),
        _limb("បាតដៃ_ឆ្វេង.png", "Hand_L", "km_hand_l", 350.0),
        # Legs
        _limb("ភ្លៅ_ឆ្វេង.png", "Thigh_L", "km_thigh_l", 270.0),
        _limb("កំភួនជើង_ឆ្វេង.png", "Shin_L", "km_shin_l", 270.0),
        _limb("ប្រអប់ជើង_ឆ្វេង.png", "Foot_L", "km_foot_l", 680.0),
        _limb("ភ្លៅ_ស្តាំ.png", "Thigh_R", "km_thigh_r", 270.0),
        _limb("កំភួនជើង_ស្តាំ.png", "Shin_R", "km_shin_r", 270.0),
        _limb("ប្រអប់ជើង_ស្តាំ.png", "Foot_R", "km_foot_r", 680.0),
        # Torso & Krama
        _up("ដងខ្លួនគ្មានដៃ.png", "Torso", "km_torso", 1500.0),
        _up("ក្រមាចង្កេះ.png", "Waist Krama", "km_torso", 1500.0),
        _up("កន្ទុយក្រមា.png", "Krama Tail", "km_torso", 1500.0),
        # Head & Face
        _up("ត្រចៀកឆ្វេង.png", "Ear_L", "km_head", head_y),
        _up("ត្រចៀកស្តាំ.png", "Ear_R", "km_head", head_y),
        _up("មុខទទេ.png", "Face", "km_head", head_y),
        eyes_switch,
        _up("ចិញ្ចើម_ឆ្វេង.png", "Eyebrow_L", "km_head", head_y),
        _up("ចិញ្ចើម_ស្តាំ.png", "Eyebrow_R", "km_head", head_y),
        _up("ច្រមុះ.png", "Nose", "km_head", head_y),
        mouth_switch,
        _up("សក់ខាងមុខ.png", "Front Hair", "km_head", head_y),
        _up("ក្រមាក្បាល.png", "Head Krama", "km_head", head_y),
        # Right arm (front)
        _limb("ដើមដៃ_ស្តាំ.png", "UpperArm_R", "km_uarm_r", 280.0),
        _limb("កំភួនដៃ_ស្តាំ.png", "Forearm_R", "km_farm_r", 290.0),
        _limb("បាតដៃ_ស្តាំ.png", "Hand_R", "km_hand_r", 350.0),
    ]

    # Friendly waving animation on Right Arm
    uarm_tr = KeyframeTrack("km_uarm_r:angle", 155.0)
    uarm_tr.set_keyframe(0, 155.0, InterpolationType.SMOOTH)
    uarm_tr.set_keyframe(18, 60.0, InterpolationType.SMOOTH)
    uarm_tr.set_keyframe(48, 60.0, InterpolationType.SMOOTH)
    uarm_tr.set_keyframe(72, 155.0, InterpolationType.SMOOTH)
    rig.bone_tracks["km_uarm_r:angle"] = uarm_tr

    farm_tr = KeyframeTrack("km_farm_r:angle", 15.0)
    farm_tr.set_keyframe(0, 15.0, InterpolationType.SMOOTH)
    farm_tr.set_keyframe(18, -45.0, InterpolationType.SMOOTH)
    farm_tr.set_keyframe(28, -10.0, InterpolationType.SMOOTH)
    farm_tr.set_keyframe(38, -45.0, InterpolationType.SMOOTH)
    farm_tr.set_keyframe(48, -10.0, InterpolationType.SMOOTH)
    farm_tr.set_keyframe(72, 15.0, InterpolationType.SMOOTH)
    rig.bone_tracks["km_farm_r:angle"] = farm_tr

    return rig


def create_khmer_modular_demo_document(character_dir: Path) -> Document:
    """Create a ready-to-animate Document featuring the Khmer Modular HD character."""
    doc = Document(
        name="តួអង្គខ្មែរ HD (Modular Rig)",
        width=1280,
        height=720,
        fps=24,
        total_frames=96,
        background_color="#E3F2FD",
    )
    bg = VectorLayer(name="Background")
    bg.paths.extend([
        make_ellipse_path(180, 120, 50, 50, ShapeStyle(fill_color="#FFEE58", stroke_color="#FBC02D"), "Sun"),
        make_rectangle_path(0, 560, 1280, 160, ShapeStyle(fill_color="#81C784", stroke_enabled=False), "Ground"),
    ])
    doc.layers.append(bg)
    doc.layers.append(create_khmer_modular_rig(character_dir))
    return doc
