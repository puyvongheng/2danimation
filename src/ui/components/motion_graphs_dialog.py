"""CapCut-style Visual Motion Graphs Picker & Custom Curve Editor for Keyframe-to-Keyframe Easing."""
from __future__ import annotations

import math
from typing import Callable

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QMouseEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from src.core.interpolation.evaluator import apply_easing, evaluate_custom_curve
from src.core.model.types import InterpolationType
from src.ui.components.selectable_card import SelectableCardBase

MOTION_GRAPH_PRESETS: list[tuple[InterpolationType, str]] = [
    (InterpolationType.LINEAR, "Linear"),
    (InterpolationType.SMOOTH, "Smooth"),
    (InterpolationType.EASE_IN, "Ease In"),
    (InterpolationType.EASE_OUT, "Ease Out"),
    (InterpolationType.EASE_IN_OUT, "Ease In-Out"),
    (InterpolationType.BACK_IN, "Anticipate"),
    (InterpolationType.BACK_OUT, "Overshoot"),
    (InterpolationType.BOUNCE_1, "Bounce 1"),
    (InterpolationType.BOUNCE_2, "Bounce 2"),
    (InterpolationType.BOUNCE_3, "Bounce 3"),
    (InterpolationType.BOUNCE_4, "Bounce 4"),
    (InterpolationType.BOUNCE_5, "Bounce 5"),
    (InterpolationType.BOUNCE_6, "Bounce 6"),
    (InterpolationType.BOUNCE, "Bounce Classic"),
    (InterpolationType.ELASTIC, "Elastic"),
    (InterpolationType.STAGGER, "Stagger"),
    (InterpolationType.NOISY, "Shake / Noisy"),
    (InterpolationType.STEP, "Step (Hold)"),
]


