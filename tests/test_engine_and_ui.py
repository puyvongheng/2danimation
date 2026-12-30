from __future__ import annotations

import os
import struct
import wave
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.core.model.document import create_demo_rig_document
from src.core.presets.khmer_comedy_story import create_khmer_comedy_story
from src.core.presets.khmer_modular_rig import create_khmer_modular_demo_document
from src.core.presets.khm_ghost_project import create_scene_document
from src.core.serialization.khm_project_builder import build_full_khmer_ghost_project
from src.core.model.layers import SwitchLayer, VectorLayer
from src.engine.audio import extract_wav_peaks, generate_auto_lipsync
from src.engine.exporter import export_png_sequence, export_video_ffmpeg
from src.engine.renderer import render_to_qimage
from src.ui.main_window import MainWindow


def _ensure_qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_offscreen_render_and_export(tmp_path: Path) -> None:
    _ensure_qapp()
    doc = create_demo_rig_document()
    doc.width = 320
    doc.height = 180
    doc.total_frames = 6

    img = render_to_qimage(doc, 0.0)
    assert img.width() == 320 and img.height() == 180

    png_dir = tmp_path / "pngs"
    saved = export_png_sequence(doc, png_dir, start_frame=0, end_frame=4)
    assert len(saved) == 5
    assert all(p.exists() and p.stat().st_size > 0 for p in saved)

    mp4_path = tmp_path / "out.mp4"
    export_video_ffmpeg(doc, mp4_path, fmt="mp4", start_frame=0, end_frame=4)
    assert mp4_path.exists() and mp4_path.stat().st_size > 0


def test_audio_peaks_and_auto_lipsync(tmp_path: Path) -> None:
    wav_path = tmp_path / "speech.wav"
    sample_rate = 8000
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        # 0.25s silence + 0.25s loud tone
        silence = struct.pack("<" + "h" * 2000, *([0] * 2000))
        tone = struct.pack("<" + "h" * 2000, *([15000 if i % 2 == 0 else -15000 for i in range(2000)]))
        wf.writeframes(silence + tone)

    peaks = extract_wav_peaks(wav_path, fps=24)
    assert len(peaks) >= 10

    sw = SwitchLayer(name="Mouth")
    sw.children = [VectorLayer(name="Rest"), VectorLayer(name="Open")]
    count = generate_auto_lipsync(peaks, sw, threshold=0.1)
    assert count >= 2


def test_main_window_smoke() -> None:
    _ensure_qapp()
    win = MainWindow()
    assert win.viewport is not None
    assert win.layer_panel is not None
    assert win.timeline_panel is not None
    win.close()
    win.deleteLater()
    QApplication.processEvents()


def test_khmer_comedy_story_renders() -> None:
    _ensure_qapp()
    doc = create_khmer_comedy_story()
    assert doc.total_frames == 384
    assert len(doc.layers) == 8
    img = render_to_qimage(doc, 120.0)
    assert img.width() == 1280 and img.height() == 720


def test_khmer_modular_hd_rig_renders() -> None:
    _ensure_qapp()
    char_dir = Path("assets/characters/Khmer_Moho_Modular_HD")
    if not char_dir.exists():
        return
    doc = create_khmer_modular_demo_document(char_dir)
    img = render_to_qimage(doc, 18.0)
    assert img.width() == 1280 and img.height() == 720


def test_khmer_ghost_project_builds_and_renders(tmp_path: Path) -> None:
    _ensure_qapp()
    proj_dir = build_full_khmer_ghost_project(tmp_path / "ghost_proj")
    assert (proj_dir / "១០_ឈុតឆាក" / "SCENE_01.anim").exists()
    assert (proj_dir / "១១_អក្សររត់" / "ខ្មោចខ្លាចមនុស្ស.srt").exists()
    assert (proj_dir / "១២_វីដេអូចុងក្រោយ" / "ខ្មោចខ្លាចមនុស្ស_project.zip").exists()

    sdoc = create_scene_document(3)
    img = render_to_qimage(sdoc, 48.0)
    assert img.width() == 1920 and img.height() == 1080


