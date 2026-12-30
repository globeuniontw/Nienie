"""Win32 visible-window boundary detection with mixed-DPI Qt logical mapping.

Allows Tsukimi to land on, walk across, ride along, and drop off desktop window
top borders (plus safe fallback to [] on non-Windows or offscreen environments).
"""
from __future__ import annotations

from dataclasses import dataclass
import os
import sys
from typing import Sequence


@dataclass(frozen=True)
class ScreenMapping:
    """Physical-to-Qt-logical mapping descriptor for a single monitor."""
    origin_x: float
    origin_y: float
    phys_w: float
    phys_h: float
    dpr: float

    @property
    def phys_right(self) -> float:
        return self.origin_x + self.phys_w

    @property
    def phys_bottom(self) -> float:
        return self.origin_y + self.phys_h

    def contains_phys(self, px: float, py: float) -> bool:
        return self.origin_x <= px < self.phys_right and self.origin_y <= py < self.phys_bottom

    def to_logical(self, px: float, py: float) -> tuple[float, float]:
        d = self.dpr if self.dpr > 0.0 else 1.0
        return (self.origin_x + (px - self.origin_x) / d,
                self.origin_y + (py - self.origin_y) / d)


@dataclass(frozen=True)
class WindowLedge:
    """Logical Qt coordinates of a visible desktop window's outer border."""
    hwnd: int
    left: float
    right: float
    top: float
    bottom: float

    @property
    def width(self) -> float:
        return max(0.0, self.right - self.left)

    @property
    def height(self) -> float:
        return max(0.0, self.bottom - self.top)


def screen_mappings_from_qt() -> list[ScreenMapping]:
    try:
        from PyQt6.QtGui import QGuiApplication
        screens = QGuiApplication.screens()
    except Exception:
        return []
    out: list[ScreenMapping] = []
    for s in screens:
        g = s.geometry()
        dpr = max(1.0, float(s.devicePixelRatio()))
        out.append(ScreenMapping(
            origin_x=float(g.x()),
            origin_y=float(g.y()),
            phys_w=float(round(g.width() * dpr)),
            phys_h=float(round(g.height() * dpr)),
            dpr=dpr,
        ))
    return out


def phys_to_logical(px: float, py: float, mappings: Sequence[ScreenMapping]) -> tuple[float, float]:
    if not mappings:
        return (float(px), float(py))
    for m in mappings:
        if m.contains_phys(px, py):
            return m.to_logical(px, py)
    # Fallback to nearest screen if a window straddles outside monitor bounds.
    def dist_sq(m: ScreenMapping) -> float:
        cx = max(m.origin_x, min(m.phys_right, px))
        cy = max(m.origin_y, min(m.phys_bottom, py))
        return (px - cx) ** 2 + (py - cy) ** 2
    nearest = min(mappings, key=dist_sq)
    return nearest.to_logical(px, py)


def phys_rect_to_ledge(
    hwnd: int,
    left: float,
    top: float,
    right: float,
    bottom: float,
    mappings: Sequence[ScreenMapping],
) -> WindowLedge:
    cx = (left + right) * 0.5
    cy = (top + bottom) * 0.5
    # Pick the mapping containing the window center so left/right stay linear on one DPI scale.
    chosen = None
    for m in mappings:
        if m.contains_phys(cx, cy):
            chosen = m
            break
    if chosen is not None:
        lx, ty = chosen.to_logical(left, top)
        rx, by = chosen.to_logical(right, bottom)
    else:
        lx, ty = phys_to_logical(left, top, mappings)
        rx, by = phys_to_logical(right, bottom, mappings)
    return WindowLedge(hwnd=int(hwnd), left=lx, right=rx, top=ty, bottom=by)


def is_point_occluded(x: float, y: float, higher_ledges: Sequence[WindowLedge], inset: float = 2.0) -> bool:
    """Return True if any higher-Z window covers (x, y) strictly inside its border."""
    for h in higher_ledges:
        if (h.left + inset) < x < (h.right - inset) and (h.top + inset) < y < (h.bottom - inset):
            return True
    return False


