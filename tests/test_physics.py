"""Unit tests for PhysicsEngine and DragVelocityTracker."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from physics import DragVelocityTracker, PhysicsEngine, ScreenBounds


class TestPhysics(unittest.TestCase):
    def test_gravity_and_landing(self) -> None:
        eng = PhysicsEngine(width=200, height=200)
        bounds = ScreenBounds(0, 0, 1000, 800)
        eng.x, eng.y = 400.0, 100.0
        landed = False
        for _ in range(120):
            r = eng.step_fall(0.016, bounds)
            if r.landed:
                landed = True
                self.assertAlmostEqual(r.y, 600.0, places=2)
                break
        self.assertTrue(landed)

    def test_throw_clamp(self) -> None:
        tr = DragVelocityTracker()
        tr.reset(0, 0, 0.0)
        tr.record(500, 500, 0.05)
        vx, vy = tr.release_velocity(0.05, max_speed=1000.0)
        self.assertLessEqual((vx * vx + vy * vy) ** 0.5, 1000.5)


if __name__ == "__main__":
    unittest.main()
