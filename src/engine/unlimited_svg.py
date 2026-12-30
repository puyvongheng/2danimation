"""Image-to-Vector conversion engine powered by offline `vtracer` Bezier splines."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Callable

ProgressCallback = Callable[[str, int], None]
CancelCallback = Callable[[], bool]


def is_vtracer_available() -> bool:
    try:
        import vtracer  # noqa: F401
        return True
    except Exception:
        return False


def prepare_unlimited_svg_image(image_path: str | Path, canvas_size: int = 2048):
    """Flatten RGBA onto white and pad to 2048x2048 gray (127,127,127) per Unlimited-SVG spec."""
    from PIL import Image, ImageOps

    with Image.open(str(image_path)) as raw:
        orig_w, orig_h = raw.size
        if raw.mode in ("RGBA", "LA") or (raw.mode == "P" and "transparency" in raw.info):
            rgba = raw.convert("RGBA")
            white = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            rgb = Image.alpha_composite(white, rgba).convert("RGB")
        else:
            rgb = raw.convert("RGB")
    padded = ImageOps.pad(rgb, (canvas_size, canvas_size), color=(127, 127, 127))
    return padded, (orig_w, orig_h)


def extract_svg_block(raw_text: str) -> str:
    """Extract clean `<svg ...>...</svg>` XML from model response text (or empty string)."""
    s = (raw_text or "").strip()
    if "```" in s:
        for part in s.split("```"):
            if re.search(r"<svg\b", part, re.IGNORECASE):
                s = part
                break
    start_m = re.search(r"<svg\b", s, re.IGNORECASE)
    if not start_m:
        return ""
    s = s[start_m.start():]
    end_matches = list(re.finditer(r"</svg\s*>", s, re.IGNORECASE))
    if not end_matches:
        return ""
    return s[: end_matches[-1].end()].strip()


def vectorize_with_vtracer(
    image_path: str | Path,
    *,
    preset: str = "character",
    colormode: str | None = None,
    hierarchical: str = "stacked",
    mode: str | None = None,
    filter_speckle: int | None = None,
    color_precision: int | None = None,
    layer_difference: int | None = None,
    corner_threshold: int | None = None,
    length_threshold: float | None = None,
    splice_threshold: int | None = None,
    on_progress: ProgressCallback | None = None,
) -> tuple[str, bool]:
    """Convert a raster image to multi-color spline SVG offline via `vtracer` (<0.2s)."""
    import vtracer

    presets = {
        "character": dict(colormode="color-cluster", mode="spline", filter_speckle=4, color_precision=6, layer_difference=14, corner_threshold=55, length_threshold=3.8, splice_threshold=45),
        "detailed": dict(colormode="color-cluster", mode="spline", filter_speckle=2, color_precision=8, layer_difference=8, corner_threshold=50, length_threshold=3.2, splice_threshold=45),
        "flat_logo": dict(colormode="color-cluster", mode="spline", filter_speckle=8, color_precision=5, layer_difference=24, corner_threshold=65, length_threshold=4.5, splice_threshold=45),
        "line_art": dict(colormode="binary", mode="spline", filter_speckle=3, color_precision=6, layer_difference=16, corner_threshold=55, length_threshold=3.5, splice_threshold=45),
    }
    cfg = dict(presets.get(preset, presets["character"]))
    if colormode:
        cfg["colormode"] = colormode
    if mode:
        cfg["mode"] = mode
    if filter_speckle is not None:
        cfg["filter_speckle"] = int(filter_speckle)
    if color_precision is not None:
        cfg["color_precision"] = int(color_precision)
    if layer_difference is not None:
        cfg["layer_difference"] = int(layer_difference)
    if corner_threshold is not None:
        cfg["corner_threshold"] = int(corner_threshold)
    if length_threshold is not None:
        cfg["length_threshold"] = float(length_threshold)
    if splice_threshold is not None:
        cfg["splice_threshold"] = int(splice_threshold)

    if on_progress:
        on_progress("Tracing multi-color Bezier splines locally (VTracer)...", 35)

    if hasattr(vtracer, "Config") and hasattr(vtracer, "convert_bytes"):
        vt_cfg = vtracer.Config(
            clustering=str(cfg["colormode"]),
            hierarchical=hierarchical,
            mode=str(cfg["mode"]),
            filter_speckle=int(cfg["filter_speckle"]),
            color_precision=int(cfg["color_precision"]),
            layer_difference=int(cfg["layer_difference"]),
            corner_threshold=int(cfg["corner_threshold"]),
            length_threshold=float(cfg["length_threshold"]),
            max_iterations=10,
            splice_threshold=int(cfg["splice_threshold"]),
            path_precision=3,
        )
        svg_str = vtracer.convert_bytes(Path(image_path).read_bytes(), config=vt_cfg)
    else:
        col_legacy = "binary" if str(cfg["colormode"]) in ("binary", "bw") else "color"
        svg_str = vtracer.convert_image_to_svg_py(
            str(image_path),
            colormode=col_legacy,
            hierarchical=hierarchical,
            mode=str(cfg["mode"]),
            filter_speckle=int(cfg["filter_speckle"]),
            color_precision=int(cfg["color_precision"]),
            layer_difference=int(cfg["layer_difference"]),
            corner_threshold=int(cfg["corner_threshold"]),
            length_threshold=float(cfg["length_threshold"]),
            max_iterations=10,
            splice_threshold=int(cfg["splice_threshold"]),
            path_precision=3,
        )
    if on_progress:
        on_progress("Vectorization complete!", 100)
    return svg_str, False

