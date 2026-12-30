"""Image/video frame caching, LUT loading, and Photoshop-style media grading/FX."""
from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
import threading

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage

from src.core.interpolation.evaluator import evaluate_track
from src.core.model.layers import Layer

_MB = 1024 * 1024
_LOW_RAM_MODE: bool = False

_IMAGE_CACHE: OrderedDict[str, tuple[QImage, int, int]] = OrderedDict()
_IMAGE_CACHE_BYTES: int = 0
_IMAGE_CACHE_MAX_ITEMS: int = 48
_IMAGE_CACHE_MAX_BYTES: int = 96 * _MB

_IMAGE_LOD_CACHE: OrderedDict[tuple[str, int], tuple[QImage, int]] = OrderedDict()
_IMAGE_LOD_CACHE_BYTES: int = 0
_IMAGE_LOD_CACHE_MAX_ITEMS: int = 96
_IMAGE_LOD_CACHE_MAX_BYTES: int = 64 * _MB

_IMAGE_MASK_CACHE: OrderedDict[tuple, tuple[QImage, int]] = OrderedDict()
_IMAGE_MASK_CACHE_BYTES: int = 0
_IMAGE_MASK_CACHE_MAX_ITEMS: int = 24
_IMAGE_MASK_CACHE_MAX_BYTES: int = 24 * _MB

_VIDEO_LOCK = threading.Lock()
_THREAD_LOCAL_CAPS = threading.local()
_VIDEO_FRAME_CACHE: OrderedDict[tuple[str, int], tuple[QImage, int]] = OrderedDict()
_VIDEO_FRAME_CACHE_BYTES: int = 0
_VIDEO_FRAME_CACHE_MAX_ITEMS: int = 32
_VIDEO_FRAME_CACHE_MAX_BYTES: int = 64 * _MB

_CUBE_LUT_CACHE: OrderedDict[str, tuple[int, object]] = OrderedDict()
_CUBE_LUT_CACHE_MAX_ITEMS: int = 8


def _qimage_nbytes(img: QImage) -> int:
    try:
        return int(img.sizeInBytes())
    except Exception:
        return int(img.bytesPerLine() * max(0, img.height()))


def _trim_image_cache() -> None:
    global _IMAGE_CACHE_BYTES
    while len(_IMAGE_CACHE) > _IMAGE_CACHE_MAX_ITEMS or _IMAGE_CACHE_BYTES > _IMAGE_CACHE_MAX_BYTES:
        if len(_IMAGE_CACHE) <= 1 and _IMAGE_CACHE_BYTES > _IMAGE_CACHE_MAX_BYTES:
            break
        if not _IMAGE_CACHE:
            _IMAGE_CACHE_BYTES = 0
            break
        _, (_, nb, _) = _IMAGE_CACHE.popitem(last=False)
        _IMAGE_CACHE_BYTES = max(0, _IMAGE_CACHE_BYTES - nb)


def _trim_lod_cache() -> None:
    global _IMAGE_LOD_CACHE_BYTES
    while len(_IMAGE_LOD_CACHE) > _IMAGE_LOD_CACHE_MAX_ITEMS or _IMAGE_LOD_CACHE_BYTES > _IMAGE_LOD_CACHE_MAX_BYTES:
        if not _IMAGE_LOD_CACHE:
            _IMAGE_LOD_CACHE_BYTES = 0
            break
        _, (_, nb) = _IMAGE_LOD_CACHE.popitem(last=False)
        _IMAGE_LOD_CACHE_BYTES = max(0, _IMAGE_LOD_CACHE_BYTES - nb)


def _trim_video_cache() -> None:
    global _VIDEO_FRAME_CACHE_BYTES
    while len(_VIDEO_FRAME_CACHE) > _VIDEO_FRAME_CACHE_MAX_ITEMS or _VIDEO_FRAME_CACHE_BYTES > _VIDEO_FRAME_CACHE_MAX_BYTES:
        if not _VIDEO_FRAME_CACHE:
            _VIDEO_FRAME_CACHE_BYTES = 0
            break
        _, (_, nb) = _VIDEO_FRAME_CACHE.popitem(last=False)
        _VIDEO_FRAME_CACHE_BYTES = max(0, _VIDEO_FRAME_CACHE_BYTES - nb)


