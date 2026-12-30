"""Modern CapCut-style Layer Animation Motion Presets Dialog (In / Out / Loop)."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QDialog,
    QDoubleSpinBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.core.interpolation.evaluator import evaluate_layer_transform
from src.core.model.types import InterpolationType
from src.state.studio_state import StudioState
from src.ui.components.selectable_card import SelectableCardBase


IN_PRESETS: list[tuple[str, str, str]] = [
    ("fade_in", "Fade In", "fade"),
    ("pop_in", "Pop Bounce", "pop"),
    ("slide_left", "Slide Left", "slide_l"),
    ("slide_right", "Slide Right", "slide_r"),
    ("slide_up", "Slide Up", "slide_u"),
    ("slide_down", "Slide Down", "slide_d"),
    ("zoom_in", "Zoom In", "zoom_in"),
    ("spin_in", "Spin In", "spin"),
]

OUT_PRESETS: list[tuple[str, str, str]] = [
    ("fade_out", "Fade Out", "fade"),
    ("pop_out", "Pop Out", "pop"),
    ("slide_left_out", "Exit Left", "slide_l"),
    ("slide_right_out", "Exit Right", "slide_r"),
    ("zoom_out", "Zoom Out", "zoom_out"),
    ("spin_out", "Spin Out", "spin"),
]

LOOP_PRESETS: list[tuple[str, str, str]] = [
    ("loop_float", "Float (អណ្ដែត)", "float"),
    ("loop_pulse", "Pulse (លោតបេះដូង)", "pulse"),
    ("loop_swing", "Swing (យោល)", "swing"),
    ("loop_shake", "Shake (ញ័រ)", "shake"),
    ("loop_spin", "Spin 360° (វិលជុំ)", "spin"),
    ("loop_jump", "Jump (លោត)", "jump"),
]


class _MotionPresetCard(SelectableCardBase):
    """Dark rounded modern animation preset card with crisp minimalist vector icon."""

    def __init__(self, pid: str, label: str, icon_key: str, parent: QWidget | None = None) -> None:
        super().__init__(pid, label, width=112, height=92, parent=parent)
        self.pid = pid
        self.icon_key = icon_key

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        card = QRectF(4.0, 4.0, self.width() - 8.0, 62.0)
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        self.paint_card_frame(p, card, radius=0.0)

        cx, cy = card.center().x(), card.center().y()
        if light:
            fg = QColor("#1E3A8A") if (self._selected or self._hovered) else QColor("#334155")
            acc = QColor("#0284C7")
            fade_rgb = (15, 23, 42)
        else:
            fg = QColor("#FFFFFF") if (self._selected or self._hovered) else QColor("#CBD5E1")
            acc = QColor("#38BDF8")
            fade_rgb = (255, 255, 255)
        p.setPen(QPen(fg, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)

        k = self.icon_key
        if k == "fade":
            for i, a in enumerate((60, 140, 235)):
                p.setBrush(QBrush(QColor(*fade_rgb, a)))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRect(QRectF(cx - 16 + i * 11, cy - 10, 9, 20))
        elif k == "pop":
            p.drawEllipse(QPointF(cx, cy), 9.0, 9.0)
            p.setPen(QPen(acc, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            for a in range(6):
                ang = a * math.pi / 3.0
                p.drawLine(QPointF(cx + math.cos(ang) * 12, cy + math.sin(ang) * 12),
                           QPointF(cx + math.cos(ang) * 16, cy + math.sin(ang) * 16))
        elif k in ("slide_l", "slide_r", "slide_u", "slide_d"):
            p.drawRoundedRect(QRectF(cx - 8, cy - 8, 16, 16), 3.0, 3.0)
            p.setPen(QPen(acc, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            if k == "slide_l":
                p.drawLine(QPointF(cx + 16, cy), QPointF(cx - 16, cy))
                p.drawLine(QPointF(cx - 11, cy - 4), QPointF(cx - 16, cy))
                p.drawLine(QPointF(cx - 11, cy + 4), QPointF(cx - 16, cy))
            elif k == "slide_r":
                p.drawLine(QPointF(cx - 16, cy), QPointF(cx + 16, cy))
                p.drawLine(QPointF(cx + 11, cy - 4), QPointF(cx + 16, cy))
                p.drawLine(QPointF(cx + 11, cy + 4), QPointF(cx + 16, cy))
            elif k == "slide_u":
                p.drawLine(QPointF(cx, cy + 15), QPointF(cx, cy - 15))
                p.drawLine(QPointF(cx - 4, cy - 10), QPointF(cx, cy - 15))
                p.drawLine(QPointF(cx + 4, cy - 10), QPointF(cx, cy - 15))
            else:
                p.drawLine(QPointF(cx, cy - 15), QPointF(cx, cy + 15))
                p.drawLine(QPointF(cx - 4, cy + 10), QPointF(cx, cy + 15))
                p.drawLine(QPointF(cx + 4, cy + 10), QPointF(cx, cy + 15))
        elif k in ("zoom_in", "zoom_out"):
            p.drawRoundedRect(QRectF(cx - 13, cy - 10, 26, 20), 3.0, 3.0)
            p.setPen(QPen(acc, 1.6))
            p.drawRoundedRect(QRectF(cx - 6, cy - 5, 12, 10), 2.0, 2.0)
        elif k == "spin":
            p.drawArc(QRectF(cx - 11, cy - 11, 22, 22), 30 * 16, 280 * 16)
            p.setPen(QPen(acc, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(cx + 9, cy - 7), QPointF(cx + 11, cy - 12))
            p.drawLine(QPointF(cx + 9, cy - 7), QPointF(cx + 4, cy - 8))
        elif k == "float":
            path = QPainterPath(QPointF(cx - 16, cy + 2))
            path.cubicTo(QPointF(cx - 8, cy - 12), QPointF(cx + 8, cy + 12), QPointF(cx + 16, cy - 2))
            p.setPen(QPen(acc, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(path)
        elif k == "pulse":
            path = QPainterPath(QPointF(cx - 16, cy))
            path.lineTo(QPointF(cx - 8, cy))
            path.lineTo(QPointF(cx - 3, cy - 11))
            path.lineTo(QPointF(cx + 3, cy + 11))
            path.lineTo(QPointF(cx + 8, cy))
            path.lineTo(QPointF(cx + 16, cy))
            p.setPen(QPen(QColor("#F43F5E"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPath(path)
        elif k == "swing":
            p.drawLine(QPointF(cx, cy - 12), QPointF(cx + 10, cy + 6))
            p.setBrush(QBrush(acc))
            p.drawEllipse(QPointF(cx + 10, cy + 6), 4.0, 4.0)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(fg, 1.2, Qt.PenStyle.DashLine))
            p.drawArc(QRectF(cx - 14, cy - 12, 28, 26), 210 * 16, 120 * 16)
        elif k == "shake":
            zp = QPainterPath(QPointF(cx - 14, cy))
            for i, dy in enumerate((-7, 7, -6, 6, 0)):
                zp.lineTo(QPointF(cx - 9 + i * 6, cy + dy))
            p.setPen(QPen(QColor("#FACC15"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPath(zp)
        elif k == "jump":
            path = QPainterPath(QPointF(cx - 15, cy + 10))
            path.quadTo(QPointF(cx - 6, cy - 14), QPointF(cx + 2, cy + 10))
            path.quadTo(QPointF(cx + 9, cy - 4), QPointF(cx + 16, cy + 10))
            p.setPen(QPen(acc, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(path)

        self.paint_card_label(p, 69.0)
        p.end()


def apply_layer_motion_preset(state: StudioState, preset_id: str, duration_sec: float = 0.8) -> bool:
    """Write editable In / Out / Loop keyframes onto the selected Layer starting at current_frame."""
    lyr = state.get_selected_layer()
    if lyr is None:
        return False
    fps = max(1, int(getattr(state.doc, "fps", 24) or 24))
    dur_f = max(4, int(round(max(0.15, float(duration_sec)) * fps)))
    f0 = max(1, int(state.current_frame)) if int(state.current_frame) > 0 else 1
    f1 = f0 + dur_f
    tf = evaluate_layer_transform(lyr, float(f0))
    bx, by, bsx, bsy, brot, bop = tf.x, tf.y, tf.scale_x, tf.scale_y, tf.rotation, tf.opacity

    own_tx = state.begin_undo_transaction(f"Motion Preset: {preset_id}")
    tr_x = lyr.tracks["x"]
    tr_y = lyr.tracks["y"]
    tr_sx = lyr.tracks["scale_x"]
    tr_sy = lyr.tracks["scale_y"]
    tr_rot = lyr.tracks["rotation"]
    tr_op = lyr.tracks["opacity"]

    if preset_id == "fade_in":
        tr_op.set_keyframe(f0, 0.0, InterpolationType.SMOOTH)
        tr_op.set_keyframe(f1, max(0.05, bop), InterpolationType.SMOOTH)
    elif preset_id == "fade_out":
        tr_op.set_keyframe(f0, max(0.05, bop), InterpolationType.SMOOTH)
        tr_op.set_keyframe(f1, 0.0, InterpolationType.SMOOTH)
    elif preset_id == "pop_in":
        tr_sx.set_keyframe(f0, 0.05, InterpolationType.BACK_OUT)
        tr_sy.set_keyframe(f0, 0.05, InterpolationType.BACK_OUT)
        tr_sx.set_keyframe(f1, bsx, InterpolationType.SMOOTH)
        tr_sy.set_keyframe(f1, bsy, InterpolationType.SMOOTH)
    elif preset_id == "pop_out":
        tr_sx.set_keyframe(f0, bsx, InterpolationType.BACK_IN)
        tr_sy.set_keyframe(f0, bsy, InterpolationType.BACK_IN)
        tr_sx.set_keyframe(f1, 0.01, InterpolationType.SMOOTH)
        tr_sy.set_keyframe(f1, 0.01, InterpolationType.SMOOTH)
    elif preset_id == "slide_left":
        tr_x.set_keyframe(f0, bx + 260.0, InterpolationType.EASE_OUT)
        tr_x.set_keyframe(f1, bx, InterpolationType.SMOOTH)
    elif preset_id == "slide_right":
        tr_x.set_keyframe(f0, bx - 260.0, InterpolationType.EASE_OUT)
        tr_x.set_keyframe(f1, bx, InterpolationType.SMOOTH)
    elif preset_id == "slide_up":
        tr_y.set_keyframe(f0, by + 220.0, InterpolationType.EASE_OUT)
        tr_y.set_keyframe(f1, by, InterpolationType.SMOOTH)
    elif preset_id == "slide_down":
        tr_y.set_keyframe(f0, by - 220.0, InterpolationType.EASE_OUT)
        tr_y.set_keyframe(f1, by, InterpolationType.SMOOTH)
    elif preset_id == "slide_left_out":
        tr_x.set_keyframe(f0, bx, InterpolationType.EASE_IN)
        tr_x.set_keyframe(f1, bx - 260.0, InterpolationType.SMOOTH)
    elif preset_id == "slide_right_out":
        tr_x.set_keyframe(f0, bx, InterpolationType.EASE_IN)
        tr_x.set_keyframe(f1, bx + 260.0, InterpolationType.SMOOTH)
    elif preset_id == "zoom_in":
        tr_sx.set_keyframe(f0, bsx * 0.25, InterpolationType.EASE_OUT)
        tr_sy.set_keyframe(f0, bsy * 0.25, InterpolationType.EASE_OUT)
        tr_sx.set_keyframe(f1, bsx, InterpolationType.SMOOTH)
        tr_sy.set_keyframe(f1, bsy, InterpolationType.SMOOTH)
    elif preset_id == "zoom_out":
        tr_sx.set_keyframe(f0, bsx, InterpolationType.EASE_IN)
        tr_sy.set_keyframe(f0, bsy, InterpolationType.EASE_IN)
        tr_sx.set_keyframe(f1, bsx * 0.15, InterpolationType.SMOOTH)
        tr_sy.set_keyframe(f1, bsy * 0.15, InterpolationType.SMOOTH)
    elif preset_id == "spin_in":
        tr_rot.set_keyframe(f0, brot - 360.0, InterpolationType.EASE_OUT)
        tr_rot.set_keyframe(f1, brot, InterpolationType.SMOOTH)
        tr_sx.set_keyframe(f0, 0.1, InterpolationType.EASE_OUT)
        tr_sy.set_keyframe(f0, 0.1, InterpolationType.EASE_OUT)
        tr_sx.set_keyframe(f1, bsx, InterpolationType.SMOOTH)
        tr_sy.set_keyframe(f1, bsy, InterpolationType.SMOOTH)
    elif preset_id == "spin_out":
        tr_rot.set_keyframe(f0, brot, InterpolationType.EASE_IN)
        tr_rot.set_keyframe(f1, brot + 360.0, InterpolationType.SMOOTH)
        tr_op.set_keyframe(f0, max(0.05, bop), InterpolationType.EASE_IN)
        tr_op.set_keyframe(f1, 0.0, InterpolationType.SMOOTH)
    elif preset_id == "loop_float":
        fm = f0 + dur_f // 2
        tr_y.set_keyframe(f0, by, InterpolationType.SMOOTH)
        tr_y.set_keyframe(fm, by - 26.0, InterpolationType.SMOOTH)
        kf = tr_y.set_keyframe(f1, by, InterpolationType.CYCLE)
        kf.cycle_mode, kf.cycle_target = "absolute", f0
    elif preset_id == "loop_pulse":
        fm = f0 + dur_f // 2
        for tr_s, bs in ((tr_sx, bsx), (tr_sy, bsy)):
            tr_s.set_keyframe(f0, bs, InterpolationType.SMOOTH)
            tr_s.set_keyframe(fm, bs * 1.16, InterpolationType.SMOOTH)
            kf = tr_s.set_keyframe(f1, bs, InterpolationType.CYCLE)
            kf.cycle_mode, kf.cycle_target = "absolute", f0
    elif preset_id == "loop_swing":
        q1, q3 = f0 + dur_f // 4, f0 + (3 * dur_f) // 4
        tr_rot.set_keyframe(f0, brot, InterpolationType.SMOOTH)
        tr_rot.set_keyframe(q1, brot + 14.0, InterpolationType.SMOOTH)
        tr_rot.set_keyframe(q3, brot - 14.0, InterpolationType.SMOOTH)
        kf = tr_rot.set_keyframe(f1, brot, InterpolationType.CYCLE)
        kf.cycle_mode, kf.cycle_target = "absolute", f0
    elif preset_id == "loop_shake":
        step = max(2, dur_f // 6)
        for i, dx in enumerate((0.0, -10.0, 10.0, -8.0, 8.0, -5.0, 0.0)):
            fi = f0 + i * step
            mode = InterpolationType.CYCLE if i == 6 else InterpolationType.LINEAR
            kf = tr_x.set_keyframe(fi, bx + dx, mode)
            if i == 6:
                kf.cycle_mode, kf.cycle_target = "absolute", f0
    elif preset_id == "loop_spin":
        tr_rot.set_keyframe(f0, brot, InterpolationType.LINEAR)
        kf = tr_rot.set_keyframe(f1, brot + 360.0, InterpolationType.CYCLE)
        kf.cycle_mode, kf.cycle_target, kf.cycle_additive = "absolute", f0, True
    elif preset_id == "loop_jump":
        fm = f0 + dur_f // 2
        tr_y.set_keyframe(f0, by, InterpolationType.EASE_OUT)
        tr_y.set_keyframe(fm, by - 55.0, InterpolationType.EASE_IN)
        kf = tr_y.set_keyframe(f1, by, InterpolationType.CYCLE)
        kf.cycle_mode, kf.cycle_target = "absolute", f0

    if own_tx:
        state.commit_undo_transaction()
    state.scene_dirty.emit()
    return True


class LayerMotionDialog(QDialog):
    """CapCut-style Layer Animation Motion dialog (In / Out / Loop presets)."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._cards: dict[str, _MotionPresetCard] = {}
        lyr = state.get_selected_layer()
        lname = lyr.name if lyr is not None else "No Layer"
        self.setWindowTitle(f"Layer Animation Motion — {lname}")
        self.resize(520, 380)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        top = QHBoxLayout()
        lbl_t = QLabel(f"Target: {lname}")
        lbl_t.setObjectName("MotionTargetLbl")
        top.addWidget(lbl_t)
        top.addStretch()
        top.addWidget(QLabel("Duration:"))
        self._dur_sp = QDoubleSpinBox()
        self._dur_sp.setRange(0.2, 5.0)
        self._dur_sp.setSingleStep(0.1)
        self._dur_sp.setValue(0.8)
        self._dur_sp.setSuffix(" s")
        self._dur_sp.setFixedWidth(74)
        top.addWidget(self._dur_sp)
        root.addLayout(top)

        tabs = QTabWidget()
        for tab_title, items in [
            ("📥 In (ចូល)", IN_PRESETS),
            ("📤 Out (ចេញ)", OUT_PRESETS),
            ("🔁 Loop / Combo (ដដែលៗ)", LOOP_PRESETS),
        ]:
            page = QWidget()
            grid = QGridLayout(page)
            grid.setSpacing(8)
            cols = 4
            for idx, (pid, lbl, ik) in enumerate(items):
                card = _MotionPresetCard(pid, lbl, ik)
                card.card_clicked.connect(self._apply_preset)
                grid.addWidget(card, idx // cols, idx % cols)
                self._cards[pid] = card
            tabs.addTab(page, tab_title)
        root.addWidget(tabs, 1)

        foot = QHBoxLayout()
        self._info_lbl = QLabel("Click any motion card to apply keyframes starting at current frame.")
        self._info_lbl.setObjectName("MotionInfoLbl")
        foot.addWidget(self._info_lbl)
        foot.addStretch()
        from PySide6.QtCore import QSize
        from src.ui.modern_icons import make_studio_icon
        btn_done = QPushButton("Done")
        btn_done.setIcon(make_studio_icon("check", color="#FFFFFF", size=13))
        btn_done.setIconSize(QSize(13, 13))
        btn_done.setStyleSheet(
            "QPushButton { background: #2563EB; color: #FFFFFF; font-weight: bold; padding: 4px 16px; border-radius: 0px; }"
            "QPushButton:hover { background: #3B82F6; }"
        )
        btn_done.clicked.connect(self.accept)
        foot.addWidget(btn_done)
        root.addLayout(foot)
        self.apply_theme_styles()

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode

        light = is_light_mode()
        bg = "#F8FAFC" if light else "#161920"
        fg = "#0F172A" if light else "#E6EDF3"
        acc = "#0369A1" if light else "#5EEAD4"
        muted = "#475569" if light else "#94A3B8"
        self.setStyleSheet(
            f"QDialog {{ background: {bg}; color: {fg}; }}"
            "QLabel { background: transparent; }"
            f"QLabel#MotionTargetLbl {{ font-weight: 700; color: {acc}; }}"
            f"QLabel#MotionInfoLbl {{ color: {muted}; font-size: 11px; }}"
        )
        for card in self._cards.values():
            card.update()

    def _apply_preset(self, pid: str) -> None:
        from src.ui.theme import is_light_mode

        for k, card in self._cards.items():
            card.set_selected(k == pid)
        if apply_layer_motion_preset(self._state, pid, self._dur_sp.value()):
            acc = "#0369A1" if is_light_mode() else "#5EEAD4"
            self._info_lbl.setText(f"Applied '{pid.replace('_', ' ').title()}' ({self._dur_sp.value():.1f}s)!")
            self._info_lbl.setStyleSheet(f"color: {acc}; font-weight: 600; font-size: 11px;")
