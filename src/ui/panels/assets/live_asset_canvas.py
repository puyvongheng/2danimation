"""Lightweight real-time animated QPainter canvas for Library cards and Motion Inspector Modal."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import QWidget

PREVIEW_BACKGROUNDS: tuple[str, ...] = ("Dark", "3D Grid", "Sky Day", "Sunset", "Night")


def paint_preview_background(p: QPainter, rect: QRectF, mode: str) -> None:
    """Draw one of the 5 studio backgrounds inside a preview canvas."""
    w, h = rect.width(), rect.height()
    if mode == "Sky Day":
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0.0, QColor("#38BDF8"))
        g.setColorAt(0.65, QColor("#BAE6FD"))
        g.setColorAt(1.0, QColor("#DCFCE7"))
        p.fillRect(rect, g)
    elif mode == "Sunset":
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0.0, QColor("#312E81"))
        g.setColorAt(0.45, QColor("#C2410C"))
        g.setColorAt(0.82, QColor("#F59E0B"))
        g.setColorAt(1.0, QColor("#78350F"))
        p.fillRect(rect, g)
    elif mode == "Night":
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0.0, QColor("#020617"))
        g.setColorAt(0.65, QColor("#0F172A"))
        g.setColorAt(1.0, QColor("#1E293B"))
        p.fillRect(rect, g)
        # Subtle twinkling stars
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(226, 232, 240, 175))
        for sx, sy, sr in ((0.14, 0.18, 1.3), (0.31, 0.11, 1.0), (0.58, 0.16, 1.4), (0.76, 0.12, 1.1), (0.88, 0.24, 1.2)):
            p.drawEllipse(QPointF(w * sx, h * sy), sr, sr)
    elif mode == "3D Grid":
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0.0, QColor("#0F131A"))
        g.setColorAt(1.0, QColor("#192231"))
        p.fillRect(rect, g)
        horizon = h * 0.42
        cx = w * 0.5
        for i in range(-8, 9):
            a = max(18, 70 - abs(i) * 5)
            p.setPen(QPen(QColor(148, 163, 184, a), 1.0))
            p.drawLine(QPointF(cx + i * 16.0, horizon), QPointF(cx + i * 68.0, h))
        for r in range(8):
            t = (r / 7.0) ** 1.6
            ry = horizon + t * (h - horizon)
            p.setPen(QPen(QColor(148, 163, 184, int(18 + 52 * t)), 1.0))
            p.drawLine(QPointF(0.0, ry), QPointF(w, ry))
    else:
        # Deep Slate Dark studio radial spotlight (matching mockup)
        rg = QRadialGradient(w * 0.5, h * 0.48, max(w, h) * 0.62)
        rg.setColorAt(0.0, QColor("#1D2533"))
        rg.setColorAt(0.62, QColor("#121720"))
        rg.setColorAt(1.0, QColor("#0B0F15"))
        p.fillRect(rect, rg)


def _draw_shadow(p: QPainter, rx: float, ry: float, y: float = 0.0) -> None:
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 125))
    p.drawEllipse(QPointF(0.0, y), rx, ry)


def _draw_live_banyan(p: QPainter, t: float) -> None:
    sway = math.sin(t * 1.45)
    breath = 1.0 + math.sin(t * 1.2) * 0.028
    _draw_shadow(p, 58.0, 9.0, 4.0)

    # Hanging aerial roots swaying gently
    p.setPen(QPen(QColor("#8A5A32"), 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for rx_top, drift in ((-42.0, -3.5), (-32.0, -2.0), (30.0, 2.5), (42.0, 3.8)):
        tip_x = rx_top + drift + sway * 5.0
        p.drawLine(QPointF(rx_top, -46.0), QPointF(tip_x, 3.0))

    # Thick ancient trunk
    trunk = QPolygonF([
        QPointF(-20.0, 3.0), QPointF(-13.0, -52.0), QPointF(13.0, -52.0), QPointF(20.0, 3.0)
    ])
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#6E4427"))
    p.drawPolygon(trunk)

    # Layered breathing canopy
    p.save()
    p.translate(0.0, -56.0)
    p.scale(breath, 2.0 - breath)
    for ox, oy, rx, ry, col in (
        (-36.0, -6.0, 34.0, 21.0, "#2F853A"),
        (36.0, -6.0, 34.0, 21.0, "#2F853A"),
        (-16.0, -18.0, 34.0, 23.0, "#3CA348"),
        (16.0, -18.0, 34.0, 23.0, "#3CA348"),
        (0.0, -26.0, 30.0, 17.0, "#50BE5A"),
    ):
        p.setBrush(QColor(col))
        p.drawEllipse(QPointF(ox, oy), rx, ry)
    p.restore()


def _draw_live_mango(p: QPainter, t: float) -> None:
    sway = math.sin(t * 1.6) * 2.2
    _draw_shadow(p, 38.0, 7.5, 4.0)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#754B2B"))
    p.drawRect(QRectF(-8.0, -48.0, 16.0, 52.0))

    p.save()
    p.translate(0.0, -52.0)
    p.rotate(sway)
    for ox, oy, rx, ry, col in (
        (-18.0, -8.0, 22.0, 19.0, "#2E8A3A"),
        (18.0, -8.0, 22.0, 19.0, "#2E8A3A"),
        (0.0, -19.0, 25.0, 20.0, "#43B04D"),
        (0.0, -24.0, 16.0, 11.0, "#5FD068"),
    ):
        p.setBrush(QColor(col))
        p.drawEllipse(QPointF(ox, oy), rx, ry)
    # Golden bobbing mangoes
    bob = math.sin(t * 2.4) * 2.0
    p.setBrush(QColor("#FBBF24"))
    for mx, my, ph in ((-14.0, -1.0, 0.0), (4.0, -6.0, 1.5), (17.0, 0.0, 2.8)):
        p.drawEllipse(QPointF(mx, my + math.sin(t * 2.4 + ph) * 1.6 + bob * 0.2), 3.6, 4.6)
    p.restore()


def _draw_live_oak(p: QPainter, t: float) -> None:
    sway = math.sin(t * 1.35) * 1.9
    _draw_shadow(p, 42.0, 8.0, 4.0)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#6B442A"))
    p.drawPolygon(QPolygonF([QPointF(-10, 4), QPointF(-6, -46), QPointF(6, -46), QPointF(10, 4)]))
    p.save()
    p.translate(0.0, -54.0)
    p.rotate(sway)
    for ox, oy, rx, ry, col in (
        (-19, -2, 20, 17, "#2E6F40"),
        (19, -2, 20, 17, "#2E6F40"),
        (0, -18, 22, 19, "#3F8F54"),
        (-13, -15, 16, 14, "#4DA862"),
        (13, -15, 16, 14, "#4DA862"),
        (0, -25, 14, 11, "#62C276"),
    ):
        p.setBrush(QColor(col))
        p.drawEllipse(QPointF(ox, oy), rx, ry)
    p.restore()
    # Drifting fallen leaf
    u = (t * 0.45) % 1.0
    p.setBrush(QColor("#4ADE80"))
    p.drawEllipse(QPointF(-12.0 - u * 18.0 + math.sin(u * 8.0) * 5.0, -42.0 + u * 44.0), 2.8, 1.8)


def _draw_live_sakura(p: QPainter, t: float) -> None:
    sway = math.sin(t * 1.4) * 2.1
    _draw_shadow(p, 44.0, 7.5, 4.0)
    p.setPen(QPen(QColor("#5B4036"), 5.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(0, 3), QPointF(-3, -38))
    p.setPen(QPen(QColor("#5B4036"), 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(-2, -26), QPointF(-18, -48))
    p.drawLine(QPointF(-2, -26), QPointF(16, -48))

    p.save()
    p.translate(0.0, -56.0)
    p.rotate(sway)
    p.setPen(Qt.PenStyle.NoPen)
    for ox, oy, rx, ry, col in (
        (-22, -2, 21, 14, "#F472B6"),
        (22, -2, 21, 14, "#F472B6"),
        (-10, -14, 22, 16, "#FBCFE8"),
        (10, -14, 22, 16, "#FBCFE8"),
        (0, -19, 18, 12, "#FCE7F3"),
    ):
        p.setBrush(QColor(col))
        p.drawEllipse(QPointF(ox, oy), rx, ry)
    p.restore()
    # Swirling sakura petals
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(5):
        u = (t * 0.42 + i * 0.21) % 1.0
        px = -26.0 + i * 13.0 + math.sin(u * 9.0 + i) * 7.0 - u * 10.0
        py = -50.0 + u * 54.0
        col = QColor("#FBCFE8" if i % 2 == 0 else "#F472B6")
        col.setAlpha(int(230 * (1.0 - abs(u - 0.5) * 1.4)))
        p.setBrush(col)
        p.drawEllipse(QPointF(px, py), 2.5, 1.7)


def _draw_live_maple(p: QPainter, t: float) -> None:
    sway = math.sin(t * 1.55) * 2.5
    _draw_shadow(p, 40.0, 7.5, 4.0)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#5C3A21"))
    p.drawRect(QRectF(-7.0, -46.0, 14.0, 50.0))
    p.save()
    p.translate(0.0, -52.0)
    p.rotate(sway)
    for ox, oy, rx, ry, col in (
        (-20, -4, 21, 16, "#DC2626"),
        (20, -4, 21, 16, "#DC2626"),
        (0, -18, 26, 20, "#EA580C"),
        (0, -24, 16, 12, "#F59E0B"),
    ):
        p.setBrush(QColor(col))
        p.drawEllipse(QPointF(ox, oy), rx, ry)
    p.restore()
    for i in range(3):
        u = (t * 0.4 + i * 0.33) % 1.0
        p.setBrush(QColor("#F97316" if i % 2 == 0 else "#EF4444"))
        p.drawEllipse(QPointF(-16 + i * 16 - u * 10, -44 + u * 48), 2.8, 1.9)


def _draw_live_palm(p: QPainter, t: float, *, sugar: bool = False) -> None:
    sway = math.sin(t * 1.6) * 4.5
    _draw_shadow(p, 36.0, 6.5, 4.0)
    # Curved trunk
    p.setPen(QPen(QColor("#785233" if not sugar else "#574337"), 9.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    trunk = QPainterPath()
    trunk.moveTo(0.0, 4.0)
    trunk.quadTo(-10.0 if not sugar else 4.0, -34.0, 2.0, -68.0)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(trunk)
    p.save()
    p.translate(2.0, -68.0)
    p.rotate(sway * 0.65)
    frond_cols = ("#22C55E", "#16A34A", "#15803D") if not sugar else ("#4D7C0F", "#3F6212", "#65A30D")
    angles = (-145, -108, -68, -28, 18, 162) if sugar else (-155, -110, -60, -15, 25)
    for idx, a in enumerate(angles):
        p.save()
        p.rotate(a + math.sin(t * 2.1 + idx * 0.7) * 4.0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(frond_cols[idx % len(frond_cols)]))
        path = QPainterPath()
        path.moveTo(0, 0)
        path.quadTo(18, -10, 38, 8)
        path.quadTo(16, 2, 0, 0)
        p.drawPath(path)
        p.restore()
    p.restore()


def _draw_live_pine(p: QPainter, t: float) -> None:
    _draw_shadow(p, 34.0, 7.0, 4.0)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#5B3A24"))
    p.drawRect(QRectF(-6.0, -24.0, 12.0, 28.0))
    for i, (y, w, h, col) in enumerate(((-14, 40, 34, "#14532D"), (-34, 32, 32, "#166534"), (-54, 23, 28, "#15803D"))):
        p.save()
        p.translate(0.0, y)
        p.rotate(math.sin(t * 1.6 + i * 0.35) * (1.2 + i * 0.8))
        p.setBrush(QColor(col))
        p.drawPolygon(QPolygonF([QPointF(-w, 0), QPointF(0, -h), QPointF(w, 0)]))
        p.restore()


def _draw_live_acacia(p: QPainter, t: float) -> None:
    sway = math.sin(t * 1.4) * 2.0
    _draw_shadow(p, 52.0, 7.0, 4.0)
    p.setPen(QPen(QColor("#5B3A24"), 7.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(0, 4), QPointF(-4, -38))
    p.setPen(QPen(QColor("#5B3A24"), 3.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(-4, -30), QPointF(-28, -54))
    p.drawLine(QPointF(-4, -30), QPointF(26, -54))
    p.save()
    p.translate(0, -56)
    p.rotate(sway)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#4D7C0F"))
    p.drawEllipse(QPointF(-24, 0), 30, 10)
    p.drawEllipse(QPointF(24, 0), 30, 10)
    p.setBrush(QColor("#65A30D"))
    p.drawEllipse(QPointF(0, -7), 34, 11)
    p.restore()


def _draw_live_willow(p: QPainter, t: float) -> None:
    sway = math.sin(t * 1.3) * 6.0
    _draw_shadow(p, 48.0, 7.5, 4.0)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#5B4031"))
    p.drawRect(QRectF(-8, -48, 16, 52))
    p.setPen(QPen(QColor("#4ADE80"), 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for i in range(-4, 5):
        bx = i * 9.0
        p.drawLine(QPointF(bx * 0.7, -56), QPointF(bx + sway, -6 + abs(i) * 2.0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#22C55E"))
    p.drawEllipse(QPointF(0, -58), 38, 18)


def _draw_live_bamboo(p: QPainter, t: float) -> None:
    _draw_shadow(p, 42.0, 7.0, 4.0)
    for i, bx in enumerate((-22.0, -4.0, 14.0, 26.0)):
        ang = math.sin(t * 1.7 + i * 0.7) * 3.5
        p.save()
        p.translate(bx, 3.0)
        p.rotate(ang)
        p.setPen(QPen(QColor("#15803D"), 4.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        h = 74.0 + (i % 2) * 14.0
        p.drawLine(QPointF(0, 0), QPointF(0, -h))
        p.setPen(QPen(QColor("#86EFAC"), 2.0))
        for ny in (-18, -36, -54):
            p.drawLine(QPointF(-3.5, ny), QPointF(3.5, ny))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#4ADE80"))
        p.drawEllipse(QPointF(9, -h + 10), 10, 3.2)
        p.drawEllipse(QPointF(-9, -h + 22), 9, 3.0)
        p.restore()


def _draw_live_3d_box(p: QPainter, t: float, *, kind: str = "3d_house") -> None:
    bob = math.sin(t * 1.5) * 4.0
    ang = math.sin(t * 0.9) * 0.38
    _draw_shadow(p, 46.0, 9.0, 8.0)
    p.save()
    p.translate(0.0, -28.0 + bob)
    w_front = 34.0 + math.cos(ang) * 10.0
    skew = math.sin(ang) * 18.0
    if kind == "3d_car":
        # Stylized 3D car body
        p.setPen(QPen(QColor("#1E293B"), 1.5))
        p.setBrush(QColor("#3B82F6"))
        p.drawRoundedRect(QRectF(-38, -8, 76, 22), 5, 5)
        p.setBrush(QColor("#60A5FA"))
        p.drawPolygon(QPolygonF([QPointF(-20, -8), QPointF(-10, -24), QPointF(16, -24), QPointF(24, -8)]))
        p.setBrush(QColor("#0F172A"))
        p.drawEllipse(QPointF(-22, 14), 8, 8)
        p.drawEllipse(QPointF(22, 14), 8, 8)
    elif kind == "3d_road":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#334155"))
        p.drawPolygon(QPolygonF([QPointF(-16, -34), QPointF(16, -34), QPointF(62, 34), QPointF(-62, 34)]))
        p.setPen(QPen(QColor("#FACC15"), 3.0, Qt.PenStyle.DashLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        off = (t * 28.0) % 24.0
        p.drawLine(QPointF(0, -34 + off * 0.3), QPointF(0, 34))
    else:
        # Isometric house / building cube with gentle yaw
        p.setPen(QPen(QColor("#0F172A"), 1.4))
        p.setBrush(QColor("#3B82F6" if kind == "3d_scene" else "#E2E8F0"))
        p.drawPolygon(QPolygonF([QPointF(-w_front, 24), QPointF(skew, 32), QPointF(skew, -10), QPointF(-w_front, -14)]))
        p.setBrush(QColor("#2563EB" if kind == "3d_scene" else "#CBD5E1"))
        p.drawPolygon(QPolygonF([QPointF(skew, 32), QPointF(w_front, 22), QPointF(w_front, -14), QPointF(skew, -10)]))
        if kind == "3d_house":
            p.setBrush(QColor("#DC2626"))
            p.drawPolygon(QPolygonF([QPointF(-w_front - 6, -12), QPointF(skew * 0.4, -44), QPointF(w_front + 6, -12), QPointF(skew, -8)]))
            p.setBrush(QColor("#FACC15"))
            p.drawRect(QRectF(-w_front * 0.65, 2, 12, 12))
        else:
            p.setBrush(QColor("#60A5FA"))
            p.drawPolygon(QPolygonF([QPointF(-w_front, -14), QPointF(skew, -10), QPointF(w_front, -14), QPointF(0, -28)]))
    p.restore()


def _draw_live_fx(p: QPainter, kind: str, t: float) -> None:
    if kind == "sun":
        p.save()
        p.translate(0.0, -34.0)
        pulse = 1.0 + math.sin(t * 2.4) * 0.08
        p.scale(pulse, pulse)
        rg = QRadialGradient(0, 0, 44)
        rg.setColorAt(0.0, QColor(253, 224, 71, 200))
        rg.setColorAt(0.5, QColor(250, 204, 21, 75))
        rg.setColorAt(1.0, QColor(250, 204, 21, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(rg)
        p.drawEllipse(QPointF(0, 0), 44, 44)
        p.setBrush(QColor("#FDE047"))
        p.drawEllipse(QPointF(0, 0), 22, 22)
        p.restore()
    elif kind == "clouds":
        dx = math.sin(t * 0.9) * 18.0
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#F1F5F9"))
        p.drawEllipse(QPointF(dx - 18, -32), 20, 14)
        p.drawEllipse(QPointF(dx + 14, -32), 20, 14)
        p.drawEllipse(QPointF(dx - 2, -42), 22, 16)
    elif kind == "fire":
        _draw_shadow(p, 26.0, 5.0, 4.0)
        flick = math.sin(t * 8.0) * 4.0
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#EA580C"))
        p.drawPolygon(QPolygonF([QPointF(-20, 2), QPointF(-8, -36), QPointF(flick, -66), QPointF(14, -32), QPointF(20, 2)]))
        p.setBrush(QColor("#FACC15"))
        p.drawPolygon(QPolygonF([QPointF(-10, 2), QPointF(flick * 0.6, -44), QPointF(10, 2)]))
    elif kind == "water":
        ry = (t * 28.0) % 28.0
        p.setPen(QPen(QColor("#38BDF8"), 2.0))
        p.setBrush(QColor(14, 165, 233, 120))
        p.drawEllipse(QPointF(0, -4), 38, 12)
        p.setBrush(QColor("#38BDF8"))
        p.drawEllipse(QPointF(0, -44 + ry), 5, 8)
    elif kind == "rain":
        p.setPen(QPen(QColor("#7DD3FC"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for i in range(7):
            u = (t * 1.4 + i * 0.17) % 1.0
            rx = -42 + i * 15 - u * 16
            ry = -68 + u * 72
            p.drawLine(QPointF(rx, ry), QPointF(rx - 6, ry + 14))


def draw_live_asset_artwork(p: QPainter, kind: str, t: float) -> None:
    """Dispatch real-time procedural vector drawing centered on floor origin (0, 0)."""
    if kind == "banyan":
        _draw_live_banyan(p, t)
    elif kind == "mango":
        _draw_live_mango(p, t)
    elif kind == "oak":
        _draw_live_oak(p, t)
    elif kind == "sakura":
        _draw_live_sakura(p, t)
    elif kind == "maple":
        _draw_live_maple(p, t)
    elif kind == "palm":
        _draw_live_palm(p, t, sugar=False)
    elif kind == "sugar_palm":
        _draw_live_palm(p, t, sugar=True)
    elif kind == "pine":
        _draw_live_pine(p, t)
    elif kind == "acacia":
        _draw_live_acacia(p, t)
    elif kind == "willow":
        _draw_live_willow(p, t)
    elif kind == "bamboo":
        _draw_live_bamboo(p, t)
    elif kind.startswith("3d_"):
        _draw_live_3d_box(p, t, kind=kind)
    else:
        _draw_live_fx(p, kind, t)


class LiveAssetCanvas(QWidget):
    """Reusable animated preview widget for Library cards and Motion Inspector Modal."""

    def __init__(
        self,
        *,
        kind: str | None = None,
        fallback_pixmap: QPixmap | None = None,
        background: str = "Dark",
        scale_mul: float = 1.0,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._kind = kind
        self._pixmap = fallback_pixmap
        self._bg_mode = background
        self._phase: float = 0.0
        self._scale_mul = float(scale_mul)

    def set_phase(self, phase: float) -> None:
        self._phase = float(phase)
        self.update()

    def set_background(self, mode: str) -> None:
        self._bg_mode = mode
        self.update()

    def set_content(self, kind: str | None, fallback_pixmap: QPixmap | None = None) -> None:
        self._kind = kind
        self._pixmap = fallback_pixmap
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.0, 0.0, float(self.width()), float(self.height()))
        paint_preview_background(p, rect, self._bg_mode)

        if self._kind is not None:
            p.save()
            cx = rect.width() * 0.5
            cy = rect.height() * 0.84
            # Fit artwork comfortably inside both width and height with generous top/side headroom
            sc_h = rect.height() / 136.0
            sc_w = rect.width() / 190.0
            sc = max(0.50, min(2.0, min(sc_h, sc_w))) * self._scale_mul
            p.translate(cx, cy)
            p.scale(sc, sc)
            draw_live_asset_artwork(p, self._kind, self._phase)
            p.restore()
        elif self._pixmap is not None and not self._pixmap.isNull():
            sz = min(self.width(), self.height()) * 0.74
            scaled = self._pixmap.scaled(
                int(max(24, sz)),
                int(max(24, sz)),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            ox = (self.width() - scaled.width()) * 0.5
            oy = (self.height() - scaled.height()) * 0.5 + math.sin(self._phase * 1.4) * 2.0
            p.drawPixmap(int(ox), int(oy), scaled)

        p.end()
