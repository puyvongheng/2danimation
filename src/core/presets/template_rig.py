from __future__ import annotations

from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone, SmartBoneAction
from src.core.model.document import Document
from src.core.model.layers import BoneLayer, GroupLayer, SwitchLayer, VectorLayer
from src.core.model.shapes import make_ellipse_path, make_rectangle_path
from src.core.model.types import ShapeStyle


def _st(fill: str, outline: str = "#2B2D42", width: float = 2.5) -> ShapeStyle:
    return ShapeStyle(
        fill_color=fill,
        fill_enabled=True,
        stroke_color=outline,
        stroke_width=width,
        stroke_enabled=True,
    )


def create_standard_template_rig(
    name: str = "Standard Template Rig (តួអង្គគំរូ)",
    x: float = 640.0,
    y: float = 360.0,
) -> BoneLayer:
    """Build a clean, standardized Rest-Pose Template Rig at Frame 0.

    Standard Bone Hierarchy:
      Hip -> Torso -> Neck -> Head
      Torso -> L_UpperArm -> L_ForeArm -> L_Hand
      Torso -> R_UpperArm -> R_ForeArm -> R_Hand
      Hip -> L_Thigh -> L_Shin -> L_Foot
      Hip -> R_Thigh -> R_Shin -> R_Foot
    Plus Smart Bone dials: Smart_HeadTurn, Smart_Blink.
    """
    rig = BoneLayer(name=name)
    rig.tracks["x"].default_value = x
    rig.tracks["y"].default_value = y

    # Standard Rest Pose at Frame 0: upright torso, arms angled slightly outward (15 deg), legs straight down
    b_hip = Bone(id="tpl_hip", name="Hip", parent_id=None, position=Vec2(0, 0), angle=-90.0, length=42.0, color="#FFD54F")
    b_torso = Bone(id="tpl_torso", name="Torso", parent_id="tpl_hip", position=Vec2(0, 0), angle=0.0, length=90.0, color="#FFD54F")
    b_neck = Bone(id="tpl_neck", name="Neck", parent_id="tpl_torso", position=Vec2(0, 0), angle=0.0, length=20.0, color="#FFD54F")
    b_head = Bone(id="tpl_head", name="Head", parent_id="tpl_neck", position=Vec2(0, 0), angle=0.0, length=85.0, color="#FFB74D")

    # Left Arm (screen right, +15 deg outward from straight down)
    b_l_uarm = Bone(id="tpl_l_uarm", name="L_UpperArm", parent_id="tpl_torso", position=Vec2(-8, 34), angle=165.0, length=62.0, color="#4FC3F7")
    b_l_farm = Bone(id="tpl_l_farm", name="L_ForeArm", parent_id="tpl_l_uarm", position=Vec2(0, 0), angle=5.0, length=56.0, color="#4FC3F7")
    b_l_hand = Bone(id="tpl_l_hand", name="L_Hand", parent_id="tpl_l_farm", position=Vec2(0, 0), angle=0.0, length=24.0, color="#4FC3F7")

    # Right Arm (screen left, -15 deg outward from straight down)
    b_r_uarm = Bone(id="tpl_r_uarm", name="R_UpperArm", parent_id="tpl_torso", position=Vec2(-8, -34), angle=-165.0, length=62.0, color="#81C784")
    b_r_farm = Bone(id="tpl_r_farm", name="R_ForeArm", parent_id="tpl_r_uarm", position=Vec2(0, 0), angle=-5.0, length=56.0, color="#81C784")
    b_r_hand = Bone(id="tpl_r_hand", name="R_Hand", parent_id="tpl_r_farm", position=Vec2(0, 0), angle=0.0, length=24.0, color="#81C784")

    # Left Leg (screen right, straight down = 180 deg relative to Hip -90 -> world +90)
    b_l_thigh = Bone(id="tpl_l_thigh", name="L_Thigh", parent_id="tpl_hip", position=Vec2(0, 18), angle=180.0, length=74.0, color="#4FC3F7")
    b_l_shin = Bone(id="tpl_l_shin", name="L_Shin", parent_id="tpl_l_thigh", position=Vec2(0, 0), angle=0.0, length=72.0, color="#4FC3F7", target_bone_id="tpl_target_l", ik_bend_dir=1)
    b_l_foot = Bone(id="tpl_l_foot", name="L_Foot", parent_id="tpl_l_shin", position=Vec2(0, 0), angle=0.0, length=30.0, color="#4FC3F7", independent_angle=True)
    b_target_l = Bone(id="tpl_target_l", name="Target_L", parent_id=None, position=Vec2(18, 104), angle=0.0, length=32.0, strength=0.0, color="#22D3EE")

    # Right Leg (screen left, straight down)
    b_r_thigh = Bone(id="tpl_r_thigh", name="R_Thigh", parent_id="tpl_hip", position=Vec2(0, -18), angle=180.0, length=74.0, color="#81C784")
    b_r_shin = Bone(id="tpl_r_shin", name="R_Shin", parent_id="tpl_r_thigh", position=Vec2(0, 0), angle=0.0, length=72.0, color="#81C784", target_bone_id="tpl_target_r", ik_bend_dir=1)
    b_r_foot = Bone(id="tpl_r_foot", name="R_Foot", parent_id="tpl_r_shin", position=Vec2(0, 0), angle=0.0, length=30.0, color="#81C784", independent_angle=True)
    b_target_r = Bone(id="tpl_target_r", name="Target_R", parent_id=None, position=Vec2(-18, 104), angle=0.0, length=32.0, strength=0.0, color="#22D3EE")

    # Smart Bone Control Dials
    b_dial_turn = Bone(id="tpl_smart_turn", name="Smart_HeadTurn", parent_id=None, position=Vec2(145, -140), angle=-90.0, length=42.0, min_angle=-180.0, max_angle=180.0, color="#00E5FF")
    b_dial_blink = Bone(id="tpl_smart_blink", name="Smart_Blink", parent_id=None, position=Vec2(145, -80), angle=-90.0, length=42.0, min_angle=-180.0, max_angle=180.0, color="#FF8A65")

    rig.bones = [
        b_hip, b_torso, b_neck, b_head,
        b_l_uarm, b_l_farm, b_l_hand,
        b_r_uarm, b_r_farm, b_r_hand,
        b_l_thigh, b_l_shin, b_l_foot, b_target_l,
        b_r_thigh, b_r_shin, b_r_foot, b_target_r,
        b_dial_turn, b_dial_blink,
    ]

    skin, shirt, pants, shoe = "#F5CBA7", "#5C6BC0", "#455A64", "#263238"

    # Placeholder Artwork aligned cleanly to each standard bone
    l_uarm = VectorLayer(name="L_UpperArm", bound_bone_id="tpl_l_uarm", paths=[make_rectangle_path(0, -10, 62, 20, _st(shirt))])
    l_farm = VectorLayer(name="L_ForeArm", bound_bone_id="tpl_l_farm", paths=[make_rectangle_path(0, -8, 56, 16, _st(skin))])
    l_hand = VectorLayer(name="L_Hand", bound_bone_id="tpl_l_hand", paths=[make_ellipse_path(12, 0, 12, 9, _st(skin))])

    r_uarm = VectorLayer(name="R_UpperArm", bound_bone_id="tpl_r_uarm", paths=[make_rectangle_path(0, -10, 62, 20, _st(shirt))])
    r_farm = VectorLayer(name="R_ForeArm", bound_bone_id="tpl_r_farm", paths=[make_rectangle_path(0, -8, 56, 16, _st(skin))])
    r_hand = VectorLayer(name="R_Hand", bound_bone_id="tpl_r_hand", paths=[make_ellipse_path(12, 0, 12, 9, _st(skin))])

    l_thigh = VectorLayer(name="L_Thigh", bound_bone_id="tpl_l_thigh", paths=[make_rectangle_path(0, -12, 74, 24, _st(pants))])
    l_shin = VectorLayer(name="L_Shin", bound_bone_id="tpl_l_shin", paths=[make_rectangle_path(0, -10, 72, 20, _st(pants))])
    l_foot = VectorLayer(name="L_Foot", bound_bone_id="tpl_l_foot", paths=[make_ellipse_path(14, 0, 18, 9, _st(shoe))])

    r_thigh = VectorLayer(name="R_Thigh", bound_bone_id="tpl_r_thigh", paths=[make_rectangle_path(0, -12, 74, 24, _st(pants))])
    r_shin = VectorLayer(name="R_Shin", bound_bone_id="tpl_r_shin", paths=[make_rectangle_path(0, -10, 72, 20, _st(pants))])
    r_foot = VectorLayer(name="R_Foot", bound_bone_id="tpl_r_foot", paths=[make_ellipse_path(14, 0, 18, 9, _st(shoe))])

    hip_art = VectorLayer(name="Hip", bound_bone_id="tpl_hip", paths=[make_rectangle_path(-4, -30, 44, 60, _st(pants))])
    torso_art = VectorLayer(name="Torso", bound_bone_id="tpl_torso", paths=[make_rectangle_path(0, -34, 92, 68, _st(shirt))])
    neck_art = VectorLayer(name="Neck", bound_bone_id="tpl_neck", paths=[make_rectangle_path(0, -10, 22, 20, _st(skin))])

    # Head + Eyes Switch (Blink) + Mouth Switch
    head_front = VectorLayer(name="Front", paths=[
        make_ellipse_path(42, 0, 44, 42, _st(skin)),
        make_ellipse_path(68, 0, 18, 42, _st("#2C3E50")),
    ])
    head_34 = VectorLayer(name="3/4", paths=[
        make_ellipse_path(42, 6, 44, 40, _st(skin)),
        make_ellipse_path(68, 4, 18, 40, _st("#2C3E50")),
    ])
    head_side = VectorLayer(name="Side", paths=[
        make_ellipse_path(42, 10, 44, 36, _st(skin)),
        make_ellipse_path(68, 8, 18, 36, _st("#2C3E50")),
    ])
    head_switch = SwitchLayer(name="Head View", bound_bone_id="tpl_head")
    head_switch.children = [head_front, head_34, head_side]
    head_switch.active_child_track.default_value = head_front.id

    eyes_open = GroupLayer(name="Eyes Open", children=[
        VectorLayer(name="Eye_L", paths=[
            make_ellipse_path(44, 15, 7, 8, _st("#FFFFFF")),
            make_ellipse_path(44, 15, 3, 3.5, _st("#1A1A2E")),
        ]),
        VectorLayer(name="Eye_R", paths=[
            make_ellipse_path(44, -15, 7, 8, _st("#FFFFFF")),
            make_ellipse_path(44, -15, 3, 3.5, _st("#1A1A2E")),
        ]),
    ])
    eyes_closed = GroupLayer(name="Eyes Closed", children=[
        VectorLayer(name="Closed", paths=[
            make_rectangle_path(43, 8, 2.5, 14, _st("#1A1A2E")),
            make_rectangle_path(43, -22, 2.5, 14, _st("#1A1A2E")),
        ]),
    ])
    eyes_switch = SwitchLayer(name="Eyes Switch", bound_bone_id="tpl_head")
    eyes_switch.children = [eyes_open, eyes_closed]
    eyes_switch.active_child_track.default_value = eyes_open.id

    m_rest = VectorLayer(name="Rest", paths=[make_rectangle_path(22, -10, 2.5, 20, _st("#1A1A2E"))])
    m_open = VectorLayer(name="Open (Ah)", paths=[make_ellipse_path(22, 0, 7, 10, _st("#8E2424"))])
    mouth_switch = SwitchLayer(name="Mouth Switch", bound_bone_id="tpl_head")
    mouth_switch.children = [m_rest, m_open]
    mouth_switch.active_child_track.default_value = m_rest.id

    rig.smart_actions = [
        SmartBoneAction(
            name="Head Turn",
            bone_id="tpl_smart_turn",
            min_angle=-90.0,
            max_angle=0.0,
            target_type="switch",
            target_id=head_switch.id,
            switch_ids=[head_front.id, head_34.id, head_side.id],
            layer_prop_deltas={
                head_switch.id: {"y": 8.0},
                eyes_switch.id: {"y": 14.0},
                mouth_switch.id: {"y": 12.0},
            },
        ),
        SmartBoneAction(
            name="Head Turn L",
            bone_id="tpl_smart_turn",
            min_angle=-90.0,
            max_angle=-180.0,
            target_type="switch",
            target_id=head_switch.id,
            switch_ids=[head_front.id, head_34.id, head_side.id],
            layer_prop_deltas={
                head_switch.id: {"y": -8.0},
                eyes_switch.id: {"y": -14.0},
                mouth_switch.id: {"y": -12.0},
            },
        ),
        SmartBoneAction(
            name="Blink",
            bone_id="tpl_smart_blink",
            min_angle=-90.0,
            max_angle=90.0,
            target_type="switch",
            target_id=eyes_switch.id,
            switch_ids=[eyes_open.id, eyes_closed.id],
        ),
    ]

    rig.children = [
        r_foot, r_shin, r_thigh,
        l_foot, l_shin, l_thigh,
        r_hand, r_farm, r_uarm,
        hip_art, torso_art, neck_art,
        head_switch, eyes_switch, mouth_switch,
        l_hand, l_farm, l_uarm,
    ]
    return rig


def create_template_rig_document() -> Document:
    """Create a clean Document containing the Standard Template Rig at Frame 0 Rest Pose."""
    doc = Document(
        name="Standard Template Rig (តួអង្គគំរូ)",
        width=1280,
        height=720,
        fps=24,
        total_frames=96,
        background_color="#F0F4F8",
    )
    ground = VectorLayer(
        name="Ground Guide",
        paths=[
            make_rectangle_path(0, 520, 1280, 200, ShapeStyle(fill_color="#CFD8DC", stroke_enabled=False), "Floor"),
        ],
    )
    doc.layers = [ground, create_standard_template_rig(x=640.0, y=340.0)]
    return doc
