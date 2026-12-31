"""Dark Studio DCC preview stage canvas and stylized Hero character renderer."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import QWidget

from src.core.presets.demo_actions import (
    DemoCharacterPose,
    evaluate_demo_pose,
    get_demo_action_spec,
)
from src.ui.modern_icons import make_studio_icon
from src.ui.theme import is_light_mode

_THUMB_CACHE: dict[tuple[str, int, bool], QPixmap] = {}


def _pt(p: tuple[float, float]) -> QPointF:
    return QPointF(p[0], p[1])


def _draw_tapered_limb(
    p: QPainter,
    a: tuple[float, float],
    b: tuple[float, float],
    w_start: float,
    w_end: float,
    fill: QColor,
    outline: QColor,
    *,
    stroke_w: float = 2.0,
) -> None:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    if length < 0.5:
        return
    nx, ny = -dy / length, dx / length
    poly = QPolygonF([
        QPointF(a[0] + nx * w_start * 0.5, a[1] + ny * w_start * 0.5),
        QPointF(b[0] + nx * w_end * 0.5, b[1] + ny * w_end * 0.5),
        QPointF(b[0] - nx * w_end * 0.5, b[1] - ny * w_end * 0.5),
        QPointF(a[0] - nx * w_start * 0.5, a[1] - ny * w_start * 0.5),
    ])
    p.setPen(QPen(outline, stroke_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(fill)
    p.drawPolygon(poly)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(_pt(a), w_start * 0.5, w_start * 0.5)
    p.drawEllipse(_pt(b), w_end * 0.5, w_end * 0.5)
    # Soft outline ring at caps
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(outline, stroke_w * 0.65))
    ang = math.degrees(math.atan2(-dy, dx))
    p.drawArc(QRectF(a[0] - w_start * 0.5, a[1] - w_start * 0.5, w_start, w_start), int((ang + 90) * 16), 180 * 16)
    p.drawArc(QRectF(b[0] - w_end * 0.5, b[1] - w_end * 0.5, w_end, w_end), int((ang - 90) * 16), 180 * 16)


def _draw_shoe(
    p: QPainter,
    ankle: tuple[float, float],
    toe: tuple[float, float],
    outline: QColor,
    *,
    far: bool = False,
) -> None:
    dx, dy = toe[0] - ankle[0], toe[1] - ankle[1]
    ang = math.degrees(math.atan2(dy, dx))
    length = max(16.0, math.hypot(dx, dy) + 6.0)
    p.save()
    p.translate(ankle[0], ankle[1] + 2.0)
    p.rotate(ang)
    # Upper red canvas shoe
    shoe_col = QColor("#B93A30") if far else QColor("#E24B3C")
    p.setPen(QPen(outline, 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(shoe_col)
    path = QPainterPath()
    path.moveTo(-7.0, 2.0)
    path.lineTo(-6.0, -7.0)
    path.quadTo(2.0, -10.0, length * 0.6, -3.5)
    path.quadTo(length, -1.5, length, 5.0)
    path.lineTo(-7.0, 5.0)
    path.closeSubpath()
    p.drawPath(path)
    # White sole
    p.setBrush(QColor("#CBD5E1") if far else QColor("#F8FAFC"))
    p.drawRoundedRect(QRectF(-7.5, 3.0, length + 8.0, 4.8), 2.2, 2.2)
    # Green/yellow lace stripe accent matching mockup
    p.setPen(QPen(QColor("#FACC15") if not far else QColor("#CA8A04"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(2.0, -4.5), QPointF(7.5, -2.5))
    p.drawLine(QPointF(6.5, -3.2), QPointF(11.0, -1.0))
    p.restore()


def _draw_hand(
    p: QPainter,
    wrist: tuple[float, float],
    elbow: tuple[float, float],
    skin: QColor,
    outline: QColor,
    *,
    wave_spread: bool = False,
) -> None:
    dx, dy = wrist[0] - elbow[0], wrist[1] - elbow[1]
    ang = math.degrees(math.atan2(dy, dx))
    p.save()
    p.translate(wrist[0], wrist[1])
    p.rotate(ang)
    p.setPen(QPen(outline, 1.7))
    p.setBrush(skin)
    p.drawEllipse(QPointF(4.0, 0.0), 6.5, 5.4)
    if wave_spread:
        for fy in (-4.0, -1.2, 1.6, 4.2):
            p.drawLine(QPointF(7.5, fy), QPointF(12.2, fy * 1.35))
    p.drawEllipse(QPointF(2.0, -4.6), 2.6, 2.0)
    p.restore()


def _draw_jacket_torso(
    p: QPainter,
    pose: DemoCharacterPose,
    outline: QColor,
) -> None:
    dx = pose.chest[0] - pose.hip[0]
    dy = pose.chest[1] - pose.hip[1]
    ang = math.degrees(math.atan2(dx, -dy))
    p.save()
    p.translate(pose.hip[0], pose.hip[1])
    p.rotate(ang)
    # Red hoodie collar peek behind neck
    p.setPen(QPen(outline, 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(QColor("#D9483B"))
    p.drawRoundedRect(QRectF(-18.0, -56.0, 36.0, 14.0), 6.0, 6.0)
    # Blue varsity jacket body
    p.setBrush(QColor("#2B7EC9"))
    body = QPainterPath()
    body.moveTo(-20.0, -47.0)
    body.quadTo(-23.0, -24.0, -17.0, 4.0)
    body.lineTo(17.0, 4.0)
    body.quadTo(23.0, -24.0, 20.0, -47.0)
    body.closeSubpath()
    p.drawPath(body)
    # Crisp white inner t-shirt
    p.setBrush(QColor("#F1F5F9"))
    p.setPen(QPen(outline, 1.4))
    p.drawRoundedRect(QRectF(-8.5, -48.0, 17.0, 50.0), 3.0, 3.0)
    # Jacket highlight stripe & yellow trim
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#F5C542"))
    p.drawRect(QRectF(-17.5, -1.0, 35.0, 4.8))
    p.setBrush(QColor("#5BA4E5"))
    p.drawRoundedRect(QRectF(-17.0, -43.0, 5.5, 28.0), 2.5, 2.5)
    # Buttons on left side
    p.setBrush(QColor("#F8FAFC"))
    for by in (-36.0, -24.0, -12.0):
        p.drawEllipse(QPointF(-10.8, by), 1.4, 1.4)
    p.restore()


def _draw_head_and_hair(
    p: QPainter,
    pose: DemoCharacterPose,
    outline: QColor,
) -> None:
    hx, hy = pose.head
    p.save()
    p.translate(hx, hy)
    p.rotate(pose.torso_angle + pose.head_angle * 0.65)

    # Back hair volume
    p.setPen(QPen(outline, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(QColor("#5B3720"))
    back_hair = QPainterPath()
    back_hair.addEllipse(QPointF(-2.0, -10.0), 34.0, 31.0)
    p.drawPath(back_hair)

    # Left & Right ears
    skin = QColor("#FCD6B4")
    p.setBrush(skin)
    p.drawEllipse(QPointF(-28.0, 4.0), 6.2, 7.5)
    p.drawEllipse(QPointF(27.0, 4.0), 5.8, 7.2)

    # Face oval
    face_grad = QLinearGradient(-22.0, -18.0, 20.0, 26.0)
    face_grad.setColorAt(0.0, QColor("#FEE2C7"))
    face_grad.setColorAt(1.0, QColor("#F3BD94"))
    p.setBrush(QBrush(face_grad))
    p.drawEllipse(QPointF(0.0, 3.0), 27.5, 25.0)

    # Rosy cheeks
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(244, 114, 114, 70))
    p.drawEllipse(QPointF(-14.0, 11.0), 6.0, 3.6)
    p.drawEllipse(QPointF(16.0, 11.0), 6.0, 3.6)

    # Eyes
    eye_mode = pose.eye_mode
    ey = 3.0
    ex_l, ex_r = -6.5, 11.5
    p.setPen(QPen(outline, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    if eye_mode == "blink":
        p.drawLine(QPointF(ex_l - 4.5, ey), QPointF(ex_l + 4.5, ey))
        p.drawLine(QPointF(ex_r - 4.5, ey), QPointF(ex_r + 4.5, ey))
    elif eye_mode == "happy":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(ex_l - 5.0, ey - 3.5, 10.0, 9.0), 20 * 16, 140 * 16)
        p.drawArc(QRectF(ex_r - 5.0, ey - 3.5, 10.0, 9.0), 20 * 16, 140 * 16)
    elif eye_mode == "cry":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(ex_l - 5.0, ey - 2.0, 10.0, 8.0), 190 * 16, 160 * 16)
        p.drawArc(QRectF(ex_r - 5.0, ey - 2.0, 10.0, 8.0), 190 * 16, 160 * 16)
        # Streaming tear ribbons
        drop_off = pose.prop_phase * 10.0
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(56, 189, 248, 210))
        p.drawRoundedRect(QRectF(ex_l - 2.2, ey + 3.0, 4.4, 12.0), 2.2, 2.2)
        p.drawRoundedRect(QRectF(ex_r - 2.2, ey + 3.0, 4.4, 12.0), 2.2, 2.2)
        p.drawEllipse(QPointF(ex_l, ey + 15.0 + drop_off), 2.6, 3.2)
        p.drawEllipse(QPointF(ex_r, ey + 12.0 + drop_off), 2.6, 3.2)
    elif eye_mode == "dizzy":
        for ex in (ex_l, ex_r):
            p.drawLine(QPointF(ex - 4.0, ey - 4.0), QPointF(ex + 4.0, ey + 4.0))
            p.drawLine(QPointF(ex + 4.0, ey - 4.0), QPointF(ex - 4.0, ey + 4.0))
    else:
        shift_y = -2.0 if eye_mode == "up" else 0.0
        for ex in (ex_l, ex_r):
            p.setPen(QPen(outline, 1.4))
            p.setBrush(QColor("#FFFFFF"))
            p.drawEllipse(QPointF(ex, ey), 5.6, 6.2)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#2F1B12"))
            p.drawEllipse(QPointF(ex + 1.0, ey + 0.5 + shift_y), 3.7, 4.5)
            p.setBrush(QColor("#FFFFFF"))
            p.drawEllipse(QPointF(ex + 2.2, ey - 1.2 + shift_y), 1.6, 1.6)
            p.drawEllipse(QPointF(ex - 0.3, ey + 2.2 + shift_y), 0.9, 0.9)

    # Eyebrows
    p.setPen(QPen(QColor("#4A2C1A"), 2.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    if eye_mode == "cry":
        p.drawLine(QPointF(ex_l - 5.0, -5.5), QPointF(ex_l + 4.0, -8.0))
        p.drawLine(QPointF(ex_r - 4.0, -8.0), QPointF(ex_r + 5.0, -5.5))
    elif eye_mode == "up":
        p.drawLine(QPointF(ex_l - 5.0, -8.5), QPointF(ex_l + 4.0, -9.5))
        p.drawLine(QPointF(ex_r - 4.0, -10.5), QPointF(ex_r + 5.0, -7.5))
    else:
        p.drawLine(QPointF(ex_l - 5.0, -7.2), QPointF(ex_l + 4.5, -8.2))
        p.drawLine(QPointF(ex_r - 4.5, -8.2), QPointF(ex_r + 5.0, -7.2))

    # Cute nose
    p.setPen(QPen(QColor("#B87650"), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(3.2, 9.5), QPointF(4.4, 11.2))

    # Expressive mouth
    mouth = pose.mouth_mode
    p.setPen(QPen(outline, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    if mouth in ("laugh", "open"):
        p.setBrush(QColor("#7F1D1D"))
        p.drawChord(QRectF(-5.5, 11.5, 16.0, 12.0), 180 * 16, 180 * 16)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FB7185"))
        p.drawEllipse(QPointF(2.5, 20.0), 4.2, 2.4)
    elif mouth in ("talk", "eat"):
        p.setBrush(QColor("#991B1B"))
        p.drawEllipse(QPointF(2.5, 17.5), 4.8, 3.8 if mouth == "talk" else 3.0)
    elif mouth == "cry":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(-4.0, 16.0, 13.0, 8.0), 20 * 16, 140 * 16)
    elif mouth == "think":
        p.drawLine(QPointF(-2.0, 17.0), QPointF(7.0, 16.0))
    elif mouth == "dizzy":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(2.5, 17.2), 3.4, 3.2)
    else:
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(-4.5, 11.0, 14.0, 9.0), 205 * 16, 135 * 16)

    # Front tousled spiky hair locks matching mockup
    p.setPen(QPen(outline, 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    hair_grad = QLinearGradient(-20.0, -38.0, 22.0, 4.0)
    hair_grad.setColorAt(0.0, QColor("#8D5B39"))
    hair_grad.setColorAt(1.0, QColor("#613920"))
    p.setBrush(QBrush(hair_grad))
    tuft = QPainterPath()
    tuft.moveTo(-29.0, 2.0)
    tuft.quadTo(-37.0, -14.0, -24.0, -24.0)
    tuft.lineTo(-27.0, -31.0)
    tuft.quadTo(-12.0, -29.0, -4.0, -39.0)
    tuft.quadTo(4.0, -30.0, 14.0, -37.0)
    tuft.quadTo(18.0, -26.0, 28.0, -29.0)
    tuft.quadTo(25.0, -18.0, 34.0, -13.0)
    tuft.quadTo(26.0, -5.0, 28.0, 3.0)
    tuft.quadTo(20.0, -8.0, 13.0, -12.0)
    tuft.quadTo(6.0, -5.0, 1.0, -14.0)
    tuft.quadTo(-7.0, -6.0, -14.0, -13.0)
    tuft.quadTo(-22.0, -7.0, -29.0, 2.0)
    tuft.closeSubpath()
    p.drawPath(tuft)
    # Soft glossy hair highlights
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 220, 180, 62))
    p.drawEllipse(QPointF(-9.0, -24.0), 8.5, 3.2)
    p.drawEllipse(QPointF(11.0, -23.0), 7.5, 2.8)
    p.restore()


def _draw_props(p: QPainter, pose: DemoCharacterPose) -> None:
    prop = pose.show_prop
    if prop == "apple":
        hx, hy = pose.hand_r
        p.save()
        p.translate(hx + 3.0, hy - 3.0)
        p.setPen(QPen(QColor("#241B1A"), 1.5))
        p.setBrush(QColor("#EF4444"))
        p.drawEllipse(QPointF(0.0, 0.0), 7.5, 7.0)
        p.setBrush(QColor("#22C55E"))
        p.drawEllipse(QPointF(3.0, -7.5), 4.0, 2.2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 110))
        p.drawEllipse(QPointF(-2.5, -2.5), 2.2, 1.6)
        p.restore()
    elif prop == "thought":
        hx, hy = pose.head
        base_x, base_y = hx + 34.0, hy - 32.0
        pulse = math.sin(pose.prop_phase * math.tau * 2.0) * 2.5
        p.setPen(QPen(QColor("#94A3B8"), 1.4))
        p.setBrush(QColor(226, 232, 240, 210))
        p.drawEllipse(QPointF(base_x - 6.0, base_y + 14.0), 3.4, 3.4)
        p.drawEllipse(QPointF(base_x + 2.0, base_y + 6.0), 5.0, 5.0)
        p.drawRoundedRect(QRectF(base_x + 6.0, base_y - 16.0 + pulse, 28.0, 18.0), 8.0, 8.0)
        p.setPen(QPen(QColor("#2563EB"), 1.8))
        p.drawText(QRectF(base_x + 6.0, base_y - 16.0 + pulse, 28.0, 18.0), Qt.AlignmentFlag.AlignCenter, "?")
    elif prop == "stars":
        hx, hy = pose.head
        t = pose.prop_phase * math.tau * 2.0
        p.setPen(QPen(QColor("#241B1A"), 1.1))
        p.setBrush(QColor("#FACC15"))
        for i in range(3):
            a = t + i * (math.tau / 3.0)
            sx = hx + math.cos(a) * 22.0
            sy = hy - 28.0 + math.sin(a) * 7.0
            p.drawEllipse(QPointF(sx, sy), 4.0, 4.0)
    elif prop == "speed_lines":
        p.setPen(QPen(QColor(148, 163, 184, 130), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for lx, ly, ll in ((-68, -148, 28), (-82, -108, 36), (-74, -64, 30)):
            p.drawLine(QPointF(lx, ly), QPointF(lx - ll, ly))
    elif prop == "speech":
        hx, hy = pose.head
        p.setPen(QPen(QColor(56, 189, 248, 180), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for r in (10.0, 18.0):
            p.drawArc(QRectF(hx + 24.0 - r * 0.2, hy - r * 0.5 + 8.0, r, r), -35 * 16, 70 * 16)


def _draw_bone_capsule(
    p: QPainter,
    a: tuple[float, float],
    b: tuple[float, float],
    color: QColor,
) -> None:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    if length < 3.0:
        return
    nx, ny = -dy / length, dx / length
    w = max(4.2, min(7.6, length * 0.2))
    poly = QPolygonF([
        QPointF(a[0] + nx * w, a[1] + ny * w),
        QPointF(a[0] + dx * 0.25 + nx * w * 0.85, a[1] + dy * 0.25 + ny * w * 0.85),
        _pt(b),
        QPointF(a[0] + dx * 0.25 - nx * w * 0.85, a[1] + dy * 0.25 - ny * w * 0.85),
        QPointF(a[0] - nx * w, a[1] - ny * w),
    ])
    fill = QColor(color)
    fill.setAlpha(150)
    edge = QColor(color)
    edge.setAlpha(245)
    p.setPen(QPen(QColor("#0F131A"), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPolygon(poly)
    p.setPen(QPen(edge, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(fill)
    p.drawPolygon(poly)
    # Joint circle at origin
    p.setBrush(QColor("#FFFFFF"))
    p.setPen(QPen(edge, 1.4))
    p.drawEllipse(_pt(a), 3.2, 3.2)


def draw_hero_character(
    p: QPainter,
    pose: DemoCharacterPose,
    *,
    show_bones: bool = True,
    alpha: float = 1.0,
) -> None:
    """Paint the Hero character at origin=(0,0) floor contact (-Y up)."""
    outline = QColor("#241B1A")
    p.save()
    if alpha < 0.999:
        p.setOpacity(alpha)

    # Far-side arm & leg (slightly darker for crisp depth read)
    _draw_tapered_limb(p, pose.shoulder_l, pose.elbow_l, 15.0, 12.5, QColor("#DDA826"), outline)
    _draw_tapered_limb(p, pose.elbow_l, pose.hand_l, 12.0, 10.0, QColor("#DDA826"), outline)
    _draw_hand(p, pose.hand_l, pose.elbow_l, QColor("#E5B690"), outline)

    _draw_tapered_limb(p, pose.hip_l, pose.knee_l, 17.5, 14.5, QColor("#304057"), outline)
    _draw_tapered_limb(p, pose.knee_l, pose.ankle_l, 14.0, 11.5, QColor("#304057"), outline)
    _draw_shoe(p, pose.ankle_l, pose.toe_l, outline, far=True)

    # Near leg
    _draw_tapered_limb(p, pose.hip_r, pose.knee_r, 18.0, 15.0, QColor("#435A7A"), outline)
    _draw_tapered_limb(p, pose.knee_r, pose.ankle_r, 14.5, 12.0, QColor("#435A7A"), outline)
    _draw_shoe(p, pose.ankle_r, pose.toe_r, outline, far=False)

    # Torso jacket & head
    _draw_jacket_torso(p, pose, outline)
    _draw_head_and_hair(p, pose, outline)

    # Near-side arm on top of torso
    _draw_tapered_limb(p, pose.shoulder_r, pose.elbow_r, 16.0, 13.0, QColor("#F5C542"), outline)
    _draw_tapered_limb(p, pose.elbow_r, pose.hand_r, 12.5, 10.5, QColor("#F5C542"), outline)
    _draw_hand(p, pose.hand_r, pose.elbow_r, QColor("#FCD6B4"), outline, wave_spread=(pose.action_id == "wave"))

    _draw_props(p, pose)

    if show_bones and alpha >= 0.99:
        bone_segments = [
            (pose.hip, pose.chest, QColor("#38BDF8")),
            (pose.chest, pose.neck, QColor("#4ADE80")),
            (pose.neck, pose.head, QColor("#4ADE80")),
            (pose.shoulder_l, pose.elbow_l, QColor("#FACC15")),
            (pose.elbow_l, pose.hand_l, QColor("#FB923C")),
            (pose.shoulder_r, pose.elbow_r, QColor("#C084FC")),
            (pose.elbow_r, pose.hand_r, QColor("#F472B6")),
            (pose.hip_l, pose.knee_l, QColor("#C084FC")),
            (pose.knee_l, pose.ankle_l, QColor("#38BDF8")),
            (pose.hip_r, pose.knee_r, QColor("#C084FC")),
            (pose.knee_r, pose.ankle_r, QColor("#4ADE80")),
        ]
        for ba, bb, bcol in bone_segments:
            _draw_bone_capsule(p, ba, bb, bcol)
        # Root target diamond on pelvis
        p.setPen(QPen(QColor("#FACC15"), 1.6))
        p.setBrush(QColor("#0F131A"))
        p.drawEllipse(_pt(pose.hip), 4.0, 4.0)

    p.restore()


def _draw_motion_arcs(p: QPainter, pose: DemoCharacterPose) -> None:
    if not pose.motion_arcs:
        return
    p.save()
    for p0, ctrl, p1, warm in pose.motion_arcs:
        col = QColor("#D9B28A") if warm else QColor("#CBD5E1")
        col.setAlpha(170)
        pen = QPen(col, 1.45, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap)
        pen.setDashPattern([4.0, 3.5])
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        path.moveTo(_pt(p0))
        path.quadTo(_pt(ctrl), _pt(p1))
        p.drawPath(path)
        # Arrowhead at p1
        tx, ty = p1[0] - ctrl[0], p1[1] - ctrl[1]
        tl = math.hypot(tx, ty)
        if tl > 0.5:
            ux, uy = tx / tl, ty / tl
            nx, ny = -uy, ux
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            arrow = QPolygonF([
                QPointF(p1[0] + ux * 3.0, p1[1] + uy * 3.0),
                QPointF(p1[0] - ux * 6.0 + nx * 3.5, p1[1] - uy * 6.0 + ny * 3.5),
                QPointF(p1[0] - ux * 6.0 - nx * 3.5, p1[1] - uy * 6.0 - ny * 3.5),
            ])
            p.drawPolygon(arrow)
    p.restore()


def render_demo_pose_thumbnail(action_id: str, size: int = 28) -> QPixmap:
    """Render & cache a crisp square studio thumbnail for an action list row."""
    light = is_light_mode()
    key = (action_id, size, light)
    cached = _THUMB_CACHE.get(key)
    if cached is not None:
        return cached

    pm = QPixmap(size, size)
    pm.fill(QColor("#1E2532") if not light else QColor("#E2E8F0"))
    spec = get_demo_action_spec(action_id)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    # Subtle floor glow
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(37, 99, 235, 36) if not light else QColor(37, 99, 235, 22))
    p.drawRect(0, int(size * 0.68), size, int(size * 0.32))

    if action_id == "talk":
        # Dual talking mini poses matching reference mockup
        for ox, fr in ((size * 0.28, spec.default_frame), (size * 0.72, spec.default_frame + 12)):
            pose = evaluate_demo_pose(action_id, fr, stiffness=spec.default_stiffness / 100.0, weight=spec.default_weight / 100.0)
            p.save()
            p.translate(ox, size * 0.88)
            sc = (size / 250.0) * 0.92
            p.scale(sc, sc)
            draw_hero_character(p, pose, show_bones=False)
            p.restore()
    else:
        pose = evaluate_demo_pose(
            action_id,
            spec.default_frame,
            stiffness=spec.default_stiffness / 100.0,
            weight=spec.default_weight / 100.0,
        )
        p.save()
        if action_id == "fall":
            p.translate(size * 0.56, size * 0.78)
            sc = size / 245.0
        elif action_id == "jump":
            p.translate(size * 0.5, size * 0.96)
            sc = size / 255.0
        else:
            p.translate(size * 0.5, size * 0.91)
            sc = size / 228.0
        p.scale(sc, sc)
        draw_hero_character(p, pose, show_bones=False)
        p.restore()

    # Crisp hairline frame border
    p.setPen(QPen(QColor("#334155") if not light else QColor("#94A3B8"), 1.0))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRect(0, 0, size - 1, size - 1)
    p.end()
    _THUMB_CACHE[key] = pm
    return pm


class ActionPreviewStage(QWidget):
    """Interactive dark perspective 3D-grid viewport rendering the live demo Hero rig."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(280, 220)
        self.setMouseTracking(True)

        self._action_id: str = "walk"
        self._frame: float = 32.0
        self._total_frames: int = 60
        self._fps: int = 24
        self._show_bones: bool = True
        self._onion_skin: bool = False
        self._show_grid: bool = True
        self._easing: str = "Smooth"
        self._stiffness: float = 0.85
        self._weight: float = 0.60
        self._zoom: float = 1.0
        self._pan_x: float = 0.0
        self._pan_y: float = 0.0
        self._dragging = False
        self._last_pos = QPointF()

        # Pre-rendered tiny HUD pill icons
        self._ic_rig = make_studio_icon("layers", size=12)
        self._ic_bone = make_studio_icon("bone", size=12)
        self._ic_frame = make_studio_icon("display", size=12)

    def set_action(self, action_id: str) -> None:
        self._action_id = action_id
        spec = get_demo_action_spec(action_id)
        self._total_frames = spec.duration
        self.update()

    def set_frame(self, frame: float) -> None:
        self._frame = float(frame)
        self.update()

    def set_fps(self, fps: int) -> None:
        self._fps = max(1, int(fps))
        self.update()

    def set_show_bones(self, enabled: bool) -> None:
        self._show_bones = bool(enabled)
        self.update()

    def set_onion_skin(self, enabled: bool) -> None:
        self._onion_skin = bool(enabled)
        self.update()

    def set_show_grid(self, enabled: bool) -> None:
        self._show_grid = bool(enabled)
        self.update()

    def set_easing(self, mode: str) -> None:
        self._easing = str(mode)
        self.update()

    def set_stiffness(self, pct: int) -> None:
        self._stiffness = max(0.0, min(1.0, pct / 100.0))
        self.update()

    def set_weight(self, pct: int) -> None:
        self._weight = max(0.0, min(1.0, pct / 100.0))
        self.update()

    def fit_view(self) -> None:
        self._zoom = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        self.update()

    def wheelEvent(self, event) -> None:  # noqa: N802
        delta = event.angleDelta().y()
        if delta != 0:
            factor = 1.1 if delta > 0 else (1.0 / 1.1)
            self._zoom = max(0.55, min(2.4, self._zoom * factor))
            self.update()
            event.accept()
            return
        super().wheelEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.LeftButton):
            self._dragging = True
            self._last_pos = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._dragging:
            d = event.position() - self._last_pos
            self._last_pos = event.position()
            self._pan_x += d.x()
            self._pan_y += d.y()
            self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self._dragging:
            self._dragging = False
            self.unsetCursor()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _draw_perspective_grid(self, p: QPainter, w: float, h: float, ground_y: float, light: bool) -> None:
        horizon_y = max(h * 0.28, ground_y - h * 0.44)
        cx = w * 0.5 + self._pan_x * 0.35

        # Horizon fade band
        floor_grad = QLinearGradient(0.0, horizon_y, 0.0, h)
        if light:
            floor_grad.setColorAt(0.0, QColor(226, 232, 240, 0))
            floor_grad.setColorAt(0.35, QColor(203, 213, 225, 110))
            floor_grad.setColorAt(1.0, QColor(148, 163, 184, 95))
        else:
            floor_grad.setColorAt(0.0, QColor(15, 19, 26, 0))
            floor_grad.setColorAt(0.4, QColor(24, 32, 46, 150))
            floor_grad.setColorAt(1.0, QColor(11, 15, 22, 245))
        p.fillRect(QRectF(0.0, horizon_y, w, h - horizon_y), floor_grad)

        line_rgb = (100, 116, 139) if light else (148, 163, 184)
        # Converging depth lines
        p.setBrush(Qt.BrushStyle.NoBrush)
        for i in range(-10, 11):
            alpha = max(14, 72 - abs(i) * 5)
            p.setPen(QPen(QColor(line_rgb[0], line_rgb[1], line_rgb[2], alpha), 1.0))
            top_x = cx + i * 28.0 * self._zoom
            bot_x = cx + i * 116.0 * self._zoom
            p.drawLine(QPointF(top_x, horizon_y), QPointF(bot_x, h + 18.0))

        # Horizontal perspective rows
        num_rows = 11
        for r in range(num_rows + 1):
            t = (r / float(num_rows)) ** 1.65
            ry = horizon_y + t * (h - horizon_y + 12.0)
            alpha = int(14 + 58 * t)
            p.setPen(QPen(QColor(line_rgb[0], line_rgb[1], line_rgb[2], alpha), 1.0))
            p.drawLine(QPointF(0.0, ry), QPointF(w, ry))

        # Crisp center X/Z axis cross under character
        p.setPen(QPen(QColor(37, 99, 235, 95), 1.2))
        p.drawLine(QPointF(cx - 120.0 * self._zoom, ground_y), QPointF(cx + 120.0 * self._zoom, ground_y))

    def _draw_hud_pills(self, p: QPainter, light: bool) -> None:
        spec = get_demo_action_spec(self._action_id)
        f_int = int(round(self._frame)) % self._total_frames
        pills = [
            (self._ic_rig, f"Rig: {spec.rig_name}"),
            (self._ic_bone, f"Bones: {'Active' if self._show_bones else 'Hidden'} ({spec.bone_count})"),
            (self._ic_frame, f"Frame: {f_int:02d} / {self._total_frames}"),
        ]
        font = QFont("Inter", 8)
        font.setFamilies(["Inter", "Kantumruy Pro", "Segoe UI"])
        font.setStyleHint(QFont.StyleHint.SansSerif)
        p.setFont(font)
        fm = p.fontMetrics()

        bg = QColor(255, 255, 255, 215) if light else QColor(24, 29, 38, 222)
        border = QColor("#CBD5E1") if light else QColor("#2E3848")
        fg = QColor("#0F172A") if light else QColor("#E2E8F0")

        x, y = 12.0, 10.0
        for ic, text in pills:
            tw = fm.horizontalAdvance(text)
            pw = tw + 30.0
            ph = 23.0
            p.setPen(QPen(border, 1.0))
            p.setBrush(bg)
            p.drawRoundedRect(QRectF(x, y, pw, ph), 4.0, 4.0)
            pm = ic.pixmap(12, 12)
            if not pm.isNull():
                p.drawPixmap(int(x + 7), int(y + 5), pm)
            p.setPen(fg)
            p.drawText(QRectF(x + 23.0, y, tw + 4.0, ph), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)
            x += 0.0
            y += ph + 6.0

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        light = is_light_mode()

        # Deep slate background with subtle studio radial spotlight
        if light:
            bg = QRadialGradient(w * 0.5, h * 0.45, max(w, h) * 0.65)
            bg.setColorAt(0.0, QColor("#F1F5F9"))
            bg.setColorAt(1.0, QColor("#CBD5E1"))
        else:
            bg = QRadialGradient(w * 0.5, h * 0.46, max(w, h) * 0.65)
            bg.setColorAt(0.0, QColor("#1A2230"))
            bg.setColorAt(0.6, QColor("#121720"))
            bg.setColorAt(1.0, QColor("#0B0F15"))
        p.fillRect(self.rect(), bg)

        ground_y = h * 0.80 + self._pan_y
        if self._show_grid:
            self._draw_perspective_grid(p, w, h, ground_y, light)

        cx = w * 0.5 + self._pan_x
        base_scale = max(0.75, min(1.55, (h * 0.62) / 215.0)) * self._zoom

        pose = evaluate_demo_pose(
            self._action_id,
            self._frame,
            easing=self._easing,
            stiffness=self._stiffness,
            weight=self._weight,
            total_frames=self._total_frames,
        )

        # Ground contact shadow
        p.save()
        p.translate(cx, ground_y)
        p.scale(base_scale, base_scale)
        sh_rad = 48.0 * pose.shadow_scale
        sh_grad = QRadialGradient(pose.shadow_x, 0.0, sh_rad)
        sh_grad.setColorAt(0.0, QColor(0, 0, 0, 145 if not light else 70))
        sh_grad.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(sh_grad)
        p.drawEllipse(QPointF(pose.shadow_x, 0.0), sh_rad, 13.0)

        # Onion-skin ghost frames when enabled
        if self._onion_skin:
            for offset, alpha in ((-6.0, 0.16), (-3.0, 0.25), (3.0, 0.18)):
                ghost = evaluate_demo_pose(
                    self._action_id,
                    (self._frame + offset) % self._total_frames,
                    easing=self._easing,
                    stiffness=self._stiffness,
                    weight=self._weight,
                    total_frames=self._total_frames,
                )
                draw_hero_character(p, ghost, show_bones=False, alpha=alpha)

        # Subtle motion arcs (always shown on Walk/Run/Jump/Wave/Talk or when Onion Skin is on)
        if self._onion_skin or self._show_bones:
            _draw_motion_arcs(p, pose)

        draw_hero_character(p, pose, show_bones=self._show_bones, alpha=1.0)
        p.restore()

        self._draw_hud_pills(p, light)
        p.end()
