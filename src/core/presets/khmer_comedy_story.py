from __future__ import annotations

import tempfile
from pathlib import Path

from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone
from src.core.model.document import Document
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import BoneLayer, SwitchLayer, VectorLayer
from src.core.model.shapes import (
    VectorPath,
    VectorPoint,
    make_ellipse_path,
    make_rectangle_path,
)
from src.core.model.types import AudioTrack, InterpolationType, ShapeStyle


def _st(
    fill: str,
    outline: str = "#39302C",
    width: float = 3.0,
    fill_on: bool = True,
    stroke_on: bool = True,
    glow: bool = False,
    glow_color: str = "#FFF59D",
    glow_width: float = 18.0,
    shadow: bool = False,
    sx: float = 6.0,
    sy: float = 6.0,
) -> ShapeStyle:
    return ShapeStyle(
        fill_color=fill,
        fill_enabled=fill_on,
        stroke_color=outline,
        stroke_width=width,
        stroke_enabled=stroke_on,
        glow_enabled=glow,
        glow_color=glow_color,
        glow_width=glow_width,
        shadow_enabled=shadow,
        shadow_offset_x=sx,
        shadow_offset_y=sy,
    )


def _palm_paths(skin: str) -> list[VectorPath]:
    return [make_ellipse_path(7, 0, 9, 8, _st(skin, width=2.2), "Palm")]


def _shoe_paths(shoe: str) -> list[VectorPath]:
    return [make_ellipse_path(10, 8, 16, 8, _st(shoe, width=2.2), "Shoe")]


