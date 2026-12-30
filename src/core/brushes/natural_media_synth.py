"""Shared pure-NumPy/SciPy Natural Media stroke synthesis (ZERO PySide6 imports).

Single source of truth used by BOTH:
  - `src/core/brushes/natural_media.py` (stroke preview thumbnails)
  - `src/engine/rendering/vector_brushes.py` (live canvas rendering)

Given an anti-aliased continuous variable-width stroke coverage mask (float32, 0..1),
`apply_natural_media_texture()` turns that clean jointless ribbon into realistic
graphite paper tooth, watercolor capillary bloom + wet-edge backrun, impasto oil
bristle ridges with 3D specular bevel, charcoal crumbles, fine ink, or soft smudge.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.ndimage import gaussian_filter

_TEX_SIZE = 256
_TEX_CACHE: dict[str, np.ndarray] = {}


def _tile_noise(seed: int, sigma: float, size: int = _TEX_SIZE) -> np.ndarray:
    """Seamless periodic Gaussian noise normalized roughly to [0, 1]."""
    rng = np.random.default_rng(seed)
    raw = rng.standard_normal((size, size)).astype(np.float32)
    sm = gaussian_filter(raw, sigma=sigma, mode="wrap")
    lo = float(np.percentile(sm, 1.5))
    hi = float(np.percentile(sm, 98.5))
    return np.clip((sm - lo) / max(1e-5, hi - lo), 0.0, 1.0)


def _get_textures() -> dict[str, np.ndarray]:
    if _TEX_CACHE:
        return _TEX_CACHE
    # Multi-scale cold-press watercolor paper tooth (fine pores + subtle medium dimples)
    fine = _tile_noise(101, sigma=0.75)
    med = _tile_noise(202, sigma=2.6)
    coarse = _tile_noise(303, sigma=5.8)
    cloud = _tile_noise(404, sigma=14.0)
    cold_press = np.clip(fine * 0.45 + med * 0.40 + coarse * 0.15, 0.0, 1.0)

    # Woven canvas texture
    y = np.arange(_TEX_SIZE, dtype=np.float32)[:, None]
    x = np.arange(_TEX_SIZE, dtype=np.float32)[None, :]
    warp = 0.5 + 0.5 * np.sin(x * (math.tau / 8.0))
    weft = 0.5 + 0.5 * np.sin(y * (math.tau / 8.0) + np.pi * 0.5)
    canvas = np.clip(0.55 * (0.5 * warp + 0.5 * weft) + 0.45 * fine, 0.0, 1.0)

    # Directional soft crosshatch grain (subtle shaded strokes, never harsh spikes)
    u1 = ((x * 0.707 + y * 0.707) * 0.42)
    u2 = ((x * 0.707 - y * 0.707) * 0.42)
    h1 = np.clip(0.5 + 0.5 * np.sin(u1 * math.tau * 0.25 + med * 2.2), 0.0, 1.0)
    h2 = np.clip(0.5 + 0.5 * np.sin(u2 * math.tau * 0.22 + coarse * 2.0), 0.0, 1.0)
    hatch = np.clip(np.minimum(h1, h2 * 0.78 + 0.22) * 0.75 + fine * 0.25, 0.0, 1.0)

    # Oriented oil bristle striations (anisotropic blurred noise)
    rng_b = np.random.default_rng(505)
    b_raw = rng_b.standard_normal((_TEX_SIZE, _TEX_SIZE)).astype(np.float32)
    bristle = gaussian_filter(b_raw, sigma=(0.8, 12.0), mode="wrap")
    blo, bhi = float(np.percentile(bristle, 2.0)), float(np.percentile(bristle, 98.0))
    bristle = np.clip((bristle - blo) / max(1e-5, bhi - blo), 0.0, 1.0)

    _TEX_CACHE["fine"] = fine
    _TEX_CACHE["med"] = med
    _TEX_CACHE["coarse"] = coarse
    _TEX_CACHE["cloud"] = cloud
    _TEX_CACHE["cold_press"] = cold_press
    _TEX_CACHE["canvas"] = canvas
    _TEX_CACHE["hatch"] = hatch
    _TEX_CACHE["bristle"] = bristle
    return _TEX_CACHE


def _sample_tile(tex: np.ndarray, h: int, w: int, ox: int = 0, oy: int = 0, scale: float = 1.0) -> np.ndarray:
    """Tile a 256x256 texture across (h, w) with world-space offset and scale."""
    ts = tex.shape[0]
    if abs(scale - 1.0) < 1e-3:
        ys = (np.arange(h) + oy) % ts
        xs = (np.arange(w) + ox) % ts
    else:
        inv = 1.0 / max(0.25, scale)
        ys = (np.floor((np.arange(h) + oy) * inv).astype(np.int32)) % ts
        xs = (np.floor((np.arange(w) + ox) * inv).astype(np.int32)) % ts
    return tex[np.ix_(ys, xs)]


def apply_natural_media_texture(
    coverage: np.ndarray,
    rgb: tuple[int, int, int],
    opacity: float,
    stroke_kind: str,
    stroke_w_px: float = 10.0,
    world_offset: tuple[int, int] = (0, 0),
    is_preview: bool = False,
) -> np.ndarray:
    """Convert a clean jointless coverage mask (H, W) float32 [0..1] into RGBA uint8."""
    h, w = coverage.shape[:2]
    cov = np.clip(coverage.astype(np.float32, copy=False), 0.0, 1.0)
    ox, oy = int(world_offset[0]), int(world_offset[1])
    tex = _get_textures()
    tex_scale = 0.85 if is_preview else max(0.75, min(1.8, stroke_w_px / 14.0))

    r_f = np.full((h, w), float(rgb[0]), dtype=np.float32)
    g_f = np.full((h, w), float(rgb[1]), dtype=np.float32)
    b_f = np.full((h, w), float(rgb[2]), dtype=np.float32)
    op = max(0.02, min(1.0, float(opacity)))
    sw = max(1.0, float(stroke_w_px))
    sk = stroke_kind

    if sk.startswith("wc_"):
        # Authentic physical watercolor: soft capillary bloom + wet-edge backrun rim + paper granulation
        paper = _sample_tile(tex["cold_press"], h, w, ox, oy, tex_scale)
        cloud = _sample_tile(tex["cloud"], h, w, ox + 37, oy + 91, tex_scale * 1.15)
        fine = _sample_tile(tex["fine"], h, w, ox + 13, oy + 53, tex_scale * 0.9)

        blur_rad = max(0.9, min(4.2, sw * (0.20 if sk == "wc_bloom" else (0.16 if sk in ("wc_mop", "wc_pool") else 0.11))))
        soft_cov = gaussian_filter(cov, sigma=blur_rad)
        inner_cov = gaussian_filter(cov, sigma=max(0.6, blur_rad * 0.48))

        # Edge pooling ring peaks naturally right along the drying boundary of the wash
        edge_ring = np.zeros_like(cov)
        if sk == "wc_pool":
            edge_ring = np.clip((soft_cov - inner_cov * 0.58) * 3.1, 0.0, 1.0) * np.clip(soft_cov * 2.2, 0.0, 1.0)
            body = inner_cov * (0.42 + 0.36 * cloud + 0.18 * paper) + edge_ring * 0.72
            darken = 0.28 * edge_ring
        elif sk == "wc_bloom":
            feath = gaussian_filter(cov, sigma=blur_rad * 1.65)
            edge_ring = np.clip((feath - cov * 0.42) * 2.2, 0.0, 1.0)
            body = (cov * 0.48 + feath * 0.62) * (0.62 + 0.44 * cloud) + edge_ring * 0.28 * paper
            darken = 0.20 * edge_ring
        elif sk == "wc_granulate":
            # Dry-on-Wet: crisp organic toothy dry fringe + velvety pooled wet wash interior (NO harsh dots!)
            tooth_break = np.clip((paper - 0.18) * 1.55, 0.0, 1.0)
            edge_ring = np.clip((soft_cov - inner_cov * 0.68) * 2.8, 0.0, 1.0) * np.clip(soft_cov * 2.8, 0.0, 1.0)
            gran_mask = np.clip(0.55 + 0.45 * (0.55 * paper + 0.45 * fine), 0.0, 1.0)
            body = (
                inner_cov * (0.64 + 0.34 * cloud) * gran_mask
                + edge_ring * (0.42 + 0.38 * tooth_break)
                + soft_cov * 0.20 * tooth_break
            )
            darken = 0.24 * edge_ring + 0.12 * (1.0 - paper) * inner_cov
        elif sk == "wc_mop":
            edge_ring = np.clip((soft_cov - inner_cov * 0.74) * 2.4, 0.0, 1.0) * np.clip(soft_cov * 2.5, 0.0, 1.0)
            body = soft_cov * (0.52 + 0.34 * cloud) + edge_ring * 0.38 + inner_cov * 0.20 * paper
            darken = 0.18 * edge_ring
        elif sk == "wc_splat":
            edge_ring = np.clip((soft_cov - inner_cov * 0.70) * 2.6, 0.0, 1.0)
            body = inner_cov * (0.62 + 0.32 * cloud) + edge_ring * 0.42
            darken = 0.22 * edge_ring
        else:  # wc_sable
            edge_ring = np.clip((soft_cov - inner_cov * 0.72) * 2.6, 0.0, 1.0) * np.clip(soft_cov * 2.4, 0.0, 1.0)
            body = inner_cov * (0.70 + 0.24 * cloud + 0.10 * paper) + edge_ring * 0.38
            darken = 0.22 * edge_ring

        # Slightly darken pigment along pooled edges (authentic watercolor pigment settling!)
        shade = np.clip(1.0 - darken, 0.55, 1.0)
        # Subtle warm/luminous inner translucency lift
        lift = np.clip((inner_cov - edge_ring if sk != "wc_bloom" else cov * 0.35) * 0.14, 0.0, 0.16)
        r_f = np.clip(r_f * shade + (255.0 - r_f) * lift, 0.0, 255.0)
        g_f = np.clip(g_f * shade + (255.0 - g_f) * lift, 0.0, 255.0)
        b_f = np.clip(b_f * shade + (255.0 - b_f) * lift, 0.0, 255.0)
        alpha = np.clip(body * op, 0.0, 1.0)

    elif sk in ("pencil_grain", "graphite_soft", "tech_pencil", "side_shade", "crosshatch"):
        paper = _sample_tile(tex["cold_press"], h, w, ox, oy, tex_scale * 0.8)
        fine = _sample_tile(tex["fine"], h, w, ox + 17, oy + 71, tex_scale * 0.65)
        grain = 0.62 * paper + 0.38 * fine

        if sk == "tech_pencil":
            alpha = cov * (0.78 + 0.22 * grain) * op
        elif sk == "side_shade":
            # Soft textured side-of-pencil graphite revealing cold-press valleys
            tooth = np.clip((grain - 0.28) * 1.65, 0.0, 1.0)
            soft = gaussian_filter(cov, sigma=max(0.5, sw * 0.07))
            alpha = np.clip(soft * (0.28 + 0.72 * tooth) * op, 0.0, 1.0)
        elif sk == "graphite_soft":
            soft = gaussian_filter(cov, sigma=max(0.45, sw * 0.06))
            tooth = np.clip((grain - 0.14) * 1.40, 0.0, 1.0)
            alpha = np.clip((cov * 0.62 + soft * 0.38) * (0.35 + 0.65 * tooth) * op, 0.0, 1.0)
        elif sk == "crosshatch":
            # Smooth graphite ribbon + delicate diagonal crosshatch texture strictly INSIDE stroke alpha!
            hatch = _sample_tile(tex["hatch"], h, w, ox, oy, max(0.65, tex_scale * 0.9))
            tooth = np.clip((grain - 0.18) * 1.45, 0.0, 1.0)
            pat = np.clip(0.32 + 0.68 * (hatch * 0.72 + tooth * 0.28), 0.0, 1.0)
            alpha = np.clip(cov * pat * op, 0.0, 1.0)
            # Crisp subtle contrast in hatch grooves
            hl = np.clip(hatch * 0.14, 0.0, 0.16)
            r_f = np.clip(r_f * (1.0 - hl), 0.0, 255.0)
            g_f = np.clip(g_f * (1.0 - hl), 0.0, 255.0)
            b_f = np.clip(b_f * (1.0 - hl), 0.0, 255.0)
        else:  # pencil_grain (2B)
            tooth = np.clip((grain - 0.20) * 1.50, 0.0, 1.0)
            alpha = np.clip(cov * (0.30 + 0.72 * tooth) * op, 0.0, 1.0)

        # Tiny graphite sheen glint on peaks
        sheen = np.clip((paper - 0.74) * 0.45, 0.0, 0.14) * (cov > 0.35)
        r_f = np.clip(r_f + (235.0 - r_f) * sheen, 0.0, 255.0)
        g_f = np.clip(g_f + (240.0 - g_f) * sheen, 0.0, 255.0)
        b_f = np.clip(b_f + (248.0 - b_f) * sheen, 0.0, 255.0)

    elif sk.startswith("oil_"):
        canvas = _sample_tile(tex["canvas"], h, w, ox, oy, tex_scale * 0.85)
        bristle = _sample_tile(tex["bristle"], h, w, ox + 29, oy + 61, tex_scale * 0.75)

        if sk == "oil_blend":
            soft = gaussian_filter(cov, sigma=max(1.2, sw * 0.18))
            alpha = np.clip(soft * (0.72 + 0.28 * bristle) * op, 0.0, 1.0)
        elif sk == "oil_fan":
            fibers = np.clip((bristle - 0.38) * 2.2, 0.0, 1.0)
            alpha = np.clip(cov * (0.28 + 0.72 * fibers) * op, 0.0, 1.0)
        else:
            # Thick impasto paint with realistic bristle striations & 3D directional lighting!
            if sk == "oil_knife":
                height = cov * (0.86 + 0.14 * canvas)
                edge_tooth = np.clip(canvas * 0.22 + 0.82, 0.0, 1.0)
            elif sk == "oil_filbert":
                height = gaussian_filter(cov, sigma=0.7) * (0.78 + 0.22 * bristle)
                edge_tooth = 0.85 + 0.15 * bristle
            else:  # oil_bristle / oil_impasto
                height = cov * (0.68 + 0.32 * bristle)
                edge_tooth = 0.78 + 0.22 * bristle
            alpha = np.clip(cov * edge_tooth * op, 0.0, 1.0)

            # Heightfield gradient -> top-left impasto specular ridge + bottom-right shadow trough
            gy, gx = np.gradient(gaussian_filter(height, sigma=0.8))
            light = np.clip((-gx * 0.45 - gy * 0.85) * (5.2 if sk in ("oil_impasto", "oil_knife") else 3.2), -0.6, 1.0)
            spec = np.clip(light, 0.0, 1.0) * (0.48 if sk in ("oil_impasto", "oil_knife") else 0.24)
            shad = np.clip(-light, 0.0, 1.0) * (0.34 if sk in ("oil_impasto", "oil_knife") else 0.20)
            # Subtle bristle ridge shading inside interior
            ridge = (bristle - 0.5) * (34.0 if sk != "oil_knife" else 14.0)
            r_f = np.clip(r_f * (1.0 - shad) + ridge + (255.0 - r_f) * spec, 0.0, 255.0)
            g_f = np.clip(g_f * (1.0 - shad) + ridge + (255.0 - g_f) * spec, 0.0, 255.0)
            b_f = np.clip(b_f * (1.0 - shad) + ridge + (255.0 - b_f) * spec, 0.0, 255.0)

    elif sk in ("charcoal_vine", "chalk_pastel", "dry_bristle", "conte_crayon"):
        paper = _sample_tile(tex["cold_press"], h, w, ox, oy, tex_scale * 1.05)
        coarse = _sample_tile(tex["coarse"], h, w, ox + 41, oy + 19, tex_scale * 0.95)
        bristle = _sample_tile(tex["bristle"], h, w, ox + 7, oy + 83, tex_scale * 0.7)
        if sk == "dry_bristle":
            comb = np.clip((bristle * 0.65 + paper * 0.35 - 0.30) * 1.95, 0.0, 1.0)
            alpha = np.clip(cov * (0.20 + 0.85 * comb) * op, 0.0, 1.0)
        elif sk == "chalk_pastel":
            comb = np.clip((paper * 0.68 + coarse * 0.32 - 0.25) * 1.85, 0.0, 1.0)
            soft = gaussian_filter(cov, sigma=max(0.6, sw * 0.08))
            alpha = np.clip((cov * 0.62 + soft * 0.38) * (0.26 + 0.78 * comb) * op, 0.0, 1.0)
        elif sk == "conte_crayon":
            comb = np.clip((paper * 0.72 + coarse * 0.28 - 0.22) * 1.75, 0.0, 1.0)
            alpha = np.clip(cov * (0.38 + 0.68 * comb) * op, 0.0, 1.0)
        else:  # charcoal_vine
            soft = gaussian_filter(cov, sigma=max(0.8, sw * 0.12))
            comb = np.clip((paper * 0.58 + coarse * 0.42 - 0.24) * 1.80, 0.0, 1.0)
            alpha = np.clip((cov * 0.50 + soft * 0.50) * (0.25 + 0.76 * comb) * op, 0.0, 1.0)

    elif sk.startswith("smudge_"):
        blur_s = max(1.4, min(6.0, sw * (0.28 if sk == "smudge_finger" else (0.22 if sk == "smudge_wet" else 0.16))))
        soft = gaussian_filter(cov, sigma=blur_s)
        cloud = _sample_tile(tex["cloud"], h, w, ox, oy, tex_scale)
        alpha = np.clip(soft * (0.72 + 0.28 * cloud) * op, 0.0, 1.0)

    else:
        # Precision fine-tip / ink (razor crisp anti-aliased tapered ribbon!)
        if sk == "dip_nib":
            fine = _sample_tile(tex["fine"], h, w, ox, oy, 0.8)
            soft = gaussian_filter(cov, sigma=0.35)
            alpha = np.clip((cov * 0.86 + soft * 0.14) * (0.92 + 0.08 * fine) * op, 0.0, 1.0)
        else:
            alpha = np.clip(cov * op, 0.0, 1.0)

    out = np.empty((h, w, 4), dtype=np.uint8)
    out[:, :, 0] = r_f.astype(np.uint8)
    out[:, :, 1] = g_f.astype(np.uint8)
    out[:, :, 2] = b_f.astype(np.uint8)
    out[:, :, 3] = np.clip(alpha * 255.0, 0.0, 255.0).astype(np.uint8)
    return out
