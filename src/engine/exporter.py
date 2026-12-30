from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Callable

from src.core.model.document import Document
from src.core.model.types import LayerType
from src.engine.renderer import render_to_qimage


_GPU_H264_ARGS: list[str] | None = None


def _detect_gpu_h264_encoder() -> list[str]:
    """Probe and cache the fastest working GPU H.264 encoder (NVENC / QSV / AMF / MediaFoundation)."""
    global _GPU_H264_ARGS
    if _GPU_H264_ARGS is not None:
        return list(_GPU_H264_ARGS)
    candidates = [
        ["-c:v", "h264_nvenc", "-preset", "p1", "-rc", "vbr", "-cq", "23"],
        ["-c:v", "h264_qsv", "-preset", "veryfast"],
        ["-c:v", "h264_amf", "-quality", "speed"],
        ["-c:v", "h264_mf", "-rate_control", "quality"],
    ]
    for args in candidates:
        try:
            res = subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=128x128:d=0.1", "-pix_fmt", "yuv420p", *args, "-f", "null", "-"],
                capture_output=True, timeout=4,
            )
            if res.returncode == 0:
                _GPU_H264_ARGS = args
                return list(args)
        except Exception:
            pass
    _GPU_H264_ARGS = []
    return []


def _append_audio_track_filter(
    cmd: list[str],
    audio_filters: list[str],
    audio_labels: list[str],
    atrack,
    doc: Document,
    start_frame: int,
    doc_fps: float,
) -> bool:
    """Append an AudioTrack input + stereo volume/pan/delay filter to FFmpeg *cmd*."""
    if not atrack.file_path or not Path(atrack.file_path).exists():
        return False
    cat = getattr(atrack, "category", "voice")
    chan_vol = max(0.0, float(getattr(doc, f"{cat}_volume", 1.0)))
    vol = max(0.0, float(getattr(atrack, "volume", 1.0))) * chan_vol
    if vol <= 1e-4:
        return False
    inp_idx = len([x for x in cmd if x == "-i"])
    rel_start_sec = (atrack.start_frame - start_frame) / max(1.0, float(doc_fps))
    if rel_start_sec < 0:
        cmd.extend(["-ss", f"{-rel_start_sec:.3f}", "-i", atrack.file_path])
        delay_ms = 0
    else:
        cmd.extend(["-i", atrack.file_path])
        delay_ms = int(round(rel_start_sec * 1000))
    pan = max(-1.0, min(1.0, float(getattr(atrack, "pan", 0.0))))
    chain = [f"[{inp_idx}:a]aformat=sample_rates=44100:channel_layouts=stereo"]
    if delay_ms > 0:
        chain.append(f"adelay={delay_ms}|{delay_ms}")
    if abs(vol - 1.0) > 1e-3:
        chain.append(f"volume={vol:.3f}")
    if abs(pan) > 1e-3:
        left_g = max(0.0, min(1.0, 1.0 - max(0.0, pan)))
        right_g = max(0.0, min(1.0, 1.0 + min(0.0, pan)))
        chain.append(f"pan=stereo|c0={left_g:.3f}*c0|c1={right_g:.3f}*c1")
    lbl = f"a{len(audio_labels)}"
    audio_filters.append(f"{','.join(chain)}[{lbl}]")
    audio_labels.append(f"[{lbl}]")
    return True


def _has_audio_stream(media_path: str) -> bool:
    """Return True if media_path contains at least one audio stream (via ffprobe)."""
    try:
        res = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=index", "-of", "csv=p=0", media_path],
            capture_output=True, text=True, timeout=5,
        )
        return bool(res.stdout.strip())
    except Exception:
        return False

ProgressCallback = Callable[[int, int], None]
CancelCheck = Callable[[], bool]


def _ensure_even_dimensions(w: int, h: int, fmt: str) -> tuple[int, int]:
    """Round width/height up to even integers for yuv420p/yuva420p codecs (MP4/WebM)."""
    wi = max(2, int(w))
    hi = max(2, int(h))
    if fmt in ("mp4", "webm"):
        wi += wi & 1
        hi += hi & 1
    return wi, hi


