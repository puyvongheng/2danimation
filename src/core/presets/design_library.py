"""Built-in Motion Design Library: Vector Icons, UI Component Templates, Transitions, & Color Themes.

Zero PySide6 imports — pure Python + Core Model types.
"""
from __future__ import annotations

import math

from src.core.math.vec2 import Vec2
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import GroupLayer, Layer, TextLayer, VectorLayer
from src.core.model.shapes import (
    VectorPath,
    VectorPoint,
    make_arrow_path,
    make_ellipse_path,
    make_rectangle_path,
    make_star_path,
)
from src.core.model.types import InterpolationType, ShapeStyle


COLOR_THEMES: dict[str, dict[str, str]] = {
    "neon_cyber": {
        "name": "Neon Cyber Dark",
        "bg": "#060B18",
        "card_bg": "#111B33",
        "card_bg2": "#1A294B",
        "accent": "#38BDF8",
        "accent2": "#A855F7",
        "text": "#F8FAFC",
        "muted": "#CBD5E1",
    },
    "khmer_gold": {
        "name": "Khmer Royal Gold",
        "bg": "#120D08",
        "card_bg": "#21180E",
        "card_bg2": "#352617",
        "accent": "#F59E0B",
        "accent2": "#FDE047",
        "text": "#FFFBEB",
        "muted": "#FDE68A",
    },
    "frosted_light": {
        "name": "Modern Frosted Light",
        "bg": "#EEF2F7",
        "card_bg": "#FFFFFF",
        "card_bg2": "#F8FAFC",
        "accent": "#2563EB",
        "accent2": "#06B6D4",
        "text": "#0F172A",
        "muted": "#475569",
    },
    "sunset_pro": {
        "name": "Sunset Motion Pro",
        "bg": "#140914",
        "card_bg": "#261228",
        "card_bg2": "#3B193D",
        "accent": "#F43F5E",
        "accent2": "#FB923C",
        "text": "#FFF1F2",
        "muted": "#FECDD3",
    },
    "emerald_tech": {
        "name": "Emerald Studio",
        "bg": "#051411",
        "card_bg": "#0B241E",
        "card_bg2": "#12382E",
        "accent": "#10B981",
        "accent2": "#34D399",
        "text": "#ECFDF5",
        "muted": "#A7F3D0",
    },
    "candy_pop": {
        "name": "Candy Pop Clean",
        "bg": "#0F1028",
        "card_bg": "#1C1E46",
        "card_bg2": "#2A2D64",
        "accent": "#EC4899",
        "accent2": "#38BDF8",
        "text": "#FFFFFF",
        "muted": "#E2E8F0",
    },
}


VECTOR_ICON_CATALOG: list[tuple[str, str]] = [
    ("arrow_right", "Arrow ➔"),
    ("star", "Star ★"),
    ("play", "Play ▶"),
    ("check", "Check ✓"),
    ("heart", "Heart ♥"),
    ("bolt", "Bolt ⚡"),
    ("sparkle", "Sparkle ✦"),
    ("bell", "Bell 🔔"),
    ("camera", "Camera 📷"),
    ("gear", "Gear ⚙"),
    ("home", "Home 🏠"),
    ("chart", "Chart 📊"),
    ("cloud", "Cloud ☁"),
    ("lock", "Lock 🔒"),
    ("user", "User 👤"),
    ("target", "Target ◎"),
]


DESIGN_PRESET_CATALOG: list[tuple[str, str, str]] = [
    ("glass_card", "Glass Card (កាតកញ្ចក់)", "Clip-frame frosted card with gradient & Khmer/EN title"),
    ("lower_third", "Lower Third (ស្លាកឈ្មោះ)", "Animated broadcast name & subtitle reveal bar"),
    ("callout_badge", "Callout Badge (ស្លាកបង្ហាញ)", "Animated pointer pill badge with glow"),
    ("progress_bar", "Progress Bar (របារភាគរយ)", "Animated 0% -> 100% glowing bar"),
    ("bar_chart", "Bar Chart (ក្រាហ្វសសរ)", "Animated 4-bar growing infographic chart"),
    ("counter_card", "KPI Card (កាតស្ថិតិ)", "Modern milestone stat card with pop entrance"),
    ("scene_wipe", "Scene Wipe Transition", "Full-stage diagonal animated color wipe"),
]


