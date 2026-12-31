"""Illustrator-style 3D & Materials dialog for converting and sculpting 2D Vector shapes into 3D."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.core.model.layers import Mesh3DLayer, VectorLayer


class Vector3DMaterialsDialog(QDialog):
    """Studio dialog for Extrude & Bevel, Revolve, Inflate, Twist/Taper, Materials, Lighting & Map Art."""

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode

        light = is_light_mode()
        if light:
            bg, fg, gb_bdr, gb_fg, btn, btn_bdr, btn_h, acc, inp, muted = (
                "#F8FAFC", "#0F172A", "#CBD5E1", "#2563EB",
                "#FFFFFF", "#CBD5E1", "#E2E8F0", "#2563EB", "#FFFFFF", "#475569",
            )
        else:
            bg, fg, gb_bdr, gb_fg, btn, btn_bdr, btn_h, acc, inp, muted = (
                "#181C24", "#E2E8F0", "#2D3545", "#93C5FD",
                "#262D3B", "#3B4559", "#2E3748", "#38BDF8", "#11151C", "#94A3B8",
            )
        self.setStyleSheet(
            f"QDialog {{ background: {bg}; color: {fg}; }}"
            "QLabel { background: transparent; }"
            f"QLabel#Vec3dHint {{ color: {muted}; font-size: 11px; }}"
            f"QGroupBox {{ border: 1px solid {gb_bdr}; border-radius: 0px; margin-top: 8px; padding-top: 10px; font-weight: bold; color: {gb_fg}; }}"
            "QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }"
            f"QPushButton {{ background: {btn}; border: 1px solid {btn_bdr}; border-radius: 0px; padding: 5px 10px; color: {fg}; }}"
            f"QPushButton:hover {{ border-color: {acc}; background: {btn_h}; }}"
            f"QPushButton:checked {{ background: #0284C7; border-color: {acc}; color: #FFFFFF; }}"
            f"QComboBox, QDoubleSpinBox, QLineEdit {{ background: {inp}; border: 1px solid {gb_bdr}; border-radius: 0px; padding: 3px 6px; color: {fg}; }}"
        )

    def __init__(self, state, parent=None) -> None:
        super().__init__(parent)
        self._state = state
        self.setWindowTitle("3D & Materials — Vector to 3D (Extrude / Revolve / Inflate)")
        self.setMinimumWidth(420)
        self.apply_theme_styles()

        root = QVBoxLayout(self)
        root.setSpacing(10)

        hint = QLabel("ជ្រើសរើស Vector Layer រួចបម្លែងទៅជា 3D (Extrude & Bevel / Revolve 360° / Inflate)។")
        hint.setObjectName("Vec3dHint")
        root.addWidget(hint)

        # 3 Main Modes
        mode_row = QHBoxLayout()
        self._mode_btns: dict[str, QPushButton] = {}
        self._mode = "extrude"
        for key, label, tip in (
            ("extrude", "Extrude & Bevel", "ទាញកម្រាស់ និងកាត់គែម (Logo / អក្សរ 3D)"),
            ("revolve", "Revolve 360°", "បង្វិលជុំវិញអ័ក្ស 360° (ដបទឹក / កែវ / ផ្លែប៉ោម)"),
            ("inflate", "Inflate (បំប៉ោង)", "បំប៉ោងដូចខ្នើយ ឬប៉េងប៉ោង (Sticker 3D)"),
        ):
            b = QPushButton(label)
            b.setCheckable(True)
            b.setChecked(key == "extrude")
            b.setToolTip(tip)
            b.clicked.connect(lambda _c=False, k=key: self._set_mode(k))
            self._mode_btns[key] = b
            mode_row.addWidget(b)
        root.addLayout(mode_row)

        tabs = QTabWidget()
        root.addWidget(tabs)

        # Tab 1: Object & Modifiers
        obj_tab = QWidget()
        obj_lay = QVBoxLayout(obj_tab)

        shape_box = QGroupBox("3D Shape & Modifiers (Twist / Taper / Bevel)")
        sf = QFormLayout(shape_box)

        self.sp_depth = self._spin(80.0, 4.0, 400.0, 5.0)
        sf.addRow("Depth / Inflate (px):", self.sp_depth)

        self.sp_bevel = self._spin(10.0, 0.0, 60.0, 1.0)
        sf.addRow("Bevel Size:", self.sp_bevel)

        self.cb_bevel_shape = QComboBox()
        self.cb_bevel_shape.addItems(["round", "chamfer"])
        sf.addRow("Bevel Shape:", self.cb_bevel_shape)

        self.sp_rev_angle = self._spin(360.0, 15.0, 360.0, 15.0)
        sf.addRow("Revolve Angle (°):", self.sp_rev_angle)

        self.cb_rev_axis = QComboBox()
        self.cb_rev_axis.addItems(["left", "right", "center"])
        sf.addRow("Revolve Axis:", self.cb_rev_axis)

        self.chk_both_sides = QCheckBox("Inflate Both Sides (បំប៉ោងទាំងសងខាង)")
        self.chk_both_sides.setChecked(True)
        sf.addRow(self.chk_both_sides)

        self.sp_twist = self._spin(0.0, -360.0, 360.0, 10.0)
        sf.addRow("Twist (° មួលរមួល):", self.sp_twist)

        self.sp_taper = self._spin(0.0, -0.8, 0.8, 0.05)
        sf.addRow("Taper (ពង្រួមចុង):", self.sp_taper)

        obj_lay.addWidget(shape_box)
        tabs.addTab(obj_tab, "Object")

        # Tab 2: Materials & Map Art
        mat_tab = QWidget()
        mat_lay = QVBoxLayout(mat_tab)

        mat_box = QGroupBox("Materials (សាច់វត្ថុ) & Map Art")
        mf = QFormLayout(mat_box)

        self.cb_material = QComboBox()
        self.cb_material.addItems(["plastic", "metal", "wood", "glass"])
        self.cb_material.currentTextChanged.connect(self._sync_live_mesh_props)
        mf.addRow("Material:", self.cb_material)

        self.sp_roughness = self._spin(0.35, 0.05, 1.0, 0.05)
        self.sp_roughness.valueChanged.connect(self._sync_live_mesh_props)
        mf.addRow("Roughness:", self.sp_roughness)

        map_row = QHBoxLayout()
        self.ed_map_art = QLineEdit()
        self.ed_map_art.setPlaceholderText("Optional logo / texture image...")
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self._browse_map_art)
        map_row.addWidget(self.ed_map_art)
        map_row.addWidget(browse_btn)
        mf.addRow("Map Art / Logo:", map_row)

        mat_lay.addWidget(mat_box)
        mat_lay.addStretch(1)
        tabs.addTab(mat_tab, "Materials")

        # Tab 3: Lighting & Shadow
        lit_tab = QWidget()
        lit_lay = QVBoxLayout(lit_tab)
        lit_box = QGroupBox("3D Lighting & Shadow")
        lf = QFormLayout(lit_box)

        self.sp_az = self._spin(35.0, -180.0, 180.0, 5.0)
        self.sp_az.valueChanged.connect(self._sync_live_mesh_props)
        lf.addRow("Light Azimuth (°):", self.sp_az)

        self.sp_el = self._spin(55.0, -85.0, 85.0, 5.0)
        self.sp_el.valueChanged.connect(self._sync_live_mesh_props)
        lf.addRow("Light Elevation (°):", self.sp_el)

        self.sp_lint = self._spin(1.0, 0.1, 2.5, 0.1)
        self.sp_lint.valueChanged.connect(self._sync_live_mesh_props)
        lf.addRow("Intensity:", self.sp_lint)

        self.chk_shadow = QCheckBox("Cast Shadow (បង្កើតស្រមោល)")
        self.chk_shadow.toggled.connect(self._sync_live_mesh_props)
        lf.addRow(self.chk_shadow)

        lit_lay.addWidget(lit_box)
        lit_lay.addStretch(1)
        tabs.addTab(lit_tab, "Lighting")

        # Action Buttons
        from PySide6.QtCore import QSize
        from src.ui.modern_icons import make_studio_icon
        btn_row = QHBoxLayout()
        apply_btn = QPushButton("Convert / Apply 3D")
        apply_btn.setIcon(make_studio_icon("orbit_3d", color="#FFFFFF", size=14))
        apply_btn.setIconSize(QSize(14, 14))
        apply_btn.setStyleSheet("QPushButton { background: #0284C7; color: #FFFFFF; border-color: #38BDF8; font-weight: bold; padding: 7px 14px; }")
        apply_btn.clicked.connect(self._apply)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.close)
        btn_row.addWidget(apply_btn)
        btn_row.addWidget(close_btn)
        root.addLayout(btn_row)

    @staticmethod
    def _spin(val: float, lo: float, hi: float, step: float) -> QDoubleSpinBox:
        sp = QDoubleSpinBox()
        sp.setRange(lo, hi)
        sp.setSingleStep(step)
        sp.setValue(val)
        return sp

    def _set_mode(self, mode: str) -> None:
        self._mode = mode
        for k, b in self._mode_btns.items():
            b.setChecked(k == mode)

    def _browse_map_art(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select Map Art Image", "", "Images (*.png *.jpg *.jpeg *.webp *.bmp)")
        if path:
            self.ed_map_art.setText(path)
            self._sync_live_mesh_props()

    def _sync_live_mesh_props(self) -> None:
        lyr = self._state.get_selected_layer()
        if not isinstance(lyr, Mesh3DLayer):
            return
        own_tx = self._state.begin_undo_transaction("Edit 3D Material / Lighting")
        mat = self.cb_material.currentText()
        lyr.material_preset = mat
        lyr.roughness = float(self.sp_roughness.value())
        lyr.metallic = 1.0 if mat == "metal" else 0.0
        lyr.light_azimuth = float(self.sp_az.value())
        lyr.light_elevation = float(self.sp_el.value())
        lyr.light_intensity = float(self.sp_lint.value())
        lyr.cast_shadow = bool(self.chk_shadow.isChecked())
        lyr.map_art_path = self.ed_map_art.text().strip()
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()

    def _apply(self) -> None:
        lyr = self._state.get_selected_layer()
        if isinstance(lyr, VectorLayer):
            mat = self.cb_material.currentText()
            own_tx = self._state.begin_undo_transaction("Apply 3D & Materials")
            self._state.apply_vector_3d_materials(
                mode=self._mode,
                depth_px=float(self.sp_depth.value()),
                bevel_size=float(self.sp_bevel.value()),
                bevel_shape=self.cb_bevel_shape.currentText(),
                revolve_angle=float(self.sp_rev_angle.value()),
                revolve_axis=self.cb_rev_axis.currentText(),
                inflate_both_sides=bool(self.chk_both_sides.isChecked()),
                twist_deg=float(self.sp_twist.value()),
                taper=float(self.sp_taper.value()),
                material_preset=mat,
                roughness=float(self.sp_roughness.value()),
                metallic=1.0 if mat == "metal" else 0.0,
                light_azimuth=float(self.sp_az.value()),
                light_elevation=float(self.sp_el.value()),
                light_intensity=float(self.sp_lint.value()),
                cast_shadow=bool(self.chk_shadow.isChecked()),
                map_art_path=self.ed_map_art.text().strip(),
            )
            if own_tx:
                self._state.commit_undo_transaction()
        elif isinstance(lyr, Mesh3DLayer):
            self._sync_live_mesh_props()
