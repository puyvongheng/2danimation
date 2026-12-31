"""Modern CapCut-style Layer Animation Motion Presets Dialog (In / Out / Loop).

Works on ANY layer type — GroupLayer, BoneLayer (character rigs), VectorLayer,
ImageLayer, SwitchLayer, TextLayer, ParticleLayer, Mesh3DLayer — by baking
clean editable transform keyframes (with auto-centered pivot & Frame-0 anchor).
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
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
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import ImageLayer, Layer, TextLayer, VectorLayer
from src.core.model.types import InterpolationType
from src.state.studio_state import StudioState
from src.ui.components.selectable_card import SelectableCardBase
from src.ui.modern_icons import make_studio_icon


IN_PRESETS: list[tuple[str, str, str]] = [
    ("elastic_stretch", "Elastic (កៅស៊ូយឺត)", "elastic"),
    ("pop_in", "Pop Bounce (លោត)", "pop"),
    ("zoom_punch", "Zoom Slam (ទម្លាក់)", "slam"),
    ("drop_bounce", "Drop Bounce (ធ្លាក់)", "jump"),
    ("flip_3d_x", "3D Flip X (បត់ 3D)", "flip3d"),
    ("slide_left_whip", "Whip Left (ក្រវាត់)", "whip"),
    ("glitch_in", "Glitch Flash (ញ័រ)", "shake"),
    ("spin_in", "Spin In (បង្វិល)", "spin"),
    ("fade_in", "Fade In (លេច)", "fade"),
    ("slide_left", "Slide Left", "slide_l"),
    ("slide_right", "Slide Right", "slide_r"),
    ("slide_up", "Slide Up", "slide_u"),
    ("slide_down", "Slide Down", "slide_d"),
    ("zoom_in", "Zoom In", "zoom_in"),
]

OUT_PRESETS: list[tuple[str, str, str]] = [
    ("elastic_out", "Elastic Out (កៅស៊ូ)", "elastic"),
    ("fade_out", "Fade Out", "fade"),
    ("pop_out", "Pop Out", "pop"),
    ("zoom_out", "Zoom Out", "zoom_out"),
    ("drop_down_out", "Drop Out (ធ្លាក់)", "slide_d"),
    ("slide_left_out", "Exit Left", "slide_l"),
    ("slide_right_out", "Exit Right", "slide_r"),
    ("spin_out", "Spin Out", "spin"),
]

LOOP_PRESETS: list[tuple[str, str, str]] = [
    ("loop_jelly", "Jelly (កៅស៊ូយឺត)", "elastic"),
    ("loop_float", "Float (អណ្ដែត)", "float"),
    ("loop_pulse", "Pulse (លោតបេះដូង)", "pulse"),
    ("loop_swing", "Swing (យោល)", "swing"),
    ("loop_shake", "Shake (ញ័រ)", "shake"),
    ("loop_spin", "Spin 360° (វិលជុំ)", "spin"),
    ("loop_jump", "Jump (លោត)", "jump"),
    ("loop_wobble", "Wobble (រង្គើ)", "whip"),
]

# Maps Text Pop-In motion IDs (from TextStylesDialog) -> LayerMotion preset IDs
TEXT_TO_LAYER_MOTION_MAP: dict[str, str] = {
    "pop": "pop_in",
    "zoom_punch": "zoom_punch",
    "slide_up": "slide_up",
    "slide_left_whip": "slide_left_whip",
    "typing": "pop_in",
    "elastic_stretch": "elastic_stretch",
    "glitch": "glitch_in",
    "flip_3d_x": "flip_3d_x",
    "blur_focus": "fade_in",
    "wave": "loop_swing",
    "bounce": "drop_bounce",
    "rotate_spin": "spin_in",
}


class _MotionPresetCard(SelectableCardBase):
    """Sharp 0px modern animation preset card with crisp minimalist vector icon."""

    def __init__(self, pid: str, label: str, icon_key: str, parent: QWidget | None = None) -> None:
        super().__init__(pid, label, width=124, height=90, parent=parent)
        self.pid = pid
        self.icon_key = icon_key

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        card = QRectF(4.0, 4.0, self.width() - 8.0, 60.0)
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
        elif k == "elastic":
            # Squashed-and-stretched rubber box with spring waves
            p.setPen(QPen(acc, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawRect(QRectF(cx - 16, cy - 6, 32, 12))
            p.setPen(QPen(fg, 1.5, Qt.PenStyle.DashLine))
            p.drawRect(QRectF(cx - 9, cy - 14, 18, 28))
            p.setPen(QPen(QColor("#FACC15"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(cx - 22, cy), QPointF(cx - 17, cy))
            p.drawLine(QPointF(cx + 17, cy), QPointF(cx + 22, cy))
        elif k == "slam":
            p.drawRect(QRectF(cx - 15, cy - 11, 30, 22))
            p.setPen(QPen(QColor("#F43F5E"), 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawRect(QRectF(cx - 8, cy - 6, 16, 12))
            for sx, sy in ((-18, -14), (18, -14), (-18, 14), (18, 14)):
                p.drawLine(QPointF(cx + sx * 0.65, cy + sy * 0.65), QPointF(cx + sx, cy + sy))
        elif k == "flip3d":
            poly = QPainterPath()
            poly.moveTo(cx - 12, cy - 12)
            poly.lineTo(cx + 12, cy - 6)
            poly.lineTo(cx + 12, cy + 6)
            poly.lineTo(cx - 12, cy + 12)
            poly.closeSubpath()
            p.setPen(QPen(acc, 1.8))
            p.drawPath(poly)
            p.setPen(QPen(fg, 1.2, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(cx - 18, cy), QPointF(cx + 18, cy))
        elif k == "whip":
            poly = QPainterPath()
            poly.moveTo(cx - 6, cy - 10)
            poly.lineTo(cx + 12, cy - 10)
            poly.lineTo(cx + 6, cy + 10)
            poly.lineTo(cx - 12, cy + 10)
            poly.closeSubpath()
            p.drawPath(poly)
            p.setPen(QPen(acc, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(cx - 20, cy - 4), QPointF(cx - 12, cy - 4))
            p.drawLine(QPointF(cx - 22, cy + 2), QPointF(cx - 14, cy + 2))
        elif k == "pop":
            p.drawEllipse(QPointF(cx, cy), 9.0, 9.0)
            p.setPen(QPen(acc, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            for a in range(6):
                ang = a * math.pi / 3.0
                p.drawLine(QPointF(cx + math.cos(ang) * 12, cy + math.sin(ang) * 12),
                           QPointF(cx + math.cos(ang) * 16, cy + math.sin(ang) * 16))
        elif k in ("slide_l", "slide_r", "slide_u", "slide_d"):
            p.drawRect(QRectF(cx - 8, cy - 8, 16, 16))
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
            p.drawRect(QRectF(cx - 13, cy - 10, 26, 20))
            p.setPen(QPen(acc, 1.6))
            p.drawRect(QRectF(cx - 6, cy - 5, 12, 10))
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

        self.paint_card_label(p, 67.0)
        p.end()


def _estimate_layer_local_center(layer: Layer, frame: float) -> tuple[float, float] | None:
    """Estimate local-space visual center of ANY layer (including Groups & Bone character rigs)."""
    xs: list[float] = []
    ys: list[float] = []

    def _walk(node: Layer, ox: float, oy: float) -> None:
        if isinstance(node, VectorLayer):
            for vp in node.paths:
                for pt in vp.points:
                    xs.append(ox + float(pt.pos.x))
                    ys.append(oy + float(pt.pos.y))
        elif isinstance(node, ImageLayer) and node.width > 0 and node.height > 0:
            xs.extend([ox, ox + float(node.width)])
            ys.extend([oy, oy + float(node.height)])
        elif isinstance(node, TextLayer):
            xs.extend([ox - 80.0, ox + 80.0])
            ys.extend([oy, oy + float(getattr(node, "font_size", 46.0)) * 1.2])
        for ch in getattr(node, "children", None) or ():
            ctf = evaluate_layer_transform(ch, frame)
            _walk(ch, ox + float(ctf.x), oy + float(ctf.y))

    _walk(layer, 0.0, 0.0)
    if not xs or not ys:
        return None
    return ((min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5)


def _auto_center_pivot_for_motion(lyr: Layer, frame: float) -> None:
    """Ensure Group/Bone/Vector/Image layers squash, stretch, flip & spin around their body center."""
    if abs(float(getattr(lyr, "origin_x", 0.0))) > 1e-3 or abs(float(getattr(lyr, "origin_y", 0.0))) > 1e-3:
        return
    tf = evaluate_layer_transform(lyr, frame)
    if abs(tf.rotation) > 1e-2 or abs(tf.scale_x - 1.0) > 1e-2 or abs(tf.scale_y - 1.0) > 1e-2:
        return
    center = _estimate_layer_local_center(lyr, frame)
    if center is not None and (abs(center[0]) > 1.0 or abs(center[1]) > 1.0):
        lyr.origin_x = float(center[0])
        lyr.origin_y = float(center[1])


def _anchor_f0(tr: KeyframeTrack, base_val: float, f0: int) -> None:
    """Anchor Frame 0 at the rest value when inserting motion at f0 > 0."""
    if f0 > 0 and all(kf.frame != 0 for kf in tr.keyframes):
        tr.set_keyframe(0, float(base_val), InterpolationType.SMOOTH)


def _ensure_track(lyr: Layer, name: str, default_val: float) -> KeyframeTrack:
    tr = lyr.tracks.get(name)
    if tr is None:
        tr = KeyframeTrack(name, float(default_val))
        lyr.tracks[name] = tr
    return tr


def apply_layer_motion_preset(state: StudioState, preset_id: str, duration_sec: float = 0.8) -> bool:
    """Write editable In / Out / Loop keyframes onto ANY selected Layer (Group, Bone Rig, Vector, Image, Text...)."""
    lyr = state.get_selected_layer()
    if lyr is None:
        return False
    pid = TEXT_TO_LAYER_MOTION_MAP.get(preset_id, preset_id) if not (
        preset_id in {p[0] for p in IN_PRESETS + OUT_PRESETS + LOOP_PRESETS}
    ) else preset_id

    fps = max(1, int(getattr(state.doc, "fps", 24) or 24))
    dur_f = max(6, int(round(max(0.15, float(duration_sec)) * fps)))
    f0 = max(0, int(state.current_frame))
    f1 = f0 + dur_f
    tf = evaluate_layer_transform(lyr, float(f0))
    bx, by, bsx, bsy, brot, bop = tf.x, tf.y, tf.scale_x, tf.scale_y, tf.rotation, tf.opacity

    own_tx = state.begin_undo_transaction(f"Motion Preset: {pid}")
    # Auto-center pivot on Groups & Character Rigs so Elastic/Pop/Spin/Flip look natural!
    if pid in (
        "elastic_stretch", "elastic_out", "loop_jelly", "pop_in", "pop_out",
        "zoom_punch", "zoom_in", "zoom_out", "flip_3d_x", "spin_in", "spin_out",
        "loop_pulse", "loop_swing", "loop_spin", "loop_wobble", "drop_bounce",
    ):
        _auto_center_pivot_for_motion(lyr, float(f0))

    tr_x = _ensure_track(lyr, "x", bx)
    tr_y = _ensure_track(lyr, "y", by)
    tr_sx = _ensure_track(lyr, "scale_x", bsx)
    tr_sy = _ensure_track(lyr, "scale_y", bsy)
    tr_rot = _ensure_track(lyr, "rotation", brot)
    tr_op = _ensure_track(lyr, "opacity", bop)

    if pid == "fade_in":
        _anchor_f0(tr_op, bop, f0)
        tr_op.set_keyframe(f0, 0.0, InterpolationType.SMOOTH)
        tr_op.set_keyframe(f1, max(0.05, bop), InterpolationType.SMOOTH)
    elif pid == "fade_out":
        _anchor_f0(tr_op, bop, f0)
        tr_op.set_keyframe(f0, max(0.05, bop), InterpolationType.SMOOTH)
        tr_op.set_keyframe(f1, 0.0, InterpolationType.SMOOTH)
    elif pid == "elastic_stretch":
        # Classic rubbery squash-and-stretch ("កៅស៊ូយឺត") playable on ANY Group / Character Rig / Layer!
        _anchor_f0(tr_sx, bsx, f0)
        _anchor_f0(tr_sy, bsy, f0)
        pts = [
            (0.00, 0.35, 1.55),
            (0.20, 1.38, 0.68),
            (0.40, 0.80, 1.22),
            (0.60, 1.15, 0.88),
            (0.80, 0.94, 1.06),
            (1.00, 1.00, 1.00),
        ]
        for frac, mx, my in pts:
            fi = f0 + int(round(frac * dur_f))
            tr_sx.set_keyframe(fi, bsx * mx, InterpolationType.SMOOTH)
            tr_sy.set_keyframe(fi, bsy * my, InterpolationType.SMOOTH)
    elif pid == "elastic_out":
        _anchor_f0(tr_sx, bsx, f0)
        _anchor_f0(tr_sy, bsy, f0)
        for frac, mx, my in ((0.0, 1.0, 1.0), (0.28, 1.32, 0.72), (0.58, 0.62, 1.45), (1.0, 0.02, 0.02)):
            fi = f0 + int(round(frac * dur_f))
            tr_sx.set_keyframe(fi, bsx * mx, InterpolationType.SMOOTH)
            tr_sy.set_keyframe(fi, bsy * my, InterpolationType.SMOOTH)
    elif pid == "loop_jelly":
        # Continuous looping rubbery jelly ("កៅស៊ូយឺតដដែលៗ")
        _anchor_f0(tr_sx, bsx, f0)
        _anchor_f0(tr_sy, bsy, f0)
        q1, fm, q3 = f0 + dur_f // 4, f0 + dur_f // 2, f0 + (3 * dur_f) // 4
        for tr_s, vals in (
            (tr_sx, (bsx, bsx * 1.18, bsx * 0.88, bsx * 1.08, bsx)),
            (tr_sy, (bsy, bsy * 0.84, bsy * 1.14, bsy * 0.93, bsy)),
        ):
            tr_s.set_keyframe(f0, vals[0], InterpolationType.SMOOTH)
            tr_s.set_keyframe(q1, vals[1], InterpolationType.SMOOTH)
            tr_s.set_keyframe(fm, vals[2], InterpolationType.SMOOTH)
            tr_s.set_keyframe(q3, vals[3], InterpolationType.SMOOTH)
            kf = tr_s.set_keyframe(f1, vals[4], InterpolationType.CYCLE)
            kf.cycle_mode, kf.cycle_target = "absolute", f0
    elif pid == "pop_in":
        _anchor_f0(tr_sx, bsx, f0)
        _anchor_f0(tr_sy, bsy, f0)
        tr_sx.set_keyframe(f0, 0.05, InterpolationType.BACK_OUT)
        tr_sy.set_keyframe(f0, 0.05, InterpolationType.BACK_OUT)
        tr_sx.set_keyframe(f1, bsx, InterpolationType.SMOOTH)
        tr_sy.set_keyframe(f1, bsy, InterpolationType.SMOOTH)
    elif pid == "pop_out":
        _anchor_f0(tr_sx, bsx, f0)
        _anchor_f0(tr_sy, bsy, f0)
        tr_sx.set_keyframe(f0, bsx, InterpolationType.BACK_IN)
        tr_sy.set_keyframe(f0, bsy, InterpolationType.BACK_IN)
        tr_sx.set_keyframe(f1, 0.01, InterpolationType.SMOOTH)
        tr_sy.set_keyframe(f1, 0.01, InterpolationType.SMOOTH)
    elif pid == "zoom_punch":
        _anchor_f0(tr_sx, bsx, f0)
        _anchor_f0(tr_sy, bsy, f0)
        _anchor_f0(tr_op, bop, f0)
        fm = f0 + max(3, int(round(dur_f * 0.6)))
        tr_sx.set_keyframe(f0, bsx * 2.4, InterpolationType.EASE_OUT)
        tr_sy.set_keyframe(f0, bsy * 2.4, InterpolationType.EASE_OUT)
        tr_sx.set_keyframe(fm, bsx * 0.90, InterpolationType.SMOOTH)
        tr_sy.set_keyframe(fm, bsy * 0.90, InterpolationType.SMOOTH)
        tr_sx.set_keyframe(f1, bsx, InterpolationType.SMOOTH)
        tr_sy.set_keyframe(f1, bsy, InterpolationType.SMOOTH)
        tr_op.set_keyframe(f0, 0.0, InterpolationType.EASE_OUT)
        tr_op.set_keyframe(f0 + max(2, dur_f // 4), max(0.05, bop), InterpolationType.SMOOTH)
    elif pid == "drop_bounce":
        _anchor_f0(tr_y, by, f0)
        _anchor_f0(tr_sx, bsx, f0)
        _anchor_f0(tr_sy, bsy, f0)
        steps = [
            (0.00, -240.0, 0.92, 1.12),
            (0.32, 0.0, 1.24, 0.78),
            (0.54, -85.0, 0.94, 1.08),
            (0.74, 0.0, 1.12, 0.89),
            (0.88, -22.0, 0.98, 1.03),
            (1.00, 0.0, 1.00, 1.00),
        ]
        for frac, dy, mx, my in steps:
            fi = f0 + int(round(frac * dur_f))
            tr_y.set_keyframe(fi, by + dy, InterpolationType.SMOOTH)
            tr_sx.set_keyframe(fi, bsx * mx, InterpolationType.SMOOTH)
            tr_sy.set_keyframe(fi, bsy * my, InterpolationType.SMOOTH)
    elif pid == "flip_3d_x":
        _anchor_f0(tr_sy, bsy, f0)
        _anchor_f0(tr_op, bop, f0)
        tr_sy.set_keyframe(f0, bsy * 0.06, InterpolationType.BACK_OUT)
        tr_sy.set_keyframe(f1, bsy, InterpolationType.SMOOTH)
        tr_op.set_keyframe(f0, 0.15, InterpolationType.EASE_OUT)
        tr_op.set_keyframe(f0 + max(2, dur_f // 3), max(0.05, bop), InterpolationType.SMOOTH)
    elif pid == "slide_left_whip":
        tr_shx = _ensure_track(lyr, "shear_x", 0.0)
        _anchor_f0(tr_x, bx, f0)
        _anchor_f0(tr_shx, 0.0, f0)
        _anchor_f0(tr_op, bop, f0)
        tr_x.set_keyframe(f0, bx + 320.0, InterpolationType.EASE_OUT)
        tr_x.set_keyframe(f1, bx, InterpolationType.SMOOTH)
        tr_shx.set_keyframe(f0, -0.32, InterpolationType.EASE_OUT)
        tr_shx.set_keyframe(f0 + max(3, int(dur_f * 0.7)), 0.10, InterpolationType.SMOOTH)
        tr_shx.set_keyframe(f1, 0.0, InterpolationType.SMOOTH)
        tr_op.set_keyframe(f0, 0.0, InterpolationType.EASE_OUT)
        tr_op.set_keyframe(f0 + max(2, dur_f // 3), max(0.05, bop), InterpolationType.SMOOTH)
    elif pid == "glitch_in":
        _anchor_f0(tr_x, bx, f0)
        _anchor_f0(tr_op, bop, f0)
        step = max(1, dur_f // 6)
        for i, (dx, op_m) in enumerate(((18.0, 0.2), (-22.0, 1.0), (14.0, 0.35), (-10.0, 1.0), (6.0, 0.7), (0.0, 1.0))):
            fi = f0 + i * step
            tr_x.set_keyframe(fi, bx + dx, InterpolationType.STEP)
            tr_op.set_keyframe(fi, max(0.0, bop) * op_m, InterpolationType.STEP)
    elif pid == "drop_down_out":
        _anchor_f0(tr_y, by, f0)
        _anchor_f0(tr_op, bop, f0)
        tr_y.set_keyframe(f0, by, InterpolationType.EASE_IN)
        tr_y.set_keyframe(f1, by + 260.0, InterpolationType.SMOOTH)
        tr_op.set_keyframe(f0, max(0.05, bop), InterpolationType.EASE_IN)
        tr_op.set_keyframe(f1, 0.0, InterpolationType.SMOOTH)
    elif pid == "slide_left":
        _anchor_f0(tr_x, bx, f0)
        tr_x.set_keyframe(f0, bx + 260.0, InterpolationType.EASE_OUT)
        tr_x.set_keyframe(f1, bx, InterpolationType.SMOOTH)
    elif pid == "slide_right":
        _anchor_f0(tr_x, bx, f0)
        tr_x.set_keyframe(f0, bx - 260.0, InterpolationType.EASE_OUT)
        tr_x.set_keyframe(f1, bx, InterpolationType.SMOOTH)
    elif pid == "slide_up":
        _anchor_f0(tr_y, by, f0)
        tr_y.set_keyframe(f0, by + 220.0, InterpolationType.EASE_OUT)
        tr_y.set_keyframe(f1, by, InterpolationType.SMOOTH)
    elif pid == "slide_down":
        _anchor_f0(tr_y, by, f0)
        tr_y.set_keyframe(f0, by - 220.0, InterpolationType.EASE_OUT)
        tr_y.set_keyframe(f1, by, InterpolationType.SMOOTH)
    elif pid == "slide_left_out":
        _anchor_f0(tr_x, bx, f0)
        tr_x.set_keyframe(f0, bx, InterpolationType.EASE_IN)
        tr_x.set_keyframe(f1, bx - 260.0, InterpolationType.SMOOTH)
    elif pid == "slide_right_out":
        _anchor_f0(tr_x, bx, f0)
        tr_x.set_keyframe(f0, bx, InterpolationType.EASE_IN)
        tr_x.set_keyframe(f1, bx + 260.0, InterpolationType.SMOOTH)
    elif pid == "zoom_in":
        _anchor_f0(tr_sx, bsx, f0)
        _anchor_f0(tr_sy, bsy, f0)
        tr_sx.set_keyframe(f0, bsx * 0.25, InterpolationType.EASE_OUT)
        tr_sy.set_keyframe(f0, bsy * 0.25, InterpolationType.EASE_OUT)
        tr_sx.set_keyframe(f1, bsx, InterpolationType.SMOOTH)
        tr_sy.set_keyframe(f1, bsy, InterpolationType.SMOOTH)
    elif pid == "zoom_out":
        _anchor_f0(tr_sx, bsx, f0)
        _anchor_f0(tr_sy, bsy, f0)
        tr_sx.set_keyframe(f0, bsx, InterpolationType.EASE_IN)
        tr_sy.set_keyframe(f0, bsy, InterpolationType.EASE_IN)
        tr_sx.set_keyframe(f1, bsx * 0.15, InterpolationType.SMOOTH)
        tr_sy.set_keyframe(f1, bsy * 0.15, InterpolationType.SMOOTH)
    elif pid == "spin_in":
        _anchor_f0(tr_rot, brot, f0)
        _anchor_f0(tr_sx, bsx, f0)
        _anchor_f0(tr_sy, bsy, f0)
        tr_rot.set_keyframe(f0, brot - 360.0, InterpolationType.EASE_OUT)
        tr_rot.set_keyframe(f1, brot, InterpolationType.SMOOTH)
        tr_sx.set_keyframe(f0, 0.1, InterpolationType.EASE_OUT)
        tr_sy.set_keyframe(f0, 0.1, InterpolationType.EASE_OUT)
        tr_sx.set_keyframe(f1, bsx, InterpolationType.SMOOTH)
        tr_sy.set_keyframe(f1, bsy, InterpolationType.SMOOTH)
    elif pid == "spin_out":
        _anchor_f0(tr_rot, brot, f0)
        _anchor_f0(tr_op, bop, f0)
        tr_rot.set_keyframe(f0, brot, InterpolationType.EASE_IN)
        tr_rot.set_keyframe(f1, brot + 360.0, InterpolationType.SMOOTH)
        tr_op.set_keyframe(f0, max(0.05, bop), InterpolationType.EASE_IN)
        tr_op.set_keyframe(f1, 0.0, InterpolationType.SMOOTH)
    elif pid == "loop_float":
        _anchor_f0(tr_y, by, f0)
        fm = f0 + dur_f // 2
        tr_y.set_keyframe(f0, by, InterpolationType.SMOOTH)
        tr_y.set_keyframe(fm, by - 26.0, InterpolationType.SMOOTH)
        kf = tr_y.set_keyframe(f1, by, InterpolationType.CYCLE)
        kf.cycle_mode, kf.cycle_target = "absolute", f0
    elif pid == "loop_pulse":
        _anchor_f0(tr_sx, bsx, f0)
        _anchor_f0(tr_sy, bsy, f0)
        fm = f0 + dur_f // 2
        for tr_s, bs in ((tr_sx, bsx), (tr_sy, bsy)):
            tr_s.set_keyframe(f0, bs, InterpolationType.SMOOTH)
            tr_s.set_keyframe(fm, bs * 1.16, InterpolationType.SMOOTH)
            kf = tr_s.set_keyframe(f1, bs, InterpolationType.CYCLE)
            kf.cycle_mode, kf.cycle_target = "absolute", f0
    elif pid == "loop_swing":
        _anchor_f0(tr_rot, brot, f0)
        q1, q3 = f0 + dur_f // 4, f0 + (3 * dur_f) // 4
        tr_rot.set_keyframe(f0, brot, InterpolationType.SMOOTH)
        tr_rot.set_keyframe(q1, brot + 14.0, InterpolationType.SMOOTH)
        tr_rot.set_keyframe(q3, brot - 14.0, InterpolationType.SMOOTH)
        kf = tr_rot.set_keyframe(f1, brot, InterpolationType.CYCLE)
        kf.cycle_mode, kf.cycle_target = "absolute", f0
    elif pid == "loop_shake":
        _anchor_f0(tr_x, bx, f0)
        step = max(2, dur_f // 6)
        for i, dx in enumerate((0.0, -10.0, 10.0, -8.0, 8.0, -5.0, 0.0)):
            fi = f0 + i * step
            mode = InterpolationType.CYCLE if i == 6 else InterpolationType.LINEAR
            kf = tr_x.set_keyframe(fi, bx + dx, mode)
            if i == 6:
                kf.cycle_mode, kf.cycle_target = "absolute", f0
    elif pid == "loop_spin":
        _anchor_f0(tr_rot, brot, f0)
        tr_rot.set_keyframe(f0, brot, InterpolationType.LINEAR)
        kf = tr_rot.set_keyframe(f1, brot + 360.0, InterpolationType.CYCLE)
        kf.cycle_mode, kf.cycle_target, kf.cycle_additive = "absolute", f0, True
    elif pid == "loop_jump":
        _anchor_f0(tr_y, by, f0)
        fm = f0 + dur_f // 2
        tr_y.set_keyframe(f0, by, InterpolationType.EASE_OUT)
        tr_y.set_keyframe(fm, by - 55.0, InterpolationType.EASE_IN)
        kf = tr_y.set_keyframe(f1, by, InterpolationType.CYCLE)
        kf.cycle_mode, kf.cycle_target = "absolute", f0
    elif pid == "loop_wobble":
        tr_shx = _ensure_track(lyr, "shear_x", 0.0)
        _anchor_f0(tr_shx, 0.0, f0)
        q1, q3 = f0 + dur_f // 4, f0 + (3 * dur_f) // 4
        tr_shx.set_keyframe(f0, 0.0, InterpolationType.SMOOTH)
        tr_shx.set_keyframe(q1, 0.14, InterpolationType.SMOOTH)
        tr_shx.set_keyframe(q3, -0.14, InterpolationType.SMOOTH)
        kf = tr_shx.set_keyframe(f1, 0.0, InterpolationType.CYCLE)
        kf.cycle_mode, kf.cycle_target = "absolute", f0

    if own_tx:
        state.commit_undo_transaction()
    state.scene_dirty.emit()
    state.document_changed.emit()
    return True


class LayerMotionDialog(QDialog):
    """CapCut-style Layer Animation Motion dialog (In / Out / Loop presets) for ANY layer."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._cards: dict[str, _MotionPresetCard] = {}
        lyr = state.get_selected_layer()
        lname = lyr.name if lyr is not None else "No Layer"
        ltype = lyr.layer_type.value.title() if lyr is not None else "—"
        self.setWindowTitle(f"Layer / Object Animation Motion — {lname}")
        self.resize(580, 490)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        top = QHBoxLayout()
        lbl_t = QLabel(f"Target: {lname} ({ltype})")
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
        for tab_title, icon_nm, items in [
            ("In (ចូល)", "bolt", IN_PRESETS),
            ("Out (ចេញ)", "push_right", OUT_PRESETS),
            ("Loop / Rubber (ដដែលៗ)", "loop", LOOP_PRESETS),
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
            grid.setRowStretch((len(items) // cols) + 1, 1)
            tabs.addTab(page, make_studio_icon(icon_nm, size=14), tab_title)
        root.addWidget(tabs, 1)

        foot = QHBoxLayout()
        self._info_lbl = QLabel("Works on ALL layers (Group, Character Rig, Vector, Image, Text, 3D).")
        self._info_lbl.setObjectName("MotionInfoLbl")
        foot.addWidget(self._info_lbl)
        foot.addStretch()
        btn_play = QPushButton("Play Preview")
        btn_play.setIcon(make_studio_icon("play", size=13))
        btn_play.setIconSize(QSize(13, 13))
        btn_play.clicked.connect(self._play_preview)
        foot.addWidget(btn_play)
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

    def _play_preview(self) -> None:
        win = self.window()
        if win is not None and hasattr(win, "stage_container"):
            sc = win.stage_container
            if hasattr(sc, "playback"):
                sc.playback.play()

    def _apply_preset(self, pid: str) -> None:
        from src.ui.theme import is_light_mode

        for k, card in self._cards.items():
            card.set_selected(k == pid)
        if apply_layer_motion_preset(self._state, pid, self._dur_sp.value()):
            acc = "#0369A1" if is_light_mode() else "#5EEAD4"
            self._info_lbl.setText(f"Applied '{pid.replace('_', ' ').title()}' ({self._dur_sp.value():.1f}s) — press Play!")
            self._info_lbl.setStyleSheet(f"color: {acc}; font-weight: 600; font-size: 11px;")
