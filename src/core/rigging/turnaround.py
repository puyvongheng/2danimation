from __future__ import annotations

import re

from src.core.math.vec2 import Vec2
from src.core.model.layers import BoneLayer, SwitchLayer, VectorLayer
from src.core.model.shapes import VectorPath, VectorPoint, make_ellipse_path, make_rectangle_path
from src.core.model.types import InterpolationType, ShapeStyle

TURNAROUND_VIEWS: list[tuple[str, str]] = [
    ("Front_0", "1/4 Front"),
    ("ThreeQuarter_45", "2/4 3/4"),
    ("Side_90", "3/4 Side"),
    ("Back_180", "4/4 Back"),
]


def _st(fill: str, outline: str = "#39302C", w: float = 3.0, fill_on: bool = True, stroke_on: bool = True) -> ShapeStyle:
    return ShapeStyle(
        fill_color=fill,
        fill_enabled=fill_on,
        stroke_color=outline,
        stroke_width=w,
        stroke_enabled=stroke_on,
    )


def _detect_char_colors(bone_layer: BoneLayer) -> tuple[str, str]:
    n = bone_layer.name
    if "ខ្មោច" in n or "Ghost" in n:
        return ("#D7E5EE", "#242332")
    if "អាធាត់" in n:
        return ("#F6C998", "#29262B")
    if "សាវី" in n or "Savy" in n:
        return ("#FFE0B2", "#242332")
    if "សុខ" in n or "Sok" in n:
        return ("#FFCC80", "#25242A")
    return ("#F4C08B", "#25242A")


