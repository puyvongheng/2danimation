"""Main LayerSettingsDialog orchestrating modular OOP tab widgets."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QTabWidget, QVBoxLayout, QWidget,
)

from src.core.interpolation.evaluator import evaluate_layer_transform
from src.core.model.layers import (
    AudioVisualizerLayer, BoneLayer, FilterLayer, GroupLayer, ImageLayer, Layer, LightLayer, ParticleLayer, SwitchLayer, VectorLayer,
)
from src.state.studio_state import StudioState
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox, MathSpinBox as QSpinBox
from src.ui.dialogs.layer_settings.audio_tab import AudioTab
from src.ui.dialogs.layer_settings.base_tab import BaseLayerSettingsTab
from src.ui.dialogs.layer_settings.bones_tab import BonesTab
from src.ui.dialogs.layer_settings.depth_sort_tab import DepthSortTab
from src.ui.dialogs.layer_settings.effects_tab import EffectsStyleTab
from src.ui.dialogs.layer_settings.general_tab import GeneralTab
from src.ui.dialogs.layer_settings.image_tab import ImageTab
from src.ui.dialogs.layer_settings.masking_tab import MaskingTab
from src.ui.dialogs.layer_settings.motion_blur_tab import MotionBlurTab
from src.ui.dialogs.layer_settings.options_3d_tab import Options3DTab
from src.ui.dialogs.layer_settings.particles_tab import ParticlesTab
from src.ui.dialogs.layer_settings.shadows_tab import ShadowsTab
from src.ui.dialogs.layer_settings.vectors_tab import VectorsTab
from src.ui.dialogs.layer_settings.widgets import build_layer_settings_qss, make_layer_fx_icon
from src.ui.icons import make_action_icon, make_layer_type_icon


class LayerSettingsDialog(QDialog):
    """Comprehensive Layer Settings & Photoshop/Moho Layer Style FX dialog with live canvas preview."""

    def apply_theme_styles(self) -> None:
        self.setStyleSheet(build_layer_settings_qss())
        if hasattr(self, "_effects_tab") and hasattr(self._effects_tab, "apply_theme_styles"):
            self._effects_tab.apply_theme_styles()

    def __init__(
        self,
        state: StudioState,
        layer: Layer,
        parent: QWidget | None = None,
        *,
        initial_tab: str | None = None,
    ) -> None:
        super().__init__(parent)
        self._state = state
        self._layer = layer
        self._syncing_fx = False
        self._snapshot = self._capture_snapshot()
        self._tabs_list: list[BaseLayerSettingsTab] = []
        self.setWindowTitle(f"Layer Settings — {layer.name}")
        self.apply_theme_styles()
        self.setMinimumSize(460, 480)
        self.resize(620, 700)

        root = QVBoxLayout(self)

        # Persistent Header across all tabs
        hdr_row = QHBoxLayout()
        hdr_row.addWidget(QLabel("Name:"))
        self._name_edit = QLineEdit(layer.name)
        hdr_row.addWidget(self._name_edit, stretch=1)
        self._vis_chk = QCheckBox("Visible")
        self._vis_chk.setChecked(layer.visible)
        hdr_row.addWidget(self._vis_chk)
        hdr_row.addWidget(QLabel("Opacity:"))
        self._opacity_spin = QSpinBox()
        self._opacity_spin.setRange(0, 200)
        self._opacity_spin.setSuffix("%")
        cur_op = evaluate_layer_transform(layer, state.current_frame).opacity
        self._opacity_spin.setValue(int(round(cur_op * 100)))
        hdr_row.addWidget(self._opacity_spin)
        hdr_row.addWidget(QLabel("Blend:"))
        self._blend_cb = QComboBox()
        self._blend_cb.addItems(["Normal", "Multiply", "Screen", "Overlay", "Darken", "Lighten", "Add"])
        cur_bm = str(getattr(layer, "blend_mode", "normal")).title()
        idx_bm = self._blend_cb.findText(cur_bm)
        if idx_bm >= 0:
            self._blend_cb.setCurrentIndex(idx_bm)
        hdr_row.addWidget(self._blend_cb)
        root.addLayout(hdr_row)

        tabs = QTabWidget()
        self._tabs = tabs
        tabs.setUsesScrollButtons(True)
        live_cb = lambda: self._apply(live=True)

        self._effects_tab = EffectsStyleTab(layer, live_cb, self._apply_preset, self)
        self._general_tab = GeneralTab(layer, self, on_live_change=live_cb)
        self._shadows_tab = ShadowsTab(layer, live_cb, self)
        self._motion_tab = MotionBlurTab(layer, self)
        self._vectors_tab = VectorsTab(state, layer, self)
        self._options_3d_tab = Options3DTab(layer, self)
        self._masking_tab = MaskingTab(state, layer, self)

        self._tabs_list.extend([
            self._effects_tab,
            self._general_tab,
            self._shadows_tab,
            self._motion_tab,
            self._vectors_tab,
            self._options_3d_tab,
            self._masking_tab,
        ])

        is_vec = isinstance(layer, VectorLayer)
        is_filter_or_light = isinstance(layer, (FilterLayer, LightLayer))
        if not is_filter_or_light:
            tabs.addTab(self._effects_tab, make_layer_fx_icon("tab_fx", 16), "Effects & Style")
        else:
            self._effects_tab.hide()
        tabs.addTab(self._general_tab, make_layer_fx_icon("tab_general", 16), "General")
        if not is_filter_or_light:
            tabs.addTab(self._shadows_tab, make_layer_fx_icon("tab_shadows", 16), "Shadows")
            tabs.addTab(self._motion_tab, make_layer_fx_icon("tab_motion", 16), "Motion Blur")
        else:
            self._shadows_tab.hide()
            self._motion_tab.hide()
        if is_vec:
            tabs.addTab(self._vectors_tab, make_layer_fx_icon("tab_vectors", 16), "Vectors")
            tabs.addTab(self._options_3d_tab, make_layer_fx_icon("tab_3d", 16), "3D Options")
        else:
            self._vectors_tab.hide()
            self._options_3d_tab.hide()
        if not isinstance(layer, LightLayer):
            tabs.addTab(self._masking_tab, make_layer_fx_icon("tab_masking", 16), "Masking")
        else:
            self._masking_tab.hide()

        if isinstance(layer, (BoneLayer, GroupLayer, SwitchLayer)):
            self._depth_sort_tab = DepthSortTab(layer, self)
            self._tabs_list.append(self._depth_sort_tab)
            tabs.addTab(self._depth_sort_tab, make_action_icon("up"), "Depth Sort")

        if isinstance(layer, BoneLayer):
            self._bones_tab = BonesTab(layer, live_cb, self)
            self._tabs_list.append(self._bones_tab)
            tabs.addTab(self._bones_tab, make_action_icon("layer_bone"), "Bones")

        if isinstance(layer, ParticleLayer):
            self._particles_tab = ParticlesTab(layer, self)
            self._tabs_list.append(self._particles_tab)
            tabs.addTab(self._particles_tab, make_layer_type_icon("particle", expanded=True), "Particles")
            tabs.setCurrentWidget(self._particles_tab)

        if isinstance(layer, ImageLayer):
            self._image_tab = ImageTab(state, layer, self)
            self._tabs_list.append(self._image_tab)
            tabs.addTab(self._image_tab, make_layer_type_icon("image", expanded=True), "Image")
            tabs.setCurrentWidget(self._image_tab)

        if isinstance(layer, AudioVisualizerLayer) or getattr(layer, "audio_path", ""):
            self._audio_tab = AudioTab(state, layer, self)
            self._tabs_list.append(self._audio_tab)
            tabs.addTab(self._audio_tab, make_action_icon("auto_lip_sync"), "Audio")
            tabs.setCurrentWidget(self._audio_tab)

        if initial_tab == "effects" and not is_filter_or_light:
            tabs.setCurrentWidget(self._effects_tab)

        root.addWidget(tabs, 1)

        btns = QHBoxLayout()
        btns.addStretch()
        ok_b = QPushButton("OK")
        ok_b.clicked.connect(self._commit_and_accept)
        app_b = QPushButton("Apply")
        app_b.clicked.connect(self._commit_undoable)
        can_b = QPushButton("Cancel")
        can_b.clicked.connect(self.reject)
        btns.addWidget(ok_b)
        btns.addWidget(app_b)
        btns.addWidget(can_b)
        root.addLayout(btns)

        # Live runtime preview on the canvas whenever any setting changes
        for w in self.findChildren(QDoubleSpinBox):
            w.valueChanged.connect(lambda *_a: self._apply(live=True))
        for w in self.findChildren(QSpinBox):
            w.valueChanged.connect(lambda *_a: self._apply(live=True))
        for w in self.findChildren(QCheckBox):
            w.toggled.connect(lambda *_a: self._apply(live=True))
        for w in self.findChildren(QComboBox):
            w.currentIndexChanged.connect(lambda *_a: self._apply(live=True))
        self._masking_tab.mask_radio_group.buttonClicked.connect(lambda *_a: self._apply(live=True))

    def _capture_snapshot(self) -> dict:
        l = self._layer
        keys = (
            "name", "visible", "layer_blur", "blend_mode", "face_camera", "face_camera_mode", "auto_scale_z",
            "drop_shadow", "shadow_offset", "shadow_blur", "shadow_color", "shadow_direction", "shadow_opacity",
            "perspective_shadow", "perspective_shadow_blur", "perspective_shadow_scale", "perspective_shadow_shear",
            "contact_shadow_enabled", "contact_shadow_blur", "contact_shadow_opacity",
            "contact_shadow_scale_x", "contact_shadow_scale_y", "contact_shadow_offset_x",
            "contact_shadow_offset_y", "contact_shadow_color",
            "shading_enabled", "shading_offset", "shading_blur", "shading_color", "shading_direction", "shading_inverted", "shading_contraction",
            "outline_enabled", "outline_width", "outline_color", "outline_opacity",
            "fill_overlay_enabled", "fill_overlay_color", "fill_overlay_opacity", "fill_overlay_mode",
            "gradient_overlay_enabled", "gradient_overlay_start", "gradient_overlay_end", "gradient_overlay_angle", "gradient_overlay_opacity",
            "outer_glow_enabled", "outer_glow_color", "outer_glow_radius", "outer_glow_intensity",
            "rim_light_enabled", "rim_light_color", "rim_light_angle", "rim_light_width", "rim_light_blur", "rim_light_intensity",
            "inner_glow_enabled", "inner_glow_color", "inner_glow_radius", "inner_glow_intensity",
            "motion_blur", "wavy_noise", "noisy_fills", "noise_animated", "noise_extra_sketchy",
            "noise_offset", "noise_scale", "noise_interval", "noise_line_count", "mesh_layer_id", "mask_mode",
            "clip_children", "matte_layer_id", "matte_mode",
            "sort_layers_by_depth", "sort_by_true_distance", "animated_layer_order",
            "binding_mode", "allow_nested_control",
            "warp_using_bones", "nearest_neighbor", "higher_quality_rendering", "unwrapped",
            "image_path", "width", "height",
            "premultiplied_alpha", "toon_effect", "toon_edge_level", "toon_gray_level",
            "toon_black_level", "toon_saturation", "toon_lightness", "toon_quantization",
            "curver_layer_id", "flip_h", "flip_v", "auto_shading_threshold", "comp_noise", "pixelation",
            "art_style", "art_style_strength", "art_style_scale", "art_style_animate", "art_style_interval", "art_noise_color",
            "particles_on", "evenly_spaced", "orient_particles", "static_mode", "tile_mode", "tile_margin", "depth_sort", "randomize_phase",
            "particle_count", "lifetime", "emitter_width", "emitter_height", "emitter_depth", "z_spread",
            "velocity", "velocity_spread", "damping", "direction", "spread",
        )
        snap = {k: getattr(l, k, None) for k in keys}
        if "gravity_strength" in l.tracks:
            snap["gravity_strength"] = l.tracks["gravity_strength"].default_value
        if "gravity_direction" in l.tracks:
            snap["gravity_direction"] = l.tracks["gravity_direction"].default_value
        import copy
        snap["tags"] = list(getattr(l, "tags", []))
        snap["vector_3d_mode"] = str(getattr(l, "vector_3d_mode", "none")) if isinstance(l, VectorLayer) else "none"
        snap["opacity"] = evaluate_layer_transform(l, self._state.current_frame).opacity
        snap["opacity_track"] = copy.deepcopy(l.tracks.get("opacity"))
        return snap

    def _restore_snapshot(self) -> None:
        import copy
        l = self._layer
        for k, v in self._snapshot.items():
            if k in ("opacity", "opacity_track", "vector_3d_mode"):
                continue
            if k == "tags":
                l.tags = list(v)
            elif hasattr(l, k):
                setattr(l, k, v)
        if isinstance(l, VectorLayer):
            l.vector_3d_mode = self._snapshot["vector_3d_mode"]
        if "gravity_strength" in self._snapshot and "gravity_strength" in l.tracks:
            l.tracks["gravity_strength"].default_value = float(self._snapshot["gravity_strength"])
        if "gravity_direction" in self._snapshot and "gravity_direction" in l.tracks:
            l.tracks["gravity_direction"].default_value = float(self._snapshot["gravity_direction"])
        orig_op_tr = self._snapshot.get("opacity_track")
        if orig_op_tr is None:
            l.tracks.pop("opacity", None)
        else:
            l.tracks["opacity"] = copy.deepcopy(orig_op_tr)

    def _apply_preset(self, preset: str) -> None:
        self._syncing_fx = True
        try:
            self._effects_tab.apply_preset(preset, shadows_tab=self._shadows_tab)
        finally:
            self._syncing_fx = False
        self._apply(live=True)

    def _commit_undoable(self) -> None:
        self._restore_snapshot()
        own_tx = self._state.begin_undo_transaction("Layer Settings")
        self._apply(live=False)
        if own_tx:
            self._state.commit_undo_transaction("Layer Settings")
        self._snapshot = self._capture_snapshot()

    def _commit_and_accept(self) -> None:
        self._commit_undoable()
        self.accept()

    def reject(self) -> None:
        self._restore_snapshot()
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()
        super().reject()

    def _apply(self, live: bool = False) -> None:
        if self._syncing_fx:
            return
        l = self._layer
        cur_tab = self._tabs.currentWidget() if hasattr(self, "_tabs") else None
        for tab in self._tabs_list:
            if tab is not cur_tab:
                tab.apply_to_layer(l)
        if cur_tab in self._tabs_list:
            cur_tab.apply_to_layer(l)
        # Apply persistent header fields AFTER tab widgets so stale GeneralTab controls never clobber header edits
        l.name = self._name_edit.text().strip() or l.name
        l.visible = self._vis_chk.isChecked()
        new_op = max(0.0, min(2.0, self._opacity_spin.value() / 100.0))
        old_op = self._snapshot.get("opacity") if hasattr(self, "_snapshot") else None
        if old_op is None or abs(new_op - float(old_op)) > 1e-4 or self._state.current_frame == 0:
            self._state.set_layer_property_keyframe(l, "opacity", new_op)
        l.blend_mode = self._blend_cb.currentText().lower()
        self._syncing_fx = True
        try:
            if cur_tab is self._general_tab:
                self._effects_tab.sync_from_layer(l)
            elif cur_tab is self._effects_tab:
                self._general_tab.sync_from_layer(l)
        finally:
            self._syncing_fx = False
        if not live and self._state.current_frame > 0:
            _anim_keys = (
                "visible", "layer_blur", "blend_mode", "flip_h", "flip_v",
                "auto_shading_threshold", "comp_noise", "pixelation",
                "art_style", "art_style_strength", "art_style_scale", "art_style_animate", "art_style_interval", "art_noise_color",
                "drop_shadow", "shadow_offset", "shadow_blur", "shadow_color", "shadow_direction", "shadow_opacity",
                "shading_enabled", "shading_offset", "shading_blur", "shading_color", "shading_direction", "shading_contraction",
                "outline_enabled", "outline_width", "outline_color", "outline_opacity",
                "fill_overlay_enabled", "fill_overlay_color", "fill_overlay_opacity", "fill_overlay_mode",
                "gradient_overlay_enabled", "gradient_overlay_start", "gradient_overlay_end", "gradient_overlay_angle", "gradient_overlay_opacity",
                "outer_glow_enabled", "outer_glow_color", "outer_glow_radius", "outer_glow_intensity",
                "rim_light_enabled", "rim_light_color", "rim_light_angle", "rim_light_width", "rim_light_blur", "rim_light_intensity",
                "inner_glow_enabled", "inner_glow_color", "inner_glow_radius", "inner_glow_intensity",
                "toon_effect", "toon_edge_level", "toon_gray_level", "toon_black_level", "toon_saturation", "toon_lightness", "toon_quantization",
            )
            for ak in _anim_keys:
                if hasattr(l, ak) and ak in self._snapshot:
                    old_v = self._snapshot[ak]
                    new_v = getattr(l, ak)
                    if old_v is not None:
                        same = (
                            old_v.lower() == new_v.lower()
                            if (isinstance(old_v, str) and isinstance(new_v, str) and old_v.startswith("#") and new_v.startswith("#"))
                            else (new_v == old_v)
                        )
                        if not same:
                            setattr(l, ak, old_v)
                            self._state.set_layer_property_keyframe(l, ak, new_v)

        if not live:
            self._state.document_changed.emit()
        self._state.scene_dirty.emit()
