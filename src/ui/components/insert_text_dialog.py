from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFontDatabase
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from src.core.math.vec2 import Vec2
from src.core.model.layers import GroupLayer, TextLayer, VectorLayer
from src.core.model.shapes import ShapeStyle, VectorPath, VectorPoint, make_ellipse_path, make_rectangle_path
from src.state.studio_state import StudioState


class InsertTextDialog(QDialog):
    """Moho Pro style Insert Text & Word Balloon dialog with live artboard preview."""

    BALLOON_TYPES = (
        "<none>",
        "Speech Oval",
        "Rounded Speech",
        "Thought Cloud",
        "Shout Burst",
        "Caption Box",
    )

    def __init__(
        self,
        state: StudioState,
        pos: Vec2 | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._state = state
        self._pos = pos or Vec2(state.doc.width * 0.5, state.doc.height * 0.45)
        self._fill_color = QColor("#FFFFFF")
        self._grad_end_color = QColor("#38BDF8")
        self._stroke_color = QColor("#1A1A2E")
        self._balloon_fill = QColor("#FFFFFF")
        self._balloon_stroke = QColor("#000000")
        self._preview_layer: TextLayer | None = None

        self.setWindowTitle("Insert Text")
        self.setMinimumSize(460, 650)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 10)
        root.setSpacing(8)

        banner = QLabel("Text is previewed on the artboard while this window is selected")
        banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        from src.ui.theme import is_light_mode
        banner.setStyleSheet(f"color: {'#475569' if is_light_mode() else '#B8BFC9'}; font-size: 11px;")
        root.addWidget(banner)

        from PySide6.QtCore import QSize
        from src.ui.modern_icons import make_studio_icon
        gal_row = QHBoxLayout()
        st_gal_btn = QPushButton("Video Text Styles (18)...")
        st_gal_btn.setIcon(make_studio_icon("fx_sparkles", size=13))
        st_gal_btn.setIconSize(QSize(13, 13))
        st_gal_btn.clicked.connect(lambda: self._open_styles_gallery(0))
        mo_gal_btn = QPushButton("Pop-In Motions (12)...")
        mo_gal_btn.setIcon(make_studio_icon("bolt", size=13))
        mo_gal_btn.setIconSize(QSize(13, 13))
        mo_gal_btn.clicked.connect(lambda: self._open_styles_gallery(1))
        gal_row.addWidget(st_gal_btn)
        gal_row.addWidget(mo_gal_btn)
        root.addLayout(gal_row)

        cols = QHBoxLayout()
        cols.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(6)
        right = QVBoxLayout()
        right.setSpacing(6)
        cols.addLayout(left, stretch=1)
        cols.addLayout(right, stretch=1)
        root.addLayout(cols, stretch=1)

        # --- Left Column: Text & Styling ---
        left.addWidget(QLabel("Enter text:"))
        self._text_edit = QPlainTextEdit("សួស្តី!")
        self._text_edit.setFixedHeight(78)
        self._text_edit.textChanged.connect(self._update_preview)
        left.addWidget(self._text_edit)

        style_grid = QGridLayout()
        style_grid.setSpacing(4)
        self._style1_cb = QComboBox()
        self._style2_cb = QComboBox()
        for cb in (self._style1_cb, self._style2_cb):
            cb.addItem("<None>", "")
            for sname in getattr(state.doc, "saved_styles", {}) or {}:
                cb.addItem(str(sname), str(sname))
        style_grid.addWidget(QLabel("Style 1"), 0, 0)
        style_grid.addWidget(self._style1_cb, 0, 1)
        style_grid.addWidget(QLabel("Style 2"), 1, 0)
        style_grid.addWidget(self._style2_cb, 1, 1)
        left.addLayout(style_grid)

        fill_row = QHBoxLayout()
        self._fill_chk = QCheckBox("Fill")
        self._fill_chk.setChecked(True)
        self._fill_btn = self._make_swatch(self._fill_color, lambda c: self._set_color("_fill_color", self._fill_btn, c))
        self._grad_chk = QCheckBox("Gradient")
        self._grad_chk.setChecked(False)
        self._grad_btn = self._make_swatch(self._grad_end_color, lambda c: self._set_color("_grad_end_color", self._grad_btn, c))
        self._grad_chk.toggled.connect(self._update_preview)
        fill_row.addWidget(self._fill_chk)
        fill_row.addWidget(self._fill_btn)
        fill_row.addSpacing(8)
        fill_row.addWidget(self._grad_chk)
        fill_row.addWidget(self._grad_btn)
        fill_row.addStretch()
        left.addLayout(fill_row)

        stroke_row = QHBoxLayout()
        self._stroke_chk = QCheckBox("Stroke")
        self._stroke_chk.setChecked(False)
        self._stroke_btn = self._make_swatch(self._stroke_color, lambda c: self._set_color("_stroke_color", self._stroke_btn, c))
        self._stroke_w = QDoubleSpinBox()
        self._stroke_w.setRange(0.0, 40.0)
        self._stroke_w.setValue(2.96)
        self._stroke_w.setFixedWidth(62)
        self._stroke_w.setEnabled(False)
        self._stroke_chk.toggled.connect(self._stroke_w.setEnabled)
        self._stroke_chk.toggled.connect(self._update_preview)
        self._fill_chk.toggled.connect(self._update_preview)
        self._stroke_w.valueChanged.connect(self._update_preview)
        stroke_row.addWidget(self._stroke_chk)
        stroke_row.addWidget(self._stroke_btn)
        stroke_row.addWidget(QLabel("Width"))
        stroke_row.addWidget(self._stroke_w)
        left.addLayout(stroke_row)

        just_row = QHBoxLayout()
        just_row.addWidget(QLabel("Justification"))
        self._just_cb = QComboBox()
        self._just_cb.addItems(["Left", "Center", "Right"])
        self._just_cb.setCurrentText("Center")
        self._just_cb.currentTextChanged.connect(self._update_preview)
        just_row.addWidget(self._just_cb)
        left.addLayout(just_row)

        shape_row = QHBoxLayout()
        self._one_shape_chk = QCheckBox("Create one shape")
        self._one_shape_chk.setChecked(True)
        self._text_layer_chk = QCheckBox("Create text layer")
        self._text_layer_chk.setChecked(True)
        shape_row.addWidget(self._one_shape_chk)
        shape_row.addWidget(self._text_layer_chk)
        left.addLayout(shape_row)

        self._scale_spin = self._add_slider_row(left, "Scale", 5, 300, 31, "%")
        self._leading_spin = self._add_slider_row(left, "Leading", -50, 200, 0, "%")
        self._kerning_spin = self._add_slider_row(left, "Kerning", -50, 200, 0, "%")

        left.addWidget(QLabel("Select word balloon type:"))
        self._balloon_cb = QComboBox()
        self._balloon_cb.addItems(list(self.BALLOON_TYPES))
        self._balloon_list = QListWidget()
        self._balloon_list.setFixedHeight(96)
        for bt in self.BALLOON_TYPES:
            self._balloon_list.addItem(QListWidgetItem(bt))
        self._balloon_list.setCurrentRow(0)
        self._balloon_cb.currentIndexChanged.connect(self._balloon_list.setCurrentRow)
        self._balloon_list.currentRowChanged.connect(self._balloon_cb.setCurrentIndex)
        self._balloon_cb.currentIndexChanged.connect(self._sync_balloon_enabled)
        left.addWidget(self._balloon_cb)
        left.addWidget(self._balloon_list)

        # --- Right Column: Font Picker & Balloon Settings ---
        right.addWidget(QLabel("Select font:"))
        self._font_search = QLineEdit()
        self._font_search.setPlaceholderText("Search font (e.g. Limon, Khmer, Arial)...")
        self._font_search.textChanged.connect(self._filter_fonts)
        right.addWidget(self._font_search)

        self._font_list = QListWidget()
        self._all_fonts = sorted(set(QFontDatabase.families()))
        self._filter_fonts("")
        self._font_list.currentTextChanged.connect(lambda _t: self._update_preview())
        right.addWidget(self._font_list, stretch=1)

        right.addWidget(QLabel("Balloon settings:"))
        bf_row = QHBoxLayout()
        self._b_fill_chk = QCheckBox("Custom fill")
        self._b_fill_chk.setChecked(True)
        self._b_fill_btn = self._make_swatch(self._balloon_fill, lambda c: self._set_color("_balloon_fill", self._b_fill_btn, c))
        bf_row.addWidget(self._b_fill_chk)
        bf_row.addWidget(self._b_fill_btn)
        right.addLayout(bf_row)

        bs_row = QHBoxLayout()
        self._b_stroke_chk = QCheckBox("Custom stroke")
        self._b_stroke_chk.setChecked(True)
        self._b_stroke_btn = self._make_swatch(self._balloon_stroke, lambda c: self._set_color("_balloon_stroke", self._b_stroke_btn, c))
        bs_row.addWidget(self._b_stroke_chk)
        bs_row.addWidget(self._b_stroke_btn)
        right.addLayout(bs_row)

        bw_row = QHBoxLayout()
        bw_row.addWidget(QLabel("Stroke Width"))
        self._b_stroke_w = QDoubleSpinBox()
        self._b_stroke_w.setRange(0.0, 40.0)
        self._b_stroke_w.setValue(2.96)
        self._b_stroke_w.setFixedWidth(68)
        bw_row.addWidget(self._b_stroke_w)
        right.addLayout(bw_row)

        right.addWidget(QLabel("Size relative to text:"))
        self._b_size_spin = self._add_slider_row(right, "", 80, 250, 105, "%")

        flip_row = QHBoxLayout()
        self._flip_v_chk = QCheckBox("Flip vertical")
        self._flip_h_chk = QCheckBox("Flip horizontal")
        flip_row.addWidget(self._flip_v_chk)
        flip_row.addWidget(self._flip_h_chk)
        right.addLayout(flip_row)

        self._constrain_chk = QCheckBox("Constrain proportions")
        self._constrain_chk.setChecked(True)
        right.addWidget(self._constrain_chk)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self._on_accept)
        btns.rejected.connect(self._on_reject)
        root.addWidget(btns)

        self._balloon_widgets = [
            self._b_fill_chk,
            self._b_fill_btn,
            self._b_stroke_chk,
            self._b_stroke_btn,
            self._b_stroke_w,
            self._b_size_spin,
            self._flip_v_chk,
            self._flip_h_chk,
            self._constrain_chk,
        ]
        self._sync_balloon_enabled()
        self._create_preview_layer()
        self._update_preview()

    def _make_swatch(self, color: QColor, cb) -> QPushButton:
        btn = QPushButton()
        btn.setFixedSize(22, 20)
        btn.setStyleSheet(f"background-color: {color.name()}; border: 1px solid #555;")
        def _pick():
            chosen = QColorDialog.getColor(color, self)
            if chosen.isValid():
                cb(chosen)
        btn.clicked.connect(_pick)
        return btn

    def _set_color(self, attr: str, btn: QPushButton, color: QColor) -> None:
        setattr(self, attr, color)
        btn.setStyleSheet(f"background-color: {color.name()}; border: 1px solid #555;")
        self._update_preview()

    def _add_slider_row(self, layout: QVBoxLayout, label: str, lo: int, hi: int, val: int, suffix: str) -> QSpinBox:
        row = QHBoxLayout()
        if label:
            lbl = QLabel(label)
            lbl.setFixedWidth(54)
            row.addWidget(lbl)
        sl = QSlider(Qt.Orientation.Horizontal)
        sl.setRange(lo, hi)
        sl.setValue(val)
        sp = QSpinBox()
        sp.setRange(lo, hi)
        sp.setValue(val)
        sp.setSuffix(f" {suffix}".rstrip())
        sp.setFixedWidth(64)
        sl.valueChanged.connect(sp.setValue)
        sp.valueChanged.connect(sl.setValue)
        sp.valueChanged.connect(self._update_preview)
        row.addWidget(sl, stretch=1)
        row.addWidget(sp)
        layout.addLayout(row)
        return sp

    def _filter_fonts(self, text: str) -> None:
        q = text.strip().lower()
        cur = self._font_list.currentItem().text() if self._font_list.currentItem() else ""
        self._font_list.blockSignals(True)
        self._font_list.clear()
        for fam in self._all_fonts:
            if not q or q in fam.lower():
                self._font_list.addItem(fam)
        if cur:
            matches = self._font_list.findItems(cur, Qt.MatchFlag.MatchExactly)
            if matches:
                self._font_list.setCurrentItem(matches[0])
        elif self._font_list.count() > 0:
            self._font_list.setCurrentRow(0)
        self._font_list.blockSignals(False)

    def _sync_balloon_enabled(self) -> None:
        has_balloon = self._balloon_cb.currentIndex() > 0
        for w in self._balloon_widgets:
            w.setEnabled(has_balloon)
        self._update_preview()

    def _selected_font(self) -> str:
        it = self._font_list.currentItem()
        return it.text() if it is not None else "Khmer OS"

    def _create_preview_layer(self) -> None:
        lyr = TextLayer(name="Text Preview", text=self._text_edit.toPlainText() or "Text")
        lyr.tracks["x"].default_value = self._pos.x
        lyr.tracks["y"].default_value = self._pos.y
        self._preview_layer = lyr
        self._state.doc.layers.append(lyr)

    def _remove_preview_layer(self) -> None:
        if self._preview_layer is not None and self._preview_layer in self._state.doc.layers:
            self._state.doc.layers.remove(self._preview_layer)
        self._preview_layer = None

    def _update_preview(self) -> None:
        lyr = self._preview_layer
        if lyr is None:
            return
        txt = self._text_edit.toPlainText()
        lyr.text = txt
        lyr.name = f"Text: {(txt.strip() or 'Text')[:16]}"
        lyr.font_family = self._selected_font()
        lyr.font_size = max(10.0, self._scale_spin.value() * 1.5)
        lyr.align = self._just_cb.currentText().lower()
        lyr.text_color = self._fill_color.name() if self._fill_chk.isChecked() else "transparent"
        lyr.gradient_enabled = self._grad_chk.isChecked()
        lyr.gradient_color_end = self._grad_end_color.name()
        lyr.line_spacing = max(0.6, 1.2 + self._leading_spin.value() / 100.0)
        lyr.letter_spacing = self._kerning_spin.value() * 0.25
        lyr.outline_color = self._stroke_color.name()
        lyr.outline_width = self._stroke_w.value() if self._stroke_chk.isChecked() else 0.0
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()

    def _build_balloon_layer(self, text_val: str) -> VectorLayer:
        rel = self._b_size_spin.value() / 100.0
        lines = max(1, len(text_val.splitlines()))
        max_chars = max([len(ln) for ln in text_val.splitlines()] or [4])
        font_sz = max(12.0, self._scale_spin.value() * 1.5)
        bw = max(120.0, max_chars * font_sz * 0.58 * rel)
        bh = max(68.0, lines * font_sz * 1.45 * rel)
        style = ShapeStyle(
            fill_color=self._balloon_fill.name(),
            fill_enabled=self._b_fill_chk.isChecked(),
            stroke_color=self._balloon_stroke.name(),
            stroke_width=self._b_stroke_w.value(),
            stroke_enabled=self._b_stroke_chk.isChecked(),
        )
        btype = self._balloon_cb.currentText()
        if btype == "Caption Box":
            path = make_rectangle_path(-bw * 0.5, -bh * 0.5, bw, bh, style)
        else:
            path = make_ellipse_path(0.0, 0.0, bw * 0.5, bh * 0.5, style)
        sx = -1.0 if self._flip_h_chk.isChecked() else 1.0
        sy = -1.0 if self._flip_v_chk.isChecked() else 1.0
        if btype in ("Speech Oval", "Rounded Speech", "Thought Cloud"):
            tail = VectorPath(
                name="Balloon Tail",
                points=[
                    VectorPoint(pos=Vec2(-14.0 * sx, bh * 0.36 * sy)),
                    VectorPoint(pos=Vec2(-42.0 * sx, (bh * 0.5 + 32.0) * sy)),
                    VectorPoint(pos=Vec2(14.0 * sx, bh * 0.42 * sy)),
                ],
                closed=True,
                style=style,
            )
            paths = [tail, path]
        else:
            paths = [path]
        v_lyr = VectorLayer(name=f"Balloon ({btype})", paths=paths)
        v_lyr.tracks["x"].default_value = self._pos.x
        v_lyr.tracks["y"].default_value = self._pos.y
        return v_lyr

    def _open_styles_gallery(self, initial_tab: int = 0) -> None:
        from src.ui.dialogs.text_styles_dialog import TextStylesDialog
        lyr = self._preview_layer
        dlg = TextStylesDialog(self._state, lyr, self, initial_tab=initial_tab)
        dlg.exec()
        if lyr is not None:
            self._fill_color = QColor(lyr.text_color) if QColor(lyr.text_color).isValid() else self._fill_color
            self._stroke_color = QColor(lyr.outline_color) if QColor(lyr.outline_color).isValid() else self._stroke_color
            self._stroke_chk.setChecked(lyr.outline_width > 0.1)
            self._stroke_w.setValue(max(0.0, lyr.outline_width))
            self._grad_chk.setChecked(bool(getattr(lyr, "gradient_enabled", False)))
            if getattr(lyr, "gradient_color_end", ""):
                self._grad_end_color = QColor(lyr.gradient_color_end)
            self._fill_btn.setStyleSheet(f"background-color: {self._fill_color.name()}; border: 1px solid #555;")
            self._stroke_btn.setStyleSheet(f"background-color: {self._stroke_color.name()}; border: 1px solid #555;")
            self._grad_btn.setStyleSheet(f"background-color: {self._grad_end_color.name()}; border: 1px solid #555;")
            self._state.scene_dirty.emit()

    def _on_accept(self) -> None:
        self._update_preview()
        txt = self._text_edit.toPlainText().strip()
        if not txt:
            self._on_reject()
            return
        lyr = self._preview_layer
        has_balloon = self._balloon_cb.currentIndex() > 0
        # Remove live preview before snapshotting so Ctrl+Z cleanly removes the inserted text/balloon
        self._remove_preview_layer()
        own_tx = self._state.begin_undo_transaction("Insert Text")
        if has_balloon and lyr is not None:
            grp = GroupLayer(name=f"Text & Balloon: {txt[:14]}")
            grp.children.append(self._build_balloon_layer(txt))
            grp.children.append(lyr)
            self._state.doc.layers.append(grp)
            self._state.selected_layer_id = lyr.id
        elif lyr is not None:
            self._state.doc.layers.append(lyr)
            self._state.selected_layer_id = lyr.id
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.document_changed.emit()
        self._state.selection_changed.emit()
        self._state.scene_dirty.emit()
        self.accept()

    def _on_reject(self) -> None:
        self._remove_preview_layer()
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()
        self.reject()

    def closeEvent(self, event) -> None:  # type: ignore[override]
        if self.result() != QDialog.DialogCode.Accepted:
            self._remove_preview_layer()
            self._state.document_changed.emit()
            self._state.scene_dirty.emit()
        super().closeEvent(event)
