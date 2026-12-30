"""Render showcase banner (docs/nienie.png) comparing both Nienie outfits."""
from __future__ import annotations

import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in (
        r"C:\Windows\Fonts\msjhbd.ttc",
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msjh.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ):
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def render_showcase_banner(sprites_root: Path, output_path: Path) -> Path:
    w, h = 1360, 506
    canvas = Image.new("RGBA", (w, h), "#FFF0F4")
    draw = ImageDraw.Draw(canvas)
    draw.polygon([(734, 0), (w, 0), (w, h), (626, h)], fill="#EAF4FF")
    title, label = _load_font(35), _load_font(21)
    draw.text((w // 2, 47), "捏捏yoo", fill="#472D50", font=title, anchor="mm")
    hd = sprites_root / "hd"
    root = hd if (hd / "idle/idle_01.png").is_file() else sprites_root
    for base, x, accent, ink, name, pose in (
        (root, 340, "#F8C9DA", "#9C375C", "豬鼻睡衣小貓", "special/plushie.png"),
        (root / "jk", 1020, "#C2DCF9", "#365F9B", "水手服小貓", "special/heart.png"),
    ):
        draw.text((x, 455), name, font=label, anchor="mm", fill=ink)
        for dx in (-1, 1):
            cx = x + dx * 112
            draw.line((cx - 24, 455, cx + 24, 455), fill=accent, width=3)
        for rel, center, size in (("idle/idle_01.png", x - 124, 365), (pose, x + 155, 262)):
            with Image.open(base / rel) as raw:
                actor = raw.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
            foot = 408
            shadow = Image.new("RGBA", canvas.size, accent + "00")
            ImageDraw.Draw(shadow).ellipse((center - 68, foot - 9, center + 68, foot + 9), fill=accent)
            canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(5)))
            canvas.alpha_composite(actor, (center - size // 2, foot - round(size * 249 / 256)))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(output_path, "PNG")
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sprites", type=Path, default=ROOT / "assets" / "sprites")
    parser.add_argument("--output", type=Path, default=ROOT / "docs" / "nienie.png")
    args = parser.parse_args()
    out = render_showcase_banner(args.sprites, args.output)
    print(f"Rendered showcase banner: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
