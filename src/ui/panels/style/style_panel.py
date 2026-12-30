from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.core.model.layers import VectorLayer
from src.core.model.types import ShapeStyle, ToolType
from src.state.studio_state import StudioState
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox
from src.ui.icons import BRUSH_PRESETS, make_tool_icon


class _ClickableSwatchCanvas(QLabel):
    """Displays a Moho swatch PNG and emits sampled hex colors on click."""

    color_picked = Signal(str, str)  # (hex_color, target: "fill" | "stroke")

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._image = QImage()
        self.setMinimumHeight(96)
        self.setMaximumHeight(130)
        self.setScaledContents(True)
        self.setFrameShape(QFrame.Shape.Box)
        self.apply_theme_styles()
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setToolTip("Left-Click: Set Fill Color | Right-Click: Set Stroke Color")

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        self.setStyleSheet(
            f"border: 1px solid {'#CBD5E1' if light else '#383F4E'}; "
            f"background: {'#F1F5F9' if light else '#12151B'};"
        )

    def load_image(self, path_str: str) -> None:
        if path_str and Path(path_str).is_file():
            img = QImage(path_str)
            if not img.isNull():
                self._image = img
                self.setPixmap(QPixmap.fromImage(img))
                return
        self._image = QImage()
        self.clear()

    def mousePressEvent(self, event) -> None:
        if not self._image.isNull() and self.width() > 0 and self.height() > 0:
            x = max(0, min(self._image.width() - 1, int(event.position().x() * self._image.width() / self.width())))
            y = max(0, min(self._image.height() - 1, int(event.position().y() * self._image.height() / self.height())))
            col = self._image.pixelColor(x, y)
            if col.alpha() > 10:
                target = "stroke" if (event.button() == Qt.MouseButton.RightButton or bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)) else "fill"
                self.color_picked.emit(col.name(), target)
        super().mousePressEvent(event)


