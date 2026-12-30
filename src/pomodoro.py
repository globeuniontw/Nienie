"""Pure-Python Pomodoro focus & break countdown timer."""
from __future__ import annotations

import math
import time


class PomodoroTimer:
    """Lightweight monotonic countdown supporting focus, break, and idle states."""

    def __init__(self) -> None:
        self.mode: str = "idle"  # "idle" | "focus" | "break"
        self.end_at: float = 0.0
        self.duration_seconds: float = 0.0

    @property
    def active(self) -> bool:
        return self.mode != "idle"

    def start_focus(self, minutes: int = 25, now: float | None = None) -> None:
        t = time.monotonic() if now is None else float(now)
        self.mode = "focus"
        self.duration_seconds = max(1.0, float(minutes) * 60.0)
        self.end_at = t + self.duration_seconds

    def start_break(self, minutes: int = 5, now: float | None = None) -> None:
        t = time.monotonic() if now is None else float(now)
        self.mode = "break"
        self.duration_seconds = max(1.0, float(minutes) * 60.0)
        self.end_at = t + self.duration_seconds

    def cancel(self) -> None:
        self.mode = "idle"
        self.end_at = 0.0
        self.duration_seconds = 0.0

    def remaining_seconds(self, now: float | None = None) -> float:
        if not self.active:
            return 0.0
        t = time.monotonic() if now is None else float(now)
        return max(0.0, self.end_at - t)

    def formatted_remaining(self, now: float | None = None) -> str:
        secs = int(math.ceil(self.remaining_seconds(now)))
        mins, rem = divmod(secs, 60)
        return f"{mins:02d}:{rem:02d}"

    def poll(self, now: float | None = None) -> str | None:
        if not self.active:
            return None
        if self.remaining_seconds(now) <= 0.0:
            finished = f"{self.mode}_done"
            self.cancel()
            return finished
        return None
