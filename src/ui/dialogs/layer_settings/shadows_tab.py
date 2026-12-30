"""Shadows & Shading tab for Layer Settings dialog."""
from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import (
    QCheckBox, QDial, QFormLayout, QGroupBox, QHBoxLayout, QVBoxLayout, QWidget,
)

from src.core.model.layers import Layer
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox, MathSpinBox as QSpinBox
from src.ui.dialogs.layer_settings.base_tab import BaseLayerSettingsTab
from src.ui.dialogs.layer_settings.widgets import get_swatch_hex, make_swatch_button


class ShadowsTab(BaseLayerSettingsTab):
    """Shadows & Shading tab: Shadow direction, Layer shading, and 3D perspective shadow."""

    def __init__(self, layer: Layer, on_live_change: Callable[[], None], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        sh_cols = QHBoxLayout(self)
        sh_left = QVBoxLayout()

        def _dir_dial(val: int) -> tuple[QDial, QSpinBox]:
            d = QDial()
            d.setRange(-360, 360)
            d.setWrapping(True)
            d.setFixedSize(44, 44)
            d.setValue(val)
            sp = QSpinBox()
            sp.setRange(-360, 360)
            sp.setSuffix("°")
            sp.setValue(val)
            sp.setFixedWidth(68)
            d.valueChanged.connect(sp.setValue)
            sp.valueChanged.connect(d.setValue)
            return d, sp

        lsh_gb = QGroupBox("Shadow Direction")
        lsh_f = QFormLayout(lsh_gb)
        sh_dial, self.sh_deg = _dir_dial(int(getattr(layer, "shadow_direction", -45)))
        drow1 = QHBoxLayout(); drow1.addWidget(sh_dial); drow1.addWidget(self.sh_deg)
        lsh_f.addRow("Shadow direction", drow1)
        sh_left.addWidget(lsh_gb)

        shg_gb = QGroupBox("Layer Shading (Inner Shadow)")
        shg_f = QFormLayout(shg_gb)
        self.shading_on = QCheckBox("Shading on")
        self.shading_on.setChecked(bool(getattr(layer, "shading_enabled", False)))
        self.sd_off = QSpinBox(); self.sd_off.setRange(0, 500); self.sd_off.setValue(int(getattr(layer, "shading_offset", 18))); self.sd_off.setSuffix(" px")
        self.sd_blur = QDoubleSpinBox(); self.sd_blur.setRange(0.0, 500.0); self.sd_blur.setValue(float(getattr(layer, "shading_blur", 10.0))); self.sd_blur.setSuffix(" px")
        self.sd_con = QSpinBox(); self.sd_con.setRange(-100, 200); self.sd_con.setValue(int(getattr(layer, "shading_contraction", 0))); self.sd_con.setSuffix(" px")
        self.sd_con.setToolTip("Positive shrinks the inner shadow band inward; negative expands it deeper across the layer")
        self.sd_inv = QCheckBox("Inverted")
        self.sd_inv.setChecked(bool(getattr(layer, "shading_inverted", False)))
        self.sd_col_btn = make_swatch_button(str(getattr(layer, "shading_color", "#000000")), self, on_live_change)
        shg_dial, self.sd_deg = _dir_dial(int(getattr(layer, "shading_direction", 315)))
        shg_f.addRow(self.shading_on)
        shg_f.addRow("Offset", self.sd_off)
        shg_f.addRow("Blur", self.sd_blur)
        shg_f.addRow("Shading color", self.sd_col_btn)
        shg_f.addRow("Contraction", self.sd_con)
        shg_f.addRow(self.sd_inv)
        drow2 = QHBoxLayout(); drow2.addWidget(shg_dial); drow2.addWidget(self.sd_deg)
        shg_f.addRow("Shading direction", drow2)
        sh_left.addWidget(shg_gb)
        sh_left.addStretch()

        sh_right = QVBoxLayout()
        s3d_gb = QGroupBox("3D Shadow (animated)")
        s3d_f = QFormLayout(s3d_gb)
        self.persp_sh_on = QCheckBox("Perspective shadow on")
        self.persp_sh_on.setChecked(bool(getattr(layer, "perspective_shadow", False)))
        s3d_f.addRow(self.persp_sh_on)
        self.s3d_blur = QDoubleSpinBox(); self.s3d_blur.setRange(0, 100); self.s3d_blur.setValue(float(getattr(layer, "perspective_shadow_blur", 8.9))); self.s3d_blur.setSuffix(" px")
        self.s3d_scale = QDoubleSpinBox(); self.s3d_scale.setRange(0.1, 10); self.s3d_scale.setValue(float(getattr(layer, "perspective_shadow_scale", 1.0)))
        self.s3d_shear = QDoubleSpinBox(); self.s3d_shear.setRange(-5, 5); self.s3d_shear.setValue(float(getattr(layer, "perspective_shadow_shear", 0.0)))
        s3d_f.addRow("Blur", self.s3d_blur)
        s3d_f.addRow("Scale", self.s3d_scale)
        s3d_f.addRow("Shear", self.s3d_shear)
        sh_right.addWidget(s3d_gb)

        cs_gb = QGroupBox("Ground / Oval Shadow (ស្រមោលក្រោម Object)")
        cs_f = QFormLayout(cs_gb)
        self.cs_on = QCheckBox("Oval shadow on (Sharp / Soft)")
        self.cs_on.setChecked(bool(getattr(layer, "contact_shadow_enabled", False)))
        cs_f.addRow(self.cs_on)
        self.cs_blur = QDoubleSpinBox(); self.cs_blur.setRange(0.0, 100.0); self.cs_blur.setValue(float(getattr(layer, "contact_shadow_blur", 0.0))); self.cs_blur.setSuffix(" px")
        self.cs_blur.setToolTip("0 px = Sharp crisp oval, > 0 px = Soft feathered oval")
        self.cs_opacity = QSpinBox(); self.cs_opacity.setRange(5, 100); self.cs_opacity.setValue(int(round(float(getattr(layer, "contact_shadow_opacity", 0.38)) * 100))); self.cs_opacity.setSuffix("%")
        self.cs_scale_x = QDoubleSpinBox(); self.cs_scale_x.setRange(0.1, 4.0); self.cs_scale_x.setSingleStep(0.05); self.cs_scale_x.setValue(float(getattr(layer, "contact_shadow_scale_x", 1.0)))
        self.cs_scale_y = QDoubleSpinBox(); self.cs_scale_y.setRange(0.05, 2.0); self.cs_scale_y.setSingleStep(0.05); self.cs_scale_y.setValue(float(getattr(layer, "contact_shadow_scale_y", 0.25)))
        self.cs_off_x = QDoubleSpinBox(); self.cs_off_x.setRange(-500.0, 500.0); self.cs_off_x.setValue(float(getattr(layer, "contact_shadow_offset_x", 0.0))); self.cs_off_x.setSuffix(" px")
        self.cs_off_y = QDoubleSpinBox(); self.cs_off_y.setRange(-500.0, 500.0); self.cs_off_y.setValue(float(getattr(layer, "contact_shadow_offset_y", 6.0))); self.cs_off_y.setSuffix(" px")
        self.cs_col_btn = make_swatch_button(str(getattr(layer, "contact_shadow_color", "#000000")), self, on_live_change)
        cs_f.addRow("Blur (0 = Sharp)", self.cs_blur)
        cs_f.addRow("Opacity", self.cs_opacity)
        cs_f.addRow("Width Scale", self.cs_scale_x)
        cs_f.addRow("Height Scale", self.cs_scale_y)
        cs_f.addRow("Offset X", self.cs_off_x)
        cs_f.addRow("Offset Y", self.cs_off_y)
        cs_f.addRow("Color", self.cs_col_btn)
        sh_right.addWidget(cs_gb)
        sh_right.addStretch()

        sh_cols.addLayout(sh_left, 3)
        sh_cols.addLayout(sh_right, 2)

    def apply_to_layer(self, layer: Layer) -> None:
        layer.shadow_direction = float(self.sh_deg.value())
        layer.perspective_shadow = self.persp_sh_on.isChecked()
        layer.perspective_shadow_blur = float(self.s3d_blur.value())
        layer.perspective_shadow_scale = float(self.s3d_scale.value())
        layer.perspective_shadow_shear = float(self.s3d_shear.value())
        layer.shading_enabled = self.shading_on.isChecked()
        layer.shading_offset = float(self.sd_off.value())
        layer.shading_blur = float(self.sd_blur.value())
        layer.shading_contraction = float(self.sd_con.value())
        layer.shading_inverted = self.sd_inv.isChecked()
        layer.shading_direction = float(self.sd_deg.value())
        layer.shading_color = get_swatch_hex(self.sd_col_btn, "#000000")
        layer.contact_shadow_enabled = self.cs_on.isChecked()
        layer.contact_shadow_blur = float(self.cs_blur.value())
        layer.contact_shadow_opacity = max(0.05, min(1.0, float(self.cs_opacity.value()) / 100.0))
        layer.contact_shadow_scale_x = float(self.cs_scale_x.value())
        layer.contact_shadow_scale_y = float(self.cs_scale_y.value())
        layer.contact_shadow_offset_x = float(self.cs_off_x.value())
        layer.contact_shadow_offset_y = float(self.cs_off_y.value())
        layer.contact_shadow_color = get_swatch_hex(self.cs_col_btn, "#000000")
