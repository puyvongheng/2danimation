from __future__ import annotations

import json
import re
import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class AbrBrushTip:
    """Decoded Photoshop .abr brush tip (grayscale alpha mask, 0..255)."""

    preset_id: str
    pack_name: str
    name: str
    alpha: np.ndarray  # shape (H, W), dtype uint8
    spacing: float = 0.28
    rgba: np.ndarray | None = None  # optional full-color (H, W, 4) uint8 RGBA stamp


_ABR_REGISTRY: dict[str, AbrBrushTip] = {}
_LOADED_SAVED = False


def get_brushes_dir() -> Path:
    """Return the persistent folder for cached .abr brush packs."""
    from src.core.serialization.project_io import get_projects_root

    d = get_projects_root() / "_brushes"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _unpack_packbits(raw: bytes, height: int, width: int) -> np.ndarray:
    """Decode Photoshop PackBits RLE scanlines into an (H, W) uint8 array."""
    if height <= 0 or width <= 0:
        return np.zeros((1, 1), dtype=np.uint8)
    header_bytes = height * 2
    if len(raw) < header_bytes:
        return np.zeros((height, width), dtype=np.uint8)
    counts = struct.unpack(f">{height}H", raw[:header_bytes])
    pos = header_bytes
    out = np.zeros((height, width), dtype=np.uint8)
    raw_len = len(raw)
    for r, clen in enumerate(counts):
        row = bytearray()
        end = min(raw_len, pos + clen)
        while pos < end and len(row) < width:
            n = raw[pos]
            pos += 1
            if n < 128:
                cnt = min(n + 1, end - pos)
                row.extend(raw[pos : pos + cnt])
                pos += cnt
            elif n > 128 and pos < end:
                cnt = 257 - n
                val = raw[pos]
                pos += 1
                row.extend([val] * cnt)
        if row:
            take = min(len(row), width)
            out[r, :take] = np.frombuffer(bytes(row[:take]), dtype=np.uint8)
    return out


def _downsample_alpha(arr: np.ndarray, max_size: int) -> np.ndarray:
    """Downsample a large brush tip to at most max_size on its longest side using pure NumPy."""
    h, w = arr.shape[:2]
    if max(h, w) <= max_size:
        return np.ascontiguousarray(arr, dtype=np.uint8)
    scale = max_size / float(max(h, w))
    nh = max(1, int(round(h * scale)))
    nw = max(1, int(round(w * scale)))
    ys = np.linspace(0, h - 1, nh).astype(np.int32)
    xs = np.linspace(0, w - 1, nw).astype(np.int32)
    return np.ascontiguousarray(arr[np.ix_(ys, xs)], dtype=np.uint8)


def _extract_desc_names(desc: bytes) -> list[str]:
    """Extract unique brush preset names from an 8BIMdesc block."""
    seen: list[str] = []
    for m in re.finditer(b"Nm  TEXT", desc):
        p = m.end()
        if p + 4 > len(desc):
            continue
        cnt = struct.unpack(">I", desc[p : p + 4])[0]
        if cnt <= 0 or cnt > 256 or p + 4 + cnt * 2 > len(desc):
            continue
        name = desc[p + 4 : p + 4 + cnt * 2].decode("utf-16-be", errors="ignore").rstrip("\x00").strip()
        if name and (not seen or seen[-1] != name):
            seen.append(name)
    return seen


