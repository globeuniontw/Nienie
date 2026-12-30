# -*- mode: python ; coding: utf-8 -*-
"""Standalone Windows executable spec for 捏捏yoo (Nienie.exe)."""
import ast
import platform
import struct
import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve()
version = next(
    ast.literal_eval(node.value)
    for node in ast.parse((ROOT / "src" / "updater.py").read_text("utf-8-sig")).body
    if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == "VERSION"
)

native = []
options = {}
if sys.platform == "win32":
    if struct.calcsize("P") != 8 or platform.machine().lower() not in ("amd64", "x86_64"):
        raise RuntimeError("Use an x64 Python to build the Windows release")
    from PyQt6.QtCore import QLibraryInfo
    from PyInstaller.utils.win32.versioninfo import (
        VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable, StringStruct,
        VarFileInfo, VarStruct,
    )
    qt_bin = Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.BinariesPath))
    for pattern in ("msvcp140*.dll", "vcruntime140*.dll"):
        native.extend((str(dll), ".") for dll in sorted(qt_bin.glob(pattern)))
    parts = tuple(map(int, version.split("."))) + (0,)
    options["version"] = VSVersionInfo(
        ffi=FixedFileInfo(filevers=parts, prodvers=parts, mask=0x3F, flags=0,
                          OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
        kids=[
            StringFileInfo([StringTable("040904B0", [
                StringStruct("FileDescription", "捏捏yoo · 桌面小猫"),
                StringStruct("ProductName", "Nienie"),
                StringStruct("OriginalFilename", "Nienie.exe"),
                StringStruct("FileVersion", version),
                StringStruct("ProductVersion", version),
            ])]),
            VarFileInfo([VarStruct("Translation", [1033, 1200])]),
        ],
    )

datas = [
    (str(ROOT / "config" / "*.json"), "config"),
    *((str(file), file.parent.relative_to(ROOT).as_posix())
      for file in sorted((ROOT / "assets" / "sprites").rglob("*.png"))),
    (str(ROOT / "assets" / "audio" / "NienieLullaby.wav"), "assets/audio"),
    (str(ROOT / "assets" / "icon.ico"), "assets"),
    *((str(file), "assets/motion") for file in sorted((ROOT / "assets" / "motion").glob("*.zip"))),
    *((str(ROOT / "assets" / "haarcascade_frontalface.json.gz"), "assets")
      for _ in [0] if (ROOT / "assets" / "haarcascade_frontalface.json.gz").is_file()),
    *((str(shader), "tools/nienie3d") for shader in (ROOT / "tools" / "nienie3d").iterdir()
      if shader.suffix in {".vert", ".frag", ".glsl"}),
    (str(ROOT / "tools" / "generate_placeholder_sprites.py"), "tools"),
]

a = Analysis(
    [str(ROOT / "src" / "main.py")],
    pathex=[str(ROOT), str(ROOT / "src")],
    binaries=native,
    datas=datas,
    hiddenimports=[
        "PyQt6.QtMultimedia",
        "PyQt6.QtNetwork",
        "glcontext.wgl",
        "PIL.PngImagePlugin",
        "PIL.WebPImagePlugin",
        "tools.nienie3d.worker",
        "tools.nienie3d.engine",
        "tools.nienie3d.actions",
        "tools.nienie3d.clips",
        "tools.nienie3d.relief",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pandas", "cv2", "onnxruntime", "playwright", "scipy", "matplotlib", "pytest", "tkinter", "PySide6", "PyQt5"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Nienie",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=str(ROOT / "assets" / "icon.ico"),
    **options,
)
