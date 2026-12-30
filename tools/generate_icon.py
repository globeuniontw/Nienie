"""Generate multi-resolution Windows icon.ico from Nienie's idle sprite."""
from __future__ import annotations

import argparse
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ICON_SIZES = [(px, px) for px in (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)]


def generate_icon(source_png: Path, output_ico: Path) -> Path:
    source_png = Path(source_png)
    output_ico = Path(output_ico)
    if not source_png.is_file():
        raise FileNotFoundError(f"Source sprite not found: {source_png}")

    img = Image.open(source_png).convert("RGBA")
    alpha = img.getchannel("A")
    mask = alpha.point(lambda a: 255 if a > 8 else 0)
    bbox = mask.getbbox()
    if bbox:
        img = img.crop(bbox)

    w, h = img.size
    side = max(w, h)
    pad = max(2, int(round(side * 0.04)))
    canvas_side = side + pad * 2
    canvas = Image.new("RGBA", (canvas_side, canvas_side), (0, 0, 0, 0))
    canvas.alpha_composite(img, ((canvas_side - w) // 2, (canvas_side - h) // 2))

    base = canvas.resize((256, 256), Image.Resampling.LANCZOS)
    output_ico.parent.mkdir(parents=True, exist_ok=True)
    # Face close-up keeps the icon legible at 16-64px in Windows tray.
    small = base.crop((46, 10, 210, 174)).resize((128, 128), Image.Resampling.LANCZOS)
    sizes = [small.resize(size, Image.Resampling.LANCZOS) for size in ICON_SIZES if size[0] <= 64]
    base.save(output_ico, format="ICO", sizes=ICON_SIZES, append_images=sizes)
    return output_ico


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "assets" / "sprites" / "idle" / "idle_01.png")
    parser.add_argument("--output", type=Path, default=ROOT / "assets" / "icon.ico")
    args = parser.parse_args()
    out = generate_icon(args.source, args.output)
    print(f"Generated icon: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
