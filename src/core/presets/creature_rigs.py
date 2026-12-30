"""Built-in fully-rigged cartoon characters (Animals, Fantasy, Robots, Kids) with exact bone-to-art alignment.

Pure Python (zero PySide6 imports) — safe for headless core tests and serialization.
"""
from __future__ import annotations

import math

from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone
from src.core.model.layers import BoneLayer, VectorLayer
from src.core.model.shapes import (
    VectorPath,
    VectorPoint,
    make_ellipse_path,
    make_rectangle_path,
)
from src.core.model.types import ShapeStyle


def _st(
    fill: str,
    stroke: str = "#1E293B",
    sw: float = 3.0,
    stroke_on: bool = True,
    fill_on: bool = True,
    grad2: str = "",
    grad_ang: float = 90.0,
) -> ShapeStyle:
    return ShapeStyle(
        fill_color=fill,
        fill_enabled=fill_on,
        stroke_color=stroke,
        stroke_width=sw,
        stroke_enabled=stroke_on,
        gradient_enabled=bool(grad2),
        gradient_color2=grad2 or fill,
        gradient_angle=grad_ang,
    )


def _poly(pts: list[tuple[float, float]], style: ShapeStyle, name: str = "Poly") -> VectorPath:
    return VectorPath(
        name=name,
        closed=True,
        style=style,
        points=[VectorPoint(Vec2(float(x), float(y))) for x, y in pts],
    )


class _RigBuilder:
    """Places bones by exact character-space (origin -> tip) coordinates, converting automatically to parent-tip local frame."""

    def __init__(self, name: str, x: float, y: float) -> None:
        self.name = name
        self.x = float(x)
        self.y = float(y)
        self.bones: list[Bone] = []
        self.parts: list[VectorLayer] = []
        # bone.id -> (origin_vec, tip_vec, world_angle_deg)
        self._world: dict[str, tuple[Vec2, Vec2, float]] = {}

    def add_bone(
        self,
        name: str,
        parent: Bone | None,
        origin: tuple[float, float],
        tip: tuple[float, float],
        color: str = "#F59E0B",
    ) -> Bone:
        ox, oy = float(origin[0]), float(origin[1])
        tx, ty = float(tip[0]), float(tip[1])
        dx, dy = tx - ox, ty - oy
        length = max(6.0, math.hypot(dx, dy))
        w_ang = math.degrees(math.atan2(dy, dx))

        if parent is None:
            local_pos = Vec2(ox, oy)
            local_ang = w_ang
            parent_id = None
        else:
            _po, p_tip, p_ang = self._world[parent.id]
            rel_x = ox - p_tip.x
            rel_y = oy - p_tip.y
            rad = math.radians(-p_ang)
            ca, sa = math.cos(rad), math.sin(rad)
            local_pos = Vec2(rel_x * ca - rel_y * sa, rel_x * sa + rel_y * ca)
            local_ang = ((w_ang - p_ang + 180.0) % 360.0) - 180.0
            parent_id = parent.id

        bone = Bone(
            name=name,
            parent_id=parent_id,
            position=local_pos,
            angle=local_ang,
            length=length,
            color=color,
        )
        self.bones.append(bone)
        self._world[bone.id] = (Vec2(ox, oy), Vec2(tx, ty), w_ang)
        return bone

    def add_part(self, name: str, bone: Bone, paths: list[VectorPath]) -> VectorLayer:
        """Bind paths defined in character-space into the bone's local coordinate frame."""
        b_orig, _b_tip, b_ang = self._world[bone.id]
        rad = math.radians(-b_ang)
        ca, sa = math.cos(rad), math.sin(rad)

        def _to_local(v: Vec2) -> Vec2:
            rx = v.x - b_orig.x
            ry = v.y - b_orig.y
            return Vec2(rx * ca - ry * sa, rx * sa + ry * ca)

        for path in paths:
            for pt in path.points:
                pt.pos = _to_local(pt.pos)
                if pt.handle_in is not None:
                    pt.handle_in = _to_local(pt.handle_in)
                if pt.handle_out is not None:
                    pt.handle_out = _to_local(pt.handle_out)
            for sub in path.subpaths:
                for pt in sub:
                    pt.pos = _to_local(pt.pos)
                    if pt.handle_in is not None:
                        pt.handle_in = _to_local(pt.handle_in)
                    if pt.handle_out is not None:
                        pt.handle_out = _to_local(pt.handle_out)

        vl = VectorLayer(name=name, bound_bone_id=bone.id, paths=paths)
        self.parts.append(vl)
        return vl

    def add_target(
        self,
        name: str,
        shin_bone: Bone,
        foot_bone: Bone | None = None,
        bend_dir: int = 1,
        length: float = 28.0,
    ) -> Bone:
        """Create an unparented Moho-style Foot Target Bone at shin_bone's ankle tip."""
        _so, shin_tip, _sa = self._world[shin_bone.id]
        tgt = Bone(
            name=name,
            parent_id=None,
            position=Vec2(shin_tip.x, shin_tip.y),
            angle=0.0,
            length=float(length),
            strength=0.0,
            color="#22D3EE",
        )
        self.bones.append(tgt)
        self._world[tgt.id] = (Vec2(shin_tip.x, shin_tip.y), Vec2(shin_tip.x + length, shin_tip.y), 0.0)
        shin_bone.target_bone_id = tgt.id
        shin_bone.ik_bend_dir = int(bend_dir)
        if foot_bone is not None and foot_bone.id in self._world:
            _fo, _ft, f_ang = self._world[foot_bone.id]
            foot_bone.independent_angle = True
            foot_bone.angle = f_ang
        return tgt

    def build(self) -> BoneLayer:
        rig = BoneLayer(name=self.name, bones=self.bones, children=self.parts)
        rig.tracks["x"].default_value = self.x
        rig.tracks["y"].default_value = self.y
        return rig


