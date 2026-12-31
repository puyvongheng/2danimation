"""Particles tab for ParticleLayer in Layer Settings."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QCheckBox, QFormLayout, QHBoxLayout, QPushButton, QSlider, QWidget

from src.core.interpolation.evaluator import evaluate_layer_transform
from src.core.model.layers import ImageLayer, Layer, ParticleLayer
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox, MathSpinBox as QSpinBox
from src.ui.dialogs.layer_settings.base_tab import BaseLayerSettingsTab
from src.ui.modern_icons import make_studio_icon


class ParticlesTab(BaseLayerSettingsTab):
    """Particles tab: Emitter properties for ParticleLayer."""

    def __init__(self, layer: ParticleLayer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        pf = QFormLayout(self)
        self.pt_on = QCheckBox("On at start")
        self.pt_on.setChecked(bool(layer.particles_on))
        self.pt_even = QCheckBox("Evenly spaced")
        self.pt_even.setChecked(bool(layer.evenly_spaced))
        self.pt_orient = QCheckBox("Orient particles")
        self.pt_orient.setChecked(bool(layer.orient_particles))
        self.pt_static = QCheckBox("Static / No animation (Freeze Frame 0)")
        self.pt_static.setChecked(bool(getattr(layer, "static_mode", False)))
        self.pt_tile = QCheckBox("Modular / Tileable unit (Auto-fit width)")
        self.pt_tile.setChecked(bool(getattr(layer, "tile_mode", False)))
        self.pt_depth_sort = QCheckBox("Depth sort (Far-to-Near Z-order)")
        self.pt_depth_sort.setChecked(bool(getattr(layer, "depth_sort", True)))
        self.pt_rand_phase = QCheckBox("Randomize anim timing (De-sync)")
        self.pt_rand_phase.setChecked(bool(getattr(layer, "randomize_phase", False)))
        self.pt_count = QSpinBox(); self.pt_count.setRange(1, 10000); self.pt_count.setValue(int(layer.particle_count))
        self.pt_life = QDoubleSpinBox(); self.pt_life.setRange(0.0, 100000.0); self.pt_life.setValue(float(layer.lifetime))
        self.pt_vel = QDoubleSpinBox(); self.pt_vel.setRange(0.0, 5000.0); self.pt_vel.setValue(float(layer.velocity))
        self.pt_vspread = QDoubleSpinBox(); self.pt_vspread.setRange(0.0, 500.0); self.pt_vspread.setValue(float(layer.velocity_spread))
        self.pt_damp = QDoubleSpinBox(); self.pt_damp.setRange(0.0, 10.0); self.pt_damp.setValue(float(layer.damping))
        self.pt_dir = QDoubleSpinBox(); self.pt_dir.setRange(-360.0, 360.0); self.pt_dir.setValue(float(layer.direction))
        self.pt_spread = QDoubleSpinBox(); self.pt_spread.setRange(0.0, 360.0); self.pt_spread.setValue(float(layer.spread))
        self.pt_ew = QDoubleSpinBox(); self.pt_ew.setRange(0.0, 100000.0); self.pt_ew.setValue(float(layer.emitter_width))
        self.pt_margin = QDoubleSpinBox(); self.pt_margin.setRange(-5000.0, 5000.0); self.pt_margin.setSingleStep(2.0); self.pt_margin.setValue(float(getattr(layer, "tile_margin", 0.0)))
        self.pt_margin_slider = QSlider(Qt.Orientation.Horizontal)
        self.pt_margin_slider.setRange(-500, 500)
        self.pt_margin_slider.setValue(max(-500, min(500, int(round(self.pt_margin.value())))))
        self.pt_margin_trim_btn = QPushButton("Auto-Trim PNG")
        self.pt_margin_trim_btn.setIcon(make_studio_icon("scissors", size=13))
        self.pt_margin_trim_btn.setIconSize(QSize(13, 13))
        self.pt_margin_trim_btn.setToolTip("Automatically trim transparent PNG side margins so modular tiles join edge-to-edge")

        def _on_slider(val: int) -> None:
            if int(round(self.pt_margin.value())) != val:
                self.pt_margin.setValue(float(val))

        def _on_spin(val: float) -> None:
            clamped = max(-500, min(500, int(round(val))))
            if self.pt_margin_slider.value() != clamped:
                self.pt_margin_slider.blockSignals(True)
                self.pt_margin_slider.setValue(clamped)
                self.pt_margin_slider.blockSignals(False)

        self.pt_margin_slider.valueChanged.connect(_on_slider)
        self.pt_margin.valueChanged.connect(_on_spin)
        self.pt_margin_trim_btn.clicked.connect(lambda: self._auto_trim_png_margin(layer))

        margin_row = QHBoxLayout()
        margin_row.setContentsMargins(0, 0, 0, 0)
        margin_row.setSpacing(6)
        margin_row.addWidget(self.pt_margin_slider, 1)
        margin_row.addWidget(self.pt_margin)
        margin_row.addWidget(self.pt_margin_trim_btn)
        self.pt_eh = QDoubleSpinBox(); self.pt_eh.setRange(0.0, 100000.0); self.pt_eh.setValue(float(layer.emitter_height))
        self.pt_ed = QDoubleSpinBox(); self.pt_ed.setRange(0.0, 1000.0); self.pt_ed.setSingleStep(0.05); self.pt_ed.setValue(float(getattr(layer, "emitter_depth", 0.25)))
        self.pt_z_spread = QDoubleSpinBox(); self.pt_z_spread.setRange(0.0, 10000.0); self.pt_z_spread.setSingleStep(20.0); self.pt_z_spread.setValue(float(getattr(layer, "z_spread", 0.0)))
        self.pt_z_slider = QSlider(Qt.Orientation.Horizontal)
        self.pt_z_slider.setRange(0, 2000)
        self.pt_z_slider.setValue(max(0, min(2000, int(round(self.pt_z_spread.value())))))
        self.pt_z_slider.valueChanged.connect(lambda v: self.pt_z_spread.setValue(float(v)) if int(round(self.pt_z_spread.value())) != v else None)
        def _on_z_spin(val: float) -> None:
            cl = max(0, min(2000, int(round(val))))
            if self.pt_z_slider.value() != cl:
                self.pt_z_slider.blockSignals(True)
                self.pt_z_slider.setValue(cl)
                self.pt_z_slider.blockSignals(False)
        self.pt_z_spread.valueChanged.connect(_on_z_spin)
        z_row = QHBoxLayout()
        z_row.setContentsMargins(0, 0, 0, 0)
        z_row.setSpacing(6)
        z_row.addWidget(self.pt_z_slider, 1)
        z_row.addWidget(self.pt_z_spread)
        pf.addRow(self.pt_on)
        pf.addRow(self.pt_even)
        pf.addRow(self.pt_orient)
        pf.addRow(self.pt_static)
        pf.addRow(self.pt_tile)
        pf.addRow(self.pt_depth_sort)
        pf.addRow(self.pt_rand_phase)
        pf.addRow("Tile margin / padding (px):", margin_row)
        pf.addRow("Particle count:", self.pt_count)
        pf.addRow("Lifetime (frames):", self.pt_life)
        pf.addRow("Source width:", self.pt_ew)
        pf.addRow("Source height:", self.pt_eh)
        pf.addRow("Source depth:", self.pt_ed)
        pf.addRow("2.5D Z-Spacing (px):", z_row)
        pf.addRow("Velocity:", self.pt_vel)
        pf.addRow("Velocity spread:", self.pt_vspread)
        pf.addRow("Damping:", self.pt_damp)
        pf.addRow("Direction (°):", self.pt_dir)
        pf.addRow("Spread (°):", self.pt_spread)

    def apply_to_layer(self, layer: Layer) -> None:
        if not isinstance(layer, ParticleLayer):
            return
        layer.particles_on = self.pt_on.isChecked()
        layer.evenly_spaced = self.pt_even.isChecked()
        layer.orient_particles = self.pt_orient.isChecked()
        layer.static_mode = self.pt_static.isChecked()
        layer.tile_mode = self.pt_tile.isChecked()
        layer.depth_sort = self.pt_depth_sort.isChecked()
        layer.randomize_phase = self.pt_rand_phase.isChecked()
        layer.tile_margin = self.pt_margin.value()
        layer.particle_count = self.pt_count.value()
        layer.lifetime = self.pt_life.value()
        layer.emitter_width = self.pt_ew.value()
        layer.emitter_height = self.pt_eh.value()
        layer.emitter_depth = self.pt_ed.value()
        layer.z_spread = self.pt_z_spread.value()
        layer.velocity = self.pt_vel.value()
        layer.velocity_spread = self.pt_vspread.value()
        layer.damping = self.pt_damp.value()
        layer.direction = self.pt_dir.value()
        layer.spread = self.pt_spread.value()

    def _auto_trim_png_margin(self, layer: ParticleLayer) -> None:
        import numpy as np
        from PySide6.QtGui import QImage
        from src.engine.rendering.media_cache import _get_cached_image

        vis_imgs = [ch for ch in (getattr(layer, "children", None) or []) if ch.visible and isinstance(ch, ImageLayer) and getattr(ch, "image_path", "")]
        if not vis_imgs:
            return
        ch = vis_imgs[0]
        qimg = _get_cached_image(ch.image_path)
        if qimg is None or qimg.isNull():
            return
        rgba = qimg.convertToFormat(QImage.Format.Format_RGBA8888)
        w, h = rgba.width(), rgba.height()
        if w <= 0 or h <= 0:
            return
        arr = np.frombuffer(rgba.constBits(), dtype=np.uint8).reshape((h, rgba.bytesPerLine() // 4, 4))[:, :w, 3]
        col_has_alpha = np.any(arr > 8, axis=0)
        xs = np.flatnonzero(col_has_alpha)
        if len(xs) == 0:
            return
        trim_px = float(w - (int(xs[-1]) - int(xs[0]) + 1))
        img_scale = (float(ch.width) / float(w)) if ch.width > 0 else 1.0
        tf = evaluate_layer_transform(ch, 0.0)
        self.pt_tile.setChecked(True)
        self.pt_static.setChecked(True)
        self.pt_margin.setValue(-round(trim_px * img_scale * abs(float(tf.scale_x)), 1))
