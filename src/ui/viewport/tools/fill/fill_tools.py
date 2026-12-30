"""Fill, Select/Create/Delete Shape, Paint Bucket flood fill, and Eyedropper tools."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRect, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QPainterPath, QPen

from src.core.math.vec2 import Vec2
from src.core.model.layers import Layer, VectorLayer
from src.core.model.shapes import VectorPath, VectorPoint
from src.core.model.types import ShapeStyle, ToolType
from src.ui.viewport.tools.base import BaseViewportTool


class FillToolMixin:
    """ViewportWidget mixin owning Paint Bucket flood fill, shape style actions, and shape transform snapshots."""

    def _hit_test_shape_badge(self, screen_pos: QPointF) -> int | None:
        if self._state.active_tool != ToolType.SELECT_SHAPE:
            return None
        for p_idx, rect in reversed(self._shape_badge_rects):
            if rect.adjusted(-3.0, -3.0, 3.0, 3.0).contains(screen_pos):
                return p_idx
        return None

    def _flood_fill_vector_region(self, layer: VectorLayer, stage_pt: Vec2, hex_color: str) -> bool:
        """Flood-fill an enclosed region formed by multiple freehand strokes on *layer*."""
        try:
            import cv2
            import numpy as np
        except Exception:
            return False
        frame = float(self._state.current_frame)
        qtf = self._get_layer_world_qtransform(layer, frame)
        inv_q, ok = qtf.inverted()
        lpt = inv_q.map(QPointF(stage_pt.x, stage_pt.y)) if ok else QPointF(stage_pt.x, stage_pt.y)
        dw = max(64, int(self._state.doc.width))
        dh = max(64, int(self._state.doc.height))
        sx, sy = int(round(lpt.x())), int(round(lpt.y()))
        if not (0 <= sx < dw and 0 <= sy < dh):
            return False
        mask_img = QImage(dw, dh, QImage.Format.Format_Grayscale8)
        mask_img.fill(0)
        mp = QPainter(mask_img)
        mp.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        mp.setBrush(Qt.BrushStyle.NoBrush)
        for vp in layer.paths:
            if len(vp.points) < 2:
                continue
            qp = QPainterPath()
            qp.moveTo(vp.points[0].pos.x, vp.points[0].pos.y)
            for i in range(1, len(vp.points)):
                prev, cur = vp.points[i - 1], vp.points[i]
                c1 = prev.handle_out or prev.pos
                c2 = cur.handle_in or cur.pos
                qp.cubicTo(c1.x, c1.y, c2.x, c2.y, cur.pos.x, cur.pos.y)
            if vp.closed:
                qp.closeSubpath()
            mp.setPen(QPen(QColor(255, 255, 255), max(3.0, float(vp.style.stroke_width))))
            mp.drawPath(qp)
        mp.end()

        buf = np.frombuffer(mask_img.constBits(), dtype=np.uint8, count=dh * mask_img.bytesPerLine())
        img_u8 = buf.reshape((dh, mask_img.bytesPerLine()))[:, :dw].copy()
        if img_u8[sy, sx] > 127:
            return False
        ff_mask = np.zeros((dh + 2, dw + 2), dtype=np.uint8)
        cv2.floodFill(img_u8, ff_mask, (sx, sy), 128)
        filled = (ff_mask[1:-1, 1:-1] > 0).astype(np.uint8) * 255
        if filled[0, :].any() or filled[-1, :].any() or filled[:, 0].any() or filled[:, -1].any():
            return False
        contours, _ = cv2.findContours(filled, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return False
        cnt = max(contours, key=cv2.contourArea)
        if cv2.contourArea(cnt) < 16.0:
            return False
        approx = cv2.approxPolyDP(cnt, 2.0, True)
        pts = [VectorPoint(Vec2(float(p[0][0]), float(p[0][1]))) for p in approx]
        if len(pts) < 3:
            return False
        new_vp = VectorPath(
            points=pts,
            style=ShapeStyle(
                fill_enabled=True,
                fill_color=hex_color,
                stroke_enabled=False,
                stroke_color=self._state.active_stroke_color,
                stroke_width=1.0,
            ),
            closed=True,
            name="Flood Fill",
        )
        own_tx = self._state.begin_undo_transaction("Paint Bucket Fill")
        layer.paths.insert(0, new_vp)
        self._state.selected_path_idx = 0
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()
        return True

    def _create_shape_from_active(self) -> bool:
        layer = self._state.get_selected_layer()
        if not isinstance(layer, VectorLayer) or not layer.paths:
            return False
        idx = self._state.selected_path_idx
        if idx is None and self._selected_vector_points:
            idx = next(iter(self._selected_vector_points))[0]
        vp = layer.paths[idx] if (idx is not None and 0 <= idx < len(layer.paths)) else layer.paths[-1]
        if len(vp.points) >= 3:
            vp.closed = True
        vp.style.fill_enabled = True
        vp.style.fill_color = self._state.active_fill_color
        vp.style.stroke_enabled = True
        vp.style.stroke_color = self._state.active_stroke_color
        self._scene_rev += 1
        self._state.scene_dirty.emit()
        self.update()
        return True

    def _snapshot_selected_path(self, layer: Layer) -> None:
        pidx = self._state.selected_path_idx
        if isinstance(layer, VectorLayer) and pidx is not None and 0 <= pidx < len(layer.paths):
            vp = layer.paths[pidx]
            self._path_drag_orig = [
                (
                    Vec2(pt.pos.x, pt.pos.y),
                    Vec2(pt.handle_in.x, pt.handle_in.y) if pt.handle_in else None,
                    Vec2(pt.handle_out.x, pt.handle_out.y) if pt.handle_out else None,
                )
                for pt in vp.points
            ]
        else:
            self._path_drag_orig = None

    def _transform_selected_path(
        self,
        layer: Layer,
        stage_pt: Vec2,
        *,
        move: bool = False,
        scale_xy: tuple[float, float] | None = None,
        rotate_deg: float | None = None,
    ) -> bool:
        pidx = self._state.selected_path_idx
        orig = getattr(self, "_path_drag_orig", None)
        if not isinstance(layer, VectorLayer) or pidx is None or not orig or not (0 <= pidx < len(layer.paths)):
            return False
        vp = layer.paths[pidx]
        if len(vp.points) != len(orig):
            return False
        inv, ok = self._get_layer_world_qtransform(layer, float(self._state.current_frame)).inverted()
        if not ok:
            return False
        xs = [p[0].x for p in orig]
        ys = [p[0].y for p in orig]
        cx, cy = (min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5

        if move:
            p0 = inv.map(QPointF(self._drag_start_stage.x, self._drag_start_stage.y))
            p1 = inv.map(QPointF(stage_pt.x, stage_pt.y))
            dx, dy = p1.x() - p0.x(), p1.y() - p0.y()
            xform = lambda v: Vec2(v.x + dx, v.y + dy)
        elif scale_xy is not None:
            sx, sy = scale_xy
            xform = lambda v: Vec2(cx + (v.x - cx) * sx, cy + (v.y - cy) * sy)
        elif rotate_deg is not None:
            rad = math.radians(rotate_deg)
            ca, sa = math.cos(rad), math.sin(rad)
            xform = lambda v: Vec2(cx + (v.x - cx) * ca - (v.y - cy) * sa, cy + (v.x - cx) * sa + (v.y - cy) * ca)
        else:
            return False

        for i, (op, oin, oout) in enumerate(orig):
            pt = vp.points[i]
            pt.pos = xform(op)
            pt.handle_in = xform(oin) if oin is not None else None
            pt.handle_out = xform(oout) if oout is not None else None
            if self._state.current_frame > 0:
                self._state.set_vector_point_pos(layer, pidx, i, pt.pos)
        self._state.scene_dirty.emit()
        return True


class FillShapeTool(BaseViewportTool):
    """Handles Select Shape, Paint Bucket, Create Shape, Eyedropper, and Delete Shape."""

    handled_tools = (
        ToolType.SELECT_SHAPE,
        ToolType.PAINT_BUCKET,
        ToolType.CREATE_SHAPE,
        ToolType.EYEDROPPER,
        ToolType.DELETE_SHAPE,
    )

    def on_hover(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.SELECT_SHAPE:
            if vp._hit_test_shape_badge(event.position()) is not None:
                vp.setCursor(Qt.CursorShape.PointingHandCursor)
                return True
            vp._apply_tool_cursor()
            return True
        if tool == ToolType.EYEDROPPER:
            vp._eyedropper_hover_pos = QPointF(event.position())
            vp._eyedropper_hover_color = vp._sample_stage_pixel_color(event.position())
            vp.update()
            return True
        return False

    def on_press(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.SELECT_SHAPE:
            badge_idx = vp._hit_test_shape_badge(event.position())
            cur_lyr = self.state.get_selected_layer()
            if badge_idx is not None and isinstance(cur_lyr, VectorLayer) and 0 <= badge_idx < len(cur_lyr.paths):
                deep = (cur_lyr, badge_idx)
            else:
                deep = vp._pick_deepest_vector_at(stage_pt)
            shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            ctrl = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
            alt = bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)
            if deep is not None:
                v_layer, p_idx = deep
                same_layer = self.state.selected_layer_id == v_layer.id
                if not same_layer:
                    self.state.select_layer(v_layer.id)
                vp._editing_vector_layer_id = v_layer.id
                vp._editing_path_idx = None
                cur_list = list(getattr(self.state, "selected_path_indices", [])) if same_layer else []
                if not cur_list and same_layer and self.state.selected_path_idx is not None:
                    cur_list = [self.state.selected_path_idx]
                if alt:
                    if p_idx in cur_list:
                        cur_list.remove(p_idx)
                    self.state.selected_path_indices = cur_list
                    self.state.selected_path_idx = cur_list[-1] if cur_list else None
                elif shift or ctrl:
                    if p_idx in cur_list:
                        cur_list.remove(p_idx)
                    else:
                        cur_list.append(p_idx)
                    self.state.selected_path_indices = cur_list
                    self.state.selected_path_idx = cur_list[-1] if cur_list else None
                else:
                    self.state.selected_path_indices = [p_idx]
                    self.state.selected_path_idx = p_idx
                self.state.selection_changed.emit()
            elif not (shift or ctrl or alt):
                self.state.selected_path_indices = []
                self.state.selected_path_idx = None
                self.state.selection_changed.emit()
            vp.update()
            return True

        if tool == ToolType.PAINT_BUCKET:
            deep = vp._pick_deepest_vector_at(stage_pt, allow_open_interior=True)
            if deep is not None:
                v_layer, p_idx = deep
                self.state.select_layer(v_layer.id)
                self.state.selected_path_idx = p_idx
                self.state.apply_color_to_selection(self.state.active_fill_color, target="fill", layer=v_layer, path_idx=p_idx)
            else:
                sel_lyr = self.state.get_selected_layer()
                filled = (
                    vp._flood_fill_vector_region(sel_lyr, stage_pt, self.state.active_fill_color)
                    if isinstance(sel_lyr, VectorLayer) and sel_lyr.paths
                    else False
                )
                if not filled:
                    self.state.apply_color_to_selection(self.state.active_fill_color, target="fill")
            vp.update()
            return True

        if tool == ToolType.CREATE_SHAPE:
            deep = vp._pick_deepest_vector_at(stage_pt, allow_open_interior=True)
            if deep is not None:
                v_layer, p_idx = deep
                self.state.select_layer(v_layer.id)
                self.state.selected_path_idx = p_idx
            own_tx = self.state.begin_undo_transaction("Create Shape")
            vp._create_shape_from_active()
            if own_tx:
                self.state.commit_undo_transaction()
            return True

        if tool == ToolType.EYEDROPPER:
            deep = vp._pick_deepest_vector_at(stage_pt)
            if deep is not None:
                v_layer, p_idx = deep
                vpath = v_layer.paths[p_idx]
                if event.modifiers() & Qt.KeyboardModifier.AltModifier:
                    own_tx = self.state.begin_undo_transaction("Apply Eyedropper Style")
                    vpath.style.fill_color = self.state.active_fill_color
                    vpath.style.stroke_color = self.state.active_stroke_color
                    vpath.style.stroke_width = float(self.state.active_stroke_width)
                    if own_tx:
                        self.state.commit_undo_transaction()
                    vp._scene_rev += 1
                    vp._hud_text = "Style Applied (Alt+Click)"
                else:
                    self.state.active_fill_color = vpath.style.fill_color
                    self.state.active_stroke_color = vpath.style.stroke_color
                    self.state.brush_size = vpath.style.stroke_width
                    self.state.active_stroke_width = float(vpath.style.stroke_width)
            else:
                px = vp.grab(QRect(int(event.position().x()), int(event.position().y()), 1, 1)).toImage()
                if not px.isNull():
                    col = px.pixelColor(0, 0)
                    if bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                        self.state.active_stroke_color = col.name()
                    else:
                        self.state.active_fill_color = col.name()
            self.state.scene_dirty.emit()
            vp.update()
            return True

        if tool == ToolType.DELETE_SHAPE:
            deep = vp._pick_deepest_vector_at(stage_pt)
            if deep is not None:
                v_layer, p_idx = deep
                if 0 <= p_idx < len(v_layer.paths):
                    own_tx = self.state.begin_undo_transaction("Delete Shape")
                    v_layer.paths.pop(p_idx)
                    self.state.selected_path_idx = None
                    self.state.selected_path_indices = []
                    if own_tx:
                        self.state.commit_undo_transaction()
                    vp._scene_rev += 1
                    self.state.selection_changed.emit()
                    self.state.scene_dirty.emit()
                    vp.update()
            return True

        return False

    def on_move(self, event: QMouseEvent, stage_pt: Vec2, delta_stage: Vec2, tool: ToolType) -> bool:
        return False
