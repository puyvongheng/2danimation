from __future__ import annotations

from PySide6.QtCore import QThread, QTimer, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QBoxLayout,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)
from src.ui.components.spinner import MathSpinBox as QSpinBox

from src.core.model.document import Document
from src.engine.exporter import export_png_sequence, export_scenes_ffmpeg, export_video_ffmpeg
from src.engine.renderer import render_to_qimage


class _ExportWorker(QThread):
    """Background worker so the UI never freezes during video export."""

    progress = Signal(int, int)
    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(
        self,
        doc: Document,
        fmt: str,
        out_path: str,
        start_f: int,
        end_f: int,
        out_w: int,
        out_h: int,
        out_fps: int,
        quality: str,
        show_cc: bool,
        layer_comps: bool = False,
        scenes: list[Document] | None = None,
        transparent_bg: bool = False,
    ) -> None:
        super().__init__()
        self._doc = doc
        self._scenes = scenes if (scenes and len(scenes) > 1) else [doc]
        self._fmt = fmt
        self._out_path = out_path
        self._start_f = start_f
        self._end_f = end_f
        self._out_w = out_w
        self._out_h = out_h
        self._out_fps = out_fps
        self._quality = quality
        self._show_cc = show_cc
        self._layer_comps = layer_comps
        self._transparent_bg = transparent_bg
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def _export_one(self, target_path: str, cb, chk) -> None:
        if self._fmt == "png_sequence":
            export_png_sequence(
                self._doc, target_path, self._start_f, self._end_f,
                cb, chk, self._out_w, self._out_h, self._show_cc,
                transparent_bg=self._transparent_bg,
            )
        else:
            if len(self._scenes) > 1:
                export_scenes_ffmpeg(
                    self._scenes, target_path, self._fmt,
                    cb, chk, self._out_w, self._out_h, self._out_fps, self._quality, self._show_cc,
                    transparent_bg=self._transparent_bg,
                )
            else:
                export_video_ffmpeg(
                    self._doc, target_path, self._fmt, self._start_f, self._end_f,
                    cb, chk, self._out_w, self._out_h, self._out_fps, self._quality, self._show_cc,
                    transparent_bg=self._transparent_bg,
                )

    def run(self) -> None:
        try:
            cb = lambda done, total: self.progress.emit(done, total)
            chk = lambda: self._cancelled
            if not self._layer_comps:
                self._export_one(self._out_path, cb, chk)
            else:
                from pathlib import Path
                import re
                orig_vis = [l.visible for l in self._doc.layers]
                base = Path(self._out_path)
                try:
                    for idx, lyr in enumerate(self._doc.layers):
                        if not orig_vis[idx] or self._cancelled:
                            continue
                        for j, other in enumerate(self._doc.layers):
                            other.visible = j == idx
                        safe = re.sub(r'[<>:"/\\|?* ]+', "_", lyr.name).strip("_") or f"layer_{idx}"
                        out_p = str(base / safe) if self._fmt == "png_sequence" else str(base.with_name(f"{base.stem}_{safe}{base.suffix}"))
                        if self._fmt == "png_sequence":
                            Path(out_p).mkdir(parents=True, exist_ok=True)
                        self._export_one(out_p, cb, chk)
                finally:
                    for j, lyr in enumerate(self._doc.layers):
                        lyr.visible = orig_vis[j]
            self.finished_ok.emit(self._out_path)
        except Exception as exc:
            self.failed.emit(str(exc))


