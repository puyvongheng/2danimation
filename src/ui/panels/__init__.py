"""Dockable workspace panels organized cleanly by UI feature folder.

Subpackages:
- `layers/`: LayerPanel
- `properties/`: PropertiesPanel
- `style/`: MohoStylePanel, BrushesPanel, SwatchesPanel, PathfinderPanel, GradientPanel
- `rigging/`: ActionsPanel, BoneBindPanel
- `timeline/`: TimelinePanel, VideoTimelinePanel
- `assets/`: LibraryPanel, DesignPresetsPanel
- `audio/`: SRTPanel
- `console/`: ConsolePanel, log_event, log_action, set_process
"""
from __future__ import annotations

import importlib

_LAZY_EXPORTS: dict[str, tuple[str, str]] = {
    "DesignPresetsPanel": ("src.ui.panels.assets", "DesignPresetsPanel"),
    "LibraryPanel": ("src.ui.panels.assets", "LibraryPanel"),
    "SRTPanel": ("src.ui.panels.audio", "SRTPanel"),
    "ConsolePanel": ("src.ui.panels.console", "ConsolePanel"),
    "log_action": ("src.ui.panels.console", "log_action"),
    "log_event": ("src.ui.panels.console", "log_event"),
    "set_process": ("src.ui.panels.console", "set_process"),
    "LayerPanel": ("src.ui.panels.layers", "LayerPanel"),
    "PropertiesPanel": ("src.ui.panels.properties", "PropertiesPanel"),
    "ActionsPanel": ("src.ui.panels.rigging", "ActionsPanel"),
    "BoneBindPanel": ("src.ui.panels.rigging", "BoneBindPanel"),
    "BrushesPanel": ("src.ui.panels.style", "BrushesPanel"),
    "GradientPanel": ("src.ui.panels.style", "GradientPanel"),
    "MohoStylePanel": ("src.ui.panels.style", "MohoStylePanel"),
    "PathfinderPanel": ("src.ui.panels.style", "PathfinderPanel"),
    "SwatchesPanel": ("src.ui.panels.style", "SwatchesPanel"),
    "TimelinePanel": ("src.ui.panels.timeline", "TimelinePanel"),
    "VideoTimelinePanel": ("src.ui.panels.timeline", "VideoTimelinePanel"),
}


def __getattr__(name: str):
    if name in _LAZY_EXPORTS:
        mod_path, attr = _LAZY_EXPORTS[name]
        return getattr(importlib.import_module(mod_path), attr)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = list(_LAZY_EXPORTS.keys())
