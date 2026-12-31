"""Modern Studio Motion Path trajectory, directional chevrons, timing beads, and keyframe diamond overlay."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPolygonF, QTransform

from src.core.interpolation.evaluator import evaluate_camera, evaluate_layer_transform, evaluate_track
from src.core.model.layers import BoneLayer, Layer, VectorLayer
from src.core.rigging.solver import solve_bone_layer_poses

if TYPE_CHECKING:
    from src.ui.viewport.widget import ViewportWidget


class MotionPathOverlay:
    """Renders modern past/future motion trajectories with spacing beads, directional arrows, diamond keyframes, and Bezier handles."""

    def __init__(self, viewport: ViewportWidget) -> None:
        self._vp = viewport

    @staticmethod
    def _diamond(pt: QPointF, r: float) -> QPolygonF:
        return QPolygonF([
            QPointF(pt.x(), pt.y() - r),
            QPointF(pt.x() + r, pt.y()),
            QPointF(pt.x(), pt.y() + r),
            QPointF(pt.x() - r, pt.y()),
        ])

    @staticmethod
    def _draw_frame_pill(painter: QPainter, stage_pt: QPointF, label: str, accent: QColor) -> None:
        """Draw a crisp screen-space frame number pill badge above a keyframe diamond."""
        painter.save()
        scr = painter.worldTransform().map(stage_pt)
        painter.setWorldMatrixEnabled(False)
        font = painter.font()
        font.setPixelSize(10)
        font.setBold(True)
        painter.setFont(font)
        fm = painter.fontMetrics()
        tw = fm.horizontalAdvance(label)
        th = fm.height()
        rect = QRectF(scr.x() - (tw + 10.0) * 0.5, scr.y() - th - 11.0, tw + 10.0, th + 3.0)
        painter.setPen(QPen(accent, 1.0))
        painter.setBrush(QBrush(QColor(15, 23, 42, 225)))
        painter.drawRect(rect)
        painter.setPen(QColor("#F8FAFC"))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)
        painter.restore()

    def _motion_anchor_stage_pt(
        self,
        layer: Layer,
        frame: float,
        base_local_c: QPointF | None = None,
    ) -> QPointF:
        """Return the exact motion trajectory anchor point without self-rotation/Auto-Orient distortion."""
        vp = self._vp
        tf = evaluate_layer_transform(layer, frame)
        ox = float(getattr(layer, "origin_x", 0.0))
        oy = float(getattr(layer, "origin_y", 0.0))
        pqtf = vp._get_parent_world_qtransform(layer, frame)
        chain = vp._geom.find_layer_chain(layer.id) or [layer]
        if len(chain) == 1:
            q_persp = vp._compute_layer_persp_qtransform(chain[0], frame)
            if not q_persp.isIdentity():
                pqtf = pqtf * q_persp
        if abs(ox) > 1e-4 or abs(oy) > 1e-4:
            return pqtf.map(QPointF(tf.x + ox, tf.y + oy))
        if base_local_c is None:
            base_local_c = vp._layer_local_center_offset(layer, frame)
        return pqtf.map(QPointF(tf.x + base_local_c.x(), tf.y + base_local_c.y()))

    def draw_trajectory_polyline(
        self,
        painter: QPainter,
        pts: list[tuple[int, QPointF]],
        key_frames: set[int],
        line_color: QColor,
        mk_kind: str = "layer",
        cam_zoom: float = 1.0,
    ) -> None:
        vp = self._vp
        if len(pts) < 2:
            return
        inv_zoom = 1.0 / max(0.1, vp._view_zoom * max(0.1, cam_zoom))
        cur_f = int(vp._state.current_frame)
        past_col = QColor("#38BDF8") if mk_kind == "layer" else QColor("#A78BFA")
        future_col = line_color
        dark_halo = QColor(15, 23, 42, 155)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # Split trajectory into Past (cool cyan/violet) & Future (emerald/lime) for instant reading
        past_path = QPainterPath()
        future_path = QPainterPath()
        full_path = QPainterPath(pts[0][1])
        for i in range(1, len(pts)):
            f_prev, p_prev = pts[i - 1]
            f_cur, p_cur = pts[i]
            full_path.lineTo(p_cur)
            target = past_path if f_cur <= cur_f else future_path
            if target.isEmpty():
                target.moveTo(p_prev)
            elif target.currentPosition() != p_prev:
                target.moveTo(p_prev)
            target.lineTo(p_cur)

        # 1. Unified dark contrast halo (razor-sharp on bright sky, wheat, & dark night!)
        halo_pen = QPen(dark_halo, 3.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        halo_pen.setCosmetic(True)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(halo_pen)
        painter.drawPath(full_path)

        # 2. Past curve (solid sleek line) + Future curve (subtle dashed/solid sleek line)
        if not past_path.isEmpty():
            p_pen = QPen(past_col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p_pen.setCosmetic(True)
            painter.setPen(p_pen)
            painter.drawPath(past_path)
        if not future_path.isEmpty():
            f_pen = QPen(future_col, 1.7, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            f_pen.setCosmetic(True)
            painter.setPen(f_pen)
            painter.drawPath(future_path)

        # 3. Directional flow chevrons every ~68 screen px along path
        min_arr_dist2 = (68.0 * inv_zoom) ** 2
        last_arr_pt = pts[0][1]
        arr_sz = 4.6 * inv_zoom
        for i in range(1, len(pts)):
            f_cur, p_cur = pts[i]
            dx = p_cur.x() - last_arr_pt.x()
            dy = p_cur.y() - last_arr_pt.y()
            if dx * dx + dy * dy < min_arr_dist2:
                continue
            f_prev, p_prev = pts[i - 1]
            sdx, sdy = p_cur.x() - p_prev.x(), p_cur.y() - p_prev.y()
            slen = math.hypot(sdx, sdy)
            if slen < 1e-3:
                continue
            ux, uy = sdx / slen, sdy / slen
            nx, ny = -uy, ux
            col_a = past_col if f_cur <= cur_f else future_col
            tri = QPolygonF([
                QPointF(p_cur.x() + ux * arr_sz, p_cur.y() + uy * arr_sz),
                QPointF(p_cur.x() - ux * arr_sz * 0.65 + nx * arr_sz * 0.62, p_cur.y() - uy * arr_sz * 0.65 + ny * arr_sz * 0.62),
                QPointF(p_cur.x() - ux * arr_sz * 0.65 - nx * arr_sz * 0.62, p_cur.y() - uy * arr_sz * 0.65 - ny * arr_sz * 0.62),
            ])
            a_pen = QPen(dark_halo, 1.4)
            a_pen.setCosmetic(True)
            painter.setPen(a_pen)
            painter.setBrush(QBrush(col_a))
            painter.drawPolygon(tri)
            last_arr_pt = p_cur

        # 4. In-between timing beads (clearly shows ease-in / ease-out speed spacing!)
        min_bead_dist2 = (8.5 * inv_zoom) ** 2
        last_bead_pt: QPointF | None = None
        sel_kf = getattr(vp, "_selected_motion_keyframe", None)
        sel_xs = getattr(vp, "_selected_motion_x_frames", set())
        bead_r = 1.9 * inv_zoom
        key_draw_list: list[tuple[int, QPointF]] = []
        sel_x_draw_list: list[QPointF] = []
        bead_pen = QPen(dark_halo, 1.1)
        bead_pen.setCosmetic(True)

        for f, pt in pts:
            if f in key_frames:
                key_draw_list.append((f, pt))
                last_bead_pt = pt
            elif (mk_kind, f) in sel_xs:
                sel_x_draw_list.append(pt)
                last_bead_pt = pt
            else:
                if last_bead_pt is not None:
                    dx = pt.x() - last_bead_pt.x()
                    dy = pt.y() - last_bead_pt.y()
                    if dx * dx + dy * dy < min_bead_dist2:
                        continue
                painter.setPen(bead_pen)
                painter.setBrush(QBrush(QColor("#F8FAFC")))
                painter.drawEllipse(pt, bead_r, bead_r)
                last_bead_pt = pt

        # 5. Selected timing override markers (bold coral diamond)
        sel_x_r = 4.2 * inv_zoom
        for pt in sel_x_draw_list:
            spen = QPen(QColor("#FFFFFF"), 1.3)
            spen.setCosmetic(True)
            painter.setPen(spen)
            painter.setBrush(QBrush(QColor("#F43F5E")))
            painter.drawPolygon(self._diamond(pt, sel_x_r))

        # 6. Keyframe diamond nodes + subtle F# pills on active/start/end keyframes
        first_f, last_f = pts[0][0], pts[-1][0]
        for f, pt in key_draw_list:
            is_cur = (f == cur_f)
            is_sel = (sel_kf is not None and f == sel_kf) or is_cur
            r = (5.4 if is_sel else 3.8) * inv_zoom
            d_poly = self._diamond(pt, r)
            # Outer dark rim
            h_pen = QPen(dark_halo, 2.6 if is_sel else 1.9)
            h_pen.setCosmetic(True)
            painter.setPen(h_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPolygon(d_poly)
            # Filled diamond (white core when active/selected!)
            node_accent = QColor("#F43F5E") if (sel_kf is not None and f == sel_kf) else (past_col if f <= cur_f else future_col)
            n_pen = QPen(node_accent if is_sel else QColor("#FFFFFF"), 1.5 if is_sel else 1.1)
            n_pen.setCosmetic(True)
            painter.setPen(n_pen)
            painter.setBrush(QBrush(QColor("#FFFFFF") if is_sel else node_accent))
            painter.drawPolygon(d_poly)
            if is_sel or (f in (first_f, last_f) and len(key_draw_list) >= 2):
                self._draw_frame_pill(painter, pt, f"F{f}", node_accent)

        painter.restore()

    def draw_motion_path(self, painter: QPainter) -> None:
        vp = self._vp
        vp._motion_path_samples.clear()
        vp._bone_motion_samples.clear()
        vp._motion_key_pts.clear()
        vp._motion_x_pts.clear()
        vp._motion_handle_pts.clear()
        if not getattr(vp._state, "show_motion_path", True):
            return
        layer = vp._state.get_selected_layer()
        if layer is None or not layer.visible:
            return

        doc = vp._state.doc
        cam = evaluate_camera(doc, float(vp._state.current_frame))
        cam_zoom = max(0.1, float(cam.zoom))
        cx_doc, cy_doc = doc.width / 2.0, doc.height / 2.0
        cam_qtf = QTransform()
        cam_qtf.translate(cx_doc, cy_doc)
        cam_qtf.scale(cam.zoom, cam.zoom)
        cam_qtf.rotate(-cam.rotation)
        cam_qtf.translate(-cx_doc - cam.x, -cy_doc - cam.y)
        painter.save()
        painter.setTransform(cam_qtf, True)
        try:
            self._draw_motion_path_inner(painter, layer, cam_qtf, cam_zoom)
        finally:
            painter.restore()

    def _draw_motion_path_inner(
        self,
        painter: QPainter,
        layer: Layer,
        cam_qtf: QTransform,
        cam_zoom: float,
    ) -> None:
        vp = self._vp

        tf_frames = {
            kf.frame
            for tr in (layer.tracks.get("x"), layer.tracks.get("y"), layer.tracks.get("z"))
            if tr is not None
            for kf in tr.keyframes
        }
        pt_frames: set[int] = set()
        if isinstance(layer, VectorLayer):
            pt_frames = {
                kf.frame
                for k, tr in layer.point_tracks.items()
                if k.endswith(":x") or k.endswith(":y")
                for kf in tr.keyframes
            }
        all_frames = sorted(tf_frames | pt_frames)
        sorted_tf = sorted(tf_frames)
        if len(all_frames) >= 2:
            f0, f1 = all_frames[0], all_frames[-1]
            step = max(1, (f1 - f0) // 160)
            tr_x_chk = layer.tracks.get("x")
            tr_y_chk = layer.tracks.get("y")
            tr_z_chk = layer.tracks.get("z")
            st_obj = vp._state
            cam_sig = (
                tuple(
                    (ck, round(float(ctr.default_value), 2), tuple((kf.frame, round(float(kf.value), 2)) for kf in ctr.keyframes))
                    for ck in ("pitch_x", "yaw_y", "x", "y", "zoom")
                    if (ctr := st_obj.doc.camera_tracks.get(ck)) is not None
                )
            )
            v3d_sig = (
                bool(getattr(st_obj, "view_3d_enabled", False)),
                round(float(getattr(st_obj, "view_3d_progress", 0.0)), 3),
                round(float(getattr(st_obj, "view_3d_yaw", 0.0)), 2),
                round(float(getattr(st_obj, "view_3d_pitch", 0.0)), 2),
                round(float(getattr(st_obj, "view_3d_explode", 0.0)), 3),
                cam_sig,
            )
            base_local_c = vp._layer_local_center_offset(layer, float(f0))
            cache_key = (
                layer.id,
                st_obj.selected_path_idx,
                len(all_frames),
                f0,
                f1,
                tuple((kf.frame, kf.value, kf.interpolation.value if hasattr(kf.interpolation, "value") else str(kf.interpolation)) for kf in tr_x_chk.keyframes) if tr_x_chk else (),
                tuple((kf.frame, kf.value, kf.interpolation.value if hasattr(kf.interpolation, "value") else str(kf.interpolation)) for kf in tr_y_chk.keyframes) if tr_y_chk else (),
                round(float(tr_z_chk.default_value), 2) if tr_z_chk else 0.0,
                tuple((kf.frame, kf.value) for kf in tr_z_chk.keyframes) if tr_z_chk else (),
                tuple(sorted((getattr(layer, "motion_handles", {}) or {}).items())),
                tuple(sorted((getattr(layer, "motion_timing", {}) or {}).items())),
                round(float(getattr(layer, "origin_x", 0.0)), 2),
                round(float(getattr(layer, "origin_y", 0.0)), 2),
                len(getattr(layer, "children", []) or ()),
                round(base_local_c.x(), 2),
                round(base_local_c.y(), 2),
                v3d_sig,
            )
            if getattr(vp, "_motion_cache_key", None) == cache_key:
                pts, c_samples, c_x_pts, c_key_pts = vp._motion_cache_data
            else:
                sample_frames = sorted(set(range(f0, f1 + 1, step)) | set(all_frames))
                pts = []
                c_samples = []
                c_x_pts = []
                c_key_pts = []
                for f in sample_frames:
                    ff = float(f)
                    center_pt = self._motion_anchor_stage_pt(layer, ff, base_local_c=base_local_c)
                    pts.append((f, center_pt))
                    if len(sorted_tf) >= 2:
                        seg_f0, seg_f1 = sorted_tf[0], sorted_tf[-1]
                        for si in range(len(sorted_tf) - 1):
                            if sorted_tf[si] <= f <= sorted_tf[si + 1]:
                                seg_f0, seg_f1 = sorted_tf[si], sorted_tf[si + 1]
                                break
                        c_samples.append((seg_f0, seg_f1, f, center_pt))
                        if f not in all_frames:
                            c_x_pts.append(("layer", seg_f0, seg_f1, f, center_pt))
                    if len(sorted_tf) >= 2 and f in tf_frames:
                        c_key_pts.append(("layer", f, center_pt))
                vp._motion_cache_key = cache_key
                vp._motion_cache_data = (pts, c_samples, c_x_pts, c_key_pts)
            cam_ident = cam_qtf.isIdentity()
            if cam_ident:
                vp._motion_path_samples.extend(c_samples)
                vp._motion_x_pts.extend(c_x_pts)
                vp._motion_key_pts.extend(c_key_pts)
            else:
                vp._motion_path_samples.extend((s0, s1, f, cam_qtf.map(p)) for s0, s1, f, p in c_samples)
                vp._motion_x_pts.extend((mk, s0, s1, f, cam_qtf.map(p)) for mk, s0, s1, f, p in c_x_pts)
                vp._motion_key_pts.extend((mk, f, cam_qtf.map(p)) for mk, f, p in c_key_pts)
            self.draw_trajectory_polyline(painter, pts, set(all_frames), QColor("#34D399"), mk_kind="layer", cam_zoom=cam_zoom)

            # Modern Bezier motion tangent handles (haloed dashed line + diamond tips!)
            if len(sorted_tf) >= 2 and getattr(layer, "motion_handles", None):
                inv_zoom = 1.0 / max(0.1, vp._view_zoom * cam_zoom)
                tr_x = layer.tracks.get("x")
                tr_y = layer.tracks.get("y")
                painter.save()
                painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                h_halo = QPen(QColor(15, 23, 42, 145), 2.4)
                h_halo.setCosmetic(True)
                h_line = QPen(QColor("#F8FAFC"), 1.2, Qt.PenStyle.DashLine)
                h_line.setCosmetic(True)
                h_rim = QPen(QColor("#0F172A"), 1.1)
                h_rim.setCosmetic(True)
                hr = 4.4 * inv_zoom
                for si in range(len(sorted_tf) - 1):
                    sf0, sf1 = sorted_tf[si], sorted_tf[si + 1]
                    if sf0 not in layer.motion_handles:
                        continue
                    dx1, dy1, dx2, dy2 = layer.motion_handles[sf0]
                    x0 = float(evaluate_track(tr_x, float(sf0))) if tr_x else 0.0
                    y0 = float(evaluate_track(tr_y, float(sf0))) if tr_y else 0.0
                    x1 = float(evaluate_track(tr_x, float(sf1))) if tr_x else 0.0
                    y1 = float(evaluate_track(tr_y, float(sf1))) if tr_y else 0.0
                    c0 = self._motion_anchor_stage_pt(layer, float(sf0), base_local_c=base_local_c)
                    c1 = self._motion_anchor_stage_pt(layer, float(sf1), base_local_c=base_local_c)
                    chain_m = vp._geom.find_layer_chain(layer.id) or [layer]
                    pq0 = vp._get_parent_world_qtransform(layer, float(sf0))
                    pq1 = vp._get_parent_world_qtransform(layer, float(sf1))
                    if len(chain_m) == 1:
                        qp0 = vp._compute_layer_persp_qtransform(chain_m[0], float(sf0))
                        qp1 = vp._compute_layer_persp_qtransform(chain_m[0], float(sf1))
                        if not qp0.isIdentity():
                            pq0 = pq0 * qp0
                        if not qp1.isIdentity():
                            pq1 = pq1 * qp1
                    h0_pt = c0 + (pq0.map(QPointF(x0 + dx1, y0 + dy1)) - pq0.map(QPointF(x0, y0)))
                    h1_pt = c1 + (pq1.map(QPointF(x1 + dx2, y1 + dy2)) - pq1.map(QPointF(x1, y1)))
                    for p_cur in (h_halo, h_line):
                        painter.setPen(p_cur)
                        painter.drawLine(c0, h0_pt)
                        painter.drawLine(c1, h1_pt)
                    painter.setPen(h_rim)
                    painter.setBrush(QBrush(QColor("#38BDF8")))
                    painter.drawPolygon(self._diamond(h0_pt, hr))
                    painter.drawPolygon(self._diamond(h1_pt, hr))
                    vp._motion_handle_pts.append((sf0, sf1, 0, h0_pt if cam_ident else cam_qtf.map(h0_pt)))
                    vp._motion_handle_pts.append((sf0, sf1, 1, h1_pt if cam_ident else cam_qtf.map(h1_pt)))
                painter.restore()

        if isinstance(layer, BoneLayer) and vp._state.selected_bone_id:
            bid = vp._state.selected_bone_id
            bone_frames = sorted({
                kf.frame
                for k, tr in layer.bone_tracks.items()
                if k.startswith(f"{bid}:")
                for kf in tr.keyframes
            })
            if len(bone_frames) >= 2:
                bf0, bf1 = bone_frames[0], bone_frames[-1]
                bstep = max(1, (bf1 - bf0) // 160)
                bsamples = sorted(set(range(bf0, bf1 + 1, bstep)) | set(bone_frames))
                bpts: list[tuple[int, QPointF]] = []
                cam_ident_b = cam_qtf.isIdentity()
                for f in bsamples:
                    ff = float(f)
                    pose = solve_bone_layer_poses(layer, ff).get(bid)
                    if pose is not None:
                        qtf = vp._get_layer_world_qtransform(layer, ff)
                        b_stage = qtf.map(QPointF(pose.tip.x, pose.tip.y))
                        b_hit = b_stage if cam_ident_b else cam_qtf.map(b_stage)
                        bpts.append((f, b_stage))
                        seg_f0, seg_f1 = bone_frames[0], bone_frames[-1]
                        for si in range(len(bone_frames) - 1):
                            if bone_frames[si] <= f <= bone_frames[si + 1]:
                                seg_f0, seg_f1 = bone_frames[si], bone_frames[si + 1]
                                break
                        vp._bone_motion_samples.append((seg_f0, seg_f1, f, b_hit))
                        if f in bone_frames:
                            vp._motion_key_pts.append(("bone", f, b_hit))
                        else:
                            vp._motion_x_pts.append(("bone", seg_f0, seg_f1, f, b_hit))
                self.draw_trajectory_polyline(painter, bpts, set(bone_frames), QColor("#F59E0B"), mk_kind="bone", cam_zoom=cam_zoom)
