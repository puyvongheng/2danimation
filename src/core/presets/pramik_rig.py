from __future__ import annotations

import json
import math
from pathlib import Path

from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone
from src.core.model.document import Document
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import BoneLayer, ImageLayer, SwitchLayer, VectorLayer
from src.core.model.shapes import make_rectangle_path
from src.core.model.types import InterpolationType, ShapeStyle


DEFAULT_PRAMIK_DIR = (
    Path(__file__).resolve().parent.parent.parent.parent / "assets" / "characters" / "Pramik_EPS"
)


def _bone_from_eps(
    bid: str,
    name: str,
    parent_id: str | None,
    p0: tuple[float, float],
    p1: tuple[float, float],
    parent_p0: tuple[float, float] | None,
    parent_world_angle: float,
    scale: float,
    parent_len_eps: float = 0.0,
) -> tuple[Bone, float, float]:
    """Create a Bone from EPS world endpoints (p0 -> p1) and return (Bone, world_angle, len_eps)."""
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    length_eps = math.hypot(dx, dy)
    world_angle = math.degrees(math.atan2(dy, dx))

    if parent_id is None or parent_p0 is None:
        pos = Vec2(p0[0] * scale, p0[1] * scale)
        local_angle = world_angle
    else:
        # Parent tip is at parent_p0 + parent_len_eps along parent_world_angle.
        # Bone transform translates by parent.length along +X in parent local space,
        # then adds bone.position before rotating by bone.angle.
        prad = math.radians(parent_world_angle)
        tip_x = parent_p0[0] + parent_len_eps * math.cos(prad)
        tip_y = parent_p0[1] + parent_len_eps * math.sin(prad)
        off_x = (p0[0] - tip_x) * scale
        off_y = (p0[1] - tip_y) * scale
        inv = math.radians(-parent_world_angle)
        lx = off_x * math.cos(inv) - off_y * math.sin(inv)
        ly = off_x * math.sin(inv) + off_y * math.cos(inv)
        pos = Vec2(lx, ly)
        local_angle = world_angle - parent_world_angle

    return (
        Bone(
            id=bid,
            name=name,
            parent_id=parent_id,
            position=pos,
            angle=local_angle,
            length=length_eps * scale,
        ),
        world_angle,
        length_eps,
    )


def _aligned_part(
    png_dir: Path,
    meta: dict[str, dict[str, float]],
    key: str,
    label: str,
    bound_bone_id: str | None,
    bone_root_eps: tuple[float, float],
    bone_world_angle: float,
    scale: float,
) -> ImageLayer:
    """Create an ImageLayer positioned so its EPS pixels align exactly in rest pose."""
    info = meta[key]
    lyr = ImageLayer(
        name=label,
        bound_bone_id=bound_bone_id,
        image_path=str(png_dir / f"{key}.png"),
        width=float(info["w"]),
        height=float(info["h"]),
    )
    dx = (info["x"] - bone_root_eps[0]) * scale
    dy = (info["y"] - bone_root_eps[1]) * scale
    inv = math.radians(-bone_world_angle)
    lyr.tracks["x"].default_value = dx * math.cos(inv) - dy * math.sin(inv)
    lyr.tracks["y"].default_value = dx * math.sin(inv) + dy * math.cos(inv)
    lyr.tracks["rotation"].default_value = -bone_world_angle
    lyr.tracks["scale_x"].default_value = scale
    lyr.tracks["scale_y"].default_value = scale
    return lyr


