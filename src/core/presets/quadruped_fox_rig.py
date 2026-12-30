"""Detailed 1-Click Seamless Flexi-Skinned Red Fox Quadruped Rig Template.

Pure Python (zero PySide6 imports — complies with AGENTS.md).
Uses **continuous organic Bezier skins** deformed by smooth Linear Blend Skinning
(`bone_weights`) + `liquid_shapes_enabled` clipping for belly/ruff/socks/tail-tip:
- ZERO sausage rings, ZERO knee balls, ZERO broken outlines when Spine/Tail/Legs bend!
- 2-segment spine (`Pelvis -> Spine_1 -> Spine_2 -> Neck -> Head -> Jaw`)
- 4 complete 3-segment legs (`Thigh -> Shin -> Paw` x 4 = 12 leg bones + 4 IK targets!)
- 3-segment fluffy sweeping fox brush tail (`Tail_1 -> Tail_2 -> Tail_3`)
- Fluffy Tail & Soft Ear bone dynamics pre-configured
- Centered Smart Bone Spine Dial (`Smart_Spine_Arch`: Coil <-> Extend)
"""
from __future__ import annotations

import math

from src.core.math.vec2 import Vec2
from src.core.model.layers import BoneLayer, VectorLayer
from src.core.model.shapes import VectorPath, VectorPoint, make_ellipse_path
from src.core.model.types import ShapeStyle
from src.core.presets.creature_rigs import _RigBuilder, _poly, _st
from src.core.rigging.rig_tools import (
    apply_physics_preset,
    assign_smooth_chain_weights,
    create_smart_spine_dial,
    scale_hex_color,
)


def _smooth_vp(
    pts: list[tuple[float, float]],
    style: ShapeStyle,
    name: str,
    *,
    closed: bool = True,
    tension: float = 0.24,
    liquid_op: str = "union",
) -> VectorPath:
    """Create a smooth organic cubic-Bezier path from character-space points."""
    vp = VectorPath(
        name=name,
        closed=closed,
        style=style,
        liquid_op=liquid_op,
        points=[VectorPoint(Vec2(float(x), float(y))) for x, y in pts],
    )
    n = len(vp.points)
    if n < 2:
        return vp
    for i in range(n):
        if closed:
            pp = vp.points[(i - 1) % n].pos
            pn = vp.points[(i + 1) % n].pos
            tan = (pn - pp) * tension
            vp.points[i].handle_in = vp.points[i].pos - tan
            vp.points[i].handle_out = vp.points[i].pos + tan
        elif i == 0:
            tan = (vp.points[1].pos - vp.points[0].pos) * tension
            vp.points[i].handle_out = vp.points[0].pos + tan
        elif i == n - 1:
            tan = (vp.points[n - 1].pos - vp.points[n - 2].pos) * tension
            vp.points[i].handle_in = vp.points[n - 1].pos - tan
        else:
            tan = (vp.points[i + 1].pos - vp.points[i - 1].pos) * tension
            vp.points[i].handle_in = vp.points[i].pos - tan
            vp.points[i].handle_out = vp.points[i].pos + tan
    return vp


def _tapered_leg_silhouette(
    hip: tuple[float, float],
    knee: tuple[float, float],
    ankle: tuple[float, float],
    toe: tuple[float, float],
    widths: tuple[float, float, float, float],
    style: ShapeStyle,
    name: str,
) -> VectorPath:
    """Build ONE continuous organic leg contour from hip -> knee/hock -> ankle -> paw."""
    chain = [hip, knee, ankle, toe]
    left: list[tuple[float, float]] = []
    right: list[tuple[float, float]] = []
    for i, p in enumerate(chain):
        p_prev = chain[max(0, i - 1)]
        p_next = chain[min(len(chain) - 1, i + 1)]
        dx, dy = p_next[0] - p_prev[0], p_next[1] - p_prev[1]
        L = max(1e-4, math.hypot(dx, dy))
        nx, ny = -dy / L, dx / L
        hw = widths[i] * 0.5
        left.append((p[0] + nx * hw, p[1] + ny * hw))
        right.append((p[0] - nx * hw, p[1] - ny * hw))
    # Rounded hip cap & soft padded fox paw (left=back/sole -> toe_sole -> toe_tip -> paw_top -> right=front!)
    hip_cap = (hip[0], hip[1] - widths[0] * 0.42)
    toe_sole = (ankle[0] + 4.0, toe[1] + 5.5)
    toe_tip = (toe[0] + 8.0, toe[1] + 2.0)
    paw_top = (toe[0] + 4.0, toe[1] - 4.5)
    return _smooth_vp(
        [hip_cap] + left + [toe_sole, toe_tip, paw_top] + list(reversed(right)),
        style,
        name,
        tension=0.22,
    )