def _make_detailed_character(
    name: str,
    x: float,
    y: float,
    shirt_color: str,
    pants_color: str,
    skin_color: str,
    hair_color: str,
    is_female: bool = False,
    facing: int = 1,
) -> tuple[BoneLayer, SwitchLayer]:
    rig = BoneLayer(name=name)
    rig.tracks["x"].default_value = x
    rig.tracks["y"].default_value = y

    b_hip = Bone(id=f"{name}_hip", name="Hip", parent_id=None, position=Vec2(0, 0), angle=-90, length=35)
    b_spine = Bone(id=f"{name}_spine", name="Spine", parent_id=b_hip.id, position=Vec2(0, 0), angle=0, length=75)
    b_neck = Bone(id=f"{name}_neck", name="Neck", parent_id=b_spine.id, position=Vec2(0, 0), angle=0, length=18)
    b_head = Bone(id=f"{name}_head", name="Head", parent_id=b_neck.id, position=Vec2(0, 0), angle=0, length=105)

    b_uarm_f = Bone(id=f"{name}_uarm_f", name="UpperArm_F", parent_id=b_spine.id, position=Vec2(-12, 24 * facing), angle=142 * facing, length=46)
    b_farm_f = Bone(id=f"{name}_farm_f", name="Forearm_F", parent_id=b_uarm_f.id, position=Vec2(0, 0), angle=15 * facing, length=42)
    b_hand_f = Bone(id=f"{name}_hand_f", name="Hand_F", parent_id=b_farm_f.id, position=Vec2(0, 0), angle=0, length=22)

    b_uarm_b = Bone(id=f"{name}_uarm_b", name="UpperArm_B", parent_id=b_spine.id, position=Vec2(-12, -24 * facing), angle=-142 * facing, length=46)
    b_farm_b = Bone(id=f"{name}_farm_b", name="Forearm_B", parent_id=b_uarm_b.id, position=Vec2(0, 0), angle=-15 * facing, length=42)
    b_hand_b = Bone(id=f"{name}_hand_b", name="Hand_B", parent_id=b_farm_b.id, position=Vec2(0, 0), angle=0, length=22)

    b_thigh_l = Bone(id=f"{name}_thigh_l", name="Thigh_L", parent_id=b_hip.id, position=Vec2(0, -16), angle=182, length=54)
    b_shin_l = Bone(id=f"{name}_shin_l", name="Shin_L", parent_id=b_thigh_l.id, position=Vec2(0, 0), angle=0, length=50)
    b_foot_l = Bone(id=f"{name}_foot_l", name="Foot_L", parent_id=b_shin_l.id, position=Vec2(0, 0), angle=-90, length=24)

    b_thigh_r = Bone(id=f"{name}_thigh_r", name="Thigh_R", parent_id=b_hip.id, position=Vec2(0, 16), angle=178, length=54)
    b_shin_r = Bone(id=f"{name}_shin_r", name="Shin_R", parent_id=b_thigh_r.id, position=Vec2(0, 0), angle=0, length=50)
    b_foot_r = Bone(id=f"{name}_foot_r", name="Foot_R", parent_id=b_shin_r.id, position=Vec2(0, 0), angle=-90, length=24)

    rig.bones = [
        b_hip, b_spine, b_neck, b_head,
        b_uarm_f, b_farm_f, b_hand_f, b_uarm_b, b_farm_b, b_hand_b,
        b_thigh_l, b_shin_l, b_foot_l, b_thigh_r, b_shin_r, b_foot_r,
    ]

    finger_layers: list[VectorLayer] = []
    finger_specs = [
        ("thumb", "Thumb", -7.0, 9.0, -16.0),
        ("index", "Index", -3.5, 11.0, -6.0),
        ("middle", "Middle", 0.0, 12.0, 0.0),
        ("ring", "Ring", 3.5, 11.0, 6.0),
        ("pinky", "Pinky", 7.0, 9.0, 16.0),
    ]
    for side_key, side_lbl, parent_hand in [("b", "Back", b_hand_b), ("f", "Front", b_hand_f)]:
        for f_key, f_lbl, fy, fl, fang in finger_specs:
            fb = Bone(
                id=f"{name}_{side_key}_{f_key}",
                name=f"{side_lbl}_{f_lbl}",
                parent_id=parent_hand.id,
                position=Vec2(-7.0, fy),
                angle=fang,
                length=fl,
            )
            rig.bones.append(fb)
            finger_layers.append(
                VectorLayer(
                    name=f"{side_lbl} {f_lbl}",
                    bound_bone_id=fb.id,
                    paths=[make_ellipse_path(fl * 0.5, 0.0, fl * 0.5, 2.2, _st(skin_color, width=1.8), f_lbl)],
                )
            )

    b_toes_l = Bone(id=f"{name}_toes_l", name="Toes_L", parent_id=b_foot_l.id, position=Vec2(-4.0, 10.0), angle=0.0, length=12.0)
    b_toes_r = Bone(id=f"{name}_toes_r", name="Toes_R", parent_id=b_foot_r.id, position=Vec2(-4.0, 10.0), angle=0.0, length=12.0)
    rig.bones.extend([b_toes_l, b_toes_r])

    # Arms & Hands
    uarm_b = VectorLayer(name="Back UpperArm", bound_bone_id=b_uarm_b.id, paths=[make_ellipse_path(23, 0, 25, 10, _st(shirt_color))])
    farm_b = VectorLayer(name="Back Forearm", bound_bone_id=b_farm_b.id, paths=[make_ellipse_path(21, 0, 23, 8, _st(skin_color))])
    hand_b = VectorLayer(name="Back Hand", bound_bone_id=b_hand_b.id, paths=_palm_paths(skin_color))

    uarm_f = VectorLayer(name="Front UpperArm", bound_bone_id=b_uarm_f.id, paths=[make_ellipse_path(23, 0, 25, 10, _st(shirt_color))])
    farm_f = VectorLayer(name="Front Forearm", bound_bone_id=b_farm_f.id, paths=[make_ellipse_path(21, 0, 23, 8, _st(skin_color))])
    hand_f = VectorLayer(name="Front Hand", bound_bone_id=b_hand_f.id, paths=_palm_paths(skin_color))

    # Legs & Feet
    thigh_l = VectorLayer(name="Thigh_L", bound_bone_id=b_thigh_l.id, paths=[make_rectangle_path(0, -12, 54, 24, _st(pants_color))])
    shin_l = VectorLayer(name="Shin_L", bound_bone_id=b_shin_l.id, paths=[make_ellipse_path(25, 0, 27, 8, _st(skin_color))])
    foot_l = VectorLayer(name="Foot_L", bound_bone_id=b_foot_l.id, paths=_shoe_paths("#8D6E63"))
    toes_l = VectorLayer(name="Toes_L", bound_bone_id=b_toes_l.id, paths=[make_ellipse_path(tx, 5.0, 2.8, 3.2, _st(skin_color, width=1.5), "Toe") for tx in (-6, -1, 4, 9)])

    thigh_r = VectorLayer(name="Thigh_R", bound_bone_id=b_thigh_r.id, paths=[make_rectangle_path(0, -12, 54, 24, _st(pants_color))])
    shin_r = VectorLayer(name="Shin_R", bound_bone_id=b_shin_r.id, paths=[make_ellipse_path(25, 0, 27, 8, _st(skin_color))])
    foot_r = VectorLayer(name="Foot_R", bound_bone_id=b_foot_r.id, paths=_shoe_paths("#8D6E63"))
    toes_r = VectorLayer(name="Toes_R", bound_bone_id=b_toes_r.id, paths=[make_ellipse_path(tx, 5.0, 2.8, 3.2, _st(skin_color, width=1.5), "Toe") for tx in (-6, -1, 4, 9)])

    # Torso & Neck
    neck = VectorLayer(name="Neck", bound_bone_id=b_neck.id, paths=[make_rectangle_path(0, -9, 20, 18, _st(skin_color))])
    torso_paths = [make_ellipse_path(40, 0, 44, 30, _st(shirt_color))]
    if not is_female:
        torso_paths.append(make_ellipse_path(72, 0, 11, 25, _st("#D32F2F")))  # Krama scarf
    else:
        torso_paths.append(make_rectangle_path(-18, -28, 36, 56, _st(pants_color)))  # Sampot skirt
    torso = VectorLayer(name="Torso", bound_bone_id=b_spine.id, paths=torso_paths)

    # Head with Ears, Hair, Eyebrows, White Eyes + Pupils, Nose
    head_paths = [
        make_ellipse_path(48, -50, 9, 12, _st(skin_color)),  # Ear L
        make_ellipse_path(48, 50, 9, 12, _st(skin_color)),   # Ear R
        make_ellipse_path(52, 0, 52, 50, _st(skin_color)),   # Face
        make_ellipse_path(56, -16, 10, 11, _st("#FFFFFF")),  # Eye L
        make_ellipse_path(56, 16, 10, 11, _st("#FFFFFF")),   # Eye R
        make_ellipse_path(56, -15, 5, 5, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(56, 17, 5, 5, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(59, -13, 2, 2, _st("#FFFFFF", stroke_on=False)),
        make_ellipse_path(59, 19, 2, 2, _st("#FFFFFF", stroke_on=False)),
        make_rectangle_path(72, -26, 4.5, 18, _st(hair_color, stroke_on=False)),  # Eyebrow L
        make_rectangle_path(72, 8, 4.5, 18, _st(hair_color, stroke_on=False)),   # Eyebrow R
        VectorPath(name="Nose", points=[VectorPoint(Vec2(43, -3)), VectorPoint(Vec2(36, 4)), VectorPoint(Vec2(34, -2))], closed=False, style=_st("#C68642", fill_on=False, width=2.5)),
    ]
    if is_female:
        head_paths.extend([
            make_ellipse_path(86, 0, 22, 48, _st(hair_color)),
            make_ellipse_path(96, -24, 14, 14, _st(hair_color)),  # Hair bun
            make_ellipse_path(96, -34, 6, 6, _st("#FF4081")),     # Flower hairclip
        ])
    else:
        head_paths.append(
            VectorPath(
                name="Hair",
                points=[
                    VectorPoint(Vec2(82, -38)), VectorPoint(Vec2(114, -22)),
                    VectorPoint(Vec2(98, -6)), VectorPoint(Vec2(120, 6)),
                    VectorPoint(Vec2(96, 18)), VectorPoint(Vec2(110, 34)),
                    VectorPoint(Vec2(80, 40)), VectorPoint(Vec2(90, 0)),
                ],
                closed=True,
                style=_st(hair_color),
            )
        )
    head_layer = VectorLayer(name="Head", bound_bone_id=b_head.id, paths=head_paths)

    mouth_sw = SwitchLayer(name=f"{name} Mouth", bound_bone_id=b_head.id)
    m_rest = VectorLayer(name="Rest", paths=[
        VectorPath(name="Smile", points=[VectorPoint(Vec2(22, -12)), VectorPoint(Vec2(16, 0)), VectorPoint(Vec2(22, 12))], closed=False, style=_st("#B71C1C", fill_on=False))
    ])
    m_open = VectorLayer(name="Open", paths=[make_ellipse_path(19, 0, 9, 12, _st("#C62828", outline="#4A0000"))])
    mouth_sw.children = [m_rest, m_open]
    mouth_sw.active_child_track.default_value = m_rest.id

    rig.children = [
        uarm_b, farm_b, hand_b,
        *finger_layers[:5],
        thigh_l, shin_l, foot_l, toes_l, thigh_r, shin_r, foot_r, toes_r,
        torso, neck, head_layer, mouth_sw,
        uarm_f, farm_f, hand_f,
        *finger_layers[5:],
    ]
    return rig, mouth_sw


def create_khmer_comedy_story() -> Document:
    """Create 'រឿងកំប្លែង៖ ពូសុខទិញត្រី (Uncle Sok Buys Fish)' with detailed characters & village scenery."""
    doc = Document(
        name="រឿង៖ ពូសុខទិញត្រី (Khmer Comedy)",
        width=1280,
        height=720,
        fps=24,
        total_frames=384,
        background_color="#81D4FA",
    )

    # 1. Detailed Village & Market Background with Animated Clouds & Swaying Trees
    sun_layer = VectorLayer(name="Sun (Glowing)")
    sun_layer.paths.append(
        make_ellipse_path(150, 105, 52, 52, _st("#FFEE58", "#FBC02D", glow=True, glow_color="#FFF59D", glow_width=32.0), "Sun")
    )
    sun_layer.tracks["scale_x"].set_keyframe(0, 1.0, InterpolationType.SMOOTH)
    sun_layer.tracks["scale_x"].set_keyframe(36, 1.06, InterpolationType.SMOOTH)
    sun_layer.tracks["scale_x"].loop_mode = "pingpong"
    sun_layer.tracks["scale_y"].set_keyframe(0, 1.0, InterpolationType.SMOOTH)
    sun_layer.tracks["scale_y"].set_keyframe(36, 1.06, InterpolationType.SMOOTH)
    sun_layer.tracks["scale_y"].loop_mode = "pingpong"

    clouds_layer = VectorLayer(name="Drifting Clouds (ពពក)")
    clouds_layer.paths.extend([
        make_ellipse_path(220, 130, 75, 28, _st("#FFFFFF", stroke_on=False, shadow=True, sx=4, sy=5), "Cloud1"),
        make_ellipse_path(265, 115, 50, 26, _st("#FFFFFF", stroke_on=False), "Cloud1b"),
        make_ellipse_path(860, 105, 85, 30, _st("#FFFFFF", stroke_on=False, shadow=True, sx=4, sy=5), "Cloud2"),
        make_ellipse_path(910, 92, 55, 25, _st("#FFFFFF", stroke_on=False), "Cloud2b"),
    ])
    clouds_layer.tracks["x"].set_keyframe(0, -120.0, InterpolationType.LINEAR)
    clouds_layer.tracks["x"].set_keyframe(384, 340.0, InterpolationType.LINEAR)
    clouds_layer.tracks["y"].set_keyframe(0, 0.0, InterpolationType.SMOOTH)
    clouds_layer.tracks["y"].set_keyframe(48, 8.0, InterpolationType.SMOOTH)
    clouds_layer.tracks["y"].loop_mode = "pingpong"

    scenery = VectorLayer(name="Village House & Ground")
    scenery.paths.extend([
        make_ellipse_path(320, 520, 420, 90, _st("#A5D6A7", stroke_on=False), "HillL"),
        make_ellipse_path(980, 520, 450, 100, _st("#A5D6A7", stroke_on=False), "HillR"),
        make_rectangle_path(0, 510, 1280, 210, _st("#81C784", stroke_on=False), "Grass"),
        make_rectangle_path(0, 585, 1280, 85, _st("#D7CCC8", stroke_on=False), "DirtRoad"),
        make_rectangle_path(75, 355, 15, 160, _st("#5D4037", shadow=True), "Stilt1"),
        make_rectangle_path(215, 355, 15, 160, _st("#5D4037", shadow=True), "Stilt2"),
        make_rectangle_path(65, 275, 175, 95, _st("#8D6E63", shadow=True, sx=8, sy=8), "HouseBody"),
        make_rectangle_path(110, 305, 42, 42, _st("#FFF59D", glow=True, glow_color="#FFEE58", glow_width=14.0), "Window"),
        VectorPath(name="HouseRoof", points=[VectorPoint(Vec2(45, 275)), VectorPoint(Vec2(152, 200)), VectorPoint(Vec2(260, 275))], closed=True, style=_st("#6D4C41", shadow=True)),
        make_ellipse_path(140, 540, 18, 8, _st("#4CAF50", stroke_on=False), "Tuft1"),
        make_ellipse_path(1060, 550, 20, 9, _st("#4CAF50", stroke_on=False), "Tuft2"),
        make_ellipse_path(142, 534, 5, 5, _st("#FFEB3B", stroke_on=False, glow=True, glow_color="#FFF59D", glow_width=8.0), "Flower1"),
    ])

    trees_layer = VectorLayer(name="Swaying Trees (ដើមឈើ)")
    trees_layer.paths.extend([
        make_rectangle_path(1155, 240, 24, 280, _st("#6D4C41", shadow=True), "PalmTrunk"),
        make_ellipse_path(1110, 235, 60, 18, _st("#388E3C", shadow=True), "PalmLeaf1"),
        make_ellipse_path(1220, 235, 60, 18, _st("#2E7D32", shadow=True), "PalmLeaf2"),
        make_ellipse_path(1167, 210, 22, 52, _st("#43A047"), "PalmLeaf3"),
        make_rectangle_path(365, 330, 28, 190, _st("#5D4037", shadow=True), "TreeTrunk"),
        make_ellipse_path(378, 300, 72, 62, _st("#4CAF50", shadow=True, sx=10, sy=10), "TreeCanopy1"),
        make_ellipse_path(335, 315, 48, 44, _st("#66BB6A"), "TreeCanopy2"),
        make_ellipse_path(420, 315, 48, 44, _st("#43A047"), "TreeCanopy3"),
    ])
    trees_layer.tracks["rotation"].set_keyframe(0, -1.2, InterpolationType.SMOOTH)
    trees_layer.tracks["rotation"].set_keyframe(42, 1.2, InterpolationType.SMOOTH)
    trees_layer.tracks["rotation"].loop_mode = "pingpong"

    stall = VectorLayer(name="Market Stall & Lantern")
    stall.paths.extend([
        make_rectangle_path(535, 240, 14, 290, _st("#6D4C41", shadow=True), "PostL"),
        make_rectangle_path(815, 240, 14, 290, _st("#6D4C41", shadow=True), "PostR"),
        VectorPath(name="Awning", points=[VectorPoint(Vec2(495, 250)), VectorPoint(Vec2(535, 195)), VectorPoint(Vec2(830, 195)), VectorPoint(Vec2(870, 250))], closed=True, style=_st("#E53935", shadow=True, sx=8, sy=8)),
        make_rectangle_path(555, 205, 50, 42, _st("#FFFFFF", stroke_on=False), "Stripe1"),
        make_rectangle_path(660, 205, 50, 42, _st("#FFFFFF", stroke_on=False), "Stripe2"),
        make_rectangle_path(765, 205, 50, 42, _st("#FFFFFF", stroke_on=False), "Stripe3"),
        # Glowing warm market lantern
        make_ellipse_path(682, 275, 16, 20, _st("#FFCA28", "#E65100", glow=True, glow_color="#FFD54F", glow_width=24.0), "Lantern"),
        make_rectangle_path(520, 460, 320, 24, _st("#8D6E63", shadow=True, sx=6, sy=8), "TableTop"),
        make_rectangle_path(545, 484, 22, 95, _st("#6D4C41", shadow=True), "LegL"),
        make_rectangle_path(795, 484, 22, 95, _st("#6D4C41", shadow=True), "LegR"),
        make_ellipse_path(760, 444, 34, 20, _st("#FFB74D", "#8D6E63", shadow=True), "Basket"),
        make_ellipse_path(650, 455, 55, 10, _st("#FFFFFF", shadow=True), "Plate"),
        # Ground shadows under characters & table
        make_ellipse_path(680, 582, 165, 16, _st("#558B2F", stroke_on=False), "TableShadow"),
    ])
    # Assign 3D multi-plane Z-depths for true 3D camera parallax & perspective
    sun_layer.tracks["z"].default_value = -420.0
    clouds_layer.tracks["z"].default_value = -340.0
    scenery.tracks["z"].default_value = -200.0
    trees_layer.tracks["z"].default_value = -110.0
    stall.tracks["z"].default_value = -35.0
    doc.layers.extend([sun_layer, clouds_layer, scenery, trees_layer, stall])

    # 2. Uncle Sok (ពូ សុខ) — 16s extended animation
    sok_rig, sok_mouth = _make_detailed_character(
        "ពូ សុខ (Uncle Sok)", 220.0, 465.0, "#1E88E5", "#6D4C41", "#FFCC80", "#25242A", is_female=False, facing=1
    )
    sok_rig.tracks["z"].default_value = 35.0
    from src.core.rigging.expressions import apply_expression_to_bone_layer
    apply_expression_to_bone_layer(sok_rig, "Normal", 0)
    apply_expression_to_bone_layer(sok_rig, "Happy", 36)
    apply_expression_to_bone_layer(sok_rig, "Scared", 214)
    apply_expression_to_bone_layer(sok_rig, "Laughing", 290)
    sok_rig.tracks["x"].set_keyframe(0, 180.0, InterpolationType.SMOOTH)
    sok_rig.tracks["x"].set_keyframe(36, 360.0, InterpolationType.SMOOTH)
    sok_rig.tracks["x"].set_keyframe(192, 430.0, InterpolationType.SMOOTH)
    sok_rig.tracks["x"].set_keyframe(224, 355.0, InterpolationType.SMOOTH)
    sok_rig.tracks["y"].set_keyframe(0, 465.0, InterpolationType.SMOOTH)
    sok_rig.tracks["y"].set_keyframe(210, 465.0, InterpolationType.STEP)
    sok_rig.tracks["y"].set_keyframe(220, 395.0, InterpolationType.SMOOTH)
    sok_rig.tracks["y"].set_keyframe(232, 465.0, InterpolationType.SMOOTH)

    leg_l = KeyframeTrack(f"{sok_rig.name}_thigh_l:angle", 182.0)
    leg_r = KeyframeTrack(f"{sok_rig.name}_thigh_r:angle", 178.0)
    for f, a in [(0, 182), (9, 152), (18, 208), (27, 155), (36, 182), (180, 165), (192, 182)]:
        leg_l.set_keyframe(f, float(a), InterpolationType.SMOOTH)
        leg_r.set_keyframe(f, float(360 - a), InterpolationType.SMOOTH)
    sok_rig.bone_tracks[leg_l.property_name] = leg_l
    sok_rig.bone_tracks[leg_r.property_name] = leg_r

    sok_arm = KeyframeTrack(f"{sok_rig.name}_uarm_f:angle", 142.0)
    for f, a in [(0, 142), (36, 55), (72, 125), (180, 75), (220, 25), (290, 60), (350, 120)]:
        sok_arm.set_keyframe(f, float(a), InterpolationType.SMOOTH)
    sok_rig.bone_tracks[sok_arm.property_name] = sok_arm

    sok_head = KeyframeTrack(f"{sok_rig.name}_head:angle", 0.0)
    for f, a in [(0, 0), (48, 8), (185, 14), (222, -24), (295, 8), (360, 0)]:
        sok_head.set_keyframe(f, float(a), InterpolationType.SMOOTH)
    sok_rig.bone_tracks[sok_head.property_name] = sok_head
    doc.layers.append(sok_rig)

    # 3. Aunt Savy (មីង សាវី)
    savy_rig, savy_mouth = _make_detailed_character(
        "មីង សាវី (Aunt Savy)", 930.0, 465.0, "#EC407A", "#4A148C", "#FFE0B2", "#242332", is_female=True, facing=-1
    )
    apply_expression_to_bone_layer(savy_rig, "Normal", 0)
    apply_expression_to_bone_layer(savy_rig, "Happy", 94)
    apply_expression_to_bone_layer(savy_rig, "Shocked", 214)
    apply_expression_to_bone_layer(savy_rig, "Laughing", 250)
    savy_arm = KeyframeTrack(f"{savy_rig.name}_uarm_f:angle", -142.0)
    for f, a in [(90, -142), (112, -55), (144, -115), (175, -60), (245, -45), (300, -110)]:
        savy_arm.set_keyframe(f, float(a), InterpolationType.SMOOTH)
    savy_rig.bone_tracks[savy_arm.property_name] = savy_arm

    savy_head = KeyframeTrack(f"{savy_rig.name}_head:angle", 0.0)
    for f, a in [(96, -8), (140, 8), (240, -14), (270, 8), (320, -6)]:
        savy_head.set_keyframe(f, float(a), InterpolationType.SMOOTH)
    savy_rig.bone_tracks[savy_head.property_name] = savy_head
    doc.layers.append(savy_rig)

    # 4. Glowing Jumping Fish (ត្រីកំប្លែង)
    fish = VectorLayer(name="ត្រីកំប្លែង (Jumping Fish)")
    fish.paths.extend([
        VectorPath(name="DorsalFin", points=[VectorPoint(Vec2(-10, -14)), VectorPoint(Vec2(4, -30)), VectorPoint(Vec2(18, -14))], closed=True, style=_st("#FF7043", "#BF360C")),
        make_ellipse_path(0, 0, 40, 19, _st("#FF8A65", "#BF360C", glow=True, glow_color="#FFCC80", glow_width=14.0, shadow=True), "FishBody"),
        VectorPath(
            name="FishTail",
            points=[VectorPoint(Vec2(34, 0)), VectorPoint(Vec2(58, -20)), VectorPoint(Vec2(58, 20))],
            closed=True,
            style=_st("#FF7043", "#BF360C"),
        ),
        make_ellipse_path(-19, -4, 6, 6, _st("#FFFFFF"), "FishEyeW"),
        make_ellipse_path(-20, -4, 3, 3, _st("#1A1A2E", stroke_on=False), "FishEyeP"),
        VectorPath(name="FishGill", points=[VectorPoint(Vec2(-8, -10)), VectorPoint(Vec2(-4, 0)), VectorPoint(Vec2(-8, 10))], closed=False, style=_st("#BF360C", fill_on=False, width=2.5)),
    ])
    fish.tracks["x"].set_keyframe(0, 650.0, InterpolationType.STEP)
    fish.tracks["y"].set_keyframe(0, 442.0, InterpolationType.STEP)
    fish.tracks["y"].set_keyframe(150, 442.0, InterpolationType.SMOOTH)
    fish.tracks["y"].set_keyframe(162, 420.0, InterpolationType.SMOOTH)
    fish.tracks["y"].set_keyframe(174, 442.0, InterpolationType.SMOOTH)
    fish.tracks["x"].set_keyframe(198, 650.0, InterpolationType.SMOOTH)
    fish.tracks["y"].set_keyframe(198, 442.0, InterpolationType.SMOOTH)
    fish.tracks["x"].set_keyframe(212, 490.0, InterpolationType.SMOOTH)
    fish.tracks["y"].set_keyframe(212, 165.0, InterpolationType.SMOOTH)
    fish.tracks["x"].set_keyframe(224, 355.0, InterpolationType.SMOOTH)
    fish.tracks["y"].set_keyframe(224, 290.0, InterpolationType.SMOOTH)
    fish.tracks["rotation"].set_keyframe(198, 0.0, InterpolationType.LINEAR)
    fish.tracks["rotation"].set_keyframe(224, -360.0, InterpolationType.SMOOTH)
    doc.layers.append(fish)

    # Camera pan/zoom for dramatic punchline
    doc.camera_tracks["zoom"].set_keyframe(0, 1.0, InterpolationType.SMOOTH)
    doc.camera_tracks["zoom"].set_keyframe(210, 1.15, InterpolationType.SMOOTH)
    doc.camera_tracks["zoom"].set_keyframe(340, 1.0, InterpolationType.SMOOTH)

    for sw, start_f, end_f in [(sok_mouth, 6, 84), (savy_mouth, 96, 178), (sok_mouth, 224, 280), (sok_mouth, 290, 360)]:
        rest_id, open_id = sw.children[0].id, sw.children[1].id
        for f in range(start_f, end_f, 6):
            sw.active_child_track.set_keyframe(f, open_id if (f // 6) % 2 == 0 else rest_id, InterpolationType.STEP)
        sw.active_child_track.set_keyframe(end_f, rest_id, InterpolationType.STEP)

    doc.subtitles = [
        (4, 88, "ពូ សុខ៖ សួស្តីមីង! ថ្ងៃនេះមានត្រីល្អៗលក់អត់?"),
        (94, 185, "មីង សាវី៖ ត្រីនេះស្រស់ណាស់ពូ! មួយម៉ឺនរៀល!"),
        (216, 285, "ពូ សុខ៖ អូយ! ត្រីលោតដាក់ក្បាលខ្ញុំហើយ!"),
        (292, 376, "ពូ សុខ៖ ត្រីស្រស់ពេក លោតមករកខ្ញុំមុន! ហាហា!"),
    ]
    return doc


def attach_khmer_comedy_tts(doc: Document, assets_dir: Path) -> Path:
    """Synthesize Khmer TTS voices for Uncle Sok & Aunt Savy and attach to doc."""
    from src.engine.audio import extract_wav_peaks, generate_auto_lipsync
    from src.engine.tts import merge_dialogue_wavs, synthesize_tts_to_wav

    audio_dir = assets_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    master_wav = audio_dir / "khmer_comedy_story_v2.wav"

    if not master_wav.exists():
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            c1 = synthesize_tts_to_wav("សួស្តីមីង! ថ្ងៃនេះមានត្រីល្អៗលក់អត់?", "km-KH-PisethNeural", tmp_dir / "c1.wav")
            c2 = synthesize_tts_to_wav("ត្រីនេះស្រស់ណាស់ពូ! មួយម៉ឺនរៀល!", "km-KH-SreymomNeural", tmp_dir / "c2.wav")
            c3 = synthesize_tts_to_wav("អូយ! ត្រីលោតដាក់ក្បាលខ្ញុំហើយ!", "km-KH-PisethNeural", tmp_dir / "c3.wav")
            c4 = synthesize_tts_to_wav("ត្រីស្រស់ពេក លោតមករកខ្ញុំមុន! ហាហា!", "km-KH-PisethNeural", tmp_dir / "c4.wav")
            merge_dialogue_wavs([(c1, 0.2), (c2, 3.9), (c3, 9.0), (c4, 12.2)], master_wav)

    peaks = extract_wav_peaks(master_wav, doc.fps)
    doc.audio_tracks = [
        AudioTrack(
            id="khmer_comedy_audio",
            name="ពូសុខទិញត្រី (Khmer TTS)",
            file_path=str(master_wav),
            start_frame=0,
            waveform_peaks=peaks,
        )
    ]

    for layer in doc.layers:
        if isinstance(layer, BoneLayer):
            for child in layer.children:
                if isinstance(child, SwitchLayer):
                    if "ពូ សុខ" in layer.name:
                        sok_peaks = [p if (i < 92 or i >= 214) else 0.0 for i, p in enumerate(peaks)]
                        generate_auto_lipsync(sok_peaks, child, threshold=0.08)
                    elif "មីង សាវី" in layer.name:
                        savy_peaks = [p if (92 <= i < 214) else 0.0 for i, p in enumerate(peaks)]
                        generate_auto_lipsync(savy_peaks, child, threshold=0.08)

    return master_wav