class ExportDialog(QDialog):
    """Non-blocking export dialog with 480p/720p/1080p/4K, 24/30/60 FPS, and quality presets."""

    def __init__(self, doc: Document, parent: QWidget | None = None, all_scenes: list[Document] | None = None) -> None:
        super().__init__(parent)
        self._doc = doc
        self._all_scenes = all_scenes if (all_scenes and len(all_scenes) > 1) else [doc]
        self._worker: _ExportWorker | None = None
        self._preview_playing = False
        self._preview_idx = 0
        self._preview_timer = QTimer(self)
        self._preview_timer.timeout.connect(self._step_preview)
        self.setWindowTitle("Export Video / Animation (Advanced)")
        self.resize(860, 480)
        self.setMinimumSize(360, 420)

        root_layout = QVBoxLayout(self)
        from src.core.diagnostics import audit_document_health
        from src.ui.theme import is_light_mode as _is_lt_exp
        _lt_exp = _is_lt_exp()
        _health_rep = audit_document_health(doc)
        if _health_rep.error_count > 0 or _health_rep.warning_count > 0:
            _is_err = _health_rep.error_count > 0
            _h_bg = ("#FEF2F2" if _is_err else "#FFFBEB") if _lt_exp else ("#3F1515" if _is_err else "#36260A")
            _h_bd = ("#DC2626" if _is_err else "#D97706") if _lt_exp else ("#EF4444" if _is_err else "#F59E0B")
            _h_fg = ("#991B1B" if _is_err else "#92400E") if _lt_exp else ("#FCA5A5" if _is_err else "#FDE68A")
            _sample = "; ".join(f"{it.category}" for it in _health_rep.issues[:3])
            _health_lbl = QLabel(
                f"Pre-Export Health: {_health_rep.error_count} error(s), {_health_rep.warning_count} warning(s) [{_sample}] — check Console Audit/Relink/Repair before exporting."
            )
            _health_lbl.setWordWrap(True)
            _health_lbl.setStyleSheet(
                f"background: {_h_bg}; border: 1px solid {_h_bd}; color: {_h_fg}; "
                "padding: 5px 8px; font-size: 11px; font-weight: 600; border-radius: 0px;"
            )
            self._health_banner: QLabel | None = _health_lbl
            root_layout.addWidget(_health_lbl)
        else:
            self._health_banner = None
        self._body_layout = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self._body_layout.setSpacing(12)
        root_layout.addLayout(self._body_layout, stretch=1)

        # Left Pane: Live Preview Player
        self._preview_pane = QWidget()
        prev_layout = QVBoxLayout(self._preview_pane)
        prev_layout.setContentsMargins(0, 0, 0, 0)
        prev_layout.setSpacing(8)

        self._preview_lbl = QLabel()
        self._preview_lbl.setMinimumHeight(180)
        self._preview_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview_lbl.setStyleSheet(
            f"background:#111827; border:1px solid {'#CBD5E1' if _lt_exp else '#334155'}; border-radius: 0px;"
        )
        prev_layout.addWidget(self._preview_lbl, stretch=1)

        # Sleek dark Media Player Bar (Play/Pause, Stop, -10, +10, Scrub Slider, Time, Loop)
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        pb_bg = "#F1F5F9" if light else "#1C2029"
        pb_bdr = "#CBD5E1" if light else "#282E3A"
        pb_fg = "#0F172A" if light else "#E2E8F0"
        pb_lbl = "#475569" if light else "#CBD5E1"
        pb_acc = "#2563EB" if light else "#38BDF8"
        player_bar = QWidget()
        player_bar.setStyleSheet(
            f"QWidget {{ background: {pb_bg}; border: 1px solid {pb_bdr}; border-radius: 0px; }}"
            "QSlider { border: none; background: transparent; }"
            f"QPushButton {{ background: transparent; border: none; color: {pb_fg}; font-weight: bold; padding: 2px 6px; border-radius: 0px; }}"
            "QPushButton:hover { background: rgba(148, 163, 184, 0.22); }"
            f"QPushButton:checked {{ color: {pb_acc}; }}"
            f"QLabel {{ border: none; background: transparent; color: {pb_lbl}; font-size: 11px; }}"
        )
        pb_lay = QHBoxLayout(player_bar)
        pb_lay.setContentsMargins(10, 4, 10, 4)
        pb_lay.setSpacing(4)

        from PySide6.QtCore import QSize
        from src.ui.modern_icons import make_studio_icon

        self._play_prev_btn = QPushButton()
        self._play_prev_btn.setIcon(make_studio_icon("play", size=12))
        self._play_prev_btn.setIconSize(QSize(12, 12))
        self._play_prev_btn.setToolTip("Play / Pause Preview")
        self._play_prev_btn.setFixedSize(26, 24)
        self._play_prev_btn.clicked.connect(self._toggle_preview)
        pb_lay.addWidget(self._play_prev_btn)

        self._stop_prev_btn = QPushButton()
        self._stop_prev_btn.setIcon(make_studio_icon("stop_square", size=11))
        self._stop_prev_btn.setIconSize(QSize(11, 11))
        self._stop_prev_btn.setToolTip("Stop Preview & Reset to Frame 0")
        self._stop_prev_btn.setFixedSize(26, 24)
        self._stop_prev_btn.clicked.connect(self._stop_preview)
        pb_lay.addWidget(self._stop_prev_btn)

        back10_btn = QPushButton("⟲10")
        back10_btn.setToolTip("Step Back 10 Frames")
        back10_btn.clicked.connect(lambda: self._jump_preview(-10))
        pb_lay.addWidget(back10_btn)

        fwd10_btn = QPushButton("⟳10")
        fwd10_btn.setToolTip("Step Forward 10 Frames")
        fwd10_btn.clicked.connect(lambda: self._jump_preview(10))
        pb_lay.addWidget(fwd10_btn)

        self._prev_cur_time_lbl = QLabel("00:00")
        pb_lay.addWidget(self._prev_cur_time_lbl)

        self._prev_slider = QSlider(Qt.Orientation.Horizontal)
        self._prev_slider.setRange(0, max(0, sum(max(1, s.total_frames) for s in self._all_scenes) - 1))
        self._prev_slider.setStyleSheet(
            "QSlider { border: none; background: transparent; }"
            f"QSlider::groove:horizontal {{ height: 4px; background: {'#CBD5E1' if light else '#334155'}; border-radius: 0px; }}"
            f"QSlider::sub-page:horizontal {{ background: {'#2563EB' if light else '#3B82F6'}; border-radius: 0px; }}"
            f"QSlider::handle:horizontal {{ background: {'#2563EB' if light else '#38BDF8'}; border: 2px solid {'#FFFFFF' if light else '#0F172A'}; width: 12px; height: 12px; margin: -4px 0; border-radius: 6px; }}"
        )
        self._prev_slider.valueChanged.connect(self._on_preview_slider_changed)
        pb_lay.addWidget(self._prev_slider, stretch=1)

        self._prev_tot_time_lbl = QLabel("00:00")
        pb_lay.addWidget(self._prev_tot_time_lbl)

        self._prev_loop_btn = QPushButton()
        self._prev_loop_btn.setIcon(make_studio_icon("loop", size=13))
        self._prev_loop_btn.setIconSize(QSize(13, 13))
        self._prev_loop_btn.setCheckable(True)
        self._prev_loop_btn.setChecked(True)
        self._prev_loop_btn.setToolTip("Loop Preview")
        self._prev_loop_btn.setFixedSize(26, 24)
        pb_lay.addWidget(self._prev_loop_btn)

        prev_layout.addWidget(player_bar)

        self._prev_info_lbl = QLabel("")
        self._prev_info_lbl.setWordWrap(True)
        prev_layout.addWidget(self._prev_info_lbl)
        self._body_layout.addWidget(self._preview_pane, stretch=5)

        # Right Pane: Controls + Export Progress
        self._controls_pane = QWidget()
        ctrl_layout = QVBoxLayout(self._controls_pane)
        ctrl_layout.setContentsMargins(0, 0, 0, 0)
        ctrl_layout.setSpacing(8)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        form_host = QWidget()
        form = QFormLayout(form_host)
        form.setContentsMargins(0, 0, 4, 0)

        self._scope_combo = QComboBox()
        tot_frames = sum(max(1, s.total_frames) for s in self._all_scenes)
        tot_sec = sum(max(1, s.total_frames) / max(1, s.fps) for s in self._all_scenes)
        cur_sec = max(1, doc.total_frames) / max(1, doc.fps)
        tot_s_int = int(round(tot_sec))
        cur_s_int = int(round(cur_sec))
        self._scope_combo.addItem(
            f"Current Scene Only ({doc.total_frames} frames, {cur_s_int // 60:02d}:{cur_s_int % 60:02d})",
            "single",
        )
        if len(self._all_scenes) > 1:
            mins, secs = divmod(tot_s_int, 60)
            self._scope_combo.addItem(
                f"All Scenes Combined ({len(self._all_scenes)} scenes, {tot_frames}f / {mins:02d}:{secs:02d})",
                "all",
            )
            self._scope_combo.setCurrentIndex(1)
        self._scope_combo.currentIndexChanged.connect(lambda _: self._render_preview_frame(0))
        form.addRow("Scenes:", self._scope_combo)

        self._preset_combo = QComboBox()
        self._preset_combo.addItem("Custom / Project Default", "custom")
        self._preset_combo.addItem("YouTube 1080p HD (MP4)", "yt_1080p")
        self._preset_combo.addItem("TikTok / Reels 9:16 (MP4)", "tiktok_9_16")
        self._preset_combo.addItem("Animated GIF", "gif")
        self._preset_combo.addItem("WebM Transparent Alpha (Overlay)", "webm_alpha")
        self._preset_combo.addItem("PNG Sequence Transparent Alpha", "png_alpha")
        self._preset_combo.currentIndexChanged.connect(self._on_quick_preset_changed)
        form.addRow("Quick Preset:", self._preset_combo)

        self._format_combo = QComboBox()
        self._format_combo.addItems(["mp4", "webm", "gif", "png_sequence"])
        form.addRow("Format:", self._format_combo)

        self._res_combo = QComboBox()
        self._res_combo.addItem(f"Project Original ({doc.width}x{doc.height})", (doc.width, doc.height))
        self._res_combo.addItem("9:16 TikTok / Shorts (1080x1920)", (1080, 1920))
        self._res_combo.addItem("9:16 Short 720p (720x1280)", (720, 1280))
        self._res_combo.addItem("1:1 Square IG/FB (1080x1080)", (1080, 1080))
        self._res_combo.addItem("4:5 Portrait IG (1080x1350)", (1080, 1350))
        self._res_combo.addItem("480p SD (854x480)", (854, 480))
        self._res_combo.addItem("720p HD YouTube (1280x720)", (1280, 720))
        self._res_combo.addItem("1080p Full HD YouTube (1920x1080)", (1920, 1080))
        self._res_combo.addItem("4K UHD (3840x2160)", (3840, 2160))
        self._res_combo.setCurrentIndex(0)
        form.addRow("Resolution:", self._res_combo)

        self._fps_combo = QComboBox()
        self._fps_combo.addItem(f"Project FPS ({doc.fps} fps)", doc.fps)
        for fps_val in (24, 30, 60, 90, 120):
            self._fps_combo.addItem(f"{fps_val} fps", fps_val)
        self._fps_combo.currentIndexChanged.connect(lambda _: self._render_preview_frame(self._preview_idx))
        form.addRow("Frame Rate:", self._fps_combo)

        self._quality_combo = QComboBox()
        self._quality_combo.addItem("Small File / Compressed (Telegram / Web)", "small")
        self._quality_combo.addItem("Fast (Ultrafast)", "fast")
        self._quality_combo.addItem("Balanced (Medium)", "medium")
        self._quality_combo.addItem("High Quality (Medium-High)", "high")
        self._quality_combo.setCurrentIndex(2)
        form.addRow("Quality:", self._quality_combo)

        self._start_spin = QSpinBox()
        self._start_spin.setRange(0, max(0, doc.total_frames - 1))
        form.addRow("Start Frame:", self._start_spin)

        self._end_spin = QSpinBox()
        self._end_spin.setRange(0, max(0, doc.total_frames - 1))
        self._end_spin.setValue(max(0, doc.total_frames - 1))
        form.addRow("End Frame:", self._end_spin)

        self._output_dur_lbl = QLabel()
        self._output_dur_lbl.setStyleSheet(f"color: {'#0369A1' if light else '#38BDF8'}; font-weight: bold;")
        form.addRow("Output Duration:", self._output_dur_lbl)

        self._start_spin.valueChanged.connect(lambda _v: self._update_output_duration())
        self._end_spin.valueChanged.connect(lambda _v: self._update_output_duration())
        self._fps_combo.currentIndexChanged.connect(lambda _i: self._update_output_duration())
        self._scope_combo.currentIndexChanged.connect(lambda _i: self._update_output_duration())
        self._update_output_duration()

        self._cc_chk = QCheckBox("Burn-in Subtitles (CC)")
        self._cc_chk.setChecked(bool(doc.subtitles))
        form.addRow(self._cc_chk)

        self._transparent_chk = QCheckBox("Transparent Background (Alpha for WebM / PNG / GIF)")
        self._transparent_chk.setToolTip("Export without background fill so overlays/titles drop cleanly onto video in CapCut/Premiere")
        self._transparent_chk.toggled.connect(lambda _c: self._render_preview_frame(self._preview_idx))
        form.addRow(self._transparent_chk)

        self._layer_comps_chk = QCheckBox("Layer Comps (Separate video per layer)")
        self._layer_comps_chk.setToolTip("Export each visible layer as its own separate file for After Effects / Premiere compositing")
        form.addRow(self._layer_comps_chk)

        scroll.setWidget(form_host)
        ctrl_layout.addWidget(scroll, stretch=1)

        self._status_lbl = QLabel("Ready to export.")
        ctrl_layout.addWidget(self._status_lbl)

        self._progress = QProgressBar()
        self._progress.setValue(0)
        ctrl_layout.addWidget(self._progress)

        btns = QHBoxLayout()
        self._export_btn = QPushButton("Export...")
        self._export_btn.clicked.connect(self._run_export)
        self._close_btn = QPushButton("Cancel / Close")
        self._close_btn.clicked.connect(self._on_cancel_or_close)
        btns.addWidget(self._export_btn)
        btns.addWidget(self._close_btn)
        ctrl_layout.addLayout(btns)
        self._body_layout.addWidget(self._controls_pane, stretch=6)

        self._export_compact: bool | None = None
        self._update_responsive_layout()
        self._render_preview_frame(0)

    def _update_responsive_layout(self) -> None:
        compact = self.width() < 660
        if compact == self._export_compact:
            return
        self._export_compact = compact
        if compact:
            self._body_layout.setDirection(QBoxLayout.Direction.TopToBottom)
            self._preview_lbl.setMinimumHeight(130)
            self._preview_lbl.setMaximumHeight(200)
        else:
            self._body_layout.setDirection(QBoxLayout.Direction.LeftToRight)
            self._preview_lbl.setMinimumHeight(200)
            self._preview_lbl.setMaximumHeight(16777215)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_responsive_layout()
        self._render_preview_frame(self._preview_idx)

    def _on_quick_preset_changed(self, _idx: int) -> None:
        key = str(self._preset_combo.currentData() or "custom")
        if key == "custom":
            return
        if key == "yt_1080p":
            self._format_combo.setCurrentText("mp4")
            self._select_resolution((1920, 1080))
            self._transparent_chk.setChecked(False)
        elif key == "tiktok_9_16":
            self._format_combo.setCurrentText("mp4")
            self._select_resolution((1080, 1920))
            self._transparent_chk.setChecked(False)
        elif key == "gif":
            self._format_combo.setCurrentText("gif")
            self._transparent_chk.setChecked(False)
        elif key == "webm_alpha":
            self._format_combo.setCurrentText("webm")
            self._transparent_chk.setChecked(True)
        elif key == "png_alpha":
            self._format_combo.setCurrentText("png_sequence")
            self._transparent_chk.setChecked(True)

    def _select_resolution(self, target_wh: tuple[int, int]) -> None:
        for i in range(self._res_combo.count()):
            if self._res_combo.itemData(i) == target_wh:
                self._res_combo.setCurrentIndex(i)
                return

    def _active_scenes(self) -> list[Document]:
        if self._scope_combo.currentData() == "all":
            return self._all_scenes
        return [self._doc]

    def _update_output_duration(self) -> None:
        out_fps = max(1, int(self._fps_combo.currentData() or self._doc.fps or 24))
        if self._scope_combo.currentData() == "all" and len(self._all_scenes) > 1:
            sec_f = sum(max(1, sc.total_frames) / max(1, sc.fps) for sc in self._all_scenes)
        else:
            sf = self._start_spin.value()
            ef = max(sf, self._end_spin.value())
            frames_src = max(1, ef - sf + 1)
            sec_f = frames_src / max(1.0, float(self._doc.fps or 24))
        out_frames = max(1, int(round(sec_f * out_fps)))
        tot_s = int(round(sec_f))
        h, rem = divmod(tot_s, 3600)
        m, s = divmod(rem, 60)
        dur_str = f"{h:02d}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"
        self._output_dur_lbl.setText(f"{dur_str}  ({out_frames:,} render frames @ {out_fps} fps)")

    def _toggle_preview(self) -> None:
        from src.ui.modern_icons import make_studio_icon
        self._preview_playing = not self._preview_playing
        if self._preview_playing:
            self._play_prev_btn.setIcon(make_studio_icon("pause", size=12))
            fps = max(1, int(self._fps_combo.currentData() or self._doc.fps))
            self._preview_timer.start(max(16, 1000 // fps))
        else:
            self._play_prev_btn.setIcon(make_studio_icon("play", size=12))
            self._preview_timer.stop()

    def _stop_preview(self) -> None:
        from src.ui.modern_icons import make_studio_icon
        self._preview_playing = False
        self._preview_timer.stop()
        self._play_prev_btn.setIcon(make_studio_icon("play", size=12))
        self._preview_idx = 0
        self._render_preview_frame(0)

    def _jump_preview(self, delta: int) -> None:
        scenes = self._active_scenes()
        total = max(1, sum(max(1, s.total_frames) for s in scenes))
        self._preview_idx = (self._preview_idx + delta) % total
        self._render_preview_frame(self._preview_idx)

    def _on_preview_slider_changed(self, val: int) -> None:
        self._preview_idx = int(val)
        self._render_preview_frame(self._preview_idx)

    def _step_preview(self) -> None:
        scenes = self._active_scenes()
        total = max(1, sum(max(1, s.total_frames) for s in scenes))
        nxt = self._preview_idx + 1
        if nxt >= total:
            if getattr(self, "_prev_loop_btn", None) and not self._prev_loop_btn.isChecked():
                self._stop_preview()
                return
            nxt = 0
        self._preview_idx = nxt
        self._render_preview_frame(self._preview_idx)

    def _render_preview_frame(self, global_idx: int) -> None:
        scenes = self._active_scenes()
        total = max(1, sum(max(1, s.total_frames) for s in scenes))
        cur_global = global_idx % total
        rem = cur_global
        sc_idx, sc_doc, local_f = 0, scenes[0], 0
        for idx, sc in enumerate(scenes):
            n = max(1, sc.total_frames)
            if rem < n:
                sc_idx, sc_doc, local_f = idx, sc, rem
                break
            rem -= n
        trans_bg = bool(getattr(self, "_transparent_chk", None) and self._transparent_chk.isChecked())
        img = render_to_qimage(
            sc_doc, float(local_f), show_bones=False, show_subtitles=self._cc_chk.isChecked(),
            out_width=480, out_height=270, transparent_bg=trans_bg,
        )
        pw = max(240, self._preview_lbl.width() - 8)
        ph = max(140, self._preview_lbl.height() - 8)
        pm = QPixmap.fromImage(img).scaled(pw, ph, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self._preview_lbl.setPixmap(pm)
        fps = max(1, int(self._fps_combo.currentData() or sc_doc.fps))
        cur_s = int(cur_global / fps)
        tot_s = int(total / fps)
        cur_str = f"{cur_s // 60:02d}:{cur_s % 60:02d}"
        tot_str = f"{tot_s // 60:02d}:{tot_s % 60:02d}"
        self._prev_cur_time_lbl.setText(cur_str)
        self._prev_tot_time_lbl.setText(tot_str)
        self._prev_slider.blockSignals(True)
        self._prev_slider.setRange(0, max(0, total - 1))
        self._prev_slider.setValue(cur_global)
        self._prev_slider.blockSignals(False)
        self._prev_info_lbl.setText(
            f"Scene {sc_idx + 1}/{len(scenes)}: {sc_doc.name}  |  Frame {local_f}/{sc_doc.total_frames}  |  {cur_str} / {tot_str}"
        )

    def _run_export(self) -> None:
        self._preview_timer.stop()
        fmt = self._format_combo.currentText()
        out_w, out_h = self._res_combo.currentData()
        out_fps = int(self._fps_combo.currentData())
        quality = str(self._quality_combo.currentData())
        show_cc = self._cc_chk.isChecked()
        start_f = self._start_spin.value()
        end_f = max(start_f, self._end_spin.value())

        st = getattr(self.parent(), "state", None)
        if st is not None and hasattr(st, "get_project_asset_dir"):
            vid_dir = st.get_project_asset_dir("video")
        else:
            from src.core.serialization.project_io import get_project_asset_dir
            vid_dir = get_project_asset_dir(self._doc.name, kind="video")

        if fmt == "png_sequence":
            out_path = QFileDialog.getExistingDirectory(self, "Select Output Folder", str(vid_dir))
        else:
            from src.core.serialization.project_io import sanitize_project_folder_name
            safe_doc = sanitize_project_folder_name(self._doc.name)
            default_vid = vid_dir / f"{safe_doc}_{out_h}p_{out_fps}fps.{fmt}"
            out_path, _ = QFileDialog.getSaveFileName(
                self, "Save Video", str(default_vid), f"Video (*.{fmt})"
            )
        if not out_path:
            return

        self._export_btn.setEnabled(False)
        self._status_lbl.setText(f"Exporting {out_w}x{out_h} @ {out_fps}fps...")
        import copy
        doc_snap = copy.deepcopy(self._doc)
        scenes_snap = [copy.deepcopy(s) for s in self._active_scenes()]
        self._worker = _ExportWorker(
            doc_snap, fmt, out_path, start_f, end_f, out_w, out_h, out_fps, quality, show_cc,
            self._layer_comps_chk.isChecked(), scenes=scenes_snap,
            transparent_bg=bool(self._transparent_chk.isChecked()),
        )
        self._cancel_bound_slot = self._worker.cancel
        self._worker.progress.connect(self._on_progress)
        self._worker.finished_ok.connect(self._on_done)
        self._worker.failed.connect(self._on_error)
        st = getattr(self.parent(), "state", None)
        if st is not None and hasattr(st, "cancel_process_requested"):
            st.cancel_process_requested.connect(self._cancel_bound_slot)
            st.report_process(f"[0%] Exporting {self._doc.name}...", 0, True)
        sc = getattr(self.parent(), "stage_container", None)
        if sc is not None and hasattr(sc, "set_tab_export_progress"):
            sc.set_tab_export_progress(self._doc.id, 0)
        self._worker.start()

    def _disconnect_cancel_signal(self) -> None:
        slot = getattr(self, "_cancel_bound_slot", None)
        if slot is None:
            return
        self._cancel_bound_slot = None
        st = getattr(self.parent(), "state", None)
        if st is not None and hasattr(st, "cancel_process_requested"):
            try:
                st.cancel_process_requested.disconnect(slot)
            except (TypeError, RuntimeError):
                pass

    def _on_progress(self, done: int, total: int) -> None:
        self._progress.setMaximum(total)
        self._progress.setValue(done)
        self._status_lbl.setText(f"Rendering frame {done} / {total}...")
        pct = int(round((done / max(1, total)) * 100))
        st = getattr(self.parent(), "state", None)
        if st is not None and hasattr(st, "report_process"):
            st.report_process(f"[{pct}%] Exporting {self._doc.name} ({done}/{total})...", pct, True)
        sc = getattr(self.parent(), "stage_container", None)
        if sc is not None and hasattr(sc, "set_tab_export_progress"):
            sc.set_tab_export_progress(self._doc.id, pct)

    def _on_done(self, out_path: str) -> None:
        self._disconnect_cancel_signal()
        self._export_btn.setEnabled(True)
        self._status_lbl.setText("Export complete!")
        st = getattr(self.parent(), "state", None)
        if st is not None and hasattr(st, "report_process"):
            st.report_process(f"Exported {self._doc.name}!", 100, False)
        sc = getattr(self.parent(), "stage_container", None)
        if sc is not None and hasattr(sc, "set_tab_export_progress"):
            sc.set_tab_export_progress(self._doc.id, None)
        QMessageBox.information(self, "Export Complete", f"Saved to:\n{out_path}")
        self.accept()

    def _on_error(self, msg: str) -> None:
        self._disconnect_cancel_signal()
        self._export_btn.setEnabled(True)
        self._status_lbl.setText("Export stopped.")
        st = getattr(self.parent(), "state", None)
        if st is not None and hasattr(st, "report_process"):
            st.report_process("Export stopped." if "cancelled" in msg.lower() else f"Export error: {msg[:40]}", 0, False)
        sc = getattr(self.parent(), "stage_container", None)
        if sc is not None and hasattr(sc, "set_tab_export_progress"):
            sc.set_tab_export_progress(self._doc.id, None)
        if "cancelled" not in msg.lower():
            QMessageBox.critical(self, "Export Error", msg)

    def _on_cancel_or_close(self) -> None:
        self._preview_timer.stop()
        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel()
            self._status_lbl.setText("Cancelling...")
        else:
            self.reject()

    def closeEvent(self, event) -> None:
        self._preview_timer.stop()
        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel()
            self._worker.wait(1500)
        self._disconnect_cancel_signal()
        super().closeEvent(event)
