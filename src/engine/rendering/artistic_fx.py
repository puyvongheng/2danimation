"""Procedural artistic surface styles and film/grain noise for Layer Style FX.

Provides pure NumPy (plus optional SciPy) premultiplied-ARGB32-safe texture
synthesis with a small LRU tile bank so characters and groups can take on
rough paper, canvas weave, pencil sketch, crosshatch ink, watercolor wash,
oil impasto, comic halftone, charcoal, vintage film, posterize, stipple,
woodcut, and retro pixel looks at interactive frame rates.
"""
from __future__ import annotations

from collections import OrderedDict
import math

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

# Single source of truth for UI dropdowns, tooltips, presets, and validation.
# Tuple: (style_id, label_en, label_km, default_strength, default_scale)
ART_STYLE_CATALOG: tuple[tuple[str, str, str, float, float], ...] = (
    ("none", "None", "គ្មាន", 0.0, 1.0),
    ("rough_paper", "Rough Paper / Grit", "ក្រដាសគ្រើម", 0.72, 1.0),
    ("canvas", "Canvas Weave", "ក្រណាត់គំនូរ", 0.70, 1.0),
    ("sketch", "Pencil Sketch", "គំនូរខ្មៅដៃ", 0.80, 1.0),
    ("crosshatch", "Crosshatch Ink", "គំនូរប៊ិចកាត់", 0.82, 1.0),
    ("watercolor", "Watercolor Wash", "ពណ៌ទឹក", 0.76, 1.1),
    ("oil_paint", "Oil Impasto", "គំនូរប្រេង", 0.78, 1.0),
    ("halftone", "Comic Halftone", "កូមិកចំណុច", 0.75, 1.0),
    ("charcoal", "Charcoal / Chalk", "ធ្យូង / ដីស", 0.80, 1.0),
    ("vintage", "Vintage Film", "ហ្វីលចាស់", 0.72, 1.0),
    ("posterize", "Posterize / Pop", "ប៉ូស្ទ័រ / ស៊ែល", 0.85, 1.0),
    ("stipple", "Stipple Ink", "ចំណុចទឹកថ្នាំ", 0.78, 1.0),
    ("woodcut", "Woodcut Engraving", "ចម្លាក់ឈើ", 0.82, 1.0),
    ("pixelate", "Pixel / Retro", "ភីកសែល", 1.0, 1.2),
)

ART_STYLE_IDS: frozenset[str] = frozenset(row[0] for row in ART_STYLE_CATALOG)

# Small bounded tile cache: (kind, seed_bucket) -> float32 HxW array
_TILE_CACHE: OrderedDict[tuple[str, int], np.ndarray] = OrderedDict()
_TILE_CACHE_MAX = 48
_TILE_SIZE = 256