def test_layer_panel_shows_active_layer_with_selected_shape_and_force_default_off() -> None:
    from PySide6.QtWidgets import QPushButton

    from src.core.model.layers import BoneLayer
    from src.core.model.shapes import make_ellipse_path
    from src.core.model.types import ToolType

    _ensure_qapp()
    win = MainWindow()
    try:
        v1 = VectorLayer(name="Target Vector")
        rig = BoneLayer(name="Bone Rig")
        win.state.doc.layers = [rig, v1]
        win.state.document_changed.emit()
        win.state.select_layer(v1.id)
        win.state.add_shape(make_ellipse_path(100.0, 100.0, 40.0, 40.0))

        # Even with a shape selected (selected_path_idx == 0) and shapes hidden in tree,
        # the active VectorLayer row in Layers must remain selected and bold.
        assert win.state.selected_path_idx == 0
        sel_items = win.layer_panel._tree.selectedItems()
        assert len(sel_items) == 1
        assert sel_items[0].data(0, 0x0100) == v1.id
        assert sel_items[0].font(2).bold() is True

        # Selecting Bone Rig and drawing a shape auto-creates Vector Layer and highlights it
        win.state.select_layer(rig.id)
        win.state.add_shape(make_ellipse_path(120.0, 120.0, 20.0, 20.0))
        auto_id = win.state.selected_layer_id
        assert auto_id is not None and auto_id != rig.id
        sel_items_auto = win.layer_panel._tree.selectedItems()
        assert len(sel_items_auto) == 1
        assert sel_items_auto[0].data(0, 0x0100) == auto_id
        assert sel_items_auto[0].font(2).bold() is True

        # Force tool options bar has Force toggle defaulting to OFF
        from src.ui.tool_options_bar import ToolOptionsBar
        opt_bar = win.findChild(ToolOptionsBar)
        assert opt_bar is not None
        win.state.set_tool(ToolType.FORCE)
        force_btns = [b for b in opt_bar.findChildren(QPushButton) if b.text().startswith("Force:")]
        assert len(force_btns) == 1
        assert force_btns[0].text() == "Force: OFF"
        assert force_btns[0].isChecked() is False
        force_btns[0].click()
        assert rig.force_enabled is True
        assert force_btns[0].text() == "Force: ON"
        force_btns[0].click()
        assert rig.force_enabled is False
        assert force_btns[0].text() == "Force: OFF"

        # Wind Field tool options bar includes Flow pattern selector, Lines, Curve, Rand and renders all 5 patterns
        from PySide6.QtWidgets import QComboBox, QLabel
        from src.core.model.layers import WindLayer
        wl = WindLayer(name="Wind Folder", wind_strength=85.0)
        win.state.doc.layers.append(wl)
        assert win.state.move_layer_into(rig.id, wl.id) is True
        assert any(c.id == rig.id for c in wl.children)
        win.state.select_layer(wl.id)
        win.state.set_tool(ToolType.WIND_FIELD)
        lbl_texts = {lbl.text() for lbl in opt_bar.findChildren(QLabel)}
        assert {"Flow:", "Lines:", "Curve:", "Rand:"}.issubset(lbl_texts)
        combos = opt_bar.findChildren(QComboBox)
        assert len(combos) >= 1
        pat_items = [combos[0].itemData(i) for i in range(combos[0].count())]
        assert pat_items == ["flow", "arrows", "circular", "up_down", "wave_curve"]
        for pat in pat_items:
            wl.wind_pattern = pat
            img = render_to_qimage(win.state.doc, 6.0)
            assert img.width() == win.state.doc.width
    finally:
        win.close()
    win.deleteLater()
    QApplication.processEvents()
