"""OOP canvas overlay renderers for ViewportWidget."""

from src.ui.viewport.overlays.bone_overlay import BoneOverlay
from src.ui.viewport.overlays.gizmo_3d_overlay import Gizmo3DOverlay
from src.ui.viewport.overlays.guides_overlay import GuidesOverlay
from src.ui.viewport.overlays.motion_path_overlay import MotionPathOverlay
from src.ui.viewport.overlays.puppet_overlay import PuppetOverlay
from src.ui.viewport.overlays.vector_overlay import VectorOverlay

__all__ = [
    "BoneOverlay",
    "Gizmo3DOverlay",
    "GuidesOverlay",
    "MotionPathOverlay",
    "PuppetOverlay",
    "VectorOverlay",
]
