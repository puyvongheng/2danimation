"""Special tool handlers (Crop/Mask/Magic Wand, Puppet Warp, Light, and Wind Field) and ViewportWidget mixins."""

from __future__ import annotations

from src.ui.viewport.tools.special.image_cutout_tool import ImageCutoutTool, SpecialCutoutMixin
from src.ui.viewport.tools.special.puppet_warp_tool import PuppetWarpMixin, PuppetWarpTool
from src.ui.viewport.tools.special.stage_fx_tool import StageFxMixin, StageFxTool


class SpecialToolMixin(SpecialCutoutMixin, PuppetWarpMixin, StageFxMixin):
    """Combined Special tools mixin inherited by ViewportWidget."""


__all__ = [
    "ImageCutoutTool",
    "PuppetWarpTool",
    "SpecialToolMixin",
    "StageFxTool",
]
