"""Video Cut / Trim / Merge / Ripple-Delete Engine (ported from tool tleslet souns movie)."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from src.core.model.types import AudioTrack


def _find_ffmpeg() -> str | None:
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def kept_subtitle_indices(
    subtitles: list[tuple[int, int, str]],
    del_start: int,
    del_end: int,
) -> list[int]:
    """Return original indices of subtitles retained by ripple_delete_timeline_range()."""
    if max(0, int(del_end) - int(del_start)) <= 0:
        return list(range(len(subtitles)))
    return [i for i, (sf, ef, _txt) in enumerate(subtitles) if not (sf >= del_start and ef <= del_end)]


def ripple_delete_timeline_range(
    subtitles: list[tuple[int, int, str]],
    audio_tracks: list[AudioTrack],
    del_start: int,
    del_end: int,
) -> tuple[list[tuple[int, int, str]], list[AudioTrack]]:
    """Remove [del_start, del_end] from subtitles & audio tracks and shift later items left."""
    shift = max(0, int(del_end) - int(del_start))
    if shift <= 0:
        return list(subtitles), list(audio_tracks)

    new_subs: list[tuple[int, int, str]] = []
    for sf, ef, txt in subtitles:
        if ef <= del_start:
            new_subs.append((sf, ef, txt))
        elif sf >= del_end:
            nsf = max(0, sf - shift)
            nef = max(nsf + 1, ef - shift)
            new_subs.append((nsf, nef, txt))
        elif sf >= del_start and ef <= del_end:
            continue
        elif sf < del_start < ef <= del_end:
            new_subs.append((sf, max(sf + 1, del_start), txt))
        elif del_start <= sf < del_end < ef:
            new_subs.append((del_start, max(del_start + 1, ef - shift), txt))
        else:
            new_subs.append((sf, max(sf + 1, ef - shift), txt))

    new_audio: list[AudioTrack] = []
    for tr in audio_tracks:
        dur = max(1, len(tr.waveform_peaks))
        ts = tr.start_frame
        te = ts + dur
        if te <= del_start:
            new_audio.append(tr)
        elif ts >= del_end:
            tr.start_frame = max(0, ts - shift)
            new_audio.append(tr)
        elif ts >= del_start and te <= del_end:
            continue
        else:
            if ts >= del_start:
                tr.start_frame = max(0, del_start)
            new_audio.append(tr)
    return new_subs, new_audio


def trim_video_ffmpeg(src_path: str | Path, out_path: str | Path, start_sec: float, end_sec: float) -> bool:
    """Fast lossless video range cut/trim using FFmpeg (-c copy)."""
    ffmpeg = _find_ffmpeg()
    if not ffmpeg:
        return False
    dur = max(0.05, float(end_sec) - float(start_sec))
    res = subprocess.run(
        [
            ffmpeg, "-y",
            "-ss", f"{max(0.0, float(start_sec)):.3f}",
            "-i", str(src_path),
            "-t", f"{dur:.3f}",
            "-c", "copy",
            str(out_path),
        ],
        capture_output=True,
    )
    return res.returncode == 0 and Path(out_path).is_file()


def merge_videos_ffmpeg(video_paths: list[str | Path], out_path: str | Path) -> bool:
    """Concatenate multiple video clips into one output file using FFmpeg concat demuxer."""
    ffmpeg = _find_ffmpeg()
    if not ffmpeg or not video_paths:
        return False
    with tempfile.TemporaryDirectory(prefix="anim_merge_") as td:
        tmp_list = Path(td) / "concat.txt"
        lines = [
            "file '" + Path(vp).resolve().as_posix().replace("'", "'\\''") + "'"
            for vp in video_paths
        ]
        tmp_list.write_text("\n".join(lines), encoding="utf-8")
        res = subprocess.run(
            [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(tmp_list), "-c", "copy", str(out_path)],
            capture_output=True,
        )
    return res.returncode == 0 and Path(out_path).is_file()
