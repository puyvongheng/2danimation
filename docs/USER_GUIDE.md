# 2D Cartoon Animation Studio — System Prompt & User Guide

## 1. Architecture & Module Boundaries
- `src/core/`: Pure Python + NumPy (zero `PySide6` imports) — data models (`Document`, `Layer`, `Bone`, `VectorPath`), interpolation, rigging solver, and `.animproj` JSON serialization.
- `src/engine/`: `QPainter` stage renderer, `QTimer` playback controller, FFmpeg video/SVG sequence exporter, and TTS audio synthesis.
- `src/state/`: `StudioState` reactive store, `QUndoStack`, selection, keyframe/bone clipboard, and tool state.
- `src/ui/`: PySide6 docks (`ToolbarPanel`, `ViewportWidget`, `LayerPanel`, `PropertiesPanel`, `TimelinePanel`, `ActionsPanel`, `LibraryPanel`).

## 2. Quick Rigging Workflow (Khmer / English)
1. **Create Bone Layer:** Click `+ Bone` in **Layers** panel.
2. **Drag Layers into Bone Layer:** Drag Vector/Image layers onto the Bone Layer to parent them inside.
3. **Draw Bones (`A`):** At Frame 0, use **Add Bone (`A`)** to draw bones (or click for a Pin Bone).
4. **Reparent Bones (`P`):** Drag from Child bone to Parent bone (or empty space to unparent).
5. **Adjust Strength (`S`) & Offset Bone:** Resize magnetic radius with `S` (`0..1000`), or use **Offset Bone** at Frame 0.
6. **Bind & Test (`Z`):** Use `Bone > Bind Layer` / `Flexi-Bind`, then test IK with **Manipulate Bones (`Z`)**.

## 3. Essential Shortcuts
- **Tools:** `G` Select Points · `M` Transform Layer · `O` Set Origin · `B` Select Bone · `P` Reparent Bone · `S` Bone Strength · `T` Transform Bone · `Z` Manipulate Bones · `A` Add Bone · `W` Line Width · `H` Hand Pan · `4`/`6`/`7` Camera Track/Roll/Orbit
- **Timeline & Edit:** `Space` Play/Pause (or Close Vector Path when editing) · `D` Split/Open Vector Path · `Ctrl+Shift+C`/`V` Copy/Paste Keyframes · `Ctrl+C`/`V` Copy/Paste Bones · `Ctrl+F` Freeze Pose
