"""Path resolution for both source runs and PyInstaller one-file executables."""
from __future__ import annotations

import os
from pathlib import Path
import sys


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def bundle_root() -> Path:
    if is_frozen() and hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS")).resolve()
    return Path(__file__).resolve().parent.parent


def app_root() -> Path:
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return bundle_root()


def config_dir() -> Path:
    external = app_root() / "config"
    if (external / "settings.json").is_file():
        return external
    return bundle_root() / "config"


def _has_idle_sprites(folder: Path) -> bool:
    idle_dir = folder / "idle"
    return idle_dir.is_dir() and any(idle_dir.glob("*.png"))


def sprites_dir() -> Path:
    external = app_root() / "assets" / "sprites"
    if is_frozen() and _has_idle_sprites(external):
        return external
    bundled = bundle_root() / "assets" / "sprites"
    if _has_idle_sprites(bundled):
        return bundled
    return external


def writable_sprites_dir() -> Path:
    return app_root() / "assets" / "sprites"


def motion_dir() -> Path:
    external = app_root() / "assets" / "motion"
    if is_frozen() and external.is_dir() and any(external.glob("*.zip")):
        return external
    return bundle_root() / "assets" / "motion"


def audio_file() -> Path:
    candidates = (
        app_root() / "assets" / "audio" / "NienieLullaby.wav",
        bundle_root() / "assets" / "audio" / "NienieLullaby.wav",
    )
    for path in candidates:
        if path.is_file():
            return path
    return candidates[0]


def icon_file() -> Path:
    candidates = (
        app_root() / "assets" / "icon.ico",
        bundle_root() / "assets" / "icon.ico",
    )
    for path in candidates:
        if path.is_file():
            return path
    return candidates[0]


def user_settings_path() -> Path:
    """Persistent user preference file isolated to NieniePet."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        return base / "NieniePet" / "settings.json"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "NieniePet" / "settings.json"
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else (Path.home() / ".config")
    return base / "NieniePet" / "settings.json"
