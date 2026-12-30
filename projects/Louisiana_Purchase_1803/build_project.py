from __future__ import annotations

import os
from collections import deque
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtWidgets import QApplication

from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone
from src.core.model.document import Document
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import BoneLayer, ImageLayer
from src.core.model.types import InterpolationType
from src.core.serialization.project_io import save_project
from src.engine.renderer import render_to_qimage

ROOT = Path(__file__).resolve().parent
PARTS_DIR = ROOT / "assets" / "parts"
PARTS_DIR.mkdir(parents=True, exist_ok=True)

BRAIN_DIR = Path(r"C:\Users\LYHENG\.gemini\antigravity\brain\6f8e4ee4-95d6-433d-a15b-51ffe16a54a0")
NAPOLEON_RAW = BRAIN_DIR / "napoleon_parts_1795839035515.jpg"
DIPLOMAT_RAW = BRAIN_DIR / "diplomat_parts_v3_1795839090147.jpg"
BG_RAW = BRAIN_DIR / "bg_paris_map_1795839042852.jpg"
PROPS_RAW = BRAIN_DIR / "props_sheet_1795839041581.jpg"


def _remove_white_bg_flood(img: Image.Image, thresh: int = 247) -> Image.Image:
    """Flood-fill near-white background from cell borders -> transparent RGBA (keeps interior whites)."""
    rgba = img.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()
    visited = bytearray(w * h)
    q: deque[tuple[int, int]] = deque()

    def _is_bg(r: int, g: int, b: int) -> bool:
        return r >= thresh and g >= thresh and b >= thresh

    for x in range(w):
        for y in (0, h - 1):
            r, g, b, _a = px[x, y]
            if _is_bg(r, g, b):
                visited[y * w + x] = 1
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            idx = y * w + x
            if not visited[idx]:
                r, g, b, _a = px[x, y]
                if _is_bg(r, g, b):
                    visited[idx] = 1
                    q.append((x, y))

    while q:
        cx, cy = q.popleft()
        px[cx, cy] = (255, 255, 255, 0)
        for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
            if 0 <= nx < w and 0 <= ny < h:
                idx = ny * w + nx
                if not visited[idx]:
                    r, g, b, _a = px[nx, ny]
                    if _is_bg(r, g, b):
                        visited[idx] = 1
                        q.append((nx, ny))

    bbox = rgba.getbbox()
    return rgba.crop(bbox) if bbox else rgba


def _slice_grid(path: Path, cols: int, rows: int, names: list[str], flip_x: bool = False) -> dict[str, Path]:
    src = Image.open(path).convert("RGBA")
    w, h = src.size
    cw, ch = w // cols, h // rows
    out: dict[str, Path] = {}
    idx = 0
    for r in range(rows):
        for c in range(cols):
            if idx >= len(names):
                break
            cell = src.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch))
            clean = _remove_white_bg_flood(cell)
            if flip_x:
                clean = clean.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            out_path = PARTS_DIR / f"{names[idx]}.png"
            clean.save(out_path)
            out[names[idx]] = out_path
            idx += 1
    return out


def _make_part_layer(
    name: str,
    img_path: Path,
    bone_id: str,
    target_w: float,
    rot_deg: float,
    local_x: float,
    local_y: float,
) -> ImageLayer:
    with Image.open(img_path) as im:
        iw, ih = im.size
    scale = target_w / max(1.0, float(iw))
    th = ih * scale
    lyr = ImageLayer(
        name=name,
        image_path=str(img_path),
        width=target_w,
        height=th,
        bound_bone_id=bone_id,
    )
    lyr.tracks["rotation"].default_value = rot_deg
    lyr.tracks["x"].default_value = local_x
    lyr.tracks["y"].default_value = local_y
    return lyr


def _part_height(img_path: Path, target_w: float) -> float:
    with Image.open(img_path) as im:
        iw, ih = im.size
    return ih * (target_w / max(1.0, float(iw)))


