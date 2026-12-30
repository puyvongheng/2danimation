from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from src.core.model.keyframes import Keyframe
from src.core.model.types import InterpolationType

INTERPOLATION_TOOLTIPS: dict[InterpolationType, str] = {
    InterpolationType.SMOOTH: "Smooth: ចាប់ផ្តើមយឺត រួចលឿននៅកណ្តាល ហើយបន្ថយល្បឿនវិញពេលឈប់ (ប្រើសម្រាប់ចលនាធម្មជាតិទូទៅ)។",
    InterpolationType.LINEAR: "Linear: ល្បឿនស្មើថេរពីដើមដល់ចប់ គ្មានការបង្កើន ឬបន្ថយល្បឿនឡើយ (ស័ក្តិសមសម្រាប់រថយន្តបើក កង់វិល ឬចលនាដើរជើងទប់នឹងដី)។",
    InterpolationType.EASE_IN_OUT: "Ease In/Out: ស្រដៀងនឹង Smooth ដែរ ប៉ុន្តែវាបង្កើនភាពយឺតនៅពេលចាប់ផ្តើម និងពេលឈប់ឱ្យកាន់តែច្បាស់ និងទន់ជាងមុន។",
    InterpolationType.EASE_IN: "Ease In: ចាប់ផ្តើមចេញដំណើរយឺតៗ រួចបង្កើនល្បឿនទៅមុខ (ឧទាហរណ៍៖ ឡានចាប់ផ្តើមចេញដំណើរ)។",
    InterpolationType.EASE_OUT: "Ease Out: ផ្លាស់ទីមកលឿន រួចបន្ថយល្បឿនយឺតៗមុនពេលឈប់ (ឧទាហរណ៍៖ ឡានជាន់ហ្វ្រាំងឈប់)។",
    InterpolationType.BEZIER: "Bezier: អនុញ្ញាតឱ្យទាញដៃចង្កូត (Handles) នៅក្នុង Graph Mode ដើម្បីកំណត់ល្បឿនយឺត-លឿនដោយសេរីតាមចិត្តចង់។",
    InterpolationType.STEP: "Step: គ្មានចលនារំកិលនៅចន្លោះកណ្តាលទេ វានឹងនៅស្ងៀមរហូតដល់ដល់ Keyframe បន្ទាប់ ទើបលោតប្តូរភ្លាមៗ (ប្រើសម្រាប់ប្តូរមាត់និយាយ ភ្នែកព្រិច ឬកាមេរ៉ាប្តូរប្លង់)។",
    InterpolationType.NOISY: "Noisy: បង្កើតចលនាញ័រ ឬរង្គើដោយស្វ័យប្រវត្តិ (ប្រើសម្រាប់កាមេរ៉ាញ័រពេលរញ្ជួយដី មនុស្សរងាញាក់ ឬភ្លើងភ្លឹបភ្លែត)។",
    InterpolationType.CYCLE: "Cycle: ធ្វើឱ្យចលនាវិលត្រឡប់ចុះឡើងដដែលៗដោយស្វ័យប្រវត្តិ (ប្រើសម្រាប់ចលនាដើរ គ្រវីដៃ ឬស្លាបសត្វហើរ ដោយមិនបាច់ Copy Keyframe ច្រើនដង)។",
    InterpolationType.BOUNCE: "Bounce: ធ្វើឱ្យវត្ថុមានចលនាលោតផ្លោងប៉ះដីដូចកៅស៊ូដោយស្វ័យប្រវត្តិ។",
    InterpolationType.ELASTIC: "Elastic: ធ្វើឱ្យចលនាមានលក្ខណៈយឺតញ័ររលាស់ចុះឡើងមុនពេលឈប់នឹង (ដូចខ្សែកៅស៊ូ ឬបន្ទះដែករលាស់)។",
}

MOHO_INTERPOLATION_ITEMS: list[tuple[InterpolationType, str]] = [
    (InterpolationType.SMOOTH, "Smooth"),
    (InterpolationType.LINEAR, "Linear"),
    (InterpolationType.EASE_IN_OUT, "Ease In/Out"),
    (InterpolationType.EASE_IN, "Ease In"),
    (InterpolationType.EASE_OUT, "Ease Out"),
    (InterpolationType.BEZIER, "Bezier"),
    (InterpolationType.STEP, "Step"),
    (InterpolationType.NOISY, "Noisy"),
    (InterpolationType.BOUNCE, "Bounce"),
    (InterpolationType.ELASTIC, "Elastic"),
    (InterpolationType.CYCLE, "Cycle"),
]

