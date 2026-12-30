"""Rulers, smart/manual guidelines, symmetry axes, safe margins, camera frame, hover highlight, HUD, and eyedropper loupe."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen

from src.core.interpolation.evaluator import evaluate_camera
from src.core.model.types import ToolType
from src.ui.components.camera_frame import CameraFrameOverlay
from src.ui.theme import is_light_mode

if TYPE_CHECKING:
    from src.ui.viewport.widget import ViewportWidget


class GuidesOverlay:
    """Renders stage rulers, guides, symmetry lines, safe margins, camera bounds, HUD, and eyedropper loupe."""

    def __init__(self, viewport: ViewportWidget) -> None:
        self._vp = viewport

    def draw_hover_layer_highlight(self, painter: QPainter) -> None:
        vp = self._vp
        rect = getattr(vp, "_hover_layer_rect", None)
        if rect is None or rect.isEmpty() or vp._dragging:
            return
        if vp._state.active_tool not in (ToolType.TRANSFORM, ToolType.SELECT):
            return
        inv_z = 1.0 / max(0.1, vp._view_zoom)
        painter.save()
        painter.setPen(QPen(QColor(56, 189, 248, 175), 1.4 * inv_z))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(rect)
        painter.restore()

    def sample_stage_pixel_color(self, screen_pos: QPointF) -> QColor | None:
        """Fast 1x1 pixel color sample from the cached stage pixmap at *screen_pos*."""
        pm = self._vp._stage_cache_pm
        if pm is not None and not pm.isNull():
            dpr = max(1.0, float(pm.devicePixelRatio()))
            px = int(round(screen_pos.x() * dpr))
            py = int(round(screen_pos.y() * dpr))
            if 0 <= px < pm.width() and 0 <= py < pm.height():
                qim = pm.copy(px, py, 1, 1).toImage()
                if not qim.isNull():
                    c = qim.pixelColor(0, 0)
                    if c.alpha() > 0:
                        return QColor(c.red(), c.green(), c.blue())
        return QColor("#DCE1EA" if is_light_mode() else "#181B22")

    def draw_eyedropper_loupe(self, painter: QPainter) -> None:
        """Draw a Photoshop-style live dual-color ring around the Eyedropper cursor."""
        vp = self._vp
        if (
            vp._state.active_tool != ToolType.EYEDROPPER
            or vp._eyedropper_hover_pos is None
            or vp._eyedropper_hover_color is None
            or vp._space_held
        ):
            return
        cx = float(vp._eyedropper_hover_pos.x())
        cy = float(vp._eyedropper_hover_pos.y())
        new_col = vp._eyedropper_hover_color
        old_col = QColor(vp._state.active_fill_color)
        if not old_col.isValid():
            old_col = QColor("#FFFFFF")

        r = 25.0
        ring_w = 7.0
        rect = QRectF(cx - r, cy - r, r * 2.0, r * 2.0)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(15, 23, 42, 220), ring_w + 3.0))
        painter.drawEllipse(rect)
        painter.setPen(QPen(new_col, ring_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        painter.drawArc(rect, 0, 180 * 16)
        painter.setPen(QPen(old_col, ring_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        painter.drawArc(rect, 180 * 16, 180 * 16)
        painter.setPen(QPen(QColor(255, 255, 255, 210), 1.1))
        painter.drawEllipse(QRectF(cx - (r - ring_w * 0.5), cy - (r - ring_w * 0.5), (r - ring_w * 0.5) * 2.0, (r - ring_w * 0.5) * 2.0))
        painter.drawEllipse(QRectF(cx - (r + ring_w * 0.5), cy - (r + ring_w * 0.5), (r + ring_w * 0.5) * 2.0, (r + ring_w * 0.5) * 2.0))

        hex_txt = new_col.name().upper()
        pill_w = 68.0
        pill_h = 18.0
        px = max(4.0, min(float(vp.width()) - pill_w - 4.0, cx - pill_w * 0.5))
        py = cy + r + 8.0
        if py + pill_h > float(vp.height()) - 4.0:
            py = cy - r - pill_h - 8.0
        painter.setPen(QPen(QColor("#38BDF8"), 1.0))
        painter.setBrush(QColor(15, 23, 42, 225))
        painter.drawRect(QRectF(px, py, pill_w, pill_h))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(new_col)
        painter.drawEllipse(QRectF(px + 5.0, py + 4.5, 9.0, 9.0))
        painter.setPen(QColor("#F8FAFC"))
        painter.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        painter.drawText(QRectF(px + 16.0, py, pill_w - 18.0, pill_h), Qt.AlignmentFlag.AlignCenter, hex_txt)
        painter.restore()

    def draw_transform_hud(self, painter: QPainter) -> None:
        vp = self._vp
        txt = getattr(vp, "_hud_text", "")
        if not txt or not vp._dragging or vp._hover_stage_pt is None:
            return
        scr = vp._get_view_qtransform().map(QPointF(vp._drag_curr_stage.x, vp._drag_curr_stage.y))
        painter.save()
        w = max(90, len(txt) * 7 + 16)
        rx = min(vp.width() - w - 8, int(scr.x()) + 16)
        ry = max(8, int(scr.y()) - 30)
        painter.setPen(QPen(QColor("#38BDF8"), 1.0))
        painter.setBrush(QColor(15, 23, 42, 225))
        painter.drawRect(QRectF(rx, ry, w, 24))
        painter.setPen(QColor("#F8FAFC"))
        painter.drawText(QRectF(rx, ry, w, 24), Qt.AlignmentFlag.AlignCenter, txt)
        painter.restore()

    def draw_guidelines(self, painter: QPainter) -> None:
        vp = self._vp
        has_manual = vp._show_guides and (bool(vp._guides_h) or bool(vp._guides_v))
        has_smart = vp._active_snap_x is not None or vp._active_snap_y is not None or bool(vp._active_spacing_guides)
        if not has_manual and not has_smart:
            return
        inv_zoom = 1.0 / max(0.1, vp._view_zoom)
        dw, dh = float(vp._state.doc.width), float(vp._state.doc.height)
        painter.save()
        if has_manual:
            for gy in vp._guides_h:
                snapped = vp._active_snap_y is not None and abs(gy - vp._active_snap_y) < 1e-4
                painter.setPen(QPen(QColor("#FF2A85") if snapped else QColor("#00E5FF"), (1.8 if snapped else 1.2) * inv_zoom, Qt.PenStyle.SolidLine if snapped else Qt.PenStyle.DashLine))
                painter.drawLine(QPointF(-20000.0, gy), QPointF(20000.0, gy))
            for gx in vp._guides_v:
                snapped = vp._active_snap_x is not None and abs(gx - vp._active_snap_x) < 1e-4
                painter.setPen(QPen(QColor("#FF2A85") if snapped else QColor("#00E5FF"), (1.8 if snapped else 1.2) * inv_zoom, Qt.PenStyle.SolidLine if snapped else Qt.PenStyle.DashLine))
                painter.drawLine(QPointF(gx, -20000.0), QPointF(gx, 20000.0))
        smart_pen = QPen(QColor("#FF2A85"), 1.5 * inv_zoom, Qt.PenStyle.SolidLine)
        if vp._active_snap_x is not None:
            gx = vp._active_snap_x
            painter.setPen(smart_pen)
            painter.drawLine(QPointF(gx, 0.0), QPointF(gx, dh))
        if vp._active_snap_y is not None:
            gy = vp._active_snap_y
            painter.setPen(smart_pen)
            painter.drawLine(QPointF(0.0, gy), QPointF(dw, gy))
        if vp._active_spacing_guides:
            sp_pen = QPen(QColor("#FF2A85"), 1.4 * inv_zoom, Qt.PenStyle.SolidLine)
            tick = 6.0 * inv_zoom
            arr = 4.5 * inv_zoom
            wxf = painter.worldTransform()
            for axis, p0, p1, cross, gap_px in vp._active_spacing_guides:
                if p1 - p0 < 1e-3:
                    continue
                painter.setPen(sp_pen)
                if axis == "h":
                    painter.drawLine(QPointF(p0, cross), QPointF(p1, cross))
                    painter.drawLine(QPointF(p0, cross - tick), QPointF(p0, cross + tick))
                    painter.drawLine(QPointF(p1, cross - tick), QPointF(p1, cross + tick))
                    if p1 - p0 > arr * 2.5:
                        painter.drawLine(QPointF(p0, cross), QPointF(p0 + arr, cross - arr * 0.6))
                        painter.drawLine(QPointF(p0, cross), QPointF(p0 + arr, cross + arr * 0.6))
                        painter.drawLine(QPointF(p1, cross), QPointF(p1 - arr, cross - arr * 0.6))
                        painter.drawLine(QPointF(p1, cross), QPointF(p1 - arr, cross + arr * 0.6))
                    mid_scr = wxf.map(QPointF(0.5 * (p0 + p1), cross))
                else:
                    painter.drawLine(QPointF(cross, p0), QPointF(cross, p1))
                    painter.drawLine(QPointF(cross - tick, p0), QPointF(cross + tick, p0))
                    painter.drawLine(QPointF(cross - tick, p1), QPointF(cross + tick, p1))
                    if p1 - p0 > arr * 2.5:
                        painter.drawLine(QPointF(cross, p0), QPointF(cross - arr * 0.6, p0 + arr))
                        painter.drawLine(QPointF(cross, p0), QPointF(cross + arr * 0.6, p0 + arr))
                        painter.drawLine(QPointF(cross, p1), QPointF(cross - arr * 0.6, p1 - arr))
                        painter.drawLine(QPointF(cross, p1), QPointF(cross + arr * 0.6, p1 - arr))
                    mid_scr = wxf.map(QPointF(cross, 0.5 * (p0 + p1)))
                painter.save()
                painter.setWorldMatrixEnabled(False)
                font = painter.font()
                font.setPixelSize(10)
                font.setBold(True)
                painter.setFont(font)
                lbl = f"{int(round(gap_px))}"
                fm = painter.fontMetrics()
                bw = fm.horizontalAdvance(lbl) + 8.0
                bh = fm.height() + 2.0
                off_y = -bh * 0.5 - 8.0 if axis == "h" else -bh * 0.5
                off_x = -bw * 0.5 if axis == "h" else 8.0
                pill = QRectF(mid_scr.x() + off_x, mid_scr.y() + off_y, bw, bh)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#FF2A85"))
                painter.drawRect(pill)
                painter.setPen(QColor("#FFFFFF"))
                painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, lbl)
                painter.restore()
        painter.restore()

    def draw_symmetry_guides(self, painter: QPainter) -> None:
        """Draw crisp dashed symmetry axis line(s) on the canvas for Mirror, 4-Way, and Mandala modes."""
        vp = self._vp
        mode = str(getattr(vp._state, "symmetry_mode", "off") or "off")
        if mode == "off":
            return
        dw = float(vp._state.doc.width)
        dh = float(vp._state.doc.height)
        if dw <= 1.0 or dh <= 1.0:
            return
        cx, cy = dw * 0.5, dh * 0.5
        inv_z = 1.0 / max(0.1, vp._view_zoom)
        painter.save()
        painter.setClipRect(QRectF(0.0, 0.0, dw, dh))
        pen = QPen(QColor("#0EA5E9"), 1.5, Qt.PenStyle.DashLine)
        pen.setCosmetic(True)
        pen.setDashPattern([6.0, 4.0])
        painter.setPen(pen)
        if mode == "mirror_x":
            painter.drawLine(QPointF(cx, 0.0), QPointF(cx, dh))
        elif mode == "mirror_y":
            painter.drawLine(QPointF(0.0, cy), QPointF(dw, cy))
        elif mode == "quad":
            painter.drawLine(QPointF(cx, 0.0), QPointF(cx, dh))
            painter.drawLine(QPointF(0.0, cy), QPointF(dw, cy))
        elif mode.startswith("mandala_"):
            try:
                n = max(3, int(mode.split("_")[1]))
            except (IndexError, ValueError):
                n = 6
            rad = math.hypot(dw, dh) * 0.6
            for k in range(n):
                ang = (2.0 * math.pi * k) / float(n) - math.pi * 0.5
                painter.drawLine(QPointF(cx, cy), QPointF(cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
        cpen = QPen(QColor("#0EA5E9"), 1.4)
        cpen.setCosmetic(True)
        painter.setPen(cpen)
        painter.setBrush(QColor("#FFFFFF"))
        r_dot = 4.0 * inv_z
        painter.drawEllipse(QPointF(cx, cy), r_dot, r_dot)
        painter.restore()

    def _cosmetic_pen(self, color: QColor, width: float, style: Qt.PenStyle) -> QPen:
        pen = QPen(color, width, style)
        pen.setCosmetic(True)
        return pen

    def draw_safe_margins(self, painter: QPainter) -> None:
        """Draw Broadcast Action Safe (90%) and Title Safe (80%) margins with subtle dual contrast."""
        vp = self._vp
        dw = float(vp._state.doc.width)
        dh = float(vp._state.doc.height)
        if dw <= 1.0 or dh <= 1.0:
            return
        painter.save()
        painter.setBrush(Qt.BrushStyle.NoBrush)
        action_rect = QRectF(dw * 0.05, dh * 0.05, dw * 0.90, dh * 0.90)
        title_rect = QRectF(dw * 0.10, dh * 0.10, dw * 0.80, dh * 0.80)
        halo_pen = self._cosmetic_pen(QColor(0, 0, 0, 75), 2.4, Qt.PenStyle.DashLine)
        painter.setPen(halo_pen)
        painter.drawRect(action_rect)
        painter.drawRect(title_rect)
        painter.setPen(self._cosmetic_pen(QColor(56, 189, 248, 200), 1.1, Qt.PenStyle.DashLine))
        painter.drawRect(action_rect)
        painter.setPen(self._cosmetic_pen(QColor(52, 211, 153, 210), 1.1, Qt.PenStyle.DashLine))
        painter.drawRect(title_rect)
        wxf = painter.worldTransform()
        painter.setWorldMatrixEnabled(False)
        font = painter.font()
        font.setPixelSize(9)
        font.setBold(True)
        painter.setFont(font)
        for rect, lbl, col in (
            (action_rect, "ACTION 90%", QColor("#38BDF8")),
            (title_rect, "TITLE 80%", QColor("#34D399")),
        ):
            pt = wxf.map(rect.topLeft())
            tw = painter.fontMetrics().horizontalAdvance(lbl) + 6
            badge = QRectF(pt.x() + 2.0, pt.y() + 2.0, tw, 13.0)
            painter.fillRect(badge, QColor(15, 23, 42, 185))
            painter.setPen(col)
            painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, lbl)
        painter.restore()

    def draw_rule_of_thirds(self, painter: QPainter) -> None:
        """Draw crisp 3x3 Rule-of-Thirds grid with intersection power-point ticks."""
        vp = self._vp
        dw = float(vp._state.doc.width)
        dh = float(vp._state.doc.height)
        if dw <= 1.0 or dh <= 1.0:
            return
        inv_z = 1.0 / max(0.1, vp._view_zoom)
        painter.save()
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for color, width, style in (
            (QColor(0, 0, 0, 65), 2.2, Qt.PenStyle.SolidLine),
            (QColor(250, 204, 21, 185), 1.0, Qt.PenStyle.DashLine),
        ):
            painter.setPen(self._cosmetic_pen(color, width, style))
            for frac in (1.0 / 3.0, 2.0 / 3.0):
                painter.drawLine(QPointF(dw * frac, 0.0), QPointF(dw * frac, dh))
                painter.drawLine(QPointF(0.0, dh * frac), QPointF(dw, dh * frac))
        tick = 7.0 * inv_z
        painter.setPen(self._cosmetic_pen(QColor(250, 204, 21, 225), 1.5, Qt.PenStyle.SolidLine))
        for fx in (1.0 / 3.0, 2.0 / 3.0):
            for fy in (1.0 / 3.0, 2.0 / 3.0):
                px, py = dw * fx, dh * fy
                painter.drawLine(QPointF(px - tick, py), QPointF(px + tick, py))
                painter.drawLine(QPointF(px, py - tick), QPointF(px, py + tick))
        painter.restore()

    def draw_center_crosshair(self, painter: QPainter) -> None:
        """Draw stage center crosshair reticle and edge midpoint framing ticks."""
        vp = self._vp
        dw = float(vp._state.doc.width)
        dh = float(vp._state.doc.height)
        if dw <= 1.0 or dh <= 1.0:
            return
        cx, cy = dw * 0.5, dh * 0.5
        inv_z = 1.0 / max(0.1, vp._view_zoom)
        gap = 6.0 * inv_z
        arm = 24.0 * inv_z
        edge = 14.0 * inv_z
        painter.save()
        for color, width in ((QColor(0, 0, 0, 80), 2.5), (QColor(244, 114, 182, 220), 1.15)):
            painter.setPen(self._cosmetic_pen(color, width, Qt.PenStyle.SolidLine))
            painter.drawLine(QPointF(cx - arm, cy), QPointF(cx - gap, cy))
            painter.drawLine(QPointF(cx + gap, cy), QPointF(cx + arm, cy))
            painter.drawLine(QPointF(cx, cy - arm), QPointF(cx, cy - gap))
            painter.drawLine(QPointF(cx, cy + gap), QPointF(cx, cy + arm))
            painter.drawLine(QPointF(cx, 0.0), QPointF(cx, edge))
            painter.drawLine(QPointF(cx, dh - edge), QPointF(cx, dh))
            painter.drawLine(QPointF(0.0, cy), QPointF(edge, cy))
            painter.drawLine(QPointF(dw - edge, cy), QPointF(dw, cy))
        painter.restore()

    def draw_composition_guides(self, painter: QPainter) -> None:
        """Draw whichever stage composition guides are enabled (never exported)."""
        vp = self._vp
        if getattr(vp, "_show_safe_margins", False):
            self.draw_safe_margins(painter)
        if getattr(vp, "_show_rule_of_thirds", False):
            self.draw_rule_of_thirds(painter)
        if getattr(vp, "_show_center_crosshair", False):
            self.draw_center_crosshair(painter)

    def draw_rulers(self, painter: QPainter) -> None:
        vp = self._vp
        rs = 20
        w, h = vp.width(), vp.height()
        light = is_light_mode()
        bg = QColor("#E5E7EB" if light else "#20242E")
        fg = QColor("#374151" if light else "#9DA5B4")
        border = QColor("#CBD5E1" if light else "#2A303C")
        painter.save()
        painter.fillRect(0, 0, w, rs, bg)
        painter.fillRect(0, 0, rs, h, bg)
        painter.setPen(QPen(border, 1.0))
        painter.drawLine(rs, rs, w, rs)
        painter.drawLine(rs, rs, rs, h)

        step = 100 if vp._view_zoom >= 0.4 else 200
        s0 = vp._screen_to_stage(QPointF(rs, rs))
        s1 = vp._screen_to_stage(QPointF(w, h))

        painter.setPen(QPen(fg, 1.0))
        gx = int(s0.x // step) * step
        while gx <= s1.x:
            sx = gx * vp._view_zoom + vp._view_pan.x()
            if sx >= rs:
                painter.drawLine(int(sx), rs - 6, int(sx), rs)
                painter.drawText(int(sx) + 2, 13, str(gx))
            gx += step

        gy = int(s0.y // step) * step
        while gy <= s1.y:
            sy = gy * vp._view_zoom + vp._view_pan.y()
            if sy >= rs:
                painter.drawLine(rs - 6, int(sy), rs, int(sy))
                painter.drawText(2, int(sy) - 2, str(gy))
            gy += step

        painter.fillRect(0, 0, rs, rs, bg)
        painter.setPen(QPen(border, 1.0))
        painter.drawRect(0, 0, rs, rs)
        painter.restore()

    def draw_camera_frame(self, painter: QPainter) -> None:
        vp = self._vp
        if float(getattr(vp._state, "view_3d_progress", 0.0)) > 0.04 and not vp._camera_preview_mode:
            return
        doc = vp._state.doc
        cam = evaluate_camera(doc, float(vp._state.current_frame))
        inv_zoom = 1.0 / max(0.1, vp._view_zoom)
        CameraFrameOverlay.draw(
            painter,
            float(doc.width),
            float(doc.height),
            cam,
            inv_zoom,
            preview_mode=vp._camera_preview_mode,
        )

    def draw_snap_grid(self, painter: QPainter) -> None:
        """Draw crisp stage snap grid inside document bounds (never exported)."""
        vp = self._vp
        dw = float(vp._state.doc.width)
        dh = float(vp._state.doc.height)
        step = max(4.0, float(getattr(vp, "_grid_size", 20.0) or 20.0))
        if dw <= 1.0 or dh <= 1.0:
            return
        major_step = step * 5.0
        zoom = max(0.05, float(vp._view_zoom))
        draw_minor = (step * zoom) >= 8.0
        draw_major = (major_step * zoom) >= 10.0
        if not draw_minor and not draw_major:
            return
        light = is_light_mode()
        minor_col = QColor(15, 23, 42, 26) if light else QColor(148, 163, 184, 34)
        major_col = QColor(15, 23, 42, 54) if light else QColor(148, 163, 184, 68)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setClipRect(QRectF(0.0, 0.0, dw, dh))
        if draw_minor:
            painter.setPen(self._cosmetic_pen(minor_col, 1.0, Qt.PenStyle.SolidLine))
            x = step
            while x < dw:
                if abs(x % major_step) > 1e-3:
                    painter.drawLine(QPointF(x, 0.0), QPointF(x, dh))
                x += step
            y = step
            while y < dh:
                if abs(y % major_step) > 1e-3:
                    painter.drawLine(QPointF(0.0, y), QPointF(dw, y))
                y += step
        if draw_major:
            painter.setPen(self._cosmetic_pen(major_col, 1.0, Qt.PenStyle.SolidLine))
            x = major_step
            while x < dw:
                painter.drawLine(QPointF(x, 0.0), QPointF(x, dh))
                x += major_step
            y = major_step
            while y < dh:
                painter.drawLine(QPointF(0.0, y), QPointF(dw, y))
                y += major_step
        painter.restore()

    def draw_layer_labels(self, painter: QPainter) -> None:
        """Draw crisp screen-space name pills on visible root layers (never exported)."""
        vp = self._vp
        doc = vp._state.doc
        frame = float(vp._state.current_frame)
        sel_id = vp._state.selected_layer_id
        wxf = painter.worldTransform()
        light = is_light_mode()
        items: list[tuple[QPointF, str, bool, str]] = []
        for lyr in doc.layers:
            if not lyr.visible or getattr(lyr, "hide_in_editing", False):
                continue
            rect = vp._compute_layer_bounds(lyr, frame)
            if rect is None or rect.isEmpty():
                continue
            scr = wxf.map(rect.topLeft())
            lbl = (lyr.name or "Layer").strip()
            if len(lbl) > 26:
                lbl = lbl[:25] + "…"
            items.append((scr, lbl, lyr.id == sel_id, str(getattr(lyr, "label_color", "") or "")))
        if not items:
            return
        painter.save()
        painter.setWorldMatrixEnabled(False)
        font = painter.font()
        font.setPixelSize(10)
        font.setBold(True)
        painter.setFont(font)
        fm = painter.fontMetrics()
        for scr, lbl, is_sel, lcol in items:
            has_dot = bool(lcol and QColor(lcol).isValid())
            pad_l = 15.0 if has_dot else 6.0
            tw = fm.horizontalAdvance(lbl) + pad_l + 6.0
            th = float(fm.height() + 4)
            bx = max(4.0, min(float(vp.width()) - tw - 4.0, scr.x()))
            by = max(24.0 if vp._show_rulers else 4.0, min(float(vp.height()) - th - 4.0, scr.y() - th - 2.0))
            box = QRectF(bx, by, tw, th)
            if is_sel:
                bdr_c = QColor("#2563EB" if light else "#38BDF8")
                bg_c = QColor(219, 234, 254, 238) if light else QColor(15, 23, 42, 235)
                fg_c = QColor("#1E3A8A" if light else "#E0F2FE")
            else:
                bdr_c = QColor("#94A3B8" if light else "#475569")
                bg_c = QColor(255, 255, 255, 224) if light else QColor(15, 23, 42, 205)
                fg_c = QColor("#0F172A" if light else "#E2E8F0")
            painter.setPen(self._cosmetic_pen(bdr_c, 1.0, Qt.PenStyle.SolidLine))
            painter.setBrush(bg_c)
            painter.drawRect(box)
            if has_dot:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(lcol))
                painter.drawRect(QRectF(bx + 5.0, by + (th - 6.0) * 0.5, 6.0, 6.0))
            painter.setPen(fg_c)
            painter.drawText(QRectF(bx + pad_l, by, tw - pad_l - 4.0, th), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, lbl)
        painter.restore()

    def draw_camera_path(self, painter: QPainter) -> None:
        """Draw the animated camera center trajectory and keyframe diamonds (never exported)."""
        vp = self._vp
        doc = vp._state.doc
        cam_tracks = getattr(doc, "camera_tracks", None) or {}
        tx = cam_tracks.get("x")
        ty = cam_tracks.get("y")
        kf_frames = sorted(
            {int(k.frame) for tr in (tx, ty) if tr is not None for k in tr.keyframes}
        )
        if len(kf_frames) < 2:
            return
        cx = float(doc.width) * 0.5
        cy = float(doc.height) * 0.5
        inv_z = 1.0 / max(0.1, vp._view_zoom)
        f_min, f_max = kf_frames[0], kf_frames[-1]
        span = max(1, f_max - f_min)
        steps = max(24, min(180, span * 2))

        from PySide6.QtGui import QPainterPath, QPolygonF
        path = QPainterPath()
        for i in range(steps + 1):
            f = f_min + (span * i) / float(steps)
            cam_i = evaluate_camera(doc, f)
            pt = QPointF(cx + float(cam_i.x), cy + float(cam_i.y))
            if i == 0:
                path.moveTo(pt)
            else:
                path.lineTo(pt)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(self._cosmetic_pen(QColor(15, 23, 42, 165), 3.4, Qt.PenStyle.SolidLine))
        painter.drawPath(path)
        painter.setPen(self._cosmetic_pen(QColor("#F59E0B"), 1.7, Qt.PenStyle.DashLine))
        painter.drawPath(path)

        d_r = 5.0 * inv_z
        wxf = painter.worldTransform()
        badges: list[tuple[QPointF, str, bool]] = []
        for f in kf_frames:
            cam_k = evaluate_camera(doc, float(f))
            kx, ky = cx + float(cam_k.x), cy + float(cam_k.y)
            dia = QPolygonF([
                QPointF(kx, ky - d_r),
                QPointF(kx + d_r, ky),
                QPointF(kx, ky + d_r),
                QPointF(kx - d_r, ky),
            ])
            is_cur = int(vp._state.current_frame) == f
            painter.setBrush(QColor("#38BDF8" if is_cur else "#F59E0B"))
            painter.setPen(self._cosmetic_pen(QColor("#0F172A"), 1.2, Qt.PenStyle.SolidLine))
            painter.drawPolygon(dia)
            badges.append((wxf.map(QPointF(kx, ky)), f"F{f}", is_cur))

        painter.setWorldMatrixEnabled(False)
        font = painter.font()
        font.setPixelSize(9)
        font.setBold(True)
        painter.setFont(font)
        fm = painter.fontMetrics()
        light = is_light_mode()
        for scr_pt, lbl, is_cur in badges:
            tw = fm.horizontalAdvance(lbl) + 8.0
            th = float(fm.height() + 2)
            box = QRectF(scr_pt.x() + 8.0, scr_pt.y() - th * 0.5, tw, th)
            painter.setPen(self._cosmetic_pen(QColor("#38BDF8" if is_cur else "#F59E0B"), 1.0, Qt.PenStyle.SolidLine))
            painter.setBrush(QColor(255, 255, 255, 232) if light else QColor(15, 23, 42, 225))
            painter.drawRect(box)
            painter.setPen(QColor("#0F172A") if light else QColor("#FEF3C7"))
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, lbl)
        painter.restore()
