"""Minimal Pillow fallback chibi catgirl sprite generator for Nienie (捏捏yoo).

Only used when assets/sprites/idle/ is empty (e.g., fresh repo checkout before
importing the generated design sheets).
"""
from __future__ import annotations

import argparse
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUTLINE = (72, 46, 68, 255)


def _draw_catgirl(style: str, state: str, idx: int) -> Image.Image:
    im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    is_jk = style == "jk"
    bob = (idx % 2) * -4
    hair = (242, 238, 248, 255)
    streak = (122, 200, 242, 255) if is_jk else (232, 74, 106, 255)
    eye = (176, 86, 198, 255)
    outfit = (158, 208, 244, 255) if is_jk else (255, 224, 234, 255)

    # Tail
    d.pieslice((158, 152 + bob, 226, 222 + bob), 210, 40, fill=hair, outline=OUTLINE, width=4)
    # Twin-tails
    d.ellipse((30, 86 + bob, 86, 206 + bob), fill=hair, outline=OUTLINE, width=4)
    d.ellipse((170, 86 + bob, 226, 206 + bob), fill=hair, outline=OUTLINE, width=4)
    d.ellipse((44, 110 + bob, 72, 185 + bob), fill=streak)
    d.ellipse((184, 110 + bob, 212, 185 + bob), fill=streak)
    # Body & dress
    d.rounded_rectangle((84, 154 + bob, 172, 232 + bob), radius=24, fill=outfit, outline=OUTLINE, width=4)
    if is_jk:
        d.polygon([(86, 196 + bob), (170, 196 + bob), (182, 232 + bob), (74, 232 + bob)], fill=(44, 42, 58, 255), outline=OUTLINE)
    # Feet
    d.ellipse((92, 224 + bob, 122, 248 + bob), fill=(48, 42, 56, 255) if is_jk else (255, 210, 222, 255), outline=OUTLINE, width=3)
    d.ellipse((134, 224 + bob, 164, 248 + bob), fill=(48, 42, 56, 255) if is_jk else (255, 210, 222, 255), outline=OUTLINE, width=3)
    # Cat ears
    d.polygon([(78, 86 + bob), (88, 34 + bob), (120, 68 + bob)], fill=hair, outline=OUTLINE, width=4)
    d.polygon([(178, 86 + bob), (168, 34 + bob), (136, 68 + bob)], fill=hair, outline=OUTLINE, width=4)
    # Head
    d.ellipse((68, 52 + bob, 188, 168 + bob), fill=(255, 236, 228, 255), outline=OUTLINE, width=4)
    # Hair cap
    d.pieslice((64, 46 + bob, 192, 156 + bob), 180, 360, fill=hair, outline=OUTLINE, width=4)
    if not is_jk:
        # Pig sleep mask
        d.rounded_rectangle((84, 42 + bob, 172, 88 + bob), radius=20, fill=(255, 196, 214, 255), outline=OUTLINE, width=3)
        d.ellipse((114, 62 + bob, 142, 80 + bob), fill=(255, 164, 190, 255), outline=OUTLINE, width=2)
    # Eyes
    if state in ("sleep", "happy") or (state == "idle" and idx == 2):
        d.arc((90, 108 + bob, 118, 128 + bob), 190, 350, fill=OUTLINE, width=4)
        d.arc((138, 108 + bob, 166, 128 + bob), 190, 350, fill=OUTLINE, width=4)
    else:
        d.ellipse((90, 104 + bob, 118, 134 + bob), fill=eye, outline=OUTLINE, width=3)
        d.ellipse((138, 104 + bob, 166, 134 + bob), fill=eye, outline=OUTLINE, width=3)
        d.ellipse((96, 108 + bob, 106, 118 + bob), fill=(255, 255, 255, 255))
        d.ellipse((144, 108 + bob, 154, 118 + bob), fill=(255, 255, 255, 255))
    # Mouth
    d.arc((118, 134 + bob, 138, 148 + bob), 10, 170, fill=(196, 92, 116, 255), width=3)
    return im


def generate(output_root: Path) -> int:
    output_root = Path(output_root)
    counts = {"idle": 4, "walk": 4, "drag": 3, "fall": 2, "sit": 2, "sing": 4, "sleep": 2}
    specials = ("wave", "happy", "plushie")
    total = 0
    for style in ("pajama", "jk"):
        base = output_root if style == "pajama" else (output_root / style)
        for state, n in counts.items():
            d = base / state
            d.mkdir(parents=True, exist_ok=True)
            for i in range(1, n + 1):
                _draw_catgirl(style, state, i).save(d / f"{state}_{i:02d}.png")
                total += 1
        sd = base / "special"
        sd.mkdir(parents=True, exist_ok=True)
        for name in specials:
            _draw_catgirl(style, name, 1).save(sd / f"{name}.png")
            total += 1
    return total


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "assets" / "sprites")
    args = parser.parse_args()
    n = generate(args.output)
    print(f"Generated {n} fallback sprites in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
