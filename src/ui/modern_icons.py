"""Crisp 2x HiDPI Lucide/Figma-style vector UI icon library for Studio Dark/Light UI.

Replaces raw ASCII symbols (|◀, ◀, ▶, +), legacy Moho PNGs, and mixed emojis
with uniform geometric stroke icons rendered at 2x device pixel ratio.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)

_CACHE: dict[tuple[str, str, int, bool], QIcon] = {}


def clear_modern_icon_cache() -> None:
    _CACHE.clear()
    try:
        from src.ui.modern_tool_icons import clear_modern_tool_icon_cache
        clear_modern_tool_icon_cache()
    except Exception:
        pass


def _default_stroke(light: bool) -> QColor:
    return QColor("#334155" if light else "#CBD5E1")


def _make_canvas(size: int, dpr: float = 2.0) -> tuple[QPixmap, QPainter]:
    px = max(12, int(round(size * dpr)))
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    pm.setDevicePixelRatio(dpr)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    sc = float(size) / 18.0
    p.scale(sc, sc)
    return pm, p


def make_studio_icon(name: str, color: str | None = None, size: int = 16) -> QIcon:
    """Return a crisp 2x HiDPI monochrome/accented geometric vector icon."""
    from src.ui.theme import is_light_mode
    light = is_light_mode()
    key = (name, color or "", int(size), light)
    cached = _CACHE.get(key)
    if cached is not None:
        return cached

    pm, p = _make_canvas(size)
    fg = QColor(color) if color else _default_stroke(light)
    accent = QColor("#2563EB" if light else "#38BDF8")
    accent_fill = QColor(accent.red(), accent.green(), accent.blue(), 65)
    pen = QPen(fg, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    ap = QPen(accent if not color else fg, 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    if name == "app_logo":
        grad = QLinearGradient(1.0, 1.0, 17.0, 17.0)
        grad.setColorAt(0.0, QColor("#2563EB"))
        grad.setColorAt(1.0, QColor("#06B6D4"))
        p.setPen(QPen(QColor("#60A5FA"), 0.8))
        p.setBrush(QBrush(grad))
        p.drawRect(QRectF(1.2, 1.2, 15.6, 15.6))
        # Stacked keyframe/play emblem
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(255, 255, 255, 95)))
        p.drawPolygon(QPolygonF([QPointF(4.0, 4.6), QPointF(10.8, 9.0), QPointF(4.0, 13.4)]))
        p.setBrush(QBrush(QColor("#FFFFFF")))
        p.drawPolygon(QPolygonF([QPointF(6.8, 4.6), QPointF(14.2, 9.0), QPointF(6.8, 13.4)]))

    # --- Transport / Playback ---
    elif name == "play":
        p.setPen(QPen(fg, 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(fg))
        p.drawPolygon(QPolygonF([QPointF(5.0, 3.2), QPointF(14.5, 9.0), QPointF(5.0, 14.8)]))
    elif name == "play_outline":
        p.drawPolygon(QPolygonF([QPointF(5.0, 3.4), QPointF(14.2, 9.0), QPointF(5.0, 14.6)]))
    elif name == "pause":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(fg))
        p.drawRect(QRectF(4.2, 3.2, 3.4, 11.6))
        p.drawRect(QRectF(10.4, 3.2, 3.4, 11.6))
    elif name == "stop_square":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(fg))
        p.drawRect(QRectF(4.2, 4.2, 9.6, 9.6))
    elif name == "record_dot":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(color or "#EF4444")))
        p.drawEllipse(QPointF(9.0, 9.0), 4.8, 4.8)
    elif name == "skip_start":
        p.drawLine(QPointF(4.0, 4.0), QPointF(4.0, 14.0))
        p.setBrush(QBrush(fg))
        p.drawPolygon(QPolygonF([QPointF(14.0, 4.2), QPointF(6.5, 9.0), QPointF(14.0, 13.8)]))
    elif name == "skip_end":
        p.drawLine(QPointF(14.0, 4.0), QPointF(14.0, 14.0))
        p.setBrush(QBrush(fg))
        p.drawPolygon(QPolygonF([QPointF(4.0, 4.2), QPointF(11.5, 9.0), QPointF(4.0, 13.8)]))
    elif name == "step_back":
        p.setBrush(QBrush(fg))
        p.drawPolygon(QPolygonF([QPointF(12.2, 4.2), QPointF(5.2, 9.0), QPointF(12.2, 13.8)]))
    elif name == "step_fwd":
        p.setBrush(QBrush(fg))
        p.drawPolygon(QPolygonF([QPointF(5.8, 4.2), QPointF(12.8, 9.0), QPointF(5.8, 13.8)]))
    elif name == "loop":
        p.drawLine(QPointF(3.5, 6.2), QPointF(14.0, 6.2))
        p.drawPolyline(QPolygonF([QPointF(11.8, 3.8), QPointF(14.2, 6.2), QPointF(11.8, 8.6)]))
        p.drawLine(QPointF(14.5, 11.8), QPointF(4.0, 11.8))
        p.drawPolyline(QPolygonF([QPointF(6.2, 9.4), QPointF(3.8, 11.8), QPointF(6.2, 14.2)]))

    # --- Navigation / Stage ---
    elif name == "home":
        p.drawPolyline(QPolygonF([QPointF(2.5, 8.8), QPointF(9.0, 3.0), QPointF(15.5, 8.8)]))
        p.drawPolyline(QPolygonF([QPointF(4.6, 8.0), QPointF(4.6, 15.0), QPointF(13.4, 15.0), QPointF(13.4, 8.0)]))
        p.drawPolyline(QPolygonF([QPointF(7.6, 15.0), QPointF(7.6, 10.8), QPointF(10.4, 10.8), QPointF(10.4, 15.0)]))
    elif name == "plus":
        p.drawLine(QPointF(9.0, 3.5), QPointF(9.0, 14.5))
        p.drawLine(QPointF(3.5, 9.0), QPointF(14.5, 9.0))
    elif name == "plus_key":
        p.setBrush(QBrush(QColor(255, 255, 255, 45)))
        p.drawPolygon(QPolygonF([QPointF(7.2, 3.2), QPointF(11.8, 9.0), QPointF(7.2, 14.8), QPointF(2.6, 9.0)]))
        p.drawLine(QPointF(14.0, 3.5), QPointF(14.0, 8.5))
        p.drawLine(QPointF(11.5, 6.0), QPointF(16.5, 6.0))
    elif name == "ratio":
        p.drawRect(QRectF(2.6, 4.0, 12.8, 10.0))
        p.drawPolyline(QPolygonF([QPointF(5.0, 9.0), QPointF(5.0, 6.4), QPointF(7.6, 6.4)]))
        p.drawPolyline(QPolygonF([QPointF(13.0, 9.0), QPointF(13.0, 11.6), QPointF(10.4, 11.6)]))
    elif name == "orbit_3d":
        p.drawPolygon(QPolygonF([
            QPointF(9.0, 2.5), QPointF(15.0, 5.8), QPointF(15.0, 12.2),
            QPointF(9.0, 15.5), QPointF(3.0, 12.2), QPointF(3.0, 5.8),
        ]))
        p.drawLine(QPointF(3.0, 5.8), QPointF(9.0, 9.0))
        p.drawLine(QPointF(15.0, 5.8), QPointF(9.0, 9.0))
        p.drawLine(QPointF(9.0, 9.0), QPointF(9.0, 15.5))
    elif name == "front_2d":
        p.drawRect(QRectF(3.2, 3.2, 11.6, 11.6))
        p.setPen(ap)
        p.drawLine(QPointF(6.2, 9.0), QPointF(11.8, 9.0))
        p.drawLine(QPointF(9.0, 6.2), QPointF(9.0, 11.8))
    elif name == "zoom_in":
        p.drawEllipse(QPointF(8.0, 8.0), 4.8, 4.8)
        p.drawLine(QPointF(11.5, 11.5), QPointF(15.4, 15.4))
        p.drawLine(QPointF(8.0, 5.8), QPointF(8.0, 10.2))
        p.drawLine(QPointF(5.8, 8.0), QPointF(10.2, 8.0))
    elif name == "zoom_out":
        p.drawEllipse(QPointF(8.0, 8.0), 4.8, 4.8)
        p.drawLine(QPointF(11.5, 11.5), QPointF(15.4, 15.4))
        p.drawLine(QPointF(5.8, 8.0), QPointF(10.2, 8.0))
    elif name == "fit":
        p.drawPolyline(QPolygonF([QPointF(2.8, 6.2), QPointF(2.8, 2.8), QPointF(6.2, 2.8)]))
        p.drawPolyline(QPolygonF([QPointF(11.8, 2.8), QPointF(15.2, 2.8), QPointF(15.2, 6.2)]))
        p.drawPolyline(QPolygonF([QPointF(15.2, 11.8), QPointF(15.2, 15.2), QPointF(11.8, 15.2)]))
        p.drawPolyline(QPolygonF([QPointF(6.2, 15.2), QPointF(2.8, 15.2), QPointF(2.8, 11.8)]))
        p.setPen(ap)
        p.drawRect(QRectF(6.2, 6.2, 5.6, 5.6))
    elif name == "refresh":
        p.drawArc(QRectF(3.2, 3.2, 11.6, 11.6), 40 * 16, 285 * 16)
        p.drawPolyline(QPolygonF([QPointF(11.8, 2.8), QPointF(14.6, 5.4), QPointF(11.4, 6.2)]))
    elif name == "ram":
        p.drawRect(QRectF(4.4, 4.4, 9.2, 9.2))
        p.drawRect(QRectF(6.8, 6.8, 4.4, 4.4))
        for k in (6.5, 9.0, 11.5):
            p.drawLine(QPointF(k, 2.0), QPointF(k, 4.4))
            p.drawLine(QPointF(k, 13.6), QPointF(k, 16.0))
            p.drawLine(QPointF(2.0, k), QPointF(4.4, k))
            p.drawLine(QPointF(13.6, k), QPointF(16.0, k))
    elif name == "theme_sun":
        p.drawEllipse(QPointF(9.0, 9.0), 3.3, 3.3)
        for i in range(8):
            a = i * math.pi / 4.0
            p.drawLine(QPointF(9.0 + math.cos(a) * 5.2, 9.0 + math.sin(a) * 5.2),
                       QPointF(9.0 + math.cos(a) * 6.9, 9.0 + math.sin(a) * 6.9))
    elif name == "theme_moon":
        mp = QPainterPath()
        mp.addEllipse(QPointF(9.0, 9.0), 5.6, 5.6)
        cut = QPainterPath()
        cut.addEllipse(QPointF(11.5, 7.0), 4.6, 4.6)
        p.drawPath(mp.subtracted(cut))
    elif name == "stage_arrow":
        p.drawLine(QPointF(3.2, 9.0), QPointF(14.5, 9.0))
        p.drawPolyline(QPolygonF([QPointF(10.0, 4.6), QPointF(14.6, 9.0), QPointF(10.0, 13.4)]))

    # --- Timeline & Keyframes ---
    elif name == "graphs":
        p.drawLine(QPointF(2.6, 14.8), QPointF(15.4, 14.8))
        p.drawLine(QPointF(2.6, 3.0), QPointF(2.6, 14.8))
        cp = QPainterPath()
        cp.moveTo(4.0, 13.0)
        cp.cubicTo(8.0, 13.0, 9.5, 4.2, 14.8, 4.2)
        p.setPen(QPen(accent if not color else fg, 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(cp)
        p.setBrush(QBrush(fg))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(4.0, 13.0), 1.9, 1.9)
        p.drawEllipse(QPointF(14.8, 4.2), 1.9, 1.9)
    elif name == "beats":
        p.drawLine(QPointF(6.8, 13.0), QPointF(6.8, 4.6))
        p.drawLine(QPointF(13.8, 11.6), QPointF(13.8, 3.2))
        p.drawLine(QPointF(6.8, 4.6), QPointF(13.8, 3.2))
        p.setBrush(QBrush(fg))
        p.drawEllipse(QPointF(5.0, 13.2), 2.1, 1.7)
        p.drawEllipse(QPointF(12.0, 11.8), 2.1, 1.7)
    elif name == "clip_trim":
        p.drawPolyline(QPolygonF([QPointF(6.0, 3.2), QPointF(3.2, 3.2), QPointF(3.2, 14.8), QPointF(6.0, 14.8)]))
        p.drawPolyline(QPolygonF([QPointF(12.0, 3.2), QPointF(14.8, 3.2), QPointF(14.8, 14.8), QPointF(12.0, 14.8)]))
        p.setPen(ap)
        p.drawLine(QPointF(9.0, 2.5), QPointF(9.0, 15.5))
    elif name == "fx_sparkles":
        star = QPainterPath()
        star.moveTo(9.0, 2.4)
        star.quadTo(9.4, 8.6, 15.6, 9.0)
        star.quadTo(9.4, 9.4, 9.0, 15.6)
        star.quadTo(8.6, 9.4, 2.4, 9.0)
        star.quadTo(8.6, 8.6, 9.0, 2.4)
        p.setBrush(QBrush(accent_fill))
        p.setPen(QPen(fg, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPath(star)
        p.setBrush(QBrush(accent if not color else fg))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(14.2, 3.8), 1.3, 1.3)
    elif name == "camera_preset":
        p.drawRect(QRectF(2.4, 5.2, 9.4, 7.6))
        p.drawPolygon(QPolygonF([QPointF(11.8, 7.4), QPointF(15.6, 5.2), QPointF(15.6, 12.8), QPointF(11.8, 10.6)]))
    elif name == "zero":
        p.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        p.drawText(QRectF(1.0, 0.5, 8.0, 17.0), Qt.AlignmentFlag.AlignCenter, "0")
        p.drawLine(QPointF(9.8, 6.2), QPointF(15.6, 6.2))
        p.drawPolyline(QPolygonF([QPointF(13.4, 4.0), QPointF(15.6, 6.2), QPointF(13.4, 8.4)]))
        p.drawLine(QPointF(15.6, 11.8), QPointF(9.8, 11.8))
        p.drawPolyline(QPolygonF([QPointF(12.0, 9.6), QPointF(9.8, 11.8), QPointF(12.0, 14.0)]))
    elif name == "channels":
        p.drawLine(QPointF(4.2, 6.2), QPointF(13.8, 6.2))
        p.drawLine(QPointF(4.2, 11.8), QPointF(13.8, 11.8))
        p.setBrush(QBrush(accent))
        p.drawPolygon(QPolygonF([QPointF(6.2, 3.8), QPointF(8.6, 6.2), QPointF(6.2, 8.6), QPointF(3.8, 6.2)]))
        p.setBrush(QBrush(fg))
        p.drawPolygon(QPolygonF([QPointF(11.8, 9.4), QPointF(14.2, 11.8), QPointF(11.8, 14.2), QPointF(9.4, 11.8)]))
    elif name == "sequencer":
        p.setBrush(QBrush(accent_fill))
        p.drawRect(QRectF(2.4, 3.8, 8.4, 4.0))
        p.drawRect(QRectF(6.8, 10.2, 8.8, 4.0))
    elif name == "relative":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(accent))
        for y in (5.6, 12.4):
            for x in (4.2, 9.0, 13.8):
                p.drawEllipse(QPointF(x, y), 1.8, 1.8)
    elif name == "autofreeze":
        p.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        p.drawText(QRectF(8.0, 1.0, 9.0, 9.0), Qt.AlignmentFlag.AlignCenter, "A")
        p.drawEllipse(QPointF(5.0, 12.2), 2.4, 2.4)
        p.drawLine(QPointF(7.4, 12.2), QPointF(15.2, 12.2))
        p.drawLine(QPointF(13.2, 12.2), QPointF(13.2, 15.0))
    elif name == "freeze":
        p.drawEllipse(QPointF(5.0, 9.0), 2.9, 2.9)
        p.drawLine(QPointF(7.9, 9.0), QPointF(15.6, 9.0))
        p.drawLine(QPointF(13.4, 9.0), QPointF(13.4, 12.8))
    elif name == "reset":
        p.drawArc(QRectF(3.2, 3.2, 11.6, 11.6), 45 * 16, 275 * 16)
        p.drawPolyline(QPolygonF([QPointF(6.0, 2.4), QPointF(3.4, 5.2), QPointF(6.6, 6.0)]))
    elif name == "kf_details":
        p.drawRect(QRectF(2.8, 3.4, 12.4, 11.2))
        p.drawLine(QPointF(5.8, 7.0), QPointF(12.2, 7.0))
        p.drawLine(QPointF(5.8, 10.8), QPointF(10.0, 10.8))
    elif name == "push_left":
        p.setBrush(QBrush(fg))
        p.drawEllipse(QPointF(4.0, 9.0), 2.1, 2.1)
        p.setPen(ap)
        p.drawLine(QPointF(15.6, 9.0), QPointF(8.0, 9.0))
        p.drawPolyline(QPolygonF([QPointF(10.6, 6.2), QPointF(7.8, 9.0), QPointF(10.6, 11.8)]))
    elif name == "push_right":
        p.setBrush(QBrush(fg))
        p.drawEllipse(QPointF(14.0, 9.0), 2.1, 2.1)
        p.setPen(ap)
        p.drawLine(QPointF(2.4, 9.0), QPointF(10.0, 9.0))
        p.drawPolyline(QPolygonF([QPointF(7.4, 6.2), QPointF(10.2, 9.0), QPointF(7.4, 11.8)]))
    elif name == "marker":
        p.drawPolygon(QPolygonF([QPointF(4.8, 2.6), QPointF(12.8, 2.6), QPointF(12.8, 14.4), QPointF(8.8, 11.2), QPointF(4.8, 14.4)]))
        p.setPen(ap)
        p.drawLine(QPointF(14.6, 10.5), QPointF(14.6, 15.5))
        p.drawLine(QPointF(12.1, 13.0), QPointF(17.1, 13.0))
    elif name == "consolidate":
        p.drawLine(QPointF(3.0, 5.2), QPointF(10.5, 5.2))
        p.drawLine(QPointF(3.0, 9.0), QPointF(10.5, 9.0))
        p.drawLine(QPointF(3.0, 12.8), QPointF(10.5, 12.8))
        p.setBrush(QBrush(accent))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF([QPointF(13.6, 6.2), QPointF(16.4, 9.0), QPointF(13.6, 11.8), QPointF(10.8, 9.0)]))
    elif name == "layers":
        p.drawPolygon(QPolygonF([QPointF(9.0, 2.8), QPointF(15.6, 6.2), QPointF(9.0, 9.6), QPointF(2.4, 6.2)]))
        p.drawPolyline(QPolygonF([QPointF(2.4, 9.5), QPointF(9.0, 12.9), QPointF(15.6, 9.5)]))
        p.drawPolyline(QPolygonF([QPointF(2.4, 12.5), QPointF(9.0, 15.9), QPointF(15.6, 12.5)]))
    elif name == "display":
        p.drawRect(QRectF(2.6, 3.6, 12.8, 9.2))
        p.drawLine(QPointF(6.5, 15.2), QPointF(11.5, 15.2))
        p.drawLine(QPointF(9.0, 12.8), QPointF(9.0, 15.2))

    # --- General Actions / Panels / Dialogs ---
    elif name == "save":
        p.drawPolygon(QPolygonF([QPointF(3.0, 3.0), QPointF(12.2, 3.0), QPointF(15.0, 5.8), QPointF(15.0, 15.0), QPointF(3.0, 15.0)]))
        p.drawRect(QRectF(5.5, 9.4, 7.0, 5.6))
        p.drawRect(QRectF(6.0, 3.0, 5.2, 3.8))
    elif name in ("folder_open", "folder"):
        p.drawPolygon(QPolygonF([QPointF(2.4, 4.0), QPointF(7.4, 4.0), QPointF(9.0, 5.8), QPointF(15.6, 5.8), QPointF(15.6, 14.2), QPointF(2.4, 14.2)]))
    elif name == "folder_plus":
        p.drawPolygon(QPolygonF([QPointF(2.4, 4.0), QPointF(7.4, 4.0), QPointF(9.0, 5.8), QPointF(15.6, 5.8), QPointF(15.6, 14.2), QPointF(2.4, 14.2)]))
        p.setPen(ap)
        p.drawLine(QPointF(9.0, 7.8), QPointF(9.0, 12.2))
        p.drawLine(QPointF(6.8, 10.0), QPointF(11.2, 10.0))
    elif name == "copy":
        p.drawRect(QRectF(6.2, 2.8, 8.8, 9.6))
        p.drawPolyline(QPolygonF([QPointF(6.2, 5.4), QPointF(3.0, 5.4), QPointF(3.0, 15.2), QPointF(11.8, 15.2), QPointF(11.8, 12.4)]))
    elif name == "paste":
        p.drawRect(QRectF(3.6, 4.6, 10.8, 11.2))
        p.drawRect(QRectF(6.2, 2.4, 5.6, 3.2))
        p.setPen(ap)
        p.drawLine(QPointF(6.5, 10.0), QPointF(11.5, 10.0))
        p.drawLine(QPointF(6.5, 12.8), QPointF(10.0, 12.8))
    elif name == "trash":
        p.drawLine(QPointF(3.0, 5.2), QPointF(15.0, 5.2))
        p.drawPolyline(QPolygonF([QPointF(6.5, 5.2), QPointF(6.5, 3.0), QPointF(11.5, 3.0), QPointF(11.5, 5.2)]))
        p.drawPolyline(QPolygonF([QPointF(4.6, 5.2), QPointF(5.2, 15.0), QPointF(12.8, 15.0), QPointF(13.4, 5.2)]))
        p.drawLine(QPointF(7.6, 8.0), QPointF(7.6, 12.4))
        p.drawLine(QPointF(10.4, 8.0), QPointF(10.4, 12.4))
    elif name == "arrow_up":
        p.drawLine(QPointF(9.0, 14.5), QPointF(9.0, 3.8))
        p.drawPolyline(QPolygonF([QPointF(4.8, 7.8), QPointF(9.0, 3.6), QPointF(13.2, 7.8)]))
    elif name == "arrow_down":
        p.drawLine(QPointF(9.0, 3.5), QPointF(9.0, 14.2))
        p.drawPolyline(QPolygonF([QPointF(4.8, 10.2), QPointF(9.0, 14.4), QPointF(13.2, 10.2)]))
    elif name == "undo":
        cp = QPainterPath(QPointF(3.8, 7.4))
        cp.lineTo(11.2, 7.4)
        cp.cubicTo(15.0, 7.4, 15.0, 13.8, 11.2, 13.8)
        cp.lineTo(6.0, 13.8)
        p.drawPath(cp)
        p.drawPolyline(QPolygonF([QPointF(6.8, 4.4), QPointF(3.6, 7.4), QPointF(6.8, 10.4)]))
    elif name == "redo":
        cp = QPainterPath(QPointF(14.2, 7.4))
        cp.lineTo(6.8, 7.4)
        cp.cubicTo(3.0, 7.4, 3.0, 13.8, 6.8, 13.8)
        cp.lineTo(12.0, 13.8)
        p.drawPath(cp)
        p.drawPolyline(QPolygonF([QPointF(11.2, 4.4), QPointF(14.4, 7.4), QPointF(11.2, 10.4)]))
    elif name == "more_h":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(fg))
        for cx in (4.0, 9.0, 14.0):
            p.drawEllipse(QPointF(cx, 9.0), 1.45, 1.45)
    elif name == "check":
        p.drawPolyline(QPolygonF([QPointF(3.4, 9.6), QPointF(7.2, 13.4), QPointF(14.8, 5.2)]))
    elif name == "close":
        p.drawLine(QPointF(4.4, 4.4), QPointF(13.6, 13.6))
        p.drawLine(QPointF(13.6, 4.4), QPointF(4.4, 13.6))
    elif name == "star":
        pts = []
        for i in range(10):
            a = -math.pi / 2.0 + i * math.pi / 5.0
            r = 6.6 if i % 2 == 0 else 2.8
            pts.append(QPointF(9.0 + math.cos(a) * r, 9.3 + math.sin(a) * r))
        p.drawPolygon(QPolygonF(pts))
    elif name == "sliders":
        for y, kx in ((5.0, 6.5), (9.0, 11.8), (13.0, 7.8)):
            p.drawLine(QPointF(2.8, y), QPointF(15.2, y))
            p.setBrush(QBrush(accent if y == 9.0 else fg))
            p.drawRect(QRectF(kx - 1.5, y - 1.8, 3.0, 3.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
    elif name == "search":
        p.drawEllipse(QPointF(8.0, 8.0), 4.6, 4.6)
        p.drawLine(QPointF(11.4, 11.4), QPointF(15.2, 15.2))
    elif name == "terminal":
        p.drawRect(QRectF(2.4, 3.4, 13.2, 11.2))
        p.setPen(ap)
        p.drawPolyline(QPolygonF([QPointF(5.2, 6.8), QPointF(7.8, 9.2), QPointF(5.2, 11.6)]))
        p.setPen(pen)
        p.drawLine(QPointF(9.2, 11.6), QPointF(12.8, 11.6))
    elif name == "activity":
        p.setPen(ap)
        p.drawPolyline(QPolygonF([
            QPointF(2.2, 9.5), QPointF(5.4, 9.5), QPointF(7.4, 4.2),
            QPointF(10.6, 14.0), QPointF(12.6, 9.5), QPointF(15.8, 9.5),
        ]))
    elif name == "target":
        p.drawEllipse(QPointF(9.0, 9.0), 5.6, 5.6)
        p.setPen(ap)
        p.drawEllipse(QPointF(9.0, 9.0), 2.4, 2.4)
        p.drawLine(QPointF(9.0, 1.8), QPointF(9.0, 4.0))
        p.drawLine(QPointF(9.0, 14.0), QPointF(9.0, 16.2))
        p.drawLine(QPointF(1.8, 9.0), QPointF(4.0, 9.0))
        p.drawLine(QPointF(14.0, 9.0), QPointF(16.2, 9.0))
    elif name == "box":
        p.drawPolygon(QPolygonF([QPointF(9.0, 2.8), QPointF(15.0, 6.0), QPointF(15.0, 12.2), QPointF(9.0, 15.2), QPointF(3.0, 12.2), QPointF(3.0, 6.0)]))
        p.drawLine(QPointF(3.0, 6.0), QPointF(9.0, 9.2))
        p.drawLine(QPointF(15.0, 6.0), QPointF(9.0, 9.2))
        p.drawLine(QPointF(9.0, 9.2), QPointF(9.0, 15.2))
    elif name == "pin_point":
        p.drawEllipse(QPointF(9.0, 9.0), 2.6, 2.6)
        p.setPen(ap)
        p.drawLine(QPointF(2.4, 9.0), QPointF(6.4, 9.0))
        p.drawLine(QPointF(11.6, 9.0), QPointF(15.6, 9.0))
        p.drawLine(QPointF(9.0, 2.4), QPointF(9.0, 6.4))
        p.drawLine(QPointF(9.0, 11.6), QPointF(9.0, 15.6))
    elif name == "bind":
        p.drawEllipse(QRectF(2.6, 5.6, 6.8, 6.8))
        p.setPen(ap)
        p.drawEllipse(QRectF(8.6, 5.6, 6.8, 6.8))
    elif name == "mirror":
        p.setPen(ap)
        p.drawLine(QPointF(9.0, 2.4), QPointF(9.0, 15.6))
        p.setPen(pen)
        p.drawPolygon(QPolygonF([QPointF(2.6, 5.2), QPointF(6.8, 9.0), QPointF(2.6, 12.8)]))
        p.setBrush(QBrush(accent_fill))
        p.drawPolygon(QPolygonF([QPointF(15.4, 5.2), QPointF(11.2, 9.0), QPointF(15.4, 12.8)]))
    elif name == "bolt":
        p.setBrush(QBrush(accent_fill))
        p.drawPolygon(QPolygonF([
            QPointF(10.2, 2.2), QPointF(4.0, 10.0), QPointF(8.8, 10.0),
            QPointF(7.8, 15.8), QPointF(14.0, 8.0), QPointF(9.2, 8.0),
        ]))
    elif name == "bandage":
        p.save()
        p.translate(9.0, 9.0)
        p.rotate(-45)
        p.drawRect(QRectF(-6.2, -3.0, 12.4, 6.0))
        p.setPen(ap)
        p.drawRect(QRectF(-2.2, -3.0, 4.4, 6.0))
        p.restore()
    elif name == "mesh_skin":
        p.drawRect(QRectF(3.0, 3.0, 12.0, 12.0))
        p.drawLine(QPointF(3.0, 9.0), QPointF(15.0, 9.0))
        p.drawLine(QPointF(9.0, 3.0), QPointF(9.0, 15.0))
        p.setPen(ap)
        p.drawLine(QPointF(3.0, 3.0), QPointF(15.0, 15.0))
    elif name == "paw":
        p.setBrush(QBrush(fg))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(9.0, 11.4), 3.4, 2.8)
        for tx, ty in ((4.8, 7.6), (7.6, 5.2), (10.4, 5.2), (13.2, 7.6)):
            p.drawEllipse(QPointF(tx, ty), 1.45, 1.85)
    elif name == "file_new":
        p.drawPolygon(QPolygonF([QPointF(4.2, 2.6), QPointF(10.8, 2.6), QPointF(13.8, 5.6), QPointF(13.8, 15.4), QPointF(4.2, 15.4)]))
        p.drawPolyline(QPolygonF([QPointF(10.6, 2.6), QPointF(10.6, 5.8), QPointF(13.8, 5.8)]))
        p.setPen(ap)
        p.drawLine(QPointF(9.0, 8.2), QPointF(9.0, 12.8))
        p.drawLine(QPointF(6.7, 10.5), QPointF(11.3, 10.5))
    elif name == "file_ref":
        p.drawRect(QRectF(6.2, 2.8, 8.6, 12.4))
        p.setPen(ap)
        p.drawLine(QPointF(2.2, 9.0), QPointF(9.8, 9.0))
        p.drawPolyline(QPolygonF([QPointF(7.2, 6.4), QPointF(9.8, 9.0), QPointF(7.2, 11.6)]))
    elif name == "file_import":
        p.drawPolygon(QPolygonF([QPointF(3.0, 2.8), QPointF(10.0, 2.8), QPointF(12.2, 5.0), QPointF(12.2, 15.0), QPointF(3.0, 15.0)]))
        p.setPen(ap)
        p.drawLine(QPointF(14.0, 6.8), QPointF(14.0, 14.0))
        p.drawPolyline(QPolygonF([QPointF(11.4, 11.4), QPointF(14.0, 14.0), QPointF(16.4, 11.4)]))
    elif name == "file_export":
        p.drawPolygon(QPolygonF([QPointF(3.0, 2.8), QPointF(10.0, 2.8), QPointF(12.2, 5.0), QPointF(12.2, 15.0), QPointF(3.0, 15.0)]))
        p.setPen(ap)
        p.drawLine(QPointF(14.0, 14.0), QPointF(14.0, 6.8))
        p.drawPolyline(QPolygonF([QPointF(11.4, 9.4), QPointF(14.0, 6.8), QPointF(16.4, 9.4)]))
    elif name == "bone":
        p.save()
        p.translate(9.0, 9.0)
        p.rotate(-35)
        bp = QPainterPath()
        bp.moveTo(-3.4, -1.7)
        bp.lineTo(3.4, -1.7)
        bp.cubicTo(4.4, -1.7, 4.7, -3.9, 6.0, -3.9)
        bp.cubicTo(7.4, -3.9, 7.8, -1.2, 6.5, 0.0)
        bp.cubicTo(7.8, 1.2, 7.4, 3.9, 6.0, 3.9)
        bp.cubicTo(4.7, 3.9, 4.4, 1.7, 3.4, 1.7)
        bp.lineTo(-3.4, 1.7)
        bp.cubicTo(-4.4, 1.7, -4.7, 3.9, -6.0, 3.9)
        bp.cubicTo(-7.4, 3.9, -7.8, 1.2, -6.5, 0.0)
        bp.cubicTo(-7.8, -1.2, -7.4, -3.9, -6.0, -3.9)
        bp.cubicTo(-4.7, -3.9, -4.4, -1.7, -3.4, -1.7)
        bp.closeSubpath()
        p.drawPath(bp)
        p.restore()
    elif name == "align_left":
        p.drawLine(QPointF(3.0, 2.8), QPointF(3.0, 15.2))
        p.setBrush(QBrush(accent_fill))
        p.drawRect(QRectF(5.6, 4.8, 9.4, 3.4))
        p.drawRect(QRectF(5.6, 10.0, 6.2, 3.4))
    elif name == "peak":
        p.drawPolyline(QPolygonF([QPointF(3.0, 13.8), QPointF(9.0, 4.2), QPointF(15.0, 13.8)]))
        p.setBrush(QBrush(accent))
        p.drawRect(QRectF(7.6, 2.8, 2.8, 2.8))
    elif name == "smooth_curve":
        cp = QPainterPath(QPointF(2.8, 13.8))
        cp.quadTo(9.0, 0.8, 15.2, 13.8)
        p.drawPath(cp)
        p.setBrush(QBrush(accent))
        p.drawEllipse(QPointF(9.0, 7.2), 1.8, 1.8)
    elif name == "shapes_stack":
        p.drawRect(QRectF(2.8, 3.4, 8.2, 8.2))
        p.setBrush(QBrush(accent_fill))
        p.setPen(ap)
        p.drawEllipse(QPointF(11.4, 11.4), 4.0, 4.0)
    elif name == "motion_diamond":
        p.setPen(ap)
        p.drawLine(QPointF(2.4, 6.0), QPointF(6.2, 6.0))
        p.drawLine(QPointF(3.4, 9.0), QPointF(6.8, 9.0))
        p.drawLine(QPointF(2.4, 12.0), QPointF(6.2, 12.0))
        p.setPen(pen)
        p.setBrush(QBrush(accent_fill))
        p.drawPolygon(QPolygonF([QPointF(11.8, 3.6), QPointF(15.8, 9.0), QPointF(11.8, 14.4), QPointF(7.8, 9.0)]))
    elif name == "color_tag":
        p.drawPolygon(QPolygonF([
            QPointF(3.2, 3.2), QPointF(9.2, 3.2), QPointF(15.0, 9.0),
            QPointF(9.0, 15.0), QPointF(3.2, 9.2),
        ]))
        p.setBrush(QBrush(accent))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(6.8, 6.8), 1.5, 1.5)
    elif name == "printer":
        p.drawRect(QRectF(2.8, 7.0, 12.4, 6.0))
        p.drawRect(QRectF(5.2, 3.0, 7.6, 4.0))
        p.setBrush(QBrush(accent_fill))
        p.drawRect(QRectF(5.2, 10.6, 7.6, 4.6))
    elif name == "file_pdf":
        p.drawPolygon(QPolygonF([QPointF(4.0, 2.6), QPointF(11.0, 2.6), QPointF(14.0, 5.6), QPointF(14.0, 15.4), QPointF(4.0, 15.4)]))
        p.setPen(ap)
        p.drawLine(QPointF(6.6, 9.0), QPointF(11.4, 9.0))
        p.drawLine(QPointF(6.6, 12.0), QPointF(10.0, 12.0))
    elif name == "image_file":
        p.drawRect(QRectF(2.6, 3.6, 12.8, 10.8))
        p.drawPolyline(QPolygonF([QPointF(3.6, 13.0), QPointF(7.2, 9.2), QPointF(10.0, 12.0), QPointF(12.2, 9.8), QPointF(14.8, 13.0)]))
        p.setBrush(QBrush(accent))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(6.4, 6.6), 1.3, 1.3)
    elif name == "volume":
        p.drawPolygon(QPolygonF([QPointF(2.8, 7.2), QPointF(5.8, 7.2), QPointF(9.2, 4.2), QPointF(9.2, 13.8), QPointF(5.8, 10.8), QPointF(2.8, 10.8)]))
        p.setPen(ap)
        p.drawArc(QRectF(9.0, 6.0, 3.8, 6.0), -60 * 16, 120 * 16)
        p.drawArc(QRectF(10.2, 4.2, 5.2, 9.6), -60 * 16, 120 * 16)
    elif name == "mic":
        p.drawRoundedRect(QRectF(6.8, 2.8, 4.4, 7.2), 2.2, 2.2)
        p.drawArc(QRectF(4.8, 5.2, 8.4, 6.6), 180 * 16, 180 * 16)
        p.drawLine(QPointF(9.0, 11.8), QPointF(9.0, 14.8))
        p.drawLine(QPointF(6.4, 14.8), QPointF(11.6, 14.8))
    elif name == "globe":
        p.drawEllipse(QPointF(9.0, 9.0), 6.2, 6.2)
        p.setPen(ap)
        p.drawEllipse(QPointF(9.0, 9.0), 2.8, 6.2)
        p.drawLine(QPointF(2.8, 9.0), QPointF(15.2, 9.0))
    elif name == "scissors":
        p.drawEllipse(QPointF(5.2, 5.6), 2.1, 2.1)
        p.drawEllipse(QPointF(5.2, 12.4), 2.1, 2.1)
        p.drawLine(QPointF(7.0, 6.8), QPointF(14.8, 13.6))
        p.drawLine(QPointF(7.0, 11.2), QPointF(14.8, 4.4))
    elif name == "fog_cloud":
        cp = QPainterPath()
        cp.moveTo(4.2, 11.4)
        cp.cubicTo(2.4, 11.4, 2.4, 7.6, 5.2, 7.4)
        cp.cubicTo(5.8, 4.4, 10.6, 4.0, 11.8, 7.0)
        cp.cubicTo(14.8, 6.6, 15.8, 11.4, 13.0, 11.4)
        cp.closeSubpath()
        p.drawPath(cp)
        p.setPen(ap)
        p.drawLine(QPointF(4.0, 14.0), QPointF(10.8, 14.0))
        p.drawLine(QPointF(7.6, 16.0), QPointF(14.2, 16.0))
    elif name == "rgb_filter":
        p.drawEllipse(QPointF(9.0, 6.2), 3.4, 3.4)
        p.drawEllipse(QPointF(6.4, 11.2), 3.4, 3.4)
        p.setPen(ap)
        p.drawEllipse(QPointF(11.6, 11.2), 3.4, 3.4)
    elif name == "flip_h":
        p.setPen(ap)
        p.drawLine(QPointF(9.0, 2.6), QPointF(9.0, 15.4))
        p.setPen(pen)
        p.drawPolygon(QPolygonF([QPointF(6.6, 4.8), QPointF(2.8, 13.2), QPointF(6.6, 13.2)]))
        p.setBrush(QBrush(accent_fill))
        p.drawPolygon(QPolygonF([QPointF(11.4, 4.8), QPointF(15.2, 13.2), QPointF(11.4, 13.2)]))
    elif name == "flip_v":
        p.setPen(ap)
        p.drawLine(QPointF(2.6, 9.0), QPointF(15.4, 9.0))
        p.setPen(pen)
        p.drawPolygon(QPolygonF([QPointF(4.8, 6.6), QPointF(13.2, 6.6), QPointF(13.2, 2.8)]))
        p.setBrush(QBrush(accent_fill))
        p.drawPolygon(QPolygonF([QPointF(4.8, 11.4), QPointF(13.2, 11.4), QPointF(13.2, 15.2)]))
    elif name == "split_parts":
        p.drawRect(QRectF(2.8, 2.8, 5.2, 5.2))
        p.drawRect(QRectF(10.0, 2.8, 5.2, 5.2))
        p.setBrush(QBrush(accent_fill))
        p.setPen(ap)
        p.drawRect(QRectF(6.4, 10.0, 5.2, 5.2))
    elif name == "eye":
        ep = QPainterPath()
        ep.moveTo(2.0, 9.0)
        ep.quadTo(9.0, 3.0, 16.0, 9.0)
        ep.quadTo(9.0, 15.0, 2.0, 9.0)
        ep.closeSubpath()
        p.drawPath(ep)
        p.setBrush(QBrush(fg))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(9.0, 9.0), 2.1, 2.1)
    elif name == "lock":
        p.drawArc(QRectF(5.8, 3.0, 6.4, 6.2), 0, 180 * 16)
        p.drawRect(QRectF(4.2, 7.8, 9.6, 7.0))
    elif name == "grid":
        p.drawRect(QRectF(2.8, 2.8, 12.4, 12.4))
        p.setPen(ap)
        for c in (7.0, 11.0):
            p.drawLine(QPointF(c, 2.8), QPointF(c, 15.2))
            p.drawLine(QPointF(2.8, c), QPointF(15.2, c))
    else:
        # Clean neutral fallback diamond so no icon is ever invisible
        p.drawPolygon(QPolygonF([QPointF(9.0, 3.5), QPointF(14.5, 9.0), QPointF(9.0, 14.5), QPointF(3.5, 9.0)]))

    p.end()
    ico = QIcon(pm)
    _CACHE[key] = ico
    return ico
