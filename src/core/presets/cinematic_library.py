"""Photorealistic/cinematic procedural library assets: detailed trees, 3D perspective roads,
volumetric light rays, drifting mist/smoke, and reflective/rippling/splashing water.

Pure Python + NumPy + Pillow/SciPy (ZERO PySide6 imports, strictly following AGENTS.md).
Rendered RGBA PNGs are baked once into `assets/cinematic_library/` alongside tiny 96x96
thumbnails so opening the Library panel stays instant and low-RAM.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import gaussian_filter

from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import GroupLayer, ImageLayer, Layer, LightLayer, ParticleLayer, SwitchLayer
from src.core.model.types import InterpolationType

CINEMATIC_ASSET_DIR = Path(__file__).resolve().parents[3] / "assets" / "cinematic_library"
THUMB_DIR = CINEMATIC_ASSET_DIR / "_thumbs"


# ---------------------------------------------------------------------------
# Smooth value/fbm noise & color helpers
# ---------------------------------------------------------------------------

def _fbm_noise(h: int, w: int, rng: np.random.Generator, octaves: tuple[int, ...] = (4, 8, 16, 32)) -> np.ndarray:
    """Fast smooth multi-octave tileable-feeling noise in [0, 1]."""
    acc = np.zeros((h, w), dtype=np.float32)
    weight = 1.0
    wsum = 0.0
    for sc in octaves:
        gh = max(2, h // sc)
        gw = max(2, w // sc)
        grid = rng.random((gh, gw), dtype=np.float32)
        up = np.asarray(Image.fromarray((grid * 255).astype(np.uint8)).resize((w, h), Image.Resampling.BICUBIC), dtype=np.float32) / 255.0
        acc += up * weight
        wsum += weight
        weight *= 0.55
    out = acc / max(1e-5, wsum)
    lo, hi = float(out.min()), float(out.max())
    return (out - lo) / max(1e-5, hi - lo)


def _save_with_thumb(img: Image.Image, filename: str) -> Path:
    CINEMATIC_ASSET_DIR.mkdir(parents=True, exist_ok=True)
    THUMB_DIR.mkdir(parents=True, exist_ok=True)
    out = CINEMATIC_ASSET_DIR / filename
    img.save(out, "PNG", optimize=True)
    thumb = img.copy()
    thumb.thumbnail((96, 96), Image.Resampling.LANCZOS)
    bg = Image.new("RGBA", (96, 96), (26, 32, 44, 255))
    ox = (96 - thumb.width) // 2
    oy = (96 - thumb.height) // 2
    bg.alpha_composite(thumb, (ox, oy))
    bg.save(THUMB_DIR / filename, "PNG", optimize=True)
    return out


def _draw_bark_branch(
    d: ImageDraw.ImageDraw,
    x0: float,
    y0: float,
    angle_rad: float,
    length: float,
    thickness: float,
    depth: int,
    rng: np.random.Generator,
    bark_dark: tuple[int, int, int],
    bark_mid: tuple[int, int, int],
    bark_lit: tuple[int, int, int],
    tips_out: list[tuple[float, float, float]],
    *,
    spread: float = 0.48,
    len_decay: float = 0.72,
    curve_jitter: float = 0.14,
    aerial_roots: bool = False,
) -> None:
    """Recursive organic bark branch with curved taper, sunlit left edge, and bark fissures."""
    segs = max(2, 4 if depth >= 3 else 3)
    cx, cy = x0, y0
    ang = angle_rad
    cur_t = thickness
    pts_left: list[tuple[float, float]] = []
    pts_right: list[tuple[float, float]] = []
    pts_lit: list[tuple[float, float]] = []
    seg_len = length / segs
    for s in range(segs + 1):
        nx, ny = -math.sin(ang), math.cos(ang)
        hw = max(0.7, cur_t * 0.5)
        pts_left.append((cx + nx * hw, cy + ny * hw))
        pts_right.append((cx - nx * hw, cy - ny * hw))
        pts_lit.append((cx - nx * hw * 0.65, cy - ny * hw * 0.65))
        if s < segs:
            ang += float(rng.uniform(-curve_jitter, curve_jitter))
            cx += math.cos(ang) * seg_len
            cy += math.sin(ang) * seg_len
            cur_t *= 0.86

    poly = pts_left + list(reversed(pts_right))
    d.polygon(poly, fill=(*bark_mid, 255))
    # Dark underside / shadow side bark edge
    if thickness > 4.0:
        sh_w = max(1, int(thickness * 0.28))
        d.line(pts_left, fill=(*bark_dark, 235), width=sh_w)
        # Warm sunlit rim highlight along top/right edge
        d.line(pts_lit, fill=(*bark_lit, 210), width=max(1, int(thickness * 0.20)))
        # Subtle bark grain grooves
        for k in range(max(1, int(length / 26))):
            u = float(rng.uniform(0.15, 0.85))
            idx = min(len(pts_left) - 2, int(u * (len(pts_left) - 1)))
            gx = pts_left[idx][0] * 0.55 + pts_right[idx][0] * 0.45
            gy = pts_left[idx][1] * 0.55 + pts_right[idx][1] * 0.45
            gx2 = pts_left[idx + 1][0] * 0.55 + pts_right[idx + 1][0] * 0.45
            gy2 = pts_left[idx + 1][1] * 0.55 + pts_right[idx + 1][1] * 0.45
            d.line([(gx, gy), (gx2, gy2)], fill=(*bark_dark, 155), width=1)

    if aerial_roots and depth in (2, 3) and rng.random() < 0.48:
        rx = cx + float(rng.uniform(-6, 6))
        ry_end = min(y0 + length * 1.9, 600.0)
        d.line([(rx, cy), (rx + float(rng.uniform(-10, 10)), ry_end)], fill=(*bark_dark, 185), width=max(1, int(rng.integers(1, 4))))

    if depth <= 0 or length < 16.0:
        tips_out.append((cx, cy, max(18.0, length * 1.45)))
        return

    n_children = 2 if depth <= 2 else int(rng.integers(2, 4))
    if depth >= 3 and rng.random() < 0.55:
        tips_out.append((cx, cy, max(24.0, length * 0.85)))
    for ci in range(n_children):
        if n_children == 2:
            off = -spread if ci == 0 else spread
        else:
            off = -spread * 1.15 + (ci / max(1, n_children - 1)) * spread * 2.3
        off += float(rng.uniform(-0.16, 0.16))
        _draw_bark_branch(
            d, cx, cy, ang + off,
            length * len_decay * float(rng.uniform(0.86, 1.08)),
            max(1.6, cur_t * 0.68),
            depth - 1, rng, bark_dark, bark_mid, bark_lit, tips_out,
            spread=spread * 0.96, len_decay=len_decay, curve_jitter=curve_jitter,
            aerial_roots=aerial_roots,
        )


def _paint_leaf_clusters(
    img: Image.Image,
    tips: list[tuple[float, float, float]],
    rng: np.random.Generator,
    pal_dark: tuple[int, int, int],
    pal_mid: tuple[int, int, int],
    pal_lit: tuple[int, int, int],
    pal_rim: tuple[int, int, int],
    *,
    density: int = 24,
    leaf_rx: float = 11.0,
    leaf_ry: float = 6.0,
    fruits: tuple[int, int, int] | None = None,
) -> Image.Image:
    """Paint lush ambient-occluded dappled foliage with individual leaf blades & warm sunlight rim."""
    w, h = img.size
    shadow_l = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    mid_l = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    lit_l = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd, md, ld = ImageDraw.Draw(shadow_l), ImageDraw.Draw(mid_l), ImageDraw.Draw(lit_l)

    for tx, ty, rad in tips:
        # 1) Deep occluded inner foliage shadow leaves (bottom/lower side)
        for _ in range(int(density * 0.65)):
            a = float(rng.uniform(0, math.tau))
            r = rad * (float(rng.random()) ** 0.55)
            lx = tx + math.cos(a) * r
            ly = ty + math.sin(a) * r * 0.72 + rad * 0.14
            rx = leaf_rx * float(rng.uniform(0.75, 1.30))
            ry = leaf_ry * float(rng.uniform(0.70, 1.25))
            sd.ellipse((lx - rx, ly - ry, lx + rx, ly + ry), fill=(*pal_dark, int(rng.integers(190, 245))))

        # 2) Rich mid-tone organic leaves
        for _ in range(density):
            a = float(rng.uniform(0, math.tau))
            r = rad * (float(rng.random()) ** 0.58)
            lx = tx + math.cos(a) * r
            ly = ty + math.sin(a) * r * 0.76
            rx = leaf_rx * float(rng.uniform(0.60, 1.20))
            ry = leaf_ry * float(rng.uniform(0.55, 1.15))
            md.ellipse((lx - rx, ly - ry, lx + rx, ly + ry), fill=(*pal_mid, int(rng.integers(185, 248))))

        # 3) Sun-kissed upper-right leaves & translucent golden rim tips
        for _ in range(int(density * 0.68)):
            a = float(rng.uniform(-math.pi * 0.95, 0.25))
            r = rad * float(rng.uniform(0.15, 0.98))
            lx = tx + math.cos(a) * r + rad * 0.12
            ly = ty + math.sin(a) * r * 0.78 - rad * 0.16
            rx = leaf_rx * float(rng.uniform(0.52, 1.05))
            ry = leaf_ry * float(rng.uniform(0.48, 0.98))
            c = pal_rim if rng.random() < 0.34 else pal_lit
            ld.ellipse((lx - rx, ly - ry, lx + rx, ly + ry), fill=(*c, int(rng.integers(175, 242))))

        if fruits is not None and rng.random() < 0.45:
            for _ in range(int(rng.integers(1, 3))):
                fx = tx + float(rng.uniform(-rad * 0.55, rad * 0.55))
                fy = ty + float(rng.uniform(0.0, rad * 0.55))
                fr = float(rng.uniform(4.2, 6.2))
                ld.ellipse((fx - fr, fy - fr * 1.15, fx + fr, fy + fr * 1.15), fill=(*fruits, 255))

    # Micro atmospheric contact blur strictly on inner AO for natural depth
    shadow_l = shadow_l.filter(ImageFilter.GaussianBlur(radius=1.1))
    out = Image.alpha_composite(img, shadow_l)
    out = Image.alpha_composite(out, mid_l)
    out = Image.alpha_composite(out, lit_l)
    return out


# ---------------------------------------------------------------------------
# 1. ULTRA-DETAILED PHOTOREALISTIC TREES (10 Species!)
# ---------------------------------------------------------------------------

def _bake_broadleaf_tree(
    filename: str,
    seed: int,
    bark_dark: tuple[int, int, int],
    bark_mid: tuple[int, int, int],
    bark_lit: tuple[int, int, int],
    pal_dark: tuple[int, int, int],
    pal_mid: tuple[int, int, int],
    pal_lit: tuple[int, int, int],
    pal_rim: tuple[int, int, int],
    *,
    trunk_h: float = 155.0,
    trunk_w: float = 46.0,
    depth: int = 4,
    spread: float = 0.52,
    len_decay: float = 0.72,
    density: int = 28,
    leaf_rx: float = 11.5,
    leaf_ry: float = 6.2,
    aerial_roots: bool = False,
    fruits: tuple[int, int, int] | None = None,
) -> Path:
    rng = np.random.default_rng(seed)
    w, h = 640, 640
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Flared organic grounded roots (curved buttresses, no sharp triangle slats!)
    bx, by = w * 0.5, h - 24.0
    root_specs = [(-44, 0.2), (-24, 0.6), (0, 0.9), (24, 0.6), (46, 0.2)]
    for ro, sc in root_specs:
        d.polygon(
            [
                (bx - trunk_w * 0.45, by - 56),
                (bx + trunk_w * 0.45, by - 56),
                (bx + ro + 12 * sc + 8, by + 4),
                (bx + ro - 12 * sc - 6, by + 4),
            ],
            fill=(*bark_mid, 255),
        )
    d.ellipse((bx - 52, by - 10, bx + 52, by + 8), fill=(*bark_dark, 110))

    tips: list[tuple[float, float, float]] = []
    _draw_bark_branch(
        d, bx, by, -math.pi * 0.5 + float(rng.uniform(-0.05, 0.05)),
        trunk_h, trunk_w, depth, rng, bark_dark, bark_mid, bark_lit, tips,
        spread=spread, len_decay=len_decay, aerial_roots=aerial_roots,
    )
    img = _paint_leaf_clusters(
        img, tips, rng, pal_dark, pal_mid, pal_lit, pal_rim,
        density=density, leaf_rx=leaf_rx, leaf_ry=leaf_ry, fruits=fruits,
    )
    return _save_with_thumb(img, filename)


def _bake_pine_tree(filename: str, seed: int) -> Path:
    """Lush layered Alpine Pine / Conifer with textured rough bark & sunlit needle boughs."""
    rng = np.random.default_rng(seed)
    w, h = 520, 680
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, by = w * 0.5, h - 24.0

    # Tapered rough pine trunk
    d.polygon([(cx - 22, by), (cx - 4, 62), (cx + 4, 62), (cx + 22, by)], fill=(84, 58, 40, 255))
    d.line([(cx + 6, 66), (cx + 16, by)], fill=(124, 92, 62, 195), width=5)
    d.line([(cx - 10, 66), (cx - 18, by)], fill=(46, 30, 20, 210), width=6)

    # 16 lush overlapping evergreen conifer boughs built from dense soft needle clusters!
    tiers = 16
    for ti in range(tiers):
        u = ti / float(tiers - 1)  # 0 top -> 1 bottom
        ty = 72.0 + u * (h - 178.0)
        span = 22.0 + (u ** 0.92) * 205.0
        # Soft dark bough mass inside so tree reads rich & dense (not thin sticks!)
        bough_h = 26.0 + u * 28.0
        d.polygon(
            [(cx, ty - bough_h * 0.55), (cx + span * 0.92, ty + bough_h * 0.65),
             (cx, ty + bough_h * 0.38), (cx - span * 0.92, ty + bough_h * 0.65)],
            fill=(20, 44, 28, 225),
        )
        n_sprays = int(18 + u * 38)
        for _ in range(n_sprays):
            sx = cx + float(rng.uniform(-span, span))
            sy = ty + abs(sx - cx) * 0.24 + float(rng.uniform(-12, 16))
            rx = float(rng.uniform(9, 18)) * (0.72 + u * 0.42)
            ry = float(rng.uniform(5, 10)) * (0.72 + u * 0.42)
            c = (28, 60, 36, 238) if rng.random() < 0.5 else (44, 84, 48, 235)
            d.ellipse((sx - rx, sy - ry, sx + rx, sy + ry), fill=c)
        # Sun-kissed golden-olive outer needle tips
        for _ in range(int(n_sprays * 0.55)):
            sx = cx + float(rng.uniform(-span * 0.25, span * 0.98))
            sy = ty + abs(sx - cx) * 0.20 + float(rng.uniform(-12, 4))
            rx = float(rng.uniform(7, 14))
            ry = float(rng.uniform(4, 7))
            d.ellipse((sx - rx, sy - ry, sx + rx, sy + ry), fill=(102, 142, 74, 218))

    return _save_with_thumb(img, filename)


def _bake_palm_tree(filename: str, seed: int, *, coconut: bool = True) -> Path:
    """Photorealistic curved Sugar Palm or Coastal Coconut Palm with individual feathery leaflets."""
    rng = np.random.default_rng(seed)
    w, h = 620, 720
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    bx, by = w * 0.46, h - 24.0
    curve_dir = 1.0 if coconut else -0.45
    tx_top, ty_top = bx + curve_dir * 78.0, 185.0
    segs = 28
    ring_pts = []
    for i in range(segs + 1):
        u = i / float(segs)
        px = bx + (tx_top - bx) * (u ** 1.45)
        py = by + (ty_top - by) * u
        tw = 24.0 * (1.0 - u * 0.52) if coconut else 28.0 * (1.0 - u * 0.58)
        ring_pts.append((px, py, tw))

    for i in range(segs):
        x0, y0, w0 = ring_pts[i]
        x1, y1, w1 = ring_pts[i + 1]
        base_c = (116, 92, 68) if i % 2 == 0 else (98, 76, 56)
        lit_c = (158, 132, 98)
        sh_c = (64, 48, 34)
        d.polygon([(x0 - w0, y0), (x0 + w0, y0), (x1 + w1, y1), (x1 - w1, y1)], fill=(*base_c, 255))
        d.line([(x0 + w0 * 0.65, y0), (x1 + w1 * 0.65, y1)], fill=(*lit_c, 210), width=max(2, int(w0 * 0.35)))
        d.line([(x0 - w0 * 0.72, y0), (x1 - w1 * 0.72, y1)], fill=(*sh_c, 215), width=max(2, int(w0 * 0.35)))

    # Fruit cluster (coconuts or dark purple-brown Khmer sugar palm fruit)
    fcol = (102, 128, 52) if coconut else (62, 42, 46)
    for fi in range(5):
        fx = tx_top + float(rng.uniform(-18, 18))
        fy = ty_top + float(rng.uniform(14, 34))
        d.ellipse((fx - 10, fy - 11, fx + 10, fy + 11), fill=(*fcol, 255))
        d.ellipse((fx - 4, fy - 7, fx + 4, fy - 1), fill=(182, 198, 112, 165) if coconut else (120, 92, 96, 150))

    # Sweeping fronds with rich layered leaflets (filled iconic Khmer crown for sugar palm!)
    n_fronds = 12 if coconut else 18
    for fi in range(n_fronds):
        if coconut:
            base_ang = math.radians(-205 + (fi / float(n_fronds - 1)) * 230 + float(rng.uniform(-8, 8)))
            flen = float(rng.uniform(165, 220))
            droop = 0.78
            steps = 20
            prev = (tx_top, ty_top)
            for si in range(1, steps + 1):
                u = si / float(steps)
                ang = base_ang + droop * (u ** 1.55) * (1.0 if math.cos(base_ang) >= 0 else -1.0)
                nx = prev[0] + math.cos(ang) * (flen / steps)
                ny = prev[1] + math.sin(ang) * (flen / steps)
                d.line([prev, (nx, ny)], fill=(62, 98, 36, 255), width=max(2, int(7 * (1.0 - u * 0.65))))
                leaf_len = (58.0 * math.sin(u * math.pi) + 14.0) * (1.0 - u * 0.20)
                for side in (-1, 1):
                    la = ang + side * 1.18
                    ex = nx + math.cos(la) * leaf_len
                    ey = ny + math.sin(la) * leaf_len + 18.0 * u
                    c = (134, 178, 72, 238) if (si + fi) % 3 == 0 else ((44, 96, 36, 244) if side < 0 else (76, 134, 48, 242))
                    d.polygon([(nx, ny), (nx * 0.45 + ex * 0.55 - 3, ny * 0.45 + ey * 0.55), (ex, ey),
                               (nx * 0.45 + ex * 0.55 + 3, ny * 0.45 + ey * 0.55)], fill=c)
                prev = (nx, ny)
        else:
            # Iconic dense Khmer Sugar Palm fan crown (outer + inner overlapping fans, NO empty hole!)
            ring = 0 if fi < 10 else 1
            a_deg = (fi * 36.0 if ring == 0 else (fi - 10) * 45.0 + 18.0) + float(rng.uniform(-9, 9))
            ang = math.radians(a_deg)
            stalk_len = float(rng.uniform(76, 108)) if ring == 0 else float(rng.uniform(28, 52))
            ex = tx_top + math.cos(ang) * stalk_len
            ey = ty_top + math.sin(ang) * stalk_len * 0.85
            d.line([(tx_top, ty_top), (ex, ey)], fill=(68, 96, 40, 245), width=6 if ring == 0 else 5)
            # Fan of stiff palm blades radiating out from petiole tip
            fan_base = (28, 68, 26) if ring == 0 else (48, 96, 38)
            fan_lit = (98, 148, 54) if ring == 0 else (132, 178, 68)
            for ray in range(15):
                ra = ang + math.radians(-62 + ray * 8.8)
                rl = float(rng.uniform(52, 74)) if ring == 0 else float(rng.uniform(44, 62))
                c = fan_lit if (ray % 3 == 0 or (ey < ty_top and ray > 6)) else fan_base
                d.polygon([
                    (ex, ey),
                    (ex + math.cos(ra - 0.11) * rl * 0.65, ey + math.sin(ra - 0.11) * rl * 0.65),
                    (ex + math.cos(ra) * rl, ey + math.sin(ra) * rl),
                    (ex + math.cos(ra + 0.11) * rl * 0.65, ey + math.sin(ra + 0.11) * rl * 0.65),
                ], fill=(*c, 244))
    return _save_with_thumb(img, filename)


def _bake_willow_tree(filename: str, seed: int) -> Path:
    """Graceful riverside Weeping Willow with gnarled trunk & cascading golden-lit curtain vines."""
    rng = np.random.default_rng(seed)
    w, h = 640, 640
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    tips: list[tuple[float, float, float]] = []
    _draw_bark_branch(
        d, w * 0.5, h - 22.0, -math.pi * 0.5, 148.0, 44.0, 3, rng,
        (46, 36, 26), (88, 70, 50), (132, 108, 78), tips,
        spread=0.58, len_decay=0.76,
    )
    # Cascading willow tendrils draped down from every canopy tip
    for tx, ty, rad in tips:
        for _ in range(18):
            vx = tx + float(rng.uniform(-rad * 0.9, rad * 0.9))
            vy = ty + float(rng.uniform(-rad * 0.5, rad * 0.25))
            vlen = float(rng.uniform(110, 260))
            pts = []
            for k in range(8):
                u = k / 7.0
                pts.append((vx + math.sin(u * 3.1 + vx * 0.03) * 10.0, min(h - 14.0, vy + u * vlen)))
            c = (138, 174, 78, 220) if rng.random() < 0.35 else ((68, 112, 48, 225) if rng.random() < 0.5 else (96, 142, 62, 225))
            d.line(pts, fill=c, width=3)
            for px, py in pts[1::2]:
                d.ellipse((px - 5, py - 2, px + 5, py + 7), fill=c)
    return _save_with_thumb(img, filename)


def _bake_bamboo_grove(filename: str, seed: int) -> Path:
    """Lush segmented bamboo culms with realistic nodal rings & delicate sunlit lance leaves."""
    rng = np.random.default_rng(seed)
    w, h = 500, 680
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for ci in range(7):
        bx = 120.0 + ci * 44.0 + float(rng.uniform(-12, 12))
        lean = float(rng.uniform(-38, 38))
        bw = float(rng.uniform(8, 15))
        c_mid = (84, 128, 52) if ci % 2 == 0 else (68, 112, 44)
        c_lit = (158, 198, 96)
        c_sh = (38, 72, 28)
        segs = 11
        for s in range(segs):
            u0, u1 = s / float(segs), (s + 1) / float(segs)
            x0, y0 = bx + lean * (u0 ** 1.3), h - 14.0 - u0 * (h - 70.0)
            x1, y1 = bx + lean * (u1 ** 1.3), h - 14.0 - u1 * (h - 70.0)
            d.polygon([(x0 - bw * 0.5, y0), (x0 + bw * 0.5, y0), (x1 + bw * 0.45, y1), (x1 - bw * 0.45, y1)], fill=(*c_mid, 255))
            d.line([(x0 + bw * 0.28, y0), (x1 + bw * 0.26, y1)], fill=(*c_lit, 210), width=max(2, int(bw * 0.28)))
            d.line([(x0 - bw * 0.34, y0), (x1 - bw * 0.32, y1)], fill=(*c_sh, 210), width=max(1, int(bw * 0.22)))
            d.line([(x1 - bw * 0.62, y1), (x1 + bw * 0.62, y1)], fill=(44, 68, 30, 240), width=3)
            # Bamboo lance-leaf sprays on upper nodes
            if s >= 3:
                for _ in range(int(rng.integers(3, 6))):
                    side = -1 if rng.random() < 0.5 else 1
                    la = math.radians(side * float(rng.uniform(22, 68)) + 18)
                    ll = float(rng.uniform(34, 62))
                    mx = x1 + math.cos(la) * ll * 0.5
                    my = y1 + math.sin(la) * ll * 0.5
                    ex = x1 + math.cos(la) * ll
                    ey = y1 + math.sin(la) * ll + 14.0
                    lc = (132, 178, 76, 225) if rng.random() < 0.38 else (62, 118, 46, 235)
                    d.polygon([(x1, y1), (mx - 5, my - 4), (ex, ey), (mx + 5, my + 4)], fill=lc)
    return _save_with_thumb(img, filename)


# ---------------------------------------------------------------------------
# 2. CINEMATIC 3D PERSPECTIVE ROADS & STREETS (1280x720)
# ---------------------------------------------------------------------------

def _bake_3d_road(filename: str, style: str) -> Path:
    """True vanishing-point perspective 3D road/street scene with asphalt grain, curbs, lamps & puddles."""
    w, h = 1280, 720
    rng = np.random.default_rng({"highway": 11, "wet_rain": 22, "forest": 33, "rural_dirt": 44, "bridge": 55}.get(style, 11))
    vy = 285.0
    vx = w * 0.5

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = np.clip((yy - vy) / max(1.0, h - vy), 0.0, 1.0)
    noise_fine = _fbm_noise(h, w, rng, (4, 8, 16))
    noise_big = _fbm_noise(h, w, rng, (16, 32, 64))

    # Sky background (rich cinematic palette matching each road mood)
    arr = np.zeros((h, w, 3), dtype=np.float32)
    if style == "wet_rain":
        sky_top, sky_hor = np.array([22, 34, 58]), np.array([92, 112, 138])
        road_c = np.array([34, 38, 46])
        shoulder_c = np.array([56, 62, 72])
    elif style == "forest":
        sky_top, sky_hor = np.array([76, 118, 132]), np.array([232, 224, 178])
        road_c = np.array([68, 66, 62])
        shoulder_c = np.array([68, 96, 48])
    elif style == "rural_dirt":
        sky_top, sky_hor = np.array([98, 162, 212]), np.array([248, 214, 152])
        road_c = np.array([156, 98, 64])
        shoulder_c = np.array([116, 146, 68])
    elif style == "bridge":
        sky_top, sky_hor = np.array([46, 86, 138]), np.array([248, 186, 128])
        road_c = np.array([58, 62, 70])
        shoulder_c = np.array([36, 92, 126])
    else:  # golden sunset highway
        sky_top, sky_hor = np.array([58, 92, 146]), np.array([250, 192, 118])
        road_c = np.array([48, 52, 58])
        shoulder_c = np.array([128, 124, 86])

    sky_u = np.clip(yy / max(1.0, vy), 0.0, 1.0)[:, :, None]
    arr[:, :, :] = sky_top * (1.0 - sky_u) + sky_hor * sky_u

    # Soft horizon sun glow
    d2_sun = ((xx - vx) / 420.0) ** 2 + ((yy - (vy - 18.0)) / 180.0) ** 2
    glow = np.exp(-d2_sun * 1.9)[:, :, None]
    sun_col = np.array([165, 190, 210]) if style == "wet_rain" else np.array([255, 224, 158])
    arr = np.clip(arr + glow * (sun_col * 0.45), 0, 255)

    # Ground plane
    ground_mask = yy >= vy
    for ch in range(3):
        base_g = shoulder_c[ch] * (0.65 + 0.35 * noise_big) * (0.72 + 0.28 * t)
        arr[:, :, ch] = np.where(ground_mask, base_g, arr[:, :, ch])

    # Perspective road half-width expands linearly with t
    road_hw = 14.0 + (t ** 1.08) * 560.0
    in_road = ground_mask & (np.abs(xx - vx) <= road_hw)
    in_shoulder = ground_mask & (np.abs(xx - vx) <= road_hw * 1.14) & ~in_road

    asphalt_tex = 0.78 + 0.38 * noise_fine
    # Realistic smooth mirror reflections on wet rain asphalt (NO rainbow camouflage!)
    wet_reflect = np.zeros((h, w, 3), dtype=np.float32)
    if style == "wet_rain":
        n_smooth = gaussian_filter(_fbm_noise(h, w, rng, (24, 48, 96)), sigma=4.5)
        puddle_m = np.clip((n_smooth - 0.44) * 4.2, 0.0, 1.0) * (0.28 + 0.72 * t)
        # Reflect the cool slate-blue night sky gradient softly inside puddles!
        sky_refl_col = np.array([108.0, 134.0, 164.0], dtype=np.float32)
        for ch in range(3):
            wet_reflect[:, :, ch] = sky_refl_col[ch] * puddle_m * (0.38 + 0.24 * np.sin(yy * 0.14))
        # Subtle horizon center glow reflected along wet asphalt
        hor_glow = np.exp(-((xx - vx) / (110.0 + 260.0 * t)) ** 2) * (0.35 + 0.65 * puddle_m) * (0.6 - 0.3 * t)
        wet_reflect += hor_glow[:, :, None] * np.array([96.0, 118.0, 148.0], dtype=np.float32)

    for ch in range(3):
        r_val = road_c[ch] * asphalt_tex * (0.85 + 0.25 * (1.0 - np.abs(xx - vx) / np.maximum(1.0, road_hw)))
        if style == "wet_rain":
            r_val = np.clip(r_val * (1.0 - 0.22 * puddle_m) + wet_reflect[:, :, ch], 0, 255)
        arr[:, :, ch] = np.where(in_road, r_val, arr[:, :, ch])
        arr[:, :, ch] = np.where(in_shoulder, road_c[ch] * 0.75 + shoulder_c[ch] * 0.25, arr[:, :, ch])

    # Atmospheric vanishing-point haze
    haze = np.exp(-((yy - vy) / 82.0) ** 2)[:, :, None] * 0.48
    arr = arr * (1.0 - haze) + sky_hor * haze

    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    d = ImageDraw.Draw(img)

    # Edge stripes & dashed center lane markings in true perspective (1/z depth spacing!)
    if style != "rural_dirt":
        for side in (-1, 1):
            d.line([(vx + side * 14, vy + 2), (vx + side * 520, h)], fill=(244, 240, 224, 210), width=6)
        for z_k in range(1, 22):
            u0 = 1.0 / (z_k * 0.55 + 0.45)
            u1 = 1.0 / (z_k * 0.55 + 0.76)
            y0 = vy + (u0 ** 1.15) * (h - vy)
            y1 = vy + (u1 ** 1.15) * (h - vy)
            lw = max(1, int(2 + u0 * 12))
            col = (250, 204, 62, 235) if style == "highway" else (244, 240, 224, 225)
            d.line([(vx, y0), (vx, y1)], fill=col, width=lw)
    else:
        # Wheel ruts receding into sunset
        for side in (-1, 1):
            d.line([(vx + side * 8, vy + 4), (vx + side * 240, h)], fill=(116, 68, 42, 175), width=18)

    # Perspective streetlamp posts & glowing volumetric light streaks on wet_rain / bridge / highway
    if style in ("wet_rain", "bridge", "highway"):
        for z_k in range(1, 7):
            u = 1.0 / (z_k * 0.52 + 0.48)
            py_base = vy + (u ** 1.12) * (h - vy)
            pole_h = 34.0 + u * 235.0
            for side in (-1, 1):
                px = vx + side * (16.0 + (u ** 1.05) * 610.0)
                pw = max(2, int(2 + u * 6))
                d.line([(px, py_base), (px, py_base - pole_h)], fill=(36, 42, 52, 245), width=pw)
                arm_x = px - side * (10 + u * 36)
                d.line([(px, py_base - pole_h), (arm_x, py_base - pole_h - 4)], fill=(36, 42, 52, 245), width=max(1, pw - 1))
                # Glowing lamp bulb + halo!
                lr = 3.0 + u * 9.0
                halo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                hd = ImageDraw.Draw(halo)
                hc = (255, 222, 142) if style != "wet_rain" else (255, 232, 176)
                hd.ellipse((arm_x - lr * 4.5, py_base - pole_h - lr * 4.5, arm_x + lr * 4.5, py_base - pole_h + lr * 4.5), fill=(*hc, 95))
                if style == "wet_rain":
                    # Mirror light streak stretched down on wet asphalt!
                    hd.polygon(
                        [(arm_x - lr * 1.4, py_base + 4), (arm_x + lr * 1.4, py_base + 4),
                         (arm_x + lr * 2.8, min(h, py_base + 140 * u)), (arm_x - lr * 2.8, min(h, py_base + 140 * u))],
                        fill=(*hc, 85),
                    )
                halo = halo.filter(ImageFilter.GaussianBlur(radius=max(3, int(lr * 1.3))))
                img = Image.alpha_composite(img, halo)
                d = ImageDraw.Draw(img)
                d.ellipse((arm_x - lr, py_base - pole_h - lr, arm_x + lr, py_base - pole_h + lr), fill=(255, 250, 228, 255))

    # Bridge guard rails
    if style == "bridge":
        for side in (-1, 1):
            d.line([(vx + side * 16, vy - 2), (vx + side * 595, h - 140)], fill=(198, 206, 214, 240), width=6)
            d.line([(vx + side * 16, vy + 4), (vx + side * 595, h - 90)], fill=(142, 152, 162, 230), width=4)

    return _save_with_thumb(img, filename)


# ---------------------------------------------------------------------------
# 3. CINEMATIC GOD RAYS, VOLUMETRIC MIST, SMOKE & REFLECTIVE WATER
# ---------------------------------------------------------------------------

def _bake_god_rays(filename: str) -> Path:
    """Warm fanning perspective volumetric sunlight shafts (screen-blend RGBA PNG)."""
    w, h = 1280, 720
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    sx, sy = 220, -140
    # Fanning beams radiating outward from upper-left golden sun
    rays = [
        (-0.35, -0.14, 92), (-0.08, 0.16, 128), (0.24, 0.44, 110),
        (0.54, 0.78, 86), (0.88, 1.06, 62),
    ]
    for a0, a1, alpha in rays:
        p1 = (sx + math.sin(a0) * 1280, sy + math.cos(a0) * 1160)
        p2 = (sx + math.sin(a1) * 1280, sy + math.cos(a1) * 1160)
        d.polygon([(sx, sy), p2, p1], fill=(255, 236, 178, alpha))
    img = img.filter(ImageFilter.GaussianBlur(radius=32))
    arr = np.asarray(img, dtype=np.float32)
    yy = np.linspace(1.0, 0.08, h, dtype=np.float32)[:, None] ** 0.85
    arr[:, :, 3] *= yy
    return _save_with_thumb(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGBA"), filename)


def _bake_mist_bank(filename: str, seed: int, smoke_mode: bool = False) -> Path:
    """Silky volumetric billowing ground fog or rising cinematic smoke plume (zero gritty noise)."""
    rng = np.random.default_rng(seed)
    w, h = (720, 640) if smoke_mode else (1440, 380)
    n = _fbm_noise(h, w, rng, (48, 96, 192, 320))
    n = gaussian_filter(n, sigma=12.0 if not smoke_mode else 10.0)
    n = (n - n.min()) / max(1e-5, n.max() - n.min())
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    if smoke_mode:
        cx = w * 0.5 + np.sin(yy * 0.012) * 44.0
        spread = 48.0 + ((h - yy) / h) * 230.0
        env = np.exp(-((xx - cx) / spread) ** 2) * np.clip(yy / (h * 0.25), 0, 1) * np.clip((h - yy) / (h * 0.14), 0, 1)
        alpha = np.clip((n ** 1.05) * env * 255.0, 0, 195)
        col = np.array([218, 224, 232], dtype=np.float32)
        rim = np.clip((xx - (cx - spread * 0.25)) / np.maximum(1.0, spread), 0, 1)[:, :, None]
        rgb = np.clip(col * 0.78 + rim * np.array([58, 52, 44]), 0, 255)
    else:
        env = (np.sin(np.clip(yy / h, 0, 1) * math.pi) ** 1.45) * (np.sin(np.clip(xx / w, 0, 1) * math.pi) ** 0.75)
        alpha = np.clip((n ** 1.08) * env * 230.0, 0, 175)
        rgb = np.ones((h, w, 3), dtype=np.float32) * np.array([242, 246, 250], dtype=np.float32)
    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[:, :, :3] = rgb.astype(np.uint8)
    out[:, :, 3] = alpha.astype(np.uint8)
    return _save_with_thumb(Image.fromarray(out, mode="RGBA"), filename)


def _bake_reflective_water(filename: str, seed: int, puddle: bool = False) -> Path:
    """Glossy mirror-reflective water plane with sunlit sky shimmer & silky rippling highlights."""
    rng = np.random.default_rng(seed)
    w, h = (640, 260) if puddle else (1280, 320)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = yy / max(1.0, float(h - 1))
    n_wave = gaussian_filter(_fbm_noise(h, w, rng, (24, 48, 96)), sigma=4.0)
    rip = np.sin(yy * (0.26 - 0.12 * t) + n_wave * 5.0) * 0.5 + 0.5

    # Sky-to-deep-teal mirror reflection gradient
    c_far = np.array([178, 218, 238], dtype=np.float32)
    c_near = np.array([22, 68, 92], dtype=np.float32)
    rgb = c_far * (1.0 - t[:, :, None] ** 0.78) + c_near * (t[:, :, None] ** 0.78)

    # Shimmering golden sun reflection path down center
    sun_x = w * 0.52 + np.sin(yy * 0.11 + n_wave * 3.5) * (10.0 + 36.0 * t)
    sun_col = np.exp(-((xx - sun_x) / (28.0 + 86.0 * t)) ** 2) * (0.35 + 0.65 * rip)
    sparkle = (rip > 0.87) * np.exp(-((xx - w * 0.52) / (110.0 + 180.0 * t)) ** 2)
    rgb = np.clip(
        rgb + sun_col[:, :, None] * np.array([155, 132, 92]) + sparkle[:, :, None] * np.array([255, 248, 224]) * 0.55,
        0, 255,
    )
    rgb = np.clip(rgb * (0.85 + 0.22 * rip[:, :, None]), 0, 255)

    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[:, :, :3] = rgb.astype(np.uint8)
    if puddle:
        rx, ry = w * 0.43, h * 0.39
        dist = ((xx - w * 0.5) / rx) ** 2 + ((yy - h * 0.5) / ry) ** 2 + (n_wave - 0.5) * 0.28
        alpha = np.clip((1.0 - dist) * 3.8, 0.0, 1.0) * 218.0
        alpha = gaussian_filter(alpha, sigma=2.2)
        out[:, :, 3] = np.clip(alpha, 0, 225).astype(np.uint8)
    else:
        edge = np.clip(yy / 18.0, 0.0, 1.0)
        out[:, :, 3] = (edge * 245.0).astype(np.uint8)
    return _save_with_thumb(Image.fromarray(out, mode="RGBA"), filename)


def _bake_ripple_frame(filename: str, u: float) -> Path:
    """One glossy water ripple ring animation frame (expanding concentric caustic rings)."""
    w, h = 420, 180
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = (xx - w * 0.5) / 1.0
    dy = (yy - h * 0.5) / 0.38
    dist = np.sqrt(dx * dx + dy * dy)
    img = np.zeros((h, w, 4), dtype=np.float32)
    for k in range(3):
        phase = (u + k / 3.0) % 1.0
        rad = 18.0 + phase * 170.0
        ring = np.exp(-((dist - rad) / 7.5) ** 2) * (1.0 - phase) ** 1.1
        trough = np.exp(-((dist - (rad - 8.0)) / 6.0) ** 2) * (1.0 - phase) ** 1.2
        img[:, :, 0] += ring * 235.0 + trough * 24.0
        img[:, :, 1] += ring * 248.0 + trough * 64.0
        img[:, :, 2] += ring * 255.0 + trough * 88.0
        img[:, :, 3] += (ring * 230.0 + trough * 95.0)
    out = np.clip(img, 0, 255).astype(np.uint8)
    return _save_with_thumb(Image.fromarray(out, mode="RGBA"), filename)


def _bake_splash_frame(filename: str, u: float) -> Path:
    """Glossy volumetric liquid splash burst with curved jets, glistening droplets & fine mist."""
    w, h = 420, 320
    spray = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(spray)
    crisp = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cd = ImageDraw.Draw(crisp)
    cx, cy = w * 0.5, h - 56.0

    # Concentric glassy ripple rings
    for rk in range(2):
        ur = min(1.0, max(0.0, u - rk * 0.16))
        rrx, rry = 22.0 + ur * 165.0, 8.0 + ur * 44.0
        op_r = int(max(0, (1.0 - ur * 0.78) * 210))
        cd.ellipse((cx - rrx, cy - rry, cx + rrx, cy + rry), outline=(228, 248, 255, op_r), width=max(2, int(6 * (1.0 - ur * 0.55))))

    # Graceful curved arcing water jets radiating from impact center (NO sharp zigzag wall!)
    rng = np.random.default_rng(707)
    for ji in range(16):
        ang_deg = -160.0 + (ji / 15.0) * 140.0 + float(rng.uniform(-6, 6))
        rad_a = math.radians(ang_deg)
        speed = float(rng.uniform(135.0, 225.0))
        vx, vy = math.cos(rad_a) * speed, math.sin(rad_a) * speed
        jet_pts = []
        for s in range(7):
            us = max(0.0, u - s * 0.045)
            jx = cx + vx * us * 0.85
            jy = cy + vy * us * 0.92 + 230.0 * (us * us)
            jet_pts.append((jx, min(cy + 14.0, jy)))
        al = int(205 * max(0.0, 1.0 - u * 0.65))
        sd.line(jet_pts, fill=(195, 236, 252, int(al * 0.62)), width=max(3, int(11 * (1.0 - u * 0.45))))
        cd.line(jet_pts[:4], fill=(255, 255, 255, al), width=max(1, int(4 * (1.0 - u * 0.5))))

    # Glistening airborne teardrop beads + soft spray mist
    for _ in range(36):
        vx = float(rng.uniform(-165, 165))
        vy = float(rng.uniform(-215, -75))
        rad = float(rng.uniform(2.0, 7.2)) * (1.0 - u * 0.35)
        px = cx + vx * u * 1.12
        py = cy + vy * u + 235.0 * (u * u)
        if py <= cy + 16.0:
            al = int(238 * max(0.0, 1.0 - u * 0.65))
            cd.ellipse((px - rad, py - rad * 1.25, px + rad, py + rad * 1.15), fill=(218, 248, 255, al))
            cd.ellipse((px - rad * 0.4, py - rad * 0.6, px + rad * 0.1, py), fill=(255, 255, 255, al))

    spray = spray.filter(ImageFilter.GaussianBlur(radius=4.5))
    return _save_with_thumb(Image.alpha_composite(spray, crisp), filename)


# ---------------------------------------------------------------------------
# Lazy disk cache + ready-to-insert Studio Layer factories
# ---------------------------------------------------------------------------

def ensure_asset(filename: str, baker: Callable[[], Path]) -> Path:
    path = CINEMATIC_ASSET_DIR / filename
    if not path.exists() or path.stat().st_size < 1024:
        return baker()
    return path


def get_thumb_path(filename: str) -> Path:
    return THUMB_DIR / filename


def _img_layer(name: str, path: Path, w: float, h: float, x: float, y: float, *, blend: str = "normal", sway: float = 0.0) -> ImageLayer:
    lyr = ImageLayer(name=name, image_path=str(path), width=w, height=h)
    lyr.origin_x = w * 0.5
    lyr.origin_y = h * 0.90 if "Tree" in name or "Palm" in name or "Pine" in name or "Willow" in name or "Bamboo" in name else h * 0.5
    lyr.tracks["x"].default_value = x - lyr.origin_x
    lyr.tracks["y"].default_value = y - lyr.origin_y
    lyr.blend_mode = blend
    if sway > 0.01:
        lyr.tracks["rotation"].set_keyframe(0, -sway, InterpolationType.SMOOTH)
        lyr.tracks["rotation"].set_keyframe(52, sway, InterpolationType.SMOOTH)
        lyr.tracks["rotation"].loop_mode = "pingpong"
    return lyr


def build_cinematic_entries(cx: float, cy: float) -> list[tuple[str, str, str, Callable[[], Layer]]]:
    """Return `(key, label, thumb_filename, factory)` for 11 pure VectorLayer trees + roads, FX & water."""
    from src.core.presets.cinematic_trees_vector import build_all_vector_tree_entries
    return [
        # --- 11 Ultra-Detailed 100% Vector Trees (zero pixelation at any zoom!) ---
        *build_all_vector_tree_entries(cx, cy),

        # --- 5 Cinematic 3D Perspective Roads ---
        ("cine_road_highway", "🛣️ 3D Sunset Highway (ផ្លូវហាយវ៉េ 3D)", "road_3d_highway.png",
         lambda: _img_layer("🛣️ 3D Sunset Highway", ensure_asset("road_3d_highway.png", lambda: _bake_3d_road("road_3d_highway.png", "highway")), 1280, 720, cx, cy * 0.78)),
        ("cine_road_wet_rain", "🌧️ 3D Wet Rain Street (ផ្លូវភ្លៀងចាំងឆ្លុះ)", "road_3d_wet.png",
         lambda: _img_layer("🌧️ 3D Wet Rain Street", ensure_asset("road_3d_wet.png", lambda: _bake_3d_road("road_3d_wet.png", "wet_rain")), 1280, 720, cx, cy * 0.78)),
        ("cine_road_forest", "🌲 3D Forest Road (ផ្លូវក្នុងព្រៃ 3D)", "road_3d_forest.png",
         lambda: _img_layer("🌲 3D Forest Road", ensure_asset("road_3d_forest.png", lambda: _bake_3d_road("road_3d_forest.png", "forest")), 1280, 720, cx, cy * 0.78)),
        ("cine_road_rural", "🏜️ 3D Rural Dirt Road (ផ្លូវដីក្រហម 3D)", "road_3d_rural.png",
         lambda: _img_layer("🏜️ 3D Rural Dirt Road", ensure_asset("road_3d_rural.png", lambda: _bake_3d_road("road_3d_rural.png", "rural_dirt")), 1280, 720, cx, cy * 0.78)),
        ("cine_road_bridge", "🌉 3D Coastal Bridge (ស្ពានកាត់សមុទ្រ 3D)", "road_3d_bridge.png",
         lambda: _img_layer("🌉 3D Coastal Bridge", ensure_asset("road_3d_bridge.png", lambda: _bake_3d_road("road_3d_bridge.png", "bridge")), 1280, 720, cx, cy * 0.78)),

        # --- Cinematic Volumetric Light Rays, Mist & Smoke ---
        ("cine_fx_godrays", "☀️ God Rays (ពន្លឺចាំង Cinematic)", "fx_god_rays.png",
         lambda: _img_layer("☀️ Cinematic God Rays", ensure_asset("fx_god_rays.png", lambda: _bake_god_rays("fx_god_rays.png")), 1280, 720, cx, cy * 0.78, blend="screen")),
        ("cine_fx_mist", "🌫️ Volumetric Mist (អ័ព្ទរសាត់)", "fx_mist_bank.png",
         lambda: _make_drifting_mist(cx, cy * 1.05, smoke=False)),
        ("cine_fx_smoke", "💨 Cinematic Smoke Plume (ផ្សែងក្រាស់)", "fx_smoke_plume.png",
         lambda: _make_drifting_mist(cx, cy * 0.72, smoke=True)),
        ("cine_fx_spotlight", "💡 Cinema Volumetric Light (ភ្លើងពន្លឺចាំង)", "fx_god_rays.png",
         lambda: _make_cinema_light(cx, cy * 0.5)),
        ("cine_fx_dust", "✨ Golden Dust Motes (លំអងពន្លឺ)", "fx_god_rays.png",
         lambda: _make_dust_particles(cx, cy * 0.75)),

        # --- Lifelike Reflective, Rippling & Splashing Water ---
        ("cine_water_mirror", "🌊 Reflective Mirror Lake (ទឹកចាំងឆ្លុះ)", "water_mirror.png",
         lambda: _img_layer("🌊 Reflective Mirror Lake", ensure_asset("water_mirror.png", lambda: _bake_reflective_water("water_mirror.png", 202, puddle=False)), 1280, 320, cx, cy * 1.24)),
        ("cine_water_puddle", "💧 Reflective Road Puddle (ថ្លុកទឹកចាំងឆ្លុះ)", "water_puddle.png",
         lambda: _img_layer("💧 Reflective Road Puddle", ensure_asset("water_puddle.png", lambda: _bake_reflective_water("water_puddle.png", 203, puddle=True)), 640, 260, cx, cy * 1.15)),
        ("cine_water_ripples", "〰️ Rippling Water Rings (រលកទឹករង្ញី)", "water_ripple_04.png",
         lambda: _make_ripple_switch(cx, cy * 1.15)),
        ("cine_water_splash", "💦 Realistic Water Splash (ទឹកខ្ទាត)", "water_splash_04.png",
         lambda: _make_splash_switch(cx, cy * 1.08)),
    ]


def _make_drifting_mist(cx: float, cy: float, *, smoke: bool) -> ImageLayer:
    fn = "fx_smoke_plume.png" if smoke else "fx_mist_bank.png"
    p = ensure_asset(fn, lambda: _bake_mist_bank(fn, 303 if smoke else 302, smoke_mode=smoke))
    w, h = (720.0, 640.0) if smoke else (1440.0, 380.0)
    lyr = ImageLayer(name="💨 Cinematic Smoke Plume" if smoke else "🌫️ Volumetric Mist Bank", image_path=str(p), width=w, height=h)
    lyr.tracks["x"].default_value = cx - w * 0.5
    lyr.tracks["y"].default_value = cy - h * 0.5
    lyr.tracks["x"].set_keyframe(0, cx - w * 0.5 - 70.0, InterpolationType.SMOOTH)
    lyr.tracks["x"].set_keyframe(120, cx - w * 0.5 + 70.0, InterpolationType.SMOOTH)
    lyr.tracks["x"].loop_mode = "pingpong"
    return lyr


def _make_cinema_light(cx: float, cy: float) -> LightLayer:
    lt = LightLayer(
        name="💡 Cinema God-Ray Spotlight",
        light_style="god_rays",
        light_color="#FFE29A",
        ambient_color="#0D182E",
        ambient_darkness=0.52,
        radius=520.0,
        intensity=1.05,
        cone_angle=72.0,
        direction_deg=55.0,
        softness=0.78,
        edge_blur=24.0,
        volumetric_rays=11,
        light_z=220.0,
        flicker=0.06,
    )
    lt.light_x = cx - 260.0
    lt.light_y = max(40.0, cy - 180.0)
    return lt


def _make_dust_particles(cx: float, cy: float) -> ParticleLayer:
    p = ParticleLayer(
        name="✨ Golden Dust Motes",
        particle_preset="sparkles",
        particle_count=65,
        direction=-15.0,
        spread=120.0,
        gravity=-0.02,
        velocity=1.8,
        particle_size=4.5,
        color_start="#FFF7CC",
        color_end="#F5B951",
        emitter_width=1180.0,
        emitter_height=520.0,
        evenly_spaced=True,
        randomize_phase=True,
    )
    p.tracks["x"].default_value = cx - 590.0
    p.tracks["y"].default_value = cy - 260.0
    return p


def _make_ripple_switch(cx: float, cy: float) -> SwitchLayer:
    sw = SwitchLayer(name="〰️ Water Ripples (Animated)")
    for i in range(10):
        fn = f"water_ripple_{i:02d}.png"
        u = i / 10.0
        p = ensure_asset(fn, lambda _fn=fn, _u=u: _bake_ripple_frame(_fn, _u))
        child = ImageLayer(name=f"Ripple_{i:02d}", image_path=str(p), width=420, height=180)
        sw.children.append(child)
        sw.active_child_track.set_keyframe(i * 3, child.id, InterpolationType.STEP)
    sw.active_child_track.loop_mode = "cycle"
    sw.tracks["x"].default_value = cx - 210.0
    sw.tracks["y"].default_value = cy - 90.0
    return sw


def _make_splash_switch(cx: float, cy: float) -> SwitchLayer:
    sw = SwitchLayer(name="💦 Realistic Water Splash (Animated)")
    for i in range(10):
        fn = f"water_splash_{i:02d}.png"
        u = i / 9.0
        p = ensure_asset(fn, lambda _fn=fn, _u=u: _bake_splash_frame(_fn, _u))
        child = ImageLayer(name=f"Splash_{i:02d}", image_path=str(p), width=420, height=320)
        sw.children.append(child)
        sw.active_child_track.set_keyframe(i * 2, child.id, InterpolationType.STEP)
    sw.active_child_track.loop_mode = "cycle"
    sw.tracks["x"].default_value = cx - 210.0
    sw.tracks["y"].default_value = cy - 220.0
    return sw


def bake_all_cinematic_assets() -> list[Path]:
    """Pre-bake all cinematic trees, 3D roads, god rays, mist/smoke, and reflective water PNGs."""
    created: list[Path] = []
    specs = [
        ("tree_banyan.png", lambda: _bake_broadleaf_tree("tree_banyan.png", 101, (48, 34, 24), (86, 62, 44), (132, 102, 74), (24, 52, 26), (48, 92, 40), (88, 138, 56), (146, 184, 78), trunk_h=150, trunk_w=54, depth=4, spread=0.58, density=30, aerial_roots=True)),
        ("tree_mango.png", lambda: _bake_broadleaf_tree("tree_mango.png", 102, (52, 36, 24), (92, 66, 44), (138, 108, 76), (26, 62, 28), (52, 112, 42), (96, 156, 56), (156, 198, 76), trunk_h=142, trunk_w=46, depth=4, spread=0.54, density=32, fruits=(242, 194, 48))),
        ("tree_oak.png", lambda: _bake_broadleaf_tree("tree_oak.png", 103, (44, 32, 22), (82, 60, 42), (124, 96, 70), (30, 56, 28), (62, 104, 44), (112, 148, 62), (168, 194, 86), trunk_h=156, trunk_w=50, depth=4, spread=0.52, density=30)),
        ("tree_sakura.png", lambda: _bake_broadleaf_tree("tree_sakura.png", 104, (44, 30, 30), (78, 56, 52), (122, 92, 84), (184, 106, 134), (236, 162, 186), (252, 206, 220), (255, 238, 242), trunk_h=148, trunk_w=40, depth=4, spread=0.58, density=34, leaf_rx=10.5, leaf_ry=8.0)),
        ("tree_maple.png", lambda: _bake_broadleaf_tree("tree_maple.png", 105, (48, 30, 22), (86, 58, 40), (132, 92, 64), (126, 36, 22), (192, 74, 28), (236, 134, 38), (252, 198, 68), trunk_h=152, trunk_w=44, depth=4, spread=0.54, density=32)),
        ("tree_acacia.png", lambda: _bake_broadleaf_tree("tree_acacia.png", 106, (44, 32, 22), (76, 56, 38), (126, 98, 66), (42, 54, 24), (78, 92, 34), (124, 138, 48), (186, 188, 76), trunk_h=150, trunk_w=36, depth=4, spread=0.52, len_decay=0.68, density=26, leaf_rx=13.0, leaf_ry=5.0)),
        ("tree_pine.png", lambda: _bake_pine_tree("tree_pine.png", 107)),
        ("tree_coconut.png", lambda: _bake_palm_tree("tree_coconut.png", 108, coconut=True)),
        ("tree_sugar_palm.png", lambda: _bake_palm_tree("tree_sugar_palm.png", 109, coconut=False)),
        ("tree_willow.png", lambda: _bake_willow_tree("tree_willow.png", 110)),
        ("tree_bamboo.png", lambda: _bake_bamboo_grove("tree_bamboo.png", 111)),
        ("road_3d_highway.png", lambda: _bake_3d_road("road_3d_highway.png", "highway")),
        ("road_3d_wet.png", lambda: _bake_3d_road("road_3d_wet.png", "wet_rain")),
        ("road_3d_forest.png", lambda: _bake_3d_road("road_3d_forest.png", "forest")),
        ("road_3d_rural.png", lambda: _bake_3d_road("road_3d_rural.png", "rural_dirt")),
        ("road_3d_bridge.png", lambda: _bake_3d_road("road_3d_bridge.png", "bridge")),
        ("fx_god_rays.png", lambda: _bake_god_rays("fx_god_rays.png")),
        ("fx_mist_bank.png", lambda: _bake_mist_bank("fx_mist_bank.png", 302, smoke_mode=False)),
        ("fx_smoke_plume.png", lambda: _bake_mist_bank("fx_smoke_plume.png", 303, smoke_mode=True)),
        ("water_mirror.png", lambda: _bake_reflective_water("water_mirror.png", 202, puddle=False)),
        ("water_puddle.png", lambda: _bake_reflective_water("water_puddle.png", 203, puddle=True)),
    ]
    for fn, fn_bake in specs:
        created.append(ensure_asset(fn, fn_bake))
    for i in range(10):
        fn_r = f"water_ripple_{i:02d}.png"
        created.append(ensure_asset(fn_r, lambda _fn=fn_r, _u=i / 10.0: _bake_ripple_frame(_fn, _u)))
        fn_s = f"water_splash_{i:02d}.png"
        created.append(ensure_asset(fn_s, lambda _fn=fn_s, _u=i / 9.0: _bake_splash_frame(_fn, _u)))
    return created
