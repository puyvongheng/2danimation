from __future__ import annotations

from collections import OrderedDict
import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QConicalGradient, QImage, QLinearGradient, QPainter, QPen, QPolygonF, QRadialGradient, QTransform

from src.core.interpolation.evaluator import evaluate_layer_transform, evaluate_track
from src.core.math.proj3d import DEFAULT_FOV, project_point_3d
from src.core.model.document import Document
from src.core.model.layers import LightLayer

_LIGHT_LAYER_CACHE: OrderedDict[str, tuple[tuple, QImage, QImage | None]] = OrderedDict()
_LIGHT_LAYER_CACHE_MAX: int = 8


def configure_light_cache_limits(low_ram: bool) -> None:
    global _LIGHT_LAYER_CACHE_MAX
    _LIGHT_LAYER_CACHE_MAX = 4 if low_ram else 8
    while len(_LIGHT_LAYER_CACHE) > _LIGHT_LAYER_CACHE_MAX:
        _LIGHT_LAYER_CACHE.popitem(last=False)


def clear_light_layer_cache() -> None:
    _LIGHT_LAYER_CACHE.clear()


def _smooth_radial_gradient(center: QPointF, radius: float, color: QColor, peak_alpha: float, core: float) -> QRadialGradient:
    """Multi-stop smoothstep radial falloff (no visible banding/rings)."""
    grad = QRadialGradient(center, max(1.0, radius))
    core = max(0.0, min(0.9, core))
    steps = 10
    for i in range(steps + 1):
        t = i / float(steps)
        if t <= core:
            a = 1.0
        else:
            u = (t - core) / max(1e-4, 1.0 - core)
            s = 1.0 - (u * u * (3.0 - 2.0 * u))  # smoothstep falloff
            a = s * s
        c = QColor(color)
        c.setAlpha(int(max(0.0, min(255.0, peak_alpha * a))))
        grad.setColorAt(t, c)
    return grad


def _paint_soft_light_shape(
    img: QImage,
    apply_tf,
    lx: float,
    ly: float,
    rad: float,
    cone: float,
    dir_deg: float,
    soft: float,
    color: QColor,
    peak_alpha: float,
    core: float,
) -> None:
    """Paint a smooth radial light into img (half-res). Spot cones get feathered angular edges."""
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.scale(0.5, 0.5)
    apply_tf(p)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(_smooth_radial_gradient(QPointF(lx, ly), rad, color, peak_alpha, core)))
    p.drawEllipse(QPointF(lx, ly), rad, rad)
    if cone < 355.0:
        # Feather the cone edges with a conical alpha mask instead of a hard pie wedge
        half = (cone * 0.5) / 360.0
        feather = max(0.012, half * max(0.3, min(0.9, soft)))
        cg = QConicalGradient(QPointF(lx, ly), -dir_deg)
        opaque = QColor(0, 0, 0, 255)
        clear = QColor(0, 0, 0, 0)
        inner = max(0.0, half - feather)
        cg.setColorAt(0.0, opaque)
        cg.setColorAt(inner, opaque)
        cg.setColorAt(min(0.5, half + feather * 0.25), clear)
        cg.setColorAt(max(0.5, 1.0 - half - feather * 0.25), clear)
        cg.setColorAt(1.0 - inner, opaque)
        cg.setColorAt(1.0, opaque)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        p.setBrush(QBrush(cg))
        p.drawEllipse(QPointF(lx, ly), rad * 1.02, rad * 1.02)
    p.end()


