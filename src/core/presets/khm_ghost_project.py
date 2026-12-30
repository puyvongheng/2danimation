from __future__ import annotations

from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone
from src.core.model.document import Document
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import BoneLayer, GroupLayer, SwitchLayer, VectorLayer
from src.core.model.shapes import (
    VectorPath,
    VectorPoint,
    make_ellipse_path,
    make_rectangle_path,
)
from src.core.model.types import InterpolationType, ShapeStyle


def _st(fill: str, outline: str = "#39302C", width: float = 3.5, fill_on: bool = True, stroke_on: bool = True) -> ShapeStyle:
    return ShapeStyle(
        fill_color=fill,
        fill_enabled=fill_on,
        stroke_color=outline,
        stroke_width=width,
        stroke_enabled=stroke_on,
    )


def _make_hand_with_fingers(skin: str, outline: str = "#39302C") -> list[VectorPath]:
    """Palm + 5 distinct fingers along +X."""
    paths = [make_ellipse_path(8, 0, 10, 9, _st(skin, outline, 2.5), "Palm")]
    for fy, fl in [(-8, 10), (-4, 13), (0, 14), (4, 13), (8, 11)]:
        paths.append(make_ellipse_path(18 + fl * 0.35, fy, fl * 0.55, 2.5, _st(skin, outline, 2.0), "Finger"))
    return paths


def _make_foot_with_toes(skin: str, shoe_color: str | None = None, outline: str = "#39302C") -> list[VectorPath]:
    """Foot + 5 toes (or flip-flop strap)."""
    paths = [make_ellipse_path(10, 10, 18, 9, _st(shoe_color or skin, outline, 2.5), "FootBase")]
    for tx in (-2, 4, 10, 16, 21):
        paths.append(make_ellipse_path(tx + 4, 18, 3.0, 3.5, _st(skin, outline, 1.8), "Toe"))
    return paths