def create_pramik_rig(
    character_dir: Path | None = None,
    name: str = "ប្រមិក (Pramik)",
    x: float = 640.0,
    y: float = 360.0,
    scale: float = 0.22,
) -> BoneLayer:
    """Build the 15-bone animated rig for Pramik (ប្រមិក) from extracted EPS parts."""
    cdir = character_dir or DEFAULT_PRAMIK_DIR
    png_dir = cdir / "PNG"
    meta = json.loads((cdir / "parts_meta.json").read_text(encoding="utf-8"))

    # Shift EPS origin so (335, 920) is at local (0, 0) of the BoneLayer
    ox, oy = 335.0, 920.0

    def pt(ex: float, ey: float) -> tuple[float, float]:
        return (ex - ox, ey - oy)

    # Shift meta coordinates into the same centered EPS space
    shifted_meta = {
        k: {**v, "x": v["x"] - ox, "y": v["y"] - oy}
        for k, v in meta.items()
    }

    rig = BoneLayer(name=name)
    rig.tracks["x"].default_value = x
    rig.tracks["y"].default_value = y

    # Anatomical joint positions in EPS space
    hip_p0, hip_p1 = pt(335, 920), pt(335, 800)
    spine_p0, spine_p1 = pt(335, 800), pt(337, 345)
    neck_p0, neck_p1 = pt(337, 345), pt(337, 305)
    head_p0, head_p1 = pt(337, 305), pt(337, 45)

    uarm_l_p0, uarm_l_p1 = pt(585, 435), pt(625, 710)
    farm_l_p0, farm_l_p1 = pt(625, 710), pt(615, 975)
    hand_l_p0, hand_l_p1 = pt(615, 975), pt(595, 1095)

    uarm_r_p0, uarm_r_p1 = pt(95, 435), pt(48, 735)
    farm_r_p0, farm_r_p1 = pt(48, 735), pt(55, 1020)
    hand_r_p0, hand_r_p1 = pt(55, 1020), pt(75, 1155)

    thigh_l_p0, thigh_l_p1 = pt(425, 960), pt(445, 1380)
    shin_l_p0, shin_l_p1 = pt(445, 1380), pt(455, 1785)
    foot_l_p0, foot_l_p1 = pt(455, 1785), pt(465, 1905)

    thigh_r_p0, thigh_r_p1 = pt(225, 960), pt(205, 1380)
    shin_r_p0, shin_r_p1 = pt(205, 1380), pt(195, 1785)
    foot_r_p0, foot_r_p1 = pt(195, 1785), pt(190, 1905)

    b_hip, a_hip, l_hip = _bone_from_eps("pr_hip", "Hip", None, hip_p0, hip_p1, None, 0.0, scale)
    b_spine, a_spine, l_spine = _bone_from_eps("pr_spine", "Spine", "pr_hip", spine_p0, spine_p1, hip_p0, a_hip, scale, l_hip)
    b_neck, a_neck, l_neck = _bone_from_eps("pr_neck", "Neck", "pr_spine", neck_p0, neck_p1, spine_p0, a_spine, scale, l_spine)
    b_head, a_head, _ = _bone_from_eps("pr_head", "Head", "pr_neck", head_p0, head_p1, neck_p0, a_neck, scale, l_neck)

    b_uarm_l, a_uarm_l, l_uarm_l = _bone_from_eps("pr_uarm_l", "UpperArm_L", "pr_spine", uarm_l_p0, uarm_l_p1, spine_p0, a_spine, scale, l_spine)
    b_farm_l, a_farm_l, l_farm_l = _bone_from_eps("pr_farm_l", "Forearm_L", "pr_uarm_l", farm_l_p0, farm_l_p1, uarm_l_p0, a_uarm_l, scale, l_uarm_l)
    b_hand_l, a_hand_l, _ = _bone_from_eps("pr_hand_l", "Hand_L", "pr_farm_l", hand_l_p0, hand_l_p1, farm_l_p0, a_farm_l, scale, l_farm_l)

    b_uarm_r, a_uarm_r, l_uarm_r = _bone_from_eps("pr_uarm_r", "UpperArm_R", "pr_spine", uarm_r_p0, uarm_r_p1, spine_p0, a_spine, scale, l_spine)
    b_farm_r, a_farm_r, l_farm_r = _bone_from_eps("pr_farm_r", "Forearm_R", "pr_uarm_r", farm_r_p0, farm_r_p1, uarm_r_p0, a_uarm_r, scale, l_uarm_r)
    b_hand_r, a_hand_r, _ = _bone_from_eps("pr_hand_r", "Hand_R", "pr_farm_r", hand_r_p0, hand_r_p1, farm_r_p0, a_farm_r, scale, l_farm_r)

    b_thigh_l, a_thigh_l, l_thigh_l = _bone_from_eps("pr_thigh_l", "Thigh_L", "pr_hip", thigh_l_p0, thigh_l_p1, hip_p0, a_hip, scale, l_hip)
    b_shin_l, a_shin_l, l_shin_l = _bone_from_eps("pr_shin_l", "Shin_L", "pr_thigh_l", shin_l_p0, shin_l_p1, thigh_l_p0, a_thigh_l, scale, l_thigh_l)
    b_foot_l, a_foot_l, _ = _bone_from_eps("pr_foot_l", "Foot_L", "pr_shin_l", foot_l_p0, foot_l_p1, shin_l_p0, a_shin_l, scale, l_shin_l)
    b_target_l = Bone(id="pr_target_l", name="Target_L", parent_id=None, position=Vec2(shin_l_p1[0] * scale, shin_l_p1[1] * scale), angle=0.0, length=34.0, strength=0.0, color="#22D3EE")
    b_shin_l.target_bone_id = "pr_target_l"
    b_shin_l.ik_bend_dir = 1
    b_foot_l.independent_angle = True
    b_foot_l.angle = a_foot_l

    b_thigh_r, a_thigh_r, l_thigh_r = _bone_from_eps("pr_thigh_r", "Thigh_R", "pr_hip", thigh_r_p0, thigh_r_p1, hip_p0, a_hip, scale, l_hip)
    b_shin_r, a_shin_r, l_shin_r = _bone_from_eps("pr_shin_r", "Shin_R", "pr_thigh_r", shin_r_p0, shin_r_p1, thigh_r_p0, a_thigh_r, scale, l_thigh_r)
    b_foot_r, a_foot_r, _ = _bone_from_eps("pr_foot_r", "Foot_R", "pr_shin_r", foot_r_p0, foot_r_p1, shin_r_p0, a_shin_r, scale, l_shin_r)
    b_target_r = Bone(id="pr_target_r", name="Target_R", parent_id=None, position=Vec2(shin_r_p1[0] * scale, shin_r_p1[1] * scale), angle=0.0, length=34.0, strength=0.0, color="#22D3EE")
    b_shin_r.target_bone_id = "pr_target_r"
    b_shin_r.ik_bend_dir = 1
    b_foot_r.independent_angle = True
    b_foot_r.angle = a_foot_r

    rig.bones = [
        b_hip, b_spine, b_neck, b_head,
        b_uarm_l, b_farm_l, b_hand_l,
        b_uarm_r, b_farm_r, b_hand_r,
        b_thigh_l, b_shin_l, b_foot_l, b_target_l,
        b_thigh_r, b_shin_r, b_foot_r, b_target_r,
    ]

    # Eyes Switch (Open / Blink)
    eyes_open = _aligned_part(png_dir, shifted_meta, "eyes_open", "Eyes Open", None, head_p0, a_head, scale)
    eyes_closed = _aligned_part(png_dir, shifted_meta, "eyes_closed", "Eyes Closed", None, head_p0, a_head, scale)
    eyes_switch = SwitchLayer(name="Eyes Switch", bound_bone_id="pr_head")
    eyes_switch.children = [eyes_open, eyes_closed]
    eyes_switch.active_child_track.default_value = eyes_open.id
    eyes_switch.active_child_track.set_keyframe(0, eyes_open.id, InterpolationType.STEP)
    eyes_switch.active_child_track.set_keyframe(36, eyes_closed.id, InterpolationType.STEP)
    eyes_switch.active_child_track.set_keyframe(40, eyes_open.id, InterpolationType.STEP)

    # Mouth Switch (Lip-Sync ready)
    m_rest = _aligned_part(png_dir, shifted_meta, "mouth_rest", "Rest", None, head_p0, a_head, scale)
    m_open = _aligned_part(png_dir, shifted_meta, "mouth_open", "Open (Ah)", None, head_p0, a_head, scale)
    m_smile = _aligned_part(png_dir, shifted_meta, "mouth_smile", "Smile", None, head_p0, a_head, scale)
    m_ee = _aligned_part(png_dir, shifted_meta, "mouth_ee", "Ee", None, head_p0, a_head, scale)
    m_oo = _aligned_part(png_dir, shifted_meta, "mouth_oo", "Oo", None, head_p0, a_head, scale)
    mouth_switch = SwitchLayer(name="Mouth Switch", bound_bone_id="pr_head")
    mouth_switch.children = [m_rest, m_open, m_smile, m_ee, m_oo]
    mouth_switch.active_child_track.default_value = m_rest.id
    mouth_switch.active_child_track.set_keyframe(0, m_rest.id, InterpolationType.STEP)

    rig.children = [
        _aligned_part(png_dir, shifted_meta, "foot_r", "Foot_R", "pr_foot_r", foot_r_p0, a_foot_r, scale),
        _aligned_part(png_dir, shifted_meta, "foot_l", "Foot_L", "pr_foot_l", foot_l_p0, a_foot_l, scale),
        _aligned_part(png_dir, shifted_meta, "shin_r", "Shin_R", "pr_shin_r", shin_r_p0, a_shin_r, scale),
        _aligned_part(png_dir, shifted_meta, "shin_l", "Shin_L", "pr_shin_l", shin_l_p0, a_shin_l, scale),
        _aligned_part(png_dir, shifted_meta, "thigh_r", "Thigh_R", "pr_thigh_r", thigh_r_p0, a_thigh_r, scale),
        _aligned_part(png_dir, shifted_meta, "thigh_l", "Thigh_L", "pr_thigh_l", thigh_l_p0, a_thigh_l, scale),
        _aligned_part(png_dir, shifted_meta, "torso", "Torso", "pr_spine", spine_p0, a_spine, scale),
        _aligned_part(png_dir, shifted_meta, "uarm_r", "UpperArm_R", "pr_uarm_r", uarm_r_p0, a_uarm_r, scale),
        _aligned_part(png_dir, shifted_meta, "farm_r", "Forearm_R", "pr_farm_r", farm_r_p0, a_farm_r, scale),
        _aligned_part(png_dir, shifted_meta, "hand_r", "Hand_R", "pr_hand_r", hand_r_p0, a_hand_r, scale),
        _aligned_part(png_dir, shifted_meta, "uarm_l", "UpperArm_L", "pr_uarm_l", uarm_l_p0, a_uarm_l, scale),
        _aligned_part(png_dir, shifted_meta, "farm_l", "Forearm_L", "pr_farm_l", farm_l_p0, a_farm_l, scale),
        _aligned_part(png_dir, shifted_meta, "hand_l", "Hand_L", "pr_hand_l", hand_l_p0, a_hand_l, scale),
        _aligned_part(png_dir, shifted_meta, "neck", "Neck", "pr_neck", neck_p0, a_neck, scale),
        _aligned_part(png_dir, shifted_meta, "head_base", "Head Base", "pr_head", head_p0, a_head, scale),
        eyes_switch,
        mouth_switch,
    ]
    return rig


