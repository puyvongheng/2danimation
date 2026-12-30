"""Draw viewport tool handlers and mixins matching the Toolbar Draw section."""

from __future__ import annotations

from src.ui.viewport.tools.draw.brush_shape_tool import BrushShapeTool, DrawBrushShapeMixin
from src.ui.viewport.tools.draw.pen_curvature_tool import DrawPenMixin, PenCurvatureTool
from src.ui.viewport.tools.draw.point_warp_tool import DrawPointWarpMixin, PointWarpTool
from src.ui.viewport.tools.draw.select_points_tool import DrawSelectPointsMixin, DrawSelectTool


class DrawToolMixin(DrawSelectPointsMixin, DrawPenMixin, DrawBrushShapeMixin, DrawPointWarpMixin):
    """Combined Draw mixin inherited by ViewportWidget."""


__all__ = [
    "BrushShapeTool",
    "DrawSelectTool",
    "DrawToolMixin",
    "PenCurvatureTool",
    "PointWarpTool",
]
