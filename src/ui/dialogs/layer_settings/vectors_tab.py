"""Vectors tab (Noise Settings + live animated preview + Warp layer) for Layer Settings."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget,
)

from src.core.model.layers import Layer
from src.core.model.types import LayerType
from src.state.studio_state import StudioState
from src.ui.components.spinner import MathSpinBox as QSpinBox
from src.ui.dialogs.layer_settings.base_tab import BaseLayerSettingsTab
from src.ui.dialogs.layer_settings.widgets import NoisePreviewWidget


class VectorsTab(BaseLayerSettingsTab):
    """Vectors tab: Noise Settings with animated preview and warp layer selection."""

    def __init__(self, state: StudioState, layer: Layer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        vl = QVBoxLayout(self)

        noise_gb = QGroupBox("Noise Settings")
        ng_row = QHBoxLayout(noise_gb)
        nf = QFormLayout()
        self.noisy_out = QCheckBox("Noisy outlines")
        self.noisy_out.setChecked(bool(getattr(layer, "wavy_noise", False)))
        self.noisy_fill = QCheckBox("Noisy fills")
        self.noisy_fill.setChecked(bool(getattr(layer, "noisy_fills", False)))
        self.anim_noise = QCheckBox("Animated noise")
        self.anim_noise.setChecked(bool(getattr(layer, "noise_animated", False)))
        self.extra_sketchy = QCheckBox("Extra sketchy")
        self.extra_sketchy.setChecked(bool(getattr(layer, "noise_extra_sketchy", False)))
        nf.addRow(self.noisy_out)
        nf.addRow(self.noisy_fill)
        nf.addRow(self.anim_noise)
        nf.addRow(self.extra_sketchy)

        self.noise_offset_sp = QSpinBox()
        self.noise_offset_sp.setRange(0, 100)
        self.noise_offset_sp.setValue(int(getattr(layer, "noise_offset", 6)))
        self.noise_offset_sp.setSuffix(" px")
        self.noise_scale_sp = QSpinBox()
        self.noise_scale_sp.setRange(4, 200)
        self.noise_scale_sp.setValue(int(getattr(layer, "noise_scale", 48)))
        self.noise_scale_sp.setSuffix(" px")
        self.noise_interval_sp = QSpinBox()
        self.noise_interval_sp.setRange(1, 120)
        self.noise_interval_sp.setValue(int(getattr(layer, "noise_interval", 1)))
        self.noise_interval_sp.setEnabled(self.anim_noise.isChecked())
        self.anim_noise.toggled.connect(self.noise_interval_sp.setEnabled)
        self.noise_lines_sp = QSpinBox()
        self.noise_lines_sp.setRange(1, 5)
        self.noise_lines_sp.setValue(int(getattr(layer, "noise_line_count", 1)))
        nf.addRow("Offset", self.noise_offset_sp)
        nf.addRow("Scale", self.noise_scale_sp)
        nf.addRow("Interval (frames)", self.noise_interval_sp)
        nf.addRow("Line count", self.noise_lines_sp)

        self.noise_preview = NoisePreviewWidget()

        def _sync_noise_preview(*_a) -> None:
            self.noise_preview.noisy_outlines = self.noisy_out.isChecked()
            self.noise_preview.noisy_fills = self.noisy_fill.isChecked()
            self.noise_preview.extra_sketchy = self.extra_sketchy.isChecked()
            self.noise_preview.offset_px = self.noise_offset_sp.value()
            self.noise_preview.scale_px = self.noise_scale_sp.value()
            self.noise_preview.line_count = self.noise_lines_sp.value()
            self.noise_preview.set_animated(self.anim_noise.isChecked(), self.noise_interval_sp.value())

        for w_sig in (
            self.noisy_out.toggled,
            self.noisy_fill.toggled,
            self.anim_noise.toggled,
            self.extra_sketchy.toggled,
            self.noise_offset_sp.valueChanged,
            self.noise_scale_sp.valueChanged,
            self.noise_interval_sp.valueChanged,
            self.noise_lines_sp.valueChanged,
        ):
            w_sig.connect(_sync_noise_preview)
        _sync_noise_preview()

        ng_row.addLayout(nf)
        ng_row.addWidget(self.noise_preview, stretch=1)
        vl.addWidget(noise_gb)

        self.anim_shape_order = QCheckBox("Animated shape order")
        self.anim_shape_order.setChecked(bool(getattr(layer, "animated_shape_order", False)))
        self.gap_filling = QCheckBox("Gap filling")
        self.gap_filling.setChecked(bool(getattr(layer, "gap_filling", False)))
        self.antialiasing = QCheckBox("Antialiasing")
        self.antialiasing.setChecked(bool(getattr(layer, "antialiasing", True)))
        vl.addWidget(self.anim_shape_order)
        vl.addWidget(self.gap_filling)
        vl.addWidget(self.antialiasing)

        vl.addWidget(QLabel("Select warp layer:"))
        self.warp_cb = QComboBox()
        self.warp_cb.addItem("None", "")
        def _collect_warp_candidates(items) -> None:
            for lyr in items:
                if lyr.id != layer.id and getattr(lyr, "layer_type", None) in (LayerType.MESH3D, LayerType.VECTOR):
                    self.warp_cb.addItem(lyr.name, lyr.id)
                if getattr(lyr, "children", None):
                    _collect_warp_candidates(lyr.children)
        _collect_warp_candidates(state.doc.layers)
        cur_warp = getattr(layer, "mesh_layer_id", None) or getattr(layer, "curver_layer_id", None) or ""
        widx = self.warp_cb.findData(cur_warp)
        if widx >= 0:
            self.warp_cb.setCurrentIndex(widx)
        vl.addWidget(self.warp_cb)

        self.compressible_curver = QCheckBox("Compressible curver")
        self.compressible_curver.setChecked(bool(getattr(layer, "compressible_curver", True)))
        self.frame_dep_warp = QCheckBox("Frame-dependent warping")
        self.frame_dep_warp.setChecked(bool(getattr(layer, "frame_dependent_warping", False)))
        vl.addWidget(self.compressible_curver)
        vl.addWidget(self.frame_dep_warp)
        vl.addStretch()

    def apply_to_layer(self, layer: Layer) -> None:
        layer.wavy_noise = self.noisy_out.isChecked()
        layer.noisy_fills = self.noisy_fill.isChecked()
        layer.noise_animated = self.anim_noise.isChecked()
        layer.noise_extra_sketchy = self.extra_sketchy.isChecked()
        layer.noise_offset = float(self.noise_offset_sp.value())
        layer.noise_scale = float(self.noise_scale_sp.value())
        layer.noise_interval = int(self.noise_interval_sp.value())
        layer.noise_line_count = int(self.noise_lines_sp.value())
        if hasattr(layer, "animated_shape_order"):
            layer.animated_shape_order = self.anim_shape_order.isChecked()
        if hasattr(layer, "gap_filling"):
            layer.gap_filling = self.gap_filling.isChecked()
        if hasattr(layer, "antialiasing"):
            layer.antialiasing = self.antialiasing.isChecked()
        if hasattr(layer, "compressible_curver"):
            layer.compressible_curver = self.compressible_curver.isChecked()
        if hasattr(layer, "frame_dependent_warping"):
            layer.frame_dependent_warping = self.frame_dep_warp.isChecked()

        def _apply_noise_children(items) -> None:
            for ch in items:
                ch.wavy_noise = layer.wavy_noise
                ch.noisy_fills = layer.noisy_fills
                ch.noise_animated = layer.noise_animated
                ch.noise_extra_sketchy = layer.noise_extra_sketchy
                ch.noise_offset = layer.noise_offset
                ch.noise_scale = layer.noise_scale
                ch.noise_interval = layer.noise_interval
                ch.noise_line_count = layer.noise_line_count
                if getattr(ch, "children", None):
                    _apply_noise_children(ch.children)

        if getattr(layer, "children", None):
            _apply_noise_children(layer.children)
        wid = str(self.warp_cb.currentData() or "")
        w_lyr = self._state.doc.find_layer(wid) if (self._state is not None and wid) else None
        if w_lyr is not None and getattr(w_lyr, "curver_enabled", False):
            layer.curver_layer_id = wid
            layer.mesh_layer_id = None
        else:
            layer.mesh_layer_id = wid or None
            if not wid:
                layer.curver_layer_id = None
