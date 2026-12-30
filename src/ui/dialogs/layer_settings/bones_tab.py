"""Bones tab (Binding Mode, Nested Control, Gravity Dynamics) for BoneLayer."""
from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import QCheckBox, QFormLayout, QGroupBox, QRadioButton, QVBoxLayout, QWidget

from src.core.model.layers import BoneLayer, Layer
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox
from src.ui.dialogs.layer_settings.base_tab import BaseLayerSettingsTab


class BonesTab(BaseLayerSettingsTab):
    """Bones tab: Binding Mode, Allow nested layer control, and Gravity Dynamics."""

    def __init__(self, layer: BoneLayer, on_live_change: Callable[[], None], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        bn_l = QVBoxLayout(self)

        bind_gb = QGroupBox("Binding Mode")
        bind_v = QVBoxLayout(bind_gb)
        self.rb_flex_bind = QRadioButton("Flexible binding")
        self.rb_reg_bind = QRadioButton("Region binding")
        cur_bm = str(getattr(layer, "binding_mode", "flexible")).lower()
        self.rb_flex_bind.setChecked(cur_bm != "region")
        self.rb_reg_bind.setChecked(cur_bm == "region")
        self.rb_flex_bind.toggled.connect(lambda *_a: on_live_change())
        bind_v.addWidget(self.rb_flex_bind)
        bind_v.addWidget(self.rb_reg_bind)
        bn_l.addWidget(bind_gb)

        self.nested_ctrl_chk = QCheckBox("Allow nested layer control")
        self.nested_ctrl_chk.setChecked(bool(getattr(layer, "allow_nested_control", True)))
        self.nested_ctrl_chk.setToolTip("When unchecked, bones in this layer only deform direct children and do not propagate into nested Group/Switch/Bone sublayers")
        bn_l.addWidget(self.nested_ctrl_chk)

        grav_gb = QGroupBox("Gravity Dynamics")
        grav_f = QFormLayout(grav_gb)
        self.grav_str_sp = QDoubleSpinBox()
        self.grav_str_sp.setRange(0.0, 500.0)
        self.grav_str_sp.setDecimals(0)
        self.grav_str_sp.setSuffix("%")
        g_str = layer.tracks["gravity_strength"].default_value if "gravity_strength" in layer.tracks else 0.0
        self.grav_str_sp.setValue(float(g_str))

        self.grav_dir_sp = QDoubleSpinBox()
        self.grav_dir_sp.setRange(0.0, 360.0)
        self.grav_dir_sp.setDecimals(0)
        self.grav_dir_sp.setSuffix("°")
        g_dir = layer.tracks["gravity_direction"].default_value if "gravity_direction" in layer.tracks else 270.0
        self.grav_dir_sp.setValue(float(g_dir))

        grav_f.addRow("Strength:", self.grav_str_sp)
        grav_f.addRow("Direction:", self.grav_dir_sp)
        bn_l.addWidget(grav_gb)
        bn_l.addStretch()

    def apply_to_layer(self, layer: Layer) -> None:
        if not isinstance(layer, BoneLayer):
            return
        layer.binding_mode = "region" if self.rb_reg_bind.isChecked() else "flexible"
        layer.allow_nested_control = self.nested_ctrl_chk.isChecked()
        if "gravity_strength" in layer.tracks:
            layer.tracks["gravity_strength"].default_value = float(self.grav_str_sp.value())
        if "gravity_direction" in layer.tracks:
            layer.tracks["gravity_direction"].default_value = float(self.grav_dir_sp.value())
