"""Build a 10-minute (14,400 frames @ 24fps, 1280x720) Motion Video + Cartoon Storytelling
project explaining how to use 2D Cartoon Animation Studio and its tools.

Outputs:
- projects/studio_10min_showcase/studio_10min_showcase.anim
- projects/studio_10min_showcase/bgm_10min_showcase.wav
- projects/studio_10min_showcase/cover.png
"""
from __future__ import annotations

import math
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
    FilterLayer,
    GroupLayer,
    ImageLayer,
    LightLayer,
    Mesh3DLayer,
    ParticleLayer,
    PatchLayer,
    ReferenceLayer,
    SubtitleLayer,
    SwitchLayer,
    TextLayer,
    VectorLayer,
    WindLayer,
)
from src.core.rigging.scene3d import create_primitive_mesh3d_data
from src.core.model.shapes import (
    VectorPath,
    VectorPoint,
    make_arrow_path,
    make_ellipse_path,
    make_named_shape_path,
    make_rectangle_path,
    make_star_path,
    make_triangle_path,
)
from src.core.model.types import InterpolationType, ShapeStyle
from src.core.serialization.project_io import save_project
from src.engine.speech.gemini_tts_model import GeminiTTSModel

OUT_DIR = Path(__file__).resolve().parent
OUT_ANIM = OUT_DIR / "studio_10min_showcase.anim"
OUT_BGM = OUT_DIR / "bgm_10min_showcase.wav"
OUT_COVER = OUT_DIR / "cover.png"

W, H, FPS, TOTAL_FRAMES = 1280, 720, 24, 14400  # 10 minutes = 600s @ 24fps


def _set_vis_window(layer, f_in: int, f_out: int, fade: int = 10) -> None:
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
) -> TextLayer:
    lyr = TextLayer(name=name, text=text, font_size=size, text_color=color, bold=bold, align=align)
    lyr.tracks["x"].default_value = x
    lyr.tracks["y"].default_value = y
    return lyr


