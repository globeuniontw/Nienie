"""Compute smooth 3D relief/depth heightmaps from any RGBA chibi sprite."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageFilter


def build_relief_map(rgba_img: Image.Image, size: int = 128) -> np.ndarray:
    """Return a float32 HxW heightmap in [0, 1] suitable for 3D mesh displacement.

    Combines a multi-scale soft alpha-mask distance silhouette with gentle chibi
    anatomical depth priors (spherical head dome + rounded torso volume + flatter
    outer twin-tails/ears) computed directly from the sprite's opaque bbox.
    """
    alpha_im = rgba_img.convert("RGBA").getchannel("A").resize((size, size), Image.Resampling.BILINEAR)
    alpha = np.array(alpha_im, dtype=np.float32) / 255.0
    mask = alpha > 0.12

    if not mask.any():
        return np.zeros((size, size), dtype=np.float32)

    # Approximate Euclidean pillow depth via multi-radius Gaussian erosion/blur of mask
    # (fast, smooth, scipy-free, zero banding artifacts).
    blurred_acc = np.zeros((size, size), dtype=np.float32)
    weights = ((2.0, 0.20), (5.0, 0.30), (10.0, 0.32), (18.0, 0.18))
    mask_u8 = (mask.astype(np.uint8) * 255)
    mask_pil = Image.fromarray(mask_u8, "L")
    for radius, w in weights:
        b = np.array(mask_pil.filter(ImageFilter.GaussianBlur(radius=radius)), dtype=np.float32) / 255.0
        blurred_acc += np.clip((b - 0.18) / 0.82, 0.0, 1.0) * w

    # Find opaque bounding box to anchor head & torso 3D domes
    ys, xs = np.nonzero(mask)
    y0, y1 = float(ys.min()), float(ys.max())
    x0, x1 = float(xs.min()), float(xs.max())
    bh = max(16.0, y1 - y0)
    bw = max(16.0, x1 - x0)
    cx = 0.5 * (x0 + x1)

    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    # Chibi head dome (upper ~48% of body height, spherical roundness)
    hy = y0 + bh * 0.36
    hrx = bw * 0.33
    hry = bh * 0.28
    h_r2 = ((xx - cx) / hrx) ** 2 + ((yy - hy) / hry) ** 2
    head_dome = np.sqrt(np.clip(1.0 - h_r2, 0.0, 1.0))

    # Rounded torso / dress dome
    ty = y0 + bh * 0.72
    trx = bw * 0.26
    try_ = bh * 0.26
    t_r2 = ((xx - cx) / trx) ** 2 + ((yy - ty) / try_) ** 2
    torso_dome = np.sqrt(np.clip(1.0 - t_r2, 0.0, 1.0)) * 0.72

    # Slight forward pop for hands/face center
    nose_r2 = ((xx - cx) / (bw * 0.12)) ** 2 + ((yy - (y0 + bh * 0.42)) / (bh * 0.10)) ** 2
    face_pop = np.exp(-nose_r2 * 1.4) * 0.14

    # Combine anatomical domes with silhouette thickness
    dome = np.maximum(head_dome, torso_dome) + face_pop
    height = np.clip(0.45 * blurred_acc + 0.65 * dome, 0.0, 1.0)

    # Smooth gently and softly fade outside sprite silhouette so edges tuck back cleanly
    height_u8 = np.clip(height * 255.0, 0, 255).astype(np.uint8)
    smooth = np.array(Image.fromarray(height_u8, "L").filter(ImageFilter.GaussianBlur(radius=1.6)), dtype=np.float32) / 255.0

    # Keep small positive relief right inside solid pixels so silhouette doesn't clip flat
    inside_fade = np.clip(alpha * 1.8, 0.0, 1.0)
    final_h = smooth * inside_fade
    return final_h.astype(np.float32)
