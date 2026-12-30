from __future__ import annotations

from src.core.math.vec2 import Vec2
from src.core.model.layers import BoneLayer, SwitchLayer, VectorLayer
from src.core.model.shapes import VectorPath, VectorPoint, make_ellipse_path, make_rectangle_path
from src.core.model.types import InterpolationType, ShapeStyle

EXPRESSION_LIBRARY: list[tuple[str, str]] = [
    ("Normal", "Normal (ធម្មតា)"),
    ("Happy", "Happy (សប្បាយ)"),
    ("Laughing", "Laughing (សើចខ្លាំង)"),
    ("Scared", "Scared / Horror (ភ័យរន្ធត់)"),
    ("Shocked", "Shocked (ភ្ញាក់ផ្អើល)"),
    ("Angry", "Angry (ខឹង)"),
    ("Crying", "Sad / Crying (យំ)"),
    ("Confused", "Confused ? (ឆ្ងល់)"),
    ("Idea", "Idea Bulb (មានគំនិត)"),
    ("Hungry", "Hungry (ឃ្លាន)"),
    ("Sleepy", "Sleepy (ងងុយគេង)"),
    ("EvilSmile", "Evil Smile (ញញឹមពិសពុល)"),
]


def _st(fill: str, outline: str = "#1A1A2E", w: float = 2.5, fill_on: bool = True, stroke_on: bool = True, glow: bool = False, glow_col: str = "#FFF59D") -> ShapeStyle:
    return ShapeStyle(
        fill_color=fill,
        fill_enabled=fill_on,
        stroke_color=outline,
        stroke_width=w,
        stroke_enabled=stroke_on,
        glow_enabled=glow,
        glow_color=glow_col,
        glow_width=14.0,
    )


