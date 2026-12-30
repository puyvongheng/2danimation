"""Canvas overlay renderer for Photoshop-style Puppet Warp triangular mesh & control pins."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen

from src.core.model.types import ToolType
from src.core.rigging.puppet_warp import eval_puppet_pin_state, solve_puppet_mesh_vertices

if TYPE_CHECKING:
    from src.ui.viewport.widget import ViewportWidget


class PuppetOverlay:
    """Renders Puppet Warp triangulated mesh wireframe and interactive pins over the target layer."""

    def __init__(self, viewport: ViewportWidget) -> None:
        self._vp = viewport

    def draw_puppet_overlay(self, painter: QPainter) -> None:
        vp = self._vp
        tool = vp._state.active_tool
        if tool not in (ToolType.PUPPET_WARP, ToolType.BIND_POINTS):
            return
        is_puppet_tool = tool == ToolType.PUPPET_WARP
        layer = vp._get_puppet_target_layer(ensure_mesh=is_puppet_tool)
        if layer is None or not layer.visible:
            return
        pm = getattr(layer, "puppet_mesh", None)
        if pm is None or not pm.rest_points or not pm.triangles:
            return
        if not is_puppet_tool and not pm.pins:
            return

        frame = float(vp._state.current_frame)
        rest_poses, curr_poses = vp._get_puppet_bone_poses(layer, frame)
        _rest, def_vecs, tris, _depths = solve_puppet_mesh_vertices(layer, frame, rest_poses=rest_poses, curr_poses=curr_poses)
        if not def_vecs or not tris:
            return

        qtf = vp._get_layer_world_qtransform(layer, frame)
        world_pts = [qtf.map(QPointF(v.x, v.y)) for v in def_vecs]

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # In BIND_POINTS, VectorOverlay already draws the single mesh wireframe; only draw wireframe in PUPPET_WARP
        if is_puppet_tool and getattr(pm, "show_mesh", True):
            seen_edges: set[tuple[int, int]] = set()
            lines_dark: list[tuple[QPointF, QPointF]] = []
            for a, b, c in tris:
                for u, v in ((a, b), (b, c), (c, a)):
                    key = (u, v) if u < v else (v, u)
                    if key in seen_edges:
                        continue
                    seen_edges.add(key)
                    if u < len(world_pts) and v < len(world_pts):
                        lines_dark.append((world_pts[u], world_pts[v]))

            # Dual-contrast wireframe like Photoshop: dark outer hairline + crisp light-gray mesh line
            dark_pen = QPen(QColor(15, 23, 42, 130), 2.0)
            dark_pen.setCosmetic(True)
            painter.setPen(dark_pen)
            for p0, p1 in lines_dark:
                painter.drawLine(p0, p1)

            light_pen = QPen(QColor(241, 245, 249, 205), 1.0)
            light_pen.setCosmetic(True)
            painter.setPen(light_pen)
            for p0, p1 in lines_dark:
                painter.drawLine(p0, p1)

        inv_z = 1.0 / max(0.1, vp._view_zoom)
        r_pin = 6.2 * inv_z
        active_id = getattr(vp, "_active_puppet_pin_id", None) if is_puppet_tool else None
        hover_id = getattr(vp, "_hover_puppet_pin_id", None) if is_puppet_tool else None
        sel_bind_pins: set[str] = getattr(vp, "_selected_bind_pin_ids", set()) if not is_puppet_tool else set()
        sel_bone_id = vp._state.selected_bone_id

        for pin in pm.pins:
            px, py, rot_deg, _depth = eval_puppet_pin_state(layer, pin, frame, rest_poses=rest_poses, curr_poses=curr_poses)
            wp = qtf.map(QPointF(px, py))
            is_active = (pin.id == active_id) or (pin.id in sel_bind_pins)
            is_hover = pin.id == hover_id
            pin_bid = getattr(pin, "bound_bone_id", None)

            if is_active:
                halo_col = QColor("#E8604A") if not is_puppet_tool else QColor(56, 189, 248, 210)
                halo_pen = QPen(halo_col, 2.2)
                halo_pen.setCosmetic(True)
                painter.setPen(halo_pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(wp, r_pin + 3.0 * inv_z, r_pin + 3.0 * inv_z)
            elif is_hover:
                hov_pen = QPen(QColor(250, 204, 21, 210), 1.8)
                hov_pen.setCosmetic(True)
                painter.setPen(hov_pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(wp, r_pin + 2.4 * inv_z, r_pin + 2.4 * inv_z)
            elif pin_bid:
                b_col = QColor("#FACC15") if (not is_puppet_tool and sel_bone_id and pin_bid == sel_bone_id) else (
                    QColor("#4ADE80") if not is_puppet_tool else QColor(6, 182, 212, 220)
                )
                bone_pen = QPen(b_col, 2.1)
                bone_pen.setCosmetic(True)
                painter.setPen(bone_pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(wp, r_pin + 2.3 * inv_z, r_pin + 2.3 * inv_z)

            # Outer pin disc (coral-red when selected in Bind Points, yellow/green tint or white otherwise)
            rim_pen = QPen(QColor("#0F172A"), 1.6)
            rim_pen.setCosmetic(True)
            painter.setPen(rim_pen)
            disc_col = "#E8604A" if (not is_puppet_tool and pin.id in sel_bind_pins) else "#FFFFFF"
            painter.setBrush(QBrush(QColor(disc_col)))
            painter.drawEllipse(wp, r_pin, r_pin)

            # Center dot
            painter.setPen(Qt.PenStyle.NoPen)
            if not is_puppet_tool and pin.id in sel_bind_pins:
                painter.setBrush(QBrush(QColor("#FFFFFF")))
                painter.drawEllipse(wp, 2.5 * inv_z, 2.5 * inv_z)
            elif not is_puppet_tool and pin_bid:
                dot_c = "#FACC15" if (sel_bone_id and pin_bid == sel_bone_id) else "#22C55E"
                painter.setBrush(QBrush(QColor(dot_c)))
                painter.drawEllipse(wp, 2.6 * inv_z, 2.6 * inv_z)
            elif is_active:
                painter.setBrush(QBrush(QColor("#0F172A")))
                painter.drawEllipse(wp, 2.7 * inv_z, 2.7 * inv_z)
            else:
                painter.setBrush(QBrush(QColor("#94A3B8")))
                painter.drawEllipse(wp, 1.9 * inv_z, 1.9 * inv_z)

            # Show Photoshop-style dashed rotation circle & handle tick while rotating or rotated
            if is_puppet_tool and is_active and (getattr(vp, "_puppet_drag_mode", None) == "rot" or abs(rot_deg) > 0.5):
                r_rot = 22.0 * inv_z
                r_pen = QPen(QColor(56, 189, 248, 200), 1.3, Qt.PenStyle.DashLine)
                r_pen.setCosmetic(True)
                painter.setPen(r_pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(wp, r_rot, r_rot)
                rad = math.radians(rot_deg)
                tick = QPointF(wp.x() + math.cos(rad) * r_rot, wp.y() + math.sin(rad) * r_rot)
                t_pen = QPen(QColor("#38BDF8"), 1.8)
                t_pen.setCosmetic(True)
                painter.setPen(t_pen)
                painter.drawLine(wp, tick)
                painter.setBrush(QBrush(QColor("#38BDF8")))
                painter.drawEllipse(tick, 3.0 * inv_z, 3.0 * inv_z)

        painter.restore()
