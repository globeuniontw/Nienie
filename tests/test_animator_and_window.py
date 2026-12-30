"""Offscreen Qt smoke tests for animator, appearance schedule, particles, and PetWindow."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PyQt6.QtWidgets import QApplication

from animator import NoteParticleSystem, SpriteAnimator, resolve_appearance
import paths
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
            subitems = [item.text() for a in menu.actions() if a.menu() for item in a.menu().actions()]
            self.assertIn("伸腿坐坐", subitems)
            self.assertIn("乖乖跪坐", subitems)
            win.close()

    def test_2d_walk_zero_alpha_flicker(self) -> None:
        import numpy as np
        for skin in ("pajama", "jk"):
            anim = SpriteAnimator(paths.sprites_dir(), animation_fps={"walk": 6.5}, appearance_mode=skin)
            anim.set_state("walk")
            unique_hashes: set[bytes] = set()
            foot_crops: list[np.ndarray] = []
            for _ in range(60):
                img = anim.current_image("walk", facing_right=True, size=256, dpr=1.0)
                # Center head & torso pixels must remain 100% opaque on every tick (zero alpha crossfade dip)
                self.assertEqual(img.pixelColor(135, 110).alpha(), 255)
                self.assertEqual(img.pixelColor(145, 175).alpha(), 255)
                ptr = img.bits()
                ptr.setsize(img.sizeInBytes())
                arr = np.frombuffer(ptr, dtype=np.uint8).reshape((img.height(), img.width(), 4))
                foot = arr[190:249, :, :].copy()
                h = foot.tobytes()
                if h not in unique_hashes:
                    unique_hashes.add(h)
                    foot_crops.append(foot)
                anim.advance(0.016)
            self.assertGreaterEqual(len(unique_hashes), 3)
            diffs = [
                float(np.abs(foot_crops[i].astype(np.float32) - foot_crops[j].astype(np.float32)).mean())
                for i in range(len(foot_crops))
                for j in range(i + 1, len(foot_crops))
            ]
            self.assertGreater(max(diffs), 2.0)


if __name__ == "__main__":
    unittest.main()
