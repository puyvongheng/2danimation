from __future__ import annotations

import hashlib
import struct
from pathlib import Path
from typing import BinaryIO

from PIL import Image

from src.core.model.layers import GroupLayer, ImageLayer, Layer


def _read_u8(f: BinaryIO) -> int:
    return struct.unpack(">B", f.read(1))[0]


def _read_u16(f: BinaryIO) -> int:
    return struct.unpack(">H", f.read(2))[0]


def _read_i16(f: BinaryIO) -> int:
    return struct.unpack(">h", f.read(2))[0]


def _read_u32(f: BinaryIO) -> int:
    return struct.unpack(">I", f.read(4))[0]


def _read_i32(f: BinaryIO) -> int:
    return struct.unpack(">i", f.read(4))[0]


def _decode_packbits(data: bytes, expected_len: int) -> bytes:
    out = bytearray()
    i = 0
    n = len(data)
    while i < n and len(out) < expected_len:
        hdr = struct.unpack("b", data[i : i + 1])[0]
        i += 1
        if hdr >= 0:
            count = hdr + 1
            out.extend(data[i : i + count])
            i += count
        elif hdr != -128:
            count = -hdr + 1
            if i < n:
                out.extend(data[i : i + 1] * count)
                i += 1
    if len(out) < expected_len:
        out.extend(b"\x00" * (expected_len - len(out)))
    return bytes(out[:expected_len])


def _decode_channel(raw: bytes, width: int, height: int) -> bytes:
    if width <= 0 or height <= 0 or len(raw) < 2:
        return b"\x00" * max(0, width * height)
    comp = struct.unpack(">H", raw[:2])[0]
    payload = raw[2:]
    if comp == 0:
        need = width * height
        if len(payload) < need:
            return payload + b"\x00" * (need - len(payload))
        return payload[:need]
    if comp == 1:
        # 2-byte line lengths for each row, followed by PackBits rows
        if len(payload) < height * 2:
            return b"\x00" * (width * height)
        row_lens = struct.unpack(f">{height}H", payload[: height * 2])
        pos = height * 2
        out = bytearray()
        for rlen in row_lens:
            row_raw = payload[pos : pos + rlen]
            pos += rlen
            out.extend(_decode_packbits(row_raw, width))
        return bytes(out)
    return b"\x00" * (width * height)


_PSD_BLEND_MAP: dict[bytes, str] = {
    b"norm": "normal",
    b"mul ": "multiply",
    b"scrn": "screen",
    b"over": "overlay",
    b"dark": "darken",
    b"lite": "lighten",
    b"lddg": "add",
    b"add ": "add",
}


def _safe_name(name: str) -> str:
    cleaned = "".join(c if c.isalnum() or c in " _-" else "_" for c in name).strip()
    return cleaned or "layer"