class MohoStylePanel(QWidget):
    """Moho Pro-style Style Panel: Fill, Stroke, Width, Effect, Brush, Swatch Image, Copy/Paste/Reset."""

    @staticmethod
    def _make_sep() -> QFrame:
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: #3A3F4B;")
        return sep

    @staticmethod
    def _populate_effects_combo(cb: QComboBox) -> None:
        cb.setFixedHeight(22)
        for lbl, key in [
            ("<plain>", "plain"),
            ("Shaded", "shaded"),
            ("Soft Edge", "soft_edge"),
            ("Halo", "halo"),
            ("Gradient", "gradient"),
            ("Image Texture", "texture"),
            ("Drop Shadow", "shadow"),
            ("Crayon", "crayon"),
            ("Splotchy", "splotchy"),
            ("Spots", "spots"),
        ]:
            cb.addItem(lbl, key)

    @staticmethod
    def _make_override_box() -> QPushButton:
        btn = QPushButton()
        btn.setFixedSize(14, 14)
        btn.setCheckable(True)
        btn.setObjectName("OverrideBox")
        btn.setToolTip("Override Style / Keyframe")
        return btn

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._syncing = False
        self._saved_styles: dict[str, ShapeStyle] = {}
        self._preset_chips: list[tuple[QPushButton, str]] = []
        self._hseps: list[QFrame] = []

        outer_l = QVBoxLayout(self)
        outer_l.setContentsMargins(4, 4, 4, 4)
        outer_l.setSpacing(4)
        self.apply_theme_styles()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        root = QVBoxLayout(body)
        root.setContentsMargins(6, 4, 6, 6)
        root.setSpacing(6)
        scroll.setWidget(body)
        outer_l.addWidget(scroll)

        # Top row: [Shapes ▼] [Styles ▼]
        top_row = QHBoxLayout()
        top_row.setSpacing(6)
        top_row.addStretch()
        self._shapes_btn = QPushButton("Shapes  ▾")
        self._shapes_btn.setFixedHeight(22)
        self._shapes_btn.clicked.connect(self._on_shapes_menu)
        self._styles_btn = QPushButton("Styles  ▾")
        self._styles_btn.setFixedHeight(22)
        self._styles_btn.clicked.connect(self._on_styles_menu)
        top_row.addWidget(self._shapes_btn)
        top_row.addWidget(self._styles_btn)
        top_row.addStretch()
        root.addLayout(top_row)

        # Subtitle: DEFAULTS (For new shapes)
        self._mode_lbl = QLabel("DEFAULTS (For new shapes)")
        self._mode_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self._mode_lbl)

        # Name row
        name_row = QHBoxLayout()
        name_row.setSpacing(6)
        name_row.addWidget(QLabel("Name"))
        self._name_edit = QLineEdit()
        self._name_edit.setFixedHeight(22)
        self._name_edit.setPlaceholderText("")
        self._name_edit.editingFinished.connect(self._on_name_edited)
        name_row.addWidget(self._name_edit, 1)
        root.addLayout(name_row)

        sep1 = self._make_sep()
        self._hseps.append(sep1)
        root.addWidget(sep1)

        # Fill section
        fill_grid = QGridLayout()
        fill_grid.setContentsMargins(0, 0, 0, 0)
        fill_grid.setHorizontalSpacing(6)
        fill_grid.setVerticalSpacing(4)

        self._fill_chk = QCheckBox("Fill")
        self._fill_chk.setChecked(True)
        self._fill_chk.toggled.connect(self._on_fill_toggled)
        fill_grid.addWidget(self._fill_chk, 0, 0)

        fill_ctrl = QHBoxLayout()
        fill_ctrl.setSpacing(4)
        self._fill_btn = QPushButton()
        self._fill_btn.setFixedSize(40, 22)
        self._fill_btn.clicked.connect(lambda: self._pick_color("fill"))
        fill_ctrl.addWidget(self._fill_btn)

        self._fill_eye = QPushButton()
        self._fill_eye.setFixedSize(22, 22)
        self._fill_eye.setIcon(make_tool_icon(ToolType.EYEDROPPER))
        self._fill_eye.setIconSize(QSize(14, 14))
        self._fill_eye.setToolTip("Eyedropper Tool")
        self._fill_eye.clicked.connect(lambda: self._state.set_tool(ToolType.EYEDROPPER))
        fill_ctrl.addWidget(self._fill_eye)
        fill_ctrl.addWidget(self._make_override_box())
        fill_ctrl.addStretch()
        self._fill_brush_btn = QPushButton("Fill\nBrush")
        self._fill_brush_btn.setFixedSize(44, 24)
        self._fill_brush_btn.setToolTip("Open Fill Brush Settings (ដាក់ Brush លើ Fill)")
        self._fill_brush_btn.setStyleSheet(
            "QPushButton { background: #CBD5E1; color: #0F172A; font-weight: bold; font-size: 9px; border: 1px solid #475569; border-radius: 0px; padding: 1px; }"
            "QPushButton:hover { background: #EFF6FF; border-color: #3B82F6; }"
        )
        self._fill_brush_btn.clicked.connect(self._open_fill_brush_settings)
        fill_ctrl.addWidget(self._fill_brush_btn)
        fill_grid.addLayout(fill_ctrl, 0, 1, 1, 2)

        fill_grid.addWidget(QLabel("Effect 1"), 1, 0)
        self._effect_cb = QComboBox()
        self._populate_effects_combo(self._effect_cb)
        self._effect_cb.currentIndexChanged.connect(self._on_effect_changed)
        fill_grid.addWidget(self._effect_cb, 1, 1)

        self._effect_more = QPushButton("...")
        self._effect_more.setFixedSize(32, 22)
        self._effect_more.setToolTip("Open Effect 1 Settings")
        self._effect_more.clicked.connect(lambda: self._open_effect_settings_for(self._effect_cb, self._effect_more))
        fill_grid.addWidget(self._effect_more, 1, 2)

        fill_grid.addWidget(QLabel("Effect 2"), 2, 0)
        self._effect2_cb = QComboBox()
        self._populate_effects_combo(self._effect2_cb)
        self._effect2_cb.currentIndexChanged.connect(self._on_effect_changed)
        fill_grid.addWidget(self._effect2_cb, 2, 1)

        self._effect2_more = QPushButton("...")
        self._effect2_more.setFixedSize(32, 22)
        self._effect2_more.setToolTip("Open Effect 2 Settings")
        self._effect2_more.clicked.connect(lambda: self._open_effect_settings_for(self._effect2_cb, self._effect2_more))
        fill_grid.addWidget(self._effect2_more, 2, 2)

        # Quick Gradient (2nd Color + Angle) & Frosted Glass Blur controls
        self._grad_chk = QCheckBox("Gradient")
        self._grad_chk.setToolTip("Enable 2-Color Gradient Fill on selected shape")
        self._grad_chk.toggled.connect(self._on_quick_gradient_toggled)
        fill_grid.addWidget(self._grad_chk, 3, 0)

        grad_row = QHBoxLayout()
        grad_row.setSpacing(4)
        self._grad2_btn = QPushButton()
        self._grad2_btn.setFixedSize(34, 20)
        self._grad2_btn.setToolTip("Pick Gradient End Color")
        self._grad2_btn.clicked.connect(self._pick_gradient_color2)
        self._grad_angle_spin = QDoubleSpinBox()
        self._grad_angle_spin.setRange(-180.0, 180.0)
        self._grad_angle_spin.setSingleStep(15.0)
        self._grad_angle_spin.setDecimals(0)
        self._grad_angle_spin.setSuffix("°")
        self._grad_angle_spin.setFixedWidth(58)
        self._grad_angle_spin.setToolTip("Gradient Angle")
        self._grad_angle_spin.valueChanged.connect(self._on_gradient_angle_changed)
        grad_row.addWidget(self._grad2_btn)
        grad_row.addWidget(self._grad_angle_spin)
        grad_row.addStretch()
        fill_grid.addLayout(grad_row, 3, 1, 1, 2)

        fill_grid.addWidget(QLabel("Glass Blur"), 4, 0)
        self._glass_blur_spin = QDoubleSpinBox()
        self._glass_blur_spin.setRange(0.0, 60.0)
        self._glass_blur_spin.setSingleStep(2.0)
        self._glass_blur_spin.setDecimals(1)
        self._glass_blur_spin.setSuffix(" px")
        self._glass_blur_spin.setToolTip("Frosted Glass Backdrop Blur on selected Vector Layer")
        self._glass_blur_spin.valueChanged.connect(self._on_glass_blur_changed)
        fill_grid.addWidget(self._glass_blur_spin, 4, 1, 1, 2)

        fill_grid.setColumnStretch(1, 1)
        root.addLayout(fill_grid)

        sep1 = self._make_sep()
        self._hseps.append(sep1)
        root.addWidget(sep1)

        # Stroke section
        stroke_grid = QGridLayout()
        stroke_grid.setContentsMargins(0, 0, 0, 0)
        stroke_grid.setHorizontalSpacing(6)
        stroke_grid.setVerticalSpacing(4)

        self._stroke_chk = QCheckBox("Stroke")
        self._stroke_chk.setChecked(True)
        self._stroke_chk.toggled.connect(self._on_stroke_toggled)
        stroke_grid.addWidget(self._stroke_chk, 0, 0)

        stroke_ctrl = QHBoxLayout()
        stroke_ctrl.setSpacing(4)
        self._stroke_btn = QPushButton()
        self._stroke_btn.setFixedSize(40, 22)
        self._stroke_btn.clicked.connect(lambda: self._pick_color("stroke"))
        stroke_ctrl.addWidget(self._stroke_btn)

        self._stroke_eye = QPushButton()
        self._stroke_eye.setFixedSize(22, 22)
        self._stroke_eye.setIcon(make_tool_icon(ToolType.EYEDROPPER))
        self._stroke_eye.setIconSize(QSize(14, 14))
        self._stroke_eye.setToolTip("Eyedropper Tool")
        self._stroke_eye.clicked.connect(lambda: self._state.set_tool(ToolType.EYEDROPPER))
        stroke_ctrl.addWidget(self._stroke_eye)
        stroke_ctrl.addWidget(self._make_override_box())
        stroke_ctrl.addStretch()
        stroke_grid.addLayout(stroke_ctrl, 0, 1)

        self._brush_btn = QPushButton("No\nBrush")
        self._brush_btn.setFixedSize(50, 48)
        self._brush_btn.setToolTip("Open Brush Settings (ចុចដើម្បីជ្រើសរើស និងកំណត់ Brush)")
        self._brush_btn.setStyleSheet(
            "QPushButton { background: #CBD5E1; color: #0F172A; font-weight: bold; font-size: 11px; border: 1px solid #475569; border-radius: 0px; padding: 2px; }"
            "QPushButton:hover { background: #EFF6FF; border-color: #3B82F6; }"
        )
        self._brush_btn.clicked.connect(self._open_brush_settings)
        stroke_grid.addWidget(self._brush_btn, 0, 2, 2, 1)

        stroke_grid.addWidget(QLabel("Width"), 1, 0)
        width_ctrl = QHBoxLayout()
        width_ctrl.setSpacing(4)
        self._width_spin = QDoubleSpinBox()
        self._width_spin.setRange(0.0, 100.0)
        self._width_spin.setDecimals(1)
        self._width_spin.setSuffix(" px")
        self._width_spin.setFixedHeight(22)
        self._width_spin.setValue(4.0)
        self._width_spin.valueChanged.connect(self._on_width_changed)
        width_ctrl.addWidget(self._width_spin, 1)
        width_ctrl.addWidget(self._make_override_box())
        stroke_grid.addLayout(width_ctrl, 1, 1)

        stroke_grid.addWidget(QLabel("Effect"), 2, 0)
        self._stroke_effect_cb = QComboBox()
        self._populate_effects_combo(self._stroke_effect_cb)
        self._stroke_effect_cb.currentIndexChanged.connect(self._on_effect_changed)
        stroke_grid.addWidget(self._stroke_effect_cb, 2, 1)

        self._stroke_effect_more = QPushButton("...")
        self._stroke_effect_more.setFixedSize(32, 22)
        self._stroke_effect_more.setToolTip("Open Stroke Effect Settings")
        self._stroke_effect_more.clicked.connect(
            lambda: self._open_effect_settings_for(self._stroke_effect_cb, self._stroke_effect_more)
        )
        stroke_grid.addWidget(self._stroke_effect_more, 2, 2)

        self._round_caps_chk = QCheckBox("Round caps")
        self._round_caps_chk.setChecked(True)
        self._round_caps_chk.toggled.connect(self._on_round_caps_toggled)
        stroke_grid.addWidget(self._round_caps_chk, 3, 0, 1, 3)

        # Multi-Stroke (Stroke ច្រើនជាន់) Stack Section
        ms_hdr_row = QHBoxLayout()
        ms_hdr_lbl = QLabel("MULTI-STROKE (ច្រើនជាន់)")
        ms_hdr_lbl.setObjectName("SectionHdr")
        ms_hdr_row.addWidget(ms_hdr_lbl)
        ms_hdr_row.addStretch()
        self._add_extra_stroke_btn = QPushButton("+ Add Stroke")
        self._add_extra_stroke_btn.setObjectName("TinyAct")
        self._add_extra_stroke_btn.setFixedHeight(20)
        self._add_extra_stroke_btn.setToolTip("បន្ថែម Stroke ជាន់ថ្មីពីក្រោម (Add Stacked Outer Stroke)")
        self._add_extra_stroke_btn.clicked.connect(self._on_add_extra_stroke)
        ms_hdr_row.addWidget(self._add_extra_stroke_btn)
        stroke_grid.addLayout(ms_hdr_row, 4, 0, 1, 3)

        self._extra_strokes_host = QFrame()
        self._extra_strokes_host.setObjectName("StyleCard")
        self._extra_strokes_layout = QVBoxLayout(self._extra_strokes_host)
        self._extra_strokes_layout.setContentsMargins(6, 4, 6, 4)
        self._extra_strokes_layout.setSpacing(4)
        stroke_grid.addWidget(self._extra_strokes_host, 5, 0, 1, 3)

        stroke_grid.setColumnStretch(1, 1)
        root.addLayout(stroke_grid)

        sep1 = self._make_sep()
        self._hseps.append(sep1)
        root.addWidget(sep1)

        # Style 1 / Style 2 / Thickness section
        link_grid = QGridLayout()
        link_grid.setContentsMargins(0, 0, 0, 0)
        link_grid.setHorizontalSpacing(6)
        link_grid.setVerticalSpacing(4)

        link_grid.addWidget(QLabel("Style 1"), 0, 0)
        self._style1_cb = QComboBox()
        self._style1_cb.setFixedHeight(22)
        self._style1_cb.addItem("<None>", "")
        link_grid.addWidget(self._style1_cb, 0, 1)

        link_grid.addWidget(QLabel("Style 2"), 1, 0)
        self._style2_cb = QComboBox()
        self._style2_cb.setFixedHeight(22)
        self._style2_cb.addItem("<None>", "")
        link_grid.addWidget(self._style2_cb, 1, 1)

        link_grid.addWidget(QLabel("Thickness"), 2, 0)
        self._thickness_spin = QDoubleSpinBox()
        self._thickness_spin.setRange(0.0, 500.0)
        self._thickness_spin.setDecimals(1)
        self._thickness_spin.setSpecialValueText(" ")
        self._thickness_spin.setValue(0.0)
        self._thickness_spin.setFixedHeight(22)
        self._thickness_spin.setToolTip("Line width multiplier / thickness")
        link_grid.addWidget(self._thickness_spin, 2, 1)

        link_grid.setColumnStretch(1, 1)
        root.addLayout(link_grid)

        # Swatches header row
        sw_row = QHBoxLayout()
        sw_row.addWidget(QLabel("Swatches"))
        self._swatch_cb = QComboBox()
        self._swatch_cb.setFixedHeight(22)
        res_root = Path(__file__).resolve().parents[3] / "assets" / "Resources" / "Support"
        for sub in ("Common/Swatches", "Pro/Swatches"):
            sdir = res_root / sub
            if sdir.is_dir():
                for png in sorted(sdir.glob("*.png")):
                    self._swatch_cb.addItem(png.name, str(png))
        basic_idx = self._swatch_cb.findText("Basic Colors.png")
        if basic_idx >= 0:
            self._swatch_cb.setCurrentIndex(basic_idx)
        self._swatch_cb.currentIndexChanged.connect(self._on_swatch_file_changed)
        sw_row.addWidget(self._swatch_cb, 1)
        root.addLayout(sw_row)

        self._swatch_canvas = _ClickableSwatchCanvas()
        self._swatch_canvas.color_picked.connect(self._on_canvas_color_picked)
        if self._swatch_cb.count() > 0:
            self._swatch_canvas.load_image(str(self._swatch_cb.currentData() or ""))
        root.addWidget(self._swatch_canvas)

        # Copy / Paste / Reset row
        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)
        self._copy_btn = QPushButton("Copy")
        self._paste_btn = QPushButton("Paste")
        self._reset_btn = QPushButton("Reset")
        for b in (self._copy_btn, self._paste_btn, self._reset_btn):
            b.setFixedHeight(24)
            btn_row.addWidget(b)
        self._copy_btn.clicked.connect(self._on_copy)
        self._paste_btn.clicked.connect(self._on_paste)
        self._reset_btn.clicked.connect(self._on_reset)
        root.addLayout(btn_row)

        # Quick 1-Click Shape Style FX, Layer FX & Vector Actions cards
        root.addWidget(self._build_quick_fx_cards())

        # Advanced Stroke controls (Cap, Corner/Join, Dashed, Width Profile, Blur)
        self._adv_widget = QWidget()
        adv_lay = QVBoxLayout(self._adv_widget)
        adv_lay.setContentsMargins(0, 2, 0, 2)
        adv_lay.setSpacing(4)

        cap_row = QHBoxLayout()
        cap_row.setContentsMargins(0, 0, 0, 0)
        cap_row.addWidget(QLabel("Cap:"))
        self._cap_cb = QComboBox()
        for cid, clbl in [("round", "Round"), ("butt", "Butt"), ("square", "Square")]:
            self._cap_cb.addItem(clbl, cid)
        self._cap_cb.currentIndexChanged.connect(self._on_cap_join_changed)
        cap_row.addWidget(self._cap_cb)
        cap_row.addWidget(QLabel("Corner:"))
        self._join_cb = QComboBox()
        for jid, jlbl in [("round", "Round"), ("miter", "Miter"), ("bevel", "Bevel")]:
            self._join_cb.addItem(jlbl, jid)
        self._join_cb.currentIndexChanged.connect(self._on_cap_join_changed)
        cap_row.addWidget(self._join_cb)
        adv_lay.addLayout(cap_row)

        prof_row = QHBoxLayout()
        prof_row.setContentsMargins(0, 0, 0, 0)
        prof_row.addWidget(QLabel("Profile:"))
        self._profile_cb = QComboBox()
        for pid, plbl in [
            ("uniform", "Uniform (ស្មើ)"),
            ("taper_both", "ចុងតូច-កណ្តាលធំ (Taper Ends)"),
            ("taper_end", "គល់ធំ-ចុងស្រួច (Taper End)"),
            ("taper_start", "គល់ស្រួច-ចុងធំ (Taper Start)"),
            ("random", "Random"),
        ]:
            self._profile_cb.addItem(plbl, pid)
        self._profile_cb.activated.connect(
            lambda i: self._state.apply_stroke_width_profile(str(self._profile_cb.itemData(i) or "uniform"))
        )
        prof_row.addWidget(self._profile_cb, 1)
        self._dashed_chk = QCheckBox("Dashed")
        self._dashed_chk.toggled.connect(self._on_dashed_toggled)
        prof_row.addWidget(self._dashed_chk)
        adv_lay.addLayout(prof_row)

        adv_row = QHBoxLayout()
        adv_row.setContentsMargins(0, 0, 0, 0)
        adv_row.addWidget(QLabel("Blur:"))
        self._blur_spin = QDoubleSpinBox()
        self._blur_spin.setRange(0.0, 50.0)
        self._blur_spin.setFixedHeight(22)
        self._blur_spin.valueChanged.connect(self._on_blur_changed)
        adv_row.addWidget(self._blur_spin)
        adv_lay.addLayout(adv_row)
        self._adv_widget.setVisible(True)
        root.addWidget(self._adv_widget)

        # Bottom checkboxes
        bot_row = QHBoxLayout()
        self._adv_chk = QCheckBox("Advanced")
        self._adv_chk.setChecked(True)
        self._adv_chk.toggled.connect(self._adv_widget.setVisible)
        self._checker_chk = QCheckBox("Checker selection")
        self._checker_chk.setChecked(bool(getattr(self._state, "checker_selection", True)))
        self._checker_chk.toggled.connect(
            lambda c: (setattr(self._state, "checker_selection", c), self._state.scene_dirty.emit())
        )
        bot_row.addWidget(self._adv_chk)
        bot_row.addWidget(self._checker_chk)
        bot_row.addStretch()
        root.addLayout(bot_row)
        root.addStretch()

        self._state.selection_changed.connect(self.sync_from_selection)
        self._state.scene_dirty.connect(self.sync_from_selection)
        self._state.frame_changed.connect(self.sync_from_selection)
        self.sync_from_selection()
        self.apply_theme_styles()

    def _build_quick_fx_cards(self) -> QWidget:
        """Compact 1-click Shape Style FX, Layer FX, and Quick Vector action strips."""
        from src.ui.components.quick_fx_presets import (
            LAYER_FX_PRESETS,
            SHAPE_STYLE_PRESETS,
            apply_all_points_curvature,
            apply_layer_fx_preset,
            apply_shape_style_preset,
        )

        host = QWidget()
        hl = QVBoxLayout(host)
        hl.setContentsMargins(0, 2, 0, 2)
        hl.setSpacing(6)

        # 1) Shape Style FX presets
        sf_card = QFrame()
        sf_card.setObjectName("StyleCard")
        sf_l = QVBoxLayout(sf_card)
        sf_l.setContentsMargins(6, 5, 6, 5)
        sf_l.setSpacing(4)
        sf_hdr = QLabel("QUICK SHAPE FX (1-CLICK)")
        sf_hdr.setObjectName("SectionHdr")
        sf_l.addWidget(sf_hdr)
        sf_grid = QGridLayout()
        sf_grid.setContentsMargins(0, 0, 0, 0)
        sf_grid.setHorizontalSpacing(4)
        sf_grid.setVerticalSpacing(4)
        for i, (pid, plbl, ptip, hx) in enumerate(SHAPE_STYLE_PRESETS):
            b = QPushButton(plbl)
            b.setObjectName("TinyAct")
            b.setFixedHeight(22)
            b.setToolTip(ptip)
            self._preset_chips.append((b, hx))
            b.clicked.connect(lambda _c=False, k=pid: (apply_shape_style_preset(self._state, k), self.sync_from_selection()))
            sf_grid.addWidget(b, i // 3, i % 3)
        sf_l.addLayout(sf_grid)
        hl.addWidget(sf_card)

        # 2) Layer FX presets
        lf_card = QFrame()
        lf_card.setObjectName("StyleCard")
        lf_l = QVBoxLayout(lf_card)
        lf_l.setContentsMargins(6, 5, 6, 5)
        lf_l.setSpacing(4)
        lf_hdr_row = QHBoxLayout()
        lf_hdr = QLabel("LAYER FX QUICK")
        lf_hdr.setObjectName("SectionHdr")
        lf_hdr_row.addWidget(lf_hdr)
        lf_hdr_row.addStretch()
        from src.ui.modern_icons import make_studio_icon
        all_fx_btn = QPushButton("All FX...")
        all_fx_btn.setIcon(make_studio_icon("sliders", size=12))
        all_fx_btn.setIconSize(QSize(12, 12))
        all_fx_btn.setObjectName("TinyAct")
        all_fx_btn.setFixedHeight(19)
        all_fx_btn.clicked.connect(self._open_all_layer_fx)
        lf_hdr_row.addWidget(all_fx_btn)
        lf_l.addLayout(lf_hdr_row)
        lf_grid = QGridLayout()
        lf_grid.setContentsMargins(0, 0, 0, 0)
        lf_grid.setHorizontalSpacing(4)
        lf_grid.setVerticalSpacing(4)
        for i, (pid, plbl, ptip, hx) in enumerate(LAYER_FX_PRESETS):
            b = QPushButton(plbl)
            b.setObjectName("TinyAct")
            b.setFixedHeight(22)
            b.setToolTip(ptip)
            self._preset_chips.append((b, hx))
            b.clicked.connect(lambda _c=False, k=pid: apply_layer_fx_preset(self._state, k))
            lf_grid.addWidget(b, i // 3, i % 3)
        lf_l.addLayout(lf_grid)
        hl.addWidget(lf_card)

        # 3) Quick Vector drawing actions
        vq_card = QFrame()
        vq_card.setObjectName("StyleCard")
        vq_l = QVBoxLayout(vq_card)
        vq_l.setContentsMargins(6, 5, 6, 5)
        vq_l.setSpacing(4)
        vq_hdr = QLabel("QUICK VECTOR ACTIONS")
        vq_hdr.setObjectName("SectionHdr")
        vq_l.addWidget(vq_hdr)
        vq_grid = QGridLayout()
        vq_grid.setContentsMargins(0, 0, 0, 0)
        vq_grid.setHorizontalSpacing(4)
        vq_grid.setVerticalSpacing(4)
        v_actions = [
            ("Unite", "Boolean Unite shapes (+)", lambda: self._state.boolean_merge_selected_layer("unite")),
            ("Sub", "Boolean Subtract front shape (−)", lambda: self._state.boolean_merge_selected_layer("subtract")),
            ("Int", "Boolean Intersect shapes (∩)", lambda: self._state.boolean_merge_selected_layer("intersect")),
            ("Off +10", "Offset Path / Sticker Outline +10 px", lambda: self._state.offset_selected_path(10.0, True)),
            ("Smooth", "Smooth all curve points", lambda: apply_all_points_curvature(self._state, 1.0)),
            ("Peak", "Sharpen all curve points", lambda: apply_all_points_curvature(self._state, 0.0)),
            ("Split", "Split curves (add points)", self._state.split_curve_on_selected_layer),
            ("Weld", "Weld crossing curves", self._state.weld_crossings_on_selected_layer),
            ("Close", "Toggle open/closed path", self._state.toggle_selected_path_closed),
        ]
        for i, (lbl, tip, fn) in enumerate(v_actions):
            vb = QPushButton(lbl)
            vb.setObjectName("TinyAct")
            vb.setFixedHeight(22)
            vb.setToolTip(tip)
            vb.clicked.connect(lambda _c=False, f=fn: f())
            vq_grid.addWidget(vb, i // 3, i % 3)
        vq_l.addLayout(vq_grid)
        hl.addWidget(vq_card)
        return host

    def _open_all_layer_fx(self) -> None:
        lyr = self._state.get_selected_layer()
        if lyr is None:
            return
        from src.ui.dialogs.layer_settings.dialog import LayerSettingsDialog
        LayerSettingsDialog(self._state, lyr, self.window(), initial_tab="effects").exec()

    def _active_style(self) -> ShapeStyle | None:
        lyr = self._state.get_selected_layer()
        if isinstance(lyr, VectorLayer) and lyr.paths:
            pidx = self._state.selected_path_idx
            if pidx is not None and 0 <= pidx < len(lyr.paths):
                return lyr.paths[pidx].style
            return lyr.paths[-1].style
        return None

    def sync_from_selection(self) -> None:
        if getattr(self._state, "is_interacting", False):
            return
        self._syncing = True
        st = self._active_style()
        lyr = self._state.get_selected_layer()
        if st is not None and isinstance(lyr, VectorLayer) and lyr.paths:
            pidx = self._state.selected_path_idx
            path_obj = lyr.paths[pidx] if pidx is not None and 0 <= pidx < len(lyr.paths) else lyr.paths[-1]
            shape_name = getattr(path_obj, "name", "") or f"Shape {lyr.paths.index(path_obj) + 1}"
            self._mode_lbl.setText("STYLE")
            self._name_edit.setText(shape_name)
        else:
            self._mode_lbl.setText("DEFAULTS (For new shapes)")
            self._name_edit.setText("")

        fill_hex = st.fill_color if st is not None else self._state.active_fill_color
        stroke_hex = st.stroke_color if st is not None else self._state.active_stroke_color
        stroke_w = st.stroke_width if st is not None else 2.0
        soft_e = st.soft_edge if st is not None else 0.0
        if st is not None and isinstance(lyr, VectorLayer) and lyr.paths:
            from src.core.interpolation.evaluator import evaluate_track
            fr = float(self._state.current_frame)
            pidx = self._state.selected_path_idx
            path_obj = lyr.paths[pidx] if pidx is not None and 0 <= pidx < len(lyr.paths) else lyr.paths[-1]
            fc_tr = lyr.point_tracks.get(f"{path_obj.id}:fill_color")
            sc_tr = lyr.point_tracks.get(f"{path_obj.id}:stroke_color")
            sw_tr = lyr.point_tracks.get(f"{path_obj.id}:stroke_width")
            se_tr = lyr.point_tracks.get(f"{path_obj.id}:soft_edge")
            if fc_tr is not None:
                fill_hex = str(evaluate_track(fc_tr, fr) or fill_hex)
            if sc_tr is not None:
                stroke_hex = str(evaluate_track(sc_tr, fr) or stroke_hex)
            if sw_tr is not None:
                stroke_w = float(evaluate_track(sw_tr, fr))
            if se_tr is not None:
                soft_e = float(evaluate_track(se_tr, fr))
        self._fill_btn.setStyleSheet(f"background-color: {fill_hex}; border: 1px solid #475569; border-radius: 0px;")
        self._stroke_btn.setStyleSheet(f"background-color: {stroke_hex}; border: 1px solid #475569; border-radius: 0px;")
        if st is not None:
            self._fill_chk.setChecked(st.fill_enabled)
            self._stroke_chk.setChecked(st.stroke_enabled)
            self._width_spin.setValue(stroke_w)
            eff = str(getattr(st, "fill_effect", "plain") or "plain")
            if eff == "plain":
                if st.gradient_enabled:
                    eff = "gradient"
                elif st.glow_enabled:
                    eff = "halo"
                elif st.shadow_enabled:
                    eff = "shadow"
                elif st.soft_edge > 0.1:
                    eff = "soft_edge"
                elif getattr(st, "texture_path", ""):
                    eff = "texture"
            idx = self._effect_cb.findData(eff)
            if idx >= 0:
                self._effect_cb.setCurrentIndex(idx)
            eff2 = str(getattr(st, "fill_effect2", "plain") or "plain")
            idx2 = self._effect2_cb.findData(eff2)
            if idx2 >= 0:
                self._effect2_cb.setCurrentIndex(idx2)
            seff = str(getattr(st, "stroke_effect", "plain") or "plain")
            sidx = self._stroke_effect_cb.findData(seff)
            if sidx >= 0:
                self._stroke_effect_cb.setCurrentIndex(sidx)
            self._sync_brush_thumbnail()
            self._blur_spin.setValue(soft_e)
            cap_val = getattr(st, "stroke_cap", "round")
            self._round_caps_chk.setChecked(cap_val == "round")
            ci = self._cap_cb.findData(cap_val)
            if ci >= 0:
                self._cap_cb.setCurrentIndex(ci)
            ji = self._join_cb.findData(getattr(st, "stroke_join", "round"))
            if ji >= 0:
                self._join_cb.setCurrentIndex(ji)
            self._dashed_chk.setChecked(bool(getattr(st, "stroke_dashed", False)))
            self._grad_chk.setChecked(bool(getattr(st, "gradient_enabled", False)))
            g2 = str(getattr(st, "gradient_color2", "#1E88E5") or "#1E88E5")
            self._grad2_btn.setStyleSheet(f"background-color: {g2}; border: 1px solid #475569; border-radius: 0px;")
            self._grad_angle_spin.setValue(float(getattr(st, "gradient_angle", 90.0)))
        if isinstance(lyr, VectorLayer):
            self._glass_blur_spin.setEnabled(True)
            self._glass_blur_spin.setValue(float(getattr(lyr, "backdrop_blur", 0.0)))
        else:
            self._glass_blur_spin.setEnabled(False)
            self._glass_blur_spin.setValue(0.0)
        self._paste_btn.setEnabled(self._state._copied_style is not None)
        self._rebuild_extra_strokes_ui(st)
        self._syncing = False

    def _rebuild_extra_strokes_ui(self, st: ShapeStyle | None) -> None:
        while self._extra_strokes_layout.count():
            it = self._extra_strokes_layout.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()
        if st is None or not getattr(st, "extra_strokes", None):
            from src.ui.theme import is_light_mode
            hint = QLabel("No extra stroke layers — click '+ Add Stroke' to stack strokes")
            hint.setStyleSheet(f"color: {'#475569' if is_light_mode() else '#64748B'}; font-size: 10px;")
            self._extra_strokes_layout.addWidget(hint)
            return

        for idx, es in enumerate(list(st.extra_strokes)):
            row_w = QWidget()
            rl = QHBoxLayout(row_w)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(4)

            en_chk = QCheckBox(f"L{idx + 2}")
            en_chk.setChecked(bool(es.get("enabled", True)))
            en_chk.toggled.connect(lambda c, i=idx, s=st: self._update_extra_stroke(s, i, "enabled", bool(c)))
            rl.addWidget(en_chk)

            col_hex = str(es.get("color", "#FFFFFF"))
            cbtn = QPushButton()
            cbtn.setFixedSize(26, 20)
            cbtn.setStyleSheet(f"background: {col_hex}; border: 1px solid #475569; border-radius: 0px;")
            def _pick_es(_c=False, i=idx, s=st, cur=col_hex) -> None:
                c = QColorDialog.getColor(QColor(cur), self, f"Stroke Layer {i + 2} Color")
                if c.isValid():
                    self._update_extra_stroke(s, i, "color", c.name())
            cbtn.clicked.connect(_pick_es)
            rl.addWidget(cbtn)

            wsp = QDoubleSpinBox()
            wsp.setRange(0.5, 120.0)
            wsp.setDecimals(1)
            wsp.setSuffix(" px")
            wsp.setFixedSize(64, 20)
            wsp.setValue(float(es.get("width", 10.0)))
            wsp.valueChanged.connect(lambda v, i=idx, s=st: self._update_extra_stroke(s, i, "width", float(v)))
            rl.addWidget(wsp)

            dchk = QCheckBox("Dash")
            dchk.setChecked(bool(es.get("dashed", False)))
            dchk.toggled.connect(lambda c, i=idx, s=st: self._update_extra_stroke(s, i, "dashed", bool(c)))
            rl.addWidget(dchk)

            from src.ui.modern_icons import make_studio_icon
            up_b = QPushButton()
            up_b.setIcon(make_studio_icon("arrow_up", size=11))
            up_b.setIconSize(QSize(11, 11))
            up_b.setObjectName("TinyAct")
            up_b.setFixedSize(20, 20)
            up_b.setEnabled(idx > 0)
            up_b.clicked.connect(lambda _c=False, i=idx, s=st: self._move_extra_stroke(s, i, -1))
            rl.addWidget(up_b)

            del_b = QPushButton()
            del_b.setIcon(make_studio_icon("close", size=11))
            del_b.setIconSize(QSize(11, 11))
            del_b.setObjectName("TinyAct")
            del_b.setFixedSize(20, 20)
            del_b.clicked.connect(lambda _c=False, i=idx, s=st: self._remove_extra_stroke(s, i))
            rl.addWidget(del_b)
            self._extra_strokes_layout.addWidget(row_w)

    def _on_add_extra_stroke(self) -> None:
        st = self._active_style()
        if st is None:
            return
        own_tx = self._state.begin_undo_transaction("Add Extra Stroke Layer")
        prev_max = max(
            [float(st.stroke_width)] + [float(es.get("width", st.stroke_width)) for es in st.extra_strokes]
        )
        default_col = "#FFFFFF" if len(st.extra_strokes) % 2 == 0 else "#0F172A"
        st.extra_strokes.append({
            "color": default_col,
            "width": round(prev_max + 6.0, 1),
            "enabled": True,
            "cap": st.stroke_cap,
            "join": st.stroke_join,
            "dashed": False,
        })
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()
        self.sync_from_selection()

    def _update_extra_stroke(self, st: ShapeStyle, idx: int, key: str, val) -> None:
        if self._syncing or not (0 <= idx < len(st.extra_strokes)):
            return
        own_tx = self._state.begin_undo_transaction(f"Edit Extra Stroke {key}")
        st.extra_strokes[idx][key] = val
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()
        if key == "color":
            self.sync_from_selection()

    def _move_extra_stroke(self, st: ShapeStyle, idx: int, delta: int) -> None:
        j = idx + delta
        if not (0 <= idx < len(st.extra_strokes) and 0 <= j < len(st.extra_strokes)):
            return
        own_tx = self._state.begin_undo_transaction("Reorder Extra Stroke")
        st.extra_strokes[idx], st.extra_strokes[j] = st.extra_strokes[j], st.extra_strokes[idx]
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()
        self.sync_from_selection()

    def _remove_extra_stroke(self, st: ShapeStyle, idx: int) -> None:
        if 0 <= idx < len(st.extra_strokes):
            own_tx = self._state.begin_undo_transaction("Remove Extra Stroke")
            st.extra_strokes.pop(idx)
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()
            self.sync_from_selection()

    def _on_quick_gradient_toggled(self, checked: bool) -> None:
        if self._syncing:
            return
        st = self._active_style()
        if st is None:
            return
        own_tx = self._state.begin_undo_transaction("Toggle Gradient Fill")
        st.gradient_enabled = bool(checked)
        if checked and getattr(st, "fill_effect", "plain") == "plain":
            st.fill_effect = "gradient"
        elif not checked and getattr(st, "fill_effect", "plain") == "gradient":
            st.fill_effect = "plain"
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()
        self.sync_from_selection()

    def _pick_gradient_color2(self) -> None:
        st = self._active_style()
        if st is None:
            return
        cur = QColor(getattr(st, "gradient_color2", "#1E88E5") or "#1E88E5")
        col = QColorDialog.getColor(cur, self, "Pick Gradient End Color")
        if not col.isValid():
            return
        own_tx = self._state.begin_undo_transaction("Pick Gradient End Color")
        st.gradient_color2 = col.name()
        st.gradient_enabled = True
        if getattr(st, "fill_effect", "plain") == "plain":
            st.fill_effect = "gradient"
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()
        self.sync_from_selection()

    def _on_gradient_angle_changed(self, val: float) -> None:
        if self._syncing:
            return
        st = self._active_style()
        if st is None:
            return
        st.gradient_angle = float(val)
        self._state.scene_dirty.emit()

    def _on_glass_blur_changed(self, val: float) -> None:
        if self._syncing:
            return
        lyr = self._state.get_selected_layer()
        if isinstance(lyr, VectorLayer):
            lyr.backdrop_blur = max(0.0, float(val))
            self._state.scene_dirty.emit()

    def _on_shapes_menu(self) -> None:
        menu = QMenu(self._shapes_btn)
        lyr = self._state.get_selected_layer()
        if isinstance(lyr, VectorLayer) and lyr.paths:
            for i, p in enumerate(lyr.paths):
                lbl = getattr(p, "name", "") or f"Shape {i + 1}"
                act = menu.addAction(lbl)
                act.setCheckable(True)
                act.setChecked(self._state.selected_path_idx == i)
                act.triggered.connect(lambda _c=False, idx=i: (
                    setattr(self._state, "selected_path_idx", idx),
                    self._state.selection_changed.emit(),
                ))
        else:
            menu.addAction("(No shapes on active layer)").setEnabled(False)
        menu.exec(self._shapes_btn.mapToGlobal(self._shapes_btn.rect().bottomLeft()))

    def _on_styles_menu(self) -> None:
        import copy
        menu = QMenu(self._styles_btn)
        act_new = menu.addAction("New...")
        def _save_new() -> None:
            name = self._name_edit.text().strip() or f"Style {len(self._saved_styles) + 1}"
            st = self._active_style() or ShapeStyle(
                fill_color=self._state.active_fill_color,
                stroke_color=self._state.active_stroke_color,
            )
            self._saved_styles[name] = copy.deepcopy(st)
            if self._style1_cb.findText(name) < 0:
                self._style1_cb.addItem(name, name)
                self._style2_cb.addItem(name, name)
        act_new.triggered.connect(_save_new)
        if self._saved_styles:
            menu.addSeparator()
            for sname, sstyle in self._saved_styles.items():
                menu.addAction(sname, lambda _c=False, ss=sstyle: self._apply_saved_style(ss))
        menu.exec(self._styles_btn.mapToGlobal(self._styles_btn.rect().bottomLeft()))

    def _apply_saved_style(self, saved: ShapeStyle) -> None:
        import copy
        own_tx = self._state.begin_undo_transaction("Apply Saved Style")
        st = self._active_style()
        if st is not None:
            for k, v in vars(copy.deepcopy(saved)).items():
                setattr(st, k, v)
        else:
            self._state.active_fill_color = saved.fill_color
            self._state.active_stroke_color = saved.stroke_color
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()

    def _on_name_edited(self) -> None:
        if self._syncing:
            return
        lyr = self._state.get_selected_layer()
        if isinstance(lyr, VectorLayer) and lyr.paths:
            pidx = self._state.selected_path_idx
            path_obj = lyr.paths[pidx] if pidx is not None and 0 <= pidx < len(lyr.paths) else lyr.paths[-1]
            new_name = self._name_edit.text().strip()
            if hasattr(path_obj, "name") and path_obj.name != new_name:
                own_tx = self._state.begin_undo_transaction("Rename Shape")
                path_obj.name = new_name
                if own_tx:
                    self._state.commit_undo_transaction()
                self._state.document_changed.emit()
                self._state.scene_dirty.emit()

    def _on_round_caps_toggled(self, checked: bool) -> None:
        if self._syncing:
            return
        st = self._active_style()
        if st is not None:
            own_tx = self._state.begin_undo_transaction("Toggle Round Caps")
            st.stroke_cap = "round" if checked else "butt"
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()

    def _on_cap_join_changed(self, _idx: int) -> None:
        if self._syncing:
            return
        st = self._active_style()
        if st is not None:
            own_tx = self._state.begin_undo_transaction("Change Stroke Cap/Join")
            st.stroke_cap = str(self._cap_cb.currentData() or "round")
            st.stroke_join = str(self._join_cb.currentData() or "round")
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()

    def _on_dashed_toggled(self, checked: bool) -> None:
        if self._syncing:
            return
        st = self._active_style()
        if st is not None:
            own_tx = self._state.begin_undo_transaction("Toggle Dashed Stroke")
            st.stroke_dashed = checked
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()

    def _pick_color(self, target: str) -> None:
        from src.ui.components.color_widget import pick_color_with_alpha
        st = self._active_style()
        cur = (st.stroke_color if st else self._state.active_stroke_color) if target == "stroke" else (st.fill_color if st else self._state.active_fill_color)
        hx = pick_color_with_alpha(cur, self, f"Pick {target.title()} Color")
        if hx is not None:
            self._state.apply_color_to_selection(hx, target=target)

    def _on_canvas_color_picked(self, hex_col: str, target: str) -> None:
        self._state.apply_color_to_selection(hex_col, target=target)

    def _on_fill_toggled(self, checked: bool) -> None:
        if not self._syncing:
            self._state.set_color_mode_on_selection("solid" if checked else "none", "fill")

    def _on_stroke_toggled(self, checked: bool) -> None:
        if not self._syncing:
            self._state.set_color_mode_on_selection("solid" if checked else "none", "stroke")

    def _on_width_changed(self, val: float) -> None:
        if self._syncing:
            return
        st = self._active_style()
        if st is not None:
            st.stroke_width = val
            self._state.scene_dirty.emit()

    def _on_effect_changed(self, _idx: int) -> None:
        if self._syncing:
            return
        st = self._active_style()
        if st is None:
            return
        sender = self.sender()
        cb = sender if isinstance(sender, QComboBox) else self._effect_cb
        eff = str(cb.currentData() or "plain")
        own_tx = self._state.begin_undo_transaction("Change Shape Effect")
        if cb is self._stroke_effect_cb:
            st.stroke_effect = eff
            if eff == "soft_edge" and st.soft_edge <= 0.1:
                st.soft_edge = 6.0
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()
            return
        if cb is self._effect2_cb:
            st.fill_effect2 = eff
        elif cb is self._effect_cb:
            st.fill_effect = eff
        effs = {getattr(st, "fill_effect", "plain"), getattr(st, "fill_effect2", "plain")}
        st.gradient_enabled = "gradient" in effs
        st.glow_enabled = bool({"glow", "halo"} & effs)
        st.shadow_enabled = "shadow" in effs
        if "soft_edge" in effs and st.soft_edge <= 0.1:
            st.soft_edge = 6.0
        elif "soft_edge" not in effs and eff == "plain":
            st.soft_edge = 0.0
        if eff == "texture" and not getattr(st, "texture_path", ""):
            if own_tx:
                self._state.commit_undo_transaction()
                own_tx = False
            from src.ui.components.style_dialogs import EffectSettingsDialog
            EffectSettingsDialog("texture", st, self._state, self).exec()
        elif "texture" not in effs:
            st.texture_path = ""
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()

    def _open_effect_settings(self) -> None:
        self._open_effect_settings_for(self._effect_cb, self._effect_more)

    def _open_effect_settings_for(self, combo: QComboBox, anchor: QPushButton) -> None:
        from src.ui.components.style_dialogs import EffectSettingsDialog

        st = self._active_style() or ShapeStyle(
            fill_color=self._state.active_fill_color,
            stroke_color=self._state.active_stroke_color,
        )
        eff = str(combo.currentData() or "plain")
        if eff == "plain":
            menu = QMenu(anchor)
            for i in range(1, combo.count()):
                lbl = combo.itemText(i)
                key = str(combo.itemData(i) or "")
                menu.addAction(lbl, lambda _c=False, idx=i, k=key: (
                    combo.setCurrentIndex(idx),
                    EffectSettingsDialog(k, st, self._state, self).exec(),
                ))
            menu.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))
            return
        EffectSettingsDialog(eff, st, self._state, self).exec()

    def _sync_brush_thumbnail(self) -> None:
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QIcon
        from src.ui.icons import get_all_brush_entries
        st = self._active_style()
        entries = get_all_brush_entries(dark_bg=False)

        def _apply_btn_icon(btn: QPushButton, pid: str, empty_txt: str, icon_sz: QSize) -> None:
            if not pid or pid in ("none", "solid"):
                btn.setIcon(QIcon())
                btn.setText(empty_txt)
                return
            for eid, _elbl, eico in entries:
                if eid == pid:
                    btn.setText("")
                    btn.setIcon(eico)
                    btn.setIconSize(icon_sz)
                    return
            btn.setIcon(QIcon())
            btn.setText(pid[:6].title())

        _apply_btn_icon(self._brush_btn, st.brush_preset if st is not None else self._state.brush_preset, "No\nBrush", QSize(44, 40))
        if hasattr(self, "_fill_brush_btn"):
            f_pid = getattr(st, "fill_brush_preset", "none") if st is not None else getattr(self._state, "active_fill_brush_preset", "none")
            _apply_btn_icon(self._fill_brush_btn, f_pid, "Fill\nBrush", QSize(38, 20))

    def _open_brush_settings(self) -> None:
        from src.ui.components.style_dialogs import BrushSettingsDialog
        dlg = BrushSettingsDialog(self._state, self._active_style(), self, target="stroke")
        if dlg.exec():
            self._sync_brush_thumbnail()

    def _open_fill_brush_settings(self) -> None:
        from src.ui.components.style_dialogs import BrushSettingsDialog
        dlg = BrushSettingsDialog(self._state, self._active_style(), self, target="fill")
        if dlg.exec():
            self._sync_brush_thumbnail()

    def _on_blur_changed(self, val: float) -> None:
        if self._syncing:
            return
        st = self._active_style()
        if st is not None:
            st.soft_edge = val
            self._state.scene_dirty.emit()

    def _cycle_brush(self) -> None:
        ids = [pid for pid, _ in BRUSH_PRESETS]
        cur = self._state.brush_preset
        nxt = ids[(ids.index(cur) + 1) % len(ids)] if cur in ids else ids[0]
        self._state.brush_preset = nxt
        self._brush_btn.setText(nxt[:6].title())
        self._state.scene_dirty.emit()

    def _on_swatch_file_changed(self, _idx: int) -> None:
        self._swatch_canvas.load_image(str(self._swatch_cb.currentData() or ""))

    def _on_copy(self) -> None:
        self._state.copy_selected_style()
        self._paste_btn.setEnabled(self._state._copied_style is not None)

    def _on_paste(self) -> None:
        self._state.paste_style_to_selected()

    def _on_reset(self) -> None:
        own_tx = self._state.begin_undo_transaction("Reset Shape Style")
        self._state.active_fill_color = "#4FC3F7"
        self._state.active_stroke_color = "#1A1A2E"
        st = self._active_style()
        if st is not None:
            d = ShapeStyle()
            st.fill_color = d.fill_color
            st.fill_enabled = d.fill_enabled
            st.stroke_color = d.stroke_color
            st.stroke_enabled = d.stroke_enabled
            st.stroke_width = d.stroke_width
            st.stroke_cap = d.stroke_cap
            st.stroke_join = d.stroke_join
            st.stroke_dashed = False
            st.extra_strokes = []
            st.fill_effect = "plain"
            st.fill_effect2 = "plain"
            st.stroke_effect = "plain"
            st.texture_path = ""
            st.gradient_enabled = False
            st.glow_enabled = False
            st.shadow_enabled = False
            st.soft_edge = 0.0
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()
        self.sync_from_selection()

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        card_bg = "#FFFFFF" if light else "#181C24"
        card_bdr = "#CBD5E1" if light else "#2C3342"
        hdr_fg = "#0284C7" if light else "#38BDF8"
        btn_bg = "#F1F5F9" if light else "#232936"
        btn_bdr = "#CBD5E1" if light else "#3A4254"
        btn_fg = "#0F172A" if light else "#E2E8F0"
        ov_bg = "#FFFFFF" if light else "#1E232B"
        ov_bdr = "#64748B" if light else "#475569"
        self.setStyleSheet(
            f"QFrame#StyleCard {{ background: {card_bg}; border: 1px solid {card_bdr}; border-radius: 0px; }}"
            f"QLabel#SectionHdr {{ color: {hdr_fg}; font-size: 10px; font-weight: bold; letter-spacing: 0.8px; }}"
            f"QPushButton#TinyAct {{ background: {btn_bg}; color: {btn_fg}; border: 1px solid {btn_bdr}; border-radius: 0px; padding: 1px 6px; font-size: 11px; }}"
            f"QPushButton#TinyAct:hover {{ border-color: {hdr_fg}; color: {hdr_fg}; }}"
            f"QPushButton#OverrideBox {{ background: {ov_bg}; border: 1px solid {ov_bdr}; border-radius: 0px; }}"
            "QPushButton#OverrideBox:checked { background: #3B82F6; border-color: #60A5FA; }"
        )
        if hasattr(self, "_mode_lbl"):
            self._mode_lbl.setStyleSheet(f"color: {'#475569' if light else '#94A3B8'}; font-size: 11px;")
        sep_col = "#CBD5E1" if light else "#3A3F4B"
        for s in getattr(self, "_hseps", ()):
            s.setStyleSheet(f"color: {sep_col};")
        if hasattr(self, "_swatch_canvas"):
            self._swatch_canvas.apply_theme_styles()
        for chip_btn, hx in getattr(self, "_preset_chips", ()):
            chip_btn.setStyleSheet(
                f"QPushButton {{ background: {btn_bg}; color: {btn_fg}; border: 1px solid {btn_bdr}; "
                f"border-left: 4px solid {hx}; border-radius: 0px; padding: 1px 4px; font-size: 10px; }}"
                f"QPushButton:hover {{ border-color: {hdr_fg}; color: {hdr_fg}; }}"
            )
