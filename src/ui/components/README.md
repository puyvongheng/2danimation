# Reusable UI Components (`src/ui/components/`)

Shared PySide6 widgets and small dialogs used across panels and tools.
Always reuse these components instead of duplicating widget chrome across dialogs.

## Core Reusable Primitives
- `selectable_card.py`: `SelectableCardBase` — hoverable/selectable dark rounded card base (used by Motion Graphs, Canvas Ratio, and Layer Motion dialogs).
- `slider_row.py`: `LabeledSliderRow` & `SliderSpinRow` — synced `QSlider` + label / `MathSpinBox` rows.
- `spinner.py`: `MathSpinBox` & `MathDoubleSpinBox` — scrubbable & math-expression-capable numeric inputs.
- `color_swatch.py`: `ColorSwatchButton` & `DraggableColorButton` — color pickers with drag-to-canvas hex support.
- `transform_box.py`: `MohoTransformBox` — shared hot-pink & white transform bounding box (draw + hit-test).
- `dropdown.py`, `icon_button.py`, `flow_layout.py`, `collapsible.py`, `card.py`, `separator.py`, `toast.py`, `tooltip_helper.py`.

## Specialized Sub-Components
- `dope_sheet.py`: `DopeSheetWidget` & `KeyframeGraphWidget` (timeline dope sheet).
- `motion_graphs_dialog.py`: `MotionGraphsDialog` (CapCut-style 18-curve keyframe easing picker).
- `canvas_ratio_dialog.py`: `CanvasRatioDialog` (CapCut-style canvas aspect ratio & size picker).
- `layer_motion_dialog.py`: `LayerMotionDialog` (In / Out / Loop 1-click layer animation presets).
- `keyframe_dialog.py`: `KeyframeInspectorDialog` (Moho Pro Cycle / Hold / Bounce / Elastic settings).
- `style_dialogs.py`: `BrushSettingsDialog` & fill/stroke effect dialogs.
