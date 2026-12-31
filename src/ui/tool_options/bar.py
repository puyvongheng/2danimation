"""Context-sensitive Moho Pro tool options bar composed from modular OOP builders."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtWidgets import QCheckBox, QLabel, QLayout, QLayoutItem, QPushButton, QSizePolicy, QWidget

from src.core.interpolation.evaluator import evaluate_track
from src.core.model.layers import VectorLayer
from src.core.model.types import ToolType
from src.state.studio_state import StudioState
from src.ui.icons import make_tool_icon
from src.ui.tool_options.common_widgets import ToolOptionsWidgetsMixin
from src.ui.tool_options.draw_builders import DrawToolOptionsMixin
from src.ui.tool_options.fill_builders import FillToolOptionsMixin
from src.ui.tool_options.hints import get_tool_display_name
from src.ui.tool_options.layer_camera_builders import LayerCameraToolOptionsMixin
from src.ui.tool_options.rig_builders import RigToolOptionsMixin

_BONE_TOOLS = frozenset({
    ToolType.SELECT_BONE,
    ToolType.ADD_BONE,
    ToolType.POSE_BONE,
    ToolType.IK_POSE,
    ToolType.REPARENT_BONE,
    ToolType.BONE_STRENGTH,
    ToolType.OFFSET_BONE,
    ToolType.BIND_POINTS,
    ToolType.SKETCH_BONES,
})

_HIDE_COLOR_BOX_TOOLS = _BONE_TOOLS | frozenset({
    ToolType.SELECT,
    ToolType.TRANSFORM,
    ToolType.SET_ORIGIN,
    ToolType.ROTATE_LAYER_XY,
    ToolType.SHEAR_LAYER,
    ToolType.FOLLOW_PATH,
    ToolType.MOTION_PATH,
    ToolType.MOTION_ADD_POINT,
    ToolType.MOTION_SPACING,
    ToolType.CROP_IMAGE,
    ToolType.IMAGE_MASK,
    ToolType.PUPPET_WARP,
    ToolType.MAGIC_WAND,
    ToolType.SHAPE_BUILDER,
    ToolType.PARTICLE_TOOL,
    ToolType.WIND_FIELD,
    ToolType.DELETE_EDGE,
    ToolType.MAGNET,
    ToolType.POINT_REDUCTION,
    ToolType.CURVATURE,
    ToolType.FORCE,
    ToolType.SELECT_SHAPE,
    ToolType.PERSPECTIVE_POINTS,
    ToolType.SHEAR_POINTS,
    ToolType.BEND_POINTS,
    ToolType.CAMERA,
    ToolType.ZOOM_CAMERA,
    ToolType.ROLL_CAMERA,
    ToolType.PANTILT_CAMERA,
    ToolType.ORBIT_CAMERA,
    ToolType.DOLLY_CAMERA,
    ToolType.FOCUS_CAMERA,
    ToolType.FLY_CAMERA,
    ToolType.HAND,
    ToolType.ZOOM_WORKSPACE,
    ToolType.ROTATE_WORKSPACE,
    ToolType.ORBIT_WORKSPACE,
    ToolType.PANTILT_WORKSPACE,
    ToolType.SCENE3D_SELECT,
    ToolType.SCENE3D_ADD_MESH,
    ToolType.SCENE3D_EXTRUDE,
    ToolType.SCENE3D_ROTATE,
    ToolType.SCENE3D_ORBIT,
})


class _FlowLayout(QLayout):
    """Horizontal wrapping layout so ToolOptionsBar items wrap to line 2+ when narrow."""

    def __init__(self, parent: QWidget | None = None, spacing: int = 6) -> None:
        super().__init__(parent)
        self._items: list[QLayoutItem] = []
        self._spacing = spacing

    def addItem(self, item: QLayoutItem) -> None:  # type: ignore[override]
        self._items.append(item)

    def addSpacing(self, _size: int) -> None:
        pass

    def addStretch(self, _stretch: int = 0) -> None:
        pass

    def count(self) -> int:  # type: ignore[override]
        return len(self._items)

    def itemAt(self, index: int) -> QLayoutItem | None:  # type: ignore[override]
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int) -> QLayoutItem | None:  # type: ignore[override]
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self) -> Qt.Orientation:  # type: ignore[override]
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # type: ignore[override]
        return True

    def heightForWidth(self, width: int) -> int:  # type: ignore[override]
        return self._do_layout(QRect(0, 0, max(1, width), 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:  # type: ignore[override]
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:  # type: ignore[override]
        pw = self.parentWidget().width() if self.parentWidget() is not None and self.parentWidget().width() > 40 else 800
        return QSize(self.minimumSize().width(), self.heightForWidth(pw))

    def minimumSize(self) -> QSize:  # type: ignore[override]
        sz = QSize()
        for item in self._items:
            sz = sz.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return QSize(sz.width() + m.left() + m.right(), sz.height() + m.top() + m.bottom())

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        m = self.contentsMargins()
        eff = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x = eff.x()
        y = eff.y()
        line_h = 0
        sp = self._spacing
        for item in self._items:
            wid = item.widget()
            if wid is not None and wid.isHidden():
                continue
            isz = item.sizeHint()
            next_x = x + isz.width() + sp
            if next_x - sp > eff.right() and line_h > 0:
                x = eff.x()
                y += line_h + 4
                next_x = x + isz.width() + sp
                line_h = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), isz))
            x = next_x
            line_h = max(line_h, isz.height())
        return y + line_h - rect.y() + m.bottom()


class ToolOptionsBar(
    DrawToolOptionsMixin,
    FillToolOptionsMixin,
    RigToolOptionsMixin,
    LayerCameraToolOptionsMixin,
    ToolOptionsWidgetsMixin,
    QWidget,
):
    """Moho Pro-style context-sensitive tool options bar above the Stage."""

    def __init__(self, state: StudioState, viewport, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._viewport = viewport
        self._bind_pts_btn: QPushButton | None = None
        self._unbind_pts_btn: QPushButton | None = None
        self._bind_bone_btn: QPushButton | None = None
        self._bind_target_lbl: QLabel | None = None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        self._layout = _FlowLayout(self, spacing=6)
        self._layout.setContentsMargins(8, 3, 8, 3)
        self.setObjectName("ModernToolOptionsBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.apply_theme_styles()

        self._dirty_rebuild_timer = QTimer(self)
        self._dirty_rebuild_timer.setSingleShot(True)
        self._dirty_rebuild_timer.setInterval(80)
        self._dirty_rebuild_timer.timeout.connect(self._flush_dirty_rebuild)
        self._state.tool_changed.connect(lambda _t: self.rebuild())
        self._state.selection_changed.connect(self.rebuild)
        self._state.scene_dirty.connect(self._on_scene_dirty_rebuild)
        self._state.live_transform_changed.connect(self.sync_transform_spinboxes)
        self._last_was_f0 = self._state.current_frame == 0
        self._tf_spins: dict | None = None
        self._syncing_height = False
        self._last_ctx_key: tuple | None = None
        self._state.frame_changed.connect(self._on_frame_changed_rebuild)
        self._bind_poll = QTimer(self)
        self._bind_poll.setInterval(200)
        self._bind_poll.timeout.connect(self._sync_bind_points_buttons)
        self._bind_poll.start()
        self.rebuild()

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        bg = "#E8ECF1" if light else "#1C2029"
        bdr = "#CBD5E1" if light else "#282E3A"
        in_bg = "#FFFFFF" if light else "#11141A"
        in_bdr = "#CBD5E1" if light else "#2A313F"
        fg = "#0F172A" if light else "#E2E8F0"
        self.setStyleSheet(
            f"QWidget#ModernToolOptionsBar {{ background-color: {bg}; border-bottom: 1px solid {bdr}; color: {fg}; }}"
            "QWidget#ModernToolOptionsBar QPushButton { padding: 2px 8px; min-height: 20px; border-radius: 0px; }"
            "QWidget#ModernToolOptionsBar QLineEdit, QWidget#ModernToolOptionsBar QSpinBox, "
            "QWidget#ModernToolOptionsBar QDoubleSpinBox, QWidget#ModernToolOptionsBar QComboBox "
            f"{{ background-color: {in_bg}; border: 1px solid {in_bdr}; color: {fg}; border-radius: 0px; min-height: 20px; }}"
        )

    def _on_scene_dirty_rebuild(self) -> None:
        if self._state.is_playing:
            return
        self.sync_transform_spinboxes()
        if getattr(self._state, "is_interacting", False):
            return
        lw_sp = getattr(self, "_line_width_spin", None)
        if lw_sp is not None and self._state.active_tool == ToolType.LINE_WIDTH:
            try:
                lyr = self._state.get_selected_layer()
                sel_pts = set(getattr(self._viewport, "_selected_vector_points", set())) if self._viewport is not None else set()
                if not sel_pts and self._viewport is not None and getattr(self._viewport, "_active_vector_point", None) is not None:
                    sel_pts = {self._viewport._active_vector_point}
                if isinstance(lyr, VectorLayer) and sel_pts:
                    p0_i, pt0_i = next(iter(sel_pts))
                    if 0 <= p0_i < len(lyr.paths) and 0 <= pt0_i < len(lyr.paths[p0_i].points):
                        vp0 = lyr.paths[p0_i]
                        kw0 = f"{vp0.id}:{pt0_i}:width"
                        w_val = float(evaluate_track(lyr.point_tracks[kw0], float(self._state.current_frame))) if kw0 in lyr.point_tracks else vp0.points[pt0_i].width
                        lw_sp.blockSignals(True)
                        lw_sp.setValue(w_val * 100.0)
                        lw_sp.blockSignals(False)
            except RuntimeError:
                self._line_width_spin = None
        fw = self.focusWidget()
        if fw is not None and self.isAncestorOf(fw):
            return
        # Skip full widget teardown/rebuild if tool + layer + bone context didn't change
        ctx_key = (
            self._state.active_tool,
            getattr(self._state, "selected_layer_id", None),
            getattr(self._state, "selected_bone_id", None),
            getattr(self._state, "selected_path_idx", None),
            bool(getattr(self._state, "view_3d_enabled", False)),
            str(getattr(self._state, "repeat_mode", "none")),
        )
        if ctx_key == getattr(self, "_last_ctx_key", None) and self._state.active_tool not in (
            ToolType.BIND_POINTS,
            ToolType.SHAPE_BUILDER,
        ):
            return
        self._dirty_rebuild_timer.start()

    def _flush_dirty_rebuild(self) -> None:
        if self._state.is_playing:
            return
        from PySide6.QtWidgets import QApplication
        if QApplication.mouseButtons() != Qt.MouseButton.NoButton:
            self._dirty_rebuild_timer.start(90)
            return
        fw = self.focusWidget()
        if fw is not None and self.isAncestorOf(fw):
            return
        self.rebuild()

    def _on_frame_changed_rebuild(self, f: int) -> None:
        is_f0 = (f == 0)
        if is_f0 != self._last_was_f0:
            self._last_was_f0 = is_f0
            if not self._state.is_playing:
                self.rebuild()
                return
        if not self._state.is_playing:
            self.sync_transform_spinboxes()

    def _build_prefix_controls(self, tool: ToolType, is_bone_tool: bool) -> None:
        if tool == ToolType.SELECT:
            if self._viewport is not None:
                lasso_chk = QCheckBox("Lasso mode")
                lasso_chk.setChecked(bool(getattr(self._viewport, "_lasso_mode", False)))
                lasso_chk.toggled.connect(lambda c: setattr(self._viewport, "_lasso_mode", c))
                self._layout.addWidget(lasso_chk)
                self._layout.addWidget(self._btn("Select All", self._viewport.select_all_points))
                self._layout.addWidget(self._btn("Invert", self._viewport.invert_selected_points))
                self._layout.addWidget(self._btn("Clear", self._viewport.clear_point_selection))
        elif tool == ToolType.TRANSFORM_POINTS:
            if self._viewport is not None and getattr(self._viewport, "_pt_box_pivot", None) is not None:
                def _reset_pt_piv() -> None:
                    self._viewport._pt_box_pivot = None
                    self._viewport.update()
                    self.rebuild()
                self._layout.addWidget(self._btn("↺ Reset Pivot", _reset_pt_piv))
        elif tool == ToolType.TRANSFORM or is_bone_tool:
            self._add_bone_bind_panel_button()

    def rebuild(self) -> None:
        self.setUpdatesEnabled(False)
        try:
            self._clear()
            tool = self._state.active_tool
            self._last_ctx_key = (
                tool,
                getattr(self._state, "selected_layer_id", None),
                getattr(self._state, "selected_bone_id", None),
                getattr(self._state, "selected_path_idx", None),
                bool(getattr(self._state, "view_3d_enabled", False)),
                str(getattr(self._state, "repeat_mode", "none")),
            )
            tool_title = get_tool_display_name(tool)
            ico_lbl = QLabel()
            ico_lbl.setPixmap(make_tool_icon(tool).pixmap(18, 18))
            ico_lbl.setToolTip(tool_title)
            self._layout.addWidget(ico_lbl)
            name_lbl = QLabel(tool_title)
            name_lbl.setObjectName("ActiveToolNameLabel")
            name_lbl.setStyleSheet(
                "QLabel#ActiveToolNameLabel {"
                "  font-weight: bold;"
                "  font-size: 11px;"
                "  padding: 1px 6px 1px 2px;"
                "  border-right: 1px solid rgba(148, 163, 184, 0.35);"
                "  margin-right: 2px;"
                "}"
            )
            name_lbl.setToolTip(tool_title)
            self._layout.addWidget(name_lbl)

            is_bone_tool = tool in _BONE_TOOLS
            hide_color_boxes = tool in _HIDE_COLOR_BOX_TOOLS
            self._build_prefix_controls(tool, is_bone_tool)

            if not (
                self._build_draw_tool_options(tool)
                or self._build_fill_tool_options(tool)
                or self._build_rig_tool_options(tool)
                or self._build_layer_camera_tool_options(tool)
            ):
                pass

            self._add_repeat_controls()
            if tool == ToolType.TRANSFORM:
                self._add_attach_layer_to_joint_button()
            if tool in (ToolType.TRANSFORM, ToolType.TRANSFORM_POINTS, ToolType.SELECT, ToolType.RECTANGLE, ToolType.DRAW_SHAPE):
                self._add_box_corner_radius_control()
            if getattr(self._state, "view_3d_enabled", False) and tool in (ToolType.TRANSFORM, ToolType.SELECT, ToolType.HAND):
                self._add_3d_orbit_controls(include_camera_reset=False)
            if not hide_color_boxes:
                self._add_color_and_size_controls()

            self._layout.addStretch()
            from src.ui.i18n import localize_widget_tree
            localize_widget_tree(self)
        finally:
            self.setUpdatesEnabled(True)
        self._sync_wrapped_height()
        QTimer.singleShot(0, self, self._sync_wrapped_height)

    def _sync_wrapped_height(self) -> None:
        from shiboken6 import isValid
        if not isValid(self) or getattr(self, "_syncing_height", False):
            return
        w = self.width()
        if w > 40:
            self._syncing_height = True
            try:
                h = max(28, self._layout.heightForWidth(w))
                if self.minimumHeight() != h or self.maximumHeight() != h:
                    self.setFixedHeight(h)
                    self.updateGeometry()
                    p = self.parentWidget()
                    while p is not None:
                        p.updateGeometry()
                        if p.layout() is not None:
                            p.layout().activate()
                        if p.isWindow():
                            break
                        p = p.parentWidget()
            finally:
                self._syncing_height = False

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self._sync_wrapped_height()
