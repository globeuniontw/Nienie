"""Isolated OpenGL 3.3 worker subprocess communicating over a single pipe.

Keeps driver/OpenGL issues completely isolated from the PyQt desktop pet UI.
"""
from __future__ import annotations

from multiprocessing.connection import Connection
from pathlib import Path
import traceback


def run_worker(conn: Connection, sprites_root: str | None = None) -> None:
    studio = None
    try:
        from tools.nienie3d.engine import Studio

        studio = Studio(size=256, ss=2, sprites_root=Path(sprites_root) if sprites_root else None)
        conn.send({"ok": True, "type": "ready"})
        while True:
            try:
                msg = conn.recv()
            except EOFError:
                break
            if not isinstance(msg, dict):
                continue
            cmd = msg.get("cmd")
            if cmd == "quit":
                break
            if cmd == "render":
                try:
                    data = studio.render(
                        skin=str(msg.get("skin", "pajama")),
                        action=str(msg.get("action", "calm")),
                        elapsed=float(msg.get("elapsed", 0.0)),
                        size=int(msg.get("size", 256)),
                        ss=int(msg.get("ss", 2)),
                        look=tuple(msg.get("look", (0.0, 0.0, 1.0))),
                        seek=tuple(msg.get("seek", (0.0, 0.0))),
                        touch=tuple(msg.get("touch", (0.0, 0.0, 0.0, 0.0))),
                        tail_add=float(msg.get("tail", 0.0)),
                        posture_add=tuple(msg.get("posture_add", (0.0, 0.0, 0.0, 0.0))),
                        flip_x=bool(msg.get("flip_x", False)),
                        return_bytes=True,
                    )
                    conn.send({
                        "ok": True,
                        "type": "frame",
                        "size": int(msg.get("size", 256)),
                        "ms": float(studio.last_render_ms),
                        "rgba": data,
                    })
                except Exception as exc:
                    conn.send({"ok": False, "error": f"{type(exc).__name__}: {exc}"})
    except Exception as exc:
        try:
            conn.send({"ok": False, "type": "fatal", "error": f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"})
        except Exception:
            pass
    finally:
        if studio is not None:
            try:
                studio.close()
            except Exception:
                pass
        try:
            conn.close()
        except Exception:
            pass