def _build_rig_character(
    name: str,
    parts: dict[str, Path],
    prefix: str,
    base_x: float,
    base_y: float,
    facing: int,
) -> BoneLayer:
    bl = BoneLayer(name=name)
    bl.tracks["x"].default_value = base_x
    bl.tracks["y"].default_value = base_y

    hip = Bone(name="Hip", position=Vec2(0.0, 0.0), angle=-90.0, length=35.0, strength=60.0)
    torso = Bone(name="Torso", parent_id=hip.id, position=Vec2(35.0, 0.0), angle=0.0, length=130.0, strength=120.0)
    head = Bone(name="Head", parent_id=torso.id, position=Vec2(115.0, 0.0), angle=0.0, length=100.0, strength=95.0)
    arm_l = Bone(name="Arm_L", parent_id=torso.id, position=Vec2(92.0, -58.0 * facing), angle=175.0, length=120.0, strength=80.0)
    arm_r = Bone(name="Arm_R", parent_id=torso.id, position=Vec2(92.0, 58.0 * facing), angle=-175.0, length=120.0, strength=80.0)
    leg_l = Bone(name="Leg_L", parent_id=hip.id, position=Vec2(18.0, -32.0), angle=180.0, length=150.0, strength=90.0)
    leg_r = Bone(name="Leg_R", parent_id=hip.id, position=Vec2(18.0, 32.0), angle=180.0, length=150.0, strength=90.0)
    bl.bones.extend([hip, torso, head, arm_l, arm_r, leg_l, leg_r])

    th_torso = _part_height(parts[f"{prefix}_torso"], 185.0)
    th_head = _part_height(parts[f"{prefix}_head"], 165.0)

    # Bind sliced PNG parts to bones with exact upright orientation
    bl.children = [
        _make_part_layer(f"{name}_Leg_L", parts[f"{prefix}_leg_l"], leg_l.id, 95.0, -90.0, -24.0, 47.5),
        _make_part_layer(f"{name}_Leg_R", parts[f"{prefix}_leg_r"], leg_r.id, 95.0, -90.0, -24.0, 47.5),
        _make_part_layer(f"{name}_Arm_L", parts[f"{prefix}_arm_l"], arm_l.id, 95.0, -90.0, -18.0, 47.5),
        _make_part_layer(f"{name}_Torso", parts[f"{prefix}_torso"], torso.id, 185.0, 90.0, th_torso * 0.90, -92.5),
        _make_part_layer(f"{name}_Head", parts[f"{prefix}_head"], head.id, 165.0, 90.0, th_head * 0.78, -82.5),
        _make_part_layer(f"{name}_Arm_R", parts[f"{prefix}_arm_r"], arm_r.id, 105.0, -90.0, -18.0, 52.5),
    ]
    return bl


