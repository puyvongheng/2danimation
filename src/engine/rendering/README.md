# Rendering Subsystems (`src/engine/rendering/`)

Focused, single-responsibility Qt `QPainter` layer renderers extracted from `src/engine/renderer.py`.

## Module Boundaries
- `lighting.py`: `LightLayer` spotlight/campfire/rim-light mask + colored glow + downsampled Gaussian edge blur + `_LIGHT_LAYER_CACHE`.
- `text_renderer.py`: `TextLayer` Khmer/Unicode rendering and motion presets (Typing, Bounce, Pop, Fade, Slide, Wave, Glitch).
- `audio_visualizer.py`: `AudioVisualizerLayer` FFT spectrum rendering (Circle, Bars, Mirror, Wave, Beat Stars, Child Layer instances).
- `particles.py`: `ParticleLayer` procedural & child-layer emission with scene rain-collider splash detection.

## Design Rules
- Modules in `src/engine/rendering/` MUST NOT import `src.engine.renderer` (avoid circular imports). When child layers need recursive rendering, accept a `render_child_fn` callback.
- Keep `src/core/` completely free of `PySide6` imports; all math, IK (`src/core/math/ik.py`), and bone pose solving (`src/core/rigging/solver.py`) live in `src/core/`.