def _poly_path(name: str, pts_xy: list[tuple[float, float]], style: ShapeStyle, closed: bool = True) -> VectorPath:
    return VectorPath(name=name, points=[VectorPoint(Vec2(x, y)) for x, y in pts_xy], closed=closed, style=style)


def build_vector_icon_layer(
    icon_id: str,
    cx: float = 640.0,
    cy: float = 360.0,
    size: float = 110.0,
    color: str = "#38BDF8",
) -> VectorLayer:
    """Create a crisp scalable VectorLayer icon centered at (cx, cy)."""
    r = max(12.0, size * 0.5)
    fill_st = ShapeStyle(fill_color=color, stroke_color="#FFFFFF", stroke_width=2.5, gradient_enabled=True, gradient_color2="#A855F7")
    stroke_st = ShapeStyle(fill_enabled=False, stroke_color=color, stroke_width=max(4.0, size * 0.1))
    paths: list[VectorPath] = []
    label = next((lbl for iid, lbl in VECTOR_ICON_CATALOG if iid == icon_id), icon_id.title())

    if icon_id == "arrow_right":
        paths.append(make_arrow_path(cx - r, cy - r * 0.55, r * 2.0, r * 1.1, style=fill_st))
    elif icon_id == "star":
        paths.append(make_star_path(cx, cy, r, r, spikes=5, inner_ratio=0.44, style=fill_st))
    elif icon_id == "sparkle":
        paths.append(make_star_path(cx, cy, r, r, spikes=4, inner_ratio=0.24, style=fill_st))
    elif icon_id == "play":
        paths.append(_poly_path("PlayTri", [(cx - r * 0.55, cy - r * 0.72), (cx + r * 0.78, cy), (cx - r * 0.55, cy + r * 0.72)], fill_st))
    elif icon_id == "check":
        paths.append(_poly_path("CheckMark", [(cx - r * 0.68, cy + r * 0.05), (cx - r * 0.18, cy + r * 0.55), (cx + r * 0.72, cy - r * 0.55)], stroke_st, closed=False))
    elif icon_id == "heart":
        pts = [
            VectorPoint(Vec2(cx, cy + r * 0.82)),
            VectorPoint(Vec2(cx - r * 0.92, cy - r * 0.08), handle_in=Vec2(cx - r * 0.5, cy + r * 0.45), handle_out=Vec2(cx - r * 1.0, cy - r * 0.62)),
            VectorPoint(Vec2(cx, cy - r * 0.36), handle_in=Vec2(cx - r * 0.35, cy - r * 0.85), handle_out=Vec2(cx + r * 0.35, cy - r * 0.85)),
            VectorPoint(Vec2(cx + r * 0.92, cy - r * 0.08), handle_in=Vec2(cx + r * 1.0, cy - r * 0.62), handle_out=Vec2(cx + r * 0.5, cy + r * 0.45)),
        ]
        paths.append(VectorPath(name="Heart", points=pts, closed=True, style=fill_st))
    elif icon_id == "bolt":
        paths.append(_poly_path("Bolt", [
            (cx + r * 0.15, cy - r * 0.9), (cx - r * 0.55, cy + r * 0.08),
            (cx - r * 0.02, cy + r * 0.08), (cx - r * 0.20, cy + r * 0.92),
            (cx + r * 0.60, cy - r * 0.08), (cx + r * 0.04, cy - r * 0.08),
        ], fill_st))
    elif icon_id == "gear":
        paths.append(make_star_path(cx, cy, r, r, spikes=8, inner_ratio=0.72, style=fill_st))
        paths.append(make_ellipse_path(cx, cy, r * 0.62, r * 0.62, ShapeStyle(fill_color="#0F172A", stroke_color="#FFFFFF", stroke_width=2.0)))
    elif icon_id == "home":
        paths.append(_poly_path("Roof", [(cx, cy - r * 0.85), (cx + r * 0.88, cy - r * 0.05), (cx - r * 0.88, cy - r * 0.05)], fill_st))
        paths.append(make_rectangle_path(cx - r * 0.62, cy - r * 0.05, r * 1.24, r * 0.88, style=fill_st, name="HouseBody"))
    elif icon_id == "camera":
        paths.append(make_rectangle_path(cx - r * 0.85, cy - r * 0.52, r * 1.70, r * 1.10, style=fill_st, name="CamBody"))
        paths.append(make_ellipse_path(cx, cy + r * 0.04, r * 0.64, r * 0.64, ShapeStyle(fill_color="#0F172A", stroke_color="#FFFFFF", stroke_width=3.0)))
    elif icon_id == "bell":
        paths.append(_poly_path("Bell", [
            (cx, cy - r * 0.85), (cx + r * 0.52, cy - r * 0.45), (cx + r * 0.72, cy + r * 0.45),
            (cx - r * 0.72, cy + r * 0.45), (cx - r * 0.52, cy - r * 0.45),
        ], fill_st))
        paths.append(make_ellipse_path(cx, cy + r * 0.64, r * 0.34, r * 0.28, fill_st))
    elif icon_id == "chart":
        bw = r * 0.42
        for bi, bh in enumerate((0.55, 0.95, 0.75)):
            bx = cx - r * 0.75 + bi * (bw * 1.35)
            paths.append(make_rectangle_path(bx, cy + r * 0.75 - bh * r * 1.4, bw, bh * r * 1.4, style=fill_st, name=f"Bar{bi+1}"))
    elif icon_id == "cloud":
        paths.append(make_ellipse_path(cx - r * 0.35, cy + r * 0.12, r * 0.85, r * 0.68, fill_st))
        paths.append(make_ellipse_path(cx + r * 0.28, cy + r * 0.16, r * 0.75, r * 0.58, fill_st))
        paths.append(make_ellipse_path(cx - r * 0.02, cy - r * 0.18, r * 0.82, r * 0.72, fill_st))
    elif icon_id == "lock":
        paths.append(make_ellipse_path(cx, cy - r * 0.35, r * 0.72, r * 0.72, stroke_st))
        paths.append(make_rectangle_path(cx - r * 0.62, cy - r * 0.10, r * 1.24, r * 0.92, style=fill_st, name="LockBody"))
    elif icon_id == "user":
        paths.append(make_ellipse_path(cx, cy - r * 0.38, r * 0.68, r * 0.68, fill_st))
        paths.append(_poly_path("Shoulders", [
            (cx - r * 0.78, cy + r * 0.82), (cx - r * 0.55, cy + r * 0.20),
            (cx + r * 0.55, cy + r * 0.20), (cx + r * 0.78, cy + r * 0.82),
        ], fill_st))
    else:  # target
        paths.append(make_ellipse_path(cx, cy, r * 1.8, r * 1.8, stroke_st))
        paths.append(make_ellipse_path(cx, cy, r * 1.0, r * 1.0, stroke_st))
        paths.append(make_ellipse_path(cx, cy, r * 0.38, r * 0.38, fill_st))

    return VectorLayer(
        name=f"Icon: {label}",
        origin_x=cx,
        origin_y=cy,
        paths=paths,
        drop_shadow=True,
        shadow_offset=8.0,
        shadow_blur=10.0,
    )