def export_png_sequence(
    doc: Document,
    output_dir: str | Path,
    start_frame: int = 0,
    end_frame: int | None = None,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
    out_width: int | None = None,
    out_height: int | None = None,
    show_subtitles: bool = False,
    transparent_bg: bool = False,
) -> list[Path]:
    """Render each frame to a numbered PNG file in output_dir."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    last = (doc.total_frames - 1) if end_frame is None else min(end_frame, doc.total_frames - 1)
    total = max(1, last - start_frame + 1)
    saved: list[Path] = []

    for idx, frame in enumerate(range(start_frame, last + 1)):
        if cancel_check and cancel_check():
            break
        img = render_to_qimage(
            doc, float(frame), show_bones=False, show_subtitles=show_subtitles,
            out_width=out_width, out_height=out_height, transparent_bg=transparent_bg,
        )
        file_path = out / f"frame_{frame:05d}.png"
        img.save(str(file_path), "PNG")
        saved.append(file_path)
        if progress_cb:
            progress_cb(idx + 1, total)

    return saved


def export_scenes_ffmpeg(
    scenes: list[Document],
    output_path: str | Path,
    fmt: str = "mp4",
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
    out_width: int | None = None,
    out_height: int | None = None,
    out_fps: int | None = None,
    quality: str = "medium",
    show_subtitles: bool = False,
    transparent_bg: bool = False,
) -> Path:
    """Stream all scenes sequentially into a single combined MP4, WebM, or GIF."""
    if not scenes:
        raise ValueError("No scenes to export.")
    if len(scenes) == 1:
        return export_video_ffmpeg(
            scenes[0], output_path, fmt, 0, None, progress_cb, cancel_check,
            out_width, out_height, out_fps, quality, show_subtitles,
            transparent_bg=transparent_bg,
        )

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    d0 = scenes[0]
    w, h = _ensure_even_dimensions(out_width or d0.width, out_height or d0.height, fmt)
    target_fps = max(1, out_fps or d0.fps)

    scene_ranges: list[tuple[Document, int]] = []
    grand_total = 0
    for sc in scenes:
        dur = max(1, sc.total_frames) / max(1, sc.fps)
        n_frames = max(1, int(round(dur * target_fps)))
        scene_ranges.append((sc, n_frames))
        grand_total += n_frames

    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgba",
        "-s", f"{w}x{h}", "-r", str(target_fps), "-i", "-",
    ]
    if fmt == "mp4":
        preset, crf = {"small": ("medium", "28"), "fast": ("ultrafast", "24"), "medium": ("veryfast", "20"), "high": ("medium", "17")}.get(quality, ("veryfast", "20"))
        cmd.extend(["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", preset, "-crf", crf, "-threads", "0"])
    elif fmt == "webm":
        bv = "1M" if quality == "small" else ("3M" if quality == "high" else "2M")
        pf = "yuva420p" if transparent_bg else "yuv420p"
        cmd.extend(["-c:v", "libvpx-vp9", "-b:v", bv, "-deadline", "realtime", "-pix_fmt", pf])
    elif fmt == "gif":
        vf_gif = (
            "split[s0][s1];[s0]palettegen=reserve_transparent=on[p];[s1][p]paletteuse"
            if transparent_bg
            else "split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse"
        )
        cmd.extend(["-vf", vf_gif])
    else:
        raise ValueError(f"Unsupported export format: {fmt}")
    cmd.append(str(out))

    with tempfile.NamedTemporaryFile(mode="w+b", suffix=".log", delete=True) as err_file:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err_file)
        assert proc.stdin is not None
        done = 0
        try:
            for sc, n_frames in scene_ranges:
                for out_idx in range(n_frames):
                    if cancel_check and cancel_check():
                        proc.kill()
                        proc.wait()
                        raise RuntimeError("Export cancelled by user.")
                    src_frame = (out_idx / target_fps) * sc.fps
                    img = render_to_qimage(
                        sc, src_frame, show_bones=False, show_subtitles=show_subtitles,
                        out_width=w, out_height=h, transparent_bg=transparent_bg,
                    )
                    ptr = img.constBits()
                    proc.stdin.write(ptr[: img.sizeInBytes()])
                    done += 1
                    if progress_cb:
                        progress_cb(done, grand_total)
            proc.stdin.close()
            ret = proc.wait()
            if ret != 0:
                err_file.seek(0)
                err_txt = err_file.read().decode("utf-8", errors="replace").strip()
                raise RuntimeError(f"FFmpeg failed ({ret}): {err_txt}")
        except Exception:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            raise
    return out


def _try_fast_ffmpeg_video_export(
    doc: Document,
    out: Path,
    start_frame: int,
    last: int,
    w: int,
    h: int,
    target_fps: int,
    duration_sec: float,
    quality: str,
    show_subtitles: bool,
    progress_cb: ProgressCallback | None,
    cancel_check: CancelCheck | None,
    use_gpu: bool = True,
) -> bool:
    """Direct FFmpeg C++ fast-export (CPU + GPU) when scene is a VideoLayer (+ optional Blur Glass / Audio / SRT)."""
    vis_layers = [l for l in doc.layers if getattr(l, "visible", True)]
    vid_layers = [l for l in vis_layers if l.layer_type == LayerType.VIDEO and getattr(l, "video_path", "") and Path(l.video_path).exists()]
    if len(vid_layers) != 1:
        return False
    vl = vid_layers[0]
    if (
        getattr(vl, "chroma_key_enabled", False)
        or float(getattr(vl, "face_smooth", 0.0)) > 0.01
        or float(getattr(vl, "face_brighten", 0.0)) > 0.01
        or str(getattr(vl, "color_lut", "none")) != "none"
        or any(abs(float(getattr(vl, f"color_{k}", 0.0))) > 0.01 for k in ("exposure", "contrast", "saturation", "temperature", "highlights", "shadows"))
    ):
        return False
    # Allow SubtitleLayer and Blur Glass VectorLayers (handled directly in FFmpeg C++!)
    blur_layers = []
    for l in vis_layers:
        if l is vl or l.layer_type == LayerType.SUBTITLE:
            continue
        if l.layer_type == LayerType.VECTOR and float(getattr(l, "backdrop_blur", 0.0)) > 0.5 and getattr(l, "paths", None):
            blur_layers.append(l)
        else:
            return False
    for k in ("rotation", "rot_x", "rot_y", "shear_x", "shear_y"):
        tr = vl.tracks.get(k)
        if tr is not None and (abs(float(tr.default_value or 0.0)) > 1e-3 or bool(tr.keyframes)):
            return False

    doc_fps = max(1.0, float(doc.fps))
    if (
        int(getattr(vl, "clip_start_frame", 0)) > 0
        or int(getattr(vl, "clip_end_frame", 0)) > 0
        or int(getattr(vl, "source_start_frame", 0)) > 0
    ):
        return False
    v_sf = int(getattr(vl, "start_frame", 0))
    if v_sf > start_frame:
        return False
    ss_sec = max(0.0, (start_frame - v_sf) / doc_fps)
    total_out_frames = max(1, int(round(duration_sec * target_fps)))
    preset_map = {"small": ("veryfast", "28"), "fast": ("ultrafast", "24"), "medium": ("superfast", "20"), "high": ("fast", "17")}
    preset, crf = preset_map.get(quality, ("superfast", "20"))

    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-progress", "pipe:1", "-nostats", "-threads", "0"]
    if use_gpu:
        cmd.extend(["-hwaccel", "auto"])
    cmd.extend(["-ss", f"{ss_sec:.3f}", "-t", f"{duration_sec:.3f}", "-i", vl.video_path])
    audio_filters: list[str] = []
    audio_labels: list[str] = []
    for atrack in doc.audio_tracks:
        _append_audio_track_filter(cmd, audio_filters, audio_labels, atrack, doc, start_frame, doc_fps)

    if _has_audio_stream(vl.video_path):
        v_vol = max(0.0, float(getattr(doc, "video_volume", 1.0)))
        chain = ["[0:a]aformat=sample_rates=44100:channel_layouts=stereo"]
        if abs(v_vol - 1.0) > 1e-3:
            chain.append(f"volume={v_vol:.3f}")
        lbl = f"a{len(audio_labels)}"
        audio_filters.append(f"{','.join(chain)}[{lbl}]")
        audio_labels.append(f"[{lbl}]")

    bg_raw = str(getattr(doc, "background_color", "white") or "white").strip()
    pad_col = f"0x{bg_raw[1:]}" if (bg_raw.startswith("#") and len(bg_raw) == 7) else "white"
    vf_parts = [f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:{pad_col}", f"fps={target_fps}"]
    # Apply Blur Glass boxes directly in FFmpeg C++ (20x faster than Python frame-by-frame)
    for bl in blur_layers:
        xs = [pt.pos.x for vp in bl.paths for pt in vp.points]
        ys = [pt.pos.y for vp in bl.paths for pt in vp.points]
        if not xs or not ys:
            continue
        sx_sc = w / max(1.0, float(doc.width))
        sy_sc = h / max(1.0, float(doc.height))
        bx = max(0, min(w - 4, int(round(min(xs) * sx_sc))))
        by = max(0, min(h - 4, int(round(min(ys) * sy_sc))))
        bw = max(4, min(w - bx, int(round((max(xs) - min(xs)) * sx_sc))))
        bh = max(4, min(h - by, int(round((max(ys) - min(ys)) * sy_sc))))
        cs_f = max(0, int(getattr(bl, "clip_start_frame", 0)))
        ce_f = int(getattr(bl, "clip_end_frame", 0))
        if ce_f <= 0:
            vf_parts.append(f"split[base][blursrc];[blursrc]crop={bw}:{bh}:{bx}:{by},boxblur=10:2[blurred];[base][blurred]overlay={bx}:{by}")
        else:
            t0 = max(0.0, (cs_f - start_frame) / doc_fps)
            t1 = max(t0 + 0.05, (ce_f - start_frame) / doc_fps)
            vf_parts.append(f"split[base][blursrc];[blursrc]crop={bw}:{bh}:{bx}:{by},boxblur=10:2[blurred];[base][blurred]overlay={bx}:{by}:enable='between(t,{t0:.3f},{t1:.3f})'")
    srt_tmp: Path | None = None
    if show_subtitles and doc.subtitles:
        def _ts(f_val: int) -> str:
            ms_tot = max(0, int(round(((f_val - start_frame) / doc_fps) * 1000)))
            hh, rem = divmod(ms_tot, 3600000)
            mm, rem = divmod(rem, 60000)
            ss, ms = divmod(rem, 1000)
            return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"
        lines = []
        idx_s = 1
        for sf, ef, txt in doc.subtitles:
            if ef < start_frame or sf > last or not txt.strip():
                continue
            lines.append(f"{idx_s}\n{_ts(max(sf, start_frame))} --> {_ts(min(ef, last))}\n{txt.strip()}\n")
            idx_s += 1
        if lines:
            fd, sp = tempfile.mkstemp(suffix=".srt")
            import os
            os.close(fd)
            srt_tmp = Path(sp)
            srt_tmp.write_text("\n".join(lines), encoding="utf-8")
            esc = str(srt_tmp).replace("\\", "/").replace(":", "\\:")
            vf_parts.append(f"subtitles='{esc}'")

    cmd.extend(["-vf", ",".join(vf_parts)])
    if audio_labels:
        if len(audio_labels) == 1:
            fc = audio_filters[0]
            a_map = audio_labels[0]
        else:
            fc = ";".join(audio_filters) + f";{''.join(audio_labels)}amix=inputs={len(audio_labels)}:duration=longest:normalize=0[aout]"
            a_map = "[aout]"
        cmd.extend(["-filter_complex", fc, "-map", "0:v", "-map", a_map, "-c:a", "aac", "-b:a", "192k"])
    else:
        cmd.extend(["-map", "0:v", "-an"])
    gpu_enc = _detect_gpu_h264_encoder() if use_gpu else []
    v_enc = [*gpu_enc, "-pix_fmt", "yuv420p"] if gpu_enc else ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", preset, "-crf", crf]
    cmd.extend([*v_enc, "-threads", "0", "-t", f"{duration_sec:.3f}", str(out)])

    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
        assert proc.stdout is not None
        for line in proc.stdout:
            if cancel_check and cancel_check():
                proc.kill()
                proc.wait()
                raise RuntimeError("Export cancelled by user.")
            if line.startswith("out_time_us="):
                try:
                    us = int(line.split("=", 1)[1].strip())
                    cur_f = min(total_out_frames, max(1, int(round((us / 1_000_000.0) * target_fps))))
                    if progress_cb:
                        progress_cb(cur_f, total_out_frames)
                except Exception:
                    pass
        ret = proc.wait()
        if ret == 0 and out.exists():
            if progress_cb:
                progress_cb(total_out_frames, total_out_frames)
            return True
        return False
    finally:
        if srt_tmp is not None and srt_tmp.exists():
            try:
                srt_tmp.unlink()
            except Exception:
                pass


def export_video_ffmpeg(
    doc: Document,
    output_path: str | Path,
    fmt: str = "mp4",
    start_frame: int = 0,
    end_frame: int | None = None,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
    out_width: int | None = None,
    out_height: int | None = None,
    out_fps: int | None = None,
    quality: str = "medium",
    show_subtitles: bool = False,
    use_gpu: bool = True,
    transparent_bg: bool = False,
) -> Path:
    """Stream rendered RGBA frames directly to FFmpeg to create MP4, WebM, or GIF."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    last = (doc.total_frames - 1) if end_frame is None else min(end_frame, doc.total_frames - 1)

    w, h = _ensure_even_dimensions(out_width or doc.width, out_height or doc.height, fmt)
    target_fps = max(1, out_fps or doc.fps)
    duration_sec = max(1, last - start_frame + 1) / max(1, doc.fps)
    total_out_frames = max(1, int(round(duration_sec * target_fps)))

    if fmt == "mp4" and not transparent_bg and _try_fast_ffmpeg_video_export(
        doc, out, start_frame, last, w, h, target_fps, duration_sec, quality, show_subtitles, progress_cb, cancel_check, use_gpu=use_gpu
    ):
        return out

    cmd = [
        "ffmpeg",
        "-y",
        "-loglevel", "error",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgba",
        "-s", f"{w}x{h}",
        "-r", str(target_fps),
        "-i", "-",
    ]

    audio_filters: list[str] = []
    audio_labels: list[str] = []
    if fmt in ("mp4", "webm"):
        # 1. Collect AudioTracks
        for atrack in doc.audio_tracks:
            _append_audio_track_filter(cmd, audio_filters, audio_labels, atrack, doc, start_frame, float(doc.fps))

        # 2. Collect visible VideoLayers that have audio streams
        for lyr in doc.layers:
            if lyr.layer_type == LayerType.VIDEO and getattr(lyr, "visible", True):
                vp = getattr(lyr, "video_path", "")
                if vp and Path(vp).exists() and _has_audio_stream(vp):
                    cs = max(int(getattr(lyr, "start_frame", 0)), int(getattr(lyr, "clip_start_frame", 0)))
                    ce = int(getattr(lyr, "clip_end_frame", 0))
                    if (ce > 0 and ce < start_frame) or cs > last:
                        continue
                    vis_s = max(start_frame, cs)
                    vis_e = min(last, ce) if ce > 0 else last
                    if vis_e < vis_s:
                        continue
                    inp_idx = len([x for x in cmd if x == "-i"])
                    v_fps = float(getattr(lyr, "fps", doc.fps) or doc.fps)
                    src_off_sec = max(0, int(getattr(lyr, "source_start_frame", 0))) / max(1.0, v_fps)
                    in_ss = src_off_sec + max(0.0, (vis_s - cs) / max(1.0, float(doc.fps)))
                    in_t = max(0.05, (vis_e - vis_s + 1) / max(1.0, float(doc.fps)))
                    delay_ms = int(round(max(0.0, (vis_s - start_frame) / max(1.0, float(doc.fps))) * 1000))
                    cmd.extend(["-ss", f"{in_ss:.3f}", "-t", f"{in_t:.3f}", "-i", vp])
                    chain = [f"[{inp_idx}:a]aformat=sample_rates=44100:channel_layouts=stereo"]
                    if delay_ms > 0:
                        chain.append(f"adelay={delay_ms}|{delay_ms}")
                    v_vol = max(0.0, float(getattr(doc, "video_volume", 1.0)))
                    if abs(v_vol - 1.0) > 1e-3:
                        chain.append(f"volume={v_vol:.3f}")
                    lbl = f"a{len(audio_labels)}"
                    audio_filters.append(f"{','.join(chain)}[{lbl}]")
                    audio_labels.append(f"[{lbl}]")

    if audio_labels:
        if len(audio_labels) == 1:
            fc = f"{audio_filters[0]}"
            a_map = audio_labels[0]
        else:
            fc = ";".join(audio_filters) + f";{''.join(audio_labels)}amix=inputs={len(audio_labels)}:duration=longest:normalize=0[aout]"
            a_map = "[aout]"
        cmd.extend(["-filter_complex", fc, "-map", "0:v", "-map", a_map, "-t", f"{duration_sec:.3f}"])
        if fmt == "mp4":
            cmd.extend(["-c:a", "aac", "-b:a", "192k"])
        else:
            cmd.extend(["-c:a", "libopus"])

    if fmt == "mp4":
        preset_map = {
            "small": ("veryfast", "28"),
            "fast": ("ultrafast", "24"),
            "medium": ("superfast", "20"),
            "high": ("fast", "17"),
        }
        preset, crf = preset_map.get(quality, ("veryfast", "20"))
        gpu_enc = _detect_gpu_h264_encoder() if use_gpu else []
        if gpu_enc:
            cmd.extend([*gpu_enc, "-pix_fmt", "yuv420p", "-threads", "0"])
        else:
            cmd.extend(["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", preset, "-crf", crf, "-threads", "0"])
    elif fmt == "webm":
        bv = "1M" if quality == "small" else ("3M" if quality == "high" else "2M")
        pf = "yuva420p" if transparent_bg else "yuv420p"
        cmd.extend(["-c:v", "libvpx-vp9", "-b:v", bv, "-deadline", "realtime", "-pix_fmt", pf])
    elif fmt == "gif":
        vf_gif = (
            "split[s0][s1];[s0]palettegen=reserve_transparent=on[p];[s1][p]paletteuse"
            if transparent_bg
            else "split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse"
        )
        cmd.extend(["-vf", vf_gif])
    else:
        raise ValueError(f"Unsupported export format: {fmt}")

    cmd.append(str(out))

    with tempfile.NamedTemporaryFile(mode="w+b", suffix=".log", delete=True) as err_file:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=err_file,
        )
        assert proc.stdin is not None

        try:
            for out_idx in range(total_out_frames):
                if cancel_check and cancel_check():
                    proc.kill()
                    proc.wait()
                    raise RuntimeError("Export cancelled by user.")
                src_frame = start_frame + (out_idx / target_fps) * doc.fps
                img = render_to_qimage(
                    doc,
                    src_frame,
                    show_bones=False,
                    show_subtitles=show_subtitles,
                    out_width=w,
                    out_height=h,
                    transparent_bg=transparent_bg,
                )
                proc.stdin.write(memoryview(img.constBits()))
                if progress_cb:
                    progress_cb(out_idx + 1, total_out_frames)
            proc.stdin.close()
            ret = proc.wait()
            if ret != 0:
                err_file.seek(0)
                stderr = err_file.read().decode("utf-8", errors="replace")
                raise RuntimeError(f"FFmpeg failed (code {ret}): {stderr}")
        except Exception:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            raise

    return out


