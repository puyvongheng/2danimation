from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)
from src.ui.components.spinner import MathSpinBox as QSpinBox

from src.core.interpolation.evaluator import evaluate_layer_transform, evaluate_track
from src.core.model.layers import BoneLayer, ImageLayer, Layer, SwitchLayer
from src.core.model.types import InterpolationType
from src.engine.audio import generate_auto_lipsync
from src.engine.renderer import _render_layer
from src.state.studio_state import StudioState
from src.ui.modern_icons import make_studio_icon


def _child_local_bounds(child: Layer) -> tuple[float, float, float, float] | None:
    if isinstance(child, ImageLayer) and child.width > 0 and child.height > 0:
        return (0.0, 0.0, float(child.width), float(child.height))
    pts = [(pt.pos.x, pt.pos.y) for vp in getattr(child, "paths", []) for pt in vp.points]
    if pts:
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return (min(xs), min(ys), max(xs), max(ys))
    return None


def _draw_fitted_switch_child(p: QPainter, child: Layer, frame: float, w: float, h: float, center: bool = True, doc_w: float = 1280.0, doc_h: float = 720.0) -> None:
    tf = evaluate_layer_transform(child, frame)
    b = _child_local_bounds(child)
    if center and b is not None:
        min_x, min_y, max_x, max_y = b
        sx = abs(float(tf.scale_x)) if abs(tf.scale_x) > 1e-4 else 1.0
        sy = abs(float(tf.scale_y)) if abs(tf.scale_y) > 1e-4 else 1.0
        bw = max(8.0, (max_x - min_x) * sx)
        bh = max(8.0, (max_y - min_y) * sy)
        sc = min((w * 0.78) / bw, (h * 0.78) / bh)
        cx_w = float(tf.x) + (min_x + max_x) * 0.5 * float(tf.scale_x)
        cy_w = float(tf.y) + (min_y + max_y) * 0.5 * float(tf.scale_y)
        p.translate(w * 0.5, h * 0.5)
        p.scale(sc, sc)
        p.translate(-cx_w, -cy_w)
    elif not center:
        sc = min(w / max(1.0, doc_w), h / max(1.0, doc_h))
        p.translate((w - doc_w * sc) * 0.5, (h - doc_h * sc) * 0.5)
        p.scale(sc, sc)
    else:
        p.translate(w * 0.5 - float(tf.x), h * 0.5 - float(tf.y))
    _render_layer(p, child, frame, show_bones=False)