# ---------------------------------------------------------------------------
# 1. DOG (ឆ្កែ) — Full 13-bone quadruped rig, every bone aligned inside body
# ---------------------------------------------------------------------------
def build_rig_dog(x: float = 640.0, y: float = 440.0) -> BoneLayer:
    rb = _RigBuilder("🐶 ឆ្កែ (Dog Rig)", x, y)

    b_root = rb.add_bone("Root", None, (-18, 0), (26, 0), "#F59E0B")
    b_spine = rb.add_bone("Spine", b_root, (26, 0), (74, -6), "#F59E0B")
    b_neck = rb.add_bone("Neck", b_spine, (74, -6), (92, -30), "#FBBF24")
    b_head = rb.add_bone("Head", b_neck, (92, -30), (144, -30), "#FBBF24")
    b_ear_l = rb.add_bone("Ear_L", b_head, (98, -38), (86, -4), "#D97706")
    b_ear_r = rb.add_bone("Ear_R", b_head, (112, -40), (102, -8), "#B45309")
    b_jaw = rb.add_bone("Jaw", b_head, (124, -22), (146, -12), "#FB7185")
    b_tail1 = rb.add_bone("Tail_1", b_root, (-30, -6), (-56, -28), "#F59E0B")
    b_tail2 = rb.add_bone("Tail_2", b_tail1, (-56, -28), (-76, -50), "#FDE047")
    b_leg_fl = rb.add_bone("Thigh_L", b_spine, (66, 16), (68, 70), "#38BDF8")
    b_leg_fr = rb.add_bone("Thigh_R", b_spine, (50, 16), (52, 68), "#0284C7")
    b_leg_bl = rb.add_bone("Leg_BL", b_root, (-12, 16), (-14, 70), "#34D399")
    b_leg_br = rb.add_bone("Leg_BR", b_root, (-26, 16), (-28, 68), "#059669")

    fur = _st("#D9822B", "#4A2511", 3.0, grad2="#B45309")
    fur_dk = _st("#B45309", "#4A2511", 3.0)
    cream = _st("#FDE68A", "#4A2511", 2.0, stroke_on=False)

    # Back-to-front draw order
    rb.add_part("Leg_Back_R", b_leg_br, [
        make_ellipse_path(-27, 42, 11, 26, fur_dk, "LegBR"),
        make_ellipse_path(-22, 68, 15, 8, fur_dk, "PawBR"),
    ])
    rb.add_part("Leg_Front_R", b_leg_fr, [
        make_ellipse_path(51, 42, 11, 26, fur_dk, "LegFR"),
        make_ellipse_path(56, 68, 15, 8, fur_dk, "PawFR"),
    ])
    rb.add_part("Tail_Tip", b_tail2, [
        make_ellipse_path(-58, -30, 16, 8, _st("#FDE68A", "#4A2511", 2.5), "TailTip"),
    ])
    rb.add_part("Tail_Base", b_tail1, [
        make_ellipse_path(-44, -18, 20, 9, fur, "TailBase"),
    ])
    rb.add_part("Body", b_spine, [
        make_ellipse_path(24, 2, 64, 32, fur, "Torso"),
        make_ellipse_path(26, 12, 44, 16, cream, "Belly"),
        make_rectangle_path(68, -22, 14, 42, _st("#EF4444", "#7F1D1D", 2.5), "Collar"),
        make_ellipse_path(82, 16, 7, 7, _st("#FACC15", "#78350F", 2.0), "Tag"),
    ])
    rb.add_part("Leg_Back_L", b_leg_bl, [
        make_ellipse_path(-13, 44, 12, 26, fur, "LegBL"),
        make_ellipse_path(-7, 70, 16, 8, fur, "PawBL"),
    ])
    rb.add_part("Leg_Front_L", b_leg_fl, [
        make_ellipse_path(67, 44, 12, 26, fur, "LegFL"),
        make_ellipse_path(73, 70, 16, 8, fur, "PawFL"),
    ])
    rb.add_part("Ear_Back", b_ear_r, [
        make_ellipse_path(107, -24, 12, 22, fur_dk, "EarR"),
    ])
    rb.add_part("Jaw_Tongue", b_jaw, [
        make_ellipse_path(136, -15, 8, 11, _st("#FB7185", "#9F1239", 2.0), "Tongue"),
    ])
    rb.add_part("Head", b_head, [
        make_ellipse_path(106, -34, 34, 28, fur, "Skull"),
        make_ellipse_path(136, -28, 22, 14, _st("#FDE68A", "#4A2511", 2.5), "Snout"),
        make_ellipse_path(154, -32, 9, 7, _st("#1E293B", "#0F172A", 1.5), "Nose"),
        make_ellipse_path(116, -42, 7, 8, _st("#FFFFFF", "#1E293B", 2.0), "EyeW"),
        make_ellipse_path(118, -42, 4, 5, _st("#1E293B"), "Pupil"),
    ])
    rb.add_part("Ear_Front", b_ear_l, [
        make_ellipse_path(92, -21, 13, 24, fur_dk, "EarL"),
    ])
    return rb.build()


