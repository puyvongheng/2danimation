"""Math-enabled numeric spinboxes & labeled spinner widgets.

Supports typing arithmetic expressions directly in any spinbox:
  2*2 -> 4, 1920/2 -> 960, 100+50 -> 150, (10+5)*2 -> 30, 24*60 -> 1440

Exports:
  eval_math_expression(text) -> float | None
  MathSpinBox(QSpinBox)
  MathDoubleSpinBox(QDoubleSpinBox)
  LabeledSpinBox
  LabeledDoubleSpinBox
"""
from __future__ import annotations

import ast
import operator
import re

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QValidator
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QSpinBox,
    QWidget,
)

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_ALLOWED_CHARS_RE = re.compile(r"^[0-9+\-*/().%\s=]*$")


def eval_math_expression(text: str) -> float | None:
    """Safely evaluate a basic arithmetic expression (+, -, *, /, //, %, **, parentheses)."""
    cleaned = text.strip().rstrip("=").strip()
    if not cleaned:
        return None
    try:
        tree = ast.parse(cleaned, mode="eval")
    except SyntaxError:
        return None

    def _eval(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
            left = _eval(node.left)
            right = _eval(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise ValueError("Exponent too large")
            return float(_BIN_OPS[type(node.op)](left, right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
            return float(_UNARY_OPS[type(node.op)](_eval(node.operand)))
        raise ValueError(f"Unsupported AST node: {type(node).__name__}")

    try:
        res = _eval(tree)
        if res != res or res in (float("inf"), float("-inf")):  # NaN / Inf guard
            return None
        return res
    except (ZeroDivisionError, ValueError, OverflowError, TypeError):
        return None


def _strip_affixes(text: str, prefix: str, suffix: str) -> str:
    s = text.strip()
    if prefix and s.startswith(prefix):
        s = s[len(prefix):]
    if suffix and s.endswith(suffix):
        s = s[:-len(suffix)]
    return s.strip()


class _ScrubMixin:
    """Moho Pro style horizontal scrub cursor (↔) + click-drag value scrubbing."""

    def _init_scrub(self) -> None:
        self._scrubbing = False
        self._scrub_active = False
        self._scrub_start_x = 0.0
        self._scrub_start_val = 0.0
        self.setCursor(Qt.CursorShape.SizeHorCursor)
        le = self.lineEdit()  # type: ignore[attr-defined]
        if le is not None:
            le.setCursor(Qt.CursorShape.SizeHorCursor)
            le.installEventFilter(self)  # type: ignore[arg-type]

    def eventFilter(self, obj, ev) -> bool:  # type: ignore[override]
        le = self.lineEdit()  # type: ignore[attr-defined]
        if obj is le:
            t = ev.type()
            if t == QEvent.Type.Enter:
                le.setCursor(Qt.CursorShape.SizeHorCursor)
            elif t == QEvent.Type.MouseButtonPress and ev.button() == Qt.MouseButton.LeftButton:
                self._scrubbing = True
                self._scrub_active = False
                self._scrub_start_x = float(ev.globalPosition().x())
                self._scrub_start_val = float(self.value())  # type: ignore[attr-defined]
            elif t == QEvent.Type.MouseMove and self._scrubbing:
                dx = float(ev.globalPosition().x()) - self._scrub_start_x
                if abs(dx) >= 3.0 or self._scrub_active:
                    self._scrub_active = True
                    step = float(self.singleStep())  # type: ignore[attr-defined]
                    sens = max(0.05, step * 0.5)
                    new_v = self._scrub_start_val + dx * sens
                    if isinstance(self, QSpinBox):
                        self.setValue(int(round(new_v)))
                    else:
                        self.setValue(round(new_v, self.decimals()))  # type: ignore[attr-defined]
                    return True
            elif t == QEvent.Type.MouseButtonRelease and self._scrubbing:
                was_active = self._scrub_active
                self._scrubbing = False
                self._scrub_active = False
                if was_active:
                    return True
        return super().eventFilter(obj, ev)  # type: ignore[misc]


class MathSpinBox(_ScrubMixin, QSpinBox):
    """QSpinBox that evaluates arithmetic expressions like `2*2`, `24*60`, `100+50`."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._init_scrub()

    def validate(self, input_str: str, pos: int):  # type: ignore[override]
        body = _strip_affixes(input_str, self.prefix(), self.suffix())
        if not _ALLOWED_CHARS_RE.match(body):
            return (QValidator.State.Invalid, input_str, pos)
        if eval_math_expression(body) is not None:
            return (QValidator.State.Acceptable, input_str, pos)
        return (QValidator.State.Intermediate, input_str, pos)

    def valueFromText(self, text: str) -> int:  # type: ignore[override]
        body = _strip_affixes(text, self.prefix(), self.suffix())
        val = eval_math_expression(body)
        if val is None:
            return self.value()
        return int(round(val))


class MathDoubleSpinBox(_ScrubMixin, QDoubleSpinBox):
    """QDoubleSpinBox that evaluates arithmetic expressions like `1920/2`, `360-45`, `1.5*2`."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._init_scrub()

    def validate(self, input_str: str, pos: int):  # type: ignore[override]
        body = _strip_affixes(input_str, self.prefix(), self.suffix())
        if not _ALLOWED_CHARS_RE.match(body):
            return (QValidator.State.Invalid, input_str, pos)
        if eval_math_expression(body) is not None:
            return (QValidator.State.Acceptable, input_str, pos)
        return (QValidator.State.Intermediate, input_str, pos)

    def valueFromText(self, text: str) -> float:  # type: ignore[override]
        body = _strip_affixes(text, self.prefix(), self.suffix())
        val = eval_math_expression(body)
        if val is None:
            return self.value()
        return float(val)


class LabeledSpinBox(QWidget):
    """Horizontal [label] [MathSpinBox] widget."""

    value_changed = Signal(int)

    def __init__(
        self,
        label: str,
        minimum: int = 0,
        maximum: int = 9999,
        value: int = 0,
        step: int = 1,
        suffix: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        hbox = QHBoxLayout(self)
        hbox.setContentsMargins(0, 0, 0, 0)
        hbox.setSpacing(4)

        self._lbl = QLabel(label)
        self._lbl.setFixedWidth(max(14, len(label) * 7))
        hbox.addWidget(self._lbl)

        self.spin = MathSpinBox()
        self.spin.setMinimum(minimum)
        self.spin.setMaximum(maximum)
        self.spin.setValue(value)
        self.spin.setSingleStep(step)
        if suffix:
            self.spin.setSuffix(suffix)
        self.spin.valueChanged.connect(self.value_changed.emit)
        hbox.addWidget(self.spin)

    @property
    def value(self) -> int:
        return self.spin.value()

    @value.setter
    def value(self, v: int) -> None:
        self.spin.blockSignals(True)
        self.spin.setValue(v)
        self.spin.blockSignals(False)


class LabeledDoubleSpinBox(QWidget):
    """Horizontal [label] [MathDoubleSpinBox] widget."""

    value_changed = Signal(float)

    def __init__(
        self,
        label: str,
        minimum: float = -9999.0,
        maximum: float = 9999.0,
        value: float = 0.0,
        decimals: int = 2,
        step: float = 1.0,
        suffix: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        hbox = QHBoxLayout(self)
        hbox.setContentsMargins(0, 0, 0, 0)
        hbox.setSpacing(4)

        self._lbl = QLabel(label)
        self._lbl.setFixedWidth(max(14, len(label) * 7))
        hbox.addWidget(self._lbl)

        self.spin = MathDoubleSpinBox()
        self.spin.setMinimum(minimum)
        self.spin.setMaximum(maximum)
        self.spin.setValue(value)
        self.spin.setDecimals(decimals)
        self.spin.setSingleStep(step)
        if suffix:
            self.spin.setSuffix(suffix)
        self.spin.valueChanged.connect(self.value_changed.emit)
        hbox.addWidget(self.spin)

    @property
    def value(self) -> float:
        return self.spin.value()

    @value.setter
    def value(self, v: float) -> None:
        self.spin.blockSignals(True)
        self.spin.setValue(v)
        self.spin.blockSignals(False)