def sample_preset_to_control_points(mode: InterpolationType, max_pts: int = 9) -> list[tuple[float, float]]:
    """Sample an easing preset into editable control points (capturing peaks & valleys for Bounce/Elastic)."""
    n = 120
    vals = [apply_easing(i / float(n), mode) for i in range(n + 1)]
    extrema: list[tuple[float, float]] = [(0.0, 0.0)]
    for i in range(1, n):
        if (vals[i] >= vals[i - 1] and vals[i] > vals[i + 1]) or (vals[i] <= vals[i - 1] and vals[i] < vals[i + 1]):
            t_i = i / float(n)
            if t_i - extrema[-1][0] >= 0.055:
                extrema.append((round(t_i, 3), round(max(-0.35, min(1.35, vals[i])), 3)))
    extrema.append((1.0, 1.0))
    if len(extrema) >= 4:
        if len(extrema) > max_pts:
            # Keep endpoints and evenly spaced extrema
            inner = extrema[1:-1]
            step = max(1, len(inner) // (max_pts - 2))
            extrema = [extrema[0]] + inner[: (max_pts - 2) * step : step] + [extrema[-1]]
        return extrema
    # Smooth / Ease presets: 5 evenly spaced points
    return [(round(t, 3), round(max(-0.35, min(1.35, apply_easing(t, mode))), 3)) for t in (0.0, 0.25, 0.5, 0.75, 1.0)]


class _MotionGraphCard(SelectableCardBase):
    """Single theme-aware sharp card plotting an InterpolationType curve (CapCut Graphs style)."""

    def __init__(self, mode: InterpolationType, label: str, selected: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(mode, label, width=98, height=114, selected=selected, parent=parent)
        self.mode = mode

    def paintEvent(self, _event) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        box = QRectF(4.0, 4.0, self.width() - 8.0, 82.0)
        self.paint_card_frame(p, box)

        pad_x, pad_y = 12.0, 13.0
        plot = box.adjusted(pad_x, pad_y, -pad_x, -pad_y)
        grid_alpha = 110 if light else 70
        mid_alpha = 140 if light else 95
        p.setPen(QPen(QColor(100, 116, 139, grid_alpha) if light else QColor(148, 163, 184, grid_alpha), 1.0, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(box.left() + 4, plot.top() + plot.height() * 0.2), QPointF(box.right() - 4, plot.top() + plot.height() * 0.2))
        p.drawLine(QPointF(box.left() + 4, plot.top() + plot.height() * 0.8), QPointF(box.right() - 4, plot.top() + plot.height() * 0.8))
        p.setPen(QPen(QColor(100, 116, 139, mid_alpha) if light else QColor(148, 163, 184, mid_alpha), 1.0, Qt.PenStyle.SolidLine))
        p.drawLine(QPointF(box.left() + 4, plot.center().y()), QPointF(box.right() - 4, plot.center().y()))

        path = QPainterPath()
        n = 64
        for i in range(n + 1):
            t = i / float(n)
            v_vis = max(-0.18, min(1.18, apply_easing(t, self.mode)))
            x = plot.left() + t * plot.width()
            y = plot.bottom() - v_vis * plot.height()
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        p.setBrush(Qt.BrushStyle.NoBrush)
        curve_col = QColor("#1D4ED8" if self._selected else "#0F172A") if light else QColor("#FFFFFF")
        p.setPen(QPen(curve_col, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPath(path)

        self.paint_card_label(p, 90.0)
        p.end()


class CustomMotionGraphCanvas(QWidget):
    """CapCut-style interactive cyan easing graph with draggable black/white control points (+ / -)."""

    _Y_MIN = -0.35
    _Y_MAX = 1.35

    def __init__(
        self,
        initial_points: list[tuple[float, float]] | None = None,
        on_changed: Callable[[list[tuple[float, float]]], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setMinimumSize(420, 260)
        self.setMouseTracking(True)
        self._on_changed = on_changed
        self._points: list[tuple[float, float]] = (
            self._normalize(initial_points)
            if initial_points and len(initial_points) >= 2
            else [(0.0, 0.0), (0.5, 0.5), (1.0, 1.0)]
        )
        self._selected_idx: int = 1 if len(self._points) > 2 else 0
        self._drag_idx: int | None = None
        self._hover_idx: int | None = None

    @staticmethod
    def _normalize(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
        clean = sorted(((max(0.0, min(1.0, float(x))), max(-0.35, min(1.35, float(y)))) for x, y in pts), key=lambda p: p[0])
        if not clean:
            return [(0.0, 0.0), (0.5, 0.5), (1.0, 1.0)]
        clean[0] = (0.0, clean[0][1])
        clean[-1] = (1.0, clean[-1][1])
        return clean

    def points(self) -> list[tuple[float, float]]:
        return list(self._points)

    def set_points(self, pts: list[tuple[float, float]], emit: bool = True) -> None:
        self._points = self._normalize(pts)
        self._selected_idx = min(self._selected_idx, len(self._points) - 1)
        self.update()
        if emit and self._on_changed is not None:
            self._on_changed(list(self._points))

    def add_point(self, t_hint: float | None = None, v_hint: float | None = None) -> int:
        """Insert a new editable point on the curve and select it."""
        if t_hint is None:
            # Pick widest gap (or right after currently selected point)
            best_i = 0
            best_gap = -1.0
            for i in range(len(self._points) - 1):
                gap = self._points[i + 1][0] - self._points[i][0]
                if gap > best_gap:
                    best_gap = gap
                    best_i = i
            t_new = 0.5 * (self._points[best_i][0] + self._points[best_i + 1][0])
        else:
            t_new = max(0.02, min(0.98, float(t_hint)))
        v_new = evaluate_custom_curve(self._points, t_new) if v_hint is None else max(self._Y_MIN, min(self._Y_MAX, float(v_hint)))
        self._points.append((round(t_new, 4), round(v_new, 4)))
        self._points.sort(key=lambda p: p[0])
        self._selected_idx = min(
            range(len(self._points)),
            key=lambda idx: abs(self._points[idx][0] - t_new),
        )
        self.update()
        if self._on_changed is not None:
            self._on_changed(list(self._points))
        return self._selected_idx

    def remove_selected_point(self) -> bool:
        """Delete the currently selected interior point (endpoints t=0 and t=1 are preserved)."""
        if len(self._points) <= 2:
            return False
        idx = self._selected_idx
        if idx <= 0 or idx >= len(self._points) - 1:
            # Fallback: remove last interior point
            idx = len(self._points) - 2
        if 0 < idx < len(self._points) - 1:
            self._points.pop(idx)
            self._selected_idx = max(0, min(len(self._points) - 1, idx - 1))
            self.update()
            if self._on_changed is not None:
                self._on_changed(list(self._points))
            return True
        return False

    def _plot_rect(self) -> QRectF:
        return QRectF(26.0, 22.0, max(40.0, self.width() - 44.0), max(40.0, self.height() - 44.0))

    def _to_screen(self, t: float, v: float) -> QPointF:
        r = self._plot_rect()
        x = r.left() + max(0.0, min(1.0, t)) * r.width()
        # Map v=0 -> bottom of [0..1] band, v=1 -> top of [0..1] band, with margin for overshoot
        norm_y = (v - self._Y_MIN) / (self._Y_MAX - self._Y_MIN)
        y = r.bottom() - norm_y * r.height()
        return QPointF(x, y)

    def _from_screen(self, pos: QPointF) -> tuple[float, float]:
        r = self._plot_rect()
        t = (pos.x() - r.left()) / max(1.0, r.width())
        norm_y = (r.bottom() - pos.y()) / max(1.0, r.height())
        v = self._Y_MIN + norm_y * (self._Y_MAX - self._Y_MIN)
        return max(0.0, min(1.0, t)), max(self._Y_MIN, min(self._Y_MAX, v))

    def _hit_point(self, pos: QPointF) -> int | None:
        best_i: int | None = None
        best_d = 14.0
        for i, (t, v) in enumerate(self._points):
            sp = self._to_screen(t, v)
            d = math.hypot(pos.x() - sp.x(), pos.y() - sp.y())
            if d <= best_d:
                best_d = d
                best_i = i
        return best_i

    def paintEvent(self, _event) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.fillRect(self.rect(), QColor("#FFFFFF" if light else "#0E1116"))

        r = self._plot_rect()
        if light:
            p.setPen(QPen(QColor("#CBD5E1"), 1.0))
            p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        # Horizontal guide lines at 0.0, 0.25, 0.5, 0.75, 1.0
        for val, dashed in ((0.0, False), (0.25, True), (0.5, False), (0.75, True), (1.0, False)):
            y = self._to_screen(0.0, val).y()
            pen = QPen(
                QColor(100, 116, 139, 75 if dashed else 130) if light else QColor(148, 163, 184, 55 if dashed else 95),
                1.0,
                Qt.PenStyle.DashLine if dashed else Qt.PenStyle.SolidLine,
            )
            p.setPen(pen)
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))

        # Left vertical axis (CapCut style)
        y0 = self._to_screen(0.0, 0.0).y()
        y1 = self._to_screen(0.0, 1.0).y()
        p.setPen(QPen(QColor("#475569" if light else "#CBD5E1"), 1.6))
        p.drawLine(QPointF(r.left(), y1), QPointF(r.left(), y0))

        # Smooth easing spline
        path = QPainterPath()
        steps = 160
        for i in range(steps + 1):
            t = i / float(steps)
            v = evaluate_custom_curve(self._points, t)
            sp = self._to_screen(t, v)
            if i == 0:
                path.moveTo(sp)
            else:
                path.lineTo(sp)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#0284C7" if light else "#00D4E5"), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPath(path)

        # Control points
        for i, (t, v) in enumerate(self._points):
            sp = self._to_screen(t, v)
            is_sel = i == self._selected_idx
            is_hov = i == self._hover_idx
            if is_sel or is_hov:
                p.setPen(QPen(QColor("#0284C7" if light else "#00E5FF"), 2.0))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(sp, 10.5, 10.5)
            p.setBrush(QBrush(QColor("#FFFFFF" if light else "#0A0D12")))
            p.setPen(QPen(QColor("#0F172A" if light else "#FFFFFF"), 2.2))
            p.drawEllipse(sp, 7.2, 7.2)

        p.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        hit = self._hit_point(pos)
        if event.button() == Qt.MouseButton.RightButton:
            if hit is not None and 0 < hit < len(self._points) - 1:
                self._selected_idx = hit
                self.remove_selected_point()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            if hit is not None:
                self._selected_idx = hit
                self._drag_idx = hit
                self.update()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position()
            if self._hit_point(pos) is None:
                t, v = self._from_screen(pos)
                self.add_point(t, v)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        if self._drag_idx is not None:
            idx = self._drag_idx
            t, v = self._from_screen(pos)
            if idx == 0:
                t = 0.0
                v = 0.0
            elif idx == len(self._points) - 1:
                t = 1.0
                v = 1.0
            else:
                t_min = self._points[idx - 1][0] + 0.02
                t_max = self._points[idx + 1][0] - 0.02
                t = max(t_min, min(t_max, t))
            self._points[idx] = (round(t, 4), round(v, 4))
            self.update()
            if self._on_changed is not None:
                self._on_changed(list(self._points))
            return
        hov = self._hit_point(pos)
        if hov != self._hover_idx:
            self._hover_idx = hov
            self.setCursor(Qt.CursorShape.OpenHandCursor if hov is not None else Qt.CursorShape.CrossCursor)
            self.update()

    def mouseReleaseEvent(self, _event: QMouseEvent) -> None:
        self._drag_idx = None


class MotionGraphsDialog(QDialog):
    """Visual Motion Graphs picker + CapCut-style Custom Curve editor (+ / - points)."""

    def __init__(
        self,
        current_mode: InterpolationType = InterpolationType.SMOOTH,
        on_pick=None,
        span_info: tuple[int, int, str, int] | None = None,
        parent: QWidget | None = None,
        *,
        initial_custom_curve: list[tuple[float, float]] | None = None,
        on_custom_curve: Callable[[list[tuple[float, float]]], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._selected_mode = current_mode
        self._on_pick = on_pick
        self._on_custom_curve = on_custom_curve
        self.setWindowTitle("📈 Motion Graphs (ជ្រើសប្រភេទចលនាចន្លោះ Keyframe)")
        self.resize(685, 515)
        self._span_lbl: QLabel | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        if span_info is not None:
            sf, ef, target_name, fps = span_info
            dur_f = max(1, ef - sf)
            dur_s = dur_f / float(max(1, fps))
            self._span_lbl = QLabel(
                f"🎯 {target_name}    |    Start: Frame {sf}  →  End: Frame {ef}   ({dur_f}f / {dur_s:.2f}s)"
            )
            root.addWidget(self._span_lbl)

        from PySide6.QtCore import QSize
        from src.ui.modern_icons import make_studio_icon
        # Mode switcher: Presets vs Custom Curve
        tab_row = QHBoxLayout()
        tab_row.setSpacing(6)
        self._tab_presets_btn = QPushButton("Presets")
        self._tab_presets_btn.setIcon(make_studio_icon("graphs", size=13))
        self._tab_presets_btn.setIconSize(QSize(13, 13))
        self._tab_custom_btn = QPushButton("Custom Curve (+ / -)")
        self._tab_custom_btn.setIcon(make_studio_icon("smooth_curve", size=13))
        self._tab_custom_btn.setIconSize(QSize(13, 13))
        for b in (self._tab_presets_btn, self._tab_custom_btn):
            b.setCheckable(True)
            b.setFixedHeight(28)
            b.setStyleSheet(
                "QPushButton { background: #232732; color: #CBD5E1; border: 1px solid #353B48; border-radius: 0px; padding: 0px 14px; font-weight: 600; }"
                "QPushButton:checked { background: #16324A; color: #38BDF8; border-color: #38BDF8; }"
                "QPushButton:hover { border-color: #5EEAD4; }"
            )
        tab_row.addWidget(self._tab_presets_btn)
        tab_row.addWidget(self._tab_custom_btn)
        tab_row.addStretch()
        root.addLayout(tab_row)

        self._stack = QStackedWidget()

        # Page 0: Presets Grid
        page_presets = QWidget()
        p_lay = QVBoxLayout(page_presets)
        p_lay.setContentsMargins(0, 0, 0, 0)
        p_lay.setSpacing(6)
        self._presets_hdr = QLabel("ជ្រើសរើសប្រភេទ Motion Graph សម្រាប់ចន្លោះ Keyframe បច្ចុប្បន្ន (Click to Apply Live):")
        p_lay.addWidget(self._presets_hdr)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        grid_host = QWidget()
        grid = QGridLayout(grid_host)
        grid.setContentsMargins(2, 2, 2, 2)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)

        self._cards: list[_MotionGraphCard] = []
        cols = 6
        for idx, (mode, label) in enumerate(MOTION_GRAPH_PRESETS):
            card = _MotionGraphCard(mode, label, selected=(mode == current_mode))
            card.card_clicked.connect(self._select_mode)
            self._cards.append(card)
            grid.addWidget(card, idx // cols, idx % cols)
        scroll.setWidget(grid_host)
        p_lay.addWidget(scroll, 1)
        self._stack.addWidget(page_presets)

        # Page 1: CapCut-style Custom Curve Editor (+ / - / Drag / Reset)
        page_custom = QWidget()
        c_lay = QVBoxLayout(page_custom)
        c_lay.setContentsMargins(0, 0, 0, 0)
        c_lay.setSpacing(8)

        c_bar = QHBoxLayout()
        c_bar.setSpacing(6)
        btn_css = (
            "QPushButton { background: #232834; color: #E2E8F0; border: 1px solid #3B4252; "
            "border-radius: 0px; padding: 4px 10px; font-weight: 600; font-size: 11px; }"
            "QPushButton:hover { background: #2E3546; border-color: #00D4E5; color: #FFFFFF; }"
        )
        self._add_pt_btn = QPushButton("Add Point")
        self._add_pt_btn.setIcon(make_studio_icon("plus", size=12))
        self._add_pt_btn.setIconSize(QSize(12, 12))
        self._del_pt_btn = QPushButton("Delete Point")
        self._del_pt_btn.setIcon(make_studio_icon("trash", size=12))
        self._del_pt_btn.setIconSize(QSize(12, 12))
        self._from_preset_btn = QPushButton("Load Current Preset")
        self._from_preset_btn.setIcon(make_studio_icon("file_import", size=12))
        self._from_preset_btn.setIconSize(QSize(12, 12))
        self._reset_curve_btn = QPushButton("Reset")
        self._reset_curve_btn.setIcon(make_studio_icon("reset", size=12))
        self._reset_curve_btn.setIconSize(QSize(12, 12))
        for b in (self._add_pt_btn, self._del_pt_btn, self._from_preset_btn, self._reset_curve_btn):
            b.setStyleSheet(btn_css)
            c_bar.addWidget(b)
        c_bar.addStretch()
        c_lay.addLayout(c_bar)

        self._c_tip = QLabel("អូសចំណុចដើម្បីកែខ្សែកោង • Double-click ឬចុច 'Add Point' ដើម្បីបន្ថែម • Right-click ឬ 'Delete Point' ដើម្បីលុប")
        c_lay.addWidget(self._c_tip)

        init_pts = initial_custom_curve if (initial_custom_curve and len(initial_custom_curve) >= 2) else sample_preset_to_control_points(current_mode)
        self._custom_canvas = CustomMotionGraphCanvas(
            initial_points=init_pts,
            on_changed=self._handle_custom_changed,
        )
        c_lay.addWidget(self._custom_canvas, 1)
        self._stack.addWidget(page_custom)

        root.addWidget(self._stack, 1)

        # Wire custom editor actions
        self._add_pt_btn.clicked.connect(lambda: self._custom_canvas.add_point())
        self._del_pt_btn.clicked.connect(lambda: self._custom_canvas.remove_selected_point())
        self._from_preset_btn.clicked.connect(
            lambda: self._custom_canvas.set_points(sample_preset_to_control_points(self._selected_mode), emit=True)
        )
        self._reset_curve_btn.clicked.connect(
            lambda: self._custom_canvas.set_points([(0.0, 0.0), (0.5, 0.5), (1.0, 1.0)], emit=True)
        )
        self._tab_presets_btn.clicked.connect(lambda: self._switch_tab(0))
        self._tab_custom_btn.clicked.connect(lambda: self._switch_tab(1))

        bot = QHBoxLayout()
        self._status_lbl = QLabel(self._label_for(current_mode))
        self._status_lbl.setStyleSheet("color: #38BDF8; font-size: 11px; font-weight: 600;")
        bot.addWidget(self._status_lbl)
        bot.addStretch()
        done_btn = QPushButton("Done")
        done_btn.setIcon(make_studio_icon("check", color="#FFFFFF", size=13))
        done_btn.setIconSize(QSize(13, 13))
        done_btn.setFixedHeight(28)
        done_btn.setStyleSheet(
            "QPushButton { background: #2563EB; color: #FFFFFF; border: none; border-radius: 0px; padding: 0px 18px; font-weight: bold; }"
            "QPushButton:hover { background: #3B82F6; }"
        )
        done_btn.clicked.connect(self.accept)
        bot.addWidget(done_btn)
        root.addLayout(bot)

        # Open directly on Custom tab if keyframe already has a custom curve
        self.apply_theme_styles()
        self._switch_tab(1 if (initial_custom_curve and len(initial_custom_curve) >= 2) else 0)

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        bg = "#F1F5F9" if light else "#181B22"
        fg = "#0F172A" if light else "#E6EDF3"
        sub = "#475569" if light else "#94A3B8"
        tab_bg = "#FFFFFF" if light else "#232732"
        tab_fg = "#334155" if light else "#CBD5E1"
        tab_bd = "#CBD5E1" if light else "#353B48"
        tab_chk_bg = "#DBEAFE" if light else "#16324A"
        tab_chk_fg = "#0369A1" if light else "#38BDF8"
        tab_chk_bd = "#0284C7" if light else "#38BDF8"
        btn_bg = "#FFFFFF" if light else "#232834"
        btn_fg = "#0F172A" if light else "#E2E8F0"
        btn_bd = "#CBD5E1" if light else "#3B4252"
        btn_hov = "#E2E8F0" if light else "#2E3546"
        self.setStyleSheet(f"QDialog {{ background: {bg}; color: {fg}; }}")
        if self._span_lbl is not None:
            sp_fg = "#0F766E" if light else "#5EEAD4"
            sp_bg = "#CCFBF1" if light else "#13252A"
            sp_bd = "#5EEAD4" if light else "#2D4A48"
            self._span_lbl.setStyleSheet(
                f"font-size: 12px; font-weight: bold; color: {sp_fg}; "
                f"background: {sp_bg}; border: 1px solid {sp_bd}; border-radius: 0px; padding: 6px 10px;"
            )
        tab_css = (
            f"QPushButton {{ background: {tab_bg}; color: {tab_fg}; border: 1px solid {tab_bd}; border-radius: 0px; padding: 0px 14px; font-weight: 600; }}"
            f"QPushButton:checked {{ background: {tab_chk_bg}; color: {tab_chk_fg}; border-color: {tab_chk_bd}; }}"
            f"QPushButton:hover {{ border-color: {tab_chk_bd}; }}"
        )
        for b in (self._tab_presets_btn, self._tab_custom_btn):
            b.setStyleSheet(tab_css)
        btn_css = (
            f"QPushButton {{ background: {btn_bg}; color: {btn_fg}; border: 1px solid {btn_bd}; "
            "border-radius: 0px; padding: 4px 10px; font-weight: 600; font-size: 11px; }"
            f"QPushButton:hover {{ background: {btn_hov}; border-color: {tab_chk_bd}; }}"
        )
        for b in (self._add_pt_btn, self._del_pt_btn, self._from_preset_btn, self._reset_curve_btn):
            b.setStyleSheet(btn_css)
        self._presets_hdr.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {sub}; background: transparent;")
        self._c_tip.setStyleSheet(f"font-size: 11px; color: {sub}; background: transparent;")
        self._status_lbl.setStyleSheet(f"color: {'#0369A1' if light else '#38BDF8'}; font-size: 11px; font-weight: 600; background: transparent;")
        for c in self._cards:
            c.update()
        self._custom_canvas.update()

    def _switch_tab(self, idx: int) -> None:
        self._stack.setCurrentIndex(idx)
        self._tab_presets_btn.setChecked(idx == 0)
        self._tab_custom_btn.setChecked(idx == 1)
        if idx == 1:
            self._status_lbl.setText(f"Custom Curve ({len(self._custom_canvas.points())} points)")
        else:
            self._status_lbl.setText(self._label_for(self._selected_mode))

    def _handle_custom_changed(self, pts: list[tuple[float, float]]) -> None:
        self._status_lbl.setText(f"Custom Curve ({len(pts)} points)")
        if self._on_custom_curve is not None:
            self._on_custom_curve(pts)

    @staticmethod
    def _label_for(mode: InterpolationType) -> str:
        for m, lbl in MOTION_GRAPH_PRESETS:
            if m == mode:
                return f"Selected: {lbl}"
        return f"Selected: {mode.value}"

    def _select_mode(self, mode: InterpolationType) -> None:
        self._selected_mode = mode
        for c in self._cards:
            c.set_selected(c.mode == mode)
        self._status_lbl.setText(self._label_for(mode))
        self._custom_canvas.set_points(sample_preset_to_control_points(mode), emit=False)
        if self._on_pick is not None:
            self._on_pick(mode)

    @property
    def selected_mode(self) -> InterpolationType:
        return self._selected_mode
