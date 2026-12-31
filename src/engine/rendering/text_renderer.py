from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTextBoundaryFinder
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen

from src.core.interpolation.evaluator import evaluate_track
from src.core.model.layers import TextLayer


def _resolve_text_font(layer: TextLayer, frame: float) -> QFont:
    eff_font = str(evaluate_track(layer.tracks["font_family"], frame)) if "font_family" in layer.tracks else layer.font_family
    eff_size = float(evaluate_track(layer.tracks["font_size"], frame)) if "font_size" in layer.tracks else layer.font_size
    font = QFont(eff_font)
    if not font.exactMatch():
        font = QFont("Khmer OS Battambang")
        if not font.exactMatch():
            font = QFont("Leelawadee UI")
    font.setPointSizeF(max(8.0, eff_size))
    font.setBold(getattr(layer, "bold", True))
    font.setItalic(getattr(layer, "italic", False))
    lsp = float(getattr(layer, "letter_spacing", 0.0))
    if abs(lsp) > 1e-3:
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, lsp)
    return font


def _wrap_lines(raw_lines: list[str], fm: QFontMetricsF, max_width: float) -> list[str]:
    if max_width <= 20.0:
        return raw_lines
    wrapped: list[str] = []
    for raw in raw_lines:
        if not raw or fm.horizontalAdvance(raw) <= max_width:
            wrapped.append(raw)
            continue
        words = raw.split(" ")
        cur = ""
        for w in words:
            cand = f"{cur} {w}".strip() if cur else w
            if fm.horizontalAdvance(cand) <= max_width or not cur:
                cur = cand
            else:
                wrapped.append(cur)
                cur = w
        if cur:
            wrapped.append(cur)
    return wrapped or [""]