def parse_abr_file(abr_path: str | Path, max_tip_size: int = 256) -> list[AbrBrushTip]:
    """Parse a Photoshop .abr (v6+) file into a list of AbrBrushTip objects."""
    p = Path(abr_path)
    data = p.read_bytes()
    if len(data) < 16:
        return []
    ver, sub = struct.unpack(">HH", data[:4])
    if ver < 6:
        raise ValueError(f"Unsupported legacy .abr version {ver} (requires Photoshop v6+)")

    pack_name = p.stem
    safe_pack = re.sub(r"[^a-zA-Z0-9_-]+", "_", pack_name).strip("_") or "pack"
    samp_block: bytes | None = None
    desc_names: list[str] = []

    pos = 4
    while pos + 12 <= len(data):
        sig = data[pos : pos + 4]
        if sig != b"8BIM":
            break
        tag = data[pos + 4 : pos + 8]
        blen = struct.unpack(">I", data[pos + 8 : pos + 12])[0]
        body = data[pos + 12 : pos + 12 + blen]
        if tag == b"samp":
            samp_block = body
        elif tag == b"desc":
            desc_names = _extract_desc_names(body)
        pos += 12 + blen

    if not samp_block:
        return []

    tips: list[AbrBrushTip] = []
    sp = 0
    idx = 0
    while sp + 4 <= len(samp_block):
        slen = struct.unpack(">I", samp_block[sp : sp + 4])[0]
        sp += 4
        if slen == 0 or sp + slen > len(samp_block):
            break
        sample = samp_block[sp : sp + slen]
        sp += slen
        if slen % 4:
            sp += 4 - (slen % 4)

        # In v6 sub=1, 37 bytes header + 264; in sub=2, 1-byte id_len + id + 264.
        if sub == 1:
            hdr_off = 37 + 264
        else:
            id_len = sample[0] if len(sample) > 0 else 0
            hdr_off = 1 + id_len + 264

        if hdr_off + 19 > len(sample):
            idx += 1
            continue
        top, left, bottom, right, depth, comp = struct.unpack(">IIIIHB", sample[hdr_off : hdr_off + 19])
        h = bottom - top
        w = right - left
        if h <= 0 or w <= 0 or h > 16000 or w > 16000:
            idx += 1
            continue

        pixel_raw = sample[hdr_off + 19 :]
        if comp == 1:
            arr = _unpack_packbits(pixel_raw, h, w)
        elif comp == 0:
            needed = h * w * (2 if depth == 16 else 1)
            buf = pixel_raw[:needed]
            if depth == 16 and len(buf) == h * w * 2:
                arr16 = np.frombuffer(buf, dtype=">u2").reshape((h, w))
                arr = (arr16 >> 8).astype(np.uint8)
            elif len(buf) == h * w:
                arr = np.frombuffer(buf, dtype=np.uint8).reshape((h, w))
            else:
                arr = np.zeros((h, w), dtype=np.uint8)
        else:
            idx += 1
            continue

        small = _downsample_alpha(arr, max_tip_size)
        bname = desc_names[idx] if idx < len(desc_names) else f"Brush {idx + 1}"
        pid = f"abr:{safe_pack}:{idx}"
        tips.append(AbrBrushTip(preset_id=pid, pack_name=pack_name, name=bname, alpha=small))
        idx += 1

    return tips