KEYFRAME_LABEL_COLORS: list[tuple[str, str]] = [
    ("Plain", ""),
    ("Red", "#EF4444"),
    ("Orange", "#F97316"),
    ("Yellow", "#EAB308"),
    ("Green", "#22C55E"),
    ("Blue", "#3B82F6"),
    ("Purple", "#A855F7"),
]

def _keyframe_dialog_style() -> str:
    from src.ui.theme import is_light_mode
    light = is_light_mode()
    if light:
        bg, fg, lbl, inp, bdr, btn, btn_h, acc, chk_bg = (
            "#F8FAFC", "#0F172A", "#334155", "#FFFFFF", "#CBD5E1",
            "#F1F5F9", "#E2E8F0", "#2563EB", "#2563EB",
        )
    else:
        bg, fg, lbl, inp, bdr, btn, btn_h, acc, chk_bg = (
            "#1C2029", "#E2E8F0", "#CBD5E1", "#14171D", "#353B48",
            "#252B37", "#323A4A", "#38BDF8", "#0284C7",
        )
    return f"""
QDialog {{ background: {bg}; color: {fg}; }}
QLabel {{ color: {lbl}; background: transparent; }}
QComboBox, QSpinBox, QDoubleSpinBox {{
    background: {inp}; color: {fg}; border: 1px solid {bdr};
    border-radius: 0px; padding: 3px 6px; min-height: 20px;
}}
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{ border-color: {acc}; }}
QRadioButton {{ color: {fg}; spacing: 8px; }}
QRadioButton::indicator {{
    width: 14px; height: 14px; border-radius: 8px;
    border: 2px solid {bdr}; background: {inp};
}}
QRadioButton::indicator:hover {{ border-color: {acc}; }}
QRadioButton::indicator:checked {{ border: 2px solid {inp}; background: {acc}; }}
QCheckBox {{ color: {fg}; spacing: 8px; }}
QCheckBox::indicator {{
    width: 14px; height: 14px; border-radius: 0px;
    border: 1px solid {bdr}; background: {inp};
}}
QCheckBox::indicator:checked {{ border-color: {acc}; background: {chk_bg}; }}
QPushButton {{
    background: {btn}; color: {fg}; border: 1px solid {bdr};
    border-radius: 0px; padding: 4px 10px;
}}
QPushButton:hover {{ background: {btn_h}; border-color: {acc}; }}
"""


