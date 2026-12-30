"""Rigging bone overlays, bone-binding transform solver, and WindLayer visualizer."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPolygonF, QTransform

from src.core.interpolation.evaluator import evaluate_track
from src.core.model.layers import Layer, WindLayer
from src.core.rigging.solver import BoneWorldPose, get_layer_bound_bone_at_frame

_BONE_SHADOW_BRUSH = QBrush(QColor(15, 23, 42, 110))
_BONE_WHITE_BRUSH = QBrush(QColor("#FFFFFF"))
_BONE_OUTLINE_DARK_PEN = QPen(QColor(15, 23, 42, 165), 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
_BONE_OUTLINE_DARK_PEN.setCosmetic(True)
_BONE_OUTLINE_DARK_SEL_PEN = QPen(QColor(15, 23, 42, 200), 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
_BONE_OUTLINE_DARK_SEL_PEN.setCosmetic(True)
_BONE_OUTLINE_LIGHT_PEN = QPen(QColor(255, 255, 255, 190), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
_BONE_OUTLINE_LIGHT_PEN.setCosmetic(True)
_BONE_OUTLINE_LIGHT_SEL_PEN = QPen(QColor(255, 255, 255, 230), 2.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
_BONE_OUTLINE_LIGHT_SEL_PEN.setCosmetic(True)
_BONE_STYLE_CACHE: dict[tuple[str, bool], tuple[QColor, QBrush, QPen, QPen, QBrush]] = {}


def _get_bone_style(col_hex: str, is_sel: bool) -> tuple[QColor, QBrush, QPen, QPen, QBrush]:
    key = (col_hex, is_sel)
    cached = _BONE_STYLE_CACHE.get(key)
    if cached is not None:
        return cached
    color = QColor(col_hex)
    fill = QBrush(QColor(color.red(), color.green(), color.blue(), 115 if is_sel else 72))
    pen = QPen(color, 1.8 if is_sel else 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    pen.setCosmetic(True)
    jpen = QPen(color, 1.8 if is_sel else 1.4)
    jpen.setCosmetic(True)
    jbrush = QBrush(color)
    entry = (color, fill, pen, jpen, jbrush)
    if len(_BONE_STYLE_CACHE) > 128:
        _BONE_STYLE_CACHE.clear()
    _BONE_STYLE_CACHE[key] = entry
    return entry


def _draw_bone_pill_label(painter: QPainter, x: float, y: float, text: str, accent: QColor, inv_s: float) -> None:
    """Draw a high-contrast dark pill badge behind bone/smart-dial labels (crisp on any scene)."""
    painter.save()
    scr = painter.worldTransform().map(QPointF(x, y))
    painter.setWorldMatrixEnabled(False)
    font = painter.font()
    font.setPixelSize(11)
    font.setBold(True)
    painter.setFont(font)
    fm = painter.fontMetrics()
    rect = QRectF(scr.x(), scr.y() - fm.height() * 0.6, fm.horizontalAdvance(text) + 12.0, fm.height() + 4.0)
    painter.setPen(QPen(accent, 1.0))
    painter.setBrush(QBrush(QColor(15, 23, 42, 220)))
    painter.drawRect(rect)
    painter.setPen(QColor("#F8FAFC"))
    painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
    painter.restore()


def _draw_bone_overlay(
    painter: QPainter,
    poses: dict[str, BoneWorldPose],
    selected_bone_id: str | None = None,
    smart_labels: dict[str, str] | None = None,
    selected_bone_ids: set[str] | frozenset[str] = frozenset(),
) -> None:
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    wt = painter.worldTransform()
    view_scale = max(0.5, math.hypot(wt.m11(), wt.m12()))
    inv_s = 1.0 / view_scale
    for bone_id, pose in poses.items():
        if pose.bone.shy and bone_id != selected_bone_id:
            continue
        ox, oy = pose.origin.x, pose.origin.y
        tx, ty = pose.tip.x, pose.tip.y
        dx, dy = tx - ox, ty - oy
        length = math.hypot(dx, dy)
        is_sel = (bone_id == selected_bone_id) or (bone_id in selected_bone_ids)
        is_flipped = bool(getattr(pose, "flip_h", False) or getattr(pose, "flip_v", False))
        col_hex = "#00B8FF" if is_flipped else ("#10B981" if is_sel else (pose.bone.color if pose.bone.color not in ("#FFD54F", "#FFB74D") else "#F472B6"))
        color, fill_brush, body_pen, joint_pen, joint_brush = _get_bone_style(col_hex, is_sel)

        def _draw_joint_socket(jx: float, jy: float, rad: float, filled_center: bool = True) -> None:
            sh_off = 0.9 * min(1.0, inv_s * 1.2)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(_BONE_SHADOW_BRUSH)
            painter.drawEllipse(QPointF(jx + sh_off, jy + sh_off), rad + 0.4 * inv_s, rad + 0.4 * inv_s)
            painter.setPen(joint_pen)
            painter.setBrush(_BONE_WHITE_BRUSH)
            painter.drawEllipse(QPointF(jx, jy), rad, rad)
            if filled_center:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(joint_brush)
                painter.drawEllipse(QPointF(jx, jy), rad * 0.40, rad * 0.40)

        if pose.bone.is_pin or length < 1e-3:
            r = max(9.0, min(20.0, pose.bone.strength * 0.12)) * min(1.0, inv_s * 1.2)
            sh_off = 1.0 * min(1.0, inv_s * 1.2)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(15, 23, 42, 85))
            painter.drawEllipse(QPointF(ox + sh_off, oy + sh_off), r, r)
            fill_p = QColor(16, 185, 129, 75) if is_sel else QColor(255, 255, 255, 155)
            painter.setBrush(fill_p)
            h_pen = QPen(QColor(15, 23, 42, 165), 2.8 if is_sel else 2.2)
            h_pen.setCosmetic(True)
            painter.setPen(h_pen)
            painter.drawEllipse(QPointF(ox, oy), r, r)
            painter.setPen(body_pen)
            painter.drawEllipse(QPointF(ox, oy), r, r)
            painter.drawLine(QPointF(ox - r * 0.65, oy), QPointF(ox + r * 0.65, oy))
            painter.drawLine(QPointF(ox, oy - r * 0.65), QPointF(ox, oy + r * 0.65))
            _draw_joint_socket(ox, oy, 4.2 * min(1.0, inv_s * 1.2))
            if smart_labels and bone_id in smart_labels:
                _draw_bone_pill_label(painter, ox + r + 4, oy, smart_labels[bone_id], color, inv_s)
            continue

        nx, ny = -dy / length, dx / length
        w = min(6.0, max(1.6 * inv_s, min(length * 0.085, max(2.2 * inv_s, length * 0.062))))
        sh_ratio = min(0.16, 14.0 / max(1.0, length))
        mid_x = ox + dx * sh_ratio
        mid_y = oy + dy * sh_ratio
        poly = QPolygonF([
            QPointF(ox, oy),
            QPointF(mid_x + nx * w, mid_y + ny * w),
            QPointF(tx, ty),
            QPointF(mid_x - nx * w, mid_y - ny * w),
        ])

        # Dual contrast silhouette (dark outer rim + translucent tinted body + crisp edge)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(_BONE_OUTLINE_DARK_SEL_PEN if is_sel else _BONE_OUTLINE_DARK_PEN)
        painter.drawPolygon(poly)
        painter.setPen(_BONE_OUTLINE_LIGHT_SEL_PEN if is_sel else _BONE_OUTLINE_LIGHT_PEN)
        painter.drawPolygon(poly)
        painter.setBrush(fill_brush)
        painter.setPen(body_pen)
        painter.drawPolygon(poly)

        # Clean pivot socket ring at origin & tiny anchor dot at tip (clear parent->child reading!)
        sock_r = max(2.4, min(4.2, w * 0.85)) * min(1.0, inv_s * 1.15)
        _draw_joint_socket(ox, oy, sock_r, filled_center=True)
        if not pose.bone.target_bone_id:
            _draw_joint_socket(tx, ty, sock_r * 0.52, filled_center=False)

        if pose.bone.target_bone_id and pose.bone.target_bone_id in poses:
            tgt_pose = poses[pose.bone.target_bone_id]
            painter.save()
            # Crisp dark-haloed modern IK Target reticle (single ring + crosshair ticks)
            t_halo = QPen(QColor(15, 23, 42, 165), 2.8)
            t_halo.setCosmetic(True)
            t_pen = QPen(QColor("#22D3EE"), 1.6)
            t_pen.setCosmetic(True)
            rr = 7.0 * min(1.1, inv_s * 1.15)
            for p_cur in (t_halo, t_pen):
                painter.setPen(p_cur)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(QPointF(tx, ty), rr, rr)
                painter.drawLine(QPointF(tx - rr * 1.4, ty), QPointF(tx - rr * 0.6, ty))
                painter.drawLine(QPointF(tx + rr * 0.6, ty), QPointF(tx + rr * 1.4, ty))
                painter.drawLine(QPointF(tx, ty - rr * 1.4), QPointF(tx, ty - rr * 0.6))
                painter.drawLine(QPointF(tx, ty + rr * 0.6), QPointF(tx, ty + rr * 1.4))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor("#22D3EE")))
            painter.drawEllipse(QPointF(tx, ty), rr * 0.28, rr * 0.28)
            if math.hypot(tgt_pose.origin.x - tx, tgt_pose.origin.y - ty) > 4.0:
                d_pen = QPen(QColor("#22D3EE"), 1.2, Qt.PenStyle.DashLine)
                d_pen.setCosmetic(True)
                painter.setPen(d_pen)
                painter.drawLine(QPointF(tx, ty), QPointF(tgt_pose.origin.x, tgt_pose.origin.y))
            painter.restore()

        if pose.bone.show_label:
            _draw_bone_pill_label(painter, (ox + tx) * 0.5 + 8, (oy + ty) * 0.5 - 6, pose.bone.name, color, inv_s)
        if is_sel:
            if pose.bone.min_angle is not None or pose.bone.max_angle is not None:
                p_ang = (
                    poses[pose.bone.parent_id].world_angle
                    if (pose.bone.parent_id and pose.bone.parent_id in poses and not pose.bone.independent_angle)
                    else 0.0
                )
                raw_min = pose.bone.min_angle if pose.bone.min_angle is not None else -180.0
                raw_max = pose.bone.max_angle if pose.bone.max_angle is not None else 180.0
                min_a, max_a = (raw_min, raw_max) if raw_min <= raw_max else (raw_max, raw_min)
                span = max(0.0, min(360.0, max_a - min_a))
                ar = max(22.0, min(length * 0.72, 64.0))
                lpen = QPen(QColor("#F59E0B"), 1.6)
                lpen.setCosmetic(True)
                painter.setPen(lpen)
                painter.setBrush(QBrush(QColor(245, 158, 11, 44)))
                arc_rect = QRectF(ox - ar, oy - ar, ar * 2.0, ar * 2.0)
                start_qt = int(round(-(p_ang + min_a) * 16.0))
                span_qt = int(round(-span * 16.0))
                painter.drawPie(arc_rect, start_qt, span_qt)
                rad_min = math.radians(p_ang + min_a)
                rad_max = math.radians(p_ang + max_a)
                painter.drawLine(QPointF(ox, oy), QPointF(ox + math.cos(rad_min) * ar, oy + math.sin(rad_min) * ar))
                painter.drawLine(QPointF(ox, oy), QPointF(ox + math.cos(rad_max) * ar, oy + math.sin(rad_max) * ar))
            if pose.bone.strength > 0:
                sr = max(1.5, min(140.0, pose.bone.strength * 0.38))
                spen = QPen(QColor(14, 165, 233, 130), 1.1, Qt.PenStyle.DashLine)
                spen.setCosmetic(True)
                painter.save()
                painter.translate(ox, oy)
                painter.rotate(pose.world_angle)
                painter.setPen(spen)
                painter.setBrush(QBrush(QColor(14, 165, 233, 24)))
                painter.drawRoundedRect(QRectF(-sr, -sr, length + 2.0 * sr, 2.0 * sr), sr, sr)
                painter.restore()
        if smart_labels and bone_id in smart_labels:
            _draw_bone_pill_label(painter, ox + 8, oy + 16, smart_labels[bone_id], color, inv_s)
    painter.restore()


def _apply_bone_binding_transform(
    painter: QPainter,
    layer: Layer,
    rest_poses: dict[str, BoneWorldPose] | None,
    curr_poses: dict[str, BoneWorldPose] | None,
    active_bound_bone_id: str | None,
    bone_space_qtf: QTransform | None,
    frame: float = 0.0,
) -> None:
    """Apply bound bone pose (and undo ancestor bone binding when overriding) onto painter."""
    eff_bid = get_layer_bound_bone_at_frame(layer, frame)
    if not (eff_bid and curr_poses and eff_bid in curr_poses):
        return

    def _pose_qtf(bpose: BoneWorldPose) -> QTransform:
        qm = QTransform()
        qm.translate(bpose.origin.x, bpose.origin.y)
        qm.rotate(bpose.world_angle)
        sxf = -1.0 if getattr(bpose, "flip_h", False) else 1.0
        syf = -1.0 if getattr(bpose, "flip_v", False) else 1.0
        qm.scale(bpose.stretch * sxf, bpose.squash_y * syf)
        return qm

    if active_bound_bone_id and active_bound_bone_id in curr_poses:
        if bone_space_qtf is not None and rest_poses and active_bound_bone_id in rest_poses:
            inv_bs_p, ok_bsp = bone_space_qtf.inverted()
            m_pc = _pose_qtf(curr_poses[active_bound_bone_id])
            inv_pc, ok_pc = m_pc.inverted()
            if ok_bsp and ok_pc:
                m_pr = _pose_qtf(rest_poses[active_bound_bone_id])
                cur_w = painter.worldTransform()
                m_in_bs = cur_w * inv_bs_p
                painter.setWorldTransform(m_in_bs * inv_pc * m_pr * bone_space_qtf, False)
        else:
            bp_prev = curr_poses[active_bound_bone_id]
            sx_p = -1.0 if getattr(bp_prev, "flip_h", False) else 1.0
            sy_p = -1.0 if getattr(bp_prev, "flip_v", False) else 1.0
            painter.scale(1.0 / (bp_prev.stretch * sx_p or 1.0), 1.0 / (bp_prev.squash_y * sy_p or 1.0))
            painter.rotate(-bp_prev.world_angle)
            painter.translate(-bp_prev.origin.x, -bp_prev.origin.y)

    bp = curr_poses[eff_bid]
    applied_bs = False
    if bone_space_qtf is not None and rest_poses and eff_bid in rest_poses:
        inv_bs, ok_bs = bone_space_qtf.inverted()
        m_rest = _pose_qtf(rest_poses[eff_bid])
        m_curr = _pose_qtf(bp)
        inv_rest, ok_r = m_rest.inverted()
        if ok_bs and ok_r:
            m_inter = painter.worldTransform() * inv_bs
            painter.setWorldTransform(m_rest * m_inter * inv_rest * m_curr * bone_space_qtf, False)
            applied_bs = True
    if not applied_bs:
        painter.translate(bp.origin.x, bp.origin.y)
        painter.rotate(bp.world_angle)
        sx_f = -1.0 if getattr(bp, "flip_h", False) else 1.0
        sy_f = -1.0 if getattr(bp, "flip_v", False) else 1.0
        painter.scale(bp.stretch * sx_f, bp.squash_y * sy_f)


def _render_wind_layer(
    painter: QPainter,
    layer: WindLayer,
    frame: float,
    show_bones: bool = True,
    selected_layer_id: str | None = None,
) -> None:
    """Render animated WindLayer airflow streaks and (in editor) its directional zone & arrow."""
    tr = layer.tracks
    ang = float(evaluate_track(tr["wind_angle"], frame)) if "wind_angle" in tr and tr["wind_angle"].keyframes else float(layer.wind_angle)
    strength = float(evaluate_track(tr["wind_strength"], frame)) if "wind_strength" in tr and tr["wind_strength"].keyframes else float(layer.wind_strength)
    radius = float(evaluate_track(tr["wind_radius"], frame)) if "wind_radius" in tr and tr["wind_radius"].keyframes else float(layer.wind_radius)
    turb = float(evaluate_track(tr["turbulence"], frame)) if "turbulence" in tr and tr["turbulence"].keyframes else float(layer.turbulence)
    freq = float(evaluate_track(tr["frequency"], frame)) if "frequency" in tr and tr["frequency"].keyframes else float(layer.frequency)
    s_cnt = float(evaluate_track(tr["stream_count"], frame)) if "stream_count" in tr and tr["stream_count"].keyframes else float(getattr(layer, "stream_count", 8))
    w_rand = float(evaluate_track(tr["wind_random"], frame)) if "wind_random" in tr and tr["wind_random"].keyframes else float(getattr(layer, "wind_random", 0.0))
    w_curve = float(evaluate_track(tr["wind_curve"], frame)) if "wind_curve" in tr and tr["wind_curve"].keyframes else float(getattr(layer, "wind_curve", 35.0))

    r_eff = max(24.0, radius)
    is_glob = bool(getattr(layer, "global_wind", False))
    span_half = 540.0 if is_glob else r_eff
    rad_a = math.radians(ang)
    ux, uy = math.cos(rad_a), -math.sin(rad_a)

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    if getattr(layer, "show_wind_fx", True) and strength > 0.5:
        base_col = QColor(getattr(layer, "wind_color", "#7DD3FC") or "#7DD3FC")
        pattern = str(getattr(layer, "wind_pattern", "flow") or "flow")
        speed = (0.014 + strength * 0.0005) * max(0.2, freq / 18.0)
        n_streaks = max(1, min(40, int(round(s_cnt))))
        rand01 = max(0.0, min(1.0, w_rand / 100.0))
        curve_amp = (max(0.0, w_curve) / 100.0) * (36.0 if pattern == "wave_curve" else 22.0)
        turb_amp = (max(0.0, turb) / 100.0) * 14.0
        for k in range(n_streaks):
            h_lat = math.sin((k + 1) * 12.9898) * 43758.5453
            j_lat = (h_lat - math.floor(h_lat)) * 2.0 - 1.0
            h_ph = math.sin((k + 1) * 78.233) * 43758.5453
            j_ph = h_ph - math.floor(h_ph)
            h_len = math.sin((k + 1) * 37.719) * 43758.5453
            j_len = (h_len - math.floor(h_len)) * 2.0 - 1.0
            h_ang = math.sin((k + 1) * 93.989) * 43758.5453
            j_ang = (h_ang - math.floor(h_ang)) * 2.0 - 1.0

            phase = (frame * speed + k / float(n_streaks) + rand01 * j_ph) % 1.0
            fade = math.sin(phase * math.pi)
            if fade <= 0.02:
                continue
            alpha = int(min(200, (70 + strength * 0.65) * fade))
            c_streak = QColor(base_col.red(), base_col.green(), base_col.blue(), alpha)
            pen_s = QPen(c_streak, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            pen_s.setCosmetic(True)
            painter.setPen(pen_s)

            if pattern == "circular":
                cw_sign = -1.0 if ux < 0.0 else 1.0
                ring_frac = 0.22 + (0.68 * k / max(1, n_streaks - 1)) if n_streaks > 1 else 0.55
                ring_r = max(18.0, min(span_half * 0.92, span_half * (ring_frac + rand01 * 0.16 * j_lat)))
                arc_span = max(0.35, min(2.2, (0.55 + strength * 0.006) * (1.0 + rand01 * 0.35 * j_len)))
                theta0 = (phase * 2.0 * math.pi + k * 0.9) * cw_sign
                qp = QPainterPath()
                end_pt = QPointF()
                prev_pt = QPointF()
                for step in range(13):
                    u = step / 12.0
                    th = theta0 + u * arc_span * cw_sign
                    rr = ring_r + curve_amp * 0.45 * math.sin(u * math.pi * 2.0 + k) + turb_amp * 0.3 * math.sin(frame * 0.2 + u * 6.0)
                    pt = QPointF(math.cos(th) * rr, math.sin(th) * rr)
                    if step == 0:
                        qp.moveTo(pt)
                    else:
                        qp.lineTo(pt)
                    prev_pt = end_pt
                    end_pt = pt
                painter.drawPath(qp)
                tip_ang = math.atan2(end_pt.y() - prev_pt.y(), end_pt.x() - prev_pt.x())
                for da in (2.55, -2.55):
                    painter.drawLine(end_pt, QPointF(end_pt.x() + math.cos(tip_ang + da) * 7.5, end_pt.y() + math.sin(tip_ang + da) * 7.5))
                continue

            if pattern == "up_down":
                lat_base = 0.0 if n_streaks == 1 else ((k / float(n_streaks - 1)) * 2.0 - 1.0) * span_half * 0.78
                lat = max(-span_half * 0.88, min(span_half * 0.88, lat_base + rand01 * j_lat * span_half * 0.3))
                max_travel = math.sqrt(max(400.0, span_half * span_half - (0.0 if is_glob else lat * lat)))
                dir_y = -1.0 if (k % 2 == 0) else 1.0
                along_mid = ((phase * 2.0 - 1.0) * max_travel * 0.82) * (-dir_y)
                seg_len = max(20.0, min(max_travel * 0.65, (48.0 + strength * 0.65) * (1.0 + rand01 * 0.4 * j_len)))
                qp = QPainterPath()
                end_pt = QPointF()
                for step in range(11):
                    u = (step / 10.0) - 0.5
                    sy = along_mid + u * seg_len * dir_y
                    sx = lat + curve_amp * 0.55 * math.sin((u + 0.5) * math.pi * 1.5 + k) + turb_amp * 0.45 * math.sin(frame * 0.25 + k + u * 4.0)
                    pt = QPointF(sx, sy)
                    if step == 0:
                        qp.moveTo(pt)
                    else:
                        qp.lineTo(pt)
                    end_pt = pt
                painter.drawPath(qp)
                painter.drawLine(end_pt, QPointF(end_pt.x() - 5.0, end_pt.y() - dir_y * 7.5))
                painter.drawLine(end_pt, QPointF(end_pt.x() + 5.0, end_pt.y() - dir_y * 7.5))
                continue

            lat_base = 0.0 if n_streaks == 1 else ((k / float(n_streaks - 1)) * 2.0 - 1.0) * span_half * 0.78
            lat = max(-span_half * 0.9, min(span_half * 0.9, lat_base + rand01 * j_lat * span_half * 0.35))
            max_travel = math.sqrt(max(400.0, span_half * span_half - (0.0 if is_glob else lat * lat)))
            along_mid = (phase * 2.0 - 1.0) * max_travel * 0.85
            seg_len = max(18.0, min(max_travel * 0.7, (55.0 + strength * 0.75) * (1.0 + rand01 * 0.45 * j_len)))
            s_rad = rad_a + math.radians(rand01 * 16.0 * j_ang)
            s_ux, s_uy = math.cos(s_rad), -math.sin(s_rad)
            s_px, s_py = -s_uy, s_ux
            qp = QPainterPath()
            end_pt = QPointF()
            prev_pt = QPointF()
            wave_cycles = 2.6 if pattern == "wave_curve" else 1.2
            curve_scale = 1.0 if pattern == "wave_curve" else (0.15 if pattern == "arrows" else 0.6)
            for step in range(13):
                u = (step / 12.0) - 0.5
                s_along = along_mid + u * seg_len
                arc_off = curve_amp * curve_scale * math.sin((u + 0.5) * math.pi * wave_cycles + k * 0.8)
                flutter_off = (turb_amp * (0.25 if pattern == "arrows" else 1.0)) * math.sin(frame * 0.25 + k * 1.3 + u * 4.5)
                w_off = arc_off + flutter_off
                pt = QPointF(s_ux * s_along + s_px * (lat + w_off), s_uy * s_along + s_py * (lat + w_off))
                if step == 0:
                    qp.moveTo(pt)
                else:
                    qp.lineTo(pt)
                prev_pt = end_pt
                end_pt = pt
            painter.drawPath(qp)
            if pattern == "arrows":
                tip_ang = math.atan2(end_pt.y() - prev_pt.y(), end_pt.x() - prev_pt.x())
                for da in (2.55, -2.55):
                    painter.drawLine(end_pt, QPointF(end_pt.x() + math.cos(tip_ang + da) * 8.5, end_pt.y() + math.sin(tip_ang + da) * 8.5))

    if show_bones:
        is_sel = (layer.id == selected_layer_id)
        zone_col = QColor(56, 189, 248, 175 if is_sel else 95)
        if not is_glob:
            z_pen = QPen(zone_col, 1.8 if is_sel else 1.2, Qt.PenStyle.DashLine)
            z_pen.setCosmetic(True)
            painter.setPen(z_pen)
            painter.setBrush(QBrush(QColor(56, 189, 248, 22 if is_sel else 10)))
            painter.drawEllipse(QPointF(0.0, 0.0), r_eff, r_eff)
        arr_len = max(36.0, min(r_eff * 0.9, 28.0 + strength * 1.1))
        tip = QPointF(ux * arr_len, uy * arr_len)
        a_pen = QPen(QColor("#38BDF8"), 2.6 if is_sel else 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        a_pen.setCosmetic(True)
        painter.setPen(a_pen)
        painter.drawLine(QPointF(0.0, 0.0), tip)
        for da in (148.0, -148.0):
            ar = math.radians(ang + da)
            painter.drawLine(tip, QPointF(tip.x() + math.cos(ar) * 11.0, tip.y() - math.sin(ar) * 11.0))
        painter.setPen(QPen(QColor("#0F172A"), 1.5))
        painter.setBrush(QBrush(QColor("#E0F2FE" if is_sel else "#38BDF8")))
        painter.drawEllipse(QPointF(0.0, 0.0), 5.5, 5.5)

    painter.restore()
