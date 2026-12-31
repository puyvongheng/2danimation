# AI_CONTEXT.md — 2D Animation Studio

> Concise, token-efficient map for AI coding agents. Read this (plus `AGENTS.md`) before scanning `src/`.

## Architecture & Module Boundaries

```text
2danimation/
├── AI_CONTEXT.md            # This file — fast orientation & current status
├── AGENTS.md                # Hard rules (zero PySide6 in src/core/, commands)
├── run_app.py               # Entry wrapper for PyInstaller bundle
├── 2DAnimationStudio.spec   # PyInstaller onedir build config (includes scipy)
├── src/
│   ├── main.py              # Desktop app bootstrap
│   ├── core/                # Pure Python + NumPy/SciPy (ZERO PySide6 imports!)
│   │   ├── model/           # Document, Layer (Bone/Vector/Image/Mesh3D/Particle/Text/Light), KeyframeTrack
│   │   ├── interpolation/   # evaluator.py (transforms, motion path, keyframeable orient_angle_offset), timing.py
│   │   ├── rigging/         # solver.py (IK/FK/cos-sin cached bone poses), actions.py (quadruped & humanoid)
│   │   ├── presets/         # Built-in rigs, characters, stories, motion presets
│   │   ├── serialization/   # project_io.py (.anim save/load, _EXTRA_LAYER_FIELDS auto-roundtrip)
│   │   ├── audio/           # Audio & lip-sync helpers
│   │   ├── brushes/         # Procedural & ABR brush loading
│   │   └── math/            # Geometry/vector math
│   ├── engine/              # Qt QPainter rendering, playback timer, FFmpeg export
│   │   ├── playback.py      # Play/Pause/Stop, variable speed (0.25x–2x), loop
│   │   └── rendering/
│   │       ├── layer_dispatch.py   # Scene traversal, FX track eval, cache keys, masking
│   │       ├── layer_fx.py         # Unified offscreen compositing (Shadow, Glow, Rim, Outline, Blur, Art Style, Noise)
│   │       ├── artistic_fx.py      # Raster texture/grain fallback & catalog (13 styles + mono/color grain)
│   │       ├── artistic_fx_vector.py # Zoom-native vector Artistic Surface Styles (1x/2x/4x/8x buckets + LRU overlay cache; Banyan 442 shapes ~3–9ms)
│   │       ├── vector_layer.py     # Vector rendering & LRU cache
│   │       ├── vector_brushes.py   # Natural-media & bone-deformed brush strokes
│   │       └── mesh3d.py           # 3D mesh rendering
│   ├── state/studio_state/  # Active Document, QUndoStack, selection, tool state
│   └── ui/                  # PySide6 Studio UI (sharp 0px geometry, Dark/Light parity)
│       ├── main_window.py          # App shell, menus, docks, theme sync
│       ├── stage_container.py      # Viewport frame, playback transport (Stop + Speed)
│       ├── modern_icons.py         # Unified Studio icon registry
│       ├── icons.py / theme.py / i18n.py
│       ├── components/             # DopeSheetWidget, LayerTreeWidget, spinners, transform box
│       ├── tool_options/           # Context ToolOptionsBar OOP builders (frame-synced controls)
│       ├── viewport/               # Canvas widget, geometry, overlays (motion path, gizmo 3D, vector)
│       ├── panels/                 # layers/, properties/, style/, rigging/, timeline/, assets/, audio/, console/
│       └── dialogs/                # CommandPalette (Ctrl+K), BoneConstraints, ColorFX, Export, LayerSettings (`layer_settings/`)
├── assets/                  # Icons, brushes, audio, 3D renders, cinematic library
├── library/                 # User/built-in reusable rigs, props, scenery, templates
├── projects/                # User `.anim` projects (NEVER mutate automatically)
└── tests/                   # pytest suite (QT_QPA_PLATFORM=offscreen for UI tests)
```

## Key Conventions
- **Pure core**: Never import `PySide6` inside `src/core/`.
- **UI geometry**: Sharp `0px` rectangular studio aesthetic (only radio dots and slider thumbs are rounded).
- **Theme parity**: Always support Dark and Light mode; in tests call `apply_theme(..., persist=False)`.
- **Undo/Redo**: Wrap user mutations with `state.begin_undo_transaction(...)` / `commit_undo_transaction(...)`.
- **Save/Load**: New `Layer` fields belong in `_EXTRA_LAYER_FIELDS` in `src/core/serialization/project_io.py` so `.anim` serialization stays automatic and minimal.
- **Timer safety**: Always bind `QTimer.singleShot(..., self, ...)` and guard with `shiboken6.isValid(self)`.

