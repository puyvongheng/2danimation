"""Reusable Slider + Value Label / MathSpinBox row components.

Eliminates duplicated _make_slider / _wrap_slider boilerplate across dialogs
(ColorFxDialog, LightDialog, LayerSettingsDialog, AudioVisualizerDialog, etc.).
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSlider, QWidget

from src.ui.components.spinner import MathSpinBox


class LabeledSliderRow(QWidget):
    """Horizontal QSlider paired with a right-aligned value QLabel."""

    value_changed = Signal(int)

    def __init__(
        self,
        lo: int,
        hi: int,
        val: int = 0,
        *,
        suffix: str = "",
        on_change: Callable[[int], None] | None = None,
        label_width: int = 42,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._suffix = suffix
        self._on_change = on_change
        self._syncing = False

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(lo, hi)
        self.slider.setValue(val)
        self.label = QLabel(f"{val}{suffix}")
        self.label.setFixedWidth(label_width)
        self.label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.slider.valueChanged.connect(self._handle_change)
        lay.addWidget(self.slider, 1)
        lay.addWidget(self.label)

    def _handle_change(self, v: int) -> None:
        self.label.setText(f"{v}{self._suffix}")
        if not self._syncing:
            self.value_changed.emit(v)
            if self._on_change is not None:
                self._on_change(v)

    def set_value_silent(self, v: int) -> None:
        self._syncing = True
        self.slider.setValue(v)
        self.label.setText(f"{v}{self._suffix}")
        self._syncing = False

    def value(self) -> int:
        return int(self.slider.value())


class SliderSpinRow(QWidget):
    """Horizontal QSlider paired with a MathSpinBox (supports higher spinbox max than slider)."""

    value_changed = Signal(int)

    def __init__(
        self,
        lo: int,
        slider_hi: int,
        val: int = 0,
        *,
        spin_hi: int | None = None,
        suffix: str = "",
        spin_width: int = 72,
        on_change: Callable[[int], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._lo = lo
        self._slider_hi = slider_hi
        self._on_change = on_change
        self._syncing = False

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(lo, slider_hi)
        self.slider.setValue(max(lo, min(slider_hi, val)))

        self.spin = MathSpinBox()
        self.spin.setRange(lo, spin_hi if spin_hi is not None else slider_hi)
        if suffix:
            self.spin.setSuffix(suffix)
        self.spin.setFixedWidth(spin_width)
        self.spin.setValue(val)

        self.slider.valueChanged.connect(self._on_slider)
        self.spin.valueChanged.connect(self._on_spin)
        lay.addWidget(self.slider, 1)
        lay.addWidget(self.spin)

    def _on_slider(self, v: int) -> None:
        if self._syncing:
            return
        self._syncing = True
        self.spin.setValue(v)
        self._syncing = False
        self.value_changed.emit(v)
        if self._on_change is not None:
            self._on_change(v)

    def _on_spin(self, v: int) -> None:
        if self._syncing:
            return
        self._syncing = True
        self.slider.setValue(max(self._lo, min(self._slider_hi, int(v))))
        self._syncing = False
        self.value_changed.emit(int(v))
        if self._on_change is not None:
            self._on_change(int(v))

    def set_value_silent(self, v: int) -> None:
        self._syncing = True
        self.slider.setValue(max(self._lo, min(self._slider_hi, int(v))))
        self.spin.setValue(int(v))
        self._syncing = False

    def value(self) -> int:
        return int(self.spin.value())