def _blur_half_img(qimg: QImage, blur_px: float) -> QImage:
    if blur_px <= 0.5:
        return qimg
    try:
        import cv2
        src = qimg.convertToFormat(QImage.Format.Format_RGBA8888)
        ih, iw = src.height(), src.width()
        arr = np.frombuffer(
            src.constBits(), dtype=np.uint8, count=ih * src.bytesPerLine()
        ).reshape((ih, src.bytesPerLine()))[:, : iw * 4].reshape((ih, iw, 4))
        if blur_px > 12.0 and iw >= 32 and ih >= 32:
            sw, sh = max(8, iw // 2), max(8, ih // 2)
            small = cv2.resize(arr, (sw, sh), interpolation=cv2.INTER_AREA)
            k = max(3, int(round(blur_px * 0.45)) | 1)
            k = min(k, 81)
            small = cv2.GaussianBlur(small, (k, k), 0)
            arr = cv2.resize(small, (iw, ih), interpolation=cv2.INTER_LINEAR)
        else:
            k = max(3, int(round(blur_px * 0.85)) | 1)
            k = min(k, 151)
            arr = cv2.GaussianBlur(arr, (k, k), 0)
        return QImage(arr.data, iw, ih, iw * 4, QImage.Format.Format_RGBA8888).copy()
    except Exception:
        ih, iw = qimg.height(), qimg.width()
        shrink = max(2, min(20, int(blur_px * 0.3)))
        sm = qimg.scaled(
            max(4, iw // shrink),
            max(4, ih // shrink),
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        return sm.scaled(
            iw,
            ih,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )


def render_light_layer(
    painter: QPainter,
    layer: LightLayer,
    frame: float,
    doc: Document | None,
    smart_deltas: dict[str, float] | None = None,
    extra_qtf=None,
) -> None:
    """Render a 2D Spotlight / Campfire / Side Rim Light with ambient darkness cutout."""
    w = max(16, int(getattr(doc, "width", 1280)))
    h = max(16, int(getattr(doc, "height", 720)))
    sd = smart_deltas or {}

    def _lv(attr: str, default: float) -> float:
        trk = layer.tracks.get(attr) if getattr(layer, "tracks", None) else None
        base = float(evaluate_track(trk, frame)) if (trk is not None and trk.keyframes) else float(getattr(layer, attr, default))
        return base + float(sd.get(attr, 0.0))

    lx = _lv("light_x", w * 0.5)
    ly = _lv("light_y", h * 0.5)
    darkness = max(0.0, min(0.95, _lv("ambient_darkness", 0.78)))
    rad = max(20.0, _lv("radius", 280.0))
    soft = max(0.05, min(1.0, _lv("softness", 0.65)))
    inten = max(0.0, min(1.5, _lv("intensity", 0.85)))
    cone = max(5.0, min(360.0, _lv("cone_angle", 120.0)))
    dir_deg = _lv("direction_deg", 0.0)
    edge_blur = max(0.0, _lv("edge_blur", 18.0))
    flicker = max(0.0, min(1.0, float(getattr(layer, "flicker", 0.15))))
    if flicker > 0.005 and frame > 0.0:
        f_wave = math.sin(frame * 0.85) * 0.65 + math.cos(frame * 1.9) * 0.35
        rad *= 1.0 + flicker * 0.08 * f_wave
        inten *= 1.0 + flicker * 0.18 * f_wave

    tf = evaluate_layer_transform(layer, frame)
    tf.x += float(sd.get("x", 0.0))
    tf.y += float(sd.get("y", 0.0))
    tf.rotation += float(sd.get("rotation", 0.0))
    tf.scale_x += float(sd.get("scale_x", 0.0))
    tf.scale_y += float(sd.get("scale_y", 0.0))
    eff_op = max(0.0, min(1.0, float(tf.opacity) + float(sd.get("opacity", 0.0))))
    if eff_op <= 0.002:
        return
    ox = float(getattr(layer, "origin_x", 0.0))
    oy = float(getattr(layer, "origin_y", 0.0))
    amb_col_str = str(getattr(layer, "ambient_color", "#0A102A") or "#0A102A")
    lcol_str = str(getattr(layer, "light_color", "#FFB74D") or "#FFB74D")
    l_style = str(getattr(layer, "light_style", "spotlight") or "spotlight")
    light_z = _lv("light_z", 120.0)
    n_rays = max(0, min(20, int(round(_lv("volumetric_rays", 7.0)))))
    if abs(tf.rotate_x) > 1e-3 or abs(tf.rotate_y) > 1e-3:
        vx, vy, _vz = _compute_light_aim_3d(dir_deg, tf.rotation, tf.rotate_x, tf.rotate_y, light_z, rad, l_style)
        if math.hypot(vx, vy) > 1e-4:
            dir_deg = math.degrees(math.atan2(vy, vx))
        rad = max(36.0, rad * max(0.35, min(1.35, math.hypot(vx, vy) * 1.15)))
    eq_key = (
        (
            round(extra_qtf.m11(), 3), round(extra_qtf.m12(), 3), round(extra_qtf.m13(), 5),
            round(extra_qtf.m21(), 3), round(extra_qtf.m22(), 3), round(extra_qtf.m23(), 5),
            round(extra_qtf.dx(), 1), round(extra_qtf.dy(), 1), round(extra_qtf.m33(), 4),
        )
        if extra_qtf is not None
        else None
    )

    cache_key = (
        w, h, round(lx, 1), round(ly, 1), round(darkness, 3), round(rad, 1),
        round(soft, 3), round(inten, 3), round(cone, 2), round(dir_deg, 2),
        round(edge_blur, 1), amb_col_str, lcol_str, l_style, round(light_z, 1), n_rays,
        round(tf.x, 1), round(tf.y, 1), round(tf.rotation, 2),
        round(tf.rotate_x, 2), round(tf.rotate_y, 2),
        round(tf.scale_x, 3), round(tf.scale_y, 3), round(ox, 1), round(oy, 1),
        eq_key,
    )
    cached = _LIGHT_LAYER_CACHE.get(layer.id)
    if cached is not None and cached[0] == cache_key:
        _LIGHT_LAYER_CACHE.move_to_end(layer.id)
        mask, glow_img = cached[1], cached[2]
        painter.save()
        painter.setOpacity(painter.opacity() * eff_op)
        painter.drawImage(QRectF(0.0, 0.0, float(w), float(h)), mask)
        if glow_img is not None:
            painter.drawImage(QRectF(0.0, 0.0, float(w), float(h)), glow_img)
        painter.restore()
        return

    eff_extra_qtf = extra_qtf
    if extra_qtf is not None and not extra_qtf.isAffine():
        px_l, py_l = lx + tf.x, ly + tf.y
        step = 40.0
        p0 = extra_qtf.map(QPointF(px_l, py_l))
        px = extra_qtf.map(QPointF(px_l + step, py_l))
        py = extra_qtf.map(QPointF(px_l, py_l + step))
        m11, m12 = (px.x() - p0.x()) / step, (px.y() - p0.y()) / step
        m21, m22 = (py.x() - p0.x()) / step, (py.y() - p0.y()) / step
        eff_extra_qtf = QTransform(
            m11, m12,
            m21, m22,
            p0.x() - m11 * px_l - m21 * py_l,
            p0.y() - m12 * px_l - m22 * py_l,
        )

    def _apply_tf(pt_painter: QPainter) -> None:
        if eff_extra_qtf is not None:
            pt_painter.setTransform(eff_extra_qtf, True)
        pt_painter.translate(tf.x, tf.y)
        if abs(ox) > 1e-4 or abs(oy) > 1e-4:
            pt_painter.translate(ox, oy)
        if abs(tf.rotation) > 1e-4:
            pt_painter.rotate(tf.rotation)
        if abs(tf.scale_x - 1.0) > 1e-4 or abs(tf.scale_y - 1.0) > 1e-4:
            pt_painter.scale(tf.scale_x, tf.scale_y)
        if abs(ox) > 1e-4 or abs(oy) > 1e-4:
            pt_painter.translate(-ox, -oy)

    mw, mh = max(8, w // 2), max(8, h // 2)
    mask = QImage(mw, mh, QImage.Format.Format_ARGB32_Premultiplied)
    amb_col = QColor(amb_col_str)
    if not amb_col.isValid():
        amb_col = QColor("#0A102A")
    amb_col.setAlpha(int(darkness * 255))
    mask.fill(amb_col)

    glow_col = QColor(lcol_str)
    if not glow_col.isValid():
        glow_col = QColor("#FFB74D")

    # Smooth light cutout (rendered separately, then punched out of the ambient darkness)
    cut = QImage(mw, mh, QImage.Format.Format_ARGB32_Premultiplied)
    cut.fill(Qt.GlobalColor.transparent)
    core_cut = max(0.0, min(0.6, (1.0 - soft) * 0.55))
    _paint_soft_light_shape(cut, _apply_tf, lx, ly, rad, cone, dir_deg, soft, QColor(255, 255, 255), 255.0, core_cut)
    mp = QPainter(mask)
    mp.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
    mp.drawImage(0, 0, cut)
    mp.end()

    if edge_blur > 0.5:
        mask = _blur_half_img(mask, edge_blur)

    glow_img: QImage | None = None
    if inten > 0.01:
        glow_img = QImage(mw, mh, QImage.Format.Format_ARGB32_Premultiplied)
        glow_img.fill(Qt.GlobalColor.transparent)
        _paint_soft_light_shape(
            glow_img, _apply_tf, lx, ly, rad * 0.95, cone, dir_deg, soft,
            glow_col, min(220.0, inten * 130.0), 0.0,
        )
        if l_style == "god_rays" and n_rays > 0:
            z_span = max(0.55, min(2.0, 1.0 + light_z / 280.0))
            ray_cone = max(4.0, (cone / max(1, n_rays)) * 0.52)
            for ri in range(n_rays):
                t_r = (ri / max(1, n_rays - 1)) - 0.5 if n_rays > 1 else 0.0
                r_dir = dir_deg + t_r * (cone * 0.82)
                r_len = rad * z_span * (0.82 + 0.28 * math.cos(ri * 1.7))
                r_alpha = min(210.0, inten * (95.0 + 55.0 * (1.0 - abs(t_r) * 1.6)))
                _paint_soft_light_shape(
                    glow_img, _apply_tf, lx, ly, r_len, ray_cone, r_dir, max(0.45, soft),
                    glow_col, max(12.0, r_alpha), 0.05,
                )
        if edge_blur > 0.5:
            glow_img = _blur_half_img(glow_img, edge_blur)

    _LIGHT_LAYER_CACHE[layer.id] = (cache_key, mask, glow_img)
    _LIGHT_LAYER_CACHE.move_to_end(layer.id)
    while len(_LIGHT_LAYER_CACHE) > _LIGHT_LAYER_CACHE_MAX:
        _LIGHT_LAYER_CACHE.popitem(last=False)

    painter.save()
    painter.setOpacity(painter.opacity() * eff_op)
    painter.drawImage(QRectF(0.0, 0.0, float(w), float(h)), mask)
    if glow_img is not None:
        painter.drawImage(QRectF(0.0, 0.0, float(w), float(h)), glow_img)
    painter.restore()


def _compute_light_aim_3d(
    dir_deg: float,
    rot_z: float,
    rot_x: float,
    rot_y: float,
    light_z: float,
    rad: float,
    l_style: str,
) -> tuple[float, float, float]:
    """Compute normalized 3D aim direction vector from 2D direction + 3D layer rotation."""
    ar = math.radians(dir_deg)
    dx0, dy0 = math.cos(ar), math.sin(ar)
    dz0 = -min(0.55, max(0.15, float(light_z) / max(140.0, float(rad) * 0.7))) if l_style != "campfire" else 0.0
    rz, rx, ry = math.radians(rot_z), math.radians(rot_x), math.radians(rot_y)
    crz, srz = math.cos(rz), math.sin(rz)
    crx, srx = math.cos(rx), math.sin(rx)
    cry, sry = math.cos(ry), math.sin(ry)
    x1, y1, z1 = dx0 * crz - dy0 * srz, dx0 * srz + dy0 * crz, dz0
    y2, z2 = y1 * crx - z1 * srx, y1 * srx + z1 * crx
    vx, vy, vz = x1 * cry + z2 * sry, y2, -x1 * sry + z2 * cry
    nrm = math.sqrt(vx * vx + vy * vy + vz * vz)
    if nrm < 1e-6:
        return 0.0, 1.0, 0.0
    return vx / nrm, vy / nrm, vz / nrm


def render_light_layer_3d_gizmo(
    painter: QPainter,
    layer: LightLayer,
    frame: float,
    doc: Document | None,
    cx: float,
    cy: float,
    eff_yaw: float,
    eff_pitch: float,
    z_eff: float,
    v3d_p: float,
    is_selected: bool = False,
) -> None:
    """Render a Blender-style 3D volumetric light source, cone, and god-ray beams in 3D Orbit view."""
    w = max(16.0, float(getattr(doc, "width", 1280)))
    h = max(16.0, float(getattr(doc, "height", 720)))

    def _lv(attr: str, default: float) -> float:
        trk = layer.tracks.get(attr) if getattr(layer, "tracks", None) else None
        return float(evaluate_track(trk, frame)) if (trk is not None and trk.keyframes) else float(getattr(layer, attr, default))

    ltf = evaluate_layer_transform(layer, frame)
    wx = _lv("light_x", w * 0.5) + float(ltf.x)
    wy = _lv("light_y", h * 0.5) + float(ltf.y)
    light_z = _lv("light_z", 120.0)
    src_z = float(z_eff) + float(light_z)
    rad = max(36.0, _lv("radius", 280.0))
    cone = max(8.0, min(360.0, _lv("cone_angle", 120.0)))
    dir_deg = _lv("direction_deg", 0.0)
    inten = max(0.1, min(3.0, _lv("intensity", 1.15)))
    n_rays = max(3, min(14, int(round(_lv("volumetric_rays", 7.0)))))
    l_style = str(getattr(layer, "light_style", "spot") or "spot").lower()
    l_col = QColor(getattr(layer, "light_color", "#FFF0CC"))
    if not l_col.isValid():
        l_col = QColor("#FFF0CC")

    def _proj(x: float, y: float, z: float) -> QPointF:
        px, py, _ = project_point_3d(x, y, z, cx, cy, eff_yaw, eff_pitch, DEFAULT_FOV)
        return QPointF(px, py)

    p_src = _proj(wx, wy, src_z)
    p_ground = _proj(wx, wy, z_eff)

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    is_directional = (l_style == "god_rays") or (cone < 355.0)
    if is_directional:
        vx, vy, vz = _compute_light_aim_3d(dir_deg, ltf.rotation, ltf.rotate_x, ltf.rotate_y, light_z, rad, l_style)
        # Orthonormal basis (u, wb) perpendicular to aim vector v -> true 3D round cone
        upx, upy, upz = (0.0, 0.0, 1.0) if abs(vz) < 0.9 else (1.0, 0.0, 0.0)
        ux, uy, uz = vy * upz - vz * upy, vz * upx - vx * upz, vx * upy - vy * upx
        un = max(1e-6, math.sqrt(ux * ux + uy * uy + uz * uz))
        ux, uy, uz = ux / un, uy / un, uz / un
        wbx, wby, wbz = vy * uz - vz * uy, vz * ux - vx * uz, vx * uy - vy * ux

        reach = max(110.0, min(520.0, rad * 0.72))
        tx, ty, tz = wx + vx * reach, wy + vy * reach, src_z + vz * reach
        p_tgt = _proj(tx, ty, tz)
        half_ang = math.radians(min(72.0, cone * 0.5))
        base_r = max(36.0, reach * math.tan(half_ang))
        segs = 24
        ring_3d = [
            (
                tx + (ux * math.cos(2.0 * math.pi * i / segs) + wbx * math.sin(2.0 * math.pi * i / segs)) * base_r,
                ty + (uy * math.cos(2.0 * math.pi * i / segs) + wby * math.sin(2.0 * math.pi * i / segs)) * base_r,
                tz + (uz * math.cos(2.0 * math.pi * i / segs) + wbz * math.sin(2.0 * math.pi * i / segs)) * base_r,
            )
            for i in range(segs)
        ]
        ring_pts = [_proj(rx3, ry3, rz3) for rx3, ry3, rz3 in ring_3d]

        cone_grad = QLinearGradient(p_src, p_tgt)
        top_a = int(min(185, 95 * inten) * v3d_p)
        cone_grad.setColorAt(0.0, QColor(l_col.red(), l_col.green(), l_col.blue(), top_a))
        cone_grad.setColorAt(0.65, QColor(l_col.red(), l_col.green(), l_col.blue(), int(top_a * 0.35)))
        cone_grad.setColorAt(1.0, QColor(l_col.red(), l_col.green(), l_col.blue(), 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(cone_grad))
        for i in range(segs):
            painter.drawPolygon(QPolygonF([p_src, ring_pts[i], ring_pts[(i + 1) % segs]]))

        ray_a = int(min(210, 125 * inten) * v3d_p)
        ray_pen = QPen(QColor(l_col.red(), l_col.green(), l_col.blue(), ray_a), 2.0 if l_style == "god_rays" else 1.2)
        ray_pen.setCosmetic(True)
        painter.setPen(ray_pen)
        for ri in range(n_rays):
            ang_r = 2.0 * math.pi * ri / max(1, n_rays)
            rr_f = 0.65 if (ri % 2 == 0) else 0.35
            rx3 = tx + (ux * math.cos(ang_r) + wbx * math.sin(ang_r)) * (base_r * rr_f)
            ry3 = ty + (uy * math.cos(ang_r) + wby * math.sin(ang_r)) * (base_r * rr_f)
            rz3 = tz + (uz * math.cos(ang_r) + wbz * math.sin(ang_r)) * (base_r * rr_f)
            painter.drawLine(p_src, _proj(rx3, ry3, rz3))

        wire_col = QColor("#FBBF24") if is_selected else QColor(l_col.red(), l_col.green(), l_col.blue())
        wire_col.setAlpha(int((225 if is_selected else 145) * v3d_p))
        wpen = QPen(wire_col, 1.5 if is_selected else 1.1, Qt.PenStyle.DashLine)
        wpen.setCosmetic(True)
        painter.setPen(wpen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPolygon(QPolygonF(ring_pts))
        for i in (0, segs // 4, segs // 2, (3 * segs) // 4):
            painter.drawLine(p_src, ring_pts[i])
        painter.drawLine(p_src, p_tgt)
    else:
        gpen = QPen(QColor(l_col.red(), l_col.green(), l_col.blue(), int(150 * v3d_p)), 1.3, Qt.PenStyle.DashLine)
        gpen.setCosmetic(True)
        painter.setPen(gpen)
        painter.drawLine(p_src, p_ground)
        segs = 20
        sph_r = 38.0
        for plane in (0, 1, 2):
            pts = []
            for i in range(segs):
                a = 2.0 * math.pi * i / segs
                ca, sa = math.cos(a) * sph_r, math.sin(a) * sph_r
                if plane == 0:
                    pts.append(_proj(wx + ca, wy + sa, src_z))
                elif plane == 1:
                    pts.append(_proj(wx + ca, wy, src_z + sa))
                else:
                    pts.append(_proj(wx, wy + ca, src_z + sa))
            painter.drawPolygon(QPolygonF(pts))

    # Glowing 3D light source orb + rays
    halo = QRadialGradient(p_src, 22.0)
    halo.setColorAt(0.0, QColor(255, 255, 255, int(245 * v3d_p)))
    halo.setColorAt(0.38, QColor(l_col.red(), l_col.green(), l_col.blue(), int(205 * v3d_p)))
    halo.setColorAt(1.0, QColor(l_col.red(), l_col.green(), l_col.blue(), 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(halo))
    painter.drawEllipse(p_src, 22.0, 22.0)

    orb_pen = QPen(QColor("#FBBF24") if is_selected else QColor("#FFFFFF"), 1.8)
    orb_pen.setCosmetic(True)
    painter.setPen(orb_pen)
    painter.setBrush(QBrush(l_col))
    painter.drawEllipse(p_src, 7.0, 7.0)
    painter.restore()
