"""Effects & Style tab for Layer Settings dialog."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
    QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from src.core.model.layers import Layer
from src.engine.rendering.artistic_fx import ART_STYLE_CATALOG
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox, MathSpinBox as QSpinBox
from src.ui.dialogs.layer_settings.base_tab import BaseLayerSettingsTab
from src.ui.dialogs.layer_settings.widgets import (
    apply_colorize_fields,
    apply_outline_fields,
    get_swatch_hex,
    make_layer_fx_icon,
    make_swatch_button,
    sync_outline_colorize_widgets,
)


class EffectsStyleTab(BaseLayerSettingsTab):
    """Effects & Style tab: Quick presets, Fill/Gradient overlay, Outline, Glow, Rim Light, Shadow & Blur."""

    def __init__(
        self,
        layer: Layer,
        on_live_change: Callable[[], None],
        on_preset: Callable[[str], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        # Compactly fit all preset rows inside the default dialog width with no horizontal scroll
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        body = QWidget()
        fx_l = QVBoxLayout(body)
        fx_l.setSpacing(8)

        preset_gb = QGroupBox("Quick Layer Presets (1-Click Style)")
        preset_row = QHBoxLayout(preset_gb)
        preset_row.setSpacing(6)
        preset_specs = [
            ("sticker", "Sticker Border — White outer outline", lambda: on_preset("sticker")),
            ("neon", "Neon Glow — Cyan outer glow", lambda: on_preset("neon")),
            ("rim", "Rim Light — Directional edge light", lambda: on_preset("rim")),
            ("shadow", "Soft Shadow — Drop shadow", lambda: on_preset("shadow")),
            ("gradient", "Gradient — Cyan to Purple overlay", lambda: on_preset("gradient")),
            ("fill", "Color Fill — Solid color tint", lambda: on_preset("fill")),
            ("reset", "Reset FX — Clear all layer effects", lambda: on_preset("reset")),
        ]
        from src.ui.theme import is_light_mode
        btn_style = (
            "QPushButton { background: #F1F5F9; border: 1px solid #CBD5E1; border-radius: 0px; padding: 3px; }"
            "QPushButton:hover { background: #E2E8F0; border-color: #0284C7; }"
            "QPushButton:pressed { background: #DBEAFE; border-color: #0369A1; }"
            if is_light_mode() else
            "QPushButton { background: #1E2430; border: 1px solid #3B4252; border-radius: 0px; padding: 3px; }"
            "QPushButton:hover { background: #2B3548; border-color: #38BDF8; }"
            "QPushButton:pressed { background: #172030; border-color: #7DD3FC; }"
        )
        self._preset_btns: list[QPushButton] = []
        for pkind, ptip, pfn in preset_specs:
            pb = QPushButton()
            pb.setFixedSize(56, 38)
            pb.setIcon(make_layer_fx_icon(pkind, 26))
            pb.setIconSize(QSize(26, 26))
            pb.setToolTip(ptip)
            pb.setStyleSheet(btn_style)
            pb.setCursor(Qt.CursorShape.PointingHandCursor)
            pb.clicked.connect(pfn)
            self._preset_btns.append(pb)
            preset_row.addWidget(pb)
        preset_row.addStretch()
        fx_l.addWidget(preset_gb)

        # Artistic Texture & Drawing Style Presets (stackable — keeps outline/shadow/glow!)
        art_preset_gb = QGroupBox("Artistic Surface Styles (1-Click)")
        art_grid = QGridLayout(art_preset_gb)
        art_grid.setHorizontalSpacing(5)
        art_grid.setVerticalSpacing(5)
        art_preset_specs = [
            ("fx_paper", "Paper", "ក្រដាសគ្រើម (Rough Paper)", "art_rough_paper"),
            ("fx_canvas", "Canvas", "ក្រណាត់គំនូរ (Canvas Weave)", "art_canvas"),
            ("fx_sketch", "Sketch", "គំនូរខ្មៅដៃ (Pencil Sketch)", "art_sketch"),
            ("fx_hatch", "Hatch", "គំនូរប៊ិចកាត់ (Crosshatch)", "art_crosshatch"),
            ("fx_watercolor", "Water", "ពណ៌ទឹក (Watercolor Wash)", "art_watercolor"),
            ("fx_oil", "Oil", "គំនូរប្រេង (Oil Impasto)", "art_oil_paint"),
            ("fx_halftone", "Dots", "កូមិកចំណុច (Comic Halftone)", "art_halftone"),
            ("fx_charcoal", "Chalk", "ធ្យូង / ដីស (Charcoal)", "art_charcoal"),
            ("fx_vintage", "Film", "ហ្វីលចាស់ (Vintage Film)", "art_vintage"),
            ("fx_posterize", "Pop", "ប៉ូស្ទ័រ / ស៊ែល (Posterize)", "art_posterize"),
            ("fx_stipple", "Ink", "ចំណុចទឹកថ្នាំ (Stipple Ink)", "art_stipple"),
            ("fx_woodcut", "Wood", "ចម្លាក់ឈើ (Woodcut)", "art_woodcut"),
            ("fx_pixel", "Pixel", "ភីកសែល (Pixel Retro)", "art_pixelate"),
            ("reset", "None", "ដកស្តាយផ្ទៃចេញ (None)", "art_none"),
        ]
        art_btn_style = btn_style.replace("padding: 3px;", "padding: 2px 4px; font-size: 10px;")
        self._art_preset_btns: list[QPushButton] = []
        for idx, (ikind, short_lbl, tip_km, pid) in enumerate(art_preset_specs):
            ab = QPushButton(short_lbl)
            ab.setIcon(make_layer_fx_icon(ikind, 18))
            ab.setIconSize(QSize(18, 18))
            ab.setFixedHeight(26)
            ab.setMinimumWidth(0)
            ab.setToolTip(tip_km)
            ab.setStyleSheet(art_btn_style)
            ab.setCursor(Qt.CursorShape.PointingHandCursor)
            ab.clicked.connect(lambda _=False, p_id=pid: on_preset(p_id))
            self._art_preset_btns.append(ab)
            art_grid.addWidget(ab, idx // 5, idx % 5)
        fx_l.addWidget(art_preset_gb)

        # Noise / Grain & Artistic Surface Style Controls
        art_gb = QGroupBox("Noise / Grain & Surface Texture")
        art_f = QFormLayout(art_gb)
        self.art_style_cb = QComboBox()
        self.art_style_cb.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.art_style_cb.setMinimumContentsLength(16)
        self.art_style_cb.setMinimumWidth(140)
        for sid, lbl_en, lbl_km, _ds, _dsc in ART_STYLE_CATALOG:
            self.art_style_cb.addItem(f"{lbl_en} ({lbl_km})" if sid != "none" else "None (គ្មាន)", sid)
        cur_art = str(getattr(layer, "art_style", "none") or "none").lower().strip()
        a_idx = self.art_style_cb.findData(cur_art)
        self.art_style_cb.setCurrentIndex(a_idx if a_idx >= 0 else 0)

        self.art_str_sp = QSpinBox()
        self.art_str_sp.setRange(0, 100)
        self.art_str_sp.setSuffix("%")
        self.art_str_sp.setValue(int(round(float(getattr(layer, "art_style_strength", 0.72)) * 100)))

        self.art_scale_sp = QDoubleSpinBox()
        self.art_scale_sp.setRange(0.40, 3.00)
        self.art_scale_sp.setSingleStep(0.1)
        self.art_scale_sp.setSuffix("×")
        self.art_scale_sp.setValue(float(getattr(layer, "art_style_scale", 1.0)))

        self.noise_sp = QSpinBox()
        self.noise_sp.setRange(0, 255)
        self.noise_sp.setValue(int(getattr(layer, "comp_noise", 0)))
        self.noise_sp.setToolTip("បន្ថែម Noise / Film Grain លើតួអង្គ (0–255)")

        self.noise_col_chk = QCheckBox("Color Noise")
        self.noise_col_chk.setChecked(bool(getattr(layer, "art_noise_color", False)))
        self.noise_col_chk.setToolTip("ប្តូរពី Noise ស-ខ្មៅ ទៅ RGB Color Noise")

        self.pix_sp = QSpinBox()
        self.pix_sp.setRange(0, 64)
        self.pix_sp.setSuffix(" px")
        self.pix_sp.setValue(int(getattr(layer, "pixelation", 0)))

        self.art_anim_chk = QCheckBox("Animate (Boil)")
        self.art_anim_chk.setChecked(bool(getattr(layer, "art_style_animate", False)))
        self.art_anim_chk.setToolTip("ធ្វើឱ្យសាច់ក្រដាស/គំនូរញ័រដូចគំនូរជីវចលគូសដៃ (Hand-drawn Boil)")

        self.art_int_sp = QSpinBox()
        self.art_int_sp.setRange(1, 6)
        self.art_int_sp.setSuffix(" fr")
        self.art_int_sp.setValue(max(1, int(getattr(layer, "art_style_interval", 2))))

        ar1 = QHBoxLayout()
        ar1.addWidget(QLabel("Style:"))
        ar1.addWidget(self.art_style_cb, 1)
        ar2 = QHBoxLayout()
        ar2.addWidget(QLabel("Strength:"))
        ar2.addWidget(self.art_str_sp)
        ar2.addWidget(QLabel("Scale:"))
        ar2.addWidget(self.art_scale_sp)
        ar2.addWidget(QLabel("Noise:"))
        ar2.addWidget(self.noise_sp)
        ar2.addStretch()
        ar3 = QHBoxLayout()
        ar3.addWidget(self.noise_col_chk)
        ar3.addWidget(QLabel("Pixel:"))
        ar3.addWidget(self.pix_sp)
        ar3.addWidget(self.art_anim_chk)
        ar3.addWidget(QLabel("Hold:"))
        ar3.addWidget(self.art_int_sp)
        ar3.addStretch()
        art_f.addRow(ar1)
        art_f.addRow(ar2)
        art_f.addRow(ar3)
        fx_l.addWidget(art_gb)

        # Fill / Color Overlay
        fill_gb = QGroupBox("Fill / Color Overlay (Tint Layer or Group)")
        fill_f = QFormLayout(fill_gb)
        self.fill_ov_on = QCheckBox("Enable Fill Overlay")
        self.fill_ov_on.setChecked(bool(getattr(layer, "fill_overlay_enabled", False)))
        self.fill_ov_col = make_swatch_button(str(getattr(layer, "fill_overlay_color", "#38BDF8")), self, on_live_change)
        self.fill_ov_op = QSpinBox()
        self.fill_ov_op.setRange(0, 100)
        self.fill_ov_op.setSuffix("%")
        self.fill_ov_op.setValue(int(round(float(getattr(layer, "fill_overlay_opacity", 0.70)) * 100)))
        self.fill_ov_mode = QComboBox()
        for mid, mlbl in [("normal", "Normal"), ("multiply", "Multiply"), ("screen", "Screen"), ("overlay", "Overlay"), ("add", "Add")]:
            self.fill_ov_mode.addItem(mlbl, mid)
        fm_idx = self.fill_ov_mode.findData(str(getattr(layer, "fill_overlay_mode", "normal")).lower())
        if fm_idx >= 0:
            self.fill_ov_mode.setCurrentIndex(fm_idx)
        fov_row = QHBoxLayout()
        fov_row.addWidget(QLabel("Color:")); fov_row.addWidget(self.fill_ov_col)
        fov_row.addWidget(QLabel("Opacity:")); fov_row.addWidget(self.fill_ov_op)
        fov_row.addWidget(QLabel("Mode:")); fov_row.addWidget(self.fill_ov_mode)
        fill_f.addRow(self.fill_ov_on)
        fill_f.addRow(fov_row)
        fx_l.addWidget(fill_gb)

        # Gradient Overlay
        grad_gb = QGroupBox("Gradient Overlay")
        grad_f = QFormLayout(grad_gb)
        self.grad_ov_on = QCheckBox("Enable Gradient Overlay")
        self.grad_ov_on.setChecked(bool(getattr(layer, "gradient_overlay_enabled", False)))
        self.grad_start_col = make_swatch_button(str(getattr(layer, "gradient_overlay_start", "#38BDF8")), self, on_live_change)
        self.grad_end_col = make_swatch_button(str(getattr(layer, "gradient_overlay_end", "#8B5CF6")), self, on_live_change)
        self.grad_ang = QSpinBox(); self.grad_ang.setRange(-360, 360); self.grad_ang.setSuffix("°")
        self.grad_ang.setValue(int(round(float(getattr(layer, "gradient_overlay_angle", 90.0)))))
        self.grad_op = QSpinBox(); self.grad_op.setRange(0, 100); self.grad_op.setSuffix("%")
        self.grad_op.setValue(int(round(float(getattr(layer, "gradient_overlay_opacity", 0.65)) * 100)))
        grad_row = QHBoxLayout()
        grad_row.addWidget(QLabel("Start:")); grad_row.addWidget(self.grad_start_col)
        grad_row.addWidget(QLabel("End:")); grad_row.addWidget(self.grad_end_col)
        grad_row.addWidget(QLabel("Angle:")); grad_row.addWidget(self.grad_ang)
        grad_row.addWidget(QLabel("Opacity:")); grad_row.addWidget(self.grad_op)
        grad_f.addRow(self.grad_ov_on)
        grad_f.addRow(grad_row)
        fx_l.addWidget(grad_gb)

        # Border / Outline
        out_gb = QGroupBox("Border / Outer Stroke (Sticker Outline)")
        out_f = QFormLayout(out_gb)
        self.out_on = QCheckBox("Enable Border / Outline")
        self.out_on.setChecked(bool(getattr(layer, "outline_enabled", False)))
        self.out_w = QDoubleSpinBox(); self.out_w.setRange(0.5, 80.0); self.out_w.setSuffix(" px")
        self.out_w.setValue(float(getattr(layer, "outline_width", 5.0)))
        self.out_col = make_swatch_button(str(getattr(layer, "outline_color", "#FFFFFF")), self, on_live_change)
        self.out_op = QSpinBox(); self.out_op.setRange(0, 100); self.out_op.setSuffix("%")
        self.out_op.setValue(int(round(float(getattr(layer, "outline_opacity", 1.0)) * 100)))
        out_row = QHBoxLayout()
        out_row.addWidget(QLabel("Color:")); out_row.addWidget(self.out_col)
        out_row.addWidget(QLabel("Width:")); out_row.addWidget(self.out_w)
        out_row.addWidget(QLabel("Opacity:")); out_row.addWidget(self.out_op)
        out_f.addRow(self.out_on)
        out_f.addRow(out_row)
        fx_l.addWidget(out_gb)

        # Outer Glow
        og_gb = QGroupBox("Outer Glow / Neon Light")
        og_f = QFormLayout(og_gb)
        self.oglow_on = QCheckBox("Enable Outer Glow")
        self.oglow_on.setChecked(bool(getattr(layer, "outer_glow_enabled", False)))
        self.oglow_col = make_swatch_button(str(getattr(layer, "outer_glow_color", "#38BDF8")), self, on_live_change)
        self.oglow_rad = QDoubleSpinBox(); self.oglow_rad.setRange(1.0, 120.0); self.oglow_rad.setSuffix(" px")
        self.oglow_rad.setValue(float(getattr(layer, "outer_glow_radius", 18.0)))
        self.oglow_int = QSpinBox(); self.oglow_int.setRange(0, 200); self.oglow_int.setSuffix("%")
        self.oglow_int.setValue(int(round(float(getattr(layer, "outer_glow_intensity", 0.85)) * 100)))
        og_row = QHBoxLayout()
        og_row.addWidget(QLabel("Color:")); og_row.addWidget(self.oglow_col)
        og_row.addWidget(QLabel("Radius:")); og_row.addWidget(self.oglow_rad)
        og_row.addWidget(QLabel("Intensity:")); og_row.addWidget(self.oglow_int)
        og_f.addRow(self.oglow_on)
        og_f.addRow(og_row)
        fx_l.addWidget(og_gb)

        # Rim Light
        rim_gb = QGroupBox("Rim Light / Directional Edge Light")
        rim_f = QFormLayout(rim_gb)
        self.rim_on = QCheckBox("Enable Rim Light")
        self.rim_on.setChecked(bool(getattr(layer, "rim_light_enabled", False)))
        self.rim_col = make_swatch_button(str(getattr(layer, "rim_light_color", "#FFF3B0")), self, on_live_change)
        self.rim_ang = QSpinBox(); self.rim_ang.setRange(-360, 360); self.rim_ang.setSuffix("°")
        self.rim_ang.setValue(int(round(float(getattr(layer, "rim_light_angle", 135.0)))))
        self.rim_w = QDoubleSpinBox(); self.rim_w.setRange(1.0, 100.0); self.rim_w.setSuffix(" px")
        self.rim_w.setValue(float(getattr(layer, "rim_light_width", 10.0)))
        self.rim_blur = QDoubleSpinBox(); self.rim_blur.setRange(0.0, 80.0); self.rim_blur.setSuffix(" px")
        self.rim_blur.setValue(float(getattr(layer, "rim_light_blur", 8.0)))
        self.rim_int = QSpinBox(); self.rim_int.setRange(0, 150); self.rim_int.setSuffix("%")
        self.rim_int.setValue(int(round(float(getattr(layer, "rim_light_intensity", 0.85)) * 100)))
        rim_row1 = QHBoxLayout()
        rim_row1.addWidget(QLabel("Color:")); rim_row1.addWidget(self.rim_col)
        rim_row1.addWidget(QLabel("Angle:")); rim_row1.addWidget(self.rim_ang)
        rim_row1.addWidget(QLabel("Width:")); rim_row1.addWidget(self.rim_w)
        rim_row2 = QHBoxLayout()
        rim_row2.addWidget(QLabel("Softness:")); rim_row2.addWidget(self.rim_blur)
        rim_row2.addWidget(QLabel("Intensity:")); rim_row2.addWidget(self.rim_int)
        rim_f.addRow(self.rim_on)
        rim_f.addRow(rim_row1)
        rim_f.addRow(rim_row2)
        fx_l.addWidget(rim_gb)

        # Inner Glow
        ig_gb = QGroupBox("Inner Glow")
        ig_f = QFormLayout(ig_gb)
        self.iglow_on = QCheckBox("Enable Inner Glow")
        self.iglow_on.setChecked(bool(getattr(layer, "inner_glow_enabled", False)))
        self.iglow_col = make_swatch_button(str(getattr(layer, "inner_glow_color", "#FFFFFF")), self, on_live_change)
        self.iglow_rad = QDoubleSpinBox(); self.iglow_rad.setRange(1.0, 100.0); self.iglow_rad.setSuffix(" px")
        self.iglow_rad.setValue(float(getattr(layer, "inner_glow_radius", 12.0)))
        self.iglow_int = QSpinBox(); self.iglow_int.setRange(0, 150); self.iglow_int.setSuffix("%")
        self.iglow_int.setValue(int(round(float(getattr(layer, "inner_glow_intensity", 0.65)) * 100)))
        ig_row = QHBoxLayout()
        ig_row.addWidget(QLabel("Color:")); ig_row.addWidget(self.iglow_col)
        ig_row.addWidget(QLabel("Radius:")); ig_row.addWidget(self.iglow_rad)
        ig_row.addWidget(QLabel("Intensity:")); ig_row.addWidget(self.iglow_int)
        ig_f.addRow(self.iglow_on)
        ig_f.addRow(ig_row)
        fx_l.addWidget(ig_gb)

        # Drop Shadow & Layer Blur
        qs_gb = QGroupBox("Drop Shadow & Layer Blur")
        qs_f = QFormLayout(qs_gb)
        self.shadow_on = QCheckBox("Shadow on")
        self.shadow_on.setChecked(bool(getattr(layer, "drop_shadow", False)))
        self.sh_col_btn = make_swatch_button(str(getattr(layer, "shadow_color", "#000000")), self, on_live_change)
        self.sh_off = QSpinBox(); self.sh_off.setRange(0, 500); self.sh_off.setValue(int(getattr(layer, "shadow_offset", 14))); self.sh_off.setSuffix(" px")
        self.sh_blur = QSpinBox(); self.sh_blur.setRange(0, 500); self.sh_blur.setValue(int(getattr(layer, "shadow_blur", 12))); self.sh_blur.setSuffix(" px")
        self.sh_op = QSpinBox(); self.sh_op.setRange(0, 100); self.sh_op.setValue(int(round(float(getattr(layer, "shadow_opacity", 0.45)) * 100))); self.sh_op.setSuffix("%")
        self.blur_spin = QDoubleSpinBox(); self.blur_spin.setRange(0.0, 200.0); self.blur_spin.setSuffix(" px")
        self.blur_spin.setValue(float(getattr(layer, "layer_blur", 0.0)))
        qs_row1 = QHBoxLayout()
        qs_row1.addWidget(self.shadow_on)
        qs_row1.addWidget(QLabel("Color:")); qs_row1.addWidget(self.sh_col_btn)
        qs_row1.addWidget(QLabel("Opacity:")); qs_row1.addWidget(self.sh_op)
        qs_row2 = QHBoxLayout()
        qs_row2.addWidget(QLabel("Offset:")); qs_row2.addWidget(self.sh_off)
        qs_row2.addWidget(QLabel("Shadow Blur:")); qs_row2.addWidget(self.sh_blur)
        qs_row2.addStretch()
        qs_row3 = QHBoxLayout()
        qs_row3.addWidget(QLabel("Layer Blur:")); qs_row3.addWidget(self.blur_spin)
        qs_row3.addStretch()
        qs_f.addRow(qs_row1)
        qs_f.addRow(qs_row2)
        qs_f.addRow(qs_row3)
        fx_l.addWidget(qs_gb)
        fx_l.addStretch()

        scroll.setWidget(body)
        outer.addWidget(scroll)

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        btn_style = (
            "QPushButton { background: #F1F5F9; border: 1px solid #CBD5E1; border-radius: 0px; padding: 3px; }"
            "QPushButton:hover { background: #E2E8F0; border-color: #0284C7; }"
            "QPushButton:pressed { background: #DBEAFE; border-color: #0369A1; }"
            if is_light_mode() else
            "QPushButton { background: #1E2430; border: 1px solid #3B4252; border-radius: 0px; padding: 3px; }"
            "QPushButton:hover { background: #2B3548; border-color: #38BDF8; }"
            "QPushButton:pressed { background: #172030; border-color: #7DD3FC; }"
        )
        for pb in getattr(self, "_preset_btns", ()):
            pb.setStyleSheet(btn_style)
        art_btn_style = btn_style.replace("padding: 3px;", "padding: 2px 4px; font-size: 10px;")
        for ab in getattr(self, "_art_preset_btns", ()):
            ab.setStyleSheet(art_btn_style)

    def apply_preset(self, preset: str, shadows_tab=None) -> None:
        if preset.startswith("art_"):
            target_id = preset[4:]
            idx_a = self.art_style_cb.findData(target_id)
            if idx_a >= 0:
                self.art_style_cb.setCurrentIndex(idx_a)
            defaults = {row[0]: (row[3], row[4]) for row in ART_STYLE_CATALOG}
            ds, dsc = defaults.get(target_id, (0.72, 1.0))
            if target_id == "none":
                self.noise_sp.setValue(0)
                self.pix_sp.setValue(0)
                self.art_anim_chk.setChecked(False)
            else:
                self.art_str_sp.setValue(int(round(ds * 100)))
                self.art_scale_sp.setValue(float(dsc))
                if target_id == "vintage":
                    self.noise_sp.setValue(max(self.noise_sp.value(), 18))
                elif target_id == "rough_paper":
                    self.noise_sp.setValue(max(self.noise_sp.value(), 10))
                elif target_id == "charcoal":
                    self.noise_sp.setValue(max(self.noise_sp.value(), 14))
            return

        for chk in (
            self.fill_ov_on, self.grad_ov_on, self.out_on,
            self.oglow_on, self.rim_on, self.iglow_on,
            self.shadow_on, self.art_anim_chk, self.noise_col_chk,
        ):
            chk.setChecked(False)
        if shadows_tab is not None:
            shadows_tab.shading_on.setChecked(False)
        self.blur_spin.setValue(0.0)
        self.art_style_cb.setCurrentIndex(0)
        self.noise_sp.setValue(0)
        self.pix_sp.setValue(0)

        if preset == "sticker":
            self.out_on.setChecked(True)
            self.out_w.setValue(8.0)
            self.out_col.set_swatch_color("#FFFFFF")  # type: ignore[attr-defined]
            self.out_op.setValue(100)
            self.shadow_on.setChecked(True)
            self.sh_col_btn.set_swatch_color("#0F172A")  # type: ignore[attr-defined]
            self.sh_off.setValue(10)
            self.sh_blur.setValue(10)
            self.sh_op.setValue(45)
        elif preset == "neon":
            self.oglow_on.setChecked(True)
            self.oglow_col.set_swatch_color("#00F5FF")  # type: ignore[attr-defined]
            self.oglow_rad.setValue(24.0)
            self.oglow_int.setValue(115)
        elif preset == "rim":
            self.rim_on.setChecked(True)
            self.rim_col.set_swatch_color("#FFF3B0")  # type: ignore[attr-defined]
            self.rim_ang.setValue(135)
            self.rim_w.setValue(10.0)
            self.rim_blur.setValue(8.0)
            self.rim_int.setValue(95)
        elif preset == "shadow":
            self.shadow_on.setChecked(True)
            self.sh_col_btn.set_swatch_color("#0F172A")  # type: ignore[attr-defined]
            self.sh_off.setValue(16)
            self.sh_blur.setValue(16)
            self.sh_op.setValue(50)
            if shadows_tab is not None:
                shadows_tab.sh_deg.setValue(-45)
        elif preset == "gradient":
            self.grad_ov_on.setChecked(True)
            self.grad_start_col.set_swatch_color("#38BDF8")  # type: ignore[attr-defined]
            self.grad_end_col.set_swatch_color("#8B5CF6")  # type: ignore[attr-defined]
            self.grad_ang.setValue(90)
            self.grad_op.setValue(75)
        elif preset == "fill":
            self.fill_ov_on.setChecked(True)
            self.fill_ov_col.set_swatch_color("#F43F5E")  # type: ignore[attr-defined]
            self.fill_ov_op.setValue(85)
            idx_n = self.fill_ov_mode.findData("normal")
            if idx_n >= 0:
                self.fill_ov_mode.setCurrentIndex(idx_n)

    def apply_to_layer(self, layer: Layer) -> None:
        layer.layer_blur = float(self.blur_spin.value())
        apply_colorize_fields(layer, self.fill_ov_on.isChecked(), get_swatch_hex(self.fill_ov_col, "#38BDF8"))
        layer.fill_overlay_opacity = self.fill_ov_op.value() / 100.0
        layer.fill_overlay_mode = str(self.fill_ov_mode.currentData() or "normal")
        layer.gradient_overlay_enabled = self.grad_ov_on.isChecked()
        layer.gradient_overlay_start = get_swatch_hex(self.grad_start_col, "#38BDF8")
        layer.gradient_overlay_end = get_swatch_hex(self.grad_end_col, "#8B5CF6")
        layer.gradient_overlay_angle = float(self.grad_ang.value())
        layer.gradient_overlay_opacity = self.grad_op.value() / 100.0
        apply_outline_fields(layer, self.out_on.isChecked(), float(self.out_w.value()), get_swatch_hex(self.out_col, "#FFFFFF"))
        layer.outline_opacity = self.out_op.value() / 100.0
        layer.outer_glow_enabled = self.oglow_on.isChecked()
        layer.outer_glow_color = get_swatch_hex(self.oglow_col, "#38BDF8")
        layer.outer_glow_radius = float(self.oglow_rad.value())
        layer.outer_glow_intensity = self.oglow_int.value() / 100.0
        layer.rim_light_enabled = self.rim_on.isChecked()
        layer.rim_light_color = get_swatch_hex(self.rim_col, "#FDE047")
        layer.rim_light_angle = float(self.rim_ang.value())
        layer.rim_light_width = float(self.rim_w.value())
        layer.rim_light_blur = float(self.rim_blur.value())
        layer.rim_light_intensity = self.rim_int.value() / 100.0
        layer.inner_glow_enabled = self.iglow_on.isChecked()
        layer.inner_glow_color = get_swatch_hex(self.iglow_col, "#FFFFFF")
        layer.inner_glow_radius = float(self.iglow_rad.value())
        layer.inner_glow_intensity = self.iglow_int.value() / 100.0
        layer.drop_shadow = self.shadow_on.isChecked()
        layer.shadow_offset = float(self.sh_off.value())
        layer.shadow_blur = float(self.sh_blur.value())
        layer.shadow_opacity = self.sh_op.value() / 100.0
        layer.shadow_color = get_swatch_hex(self.sh_col_btn, "#000000")
        layer.art_style = str(self.art_style_cb.currentData() or "none")
        layer.art_style_strength = self.art_str_sp.value() / 100.0
        layer.art_style_scale = float(self.art_scale_sp.value())
        layer.art_style_animate = self.art_anim_chk.isChecked()
        layer.art_style_interval = max(1, int(self.art_int_sp.value()))
        layer.comp_noise = int(self.noise_sp.value())
        layer.art_noise_color = self.noise_col_chk.isChecked()
        layer.pixelation = int(self.pix_sp.value())

    def sync_from_layer(self, layer: Layer) -> None:
        """Refresh shared outline/colorize/blur/noise/pixel controls from *layer* when edited in GeneralTab."""
        sync_outline_colorize_widgets(
            layer,
            out_chk=self.out_on,
            out_spin=self.out_w,
            out_swatch=self.out_col,
            col_chk=self.fill_ov_on,
            col_swatch=self.fill_ov_col,
            blur_spin=self.blur_spin,
        )
        for sp, val in ((self.noise_sp, int(getattr(layer, "comp_noise", 0))), (self.pix_sp, int(getattr(layer, "pixelation", 0)))):
            sp.blockSignals(True)
            sp.setValue(val)
            sp.blockSignals(False)
