"""Crisp 2x HiDPI Lucide/Figma-style vector icons for the left Tool Palette (all ToolType tools).

Unifies Draw, Fill, Bone, Special, Layer, Camera, 3D, and Workspace tool buttons onto one
consistent stroke weight and theme-aware Dark/Light palette with subtle sky-blue accents.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

from src.core.model.types import ToolType

_TOOL_ICON_CACHE: dict[tuple[ToolType, bool], QIcon] = {}


def clear_modern_tool_icon_cache() -> None:
    _TOOL_ICON_CACHE.clear()


def _bone_shape(p: QPainter, cx: float, cy: float, length: float = 11.5, angle_deg: float = -40.0) -> None:
    p.save()
    p.translate(cx, cy)
    p.rotate(angle_deg)
    h = length * 0.5
    bp = QPainterPath()
    bp.moveTo(-h, -1.5)
    bp.lineTo(h, -1.5)
    bp.lineTo(h + 2.2, 0.0)
    bp.lineTo(h, 1.5)
    bp.lineTo(-h, 1.5)
    bp.closeSubpath()
    p.drawPath(bp)
    p.drawEllipse(QPointF(-h, 0.0), 2.1, 2.1)
    p.restore()


def _draw_mini_cube(p: QPainter, cx: float, cy: float, r: float = 5.6) -> None:
    dx, dy = r * 0.92, r * 0.48
    p.drawPolygon(QPolygonF([
        QPointF(cx, cy - r), QPointF(cx + dx, cy - r + dy),
        QPointF(cx + dx, cy + r - dy), QPointF(cx, cy + r),
        QPointF(cx - dx, cy + r - dy), QPointF(cx - dx, cy - r + dy),
    ]))
    p.drawLine(QPointF(cx - dx, cy - r + dy), QPointF(cx, cy))
    p.drawLine(QPointF(cx + dx, cy - r + dy), QPointF(cx, cy))
    p.drawLine(QPointF(cx, cy), QPointF(cx, cy + r))


def _draw_mini_camera(p: QPainter, x: float, y: float, w: float = 8.4, h: float = 6.2) -> None:
    p.drawRect(QRectF(x, y, w, h))
    p.drawPolygon(QPolygonF([
        QPointF(x + w, y + h * 0.30), QPointF(x + w + 3.4, y + 0.4),
        QPointF(x + w + 3.4, y + h - 0.4), QPointF(x + w, y + h * 0.70),
    ]))


def make_modern_tool_icon(tool: ToolType) -> QIcon:
    """Return a cohesive 2x HiDPI Lucide/Figma-style icon for any ToolType."""
    from src.ui.theme import is_light_mode
    light = is_light_mode()
    key = (tool, light)
    cached = _TOOL_ICON_CACHE.get(key)
    if cached is not None:
        return cached

    dpr = 2.0
    size = 22
    px = int(round(size * dpr))
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    pm.setDevicePixelRatio(dpr)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.scale(size / 20.0, size / 20.0)

    fg = QColor("#1E293B" if light else "#E2E8F0")
    muted = QColor("#64748B" if light else "#94A3B8")
    accent = QColor("#2563EB" if light else "#38BDF8")
    afill = QColor(accent.red(), accent.green(), accent.blue(), 60)

    pen = QPen(fg, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    apen = QPen(accent, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    mpen = QPen(muted, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)

    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    # ===================== DRAW =====================
    if tool == ToolType.SELECT:
        p.setPen(QPen(fg, 1.4, Qt.PenStyle.DashLine))
        p.drawRect(QRectF(3.0, 3.0, 12.0, 12.0))
        p.setPen(pen)
        p.setBrush(QBrush(accent))
        p.drawEllipse(QPointF(15.0, 15.0), 2.1, 2.1)
        p.setBrush(QBrush(fg))
        p.drawPolygon(QPolygonF([
            QPointF(7.2, 6.2), QPointF(7.2, 15.2), QPointF(9.6, 12.8),
            QPointF(11.6, 16.0), QPointF(13.0, 15.2), QPointF(11.0, 12.0), QPointF(14.0, 11.6),
        ]))
    elif tool == ToolType.TRANSFORM_POINTS:
        p.setPen(mpen)
        p.drawLine(QPointF(10.0, 2.8), QPointF(10.0, 17.2))
        p.drawLine(QPointF(2.8, 10.0), QPointF(17.2, 10.0))
        p.setPen(pen)
        for pt in (
            (QPointF(7.6, 5.2), QPointF(10.0, 2.6), QPointF(12.4, 5.2)),
            (QPointF(7.6, 14.8), QPointF(10.0, 17.4), QPointF(12.4, 14.8)),
            (QPointF(5.2, 7.6), QPointF(2.6, 10.0), QPointF(5.2, 12.4)),
            (QPointF(14.8, 7.6), QPointF(17.4, 10.0), QPointF(14.8, 12.4)),
        ):
            p.drawPolyline(QPolygonF(pt))
        p.setBrush(QBrush(accent))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(10.0, 10.0), 2.0, 2.0)
    elif tool == ToolType.PEN:
        # Fountain pen nib + anchor dot
        nib = QPainterPath()
        nib.moveTo(10.0, 2.6)
        nib.lineTo(15.6, 10.6)
        nib.lineTo(12.4, 16.4)
        nib.lineTo(7.6, 16.4)
        nib.lineTo(4.4, 10.6)
        nib.closeSubpath()
        p.setBrush(QBrush(afill))
        p.drawPath(nib)
        p.drawLine(QPointF(10.0, 2.6), QPointF(10.0, 9.8))
        p.setBrush(QBrush(accent))
        p.drawEllipse(QPointF(10.0, 10.4), 1.5, 1.5)
    elif tool == ToolType.CURVATURE:
        cp = QPainterPath(QPointF(3.0, 14.5))
        cp.cubicTo(6.2, 4.0, 13.8, 4.0, 17.0, 14.5)
        p.setPen(apen)
        p.drawPath(cp)
        p.setPen(mpen)
        p.drawLine(QPointF(4.4, 6.2), QPointF(15.6, 6.2))
        p.setPen(pen)
        p.setBrush(QBrush(fg))
        p.drawRect(QRectF(8.6, 4.8, 2.8, 2.8))
        p.drawEllipse(QPointF(4.4, 6.2), 1.5, 1.5)
        p.drawEllipse(QPointF(15.6, 6.2), 1.5, 1.5)
    elif tool == ToolType.BRUSH:
        # Angled studio paintbrush
        p.drawLine(QPointF(16.6, 3.4), QPointF(9.4, 10.6))
        p.drawLine(QPointF(14.8, 2.2), QPointF(7.8, 9.2))
        p.drawLine(QPointF(16.6, 3.4), QPointF(14.8, 2.2))
        tip = QPainterPath(QPointF(9.4, 10.6))
        tip.quadTo(9.8, 15.8, 3.4, 16.6)
        tip.quadTo(4.2, 10.4, 7.8, 9.2)
        tip.closeSubpath()
        p.setBrush(QBrush(afill))
        p.setPen(apen)
        p.drawPath(tip)
    elif tool == ToolType.DRAW_SHAPE:
        p.drawRect(QRectF(3.0, 4.0, 9.2, 9.2))
        p.setBrush(QBrush(afill))
        p.setPen(apen)
        p.drawEllipse(QPointF(12.8, 12.6), 4.4, 4.4)
    elif tool == ToolType.RECTANGLE:
        p.setBrush(QBrush(afill))
        p.drawRect(QRectF(3.0, 4.6, 14.0, 10.8))
    elif tool == ToolType.ELLIPSE:
        p.setBrush(QBrush(afill))
        p.drawEllipse(QRectF(3.0, 4.6, 14.0, 10.8))
    elif tool == ToolType.SHAPE_BUILDER:
        p.setBrush(QBrush(afill))
        p.drawRect(QRectF(3.0, 4.0, 8.8, 8.8))
        p.drawEllipse(QPointF(12.2, 12.2), 4.6, 4.6)
        p.setPen(apen)
        p.drawLine(QPointF(14.6, 3.2), QPointF(14.6, 7.4))
        p.drawLine(QPointF(12.5, 5.3), QPointF(16.7, 5.3))
    elif tool == ToolType.BLOB_BRUSH:
        p.setBrush(QBrush(afill))
        p.setPen(apen)
        p.drawEllipse(QPointF(8.0, 12.0), 4.4, 3.6)
        p.drawEllipse(QPointF(12.4, 8.6), 3.6, 3.6)
        p.drawEllipse(QPointF(13.8, 12.6), 3.0, 2.8)
    elif tool == ToolType.SCATTER_BRUSH:
        cp = QPainterPath(QPointF(3.2, 15.8))
        cp.quadTo(9.8, 11.4, 16.4, 4.4)
        p.setPen(QPen(muted, 1.3, Qt.PenStyle.DashLine))
        p.drawPath(cp)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(accent))
        for sx, sy, sr in ((5.4, 13.8, 1.7), (10.2, 9.8, 1.5), (14.4, 6.2, 1.7), (7.6, 7.8, 1.2), (14.0, 13.4, 1.3)):
            p.drawEllipse(QPointF(sx, sy), sr, sr)
    elif tool == ToolType.ERASER:
        p.save()
        p.translate(10.0, 10.0)
        p.rotate(-38)
        p.drawRect(QRectF(-6.2, -3.6, 12.4, 7.2))
        p.setBrush(QBrush(afill))
        p.setPen(apen)
        p.drawRect(QRectF(-6.2, -3.6, 5.6, 7.2))
        p.restore()
        p.drawLine(QPointF(4.0, 16.8), QPointF(16.0, 16.8))
    elif tool == ToolType.POINT_REDUCTION:
        p.drawPolyline(QPolygonF([QPointF(3.0, 13.6), QPointF(10.0, 6.8), QPointF(17.0, 11.0)]))
        p.setBrush(QBrush(fg))
        p.drawEllipse(QPointF(3.0, 13.6), 1.6, 1.6)
        p.drawEllipse(QPointF(17.0, 11.0), 1.6, 1.6)
        p.setPen(apen)
        p.drawLine(QPointF(8.2, 5.0), QPointF(11.8, 8.6))
        p.drawLine(QPointF(11.8, 5.0), QPointF(8.2, 8.6))
    elif tool == ToolType.DELETE_EDGE:
        p.drawLine(QPointF(3.0, 15.0), QPointF(7.8, 11.4))
        p.drawLine(QPointF(12.2, 8.6), QPointF(17.0, 5.0))
        p.setPen(apen)
        p.drawLine(QPointF(7.6, 7.6), QPointF(12.4, 12.4))
        p.drawLine(QPointF(12.4, 7.6), QPointF(7.6, 12.4))
    elif tool == ToolType.MAGNET:
        p.setPen(QPen(fg, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        mp = QPainterPath(QPointF(5.6, 4.6))
        mp.lineTo(5.6, 10.6)
        mp.cubicTo(5.6, 15.8, 14.4, 15.8, 14.4, 10.6)
        mp.lineTo(14.4, 4.6)
        p.drawPath(mp)
        p.setPen(apen)
        p.drawLine(QPointF(4.4, 6.6), QPointF(6.8, 6.6))
        p.drawLine(QPointF(13.2, 6.6), QPointF(15.6, 6.6))
    elif tool == ToolType.PERSPECTIVE_POINTS:
        p.setBrush(QBrush(afill))
        p.drawPolygon(QPolygonF([QPointF(5.2, 4.0), QPointF(15.8, 6.2), QPointF(17.0, 15.8), QPointF(3.0, 14.2)]))
    elif tool == ToolType.SHEAR_POINTS:
        p.setBrush(QBrush(afill))
        p.drawPolygon(QPolygonF([QPointF(7.2, 4.2), QPointF(17.0, 4.2), QPointF(12.8, 15.8), QPointF(3.0, 15.8)]))
    elif tool == ToolType.BEND_POINTS:
        bp = QPainterPath(QPointF(3.4, 14.2))
        bp.quadTo(10.0, 3.0, 16.6, 14.2)
        bp.lineTo(13.8, 16.2)
        bp.quadTo(10.0, 8.8, 6.2, 16.2)
        bp.closeSubpath()
        p.setBrush(QBrush(afill))
        p.drawPath(bp)
    elif tool == ToolType.NOISE:
        p.setPen(apen)
        p.drawPolyline(QPolygonF([
            QPointF(2.4, 10.8), QPointF(5.4, 5.2), QPointF(8.4, 14.8),
            QPointF(11.6, 4.4), QPointF(14.6, 14.0), QPointF(17.6, 8.8),
        ]))
    elif tool == ToolType.TEXT:
        p.setPen(QPen(accent, 1.2))
        p.setBrush(QBrush(afill))
        p.drawRect(QRectF(2.2, 2.2, 15.6, 15.6))
        p.setPen(QPen(fg, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(5.2, 5.8), QPointF(14.8, 5.8))
        p.drawLine(QPointF(10.0, 5.8), QPointF(10.0, 14.6))
        p.setPen(apen)
        p.drawLine(QPointF(7.6, 14.6), QPointF(12.4, 14.6))

    # ===================== FILL =====================
    elif tool == ToolType.SELECT_SHAPE:
        p.setBrush(QBrush(afill))
        p.drawRect(QRectF(3.0, 4.0, 10.6, 9.6))
        p.setBrush(QBrush(fg))
        p.drawPolygon(QPolygonF([QPointF(10.4, 9.6), QPointF(10.4, 17.0), QPointF(12.8, 14.8), QPointF(16.0, 14.8)]))
    elif tool == ToolType.CREATE_SHAPE:
        p.setPen(QPen(muted, 1.3, Qt.PenStyle.DashLine))
        p.drawRect(QRectF(3.0, 5.2, 10.8, 10.8))
        p.setPen(apen)
        p.drawLine(QPointF(14.6, 3.0), QPointF(14.6, 8.6))
        p.drawLine(QPointF(11.8, 5.8), QPointF(17.4, 5.8))
    elif tool == ToolType.PAINT_BUCKET:
        p.setBrush(QBrush(afill))
        p.drawPolygon(QPolygonF([QPointF(4.0, 10.2), QPointF(9.8, 4.4), QPointF(14.6, 9.2), QPointF(8.8, 15.0)]))
        p.setBrush(QBrush(accent))
        p.setPen(Qt.PenStyle.NoPen)
        drop = QPainterPath(QPointF(15.6, 11.4))
        drop.quadTo(18.0, 14.6, 15.6, 16.4)
        drop.quadTo(13.2, 14.6, 15.6, 11.4)
        p.drawPath(drop)
    elif tool == ToolType.DELETE_SHAPE:
        p.drawRect(QRectF(3.0, 4.2, 10.8, 10.2))
        p.setPen(apen)
        p.drawLine(QPointF(12.0, 11.4), QPointF(17.0, 16.4))
        p.drawLine(QPointF(17.0, 11.4), QPointF(12.0, 16.4))
    elif tool == ToolType.LINE_WIDTH:
        p.setBrush(QBrush(fg))
        p.drawPolygon(QPolygonF([QPointF(3.0, 10.6), QPointF(17.0, 6.2), QPointF(17.0, 13.8), QPointF(3.0, 11.8)]))
    elif tool == ToolType.HIDE_EDGE:
        p.setPen(QPen(fg, 1.6, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(3.0, 14.2), QPointF(17.0, 5.8))
        p.setPen(apen)
        p.drawLine(QPointF(7.8, 7.8), QPointF(12.2, 12.2))
        p.drawLine(QPointF(12.2, 7.8), QPointF(7.8, 12.2))
    elif tool == ToolType.STROKE_EXPOSURE:
        p.setPen(mpen)
        p.drawLine(QPointF(3.0, 10.0), QPointF(17.0, 10.0))
        p.setPen(QPen(accent, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(3.0, 10.0), QPointF(11.4, 10.0))
        p.setBrush(QBrush(fg))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(11.4, 10.0), 2.3, 2.3)
    elif tool == ToolType.CURVE_PROFILE:
        cp = QPainterPath(QPointF(3.0, 13.8))
        cp.cubicTo(6.5, 4.4, 13.5, 4.4, 17.0, 13.8)
        p.setPen(apen)
        p.drawPath(cp)
        p.setPen(mpen)
        p.drawLine(QPointF(3.0, 14.2), QPointF(17.0, 14.2))
    elif tool == ToolType.COLOR_POINTS:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(accent))
        p.drawEllipse(QPointF(6.2, 9.6), 2.8, 2.8)
        p.setBrush(QBrush(fg))
        p.drawEllipse(QPointF(13.2, 12.6), 2.6, 2.6)
        p.setBrush(QBrush(muted))
        p.drawEllipse(QPointF(12.6, 5.8), 2.2, 2.2)
    elif tool == ToolType.GRADIENT:
        from PySide6.QtGui import QLinearGradient
        lg = QLinearGradient(3.2, 3.2, 16.8, 16.8)
        lg.setColorAt(0.0, fg)
        lg.setColorAt(0.55, accent)
        lg.setColorAt(1.0, QColor(accent.red(), accent.green(), accent.blue(), 40))
        p.setBrush(QBrush(lg))
        p.drawRect(QRectF(3.2, 3.2, 13.6, 13.6))
        p.setPen(QPen(fg, 1.2))
        p.drawLine(QPointF(5.5, 14.5), QPointF(14.5, 5.5))
    elif tool == ToolType.EYEDROPPER:
        p.drawLine(QPointF(5.4, 14.6), QPointF(12.4, 7.6))
        p.drawLine(QPointF(10.8, 5.8), QPointF(14.2, 9.2))
        p.setBrush(QBrush(afill))
        p.setPen(apen)
        p.drawEllipse(QPointF(14.2, 5.8), 2.4, 2.4)
        p.drawLine(QPointF(3.2, 16.8), QPointF(5.6, 14.4))

    # ===================== BONE =====================
    elif tool == ToolType.SELECT_BONE:
        p.setBrush(QBrush(afill))
        _bone_shape(p, 8.6, 9.4, length=10.5, angle_deg=-42.0)
        p.setBrush(QBrush(fg))
        p.drawPolygon(QPolygonF([QPointF(12.0, 9.8), QPointF(12.0, 17.2), QPointF(14.2, 15.0), QPointF(17.2, 15.0)]))
    elif tool == ToolType.ADD_BONE:
        p.setBrush(QBrush(afill))
        _bone_shape(p, 8.8, 10.6, length=10.0, angle_deg=-42.0)
        p.setPen(apen)
        p.drawLine(QPointF(14.8, 3.0), QPointF(14.8, 8.2))
        p.drawLine(QPointF(12.2, 5.6), QPointF(17.4, 5.6))
    elif tool == ToolType.POSE_BONE:
        p.setBrush(QBrush(afill))
        _bone_shape(p, 10.0, 11.4, length=10.2, angle_deg=-40.0)
        p.setPen(apen)
        p.drawArc(QRectF(2.8, 2.6, 11.8, 11.8), 35 * 16, 130 * 16)
    elif tool == ToolType.IK_POSE:
        p.drawLine(QPointF(3.8, 15.6), QPointF(8.6, 8.2))
        p.drawLine(QPointF(8.6, 8.2), QPointF(15.2, 5.2))
        p.setBrush(QBrush(fg))
        p.drawEllipse(QPointF(3.8, 15.6), 1.8, 1.8)
        p.drawEllipse(QPointF(8.6, 8.2), 1.8, 1.8)
        p.setBrush(QBrush(accent))
        p.setPen(apen)
        p.drawEllipse(QPointF(15.4, 5.2), 2.1, 2.1)
    elif tool == ToolType.REPARENT_BONE:
        p.setBrush(QBrush(afill))
        _bone_shape(p, 6.2, 6.2, length=6.2, angle_deg=0.0)
        _bone_shape(p, 13.0, 14.0, length=6.2, angle_deg=0.0)
        p.setPen(apen)
        p.drawPolyline(QPolygonF([QPointF(6.2, 9.0), QPointF(6.2, 14.0), QPointF(9.2, 14.0)]))
    elif tool == ToolType.BONE_STRENGTH:
        p.setPen(QPen(accent, 1.3, Qt.PenStyle.DashLine))
        p.setBrush(QBrush(afill))
        p.drawEllipse(QPointF(10.0, 10.0), 6.8, 6.8)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        _bone_shape(p, 10.0, 10.0, length=8.8, angle_deg=-40.0)
    elif tool == ToolType.SKETCH_BONES:
        cp = QPainterPath(QPointF(3.0, 15.6))
        cp.cubicTo(7.4, 15.6, 12.6, 10.8, 16.6, 4.4)
        p.setPen(apen)
        p.drawPath(cp)
        p.setPen(pen)
        for bx, by in ((3.8, 15.4), (9.8, 12.0), (15.6, 5.8)):
            p.setBrush(QBrush(fg))
            p.drawEllipse(QPointF(bx, by), 1.6, 1.6)
    elif tool == ToolType.OFFSET_BONE:
        p.setPen(mpen)
        _bone_shape(p, 6.4, 12.0, length=7.0, angle_deg=-35.0)
        p.setPen(pen)
        p.setBrush(QBrush(afill))
        _bone_shape(p, 13.0, 7.6, length=7.0, angle_deg=-35.0)
        p.setPen(apen)
        p.drawLine(QPointF(6.8, 6.4), QPointF(10.0, 6.4))
    elif tool == ToolType.BIND_POINTS:
        p.setBrush(QBrush(afill))
        _bone_shape(p, 8.6, 11.4, length=9.0, angle_deg=-40.0)
        p.setPen(apen)
        p.drawEllipse(QPointF(14.8, 5.2), 2.1, 2.1)
        p.drawLine(QPointF(12.2, 8.6), QPointF(13.8, 6.8))
    elif tool == ToolType.FORCE:
        p.setPen(apen)
        p.drawLine(QPointF(3.0, 7.0), QPointF(13.6, 7.0))
        p.drawArc(QRectF(11.6, 3.6, 4.2, 3.4), -90 * 16, 200 * 16)
        p.setPen(pen)
        p.drawLine(QPointF(2.6, 10.6), QPointF(16.8, 10.6))
        p.drawPolyline(QPolygonF([QPointF(14.4, 8.4), QPointF(16.8, 10.6), QPointF(14.4, 12.8)]))
        p.setPen(mpen)
        p.drawLine(QPointF(4.4, 14.0), QPointF(12.8, 14.0))

    # ===================== SPECIAL =====================
    elif tool == ToolType.CROP_IMAGE:
        p.drawPolyline(QPolygonF([QPointF(6.2, 2.8), QPointF(6.2, 13.8), QPointF(17.2, 13.8)]))
        p.setPen(apen)
        p.drawPolyline(QPolygonF([QPointF(2.8, 6.2), QPointF(13.8, 6.2), QPointF(13.8, 17.2)]))
    elif tool == ToolType.MAGIC_WAND:
        p.drawLine(QPointF(3.6, 16.4), QPointF(13.4, 6.6))
        p.setPen(apen)
        p.drawLine(QPointF(11.4, 8.6), QPointF(13.4, 6.6))
        for sx, sy in ((15.4, 3.6), (17.0, 8.4), (10.6, 3.4)):
            p.drawLine(QPointF(sx, sy - 1.2), QPointF(sx, sy + 1.2))
            p.drawLine(QPointF(sx - 1.2, sy), QPointF(sx + 1.2, sy))
    elif tool == ToolType.IMAGE_MASK:
        p.drawRect(QRectF(2.8, 3.8, 14.4, 12.4))
        p.setBrush(QBrush(afill))
        p.setPen(apen)
        p.drawEllipse(QPointF(10.0, 10.0), 3.6, 3.6)
    elif tool == ToolType.PUPPET_WARP:
        p.setPen(mpen)
        p.drawPolygon(QPolygonF([QPointF(3.0, 16.0), QPointF(10.0, 16.6), QPointF(16.8, 14.0), QPointF(10.8, 9.8), QPointF(4.4, 9.2)]))
        p.drawLine(QPointF(10.0, 16.6), QPointF(10.8, 9.8))
        p.setPen(pen)
        p.drawLine(QPointF(10.8, 9.8), QPointF(14.8, 5.2))
        p.setBrush(QBrush(accent))
        p.setPen(apen)
        p.drawEllipse(QPointF(15.2, 4.6), 2.1, 2.1)
    elif tool == ToolType.PARTICLE_TOOL:
        p.setPen(mpen)
        p.drawRect(QRectF(3.2, 3.2, 13.6, 13.6))
        p.setPen(Qt.PenStyle.NoPen)
        for px_i, py_i, pr, col in (
            (7.0, 7.2, 1.8, accent), (12.8, 6.8, 1.4, fg),
            (10.2, 10.8, 1.9, accent), (6.6, 13.4, 1.3, fg), (13.4, 13.2, 1.5, muted),
        ):
            p.setBrush(QBrush(col))
            p.drawEllipse(QPointF(px_i, py_i), pr, pr)
    elif tool == ToolType.AUDIO_VISUALIZER:
        p.setPen(apen)
        for x, h in ((4.0, 4.0), (7.0, 9.0), (10.0, 13.0), (13.0, 8.0), (16.0, 5.0)):
            p.drawLine(QPointF(x, 10.0 - h * 0.5), QPointF(x, 10.0 + h * 0.5))
    elif tool == ToolType.LIGHT:
        p.setBrush(QBrush(afill))
        p.drawEllipse(QPointF(10.0, 8.6), 4.2, 4.2)
        p.drawLine(QPointF(7.8, 14.0), QPointF(12.2, 14.0))
        p.drawLine(QPointF(8.4, 16.2), QPointF(11.6, 16.2))
        p.setPen(apen)
        for a_deg in (-90, -140, -40, 180, 0):
            rad = math.radians(a_deg)
            p.drawLine(QPointF(10.0 + math.cos(rad) * 6.0, 8.6 + math.sin(rad) * 6.0),
                       QPointF(10.0 + math.cos(rad) * 7.6, 8.6 + math.sin(rad) * 7.6))
    elif tool == ToolType.WIND_FIELD:
        p.setPen(apen)
        p.drawLine(QPointF(2.8, 6.8), QPointF(13.2, 6.8))
        p.drawArc(QRectF(11.4, 3.6, 4.0, 3.2), -90 * 16, 200 * 16)
        p.setPen(pen)
        p.drawLine(QPointF(2.6, 10.6), QPointF(16.6, 10.6))
        p.drawPolyline(QPolygonF([QPointF(14.2, 8.6), QPointF(16.8, 10.6), QPointF(14.2, 12.6)]))
        p.setPen(mpen)
        p.drawLine(QPointF(4.4, 14.2), QPointF(12.6, 14.2))
        p.drawArc(QRectF(11.0, 14.2, 3.6, 3.0), -130 * 16, 200 * 16)

    # ===================== LAYER =====================
    elif tool == ToolType.TRANSFORM:
        p.drawRect(QRectF(4.0, 4.0, 12.0, 12.0))
        p.setBrush(QBrush(accent))
        p.setPen(QPen(fg, 1.0))
        for hx, hy in ((4.0, 4.0), (16.0, 4.0), (4.0, 16.0), (16.0, 16.0)):
            p.drawRect(QRectF(hx - 1.6, hy - 1.6, 3.2, 3.2))
    elif tool == ToolType.SET_ORIGIN:
        p.drawEllipse(QPointF(10.0, 10.0), 4.6, 4.6)
        p.setPen(apen)
        p.drawLine(QPointF(10.0, 2.4), QPointF(10.0, 17.6))
        p.drawLine(QPointF(2.4, 10.0), QPointF(17.6, 10.0))
    elif tool == ToolType.ROTATE_LAYER_XY:
        p.setBrush(QBrush(afill))
        p.drawPolygon(QPolygonF([QPointF(5.0, 4.0), QPointF(14.4, 6.2), QPointF(14.4, 15.8), QPointF(5.0, 13.6)]))
        p.setPen(apen)
        p.drawArc(QRectF(2.4, 11.4, 15.2, 6.0), 190 * 16, 160 * 16)
    elif tool == ToolType.SHEAR_LAYER:
        p.setBrush(QBrush(afill))
        p.drawPolygon(QPolygonF([QPointF(6.8, 4.0), QPointF(16.8, 4.0), QPointF(13.2, 16.0), QPointF(3.2, 16.0)]))
        p.setPen(apen)
        p.drawLine(QPointF(6.6, 2.2), QPointF(13.4, 2.2))
    elif tool == ToolType.FOLLOW_PATH:
        cp = QPainterPath(QPointF(3.0, 14.8))
        cp.cubicTo(7.4, 4.0, 12.6, 15.8, 17.0, 5.2)
        p.setPen(apen)
        p.drawPath(cp)
        p.setBrush(QBrush(fg))
        p.setPen(pen)
        p.drawPolygon(QPolygonF([QPointF(14.8, 3.6), QPointF(17.6, 4.4), QPointF(16.6, 7.2)]))
    elif tool == ToolType.MOTION_PATH:
        cp = QPainterPath(QPointF(3.0, 15.2))
        cp.quadTo(10.0, 2.8, 17.0, 12.8)
        p.setPen(apen)
        p.drawPath(cp)
        p.setBrush(QBrush(fg))
        p.drawEllipse(QPointF(3.0, 15.2), 1.9, 1.9)
        p.drawEllipse(QPointF(17.0, 12.8), 1.9, 1.9)
        p.setBrush(QBrush(accent))
        p.drawEllipse(QPointF(10.0, 8.8), 1.7, 1.7)
    elif tool == ToolType.MOTION_ADD_POINT:
        cp = QPainterPath(QPointF(2.8, 15.6))
        cp.quadTo(9.4, 4.2, 16.6, 13.0)
        p.setPen(apen)
        p.drawPath(cp)
        p.setBrush(QBrush(fg))
        p.drawEllipse(QPointF(9.6, 9.6), 2.1, 2.1)
        p.setPen(pen)
        p.drawLine(QPointF(15.0, 3.0), QPointF(15.0, 7.4))
        p.drawLine(QPointF(12.8, 5.2), QPointF(17.2, 5.2))
    elif tool == ToolType.MOTION_SPACING:
        cp = QPainterPath(QPointF(2.6, 13.6))
        cp.quadTo(9.6, 2.2, 17.4, 11.4)
        p.setPen(apen)
        p.drawPath(cp)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(fg))
        for t in (0.12, 0.25, 0.44, 0.72, 0.94):
            pt = cp.pointAtPercent(t)
            p.drawEllipse(pt, 1.3, 1.3)
        p.setPen(pen)
        p.drawLine(QPointF(6.0, 16.8), QPointF(14.0, 16.8))

    # ===================== CAMERA =====================
    elif tool == ToolType.CAMERA:
        _draw_mini_camera(p, 3.4, 6.2)
        p.setPen(apen)
        p.drawLine(QPointF(4.4, 15.8), QPointF(15.6, 15.8))
        p.drawPolyline(QPolygonF([QPointF(6.6, 13.8), QPointF(4.4, 15.8), QPointF(6.6, 17.8)]))
        p.drawPolyline(QPolygonF([QPointF(13.4, 13.8), QPointF(15.6, 15.8), QPointF(13.4, 17.8)]))
    elif tool == ToolType.ZOOM_CAMERA:
        _draw_mini_camera(p, 3.2, 6.4)
        p.setPen(apen)
        p.drawLine(QPointF(16.2, 11.2), QPointF(16.2, 16.2))
        p.drawLine(QPointF(13.7, 13.7), QPointF(18.7, 13.7))
    elif tool == ToolType.ROLL_CAMERA:
        _draw_mini_camera(p, 4.2, 7.2, 7.6, 5.4)
        p.setPen(apen)
        p.drawArc(QRectF(2.2, 2.2, 15.6, 15.6), 30 * 16, 220 * 16)
    elif tool == ToolType.PANTILT_CAMERA:
        _draw_mini_camera(p, 3.2, 6.6)
        p.setPen(apen)
        p.drawLine(QPointF(16.4, 3.6), QPointF(16.4, 16.4))
        p.drawPolyline(QPolygonF([QPointF(14.6, 5.6), QPointF(16.4, 3.6), QPointF(18.2, 5.6)]))
        p.drawPolyline(QPolygonF([QPointF(14.6, 14.4), QPointF(16.4, 16.4), QPointF(18.2, 14.4)]))
    elif tool == ToolType.ORBIT_CAMERA:
        _draw_mini_camera(p, 4.6, 7.2, 7.2, 5.2)
        p.setPen(apen)
        p.drawArc(QRectF(2.0, 11.2, 16.0, 6.4), 190 * 16, 160 * 16)
        p.drawArc(QRectF(2.0, 2.8, 16.0, 6.4), 15 * 16, 150 * 16)
    elif tool == ToolType.DOLLY_CAMERA:
        _draw_mini_camera(p, 3.2, 5.2, 8.0, 5.8)
        p.setPen(apen)
        p.drawLine(QPointF(3.8, 15.4), QPointF(16.2, 15.4))
        p.drawPolyline(QPolygonF([QPointF(6.2, 13.4), QPointF(3.8, 15.4), QPointF(6.2, 17.4)]))
        p.drawPolyline(QPolygonF([QPointF(13.8, 13.4), QPointF(16.2, 15.4), QPointF(13.8, 17.4)]))
    elif tool == ToolType.FOCUS_CAMERA:
        p.setPen(apen)
        for bx, by, sx, sy in ((3, 3, 1, 1), (17, 3, -1, 1), (3, 17, 1, -1), (17, 17, -1, -1)):
            p.drawPolyline(QPolygonF([QPointF(bx + 3.2 * sx, by), QPointF(bx, by), QPointF(bx, by + 3.2 * sy)]))
        p.setPen(pen)
        _draw_mini_camera(p, 5.2, 7.4, 6.2, 4.8)
    elif tool == ToolType.FLY_CAMERA:
        p.setPen(mpen)
        p.drawLine(QPointF(3.0, 17.0), QPointF(7.2, 11.4))
        p.drawLine(QPointF(17.0, 17.0), QPointF(12.8, 11.4))
        p.setPen(apen)
        p.setBrush(QBrush(afill))
        p.drawPolygon(QPolygonF([QPointF(10.0, 2.8), QPointF(14.8, 11.4), QPointF(10.0, 9.4), QPointF(5.2, 11.4)]))

    # ===================== 3D =====================
    elif tool == ToolType.SCENE3D_SELECT:
        p.setBrush(QBrush(afill))
        _draw_mini_cube(p, 9.2, 9.2, 5.6)
        p.setBrush(QBrush(fg))
        p.drawPolygon(QPolygonF([QPointF(12.0, 9.8), QPointF(12.0, 17.4), QPointF(14.2, 15.2), QPointF(17.4, 15.2)]))
    elif tool == ToolType.SCENE3D_ADD_MESH:
        p.setBrush(QBrush(afill))
        _draw_mini_cube(p, 8.8, 9.6, 5.4)
        p.setPen(apen)
        p.drawLine(QPointF(15.2, 12.2), QPointF(15.2, 17.6))
        p.drawLine(QPointF(12.5, 14.9), QPointF(17.9, 14.9))
    elif tool == ToolType.SCENE3D_EXTRUDE:
        p.setPen(mpen)
        p.drawPolygon(QPolygonF([QPointF(3.4, 13.4), QPointF(10.0, 10.6), QPointF(16.6, 13.4), QPointF(10.0, 16.4)]))
        p.setPen(pen)
        p.setBrush(QBrush(afill))
        p.drawPolygon(QPolygonF([QPointF(3.4, 6.8), QPointF(10.0, 4.0), QPointF(16.6, 6.8), QPointF(10.0, 9.8)]))
        p.setPen(apen)
        p.drawLine(QPointF(10.0, 12.2), QPointF(10.0, 5.6))
        p.drawPolyline(QPolygonF([QPointF(7.8, 7.6), QPointF(10.0, 5.4), QPointF(12.2, 7.6)]))
    elif tool == ToolType.SCENE3D_ROTATE:
        _draw_mini_cube(p, 10.0, 8.6, 4.8)
        p.setPen(apen)
        p.drawArc(QRectF(2.4, 11.4, 15.2, 5.8), 190 * 16, 160 * 16)
    elif tool == ToolType.SCENE3D_ORBIT:
        _draw_mini_cube(p, 10.0, 10.0, 4.4)
        p.setPen(apen)
        p.drawArc(QRectF(2.2, 2.2, 15.6, 15.6), 25 * 16, 285 * 16)

    # ===================== WORKSPACE =====================
    elif tool == ToolType.HAND:
        # Clean palm silhouette
        hp = QPainterPath()
        hp.moveTo(6.2, 15.6)
        hp.lineTo(4.6, 11.4)
        hp.quadTo(3.6, 9.6, 5.2, 9.0)
        hp.lineTo(6.6, 10.8)
        hp.lineTo(6.6, 5.0)
        hp.lineTo(8.2, 5.0)
        hp.lineTo(8.2, 9.2)
        hp.lineTo(8.8, 3.6)
        hp.lineTo(10.6, 3.6)
        hp.lineTo(10.6, 9.2)
        hp.lineTo(11.4, 4.4)
        hp.lineTo(13.0, 4.4)
        hp.lineTo(13.0, 9.8)
        hp.lineTo(14.0, 6.6)
        hp.lineTo(15.4, 7.0)
        hp.lineTo(14.4, 13.0)
        hp.quadTo(13.6, 16.2, 10.4, 16.2)
        hp.closeSubpath()
        p.setBrush(QBrush(afill))
        p.drawPath(hp)
    elif tool == ToolType.ZOOM_WORKSPACE:
        p.drawEllipse(QPointF(8.6, 8.6), 5.0, 5.0)
        p.drawLine(QPointF(12.2, 12.2), QPointF(16.6, 16.6))
        p.setPen(apen)
        p.drawLine(QPointF(8.6, 6.2), QPointF(8.6, 11.0))
        p.drawLine(QPointF(6.2, 8.6), QPointF(11.0, 8.6))
    elif tool == ToolType.ROTATE_WORKSPACE:
        p.drawArc(QRectF(3.2, 3.2, 13.6, 13.6), 45 * 16, 275 * 16)
        p.setPen(apen)
        p.drawPolyline(QPolygonF([QPointF(12.6, 2.6), QPointF(15.6, 5.6), QPointF(12.0, 6.6)]))
    elif tool == ToolType.ORBIT_WORKSPACE:
        p.drawEllipse(QPointF(10.0, 10.0), 6.4, 6.4)
        p.setPen(apen)
        p.drawEllipse(QPointF(10.0, 10.0), 6.4, 2.6)
        p.drawLine(QPointF(10.0, 3.6), QPointF(10.0, 16.4))
    elif tool == ToolType.PANTILT_WORKSPACE:
        p.drawPolygon(QPolygonF([QPointF(3.4, 5.6), QPointF(12.8, 3.8), QPointF(12.8, 16.2), QPointF(3.4, 14.4)]))
        p.setPen(apen)
        p.drawArc(QRectF(10.8, 4.2, 6.4, 11.6), -65 * 16, 130 * 16)
    else:
        p.drawPolygon(QPolygonF([QPointF(10.0, 3.5), QPointF(16.5, 10.0), QPointF(10.0, 16.5), QPointF(3.5, 10.0)]))

    p.end()
    ico = QIcon(pm)
    _TOOL_ICON_CACHE[key] = ico
    return ico
