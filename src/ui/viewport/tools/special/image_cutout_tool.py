"""Special image & masking viewport tools (Crop Image, Magic Wand Cutout, and Layer Mask Brush)."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QMouseEvent

from src.core.math.vec2 import Vec2
from src.core.model.layers import ImageLayer, Layer
from src.core.model.types import ToolType
from src.ui.viewport.tools.base import BaseViewportTool


class SpecialCutoutMixin:
    """ViewportWidget mixin owning image crop handle geometry."""

    def _image_crop_handles(self, layer: ImageLayer, frame: float) -> dict[str, QPointF]:
        w = layer.width if layer.width > 0 else 400.0
        h = layer.height if layer.height > 0 else 400.0
        u0, v0, u1, v1 = layer.crop_rect if layer.crop_rect is not None else (0.0, 0.0, 1.0, 1.0)
        qtf = self._get_layer_world_qtransform(layer, frame)
        x0, y0, x1, y1 = u0 * w, v0 * h, u1 * w, v1 * h
        xm, ym = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        return {
            "TL": qtf.map(QPointF(x0, y0)),
            "TM": qtf.map(QPointF(xm, y0)),
            "TR": qtf.map(QPointF(x1, y0)),
            "ML": qtf.map(QPointF(x0, ym)),
            "MR": qtf.map(QPointF(x1, ym)),
            "BL": qtf.map(QPointF(x0, y1)),
            "BM": qtf.map(QPointF(xm, y1)),
            "BR": qtf.map(QPointF(x1, y1)),
        }


class ImageCutoutTool(BaseViewportTool):
    """Handles Crop Image, Magic Wand background removal, and soft Layer Mask erasing/restoring."""

    handled_tools = (
        ToolType.CROP_IMAGE,
        ToolType.MAGIC_WAND,
        ToolType.IMAGE_MASK,
    )

    def _append_mask_stroke(
        self,
        layer: Layer,
        stage_pt: Vec2,
        modifiers: Qt.KeyboardModifier,
        *,
        min_step: float = 0.0,
    ) -> None:
        vp = self._vp
        qtf = vp._get_layer_world_qtransform(layer, float(self.state.current_frame))
        inv_q, ok = qtf.inverted()
        if not ok:
            return
        lpt = inv_q.map(QPointF(stage_pt.x, stage_pt.y))
        lx, ly = float(lpt.x()), float(lpt.y())
        if min_step > 0.0 and layer.mask_strokes:
            if math.hypot(lx - layer.mask_strokes[-1][0], ly - layer.mask_strokes[-1][1]) < min_step:
                return
        alt_held = bool(modifiers & Qt.KeyboardModifier.AltModifier)
        is_erase = (vp._image_mask_mode != "restore") ^ alt_held
        layer.mask_strokes.append((
            lx,
            ly,
            float(vp._image_mask_radius),
            bool(is_erase),
            float(vp._image_mask_softness),
            float(vp._image_mask_opacity),
        ))
        vp._scene_rev += 1
        vp._clear_frame_lru_cache()

    def on_hover(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        if tool == ToolType.IMAGE_MASK:
            self._vp._apply_tool_cursor()
            self._vp.update()
            return True
        return False

    def on_press(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        frame = float(self.state.current_frame)
        if tool == ToolType.MAGIC_WAND:
            vp._set_dragging(False)
            lyr = self.state.get_selected_layer()
            if not isinstance(lyr, ImageLayer):
                picked = vp._pick_layer_at(stage_pt)
                if isinstance(picked, ImageLayer):
                    self.state.select_layer(picked.id)
                    lyr = picked
            if isinstance(lyr, ImageLayer) and lyr.image_path:
                inv = vp._get_layer_world_qtransform(lyr, frame).inverted()[0]
                loc = inv.map(QPointF(stage_pt.x, stage_pt.y))
                iw, ih = max(1.0, float(lyr.width or 512.0)), max(1.0, float(lyr.height or 512.0))
                u = loc.x() / iw
                v = loc.y() / ih
                if 0.0 <= u <= 1.0 and 0.0 <= v <= 1.0:
                    if lyr.crop_rect is not None:
                        u0, v0, u1, v1 = lyr.crop_rect
                        u = u0 + u * (u1 - u0)
                        v = v0 + v * (v1 - v0)
                    self.state.remove_image_background(click_uv=(u, v))
                else:
                    self.state.remove_image_background()
            vp.update()
            return True

        if tool == ToolType.CROP_IMAGE:
            layer = self.state.get_selected_layer()
            if isinstance(layer, ImageLayer) and not layer.locked:
                pts = vp._image_crop_handles(layer, frame)
                tol = 12.0 / max(0.1, vp._view_zoom)
                vp._active_crop_handle = None
                for h_name, hp in pts.items():
                    if math.hypot(stage_pt.x - hp.x(), stage_pt.y - hp.y()) <= tol:
                        vp._active_crop_handle = h_name
                        break
            return True

        if tool == ToolType.IMAGE_MASK:
            layer = self.state.get_selected_layer()
            if layer is not None and not layer.locked:
                self._append_mask_stroke(layer, stage_pt, event.modifiers())
                vp.update()
            return True

        return False

    def on_move(self, event: QMouseEvent, stage_pt: Vec2, delta_stage: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.CROP_IMAGE and vp._active_crop_handle:
            layer = self.state.get_selected_layer()
            if isinstance(layer, ImageLayer) and not layer.locked:
                qtf = vp._get_layer_world_qtransform(layer, float(self.state.current_frame))
                inv_q, ok = qtf.inverted()
                if ok:
                    lpt = inv_q.map(QPointF(stage_pt.x, stage_pt.y))
                    w = max(1.0, layer.width if layer.width > 0 else 400.0)
                    h = max(1.0, layer.height if layer.height > 0 else 400.0)
                    u = max(0.0, min(1.0, float(lpt.x()) / w))
                    v = max(0.0, min(1.0, float(lpt.y()) / h))
                    u0, v0, u1, v1 = layer.crop_rect if layer.crop_rect is not None else (0.0, 0.0, 1.0, 1.0)
                    hn = vp._active_crop_handle
                    if "L" in hn:
                        u0 = min(u1 - 0.02, u)
                    if "R" in hn:
                        u1 = max(u0 + 0.02, u)
                    if "T" in hn:
                        v0 = min(v1 - 0.02, v)
                    if "B" in hn:
                        v1 = max(v0 + 0.02, v)
                    layer.crop_rect = (u0, v0, u1, v1)
                    vp._scene_rev += 1
                    vp.update()
            return True

        if tool == ToolType.IMAGE_MASK:
            layer = self.state.get_selected_layer()
            if layer is not None and not layer.locked:
                step = max(2.0, float(vp._image_mask_radius) * 0.18)
                self._append_mask_stroke(layer, stage_pt, event.modifiers(), min_step=step)
                vp.update()
            return True

        return False

    def on_release(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        if tool == ToolType.CROP_IMAGE:
            self._vp._active_crop_handle = None
            self.state.scene_dirty.emit()
        elif tool == ToolType.IMAGE_MASK:
            self.state.scene_dirty.emit()
        return False
