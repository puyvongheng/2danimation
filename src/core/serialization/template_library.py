"""Reusable Motion Templates / Presets Library (pure Python, zero PySide6).

Saves and loads any Layer subtree (VectorLayer, TextLayer, GroupLayer, BoneLayer, etc.)
including all keyframes, custom_curve, motion_handles, motion_timing, and child layers.
"""
from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

from src.core.math.vec2 import Vec2
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import BoneLayer, GroupLayer, Layer, TextLayer, VectorLayer
from src.core.model.shapes import ShapeStyle, VectorPath, VectorPoint
from src.core.model.types import InterpolationType
from src.core.serialization.project_io import _layer_from_dict, _layer_to_dict

DEFAULT_TEMPLATES_DIR = Path("projects") / "_templates"


def _safe_slug(name: str) -> str:
    clean = re.sub(r'[<>:"/\\|?*]+', "_", name.strip()).strip(". ")
    return clean[:64] or "Template"


def _assign_fresh_ids(layer: Layer, bone_id_map: dict[str, str] | None = None) -> None:
    """Two-pass recursive ID regeneration so inserted rig/switch templates never collide or lose refs."""
    all_layers: list[Layer] = []
    layer_id_map: dict[str, str] = {}
    bmap: dict[str, str] = dict(bone_id_map or {})

    # Pass 1: collect subtree and mint fresh layer/bone IDs
    def _mint(node: Layer) -> None:
        all_layers.append(node)
        old_lid = node.id
        new_lid = uuid.uuid4().hex[:8]
        layer_id_map[old_lid] = new_lid
        node.id = new_lid
        if isinstance(node, BoneLayer):
            for b in node.bones:
                old_bid = b.id
                new_bid = uuid.uuid4().hex[:8]
                bmap[old_bid] = new_bid
                b.id = new_bid
        for ch in node.children:
            _mint(ch)

    _mint(layer)

    def _remap_bone_id(val: str | None) -> str | None:
        return bmap.get(val, val) if val else val

    def _remap_layer_id(val: str | None) -> str | None:
        return layer_id_map.get(val, val) if val else val

    # Pass 2: remap every bone, layer, switch, point-weight, and smart-action reference
    for node in all_layers:
        if node.bound_bone_id:
            node.bound_bone_id = _remap_bone_id(node.bound_bone_id)
        bb_tr = node.tracks.get("bound_bone") if getattr(node, "tracks", None) else None
        if bb_tr is not None:
            if isinstance(bb_tr.default_value, str) and bb_tr.default_value in bmap:
                bb_tr.default_value = bmap[bb_tr.default_value]
            for kf in bb_tr.keyframes:
                if isinstance(kf.value, str) and kf.value in bmap:
                    kf.value = bmap[kf.value]

        for attr in ("follow_path_layer_id", "curver_layer_id", "mesh_layer_id", "text_path_layer_id", "matte_layer_id", "target_layer_id"):
            cur = getattr(node, attr, None)
            if cur and cur in layer_id_map:
                setattr(node, attr, layer_id_map[cur])

        sw_tr = getattr(node, "active_child_track", None)
        if sw_tr is not None:
            if isinstance(sw_tr.default_value, str) and sw_tr.default_value in layer_id_map:
                sw_tr.default_value = layer_id_map[sw_tr.default_value]
            for kf in sw_tr.keyframes:
                if isinstance(kf.value, str) and kf.value in layer_id_map:
                    kf.value = layer_id_map[kf.value]

        if isinstance(node, BoneLayer):
            if node.camera_turn_bone_id:
                node.camera_turn_bone_id = _remap_bone_id(node.camera_turn_bone_id)
            for b in node.bones:
                for battr in ("parent_id", "target_bone_id", "pos_control_bone_id", "angle_control_bone_id", "scale_control_bone_id"):
                    cur_b = getattr(b, battr, None)
                    if cur_b and cur_b in bmap:
                        setattr(b, battr, bmap[cur_b])
            if node.bone_tracks:
                remapped_bt = {}
                for k, tr in node.bone_tracks.items():
                    if ":" in k:
                        bid, prop = k.split(":", 1)
                        nbid = bmap.get(bid, bid)
                        nk = f"{nbid}:{prop}"
                        tr.property_name = nk
                        if prop == "parent":
                            if isinstance(tr.default_value, str) and tr.default_value in bmap:
                                tr.default_value = bmap[tr.default_value]
                            for kf in tr.keyframes:
                                if isinstance(kf.value, str) and kf.value in bmap:
                                    kf.value = bmap[kf.value]
                        remapped_bt[nk] = tr
                    else:
                        remapped_bt[k] = tr
                node.bone_tracks = remapped_bt
            for sa in getattr(node, "smart_actions", ()) or ():
                if sa.bone_id in bmap:
                    sa.bone_id = bmap[sa.bone_id]
                if sa.target_id:
                    if sa.target_type == "bone_angle":
                        sa.target_id = bmap.get(sa.target_id, sa.target_id)
                    else:
                        sa.target_id = layer_id_map.get(sa.target_id, sa.target_id)
                if getattr(sa, "switch_ids", None):
                    sa.switch_ids = [layer_id_map.get(sid, sid) for sid in sa.switch_ids]
                if getattr(sa, "bone_angle_deltas", None):
                    sa.bone_angle_deltas = {bmap.get(k, k): v for k, v in sa.bone_angle_deltas.items()}
                if getattr(sa, "layer_prop_deltas", None):
                    sa.layer_prop_deltas = {layer_id_map.get(k, k): v for k, v in sa.layer_prop_deltas.items()}
                if getattr(sa, "switch_deltas", None):
                    sa.switch_deltas = {
                        layer_id_map.get(k, k): layer_id_map.get(v, v)
                        for k, v in sa.switch_deltas.items()
                    }
                if getattr(sa, "point_deltas", None):
                    sa.point_deltas = {layer_id_map.get(k, k): v for k, v in sa.point_deltas.items()}

        if isinstance(node, VectorLayer):
            for vp in node.paths:
                for pt in vp.points:
                    if pt.bone_weights:
                        pt.bone_weights = {bmap.get(k, k): w for k, w in pt.bone_weights.items()}
                for sp in getattr(vp, "subpaths", None) or ():
                    for pt in sp:
                        if pt.bone_weights:
                            pt.bone_weights = {bmap.get(k, k): w for k, w in pt.bone_weights.items()}