def _display_lines(layer: TextLayer, frame: float, fm: QFontMetricsF, include_cursor: bool = False) -> list[str]:
    text = layer.text or ""
    if not text:
        return []
    start_f = float(getattr(layer, "typing_start_frame", 0))
    elapsed = max(0.0, frame - start_f)
    mode = getattr(layer, "motion_mode", "typing")
    if mode in ("typing", "type_bounce"):
        count = min(len(text), max(1, int(elapsed * max(0.05, layer.typing_speed)) + 1))
        display_text = text[:count]
        if include_cursor and layer.show_cursor and count < len(text) and (int(frame) // 6) % 2 == 0:
            display_text += "|"
    elif mode == "word_pop":
        words = text.split(" ")
        w_idx = min(len(words), max(1, int(elapsed / 3.0) + 1))
        display_text = " ".join(words[:w_idx])
    else:
        display_text = text
    raw_lines = display_text.splitlines() or [""]
    return _wrap_lines(raw_lines, fm, float(getattr(layer, "max_width", 0.0)))


def _layout_lines(layer: TextLayer, lines: list[str], fm: QFontMetricsF) -> tuple[list[tuple[float, float, str]], QRectF, float]:
    line_step = max(12.0, float(fm.height()) * max(0.5, float(getattr(layer, "line_spacing", 1.2))))
    align = getattr(layer, "align", "left")
    is_top = str(getattr(layer, "anchor_mode", "top")) != "baseline"
    box_on = bool(getattr(layer, "box_enabled", False))
    box_pad = float(getattr(layer, "box_padding", 14.0)) if box_on else 0.0

    # Top-anchor places visual top edge at y=0 (baseline = fm.ascent() + box_pad)
    base_y0 = (float(fm.ascent()) + box_pad) if is_top else 0.0

    min_x, max_x = float("inf"), float("-inf")
    top = float("inf")
    bottom = float("-inf")
    layouts: list[tuple[float, float, str]] = []

    for idx, line in enumerate(lines):
        tw = max(24.0 if len(lines) == 1 else 0.0, float(fm.horizontalAdvance(line)))
        x_off = -tw * 0.5 if align == "center" else (-tw if align == "right" else 0.0)
        if box_on and align == "left":
            x_off += box_pad
        y_base = base_y0 + idx * line_step
        layouts.append((x_off, y_base, line))
        l_x = x_off
        r_x = x_off + tw
        top = min(top, y_base - float(fm.ascent()))
        bottom = max(bottom, y_base + float(fm.descent()))
        tbr = fm.tightBoundingRect(line)
        if tbr.isValid() and 0.0 < tbr.width() < max(tw, 40.0) * 2.5 and 0.0 < tbr.height() < float(fm.height()) * 2.5:
            l_x = min(l_x, x_off + float(tbr.left()))
            r_x = max(r_x, x_off + float(tbr.right()))
            top = min(top, y_base + float(tbr.top()))
            bottom = max(bottom, y_base + float(tbr.bottom()))
        min_x = min(min_x, l_x)
        max_x = max(max_x, r_x)

    if not math.isfinite(min_x) or not math.isfinite(max_x):
        min_x, max_x = 0.0, 24.0
    if not math.isfinite(top) or not math.isfinite(bottom):
        top, bottom = 0.0, 24.0

    out_pad = max(2.0, float(getattr(layer, "outline_width", 0.0)) * 0.5 + 2.0) + box_pad
    bbox = QRectF(
        min_x - out_pad,
        top - out_pad,
        max(24.0, (max_x - min_x) + out_pad * 2.0),
        max(20.0, (bottom - top) + out_pad * 2.0),
    )
    return layouts, bbox, line_step


def compute_text_layer_local_rect(layer: TextLayer, frame: float) -> QRectF:
    """Return the exact local-space bounding rect of a multi-line TextLayer (top/baseline, box, Khmer metrics)."""
    font = _resolve_text_font(layer, frame)
    fm = QFontMetricsF(font)
    lines = _display_lines(layer, frame, fm, include_cursor=False) or ["Text"]
    _, bbox, _ = _layout_lines(layer, lines, fm)
    return bbox


def _safe_qcolor(raw: str, fallback: str) -> QColor:
    c = QColor(str(raw or ""))
    return c if c.isValid() else QColor(fallback)


def _make_text_brush_pen(layer: TextLayer, eff_tcol: str, bbox: QRectF) -> QPen:
    tc = _safe_qcolor(eff_tcol, "#FFFFFF")
    if not getattr(layer, "gradient_enabled", False):
        return QPen(tc, 1.0)
    ang_rad = math.radians(float(getattr(layer, "gradient_angle", 0.0)))
    cx, cy = bbox.center().x(), bbox.center().y()
    hw = max(10.0, bbox.width() * 0.5)
    hh = max(10.0, bbox.height() * 0.5)
    dx = math.cos(ang_rad) * hw
    dy = math.sin(ang_rad) * hh
    grad = QLinearGradient(QPointF(cx - dx, cy - dy), QPointF(cx + dx, cy + dy))
    grad.setColorAt(0.0, tc)
    grad.setColorAt(1.0, _safe_qcolor(str(getattr(layer, "gradient_color_end", "#38BDF8") or "#38BDF8"), "#38BDF8"))
    return QPen(QBrush(grad), 1.0)


def render_text_layer(
    painter: QPainter,
    layer: TextLayer,
    frame: float,
    cam_3d_angles: tuple[float, float] = (0.0, 0.0),
    layer_rot_xy: tuple[float, float] = (0.0, 0.0),
    guide_qpath: QPainterPath | None = None,
    skip_2d_extrude: bool = False,
) -> None:
    """Render multi-line Khmer/Unicode text with top-anchor layout, Smart Box, wrap, gradient & kinetic motion."""
    if not layer.text:
        return
    start_f = float(getattr(layer, "typing_start_frame", 0))
    end_f = int(getattr(layer, "end_frame", -1))
    if frame < start_f:
        return
    if end_f >= 0 and frame > float(end_f):
        return

    eff_tcol = str(evaluate_track(layer.tracks["text_color"], frame)) if "text_color" in layer.tracks else layer.text_color
    eff_ocol = str(evaluate_track(layer.tracks["outline_color"], frame)) if "outline_color" in layer.tracks else layer.outline_color

    painter.save()
    font = _resolve_text_font(layer, frame)
    painter.setFont(font)
    fm = QFontMetricsF(font)

    elapsed = max(0.0, frame - start_f)
    mode = getattr(layer, "motion_mode", "typing")
    glitch_offset = 0.0

    lines = _display_lines(layer, frame, fm, include_cursor=True)
    if not lines:
        painter.restore()
        return

    # Text On Path (Curved / Circular / Vector Path following with intact Khmer graphemes)
    if guide_qpath is not None and guide_qpath.length() > 8.0:
        full_txt = " ".join(lines)
        bf = QTextBoundaryFinder(QTextBoundaryFinder.BoundaryType.Grapheme, full_txt)
        clusters: list[str] = []
        prev_i = 0
        while True:
            nxt_i = bf.toNextBoundary()
            if nxt_i == -1:
                break
            clusters.append(full_txt[prev_i:nxt_i])
            prev_i = nxt_i
        if not clusters:
            clusters = list(full_txt)
        path_len = guide_qpath.length()
        advances = [max(2.0, float(fm.horizontalAdvance(c))) for c in clusters]
        total_w = sum(advances)
        off_frac = float(getattr(layer, "path_offset", 0.0)) / 100.0
        align = getattr(layer, "align", "left")
        start_dist = path_len * off_frac
        if align == "center":
            start_dist = max(0.0, (path_len - total_w) * 0.5) + path_len * off_frac
        elif align == "right":
            start_dist = max(0.0, path_len - total_w) + path_len * off_frac

        t_qcol = _safe_qcolor(eff_tcol, "#FFFFFF")
        o_qcol = _safe_qcolor(eff_ocol, "#000000")
        painter.setPen(t_qcol)
        cur_d = start_dist
        ow = max(1, int(round(layer.outline_width * 0.5))) if layer.outline_width > 0.2 else 0
        for cl, adv in zip(clusters, advances):
            mid_d = cur_d + adv * 0.5
            cur_d += adv
            if mid_d < 0.0 or mid_d > path_len:
                continue
            pct = guide_qpath.percentAtLength(mid_d)
            pt = guide_qpath.pointAtPercent(pct)
            ang = -guide_qpath.angleAtPercent(pct)
            painter.save()
            painter.translate(pt)
            painter.rotate(ang)
            if ow > 0:
                painter.setPen(QPen(o_qcol, 1.0))
                for ox, oy in [(-ow, 0), (ow, 0), (0, -ow), (0, ow)]:
                    painter.drawText(QPointF(-adv * 0.5 + ox, oy), cl)
            painter.setPen(t_qcol)
            painter.drawText(QPointF(-adv * 0.5, 0.0), cl)
            painter.restore()
        painter.restore()
        return

    line_layouts, bbox, _line_step = _layout_lines(layer, lines, fm)

    if mode == "bounce":
        decay = math.exp(-elapsed * 0.11)
        jump = abs(math.sin(elapsed * 0.52)) * decay
        painter.translate(0.0, -jump * 34.0)
        sq = math.cos(elapsed * 0.52) * decay * 0.12
        painter.scale(max(0.5, 1.0 + sq), max(0.5, 1.0 - sq))
    elif mode == "pop":
        t = min(1.0, (elapsed + 1.0) / 10.0)
        sc = 0.2 + 0.8 * (1.0 + 2.2 * ((t - 1.0) ** 3) + 1.2 * ((t - 1.0) ** 2)) if t < 1.0 else 1.0
        painter.setOpacity(painter.opacity() * min(1.0, t * 1.5))
        bc = bbox.center()
        painter.translate(bc)
        painter.scale(max(0.1, sc), max(0.1, sc))
        painter.translate(-bc)
    elif mode == "fade":
        painter.setOpacity(painter.opacity() * min(1.0, (elapsed + 1.0) / 12.0))
    elif mode == "slide_up":
        t = min(1.0, (elapsed + 1.0) / 12.0)
        ease = 1.0 - (1.0 - t) ** 3
        painter.setOpacity(painter.opacity() * ease)
        painter.translate(0.0, (1.0 - ease) * 26.0)
    elif mode == "wave":
        painter.translate(0.0, math.sin(elapsed * 0.28) * 10.0)
    elif mode == "char_wave":
        painter.translate(0.0, math.sin(elapsed * 0.32) * 7.0)
    elif mode == "word_pop":
        sub = (elapsed % 3.0) / 3.0
        bump = 1.0 + math.sin(sub * math.pi) * 0.08 if elapsed < len(layer.text.split(" ")) * 3.0 else 1.0
        bc = bbox.center()
        painter.translate(bc)
        painter.scale(bump, bump)
        painter.translate(-bc)
    elif mode == "type_bounce":
        sub = elapsed % 2.0
        painter.translate(0.0, -abs(math.sin(sub * math.pi)) * 3.0 if elapsed < len(layer.text) * 2.0 else 0.0)
    elif mode == "reveal_clip":
        t = min(1.0, (elapsed + 1.0) / 16.0)
        ease = 1.0 - (1.0 - t) ** 3
        clip_r = QRectF(bbox.left() - 6.0, bbox.top() - 6.0, max(4.0, (bbox.width() + 12.0) * ease), bbox.height() + 12.0)
        painter.setClipRect(clip_r, Qt.ClipOperation.IntersectClip)
    elif mode == "glitch":
        if elapsed < 12.0:
            glitch_offset = math.sin(elapsed * 2.7) * (1.0 - elapsed / 12.0) * 8.0
            painter.translate(glitch_offset * 0.4, math.cos(elapsed * 3.1) * 2.0)
    elif mode == "zoom_punch":
        t = min(1.0, (elapsed + 1.0) / 8.0)
        sc = 2.6 - 1.6 * (1.0 - (1.0 - t) ** 3) if t < 1.0 else 1.0
        painter.setOpacity(painter.opacity() * min(1.0, t * 2.2))
        bc = bbox.center()
        painter.translate(bc)
        painter.scale(sc, sc)
        painter.translate(-bc)
    elif mode == "slide_left_whip":
        t = min(1.0, (elapsed + 1.0) / 10.0)
        ease = 1.0 - (1.0 - t) ** 3
        painter.setOpacity(painter.opacity() * min(1.0, t * 1.8))
        painter.translate((1.0 - ease) * max(120.0, bbox.width() * 0.9), 0.0)
        if t < 0.85:
            painter.shear(-0.22 * (1.0 - ease), 0.0)
    elif mode == "elastic_stretch":
        t = min(1.0, (elapsed + 1.0) / 14.0)
        if t < 1.0:
            sx = 1.0 + math.sin(t * math.pi * 3.0) * (1.0 - t) * 0.45
            sy = 1.0 / max(0.55, sx)
            bc = bbox.center()
            painter.translate(bc)
            painter.scale(sx, sy)
            painter.translate(-bc)
    elif mode == "flip_3d_x":
        t = min(1.0, (elapsed + 1.0) / 12.0)
        ease = 1.0 - (1.0 - t) ** 3
        sy = max(0.08, abs(math.sin(ease * math.pi * 0.5)))
        painter.setOpacity(painter.opacity() * min(1.0, t * 1.8))
        bc = bbox.center()
        painter.translate(bc)
        painter.scale(1.0, sy)
        painter.translate(-bc)
    elif mode == "blur_focus":
        t = min(1.0, (elapsed + 1.0) / 14.0)
        ease = 1.0 - (1.0 - t) ** 3
        painter.setOpacity(painter.opacity() * (0.25 + 0.75 * ease))
        if ease < 0.92:
            # Soft multi-ghost focus pull approximation (pure vector, zero QImage stall)
            spread = (1.0 - ease) * 6.5
            painter.save()
            painter.setOpacity(painter.opacity() * 0.28)
            painter.setPen(QPen(_safe_qcolor(eff_tcol, "#FFFFFF"), 1.0))
            for ox, oy in ((-spread, 0.0), (spread, 0.0), (0.0, -spread), (0.0, spread)):
                for x_off, y_line, line in line_layouts:
                    painter.drawText(QPointF(x_off + ox, y_line + oy), line)
            painter.restore()
    elif mode == "rotate_spin":
        t = min(1.0, (elapsed + 1.0) / 12.0)
        ease = 1.0 - (1.0 - t) ** 3
        bc = bbox.center()
        painter.setOpacity(painter.opacity() * min(1.0, t * 1.8))
        painter.translate(bc)
        painter.rotate((1.0 - ease) * -190.0)
        sc = 0.25 + 0.75 * ease
        painter.scale(sc, sc)
        painter.translate(-bc)

    # Smart Text Box background variants (solid / dashed / comic / double / pill)
    if getattr(layer, "box_enabled", False):
        b_style = str(getattr(layer, "box_style", "solid") or "solid").lower()
        bg_col = _safe_qcolor(str(getattr(layer, "box_color", "#0F172A") or "#0F172A"), "#0F172A")
        bg_col.setAlpha(max(0, min(255, int(getattr(layer, "box_alpha", 215)))))
        bw = max(0.0, float(getattr(layer, "box_border_width", 1.8)))
        b_col = _safe_qcolor(str(getattr(layer, "box_border_color", "#38BDF8") or "#38BDF8"), "#38BDF8")
        rad = max(0.0, float(getattr(layer, "box_radius", 12.0)))
        if b_style == "pill":
            rad = min(bbox.width(), bbox.height()) * 0.5
        if b_style == "comic":
            painter.save()
            bc_x, bc_y = bbox.center().x(), bbox.center().y()
            painter.translate(bc_x, bc_y)
            painter.shear(-0.14, 0.0)
            painter.translate(-bc_x, -bc_y)
            # Hard offset comic drop shadow
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor("#0F172A")))
            painter.drawRect(bbox.translated(5.0, 5.0))
            painter.setBrush(QBrush(bg_col))
            painter.setPen(QPen(b_col, max(2.0, bw)) if bw > 0.1 else Qt.PenStyle.NoPen)
            painter.drawRect(bbox)
            painter.restore()
        elif b_style == "dashed":
            dash_pen = QPen(b_col, max(1.6, bw), Qt.PenStyle.DashLine)
            dash_pen.setDashPattern([5.0, 3.5])
            painter.setBrush(QBrush(bg_col))
            painter.setPen(dash_pen)
            painter.drawRect(bbox)
        elif b_style == "double":
            painter.setBrush(QBrush(bg_col))
            painter.setPen(QPen(b_col, max(1.4, bw)))
            painter.drawRect(bbox)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(b_col, max(1.0, bw * 0.65)))
            painter.drawRect(bbox.adjusted(4.5, 4.5, -4.5, -4.5))
        else:
            painter.setBrush(QBrush(bg_col))
            painter.setPen(QPen(b_col, bw) if bw > 0.1 else Qt.PenStyle.NoPen)
            painter.drawRoundedRect(bbox, rad, rad)

    # Static RGB chromatic split (style preset) or kinetic glitch split
    eff_split = max(abs(glitch_offset), float(getattr(layer, "text_rgb_split", 0.0)))
    if eff_split > 0.4:
        painter.setPen(QPen(QColor("#00E5FF"), 1.0))
        for x_off, y_line, line in line_layouts:
            painter.drawText(QPointF(x_off - eff_split, y_line), line)
        painter.setPen(QPen(QColor("#FF2A85"), 1.0))
        for x_off, y_line, line in line_layouts:
            painter.drawText(QPointF(x_off + eff_split, y_line), line)

    # Neon / Fire / Royal multi-pass pure-vector text glow
    glow_hex = str(getattr(layer, "text_glow_color", "") or "").strip()
    glow_rad = float(getattr(layer, "text_glow_radius", 0.0))
    if glow_hex and glow_rad > 0.5:
        g_col = _safe_qcolor(glow_hex, "#38BDF8")
        base_op = painter.opacity()
        for mult, a_op in ((1.0, 0.10), (0.62, 0.18), (0.30, 0.30)):
            r = max(1.0, glow_rad * mult * 0.28)
            painter.save()
            painter.setOpacity(base_op * a_op)
            painter.setPen(QPen(g_col, 1.0))
            for ox, oy in ((-r, 0), (r, 0), (0, -r), (0, r), (-r * 0.7, -r * 0.7), (r * 0.7, r * 0.7)):
                for x_off, y_line, line in line_layouts:
                    painter.drawText(QPointF(x_off + ox, y_line + oy), line)
            painter.restore()

    is_hollow = bool(getattr(layer, "text_hollow", False))
    if is_hollow:
        tp = QPainterPath()
        for x_off, y_line, line in line_layouts:
            tp.addText(QPointF(x_off, y_line), font, line)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(_safe_qcolor(eff_ocol, "#FFFFFF"), max(1.2, float(layer.outline_width))))
        painter.drawPath(tp)
        painter.restore()
        return

    if layer.outline_width > 0.2:
        painter.setPen(QPen(_safe_qcolor(eff_ocol, "#000000"), 1.0))
        ow = max(1, int(round(layer.outline_width * 0.5)))
        offsets = [(-ow, 0), (ow, 0), (0, -ow), (0, ow), (-ow, -ow), (ow, -ow), (-ow, ow), (ow, ow)]
        for x_off, y_line, line in line_layouts:
            for ox, oy in offsets:
                painter.drawText(QPointF(x_off + ox, y_line + oy), line)

    ext_depth = 0.0 if skip_2d_extrude else float(getattr(layer, "extrude_3d_depth", 0.0))
    if ext_depth > 0.5:
        steps = max(3, min(14, int(ext_depth / 2.5)))
        ang_y = float(layer_rot_xy[1]) + float(cam_3d_angles[0])
        ang_x = float(layer_rot_xy[0]) + float(cam_3d_angles[1])
        dx_step = (math.sin(math.radians(ang_y)) * ext_depth + ext_depth * 0.25) / steps
        dy_step = (-math.sin(math.radians(ang_x)) * ext_depth + ext_depth * 0.25) / steps
        ext_hex = str(getattr(layer, "text_extrude_color", "") or "").strip()
        side_col = _safe_qcolor(ext_hex, "#1E293B") if ext_hex else _safe_qcolor(eff_tcol, "#FFFFFF").darker(185)
        painter.setPen(QPen(side_col, 1.0))
        for si in range(steps, 0, -1):
            ox_s = dx_step * si
            oy_s = dy_step * si
            for x_off, y_line, line in line_layouts:
                painter.drawText(QPointF(x_off + ox_s, y_line + oy_s), line)

    painter.setPen(_make_text_brush_pen(layer, eff_tcol, bbox))
    for x_off, y_line, line in line_layouts:
        painter.drawText(QPointF(x_off, y_line), line)
    painter.restore()
