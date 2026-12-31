"""Compositing and Layer Style FX renderer (Borders, Fill/Gradient Overlays, Glow, Rim Light, Shadows)."""
from __future__ import annotations

from collections import OrderedDict
import math
from typing import Any, Callable

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QTransform

from src.core.model.layers import Layer
from src.engine.rendering.artistic_fx import apply_art_style_qimage, apply_comp_noise_qimage


def _has_active_art_style(layer: Layer) -> bool:
    st = str(getattr(layer, "art_style", "none") or "none").lower().strip()
    return st not in ("", "none") and float(getattr(layer, "art_style_strength", 0.0)) > 0.01


def has_layer_style_fx(layer: Layer) -> bool:
    """Return True if any compositing style effect is enabled on *layer*."""
    return bool(
        getattr(layer, "drop_shadow", False)
        or float(getattr(layer, "layer_blur", 0.0)) > 0.5
        or getattr(layer, "shading_enabled", False)
        or getattr(layer, "outline_enabled", False)
        or getattr(layer, "fill_overlay_enabled", False)
        or getattr(layer, "gradient_overlay_enabled", False)
        or getattr(layer, "outer_glow_enabled", False)
        or getattr(layer, "rim_light_enabled", False)
        or getattr(layer, "inner_glow_enabled", False)
        or int(getattr(layer, "comp_noise", 0)) > 0
        or int(getattr(layer, "pixelation", 0)) > 1
        or _has_active_art_style(layer)
    )


def _pixelate_qimage(img: QImage, block_px: float) -> QImage:
    """Block-pixelate *img* using nearest-neighbor downscale and upscale."""
    step = max(2, int(round(float(block_px))))
    w, h = img.width(), img.height()
    if img.isNull() or w < 2 or h < 2 or step <= 1:
        return img
    sw = max(1, int(round(w / float(step))))
    sh = max(1, int(round(h / float(step))))
    small = img.scaled(sw, sh, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)
    return small.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)


def _apply_comp_noise(img: QImage, amount: int, seed: int = 0, color_noise: bool = False) -> QImage:
    """Apply deterministic luminance or RGB color grain onto visible pixels (premultiplied ARGB32-safe)."""
    return apply_comp_noise_qimage(img, amount, seed=seed, color_noise=color_noise)


def _blur_qimage(img: QImage, radius: float) -> QImage:
    """Smooth true Gaussian blur on premultiplied ARGB32 (falls back to downscale/upscale)."""
    if radius <= 0.5 or img.isNull():
        return img
    try:
        from scipy.ndimage import gaussian_filter  # type: ignore

        pre = img if img.format() == QImage.Format.Format_ARGB32_Premultiplied else img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        w, h = pre.width(), pre.height()
        if w > 0 and h > 0:
            stride = pre.bytesPerLine() // 4
            buf = np.frombuffer(pre.constBits(), dtype=np.uint8, count=h * stride * 4).reshape((h, stride, 4))[:, :w, :]
            sigma = max(0.35, float(radius) * 0.45)
            out_arr = np.empty((h, w, 4), dtype=np.uint8)
            gaussian_filter(buf, sigma=(sigma, sigma, 0.0), mode="constant", cval=0, output=out_arr)
            return QImage(out_arr.data, w, h, w * 4, QImage.Format.Format_ARGB32_Premultiplied).copy()
    except Exception:
        pass
    w, h = img.width(), img.height()
    shrink = max(1.5, min(28.0, 1.0 + float(radius) * 0.45))
    sw = max(2, int(round(w / shrink)))
    sh = max(2, int(round(h / shrink)))
    if sw >= w and sh >= h:
        return img
    small = img.scaled(sw, sh, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    return small.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)


def _tint_silhouette(src_img: QImage, color: QColor) -> QImage:
    """Create a solid-colored image masked cleanly to *src_img*'s alpha silhouette."""
    out = QImage(src_img.size(), QImage.Format.Format_ARGB32_Premultiplied)
    out.fill(color)
    p = QPainter(out)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    p.drawImage(0, 0, src_img)
    p.end()
    return out


