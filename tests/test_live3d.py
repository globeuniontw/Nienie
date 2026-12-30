"""Tests for Nienie 3D relief maps, OpenGL 3.3 Studio rendering, and updater/ui_lines/pomodoro."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from pomodoro import PomodoroTimer
from tools.nienie3d.engine import Studio
from tools.nienie3d.relief import build_relief_map
import ui_lines
import updater


class TestLive3DAndFeatures(unittest.TestCase):
    def test_relief_map_shape_and_range(self) -> None:
        p = ROOT / "assets" / "sprites" / "idle" / "idle_01.png"
        with Image.open(p) as im:
            hmap = build_relief_map(im, size=128)
        self.assertEqual(hmap.shape, (128, 128))
        self.assertEqual(hmap.dtype, np.float32)
        self.assertGreater(float(hmap.max()), 0.5)
        self.assertGreaterEqual(float(hmap.min()), 0.0)
        self.assertLessEqual(float(hmap.max()), 1.0)
        self.assertGreater(float(hmap[64, 64]), float(hmap[0, 0]))

    def test_studio_renders_both_skins(self) -> None:
        studio = Studio(size=128, ss=1, sprites_root=ROOT / "assets" / "sprites")
        try:
            for skin in ("pajama", "jk"):
                for act in ("calm", "butterfly", "plushie", "crazy"):
                    arr = studio.render(skin, act, 0.45, size=128, ss=1, look=(0.4, -0.2, 1.0), return_bytes=False)
                    self.assertEqual(arr.shape, (128, 128, 4))
                    self.assertGreater(int((arr[:, :, 3] > 20).sum()), 1200)
        finally:
            studio.close()

    def test_2d_3d_size_and_color_parity(self) -> None:
        studio = Studio(size=256, ss=2, sprites_root=ROOT / "assets" / "sprites")
        try:
            with Image.open(ROOT / "assets" / "sprites" / "idle" / "idle_01.png") as im2d:
                arr2d = np.array(im2d.convert("RGBA"))
            arr3d = studio.render("pajama", "calm", 0.0, size=256, ss=2, look=(0.0, 0.0, 1.0), return_bytes=False)

            bb2 = Image.fromarray(arr2d[:, :, 3] > 20).getbbox()
            bb3 = Image.fromarray(arr3d[:, :, 3] > 20).getbbox()
            self.assertIsNotNone(bb2)
            self.assertIsNotNone(bb3)
            h2 = bb2[3] - bb2[1]
            h3 = bb3[3] - bb3[1]
            self.assertLessEqual(abs(h3 - h2), 6, f"2D height={h2} vs 3D height={h3}")

            mask = (arr2d[:, :, 3] > 220) & (arr3d[:, :, 3] > 220)
            mean_rgb_2d = arr2d[mask, :3].astype(np.float32).mean(axis=0)
            mean_rgb_3d = arr3d[mask, :3].astype(np.float32).mean(axis=0)
            channel_shift = float(np.abs(mean_rgb_2d - mean_rgb_3d).max())
            self.assertLess(channel_shift, 4.0, f"Color shift too high: 2D={mean_rgb_2d} 3D={mean_rgb_3d}")

            from PIL import ImageFilter
            gy = np.abs(np.diff(arr2d[:, :, :3].astype(np.float32), axis=0, prepend=arr2d[:1, :, :3])).mean(axis=2)
            gx = np.abs(np.diff(arr2d[:, :, :3].astype(np.float32), axis=1, prepend=arr2d[:, :1, :3])).mean(axis=2)
            flat_raw = mask & (gx < 4.0) & (gy < 4.0)
            # Erode 4px away from outlines so slight 3D dome curvature isn't misread as color shift.
            flat = np.array(Image.fromarray((flat_raw.astype(np.uint8) * 255), "L").filter(ImageFilter.MinFilter(9))) > 0
            flat_diff = float(np.abs(arr2d[flat, :3].astype(np.float32) - arr3d[flat, :3].astype(np.float32)).mean())
            self.assertLess(flat_diff, 8.0, f"Flat-area RGB diff too high: {flat_diff:.2f}")
        finally:
            studio.close()

    def test_no_cheek_indentation_under_pitch(self) -> None:
        studio = Studio(size=256, ss=2, sprites_root=ROOT / "assets" / "sprites")
        try:
            with Image.open(ROOT / "assets" / "sprites" / "idle" / "idle_03.png") as im2d:
                arr2d = np.array(im2d.convert("RGBA"))
            arr3d = studio.render(
                "pajama", "calm", 2.60, size=256, ss=2, look=(0.0, 0.85, 1.0), seek=(0.0, 0.30), return_bytes=False
            )

            def jaw_y(arr: np.ndarray, x: int) -> int:
                col = arr[70:160, x, :]
                is_skin = (
                    (col[:, 3] > 200)
                    & (col[:, 0] > 215)
                    & (col[:, 1] > 175)
                    & (col[:, 2] > 160)
                    & (col[:, 0].astype(np.int16) > col[:, 2].astype(np.int16) + 12)
                )
                ys = np.nonzero(is_skin)[0]
                return int(ys[-1] + 70) if len(ys) else -1

            c2, l2, r2 = jaw_y(arr2d, 128), jaw_y(arr2d, 104), jaw_y(arr2d, 152)
            c3, l3, r3 = jaw_y(arr3d, 128), jaw_y(arr3d, 104), jaw_y(arr3d, 152)
            self.assertGreater(min(c2, l2, r2, c3, l3, r3), 70)
            drop2 = c2 - 0.5 * (l2 + r2)
            drop3 = c3 - 0.5 * (l3 + r3)
            self.assertLessEqual(
                drop3 - drop2,
                2.5,
                f"Cheek indentation detected: 2D drop={drop2:.1f} (l={l2},c={c2},r={r2}), 3D drop={drop3:.1f} (l={l3},c={c3},r={r3})",
            )
        finally:
            studio.close()

    def test_ui_lines_detector(self) -> None:
        strip = np.full((60, 40, 3), 245, dtype=np.uint8)
        strip[28:, :, :] = 205
        lines = ui_lines.detect_lines_from_rgb(strip, strip, y_origin=100.0, dpr=1.0)
        self.assertTrue(len(lines) >= 1)
        self.assertAlmostEqual(lines[0].y, 128.0, delta=2.0)

    def test_pomodoro_and_updater(self) -> None:
        pm = PomodoroTimer()
        pm.start_focus(1, now=0.0)
        self.assertTrue(pm.active)
        self.assertIsNone(pm.poll(30.0))
        self.assertEqual(pm.poll(61.0), "focus_done")
        self.assertFalse(pm.active)
        self.assertEqual(updater.normalize_repo("https://github.com/globeuniontw/Nienie.git"), "globeuniontw/Nienie")
        self.assertEqual(updater.parse_version("v1.2.3"), (1, 2, 3))


if __name__ == "__main__":
    unittest.main()
