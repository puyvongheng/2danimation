"""Build a 5-minute (7200f @ 24fps, 1280x720) energetic Khmer Motion Graphics showcase
covering ALL features and options of 2D Animation Studio Pro, with Khmer Neural TTS narration,
synchronized Khmer subtitles, synthesized BGM, and rich animated demonstrations.

Output: E:\\New folder (2)\\google_apks\\2danimation\\projects\\testing_motionvideo\\testing_motionvideo.anim
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
import math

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
from src.core.model.shapes import VectorPath, VectorPoint
from src.core.model.types import InterpolationType, ShapeStyle
from src.core.rigging.scene3d import create_primitive_mesh3d_data
from src.core.model.design_library import build_vector_icon_layer
from src.core.serialization.project_io import save_project

OUT_DIR = Path(__file__).resolve().parent
OUT_ANIM = OUT_DIR / "testing_motionvideo.anim"
OUT_VOICE = OUT_DIR / "voice" / "voice_khmer_ai_5min.wav"
OUT_BGM = OUT_DIR / "bgm_motion_5min.wav"
OUT_COVER = OUT_DIR / "cover.png"
TTS_CACHE = OUT_DIR / "voice" / "ai_lines"

W, H, FPS, TOTAL_FRAMES = 1280, 720, 24, 7200  # 5:00 minutes exact
CHAP_LEN = 720  # 30 seconds per chapter


# ── Geometry Helpers ──────────────────────────────────────────────────────────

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


def make_ellipse_path(name: str, cx: float, cy: float, rx: float, ry: float, style: ShapeStyle) -> VectorPath:
    kx, ky = rx * 0.5522847498, ry * 0.5522847498
    pts = [
        VectorPoint(Vec2(cx, cy - ry), handle_in=Vec2(cx - kx, cy - ry), handle_out=Vec2(cx + kx, cy - ry)),
        VectorPoint(Vec2(cx + rx, cy), handle_in=Vec2(cx + rx, cy - ky), handle_out=Vec2(cx + rx, cy + ky)),
        VectorPoint(Vec2(cx, cy + ry), handle_in=Vec2(cx + kx, cy + ry), handle_out=Vec2(cx - kx, cy + ry)),
        VectorPoint(Vec2(cx - rx, cy), handle_in=Vec2(cx - rx, cy + ky), handle_out=Vec2(cx - rx, cy - ky)),
    ]
    return VectorPath(name=name, points=pts, closed=True, style=style)


def make_star_path(name: str, cx: float, cy: float, r_out: float, r_in: float, spikes: int, style: ShapeStyle) -> VectorPath:
    pts: list[VectorPoint] = []
    for i in range(spikes * 2):
        ang = math.radians(-90.0 + i * (180.0 / spikes))
        rad = r_out if i % 2 == 0 else r_in
        pts.append(VectorPoint(Vec2(cx + math.cos(ang) * rad, cy + math.sin(ang) * rad)))
    return VectorPath(name=name, points=pts, closed=True, style=style)


def make_line_path(name: str, pts_xy: list[tuple[float, float]], style: ShapeStyle, closed: bool = False) -> VectorPath:
    return VectorPath(name=name, points=[VectorPoint(Vec2(x, y)) for x, y in pts_xy], closed=closed, style=style)


def make_smooth_wave_path(name: str, x0: float, y0: float, x1: float, amp: float, cycles: float, n_pts: int, style: ShapeStyle) -> VectorPath:
    pts: list[VectorPoint] = []
    for i in range(n_pts):
        u = i / max(1, n_pts - 1)
        px = x0 + (x1 - x0) * u
        py = y0 + math.sin(u * math.pi * 2.0 * cycles) * amp
        pts.append(VectorPoint(Vec2(px, py)))
    return VectorPath(name=name, points=pts, closed=False, style=style)


# ── Motion Choreography Helpers ───────────────────────────────────────────────

def set_chapter_window(layer, f_in: int, f_out: int, fade: int = 10) -> None:
    layer.clip_start_frame = max(0, f_in)
    layer.clip_end_frame = min(TOTAL_FRAMES, f_out)
    op = layer.tracks["opacity"]
    op.default_value = 0.0
    if f_in > 0:
        op.set_keyframe(f_in, 0.0, InterpolationType.EASE_OUT)
    else:
        op.set_keyframe(0, 0.0, InterpolationType.EASE_OUT)
    op.set_keyframe(min(f_out - 2, f_in + fade), 1.0, InterpolationType.LINEAR)
    op.set_keyframe(max(f_in + fade + 1, f_out - fade), 1.0, InterpolationType.EASE_IN)
    op.set_keyframe(f_out, 0.0, InterpolationType.STEP)


def pop_in_scale(layer, f_in: int, target: float = 1.0, start: float = 0.25, dur: int = 16) -> None:
    for ax in ("scale_x", "scale_y"):
        tr = layer.tracks[ax]
        tr.default_value = target
        tr.set_keyframe(f_in, start, InterpolationType.BACK_OUT)
        tr.set_keyframe(f_in + dur, target, InterpolationType.SMOOTH)


def slide_in_xy(layer, f_in: int, x0: float, y0: float, x1: float, y1: float, dur: int = 18, interp=InterpolationType.BACK_OUT) -> None:
    tx, ty = layer.tracks["x"], layer.tracks["y"]
    tx.default_value = x1
    ty.default_value = y1
    tx.set_keyframe(f_in, x0, interp)
    tx.set_keyframe(f_in + dur, x1, InterpolationType.SMOOTH)
    ty.set_keyframe(f_in, y0, interp)
    ty.set_keyframe(f_in + dur, y1, InterpolationType.SMOOTH)


def add_float_bob(layer, f_in: int, f_out: int, base_y: float, amp: float = 10.0, period: int = 48) -> None:
    ty = layer.tracks["y"]
    f = f_in + 20
    sign = 1.0
    while f < f_out - 20:
        ty.set_keyframe(f, base_y + amp * sign, InterpolationType.EASE_IN_OUT)
        sign *= -1.0
        f += period // 2
    ty.set_keyframe(f_out - 12, base_y, InterpolationType.SMOOTH)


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
    align: str = "left",
    motion_mode: str = "slide_up",
    font_family: str = "Khmer OS Battambang",
    outline_color: str = "#070B14",
    outline_width: float = 0.0,
    bold: bool = True,
    typing_speed: float = 0.85,
    max_width: float = 0.0,
    box_enabled: bool = False,
    box_color: str = "#0F172A",
    box_border_color: str = "#38BDF8",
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
        anchor_mode="top",
        max_width=max_width,
        box_enabled=box_enabled,
        box_color=box_color,
        box_border_color=box_border_color,
        typing_start_frame=f_in + 4,
        end_frame=f_out,
        motion_mode=motion_mode,
        typing_speed=typing_speed,
        show_cursor=False,
    )
    tl.tracks["x"].default_value = x
    tl.tracks["y"].default_value = y
    set_chapter_window(tl, f_in, f_out, fade=10)
    return tl


def make_card_group(
    name: str,
    x: float,
    y: float,
    w: float,
    h: float,
    accent: str,
    title_km: str,
    body_km: str,
    f_in: int,
    f_out: int,
    *,
    slide_from: tuple[float, float] = (0.0, 36.0),
    title_size: float = 20.0,
    body_size: float = 14.5,
    extra_border: bool = False,
) -> GroupLayer:
    g = GroupLayer(name=name, origin_x=w * 0.5, origin_y=h * 0.5, clip_children=True)
    bg = VectorLayer(
        name=f"{name}_bg",
        paths=[
            make_rect_path(
                "card",
                0.0,
                0.0,
                w,
                h,
                ShapeStyle(
                    fill_color="#111C33",
                    stroke_color=accent,
                    stroke_width=1.6,
                    gradient_enabled=True,
                    gradient_color2="#1B2A4A",
                    gradient_angle=135.0,
                    opacity=0.95,
                ),
                radius=16.0,
            ),
            make_rect_path(
                "top_glow",
                16.0,
                0.0,
                w - 32.0,
                3.0,
                ShapeStyle(fill_color=accent, stroke_enabled=False, opacity=0.65),
                radius=1.5,
            ),
            make_rect_path(
                "accent_bar",
                14.0,
                18.0,
                5.0,
                h - 36.0,
                ShapeStyle(fill_color=accent, stroke_enabled=False),
                radius=2.5,
            ),
        ],
        drop_shadow=True,
        shadow_offset=8.0,
        shadow_blur=18.0,
        shadow_color="#000000",
        shadow_opacity=0.38,
    )
    t_title = make_text(
        f"{name}_title",
        title_km,
        32.0,
        16.0,
        title_size,
        accent,
        f_in,
        f_out,
        align="left",
        motion_mode="word_pop",
        outline_width=0.0,
    )
    t_body = make_text(
        f"{name}_body",
        body_km,
        32.0,
        52.0,
        body_size,
        "#CBD5E1",
        f_in + 6,
        f_out,
        align="left",
        motion_mode="fade",
        bold=False,
        outline_width=0.0,
        max_width=max(200.0, w - 52.0),
    )
    g.children.extend([bg, t_title, t_body])
    slide_in_xy(g, f_in, x + slide_from[0], y + slide_from[1], x, y, dur=18, interp=InterpolationType.BACK_OUT)
    pop_in_scale(g, f0=f_in, target=1.0, start=0.88, dur=18) if False else pop_in_scale(g, f_in, target=1.0, start=0.88, dur=18)
    set_chapter_window(g, f_in, f_out, fade=10)
    return g


# ── Narration Script (10 Chapters x 30s = 5 Minutes) ──────────────────────────
# Tuple format: (chap_idx, offset_sec_in_chap, voice_key, khmer_tts_text, khmer_subtitle_text)

NARRATION_SCRIPT: list[tuple[int, float, str, str, str]] = [
    # Ch 1: 0:00 - 0:30 (Intro)
    (0, 1.0, "piseth", "សួស្តី! សូមស្វាគមន៍មកកាន់ កម្មវិធីគំនូរជីវចល ទូឌី អានីម៉េសិន ស្ទូឌីយ៉ូ។", "សួស្តី! ស្វាគមន៍មកកាន់កម្មវិធីគំនូរជីវចល 2D Animation Studio Pro។"),
    (0, 8.0, "sreymom", "ក្នុងវីដេអូប្រាំនាទីនេះ យើងនឹងបង្ហាញមុខងារ និងជម្រើសទាំងអស់ នៅក្នុងកម្មវិធី។", "ក្នុងវីដេអូ ៥ នាទីនេះ យើងនឹងណែនាំមុខងារ និង Option ទាំងអស់ក្នុងកម្មវិធី។"),
    (0, 15.5, "piseth", "កម្មវិធីនេះគាំទ្រ ស្រទាប់ចំនួនដប់ប្រាំប្រភេទ ដូចជា វ៉ិចទ័រ ឆ្អឹង សំឡេង និង ៣ឌី។", "គាំទ្រ Layer ដល់ទៅ ១៥ ប្រភេទ៖ Vector, Bone, Switch, Mesh3D, Particle, Light, Text, Subtitle..."),
    (0, 23.0, "sreymom", "តោះ! ចាប់ផ្តើមស្វែងយល់ អំពីឧបករណ៍នីមួយៗ ជាមួយចលនា ម៉ូសិន ដ៏រស់រវើក។", "តោះ! ចាប់ផ្តើមមើលឧបករណ៍នីមួយៗ ជាមួយចលនា Motion ដ៏រស់រវើក។"),

    # Ch 2: 0:30 - 1:00 (Draw & Vector Tools)
    (1, 1.0, "piseth", "ជំពូកទីពីរ គឺក្រុមឧបករណ៍គូរ និងកែសម្រួល វ៉ិចទ័រ ទាំងដប់ប្រាំបី។", "ជំពូក ២៖ ក្រុមឧបករណ៍គូរ Draw & Vector Tools ចំនួន ១៨ មុខ។"),
    (1, 7.5, "sreymom", "មានឧបករណ៍ សេឡិច ប្រភេទប្រអប់ និងឡាសូ ព្រមទាំង ត្រានស្វម ភ័ន ដែលអាចអូសចំណុច កណ្តាល បង្វិលបាន។", "Select (ប្រអប់/ឡាសូ) និង Transform Points [T] អាចអូស Pivot បង្វិល-ពង្រីកតាមទ្រង់ទ្រាយរាង។"),
    (1, 16.0, "piseth", "អ្នកអាចគូរដោយ ប៊ិច ប៉ែន កោង ខើវើឈ័រ ជក់ ប្រាស រូបរាងស្រាប់ និងកែជ្រុងមូល ភ្លាមៗលើអេក្រង់។", "គូរដោយ Pen [P], Curvature [C], Brush [B] (.abr brushes), Shape និងកែជ្រុងមូល Live Corner ⊙ ផ្ទាល់។"),
    (1, 23.5, "sreymom", "បន្ថែមពីនេះ មាន ម៉ាញ៉េត ពត់រាង ស្កែតធើ និងអក្សរខ្មែរ អង់គ្លេស ដែលមានម៉ូតចលនា ស្រាប់។", "មាន Magnet, Warp (Perspective/Shear/Bend), Scatter Brush និង Text Layer អក្សរខ្មែរមានចលនាស្រាប់។"),

    # Ch 3: 1:00 - 1:30 (Fill, Style, Multi-Stroke & Liquid Shapes)
    (2, 1.0, "piseth", "ជំពូកទីបី និយាយអំពី ការចាក់ពណ៌ ស្តាយ ផែនណល និង លីគ្វីត សេប។", "ជំពូក ៣៖ Fill, Modern Style Panel, Multi-Stroke និង Liquid Shapes។"),
    (2, 7.5, "sreymom", "នៅក្នុង ស្តាយ ផែនណល ថ្មី អ្នកអាចបន្ថែម ស្រ្ដូក ច្រើនជាន់ ប្តូរពណ៌ កម្រាស់ និងបន្ទាត់ដាច់ៗ។", "ក្នុង Modern Style Panel អាចបន្ថែម Stroke ច្រើនជាន់ (Multi-Stroke), Gradient, Texture និង Glow។"),
    (2, 16.0, "piseth", "មុខងារ លីគ្វីត សេប អនុញ្ញាតឱ្យ បូកបញ្ចូល កាត់ចេញ ប្រសព្វ ក្លីប និងរលាយចូលគ្នា ទាំង ហ្វីល និង ស្រ្ដូក។", "Liquid Shapes៖ Combine (+), Subtract (−), Intersect (∩), Clip (◫), Blend (≈) កាត់ទាំង Fill និង Stroke។"),
    (2, 23.5, "sreymom", "ជាពិសេស អាចលាក់គែម និងធ្វើចលនារត់បន្ទាត់ ស្រ្ដូក អិចស្ប៉ូហ្ស័រ ពីសូន្យ ដល់ មួយរយភាគរយ។", "មាន Hide Edge, Taper Width Profile និង Stroke Exposure សម្រាប់ធ្វើចលនាគូរខ្សែពី ០% ដល់ ១០០%។"),

    # Ch 4: 1:30 - 2:00 (Bones & 2.5D Character Rigging)
    (3, 1.0, "piseth", "ជំពូកទីបួន គឺប្រព័ន្ធដាក់ឆ្អឹង បូន និងតួអង្គ ពីរចុចប្រាំឌី។", "ជំពូក ៤៖ ប្រព័ន្ធឆ្អឹង Bones, IK និងការបង្កើតតួអង្គ 2.5D។"),
    (3, 7.5, "sreymom", "អ្នកអាចបង្កើតឆ្អឹង អាយខេ គូសឆ្អឹងរហ័ស ភ្ជាប់ចំណុច ឬបត់បែន ហ្វ្លិចស៊ី បាញ។", "បង្កើតឆ្អឹង IK Pose, Sketch Bones, Pin Bone, Point Binding, Flexi-Bind និង Squash & Stretch។"),
    (3, 15.5, "piseth", "មានមុខងារ សមាត បូន និង រូបវិទ្យា ខ្យល់បក់ ដែលធ្វើឱ្យសក់ ឬអាវ រង្គើដោយស្វ័យប្រវត្តិ។", "Smart Bone Actions, Target Bone និង Wind / Physics Bones ធ្វើឱ្យសក់ និងសម្លៀកបំពាក់យោលស្វ័យប្រវត្តិ។"),
    (3, 23.0, "sreymom", "សម្រាប់តួអង្គ ពីរចុចប្រាំឌី អាចប្រើ ជម្រៅហ្សិត ប៊ីលប៊ត ប្តូរមុំស្វ៊ីត និងការបង្វិលក្បាលរលូន។", "តួអង្គ 2.5D៖ Multi-Layer Z-Depth, Face Camera, Switch Angle 360° និង Smart Bone Head Turn។"),

    # Ch 5: 2:00 - 2:30 (2.5D Layer Space & True 3D Tools)
    (4, 1.0, "piseth", "ជំពូកទីប្រាំ គឺលំហ ៣ឌី ពិតប្រាកដ នៅលើឆាកមេ របស់កម្មវិធី។", "ជំពូក ៥៖ លំហ 2.5D Layer Space និងឧបករណ៍ 3D ពិតលើ Main Stage។"),
    (4, 7.5, "sreymom", "អ្នកអាចចុច អាល់ ជាមួយការអូស ឬប្រើឧបករណ៍ ៣ឌី អ័រប៊ីត ដើម្បីមើលជម្រៅ ស្រទាប់នីមួយៗ។", "ចុច Alt + Drag ឬប្រើ 3D Orbit Tool ដើម្បីបង្វិលមើល ៣៦០° ជាមួយ 3D Floor Grid និង Z-Sorting។"),
    (4, 15.5, "piseth", "ក្នុងផ្នែក ៣ឌី អាចដាក់រូប ផ្ទះ គូប ដើមឈើ ភ្នំ ឬទាញ អិចស្ទ្រូដ ពីវ៉ិចទ័រ ២ឌី ទៅជា ៣ឌី។", "ដាក់ 3D House, Cube, Cone, Sphere ឬ Extrude Vector 2D ទៅជា Mesh3DLayer ច្រើនពណ៌។"),
    (4, 23.5, "sreymom", "ពេលរើសស្រទាប់ ក្នុងមុខងារ ៣ឌី នឹងមានព្រួញ បីពណ៌ ក្រហម បៃតង ខៀវ សម្រាប់ទាញ អិច វ៉ាយ ហ្សិត។", "មាន 3D Axis Gizmo ក្រហម (X) បៃតង (Y) ខៀវ (Z) និង Rotate XY អាចបង្វិលលើឆាកមេផ្ទាល់។"),

    # Ch 6: 2:30 - 3:00 (Layer Settings FX, Repeat & Color Grading)
    (5, 1.0, "piseth", "ជំពូកទីប្រាំមួយ គឺបែបផែន ស្រទាប់ អេហ្វអិច ការចម្លងដដែល និង ការកែពណ៌។", "ជំពូក ៦៖ Layer Settings FX, Repeat Mode និង Color Grading ១៦ កម្រិត។"),
    (5, 7.5, "sreymom", "គ្រាន់តែចុចពីរដងលើ Layer អ្នកនឹងឃើញ បែបផែន ដូចជា ស្រមោល អោតឡាញ ពន្លឺ ជុំវិញ និង ម៉ូសិន ប្លើ។", "ចុចពីរដងលើ Layer ដើម្បីបើក Drop Shadow, Rim Light, Outer/Inner Glow, Gradient Overlay និង Motion Blur។"),
    (5, 16.0, "piseth", "មុខងារ រីភីត អាចបំបែករូបតែមួយ ទៅជា រង្វង់ រេឌៀល តារាង ក្រីត ឬកញ្ចក់ មីរ័រ បានភ្លាមៗ។", "Repeat Mode៖ Radial (រង្វង់), Grid (តារាង) និង Mirror (ឆ្លុះកញ្ចក់) បង្កើតលំនាំលឿនរហ័ស។"),
    (5, 23.5, "sreymom", "ព្រមទាំងមាន កាត់ផ្ទៃបៃតង ក្រូម៉ា ឃី និងឧបករណ៍កែពណ៌ អិលយូធី ដល់ដប់ប្រាំមួយ ប្រភេទ។", "រួមទាំង Chroma Key លុបផ្ទៃបៃតង និង Color Grading + LUTs ចំនួន ១៦ កម្រិតពន្លឺពណ៌។"),

    # Ch 7: 3:00 - 3:30 (Camera, Timeline, Easing & Motion Path)
    (6, 1.0, "piseth", "ជំពូកទីប្រាំពីរ គឺ កាមេរ៉ា ថាមឡាញ ក្រាហ្វ ចលនា និង ម៉ូសិន ផាត។", "ជំពូក ៧៖ Camera 2D/3D, Timeline, 20 Easing Graphs និង Motion Path។"),
    (6, 7.5, "sreymom", "កម្មវិធីមាន ខ្សែកោងចលនា រហូតដល់ ម្ភៃ ប្រភេទ ដូចជា ស៊្មូត បែក បោន អ៊ីឡាស្ទីក និង បេហ្ស៊ែរ។", "មាន 20 Easing / Interpolation Modes៖ Linear, Smooth, Back, Bounce 1-6, Elastic, Bezier Graphs..."),
    (6, 15.5, "piseth", "ខ្សែបន្ទាត់ ម៉ូសិន ផាត បង្ហាញផ្លូវរត់របស់វត្ថុ អាចពត់កោង និងកំណត់ល្បឿន ដើម ឬចុង បាន។", "Motion Path អាចទាញពត់តាម Handle, កំណត់ Spacing ញឹកដើម/ចុង និង Follow Path + Animated Layer Order។"),
    (6, 23.5, "sreymom", "ចំណែក កាមេរ៉ា អាចបន្ថយ ចូល ថយ បង្វិល ប្លង់ និង ប្លើ ជម្រៅ រូបភាព ឌីអូអេហ្វ។", "Camera Tools៖ Pan, Zoom, Roll, Pan/Tilt 3D និង Depth of Field (DOF) បង្កើតប្លង់កុន។"),

    # Ch 8: 3:30 - 4:00 (Audio, Khmer AI Voice, Visualizer & Lip-Sync)
    (7, 1.0, "piseth", "ជំពូកទីប្រាំបី គឺប្រព័ន្ធ សំឡេង បញ្ចូលសំឡេងខ្មែរ អេអាយ និង វីហ្សូឡាយហ្ស័រ។", "ជំពូក ៨៖ Audio Mixer, AI Khmer Voice, Audio Visualizer និង Auto Lip-Sync។"),
    (7, 7.5, "sreymom", "អ្នកអាចបង្កើតសំឡេងនិយាយ ភាសាខ្មែរ ដោយផ្ទាល់តាម ម៉ូដែល អេអាយ អឹមអឹមអេស ហ្សេមីនី ឬ ហ្គូហ្គល ក្លោដ។", "បង្កើតសំឡេងខ្មែរ AI ស្វ័យប្រវត្តិ៖ Meta MMS-KHM AI, Gemini 2.0 និង Google Cloud TTS។"),
    (7, 15.5, "piseth", "រលកសំឡេង អូឌីយ៉ូ វីហ្សូឡាយហ្ស័រ អាចលោតតាមភ្លេង ជារង្វង់ ជួរឈរ កញ្ចក់ ឬរលក។", "Audio Visualizer (Circle, Bars, Mirror, Wave) និង Auto Lip-Sync បើក-បិទមាត់តាមសំឡេង។"),
    (7, 23.5, "sreymom", "មានប្រព័ន្ធបកប្រែ អក្សររត់ សាប់ថាយថល និង ឧបករណ៍លាយសំឡេង បួនឆានែល ដាច់ពីគ្នា។", "មាន Subtitle Sync & Translator និង Audio Mixer ៤ ឆានែល (Voice, BGM, SFX, Video)។"),

    # Ch 9: 4:00 - 4:30 (Special Tools, Particles, Lighting, Video/PSD & Pro PS/AI Tools)
    (8, 1.0, "piseth", "ជំពូកទីប្រាំបួន គឺឧបករណ៍ពិសេស ភាគល្អិត ភ្លើង ពន្លឺ វីដេអូ និង ភីអេសឌី។", "ជំពូក ៩៖ Particles, Lighting, Mesh/Curver, PSD/Video និង Pro PS/AI Tools។"),
    (8, 7.5, "sreymom", "ផាធីខល បង្កើត ភ្លៀង ព្រិល ភ្លើង ផ្សែង និងផ្កាភ្លើង ឯ ឡៃត៍ បន្ថែមពន្លឺ ស្ប៉តឡៃ ដ៏ស្អាត។", "Particles (Rain, Snow, Fire, Smoke, Spark) + Spotlight / Ambient Light + Curver & Smart Mesh Warp។"),
    (8, 15.5, "piseth", "កម្មវិធីអាចនាំចូល ឯកសារ ភីអេសឌី កាត់តវីដេអូ និងប្រើ ម៉េជីក វ៉ាន់ លុបផ្ទៃរូបភាព ភ្លាមៗ។", "គាំទ្រ Import PSD Layers, Video Editor, Magic Wand និង 1-Click Auto Remove Background។"),
    (8, 23.5, "sreymom", "ព្រមទាំងមាន សេប បៀលឌ័រ បូកកាត់រាង និង អក្សររត់តាមខ្សែកោង យ៉ាងងាយស្រួល។", "មាន Shape Builder (Shift+M), Floating Bar, Layer Solo, Adjustment LUTs និង Text On Path។"),

    # Ch 10: 4:30 - 5:00 (Export & Finale)
    (9, 1.0, "piseth", "ជំពូកចុងក្រោយ គឺការនាំចេញ វីដេអូ និងសេចក្តីសង្ខេប ទាំងអស់។", "ជំពូក ១០៖ Export MP4, WebM, GIF, PNG Sequence និង Multi-Project Studio។"),
    (9, 7.5, "sreymom", "អ្នកអាចបើក គម្រោងច្រើន ព្រមគ្នាតាម ថែប និងនាំចេញជា វីដេអូ អឹមភីហ្វ័រ ហ្គីហ្វ ឬ ហ្វ័រខេ។", "Multi-Project Tabs, Autosave, Camera Preview និង Export MP4 (H.264), WebM, GIF, PNG ដល់ 4K!"),
    (9, 15.5, "piseth", "គម្រោងទាំងមូលរក្សាទុក ក្នុងឯកសារ ដត អេនីម ដែលងាយស្រួលកែ និងបើកប្រើឡើងវិញ។", "រក្សាទុកជាឯកសារ .anim (JSON + Assets) ងាយស្រួលចែករំលែក កែសម្រួល និង Render ឡើងវិញ។"),
    (9, 23.0, "sreymom", "សូមអរគុណ ចំពោះការទស្សនា! សូមរីករាយក្នុងការ បង្កើតគំនូរជីវចល ដ៏អស្ចារ្យរបស់អ្នក។", "សូមអរគុណ! សូមរីករាយបង្កើតគំនូរជីវចល និង Motion Graphics ជាមួយ 2D Animation Studio Pro!"),
]


# ── AI Khmer Voice Generation (Gemini AI / Meta AI MMS-KHM) + Mixing & BGM ───

def _prepare_mms_khmer(text: str) -> str:
    """Normalize text cleanly into Meta MMS-KHM Khmer vocabulary characters."""
    s = (text or "").strip()
    s = s.replace("Layer", "ឡេយ័រ").replace("២", "ពីរ").replace("៣", "បី")
    s = re.sub(r"([^\s។!?,]+?)ៗ", r"\1 \1", s)
    s = s.replace("។", " ").replace("!", " ").replace("?", " ").replace(",", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _synth_ai_voice_batch(items: list[tuple[int, str, str, Path]]) -> str:
    """Generate Khmer AI narration lines via Gemini 2.0 Audio (if key present) or Meta AI MMS-KHM GPU VITS."""
    pending = [(idx, txt, vkey, out_p) for idx, txt, vkey, out_p in items if not (out_p.exists() and out_p.stat().st_size > 4000)]
    if not pending:
        return "cached"

    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if gemini_key:
        from src.engine.speech.gemini_tts_model import GeminiTTSModel

        gm = GeminiTTSModel(api_key=gemini_key)
        all_ok = True
        for idx, txt, vkey, out_wav in pending:
            v_name = "Puck" if vkey == "piseth" else "Aoede"
            with tempfile.TemporaryDirectory() as td:
                tmp_m = Path(td) / f"g_{idx}.wav"
                if gm.generate_speech(txt, str(tmp_m), voice_name=v_name):
                    subprocess.run(
                        ["ffmpeg", "-y", "-i", str(tmp_m), "-ac", "1", "-ar", "24000", "-sample_fmt", "s16", str(out_wav)],
                        capture_output=True,
                        check=True,
                    )
                else:
                    all_ok = False
                    break
        if all_ok:
            return "Gemini 2.0 AI"

    import torch
    from transformers import AutoTokenizer, VitsModel

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Loading Meta AI Khmer Neural VITS (facebook/mms-tts-khm) on {device}...")
    tok = AutoTokenizer.from_pretrained("facebook/mms-tts-khm", local_files_only=True)
    mdl = VitsModel.from_pretrained("facebook/mms-tts-khm", local_files_only=True).to(device)
    mdl.eval()
    sr_in = int(getattr(mdl.config, "sampling_rate", 16000) or 16000)
    vocab = set(tok.get_vocab().keys())

    for idx, txt, vkey, out_wav in pending:
        norm = _prepare_mms_khmer(txt)
        clean = "".join(ch for ch in norm if ch in vocab or ch.isspace()).strip()
        inp = tok(clean, return_tensors="pt").to(device)
        mdl.speaking_rate = 1.04
        with torch.no_grad():
            wav_arr = mdl(**inp).waveform[0].detach().cpu().numpy().astype(np.float32)
        wav_arr = np.clip(wav_arr, -0.98, 0.98)
        with tempfile.TemporaryDirectory() as td:
            raw_wav = Path(td) / f"raw_{idx}.wav"
            with wave.open(str(raw_wav), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sr_in)
                wf.writeframes((wav_arr * 32767.0).astype(np.int16).tobytes())
            if vkey == "piseth":
                af = f"highpass=f=75,asetrate={sr_in}*0.87,aresample=24000,atempo=1.18,equalizer=f=155:width_type=o:width=1.2:g=3,loudnorm=I=-16:TP=-1.5:LRA=11"
            else:
                af = f"highpass=f=105,asetrate={sr_in}*1.08,aresample=24000,atempo=0.97,equalizer=f=2600:width_type=o:width=1.4:g=2.5,loudnorm=I=-16:TP=-1.5:LRA=11"
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(raw_wav), "-af", af, "-ac", "1", "-ar", "24000", "-sample_fmt", "s16", str(out_wav)],
                capture_output=True,
                check=True,
            )
    return "Meta AI MMS-KHM"


def build_audio_and_subtitles(doc: Document) -> tuple[list[float], list[float]]:
    TTS_CACHE.mkdir(parents=True, exist_ok=True)
    OUT_VOICE.parent.mkdir(parents=True, exist_ok=True)
    voice_map = {
        "piseth": "ai-mms-khm-male",
        "sreymom": "ai-mms-khm-female",
    }
    items = []
    for idx, (_ch, _off, vkey, txt, _sub) in enumerate(NARRATION_SCRIPT):
        items.append((idx, txt, vkey, TTS_CACHE / f"line_{idx:02d}_{vkey}_ai.wav"))

    print(f"Synthesizing {len(items)} Khmer AI Voice lines (No Edge-TTS)...")
    engine_label = _synth_ai_voice_batch(items)

    sr = 24000
    total_samples = int(300.0 * sr)
    voice_buf = np.zeros(total_samples, dtype=np.float32)

    subtitles: list[tuple[int, int, str]] = []
    speakers: dict[int, str] = {}
    voices_meta: dict[int, str] = {}

    for idx, (ch_idx, off_sec, vkey, _txt, sub_txt) in enumerate(NARRATION_SCRIPT):
        wav_p = TTS_CACHE / f"line_{idx:02d}_{vkey}_ai.wav"
        with wave.open(str(wav_p), "rb") as wf:
            pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32767.0
        start_sec = ch_idx * 30.0 + off_sec
        dur_sec = len(pcm) / float(sr)
        # Clamp within chapter cleanly
        max_end_sec = (ch_idx + 1) * 30.0 - 0.35
        if start_sec + dur_sec > max_end_sec and dur_sec > 0.5:
            dur_sec = max(0.5, max_end_sec - start_sec)
            pcm = pcm[: int(dur_sec * sr)]

        s_idx = int(start_sec * sr)
        e_idx = min(total_samples, s_idx + len(pcm))
        if e_idx > s_idx:
            voice_buf[s_idx:e_idx] += pcm[: e_idx - s_idx]

        f0 = int(round(start_sec * FPS))
        f1 = min(TOTAL_FRAMES - 1, max(f0 + 24, int(round((start_sec + dur_sec) * FPS))))
        sub_idx = len(subtitles)
        subtitles.append((f0, f1, sub_txt))
        speakers[sub_idx] = "ពិសិដ្ឋ" if vkey == "piseth" else "ស្រីមុំ"
        voices_meta[sub_idx] = voice_map[vkey]

    voice_buf = np.clip(voice_buf * 0.92, -0.98, 0.98)
    try:
        with wave.open(str(OUT_VOICE), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes((voice_buf * 32767.0).astype(np.int16).tobytes())
    except PermissionError:
        if not OUT_VOICE.exists():
            raise

    # Synthesize 300s energetic background music (ducked cleanly under voice)
    t = np.linspace(0.0, 300.0, total_samples, endpoint=False, dtype=np.float64)
    bpm = 120.0
    beat_s = 60.0 / bpm
    beat_pos = (t % beat_s) / beat_s
    bar_idx = (t / (beat_s * 4.0)).astype(np.int64)

    kick = 0.24 * np.sin(np.cumsum(2.0 * np.pi * (48.0 + 95.0 * np.exp(-beat_pos * 26.0)) / sr)) * np.exp(-beat_pos * 13.0)
    rng = np.random.default_rng(77)
    sub_pos = ((t + beat_s * 0.5) % beat_s) / beat_s
    hihat = 0.04 * rng.uniform(-1.0, 1.0, total_samples) * np.exp(-sub_pos * 42.0)

    chords = [
        (220.00, 261.63, 329.63),
        (174.61, 220.00, 261.63),
        (261.63, 329.63, 392.00),
        (196.00, 246.94, 293.66),
    ]
    pad = np.zeros(total_samples, dtype=np.float64)
    arp = np.zeros(total_samples, dtype=np.float64)
    step_16 = (t / (beat_s * 0.25)).astype(np.int64)
    step_env = np.exp(-((t % (beat_s * 0.25)) / (beat_s * 0.25)) * 7.5)
    for ci, freqs in enumerate(chords):
        m = (bar_idx % 4) == ci
        tm = t[m]
        pad[m] = 0.12 * sum(np.sin(2.0 * np.pi * f * tm) for f in freqs) / 3.0
        ai = step_16[m] % 3
        af = np.where(ai == 0, freqs[0] * 2.0, np.where(ai == 1, freqs[1] * 2.0, freqs[2] * 2.0))
        arp[m] = 0.065 * np.sin(2.0 * np.pi * af * tm) * step_env[m]

    # Smooth duck envelope where voice is active
    v_abs = np.abs(voice_buf.astype(np.float64))
    win = int(0.25 * sr)
    kernel = np.ones(win, dtype=np.float64) / win
    v_env = np.convolve(v_abs, kernel, mode="same")
    duck = np.clip(1.0 - v_env * 8.0, 0.24, 0.90)

    env_master = np.ones(total_samples, dtype=np.float64)
    env_master[: int(1.5 * sr)] = np.linspace(0.0, 1.0, int(1.5 * sr))
    env_master[-int(3.0 * sr) :] = np.linspace(1.0, 0.0, int(3.0 * sr))

    bgm_mix = np.tanh((kick + hihat + pad + arp) * 1.1) * 0.42 * duck * env_master
    try:
        with wave.open(str(OUT_BGM), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes((bgm_mix * 32767.0).astype(np.int16).tobytes())
    except PermissionError:
        if not OUT_BGM.exists():
            raise

    def _peaks(buf: np.ndarray) -> list[float]:
        spf = max(1, buf.size // TOTAL_FRAMES)
        return [float(np.max(np.abs(buf[f * spf : (f + 1) * spf]))) for f in range(TOTAL_FRAMES)]

    doc.subtitles = subtitles
    doc.subtitle_speakers = speakers
    doc.subtitle_voices = voices_meta
    v_peaks = _peaks(voice_buf)
    b_peaks = _peaks(bgm_mix)
    doc.audio_tracks = [
        AudioTrack(
            id="trk_khmer_voice",
            name="Khmer AI Voice (Piseth & Sreymom AI)",
            file_path=str(OUT_VOICE),
            start_frame=0,
            volume=1.0,
            waveform_peaks=v_peaks,
            category="voice",
        ),
        AudioTrack(
            id="trk_bgm_5min",
            name="Modern Motion BGM (120 BPM)",
            file_path=str(OUT_BGM),
            start_frame=0,
            volume=0.65,
            waveform_peaks=b_peaks,
            category="bg_music",
        ),
    ]
    doc.beat_frames = list(range(0, TOTAL_FRAMES, 12))  # 120 BPM = 12 frames/beat @ 24fps
    return v_peaks, b_peaks


# ── Main Document Builder ─────────────────────────────────────────────────────

def build_document() -> Document:
    doc = Document(
        name="មគ្គុទ្ទេសក៍មុខងារ 2D Animation Studio Pro (5 នាទី)",
        width=W,
        height=H,
        fps=FPS,
        total_frames=TOTAL_FRAMES,
        background_color="#070B16",
    )

    v_peaks, b_peaks = build_audio_and_subtitles(doc)

    # ── Global Persistent Background + Grid + Ambient Stars + Header + Subtitles ─
    bg_layer = VectorLayer(
        name="00_Global_Dark_Studio_BG",
        paths=[
            make_rect_path(
                "sky_grad",
                -120.0,
                -120.0,
                W + 240.0,
                H + 240.0,
                ShapeStyle(
                    fill_color="#050814",
                    stroke_enabled=False,
                    gradient_enabled=True,
                    gradient_color2="#0F1B3D",
                    gradient_angle=125.0,
                ),
            ),
            *[
                make_line_path(
                    f"gx_{i}",
                    [(i * 80.0, 0.0), (i * 80.0, float(H))],
                    ShapeStyle(fill_enabled=False, stroke_color="#1E293B", stroke_width=1.0, opacity=0.35),
                )
                for i in range(1, W // 80)
            ],
            *[
                make_line_path(
                    f"gy_{j}",
                    [(0.0, j * 80.0), (float(W), j * 80.0)],
                    ShapeStyle(fill_enabled=False, stroke_color="#1E293B", stroke_width=1.0, opacity=0.35),
                )
                for j in range(1, H // 80)
            ],
        ],
    )
    doc.layers.append(bg_layer)

    # Ambient glowing radial HUD backdrop orb slowly drifting
    bg_orb = VectorLayer(
        name="00_Ambient_Orb",
        origin_x=0.0,
        origin_y=0.0,
        paths=[
            make_ellipse_path(
                "orb1",
                0.0,
                0.0,
                260.0,
                260.0,
                ShapeStyle(
                    fill_color="#38BDF8",
                    stroke_enabled=False,
                    gradient_enabled=True,
                    gradient_type="radial",
                    gradient_color2="#070B16",
                    opacity=0.16,
                    soft_edge=22.0,
                ),
            ),
        ],
        blend_mode="screen",
    )
    for k in range(0, TOTAL_FRAMES + 1, 120):
        ang = k / 120.0 * 1.1
        bg_orb.tracks["x"].set_keyframe(k, 640.0 + math.cos(ang) * 320.0, InterpolationType.EASE_IN_OUT)
        bg_orb.tracks["y"].set_keyframe(k, 330.0 + math.sin(ang * 1.3) * 140.0, InterpolationType.EASE_IN_OUT)
    doc.layers.append(bg_orb)

    ambient_particles = ParticleLayer(
        name="00_Ambient_Sparks",
        particle_preset="spark",
        particle_count=45,
        velocity=5.5,
        spread=45.0,
        direction=270.0,
        gravity=-0.04,
        particle_size=3.2,
        color_start="#38BDF8",
        color_end="#A855F7",
        emitter_width=1280.0,
        emitter_height=720.0,
    )
    ambient_particles.tracks["opacity"].default_value = 0.55
    doc.layers.append(ambient_particles)

    # Dynamic chapter progress bar cleanly at top (y=10..15)
    prog_bg = VectorLayer(
        name="00_Progress_Track",
        paths=[
            make_rect_path("trk", 40.0, 10.0, 1200.0, 5.0, ShapeStyle(fill_color="#1E293B", stroke_enabled=False), radius=2.5),
        ],
    )
    prog_fill = VectorLayer(
        name="00_Progress_Fill",
        origin_x=40.0,
        origin_y=12.5,
        paths=[
            make_rect_path(
                "bar",
                40.0,
                10.0,
                1200.0,
                5.0,
                ShapeStyle(fill_color="#38BDF8", stroke_enabled=False, gradient_enabled=True, gradient_color2="#EC4899"),
                radius=2.5,
            ),
        ],
        outer_glow_enabled=True,
        outer_glow_color="#38BDF8",
        outer_glow_radius=6.0,
    )
    prog_fill.tracks["scale_x"].set_keyframe(0, 0.005, InterpolationType.LINEAR)
    prog_fill.tracks["scale_x"].set_keyframe(TOTAL_FRAMES - 1, 1.0, InterpolationType.LINEAR)
    doc.layers.extend([prog_bg, prog_fill])

    # Chapter header helper (clear 18px gap below progress bar, top-anchored text)
    chapter_headers = [
        ("01 / 10", "ស្វាគមន៍ & ទិដ្ឋភាពទូទៅ (Studio & 15 Layer Types)", "#38BDF8", "sparkle"),
        ("02 / 10", "ឧបករណ៍គូរ Draw & Vector Tools (18 Tools)", "#22C55E", "star"),
        ("03 / 10", "Fill, Multi-Stroke & Liquid Shapes (Stroke ច្រើនជាន់)", "#EC4899", "chart"),
        ("04 / 10", "ប្រព័ន្ធឆ្អឹង Bones, IK & តួអង្គ 2.5D Rigging", "#F59E0B", "user"),
        ("05 / 10", "លំហ 2.5D Layer Space & មុខងារ 3D ពិតលើ Main Stage", "#38BDF8", "home"),
        ("06 / 10", "Layer Settings FX, Repeat & Color Grading (16 Sliders)", "#A855F7", "gear"),
        ("07 / 10", "Camera, Timeline, 20 Easing Graphs & Motion Path", "#10B981", "camera"),
        ("08 / 10", "Audio Mixer, AI Khmer TTS, Visualizer & Lip-Sync", "#F43F5E", "bell"),
        ("09 / 10", "Particles, Lighting, Curver, PSD/Video & Pro PS/AI Tools", "#06B6D4", "bolt"),
        ("10 / 10", "Export MP4 / WebM / GIF / PNG 4K & សេចក្តីសង្ខេប", "#FACC15", "play"),
    ]

    for ci, (num_lbl, ch_title, ch_col, ch_icon) in enumerate(chapter_headers):
        f0 = ci * CHAP_LEN
        f1 = (ci + 1) * CHAP_LEN
        doc.markers[f0] = f"Ch {ci + 1}: {ch_title}"

        pill = VectorLayer(
            name=f"Ch{ci + 1}_Header_Pill",
            origin_x=98.0,
            origin_y=52.0,
            paths=[
                make_rect_path(
                    "badge",
                    40.0,
                    33.0,
                    116.0,
                    38.0,
                    ShapeStyle(fill_color=ch_col, stroke_color="#FFFFFF", stroke_width=1.5),
                    radius=19.0,
                ),
            ],
            outer_glow_enabled=True,
            outer_glow_color=ch_col,
            outer_glow_radius=10.0,
        )
        pop_in_scale(pill, f0, 1.0, 0.4, 14)
        set_chapter_window(pill, f0, f1, fade=8)

        t_num = make_text(
            f"Ch{ci + 1}_Num",
            num_lbl,
            98.0,
            35.5,
            19.0,
            "#070B14",
            f0,
            f1,
            align="center",
            motion_mode="pop",
            outline_width=0.0,
        )
        t_hdr = make_text(
            f"Ch{ci + 1}_Title",
            ch_title,
            174.0,
            34.0,
            26.0,
            "#F8FAFC",
            f0 + 2,
            f1,
            align="left",
            motion_mode="reveal_clip",
            outline_color="#050814",
            outline_width=2.0,
        )
        ic_lyr = build_vector_icon_layer(ch_icon, cx=1212.0, cy=52.0, size=40.0, color=ch_col)
        ic_lyr.name = f"Ch{ci + 1}_Header_Icon"
        pop_in_scale(ic_lyr, f0 + 4, 1.0, 0.2, 16)
        set_chapter_window(ic_lyr, f0, f1, fade=8)
        doc.layers.extend([pill, t_num, t_hdr, ic_lyr])

    # ── CHAPTER 1 (0..720): Studio Overview & 15 Layer Types ──────────────────
    f0, f1 = 0, 720
    c1_rings = GroupLayer(name="Ch1_Hero_Orbit_Crest", origin_x=340.0, origin_y=310.0)
    pop_in_scale(c1_rings, f0 + 4, 1.0, 0.2, 24)
    set_chapter_window(c1_rings, f0, f1)

    ring_outer = VectorLayer(
        name="Ch1_Ring_Outer",
        origin_x=340.0,
        origin_y=310.0,
        paths=[
            make_ellipse_path("ro", 340.0, 310.0, 170.0, 170.0, ShapeStyle(fill_enabled=False, stroke_color="#38BDF8", stroke_width=5.0, stroke_dashed=True)),
            make_ellipse_path("ri", 340.0, 310.0, 124.0, 124.0, ShapeStyle(fill_color="#0F172A", stroke_color="#A855F7", stroke_width=6.0, extra_strokes=[{"color": "#38BDF8", "width": 12.0, "enabled": True, "cap": "round", "join": "round", "dashed": False}])),
            make_star_path("star_core", 340.0, 310.0, 64.0, 30.0, 6, ShapeStyle(fill_color="#FACC15", stroke_color="#FFFFFF", stroke_width=2.5, gradient_enabled=True, gradient_color2="#F97316")),
        ],
        outer_glow_enabled=True,
        outer_glow_color="#38BDF8",
        outer_glow_radius=20.0,
    )
    ring_outer.tracks["rotation"].set_keyframe(f0, 0.0, InterpolationType.LINEAR)
    ring_outer.tracks["rotation"].set_keyframe(f1, 420.0, InterpolationType.LINEAR)
    c1_rings.children.append(ring_outer)
    doc.layers.append(c1_rings)

    c1_hero_txt = make_text(
        "Ch1_Hero_Big",
        "2D Animation\nStudio Pro",
        340.0,
        498.0,
        34.0,
        "#FFFFFF",
        f0 + 10,
        f1,
        align="center",
        motion_mode="word_pop",
    )
    c1_hero_txt.gradient_enabled = True
    c1_hero_txt.gradient_color_end = "#38BDF8"
    doc.layers.append(c1_hero_txt)

    doc.layers.append(make_card_group("Ch1_Card1", 620.0, 130.0, 590.0, 130.0, "#38BDF8", "15 ប្រភេទ Layers ពេញលេញ", "Vector, Image, Video, Bone, Group, Switch, Mesh3D,\nParticle, Light, Audio Visualizer, Text, Subtitle, Filter...", f0 + 20, f1, slide_from=(120.0, 0.0)))
    doc.layers.append(make_card_group("Ch1_Card2", 620.0, 285.0, 590.0, 130.0, "#A855F7", "60+ Tools & Moho-Style Rigging", "ឧបករណ៍គូរ ចាក់ពណ៌ ឆ្អឹង IK/Smart Bone កាមេរ៉ា 3D\nMotion Path, Graphs និង AI Control Bridge ផ្ទាល់", f0 + 90, f1, slide_from=(120.0, 0.0)))
    doc.layers.append(make_card_group("Ch1_Card3", 620.0, 440.0, 590.0, 130.0, "#22C55E", "គាំទ្រភាសាខ្មែរ & 4K Export", "អក្សរខ្មែរចលនា + បង្កើតសំឡេងខ្មែរ AI + នាំចេញ MP4/GIF/PNG", f0 + 170, f1, slide_from=(120.0, 0.0)))

    # ── CHAPTER 2 (720..1440): Draw & Vector Tools (18 Tools) ─────────────────
    f0, f1 = 720, 1440
    # Animated morphing bezier shape + live corner rotating demo on left
    ch2_demo = VectorLayer(
        name="Ch2_Vector_Morph_Demo",
        origin_x=310.0,
        origin_y=340.0,
        paths=[
            make_rect_path(
                "morph_box",
                190.0,
                220.0,
                240.0,
                240.0,
                ShapeStyle(
                    fill_color="#22C55E",
                    stroke_color="#FFFFFF",
                    stroke_width=5.0,
                    gradient_enabled=True,
                    gradient_color2="#0EA5E9",
                    extra_strokes=[{"color": "#14532D", "width": 14.0, "enabled": True, "cap": "round", "join": "round", "dashed": False}],
                ),
                radius=48.0,
            ),
            make_smooth_wave_path("pen_curve", 130.0, 495.0, 490.0, 28.0, 2.0, 17, ShapeStyle(fill_enabled=False, stroke_color="#FACC15", stroke_width=5.5)),
        ],
        outer_glow_enabled=True,
        outer_glow_color="#22C55E",
        outer_glow_radius=14.0,
    )
    ch2_demo.tracks["rotation"].set_keyframe(f0, -18.0, InterpolationType.EASE_IN_OUT)
    ch2_demo.tracks["rotation"].set_keyframe(f0 + 180, 22.0, InterpolationType.EASE_IN_OUT)
    ch2_demo.tracks["rotation"].set_keyframe(f0 + 360, -15.0, InterpolationType.EASE_IN_OUT)
    ch2_demo.tracks["rotation"].set_keyframe(f0 + 540, 12.0, InterpolationType.EASE_IN_OUT)
    ch2_demo.tracks["rotation"].set_keyframe(f1, 0.0, InterpolationType.SMOOTH)
    ch2_demo.tracks["scale_x"].set_keyframe(f0 + 80, 1.0, InterpolationType.ELASTIC)
    ch2_demo.tracks["scale_x"].set_keyframe(f0 + 220, 1.25, InterpolationType.ELASTIC)
    ch2_demo.tracks["scale_x"].set_keyframe(f0 + 400, 0.88, InterpolationType.BACK_OUT)
    ch2_demo.tracks["scale_x"].set_keyframe(f0 + 580, 1.08, InterpolationType.SMOOTH)
    # Trim animate the yellow curve!
    tr_se2 = ch2_demo.tracks.setdefault("stroke_exposure", KeyframeTrack("stroke_exposure", 1.0))
    tr_se2.set_keyframe(f0 + 30, 0.05, InterpolationType.EASE_IN_OUT)
    tr_se2.set_keyframe(f0 + 240, 1.0, InterpolationType.SMOOTH)
    pop_in_scale(ch2_demo, f0, 1.0, 0.3, 20)
    set_chapter_window(ch2_demo, f0, f1)
    doc.layers.append(ch2_demo)

    doc.layers.append(make_card_group("Ch2_Card1", 600.0, 125.0, 620.0, 130.0, "#22C55E", "Select [G] & Transform Points [T]", "ជ្រើសចំណុចតាម Box/Lasso • អូស Pivot ផ្ទាល់ខ្លួន •\nTransform Box បង្វិល-ពង្រីកស្របតាមមុំរាង (Oriented Box)", f0 + 15, f1, slide_from=(100.0, 0.0)))
    doc.layers.append(make_card_group("Ch2_Card2", 600.0, 280.0, 620.0, 135.0, "#38BDF8", "Pen [P], Curvature [C], Brush [B] & Live Corner", "គូរ Bezier • ជក់ 28+ .abr Brushes • Auto-Weld/Fill\nចុច Live Corner ⊙ កែជ្រុងមូល ១ ជ្រុង ឬច្រើនជ្រុង", f0 + 110, f1, slide_from=(100.0, 0.0)))
    doc.layers.append(make_card_group("Ch2_Card3", 600.0, 440.0, 620.0, 135.0, "#FACC15", "Magnet, Warp, Noise & Text Tool", "ទាញពត់ Perspective / Shear / Bend • Blob & Scatter Brush\nEraser • Point Reduction • Text អក្សរខ្មែរមានចលនា", f0 + 220, f1, slide_from=(100.0, 0.0)))

    # ── CHAPTER 3 (1440..2160): Fill, Multi-Stroke & Liquid Shapes ───────────
    f0, f1 = 1440, 2160
    # Live Liquid Shapes Subtract + Combine animated demo!
    ch3_liquid = VectorLayer(
        name="Ch3_Liquid_Subtract_Demo",
        liquid_shapes_enabled=True,
        paths=[
            make_rect_path(
                "liq_base",
                140.0,
                170.0,
                290.0,
                240.0,
                ShapeStyle(
                    fill_color="#38BDF8",
                    stroke_color="#FFFFFF",
                    stroke_width=5.0,
                    gradient_enabled=True,
                    gradient_color2="#6366F1",
                    extra_strokes=[
                        {"color": "#EC4899", "width": 14.0, "enabled": True, "cap": "round", "join": "round", "dashed": False},
                        {"color": "#FACC15", "width": 24.0, "enabled": True, "cap": "round", "join": "round", "dashed": True},
                    ],
                ),
                radius=28.0,
            ),
            make_ellipse_path("liq_cut", 350.0, 310.0, 95.0, 95.0, ShapeStyle(fill_color="#FFFFFF", stroke_color="#FFFFFF", stroke_width=2.0)),
        ],
        outer_glow_enabled=True,
        outer_glow_color="#EC4899",
        outer_glow_radius=16.0,
    )
    ch3_liquid.paths[1].liquid_op = "subtract"
    # Animate cutter circle moving in and out of base rectangle via point_tracks!
    pid_cut = ch3_liquid.paths[1].id
    for pti, pt in enumerate(ch3_liquid.paths[1].points):
        trx = ch3_liquid.point_tracks[f"{pid_cut}:{pti}:x"] = ch3_liquid.tracks["x"].__class__(f"{pid_cut}:{pti}:x", pt.pos.x)
        try_ = ch3_liquid.point_tracks[f"{pid_cut}:{pti}:y"] = ch3_liquid.tracks["y"].__class__(f"{pid_cut}:{pti}:y", pt.pos.y)
        trx.set_keyframe(f0, pt.pos.x + 120.0, InterpolationType.EASE_IN_OUT)
        trx.set_keyframe(f0 + 180, pt.pos.x - 40.0, InterpolationType.EASE_IN_OUT)
        trx.set_keyframe(f0 + 380, pt.pos.x + 15.0, InterpolationType.EASE_IN_OUT)
        trx.set_keyframe(f1, pt.pos.x - 30.0, InterpolationType.SMOOTH)
        try_.set_keyframe(f0, pt.pos.y - 60.0, InterpolationType.EASE_IN_OUT)
        try_.set_keyframe(f0 + 260, pt.pos.y + 30.0, InterpolationType.EASE_IN_OUT)
        try_.set_keyframe(f1, pt.pos.y - 20.0, InterpolationType.SMOOTH)

    set_chapter_window(ch3_liquid, f0, f1)
    doc.layers.append(ch3_liquid)

    # Stroke Exposure live trim ring underneath
    ch3_trim = VectorLayer(
        name="Ch3_Stroke_Exposure_Ring",
        paths=[
            make_ellipse_path(
                "trim_ell",
                285.0,
                500.0,
                160.0,
                42.0,
                ShapeStyle(
                    fill_enabled=False,
                    stroke_color="#22C55E",
                    stroke_width=8.0,
                    extra_strokes=[{"color": "#FFFFFF", "width": 16.0, "enabled": True, "cap": "round", "join": "round", "dashed": False}],
                ),
            )
        ],
    )
    tr_se3 = ch3_trim.tracks.setdefault("stroke_exposure", KeyframeTrack("stroke_exposure", 1.0))
    tr_se3.set_keyframe(f0 + 20, 0.05, InterpolationType.EASE_IN_OUT)
    tr_se3.set_keyframe(f0 + 260, 1.0, InterpolationType.EASE_IN_OUT)
    tr_se3.set_keyframe(f0 + 480, 0.35, InterpolationType.EASE_IN_OUT)
    tr_se3.set_keyframe(f1 - 40, 1.0, InterpolationType.SMOOTH)
    set_chapter_window(ch3_trim, f0, f1)
    doc.layers.append(ch3_trim)

    doc.layers.append(make_card_group("Ch3_Card1", 590.0, 125.0, 635.0, 130.0, "#EC4899", "Modern Style Panel + Multi-Stroke", "បន្ថែម Stroke ច្រើនជាន់ (Solid/Dashed/Width) + Gradient\nTexture • Soft Edge • Drop Shadow • Eyedropper • Brushes", f0 + 15, f1, slide_from=(100.0, 0.0)))
    doc.layers.append(make_card_group("Ch3_Card2", 590.0, 280.0, 635.0, 135.0, "#38BDF8", "Liquid Shapes Boolean (Combine/Subtract)", "Combine (+) • Subtract (−) • Intersect (∩) • Clip (◫) • Blend (≈)\nកាត់ចេញទាំង Fill ទាំង Stroke ដោយស្វ័យប្រវត្តិរលូន", f0 + 115, f1, slide_from=(100.0, 0.0)))
    doc.layers.append(make_card_group("Ch3_Card3", 590.0, 440.0, 635.0, 135.0, "#22C55E", "Hide Edge, Line Width & Stroke Exposure", "កាត់/លាក់គែម • Taper Profile ចុងតូច-កណ្តាលធំ\nStroke Exposure (Start / End / Offset) គូរខ្សែតាមពេល", f0 + 225, f1, slide_from=(100.0, 0.0)))

    # ── CHAPTER 4 (2160..2880): Bones, IK & 2.5D Character Rigging ──────────
    f0, f1 = 2160, 2880
    rig = BoneLayer(name="Ch4_Articulated_Rig")
    rig.tracks["x"].default_value = 300.0
    rig.tracks["y"].default_value = 465.0
    set_chapter_window(rig, f0, f1)

    # Child positions are local to parent tip; child angles are relative to parent world_angle (-90 = UP).
    b_hip = Bone(id="b_hip", name="Hip", position=Vec2(0.0, 0.0), length=82.0, angle=-90.0, strength=90.0)
    b_chest = Bone(id="b_chest", name="Chest", parent_id="b_hip", position=Vec2(0.0, 0.0), length=82.0, angle=0.0, strength=90.0)
    b_head = Bone(id="b_head", name="Head", parent_id="b_chest", position=Vec2(0.0, 0.0), length=76.0, angle=0.0, strength=85.0)
    # In parent world_angle=-90, local_pos(-12, -40) -> world(-40, +12) from chest tip (0, -164)
    b_arm_l = Bone(id="b_arm_l", name="ArmL", parent_id="b_chest", position=Vec2(-12.0, -40.0), length=68.0, angle=-125.0, strength=70.0)
    b_fore_l = Bone(id="b_fore_l", name="ForeL", parent_id="b_arm_l", position=Vec2(0.0, 0.0), length=58.0, angle=35.0, strength=70.0)
    b_arm_r = Bone(id="b_arm_r", name="ArmR", parent_id="b_chest", position=Vec2(-12.0, 40.0), length=68.0, angle=125.0, strength=70.0)
    b_fore_r = Bone(id="b_fore_r", name="ForeR", parent_id="b_arm_r", position=Vec2(0.0, 0.0), length=58.0, angle=-45.0, strength=70.0, squash_stretch=True)

    # Animate smooth expressive waving & friendly sway across 30s!
    tr_b_hip = rig.bone_tracks.setdefault("b_hip:angle", KeyframeTrack("b_hip:angle", -90.0))
    tr_b_chest = rig.bone_tracks.setdefault("b_chest:angle", KeyframeTrack("b_chest:angle", 0.0))
    tr_b_head = rig.bone_tracks.setdefault("b_head:angle", KeyframeTrack("b_head:angle", 0.0))
    tr_b_arm_r = rig.bone_tracks.setdefault("b_arm_r:angle", KeyframeTrack("b_arm_r:angle", 125.0))
    tr_b_fore_r = rig.bone_tracks.setdefault("b_fore_r:angle", KeyframeTrack("b_fore_r:angle", -45.0))
    tr_b_arm_l = rig.bone_tracks.setdefault("b_arm_l:angle", KeyframeTrack("b_arm_l:angle", -125.0))
    tr_b_fore_l = rig.bone_tracks.setdefault("b_fore_l:angle", KeyframeTrack("b_fore_l:angle", 35.0))
    for kf in range(f0, f1 + 1, 24):
        ph = (kf - f0) / 24.0
        tr_b_hip.set_keyframe(kf, -90.0 + math.sin(ph * 1.1) * 4.5, InterpolationType.SMOOTH)
        tr_b_chest.set_keyframe(kf, math.cos(ph * 1.1) * 5.0, InterpolationType.SMOOTH)
        tr_b_head.set_keyframe(kf, math.sin(ph * 1.8) * 7.5, InterpolationType.SMOOTH)
        tr_b_arm_r.set_keyframe(kf, 85.0 - math.sin(ph * 2.4) * 38.0, InterpolationType.SMOOTH)
        tr_b_fore_r.set_keyframe(kf, -55.0 + math.cos(ph * 2.4) * 28.0, InterpolationType.SMOOTH)
        tr_b_arm_l.set_keyframe(kf, -118.0 - math.sin(ph * 1.8) * 18.0, InterpolationType.SMOOTH)
        tr_b_fore_l.set_keyframe(kf, 30.0 + math.cos(ph * 1.8) * 20.0, InterpolationType.SMOOTH)

    rig.bones = [b_hip, b_chest, b_head, b_arm_l, b_fore_l, b_arm_r, b_fore_r]

    # Vector layers bound to a bone live in that bone's local +X space (x: 0..length, y: left(-)/right(+))
    legs_v = VectorLayer(
        name="Ch4_Rig_Legs",
        bound_bone_id="b_hip",
        paths=[
            make_rect_path("leg_l", -80.0, -30.0, 84.0, 22.0, ShapeStyle(fill_color="#1E3A8A", stroke_color="#FFFFFF", stroke_width=2.5), radius=11.0),
            make_rect_path("leg_r", -80.0, 8.0, 84.0, 22.0, ShapeStyle(fill_color="#1E3A8A", stroke_color="#FFFFFF", stroke_width=2.5), radius=11.0),
            make_rect_path("shoe_l", -92.0, -34.0, 18.0, 30.0, ShapeStyle(fill_color="#F59E0B", stroke_color="#FFFFFF", stroke_width=2.0), radius=8.0),
            make_rect_path("shoe_r", -92.0, 4.0, 18.0, 30.0, ShapeStyle(fill_color="#F59E0B", stroke_color="#FFFFFF", stroke_width=2.0), radius=8.0),
        ],
    )
    body_v = VectorLayer(
        name="Ch4_Rig_Body",
        bound_bone_id="b_chest",
        paths=[
            make_rect_path("pelvis", -62.0, -36.0, 72.0, 72.0, ShapeStyle(fill_color="#0369A1", stroke_color="#FFFFFF", stroke_width=2.5), radius=20.0),
            make_rect_path("torso", -4.0, -44.0, 92.0, 88.0, ShapeStyle(fill_color="#38BDF8", stroke_color="#FFFFFF", stroke_width=3.0, gradient_enabled=True, gradient_color2="#0284C7"), radius=24.0),
            make_rect_path("collar", 74.0, -18.0, 14.0, 36.0, ShapeStyle(fill_color="#F59E0B", stroke_color="#FFFFFF", stroke_width=2.0), radius=7.0),
        ],
    )
    arm_l_v = VectorLayer(
        name="Ch4_Rig_ArmL",
        bound_bone_id="b_arm_l",
        paths=[
            make_rect_path("upper_al", -4.0, -11.0, 74.0, 22.0, ShapeStyle(fill_color="#F59E0B", stroke_color="#FFFFFF", stroke_width=2.5), radius=11.0),
        ],
    )
    fore_l_v = VectorLayer(
        name="Ch4_Rig_ForeL",
        bound_bone_id="b_fore_l",
        paths=[
            make_rect_path("fore_al", -4.0, -10.0, 64.0, 20.0, ShapeStyle(fill_color="#FBBF24", stroke_color="#FFFFFF", stroke_width=2.5), radius=10.0),
        ],
    )
    arm_r_v = VectorLayer(
        name="Ch4_Rig_ArmR",
        bound_bone_id="b_arm_r",
        paths=[
            make_rect_path("upper_ar", -4.0, -11.0, 74.0, 22.0, ShapeStyle(fill_color="#F59E0B", stroke_color="#FFFFFF", stroke_width=2.5), radius=11.0),
        ],
    )
    fore_r_v = VectorLayer(
        name="Ch4_Rig_ForeR",
        bound_bone_id="b_fore_r",
        paths=[
            make_rect_path("fore_ar", -4.0, -10.0, 64.0, 20.0, ShapeStyle(fill_color="#FBBF24", stroke_color="#FFFFFF", stroke_width=2.5), radius=10.0),
        ],
    )
    head_v = VectorLayer(
        name="Ch4_Rig_Head",
        bound_bone_id="b_head",
        paths=[
            make_ellipse_path("hd", 52.0, 0.0, 50.0, 48.0, ShapeStyle(fill_color="#FDE68A", stroke_color="#0F172A", stroke_width=3.0)),
            make_ellipse_path("cheek_l", 38.0, -25.0, 5.5, 9.0, ShapeStyle(fill_color="#FB7185", stroke_enabled=False, opacity=0.55)),
            make_ellipse_path("cheek_r", 38.0, 25.0, 5.5, 9.0, ShapeStyle(fill_color="#FB7185", stroke_enabled=False, opacity=0.55)),
            make_ellipse_path("eye_l", 56.0, -17.0, 9.0, 7.5, ShapeStyle(fill_color="#0F172A", stroke_enabled=False)),
            make_ellipse_path("eye_r", 56.0, 17.0, 9.0, 7.5, ShapeStyle(fill_color="#0F172A", stroke_enabled=False)),
            make_ellipse_path("glint_l", 59.0, -19.0, 2.5, 2.5, ShapeStyle(fill_color="#FFFFFF", stroke_enabled=False)),
            make_ellipse_path("glint_r", 59.0, 15.0, 2.5, 2.5, ShapeStyle(fill_color="#FFFFFF", stroke_enabled=False)),
            make_line_path("smile", [(36.0, -14.0), (28.0, 0.0), (36.0, 14.0)], ShapeStyle(fill_enabled=False, stroke_color="#EF4444", stroke_width=3.5), closed=False),
        ],
    )
    rig.children.extend([legs_v, arm_l_v, fore_l_v, body_v, arm_r_v, fore_r_v, head_v])
    doc.layers.append(rig)

    doc.layers.append(make_card_group("Ch4_Card1", 590.0, 120.0, 635.0, 134.0, "#F59E0B", "Bone Rigging, IK & Smart Bones", "Add Bone • Sketch Bones • IK Pose • Target Bone • Pin Bone\nBone Strength • Flexi-Bind • Bind Points • Reparent Bone", f0 + 15, f1, slide_from=(80.0, 0.0)))
    doc.layers.append(make_card_group("Ch4_Card2", 590.0, 274.0, 635.0, 134.0, "#EC4899", "Squash & Stretch + Wind Physics", "ជក់ឆ្អឹងយឺតលោត (Squash & Stretch) • Dynamic Wind\nធ្វើឱ្យសក់ អាវ ឬវត្ថុយោលតាមកម្លាំងទំនាញស្វ័យប្រវត្តិ", f0 + 115, f1, slide_from=(80.0, 0.0)))
    doc.layers.append(make_card_group("Ch4_Card3", 590.0, 428.0, 635.0, 134.0, "#38BDF8", "តួអង្គ 2.5D ៤ បច្ចេកទេស Pro", "1) Multi-Layer Z-Depth  2) Face Camera (Billboard)\n3) Angle Switch 360° Auto-Flip  4) Smart Bone Turn Rig", f0 + 225, f1, slide_from=(80.0, 0.0)))

    # ── CHAPTER 5 (2880..3600): 2.5D Layer Space & True 3D Stage ────────────
    f0, f1 = 2880, 3600
    name_h, verts_h, faces_h, fcols_h, base_h = create_primitive_mesh3d_data("house", scale_px=95.0)
    mesh_house = Mesh3DLayer(name="Ch5_3D_House", vertices=verts_h, faces=faces_h, face_color=base_h, face_colors=fcols_h)
    mesh_house.tracks["x"].default_value = 300.0
    mesh_house.tracks["y"].default_value = 345.0
    mesh_house.tracks["z"].default_value = 0.0
    mesh_house.tracks["rotate_x"].set_keyframe(f0, 18.0, InterpolationType.EASE_IN_OUT)
    mesh_house.tracks["rotate_x"].set_keyframe(f0 + 360, 28.0, InterpolationType.EASE_IN_OUT)
    mesh_house.tracks["rotate_x"].set_keyframe(f1, 18.0, InterpolationType.EASE_IN_OUT)
    mesh_house.tracks["rotate_y"].set_keyframe(f0, -35.0, InterpolationType.LINEAR)
    mesh_house.tracks["rotate_y"].set_keyframe(f1, 325.0, InterpolationType.LINEAR)
    pop_in_scale(mesh_house, f0, 1.15, 0.2, 22)
    set_chapter_window(mesh_house, f0, f1)
    doc.layers.append(mesh_house)

    # Stacked 2.5D Z-depth plane cards tilting in XY next to house
    z_card = VectorLayer(
        name="Ch5_25D_Card_Tilt",
        origin_x=300.0,
        origin_y=505.0,
        paths=[
            make_rect_path("zc", 185.0, 470.0, 230.0, 70.0, ShapeStyle(fill_color="#1E293B", stroke_color="#38BDF8", stroke_width=3.5), radius=14.0),
        ],
    )
    z_card.tracks["rotate_y"].set_keyframe(f0, -35.0, InterpolationType.EASE_IN_OUT)
    z_card.tracks["rotate_y"].set_keyframe(f0 + 360, 35.0, InterpolationType.EASE_IN_OUT)
    z_card.tracks["rotate_y"].set_keyframe(f1, -20.0, InterpolationType.SMOOTH)
    z_card.tracks["rotate_x"].default_value = 18.0
    set_chapter_window(z_card, f0, f1)
    doc.layers.append(z_card)

    doc.layers.append(make_card_group("Ch5_Card1", 590.0, 125.0, 635.0, 130.0, "#38BDF8", "3D Orbit (Alt+Drag) & 3D Axis Gizmo", "បង្វិលមើលចំហៀង 360° លើ Main Stage • 3D Floor Grid\nព្រួញ X(ក្រហម) Y(បៃតង) Z(ខៀវ) • Z-Sorting ស្វ័យប្រវត្តិ", f0 + 15, f1, slide_from=(100.0, 0.0)))
    doc.layers.append(make_card_group("Ch5_Card2", 590.0, 280.0, 635.0, 135.0, "#F59E0B", "5 Moho Pro 3D Stage Tools", "3D Move/Depth • Add 3D Object (House/Cube/Tree/Cone...)\nExtrude 2D→3D • 3D Rotate • 3D Orbit View", f0 + 115, f1, slide_from=(100.0, 0.0)))
    doc.layers.append(make_card_group("Ch5_Card3", 590.0, 440.0, 635.0, 135.0, "#22C55E", "Rotate XY, Shear & Extrude Vector", "បង្វិល Layer លើអ័ក្ស X/Y • ទាញ Shear • Extrude ក្រាស់\nនិងនាំចូល Model 3D ប្រភេទ .obj ជាមួយពន្លឺ Shading", f0 + 225, f1, slide_from=(100.0, 0.0)))

    # ── CHAPTER 6 (3600..4320): Layer Settings FX, Repeat & Color Grading ─────
    f0, f1 = 3600, 4320
    # Radial Repeat Mandala pulsing & rotating!
    ch6_repeat = VectorLayer(
        name="Ch6_Radial_Repeat_Mandala",
        origin_x=310.0,
        origin_y=340.0,
        repeat_mode="radial",
        repeat_count=10,
        repeat_radius=0.0,
        outer_glow_enabled=True,
        outer_glow_color="#A855F7",
        outer_glow_radius=20.0,
        drop_shadow=True,
        shadow_offset=12.0,
        rim_light_enabled=True,
        rim_light_color="#FACC15",
        paths=[
            make_rect_path(
                "petal",
                365.0,
                315.0,
                95.0,
                46.0,
                ShapeStyle(fill_color="#A855F7", stroke_color="#FFFFFF", stroke_width=2.5, gradient_enabled=True, gradient_color2="#38BDF8"),
                radius=22.0,
            ),
        ],
    )
    ch6_repeat.tracks["rotation"].set_keyframe(f0, 0.0, InterpolationType.LINEAR)
    ch6_repeat.tracks["rotation"].set_keyframe(f1, 240.0, InterpolationType.LINEAR)
    pop_in_scale(ch6_repeat, f0, 1.0, 0.15, 22)
    set_chapter_window(ch6_repeat, f0, f1)
    doc.layers.append(ch6_repeat)

    doc.layers.append(make_card_group("Ch6_Card1", 590.0, 125.0, 635.0, 130.0, "#A855F7", "Layer Settings FX (Double-Click Layer)", "Drop & Perspective Shadow • Shading • Outline • Fill Overlay\nGradient Overlay • Outer Glow • Rim Light • Inner Glow • Blur", f0 + 15, f1, slide_from=(100.0, 0.0)))
    doc.layers.append(make_card_group("Ch6_Card2", 590.0, 280.0, 635.0, 135.0, "#38BDF8", "Repeat Modes: Radial, Grid & Mirror", "បំបែករូបជារង្វង់ Radial (ដូចផ្កាខាងឆ្វេង) តារាង Grid\nឬឆ្លុះ Mirror • Motion Blur • Wavy Sketchy Noise", f0 + 115, f1, slide_from=(100.0, 0.0)))
    doc.layers.append(make_card_group("Ch6_Card3", 590.0, 440.0, 635.0, 135.0, "#22C55E", "Chroma Key & 16 Color Grading LUTs", "កាត់ផ្ទៃពណ៌បៃតង Chroma Key • Face Smooth\nExposure, Contrast, Saturation, Temperature, Vignette, Grain", f0 + 225, f1, slide_from=(100.0, 0.0)))

    # ── CHAPTER 7 (4320..5040): Camera, Timeline, 20 Easing & Motion Path ──────
    f0, f1 = 4320, 5040
    # 4 Easing Comparison Racers (Linear, BackOut, Bounce, Elastic) racing left->right!
    e_tracks = [
        ("Linear", InterpolationType.LINEAR, "#94A3B8", 180.0),
        ("BackOut", InterpolationType.BACK_OUT, "#38BDF8", 275.0),
        ("Bounce", InterpolationType.BOUNCE, "#F59E0B", 370.0),
        ("Elastic", InterpolationType.ELASTIC, "#10B981", 465.0),
    ]
    for idx_e, (e_lbl, e_type, e_col, ey) in enumerate(e_tracks):
        rail = VectorLayer(
            name=f"Ch7_Rail_{e_lbl}",
            paths=[
                make_line_path("ln", [(95.0, ey + 22.0), (505.0, ey + 22.0)], ShapeStyle(fill_enabled=False, stroke_color="#334155", stroke_width=4.0, stroke_dashed=True)),
            ],
        )
        set_chapter_window(rail, f0, f1)
        puck = VectorLayer(
            name=f"Ch7_Puck_{e_lbl}",
            origin_x=0.0,
            origin_y=0.0,
            paths=[
                make_ellipse_path("dot", 0.0, 0.0, 22.0, 22.0, ShapeStyle(fill_color=e_col, stroke_color="#FFFFFF", stroke_width=3.0)),
            ],
            outer_glow_enabled=True,
            outer_glow_color=e_col,
            outer_glow_radius=12.0,
        )
        puck.tracks["y"].default_value = ey + 22.0
        # Race across 3 times inside chapter!
        for r_i in range(3):
            rf0 = f0 + 20 + r_i * 220
            puck.tracks["x"].set_keyframe(rf0, 105.0, e_type)
            puck.tracks["x"].set_keyframe(rf0 + 130, 495.0, InterpolationType.STEP)
        set_chapter_window(puck, f0, f1)
        lbl_t = make_text(f"Ch7_Lbl_{e_lbl}", e_lbl, 95.0, ey - 24.0, 18.0, e_col, f0, f1, motion_mode="fade", outline_width=1.8)
        doc.layers.extend([rail, puck, lbl_t])

    doc.layers.append(make_card_group("Ch7_Card1", 590.0, 125.0, 635.0, 130.0, "#10B981", "20 Easing Modes & Bezier Graph Editor", "Linear • Smooth • Step • Bezier • Back • Bounce 1–6\nElastic • Stagger • Cycle • Noisy (មើលគ្រាប់រត់ខាងឆ្វេង!)", f0 + 15, f1, slide_from=(100.0, 0.0)))
    doc.layers.append(make_card_group("Ch7_Card2", 590.0, 280.0, 635.0, 135.0, "#38BDF8", "Motion Path, Spacing & Follow Path", "ទាញផ្លូវកោង Bezier Handles • Spacing (ញឹកដើម/ចុង)\nFollow Path + Auto-Rotate • Animated Layer Order", f0 + 115, f1, slide_from=(100.0, 0.0)))
    doc.layers.append(make_card_group("Ch7_Card3", 590.0, 440.0, 635.0, 135.0, "#F59E0B", "Camera Tools & Depth of Field (DOF)", "Track Camera • Zoom • Roll • Pan/Tilt 3D • Preset Angles\nកំណត់ DOF ច្បាស់មុខ-ព្រាលក្រោយ ដូចកាមេរ៉ាភាពយន្ត", f0 + 225, f1, slide_from=(100.0, 0.0)))

    # ── CHAPTER 8 (5040..5760): Audio, Khmer TTS, Visualizer & Lip-Sync ─────
    f0, f1 = 5040, 5760
    # Live AudioVisualizerLayer driven by real voice waveform peaks!
    # Live AudioVisualizerLayer driven by 16-band musical spectrum from voice + BGM peaks
    avis_spec = [
        [
            round(min(1.0, max(0.10, (p * 1.35 + b * 0.65) * (0.65 + 0.35 * math.sin(fi * 0.28 + bi * 0.7)))), 3)
            for bi in range(16)
        ]
        for fi, (p, b) in enumerate(zip(v_peaks, b_peaks))
    ]
    avis = AudioVisualizerLayer(
        name="Ch8_Live_Audio_Visualizer",
        audio_path=str(OUT_VOICE),
        vis_style="circle",
        bar_count=56,
        radius=115.0,
        bar_width=6.0,
        bar_height=95.0,
        sensitivity=1.7,
        color="#F43F5E",
        color2="#38BDF8",
        gradient_enabled=True,
        glow_enabled=True,
        rotation_speed=18.0,
        audio_track_id="trk_khmer_voice",
        spectrum_frames=avis_spec,
    )
    avis.tracks["x"].default_value = -340.0  # centered at 640-340=300 on stage
    avis.tracks["y"].default_value = -20.0
    set_chapter_window(avis, f0, f1)
    doc.layers.append(avis)

    doc.layers.append(make_card_group("Ch8_Card1", 590.0, 125.0, 635.0, 130.0, "#F43F5E", "AI Khmer Neural Voice (និយាយខ្មែរ AI)", "Meta AI MMS-KHM (GPU VITS) • Gemini 2.0 Audio • Cloud TTS\nបង្កើតសំឡេង AI និងកំណត់ Timestamp ស្របតាម Subtitle ភ្លាមៗ", f0 + 15, f1, slide_from=(100.0, 0.0)))
    doc.layers.append(make_card_group("Ch8_Card2", 590.0, 280.0, 635.0, 135.0, "#38BDF8", "Audio Visualizer & Beat Markers", "Circle, Bars, Mirror, Wave (លោតតាមសំឡេងនិយាយខាងឆ្វេង!)\nAuto Beat Detect • Bind ជាមួយ Bones ឱ្យរាំតាមភ្លេង", f0 + 115, f1, slide_from=(100.0, 0.0)))
    doc.layers.append(make_card_group("Ch8_Card3", 590.0, 440.0, 635.0, 135.0, "#22C55E", "4-Channel Audio Mixer & Lip-Sync", "Voice, BGM, SFX, Video Volume ដាច់ដោយឡែក\nAuto Lip-Sync Switch Layer • AI Auto Translate Subtitles", f0 + 225, f1, slide_from=(100.0, 0.0)))

    # ── CHAPTER 9 (5760..6480): Special Tools, Particles, Light, PSD & Pro Design
    f0, f1 = 5760, 6480
    ch9_light = LightLayer(
        name="Ch9_Spotlight_Demo",
        light_style="spotlight",
        light_x=300.0,
        light_y=330.0,
        light_color="#38BDF8",
        ambient_color="#050814",
        ambient_darkness=0.35,
        radius=240.0,
        intensity=0.85,
        cone_angle=95.0,
    )
    ch9_light.tracks["x"].set_keyframe(f0, -90.0, InterpolationType.EASE_IN_OUT)
    ch9_light.tracks["x"].set_keyframe(f0 + 360, 110.0, InterpolationType.EASE_IN_OUT)
    ch9_light.tracks["x"].set_keyframe(f1, -40.0, InterpolationType.EASE_IN_OUT)
    set_chapter_window(ch9_light, f0, f1)

    ch9_spark = ParticleLayer(
        name="Ch9_Particle_Demo",
        particle_preset="fire",
        particle_count=65,
        velocity=10.0,
        spread=40.0,
        direction=270.0,
        gravity=-0.12,
        particle_size=7.0,
        color_start="#FACC15",
        color_end="#EF4444",
        emitter_width=240.0,
        emitter_height=40.0,
    )
    ch9_spark.tracks["x"].default_value = 180.0
    ch9_spark.tracks["y"].default_value = 460.0
    set_chapter_window(ch9_spark, f0, f1)

    ch9_pro_badge = make_rect_path(
        "pro_hub",
        160.0,
        220.0,
        280.0,
        150.0,
        ShapeStyle(fill_color="#0F172A", stroke_color="#06B6D4", stroke_width=2.0, gradient_enabled=True, gradient_color2="#1E2F54"),
        radius=20.0,
    )
    ch9_pro_box = VectorLayer(name="Ch9_Pro_Design_Box", paths=[ch9_pro_badge], outer_glow_enabled=True, outer_glow_color="#06B6D4", outer_glow_radius=14.0)
    add_float_bob(ch9_pro_box, f0, f1, 0.0, amp=12.0, period=48)
    set_chapter_window(ch9_pro_box, f0, f1)
    ch9_pro_lbl = make_text("Ch9_Pro_Lbl", "PS & AI Studio\nMagic Wand • Shape Builder\nText On Path & Solo", 300.0, 250.0, 20.0, "#67E8F9", f0 + 8, f1, align="center", motion_mode="word_pop", outline_width=0.0)
    add_float_bob(ch9_pro_lbl, f0, f1, 250.0, amp=12.0, period=48)

    doc.layers.extend([ch9_light, ch9_spark, ch9_pro_box, ch9_pro_lbl])

    doc.layers.append(make_card_group("Ch9_Card1", 590.0, 125.0, 635.0, 130.0, "#06B6D4", "Particles & Dynamic Lighting", "Rain, Snow, Fire, Smoke, Spark, Leaves • Point & Spot Light\nCrop Image • Image Mask • Curver & Smart Mesh Warp", f0 + 15, f1, slide_from=(100.0, 0.0)))
    doc.layers.append(make_card_group("Ch9_Card2", 590.0, 280.0, 635.0, 135.0, "#F59E0B", "Import PSD Layers & Video Editor", "នាំចូល Photoshop .psd រក្សាទុកជា Layers ដាច់ៗ\nVideo Layers (Trim / Chroma Key) & Vector SVG Import", f0 + 115, f1, slide_from=(100.0, 0.0)))
    doc.layers.append(make_card_group("Ch9_Card3", 590.0, 440.0, 635.0, 135.0, "#22C55E", "Shape Builder, Magic Wand & Solo (PS/AI)", "Shape Builder (Shift+M) • 1-Click Auto Remove BG • Text On Path\nFloating Taskbar • Isolation Mode • Adjustment Filter Layers", f0 + 225, f1, slide_from=(100.0, 0.0)))

    # ── CHAPTER 10 (6480..7200): Export 4K & Grand Finale ────────────────────
    f0, f1 = 6480, 7200
    ch10_crest = GroupLayer(name="Ch10_Finale_Crest", origin_x=0.0, origin_y=0.0)
    ch10_crest.tracks["x"].default_value = 640.0
    ch10_crest.tracks["y"].default_value = 265.0
    pop_in_scale(ch10_crest, f0 + 6, 1.0, 0.15, 24)
    set_chapter_window(ch10_crest, f0, f1)

    c10_spin = VectorLayer(
        name="Ch10_Crest_Spin",
        paths=[
            make_ellipse_path("r1", 0.0, 0.0, 135.0, 135.0, ShapeStyle(fill_enabled=False, stroke_color="#FACC15", stroke_width=6.0, stroke_dashed=True)),
            make_ellipse_path("r2", 0.0, 0.0, 102.0, 102.0, ShapeStyle(fill_color="#0F172A", stroke_color="#38BDF8", stroke_width=5.0, extra_strokes=[{"color": "#EC4899", "width": 12.0, "enabled": True, "cap": "round", "join": "round", "dashed": False}])),
            make_star_path("st", 0.0, 0.0, 58.0, 26.0, 8, ShapeStyle(fill_color="#FACC15", stroke_color="#FFFFFF", stroke_width=2.5)),
        ],
        outer_glow_enabled=True,
        outer_glow_color="#FACC15",
        outer_glow_radius=22.0,
    )
    c10_spin.tracks["rotation"].set_keyframe(f0, 0.0, InterpolationType.LINEAR)
    c10_spin.tracks["rotation"].set_keyframe(f1, 360.0, InterpolationType.LINEAR)
    ch10_crest.children.append(c10_spin)
    doc.layers.append(ch10_crest)

    # Export bar animation 0 -> 100%
    exp_bg = VectorLayer(
        name="Ch10_Export_Track",
        paths=[make_rect_path("ebg", 340.0, 425.0, 600.0, 26.0, ShapeStyle(fill_color="#1E293B", stroke_color="#475569", stroke_width=2.0), radius=13.0)],
    )
    set_chapter_window(exp_bg, f0, f1)
    exp_fill = VectorLayer(
        name="Ch10_Export_Fill",
        origin_x=340.0,
        origin_y=438.0,
        paths=[make_rect_path("efill", 340.0, 427.0, 596.0, 22.0, ShapeStyle(fill_color="#22C55E", stroke_enabled=False, gradient_enabled=True, gradient_color2="#38BDF8"), radius=11.0)],
    )
    exp_fill.tracks["scale_x"].set_keyframe(f0 + 20, 0.02, InterpolationType.EASE_IN_OUT)
    exp_fill.tracks["scale_x"].set_keyframe(f0 + 360, 1.0, InterpolationType.SMOOTH)
    set_chapter_window(exp_fill, f0, f1)

    t_fin1 = make_text("Ch10_Summary", "Export: MP4 (H.264) • WebM • GIF • PNG Sequence • 4K UHD", 640.0, 468.0, 24.0, "#FACC15", f0 + 25, f1, align="center", motion_mode="pop")
    t_fin2 = make_text("Ch10_Thanks", "សូមអរគុណ! 2D Animation Studio Pro — .anim Project", 640.0, 512.0, 32.0, "#FFFFFF", f0 + 180, f1, align="center", motion_mode="bounce")
    doc.layers.extend([exp_bg, exp_fill, t_fin1, t_fin2])

    # Gentle energetic Camera zoom pulse at Chapter boundaries!
    cam_z = doc.camera_tracks["zoom"]
    cam_z.default_value = 1.0
    for ci in range(10):
        cf = ci * CHAP_LEN
        cam_z.set_keyframe(cf, 1.045, InterpolationType.BACK_OUT)
        cam_z.set_keyframe(cf + 28, 1.0, InterpolationType.SMOOTH)
        if cf > 0:
            cam_z.set_keyframe(cf - 6, 1.0, InterpolationType.EASE_IN)
    cam_z.set_keyframe(TOTAL_FRAMES - 1, 1.0, InterpolationType.SMOOTH)

    # ── Synchronized Khmer SubtitleLayer ───────────────────────────────────────
    sub_layer = SubtitleLayer(
        name="99_Khmer_Subtitles",
        width=1100.0,
        height=64.0,
        font_family="Khmer OS Battambang",
        font_size=21.0,
        text_color="#F8FAFC",
        bg_color="#0B1222",
        bg_alpha=225,
    )
    sub_layer.tracks["x"].default_value = 90.0
    sub_layer.tracks["y"].default_value = 634.0
    doc.layers.append(sub_layer)

    return doc


def render_cover(doc: Document) -> bytes:
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QApplication
    from src.engine.renderer import render_document_frame

    _app = QApplication.instance() or QApplication([])
    img = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(img)
    render_document_frame(p, doc, 36.0)
    p.end()
    img.save(str(OUT_COVER))
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def main() -> None:
    doc = build_document()
    cover_bytes = render_cover(doc)
    save_project(doc, str(OUT_ANIM), preview_bytes=cover_bytes)
    print(f"Saved 5-minute Khmer Motion project: {OUT_ANIM}")
    print(f"Duration: {doc.total_frames} frames @ {doc.fps} fps = {doc.total_frames / doc.fps:.1f}s")
    print(f"Layers: {len(doc.layers)}, Subtitles: {len(doc.subtitles)}, Audio tracks: {len(doc.audio_tracks)}")


if __name__ == "__main__":
    main()
