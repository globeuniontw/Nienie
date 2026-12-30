"""Import paired 4x3 chroma-green (#00FF00) pose sheets for pajama and jk skins.

Uses chroma-green keying + anti-aliased green de-spill + connected-component
filtering so white hair, white cat ears, white tail, and white outfits remain
100% opaque with zero green halo.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]

# 1-indexed cells in reading order: sheet 1 has 1..12, sheet 2 has 13..24.
LAYOUT = {
    "idle": [1, 2, 13, 14],
    "walk": [5, 6, 7, 15],
    "drag": [16, 8, 17],
    "fall": [18, 9],
    "sit": [10, 19],
    "sing": [11, 21, 22, 23],
    "sleep": [12, 20],
}
SPECIAL = {"wave": 3, "happy": 4, "plushie": 24}

# Row 2 walk poses (5, 6, 7) face left in both sheet 1s; mirror to face right.
MIRROR_CELLS = {
    "pajama": {5, 6, 7},
    "jk": {5, 6, 7},
}

# Target drawn heights compensate for seated/sleeping aspect ratios without warping.
HEIGHTS = {"sit": 212, "drag": 222, "sleep": 162, "fall": 222, "plushie": 222}

SKINS = {
    "pajama": ("pajama_sheet_1.png", "pajama_sheet_2.png"),
    "jk": ("jk_sheet_1.png", "jk_sheet_2.png"),
}


def chroma_key_green(im: Image.Image) -> Image.Image:
    """Remove solid chroma-key green background with smooth edge despill."""
    rgba = np.array(im.convert("RGBA"), dtype=np.float32)
    r, g, b, a_in = rgba[:, :, 0], rgba[:, :, 1], rgba[:, :, 2], rgba[:, :, 3]

    # If the source image already has meaningful transparency, preserve it.
    if (a_in < 200).mean() > 0.15:
        out = rgba.copy()
        return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")

    # Estimate background color from outer corners (median of 4 corner patches).
    h, w = r.shape
    p = max(4, min(16, h // 20, w // 20))
    corners = np.concatenate([
        rgba[:p, :p, :3].reshape(-1, 3),
        rgba[:p, -p:, :3].reshape(-1, 3),
        rgba[-p:, :p, :3].reshape(-1, 3),
        rgba[-p:, -p:, :3].reshape(-1, 3),
    ], axis=0)
    bg = np.median(corners, axis=0)
    is_green_bg = (bg[1] > bg[0] + 40.0) and (bg[1] > bg[2] + 40.0)

    if is_green_bg:
        # Green dominance relative to max(r, b) cleanly isolates chroma green while
        # keeping white/silver hair, cyan streaks, pink accents, and dark outlines solid.
        max_rb = np.maximum(r, b)
        green_excess = g - max_rb
        # Soft matte transition across anti-aliased fringe.
        low = 18.0
        high = 76.0
        key = np.clip((green_excess - low) / (high - low), 0.0, 1.0)
        # Also catch slightly darker/noisy pure-green pixels close to the bg color.
        dist = np.linalg.norm(rgba[:, :, :3] - bg[None, None, :], axis=2)
        bg_close = np.clip((95.0 - dist) / 45.0, 0.0, 1.0)
        alpha = np.clip(1.0 - np.maximum(key, bg_close), 0.0, 1.0)

        # Despill: clamp green channel on semi-transparent and edge-adjacent pixels.
        spill_mask = (green_excess > 6.0) & (alpha > 0.0)
        new_g = np.where(spill_mask, np.minimum(g, max_rb + 6.0 * (1.0 - np.clip(green_excess / 45.0, 0.0, 1.0))), g)
        # Slight darkening compensation on strong despill edge prevents bright gray halo.
        out = rgba.copy()
        out[:, :, 1] = new_g
        out[:, :, 3] = alpha * 255.0
        # Zero RGB on fully transparent pixels to keep resizing crisp.
        zero = out[:, :, 3] < 2.0
        out[zero, :3] = 0.0
        return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")

    # Fallback: edge flood-fill color distance key (for non-green sheets).
    dist = np.linalg.norm(rgba[:, :, :3] - bg[None, None, :], axis=2)
    mask = Image.fromarray(((dist < 38.0).astype(np.uint8) * 255), "L")
    for x in (0, w - 1):
        for y in (0, h - 1):
            if mask.getpixel((x, y)) == 255:
                ImageDraw.floodfill(mask, (x, y), 128)
    mask_arr = np.array(mask)
    alpha = np.where(mask_arr == 128, 0.0, 255.0)
    out = rgba.copy()
    out[:, :, 3] = alpha
    out[alpha < 2.0, :3] = 0.0
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def find_grid_bounds(alpha_img: Image.Image, rows: int = 3, cols: int = 4) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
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


def _keep_main_component(tile: Image.Image) -> Image.Image:
    """Keep the largest connected character component (plus nearby small islands like bubbles/ahoge)."""
    a = np.array(tile.getchannel("A"), dtype=np.uint8)
    binary = a >= 32
    h, w = binary.shape
    visited = np.zeros((h, w), dtype=bool)

    components: list[tuple[int, tuple[int, int, int, int], np.ndarray]] = []
    # Fast BFS using lists (tile is ~400x400, very fast).
    # Use PIL floodfill on downsampled labels or direct simple scan via scipy-free union-find / BFS.
    # For speed in pure numpy/PIL, do a 2x downsampled labeling pass if large.
    scale = 2 if max(h, w) > 520 else 1
    if scale > 1:
        small = np.array(tile.getchannel("A").resize((w // scale, h // scale), Image.Resampling.BILINEAR)) >= 28
    else:
        small = binary
    sh, sw = small.shape
    seen = np.zeros((sh, sw), dtype=np.uint8)
    lbl = 0
    best_lbl = 0
    best_area = 0
    lbl_boxes: dict[int, tuple[int, int, int, int, int]] = {}

    for sy in range(sh):
        for sx in range(sw):
            if small[sy, sx] and not seen[sy, sx]:
                lbl += 1
                stack = [(sy, sx)]
                seen[sy, sx] = 1
                area = 0
                y0 = y1 = sy
                x0 = x1 = sx
                while stack:
                    cy, cx = stack.pop()
                    area += 1
                    if cy < y0:
                        y0 = cy
                    elif cy > y1:
                        y1 = cy
                    if cx < x0:
                        x0 = cx
                    elif cx > x1:
                        x1 = cx
                    if cy > 0 and small[cy - 1, cx] and not seen[cy - 1, cx]:
                        seen[cy - 1, cx] = 1
                        stack.append((cy - 1, cx))
                    if cy + 1 < sh and small[cy + 1, cx] and not seen[cy + 1, cx]:
                        seen[cy + 1, cx] = 1
                        stack.append((cy + 1, cx))
                    if cx > 0 and small[cy, cx - 1] and not seen[cy, cx - 1]:
                        seen[cy, cx - 1] = 1
                        stack.append((cy, cx - 1))
                    if cx + 1 < sw and small[cy, cx + 1] and not seen[cy, cx + 1]:
                        seen[cy, cx + 1] = 1
                        stack.append((cy, cx + 1))
                # Score favors large components near the tile center.
                cx_norm = ((x0 + x1) * 0.5) / max(1, sw) - 0.5
                cy_norm = ((y0 + y1) * 0.5) / max(1, sh) - 0.5
                center_weight = max(0.35, 1.0 - (cx_norm * cx_norm + cy_norm * cy_norm) * 1.8)
                score = area * center_weight
                lbl_boxes[lbl] = (x0, y0, x1, y1, area)
                if score > best_area:
                    best_area = score
                    best_lbl = lbl

    if best_lbl == 0:
        raise ValueError("Empty sprite cell after chroma keying")

    # Actually reconstruct full-res mask from floodfill around best component's box center?
    # Simpler: label exact small mask for best component + nearby satellites (sleep bubble, ahoge, stray bow).
    bx0, by0, bx1, by1, barea = lbl_boxes[best_lbl]
    # Keep components whose box overlaps/is close to the main character box and aren't edge leaks.
    keep_small = np.zeros((sh, sw), dtype=np.uint8)
    # Re-run labeling? Store masks only for candidate labels by using ImageDraw.floodfill on a copy.
    work = Image.fromarray((small.astype(np.uint8) * 128), "L")
    px = np.array(work)
    ys, xs = np.nonzero(small)
    # Seed directly from pixels belonging to the main area inside the best bounding box.
    best_mask = None
    best_score = -1.0
    tried: list[tuple[int, int]] = []
    for fy in range(by0, by1 + 1, max(1, (by1 - by0) // 6)):
        for fx in range(bx0, bx1 + 1, max(1, (bx1 - bx0) // 6)):
            if px[fy, fx] == 128:
                tmp = work.copy()
                ImageDraw.floodfill(tmp, (fx, fy), 255)
                tm = np.array(tmp) == 255
                area = int(tm.sum())
                if area > best_score:
                    best_score = float(area)
                    best_mask = tm
                    if area >= barea * 0.9:
                        break
        if best_mask is not None and best_score >= barea * 0.9:
            break

    if best_mask is None:
        raise ValueError("Failed to isolate main character component")

    keep_small[best_mask] = 255
    keep_img = Image.fromarray(keep_small, "L")
    if scale > 1:
        keep_img = keep_img.resize((w, h), Image.Resampling.NEAREST)
    # Dilate slightly so anti-aliased edge pixels remain smooth.
    keep_img = keep_img.filter(ImageFilter.MaxFilter(5))

    out = tile.copy()
    alpha = out.getchannel("A")
    # Clean tiny alpha noise (< 18) while keeping smooth AA.
    alpha = alpha.point(lambda v: 0 if v < 18 else min(255, int(round(v * 1.04))))
    out.putalpha(ImageChops.darker(alpha, keep_img))
    bbox = out.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    if not bbox:
        raise ValueError("Sprite cropped to empty bbox")
    return out.crop(bbox)


def extract_cell(sheet: Image.Image, cols: list[tuple[int, int]], rows: list[tuple[int, int]], number: int) -> Image.Image:
    row_idx, col_idx = divmod((number - 1) % 12, 4)
    x0, x1 = cols[col_idx]
    y0, y1 = rows[row_idx]
    # Stay strictly inside valley boundaries to prevent neighbor-cell shoe/ahoge bleed.
    crop_box = (max(0, x0), max(0, y0), min(sheet.width, x1), min(sheet.height, y1))
    tile = sheet.crop(crop_box)
    return _keep_main_component(tile)


def frame_sprite(source: Image.Image, state: str, canvas: int = 256) -> Image.Image:
    height = HEIGHTS.get(state, 240)
    max_w = 242
    ratio = min(height / source.height, max_w / source.width)
    size = (max(1, round(source.width * ratio)), max(1, round(source.height * ratio)))
    actor = source.resize(size, Image.Resampling.LANCZOS)
    out = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    x = (canvas - size[0]) // 2
    y = canvas - 5 - size[1]
    out.alpha_composite(actor, (x, y))
    return out


def import_skin(sheet_a: Path, sheet_b: Path, output_root: Path, style: str) -> int:
    sheets: list[Image.Image] = []
    grids: list[tuple[list[tuple[int, int]], list[tuple[int, int]]]] = []
    for path in (sheet_a, sheet_b):
        if not path.is_file():
            raise FileNotFoundError(f"Missing design sheet: {path}")
        with Image.open(path) as raw:
            keyed = chroma_key_green(raw)
        cols, rows = find_grid_bounds(keyed.getchannel("A"), rows=3, cols=4)
        sheets.append(keyed)
        grids.append((cols, rows))

    base = output_root if style == "pajama" else (output_root / style)
    count = 0
    for action, cells in LAYOUT.items():
        dest = base / action
        dest.mkdir(parents=True, exist_ok=True)
        for idx, cell in enumerate(cells, 1):
            s_idx = (cell - 1) // 12
            cols, rows = grids[s_idx]
            actor = extract_cell(sheets[s_idx], cols, rows, cell)
            if cell in MIRROR_CELLS.get(style, set()):
                actor = actor.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            sprite = frame_sprite(actor, action)
            sprite.save(dest / f"{action}_{idx:02d}.png")
            count += 1

    dest = base / "special"
    dest.mkdir(parents=True, exist_ok=True)
    for name, cell in SPECIAL.items():
        s_idx = (cell - 1) // 12
        cols, rows = grids[s_idx]
        actor = extract_cell(sheets[s_idx], cols, rows, cell)
        sprite = frame_sprite(actor, name)
        sprite.save(dest / f"{name}.png")
        count += 1
    return count


def import_all(sheets_dir: Path, sprites_root: Path, banner_out: Path | None = None) -> int:
    total = 0
    for style, (a_name, b_name) in SKINS.items():
        total += import_skin(sheets_dir / a_name, sheets_dir / b_name, sprites_root, style)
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