def build_char_01_ajruk(x: float = 520.0, y: float = 680.0) -> BoneLayer:
    """CHAR_01: អាជ្រូក — slim, tall chibi, 3-spike hair, ears, nose, fingers, toes, krama."""
    rig = BoneLayer(name="CHAR_01_អាជ្រូក")
    rig.tracks["x"].default_value = x
    rig.tracks["y"].default_value = y

    b_hip = Bone(id="c1_hip", name="Hip", parent_id=None, position=Vec2(0, 0), angle=-90, length=45)
    b_spine = Bone(id="c1_spine", name="Spine", parent_id="c1_hip", position=Vec2(0, 0), angle=0, length=85)
    b_neck = Bone(id="c1_neck", name="Neck", parent_id="c1_spine", position=Vec2(0, 0), angle=0, length=24)
    b_head = Bone(id="c1_head", name="Head", parent_id="c1_neck", position=Vec2(0, 0), angle=0, length=125)
    b_uarm_l = Bone(id="c1_uarm_l", name="UpperArm_L", parent_id="c1_spine", position=Vec2(-15, -28), angle=-145, length=56)
    b_farm_l = Bone(id="c1_farm_l", name="Forearm_L", parent_id="c1_uarm_l", position=Vec2(0, 0), angle=-15, length=50)
    b_hand_l = Bone(id="c1_hand_l", name="Hand_L", parent_id="c1_farm_l", position=Vec2(0, 0), angle=0, length=26)
    b_uarm_r = Bone(id="c1_uarm_r", name="UpperArm_R", parent_id="c1_spine", position=Vec2(-15, 28), angle=145, length=56)
    b_farm_r = Bone(id="c1_farm_r", name="Forearm_R", parent_id="c1_uarm_r", position=Vec2(0, 0), angle=15, length=50)
    b_hand_r = Bone(id="c1_hand_r", name="Hand_R", parent_id="c1_farm_r", position=Vec2(0, 0), angle=0, length=26)
    b_thigh_l = Bone(id="c1_thigh_l", name="Thigh_L", parent_id="c1_hip", position=Vec2(0, -18), angle=182, length=62)
    b_shin_l = Bone(id="c1_shin_l", name="Shin_L", parent_id="c1_thigh_l", position=Vec2(0, 0), angle=0, length=58)
    b_foot_l = Bone(id="c1_foot_l", name="Foot_L", parent_id="c1_shin_l", position=Vec2(0, 0), angle=-90, length=28)
    b_thigh_r = Bone(id="c1_thigh_r", name="Thigh_R", parent_id="c1_hip", position=Vec2(0, 18), angle=178, length=62)
    b_shin_r = Bone(id="c1_shin_r", name="Shin_R", parent_id="c1_thigh_r", position=Vec2(0, 0), angle=0, length=58)
    b_foot_r = Bone(id="c1_foot_r", name="Foot_R", parent_id="c1_shin_r", position=Vec2(0, 0), angle=-90, length=28)

    rig.bones = [
        b_hip, b_spine, b_neck, b_head,
        b_uarm_l, b_farm_l, b_hand_l, b_uarm_r, b_farm_r, b_hand_r,
        b_thigh_l, b_shin_l, b_foot_l, b_thigh_r, b_shin_r, b_foot_r,
    ]

    skin, shirt, pants, hair = "#F4C08B", "#4285D9", "#795548", "#25242A"

    uarm_l = VectorLayer(name="UpperArm_L", bound_bone_id="c1_uarm_l", paths=[make_ellipse_path(28, 0, 30, 11, _st(shirt))])
    farm_l = VectorLayer(name="Forearm_L", bound_bone_id="c1_farm_l", paths=[make_ellipse_path(25, 0, 27, 9, _st(skin))])
    hand_l = VectorLayer(name="Hand_L", bound_bone_id="c1_hand_l", paths=_make_hand_with_fingers(skin))
    uarm_r = VectorLayer(name="UpperArm_R", bound_bone_id="c1_uarm_r", paths=[make_ellipse_path(28, 0, 30, 11, _st(shirt))])
    farm_r = VectorLayer(name="Forearm_R", bound_bone_id="c1_farm_r", paths=[make_ellipse_path(25, 0, 27, 9, _st(skin))])
    hand_r = VectorLayer(name="Hand_R", bound_bone_id="c1_hand_r", paths=_make_hand_with_fingers(skin))

    thigh_l = VectorLayer(name="Thigh_L", bound_bone_id="c1_thigh_l", paths=[make_rectangle_path(0, -13, 62, 26, _st(pants))])
    shin_l = VectorLayer(name="Shin_L", bound_bone_id="c1_shin_l", paths=[make_ellipse_path(28, 0, 30, 9, _st(skin))])
    foot_l = VectorLayer(name="Foot_L", bound_bone_id="c1_foot_l", paths=_make_foot_with_toes(skin, "#8D6E63"))
    thigh_r = VectorLayer(name="Thigh_R", bound_bone_id="c1_thigh_r", paths=[make_rectangle_path(0, -13, 62, 26, _st(pants))])
    shin_r = VectorLayer(name="Shin_R", bound_bone_id="c1_shin_r", paths=[make_ellipse_path(28, 0, 30, 9, _st(skin))])
    foot_r = VectorLayer(name="Foot_R", bound_bone_id="c1_foot_r", paths=_make_foot_with_toes(skin, "#8D6E63"))

    neck = VectorLayer(name="Neck", bound_bone_id="c1_neck", paths=[make_rectangle_path(0, -10, 26, 20, _st(skin))])
    torso = VectorLayer(name="Torso", bound_bone_id="c1_spine", paths=[
        make_ellipse_path(45, 0, 48, 30, _st(shirt)),
        make_ellipse_path(86, 0, 12, 26, _st("#D32F2F")),  # Krama scarf
    ])

    head_base = VectorLayer(name="Head", bound_bone_id="c1_head", paths=[
        make_ellipse_path(58, -60, 10, 14, _st(skin)),  # Ear_L
        make_ellipse_path(58, 60, 10, 14, _st(skin)),   # Ear_R
        make_ellipse_path(62, 0, 62, 58, _st(skin)),
        VectorPath(
            name="HairSpikes",
            points=[
                VectorPoint(Vec2(95, -45)), VectorPoint(Vec2(142, -32)),
                VectorPoint(Vec2(118, -10)), VectorPoint(Vec2(150, 4)),
                VectorPoint(Vec2(118, 18)), VectorPoint(Vec2(138, 38)),
                VectorPoint(Vec2(92, 46)), VectorPoint(Vec2(106, 0)),
            ],
            closed=True,
            style=_st(hair),
        ),
        make_rectangle_path(82, -32, 6, 22, _st(hair, stroke_on=False)),  # Eyebrow L
        make_rectangle_path(82, 10, 6, 22, _st(hair, stroke_on=False)),   # Eyebrow R
        VectorPath(name="Nose", points=[VectorPoint(Vec2(50, -3)), VectorPoint(Vec2(42, 4)), VectorPoint(Vec2(40, -3))], closed=False, style=_st("#C68642", fill_on=False, width=3.0)),
    ])

    expr_sw = SwitchLayer(name="Eyes Switch", bound_bone_id="c1_head")
    eyes_norm = VectorLayer(name="Normal", paths=[
        make_ellipse_path(64, -20, 12, 12, _st("#FFFFFF")),
        make_ellipse_path(64, 20, 12, 12, _st("#FFFFFF")),
        make_ellipse_path(64, -19, 6, 6, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(64, 21, 6, 6, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(67, -17, 2.5, 2.5, _st("#FFFFFF", stroke_on=False)),
        make_ellipse_path(67, 23, 2.5, 2.5, _st("#FFFFFF", stroke_on=False)),
    ])
    eyes_scared = VectorLayer(name="Scared", paths=[
        make_ellipse_path(64, -20, 17, 17, _st("#FFFFFF")),
        make_ellipse_path(64, 20, 17, 17, _st("#FFFFFF")),
        make_ellipse_path(64, -20, 3, 3, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(64, 20, 3, 3, _st("#1A1A2E", stroke_on=False)),
    ])
    expr_sw.children = [eyes_norm, eyes_scared]
    expr_sw.active_child_track.default_value = eyes_norm.id

    mouth_sw = SwitchLayer(name="Mouth Switch", bound_bone_id="c1_head")
    m_rest = VectorLayer(name="Rest", paths=[
        VectorPath(name="Rest", points=[VectorPoint(Vec2(24, -14)), VectorPoint(Vec2(20, 0)), VectorPoint(Vec2(24, 14))], closed=False, style=_st("#B71C1C", fill_on=False))
    ])
    m_open = VectorLayer(name="Open_A", paths=[make_ellipse_path(22, 0, 12, 16, _st("#C62828"))])
    mouth_sw.children = [m_rest, m_open]
    mouth_sw.active_child_track.default_value = m_rest.id

    rig.children = [
        uarm_l, farm_l, hand_l, thigh_l, shin_l, foot_l, thigh_r, shin_r, foot_r,
        torso, neck, head_base, expr_sw, mouth_sw, uarm_r, farm_r, hand_r,
    ]
    from src.core.rigging.turnaround import build_head_turnaround_switch
    t_sw = build_head_turnaround_switch("c1_head", skin, hair)
    t_sw.visible = False
    rig.children.append(t_sw)
    return rig


def build_char_02_athat(x: float = 880.0, y: float = 700.0) -> BoneLayer:
    """CHAR_02: អាធាត់ — round chubby cheeks, big belly, fingers, toes, ears, nose, food bag."""
    rig = BoneLayer(name="CHAR_02_អាធាត់")
    rig.tracks["x"].default_value = x
    rig.tracks["y"].default_value = y

    b_hip = Bone(id="c2_hip", name="Hip", parent_id=None, position=Vec2(0, 0), angle=-90, length=38)
    b_spine = Bone(id="c2_spine", name="Spine", parent_id="c2_hip", position=Vec2(0, 0), angle=0, length=82)
    b_head = Bone(id="c2_head", name="Head", parent_id="c2_spine", position=Vec2(8, 0), angle=0, length=120)
    b_uarm_l = Bone(id="c2_uarm_l", name="UpperArm_L", parent_id="c2_spine", position=Vec2(-18, -42), angle=-140, length=46)
    b_hand_l = Bone(id="c2_hand_l", name="Hand_L", parent_id="c2_uarm_l", position=Vec2(0, 0), angle=0, length=24)
    b_uarm_r = Bone(id="c2_uarm_r", name="UpperArm_R", parent_id="c2_spine", position=Vec2(-18, 42), angle=140, length=46)
    b_hand_r = Bone(id="c2_hand_r", name="Hand_R", parent_id="c2_uarm_r", position=Vec2(0, 0), angle=0, length=24)
    b_leg_l = Bone(id="c2_leg_l", name="Leg_L", parent_id="c2_hip", position=Vec2(0, -24), angle=180, length=74)
    b_foot_l = Bone(id="c2_foot_l", name="Foot_L", parent_id="c2_leg_l", position=Vec2(0, 0), angle=-90, length=26)
    b_leg_r = Bone(id="c2_leg_r", name="Leg_R", parent_id="c2_hip", position=Vec2(0, 24), angle=180, length=74)
    b_foot_r = Bone(id="c2_foot_r", name="Foot_R", parent_id="c2_leg_r", position=Vec2(0, 0), angle=-90, length=26)

    rig.bones = [b_hip, b_spine, b_head, b_uarm_l, b_hand_l, b_uarm_r, b_hand_r, b_leg_l, b_foot_l, b_leg_r, b_foot_r]

    skin, shirt, pants, hair = "#F6C998", "#F5C542", "#527C49", "#29262B"

    uarm_l = VectorLayer(name="Arm_L", bound_bone_id="c2_uarm_l", paths=[make_ellipse_path(24, 0, 28, 13, _st(shirt))])
    hand_l = VectorLayer(name="Hand_L", bound_bone_id="c2_hand_l", paths=_make_hand_with_fingers(skin))
    uarm_r = VectorLayer(name="Arm_R", bound_bone_id="c2_uarm_r", paths=[make_ellipse_path(24, 0, 28, 13, _st(shirt))])
    hand_r = VectorLayer(name="Hand_R", bound_bone_id="c2_hand_r", paths=_make_hand_with_fingers(skin))
    leg_l = VectorLayer(name="Leg_L", bound_bone_id="c2_leg_l", paths=[make_rectangle_path(0, -16, 44, 32, _st(pants)), make_ellipse_path(56, 0, 18, 12, _st(skin))])
    foot_l = VectorLayer(name="Foot_L", bound_bone_id="c2_foot_l", paths=_make_foot_with_toes(skin))
    leg_r = VectorLayer(name="Leg_R", bound_bone_id="c2_leg_r", paths=[make_rectangle_path(0, -16, 44, 32, _st(pants)), make_ellipse_path(56, 0, 18, 12, _st(skin))])
    foot_r = VectorLayer(name="Foot_R", bound_bone_id="c2_foot_r", paths=_make_foot_with_toes(skin))

    torso = VectorLayer(name="Torso_Belly", bound_bone_id="c2_spine", paths=[
        make_ellipse_path(42, 0, 52, 54, _st(shirt)),
        make_ellipse_path(18, 48, 22, 18, _st("#8D6E63")),  # Food bag
    ])
    head = VectorLayer(name="Head", bound_bone_id="c2_head", paths=[
        make_ellipse_path(56, -62, 10, 14, _st(skin)),  # Ear_L
        make_ellipse_path(56, 62, 10, 14, _st(skin)),   # Ear_R
        make_ellipse_path(58, 0, 60, 64, _st(skin)),
        make_ellipse_path(96, -8, 24, 52, _st(hair)),
        make_rectangle_path(78, -28, 5, 18, _st(hair, stroke_on=False)),
        make_rectangle_path(78, 10, 5, 18, _st(hair, stroke_on=False)),
        make_ellipse_path(58, -18, 9, 9, _st("#FFFFFF")),
        make_ellipse_path(58, 18, 9, 9, _st("#FFFFFF")),
        make_ellipse_path(58, -18, 4.5, 4.5, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(58, 18, 4.5, 4.5, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(44, 0, 5, 5, _st("#D49B6A", stroke_on=False)),  # Cute button nose
        make_ellipse_path(38, -32, 10, 10, _st("#FF8A80", stroke_on=False)),
        make_ellipse_path(38, 32, 10, 10, _st("#FF8A80", stroke_on=False)),
    ])
    mouth_sw = SwitchLayer(name="Mouth Switch", bound_bone_id="c2_head")
    m_rest = VectorLayer(name="Rest", paths=[
        VectorPath(name="Smile", points=[VectorPoint(Vec2(24, -14)), VectorPoint(Vec2(17, 0)), VectorPoint(Vec2(24, 14))], closed=False, style=_st("#B71C1C", fill_on=False))
    ])
    m_open = VectorLayer(name="Chewing_A", paths=[make_ellipse_path(22, 0, 11, 14, _st("#C62828"))])
    mouth_sw.children = [m_rest, m_open]
    mouth_sw.active_child_track.default_value = m_rest.id

    rig.children = [uarm_l, hand_l, leg_l, foot_l, leg_r, foot_r, torso, head, mouth_sw, uarm_r, hand_r]
    from src.core.rigging.turnaround import build_head_turnaround_switch
    t_sw = build_head_turnaround_switch("c2_head", skin, hair)
    t_sw.visible = False
    rig.children.append(t_sw)
    return rig


def build_char_03_ghost(x: float = 1360.0, y: float = 520.0) -> BoneLayer:
    """CHAR_03: ខ្មោចនាងសក់វែង — cute chibi ghost, long black hair, white dress, fingers, blue glow."""
    rig = BoneLayer(name="CHAR_03_ខ្មោចនាងសក់វែង")
    rig.tracks["x"].default_value = x
    rig.tracks["y"].default_value = y

    b_hip = Bone(id="c3_hip", name="Hip", parent_id=None, position=Vec2(0, 0), angle=-90, length=40)
    b_spine = Bone(id="c3_spine", name="Spine", parent_id="c3_hip", position=Vec2(0, 0), angle=0, length=80)
    b_head = Bone(id="c3_head", name="Head", parent_id="c3_spine", position=Vec2(5, 0), angle=0, length=115)
    b_tail = Bone(id="c3_tail", name="GhostTail", parent_id="c3_hip", position=Vec2(0, 0), angle=180, length=90)
    b_uarm_l = Bone(id="c3_uarm_l", name="Arm_L", parent_id="c3_spine", position=Vec2(-15, -26), angle=-145, length=60)
    b_hand_l = Bone(id="c3_hand_l", name="Hand_L", parent_id="c3_uarm_l", position=Vec2(0, 0), angle=0, length=22)
    b_uarm_r = Bone(id="c3_uarm_r", name="Arm_R", parent_id="c3_spine", position=Vec2(-15, 26), angle=145, length=60)
    b_hand_r = Bone(id="c3_hand_r", name="Hand_R", parent_id="c3_uarm_r", position=Vec2(0, 0), angle=0, length=22)

    rig.bones = [b_hip, b_spine, b_head, b_tail, b_uarm_l, b_hand_l, b_uarm_r, b_hand_r]

    dress, skin, hair, glow = "#F4F7FC", "#D7E5EE", "#242332", "#83D9FF"

    back_hair = VectorLayer(name="LongHair_Back", bound_bone_id="c3_head", paths=[make_ellipse_path(-15, 0, 95, 58, _st(hair))])
    tail = VectorLayer(name="GhostTail", bound_bone_id="c3_tail", paths=[
        VectorPath(
            name="Tail",
            points=[
                VectorPoint(Vec2(0, -32)), VectorPoint(Vec2(85, -18)),
                VectorPoint(Vec2(110, 0)), VectorPoint(Vec2(85, 18)), VectorPoint(Vec2(0, 32)),
            ],
            closed=True,
            style=_st(dress, outline=glow, width=5.0),
        )
    ])
    torso = VectorLayer(name="Dress", bound_bone_id="c3_spine", paths=[make_ellipse_path(40, 0, 52, 34, _st(dress, outline=glow, width=4.5))])
    arm_l = VectorLayer(name="Arm_L", bound_bone_id="c3_uarm_l", paths=[make_ellipse_path(30, 0, 32, 11, _st(dress, outline=glow))])
    hand_l = VectorLayer(name="Hand_L", bound_bone_id="c3_hand_l", paths=_make_hand_with_fingers(skin, glow))
    arm_r = VectorLayer(name="Arm_R", bound_bone_id="c3_uarm_r", paths=[make_ellipse_path(30, 0, 32, 11, _st(dress, outline=glow))])
    hand_r = VectorLayer(name="Hand_R", bound_bone_id="c3_hand_r", paths=_make_hand_with_fingers(skin, glow))
    head = VectorLayer(name="Head", bound_bone_id="c3_head", paths=[
        make_ellipse_path(54, -56, 8, 12, _st(skin, glow)),
        make_ellipse_path(54, 56, 8, 12, _st(skin, glow)),
        make_ellipse_path(55, 0, 58, 56, _st(skin, outline=glow, width=4.5)),
        make_ellipse_path(95, 0, 26, 54, _st(hair)),
        make_ellipse_path(43, 0, 3.5, 4, _st("#90A4AE", stroke_on=False)),  # Nose
    ])

    eye_sw = SwitchLayer(name="Eyes Switch", bound_bone_id="c3_head")
    e_norm = VectorLayer(name="Cute", paths=[
        make_ellipse_path(58, -18, 11, 13, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(58, 18, 11, 13, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(62, -16, 4, 4, _st("#FFFFFF", stroke_on=False)),
        make_ellipse_path(62, 20, 4, 4, _st("#FFFFFF", stroke_on=False)),
    ])
    e_angry = VectorLayer(name="AngryRed", paths=[
        make_ellipse_path(58, -18, 12, 12, _st("#FF5151")),
        make_ellipse_path(58, 18, 12, 12, _st("#FF5151")),
    ])
    eye_sw.children = [e_norm, e_angry]
    eye_sw.active_child_track.default_value = e_norm.id

    mouth_sw = SwitchLayer(name="Mouth Switch", bound_bone_id="c3_head")
    m_rest = VectorLayer(name="Rest", paths=[make_ellipse_path(20, 0, 6, 6, _st("#D81B60"))])
    m_open = VectorLayer(name="Open_A", paths=[make_ellipse_path(20, 0, 11, 14, _st("#AD1457"))])
    mouth_sw.children = [m_rest, m_open]
    mouth_sw.active_child_track.default_value = m_rest.id

    rig.children = [back_hair, tail, arm_l, hand_l, torso, head, eye_sw, mouth_sw, arm_r, hand_r]
    from src.core.rigging.turnaround import build_head_turnaround_switch
    t_sw = build_head_turnaround_switch("c3_head", skin, hair)
    t_sw.visible = False
    rig.children.append(t_sw)
    return rig


def build_background(bg_id: str) -> GroupLayer:
    """Create one of the 5 layered Parallax backgrounds (BG_01..BG_05)."""
    grp = GroupLayer(name=bg_id)
    sky = VectorLayer(name="01_Sky")
    clouds = VectorLayer(name="02_Clouds")
    buildings = VectorLayer(name="06_Buildings")
    ground = VectorLayer(name="07_Ground")
    props = VectorLayer(name="08_Props")

    if bg_id == "BG_01":
        sky.paths.append(make_rectangle_path(0, 0, 1920, 1080, _st("#FFAB91", stroke_on=False)))
        clouds.paths.extend([
            make_ellipse_path(340, 210, 130, 45, _st("#FFE0B2", stroke_on=False)),
            make_ellipse_path(1350, 180, 160, 50, _st("#FFE0B2", stroke_on=False)),
            make_ellipse_path(1580, 220, 80, 80, _st("#FFD54F", stroke_on=False)),
        ])
        buildings.paths.extend([
            make_rectangle_path(180, 430, 320, 240, _st("#8D6E63")),
            VectorPath(name="Roof", points=[VectorPoint(Vec2(140, 430)), VectorPoint(Vec2(340, 310)), VectorPoint(Vec2(540, 430))], closed=True, style=_st("#5D4037")),
            make_rectangle_path(1450, 360, 30, 360, _st("#6D4C41")),
            make_ellipse_path(1465, 350, 110, 40, _st("#388E3C")),
        ])
        ground.paths.append(make_rectangle_path(0, 720, 1920, 360, _st("#81C784", stroke_on=False)))
    elif bg_id == "BG_02":
        sky.paths.append(make_rectangle_path(0, 0, 1920, 1080, _st("#1A237E", stroke_on=False)))
        clouds.paths.append(make_ellipse_path(1520, 190, 95, 95, _st("#FFF9C4", stroke_on=False)))
        buildings.paths.extend([
            make_rectangle_path(220, 180, 60, 580, _st("#263238")),
            make_rectangle_path(1120, 140, 75, 620, _st("#263238")),
            make_rectangle_path(1680, 200, 55, 560, _st("#263238")),
        ])
        ground.paths.append(make_rectangle_path(0, 740, 1920, 340, _st("#2E4053", stroke_on=False)))
    elif bg_id in ("BG_03", "BG_04"):
        sky.paths.append(make_rectangle_path(0, 0, 1920, 1080, _st("#212121" if bg_id == "BG_04" else "#263238", stroke_on=False)))
        buildings.paths.extend([
            make_rectangle_path(620, 260, 680, 480, _st("#4E342E")),
            make_rectangle_path(880, 420, 160, 320, _st("#3E2723")),
            make_rectangle_path(1380, 340, 160, 220, _st("#83D9FF")),
        ])
        ground.paths.append(make_rectangle_path(0, 740, 1920, 340, _st("#37474F", stroke_on=False)))
        props.paths.append(make_rectangle_path(780, 640, 320, 24, _st("#6D4C41")))
    else:
        sky.paths.append(make_rectangle_path(0, 0, 1920, 1080, _st("#3E2723", stroke_on=False)))
        clouds.paths.extend([
            make_ellipse_path(450, 160, 35, 35, _st("#FFD54F")),
            make_ellipse_path(960, 160, 35, 35, _st("#FFD54F")),
            make_ellipse_path(1470, 160, 35, 35, _st("#FFD54F")),
        ])
        buildings.paths.append(make_rectangle_path(660, 180, 600, 90, _st("#FF8F00")))
        ground.paths.append(make_rectangle_path(0, 740, 1920, 340, _st("#5D4037", stroke_on=False)))
        props.paths.extend([
            make_rectangle_path(520, 630, 880, 28, _st("#8D6E63")),
            make_ellipse_path(960, 615, 55, 22, _st("#D84315")),
        ])

    grp.children = [sky, clouds, buildings, ground, props]
    return grp


SCENE_SPECS: list[tuple[str, str, str, int, int]] = [
    ("SCENE_01", "SCENE 01 — អ្នកក្លាហានប្រចាំភូមិ", "BG_01", 0, 1440),
    ("SCENE_02", "SCENE 02 — ដំណើរទៅផ្ទះខ្មោច", "BG_02", 1440, 2880),
    ("SCENE_03", "SCENE 03 — ផ្ទះអាថ៌កំបាំង", "BG_03", 2880, 4320),
    ("SCENE_04", "SCENE 04 — ខ្មោចចេញមុខ", "BG_04", 4320, 6120),
    ("SCENE_05", "SCENE 05 — ខ្មោចប្រើអស់ក្បាច់", "BG_04", 6120, 7920),
    ("SCENE_06", "SCENE 06 — ខ្មោចជួបខ្មោច", "BG_04", 7920, 9720),
    ("SCENE_07", "SCENE 07 — អាថ៌កំបាំងរបស់ខ្មោច", "BG_04", 9720, 11520),
    ("SCENE_08", "SCENE 08 — ហាងបាយខ្មោច", "BG_05", 11520, 13320),
    ("SCENE_09", "SCENE 09 — វិក្កយបត្រខ្មោច", "BG_05", 13320, 14400),
]


def create_scene_document(scene_idx: int = 0) -> Document:
    """Build an editable 1920x1080 @ 24fps animated Document for Scene 01..09."""
    sid, title, bg_id, start_f, end_f = SCENE_SPECS[scene_idx % len(SCENE_SPECS)]
    dur_frames = end_f - start_f

    doc = Document(
        name=f"ខ្មោចខ្លាចមនុស្ស — {title}",
        width=1920,
        height=1080,
        fps=24,
        total_frames=dur_frames,
        background_color="#1E222A",
    )
    doc.layers.append(build_background(bg_id))

    c1 = build_char_01_ajruk(540.0, 690.0)
    c2 = build_char_02_athat(920.0, 710.0)

    c1.tracks["x"].set_keyframe(0, 420.0, InterpolationType.SMOOTH)
    c1.tracks["x"].set_keyframe(120, 560.0, InterpolationType.SMOOTH)
    c1_arm = KeyframeTrack("c1_uarm_r:angle", 145.0)
    c1_arm.set_keyframe(0, 145.0, InterpolationType.SMOOTH)
    c1_arm.set_keyframe(48, 55.0, InterpolationType.SMOOTH)
    c1_arm.set_keyframe(96, 135.0, InterpolationType.SMOOTH)
    c1.bone_tracks["c1_uarm_r:angle"] = c1_arm

    c2_arm = KeyframeTrack("c2_uarm_l:angle", -140.0)
    c2_arm.set_keyframe(60, -140.0, InterpolationType.SMOOTH)
    c2_arm.set_keyframe(100, -65.0, InterpolationType.SMOOTH)
    c2_arm.set_keyframe(140, -140.0, InterpolationType.SMOOTH)
    c2.bone_tracks["c2_uarm_l:angle"] = c2_arm

    doc.layers.extend([c1, c2])

    if scene_idx >= 2:
        c3 = build_char_03_ghost(1380.0, 500.0)
        c3.tracks["y"].set_keyframe(0, 320.0, InterpolationType.SMOOTH)
        c3.tracks["y"].set_keyframe(48, 510.0, InterpolationType.SMOOTH)
        c3.tracks["y"].set_keyframe(96, 480.0, InterpolationType.SMOOTH)
        c3.tracks["y"].set_keyframe(144, 520.0, InterpolationType.SMOOTH)
        doc.layers.append(c3)

    doc.camera_tracks["x"].set_keyframe(0, -40.0, InterpolationType.SMOOTH)
    doc.camera_tracks["x"].set_keyframe(180, 0.0, InterpolationType.SMOOTH)
    doc.subtitles = [
        (0, 160, f"{title}"),
        (165, 360, "អាជ្រូក៖ ហែងដឹងអត់? ក្នុងភូមិយើងនេះ គ្មានអ្នកណាក្លាហានជាងអញទេ!"),
        (365, 560, "អាធាត់៖ ចុះម្សិលមិញ អ្នកណារត់ចោលខោពេលឃើញកង្កែប?"),
    ]
    return doc
