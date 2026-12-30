"""Generate mt-app-motion-10min/mt_app_motion_10min.anim (14,400 frames @ 24fps, 1280x720)
with 60 visually distinct, continuously animated shots across all 6 Acts.
"""
from __future__ import annotations

import json
import math
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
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
    ParticleLayer,
    TextLayer,
    VectorLayer,
)
from src.core.model.shapes import (
    VectorPath,
    VectorPoint,
    make_ellipse_path,
    make_named_shape_path,
    make_rectangle_path,
    make_star_path,
    make_triangle_path,
)
from src.core.model.types import InterpolationType, ShapeStyle
from src.core.serialization.project_io import save_project

OUT_DIR = Path(__file__).resolve().parent
TIMELINE_JSON = OUT_DIR / "03_motion_prompts_timeline.json"
OUT_ANIM = OUT_DIR / "mt_app_motion_10min.anim"
OUT_BGM = OUT_DIR / "bgm_mt_app.wav"

W, H, FPS, TOTAL_FRAMES = 1280, 720, 24, 14400


def _set_vis(layer, f_in: int, f_out: int, fade: int = 8) -> None:
    op = layer.tracks["opacity"]
    op.default_value = 0.0
    if f_in > 0:
        op.set_keyframe(0, 0.0, InterpolationType.STEP)
        op.set_keyframe(max(0, f_in - 1), 0.0, InterpolationType.SMOOTH)
    op.set_keyframe(f_in, 0.0, InterpolationType.EASE_OUT)
    op.set_keyframe(min(TOTAL_FRAMES - 1, f_in + fade), 1.0, InterpolationType.LINEAR)
    op.set_keyframe(max(f_in + fade + 1, f_out - fade), 1.0, InterpolationType.EASE_IN)
    op.set_keyframe(min(TOTAL_FRAMES - 1, f_out), 0.0, InterpolationType.STEP)


def _make_text(name: str, text: str, x: float, y: float, size: float, color: str, motion_mode: str = "slide_up") -> TextLayer:
    tl = TextLayer(
        name=name,
        text=text,
        font_size=size,
        text_color=color,
        bold=True,
        align="center",
        motion_mode=motion_mode,
        outline_color="#050814",
        outline_width=2.5,
    )
    tl.tracks["x"].default_value = x
    tl.tracks["y"].default_value = y
    return tl


def _glass(name: str, x: float, y: float, w: float, h: float, border: str = "#38BDF8", alpha: float = 0.72) -> VectorPath:
    vp = make_named_shape_path(
        "rounded_rect", x, y, w, h,
        ShapeStyle(fill_color="#0F172A", opacity=alpha, stroke_color=border, stroke_width=2.0),
    )
    vp.style.shadow_enabled = True
    vp.name = name
    return vp


def _build_maya_rig() -> BoneLayer:
    maya = BoneLayer(name="Maya (Creator Rig)")
    maya.tracks["x"].default_value = 180.0
    maya.tracks["y"].default_value = 480.0
    _set_vis(maya, 0, 2160, fade=10)

    b_root = Bone(id="m_root", name="Root", position=Vec2(0, 0), length=70.0, angle=-90.0)
    b_head = Bone(id="m_head", name="Head", parent_id="m_root", position=Vec2(0, -6), length=50.0, angle=0.0)
    b_rarm = Bone(id="m_rarm", name="RightArm", parent_id="m_root", position=Vec2(24, 12), length=55.0, angle=-30.0)
    maya.bones = [b_root, b_head, b_rarm]

    v = VectorLayer(name="Maya Body")
    torso = make_named_shape_path("rounded_rect", -26, -70, 52, 74, ShapeStyle(fill_color="#818CF8", stroke_color="#0F172A", stroke_width=2.5))
    head = make_ellipse_path(0, -106, 30, 30, ShapeStyle(fill_color="#FDBA74", stroke_color="#0F172A", stroke_width=2.5))
    arm = make_named_shape_path("capsule", 22, -62, 48, 15, ShapeStyle(fill_color="#FDBA74", stroke_color="#0F172A", stroke_width=2.0))
    v.paths = [torso, arm, head]
    for p in arm.points:
        p.bone_weights = {"m_rarm": 1.0}
    for p in head.points:
        p.bone_weights = {"m_head": 1.0}
    maya.children = [v]

    t_arm = KeyframeTrack("m_rarm:angle", -30.0)
    for f in range(0, 2160, 48):
        t_arm.set_keyframe(f, -30.0 + math.sin(f * 0.08) * 24.0, InterpolationType.SMOOTH)
    maya.bone_tracks["m_rarm:angle"] = t_arm
    return maya


