"""Tests for Studio Command Palette (Ctrl+K) and modern icon/theme integration."""
from __future__ import annotations

from PySide6.QtWidgets import QApplication

from src.core.model.types import ToolType
from src.ui.dialogs.command_palette import CommandPaletteDialog, build_studio_commands
from src.ui.main_window import MainWindow
from src.ui.modern_icons import make_studio_icon
from src.ui.modern_tool_icons import make_modern_tool_icon
from src.ui.theme import apply_theme, get_saved_theme


def test_modern_icons_and_command_palette() -> None:
    app = QApplication.instance() or QApplication([])
    assert app is not None

    orig_theme = get_saved_theme()
    apply_theme(app, "dark", persist=False)
    for tool in ToolType:
        ico = make_modern_tool_icon(tool)
        assert not ico.isNull()

    for nm in ("app_logo", "search", "theme_sun", "theme_moon", "save", "trash", "mirror", "bolt", "paw"):
        assert not make_studio_icon(nm, size=16).isNull()

    win = MainWindow()
    cmds = build_studio_commands(win)
    labels = {c.label for c in cmds}
    assert "Layers Panel" in labels
    assert "Toggle Dark / Light Theme" in labels
    assert len([c for c in cmds if c.category == "Tool"]) == len(list(ToolType))

    dlg = CommandPaletteDialog(win)
    dlg._refilter("orbit")
    assert dlg._list.count() >= 2
    dlg._refilter("brush")
    assert any("[F]" in dlg._list.item(i).text() for i in range(dlg._list.count()))
    dlg._refilter("layers panel")
    assert dlg._list.count() >= 1
    assert "Layers Panel" in dlg._list.item(0).text()

    # Layer overview helpers work cleanly
    win.layer_panel.collapse_all_layers()
    win.layer_panel.expand_all_layers()
    assert win.layer_panel.clear_all_solo() == 0

    # Timeline Marker & Subtitle Cue jump commands in Command Palette
    win.state.doc.markers[24] = "Jump Apex"
    win.state.doc.markers[72] = "Splash"
    win.state.doc.subtitles.append((48, 68, "Hello fox"))
    cmds2 = build_studio_commands(win)
    lbl_map = {c.label: c for c in cmds2}
    assert "F24: Jump Apex" in lbl_map
    assert "F72: Splash" in lbl_map
    assert "F48: Hello fox" in lbl_map
    assert "Run Project Health Audit" in lbl_map
    assert "Toggle Rule of Thirds (3×3 Grid)" in lbl_map
    assert "Toggle Click-Through (Ignored by Layer Selector)" in lbl_map
    assert "Toggle Layer Style Effects (Show/Hide FX)" in lbl_map
    assert "Toggle Sort Children by Z Depth" in lbl_map
    assert "Toggle Vector Antialiasing (Pixel Edges)" in lbl_map
    assert "Toggle Snap To Grid" in lbl_map
    assert "Toggle Camera Path Trajectory" in lbl_map
    assert "Toggle On-Canvas Layer Labels" in lbl_map
    prev_lbl = win.state.show_labels
    lbl_map["Toggle On-Canvas Layer Labels"].callback()
    assert win.state.show_labels is (not prev_lbl)
    lbl_map["Toggle On-Canvas Layer Labels"].callback()
    assert win.state.show_labels is prev_lbl
    assert "Toggle Group Masking" in lbl_map
    assert "Toggle Vector Brushes (Fast Draft)" in lbl_map
    assert "Toggle Vector Shape Effects (Gradients/Soft Edge)" in lbl_map
    assert "Toggle Vector Gap Filling (Seal Seams)" in lbl_map
    prev_snap = win.viewport._snap_to_grid
    lbl_map["Toggle Snap To Grid"].callback()
    assert win.viewport._snap_to_grid is (not prev_snap)
    lbl_map["Toggle Snap To Grid"].callback()
    assert win.viewport._snap_to_grid is prev_snap
    prev_cp = win.viewport._show_camera_path
    lbl_map["Toggle Camera Path Trajectory"].callback()
    assert win.viewport._show_camera_path is (not prev_cp)
    lbl_map["Toggle Camera Path Trajectory"].callback()
    assert win.viewport._show_camera_path is prev_cp
    assert "Repair Dangling Layer / Bone References" in lbl_map
    # Actually invoke Repair command end-to-end (catches missing ConsolePanel methods)
    lbl_map["Repair Dangling Layer / Bone References"].callback()
    assert "Reset Selected Layer Transform" in lbl_map
    lbl_map["Reset Selected Layer Transform"].callback()
    assert "Export Video / GIF / PNG" in lbl_map
    assert "Export Current Frame SVG..." in lbl_map
    assert hasattr(win, "_open_export") and hasattr(win, "_export_current_frame_svg")
    lbl_map["F24: Jump Apex"].callback()
    assert win.state.current_frame == 24
    lbl_map["Jump to Next Timeline Marker"].callback()
    assert win.state.current_frame == 72
    lbl_map["F48: Hello fox"].callback()
    assert win.state.current_frame == 48

    # Theme switch runs cleanly end-to-end without mutating saved user theme preference
    apply_theme(app, "light", persist=False)
    apply_theme(app, "dark", persist=False)
    apply_theme(app, orig_theme, persist=False)
    dlg.close()
    win.close()
    dlg.deleteLater()
    win.deleteLater()
    app.processEvents()
