"""Detailed 1-Click Rigged Cambodian Farmer Character Preset.

Pure Python (zero PySide6 imports — complies with AGENTS.md).
Modeled after the user's Cambodian Farmer reference sheet:
- Woven straw hat with brown band & independent tilt bone
- Short black hair, warm skin tone, expressive ears/nose
- 6-state Eye Expression SwitchLayer (Neutral, Happy, Surprised, Angry, Sad/Crying, Closed)
- 7-state Lip-Sync Viseme SwitchLayer (Closed, Slight Open, A/O, E/I, U/W, M/B/P, F/V)
- Red-and-white checkered Cambodian krama scarf with 2 physics-enabled hanging tails
- Open blue-red-cream plaid short-sleeve button shirt over cream ribbed undershirt
- Brown knotted waist sash with 2 physics-enabled hanging tails
- Rolled dark brown trousers & dark brown flip-flop sandals (NO barefoot!)
- Full 22-bone hierarchy with 2 IK foot targets & independent foot angles
"""
from __future__ import annotations

from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone
from src.core.model.layers import BoneLayer, GroupLayer, SwitchLayer, VectorLayer
from src.core.model.shapes import VectorPath, VectorPoint, make_ellipse_path, make_rectangle_path
from src.core.model.types import ShapeStyle
from src.core.rigging.rig_tools import apply_physics_preset


def _st(fill: str, outline: str = "#2B211A", width: float = 2.0, *, stroke: bool = True, op: str = "union") -> ShapeStyle:
    return ShapeStyle(
        fill_color=fill,
        fill_enabled=True,
        stroke_color=outline,
        stroke_width=width,
        stroke_enabled=stroke,
    )


def _vp(pts: list[tuple[float, float]], style: ShapeStyle, name: str, *, closed: bool = True, tension: float = 0.20, liquid_op: str = "union") -> VectorPath:
    vp = VectorPath(
        name=name,
        closed=closed,
        style=style,
        liquid_op=liquid_op,
        points=[VectorPoint(Vec2(float(x), float(y))) for x, y in pts],
    )
    n = len(vp.points)
    if n >= 2 and tension > 0.0:
        for i in range(n):
            if closed:
                pp = vp.points[(i - 1) % n].pos
                pn = vp.points[(i + 1) % n].pos
                t = (pn - pp) * tension
                vp.points[i].handle_in = vp.points[i].pos - t
                vp.points[i].handle_out = vp.points[i].pos + t
            elif 0 < i < n - 1:
                t = (vp.points[i + 1].pos - vp.points[i - 1].pos) * tension
                vp.points[i].handle_in = vp.points[i].pos - t
                vp.points[i].handle_out = vp.points[i].pos + t
    return vp


def _build_bone_local_layer(name: str, bid: str | None, paths: list[VectorPath], *, liquid: bool = False) -> VectorLayer:
    return VectorLayer(name=name, bound_bone_id=bid, paths=paths, liquid_shapes_enabled=liquid)


