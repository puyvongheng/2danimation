from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from src.core.model.layers import FilterLayer, ImageLayer, Layer, VideoLayer
from src.state.studio_state import StudioState
from src.ui.components.spinner import MathSpinBox
from src.ui.modern_icons import make_studio_icon


# (attr, label, icon_key, min_val, max_val)
COLOR_ADJUST_SPECS: list[tuple[str, str, str, int, int]] = [
    ("color_exposure", "Brightness", "brightness", -100, 100),
    ("color_contrast", "Contrast", "contrast", -100, 100),
    ("color_saturation", "Saturation", "saturation", -100, 100),
    ("color_brilliance", "Brilliance", "brilliance", -100, 100),
    ("color_sharpen", "Sharpen", "sharpen", 0, 100),
    ("color_clarity", "Clarity", "clarity", -100, 100),
    ("color_highlights", "Highlights", "highlights", -100, 100),
    ("color_shadows", "Shadows", "shadows", -100, 100),
    ("color_whites", "Whites", "whites", -100, 100),
    ("color_blacks", "Blacks", "blacks", -100, 100),
    ("color_temperature", "Temp", "temp", -100, 100),
    ("color_hue", "Hue", "hue", -100, 100),
    ("color_fade", "Fade", "fade", 0, 100),
    ("color_vignette", "Vignette", "vignette", -100, 100),
    ("color_grain", "Grain", "grain", 0, 100),
]

FACE_FILTER_SPECS: list[tuple[str, str, str, int, int]] = [
    ("face_smooth", "Smooth", "face_smooth", 0, 100),
    ("face_brighten", "Brighten", "face_brighten", 0, 100),
    ("displacement_strength", "Cloth", "cloth_displace", 0, 100),
]