def _save_pack_to_disk(safe_pack: str, pack_name: str, tips: list[AbrBrushTip]) -> None:
    """Persist a brush pack (tips.npz + index.json) to the brush cache directory."""
    if not tips:
        return
    pack_dir = get_brushes_dir() / safe_pack
    pack_dir.mkdir(parents=True, exist_ok=True)
    arrays = {f"b_{i}": tip.alpha for i, tip in enumerate(tips)}
    for i, tip in enumerate(tips):
        if tip.rgba is not None:
            arrays[f"rgba_{i}"] = tip.rgba
    np.savez_compressed(str(pack_dir / "tips.npz"), **arrays)
    meta = {
        "pack_name": pack_name,
        "brushes": [{"preset_id": t.preset_id, "name": t.name, "spacing": t.spacing} for t in tips],
    }
    (pack_dir / "index.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    for tip in tips:
        _ABR_REGISTRY[tip.preset_id] = tip


def import_abr_pack(abr_path: str | Path) -> list[AbrBrushTip]:
    """Parse an .abr file, cache its brush tips to disk, and register them."""
    tips = parse_abr_file(abr_path)
    if not tips:
        return []
    safe_pack = tips[0].preset_id.split(":")[1]
    _save_pack_to_disk(safe_pack, tips[0].pack_name, tips)
    return tips


def load_saved_abr_packs() -> list[AbrBrushTip]:
    """Load all previously imported .abr packs from disk cache."""
    global _LOADED_SAVED
    if not _LOADED_SAVED:
        _LOADED_SAVED = True
        root = get_brushes_dir()
        for pack_dir in sorted(root.iterdir()):
            idx_file = pack_dir / "index.json"
            npz_file = pack_dir / "tips.npz"
            if not idx_file.exists() or not npz_file.exists():
                continue
            try:
                meta = json.loads(idx_file.read_text(encoding="utf-8"))
                pack_name = meta.get("pack_name", pack_dir.name)
                with np.load(str(npz_file)) as data:
                    for i, binfo in enumerate(meta.get("brushes", [])):
                        key = f"b_{i}"
                        if key in data:
                            pid = str(binfo["preset_id"])
                            rkey = f"rgba_{i}"
                            rgba_arr = np.array(data[rkey], dtype=np.uint8) if rkey in data else None
                            _ABR_REGISTRY[pid] = AbrBrushTip(
                                preset_id=pid,
                                pack_name=pack_name,
                                name=str(binfo.get("name", f"Brush {i + 1}")),
                                alpha=np.array(data[key], dtype=np.uint8),
                                spacing=float(binfo.get("spacing", 0.28)),
                                rgba=rgba_arr,
                            )
            except Exception:
                continue
    return list(_ABR_REGISTRY.values())


def get_abr_tip(preset_id: str) -> AbrBrushTip | None:
    """Return an AbrBrushTip by preset_id (loading saved packs on first lookup)."""
    if not _LOADED_SAVED:
        load_saved_abr_packs()
    return _ABR_REGISTRY.get(preset_id)


def list_abr_tips() -> list[AbrBrushTip]:
    """Return all currently registered AbrBrushTips."""
    if not _LOADED_SAVED:
        load_saved_abr_packs()
    return list(_ABR_REGISTRY.values())


def _crop_and_normalize_alpha(alpha: np.ndarray, max_size: int = 256) -> np.ndarray:
    """Tightly crop non-zero alpha region and downsample to max_size."""
    arr = np.asarray(alpha, dtype=np.uint8)
    ys, xs = np.nonzero(arr > 4)
    if len(ys) > 0 and len(xs) > 0:
        arr = arr[int(ys.min()) : int(ys.max()) + 1, int(xs.min()) : int(xs.max()) + 1]
    return _downsample_alpha(arr, max_size)


def create_custom_brush(
    name: str,
    alpha: np.ndarray,
    spacing: float = 0.25,
    pack_name: str = "My Brushes",
    rgba: np.ndarray | None = None,
) -> AbrBrushTip:
    """Create and persist a custom user brush from a 2D uint8 alpha mask (and optional RGBA)."""
    if not _LOADED_SAVED:
        load_saved_abr_packs()
    safe_pack = re.sub(r"[^a-zA-Z0-9_-]+", "_", pack_name).strip("_") or "My_Brushes"
    existing = [t for t in _ABR_REGISTRY.values() if t.preset_id.startswith(f"abr:{safe_pack}:")]
    clean_alpha = _crop_and_normalize_alpha(alpha)
    clean_rgba: np.ndarray | None = None
    if rgba is not None:
        r_arr = np.asarray(rgba, dtype=np.uint8)
        ys, xs = np.nonzero(r_arr[..., 3] > 4)
        if len(ys) > 0 and len(xs) > 0:
            r_arr = r_arr[int(ys.min()):int(ys.max()) + 1, int(xs.min()):int(xs.max()) + 1]
        h0, w0 = r_arr.shape[:2]
        if max(h0, w0) > 256:
            step = max(1, int(np.ceil(max(h0, w0) / 256.0)))
            r_arr = r_arr[::step, ::step]
        clean_rgba = np.ascontiguousarray(r_arr, dtype=np.uint8)
    idx = len(existing)
    pid = f"abr:{safe_pack}:{idx}"
    while pid in _ABR_REGISTRY:
        idx += 1
        pid = f"abr:{safe_pack}:{idx}"
    tip = AbrBrushTip(
        preset_id=pid,
        pack_name=pack_name,
        name=name.strip() or f"Custom Brush {idx + 1}",
        alpha=clean_alpha,
        spacing=max(0.05, min(2.0, float(spacing))),
        rgba=clean_rgba,
    )
    existing.append(tip)
    _save_pack_to_disk(safe_pack, pack_name, existing)
    return tip


def update_custom_brush(
    preset_id: str,
    name: str | None = None,
    spacing: float | None = None,
    alpha: np.ndarray | None = None,
) -> AbrBrushTip | None:
    """Update an existing brush's name, spacing, or alpha mask and persist to disk."""
    tip = get_abr_tip(preset_id)
    if tip is None:
        return None
    if name is not None and name.strip():
        tip.name = name.strip()
    if spacing is not None:
        tip.spacing = max(0.05, min(2.0, float(spacing)))
    if alpha is not None:
        tip.alpha = _crop_and_normalize_alpha(alpha)
    parts = preset_id.split(":")
    if len(parts) >= 2:
        safe_pack = parts[1]
        pack_tips = [t for t in _ABR_REGISTRY.values() if t.preset_id.startswith(f"abr:{safe_pack}:")]
        _save_pack_to_disk(safe_pack, tip.pack_name, pack_tips)
    return tip


def export_brush_to_file(preset_id: str, out_path: str | Path) -> Path:
    """Export a brush tip to a shareable .animbrush file for other users."""
    import base64
    import zlib

    tip = get_abr_tip(preset_id)
    if tip is None:
        raise ValueError(f"Brush not found: {preset_id}")
    p = Path(out_path)
    if p.suffix.lower() != ".animbrush":
        p = p.with_suffix(".animbrush")
    raw = np.ascontiguousarray(tip.alpha, dtype=np.uint8)
    payload = {
        "format": "animbrush_v1",
        "name": tip.name,
        "pack_name": tip.pack_name,
        "spacing": float(tip.spacing),
        "height": int(raw.shape[0]),
        "width": int(raw.shape[1]),
        "alpha_zlib_b64": base64.b64encode(zlib.compress(raw.tobytes(), level=9)).decode("ascii"),
    }
    p.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return p


def import_brush_file(file_path: str | Path) -> list[AbrBrushTip]:
    """Import a Photoshop .abr, shared .animbrush, or .png image as brush tip(s)."""
    import base64
    import zlib

    p = Path(file_path)
    ext = p.suffix.lower()
    if ext == ".abr":
        return import_abr_pack(p)
    if ext == ".animbrush":
        data = json.loads(p.read_text(encoding="utf-8"))
        h = int(data["height"])
        w = int(data["width"])
        raw = zlib.decompress(base64.b64decode(data["alpha_zlib_b64"]))
        arr = np.frombuffer(raw, dtype=np.uint8).reshape((h, w))
        tip = create_custom_brush(
            name=str(data.get("name", p.stem)),
            alpha=arr,
            spacing=float(data.get("spacing", 0.25)),
            pack_name=str(data.get("pack_name", "Shared Brushes")),
        )
        return [tip]
    if ext in (".png", ".webp", ".bmp", ".jpg", ".jpeg", ".eps", ".ps", ".tif", ".tiff"):
        import io
        from PIL import Image

        rgba = None
        try:
            with Image.open(p) as im:
                rgba = np.asarray(im.convert("RGBA"), dtype=np.uint8)
        except Exception:
            if ext in (".eps", ".ps"):
                raw = p.read_bytes()
                if len(raw) >= 30 and raw[:4] == b"\xc5\xd0\xd3\xc6":
                    tiff_off, tiff_len = struct.unpack("<II", raw[20:28])
                    if tiff_len > 0 and tiff_off + tiff_len <= len(raw):
                        try:
                            with Image.open(io.BytesIO(raw[tiff_off : tiff_off + tiff_len])) as im:
                                rgba = np.asarray(im.convert("RGBA"), dtype=np.uint8)
                        except Exception:
                            rgba = None
                if rgba is None:
                    for sib_ext in (".png", ".jpg", ".jpeg", ".tif", ".tiff"):
                        sib = p.with_suffix(sib_ext)
                        if sib.exists():
                            with Image.open(sib) as im:
                                rgba = np.asarray(im.convert("RGBA"), dtype=np.uint8)
                            break
            if rgba is None:
                raise
        alpha = rgba[..., 3].copy()
        if not np.any(alpha < 250):
            # Opaque image / EPS sheet: convert white/light background to transparent alpha
            lum = 0.299 * rgba[..., 0] + 0.587 * rgba[..., 1] + 0.114 * rgba[..., 2]
            alpha = np.clip((245.0 - lum) * (255.0 / 235.0), 0.0, 255.0).astype(np.uint8)

        # If sheet contains multiple separate brush strokes (like .eps brush packs), slice each stroke!
        if ext in (".eps", ".ps", ".jpg", ".jpeg") or np.mean(alpha > 24) < 0.45:
            try:
                from scipy.ndimage import label as _cc_label, find_objects as _cc_objs  # type: ignore
                labeled, n_cc = _cc_label(alpha > 28, structure=np.ones((3, 3), dtype=np.int32))
                if n_cc >= 2:
                    counts = np.bincount(labeled.ravel())[1:]
                    min_area = max(120, int(alpha.size * 0.00015))
                    valid_ids = [int(i + 1) for i, cnt in enumerate(counts) if cnt >= min_area]
                    valid_ids.sort(key=lambda cid: int(counts[cid - 1]), reverse=True)
                    valid_ids = valid_ids[:48]
                    objs = _cc_objs(labeled)
                    slices_cc: list[tuple[int, int, np.ndarray]] = []
                    for cid in valid_ids:
                        sl = objs[cid - 1]
                        if sl is None:
                            continue
                        sub_a = alpha[sl].copy()
                        sub_a[labeled[sl] != cid] = 0
                        y0 = int(sl[0].start)
                        x0 = int(sl[1].start)
                        slices_cc.append((y0 // 120, x0, sub_a))
                    if len(slices_cc) >= 2:
                        slices_cc.sort(key=lambda it: (it[0], it[1]))
                        imported: list[AbrBrushTip] = []
                        pack_lbl = p.stem.replace("_", " ").title()
                        for idx_s, (_row_b, _x0, sub_a) in enumerate(slices_cc, start=1):
                            imported.append(
                                create_custom_brush(
                                    name=f"{p.stem} #{idx_s:02d}",
                                    alpha=sub_a,
                                    spacing=0.25,
                                    pack_name=pack_lbl,
                                )
                            )
                        return imported
            except Exception:
                pass

        tip = create_custom_brush(name=p.stem, alpha=alpha, spacing=0.25, pack_name="My Brushes")
        return [tip]
    raise ValueError(f"Unsupported brush file format: {p.suffix}")