# ---------------------------------------------------------------------------
# 2. CAT (ឆ្មា) — Full 11-bone quadruped rig
# ---------------------------------------------------------------------------
def build_rig_cat(x: float = 640.0, y: float = 440.0) -> BoneLayer:
    rb = _RigBuilder("🐱 ឆ្មា (Cat Rig)", x, y)

    b_root = rb.add_bone("Root", None, (-14, 0), (22, 0), "#FB923C")
    b_spine = rb.add_bone("Spine", b_root, (22, 0), (64, -6), "#FB923C")
    b_head = rb.add_bone("Head", b_spine, (64, -6), (106, -28), "#FDBA74")
    b_ear_l = rb.add_bone("Ear_L", b_head, (82, -46), (86, -72), "#EA580C")
    b_ear_r = rb.add_bone("Ear_R", b_head, (98, -46), (104, -72), "#EA580C")
    b_tail1 = rb.add_bone("Tail_1", b_root, (-26, -4), (-44, -36), "#FB923C")
    b_tail2 = rb.add_bone("Tail_2", b_tail1, (-44, -36), (-36, -68), "#FDBA74")
    b_leg_fl = rb.add_bone("Thigh_L", b_spine, (58, 12), (60, 62), "#38BDF8")
    b_leg_fr = rb.add_bone("Thigh_R", b_spine, (44, 12), (46, 60), "#0284C7")
    b_leg_bl = rb.add_bone("Leg_BL", b_root, (-8, 12), (-10, 62), "#34D399")
    b_leg_br = rb.add_bone("Leg_BR", b_root, (-22, 12), (-24, 60), "#059669")

    fur = _st("#FB923C", "#431407", 2.8, grad2="#F97316")
    fur_dk = _st("#EA580C", "#431407", 2.8)
    cream = _st("#FFF7ED", "#431407", 2.0, stroke_on=False)

    rb.add_part("Leg_BR", b_leg_br, [make_ellipse_path(-23, 36, 9, 25, fur_dk, "LBR")])
    rb.add_part("Leg_FR", b_leg_fr, [make_ellipse_path(45, 36, 9, 25, fur_dk, "LFR")])
    rb.add_part("Tail_2", b_tail2, [make_ellipse_path(-40, -52, 8, 20, fur, "T2")])
    rb.add_part("Tail_1", b_tail1, [make_ellipse_path(-35, -20, 8, 22, fur, "T1")])
    rb.add_part("Body", b_spine, [
        make_ellipse_path(20, 4, 54, 26, fur, "Torso"),
        make_ellipse_path(22, 12, 36, 13, cream, "Belly"),
    ])
    rb.add_part("Leg_BL", b_leg_bl, [make_ellipse_path(-9, 38, 10, 25, fur, "LBL")])
    rb.add_part("Leg_FL", b_leg_fl, [make_ellipse_path(59, 38, 10, 25, fur, "LFL")])
    rb.add_part("Ear_R", b_ear_r, [_poly([(92, -46), (104, -74), (112, -46)], fur_dk, "EarR")])
    rb.add_part("Head", b_head, [
        make_ellipse_path(92, -30, 28, 24, fur, "Head"),
        make_ellipse_path(102, -34, 7, 7, _st("#4ADE80", "#14532D", 2.0), "Eye"),
        make_ellipse_path(103, -34, 2.5, 5.5, _st("#0F172A"), "Pupil"),
        _poly([(115, -26), (121, -22), (115, -19)], _st("#FB7185", "#9F1239", 1.5), "Nose"),
    ])
    rb.add_part("Ear_L", b_ear_l, [
        _poly([(76, -46), (86, -74), (96, -46)], fur, "EarL"),
        _poly([(80, -48), (86, -66), (92, -48)], _st("#FDA4AF", "#431407", 1.0, stroke_on=False), "EarIn"),
    ])
    return rb.build()


