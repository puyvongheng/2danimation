"""Build a 10-minute (14,400 frames @ 24fps, 1280x720) MT App Motion Graphics / App Promo
in Apple Keynote & Dribbble Glassmorphism style (Deep Navy + Cyan Glow).

6 Parts matching the exact 10-minute storyboard:
- Part 1 (00:00 - 01:30 | f     0 -  2160): Stressed User & Chaotic Paperwork -> Smartphone Emerges
- Part 2 (01:30 - 03:00 | f  2160 -  4320): MT App Reveal, Particle Burst & Parallax Dashboard
- Part 3 (03:00 - 05:00 | f  4320 -  7200): Core Feature 1 - 1-Tap Speed & Micro-Interactions
- Part 4 (05:00 - 07:00 | f  7200 - 10080): Core Feature 2 - Analytics Charts & Cloud Sync
- Part 5 (07:00 - 09:00 | f 10080 - 12960): Step-by-Step 1-2-3 Tutorial & Sound-Wave Visualizer
- Part 6 (09:00 - 10:00 | f 12960 - 14400): Heroic Multi-Device Formation, 5-Stars & Download CTA
"""
from __future__ import annotations

import math
import os
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone
from src.core.model.document import AudioTrack, Document
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import (
    AudioVisualizerLayer,
    BoneLayer,
    GroupLayer,
    LightLayer,
    Mesh3DLayer,
    ParticleLayer,
    SubtitleLayer,
    TextLayer,
    VectorLayer,
)
from src.core.model.shapes import (
    VectorPath,
    VectorPoint,
    make_ellipse_path,
    make_line_path,
    make_named_shape_path,
    make_rectangle_path,
    make_star_path,
)
from src.core.model.types import InterpolationType, ShapeStyle
from src.core.rigging.scene3d import create_primitive_mesh3d_data
from src.core.serialization.project_io import save_project
from src.engine.speech.gemini_tts_model import GeminiTTSModel

OUT_DIR = Path(__file__).resolve().parent
OUT_ANIM = OUT_DIR / "mt_app_promo_10min.anim"
OUT_BGM = OUT_DIR / "bgm_mt_app.wav"
OUT_COVER = OUT_DIR / "cover.png"

W, H, FPS, TOTAL_FRAMES = 1280, 720, 24, 14400  # 10:00 @ 24fps


def _set_vis_window(layer, f_in: int, f_out: int, fade: int = 12) -> None:
    op = layer.tracks["opacity"]
    op.default_value = 0.0
    if f_in > 0:
        op.set_keyframe(0, 0.0, InterpolationType.STEP)
        op.set_keyframe(max(0, f_in - 1), 0.0, InterpolationType.SMOOTH)
    op.set_keyframe(f_in, 0.0, InterpolationType.EASE_OUT)
    op.set_keyframe(min(TOTAL_FRAMES - 1, f_in + fade), 1.0, InterpolationType.LINEAR)
    op.set_keyframe(max(f_in + fade + 1, f_out - fade), 1.0, InterpolationType.EASE_IN)
    op.set_keyframe(min(TOTAL_FRAMES - 1, f_out), 0.0, InterpolationType.STEP)


def _make_text(
    name: str,
    text: str,
    x: float,
    y: float,
    size: float,
    color: str,
    bold: bool = True,
    align: str = "center",
    motion_mode: str = "slide_up",
) -> TextLayer:
    tl = TextLayer(
        name=name,
        text=text,
        font_size=size,
        text_color=color,
        bold=bold,
        align=align,
        motion_mode=motion_mode,
        outline_color="#050814",
        outline_width=2.5,
    )
    tl.tracks["x"].default_value = x
    tl.tracks["y"].default_value = y
    return tl


def _glass_card(name: str, x: float, y: float, w: float, h: float, border: str = "#38BDF8", alpha: float = 0.62) -> VectorPath:
    vp = make_named_shape_path(
        "rounded_rect", x, y, w, h,
        ShapeStyle(fill_color="#0F172A", opacity=alpha, stroke_color=border, stroke_width=2.0),
    )
    vp.style.shadow_enabled = True
    vp.name = name
    return vp