class KeyframeInspectorDialog(QDialog):
    """Moho Pro-style dynamic Keyframe Inspector (Cycle, Bounce/Elastic, Hold Duration, Interval, Label)."""

    def __init__(
        self,
        frame: int,
        keyframes: list[Keyframe],
        on_changed: Callable[[], None] | None = None,
        parent: QWidget | None = None,
        *,
        current_label_color: str = "",
        on_label_changed: Callable[[str], None] | None = None,
        on_jump_prev: Callable[[], None] | None = None,
        on_jump_next: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._frame = int(frame)
        self._keyframes = list(keyframes)
        self._on_changed = on_changed
        self._on_label_changed = on_label_changed
        self._syncing = False

        self.setWindowTitle(f"Keyframe: {self._frame}")
        self.setMinimumWidth(290)
        self.apply_theme_styles()

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 12)
        root.setSpacing(8)

        # Header row: Keyframe: N   [|<] [>|]
        hdr_row = QHBoxLayout()
        self._hdr_lbl = QLabel(f"Keyframe:   {self._frame}")
        self._hdr_lbl.setStyleSheet("font-weight: 700; font-size: 12px; background: transparent;")
        hdr_row.addWidget(self._hdr_lbl)
        hdr_row.addStretch()
        if on_jump_prev is not None or on_jump_next is not None:
            prev_btn = QPushButton("◁|")
            prev_btn.setFixedSize(28, 22)
            prev_btn.setToolTip("Previous Keyframe")
            prev_btn.setEnabled(on_jump_prev is not None)
            if on_jump_prev is not None:
                prev_btn.clicked.connect(on_jump_prev)
            next_btn = QPushButton("|▷")
            next_btn.setFixedSize(28, 22)
            next_btn.setToolTip("Next Keyframe")
            next_btn.setEnabled(on_jump_next is not None)
            if on_jump_next is not None:
                next_btn.clicked.connect(on_jump_next)
            hdr_row.addWidget(prev_btn)
            hdr_row.addWidget(next_btn)
        root.addLayout(hdr_row)

        form = QFormLayout()
        form.setSpacing(6)

        self._interp_combo = QComboBox()
        for mode, lbl in MOHO_INTERPOLATION_ITEMS:
            self._interp_combo.addItem(lbl, mode)
            if mode in INTERPOLATION_TOOLTIPS:
                self._interp_combo.setItemData(
                    self._interp_combo.count() - 1,
                    INTERPOLATION_TOOLTIPS[mode],
                    Qt.ItemDataRole.ToolTipRole,
                )
        self._interp_combo.currentIndexChanged.connect(self._on_interp_changed)
        form.addRow("Interpolation:", self._interp_combo)
        root.addLayout(form)

        # Dynamic section 1: Moho Pro Cycle (Absolute / Relative + Additive)
        self._cycle_box = QWidget()
        c_lay = QVBoxLayout(self._cycle_box)
        c_lay.setContentsMargins(6, 4, 6, 4)
        c_lay.setSpacing(6)

        abs_row = QHBoxLayout()
        self._abs_radio = QRadioButton("Absolute")
        self._abs_spin = QSpinBox()
        self._abs_spin.setRange(0, max(0, self._frame - 1))
        self._abs_spin.setFixedWidth(74)
        abs_row.addWidget(self._abs_radio)
        abs_row.addStretch()
        abs_row.addWidget(self._abs_spin)
        c_lay.addLayout(abs_row)

        rel_row = QHBoxLayout()
        self._rel_radio = QRadioButton("Relative")
        self._rel_spin = QSpinBox()
        self._rel_spin.setRange(1, max(1, self._frame))
        self._rel_spin.setFixedWidth(74)
        rel_row.addWidget(self._rel_radio)
        rel_row.addStretch()
        rel_row.addWidget(self._rel_spin)
        c_lay.addLayout(rel_row)

        self._additive_chk = QCheckBox("Additive cycle")
        c_lay.addWidget(self._additive_chk)
        root.addWidget(self._cycle_box)

        # Dynamic section 2: Bounce / Elastic (Bounce count, Scale, Backwards)
        self._bounce_box = QWidget()
        b_lay = QFormLayout(self._bounce_box)
        b_lay.setContentsMargins(6, 4, 6, 4)
        b_lay.setSpacing(5)
        self._bounce_count_spin = QSpinBox()
        self._bounce_count_spin.setRange(1, 20)
        self._bounce_scale_spin = QDoubleSpinBox()
        self._bounce_scale_spin.setRange(0.05, 2.0)
        self._bounce_scale_spin.setSingleStep(0.05)
        self._bounce_scale_spin.setDecimals(2)
        self._backwards_chk = QCheckBox("Backwards")
        b_lay.addRow("Bounce count", self._bounce_count_spin)
        b_lay.addRow("Scale", self._bounce_scale_spin)
        b_lay.addRow(self._backwards_chk)
        root.addWidget(self._bounce_box)

        # Common bottom controls: Hold duration, Interval, Stagger + Label (Moho Pro layout)
        bot = QFormLayout()
        bot.setSpacing(6)
        hold_row = QHBoxLayout()
        self._hold_spin = QSpinBox()
        self._hold_spin.setRange(0, 1000)
        self._hold_spin.setFixedWidth(68)
        hold_row.addWidget(self._hold_spin)
        hold_row.addWidget(QLabel("(frames)"))
        hold_row.addStretch()
        bot.addRow("Hold duration", hold_row)

        self._interval_spin = QSpinBox()
        self._interval_spin.setRange(1, 24)
        self._interval_spin.setFixedWidth(68)
        bot.addRow("Interval", self._interval_spin)
        root.addLayout(bot)

        # Stagger + Label row (matches Moho Pro bottom row)
        st_lbl_row = QHBoxLayout()
        self._stagger_chk = QCheckBox("Stagger")
        self._stagger_chk.setToolTip("Add alternating stepped tremor across this keyframe span")
        st_lbl_row.addWidget(self._stagger_chk)
        st_lbl_row.addSpacing(8)
        st_lbl_row.addWidget(QLabel("Label"))
        self._label_combo = QComboBox()
        for lname, lhex in KEYFRAME_LABEL_COLORS:
            self._label_combo.addItem(lname, lhex)
        lbl_idx = self._label_combo.findData(current_label_color)
        if lbl_idx >= 0:
            self._label_combo.setCurrentIndex(lbl_idx)
        self._label_combo.currentIndexChanged.connect(self._on_label_combo_changed)
        st_lbl_row.addWidget(self._label_combo, 1)
        root.addLayout(st_lbl_row)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        root.addWidget(close_btn)

        # Wire live updates with Moho Pro Absolute <-> Relative cross-sync
        self._abs_radio.toggled.connect(self._apply_to_keyframes)
        self._rel_radio.toggled.connect(self._apply_to_keyframes)
        self._abs_spin.valueChanged.connect(self._on_abs_spin_changed)
        self._rel_spin.valueChanged.connect(self._on_rel_spin_changed)
        self._additive_chk.toggled.connect(self._apply_to_keyframes)
        self._bounce_count_spin.valueChanged.connect(self._apply_to_keyframes)
        self._bounce_scale_spin.valueChanged.connect(self._apply_to_keyframes)
        self._backwards_chk.toggled.connect(self._apply_to_keyframes)
        self._hold_spin.valueChanged.connect(self._apply_to_keyframes)
        self._interval_spin.valueChanged.connect(self._apply_to_keyframes)
        self._stagger_chk.toggled.connect(self._apply_to_keyframes)

        self._load_from_first()

    def _on_abs_spin_changed(self, val: int) -> None:
        if self._syncing:
            return
        self._syncing = True
        self._abs_radio.setChecked(True)
        self._rel_spin.setValue(max(1, self._frame - int(val)))
        self._syncing = False
        self._apply_to_keyframes()

    def _on_rel_spin_changed(self, val: int) -> None:
        if self._syncing:
            return
        self._syncing = True
        self._rel_radio.setChecked(True)
        self._abs_spin.setValue(max(0, self._frame - int(val)))
        self._syncing = False
        self._apply_to_keyframes()

    def _on_label_combo_changed(self, _idx: int) -> None:
        if self._syncing or self._on_label_changed is None:
            return
        color_hex = str(self._label_combo.currentData() or "")
        self._on_label_changed(color_hex)

    def _load_from_first(self) -> None:
        self._syncing = True
        kf = self._keyframes[0] if self._keyframes else Keyframe(self._frame, 0.0)
        idx = self._interp_combo.findData(kf.interpolation)
        self._interp_combo.setCurrentIndex(idx if idx >= 0 else 0)
        is_abs = getattr(kf, "cycle_mode", "absolute") == "absolute"
        self._abs_radio.setChecked(is_abs)
        self._rel_radio.setChecked(not is_abs)
        target = int(getattr(kf, "cycle_target", 0))
        if is_abs:
            clamped_abs = max(0, min(max(0, self._frame - 1), target))
            self._abs_spin.setValue(clamped_abs)
            self._rel_spin.setValue(max(1, self._frame - clamped_abs))
        else:
            clamped_rel = max(1, min(max(1, self._frame), target))
            self._rel_spin.setValue(clamped_rel)
            self._abs_spin.setValue(max(0, self._frame - clamped_rel))
        self._additive_chk.setChecked(bool(getattr(kf, "cycle_additive", False)))
        self._bounce_count_spin.setValue(int(getattr(kf, "bounce_count", 4)))
        self._bounce_scale_spin.setValue(float(getattr(kf, "bounce_scale", 0.50)))
        self._backwards_chk.setChecked(bool(getattr(kf, "backwards", False)))
        self._hold_spin.setValue(int(getattr(kf, "hold_duration", 0)))
        self._interval_spin.setValue(int(getattr(kf, "interval", 1)))
        self._stagger_chk.setChecked(bool(getattr(kf, "stagger", False)))
        self._syncing = False
        self._update_dynamic_visibility()

    def _update_dynamic_visibility(self) -> None:
        mode = self._interp_combo.currentData()
        self._cycle_box.setVisible(mode == InterpolationType.CYCLE)
        self._bounce_box.setVisible(mode in (InterpolationType.BOUNCE, InterpolationType.ELASTIC))
        self.adjustSize()

    def _on_interp_changed(self, _idx: int) -> None:
        self._update_dynamic_visibility()
        self._apply_to_keyframes()

    def _apply_to_keyframes(self) -> None:
        if self._syncing:
            return
        mode = self._interp_combo.currentData()
        is_abs = self._abs_radio.isChecked()
        target = self._abs_spin.value() if is_abs else self._rel_spin.value()
        for kf in self._keyframes:
            if isinstance(mode, InterpolationType):
                kf.interpolation = mode
            kf.cycle_mode = "absolute" if is_abs else "relative"
            kf.cycle_target = int(target)
            kf.cycle_additive = self._additive_chk.isChecked()
            kf.bounce_count = self._bounce_count_spin.value()
            kf.bounce_scale = self._bounce_scale_spin.value()
            kf.backwards = self._backwards_chk.isChecked()
            kf.hold_duration = self._hold_spin.value()
            kf.interval = self._interval_spin.value()
            kf.stagger = self._stagger_chk.isChecked()
        if self._on_changed is not None:
            self._on_changed()

    def apply_theme_styles(self) -> None:
        self.setStyleSheet(_keyframe_dialog_style())