def _trim_mask_cache() -> None:
    global _IMAGE_MASK_CACHE_BYTES
    while len(_IMAGE_MASK_CACHE) > _IMAGE_MASK_CACHE_MAX_ITEMS or _IMAGE_MASK_CACHE_BYTES > _IMAGE_MASK_CACHE_MAX_BYTES:
        if not _IMAGE_MASK_CACHE:
            _IMAGE_MASK_CACHE_BYTES = 0
            break
        _, (_, nb) = _IMAGE_MASK_CACHE.popitem(last=False)
        _IMAGE_MASK_CACHE_BYTES = max(0, _IMAGE_MASK_CACHE_BYTES - nb)


def _apply_toon_effect(img: QImage, layer: Layer) -> QImage:
    """Apply cached anime cel-toon quantization and edge ink outline to *img*."""
    lvls = max(2, int(getattr(layer, "toon_quantization", 6)))
    light_off = float(getattr(layer, "toon_lightness", 0)) * 2.55
    sat_f = max(0.0, float(getattr(layer, "toon_saturation", 60)) / 60.0)
    edge_thresh = max(1, 256 - int(getattr(layer, "toon_edge_level", 216)))
    gray_lv = float(max(0, min(255, int(getattr(layer, "toon_gray_level", 96)))))
    blk = float(getattr(layer, "toon_black_level", 32))
    src_path = str(getattr(layer, "image_path", "") or "")
    ck = (
        "__toon__",
        src_path,
        int(img.width()),
        int(img.height()),
        int(img.cacheKey()),
        lvls,
        round(light_off, 2),
        round(sat_f, 3),
        edge_thresh,
        gray_lv,
        blk,
    )
    hit = _IMAGE_MASK_CACHE.get(ck)
    if hit is not None:
        _IMAGE_MASK_CACHE.move_to_end(ck)
        return hit[0]

    q_rgba = img.convertToFormat(QImage.Format.Format_RGBA8888)
    iw_t, ih_t = q_rgba.width(), q_rgba.height()
    if iw_t <= 0 or ih_t <= 0:
        return img
    buf = np.frombuffer(q_rgba.constBits(), dtype=np.uint8, count=iw_t * ih_t * 4).reshape((ih_t, iw_t, 4)).copy()
    rgb = buf[:, :, :3].astype(np.float32)
    step = 255.0 / float(lvls - 1)
    rgb = np.round(rgb / step) * step
    if abs(light_off) > 0.5:
        rgb = np.clip(rgb + light_off, 0.0, 255.0)
    gray = (0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2])[:, :, None]
    rgb = np.clip(gray + (rgb - gray) * sat_f, 0.0, 255.0)
    lum = gray[:, :, 0]
    gx = np.abs(np.diff(lum, axis=1, prepend=lum[:, :1]))
    gy = np.abs(np.diff(lum, axis=0, prepend=lum[:1, :]))
    edge_mask = (gx + gy) > float(edge_thresh)
    if gray_lv > blk:
        mid_mask = (lum > blk) & (lum <= gray_lv) & (~edge_mask)
        if np.any(mid_mask):
            rgb[mid_mask] = rgb[mid_mask] * 0.55 + (gray_lv * 0.45)
    rgb[edge_mask] = np.minimum(rgb[edge_mask], blk)
    buf[:, :, :3] = rgb.astype(np.uint8)
    out = QImage(buf.data, iw_t, ih_t, iw_t * 4, QImage.Format.Format_RGBA8888).copy()
    cache_image_mask(ck, out)
    return out


def cache_image_mask(key: tuple, img: QImage) -> None:
    """Insert an image mask into the bounded LRU mask cache."""
    global _IMAGE_MASK_CACHE_BYTES
    nb = _qimage_nbytes(img)
    old = _IMAGE_MASK_CACHE.pop(key, None)
    if old is not None:
        _IMAGE_MASK_CACHE_BYTES = max(0, _IMAGE_MASK_CACHE_BYTES - old[1])
    _IMAGE_MASK_CACHE[key] = (img, nb)
    _IMAGE_MASK_CACHE_BYTES += nb
    _trim_mask_cache()