def _dilate_silhouette(src_img: QImage, width_px: float, color: QColor) -> QImage:
    """Build a crisp, smooth solid outer border around *src_img*'s opaque alpha."""
    w = max(0.5, float(width_px))
    try:
        from scipy.ndimage import distance_transform_edt  # type: ignore

        rgba = src_img.convertToFormat(QImage.Format.Format_RGBA8888)
        iw, ih = rgba.width(), rgba.height()
        if iw > 0 and ih > 0:
            buf = np.frombuffer(rgba.constBits(), dtype=np.uint8, count=iw * ih * 4).reshape((ih, iw, 4))
            alpha = buf[:, :, 3]
            dist = distance_transform_edt(alpha < 128)
            edge_alpha = np.clip((w + 0.75 - dist) * 255.0, 0.0, 255.0).astype(np.uint8)
            out_arr = np.empty((ih, iw, 4), dtype=np.uint8)
            out_arr[:, :, 0] = color.red()
            out_arr[:, :, 1] = color.green()
            out_arr[:, :, 2] = color.blue()
            out_arr[:, :, 3] = np.maximum(alpha, edge_alpha)
            out_q = QImage(out_arr.data, iw, ih, iw * 4, QImage.Format.Format_RGBA8888).copy()
            return out_q.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    except Exception:
        pass

    tint = _tint_silhouette(src_img, color)
    out = QImage(src_img.size(), QImage.Format.Format_ARGB32_Premultiplied)
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    steps = max(2, int(math.ceil(w / 10.0)))
    rings = [w * (k / float(steps)) for k in range(1, steps + 1)]
    n_angles = 12 if w <= 12.0 else 24
    for r in rings:
        for i in range(n_angles):
            ang = (2.0 * math.pi * i) / n_angles
            p.drawImage(QPointF(math.cos(ang) * r, math.sin(ang) * r), tint)
    p.drawImage(0, 0, tint)
    p.end()
    return out