def create_cambodian_farmer_rig(
    name: str = "🧑‍🌾 ពូកសិករខ្មែរ (Cambodian Farmer)",
    x: float = 640.0,
    y: float = 410.0,
    *,
    with_ik_targets: bool = True,
    with_physics: bool = True,
) -> BoneLayer:
    """Build a production-ready rigged Cambodian Farmer character in upright Rest Pose.

    Bone-local coordinates follow the standard rig convention:
      +X runs from bone base toward bone tip; +Y is right-hand perpendicular to +X.
      So for an upward bone (angle = -90°), +X is UP on screen and +Y is RIGHT on screen!
      For a downward bone (angle = +90°), +X is DOWN on screen and +Y is LEFT on screen!
    """
    rig = BoneLayer(name=name)
    rig.tracks["x"].default_value = x
    rig.tracks["y"].default_value = y

    # 1. Standard upright bone hierarchy (Hip at (0, 0), ground sandals at y ≈ +196)
    b_hip = Bone(id="cf_hip", name="Hip", parent_id=None, position=Vec2(0, 0), angle=-90.0, length=28.0, color="#F59E0B")
    b_torso = Bone(id="cf_torso", name="Torso", parent_id="cf_hip", position=Vec2(0, 0), angle=0.0, length=94.0, color="#FBBF24")
    b_neck = Bone(id="cf_neck", name="Neck", parent_id="cf_torso", position=Vec2(0, 0), angle=0.0, length=20.0, color="#FDE047")
    b_head = Bone(id="cf_head", name="Head", parent_id="cf_neck", position=Vec2(0, 0), angle=0.0, length=74.0, color="#FB923C")
    b_hat = Bone(id="cf_hat", name="Hat", parent_id="cf_head", position=Vec2(-16, 0), angle=0.0, length=46.0, color="#EAB308")

    # Hanging red-white krama tails (physics-ready)
    b_krama_l = Bone(id="cf_krama_l", name="Krama_Tail_L", parent_id="cf_torso", position=Vec2(2, -26), angle=174.0, length=56.0, color="#EF4444")
    b_krama_r = Bone(id="cf_krama_r", name="Krama_Tail_R", parent_id="cf_torso", position=Vec2(2, 26), angle=-174.0, length=56.0, color="#EF4444")

    # Hanging brown waist sash tails (placed cleanly under belt knot, slightly splayed!)
    b_sash_l = Bone(id="cf_sash_l", name="Sash_Tail_L", parent_id="cf_hip", position=Vec2(-18, -9), angle=164.0, length=34.0, color="#A16207")
    b_sash_r = Bone(id="cf_sash_r", name="Sash_Tail_R", parent_id="cf_hip", position=Vec2(-18, 9), angle=-164.0, length=34.0, color="#A16207")

    # Arms (bone +X runs down/out along arm; for angle=168° rel to -90° = +78° world = down-right!)
    # Screen RIGHT arm (character's Left arm: +Y of torso = right)
    b_l_uarm = Bone(id="cf_l_uarm", name="L_UpperArm", parent_id="cf_torso", position=Vec2(-8, 42), angle=168.0, length=56.0, color="#38BDF8")
    b_l_farm = Bone(id="cf_l_farm", name="L_ForeArm", parent_id="cf_l_uarm", position=Vec2(0, 0), angle=8.0, length=54.0, color="#0EA5E9")
    b_l_hand = Bone(id="cf_l_hand", name="L_Hand", parent_id="cf_l_farm", position=Vec2(0, 0), angle=4.0, length=24.0, color="#7DD3FC")

    # Screen LEFT arm (character's Right arm: -Y of torso = left)
    b_r_uarm = Bone(id="cf_r_uarm", name="R_UpperArm", parent_id="cf_torso", position=Vec2(-8, -42), angle=-168.0, length=56.0, color="#34D399")
    b_r_farm = Bone(id="cf_r_farm", name="R_ForeArm", parent_id="cf_r_uarm", position=Vec2(0, 0), angle=-8.0, length=54.0, color="#10B981")
    b_r_hand = Bone(id="cf_r_hand", name="R_Hand", parent_id="cf_r_farm", position=Vec2(0, 0), angle=-4.0, length=24.0, color="#6EE7B7")

    # Legs (straight down = 180° relative to Hip -90° -> world +90°)
    b_l_thigh = Bone(id="cf_l_thigh", name="L_Thigh", parent_id="cf_hip", position=Vec2(-18, 22), angle=178.0, length=74.0, color="#38BDF8")
    b_l_shin = Bone(id="cf_l_shin", name="L_Shin", parent_id="cf_l_thigh", position=Vec2(0, 0), angle=2.0, length=76.0, color="#0EA5E9", ik_bend_dir=1)
    b_l_foot = Bone(id="cf_l_foot", name="L_Foot", parent_id="cf_l_shin", position=Vec2(0, 0), angle=0.0, length=26.0, color="#7DD3FC", independent_angle=True)

    b_r_thigh = Bone(id="cf_r_thigh", name="R_Thigh", parent_id="cf_hip", position=Vec2(-18, -22), angle=-178.0, length=74.0, color="#34D399")
    b_r_shin = Bone(id="cf_r_shin", name="R_Shin", parent_id="cf_r_thigh", position=Vec2(0, 0), angle=-2.0, length=76.0, color="#10B981", ik_bend_dir=-1)
    b_r_foot = Bone(id="cf_r_foot", name="R_Foot", parent_id="cf_r_shin", position=Vec2(0, 0), angle=0.0, length=26.0, color="#6EE7B7", independent_angle=True)

    # Smart Bone control dial for subtle head turn / attitude
    b_dial_turn = Bone(id="cf_smart_turn", name="Smart_HeadTurn", parent_id=None, position=Vec2(148, -140), angle=-90.0, length=38.0, min_angle=-180.0, max_angle=180.0, color="#38BDF8")

    rig.bones = [
        b_hip, b_torso, b_neck, b_head, b_hat,
        b_krama_l, b_krama_r, b_sash_l, b_sash_r,
        b_l_uarm, b_l_farm, b_l_hand,
        b_r_uarm, b_r_farm, b_r_hand,
        b_l_thigh, b_l_shin, b_l_foot,
        b_r_thigh, b_r_shin, b_r_foot,
        b_dial_turn,
    ]
    if with_ik_targets:
        t_l = Bone(id="cf_target_l", name="Target_L", parent_id=None, position=Vec2(22, 140), angle=0.0, length=22.0, strength=0.0, color="#22D3EE")
        t_r = Bone(id="cf_target_r", name="Target_R", parent_id=None, position=Vec2(-22, 140), angle=0.0, length=22.0, strength=0.0, color="#22D3EE")
        b_l_shin.target_bone_id = t_l.id
        b_r_shin.target_bone_id = t_r.id
        rig.bones.extend([t_l, t_r])

    # Palette faithfully matched to the user's Cambodian Farmer reference
    ink = "#2B211A"
    skin = "#DFA273"
    skin_sh = "#C48458"
    hair = "#231E1B"
    hat_straw = "#D9C38F"
    hat_hi = "#EAD8A9"
    hat_band = "#6F5841"
    shirt_base = "#D8D3CA"
    plaid_blue = "#5E7B93"
    plaid_red = "#A84E4E"
    plaid_cream = "#EDE7DC"
    undershirt = "#EFECE4"
    undershirt_sh = "#D5CEC1"
    krama_red = "#B24044"
    krama_cream = "#F2EBE0"
    sash_brown = "#705644"
    pants = "#4A3C32"
    pants_sh = "#372C24"
    sandal_sole = "#5C4532"
    sandal_strap = "#3F2E21"

    # ---------------- Helper builders (in bone-local coordinates!) ----------------
    def _arm_upper(bid: str, side: str) -> GroupLayer:
        # Short plaid shirt sleeve covering upper half, warm skin bicep below (bound ONCE on GroupLayer!)
        base = _vp([(-8, -14), (30, -17), (30, 17), (-8, 14)], _st(shirt_base, ink, 3.6), f"{side}_Sleeve", tension=0.14)
        st_r = _vp([(4, -20), (11, -20), (11, 20), (4, 20)], _st(plaid_red, ink, 0, stroke=False, op="clip"), "PlaidR", tension=0.0, liquid_op="clip")
        st_b = _vp([(-10, -5), (34, -5), (34, 4), (-10, 4)], _st(plaid_blue, ink, 0, stroke=False, op="clip"), "PlaidB", tension=0.0, liquid_op="clip")
        st_c = _vp([(18, -20), (24, -20), (24, 20), (18, 20)], _st(plaid_cream, ink, 0, stroke=False, op="clip"), "PlaidC", tension=0.0, liquid_op="clip")
        bicep = _vp([(22, -10.5), (56, -9.8), (56, 9.8), (22, 10.5)], _st(skin, ink, 1.9), f"{side}_Bicep", tension=0.14)
        cuff = make_rectangle_path(25, -17, 6, 34, _st(plaid_blue, ink, 1.6), f"{side}_Cuff")
        sleeve_grp = _build_bone_local_layer(f"{side}_Sleeve", None, [base, st_r, st_b, st_c], liquid=True)
        return GroupLayer(name=f"{side}_UpperArm", bound_bone_id=bid, children=[
            _build_bone_local_layer(f"{side}_Bicep", None, [bicep]),
            sleeve_grp,
            _build_bone_local_layer(f"{side}_Cuff", None, [cuff]),
        ])

    def _forearm(bid: str, side: str) -> VectorLayer:
        return _build_bone_local_layer(f"{side}_ForeArm", bid, [
            _vp([(-2, -9.5), (26, -10.5), (54, -7.2), (54, 7.2), (26, 10.5), (-2, 9.5)], _st(skin, ink, 1.9), f"{side}_ForeArm", tension=0.16),
            _vp([(6, 2), (48, 3), (48, 6.8), (6, 6.8)], _st(skin_sh, ink, 0, stroke=False), f"{side}_ForeSh", tension=0.12),
            # Seamless elbow skin cap blending forearm over bicep outline
            make_ellipse_path(0, 0, 8.2, 8.6, _st(skin, ink, 0, stroke=False), f"{side}_ElbowCap"),
        ])

    def _hand(bid: str, side: str, flip_thumb: float) -> VectorLayer:
        # Expressive relaxed hand with clear thumb & curved fingers silhouette
        th = flip_thumb
        return _build_bone_local_layer(f"{side}_Hand", bid, [
            _vp([
                (-2, -7.5), (8, -9.5), (22, -7.0), (25, -2.0),
                (26, 3.0), (22, 8.0), (11, 10.5), (4, 8.5), (-2, 7.5),
            ], _st(skin, ink, 1.8), f"{side}_Palm", tension=0.22),
            _vp([(4, th * 6.5), (14, th * 13.5), (18, th * 11.0), (10, th * 4.5)], _st(skin, ink, 1.6), f"{side}_Thumb", tension=0.24),
        ])

    def _thigh(bid: str, side: str) -> VectorLayer:
        return _build_bone_local_layer(f"{side}_Thigh", bid, [
            _vp([(-6, -21), (36, -20), (74, -17), (74, 17), (36, 20), (-6, 21)], _st(pants, ink, 2.0), f"{side}_Thigh", tension=0.16),
            _vp([(10, 8), (68, 8), (68, 15), (10, 15)], _st(pants_sh, ink, 0, stroke=False), f"{side}_ThighSh", tension=0.12),
        ])

    def _shin(bid: str, side: str) -> VectorLayer:
        # Rolled trousers down to knee cuff, then warm calf/shin going down into flip-flop ankle
        return _build_bone_local_layer(f"{side}_Shin", bid, [
            _vp([(12, -10.5), (52, -9.0), (78, -6.5), (78, 6.5), (52, 9.0), (12, 10.5)], _st(skin, ink, 1.9), f"{side}_Calf", tension=0.16),
            _vp([(-4, -17), (16, -16), (16, 16), (-4, 17)], _st(pants, ink, 2.0), f"{side}_KneePant", tension=0.14),
            make_rectangle_path(8, -17.5, 11, 35, _st(pants_sh, ink, 1.8), f"{side}_Cuff"),
        ])

    def _foot_sandal(bid: str, side: str, toe_dir: float) -> VectorLayer:
        # Foot is independent_angle=True (world angle ~ 0°, so +X is RIGHT, +Y is DOWN!)
        sx = toe_dir
        return _build_bone_local_layer(f"{side}_Foot_Sandal", bid, [
            # Sandal rubber sole (bottom)
            _vp([(sx * -12, 14), (sx * 24, 14), (sx * 28, 18), (sx * -13, 18)], _st(sandal_sole, ink, 1.8), f"{side}_Sole", tension=0.16),
            # Bare foot & toes resting neatly inside the flip-flop sandal
            _vp([(sx * -8, -4), (sx * 7, -4), (sx * 16, 4), (sx * 26, 11), (sx * 24, 14), (sx * -10, 14)], _st(skin, ink, 1.8), f"{side}_Foot", tension=0.18),
            # Classic V-shaped flip-flop sandal strap!
            _vp([(sx * 2, 14), (sx * 11, 5), (sx * 19, 14)], _st(sandal_strap, ink, 2.6), f"{side}_Strap", closed=False, tension=0.12),
        ])

    # ---------------- Hip & Trousers Pelvis ----------------
    hip_art = _build_bone_local_layer("Hip", "cf_hip", [
        _vp([(-22, -41), (10, -39), (10, 39), (-22, 41), (-24, 6), (-10, 0), (-24, -6)], _st(pants, ink, 2.1), "TrouserPelvis", tension=0.12),
        # Brown knotted waist sash belt
        make_rectangle_path(-1, -39, 14, 78, _st(sash_brown, ink, 1.9), "SashBelt"),
        make_ellipse_path(6, 0, 9.5, 11, _st(sash_brown, ink, 1.9), "SashKnot"),
    ])

    def _sash_tail(bid: str, side: str) -> VectorLayer:
        return _build_bone_local_layer(f"Sash_Tail_{side}", bid, [
            _vp([(0, -5.0), (32, -7.2), (37, 0), (32, 7.2), (0, 5.0)], _st(sash_brown, ink, 1.7), f"SashTail_{side}", tension=0.16),
            _vp([(6, -1.5), (30, -2.5)], _st("#4E3A2D", ink, 1.0), f"SashFold_{side}", closed=False, tension=0.1),
        ])

    # ---------------- Torso (Cream Undershirt + Open Plaid Short-Sleeve Shirt) ----------------
    torso_under = _build_bone_local_layer("Undershirt", "cf_torso", [
        _vp([(-2, -37), (82, -39), (86, -15), (70, 0), (86, 15), (82, 39), (-2, 37)], _st(undershirt, ink, 2.0), "TankTop", tension=0.15),
        _vp([(2, -35), (78, -36), (78, -28), (2, -28)], _st(undershirt_sh, ink, 0, stroke=False), "TankSh", tension=0.08),
    ])

    def _plaid_panel(side: str, y0: float, y1: float) -> VectorLayer:
        ym = 0.5 * (y0 + y1)
        base = _vp([(-6, y0), (80, y0 * 1.04), (92, ym), (86, y1), (-4, y1)], _st(shirt_base, ink, 3.6), f"Shirt_{side}", tension=0.10)
        # Checkered stripes clipped neatly inside the open shirt panel!
        r1 = _vp([(12, y0 - 8), (20, y0 - 8), (20, y1 + 8), (12, y1 + 8)], _st(plaid_red, ink, 0, stroke=False, op="clip"), "R1", tension=0.0, liquid_op="clip")
        r2 = _vp([(46, y0 - 8), (54, y0 - 8), (54, y1 + 8), (46, y1 + 8)], _st(plaid_red, ink, 0, stroke=False, op="clip"), "R2", tension=0.0, liquid_op="clip")
        b1 = _vp([(28, y0 - 8), (38, y0 - 8), (38, y1 + 8), (28, y1 + 8)], _st(plaid_blue, ink, 0, stroke=False, op="clip"), "B1", tension=0.0, liquid_op="clip")
        b2 = _vp([(64, y0 - 8), (74, y0 - 8), (74, y1 + 8), (64, y1 + 8)], _st(plaid_blue, ink, 0, stroke=False, op="clip"), "B2", tension=0.0, liquid_op="clip")
        v1 = _vp([(-8, ym - 4), (96, ym - 4), (96, ym + 4), (-8, ym + 4)], _st(plaid_blue, ink, 0, stroke=False, op="clip"), "V1", tension=0.0, liquid_op="clip")
        v2 = _vp([(-8, y0 + 8), (96, y0 + 8), (96, y0 + 13), (-8, y0 + 13)], _st(plaid_cream, ink, 0, stroke=False, op="clip"), "V2", tension=0.0, liquid_op="clip")
        return _build_bone_local_layer(f"ShirtPanel_{side}", "cf_torso", [base, r1, r2, b1, b2, v1, v2], liquid=True)

    shirt_buttons = _build_bone_local_layer("ShirtButtons", "cf_torso", [
        make_ellipse_path(18, -14.5, 2.0, 2.0, _st("#F5F0E6", ink, 1.0), "BtnR1"),
        make_ellipse_path(44, -14.5, 2.0, 2.0, _st("#F5F0E6", ink, 1.0), "BtnR2"),
        make_ellipse_path(70, -14.5, 2.0, 2.0, _st("#F5F0E6", ink, 1.0), "BtnR3"),
        make_ellipse_path(18, 14.5, 2.0, 2.0, _st("#F5F0E6", ink, 1.0), "BtnL1"),
        make_ellipse_path(44, 14.5, 2.0, 2.0, _st("#F5F0E6", ink, 1.0), "BtnL2"),
        make_ellipse_path(70, 14.5, 2.0, 2.0, _st("#F5F0E6", ink, 1.0), "BtnL3"),
    ])

    # ---------------- Checkered Red-White Krama Scarf ----------------
    krama_neck = _build_bone_local_layer("Krama_Collar", "cf_torso", [
        _vp([(76, -34), (98, -32), (102, 0), (98, 32), (76, 34), (72, 0)], _st(krama_cream, ink, 3.8), "KramaWrap", tension=0.22),
        # Classic red checkered stripes clipped neatly inside collar wrap
        _vp([(72, -24), (104, -24), (104, -14), (72, -14)], _st(krama_red, ink, 0, stroke=False, op="clip"), "KR1", tension=0.0, liquid_op="clip"),
        _vp([(72, -6), (104, -6), (104, 5), (72, 5)], _st(krama_red, ink, 0, stroke=False, op="clip"), "KR2", tension=0.0, liquid_op="clip"),
        _vp([(72, 13), (104, 13), (104, 23), (72, 23)], _st(krama_red, ink, 0, stroke=False, op="clip"), "KR3", tension=0.0, liquid_op="clip"),
        _vp([(80, -36), (89, -36), (89, 36), (80, 36)], _st(krama_red, ink, 0, stroke=False, op="clip"), "KH1", tension=0.0, liquid_op="clip"),
    ], liquid=True)

    def _krama_tail(bid: str, side: str) -> VectorLayer:
        base = _vp([(0, -11), (54, -13), (56, 13), (0, 11)], _st(krama_cream, ink, 3.6), f"KramaTail_{side}", tension=0.14)
        # Signature red vertical stripes on hanging Cambodian krama ends!
        s1 = _vp([(0, -8.5), (58, -9.5), (58, -4.5), (0, -4.5)], _st(krama_red, ink, 0, stroke=False, op="clip"), "KS1", tension=0.0, liquid_op="clip")
        s2 = _vp([(0, -1.5), (58, -1.5), (58, 2.5), (0, 2.5)], _st(krama_red, ink, 0, stroke=False, op="clip"), "KS2", tension=0.0, liquid_op="clip")
        s3 = _vp([(0, 5.5), (58, 5.5), (58, 9.5), (0, 9.5)], _st(krama_red, ink, 0, stroke=False, op="clip"), "KS3", tension=0.0, liquid_op="clip")
        c1 = _vp([(12, -14), (20, -14), (20, 14), (12, 14)], _st(krama_red, ink, 0, stroke=False, op="clip"), "KC1", tension=0.0, liquid_op="clip")
        return _build_bone_local_layer(f"Krama_Tail_{side}", bid, [base, s1, s2, s3, c1], liquid=True)

    # ---------------- Neck & Head ----------------
    neck_art = _build_bone_local_layer("Neck", "cf_neck", [
        make_rectangle_path(-6, -12, 32, 24, _st(skin, ink, 1.9), "Neck"),
        _vp([(12, -12), (24, -12), (24, 12), (12, 12)], _st(skin_sh, ink, 0, stroke=False), "NeckSh", tension=0.12),
    ])

    # Head bone is at neck top, +X goes UP (+74px), +Y goes RIGHT
    head_base = _build_bone_local_layer("HeadBase", "cf_head", [
        # Ears
        make_ellipse_path(28, -28, 10, 7, _st(skin, ink, 1.9), "Ear_R"),
        make_ellipse_path(28, 28, 10, 7, _st(skin, ink, 1.9), "Ear_L"),
        # Back/Side hair peeking out under hat
        _vp([(30, -29), (58, -30), (66, 0), (58, 30), (30, 29)], _st(hair, ink, 1.8), "HairBase", tension=0.22),
        # Face contour (friendly warm rounded jaw)
        _vp([(0, -10), (14, -25), (42, -26), (56, 0), (42, 26), (14, 25), (0, 10)], _st(skin, ink, 2.0), "Face", tension=0.24),
        # Subtle warm cheeks
        make_ellipse_path(22, -16, 4.0, 5.8, _st("#DC8B6E", ink, 0, stroke=False), "Cheek_R"),
        make_ellipse_path(22, 16, 4.0, 5.8, _st("#DC8B6E", ink, 0, stroke=False), "Cheek_L"),
        # Clean nose line
        _vp([(29, 0), (20, -2.5), (18, 2.5)], _st(skin_sh, ink, 1.8), "Nose", closed=False, tension=0.25),
        # Dark hair bangs peeking below straw hat brim
        _vp([(44, -25), (58, -26), (62, 0), (58, 26), (44, 25), (49, 12), (44, 0), (49, -12)], _st(hair, ink, 1.7), "HairBangs", tension=0.18),
    ])

    # ---------------- 6-State Eye Expression SwitchLayer ----------------
    def _eye_pair(pupil_r: float = 3.2, sclera_h: float = 5.5, brow_l: tuple[float, float] = (40, 41), brow_r: tuple[float, float] = (40, 41), tears: bool = False) -> list[VectorLayer]:
        parts: list[VectorLayer] = [
            VectorLayer(name="Whites", paths=[
                make_ellipse_path(31, -12, sclera_h, 5.2, _st("#FFFFFF", ink, 1.5), "W_R"),
                make_ellipse_path(31, 12, sclera_h, 5.2, _st("#FFFFFF", ink, 1.5), "W_L"),
                make_ellipse_path(30.5, -12, pupil_r, pupil_r, _st("#1F1916", ink, 0, stroke=False), "P_R"),
                make_ellipse_path(30.5, 12, pupil_r, pupil_r, _st("#1F1916", ink, 0, stroke=False), "P_L"),
                make_ellipse_path(32.5, -10.5, 1.3, 1.3, _st("#FFFFFF", ink, 0, stroke=False), "H_R"),
                make_ellipse_path(32.5, 13.5, 1.3, 1.3, _st("#FFFFFF", ink, 0, stroke=False), "H_L"),
            ]),
            VectorLayer(name="Brows", paths=[
                _vp([(brow_r[0], -18), (brow_r[1], -6)], _st(hair, hair, 3.0), "BR_R", closed=False, tension=0.1),
                _vp([(brow_l[1], 6), (brow_l[0], 18)], _st(hair, hair, 3.0), "BR_L", closed=False, tension=0.1),
            ]),
        ]
        if tears:
            parts.append(VectorLayer(name="Tears", paths=[
                make_ellipse_path(22, -16, 4.5, 2.5, _st("#60A5FA", "#2563EB", 1.1), "Tear_R"),
                make_ellipse_path(21, 16, 4.5, 2.5, _st("#60A5FA", "#2563EB", 1.1), "Tear_L"),
            ]))
        return parts

    ey_neutral = GroupLayer(name="Neutral", children=_eye_pair(3.1, 4.8, (40, 41), (40, 41)))
    ey_happy = GroupLayer(name="Happy Smile", children=[
        VectorLayer(name="HappyArcs", paths=[
            _vp([(29, -17), (34, -12), (29, -7)], _st(ink, ink, 2.4), "H_R", closed=False, tension=0.35),
            _vp([(29, 7), (34, 12), (29, 17)], _st(ink, ink, 2.4), "H_L", closed=False, tension=0.35),
            _vp([(42, -18), (44, -6)], _st(hair, hair, 2.8), "BR_R", closed=False, tension=0.1),
            _vp([(44, 6), (42, 18)], _st(hair, hair, 2.8), "BR_L", closed=False, tension=0.1),
        ]),
    ])
    ey_surprised = GroupLayer(name="Surprised", children=_eye_pair(2.1, 6.8, (45, 47), (45, 47)))
    ey_angry = GroupLayer(name="Angry / Focused", children=_eye_pair(3.0, 4.2, (43, 36), (43, 36)))
    ey_sad = GroupLayer(name="Sad / Crying", children=_eye_pair(3.2, 4.8, (37, 43), (37, 43), tears=True))
    ey_closed = GroupLayer(name="Eyes Closed", children=[
        VectorLayer(name="ClosedLines", paths=[
            _vp([(31, -17), (29, -12), (31, -7)], _st(ink, ink, 2.2), "C_R", closed=False, tension=0.3),
            _vp([(31, 7), (29, 12), (31, 17)], _st(ink, ink, 2.2), "C_L", closed=False, tension=0.3),
            _vp([(40, -18), (41, -6)], _st(hair, hair, 2.8), "BR_R", closed=False, tension=0.1),
            _vp([(41, 6), (40, 18)], _st(hair, hair, 2.8), "BR_L", closed=False, tension=0.1),
        ]),
    ])
    eyes_switch = SwitchLayer(name="Eyes Switch", bound_bone_id="cf_head")
    eyes_switch.children = [ey_neutral, ey_happy, ey_surprised, ey_angry, ey_sad, ey_closed]
    eyes_switch.active_child_track.default_value = ey_neutral.id

    # ---------------- 7-State Lip-Sync Viseme SwitchLayer ----------------
    m_closed = VectorLayer(name="Closed (Rest)", paths=[
        _vp([(12, -8), (10, 0), (12, 8)], _st(ink, ink, 2.2), "M_Closed", closed=False, tension=0.35),
    ])
    m_slight = VectorLayer(name="Slight Open", paths=[
        _vp([(13, -8.5), (9, 0), (13, 8.5), (14, 0)], _st("#7C2D2D", ink, 1.8), "M_Sl", tension=0.28),
        make_rectangle_path(12, -5.5, 1.8, 11.0, _st("#FFFFFF", ink, 0, stroke=False), "Teeth"),
    ])
    m_ao = VectorLayer(name="A / O", paths=[
        make_ellipse_path(11, 0, 7.2, 6.2, _st("#6B1E24", ink, 1.9), "M_AO"),
        make_ellipse_path(6.5, 0, 2.8, 4.2, _st("#D96B70", ink, 0, stroke=False), "Tongue"),
        make_rectangle_path(14.5, -4.5, 2.0, 9.0, _st("#FFFFFF", ink, 0, stroke=False), "Teeth"),
    ])
    m_ei = VectorLayer(name="E / I", paths=[
        _vp([(13, -10), (7.5, -8), (7.5, 8), (13, 10)], _st("#6B1E24", ink, 1.9), "M_EI", tension=0.22),
        make_rectangle_path(10.5, -7.8, 2.4, 15.6, _st("#FFFFFF", ink, 0, stroke=False), "TeethTop"),
        make_rectangle_path(7.8, -7.2, 1.8, 14.4, _st("#F1F5F9", ink, 0, stroke=False), "TeethBot"),
    ])
    m_uw = VectorLayer(name="U / W", paths=[
        make_ellipse_path(11, 0, 4.2, 3.8, _st("#6B1E24", ink, 2.0), "M_UW"),
    ])
    m_mbp = VectorLayer(name="M / B / P", paths=[
        _vp([(11, -9.5), (10.8, 0), (11, 9.5)], _st(ink, ink, 2.8), "M_MBP", closed=False, tension=0.15),
    ])
    m_fv = VectorLayer(name="F / V", paths=[
        _vp([(13, -8), (9.5, 0), (13, 8)], _st("#8B3A3A", ink, 1.9), "M_FV", tension=0.22),
        make_rectangle_path(10.6, -5.0, 2.2, 10.0, _st("#FFFFFF", ink, 0.8), "TeethTop"),
    ])
    mouth_switch = SwitchLayer(name="Mouth Switch (Visemes)", bound_bone_id="cf_head")
    mouth_switch.children = [m_closed, m_slight, m_ao, m_ei, m_uw, m_mbp, m_fv]
    mouth_switch.active_child_track.default_value = m_closed.id

    # ---------------- Woven Straw Hat (Independent Bone!) ----------------
    # Hat bone starts at Head x=-16 -> WAIT: Head length is 74, so Hat base at Head tip -> x=58 from Head base
    b_hat.position = Vec2(-16.0, 0.0)
    hat_art = _build_bone_local_layer("StrawHat", "cf_hat", [
        # Wide brim underside shadow
        make_ellipse_path(-2, 0, 12, 62, _st("#B59E6E", ink, 2.0), "BrimUnder"),
        # Wide woven straw brim top
        _vp([(-1, -63), (10, -34), (11, 0), (10, 34), (-1, 63), (-6, 30), (-7, 0), (-6, -30)], _st(hat_straw, ink, 2.1), "BrimTop", tension=0.22),
        # Tapered woven crown
        _vp([(6, -28), (38, -22), (42, 0), (38, 22), (6, 28)], _st(hat_straw, ink, 2.1), "Crown", tension=0.18),
        # Warm sunlit crown highlight
        _vp([(14, -20), (35, -15), (37, -4), (14, -5)], _st(hat_hi, ink, 0, stroke=False), "CrownHi", tension=0.18),
        # Dark brown fabric hat band
        _vp([(6, -27.5), (14, -26.5), (14, 26.5), (6, 27.5)], _st(hat_band, ink, 1.8), "HatBand", tension=0.12),
        # Subtle woven straw ribs
        _vp([(14, -14), (36, -11)], _st("#A8905E", ink, 1.0), "Rib1", closed=False, tension=0.1),
        _vp([(14, 0), (39, 0)], _st("#A8905E", ink, 1.0), "Rib2", closed=False, tension=0.1),
        _vp([(14, 14), (36, 11)], _st("#A8905E", ink, 1.0), "Rib3", closed=False, tension=0.1),
    ])

    # Assemble clean back-to-front draw order
    rig.children = [
        # Legs & sandals (back behind hip sash)
        _thigh("cf_r_thigh", "R"),
        _shin("cf_r_shin", "R"),
        _foot_sandal("cf_r_foot", "R", -1.0),
        _thigh("cf_l_thigh", "L"),
        _shin("cf_l_shin", "L"),
        _foot_sandal("cf_l_foot", "L", 1.0),
        # Torso & clothes
        hip_art,
        torso_under,
        _plaid_panel("R", -41.0, -13.0),
        _plaid_panel("L", 13.0, 41.0),
        shirt_buttons,
        # Hanging waist sash tails
        _sash_tail("cf_sash_r", "R"),
        _sash_tail("cf_sash_l", "L"),
        # Neck & krama scarf
        neck_art,
        _krama_tail("cf_krama_r", "R"),
        _krama_tail("cf_krama_l", "L"),
        krama_neck,
        # Arms (on top of shirt shoulders)
        _arm_upper("cf_r_uarm", "R"),
        _forearm("cf_r_farm", "R"),
        _hand("cf_r_hand", "R", 1.0),
        _arm_upper("cf_l_uarm", "L"),
        _forearm("cf_l_farm", "L"),
        _hand("cf_l_hand", "L", -1.0),
        # Head, facial switches & straw hat
        head_base,
        eyes_switch,
        mouth_switch,
        hat_art,
    ]

    if with_physics:
        apply_physics_preset(
            rig,
            ["cf_krama_l", "cf_krama_r", "cf_sash_l", "cf_sash_r"],
            "cape",
            include_children=False,
        )

    return rig