def invalidate_image_cache(path_prefix: str | None = None) -> None:
    """Clear cached QImages and mipmap LODs (used for Photoshop PSD real-time live reload)."""
    global _IMAGE_CACHE_BYTES, _IMAGE_LOD_CACHE_BYTES, _IMAGE_MASK_CACHE_BYTES
    if path_prefix is None:
        _IMAGE_CACHE.clear()
        _IMAGE_LOD_CACHE.clear()
        _IMAGE_MASK_CACHE.clear()
        _IMAGE_CACHE_BYTES = 0
        _IMAGE_LOD_CACHE_BYTES = 0
        _IMAGE_MASK_CACHE_BYTES = 0
        return
    for k in [k for k in _IMAGE_CACHE if path_prefix in k]:
        old = _IMAGE_CACHE.pop(k, None)
        if old is not None:
            _IMAGE_CACHE_BYTES = max(0, _IMAGE_CACHE_BYTES - old[1])
    for k in [k for k in _IMAGE_LOD_CACHE if path_prefix in k[0]]:
        old = _IMAGE_LOD_CACHE.pop(k, None)
        if old is not None:
            _IMAGE_LOD_CACHE_BYTES = max(0, _IMAGE_LOD_CACHE_BYTES - old[1])
    _IMAGE_MASK_CACHE.clear()
    _IMAGE_MASK_CACHE_BYTES = 0


def release_video_caps() -> None:
    """Release OpenCV VideoCapture handles cached on the current thread."""
    caps = getattr(_THREAD_LOCAL_CAPS, "caps", None)
    if not caps:
        return
    for cap, _ in list(caps.values()):
        try:
            cap.release()
        except Exception:
            pass
    caps.clear()


def clear_media_caches(include_video_caps: bool = False) -> None:
    """Clear cached source images, mipmaps, masks, LUTs, and video frames."""
    global _VIDEO_FRAME_CACHE_BYTES
    invalidate_image_cache(None)
    with _VIDEO_LOCK:
        _VIDEO_FRAME_CACHE.clear()
        _VIDEO_FRAME_CACHE_BYTES = 0
    _CUBE_LUT_CACHE.clear()
    if include_video_caps:
        release_video_caps()


def configure_cache_limits(low_ram: bool) -> None:
    """Tune all rendering LRU cache budgets for normal vs. Low-RAM operation."""
    global _LOW_RAM_MODE
    global _IMAGE_CACHE_MAX_ITEMS, _IMAGE_CACHE_MAX_BYTES
    global _IMAGE_LOD_CACHE_MAX_ITEMS, _IMAGE_LOD_CACHE_MAX_BYTES
    global _IMAGE_MASK_CACHE_MAX_ITEMS, _IMAGE_MASK_CACHE_MAX_BYTES
    global _VIDEO_FRAME_CACHE_MAX_ITEMS, _VIDEO_FRAME_CACHE_MAX_BYTES
    global _CUBE_LUT_CACHE_MAX_ITEMS
    _LOW_RAM_MODE = bool(low_ram)
    if _LOW_RAM_MODE:
        _IMAGE_CACHE_MAX_ITEMS, _IMAGE_CACHE_MAX_BYTES = 20, 32 * _MB
        _IMAGE_LOD_CACHE_MAX_ITEMS, _IMAGE_LOD_CACHE_MAX_BYTES = 48, 24 * _MB
        _IMAGE_MASK_CACHE_MAX_ITEMS, _IMAGE_MASK_CACHE_MAX_BYTES = 10, 10 * _MB
        _VIDEO_FRAME_CACHE_MAX_ITEMS, _VIDEO_FRAME_CACHE_MAX_BYTES = 12, 20 * _MB
        _CUBE_LUT_CACHE_MAX_ITEMS = 4
    else:
        _IMAGE_CACHE_MAX_ITEMS, _IMAGE_CACHE_MAX_BYTES = 48, 96 * _MB
        _IMAGE_LOD_CACHE_MAX_ITEMS, _IMAGE_LOD_CACHE_MAX_BYTES = 96, 64 * _MB
        _IMAGE_MASK_CACHE_MAX_ITEMS, _IMAGE_MASK_CACHE_MAX_BYTES = 24, 24 * _MB
        _VIDEO_FRAME_CACHE_MAX_ITEMS, _VIDEO_FRAME_CACHE_MAX_BYTES = 32, 64 * _MB
        _CUBE_LUT_CACHE_MAX_ITEMS = 8
    _trim_image_cache()
    _trim_lod_cache()
    _trim_mask_cache()
    with _VIDEO_LOCK:
        _trim_video_cache()
    while len(_CUBE_LUT_CACHE) > _CUBE_LUT_CACHE_MAX_ITEMS:
        _CUBE_LUT_CACHE.popitem(last=False)
    try:
        from src.engine.rendering.layer_fx import configure_fx_cache_limits
        configure_fx_cache_limits(_LOW_RAM_MODE)
    except Exception:
        pass
    try:
        from src.engine.rendering.vector_layer import configure_vector_cache_limits
        configure_vector_cache_limits(_LOW_RAM_MODE)
    except Exception:
        pass
    try:
        from src.engine.rendering.lighting import configure_light_cache_limits
        configure_light_cache_limits(_LOW_RAM_MODE)
    except Exception:
        pass
    try:
        from src.engine.rendering.vector_brushes import configure_abr_cache_limits
        configure_abr_cache_limits(_LOW_RAM_MODE)
    except Exception:
        pass


