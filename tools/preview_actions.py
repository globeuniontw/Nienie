"""Render an animated GIF preview of Nienie's two outfits using the live animation engine (docs/actions.gif)."""
from __future__ import annotations

import argparse
from pathlib import Path
from PIL import Image, ImageDraw

if __package__:
    from .nienie3d.engine import Studio
    from .nienie3d.clips import CLIPS
else:
    from nienie3d.engine import Studio
    from nienie3d.clips import CLIPS

ROOT = Path(__file__).resolve().parents[1]


def render_actions_gif(sprites_root: Path, output_path: Path) -> Path:
    # Both actors use the same clock so the silhouette and expression changes are easy to compare.
    sequence = ("wave", "heart", "dance", "crazy", "sing", "plushie", "sleep")
    backdrop = Image.new("RGB", (544, 280), "#fff0f4")
    draw = ImageDraw.Draw(backdrop)
    draw.polygon([(303, 0), (544, 0), (544, 280), (241, 280)], fill="#eaf4ff")
    for x, color in ((140, "#efcfde"), (404, "#cfdef5")):
        draw.ellipse((x - 48, 250, x + 48, 265), fill=color)

    studio = Studio(size=256, ss=2, sprites_root=sprites_root)
    frames = []
    try:
        for action in sequence:
            duration = CLIPS[action][0]
            count = round(duration / 0.06)
            for i in range(count):
                frame = backdrop.copy()
                for skin, left in (("pajama", 12), ("jk", 276)):
                    pixels = studio.render(skin, action, duration * i / count, return_bytes=False)
                    actor = Image.fromarray(pixels)
                    frame.paste(actor, (left, 10), actor)
                frames.append(frame)
    finally:
        studio.close()

    # A shared palette avoids flickering colors on still areas of the face and background.
    samples = frames[::12]
    swatch = Image.new("RGB", (544, len(samples) * 280))
    for i, frame in enumerate(samples):
        swatch.paste(frame, (0, 280 * i))
    palette = swatch.quantize(colors=256)
    indexed = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    indexed[0].save(output_path, save_all=True, append_images=indexed[1:], duration=60,
                    loop=0, optimize=False, disposal=1)
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sprites", type=Path, default=ROOT / "assets" / "sprites")
    parser.add_argument("--output", type=Path, default=ROOT / "docs" / "actions.gif")
    args = parser.parse_args()
    out = render_actions_gif(args.sprites, args.output)
    print(f"Rendered actions gif: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
