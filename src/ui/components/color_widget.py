"""Adobe Illustrator-style Fill/Stroke overlapping color widget."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QMimeData, QPoint, QRect, Qt
from PySide6.QtGui import QColor, QDrag, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QColorDialog, QWidget

from src.state.studio_state import StudioState


def color_to_hex(col: QColor) -> str:
    """Return #RRGGBB when opaque, or #AARRGGBB when transparent (alpha < 255)."""
    return col.name(QColor.NameFormat.HexArgb) if col.alpha() < 255 else col.name()


def pick_color_with_alpha(
    initial: str | QColor,
    parent: QWidget | None = None,
    title: str = "Select Color",
    on_gradient: Callable[[], None] | None = None,
) -> str | None:
    """Open Color Dialog with explicit Transparency slider, Transparent preset, and optional Gradient switch."""
    from PySide6.QtWidgets import (
        QDialog,
        QHBoxLayout,
        QLabel,
        QPushButton,
        QSlider,
        QVBoxLayout,
    )

    init_c = initial if isinstance(initial, QColor) else QColor(initial)
    if not init_c.isValid():
        init_c = QColor("#38BDF8")

    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    root = QVBoxLayout(dlg)
    root.setContentsMargins(8, 8, 8, 8)
    root.setSpacing(6)

    cd = QColorDialog(init_c, dlg)
    cd.setWindowFlags(Qt.WindowType.Widget)
    cd.setOption(QColorDialog.ColorDialogOption.DontUseNativeDialog, True)
    cd.setOption(QColorDialog.ColorDialogOption.ShowAlphaChannel, True)
    cd.setOption(QColorDialog.ColorDialogOption.NoButtons, True)
    cd.setVisible(True)
    root.addWidget(cd, 1)

    alpha_row = QHBoxLayout()
    alpha_row.addWidget(QLabel("Opacity / Transparency:"))
    alpha_sl = QSlider(Qt.Orientation.Horizontal)
    alpha_sl.setRange(0, 100)
    alpha_sl.setValue(int(round(init_c.alpha() * 100 / 255.0)))
    alpha_lbl = QLabel(f"{alpha_sl.value()}%")
    alpha_lbl.setFixedWidth(38)

    trans_btn = QPushButton("Transparent (0%)")
    trans_btn.setToolTip("Set color to 100% Transparent (Alpha = 0)")

    def _sync_slider_from_cd(col: QColor) -> None:
        pct = int(round(col.alpha() * 100 / 255.0))
        alpha_sl.blockSignals(True)
        alpha_sl.setValue(pct)
        alpha_sl.blockSignals(False)
        alpha_lbl.setText(f"{pct}%")

    def _on_sl_changed(pct: int) -> None:
        c = cd.currentColor()
        c.setAlpha(int(round(pct * 255.0 / 100.0)))
        cd.blockSignals(True)
        cd.setCurrentColor(c)
        cd.blockSignals(False)
        alpha_lbl.setText(f"{pct}%")

    def _set_transparent() -> None:
        alpha_sl.setValue(0)
        _on_sl_changed(0)

    cd.currentColorChanged.connect(_sync_slider_from_cd)
    alpha_sl.valueChanged.connect(_on_sl_changed)
    trans_btn.clicked.connect(_set_transparent)

    alpha_row.addWidget(alpha_sl, 1)
    alpha_row.addWidget(alpha_lbl)
    alpha_row.addWidget(trans_btn)
    root.addLayout(alpha_row)

    btn_row = QHBoxLayout()
    switched_gradient = [False]
    if on_gradient is not None:
        grad_btn = QPushButton("Gradient Color...")
        grad_btn.setToolTip("Switch to Gradient Fill and edit Gradient colors")
        def _go_grad() -> None:
            switched_gradient[0] = True
            dlg.reject()
            on_gradient()
        grad_btn.clicked.connect(_go_grad)
        btn_row.addWidget(grad_btn)
    btn_row.addStretch(1)
    ok_btn = QPushButton("OK")
    ok_btn.setDefault(True)
    ok_btn.clicked.connect(dlg.accept)
    cancel_btn = QPushButton("Cancel")
    cancel_btn.clicked.connect(dlg.reject)
    btn_row.addWidget(ok_btn)
    btn_row.addWidget(cancel_btn)
    root.addLayout(btn_row)

    if dlg.exec() != QDialog.DialogCode.Accepted or switched_gradient[0]:
        return None
    col = cd.currentColor()
    if not col.isValid():
        return None
    return color_to_hex(col)


