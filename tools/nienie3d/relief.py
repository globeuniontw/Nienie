"""Compute smooth 3D relief/depth heightmaps from any RGBA chibi sprite."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageFilter


def build_relief_map(rgba_img: Image.Image, size: int = 128) -> np.ndarray:
    """Return a float32 HxW heightmap in [0, 1] suitable for 3D mesh displacement.

    Builds a hole-free, silhouette-extrapolated convex chibi relief field so
    transparent cutouts under the lower cheeks and neck never pinch or tear.
    Because paint.frag discards transparent pixels, relief depth never drops to 0
    inside narrow gaps or along the outer silhouette edge.
    """
    alpha_im = rgba_img.convert("RGBA").getchannel("A").resize((size, size), Image.Resampling.BILINEAR)
    alpha = np.array(alpha_im, dtype=np.float32) / 255.0
    mask = alpha > 0.10

    if not mask.any():
        return np.zeros((size, size), dtype=np.float32)

    # Close internal transparent cutouts (neck-hair gaps, curl holes, arm gaps)
    # and pad outer silhouette outward by ~5 px so mesh triangles never hit cliffs.
    mask_pil = Image.fromarray((mask.astype(np.uint8) * 255), "L")
    closed_pil = mask_pil.filter(ImageFilter.MaxFilter(21)).filter(ImageFilter.MinFilter(11))

    sil_acc = np.zeros((size, size), dtype=np.float32)
    for radius, w in ((4.0, 0.30), (10.0, 0.40), (18.0, 0.30)):
        b = np.array(closed_pil.filter(ImageFilter.GaussianBlur(radius=radius)), dtype=np.float32) / 255.0
        sil_acc += b * w

    ys, xs = np.nonzero(mask)
    y0, y1 = float(ys.min()), float(ys.max())
    x0, x1 = float(xs.min()), float(xs.max())
    bh = max(16.0, y1 - y0)
    bw = max(16.0, x1 - x0)
    cx = 0.5 * (x0 + x1)

    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    # Broad, round chibi head + cheek dome (no narrow central chin spike)
    hy = y0 + bh * 0.33
    hrx = bw * 0.46
    hry = bh * 0.31
    h_r2 = ((xx - cx) / hrx) ** 2 + ((yy - hy) / hry) ** 2
    head_dome = (1.0 - np.clip(h_r2, 0.0, 1.0)) ** 0.56

    # Smooth torso / outfit volume
    ty = y0 + bh * 0.73
    trx = bw * 0.35
    try_ = bh * 0.28
    t_r2 = ((xx - cx) / trx) ** 2 + ((yy - ty) / try_) ** 2
    torso_dome = ((1.0 - np.clip(t_r2, 0.0, 1.0)) ** 0.62) * 0.86

    dome = np.maximum(head_dome, torso_dome)
    raw_h = np.clip(0.24 + 0.28 * sil_acc + 0.48 * dome, 0.0, 1.0)

    h_u8 = np.clip(raw_h * 255.0, 0, 255).astype(np.uint8)
    smooth = np.array(Image.fromarray(h_u8, "L").filter(ImageFilter.GaussianBlur(radius=4.2)), dtype=np.float32) / 255.0
    return smooth.astype(np.float32)


def build_thickness_map(rgba_img: Image.Image, size: int = 128) -> np.ndarray:
    """Interior volumetric thickness [0, 1] that drops strictly to 0 at all silhouette edges & thin features."""
    alpha_im = rgba_img.convert("RGBA").getchannel("A").resize((size, size), Image.Resampling.BILINEAR)
    mask_u8 = ((np.array(alpha_im, dtype=np.float32) > 180.0).astype(np.uint8) * 255)
    mp = Image.fromarray(mask_u8, "L")
    eroded = mp.filter(ImageFilter.MinFilter(9))
    soft = np.array(eroded.filter(ImageFilter.GaussianBlur(radius=4.0)), dtype=np.float32) / 255.0
    guard = np.array(mp.filter(ImageFilter.MinFilter(5)), dtype=np.float32) / 255.0
    return (soft * guard).astype(np.float32)
