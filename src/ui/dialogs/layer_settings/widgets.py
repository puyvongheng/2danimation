"""Shared widgets and icon helpers for Layer Settings tabs."""
from __future__ import annotations

import math
from typing import Callable

from PySide6.QtCore import QPointF, QRectF, QTimer, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QColorDialog, QPushButton, QWidget


def build_layer_settings_qss() -> str:
    """Return sharp 0px Studio Dark/Light QSS shared by LayerSettingsDialog & QuickSettingsDialog."""
    from pathlib import Path
    from src.ui.theme import is_light_mode

    chk_svg = (Path(__file__).resolve().parents[4] / "assets" / "icons" / "check_teal.svg").as_posix()
    light = is_light_mode()
    if light:
        bg, fg, lbl, inp, bdr, acc, btn, btn_h, tab_bg, dis = (
            "#F8FAFC", "#0F172A", "#334155", "#FFFFFF", "#CBD5E1",
            "#2563EB", "#F1F5F9", "#E2E8F0", "#E2E8F0", "#94A3B8",
        )
    else:
        bg, fg, lbl, inp, bdr, acc, btn, btn_h, tab_bg, dis = (
            "#1C2029", "#E2E8F0", "#CBD5E1", "#14171D", "#353B48",
            "#38BDF8", "#252B37", "#323A4A", "#151922", "#64748B",
        )
    return f"""
QDialog {{
    background-color: {bg};
    border: 1px solid {bdr};
    color: {fg};
}}
QScrollArea, QScrollArea > QWidget > QWidget, QTabWidget > QWidget {{
    background-color: {bg};
    border: none;
}}
QLabel {{ color: {lbl}; background: transparent; font-size: 11px; }}
QGroupBox {{
    border: 1px solid {bdr};
    border-radius: 0px;
    margin-top: 10px;
    padding-top: 12px;
    font-weight: bold;
    font-size: 11px;
    color: {fg};
    background: transparent;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 8px;
    padding: 0 4px;
    background: {bg};
}}
QCheckBox, QRadioButton {{ color: {fg}; background: transparent; spacing: 7px; font-size: 11px; }}
QCheckBox:disabled, QRadioButton:disabled {{ color: {dis}; }}
QCheckBox::indicator {{
    width: 13px; height: 13px;
    border: 1px solid {bdr}; border-radius: 0px; background: {inp};
}}
QCheckBox::indicator:checked {{
    background: {inp}; border: 1px solid {acc};
    image: url("{chk_svg}");
}}
QRadioButton::indicator {{
    width: 14px; height: 14px; border-radius: 8px;
    border: 1px solid {bdr}; background: {inp};
}}
QRadioButton::indicator:hover {{ border-color: {acc}; }}
QRadioButton::indicator:checked {{
    border: 2px solid {acc};
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.45, fx:0.5, fy:0.5,
        stop:0 {acc}, stop:0.55 {acc}, stop:0.65 {inp}, stop:1 {inp});
}}
QRadioButton::indicator:disabled {{ border-color: {bdr}; background: {tab_bg}; }}
QComboBox, QLineEdit, QTextEdit {{
    background: {inp}; border: 1px solid {bdr}; border-radius: 0px;
    color: {fg}; padding: 2px 6px; font-size: 11px; min-height: 20px;
}}
QSpinBox, QDoubleSpinBox {{
    background: {inp}; border: 1px solid {bdr}; border-radius: 0px;
    color: {acc}; padding: 2px 4px; font-size: 11px; min-height: 20px;
}}
QSpinBox::up-button, QSpinBox::down-button,
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 0px; border: none; }}
QPushButton {{
    background: {btn}; border: 1px solid {bdr}; border-radius: 0px;
    color: {fg}; padding: 3px 12px; font-size: 11px;
}}
QPushButton:hover {{ background: {btn_h}; border-color: {acc}; }}
QTabWidget::pane {{
    border: none;
    border-top: 1px solid {bdr};
    background: {bg};
}}
QTabBar::tab {{
    background: {tab_bg};
    color: {lbl};
    border: 1px solid {bdr};
    border-bottom: none;
    padding: 5px 10px;
    margin-right: 2px;
    font-size: 11px;
}}
QTabBar::tab:selected {{
    background: {bg};
    color: {fg};
    border-bottom: 2px solid {acc};
    font-weight: 600;
}}
QTabBar::tab:hover:!selected {{
    background: {btn_h};
    color: {fg};
}}
"""