# ---------------------------------------------------------------------------
# 3. RABBIT (ទន្សាយ) — Full 10-bone hopping rig
# ---------------------------------------------------------------------------
def build_rig_rabbit(x: float = 640.0, y: float = 460.0) -> BoneLayer:
    rb = _RigBuilder("🐰 ទន្សាយ (Rabbit Rig)", x, y)

    b_root = rb.add_bone("Root", None, (0, 0), (0, -44), "#F472B6")
    b_spine = rb.add_bone("Spine", b_root, (0, -44), (0, -82), "#F472B6")
    b_head = rb.add_bone("Head", b_spine, (0, -82), (0, -130), "#F9A8D4")
    b_ear_l = rb.add_bone("Ear_L", b_head, (-14, -134), (-22, -196), "#FBCFE8")
    b_ear_r = rb.add_bone("Ear_R", b_head, (14, -134), (22, -196), "#FBCFE8")
    b_arm_l = rb.add_bone("UpperArm_L", b_spine, (-24, -68), (-42, -34), "#38BDF8")
    b_arm_r = rb.add_bone("UpperArm_R", b_spine, (24, -68), (42, -34), "#38BDF8")
    b_leg_l = rb.add_bone("Thigh_L", b_root, (-16, -2), (-20, 44), "#34D399")
    b_leg_r = rb.add_bone("Thigh_R", b_root, (16, -2), (20, 44), "#34D399")
    b_tail = rb.add_bone("Tail", b_root, (-26, -12), (-42, -12), "#FFFFFF")

    white = _st("#F8FAFC", "#475569", 2.8, grad2="#E2E8F0")
    pink = _st("#FDA4AF", "#9F1239", 1.8, stroke_on=False)

    rb.add_part("Tail", b_tail, [make_ellipse_path(-36, -12, 13, 13, white, "CottonTail")])
    rb.add_part("Ear_L", b_ear_l, [
        make_ellipse_path(-18, -166, 11, 34, white, "EarLO"),
        make_ellipse_path(-18, -164, 5.5, 24, pink, "EarLI"),
    ])
    rb.add_part("Ear_R", b_ear_r, [
        make_ellipse_path(18, -166, 11, 34, white, "EarRO"),
        make_ellipse_path(18, -164, 5.5, 24, pink, "EarRI"),
    ])
    rb.add_part("Leg_L", b_leg_l, [make_ellipse_path(-18, 20, 13, 25, white, "LegL"), make_ellipse_path(-22, 44, 19, 8, white, "FootL")])
    rb.add_part("Leg_R", b_leg_r, [make_ellipse_path(18, 20, 13, 25, white, "LegR"), make_ellipse_path(22, 44, 19, 8, white, "FootR")])
    rb.add_part("Body", b_spine, [
        make_ellipse_path(0, -44, 34, 46, white, "Torso"),
        make_ellipse_path(0, -40, 20, 28, pink, "Belly"),
    ])
    rb.add_part("Arm_L", b_arm_l, [make_ellipse_path(-34, -50, 10, 20, white, "ArmL")])
    rb.add_part("Arm_R", b_arm_r, [make_ellipse_path(34, -50, 10, 20, white, "ArmR")])
    rb.add_part("Head", b_head, [
        make_ellipse_path(0, -110, 34, 30, white, "Head"),
        make_ellipse_path(-12, -114, 5, 6, _st("#1E293B"), "EyeL"),
        make_ellipse_path(12, -114, 5, 6, _st("#1E293B"), "EyeR"),
        make_ellipse_path(0, -104, 5, 3.5, pink, "Nose"),
    ])
    return rb.build()


# ---------------------------------------------------------------------------
# 4. BIRD (បក្សី) — Full 10-bone flying rig with 2-segment flapping wings
# ---------------------------------------------------------------------------
def build_rig_bird(x: float = 640.0, y: float = 340.0) -> BoneLayer:
    rb = _RigBuilder("🐦 បក្សី (Bird Rig)", x, y)

    b_root = rb.add_bone("Root", None, (-10, 4), (42, -4), "#38BDF8")
    b_head = rb.add_bone("Head", b_root, (42, -4), (68, -22), "#7DD3FC")
    b_beak = rb.add_bone("Beak", b_head, (72, -16), (102, -14), "#FACC15")
    b_wing_l1 = rb.add_bone("Wing_L1", b_root, (18, -10), (-6, -46), "#0284C7")
    b_wing_l2 = rb.add_bone("Wing_L2", b_wing_l1, (-6, -46), (-42, -82), "#38BDF8")
    b_wing_r1 = rb.add_bone("Wing_R1", b_root, (22, -10), (46, -48), "#0369A1")
    b_wing_r2 = rb.add_bone("Wing_R2", b_wing_r1, (46, -48), (78, -80), "#0284C7")
    b_tail = rb.add_bone("Tail", b_root, (-16, 4), (-56, 2), "#0EA5E9")
    b_leg_l = rb.add_bone("Thigh_L", b_root, (12, 22), (10, 48), "#F59E0B")
    b_leg_r = rb.add_bone("Thigh_R", b_root, (26, 22), (26, 48), "#D97706")

    blue = _st("#38BDF8", "#0C4A6E", 2.8, grad2="#0284C7")
    blue_dk = _st("#0284C7", "#0C4A6E", 2.8)
    gold = _st("#FACC15", "#854D0E", 2.4)

    rb.add_part("Wing_Back_Outer", b_wing_r2, [_poly([(42, -52), (82, -84), (72, -46)], blue_dk, "WR2")])
    rb.add_part("Wing_Back_Inner", b_wing_r1, [_poly([(16, -12), (46, -54), (56, -24)], blue_dk, "WR1")])
    rb.add_part("Tail", b_tail, [_poly([(-10, 0), (-58, -14), (-52, 18)], blue_dk, "TailF")])
    rb.add_part("Leg_L", b_leg_l, [make_rectangle_path(9, 22, 5, 26, gold, "LegL")])
    rb.add_part("Leg_R", b_leg_r, [make_rectangle_path(23, 22, 5, 26, gold, "LegR")])
    rb.add_part("Body", b_root, [
        make_ellipse_path(18, 4, 44, 26, blue, "Body"),
        make_ellipse_path(26, 12, 28, 15, _st("#E0F2FE", "#0C4A6E", 1.0, stroke_on=False), "Chest"),
    ])
    rb.add_part("Beak", b_beak, [_poly([(74, -22), (104, -14), (74, -6)], gold, "Beak")])
    rb.add_part("Head", b_head, [
        make_ellipse_path(58, -18, 22, 20, blue, "Head"),
        make_ellipse_path(66, -22, 6, 6, _st("#FFFFFF", "#0F172A", 1.8), "EyeW"),
        make_ellipse_path(68, -22, 3, 3, _st("#0F172A"), "EyeP"),
    ])
    rb.add_part("Wing_Front_Outer", b_wing_l2, [_poly([(-6, -50), (-46, -86), (-36, -40)], blue, "WL2")])
    rb.add_part("Wing_Front_Inner", b_wing_l1, [_poly([(24, -12), (-8, -52), (-2, -16)], blue, "WL1")])
    return rb.build()


