from __future__ import annotations

import uuid
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox, MathSpinBox as QSpinBox

from src.core.model.layers import BoneLayer, GroupLayer, Layer, SwitchLayer
from src.core.model.types import AudioTrack
from src.core.serialization.project_io import load_srt_subtitles
from src.engine.audio import extract_wav_peaks, generate_auto_lipsync
from src.engine.translator import TRANSLATE_LANGUAGES, translate_text
from src.engine.tts import TTS_VOICES, synthesize_tts_to_wav
from src.state.studio_state import StudioState


def _format_srt_time(frame: int, fps: int) -> str:
    total_ms = int(round(max(0.0, frame / max(1, fps)) * 1000.0))
    total_s, ms = divmod(total_ms, 1000)
    hrs, rem = divmod(total_s, 3600)
    mins, secs = divmod(rem, 60)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def _find_mouth_switch(layer: Layer | None) -> SwitchLayer | None:
    if layer is None:
        return None
    if isinstance(layer, SwitchLayer):
        return layer
    for child in layer.children:
        if isinstance(child, SwitchLayer) and any(k in child.name.lower() for k in ("mouth", "lip", "មាត់")):
            return child
    for child in layer.children:
        found = _find_mouth_switch(child)
        if found is not None:
            return found
    return None


def _format_mmss(frame: int, fps: int) -> str:
    sec_total = max(0.0, frame / max(1, fps))
    mins = int(sec_total // 60)
    secs = sec_total % 60.0
    return f"{mins:02d}:{secs:04.1f}"


class SRTPanel(QWidget):
    """SRT / CC Subtitle Editor with per-cue Character selection and TTS Voice generation."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._syncing = False
        self._cue_status: dict[int, str] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        top = QHBoxLayout()
        add_btn = QPushButton("+ Cue")
        add_btn.clicked.connect(self._add_cue)
        del_btn = QPushButton("- Del")
        del_btn.clicked.connect(self._delete_cue)
        imp_btn = QPushButton("Import .srt")
        imp_btn.clicked.connect(self._import_srt)
        exp_btn = QPushButton("Export .srt")
        exp_btn.clicked.connect(self._export_srt)
        gen_all_btn = QPushButton("Gen All Voices")
        gen_all_btn.setToolTip("Generate TTS Voice clips + Auto Lip-Sync for all SRT cues")
        gen_all_btn.clicked.connect(self.generate_all_voices)
        self._follow_voice_chk = QCheckBox("Follow Voice")
        self._follow_voice_chk.setChecked(True)
        self._follow_voice_chk.setToolTip("Auto-sync Start/End frames & sequential cue timing to generated voice duration")
        for b in (add_btn, del_btn, imp_btn, exp_btn, gen_all_btn, self._follow_voice_chk):
            top.addWidget(b)
        layout.addLayout(top)

        tr_bar = QHBoxLayout()
        from PySide6.QtWidgets import QLabel
        tr_bar.addWidget(QLabel("Translate:"))
        self._src_lang_cb = QComboBox()
        self._dst_lang_cb = QComboBox()
        for lname, lcode in TRANSLATE_LANGUAGES.items():
            self._src_lang_cb.addItem(lname, lcode)
            if lcode != "auto":
                self._dst_lang_cb.addItem(lname, lcode)
        self._src_lang_cb.setCurrentIndex(0)
        km_i = self._dst_lang_cb.findData("km")
        if km_i >= 0:
            self._dst_lang_cb.setCurrentIndex(km_i)
        tr_bar.addWidget(self._src_lang_cb)
        tr_bar.addWidget(QLabel("→"))
        tr_bar.addWidget(self._dst_lang_cb)
        from src.ui.modern_icons import make_studio_icon
        trans_btn = QPushButton("Translate All")
        trans_btn.setIcon(make_studio_icon("globe", size=13))
        trans_btn.setIconSize(QSize(13, 13))
        trans_btn.setToolTip("Translate all SRT / CC lines to the target language (Movie / Story Translator)")
        trans_btn.clicked.connect(self.translate_all_cues)
        tr_bar.addWidget(trans_btn)
        tr_bar.addStretch()
        layout.addLayout(tr_bar)

        self._gen_progress = QProgressBar()
        self._gen_progress.setFixedHeight(16)
        self._gen_progress.setVisible(False)
        self._gen_progress.setFormat("Generating %v/%m (%p%)")
        layout.addWidget(self._gen_progress)

        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels(["Start", "End", "Time", "Character", "Switch", "Voice", "SRT / CC Text", "Status", "Gen"])
        hdr = self.table.horizontalHeader()
        for col_i in (0, 1, 2, 3, 4, 5, 7, 8):
            hdr.setSectionResizeMode(col_i, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        self.table.itemChanged.connect(self._on_item_changed)
        self.table.cellClicked.connect(self._on_cell_clicked)
        layout.addWidget(self.table)

        self._state.document_changed.connect(self.refresh)
        self.refresh()

    def _collect_characters(self) -> list[tuple[str, str]]:
        chars: list[tuple[str, str]] = [("(None)", "")]
        for lyr in self._state.doc.layers:
            if isinstance(lyr, (BoneLayer, GroupLayer, SwitchLayer)):
                chars.append((lyr.name, lyr.id))
        return chars

    def _collect_switches_for_character(self, char_id: str) -> list[tuple[str, str]]:
        switches: list[tuple[str, str]] = []
        root = self._state.doc.find_layer(char_id) if char_id else None
        roots = [root] if root is not None else list(self._state.doc.layers)

        def _walk(items: list) -> None:
            for lyr in items:
                if isinstance(lyr, SwitchLayer):
                    switches.append((lyr.name, lyr.id))
                if getattr(lyr, "children", None):
                    _walk(lyr.children)

        _walk(roots)
        return switches

    def _populate_switch_combo(self, sw_cb: QComboBox, row_idx: int, char_id: str) -> None:
        sw_cb.blockSignals(True)
        sw_cb.clear()
        switches = self._collect_switches_for_character(char_id)
        if not switches:
            sw_cb.addItem("(No Switch)", "")
        else:
            for sname, sid in switches:
                sw_cb.addItem(sname, sid)
            sub_sw = getattr(self._state.doc, "subtitle_switches", {})
            cur_sw = sub_sw.get(row_idx, "")
            si = sw_cb.findData(cur_sw)
            if si < 0:
                mouth_idx = next(
                    (i for i, (sn, _) in enumerate(switches) if any(k in sn.lower() for k in ("mouth", "lip", "មាត់"))),
                    0,
                )
                si = mouth_idx
                sub_sw[row_idx] = switches[si][1]
            sw_cb.setCurrentIndex(si)
        sw_cb.blockSignals(False)

    def refresh(self) -> None:
        self._syncing = True
        self.table.setUpdatesEnabled(False)
        self.table.blockSignals(True)
        doc = self._state.doc
        fps = max(1, int(doc.fps))
        audio_map = {t.id: t for t in doc.audio_tracks}
        chars = self._collect_characters()
        self.table.setRowCount(len(doc.subtitles))
        for row_idx, (sf, ef, txt) in enumerate(doc.subtitles):
            self.table.setItem(row_idx, 0, QTableWidgetItem(str(sf)))
            self.table.setItem(row_idx, 1, QTableWidgetItem(str(ef)))

            dur_s = max(0.0, (ef - sf) / float(fps))
            time_item = QTableWidgetItem(f"{_format_mmss(sf, fps)} - {_format_mmss(ef, fps)} ({dur_s:.1f}s)")
            time_item.setFlags(time_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row_idx, 2, time_item)

            char_cb = QComboBox()
            for cname, cid in chars:
                char_cb.addItem(cname, cid)
            cur_char = doc.subtitle_speakers.get(row_idx, "")
            ci = char_cb.findData(cur_char)
            if ci >= 0:
                char_cb.setCurrentIndex(ci)
            char_cb.currentIndexChanged.connect(
                lambda _i, r=row_idx, cb=char_cb: self._set_cue_speaker(r, str(cb.currentData() or ""))
            )
            self.table.setCellWidget(row_idx, 3, char_cb)

            sw_cb = QComboBox()
            sw_cb.setToolTip("Select Switch Layer (Mouth / Eye / Foot...) for this character")
            self._populate_switch_combo(sw_cb, row_idx, cur_char)
            sw_cb.currentIndexChanged.connect(
                lambda _i, r=row_idx, cb=sw_cb: self._set_cue_switch(r, str(cb.currentData() or ""))
            )
            self.table.setCellWidget(row_idx, 4, sw_cb)

            voice_cb = QComboBox()
            for vlabel, vid in TTS_VOICES.items():
                voice_cb.addItem(vlabel.split(" ")[0], vid)
            cur_voice = doc.subtitle_voices.get(row_idx, next(iter(TTS_VOICES.values())))
            vi = voice_cb.findData(cur_voice)
            if vi >= 0:
                voice_cb.setCurrentIndex(vi)
            voice_cb.currentIndexChanged.connect(
                lambda _i, r=row_idx, cb=voice_cb: self._set_cue_voice(r, str(cb.currentData() or ""))
            )
            self.table.setCellWidget(row_idx, 5, voice_cb)

            self.table.setItem(row_idx, 6, QTableWidgetItem(txt))

            tr_a = audio_map.get(f"srt_{row_idx}")
            st_txt = self._cue_status.get(row_idx)
            if st_txt is None:
                if tr_a is not None and tr_a.waveform_peaks:
                    st_txt = f"✅ {len(tr_a.waveform_peaks) / float(fps):.1f}s"
                else:
                    st_txt = "⏳ Pending"
            st_item = QTableWidgetItem(st_txt)
            st_item.setFlags(st_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row_idx, 7, st_item)

            from src.ui.modern_icons import make_studio_icon
            gen_btn = QPushButton()
            gen_btn.setIcon(make_studio_icon("volume", size=13))
            gen_btn.setIconSize(QSize(13, 13))
            gen_btn.setToolTip("Generate Voice & Lip-Sync for this cue")
            gen_btn.clicked.connect(lambda _c, r=row_idx: self.generate_voice_for_cue(r))
            self.table.setCellWidget(row_idx, 8, gen_btn)
        self.table.blockSignals(False)
        self.table.setUpdatesEnabled(True)
        self._syncing = False

    def _on_cell_clicked(self, row: int, _col: int) -> None:
        if 0 <= row < len(self._state.doc.subtitles):
            self._state.set_frame(self._state.doc.subtitles[row][0])

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._syncing:
            return
        r = item.row()
        if not (0 <= r < len(self._state.doc.subtitles)):
            return
        col = item.column()
        sf, ef, txt = self._state.doc.subtitles[r]
        if col == 0 and item.text().strip().isdigit():
            sf = max(0, int(item.text().strip()))
            ef = max(sf + 1, ef)
        elif col == 1 and item.text().strip().isdigit():
            ef = max(sf + 1, int(item.text().strip()))
        elif col == 6:
            txt = item.text()
        else:
            return
        before = self._state.snapshot_subtitles()
        self._state.doc.subtitles[r] = (sf, ef, txt)
        self._state.push_subtitles_undo(before, "Edit Subtitle Cue")
        fps = max(1, int(self._state.doc.fps))
        dur_s = max(0.0, (ef - sf) / float(fps))
        t_item = self.table.item(r, 2)
        if t_item is not None:
            self._syncing = True
            t_item.setText(f"{_format_mmss(sf, fps)} - {_format_mmss(ef, fps)} ({dur_s:.1f}s)")
            self._syncing = False
        self._state.show_subtitles = True
        self._state.scene_dirty.emit()

    def _set_cue_frame(self, row: int, is_start: bool, val: int) -> None:
        if self._syncing or not (0 <= row < len(self._state.doc.subtitles)):
            return
        before = self._state.snapshot_subtitles()
        sf, ef, txt = self._state.doc.subtitles[row]
        if is_start:
            sf = val
            ef = max(sf + 1, ef)
        else:
            ef = max(sf + 1, val)
        self._state.doc.subtitles[row] = (sf, ef, txt)
        self._state.push_subtitles_undo(before, "Adjust Subtitle Timing")
        self._state.scene_dirty.emit()

    def _set_cue_speaker(self, row: int, char_id: str) -> None:
        if self._syncing:
            return
        before = self._state.snapshot_subtitles()
        self._state.doc.subtitle_speakers[row] = char_id
        self._state.doc.subtitle_switches.pop(row, None)
        self._state.push_subtitles_undo(before, "Set Subtitle Speaker")
        sw_cb = self.table.cellWidget(row, 4)
        if isinstance(sw_cb, QComboBox):
            self._populate_switch_combo(sw_cb, row, char_id)
        self._state.scene_dirty.emit()

    def _set_cue_switch(self, row: int, switch_id: str) -> None:
        if self._syncing:
            return
        before = self._state.snapshot_subtitles()
        self._state.doc.subtitle_switches[row] = switch_id
        self._state.push_subtitles_undo(before, "Set Subtitle Mouth Switch")
        self._state.scene_dirty.emit()

    def _set_cue_voice(self, row: int, voice_id: str) -> None:
        if self._syncing:
            return
        before = self._state.snapshot_subtitles()
        self._state.doc.subtitle_voices[row] = voice_id
        self._state.push_subtitles_undo(before, "Set Subtitle Voice")

    def _add_cue(self) -> None:
        doc = self._state.doc
        before = self._state.snapshot_subtitles()
        sf = self._state.current_frame
        ef = min(doc.total_frames - 1, sf + max(24, doc.fps * 2))
        idx = len(doc.subtitles)
        doc.subtitles.append((sf, ef, "New dialogue..."))
        sel = self._state.get_selected_layer()
        if sel is not None:
            doc.subtitle_speakers[idx] = sel.id
        self._state.push_subtitles_undo(before, "Add Subtitle Cue")
        self._state.show_subtitles = True
        self._state.ensure_subtitle_layer()
        self.refresh()
        self._state.scene_dirty.emit()

    def _delete_cue(self) -> None:
        row = self.table.currentRow()
        doc = self._state.doc
        if 0 <= row < len(doc.subtitles):
            before = self._state.snapshot_subtitles()
            doc.subtitles.pop(row)
            doc.subtitle_speakers = {
                (k - 1 if k > row else k): v for k, v in doc.subtitle_speakers.items() if k != row
            }
            doc.subtitle_voices = {
                (k - 1 if k > row else k): v for k, v in doc.subtitle_voices.items() if k != row
            }
            doc.subtitle_switches = {
                (k - 1 if k > row else k): v for k, v in doc.subtitle_switches.items() if k != row
            }
            self._state.push_subtitles_undo(before, "Delete Subtitle Cue")
            self._cue_status = {
                (k - 1 if k > row else k): v for k, v in self._cue_status.items() if k != row
            }
            new_tracks = []
            for tr in doc.audio_tracks:
                if tr.id == f"srt_{row}":
                    continue
                if tr.id.startswith("srt_") and tr.id[4:].isdigit():
                    idx = int(tr.id[4:])
                    if idx > row:
                        tr.id = f"srt_{idx - 1}"
                new_tracks.append(tr)
            doc.audio_tracks = new_tracks
            self.refresh()
            self._state.scene_dirty.emit()

    def _import_srt(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import Subtitles (.srt)", "", "Subtitles (*.srt)")
        if not path:
            return
        try:
            subs = load_srt_subtitles(path, self._state.doc.fps)
        except Exception as exc:
            QMessageBox.warning(self, "Import SRT Error", str(exc))
            return
        before = self._state.snapshot_subtitles()
        self._state.doc.subtitles = subs
        self._state.push_subtitles_undo(before, "Import Subtitles")
        if subs:
            self._state.doc.total_frames = max(self._state.doc.total_frames, max(ef for _, ef, _ in subs) + 24)
        self._state.show_subtitles = True
        self._state.ensure_subtitle_layer()
        self.refresh()
        self._state.scene_dirty.emit()
        from src.ui.panels.console import log_event
        log_event("INFO", f"Imported {len(subs)} SRT cues from {Path(path).name}")

    def _export_srt(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export Subtitles (.srt)", "subtitles.srt", "Subtitles (*.srt)")
        if not path:
            return
        fps = self._state.doc.fps
        lines: list[str] = []
        for idx, (sf, ef, txt) in enumerate(self._state.doc.subtitles, start=1):
            lines.append(f"{idx}\n{_format_srt_time(sf, fps)} --> {_format_srt_time(ef, fps)}\n{txt}\n")
        Path(path).write_text("\n".join(lines), encoding="utf-8")

    def generate_voice_for_cue(self, row: int, clear_lipsync: bool = True) -> bool:
        doc = self._state.doc
        if not (0 <= row < len(doc.subtitles)):
            return False
        sf, ef, txt = doc.subtitles[row]
        txt = txt.strip()
        if not txt:
            return False
        self._cue_status[row] = "⚙ Generating..."
        st_it = self.table.item(row, 7)
        if st_it is not None:
            st_it.setText("⚙ Generating...")
        QApplication.processEvents()
        voice_id = doc.subtitle_voices.get(row, next(iter(TTS_VOICES.values())))
        char_id = doc.subtitle_speakers.get(row, "")
        out_dir = self._state.get_project_asset_dir("voice")
        out_wav = out_dir / f"srt_cue_{row}_{uuid.uuid4().hex[:6]}.wav"
        try:
            from src.ui.panels.console import log_event, set_process
            set_process(f"TTS Cue #{row + 1}", 35)
            synthesize_tts_to_wav(txt, voice_id, out_wav)
            peaks = extract_wav_peaks(out_wav, doc.fps)
            set_process("Idle", -1)
            log_event("INFO", f"Generated TTS voice for cue #{row + 1} ({len(peaks)} frames)")
        except Exception as exc:
            from src.ui.panels.console import log_event, set_process
            set_process("Idle", -1)
            self._cue_status[row] = "❌ Error"
            if st_it is not None:
                st_it.setText("❌ Error")
            log_event("ERR", f"TTS Error on cue #{row + 1}: {exc}")
            QMessageBox.warning(self, "TTS Error", str(exc))
            return False

        clip_id = f"srt_{row}"
        doc.audio_tracks = [t for t in doc.audio_tracks if t.id != clip_id]
        doc.audio_tracks.append(
            AudioTrack(
                id=clip_id,
                name=txt[:18],
                file_path=str(out_wav),
                start_frame=sf,
                waveform_peaks=peaks,
                character_id=char_id,
            )
        )
        fps = max(1, int(doc.fps))
        if peaks:
            new_ef = sf + len(peaks) if self._follow_voice_chk.isChecked() else max(ef, sf + len(peaks))
            doc.subtitles[row] = (sf, new_ef, txt)
            if new_ef > doc.total_frames:
                doc.total_frames = new_ef + 24
            self._cue_status[row] = f"✅ {len(peaks) / float(fps):.1f}s"
        else:
            self._cue_status[row] = "✅ Done"

        char_layer = doc.find_layer(char_id) if char_id else self._state.get_selected_layer()
        sw_id = getattr(doc, "subtitle_switches", {}).get(row, "")
        sw_layer = doc.find_layer(sw_id) if sw_id else None
        mouth = sw_layer if isinstance(sw_layer, SwitchLayer) else _find_mouth_switch(char_layer)
        if mouth is not None and peaks:
            generate_auto_lipsync(peaks, mouth, start_frame=sf, clear_existing=clear_lipsync)

        self._state.show_subtitles = True
        self._state.ensure_subtitle_layer()
        self.refresh()
        self._state.scene_dirty.emit()
        return True

    def translate_all_cues(self) -> int:
        """Translate all SRT / CC cues using the Movie Translator engine."""
        doc = self._state.doc
        n = len(doc.subtitles)
        if n <= 0:
            return 0
        src = str(self._src_lang_cb.currentData() or "auto")
        dst = str(self._dst_lang_cb.currentData() or "km")
        self._gen_progress.setRange(0, n)
        self._gen_progress.setValue(0)
        self._gen_progress.setFormat("Translating %v/%m (%p%)")
        self._gen_progress.setVisible(True)
        self._state._process_cancelled = False
        self._state.report_process(f"Translating 0/{n}...", 0, True)
        count = 0
        for i in range(n):
            if self._state._process_cancelled:
                break
            sf, ef, txt = doc.subtitles[i]
            if txt.strip():
                tr_txt = translate_text(txt, source_lang=src, target_lang=dst)
                if tr_txt and tr_txt != txt:
                    doc.subtitles[i] = (sf, ef, tr_txt)
                    count += 1
            self._gen_progress.setValue(i + 1)
            pct = int(round(((i + 1) / n) * 100))
            self._state.report_process(f"[{pct}%] Translating cue {i + 1}/{n}...", pct, True)
            QApplication.processEvents()
        self._gen_progress.setFormat("Generating %v/%m (%p%)")
        self._gen_progress.setVisible(False)
        self._state.report_process("Stopped" if self._state._process_cancelled else f"Translated {count} cues", 100 if not self._state._process_cancelled else 0, False)
        self._state.show_subtitles = True
        self._state.ensure_subtitle_layer()
        self.refresh()
        self._state.scene_dirty.emit()
        return count

    def generate_all_voices(self) -> None:
        n = len(self._state.doc.subtitles)
        if n <= 0:
            return
        self._gen_progress.setRange(0, n)
        self._gen_progress.setValue(0)
        self._gen_progress.setVisible(True)
        self._state._process_cancelled = False
        self._state.report_process(f"Generating Voices 0/{n}...", 0, True)
        for idx in range(n):
            if self._state._process_cancelled:
                break
            ok = self.generate_voice_for_cue(idx, clear_lipsync=(idx == 0))
            if ok and self._follow_voice_chk.isChecked() and idx + 1 < n:
                _sf, cur_ef, _txt = self._state.doc.subtitles[idx]
                nsf, nef, ntxt = self._state.doc.subtitles[idx + 1]
                ndur = max(1, nef - nsf)
                self._state.doc.subtitles[idx + 1] = (cur_ef, cur_ef + ndur, ntxt)
            self._gen_progress.setValue(idx + 1)
            pct = int(round(((idx + 1) / n) * 100))
            self._state.report_process(f"[{pct}%] Generating Voice {idx + 1}/{n}...", pct, True)
            QApplication.processEvents()
        self.refresh()
        self._gen_progress.setVisible(False)
        self._state.report_process("Stopped" if self._state._process_cancelled else f"Generated {n} voices", 100 if not self._state._process_cancelled else 0, False)
