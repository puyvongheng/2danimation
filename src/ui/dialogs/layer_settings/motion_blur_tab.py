"""Motion Blur tab for Layer Settings dialog."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QFormLayout, QGroupBox, QVBoxLayout, QWidget

from src.core.model.layers import Layer
from src.ui.components.spinner import MathSpinBox as QSpinBox
from src.ui.dialogs.layer_settings.base_tab import BaseLayerSettingsTab


class MotionBlurTab(BaseLayerSettingsTab):
    """Motion Blur tab: Animated motion blur parameters."""

    def __init__(self, layer: Layer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        mbl = QVBoxLayout(self)
        mb_gb = QGroupBox("Motion Blur (animated)")
        mbf = QFormLayout(mb_gb)
        self.mb_on = QCheckBox("Motion blur on")
        self.mb_on.setChecked(bool(getattr(layer, "motion_blur", False)))
        self.mb_sub = QCheckBox("Sub-frame motion blur")
        mbf.addRow(self.mb_on)
        mbf.addRow(self.mb_sub)
        self.mb_frames = QSpinBox(); self.mb_frames.setRange(1, 20); self.mb_frames.setValue(2)
        self.mb_pct = QSpinBox(); self.mb_pct.setRange(10, 400); self.mb_pct.setValue(100); self.mb_pct.setSuffix("%")
        self.mb_start = QSpinBox(); self.mb_start.setRange(0, 100); self.mb_start.setValue(30); self.mb_start.setSuffix("%")
        self.mb_end = QSpinBox(); self.mb_end.setRange(0, 100); self.mb_end.setValue(10); self.mb_end.setSuffix("%")
        self.mb_rad = QSpinBox(); self.mb_rad.setRange(0, 100); self.mb_rad.setValue(6); self.mb_rad.setSuffix(" px")
        mbf.addRow("Frame count", self.mb_frames)
        mbf.addRow("Frame percentage", self.mb_pct)
        mbf.addRow("Start opacity", self.mb_start)
        mbf.addRow("End opacity", self.mb_end)
        mbf.addRow("Blur radius", self.mb_rad)
        mbl.addWidget(mb_gb)
        mbl.addStretch()

    def apply_to_layer(self, layer: Layer) -> None:
        layer.motion_blur = self.mb_on.isChecked()