# ---------------------------------------------------------------------------
# 5. FISH (ត្រី) — Full 6-bone swimming rig
# ---------------------------------------------------------------------------
def build_rig_fish(x: float = 640.0, y: float = 360.0) -> BoneLayer:
    rb = _RigBuilder("🐠 ត្រី (Fish Rig)", x, y)

    b_root = rb.add_bone("Root", None, (0, 0), (38, 0), "#F97316")
    b_head = rb.add_bone("Head", b_root, (38, 0), (68, 0), "#FB923C")
    b_mid = rb.add_bone("Body_Mid", b_root, (0, 0), (-42, 0), "#F97316")
    b_tail = rb.add_bone("Tail_Fin", b_mid, (-42, 0), (-80, 0), "#FACC15")
    b_top = rb.add_bone("Fin_Top", b_root, (14, -26), (12, -54), "#FDBA74")
    b_side = rb.add_bone("Fin_Side", b_root, (22, 16), (6, 26), "#FDBA74")

    org = _st("#F97316", "#7C2D12", 2.8, grad2="#EA580C")
    wht = _st("#FFFFFF", "#7C2D12", 2.0)

    rb.add_part("Fin_Top", b_top, [_poly([(-10, -28), (12, -56), (34, -26)], org, "Dorsal")])
    rb.add_part("Tail", b_tail, [_poly([(-42, 0), (-82, -32), (-72, 0), (-82, 32)], org, "TailFin")])
    rb.add_part("Body", b_root, [
        make_ellipse_path(12, 0, 58, 34, org, "Body"),
        make_rectangle_path(-4, -32, 16, 64, wht, "Stripe1"),
        make_rectangle_path(32, -26, 12, 52, wht, "Stripe2"),
    ])
    rb.add_part("Head", b_head, [
        make_ellipse_path(52, -8, 8, 8, wht, "EyeW"),
        make_ellipse_path(54, -8, 4, 4, _st("#0F172A"), "EyeP"),
    ])
    rb.add_part("Fin_Side", b_side, [make_ellipse_path(18, 20, 18, 10, _st("#FDBA74", "#7C2D12", 2.4), "Pectoral")])
    return rb.build()


