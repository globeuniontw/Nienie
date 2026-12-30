"""Import the four transparent 3x3 character atlases for each outfit."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

if __package__:
    from .nienie3d.clips import SHEETS, STYLES
else:
    from nienie3d.clips import SHEETS, STYLES

ROOT = Path(__file__).resolve().parents[1]
HEIGHTS = {"sit": 207, "lounge": 207, "drag": 221, "sleep": 162, "fall": 218, "plushie": 207,
           "crazy": 212, "dance": 223, "stretch": 232}


def find_grid_bounds(alpha_img: Image.Image, rows: int = 3, cols: int = 3) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """Find horizontal column bands and vertical row bands using projection valleys."""
    a = np.array(alpha_img, dtype=np.float32) > 40.0
    h, w = a.shape

    def split_axis(proj: np.ndarray, n: int) -> list[tuple[int, int]]:
        length = len(proj)
        step = length / n
        cuts = [0]
        for i in range(1, n):
            center = int(round(i * step))
            win = max(6, int(round(step * 0.22)))
            lo = max(cuts[-1] + int(step * 0.45), center - win)
            hi = min(length - int(step * 0.45), center + win)
            if hi <= lo:
                cuts.append(center)
                continue
            segment = proj[lo:hi]
            # Pick the lowest-density pixel closest to expected grid boundary.
            min_val = segment.min()
            candidates = np.nonzero(segment <= min_val + max(1.0, segment.max() * 0.01))[0] + lo
            best = int(candidates[np.argmin(np.abs(candidates - center))])
            cuts.append(best)
        cuts.append(length)
        return [(cuts[i], cuts[i + 1]) for i in range(n)]

    col_proj = a.sum(axis=0)
    row_proj = a.sum(axis=1)
    return split_axis(col_proj, cols), split_axis(row_proj, rows)


def _isolate(tile: Image.Image) -> Image.Image:
    """Use the opaque core to exclude noise and any part of an adjacent pose."""
    alpha = tile.getchannel("A")
    mask = alpha.point(lambda a: 128 if a >= 96 else 0)
    cx, cy = tile.width // 2, tile.height // 2
    if not mask.getpixel((cx, cy)):
        raise ValueError("Missing center of sprite")
    ImageDraw.floodfill(mask, (cx, cy), 255)
    core = mask.point(lambda a: 255 if a == 255 else 0)
    if core.histogram()[255] < tile.width * tile.height * 0.16:
        raise ValueError("Sprite is incomplete")
    # Preserve the subpixel antialiased fringe. Interior pixels are fully opaque.
    matte = alpha.point(lambda a: max(0, min(255, round((a - 18) * 255 / 217))))
    tile.putalpha(ImageChops.darker(matte, core.filter(ImageFilter.MaxFilter(5))))
    return tile.crop(tile.getbbox())


def frame_sprite(source: Image.Image, state: str, canvas: int = 256) -> Image.Image:
    scale = canvas / 256
    ratio = min(HEIGHTS.get(state, 232) / source.height, 232 / source.width) * scale
    size = (round(source.width * ratio), round(source.height * ratio))
    actor = source.resize(size, Image.Resampling.LANCZOS)
    out = Image.new("RGBA", (canvas, canvas))
    bottom = 239 if state in ("drag", "fall") else 249
    out.alpha_composite(actor, ((canvas - size[0]) // 2, round(bottom * scale) - size[1]))
    return out


def _save_sizes(actor: Image.Image, state: str, root: Path, rel: Path) -> None:
    # Sample both sizes directly from the inked master, never enlarge a 256px sprite.
    for base, size in ((root, 256), (root / "hd", 448)):
        path = base / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        frame_sprite(actor, state, size).save(path)


def import_skin(sheets_dir: Path, output_root: Path, style: str) -> int:
    base = Path() if style == "pajama" else Path(style)
    count = 0
    for sheet_id, layout in enumerate(SHEETS, 1):
        with Image.open(sheets_dir / f"{style}_sheet_{sheet_id}.png") as raw:
            sheet = raw.convert("RGBA")
        _, rows = find_grid_bounds(sheet.getchannel("A"))
        for row, (top, bottom) in enumerate(rows):
            strip = sheet.crop((0, top, sheet.width, bottom))
            cols, _ = find_grid_bounds(strip.getchannel("A"), rows=1)
            for col, (left, right) in enumerate(cols):
                cell = 3 * row + col
                # The pajama singer opens her eyes in the first microphone pose.
                if style == "pajama" and sheet_id == 3 and cell in (3, 4):
                    cell = 7 - cell
                group, leaf = layout[cell].split("/")
                actor = _isolate(strip.crop((left, 0, right, strip.height)))
                dest = base / group / f"{leaf}.png"
                _save_sizes(actor, leaf if group == "special" else group, output_root, dest)
                count += 1
    # Both outfits share a dedicated 2x2 seiza sheet (one row per outfit).
    with Image.open(sheets_dir / "seiza.png") as raw:
        sheet = raw.convert("RGBA")
    cols, rows = find_grid_bounds(sheet.getchannel("A"), rows=2, cols=2)
    top, bottom = rows[STYLES.index(style)]
    for i, (left, right) in enumerate(cols, 1):
        actor = _isolate(sheet.crop((left, top, right, bottom)))
        _save_sizes(actor, "sit", output_root, base / "sit" / f"sit_{i:02d}.png")
    return count + 2


def import_all(sheets_dir: Path, sprites_root: Path, banner_out: Path | None = None) -> int:
    total = 0
    for style in STYLES:
        total += import_skin(sheets_dir, sprites_root, style)
    if banner_out is not None:
        try:
            from .preview_sprites import render_showcase_banner
        except ImportError:
            from preview_sprites import render_showcase_banner
        render_showcase_banner(sprites_root, banner_out)
    return total


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sheets", type=Path, default=ROOT / "assets" / "design_sheets")
    parser.add_argument("--output", type=Path, default=ROOT / "assets" / "sprites")
    parser.add_argument("--banner", type=Path, default=ROOT / "docs" / "nienie.png")
    args = parser.parse_args()
    total = import_all(args.sheets, args.output, args.banner)
    print(f"Imported {total} sprites into {args.output} and rendered {args.banner}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
