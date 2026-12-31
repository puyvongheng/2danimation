"""Studio Command Palette (Ctrl+K) — fast fuzzy search for tools, panels, and actions."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from PySide6.QtCore import QEvent, QSettings, QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.core.model.types import ToolType
from src.ui.modern_icons import make_studio_icon
from src.ui.modern_tool_icons import make_modern_tool_icon
from src.ui.theme import is_light_mode
from src.ui.tool_options.hints import get_tool_display_name

_TOOL_SHORTCUTS: dict[ToolType, str] = {
    ToolType.SELECT: "G",
    ToolType.TRANSFORM_POINTS: "T",
    ToolType.PEN: "A",
    ToolType.CURVATURE: "C",
    ToolType.BRUSH: "F",
    ToolType.DRAW_SHAPE: "E",
    ToolType.SHAPE_BUILDER: "Shift+M",
    ToolType.BLOB_BRUSH: "Shift+B",
    ToolType.ERASER: "Shift+E",
    ToolType.DELETE_EDGE: "D",
    ToolType.MAGNET: "X",
    ToolType.SELECT_SHAPE: "Q",
    ToolType.CREATE_SHAPE: "U",
    ToolType.PAINT_BUCKET: "K",
    ToolType.LINE_WIDTH: "W",
    ToolType.HIDE_EDGE: "Shift+H",
    ToolType.EYEDROPPER: "I",
    ToolType.SELECT_BONE: "B",
    ToolType.ADD_BONE: "A",
    ToolType.POSE_BONE: "T",
    ToolType.IK_POSE: "Z",
    ToolType.REPARENT_BONE: "P",
    ToolType.BONE_STRENGTH: "S",
    ToolType.BIND_POINTS: "I",
    ToolType.TRANSFORM: "M",
    ToolType.SET_ORIGIN: "O",
    ToolType.CAMERA: "4",
    ToolType.ZOOM_CAMERA: "5",
    ToolType.ROLL_CAMERA: "6",
    ToolType.PANTILT_CAMERA: "7",
    ToolType.ORBIT_CAMERA: "8",
    ToolType.HAND: "H",
    ToolType.ORBIT_WORKSPACE: "9",
}


@dataclass
class PaletteCommand:
    label: str
    category: str
    keywords: str
    icon: QIcon
    callback: Callable[[], None]
    shortcut: str = ""


def _load_recent() -> list[str]:
    vals = QSettings("2DCartoonStudio", "CommandPalette").value("recent", [])
    return [str(v) for v in (vals if isinstance(vals, list) else [])][:8]


def _save_recent(label: str) -> None:
    rec = [x for x in _load_recent() if x != label]
    rec.insert(0, label)
    QSettings("2DCartoonStudio", "CommandPalette").setValue("recent", rec[:8])


def build_studio_commands(main_win) -> list[PaletteCommand]:
    """Collect all searchable tools, docks, and quick workflow actions from *main_win*."""
    state = main_win.state
    cmds: list[PaletteCommand] = []

    def _add(label: str, cat: str, kw: str, icon_name: str, fn: Callable[[], None], shortcut: str = "") -> None:
        cmds.append(PaletteCommand(label, cat, kw, make_studio_icon(icon_name, size=16), fn, shortcut))

    _add("New Vector Layer", "Action", "add create layer vector draw", "plus", lambda: state.add_layer("vector"))
    _add("New Bone Rig Layer", "Action", "add create layer bone rig skeleton", "bone", lambda: state.add_layer("bone"))
    _add("New Group Layer", "Action", "add create layer group folder", "folder_plus", lambda: state.add_layer("group"), "Ctrl+G")
    _add("New Switch Layer", "Action", "add create layer switch mouth eyes", "layers", lambda: state.add_layer("switch"))
    _add("New Particle Layer", "Action", "add create layer particle rain fog smoke", "fx_sparkles", lambda: state.add_layer("particle"))
    _add("New Wind Layer", "Action", "add create layer wind breeze physics", "bolt", lambda: state.add_wind_layer())
    _add("Play / Pause Timeline", "Playback", "play pause space preview", "play_outline", lambda: main_win.timeline_panel._playback.toggle(), "Space")
    _add("Jump to Frame 0", "Playback", "start home reset frame 0", "skip_start", lambda: state.set_frame(0), "Home")
    _add("Toggle 3D Orbit View", "View", "3d orbit perspective camera view", "orbit_3d", lambda: (setattr(state, "view_3d_enabled", not state.view_3d_enabled), state.scene_dirty.emit()))
    _add("Reset to Front 2D View", "View", "2d front reset camera", "front_2d", lambda: (state.reset_view_3d(), state.scene_dirty.emit()))
    _add("Fit Stage to View", "View", "fit zoom reset canvas", "fit", lambda: main_win.viewport.fit_to_view())
    _add("Toggle Dark / Light Theme", "View", "theme dark light mode appearance", "theme_sun", lambda: main_win.stage_container._toggle_app_theme())
    _add("Toggle Rule of Thirds (3×3 Grid)", "View", "rule of thirds composition grid 3x3 guide", "grid", lambda: main_win._rule_of_thirds_act.toggle())
    _add("Toggle Action/Title Safe Margins (90%/80%)", "View", "safe area margins title action broadcast guide", "box", lambda: main_win._safe_margins_act.toggle())
    _add("Toggle Center Crosshair (+)", "View", "center crosshair reticle middle guide", "target", lambda: main_win._center_crosshair_act.toggle())
    _add("Toggle Rulers", "View", "rulers measure guide", "sliders", lambda: main_win._rulers_act.toggle())
    _add("Toggle Guidelines", "View", "guidelines snap guide lines", "align_left", lambda: main_win._guides_act.toggle())
    _add("Toggle Snap To Grid", "View", "snap grid align matrix guide", "grid", lambda: main_win._snap_grid_act.toggle())
    _add("Toggle Camera Path Trajectory", "View", "camera path trajectory keyframes curve overlay", "motion_diamond", lambda: (setattr(main_win.viewport, "_show_camera_path", not bool(getattr(main_win.viewport, "_show_camera_path", False))), main_win.viewport.update(), main_win._save_view_settings()))
    _add("Toggle On-Canvas Layer Labels", "View", "layer labels name tags overlay stage", "color_tag", lambda: (setattr(state, "show_labels", not bool(getattr(state, "show_labels", False))), state.scene_dirty.emit()))
    _add("Auto Remove Image Background", "Action", "remove bg cutout transparent wand", "fx_sparkles", lambda: state.remove_image_background())
    _add("Expand All Layer Groups", "Layers", "expand open unfold all groups tree", "arrow_down", lambda: main_win.layer_panel.expand_all_layers())
    _add("Collapse All Layer Groups", "Layers", "collapse close fold all groups tree", "arrow_up", lambda: main_win.layer_panel.collapse_all_layers())
    _add("Clear All Solo Layers", "Layers", "solo unsolo show all clear layers", "eye", lambda: main_win.layer_panel.clear_all_solo())
    _add("Add Keyframe at Current Frame", "Timeline", "keyframe freeze key", "plus_key", lambda: state.keyframe_current_layer(), "K")
    _add("Free RAM / Clear Cache", "System", "ram memory cache clean free", "ram", lambda: main_win._on_free_ram_clicked())
    _add("Open App Settings", "System", "settings preferences theme ram gpu", "sliders", lambda: main_win._open_app_settings())
    _add("Keyboard Shortcuts & Quick Guide", "Help", "shortcuts guide help keys", "kf_details", lambda: main_win._show_help())
    _add("Save Project", "File", "save project", "save", lambda: main_win._save_project() if hasattr(main_win, "_save_project") else None, "Ctrl+S")
    _add("Export Video / GIF / PNG", "File", "export render mp4 webm gif png", "file_export", lambda: main_win._open_export(), "Ctrl+E")
    _add("Export Current Frame SVG...", "File", "export svg vector web frame bezier", "file_export", lambda: main_win._export_current_frame_svg())
    _add("Home Dashboard", "View", "home dashboard projects", "home", lambda: main_win.show_home_dashboard())
    _add("Flip Layer Horizontally", "Rig/Layer", "flip mirror horizontal layer", "flip_h", lambda: state.flip_selected_layer(True))
    def _toggle_auto_orient() -> None:
        lyr = state.get_selected_layer()
        if lyr is not None:
            lyr.orient_to_motion_path = not bool(getattr(lyr, "orient_to_motion_path", False))
            state.scene_dirty.emit()
    _add("Toggle Auto-Orient to Motion Path", "Animation", "auto orient rotate follow tangent rocket motion path", "motion_diamond", _toggle_auto_orient)
    def _toggle_layer_flag(attr: str) -> None:
        lyr = state.get_selected_layer()
        if lyr is not None:
            setattr(lyr, attr, not bool(getattr(lyr, attr, False)))
            state.document_changed.emit()
            state.scene_dirty.emit()
    _add("Toggle Don't Render (Guide Layer)", "Rig/Layer", "dont render guide sketch exclude export layer", "eye", lambda: _toggle_layer_flag("dont_render"))
    _add("Toggle Immune to Camera (Lock HUD)", "Rig/Layer", "immune camera lock hud watermark logo screen fixed", "pin_point", lambda: _toggle_layer_flag("immune_to_camera"))
    _add("Toggle Immune to DOF (Stay Sharp)", "Rig/Layer", "immune dof depth of field focus sharp", "target", lambda: _toggle_layer_flag("immune_to_dof"))
    _add("Toggle Click-Through (Ignored by Layer Selector)", "Rig/Layer", "click through ignore layer selector background pick", "stage_arrow", lambda: _toggle_layer_flag("ignored_by_layer_selector"))
    def _toggle_default_true_flag(attr: str) -> None:
        lyr = state.get_selected_layer()
        if lyr is not None:
            setattr(lyr, attr, not bool(getattr(lyr, attr, True)))
            state.document_changed.emit()
            state.scene_dirty.emit()
    _add("Toggle Layer Style Effects (Show/Hide FX)", "Rig/Layer", "layer style effects fx shadow glow outline toggle draft", "fx_sparkles", lambda: _toggle_default_true_flag("show_layer_effects"))

    from src.engine.rendering.artistic_fx import ART_STYLE_CATALOG

    def _apply_art_style(style_id: str, def_str: float, def_sc: float) -> None:
        lyr = state.get_selected_layer()
        if lyr is None:
            return
        own_tx = state.begin_undo_transaction(f"Art Style: {style_id}")
        lyr.art_style = style_id
        if style_id == "none":
            lyr.comp_noise = 0
            lyr.pixelation = 0
            lyr.art_style_animate = False
        else:
            lyr.art_style_strength = float(def_str)
            lyr.art_style_scale = float(def_sc)
            if style_id == "vintage":
                lyr.comp_noise = max(int(getattr(lyr, "comp_noise", 0)), 18)
            elif style_id == "rough_paper":
                lyr.comp_noise = max(int(getattr(lyr, "comp_noise", 0)), 10)
            elif style_id == "charcoal":
                lyr.comp_noise = max(int(getattr(lyr, "comp_noise", 0)), 14)
        if own_tx:
            state.commit_undo_transaction()
        state.document_changed.emit()
        state.scene_dirty.emit()

    for _sid, _en, _km, _ds, _dsc in ART_STYLE_CATALOG:
        _lbl = f"Art Style: {_en} ({_km})" if _sid != "none" else "Art Style: Clear / None (ដកស្តាយផ្ទៃ)"
        _kw = f"art style fx texture noise grit grain {_sid.replace('_', ' ')} {_en.lower()} {_km}"
        _add(_lbl, "FX Style", _kw, "fx_sparkles" if _sid != "none" else "reset", lambda s=_sid, d=_ds, sc=_dsc: _apply_art_style(s, d, sc))

    def _open_text_gallery(tab_idx: int) -> None:
        from src.ui.dialogs.text_styles_dialog import TextStylesDialog
        TextStylesDialog(state, None, main_win, initial_tab=tab_idx).exec()

    _add("Video Text Styles Gallery (18 Styles)", "Text", "text style 3d gold neon comic glass chrome outline title", "fx_sparkles", lambda: _open_text_gallery(0))
    _add("Text Pop-In Motions Gallery (16 Animations)", "Text", "text motion animation pop slam whip flip typewriter bounce spin elastic", "bolt", lambda: _open_text_gallery(1))
    _add("100 Studio Motions Library (1–100)", "Motion", "100 motion presets entrance exit camera text cartoon particles weather glitch loop ui", "motion_diamond", lambda: _open_text_gallery(2))
    _add("Toggle Sort Children by Z Depth", "Rig/Layer", "sort layers depth z order 2.5d head turn group", "layers", lambda: _toggle_layer_flag("sort_layers_by_depth"))
    _add("Toggle Vector Antialiasing (Pixel Edges)", "Rig/Layer", "vector antialiasing pixel art crisp jagged sharp edge", "grid", lambda: _toggle_default_true_flag("antialiasing"))
    _add("Toggle Group Masking", "Rig/Layer", "masking mask group clip show hide", "layers", lambda: _toggle_default_true_flag("show_masking"))
    _add("Toggle Vector Brushes (Fast Draft)", "Rig/Layer", "vector brushes draft performance stroke preview", "smooth_curve", lambda: _toggle_default_true_flag("show_brushes"))
    _add("Toggle Vector Shape Effects (Gradients/Soft Edge)", "Rig/Layer", "shape effects gradient blur soft edge cel shade", "fx_sparkles", lambda: _toggle_default_true_flag("show_shape_effects"))
    _add("Toggle Vector Gap Filling (Seal Seams)", "Rig/Layer", "gap filling seam anti-alias hairline vector cel", "shapes_stack", lambda: _toggle_layer_flag("gap_filling"))
    _add("Reverse Keyframes (Layer + Children)", "Timeline", "reverse flip backward keyframes animation", "push_left", lambda: state.reverse_selected_layer_keyframes(True))
    _add("Retime: Speed Up 2x (0.5x Duration)", "Timeline", "speed up fast retime keyframes scale", "push_left", lambda: state.scale_selected_layer_timing(0.5, True))
    _add("Retime: Slow Down 0.5x (2.0x Duration)", "Timeline", "slow down stretch retime keyframes scale", "push_right", lambda: state.scale_selected_layer_timing(2.0, True))
    _add("Bake Seamless Ping-Pong Loop", "Timeline", "ping pong loop mirror bounce return keyframes", "loop", lambda: state.ping_pong_selected_layer_keyframes(True))
    _add("Retime: Snap Keyframes to 2s (12fps Cel Look)", "Timeline", "quantize snap 2s 12fps anime cel step keyframes", "graphs", lambda: state.quantize_selected_layer_keyframes(2, set_step_interpolation=True))
    _add("Retime: Snap Keyframes to 3s (8fps Hold)", "Timeline", "quantize snap 3s 8fps hold step keyframes", "graphs", lambda: state.quantize_selected_layer_keyframes(3, set_step_interpolation=True))
    _add("Retime: Stagger Group Children (+2f Cascade)", "Timeline", "stagger cascade offset delay children sequence group", "push_right", lambda: state.stagger_selected_group_children(2))
    _add("Retime: Stagger Group Children (+4f Cascade)", "Timeline", "stagger cascade offset delay children sequence group", "push_right", lambda: state.stagger_selected_group_children(4))
    _add("Retime: Stagger Group Children (Reverse +2f)", "Timeline", "stagger cascade reverse offset delay children group", "push_left", lambda: state.stagger_selected_group_children(2, reverse=True))
    _add("Retime: Simplify Redundant Keyframes", "Timeline", "simplify decimate cleanup remove redundant duplicate flat linear keyframes", "trash", lambda: state.simplify_selected_layer_keyframes(0.05, True))
    _add("Run Project Health Audit", "System", "audit health check missing media orphan bone dense vector", "check", lambda: (main_win.console_dock.show(), main_win.console_dock.raise_(), main_win.console_panel.run_health_audit()))
    _add("Relink Missing Media Folder...", "System", "relink repair missing image audio media path folder", "folder_plus", lambda: (main_win.console_dock.show(), main_win.console_dock.raise_(), main_win.console_panel.prompt_relink_media()))
    def _repair_refs() -> None:
        main_win.console_dock.show()
        main_win.console_dock.raise_()
        main_win.console_panel.run_repair_refs()
    _add("Repair Dangling Layer / Bone References", "System", "repair clean dangling follow path mesh curver bound bone reference health", "bandage", _repair_refs)
    _add("Copy Vector Style", "Style", "copy style fill stroke", "copy", lambda: state.copy_selected_style(), "Ctrl+Alt+C")
    _add("Paste Vector Style", "Style", "paste style fill stroke", "paste", lambda: state.paste_style_to_selected(), "Ctrl+Alt+V")
    _add("Auto Flexi-Bind Layer", "Rigging", "auto flexi bind bone", "bind", lambda: state.auto_bind_selected_layer())
    _add("Reset Selected Bone", "Rigging", "reset bone pose rest", "reset", lambda: state.reset_selected_bone())
    _add("Reset Selected Layer Transform", "Rig/Layer", "reset layer transform position scale rotation opacity z zero", "reset", lambda: state.reset_selected_layer_transform())
    _add("Reset All Rigging", "Rigging", "reset all bones rig pose", "reset", lambda: state.reset_all_rigging())

    def _spawn_rig(factory) -> None:
        cx = float(state.doc.width) * 0.5
        cy = float(state.doc.height) * 0.58
        rig = factory(x=cx, y=cy)
        state.begin_undo_transaction(f"Add {rig.name}")
        state._insert_layer_at_active(rig, allow_into_container=False)
        state.select_layer(rig.id)
        state.commit_undo_transaction()
        state.document_changed.emit()
        state.scene_dirty.emit()

    from src.core.presets.cambodian_farmer_rig import create_cambodian_farmer_rig
    from src.core.presets.creature_rigs import build_rig_bird, build_rig_cat, build_rig_dog
    from src.core.presets.quadruped_fox_rig import build_rig_red_fox

    _add("Add Character: Cambodian Farmer Rig", "Preset", "cambodian farmer character khmer rig krama hat", "bone", lambda: _spawn_rig(create_cambodian_farmer_rig))
    _add("Add Character: Red Fox Quadruped Rig", "Preset", "red fox animal quadruped rig tail", "paw", lambda: _spawn_rig(build_rig_red_fox))
    _add("Add Character: Bird Rig", "Preset", "bird animal wing rig fly", "bone", lambda: _spawn_rig(build_rig_bird))
    _add("Add Character: Dog Rig", "Preset", "dog animal quadruped rig", "paw", lambda: _spawn_rig(build_rig_dog))
    _add("Add Character: Cat Rig", "Preset", "cat animal quadruped rig", "paw", lambda: _spawn_rig(build_rig_cat))

    dock_specs = [
        ("Tools Panel", "tool_dock", "sliders"),
        ("Layers Panel", "layer_dock", "layers"),
        ("Properties Panel", "prop_dock", "kf_details"),
        ("Library Panel (Characters & Assets)", "library_dock", "box"),
        ("Actions Panel", "actions_dock", "play_outline"),
        ("SRT / CC & Voice Studio", "srt_dock", "mic"),
        ("Brushes Panel (Natural Media)", "brushes_dock", "fx_sparkles"),
        ("Swatches Panel", "swatches_dock", "color_tag"),
        ("Pathfinder Panel", "pathfinder_dock", "shapes_stack"),
        ("Gradient Panel", "gradient_dock", "rgb_filter"),
        ("Style Panel", "style_dock", "sliders"),
        ("Bone Bind & Quadruped Tools", "bone_bind_dock", "bone"),
        ("Design & Presets Panel", "design_presets_dock", "star"),
        ("Timeline Panel", "time_dock", "graphs"),
        ("Video Editor (CapCut)", "video_dock", "clip_trim"),
        ("Console & Process", "console_dock", "terminal"),
    ]
    for title, attr, ic in dock_specs:
        dock = getattr(main_win, attr, None)
        if dock is not None:
            def _open_dock(d=dock) -> None:
                main_win.show_stage_editor()
                d.show()
                d.raise_()
            _add(title, "Panel", f"panel dock open show {title.lower()}", ic, _open_dock)

    for tool in ToolType:
        disp = get_tool_display_name(tool)
        cmds.append(
            PaletteCommand(
                label=disp,
                category="Tool",
                keywords=f"tool {disp.lower()} {tool.value.replace('_', ' ')}",
                icon=make_modern_tool_icon(tool),
                callback=lambda t=tool: state.set_tool(t),
                shortcut=_TOOL_SHORTCUTS.get(tool, ""),
            )
        )

    # 4. Jump to any Layer in active Document (with nesting breadcrumb)
    from src.ui.icons import make_layer_type_icon

    def _walk_layers(layers, prefix: str = "") -> None:
        for lyr in layers:
            crumb = f"{prefix} / {lyr.name}" if prefix else lyr.name
            ltype = lyr.layer_type.value
            cmds.append(
                PaletteCommand(
                    label=crumb,
                    category="Layer",
                    keywords=f"layer select jump {ltype} {crumb.lower()}",
                    icon=make_layer_type_icon(ltype),
                    callback=lambda lid=lyr.id: (main_win.show_stage_editor(), state.select_layer(lid)),
                )
            )
            ch = getattr(lyr, "children", None)
            if ch:
                _walk_layers(ch, crumb)

    _walk_layers(state.doc.layers)

    # 5. Jump to Timeline Markers & Subtitle Cues (like Premiere / DaVinci Resolve)
    markers = getattr(state.doc, "markers", {}) or {}
    if markers:
        sorted_m = sorted((int(f), str(lbl)) for f, lbl in markers.items())

        def _jump_marker(direction: int) -> None:
            cur = int(state.current_frame)
            if direction > 0:
                nxt = [f for f, _ in sorted_m if f > cur]
                target = nxt[0] if nxt else sorted_m[0][0]
            else:
                prv = [f for f, _ in sorted_m if f < cur]
                target = prv[-1] if prv else sorted_m[-1][0]
            main_win.show_stage_editor()
            state.set_frame(target)

        _add("Jump to Next Timeline Marker", "Marker", "next marker jump frame bookmark", "arrow_down", lambda: _jump_marker(1))
        _add("Jump to Previous Timeline Marker", "Marker", "prev previous marker jump frame bookmark", "arrow_up", lambda: _jump_marker(-1))
        for mf, mlbl in sorted_m:
            _add(
                f"F{mf}: {mlbl}",
                "Marker",
                f"marker frame {mf} {mlbl.lower()} jump bookmark",
                "motion_diamond",
                lambda target=mf: (main_win.show_stage_editor(), state.set_frame(target)),
            )

    for idx, cue in enumerate(getattr(state.doc, "subtitles", ()) or ()):
        if len(cue) < 3:
            continue
        sf, _ef, txt = int(cue[0]), int(cue[1]), str(cue[2]).strip()
        if not txt:
            continue
        snippet = txt if len(txt) <= 42 else txt[:40] + "…"
        _add(
            f"F{sf}: {snippet}",
            "Subtitle",
            f"subtitle cc dialogue cue frame {sf} {txt.lower()}",
            "mic",
            lambda target=sf: (main_win.show_stage_editor(), state.set_frame(target)),
        )

    return cmds


class CommandPaletteDialog(QDialog):
    """Sharp, fast keyboard-driven Studio Command Palette (Ctrl+K) with Recent history."""

    def __init__(self, main_win, parent: QWidget | None = None) -> None:
        super().__init__(parent or main_win)
        self._commands = build_studio_commands(main_win)
        self._visible_cmds: list[PaletteCommand] = []
        self._recent = _load_recent()
        self.setWindowTitle("Command Palette")
        self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.resize(520, 390)

        light = is_light_mode()
        bg = "#F8FAFC" if light else "#14171D"
        panel = "#FFFFFF" if light else "#1C2029"
        bdr = "#2563EB" if light else "#38BDF8"
        row_bdr = "#E2E8F0" if light else "#252B37"
        fg = "#0F172A" if light else "#E2E8F0"
        muted = "#64748B" if light else "#94A3B8"

        self.setStyleSheet(
            f"QDialog {{ background-color: {bg}; border: 1px solid {bdr}; }}"
            f"QFrame#PalHeader {{ background-color: {panel}; border-bottom: 1px solid {row_bdr}; }}"
            f"QLineEdit {{ background-color: transparent; color: {fg}; border: none; padding: 10px 10px; font-size: 13px; border-radius: 0px; }}"
            f"QListWidget {{ background-color: {bg}; color: {fg}; border: none; outline: none; font-size: 12px; }}"
            f"QListWidget::item {{ padding: 6px 12px; border-bottom: 1px solid {row_bdr}; }}"
            f"QListWidget::item:selected {{ background-color: #2563EB; color: #FFFFFF; }}"
            f"QLabel#PalHint {{ color: {muted}; font-size: 10px; padding: 5px 12px; border-top: 1px solid {row_bdr}; background: {panel}; }}"
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        hdr = QFrame()
        hdr.setObjectName("PalHeader")
        top = QHBoxLayout(hdr)
        top.setContentsMargins(12, 0, 8, 0)
        top.setSpacing(4)
        ico_lbl = QLabel()
        ico_lbl.setPixmap(make_studio_icon("search", color=bdr, size=16).pixmap(16, 16))
        ico_lbl.setStyleSheet("background: transparent; border: none;")
        top.addWidget(ico_lbl)
        self._input = QLineEdit()
        self._input.setPlaceholderText("Search tools, panels, actions... (Ctrl+K)")
        self._input.textChanged.connect(self._refilter)
        self._input.returnPressed.connect(self._run_selected)
        top.addWidget(self._input, 1)
        root.addWidget(hdr)

        self._list = QListWidget()
        self._list.setIconSize(QSize(18, 18))
        self._list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self._list.itemActivated.connect(lambda _it: self._run_selected())
        self._list.itemClicked.connect(lambda _it: self._run_selected())
        root.addWidget(self._list, 1)

        hint = QLabel("Up/Down: Navigate  |  Enter: Run  |  Esc: Close")
        hint.setObjectName("PalHint")
        root.addWidget(hint)

        self._input.installEventFilter(self)
        self._refilter("")
        self._input.setFocus()

        if main_win is not None:
            geo = main_win.geometry()
            self.move(geo.center().x() - self.width() // 2, geo.top() + 90)

    def eventFilter(self, obj, event) -> bool:
        if obj is self._input and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key == Qt.Key.Key_Down and self._list.count() > 0:
                self._list.setCurrentRow(min(self._list.count() - 1, self._list.currentRow() + 1))
                return True
            if key == Qt.Key.Key_Up and self._list.count() > 0:
                self._list.setCurrentRow(max(0, self._list.currentRow() - 1))
                return True
            if key == Qt.Key.Key_Escape:
                self.reject()
                return True
        return super().eventFilter(obj, event)

    def _refilter(self, query: str) -> None:
        q = query.strip().lower()
        tokens = [t for t in q.split() if t]
        rec_rank = {lbl: idx for idx, lbl in enumerate(self._recent)}
        scored: list[tuple[int, int, str, str, PaletteCommand]] = []
        for cmd in self._commands:
            hay = f"{cmd.label} {cmd.category} {cmd.keywords} {cmd.shortcut}".lower()
            if all(t in hay for t in tokens):
                lbl_l = cmd.label.lower()
                if not q:
                    r_group = 0 if cmd.label in rec_rank else 1
                    r_sub = rec_rank.get(cmd.label, 99)
                else:
                    r_group = 0 if lbl_l.startswith(q) else (1 if q in lbl_l else 2)
                    r_sub = rec_rank.get(cmd.label, 99)
                scored.append((r_group, r_sub, cmd.category, lbl_l, cmd))
        scored.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
        self._visible_cmds = [item[4] for item in scored[:60]]
        self._list.clear()
        for cmd in self._visible_cmds:
            sc_part = f"  [{cmd.shortcut}]" if cmd.shortcut else ""
            rec_tag = "Recent · " if (not q and cmd.label in rec_rank) else ""
            it = QListWidgetItem(cmd.icon, f"{cmd.label}  —  {rec_tag}{cmd.category}{sc_part}")
            self._list.addItem(it)
        if self._list.count() > 0:
            self._list.setCurrentRow(0)

    def _run_selected(self) -> None:
        row = self._list.currentRow()
        if 0 <= row < len(self._visible_cmds):
            cmd = self._visible_cmds[row]
            _save_recent(cmd.label)
            self.accept()
            cmd.callback()