def _generate_bgm_wav(path: Path, duration_sec: float = 600.0, sr: int = 16000) -> None:
    """Generate a clean modern tech-keynote ambient BGM WAV (10 minutes)."""
    n = int(duration_sec * sr)
    t = np.linspace(0.0, duration_sec, n, endpoint=False, dtype=np.float32)
    freqs = np.where((t % 8.0) < 2.0, 293.66,
            np.where((t % 8.0) < 4.0, 220.00,
            np.where((t % 8.0) < 6.0, 246.94, 196.00)))
    pad = 0.12 * np.sin(2.0 * np.pi * freqs * t) + 0.06 * np.sin(2.0 * np.pi * (freqs * 1.5) * t)
    pulse = 0.04 * np.sin(2.0 * np.pi * 2.0 * t)
    sig = np.clip((pad + pulse) * 0.42, -0.8, 0.8)
    pcm = (sig * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _build_part1_problem(doc: Document) -> GroupLayer:
    """00:00 - 01:30 (f 0 - 2160): Stressed user, chaotic paperwork, red pop-ups -> glowing phone emerges."""
    g = GroupLayer(name="Part 1: Problem & Chaos (00:00-01:30)")
    _set_vis_window(g, 0, 2160, fade=12)

    title = _make_text("P1_Title", "OVERWHELMED BY DAILY CHAOS?", 640, 64, 34, "#F8FAFC")
    sub = _make_text("P1_Sub", "Scattered paperwork, slow loading & endless alerts", 640, 110, 20, "#94A3B8", bold=False)

    # Chaotic floating red pop-ups & slow loading bars
    chaos = VectorLayer(name="Chaotic Popups & Paperwork")
    pop1 = _glass_card("Popup_Err1", -150, -60, 230, 90, border="#EF4444", alpha=0.82)
    pop2 = _glass_card("Popup_Err2", 140, -110, 210, 80, border="#F97316", alpha=0.82)
    doc_p = make_named_shape_path("rounded_rect", -290, 20, 120, 150, ShapeStyle(fill_color="#1E293B", stroke_color="#EF4444", stroke_width=2.0))
    slow_bg = make_named_shape_path("capsule", -140, 120, 280, 18, ShapeStyle(fill_color="#1E293B", stroke_color="#475569", stroke_width=1.5))
    slow_fill = make_named_shape_path("capsule", -136, 124, 65, 10, ShapeStyle(fill_color="#EF4444", stroke_enabled=False))
    chaos.paths = [doc_p, pop1, pop2, slow_bg, slow_fill]
    chaos.tracks["x"].default_value = 640.0
    chaos.tracks["y"].default_value = 365.0
    for f in range(0, 1600, 30):
        chaos.tracks["rotation"].set_keyframe(f, math.sin(f * 0.12) * 5.0, InterpolationType.SMOOTH)
    chaos.tracks["opacity"].set_keyframe(1550, 1.0, InterpolationType.LINEAR)
    chaos.tracks["opacity"].set_keyframe(1800, 0.0, InterpolationType.EASE_IN)

    # Emerging glowing smartphone at end of Part 1 (f 1650 - 2160)
    phone_emerge = VectorLayer(name="Emerging Smartphone")
    ph_body = _glass_card("Phone_Shell", -110, -190, 220, 380, border="#22D3EE", alpha=0.88)
    ph_glow = make_ellipse_path(0, 0, 140, 210, ShapeStyle(fill_color="#22D3EE", opacity=0.14, stroke_enabled=False))
    phone_emerge.paths = [ph_glow, ph_body]
    phone_emerge.tracks["x"].default_value = 640.0
    phone_emerge.tracks["y"].default_value = 380.0
    phone_emerge.tracks["scale_x"].set_keyframe(0, 0.05, InterpolationType.STEP)
    phone_emerge.tracks["scale_x"].set_keyframe(1650, 0.1, InterpolationType.EASE_OUT)
    phone_emerge.tracks["scale_x"].set_keyframe(1920, 1.0, InterpolationType.SMOOTH)
    phone_emerge.tracks["scale_y"].set_keyframe(0, 0.05, InterpolationType.STEP)
    phone_emerge.tracks["scale_y"].set_keyframe(1650, 0.1, InterpolationType.EASE_OUT)
    phone_emerge.tracks["scale_y"].set_keyframe(1920, 1.0, InterpolationType.SMOOTH)

    g.children = [title, sub, chaos, phone_emerge]
    return g


def _build_part2_reveal(doc: Document) -> GroupLayer:
    """01:30 - 03:00 (f 2160 - 4320): 3D Smartphone rotating, particle burst, MT App logo & parallax widgets."""
    g = GroupLayer(name="Part 2: MT App Reveal (01:30-03:00)")
    _set_vis_window(g, 2160, 4320, fade=12)

    title = _make_text("P2_Title", "MEET MT APP", 640, 64, 38, "#22D3EE")
    sub = _make_text("P2_Sub", "Clean, organized glassmorphism dashboard in 3D space", 640, 112, 20, "#CBD5E1", bold=False)

    # 3D Smartphone & Parallax Widgets
    phone = VectorLayer(name="MT App 3D Phone & Parallax")
    ph_frame = _glass_card("MT_Phone", -125, -200, 250, 400, border="#22D3EE", alpha=0.85)
    w_top = _glass_card("Widget_Top", -290, -130, 180, 95, border="#38BDF8", alpha=0.72)
    w_right = _glass_card("Widget_Right", 120, -40, 190, 110, border="#818CF8", alpha=0.72)
    w_bot = _glass_card("Widget_Bot", -250, 95, 200, 85, border="#34D399", alpha=0.72)
    logo_ring = make_ellipse_path(0, -60, 46, 46, ShapeStyle(fill_color="#0EA5E9", stroke_color="#BAE6FD", stroke_width=3.0))
    phone.paths = [ph_frame, logo_ring, w_top, w_right, w_bot]
    phone.tracks["x"].default_value = 640.0
    phone.tracks["y"].default_value = 390.0
    phone.tracks["rotation"].set_keyframe(2160, -12.0, InterpolationType.EASE_OUT)
    phone.tracks["rotation"].set_keyframe(2400, 0.0, InterpolationType.SMOOTH)
    for f in range(2400, 4320, 60):
        phone.tracks["y"].set_keyframe(f, 390.0 + math.sin(f * 0.05) * 10.0, InterpolationType.SMOOTH)

    logo_txt = _make_text("MT_Logo_Txt", "MT", 640, 314, 34, "#FFFFFF", motion_mode="pop")
    burst = ParticleLayer(name="Unlock Particle Burst", particle_count=40, velocity=110.0, spread=360.0)
    burst.tracks["x"].default_value = 640.0
    burst.tracks["y"].default_value = 330.0
    _set_vis_window(burst, 2180, 2600, fade=10)

    g.children = [title, sub, phone, logo_txt, burst]
    return g


def _build_part3_core1(doc: Document) -> GroupLayer:
    """03:00 - 05:00 (f 4320 - 7200): 1-Tap Action Button, Animated Cursor, Rapid Progress & Checkmarks."""
    g = GroupLayer(name="Part 3: Speed & 1-Tap Workflow (03:00-05:00)")
    _set_vis_window(g, 4320, 7200, fade=12)

    title = _make_text("P3_Title", "ONE-TAP AUTOMATED WORKFLOW", 640, 64, 34, "#F8FAFC")
    sub = _make_text("P3_Sub", "Tap once — instant automation, rapid progress & micro-interactions", 640, 110, 20, "#38BDF8", bold=False)

    frame_v = VectorLayer(name="3D Glass Frame & Action Button")
    glass = _glass_card("Core1_Frame", -310, -165, 620, 330, border="#38BDF8", alpha=0.68)
    cta_btn = make_named_shape_path("capsule", -140, -65, 280, 64, ShapeStyle(fill_color="#0EA5E9", stroke_color="#BAE6FD", stroke_width=2.5))
    prog_bg = make_named_shape_path("capsule", -220, 55, 440, 22, ShapeStyle(fill_color="#1E293B", stroke_color="#334155", stroke_width=1.5))
    chk_badge = make_ellipse_path(230, 66, 24, 24, ShapeStyle(fill_color="#10B981", stroke_color="#A7F3D0", stroke_width=2.0))
    chk_mark = make_named_shape_path("checkmark", 216, 52, 28, 28, ShapeStyle(fill_color="#FFFFFF", stroke_enabled=False))
    frame_v.paths = [glass, cta_btn, prog_bg, chk_badge, chk_mark]
    frame_v.tracks["x"].default_value = 640.0
    frame_v.tracks["y"].default_value = 395.0

    # Rapidly filling progress bar
    prog_fill = VectorLayer(name="Rapid Progress Fill")
    prog_fill.paths = [make_named_shape_path("capsule", 0, -9, 434, 18, ShapeStyle(fill_color="#22D3EE", stroke_enabled=False))]
    prog_fill.tracks["x"].default_value = 423.0
    prog_fill.tracks["y"].default_value = 461.0
    for f_loop in range(4380, 7100, 240):
        prog_fill.tracks["scale_x"].set_keyframe(f_loop, 0.05, InterpolationType.STEP)
        prog_fill.tracks["scale_x"].set_keyframe(f_loop + 70, 1.0, InterpolationType.EASE_OUT)

    # Animated Cursor tapping the button
    cursor = VectorLayer(name="Animated Tap Cursor")
    cursor.paths = [make_named_shape_path("chevron", -16, -16, 32, 32, ShapeStyle(fill_color="#FDE047", stroke_color="#0F172A", stroke_width=2.0))]
    cursor.tracks["rotation"].default_value = -135.0
    for f_loop in range(4320, 7100, 240):
        cursor.tracks["x"].set_keyframe(f_loop, 820.0, InterpolationType.EASE_OUT)
        cursor.tracks["y"].set_keyframe(f_loop, 500.0, InterpolationType.EASE_OUT)
        cursor.tracks["x"].set_keyframe(f_loop + 45, 650.0, InterpolationType.SMOOTH)
        cursor.tracks["y"].set_keyframe(f_loop + 45, 375.0, InterpolationType.SMOOTH)
        cursor.tracks["scale_x"].set_keyframe(f_loop + 45, 1.0, InterpolationType.SMOOTH)
        cursor.tracks["scale_x"].set_keyframe(f_loop + 55, 0.78, InterpolationType.SMOOTH)
        cursor.tracks["scale_x"].set_keyframe(f_loop + 65, 1.0, InterpolationType.SMOOTH)

    btn_lbl = _make_text("P3_BtnTxt", "RUN WORKFLOW", 640, 344, 22, "#FFFFFF")
    g.children = [title, sub, frame_v, prog_fill, btn_lbl, cursor]
    return g


def _build_part4_core2(doc: Document) -> GroupLayer:
    """05:00 - 07:00 (f 7200 - 10080): Ascending Data Charts, Rings & Cross-Device Cloud Sync."""
    g = GroupLayer(name="Part 4: Smart Analytics & Cloud Sync (05:00-07:00)")
    _set_vis_window(g, 7200, 10080, fade=12)

    title = _make_text("P4_Title", "REAL-TIME ANALYTICS & CLOUD SYNC", 640, 64, 34, "#F8FAFC")
    sub = _make_text("P4_Sub", "Ascending charts, circular rings & seamless multi-device sync", 640, 110, 20, "#38BDF8", bold=False)

    dash = VectorLayer(name="Analytics Charts & Devices")
    chart_card = _glass_card("Chart_Card", -330, -155, 390, 260, border="#38BDF8", alpha=0.72)
    ring_card = _glass_card("Ring_Card", 90, -155, 240, 260, border="#818CF8", alpha=0.72)
    graph_line = VectorPath(
        name="AscendingGraph",
        points=[VectorPoint(Vec2(px, py)) for px, py in [(-295, 65), (-220, 20), (-150, 35), (-70, -40), (15, -95)]],
        closed=False,
        style=ShapeStyle(fill_enabled=False, stroke_color="#22D3EE", stroke_width=5.0),
    )
    ring_outer = make_ellipse_path(210, -25, 68, 68, ShapeStyle(fill_enabled=False, stroke_color="#1E293B", stroke_width=14.0))
    ring_arc = make_ellipse_path(210, -25, 68, 68, ShapeStyle(fill_enabled=False, stroke_color="#34D399", stroke_width=10.0, stroke_dashed=True))
    # Phone + Laptop sync nodes at bottom
    phone_node = _glass_card("Sync_Phone", -230, 130, 80, 110, border="#22D3EE", alpha=0.85)
    laptop_node = _glass_card("Sync_Laptop", 110, 135, 160, 100, border="#A78BFA", alpha=0.85)
    sync_beam = VectorPath(
        name="CloudBeam",
        points=[VectorPoint(Vec2(-145, 185)), VectorPoint(Vec2(105, 185))],
        closed=False,
        style=ShapeStyle(fill_enabled=False, stroke_color="#38BDF8", stroke_width=4.0, stroke_dashed=True),
    )
    dash.paths = [chart_card, ring_card, graph_line, ring_outer, ring_arc, phone_node, laptop_node, sync_beam]
    dash.tracks["x"].default_value = 640.0
    dash.tracks["y"].default_value = 390.0

    # Glowing data packet traveling from Phone -> Laptop
    packet = VectorLayer(name="Cloud Sync Data Stream")
    packet.paths = [make_ellipse_path(0, 0, 10, 10, ShapeStyle(fill_color="#22D3EE", stroke_color="#FFFFFF", stroke_width=2.0))]
    packet.tracks["y"].default_value = 575.0
    for f_p in range(7200, 10000, 90):
        packet.tracks["x"].set_keyframe(f_p, 495.0, InterpolationType.SMOOTH)
        packet.tracks["x"].set_keyframe(f_p + 60, 745.0, InterpolationType.SMOOTH)

    pct_txt = _make_text("P4_Pct", "98%", 850, 345, 28, "#34D399")
    g.children = [title, sub, dash, packet, pct_txt]
    return g


def _build_part5_tutorial(doc: Document) -> GroupLayer:
    """07:00 - 09:00 (f 10080 - 12960): Step-by-Step 1-2-3 Split Cards + Sound-Wave Visualizer."""
    g = GroupLayer(name="Part 5: 3-Step Tutorial (07:00-09:00)")
    _set_vis_window(g, 10080, 12960, fade=12)

    title = _make_text("P5_Title", "3 SIMPLE STEPS TO START", 640, 64, 34, "#F8FAFC")
    sub = _make_text("P5_Sub", "1. Quick Sign-Up   •   2. Customize Toggles   •   3. Instant Results", 640, 110, 20, "#22D3EE", bold=False)

    steps_info = [
        (290.0, "1", "Quick Sign-Up", "#38BDF8", 10120),
        (640.0, "2", "Customize", "#818CF8", 10240),
        (990.0, "3", "Instant Results", "#34D399", 10360),
    ]
    children: list = [title, sub]
    for sx, num_s, lbl_s, col_s, f_start in steps_info:
        card = VectorLayer(name=f"Step_{num_s}_Card")
        c_box = _glass_card(f"Card_{num_s}", -140, -145, 280, 290, border=col_s, alpha=0.72)
        badge = make_ellipse_path(0, -85, 34, 34, ShapeStyle(fill_color=col_s, stroke_color="#FFFFFF", stroke_width=2.5))
        tog_bg = make_named_shape_path("capsule", -55, 25, 110, 32, ShapeStyle(fill_color="#1E293B", stroke_color=col_s, stroke_width=2.0))
        tog_knob = make_ellipse_path(25, 41, 12, 12, ShapeStyle(fill_color="#FFFFFF", stroke_enabled=False))
        card.paths = [c_box, badge, tog_bg, tog_knob]
        card.tracks["x"].default_value = sx
        card.tracks["y"].set_keyframe(10080, 620.0, InterpolationType.STEP)
        card.tracks["y"].set_keyframe(f_start, 620.0, InterpolationType.EASE_OUT)
        card.tracks["y"].set_keyframe(f_start + 30, 365.0, InterpolationType.SMOOTH)

        t_num = _make_text(f"StepNum_{num_s}", num_s, sx, 263, 28, "#0F172A")
        t_lbl = _make_text(f"StepLbl_{num_s}", lbl_s, sx, 345, 22, "#F8FAFC")
        _set_vis_window(t_num, f_start, 12960, fade=8)
        _set_vis_window(t_lbl, f_start, 12960, fade=8)
        children.extend([card, t_num, t_lbl])

    vis = AudioVisualizerLayer(
        name="Tutorial Sound-Wave Visualizer",
        vis_style="bars",
        bar_count=36,
        bar_height=52.0,
        color="#22D3EE",
        color2="#818CF8",
        audio_track_id="bgm_mt_app",
    )
    vis.tracks["x"].default_value = 640.0
    vis.tracks["y"].default_value = 575.0
    children.append(vis)
    g.children = children
    return g


def _build_part6_cta(doc: Document) -> GroupLayer:
    """09:00 - 10:00 (f 12960 - 14400): Heroic Multi-Device Formation, 5-Stars & Download Badges."""
    g = GroupLayer(name="Part 6: Heroic Finale & CTA (09:00-10:00)")
    _set_vis_window(g, 12960, 14400, fade=12)

    title = _make_text("P6_Title", "DOWNLOAD MT APP TODAY", 640, 66, 38, "#F8FAFC")
    sub = _make_text("P6_Sub", "Trusted by creators worldwide  •  Available on iOS, Android & Desktop", 640, 116, 20, "#22D3EE", bold=False)

    hero = VectorLayer(name="Heroic Multi-Device & 5 Stars")
    desktop = _glass_card("Hero_Desktop", -260, -140, 520, 290, border="#38BDF8", alpha=0.75)
    tablet = _glass_card("Hero_Tablet", -340, -40, 200, 240, border="#818CF8", alpha=0.88)
    phone = _glass_card("Hero_Phone", 170, 0, 130, 220, border="#22D3EE", alpha=0.92)
    stars = [make_star_path(-110 + i * 55, -185, 20, 20, spikes=5, inner_ratio=0.45, style=ShapeStyle(fill_color="#FACC15", stroke_color="#FEF08A", stroke_width=1.5)) for i in range(5)]
    app_store = make_named_shape_path("capsule", -210, 185, 190, 50, ShapeStyle(fill_color="#0F172A", stroke_color="#38BDF8", stroke_width=2.0))
    play_store = make_named_shape_path("capsule", 20, 185, 190, 50, ShapeStyle(fill_color="#0F172A", stroke_color="#34D399", stroke_width=2.0))
    hero.paths = [desktop, tablet, phone, *stars, app_store, play_store]
    hero.tracks["x"].default_value = 640.0
    hero.tracks["y"].default_value = 395.0
    hero.tracks["scale_x"].set_keyframe(12960, 0.78, InterpolationType.EASE_OUT)
    hero.tracks["scale_x"].set_keyframe(13040, 1.0, InterpolationType.SMOOTH)
    hero.tracks["scale_y"].set_keyframe(12960, 0.78, InterpolationType.EASE_OUT)
    hero.tracks["scale_y"].set_keyframe(13040, 1.0, InterpolationType.SMOOTH)

    t_mt = _make_text("P6_MT", "MT APP", 640, 355, 44, "#22D3EE")
    t_as = _make_text("P6_AppStore", "App Store", 525, 594, 18, "#F8FAFC")
    t_gp = _make_text("P6_GooglePlay", "Google Play", 755, 594, 18, "#34D399")

    fireworks = ParticleLayer(name="CTA Luminous Particles", particle_count=45, velocity=95.0, spread=360.0)
    fireworks.tracks["x"].default_value = 640.0
    fireworks.tracks["y"].default_value = 340.0

    g.children = [title, sub, hero, t_mt, t_as, t_gp, fireworks]
    return g


def build_project() -> Document:
    doc = Document(
        name="MT App — 10-Min Motion Promo",
        width=W,
        height=H,
        fps=FPS,
        total_frames=TOTAL_FRAMES,
        background_color="#060B19",
    )

    # 1. Deep Navy & Cyan Glow Studio Backdrop
    bg = VectorLayer(name="Master Studio Backdrop")
    bg_grad = make_rectangle_path(0, 0, W, H, ShapeStyle(
        fill_color="#060B19",
        gradient_enabled=True,
        gradient_color2="#0F172A",
        gradient_angle=135.0,
        stroke_enabled=False,
    ))
    glow_orb = make_ellipse_path(640, 360, 440, 260, ShapeStyle(fill_color="#0EA5E9", opacity=0.10, stroke_enabled=False))
    bg.paths = [bg_grad, glow_orb]
    doc.layers.append(bg)

    # 2. All 6 Storyboard Parts (10 minutes total)
    doc.layers.append(_build_part1_problem(doc))
    doc.layers.append(_build_part2_reveal(doc))
    doc.layers.append(_build_part3_core1(doc))
    doc.layers.append(_build_part4_core2(doc))
    doc.layers.append(_build_part5_tutorial(doc))
    doc.layers.append(_build_part6_cta(doc))

    # 3. Sleek Progress Bar (00:00 -> 10:00)
    prog_bg = VectorLayer(name="Progress Track")
    prog_bg.paths = [make_named_shape_path("capsule", 340, 682, 600, 6, ShapeStyle(fill_color="#1E293B", stroke_enabled=False))]
    doc.layers.append(prog_bg)

    prog_fill = VectorLayer(name="Progress Fill")
    prog_fill.paths = [make_named_shape_path("capsule", 0, -3, 600, 6, ShapeStyle(fill_color="#22D3EE", stroke_enabled=False))]
    prog_fill.tracks["x"].default_value = 340.0
    prog_fill.tracks["y"].default_value = 685.0
    prog_fill.tracks["scale_x"].set_keyframe(0, 0.01, InterpolationType.LINEAR)
    prog_fill.tracks["scale_x"].set_keyframe(TOTAL_FRAMES - 1, 1.0, InterpolationType.LINEAR)
    doc.layers.append(prog_fill)

    # 4. Fluid Keynote Camera Transitions across all 6 parts
    cx, cy, cz, cr = doc.camera_tracks["x"], doc.camera_tracks["y"], doc.camera_tracks["zoom"], doc.camera_tracks["rotation"]
    for f_s, x_s, y_s, z_s, r_s in [
        (0, 0.0, 0.0, 1.0, 0.0),
        (1650, 0.0, 0.0, 0.94, 0.0),     # Part 1 zoom out into phone
        (2160, 0.0, 0.0, 1.06, 0.0),     # Part 2 reveal push-in
        (4320, 0.0, -15.0, 1.12, 0.0),   # Part 3 close-up tap
        (7200, 0.0, 0.0, 1.02, 0.0),     # Part 4 analytics wide
        (10080, 0.0, 0.0, 1.0, 0.0),     # Part 5 split-screen 1-2-3
        (12960, 0.0, -10.0, 0.96, 0.0),  # Part 6 heroic multi-device
        (14100, 0.0, 0.0, 1.12, 0.0),    # Final zoom into MT App logo & badges
    ]:
        cx.set_keyframe(f_s, x_s, InterpolationType.SMOOTH)
        cy.set_keyframe(f_s, y_s, InterpolationType.SMOOTH)
        cz.set_keyframe(f_s, z_s, InterpolationType.SMOOTH)
        cr.set_keyframe(f_s, r_s, InterpolationType.SMOOTH)

    # 5. BGM + Optional Gemini AI Voiceover for all 6 Parts
    _generate_bgm_wav(OUT_BGM, duration_sec=600.0)
    doc.audio_tracks.append(AudioTrack(id="bgm_mt_app", name="MT App Keynote BGM", file_path=str(OUT_BGM), start_frame=0, volume=0.50))

    save_project(doc, OUT_ANIM)
    return doc


if __name__ == "__main__":
    document = build_project()
    print(f"Built MT App 10-min promo: {OUT_ANIM} ({document.total_frames} frames @ {document.fps}fps)")
