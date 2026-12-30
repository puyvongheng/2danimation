"""Pro Natural Media Brush Engine catalog + realistic 3D tip & textured stroke preview baker.

Pure Python + NumPy + Pillow/SciPy (ZERO PySide6 imports — complies with AGENTS.md).
Pre-bakes compact PNG assets into `assets/natural_media_brushes/` so the dark studio
BrushesPanel opens instantly with minimal RAM.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import gaussian_filter

NATURAL_BRUSH_DIR = Path(__file__).resolve().parents[3] / "assets" / "natural_media_brushes"
TIPS_DIR = NATURAL_BRUSH_DIR / "tips"
STROKES_DIR = NATURAL_BRUSH_DIR / "strokes"


@dataclass(frozen=True)
class NaturalBrushSpec:
    preset_id: str
    category: str       # "pencils", "watercolor", "oil", "fine_tip", "charcoal", "smudge"
    name: str
    subtitle_km: str
    tip_kind: str       # "pencil", "mech_pencil", "charcoal", "pastel", "sable_round", "mop", "flat_bristle", "filbert", "fan", "knife", "tech_pen", "dip_nib", "rigger", "tortillon", "finger", "splatter"
    stroke_kind: str    # rendering archetype
    accent_hex: str     # preview pigment color
    width_mul: float = 1.0
    opacity_mul: float = 1.0
    paper_kind: str = "cold_press"  # "cold_press", "cotton", "canvas", "dark_studio"
    pressure_curve: tuple[float, float, float, float] = (0.0, 0.25, 0.65, 1.0)


NATURAL_CATEGORIES: list[tuple[str, str, str]] = [
    ("pencils", "PENCILS & GRAPHITE", "ខ្មៅដៃ & Graphite"),
    ("watercolor", "WATERCOLOR & WASH", "ពណ៌ទឹក"),
    ("oil", "OIL & ACRYLIC BLENDERS", "ប្រេង & អាគ្រីលីក"),
    ("fine_tip", "POINTED & FINE TIP", "ប៊ិចចុងស្រួច"),
    ("charcoal", "CHARCOAL & DRY MEDIA", "ធ្យូង & ដីស"),
    ("smudge", "SMUDGE & BLENDERS", "ជក់រំលាយ/ទាញ"),
]

NATURAL_BRUSH_SPECS: list[NaturalBrushSpec] = [
    # 1. PENCILS & GRAPHITE
    NaturalBrushSpec("pencil_2b", "pencils", "2B Sketch", "ខ្មៅដៃ 2B", "pencil", "pencil_grain", "#B8C0CC", 0.90, 0.86, "cold_press", (0.08, 0.34, 0.72, 0.96)),
    NaturalBrushSpec("pencil_6b", "pencils", "6B Soft Graphite", "ខ្មៅដៃ 6B ទន់ដិត", "pencil", "graphite_soft", "#828D9E", 1.35, 0.95, "cold_press", (0.14, 0.48, 0.84, 1.0)),
    NaturalBrushSpec("pencil_03mm", "pencils", "0.3mm Mechanical", "ខ្មៅដៃចុច 0.3mm", "mech_pencil", "tech_pencil", "#CBD5E1", 0.42, 0.94, "cotton", (0.05, 0.22, 0.56, 0.88)),
    NaturalBrushSpec("pencil_shading", "pencils", "Textured Shading", "គូសស្រមោល", "pencil", "side_shade", "#64748B", 1.95, 0.62, "cold_press", (0.20, 0.55, 0.82, 0.95)),
    NaturalBrushSpec("pencil_crosshatch", "pencils", "Crosshatch Graphite", "បន្ទាត់ខ្វែង", "pencil", "crosshatch", "#94A3B8", 1.25, 0.82, "cold_press", (0.10, 0.36, 0.74, 0.96)),
    # 2. WATERCOLOR & WASH
    NaturalBrushSpec("wc_sable_round", "watercolor", "Pointed Round Sable", "ជក់មូលរោមសត្វ", "sable_round", "wc_sable", "#2E9BDA", 1.25, 0.74, "cold_press", (0.04, 0.32, 0.76, 1.0)),
    NaturalBrushSpec("wc_mop", "watercolor", "Wet Mop Brush", "ជក់ Mop លាបទឹក", "mop", "wc_mop", "#3B82F6", 2.15, 0.58, "cold_press", (0.18, 0.52, 0.86, 1.0)),
    NaturalBrushSpec("wc_bloom", "watercolor", "Blooming Wash", "ពណ៌ទឹករីក", "mop", "wc_bloom", "#EC4899", 2.00, 0.56, "cold_press", (0.12, 0.48, 0.80, 0.98)),
    NaturalBrushSpec("wc_dry_wet", "watercolor", "Dry-on-Wet", "ស្ងួតលើសើម", "sable_round", "wc_granulate", "#0D9488", 1.55, 0.68, "cold_press", (0.15, 0.44, 0.74, 0.96)),
    NaturalBrushSpec("wc_pooling", "watercolor", "Wet-on-Wet Pooling", "ថ្លុកពណ៌ទឹក", "mop", "wc_pool", "#8B5CF6", 2.25, 0.54, "cold_press", (0.10, 0.46, 0.84, 1.0)),
    NaturalBrushSpec("wc_splatter", "watercolor", "Watercolor Splatter", "ដំណក់ពណ៌ទឹក", "splatter", "wc_splat", "#F59E0B", 1.45, 0.84, "cold_press", (0.20, 0.50, 0.78, 1.0)),
    # 3. OIL & ACRYLIC BLENDERS
    NaturalBrushSpec("oil_hog_bristle", "oil", "Thick Hog Bristle", "ជក់រោមជ្រូកក្រាស់", "flat_bristle", "oil_bristle", "#D97706", 1.75, 0.96, "canvas", (0.16, 0.52, 0.86, 1.0)),
    NaturalBrushSpec("oil_impasto_flat", "oil", "Impasto Flat", "ថ្នាំប្រេងលើកផុស", "flat_bristle", "oil_impasto", "#E11D48", 2.05, 1.00, "canvas", (0.22, 0.60, 0.90, 1.0)),
    NaturalBrushSpec("oil_filbert", "oil", "Wet Blending Filbert", "ជក់ Filbert លាយសើម", "filbert", "oil_filbert", "#16A34A", 1.70, 0.88, "canvas", (0.12, 0.48, 0.82, 1.0)),
    NaturalBrushSpec("oil_fan", "oil", "Fan Brush", "ជក់ផ្លិត", "fan", "oil_fan", "#059669", 2.20, 0.82, "canvas", (0.14, 0.46, 0.78, 0.96)),
    NaturalBrushSpec("oil_palette_knife", "oil", "Palette Knife", "កាំបិតលាយថ្នាំ", "knife", "oil_knife", "#2563EB", 2.15, 0.98, "canvas", (0.25, 0.62, 0.92, 1.0)),
    NaturalBrushSpec("oil_wet_blender", "oil", "Creamy Wet Blender", "ជក់លាយពណ៌ទន់", "filbert", "oil_blend", "#F97316", 1.90, 0.56, "canvas", (0.15, 0.45, 0.75, 0.95)),
    # 4. POINTED & FINE TIP
    NaturalBrushSpec("tip_01mm", "fine_tip", "0.1mm Micro Tech Liner", "ប៊ិចគំនូស 0.1mm", "tech_pen", "micro_ink", "#F1F5F9", 0.32, 1.00, "cotton", (0.04, 0.18, 0.42, 0.72)),
    NaturalBrushSpec("tip_sable_rigger", "fine_tip", "Pointed Sable Rigger", "ជក់សរសៃវែង", "rigger", "sable_rigger", "#E2E8F0", 0.75, 0.96, "cotton", (0.05, 0.35, 0.78, 1.0)),
    NaturalBrushSpec("tip_script_liner", "fine_tip", "Script Liner", "ប៊ិចអក្សររត់", "rigger", "script_liner", "#38BDF8", 0.92, 0.98, "cotton", (0.06, 0.38, 0.82, 1.0)),
    NaturalBrushSpec("tip_dip_pen", "fine_tip", "Calligraphy Dip Pen", "ប៉ាកកាជ្រលក់ទឹកខ្មៅ", "dip_nib", "dip_nib", "#F8FAFC", 1.15, 1.00, "cotton", (0.04, 0.40, 0.84, 1.0)),
    NaturalBrushSpec("tip_detail_sable", "fine_tip", "Fine Detail Sable", "ជក់លម្អិតចុងស្រួច", "sable_round", "detail_sable", "#FDE68A", 0.68, 0.94, "cotton", (0.05, 0.32, 0.72, 0.98)),
    # 5. CHARCOAL & DRY MEDIA
    NaturalBrushSpec("dry_vine_charcoal", "charcoal", "Vine Charcoal", "ធ្យូងទន់គូរព្រាង", "charcoal", "charcoal_vine", "#727C8C", 1.75, 0.86, "cold_press", (0.14, 0.48, 0.82, 0.98)),
    NaturalBrushSpec("dry_chalk_pastel", "charcoal", "Chalk Pastel", "ដីសពណ៌ Pastel", "pastel", "chalk_pastel", "#FBCFE8", 1.90, 0.78, "cold_press", (0.18, 0.50, 0.82, 0.98)),
    NaturalBrushSpec("dry_bristle", "charcoal", "Dry Bristle", "ជក់ស្ងួតគ្រើម", "flat_bristle", "dry_bristle", "#D1D5DB", 1.80, 0.86, "cold_press", (0.15, 0.46, 0.78, 0.96)),
    NaturalBrushSpec("dry_conte", "charcoal", "Conté Crayon", "ដីស Conté", "pastel", "conte_crayon", "#C2410C", 1.50, 0.90, "cold_press", (0.16, 0.52, 0.84, 1.0)),
    # 6. SMUDGE & BLENDERS
    NaturalBrushSpec("smudge_tortillon", "smudge", "Soft Tortillon", "បំពង់ក្រដាសដុស", "tortillon", "smudge_soft", "#94A3B8", 1.65, 0.42, "cold_press", (0.18, 0.48, 0.78, 0.95)),
    NaturalBrushSpec("smudge_wet", "smudge", "Wet Smudge", "ដុសលាយសើម", "filbert", "smudge_wet", "#60A5FA", 1.95, 0.46, "canvas", (0.20, 0.55, 0.86, 1.0)),
    NaturalBrushSpec("smudge_finger", "smudge", "Finger Blender", "ដុសលាយទន់", "finger", "smudge_finger", "#CBD5E1", 2.25, 0.38, "cold_press", (0.22, 0.58, 0.85, 0.98)),
]

_SPEC_BY_ID: dict[str, NaturalBrushSpec] = {s.preset_id: s for s in NATURAL_BRUSH_SPECS}


def get_natural_brush_spec(preset_id: str) -> NaturalBrushSpec | None:
    return _SPEC_BY_ID.get(preset_id)


def get_natural_tip_path(preset_id: str) -> Path:
    return TIPS_DIR / f"{preset_id}.png"


def get_natural_stroke_path(preset_id: str) -> Path:
    return STROKES_DIR / f"{preset_id}.png"


def _hex_rgb(hx: str) -> tuple[int, int, int]:
    h = hx.lstrip("#")
    if len(h) >= 6:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    return (220, 226, 236)


# ---------------------------------------------------------------------------
# Realistic 3D-shaded physical brush tip/ferrule/bristle icon baker (72x72)
# ---------------------------------------------------------------------------

def _draw_metal_ferrule(d: ImageDraw.ImageDraw, cx: float, y0: float, y1: float, hw: float, gold: bool = False) -> None:
    """Metallic brushed chrome or brass ferrule with cylindrical specular gleam."""
    steps = 12
    for i in range(steps):
        u = i / float(steps - 1)
        x = cx - hw + u * hw * 2.0
        xn = cx - hw + (i + 1) / float(steps) * hw * 2.0
        # Cylindrical highlight peak at u=0.35
        lum = 0.35 + 0.65 * math.exp(-((u - 0.34) / 0.24) ** 2) + 0.22 * math.exp(-((u - 0.82) / 0.14) ** 2)
        if gold:
            c = (min(255, int(198 * lum)), min(255, int(162 * lum)), min(255, int(86 * lum)), 255)
        else:
            v = min(255, int(218 * lum))
            c = (v - 6, v, min(255, v + 8), 255)
        d.rectangle((x, y0, xn, y1), fill=c)
    # Crimped metal ring seams
    for ry in (y0 + 3, y1 - 3):
        d.line([(cx - hw, ry), (cx + hw, ry)], fill=(52, 58, 70, 210), width=1)


def _draw_wood_handle(d: ImageDraw.ImageDraw, cx: float, y0: float, y1: float, hw: float, tone: tuple[int, int, int]) -> None:
    steps = 10
    for i in range(steps):
        u = i / float(steps - 1)
        x = cx - hw + u * hw * 2.0
        xn = cx - hw + (i + 1) / float(steps) * hw * 2.0
        lum = 0.45 + 0.72 * math.exp(-((u - 0.35) / 0.30) ** 2)
        c = tuple(min(255, int(v * lum)) for v in tone) + (255,)
        d.rectangle((x, y0, xn, y1), fill=c)


def _bake_tip_icon(spec: NaturalBrushSpec) -> Path:
    sz = 96
    img = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rgb = _hex_rgb(spec.accent_hex)
    cx = sz * 0.5
    tk = spec.tip_kind

    if tk in ("pencil", "mech_pencil"):
        if tk == "pencil":
            _draw_wood_handle(d, cx, 46, 94, 11, (206, 152, 62))
            # Sharpened cedar cone
            d.polygon([(cx - 11, 46), (cx + 11, 46), (cx, 12)], fill=(224, 184, 134, 255))
            d.polygon([(cx - 11, 46), (cx - 2, 46), (cx, 12)], fill=(176, 136, 92, 220))
            # Dark graphite cone tip with metallic sheen
            lead_c = (48, 54, 66) if "6b" in spec.preset_id else (74, 82, 96)
            d.polygon([(cx - 4.2, 25), (cx + 4.2, 25), (cx, 10)], fill=(*lead_c, 255))
            d.line([(cx - 1.5, 23), (cx - 0.3, 12)], fill=(182, 194, 210, 210), width=1)
        else:
            _draw_metal_ferrule(d, cx, 40, 94, 6.5, gold=False)
            d.polygon([(cx - 6.5, 40), (cx + 6.5, 40), (cx + 2, 18), (cx - 2, 18)], fill=(198, 206, 218, 255))
            d.line([(cx, 18), (cx, 8)], fill=(42, 48, 58, 255), width=2)
    elif tk in ("charcoal", "pastel"):
        col = (44, 48, 56) if tk == "charcoal" else rgb
        d.polygon([(cx - 9, 92), (cx + 9, 92), (cx + 8, 22), (cx - 8, 24)], fill=(*col, 255))
        d.line([(cx - 5, 88), (cx - 4, 26)], fill=(min(255, col[0] + 55), min(255, col[1] + 55), min(255, col[2] + 55), 185), width=3)
        d.polygon([(cx - 8, 24), (cx + 8, 22), (cx + 5, 16), (cx - 7, 17)], fill=(min(255, col[0] + 35), min(255, col[1] + 35), min(255, col[2] + 35), 255))
    elif tk in ("sable_round", "mop", "rigger", "splatter"):
        _draw_wood_handle(d, cx, 72, 95, 10 if tk == "mop" else 7, (76, 42, 28))
        _draw_metal_ferrule(d, cx, 46, 73, 12 if tk == "mop" else 8.5, gold=(tk in ("sable_round", "rigger")))
        bw = 15 if tk == "mop" else (6.5 if tk == "rigger" else 10.5)
        tip_y = 6 if tk == "rigger" else (12 if tk == "sable_round" else 18)
        d.polygon([(cx - bw, 46), (cx + bw, 46), (cx + bw * 0.72, 28), (cx, tip_y), (cx - bw * 0.72, 28)], fill=(48, 34, 24, 255))
        # Individual glistening pigment-loaded wet hair strands
        for hi in range(-5, 6):
            u = hi / 5.0
            d.line([(cx + u * bw * 0.85, 46), (cx + u * bw * 0.25, tip_y + 12), (cx, tip_y + 1)], fill=(*rgb, 215), width=1)
        d.ellipse((cx - bw * 0.45, tip_y + 11, cx + bw * 0.05, 34), fill=(255, 255, 255, 130))
        if tk == "splatter":
            for ox, oy, r in ((-22, 16, 4), (20, 20, 3), (-16, 30, 2.5), (24, 10, 3.5)):
                d.ellipse((cx + ox - r, oy - r, cx + ox + r, oy + r), fill=(*rgb, 225))
    elif tk in ("flat_bristle", "filbert", "fan"):
        _draw_wood_handle(d, cx, 74, 95, 9, (118, 58, 30))
        _draw_metal_ferrule(d, cx, 48, 75, 15 if tk != "filbert" else 12, gold=False)
        if tk == "fan":
            for bi in range(-14, 15):
                a = math.radians(-90 + bi * 3.8)
                d.line([(cx + bi * 0.85, 48), (cx + math.cos(a) * 34, 48 + math.sin(a) * 34)], fill=(214, 198, 164, 235), width=2)
                d.line([(cx + math.cos(a) * 20, 48 + math.sin(a) * 20), (cx + math.cos(a) * 34, 48 + math.sin(a) * 34)], fill=(*rgb, 225), width=2)
        else:
            top_y = 14 if tk == "filbert" else 18
            bw = 13 if tk == "filbert" else 16
            if tk == "filbert":
                d.ellipse((cx - bw, top_y, cx + bw, 56), fill=(218, 198, 162, 255))
            else:
                d.rectangle((cx - bw, top_y, cx + bw, 48), fill=(218, 198, 162, 255))
            # Stiff hog bristle striations + loaded thick paint tip!
            for bi in range(int(-bw + 1), int(bw), 2):
                d.line([(cx + bi, 48), (cx + bi, top_y + (6 if tk == "filbert" else 1))], fill=(148, 124, 92, 165), width=1)
                d.line([(cx + bi, top_y + 16), (cx + bi, top_y + (5 if tk == "filbert" else 0))], fill=(*rgb, 235), width=2)
            d.line([(cx - bw * 0.65, top_y + 4), (cx + bw * 0.45, top_y + 4)], fill=(255, 255, 255, 165), width=2)
    elif tk == "knife":
        _draw_wood_handle(d, cx, 66, 95, 7, (96, 48, 30))
        _draw_metal_ferrule(d, cx, 54, 67, 6.5, gold=True)
        # Sharp beveled stainless steel trowel blade with thick pigment scoop!
        d.polygon([(cx, 54), (cx - 14, 28), (cx, 8), (cx + 14, 28)], fill=(208, 218, 230, 255))
        d.polygon([(cx, 54), (cx, 8), (cx + 14, 28)], fill=(154, 166, 182, 240))
        d.polygon([(cx - 11, 28), (cx, 8), (cx + 9, 24), (cx + 2, 34)], fill=(*rgb, 235))
        d.line([(cx - 12, 27), (cx, 9)], fill=(255, 255, 255, 220), width=2)
    elif tk == "tech_pen":
        _draw_metal_ferrule(d, cx, 52, 94, 7.5, gold=False)
        d.rectangle((cx - 8, 38, cx + 8, 52), fill=(36, 42, 54, 255))
        d.polygon([(cx - 5, 38), (cx + 5, 38), (cx + 2, 20), (cx - 2, 20)], fill=(214, 222, 232, 255))
        d.line([(cx, 20), (cx, 8)], fill=(24, 28, 34, 255), width=2)
    elif tk == "dip_nib":
        _draw_wood_handle(d, cx, 62, 95, 8.5, (42, 28, 24))
        d.polygon([(cx - 11, 62), (cx + 11, 62), (cx + 13, 38), (cx, 7), (cx - 13, 38)], fill=(224, 202, 138, 255))
        d.polygon([(cx, 62), (cx + 11, 62), (cx + 13, 38), (cx, 7)], fill=(176, 150, 88, 235))
        # Iconic center vent hole + ink slit
        d.ellipse((cx - 3.5, 33, cx + 3.5, 40), fill=(24, 26, 32, 255))
        d.line([(cx, 33), (cx, 7)], fill=(20, 22, 28, 255), width=2)
    elif tk == "tortillon":
        # Tapered rolled paper blending stump
        d.polygon([(cx - 11, 92), (cx + 11, 92), (cx + 1.5, 10), (cx - 1.5, 10)], fill=(224, 222, 214, 255))
        d.polygon([(cx - 11, 92), (cx - 1, 92), (cx - 0.5, 10), (cx - 1.5, 10)], fill=(178, 174, 166, 220))
        d.polygon([(cx - 3.5, 28), (cx + 3.5, 28), (cx + 1.5, 10), (cx - 1.5, 10)], fill=(116, 122, 132, 210))
    else:  # soft finger blender
        d.rounded_rectangle((cx - 14, 16, cx + 14, 88), radius=14, fill=(214, 172, 146, 255))
        d.ellipse((cx - 9, 21, cx + 9, 44), fill=(242, 210, 188, 235))

    # Tilt brush cleanly at -28° like a luxury studio catalog icon!
    img = img.rotate(-28, resample=Image.Resampling.BICUBIC, expand=False)
    out = TIPS_DIR / f"{spec.preset_id}.png"
    TIPS_DIR.mkdir(parents=True, exist_ok=True)
    img.resize((64, 64), Image.Resampling.LANCZOS).save(out, "PNG", optimize=True)
    return out


# ---------------------------------------------------------------------------
# Authentic textured stroke sample baker (240x48 RGBA on paper/canvas weave)
# ---------------------------------------------------------------------------

def _make_paper_bg(w: int, h: int, kind: str, rng: np.random.Generator) -> np.ndarray:
    if kind == "canvas":
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        weave = (np.sin(xx * 1.1) * 0.5 + np.sin(yy * 1.1) * 0.5) * 4.5
        base = np.ones((h, w, 3), dtype=np.float32) * np.array([34, 38, 46]) + weave[:, :, None]
        return np.clip(base, 0, 255)
    if kind == "cotton":
        fine = gaussian_filter(rng.normal(0.0, 2.8, (h, w)), sigma=0.6)
        base = np.ones((h, w, 3), dtype=np.float32) * np.array([38, 42, 50]) + fine[:, :, None]
        return np.clip(base, 0, 255)
    # cold_press watercolor paper tooth (subtle warm dark studio paper so light & bright pigments pop!)
    grain = gaussian_filter(rng.normal(0.0, 5.5, (h, w)), sigma=0.8)
    base = np.ones((h, w, 3), dtype=np.float32) * np.array([36, 40, 48]) + grain[:, :, None]
    return np.clip(base, 0, 255)


def _build_tapered_ribbon_poly(
    pts: list[tuple[float, float, float]],
    base_half_w: float,
    scale: float = 1.0,
) -> list[tuple[float, float]]:
    """Build a smooth closed polygon outline for a variable-width stroke ribbon."""
    n = len(pts)
    if n < 2:
        return []
    left: list[tuple[float, float]] = []
    right: list[tuple[float, float]] = []
    for i in range(n):
        x, y, pr = pts[i]
        xa, ya, _ = pts[max(0, i - 1)]
        xb, yb, _ = pts[min(n - 1, i + 1)]
        dx, dy = xb - xa, yb - ya
        ln = math.hypot(dx, dy)
        nx, ny = (-dy / ln, dx / ln) if ln > 1e-5 else (0.0, 1.0)
        hw = max(0.35 * scale, base_half_w * pr * scale)
        left.append((x * scale + nx * hw, y * scale + ny * hw))
        right.append((x * scale - nx * hw, y * scale - ny * hw))
    return left + list(reversed(right))


def _bake_stroke_preview(spec: NaturalBrushSpec) -> Path:
    from src.core.brushes.natural_media_synth import apply_natural_media_texture

    w, h = 240, 48
    ss = 3  # 3x supersampled ribbon mask -> razor-smooth anti-aliased tapered ends
    rng = np.random.default_rng(abs(hash(spec.preset_id)) % 100000)
    bg = _make_paper_bg(w, h, spec.paper_kind, rng)
    img = Image.fromarray(bg.astype(np.uint8), mode="RGB").convert("RGBA")
    rgb = _hex_rgb(spec.accent_hex)
    sk = spec.stroke_kind

    n = 96
    pts: list[tuple[float, float, float]] = []
    for i in range(n):
        u = i / float(n - 1)
        x = 12.0 + u * (w - 24.0)
        y = h * 0.5 + math.sin(u * math.tau * 0.92 - 0.35) * 10.5
        if sk == "micro_ink":
            press = 0.72 + 0.28 * (math.sin(u * math.pi) ** 0.4)
        elif sk == "dip_nib":
            press = 0.14 + 0.92 * (abs(math.sin(u * math.pi * 1.35)) ** 1.1) * (math.sin(u * math.pi) ** 0.45)
        elif sk in ("oil_knife", "oil_impasto"):
            press = 0.24 + 0.78 * (math.sin(u * math.pi) ** 0.48)
        else:
            press = 0.06 + 0.94 * (math.sin(u * math.pi) ** 0.70)
        pts.append((x, y, press))

    base_hw = max(1.1, min(11.5, 6.2 * spec.width_mul))
    if sk == "micro_ink":
        base_hw = 1.25
    elif sk == "tech_pencil":
        base_hw = 1.65
    elif sk in ("detail_sable", "sable_rigger"):
        base_hw = 2.8

    mask_hi = Image.new("L", (w * ss, h * ss), 0)
    md = ImageDraw.Draw(mask_hi)
    poly = _build_tapered_ribbon_poly(pts, base_hw, scale=float(ss))
    if poly:
        md.polygon(poly, fill=255)
    # Add delicate organic micro-splatters into the mask ONLY for Watercolor Splatter
    if sk == "wc_splat":
        for si in range(18):
            u_s = float(rng.uniform(0.08, 0.92))
            bx = 12.0 + u_s * (w - 24.0)
            by = h * 0.5 + math.sin(u_s * math.tau * 0.92 - 0.35) * 10.5
            ox = float(rng.normal(0.0, 9.5))
            oy = float(rng.normal(0.0, 7.5))
            rr = float(rng.uniform(0.9, 3.2)) * ss
            px_s, py_s = bx * ss + ox * ss, by * ss + oy * ss
            md.ellipse((px_s - rr, py_s - rr, px_s + rr, py_s + rr), fill=int(rng.integers(165, 255)))

    mask_img = mask_hi.resize((w, h), Image.Resampling.LANCZOS)
    coverage = np.asarray(mask_img, dtype=np.float32) / 255.0
    ov_rgba = apply_natural_media_texture(
        coverage,
        rgb,
        spec.opacity_mul,
        sk,
        stroke_w_px=base_hw * 2.0,
        world_offset=(abs(hash(spec.preset_id)) % 256, abs(hash(spec.preset_id) >> 8) % 256),
        is_preview=True,
    )
    ov = Image.fromarray(ov_rgba, mode="RGBA")
    img = Image.alpha_composite(img, ov)
    out = STROKES_DIR / f"{spec.preset_id}.png"
    STROKES_DIR.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out, "PNG", optimize=True)
    return out


def ensure_natural_media_previews(preset_id: str) -> tuple[Path, Path]:
    spec = _SPEC_BY_ID[preset_id]
    tp = get_natural_tip_path(preset_id)
    sp = get_natural_stroke_path(preset_id)
    if not tp.exists() or tp.stat().st_size < 128:
        _bake_tip_icon(spec)
    if not sp.exists() or sp.stat().st_size < 128:
        _bake_stroke_preview(spec)
    return tp, sp


def bake_all_natural_media_previews() -> int:
    for s in NATURAL_BRUSH_SPECS:
        _bake_tip_icon(s)
        _bake_stroke_preview(s)
    return len(NATURAL_BRUSH_SPECS)