def _build_sokha_rig() -> BoneLayer:
    """Build rigged cartoon character Sokha (Body, Head, Arms, Legs) with 10-minute idle/gesture animation."""
    rig = BoneLayer(name="Sokha (Animator)")
    rig.tracks["x"].default_value = 220.0
    rig.tracks["y"].default_value = 470.0

    # Bone hierarchy (position is relative to parent's tip, or BoneLayer origin for root)
    b_root = Bone(id="b_root", name="Root", position=Vec2(0, 0), length=75.0, angle=-90.0)
    b_head = Bone(id="b_head", name="Head", parent_id="b_root", position=Vec2(0, -7), length=55.0, angle=0.0)
    b_larm = Bone(id="b_larm", name="LeftArm", parent_id="b_root", position=Vec2(-26, 10), length=60.0, angle=145.0)
    b_rarm = Bone(id="b_rarm", name="RightArm", parent_id="b_root", position=Vec2(26, 10), length=60.0, angle=-25.0)
    b_lleg = Bone(id="b_lleg", name="LeftLeg", parent_id="b_root", position=Vec2(-16, 75), length=70.0, angle=95.0)
    b_rleg = Bone(id="b_rleg", name="RightLeg", parent_id="b_root", position=Vec2(16, 75), length=70.0, angle=85.0)
    rig.bones = [b_root, b_head, b_larm, b_rarm, b_lleg, b_rleg]

    # Cartoon vector body
    body_lyr = VectorLayer(name="Sokha Body")
    torso = make_named_shape_path(
        "rounded_rect", -28, -75, 56, 78,
        ShapeStyle(fill_color="#3B82F6", stroke_color="#0F172A", stroke_width=3.0),
    )
    head = make_ellipse_path(0, -112, 34, 34, ShapeStyle(fill_color="#FDBA74", stroke_color="#0F172A", stroke_width=3.0))
    hair = make_named_shape_path(
        "arch", -36, -152, 72, 42,
        ShapeStyle(fill_color="#1E293B", stroke_color="#0F172A", stroke_width=2.5),
    )
    eye_l = make_ellipse_path(-11, -114, 5, 6, ShapeStyle(fill_color="#0F172A", stroke_enabled=False))
    eye_r = make_ellipse_path(11, -114, 5, 6, ShapeStyle(fill_color="#0F172A", stroke_enabled=False))
    smile = make_named_shape_path(
        "semicircle", -10, -100, 20, 10,
        ShapeStyle(fill_color="#EF4444", stroke_color="#0F172A", stroke_width=2.0),
    )
    arm_l = make_named_shape_path("capsule", -68, -68, 44, 16, ShapeStyle(fill_color="#FDBA74", stroke_color="#0F172A", stroke_width=2.5))
    arm_r = make_named_shape_path("capsule", 24, -68, 52, 16, ShapeStyle(fill_color="#FDBA74", stroke_color="#0F172A", stroke_width=2.5))
    leg_l = make_named_shape_path("capsule", -24, 0, 18, 66, ShapeStyle(fill_color="#1E3A8A", stroke_color="#0F172A", stroke_width=2.5))
    leg_r = make_named_shape_path("capsule", 6, 0, 18, 66, ShapeStyle(fill_color="#1E3A8A", stroke_color="#0F172A", stroke_width=2.5))
    body_lyr.paths = [leg_l, leg_r, torso, arm_l, arm_r, head, hair, eye_l, eye_r, smile]

    # Bind limbs
    for p in arm_l.points:
        p.bone_weights = {"b_larm": 1.0}
    for p in arm_r.points:
        p.bone_weights = {"b_rarm": 1.0}
    for p in leg_l.points:
        p.bone_weights = {"b_lleg": 1.0}
    for p in leg_r.points:
        p.bone_weights = {"b_rleg": 1.0}
    for vp in (head, hair, eye_l, eye_r, smile):
        for p in vp.points:
            p.bone_weights = {"b_head": 1.0}
    for p in torso.points:
        p.bone_weights = {"b_root": 1.0}

    rig.children.append(body_lyr)

    # SwitchLayer for Sokha's talking mouth (Lip-Sync example)
    mouth_sw = SwitchLayer(name="Sokha Mouth (SwitchLayer)")
    m_closed = VectorLayer(name="Mouth_Smile")
    m_closed.paths = [make_named_shape_path("semicircle", -10, -100, 20, 9, ShapeStyle(fill_color="#EF4444", stroke_color="#0F172A", stroke_width=2.0))]
    m_open = VectorLayer(name="Mouth_Open")
    m_open.paths = [make_ellipse_path(0, -96, 9, 8, ShapeStyle(fill_color="#991B1B", stroke_color="#0F172A", stroke_width=2.0))]
    mouth_sw.children = [m_closed, m_open]
    for f in range(0, TOTAL_FRAMES, 12):
        mouth_sw.active_child_track.set_keyframe(f, "Mouth_Open" if (f // 12) % 2 == 0 else "Mouth_Smile", InterpolationType.STEP)
    rig.children.append(mouth_sw)

    # PatchLayer hiding Sokha's shoulder joint seam
    patch_lyr = PatchLayer(name="Shoulder Seam Patch", target_layer_id=body_lyr.id, patch_radius=18.0)
    patch_lyr.tracks["x"].default_value = 24.0
    patch_lyr.tracks["y"].default_value = -62.0
    rig.children.append(patch_lyr)

    # Animate gestures across all 10 chapters (every 60 frames)
    t_rarm = KeyframeTrack("b_rarm:angle", -25.0)
    t_head = KeyframeTrack("b_head:angle", 0.0)
    t_larm = KeyframeTrack("b_larm:angle", 145.0)
    for f in range(0, TOTAL_FRAMES, 60):
        wave = math.sin(f * 0.04) * 28.0
        t_rarm.set_keyframe(f, -25.0 + wave, InterpolationType.SMOOTH)
        t_head.set_keyframe(f, math.sin(f * 0.025) * 8.0, InterpolationType.SMOOTH)
        t_larm.set_keyframe(f, 145.0 - wave * 0.4, InterpolationType.SMOOTH)
    rig.bone_tracks["b_rarm:angle"] = t_rarm
    rig.bone_tracks["b_head:angle"] = t_head
    rig.bone_tracks["b_larm:angle"] = t_larm
    return rig


def _build_pikabot_rig() -> BoneLayer:
    """Build floating helper robot PikaBot with bobbing hover animation."""
    bot = BoneLayer(name="PikaBot (Helper)")
    bot.tracks["x"].default_value = 1070.0
    bot.tracks["y"].default_value = 430.0
    for f in range(0, TOTAL_FRAMES, 45):
        bot.tracks["y"].set_keyframe(f, 430.0 + math.sin(f * 0.06) * 18.0, InterpolationType.SMOOTH)

    v = VectorLayer(name="PikaBot Mesh")
    chassis = make_named_shape_path(
        "rounded_rect", -42, -45, 84, 72,
        ShapeStyle(fill_color="#38BDF8", stroke_color="#0F172A", stroke_width=3.0),
    )
    visor = make_named_shape_path(
        "capsule", -30, -32, 60, 26,
        ShapeStyle(fill_color="#0F172A", stroke_color="#BAE6FD", stroke_width=2.0),
    )
    eye1 = make_ellipse_path(-13, -19, 6, 6, ShapeStyle(fill_color="#22D3EE", stroke_enabled=False))
    eye2 = make_ellipse_path(13, -19, 6, 6, ShapeStyle(fill_color="#22D3EE", stroke_enabled=False))
    ant = make_named_shape_path("teardrop", -8, -74, 16, 26, ShapeStyle(fill_color="#FBBF24", stroke_color="#0F172A", stroke_width=2.0))
    v.paths = [ant, chassis, visor, eye1, eye2]
    bot.children.append(v)
    return bot


def _generate_badge_png(path: Path) -> None:
    """Generate a crisp 128x128 PNG studio badge for ImageLayer."""
    import struct
    import zlib

    w_i, h_i = 128, 128
    yy, xx = np.mgrid[0:h_i, 0:w_i]
    dist = np.sqrt((xx - 63.5) ** 2 + (yy - 63.5) ** 2)
    rgba = np.zeros((h_i, w_i, 4), dtype=np.uint8)
    inside = dist <= 56.0
    ring = (dist > 50.0) & (dist <= 56.0)
    rgba[inside] = [30, 41, 59, 235]
    rgba[ring] = [56, 189, 248, 255]
    # Inner play triangle
    tri = (xx >= 48) & (xx <= 88) & (np.abs(yy - 64) <= (88 - xx) * 0.58)
    rgba[tri] = [250, 204, 21, 255]

    raw = b"".join(b"\x00" + rgba[row].tobytes() for row in range(h_i))
    def _chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", w_i, h_i, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw, 6)) + _chunk(b"IEND", b"")
    path.write_bytes(png)


def _generate_bgm_wav(path: Path, duration_sec: float = 600.0, sr: int = 16000) -> None:
    """Generate a gentle 10-minute ambient/lo-fi chord progression WAV."""
    n = int(duration_sec * sr)
    t = np.linspace(0.0, duration_sec, n, endpoint=False, dtype=np.float32)
    # 4-chord ambient loop every 8 seconds: Cmaj7 -> Am7 -> Fmaj7 -> G6
    freqs = np.where((t % 8.0) < 2.0, 261.63,
            np.where((t % 8.0) < 4.0, 220.00,
            np.where((t % 8.0) < 6.0, 174.61, 196.00)))
    pad = 0.14 * np.sin(2.0 * np.pi * freqs * t) + 0.07 * np.sin(2.0 * np.pi * (freqs * 1.5) * t)
    pulse = 0.05 * np.sin(2.0 * np.pi * 2.0 * t)
    sig = np.clip((pad + pulse * 0.5) * 0.45, -0.8, 0.8)
    pcm = (sig * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _build_environment_scenes(doc: Document) -> None:
    """Add rich City, Countryside, Ocean, and Classroom backdrops across the 10-min timeline."""
    # Scene A: City Street (ទីក្រុង) - Ch 1 & 2 (0 - 2880)
    city = GroupLayer(name="Scene: City Street (ទីក្រុង)")
    _set_vis_window(city, 0, 2880, fade=15)
    city_v = VectorLayer(name="City Skyline & Road")
    sky_c = make_rectangle_path(0, 0, W, 520, ShapeStyle(fill_color="#0F172A", gradient_enabled=True, gradient_color2="#1E3A8A", gradient_angle=180.0, stroke_enabled=False))
    road_c = make_rectangle_path(0, 520, W, 200, ShapeStyle(fill_color="#1E293B", stroke_enabled=False))
    bldgs = [
        make_rectangle_path(40, 210, 110, 310, ShapeStyle(fill_color="#1E293B", stroke_color="#334155", stroke_width=2.0)),
        make_rectangle_path(170, 140, 130, 380, ShapeStyle(fill_color="#0F172A", stroke_color="#38BDF8", stroke_width=1.5)),
        make_rectangle_path(960, 170, 120, 350, ShapeStyle(fill_color="#1E293B", stroke_color="#334155", stroke_width=2.0)),
        make_rectangle_path(1100, 110, 140, 410, ShapeStyle(fill_color="#0F172A", stroke_color="#A78BFA", stroke_width=1.5)),
    ]
    dashes = [make_rectangle_path(80 + i * 180, 610, 90, 12, ShapeStyle(fill_color="#FACC15", stroke_enabled=False)) for i in range(7)]
    city_v.paths = [sky_c, road_c, *bldgs, *dashes]

    # Moving City Car
    car_v = VectorLayer(name="City Car (Motion)")
    car_body = make_named_shape_path("rounded_rect", -65, -24, 130, 38, ShapeStyle(fill_color="#EF4444", stroke_color="#0F172A", stroke_width=2.5))
    car_top = make_named_shape_path("trapezoid", -38, -48, 76, 26, ShapeStyle(fill_color="#BAE6FD", stroke_color="#0F172A", stroke_width=2.0))
    w1 = make_ellipse_path(-38, 16, 14, 14, ShapeStyle(fill_color="#0F172A", stroke_color="#94A3B8", stroke_width=3.0))
    w2 = make_ellipse_path(38, 16, 14, 14, ShapeStyle(fill_color="#0F172A", stroke_color="#94A3B8", stroke_width=3.0))
    car_v.paths = [car_top, car_body, w1, w2]
    car_v.tracks["y"].default_value = 565.0
    for f_c in range(0, 2881, 240):
        car_v.tracks["x"].set_keyframe(f_c, -120.0 if (f_c // 240) % 2 == 0 else 1400.0, InterpolationType.LINEAR)

    city.children = [city_v, car_v]
    doc.layers.append(city)

    # Scene B: Countryside / Village (ស្រុកស្រែ) - Ch 3 & 4 (2880 - 5760)
    rural = GroupLayer(name="Scene: Countryside (ស្រុកស្រែ)")
    _set_vis_window(rural, 2880, 5760, fade=15)
    rural_v = VectorLayer(name="Countryside Fields & Hills")
    sky_r = make_rectangle_path(0, 0, W, 520, ShapeStyle(fill_color="#0284C7", gradient_enabled=True, gradient_color2="#7DD3FC", gradient_angle=180.0, stroke_enabled=False))
    sun_r = make_ellipse_path(1060, 110, 48, 48, ShapeStyle(fill_color="#FDE047", stroke_enabled=False))
    hill_r = make_named_shape_path("arch", -80, 380, 720, 240, ShapeStyle(fill_color="#15803D", stroke_enabled=False))
    hill_r2 = make_named_shape_path("arch", 520, 360, 840, 260, ShapeStyle(fill_color="#166534", stroke_enabled=False))
    field_r = make_rectangle_path(0, 520, W, 200, ShapeStyle(fill_color="#22C55E", stroke_enabled=False))
    hut_body = make_rectangle_path(120, 410, 110, 85, ShapeStyle(fill_color="#B45309", stroke_color="#451A03", stroke_width=2.0))
    hut_roof = make_triangle_path(95, 345, 160, 70, ShapeStyle(fill_color="#92400E", stroke_color="#451A03", stroke_width=2.0))
    rural_v.paths = [sky_r, sun_r, hill_r, hill_r2, field_r, hut_body, hut_roof]

    clouds_v = VectorLayer(name="Drifting Clouds (Motion)")
    clouds_v.paths = [
        make_named_shape_path("capsule", -80, -20, 140, 44, ShapeStyle(fill_color="#FFFFFF", opacity=0.85, stroke_enabled=False)),
        make_named_shape_path("capsule", -20, -40, 90, 44, ShapeStyle(fill_color="#FFFFFF", opacity=0.85, stroke_enabled=False)),
    ]
    clouds_v.tracks["y"].default_value = 115.0
    clouds_v.tracks["x"].set_keyframe(2880, -150.0, InterpolationType.LINEAR)
    clouds_v.tracks["x"].set_keyframe(5760, 1420.0, InterpolationType.LINEAR)
    rural.children = [rural_v, clouds_v]
    doc.layers.append(rural)

    # Scene C: Ocean / Sea (សមុទ្រ) - Ch 5 & 6 (5760 - 8640)
    ocean = GroupLayer(name="Scene: Ocean & Beach (សមុទ្រ)")
    _set_vis_window(ocean, 5760, 8640, fade=15)
    ocean_v = VectorLayer(name="Ocean Waves & Beach")
    sky_o = make_rectangle_path(0, 0, W, 440, ShapeStyle(fill_color="#F97316", gradient_enabled=True, gradient_color2="#FDE047", gradient_angle=180.0, stroke_enabled=False))
    sea_o = make_rectangle_path(0, 440, W, 160, ShapeStyle(fill_color="#0284C7", stroke_enabled=False))
    sand_o = make_rectangle_path(0, 580, W, 140, ShapeStyle(fill_color="#FDE68A", stroke_enabled=False))
    ocean_v.paths = [sky_o, sea_o, sand_o]

    boat_v = VectorLayer(name="Sailing Boat (Motion)")
    boat_hull = make_named_shape_path("trapezoid", -65, 0, 130, 36, ShapeStyle(fill_color="#78350F", stroke_enabled=False))
    boat_sail = make_triangle_path(-30, -90, 70, 90, ShapeStyle(fill_color="#FFFFFF", stroke_color="#CBD5E1", stroke_width=2.0))
    boat_v.paths = [boat_hull, boat_sail]
    boat_v.tracks["x"].set_keyframe(5760, 1250.0, InterpolationType.LINEAR)
    boat_v.tracks["x"].set_keyframe(8640, 120.0, InterpolationType.LINEAR)
    for f_b in range(5760, 8641, 36):
        boat_v.tracks["y"].set_keyframe(f_b, 435.0 + math.sin(f_b * 0.08) * 9.0, InterpolationType.SMOOTH)
        boat_v.tracks["rotation"].set_keyframe(f_b, math.sin(f_b * 0.08) * 4.5, InterpolationType.SMOOTH)
    ocean.children = [ocean_v, boat_v]
    doc.layers.append(ocean)

    # Scene D: Classroom (ក្នុងថ្នាក់រៀន) - Ch 7 & 8 (8640 - 11520)
    cls_grp = GroupLayer(name="Scene: Classroom (ក្នុងថ្នាក់រៀន)")
    _set_vis_window(cls_grp, 8640, 11520, fade=15)
    cls_v = VectorLayer(name="Classroom Walls & Blackboard")
    wall_c = make_rectangle_path(0, 0, W, 520, ShapeStyle(fill_color="#FEF3C7", stroke_enabled=False))
    floor_c = make_rectangle_path(0, 520, W, 200, ShapeStyle(fill_color="#92400E", stroke_enabled=False))
    board_c = make_named_shape_path("rounded_rect", 310, 120, 660, 390, ShapeStyle(fill_color="#14532D", stroke_color="#78350F", stroke_width=8.0))
    win_c = make_rectangle_path(60, 110, 140, 170, ShapeStyle(fill_color="#BAE6FD", stroke_color="#78350F", stroke_width=5.0))
    clock_face = make_ellipse_path(1120, 145, 38, 38, ShapeStyle(fill_color="#FFFFFF", stroke_color="#334155", stroke_width=4.0))
    cls_v.paths = [wall_c, floor_c, win_c, board_c, clock_face]
    clock_hand = VectorLayer(name="Classroom Clock Hand (Motion)")
    clock_hand.paths = [make_rectangle_path(-2, -28, 4, 28, ShapeStyle(fill_color="#EF4444", stroke_enabled=False))]
    clock_hand.tracks["x"].default_value = 1120.0
    clock_hand.tracks["y"].default_value = 145.0
    clock_hand.tracks["rotation"].set_keyframe(8640, 0.0, InterpolationType.LINEAR)
    clock_hand.tracks["rotation"].set_keyframe(11520, 720.0, InterpolationType.LINEAR)
    cls_grp.children = [cls_v, clock_hand]
    doc.layers.append(cls_grp)


def _build_environment_scenes(doc: Document) -> None:
    """Add rich City, Countryside, Ocean, and Classroom backdrops across the 10-min timeline."""
    # Scene A: City Street (ទីក្រុង) - Ch 1 & 2 (0 - 2880)
    city = GroupLayer(name="Scene: City Street (ទីក្រុង)")
    _set_vis_window(city, 0, 2880, fade=15)
    city_v = VectorLayer(name="City Skyline & Road")
    sky_c = make_rectangle_path(0, 0, W, 520, ShapeStyle(fill_color="#0F172A", gradient_enabled=True, gradient_color2="#1E3A8A", gradient_angle=180.0, stroke_enabled=False))
    road_c = make_rectangle_path(0, 520, W, 200, ShapeStyle(fill_color="#1E293B", stroke_enabled=False))
    bldgs = [
        make_rectangle_path(40, 210, 110, 310, ShapeStyle(fill_color="#1E293B", stroke_color="#334155", stroke_width=2.0)),
        make_rectangle_path(170, 140, 130, 380, ShapeStyle(fill_color="#0F172A", stroke_color="#38BDF8", stroke_width=1.5)),
        make_rectangle_path(960, 170, 120, 350, ShapeStyle(fill_color="#1E293B", stroke_color="#334155", stroke_width=2.0)),
        make_rectangle_path(1100, 110, 140, 410, ShapeStyle(fill_color="#0F172A", stroke_color="#A78BFA", stroke_width=1.5)),
    ]
    dashes = [make_rectangle_path(80 + i * 180, 610, 90, 12, ShapeStyle(fill_color="#FACC15", stroke_enabled=False)) for i in range(7)]
    city_v.paths = [sky_c, road_c, *bldgs, *dashes]

    # Moving City Car
    car_v = VectorLayer(name="City Car (Motion)")
    car_body = make_named_shape_path("rounded_rect", -65, -24, 130, 38, ShapeStyle(fill_color="#EF4444", stroke_color="#0F172A", stroke_width=2.5))
    car_top = make_named_shape_path("trapezoid", -38, -48, 76, 26, ShapeStyle(fill_color="#BAE6FD", stroke_color="#0F172A", stroke_width=2.0))
    w1 = make_ellipse_path(-38, 16, 14, 14, ShapeStyle(fill_color="#0F172A", stroke_color="#94A3B8", stroke_width=3.0))
    w2 = make_ellipse_path(38, 16, 14, 14, ShapeStyle(fill_color="#0F172A", stroke_color="#94A3B8", stroke_width=3.0))
    car_v.paths = [car_top, car_body, w1, w2]
    car_v.tracks["y"].default_value = 565.0
    for f_c in range(0, 2881, 240):
        car_v.tracks["x"].set_keyframe(f_c, -120.0 if (f_c // 240) % 2 == 0 else 1400.0, InterpolationType.LINEAR)

    city.children = [city_v, car_v]
    doc.layers.append(city)

    # Scene B: Countryside / Village (ស្រុកស្រែ) - Ch 3 & 4 (2880 - 5760)
    rural = GroupLayer(name="Scene: Countryside (ស្រុកស្រែ)")
    _set_vis_window(rural, 2880, 5760, fade=15)
    rural_v = VectorLayer(name="Countryside Fields & Hills")
    sky_r = make_rectangle_path(0, 0, W, 520, ShapeStyle(fill_color="#0284C7", gradient_enabled=True, gradient_color2="#7DD3FC", gradient_angle=180.0, stroke_enabled=False))
    sun_r = make_ellipse_path(1060, 110, 48, 48, ShapeStyle(fill_color="#FDE047", stroke_enabled=False))
    hill_r = make_named_shape_path("arch", -80, 380, 720, 240, ShapeStyle(fill_color="#15803D", stroke_enabled=False))
    hill_r2 = make_named_shape_path("arch", 520, 360, 840, 260, ShapeStyle(fill_color="#166534", stroke_enabled=False))
    field_r = make_rectangle_path(0, 520, W, 200, ShapeStyle(fill_color="#22C55E", stroke_enabled=False))
    hut_body = make_rectangle_path(120, 410, 110, 85, ShapeStyle(fill_color="#B45309", stroke_color="#451A03", stroke_width=2.0))
    hut_roof = make_triangle_path(95, 345, 160, 70, ShapeStyle(fill_color="#92400E", stroke_color="#451A03", stroke_width=2.0))
    rural_v.paths = [sky_r, sun_r, hill_r, hill_r2, field_r, hut_body, hut_roof]

    clouds_v = VectorLayer(name="Drifting Clouds (Motion)")
    clouds_v.paths = [
        make_named_shape_path("capsule", -80, -20, 140, 44, ShapeStyle(fill_color="#FFFFFF", opacity=0.85, stroke_enabled=False)),
        make_named_shape_path("capsule", -20, -40, 90, 44, ShapeStyle(fill_color="#FFFFFF", opacity=0.85, stroke_enabled=False)),
    ]
    clouds_v.tracks["y"].default_value = 115.0
    clouds_v.tracks["x"].set_keyframe(2880, -150.0, InterpolationType.LINEAR)
    clouds_v.tracks["x"].set_keyframe(5760, 1420.0, InterpolationType.LINEAR)
    rural.children = [rural_v, clouds_v]
    doc.layers.append(rural)

    # Scene C: Ocean / Sea (សមុទ្រ) - Ch 5 & 6 (5760 - 8640)
    ocean = GroupLayer(name="Scene: Ocean & Beach (សមុទ្រ)")
    _set_vis_window(ocean, 5760, 8640, fade=15)
    ocean_v = VectorLayer(name="Ocean Waves & Beach")
    sky_o = make_rectangle_path(0, 0, W, 440, ShapeStyle(fill_color="#F97316", gradient_enabled=True, gradient_color2="#FDE047", gradient_angle=180.0, stroke_enabled=False))
    sea_o = make_rectangle_path(0, 440, W, 160, ShapeStyle(fill_color="#0284C7", stroke_enabled=False))
    sand_o = make_rectangle_path(0, 580, W, 140, ShapeStyle(fill_color="#FDE68A", stroke_enabled=False))
    ocean_v.paths = [sky_o, sea_o, sand_o]

    boat_v = VectorLayer(name="Sailing Boat (Motion)")
    boat_hull = make_named_shape_path("trapezoid", -65, 0, 130, 36, ShapeStyle(fill_color="#78350F", stroke_enabled=False))
    boat_sail = make_triangle_path(-30, -90, 70, 90, ShapeStyle(fill_color="#FFFFFF", stroke_color="#CBD5E1", stroke_width=2.0))
    boat_v.paths = [boat_hull, boat_sail]
    boat_v.tracks["x"].set_keyframe(5760, 1250.0, InterpolationType.LINEAR)
    boat_v.tracks["x"].set_keyframe(8640, 120.0, InterpolationType.LINEAR)
    for f_b in range(5760, 8641, 36):
        boat_v.tracks["y"].set_keyframe(f_b, 435.0 + math.sin(f_b * 0.08) * 9.0, InterpolationType.SMOOTH)
        boat_v.tracks["rotation"].set_keyframe(f_b, math.sin(f_b * 0.08) * 4.5, InterpolationType.SMOOTH)
    ocean.children = [ocean_v, boat_v]
    doc.layers.append(ocean)

    # Scene D: Classroom (ក្នុងថ្នាក់រៀន) - Ch 7 & 8 (8640 - 11520)
    cls_grp = GroupLayer(name="Scene: Classroom (ក្នុងថ្នាក់រៀន)")
    _set_vis_window(cls_grp, 8640, 11520, fade=15)
    cls_v = VectorLayer(name="Classroom Walls & Blackboard")
    wall_c = make_rectangle_path(0, 0, W, 520, ShapeStyle(fill_color="#FEF3C7", stroke_enabled=False))
    floor_c = make_rectangle_path(0, 520, W, 200, ShapeStyle(fill_color="#92400E", stroke_enabled=False))
    board_c = make_named_shape_path("rounded_rect", 310, 120, 660, 390, ShapeStyle(fill_color="#14532D", stroke_color="#78350F", stroke_width=8.0))
    win_c = make_rectangle_path(60, 110, 140, 170, ShapeStyle(fill_color="#BAE6FD", stroke_color="#78350F", stroke_width=5.0))
    clock_face = make_ellipse_path(1120, 145, 38, 38, ShapeStyle(fill_color="#FFFFFF", stroke_color="#334155", stroke_width=4.0))
    cls_v.paths = [wall_c, floor_c, win_c, board_c, clock_face]
    clock_hand = VectorLayer(name="Classroom Clock Hand (Motion)")
    clock_hand.paths = [make_rectangle_path(-2, -28, 4, 28, ShapeStyle(fill_color="#EF4444", stroke_enabled=False))]
    clock_hand.tracks["x"].default_value = 1120.0
    clock_hand.tracks["y"].default_value = 145.0
    clock_hand.tracks["rotation"].set_keyframe(8640, 0.0, InterpolationType.LINEAR)
    clock_hand.tracks["rotation"].set_keyframe(11520, 720.0, InterpolationType.LINEAR)
    cls_grp.children = [cls_v, clock_hand]
    doc.layers.append(cls_grp)


def build_project() -> Document:
    doc = Document(
        name="10-Min Motion & Cartoon Studio Guide",
        width=W,
        height=H,
        fps=FPS,
        total_frames=TOTAL_FRAMES,
        background_color="#0B1120",
    )

    # 1. Background gradient / studio grid
    bg = VectorLayer(name="Studio Backdrop")
    bg_rect = make_rectangle_path(0, 0, W, H, ShapeStyle(
        fill_color="#0F172A",
        gradient_enabled=True,
        gradient_color2="#1E1B4B",
        gradient_angle=135.0,
        stroke_enabled=False,
    ))
    floor_rect = make_rectangle_path(0, 520, W, 200, ShapeStyle(fill_color="#1E293B", stroke_enabled=False))
    bg.paths = [bg_rect, floor_rect]
    doc.layers.append(bg)
    _build_environment_scenes(doc)

    # 2. Sleek Translucent HUD Backdrop + Progress Track (keeps scenes clean & visible!)
    board = VectorLayer(name="Clean Pro HUD Card")
    board_card = make_named_shape_path(
        "rounded_rect", 350, 165, 580, 310,
        ShapeStyle(fill_color="#0F172A", opacity=0.45, stroke_color="#38BDF8", stroke_width=1.5),
    )
    prog_bg = make_named_shape_path(
        "capsule", 340, 668, 600, 8,
        ShapeStyle(fill_color="#1E293B", opacity=0.75, stroke_enabled=False),
    )
    board.paths = [board_card, prog_bg]
    doc.layers.append(board)

    prog_bar = VectorLayer(name="Timeline Progress Bar")
    prog_fill = make_named_shape_path(
        "capsule", 0, -4, 600, 8,
        ShapeStyle(fill_color="#38BDF8", stroke_enabled=False),
    )
    prog_bar.paths = [prog_fill]
    prog_bar.tracks["x"].default_value = 340.0
    prog_bar.tracks["y"].default_value = 672.0
    prog_bar.tracks["scale_x"].set_keyframe(0, 0.02, InterpolationType.LINEAR)
    prog_bar.tracks["scale_x"].set_keyframe(TOTAL_FRAMES - 1, 1.0, InterpolationType.LINEAR)
    doc.layers.append(prog_bar)

    # 3. Ten 1-minute chapters (1440 frames each = 10 minutes total)
    chapters = [
        (
            "Ch 01: Studio Intro & Workspace",
            "Welcome to 2D Cartoon Animation Studio!",
            "Explore Tools, Layers, Style & Timeline Panels",
            "rounded_rect", "#38BDF8", "ink",
            "Sokha: Let's build cartoons & motion graphics!",
        ),
        (
            "Ch 02: Draw, Pen & Bezier Eraser",
            "Draw Tools: Pen, Brush & Bezier Eraser",
            "Carve shapes smoothly like biting a cake with minimal points",
            "crescent", "#F472B6", "pointed_nib",
            "PikaBot: Eraser now uses Cubic Bezier math!",
        ),
        (
            "Ch 03: 25+ Vector Shapes & Builder",
            "More Shapes: Hearts, Shields, Clovers & Stars",
            "Combine or cut shapes in seconds with Shape Builder",
            "heart", "#FB7185", "ink",
            "Sokha: Pick any geometric or organic shape!",
        ),
        (
            "Ch 04: 45 Brushes & Fill Brush",
            "45 Procedural Brushes + Fill Brush",
            "Apply Pencil, Sumi-e, Watercolor & Spray to Stroke OR Fill",
            "wave_badge", "#A78BFA", "pencil_shader",
            "PikaBot: Even Fill supports textured Brushes!",
        ),
        (
            "Ch 05: Bone Rigging & Bind Points",
            "Bone Rigging, IK & Bind Points (I)",
            "Attach vector points to bones with zero position jump",
            "chevron", "#34D399", "ink",
            "Sokha: Select a Vector Layer at Frame 0 to Bind Points!",
        ),
        (
            "Ch 06: Puppet Warp & Mesh Pins",
            "Puppet Warp: Smooth Mesh Bending",
            "Drop pins on artwork and deform characters organically",
            "leaf", "#4ADE80", "sumi_e",
            "PikaBot: Great for tails, hair & cloth motion!",
        ),
        (
            "Ch 07: Layer Settings & Boiling Noise",
            "Layer Settings: Shadows, Masking & Noise",
            "Animated Noise boils lines in place just like Moho Pro",
            "burst", "#FBBF24", "erodible_sketch",
            "Sokha: Double-click any layer to open all settings!",
        ),
        (
            "Ch 08: 3D Stage & Camera Motion",
            "3D Orbit Camera & Extruded Shapes",
            "Pan, zoom, and rotate layers in 3D space",
            "shield", "#60A5FA", "flat_angle",
            "PikaBot: Combine 2D rigs with 3D camera depth!",
        ),
        (
            "Ch 09: Particles, Wind & Lip-Sync",
            "Particles, Wind Field & Audio Lip-Sync",
            "Simulate sparks, swaying grass & auto mouth shapes",
            "teardrop", "#22D3EE", "ink_spray",
            "Sokha: Sync dialogue audio to mouth switches fast!",
        ),
        (
            "Ch 10: Finale & Export Video",
            "Export Your 10-Minute Story to MP4!",
            "Everything combined: Motion Graphics + Cartoon Animation",
            "clover", "#F59E0B", "neon",
            "Sokha & PikaBot: Ready to animate your own story!",
        ),
    ]

    for idx, (ch_tag, title, sub, shape_kind, col_hex, brush_id, dialogue) in enumerate(chapters):
        f_in = idx * 1440
        f_out = (idx + 1) * 1440

        grp = GroupLayer(name=ch_tag)
        _set_vis_window(grp, f_in, f_out, fade=12)

        t_badge = _make_text(f"Badge_{idx}", f"CHAPTER {idx + 1}/10  •  {idx}:00 - {idx + 1}:00", 640, 82, 20, "#38BDF8", bold=True)
        t_title = _make_text(f"Title_{idx}", title, 640, 122, 30, "#F8FAFC", bold=True)
        t_sub = _make_text(f"Sub_{idx}", sub, 640, 526, 20, "#CBD5E1", bold=False)
        t_talk = _make_text(f"Talk_{idx}", dialogue, 640, 610, 22, "#FDE047", bold=True)

        demo_v = VectorLayer(name=f"DemoShape_{idx}")
        demo_shape = make_named_shape_path(
            shape_kind, -95, -95, 190, 190,
            ShapeStyle(
                fill_color=col_hex,
                stroke_color="#F8FAFC",
                stroke_width=5.0,
                brush_preset=brush_id,
                fill_brush_preset="pencil_shader" if idx == 3 else "none",
            ),
        )
        demo_v.paths = [demo_shape]
        demo_v.tracks["x"].default_value = 640.0
        demo_v.tracks["y"].default_value = 322.0
        # Gentle animated float & scale pulse during the chapter
        demo_v.tracks["scale_x"].set_keyframe(f_in, 0.4, InterpolationType.EASE_OUT)
        demo_v.tracks["scale_x"].set_keyframe(f_in + 24, 1.05, InterpolationType.SMOOTH)
        demo_v.tracks["scale_y"].set_keyframe(f_in, 0.4, InterpolationType.EASE_OUT)
        demo_v.tracks["scale_y"].set_keyframe(f_in + 24, 1.05, InterpolationType.SMOOTH)
        demo_v.tracks["rotation"].set_keyframe(f_in, -8.0, InterpolationType.SMOOTH)
        demo_v.tracks["rotation"].set_keyframe(f_out - 24, 8.0, InterpolationType.SMOOTH)

        # Chapter 7: enable Moho-style Animated Boiling Noise on demo shape
        if idx == 6:
            demo_v.wavy_noise = True
            demo_v.noisy_fills = True
            demo_v.noise_animated = True
            demo_v.noise_offset = 6.0
            demo_v.noise_scale = 38.0

        # Chapter 8: add a true 3D Mesh3DLayer rotating inside the stage card
        if idx == 7:
            _lbl3d, verts3d, faces3d, fcols3d, col3d = create_primitive_mesh3d_data("house", scale_px=68.0)
            m3d = Mesh3DLayer(
                name="3D Stage House (Mesh3DLayer)",
                vertices=verts3d,
                faces=faces3d,
                face_color=col3d,
                face_colors=fcols3d,
            )
            m3d.tracks["x"].default_value = 780.0
            m3d.tracks["y"].default_value = 325.0
            m3d.tracks["rotation"].set_keyframe(f_in, 0.0, InterpolationType.LINEAR)
            m3d.tracks["rotation"].set_keyframe(f_out, 360.0, InterpolationType.LINEAR)
            grp.children = [t_badge, t_title, demo_v, m3d, t_sub, t_talk]
        else:
            grp.children = [t_badge, t_title, demo_v, t_sub, t_talk]
        doc.layers.append(grp)

    # 3b. Synthesize Gemini AI Voices for all 10 chapters (Sokha='Puck', PikaBot='Aoede')
    import os
    voices_dir = OUT_DIR / "voices"
    voices_dir.mkdir(exist_ok=True)
    gemini_tts = GeminiTTSModel()
    has_gemini_key = bool(gemini_tts.api_key or os.environ.get("GEMINI_API_KEY", ""))
    if not has_gemini_key:
        try:
            from config import GEMINI_API_KEY
            has_gemini_key = bool(GEMINI_API_KEY)
        except Exception:
            has_gemini_key = False
    for idx, (_ch_tag, title, sub, _sk, _col, _bid, dialogue) in enumerate(chapters):
        v_path = voices_dir / f"ch_{idx + 1:02d}.mp3"
        is_bot = dialogue.startswith("PikaBot:")
        voice_id = "Aoede" if is_bot else "Puck"
        spoken_text = f"{title}. {sub}. {dialogue.split(':', 1)[-1].strip()}"
        if not v_path.exists() and has_gemini_key:
            gemini_tts.generate_speech(
                text=spoken_text,
                output_path=str(v_path),
                voice_name=voice_id,
                persona="Friendly cartoon animator" if not is_bot else "Cheerful robot assistant",
                emotion="cheerful",
            )
        if v_path.exists():
            doc.audio_tracks.append(
                AudioTrack(
                    id=f"gemini_ch_{idx + 1}",
                    name=f"Gemini Voice ({voice_id}) — Ch {idx + 1}",
                    file_path=str(v_path),
                    start_frame=idx * 1440 + 18,
                    volume=1.0,
                )
            )
    if not has_gemini_key:
        print("Note: GEMINI_API_KEY not set — skipped live Gemini TTS synthesis (re-run with GEMINI_API_KEY to generate MP3 voices).")

    # 3b. Synthesize Gemini AI Voices for all 10 chapters (Sokha='Puck', PikaBot='Aoede')
    voices_dir = OUT_DIR / "voices"
    voices_dir.mkdir(exist_ok=True)
    gemini_tts = GeminiTTSModel()
    for idx, (_ch_tag, title, sub, _sk, _col, _bid, dialogue) in enumerate(chapters):
        v_path = voices_dir / f"ch_{idx + 1:02d}.mp3"
        is_bot = dialogue.startswith("PikaBot:")
        voice_id = "Aoede" if is_bot else "Puck"
        spoken_text = f"{title}. {sub}. {dialogue.split(':', 1)[-1].strip()}"
        if not v_path.exists() and has_gemini_key:
            gemini_tts.generate_speech(
                text=spoken_text,
                output_path=str(v_path),
                voice_name=voice_id,
                persona="Friendly cartoon animator" if not is_bot else "Cheerful robot assistant",
                emotion="cheerful",
            )
        if v_path.exists():
            doc.audio_tracks.append(
                AudioTrack(
                    id=f"gemini_ch_{idx + 1}",
                    name=f"Gemini Voice ({voice_id}) — Ch {idx + 1}",
                    file_path=str(v_path),
                    start_frame=idx * 1440 + 18,
                    volume=1.0,
                )
            )
    if not has_gemini_key:
        print("Note: GEMINI_API_KEY not set — skipped live Gemini TTS synthesis (re-run with GEMINI_API_KEY to generate MP3 voices).")

    # 4. Characters (visible throughout the 10-minute show) + ReferenceLayer
    sokha = _build_sokha_rig()
    pikabot = _build_pikabot_rig()
    doc.layers.append(sokha)
    doc.layers.append(pikabot)

    bot_ref = ReferenceLayer(name="PikaBot Reflection (ReferenceLayer)", source_layer_id=pikabot.id)
    bot_ref.tracks["x"].default_value = 1070.0
    bot_ref.tracks["y"].default_value = 575.0
    bot_ref.tracks["scale_y"].default_value = -0.35
    bot_ref.tracks["opacity"].default_value = 0.25
    doc.layers.append(bot_ref)

    # 4b. ImageLayer (Studio Play Badge PNG)
    badge_png = OUT_DIR / "studio_badge.png"
    _generate_badge_png(badge_png)
    img_lyr = ImageLayer(name="Studio Logo (ImageLayer)", image_path=str(badge_png), width=76.0, height=76.0)
    img_lyr.tracks["x"].default_value = 64.0
    img_lyr.tracks["y"].default_value = 58.0
    doc.layers.append(img_lyr)

    # 4c. AudioVisualizerLayer + WindLayer (Chapter 9) + LightLayer (Chapter 8)
    vis_lyr = AudioVisualizerLayer(
        name="Audio Spectrum (AudioVisualizerLayer)",
        vis_style="bars",
        bar_count=32,
        bar_height=70.0,
        color="#38BDF8",
        color2="#A78BFA",
        audio_track_id="bgm_10min",
    )
    vis_lyr.tracks["x"].default_value = 640.0
    vis_lyr.tracks["y"].default_value = 445.0
    _set_vis_window(vis_lyr, 11520, 12960, fade=12)
    doc.layers.append(vis_lyr)

    wind_lyr = WindLayer(name="Wind Field (WindLayer)", wind_angle=15.0, wind_strength=70.0, wind_pattern="wave_curve", show_wind_fx=True)
    wind_lyr.tracks["x"].default_value = 640.0
    wind_lyr.tracks["y"].default_value = 320.0
    _set_vis_window(wind_lyr, 11520, 12960, fade=12)
    doc.layers.append(wind_lyr)

    light_lyr = LightLayer(name="Stage Spotlight (LightLayer)", light_style="spotlight", light_x=640.0, light_y=320.0, ambient_darkness=0.25, radius=360.0)
    _set_vis_window(light_lyr, 10080, 11520, fade=15)
    doc.layers.append(light_lyr)

    # 4d. FilterLayer + SubtitleLayer (Non-destructive post & CC)
    flt_lyr = FilterLayer(name="Pro Color Grade (FilterLayer)")
    doc.layers.append(flt_lyr)

    sub_lyr = SubtitleLayer(name="Studio Subtitles (SubtitleLayer)")
    sub_lyr.tracks["x"].default_value = 160.0
    sub_lyr.tracks["y"].default_value = 630.0
    doc.layers.append(sub_lyr)

    # 4e. Multi-shot Cinematic Camera (Wide -> Close-Up -> Pan -> Tilt -> Pullback across all 10 min)
    cam_x = doc.camera_tracks.get("x")
    cam_y = doc.camera_tracks.get("y")
    cam_zoom = doc.camera_tracks.get("zoom")
    cam_rot = doc.camera_tracks.get("rotation")
    if cam_x and cam_y and cam_zoom and cam_rot:
        shots = [
            (0, 0.0, 0.0, 1.0, 0.0),          # Wide establishing (City)
            (720, -140.0, -35.0, 1.18, -1.5), # Pan left close-up on Sokha
            (1440, 120.0, -20.0, 1.12, 1.5),  # Pan right to PikaBot
            (2880, 0.0, 0.0, 1.0, 0.0),       # Wide Countryside
            (4320, 0.0, -25.0, 1.15, 0.0),    # Push-in on Stage Card
            (5760, 80.0, 10.0, 1.04, 0.0),    # Ocean wide pan
            (7200, -90.0, -15.0, 1.16, -1.0), # Ocean close-up
            (8640, 0.0, 0.0, 1.0, 0.0),       # Classroom wide
            (10080, 0.0, -20.0, 1.20, 2.0),   # 3D Stage push-in + slight tilt
            (11520, 0.0, 0.0, 1.05, 0.0),     # Wind & Audio Visualizer
            (12960, 0.0, -10.0, 0.94, 0.0),   # Finale wide pullback
            (14399, 0.0, 0.0, 1.0, 0.0),
        ]
        for f_s, cx_s, cy_s, cz_s, cr_s in shots:
            cam_x.set_keyframe(f_s, cx_s, InterpolationType.SMOOTH)
            cam_y.set_keyframe(f_s, cy_s, InterpolationType.SMOOTH)
            cam_zoom.set_keyframe(f_s, cz_s, InterpolationType.SMOOTH)
            cam_rot.set_keyframe(f_s, cr_s, InterpolationType.SMOOTH)

    # 5. Subtle Celebration Particles in Finale (Chapter 10)
    pt_lyr = ParticleLayer(name="Finale Fireworks", particle_count=45, velocity=95.0, spread=360.0)
    pt_lyr.tracks["x"].default_value = 640.0
    pt_lyr.tracks["y"].default_value = 260.0
    _set_vis_window(pt_lyr, 12960, 14400, fade=15)
    doc.layers.append(pt_lyr)

    # 6. Ambient 10-minute BGM
    _generate_bgm_wav(OUT_BGM, duration_sec=600.0)
    doc.audio_tracks.append(
        AudioTrack(
            id="bgm_10min",
            name="10-Min Studio BGM",
            file_path=str(OUT_BGM),
            start_frame=0,
            volume=0.55,
        )
    )

    save_project(doc, OUT_ANIM)
    return doc


if __name__ == "__main__":
    document = build_project()
    print(f"Built 10-min project: {OUT_ANIM} ({document.total_frames} frames @ {document.fps}fps = {document.total_frames / document.fps / 60:.1f} min)")
