from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.core.model.types import InterpolationType


@dataclass
class Keyframe:
    frame: int
    value: Any
    interpolation: InterpolationType = InterpolationType.SMOOTH
    # Normalized Bezier control handles (x1, y1, x2, y2) in [0, 1] for BEZIER mode
    bezier_handles: tuple[float, float, float, float] = (0.42, 0.0, 0.58, 1.0)
    # Optional CapCut-style custom multi-point easing curve [(t, v), ...] with t in [0, 1]
    custom_curve: list[tuple[float, float]] = field(default_factory=list)
    # Moho-style Cycle, Hold, and Dynamic Bounce/Elastic parameters
    cycle_mode: str = "absolute"  # "absolute" or "relative"
    cycle_target: int = 0
    cycle_additive: bool = False
    hold_duration: int = 0
    bounce_count: int = 4
    bounce_scale: float = 0.50
    backwards: bool = False
    interval: int = 1
    stagger: bool = False


@dataclass
class KeyframeTrack:
    """Stores sorted keyframes for a single animatable property."""

    property_name: str
    default_value: Any
    keyframes: list[Keyframe] = field(default_factory=list)
    loop_mode: str = "none"  # "none", "cycle", "pingpong", "additive"
    interval: int = 1        # 1=every frame, 2=on 2s, 3=on 3s, etc.

    def set_keyframe(
        self,
        frame: int,
        value: Any,
        interpolation: InterpolationType = InterpolationType.SMOOTH,
    ) -> Keyframe:
        for kf in self.keyframes:
            if kf.frame == frame:
                kf.value = value
                kf.interpolation = interpolation
                return kf
        kf = Keyframe(frame=frame, value=value, interpolation=interpolation)
        self.keyframes.append(kf)
        self.keyframes.sort(key=lambda k: k.frame)
        return kf

    def remove_keyframe(self, frame: int) -> bool:
        before = len(self.keyframes)
        self.keyframes = [k for k in self.keyframes if k.frame != frame]
        return len(self.keyframes) < before

    def has_keyframe(self, frame: int) -> bool:
        return any(k.frame == frame for k in self.keyframes)

    def keyframe_frames(self) -> list[int]:
        return [k.frame for k in self.keyframes]
