# 2D Cartoon Animation Studio

A Moho-inspired 2D skeletal, vector, and cutout cartoon animation studio built with **Python 3.11+**, **PySide6 (Qt 6)**, **NumPy**, and **FFmpeg**.

## Features
- **Vector & Cutout Drawing:** Pen/Bézier paths, Freehand brush, Rectangle, Ellipse, Fill/Stroke, and PNG/SVG import.
- **Layer Hierarchy:** Vector, Image, Bone, Group, and Switch (mouth/hand shape) layers.
- **2D Bone Rigging & IK:** Parent-child bone skeletons, FABRIK Inverse Kinematics, Layer Binding, and Point/Flexi-Binding.
- **Timeline & Animation:** Keyframe interpolation (Linear, Smooth, Step, Bézier), Onion Skinning, and 2D Camera pan/zoom.
- **Audio & Lip-Sync:** WAV audio waveform on timeline, playback sync, and amplitude-based auto lip-sync to Switch layers.
- **Export:** Offscreen rendering piped to FFmpeg for **MP4 (H.264)**, **WebM**, **GIF**, and **PNG Sequence**.

## Running the App
```bash
python -m src.main
```

## Running Tests
```bash
pytest
```

## Project Structure
- `src/core/` — Pure Python math, IK solver, data models, interpolation, rigging, and JSON/SVG serialization (zero Qt UI dependencies).
- `src/engine/` — QPainter renderer, playback controller, audio waveform/lip-sync, and FFmpeg video exporter.
- `src/state/` — Document state controller and `QUndoStack` commands.
- `src/ui/` — PySide6 dockable panels (`MainWindow`, `Viewport`, `Toolbar`, `LayerPanel`, `TimelinePanel`, `PropertiesPanel`, `ExportDialog`).
- `tests/` — `pytest` suite for core math, rigging, interpolation, serialization, and UI/export smoke tests.
