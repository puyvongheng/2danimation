"""Non-destructive Photoshop-style Auto Background Remover & Magic Wand cutout for ImageLayers."""
from __future__ import annotations

from collections import deque
from pathlib import Path
import uuid

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage


def _perimeter_seeds(candidate: np.ndarray) -> list[tuple[int, int]]:
    sh, sw = candidate.shape
    seeds: list[tuple[int, int]] = []
    for x in range(sw):
        if candidate[0, x]:
            seeds.append((0, x))
        if candidate[sh - 1, x]:
            seeds.append((sh - 1, x))
    for y in range(1, sh - 1):
        if candidate[y, 0]:
            seeds.append((y, 0))
        if candidate[y, sw - 1]:
            seeds.append((y, sw - 1))
    return seeds


def _load_rgba_array(image_path: str) -> tuple[np.ndarray, int, int]:
    img = QImage(str(image_path))
    if img.isNull():
        raise ValueError(f"Cannot open image: {image_path}")
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    w, h = img.width(), img.height()
    ptr = img.constBits()
    arr = np.frombuffer(ptr, dtype=np.uint8).reshape((h, img.bytesPerLine() // 4, 4))[:, :w, :].copy()
    return arr, w, h


def _save_rgba_array(arr: np.ndarray, out_path: Path) -> None:
    h, w, _ = arr.shape
    out_path.parent.mkdir(parents=True, exist_ok=True)
    contiguous = np.ascontiguousarray(arr, dtype=np.uint8)
    qimg = QImage(contiguous.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
    if not qimg.save(str(out_path), "PNG"):
        raise IOError(f"Failed to save cutout PNG: {out_path}")


def _smooth_alpha_box(alpha: np.ndarray, radius: int) -> np.ndarray:
    """Fast pure-NumPy 2-pass box blur on float32 [0..1] alpha matte."""
    r = max(0, int(radius))
    if r == 0:
        return alpha
    k = 2 * r + 1
    out = alpha.astype(np.float32, copy=True)
    # Horizontal cumulative pass
    pad_x = np.pad(out, ((0, 0), (r, r)), mode="edge")
    csx = np.pad(pad_x, ((0, 0), (1, 0)), mode="constant").cumsum(axis=1)
    out = (csx[:, k:] - csx[:, :-k]) / float(k)
    # Vertical cumulative pass
    pad_y = np.pad(out, ((r, r), (0, 0)), mode="edge")
    csy = np.pad(pad_y, ((1, 0), (0, 0)), mode="constant").cumsum(axis=0)
    out = (csy[k:, :] - csy[:-k, :]) / float(k)
    return out


def compute_cutout_rgba(
    arr: np.ndarray,
    tolerance: float = 0.18,
    feather_px: float = 1.5,
    click_uv: tuple[float, float] | None = None,
    contiguous: bool = True,
    target_color: tuple[int, int, int] | None = None,
) -> np.ndarray:
    """Remove contiguous background or global color-range region with smooth feathered edges."""
    h, w, _ = arr.shape
    if h < 4 or w < 4:
        return arr.copy()

    # Work on capped <= 960px flood grid for crisp thin lines & fast < 30ms flood-fill
    scale = min(1.0, 960.0 / float(max(w, h)))
    sw = max(4, int(round(w * scale)))
    sh = max(4, int(round(h * scale)))
    if sw < w or sh < h:
        ys = np.linspace(0, h - 1, sh).astype(np.int32)
        xs = np.linspace(0, w - 1, sw).astype(np.int32)
        small = arr[np.ix_(ys, xs, np.arange(4))]
    else:
        small = arr

    rgb = small[..., :3].astype(np.float32) / 255.0
    tol = max(0.02, min(0.75, float(tolerance)))

    if target_color is not None:
        ref_col = np.array(target_color, dtype=np.float32) / 255.0
        diff = np.linalg.norm(rgb - ref_col, axis=2) / 1.73205
        candidate = diff <= tol
        seeds = []
        if contiguous:
            if click_uv is not None:
                su = max(0, min(sw - 1, int(round(click_uv[0] * (sw - 1)))))
                sv = max(0, min(sh - 1, int(round(click_uv[1] * (sh - 1)))))
                seeds = [(sv, su)]
            else:
                seeds = _perimeter_seeds(candidate)
    elif click_uv is not None:
        su = max(0, min(sw - 1, int(round(click_uv[0] * (sw - 1)))))
        sv = max(0, min(sh - 1, int(round(click_uv[1] * (sh - 1)))))
        ref_col = rgb[sv, su]
        seeds = [(sv, su)]
        diff = np.linalg.norm(rgb - ref_col, axis=2) / 1.73205
        candidate = diff <= tol
    else:
        # Auto Remove BG: compare against median border color + local perimeter tolerance
        top = rgb[0, :, :]
        bot = rgb[sh - 1, :, :]
        left = rgb[:, 0, :]
        right = rgb[:, sw - 1, :]
        border = np.concatenate([top, bot, left, right], axis=0)
        ref_col = np.median(border, axis=0)
        # Allow slightly wider tolerance when border variance is present (soft studio backdrop)
        diff = np.linalg.norm(rgb - ref_col, axis=2) / 1.73205
        candidate = diff <= tol
        seeds = _perimeter_seeds(candidate)

    if not contiguous:
        visited = candidate
    else:
        visited = None
        try:
            from scipy.ndimage import label as _nd_label  # type: ignore

            lbl, _n = _nd_label(candidate)
            hit_labels = {int(lbl[sy, sx]) for sy, sx in seeds if 0 <= sy < sh and 0 <= sx < sw and lbl[sy, sx] > 0}
            if hit_labels:
                visited = np.isin(lbl, list(hit_labels))
            else:
                visited = np.zeros((sh, sw), dtype=bool)
        except Exception:
            visited = None
        if visited is None:
            visited = np.zeros((sh, sw), dtype=bool)
            dq: deque[tuple[int, int]] = deque()
            for sy, sx in seeds:
                if candidate[sy, sx] and not visited[sy, sx]:
                    visited[sy, sx] = True
                    dq.append((sy, sx))

            while dq:
                cy, cx = dq.popleft()
                if cy > 0 and candidate[cy - 1, cx] and not visited[cy - 1, cx]:
                    visited[cy - 1, cx] = True
                    dq.append((cy - 1, cx))
                if cy + 1 < sh and candidate[cy + 1, cx] and not visited[cy + 1, cx]:
                    visited[cy + 1, cx] = True
                    dq.append((cy + 1, cx))
                if cx > 0 and candidate[cy, cx - 1] and not visited[cy, cx - 1]:
                    visited[cy, cx - 1] = True
                    dq.append((cy, cx - 1))
                if cx + 1 < sw and candidate[cy, cx + 1] and not visited[cy, cx + 1]:
                    visited[cy, cx + 1] = True
                    dq.append((cy, cx + 1))

    keep_small = (~visited).astype(np.float32)
    # Feather smoothly across transition edges while protecting solid interior pixels
    f_rad = max(0, int(round(feather_px * scale)))
    if f_rad > 0:
        blurred = _smooth_alpha_box(keep_small, f_rad)
        keep_small = np.where(
            visited,
            np.clip(blurred * 0.65, 0.0, 1.0),
            np.clip(blurred * 1.15, 0.0, 1.0),
        )

    if sw != w or sh != h:
        mask_u8 = np.ascontiguousarray(np.clip(keep_small, 0.0, 1.0) * 255.0, dtype=np.uint8)
        q_mask = QImage(mask_u8.data, sw, sh, sw, QImage.Format.Format_Grayscale8).copy()
        q_full = q_mask.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        bits = q_full.constBits()
        keep_full = (np.frombuffer(bits, dtype=np.uint8).reshape((h, q_full.bytesPerLine()))[:, :w].astype(np.float32) / 255.0)
    else:
        keep_full = keep_small

    out = arr.copy()
    new_alpha = np.clip(out[..., 3].astype(np.float32) * keep_full, 0.0, 255.0).astype(np.uint8)
    out[..., 3] = new_alpha
    return out


def create_cutout_image_file(
    src_path: str,
    dest_dir: Path | None = None,
    tolerance: float = 0.18,
    feather_px: float = 1.5,
    click_uv: tuple[float, float] | None = None,
    contiguous: bool = True,
    target_color: tuple[int, int, int] | None = None,
) -> Path:
    """Create a PNG cutout beside the project images folder and return the new path."""
    src = Path(src_path)
    arr, _w, _h = _load_rgba_array(src_path)
    cut = compute_cutout_rgba(
        arr,
        tolerance=tolerance,
        feather_px=feather_px,
        click_uv=click_uv,
        contiguous=contiguous,
        target_color=target_color,
    )
    base_dir = dest_dir if dest_dir is not None else src.parent
    tag = "wand" if click_uv is not None else "nobg"
    out_path = base_dir / f"{src.stem}_{tag}_{uuid.uuid4().hex[:5]}.png"
    _save_rgba_array(cut, out_path)
    return out_path
