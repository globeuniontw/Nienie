"""Compute smooth 3D relief/depth heightmaps from any RGBA chibi sprite."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageFilter


def build_relief_map(rgba_img: Image.Image, size: int = 128) -> np.ndarray:
    """Return a float32 HxW heightmap in [0, 1] suitable for 3D mesh displacement.

    Combines a multi-scale soft alpha-mask distance silhouette with full chibi
    anatomical depth priors (plump spherical head dome + rounded torso cylinder +
    softer outer twin-tails/ears) computed directly from the sprite's opaque bbox.
    """
    alpha_im = rgba_img.convert("RGBA").getchannel("A").resize((size, size), Image.Resampling.BILINEAR)
    alpha = np.array(alpha_im, dtype=np.float32) / 255.0
    mask = alpha > 0.12

    if not mask.any():
        return np.zeros((size, size), dtype=np.float32)

    blurred_acc = np.zeros((size, size), dtype=np.float32)
    weights = ((2.0, 0.18), (5.0, 0.28), (11.0, 0.34), (20.0, 0.20))
    mask_u8 = (mask.astype(np.uint8) * 255)
    mask_pil = Image.fromarray(mask_u8, "L")
    for radius, w in weights:
        b = np.array(mask_pil.filter(ImageFilter.GaussianBlur(radius=radius)), dtype=np.float32) / 255.0
        blurred_acc += np.clip((b - 0.16) / 0.84, 0.0, 1.0) * w

    ys, xs = np.nonzero(mask)
    y0, y1 = float(ys.min()), float(ys.max())
    x0, x1 = float(xs.min()), float(xs.max())
    bh = max(16.0, y1 - y0)
    bw = max(16.0, x1 - x0)
    cx = 0.5 * (x0 + x1)

    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    # Fuller chibi head hemisphere (rounder cheeks, forehead, and temple curve)
    hy = y0 + bh * 0.36
    hrx = bw * 0.39
    hry = bh * 0.31
    h_r2 = ((xx - cx) / hrx) ** 2 + ((yy - hy) / hry) ** 2
    head_dome = np.sqrt(np.clip(1.0 - h_r2, 0.0, 1.0)) ** 0.78

    # Rounded torso / dress cylinder volume
    ty = y0 + bh * 0.72
    trx = bw * 0.30
    try_ = bh * 0.28
    t_r2 = ((xx - cx) / trx) ** 2 + ((yy - ty) / try_) ** 2
    torso_dome = (np.sqrt(np.clip(1.0 - t_r2, 0.0, 1.0)) ** 0.80) * 0.84

    # Soft forward pop for face center
    nose_r2 = ((xx - cx) / (bw * 0.14)) ** 2 + ((yy - (y0 + bh * 0.42)) / (bh * 0.11)) ** 2
    face_pop = np.exp(-nose_r2 * 1.2) * 0.16

    dome = np.maximum(head_dome, torso_dome) + face_pop
    height = np.clip(0.42 * blurred_acc + 0.68 * dome, 0.0, 1.0)

    height_u8 = np.clip(height * 255.0, 0, 255).astype(np.uint8)
    smooth = np.array(Image.fromarray(height_u8, "L").filter(ImageFilter.GaussianBlur(radius=1.8)), dtype=np.float32) / 255.0

    inside_fade = np.clip(alpha * 1.8, 0.0, 1.0)
    final_h = smooth * inside_fade
    return final_h.astype(np.float32)
