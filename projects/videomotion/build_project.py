"""Build a 1-minute (1440f @ 24fps, 1280x720) modern motion-graphics showcase project
about 2D Animation Studio Pro, saved to projects/videomotion/videomotion.anim.
"""
from __future__ import annotations

import math
import os
import sys
import wave
from pathlib import Path

import numpy as np

# Ensure workspace root is importable
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.core.math.vec2 import Vec2
from src.core.model.document import AudioTrack, Document
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import BoneLayer, GroupLayer, LightLayer, ParticleLayer, TextLayer, VectorLayer
from src.core.model.bones import Bone
from src.core.model.shapes import VectorPath, VectorPoint
from src.core.model.types import InterpolationType, ShapeStyle
from src.core.serialization.project_io import save_project

OUT_DIR = Path(__file__).resolve().parent
OUT_ANIM = OUT_DIR / "videomotion.anim"
OUT_BGM = OUT_DIR / "bgm_modern_motion.wav"
OUT_COVER = OUT_DIR / "cover.png"

W, H, FPS, TOTAL_FRAMES = 1280, 720, 24, 1440


# ── Pure-Python Vector Shape Helpers ──────────────────────────────────────────

def make_rect_path(
    name: str, x: float, y: float, w: float, h: float, style: ShapeStyle, radius: float = 0.0
) -> VectorPath:
    r = max(0.0, min(radius, w * 0.45, h * 0.45))
    if r <= 0.5:
        pts = [
            VectorPoint(Vec2(x, y)),
            VectorPoint(Vec2(x + w, y)),
            VectorPoint(Vec2(x + w, y + h)),
            VectorPoint(Vec2(x, y + h)),
        ]
    else:
        k = r * 0.5522847498
        pts = [
            VectorPoint(Vec2(x + r, y), handle_in=Vec2(x + r - k, y)),
            VectorPoint(Vec2(x + w - r, y), handle_out=Vec2(x + w - r + k, y)),
            VectorPoint(Vec2(x + w, y + r), handle_in=Vec2(x + w, y + r - k)),
            VectorPoint(Vec2(x + w, y + h - r), handle_out=Vec2(x + w, y + h - r + k)),
            VectorPoint(Vec2(x + w - r, y + h), handle_in=Vec2(x + w - r + k, y + h)),
            VectorPoint(Vec2(x + r, y + h), handle_out=Vec2(x + r - k, y + h)),
            VectorPoint(Vec2(x, y + h - r), handle_in=Vec2(x, y + h - r + k)),
            VectorPoint(Vec2(x, y + r), handle_out=Vec2(x, y + r - k)),
        ]
    return VectorPath(name=name, points=pts, closed=True, style=style)


def make_ellipse_path(
    name: str, cx: float, cy: float, rx: float, ry: float, style: ShapeStyle
) -> VectorPath:
    kx, ky = rx * 0.5522847498, ry * 0.5522847498
    pts = [
        VectorPoint(Vec2(cx, cy - ry), handle_in=Vec2(cx - kx, cy - ry), handle_out=Vec2(cx + kx, cy - ry)),
        VectorPoint(Vec2(cx + rx, cy), handle_in=Vec2(cx + rx, cy - ky), handle_out=Vec2(cx + rx, cy + ky)),
        VectorPoint(Vec2(cx, cy + ry), handle_in=Vec2(cx + kx, cy + ry), handle_out=Vec2(cx - kx, cy + ry)),
        VectorPoint(Vec2(cx - rx, cy), handle_in=Vec2(cx - rx, cy + ky), handle_out=Vec2(cx - rx, cy - ky)),
    ]
    return VectorPath(name=name, points=pts, closed=True, style=style)


def make_line_path(name: str, pts_xy: list[tuple[float, float]], style: ShapeStyle, closed: bool = False) -> VectorPath:
    return VectorPath(name=name, points=[VectorPoint(Vec2(x, y)) for x, y in pts_xy], closed=closed, style=style)


def set_vis_window(layer, f_in: int, f_out: int, fade: int = 8) -> None:
    """Fade layer opacity 0 -> 1 at f_in and 1 -> 0 at f_out."""
    op = layer.tracks["opacity"]
    op.default_value = 0.0
    if f_in > 0:
        op.set_keyframe(0, 0.0, InterpolationType.STEP)
        op.set_keyframe(max(0, f_in - 1), 0.0, InterpolationType.SMOOTH)
    op.set_keyframe(f_in, 0.0, InterpolationType.EASE_OUT)
    op.set_keyframe(min(TOTAL_FRAMES - 1, f_in + fade), 1.0, InterpolationType.LINEAR)
    op.set_keyframe(max(f_in + fade + 1, f_out - fade), 1.0, InterpolationType.EASE_IN)
    op.set_keyframe(min(TOTAL_FRAMES - 1, f_out), 0.0, InterpolationType.STEP)


