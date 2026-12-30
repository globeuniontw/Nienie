"""Automatic local visual detector for horizontal UI borders inside any app.

Captures tiny flanking strips beside the pet window in RAM (zero flashing,
zero disk writes, zero network calls) and uses a pure-NumPy edge + smoothness
filter to find crisp horizontal UI dividers while rejecting text lines.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PyQt6.QtGui import QImage


@dataclass(frozen=True)
class UiLine:
    """Detected horizontal UI border in global Qt logical coordinates."""
    y: float
    left: float
    right: float
    strength: float


def _strip_edge_scores(rgb: np.ndarray, v_thresh: float = 11.0, h_smooth: float = 9.0) -> np.ndarray:
    """Per-row coverage fraction [0..1] of smooth horizontal color step edges."""
    if rgb is None or rgb.ndim != 3 or rgb.shape[0] < 4 or rgb.shape[1] < 8:
        return np.zeros(0, dtype=np.float32)
    img = rgb.astype(np.float32, copy=False)
    h, w, _ = img.shape
    scores = np.zeros(h, dtype=np.float32)

    # Vertical color difference across 1px and 2px (catches anti-aliased & colored lines).
    # Require both compared rows to be horizontally smooth so text rows never leak through.
    hdiff = np.max(np.abs(img[:, 1:, :] - img[:, :-1, :]), axis=2)  # (h, w-1)
    hpad = np.pad(hdiff, ((0, 0), (1, 0)), mode="edge")
    v1 = np.max(np.abs(img[1:] - img[:-1]), axis=2)  # (h-1, w)
    hit = (v1 >= v_thresh) & (np.maximum(hpad[:-1, :], hpad[1:, :]) <= h_smooth)
    if h >= 3:
        v2 = np.max(np.abs(img[2:] - img[:-2]), axis=2)  # (h-2, w)
        hit[1:] |= (v2 >= v_thresh) & (np.maximum(hpad[:-2, :], hpad[2:, :]) <= h_smooth)
    scores[1:] = np.mean(hit, axis=1).astype(np.float32)
    return scores


def _span_from_strip(
    rgb: np.ndarray,
    row: int,
    origin_x: float,
    dpr: float,
    anchor_right: bool,
    v_thresh: float = 10.0,
) -> float:
    """Walk outward from the pet-facing edge to estimate horizontal divider span."""
    if rgb is None or rgb.shape[0] < 3 or rgb.shape[1] < 4 or row < 1 or row >= rgb.shape[0]:
        return origin_x
    img = rgb.astype(np.float32, copy=False)
    r0 = max(0, row - 2)
    r1 = min(img.shape[0], row + 2)
    # Column edge strength in small vertical band around `row`
    col_step = np.max(np.max(np.abs(img[r0:r1, :, :] - img[max(0, r0 - 1):r1 - 1, :, :]), axis=2), axis=0)
    if anchor_right:
        # Left strip: walk leftward from the right edge.
        idxs = range(img.shape[1] - 1, -1, -1)
        last = img.shape[1] - 1
        misses = 0
        for c in idxs:
            if col_step[c] >= v_thresh:
                last = c
                misses = 0
            else:
                misses += 1
                if misses >= 8:
                    break
        return origin_x + last / dpr
    # Right strip: walk rightward from the left edge.
    last = 0
    misses = 0
    for c in range(img.shape[1]):
        if col_step[c] >= v_thresh:
            last = c
            misses = 0
        else:
            misses += 1
            if misses >= 8:
                break
    return origin_x + (last + 1) / dpr


def detect_lines_from_rgb(
    left_rgb: np.ndarray | None,
    right_rgb: np.ndarray | None,
    y_origin: float,
    dpr: float = 1.0,
    x_left_origin: float = 0.0,
    x_right_origin: float = 0.0,
    pet_left: float = 0.0,
    pet_right: float = 200.0,
    min_score_both: float = 0.52,
    min_score_single: float = 0.65,
) -> list[UiLine]:
    """Pure-NumPy detector returning non-overlapping horizontal UiLines in logical coords."""
    d = max(1.0, float(dpr))
    ls = _strip_edge_scores(left_rgb)
    rs = _strip_edge_scores(right_rgb)
    has_l = ls.size > 0
    has_r = rs.size > 0
    if not has_l and not has_r:
        return []

    if has_l and has_r:
        n = min(ls.size, rs.size)
        ls, rs = ls[:n], rs[:n]
        valid = (ls >= min_score_both) & (rs >= min_score_both)
        combined = (ls + rs) * 0.5
    elif has_l:
        n = ls.size
        valid = ls >= min_score_single
        combined = ls
    else:
        n = rs.size
        valid = rs >= min_score_single
        combined = rs

    candidates = np.nonzero(valid)[0]
    if candidates.size == 0:
        return []

    # Non-maximum suppression within +-6 logical pixels.
    radius = max(4, int(round(6.0 * d)))
    order = candidates[np.argsort(-combined[candidates])]
    chosen: list[int] = []
    for row in order:
        if all(abs(int(row) - c) > radius for c in chosen):
            chosen.append(int(row))
    chosen.sort()

    lines: list[UiLine] = []
    for row in chosen:
        ly = float(y_origin) + float(row) / d
        left_x = (
            _span_from_strip(left_rgb, row, x_left_origin, d, anchor_right=True)
            if has_l else pet_left - 120.0
        )
        right_x = (
            _span_from_strip(right_rgb, row, x_right_origin, d, anchor_right=False)
            if has_r else pet_right + 120.0
        )
        # If the border runs all the way across a strip, extend generously so strolling feels natural.
        if has_l and left_x <= x_left_origin + 8.0:
            left_x = min(left_x, x_left_origin - 180.0)
        if has_r and right_x >= x_right_origin + right_rgb.shape[1] / d - 8.0:
            right_x = max(right_x, x_right_origin + right_rgb.shape[1] / d + 180.0)
        lines.append(UiLine(y=ly, left=left_x, right=right_x, strength=float(combined[row])))
    return lines


def _qpixmap_to_rgb(pixmap) -> tuple[np.ndarray | None, float]:
    if pixmap is None or pixmap.isNull():
        return None, 1.0
    dpr = max(1.0, float(pixmap.devicePixelRatio()))
    img = pixmap.toImage().convertToFormat(QImage.Format.Format_RGB888)
    if img.isNull():
        return None, dpr
    w, h = img.width(), img.height()
    bpl = img.bytesPerLine()
    ptr = img.constBits()
    ptr.setsize(h * bpl)
    arr = np.frombuffer(ptr, dtype=np.uint8).reshape((h, bpl))[:, :w * 3].reshape((h, w, 3)).copy()
    return arr, dpr


def _grab_flanking(
    screen,
    pet_x: float,
    pet_w: float,
    y_start: float,
    y_end: float,
    strip_w: int = 150,
    gap: int = 8,
) -> tuple[np.ndarray | None, np.ndarray | None, float, float, float, float]:
    if screen is None:
        return None, None, y_start, 1.0, 0.0, 0.0
    geom = screen.geometry()
    avail = screen.availableGeometry()
    ry = max(avail.top() + 28, int(round(y_start)))
    ry_end = min(avail.bottom() - 8, int(round(y_end)))
    rh = ry_end - ry
    if rh < 6:
        return None, None, float(ry), 1.0, 0.0, 0.0

    # Left flanking strip (global coords)
    l_left = max(avail.left(), int(round(pet_x)) - gap - strip_w)
    l_right = min(avail.right(), int(round(pet_x)) - gap)
    left_rgb = None
    dpr = max(1.0, float(screen.devicePixelRatio()))
    if l_right - l_left >= 28:
        pm = screen.grabWindow(0, l_left - geom.x(), ry - geom.y(), l_right - l_left, rh)
        left_rgb, dpr = _qpixmap_to_rgb(pm)

    # Right flanking strip (global coords)
    r_left = max(avail.left(), int(round(pet_x + pet_w)) + gap)
    r_right = min(avail.right(), int(round(pet_x + pet_w)) + gap + strip_w)
    right_rgb = None
    if r_right - r_left >= 28:
        pm = screen.grabWindow(0, r_left - geom.x(), ry - geom.y(), r_right - r_left, rh)
        right_rgb, d2 = _qpixmap_to_rgb(pm)
        dpr = d2 or dpr

    return left_rgb, right_rgb, float(ry), dpr, float(l_left), float(r_left)


def detect_ui_lines_below(
    screen,
    pet_x: float,
    pet_w: float,
    y_start: float,
    y_end: float,
) -> list[UiLine]:
    """Scan flanking strips in RAM for horizontal UI borders between y_start and y_end."""
    try:
        left_rgb, right_rgb, ry, dpr, lx, rx = _grab_flanking(screen, pet_x, pet_w, y_start, y_end)
        return detect_lines_from_rgb(
            left_rgb, right_rgb,
            y_origin=ry, dpr=dpr,
            x_left_origin=lx, x_right_origin=rx,
            pet_left=pet_x, pet_right=pet_x + pet_w,
        )
    except Exception:
        return []


def is_ui_line_still_present(
    screen,
    pet_x: float,
    pet_w: float,
    line_y: float,
) -> bool:
    """Lightweight check around line_y to release perch when the UI scrolls away."""
    try:
        lines = detect_ui_lines_below(screen, pet_x, pet_w, line_y - 7.0, line_y + 7.0)
        return any(abs(item.y - line_y) <= 5.5 for item in lines)
    except Exception:
        return False
