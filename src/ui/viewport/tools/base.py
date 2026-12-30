"""Base Strategy interface for OOP viewport interactive tools."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QMouseEvent, QPainter

from src.core.math.vec2 import Vec2
from src.core.model.types import ToolType

if TYPE_CHECKING:
    from src.state.studio_state import StudioState
    from src.ui.viewport.widget import ViewportWidget


class BaseViewportTool:
    """Base class for cohesive OOP viewport tool handlers.

    Subclasses handle pointer interaction and canvas preview drawing for a related
    group of ``ToolType`` values, keeping ``ViewportWidget`` decoupled from
    per-tool branching logic.
    """

    handled_tools: tuple[ToolType, ...] = ()

    def __init__(self, viewport: ViewportWidget) -> None:
        self._vp = viewport

    @property
    def vp(self) -> ViewportWidget:
        return self._vp

    @property
    def state(self) -> StudioState:
        return self._vp._state

    def on_hover(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        """Handle hover cursor / highlight when not dragging. Return True if handled exclusively."""
        return False

    def on_press(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        """Handle left-button press after common viewport setup. Return True if handled."""
        return False

    def on_move(self, event: QMouseEvent, stage_pt: Vec2, delta_stage: Vec2, tool: ToolType) -> bool:
        """Handle pointer drag while dragging is active. Return True if handled."""
        return False

    def on_release(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        """Handle mouse release cleanup/commit. Return True to bypass common release cleanup."""
        return False

    def draw_preview(self, painter: QPainter, tool: ToolType) -> None:
        """Render temporary live preview geometry for this tool."""
        return