def get_render_cache_bytes() -> int:
    """Return approximate total bytes held across rendering caches."""
    total = _IMAGE_CACHE_BYTES + _IMAGE_LOD_CACHE_BYTES + _IMAGE_MASK_CACHE_BYTES + _VIDEO_FRAME_CACHE_BYTES
    try:
        from src.engine.rendering.layer_fx import get_fx_cache_bytes
        total += get_fx_cache_bytes()
    except Exception:
        pass
    try:
        from src.engine.rendering.vector_layer import get_vector_cache_bytes
        total += get_vector_cache_bytes()
    except Exception:
        pass
    return total


def clear_all_render_caches(*, include_video_caps: bool = False, include_puppet: bool = True) -> None:
    """Flush every bounded render cache (media, FX, vector snapshots, lights, ABR, QPixmapCache)."""
    clear_media_caches(include_video_caps=include_video_caps)
    try:
        from src.engine.rendering.layer_fx import invalidate_layer_fx_cache
        invalidate_layer_fx_cache(None)
    except Exception:
        pass
    try:
        from src.engine.rendering.vector_layer import invalidate_vector_layer_cache
        invalidate_vector_layer_cache(None)
    except Exception:
        pass
    try:
        from src.engine.rendering.lighting import clear_light_layer_cache
        clear_light_layer_cache()
    except Exception:
        pass
    try:
        from src.engine.rendering.vector_brushes import clear_abr_cache
        clear_abr_cache()
    except Exception:
        pass
    if include_puppet:
        try:
            from src.core.rigging.puppet_warp import clear_puppet_caches
            clear_puppet_caches()
        except Exception:
            pass
    try:
        from PySide6.QtGui import QPixmapCache
        QPixmapCache.clear()
    except Exception:
        pass


def _get_thread_caps() -> dict[str, tuple[object, int]]:
    caps = getattr(_THREAD_LOCAL_CAPS, "caps", None)
    if caps is None:
        caps = {}
        _THREAD_LOCAL_CAPS.caps = caps
    return caps


def _load_cube_lut(path: str):
    if path in _CUBE_LUT_CACHE:
        _CUBE_LUT_CACHE.move_to_end(path)
        return _CUBE_LUT_CACHE[path]
    try:
        size = 0
        rows = []
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith("#"):
                    continue
                if s.upper().startswith("LUT_3D_SIZE"):
                    size = int(s.split()[1])
                    continue
                if s[0].isdigit() or s[0] == "-" or s[0] == ".":
                    parts = s.split()
                    if len(parts) >= 3:
                        rows.append((float(parts[0]), float(parts[1]), float(parts[2])))
        if size > 1 and len(rows) >= size * size * size:
            arr = np.array(rows[: size * size * size], dtype=np.float32).reshape((size, size, size, 3))
            _CUBE_LUT_CACHE[path] = (size, arr)
            _CUBE_LUT_CACHE.move_to_end(path)
            while len(_CUBE_LUT_CACHE) > _CUBE_LUT_CACHE_MAX_ITEMS:
                _CUBE_LUT_CACHE.popitem(last=False)
            return size, arr
    except Exception:
        pass
    return None


