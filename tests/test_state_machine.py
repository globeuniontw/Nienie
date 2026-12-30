"""Unit tests for PetStateMachine including crazy and plushie states."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import random
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from state_machine import PetState, PetStateMachine


class TestStateMachine(unittest.TestCase):
    def test_crazy_and_plushie_transitions(self) -> None:
        fsm = PetStateMachine(now=0.0, rng=random.Random(1))
        fsm.force_action(PetState.CRAZY, 1.0)
        self.assertEqual(fsm.state, PetState.CRAZY)
        self.assertEqual(fsm.state.animation_key, "crazy")
        fsm.force_action(PetState.PLUSHIE, 5.0)
        self.assertEqual(fsm.state, PetState.PLUSHIE)
        self.assertEqual(fsm.state.animation_key, "plushie")

    def test_dnd_locks_and_wakes(self) -> None:
        fsm = PetStateMachine(now=0.0, rng=random.Random(2))
        fsm.force_action(PetState.SLEEP, 1.0, lock_dnd=True)
        self.assertTrue(fsm.dnd_locked)
        fired = fsm.update(2.0, datetime(2026, 12, 30, 21, 20))
        self.assertFalse(fired)
        self.assertEqual(fsm.state, PetState.SLEEP)
        fsm.resume_free_activity(3.0)
        self.assertFalse(fsm.dnd_locked)
        self.assertEqual(fsm.state, PetState.IDLE)

    def test_stream_reminder_fires_once(self) -> None:
        fsm = PetStateMachine(stream_times=("21:20",), now=0.0, rng=random.Random(3))
        dt = datetime(2026, 12, 30, 21, 20)
        self.assertTrue(fsm.update(10.0, dt))
        self.assertEqual(fsm.state, PetState.SING)
        self.assertFalse(fsm.update(11.0, dt))


if __name__ == "__main__":
    unittest.main()
