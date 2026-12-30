"""Backward-compatible re-export shim for `src.state.studio_state`."""
from __future__ import annotations

from src.state.studio_state import (
    StudioState,
    _AddBoneCommand,
    _AddShapeCommand,
    _DeleteBoneCommand,
    _DeleteLayerCommand,
    _DocSnapshotCommand,
    _SMART_TRACKED_PROPS,
)

__all__ = [
    "StudioState",
    "_AddBoneCommand",
    "_AddShapeCommand",
    "_DeleteBoneCommand",
    "_DeleteLayerCommand",
    "_DocSnapshotCommand",
    "_SMART_TRACKED_PROPS",
]
