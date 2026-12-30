"""Depth Sort tab for container layers (Bone, Group, Switch) in Layer Settings."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QGroupBox, QVBoxLayout, QWidget

from src.core.model.layers import Layer
from src.ui.dialogs.layer_settings.base_tab import BaseLayerSettingsTab


class DepthSortTab(BaseLayerSettingsTab):
    """Depth Sort tab: Sort layers by depth, true distance, and animated layer order."""

    def __init__(self, layer: Layer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        ds_l = QVBoxLayout(self)
        ds_gb = QGroupBox("Depth Sorting")
        ds_f = QVBoxLayout(ds_gb)
        self.sort_depth_chk = QCheckBox("Sort layers by depth")
        self.sort_depth_chk.setChecked(bool(getattr(layer, "sort_layers_by_depth", False)))
        self.sort_true_dist_chk = QCheckBox("Sort by true distance")
        self.sort_true_dist_chk.setChecked(bool(getattr(layer, "sort_by_true_distance", False)))
        self.sort_true_dist_chk.setEnabled(self.sort_depth_chk.isChecked())
        self.sort_depth_chk.toggled.connect(self.sort_true_dist_chk.setEnabled)
        self.anim_order_chk = QCheckBox("Enable animated layer order")
        self.anim_order_chk.setChecked(bool(getattr(layer, "animated_layer_order", False)))
        ds_f.addWidget(self.sort_depth_chk)
        ds_f.addWidget(self.sort_true_dist_chk)
        ds_f.addWidget(self.anim_order_chk)
        ds_l.addWidget(ds_gb)
        ds_l.addStretch()

    def apply_to_layer(self, layer: Layer) -> None:
        layer.sort_layers_by_depth = self.sort_depth_chk.isChecked()
        layer.sort_by_true_distance = self.sort_true_dist_chk.isChecked()
        layer.animated_layer_order = self.anim_order_chk.isChecked()