def build_rig_red_fox(
    x: float = 640.0,
    y: float = 470.0,
    *,
    with_smart_dial: bool = True,
    with_ik_targets: bool = True,
    with_physics: bool = True,
    with_patches: bool = True,  # kept for API compatibility (skins are now seamless!)
) -> BoneLayer:
    """Build a continuous Flexi-Skinned Red Fox quadruped rig (zero sausage seams!)."""
    rb = _RigBuilder("🦊 កញ្ជ្រោងក្រហម (Red Fox Rig)", x, y)

    # Facing RIGHT (+X): Pelvis at (-48, 0), Chest at (+56, -8), Ground at y = +94
    b_pelvis = rb.add_bone("Pelvis", None, (-48, 0), (-12, -4), "#F59E0B")
    b_spine1 = rb.add_bone("Spine_1", b_pelvis, (-12, -4), (24, -8), "#F59E0B")
    b_spine2 = rb.add_bone("Spine_2", b_spine1, (24, -8), (62, -10), "#FBBF24")
    b_neck = rb.add_bone("Neck", b_spine2, (62, -10), (88, -38), "#FDE047")
    b_head = rb.add_bone("Head", b_neck, (88, -38), (138, -34), "#FDE047")
    b_jaw = rb.add_bone("Jaw", b_head, (108, -26), (138, -18), "#FB7185")

    b_ear_far = rb.add_bone("Ear_Far", b_head, (104, -48), (118, -90), "#B45309")
    b_ear_near = rb.add_bone("Ear_Near", b_head, (90, -48), (94, -94), "#EA580C")

    # 3-segment fluffy sweeping fox brush tail
    b_tail1 = rb.add_bone("Tail_1", b_pelvis, (-50, -4), (-92, -12), "#F97316")
    b_tail2 = rb.add_bone("Tail_2", b_tail1, (-92, -12), (-138, -6), "#FB923C")
    b_tail3 = rb.add_bone("Tail_3", b_tail2, (-138, -6), (-188, 10), "#FEF3C7")

    # 4 complete 3-segment legs (Thigh -> Shin -> Paw)
    b_thigh_bf = rb.add_bone("Thigh_B_Far", b_pelvis, (-48, 8), (-66, 48), "#059669")
    b_shin_bf = rb.add_bone("Shin_B_Far", b_thigh_bf, (-66, 48), (-50, 86), "#047857")
    b_paw_bf = rb.add_bone("Paw_B_Far", b_shin_bf, (-50, 86), (-32, 90), "#065F46")

    b_thigh_ff = rb.add_bone("Thigh_F_Far", b_spine2, (48, 8), (44, 48), "#0284C7")
    b_shin_ff = rb.add_bone("Shin_F_Far", b_thigh_ff, (44, 48), (52, 86), "#0369A1")
    b_paw_ff = rb.add_bone("Paw_F_Far", b_shin_ff, (52, 86), (70, 90), "#075985")

    b_thigh_bn = rb.add_bone("Thigh_B_Near", b_pelvis, (-36, 10), (-54, 52), "#34D399")
    b_shin_bn = rb.add_bone("Shin_B_Near", b_thigh_bn, (-54, 52), (-38, 90), "#10B981")
    b_paw_bn = rb.add_bone("Paw_B_Near", b_shin_bn, (-38, 90), (-18, 94), "#6EE7B7")

    b_thigh_fn = rb.add_bone("Thigh_F_Near", b_spine2, (58, 10), (54, 52), "#38BDF8")
    b_shin_fn = rb.add_bone("Shin_F_Near", b_thigh_fn, (54, 52), (62, 90), "#0EA5E9")
    b_paw_fn = rb.add_bone("Paw_F_Near", b_shin_fn, (62, 90), (82, 94), "#7DD3FC")

    if with_ik_targets:
        rb.add_target("Target_B_Far", b_shin_bf, b_paw_bf, bend_dir=-1, length=20.0)
        rb.add_target("Target_F_Far", b_shin_ff, b_paw_ff, bend_dir=1, length=20.0)
        rb.add_target("Target_B_Near", b_shin_bn, b_paw_bn, bend_dir=-1, length=20.0)
        rb.add_target("Target_F_Near", b_shin_fn, b_paw_fn, bend_dir=1, length=20.0)

    # Fox cel-shaded color palette (2x stroke on liquid base because clip layers cover inner half)
    ink = "#2D1810"
    fox_hex = "#E26122"
    fox_sh = "#C14712"
    fox_hi = "#F59342"
    fox_far_hex = scale_hex_color(fox_hex, 0.78)
    cream_hex = "#FFF4DC"
    sock_hex = "#362520"
    sock_far_hex = scale_hex_color(sock_hex, 0.80)

    st_skin_out = _st(fox_hex, ink, 4.4)
    st_skin_far_out = _st(fox_far_hex, ink, 4.0)
    st_fur_hi = _st(fox_hi, ink, 0.0, stroke_on=False)
    st_fur_sh = _st(fox_sh, ink, 0.0, stroke_on=False)
    st_cream = _st(cream_hex, ink, 0.0, stroke_on=False)
    st_cream_out = _st(cream_hex, ink, 2.2)
    st_sock = _st(sock_hex, ink, 0.0, stroke_on=False)
    st_sock_far = _st(sock_far_hex, ink, 0.0, stroke_on=False)
    st_fur = _st(fox_hex, ink, 2.3)
    st_fur_far = _st(fox_far_hex, ink, 2.1)

    # Temporarily build BoneLayer so Flexi-Bind weights resolve in exact rest pose space
    rig = rb.build()

    def _add_skinned_layer(
        name: str,
        paths: list[VectorPath],
        chain_bones: list,
        *,
        soft_radius: float = 20.0,
        liquid: bool = True,
    ) -> VectorLayer:
        assign_smooth_chain_weights(
            paths,
            rig,
            [b.id for b in chain_bones],
            soft_radius=soft_radius,
            max_influences=3,
        )
        vl = VectorLayer(
            name=name,
            bound_bone_id=None,
            liquid_shapes_enabled=liquid,
            paths=paths,
        )
        return vl

    # 1. Seamless Far Back Leg (ONE continuous flowing silhouette + clipped dark sock!)
    leg_bf_paths = [
        _tapered_leg_silhouette((-48, 8), (-66, 48), (-50, 86), (-32, 90), (30, 18, 12, 11), st_skin_far_out, "LegBF_Base"),
        _smooth_vp([(-82, 46), (-20, 44), (-16, 102), (-84, 102)], st_sock_far, "LegBF_Sock", liquid_op="clip"),
    ]
    vl_leg_bf = _add_skinned_layer("Leg_B_Far_Skin", leg_bf_paths, [b_pelvis, b_thigh_bf, b_shin_bf, b_paw_bf], soft_radius=16.0)

    # 2. Seamless Far Front Leg
    leg_ff_paths = [
        _tapered_leg_silhouette((48, 8), (44, 48), (52, 86), (70, 90), (24, 15, 11, 11), st_skin_far_out, "LegFF_Base"),
        _smooth_vp([(26, 44), (84, 44), (86, 102), (24, 102)], st_sock_far, "LegFF_Sock", liquid_op="clip"),
    ]
    vl_leg_ff = _add_skinned_layer("Leg_F_Far_Skin", leg_ff_paths, [b_spine2, b_thigh_ff, b_shin_ff, b_paw_ff], soft_radius=16.0)

    # 3. Seamless Fluffy Fox Brush Tail (ONE continuous curved brush + clipped white jagged fur tip!)
    tail_paths = [
        _smooth_vp(
            [
                (-46, -12), (-74, -24), (-114, -30), (-154, -24), (-198, 12),
                (-166, 26), (-124, 22), (-82, 14), (-48, 4),
            ],
            st_skin_out,
            "Tail_Silhouette",
            tension=0.22,
        ),
        # Lower shadow band along brush underside
        _smooth_vp(
            [(-44, 0), (-90, 4), (-136, 10), (-168, 22), (-156, 36), (-86, 28), (-42, 14)],
            st_fur_sh,
            "Tail_Shadow",
            liquid_op="clip",
        ),
        # Warm sunlit fur crest
        _smooth_vp(
            [(-56, -24), (-100, -32), (-142, -26), (-146, -12), (-102, -14), (-58, -10)],
            st_fur_hi,
            "Tail_Highlight",
            liquid_op="clip",
        ),
        # Iconic fluffy white fox tail tip with organic fur zig-zag edge clipped smoothly inside contour!
        VectorPath(
            name="Tail_WhiteTip",
            closed=True,
            style=st_cream,
            liquid_op="clip",
            points=[
                VectorPoint(Vec2(x, y))
                for x, y in [
                    (-142, -32), (-212, -24), (-218, 42), (-144, 34),
                    (-154, 16), (-138, 6), (-152, -4), (-136, -16),
                ]
            ],
        ),
    ]
    vl_tail = _add_skinned_layer("Tail_Skin", tail_paths, [b_pelvis, b_tail1, b_tail2, b_tail3], soft_radius=22.0)

    # 4. Seamless Continuous Torso + Neck (ONE continuous living fox body, ZERO sausage ovals!)
    body_paths = [
        _smooth_vp(
            [
                (-60, -2), (-46, -26), (-12, -30), (26, -32), (62, -28),
                (76, -42), (96, -44), (96, -22), (82, 8), (64, 24),
                (26, 22), (-12, 20), (-44, 22), (-60, 12),
            ],
            st_skin_out,
            "Body_Silhouette",
            tension=0.20,
        ),
        # Warm sunlit ridge along spine & shoulders
        _smooth_vp(
            [(-52, -18), (-16, -32), (26, -34), (66, -28), (72, -16), (26, -18), (-14, -16), (-48, -10)],
            st_fur_hi,
            "Body_SunHighlight",
            liquid_op="clip",
        ),
        # Soft shaded flank underside
        _smooth_vp(
            [(-58, 4), (-20, 6), (24, 6), (60, 8), (68, 22), (-54, 24)],
            st_fur_sh,
            "Body_FlankShade",
            liquid_op="clip",
        ),
        # Smooth fluffy cream belly + sweeping chest/throat ruff clipped cleanly inside torso!
        _smooth_vp(
            [(-44, 10), (-12, 8), (26, 8), (54, 2), (76, -22), (96, -36), (104, 14), (72, 34), (-44, 32)],
            st_cream,
            "Body_CreamBellyRuff",
            tension=0.22,
            liquid_op="clip",
        ),
    ]
    vl_body = _add_skinned_layer("Body_Skin", body_paths, [b_pelvis, b_spine1, b_spine2, b_neck], soft_radius=24.0)

    # 5. Seamless Near Back Leg (continuous flowing thigh -> hock -> ankle -> paw!)
    leg_bn_paths = [
        _tapered_leg_silhouette((-36, 10), (-54, 52), (-38, 90), (-18, 94), (34, 19, 13, 12), st_skin_out, "LegBN_Base"),
        _smooth_vp([(-70, 50), (-6, 48), (-2, 106), (-74, 106)], st_sock, "LegBN_Sock", liquid_op="clip"),
        _smooth_vp([(-44, 8), (-28, 12), (-36, 40), (-48, 36)], st_fur_hi, "LegBN_Hi", liquid_op="clip"),
    ]
    vl_leg_bn = _add_skinned_layer("Leg_B_Near_Skin", leg_bn_paths, [b_pelvis, b_thigh_bn, b_shin_bn, b_paw_bn], soft_radius=16.0)

    # 6. Seamless Near Front Leg
    leg_fn_paths = [
        _tapered_leg_silhouette((58, 10), (54, 52), (62, 90), (82, 94), (26, 16, 12, 12), st_skin_out, "LegFN_Base"),
        _smooth_vp([(36, 48), (96, 48), (98, 106), (34, 106)], st_sock, "LegFN_Sock", liquid_op="clip"),
        _smooth_vp([(56, 8), (68, 10), (64, 38), (54, 38)], st_fur_hi, "LegFN_Hi", liquid_op="clip"),
    ]
    vl_leg_fn = _add_skinned_layer("Leg_F_Near_Skin", leg_fn_paths, [b_spine2, b_thigh_fn, b_shin_fn, b_paw_fn], soft_radius=16.0)

    # 7. Crisp Head, Far Ear, Jaw & Near Ear (rigidly attached to head/ear/jaw for snappy expressions)
    def _rigid_part(name: str, bone, paths: list[VectorPath]) -> VectorLayer:
        tmp = _RigBuilder(name, 0, 0)
        tmp._world = dict(rb._world)
        return tmp.add_part(name, bone, paths)

    vl_ear_far = _rigid_part("Ear_Far", b_ear_far, [
        _poly([(96, -46), (118, -94), (120, -48)], st_fur_far, "EarFarOuter"),
        _poly([(109, -76), (118, -94), (119, -74)], _st(sock_far_hex, ink, 1.8), "EarFarTip"),
    ])
    vl_jaw = _rigid_part("Jaw_Chin", b_jaw, [
        _smooth_vp([(98, -28), (138, -24), (144, -19), (118, -14), (96, -20)], st_cream_out, "LowerJaw", tension=0.18),
    ])
    vl_head = _rigid_part("Head", b_head, [
        _smooth_vp(
            [(78, -36), (88, -56), (114, -52), (154, -30), (148, -22), (108, -18), (82, -22)],
            st_fur,
            "HeadSkullSnout",
            tension=0.22,
        ),
        _smooth_vp([(80, -32), (106, -34), (128, -25), (106, -17), (80, -22)], st_cream, "CheekFluff", tension=0.22),
        make_ellipse_path(106, -45, 16, 5.5, st_fur_hi, "BrowHi"),
        make_ellipse_path(154, -29, 7.0, 5.2, _st("#1C1412", "#0D0908", 1.2), "Nose"),
        make_ellipse_path(152, -31, 2.2, 1.4, _st("#FFFFFF", stroke_on=False), "NoseHi"),
        make_ellipse_path(112, -39, 6.2, 6.8, _st("#FFFDF8", ink, 1.6), "EyeWhite"),
        make_ellipse_path(113.5, -39, 3.8, 4.4, _st("#B45309", "#1C1412", 1.0), "Iris"),
        make_ellipse_path(114.2, -39, 2.0, 3.2, _st("#120D0C", stroke_on=False), "Pupil"),
        make_ellipse_path(112.2, -41.2, 1.6, 1.6, _st("#FFFFFF", stroke_on=False), "Catchlight"),
    ])
    vl_ear_near = _rigid_part("Ear_Near", b_ear_near, [
        _poly([(78, -46), (94, -98), (106, -48)], st_fur, "EarNearOuter"),
        _poly([(84, -50), (94, -84), (100, -52)], _st(cream_hex, stroke_on=False), "EarNearInner"),
        _poly([(88, -76), (94, -98), (100, -76)], _st(sock_hex, ink, 1.8), "EarNearTip"),
    ])

    # Assemble clean back-to-front draw order
    rig.children = [
        vl_leg_bf,
        vl_leg_ff,
        vl_tail,
        vl_body,
        vl_leg_bn,
        vl_leg_fn,
        vl_ear_far,
        vl_jaw,
        vl_head,
        vl_ear_near,
    ]

    if with_physics:
        apply_physics_preset(rig, [b_tail1.id], "fluffy_tail", include_children=True)
        apply_physics_preset(rig, [b_ear_near.id, b_ear_far.id], "soft_ear", include_children=False)
    if with_smart_dial:
        create_smart_spine_dial(rig, dial_name="Smart_Spine_Arch")

    return rig
