"""Shared modern Studio-grade sharp-corner transform bounding box component.

Used by both Layer Transform (Transform/Rotate/Shear Layer) and Transform Points
so visual styling, geometry padding, and handle hit-testing live in one place.
Keeps crisp sharp square/rectangular handles (zero rounded corners) for maximum precision.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen


class MohoTransformBox:
    """Reusable modern sharp-corner Studio transform frame with stem-linked rotate button & pivot crosshair."""

    COLOR_BORDER = QColor("#2563EB")
    COLOR_HALO = QColor(255, 255, 255, 195)
    COLOR_DARK_RIM = QColor(15, 23, 42, 110)
    COLOR_ACCENT = QColor("#0EA5E9")
    COLOR_FILL = QColor("#FFFFFF")
    COLOR_SHADOW = QColor(15, 23, 42, 85)
    COLOR_ICON = QColor("#0F172A")

    MIN_SPAN = 10.0
    OUTER_MARGIN = 14.0
    ROT_BAND_PAD = 8.0
    HANDLE_RADIUS = 5.0
    PILL_LEN = 18.0
    PILL_THICK = 5.5
    CENTER_RADIUS = 5.5
    ROT_BTN_OFFSET = 28.0
    ROT_BTN_RADIUS = 11.5

    @classmethod
    def _effective_scale(cls, raw_box: QRectF, inv_zoom: float) -> float:
        """Scale handle sizes smoothly with zoom-out and small object bounds so handles never swallow the object."""
        zoom = 1.0 / max(1e-4, inv_zoom)
        zoom_k = max(0.32, min(1.0, zoom ** 0.55)) if zoom < 1.0 else 1.0
        scr_min = min(raw_box.width(), raw_box.height()) * zoom
        fit_k = max(0.28, min(1.0, scr_min / 95.0))
        return inv_zoom * min(zoom_k, fit_k)

    @classmethod
    def compute_rects(
        cls, raw_box: QRectF, inv_zoom: float
    ) -> tuple[QRectF, QRectF, dict[str, QPointF]]:
        """Build padded display box, outer rotation band, and 8 handle positions from raw bounds."""
        eff_s = cls._effective_scale(raw_box, inv_zoom)
        min_span = cls.MIN_SPAN * eff_s
        disp_box = QRectF(raw_box)
        if disp_box.width() < min_span:
            cx = raw_box.center().x()
            disp_box.setLeft(cx - min_span * 0.5)
            disp_box.setRight(cx + min_span * 0.5)
        if disp_box.height() < min_span:
            cy = raw_box.center().y()
            disp_box.setTop(cy - min_span * 0.5)
            disp_box.setBottom(cy + min_span * 0.5)
        margin = cls.OUTER_MARGIN * eff_s
        outer_box = disp_box.adjusted(-margin, -margin, margin, margin)
        cx, cy = disp_box.center().x(), disp_box.center().y()
        handles = {
            "TL": disp_box.topLeft(),
            "T": QPointF(cx, disp_box.top()),
            "TR": disp_box.topRight(),
            "R": QPointF(disp_box.right(), cy),
            "BR": disp_box.bottomRight(),
            "B": QPointF(cx, disp_box.bottom()),
            "BL": disp_box.bottomLeft(),
            "L": QPointF(disp_box.left(), cy),
        }
        return disp_box, outer_box, handles

    @classmethod
    def _rot_button_center(cls, disp_box: QRectF, inv_zoom: float) -> QPointF:
        return QPointF(disp_box.center().x(), disp_box.top() - cls.ROT_BTN_OFFSET * inv_zoom)

    @classmethod
    def draw(
        cls,
        painter: QPainter,
        raw_box: QRectF,
        inv_zoom: float,
        *,
        rot_deg: float = 0.0,
        center_pt: QPointF | None = None,
    ) -> None:
        """Compute box rects from raw_box and draw the modern sharp-corner Studio transform frame."""
        eff_s = cls._effective_scale(raw_box, inv_zoom)
        disp_box, outer_box, handles = cls.compute_rects(raw_box, inv_zoom)
        cls.draw_geometry(
            painter,
            disp_box,
            outer_box,
            handles,
            eff_s,
            rot_deg=rot_deg,
            center_pt=center_pt,
        )

    @classmethod
    def draw_origin_crosshair(cls, painter: QPainter, piv: QPointF, inv_zoom: float, arm_px: float = 20.0) -> None:
        """Draw crisp sharp square pivot handle + subtle hairline crosshair."""
        r = cls.CENTER_RADIUS * inv_zoom
        arm = arm_px * 0.55 * inv_zoom
        sh = QPointF(1.0 * inv_zoom, 1.4 * inv_zoom)
        rect = QRectF(piv.x() - r, piv.y() - r, r * 2.0, r * 2.0)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        # Hairline crosshair ticks extending out from pivot square
        ch_halo = QPen(cls.COLOR_HALO, 2.4)
        ch_halo.setCosmetic(True)
        ch_pen = QPen(cls.COLOR_BORDER, 1.1)
        ch_pen.setCosmetic(True)
        for pen in (ch_halo, ch_pen):
            painter.setPen(pen)
            painter.drawLine(QPointF(piv.x() - arm, piv.y()), QPointF(piv.x() + arm, piv.y()))
            painter.drawLine(QPointF(piv.x(), piv.y() - arm), QPointF(piv.x(), piv.y() + arm))

        # Crisp square shadow + white square with accent outline & tiny center dot
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(cls.COLOR_SHADOW))
        painter.drawRect(rect.translated(sh))

        ring_pen = QPen(cls.COLOR_BORDER, 1.7)
        ring_pen.setCosmetic(True)
        painter.setPen(ring_pen)
        painter.setBrush(QBrush(cls.COLOR_FILL))
        painter.drawRect(rect)

        dot_r = max(1.2 * inv_zoom, r * 0.30)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(cls.COLOR_BORDER))
        painter.drawRect(QRectF(piv.x() - dot_r, piv.y() - dot_r, dot_r * 2.0, dot_r * 2.0))
        painter.restore()

    @classmethod
    def _draw_rotate_button(cls, painter: QPainter, center: QPointF, stem_top: QPointF, inv_zoom: float) -> None:
        r = cls.ROT_BTN_RADIUS * inv_zoom
        sh = QPointF(0.8 * inv_zoom, 1.8 * inv_zoom)
        rect = QRectF(center.x() - r, center.y() - r, r * 2.0, r * 2.0)

        # Anchor stem linking top-center edge to rotate handle
        stem_halo = QPen(cls.COLOR_HALO, 2.6)
        stem_halo.setCosmetic(True)
        stem_pen = QPen(cls.COLOR_BORDER, 1.2)
        stem_pen.setCosmetic(True)
        for pen in (stem_halo, stem_pen):
            painter.setPen(pen)
            painter.drawLine(stem_top, QPointF(center.x(), rect.bottom()))

        # Sharp square shadow + crisp white square button with accent rim
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(cls.COLOR_SHADOW))
        painter.drawRect(rect.translated(sh))

        rim_pen = QPen(cls.COLOR_BORDER, 1.4)
        rim_pen.setCosmetic(True)
        painter.setPen(rim_pen)
        painter.setBrush(QBrush(cls.COLOR_FILL))
        painter.drawRect(rect)

        # Dual curved rotate arrows inside button
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        arc_r = r * 0.46
        arc_rect = QRectF(center.x() - arc_r, center.y() - arc_r, arc_r * 2.0, arc_r * 2.0)
        ico_pen = QPen(cls.COLOR_ICON, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin)
        ico_pen.setCosmetic(True)
        painter.setPen(ico_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(arc_rect, 35 * 16, 125 * 16)
        painter.drawArc(arc_rect, 215 * 16, 125 * 16)
        ah = r * 0.22
        p_top = QPointF(center.x() + arc_r * math.cos(math.radians(-35)), center.y() + arc_r * math.sin(math.radians(-35)))
        painter.drawLine(p_top, QPointF(p_top.x() - ah * 0.9, p_top.y() - ah * 0.1))
        painter.drawLine(p_top, QPointF(p_top.x() + ah * 0.1, p_top.y() - ah * 0.95))
        p_bot = QPointF(center.x() + arc_r * math.cos(math.radians(145)), center.y() + arc_r * math.sin(math.radians(145)))
        painter.drawLine(p_bot, QPointF(p_bot.x() + ah * 0.9, p_bot.y() + ah * 0.1))
        painter.drawLine(p_bot, QPointF(p_bot.x() - ah * 0.1, p_bot.y() + ah * 0.95))

    @classmethod
    def draw_geometry(
        cls,
        painter: QPainter,
        disp_box: QRectF,
        outer_box: QRectF,
        handles: dict[str, QPointF],
        inv_zoom: float,
        *,
        rot_deg: float = 0.0,
        center_pt: QPointF | None = None,
    ) -> None:
        """Draw crisp modern sharp-corner selection frame, 8 white/accent handles, pivot crosshair, and rotate button."""
        cx, cy = disp_box.center().x(), disp_box.center().y()
        piv = center_pt if center_pt is not None else QPointF(cx, cy)

        painter.save()
        if abs(rot_deg) > 1e-6:
            painter.translate(cx, cy)
            painter.rotate(rot_deg)
            painter.translate(-cx, -cy)

        # 1. Dual-contrast hairline frame (pops on light sky AND dark night scenes!)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        halo_pen = QPen(cls.COLOR_HALO, 3.0)
        halo_pen.setCosmetic(True)
        painter.setPen(halo_pen)
        painter.drawRect(disp_box)

        border_pen = QPen(cls.COLOR_BORDER, 1.5)
        border_pen.setCosmetic(True)
        painter.setPen(border_pen)
        painter.drawRect(disp_box)

        # 2. 4 Crisp Square Corner Handles + 4 Slim Rectangular Side Bars
        sh = QPointF(0.8 * inv_zoom, 1.3 * inv_zoom)
        r_corner = cls.HANDLE_RADIUS * inv_zoom
        p_len = cls.PILL_LEN * inv_zoom
        p_thk = cls.PILL_THICK * inv_zoom
        rim_pen = QPen(cls.COLOR_BORDER, 1.5)
        rim_pen.setCosmetic(True)

        for name, hpt in handles.items():
            if name in ("TL", "TR", "BR", "BL"):
                rect = QRectF(hpt.x() - r_corner, hpt.y() - r_corner, r_corner * 2.0, r_corner * 2.0)
            else:
                rw, rh = (p_len, p_thk) if name in ("T", "B") else (p_thk, p_len)
                rect = QRectF(hpt.x() - rw * 0.5, hpt.y() - rh * 0.5, rw, rh)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(cls.COLOR_SHADOW))
            painter.drawRect(rect.translated(sh))
            painter.setPen(rim_pen)
            painter.setBrush(QBrush(cls.COLOR_FILL))
            painter.drawRect(rect)

        # 3. Crisp Pivot Crosshair
        cls.draw_origin_crosshair(painter, piv, inv_zoom)

        # 4. Stem-linked Sharp Square Rotate Button above top edge
        rot_c = cls._rot_button_center(disp_box, inv_zoom)
        cls._draw_rotate_button(painter, rot_c, QPointF(cx, disp_box.top()), inv_zoom)

        painter.restore()

    @classmethod
    def hit_test(
        cls,
        stage_x: float,
        stage_y: float,
        raw_box: QRectF,
        inv_zoom: float,
        *,
        center_pt: QPointF | None = None,
        center_hit_name: str = "MOVE",
        inside_hit_name: str | None = "MOVE",
        tol_px: float = 10.0,
    ) -> str | None:
        """Hit-test the floating rotate button, 8 corner/side handles, center pivot, interior, and outer rotation band."""
        eff_s = cls._effective_scale(raw_box, inv_zoom)
        disp_box, outer_box, handles = cls.compute_rects(raw_box, inv_zoom)
        tol = tol_px * eff_s

        # 1. Floating Rotate Button above top edge
        rot_c = cls._rot_button_center(disp_box, eff_s)
        if math.hypot(stage_x - rot_c.x(), stage_y - rot_c.y()) <= (cls.ROT_BTN_RADIUS + 4.0) * eff_s:
            return "ROT"

        # 2. Corner squares & side bars
        for name, hpt in handles.items():
            if name in ("T", "B"):
                if abs(stage_x - hpt.x()) <= (cls.PILL_LEN * 0.5 + 4.0) * eff_s and abs(stage_y - hpt.y()) <= tol:
                    return name
            elif name in ("L", "R"):
                if abs(stage_x - hpt.x()) <= tol and abs(stage_y - hpt.y()) <= (cls.PILL_LEN * 0.5 + 4.0) * eff_s:
                    return name
            elif math.hypot(stage_x - hpt.x(), stage_y - hpt.y()) <= tol:
                return name

        # 3. Center Pivot
        piv = center_pt if center_pt is not None else disp_box.center()
        if math.hypot(stage_x - piv.x(), stage_y - piv.y()) <= tol:
            return center_hit_name

        # 4. Interior move
        qpt = QPointF(stage_x, stage_y)
        if inside_hit_name is not None and disp_box.contains(qpt):
            return inside_hit_name

        # 5. Outer rotation band
        rot_pad = cls.ROT_BAND_PAD * eff_s
        rot_band = outer_box.adjusted(-rot_pad, -rot_pad, rot_pad, rot_pad)
        if not disp_box.contains(qpt) and rot_band.contains(qpt):
            return "ROT"
        return None
