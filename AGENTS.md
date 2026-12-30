# AGENTS.md

## Architecture & Module Boundaries
- `src/core/` MUST remain pure Python + NumPy with **zero** `PySide6` imports so math, rigging, interpolation, and serialization are fast, headless-testable, and framework-agnostic.
  - `src/core/model/` — Core domain models (`Document`, `Layer`, `Bone`, `VectorPath`, `KeyframeTrack`)
  - `src/core/presets/` — Built-in rigs, characters, stories, and motion-design presets
  - `src/core/rigging/`, `src/core/math/`, `src/core/interpolation/` (`evaluator.py`, `timing.py`), `src/core/diagnostics.py`, `src/core/serialization/`, `src/core/audio/`, `src/core/brushes/`
- `src/engine/` handles Qt `QPainter` rendering (`src/engine/rendering/`), `QTimer` playback, audio processing, and FFmpeg subprocess export.
- `src/state/` owns the active `Document`, `QUndoStack`, selection state, and tool state.
- `src/ui/` contains PySide6 widgets that emit signals to `src/state/` and render via `src/engine/`:
  - `src/ui/panels/` — Dockable editor panels organized by UI feature (`layers/`, `properties/`, `style/`, `rigging/`, `timeline/`, `assets/`, `audio/`, `console/`)
  - `src/ui/viewport/` — Canvas `ViewportWidget`, geometry/snapping, overlays (`overlays/`), and UI-grouped OOP tool handlers + mixins (`tools/draw/`, `tools/fill/`, `tools/rigging/`, `tools/special/`, `tools/layer/`, `tools/camera/`, `tools/scene3d/`, `tools/workspace/`)
  - `src/ui/dialogs/` — Modal & tool dialogs (`CommandPaletteDialog` [`Ctrl+K`], `ExportDialog`, `ColorFxDialog`, `LayerSettingsDialog`, etc.)
  - `src/ui/tool_options/` — Context-sensitive `ToolOptionsBar` OOP builders (`bar.py`, `draw_builders.py`, `fill_builders.py`, `rig_builders.py`, `layer_camera_builders.py`)
  - `src/ui/components/` — Reusable OOP UI primitives (`AnchoredTextPrompt`, `DopeSheetWidget`, `LayerTreeWidget`, etc.)
  - `src/ui/` root — App shell (`MainWindow`, `ViewportWidget`, `StageContainer`, `ToolBar`, `ToolOptionsBar`, `HomeDashboard`, `icons.py`, `modern_icons.py`, `modern_tool_icons.py`, `theme.py`, `i18n.py`)

## Commands
- Run app: `python -m src.main`
- Run tests: `pytest`
- Headless UI test on CI/Windows: set `QT_QPA_PLATFORM=offscreen`
