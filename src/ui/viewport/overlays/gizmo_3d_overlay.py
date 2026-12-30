"""3D snap guide lines and X/Y/Z axis gizmo overlay."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF, QTransform

from src.core.interpolation.evaluator import evaluate_camera
from src.core.math.proj3d import DEFAULT_FOV, project_point_3d

if TYPE_CHECKING:
    from src.ui.viewport.widget import ViewportWidget


class Gizmo3DOverlay:
    """Renders 3D alignment snap guides and the interactive R/G/B X/Y/Z 3D axis gizmo."""

    def __init__(self, viewport: ViewportWidget) -> None:
        self._vp = viewport

    def draw_3d_snap_guides(self, painter: QPainter) -> None:
        """Draw Figma-style magenta 3D alignment guidelines when moving layers in 3D."""
        vp = self._vp
        if not vp._active_3d_snap_lines:
            return
        doc = vp._state.doc
        frame = float(vp._state.current_frame)
        cx, cy = doc.width / 2.0, doc.height / 2.0
        v3d_p = max(0.0, min(1.0, float(vp._state.view_3d_progress))) if vp._state.view_3d_enabled else 0.0
        cam = evaluate_camera(doc, frame)
        eff_yaw = cam.yaw_y + (vp._state.view_3d_yaw * v3d_p)
        eff_pitch = cam.pitch_x + (vp._state.view_3d_pitch * v3d_p)
        cam_qtf = QTransform()
        cam_qtf.translate(cx, cy)
        cam_qtf.scale(cam.zoom, cam.zoom)
        cam_qtf.rotate(-cam.rotation)
        cam_qtf.translate(-cx - cam.x, -cy - cam.y)

        def _p(pt3: tuple[float, float, float]) -> QPointF:
            px, py, _ = project_point_3d(pt3[0], pt3[1], pt3[2], cx, cy, eff_yaw, eff_pitch, DEFAULT_FOV)
            return cam_qtf.map(QPointF(px, py))

        inv_z = 1.0 / max(0.2, float(vp._view_zoom))
        painter.save()
        pen = QPen(QColor("#FF2D78"), 1.6 * inv_z, Qt.PenStyle.DashLine)
        pen.setCosmetic(True)
        painter.setPen(pen)
        for p3_a, p3_b, lbl in vp._active_3d_snap_lines:
            pa = _p(p3_a)
            pb = _p(p3_b)
            painter.drawLine(pa, pb)
            for pt in (pa, pb):
                s = 3.5 * inv_z
                painter.drawLine(QPointF(pt.x() - s, pt.y() - s), QPointF(pt.x() + s, pt.y() + s))
                painter.drawLine(QPointF(pt.x() - s, pt.y() + s), QPointF(pt.x() + s, pt.y() - s))
            mid = QPointF((pa.x() + pb.x()) * 0.5, (pa.y() + pb.y()) * 0.5)
            painter.save()
            painter.translate(mid)
            painter.scale(inv_z, inv_z)
            f = painter.font()
            f.setPointSize(8)
            f.setBold(True)
            painter.setFont(f)
            fm = painter.fontMetrics()
            tw = fm.horizontalAdvance(lbl) + 10
            th = fm.height() + 4
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor("#FF2D78")))
            painter.drawRoundedRect(QRectF(-tw * 0.5, -th - 4, tw, th), 4, 4)
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(QRectF(-tw * 0.5, -th - 4, tw, th), Qt.AlignmentFlag.AlignCenter, lbl)
            painter.restore()
        painter.restore()

    def draw_3d_axis_gizmo(self, painter: QPainter) -> None:
        """Draw R/G/B interactive 3D Axis Gizmo (X/Y/Z arrows) or 3D Rotate Trackball Rings on selected layer."""
        vp = self._vp
        from src.core.model.types import ToolType
        if vp._state.active_tool == ToolType.SCENE3D_ROTATE:
            self._draw_3d_rotate_rings(painter)
            return
        geom = vp._get_3d_axis_gizmo_geometry()
        if geom is None:
            return
        o_pt: QPointF = geom["origin"]
        inv_zoom = 1.0 / max(0.1, vp._view_zoom)
        drag = vp._gizmo_3d_drag
        active_ax = drag["axis"] if drag is not None else None
        hover_ax = vp._gizmo_3d_hover_axis

        painter.save()
        for key in ("z", "y", "x"):
            ax = geom["axes"][key]
            tip: QPointF = ax["tip"]
            if ax["len2d"] < 3.0 * inv_zoom:
                continue
            is_hi = (key == active_ax) or (key == hover_ax)
            col: QColor = ax["color"]
            pen = QPen(col.lighter(125) if is_hi else col, 3.0 if is_hi else 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.drawLine(o_pt, tip)

            ux, uy = ax["dir2d"]
            nx, ny = -uy, ux
            ah = (10.0 if is_hi else 8.0) * inv_zoom
            aw = (4.8 if is_hi else 3.8) * inv_zoom
            tri = QPolygonF([
                tip,
                QPointF(tip.x() - ux * ah + nx * aw, tip.y() - uy * ah + ny * aw),
                QPointF(tip.x() - ux * ah - nx * aw, tip.y() - uy * ah - ny * aw),
            ])
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(col.lighter(125) if is_hi else col)
            painter.drawPolygon(tri)

        painter.setPen(QPen(QColor("#0F172A"), 1.6 * inv_zoom))
        painter.setBrush(QColor("#F8FAFC"))
        painter.drawEllipse(o_pt, 4.6 * inv_zoom, 4.6 * inv_zoom)

        world_xf = painter.worldTransform()
        painter.setWorldMatrixEnabled(False)
        font = painter.font()
        font.setPixelSize(11)
        font.setBold(True)
        painter.setFont(font)
        for key in ("x", "y", "z"):
            ax = geom["axes"][key]
            if ax["len2d"] < 4.0 * inv_zoom:
                continue
            scr_tip = world_xf.map(ax["tip"])
            ux, uy = ax["dir2d"]
            lbl_pos = QPointF(scr_tip.x() + ux * 12.0, scr_tip.y() + uy * 12.0)
            painter.setPen(QColor("#0F172A"))
            painter.drawText(QRectF(lbl_pos.x() - 10, lbl_pos.y() - 9, 20, 18), Qt.AlignmentFlag.AlignCenter, ax["label"])
            painter.setPen(ax["color"])
            painter.drawText(QRectF(lbl_pos.x() - 11, lbl_pos.y() - 10, 20, 18), Qt.AlignmentFlag.AlignCenter, ax["label"])

        if drag is not None:
            scr_o = world_xf.map(o_pt)
            txt = f"{drag['axis'].upper()}: {drag['cur_val']:+.1f} px"
            fm = painter.fontMetrics()
            pill = QRectF(scr_o.x() + 14.0, scr_o.y() - fm.height() - 12.0, fm.horizontalAdvance(txt) + 14.0, fm.height() + 6.0)
            painter.setBrush(QColor(15, 23, 42, 230))
            painter.setPen(QPen(QColor("#38BDF8"), 1.0))
            painter.drawRoundedRect(pill, 4.0, 4.0)
            painter.setPen(QColor("#F8FAFC"))
            painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, txt)
        painter.restore()

    def _draw_3d_rotate_rings(self, painter: QPainter) -> None:
        """Draw Blender/Moho-style 3D Trackball Rotation Rings (Red X, Green Y, Cyan Z) around selected object."""
        vp = self._vp
        geom = vp._get_3d_rotate_rings_geometry()
        if geom is None:
            return
        o_pt: QPointF = geom["origin"]
        rad: float = geom["radius"]
        rings: dict[str, list[QPointF]] = geom["rings"]
        active_ax = getattr(vp, "_rot3d_active_axis", None)
        hover_ax = getattr(vp, "_rot3d_hover_axis", None)
        inv_zoom = 1.0 / max(0.15, float(vp._view_zoom))

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        # Soft translucent trackball sphere silhouette
        sphere_pen = QPen(QColor(148, 163, 184, 95), 1.0)
        sphere_pen.setCosmetic(True)
        painter.setPen(sphere_pen)
        painter.setBrush(QBrush(QColor(56, 189, 248, 18 if active_ax == "free" or hover_ax == "free" else 10)))
        painter.drawEllipse(o_pt, rad, rad)

        specs = (
            ("z", QColor("#38BDF8"), "Z"),
            ("y", QColor("#22C55E"), "Y"),
            ("x", QColor("#EF4444"), "X"),
        )
        for key, base_col, _lbl in specs:
            pts = rings.get(key)
            if not pts or len(pts) < 2:
                continue
            is_hi = (key == active_ax) or (key == hover_ax)
            col = base_col.lighter(130) if is_hi else base_col
            pen = QPen(col, 3.2 if is_hi else 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPolyline(QPolygonF(pts))

        # Center pivot dot
        p_pen = QPen(QColor("#0F172A"), 1.6 * inv_zoom)
        p_pen.setCosmetic(True)
        painter.setPen(p_pen)
        painter.setBrush(QColor("#F8FAFC"))
        painter.drawEllipse(o_pt, 4.0 * inv_zoom, 4.0 * inv_zoom)

        # Axis badges (X, Y, Z) at ring cardinal points
        world_xf = painter.worldTransform()
        painter.setWorldMatrixEnabled(False)
        font = painter.font()
        font.setPixelSize(11)
        font.setBold(True)
        painter.setFont(font)
        badge_idx = {"x": 10, "y": 0, "z": 30}
        for key, base_col, lbl in specs:
            pts = rings.get(key)
            if not pts:
                continue
            pt_b = world_xf.map(pts[badge_idx[key] % len(pts)])
            painter.setPen(QColor("#0F172A"))
            painter.drawText(QRectF(pt_b.x() - 9, pt_b.y() - 8, 20, 18), Qt.AlignmentFlag.AlignCenter, lbl)
            painter.setPen(base_col.lighter(130) if (key == active_ax or key == hover_ax) else base_col)
            painter.drawText(QRectF(pt_b.x() - 10, pt_b.y() - 9, 20, 18), Qt.AlignmentFlag.AlignCenter, lbl)
        painter.restore()
