"""Viewport tool strategy registry and domain mixins organized 1-to-1 with UI toolbar sections."""

from __future__ import annotations

from typing import TYPE_CHECKING

from src.core.model.types import ToolType
from src.ui.viewport.tools.base import BaseViewportTool
from src.ui.viewport.tools.camera import CameraTool, CameraToolMixin
from src.ui.viewport.tools.draw import (
    BrushShapeTool,
    DrawSelectTool,
    DrawToolMixin,
    PenCurvatureTool,
    PointWarpTool,
)
from src.ui.viewport.tools.fill import (
    FillShapeTool,
    FillToolMixin,
    GradientTool,
    StrokeStyleTool,
)
from src.ui.viewport.tools.layer import (
    LayerToolMixin,
    LayerTransformTool,
    MotionPathTool,
)
from src.ui.viewport.tools.rigging import (
    BoneRiggingTool,
    RiggingToolMixin,
)
from src.ui.viewport.tools.scene3d import (
    Scene3DTool,
    Scene3DToolMixin,
)
from src.ui.viewport.tools.special import (
    ImageCutoutTool,
    PuppetWarpTool,
    SpecialToolMixin,
    StageFxTool,
)
from src.ui.viewport.tools.workspace import (
    WorkspaceTool,
    WorkspaceToolMixin,
)

if TYPE_CHECKING:
    from src.ui.viewport.widget import ViewportWidget


class ViewportToolRegistry:
    """Routes mouse/paint tool interactions from ViewportWidget to modular strategy handlers."""

    def __init__(self, viewport: ViewportWidget) -> None:
        self._viewport = viewport
        self._handlers: dict[ToolType, BaseViewportTool] = {}
        # Draw
        self.register(DrawSelectTool(viewport))
        self.register(PenCurvatureTool(viewport))
        self.register(BrushShapeTool(viewport))
        self.register(PointWarpTool(viewport))
        # Fill
        self.register(FillShapeTool(viewport))
        self.register(GradientTool(viewport))
        self.register(StrokeStyleTool(viewport))
        # Bone / Rigging
        self.register(BoneRiggingTool(viewport))
        # Special
        self.register(ImageCutoutTool(viewport))
        self.register(PuppetWarpTool(viewport))
        self.register(StageFxTool(viewport))
        # Layer
        self.register(LayerTransformTool(viewport))
        self.register(MotionPathTool(viewport))
        # Camera
        self.register(CameraTool(viewport))
        # 3D Scene
        self.register(Scene3DTool(viewport))
        # Workspace
        self.register(WorkspaceTool(viewport))

    def register(self, handler: BaseViewportTool) -> None:
        for tool in handler.handled_tools:
            self._handlers[tool] = handler

    def get(self, tool: ToolType) -> BaseViewportTool | None:
        return self._handlers.get(tool)


__all__ = [
    "BaseViewportTool",
    "CameraToolMixin",
    "DrawToolMixin",
    "FillToolMixin",
    "LayerToolMixin",
    "RiggingToolMixin",
    "Scene3DToolMixin",
    "SpecialToolMixin",
    "ViewportToolRegistry",
    "WorkspaceToolMixin",
]
