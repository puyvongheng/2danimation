"""360° Equirectangular Video & 3D Table Surface Tracker dialog for 2D Cartoon grounding."""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from src.core.model.layers import Layer, VideoLayer
from src.core.model.types import InterpolationType, LayerType
from src.core.rigging.video_tracker_360 import (
    TrackedFrame360,
    generate_synthetic_360_table_frames,
    track_equirect_frames_360,
)
from src.state.studio_state import StudioState
from src.ui.modern_icons import make_studio_icon


class _Preview360Canvas(QWidget):
    """Interactive 360° Equirectangular frame preview where user clicks to set Table Anchor."""

    def __init__(self, on_pick_uv, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._on_pick_uv = on_pick_uv
        self.qimg: QImage | None = None
        self.anchor_uv: tuple[float, float] = (0.5, 0.65)
        self.marker_uvs: list[tuple[float, float]] = []
        self.setMinimumSize(460, 230)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.width() > 0 and self.height() > 0:
            u = max(0.02, min(0.98, event.position().x() / float(self.width())))
            v = max(0.05, min(0.95, event.position().y() / float(self.height())))
            self.anchor_uv = (u, v)
            self._on_pick_uv(u, v)
            self.update()
        super().mousePressEvent(event)

    def paintEvent(self, _event) -> None:
        from src.ui.theme import is_light_mode

        light = is_light_mode()
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#F1F5F9") if light else QColor("#181A1F"))
        if self.qimg is not None and not self.qimg.isNull():
            p.drawImage(self.rect(), self.qimg)
        else:
            p.setPen(QColor("#475569") if light else QColor("#9CA3AF"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Load 360° Video or Click '360° Table Demo'")

        # Draw tracked markers
        w, h = float(self.width()), float(self.height())
        p.setPen(QPen(QColor("#22C55E"), 1.5))
        for mu, mv in self.marker_uvs[1:]:
            pt = QPointF(mu * w, mv * h)
            p.drawEllipse(pt, 4.0, 4.0)

        # Draw primary Table Anchor crosshair
        ax, ay = self.anchor_uv[0] * w, self.anchor_uv[1] * h
        p.setPen(QPen(QColor("#38BDF8"), 2.0))
        p.drawEllipse(QPointF(ax, ay), 8.0, 8.0)
        p.drawLine(QPointF(ax - 12, ay), QPointF(ax + 12, ay))
        p.drawLine(QPointF(ax, ay - 12), QPointF(ax, ay + 12))
        p.end()


class Video360TrackerDialog(QDialog):
    """360° Equirectangular Video Tracker: ground 2D Cartoon layers on a 3D table plane."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self.setWindowTitle("360° Video & 3D Table Surface Tracker")
        self.resize(620, 620)
        self._frames_rgb: list[np.ndarray] = []
        self._frames_gray: list[np.ndarray] = []
        self._tracked: list[TrackedFrame360] = []
        self._video_path: str = ""

        root = QVBoxLayout(self)
        root.setSpacing(8)

        # Step 1: Video input
        in_row = QHBoxLayout()
        load_btn = QPushButton("Load 360° Video...")
        load_btn.setIcon(make_studio_icon("file_import", size=14))
        load_btn.setIconSize(QSize(14, 14))
        load_btn.clicked.connect(self._load_video_file)
        demo_btn = QPushButton("360° Table Demo")
        demo_btn.setIcon(make_studio_icon("globe", size=14))
        demo_btn.setIconSize(QSize(14, 14))
        demo_btn.clicked.connect(self._load_demo_360)
        self._path_lbl = QLabel("No 360° video loaded — click 'Load 360° Video...' or '360° Table Demo'")
        in_row.addWidget(load_btn)
        in_row.addWidget(demo_btn)
        in_row.addWidget(self._path_lbl, 1)
        root.addLayout(in_row)

        # Preview canvas
        self._preview = _Preview360Canvas(self._on_anchor_picked, self)
        root.addWidget(self._preview, 1)

        scrub_row = QHBoxLayout()
        scrub_row.addWidget(QLabel("Frame:"))
        self._frame_slider = QSlider(Qt.Orientation.Horizontal)
        self._frame_slider.setRange(0, 0)
        self._frame_slider.valueChanged.connect(self._show_frame)
        self._frame_lbl = QLabel("0 / 0")
        scrub_row.addWidget(self._frame_slider, 1)
        scrub_row.addWidget(self._frame_lbl)
        root.addLayout(scrub_row)

        # Step 2: Tracking & 2D Grounding Options
        opt_gb = QGroupBox("3D Table Tracking & 2D Cartoon Attachment")
        of = QFormLayout(opt_gb)

        self._target_cb = QComboBox()
        self._populate_target_layers()
        of.addRow("2D Cartoon Layer:", self._target_cb)

        self._mode_cb = QComboBox()
        self._mode_cb.addItem("360° Equirectangular (Keep 360° Background)", False)
        self._mode_cb.addItem("16:9 Reframe / OverCapture (Orbit Camera)", True)
        of.addRow("Output Mode:", self._mode_cb)

        self._shadow_chk = QCheckBox("Add Contact Shadow on Table (ស្រមោលលើតុ)")
        self._shadow_chk.setChecked(True)
        of.addRow(self._shadow_chk)

        self._face_cam_chk = QCheckBox("Face Camera in 3D Orbit (បែរតាមកាមេរ៉ា 360°)")
        self._face_cam_chk.setChecked(True)
        of.addRow(self._face_cam_chk)
        root.addWidget(opt_gb)

        # Action buttons
        btn_row = QHBoxLayout()
        self._track_btn = QPushButton("1. Track 360° Table Surface")
        self._track_btn.setIcon(make_studio_icon("target", size=14))
        self._track_btn.setIconSize(QSize(14, 14))
        self._track_btn.clicked.connect(self._run_tracking)
        self._apply_btn = QPushButton("2. Apply Track to 2D Cartoon")
        self._apply_btn.setIcon(make_studio_icon("check", size=14))
        self._apply_btn.setIconSize(QSize(14, 14))
        self._apply_btn.setEnabled(False)
        self._apply_btn.clicked.connect(self._apply_to_scene)
        close_btn = QPushButton("Close")
        close_btn.setIcon(make_studio_icon("close", size=14))
        close_btn.setIconSize(QSize(14, 14))
        close_btn.clicked.connect(self.reject)
        btn_row.addWidget(self._track_btn)
        btn_row.addWidget(self._apply_btn)
        btn_row.addStretch()
        btn_row.addWidget(close_btn)
        root.addLayout(btn_row)

        self._status_lbl = QLabel("Click on the table in the preview to place the 3D anchor, then Track.")
        root.addWidget(self._status_lbl)

    def _populate_target_layers(self) -> None:
        self._target_cb.clear()

        def _walk(items: list[Layer]) -> None:
            for lyr in items:
                if getattr(lyr, "layer_type", None) in (
                    LayerType.BONE, LayerType.GROUP, LayerType.VECTOR, LayerType.IMAGE, LayerType.SWITCH
                ):
                    self._target_cb.addItem(lyr.name, lyr.id)
                if getattr(lyr, "children", None):
                    _walk(lyr.children)

        _walk(self._state.doc.layers)
        if self._state.selected_layer_id:
            idx = self._target_cb.findData(self._state.selected_layer_id)
            if idx >= 0:
                self._target_cb.setCurrentIndex(idx)

    def _on_anchor_picked(self, u: float, v: float) -> None:
        self._status_lbl.setText(f"Table Anchor set at ({u:.3f}, {v:.3f}). Click '1. Track 360° Table Surface'.")

    def _set_frames(self, rgb_list: list[np.ndarray]) -> None:
        self._frames_rgb = rgb_list
        self._frames_gray = [
            (0.299 * f[:, :, 0] + 0.587 * f[:, :, 1] + 0.114 * f[:, :, 2]).astype(np.uint8)
            for f in rgb_list
        ]
        self._tracked = []
        self._apply_btn.setEnabled(False)
        n = len(rgb_list)
        self._frame_slider.setRange(0, max(0, n - 1))
        self._frame_slider.setValue(0)
        self._show_frame(0)

    def _show_frame(self, idx: int) -> None:
        if not (0 <= idx < len(self._frames_rgb)):
            return
        arr = self._frames_rgb[idx]
        h, w = arr.shape[:2]
        qimg = QImage(arr.data, w, h, w * 3, QImage.Format.Format_RGB888).copy()
        self._preview.qimg = qimg
        if 0 <= idx < len(self._tracked):
            tf = self._tracked[idx]
            self._preview.anchor_uv = tf.anchor_uv
            self._preview.marker_uvs = tf.marker_uvs
        self._frame_lbl.setText(f"{idx} / {max(0, len(self._frames_rgb) - 1)}")
        self._preview.update()

    def _load_demo_360(self) -> None:
        self._video_path = ""
        self._path_lbl.setText("360° Table Orbit Demo (24 frames, Equirectangular)")
        self._set_frames(generate_synthetic_360_table_frames(num_frames=24, width=320, height=160))
        self._preview.anchor_uv = (0.5, 0.65)
        self._preview.update()

    def _load_video_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select 360° Equirectangular Video",
            "",
            "Videos (*.mp4 *.mov *.mkv *.avi *.webm)",
        )
        if not path:
            return
        self._video_path = path
        self._path_lbl.setText(Path(path).name)
        frames: list[np.ndarray] = []
        try:
            import cv2  # type: ignore
            cap = cv2.VideoCapture(path)
            while len(frames) < 120:
                ok, bgr = cap.read()
                if not ok:
                    break
                bgr_sm = cv2.resize(bgr, (320, 160))
                frames.append(cv2.cvtColor(bgr_sm, cv2.COLOR_BGR2RGB))
            cap.release()
        except Exception:
            # Fallback via ffmpeg rawvideo pipe if cv2 is not installed
            try:
                cmd = [
                    "ffmpeg", "-v", "error", "-i", path,
                    "-vf", "scale=320:160", "-vframes", "90",
                    "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
                ]
                out = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
                frame_bytes = 320 * 160 * 3
                n_f = len(out) // frame_bytes
                for i in range(n_f):
                    chunk = np.frombuffer(out[i * frame_bytes:(i + 1) * frame_bytes], dtype=np.uint8)
                    frames.append(chunk.reshape((160, 320, 3)).copy())
            except Exception:
                pass
        if frames:
            self._set_frames(frames)
            self._status_lbl.setText(f"Loaded {len(frames)} 360° frames. Click on the table to set anchor.")
        else:
            self._status_lbl.setText("Could not decode video (install opencv-python or ffmpeg), or use '360° Table Demo'.")

    def _run_tracking(self) -> None:
        if not self._frames_gray:
            self._load_demo_360()
        doc = self._state.doc
        reframe = bool(self._mode_cb.currentData())
        self._tracked = track_equirect_frames_360(
            self._frames_gray,
            self._preview.anchor_uv,
            stage_w=float(doc.width),
            stage_h=float(doc.height),
            reframe_16_9=reframe,
        )
        self._apply_btn.setEnabled(bool(self._tracked))
        self._show_frame(self._frame_slider.value())
        self._status_lbl.setText(f"Tracked {len(self._tracked)} frames in 360° spherical space. Ready to Apply!")

    def _apply_to_scene(self) -> None:
        if not self._tracked:
            return
        doc = self._state.doc
        lid = str(self._target_cb.currentData() or "")
        target = doc.find_layer(lid) if lid else None
        reframe = bool(self._mode_cb.currentData())
        add_shadow = self._shadow_chk.isChecked()
        face_cam = self._face_cam_chk.isChecked()

        own_tx = self._state.begin_undo_transaction("Apply 360° Video Tracking")
        try:
            if self._video_path and os.path.exists(self._video_path):
                has_vid = any(isinstance(l, VideoLayer) and l.video_path == self._video_path for l in doc.layers)
                if not has_vid:
                    vlyr = VideoLayer(name=f"360° {Path(self._video_path).stem}", video_path=self._video_path)
                    doc.layers.insert(0, vlyr)

            if target is not None:
                target.face_camera = face_cam
                if add_shadow:
                    target.drop_shadow = True
                    target.perspective_shadow = True
                    target.shadow_offset = 12.0
                    target.shadow_blur = 14.0
                    target.shadow_opacity = 0.45
                for tf in self._tracked:
                    f = tf.frame_idx
                    target.tracks["x"].set_keyframe(f, tf.stage_x, InterpolationType.LINEAR)
                    target.tracks["y"].set_keyframe(f, tf.stage_y, InterpolationType.LINEAR)
                    target.tracks["scale_x"].set_keyframe(f, tf.scale_factor, InterpolationType.LINEAR)
                    target.tracks["scale_y"].set_keyframe(f, tf.scale_factor, InterpolationType.LINEAR)
                    target.tracks["rotate_y"].set_keyframe(f, tf.rotate_y_deg, InterpolationType.LINEAR)

            if reframe:
                for tf in self._tracked:
                    f = tf.frame_idx
                    doc.camera_tracks["pan_3d"].set_keyframe(f, tf.yaw_deg, InterpolationType.LINEAR)
                    doc.camera_tracks["tilt_3d"].set_keyframe(f, tf.pitch_deg, InterpolationType.LINEAR)
                    doc.camera_tracks["rotation"].set_keyframe(f, tf.roll_deg, InterpolationType.LINEAR)
        finally:
            if own_tx:
                self._state.commit_undo_transaction()
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()
        self._status_lbl.setText(f"Applied {len(self._tracked)} tracked keyframes to scene!")
        self.accept()