class _CircularAdjustButton(QWidget):
    """CapCut-style circular dark icon button for Color Adjust / Customize tools."""

    clicked = Signal(int)

    def __init__(self, idx: int, label: str, icon_key: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.idx = idx
        self.label = label
        self.icon_key = icon_key
        self._selected = False
        self._active_dot = False
        self._hovered = False
        self.setFixedSize(66, 76)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_state(self, selected: bool, has_value: bool) -> None:
        self._selected = selected
        self._active_dot = has_value
        self.update()

    def enterEvent(self, _e) -> None:
        self._hovered = True
        self.update()

    def leaveEvent(self, _e) -> None:
        self._hovered = False
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.idx)

    def paintEvent(self, _e) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        cx, cy, r = self.width() * 0.5, 28.0, 22.0
        if light:
            ring_col = QColor("#2563EB") if self._selected else (QColor("#64748B") if self._hovered else QColor("#CBD5E1"))
            bg_col = QColor("#DBEAFE" if self._selected else ("#E2E8F0" if self._hovered else "#F1F5F9"))
            fg = QColor("#1D4ED8") if self._selected else QColor("#334155")
        else:
            ring_col = QColor("#38BDF8") if self._selected else (QColor("#64748B") if self._hovered else QColor("#334155"))
            bg_col = QColor("#1E3A5F" if self._selected else ("#2A303C" if self._hovered else "#1E222A"))
            fg = QColor("#FFFFFF") if self._selected else QColor("#D1D5DB")
        p.setBrush(QBrush(bg_col))
        p.setPen(QPen(ring_col, 1.8 if self._selected else 1.1))
        p.drawEllipse(QPointF(cx, cy), r, r)

        pen = QPen(fg, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)

        k = self.icon_key
        if k == "brightness":
            p.drawEllipse(QPointF(cx, cy), 5.5, 5.5)
            for a in range(8):
                ang = a * math.pi / 4.0
                p.drawLine(QPointF(cx + math.cos(ang) * 8.2, cy + math.sin(ang) * 8.2),
                           QPointF(cx + math.cos(ang) * 11.2, cy + math.sin(ang) * 11.2))
        elif k == "contrast":
            p.drawEllipse(QPointF(cx, cy), 9.0, 9.0)
            p.setBrush(QBrush(fg))
            p.drawPie(QRectF(cx - 9.0, cy - 9.0, 18.0, 18.0), -90 * 16, 180 * 16)
        elif k == "saturation":
            drop = QPainterPath(QPointF(cx, cy - 10.0))
            drop.cubicTo(QPointF(cx + 8.5, cy), QPointF(cx + 8.5, cy + 9.5), QPointF(cx, cy + 9.5))
            drop.cubicTo(QPointF(cx - 8.5, cy + 9.5), QPointF(cx - 8.5, cy), QPointF(cx, cy - 10.0))
            p.drawPath(drop)
        elif k == "brilliance":
            p.drawEllipse(QPointF(cx, cy), 6.0, 6.0)
            p.drawArc(QRectF(cx - 3.5, cy - 3.5, 7.0, 7.0), 30 * 16, 200 * 16)
            for a in range(8):
                ang = a * math.pi / 4.0
                p.drawLine(QPointF(cx + math.cos(ang) * 8.5, cy + math.sin(ang) * 8.5),
                           QPointF(cx + math.cos(ang) * 11.0, cy + math.sin(ang) * 11.0))
        elif k == "sharpen":
            tri = QPolygonF([QPointF(cx, cy - 9.5), QPointF(cx + 9.5, cy + 7.5), QPointF(cx - 9.5, cy + 7.5)])
            p.drawPolygon(tri)
        elif k == "clarity":
            tri = QPolygonF([QPointF(cx, cy - 9.5), QPointF(cx + 9.5, cy + 7.5), QPointF(cx - 9.5, cy + 7.5)])
            p.drawPolygon(tri)
            p.drawLine(QPointF(cx, cy - 9.0), QPointF(cx, cy + 7.5))
        elif k == "hsl":
            f = QFont("Segoe UI", 9)
            f.setBold(True)
            p.setFont(f)
            p.drawText(QRectF(cx - 18, cy - 10, 36, 20), Qt.AlignmentFlag.AlignCenter, "HSL")
        elif k == "highlights":
            p.drawEllipse(QPointF(cx, cy), 9.0, 9.0)
            p.drawArc(QRectF(cx - 5.5, cy - 5.5, 11.0, 11.0), 15 * 16, 85 * 16)
        elif k == "shadows":
            p.drawEllipse(QPointF(cx, cy), 9.0, 9.0)
            for dy in (-4.5, -1.5, 1.5, 4.5):
                p.drawLine(QPointF(cx, cy + dy), QPointF(cx + 7.5, cy + dy))
        elif k in ("whites", "blacks"):
            box = QRectF(cx - 9.5, cy - 7.0, 19.0, 14.0)
            p.drawRoundedRect(box, 2.0, 2.0)
            bars = [3, 5, 8, 11] if k == "whites" else [11, 8, 5, 3]
            for bi, bh in enumerate(bars):
                bx = box.left() + 3.5 + bi * 4.0
                p.drawLine(QPointF(bx, box.bottom() - 2.0), QPointF(bx, box.bottom() - 2.0 - bh * 0.85))
        elif k == "temp":
            p.drawRoundedRect(QRectF(cx - 2.8, cy - 10.0, 5.6, 13.0), 2.8, 2.8)
            p.drawEllipse(QPointF(cx, cy + 5.5), 4.8, 4.8)
            p.setBrush(QBrush(fg))
            p.drawEllipse(QPointF(cx, cy + 5.5), 2.2, 2.2)
        elif k == "hue":
            p.drawEllipse(QPointF(cx - 4.0, cy), 6.5, 6.5)
            p.drawEllipse(QPointF(cx + 4.0, cy), 6.5, 6.5)
        elif k == "fade":
            grad = QLinearGradient(cx, cy - 9.0, cx, cy + 9.0)
            grad.setColorAt(0.0, QColor(255, 255, 255, 35))
            grad.setColorAt(0.5, QColor(255, 255, 255, 130))
            grad.setColorAt(1.0, QColor(255, 255, 255, 235))
            p.setBrush(QBrush(grad))
            p.drawEllipse(QPointF(cx, cy), 9.0, 9.0)
        elif k == "vignette":
            p.setBrush(QBrush(fg))
            p.drawRoundedRect(QRectF(cx - 9.0, cy - 9.0, 18.0, 18.0), 3.0, 3.0)
            p.setBrush(QBrush(bg_col))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(cx, cy), 6.0, 6.0)
        elif k == "grain":
            p.drawEllipse(QPointF(cx, cy), 9.0, 9.0)
            p.setBrush(QBrush(fg))
            p.setPen(Qt.PenStyle.NoPen)
            for dx, dy in [(-3.5, -3.5), (0.0, -4.5), (3.5, -3.5), (-4.0, 0.5), (0.0, 0.0), (4.0, 0.5), (-2.5, 4.0), (2.5, 4.0)]:
                p.drawEllipse(QPointF(cx + dx, cy + dy), 1.2, 1.2)
        elif k == "face_smooth":
            # Smooth portrait face contour + soft cheek sparkle
            p.drawEllipse(QPointF(cx, cy), 8.2, 9.5)
            p.drawArc(QRectF(cx - 4.2, cy + 0.5, 8.4, 5.2), 205 * 16, 130 * 16)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(fg))
            p.drawEllipse(QPointF(cx - 3.0, cy - 2.0), 1.2, 1.2)
            p.drawEllipse(QPointF(cx + 3.0, cy - 2.0), 1.2, 1.2)
            # Small 4-point beauty sparkle at top-right
            sp = QPainterPath()
            sx, sy, sr = cx + 8.5, cy - 7.5, 3.6
            sp.moveTo(sx, sy - sr)
            sp.quadTo(sx, sy, sx + sr, sy)
            sp.quadTo(sx, sy, sx, sy + sr)
            sp.quadTo(sx, sy, sx - sr, sy)
            sp.quadTo(sx, sy, sx, sy - sr)
            p.setBrush(QBrush(QColor("#FBBF24")))
            p.drawPath(sp)
        elif k == "face_brighten":
            # Radiant glowing face / sparkle burst
            p.drawEllipse(QPointF(cx, cy), 6.2, 6.2)
            for a in range(6):
                ang = a * math.pi / 3.0
                p.drawLine(
                    QPointF(cx + math.cos(ang) * 8.4, cy + math.sin(ang) * 8.4),
                    QPointF(cx + math.cos(ang) * 11.2, cy + math.sin(ang) * 11.2),
                )
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor("#FDE047")))
            p.drawEllipse(QPointF(cx, cy), 2.5, 2.5)
        elif k == "cloth_displace":
            # Flowing wavy cloth / displacement ripple lines
            for dy in (-5.5, 0.0, 5.5):
                wp = QPainterPath()
                wp.moveTo(cx - 9.5, cy + dy)
                wp.cubicTo(cx - 4.5, cy + dy - 4.2, cx + 4.5, cy + dy + 4.2, cx + 9.5, cy + dy)
                p.drawPath(wp)

        # Indicator dot if adjusted != 0
        if self._active_dot:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor("#2563EB" if light else "#38BDF8")))
            p.drawEllipse(QPointF(cx + 15.0, cy - 15.0), 3.2, 3.2)

        # Label below circle
        lbl_sel = QColor("#2563EB") if light else QColor("#38BDF8")
        lbl_norm = QColor("#334155") if light else QColor("#CBD5E1")
        p.setPen(lbl_sel if self._selected else lbl_norm)
        lf = QFont("Segoe UI", 8)
        lf.setBold(self._selected)
        p.setFont(lf)
        p.drawText(QRectF(0.0, 53.0, self.width(), 20.0), Qt.AlignmentFlag.AlignCenter, self.label)
        p.end()