def find_landing_ledge(
    foot_x: float,
    prev_foot_y: float,
    new_foot_y: float,
    ledges: Sequence[WindowLedge],
    min_top: float,
    snap_band: float = 14.0,
) -> WindowLedge | None:
    """Highest-Z unoccluded ledge crossed while falling downward."""
    for idx, ledge in enumerate(ledges):
        if ledge.top < min_top:
            continue
        if not (ledge.left + 10.0 <= foot_x <= ledge.right - 10.0):
            continue
        if prev_foot_y <= ledge.top + snap_band and new_foot_y >= ledge.top - 2.0:
            if not is_point_occluded(foot_x, ledge.top + 4.0, ledges[:idx]):
                return ledge
    return None


def find_drop_ledge(
    foot_x: float,
    foot_y: float,
    ledges: Sequence[WindowLedge],
    min_top: float,
    snap_band: float = 24.0,
) -> WindowLedge | None:
    """Highest-Z unoccluded ledge near foot_y when user drops the pet."""
    for idx, ledge in enumerate(ledges):
        if ledge.top < min_top:
            continue
        if not (ledge.left + 10.0 <= foot_x <= ledge.right - 10.0):
            continue
        if abs(foot_y - ledge.top) <= snap_band:
            if not is_point_occluded(foot_x, ledge.top + 4.0, ledges[:idx]):
                return ledge
    return None


_IS_WIN = sys.platform == "win32"


def _win32_apis():
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    dwmapi = ctypes.windll.dwmapi
    return ctypes, wintypes, user32, dwmapi


def _query_hwnd_ledge(
    hwnd: int,
    mappings: Sequence[ScreenMapping],
    min_w: float = 120.0,
    min_h: float = 60.0,
) -> WindowLedge | None:
    if not _IS_WIN or not hwnd:
        return None
    try:
        ctypes, wintypes, user32, dwmapi = _win32_apis()
        h = wintypes.HWND(int(hwnd))
        if not user32.IsWindow(h) or not user32.IsWindowVisible(h) or user32.IsIconic(h):
            return None
        # Skip cloaked UWP / other virtual desktop windows (DWMWA_CLOAKED = 14)
        cloaked = wintypes.INT(0)
        if dwmapi.DwmGetWindowAttribute(h, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked)) == 0:
            if cloaked.value != 0:
                return None
        ex_style = user32.GetWindowLongW(h, -20)  # GWL_EXSTYLE
        if ex_style & 0x00000080:  # WS_EX_TOOLWINDOW
            return None
        if user32.GetWindowTextLengthW(h) <= 0:
            return None
        rect = wintypes.RECT()
        # DWMWA_EXTENDED_FRAME_BOUNDS = 9 returns crisp visible borders without drop shadows.
        if dwmapi.DwmGetWindowAttribute(h, 9, ctypes.byref(rect), ctypes.sizeof(rect)) != 0:
            if not user32.GetWindowRect(h, ctypes.byref(rect)):
                return None
        if rect.right <= rect.left or rect.bottom <= rect.top:
            return None
        ledge = phys_rect_to_ledge(hwnd, rect.left, rect.top, rect.right, rect.bottom, mappings)
        if ledge.width < min_w or ledge.height < min_h:
            return None
        return ledge
    except Exception:
        return None


def get_window_ledge(hwnd: int, mappings: Sequence[ScreenMapping] | None = None) -> WindowLedge | None:
    if not _IS_WIN or not hwnd:
        return None
    maps = list(mappings) if mappings is not None else screen_mappings_from_qt()
    return _query_hwnd_ledge(hwnd, maps)


def list_window_ledges(
    exclude_pid: int | None = None,
    mappings: Sequence[ScreenMapping] | None = None,
    min_w: float = 120.0,
    min_h: float = 60.0,
) -> list[WindowLedge]:
    """Enumerate visible top-level windows in top-to-bottom Z-order."""
    if not _IS_WIN:
        return []
    if exclude_pid is None:
        exclude_pid = os.getpid()
    maps = list(mappings) if mappings is not None else screen_mappings_from_qt()
    results: list[WindowLedge] = []
    try:
        ctypes, wintypes, user32, _dwmapi = _win32_apis()
        enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def callback(hwnd, _lparam):
            try:
                pid = wintypes.DWORD(0)
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if exclude_pid and pid.value == exclude_pid:
                    return True
                ledge = _query_hwnd_ledge(int(hwnd), maps, min_w=min_w, min_h=min_h)
                if ledge is not None:
                    results.append(ledge)
            except Exception:
                pass
            return True

        cb = enum_proc(callback)
        user32.EnumWindows(cb, 0)
    except Exception:
        return []
    return results
