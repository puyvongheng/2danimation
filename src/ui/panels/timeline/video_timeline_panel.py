from __future__ import annotations

import copy
import uuid

from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QMouseEvent, QPainter, QPainterPath, QPen, QPolygonF, QWheelEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QScrollBar,
    QSlider,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from src.core.model.layers import ImageLayer, VideoLayer
from src.core.model.types import AudioTrack, LayerType
from src.engine.renderer import _get_cached_image, _get_video_frame_qimage, render_to_qimage
from src.state.studio_state import StudioState
from src.ui.icons import make_action_icon, make_layer_type_icon
from src.ui.theme import is_light_mode


def _fmt_dur(frames: int, fps: int) -> str:
    sec = max(0, int(round(frames / max(1, fps))))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"


class _CapCutCanvas(QWidget):
    """Multi-track CapCut-style editor canvas: Video/Scenes, CC/Subtitles, Voice/Audio, and Overlay Layers."""

    LABEL_W = 136
    RULER_H = 24
    VIDEO_H = 44
    CC_H = 32
    VOICE_H = 38
    MUSIC_H = 38
    LAYER_H = 38

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._frame_w = 4.0
        self._view_start_frame = 0.0
        self._hscroll: QScrollBar | None = None
        self._scrubbing = False
        self._selected_clip: tuple[str, int] | None = None  # ("video"|"audio"|"cc"|"layer", idx)
        self._selected_clips: set[tuple[str, int]] = set()
        self._drag_clip: tuple[str, int, int, str] | None = None  # (kind, idx, start_mouse_frame, edge: "body"|"left"|"right")
        self._drag_orig_range: tuple[int, int] = (0, 0)
        self._drag_orig_src_start: int = 0
        self._drag_sub_before = None
        self._drag_aud_before = None
        self._thumb_cache: dict[int, QImage] = {}
        self._img_thumb_cache: dict[tuple[str, int], QImage] = {}
        self._vid_thumb_cache: dict[tuple[str, int, int], QImage] = {}
        self._kf_diamond_hits: list[tuple[str, int, int, float, float]] = []
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumHeight(self.RULER_H + self.VIDEO_H + self.CC_H + self.VOICE_H + self.MUSIC_H + self.LAYER_H + 28)

        self._state.scene_dirty.connect(self._invalidate_and_update)
        self._state.document_changed.connect(self._invalidate_and_update)
        self._state.frame_changed.connect(self._on_frame_changed)
        self._drag_row_reorder: tuple[int, int] | None = None
        self._group_stack: list[str] = []
        self._on_group_changed = None
        self._recompute_size()

    def _on_frame_changed(self, frame: int) -> None:
        vis_frames = max(1.0, (max(200, self.width()) - self.LABEL_W) / max(0.005, self._frame_w))
        if frame == 0:
            self._set_view_start(0.0)
        elif frame < self._view_start_frame or frame > self._view_start_frame + vis_frames * 0.92:
            self._set_view_start(max(0.0, float(frame) - vis_frames * 0.1))
        self.update()

    def _set_view_start(self, sf: float) -> None:
        total = max(1, self._state.doc.total_frames)
        vis_frames = max(1.0, (max(200, self.width()) - self.LABEL_W) / max(0.005, self._frame_w))
        max_sf = max(0.0, float(total) - vis_frames * 0.5)
        self._view_start_frame = max(0.0, min(max_sf, float(sf)))
        if self._hscroll is not None:
            self._hscroll.blockSignals(True)
            self._hscroll.setRange(0, max(0, int(round(max_sf))))
            self._hscroll.setPageStep(max(1, int(round(vis_frames))))
            self._hscroll.setValue(int(round(self._view_start_frame)))
            self._hscroll.blockSignals(False)

    def _active_container(self) -> tuple[object, list]:
        """Return (container_obj, layers_list) for the current group drill-down or root document."""
        while self._group_stack:
            grp = self._state.doc.find_layer(self._group_stack[-1])
            if grp is not None and hasattr(grp, "children"):
                return grp, grp.children
            self._group_stack.pop()
        return self._state.doc, self._state.doc.layers

    def enter_group(self, layer_id: str) -> bool:
        grp = self._state.doc.find_layer(layer_id)
        if grp is None or not (
            getattr(grp, "children", None) is not None
            and grp.layer_type in (LayerType.GROUP, LayerType.BONE, LayerType.SWITCH)
        ):
            return False
        if not self._group_stack or self._group_stack[-1] != layer_id:
            self._group_stack.append(layer_id)
        self._selected_clip = None
        self._recompute_size()
        if callable(self._on_group_changed):
            self._on_group_changed()
        return True

    def exit_group(self) -> bool:
        if not self._group_stack:
            return False
        self._group_stack.pop()
        self._selected_clip = None
        self._recompute_size()
        if callable(self._on_group_changed):
            self._on_group_changed()
        return True

    def _overlay_layers(self):
        _container, layers = self._active_container()
        return list(reversed([
            l for l in layers
            if l.layer_type not in (LayerType.VIDEO, LayerType.SUBTITLE)
        ]))

    def _video_layers(self):
        _container, layers = self._active_container()
        vids = [l for l in layers if l.layer_type == LayerType.VIDEO]
        if not vids and layers is not self._state.doc.layers:
            vids = [l for l in self._state.doc.layers if l.layer_type == LayerType.VIDEO]
        return vids

    @staticmethod
    def _video_clip_span(vl, total: int, doc_fps: int) -> tuple[int, int]:
        cs = max(0, max(int(getattr(vl, "start_frame", 0)), int(getattr(vl, "clip_start_frame", 0))))
        ce_raw = int(getattr(vl, "clip_end_frame", 0))
        if ce_raw > 0:
            ce = min(total - 1, max(cs + 1, ce_raw))
        else:
            v_fps = max(1.0, float(getattr(vl, "fps", doc_fps) or doc_fps))
            dur_f = int(getattr(vl, "duration_frames", 0))
            src_off = max(0, int(getattr(vl, "source_start_frame", 0)))
            rem_doc = int(round(max(1, dur_f - src_off) * (float(doc_fps) / v_fps))) if dur_f > 0 else total
            ce = min(total - 1, max(cs + 1, cs + rem_doc - 1))
        return cs, ce

    def _vid_lane_layout(self) -> tuple[dict[int, int], int]:
        doc = self._state.doc
        total = max(1, doc.total_frames)
        fps = max(1, doc.fps)
        spans = []
        for vi, vl in enumerate(self._video_layers()):
            cs, ce = self._video_clip_span(vl, total, fps)
            spans.append((vi, cs, ce + 1))
        return self._pack_lanes(spans)

    @staticmethod
    def _collect_layer_keyframes(lyr) -> list[int]:
        frames: set[int] = set()
        for tr in getattr(lyr, "tracks", {}).values():
            frames.update(tr.keyframe_frames())
        for tr in getattr(lyr, "point_tracks", {}).values():
            frames.update(tr.keyframe_frames())
        for tr in getattr(lyr, "bone_tracks", {}).values():
            frames.update(tr.keyframe_frames())
        act_tr = getattr(lyr, "active_child_track", None)
        if act_tr is not None:
            frames.update(act_tr.keyframe_frames())
        return sorted(frames)

    def _get_image_thumb(self, image_path: str, target_h: int) -> QImage | None:
        if not image_path:
            return None
        key = (image_path, max(16, int(target_h)))
        if key in self._img_thumb_cache:
            return self._img_thumb_cache[key]
        img = _get_cached_image(image_path)
        if img is None or img.isNull():
            return None
        th = max(16, int(target_h))
        scaled = img.scaledToHeight(th, Qt.TransformationMode.SmoothTransformation)
        if scaled.width() > 72:
            cx = max(0, (scaled.width() - 56) // 2)
            scaled = scaled.copy(cx, 0, min(56, scaled.width()), scaled.height())
        if len(self._img_thumb_cache) >= 160:
            self._img_thumb_cache.clear()
        self._img_thumb_cache[key] = scaled
        return scaled

    def _get_video_clip_thumb(self, vl, doc_frame: int, cs: int, target_h: int, doc_fps: int) -> QImage | None:
        vp = getattr(vl, "video_path", "")
        if not vp:
            return None
        v_fps = max(1.0, float(getattr(vl, "fps", doc_fps) or doc_fps))
        src_off = max(0, int(getattr(vl, "source_start_frame", 0)))
        vid_idx = src_off + int(round(max(0, doc_frame - cs) * (v_fps / max(1.0, float(doc_fps)))))
        dur_f = int(getattr(vl, "duration_frames", 0))
        if dur_f > 0:
            vid_idx = (vid_idx % dur_f) if getattr(vl, "loop", False) else min(dur_f - 1, vid_idx)
        th = max(16, int(target_h))
        key = (vp, vid_idx, th)
        if key in self._vid_thumb_cache:
            return self._vid_thumb_cache[key]
        v_img = _get_video_frame_qimage(vp, vid_idx)
        if v_img is None or v_img.isNull():
            return None
        scaled = v_img.scaledToHeight(th, Qt.TransformationMode.FastTransformation)
        if scaled.width() > 72:
            scaled = scaled.scaled(64, th, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation)
        if len(self._vid_thumb_cache) >= 180:
            self._vid_thumb_cache.clear()
        self._vid_thumb_cache[key] = scaled
        return scaled

    def _invalidate_and_update(self) -> None:
        if getattr(self._state, "is_interacting", False):
            return
        self._thumb_cache.clear()
        self._recompute_size()

    def _eff_frame_w(self) -> float:
        return self._frame_w

    @staticmethod
    def _pack_lanes(spans: list[tuple[int, int, int]]) -> tuple[dict[int, int], int]:
        """Greedily pack (index, start_frame, end_frame) clips into non-overlapping sub-lanes."""
        lane_ends: list[int] = []
        lane_by_idx: dict[int, int] = {}
        for idx, sf, ef in sorted(spans, key=lambda item: (item[1], item[0])):
            placed = -1
            for li, lend in enumerate(lane_ends):
                if lend <= sf:
                    placed = li
                    lane_ends[li] = ef
                    break
            if placed < 0:
                placed = len(lane_ends)
                lane_ends.append(ef)
            lane_by_idx[idx] = placed
        return lane_by_idx, max(1, len(lane_ends))

    def _lane_layout(self) -> tuple[dict[int, int], int, dict[int, int], int, dict[int, int], int]:
        """Compute dynamic sub-lane assignments and row counts for CC, Voice, and BG Music."""
        doc = self._state.doc
        cc_spans = [(i, max(0, sf), max(sf + 4, ef)) for i, (sf, ef, _txt) in enumerate(doc.subtitles)]
        voice_spans: list[tuple[int, int, int]] = []
        music_spans: list[tuple[int, int, int]] = []
        for i, tr in enumerate(doc.audio_tracks):
            sf = max(0, tr.start_frame)
            ef = max(sf + 8, sf + len(tr.waveform_peaks))
            if self._is_music_track(tr):
                music_spans.append((i, sf, ef))
            else:
                voice_spans.append((i, sf, ef))
        cc_lanes, n_cc = self._pack_lanes(cc_spans)
        voice_lanes, n_voice = self._pack_lanes(voice_spans)
        music_lanes, n_music = self._pack_lanes(music_spans)
        return cc_lanes, n_cc, voice_lanes, n_voice, music_lanes, n_music

    def _track_ys(self) -> tuple[int, int, int, int, int]:
        _vid_l, n_vid = self._vid_lane_layout()
        _cc_l, n_cc, _v_l, n_voice, _m_l, n_music = self._lane_layout()
        y_vid = self.RULER_H + 4
        y_cc = y_vid + n_vid * self.VIDEO_H + 4
        y_voice = y_cc + n_cc * self.CC_H + 4
        y_music = y_voice + n_voice * self.VOICE_H + 4
        y_layers = y_music + n_music * self.MUSIC_H + 4
        return (y_vid, y_cc, y_voice, y_music, y_layers)

    def _is_music_track(self, tr) -> bool:
        cat = str(getattr(tr, "category", "voice") or "voice").lower()
        return cat in ("bg", "bg_music") or str(getattr(tr, "id", "")).startswith("vis_")

    def _recompute_size(self) -> None:
        _vid_l, n_vid = self._vid_lane_layout()
        _cc_l, n_cc, _v_l, n_voice, _m_l, n_music = self._lane_layout()
        n_layers = max(1, len(self._overlay_layers()))
        h = (
            self.RULER_H
            + n_vid * self.VIDEO_H
            + n_cc * self.CC_H
            + n_voice * self.VOICE_H
            + n_music * self.MUSIC_H
            + n_layers * self.LAYER_H
            + 28
        )
        self.setMinimumHeight(h)
        self._set_view_start(self._view_start_frame)
        self.update()

    def zoom_by(self, factor: float) -> None:
        anchor_f = float(self._state.current_frame)
        old_fw = self._frame_w
        self._frame_w = max(0.003, min(36.0, self._frame_w * factor))
        if abs(self._frame_w - old_fw) > 1e-6:
            vis_w = max(200.0, float(self.width() - self.LABEL_W))
            # Keep playhead centered/in-view when zooming
            self._set_view_start(anchor_f - (vis_w * 0.35) / self._frame_w)
            self._thumb_cache.clear()
            self.update()

    def fit_all(self) -> None:
        total = max(1, self._state.doc.total_frames)
        vis_w = max(200.0, float(self.width() - self.LABEL_W - 24))
        self._frame_w = max(0.003, min(36.0, vis_w / total))
        self._set_view_start(0.0)
        self._thumb_cache.clear()
        self.update()

    def wheelEvent(self, event: QWheelEvent) -> None:
        dy = event.angleDelta().y()
        if dy == 0:
            return
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier or event.position().y() <= self.RULER_H + 8:
            self.zoom_by(1.22 if dy > 0 else 0.82)
        else:
            step = max(1.0, 60.0 / max(0.005, self._frame_w))
            self._set_view_start(self._view_start_frame - (dy / 120.0) * step)
            self.update()
        event.accept()

    def _frame_to_x(self, f: float) -> float:
        return self.LABEL_W + (f - self._view_start_frame) * self._frame_w

    def _x_to_frame(self, x: float) -> int:
        fw = max(0.003, self._frame_w)
        f = int(round(self._view_start_frame + (x - self.LABEL_W) / fw))
        return max(0, min(self._state.doc.total_frames - 1, f))

    def _get_thumb(self, frame: int) -> QImage:
        if frame not in self._thumb_cache:
            if len(self._thumb_cache) >= 160:
                self._thumb_cache.pop(next(iter(self._thumb_cache)))
            img = render_to_qimage(self._state.doc, float(frame), show_bones=False)
            self._thumb_cache[frame] = img.scaled(64, 36, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation)
        return self._thumb_cache[frame]

    def _draw_capcut_selection_and_kfs(
        self,
        p: QPainter,
        rect: QRectF,
        is_sel: bool,
        lyr,
        cs: int,
        ce: int,
        clip_kind: str,
        clip_idx: int,
        f_lo: int,
        f_hi: int,
    ) -> None:
        if is_sel:
            p.save()
            hw = min(10.0, max(5.0, rect.width() * 0.18))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor("#FFFFFF"), 2.2))
            p.drawRoundedRect(rect, 5.0, 5.0)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor("#FFFFFF")))
            left_h = QRectF(rect.left(), rect.top(), hw, rect.height())
            right_h = QRectF(rect.right() - hw, rect.top(), hw, rect.height())
            p.drawRoundedRect(left_h, 4.0, 4.0)
            p.drawRoundedRect(right_h, 4.0, 4.0)
            p.setPen(QPen(QColor("#334155"), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            cy_h = rect.center().y()
            grip_half = min(6.0, rect.height() * 0.22)
            p.drawLine(QPointF(left_h.center().x(), cy_h - grip_half), QPointF(left_h.center().x(), cy_h + grip_half))
            p.drawLine(QPointF(right_h.center().x(), cy_h - grip_half), QPointF(right_h.center().x(), cy_h + grip_half))
            p.restore()
        kfs = self._collect_layer_keyframes(lyr)
        if not kfs:
            return
        cy = rect.center().y()
        for kf_f in kfs:
            if not (cs <= kf_f <= ce) or kf_f < f_lo - 2 or kf_f > f_hi + 2:
                continue
            kx = self._frame_to_x(kf_f)
            if kx < rect.left() + 3.0 or kx > rect.right() - 3.0:
                if rect.width() >= 18.0 and kf_f == cs:
                    kx = rect.left() + 8.0
                else:
                    continue
            is_cur = (kf_f == self._state.current_frame)
            r = 5.6 if is_cur else 4.8
            p.save()
            p.setPen(QPen(QColor(15, 23, 42, 210), 1.3))
            p.setBrush(QBrush(QColor("#38BDF8" if is_cur else "#FFFFFF")))
            diamond = QPolygonF([
                QPointF(kx, cy - r),
                QPointF(kx + r, cy),
                QPointF(kx, cy + r),
                QPointF(kx - r, cy),
            ])
            p.drawPolygon(diamond)
            p.restore()
            self._kf_diamond_hits.append((clip_kind, clip_idx, kf_f, kx, cy))

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        try:
            self._paint_event_impl(_event, p)
        finally:
            if p.isActive():
                p.end()

    def _paint_event_impl(self, _event, p: QPainter) -> None:
        self._kf_diamond_hits = []
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        light = is_light_mode()
        w, h = self.width(), self.height()
        ev_r = _event.rect()
        doc = self._state.doc
        total = max(1, doc.total_frames)

        bg = "#F3F4F6" if light else "#14171D"
        lbl_bg = "#E5E7EB" if light else "#1E222A"
        ruler_bg = "#E5E7EB" if light else "#232730"
        txt_col = "#1E293B" if light else "#E6EDF3"
        grid_col = "#CBD5E1" if light else "#2A303C"

        p.fillRect(0, 0, w, h, QColor(bg))
        p.fillRect(0, 0, self.LABEL_W, h, QColor(lbl_bg))
        p.fillRect(self.LABEL_W, 0, w - self.LABEL_W, self.RULER_H, QColor(ruler_bg))

        fw = self._eff_frame_w()
        step = 1 if fw >= 20 else (5 if fw >= 8 else (10 if fw >= 4 else (25 if fw >= 1.5 else max(25, int(round(60.0 / max(0.003, fw)))))))
        f_lo = max(0, self._x_to_frame(float(max(self.LABEL_W, ev_r.left()))) - step)
        f_lo = (f_lo // step) * step
        f_hi = min(total, self._x_to_frame(float(ev_r.right())) + step + 1)
        p.save()
        p.setClipRect(QRectF(self.LABEL_W, 0, max(1, w - self.LABEL_W), h))
        for f in range(f_lo, f_hi, step):
            x = self._frame_to_x(f)
            p.setPen(QPen(QColor(grid_col), 1.0))
            p.drawLine(int(x), self.RULER_H, int(x), h)
            p.setPen(QPen(QColor("#64748B" if light else "#9DA5B4"), 1.0))
            p.drawText(int(x) + 3, 15, str(f))

        y_vid, y_cc, y_voice, y_music, y_layers = self._track_ys()
        overlays = self._overlay_layers()
        fps = max(1, doc.fps)

        # 1. Video / Scene Strip with viewport-culled live thumbnails (instant even for 5h+ movies)
        vid_layers = self._video_layers()
        vid_lanes, n_vid = self._vid_lane_layout()
        if vid_layers:
            for vi, vl in enumerate(vid_layers):
                cs, ce = self._video_clip_span(vl, total, fps)
                vx0, vx1 = self._frame_to_x(cs), self._frame_to_x(ce)
                if vx1 < ev_r.left() or vx0 > ev_r.right():
                    continue
                vy = y_vid + vid_lanes.get(vi, 0) * self.VIDEO_H
                vrect = QRectF(vx0, vy, max(24.0, vx1 - vx0), self.VIDEO_H - 4)
                is_sel = (
                    (("video", vi) in self._selected_clips)
                    or (self._selected_clip == ("video", vi))
                    or (vl.id in (self._state.selected_layer_ids or []))
                    or (self._state.selected_layer_id == vl.id)
                )
                p.setBrush(QBrush(QColor(30, 58, 138, 170 if vl.visible else 70)))
                p.setPen(QPen(QColor("#FFFFFF" if is_sel else "#3B82F6"), 2.0 if is_sel else 1.4))
                p.drawRoundedRect(vrect, 5.0, 5.0)
                p.save()
                p.setClipRect(vrect.adjusted(2, 2, -2, -2))
                th_h = max(16, int(self.VIDEO_H - 8))
                tx = max(vx0 + 2.0, float(ev_r.left()) - 66.0)
                if tx > vx0 + 2.0:
                    tx = (vx0 + 2.0) + max(0, int((tx - (vx0 + 2.0)) // 60.0)) * 60.0
                tx_end = min(vx1 - 2.0, float(ev_r.right()) + 66.0)
                while tx < tx_end:
                    tf = self._x_to_frame(tx)
                    thumb = self._get_video_clip_thumb(vl, tf, cs, th_h, fps)
                    if thumb is not None and not thumb.isNull():
                        p.drawImage(QPointF(tx, vy + 2), thumb)
                        tx += max(36.0, float(thumb.width()))
                    else:
                        tx += 58.0
                if not vl.visible:
                    p.fillRect(vrect.adjusted(2, 2, -2, -2), QColor(15, 23, 42, 145))
                dur_cnt = max(1, ce - cs + 1)
                dur_txt = f"{dur_cnt / float(fps):.1f}s" if dur_cnt < fps * 60 else _fmt_dur(dur_cnt, fps)
                vl_lbl = f"{dur_txt}  {vl.name}"
                badge_x = max(vx0 + (12.0 if is_sel else 5.0), float(ev_r.left()) + 6.0)
                if badge_x < vx1 - 16.0:
                    bw = min(max(44.0, len(vl_lbl) * 6.4 + 12.0), max(30.0, vx1 - badge_x - 6.0))
                    p.setBrush(QBrush(QColor(15, 23, 42, 175)))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.drawRoundedRect(QRectF(badge_x, vy + 4, bw, 15), 3.0, 3.0)
                    p.setPen(QPen(QColor("#F8FAFC"), 1.0))
                    p.drawText(QRectF(badge_x + 4, vy + 4, bw - 8, 15), Qt.AlignmentFlag.AlignVCenter, vl_lbl)
                p.restore()
                self._draw_capcut_selection_and_kfs(p, vrect, is_sel, vl, cs, ce, "video", vi, f_lo, f_hi)
        else:
            vid_end_f = total - 1
            vx0, vx1 = self._frame_to_x(0), self._frame_to_x(vid_end_f)
            vrect = QRectF(vx0, y_vid, max(40.0, vx1 - vx0), self.VIDEO_H - 4)
            p.setBrush(QBrush(QColor(37, 99, 235, 55)))
            p.setPen(QPen(QColor("#3B82F6"), 1.5))
            p.drawRoundedRect(vrect, 5.0, 5.0)
            p.save()
            p.setClipRect(vrect.adjusted(2, 2, -2, -2))
            thumb_step_px = 66.0
            vis_left = max(vx0 + 2.0, float(ev_r.left()) - thumb_step_px)
            k_start = max(0, int((vis_left - (vx0 + 2.0)) // thumb_step_px))
            tx = (vx0 + 2.0) + k_start * thumb_step_px
            tx_end = min(vx1 - 4.0, float(ev_r.right()) + thumb_step_px)
            while tx < tx_end:
                tf = self._x_to_frame(tx)
                thumb = self._get_thumb(tf)
                p.drawImage(QPointF(tx, y_vid + 2), thumb)
                tx += max(56.0, float(thumb.width()) + 2.0)
            p.restore()

        # 2. CC / Subtitle Clips (viewport-culled, dynamic sub-lanes when overlapping)
        cc_lanes, n_cc, voice_lanes, n_voice, music_lanes, n_music = self._lane_layout()
        for idx, (sf, ef, txt) in enumerate(doc.subtitles):
            cx0, cx1 = self._frame_to_x(max(0, sf)), self._frame_to_x(min(total - 1, max(sf + 4, ef)))
            if cx1 < ev_r.left() or cx0 > ev_r.right():
                continue
            cc_y = y_cc + cc_lanes.get(idx, 0) * self.CC_H
            crect = QRectF(cx0, cc_y, max(20.0, cx1 - cx0), self.CC_H - 4)
            is_sel = (("cc", idx) in self._selected_clips) or (self._selected_clip == ("cc", idx))
            p.setBrush(QBrush(QColor("#D97706" if is_sel else "#1E293B")))
            p.setPen(QPen(QColor("#FBBF24" if is_sel else "#3B82F6"), 2.0 if is_sel else 1.2))
            p.drawRoundedRect(crect, 4.0, 4.0)
            spk_id = doc.subtitle_speakers.get(idx, "")
            spk_lyr = doc.find_layer(spk_id) if spk_id else None
            dur_s = _fmt_dur(max(1, ef - sf), fps)
            lbl = f"#{idx + 1} [{spk_lyr.name}] {txt} ({dur_s})" if spk_lyr is not None else f"#{idx + 1} {txt} ({dur_s})"
            p.save()
            p.setClipRect(crect.adjusted(4, 0, -4, 0))
            p.setPen(QPen(QColor("#FFFFFF" if is_sel else txt_col), 1.0))
            p.drawText(crect.adjusted(5, 0, -4, 0), Qt.AlignmentFlag.AlignVCenter, lbl)
            p.restore()

        # 3. Voice / Audio Clips & BG Music Clips on separate dynamic sub-lanes (viewport-culled)
        for idx, track in enumerate(doc.audio_tracks):
            is_mus = self._is_music_track(track)
            row_h = self.MUSIC_H if is_mus else self.VOICE_H
            lane_idx = music_lanes.get(idx, 0) if is_mus else voice_lanes.get(idx, 0)
            row_y = (y_music if is_mus else y_voice) + lane_idx * row_h
            sf = max(0, track.start_frame)
            ef = max(sf + 8, sf + len(track.waveform_peaks))
            ax0, ax1 = self._frame_to_x(sf), self._frame_to_x(min(total - 1, ef))
            if ax1 < ev_r.left() or ax0 > ev_r.right():
                continue
            arect = QRectF(ax0, row_y, max(18.0, ax1 - ax0), row_h - 4)
            is_sel = (("audio", idx) in self._selected_clips) or (self._selected_clip == ("audio", idx))
            if is_mus:
                p.setBrush(QBrush(QColor(16, 185, 129, 85 if is_sel else 55)))
                p.setPen(QPen(QColor("#34D399" if is_sel else "#10B981"), 2.0 if is_sel else 1.3))
                wf_col = "#059669" if light else "#34D399"
            else:
                p.setBrush(QBrush(QColor(14, 165, 233, 85 if is_sel else 55)))
                p.setPen(QPen(QColor("#00E5FF" if is_sel else "#0EA5E9"), 2.0 if is_sel else 1.3))
                wf_col = "#0284C7" if light else "#38BDF8"
            p.drawRoundedRect(arect, 4.0, 4.0)
            p.save()
            p.setClipRect(arect.adjusted(2, 1, -2, -1))
            p.setPen(QPen(QColor(wf_col), 1.4))
            mid_y = row_y + (row_h - 4) * 0.55
            max_bar = max(6.0, (row_h - 10) * 0.44)
            off_lo = max(0, f_lo - sf)
            off_hi = min(len(track.waveform_peaks), f_hi - sf)
            for off in range(off_lo, off_hi):
                peak = float(track.waveform_peaks[off])
                if peak < 0.045:
                    continue
                fx = self._frame_to_x(sf + off)
                if fx > arect.right() - 2:
                    break
                bar = min(max_bar, ((peak - 0.045) / 0.955) * max_bar)
                if bar >= 1.5:
                    p.drawLine(int(fx), int(mid_y - bar), int(fx), int(mid_y + bar))
            p.setPen(QPen(QColor(txt_col), 1.0))
            p.drawText(arect.adjusted(5, 2, -4, -14), Qt.AlignmentFlag.AlignLeft, track.name[:20])
            p.restore()

        # 4. Overlay Layers (Images show thumbnail strip + badge, Vectors/Text/Characters show purple CapCut bars)
        for li, lyr in enumerate(overlays):
            ly = y_layers + li * self.LAYER_H
            cs = max(0, getattr(lyr, "clip_start_frame", 0))
            ce_raw = getattr(lyr, "clip_end_frame", 0)
            ce = (total - 1) if ce_raw <= 0 else min(total - 1, max(cs + 4, ce_raw))
            lx0, lx1 = self._frame_to_x(cs), self._frame_to_x(ce)
            if lx1 < ev_r.left() or lx0 > ev_r.right():
                continue
            lrect = QRectF(lx0, ly, max(24.0, lx1 - lx0), self.LAYER_H - 4)
            is_sel = (
                (("layer", li) in self._selected_clips)
                or (self._selected_clip == ("layer", li))
                or (lyr.id in (self._state.selected_layer_ids or []))
                or (self._state.selected_layer_id == lyr.id)
            )
            thumb = (
                self._get_image_thumb(getattr(lyr, "image_path", ""), max(18, int(lrect.height() - 4)))
                if isinstance(lyr, ImageLayer)
                else None
            )
            if thumb is not None and not thumb.isNull():
                p.setBrush(QBrush(QColor(30, 41, 59, 220)))
                p.setPen(QPen(QColor("#FFFFFF" if is_sel else "#8B5CF6"), 2.0 if is_sel else 1.2))
                p.drawRoundedRect(lrect, 5.0, 5.0)
                p.save()
                p.setClipRect(lrect.adjusted(2, 2, -2, -2))
                tile_w = max(20.0, float(thumb.width()))
                tx_i = lrect.left() + 2.0
                if ev_r.left() > tx_i + tile_w:
                    tx_i += int((ev_r.left() - tx_i) // tile_w) * tile_w
                tx_lim = min(lrect.right() - 2.0, float(ev_r.right()) + tile_w)
                while tx_i < tx_lim:
                    p.drawImage(QPointF(tx_i, lrect.top() + 2.0), thumb)
                    tx_i += tile_w
                if not lyr.visible:
                    p.fillRect(lrect.adjusted(2, 2, -2, -2), QColor(15, 23, 42, 150))
                dur_cnt = max(1, ce - cs + 1)
                dur_s = f"{dur_cnt / float(fps):.1f}s" if dur_cnt < fps * 60 else _fmt_dur(dur_cnt, fps)
                img_lbl = f"{dur_s}  {lyr.name}"
                bx = max(lrect.left() + (12.0 if is_sel else 4.0), float(ev_r.left()) + 4.0)
                if bx < lrect.right() - 14.0:
                    bw = min(max(36.0, len(img_lbl) * 6.3 + 10.0), max(24.0, lrect.right() - bx - 4.0))
                    p.setBrush(QBrush(QColor(15, 23, 42, 175)))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.drawRoundedRect(QRectF(bx, lrect.top() + 3.0, bw, 15.0), 3.0, 3.0)
                    p.setPen(QPen(QColor("#FFFFFF"), 1.0))
                    p.drawText(QRectF(bx + 4.0, lrect.top() + 3.0, bw - 8.0, 15.0), Qt.AlignmentFlag.AlignVCenter, img_lbl)
                p.restore()
            else:
                fill_col = QColor(124, 58, 237, 215 if lyr.visible else 90)
                border_col = QColor("#FFFFFF" if is_sel else "#A78BFA")
                p.setBrush(QBrush(fill_col))
                p.setPen(QPen(border_col, 2.0 if is_sel else 1.2))
                p.drawRoundedRect(lrect, 5.0, 5.0)
                p.save()
                pad_l = 12.0 if is_sel else 6.0
                p.setClipRect(lrect.adjusted(pad_l, 0, -pad_l, 0))
                p.setPen(QPen(QColor("#FFFFFF" if lyr.visible else "#CBD5E1"), 1.0))
                ch_list = getattr(lyr, "children", None)
                grp_hint = f"  ▸ {len(ch_list)} layers (2x Click)" if (ch_list is not None and lyr.layer_type in (LayerType.GROUP, LayerType.BONE, LayerType.SWITCH)) else ""
                p.drawText(lrect.adjusted(pad_l + 2.0, 0, -6, 0), Qt.AlignmentFlag.AlignVCenter, f"{lyr.name} ({_fmt_dur(ce - cs + 1, fps)}){grp_hint}")
                p.restore()
            self._draw_capcut_selection_and_kfs(p, lrect, is_sel, lyr, cs, ce, "layer", li, f_lo, f_hi)

        # 5. Curved non-overlapping red relationship wires (CC <-> SRT Voice, Voice/Audio <-> Audio Spectrum)
        link_pen = QPen(QColor("#EF4444"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        link_brush = QBrush(QColor("#EF4444"))

        def _draw_wire(x0: float, y0: float, x1: float, y1: float, bulge: float) -> None:
            wp = QPainterPath(QPointF(x0, y0))
            mid_y = (y0 + y1) * 0.5
            wp.cubicTo(QPointF(x0 + bulge, y0 + (y1 - y0) * 0.25), QPointF(x1 + bulge, mid_y + (y1 - y0) * 0.25), QPointF(x1, y1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(link_pen)
            p.drawPath(wp)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(link_brush)
            p.drawEllipse(QPointF(x0, y0), 3.0, 3.0)
            p.drawEllipse(QPointF(x1, y1), 3.0, 3.0)

        # 5a. CC / Subtitles <-> SRT Voice / Audio (offset +10px, curve left/right)
        for cc_idx, (sf_c, ef_c, _txt) in enumerate(doc.subtitles):
            for tr_idx, tr in enumerate(doc.audio_tracks):
                if (str(getattr(tr, "id", "")).startswith("srt_") or bool(getattr(tr, "character_id", ""))) and sf_c <= tr.start_frame <= ef_c:
                    lx = self._frame_to_x(tr.start_frame) + 10.0
                    if ev_r.left() <= lx <= ev_r.right():
                        cc_mid_y = y_cc + cc_lanes.get(cc_idx, 0) * self.CC_H + (self.CC_H - 4) * 0.5
                        v_mid_y = y_voice + voice_lanes.get(tr_idx, 0) * self.VOICE_H + (self.VOICE_H - 4) * 0.5
                        _draw_wire(lx, cc_mid_y, lx, v_mid_y, 10.0)
                    break

        # 5b. Voice / Audio <-> AudioVisualizerLayer (offset +22px, wider S-curve so it never overlaps 5a)
        from src.core.model.layers import AudioVisualizerLayer
        for li, lyr in enumerate(overlays):
            if not isinstance(lyr, AudioVisualizerLayer):
                continue
            for tr_idx, tr in enumerate(doc.audio_tracks):
                if (getattr(lyr, "audio_track_id", "") and lyr.audio_track_id == tr.id) or (
                    getattr(lyr, "audio_path", "") and lyr.audio_path == tr.file_path
                ):
                    cs = max(0, getattr(lyr, "clip_start_frame", 0))
                    lx_a = self._frame_to_x(max(0, tr.start_frame)) + 22.0
                    lx_l = self._frame_to_x(cs) + 22.0
                    if max(lx_a, lx_l) + 24.0 >= ev_r.left() and min(lx_a, lx_l) - 24.0 <= ev_r.right():
                        is_mus = self._is_music_track(tr)
                        src_lane = music_lanes.get(tr_idx, 0) if is_mus else voice_lanes.get(tr_idx, 0)
                        src_y = (
                            (y_music + src_lane * self.MUSIC_H + (self.MUSIC_H - 4) * 0.5)
                            if is_mus
                            else (y_voice + src_lane * self.VOICE_H + (self.VOICE_H - 4) * 0.5)
                        )
                        _draw_wire(lx_a, src_y, lx_l, y_layers + li * self.LAYER_H + (self.LAYER_H - 4) * 0.5, 18.0)
                    break

        if getattr(self, "_drag_row_reorder", None) is not None and overlays:
            orig_li, target_li = self._drag_row_reorder
            drop_y = y_layers + (target_li + (1 if target_li > orig_li else 0)) * self.LAYER_H
            p.setPen(QPen(QColor("#38BDF8"), 2.5))
            p.drawLine(0, int(drop_y), w, int(drop_y))

        # Playhead
        px = self._frame_to_x(self._state.current_frame)
        p.setPen(QPen(QColor("#EF4444"), 2.0))
        p.drawLine(int(px), 0, int(px), h)
        p.setBrush(QColor("#EF4444"))
        p.drawPolygon(QPolygonF([QPointF(px - 5, 0), QPointF(px + 5, 0), QPointF(px, 9)]))
        p.restore()

        # Left track labels drawn on top so scrolled clips never bleed over headers
        p.fillRect(0, 0, self.LABEL_W, h, QColor(lbl_bg))
        p.setPen(QPen(QColor("#334155" if not is_light_mode() else "#CBD5E1"), 1.0))
        p.drawLine(self.LABEL_W - 1, 0, self.LABEL_W - 1, h)
        p.setPen(QPen(QColor(txt_col), 1.0))

        def _draw_track_hdr(ic_kind: str, y_row: int, row_h: int, label_txt: str) -> None:
            ic_sz = 14
            iy = y_row + (row_h - ic_sz) // 2
            make_action_icon(ic_kind).paint(p, QRect(8, iy, ic_sz, ic_sz))
            p.setPen(QPen(QColor(txt_col), 1.0))
            p.drawText(QRect(26, y_row, self.LABEL_W - 30, row_h), Qt.AlignmentFlag.AlignVCenter, label_txt)

        for lane in range(n_vid):
            _draw_track_hdr("video_track", y_vid + lane * self.VIDEO_H, self.VIDEO_H, "Video / Scene" if lane == 0 else f"Video #{lane + 1}")
        for lane in range(n_cc):
            _draw_track_hdr("cc_subtitles", y_cc + lane * self.CC_H, self.CC_H, "CC / Subtitles" if lane == 0 else f"CC #{lane + 1}")
        for lane in range(n_voice):
            _draw_track_hdr("voice_track", y_voice + lane * self.VOICE_H, self.VOICE_H, "Voice / Audio" if lane == 0 else f"Voice #{lane + 1}")
        for lane in range(n_music):
            _draw_track_hdr("music_track", y_music + lane * self.MUSIC_H, self.MUSIC_H, "BG Music" if lane == 0 else f"Music #{lane + 1}")
        for li, lyr in enumerate(overlays):
            ly = y_layers + li * self.LAYER_H
            iy = ly + (self.LAYER_H - 14) // 2
            if lyr.visible:
                make_action_icon("vis").paint(p, QRect(6, iy, 13, 13))
            else:
                p.setPen(QPen(QColor("#64748B"), 1.2))
                p.drawEllipse(QPointF(12.5, ly + self.LAYER_H * 0.5), 3.2, 3.2)
            make_layer_type_icon(lyr.layer_type).paint(p, QRect(23, iy, 14, 14))
            p.setPen(QPen(QColor("#94A3B8" if not lyr.visible else txt_col), 1.0))
            p.drawText(QRect(41, ly, self.LABEL_W - 45, self.LAYER_H), Qt.AlignmentFlag.AlignVCenter, lyr.name[:12])

    def _apply_clip_selection(self, kind: str, idx: int, mods: Qt.KeyboardModifier, overlays: list | None = None) -> None:
        item = (kind, idx)
        ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
        shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)
        if ctrl:
            if item in self._selected_clips:
                self._selected_clips.remove(item)
                self._selected_clip = next(iter(self._selected_clips), None)
            else:
                self._selected_clips.add(item)
                self._selected_clip = item
        elif shift and self._selected_clip is not None and self._selected_clip[0] == kind:
            lo, hi = sorted((self._selected_clip[1], idx))
            for i in range(lo, hi + 1):
                self._selected_clips.add((kind, i))
            self._selected_clip = item
        else:
            self._selected_clips = {item}
            self._selected_clip = item
        if kind in ("layer", "video") and overlays is not None:
            lids = [overlays[i].id for k, i in sorted(self._selected_clips) if k == kind and 0 <= i < len(overlays)]
            if 0 <= idx < len(overlays):
                self._state.select_layer(overlays[idx].id)
            self._state.selected_layer_ids = lids
            self._state.selection_changed.emit()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        x, y = event.position().x(), event.position().y()
        mods = event.modifiers()
        y_vid, y_cc, y_voice, y_music, y_layers = self._track_ys()
        overlays = self._overlay_layers()
        doc = self._state.doc
        total = max(1, doc.total_frames)

        if x < self.LABEL_W:
            if y >= y_layers:
                li = int((y - y_layers) // self.LAYER_H)
                if 0 <= li < len(overlays):
                    lyr = overlays[li]
                    if x <= 28:
                        self._state.begin_undo_transaction("Toggle Layer Visibility")
                        lyr.visible = not lyr.visible
                        self._state.commit_undo_transaction()
                    elif not (mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)):
                        self._drag_row_reorder = (li, li)
                        self.setCursor(Qt.CursorShape.SizeVerCursor)
                    self._apply_clip_selection("layer", li, mods, overlays)
                    self._state.scene_dirty.emit()
                    self.update()
            return

        f = self._x_to_frame(x)
        vid_layers = self._video_layers()
        vid_lanes, n_vid = self._vid_lane_layout()
        cc_lanes, n_cc, voice_lanes, n_voice, music_lanes, n_music = self._lane_layout()
        fps = max(1, doc.fps)

        for ckind, cidx, kf_f, kx, ky in getattr(self, "_kf_diamond_hits", []):
            if abs(x - kx) <= 7.5 and abs(y - ky) <= 7.5:
                targets = vid_layers if ckind == "video" else (overlays if ckind == "layer" else None)
                self._apply_clip_selection(ckind, cidx, mods, targets)
                self._state.set_frame(kf_f)
                self.update()
                return

        if y_vid <= y < y_vid + n_vid * self.VIDEO_H and vid_layers:
            clicked_lane = int((y - y_vid) // self.VIDEO_H)
            for vi, vl in enumerate(vid_layers):
                if vid_lanes.get(vi, 0) != clicked_lane:
                    continue
                cs, ce = self._video_clip_span(vl, total, fps)
                vx0, vx1 = self._frame_to_x(cs), self._frame_to_x(ce)
                if vx0 - 8 <= x <= vx1 + 8:
                    edge = "left" if abs(x - vx0) <= 9 else ("right" if abs(x - vx1) <= 9 else "body")
                    self._apply_clip_selection("video", vi, mods, vid_layers)
                    self._drag_clip = ("video", vi, f, edge)
                    self._drag_orig_range = (cs, ce)
                    self._drag_orig_src_start = int(getattr(vl, "source_start_frame", 0))
                    self._drag_sub_before = self._state.snapshot_subtitles()
                    self._drag_aud_before = self._state.snapshot_audio_tracks()
                    self._state.begin_undo_transaction("Adjust Video Clip Timing")
                    self.update()
                    return
        elif y_cc <= y < y_cc + n_cc * self.CC_H:
            clicked_lane = int((y - y_cc) // self.CC_H)
            for idx, (sf, ef, _txt) in enumerate(doc.subtitles):
                if cc_lanes.get(idx, 0) == clicked_lane and sf <= f <= max(sf + 4, ef):
                    self._apply_clip_selection("cc", idx, mods)
                    self._drag_clip = ("cc", idx, f, "body")
                    self._drag_orig_range = (sf, ef)
                    self._drag_sub_before = self._state.snapshot_subtitles()
                    self._drag_aud_before = self._state.snapshot_audio_tracks()
                    self._state.begin_undo_transaction("Move Subtitle Clip")
                    self.update()
                    return
        elif (y_voice <= y < y_voice + n_voice * self.VOICE_H) or (y_music <= y < y_music + n_music * self.MUSIC_H):
            want_music = (y_music <= y < y_music + n_music * self.MUSIC_H)
            clicked_lane = int(((y - y_music) // self.MUSIC_H) if want_music else ((y - y_voice) // self.VOICE_H))
            lane_map = music_lanes if want_music else voice_lanes
            for idx, tr in enumerate(doc.audio_tracks):
                if self._is_music_track(tr) != want_music or lane_map.get(idx, 0) != clicked_lane:
                    continue
                sf = tr.start_frame
                ef = max(sf + 8, sf + len(tr.waveform_peaks))
                if sf <= f <= ef:
                    self._apply_clip_selection("audio", idx, mods)
                    self._drag_clip = ("audio", idx, f, "body")
                    self._drag_orig_range = (sf, ef)
                    self._drag_sub_before = self._state.snapshot_subtitles()
                    self._drag_aud_before = self._state.snapshot_audio_tracks()
                    self._state.begin_undo_transaction("Move Music Clip" if want_music else "Move Voice Clip")
                    self.update()
                    return
        elif y >= y_layers:
            li = int((y - y_layers) // self.LAYER_H)
            if 0 <= li < len(overlays):
                lyr = overlays[li]
                cs = max(0, getattr(lyr, "clip_start_frame", 0))
                ce_raw = getattr(lyr, "clip_end_frame", 0)
                ce = (total - 1) if ce_raw <= 0 else min(total - 1, max(cs + 4, ce_raw))
                lx0, lx1 = self._frame_to_x(cs), self._frame_to_x(ce)
                if lx0 - 8 <= x <= lx1 + 8:
                    edge = "left" if abs(x - lx0) <= 8 else ("right" if abs(x - lx1) <= 8 else "body")
                    self._apply_clip_selection("layer", li, mods, overlays)
                    self._drag_clip = ("layer", li, f, edge)
                    self._drag_orig_range = (cs, ce)
                    self._drag_sub_before = self._state.snapshot_subtitles()
                    self._drag_aud_before = self._state.snapshot_audio_tracks()
                    self._state.begin_undo_transaction("Adjust Layer Clip Timing")
                    self.update()
                    return

        self._selected_clip = None
        self._selected_clips.clear()
        self._scrubbing = True
        self._state.set_frame(f)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if getattr(self, "_drag_row_reorder", None) is not None:
            _yv, _yc, _yvo, _ym, y_layers = self._track_ys()
            overlays = self._overlay_layers()
            if overlays:
                orig_li, _ = self._drag_row_reorder
                target_li = max(0, min(len(overlays) - 1, int((event.position().y() - y_layers) // self.LAYER_H)))
                self._drag_row_reorder = (orig_li, target_li)
                self.update()
            return
        x = event.position().x()
        f = self._x_to_frame(x)
        if self._drag_clip is not None:
            kind, idx, start_f, edge = self._drag_clip
            delta = f - start_f
            orig_sf, orig_ef = self._drag_orig_range
            new_sf = max(0, orig_sf + delta)
            if kind == "video":
                vid_layers = self._video_layers()
                if 0 <= idx < len(vid_layers):
                    vl = vid_layers[idx]
                    doc = self._state.doc
                    total = max(1, doc.total_frames)
                    doc_fps = max(1.0, float(doc.fps))
                    v_fps = max(1.0, float(getattr(vl, "fps", doc_fps) or doc_fps))
                    orig_src = max(0, int(getattr(self, "_drag_orig_src_start", 0)))
                    if edge == "left":
                        new_cs = max(0, min(orig_ef - 2, orig_sf + delta))
                        src_delta = int(round((new_cs - orig_sf) * (v_fps / doc_fps)))
                        if orig_src + src_delta < 0:
                            src_delta = -orig_src
                            new_cs = max(0, orig_sf + int(round(src_delta * (doc_fps / v_fps))))
                        vl.clip_start_frame = new_cs
                        vl.start_frame = new_cs
                        vl.clip_end_frame = orig_ef
                        vl.source_start_frame = max(0, orig_src + src_delta)
                    elif edge == "right":
                        dur_f = int(getattr(vl, "duration_frames", 0))
                        if dur_f > 0 and not getattr(vl, "loop", False):
                            rem_doc = int(round(max(2, dur_f - orig_src) * (doc_fps / v_fps)))
                            max_ce = min(total - 1, orig_sf + rem_doc - 1)
                        else:
                            max_ce = total - 1
                        vl.clip_start_frame = orig_sf
                        vl.start_frame = orig_sf
                        vl.clip_end_frame = max(orig_sf + 2, min(max_ce, orig_ef + delta))
                    else:
                        dur = max(2, orig_ef - orig_sf)
                        ns = max(0, min(max(0, total - 1 - dur), orig_sf + delta))
                        vl.clip_start_frame = ns
                        vl.start_frame = ns
                        vl.clip_end_frame = min(total - 1, ns + dur)
                    self._state.scene_dirty.emit()
            elif kind == "audio" and 0 <= idx < len(self._state.doc.audio_tracks):
                tr = self._state.doc.audio_tracks[idx]
                old_sf = tr.start_frame
                tr.start_frame = new_sf
                shift = new_sf - old_sf
                if shift != 0:
                    from src.core.model.layers import AudioVisualizerLayer, SwitchLayer
                    old_ef = old_sf + max(8, len(getattr(tr, "waveform_peaks", []) or []))
                    for lyr in self._state.doc.layers:
                        if isinstance(lyr, AudioVisualizerLayer) and (
                            (getattr(lyr, "audio_track_id", "") and lyr.audio_track_id == tr.id)
                            or (getattr(lyr, "audio_path", "") and lyr.audio_path == tr.file_path)
                        ):
                            lyr.start_frame = new_sf
                            lyr.clip_start_frame = new_sf
                            if getattr(lyr, "clip_end_frame", 0) > 0:
                                lyr.clip_end_frame = max(new_sf + 4, lyr.clip_end_frame + shift)

                    def _shift_mouth_switches(items) -> None:
                        for ch in items:
                            if isinstance(ch, SwitchLayer):
                                linked_id = getattr(ch, "lipsync_audio_id", "")
                                if linked_id == tr.id or not linked_id:
                                    moved_any = False
                                    for kf in ch.active_child_track.keyframes:
                                        if old_sf <= kf.frame <= old_ef:
                                            kf.frame = max(0, kf.frame + shift)
                                            moved_any = True
                                    if moved_any:
                                        ch.active_child_track.keyframes.sort(key=lambda k: k.frame)
                            if getattr(ch, "children", None):
                                _shift_mouth_switches(ch.children)

                    _shift_mouth_switches(self._state.doc.layers)
                self._state.scene_dirty.emit()
                self._recompute_size()
            elif kind == "cc" and 0 <= idx < len(self._state.doc.subtitles):
                dur = max(1, orig_ef - orig_sf)
                old_sf_c, old_ef_c, txt = self._state.doc.subtitles[idx]
                self._state.doc.subtitles[idx] = (new_sf, new_sf + dur, txt)
                shift_c = new_sf - old_sf_c
                if shift_c != 0:
                    for tr in self._state.doc.audio_tracks:
                        if (str(getattr(tr, "id", "")).startswith("srt_") or bool(getattr(tr, "character_id", ""))) and old_sf_c <= tr.start_frame <= old_ef_c:
                            tr.start_frame = max(0, tr.start_frame + shift_c)
                self._state.scene_dirty.emit()
                self._recompute_size()
            elif kind == "layer":
                overlays = self._overlay_layers()
                if 0 <= idx < len(overlays):
                    lyr = overlays[idx]
                    total = max(1, self._state.doc.total_frames)
                    if edge == "left":
                        lyr.clip_start_frame = max(0, min(orig_ef - 4, orig_sf + delta))
                        if getattr(lyr, "clip_end_frame", 0) <= 0:
                            lyr.clip_end_frame = orig_ef
                    elif edge == "right":
                        lyr.clip_end_frame = max(orig_sf + 4, min(total - 1, orig_ef + delta))
                    else:
                        dur = max(4, orig_ef - orig_sf)
                        if dur >= total - 1:
                            ns = max(0, min(total - 5, orig_sf + delta))
                            lyr.clip_start_frame = ns
                            lyr.clip_end_frame = total - 1
                        else:
                            ns = max(0, min(total - 1 - dur, orig_sf + delta))
                            lyr.clip_start_frame = ns
                            lyr.clip_end_frame = min(total - 1, ns + dur)
                    from src.core.model.layers import AudioVisualizerLayer
                    if isinstance(lyr, AudioVisualizerLayer):
                        lyr.start_frame = lyr.clip_start_frame
                        for tr in self._state.doc.audio_tracks:
                            if (getattr(lyr, "audio_track_id", "") and lyr.audio_track_id == tr.id) or (
                                getattr(lyr, "audio_path", "") and lyr.audio_path == tr.file_path
                            ):
                                tr.start_frame = lyr.clip_start_frame
                    self._state.scene_dirty.emit()
            self.update()
            return
        if self._scrubbing:
            self._state.set_frame(f)
            return
        # Hover cursor feedback for left/right trim handles
        y = event.position().y()
        y_vid, _yc, _yvo, _ym, y_layers = self._track_ys()
        vid_lanes, n_vid = self._vid_lane_layout()
        if x >= self.LABEL_W and y_vid <= y < y_vid + n_vid * self.VIDEO_H:
            vid_layers = self._video_layers()
            clicked_lane = int((y - y_vid) // self.VIDEO_H)
            doc = self._state.doc
            total = max(1, doc.total_frames)
            fps = max(1, doc.fps)
            for vi, vl in enumerate(vid_layers):
                if vid_lanes.get(vi, 0) != clicked_lane:
                    continue
                cs, ce = self._video_clip_span(vl, total, fps)
                vx0, vx1 = self._frame_to_x(cs), self._frame_to_x(ce)
                if abs(x - vx0) <= 9 or abs(x - vx1) <= 9:
                    self.setCursor(Qt.CursorShape.SizeHorCursor)
                    return
        if x >= self.LABEL_W and y >= y_layers:
            overlays = self._overlay_layers()
            li = int((y - y_layers) // self.LAYER_H)
            if 0 <= li < len(overlays):
                lyr = overlays[li]
                total = max(1, self._state.doc.total_frames)
                cs = max(0, getattr(lyr, "clip_start_frame", 0))
                ce_raw = getattr(lyr, "clip_end_frame", 0)
                ce = (total - 1) if ce_raw <= 0 else min(total - 1, max(cs + 4, ce_raw))
                lx0, lx1 = self._frame_to_x(cs), self._frame_to_x(ce)
                if abs(x - lx0) <= 8 or abs(x - lx1) <= 8:
                    self.setCursor(Qt.CursorShape.SizeHorCursor)
                    return
        if abs(x) < self.LABEL_W and y >= y_layers:
            overlays = self._overlay_layers()
            li = int((y - y_layers) // self.LAYER_H)
            if 0 <= li < len(overlays) and x > 28:
                self.setCursor(Qt.CursorShape.SizeVerCursor)
                return
        self.setCursor(Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if getattr(self, "_drag_row_reorder", None) is not None:
                orig_li, target_li = self._drag_row_reorder
                self._drag_row_reorder = None
                overlays = self._overlay_layers()
                if orig_li != target_li and 0 <= orig_li < len(overlays) and 0 <= target_li < len(overlays):
                    src_lyr = overlays[orig_li]
                    dst_lyr = overlays[target_li]
                    container, doc_layers = self._active_container()
                    if src_lyr in doc_layers and dst_lyr in doc_layers:
                        prev_ids = [c.id for c in doc_layers]
                        self._state.begin_undo_transaction("Reorder Layer")
                        doc_layers.remove(src_lyr)
                        dst_idx = doc_layers.index(dst_lyr)
                        # overlays is reversed(doc_layers): moving down in UI (target_li > orig_li) means earlier in doc_layers
                        insert_idx = dst_idx if target_li > orig_li else dst_idx + 1
                        doc_layers.insert(insert_idx, src_lyr)
                        self._state.record_layer_order_change(container, prev_ids, doc_layers)
                        self._state.commit_undo_transaction()
                        self._state.document_changed.emit()
                        self._state.scene_dirty.emit()
                self.setCursor(Qt.CursorShape.ArrowCursor)
                self.update()
            if self._drag_clip is not None:
                before_sub = getattr(self, "_drag_sub_before", None)
                before_aud = getattr(self, "_drag_aud_before", None)
                self._drag_sub_before = None
                self._drag_aud_before = None
                changed_sub = before_sub is not None and before_sub != self._state.snapshot_subtitles()
                changed_aud = before_aud is not None and before_aud != self._state.snapshot_audio_tracks()
                if changed_sub or changed_aud:
                    self._state.undo_stack.beginMacro("Move Timeline Clip")
                self._state.commit_undo_transaction()
                if changed_sub:
                    self._state.push_subtitles_undo(before_sub, "Move Subtitle Clip")
                if changed_aud:
                    self._state.push_audio_tracks_undo(before_aud, "Move Audio Clip")
                if changed_sub or changed_aud:
                    self._state.undo_stack.endMacro()
            self._drag_clip = None
            self._scrubbing = False

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            super().mouseDoubleClickEvent(event)
            return
        y = event.position().y()
        _y_vid, _y_cc, _y_voice, _y_music, y_layers = self._track_ys()
        if y >= y_layers:
            overlays = self._overlay_layers()
            li = int((y - y_layers) // self.LAYER_H)
            if 0 <= li < len(overlays):
                lyr = overlays[li]
                if lyr.layer_type in (LayerType.GROUP, LayerType.BONE, LayerType.SWITCH):
                    if self.enter_group(lyr.id):
                        event.accept()
                        return
        super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            p = self.parent()
            while p is not None and not hasattr(p, "delete_selected_clip"):
                p = p.parent()
            if p is not None and p.delete_selected_clip():
                event.accept()
                return
        super().keyPressEvent(event)


class VideoTimelinePanel(QWidget):
    """CapCut-style Video / Voice / CC Timeline Editor tab."""

    def __init__(self, state: StudioState, playback=None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._playback = playback
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        light = is_light_mode()
        bar_bg = "#F8FAFC" if light else "#0F172A"
        bar_bd = "#CBD5E1" if light else "#1E293B"
        btn_bg = "#FFFFFF" if light else "#1E293B"
        btn_fg = "#0F172A" if light else "#E2E8F0"
        btn_hv = "#E2E8F0" if light else "#334155"

        bar_wrap = QFrame()
        self._bar_wrap = bar_wrap
        bar_wrap.setObjectName("VideoEditorBar")
        self._pct_labels: list[QLabel] = []
        bar = QHBoxLayout(bar_wrap)
        bar.setContentsMargins(8, 5, 8, 5)
        bar.setSpacing(5)

        title_ic = QLabel()
        title_ic.setPixmap(make_action_icon("video_track").pixmap(16, 16))
        bar.addWidget(title_ic)
        title = QLabel("Video Editor")
        title.setStyleSheet("font-weight: 700; font-size: 12px; padding-right: 4px;")
        bar.addWidget(title)

        def _sep() -> QFrame:
            s = QFrame()
            s.setFrameShape(QFrame.Shape.VLine)
            s.setStyleSheet(f"color: {bar_bd}; margin: 2px 2px;")
            return s

        def _mk_btn(icon_kind: str, label: str, tip: str, slot=None, compact: bool = False, obj_name: str = "") -> QPushButton:
            b = QPushButton(label)
            b.setIcon(make_action_icon(icon_kind))
            b.setIconSize(QSize(15, 15))
            b.setToolTip(tip)
            if obj_name:
                b.setObjectName(obj_name)
            if compact:
                b.setFixedSize(28, 28)
                b.setText("")
            if slot is not None:
                b.clicked.connect(slot)
            return b

        self._back_group_btn = QPushButton("Back")
        self._back_group_btn.setIcon(make_action_icon("undo"))
        self._back_group_btn.setVisible(False)
        self._group_crumb_lbl = QLabel("")
        self._group_crumb_lbl.setVisible(False)
        bar.addWidget(self._back_group_btn)
        bar.addWidget(self._group_crumb_lbl)

        bar.addWidget(_sep())
        start_btn = _mk_btn("skip_start", "", "Jump to Start Frame (0)", lambda: (
            self.canvas._set_view_start(0.0),
            self._state.set_frame(0),
            self.canvas.update(),
        ), compact=True)
        bar.addWidget(start_btn)

        self._play_btn = _mk_btn("play", "Play", "Play / Pause Preview (Space)", obj_name="PrimaryPlayBtn")
        if self._playback is not None:
            self._play_btn.clicked.connect(self._playback.toggle)
            self._playback.playback_state_changed.connect(
                lambda playing: (
                    self._play_btn.setText("Pause" if playing else "Play"),
                    self._play_btn.setIcon(make_action_icon("pause" if playing else "play")),
                )
            )
        bar.addWidget(self._play_btn)

        end_btn = _mk_btn("skip_end", "", "Jump to End Frame", lambda: self._state.set_frame(max(0, self._state.doc.total_frames - 1)), compact=True)
        bar.addWidget(end_btn)

        self._time_lbl = QLabel("00:00 / 01:00")
        self._time_lbl.setObjectName("StatusTag")
        bar.addWidget(self._time_lbl)

        bar.addWidget(_sep())
        bar.addWidget(_mk_btn("split_clip", "Split", "Split selected Video / Image / Voice / Layer clip at Playhead", self.split_selected_at_playhead))
        bar.addWidget(_mk_btn("import_video", "Import", "Import Video/GIF onto timeline for editing or dubbing", self._import_video_dialog))
        bar.addWidget(_mk_btn("blur_glass", "Blur", "Add frosted Blur Glass box on top of video to blur text/watermarks", lambda: self._state.add_blur_glass_layer()))
        bar.addWidget(_mk_btn("color_filter", "Color / FX", "Green Screen Removal, Face Filter, Color LUT, and Color Grading", self._open_color_fx_dialog))
        bar.addWidget(_mk_btn("trim_video", "Trim", "Cut / Trim a Video file (Start..End sec) using FFmpeg", self._trim_video_dialog))
        bar.addWidget(_mk_btn("merge_videos", "Merge", "Merge multiple Video clips into one file", self._merge_videos_dialog))
        bar.addWidget(_mk_btn("ripple_cut", "Ripple Cut", "Delete a frame range and shift all later Voice & CC clips left", self._ripple_cut_dialog))
        bar.addWidget(_mk_btn("trash", "Delete", "Delete Selected Clip", self.delete_selected_clip, obj_name="DangerBtn"))

        bar.addWidget(_sep())
        zout = _mk_btn("zoom_out", "", "Zoom Out Timeline", compact=True)
        zin = _mk_btn("zoom_in", "", "Zoom In Timeline", compact=True)
        zfit = _mk_btn("fit", "Fit", "Fit All Frames in View")
        bar.addWidget(zout)
        bar.addWidget(zin)
        bar.addWidget(zfit)
        bar.addStretch()
        layout.addWidget(bar_wrap)

        self.canvas = _CapCutCanvas(state, self)
        self._back_group_btn.clicked.connect(self.canvas.exit_group)
        self.canvas._on_group_changed = self._sync_group_breadcrumb
        self._state.document_changed.connect(self._sync_group_breadcrumb)
        zout.clicked.connect(lambda: self.canvas.zoom_by(0.65))
        zin.clicked.connect(lambda: self.canvas.zoom_by(1.5))
        zfit.clicked.connect(self.canvas.fit_all)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(self.canvas)

        hscroll = QScrollBar(Qt.Orientation.Horizontal)
        self.canvas._hscroll = hscroll
        hscroll.valueChanged.connect(lambda v: (
            setattr(self.canvas, "_view_start_frame", float(v)),
            self.canvas.update(),
        ))
        self.canvas._recompute_size()

        left_box = QWidget()
        left_lay = QVBoxLayout(left_box)
        left_lay.setContentsMargins(0, 0, 0, 0)
        left_lay.setSpacing(2)
        left_lay.addWidget(scroll, 1)
        left_lay.addWidget(hscroll)

        # Right-side Audio Mixer Panel (Video / Voice / BG / SFX)
        mixer = QFrame()
        self._mixer = mixer
        mixer.setObjectName("VideoAudioMixer")
        mixer.setMinimumWidth(245)
        mixer.setMaximumWidth(315)
        mx_lay = QVBoxLayout(mixer)
        mx_lay.setContentsMargins(10, 8, 10, 8)
        mx_lay.setSpacing(6)
        mx_hdr = QHBoxLayout()
        mx_hdr.setSpacing(6)
        mx_ic = QLabel()
        mx_ic.setPixmap(make_action_icon("speaker_on").pixmap(15, 15))
        mx_title = QLabel("កម្រិតសំលេង (Audio Mixer)")
        mx_title.setStyleSheet("font-weight: 700; font-size: 11px;")
        mx_hdr.addWidget(mx_ic)
        mx_hdr.addWidget(mx_title, 1)
        mx_lay.addLayout(mx_hdr)

        self._mixer_sliders: dict[str, tuple[QSlider, QLabel, QPushButton]] = {}
        self._muted_prev: dict[str, float] = {}
        for attr, ic_kind, ch_lbl in [
            ("video_volume", "video_track", "Video (សំលេង Video)"),
            ("voice_volume", "voice_track", "Voice (សំលេងបញ្ចូល)"),
            ("bg_volume", "music_track", "BG Music (ភ្លេង BG)"),
            ("sfx_volume", "sfx_track", "SFX (សំលេង Effect)"),
        ]:
            row_w = QVBoxLayout()
            row_w.setSpacing(2)
            hdr = QHBoxLayout()
            hdr.setSpacing(5)
            ch_ic = QLabel()
            ch_ic.setPixmap(make_action_icon(ic_kind).pixmap(14, 14))
            lbl = QLabel(ch_lbl)
            lbl.setStyleSheet("font-size: 11px; font-weight: 500;")
            pct = QLabel("100%")
            self._pct_labels.append(pct)
            mute_btn = QPushButton()
            mute_btn.setIcon(make_action_icon("speaker_on"))
            mute_btn.setIconSize(QSize(13, 13))
            mute_btn.setFixedSize(24, 20)
            mute_btn.setCheckable(True)
            mute_btn.setToolTip("Mute / Unmute")
            mute_btn.setStyleSheet("border-radius: 0px; padding: 0;")
            hdr.addWidget(ch_ic)
            hdr.addWidget(lbl, 1)
            hdr.addWidget(pct)
            hdr.addWidget(mute_btn)
            sld = QSlider(Qt.Orientation.Horizontal)
            sld.setRange(0, 200)
            sld.setValue(int(round(float(getattr(self._state.doc, attr, 1.0)) * 100)))
            sld.valueChanged.connect(lambda v, a=attr: self._on_mixer_changed(a, v))
            mute_btn.clicked.connect(lambda chk, a=attr: self._on_mute_toggled(a, chk))
            row_w.addLayout(hdr)
            row_w.addWidget(sld)
            mx_lay.addLayout(row_w)
            self._mixer_sliders[attr] = (sld, pct, mute_btn)

        self._clips_hdr = QLabel("All Voice / Audio Clips:")
        mx_lay.addWidget(self._clips_hdr)
        self._tracks_scroll = QScrollArea()
        self._tracks_scroll.setWidgetResizable(True)
        self._tracks_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._tracks_box = QWidget()
        self._tracks_lay = QVBoxLayout(self._tracks_box)
        self._tracks_lay.setContentsMargins(0, 0, 0, 0)
        self._tracks_lay.setSpacing(3)
        self._tracks_scroll.setWidget(self._tracks_box)
        mx_lay.addWidget(self._tracks_scroll, 1)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(left_box)
        splitter.addWidget(mixer)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)
        layout.addWidget(splitter)

        self._state.frame_changed.connect(lambda _f: self._sync_time())
        self._state.document_changed.connect(self._sync_mixer_ui)
        self._state.scene_dirty.connect(self._sync_mixer_ui)
        self.apply_theme_styles()
        self._sync_time()
        self._sync_mixer_ui()

    def apply_theme_styles(self) -> None:
        light = is_light_mode()
        bar_bg = "#F8FAFC" if light else "#0F172A"
        bar_bd = "#CBD5E1" if light else "#1E293B"
        btn_bg = "#FFFFFF" if light else "#1E293B"
        btn_fg = "#0F172A" if light else "#E2E8F0"
        btn_hv = "#E2E8F0" if light else "#334155"
        acc = "#0369A1" if light else "#38BDF8"
        pill_bg = "#E0F2FE" if light else "rgba(56, 189, 248, 0.14)"
        pill_bd = "#0284C7" if light else "rgba(56, 189, 248, 0.35)"
        self._bar_wrap.setStyleSheet(
            f"QFrame#VideoEditorBar {{ background: {bar_bg}; border: 1px solid {bar_bd}; border-radius: 0px; }}"
            f"QFrame#VideoEditorBar QPushButton {{ background: {btn_bg}; color: {btn_fg}; border: 1px solid {bar_bd}; "
            f"  border-radius: 0px; padding: 4px 9px; font-size: 11px; font-weight: 500; min-height: 22px; }}"
            f"QFrame#VideoEditorBar QPushButton:hover {{ background: {btn_hv}; border-color: {acc}; }}"
            f"QFrame#VideoEditorBar QPushButton#PrimaryPlayBtn {{ background: #0284C7; color: #FFFFFF; border-color: #0369A1; font-weight: 600; }}"
            f"QFrame#VideoEditorBar QPushButton#PrimaryPlayBtn:hover {{ background: #0369A1; }}"
            f"QFrame#VideoEditorBar QPushButton#DangerBtn:hover {{ background: rgba(239,68,68,0.18); border-color: #EF4444; color: {'#B91C1C' if light else '#FCA5A5'}; }}"
        )
        self._time_lbl.setStyleSheet(
            f"background: {pill_bg}; color: {acc}; border: 1px solid {pill_bd}; "
            "border-radius: 0px; padding: 3px 8px; font-weight: 700; font-family: Consolas, monospace; font-size: 11px;"
        )
        for pct in self._pct_labels:
            pct.setStyleSheet(f"font-size: 10px; color: {acc}; font-weight: 700;")
        if hasattr(self, "_group_crumb_lbl"):
            self._group_crumb_lbl.setStyleSheet(f"color: {'#B45309' if light else '#FBBF24'}; font-weight: 600;")
        if hasattr(self, "_clips_hdr"):
            self._clips_hdr.setStyleSheet(
                f"font-weight: bold; font-size: 10px; color: {'#475569' if light else '#94A3B8'}; margin-top: 4px;"
            )
        if hasattr(self, "_mixer") and self._mixer is not None:
            grv_bg = "#CBD5E1" if light else "#1E293B"
            h_bg = "#059669" if light else "#34D399"
            h_bd = "#064E3B" if light else "#ECFDF5"
            self._mixer.setStyleSheet(
                f"QFrame#VideoAudioMixer {{ background: {bar_bg}; border: 1px solid {bar_bd}; border-radius: 0px; }}"
                f"QFrame#VideoAudioMixer QSlider::groove:horizontal {{ height: 5px; background: {grv_bg}; border-radius: 0px; }}"
                "QFrame#VideoAudioMixer QSlider::sub-page:horizontal { background: #10B981; border-radius: 0px; }"
                f"QFrame#VideoAudioMixer QSlider::handle:horizontal {{ width: 12px; height: 12px; margin: -4px 0; "
                f"  background: {h_bg}; border: 1px solid {h_bd}; border-radius: 0px; }}"
            )
        self.canvas.update()

    def _on_mixer_changed(self, attr: str, val: int) -> None:
        setattr(self._state.doc, attr, max(0.0, val / 100.0))
        if attr in self._mixer_sliders:
            _sld, pct, mute_btn = self._mixer_sliders[attr]
            pct.setText(f"{val}%")
            mute_btn.blockSignals(True)
            mute_btn.setChecked(val == 0)
            mute_btn.setIcon(make_action_icon("speaker_muted" if val == 0 else "speaker_on"))
            mute_btn.blockSignals(False)
        mw = self.window()
        if hasattr(mw, "timeline_panel") and hasattr(mw.timeline_panel, "sync_mixer_volumes"):
            mw.timeline_panel.sync_mixer_volumes()

    def _on_mute_toggled(self, attr: str, muted: bool) -> None:
        sld, _pct, _btn = self._mixer_sliders[attr]
        if muted:
            self._muted_prev[attr] = max(0.2, float(getattr(self._state.doc, attr, 1.0)))
            sld.setValue(0)
        else:
            sld.setValue(int(round(self._muted_prev.get(attr, 1.0) * 100)))

    def _sync_mixer_ui(self) -> None:
        if getattr(self._state, "is_interacting", False):
            return
        doc = self._state.doc
        for attr, (sld, pct, mute_btn) in self._mixer_sliders.items():
            v = int(round(float(getattr(doc, attr, 1.0)) * 100))
            sld.blockSignals(True)
            sld.setValue(max(0, min(200, v)))
            sld.blockSignals(False)
            pct.setText(f"{v}%")
            mute_btn.blockSignals(True)
            mute_btn.setChecked(v == 0)
            mute_btn.setIcon(make_action_icon("speaker_muted" if v == 0 else "speaker_on"))
            mute_btn.blockSignals(False)
        sig = tuple((tr.id, tr.name, getattr(tr, "category", "voice")) for tr in doc.audio_tracks)
        if sig == getattr(self, "_last_mixer_tracks_sig", None):
            return
        self._last_mixer_tracks_sig = sig

        while self._tracks_lay.count():
            item = self._tracks_lay.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()

        srt_tracks: list[tuple[int, object]] = []
        other_tracks: list[tuple[int, object]] = []
        for idx, tr in enumerate(doc.audio_tracks):
            if str(getattr(tr, "id", "")).startswith("srt_") or bool(getattr(tr, "character_id", "")):
                srt_tracks.append((idx, tr))
            else:
                other_tracks.append((idx, tr))

        if srt_tracks:
            row = QHBoxLayout()
            row.setSpacing(4)
            first_idx, first_tr = srt_tracks[0]
            btn = QPushButton(f"SRT Voices ({len(srt_tracks)} clips)")
            btn.setIcon(make_action_icon("voice_track"))
            btn.setIconSize(QSize(13, 13))
            _acc = "#0369A1" if is_light_mode() else "#38BDF8"
            btn.setStyleSheet(f"text-align: left; font-size: 10px; font-weight: bold; padding: 2px 5px; color: {_acc};")
            btn.setToolTip("All voice clips generated from SRT subtitles (grouped for performance)")
            btn.clicked.connect(lambda _c=False, sf=first_tr.start_frame, i=first_idx: (
                setattr(self.canvas, "_selected_clip", ("audio", i)),
                self._state.set_frame(sf),
                self.canvas.update(),
            ))
            cb = QComboBox()
            cb.setFixedWidth(64)
            cb.addItems(["voice", "bg", "sfx"])
            cb.setCurrentText(getattr(first_tr, "category", "voice"))
            def _set_srt_cat(txt: str, tracks=srt_tracks) -> None:
                for _i, t in tracks:
                    setattr(t, "category", txt)
            cb.currentTextChanged.connect(_set_srt_cat)
            rw = QWidget()
            rw.setLayout(row)
            row.addWidget(btn, 1)
            row.addWidget(cb)
            self._tracks_lay.addWidget(rw)

        for idx, tr in other_tracks:
            row = QHBoxLayout()
            row.setSpacing(4)
            btn = QPushButton(f"{tr.name[:16]}")
            btn.setStyleSheet("text-align: left; font-size: 10px; padding: 2px 5px;")
            btn.clicked.connect(lambda _c=False, sf=tr.start_frame, i=idx: (
                setattr(self.canvas, "_selected_clip", ("audio", i)),
                self._state.set_frame(sf),
                self.canvas.update(),
            ))
            cb = QComboBox()
            cb.setFixedWidth(64)
            cb.addItems(["voice", "bg", "sfx"])
            cat_val = str(getattr(tr, "category", "voice") or "voice")
            if cat_val == "bg_music":
                cat_val = "bg"
            cb.setCurrentText(cat_val)
            cb.currentTextChanged.connect(lambda txt, t=tr: setattr(t, "category", txt))
            rw = QWidget()
            rw.setLayout(row)
            row.addWidget(btn, 1)
            row.addWidget(cb)
            self._tracks_lay.addWidget(rw)
        self._tracks_lay.addStretch()

    def _open_color_fx_dialog(self) -> None:
        from src.ui.dialogs.color_fx_dialog import ColorFxDialog
        if not hasattr(self, "_color_fx_dlg") or self._color_fx_dlg is None:
            self._color_fx_dlg = ColorFxDialog(self._state, self)
        self._color_fx_dlg.sync_from_layer()
        self._color_fx_dlg.show()
        self._color_fx_dlg.raise_()

    def _import_video_dialog(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        p, _ = QFileDialog.getOpenFileName(
            self, "Import Video / GIF", "", "Video & GIF (*.mp4 *.mov *.avi *.mkv *.webm *.m4v *.gif)"
        )
        if p:
            self._state.import_media_file(p)

    def _trim_video_dialog(self) -> None:
        from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox
        from src.engine.video_editor import trim_video_ffmpeg
        src, _ = QFileDialog.getOpenFileName(self, "Select Video to Trim", "", "Video (*.mp4 *.mov *.avi *.mkv *.webm)")
        if not src:
            return
        s_sec, ok1 = QInputDialog.getDouble(self, "Trim Video", "Start Time (seconds):", 0.0, 0.0, 86400.0, 2)
        if not ok1:
            return
        e_sec, ok2 = QInputDialog.getDouble(self, "Trim Video", "End Time (seconds):", max(1.0, s_sec + 5.0), s_sec + 0.1, 86400.0, 2)
        if not ok2:
            return
        out, _ = QFileDialog.getSaveFileName(self, "Save Trimmed Video", "trimmed.mp4", "MP4 (*.mp4)")
        if not out:
            return
        if trim_video_ffmpeg(src, out, s_sec, e_sec):
            QMessageBox.information(self, "Trim Video", f"Saved trimmed video:\n{out}")
        else:
            QMessageBox.warning(self, "Trim Video", "FFmpeg trim failed.")

    def _merge_videos_dialog(self) -> None:
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        from src.engine.video_editor import merge_videos_ffmpeg
        paths, _ = QFileDialog.getOpenFileNames(self, "Select Videos to Merge (in order)", "", "Video (*.mp4 *.mov *.mkv)")
        if len(paths) < 2:
            return
        out, _ = QFileDialog.getSaveFileName(self, "Save Merged Video", "merged.mp4", "MP4 (*.mp4)")
        if not out:
            return
        if merge_videos_ffmpeg(paths, out):
            QMessageBox.information(self, "Merge Videos", f"Saved merged video:\n{out}")
        else:
            QMessageBox.warning(self, "Merge Videos", "FFmpeg merge failed.")

    def _ripple_cut_dialog(self) -> None:
        from PySide6.QtWidgets import QInputDialog
        from src.engine.video_editor import kept_subtitle_indices, ripple_delete_timeline_range
        sf = self._state.current_frame
        s_f, ok1 = QInputDialog.getInt(self, "Ripple Cut", "Delete from Frame:", sf, 0, self._state.doc.total_frames)
        if not ok1:
            return
        e_f, ok2 = QInputDialog.getInt(self, "Ripple Cut", "Delete to Frame:", min(self._state.doc.total_frames, s_f + 24), s_f + 1, self._state.doc.total_frames)
        if not ok2:
            return
        doc = self._state.doc
        before_sub = self._state.snapshot_subtitles()
        before_aud = self._state.snapshot_audio_tracks()
        kept = kept_subtitle_indices(doc.subtitles, s_f, e_f)
        ns, na = ripple_delete_timeline_range(doc.subtitles, doc.audio_tracks, s_f, e_f)
        doc.subtitles = ns
        doc.audio_tracks = na
        for meta_attr in ("subtitle_speakers", "subtitle_switches", "subtitle_voices"):
            old_map = getattr(doc, meta_attr, None)
            if isinstance(old_map, dict):
                setattr(doc, meta_attr, {new_i: old_map[old_i] for new_i, old_i in enumerate(kept) if old_i in old_map})
        changed_sub = before_sub != self._state.snapshot_subtitles()
        changed_aud = before_aud != self._state.snapshot_audio_tracks()
        if changed_sub and changed_aud:
            self._state.undo_stack.beginMacro(f"Ripple Cut {s_f}–{e_f}")
        if changed_sub:
            self._state.push_subtitles_undo(before_sub, f"Ripple Cut {s_f}–{e_f}")
        if changed_aud:
            self._state.push_audio_tracks_undo(before_aud, f"Ripple Cut {s_f}–{e_f}")
        if changed_sub and changed_aud:
            self._state.undo_stack.endMacro()
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()

    def _sync_group_breadcrumb(self) -> None:
        stack = getattr(self.canvas, "_group_stack", [])
        if not stack:
            self._back_group_btn.setVisible(False)
            self._group_crumb_lbl.setVisible(False)
            self._group_crumb_lbl.setText("")
        else:
            names = []
            for gid in stack:
                g = self._state.doc.find_layer(gid)
                if g is not None:
                    names.append(g.name)
            self._back_group_btn.setVisible(True)
            self._group_crumb_lbl.setVisible(True)
            self._group_crumb_lbl.setText("📁 " + " / ".join(names))

    def _sync_time(self) -> None:
        fps = max(1, self._state.doc.fps)
        cur_s = self._state.current_frame // fps
        tot_s = self._state.doc.total_frames // fps
        self._time_lbl.setText(f"{cur_s // 60:02d}:{cur_s % 60:02d} / {tot_s // 60:02d}:{tot_s % 60:02d}")

    def _find_parent_layer_list(self, target_id: str, items: list | None = None) -> list | None:
        if items is None:
            items = self._state.doc.layers
        for item in items:
            if item.id == target_id:
                return items
            children = getattr(item, "children", None)
            if children:
                found = self._find_parent_layer_list(target_id, children)
                if found is not None:
                    return found
        return None

    def split_selected_at_playhead(self) -> bool:
        sel = self.canvas._selected_clip
        if sel is None and self._state.selected_layer_id:
            for vi, vl in enumerate(self.canvas._video_layers()):
                if vl.id == self._state.selected_layer_id:
                    sel = ("video", vi)
                    break
            if sel is None:
                for li, lyr in enumerate(self.canvas._overlay_layers()):
                    if lyr.id == self._state.selected_layer_id:
                        sel = ("layer", li)
                        break
        if sel is None:
            return False
        kind, idx = sel
        total = max(1, self._state.doc.total_frames)
        fps = max(1, self._state.doc.fps)
        cf = int(self._state.current_frame)
        if kind == "video":
            vid_layers = self.canvas._video_layers()
            if not (0 <= idx < len(vid_layers)):
                return False
            vl = vid_layers[idx]
            cs, ce = self.canvas._video_clip_span(vl, total, fps)
            if not (cs + 1 <= cf <= ce):
                return False
            parent_list = self._find_parent_layer_list(vl.id) or self._state.doc.layers
            self._state.begin_undo_transaction("Split Video Clip")
            right_vl = copy.deepcopy(vl)
            right_vl.id = uuid.uuid4().hex[:8]
            right_vl.name = f"{vl.name} (2)"
            v_fps = max(1.0, float(getattr(vl, "fps", fps) or fps))
            orig_src = max(0, int(getattr(vl, "source_start_frame", 0)))
            right_vl.source_start_frame = orig_src + int(round((cf - cs) * (v_fps / max(1.0, float(fps)))))
            vl.clip_start_frame = cs
            vl.start_frame = cs
            vl.clip_end_frame = cf - 1
            right_vl.clip_start_frame = cf
            right_vl.start_frame = cf
            right_vl.clip_end_frame = ce
            pos = parent_list.index(vl) + 1 if vl in parent_list else len(parent_list)
            parent_list.insert(pos, right_vl)
            self._state.commit_undo_transaction()
            self._state.select_layer(right_vl.id)
            new_vids = self.canvas._video_layers()
            new_vi = next((i for i, item in enumerate(new_vids) if item.id == right_vl.id), idx)
            self.canvas._selected_clip = ("video", new_vi)
            self.canvas._selected_clips = {("video", new_vi)}
            self.canvas._vid_thumb_cache.clear()
            self._state.document_changed.emit()
            self._state.scene_dirty.emit()
            self.canvas._recompute_size()
            return True
        if kind == "layer":
            overlays = self.canvas._overlay_layers()
            if not (0 <= idx < len(overlays)):
                return False
            lyr = overlays[idx]
            cs = max(0, getattr(lyr, "clip_start_frame", 0))
            ce_raw = getattr(lyr, "clip_end_frame", 0)
            ce = (total - 1) if ce_raw <= 0 else min(total - 1, max(cs + 4, ce_raw))
            if not (cs + 1 <= cf <= ce):
                return False
            parent_list = self._find_parent_layer_list(lyr.id) or self._state.doc.layers
            self._state.begin_undo_transaction("Split Layer Clip")
            right_lyr = copy.deepcopy(lyr)
            right_lyr.id = uuid.uuid4().hex[:8]
            right_lyr.name = f"{lyr.name} (2)"
            lyr.clip_start_frame = cs
            lyr.clip_end_frame = cf - 1
            right_lyr.clip_start_frame = cf
            right_lyr.clip_end_frame = ce
            pos = parent_list.index(lyr) + 1 if lyr in parent_list else len(parent_list)
            parent_list.insert(pos, right_lyr)
            self._state.commit_undo_transaction()
            self._state.select_layer(right_lyr.id)
            new_ov = self.canvas._overlay_layers()
            new_li = next((i for i, item in enumerate(new_ov) if item.id == right_lyr.id), idx)
            self.canvas._selected_clip = ("layer", new_li)
            self.canvas._selected_clips = {("layer", new_li)}
            self._state.document_changed.emit()
            self._state.scene_dirty.emit()
            self.canvas._recompute_size()
            return True
        if kind == "cc":
            subs = self._state.doc.subtitles
            if not (0 <= idx < len(subs)):
                return False
            sf, ef, txt = subs[idx]
            if not (sf + 1 <= cf <= ef - 1):
                return False
            before_sub = self._state.snapshot_subtitles()
            subs[idx] = (sf, cf - 1, txt)
            subs.insert(idx + 1, (cf, ef, txt))
            for meta_attr in ("subtitle_speakers", "subtitle_switches", "subtitle_voices"):
                old_map = getattr(self._state.doc, meta_attr, None)
                if isinstance(old_map, dict):
                    new_map: dict[int, str] = {}
                    for k_i, v_s in old_map.items():
                        if k_i <= idx:
                            new_map[k_i] = v_s
                            if k_i == idx:
                                new_map[idx + 1] = v_s
                        else:
                            new_map[k_i + 1] = v_s
                    setattr(self._state.doc, meta_attr, new_map)
            self._state.push_subtitles_undo(before_sub, "Split Subtitle Clip")
            self._state.scene_dirty.emit()
            self.canvas._recompute_size()
            return True
        if kind != "audio":
            return False
        tracks = self._state.doc.audio_tracks
        if not (0 <= idx < len(tracks)):
            return False
        tr = tracks[idx]
        cut = self._state.current_frame - tr.start_frame
        if cut <= 1 or cut >= len(tr.waveform_peaks) - 1:
            return False
        before_aud = self._state.snapshot_audio_tracks()
        left_peaks = tr.waveform_peaks[:cut]
        right_peaks = tr.waveform_peaks[cut:]
        tr.waveform_peaks = left_peaks
        right_tr = AudioTrack(
            id=f"{tr.id}_{uuid.uuid4().hex[:4]}",
            name=f"{tr.name} (2)",
            file_path=tr.file_path,
            start_frame=self._state.current_frame,
            volume=tr.volume,
            pan=tr.pan,
            waveform_peaks=right_peaks,
            character_id=tr.character_id,
            category=getattr(tr, "category", "voice"),
        )
        tracks.insert(idx + 1, right_tr)
        self._state.push_audio_tracks_undo(before_aud, "Split Voice Clip")
        self._state.scene_dirty.emit()
        self.canvas.update()
        return True

    def delete_selected_clip(self) -> bool:
        sels = sorted(self.canvas._selected_clips, key=lambda it: (it[0], -it[1]))
        if not sels and self.canvas._selected_clip is not None:
            sels = [self.canvas._selected_clip]
        if not sels and self._state.selected_layer_id:
            vid_layers = self.canvas._video_layers()
            for vi, vl in enumerate(vid_layers):
                if vl.id == self._state.selected_layer_id:
                    sels = [("video", vi)]
                    break
            if not sels:
                overlays = self.canvas._overlay_layers()
                for i, lyr in enumerate(overlays):
                    if lyr.id == self._state.selected_layer_id:
                        sels = [("layer", i)]
                        break
        if not sels:
            return False
        before_sub = self._state.snapshot_subtitles()
        before_aud = self._state.snapshot_audio_tracks()
        self._state.begin_undo_transaction("Delete Clip")
        deleted_any = False
        vid_layers = self.canvas._video_layers()
        overlays = self.canvas._overlay_layers()
        layer_ids_to_del: set[str] = set()
        for kind, idx in sels:
            if kind == "audio" and 0 <= idx < len(self._state.doc.audio_tracks):
                self._state.doc.audio_tracks.pop(idx)
                deleted_any = True
            elif kind == "cc" and 0 <= idx < len(self._state.doc.subtitles):
                self._state.doc.subtitles.pop(idx)
                for meta_attr in ("subtitle_speakers", "subtitle_switches", "subtitle_voices"):
                    old_map = getattr(self._state.doc, meta_attr, None)
                    if isinstance(old_map, dict):
                        new_map: dict[int, str] = {}
                        for k_i, v_s in old_map.items():
                            if k_i < idx:
                                new_map[k_i] = v_s
                            elif k_i > idx:
                                new_map[k_i - 1] = v_s
                        setattr(self._state.doc, meta_attr, new_map)
                deleted_any = True
            elif kind == "video" and 0 <= idx < len(vid_layers):
                layer_ids_to_del.add(vid_layers[idx].id)
            elif kind == "layer" and 0 <= idx < len(overlays):
                layer_ids_to_del.add(overlays[idx].id)
        if layer_ids_to_del:
            for lid in layer_ids_to_del:
                plist = self._find_parent_layer_list(lid)
                if plist is not None:
                    plist[:] = [l for l in plist if l.id != lid]
            fallback = self._state.doc.layers[-1].id if self._state.doc.layers else None
            self._state.selected_layer_id = fallback
            self._state.selected_layer_ids = [fallback] if fallback else []
            self._state.selected_bone_id = None
            self._state.selected_bone_ids = []
            self._state.selected_path_idx = None
            self._state.selected_path_indices = []
            self._state.selection_changed.emit()
            self._state.document_changed.emit()
            deleted_any = True
        self.canvas._selected_clip = None
        self.canvas._selected_clips.clear()
        changed_sub = before_sub != self._state.snapshot_subtitles()
        changed_aud = before_aud != self._state.snapshot_audio_tracks()
        changed_layers = bool(layer_ids_to_del)
        n_changed = int(changed_layers) + int(changed_sub) + int(changed_aud)
        if n_changed > 1:
            self._state.undo_stack.beginMacro("Delete Clip")
        self._state.commit_undo_transaction("Delete Clip")
        if changed_sub:
            self._state.push_subtitles_undo(before_sub, "Delete Subtitle Clip")
        if changed_aud:
            self._state.push_audio_tracks_undo(before_aud, "Delete Audio Clip")
        if n_changed > 1:
            self._state.undo_stack.endMacro()
        if deleted_any:
            self._state.scene_dirty.emit()
            self.canvas.update()
        return deleted_any
