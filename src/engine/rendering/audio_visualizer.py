from __future__ import annotations

import math
from typing import Callable

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF

from src.core.model.document import Document
from src.core.model.layers import AudioVisualizerLayer


def render_audio_visualizer_layer(
    painter: QPainter,
    layer: AudioVisualizerLayer,
    frame: float,
    doc: Document | None,
    render_child_fn: Callable[..., None] | None = None,
) -> None:
    """Render an AudioVisualizerLayer (Circle / Bars / Mirror / Wave / Stars / Children)."""
    n_bars = max(8, min(180, int(getattr(layer, "bar_count", 64))))
    sens = max(0.1, float(getattr(layer, "sensitivity", 1.4)))
    smooth = max(0.0, min(0.95, float(getattr(layer, "smoothing", 0.45))))
    f_idx = int(round(frame)) - int(getattr(layer, "start_frame", 0))

    raw_bands: list[float] = []
    if layer.spectrum_frames and 0 <= f_idx < len(layer.spectrum_frames):
        cur = layer.spectrum_frames[f_idx]
        prev = layer.spectrum_frames[max(0, f_idx - 1)]
        for i in range(n_bars):
            src_i = min(len(cur) - 1, int(i * len(cur) / n_bars))
            v = float(cur[src_i]) * (1.0 - smooth) + float(prev[src_i]) * smooth
            raw_bands.append(min(1.0, max(0.04, v * sens)))
    else:
        raw_bands = [0.04] * n_bars

    if getattr(layer, "mirror_symmetry", True) and n_bars >= 4:
        half = n_bars // 2
        sym = raw_bands[:half]
        center = [raw_bands[half]] if (n_bars % 2) else []
        raw_bands = sym + center + list(reversed(sym))

    dw = float(doc.width) if doc is not None else 1280.0
    dh = float(doc.height) if doc is not None else 720.0
    cx, cy = dw * 0.5, dh * 0.5

    c1 = QColor(getattr(layer, "color", "#FFFFFF"))
    if not c1.isValid():
        c1 = QColor("#FFFFFF")
    c2 = QColor(getattr(layer, "color2", "#38BDF8"))
    if not c2.isValid():
        c2 = QColor("#38BDF8")
    bw = max(1.5, float(getattr(layer, "bar_width", 6.0)))
    bh = max(10.0, float(getattr(layer, "bar_height", 110.0)))
    rad = max(20.0, float(getattr(layer, "radius", 130.0)))
    style = str(getattr(layer, "vis_style", "circle") or "circle")
    use_grad = bool(getattr(layer, "gradient_enabled", True))
    use_glow = bool(getattr(layer, "glow_enabled", True))
    rot_deg = float(getattr(layer, "rotation_speed", 0.0)) * frame

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    def _bar_pen(width: float, is_glow: bool = False, y0: float | None = None, y1: float | None = None) -> QPen:
        if is_glow:
            gc = QColor(c2 if use_grad else c1)
            gc.setAlpha(70)
            return QPen(gc, width * 2.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        if use_grad:
            gy0 = -rad - bh if y0 is None else y0
            gy1 = rad + bh if y1 is None else y1
            grad = QLinearGradient(QPointF(0.0, gy0), QPointF(0.0, gy1))
            grad.setColorAt(0.0, c2)
            grad.setColorAt(0.5, c1)
            grad.setColorAt(1.0, c2)
            return QPen(QBrush(grad), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        return QPen(c1, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)

    if style == "circle":
        painter.translate(cx, cy)
        if abs(rot_deg) > 1e-4:
            painter.rotate(rot_deg)
        for pass_glow in ([True, False] if use_glow else [False]):
            painter.setPen(_bar_pen(bw, is_glow=pass_glow))
            for i, val in enumerate(raw_bands):
                ang = (2.0 * math.pi * i) / max(1, len(raw_bands)) - math.pi * 0.5
                ca, sa = math.cos(ang), math.sin(ang)
                r0 = rad
                r1 = rad + max(4.0, val * bh)
                painter.drawLine(QPointF(ca * r0, sa * r0), QPointF(ca * r1, sa * r1))
    elif style == "mirror":
        total_w = min(dw * 0.85, n_bars * (bw * 1.8))
        step_x = total_w / max(1, n_bars - 1)
        x0 = cx - total_w * 0.5
        for pass_glow in ([True, False] if use_glow else [False]):
            painter.setPen(_bar_pen(bw, is_glow=pass_glow, y0=cy - bh * 0.85, y1=cy + bh * 0.85))
            for i, val in enumerate(raw_bands):
                xx = x0 + i * step_x
                amp = max(4.0, val * bh * 0.85)
                painter.drawLine(QPointF(xx, cy - amp), QPointF(xx, cy + amp))
    elif style == "wave":
        total_w = min(dw * 0.88, max(320.0, n_bars * (bw * 1.8)))
        step_x = total_w / max(1, n_bars - 1)
        x0 = cx - total_w * 0.5
        wpath = QPainterPath()
        for i, val in enumerate(raw_bands):
            xx = x0 + i * step_x
            sign = 1.0 if i % 2 == 0 else -1.0
            yy = cy + sign * val * bh * 0.8
            if i == 0:
                wpath.moveTo(xx, yy)
            else:
                prev_x = x0 + (i - 1) * step_x
                prev_y = cy + (-sign) * raw_bands[i - 1] * bh * 0.8
                mx = (prev_x + xx) * 0.5
                wpath.cubicTo(mx, prev_y, mx, yy, xx, yy)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for pass_glow in ([True, False] if use_glow else [False]):
            painter.setPen(_bar_pen(bw * 0.85, is_glow=pass_glow, y0=cy - bh * 0.8, y1=cy + bh * 0.8))
            painter.drawPath(wpath)
    elif style == "stars":
        spin = math.radians(rot_deg)
        for i, val in enumerate(raw_bands):
            ang = i * 2.3999632 + spin
            frac = math.sqrt((i + 0.5) / max(1, len(raw_bands)))
            sx = cx + math.cos(ang) * (dw * 0.44 * frac)
            sy = cy + math.sin(ang) * (dh * 0.42 * frac) - val * (bh * 0.22)
            r_outer = max(3.5, bw * 0.85 + val * (bh * 0.16))
            r_inner = r_outer * 0.36
            t_col = max(0.0, min(1.0, val)) if use_grad else 0.0
            col = QColor(
                int(c1.red() + (c2.red() - c1.red()) * t_col),
                int(c1.green() + (c2.green() - c1.green()) * t_col),
                int(c1.blue() + (c2.blue() - c1.blue()) * t_col),
                int(min(255, 110 + val * 145)),
            )
            star = QPolygonF()
            rot_i = spin + (i * 0.7) + val * 0.6
            for k in range(8):
                ra = rot_i + k * (math.pi / 4.0)
                rr = r_outer if (k % 2 == 0) else r_inner
                star.append(QPointF(sx + math.cos(ra) * rr, sy + math.sin(ra) * rr))
            if use_glow:
                gc = QColor(col)
                gc.setAlpha(int(min(180, 45 + val * 110)))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(gc))
                painter.drawEllipse(QPointF(sx, sy), r_outer * 1.45, r_outer * 1.45)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(col))
            painter.drawPolygon(star)
    elif style == "children" and layer.children and render_child_fn is not None:
        vis_children = [c for c in layer.children if c.visible]
        if vis_children:
            count = min(len(raw_bands), max(len(vis_children), min(24, n_bars)))
            for i in range(count):
                ch = vis_children[i % len(vis_children)]
                val = raw_bands[i]
                ang = i * 2.3999632 + math.radians(rot_deg)
                frac = math.sqrt((i + 0.5) / max(1, count))
                ox = (cx - dw * 0.5) + math.cos(ang) * (dw * 0.36 * frac)
                oy = (cy - dh * 0.5) + math.sin(ang) * (dh * 0.34 * frac) - val * (bh * 0.25)
                sc = 0.55 + val * 0.85
                painter.save()
                painter.translate(ox, oy)
                painter.scale(sc, sc)
                render_child_fn(painter, ch, frame, show_bones=False, _skip_fx=True)
                painter.restore()
    else:  # "bars"
        total_w = min(dw * 0.85, n_bars * (bw * 1.8))
        step_x = total_w / max(1, n_bars - 1)
        x0 = cx - total_w * 0.5
        y_base = cy + bh * 0.5
        for pass_glow in ([True, False] if use_glow else [False]):
            painter.setPen(_bar_pen(bw, is_glow=pass_glow, y0=y_base - bh, y1=y_base))
            for i, val in enumerate(raw_bands):
                xx = x0 + i * step_x
                amp = max(4.0, val * bh)
                painter.drawLine(QPointF(xx, y_base), QPointF(xx, y_base - amp))

    painter.restore()

    if getattr(layer, "show_time_on_canvas", False):
        fps = max(1.0, float(doc.fps) if doc is not None else 24.0)
        n_tot = len(layer.spectrum_frames) if layer.spectrum_frames else (int(doc.total_frames) if doc is not None else 0)
        cur_s = max(0, int(max(0, f_idx) / fps))
        tot_s = max(0, int(n_tot / fps))
        time_txt = f"{cur_s // 60:02d}:{cur_s % 60:02d} / {tot_s // 60:02d}:{tot_s % 60:02d}"
        painter.save()
        fnt = QFont("Segoe UI", max(14, int(round(rad * 0.19))))
        fnt.setBold(True)
        painter.setFont(fnt)
        ty_box = cy - 22.0 if style == "circle" else (cy + bh * 0.5 + 10.0)
        t_rect = QRectF(cx - 180.0, ty_box, 360.0, 44.0)
        painter.setPen(QPen(QColor(0, 0, 0, 150)))
        painter.drawText(t_rect.translated(1.5, 1.5), Qt.AlignmentFlag.AlignCenter, time_txt)
        painter.setPen(QPen(c1))
        painter.drawText(t_rect, Qt.AlignmentFlag.AlignCenter, time_txt)
        painter.restore()
