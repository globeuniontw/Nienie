"""Opt-in Windows Run-key autostart helper (never enabled automatically)."""
from __future__ import annotations

from pathlib import Path
import sys

import paths

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "NienieDesktopPet"


def is_supported() -> bool:
    return sys.platform == "win32"


def launch_command() -> str:
    if paths.is_frozen():
        return f'"{Path(sys.executable).resolve()}"'
    py_exe = Path(sys.executable).resolve()
    pythonw = py_exe.with_name("pythonw.exe")
    runner = pythonw if pythonw.is_file() else py_exe
    main_py = (paths.bundle_root() / "src" / "main.py").resolve()
    return f'"{runner}" "{main_py}"'


def is_enabled() -> bool:
    if not is_supported():
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as key:
            val, _kind = winreg.QueryValueEx(key, VALUE_NAME)
            return bool(val)
    except OSError:
        return False


def set_enabled(enabled: bool) -> bool:
    if not is_supported():
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, launch_command())
            else:
                try:
                    winreg.DeleteValue(key, VALUE_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False