def _qpath_to_svg_d(qp) -> str:
    """Convert a QPainterPath (including cubic Bezier segments) into an SVG path `d` string."""
    parts: list[str] = []
    i = 0
    n = qp.elementCount()
    while i < n:
        el = qp.elementAt(i)
        if el.isMoveTo():
            parts.append(f"M {el.x:.2f} {el.y:.2f}")
            i += 1
        elif el.isLineTo():
            parts.append(f"L {el.x:.2f} {el.y:.2f}")
            i += 1
        elif el.isCurveTo() and i + 2 < n:
            c2 = qp.elementAt(i + 1)
            end = qp.elementAt(i + 2)
            parts.append(f"C {el.x:.2f} {el.y:.2f} {c2.x:.2f} {c2.y:.2f} {end.x:.2f} {end.y:.2f}")
            i += 3
        else:
            i += 1
    return " ".join(parts)


def _svg_color_attrs(raw_color: str, attr_name: str, enabled: bool, escape_fn) -> str:
    """Format an SVG fill/stroke attribute pair, splitting Qt #AARRGGBB into color + *-opacity."""
    if not enabled:
        return f'{attr_name}="none"'
    s = str(raw_color or "").strip()
    if s.startswith("#") and len(s) == 9:
        try:
            a = int(s[1:3], 16) / 255.0
            rgb = f"#{s[3:9]}"
            return f'{attr_name}="{escape_fn(rgb)}" {attr_name}-opacity="{a:.3f}"'
        except ValueError:
            pass
    return f'{attr_name}="{escape_fn(s)}"'


