"""Linear/Radial/Conical gradient editor panel for active vector paths."""
from __future__ import annotations

from PySide6.QtCore import QSize
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget
)

from src.core.model.layers import VectorLayer
from src.state.studio_state import StudioState
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox
from src.ui.modern_icons import make_studio_icon


class GradientPanel(QWidget):
    """Illustrator-style Multi-Stop Gradient panel (Linear, Radial Center Circle, Conical)."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        self._preview = QFrame()
        self._preview.setFixedHeight(26)
        root.addWidget(self._preview)

        form = QFormLayout()
        self._type_cb = QComboBox()
        self._type_cb.addItem("Linear (ឆ្វេង ↔ ស្ដាំ)", "linear")
        self._type_cb.addItem("Radial (កណ្ដាលរង្វង់)", "radial")
        self._type_cb.addItem("Conical (វិលជុំវិញ)", "conical")
        self._type_cb.currentIndexChanged.connect(self._on_type_changed)
        form.addRow("Type:", self._type_cb)

        ang_row = QHBoxLayout()
        self._angle_spin = QDoubleSpinBox()
        self._angle_spin.setRange(-360.0, 360.0)
        self._angle_spin.setSingleStep(15.0)
        self._angle_spin.setSuffix("°")
        self._angle_spin.setValue(0.0)
        self._angle_spin.valueChanged.connect(self._on_angle_changed)
        ang_row.addWidget(self._angle_spin, 1)
        for lbl, deg in [("→", 0.0), ("↓", 90.0), ("↘", 45.0)]:
            qb = QPushButton(lbl)
            qb.setFixedWidth(24)
            qb.clicked.connect(lambda _c=False, d=deg: self._angle_spin.setValue(d))
            ang_row.addWidget(qb)
        form.addRow("Angle:", ang_row)

        btn_row = QHBoxLayout()
        self._add_stop_btn = QPushButton("Add Color")
        self._add_stop_btn.setIcon(make_studio_icon("plus", size=13))
        self._add_stop_btn.setIconSize(QSize(13, 13))
        self._add_stop_btn.clicked.connect(self._add_stop)
        self._swap_btn = QPushButton("Reverse")
        self._swap_btn.setIcon(make_studio_icon("flip_h", size=13))
        self._swap_btn.setIconSize(QSize(13, 13))
        self._swap_btn.clicked.connect(self._swap_stops)
        btn_row.addWidget(self._add_stop_btn)
        btn_row.addWidget(self._swap_btn)
        form.addRow("Stops:", btn_row)
        root.addLayout(form)

        self._stops_scroll = QScrollArea()
        self._stops_scroll.setWidgetResizable(True)
        self._stops_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._stops_box = QWidget()
        self._stops_lay = QVBoxLayout(self._stops_box)
        self._stops_lay.setContentsMargins(0, 0, 0, 0)
        self._stops_lay.setSpacing(4)
        self._stops_scroll.setWidget(self._stops_box)
        root.addWidget(self._stops_scroll, 1)

        self._last_stops_sig: tuple | None = None
        self._state.selection_changed.connect(self.refresh)
        self._state.scene_dirty.connect(self.refresh)
        self.refresh()

    def _active_path(self):
        lyr = self._state.get_selected_layer()
        if isinstance(lyr, VectorLayer) and lyr.paths:
            idx = self._state.selected_path_idx
            return lyr.paths[idx] if (idx is not None and 0 <= idx < len(lyr.paths)) else lyr.paths[0]
        return None

    def _ensure_stops(self, vp) -> list[tuple[float, str]]:
        stops = list(getattr(vp.style, "gradient_stops", []) or [])
        if len(stops) < 2:
            stops = [(0.0, vp.style.fill_color), (1.0, vp.style.gradient_color2)]
            vp.style.gradient_stops = list(stops)
        return stops

    def refresh(self) -> None:
        if getattr(self._state, "is_interacting", False):
            return
        vp = self._active_path()
        stops = list(getattr(vp.style, "gradient_stops", []) or []) if vp is not None else []
        if len(stops) < 2:
            c1 = vp.style.fill_color if vp is not None else self._state.active_fill_color
            c2 = vp.style.gradient_color2 if vp is not None else "#1E88E5"
            stops = [(0.0, c1), (1.0, c2)]

        gtype = getattr(vp.style, "gradient_type", "linear") if vp is not None else "linear"
        self._type_cb.blockSignals(True)
        ti = self._type_cb.findData(gtype)
        if ti >= 0:
            self._type_cb.setCurrentIndex(ti)
        self._type_cb.blockSignals(False)

        ang = vp.style.gradient_angle if vp is not None else 0.0
        self._angle_spin.blockSignals(True)
        self._angle_spin.setValue(ang)
        self._angle_spin.blockSignals(False)

        stop_css = ", ".join(f"stop:{max(0.0, min(1.0, float(p))):.3f} {c}" for p, c in sorted(stops, key=lambda s: float(s[0])))
        if gtype == "radial":
            self._preview.setStyleSheet(f"background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5, {stop_css}); border: 1px solid #475569; border-radius: 0px;")
        elif gtype == "conical":
            self._preview.setStyleSheet(f"background: qconicalgradient(cx:0.5, cy:0.5, angle:{ang:.1f}, {stop_css}); border: 1px solid #475569; border-radius: 0px;")
        else:
            self._preview.setStyleSheet(f"background: qlineargradient(x1:0, y1:0, x2:1, y2:0, {stop_css}); border: 1px solid #475569; border-radius: 0px;")

        stops_sig = (id(vp), tuple((round(float(p), 4), str(c)) for p, c in stops))
        if stops_sig == self._last_stops_sig:
            return
        self._last_stops_sig = stops_sig

        while self._stops_lay.count():
            it = self._stops_lay.takeAt(0)
            if it.widget() is not None:
                it.widget().deleteLater()

        for i, (pos, col) in enumerate(stops):
            rw = QWidget()
            rl = QHBoxLayout(rw)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(4)
            cbtn = QPushButton(col)
            cbtn.setFixedHeight(20)
            cbtn.setStyleSheet(f"border-left: 10px solid {col}; font-size: 10px; text-align: left; padding-left: 4px;")
            cbtn.clicked.connect(lambda _c=False, idx=i: self._pick_stop(idx))
            psp = QDoubleSpinBox()
            psp.setRange(0.0, 100.0)
            psp.setSingleStep(5.0)
            psp.setDecimals(0)
            psp.setSuffix("%")
            psp.setFixedWidth(56)
            psp.setValue(round(float(pos) * 100.0))
            psp.valueChanged.connect(lambda v, idx=i: self._set_stop_pos(idx, v / 100.0))
            rl.addWidget(cbtn, 1)
            rl.addWidget(psp)
            if len(stops) > 2:
                rm = QPushButton()
                rm.setIcon(make_studio_icon("trash", size=12))
                rm.setIconSize(QSize(12, 12))
                rm.setToolTip("Remove Stop")
                rm.setFixedSize(22, 20)
                rm.clicked.connect(lambda _c=False, idx=i: self._remove_stop(idx))
                rl.addWidget(rm)
            self._stops_lay.addWidget(rw)
        self._stops_lay.addStretch()

    def _on_type_changed(self) -> None:
        vp = self._active_path()
        if vp is not None:
            own_tx = self._state.begin_undo_transaction("Change Gradient Type")
            vp.style.gradient_type = str(self._type_cb.currentData() or "linear")
            vp.style.gradient_enabled = True
            vp.style.fill_enabled = True
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()
            self.refresh()

    def _on_angle_changed(self, val: float) -> None:
        vp = self._active_path()
        if vp is not None:
            own_tx = self._state.begin_undo_transaction("Change Gradient Angle")
            vp.style.gradient_angle = float(val)
            vp.style.gradient_enabled = True
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()

    def _add_stop(self) -> None:
        vp = self._active_path()
        if vp is None:
            return
        own_tx = self._state.begin_undo_transaction("Add Gradient Stop")
        stops = self._ensure_stops(vp)
        palette = ["#EF4444", "#F59E0B", "#10B981", "#8B5CF6", "#EC4899"]
        new_col = palette[len(stops) % len(palette)]
        stops.append((0.5, new_col))
        stops.sort(key=lambda s: float(s[0]))
        vp.style.gradient_stops = stops
        vp.style.gradient_enabled = True
        vp.style.fill_enabled = True
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()
        self.refresh()

    def _remove_stop(self, idx: int) -> None:
        vp = self._active_path()
        if vp is None:
            return
        stops = self._ensure_stops(vp)
        if len(stops) > 2 and 0 <= idx < len(stops):
            own_tx = self._state.begin_undo_transaction("Remove Gradient Stop")
            stops.pop(idx)
            vp.style.gradient_stops = stops
            vp.style.fill_color = stops[0][1]
            vp.style.gradient_color2 = stops[-1][1]
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()
            self.refresh()

    def _set_stop_pos(self, idx: int, pos: float) -> None:
        vp = self._active_path()
        if vp is None:
            return
        stops = self._ensure_stops(vp)
        if 0 <= idx < len(stops):
            own_tx = self._state.begin_undo_transaction("Move Gradient Stop")
            stops[idx] = (max(0.0, min(1.0, float(pos))), stops[idx][1])
            vp.style.gradient_stops = stops
            vp.style.gradient_enabled = True
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()
            self.refresh()

    def _pick_stop(self, idx: int) -> None:
        vp = self._active_path()
        if vp is None:
            return
        stops = self._ensure_stops(vp)
        if not (0 <= idx < len(stops)):
            return
        from src.ui.components.color_widget import pick_color_with_alpha
        hx = pick_color_with_alpha(stops[idx][1], self, f"Gradient Stop {idx + 1}")
        if hx is not None:
            own_tx = self._state.begin_undo_transaction("Change Gradient Stop Color")
            stops[idx] = (stops[idx][0], hx)
            vp.style.gradient_stops = stops
            vp.style.fill_color = stops[0][1]
            vp.style.gradient_color2 = stops[-1][1]
            vp.style.gradient_enabled = True
            vp.style.fill_enabled = True
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()
            self.refresh()

    def _swap_stops(self) -> None:
        vp = self._active_path()
        if vp is not None:
            own_tx = self._state.begin_undo_transaction("Reverse Gradient Stops")
            stops = self._ensure_stops(vp)
            vp.style.gradient_stops = [(1.0 - float(p), c) for p, c in reversed(stops)]
            vp.style.fill_color = vp.style.gradient_stops[0][1]
            vp.style.gradient_color2 = vp.style.gradient_stops[-1][1]
            vp.style.gradient_enabled = True
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()
            self.refresh()