class NoisePreviewWidget(QWidget):
    """Live Moho Pro Noise Settings preview circle with optional Animated Noise boiling."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(130, 175)
        self.noisy_outlines = True
        self.noisy_fills = True
        self.extra_sketchy = False
        self.animated_noise = False
        self.interval_frames = 1
        self.offset_px = 6
        self.scale_px = 48
        self.line_count = 1
        self._frame_idx = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_tick)

    def set_animated(self, enabled: bool, interval_frames: int = 1) -> None:
        self.animated_noise = bool(enabled)
        self.interval_frames = max(1, int(interval_frames))
        if self.animated_noise and (self.noisy_outlines or self.noisy_fills):
            ms = max(40, min(2000, int(round((1000.0 / 24.0) * self.interval_frames))))
            self._timer.start(ms)
        else:
            self._timer.stop()
            self._frame_idx = 0
        self.update()

    def _on_tick(self) -> None:
        self._frame_idx += 1
        self.update()

    def hideEvent(self, ev) -> None:  # type: ignore[override]
        self._timer.stop()
        super().hideEvent(ev)

    def showEvent(self, ev) -> None:  # type: ignore[override]
        super().showEvent(ev)
        if self.animated_noise and (self.noisy_outlines or self.noisy_fills):
            ms = max(40, min(2000, int(round((1000.0 / 24.0) * self.interval_frames))))
            self._timer.start(ms)

    def paintEvent(self, _ev) -> None:  # type: ignore[override]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.fillRect(self.rect(), QColor("#C6C6C6"))
        cx, cy = self.width() * 0.5, self.height() * 0.5
        base_r = min(self.width(), self.height()) * 0.48
        steps = 72
        n_nodes = max(6, min(48, int(round((math.tau * base_r) / max(8.0, float(self.scale_px))))))
        amp = float(self.offset_px) * (1.35 if self.extra_sketchy else 0.75)

        def _hash_val(node_i: int, seed_i: int) -> float:
            h = ((node_i * 374761393 + seed_i * 668265263) ^ 0x5BF03635) & 0xFFFFFFFF
            h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
            return ((h & 0xFFFF) / 32767.5) - 1.0  # [-1.0, 1.0]

        def _build_path(seed_i: int, use_noise: bool) -> QPainterPath:
            path = QPainterPath()
            vals = [_hash_val(k, seed_i) for k in range(n_nodes)] if use_noise else []
            for i in range(steps + 1):
                ang = (i / steps) * math.tau
                if use_noise:
                    pos = (i / steps) * n_nodes
                    k0 = int(pos) % n_nodes
                    k1 = (k0 + 1) % n_nodes
                    t = pos - int(pos)
                    # Smoothstep interpolation for organic hand-drawn boiling
                    u = t * t * (3.0 - 2.0 * t)
                    n = (vals[k0] * (1.0 - u) + vals[k1] * u) * amp
                else:
                    n = 0.0
                r = base_r + n
                pt_x = cx + math.cos(ang) * r
                pt_y = cy + math.sin(ang) * r
                if i == 0:
                    path.moveTo(pt_x, pt_y)
                else:
                    path.lineTo(pt_x, pt_y)
            path.closeSubpath()
            return path

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#74ABA4"))
        p.drawPath(_build_path(self._frame_idx * 31 + 7, self.noisy_fills))

        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#1A1A1A"), 1.2))
        for lc in range(max(1, min(5, self.line_count))):
            p.drawPath(_build_path(self._frame_idx * 31 + 7 + lc * 17, self.noisy_outlines))
        p.end()


def get_swatch_hex(btn: QPushButton, fallback: str = "#FFFFFF") -> str:
    """Return hex color string preserving alpha (#AARRGGBB) when translucent."""
    c = getattr(btn, "_col", None)
    if not isinstance(c, QColor) or not c.isValid():
        c = QColor(fallback)
    return c.name(QColor.NameFormat.HexArgb) if c.alpha() < 255 else c.name()


def make_swatch_button(col_hex: str, parent: QWidget, on_change: Callable[[], None]) -> QPushButton:
    """Create a color-swatch QPushButton with ``set_swatch_color`` and live-update callback."""
    btn = QPushButton(parent)
    btn.setFixedSize(30, 22)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)

    def _set_col(hex_str: str, b: QPushButton = btn) -> None:
        c = QColor(hex_str)
        if not c.isValid():
            c = QColor("#FFFFFF")
        b._col = c  # type: ignore[attr-defined]
        bg_css = (
            f"rgba({c.red()}, {c.green()}, {c.blue()}, {c.alpha() / 255.0:.3f})"
            if c.alpha() < 255
            else c.name()
        )
        hex_lbl = c.name(QColor.NameFormat.HexArgb) if c.alpha() < 255 else c.name()
        b.setStyleSheet(f"background-color: {bg_css}; border: 1px solid #64748B; border-radius: 0px;")
        b.setToolTip(hex_lbl)

    btn.set_swatch_color = _set_col  # type: ignore[attr-defined]
    _set_col(col_hex)

    def _pick(_checked: bool = False, b: QPushButton = btn) -> None:
        dlg = QColorDialog(b._col, b.window() or parent)  # type: ignore[attr-defined]
        dlg.setOption(QColorDialog.ColorDialogOption.DontUseNativeDialog, True)
        dlg.setOption(QColorDialog.ColorDialogOption.ShowAlphaChannel, True)
        if dlg.exec() == QColorDialog.DialogCode.Accepted:
            c = dlg.selectedColor()
            if c.isValid():
                hex_val = c.name(QColor.NameFormat.HexArgb) if c.alpha() < 255 else c.name()
                b.set_swatch_color(hex_val)  # type: ignore[attr-defined]
                on_change()

    btn.clicked.connect(_pick)
    return btn


