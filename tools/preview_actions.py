"""Render an animated GIF preview of Nienie's classic 2D actions (docs/actions.gif)."""
from __future__ import annotations

import argparse
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]


def render_actions_gif(sprites_root: Path, output_path: Path) -> Path:
    sequence = [
        sprites_root / "idle" / "idle_01.png",
        sprites_root / "idle" / "idle_02.png",
        sprites_root / "special" / "wave.png",
        sprites_root / "special" / "happy.png",
        sprites_root / "walk" / "walk_01.png",
        sprites_root / "walk" / "walk_02.png",
        sprites_root / "walk" / "walk_03.png",
        sprites_root / "sing" / "sing_01.png",
        sprites_root / "sing" / "sing_02.png",
        sprites_root / "special" / "plushie.png",
        sprites_root / "jk" / "idle" / "idle_01.png",
        sprites_root / "jk" / "special" / "wave.png",
        sprites_root / "jk" / "sing" / "sing_01.png",
        sprites_root / "jk" / "special" / "plushie.png",
    ]
    frames: list[Image.Image] = []
    for path in sequence:
        if not path.is_file():
            continue
        bg = Image.new("RGBA", (280, 280), (255, 245, 250, 255))
        im = Image.open(path).convert("RGBA")
        bg.alpha_composite(im, (12, 12))
        frames.append(bg.convert("P", palette=Image.Palette.ADAPTIVE))
    if not frames:
        raise FileNotFoundError(f"No sprites found in {sprites_root}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        output_path,
        save_all=True,
        append_images=frames[1:],
        duration=260,
        loop=0,
        optimize=True,
    )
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
