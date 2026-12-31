"""General tab for Layer Settings dialog matching Moho Pro."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from src.core.model.layers import Layer
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox, MathSpinBox as QSpinBox
from src.ui.dialogs.layer_settings.base_tab import BaseLayerSettingsTab
from src.ui.dialogs.layer_settings.widgets import (
    apply_colorize_fields,
    apply_outline_fields,
    get_swatch_hex,
    make_swatch_button,
    sync_outline_colorize_widgets,
)


class GeneralTab(BaseLayerSettingsTab):
    """General tab: Layer color, compositing effects, outline/colorizing, 3D options, tags & comments."""

    def __init__(self, layer: Layer, parent: QWidget | None = None, on_live_change=None) -> None:
        super().__init__(parent)
        self._live_cb = on_live_change or (lambda: None)
        gl = QVBoxLayout(self)
        gl.setSpacing(8)

        # Top row: Layer color & flags
        top_row = QHBoxLayout()
        top_row.addWidget(QLabel("Layer color"))
        self.lcol_combo = QComboBox()
        self.lcol_combo.addItems(["Plain", "Red", "Orange", "Yellow", "Green", "Blue", "Purple"])
        lcol_idx = self.lcol_combo.findText(str(getattr(layer, "layer_color", "Plain")))
        if lcol_idx >= 0:
            self.lcol_combo.setCurrentIndex(lcol_idx)
        top_row.addWidget(self.lcol_combo)
        top_row.addStretch()
        gl.addLayout(top_row)

        flags_row = QHBoxLayout()
        self.hide_edit_chk = QCheckBox("Hide in editing")
        self.hide_edit_chk.setChecked(bool(getattr(layer, "hide_in_editing", False)))
        self.dont_render_chk = QCheckBox("Don't render")
        self.dont_render_chk.setChecked(bool(getattr(layer, "dont_render", False)))
        self.ignore_sel_chk = QCheckBox("Ignored by Layer Selector")
        self.ignore_sel_chk.setChecked(bool(getattr(layer, "ignored_by_layer_selector", False)))
        self.anim_fx_chk = QCheckBox("Animated effects")
        self.anim_fx_chk.setChecked(bool(getattr(layer, "animated_effects", False)))
        for c in (self.hide_edit_chk, self.dont_render_chk, self.ignore_sel_chk, self.anim_fx_chk):
            flags_row.addWidget(c)
        gl.addLayout(flags_row)

        # Middle 3 columns: Compositing Effects | Outline | Colorizing
        mid_row = QHBoxLayout()
        mid_row.setSpacing(10)

        comp_gb = QGroupBox("Compositing Effects (animated)")
        cf = QFormLayout(comp_gb)
        self.vis_chk = QCheckBox("Visible")
        self.vis_chk.setChecked(bool(layer.visible))
        cf.addRow(self.vis_chk)

        self.blur_sp = QDoubleSpinBox()
        self.blur_sp.setRange(0.0, 200.0)
        self.blur_sp.setSuffix(" px")
        self.blur_sp.setValue(float(getattr(layer, "layer_blur", 0.0)))
        cf.addRow("Blur radius", self.blur_sp)

        self.op_sp = QSpinBox()
        self.op_sp.setRange(0, 200)
        self.op_sp.setSuffix("%")
        op_val = layer.tracks["opacity"].default_value if "opacity" in layer.tracks else 1.0
        self.op_sp.setValue(int(round(float(op_val) * 100.0)))
        cf.addRow("Opacity", self.op_sp)

        self.shade_rad_sp = QSpinBox()
        self.shade_rad_sp.setRange(0, 100)
        self.shade_rad_sp.setSuffix(" px")
        self.shade_rad_sp.setValue(int(round(float(getattr(layer, "shading_offset", 8.0)))))
        cf.addRow("Auto shading radius", self.shade_rad_sp)

        self.thresh_sp = QSpinBox()
        self.thresh_sp.setRange(0, 255)
        self.thresh_sp.setToolTip("0 = smooth shading; 1-255 = crisp two-tone cel cutoff threshold")
        self.thresh_sp.setValue(int(getattr(layer, "auto_shading_threshold", 0)))
        cf.addRow("Threshold (0-255)", self.thresh_sp)

        self.noise_sp = QSpinBox()
        self.noise_sp.setRange(0, 255)
        self.noise_sp.setToolTip("Deterministic animated luminance grain inside visible pixels")
        self.noise_sp.setValue(int(getattr(layer, "comp_noise", 0)))
        cf.addRow("Noise (0-255)", self.noise_sp)

        self.pix_sp = QSpinBox()
        self.pix_sp.setRange(0, 255)
        self.pix_sp.setSuffix(" px")
        self.pix_sp.setToolTip("Nearest-neighbor retro block pixelation size in pixels")
        self.pix_sp.setValue(int(getattr(layer, "pixelation", 0)))
        cf.addRow("Pixelation (0-255)", self.pix_sp)

        self.flip_h_chk = QCheckBox("Flip horizontally")
        self.flip_h_chk.setChecked(bool(getattr(layer, "flip_h", False)))
        self.flip_v_chk = QCheckBox("Flip vertically")
        self.flip_v_chk.setChecked(bool(getattr(layer, "flip_v", False)))
        cf.addRow(self.flip_h_chk)
        cf.addRow(self.flip_v_chk)
        mid_row.addWidget(comp_gb, 2)

        # Outline (animated)
        out_gb = QGroupBox("Outline (animated)")
        of = QFormLayout(out_gb)
        self.outline_on_chk = QCheckBox("Outline on")
        self.outline_on_chk.setChecked(bool(getattr(layer, "outline_enabled", False)))
        of.addRow(self.outline_on_chk)

        self.outline_w_sp = QSpinBox()
        self.outline_w_sp.setRange(1, 100)
        self.outline_w_sp.setSuffix(" px")
        self.outline_w_sp.setValue(int(round(float(getattr(layer, "outline_width", 3.0)))))
        self.outline_w_sp.setEnabled(self.outline_on_chk.isChecked())
        self.outline_on_chk.toggled.connect(self.outline_w_sp.setEnabled)
        of.addRow("Width", self.outline_w_sp)

        self.outline_col_btn = make_swatch_button(str(getattr(layer, "outline_color", "#FFFFFF")), self, self._live_cb)
        of.addRow("Color", self.outline_col_btn)
        mid_row.addWidget(out_gb, 1)

        # Colorizing (animated)
        col_gb = QGroupBox("Colorizing (animated)")
        clf = QFormLayout(col_gb)
        self.colorize_chk = QCheckBox("Colorize layer")
        self.colorize_chk.setChecked(bool(getattr(layer, "fill_overlay_enabled", False)))
        clf.addRow(self.colorize_chk)
        self.colorize_col_btn = make_swatch_button(str(getattr(layer, "fill_overlay_color", "#38BDF8")), self, self._live_cb)
        clf.addRow("Color", self.colorize_col_btn)
        mid_row.addWidget(col_gb, 1)

        gl.addLayout(mid_row)

        # Options box
        opt_gb = QGroupBox("Options")
        og = QGridLayout(opt_gb)
        self.rot_path_chk = QCheckBox("Rotate with path")
        self.rot_path_chk.setChecked(bool(getattr(layer, "follow_path_rotate", True)))
        self.scale_comp_chk = QCheckBox("Scale compensation")
        self.scale_comp_chk.setChecked(bool(getattr(layer, "scale_compensation", True)))
        self.scale_comp_chk.setToolTip("When checked, vector strokes scale proportionally with the layer; uncheck to keep line thickness constant when resizing")
        self.hsv_chk = QCheckBox("Use HSV modifier")
        self.hsv_chk.setChecked(bool(getattr(layer, "use_hsv_modifier", False)))
        self.imm_cam_chk = QCheckBox("Immune to camera")
        self.imm_cam_chk.setChecked(bool(getattr(layer, "immune_to_camera", False)))
        self.emb_script_chk = QCheckBox("Embedded script")
        self.emb_script_chk.setChecked(bool(getattr(layer, "embedded_script", "")))
        self.imm_dof_chk = QCheckBox("Immune to depth of field")
        self.imm_dof_chk.setChecked(bool(getattr(layer, "immune_to_dof", False)))

        og.addWidget(self.rot_path_chk, 0, 0)
        og.addWidget(self.scale_comp_chk, 0, 1)
        og.addWidget(self.hsv_chk, 1, 0)
        og.addWidget(self.imm_cam_chk, 1, 1)
        og.addWidget(self.emb_script_chk, 2, 0)
        og.addWidget(self.imm_dof_chk, 2, 1)

        og.addWidget(QLabel("Face camera"), 0, 2)
        self.face_cam_cb = QComboBox()
        self.face_cam_cb.addItem("No", "none")
        self.face_cam_cb.addItem("Pivot X Axis", "x_axis")
        self.face_cam_cb.addItem("Pivot Y Axis", "y_axis")
        self.face_cam_cb.addItem("Free Pivot", "all_axes")
        fc_mode = str(getattr(layer, "face_camera_mode", "none"))
        if fc_mode not in ("none", "x_axis", "y_axis", "all_axes"):
            fc_mode = "y_axis" if bool(getattr(layer, "face_camera", False)) else "none"
        elif fc_mode == "none" and bool(getattr(layer, "face_camera", False)):
            fc_mode = "y_axis"
        fc_idx = self.face_cam_cb.findData(fc_mode)
        if fc_idx >= 0:
            self.face_cam_cb.setCurrentIndex(fc_idx)
        self.face_cam_cb.setToolTip(
            "No: នៅនឹងថ្កល់ | Pivot X Axis: ផ្ងារលើ-ក្រោម | Pivot Y Axis: បង្វិលឆ្វេង-ស្តាំ (ដើមឈើ/តួអង្គ) | Free Pivot: បង្វិលគ្រប់ទិស (ពពក/ផ្សែង)"
        )
        og.addWidget(self.face_cam_cb, 0, 3)

        og.addWidget(QLabel("Blending"), 1, 2)
        self.blend_cb = QComboBox()
        self.blend_cb.addItems(["Normal", "Multiply", "Screen", "Overlay", "Darken", "Lighten", "Add"])
        b_idx = self.blend_cb.findText(str(getattr(layer, "blend_mode", "Normal")).capitalize())
        if b_idx >= 0:
            self.blend_cb.setCurrentIndex(b_idx)
        og.addWidget(self.blend_cb, 1, 3)
        gl.addWidget(opt_gb)

        # Tags & Comments
        self.tags_edit = QLineEdit(", ".join(getattr(layer, "tags", [])))
        self.comments_edit = QTextEdit(str(getattr(layer, "comments", "")))
        self.comments_edit.setMaximumHeight(55)
        meta_f = QFormLayout()
        meta_f.addRow("Tags:", self.tags_edit)
        meta_f.addRow("Comments:", self.comments_edit)
        gl.addLayout(meta_f)

    def apply_to_layer(self, layer: Layer) -> None:
        layer.layer_color = self.lcol_combo.currentText()
        layer.hide_in_editing = self.hide_edit_chk.isChecked()
        layer.dont_render = self.dont_render_chk.isChecked()
        layer.ignored_by_layer_selector = self.ignore_sel_chk.isChecked()
        layer.animated_effects = self.anim_fx_chk.isChecked()
        layer.visible = self.vis_chk.isChecked()
        layer.layer_blur = float(self.blur_sp.value())
        layer.shading_offset = float(self.shade_rad_sp.value())
        layer.auto_shading_threshold = int(self.thresh_sp.value())
        layer.comp_noise = int(self.noise_sp.value())
        layer.pixelation = int(self.pix_sp.value())
        layer.flip_h = self.flip_h_chk.isChecked()
        layer.flip_v = self.flip_v_chk.isChecked()
        apply_outline_fields(
            layer,
            self.outline_on_chk.isChecked(),
            float(self.outline_w_sp.value()),
            get_swatch_hex(self.outline_col_btn, "#FFFFFF"),
        )
        apply_colorize_fields(
            layer,
            self.colorize_chk.isChecked(),
            get_swatch_hex(self.colorize_col_btn, "#38BDF8"),
        )
        layer.follow_path_rotate = self.rot_path_chk.isChecked()
        layer.scale_compensation = self.scale_comp_chk.isChecked()
        layer.use_hsv_modifier = self.hsv_chk.isChecked()
        layer.immune_to_camera = self.imm_cam_chk.isChecked()
        layer.immune_to_dof = self.imm_dof_chk.isChecked()
        fc_mode_val = str(self.face_cam_cb.currentData() or "none")
        layer.face_camera_mode = fc_mode_val
        layer.face_camera = (fc_mode_val != "none")
        layer.blend_mode = self.blend_cb.currentText().lower()
        layer.tags = [t.strip() for t in self.tags_edit.text().split(",") if t.strip()]
        layer.comments = self.comments_edit.toPlainText()

    def sync_from_layer(self, layer: Layer) -> None:
        """Refresh shared controls from *layer* when edited in another tab."""
        sync_outline_colorize_widgets(
            layer,
            out_chk=self.outline_on_chk,
            out_spin=self.outline_w_sp,
            out_swatch=self.outline_col_btn,
            col_chk=self.colorize_chk,
            col_swatch=self.colorize_col_btn,
            blur_spin=self.blur_sp,
        )
        for sp, val in ((self.noise_sp, int(getattr(layer, "comp_noise", 0))), (self.pix_sp, int(getattr(layer, "pixelation", 0)))):
            sp.blockSignals(True)
            sp.setValue(val)
            sp.blockSignals(False)
        self.outline_w_sp.setEnabled(self.outline_on_chk.isChecked())
        for w in (self.vis_chk, self.op_sp, self.blend_cb):
            w.blockSignals(True)
        self.vis_chk.setChecked(bool(layer.visible))
        if "opacity" in layer.tracks:
            self.op_sp.setValue(int(round(float(layer.tracks["opacity"].default_value) * 100.0)))
        b_idx = self.blend_cb.findText(str(getattr(layer, "blend_mode", "Normal")).capitalize())
        if b_idx >= 0:
            self.blend_cb.setCurrentIndex(b_idx)
        for w in (self.vis_chk, self.op_sp, self.blend_cb):
            w.blockSignals(False)