def save_layer_template(layer: Layer, name: str | None = None, root: Path | None = None) -> Path:
    """Save a Layer (and its children/animations) as a reusable .template.json preset."""
    folder = Path(root) if root is not None else DEFAULT_TEMPLATES_DIR
    folder.mkdir(parents=True, exist_ok=True)
    title = (name or layer.name or "Template").strip()
    out_path = folder / f"{_safe_slug(title)}.template.json"
    payload = {
        "template_version": 1,
        "template_name": title,
        "layer": _layer_to_dict(layer),
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path


def _tpl_rect(name: str, x: float, y: float, w: float, h: float, style: ShapeStyle, radius: float = 0.0) -> VectorPath:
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


def _build_starter_templates() -> list[tuple[str, str, Layer]]:
    # 1. Lower-Third Modern
    lt_grp = GroupLayer(name="Lower-Third Modern")
    lt_card = VectorLayer(name="LT_Card")
    lt_card.paths.append(_tpl_rect("BG", 70, 560, 420, 92, ShapeStyle(fill_color="#0F172A", stroke_color="#38BDF8", stroke_width=2.2, opacity=0.92), radius=14.0))
    lt_card.paths.append(_tpl_rect("AccentBar", 70, 560, 10, 92, ShapeStyle(fill_color="#5EEAD4", stroke_enabled=False, glow_enabled=True, glow_color="#5EEAD4"), radius=5.0))
    lt_card.tracks["x"].set_keyframe(0, -140.0, InterpolationType.BACK_OUT)
    lt_card.tracks["x"].set_keyframe(18, 0.0, InterpolationType.SMOOTH)
    lt_t1 = TextLayer(name="LT_Name", text="CREATOR NAME", font_family="Segoe UI", font_size=26.0, text_color="#FFFFFF", outline_width=0.0, motion_mode="slide_up")
    lt_t1.tracks["x"].set_keyframe(0, 100.0)
    lt_t1.tracks["y"].set_keyframe(0, 602.0)
    lt_t2 = TextLayer(name="LT_Role", text="Motion Designer • 2D Studio", font_family="Segoe UI", font_size=15.0, text_color="#5EEAD4", outline_width=0.0, bold=False, motion_mode="fade")
    lt_t2.tracks["x"].set_keyframe(0, 100.0)
    lt_t2.tracks["y"].set_keyframe(0, 632.0)
    lt_grp.children = [lt_card, lt_t1, lt_t2]

    # 2. Neon Subscribe Pill
    sub_grp = GroupLayer(name="Neon Subscribe Pill", origin_x=640.0, origin_y=595.0)
    sub_bg = VectorLayer(name="Sub_Pill")
    sub_bg.paths.append(_tpl_rect("Pill", 510, 565, 260, 60, ShapeStyle(fill_color="#EC4899", stroke_color="#FFFFFF", stroke_width=2.5, glow_enabled=True, glow_color="#EC4899"), radius=30.0))
    sub_txt = TextLayer(name="Sub_Text", text="SUBSCRIBE ★", font_family="Segoe UI", font_size=24.0, align="center", text_color="#FFFFFF", outline_width=2.0, motion_mode="none")
    sub_txt.tracks["x"].set_keyframe(0, 640.0)
    sub_txt.tracks["y"].set_keyframe(0, 604.0)
    sub_grp.children = [sub_bg, sub_txt]
    sub_grp.tracks["scale_x"].set_keyframe(0, 0.2, InterpolationType.ELASTIC)
    sub_grp.tracks["scale_x"].set_keyframe(24, 1.0, InterpolationType.SMOOTH)
    sub_grp.tracks["scale_y"].set_keyframe(0, 0.2, InterpolationType.ELASTIC)
    sub_grp.tracks["scale_y"].set_keyframe(24, 1.0, InterpolationType.SMOOTH)

    # 3. Glass Info Card
    glass_grp = GroupLayer(name="Glass Info Card")
    glass_bg = VectorLayer(name="Glass_Card_BG", backdrop_blur=14.0)
    glass_bg.paths.append(
        _tpl_rect("GlassBox", 380, 200, 520, 260, ShapeStyle(fill_color="#132238", gradient_enabled=True, gradient_color2="#1E293B", gradient_angle=45.0, stroke_color="#38BDF8", stroke_width=2.2, opacity=0.84), radius=22.0)
    )
    glass_h = TextLayer(name="Glass_Heading", text="PRO MOTION GRAPHICS", font_family="Segoe UI", font_size=28.0, align="center", text_color="#FFFFFF", gradient_enabled=True, gradient_color_end="#5EEAD4", outline_width=0.0, motion_mode="slide_up")
    glass_h.tracks["x"].set_keyframe(0, 640.0)
    glass_h.tracks["y"].set_keyframe(0, 275.0)
    glass_b = TextLayer(name="Glass_Body", text="Smooth Curves • Trim Paths\nSmart Guides & Glass Blur", font_family="Segoe UI", font_size=18.0, align="center", line_spacing=1.35, text_color="#CBD5E1", bold=False, outline_width=0.0, motion_mode="fade")
    glass_b.tracks["x"].set_keyframe(0, 640.0)
    glass_b.tracks["y"].set_keyframe(0, 335.0)
    glass_grp.children = [glass_bg, glass_h, glass_b]

    # 4. Animated Arrow Callout
    arrow_v = VectorLayer(name="Animated Arrow Callout")
    arrow_path = VectorPath(
        name="ArrowShaft",
        points=[
            VectorPoint(Vec2(420, 420), handle_out=Vec2(500, 320)),
            VectorPoint(Vec2(640, 310), handle_in=Vec2(570, 310), handle_out=Vec2(710, 310)),
            VectorPoint(Vec2(780, 360)),
            VectorPoint(Vec2(752, 342)),
            VectorPoint(Vec2(780, 360)),
            VectorPoint(Vec2(764, 328)),
        ],
        closed=False,
        style=ShapeStyle(fill_enabled=False, stroke_color="#A3E635", stroke_width=6.0, glow_enabled=True, glow_color="#A3E635"),
    )
    arrow_v.paths.append(arrow_path)
    se = arrow_v.tracks.setdefault("stroke_exposure", KeyframeTrack("stroke_exposure", 1.0))
    se.set_keyframe(0, 0.05, InterpolationType.EASE_IN_OUT)
    se.set_keyframe(28, 1.0, InterpolationType.SMOOTH)

    # 5. Hero Gradient Title
    hero_t = TextLayer(
        name="Hero Gradient Title",
        text="MODERN\nMOTION",
        font_family="Segoe UI",
        font_size=56.0,
        align="center",
        line_spacing=1.15,
        text_color="#FFFFFF",
        gradient_enabled=True,
        gradient_color_end="#38BDF8",
        outline_color="#090D16",
        outline_width=4.0,
        motion_mode="pop",
    )
    hero_t.tracks["x"].set_keyframe(0, 640.0)
    hero_t.tracks["y"].set_keyframe(0, 330.0)

    # 6. Comic Speech Bubble
    bub_grp = GroupLayer(name="Comic Speech Bubble")
    bub_v = VectorLayer(name="Bubble_Shape")
    bub_v.paths.append(_tpl_rect("Bubble", 460, 220, 360, 150, ShapeStyle(fill_color="#FFFFFF", stroke_color="#0F172A", stroke_width=4.0), radius=34.0))
    bub_v.paths.append(VectorPath(
        name="Tail",
        points=[VectorPoint(Vec2(540, 368)), VectorPoint(Vec2(505, 425)), VectorPoint(Vec2(585, 368))],
        closed=True,
        style=ShapeStyle(fill_color="#FFFFFF", stroke_color="#0F172A", stroke_width=4.0),
    ))
    bub_t = TextLayer(name="Bubble_Text", text="សួស្តី! Hello!", font_family="Khmer OS Battambang", font_size=30.0, align="center", text_color="#0F172A", outline_width=0.0, motion_mode="typing", typing_speed=0.6)
    bub_t.tracks["x"].set_keyframe(0, 640.0)
    bub_t.tracks["y"].set_keyframe(0, 305.0)
    bub_grp.children = [bub_v, bub_t]

    return [
        ("01_Lower_Third_Modern", "Lower-Third Modern", lt_grp),
        ("02_Neon_Subscribe_Pill", "Neon Subscribe Pill", sub_grp),
        ("03_Glass_Info_Card", "Glass Info Card", glass_grp),
        ("04_Animated_Arrow_Callout", "Animated Arrow Callout", arrow_v),
        ("05_Hero_Gradient_Title", "Hero Gradient Title", hero_t),
        ("06_Comic_Speech_Bubble", "Comic Speech Bubble", bub_grp),
    ]


def ensure_starter_templates(root: Path | None = None) -> list[Path]:
    """Ensure the 6 built-in Pro Motion Templates exist without overwriting user edits."""
    folder = Path(root) if root is not None else DEFAULT_TEMPLATES_DIR
    folder.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    for slug, title, lyr in _build_starter_templates():
        p = folder / f"{slug}.template.json"
        if not p.exists():
            payload = {
                "template_version": 1,
                "template_name": title,
                "layer": _layer_to_dict(lyr),
            }
            p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        created.append(p)
    return created


def list_layer_templates(root: Path | None = None, include_starters: bool = True) -> list[tuple[str, Path]]:
    """Return sorted [(template_name, path), ...] from the templates folder."""
    folder = Path(root) if root is not None else DEFAULT_TEMPLATES_DIR
    if include_starters:
        ensure_starter_templates(folder)
    if not folder.exists():
        return []
    out: list[tuple[str, Path]] = []
    for p in sorted(folder.glob("*.template.json")):
        display = p.name.removesuffix(".template.json")
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("template_name"):
                display = str(data["template_name"])
        except Exception:
            pass
        out.append((display, p))
    return out


def load_layer_template(path: str | Path) -> Layer:
    """Load a saved .template.json preset as a fresh Layer ready to insert into any Document."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    layer = _layer_from_dict(data["layer"])
    _assign_fresh_ids(layer)
    return layer
