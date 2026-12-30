"""Vectorized NumPy geometry, Matrix/Bezier/3D projection, and reusable buffer pool.

Pure Python + NumPy (zero PySide6 imports) to eliminate per-vertex Python loops
and reduce GC pauses during 60fps playback & rendering.
"""
from __future__ import annotations

import math

import numpy as np


class ReusableBufferPool:
    """Reusable preallocated NumPy array pool to minimize per-frame GC allocations."""

    def __init__(self) -> None:
        self._bufs: dict[str, np.ndarray] = {}

    def get(self, key: str, shape: tuple[int, ...], dtype=np.float64) -> np.ndarray:
        buf = self._bufs.get(key)
        if buf is None or buf.shape != shape or buf.dtype != dtype:
            buf = np.empty(shape, dtype=dtype)
            self._bufs[key] = buf
        return buf

    def clear(self) -> None:
        self._bufs.clear()


_GLOBAL_BUFFER_POOL = ReusableBufferPool()


def batch_transform_2d(
    pts: np.ndarray,
    tx: float = 0.0,
    ty: float = 0.0,
    rotation_deg: float = 0.0,
    sx: float = 1.0,
    sy: float = 1.0,
    ox: float = 0.0,
    oy: float = 0.0,
    out: np.ndarray | None = None,
) -> np.ndarray:
    """Vectorized 2D affine transform (pivot, scale, rotate, translate) on (N, 2) array."""
    arr = np.asarray(pts, dtype=np.float64)
    if arr.size == 0:
        return arr.copy() if out is None else out
    if out is None or out.shape != arr.shape:
        out = np.empty_like(arr, dtype=np.float64)

    rad = math.radians(rotation_deg)
    c, s = math.cos(rad), math.sin(rad)
    m00, m01 = sx * c, -sy * s
    m10, m11 = sx * s, sy * c

    dx = arr[:, 0] - ox
    dy = arr[:, 1] - oy
    out[:, 0] = dx * m00 + dy * m01 + ox + tx
    out[:, 1] = dx * m10 + dy * m11 + oy + ty
    return out


def batch_eval_cubic_bezier(
    p0: np.ndarray,
    p1: np.ndarray,
    p2: np.ndarray,
    p3: np.ndarray,
    t_vals: np.ndarray,
    out: np.ndarray | None = None,
) -> np.ndarray:
    """Evaluate cubic Bezier curve(s) at all t in t_vals simultaneously using NumPy."""
    t = np.asarray(t_vals, dtype=np.float64).reshape(-1, 1)
    u = 1.0 - t
    w0 = u * u * u
    w1 = 3.0 * u * u * t
    w2 = 3.0 * u * t * t
    w3 = t * t * t
    res = w0 * np.asarray(p0, dtype=np.float64) + w1 * np.asarray(p1, dtype=np.float64) + w2 * np.asarray(p2, dtype=np.float64) + w3 * np.asarray(p3, dtype=np.float64)
    if out is not None and out.shape == res.shape:
        np.copyto(out, res)
        return out
    return res


def batch_project_points_3d(
    verts: np.ndarray,
    cx: float = 0.0,
    cy: float = 0.0,
    yaw_deg: float = 0.0,
    pitch_deg: float = 0.0,
    fov: float = 1200.0,
    out: np.ndarray | None = None,
) -> np.ndarray:
    """Vectorized 3D Y-yaw + X-pitch rotation & perspective projection for (N, 3) vertices."""
    arr = np.asarray(verts, dtype=np.float64)
    if arr.size == 0:
        return np.empty((0, 3), dtype=np.float64)

    ry, rx = math.radians(yaw_deg), math.radians(pitch_deg)
    cyw, syw = math.cos(ry), math.sin(ry)
    cpx, spx = math.cos(rx), math.sin(rx)

    # R_x * R_y
    rot_m = np.array(
        [
            [cyw, 0.0, syw],
            [spx * syw, cpx, -spx * cyw],
            [-cpx * syw, spx, cpx * cyw],
        ],
        dtype=np.float64,
    )
    shifted = _GLOBAL_BUFFER_POOL.get("proj_shift", arr.shape, np.float64)
    shifted[:, 0] = arr[:, 0] - cx
    shifted[:, 1] = arr[:, 1] - cy
    shifted[:, 2] = arr[:, 2]

    rot = shifted @ rot_m.T
    denom = np.maximum(120.0, float(fov) - rot[:, 2])
    scale = float(fov) / denom

    if out is None or out.shape != arr.shape:
        out = np.empty_like(arr, dtype=np.float64)
    out[:, 0] = cx + rot[:, 0] * scale
    out[:, 1] = cy + rot[:, 1] * scale
    out[:, 2] = rot[:, 2]
    return out


def batch_rotate_mesh_3d(
    verts: np.ndarray,
    l_rot_x: float,
    l_rot_y: float,
    e_pitch: float = 0.0,
    e_yaw: float = 0.0,
    fov: float = 1200.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Vectorized local + workspace 3D rotation and perspective projection for Mesh3DLayer."""
    arr = np.asarray(verts, dtype=np.float64)
    if arr.size == 0:
        empty = np.empty((0, 3), dtype=np.float64)
        return empty, empty

    lrx, lry = math.radians(l_rot_x), math.radians(l_rot_y)
    lcx, lsx = math.cos(lrx), math.sin(lrx)
    lcy, lsy = math.cos(lry), math.sin(lry)
    m_local = np.array(
        [
            [lcy, 0.0, lsy],
            [lsx * lsy, lcx, -lsx * lcy],
            [-lcx * lsy, lsx, lcx * lcy],
        ],
        dtype=np.float64,
    )
    if abs(e_yaw) > 1e-4 or abs(e_pitch) > 1e-4:
        erx, ery = math.radians(e_pitch), math.radians(e_yaw)
        ecx, esx = math.cos(erx), math.sin(erx)
        ecy, esy = math.cos(ery), math.sin(ery)
        m_extra = np.array(
            [
                [ecy, 0.0, esy],
                [esx * esy, ecx, -esx * ecy],
                [-ecx * esy, esx, ecx * ecy],
            ],
            dtype=np.float64,
        )
        m_total = m_extra @ m_local
    else:
        m_total = m_local

    rot_verts = arr @ m_total.T
    persp = float(fov) / np.maximum(120.0, float(fov) - rot_verts[:, 2])
    proj = _GLOBAL_BUFFER_POOL.get("mesh_proj", arr.shape, np.float64)
    proj[:, 0] = rot_verts[:, 0] * persp
    proj[:, 1] = rot_verts[:, 1] * persp
    proj[:, 2] = rot_verts[:, 2]
    return rot_verts, proj