def parse_psd_to_group(psd_path: str | Path, out_cache_dir: Path | None = None) -> GroupLayer:
    """Parse a Photoshop .psd file into a GroupLayer hierarchy of ImageLayers (with live-link metadata)."""
    p = Path(psd_path)
    if out_cache_dir is None:
        h = hashlib.md5(str(p.resolve()).encode("utf-8")).hexdigest()[:8]
        out_cache_dir = p.parent / f".psd_cache_{_safe_name(p.stem)}_{h}"

    root_group = GroupLayer(name=f"PSD: {p.stem}")
    setattr(root_group, "_psd_source_path", str(p.resolve()))
    setattr(root_group, "_psd_mtime", p.stat().st_mtime)

    with p.open("rb") as f:
        sig = f.read(4)
        if sig != b"8BPS":
            raise ValueError(f"Not a valid PSD file: {p}")
        version = _read_u16(f)
        if version != 1:
            raise ValueError(f"Unsupported PSB/PSD version {version}")
        f.read(6)  # reserved
        channels = _read_u16(f)
        doc_h = _read_u32(f)
        doc_w = _read_u32(f)
        depth = _read_u16(f)
        _color_mode = _read_u16(f)

        # Skip Color Mode Data & Image Resources
        cm_len = _read_u32(f)
        f.seek(cm_len, 1)
        res_len = _read_u32(f)
        f.seek(res_len, 1)

        # Layer and Mask Information
        lm_len = _read_u32(f)
        parsed_layers: list[tuple[str, int, int, int, int, bool, float, int, str, dict[int, bytes]]] = []

        if lm_len > 0 and depth == 8:
            lm_start = f.tell()
            layer_info_len = _read_u32(f)
            if layer_info_len > 0:
                layer_count = _read_i16(f)
                count = abs(layer_count)
                records = []
                for _ in range(count):
                    top = _read_i32(f)
                    left = _read_i32(f)
                    bottom = _read_i32(f)
                    right = _read_i32(f)
                    num_ch = _read_u16(f)
                    ch_info = []
                    for _c in range(num_ch):
                        cid = _read_i16(f)
                        clen = _read_u32(f)
                        ch_info.append((cid, clen))
                    _blend_sig = f.read(4)
                    blend_key = f.read(4)
                    blend_mode = _PSD_BLEND_MAP.get(blend_key, "normal")
                    opacity = _read_u8(f) / 255.0
                    _clipping = _read_u8(f)
                    flags = _read_u8(f)
                    visible = not bool(flags & 0x02)
                    _filler = _read_u8(f)
                    extra_len = _read_u32(f)
                    extra_end = f.tell() + extra_len
                    mask_len = _read_u32(f)
                    f.seek(mask_len, 1)
                    ranges_len = _read_u32(f)
                    f.seek(ranges_len, 1)

                    # Pascal layer name (padded to 4 bytes)
                    name_len = _read_u8(f)
                    raw_name = f.read(name_len)
                    pad = (4 - ((name_len + 1) % 4)) % 4
                    f.seek(pad, 1)
                    lname = raw_name.decode("latin-1", errors="replace")
                    section_type = 0  # 0=normal, 1/2=folder start, 3=folder end

                    while f.tell() + 12 <= extra_end:
                        esig = f.read(4)
                        if esig not in (b"8BIM", b"8B64"):
                            break
                        ekey = f.read(4)
                        elen = _read_u32(f)
                        edata = f.read(elen)
                        if elen % 2 == 1 and f.tell() < extra_end:
                            f.seek(1, 1)
                        if ekey == b"luni" and len(edata) >= 4:
                            ucount = struct.unpack(">I", edata[:4])[0]
                            ubytes = edata[4 : 4 + ucount * 2]
                            lname = ubytes.decode("utf-16-be", errors="replace").rstrip("\x00")
                        elif ekey in (b"lsct", b"lsdk") and len(edata) >= 4:
                            section_type = struct.unpack(">I", edata[:4])[0]

                    f.seek(extra_end)
                    records.append((lname, top, left, bottom, right, visible, opacity, section_type, blend_mode, ch_info))

                for lname, top, left, bottom, right, visible, opacity, section_type, blend_mode, ch_info in records:
                    ch_bytes: dict[int, bytes] = {}
                    for cid, clen in ch_info:
                        ch_bytes[cid] = f.read(clen)
                    parsed_layers.append((lname, top, left, bottom, right, visible, opacity, section_type, blend_mode, ch_bytes))

            f.seek(lm_start + lm_len)

    out_cache_dir.mkdir(parents=True, exist_ok=True)

    if not parsed_layers:
        # Flattened PSD fallback via Pillow
        with Image.open(p) as raw_img:
            img = raw_img.convert("RGBA")
        out_png = out_cache_dir / "composite.png"
        img.save(out_png)
        root_group.children.append(
            ImageLayer(
                name=p.stem,
                image_path=str(out_png),
                width=float(img.width),
                height=float(img.height),
            )
        )
        return root_group

    # PSD stores layers bottom-to-top; section_type 3 is bottom group divider, 1/2 is top group header
    stack: list[GroupLayer] = [root_group]
    for idx, (lname, top, left, bottom, right, visible, opacity, section_type, blend_mode, ch_bytes) in enumerate(parsed_layers):
        if section_type == 3:
            grp = GroupLayer(name="Group")
            stack[-1].children.append(grp)
            stack.append(grp)
            continue
        if section_type in (1, 2):
            if len(stack) > 1:
                grp = stack.pop()
                grp.name = lname
                grp.visible = visible
                grp.blend_mode = blend_mode
                grp.tracks["opacity"].default_value = opacity
            continue

        w = max(0, right - left)
        h = max(0, bottom - top)
        if w <= 0 or h <= 0:
            continue

        r_buf = _decode_channel(ch_bytes[0], w, h) if 0 in ch_bytes else (b"\xff" * (w * h))
        g_buf = _decode_channel(ch_bytes[1], w, h) if 1 in ch_bytes else r_buf
        b_buf = _decode_channel(ch_bytes[2], w, h) if 2 in ch_bytes else r_buf
        a_buf = _decode_channel(ch_bytes[-1], w, h) if -1 in ch_bytes else (b"\xff" * (w * h))

        rgba = bytearray(w * h * 4)
        rgba[0::4] = r_buf
        rgba[1::4] = g_buf
        rgba[2::4] = b_buf
        rgba[3::4] = a_buf
        img = Image.frombytes("RGBA", (w, h), bytes(rgba))
        out_png = out_cache_dir / f"{idx:03d}_{_safe_name(lname)}.png"
        img.save(out_png)

        lyr = ImageLayer(
            name=lname,
            visible=visible,
            blend_mode=blend_mode,
            image_path=str(out_png),
            width=float(w),
            height=float(h),
        )
        lyr.tracks["x"].default_value = float(left)
        lyr.tracks["y"].default_value = float(top)
        lyr.tracks["opacity"].default_value = opacity
        stack[-1].children.append(lyr)

    return root_group
