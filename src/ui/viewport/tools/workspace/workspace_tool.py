"""Workspace viewport navigation tools (Pan/Hand, Zoom, Rotate, 3D Orbit, Pan/Tilt) and navigation mixin."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QMouseEvent

from src.core.math.vec2 import Vec2
from src.core.model.types import ToolType
from src.ui.viewport.tools.base import BaseViewportTool


class WorkspaceToolMixin:
    """ViewportWidget mixin owning reusable canvas pan and 3D workspace orbit navigation helpers."""

    def _begin_pan(self, screen_pos: QPointF) -> None:
        self._panning = True
        self._drag_start_screen = screen_pos
        self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def _step_pan(self, screen_pos: QPointF) -> None:
        delta = screen_pos - self._drag_start_screen
        self._view_pan += delta
        self._drag_start_screen = screen_pos
        self.update()

    def _end_pan(self) -> None:
        self._panning = False
        self._apply_tool_cursor()

    def _begin_3d_orbit(self, screen_pos: QPointF) -> None:
        self._orbiting_3d = True
        self._state.view_3d_enabled = True
        self._state.view_3d_progress = 1.0
        self._drag_start_screen = screen_pos
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.update()

    def _step_3d_orbit(self, screen_pos: QPointF) -> None:
        delta = screen_pos - self._drag_start_screen
        self._drag_start_screen = screen_pos
        self._state.set_view_3d_orbit(
            self._state.view_3d_yaw + delta.x() * 0.45,
            self._state.view_3d_pitch - delta.y() * 0.35,
            enable=True,
        )
        self._scene_rev += 1
        self._state.live_transform_changed.emit()
        self.update()

    def _end_3d_orbit(self) -> None:
        self._orbiting_3d = False
        self._apply_tool_cursor()
        self.update()


class WorkspaceTool(BaseViewportTool):
    """Handles Workspace view tools (Hand/Pan, Zoom Workspace, Rotate Workspace, Orbit, Pan/Tilt)."""

    handled_tools = (
        ToolType.HAND,
        ToolType.ZOOM_WORKSPACE,
        ToolType.ROTATE_WORKSPACE,
        ToolType.ORBIT_WORKSPACE,
        ToolType.PANTILT_WORKSPACE,
    )

    def on_press(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.HAND:
            vp._begin_pan(event.position())
            return True
        if tool in (ToolType.ORBIT_WORKSPACE, ToolType.PANTILT_WORKSPACE):
            vp._begin_3d_orbit(event.position())
            return True
        if tool == ToolType.ZOOM_WORKSPACE:
            vp._prev_zoom_pos = event.position()
            return True
        if tool == ToolType.ROTATE_WORKSPACE:
            vp._prev_rot_screen = event.position()
            return True
        return False

    def on_move(self, event: QMouseEvent, stage_pt: Vec2, delta_stage: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.HAND:
            vp._step_pan(event.position())
            return True
        if tool in (ToolType.ORBIT_WORKSPACE, ToolType.PANTILT_WORKSPACE):
            vp._step_3d_orbit(event.position())
            return True
        if tool == ToolType.ZOOM_WORKSPACE:
            step = event.position() - vp._prev_zoom_pos if hasattr(vp, "_prev_zoom_pos") else (event.position() - vp._drag_start_screen)
            vp._prev_zoom_pos = event.position()
            factor = max(0.85, min(1.18, 1.0 + (step.x() - step.y()) * 0.006))
            anchor_stage = vp._drag_start_stage
            new_zoom = max(0.05, min(32.0, vp._view_zoom * factor))
            vp._view_zoom = new_zoom
            vp._view_pan = QPointF(
                vp._drag_start_screen.x() - anchor_stage.x * new_zoom,
                vp._drag_start_screen.y() - anchor_stage.y * new_zoom,
            )
            vp.update()
            return True
        if tool == ToolType.ROTATE_WORKSPACE:
            vc = QPointF(vp.width() * 0.5, vp.height() * 0.5)
            p_prev = getattr(vp, "_prev_rot_screen", vp._drag_start_screen)
            p_curr = event.position()
            vp._prev_rot_screen = p_curr
            a0 = math.degrees(math.atan2(p_prev.y() - vc.y(), p_prev.x() - vc.x()))
            a1 = math.degrees(math.atan2(p_curr.y() - vc.y(), p_curr.x() - vc.x()))
            da = ((a1 - a0 + 180.0) % 360.0) - 180.0
            vp._view_rotation = (vp._view_rotation + da) % 360.0
            vp.update()
            return True
        return False

    def on_release(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.HAND:
            vp._end_pan()
            return False
        if tool in (ToolType.ORBIT_WORKSPACE, ToolType.PANTILT_WORKSPACE):
            vp._end_3d_orbit()
            return False
        if tool == ToolType.ZOOM_WORKSPACE:
            vp._prev_zoom_pos = event.position()
            return False
        if tool == ToolType.ROTATE_WORKSPACE:
            vp._prev_rot_screen = event.position()
            return False
        return False