def make_layer_fx_icon(kind: str, size: int = 26) -> QIcon:
    """Create crisp vector icons for Layer Settings presets and tabs."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    s = float(size)
    cx, cy = s * 0.5, s * 0.5

    if kind == "sticker":
        p.setPen(QPen(QColor("#0F172A"), max(1.0, s * 0.05)))
        p.setBrush(QColor("#FFFFFF"))
        p.drawRoundedRect(QRectF(s * 0.12, s * 0.12, s * 0.76, s * 0.76), s * 0.22, s * 0.22)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#38BDF8"))
        p.drawRoundedRect(QRectF(s * 0.25, s * 0.25, s * 0.50, s * 0.50), s * 0.13, s * 0.13)
    elif kind == "neon":
        rg = QRadialGradient(cx, cy, s * 0.48)
        rg.setColorAt(0.0, QColor(224, 247, 250, 255))
        rg.setColorAt(0.35, QColor(56, 189, 248, 235))
        rg.setColorAt(0.70, QColor(56, 189, 248, 95))
        rg.setColorAt(1.0, QColor(56, 189, 248, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(rg)
        p.drawEllipse(QRectF(s * 0.04, s * 0.04, s * 0.92, s * 0.92))
        p.setPen(QPen(QColor("#FFFFFF"), max(1.2, s * 0.06)))
        p.setBrush(QColor("#0EA5E9"))
        p.drawEllipse(QRectF(s * 0.27, s * 0.27, s * 0.46, s * 0.46))
    elif kind == "rim":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#1E293B"))
        p.drawEllipse(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68))
        p.setPen(QPen(QColor("#FDE047"), max(1.8, s * 0.11), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(s * 0.15, s * 0.15, s * 0.70, s * 0.70), 35 * 16, 130 * 16)
    elif kind == "shadow":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(15, 23, 42, 165))
        p.drawRoundedRect(QRectF(s * 0.30, s * 0.30, s * 0.56, s * 0.56), s * 0.15, s * 0.15)
        p.setPen(QPen(QColor("#CBD5E1"), max(1.0, s * 0.05)))
        p.setBrush(QColor("#60A5FA"))
        p.drawRoundedRect(QRectF(s * 0.14, s * 0.14, s * 0.56, s * 0.56), s * 0.15, s * 0.15)
    elif kind == "gradient":
        lg = QLinearGradient(s * 0.14, s * 0.14, s * 0.86, s * 0.86)
        lg.setColorAt(0.0, QColor("#38BDF8"))
        lg.setColorAt(1.0, QColor("#8B5CF6"))
        p.setPen(QPen(QColor("#E2E8F0"), max(1.0, s * 0.04)))
        p.setBrush(lg)
        p.drawRoundedRect(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72), s * 0.16, s * 0.16)
    elif kind == "fill":
        p.setPen(QPen(QColor("#FFE4E6"), max(1.0, s * 0.05)))
        p.setBrush(QColor("#F43F5E"))
        p.drawEllipse(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68))
    elif kind == "reset":
        p.setPen(QPen(QColor("#94A3B8"), max(1.3, s * 0.08)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68))
        p.setPen(QPen(QColor("#F87171"), max(1.6, s * 0.09), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(s * 0.28, s * 0.72), QPointF(s * 0.72, s * 0.28))
    elif kind == "tab_fx":
        star = QPainterPath()
        star.moveTo(cx, s * 0.10)
        star.quadTo(cx, cy, s * 0.90, cy)
        star.quadTo(cx, cy, cx, s * 0.90)
        star.quadTo(cx, cy, s * 0.10, cy)
        star.quadTo(cx, cy, cx, s * 0.10)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FBBF24"))
        p.drawPath(star)
    elif kind == "tab_general":
        p.setPen(QPen(QColor("#94A3B8"), max(1.3, s * 0.09), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for ry, kx in ((0.30, 0.36), (0.52, 0.66), (0.74, 0.44)):
            p.drawLine(QPointF(s * 0.16, s * ry), QPointF(s * 0.84, s * ry))
            p.setBrush(QColor("#E2E8F0"))
            p.drawEllipse(QPointF(s * kx, s * ry), s * 0.10, s * 0.10)
    elif kind == "tab_shadows":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(15, 23, 42, 180))
        p.drawEllipse(QRectF(s * 0.34, s * 0.34, s * 0.52, s * 0.52))
        p.setPen(QPen(QColor("#CBD5E1"), max(1.1, s * 0.07)))
        p.setBrush(QColor("#94A3B8"))
        p.drawEllipse(QRectF(s * 0.14, s * 0.14, s * 0.52, s * 0.52))
    elif kind == "tab_motion":
        p.setPen(QPen(QColor("#60A5FA"), max(1.3, s * 0.08), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(s * 0.12, s * 0.35), QPointF(s * 0.44, s * 0.35))
        p.drawLine(QPointF(s * 0.08, s * 0.52), QPointF(s * 0.42, s * 0.52))
        p.drawLine(QPointF(s * 0.16, s * 0.69), QPointF(s * 0.46, s * 0.69))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#93C5FD"))
        p.drawEllipse(QRectF(s * 0.46, s * 0.24, s * 0.42, s * 0.52))
    elif kind == "tab_vectors":
        path = QPainterPath()
        path.moveTo(s * 0.18, s * 0.76)
        path.cubicTo(s * 0.22, s * 0.22, s * 0.78, s * 0.78, s * 0.82, s * 0.24)
        p.setPen(QPen(QColor("#34D399"), max(1.4, s * 0.09)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        for px, py in ((0.18, 0.76), (0.82, 0.24)):
            p.drawRect(QRectF(s * px - s * 0.09, s * py - s * 0.09, s * 0.18, s * 0.18))
    elif kind == "tab_3d":
        p.setPen(QPen(QColor("#A78BFA"), max(1.2, s * 0.08), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QColor(139, 92, 246, 55))
        poly = QPainterPath()
        poly.moveTo(cx, s * 0.12)
        poly.lineTo(s * 0.84, s * 0.30)
        poly.lineTo(s * 0.84, s * 0.70)
        poly.lineTo(cx, s * 0.88)
        poly.lineTo(s * 0.16, s * 0.70)
        poly.lineTo(s * 0.16, s * 0.30)
        poly.closeSubpath()
        p.drawPath(poly)
        p.drawLine(QPointF(s * 0.16, s * 0.30), QPointF(cx, s * 0.48))
        p.drawLine(QPointF(s * 0.84, s * 0.30), QPointF(cx, s * 0.48))
        p.drawLine(QPointF(cx, s * 0.48), QPointF(cx, s * 0.88))
    elif kind == "tab_masking":
        p.setPen(QPen(QColor("#CBD5E1"), max(1.1, s * 0.07)))
        p.setBrush(QColor("#334155"))
        p.drawRoundedRect(QRectF(s * 0.14, s * 0.18, s * 0.72, s * 0.64), s * 0.10, s * 0.10)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#F8FAFC"))
        p.drawEllipse(QRectF(s * 0.31, s * 0.31, s * 0.38, s * 0.38))
    elif kind == "fx_paper":
        p.fillRect(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72), QColor("#E7DFC8"))
        p.setPen(QPen(QColor("#A89F86"), max(0.9, s * 0.04)))
        for px, py in ((0.24, 0.28), (0.52, 0.24), (0.70, 0.42), (0.34, 0.56), (0.62, 0.68), (0.28, 0.74), (0.48, 0.44)):
            p.drawPoint(QPointF(s * px, s * py))
            p.drawLine(QPointF(s * px, s * py), QPointF(s * (px + 0.08), s * (py + 0.05)))
        p.setPen(QPen(QColor("#92866B"), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72))
    elif kind == "fx_canvas":
        p.fillRect(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72), QColor("#CBD5E1"))
        p.setPen(QPen(QColor("#64748B"), max(1.0, s * 0.05)))
        for k in (0.26, 0.42, 0.58, 0.74):
            p.drawLine(QPointF(s * 0.14, s * k), QPointF(s * 0.86, s * k))
            p.drawLine(QPointF(s * k, s * 0.14), QPointF(s * k, s * 0.86))
    elif kind == "fx_sketch":
        p.fillRect(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72), QColor("#F1EFE7"))
        p.setPen(QPen(QColor("#334155"), max(1.0, s * 0.055), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for d in (-0.20, -0.05, 0.10, 0.25):
            p.drawLine(QPointF(s * (0.24 + d), s * 0.74), QPointF(s * (0.56 + d), s * 0.26))
    elif kind == "fx_hatch":
        p.fillRect(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72), QColor("#EFE7D6"))
        p.setPen(QPen(QColor("#1E293B"), max(1.0, s * 0.05)))
        for d in (0.22, 0.38, 0.54, 0.70):
            p.drawLine(QPointF(s * 0.18, s * d), QPointF(s * d, s * 0.18))
            p.drawLine(QPointF(s * d, s * 0.82), QPointF(s * 0.82, s * d))
    elif kind == "fx_watercolor":
        g = QRadialGradient(QPointF(cx * 0.88, cy * 0.88), s * 0.44)
        g.setColorAt(0.0, QColor("#7DD3FC"))
        g.setColorAt(0.65, QColor("#38BDF8"))
        g.setColorAt(1.0, QColor("#0369A1"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawEllipse(QRectF(s * 0.14, s * 0.18, s * 0.56, s * 0.56))
        g2 = QRadialGradient(QPointF(s * 0.62, s * 0.58), s * 0.32)
        g2.setColorAt(0.0, QColor(244, 114, 182, 180))
        g2.setColorAt(1.0, QColor(190, 24, 93, 210))
        p.setBrush(g2)
        p.drawEllipse(QRectF(s * 0.34, s * 0.30, s * 0.52, s * 0.52))
    elif kind == "fx_oil":
        p.fillRect(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72), QColor("#1E3A8A"))
        p.setPen(QPen(QColor("#FBBF24"), max(2.2, s * 0.14), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(s * 0.24, s * 0.62), QPointF(s * 0.62, s * 0.26))
        p.setPen(QPen(QColor("#38BDF8"), max(2.0, s * 0.12), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(s * 0.34, s * 0.74), QPointF(s * 0.76, s * 0.38))
    elif kind == "fx_halftone":
        p.fillRect(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72), QColor("#FEF08A"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#0F172A"))
        for r_i, ry in enumerate((0.28, 0.50, 0.72)):
            for c_i, rx in enumerate((0.28, 0.50, 0.72)):
                rad = s * (0.045 + 0.022 * ((r_i + c_i) % 3))
                p.drawEllipse(QPointF(s * rx, s * ry), rad, rad)
    elif kind == "fx_charcoal":
        p.fillRect(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72), QColor("#475569"))
        p.setPen(QPen(QColor("#E2E8F0"), max(1.8, s * 0.11), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(s * 0.24, s * 0.36), QPointF(s * 0.76, s * 0.26))
        p.setPen(QPen(QColor("#0F172A"), max(1.8, s * 0.11), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(s * 0.22, s * 0.66), QPointF(s * 0.76, s * 0.56))
    elif kind == "fx_vintage":
        p.fillRect(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72), QColor("#C29B61"))
        p.setPen(QPen(QColor("#5C4020"), max(1.0, s * 0.06)))
        p.drawRect(QRectF(s * 0.22, s * 0.22, s * 0.56, s * 0.56))
        p.setPen(QPen(QColor(255, 245, 220, 170), 1.0))
        p.drawLine(QPointF(s * 0.36, s * 0.16), QPointF(s * 0.36, s * 0.84))
    elif kind == "fx_posterize":
        p.fillRect(QRectF(s * 0.14, s * 0.14, s * 0.36, s * 0.36), QColor("#F43F5E"))
        p.fillRect(QRectF(s * 0.50, s * 0.14, s * 0.36, s * 0.36), QColor("#FACC15"))
        p.fillRect(QRectF(s * 0.14, s * 0.50, s * 0.36, s * 0.36), QColor("#06B6D4"))
        p.fillRect(QRectF(s * 0.50, s * 0.50, s * 0.36, s * 0.36), QColor("#0F172A"))
    elif kind == "fx_stipple":
        p.fillRect(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72), QColor("#F8FAFC"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#0F172A"))
        for px, py in (
            (0.24, 0.26), (0.34, 0.22), (0.28, 0.38), (0.44, 0.34), (0.60, 0.26),
            (0.24, 0.54), (0.38, 0.50), (0.52, 0.48), (0.68, 0.42), (0.30, 0.68),
            (0.46, 0.64), (0.62, 0.60), (0.74, 0.70), (0.22, 0.76), (0.54, 0.76),
        ):
            p.drawEllipse(QPointF(s * px, s * py), max(1.0, s * 0.042), max(1.0, s * 0.042))
    elif kind == "fx_woodcut":
        p.fillRect(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72), QColor("#D6C3A5"))
        p.setPen(QPen(QColor("#2D1E12"), max(1.2, s * 0.07)))
        for ry in (0.28, 0.44, 0.60, 0.76):
            wp = QPainterPath()
            wp.moveTo(s * 0.16, s * ry)
            wp.quadTo(s * 0.38, s * (ry - 0.06), s * 0.50, s * ry)
            wp.quadTo(s * 0.64, s * (ry + 0.06), s * 0.84, s * ry)
            p.drawPath(wp)
    elif kind == "fx_pixel":
        cols = (("#38BDF8", "#0EA5E9", "#0369A1"), ("#0EA5E9", "#FACC15", "#0284C7"), ("#0369A1", "#0284C7", "#0F172A"))
        step = s * 0.24
        for r_i in range(3):
            for c_i in range(3):
                p.fillRect(QRectF(s * 0.14 + c_i * step, s * 0.14 + r_i * step, step, step), QColor(cols[r_i][c_i]))

    p.end()
    return QIcon(pm)


def apply_outline_fields(layer, enabled: bool, width: float, color_hex: str) -> None:
    """Single source of truth for applying shared Outline / Sticker Border fields."""
    layer.outline_enabled = bool(enabled)
    layer.outline_width = float(width)
    layer.outline_color = str(color_hex or "#FFFFFF")


def apply_colorize_fields(layer, enabled: bool, color_hex: str) -> None:
    """Single source of truth for applying shared Colorizing / Fill Overlay fields."""
    layer.fill_overlay_enabled = bool(enabled)
    layer.fill_overlay_color = str(color_hex or "#38BDF8")


def sync_outline_colorize_widgets(
    layer,
    *,
    out_chk,
    out_spin,
    out_swatch,
    col_chk,
    col_swatch,
    blur_spin=None,
) -> None:
    """Sync shared Outline, Colorize, and Blur controls in any tab from *layer*."""
    widgets = [w for w in (out_chk, out_spin, col_chk, blur_spin) if w is not None]
    for w in widgets:
        w.blockSignals(True)
    out_chk.setChecked(bool(getattr(layer, "outline_enabled", False)))
    out_spin.setValue(int(round(float(getattr(layer, "outline_width", 5.0)))) if isinstance(out_spin.value(), int) else float(getattr(layer, "outline_width", 5.0)))
    out_swatch.set_swatch_color(str(getattr(layer, "outline_color", "#FFFFFF")))
    col_chk.setChecked(bool(getattr(layer, "fill_overlay_enabled", False)))
    col_swatch.set_swatch_color(str(getattr(layer, "fill_overlay_color", "#38BDF8")))
    if blur_spin is not None:
        blur_spin.setValue(float(getattr(layer, "layer_blur", 0.0)))
    for w in widgets:
        w.blockSignals(False)