def _content_bbox(src_img: QImage, *, return_none_if_empty: bool = False) -> QRectF | None:
    """Find tight alpha bounding box of *src_img* via a 1/8 downscaled NumPy pass."""
    w, h = src_img.width(), src_img.height()
    if w <= 0 or h <= 0:
        return None if return_none_if_empty else QRectF(0.0, 0.0, 1280.0, 720.0)
    sw = max(4, w // 8)
    sh = max(4, h // 8)
    small = src_img.scaled(sw, sh, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)
    if small.format() != QImage.Format.Format_ARGB32_Premultiplied:
        small = small.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    ptr = small.constBits()
    arr = np.frombuffer(ptr, dtype=np.uint8).reshape((sh, small.bytesPerLine() // 4, 4))[:, :sw, 3]
    ys, xs = np.nonzero(arr > 4)
    if len(xs) == 0:
        return None if return_none_if_empty else QRectF(0.0, 0.0, float(w), float(h))
    sx = float(w) / float(sw)
    sy = float(h) / float(sh)
    x0 = max(0.0, (float(xs.min()) - 1.0) * sx)
    y0 = max(0.0, (float(ys.min()) - 1.0) * sy)
    x1 = min(float(w), (float(xs.max()) + 2.0) * sx)
    y1 = min(float(h), (float(ys.max()) + 2.0) * sy)
    return QRectF(x0, y0, max(4.0, x1 - x0), max(4.0, y1 - y0))


def _make_inner_rim_mask(
    src_img: QImage,
    color: QColor,
    dx: float,
    dy: float,
    blur_rad: float,
    threshold: int = 0,
    contraction: float = 0.0,
) -> QImage:
    """Create a silhouette-clipped directional inner highlight or shadow mask."""
    out = QImage(src_img.size(), QImage.Format.Format_ARGB32_Premultiplied)
    out.fill(color)
    p1 = QPainter(out)
    p1.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
    p1.drawImage(QPointF(dx, dy), src_img)
    p1.end()

    c_px = float(contraction)
    if abs(c_px) > 0.5 and not out.isNull():
        try:
            from scipy.ndimage import distance_transform_edt  # type: ignore

            pre_c = out if out.format() == QImage.Format.Format_ARGB32_Premultiplied else out.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
            cw, ch = pre_c.width(), pre_c.height()
            if cw > 0 and ch > 0:
                c_stride = pre_c.bytesPerLine() // 4
                c_arr = np.frombuffer(pre_c.constBits(), dtype=np.uint8, count=ch * c_stride * 4).reshape((ch, c_stride, 4))[:, :cw, :].copy()
                alpha_mask = c_arr[:, :, 3] >= 64
                if np.any(alpha_mask) and not np.all(alpha_mask):
                    if c_px > 0.0:
                        dist = distance_transform_edt(alpha_mask)
                        new_a = np.clip((dist - c_px + 0.5), 0.0, 1.0) * float(color.alpha())
                    else:
                        dist = distance_transform_edt(~alpha_mask)
                        new_a = np.maximum(
                            c_arr[:, :, 3].astype(np.float32),
                            np.clip((abs(c_px) + 0.5 - dist), 0.0, 1.0) * float(color.alpha()),
                        )
                    oa = np.rint(new_a).astype(np.uint8)
                    oarr = np.zeros((ch, cw, 4), dtype=np.uint8)
                    nz_c = oa > 0
                    if np.any(nz_c):
                        oarr[nz_c, 0] = (oa[nz_c].astype(np.uint16) * color.blue()) // 255
                        oarr[nz_c, 1] = (oa[nz_c].astype(np.uint16) * color.green()) // 255
                        oarr[nz_c, 2] = (oa[nz_c].astype(np.uint16) * color.red()) // 255
                        oarr[nz_c, 3] = oa[nz_c]
                    out = QImage(oarr.data, cw, ch, cw * 4, QImage.Format.Format_ARGB32_Premultiplied).copy()
        except Exception:
            pass

    if blur_rad > 1.0:
        out = _blur_qimage(out, blur_rad)

    thr = max(0, min(255, int(threshold)))
    if thr > 0 and not out.isNull():
        pre = out if out.format() == QImage.Format.Format_ARGB32_Premultiplied else out.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        w, h = pre.width(), pre.height()
        if w > 0 and h > 0:
            stride = pre.bytesPerLine() // 4
            arr = np.frombuffer(pre.constBits(), dtype=np.uint8, count=h * stride * 4).reshape((h, stride, 4))[:, :w, :].copy()
            # Soft ~12-level transition ramp around threshold for crisp anti-aliased anime cel edges
            ramp = np.clip((arr[:, :, 3].astype(np.float32) - float(thr - 6)) / 12.0, 0.0, 1.0)
            out_a = np.rint(ramp * float(color.alpha())).astype(np.uint8)
            out_arr = np.zeros((h, w, 4), dtype=np.uint8)
            nz = out_a > 0
            if np.any(nz):
                out_arr[nz, 0] = (out_a[nz].astype(np.uint16) * color.blue()) // 255
                out_arr[nz, 1] = (out_a[nz].astype(np.uint16) * color.green()) // 255
                out_arr[nz, 2] = (out_a[nz].astype(np.uint16) * color.red()) // 255
                out_arr[nz, 3] = out_a[nz]
            out = QImage(out_arr.data, w, h, w * 4, QImage.Format.Format_ARGB32_Premultiplied).copy()

    p2 = QPainter(out)
    p2.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    p2.drawImage(0, 0, src_img)
    p2.end()
    return out


# Byte-bounded LRU cache for composited Layer Style FX:
# cache_key -> (cached_xy, was_edge_clipped, ox, oy, behind_passes, comp_img, bm, overlay_passes)
_FX_CACHE: OrderedDict[tuple, tuple[tuple[float, float], bool, float, float, list[tuple[float, float, bool, float, QImage]], QImage | None, str, list[tuple[QPainter.CompositionMode | None, float, QImage]] | None]] = OrderedDict()
_FX_CACHE_ENTRY_BYTES: dict[tuple, int] = {}
_FX_CACHE_BYTES: int = 0
_FX_CACHE_MAX = 120
_FX_CACHE_MAX_BYTES = 96 * 1024 * 1024
_FX_MAX_OFFSCREEN_DIM = 3072.0


def _qimg_bytes(img: QImage | None) -> int:
    if img is None or img.isNull():
        return 0
    try:
        return int(img.sizeInBytes())
    except Exception:
        return int(img.bytesPerLine() * max(0, img.height()))


def _fx_entry_bytes(entry: tuple) -> int:
    _c_xy, _ec, _ox, _oy, behind_passes, comp_img, _bm, overlay_passes = entry
    total = _qimg_bytes(comp_img)
    for bp in behind_passes:
        total += _qimg_bytes(bp[4])
    if overlay_passes:
        for op in overlay_passes:
            total += _qimg_bytes(op[2])
    return total


def _trim_fx_cache() -> None:
    global _FX_CACHE_BYTES
    while len(_FX_CACHE) > _FX_CACHE_MAX or _FX_CACHE_BYTES > _FX_CACHE_MAX_BYTES:
        if not _FX_CACHE:
            _FX_CACHE_BYTES = 0
            _FX_CACHE_ENTRY_BYTES.clear()
            break
        old_k, _ = _FX_CACHE.popitem(last=False)
        _FX_CACHE_BYTES = max(0, _FX_CACHE_BYTES - _FX_CACHE_ENTRY_BYTES.pop(old_k, 0))


def configure_fx_cache_limits(low_ram: bool) -> None:
    """Adjust Layer FX LRU byte/count budget for normal vs. Low-RAM mode."""
    global _FX_CACHE_MAX, _FX_CACHE_MAX_BYTES, _FX_MAX_OFFSCREEN_DIM
    if low_ram:
        _FX_CACHE_MAX = 48
        _FX_CACHE_MAX_BYTES = 32 * 1024 * 1024
        _FX_MAX_OFFSCREEN_DIM = 2048.0
    else:
        _FX_CACHE_MAX = 120
        _FX_CACHE_MAX_BYTES = 96 * 1024 * 1024
        _FX_MAX_OFFSCREEN_DIM = 3072.0
    _trim_fx_cache()


def get_fx_cache_bytes() -> int:
    return _FX_CACHE_BYTES


def invalidate_layer_fx_cache(layer_id: str | None = None, *, keep_vector_cache: bool = False) -> None:
    """Clear cached Layer Style FX images (all entries, or just *layer_id*)."""
    global _FX_CACHE_BYTES
    if layer_id is None:
        _FX_CACHE.clear()
        _FX_CACHE_ENTRY_BYTES.clear()
        _FX_CACHE_BYTES = 0
    else:
        dead = [k for k in _FX_CACHE if len(k) > 0 and k[0] == layer_id]
        for k in dead:
            _FX_CACHE.pop(k, None)
            _FX_CACHE_BYTES = max(0, _FX_CACHE_BYTES - _FX_CACHE_ENTRY_BYTES.pop(k, 0))
    if not keep_vector_cache:
        try:
            from src.engine.rendering.vector_layer import invalidate_vector_layer_cache
            invalidate_vector_layer_cache(layer_id)
        except Exception:
            pass
    try:
        from src.engine.rendering.layer_dispatch import invalidate_clip_path_cache
        from src.engine.rendering.artistic_fx_vector import invalidate_vector_art_style_cache
        invalidate_clip_path_cache(layer_id)
        invalidate_vector_art_style_cache(layer_id)
    except Exception:
        pass


def render_layer_with_style_fx(
    painter: QPainter,
    layer: Layer,
    doc_w: int,
    doc_h: int,
    render_base_fn: Callable[[QPainter], None],
    blend_modes: dict[str, QPainter.CompositionMode],
    cache_key: tuple[Any, ...] | None = None,
    translate_xy: tuple[float, float] = (0.0, 0.0),
    fx_scale: float = 1.0,
    render_vec_outline_fn: Callable[[QPainter], None] | None = None,
    get_vec_clip_path_fn: Callable[[QPainter], Any] | None = None,
    parent_qtf: QTransform | None = None,
    noise_seed: int = 0,
    art_seed: int = 0,
) -> None:
    """Capture *layer* once offscreen and render behind/inside Layer Style FX."""
    s = max(0.25, min(4.0, float(fx_scale)))
    inv_parent_qtf: QTransform | None = None
    if parent_qtf is not None and not parent_qtf.isIdentity():
        inv_p, ok_p = parent_qtf.inverted()
        if ok_p:
            inv_parent_qtf = inv_p
    cap_x0, cap_y0, cap_w, cap_h = 0.0, 0.0, float(doc_w), float(doc_h)
    dev = painter.device()
    if dev is not None and dev.width() > 0 and dev.height() > 0:
        stage_wt = (inv_parent_qtf * painter.worldTransform()) if inv_parent_qtf is not None else painter.worldTransform()
        inv_wt, ok_wt = stage_wt.inverted()
        if ok_wt:
            vis_r = inv_wt.mapRect(QRectF(0.0, 0.0, float(dev.width()), float(dev.height()))).adjusted(-64.0, -64.0, 64.0, 64.0)
            united = QRectF(0.0, 0.0, float(doc_w), float(doc_h)).united(vis_r)
            if united.width() > 4.0 and united.height() > 4.0 and united.width() <= 8192.0 and united.height() <= 8192.0:
                cap_x0, cap_y0, cap_w, cap_h = united.x(), united.y(), united.width(), united.height()
    max_dim = max(cap_w * s, cap_h * s)
    if max_dim > _FX_MAX_OFFSCREEN_DIM:
        s = max(0.25, s * (_FX_MAX_OFFSCREEN_DIM / max_dim))
    inv_s = 1.0 / s
    eff_cache_key = (cache_key, int(round(cap_x0)), int(round(cap_y0)), int(round(cap_w)), int(round(cap_h))) if cache_key is not None else None
    if eff_cache_key is not None and eff_cache_key in _FX_CACHE:
        c_xy, edge_clipped, c_ox, c_oy, behind_passes, comp_img, bm, overlay_passes = _FX_CACHE[eff_cache_key]
        dx = float(translate_xy[0]) - float(c_xy[0])
        dy = float(translate_xy[1]) - float(c_xy[1])
        if (abs(dx) < 1e-3 and abs(dy) < 1e-3) or not edge_clipped:
            _FX_CACHE.move_to_end(eff_cache_key)
            dx_s = dx * s
            dy_s = dy * s
            for bx, by, use_screen, b_op, b_img in behind_passes:
                painter.save()
                if inv_parent_qtf is not None:
                    painter.setTransform(inv_parent_qtf, True)
                if abs(s - 1.0) > 1e-3:
                    painter.scale(inv_s, inv_s)
                if use_screen:
                    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
                painter.setOpacity(painter.opacity() * b_op)
                painter.drawImage(QPointF(bx + dx_s, by + dy_s), b_img)
                painter.restore()
            can_vec_fg = (
                bm == "normal"
                and float(getattr(layer, "layer_blur", 0.0)) <= 0.5
                and int(getattr(layer, "comp_noise", 0)) <= 0
                and int(getattr(layer, "pixelation", 0)) <= 1
                and not _has_active_art_style(layer)
                and (
                    overlay_passes is not None
                    or not (
                        getattr(layer, "fill_overlay_enabled", False)
                        or getattr(layer, "gradient_overlay_enabled", False)
                        or getattr(layer, "inner_glow_enabled", False)
                        or getattr(layer, "shading_enabled", False)
                        or getattr(layer, "rim_light_enabled", False)
                    )
                )
            )
            if render_vec_outline_fn is not None:
                render_vec_outline_fn(painter)
            if can_vec_fg:
                render_base_fn(painter)
                if overlay_passes:
                    painter.save()
                    if get_vec_clip_path_fn is not None:
                        clip_qp = get_vec_clip_path_fn(painter)
                        if clip_qp is not None:
                            painter.setClipPath(clip_qp, Qt.ClipOperation.IntersectClip)
                    if inv_parent_qtf is not None:
                        painter.setTransform(inv_parent_qtf, True)
                    if abs(s - 1.0) > 1e-3:
                        painter.scale(inv_s, inv_s)
                    base_op = painter.opacity()
                    for cmode, ov_op, ov_img in overlay_passes:
                        painter.setCompositionMode(cmode if cmode is not None else QPainter.CompositionMode.CompositionMode_SourceOver)
                        painter.setOpacity(base_op * ov_op)
                        painter.drawImage(QPointF(c_ox + dx_s, c_oy + dy_s), ov_img)
                    painter.restore()
            else:
                painter.save()
                if get_vec_clip_path_fn is not None and float(getattr(layer, "layer_blur", 0.0)) <= 0.5 and int(getattr(layer, "pixelation", 0)) <= 1:
                    clip_qp = get_vec_clip_path_fn(painter)
                    if clip_qp is not None:
                        painter.setClipPath(clip_qp, Qt.ClipOperation.IntersectClip)
                if inv_parent_qtf is not None:
                    painter.setTransform(inv_parent_qtf, True)
                if abs(s - 1.0) > 1e-3:
                    painter.scale(inv_s, inv_s)
                if bm in blend_modes and bm != "normal":
                    painter.setCompositionMode(blend_modes[bm])
                painter.drawImage(QPointF(c_ox + dx_s, c_oy + dy_s), comp_img)
                painter.restore()
            return

    sw_doc = max(4, int(round(cap_w * s)))
    sh_doc = max(4, int(round(cap_h * s)))
    src_img = QImage(sw_doc, sh_doc, QImage.Format.Format_ARGB32_Premultiplied)
    src_img.fill(Qt.GlobalColor.transparent)
    sp = QPainter(src_img)
    sp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    sp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    if abs(s - 1.0) > 1e-3:
        sp.scale(s, s)
    if abs(cap_x0) > 1e-4 or abs(cap_y0) > 1e-4:
        sp.translate(-cap_x0, -cap_y0)
    if parent_qtf is not None and not parent_qtf.isIdentity():
        sp.setTransform(parent_qtf, True)
    render_base_fn(sp)
    sp.end()

    tight = _content_bbox(src_img, return_none_if_empty=True)
    if tight is None:
        return

    blur_px = float(getattr(layer, "layer_blur", 0.0)) * s
    pix_px = int(getattr(layer, "pixelation", 0))
    noise_amt = max(0, min(255, int(getattr(layer, "comp_noise", 0))))
    noise_color = bool(getattr(layer, "art_noise_color", False))
    art_on = _has_active_art_style(layer)
    art_style_id = str(getattr(layer, "art_style", "none") or "none").lower().strip()
    art_strength = max(0.0, min(1.0, float(getattr(layer, "art_style_strength", 0.72))))
    art_scale = max(0.4, min(3.0, float(getattr(layer, "art_style_scale", 1.0))))
    sh_pad = float(getattr(layer, "shadow_blur", 12.0)) * 1.6 * s if getattr(layer, "drop_shadow", False) else 0.0
    gl_pad = float(getattr(layer, "outer_glow_radius", 18.0)) * 1.5 * s if getattr(layer, "outer_glow_enabled", False) else 0.0
    ol_pad = (float(getattr(layer, "outline_width", 5.0)) + 4.0) * s if getattr(layer, "outline_enabled", False) else 0.0
    pad = max(8, int(math.ceil(max(blur_px * 1.6, gl_pad, ol_pad, sh_pad + 6.0 * s))))
    wx0 = max(0, int(math.floor(tight.left())) - pad)
    wy0 = max(0, int(math.floor(tight.top())) - pad)
    wx1 = min(src_img.width(), int(math.ceil(tight.right())) + pad)
    wy1 = min(src_img.height(), int(math.ceil(tight.bottom())) + pad)
    if wx1 - wx0 < 2 or wy1 - wy0 < 2:
        return
    src_img = src_img.copy(wx0, wy0, wx1 - wx0, wy1 - wy0)
    ox, oy = cap_x0 * s + float(wx0), cap_y0 * s + float(wy0)

    base_img = _blur_qimage(src_img, blur_px) if blur_px > 0.5 else src_img
    if pix_px > 1:
        base_img = _pixelate_qimage(base_img, float(pix_px) * s)

    # 1. Behind passes (Drop Shadow -> Outer Glow -> Border Outline)
    behind_passes: list[tuple[float, float, bool, float, QImage]] = []
    if getattr(layer, "drop_shadow", False):
        sh_off = float(getattr(layer, "shadow_offset", 14.0)) * s
        sh_blur = float(getattr(layer, "shadow_blur", 12.0)) * s
        sh_ang = math.radians(float(getattr(layer, "shadow_direction", -45.0)))
        sh_op = max(0.0, min(1.0, float(getattr(layer, "shadow_opacity", 0.45))))
        sh_col = QColor(str(getattr(layer, "shadow_color", "#000000") or "#000000"))
        sh_dx = math.cos(sh_ang) * sh_off
        sh_dy = -math.sin(sh_ang) * sh_off
        sh_img = _tint_silhouette(base_img, sh_col)
        if sh_blur > 0.5:
            sh_img = _blur_qimage(sh_img, sh_blur)
        behind_passes.append((ox + sh_dx, oy + sh_dy, False, sh_op, sh_img))
        painter.save()
        if inv_parent_qtf is not None:
            painter.setTransform(inv_parent_qtf, True)
        if abs(s - 1.0) > 1e-3:
            painter.scale(inv_s, inv_s)
        painter.setOpacity(painter.opacity() * sh_op)
        painter.drawImage(QPointF(ox + sh_dx, oy + sh_dy), sh_img)
        painter.restore()

    if getattr(layer, "outer_glow_enabled", False):
        gl_rad = max(1.0, float(getattr(layer, "outer_glow_radius", 18.0)) * s)
        gl_int = max(0.0, min(2.0, float(getattr(layer, "outer_glow_intensity", 0.85))))
        gl_col = QColor(str(getattr(layer, "outer_glow_color", "#38BDF8") or "#38BDF8"))
        bw, bh = base_img.width(), base_img.height()
        hw, hh = max(4, bw // 2), max(4, bh // 2)
        half_base = base_img.scaled(hw, hh, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        wide_h = _blur_qimage(_dilate_silhouette(half_base, max(1.5, gl_rad * 0.28), gl_col), gl_rad * 0.45)
        wide = wide_h.scaled(bw, bh, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        tight_gl = _blur_qimage(_tint_silhouette(base_img, gl_col), max(2.0, gl_rad * 0.30))
        use_scr = gl_col.lightness() >= 90
        op_wide = min(1.0, gl_int * 0.75)
        op_tight = min(1.0, gl_int * 0.90)
        behind_passes.append((ox, oy, use_scr, op_wide, wide))
        behind_passes.append((ox, oy, use_scr, op_tight, tight_gl))
        painter.save()
        if inv_parent_qtf is not None:
            painter.setTransform(inv_parent_qtf, True)
        if abs(s - 1.0) > 1e-3:
            painter.scale(inv_s, inv_s)
        if use_scr:
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
        base_gl_op = painter.opacity()
        painter.setOpacity(base_gl_op * op_wide)
        painter.drawImage(QPointF(ox, oy), wide)
        painter.setOpacity(base_gl_op * op_tight)
        painter.drawImage(QPointF(ox, oy), tight_gl)
        painter.restore()

    if render_vec_outline_fn is None and getattr(layer, "outline_enabled", False) and float(getattr(layer, "outline_width", 5.0)) > 0.2:
        ow = float(getattr(layer, "outline_width", 5.0)) * s
        ocol = QColor(str(getattr(layer, "outline_color", "#FFFFFF") or "#FFFFFF"))
        oop = max(0.0, min(1.0, float(getattr(layer, "outline_opacity", 1.0))))
        outline_img = _dilate_silhouette(base_img, ow, ocol)
        behind_passes.append((ox, oy, False, oop, outline_img))
        painter.save()
        if inv_parent_qtf is not None:
            painter.setTransform(inv_parent_qtf, True)
        if abs(s - 1.0) > 1e-3:
            painter.scale(inv_s, inv_s)
        painter.setOpacity(painter.opacity() * oop)
        painter.drawImage(QPointF(ox, oy), outline_img)
        painter.restore()

    # 2. Inside compositing passes
    bm = str(getattr(layer, "blend_mode", "normal")).lower()
    need_inside = bool(
        getattr(layer, "fill_overlay_enabled", False)
        or getattr(layer, "gradient_overlay_enabled", False)
        or getattr(layer, "inner_glow_enabled", False)
        or getattr(layer, "shading_enabled", False)
        or getattr(layer, "rim_light_enabled", False)
    )
    overlay_only = bool(
        need_inside
        and get_vec_clip_path_fn is not None
        and blur_px <= 0.5
        and pix_px <= 1
        and noise_amt <= 0
        and not art_on
        and bm == "normal"
    )
    overlay_passes: list[tuple[QPainter.CompositionMode | None, float, QImage]] | None = [] if overlay_only else None
    comp_img: QImage | None = None
    if need_inside:
        cp: QPainter | None = None
        if not overlay_only:
            comp_img = base_img.copy()
            cp = QPainter(comp_img)
            cp.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        def _emit_inside(cmode: QPainter.CompositionMode | None, op_val: float, ov_im: QImage) -> None:
            if overlay_passes is not None:
                overlay_passes.append((cmode, op_val, ov_im))
            elif cp is not None:
                cp.save()
                if cmode is not None:
                    cp.setCompositionMode(cmode)
                cp.setOpacity(op_val)
                cp.drawImage(0, 0, ov_im)
                cp.restore()

        if getattr(layer, "fill_overlay_enabled", False):
            f_col = QColor(str(getattr(layer, "fill_overlay_color", "#38BDF8") or "#38BDF8"))
            f_op = max(0.0, min(1.0, float(getattr(layer, "fill_overlay_opacity", 0.70))))
            f_mode = str(getattr(layer, "fill_overlay_mode", "normal")).lower()
            if f_mode == "normal" or f_mode not in blend_modes:
                ov = _tint_silhouette(base_img, f_col)
                _emit_inside(None if overlay_only else QPainter.CompositionMode.CompositionMode_SourceAtop, f_op, ov)
            elif overlay_only:
                ov = _tint_silhouette(base_img, f_col)
                _emit_inside(blend_modes[f_mode], f_op, ov)
            else:
                blended = base_img.copy()
                bp = QPainter(blended)
                bp.setCompositionMode(blend_modes[f_mode])
                bp.fillRect(0, 0, blended.width(), blended.height(), f_col)
                bp.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
                bp.drawImage(0, 0, base_img)
                bp.end()
                _emit_inside(None, f_op, blended)

        if getattr(layer, "gradient_overlay_enabled", False):
            bbox = _content_bbox(base_img)
            cx_g, cy_g = bbox.center().x(), bbox.center().y()
            rad_g = max(4.0, 0.5 * math.hypot(bbox.width(), bbox.height()))
            ang_g = math.radians(float(getattr(layer, "gradient_overlay_angle", 90.0)))
            p0 = QPointF(cx_g - math.cos(ang_g) * rad_g, cy_g + math.sin(ang_g) * rad_g)
            p1 = QPointF(cx_g + math.cos(ang_g) * rad_g, cy_g - math.sin(ang_g) * rad_g)
            grad = QLinearGradient(p0, p1)
            grad.setColorAt(0.0, QColor(str(getattr(layer, "gradient_overlay_start", "#38BDF8") or "#38BDF8")))
            grad.setColorAt(1.0, QColor(str(getattr(layer, "gradient_overlay_end", "#8B5CF6") or "#8B5CF6")))

            g_img = QImage(base_img.size(), QImage.Format.Format_ARGB32_Premultiplied)
            g_img.fill(Qt.GlobalColor.transparent)
            gp = QPainter(g_img)
            gp.fillRect(QRectF(0.0, 0.0, float(g_img.width()), float(g_img.height())), grad)
            gp.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
            gp.drawImage(0, 0, base_img)
            gp.end()
            _emit_inside(None, max(0.0, min(1.0, float(getattr(layer, "gradient_overlay_opacity", 0.65)))), g_img)

        if getattr(layer, "inner_glow_enabled", False):
            ig_rad = max(1.0, float(getattr(layer, "inner_glow_radius", 12.0)) * s)
            ig_int = max(0.0, min(1.5, float(getattr(layer, "inner_glow_intensity", 0.65))))
            ig_col = QColor(str(getattr(layer, "inner_glow_color", "#FFFFFF") or "#FFFFFF"))
            ig_img = _make_inner_rim_mask(base_img, ig_col, 0.0, 0.0, ig_rad)
            ig_mode = (
                QPainter.CompositionMode.CompositionMode_Screen
                if ig_col.lightness() >= 90
                else (None if overlay_only else QPainter.CompositionMode.CompositionMode_SourceAtop)
            )
            _emit_inside(ig_mode, min(1.0, ig_int), ig_img)

        if getattr(layer, "shading_enabled", False):
            sd_off = float(getattr(layer, "shading_offset", 18.0)) * s
            sd_ang = math.radians(float(getattr(layer, "shading_direction", 315.0)))
            sd_inv = bool(getattr(layer, "shading_inverted", False))
            sign = -1.0 if sd_inv else 1.0
            dx = math.cos(sd_ang) * sd_off * sign
            dy = -math.sin(sd_ang) * sd_off * sign
            sd_col = QColor(str(getattr(layer, "shading_color", "#000000") or "#000000"))
            if sd_col.alpha() == 255:
                sd_col.setAlpha(155)
            sd_blur = float(getattr(layer, "shading_blur", 10.0)) * s
            sd_thr = int(getattr(layer, "auto_shading_threshold", 0))
            sd_con = float(getattr(layer, "shading_contraction", 0.0)) * s
            sd_img = _make_inner_rim_mask(base_img, sd_col, dx, dy, sd_blur, threshold=sd_thr, contraction=sd_con)
            sd_mode = QPainter.CompositionMode.CompositionMode_Screen if sd_col.lightness() > 140 else None
            _emit_inside(sd_mode, 1.0, sd_img)

        if getattr(layer, "rim_light_enabled", False):
            rl_w = max(1.0, float(getattr(layer, "rim_light_width", 10.0)) * s)
            rl_ang = math.radians(float(getattr(layer, "rim_light_angle", 135.0)))
            rl_blur = float(getattr(layer, "rim_light_blur", 8.0)) * s
            rl_int = max(0.0, min(1.5, float(getattr(layer, "rim_light_intensity", 0.85))))
            rl_col = QColor(str(getattr(layer, "rim_light_color", "#FFF3B0") or "#FFF3B0"))
            dx = -math.cos(rl_ang) * rl_w
            dy = math.sin(rl_ang) * rl_w
            rl_img = _make_inner_rim_mask(base_img, rl_col, dx, dy, rl_blur)
            rl_mode = (
                QPainter.CompositionMode.CompositionMode_Screen
                if rl_col.lightness() >= 80
                else (None if overlay_only else QPainter.CompositionMode.CompositionMode_SourceAtop)
            )
            _emit_inside(rl_mode, min(1.0, rl_int), rl_img)

        if cp is not None:
            cp.end()
    else:
        comp_img = base_img

    if art_on:
        if comp_img is None:
            comp_img = base_img.copy()
        comp_img = apply_art_style_qimage(
            comp_img,
            art_style_id,
            strength=art_strength,
            scale=art_scale * s,
            seed=art_seed,
        )

    if noise_amt > 0:
        if comp_img is None:
            comp_img = base_img.copy()
        comp_img = _apply_comp_noise(comp_img, noise_amt, seed=noise_seed, color_noise=noise_color)

    # 3. Draw composited foreground honoring layer blend_mode
    global _FX_CACHE_BYTES
    if eff_cache_key is not None:
        edge_clipped = (wx0 <= 1 or wy0 <= 1 or wx1 >= sw_doc - 1 or wy1 >= sh_doc - 1)
        entry = (
            (float(translate_xy[0]), float(translate_xy[1])),
            edge_clipped,
            ox,
            oy,
            behind_passes,
            comp_img,
            bm,
            overlay_passes,
        )
        eb = _fx_entry_bytes(entry)
        prev_b = _FX_CACHE_ENTRY_BYTES.pop(eff_cache_key, 0)
        if prev_b:
            _FX_CACHE_BYTES = max(0, _FX_CACHE_BYTES - prev_b)
        _FX_CACHE.pop(eff_cache_key, None)
        if eb <= _FX_CACHE_MAX_BYTES:
            _FX_CACHE[eff_cache_key] = entry
            _FX_CACHE_ENTRY_BYTES[eff_cache_key] = eb
            _FX_CACHE_BYTES += eb
            _FX_CACHE.move_to_end(eff_cache_key)
            _trim_fx_cache()
    if render_vec_outline_fn is not None:
        render_vec_outline_fn(painter)
    if (not need_inside or overlay_only) and blur_px <= 0.5 and pix_px <= 1 and noise_amt <= 0 and not art_on and bm == "normal":
        render_base_fn(painter)
        if overlay_passes:
            painter.save()
            if get_vec_clip_path_fn is not None:
                clip_qp = get_vec_clip_path_fn(painter)
                if clip_qp is not None:
                    painter.setClipPath(clip_qp, Qt.ClipOperation.IntersectClip)
            if inv_parent_qtf is not None:
                painter.setTransform(inv_parent_qtf, True)
            if abs(s - 1.0) > 1e-3:
                painter.scale(inv_s, inv_s)
            base_op = painter.opacity()
            for cmode, ov_op, ov_img in overlay_passes:
                painter.setCompositionMode(cmode if cmode is not None else QPainter.CompositionMode.CompositionMode_SourceOver)
                painter.setOpacity(base_op * ov_op)
                painter.drawImage(QPointF(ox, oy), ov_img)
            painter.restore()
    else:
        painter.save()
        if get_vec_clip_path_fn is not None and blur_px <= 0.5 and pix_px <= 1:
            clip_qp = get_vec_clip_path_fn(painter)
            if clip_qp is not None:
                painter.setClipPath(clip_qp, Qt.ClipOperation.IntersectClip)
        if inv_parent_qtf is not None:
            painter.setTransform(inv_parent_qtf, True)
        if abs(s - 1.0) > 1e-3:
            painter.scale(inv_s, inv_s)
        if bm in blend_modes and bm != "normal":
            painter.setCompositionMode(blend_modes[bm])
        if comp_img is not None:
            painter.drawImage(QPointF(ox, oy), comp_img)
        painter.restore()