def make_text(
    name: str,
    text: str,
    x: float,
    y: float,
    size: float,
    color: str,
    f_in: int,
    f_out: int,
    *,
    align: str = "center",
    motion_mode: str = "slide_up",
    font_family: str = "Segoe UI",
    outline_color: str = "#090D16",
    outline_width: float = 3.0,
    bold: bool = True,
) -> TextLayer:
    tl = TextLayer(
        name=name,
        text=text,
        font_family=font_family,
        font_size=size,
        text_color=color,
        outline_color=outline_color,
        outline_width=outline_width,
        bold=bold,
        align=align,
        typing_start_frame=f_in,
        end_frame=f_out,
        motion_mode=motion_mode,
        typing_speed=0.75,
        show_cursor=False,
    )
    tl.tracks["x"].set_keyframe(0, x, InterpolationType.LINEAR)
    tl.tracks["y"].set_keyframe(0, y, InterpolationType.LINEAR)
    set_vis_window(tl, f_in, f_out, fade=10)
    return tl


# ── Synthesize 60s Upbeat Modern Motion-Graphics BGM (Pure NumPy) ─────────────

def generate_modern_bgm(path: Path, duration_s: float = 60.0, sr: int = 22050) -> list[float]:
    if path.exists() and path.stat().st_size > 10000:
        with wave.open(str(path), "rb") as wf:
            raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float64) / 32767.0
        peaks_ex: list[float] = []
        spf = max(1, raw.size // TOTAL_FRAMES)
        for f in range(TOTAL_FRAMES):
            seg = np.abs(raw[f * spf : (f + 1) * spf])
            peaks_ex.append(float(np.max(seg)) if seg.size else 0.0)
        return peaks_ex

    n = int(duration_s * sr)
    t = np.linspace(0.0, duration_s, n, endpoint=False, dtype=np.float64)
    bpm = 120.0
    beat_s = 60.0 / bpm  # 0.5s per beat
    beat_pos = (t % beat_s) / beat_s
    bar_idx = (t / (beat_s * 4.0)).astype(np.int64)

    # 1. Punchy modern electronic kick on every beat
    kick_env = np.exp(-beat_pos * 14.0)
    kick_freq = 48.0 + 110.0 * np.exp(-beat_pos * 28.0)
    kick_phase = np.cumsum(2.0 * np.pi * kick_freq / sr)
    kick = 0.32 * np.sin(kick_phase) * kick_env

    # 2. Crisp off-beat hi-hat pulse
    sub_pos = ((t + beat_s * 0.5) % beat_s) / beat_s
    rng = np.random.default_rng(42)
    noise = rng.uniform(-1.0, 1.0, n)
    hihat = 0.055 * noise * np.exp(-sub_pos * 45.0)

    # 3. Warm modern synth pad progression (Am -> F -> C -> G)
    chords = [
        (220.00, 261.63, 329.63),  # Am
        (174.61, 220.00, 261.63),  # F
        (261.63, 329.63, 392.00),  # C
        (196.00, 246.94, 293.66),  # G
    ]
    pad = np.zeros(n, dtype=np.float64)
    arp = np.zeros(n, dtype=np.float64)
    step_16 = (t / (beat_s * 0.25)).astype(np.int64)
    step_env = np.exp(-((t % (beat_s * 0.25)) / (beat_s * 0.25)) * 7.5)
    for ci, freqs in enumerate(chords):
        mask = (bar_idx % 4) == ci
        if not np.any(mask):
            continue
        tm = t[mask]
        ch_sig = sum(np.sin(2.0 * np.pi * f * tm) + 0.25 * np.sin(4.0 * np.pi * f * tm) for f in freqs) / 3.0
        pad[mask] = 0.14 * ch_sig
        # Sparkling 16th-note arpeggio
        arp_idx = step_16[mask] % 3
        arp_f = np.where(arp_idx == 0, freqs[0] * 2.0, np.where(arp_idx == 1, freqs[1] * 2.0, freqs[2] * 2.0))
        arp[mask] = 0.08 * np.sin(2.0 * np.pi * arp_f * tm) * step_env[mask]

    # Fade in 1.5s, fade out 2.5s
    env_master = np.ones(n, dtype=np.float64)
    fi = int(1.5 * sr)
    fo = int(2.5 * sr)
    env_master[:fi] = np.linspace(0.0, 1.0, fi)
    env_master[-fo:] = np.linspace(1.0, 0.0, fo)

    mix = np.tanh((kick + hihat + pad + arp) * 1.15) * 0.72 * env_master
    pcm = (mix * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())

    # Compute per-frame waveform peaks for Timeline display
    peaks: list[float] = []
    spf = max(1, n // TOTAL_FRAMES)
    for f in range(TOTAL_FRAMES):
        seg = np.abs(mix[f * spf : (f + 1) * spf])
        peaks.append(float(np.max(seg)) if seg.size else 0.0)
    return peaks


# ── Build the Full 6-Act Showcase Document ────────────────────────────────────

def build_showcase_document() -> Document:
    doc = Document(
        name="2D Animation Studio Pro — Motion Showcase",
        width=W,
        height=H,
        fps=FPS,
        total_frames=TOTAL_FRAMES,
        background_color="#090D16",
    )

    # 0. Subtle modern camera zoom & breathing across the 6 acts
    cam_z = doc.camera_tracks["zoom"]
    cam_z.set_keyframe(0, 1.0, InterpolationType.EASE_OUT)
    cam_z.set_keyframe(120, 1.06, InterpolationType.SMOOTH)
    cam_z.set_keyframe(240, 1.0, InterpolationType.EASE_IN_OUT)
    cam_z.set_keyframe(480, 1.05, InterpolationType.SMOOTH)
    cam_z.set_keyframe(768, 1.0, InterpolationType.EASE_IN_OUT)
    cam_z.set_keyframe(1008, 1.06, InterpolationType.SMOOTH)
    cam_z.set_keyframe(1224, 1.08, InterpolationType.EASE_OUT)
    cam_z.set_keyframe(1439, 1.0, InterpolationType.SMOOTH)

    # ── LAYER 1: Deep Obsidian Backdrop + Neon Perspective Grid ──────────────
    bg = VectorLayer(name="01_Background_Grid")
    bg.paths.append(
        make_rect_path("BG_Fill", -120, -120, W + 240, H + 240, ShapeStyle(fill_color="#090D16", stroke_enabled=False))
    )
    grid_style = ShapeStyle(fill_enabled=False, stroke_color="#1B2845", stroke_width=1.2, opacity=0.45)
    for gx in range(0, W + 1, 80):
        bg.paths.append(make_line_path(f"GridV_{gx}", [(gx, 0), (gx, H)], grid_style))
    for gy in range(0, H + 1, 80):
        bg.paths.append(make_line_path(f"GridH_{gy}", [(0, gy), (W, gy)], grid_style))
    doc.layers.append(bg)

    # ── LAYER 2: Dual Sweeping Ambient Neon Lights (LightLayer) ──────────────
    light_cyan = LightLayer(
        name="02_Light_Cyan_Glow",
        light_color="#38BDF8",
        intensity=0.55,
        radius=520.0,
        edge_blur=0.85,
        light_x=260.0,
        light_y=180.0,
    )
    lx = light_cyan.tracks.setdefault("light_x", KeyframeTrack("light_x", 260.0))
    ly = light_cyan.tracks.setdefault("light_y", KeyframeTrack("light_y", 180.0))
    lx.set_keyframe(0, 220.0, InterpolationType.SMOOTH)
    lx.set_keyframe(360, 1020.0, InterpolationType.SMOOTH)
    lx.set_keyframe(720, 260.0, InterpolationType.CYCLE)
    lx.keyframes[-1].cycle_mode = "absolute"
    lx.keyframes[-1].cycle_target = 0
    ly.set_keyframe(0, 180.0, InterpolationType.SMOOTH)
    ly.set_keyframe(360, 520.0, InterpolationType.SMOOTH)
    ly.set_keyframe(720, 180.0, InterpolationType.CYCLE)
    ly.keyframes[-1].cycle_mode = "absolute"
    ly.keyframes[-1].cycle_target = 0
    doc.layers.append(light_cyan)

    light_mag = LightLayer(
        name="03_Light_Magenta_Glow",
        light_color="#EC4899",
        intensity=0.45,
        radius=480.0,
        edge_blur=0.88,
        light_x=1020.0,
        light_y=540.0,
    )
    mx = light_mag.tracks.setdefault("light_x", KeyframeTrack("light_x", 1020.0))
    mx.set_keyframe(0, 1040.0, InterpolationType.SMOOTH)
    mx.set_keyframe(420, 240.0, InterpolationType.SMOOTH)
    mx.set_keyframe(840, 1040.0, InterpolationType.CYCLE)
    mx.keyframes[-1].cycle_mode = "absolute"
    mx.keyframes[-1].cycle_target = 0
    doc.layers.append(light_mag)

    # ── LAYER 3: Subtle Ambient Floating Neon Particles ──────────────────────
    particles = ParticleLayer(
        name="04_Ambient_Particles",
        particle_preset="sparkles",
        particle_count=42,
        velocity=1.4,
        particle_size=4.0,
        color_start="#5EEAD4",
        color_end="#EC4899",
        emitter_width=1280.0,
    )
    doc.layers.append(particles)

    # ══════════════════════════════════════════════════════════════════════════
    # ACT 1 (0s–10s | f 0–240): HERO INTRO — "2D ANIMATION STUDIO PRO"
    # ══════════════════════════════════════════════════════════════════════════
    act1_rings = VectorLayer(name="Act1_Hero_Rings")
    act1_rings.origin_x, act1_rings.origin_y = W * 0.5, H * 0.5
    act1_rings.paths.append(
        make_ellipse_path(
            "Outer_Ring", W * 0.5, H * 0.5, 245, 245,
            ShapeStyle(fill_enabled=False, stroke_color="#38BDF8", stroke_width=3.5, stroke_dashed=True, glow_enabled=True, glow_color="#38BDF8"),
        )
    )
    act1_rings.paths.append(
        make_ellipse_path(
            "Inner_Ring", W * 0.5, H * 0.5, 195, 195,
            ShapeStyle(fill_enabled=False, stroke_color="#EC4899", stroke_width=2.5, glow_enabled=True, glow_color="#EC4899"),
        )
    )
    act1_rings.tracks["scale_x"].set_keyframe(0, 0.2, InterpolationType.ELASTIC)
    act1_rings.tracks["scale_x"].set_keyframe(42, 1.0, InterpolationType.SMOOTH)
    act1_rings.tracks["scale_y"].set_keyframe(0, 0.2, InterpolationType.ELASTIC)
    act1_rings.tracks["scale_y"].set_keyframe(42, 1.0, InterpolationType.SMOOTH)
    act1_rings.tracks["rotation"].set_keyframe(0, 0.0, InterpolationType.LINEAR)
    act1_rings.tracks["rotation"].set_keyframe(240, 120.0, InterpolationType.LINEAR)
    set_vis_window(act1_rings, 0, 238, fade=12)
    doc.layers.append(act1_rings)

    act1_pill = VectorLayer(name="Act1_Badge_Pill")
    act1_pill.paths.append(
        make_rect_path(
            "Pill", W * 0.5 - 155, 212, 310, 42,
            ShapeStyle(fill_color="#13253A", stroke_color="#38BDF8", stroke_width=2.0, glow_enabled=True, glow_color="#38BDF8"),
            radius=21.0,
        )
    )
    act1_pill.tracks["y"].set_keyframe(0, -60.0, InterpolationType.BACK_OUT)
    act1_pill.tracks["y"].set_keyframe(28, 0.0, InterpolationType.SMOOTH)
    set_vis_window(act1_pill, 0, 236, fade=10)
    doc.layers.append(act1_pill)

    doc.layers.append(make_text("Act1_Badge_Txt", "NEXT-GEN 2D STUDIO", W * 0.5, 241, 16.0, "#5EEAD4", 6, 236, motion_mode="fade"))
    doc.layers.append(make_text("Act1_Title_Main", "2D ANIMATION STUDIO", W * 0.5, 345, 56.0, "#F8FAFC", 12, 238, motion_mode="pop", outline_width=4.0))
    doc.layers.append(make_text("Act1_Title_Sub", "VECTOR  •  BONE IK  •  MOTION GRAPHS  •  3D STAGE", W * 0.5, 408, 20.0, "#38BDF8", 28, 238, motion_mode="slide_up"))
    doc.layers.append(make_text("Act1_Title_Khmer", "កម្មវិធីបង្កើតគំនូរជីវចល និង Motion Graphics ទំនើប", W * 0.5, 470, 22.0, "#F472B6", 44, 238, font_family="Khmer OS Battambang", motion_mode="fade"))

    # ══════════════════════════════════════════════════════════════════════════
    # ACT 2 (10s–20s | f 240–480): SMART VECTOR & 28 ARTIST BRUSHES
    # ══════════════════════════════════════════════════════════════════════════
    act2_card = VectorLayer(name="Act2_Vector_Card")
    act2_card.paths.append(
        make_rect_path(
            "GlassCard", 660, 155, 540, 390,
            ShapeStyle(fill_color="#121A2C", stroke_color="#38BDF8", stroke_width=2.4, opacity=0.92, glow_enabled=True, glow_color="#38BDF8"),
            radius=22.0,
        )
    )
    # Stylish curved Bezier ribbon inside the artboard card
    ribbon = VectorPath(
        name="NeonRibbon",
        points=[
            VectorPoint(Vec2(720, 440), handle_out=Vec2(790, 210)),
            VectorPoint(Vec2(930, 320), handle_in=Vec2(860, 210), handle_out=Vec2(1000, 430)),
            VectorPoint(Vec2(1135, 240), handle_in=Vec2(1065, 430)),
        ],
        closed=False,
        style=ShapeStyle(fill_enabled=False, stroke_color="#A3E635", stroke_width=9.0, glow_enabled=True, glow_color="#A3E635"),
    )
    act2_card.paths.append(ribbon)
    # Bezier control anchor dots on the ribbon
    for idx_n, (nx, ny) in enumerate([(720, 440), (930, 320), (1135, 240)]):
        act2_card.paths.append(
            make_ellipse_path(f"Node_{idx_n}", nx, ny, 9, 9, ShapeStyle(fill_color="#FFFFFF", stroke_color="#EC4899", stroke_width=3.0))
        )
    # Live stroke_exposure animation drawing the card & ribbon
    act2_card.tracks["x"].set_keyframe(240, 220.0, InterpolationType.BACK_OUT)
    act2_card.tracks["x"].set_keyframe(276, 0.0, InterpolationType.SMOOTH)
    se_tr = act2_card.tracks.setdefault("stroke_exposure", KeyframeTrack("stroke_exposure", 1.0))
    se_tr.set_keyframe(240, 0.05, InterpolationType.EASE_IN_OUT)
    se_tr.set_keyframe(335, 1.0, InterpolationType.LINEAR)
    set_vis_window(act2_card, 240, 478, fade=10)
    doc.layers.append(act2_card)

    doc.layers.append(make_text("Act2_Tag", "01  /  DRAW & PAINT", 78, 200, 15.0, "#A3E635", 244, 478, align="left", motion_mode="fade"))
    doc.layers.append(make_text("Act2_Title1", "SMART VECTOR", 78, 260, 40.0, "#F8FAFC", 250, 478, align="left", motion_mode="slide_up"))
    doc.layers.append(make_text("Act2_Title2", "& 28 BRUSHES", 78, 312, 40.0, "#38BDF8", 258, 478, align="left", motion_mode="slide_up"))
    doc.layers.append(make_text("Act2_Desc1", "• Freehand, Bezier & Line Width Lasso", 78, 376, 17.0, "#CBD5E1", 268, 478, align="left", motion_mode="fade"))
    doc.layers.append(make_text("Act2_Desc2", "• OpenCV Smart Paint Bucket Fill", 78, 412, 17.0, "#CBD5E1", 282, 478, align="left", motion_mode="fade"))
    doc.layers.append(make_text("Act2_Khmer", "គូរវ៉ិចទ័រ ជក់ 28 ប្រភេទ និងចាក់ពណ៌ឆ្លាតវៃ", 78, 466, 18.0, "#5EEAD4", 296, 478, align="left", font_family="Khmer OS Battambang", motion_mode="fade"))

    # ══════════════════════════════════════════════════════════════════════════
    # ACT 3 (20s–32s | f 480–768): PRO BONE RIGGING & 2-BONE IK (LIVE HERO RIG!)
    # ══════════════════════════════════════════════════════════════════════════
    rig = BoneLayer(name="Act3_Cyber_Mascot_Rig")
    b_torso = Bone(name="Torso", position=Vec2(960, 430), angle=-90.0, length=110.0)
    b_head = Bone(name="Head", position=Vec2(0, 0), angle=0.0, length=75.0, parent_id=b_torso.id)
    b_arm_l = Bone(name="Arm_L", position=Vec2(-18, -42), angle=-135.0, length=88.0, parent_id=b_torso.id)
    b_arm_r = Bone(name="Arm_R", position=Vec2(-18, 42), angle=55.0, length=88.0, parent_id=b_torso.id)
    b_leg_l = Bone(name="Leg_L", position=Vec2(-110, -24), angle=195.0, length=105.0, parent_id=b_torso.id)
    b_leg_r = Bone(name="Leg_R", position=Vec2(-110, 24), angle=165.0, length=105.0, parent_id=b_torso.id)
    rig.bones = [b_torso, b_head, b_arm_l, b_arm_r, b_leg_l, b_leg_r]

    # Bind sleek neon robot/mascot parts to each bone (bone-local coords: +X = along bone from 0..length!)
    torso_v = VectorLayer(name="Mascot_Torso", bound_bone_id=b_torso.id)
    torso_v.paths.append(make_rect_path("Body", -8, -46, 122, 92, ShapeStyle(fill_color="#1E293B", stroke_color="#38BDF8", stroke_width=3.5, glow_enabled=True, glow_color="#38BDF8"), radius=24.0))
    torso_v.paths.append(make_ellipse_path("Core", 58, 0, 18, 18, ShapeStyle(fill_color="#00E5FF", stroke_color="#FFFFFF", stroke_width=2.5)))

    head_v = VectorLayer(name="Mascot_Head", bound_bone_id=b_head.id)
    head_v.paths.append(make_rect_path("Helmet", 6, -50, 88, 100, ShapeStyle(fill_color="#0F172A", stroke_color="#EC4899", stroke_width=3.5, glow_enabled=True, glow_color="#EC4899"), radius=28.0))
    head_v.paths.append(make_rect_path("Visor", 32, -34, 34, 68, ShapeStyle(fill_color="#0B1325", stroke_color="#38BDF8", stroke_width=2.2), radius=12.0))
    head_v.paths.append(make_ellipse_path("EyeL", 49, -15, 7, 8, ShapeStyle(fill_color="#5EEAD4", stroke_enabled=False)))
    head_v.paths.append(make_ellipse_path("EyeR", 49, 15, 7, 8, ShapeStyle(fill_color="#5EEAD4", stroke_enabled=False)))

    arm_l_v = VectorLayer(name="Mascot_Arm_L", bound_bone_id=b_arm_l.id)
    arm_l_v.paths.append(make_rect_path("ArmL", -6, -12, 94, 24, ShapeStyle(fill_color="#38BDF8", stroke_color="#0F172A", stroke_width=2.5, glow_enabled=True, glow_color="#38BDF8"), radius=12.0))

    arm_r_v = VectorLayer(name="Mascot_Arm_R", bound_bone_id=b_arm_r.id)
    arm_r_v.paths.append(make_rect_path("ArmR", -6, -12, 94, 24, ShapeStyle(fill_color="#EC4899", stroke_color="#0F172A", stroke_width=2.5, glow_enabled=True, glow_color="#EC4899"), radius=12.0))

    leg_l_v = VectorLayer(name="Mascot_Leg_L", bound_bone_id=b_leg_l.id)
    leg_l_v.paths.append(make_rect_path("LegL", -6, -14, 112, 28, ShapeStyle(fill_color="#334155", stroke_color="#38BDF8", stroke_width=2.5), radius=12.0))

    leg_r_v = VectorLayer(name="Mascot_Leg_R", bound_bone_id=b_leg_r.id)
    leg_r_v.paths.append(make_rect_path("LegR", -6, -14, 112, 28, ShapeStyle(fill_color="#334155", stroke_color="#38BDF8", stroke_width=2.5), radius=12.0))

    rig.children = [leg_l_v, leg_r_v, torso_v, arm_l_v, arm_r_v, head_v]

    # Moho Pro CYCLE walk & enthusiastic wave animation (relative bone angles!)
    def _cycle_bone(bone_id: str, frames_vals: list[tuple[int, float]]) -> None:
        tr = KeyframeTrack(f"{bone_id}:angle", frames_vals[0][1])
        for f, val in frames_vals:
            tr.set_keyframe(f, val, InterpolationType.SMOOTH)
        tr.keyframes[-1].interpolation = InterpolationType.CYCLE
        tr.keyframes[-1].cycle_mode = "absolute"
        tr.keyframes[-1].cycle_target = frames_vals[0][0]
        rig.bone_tracks[f"{bone_id}:angle"] = tr

    _cycle_bone(b_arm_r.id, [(480, 35.0), (496, 85.0), (512, 35.0)])
    _cycle_bone(b_arm_l.id, [(480, -145.0), (500, -115.0), (520, -145.0)])
    _cycle_bone(b_leg_l.id, [(480, 205.0), (498, 160.0), (516, 205.0)])
    _cycle_bone(b_leg_r.id, [(480, 155.0), (498, 200.0), (516, 155.0)])
    _cycle_bone(b_head.id, [(480, -8.0), (504, 8.0), (528, -8.0)])
    rig.tracks["y"].set_keyframe(480, 40.0, InterpolationType.BACK_OUT)
    rig.tracks["y"].set_keyframe(508, 0.0, InterpolationType.SMOOTH)
    set_vis_window(rig, 480, 766, fade=10)
    doc.layers.append(rig)

    doc.layers.append(make_text("Act3_Tag", "02  /  RIGGING & IK", 78, 195, 15.0, "#EC4899", 484, 766, align="left", motion_mode="fade"))
    doc.layers.append(make_text("Act3_Title1", "PRO BONE RIGGING", 78, 255, 38.0, "#F8FAFC", 490, 766, align="left", motion_mode="pop"))
    doc.layers.append(make_text("Act3_Title2", "& 2-BONE IK", 78, 306, 38.0, "#EC4899", 498, 766, align="left", motion_mode="pop"))
    doc.layers.append(make_text("Act3_Desc1", "• Analytical 2-Bone IK + 1-Click Knee Flip", 78, 370, 17.0, "#CBD5E1", 508, 766, align="left", motion_mode="fade"))
    doc.layers.append(make_text("Act3_Desc2", "• Moho Pro Cycle Loop & Smart Bones", 78, 406, 17.0, "#CBD5E1", 522, 766, align="left", motion_mode="fade"))
    doc.layers.append(make_text("Act3_Khmer", "ប្រព័ន្ធឆ្អឹង IK ទំនើប និង Cycle ដើរស្វ័យប្រវត្តិ", 78, 462, 18.0, "#5EEAD4", 536, 766, align="left", font_family="Khmer OS Battambang", motion_mode="fade"))

    # ══════════════════════════════════════════════════════════════════════════
    # ACT 4 (32s–42s | f 768–1008): CAPCUT MOTION GRAPHS & MOTION SPACING
    # ══════════════════════════════════════════════════════════════════════════
    act4_card = VectorLayer(name="Act4_MotionGraph_Card")
    act4_card.paths.append(
        make_rect_path(
            "GraphPanel", 650, 165, 550, 370,
            ShapeStyle(fill_color="#0E131F", stroke_color="#00D4E5", stroke_width=2.4, opacity=0.94, glow_enabled=True, glow_color="#00D4E5"),
            radius=20.0,
        )
    )
    # Dashed horizontal grid lines inside graph card
    g_pen = ShapeStyle(fill_enabled=False, stroke_color="#334155", stroke_width=1.2, stroke_dashed=True)
    for gy in (240, 315, 390, 465):
        act4_card.paths.append(make_line_path(f"GLine_{gy}", [(690, gy), (1160, gy)], g_pen))
    # CapCut cyan bounce curve preview
    bounce_pts = [
        (690, 465), (755, 225), (825, 400), (890, 225),
        (955, 345), (1015, 225), (1075, 290), (1160, 225),
    ]
    act4_card.paths.append(
        make_line_path("CyanCurve", bounce_pts, ShapeStyle(fill_enabled=False, stroke_color="#00E5FF", stroke_width=3.8, glow_enabled=True, glow_color="#00E5FF"))
    )
    for i_p, (bx, by) in enumerate(bounce_pts):
        act4_card.paths.append(
            make_ellipse_path(f"Dot_{i_p}", bx, by, 8.5, 8.5, ShapeStyle(fill_color="#0A0D12", stroke_color="#FFFFFF", stroke_width=2.6))
        )
    act4_card.tracks["scale_x"].set_keyframe(768, 0.75, InterpolationType.BACK_OUT)
    act4_card.tracks["scale_x"].set_keyframe(800, 1.0, InterpolationType.SMOOTH)
    act4_card.tracks["scale_y"].set_keyframe(768, 0.75, InterpolationType.BACK_OUT)
    act4_card.tracks["scale_y"].set_keyframe(800, 1.0, InterpolationType.SMOOTH)
    act4_card.origin_x, act4_card.origin_y = 925.0, 350.0
    set_vis_window(act4_card, 768, 1006, fade=10)
    doc.layers.append(act4_card)

    # Live neon orb demonstrating Custom Curve + Motion Spacing along a curved arc!
    orb = VectorLayer(name="Act4_Bouncing_Orb")
    orb.paths.append(
        make_ellipse_path("NeonOrb", 0, 0, 22, 22, ShapeStyle(fill_color="#00E5FF", stroke_color="#FFFFFF", stroke_width=3.0, glow_enabled=True, glow_color="#00E5FF"))
    )
    orb.tracks["x"].set_keyframe(780, 710.0, InterpolationType.LINEAR)
    orb.tracks["x"].set_keyframe(880, 1140.0, InterpolationType.LINEAR)
    orb.tracks["x"].set_keyframe(980, 710.0, InterpolationType.LINEAR)
    orb.tracks["y"].set_keyframe(780, 560.0, InterpolationType.BOUNCE_3)
    orb.tracks["y"].set_keyframe(880, 560.0, InterpolationType.BOUNCE_2)
    orb.tracks["y"].set_keyframe(980, 560.0, InterpolationType.SMOOTH)
    orb.motion_handles[780] = (120.0, -95.0, -120.0, -95.0)
    orb.motion_timing[780] = 2.1  # Dense start -> fast end showcase!
    # Also showcase custom_curve on orb scale bounce
    ks = orb.tracks["scale_x"].set_keyframe(780, 0.7, InterpolationType.SMOOTH)
    orb.tracks["scale_x"].set_keyframe(880, 1.25, InterpolationType.SMOOTH)
    ks.custom_curve = [(0.0, 0.0), (0.25, 1.15), (0.5, 0.55), (0.75, 1.05), (1.0, 1.0)]
    set_vis_window(orb, 774, 1006, fade=8)
    doc.layers.append(orb)

    doc.layers.append(make_text("Act4_Tag", "03  /  TIMING & CURVES", 78, 195, 15.0, "#00E5FF", 772, 1006, align="left", motion_mode="fade"))
    doc.layers.append(make_text("Act4_Title1", "MOTION GRAPHS", 78, 255, 38.0, "#F8FAFC", 778, 1006, align="left", motion_mode="slide_up"))
    doc.layers.append(make_text("Act4_Title2", "& CUSTOM CURVES", 78, 306, 38.0, "#00E5FF", 786, 1006, align="left", motion_mode="slide_up"))
    doc.layers.append(make_text("Act4_Desc1", "• 18 Presets + Custom (+ / -) Curve Editor", 78, 370, 17.0, "#CBD5E1", 796, 1006, align="left", motion_mode="fade"))
    doc.layers.append(make_text("Act4_Desc2", "• Curve-Locked Motion Spacing (Slide x)", 78, 406, 17.0, "#CBD5E1", 810, 1006, align="left", motion_mode="fade"))
    doc.layers.append(make_text("Act4_Khmer", "ក្រាហ្វចលនា កែចំណុច + / - និងរំកិល x លើខ្សែ", 78, 462, 18.0, "#5EEAD4", 824, 1006, align="left", font_family="Khmer OS Battambang", motion_mode="fade"))

    # ══════════════════════════════════════════════════════════════════════════
    # ACT 5 (42s–51s | f 1008–1224): LIGHTING, COLOR FX & 3D LOW-POLY STAGE
    # ══════════════════════════════════════════════════════════════════════════
    act5_cards = GroupLayer(name="Act5_Feature_Cards")
    card_specs = [
        ("Card_Lights", 130, 340, "#38BDF8", "CINEMATIC LIGHTS"),
        ("Card_ColorFX", 490, 340, "#F472B6", "16 COLOR FX"),
        ("Card_3DScene", 850, 340, "#A3E635", "3D LOW-POLY STAGE"),
    ]
    act5_labels: list[TextLayer] = []
    for idx_c, (cname, cx, cy, col, label) in enumerate(card_specs):
        cv = VectorLayer(name=cname)
        cv.origin_x, cv.origin_y = cx + 150, cy + 95
        cv.paths.append(
            make_rect_path(
                f"{cname}_Box", cx, cy, 300, 190,
                ShapeStyle(fill_color="#131B2E", stroke_color=col, stroke_width=2.6, glow_enabled=True, glow_color=col),
                radius=18.0,
            )
        )
        # Decorative glowing crystal/icon inside each card
        cv.paths.append(
            make_line_path(
                f"{cname}_Gem",
                [(cx + 150, cy + 28), (cx + 188, cy + 72), (cx + 150, cy + 116), (cx + 112, cy + 72)],
                ShapeStyle(fill_color=col, stroke_color="#FFFFFF", stroke_width=2.0, opacity=0.88),
                closed=True,
            )
        )
        f_st = 1012 + idx_c * 14
        cv.tracks["y"].set_keyframe(f_st, 90.0, InterpolationType.BACK_OUT)
        cv.tracks["y"].set_keyframe(f_st + 24, 0.0, InterpolationType.SMOOTH)
        set_vis_window(cv, f_st, 1222, fade=10)
        act5_cards.children.append(cv)
        act5_labels.append(make_text(f"{cname}_Lbl", label, cx + 150, cy + 158, 17.0, "#F8FAFC", f_st + 10, 1222, motion_mode="fade"))
    doc.layers.append(act5_cards)
    doc.layers.extend(act5_labels)

    doc.layers.append(make_text("Act5_Tag", "04  /  FINISHING & EXPORT", W * 0.5, 165, 16.0, "#A3E635", 1010, 1222, motion_mode="fade"))
    doc.layers.append(make_text("Act5_Title", "LIGHTS • COLOR FX • 3D SCENE", W * 0.5, 232, 46.0, "#F8FAFC", 1016, 1222, motion_mode="pop"))
    doc.layers.append(make_text("Act5_Khmer", "ភ្លើងបំភ្លឺ ពណ៌កុន 16 ប្រភេទ ឆាក 3D និង Aspect Ratio គ្រប់ទំហំ", W * 0.5, 290, 21.0, "#5EEAD4", 1028, 1222, font_family="Khmer OS Battambang", motion_mode="fade"))

    # ══════════════════════════════════════════════════════════════════════════
    # ACT 6 (51s–60s | f 1224–1440): GRAND FINALE — "CREATE WITHOUT LIMITS"
    # ══════════════════════════════════════════════════════════════════════════
    finale_emblem = VectorLayer(name="Act6_Finale_Emblem")
    finale_emblem.origin_x, finale_emblem.origin_y = W * 0.5, H * 0.5
    finale_emblem.paths.append(
        make_ellipse_path(
            "Finale_Outer", W * 0.5, H * 0.5, 270, 270,
            ShapeStyle(fill_enabled=False, stroke_color="#5EEAD4", stroke_width=3.2, stroke_dashed=True, glow_enabled=True, glow_color="#5EEAD4"),
        )
    )
    finale_emblem.paths.append(
        make_ellipse_path(
            "Finale_Inner", W * 0.5, H * 0.5, 215, 215,
            ShapeStyle(fill_enabled=False, stroke_color="#8B5CF6", stroke_width=2.5, glow_enabled=True, glow_color="#8B5CF6"),
        )
    )
    finale_emblem.tracks["scale_x"].set_keyframe(1224, 0.3, InterpolationType.ELASTIC)
    finale_emblem.tracks["scale_x"].set_keyframe(1272, 1.0, InterpolationType.SMOOTH)
    finale_emblem.tracks["scale_y"].set_keyframe(1224, 0.3, InterpolationType.ELASTIC)
    finale_emblem.tracks["scale_y"].set_keyframe(1272, 1.0, InterpolationType.SMOOTH)
    finale_emblem.tracks["rotation"].set_keyframe(1224, 0.0, InterpolationType.LINEAR)
    finale_emblem.tracks["rotation"].set_keyframe(1439, -90.0, InterpolationType.LINEAR)
    set_vis_window(finale_emblem, 1224, 1439, fade=14)
    doc.layers.append(finale_emblem)

    doc.layers.append(make_text("Act6_Hero", "CREATE WITHOUT LIMITS", W * 0.5, 330, 56.0, "#F8FAFC", 1234, 1439, motion_mode="pop", outline_width=4.0))
    doc.layers.append(make_text("Act6_Sub", "2D ANIMATION STUDIO PRO  •  BUILT FOR MODERN CREATORS", W * 0.5, 396, 20.0, "#38BDF8", 1252, 1439, motion_mode="slide_up"))
    doc.layers.append(make_text("Act6_Khmer", "បង្កើតគំនូរជីវចល និងវីដេអូ Motion ដូចអ្នកជំនាញ!", W * 0.5, 458, 24.0, "#F472B6", 1268, 1439, font_family="Khmer OS Battambang", motion_mode="fade"))

    # ── GLOBAL OVERLAY: Sleek Bottom 60s Progress Bar ────────────────────────
    prog_bg = VectorLayer(name="HUD_Progress_Bar")
    prog_bg.paths.append(make_rect_path("BarTrack", 80, H - 36, W - 160, 6, ShapeStyle(fill_color="#1E293B", stroke_enabled=False), radius=3.0))
    doc.layers.append(prog_bg)

    prog_fill = VectorLayer(name="HUD_Progress_Fill")
    prog_fill.origin_x, prog_fill.origin_y = 80.0, float(H - 33)
    prog_fill.paths.append(
        make_rect_path("BarFill", 80, H - 36, W - 160, 6, ShapeStyle(fill_color="#38BDF8", stroke_enabled=False, glow_enabled=True, glow_color="#38BDF8"), radius=3.0)
    )
    prog_fill.tracks["scale_x"].set_keyframe(0, 0.01, InterpolationType.LINEAR)
    prog_fill.tracks["scale_x"].set_keyframe(TOTAL_FRAMES - 1, 1.0, InterpolationType.LINEAR)
    doc.layers.append(prog_fill)

    # ── 60s Modern Electronic Synth BGM AudioTrack ───────────────────────────
    peaks = generate_modern_bgm(OUT_BGM, duration_s=60.0)
    doc.audio_tracks.append(
        AudioTrack(
            id="bgm_modern_motion",
            name="Modern Motion BGM (60s)",
            file_path=str(OUT_BGM),
            start_frame=0,
            volume=0.85,
            category="bg_music",
            waveform_peaks=peaks,
        )
    )
    return doc


def main() -> None:
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtWidgets import QApplication
    from src.engine.renderer import render_to_qimage

    app = QApplication([])
    doc = build_showcase_document()

    # Render cover image at frame 60 (Act 1 hero reveal) and preview frames across acts
    def _render_png(frame: int, out_path: Path) -> bytes:
        img = render_to_qimage(doc, float(frame), show_bones=False)
        img.save(str(out_path))
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "PNG")
        return bytes(buf.data())

    cover_bytes = _render_png(60, OUT_COVER)
    _render_png(340, OUT_DIR / "preview_act2_vector.png")
    _render_png(540, OUT_DIR / "preview_act3_rig.png")
    _render_png(840, OUT_DIR / "preview_act4_graphs.png")
    _render_png(1080, OUT_DIR / "preview_act5_fx.png")
    _render_png(1320, OUT_DIR / "preview_act6_finale.png")

    save_project(doc, OUT_ANIM, preview_bytes=cover_bytes)
    print(f"SAVED_PROJECT_OK: {OUT_ANIM} ({OUT_ANIM.stat().st_size} bytes), layers={len(doc.layers)}, frames={doc.total_frames}")


if __name__ == "__main__":
    main()
