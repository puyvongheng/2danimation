"""Pure-Python keyframe retiming utilities (reverse, scale speed, ping-pong loop).

Zero PySide6 imports — headless-testable per AGENTS.md.
"""
from __future__ import annotations

import copy
from typing import Iterable

from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import Layer
from src.core.model.types import InterpolationType

_REVERSE_INTERP_MAP: dict[InterpolationType, InterpolationType] = {
    InterpolationType.EASE_IN: InterpolationType.EASE_OUT,
    InterpolationType.EASE_OUT: InterpolationType.EASE_IN,
    InterpolationType.BACK_IN: InterpolationType.BACK_OUT,
    InterpolationType.BACK_OUT: InterpolationType.BACK_IN,
}


def _iter_layer_tracks(layer: Layer, include_children: bool = False) -> list[KeyframeTrack]:
    tracks: list[KeyframeTrack] = []
    if getattr(layer, "tracks", None):
        tracks.extend(layer.tracks.values())
    if getattr(layer, "bone_tracks", None):
        tracks.extend(layer.bone_tracks.values())
    if getattr(layer, "point_tracks", None):
        tracks.extend(layer.point_tracks.values())
    sw = getattr(layer, "active_child_track", None)
    if sw is not None:
        tracks.append(sw)
    order_t = getattr(layer, "layer_order_track", None)
    if order_t is not None:
        tracks.append(order_t)
    if include_children:
        for ch in getattr(layer, "children", ()) or ():
            tracks.extend(_iter_layer_tracks(ch, include_children=True))
    return tracks


def _frame_bounds(tracks: Iterable[KeyframeTrack]) -> tuple[int, int] | None:
    frames: list[int] = [int(kf.frame) for tr in tracks for kf in tr.keyframes]
    if len(frames) < 2:
        return None
    f_min, f_max = min(frames), max(frames)
    if f_max <= f_min:
        return None
    return f_min, f_max


def reverse_layer_keyframes(layer: Layer, *, include_children: bool = False) -> int:
    """Mirror keyframe positions in time across [min_frame, max_frame]. Returns count moved."""
    tracks = _iter_layer_tracks(layer, include_children=include_children)
    bounds = _frame_bounds(tracks)
    if bounds is None:
        return 0
    f_min, f_max = bounds
    moved = 0
    for tr in tracks:
        if not tr.keyframes:
            continue
        for kf in tr.keyframes:
            kf.frame = int(f_min + (f_max - int(kf.frame)))
            if kf.interpolation in _REVERSE_INTERP_MAP:
                kf.interpolation = _REVERSE_INTERP_MAP[kf.interpolation]
            cc = getattr(kf, "custom_curve", None)
            if cc and len(cc) >= 2:
                kf.custom_curve = sorted(
                    [(1.0 - float(t), 1.0 - float(y)) for t, y in cc],
                    key=lambda pt: pt[0],
                )
            moved += 1
        tr.keyframes.sort(key=lambda k: k.frame)
    return moved


def scale_layer_timing(
    layer: Layer,
    factor: float,
    *,
    anchor_frame: int | None = None,
    include_children: bool = False,
) -> int:
    """Scale keyframe spacing by *factor* (>1 slows down, <1 speeds up). Returns count retimed."""
    factor = max(0.1, min(10.0, float(factor)))
    tracks = _iter_layer_tracks(layer, include_children=include_children)
    bounds = _frame_bounds(tracks)
    if bounds is None:
        return 0
    anchor = bounds[0] if anchor_frame is None else int(anchor_frame)
    retimed = 0
    for tr in tracks:
        if not tr.keyframes:
            continue
        by_frame: dict[int, object] = {}
        for kf in sorted(tr.keyframes, key=lambda k: k.frame):
            nf = max(0, anchor + int(round((int(kf.frame) - anchor) * factor)))
            kf.frame = nf
            by_frame[nf] = kf
            retimed += 1
        tr.keyframes = [by_frame[f] for f in sorted(by_frame.keys())]
    return retimed


def bake_layer_ping_pong(layer: Layer, *, include_children: bool = False) -> int:
    """Append mirrored return keyframes after max_frame for a seamless ping-pong cycle."""
    tracks = _iter_layer_tracks(layer, include_children=include_children)
    bounds = _frame_bounds(tracks)
    if bounds is None:
        return 0
    _f_min, f_max = bounds
    added = 0
    for tr in tracks:
        if not tr.keyframes:
            continue
        existing = {int(kf.frame) for kf in tr.keyframes}
        new_kfs = []
        for kf in list(tr.keyframes):
            f = int(kf.frame)
            if f < f_max:
                mf = f_max + (f_max - f)
                if mf not in existing:
                    clone = copy.deepcopy(kf)
                    clone.frame = mf
                    new_kfs.append(clone)
                    existing.add(mf)
                    added += 1
        if new_kfs:
            tr.keyframes.extend(new_kfs)
            tr.keyframes.sort(key=lambda k: k.frame)
    return added


