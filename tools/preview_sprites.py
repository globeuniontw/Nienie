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
    w, h = 980, 420
    canvas = Image.new("RGBA", (w, h), (255, 244, 250, 255))
    draw = ImageDraw.Draw(canvas)

    # Soft dreamy pink-to-lavender-to-sky gradient
    for y in range(h):
        t = y / max(1, h - 1)
        r = int(255 * (1 - t) + 236 * t)
        g = int(241 * (1 - t) + 235 * t)
        b = int(248 * (1 - t) + 255 * t)
        draw.line((0, y, w, y), fill=(r, g, b, 255))

    # Decorative soft circles
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((60, 40, 400, 380), fill=(255, 198, 222, 90))
    gd.ellipse((580, 40, 920, 380), fill=(186, 226, 255, 95))
    glow = glow.filter(ImageFilter.GaussianBlur(28))
    canvas.alpha_composite(glow)

    draw = ImageDraw.Draw(canvas)
    title_font = _load_font(28)
    sub_font = _load_font(16)
    draw.text((w // 2, 28), "捏捏yoo · 桌面小猫双造型", fill=(94, 52, 114, 255), font=title_font, anchor="mm")

    entries = [
        ("pajama", sprites_root / "idle" / "idle_01.png", sprites_root / "special" / "plushie.png", "猪鼻睡衣小猫", 260, (214, 84, 128, 255)),
        ("jk", sprites_root / "jk" / "idle" / "idle_01.png", sprites_root / "jk" / "special" / "plushie.png", "水手服 JK 小猫", 720, (74, 134, 206, 255)),
    ]
    for _key, main_png, side_png, label, cx, col in entries:
        if main_png.is_file():
            im = Image.open(main_png).convert("RGBA").resize((240, 240), Image.Resampling.LANCZOS)
            canvas.alpha_composite(im, (cx - 170, 90))
        if side_png.is_file():
            im2 = Image.open(side_png).convert("RGBA").resize((190, 190), Image.Resampling.LANCZOS)
            canvas.alpha_composite(im2, (cx + 15, 136))
        draw.rounded_rectangle((cx - 95, 344, cx + 95, 384), radius=20, fill=(255, 255, 255, 220), outline=col, width=2)
        draw.text((cx, 364), label, fill=col, font=sub_font, anchor="mm")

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