def build_design_preset_layer(preset_id: str, start_frame: int = 0, doc_w: int = 1280, doc_h: int = 720) -> Layer:
    """Create an animated 1-click Motion UI Component or Transition Layer."""
    f0 = max(0, int(start_frame))
    cx, cy = doc_w * 0.5, doc_h * 0.5

    if preset_id == "glass_card":
        w, h = 440.0, 210.0
        g = GroupLayer(name="Glass Card (Clip)", origin_x=w * 0.5, origin_y=h * 0.5, clip_children=True, drop_shadow=True, shadow_offset=14.0, shadow_blur=16.0)
        bg = VectorLayer(
            name="Card Frame",
            backdrop_blur=10.0,
            paths=[
                make_rectangle_path(0.0, 0.0, w, h, style=ShapeStyle(fill_color="#131F3A", stroke_color="#38BDF8", stroke_width=2.2, gradient_enabled=True, gradient_color2="#1E2F54", opacity=0.92), name="Frame"),
                make_rectangle_path(18.0, 20.0, 6.0, h - 40.0, style=ShapeStyle(fill_color="#38BDF8", stroke_enabled=False), name="AccentBar"),
            ],
        )
        t1 = TextLayer(name="Card Title", text="ចំណងជើង / Title", font_family="Khmer OS Battambang", font_size=22.0, text_color="#38BDF8", outline_width=0.0, motion_mode="word_pop", typing_start_frame=f0 + 4, show_cursor=False)
        t1.tracks["x"].default_value = 40.0
        t1.tracks["y"].default_value = 24.0
        t2 = TextLayer(name="Card Body", text="សរសេរខ្លឹមសារពន្យល់នៅទីនេះ ងាយស្រួលអាន និងទំនើប។", font_family="Khmer OS Battambang", font_size=16.0, bold=False, text_color="#E2E8F0", outline_width=0.0, max_width=370.0, motion_mode="fade", typing_start_frame=f0 + 8, show_cursor=False)
        t2.tracks["x"].default_value = 40.0
        t2.tracks["y"].default_value = 68.0
        g.children = [bg, t1, t2]
        g.tracks["x"].set_keyframe(f0, cx - w * 0.5, InterpolationType.BACK_OUT)
        g.tracks["y"].set_keyframe(f0, cy - h * 0.5 + 40.0, InterpolationType.BACK_OUT)
        g.tracks["y"].set_keyframe(f0 + 18, cy - h * 0.5, InterpolationType.SMOOTH)
        g.tracks["scale_x"].set_keyframe(f0, 0.82, InterpolationType.BACK_OUT)
        g.tracks["scale_x"].set_keyframe(f0 + 18, 1.0, InterpolationType.SMOOTH)
        g.tracks["scale_y"].set_keyframe(f0, 0.82, InterpolationType.BACK_OUT)
        g.tracks["scale_y"].set_keyframe(f0 + 18, 1.0, InterpolationType.SMOOTH)
        return g

    if preset_id == "lower_third":
        g = GroupLayer(name="Lower Third", origin_x=220.0, origin_y=55.0, clip_children=True, drop_shadow=True)
        bg = VectorLayer(
            name="LT_Panel",
            paths=[
                make_rectangle_path(0.0, 0.0, 440.0, 96.0, style=ShapeStyle(fill_color="#0F172A", stroke_color="#38BDF8", stroke_width=2.0, gradient_enabled=True, gradient_color2="#1E293B", opacity=0.94), name="BG"),
                make_rectangle_path(0.0, 0.0, 10.0, 96.0, style=ShapeStyle(fill_color="#F59E0B", stroke_enabled=False), name="Strip"),
            ],
        )
        t1 = TextLayer(name="LT_Name", text="ឈ្មោះវាគ្មិន / Speaker Name", font_family="Khmer OS Battambang", font_size=22.0, text_color="#FFFFFF", outline_width=0.0, motion_mode="slide_up", typing_start_frame=f0 + 4, show_cursor=False)
        t1.tracks["x"].default_value = 26.0
        t1.tracks["y"].default_value = 14.0
        t2 = TextLayer(name="LT_Role", text="2D Motion Designer", font_family="Segoe UI", font_size=15.0, bold=False, text_color="#38BDF8", outline_width=0.0, motion_mode="fade", typing_start_frame=f0 + 8, show_cursor=False)
        t2.tracks["x"].default_value = 26.0
        t2.tracks["y"].default_value = 54.0
        g.children = [bg, t1, t2]
        g.tracks["x"].set_keyframe(f0, -450.0, InterpolationType.BACK_OUT)
        g.tracks["x"].set_keyframe(f0 + 20, 72.0, InterpolationType.SMOOTH)
        g.tracks["y"].default_value = doc_h - 145.0
        return g

    if preset_id == "callout_badge":
        tl = TextLayer(
            name="Callout Badge",
            text="✦ មុខងារពិសេស Pro Feature",
            font_family="Khmer OS Battambang",
            font_size=20.0,
            text_color="#FFFFFF",
            outline_width=0.0,
            box_enabled=True,
            box_color="#1D4ED8",
            box_alpha=235,
            box_radius=20.0,
            box_padding=16.0,
            box_border_color="#93C5FD",
            box_border_width=2.0,
            motion_mode="pop",
            typing_start_frame=f0,
            show_cursor=False,
        )
        tl.tracks["x"].default_value = cx - 140.0
        tl.tracks["y"].default_value = cy - 30.0
        return tl

    if preset_id == "progress_bar":
        g = GroupLayer(name="Progress Bar (0->100%)", origin_x=220.0, origin_y=20.0)
        trk = VectorLayer(name="Track", paths=[make_rectangle_path(0.0, 0.0, 440.0, 26.0, style=ShapeStyle(fill_color="#1E293B", stroke_color="#475569", stroke_width=2.0), name="Track")])
        fill = VectorLayer(name="Fill", origin_x=4.0, origin_y=13.0, outer_glow_enabled=True, outer_glow_color="#22C55E", outer_glow_radius=12.0, paths=[make_rectangle_path(4.0, 4.0, 432.0, 18.0, style=ShapeStyle(fill_color="#22C55E", stroke_enabled=False, gradient_enabled=True, gradient_color2="#38BDF8"), name="Fill")])
        fill.tracks["scale_x"].set_keyframe(f0, 0.02, InterpolationType.EASE_IN_OUT)
        fill.tracks["scale_x"].set_keyframe(f0 + 48, 1.0, InterpolationType.SMOOTH)
        g.children = [trk, fill]
        g.tracks["x"].default_value = cx - 220.0
        g.tracks["y"].default_value = cy - 13.0
        return g

    if preset_id == "bar_chart":
        g = GroupLayer(name="Animated Bar Chart", origin_x=180.0, origin_y=130.0)
        base = VectorLayer(name="ChartAxis", paths=[_poly_path("Axis", [(0.0, 0.0), (0.0, 220.0), (360.0, 220.0)], ShapeStyle(fill_enabled=False, stroke_color="#94A3B8", stroke_width=3.0), closed=False)])
        g.children.append(base)
        colors = ("#38BDF8", "#A855F7", "#22C55E", "#F59E0B")
        heights = (110.0, 175.0, 145.0, 200.0)
        for bi, (col, bh) in enumerate(zip(colors, heights)):
            bx = 34.0 + bi * 82.0
            bar = VectorLayer(
                name=f"Bar_{bi + 1}",
                origin_x=bx + 26.0,
                origin_y=220.0,
                paths=[make_rectangle_path(bx, 220.0 - bh, 52.0, bh, style=ShapeStyle(fill_color=col, stroke_color="#FFFFFF", stroke_width=1.8), name="Col")],
                outer_glow_enabled=True,
                outer_glow_color=col,
                outer_glow_radius=8.0,
            )
            bar.tracks["scale_y"].set_keyframe(f0 + bi * 5, 0.02, InterpolationType.BACK_OUT)
            bar.tracks["scale_y"].set_keyframe(f0 + bi * 5 + 22, 1.0, InterpolationType.SMOOTH)
            g.children.append(bar)
        g.tracks["x"].default_value = cx - 180.0
        g.tracks["y"].default_value = cy - 110.0
        return g

    if preset_id == "counter_card":
        tl = TextLayer(
            name="KPI Milestone Card",
            text="⚡ 100% Motion Ready\nលឿន រលូន គុណភាព 4K",
            font_family="Khmer OS Battambang",
            font_size=24.0,
            align="center",
            text_color="#FACC15",
            outline_width=0.0,
            box_enabled=True,
            box_color="#1E1B4B",
            box_alpha=235,
            box_radius=16.0,
            box_padding=20.0,
            box_border_color="#FACC15",
            box_border_width=2.5,
            motion_mode="word_pop",
            typing_start_frame=f0,
            show_cursor=False,
        )
        tl.tracks["x"].default_value = cx
        tl.tracks["y"].default_value = cy - 45.0
        return tl

    # scene_wipe
    wipe = VectorLayer(
        name="Scene Wipe Transition",
        origin_x=cx,
        origin_y=cy,
        paths=[
            make_rectangle_path(-160.0, -80.0, float(doc_w) + 320.0, float(doc_h) + 160.0, style=ShapeStyle(fill_color="#38BDF8", stroke_enabled=False, gradient_enabled=True, gradient_color2="#A855F7"), name="Wipe"),
        ],
    )
    wipe.tracks["x"].set_keyframe(f0, -float(doc_w) - 240.0, InterpolationType.EASE_IN_OUT)
    wipe.tracks["x"].set_keyframe(f0 + 12, 0.0, InterpolationType.EASE_IN_OUT)
    wipe.tracks["x"].set_keyframe(f0 + 24, float(doc_w) + 240.0, InterpolationType.SMOOTH)
    wipe.tracks["opacity"].set_keyframe(f0 + 24, 1.0, InterpolationType.STEP)
    wipe.tracks["opacity"].set_keyframe(f0 + 25, 0.0, InterpolationType.STEP)
    return wipe
