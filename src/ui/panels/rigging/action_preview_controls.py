"""Dark Studio DCC timeline scrubber, pose keyframes mini-bar, and Animation Parameters card."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from src.core.presets.demo_actions import EASING_MODES
from src.ui.theme import is_light_mode


class ActionTimelineScrubber(QWidget):
    """Frame ruler (0..60) with keyframe ticks and draggable blue playhead pill."""

    frame_scrubbed = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(42)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._frame: int = 32
        self._total: int = 60
        self._keyframes: tuple[int, ...] = (0, 15, 30, 45, 60)
        self._dragging = False

    def set_range(self, total_frames: int) -> None:
        self._total = max(1, int(total_frames))
        self._frame = max(0, min(self._total, self._frame))
        self.update()

    def set_frame(self, frame: int) -> None:
        self._frame = max(0, min(self._total, int(frame)))
        self.update()

    def set_keyframes(self, keyframes: tuple[int, ...] | list[int]) -> None:
        self._keyframes = tuple(int(k) for k in keyframes)
        self.update()

    def _track_bounds(self) -> tuple[float, float]:
        margin = 16.0
        return margin, max(margin + 10.0, float(self.width()) - margin)

    def _frame_from_x(self, x: float) -> int:
        x0, x1 = self._track_bounds()
        t = max(0.0, min(1.0, (x - x0) / (x1 - x0)))
        return int(round(t * self._total))

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            f = self._frame_from_x(event.position().x())
            self._frame = f
            self.frame_scrubbed.emit(f)
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._dragging:
            f = self._frame_from_x(event.position().x())
            if f != self._frame:
                self._frame = f
                self.frame_scrubbed.emit(f)
                self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self._dragging:
            self._dragging = False
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        light = is_light_mode()
        w, h = float(self.width()), float(self.height())
        bg = QColor("#F1F5F9") if light else QColor("#141922")
        p.fillRect(self.rect(), bg)

        x0, x1 = self._track_bounds()
        span = x1 - x0
        rail_y = h - 10.0

        # Base tick rail
        p.setPen(QPen(QColor("#CBD5E1") if light else QColor("#2A3240"), 1.0))
        p.drawLine(int(x0), int(rail_y), int(x1), int(rail_y))

        font = QFont("Consolas", 8)
        font.setFamilies(["JetBrains Mono", "Consolas", "Inter"])
        p.setFont(font)
        tick_col = QColor("#64748B") if light else QColor("#6B778C")
        lbl_col = QColor("#334155") if light else QColor("#94A3B8")

        for i in range(self._total + 1):
            tx = x0 + (i / float(self._total)) * span
            is_major = (i % 5 == 0)
            tick_h = 8.0 if is_major else 4.0
            p.setPen(QPen(tick_col, 1.0))
            p.drawLine(int(tx), int(rail_y - tick_h), int(tx), int(rail_y))
            if is_major:
                p.setPen(lbl_col)
                p.drawText(QRectF(tx - 16.0, 4.0, 32.0, 14.0), Qt.AlignmentFlag.AlignCenter, str(i))

        # Keyframe markers (subtle vertical bars on ruler)
        for kf in self._keyframes:
            if 0 <= kf <= self._total:
                kx = x0 + (kf / float(self._total)) * span
                p.setPen(QPen(QColor("#94A3B8") if light else QColor("#CBD5E1"), 2.0))
                p.drawLine(int(kx), int(rail_y - 12.0), int(kx), int(rail_y + 2.0))

        # Electric blue active playhead pill
        px = x0 + (self._frame / float(self._total)) * span
        p.setPen(QPen(QColor("#2563EB"), 2.0))
        p.drawLine(int(px), 20, int(px), int(h))

        pill = QRectF(px - 13.0, 2.0, 26.0, 18.0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#2563EB"))
        p.drawRoundedRect(pill, 4.0, 4.0)
        p.setPen(QColor("#FFFFFF"))
        pf = QFont(font)
        pf.setBold(True)
        p.setFont(pf)
        p.drawText(pill, Qt.AlignmentFlag.AlignCenter, str(self._frame))
        p.end()


class PoseKeyframesBar(QWidget):
    """Clickable mini keyframe strip inside Animation Parameters."""

    keyframe_clicked = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._total: int = 60
        self._keyframes: tuple[int, ...] = (0, 15, 30, 38, 45, 52, 60)
        self._current_frame: int = 32

    def set_data(self, keyframes: tuple[int, ...] | list[int], total: int, current: int) -> None:
        self._keyframes = tuple(int(k) for k in keyframes)
        self._total = max(1, int(total))
        self._current_frame = max(0, min(self._total, int(current)))
        self.update()

    def set_current_frame(self, frame: int) -> None:
        self._current_frame = max(0, min(self._total, int(frame)))
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._keyframes:
            x0, x1 = 8.0, max(18.0, float(self.width()) - 8.0)
            target = ((event.position().x() - x0) / (x1 - x0)) * self._total
            nearest = min(self._keyframes, key=lambda k: abs(k - target))
            self.keyframe_clicked.emit(nearest)
            event.accept()
            return
        super().mousePressEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        light = is_light_mode()
        h = float(self.height())
        x0, x1 = 8.0, max(18.0, float(self.width()) - 8.0)
        mid_y = h * 0.5
        span = x1 - x0

        # Recessed track groove
        p.setPen(QPen(QColor("#CBD5E1") if light else QColor("#2A3240"), 1.0))
        p.setBrush(QColor("#E2E8F0") if light else QColor("#121720"))
        p.drawRoundedRect(QRectF(x0 - 4.0, mid_y - 3.5, span + 8.0, 7.0), 3.0, 3.0)

        # Active electric blue fill up to current frame
        cx = x0 + (self._current_frame / float(self._total)) * span
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#2563EB"))
        p.drawRoundedRect(QRectF(x0 - 2.0, mid_y - 2.0, max(4.0, cx - x0 + 2.0), 4.0), 2.0, 2.0)

        # Tick marks
        p.setPen(QPen(QColor("#475569") if not light else QColor("#94A3B8"), 1.0))
        for t in range(0, self._total + 1, 5):
            tx = x0 + (t / float(self._total)) * span
            p.drawLine(int(tx), int(mid_y - 4), int(tx), int(mid_y + 4))

        # Keyframe vertical markers
        for kf in self._keyframes:
            kx = x0 + (max(0, min(self._total, kf)) / float(self._total)) * span
            is_near = abs(kf - self._current_frame) <= 1
            col = QColor("#2563EB") if is_near else (QColor("#1E293B") if light else QColor("#CBD5E1"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(QRectF(kx - 2.4, mid_y - 8.5, 4.8, 17.0), 1.5, 1.5)
        p.end()


class AnimationParametersPanel(QFrame):
    """Collapsible right-side inspector card controlling live preview parameters."""

    speed_changed = Signal(float)
    easing_changed = Signal(str)
    stiffness_changed = Signal(int)
    weight_changed = Signal(int)
    keyframe_clicked = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("AnimParamsCard")
        self.setFixedWidth(188)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 9, 10, 10)
        root.setSpacing(6)

        self._title_lbl = QLabel("Animation Parameters")
        self._title_lbl.setObjectName("AnimParamsTitle")
        root.addWidget(self._title_lbl)

        # Speed row (0.1x – 3.0x)
        spd_hdr = QHBoxLayout()
        spd_hdr.setContentsMargins(0, 0, 0, 0)
        spd_hdr.addWidget(QLabel("Speed"))
        spd_hdr.addStretch()
        self._speed_val_lbl = QLabel("1.0x")
        self._speed_val_lbl.setObjectName("AnimMonoVal")
        spd_hdr.addWidget(self._speed_val_lbl)
        root.addLayout(spd_hdr)

        self._speed_slider = QSlider(Qt.Orientation.Horizontal)
        self._speed_slider.setRange(1, 30)  # 0.1x .. 3.0x
        self._speed_slider.setValue(10)
        self._speed_slider.valueChanged.connect(self._on_speed_slider)
        root.addWidget(self._speed_slider)

        # Easing dropdown
        root.addWidget(QLabel("Easing"))
        self._easing_combo = QComboBox()
        self._easing_combo.addItems(list(EASING_MODES))
        self._easing_combo.currentTextChanged.connect(self.easing_changed.emit)
        root.addWidget(self._easing_combo)

        # Stiffness row (0% – 100%)
        stf_hdr = QHBoxLayout()
        stf_hdr.setContentsMargins(0, 0, 0, 0)
        stf_hdr.addWidget(QLabel("Stiffness"))
        stf_hdr.addStretch()
        self._stiffness_val_lbl = QLabel("85%")
        self._stiffness_val_lbl.setObjectName("AnimMonoVal")
        stf_hdr.addWidget(self._stiffness_val_lbl)
        root.addLayout(stf_hdr)

        self._stiffness_slider = QSlider(Qt.Orientation.Horizontal)
        self._stiffness_slider.setRange(0, 100)
        self._stiffness_slider.setValue(85)
        self._stiffness_slider.valueChanged.connect(self._on_stiffness_slider)
        root.addWidget(self._stiffness_slider)

        # Weight row (0% – 100%)
        wt_hdr = QHBoxLayout()
        wt_hdr.setContentsMargins(0, 0, 0, 0)
        wt_hdr.addWidget(QLabel("Weight"))
        wt_hdr.addStretch()
        self._weight_val_lbl = QLabel("60%")
        self._weight_val_lbl.setObjectName("AnimMonoVal")
        wt_hdr.addWidget(self._weight_val_lbl)
        root.addLayout(wt_hdr)

        self._weight_slider = QSlider(Qt.Orientation.Horizontal)
        self._weight_slider.setRange(0, 100)
        self._weight_slider.setValue(60)
        self._weight_slider.valueChanged.connect(self._on_weight_slider)
        root.addWidget(self._weight_slider)

        # Pose Keyframes mini-bar
        root.addWidget(QLabel("Pose Keyframes"))
        self._kf_bar = PoseKeyframesBar()
        self._kf_bar.keyframe_clicked.connect(self.keyframe_clicked.emit)
        root.addWidget(self._kf_bar)

        self.apply_theme_styles()

    def apply_theme_styles(self) -> None:
        light = is_light_mode()
        bg = "rgba(255, 255, 255, 232)" if light else "rgba(24, 29, 38, 228)"
        border = "#CBD5E1" if light else "#2A3240"
        fg = "#0F172A" if light else "#E2E8F0"
        sub = "#475569" if light else "#94A3B8"
        inp_bg = "#F8FAFC" if light else "#222936"
        groove = "#CBD5E1" if light else "#2A3240"
        self.setStyleSheet(
            f"#AnimParamsCard {{ background-color: {bg}; border: 1px solid {border}; border-radius: 6px; }}"
            f"#AnimParamsTitle {{ color: {fg}; font-family: 'Inter', 'Kantumruy Pro', sans-serif; font-size: 11px; font-weight: 600; }}"
            f"QLabel {{ color: {sub}; font-family: 'Inter', 'Kantumruy Pro', sans-serif; font-size: 10px; background: transparent; }}"
            f"#AnimMonoVal {{ color: {fg}; font-family: 'JetBrains Mono', 'Consolas', monospace; font-size: 10px; font-weight: 600; }}"
            f"QComboBox {{ background-color: {inp_bg}; color: {fg}; border: 1px solid {border}; border-radius: 4px; padding: 3px 6px; font-size: 11px; }}"
            f"QComboBox QAbstractItemView {{ background-color: {inp_bg}; color: {fg}; selection-background-color: #2563EB; selection-color: #FFFFFF; }}"
            f"QSlider::groove:horizontal {{ height: 4px; background: {groove}; border-radius: 2px; }}"
            "QSlider::sub-page:horizontal { background: #2563EB; border-radius: 2px; }"
            "QSlider::handle:horizontal { width: 12px; height: 12px; margin: -4px 0; border-radius: 6px; background: #CBD5E1; border: 1px solid #475569; }"
            "QSlider::handle:horizontal:hover { background: #FFFFFF; border-color: #2563EB; }"
        )
        self._kf_bar.update()

    def _on_speed_slider(self, raw: int) -> None:
        spd = raw / 10.0
        self._speed_val_lbl.setText(f"{spd:.1f}x")
        self.speed_changed.emit(spd)

    def _on_stiffness_slider(self, raw: int) -> None:
        self._stiffness_val_lbl.setText(f"{raw}%")
        self.stiffness_changed.emit(raw)

    def _on_weight_slider(self, raw: int) -> None:
        self._weight_val_lbl.setText(f"{raw}%")
        self.weight_changed.emit(raw)

    def set_speed(self, spd: float) -> None:
        raw = max(1, min(30, int(round(spd * 10.0))))
        self._speed_slider.blockSignals(True)
        self._speed_slider.setValue(raw)
        self._speed_slider.blockSignals(False)
        self._speed_val_lbl.setText(f"{raw / 10.0:.1f}x")

    def set_easing(self, mode: str) -> None:
        self._easing_combo.blockSignals(True)
        idx = self._easing_combo.findText(mode)
        if idx >= 0:
            self._easing_combo.setCurrentIndex(idx)
        self._easing_combo.blockSignals(False)

    def set_stiffness(self, pct: int) -> None:
        val = max(0, min(100, int(pct)))
        self._stiffness_slider.blockSignals(True)
        self._stiffness_slider.setValue(val)
        self._stiffness_slider.blockSignals(False)
        self._stiffness_val_lbl.setText(f"{val}%")

    def set_weight(self, pct: int) -> None:
        val = max(0, min(100, int(pct)))
        self._weight_slider.blockSignals(True)
        self._weight_slider.setValue(val)
        self._weight_slider.blockSignals(False)
        self._weight_val_lbl.setText(f"{val}%")

    def set_keyframes(self, keyframes: tuple[int, ...] | list[int], total: int, current: int) -> None:
        self._kf_bar.set_data(keyframes, total, current)

    def set_current_frame(self, frame: int) -> None:
        self._kf_bar.set_current_frame(frame)