def _apply_media_fx(
    qimg: QImage,
    layer: Layer,
    frame: float = 0.0,
    smart_cur_deltas: dict[str, float] | None = None,
) -> QImage:
    """Apply Green Screen (Chroma Key), Face Filter, Color LUT, and Lightroom grading."""
    def _fx(attr: str, default):
        trk = layer.tracks.get(attr) if getattr(layer, "tracks", None) else None
        val = evaluate_track(trk, frame) if (trk is not None and trk.keyframes) else getattr(layer, attr, default)
        if smart_cur_deltas and attr in smart_cur_deltas and isinstance(val, (int, float)) and not isinstance(val, bool):
            val = float(val) + float(smart_cur_deltas[attr])
        return val

    ck_on = bool(_fx("chroma_key_enabled", False))
    fs = float(_fx("face_smooth", 0.0))
    fb = float(_fx("face_brighten", 0.0))
    lut = str(_fx("color_lut", "none") or "none")
    exp = float(_fx("color_exposure", 0.0))
    con = float(_fx("color_contrast", 0.0))
    sat = float(_fx("color_saturation", 0.0))
    tmp = float(_fx("color_temperature", 0.0))
    hil = float(_fx("color_highlights", 0.0))
    shd = float(_fx("color_shadows", 0.0))
    bril = float(_fx("color_brilliance", 0.0))
    sharp = float(_fx("color_sharpen", 0.0))
    clar = float(_fx("color_clarity", 0.0))
    wht = float(_fx("color_whites", 0.0))
    blk = float(_fx("color_blacks", 0.0))
    hue_s = float(_fx("color_hue", 0.0))
    fade = float(_fx("color_fade", 0.0))
    vig = float(_fx("color_vignette", 0.0))
    grain = float(_fx("color_grain", 0.0))
    disp = float(_fx("displacement_strength", 0.0))

    if (
        not ck_on
        and fs <= 0.01
        and fb <= 0.01
        and lut == "none"
        and abs(exp) <= 0.01
        and abs(con) <= 0.01
        and abs(sat) <= 0.01
        and abs(tmp) <= 0.01
        and abs(hil) <= 0.01
        and abs(shd) <= 0.01
        and abs(bril) <= 0.01
        and sharp <= 0.01
        and abs(clar) <= 0.01
        and abs(wht) <= 0.01
        and abs(blk) <= 0.01
        and abs(hue_s) <= 0.01
        and fade <= 0.01
        and abs(vig) <= 0.01
        and grain <= 0.01
        and disp <= 0.01
    ):
        return qimg

    src = qimg.convertToFormat(QImage.Format.Format_RGBA8888)
    w, h = src.width(), src.height()
    if w <= 0 or h <= 0:
        return qimg
    ptr = src.constBits()
    arr = np.frombuffer(ptr, dtype=np.uint8, count=h * src.bytesPerLine()).reshape((h, src.bytesPerLine()))[:, : w * 4].reshape((h, w, 4)).copy()

    # Fast 256-entry uint8 LUT for per-channel Lightroom + LUT presets (runs in <2ms via cv2.LUT)
    x_lut = np.linspace(0.0, 1.0, 256, dtype=np.float32)
    ch_luts = [x_lut.copy(), x_lut.copy(), x_lut.copy()]
    if fb > 0.01:
        for c_i in range(3):
            ch_luts[c_i] = np.clip(ch_luts[c_i] + fb * 0.16 * (1.0 - ch_luts[c_i] * 0.5), 0.0, 1.0)
    if abs(exp) > 0.01:
        g_exp = 2.0 ** exp
        for c_i in range(3):
            ch_luts[c_i] = np.clip(ch_luts[c_i] * g_exp, 0.0, 1.0)
    if abs(tmp) > 0.01:
        ch_luts[0] = np.clip(ch_luts[0] + tmp * 0.14, 0.0, 1.0)
        ch_luts[2] = np.clip(ch_luts[2] - tmp * 0.14, 0.0, 1.0)
    if abs(con) > 0.01:
        c_mul = 1.0 + con * 0.9
        for c_i in range(3):
            ch_luts[c_i] = np.clip((ch_luts[c_i] - 0.5) * c_mul + 0.5, 0.0, 1.0)
    if abs(hil) > 0.01:
        for c_i in range(3):
            ch_luts[c_i] = np.clip(ch_luts[c_i] + (hil * 0.28) * (ch_luts[c_i] ** 2), 0.0, 1.0)
    if abs(shd) > 0.01:
        for c_i in range(3):
            ch_luts[c_i] = np.clip(ch_luts[c_i] + (shd * 0.28) * ((1.0 - ch_luts[c_i]) ** 2), 0.0, 1.0)
    if abs(bril) > 0.01:
        # Midtone brilliance boost/reduce without clipping extremes
        for c_i in range(3):
            mid_w = 4.0 * ch_luts[c_i] * (1.0 - ch_luts[c_i])
            ch_luts[c_i] = np.clip(ch_luts[c_i] + (bril * 0.28) * mid_w, 0.0, 1.0)
    if abs(wht) > 0.01:
        for c_i in range(3):
            ch_luts[c_i] = np.clip(ch_luts[c_i] + (wht * 0.30) * (ch_luts[c_i] ** 3), 0.0, 1.0)
    if abs(blk) > 0.01:
        for c_i in range(3):
            ch_luts[c_i] = np.clip(ch_luts[c_i] + (blk * 0.30) * ((1.0 - ch_luts[c_i]) ** 3), 0.0, 1.0)
    if fade > 0.01:
        lift = fade * 0.24
        for c_i in range(3):
            ch_luts[c_i] = np.clip(ch_luts[c_i] * (1.0 - lift * 0.7) + lift, 0.0, 1.0)
    if lut == "warm_cinema":
        ch_luts[0] = np.clip(ch_luts[0] * 1.08 + 0.03, 0.0, 1.0)
        ch_luts[2] = np.clip(ch_luts[2] * 0.90, 0.0, 1.0)
    elif lut == "cool_teal":
        ch_luts[0] = np.clip(ch_luts[0] * 0.88, 0.0, 1.0)
        ch_luts[1] = np.clip(ch_luts[1] * 1.03, 0.0, 1.0)
        ch_luts[2] = np.clip(ch_luts[2] * 1.10 + 0.03, 0.0, 1.0)
    elif lut == "vintage_film":
        for c_i in range(3):
            ch_luts[c_i] = np.clip(ch_luts[c_i] * 0.92 + 0.05, 0.0, 1.0)
        ch_luts[0] = np.clip(ch_luts[0] * 1.06, 0.0, 1.0)
        ch_luts[2] = np.clip(ch_luts[2] * 0.88 + 0.04, 0.0, 1.0)
    elif lut == "high_contrast":
        for c_i in range(3):
            ch_luts[c_i] = np.clip((ch_luts[c_i] - 0.5) * 1.35 + 0.5, 0.0, 1.0)

    lut_u8 = np.stack([(c * 255.0).astype(np.uint8) for c in ch_luts], axis=1)  # (256, 3)
    try:
        import cv2
        arr[:, :, :3] = cv2.LUT(arr[:, :, :3], lut_u8.reshape(256, 1, 3))
    except Exception:
        for c_i in range(3):
            arr[:, :, c_i] = lut_u8[arr[:, :, c_i], c_i]

    # Face Smooth (fast downscaled bilateral)
    if fs > 0.01:
        try:
            import cv2
            small = cv2.resize(arr[:, :, :3], (max(2, w // 2), max(2, h // 2)), interpolation=cv2.INTER_LINEAR)
            sm = cv2.bilateralFilter(small, 7, 45, 45)
            sm_full = cv2.resize(sm, (w, h), interpolation=cv2.INTER_LINEAR)
            blend = min(0.85, fs * 0.85)
            arr[:, :, :3] = cv2.addWeighted(arr[:, :, :3], 1.0 - blend, sm_full, blend, 0.0)
        except Exception:
            pass

    # Sharpen / Clarity (fast OpenCV unsharp mask)
    if sharp > 0.01 or abs(clar) > 0.01:
        try:
            import cv2
            if sharp > 0.01:
                bl = cv2.GaussianBlur(arr[:, :, :3], (0, 0), 1.4)
                arr[:, :, :3] = cv2.addWeighted(arr[:, :, :3], 1.0 + sharp * 1.4, bl, -sharp * 1.4, 0.0)
            if abs(clar) > 0.01:
                bl_c = cv2.GaussianBlur(arr[:, :, :3], (0, 0), 6.0)
                arr[:, :, :3] = cv2.addWeighted(arr[:, :, :3], 1.0 + clar * 0.85, bl_c, -clar * 0.85, 0.0)
        except Exception:
            pass

    # Hue shift via OpenCV HSV
    if abs(hue_s) > 0.01:
        try:
            import cv2
            hsv = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2HSV)
            shift = int(round(hue_s * 90.0))
            hsv[:, :, 0] = ((hsv[:, :, 0].astype(np.int16) + shift) % 180).astype(np.uint8)
            arr[:, :, :3] = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)
        except Exception:
            pass

    need_float = (
        ck_on
        or abs(sat) > 0.01
        or abs(vig) > 0.01
        or grain > 0.01
        or lut in ("bw_noir", "anime_vivid")
        or (lut not in ("none", "") and lut.lower().endswith(".cube"))
    )
    if need_float:
        rgb = arr[:, :, :3].astype(np.float32) / 255.0
        alpha = arr[:, :, 3].astype(np.float32) / 255.0
        if abs(sat) > 0.01:
            luma = (0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2])[:, :, None]
            rgb = np.clip(luma + (rgb - luma) * (1.0 + sat), 0.0, 1.0)
        if abs(vig) > 0.01:
            yv = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
            xv = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
            r2 = np.clip(xv * xv + yv * yv, 0.0, 2.0)[:, :, None]
            if vig > 0.0:
                rgb = np.clip(rgb * (1.0 - r2 * (vig * 0.45)), 0.0, 1.0)
            else:
                rgb = np.clip(rgb + r2 * (-vig * 0.35), 0.0, 1.0)
        if grain > 0.01:
            rng_g = np.random.default_rng(int(frame) + 1337)
            noise_g = rng_g.normal(0.0, grain * 0.11, size=(h, w, 1)).astype(np.float32)
            rgb = np.clip(rgb + noise_g, 0.0, 1.0)
        if lut == "bw_noir":
            luma = (0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2])[:, :, None]
            rgb = np.clip((np.repeat(luma, 3, axis=2) - 0.5) * 1.25 + 0.5, 0.0, 1.0)
        elif lut == "anime_vivid":
            luma = (0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2])[:, :, None]
            rgb = np.clip(luma + (rgb - luma) * 1.35, 0.0, 1.0)
            rgb = np.clip((rgb - 0.5) * 1.12 + 0.52, 0.0, 1.0)
        elif lut not in ("none", "") and lut.lower().endswith(".cube"):
            loaded = _load_cube_lut(lut)
            if loaded is not None:
                sz, table = loaded
                idx = np.clip((rgb * (sz - 1)).round().astype(np.int32), 0, sz - 1)
                rgb = np.clip(table[idx[:, :, 2], idx[:, :, 1], idx[:, :, 0]], 0.0, 1.0)
        if ck_on:
            kc = QColor(getattr(layer, "chroma_key_color", "#00B140") or "#00B140")
            if not kc.isValid():
                kc = QColor("#00B140")
            kr, kg, kb = kc.redF(), kc.greenF(), kc.blueF()
            dist = np.sqrt((rgb[:, :, 0] - kr) ** 2 + (rgb[:, :, 1] - kg) ** 2 + (rgb[:, :, 2] - kb) ** 2) / 1.732
            tol = max(0.02, float(getattr(layer, "chroma_key_tolerance", 0.28)))
            soft = max(0.01, float(getattr(layer, "chroma_key_softness", 0.12)))
            key_a = np.clip((dist - tol) / soft, 0.0, 1.0)
            alpha = alpha * key_a
            if kg > kr and kg > kb:
                max_rb = np.maximum(rgb[:, :, 0], rgb[:, :, 2])
                spill = np.clip(rgb[:, :, 1] - max_rb, 0.0, 1.0)
                rgb[:, :, 1] = np.clip(rgb[:, :, 1] - spill * 0.55 * (1.0 - key_a * 0.5), 0.0, 1.0)
        arr[:, :, :3] = (np.clip(rgb, 0.0, 1.0) * 255.0).astype(np.uint8)
        arr[:, :, 3] = (np.clip(alpha, 0.0, 1.0) * 255.0).astype(np.uint8)

    if disp > 0.01:
        try:
            import cv2
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            amp = disp * max(4.0, min(w, h) * 0.04)
            map_x = xx + amp * np.sin(yy * 0.045 + xx * 0.015)
            map_y = yy + amp * 0.65 * np.cos(xx * 0.04 + yy * 0.015)
            arr = cv2.remap(
                arr,
                map_x,
                map_y,
                cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=(0, 0, 0, 0),
            )
        except Exception:
            pass
    return QImage(arr.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()


def _get_video_frame_qimage(video_path: str, frame_idx: int) -> QImage | None:
    """Thread-safe stream & LRU-cache a single video frame via OpenCV without pre-decoding."""
    global _VIDEO_FRAME_CACHE_BYTES
    if not video_path or frame_idx < 0:
        return None
    key = (video_path, int(frame_idx))
    with _VIDEO_LOCK:
        hit = _VIDEO_FRAME_CACHE.get(key)
        if hit is not None:
            _VIDEO_FRAME_CACHE.move_to_end(key)
            return hit[0]
    try:
        import cv2
        caps = _get_thread_caps()
        cap_entry = caps.get(video_path)
        if cap_entry is None:
            max_caps = 3 if _LOW_RAM_MODE else 6
            if len(caps) >= max_caps:
                old_k = next(iter(caps))
                old_cap, _ = caps.pop(old_k)
                try:
                    old_cap.release()
                except Exception:
                    pass
            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                return None
            try:
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 2)
            except Exception:
                pass
            last_idx = -1
        else:
            cap, last_idx = cap_entry
        delta = frame_idx - last_idx
        if 1 < delta <= 12:
            for _ in range(delta - 1):
                cap.grab()
        elif delta != 1:
            cap.set(cv2.CAP_PROP_POS_FRAMES, float(frame_idx))
        ok, bgr = cap.read()
        if not ok or bgr is None:
            caps[video_path] = (cap, -2)
            return None
        caps[video_path] = (cap, frame_idx)
        h0, w0 = bgr.shape[:2]
        max_w = 960 if _LOW_RAM_MODE else 1280
        if w0 > max_w:
            nh = max(2, int(round(h0 * (float(max_w) / w0))))
            bgr = cv2.resize(bgr, (max_w, nh), interpolation=cv2.INTER_LINEAR)
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        qim = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()
        nb = _qimage_nbytes(qim)
        with _VIDEO_LOCK:
            old = _VIDEO_FRAME_CACHE.pop(key, None)
            if old is not None:
                _VIDEO_FRAME_CACHE_BYTES = max(0, _VIDEO_FRAME_CACHE_BYTES - old[1])
            _VIDEO_FRAME_CACHE[key] = (qim, nb)
            _VIDEO_FRAME_CACHE_BYTES += nb
            _trim_video_cache()
        return qim
    except Exception:
        return None