def _render_switch_child_icon(child: Layer) -> QIcon:
    from src.ui.theme import is_light_mode
    sz = 72
    img = QImage(sz, sz, QImage.Format.Format_RGBA8888)
    img.fill(QColor("#F1F5F9" if is_light_mode() else "#232730"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    _draw_fitted_switch_child(p, child, 0.0, float(sz), float(sz), center=True)
    p.end()
    return QIcon(QPixmap.fromImage(img))


class SwitchSelectionDialog(QDialog):
    """Floating Moho-style Switch Selection Window for visual Lip-Sync and Pose Switching."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self.setWindowTitle("Switch Selection Window (Lip-Sync & Poses)")
        self.resize(390, 510)

        layout = QVBoxLayout(self)
        char_row = QHBoxLayout()
        char_row.addWidget(QLabel("Character:"))
        self._char_combo = QComboBox()
        self._char_combo.currentIndexChanged.connect(lambda _i: self._populate_switches_for_char())
        char_row.addWidget(self._char_combo, 1)
        layout.addLayout(char_row)

        top_row = QHBoxLayout()
        top_row.addWidget(QLabel("Switch Layer:"))
        self._switch_combo = QComboBox()
        self._switch_combo.currentIndexChanged.connect(lambda _i: self._populate_children())
        top_row.addWidget(self._switch_combo, 1)
        layout.addLayout(top_row)

        # Moho Switch Selection Preview + Scrubber Slider
        self._preview_lbl = QLabel()
        self._preview_lbl.setMinimumHeight(140)
        self._preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.apply_theme_styles()
        layout.addWidget(self._preview_lbl)

        self._active_name_lbl = QLabel("—")
        self._active_name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._active_name_lbl.setStyleSheet("font-weight: bold; padding: 2px;")
        layout.addWidget(self._active_name_lbl)

        self._scrubber = QSlider(Qt.Orientation.Horizontal)
        self._scrubber.setTickPosition(QSlider.TickPosition.TicksBelow)
        self._scrubber.setTickInterval(1)
        self._scrubber.valueChanged.connect(self._on_scrubber_changed)
        layout.addWidget(self._scrubber)

        prev_ctrl = QHBoxLayout()
        self._center_preview_chk = QCheckBox("Center Preview")
        self._center_preview_chk.setChecked(True)
        self._center_preview_chk.toggled.connect(lambda _c: self._highlight_active())
        prev_ctrl.addWidget(self._center_preview_chk)
        prev_ctrl.addStretch()
        clear_btn = QPushButton("Clear")
        clear_btn.setIcon(make_studio_icon("trash", size=13))
        clear_btn.setIconSize(QSize(13, 13))
        clear_btn.setToolTip("Clear Switch keyframe at current frame")
        clear_btn.clicked.connect(self._clear_switch_at_frame)
        prev_ctrl.addWidget(clear_btn)
        layout.addLayout(prev_ctrl)

        self._list = QListWidget()
        self._list.setViewMode(QListWidget.ViewMode.IconMode)
        self._list.setIconSize(QSize(64, 64))
        self._list.setMinimumHeight(112)
        self._list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self._list.setSpacing(8)
        self._list.itemClicked.connect(self._on_child_clicked)
        layout.addWidget(self._list, 1)

        adv_row = QHBoxLayout()
        self._auto_adv_chk = QCheckBox("Auto-advance")
        self._auto_adv_chk.setChecked(True)
        self._step_spin = QSpinBox()
        self._step_spin.setRange(1, 24)
        self._step_spin.setValue(2)
        adv_row.addWidget(self._auto_adv_chk)
        adv_row.addWidget(QLabel("Frames:"))
        adv_row.addWidget(self._step_spin)
        adv_row.addStretch()
        layout.addLayout(adv_row)

        voice_row = QHBoxLayout()
        voice_row.addWidget(QLabel("Voice Layer:"))
        self._voice_combo = QComboBox()
        voice_row.addWidget(self._voice_combo, 1)
        layout.addLayout(voice_row)

        btn_row = QHBoxLayout()
        auto_btn = QPushButton("Auto Lip-Sync from Audio")
        auto_btn.setIcon(make_studio_icon("mic", size=14))
        auto_btn.setIconSize(QSize(14, 14))
        auto_btn.clicked.connect(self._run_auto_lipsync)
        btn_row.addWidget(auto_btn)

        close_btn = QPushButton("Close")
        close_btn.setIcon(make_studio_icon("close", size=14))
        close_btn.setIconSize(QSize(14, 14))
        close_btn.clicked.connect(self.close)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

        self._state.selection_changed.connect(self.refresh_switches)
        self._state.document_changed.connect(self.refresh_switches)
        self._state.frame_changed.connect(lambda _f: self._highlight_active())
        self.refresh_switches()

    def _collect_switches(self, root_items: list[Layer] | None = None) -> list[SwitchLayer]:
        out: list[SwitchLayer] = []

        def _walk(items: list[Layer]) -> None:
            for lyr in items:
                if isinstance(lyr, SwitchLayer):
                    out.append(lyr)
                if lyr.children:
                    _walk(lyr.children)

        _walk(self._state.doc.layers if root_items is None else root_items)
        return out

    def _populate_voices(self) -> None:
        prev_v = self._voice_combo.currentData()
        self._voice_combo.blockSignals(True)
        self._voice_combo.clear()
        for idx, tr in enumerate(getattr(self._state.doc, "audio_tracks", [])):
            lbl = f"{tr.name or 'Audio'} (@ F{int(getattr(tr, 'start_frame', 0))})"
            self._voice_combo.addItem(lbl, ("track", idx))
        self._voice_combo.addItem("Browse WAV / MP3...", ("browse", -1))
        if prev_v is not None:
            vidx = self._voice_combo.findData(prev_v)
            if vidx >= 0:
                self._voice_combo.setCurrentIndex(vidx)
        self._voice_combo.blockSignals(False)

    def refresh_switches(self) -> None:
        self._populate_voices()
        prev_char = self._char_combo.currentData()
        self._char_combo.blockSignals(True)
        self._char_combo.clear()
        self._char_combo.addItem("All Characters / Layers", "")
        for lyr in self._state.doc.layers:
            if getattr(lyr, "children", None) and self._collect_switches(lyr.children):
                self._char_combo.addItem(lyr.name, lyr.id)
        if prev_char:
            cidx = self._char_combo.findData(prev_char)
            if cidx >= 0:
                self._char_combo.setCurrentIndex(cidx)
        self._char_combo.blockSignals(False)
        self._populate_switches_for_char()

    def _populate_switches_for_char(self) -> None:
        prev_id = self._switch_combo.currentData()
        sel = self._state.get_selected_layer()
        if isinstance(sel, SwitchLayer):
            prev_id = sel.id
        elif isinstance(sel, BoneLayer):
            sub_sw = self._collect_switches(sel.children)
            mouth = next(
                (c for c in sub_sw if any(k in c.name.lower() for k in ("mouth", "lip", "មាត់"))),
                None,
            )
            if mouth is not None:
                prev_id = mouth.id

        cid = str(self._char_combo.currentData() or "")
        root_lyr = self._state.doc.find_layer(cid) if cid else None
        sw_list = self._collect_switches(root_lyr.children if root_lyr is not None else None)

        self._switch_combo.blockSignals(True)
        self._switch_combo.clear()
        for sw in sw_list:
            self._switch_combo.addItem(sw.name, sw.id)
        idx = self._switch_combo.findData(prev_id)
        if idx >= 0:
            self._switch_combo.setCurrentIndex(idx)
        self._switch_combo.blockSignals(False)
        self._populate_children()

    def _current_switch(self) -> SwitchLayer | None:
        sid = self._switch_combo.currentData()
        if not sid:
            return None
        lyr = self._state.doc.find_layer(sid)
        return lyr if isinstance(lyr, SwitchLayer) else None

    def _populate_children(self) -> None:
        self._list.clear()
        sw = self._current_switch()
        if sw is None:
            self.setWindowTitle("Switch Selection")
            self._scrubber.setRange(0, 0)
            self._active_name_lbl.setText("—")
            self._preview_lbl.clear()
            return
        self.setWindowTitle(sw.name)
        self._scrubber.blockSignals(True)
        self._scrubber.setRange(0, max(0, len(sw.children) - 1))
        self._scrubber.blockSignals(False)
        for child in sw.children:
            it = QListWidgetItem(_render_switch_child_icon(child), child.name)
            it.setData(Qt.ItemDataRole.UserRole, child.id)
            self._list.addItem(it)
        self._highlight_active()

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        _lt = is_light_mode()
        if hasattr(self, "_preview_lbl"):
            self._preview_lbl.setStyleSheet(
                f"background-color: {'#FFFFFF' if _lt else '#1E2430'}; "
                f"border: 1px solid {'#CBD5E1' if _lt else '#374151'};"
            )
        if hasattr(self, "_list") and hasattr(self, "_switch_combo"):
            self._populate_children()

    def _highlight_active(self) -> None:
        sw = self._current_switch()
        if sw is None or not sw.children:
            return
        active_id = str(evaluate_track(sw.active_child_track, float(self._state.current_frame)))
        active_idx = 0
        active_child = sw.children[0]
        for i in range(self._list.count()):
            it = self._list.item(i)
            if it.data(Qt.ItemDataRole.UserRole) == active_id:
                self._list.setCurrentItem(it)
                active_idx = i
                active_child = sw.children[i]
                break
        self._scrubber.blockSignals(True)
        self._scrubber.setValue(active_idx)
        self._scrubber.blockSignals(False)
        self._active_name_lbl.setText(active_child.name)
        self._update_large_preview(active_child)

    def _update_large_preview(self, child: Layer) -> None:
        from src.ui.theme import is_light_mode
        w, h = 240, 136
        img = QImage(w, h, QImage.Format.Format_RGBA8888)
        img.fill(QColor("#F1F5F9" if is_light_mode() else "#1E2430"))
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        frame = float(self._state.current_frame)
        _draw_fitted_switch_child(
            p,
            child,
            frame,
            float(w),
            float(h),
            center=self._center_preview_chk.isChecked(),
            doc_w=float(self._state.doc.width),
            doc_h=float(self._state.doc.height),
        )
        p.end()
        self._preview_lbl.setPixmap(QPixmap.fromImage(img))

    def _on_scrubber_changed(self, idx: int) -> None:
        sw = self._current_switch()
        if sw is None or not (0 <= idx < len(sw.children)):
            return
        cid = sw.children[idx].id
        own_tx = self._state.begin_undo_transaction("Switch Child")
        sw.active_child_track.set_keyframe(self._state.current_frame, cid, InterpolationType.STEP)
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()
        self._highlight_active()

    def _clear_switch_at_frame(self) -> None:
        sw = self._current_switch()
        if sw is None:
            return
        cf = self._state.current_frame
        own_tx = self._state.begin_undo_transaction("Clear Switch Keyframe")
        sw.active_child_track.keyframes = [k for k in sw.active_child_track.keyframes if k.frame != cf]
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()
        self._highlight_active()

    def _on_child_clicked(self, item: QListWidgetItem) -> None:
        sw = self._current_switch()
        if sw is None:
            return
        cid = str(item.data(Qt.ItemDataRole.UserRole) or "")
        own_tx = self._state.begin_undo_transaction("Switch Child")
        sw.active_child_track.set_keyframe(self._state.current_frame, cid, InterpolationType.STEP)
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()
        if self._auto_adv_chk.isChecked():
            self._state.set_frame(self._state.current_frame + self._step_spin.value())

    def _run_auto_lipsync(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        from src.engine.audio import extract_wav_peaks
        sw = self._current_switch()
        if sw is None:
            QMessageBox.warning(self, "Auto Lip-Sync", "Please select a SwitchLayer first.")
            return
        vdata = self._voice_combo.currentData()
        peaks: list[float] = []
        start_f = 0
        if isinstance(vdata, tuple) and vdata[0] == "track":
            idx = int(vdata[1])
            tracks = getattr(self._state.doc, "audio_tracks", [])
            if 0 <= idx < len(tracks):
                tr = tracks[idx]
                sw.lipsync_audio_id = tr.id
                start_f = max(0, int(getattr(tr, "start_frame", 0)))
                peaks = list(getattr(tr, "waveform_peaks", []) or [])
                if not peaks and getattr(tr, "file_path", ""):
                    peaks = extract_wav_peaks(tr.file_path, fps=max(1, self._state.doc.fps))
        else:
            path, _ = QFileDialog.getOpenFileName(self, "Select Audio (WAV / MP3)", "", "Audio (*.wav *.mp3 *.m4a *.ogg)")
            if not path:
                return
            peaks = extract_wav_peaks(path, fps=max(1, self._state.doc.fps))
            start_f = max(0, int(self._state.current_frame))
        if not peaks:
            QMessageBox.warning(self, "Auto Lip-Sync", "No audio waveform data found in the selected Voice Layer.")
            return
        self._state.begin_undo_transaction("Auto Lip-Sync")
        cnt = generate_auto_lipsync(peaks, sw, threshold=0.12, start_frame=start_f, clear_existing=True)
        self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()
        self._state.document_changed.emit()
        self._highlight_active()
        QMessageBox.information(self, "Auto Lip-Sync", f"Generated {cnt} lip-sync keyframes on '{sw.name}'.")


class AutoLipSyncDialog(QDialog):
    """Picker dialog for Multi-Voice & Multi-Character Auto Lip-Sync."""

    def __init__(self, state: StudioState, default_switch: SwitchLayer | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self.setWindowTitle("Auto Lip-Sync (Character -> Mouth & Voice)")
        self.setMinimumWidth(360)
        lay = QVBoxLayout(self)

        lay.addWidget(QLabel("1. Select Voice / Audio Layer:"))
        self.voice_cb = QComboBox()
        for idx, tr in enumerate(getattr(state.doc, "audio_tracks", [])):
            self.voice_cb.addItem(f"{tr.name or 'Audio'} (@ F{int(getattr(tr, 'start_frame', 0))})", ("track", idx))
        self.voice_cb.addItem("Browse WAV / MP3...", ("browse", -1))
        lay.addWidget(self.voice_cb)

        lay.addWidget(QLabel("2. Select Character:"))
        self.char_cb = QComboBox()
        self.char_cb.addItem("All Characters / Layers", "")
        for lyr in state.doc.layers:
            if getattr(lyr, "children", None) and self._switches_under(lyr.children):
                self.char_cb.addItem(lyr.name, lyr.id)
        lay.addWidget(self.char_cb)

        lay.addWidget(QLabel("3. Select Mouth Switch Layer:"))
        self.switch_cb = QComboBox()
        lay.addWidget(self.switch_cb)

        self.char_cb.currentIndexChanged.connect(lambda _i: self._refresh_mouths())
        self._refresh_mouths(default_switch.id if default_switch is not None else None)

        btns = QHBoxLayout()
        btns.addStretch()
        run_btn = QPushButton("Generate Lip-Sync")
        run_btn.setIcon(make_studio_icon("mic", size=14))
        run_btn.setIconSize(QSize(14, 14))
        run_btn.clicked.connect(self._apply)
        can_btn = QPushButton("Cancel")
        can_btn.setIcon(make_studio_icon("close", size=14))
        can_btn.setIconSize(QSize(14, 14))
        can_btn.clicked.connect(self.reject)
        btns.addWidget(run_btn)
        btns.addWidget(can_btn)
        lay.addLayout(btns)

    def _switches_under(self, items: list[Layer]) -> list[SwitchLayer]:
        out: list[SwitchLayer] = []
        for it in items:
            if isinstance(it, SwitchLayer):
                out.append(it)
            if getattr(it, "children", None):
                out.extend(self._switches_under(it.children))
        return out

    def _refresh_mouths(self, select_id: str | None = None) -> None:
        cid = str(self.char_cb.currentData() or "")
        root_lyr = self._state.doc.find_layer(cid) if cid else None
        sw_list = self._switches_under(root_lyr.children if root_lyr is not None else self._state.doc.layers)
        self.switch_cb.clear()
        for sw in sw_list:
            self.switch_cb.addItem(sw.name, sw.id)
        if select_id:
            idx = self.switch_cb.findData(select_id)
            if idx >= 0:
                self.switch_cb.setCurrentIndex(idx)

    def _apply(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        from src.engine.audio import extract_wav_peaks
        sid = str(self.switch_cb.currentData() or "")
        sw = self._state.doc.find_layer(sid) if sid else None
        if not isinstance(sw, SwitchLayer):
            return
        vdata = self.voice_cb.currentData()
        peaks: list[float] = []
        start_f = 0
        if isinstance(vdata, tuple) and vdata[0] == "track":
            idx = int(vdata[1])
            tracks = getattr(self._state.doc, "audio_tracks", [])
            if 0 <= idx < len(tracks):
                tr = tracks[idx]
                sw.lipsync_audio_id = tr.id
                start_f = max(0, int(getattr(tr, "start_frame", 0)))
                peaks = list(getattr(tr, "waveform_peaks", []) or [])
                if not peaks and getattr(tr, "file_path", ""):
                    peaks = extract_wav_peaks(tr.file_path, fps=max(1, self._state.doc.fps))
        else:
            path, _ = QFileDialog.getOpenFileName(self, "Select Audio (WAV / MP3)", "", "Audio (*.wav *.mp3 *.m4a *.ogg)")
            if not path:
                return
            peaks = extract_wav_peaks(path, fps=max(1, self._state.doc.fps))
            start_f = max(0, int(self._state.current_frame))
        if not peaks:
            return
        self._state.begin_undo_transaction("Auto Lip-Sync")
        generate_auto_lipsync(peaks, sw, threshold=0.12, start_frame=start_f, clear_existing=True)
        self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()
        self._state.document_changed.emit()
        self.accept()
