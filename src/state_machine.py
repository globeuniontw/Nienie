"""Desktop pet finite state machine with autonomous behavior & stream reminder scheduling."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from enum import Enum
import random


class PetState(str, Enum):
    IDLE = "idle"
    WALK_LEFT = "walk_left"
    WALK_RIGHT = "walk_right"
    DRAGGED = "dragged"
    FALLING = "falling"
    SIT = "sit"
    SING = "sing"
    SLEEP = "sleep"
    CRAZY = "crazy"
    PLUSHIE = "plushie"

    @property
    def animation_key(self) -> str:
        if self in (PetState.WALK_LEFT, PetState.WALK_RIGHT):
            return "walk"
        if self == PetState.DRAGGED:
            return "drag"
        if self == PetState.FALLING:
            return "fall"
        if self == PetState.CRAZY:
            return "crazy"
        if self == PetState.PLUSHIE:
            return "plushie"
        return self.value


AUTONOMOUS_STATES = (
    PetState.IDLE,
    PetState.WALK_LEFT,
    PetState.WALK_RIGHT,
    PetState.SIT,
    PetState.SING,
    PetState.PLUSHIE,
)
AUTONOMOUS_WEIGHTS = (28, 22, 22, 14, 8, 6)


class PetStateMachine:
    def __init__(
        self,
        *,
        autonomous: bool = True,
        behavior_min: float = 4.0,
        behavior_max: float = 8.0,
        sleep_after: float = 900.0,
        reminder_enabled: bool = True,
        stream_times: Sequence[str] = ("21:20",),
        now: float = 0.0,
        rng: random.Random | None = None,
    ) -> None:
        self.autonomous = bool(autonomous)
        self.behavior_min = max(1.0, float(behavior_min))
        self.behavior_max = max(self.behavior_min, float(behavior_max))
        self.sleep_after = max(10.0, float(sleep_after))
        self.reminder_enabled = bool(reminder_enabled)
        self.stream_times = tuple(str(t).strip() for t in stream_times if str(t).strip())
        self.rng = rng or random.Random()

        self.state: PetState = PetState.IDLE
        self.facing_right: bool = True
        self.dnd_locked: bool = False
        self.last_interaction_at: float = float(now)
        self.next_decision_at: float = float(now) + self._sample_duration(PetState.IDLE)
        self._fired_reminders: set[tuple[str, str]] = set()
        self._last_greeting: str | None = None
        self._sing_quote_index: int = 0

    def _sample_duration(self, state: PetState) -> float:
        base = self.rng.uniform(self.behavior_min, self.behavior_max)
        if state == PetState.SING:
            return max(base, 10.0)
        if state == PetState.CRAZY:
            return 3.2
        if state == PetState.PLUSHIE:
            return max(base, 7.0)
        return base

    def set_state(
        self,
        new_state: PetState,
        now: float,
        hold_seconds: float | None = None,
    ) -> None:
        self.state = new_state
        if new_state == PetState.WALK_LEFT:
            self.facing_right = False
        elif new_state == PetState.WALK_RIGHT:
            self.facing_right = True
        duration = self._sample_duration(new_state) if hold_seconds is None else float(hold_seconds)
        self.next_decision_at = float(now) + duration

    def force_action(self, target: PetState, now: float, lock_dnd: bool = False) -> None:
        self.last_interaction_at = float(now)
        self.dnd_locked = bool(lock_dnd)
        if lock_dnd:
            self.set_state(target, now, hold_seconds=1e9)
        elif target == PetState.SING:
            self.set_state(PetState.SING, now, hold_seconds=21.5)
        elif target == PetState.SIT:
            self.set_state(PetState.SIT, now, hold_seconds=15.0)
        elif target == PetState.CRAZY:
            self.set_state(PetState.CRAZY, now, hold_seconds=3.4)
        elif target == PetState.PLUSHIE:
            self.set_state(PetState.PLUSHIE, now, hold_seconds=10.0)
        else:
            self.set_state(target, now)

    def resume_free_activity(self, now: float) -> None:
        self.dnd_locked = False
        self.last_interaction_at = float(now)
        self.set_state(PetState.IDLE, now)

    def on_drag_start(self, now: float) -> None:
        self.last_interaction_at = float(now)
        self.state = PetState.DRAGGED

    def on_drag_release(self, now: float, above_floor: bool) -> None:
        self.last_interaction_at = float(now)
        if above_floor:
            self.state = PetState.FALLING
        else:
            self.set_state(PetState.SLEEP if self.dnd_locked else PetState.IDLE, now)

    def on_landed(self, now: float, impact_speed: float = 0.0) -> None:
        if self.dnd_locked:
            self.set_state(PetState.SLEEP, now, hold_seconds=1e9)
            return
        if impact_speed > 500.0 or self.rng.random() < 0.35:
            self.set_state(PetState.SIT, now)
        else:
            self.set_state(PetState.IDLE, now)

    def on_wall_bounce(self, new_direction: int, now: float) -> None:
        if self.state in (PetState.WALK_LEFT, PetState.WALK_RIGHT):
            target = PetState.WALK_RIGHT if new_direction > 0 else PetState.WALK_LEFT
            self.state = target
            self.facing_right = new_direction > 0

    def on_user_click(
        self,
        now: float,
        greetings: Sequence[str],
        sing_lines: Sequence[str],
        dnd_message: str | None = None,
    ) -> str | None:
        self.last_interaction_at = float(now)
        if self.state == PetState.SING:
            pool = list(sing_lines) + list(greetings)
            if not pool:
                return None
            line = pool[self._sing_quote_index % len(pool)]
            self._sing_quote_index += 1
            return line

        if self.state == PetState.SLEEP:
            if self.dnd_locked:
                return dnd_message or "zzz…"
            self.set_state(PetState.IDLE, now)

        if not greetings:
            return None
        candidates = list(greetings)
        if len(candidates) > 1 and self._last_greeting in candidates:
            candidates.remove(self._last_greeting)
        choice = self.rng.choice(candidates)
        self._last_greeting = choice
        return choice

    def update(self, now: float, local_dt: datetime) -> bool:
        """Advance scheduler & stream alarm. Returns True when a stream reminder triggers."""
        now = float(now)
        if self.reminder_enabled and self.state not in (PetState.DRAGGED, PetState.FALLING):
            day_key = local_dt.strftime("%Y-%m-%d")
            time_key = local_dt.strftime("%H:%M")
            slot = (day_key, time_key)
            if time_key in self.stream_times and slot not in self._fired_reminders:
                self._fired_reminders.add(slot)
                if self.dnd_locked:
                    return False
                self.last_interaction_at = now
                self.set_state(PetState.SING, now, hold_seconds=22.0)
                return True

        if self.state in (PetState.DRAGGED, PetState.FALLING) or self.dnd_locked:
            return False

        if self.autonomous and self.state != PetState.SLEEP and (now - self.last_interaction_at) >= self.sleep_after:
            self.set_state(PetState.SLEEP, now, hold_seconds=1e9)
            return False

        if self.state == PetState.SLEEP:
            return False

        if now >= self.next_decision_at:
            chosen = (
                self.rng.choices(AUTONOMOUS_STATES, weights=AUTONOMOUS_WEIGHTS, k=1)[0]
                if self.autonomous
                else PetState.IDLE
            )
            self.set_state(chosen, now)

        return False
