"""Pure-Python 2D desktop pet physics: gravity, throw inertia, friction, and screen boundaries."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class ScreenBounds:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return max(0, self.right - self.left)

    @property
    def height(self) -> int:
        return max(0, self.bottom - self.top)


@dataclass
class StepResult:
    x: float
    y: float
    vx: float
    vy: float
    landed: bool = False
    impact_speed: float = 0.0
    hit_wall: bool = False
    new_direction: int = 0


class DragVelocityTracker:
    """Computes throw velocity from recent mouse-drag samples with speed clamping."""

    def __init__(self, window_seconds: float = 0.14) -> None:
        self.window_seconds = window_seconds
        self._samples: deque[tuple[float, float, float]] = deque()

    def reset(self, x: float, y: float, t: float) -> None:
        self._samples.clear()
        self._samples.append((t, x, y))

    def record(self, x: float, y: float, t: float) -> None:
        self._samples.append((t, x, y))
        cutoff = t - self.window_seconds
        while len(self._samples) > 2 and self._samples[0][0] < cutoff:
            self._samples.popleft()

    def release_velocity(self, now: float, max_speed: float = 1300.0) -> tuple[float, float]:
        if len(self._samples) < 2:
            return (0.0, 0.0)
        latest_t, latest_x, latest_y = self._samples[-1]
        if (now - latest_t) > 0.10:
            return (0.0, 0.0)
        oldest_t, oldest_x, oldest_y = self._samples[0]
        dt = latest_t - oldest_t
        if dt < 0.008:
            return (0.0, 0.0)
        vx = (latest_x - oldest_x) / dt
        vy = (latest_y - oldest_y) / dt
        speed = math.hypot(vx, vy)
        if speed > max_speed and speed > 0.0:
            ratio = max_speed / speed
            vx *= ratio
            vy *= ratio
        return (vx, vy)


class PhysicsEngine:
    """Gravity, throwing inertia, wall bounce, and floor walking along taskbar work area."""

    def __init__(
        self,
        width: int = 200,
        height: int = 200,
        gravity: float = 1800.0,
        walk_speed: float = 56.0,
        max_throw_speed: float = 1300.0,
        friction: float = 0.92,
    ) -> None:
        self.width = int(width)
        self.height = int(height)
        self.gravity = float(gravity)
        self.walk_speed = float(walk_speed)
        self.max_throw_speed = float(max_throw_speed)
        self.friction = float(friction)
        self.x: float = 0.0
        self.y: float = 0.0
        self.vx: float = 0.0
        self.vy: float = 0.0

    def set_size(self, width: int, height: int) -> None:
        self.width = int(width)
        self.height = int(height)

    def floor_y(self, bounds: ScreenBounds) -> float:
        return float(max(bounds.top, bounds.bottom - self.height))

    def is_above_floor(self, bounds: ScreenBounds, epsilon: float = 2.0) -> bool:
        return self.y < self.floor_y(bounds) - epsilon

    def clamp_into_bounds(self, bounds: ScreenBounds) -> tuple[float, float]:
        max_x = max(float(bounds.left), float(bounds.right - self.width))
        max_y = max(float(bounds.top), float(bounds.bottom - self.height))
        self.x = max(float(bounds.left), min(max_x, self.x))
        self.y = max(float(bounds.top), min(max_y, self.y))
        return (self.x, self.y)

    def step_fall(self, dt: float, bounds: ScreenBounds) -> StepResult:
        dt = max(0.0, min(float(dt), 0.05))
        self.vy += self.gravity * dt
        self.vx *= self.friction ** (dt * 60.0)
        self.x += self.vx * dt
        self.y += self.vy * dt

        hit_wall = False
        max_x = max(float(bounds.left), float(bounds.right - self.width))
        if self.x < bounds.left:
            self.x = float(bounds.left)
            self.vx = abs(self.vx) * 0.45
            hit_wall = True
        elif self.x > max_x:
            self.x = max_x
            self.vx = -abs(self.vx) * 0.45
            hit_wall = True

        if self.y < bounds.top:
            self.y = float(bounds.top)
            self.vy = abs(self.vy) * 0.25

        landed = False
        impact_speed = 0.0
        fy = self.floor_y(bounds)
        if self.y >= fy:
            impact_speed = abs(self.vy)
            self.y = fy
            self.vx = 0.0
            self.vy = 0.0
            landed = True

        return StepResult(
            x=self.x,
            y=self.y,
            vx=self.vx,
            vy=self.vy,
            landed=landed,
            impact_speed=impact_speed,
            hit_wall=hit_wall,
        )

    def step_walk(self, dt: float, direction: int, bounds: ScreenBounds) -> StepResult:
        dt = max(0.0, min(float(dt), 0.05))
        dir_sign = 1 if direction >= 0 else -1
        self.x += dir_sign * self.walk_speed * dt
        self.y = self.floor_y(bounds)
        self.vx = dir_sign * self.walk_speed
        self.vy = 0.0

        hit_wall = False
        new_direction = dir_sign
        max_x = max(float(bounds.left), float(bounds.right - self.width))
        if self.x <= bounds.left:
            self.x = float(bounds.left)
            hit_wall = True
            new_direction = 1
        elif self.x >= max_x:
            self.x = max_x
            hit_wall = True
            new_direction = -1

        return StepResult(
            x=self.x,
            y=self.y,
            vx=self.vx,
            vy=0.0,
            landed=False,
            hit_wall=hit_wall,
            new_direction=new_direction,
        )