class ColorFxDialog(QDialog):
    """Non-modal studio dialog for CapCut-style Color Customize, LUT, Green Screen, and Face Filter."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._syncing = False
        self._active_idx: int = 0
        self._active_ff_idx: int = 0
        self.setWindowTitle("🎨 Color / Filter • Customize • LUT • Green Screen")
        self.setModal(False)
        self.resize(560, 640)

        root = QVBoxLayout(self)
        root.setSpacing(8)

        self._target_lbl = QLabel("Target: Auto Color / Filter Layer")
        self._target_lbl.setObjectName("ColorFxTarget")
        root.addWidget(self._target_lbl)

        # 1. CapCut-style Customize Circular Icon Strip + Active Slider
        cust_box = QGroupBox("🎨 Customize Color Adjust (ជ្រើស Icon ដើម្បីកែពណ៌)")
        cust_lay = QVBoxLayout(cust_box)
        cust_lay.setSpacing(6)

        lut_row = QHBoxLayout()
        lut_row.addWidget(QLabel("Color LUT:"))
        self._lut_cb = QComboBox()
        for lid, llbl in [
            ("none", "None (Original)"),
            ("warm_cinema", "Warm Cinema"),
            ("cool_teal", "Cool Teal & Orange"),
            ("vintage_film", "Vintage Film"),
            ("high_contrast", "High Contrast"),
            ("bw_noir", "B&W Noir"),
            ("anime_vivid", "Anime Vivid"),
        ]:
            self._lut_cb.addItem(llbl, lid)
        self._lut_cb.currentIndexChanged.connect(lambda _i: self._set_prop("color_lut", str(self._lut_cb.currentData() or "none")))
        cube_btn = QPushButton("Load .cube...")
        cube_btn.setIcon(make_studio_icon("file_import", size=13))
        cube_btn.setIconSize(QSize(13, 13))
        cube_btn.clicked.connect(self._load_cube_lut)
        lut_row.addWidget(self._lut_cb, 1)
        lut_row.addWidget(cube_btn)
        cust_lay.addLayout(lut_row)

        # Circular icon grid (2 rows x 8 cols, scrollable if resized)
        icon_scroll = QScrollArea()
        self._icon_scroll = icon_scroll
        icon_scroll.setWidgetResizable(True)
        icon_scroll.setFixedHeight(176)
        icon_host = QWidget()
        icon_host.setStyleSheet("background: transparent;")
        icon_grid = QGridLayout(icon_host)
        icon_grid.setContentsMargins(6, 6, 6, 6)
        icon_grid.setSpacing(4)

        self._adj_btns: list[_CircularAdjustButton] = []
        cols = 8
        for idx, (_attr, lbl, ikey, _lo, _hi) in enumerate(COLOR_ADJUST_SPECS):
            btn = _CircularAdjustButton(idx, lbl, ikey)
            btn.clicked.connect(self._select_adjust_idx)
            icon_grid.addWidget(btn, idx // cols, idx % cols)
            self._adj_btns.append(btn)
        icon_scroll.setWidget(icon_host)
        cust_lay.addWidget(icon_scroll)

        # Active adjustment slider + direct number input + Reset
        act_row = QHBoxLayout()
        self._active_name_lbl = QLabel("Brightness:")
        self._active_name_lbl.setObjectName("ColorFxField")
        self._active_name_lbl.setFixedWidth(78)
        self._active_sld = QSlider(Qt.Orientation.Horizontal)
        self._active_sld.setRange(-100, 100)
        self._active_sld.valueChanged.connect(self._on_active_slider)
        self._active_spin = MathSpinBox()
        self._active_spin.setRange(-100, 100)
        self._active_spin.setFixedWidth(68)
        self._active_spin.valueChanged.connect(self._on_active_spin)
        btn_rst_one = QPushButton("Reset")
        btn_rst_one.setIcon(make_studio_icon("reset", size=12))
        btn_rst_one.setIconSize(QSize(12, 12))
        btn_rst_one.setFixedWidth(68)
        btn_rst_one.clicked.connect(self._reset_active_adjust)
        act_row.addWidget(self._active_name_lbl)
        act_row.addWidget(self._active_sld, 1)
        act_row.addWidget(self._active_spin)
        act_row.addWidget(btn_rst_one)
        cust_lay.addLayout(act_row)
        root.addWidget(cust_box)

        # 2. Green Screen (Chroma Key)
        gs_box = QGroupBox("🟩 Green Screen (Chroma Key Removal)")
        gs_form = QFormLayout(gs_box)
        self._ck_chk = QCheckBox("Remove Green Screen (ដកផ្ទៃខៀវ/បៃតង)")
        self._ck_chk.toggled.connect(lambda v: self._set_prop("chroma_key_enabled", bool(v)))
        gs_form.addRow(self._ck_chk)

        ck_row = QHBoxLayout()
        self._ck_col_btn = QPushButton("#00B140")
        self._ck_col_btn.setFixedHeight(22)
        self._ck_col_btn.clicked.connect(self._pick_ck_color)
        ck_green = QPushButton("Green")
        ck_green.setIcon(make_studio_icon("color_tag", color="#22C55E", size=12))
        ck_green.setIconSize(QSize(12, 12))
        ck_green.setFixedHeight(22)
        ck_green.clicked.connect(lambda: self._apply_ck_color("#00B140"))
        ck_blue = QPushButton("Blue")
        ck_blue.setIcon(make_studio_icon("color_tag", color="#3B82F6", size=12))
        ck_blue.setIconSize(QSize(12, 12))
        ck_blue.setFixedHeight(22)
        ck_blue.clicked.connect(lambda: self._apply_ck_color("#0047BB"))
        ck_row.addWidget(self._ck_col_btn, 1)
        ck_row.addWidget(ck_green)
        ck_row.addWidget(ck_blue)
        gs_form.addRow("Key Color:", ck_row)

        self._tol_sld, self._tol_lbl = self._make_slider(2, 80, 28, lambda v: self._set_prop("chroma_key_tolerance", v / 100.0), "%")
        gs_form.addRow("Tolerance:", self._wrap_slider(self._tol_sld, self._tol_lbl))
        self._soft_sld, self._soft_lbl = self._make_slider(1, 50, 12, lambda v: self._set_prop("chroma_key_softness", v / 100.0), "%")
        gs_form.addRow("Softness:", self._wrap_slider(self._soft_sld, self._soft_lbl))
        root.addWidget(gs_box)

        # 3. Face Filter (Beauty) — CapCut-style circular icon strip + active slider
        ff_box = QGroupBox("Face Filter (ធ្វើឱ្យមុខម៉ដ្ឋ និងភ្លឺ)")
        ff_lay = QVBoxLayout(ff_box)
        ff_lay.setSpacing(6)

        ff_icon_row = QHBoxLayout()
        ff_icon_row.setSpacing(8)
        self._ff_btns: list[_CircularAdjustButton] = []
        for idx, (_attr, lbl, ikey, _lo, _hi) in enumerate(FACE_FILTER_SPECS):
            btn = _CircularAdjustButton(idx, lbl, ikey)
            btn.setToolTip(
                {
                    "face_smooth": "Face Smooth — Soften skin texture",
                    "face_brighten": "Face Brighten — Lift face brightness",
                    "cloth_displace": "Displace (Cloth) — Flowing cloth ripple effect",
                }.get(ikey, lbl)
            )
            btn.clicked.connect(self._select_ff_idx)
            ff_icon_row.addWidget(btn)
            self._ff_btns.append(btn)
        ff_icon_row.addStretch()
        ff_lay.addLayout(ff_icon_row)

        ff_act_row = QHBoxLayout()
        self._ff_name_lbl = QLabel("Smooth:")
        self._ff_name_lbl.setObjectName("ColorFxField")
        self._ff_name_lbl.setFixedWidth(78)
        self._ff_sld = QSlider(Qt.Orientation.Horizontal)
        self._ff_sld.setRange(0, 100)
        self._ff_sld.valueChanged.connect(self._on_ff_slider)
        self._ff_spin = MathSpinBox()
        self._ff_spin.setRange(0, 100)
        self._ff_spin.setSuffix("%")
        self._ff_spin.setFixedWidth(68)
        self._ff_spin.valueChanged.connect(self._on_ff_spin)
        btn_rst_ff = QPushButton("Reset")
        btn_rst_ff.setIcon(make_studio_icon("reset", size=12))
        btn_rst_ff.setIconSize(QSize(12, 12))
        btn_rst_ff.setFixedWidth(68)
        btn_rst_ff.clicked.connect(self._reset_active_ff)
        ff_act_row.addWidget(self._ff_name_lbl)
        ff_act_row.addWidget(self._ff_sld, 1)
        ff_act_row.addWidget(self._ff_spin)
        ff_act_row.addWidget(btn_rst_ff)
        ff_lay.addLayout(ff_act_row)
        root.addWidget(ff_box)

        bot = QHBoxLayout()
        new_flt_btn = QPushButton("+ New Filter Layer")
        new_flt_btn.setIcon(make_studio_icon("plus", size=13))
        new_flt_btn.setIconSize(QSize(13, 13))
        new_flt_btn.clicked.connect(self._create_filter_layer)
        reset_btn = QPushButton("Reset All")
        reset_btn.setIcon(make_studio_icon("reset", size=13))
        reset_btn.setIconSize(QSize(13, 13))
        reset_btn.clicked.connect(self._reset_all)
        close_btn = QPushButton("Close")
        close_btn.setIcon(make_studio_icon("check", size=13))
        close_btn.setIconSize(QSize(13, 13))
        close_btn.clicked.connect(self.close)
        bot.addWidget(new_flt_btn)
        bot.addWidget(reset_btn)
        bot.addStretch()
        bot.addWidget(close_btn)
        root.addLayout(bot)

        self._state.selection_changed.connect(self.sync_from_layer)
        self._state.document_changed.connect(self.sync_from_layer)
        self._state.frame_changed.connect(lambda _f: self.sync_from_layer())
        self.apply_theme_styles()
        self.sync_from_layer()

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode

        light = is_light_mode()
        accent = "#2563EB" if light else "#38BDF8"
        fg = "#0F172A" if light else "#E6EDF3"
        bdr = "#CBD5E1" if light else "#2A303C"
        sc_bg = "#FFFFFF" if light else "#14171D"
        self.setStyleSheet(
            f"QLabel {{ background: transparent; }}"
            f"QLabel#ColorFxTarget {{ font-weight: 700; color: {accent}; }}"
            f"QLabel#ColorFxField {{ font-weight: 700; color: {fg}; }}"
        )
        self._icon_scroll.setStyleSheet(
            f"QScrollArea {{ border: 1px solid {bdr}; border-radius: 0px; background: {sc_bg}; }}"
        )
        for btn in self._adj_btns:
            btn.update()
        for btn in self._ff_btns:
            btn.update()

    def _make_slider(self, lo: int, hi: int, val: int, cb, suffix: str) -> tuple[QSlider, QLabel]:
        sld = QSlider(Qt.Orientation.Horizontal)
        sld.setRange(lo, hi)
        sld.setValue(val)
        lbl = QLabel(f"{val}{suffix}")
        lbl.setFixedWidth(40)
        lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        sld.valueChanged.connect(lambda v: (lbl.setText(f"{v}{suffix}"), cb(v) if not self._syncing else None))
        return sld, lbl

    @staticmethod
    def _wrap_slider(sld: QSlider, lbl: QLabel) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(sld, 1)
        lay.addWidget(lbl)
        return w

    def _select_adjust_idx(self, idx: int) -> None:
        self._active_idx = max(0, min(len(COLOR_ADJUST_SPECS) - 1, idx))
        self.sync_from_layer()

    def _on_active_slider(self, v: int) -> None:
        if self._syncing:
            return
        self._active_spin.blockSignals(True)
        self._active_spin.setValue(v)
        self._active_spin.blockSignals(False)
        attr = COLOR_ADJUST_SPECS[self._active_idx][0]
        self._set_prop(attr, v / 100.0)
        self._refresh_button_states()

    def _on_active_spin(self, v: int) -> None:
        if self._syncing:
            return
        self._active_sld.blockSignals(True)
        self._active_sld.setValue(v)
        self._active_sld.blockSignals(False)
        attr = COLOR_ADJUST_SPECS[self._active_idx][0]
        self._set_prop(attr, v / 100.0)
        self._refresh_button_states()

    def _reset_active_adjust(self) -> None:
        self._active_sld.setValue(0)

    def _select_ff_idx(self, idx: int) -> None:
        self._active_ff_idx = max(0, min(len(FACE_FILTER_SPECS) - 1, idx))
        self.sync_from_layer()

    def _on_ff_slider(self, v: int) -> None:
        if self._syncing:
            return
        self._ff_spin.blockSignals(True)
        self._ff_spin.setValue(v)
        self._ff_spin.blockSignals(False)
        attr = FACE_FILTER_SPECS[self._active_ff_idx][0]
        self._set_prop(attr, v / 100.0)
        self._refresh_button_states()

    def _on_ff_spin(self, v: int) -> None:
        if self._syncing:
            return
        self._ff_sld.blockSignals(True)
        self._ff_sld.setValue(v)
        self._ff_sld.blockSignals(False)
        attr = FACE_FILTER_SPECS[self._active_ff_idx][0]
        self._set_prop(attr, v / 100.0)
        self._refresh_button_states()

    def _reset_active_ff(self) -> None:
        self._ff_sld.setValue(0)

    def _create_filter_layer(self) -> FilterLayer:
        n = sum(1 for l in self._state.doc.layers if isinstance(l, FilterLayer)) + 1
        flt = FilterLayer(name=f"🎨 Color / Filter {n}" if n > 1 else "🎨 Color / Filter")
        self._state.doc.layers.append(flt)
        self._state.select_layer(flt.id)
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()
        return flt

    def _target_layer(self) -> Layer | None:
        lyr = self._state.get_selected_layer()
        if isinstance(lyr, (VideoLayer, ImageLayer, FilterLayer)):
            return lyr
        for it in reversed(self._state.doc.layers):
            if isinstance(it, FilterLayer):
                return it
        for it in reversed(self._state.doc.layers):
            if isinstance(it, (VideoLayer, ImageLayer)):
                return it
        return None

    def _eval_attr(self, lyr: Layer, attr: str, default):
        trk = lyr.tracks.get(attr) if getattr(lyr, "tracks", None) else None
        if trk is not None and trk.keyframes:
            from src.core.interpolation.evaluator import evaluate_track
            return evaluate_track(trk, float(self._state.current_frame))
        return getattr(lyr, attr, default)

    def _refresh_button_states(self) -> None:
        lyr = self._target_layer()
        for idx, btn in enumerate(self._adj_btns):
            attr = COLOR_ADJUST_SPECS[idx][0]
            has_val = False
            if lyr is not None:
                has_val = abs(float(self._eval_attr(lyr, attr, 0.0))) > 0.005
            btn.set_state(idx == self._active_idx, has_val)
        for idx, btn in enumerate(self._ff_btns):
            attr = FACE_FILTER_SPECS[idx][0]
            has_val = False
            if lyr is not None:
                has_val = abs(float(self._eval_attr(lyr, attr, 0.0))) > 0.005
            btn.set_state(idx == self._active_ff_idx, has_val)

    def _set_prop(self, attr: str, value) -> None:
        if self._syncing:
            return
        lyr = self._target_layer()
        if lyr is None:
            lyr = self._create_filter_layer()
        f = int(self._state.current_frame)
        trk = lyr.tracks.get(attr)
        if f > 0 or (trk is not None and trk.keyframes):
            from src.core.model.keyframes import KeyframeTrack
            from src.core.model.types import InterpolationType
            defaults = {
                "chroma_key_enabled": False,
                "chroma_key_color": "#00B140",
                "chroma_key_tolerance": 0.28,
                "chroma_key_softness": 0.12,
                "color_lut": "none",
            }
            base_val = getattr(lyr, attr, defaults.get(attr, 0.0))
            if trk is None:
                trk = KeyframeTrack(attr, base_val)
                lyr.tracks[attr] = trk
            interp = (
                InterpolationType.STEP
                if attr in ("chroma_key_enabled", "chroma_key_color", "color_lut")
                else InterpolationType.SMOOTH
            )
            if f > 0 and not trk.keyframes:
                trk.set_keyframe(0, base_val, interp)
            trk.set_keyframe(f, value, interp)
            if f == 0:
                setattr(lyr, attr, value)
        else:
            setattr(lyr, attr, value)
        self._state.scene_dirty.emit()

    @staticmethod
    def _btn_contrast_style(hex_col: str, fallback: str = "#00B140") -> tuple[str, str]:
        qc = QColor(hex_col)
        if not qc.isValid():
            qc = QColor(fallback)
        lum = 0.299 * qc.red() + 0.587 * qc.green() + 0.114 * qc.blue()
        fg = "#111827" if lum > 140 else "#FFFFFF"
        return qc.name(), f"background: {qc.name()}; color: {fg}; font-weight: bold;"

    def _apply_ck_color(self, hex_col: str) -> None:
        norm, css = self._btn_contrast_style(hex_col)
        self._ck_col_btn.setText(norm)
        self._ck_col_btn.setStyleSheet(css)
        self._set_prop("chroma_key_color", norm)

    def _pick_ck_color(self) -> None:
        lyr = self._target_layer()
        cur = getattr(lyr, "chroma_key_color", "#00B140") if lyr else "#00B140"
        qc = QColor(cur)
        c = QColorDialog.getColor(qc if qc.isValid() else QColor("#00B140"), self, "Select Chroma Key Color")
        if c.isValid():
            self._apply_ck_color(c.name())

    def _load_cube_lut(self) -> None:
        p, _ = QFileDialog.getOpenFileName(self, "Select 3D LUT (.cube)", "", "3D LUT (*.cube)")
        if not p:
            return
        self._syncing = True
        idx = self._lut_cb.findData(p)
        if idx < 0:
            from pathlib import Path
            self._lut_cb.addItem(f"LUT: {Path(p).name}", p)
            idx = self._lut_cb.count() - 1
        self._lut_cb.setCurrentIndex(idx)
        self._syncing = False
        self._set_prop("color_lut", p)

    def _reset_all(self) -> None:
        lyr = self._target_layer()
        if lyr is None:
            return
        own_tx = self._state.begin_undo_transaction("Reset All Color / Filter FX")
        lyr.chroma_key_enabled = False
        lyr.chroma_key_color = "#00B140"
        lyr.chroma_key_tolerance = 0.28
        lyr.chroma_key_softness = 0.12
        lyr.face_smooth = 0.0
        lyr.face_brighten = 0.0
        lyr.displacement_strength = 0.0
        lyr.color_lut = "none"
        reset_keys = {
            "chroma_key_enabled", "chroma_key_color", "chroma_key_tolerance", "chroma_key_softness",
            "face_smooth", "face_brighten", "displacement_strength", "color_lut",
        }
        for attr, _lbl, _ik, _lo, _hi in COLOR_ADJUST_SPECS:
            setattr(lyr, attr, 0.0)
            reset_keys.add(attr)
        if getattr(lyr, "tracks", None):
            for k in reset_keys:
                lyr.tracks.pop(k, None)
        if own_tx:
            self._state.commit_undo_transaction()
        self.sync_from_layer()
        self._state.scene_dirty.emit()

    def sync_from_layer(self) -> None:
        lyr = self._target_layer()
        self._syncing = True
        try:
            attr, lbl, _ik, lo, hi = COLOR_ADJUST_SPECS[self._active_idx]
            self._active_name_lbl.setText(f"{lbl}:")
            self._active_sld.setRange(lo, hi)
            self._active_spin.setRange(lo, hi)

            ff_attr, ff_lbl, _ff_ik, ff_lo, ff_hi = FACE_FILTER_SPECS[self._active_ff_idx]
            self._ff_name_lbl.setText(f"{ff_lbl}:")
            self._ff_sld.setRange(ff_lo, ff_hi)
            self._ff_spin.setRange(ff_lo, ff_hi)

            if lyr is None:
                self._target_lbl.setText("Target: Auto Color / Filter Layer (Adjust any slider to create)")
                self._active_sld.setValue(0)
                self._active_spin.setValue(0)
                self._ff_sld.setValue(0)
                self._ff_spin.setValue(0)
                self._refresh_button_states()
                return

            self._target_lbl.setText(f"Target: {lyr.name} ({lyr.layer_type.value})")
            cur_v = int(round(float(self._eval_attr(lyr, attr, 0.0)) * 100))
            self._active_sld.setValue(cur_v)
            self._active_spin.setValue(cur_v)

            self._ck_chk.setChecked(bool(self._eval_attr(lyr, "chroma_key_enabled", False)))
            kc = str(self._eval_attr(lyr, "chroma_key_color", "#00B140"))
            norm_kc, kc_css = self._btn_contrast_style(kc)
            self._ck_col_btn.setText(norm_kc)
            self._ck_col_btn.setStyleSheet(kc_css)
            self._tol_sld.setValue(int(round(float(self._eval_attr(lyr, "chroma_key_tolerance", 0.28)) * 100)))
            self._soft_sld.setValue(int(round(float(self._eval_attr(lyr, "chroma_key_softness", 0.12)) * 100)))
            ff_v = int(round(float(self._eval_attr(lyr, ff_attr, 0.0)) * 100))
            self._ff_sld.setValue(ff_v)
            self._ff_spin.setValue(ff_v)
            lut = str(self._eval_attr(lyr, "color_lut", "none"))
            idx = self._lut_cb.findData(lut)
            if idx < 0 and lut not in ("none", ""):
                from pathlib import Path
                self._lut_cb.addItem(f"LUT: {Path(lut).name}", lut)
                idx = self._lut_cb.count() - 1
            self._lut_cb.setCurrentIndex(max(0, idx))
            self._refresh_button_states()
        finally:
            self._syncing = False
