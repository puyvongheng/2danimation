"""Connected-Component Labeling (Sprite Slicing / Image Segmentation) using Pillow, NumPy & SciPy.

Pure Python + Pillow + NumPy + SciPy (zero PySide6 imports).
"""
from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import label as ndimage_label


@dataclass
class SlicedComponent:
    """One isolated connected component cropped and cleaned to a transparent PNG."""

    index: int
    x: int
    y: int
    width: int
    height: int
    area: int
    png_bytes: bytes


def slice_connected_components(
    image_source: str | Path | bytes,
    alpha_threshold: int = 10,
    min_area: int = 32,
    row_bucket_px: int = 24,
) -> list[SlicedComponent]:
    """Split a transparent RGBA image into separate cleaned PNG components via 8-connected labeling."""
    if isinstance(image_source, (bytes, bytearray)):
        img = Image.open(io.BytesIO(bytes(image_source))).convert("RGBA")
    else:
        img = Image.open(Path(image_source)).convert("RGBA")

    arr = np.asarray(img, dtype=np.uint8)
    if arr.ndim != 3 or arr.shape[2] < 4:
        return []

    alpha = arr[:, :, 3]
    mask = alpha > int(alpha_threshold)
    if not np.any(mask):
        return []

    structure = np.ones((3, 3), dtype=np.int32)  # 8-connectivity (3x3)
    labeled, num_features = ndimage_label(mask, structure=structure)
    if num_features <= 0:
        return []

    candidates: list[tuple[int, int, int, int, int, int]] = []
    for comp_id in range(1, int(num_features) + 1):
        ys, xs = np.where(labeled == comp_id)
        area = int(ys.size)
        if area < int(min_area):
            continue
        x1, x2 = int(xs.min()), int(xs.max())
        y1, y2 = int(ys.min()), int(ys.max())
        candidates.append((comp_id, x1, y1, x2, y2, area))

    bucket = max(1, int(row_bucket_px))
    candidates.sort(key=lambda item: (item[2] // bucket, item[1], item[2]))

    results: list[SlicedComponent] = []
    for idx, (comp_id, x1, y1, x2, y2, area) in enumerate(candidates, start=1):
        part_rgba = arr[y1 : y2 + 1, x1 : x2 + 1].copy()
        part_mask = labeled[y1 : y2 + 1, x1 : x2 + 1]
        part_rgba[part_mask != comp_id, 3] = 0

        buf = io.BytesIO()
        Image.fromarray(part_rgba, mode="RGBA").save(buf, format="PNG")
        results.append(
            SlicedComponent(
                index=idx,
                x=x1,
                y=y1,
                width=x2 - x1 + 1,
                height=y2 - y1 + 1,
                area=area,
                png_bytes=buf.getvalue(),
            )
        )
    return results