def _draw_checkerboard(p: QPainter, r: QRect, cell: int = 4) -> None:
    p.save()
    p.setClipRect(r)
    c1, c2 = QColor("#e2e8f0"), QColor("#94a3b8")
    for y in range(r.top(), r.bottom() + 1, cell):
        for x in range(r.left(), r.right() + 1, cell):
            col = c1 if (((x - r.left()) // cell + (y - r.top()) // cell) % 2 == 0) else c2
            p.fillRect(QRect(x, y, cell, cell), col)
    p.restore()


class IllustratorColorWidget(QWidget):
    """Adobe Illustrator-style Fill/Stroke overlapping color widget + Swap/Default + Color/Gradient/None bar."""

    _FILL_RECT = QRect(6, 4, 26, 26)
    _STROKE_RECT = QRect(22, 18, 26, 26)
    _SWAP_RECT = QRect(36, 3, 16, 14)
    _DEFAULT_RECT = QRect(6, 33, 14, 14)
    _MODE_COLOR_RECT = QRect(5, 51, 16, 13)
    _MODE_GRAD_RECT = QRect(24, 51, 16, 13)
    _MODE_NONE_RECT = QRect(43, 51, 16, 13)

    def __init__(
        self,
        state: StudioState,
        on_sync: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._state = state
        self._on_sync = on_sync or (lambda: None)
        self._active_target = "fill"
        self._press_pos: QPoint | None = None
        self._drag_target: str | None = None
        self.setFixedSize(64, 68)
        self.setToolTip(
            "Illustrator Color Tools:\n"
            "• Click Fill/Stroke square to focus or pick color (Drag onto shape)\n"
            "• Top-right ⇄: Swap Fill & Stroke\n"
            "• Bottom-left □■: Default White Fill / Black Stroke\n"
            "• Bottom bar: Solid Color | Gradient | None"
        )
        self._state.scene_dirty.connect(self.update)
        self._state.selection_changed.connect(self.update)

    def _selection_style_info(self) -> dict:
        """Return active fill/stroke mode, colors, and gradient stops from selected shape or state."""
        from src.core.model.layers import VectorLayer
        fill_col = self._state.active_fill_color
        stroke_col = self._state.active_stroke_color
        fill_mode = getattr(self._state, "active_fill_mode", "solid")
        stroke_mode = getattr(self._state, "active_stroke_mode", "solid")
        grad_end = "#1E293B"
        grad_stops: list[tuple[float, str]] = []
        lyr = self._state.get_selected_layer()
        if isinstance(lyr, VectorLayer) and lyr.paths:
            idx = self._state.selected_path_idx
            vp = lyr.paths[idx] if (idx is not None and 0 <= idx < len(lyr.paths)) else lyr.paths[0]
            st = vp.style
            fill_col = st.fill_color
            stroke_col = st.stroke_color
            grad_end = getattr(st, "gradient_color2", "#1E293B") or "#1E293B"
            grad_stops = list(getattr(st, "gradient_stops", []) or [])
            if not st.fill_enabled:
                fill_mode = "none"
            elif st.gradient_enabled:
                fill_mode = "gradient"
            else:
                fill_mode = "solid"
            stroke_mode = "solid" if st.stroke_enabled else "none"
        return {
            "fill_mode": fill_mode,
            "stroke_mode": stroke_mode,
            "fill_color": fill_col,
            "stroke_color": stroke_col,
            "grad_end": grad_end,
            "grad_stops": grad_stops,
        }

    def _build_preview_gradient(self, r: QRect, info: dict) -> QLinearGradient:
        grad = QLinearGradient(r.left(), r.center().y(), r.right(), r.center().y())
        stops = info.get("grad_stops") or []
        if len(stops) >= 2:
            for pos, hx in stops:
                grad.setColorAt(max(0.0, min(1.0, float(pos))), QColor(hx))
        else:
            grad.setColorAt(0.0, QColor(info["fill_color"]))
            grad.setColorAt(1.0, QColor(info["grad_end"]))
        return grad

    def _draw_none_box(self, p: QPainter, r: QRect) -> None:
        p.fillRect(r, QColor("#ffffff"))
        p.setPen(QPen(QColor("#e53935"), 2.0))
        p.drawLine(r.bottomLeft() + QPoint(2, -2), r.topRight() + QPoint(-2, 2))
        p.setPen(QPen(QColor("#555555"), 1.0))
        p.drawRect(r)

    def _draw_fill_box(self, p: QPainter, info: dict) -> None:
        r = self._FILL_RECT
        fmode = info["fill_mode"]
        if fmode == "none":
            self._draw_none_box(p, r)
        elif fmode == "gradient":
            _draw_checkerboard(p, r)
            p.fillRect(r, self._build_preview_gradient(r, info))
        else:
            col = QColor(info["fill_color"])
            if col.alpha() < 255:
                _draw_checkerboard(p, r)
            p.fillRect(r, col)
        from src.ui.theme import is_light_mode
        _lt = is_light_mode()
        active_bdr = QColor("#0F172A" if _lt else "#ffffff")
        idle_bdr = QColor("#64748b" if _lt else "#6b7280")
        border = active_bdr if self._active_target == "fill" else idle_bdr
        p.setPen(QPen(border, 1.5))
        p.drawRect(r)

    def _draw_stroke_box(self, p: QPainter, info: dict) -> None:
        from src.ui.theme import is_light_mode
        _lt = is_light_mode()
        r = self._STROKE_RECT
        if info["stroke_mode"] != "none":
            col = QColor(info["stroke_color"])
            if col.alpha() < 255:
                _draw_checkerboard(p, r)
            p.fillRect(r, col)
            inner = r.adjusted(6, 6, -6, -6)
            p.fillRect(inner, QColor("#E8ECF1" if _lt else "#252830"))
            p.setPen(QPen(QColor("#64748b" if _lt else "#6b7280"), 1.0))
            p.drawRect(inner)
        else:
            self._draw_none_box(p, r)
        active_bdr = QColor("#0F172A" if _lt else "#ffffff")
        idle_bdr = QColor("#64748b" if _lt else "#6b7280")
        border = active_bdr if self._active_target == "stroke" else idle_bdr
        p.setPen(QPen(border, 1.5))
        p.drawRect(r)

    def paintEvent(self, event) -> None:
        from src.ui.theme import is_light_mode
        _lt = is_light_mode()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        info = self._selection_style_info()

        if self._active_target == "stroke":
            self._draw_fill_box(p, info)
            self._draw_stroke_box(p, info)
        else:
            self._draw_stroke_box(p, info)
            self._draw_fill_box(p, info)

        # Swap curved arrow (top-right)
        p.setPen(QPen(QColor("#334155" if _lt else "#cbd5e1"), 1.4))
        p.drawArc(37, 5, 10, 10, 0 * 16, 135 * 16)
        p.drawLine(37, 6, 40, 4)
        p.drawLine(37, 6, 39, 9)
        p.drawLine(47, 10, 44, 12)
        p.drawLine(47, 10, 48, 7)

        # Default white/black mini squares (bottom-left)
        p.fillRect(11, 37, 8, 8, QColor("#000000"))
        p.setPen(QPen(QColor("#475569" if _lt else "#cbd5e1"), 1.0))
        p.drawRect(11, 37, 8, 8)
        p.fillRect(7, 33, 8, 8, QColor("#ffffff"))
        p.setPen(QPen(QColor("#333333"), 1.0))
        p.drawRect(7, 33, 8, 8)

        # Bottom 3-mode bar: Solid Color | Gradient | None
        active_mode = info["stroke_mode"] if self._active_target == "stroke" else info["fill_mode"]
        cur_col = QColor(info["stroke_color"] if self._active_target == "stroke" else info["fill_color"])
        if cur_col.alpha() < 255:
            _draw_checkerboard(p, self._MODE_COLOR_RECT, cell=3)
        p.fillRect(self._MODE_COLOR_RECT, cur_col)
        p.setPen(QPen(QColor("#38BDF8") if active_mode == "solid" else QColor("#94a3b8"), 1.4 if active_mode == "solid" else 1.0))
        p.drawRect(self._MODE_COLOR_RECT)

        grad = self._build_preview_gradient(self._MODE_GRAD_RECT, info)
        p.fillRect(self._MODE_GRAD_RECT, grad)
        p.setPen(QPen(QColor("#38BDF8") if active_mode == "gradient" else QColor("#94a3b8"), 1.4 if active_mode == "gradient" else 1.0))
        p.drawRect(self._MODE_GRAD_RECT)

        self._draw_none_box(p, self._MODE_NONE_RECT)
        if active_mode == "none":
            p.setPen(QPen(QColor("#38BDF8"), 1.4))
            p.drawRect(self._MODE_NONE_RECT)
        p.end()

    def _hit_fill_or_stroke(self, pos: QPoint) -> str | None:
        if self._active_target == "stroke":
            if self._STROKE_RECT.contains(pos):
                return "stroke"
            if self._FILL_RECT.contains(pos):
                return "fill"
        else:
            if self._FILL_RECT.contains(pos):
                return "fill"
            if self._STROKE_RECT.contains(pos):
                return "stroke"
        return None

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return
        pos = event.position().toPoint()
        self._press_pos = pos
        self._drag_target = self._hit_fill_or_stroke(pos)
        if self._SWAP_RECT.contains(pos):
            self._state.swap_fill_and_stroke()
            self._on_sync()
            self.update()
        elif self._DEFAULT_RECT.contains(pos):
            self._state.reset_default_colors()
            self._on_sync()
            self.update()
        elif self._MODE_COLOR_RECT.contains(pos):
            self._state.set_color_mode_on_selection("solid", self._active_target)
            self._on_sync()
        elif self._MODE_GRAD_RECT.contains(pos):
            was_grad = (self._selection_style_info().get("fill_mode") == "gradient")
            self._active_target = "fill"
            self._state.set_color_mode_on_selection("gradient", "fill")
            self._on_sync()
            self.update()
            if was_grad:
                self._open_gradient_editor()
        elif self._MODE_NONE_RECT.contains(pos):
            self._state.set_color_mode_on_selection("none", self._active_target)
            self._on_sync()
        elif self._drag_target is not None:
            if self._active_target == self._drag_target:
                self._pick_target_color(self._drag_target)
            else:
                self._active_target = self._drag_target
                self.update()

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            hit = self._hit_fill_or_stroke(event.position().toPoint())
            if hit is not None:
                self._active_target = hit
                self._pick_target_color(hit)

    def mouseMoveEvent(self, event) -> None:
        if (
            self._press_pos is not None
            and self._drag_target is not None
            and (event.buttons() & Qt.MouseButton.LeftButton)
            and (event.position().toPoint() - self._press_pos).manhattanLength() >= QApplication.startDragDistance()
        ):
            hex_col = (
                self._state.active_stroke_color
                if self._drag_target == "stroke"
                else self._state.active_fill_color
            )
            mime = QMimeData()
            mime.setData("application/x-color-hex", hex_col.encode("utf-8"))
            mime.setText(hex_col)
            drag = QDrag(self)
            drag.setMimeData(mime)
            pm = QPixmap(18, 18)
            pm.fill(QColor(hex_col))
            drag.setPixmap(pm)
            self._press_pos = None
            drag.exec(Qt.DropAction.CopyAction)
            return
        super().mouseMoveEvent(event)

    def _open_gradient_editor(self) -> None:
        from src.core.model.layers import VectorLayer
        from src.core.model.types import ShapeStyle
        from src.ui.components.style_dialogs import EffectSettingsDialog

        self._active_target = "fill"
        self._state.set_color_mode_on_selection("gradient", "fill")
        lyr = self._state.get_selected_layer()
        st: ShapeStyle | None = None
        if isinstance(lyr, VectorLayer) and lyr.paths:
            pidx = self._state.selected_path_idx
            vp = lyr.paths[pidx] if (pidx is not None and 0 <= pidx < len(lyr.paths)) else lyr.paths[-1]
            st = vp.style
        if st is None:
            st = ShapeStyle(
                fill_color=self._state.active_fill_color,
                stroke_color=self._state.active_stroke_color,
                gradient_enabled=True,
                gradient_color2=getattr(self._state, "active_gradient_color2", "#1E88E5"),
            )
        dlg = EffectSettingsDialog("gradient", st, self._state, self)
        if dlg.exec():
            self._state.active_fill_color = st.fill_color
            self._state.active_gradient_color2 = st.gradient_color2
            self._state.scene_dirty.emit()
        self._on_sync()
        self.update()

    def _pick_target_color(self, target: str) -> None:
        info = self._selection_style_info()
        if target == "fill" and info.get("fill_mode") == "gradient":
            self._open_gradient_editor()
            return
        cur = info["stroke_color"] if target == "stroke" else info["fill_color"]
        hx = pick_color_with_alpha(
            cur,
            self,
            f"{target.title()} Color",
            on_gradient=self._open_gradient_editor if target == "fill" else None,
        )
        if hx is not None:
            self._state.apply_color_to_selection(hx, target=target)
            self._on_sync()
            self.update()
