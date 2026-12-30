"""Render pass context and shared composition constants."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from PySide6.QtGui import QPainter, QTransform

if TYPE_CHECKING:
    from src.core.model.document import Document

_BLEND_MODES: dict[str, QPainter.CompositionMode] = {
    "normal": QPainter.CompositionMode.CompositionMode_SourceOver,
    "multiply": QPainter.CompositionMode.CompositionMode_Multiply,
    "screen": QPainter.CompositionMode.CompositionMode_Screen,
    "add": QPainter.CompositionMode.CompositionMode_Plus,
    "overlay": QPainter.CompositionMode.CompositionMode_Overlay,
    "darken": QPainter.CompositionMode.CompositionMode_Darken,
    "lighten": QPainter.CompositionMode.CompositionMode_Lighten,
}


@dataclass
class RenderPassContext:
    """Explicit per-pass state shared across modular layer renderers."""

    doc_ref: Document | None = None
    display_quality: str = "full"
    show_fills: bool = True
    show_strokes: bool = True
    show_images: bool = True
    fade_unselected: bool = False
    selected_layer_id: str | None = None
    selected_bone_ids: set[str] = field(default_factory=set)
    solo_branch_ids: set[str] | None = None
    isolated_branch_ids: set[str] | None = None
    smart_point_deltas: dict = field(default_factory=dict)
    smart_cur_deltas: dict[str, float] | None = None
    stage_root_qtf: QTransform | None = None
    cam_pre_qtf: QTransform | None = None
    cam_3d_angles: tuple[float, float] = (0.0, 0.0)
    in_3d_orbit: bool = False
    in_bone_layer: bool = False
    outline_pass: tuple[str, float] | None = None
    outline_collector: list | None = None
    skip_2d_extrude_ids: set[str] = field(default_factory=set)
    scene_lights: list = field(default_factory=list)
    is_export: bool = False