def create_pramik_demo_document(character_dir: Path | None = None) -> Document:
    """Create a ready-to-animate demo document featuring Pramik (ប្រមិក)."""
    doc = Document(
        name="ប្រមិក (Pramik) - Character Rig",
        width=1280,
        height=720,
        fps=24,
        total_frames=96,
        background_color="#D7F0FF",
    )
    bg = VectorLayer(
        name="Ground",
        paths=[
            make_rectangle_path(
                0,
                540,
                1280,
                180,
                ShapeStyle(fill_color="#8BC34A", stroke_enabled=False),
                "Grass",
            ),
        ],
    )
    pramik = create_pramik_rig(character_dir, x=640.0, y=350.0, scale=0.22)

    # Gentle wave & head nod animation
    for b in pramik.bones:
        if b.id == "pr_uarm_l":
            tr = KeyframeTrack("pr_uarm_l:angle", b.angle)
            tr.set_keyframe(0, b.angle, InterpolationType.SMOOTH)
            tr.set_keyframe(18, b.angle - 35.0, InterpolationType.SMOOTH)
            tr.set_keyframe(42, b.angle - 35.0, InterpolationType.SMOOTH)
            tr.set_keyframe(60, b.angle, InterpolationType.SMOOTH)
            pramik.bone_tracks["pr_uarm_l:angle"] = tr
        elif b.id == "pr_farm_l":
            tr = KeyframeTrack("pr_farm_l:angle", b.angle)
            tr.set_keyframe(0, b.angle, InterpolationType.SMOOTH)
            tr.set_keyframe(18, b.angle - 75.0, InterpolationType.SMOOTH)
            tr.set_keyframe(28, b.angle - 95.0, InterpolationType.SMOOTH)
            tr.set_keyframe(36, b.angle - 65.0, InterpolationType.SMOOTH)
            tr.set_keyframe(44, b.angle - 90.0, InterpolationType.SMOOTH)
            tr.set_keyframe(60, b.angle, InterpolationType.SMOOTH)
            pramik.bone_tracks["pr_farm_l:angle"] = tr
        elif b.id == "pr_head":
            tr = KeyframeTrack("pr_head:angle", b.angle)
            tr.set_keyframe(0, b.angle, InterpolationType.SMOOTH)
            tr.set_keyframe(24, b.angle + 6.0, InterpolationType.SMOOTH)
            tr.set_keyframe(48, b.angle - 4.0, InterpolationType.SMOOTH)
            tr.set_keyframe(72, b.angle, InterpolationType.SMOOTH)
            pramik.bone_tracks["pr_head:angle"] = tr

    doc.layers = [bg, pramik]
    return doc