def _get_cached_image(path: str) -> QImage | None:
    global _IMAGE_CACHE_BYTES, _IMAGE_LOD_CACHE_BYTES
    if not path:
        return None
    p = Path(path)
    try:
        mtime_ns = p.stat().st_mtime_ns
    except OSError:
        return None
    cached = _IMAGE_CACHE.get(path)
    if cached is not None:
        if cached[2] == mtime_ns:
            _IMAGE_CACHE.move_to_end(path)
            return cached[0]
        # File changed on disk: evict stale image & its LOD mipmaps
        old = _IMAGE_CACHE.pop(path, None)
        if old is not None:
            _IMAGE_CACHE_BYTES = max(0, _IMAGE_CACHE_BYTES - old[1])
        for lk in [k for k in _IMAGE_LOD_CACHE if k[0] == path]:
            old_lod = _IMAGE_LOD_CACHE.pop(lk, None)
            if old_lod is not None:
                _IMAGE_LOD_CACHE_BYTES = max(0, _IMAGE_LOD_CACHE_BYTES - old_lod[1])
    img = QImage(path)
    if not img.isNull():
        if img.format() != QImage.Format.Format_ARGB32_Premultiplied:
            img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        nb = _qimage_nbytes(img)
        if nb <= _IMAGE_CACHE_MAX_BYTES:
            _IMAGE_CACHE[path] = (img, nb, mtime_ns)
            _IMAGE_CACHE_BYTES += nb
            _trim_image_cache()
        return img
    return None