def build_head_turnaround_switch(
    head_bone_id: str,
    skin: str = "#F4C08B",
    hair: str = "#25242A",
    include_static_mouth: bool = True,
) -> SwitchLayer:
    """Create a 4-angle Head SwitchLayer (1/4 Front, 2/4 3/4, 3/4 Side, 4/4 Back) bound to one Head bone."""
    sw = SwitchLayer(name="Head View Switch", bound_bone_id=head_bone_id)

    front_paths = [
        make_ellipse_path(52, -52, 9, 12, _st(skin)),
        make_ellipse_path(52, 52, 9, 12, _st(skin)),
        make_ellipse_path(55, 0, 54, 52, _st(skin)),
        make_ellipse_path(92, 0, 22, 46, _st(hair)),
        make_ellipse_path(56, -16, 9, 10, _st("#FFFFFF")),
        make_ellipse_path(56, 16, 9, 10, _st("#FFFFFF")),
        make_ellipse_path(56, -15, 4, 4, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(56, 17, 4, 4, _st("#1A1A2E", stroke_on=False)),
    ]
    if include_static_mouth:
        front_paths.append(make_ellipse_path(24, 0, 8, 5, _st("#C62828")))
    v_front = VectorLayer(name="Front_0", paths=front_paths)

    q34_paths = [
        make_ellipse_path(52, -46, 9, 12, _st(skin)),
        make_ellipse_path(55, 0, 52, 48, _st(skin)),
        make_ellipse_path(92, -6, 22, 44, _st(hair)),
        make_ellipse_path(56, -8, 9, 10, _st("#FFFFFF")),
        make_ellipse_path(56, 20, 8, 10, _st("#FFFFFF")),
        make_ellipse_path(56, -6, 4, 4, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(56, 22, 4, 4, _st("#1A1A2E", stroke_on=False)),
        VectorPath(name="Nose34", points=[VectorPoint(Vec2(48, 8)), VectorPoint(Vec2(42, 18)), VectorPoint(Vec2(38, 10))], closed=False, style=_st("#C68642", fill_on=False)),
    ]
    if include_static_mouth:
        q34_paths.append(make_ellipse_path(24, 8, 7, 5, _st("#C62828")))
    v_34 = VectorLayer(name="ThreeQuarter_45", paths=q34_paths)

    side_paths = [
        make_ellipse_path(55, 0, 50, 44, _st(skin)),
        make_ellipse_path(52, -10, 9, 12, _st(skin)),
        make_ellipse_path(86, -12, 24, 40, _st(hair)),
        make_ellipse_path(56, 20, 7, 9, _st("#FFFFFF")),
        make_ellipse_path(56, 22, 3.5, 4, _st("#1A1A2E", stroke_on=False)),
        VectorPath(name="NoseProfile", points=[VectorPoint(Vec2(54, 38)), VectorPoint(Vec2(44, 50)), VectorPoint(Vec2(36, 40))], closed=False, style=_st(skin)),
    ]
    if include_static_mouth:
        side_paths.append(make_ellipse_path(24, 24, 6, 4, _st("#C62828")))
    v_side = VectorLayer(name="Side_90", paths=side_paths)

    v_back = VectorLayer(name="Back_180", paths=[
        make_ellipse_path(52, -52, 9, 12, _st(skin)),
        make_ellipse_path(52, 52, 9, 12, _st(skin)),
        make_ellipse_path(55, 0, 54, 52, _st(hair)),
        make_rectangle_path(8, -22, 18, 44, _st(skin)),
    ])

    sw.children = [v_front, v_34, v_side, v_back]
    sw.active_child_track.default_value = v_front.id
    return sw


def apply_turnaround_view(bone_layer: BoneLayer, view_name: str, frame: int) -> bool:
    """Switch any BoneLayer character between 1/4 Front, 2/4 3/4, 3/4 Side, 4/4 Back."""
    mouth_layers = [c for c in bone_layer.children if isinstance(c, SwitchLayer) and "mouth" in c.name.lower()]
    sw = next(
        (c for c in bone_layer.children if isinstance(c, SwitchLayer) and "Head View" in c.name),
        None,
    )
    _head_bone_re = re.compile(r"\b(head|face|skull)\b", re.I)
    if sw is None:
        head_bone = next((b for b in bone_layer.bones if _head_bone_re.search(b.name)), None)
        if head_bone is None:
            return False
        skin, hair = _detect_char_colors(bone_layer)
        sw = build_head_turnaround_switch(
            head_bone.id,
            skin=skin,
            hair=hair,
            include_static_mouth=not bool(mouth_layers),
        )
        # Insert before mouth layers so animated lip-sync mouth renders on top of the head
        insert_idx = len(bone_layer.children)
        if mouth_layers:
            insert_idx = min(bone_layer.children.index(m) for m in mouth_layers)
        bone_layer.children.insert(insert_idx, sw)
    elif mouth_layers:
        # Ensure Head View Switch sits behind mouth_layers so lip-sync mouth is visible
        sw_idx = bone_layer.children.index(sw)
        min_mouth_idx = min(bone_layer.children.index(m) for m in mouth_layers)
        if sw_idx > min_mouth_idx:
            bone_layer.children.pop(sw_idx)
            bone_layer.children.insert(min_mouth_idx, sw)

    sw.visible = True
    head_bone = next((b for b in bone_layer.bones if _head_bone_re.search(b.name)), None)
    head_bid = head_bone.id if head_bone else sw.bound_bone_id
    _head_tok_re = re.compile(r"\b(head|expression|face|hair|ears?|eyes?|nose)\b", re.I)
    for c in bone_layer.children:
        if c is sw or c in mouth_layers:
            continue
        if (
            c.bound_bone_id == head_bid
            or bool(_head_tok_re.search(c.name))
        ):
            c.visible = False

    # Keep animated Mouth SwitchLayer visible and aligned to the selected head angle
    mouth_offsets = {
        "Front_0": (0.0, 0.0, 1.0, 1.0),
        "ThreeQuarter_45": (3.0, 8.0, 0.9, 1.0),
        "Side_90": (3.0, 22.0, 0.75, 1.0),
        "Back_180": (0.0, 0.0, 1.0, 0.0),
    }
    mx, my, m_sy, m_op = mouth_offsets.get(view_name, (0.0, 0.0, 1.0, 1.0))
    for m in mouth_layers:
        m.visible = True
        m.tracks["x"].set_keyframe(frame, mx, InterpolationType.STEP)
        m.tracks["y"].set_keyframe(frame, my, InterpolationType.STEP)
        m.tracks["scale_y"].set_keyframe(frame, m_sy, InterpolationType.STEP)
        m.tracks["opacity"].set_keyframe(frame, m_op, InterpolationType.STEP)

    target = next((c for c in sw.children if c.name == view_name), None)
    if target is None:
        return False
    sw.active_child_track.set_keyframe(frame, target.id, InterpolationType.STEP)
    return True