## Commands
- Run app: `python -m src.main`
- Bytecode check: `python -m compileall -q src`
- Full tests: `$env:QT_QPA_PLATFORM="offscreen"; pytest -q --durations=5`
- Build Windows EXE: `python -m PyInstaller --clean --noconfirm 2DAnimationStudio.spec`

## Current State & Recent Additions
- **Keyframeable `orient_angle_offset`**: `Auto-Orient` head offset now uses `layer.tracks["orient_angle_offset"]` with Frame-0 auto-anchor and live toolbar sync on scrub (`tests/test_studio_integrity.py`).
- **Artistic Surface Styles (Zoom-Native Vector)**: Upgraded all 12 vector surface styles (`artistic_fx_vector.py`) to crisp zoom-bucketed vector tiles (`1x/2x/4x/8x`, razor-sharp at 6× zoom) with single-pass `fillPath` + byte-bounded overlay LRU cache (442-shape Banyan tree: **375–454 ms → 3.1–9.4 ms/frame!**), plus bilinear raster fallback (`artistic_fx.py`) for `pixelate`/grain.
- **Unified Styles & 100 Motion Studio (`TextStylesDialog`)**: Single 4-tab sharp-0px panel combining `Text Styles (18)`, `Live Pop-In (16)`, **`100 Motions (1–100)`** (`src/core/presets/motion_catalog_100.py` + `src/ui/components/motion_applier_100.py`: Entrances, Exits, Camera, Kinetic Text, Cartoon Physics, Particles/Energy, Weather/Nature, Glow/Glitch, Shapes/Loops, UI/Micro-Interactions with search & category filter), and `Out & Loop (16)` (incl. `Elastic Stretch / កៅស៊ូយឺត`, `Jelly`). Works on **ALL** layer types (`GroupLayer`, `BoneLayer`, `VectorLayer`, `ImageLayer`, `TextLayer`, `Mesh3DLayer`) + Camera & Particle/Vector FX spawners.
- **Loop 1–3 QA & Icon Sweep**: Fixed 5 broken `parents[3]/assets` paths (`SwatchesPanel`, `MohoStylePanel`, `LibraryPanel`), added studio icons across all remaining dialogs/panels & tabs (`0` zero-icon dialogs/panels left), added cached swatch sampling + Pin Active Color, and safe undo `try/finally` in `Video360TrackerDialog`.
- **Actions & Animation Preview Studio**: Upgraded `ActionsPanel` (`src/ui/panels/rigging/{actions_panel,action_row_delegate,action_preview_pane,action_preview_stage,action_preview_controls}.py` + pure-core `src/core/presets/demo_actions.py`) into a 3-pane Dark Studio DCC window with `Demo Anim` tab, 12 bilingual demo actions with far-right pose thumbnails & `#2563EB` active loop badge, perspective 3D floor grid stage, colored bone overlays, Onion Skin + motion arcs, HUD pills, draggable scrubber (`0..60`), and collapsible `Animation Parameters` (`Speed`, `Easing`, `Stiffness`, `Weight`, clickable `Pose Keyframes`).
- **Library — Live Animated Assets & Motion Inspector**: Upgraded `LibraryPanel` (`src/ui/panels/assets/{library_panel,live_asset_card,live_asset_canvas,asset_preview_modal}.py` + pure-core `src/core/presets/asset_motion_specs.py`) with `● LIVE` / `● ANIMATED` badges, global `Play All / Pause All`, `0.5x / 1x / 2x` speed selector, `Compact` & `Tags` toggles, category tabs (`All Assets`, `Trees (ដើមឈើ)`, `3D Scenes (ឈុត 3D)`, `Animated (មាន Animation)`), live Khmer/English/tag search, and dedicated `AssetPreviewModal` (5 backgrounds `Dark/3D Grid/Sky Day/Sunset/Night`, fine `0.2x–3.0x` speed slider, `Copy CSS Keyframes`).
- **PyInstaller EXE**: Fixed missing `scipy` runtime crash in `2DAnimationStudio.spec` and `.github/workflows/release.yml` (rebuild needed after latest FX edits to bundle newest features).

## Known Tech Debt (Oversized Files to Split Incrementally)
- `src/ui/components/dope_sheet.py` (~2,580 lines)
- `src/ui/viewport/widget.py` (~2,210 lines)
- `src/ui/icons.py` (~2,140 lines)
- `src/core/serialization/project_io.py` (~2,060 lines)
- `src/engine/rendering/layer_dispatch.py` (~2,010 lines)
- `src/ui/panels/layers/layer_panel.py` (~1,905 lines)
- `src/ui/main_window.py` (~1,850 lines)
- Zero-icon dialogs/panels backlog: **cleared** (all 6 upgraded in Loop 1, including `SwatchesPanel` real Moho PNG path fix).