def _render_frame_svg_text(doc: Document, frame: float) -> str:
    """Serialize visible non-guide VectorLayers at *frame* into a smooth Bezier SVG string."""
    from xml.sax.saxutils import escape
    from src.core.interpolation.evaluator import evaluate_layer_transform, evaluate_track
    from src.core.model.layers import SwitchLayer, VectorLayer
    from src.engine.rendering.vector_brushes import _build_qpath

    def _layer_transform_svg(lyr, tf) -> str:
        ox = float(getattr(lyr, "origin_x", 0.0) or 0.0)
        oy = float(getattr(lyr, "origin_y", 0.0) or 0.0)
        if abs(ox) > 1e-4 or abs(oy) > 1e-4:
            return (
                f"translate({tf.x + ox:.2f},{tf.y + oy:.2f}) "
                f"rotate({tf.rotation:.2f}) scale({tf.scale_x:.3f},{tf.scale_y:.3f}) "
                f"translate({-ox:.2f},{-oy:.2f})"
            )
        return f"translate({tf.x:.2f},{tf.y:.2f}) rotate({tf.rotation:.2f}) scale({tf.scale_x:.3f},{tf.scale_y:.3f})"

    def _collect_vectors(layers, out_elems: list[str]) -> None:
        for lyr in layers:
            if not lyr.visible or getattr(lyr, "dont_render", False):
                continue
            cs = int(getattr(lyr, "clip_start_frame", 0) or 0)
            ce = int(getattr(lyr, "clip_end_frame", 0) or 0)
            if (cs > 0 and frame < cs) or (ce > 0 and frame > ce):
                continue
            tf = evaluate_layer_transform(lyr, frame)
            tx = _layer_transform_svg(lyr, tf)
            if isinstance(lyr, VectorLayer) and lyr.paths:
                out_elems.append(f'  <g id="{escape(lyr.name)}" transform="{tx}" opacity="{tf.opacity:.3f}">')
                for vp in lyr.paths:
                    if not vp.points or int(frame + 1e-6) < int(getattr(vp, "start_frame", 0) or 0):
                        continue
                    qp = _build_qpath(vp, None, None, lyr.point_tracks, frame, layer=lyr)
                    d_str = _qpath_to_svg_d(qp)
                    if not d_str:
                        continue
                    if vp.closed and not d_str.endswith("Z"):
                        d_str += " Z"
                    st = vp.style
                    fc_tr = lyr.point_tracks.get(f"{vp.id}:fill_color")
                    sc_tr = lyr.point_tracks.get(f"{vp.id}:stroke_color")
                    sw_tr = lyr.point_tracks.get(f"{vp.id}:stroke_width")
                    fill_col = str(evaluate_track(fc_tr, frame)) if fc_tr is not None else st.fill_color
                    stroke_col = str(evaluate_track(sc_tr, frame)) if sc_tr is not None else st.stroke_color
                    stroke_w = max(0.0, float(evaluate_track(sw_tr, frame))) if sw_tr is not None else float(st.stroke_width)
                    fill_attr = _svg_color_attrs(fill_col, "fill", bool(st.fill_enabled), escape)
                    stroke_attr = _svg_color_attrs(stroke_col, "stroke", bool(st.stroke_enabled), escape)
                    cap = str(getattr(st, "stroke_cap", getattr(st, "line_cap", "round")) or "round")
                    join = str(getattr(st, "stroke_join", getattr(st, "line_join", "round")) or "round")
                    out_elems.append(
                        f'    <path d="{d_str}" {fill_attr} {stroke_attr} '
                        f'stroke-width="{stroke_w:.2f}" stroke-linecap="{escape(cap)}" '
                        f'stroke-linejoin="{escape(join)}" opacity="{st.opacity:.3f}"/>'
                    )
                out_elems.append("  </g>")
            elif isinstance(lyr, SwitchLayer) and lyr.children:
                active_id = str(evaluate_track(lyr.active_child_track, frame))
                target_ch = next((c for c in lyr.children if c.id == active_id), lyr.children[0])
                out_elems.append(f'  <g id="{escape(lyr.name)}" transform="{tx}" opacity="{tf.opacity:.3f}">')
                _collect_vectors([target_ch], out_elems)
                out_elems.append("  </g>")
            elif getattr(lyr, "children", None):
                out_elems.append(f'  <g id="{escape(lyr.name)}" transform="{tx}" opacity="{tf.opacity:.3f}">')
                _collect_vectors(lyr.children, out_elems)
                out_elems.append("  </g>")

    elems: list[str] = []
    _collect_vectors(doc.layers, elems)
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{doc.width}" height="{doc.height}" '
        f'viewBox="0 0 {doc.width} {doc.height}">\n'
        f'  <rect width="100%" height="100%" fill="{escape(doc.background_color)}"/>\n'
        + "\n".join(elems)
        + "\n</svg>\n"
    )


def export_single_svg(doc: Document, output_path: str | Path, frame: float = 0.0) -> Path:
    """Export visible VectorLayers at *frame* as one standalone smooth Bezier SVG file."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_render_frame_svg_text(doc, float(frame)), encoding="utf-8")
    return out


def export_svg_sequence(
    doc: Document,
    output_dir: str | Path,
    start_frame: int = 0,
    end_frame: int | None = None,
) -> int:
    """Export visible VectorLayers for each frame as standalone smooth Bezier SVG files."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    last_f = (doc.total_frames - 1) if end_frame is None else min(doc.total_frames - 1, end_frame)
    count = 0
    for f in range(max(0, start_frame), last_f + 1):
        (out_dir / f"frame_{f:04d}.svg").write_text(_render_frame_svg_text(doc, float(f)), encoding="utf-8")
        count += 1
    return count