# ---------------------------------------------------------------------------
# 6. ELEPHANT (ដំរី) — Full 11-bone rig with 2-segment trunk
# ---------------------------------------------------------------------------
def build_rig_elephant(x: float = 640.0, y: float = 430.0) -> BoneLayer:
    rb = _RigBuilder("🐘 ដំរី (Elephant Rig)", x, y)

    b_root = rb.add_bone("Root", None, (-12, 4), (42, 0), "#94A3B8")
    b_spine = rb.add_bone("Spine", b_root, (42, 0), (96, -12), "#94A3B8")
    b_head = rb.add_bone("Head", b_spine, (96, -12), (144, -22), "#CBD5E1")
    b_ear = rb.add_bone("Ear_L", b_head, (108, -22), (82, -10), "#64748B")
    b_trunk1 = rb.add_bone("Trunk_1", b_head, (148, -10), (156, 36), "#94A3B8")
    b_trunk2 = rb.add_bone("Trunk_2", b_trunk1, (156, 36), (178, 46), "#CBD5E1")
    b_tail = rb.add_bone("Tail", b_root, (-30, 8), (-34, 44), "#64748B")
    b_leg_fl = rb.add_bone("Thigh_L", b_spine, (92, 30), (94, 90), "#38BDF8")
    b_leg_fr = rb.add_bone("Thigh_R", b_spine, (74, 30), (76, 88), "#0284C7")
    b_leg_bl = rb.add_bone("Leg_BL", b_root, (4, 30), (6, 90), "#34D399")
    b_leg_br = rb.add_bone("Leg_BR", b_root, (-14, 30), (-12, 88), "#059669")

    grey = _st("#94A3B8", "#334155", 3.0, grad2="#64748B")
    grey_dk = _st("#64748B", "#334155", 3.0)

    rb.add_part("Leg_BR", b_leg_br, [make_rectangle_path(-26, 26, 26, 62, grey_dk, "LBR")])
    rb.add_part("Leg_FR", b_leg_fr, [make_rectangle_path(64, 26, 26, 62, grey_dk, "LFR")])
    rb.add_part("Tail", b_tail, [make_rectangle_path(-34, 6, 7, 36, grey_dk, "Tail")])
    rb.add_part("Body", b_spine, [make_ellipse_path(42, 4, 78, 50, grey, "Body")])
    rb.add_part("Leg_BL", b_leg_bl, [make_rectangle_path(-8, 28, 28, 62, grey, "LBL")])
    rb.add_part("Leg_FL", b_leg_fl, [make_rectangle_path(82, 28, 28, 62, grey, "LFL")])
    rb.add_part("Trunk_2", b_trunk2, [make_ellipse_path(168, 42, 16, 12, grey, "Tr2")])
    rb.add_part("Trunk_1", b_trunk1, [make_rectangle_path(144, -8, 18, 52, grey, "Tr1")])
    rb.add_part("Head", b_head, [
        make_ellipse_path(122, -24, 38, 34, grey, "Head"),
        make_ellipse_path(138, -30, 5.5, 6.5, _st("#0F172A"), "Eye"),
        _poly([(136, -6), (166, 2), (144, 6)], _st("#F8FAFC", "#475569", 2.0), "Tusk"),
    ])
    rb.add_part("Ear", b_ear, [make_ellipse_path(96, -18, 28, 36, grey_dk, "Ear")])
    return rb.build()


# ---------------------------------------------------------------------------
# 7. ROBOT (រ៉ូបូត) — Full 12-bone humanoid rig (100% compatible with Walk/Run!)
# ---------------------------------------------------------------------------
def build_rig_robot(x: float = 640.0, y: float = 470.0) -> BoneLayer:
    rb = _RigBuilder("🤖 រ៉ូបូត (Robot Rig)", x, y)

    b_root = rb.add_bone("Root", None, (0, 0), (0, -38), "#38BDF8")
    b_spine = rb.add_bone("Spine", b_root, (0, -38), (0, -94), "#38BDF8")
    b_head = rb.add_bone("Head", b_spine, (0, -94), (0, -148), "#7DD3FC")
    b_ant = rb.add_bone("Antenna", b_head, (0, -148), (0, -172), "#FACC15")
    b_arm_l = rb.add_bone("UpperArm_L", b_spine, (-42, -82), (-46, -40), "#60A5FA")
    b_fa_l = rb.add_bone("Forearm_L", b_arm_l, (-46, -40), (-50, -2), "#93C5FD")
    b_arm_r = rb.add_bone("UpperArm_R", b_spine, (42, -82), (46, -40), "#60A5FA")
    b_fa_r = rb.add_bone("Forearm_R", b_arm_r, (46, -40), (50, -2), "#93C5FD")
    b_leg_l = rb.add_bone("Thigh_L", b_root, (-18, 0), (-18, 46), "#34D399")
    b_shin_l = rb.add_bone("Shin_L", b_leg_l, (-18, 46), (-18, 92), "#6EE7B7")
    rb.add_target("Target_L", b_shin_l, bend_dir=1, length=26.0)
    b_leg_r = rb.add_bone("Thigh_R", b_root, (18, 0), (18, 46), "#34D399")
    b_shin_r = rb.add_bone("Shin_R", b_leg_r, (18, 46), (18, 92), "#6EE7B7")
    rb.add_target("Target_R", b_shin_r, bend_dir=1, length=26.0)

    metal = _st("#94A3B8", "#0F172A", 2.8, grad2="#475569")
    cyan = _st("#38BDF8", "#0C4A6E", 2.4)
    dark = _st("#1E293B", "#0F172A", 2.0)

    rb.add_part("Shin_L", b_shin_l, [make_rectangle_path(-28, 46, 20, 44, metal, "SL"), make_rectangle_path(-32, 86, 28, 12, cyan, "FL")])
    rb.add_part("Thigh_L", b_leg_l, [make_rectangle_path(-28, 0, 20, 48, metal, "TL")])
    rb.add_part("Shin_R", b_shin_r, [make_rectangle_path(8, 46, 20, 44, metal, "SR"), make_rectangle_path(4, 86, 28, 12, cyan, "FR")])
    rb.add_part("Thigh_R", b_leg_r, [make_rectangle_path(8, 0, 20, 48, metal, "TR")])
    rb.add_part("Torso", b_spine, [
        make_rectangle_path(-34, -92, 68, 92, metal, "Chest"),
        make_ellipse_path(0, -56, 14, 14, ShapeStyle(fill_color="#38BDF8", stroke_color="#E0F2FE", stroke_width=2.0, glow_enabled=True, glow_color="#38BDF8", glow_width=14.0), "Core"),
    ])
    rb.add_part("UpperArm_L", b_arm_l, [make_rectangle_path(-54, -84, 18, 44, metal, "UAL")])
    rb.add_part("Forearm_L", b_fa_l, [make_rectangle_path(-58, -42, 16, 40, cyan, "FAL")])
    rb.add_part("UpperArm_R", b_arm_r, [make_rectangle_path(36, -84, 18, 44, metal, "UAR")])
    rb.add_part("Forearm_R", b_fa_r, [make_rectangle_path(42, -42, 16, 40, cyan, "FAR")])
    rb.add_part("Antenna", b_ant, [
        make_rectangle_path(-3, -168, 6, 22, metal, "AntStem"),
        make_ellipse_path(0, -172, 7, 7, _st("#FACC15", "#854D0E", 2.0), "AntTip"),
    ])
    rb.add_part("Head", b_head, [
        make_rectangle_path(-30, -148, 60, 48, metal, "HeadBox"),
        make_rectangle_path(-22, -138, 44, 22, dark, "Visor"),
        make_ellipse_path(-10, -127, 5, 5, cyan, "EyeL"),
        make_ellipse_path(10, -127, 5, 5, cyan, "EyeR"),
    ])
    return rb.build()


