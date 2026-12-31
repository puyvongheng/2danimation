from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFontComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox, MathSpinBox as QSpinBox

from src.core.interpolation.evaluator import evaluate_camera, evaluate_layer_transform, evaluate_track
from src.core.model.layers import BoneLayer, ParticleLayer, SwitchLayer, TextLayer, VectorLayer
from src.core.model.shapes import VectorPath
from src.core.model.types import InterpolationType
from src.state.studio_state import StudioState
from src.ui.components.align_bar import make_align_icon as _make_align_icon
from src.ui.components.collapsible import CollapsibleSection


class _ReferencePointWidget(QWidget):
    """Illustrator-style 3x3 Reference Point (Pivot/Origin) selector widget."""

    pointSelected = Signal(float, float)

    _NAMES = [
        ("Top Left", 0.0, 0.0), ("Top", 0.5, 0.0), ("Top Right", 1.0, 0.0),
        ("Left", 0.0, 0.5), ("Center", 0.5, 0.5), ("Right", 1.0, 0.5),
        ("Bottom Left", 0.0, 1.0), ("Bottom", 0.5, 1.0), ("Bottom Right", 1.0, 1.0),
    ]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(52, 52)
        self.setMouseTracking(True)
        self._active_idx = 4  # Center by default
        self._hover_idx: int | None = None

    def set_uv(self, u: float, v: float) -> None:
        best_i = 4
        best_d = 99.0
        for idx, (_lbl, pu, pv) in enumerate(self._NAMES):
            d = abs(u - pu) + abs(v - pv)
            if d < best_d:
                best_d = d
                best_i = idx
        if best_i != self._active_idx:
            self._active_idx = best_i
            self.update()

    def _hit_idx(self, pos) -> int:
        best_i = 4
        best_d = 999.0
        for idx in range(9):
            r, c = divmod(idx, 3)
            cx = 9.0 + c * 17.0
            cy = 9.0 + r * 17.0
            d = abs(pos.x() - cx) + abs(pos.y() - cy)
            if d < best_d:
                best_d = d
                best_i = idx
        return best_i

    def mouseMoveEvent(self, event) -> None:
        idx = self._hit_idx(event.position())
        if idx != self._hover_idx:
            self._hover_idx = idx
            self.setToolTip(f"Reference Point: {self._NAMES[idx][0]}")
            self.update()

    def leaveEvent(self, _event) -> None:
        self._hover_idx = None
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            idx = self._hit_idx(event.position())
            self._active_idx = idx
            self.update()
            _, u, v = self._NAMES[idx]
            self.pointSelected.emit(u, v)

    def paintEvent(self, _event) -> None:
        from PySide6.QtCore import QPointF
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        # Clean outer perimeter frame connecting the 8 outer round dots
        p.setPen(QPen(QColor("#64748B"), 1.3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(QRectF(9.0, 9.0, 34.0, 34.0))
        for idx in range(9):
            r, c = divmod(idx, 3)
            cx = 9.0 + c * 17.0
            cy = 9.0 + r * 17.0
            is_act = idx == self._active_idx
            is_hov = idx == self._hover_idx
            if is_act:
                # Soft drop shadow + larger white circle with vibrant pink ring
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(15, 23, 42, 95))
                p.drawEllipse(QPointF(cx + 0.8, cy + 1.0), 6.4, 6.4)
                p.setPen(QPen(QColor("#FF2E7E"), 2.1))
                p.setBrush(QBrush(QColor("#FFFFFF")))
                p.drawEllipse(QPointF(cx, cy), 5.8, 5.8)
            else:
                rad = 4.5 if is_hov else 4.0
                p.setPen(QPen(QColor("#F472B6"), 1.3) if is_hov else Qt.PenStyle.NoPen)
                p.setBrush(QBrush(QColor("#E2E8F0") if is_hov else QColor("#94A3B8")))
                p.drawEllipse(QPointF(cx, cy), rad, rad)
        p.end()


class PropertiesPanel(QWidget):
    """Inspector for Layer Transform, Vector Style (Fill/Stroke/Glow/Shadow), Bone, and Switch."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._updating = True

        outer = QVBoxLayout(self)
        outer.setContentsMargins(2, 2, 2, 2)
        outer.setSpacing(2)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(3)

        self._title = QLabel("No Layer Selected")
        self._title.setStyleSheet("font-weight: bold; font-size: 12px;")
        layout.addWidget(self._title)

        self._tf_group = CollapsibleSection("Transform (ទីតាំង / ទំហំ / 3D)", expanded=True)
        form = QFormLayout(self._tf_group.content)
        form.setContentsMargins(2, 2, 2, 2)
        form.setVerticalSpacing(3)
        form.setHorizontalSpacing(6)
        self._x_spin = self._make_spin(-5000, 5000, 1.0, "x")
        self._y_spin = self._make_spin(-5000, 5000, 1.0, "y")
        self._z_spin = self._make_spin(-5000, 5000, 10.0, "z")
        self._rot_spin = self._make_spin(-3600, 3600, 1.0, "rotation")
        self._rx_spin = self._make_spin(-85, 85, 2.0, "rotate_x")
        self._ry_spin = self._make_spin(-85, 85, 2.0, "rotate_y")
        self._sx_spin = self._make_spin(0.01, 50.0, 0.1, "scale_x")
        self._sy_spin = self._make_spin(0.01, 50.0, 0.1, "scale_y")
        self._op_spin = self._make_spin(0.0, 1.0, 0.05, "opacity")

        self._ref_point_widget = _ReferencePointWidget()
        self._ref_point_widget.pointSelected.connect(self._on_ref_point_selected)
        form.addRow("Origin / Pivot:", self._ref_point_widget)

        from PySide6.QtWidgets import QGridLayout
        self._xy_host = QWidget()
        self._xy_grid = QGridLayout(self._xy_host)
        self._xy_grid.setContentsMargins(0, 0, 0, 0)
        self._xy_grid.setHorizontalSpacing(6)
        self._xy_grid.setVerticalSpacing(3)
        self._x_lbl = QLabel("X:")
        self._y_lbl = QLabel("Y:")
        self._sx_lbl = QLabel("Scale X:")
        self._sy_lbl = QLabel("Scale Y:")
        self._is_wide_xy: bool | None = None
        self._relayout_transform_xy(False)
        form.addRow(self._xy_host)

        form.addRow("Z Depth (3D):", self._z_spin)
        form.addRow("Rotation:", self._rot_spin)
        form.addRow("3D Pitch (X):", self._rx_spin)
        form.addRow("3D Yaw (Side Y):", self._ry_spin)
        form.addRow("Opacity:", self._op_spin)

        self._keep_size_chk = QCheckBox("Keep Visual Size (3D Z)")
        self._keep_size_chk.toggled.connect(self._on_keep_size_toggled)
        form.addRow(self._keep_size_chk)

        self._face_camera_chk = QCheckBox("Face Camera (Billboard)")
        self._face_camera_chk.setToolTip("Always face the 3D camera when orbiting or pitching in 2.5D/3D space")
        self._face_camera_chk.toggled.connect(self._on_face_camera_toggled)
        form.addRow(self._face_camera_chk)

        self._switch_combo = QComboBox()
        self._switch_combo.currentIndexChanged.connect(self._on_switch_changed)
        self._switch_label = QLabel("Switch Pose:")
        form.addRow(self._switch_label, self._switch_combo)
        self._angle_switch_chk = QCheckBox("Auto Angle Switch (360°)")
        self._angle_switch_chk.toggled.connect(self._on_angle_switch_toggled)
        self._angle_mirror_chk = QCheckBox("Auto Mirror Left")
        self._angle_mirror_chk.toggled.connect(self._on_angle_switch_toggled)
        form.addRow(self._angle_switch_chk, self._angle_mirror_chk)

        self._mask_combo = QComboBox()
        self._mask_combo.addItem("None", "none")
        self._mask_combo.addItem("🎭 Mask Source (Add to Mask)", "mask")
        self._mask_combo.addItem("🎭 Mask Source (Add to Mask, Keep Invisible)", "mask_invisible")
        self._mask_combo.addItem("🎭 Group: Hide All (Clip)", "hide_all")
        self._mask_combo.addItem("🎭 Group: Reveal All (Exclude)", "reveal_all")
        self._mask_combo.currentIndexChanged.connect(self._on_mask_changed)
        form.addRow("Mask Mode:", self._mask_combo)

        self._blend_combo = QComboBox()
        for bm_id, bm_lbl in [("normal", "Normal"), ("multiply", "Multiply"), ("screen", "Screen"), ("overlay", "Overlay"), ("darken", "Darken"), ("lighten", "Lighten"), ("add", "Add")]:
            self._blend_combo.addItem(bm_lbl, bm_id)
        self._blend_combo.currentIndexChanged.connect(self._on_layer_fx_changed)
        form.addRow("Blend Mode:", self._blend_combo)

        self._layer_blur_spin = self._make_bone_spin(0.0, 50.0, 1.0, self._on_layer_fx_changed)
        form.addRow("Layer Blur:", self._layer_blur_spin)

        self._layer_shadow_chk = QCheckBox("Drop Shadow")
        self._layer_shadow_chk.toggled.connect(self._on_layer_fx_changed)
        self._layer_persp_chk = QCheckBox("Perspective Shadow")
        self._layer_persp_chk.toggled.connect(self._on_layer_fx_changed)
        form.addRow(self._layer_shadow_chk, self._layer_persp_chk)

        self._layer_mblur_chk = QCheckBox("Motion Blur")
        self._layer_mblur_chk.toggled.connect(self._on_layer_fx_changed)
        self._layer_wavy_chk = QCheckBox("Wavy / Noise")
        self._layer_wavy_chk.toggled.connect(self._on_layer_fx_changed)
        form.addRow(self._layer_mblur_chk, self._layer_wavy_chk)

        self._follow_path_combo = QComboBox()
        self._follow_path_combo.setToolTip("Select a VectorLayer path to follow (រត់តាមខ្សែ)")
        self._follow_path_combo.currentIndexChanged.connect(self._on_layer_fx_changed)
        self._follow_rot_chk = QCheckBox("Rotate to Path")
        self._follow_rot_chk.toggled.connect(self._on_layer_fx_changed)
        self._path_prog_spin = self._make_bone_spin(0.0, 1.0, 0.05, self._on_path_progress_changed)
        form.addRow("Follow Path:", self._follow_path_combo)
        form.addRow("Path Progress:", self._path_prog_spin)
        form.addRow(self._follow_rot_chk)
        layout.addWidget(self._tf_group)

        # 3D Camera Angles Group
        self._cam_group = CollapsibleSection("3D Camera Angle (ប្លង់កាម៉េរ៉ា 3D)", expanded=False)
        cform = QFormLayout(self._cam_group.content)
        self._cam_yaw = self._make_bone_spin(-75, 75, 2.0, lambda v: self._on_cam_changed("yaw_y", v))
        self._cam_pitch = self._make_bone_spin(-75, 75, 2.0, lambda v: self._on_cam_changed("pitch_x", v))
        self._cam_zoom = self._make_bone_spin(0.2, 5.0, 0.05, lambda v: self._on_cam_changed("zoom", v))
        self._cam_noise = self._make_bone_spin(0.0, 80.0, 1.0, lambda v: self._on_cam_changed("noise_amp", v))
        self._cam_noise.setToolTip("Handheld Camera Noise / Earthquake Shake (ញ័រកាមេរ៉ា)")
        cform.addRow("Side Yaw (Y):", self._cam_yaw)
        cform.addRow("Tilt Pitch (X):", self._cam_pitch)
        cform.addRow("Camera Zoom:", self._cam_zoom)
        cform.addRow("Camera Noise (Shake):", self._cam_noise)
        self._dof_chk = QCheckBox("Depth of Field (DSLR)")
        self._dof_chk.toggled.connect(self._on_dof_changed)
        self._dof_focus_spin = self._make_bone_spin(-2000.0, 2000.0, 50.0, self._on_dof_changed)
        cform.addRow(self._dof_chk)
        cform.addRow("Focus Distance (Z):", self._dof_focus_spin)

        from PySide6.QtCore import QSize
        from src.ui.icons import make_action_icon, make_tool_icon
        from src.core.model.types import ToolType

        preset_row = QHBoxLayout()
        for label, yaw, pitch in [("Front", 0.0, 0.0), ("Side L", -32.0, 0.0), ("Side R", 32.0, 0.0), ("Top 3D", 0.0, 28.0)]:
            pbtn = QPushButton(label)
            pbtn.setIcon(make_tool_icon(ToolType.CAMERA))
            pbtn.setIconSize(QSize(14, 14))
            pbtn.clicked.connect(lambda _c, y=yaw, p=pitch: self._apply_cam_preset(y, p))
            preset_row.addWidget(pbtn)
        cform.addRow(preset_row)
        layout.addWidget(self._cam_group)

        # Day / Sunset / Night Lighting Group
        self._light_group = CollapsibleSection("Day / Night Lighting (ពន្លឺ ថ្ងៃ/ល្ងាច/យប់)", expanded=False)
        lform = QFormLayout(self._light_group.content)
        self._darkness_spin = self._make_bone_spin(0.0, 0.9, 0.05, self._on_darkness_changed)
        lform.addRow("Darkness:", self._darkness_spin)
        from src.ui.modern_icons import make_studio_icon
        l_row = QHBoxLayout()
        for label, d, rgb, ic_nm in [
            ("Day (ថ្ងៃ)", 0.0, (10, 16, 42), "theme_sun"),
            ("Sunset (ល្ងាច)", 0.28, (210, 85, 35), "fx_sparkles"),
            ("Night (យប់)", 0.62, (10, 16, 48), "theme_moon"),
            ("Ghost (ខ្មោច)", 0.58, (12, 48, 76), "fog_cloud"),
        ]:
            lbtn = QPushButton(label)
            lbtn.setIcon(make_studio_icon(ic_nm, size=14))
            lbtn.setIconSize(QSize(14, 14))
            lbtn.clicked.connect(lambda _c, dv=d, col=rgb: self._apply_lighting_preset(dv, col))
            l_row.addWidget(lbtn)
        lform.addRow(l_row)
        layout.addWidget(self._light_group)

        # Vector Shape Style Inspector
        self._vec_group = CollapsibleSection("Vector Shape Style", expanded=True)
        vform = QFormLayout(self._vec_group.content)
        self._shape_combo = QComboBox()
        self._shape_combo.currentIndexChanged.connect(lambda _i: self._sync_vector_fields())
        vform.addRow("Shape:", self._shape_combo)

        self._liquid_chk = QCheckBox("Liquid Shapes (Moho 14)")
        self._liquid_chk.toggled.connect(self._on_liquid_toggled)
        self._liquid_op_combo = QComboBox()
        for op_id, op_lbl in [
            ("combine", "Combine (Union)"),
            ("subtract", "Subtract (Cut)"),
            ("intersect", "Intersect"),
            ("blend", "Blend (Soft Liquid)"),
        ]:
            self._liquid_op_combo.addItem(op_lbl, op_id)
        self._liquid_op_combo.currentIndexChanged.connect(self._on_vec_style_changed)
        vform.addRow(self._liquid_chk, self._liquid_op_combo)

        self._curver_chk = QCheckBox("Curver Layer (Moho 14)")
        self._curver_chk.toggled.connect(self._on_curver_toggled)
        self._comp_curver_chk = QCheckBox("Compressible")
        self._comp_curver_chk.toggled.connect(self._on_curver_toggled)
        vform.addRow(self._curver_chk, self._comp_curver_chk)

        self._mesh_chk = QCheckBox("Quad / Warp Mesh")
        self._mesh_chk.toggled.connect(self._on_mesh_toggled)
        vform.addRow("Mesh Warp:", self._mesh_chk)

        self._vec3d_combo = QComboBox()
        for m_id, m_lbl in [("none", "Flat 2D"), ("extrude", "3D Extrude"), ("inflate", "3D Inflate"), ("lathe", "3D Lathe")]:
            self._vec3d_combo.addItem(m_lbl, m_id)
        self._vec3d_combo.currentIndexChanged.connect(self._on_vec3d_changed)
        self._vec3d_depth_spin = self._make_bone_spin(2.0, 120.0, 2.0, self._on_vec3d_changed)
        vform.addRow("Vector 3D:", self._vec3d_combo)
        vform.addRow("3D Depth:", self._vec3d_depth_spin)

        self._fill_chk = QCheckBox("Enable Fill")
        self._fill_chk.toggled.connect(self._on_vec_style_changed)
        self._fill_col_btn = QPushButton("Fill Color")
        self._fill_col_btn.clicked.connect(lambda: self._pick_vec_color("fill"))
        vform.addRow(self._fill_chk, self._fill_col_btn)

        self._stroke_chk = QCheckBox("Enable Stroke")
        self._stroke_chk.toggled.connect(self._on_vec_style_changed)
        self._stroke_col_btn = QPushButton("Stroke Color")
        self._stroke_col_btn.clicked.connect(lambda: self._pick_vec_color("stroke"))
        vform.addRow(self._stroke_chk, self._stroke_col_btn)

        self._stroke_w_spin = self._make_bone_spin(0.0, 50.0, 0.5, self._on_vec_style_changed)
        self._vec_op_spin = self._make_bone_spin(0.0, 1.0, 0.05, self._on_vec_style_changed)
        self._curv_spin = self._make_bone_spin(0.0, 1.0, 0.05, self._on_vec_anim_changed)
        self._exp_spin = self._make_bone_spin(0.0, 1.0, 0.05, self._on_vec_anim_changed)
        vform.addRow("Stroke Width (Key):", self._stroke_w_spin)
        vform.addRow("Shape Opacity:", self._vec_op_spin)
        vform.addRow("Curvature (Key):", self._curv_spin)
        vform.addRow("Exposure (Key):", self._exp_spin)

        self._grad_chk = QCheckBox("Gradient Fill")
        self._grad_chk.toggled.connect(self._on_vec_style_changed)
        self._grad_col_btn = QPushButton("Gradient End")
        self._grad_col_btn.clicked.connect(lambda: self._pick_vec_color("grad"))
        self._grad_ang_spin = self._make_bone_spin(-360.0, 360.0, 15.0, self._on_vec_style_changed)
        vform.addRow(self._grad_chk, self._grad_col_btn)
        vform.addRow("Gradient Angle:", self._grad_ang_spin)

        self._glow_chk = QCheckBox("Glow")
        self._glow_chk.toggled.connect(self._on_vec_style_changed)
        self._glow_col_btn = QPushButton("Glow Color")
        self._glow_col_btn.clicked.connect(lambda: self._pick_vec_color("glow"))
        self._glow_w_spin = self._make_bone_spin(0.0, 150.0, 2.0, self._on_vec_style_changed)
        self._glow_blur_spin = self._make_bone_spin(0.0, 120.0, 2.0, self._on_vec_style_changed)
        self._glow_int_spin = self._make_bone_spin(0.0, 2.5, 0.05, self._on_vec_style_changed)
        self._glow_spread_spin = self._make_bone_spin(0.0, 1.0, 0.05, self._on_vec_style_changed)
        vform.addRow(self._glow_chk, self._glow_col_btn)
        vform.addRow("Glow Size:", self._glow_w_spin)
        vform.addRow("Glow Blur:", self._glow_blur_spin)
        vform.addRow("Glow Intensity:", self._glow_int_spin)
        vform.addRow("Glow Spread:", self._glow_spread_spin)

        self._shadow_chk = QCheckBox("Shadow")
        self._shadow_chk.toggled.connect(self._on_vec_style_changed)
        self._shadow_col_btn = QPushButton("Shadow Color")
        self._shadow_col_btn.clicked.connect(lambda: self._pick_vec_color("shadow"))
        self._shadow_x_spin = self._make_bone_spin(-100.0, 100.0, 1.0, self._on_vec_style_changed)
        self._shadow_y_spin = self._make_bone_spin(-100.0, 100.0, 1.0, self._on_vec_style_changed)
        vform.addRow(self._shadow_chk, self._shadow_col_btn)
        vform.addRow("Shadow X:", self._shadow_x_spin)
        vform.addRow("Shadow Y:", self._shadow_y_spin)

        self._soft_edge_spin = self._make_bone_spin(0.0, 40.0, 1.0, self._on_vec_style_changed)
        vform.addRow("Soft Edge:", self._soft_edge_spin)
        tex_btn = QPushButton("Image Texture...")
        tex_btn.clicked.connect(self._pick_vec_texture)
        clear_tex_btn = QPushButton("Clear Texture")
        clear_tex_btn.clicked.connect(self._clear_vec_texture)
        vform.addRow(tex_btn, clear_tex_btn)
        self._tex_repeat_combo = QComboBox()
        self._tex_repeat_combo.addItem("Tile (តម្រៀបពេញ)", "tile")
        self._tex_repeat_combo.addItem("Don't repeat (រូបតែមួយ)", "dont_repeat")
        self._tex_repeat_combo.currentIndexChanged.connect(self._on_vec_style_changed)
        self._tex_scale_spin = self._make_bone_spin(0.1, 5.0, 0.1, self._on_vec_style_changed)
        self._tex_scale_spin.setValue(1.0)
        vform.addRow("Texture Mode:", self._tex_repeat_combo)
        vform.addRow("Texture Scale:", self._tex_scale_spin)
        reset_vec_btn = QPushButton("Reset Shape Points to Default")
        reset_vec_btn.clicked.connect(self._on_reset_vector_points)
        vform.addRow(reset_vec_btn)
        layout.addWidget(self._vec_group)

        # Advanced Bone Inspector Group
        self._bone_group = CollapsibleSection("Selected Bone", expanded=True)
        bform = QFormLayout(self._bone_group.content)
        self._bone_name_edit = QLineEdit()
        self._bone_name_edit.editingFinished.connect(self._on_bone_props_changed)
        self._bone_parent_combo = QComboBox()
        self._bone_parent_combo.currentIndexChanged.connect(self._on_bone_parent_changed)
        self._bone_angle_spin = self._make_bone_spin(-3600, 3600, 2.0, self._on_bone_angle_changed)
        self._bone_len_spin = self._make_bone_spin(5, 1000, 5.0, self._on_bone_props_changed)
        self._bone_str_spin = self._make_bone_spin(0, 1000, 10.0, self._on_bone_props_changed)

        self._limit_chk = QCheckBox("Angle Limits")
        self._limit_chk.toggled.connect(self._on_bone_props_changed)
        self._min_ang_spin = self._make_bone_spin(-180, 180, 5.0, self._on_bone_props_changed)
        self._max_ang_spin = self._make_bone_spin(-180, 180, 5.0, self._on_bone_props_changed)

        bform.addRow("Name:", self._bone_name_edit)
        bform.addRow("Parent:", self._bone_parent_combo)
        bform.addRow("Angle:", self._bone_angle_spin)
        bform.addRow("Length:", self._bone_len_spin)
        bform.addRow("Strength:", self._bone_str_spin)
        bform.addRow(self._limit_chk)
        bform.addRow("Min Angle:", self._min_ang_spin)
        bform.addRow("Max Angle:", self._max_ang_spin)

        self._dyn_chk = QCheckBox("Bone Dynamics (Moho 14)")
        self._dyn_chk.toggled.connect(self._on_bone_props_changed)
        self._dyn_torque_spin = self._make_bone_spin(0.1, 10.0, 0.2, self._on_bone_props_changed)
        self._dyn_spring_spin = self._make_bone_spin(0.0, 10.0, 0.2, self._on_bone_props_changed)
        self._dyn_damp_spin = self._make_bone_spin(0.1, 10.0, 0.2, self._on_bone_props_changed)
        self._dyn_weight_spin = self._make_bone_spin(0.1, 10.0, 0.2, self._on_bone_props_changed)
        self._dyn_grav_spin = self._make_bone_spin(-5.0, 5.0, 0.2, self._on_bone_props_changed)
        self._wind_str_spin = self._make_bone_spin(0.0, 20.0, 0.5, self._on_bone_props_changed)
        self._wind_dir_spin = self._make_bone_spin(-180.0, 180.0, 15.0, self._on_bone_props_changed)
        bform.addRow(self._dyn_chk)
        bform.addRow("Torque Force:", self._dyn_torque_spin)
        bform.addRow("Spring Force:", self._dyn_spring_spin)
        bform.addRow("Damping:", self._dyn_damp_spin)
        bform.addRow("Weight:", self._dyn_weight_spin)
        bform.addRow("Gravity:", self._dyn_grav_spin)
        bform.addRow("Wind Strength:", self._wind_str_spin)
        bform.addRow("Wind Direction (°):", self._wind_dir_spin)

        self._ctrl_bone_combo = QComboBox()
        self._ctrl_bone_combo.currentIndexChanged.connect(self._on_bone_props_changed)
        self._ctrl_scale_spin = self._make_bone_spin(-5.0, 5.0, 0.25, self._on_bone_props_changed)
        self._ctrl_delay_spin = self._make_bone_spin(-60.0, 60.0, 1.0, self._on_bone_props_changed)
        bform.addRow("Control Bone:", self._ctrl_bone_combo)
        bform.addRow("Control Scale:", self._ctrl_scale_spin)
        bform.addRow("Control Delay (f):", self._ctrl_delay_spin)

        self._indep_angle_chk = QCheckBox("Independent Angle")
        self._indep_angle_chk.setToolTip("Keep bone world angle fixed when parent rotates (e.g. flat feet)")
        self._indep_angle_chk.toggled.connect(self._on_bone_props_changed)
        self._target_bone_combo = QComboBox()
        self._target_bone_combo.setToolTip("IK Target Bone (locks foot/hand to target bone)")
        self._target_bone_combo.currentIndexChanged.connect(self._on_bone_props_changed)
        self._vitruvian_edit = QLineEdit()
        self._vitruvian_edit.setPlaceholderText("e.g. Arm_Pose")
        self._vitruvian_edit.editingFinished.connect(self._on_bone_props_changed)
        self._bone_color_btn = QPushButton("Bone Color...")
        self._bone_color_btn.clicked.connect(self._pick_bone_color)
        self._bone_shy_chk = QCheckBox("Shy Bone (លាក់បណ្តោះអាសន្ន)")
        self._bone_shy_chk.toggled.connect(self._on_bone_props_changed)
        self._squash_chk = QCheckBox("Squash & Stretch Scaling")
        self._squash_chk.toggled.connect(self._on_bone_props_changed)
        bform.addRow(self._indep_angle_chk)
        bform.addRow("Target Bone (IK):", self._target_bone_combo)
        bform.addRow("Vitruvian Group:", self._vitruvian_edit)
        bform.addRow(self._squash_chk)
        bform.addRow(self._bone_color_btn, self._bone_shy_chk)
        layout.addWidget(self._bone_group)

        # Khmer Text & Motion Typing Group
        self._text_group = CollapsibleSection("Khmer Text & Motion Typing (អក្សរខ្មែរ)", expanded=False)
        tform = QFormLayout(self._text_group.content)
        self._text_edit = QLineEdit()
        self._text_edit.textChanged.connect(self._on_text_props_changed)
        self._text_font_combo = QFontComboBox()
        self._text_font_combo.currentFontChanged.connect(self._on_text_props_changed)
        self._text_size_spin = self._make_bone_spin(8.0, 200.0, 2.0, self._on_text_props_changed)
        self._text_align_combo = QComboBox()
        for aid, albl in [("left", "Left (ឆ្វេង)"), ("center", "Center (កណ្តាល)"), ("right", "Right (ស្តាំ)")]:
            self._text_align_combo.addItem(albl, aid)
        self._text_align_combo.currentIndexChanged.connect(self._on_text_props_changed)
        self._text_bold_chk = QCheckBox("Bold")
        self._text_bold_chk.toggled.connect(self._on_text_props_changed)
        self._text_italic_chk = QCheckBox("Italic")
        self._text_italic_chk.toggled.connect(self._on_text_props_changed)
        self._text_motion_combo = QComboBox()
        for mid, mlbl in [
            ("pop", "Pop Bounce (លោត Pop ឡើង)"),
            ("zoom_punch", "Zoom Punch / Slam (ទម្លាក់ Slam)"),
            ("slide_up", "Slide Up Reveal (រុញឡើងពីក្រោម)"),
            ("slide_left_whip", "Slide Left Whip (ក្រវាត់ពីស្តាំ)"),
            ("typing", "Typewriter Reveal (វាយអក្សរ)"),
            ("elastic_stretch", "Elastic Stretch (យឺតកៅស៊ូ)"),
            ("glitch", "Glitch Flash In (ភ្លឹបភ្លែត Glitch)"),
            ("flip_3d_x", "3D Flip X (បត់ 3D)"),
            ("blur_focus", "Blur Focus In (ព្រាល→ច្បាស់)"),
            ("wave", "Wave Tilt / Swing (រលកយោល)"),
            ("bounce", "Drop Bounce (ធ្លាក់លោត)"),
            ("rotate_spin", "Rotate Spin In (បង្វិលចូល)"),
            ("word_pop", "Word Pop (លោតម្ដងមួយពាក្យ)"),
            ("char_wave", "Char Wave (រលកអក្សរ)"),
            ("type_bounce", "Type Bounce (វាយលោត)"),
            ("reveal_clip", "Reveal Clip (បើកបាំង)"),
            ("fade", "Fade In (លេចឡើង)"),
            ("none", "Static (ធម្មតា)"),
        ]:
            self._text_motion_combo.addItem(mlbl, mid)
        self._text_motion_combo.currentIndexChanged.connect(self._on_text_props_changed)
        self._text_start_spin = QSpinBox()
        self._text_start_spin.setRange(0, 10000)
        self._text_start_spin.valueChanged.connect(self._on_text_props_changed)
        self._text_end_spin = QSpinBox()
        self._text_end_spin.setRange(-1, 10000)
        self._text_end_spin.setSpecialValueText("Forever (-1)")
        self._text_end_spin.valueChanged.connect(self._on_text_props_changed)
        self._text_speed_spin = self._make_bone_spin(0.05, 5.0, 0.1, self._on_text_props_changed)
        self._text_cursor_chk = QCheckBox("Show Typing Cursor (|)")
        self._text_cursor_chk.toggled.connect(self._on_text_props_changed)
        self._text_col_btn = QPushButton("Text Color")
        self._text_col_btn.clicked.connect(lambda: self._pick_text_color("fill"))
        self._text_out_btn = QPushButton("Outline Color")
        self._text_out_btn.clicked.connect(lambda: self._pick_text_color("outline"))
        tform.addRow("Text:", self._text_edit)
        tform.addRow("Font:", self._text_font_combo)
        tform.addRow("Font Size:", self._text_size_spin)
        tform.addRow("Align:", self._text_align_combo)
        tform.addRow(self._text_bold_chk, self._text_italic_chk)
        tform.addRow("Motion:", self._text_motion_combo)
        tform.addRow("Start Frame:", self._text_start_spin)
        tform.addRow("End Frame:", self._text_end_spin)
        tform.addRow("Speed (ch/f):", self._text_speed_spin)
        tform.addRow(self._text_cursor_chk)
        tform.addRow(self._text_col_btn, self._text_out_btn)
        _tgal_row = QHBoxLayout()
        from src.ui.modern_icons import make_studio_icon as _msi
        _st_btn = QPushButton("Styles (18)")
        _st_btn.setIcon(_msi("fx_sparkles", size=12))
        _st_btn.clicked.connect(lambda: self._open_text_styles_gallery(0))
        _mo_btn = QPushButton("Motions (12)")
        _mo_btn.setIcon(_msi("bolt", size=12))
        _mo_btn.clicked.connect(lambda: self._open_text_styles_gallery(1))
        _tgal_row.addWidget(_st_btn)
        _tgal_row.addWidget(_mo_btn)
        tform.addRow("Presets:", _tgal_row)
        layout.addWidget(self._text_group)

        # Moho-style Particle Options (for ParticleLayer folder)
        self._particle_group = CollapsibleSection("Particle Options", expanded=True)
        pform = QFormLayout(self._particle_group.content)
        self._pt_on_chk = QCheckBox("Particles on")
        self._pt_on_chk.toggled.connect(self._on_particle_props_changed)
        self._pt_preset_combo = QComboBox()
        for pid, plbl in [("rain", "Rain (ភ្លៀង)"), ("snow", "Snow (ព្រិល)"), ("smoke", "Smoke (ផ្សែង)"), ("fire", "Fire (ផ្កាភ្លើង)"), ("sparkles", "Sparkles (ពន្លឺ)"), ("birds", "Birds (សត្វហើរ)")]:
            self._pt_preset_combo.addItem(plbl, pid)
        self._pt_preset_combo.currentIndexChanged.connect(self._on_particle_props_changed)
        self._pt_count_spin = QSpinBox()
        self._pt_count_spin.setRange(1, 300)
        self._pt_count_spin.valueChanged.connect(self._on_particle_props_changed)
        self._pt_life_spin = self._make_bone_spin(4.0, 500.0, 2.0, self._on_particle_props_changed)
        self._pt_ew_spin = self._make_bone_spin(1.0, 4000.0, 20.0, self._on_particle_props_changed)
        self._pt_eh_spin = self._make_bone_spin(0.0, 4000.0, 20.0, self._on_particle_props_changed)
        self._pt_vel_spin = self._make_bone_spin(0.0, 200.0, 0.5, self._on_particle_props_changed)
        self._pt_vspread_spin = self._make_bone_spin(0.0, 2.0, 0.05, self._on_particle_props_changed)
        self._pt_damp_spin = self._make_bone_spin(0.0, 0.95, 0.05, self._on_particle_props_changed)
        self._pt_dir_spin = self._make_bone_spin(-360.0, 360.0, 5.0, self._on_particle_props_changed)
        self._pt_spread_spin = self._make_bone_spin(0.0, 360.0, 5.0, self._on_particle_props_changed)
        self._pt_acc_ang_spin = self._make_bone_spin(-360.0, 360.0, 5.0, self._on_particle_props_changed)
        self._pt_grav_spin = self._make_bone_spin(0.0, 20.0, 0.05, self._on_particle_props_changed)
        self._pt_orient_chk = QCheckBox("Orient particles")
        self._pt_orient_chk.toggled.connect(self._on_particle_props_changed)
        self._pt_even_chk = QCheckBox("Evenly spaced")
        self._pt_even_chk.toggled.connect(self._on_particle_props_changed)
        pform.addRow(self._pt_on_chk)
        pform.addRow("Preset (if empty):", self._pt_preset_combo)
        pform.addRow("Particle count:", self._pt_count_spin)
        pform.addRow("Lifetime (fr):", self._pt_life_spin)
        pform.addRow("Source width:", self._pt_ew_spin)
        pform.addRow("Source height:", self._pt_eh_spin)
        pform.addRow("Velocity:", self._pt_vel_spin)
        pform.addRow("Velocity spread:", self._pt_vspread_spin)
        pform.addRow("Damping:", self._pt_damp_spin)
        pform.addRow("Direction (°):", self._pt_dir_spin)
        pform.addRow("Spread (°):", self._pt_spread_spin)
        pform.addRow("Accel angle (°):", self._pt_acc_ang_spin)
        pform.addRow("Accel / Gravity:", self._pt_grav_spin)
        pform.addRow(self._pt_orient_chk, self._pt_even_chk)
        layout.addWidget(self._particle_group)

        # Moho 14.3 ("Mantis Shrimp") Brush Settings
        self._brush_group = CollapsibleSection("Brush (Moho 14.3 Mantis Shrimp)", expanded=False)
        br_form = QFormLayout(self._brush_group.content)
        from PySide6.QtCore import QSize
        from src.ui.icons import get_all_brush_entries
        self._brush_preset_combo = QComboBox()
        self._brush_preset_combo.setIconSize(QSize(72, 18))
        for pid, plabel, picon in get_all_brush_entries(dark_bg=True):
            self._brush_preset_combo.addItem(picon, plabel, pid)
        self._brush_preset_combo.currentIndexChanged.connect(self._on_brush_preset_changed)

        self._brush_size_spin = QDoubleSpinBox()
        self._brush_size_spin.setRange(1.0, 40.0)
        self._brush_size_spin.setValue(self._state.brush_size)
        self._brush_size_spin.valueChanged.connect(lambda v: setattr(self._state, "brush_size", float(v)))

        self._brush_op_spin = QDoubleSpinBox()
        self._brush_op_spin.setRange(0.05, 1.0)
        self._brush_op_spin.setSingleStep(0.05)
        self._brush_op_spin.setValue(self._state.brush_opacity)
        self._brush_op_spin.valueChanged.connect(lambda v: setattr(self._state, "brush_opacity", float(v)))

        self._brush_op_mode = QComboBox()
        self._brush_op_mode.addItems(["pressure", "random", "fixed"])
        self._brush_op_mode.currentTextChanged.connect(lambda m: setattr(self._state, "brush_opacity_mode", m))

        self._brush_weld_chk = QCheckBox("Auto-Weld (បិទជិតស្វ័យប្រវត្តិ)")
        self._brush_weld_chk.setChecked(self._state.brush_auto_weld)
        self._brush_weld_chk.toggled.connect(lambda v: setattr(self._state, "brush_auto_weld", v))
        self._brush_taper_chk = QCheckBox("Taper Ends (ស្រួចចុង)")
        self._brush_taper_chk.setChecked(self._state.brush_taper)
        self._brush_taper_chk.toggled.connect(lambda v: setattr(self._state, "brush_taper", v))
        br_form.addRow(self._brush_weld_chk, self._brush_taper_chk)

        self._brush_drift_spin = QDoubleSpinBox()
        self._brush_drift_spin.setRange(0.0, 1.0)
        self._brush_drift_spin.setSingleStep(0.05)
        self._brush_drift_spin.setValue(self._state.brush_color_drift)
        self._brush_drift_spin.valueChanged.connect(lambda v: setattr(self._state, "brush_color_drift", float(v)))

        self._brush_drift_mode = QComboBox()
        self._brush_drift_mode.addItems(["pressure", "random", "fixed"])
        self._brush_drift_mode.currentTextChanged.connect(lambda m: setattr(self._state, "brush_drift_mode", m))

        self._brush_drift_col_btn = QPushButton("Drift Color")
        self._brush_drift_col_btn.setStyleSheet(f"background-color: {self._state.brush_drift_color};")
        self._brush_drift_col_btn.clicked.connect(self._pick_brush_drift_color)

        br_form.addRow("Preset:", self._brush_preset_combo)
        br_form.addRow("Size:", self._brush_size_spin)
        br_form.addRow("Opacity:", self._brush_op_spin)
        br_form.addRow("Opacity Mode:", self._brush_op_mode)
        br_form.addRow("Color Drift:", self._brush_drift_spin)
        br_form.addRow("Drift Mode:", self._brush_drift_mode)
        br_form.addRow("Drift Target:", self._brush_drift_col_btn)
        layout.addWidget(self._brush_group)

        self._audio_group = CollapsibleSection("Audio Level & Stereo Pan (សំឡេងឆ្វេង-ស្តាំ)", expanded=False)
        aud_form = QFormLayout(self._audio_group.content)
        self._audio_vol_spin = self._make_bone_spin(0.0, 2.0, 0.05, self._on_audio_settings_changed)
        self._audio_pan_spin = self._make_bone_spin(-1.0, 1.0, 0.1, self._on_audio_settings_changed)
        self._audio_pan_spin.setToolTip("-1.0 = Left, 0.0 = Center, +1.0 = Right")
        aud_form.addRow("Volume:", self._audio_vol_spin)
        aud_form.addRow("Stereo Pan:", self._audio_pan_spin)
        layout.addWidget(self._audio_group)

        self._image_group = CollapsibleSection("Image & Mesh Mask (រូបភាព និងក្រឡាសំណាញ់)", expanded=True)
        img_v = QVBoxLayout(self._image_group.content)
        quad_btn = QPushButton("Convert to Quad Mesh (ក្រឡាសំណាញ់ 4 ចំណុច)")
        quad_btn.clicked.connect(lambda: self._state.convert_selected_to_mesh_mask("quad"))
        tri_btn = QPushButton("Convert to TriMesh (ក្រឡាសំណាញ់ត្រីកោណ)")
        tri_btn.clicked.connect(lambda: self._state.convert_selected_to_mesh_mask("tri"))
        img_v.addWidget(quad_btn)
        img_v.addWidget(tri_btn)
        layout.addWidget(self._image_group)

        # Illustrator-style Align & Quick Actions section
        self._align_quick_group = CollapsibleSection("Align & Quick Actions", expanded=True)
        aq_v = QVBoxLayout(self._align_quick_group.content)
        aq_v.setContentsMargins(6, 6, 6, 6)
        aq_v.setSpacing(6)

        align_lbl = QLabel("Align to Stage")
        align_lbl.setStyleSheet("font-weight: 600; font-size: 11px;")
        aq_v.addWidget(align_lbl)

        align_row = QHBoxLayout()
        align_row.setSpacing(4)
        for kind, tip in [
            ("left", "Align Left Edge to Stage"),
            ("hcenter", "Horizontal Align Center to Stage"),
            ("right", "Align Right Edge to Stage"),
            ("top", "Align Top Edge to Stage"),
            ("vcenter", "Vertical Align Center to Stage"),
            ("bottom", "Align Bottom Edge to Stage"),
        ]:
            btn = QPushButton()
            btn.setIcon(_make_align_icon(kind))
            btn.setIconSize(QSize(18, 18))
            btn.setFixedSize(28, 26)
            btn.setToolTip(tip)
            btn.clicked.connect(lambda _c=False, m=kind: self._align_selected_layer(m))
            align_row.addWidget(btn)
        align_row.addStretch()
        aq_v.addLayout(align_row)

        qa_lbl = QLabel("Quick Actions")
        qa_lbl.setStyleSheet("font-weight: 600; font-size: 11px;")
        aq_v.addWidget(qa_lbl)

        qa_grid = QGridLayout()
        qa_grid.setSpacing(5)
        from src.ui.icons import make_action_icon, make_tool_icon
        from src.core.model.types import ToolType
        qa_buttons = [
            ("Unite", make_action_icon("layer_vector"), lambda: self._state.boolean_merge_selected_layer("unite")),
            ("Subtract", make_action_icon("del"), lambda: self._state.boolean_merge_selected_layer("subtract")),
            ("Split Curve", make_tool_icon(ToolType.PEN), self._state.split_curve_on_selected_layer),
            ("Raise", make_action_icon("up"), lambda: self._state.reorder_selected_shape(1)),
            ("Lower", make_action_icon("down"), lambda: self._state.reorder_selected_shape(-1)),
            ("Flip H", make_action_icon("flip_layer"), lambda: self._state.flip_selected_layer(True)),
            ("Flip V", make_action_icon("flip_layer"), lambda: self._state.flip_selected_layer(False)),
            ("Lock / Unlock", make_action_icon("bind"), self._toggle_lock_selected_layer),
        ]
        for idx, (label, ico, slot) in enumerate(qa_buttons):
            btn = QPushButton(ico, label)
            btn.setIconSize(QSize(14, 14))
            btn.setMinimumHeight(26)
            btn.clicked.connect(slot)
            qa_grid.addWidget(btn, idx // 2, idx % 2)
        aq_v.addLayout(qa_grid)
        layout.addWidget(self._align_quick_group)

        layout.addStretch()
        scroll.setWidget(content)
        outer.addWidget(scroll)

        self._state.selection_changed.connect(self.refresh)
        self._state.frame_changed.connect(lambda _f: self.refresh() if not self._state.is_playing else None)
        self._state.scene_dirty.connect(self.refresh)
        self._state.tool_changed.connect(lambda _t: self.refresh())
        self._updating = False
        self.refresh()

    def _make_spin(self, lo: float, hi: float, step: float, prop: str) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(lo, hi)
        spin.setSingleStep(step)
        spin.valueChanged.connect(lambda val, p=prop: self._on_transform_changed(p, val))
        return spin

    def _make_bone_spin(self, lo: float, hi: float, step: float, slot) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(lo, hi)
        spin.setSingleStep(step)
        spin.valueChanged.connect(slot)
        return spin

    def _on_audio_settings_changed(self) -> None:
        if self._updating or not self._state.doc.audio_tracks:
            return
        tr = self._state.doc.audio_tracks[0]
        tr.volume = self._audio_vol_spin.value()
        tr.pan = self._audio_pan_spin.value()

    def _current_vector_path(self) -> VectorPath | None:
        layer = self._state.get_selected_layer()
        if not isinstance(layer, VectorLayer) or not layer.paths:
            return None
        idx = max(0, self._shape_combo.currentIndex())
        if idx >= len(layer.paths):
            idx = 0
        return layer.paths[idx]

    @staticmethod
    def _swatch_btn_css(hex_col: str, *, border_only: bool = False) -> str:
        c = QColor(hex_col)
        if not c.isValid():
            c = QColor("#888888")
        if border_only:
            return f"border: 3px solid {c.name()}; font-weight: bold;"
        lum = 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
        fg = "#111827" if lum > 140 else "#FFFFFF"
        return f"background-color: {c.name()}; color: {fg}; font-weight: bold;"

    def _sync_vector_fields(self) -> None:
        vpath = self._current_vector_path()
        if vpath is None:
            return
        self._updating = True
        st = vpath.style
        self._fill_chk.setChecked(st.fill_enabled)
        self._fill_col_btn.setStyleSheet(self._swatch_btn_css(st.fill_color))
        self._stroke_chk.setChecked(st.stroke_enabled)
        self._stroke_col_btn.setStyleSheet(self._swatch_btn_css(st.stroke_color, border_only=True))
        self._stroke_w_spin.setValue(st.stroke_width)
        self._vec_op_spin.setValue(st.opacity)
        self._glow_chk.setChecked(st.glow_enabled)
        self._glow_col_btn.setStyleSheet(self._swatch_btn_css(st.glow_color))
        self._glow_w_spin.setValue(st.glow_width)
        self._glow_blur_spin.setValue(float(getattr(st, "glow_blur", 16.0)))
        self._glow_int_spin.setValue(float(getattr(st, "glow_intensity", 1.0)))
        self._glow_spread_spin.setValue(float(getattr(st, "glow_spread", 0.0)))
        self._shadow_chk.setChecked(st.shadow_enabled)
        self._shadow_col_btn.setStyleSheet(self._swatch_btn_css(st.shadow_color))
        self._shadow_x_spin.setValue(st.shadow_offset_x)
        self._shadow_y_spin.setValue(st.shadow_offset_y)
        self._grad_chk.setChecked(st.gradient_enabled)
        self._grad_col_btn.setStyleSheet(self._swatch_btn_css(st.gradient_color2))
        self._grad_ang_spin.setValue(st.gradient_angle)
        layer = self._state.get_selected_layer()
        if isinstance(layer, VectorLayer):
            self._liquid_chk.setChecked(layer.liquid_shapes_enabled)
            self._curver_chk.setChecked(layer.curver_enabled)
            self._comp_curver_chk.setChecked(layer.compressible_curver)
            self._mesh_chk.setChecked(layer.mesh_enabled)
            v3d_idx = self._vec3d_combo.findData(layer.vector_3d_mode)
            self._vec3d_combo.setCurrentIndex(v3d_idx if v3d_idx >= 0 else 0)
            self._vec3d_depth_spin.setValue(layer.vector_3d_depth)
        op_idx = self._liquid_op_combo.findData(vpath.liquid_op)
        self._liquid_op_combo.setCurrentIndex(op_idx if op_idx >= 0 else 0)

        layer = self._state.get_selected_layer()
        f = float(self._state.current_frame)
        if isinstance(layer, VectorLayer):
            sw_tr = layer.point_tracks.get(f"{vpath.id}:stroke_width")
            if sw_tr is not None:
                self._stroke_w_spin.setValue(float(evaluate_track(sw_tr, f)))
            curv_tr = layer.point_tracks.get(f"{vpath.id}:curvature")
            self._curv_spin.setValue(float(evaluate_track(curv_tr, f)) if curv_tr is not None else 0.0)
            exp_tr = layer.point_tracks.get(f"{vpath.id}:exposure")
            self._exp_spin.setValue(float(evaluate_track(exp_tr, f)) if exp_tr is not None else 1.0)
        self._updating = False

    def _pick_vec_color(self, target: str) -> None:
        vpath = self._current_vector_path()
        if vpath is None:
            return
        st = vpath.style
        curr = {
            "fill": st.fill_color,
            "stroke": st.stroke_color,
            "glow": st.glow_color,
            "shadow": st.shadow_color,
            "grad": st.gradient_color2,
        }[target]
        from src.ui.components.color_widget import pick_color_with_alpha
        hx = pick_color_with_alpha(curr, self, f"Pick {target.title()} Color")
        if hx is None:
            return
        own_tx = self._state.begin_undo_transaction(f"Pick {target.title()} Color")
        if target == "fill":
            st.fill_color = hx
        elif target == "stroke":
            st.stroke_color = hx
        elif target == "glow":
            st.glow_color = hx
        elif target == "shadow":
            st.shadow_color = hx
        elif target == "grad":
            st.gradient_color2 = hx
        if own_tx:
            self._state.commit_undo_transaction()
        self._sync_vector_fields()
        self._state.scene_dirty.emit()

    def _on_vec_style_changed(self, *_args) -> None:
        if self._updating:
            return
        vpath = self._current_vector_path()
        if vpath is None:
            return
        st = vpath.style
        prev_sw = float(st.stroke_width)
        new_sw = self._stroke_w_spin.value()
        st.fill_enabled = self._fill_chk.isChecked()
        st.stroke_enabled = self._stroke_chk.isChecked()
        st.stroke_width = new_sw
        st.opacity = self._vec_op_spin.value()
        st.glow_enabled = self._glow_chk.isChecked()
        st.glow_width = self._glow_w_spin.value()
        st.glow_blur = self._glow_blur_spin.value()
        st.glow_intensity = self._glow_int_spin.value()
        st.glow_spread = self._glow_spread_spin.value()
        st.shadow_enabled = self._shadow_chk.isChecked()
        st.shadow_offset_x = self._shadow_x_spin.value()
        st.shadow_offset_y = self._shadow_y_spin.value()
        st.gradient_enabled = self._grad_chk.isChecked()
        st.gradient_angle = self._grad_ang_spin.value()
        st.soft_edge = self._soft_edge_spin.value()
        st.texture_repeat = str(self._tex_repeat_combo.currentData() or "tile")
        st.texture_scale = self._tex_scale_spin.value()
        vpath.liquid_op = str(self._liquid_op_combo.itemData(self._liquid_op_combo.currentIndex()) or "combine")
        layer = self._state.get_selected_layer()
        if isinstance(layer, VectorLayer):
            key = f"{vpath.id}:stroke_width"
            if abs(new_sw - prev_sw) > 1e-6 or key in layer.point_tracks:
                from src.core.model.keyframes import KeyframeTrack
                tr = layer.point_tracks.setdefault(key, KeyframeTrack(key, prev_sw))
                if self._state.current_frame > 0 and not tr.keyframes:
                    tr.set_keyframe(0, prev_sw)
                if self._state.current_frame > 0 or tr.keyframes:
                    tr.set_keyframe(self._state.current_frame, new_sw)
                else:
                    tr.default_value = new_sw
        self._state.scene_dirty.emit()

    def _on_liquid_toggled(self, checked: bool) -> None:
        if self._updating:
            return
        layer = self._state.get_selected_layer()
        if isinstance(layer, VectorLayer):
            layer.liquid_shapes_enabled = checked
            self._state.scene_dirty.emit()

    def _on_curver_toggled(self, _checked: bool) -> None:
        if self._updating:
            return
        layer = self._state.get_selected_layer()
        if isinstance(layer, VectorLayer):
            layer.curver_enabled = self._curver_chk.isChecked()
            layer.compressible_curver = self._comp_curver_chk.isChecked()
            self._state.scene_dirty.emit()

    def _on_mesh_toggled(self, checked: bool) -> None:
        if self._updating:
            return
        layer = self._state.get_selected_layer()
        if isinstance(layer, VectorLayer):
            layer.mesh_enabled = checked
            self._state.scene_dirty.emit()

    def _layer_local_bounds(self, layer) -> tuple[float, float, float, float]:
        from src.core.model.layers import ImageLayer

        if isinstance(layer, ImageLayer):
            w = layer.width if layer.width > 0 else 200.0
            h = layer.height if layer.height > 0 else 200.0
            return 0.0, 0.0, w, h
        if isinstance(layer, VectorLayer) and layer.paths:
            xs = [pt.pos.x for vp in layer.paths for pt in vp.points]
            ys = [pt.pos.y for vp in layer.paths for pt in vp.points]
            if xs and ys:
                return min(xs), min(ys), max(xs), max(ys)
        return 0.0, 0.0, float(self._state.doc.width), float(self._state.doc.height)

    def _relayout_transform_xy(self, wide: bool) -> None:
        if getattr(self, "_is_wide_xy", None) == wide:
            return
        self._is_wide_xy = wide
        while self._xy_grid.count():
            self._xy_grid.takeAt(0)
        if wide:
            self._xy_grid.addWidget(self._x_lbl, 0, 0)
            self._xy_grid.addWidget(self._x_spin, 0, 1)
            self._xy_grid.addWidget(self._y_lbl, 0, 2)
            self._xy_grid.addWidget(self._y_spin, 0, 3)
            self._xy_grid.addWidget(self._sx_lbl, 1, 0)
            self._xy_grid.addWidget(self._sx_spin, 1, 1)
            self._xy_grid.addWidget(self._sy_lbl, 1, 2)
            self._xy_grid.addWidget(self._sy_spin, 1, 3)
        else:
            self._xy_grid.addWidget(self._x_lbl, 0, 0)
            self._xy_grid.addWidget(self._x_spin, 0, 1)
            self._xy_grid.addWidget(self._y_lbl, 1, 0)
            self._xy_grid.addWidget(self._y_spin, 1, 1)
            self._xy_grid.addWidget(self._sx_lbl, 2, 0)
            self._xy_grid.addWidget(self._sx_spin, 2, 1)
            self._xy_grid.addWidget(self._sy_lbl, 3, 0)
            self._xy_grid.addWidget(self._sy_spin, 3, 1)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._relayout_transform_xy(self.width() >= 300)

    def _on_ref_point_selected(self, u: float, v: float) -> None:
        layer = self._state.get_selected_layer()
        if layer is None:
            return
        x0, y0, x1, y1 = self._layer_local_bounds(layer)
        layer.origin_x = x0 + u * (x1 - x0)
        layer.origin_y = y0 + v * (y1 - y0)
        self._state._pending_pivot_uv = (layer.id, float(u), float(v))
        self._state.scene_dirty.emit()

    def _on_keep_size_toggled(self, checked: bool) -> None:
        if self._updating:
            return
        layer = self._state.get_selected_layer()
        if layer is not None:
            layer.auto_scale_z = checked
            self._state.scene_dirty.emit()

    def _on_face_camera_toggled(self, checked: bool) -> None:
        if self._updating:
            return
        layer = self._state.get_selected_layer()
        if layer is not None:
            layer.face_camera = checked
            self._state.scene_dirty.emit()

    def _on_angle_switch_toggled(self, *_args) -> None:
        if self._updating:
            return
        layer = self._state.get_selected_layer()
        if isinstance(layer, SwitchLayer):
            layer.angle_switch_enabled = self._angle_switch_chk.isChecked()
            layer.angle_switch_mirror = self._angle_mirror_chk.isChecked()
            self._state.scene_dirty.emit()

    def _on_layer_fx_changed(self, *_args) -> None:
        if self._updating:
            return
        layer = self._state.get_selected_layer()
        if layer is None:
            return
        layer.blend_mode = str(self._blend_combo.currentData() or "normal")
        layer.layer_blur = self._layer_blur_spin.value()
        layer.drop_shadow = self._layer_shadow_chk.isChecked()
        layer.perspective_shadow = self._layer_persp_chk.isChecked()
        layer.motion_blur = self._layer_mblur_chk.isChecked()
        layer.wavy_noise = self._layer_wavy_chk.isChecked()
        layer.follow_path_layer_id = self._follow_path_combo.currentData()
        layer.follow_path_rotate = self._follow_rot_chk.isChecked()
        self._state.scene_dirty.emit()

    def _on_path_progress_changed(self, val: float) -> None:
        if self._updating:
            return
        layer = self._state.get_selected_layer()
        if layer is None:
            return
        self._state.set_layer_property_keyframe(layer, "path_progress", val)

    def _pick_vec_texture(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        vpath = self._current_vector_path()
        if vpath is None:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Select Image Texture", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if path:
            own_tx = self._state.begin_undo_transaction("Set Vector Texture")
            vpath.style.texture_path = path
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()

    def _clear_vec_texture(self) -> None:
        vpath = self._current_vector_path()
        if vpath is not None:
            own_tx = self._state.begin_undo_transaction("Clear Vector Texture")
            vpath.style.texture_path = ""
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()

    def _on_vec3d_changed(self, *_args) -> None:
        if self._updating:
            return
        layer = self._state.get_selected_layer()
        if isinstance(layer, VectorLayer):
            layer.vector_3d_mode = str(self._vec3d_combo.currentData() or "none")
            layer.vector_3d_depth = self._vec3d_depth_spin.value()
            self._state.scene_dirty.emit()

    def _on_particle_props_changed(self, *_args) -> None:
        if self._updating:
            return
        layer = self._state.get_selected_layer()
        if isinstance(layer, ParticleLayer):
            layer.particles_on = self._pt_on_chk.isChecked()
            layer.particle_preset = str(self._pt_preset_combo.currentData() or "rain")
            layer.particle_count = self._pt_count_spin.value()
            layer.lifetime = self._pt_life_spin.value()
            layer.emitter_width = self._pt_ew_spin.value()
            layer.emitter_height = self._pt_eh_spin.value()
            layer.velocity = self._pt_vel_spin.value()
            layer.velocity_spread = self._pt_vspread_spin.value()
            layer.damping = self._pt_damp_spin.value()
            layer.direction = self._pt_dir_spin.value()
            layer.spread = self._pt_spread_spin.value()
            layer.accel_angle = self._pt_acc_ang_spin.value()
            layer.gravity = self._pt_grav_spin.value()
            layer.orient_particles = self._pt_orient_chk.isChecked()
            layer.evenly_spaced = self._pt_even_chk.isChecked()
            self._state.scene_dirty.emit()

    def _open_text_styles_gallery(self, tab_idx: int = 0) -> None:
        from src.ui.dialogs.text_styles_dialog import TextStylesDialog
        sel = self._state.get_selected_layer()
        TextStylesDialog(
            self._state,
            sel if isinstance(sel, TextLayer) else None,
            self.window() or self,
            initial_tab=tab_idx,
        ).exec()

    def _on_text_props_changed(self, *_args) -> None:
        if self._updating:
            return
        layer = self._state.get_selected_layer()
        if isinstance(layer, TextLayer):
            layer.text = self._text_edit.text()
            layer.font_family = self._text_font_combo.currentFont().family()
            layer.font_size = self._text_size_spin.value()
            layer.align = str(self._text_align_combo.currentData() or "left")
            layer.bold = self._text_bold_chk.isChecked()
            layer.italic = self._text_italic_chk.isChecked()
            layer.motion_mode = str(self._text_motion_combo.currentData() or "typing")
            layer.typing_start_frame = self._text_start_spin.value()
            layer.end_frame = self._text_end_spin.value()
            layer.typing_speed = self._text_speed_spin.value()
            layer.show_cursor = self._text_cursor_chk.isChecked()
            self._state.scene_dirty.emit()

    def _pick_text_color(self, which: str) -> None:
        layer = self._state.get_selected_layer()
        if not isinstance(layer, TextLayer):
            return
        cur = layer.text_color if which == "fill" else layer.outline_color
        col = QColorDialog.getColor(QColor(cur), self, "Pick Text Color")
        if not col.isValid():
            return
        own_tx = self._state.begin_undo_transaction("Pick Text Color")
        if which == "fill":
            layer.text_color = col.name()
        else:
            layer.outline_color = col.name()
        if own_tx:
            self._state.commit_undo_transaction()
        self.refresh()
        self._state.scene_dirty.emit()

    def _on_vec_anim_changed(self, *_args) -> None:
        if self._updating:
            return
        layer = self._state.get_selected_layer()
        vpath = self._current_vector_path()
        if not isinstance(layer, VectorLayer) or vpath is None:
            return
        from src.core.model.keyframes import KeyframeTrack
        f = self._state.current_frame
        changed_any = False
        for prop, val, default_v in [
            ("curvature", self._curv_spin.value(), 0.0),
            ("exposure", self._exp_spin.value(), 1.0),
        ]:
            key = f"{vpath.id}:{prop}"
            existing = layer.point_tracks.get(key)
            cur_v = float(evaluate_track(existing, float(f))) if existing is not None else default_v
            if abs(val - cur_v) <= 1e-6:
                continue
            tr = existing or KeyframeTrack(key, default_v)
            layer.point_tracks[key] = tr
            if f > 0 and not tr.keyframes:
                tr.set_keyframe(0, default_v)
            tr.set_keyframe(f, val)
            changed_any = True
        if changed_any:
            self._state.scene_dirty.emit()

    def _on_reset_vector_points(self) -> None:
        layer = self._state.get_selected_layer()
        if isinstance(layer, VectorLayer):
            idx = self._shape_combo.currentIndex()
            self._state.reset_vector_to_default(layer, idx if idx >= 0 else None)

    def _on_brush_preset_changed(self, idx: int) -> None:
        pid = str(self._brush_preset_combo.itemData(idx) or "ink")
        self._state.brush_preset = pid
        if pid == "ink":
            self._brush_op_spin.setValue(0.95)
            self._brush_drift_spin.setValue(0.15)
        elif pid == "watercolor":
            self._brush_op_spin.setValue(0.55)
            self._brush_drift_spin.setValue(0.65)
            self._brush_size_spin.setValue(14.0)
        elif pid == "charcoal":
            self._brush_op_spin.setValue(0.75)
            self._brush_drift_spin.setValue(0.25)
            self._brush_size_spin.setValue(12.0)
        elif pid == "chalk":
            self._brush_op_spin.setValue(0.85)
            self._brush_drift_spin.setValue(0.35)
            self._brush_size_spin.setValue(11.0)
        elif pid == "drift":
            self._brush_op_spin.setValue(0.95)
            self._brush_drift_spin.setValue(1.0)
        elif pid == "neon":
            self._brush_op_spin.setValue(1.0)
            self._brush_size_spin.setValue(10.0)
        elif pid in ("calligraphy", "dotted", "dashed", "sparkle"):
            self._brush_op_spin.setValue(0.95)
            self._brush_size_spin.setValue(9.0)

    def _pick_brush_drift_color(self) -> None:
        col = QColorDialog.getColor(QColor(self._state.brush_drift_color), self, "Brush Drift Target Color")
        if col.isValid():
            self._state.brush_drift_color = col.name()
            self._brush_drift_col_btn.setStyleSheet(f"background-color: {col.name()};")

    def refresh(self) -> None:
        if getattr(self._state, "is_interacting", False):
            return
        self._updating = True
        if self._state.doc.audio_tracks:
            self._audio_group.show()
            tr0 = self._state.doc.audio_tracks[0]
            self._audio_vol_spin.setValue(float(getattr(tr0, "volume", 1.0)))
            self._audio_pan_spin.setValue(float(getattr(tr0, "pan", 0.0)))
        else:
            self._audio_group.hide()
        layer = self._state.get_selected_layer()
        if layer is None:
            self._title.setText("Scene / Camera")
            self._tf_group.hide()
            self._cam_group.show()
            self._light_group.show()
            self._vec_group.hide()
            self._bone_group.hide()
            self._text_group.hide()
            self._particle_group.hide()
            self._brush_group.hide()
            self._image_group.hide()
            self._align_quick_group.hide()
            self._switch_label.hide()
            self._switch_combo.hide()
            self._updating = False
            return

        self._title.setText(f"{layer.name} ({layer.layer_type.value})")
        tf = evaluate_layer_transform(layer, self._state.current_frame)
        self._x_spin.setValue(tf.x)
        self._y_spin.setValue(tf.y)
        self._z_spin.setValue(tf.z)
        self._rot_spin.setValue(tf.rotation)
        self._rx_spin.setValue(tf.rotate_x)
        self._ry_spin.setValue(tf.rotate_y)
        self._sx_spin.setValue(tf.scale_x)
        self._sy_spin.setValue(tf.scale_y)
        self._op_spin.setValue(tf.opacity)
        self._keep_size_chk.setChecked(layer.auto_scale_z)
        self._face_camera_chk.setChecked(bool(getattr(layer, "face_camera", False)))
        m_idx = self._mask_combo.findData(layer.mask_mode)
        self._mask_combo.setCurrentIndex(m_idx if m_idx >= 0 else 0)
        b_idx = self._blend_combo.findData(layer.blend_mode)
        self._blend_combo.setCurrentIndex(b_idx if b_idx >= 0 else 0)
        self._layer_blur_spin.setValue(layer.layer_blur)
        self._layer_shadow_chk.setChecked(layer.drop_shadow)
        self._layer_persp_chk.setChecked(layer.perspective_shadow)
        self._layer_mblur_chk.setChecked(layer.motion_blur)
        self._layer_wavy_chk.setChecked(layer.wavy_noise)
        self._follow_path_combo.clear()
        self._follow_path_combo.addItem("(None)", None)
        fp_idx = 0
        def _walk_vec_paths(items) -> None:
            nonlocal fp_idx
            for dl in items:
                if isinstance(dl, VectorLayer) and dl.id != layer.id and dl.paths:
                    self._follow_path_combo.addItem(dl.name, dl.id)
                    if dl.id == layer.follow_path_layer_id:
                        fp_idx = self._follow_path_combo.count() - 1
                if getattr(dl, "children", None):
                    _walk_vec_paths(dl.children)
        _walk_vec_paths(self._state.doc.layers)
        self._follow_path_combo.setCurrentIndex(fp_idx)
        self._follow_rot_chk.setChecked(layer.follow_path_rotate)
        pp_tr = layer.tracks.get("path_progress")
        self._path_prog_spin.setValue(float(evaluate_track(pp_tr, float(self._state.current_frame))) if pp_tr else 0.0)

        cam = evaluate_camera(self._state.doc, float(self._state.current_frame))
        self._cam_yaw.setValue(cam.yaw_y)
        self._cam_pitch.setValue(cam.pitch_x)
        self._cam_zoom.setValue(cam.zoom)
        ntr = self._state.doc.camera_tracks.get("noise_amp")
        self._cam_noise.setValue(float(evaluate_track(ntr, float(self._state.current_frame))) if ntr else 0.0)
        self._dof_chk.setChecked(self._state.doc.dof_enabled)
        self._dof_focus_spin.setValue(self._state.doc.dof_focus_z)

        dark_tr = self._state.doc.lighting_tracks.get("darkness")
        dark_val = float(evaluate_track(dark_tr, float(self._state.current_frame))) if dark_tr else 0.0
        self._darkness_spin.setValue(dark_val)

        # Vector Shape Style inspector
        if isinstance(layer, VectorLayer) and layer.paths:
            prev_idx = self._shape_combo.currentIndex()
            self._shape_combo.clear()
            for p in layer.paths:
                self._shape_combo.addItem(p.name, p.id)
            if 0 <= prev_idx < len(layer.paths):
                self._shape_combo.setCurrentIndex(prev_idx)
            self._vec_group.show()
            self._updating = False
            self._sync_vector_fields()
            self._updating = True
        else:
            self._vec_group.hide()

        # Bone inspector
        bone_visible = False
        if isinstance(layer, BoneLayer) and self._state.selected_bone_id:
            bone = layer.get_bone(self._state.selected_bone_id)
            if bone is not None:
                bone_visible = True
                self._bone_name_edit.setText(bone.name)
                self._bone_parent_combo.clear()
                self._bone_parent_combo.addItem("(None / Root)", None)
                sel_idx = 0
                for b in layer.bones:
                    if b.id == bone.id:
                        continue
                    self._bone_parent_combo.addItem(b.name, b.id)
                    if b.id == bone.parent_id:
                        sel_idx = self._bone_parent_combo.count() - 1
                self._bone_parent_combo.setCurrentIndex(sel_idx)

                tr = layer.bone_tracks.get(f"{bone.id}:angle")
                ang = float(evaluate_track(tr, self._state.current_frame)) if tr else bone.angle
                self._bone_angle_spin.setValue(ang)
                self._bone_len_spin.setValue(bone.length)
                self._bone_str_spin.setValue(bone.strength)
                from src.core.math.vec2 import normalize_angle_deg
                has_limits = bone.min_angle is not None or bone.max_angle is not None
                rest_a = round(normalize_angle_deg(bone.angle))
                self._limit_chk.setChecked(has_limits)
                self._min_ang_spin.setValue(bone.min_angle if bone.min_angle is not None else max(-360.0, rest_a - 45.0))
                self._max_ang_spin.setValue(bone.max_angle if bone.max_angle is not None else min(360.0, rest_a + 45.0))
                self._min_ang_spin.setEnabled(has_limits)
                self._max_ang_spin.setEnabled(has_limits)
                self._dyn_chk.setChecked(bone.dynamics_enabled)
                self._dyn_torque_spin.setValue(bone.torque_force)
                self._dyn_spring_spin.setValue(bone.spring_force)
                self._dyn_damp_spin.setValue(bone.damping_force)
                self._dyn_weight_spin.setValue(bone.weight)
                self._dyn_grav_spin.setValue(bone.gravity)
                self._wind_str_spin.setValue(bone.wind_strength)
                self._wind_dir_spin.setValue(bone.wind_direction)
                self._ctrl_bone_combo.clear()
                self._ctrl_bone_combo.addItem("(None)", None)
                c_idx = 0
                for b in layer.bones:
                    if b.id == bone.id:
                        continue
                    self._ctrl_bone_combo.addItem(b.name, b.id)
                    if b.id == bone.angle_control_bone_id:
                        c_idx = self._ctrl_bone_combo.count() - 1
                self._ctrl_bone_combo.setCurrentIndex(c_idx)
                self._ctrl_scale_spin.setValue(bone.angle_control_scale)
                self._ctrl_delay_spin.setValue(bone.angle_control_delay)
                self._indep_angle_chk.setChecked(bone.independent_angle)
                self._target_bone_combo.clear()
                self._target_bone_combo.addItem("(None)", None)
                t_idx = 0
                for b in layer.bones:
                    if b.id == bone.id:
                        continue
                    self._target_bone_combo.addItem(b.name, b.id)
                    if b.id == bone.target_bone_id:
                        t_idx = self._target_bone_combo.count() - 1
                self._target_bone_combo.setCurrentIndex(t_idx)
                self._vitruvian_edit.setText(bone.vitruvian_group)
                self._bone_shy_chk.setChecked(bone.shy)
                self._squash_chk.setChecked(bool(getattr(bone, "squash_stretch", False)))
                self._bone_color_btn.setStyleSheet(self._swatch_btn_css(bone.color))
        self._bone_group.setVisible(bone_visible)

        # Switch Layer inspector
        if isinstance(layer, SwitchLayer):
            self._switch_label.show()
            self._switch_combo.show()
            self._angle_switch_chk.show()
            self._angle_mirror_chk.show()
            self._angle_switch_chk.setChecked(bool(getattr(layer, "angle_switch_enabled", False)))
            self._angle_mirror_chk.setChecked(bool(getattr(layer, "angle_switch_mirror", True)))
            self._switch_combo.clear()
            active_id = str(evaluate_track(layer.active_child_track, self._state.current_frame))
            active_idx = 0
            for idx, child in enumerate(layer.children):
                self._switch_combo.addItem(child.name, child.id)
                if child.id == active_id:
                    active_idx = idx
            self._switch_combo.setCurrentIndex(active_idx)
        else:
            self._switch_label.hide()
            self._switch_combo.hide()
            self._angle_switch_chk.hide()
            self._angle_mirror_chk.hide()

        if isinstance(layer, TextLayer):
            self._text_group.show()
            self._text_edit.setText(layer.text)
            from PySide6.QtGui import QFont
            self._text_font_combo.setCurrentFont(QFont(layer.font_family))
            self._text_size_spin.setValue(layer.font_size)
            a_idx = self._text_align_combo.findData(getattr(layer, "align", "left"))
            self._text_align_combo.setCurrentIndex(a_idx if a_idx >= 0 else 0)
            self._text_bold_chk.setChecked(getattr(layer, "bold", True))
            self._text_italic_chk.setChecked(getattr(layer, "italic", False))
            m_idx = self._text_motion_combo.findData(layer.motion_mode)
            self._text_motion_combo.setCurrentIndex(m_idx if m_idx >= 0 else 0)
            self._text_start_spin.setValue(layer.typing_start_frame)
            self._text_end_spin.setValue(getattr(layer, "end_frame", -1))
            self._text_speed_spin.setValue(layer.typing_speed)
            self._text_cursor_chk.setChecked(layer.show_cursor)
            self._text_col_btn.setStyleSheet(self._swatch_btn_css(layer.text_color))
            self._text_out_btn.setStyleSheet(self._swatch_btn_css(layer.outline_color))
        else:
            self._text_group.hide()

        if isinstance(layer, ParticleLayer):
            self._particle_group.show()
            self._pt_on_chk.setChecked(bool(getattr(layer, "particles_on", True)))
            p_idx = self._pt_preset_combo.findData(layer.particle_preset)
            self._pt_preset_combo.setCurrentIndex(p_idx if p_idx >= 0 else 0)
            self._pt_count_spin.setValue(int(layer.particle_count))
            self._pt_life_spin.setValue(float(layer.lifetime))
            self._pt_ew_spin.setValue(float(layer.emitter_width))
            self._pt_eh_spin.setValue(float(getattr(layer, "emitter_height", 0.0)))
            self._pt_vel_spin.setValue(float(layer.velocity))
            self._pt_vspread_spin.setValue(float(getattr(layer, "velocity_spread", 0.25)))
            self._pt_damp_spin.setValue(float(getattr(layer, "damping", 0.0)))
            self._pt_dir_spin.setValue(float(layer.direction))
            self._pt_spread_spin.setValue(float(layer.spread))
            self._pt_acc_ang_spin.setValue(float(getattr(layer, "accel_angle", 90.0)))
            self._pt_grav_spin.setValue(float(layer.gravity))
            self._pt_orient_chk.setChecked(bool(getattr(layer, "orient_particles", False)))
            self._pt_even_chk.setChecked(bool(getattr(layer, "evenly_spaced", False)))
        else:
            self._particle_group.hide()

        # Context-aware section visibility:
        # 1) Camera tool active -> only Camera / Lighting / Audio
        # 2) Bone selected -> ONLY Selected Bone properties
        # 3) VectorLayer -> Transform + Vector Style + Brush + Align
        # 4) TextLayer -> Transform + Text + Align
        # 5) Other layers (BoneLayer w/o bone, Switch, Group, Image) -> Transform + Align
        from src.core.model.types import ToolType
        is_cam_tool = self._state.active_tool == ToolType.CAMERA
        if is_cam_tool:
            self._title.setText("Camera & Lighting")
            self._tf_group.hide()
            self._cam_group.show()
            self._light_group.show()
            self._vec_group.hide()
            self._bone_group.hide()
            self._text_group.hide()
            self._particle_group.hide()
            self._brush_group.hide()
            self._image_group.hide()
            self._align_quick_group.hide()
        elif bone_visible:
            bone_obj = next((b for b in layer.bones if b.id == self._state.selected_bone_id), None) if isinstance(layer, BoneLayer) else None
            if bone_obj is not None:
                self._title.setText(f"Bone: {bone_obj.name} ({layer.name})")
            self._tf_group.hide()
            self._cam_group.hide()
            self._light_group.hide()
            self._vec_group.hide()
            self._bone_group.show()
            self._text_group.hide()
            self._particle_group.hide()
            self._brush_group.hide()
            self._image_group.hide()
            self._audio_group.hide()
            self._align_quick_group.hide()
        else:
            from src.core.model.layers import ImageLayer
            self._tf_group.show()
            self._cam_group.hide()
            self._light_group.hide()
            self._brush_group.setVisible(isinstance(layer, VectorLayer))
            self._image_group.setVisible(isinstance(layer, ImageLayer))
            self._align_quick_group.show()

        self._updating = False

    def _on_transform_changed(self, prop: str, val: float) -> None:
        if self._updating:
            return
        layer = self._state.get_selected_layer()
        if layer is not None:
            self._state.set_layer_property_keyframe(layer, prop, val)

    def _on_cam_changed(self, prop: str, val: float) -> None:
        if self._updating:
            return
        self._state.set_camera_property_keyframe(prop, val)

    def _on_dof_changed(self, *_args) -> None:
        if self._updating:
            return
        self._state.doc.dof_enabled = self._dof_chk.isChecked()
        self._state.doc.dof_focus_z = self._dof_focus_spin.value()
        self._state.scene_dirty.emit()

    def _apply_cam_preset(self, yaw: float, pitch: float) -> None:
        own_tx = self._state.begin_undo_transaction("Apply Camera Angle Preset")
        self._state.set_camera_property_keyframe("yaw_y", yaw)
        self._state.set_camera_property_keyframe("pitch_x", pitch)
        if own_tx:
            self._state.commit_undo_transaction()

    def _on_darkness_changed(self, val: float) -> None:
        if self._updating:
            return
        self._set_light_key("darkness", val)

    def _apply_lighting_preset(self, darkness: float, rgb: tuple[int, int, int]) -> None:
        own_tx = self._state.begin_undo_transaction("Apply Lighting Preset")
        self._set_light_key("darkness", darkness)
        self._set_light_key("tint_r", float(rgb[0]))
        self._set_light_key("tint_g", float(rgb[1]))
        self._set_light_key("tint_b", float(rgb[2]))
        if own_tx:
            self._state.commit_undo_transaction()

    def _set_light_key(self, prop: str, val: float) -> None:
        from src.core.model.keyframes import KeyframeTrack
        if prop not in self._state.doc.lighting_tracks:
            self._state.doc.lighting_tracks[prop] = KeyframeTrack(prop, 0.0)
        tr = self._state.doc.lighting_tracks[prop]
        if self._state.current_frame == 0 and not tr.keyframes:
            tr.default_value = val
        else:
            tr.set_keyframe(self._state.current_frame, val, InterpolationType.SMOOTH)
        self._state.scene_dirty.emit()

    def _on_bone_angle_changed(self, val: float) -> None:
        if self._updating:
            return
        layer = self._state.get_selected_layer()
        if isinstance(layer, BoneLayer) and self._state.selected_bone_id:
            self._state.set_bone_angle(layer, self._state.selected_bone_id, val)

    def _on_bone_parent_changed(self, idx: int) -> None:
        if self._updating or idx < 0:
            return
        layer = self._state.get_selected_layer()
        if isinstance(layer, BoneLayer) and self._state.selected_bone_id:
            bone = layer.get_bone(self._state.selected_bone_id)
            if bone is not None:
                own_tx = self._state.begin_undo_transaction("Reparent Bone")
                bone.parent_id = self._bone_parent_combo.itemData(idx)
                if own_tx:
                    self._state.commit_undo_transaction()
                self._state.scene_dirty.emit()

    def _on_bone_props_changed(self, *_args) -> None:
        if self._updating:
            return
        layer = self._state.get_selected_layer()
        if isinstance(layer, BoneLayer) and self._state.selected_bone_id:
            bone = layer.get_bone(self._state.selected_bone_id)
            if bone is None:
                return
            sel_ids = list(getattr(self._state, "selected_bone_ids", []) or [])
            targets = [b for b in layer.bones if b.id in sel_ids]
            if bone not in targets:
                targets = [bone] + targets
            if len(targets) == 1:
                bone.name = self._bone_name_edit.text().strip() or bone.name
                bone.length = self._bone_len_spin.value()
            self._min_ang_spin.setEnabled(self._limit_chk.isChecked())
            self._max_ang_spin.setEnabled(self._limit_chk.isChecked())
            for tb in targets:
                tb.strength = self._bone_str_spin.value()
                if self._limit_chk.isChecked():
                    tb.min_angle = self._min_ang_spin.value()
                    tb.max_angle = self._max_ang_spin.value()
                else:
                    tb.min_angle = None
                    tb.max_angle = None
                tb.dynamics_enabled = self._dyn_chk.isChecked()
                tb.torque_force = self._dyn_torque_spin.value()
                tb.spring_force = self._dyn_spring_spin.value()
                tb.damping_force = self._dyn_damp_spin.value()
                tb.weight = self._dyn_weight_spin.value()
                tb.gravity = self._dyn_grav_spin.value()
                tb.wind_strength = self._wind_str_spin.value()
                tb.wind_direction = self._wind_dir_spin.value()
                if tb.id != self._ctrl_bone_combo.currentData():
                    tb.angle_control_bone_id = self._ctrl_bone_combo.currentData()
                tb.angle_control_scale = self._ctrl_scale_spin.value()
                tb.angle_control_delay = self._ctrl_delay_spin.value()
                tb.independent_angle = self._indep_angle_chk.isChecked()
                if tb.id != self._target_bone_combo.currentData():
                    tb.target_bone_id = self._target_bone_combo.currentData()
                tb.vitruvian_group = self._vitruvian_edit.text().strip()
                tb.shy = self._bone_shy_chk.isChecked()
                tb.squash_stretch = self._squash_chk.isChecked()
            self._state.scene_dirty.emit()

    def _pick_bone_color(self) -> None:
        layer = self._state.get_selected_layer()
        if not isinstance(layer, BoneLayer) or not self._state.selected_bone_id:
            return
        bone = layer.get_bone(self._state.selected_bone_id)
        if bone is None:
            return
        col = QColorDialog.getColor(QColor(bone.color), self, "Pick Bone Color")
        if col.isValid():
            own_tx = self._state.begin_undo_transaction("Pick Bone Color")
            sel_ids = list(getattr(self._state, "selected_bone_ids", []) or [])
            targets = [b for b in layer.bones if b.id in sel_ids] or [bone]
            if bone not in targets:
                targets.append(bone)
            for tb in targets:
                tb.color = col.name()
            if own_tx:
                self._state.commit_undo_transaction()
            self.refresh()
            self._state.scene_dirty.emit()

    def _on_switch_changed(self, idx: int) -> None:
        if self._updating or idx < 0:
            return
        layer = self._state.get_selected_layer()
        if isinstance(layer, SwitchLayer):
            child_id = self._switch_combo.itemData(idx)
            own_tx = self._state.begin_undo_transaction(f"Switch Pose: {layer.name}")
            f = self._state.current_frame
            if f == 0:
                layer.active_child_track.default_value = child_id
            elif not layer.active_child_track.keyframes and layer.active_child_track.default_value:
                layer.active_child_track.set_keyframe(0, layer.active_child_track.default_value, InterpolationType.STEP)
            layer.active_child_track.set_keyframe(f, child_id, InterpolationType.STEP)
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()

    def _on_mask_changed(self, idx: int) -> None:
        if self._updating or idx < 0:
            return
        layer = self._state.get_selected_layer()
        if layer is not None:
            own_tx = self._state.begin_undo_transaction("Change Layer Mask Mode")
            layer.mask_mode = str(self._mask_combo.itemData(idx) or "none")
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.document_changed.emit()
            self._state.scene_dirty.emit()

    def _align_selected_layer(self, mode: str) -> None:
        self._state.align_selected_layers(mode, align_to_stage=True)
        self.refresh()

    def _toggle_lock_selected_layer(self) -> None:
        layer = self._state.get_selected_layer()
        if layer is None:
            return
        own_tx = self._state.begin_undo_transaction("Toggle Layer Lock")
        layer.locked = not layer.locked
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()