def _get_cached_image_lod(path: str, max_screen_px: float) -> QImage | None:
    """Return a premultiplied mipmap QImage sized appropriately for *max_screen_px*."""
    global _IMAGE_LOD_CACHE_BYTES
    full = _get_cached_image(path)
    if full is None:
        return None
    orig_max = max(full.width(), full.height())
    if orig_max <= 320 or max_screen_px <= 0.0:
        return full
    # Pick smallest power-of-two LOD bucket that stays crisp at current zoom
    need = max_screen_px * (1.0 if _LOW_RAM_MODE else 1.15)
    bucket = 0
    for b in (256, 512, 1024, 2048):
        if need <= b and orig_max > int(b * 1.35):
            bucket = b
            break
    if bucket == 0:
        return full
    key = (path, bucket)
    hit = _IMAGE_LOD_CACHE.get(key)
    if hit is not None:
        _IMAGE_LOD_CACHE.move_to_end(key)
        return hit[0]
    lod = full.scaled(
        bucket,
        bucket,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    if lod.format() != QImage.Format.Format_ARGB32_Premultiplied:
        lod = lod.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    nb = _qimage_nbytes(lod)
    _IMAGE_LOD_CACHE[key] = (lod, nb)
    _IMAGE_LOD_CACHE_BYTES += nb
    _trim_lod_cache()
    return lod