# ---------------------------------------------------------------------------
# 8. DRAGON (នាគ) — Full 10-bone winged fantasy rig
# ---------------------------------------------------------------------------
def build_rig_dragon(x: float = 640.0, y: float = 420.0) -> BoneLayer:
    rb = _RigBuilder("🐉 នាគ (Dragon Rig)", x, y)

    b_root = rb.add_bone("Root", None, (-12, 4), (44, 0), "#10B981")
    b_neck = rb.add_bone("Neck", b_root, (44, 0), (76, -42), "#10B981")
    b_head = rb.add_bone("Head", b_neck, (76, -42), (116, -48), "#34D399")
    b_jaw = rb.add_bone("Jaw", b_head, (86, -34), (116, -28), "#FACC15")
    b_wing_l = rb.add_bone("Wing_L", b_root, (24, -18), (-28, -92), "#059669")
    b_wing_r = rb.add_bone("Wing_R", b_root, (22, -18), (58, -90), "#047857")
    b_tail1 = rb.add_bone("Tail_1", b_root, (-12, 4), (-62, 14), "#10B981")
    b_tail2 = rb.add_bone("Tail_2", b_tail1, (-62, 14), (-114, 2), "#34D399")
    b_leg_l = rb.add_bone("Thigh_L", b_root, (34, 18), (34, 68), "#38BDF8")
    b_leg_r = rb.add_bone("Thigh_R", b_root, (2, 18), (2, 68), "#0284C7")

    grn = _st("#10B981", "#064E3B", 2.8, grad2="#059669")
    grn_dk = _st("#047857", "#064E3B", 2.8)
    gold = _st("#FACC15", "#713F12", 2.2)

    rb.add_part("Wing_Back", b_wing_r, [_poly([(18, -18), (56, -94), (82, -48), (44, -20)], grn_dk, "WR")])
    rb.add_part("Tail_2", b_tail2, [_poly([(-60, 12), (-118, -8), (-102, 22)], grn, "T2")])
    rb.add_part("Tail_1", b_tail1, [_poly([(-8, -8), (-64, 6), (-60, 24), (-6, 16)], grn, "T1")])
    rb.add_part("Leg_Back", b_leg_r, [make_ellipse_path(2, 42, 14, 28, grn_dk, "LR")])
    rb.add_part("Body", b_root, [
        make_ellipse_path(20, 4, 52, 32, grn, "Body"),
        make_ellipse_path(24, 14, 34, 16, gold, "Belly"),
    ])
    rb.add_part("Leg_Front", b_leg_l, [make_ellipse_path(34, 42, 14, 28, grn, "LL")])
    rb.add_part("Neck", b_neck, [_poly([(34, -8), (64, -54), (84, -42), (56, 8)], grn, "Neck")])
    rb.add_part("Jaw", b_jaw, [_poly([(84, -36), (118, -28), (84, -22)], gold, "Jaw")])
    rb.add_part("Head", b_head, [
        make_ellipse_path(90, -48, 30, 22, grn, "Head"),
        _poly([(74, -64), (60, -88), (82, -68)], gold, "Horn"),
        make_ellipse_path(98, -52, 6, 6, _st("#FDE047", "#713F12", 1.8), "Eye"),
        make_ellipse_path(100, -52, 2.5, 4.5, _st("#0F172A"), "Pupil"),
    ])
    rb.add_part("Wing_Front", b_wing_l, [_poly([(26, -18), (-28, -96), (-46, -42), (6, -16)], grn, "WL")])
    return rb.build()