def build_expression_switch(head_bone_id: str) -> SwitchLayer:
    """Build a SwitchLayer with 12 cartoon facial expressions & face VFX."""
    sw = SwitchLayer(name="Expression Switch", bound_bone_id=head_bone_id)

    # 1. Normal
    l_norm = VectorLayer(name="Normal", paths=[
        make_ellipse_path(56, -16, 10, 11, _st("#FFFFFF")),
        make_ellipse_path(56, 16, 10, 11, _st("#FFFFFF")),
        make_ellipse_path(56, -15, 5, 5, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(56, 17, 5, 5, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(59, -13, 2, 2, _st("#FFFFFF", stroke_on=False)),
        make_ellipse_path(59, 19, 2, 2, _st("#FFFFFF", stroke_on=False)),
    ])

    # 2. Happy (^ ^ eyes + blush)
    l_happy = VectorLayer(name="Happy", paths=[
        VectorPath(name="EyeL", points=[VectorPoint(Vec2(52, -25)), VectorPoint(Vec2(62, -16)), VectorPoint(Vec2(52, -7))], closed=False, style=_st("#1A1A2E", fill_on=False, w=3.5)),
        VectorPath(name="EyeR", points=[VectorPoint(Vec2(52, 7)), VectorPoint(Vec2(62, 16)), VectorPoint(Vec2(52, 25))], closed=False, style=_st("#1A1A2E", fill_on=False, w=3.5)),
        make_ellipse_path(40, -28, 8, 6, _st("#FF8A80", stroke_on=False)),
        make_ellipse_path(40, 28, 8, 6, _st("#FF8A80", stroke_on=False)),
    ])

    # 3. Laughing (> < eyes + sparkles)
    l_laugh = VectorLayer(name="Laughing", paths=[
        VectorPath(name="EyeL", points=[VectorPoint(Vec2(50, -24)), VectorPoint(Vec2(60, -14)), VectorPoint(Vec2(50, -6))], closed=False, style=_st("#1A1A2E", fill_on=False, w=3.5)),
        VectorPath(name="EyeR", points=[VectorPoint(Vec2(50, 6)), VectorPoint(Vec2(60, 14)), VectorPoint(Vec2(50, 24))], closed=False, style=_st("#1A1A2E", fill_on=False, w=3.5)),
        make_ellipse_path(95, -42, 6, 6, _st("#FFD54F", "#FF8F00", glow=True)),
        make_ellipse_path(95, 42, 6, 6, _st("#FFD54F", "#FF8F00", glow=True)),
    ])

    # 4. Scared / Horror (huge eyes, tiny pupils, blue gloom, sweat drop)
    l_scared = VectorLayer(name="Scared", paths=[
        make_ellipse_path(86, 0, 22, 42, _st("#5C6BC0", stroke_on=False)),  # Horror gloom
        make_ellipse_path(58, -17, 15, 15, _st("#FFFFFF")),
        make_ellipse_path(58, 17, 15, 15, _st("#FFFFFF")),
        make_ellipse_path(58, -17, 3, 3, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(58, 17, 3, 3, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(78, 38, 5, 9, _st("#4FC3F7", "#0288D1", glow=True, glow_col="#81D4FA")),  # Sweat drop
    ])

    # 5. Shocked (wide eyes + impact lines)
    l_shock = VectorLayer(name="Shocked", paths=[
        make_ellipse_path(58, -17, 16, 16, _st("#FFFFFF")),
        make_ellipse_path(58, 17, 16, 16, _st("#FFFFFF")),
        make_ellipse_path(58, -17, 3.5, 3.5, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(58, 17, 3.5, 3.5, _st("#1A1A2E", stroke_on=False)),
        make_rectangle_path(112, -3, 18, 6, _st("#FF5252", stroke_on=False)),
        make_rectangle_path(106, -34, 14, 5, _st("#FF5252", stroke_on=False)),
        make_rectangle_path(106, 29, 14, 5, _st("#FF5252", stroke_on=False)),
    ])

    # 6. Angry (slanted brows + red eyes + angry vein symbol)
    l_angry = VectorLayer(name="Angry", paths=[
        make_ellipse_path(56, -16, 11, 11, _st("#FF5151", glow=True, glow_col="#FF8A80")),
        make_ellipse_path(56, 16, 11, 11, _st("#FF5151", glow=True, glow_col="#FF8A80")),
        make_ellipse_path(56, -16, 4, 4, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(56, 16, 4, 4, _st("#1A1A2E", stroke_on=False)),
        VectorPath(name="BrowL", points=[VectorPoint(Vec2(76, -28)), VectorPoint(Vec2(66, -6))], closed=False, style=_st("#1A1A2E", fill_on=False, w=4.5)),
        VectorPath(name="BrowR", points=[VectorPoint(Vec2(76, 28)), VectorPoint(Vec2(66, 6))], closed=False, style=_st("#1A1A2E", fill_on=False, w=4.5)),
        # Angry # symbol
        make_rectangle_path(86, 30, 12, 3, _st("#FF1744", stroke_on=False)),
        make_rectangle_path(82, 35, 3, 12, _st("#FF1744", stroke_on=False)),
    ])

    # 7. Sad / Crying (streaming blue tears)
    l_cry = VectorLayer(name="Crying", paths=[
        make_rectangle_path(52, -24, 5, 16, _st("#1A1A2E", stroke_on=False)),
        make_rectangle_path(52, 8, 5, 16, _st("#1A1A2E", stroke_on=False)),
        make_rectangle_path(24, -22, 28, 8, _st("#4FC3F7", stroke_on=False)),  # Tear stream L
        make_rectangle_path(24, 14, 28, 8, _st("#4FC3F7", stroke_on=False)),   # Tear stream R
    ])

    # 8. Confused (? symbol)
    l_confused = VectorLayer(name="Confused", paths=[
        make_ellipse_path(56, -16, 11, 11, _st("#FFFFFF")),
        make_ellipse_path(56, 16, 7, 7, _st("#FFFFFF")),
        make_ellipse_path(56, -16, 4, 4, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(56, 16, 3, 3, _st("#1A1A2E", stroke_on=False)),
        # ? Mark above head
        make_ellipse_path(125, 0, 10, 10, _st("#FFD54F", "#E65100", glow=True)),
        make_ellipse_path(108, 0, 4, 4, _st("#FFD54F", "#E65100")),
    ])

    # 9. Idea Bulb
    l_idea = VectorLayer(name="Idea", paths=[
        make_ellipse_path(58, -16, 11, 11, _st("#FFFFFF")),
        make_ellipse_path(58, 16, 11, 11, _st("#FFFFFF")),
        make_ellipse_path(58, -16, 5, 5, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(58, 16, 5, 5, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(132, 0, 14, 14, _st("#FFEE58", "#F57F17", glow=True, glow_col="#FFF59D")),  # Glowing Idea Bulb
    ])

    # 10. Hungry (starry eyes)
    l_hungry = VectorLayer(name="Hungry", paths=[
        make_ellipse_path(56, -16, 12, 12, _st("#FFF59D", "#F57F17", glow=True)),
        make_ellipse_path(56, 16, 12, 12, _st("#FFF59D", "#F57F17", glow=True)),
        make_ellipse_path(16, 18, 5, 8, _st("#81D4FA", stroke_on=False)),  # Drool
    ])

    # 11. Sleepy
    l_sleepy = VectorLayer(name="Sleepy", paths=[
        make_rectangle_path(54, -24, 3, 16, _st("#1A1A2E", stroke_on=False)),
        make_rectangle_path(54, 8, 3, 16, _st("#1A1A2E", stroke_on=False)),
        make_ellipse_path(115, 32, 8, 8, _st("#B3E5FC", "#0288D1")),
    ])

    # 12. Evil Smile
    l_evil = VectorLayer(name="EvilSmile", paths=[
        make_ellipse_path(56, -16, 10, 7, _st("#FF5151", glow=True, glow_col="#FF5151")),
        make_ellipse_path(56, 16, 10, 7, _st("#FF5151", glow=True, glow_col="#FF5151")),
        VectorPath(name="BrowL", points=[VectorPoint(Vec2(72, -26)), VectorPoint(Vec2(64, -6))], closed=False, style=_st("#1A1A2E", fill_on=False, w=4.0)),
        VectorPath(name="BrowR", points=[VectorPoint(Vec2(72, 26)), VectorPoint(Vec2(64, 6))], closed=False, style=_st("#1A1A2E", fill_on=False, w=4.0)),
    ])

    sw.children = [
        l_norm, l_happy, l_laugh, l_scared, l_shock, l_angry,
        l_cry, l_confused, l_idea, l_hungry, l_sleepy, l_evil,
    ]
    sw.active_child_track.default_value = l_norm.id
    return sw


def _find_expression_switch(children: list) -> SwitchLayer | None:
    """Recursively locate an existing Expression Switch under a BoneLayer (stopping at nested BoneLayers)."""
    for ch in children:
        if isinstance(ch, SwitchLayer) and "expression" in ch.name.lower():
            return ch
        if isinstance(ch, BoneLayer):
            continue
        sub = getattr(ch, "children", None)
        if sub:
            hit = _find_expression_switch(sub)
            if hit is not None:
                return hit
    return None


def apply_expression_to_bone_layer(
    bone_layer: BoneLayer,
    expression_name: str,
    frame: int,
) -> bool:
    """Keyframe an expression on the character's Expression Switch (creating it if missing)."""
    import re

    sw = _find_expression_switch(bone_layer.children)
    if sw is None:
        head_re = re.compile(r"\b(head|face|skull)\b", re.IGNORECASE)
        head_bone = next((b for b in bone_layer.bones if head_re.search(b.name)), None)
        if head_bone is None:
            return False
        sw = build_expression_switch(head_bone.id)
        # Insert right after Head layer
        insert_idx = len(bone_layer.children)
        for i, c in enumerate(bone_layer.children):
            if head_re.search(c.name):
                insert_idx = i + 1
                break
        bone_layer.children.insert(insert_idx, sw)

    target = next((c for c in sw.children if c.name.lower() == expression_name.lower()), None)
    if target is None:
        return False
    sw.active_child_track.set_keyframe(frame, target.id, InterpolationType.STEP)
    return True
