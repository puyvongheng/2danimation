from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Vec2:
    """Immutable 2D vector for geometry, bone math, and canvas coordinates."""

    x: float = 0.0
    y: float = 0.0

    def __add__(self, other: Vec2) -> Vec2:
        return Vec2(self.x + other.x, self.y + other.y)

    def __sub__(self, other: Vec2) -> Vec2:
        return Vec2(self.x - other.x, self.y - other.y)

    def __mul__(self, scalar: float) -> Vec2:
        return Vec2(self.x * scalar, self.y * scalar)

    def __rmul__(self, scalar: float) -> Vec2:
        return Vec2(self.x * scalar, self.y * scalar)

    def __truediv__(self, scalar: float) -> Vec2:
        if scalar == 0:
            return Vec2(0.0, 0.0)
        return Vec2(self.x / scalar, self.y / scalar)

    def length(self) -> float:
        return math.hypot(self.x, self.y)

    def length_squared(self) -> float:
        return self.x * self.x + self.y * self.y

    def normalized(self) -> Vec2:
        mag = self.length()
        if mag < 1e-9:
            return Vec2(0.0, 0.0)
        return Vec2(self.x / mag, self.y / mag)

    def distance_to(self, other: Vec2) -> float:
        return math.hypot(self.x - other.x, self.y - other.y)

    def dot(self, other: Vec2) -> float:
        return self.x * other.x + self.y * other.y

    def angle_rad(self) -> float:
        return math.atan2(self.y, self.x)

    def angle_deg(self) -> float:
        return math.degrees(self.angle_rad())

    def rotated_rad(self, radians: float) -> Vec2:
        c = math.cos(radians)
        s = math.sin(radians)
        return Vec2(self.x * c - self.y * s, self.x * s + self.y * c)

    def rotated_deg(self, degrees: float) -> Vec2:
        return self.rotated_rad(math.radians(degrees))

    def lerp(self, other: Vec2, t: float) -> Vec2:
        return Vec2(self.x + (other.x - self.x) * t, self.y + (other.y - self.y) * t)

    def to_tuple(self) -> tuple[float, float]:
        return (self.x, self.y)

    @classmethod
    def from_angle_deg(cls, degrees: float, length: float = 1.0) -> Vec2:
        rad = math.radians(degrees)
        return cls(math.cos(rad) * length, math.sin(rad) * length)


def normalize_angle_deg(angle: float) -> float:
    """Wrap angle in degrees to [-180, 180)."""
    return ((angle + 180.0) % 360.0) - 180.0


def lerp_angle_deg(a: float, b: float, t: float) -> float:
    """Shortest-path angular interpolation in degrees."""
    diff = normalize_angle_deg(b - a)
    return a + diff * t