def quantize_layer_keyframes(
    layer: Layer,
    step: int = 2,
    *,
    set_step_interpolation: bool = False,
    include_children: bool = False,
) -> int:
    """Snap keyframes onto multiples of *step* frames (e.g., 2=12fps cel look, 3=8fps).

    Returns number of keyframes processed (deduplicates colliding frames by keeping latest).
    """
    step = max(1, min(24, int(step)))
    tracks = _iter_layer_tracks(layer, include_children=include_children)
    count = 0
    for tr in tracks:
        if not tr.keyframes:
            continue
        by_frame: dict[int, object] = {}
        for kf in sorted(tr.keyframes, key=lambda k: k.frame):
            nf = max(0, int(round(int(kf.frame) / float(step))) * step)
            kf.frame = nf
            if set_step_interpolation:
                kf.interpolation = InterpolationType.STEP
            by_frame[nf] = kf
            count += 1
        tr.keyframes = [by_frame[f] for f in sorted(by_frame.keys())]
    return count


def offset_layer_keyframes(layer: Layer, delta_frames: int, *, include_children: bool = True) -> int:
    """Shift all keyframes on *layer* by *delta_frames* (clamped at frame >= 0)."""
    delta = int(delta_frames)
    if delta == 0:
        return 0
    tracks = _iter_layer_tracks(layer, include_children=include_children)
    moved = 0
    for tr in tracks:
        if not tr.keyframes:
            continue
        by_frame: dict[int, object] = {}
        for kf in sorted(tr.keyframes, key=lambda k: k.frame):
            nf = max(0, int(kf.frame) + delta)
            kf.frame = nf
            by_frame[nf] = kf
            moved += 1
        tr.keyframes = [by_frame[f] for f in sorted(by_frame.keys())]
    return moved


def stagger_children_timing(
    parent_layer: Layer,
    step_frames: int = 2,
    *,
    reverse: bool = False,
) -> int:
    """Cascade child layer keyframes by +step_frames each (index * step_frames).

    Returns total number of keyframes shifted across child layers.
    """
    children = list(getattr(parent_layer, "children", ()) or ())
    if len(children) < 2 or int(step_frames) == 0:
        return 0
    ordered = list(reversed(children)) if reverse else children
    moved = 0
    for idx, ch in enumerate(ordered):
        if idx == 0:
            continue
        moved += offset_layer_keyframes(ch, idx * int(step_frames), include_children=True)
    return moved


def _is_special_kf(kf) -> bool:
    return bool(
        getattr(kf, "custom_curve", None)
        or getattr(kf, "stagger", False)
        or int(getattr(kf, "hold_duration", 0) or 0) > 0
        or int(getattr(kf, "interval", 1) or 1) > 1
        or kf.interpolation not in (InterpolationType.LINEAR, InterpolationType.SMOOTH)
    )


def simplify_layer_keyframes(
    layer: Layer,
    *,
    tolerance: float = 0.05,
    include_children: bool = True,
) -> int:
    """Remove redundant flat/collinear middle keyframes while preserving timing & curves.

    Returns total number of keyframes removed.
    """
    tol = max(0.0, float(tolerance))
    tracks = _iter_layer_tracks(layer, include_children=include_children)
    removed = 0
    for tr in tracks:
        kfs = sorted(tr.keyframes, key=lambda k: k.frame)
        if len(kfs) < 3:
            continue
        kept = [kfs[0]]
        for i in range(1, len(kfs) - 1):
            k0 = kept[-1]
            k1 = kfs[i]
            k2 = kfs[i + 1]
            drop = False
            if not (_is_special_kf(k0) or _is_special_kf(k1)):
                v0, v1, v2 = k0.value, k1.value, k2.value
                if isinstance(v0, bool) or isinstance(v1, bool) or isinstance(v2, bool):
                    drop = (v0 == v1 == v2)
                elif isinstance(v0, (int, float)) and isinstance(v1, (int, float)) and isinstance(v2, (int, float)):
                    span = float(k2.frame - k0.frame)
                    if span > 0.0:
                        if k0.interpolation == InterpolationType.LINEAR and k1.interpolation == InterpolationType.LINEAR:
                            t = float(k1.frame - k0.frame) / span
                            pred = float(v0) + (float(v2) - float(v0)) * t
                            drop = abs(float(v1) - pred) <= tol
                        elif k0.interpolation == k1.interpolation == InterpolationType.SMOOTH:
                            drop = abs(float(v1) - float(v0)) <= tol and abs(float(v2) - float(v0)) <= tol
                else:
                    drop = (v0 == v1 == v2)
            if drop:
                removed += 1
            else:
                kept.append(k1)
        kept.append(kfs[-1])
        if len(kept) != len(tr.keyframes):
            tr.keyframes = kept
    return removed
