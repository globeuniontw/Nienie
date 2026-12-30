"""Unit tests verifying all 捏捏yoo sprite, icon, audio, motion, and cascade assets."""
from __future__ import annotations

from pathlib import Path
import unittest
import wave
from zipfile import ZipFile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SPRITES = ROOT / "assets" / "sprites"
EXPECTED_COUNTS = {"idle": 4, "walk": 4, "drag": 3, "fall": 2, "sit": 2, "sing": 4, "sleep": 2}
EXPECTED_SPECIALS = ("wave", "happy", "plushie")


class TestAssets(unittest.TestCase):
    def test_both_skins_sprites_valid(self) -> None:
        for skin in ("pajama", "jk"):
            base = SPRITES if skin == "pajama" else (SPRITES / skin)
            for state, count in EXPECTED_COUNTS.items():
                for i in range(1, count + 1):
                    p = base / state / f"{state}_{i:02d}.png"
                    self.assertTrue(p.is_file(), f"Missing {p}")
                    with Image.open(p) as im:
                        self.assertEqual(im.size, (256, 256), f"Bad size {p}")
                        self.assertEqual(im.mode, "RGBA", f"Not RGBA {p}")
                        bbox = im.getchannel("A").point(lambda a: 255 if a > 20 else 0).getbbox()
                        self.assertIsNotNone(bbox, f"Empty alpha in {p}")
            for name in EXPECTED_SPECIALS:
                p = base / "special" / f"{name}.png"
                self.assertTrue(p.is_file(), f"Missing {p}")
                with Image.open(p) as im:
                    self.assertEqual(im.size, (256, 256))
                    self.assertEqual(im.mode, "RGBA")

    def test_icon_and_audio_and_cascade(self) -> None:
        ico = ROOT / "assets" / "icon.ico"
        self.assertTrue(ico.is_file() and ico.stat().st_size > 1024)
        wav = ROOT / "assets" / "audio" / "NienieLullaby.wav"
        self.assertTrue(wav.is_file())
        with wave.open(str(wav), "rb") as wf:
            self.assertEqual(wf.getnchannels(), 2)
            self.assertEqual(wf.getframerate(), 44100)
            self.assertGreater(wf.getnframes() / wf.getframerate(), 18.0)
        cascade = ROOT / "assets" / "haarcascade_frontalface.json.gz"
        self.assertTrue(cascade.is_file() and cascade.stat().st_size > 10000)

    def test_baked_motion_packs(self) -> None:
        for skin in ("pajama", "jk"):
            zp = ROOT / "assets" / "motion" / f"{skin}.zip"
            if zp.is_file():
                with ZipFile(zp, "r") as zf:
                    names = zf.namelist()
                    self.assertGreater(len(names), 400)
                    self.assertIn("crazy/000.webp", names)
                    self.assertIn("plushie/000.webp", names)
                    self.assertIn("butterfly/000.webp", names)

    def test_no_detached_neighbor_artifacts(self) -> None:
        import numpy as np
        offenders: list[str] = []
        for p in sorted(SPRITES.rglob("*.png")):
            with Image.open(p) as im:
                a = np.array(im.convert("RGBA"))[:, :, 3] > 20
            for axis in (1, 0):
                has = a.any(axis=axis)
                idx = np.nonzero(has)[0]
                if len(idx) == 0:
                    continue
                in_gap = False
                g0 = 0
                for i in range(idx[0], idx[-1] + 1):
                    if not has[i] and not in_gap:
                        in_gap = True
                        g0 = i
                    elif has[i] and in_gap:
                        in_gap = False
                        if i - g0 >= 2:
                            before = int(a[:g0].sum()) if axis == 1 else int(a[:, :g0].sum())
                            after = int(a[i:].sum()) if axis == 1 else int(a[:, i:].sum())
                            if min(before, after) < 500:
                                offenders.append(f"{p.relative_to(SPRITES).as_posix()} axis={axis} gap={g0}-{i} ({before}/{after})")
        self.assertEqual(offenders, [], f"Detached neighbor artifacts found: {offenders}")


if __name__ == "__main__":
    unittest.main()