def _build_shot_visuals(idx: int, seg: dict, f_in: int, f_out: int, accent: str) -> list:
    """Build distinct animated UI/motion layers tailored to each specific shot."""
    layers: list = []
    act_key = seg["act"].split(":")[0]
    beat = seg["story_beat"].lower()

    # Shot-specific hero motion layer(s)
    v_main = VectorLayer(name=f"Visual_{seg['shot_id']}")

    if act_key == "Act 1":
        if "tab" in beat or "folder" in beat:
            # Stacked overlapping chaotic browser tabs flying apart
            v_main.paths = [
                _glass(f"Tab_{k}", -240 + k * 55, -130 + k * 32, 260, 150, border="#EF4444" if k % 2 == 0 else "#F97316", alpha=0.80)
                for k in range(5)
            ]
            v_main.tracks["x"].set_keyframe(f_in, 480.0, InterpolationType.EASE_OUT)
            v_main.tracks["x"].set_keyframe(f_out - 20, 740.0, InterpolationType.SMOOTH)
            v_main.tracks["y"].default_value = 385.0
        elif "alert" in beat or "focus" in beat or "notification" in beat:
            # Pulsing red warning triangles & stalled progress bar
            v_main.paths = [
                make_triangle_path(-160, -90, 90, 80, ShapeStyle(fill_color="#EF4444", stroke_color="#FCA5A5", stroke_width=2.5)),
                make_triangle_path(80, -70, 70, 62, ShapeStyle(fill_color="#F97316", stroke_color="#FDE047", stroke_width=2.0)),
                make_named_shape_path("capsule", -180, 60, 360, 24, ShapeStyle(fill_color="#1E293B", stroke_color="#EF4444", stroke_width=2.0)),
                make_named_shape_path("capsule", -174, 65, 90, 14, ShapeStyle(fill_color="#EF4444", stroke_enabled=False)),
            ]
            v_main.tracks["x"].default_value = 640.0
            v_main.tracks["y"].default_value = 390.0
            for k in range(0, 240, 30):
                s = 1.0 + 0.08 * (1 if (k // 30) % 2 == 0 else -1)
                v_main.tracks["scale_x"].set_keyframe(f_in + k, s, InterpolationType.SMOOTH)
                v_main.tracks["scale_y"].set_keyframe(f_in + k, s, InterpolationType.SMOOTH)
        elif "horizon" in beat or "problem" in beat:
            # Emerging glowing cyan smartphone
            v_main.paths = [
                make_ellipse_path(0, 0, 160, 200, ShapeStyle(fill_color="#22D3EE", opacity=0.14, stroke_enabled=False)),
                _glass("Phone_Emerge", -95, -165, 190, 330, border="#22D3EE", alpha=0.88),
            ]
            v_main.tracks["x"].default_value = 640.0
            v_main.tracks["y"].default_value = 385.0
            v_main.tracks["scale_x"].set_keyframe(f_in, 0.2, InterpolationType.EASE_OUT)
            v_main.tracks["scale_x"].set_keyframe(f_in + 80, 1.05, InterpolationType.SMOOTH)
            v_main.tracks["scale_y"].set_keyframe(f_in, 0.2, InterpolationType.EASE_OUT)
            v_main.tracks["scale_y"].set_keyframe(f_in + 80, 1.05, InterpolationType.SMOOTH)
        else:
            # Glowing spark / desk canvas
            v_main.paths = [
                _glass("Desk_Canvas", -220, -110, 440, 220, border="#38BDF8", alpha=0.65),
                make_ellipse_path(0, 0, 44, 44, ShapeStyle(fill_color="#FACC15", stroke_color="#FEF08A", stroke_width=3.0)),
            ]
            v_main.tracks["x"].default_value = 640.0
            v_main.tracks["y"].default_value = 390.0
            v_main.tracks["rotation"].set_keyframe(f_in, -4.0, InterpolationType.SMOOTH)
            v_main.tracks["rotation"].set_keyframe(f_out, 4.0, InterpolationType.SMOOTH)

    elif act_key == "Act 2":
        if "device" in beat or "grid" in beat or "cafe" in beat:
            # 3-device formation: Phone + Tablet + Desktop side by side
            v_main.paths = [
                _glass("Dev_Phone", -340, -60, 120, 200, border="#22D3EE", alpha=0.88),
                _glass("Dev_Tablet", -170, -100, 220, 240, border="#38BDF8", alpha=0.82),
                _glass("Dev_Desktop", 100, -130, 270, 270, border="#818CF8", alpha=0.78),
            ]
            v_main.tracks["x"].default_value = 640.0
            v_main.tracks["y"].default_value = 390.0
            v_main.tracks["scale_x"].set_keyframe(f_in, 0.75, InterpolationType.EASE_OUT)
            v_main.tracks["scale_x"].set_keyframe(f_in + 40, 1.0, InterpolationType.SMOOTH)
            v_main.tracks["scale_y"].set_keyframe(f_in, 0.75, InterpolationType.EASE_OUT)
            v_main.tracks["scale_y"].set_keyframe(f_in + 40, 1.0, InterpolationType.SMOOTH)
        else:
            # 3D Rotating Phone + Parallax Floating Widgets
            v_main.paths = [
                _glass("Phone_Core", -105, -165, 210, 330, border="#22D3EE", alpha=0.88),
                _glass("Widget_L", -330, -100, 185, 95, border="#38BDF8", alpha=0.75),
                _glass("Widget_R", 145, 10, 185, 95, border="#818CF8", alpha=0.75),
                make_ellipse_path(0, -40, 42, 42, ShapeStyle(fill_color="#0EA5E9", stroke_color="#BAE6FD", stroke_width=3.0)),
            ]
            v_main.tracks["x"].default_value = 640.0
            v_main.tracks["y"].set_keyframe(f_in, 440.0, InterpolationType.EASE_OUT)
            v_main.tracks["y"].set_keyframe(f_in + 45, 385.0, InterpolationType.SMOOTH)
            v_main.tracks["y"].set_keyframe(f_out - 20, 372.0, InterpolationType.SMOOTH)
            v_main.tracks["rotation"].set_keyframe(f_in, -10.0, InterpolationType.EASE_OUT)
            v_main.tracks["rotation"].set_keyframe(f_in + 60, 0.0, InterpolationType.SMOOTH)

    elif act_key == "Act 3":
        if "tap" in beat or "progress" in beat or "step" in beat:
            # Action button + moving progress bar + yellow cursor
            v_main.paths = [
                _glass("Tap_Panel", -290, -135, 580, 270, border="#38BDF8", alpha=0.72),
                make_named_shape_path("capsule", -140, -65, 280, 60, ShapeStyle(fill_color="#0EA5E9", stroke_color="#BAE6FD", stroke_width=2.5)),
                make_named_shape_path("capsule", -210, 45, 420, 22, ShapeStyle(fill_color="#1E293B", stroke_color="#334155", stroke_width=1.5)),
                make_named_shape_path("capsule", -206, 49, 390, 14, ShapeStyle(fill_color="#22D3EE", stroke_enabled=False)),
            ]
            v_main.tracks["x"].default_value = 640.0
            v_main.tracks["y"].default_value = 390.0
            cursor = VectorLayer(name=f"Cursor_{seg['shot_id']}")
            cursor.paths = [make_named_shape_path("chevron", -14, -14, 28, 28, ShapeStyle(fill_color="#FDE047", stroke_color="#0F172A", stroke_width=2.0))]
            cursor.tracks["rotation"].default_value = -135.0
            cursor.tracks["x"].set_keyframe(f_in, 820.0, InterpolationType.EASE_OUT)
            cursor.tracks["y"].set_keyframe(f_in, 490.0, InterpolationType.EASE_OUT)
            cursor.tracks["x"].set_keyframe(f_in + 60, 645.0, InterpolationType.SMOOTH)
            cursor.tracks["y"].set_keyframe(f_in + 60, 355.0, InterpolationType.SMOOTH)
            _set_vis(cursor, f_in, f_out, fade=6)
            layers.append(cursor)
        elif "swipe" in beat or "handoff" in beat:
            # Card swiping right to Emerald Approved
            v_main.paths = [
                _glass("Swipe_Card", -170, -120, 340, 240, border="#34D399", alpha=0.85),
                make_named_shape_path("checkmark", -40, -40, 80, 80, ShapeStyle(fill_color="#34D399", stroke_enabled=False)),
            ]
            v_main.tracks["x"].set_keyframe(f_in, 500.0, InterpolationType.EASE_OUT)
            v_main.tracks["x"].set_keyframe(f_in + 90, 740.0, InterpolationType.SMOOTH)
            v_main.tracks["y"].default_value = 385.0
            v_main.tracks["rotation"].set_keyframe(f_in, -5.0, InterpolationType.SMOOTH)
            v_main.tracks["rotation"].set_keyframe(f_in + 90, 7.0, InterpolationType.SMOOTH)
        else:
            # Staggered checkmark cascade / KPI card
            v_main.paths = [
                _glass("Cascade_Box", -270, -135, 540, 270, border="#34D399", alpha=0.72),
                *[make_ellipse_path(-180 + k * 120, 10, 32, 32, ShapeStyle(fill_color="#10B981", stroke_color="#A7F3D0", stroke_width=2.0)) for k in range(4)],
                *[make_named_shape_path("checkmark", -196 + k * 120, -6, 32, 32, ShapeStyle(fill_color="#FFFFFF", stroke_enabled=False)) for k in range(4)],
            ]
            v_main.tracks["x"].default_value = 640.0
            v_main.tracks["y"].default_value = 390.0

    elif act_key == "Act 4":
        if "sync" in beat or "stream" in beat or "refresh" in beat:
            # Laptop + Phone with animated data packet streaming between them
            v_main.paths = [
                _glass("Phone_S", -290, -80, 110, 180, border="#22D3EE", alpha=0.88),
                _glass("Laptop_S", 120, -100, 220, 160, border="#A78BFA", alpha=0.88),
                VectorPath(name="Beam", points=[VectorPoint(Vec2(-175, 10)), VectorPoint(Vec2(115, 10))], closed=False, style=ShapeStyle(fill_enabled=False, stroke_color="#38BDF8", stroke_width=4.0, stroke_dashed=True)),
            ]
            v_main.tracks["x"].default_value = 640.0
            v_main.tracks["y"].default_value = 390.0
            pkt = VectorLayer(name=f"DataPkt_{seg['shot_id']}")
            pkt.paths = [make_ellipse_path(0, 0, 12, 12, ShapeStyle(fill_color="#22D3EE", stroke_color="#FFFFFF", stroke_width=2.0))]
            pkt.tracks["y"].default_value = 400.0
            pkt.tracks["x"].set_keyframe(f_in, 470.0, InterpolationType.SMOOTH)
            pkt.tracks["x"].set_keyframe(f_in + 100, 750.0, InterpolationType.SMOOTH)
            pkt.tracks["x"].set_keyframe(f_in + 200, 470.0, InterpolationType.SMOOTH)
            _set_vis(pkt, f_in, f_out, fade=6)
            layers.append(pkt)
        elif "encrypt" in beat or "version" in beat or "restore" in beat:
            # Shield + stacked version cards
            v_main.paths = [
                _glass("Ver_Back", -220, -120, 320, 210, border="#818CF8", alpha=0.60),
                _glass("Ver_Front", -140, -90, 320, 210, border="#34D399", alpha=0.85),
                make_named_shape_path("shield", -35, -35, 70, 82, ShapeStyle(fill_color="#0EA5E9", stroke_color="#BAE6FD", stroke_width=2.5)),
            ]
            v_main.tracks["x"].default_value = 640.0
            v_main.tracks["y"].default_value = 390.0
            v_main.tracks["scale_x"].set_keyframe(f_in, 0.85, InterpolationType.EASE_OUT)
            v_main.tracks["scale_x"].set_keyframe(f_in + 50, 1.0, InterpolationType.SMOOTH)
            v_main.tracks["scale_y"].set_keyframe(f_in, 0.85, InterpolationType.EASE_OUT)
            v_main.tracks["scale_y"].set_keyframe(f_in + 50, 1.0, InterpolationType.SMOOTH)
        else:
            # Ascending bar chart + line graph + analytics ring
            v_main.paths = [
                _glass("Chart_Panel", -310, -135, 360, 250, border="#38BDF8", alpha=0.72),
                _glass("Ring_Panel", 80, -135, 230, 250, border="#34D399", alpha=0.72),
                *[make_rectangle_path(-270 + k * 65, 60 - k * 34, 42, 30 + k * 34, ShapeStyle(fill_color="#22D3EE", opacity=0.85, stroke_enabled=False)) for k in range(5)],
                make_ellipse_path(195, -10, 62, 62, ShapeStyle(fill_enabled=False, stroke_color="#34D399", stroke_width=12.0, stroke_dashed=True)),
            ]
            v_main.tracks["x"].default_value = 640.0
            v_main.tracks["y"].default_value = 390.0

    elif act_key == "Act 5":
        # 3-panel split cards / 1-2-3 tutorial badges
        cols = ("#38BDF8", "#818CF8", "#34D399")
        v_main.paths = [
            *[_glass(f"Split_{k}", -380 + k * 270, -130, 220, 250, border=cols[k], alpha=0.78) for k in range(3)],
            *[make_ellipse_path(-270 + k * 270, -65, 32, 32, ShapeStyle(fill_color=cols[k], stroke_color="#FFFFFF", stroke_width=2.0)) for k in range(3)],
            *[make_named_shape_path("capsule", -320 + k * 270, 20, 100, 28, ShapeStyle(fill_color="#1E293B", stroke_color=cols[k], stroke_width=2.0)) for k in range(3)],
        ]
        v_main.tracks["x"].default_value = 640.0
        v_main.tracks["y"].set_keyframe(f_in, 450.0, InterpolationType.EASE_OUT)
        v_main.tracks["y"].set_keyframe(f_in + 35, 375.0, InterpolationType.SMOOTH)

    else:
        # Act 6: Heroic 3-Device Formation + 5 Gold Stars + Download Badges
        v_main.paths = [
            _glass("Hero_Desktop", -250, -120, 500, 250, border="#38BDF8", alpha=0.78),
            _glass("Hero_Tablet", -320, -30, 180, 210, border="#818CF8", alpha=0.88),
            _glass("Hero_Phone", 160, 0, 120, 200, border="#22D3EE", alpha=0.92),
            *[make_star_path(-110 + k * 55, -165, 19, 19, spikes=5, inner_ratio=0.45, style=ShapeStyle(fill_color="#FACC15", stroke_color="#FEF08A", stroke_width=1.5)) for k in range(5)],
            make_named_shape_path("capsule", -205, 165, 185, 46, ShapeStyle(fill_color="#0F172A", stroke_color="#38BDF8", stroke_width=2.0)),
            make_named_shape_path("capsule", 20, 165, 185, 46, ShapeStyle(fill_color="#0F172A", stroke_color="#34D399", stroke_width=2.0)),
        ]
        v_main.tracks["x"].default_value = 640.0
        v_main.tracks["y"].default_value = 390.0
        v_main.tracks["scale_x"].set_keyframe(f_in, 0.85, InterpolationType.EASE_OUT)
        v_main.tracks["scale_x"].set_keyframe(f_in + 60, 1.04, InterpolationType.SMOOTH)
        v_main.tracks["scale_y"].set_keyframe(f_in, 0.85, InterpolationType.EASE_OUT)
        v_main.tracks["scale_y"].set_keyframe(f_in + 60, 1.04, InterpolationType.SMOOTH)

    _set_vis(v_main, f_in, f_out, fade=6)
    layers.insert(0, v_main)
    return layers


def _generate_bgm(path: Path, duration_sec: float = 600.0, sr: int = 16000) -> None:
    n = int(duration_sec * sr)
    t = np.linspace(0.0, duration_sec, n, endpoint=False, dtype=np.float32)
    freqs = np.where((t % 8.0) < 2.0, 293.66,
            np.where((t % 8.0) < 4.0, 220.00,
            np.where((t % 8.0) < 6.0, 246.94, 196.00)))
    sig = (0.11 * np.sin(2.0 * np.pi * freqs * t) + 0.05 * np.sin(2.0 * np.pi * (freqs * 1.5) * t)) * 0.45
    pcm = (np.clip(sig, -0.8, 0.8) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def build_anim() -> Document:
    data = json.loads(TIMELINE_JSON.read_text(encoding="utf-8"))
    segments = data["segments"]

    doc = Document(
        name="MT App — 10-Min Motion Promo",
        width=W,
        height=H,
        fps=FPS,
        total_frames=TOTAL_FRAMES,
        background_color="#060B19",
    )

    bg = VectorLayer(name="Master Backdrop (Navy -> Cyan Glow)")
    bg_rect = make_rectangle_path(0, 0, W, H, ShapeStyle(
        fill_color="#060B19",
        gradient_enabled=True,
        gradient_color2="#0F172A",
        gradient_angle=135.0,
        stroke_enabled=False,
    ))
    orb = make_ellipse_path(640, 360, 460, 260, ShapeStyle(fill_color="#0EA5E9", opacity=0.10, stroke_enabled=False))
    bg.paths = [bg_rect, orb]
    doc.layers.append(bg)

    act_groups: dict[str, GroupLayer] = {}
    act_colors = {
        "Act 1": "#EF4444",
        "Act 2": "#22D3EE",
        "Act 3": "#38BDF8",
        "Act 4": "#34D399",
        "Act 5": "#818CF8",
        "Act 6": "#FACC15",
    }

    cx, cy, cz, cr = doc.camera_tracks["x"], doc.camera_tracks["y"], doc.camera_tracks["zoom"], doc.camera_tracks["rotation"]

    for idx, seg in enumerate(segments):
        f_in = idx * 240
        f_out = (idx + 1) * 240
        act_name = seg["act"]
        act_key = act_name.split(":")[0]
        accent = act_colors.get(act_key, "#22D3EE")

        if act_name not in act_groups:
            ag = GroupLayer(name=act_name)
            act_groups[act_name] = ag
            doc.layers.append(ag)
        ag = act_groups[act_name]

        shot_grp = GroupLayer(name=f"{seg['shot_id']}: {seg['story_beat']} ({seg['timestamp']})")
        _set_vis(shot_grp, f_in, f_out, fade=6)

        visual_layers = _build_shot_visuals(idx, seg, f_in, f_out, accent)
        t_shot = _make_text(f"Tag_{seg['shot_id']}", f"{seg['shot_id']}  •  {seg['timestamp']}", 640, 56, 16, accent, motion_mode="fade")
        t_scr = _make_text(f"Title_{seg['shot_id']}", seg["on_screen_text"], 640, 96, 30, "#F8FAFC", motion_mode="slide_up")
        t_beat = _make_text(f"Beat_{seg['shot_id']}", seg["story_beat"], 640, 620, 20, "#CBD5E1", motion_mode="fade")

        shot_grp.children = [*visual_layers, t_shot, t_scr, t_beat]
        ag.children.append(shot_grp)

        cam_txt = seg["camera_movement"].lower()
        z_val = 1.12 if "push-in" in cam_txt or "close-up" in cam_txt else (0.94 if "pull-back" in cam_txt or "zoom out" in cam_txt else 1.02)
        x_val = -55.0 if "left" in cam_txt else (55.0 if "right" in cam_txt else 0.0)
        r_val = 1.8 if "orbit" in cam_txt or "tilt" in cam_txt else 0.0
        cx.set_keyframe(f_in, x_val, InterpolationType.SMOOTH)
        cy.set_keyframe(f_in, -8.0 if z_val > 1.05 else 0.0, InterpolationType.SMOOTH)
        cz.set_keyframe(f_in, z_val, InterpolationType.SMOOTH)
        cr.set_keyframe(f_in, r_val, InterpolationType.SMOOTH)

    doc.layers.append(_build_maya_rig())

    vis = AudioVisualizerLayer(
        name="MT App Sound-Wave Visualizer",
        vis_style="bars",
        bar_count=36,
        bar_height=50.0,
        color="#22D3EE",
        color2="#818CF8",
        audio_track_id="bgm_mt_app",
    )
    vis.tracks["x"].default_value = 640.0
    vis.tracks["y"].default_value = 570.0
    _set_vis(vis, 10080, 12960, fade=10)
    doc.layers.append(vis)

    pts = ParticleLayer(name="Heroic CTA Particles", particle_count=45, velocity=95.0, spread=360.0)
    pts.tracks["x"].default_value = 640.0
    pts.tracks["y"].default_value = 340.0
    _set_vis(pts, 12960, 14400, fade=12)
    doc.layers.append(pts)

    p_bg = VectorLayer(name="Progress Track")
    p_bg.paths = [make_named_shape_path("capsule", 340, 682, 600, 6, ShapeStyle(fill_color="#1E293B", stroke_enabled=False))]
    doc.layers.append(p_bg)

    p_fill = VectorLayer(name="Progress Fill")
    p_fill.paths = [make_named_shape_path("capsule", 0, -3, 600, 6, ShapeStyle(fill_color="#22D3EE", stroke_enabled=False))]
    p_fill.tracks["x"].default_value = 340.0
    p_fill.tracks["y"].default_value = 685.0
    p_fill.tracks["scale_x"].set_keyframe(0, 0.01, InterpolationType.LINEAR)
    p_fill.tracks["scale_x"].set_keyframe(TOTAL_FRAMES - 1, 1.0, InterpolationType.LINEAR)
    doc.layers.append(p_fill)

    _generate_bgm(OUT_BGM, duration_sec=600.0)
    doc.audio_tracks.append(AudioTrack(id="bgm_mt_app", name="MT App Keynote BGM", file_path=str(OUT_BGM), start_frame=0, volume=0.50))

    save_project(doc, OUT_ANIM)
    return doc


if __name__ == "__main__":
    d = build_anim()
    print(f"Built {OUT_ANIM} ({d.total_frames} frames @ {d.fps}fps, {len(d.layers)} top layers)")
