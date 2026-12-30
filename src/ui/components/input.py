"""Reusable input components: SearchInput, TextInputRow, SliderSpinInput, plus MathSpinBox exports."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QSlider, QWidget

from src.ui.components.spinner import (
    LabeledDoubleSpinBox,
    LabeledSpinBox,
    MathDoubleSpinBox,
    MathSpinBox,
    eval_math_expression,
)


class SearchInput(QLineEdit):
    """Search box with built-in clear button and consistent styling."""

    def __init__(self, placeholder: str = "Search...", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setClearButtonEnabled(True)


class TextInputRow(QWidget):
    """Horizontal [Label] [QLineEdit] input row."""

    text_changed = Signal(str)

    def __init__(
        self,
        label: str,
        value: str = "",
        placeholder: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self._lbl = QLabel(label)
        row.addWidget(self._lbl)
        self.edit = QLineEdit(value)
        if placeholder:
            self.edit.setPlaceholderText(placeholder)
        self.edit.textChanged.connect(self.text_changed.emit)
        row.addWidget(self.edit, stretch=1)

    @property
    def text(self) -> str:
        return self.edit.text()

    @text.setter
    def text(self, val: str) -> None:
        self.edit.blockSignals(True)
        self.edit.setText(val)
        self.edit.blockSignals(False)


class SliderSpinInput(QWidget):
    """Synced QSlider + MathDoubleSpinBox for opacity, strength, blur, etc."""

    value_changed = Signal(float)

    def __init__(
        self,
        label: str = "",
        minimum: float = 0.0,
        maximum: float = 100.0,
        value: float = 0.0,
        decimals: int = 2,
        suffix: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._scale = 10 ** min(2, decimals)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        if label:
            row.addWidget(QLabel(label))

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(int(round(minimum * self._scale)), int(round(maximum * self._scale)))
        self.slider.setValue(int(round(value * self._scale)))
        row.addWidget(self.slider, stretch=1)

        self.spin = MathDoubleSpinBox()
        self.spin.setRange(minimum, maximum)
        self.spin.setDecimals(decimals)
        self.spin.setValue(value)
        if suffix:
            self.spin.setSuffix(suffix)
        row.addWidget(self.spin)

        self.slider.valueChanged.connect(self._on_slider)
        self.spin.valueChanged.connect(self._on_spin)

    def _on_slider(self, iv: int) -> None:
        fv = iv / self._scale
        self.spin.blockSignals(True)
        self.spin.setValue(fv)
        self.spin.blockSignals(False)
        self.value_changed.emit(fv)

    def _on_spin(self, fv: float) -> None:
        self.slider.blockSignals(True)
        self.slider.setValue(int(round(fv * self._scale)))
        self.slider.blockSignals(False)
        self.value_changed.emit(fv)

    def set_value(self, val: float) -> None:
        self.spin.blockSignals(True)
        self.slider.blockSignals(True)
        self.spin.setValue(val)
        self.slider.setValue(int(round(val * self._scale)))
        self.spin.blockSignals(False)
        self.slider.blockSignals(False)


__all__ = [
    "SearchInput",
    "TextInputRow",
    "SliderSpinInput",
    "MathSpinBox",
    "MathDoubleSpinBox",
    "LabeledSpinBox",
    "LabeledDoubleSpinBox",
    "eval_math_expression",
]
