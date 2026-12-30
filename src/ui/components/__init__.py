"""
src/ui/components — Reusable PySide6 UI primitives.

Importable widgets:
  from src.ui.components.align_bar    import AlignBarWidget, make_align_icon
  from src.ui.components.collapsible  import CollapsibleSection
  from src.ui.components.color_swatch import ColorSwatchButton, DraggableColorButton
  from src.ui.components.color_widget import IllustratorColorWidget
  from src.ui.components.dope_sheet   import DopeSheetWidget, KeyframeGraphWidget, TimelineRow
  from src.ui.components.dropdown     import DropdownMenu, FlyoutItem, FlyoutMenu
  from src.ui.components.flow_layout  import FlowLayout
  from src.ui.components.icon_button  import IconButton, ToolButton
  from src.ui.components.layer_tree   import (
      LayerTreeWidget, make_layer_eye_icon, make_layer_lock_icon,
      make_layer_target_icon, render_layer_thumbnail, render_path_thumbnail,
  )
  from src.ui.components.separator    import HSeparator, VSeparator
  from src.ui.components.spinner      import LabeledDoubleSpinBox, LabeledSpinBox
  from src.ui.components.tags         import StatusTag, TagPill
"""
from src.ui.components.align_bar import AlignBarWidget, make_align_icon
from src.ui.components.anchored_prompt import AnchoredTextPrompt
from src.ui.components.bone import BoneBadge, BoneQuickActionsBar, BoneSummaryCard
from src.ui.components.camera_frame import CameraFrameOverlay
from src.ui.components.card import Card, ThumbnailCard
from src.ui.components.collapsible import CollapsibleSection
from src.ui.components.color_swatch import ColorSwatchButton, DraggableColorButton
from src.ui.components.color_widget import IllustratorColorWidget
from src.ui.components.dope_sheet import DopeSheetWidget, KeyframeGraphWidget, TimelineRow
from src.ui.components.dropdown import DropdownMenu, FlyoutItem, FlyoutMenu
from src.ui.components.flow_layout import FlowLayout
from src.ui.components.icon_button import IconButton, ToolButton
from src.ui.components.input import SearchInput, SliderSpinInput, TextInputRow
from src.ui.components.layer_tree import (
    LayerTreeWidget,
    make_layer_eye_icon,
    make_layer_lock_icon,
    make_layer_target_icon,
    render_layer_thumbnail,
    render_path_thumbnail,
)
from src.ui.components.separator import HSeparator, VSeparator
from src.ui.components.spinner import (
    LabeledDoubleSpinBox,
    LabeledSpinBox,
    MathDoubleSpinBox,
    MathSpinBox,
    eval_math_expression,
)
from src.ui.components.tags import StatusTag, TagPill
from src.ui.components.toast import ToastNotification
from src.ui.components.tooltip_helper import ToolTipHelper, install_tooltip_helper
from src.ui.components.transform_box import MohoTransformBox

from src.ui.components.selectable_card import SelectableCardBase
from src.ui.components.slider_row import LabeledSliderRow, SliderSpinRow

__all__ = [
    "SelectableCardBase",
    "LabeledSliderRow",
    "SliderSpinRow",
    "AlignBarWidget",
    "AnchoredTextPrompt",
    "make_align_icon",
    "BoneBadge",
    "BoneQuickActionsBar",
    "BoneSummaryCard",
    "Card",
    "ThumbnailCard",
    "CollapsibleSection",
    "ColorSwatchButton",
    "DraggableColorButton",
    "IllustratorColorWidget",
    "DopeSheetWidget",
    "KeyframeGraphWidget",
    "TimelineRow",
    "DropdownMenu",
    "FlyoutItem",
    "FlyoutMenu",
    "FlowLayout",
    "IconButton",
    "ToolButton",
    "SearchInput",
    "SliderSpinInput",
    "TextInputRow",
    "LayerTreeWidget",
    "make_layer_eye_icon",
    "make_layer_lock_icon",
    "make_layer_target_icon",
    "render_layer_thumbnail",
    "render_path_thumbnail",
    "HSeparator",
    "VSeparator",
    "LabeledSpinBox",
    "LabeledDoubleSpinBox",
    "MathSpinBox",
    "MathDoubleSpinBox",
    "eval_math_expression",
    "TagPill",
    "StatusTag",
    "ToastNotification",
    "ToolTipHelper",
    "install_tooltip_helper",
    "MohoTransformBox",
    "CameraFrameOverlay",
]