# ---------------------------------------------------------------------------
# 9. HERO BOY (ក្មេងប្រុស) & 10. HERO GIRL (ក្មេងស្រី) — Full 13/14-bone rigs
# ---------------------------------------------------------------------------
def _build_human_kid(
    title: str,
    x: float,
    y: float,
    shirt_col: str,
    pants_col: str,
    hair_col: str,
    skin_col: str = "#FDE0B6",
    ponytail: bool = False,
) -> BoneLayer:
    rb = _RigBuilder(title, x, y)

    b_root = rb.add_bone("Root", None, (0, 0), (0, -36), "#F472B6")
    b_spine = rb.add_bone("Spine", b_root, (0, -36), (0, -88), "#F472B6")
    b_head = rb.add_bone("Head", b_spine, (0, -88), (0, -148), "#FBBF24")
    b_arm_l = rb.add_bone("UpperArm_L", b_spine, (-34, -78), (-36, -42), "#38BDF8")
    b_fa_l = rb.add_bone("Forearm_L", b_arm_l, (-36, -42), (-38, -8), "#7DD3FC")
    b_arm_r = rb.add_bone("UpperArm_R", b_spine, (34, -78), (36, -42), "#38BDF8")
    b_fa_r = rb.add_bone("Forearm_R", b_arm_r, (36, -42), (38, -8), "#7DD3FC")
    b_leg_l = rb.add_bone("Thigh_L", b_root, (-14, 0), (-14, 44), "#34D399")
    b_shin_l = rb.add_bone("Shin_L", b_leg_l, (-14, 44), (-14, 88), "#6EE7B7")
    b_foot_l = rb.add_bone("Foot_L", b_shin_l, (-14, 88), (4, 88), "#A7F3D0")
    rb.add_target("Target_L", b_shin_l, b_foot_l, bend_dir=1, length=26.0)
    b_leg_r = rb.add_bone("Thigh_R", b_root, (14, 0), (14, 44), "#34D399")
    b_shin_r = rb.add_bone("Shin_R", b_leg_r, (14, 44), (14, 88), "#6EE7B7")
    b_foot_r = rb.add_bone("Foot_R", b_shin_r, (14, 88), (32, 88), "#A7F3D0")
    rb.add_target("Target_R", b_shin_r, b_foot_r, bend_dir=1, length=26.0)

    skin = _st(skin_col, "#451A03", 2.5)
    shirt = _st(shirt_col, "#1E293B", 2.8)
    pants = _st(pants_col, "#1E293B", 2.8)
    hair = _st(hair_col, "#1E293B", 2.6)
    shoe = _st("#1E293B", "#0F172A", 2.2)

    if ponytail:
        b_pt = rb.add_bone("Ponytail", b_head, (-28, -134), (-44, -98), "#EC4899")
        rb.add_part("Ponytail", b_pt, [make_ellipse_path(-38, -118, 13, 24, hair, "PT")])

    rb.add_part("Foot_L", b_foot_l, [make_ellipse_path(-8, 94, 15, 7, shoe, "FL")])
    rb.add_part("Shin_L", b_shin_l, [make_rectangle_path(-22, 44, 16, 46, pants, "SL")])
    rb.add_part("Thigh_L", b_leg_l, [make_rectangle_path(-22, 0, 16, 46, pants, "TL")])
    rb.add_part("Foot_R", b_foot_r, [make_ellipse_path(20, 94, 15, 7, shoe, "FR")])
    rb.add_part("Shin_R", b_shin_r, [make_rectangle_path(6, 44, 16, 46, pants, "SR")])
    rb.add_part("Thigh_R", b_leg_r, [make_rectangle_path(6, 0, 16, 46, pants, "TR")])
    rb.add_part("Torso", b_spine, [make_rectangle_path(-26, -86, 52, 86, shirt, "Shirt")])
    rb.add_part("UpperArm_L", b_arm_l, [make_rectangle_path(-42, -80, 14, 38, shirt, "UAL")])
    rb.add_part("Forearm_L", b_fa_l, [make_rectangle_path(-44, -44, 12, 36, skin, "FAL")])
    rb.add_part("UpperArm_R", b_arm_r, [make_rectangle_path(28, -80, 14, 38, shirt, "UAR")])
    rb.add_part("Forearm_R", b_fa_r, [make_rectangle_path(32, -44, 12, 36, skin, "FAR")])
    rb.add_part("Head", b_head, [
        make_ellipse_path(0, -120, 32, 32, skin, "Face"),
        make_ellipse_path(0, -138, 34, 18, hair, "HairTop"),
        make_ellipse_path(-11, -122, 4.5, 5.5, _st("#1E293B"), "EyeL"),
        make_ellipse_path(11, -122, 4.5, 5.5, _st("#1E293B"), "EyeR"),
        make_ellipse_path(0, -106, 9, 4, _st("#EF4444", "#991B1B", 1.5), "Mouth"),
    ])
    return rb.build()


def build_rig_boy(x: float = 640.0, y: float = 470.0) -> BoneLayer:
    return _build_human_kid("👦 ក្មេងប្រុស (Boy Rig)", x, y, "#3B82F6", "#334155", "#1E293B", ponytail=False)


def build_rig_girl(x: float = 640.0, y: float = 470.0) -> BoneLayer:
    return _build_human_kid("👧 ក្មេងស្រី (Girl Rig)", x, y, "#EC4899", "#6366F1", "#451A03", ponytail=True)