def build() -> Path:
    _app = QApplication.instance() or QApplication([])

    # 1. Prepare Background 1080x1920
    bg_img = Image.open(BG_RAW).convert("RGBA").resize((1080, 1920), Image.Resampling.LANCZOS)
    bg_path = PARTS_DIR / "bg_paris_map.png"
    bg_img.save(bg_path)

    # 2. Slice modular character parts + props with transparent alpha
    nap_parts = _slice_grid(
        NAPOLEON_RAW, 3, 2,
        ["napoleon_head", "napoleon_torso", "napoleon_arm_l", "napoleon_arm_r", "napoleon_leg_l", "napoleon_leg_r"],
        flip_x=False,
    )
    dip_parts = _slice_grid(
        DIPLOMAT_RAW, 3, 2,
        ["diplomat_head", "diplomat_torso", "diplomat_arm_l", "diplomat_arm_r", "diplomat_leg_l", "diplomat_leg_r"],
        flip_x=True,
    )
    prop_parts = _slice_grid(PROPS_RAW, 2, 1, ["treaty_scroll", "gold_pouch"], flip_x=False)

    # 3. Assemble Document (9:16 YouTube Shorts, 24fps, 15s = 360 frames)
    doc = Document(name="Louisiana Purchase 1803 (Short)", width=1080, height=1920, fps=24, total_frames=360)

    bg_layer = ImageLayer(name="BG Paris Study", image_path=str(bg_path), width=1080.0, height=1920.0)
    napoleon = _build_rig_character("Napoleon", nap_parts, "napoleon", 310.0, 1280.0, facing=1)
    diplomat = _build_rig_character("US Diplomat", dip_parts, "diplomat", 770.0, 1270.0, facing=-1)

    scroll_lyr = ImageLayer(name="Louisiana Treaty", image_path=str(prop_parts["treaty_scroll"]), width=180.0, height=140.0)
    scroll_lyr.tracks["x"].set_keyframe(0, 440.0, InterpolationType.SMOOTH)
    scroll_lyr.tracks["y"].set_keyframe(0, 1140.0, InterpolationType.SMOOTH)
    scroll_lyr.tracks["x"].set_keyframe(140, 560.0, InterpolationType.SMOOTH)
    scroll_lyr.tracks["y"].set_keyframe(140, 1080.0, InterpolationType.SMOOTH)
    scroll_lyr.tracks["rotation"].set_keyframe(140, -8.0, InterpolationType.SMOOTH)
    scroll_lyr.tracks["rotation"].set_keyframe(240, 6.0, InterpolationType.SMOOTH)

    gold_lyr = ImageLayer(name="$15M Gold", image_path=str(prop_parts["gold_pouch"]), width=165.0, height=165.0)
    gold_lyr.tracks["x"].set_keyframe(0, 660.0, InterpolationType.SMOOTH)
    gold_lyr.tracks["y"].set_keyframe(0, 1160.0, InterpolationType.SMOOTH)
    gold_lyr.tracks["x"].set_keyframe(190, 450.0, InterpolationType.SMOOTH)
    gold_lyr.tracks["y"].set_keyframe(190, 1100.0, InterpolationType.SMOOTH)

    def _bkf(bl: BoneLayer, b: Bone, prop: str, fr: int, val: float) -> None:
        key = f"{b.id}:{prop}"
        if key not in bl.bone_tracks:
            bl.bone_tracks[key] = KeyframeTrack(key, getattr(b, prop, 0.0))
        bl.bone_tracks[key].set_keyframe(fr, float(val), InterpolationType.SMOOTH)

    # 4. Animate Napoleon (walk in + expressive talking & arm gesture)
    napoleon.tracks["x"].set_keyframe(0, 140.0, InterpolationType.SMOOTH)
    napoleon.tracks["x"].set_keyframe(48, 320.0, InterpolationType.SMOOTH)
    nap_hip, nap_torso, nap_head, nap_arml, nap_armr, nap_legl, nap_legr = napoleon.bones
    for f, l_ang, r_ang, bob in [(0, 160, 200, 0), (12, 200, 160, -10), (24, 160, 200, 0), (36, 200, 160, -10), (48, 180, 180, 0)]:
        _bkf(napoleon, nap_legl, "angle", f, l_ang)
        _bkf(napoleon, nap_legr, "angle", f, r_ang)
        napoleon.tracks["y"].set_keyframe(f, 1280.0 + bob, InterpolationType.SMOOTH)
    for f, a_arm, a_head in [(48, -175, 0), (96, -130, 8), (144, -110, -5), (192, -145, 6), (250, -120, 0), (320, -150, 4)]:
        _bkf(napoleon, nap_armr, "angle", f, a_arm)
        _bkf(napoleon, nap_head, "angle", f, a_head)
        _bkf(napoleon, nap_torso, "angle", f, a_head * 0.4)

    # 5. Animate US Diplomat (walk in + surprised reaction + reach for treaty)
    diplomat.tracks["x"].set_keyframe(0, 940.0, InterpolationType.SMOOTH)
    diplomat.tracks["x"].set_keyframe(48, 760.0, InterpolationType.SMOOTH)
    dip_hip, dip_torso, dip_head, dip_arml, dip_armr, dip_legl, dip_legr = diplomat.bones
    for f, l_ang, r_ang, bob in [(0, 200, 160, 0), (12, 160, 200, -10), (24, 200, 160, 0), (36, 160, 200, -10), (48, 180, 180, 0)]:
        _bkf(diplomat, dip_legl, "angle", f, l_ang)
        _bkf(diplomat, dip_legr, "angle", f, r_ang)
        diplomat.tracks["y"].set_keyframe(f, 1270.0 + bob, InterpolationType.SMOOTH)
    for f, a_arm, a_head in [(48, 175, 0), (110, 130, -10), (168, 115, 8), (240, 140, -4), (320, 125, 2)]:
        _bkf(diplomat, dip_arml, "angle", f, a_arm)
        _bkf(diplomat, dip_head, "angle", f, a_head)
        _bkf(diplomat, dip_torso, "angle", f, a_head * 0.35)

    # 6. Camera Motion
    doc.camera_tracks["zoom"].set_keyframe(0, 1.0, InterpolationType.SMOOTH)
    doc.camera_tracks["zoom"].set_keyframe(96, 1.12, InterpolationType.SMOOTH)
    doc.camera_tracks["zoom"].set_keyframe(240, 1.05, InterpolationType.SMOOTH)

    # 7. CC Animation (Subtitles matching BmNSUb8HxCA)
    doc.subtitles = [
        (0, 72, "In 1803, America only wanted to buy New Orleans..."),
        (72, 156, "But Napoleon needed cash fast after losing Haiti!"),
        (156, 252, "So France offered the ENTIRE Louisiana Territory..."),
        (252, 359, "All 828,000 sq miles for $15 Million (~4¢/acre)!"),
    ]
    doc.subtitle_speakers = {0: diplomat.id, 1: napoleon.id, 2: napoleon.id, 3: diplomat.id}

    doc.layers = [bg_layer, napoleon, diplomat, scroll_lyr, gold_lyr]

    anim_path = ROOT / "Louisiana_Purchase_1803.anim"
    save_project(doc, anim_path)

    # Export SRT alongside .anim
    srt_path = ROOT / "Louisiana_Purchase_1803.srt"
    srt_lines: list[str] = []
    for idx, (sf, ef, txt) in enumerate(doc.subtitles, 1):
        s_sec, e_sec = sf / doc.fps, ef / doc.fps
        fmt = lambda sec: f"{int(sec//3600):02d}:{int((sec%3600)//60):02d}:{int(sec%60):02d},{int((sec%1)*1000):03d}"
        srt_lines.append(f"{idx}\n{fmt(s_sec)} --> {fmt(e_sec)}\n{txt}\n")
    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

    # Render preview frame 168 to verify assembly + CC
    preview = render_to_qimage(doc, 168.0, show_bones=False, show_subtitles=True)
    preview.save(str(ROOT / "preview_frame_168.png"))
    return anim_path


if __name__ == "__main__":
    p = build()
    print("Built project:", p)