def _get_tile(kind: str, seed: int = 0) -> np.ndarray:
    """Return a seamless 256x256 float32 procedural texture tile in [0, 1]."""
    sb = int(seed) & 0xFFFF
    key = (kind, sb)
    cached = _TILE_CACHE.get(key)
    if cached is not None:
        _TILE_CACHE.move_to_end(key)
        return cached

    n = _TILE_SIZE
    rng = np.random.default_rng(sb * 7919 + sum(ord(c) for c in kind) * 131)

    if kind == "paper":
        fine = rng.random((n, n), dtype=np.float32)
        med = _smooth_wrap(_upsample_tile(rng.random((n // 4, n // 4), dtype=np.float32), n), 1.4)
        coarse = _smooth_wrap(_upsample_tile(rng.random((n // 16, n // 16), dtype=np.float32), n), 3.0)
        # Sparse tiny organic paper fibers
        fibers = np.zeros((n, n), dtype=np.float32)
        yy, xx = np.indices((n, n), dtype=np.float32)
        for _ in range(36):
            x0 = float(rng.uniform(0, n))
            y0 = float(rng.uniform(0, n))
            ang = float(rng.uniform(0, math.tau))
            flen = float(rng.uniform(6.0, 22.0))
            dx = np.sin(ang) * (xx - x0) - np.cos(ang) * (yy - y0)
            along = np.cos(ang) * (xx - x0) + np.sin(ang) * (yy - y0)
            mask = (np.abs(dx) < 0.7) & (along >= 0.0) & (along <= flen)
            fibers[mask] += float(rng.uniform(0.18, 0.42))
        tile = 0.46 * fine + 0.32 * med + 0.22 * coarse - np.clip(fibers, 0.0, 0.35) * 0.45
        tile = _normalize01(tile)
    elif kind == "canvas":
        yy, xx = np.indices((n, n), dtype=np.float32)
        period = 8.0
        warp = 0.5 + 0.5 * np.sin((xx / period) * math.tau)
        weft = 0.5 + 0.5 * np.sin((yy / period) * math.tau)
        # Plain weave alternation so threads visibly cross over/under
        alt_x = ((xx // period).astype(np.int32) + (yy // period).astype(np.int32)) & 1
        weave = np.where(alt_x == 0, 0.65 * warp + 0.35 * weft, 0.35 * warp + 0.65 * weft).astype(np.float32)
        jitter = _smooth_wrap(rng.random((n, n), dtype=np.float32), 1.0)
        tile = _normalize01(0.76 * weave + 0.24 * jitter)
    elif kind == "brush_diag":
        raw = rng.random((n, n), dtype=np.float32)
        # Stretch noise diagonally using rolling shift average (fast & wrap-safe)
        acc = np.zeros_like(raw)
        for k in range(-9, 10):
            acc += np.roll(np.roll(raw, k, axis=0), k, axis=1)
        tile = _normalize01(acc / 19.0)
    elif kind == "brush_cross":
        raw = rng.random((n, n), dtype=np.float32)
        acc = np.zeros_like(raw)
        for k in range(-8, 9):
            acc += np.roll(np.roll(raw, k, axis=0), -k, axis=1)
        tile = _normalize01(acc / 17.0)
    elif kind == "granulation":
        c1 = _smooth_wrap(_upsample_tile(rng.random((n // 8, n // 8), dtype=np.float32), n), 2.5)
        c2 = _smooth_wrap(_upsample_tile(rng.random((n // 32, n // 32), dtype=np.float32), n), 6.0)
        fine = rng.random((n, n), dtype=np.float32)
        tile = _normalize01(0.45 * c2 + 0.35 * c1 + 0.20 * fine)
    elif kind == "stipple":
        raw = rng.random((n, n), dtype=np.float32)
        soft = _smooth_wrap(raw, 0.7)
        # High-frequency thresholdable dot distribution
        tile = _normalize01(0.75 * raw + 0.25 * (1.0 - soft))
    elif kind == "charcoal":
        fine = rng.random((n, n), dtype=np.float32)
        grain = _upsample_tile(rng.random((n // 2, n // 2), dtype=np.float32), n)
        acc = np.zeros_like(fine)
        for k in range(-4, 5):
            acc += np.roll(np.roll(grain, k, axis=0), k, axis=1)
        tile = _normalize01(0.55 * fine + 0.45 * (acc / 9.0))
    else:
        tile = rng.random((n, n), dtype=np.float32)

    _TILE_CACHE[key] = tile
    while len(_TILE_CACHE) > _TILE_CACHE_MAX:
        _TILE_CACHE.popitem(last=False)
    return tile


def _normalize01(arr: np.ndarray) -> np.ndarray:
    lo = float(arr.min())
    hi = float(arr.max())
    if hi - lo < 1e-6:
        return np.full_like(arr, 0.5, dtype=np.float32)
    return ((arr - lo) / (hi - lo)).astype(np.float32)


def _upsample_tile(small: np.ndarray, target: int) -> np.ndarray:
    sh, sw = small.shape
    ys = (np.arange(target, dtype=np.int32) * sh) // target
    xs = (np.arange(target, dtype=np.int32) * sw) // target
    return small[ys[:, None], xs[None, :]]


def _smooth_wrap(arr: np.ndarray, sigma: float) -> np.ndarray:
    if sigma <= 0.1:
        return arr
    try:
        from scipy.ndimage import gaussian_filter  # type: ignore

        return gaussian_filter(arr, sigma=float(sigma), mode="wrap").astype(np.float32)
    except Exception:
        # Lightweight pure-NumPy 3x3 wrap blur fallback
        out = arr.copy()
        for _ in range(max(1, int(round(sigma)))):
            out = (
                out * 0.4
                + (np.roll(out, 1, 0) + np.roll(out, -1, 0) + np.roll(out, 1, 1) + np.roll(out, -1, 1)) * 0.15
            )
        return out.astype(np.float32)


def _sample_tiled(tile: np.ndarray, h: int, w: int, scale: float) -> np.ndarray:
    """Bilinearly sample *tile* seamlessly across an (*h*, *w*) canvas at *scale*."""
    s = max(0.35, min(4.0, float(scale)))
    th, tw = tile.shape
    yf = (np.arange(h, dtype=np.float32) / s) % th
    xf = (np.arange(w, dtype=np.float32) / s) % tw
    y0 = np.floor(yf).astype(np.int32)
    x0 = np.floor(xf).astype(np.int32)
    y1 = (y0 + 1) % th
    x1 = (x0 + 1) % tw
    wy = (yf - y0)[:, None]
    wx = (xf - x0)[None, :]
    t00 = tile[y0[:, None], x0[None, :]]
    t01 = tile[y0[:, None], x1[None, :]]
    t10 = tile[y1[:, None], x0[None, :]]
    t11 = tile[y1[:, None], x1[None, :]]
    top = t00 * (1.0 - wx) + t01 * wx
    bot = t10 * (1.0 - wx) + t11 * wx
    return (top * (1.0 - wy) + bot * wy).astype(np.float32)


def _edge_strength(lum: np.ndarray) -> np.ndarray:
    """Fast edge contour detector in [0, 1] from luminance array."""
    gx = np.abs(np.roll(lum, -1, axis=1) - np.roll(lum, 1, axis=1))
    gy = np.abs(np.roll(lum, -1, axis=0) - np.roll(lum, 1, axis=0))
    mag = np.sqrt(gx * gx + gy * gy)
    mag[0, :] = 0.0
    mag[-1, :] = 0.0
    mag[:, 0] = 0.0
    mag[:, -1] = 0.0
    return np.clip(mag * 3.4, 0.0, 1.0).astype(np.float32)


def _blur_rgb(rgb: np.ndarray, sigma: float) -> np.ndarray:
    if sigma <= 0.25:
        return rgb
    try:
        from scipy.ndimage import gaussian_filter  # type: ignore

        return gaussian_filter(rgb, sigma=(float(sigma), float(sigma), 0.0), mode="nearest").astype(np.float32)
    except Exception:
        out = rgb.copy()
        out = (
            out * 0.4
            + (np.roll(out, 1, 0) + np.roll(out, -1, 0) + np.roll(out, 1, 1) + np.roll(out, -1, 1)) * 0.15
        )
        return out.astype(np.float32)


def apply_comp_noise_qimage(img: QImage, amount: int, seed: int = 0, color_noise: bool = False) -> QImage:
    """Apply deterministic luminance or RGB color grain onto visible pixels (premultiplied ARGB32-safe)."""
    amt = max(0, min(255, int(amount)))
    if amt <= 0 or img.isNull():
        return img
    pre = img if img.format() == QImage.Format.Format_ARGB32_Premultiplied else img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    w, h = pre.width(), pre.height()
    if w <= 0 or h <= 0:
        return img
    stride = pre.bytesPerLine() // 4
    arr = np.frombuffer(pre.constBits(), dtype=np.uint8, count=h * stride * 4).reshape((h, stride, 4))[:, :w, :].copy()
    alpha = arr[:, :, 3]
    mask = alpha > 0
    if not np.any(mask):
        return pre
    rng = np.random.default_rng(int(seed) & 0xFFFFFFFF)
    alpha_i16 = alpha[mask].astype(np.int16)
    if color_noise:
        deltas = rng.integers(-amt, amt + 1, size=(h, w, 3), dtype=np.int16)
        for ch in (0, 1, 2):
            scaled_d = (deltas[:, :, ch][mask] * alpha_i16) // 255
            vals = arr[:, :, ch][mask].astype(np.int16) + scaled_d
            arr[:, :, ch][mask] = np.clip(vals, 0, alpha_i16).astype(np.uint8)
    else:
        delta = rng.integers(-amt, amt + 1, size=(h, w), dtype=np.int16)
        scaled_d = (delta[mask] * alpha_i16) // 255
        for ch in (0, 1, 2):
            vals = arr[:, :, ch][mask].astype(np.int16) + scaled_d
            arr[:, :, ch][mask] = np.clip(vals, 0, alpha_i16).astype(np.uint8)
    return QImage(arr.data, w, h, w * 4, QImage.Format.Format_ARGB32_Premultiplied).copy()


def apply_art_style_qimage(
    img: QImage,
    style: str,
    strength: float = 0.72,
    scale: float = 1.0,
    seed: int = 0,
) -> QImage:
    """Apply an artistic surface/drawing style to *img* while preserving alpha silhouette."""
    st = str(style or "none").lower().strip()
    amt = max(0.0, min(1.0, float(strength)))
    if st in ("", "none") or amt <= 0.01 or img.isNull():
        return img
    sc = max(0.4, min(3.0, float(scale)))
    w, h = img.width(), img.height()
    if w < 2 or h < 2:
        return img

    if st == "pixelate":
        # Standalone retro pixelation controlled by texture scale
        block = max(2, int(round(sc * 4.5)))
        sw = max(1, int(round(w / float(block))))
        sh = max(1, int(round(h / float(block))))
        small = img.scaled(sw, sh, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)
        pix = small.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)
        if amt >= 0.99:
            return pix
        pre0 = img if img.format() == QImage.Format.Format_ARGB32_Premultiplied else img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        pre1 = pix if pix.format() == QImage.Format.Format_ARGB32_Premultiplied else pix.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        st0 = pre0.bytesPerLine() // 4
        st1 = pre1.bytesPerLine() // 4
        a0 = np.frombuffer(pre0.constBits(), dtype=np.uint8, count=h * st0 * 4).reshape((h, st0, 4))[:, :w, :].astype(np.float32)
        a1 = np.frombuffer(pre1.constBits(), dtype=np.uint8, count=h * st1 * 4).reshape((h, st1, 4))[:, :w, :].astype(np.float32)
        blended = np.rint(a0 * (1.0 - amt) + a1 * amt).astype(np.uint8)
        return QImage(blended.data, w, h, w * 4, QImage.Format.Format_ARGB32_Premultiplied).copy()

    pre = img if img.format() == QImage.Format.Format_ARGB32_Premultiplied else img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    stride = pre.bytesPerLine() // 4
    arr = np.frombuffer(pre.constBits(), dtype=np.uint8, count=h * stride * 4).reshape((h, stride, 4))[:, :w, :].copy()
    alpha = arr[:, :, 3]
    if not np.any(alpha > 0):
        return pre

    alpha_f = alpha.astype(np.float32) / 255.0
    safe_a = np.maximum(alpha_f, 1.0 / 255.0)
    # Qt ARGB32 on little-endian stores bytes as [B, G, R, A]
    rgb = np.clip(arr[:, :, 2::-1].astype(np.float32) / (safe_a[:, :, None] * 255.0), 0.0, 1.0)
    lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]

    styled = rgb

    if st == "rough_paper":
        paper = _sample_tiled(_get_tile("paper", seed), h, w, sc)
        # Directional paper bump highlight/shadow so flat fills feel tactile & gritty
        dx = np.roll(paper, -1, axis=1) - np.roll(paper, 1, axis=1)
        dy = np.roll(paper, -1, axis=0) - np.roll(paper, 1, axis=0)
        bump = np.clip(0.5 + (dx + dy) * 0.95, 0.22, 0.85)
        warm = np.array([1.02, 0.99, 0.93], dtype=np.float32)
        tooth = (0.76 + 0.44 * paper) * (0.86 + 0.28 * bump)
        # Subtle grit speckles concentrated lightly in paper valleys
        grit = np.where(paper < 0.18, 0.78, 1.0).astype(np.float32)
        styled = np.clip(rgb * warm[None, None, :] * (tooth * grit)[:, :, None], 0.0, 1.0)

    elif st == "canvas":
        cnv = _sample_tiled(_get_tile("canvas", seed), h, w, sc)
        dx = np.roll(cnv, -1, axis=1) - np.roll(cnv, 1, axis=1)
        dy = np.roll(cnv, -1, axis=0) - np.roll(cnv, 1, axis=0)
        bump = (dx * 0.7 + dy * 0.7) * 0.38
        mult = (0.82 + 0.32 * cnv)[:, :, None]
        styled = np.clip(rgb * mult + bump[:, :, None], 0.0, 1.0)

    elif st == "sketch":
        paper = _sample_tiled(_get_tile("paper", seed), h, w, sc)
        hatch = _sample_tiled(_get_tile("brush_diag", seed + 1), h, w, sc * 1.1)
        edges = _edge_strength(lum)
        # Blend tinted original lightly under graphite shading on warm sketch paper
        paper_bg = np.array([0.96, 0.94, 0.89], dtype=np.float32) * (0.88 + 0.16 * paper)[:, :, None]
        pencil_col = np.array([0.16, 0.17, 0.20], dtype=np.float32)
        stroke_mask = np.clip((1.0 - lum) * 1.25 - hatch * 0.75, 0.0, 1.0)
        sketch_gray = np.clip(stroke_mask * 0.82 + edges * 0.88, 0.0, 1.0)[:, :, None]
        mono_sketch = paper_bg * (1.0 - sketch_gray) + pencil_col[None, None, :] * sketch_gray
        # Preserve a hint of original character hue so colored rigs stay readable
        styled = np.clip(mono_sketch * 0.76 + rgb * paper[:, :, None] * 0.28, 0.0, 1.0)

    elif st == "crosshatch":
        h1 = _sample_tiled(_get_tile("brush_diag", seed), h, w, sc * 0.95)
        h2 = _sample_tiled(_get_tile("brush_cross", seed + 3), h, w, sc * 0.95)
        paper = _sample_tiled(_get_tile("paper", seed + 5), h, w, sc)
        edges = _edge_strength(lum)
        ink_mid = np.clip((0.76 - lum) * 3.8 - h1 * 1.4, 0.0, 1.0)
        ink_dark = np.clip((0.46 - lum) * 4.2 - h2 * 1.4, 0.0, 1.0)
        ink = np.clip(np.maximum(np.maximum(ink_mid * 0.72, ink_dark * 0.90), edges * 0.95), 0.0, 1.0)[:, :, None]
        base_paper = (rgb * 0.42 + np.array([0.96, 0.93, 0.86], dtype=np.float32) * 0.58) * (0.90 + 0.14 * paper)[:, :, None]
        ink_col = np.array([0.11, 0.11, 0.14], dtype=np.float32)
        styled = np.clip(base_paper * (1.0 - ink) + ink_col[None, None, :] * ink, 0.0, 1.0)

    elif st == "watercolor":
        soft = _blur_rgb(rgb, max(0.8, 1.6 * sc))
        gran = _sample_tiled(_get_tile("granulation", seed), h, w, sc * 1.25)
        paper = _sample_tiled(_get_tile("paper", seed + 7), h, w, sc)
        # Capillary pigment pooling along inner color/alpha edges
        soft_lum = 0.299 * soft[:, :, 0] + 0.587 * soft[:, :, 1] + 0.114 * soft[:, :, 2]
        wet_edge = _edge_strength(soft_lum)
        # Also boost pigment saturation slightly for bright watercolor blooms
        mean_c = soft.mean(axis=2, keepdims=True)
        bloom = np.clip(mean_c + (soft - mean_c) * 1.22, 0.0, 1.0)
        wash = bloom * (0.80 + 0.34 * gran)[:, :, None] * (0.86 + 0.22 * paper)[:, :, None]
        styled = np.clip(wash * (1.0 - wet_edge[:, :, None] * 0.28), 0.0, 1.0)

    elif st == "oil_paint":
        # Quantized painterly body + directional diagonal bristle impasto ridges
        levels = 6.0
        q_rgb = np.round(_blur_rgb(rgb, max(0.5, 0.9 * sc)) * levels) / levels
        bristle = _sample_tiled(_get_tile("brush_diag", seed + 2), h, w, sc * 1.1)
        canvas = _sample_tiled(_get_tile("canvas", seed + 4), h, w, sc * 0.9)
        dx = np.roll(bristle, -1, axis=1) - np.roll(bristle, 1, axis=1)
        dy = np.roll(bristle, -1, axis=0) - np.roll(bristle, 1, axis=0)
        ridge = (dx * 0.8 + dy * 0.8) * 0.55
        mean_c = q_rgb.mean(axis=2, keepdims=True)
        rich = np.clip(mean_c + (q_rgb - mean_c) * 1.18, 0.0, 1.0)
        styled = np.clip(rich * (0.86 + 0.22 * canvas)[:, :, None] + ridge[:, :, None], 0.0, 1.0)

    elif st == "halftone":
        yy, xx = np.indices((h, w), dtype=np.float32)
        freq = max(3.5, 6.8 * sc)
        # Classic 45-degree rotated Ben-Day screen grid
        u = (xx * 0.7071 + yy * 0.7071) / freq * math.tau
        v = (-xx * 0.7071 + yy * 0.7071) / freq * math.tau
        screen = 0.5 + 0.25 * (np.cos(u) + np.cos(v))  # [0, 1]
        darkness = np.clip(1.0 - lum, 0.0, 1.0)
        dots = (darkness * 1.08 > screen).astype(np.float32)
        edges = _edge_strength(lum)
        ink = np.clip(np.maximum(dots * 0.55, edges * 0.85), 0.0, 1.0)[:, :, None]
        # Slightly punchier comic color palette
        pop = np.clip(np.round(rgb * 6.0) / 6.0, 0.0, 1.0)
        styled = np.clip(pop * (1.0 - ink * 0.78) + np.array([0.08, 0.08, 0.12], dtype=np.float32)[None, None, :] * (ink * 0.78), 0.0, 1.0)

    elif st == "charcoal":
        chr_tex = _sample_tiled(_get_tile("charcoal", seed), h, w, sc)
        edges = _edge_strength(lum)
        # Velvety grayscale charcoal with warm-cool dry media feel
        shade = np.clip(lum * 1.15 - (1.0 - chr_tex) * 0.58 - edges * 0.65, 0.0, 1.0)
        # Add rough tooth lift on midtones
        grain_val = np.clip((shade - 0.12) / 0.82, 0.0, 1.0)
        char_col = np.stack([grain_val * 0.96, grain_val * 0.94, grain_val * 0.91], axis=2)
        styled = np.clip(char_col * 0.80 + rgb * chr_tex[:, :, None] * 0.24, 0.0, 1.0)

    elif st == "vintage":
        # Warm analog sepia film curve + soft faded blacks + organic film grain
        rng = np.random.default_rng((int(seed) + 97) & 0xFFFFFFFF)
        grain = rng.normal(0.0, 0.085, size=(h, w)).astype(np.float32)
        paper = _sample_tiled(_get_tile("paper", seed + 11), h, w, sc * 0.85)
        r = rgb[:, :, 0] * 0.78 + rgb[:, :, 1] * 0.24 + rgb[:, :, 2] * 0.10 + 0.06
        g = rgb[:, :, 0] * 0.22 + rgb[:, :, 1] * 0.70 + rgb[:, :, 2] * 0.12 + 0.04
        b = rgb[:, :, 0] * 0.12 + rgb[:, :, 1] * 0.20 + rgb[:, :, 2] * 0.56 + 0.02
        sepia = np.stack([r, g, b], axis=2)
        # Subtle vintage dust specks
        dust = np.where(paper < 0.03, 0.18, 0.0).astype(np.float32)
        styled = np.clip(sepia * (0.90 + 0.18 * paper)[:, :, None] + grain[:, :, None] + dust[:, :, None], 0.0, 1.0)

    elif st == "posterize":
        # Crisp 4-band screenprint / pop cel posterization with clean ink edges
        levels = 4.0
        q = np.floor(rgb * levels) / (levels - 0.3)
        edges = _edge_strength(lum)
        ink_mask = np.clip((edges - 0.28) * 3.0, 0.0, 1.0)[:, :, None]
        styled = np.clip(q * (1.0 - ink_mask) + np.array([0.07, 0.07, 0.10], dtype=np.float32)[None, None, :] * ink_mask, 0.0, 1.0)

    elif st == "stipple":
        st_tile = _sample_tiled(_get_tile("stipple", seed), h, w, sc)
        paper = _sample_tiled(_get_tile("paper", seed + 13), h, w, sc)
        edges = _edge_strength(lum)
        dots = (st_tile < np.clip((1.0 - lum) * 0.95 + 0.08, 0.0, 1.0)).astype(np.float32)
        ink = np.clip(np.maximum(dots * 0.75, edges * 0.85), 0.0, 1.0)[:, :, None]
        base = (rgb * 0.65 + np.array([0.96, 0.94, 0.90], dtype=np.float32) * 0.35) * (0.90 + 0.14 * paper)[:, :, None]
        styled = np.clip(base * (1.0 - ink * 0.78) + np.array([0.10, 0.10, 0.13], dtype=np.float32)[None, None, :] * (ink * 0.78), 0.0, 1.0)

    elif st == "woodcut":
        yy, xx = np.indices((h, w), dtype=np.float32)
        period = max(3.5, 6.2 * sc)
        wave = np.sin(xx / max(8.0, 16.0 * sc)) * (1.1 * sc)
        stripes = 0.5 + 0.5 * np.sin(((yy + wave) / period) * math.tau)
        edges = _edge_strength(lum)
        carved = (stripes < np.clip(1.0 - lum * 0.95, 0.08, 0.95)).astype(np.float32)
        ink = np.clip(np.maximum(carved * 0.82, edges * 0.95), 0.0, 1.0)[:, :, None]
        paper_warm = np.array([0.94, 0.89, 0.78], dtype=np.float32) * 0.55 + rgb * 0.45
        wood_ink = np.array([0.12, 0.09, 0.07], dtype=np.float32)
        styled = np.clip(paper_warm * (1.0 - ink * 0.85) + wood_ink[None, None, :] * (ink * 0.85), 0.0, 1.0)

    # Blend original and styled RGB strictly inside the original alpha silhouette
    out_rgb = rgb * (1.0 - amt) + styled * amt
    out_arr = np.empty_like(arr)
    out_arr[:, :, 2::-1] = np.rint(np.clip(out_rgb, 0.0, 1.0) * alpha_f[:, :, None] * 255.0).astype(np.uint8)
    out_arr[:, :, 3] = alpha
    return QImage(out_arr.data, w, h, w * 4, QImage.Format.Format_ARGB32_Premultiplied).copy()
