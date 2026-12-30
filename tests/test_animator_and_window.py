"""Offscreen Qt smoke tests for animator, appearance schedule, particles, and PetWindow."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PyQt6.QtWidgets import QApplication

from animator import NoteParticleSystem, resolve_appearance
from config_store import ConfigStore
from pet_window import PetWindow
from tray_menu import build_pet_menu

_APP = QApplication.instance() or QApplication([])


class TestAnimatorAndWindow(unittest.TestCase):
    def test_auto_appearance_matches_stream_schedule(self) -> None:
        self.assertEqual(resolve_appearance("auto", datetime(2026, 12, 30, 22, 0)), "pajama")
        self.assertEqual(resolve_appearance("auto", datetime(2026, 12, 30, 3, 15)), "pajama")
        self.assertEqual(resolve_appearance("auto", datetime(2026, 12, 30, 14, 0)), "jk")
        self.assertEqual(resolve_appearance("auto", datetime(2026, 12, 30, 21, 19)), "jk")
        self.assertEqual(resolve_appearance("auto", datetime(2026, 12, 30, 21, 20)), "pajama")

    def test_particle_bursts(self) -> None:
        ps = NoteParticleSystem()
        ps.spawn_burst("crazy", skin="pajama", count=6)
        self.assertEqual(len(ps.particles), 6)
        ps.update(0.05, active=True)
        self.assertGreaterEqual(len(ps.particles), 6)

    def test_window_and_menu_offscreen(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = ConfigStore(user_path=Path(tmp) / "settings.json")
            cfg.data["motion_mode"] = "classic"
            win = PetWindow(cfg, headless=True)
            win.set_appearance("jk")
            self.assertEqual(win.animator.current_skin, "jk")
            win.action_crazy()
            win.feed_treat("fish")
            self.assertGreaterEqual(cfg.affection, 5)
            menu = build_pet_menu(win, cfg)
            texts = [a.text() for a in menu.actions() if a.text()]
            self.assertTrue(any("小猫发疯" in t for t in texts))
            self.assertTrue(any("抱抱大鲔鱼" in t for t in texts))
            win.close()


if __name__ == "__main__":
    unittest.main()
