"""Entry point for 捏捏yoo (Nienie) Desktop Pet."""
from __future__ import annotations

import os
from pathlib import Path
import sys
import time

_SRC_DIR = str(Path(__file__).resolve().parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)
_ROOT_DIR = str(Path(_SRC_DIR).parent)
if _ROOT_DIR not in sys.path:
    sys.path.append(_ROOT_DIR)

if __name__ == "__main__":
    from multiprocessing import freeze_support
    freeze_support()

from PyQt6.QtCore import Qt
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QApplication

from animator import ensure_sprites_exist
from config_store import ConfigStore
import paths
from pet_window import PetWindow
from tray_menu import TrayController, build_pet_menu, load_app_icon

INSTANCE_NAME = "NienieDesktopPetSingleInstance"


def _run_self_test() -> int:
    app = QApplication(sys.argv)
    config = ConfigStore()
    ensure_sprites_exist(paths.sprites_dir())
    win = PetWindow(config, headless=True)
    # Exercise both skins & menus
    for skin in ("pajama", "jk"):
        win.set_appearance(skin)
        pm = win.animator.current_pixmap("idle", True, 200, 1.0)
        assert not pm.isNull(), f"Empty idle pixmap for {skin}"
        if config.motion_mode == "live3d":
            win.motion.advance("crazy", 0.4, (0.2, -0.1), (0.3, 0.1, 1.0))
            mpm = win.motion.current_pixmap(200, 1.0, True)
            assert mpm is not None and not mpm.isNull(), f"Empty 3D pixmap for {skin}"
    menu = build_pet_menu(win, config)
    assert menu.actions(), "Context menu is empty"
    win.close()
    print(f"SELF_TEST_OK backend={win.motion.backend} skins=pajama,jk")
    return 0


def main() -> int:
    if "--self-test" in sys.argv:
        return _run_self_test()

    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("NieniePet")
    app.setWindowIcon(load_app_icon())

    # Single-instance guard
    probe = QLocalSocket()
    probe.connectToServer(INSTANCE_NAME)
    if probe.waitForConnected(180):
        probe.write(b"WAKE\n")
        probe.waitForBytesWritten(200)
        probe.disconnectFromServer()
        return 0

    server = QLocalServer()
    QLocalServer.removeServer(INSTANCE_NAME)
    server.listen(INSTANCE_NAME)

    ensure_sprites_exist(paths.sprites_dir())
    config = ConfigStore()
    win = PetWindow(config)
    tray = TrayController(win, config)

    def _on_wake() -> None:
        sock = server.nextPendingConnection()
        if sock is not None:
            sock.disconnectFromServer()
        if win.mouse_through:
            win.set_mouse_through(False)
        win.show()
        win.raise_()
        win.activateWindow()

    server.newConnection.connect(_on_wake)
    win.show()
    rc = app.exec()
    tray.hide()
    server.close()
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
