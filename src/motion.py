"""Isolated OpenGL 3.3 live3d motion controller + WebP/Qt fallback player."""
from __future__ import annotations

from contextlib import suppress
import io
import math
from multiprocessing import Pipe, Process
import os
from pathlib import Path
from zipfile import ZipFile

from PIL import Image
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage, QPixmap

import paths
from tools.nienie3d.clips import CLIPS


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(v)))


def _ease(x: float) -> float:
    t = _clamp(x, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _worker_entry(conn, sprites_root: str) -> None:
    from tools.nienie3d.worker import run_worker
    run_worker(conn, sprites_root)


class MotionPlayer:
    """Drives 捏捏yoo's naked-eye 3D OpenGL worker with automatic zip/2D fallback."""

    def __init__(self, sprites_root: Path | None = None) -> None:
        self.sprites_root = Path(sprites_root) if sprites_root else paths.sprites_dir()
        self.skin = "pajama"
        self.action: str | None = None
        self.elapsed = 0.0
        self.paused = False
        self.parallax_strength = 0.8
        self.backend = "pending"  # "live" | "baked" | "disabled"

        self.camera_x = 0.0
        self.camera_y = 0.0
        self.camera_z = 1.0
        self.neck_x = 0.0
        self.neck_y = 0.0

        self._clock = 0.0
        self._pat_at = -10.0
        self._pat_dir = 1.0
        self._ear_at = -10.0
        self._ear_side = 0.0
        self._hair_at = -10.0
        self._hair_dir = 1.0
        self._tail_at = -10.0
        self._land_at = -10.0
        self._land_amp = 0.0

        self._proc: Process | None = None
        self._conn = None
        self._inflight = False
        self._worker_failed = False

        self._archive: ZipFile | None = None
        self._archive_skin: str | None = None

        self._frame: QImage | None = None
        self.last_image: QImage | None = None
        self._pixmap: QPixmap | None = None
        self._pixmap_key = ()
        self._ss = 2
        self._ema_ms = 0.0
        self._slow_frames = 0
        self._fast_frames = 0

    def _force_software(self) -> bool:
        return os.environ.get("NIENIE_SOFTWARE", "").strip() in ("1", "true", "yes")

    def _ensure_worker(self) -> bool:
        if self._force_software() or self._worker_failed:
            return False
        if self._proc is not None and self._proc.is_alive() and self._conn is not None:
            return True
        self._stop_worker()
        try:
            parent_conn, child_conn = Pipe()
            proc = Process(
                target=_worker_entry,
                args=(child_conn, str(self.sprites_root)),
                daemon=True,
            )
            proc.start()
            child_conn.close()
            if parent_conn.poll(4.5):
                reply = parent_conn.recv()
                if isinstance(reply, dict) and reply.get("ok") and reply.get("type") == "ready":
                    self._proc = proc
                    self._conn = parent_conn
                    self.backend = "live"
                    return True
            parent_conn.close()
            proc.terminate()
            proc.join(timeout=1.0)
        except Exception:
            pass
        self._worker_failed = True
        self.backend = "baked"
        return False

    def _stop_worker(self) -> None:
        if self._conn is not None:
            with suppress(Exception):
                self._conn.send({"cmd": "quit"})
            with suppress(Exception):
                self._conn.close()
        if self._proc is not None:
            with suppress(Exception):
                self._proc.join(timeout=0.5)
                if self._proc.is_alive():
                    self._proc.terminate()
        self._conn = None
        self._proc = None
        self._inflight = False

    def _ensure_archive(self, skin: str) -> ZipFile | None:
        if self._archive is not None and self._archive_skin == skin:
            return self._archive
        if self._archive is not None:
            with suppress(Exception):
                self._archive.close()
            self._archive = None
            self._archive_skin = None
        zpath = paths.motion_dir() / f"{skin}.zip"
        if zpath.is_file():
            try:
                self._archive = ZipFile(zpath, "r")
                self._archive_skin = skin
                return self._archive
            except Exception:
                return None
        return None

    def close(self) -> None:
        self._stop_worker()
        if self._archive is not None:
            with suppress(Exception):
                self._archive.close()
        self._archive = None
        self._archive_skin = None
        self._frame = None
        self._pixmap = None

    def reset_view(self) -> None:
        self.camera_x = 0.0
        self.camera_y = 0.0
        self.camera_z = 1.0

    def set_skin(self, skin: str) -> None:
        if skin != self.skin:
            self.skin = skin
            self._pixmap_key = ()

    def trigger_head_pat(self, direction: float = 1.0) -> None:
        self._pat_at = self._clock
        self._pat_dir = -1.0 if direction < 0.0 else 1.0

    def trigger_ear_poke(self, side: float = -1.0) -> None:
        self._ear_at = self._clock
        self._ear_side = -1.0 if side < 0.0 else 1.0

    def trigger_cheek_poke(self, side: float = 1.0) -> None:
        self._pat_at = self._clock
        self._pat_dir = -1.0 if side < 0.0 else 1.0

    def trigger_hair_sway(self, direction: float = 1.0) -> None:
        self._hair_at = self._clock
        self._hair_dir = -1.0 if direction < 0.0 else 1.0

    def trigger_tail_flick(self) -> None:
        self._tail_at = self._clock

    def trigger_land(self, impact_speed: float) -> None:
        if impact_speed > 80.0:
            self._land_at = self._clock
            self._land_amp = _clamp(impact_speed / 950.0, 0.25, 1.0)

    def _interaction_uniforms(self):
        p = self._clock - self._pat_at
        ep = self._clock - self._ear_at
        hp = self._clock - self._hair_at
        q = self._clock - self._tail_at
        la = self._clock - self._land_at

        pet = _ease(p / 0.145) * (1.0 - _ease((p - 0.56) / 0.42)) if 0.0 <= p < 1.2 else 0.0
        tilt = self._pat_dir * pet * 0.068
        ear = 0.0
        if 0.0 <= p < 1.5:
            ear += math.sin(p * 20.0) * math.exp(-4.6 * p)
        if 0.0 <= ep < 1.5:
            ear += 1.3 * math.sin(ep * 24.0) * math.exp(-4.4 * ep)
        if 0.0 <= q < 1.5:
            ear += 0.8 * math.sin(q * 18.0) * math.exp(-5.0 * q)
        hair = self._hair_dir * math.sin(hp * 14.0) * math.exp(-3.6 * hp) if 0.0 <= hp < 1.4 else 0.0
        tail = 2.6 * math.sin(12.0 * q) * math.exp(-2.6 * q) if 0.0 <= q < 2.2 else 0.0
        land_squash = self._land_amp * math.sin(la * 16.0) * math.exp(-5.8 * la) if 0.0 <= la < 1.1 else 0.0

        if self.action in ("walk", "drag", "fall"):
            look_scale = 0.30
            seek_scale = 0.15
            seek_y_scale = 0.12
        else:
            look_scale = 1.0
            seek_scale = 0.45
            seek_y_scale = 0.35

        look = (self.camera_x * look_scale, self.camera_y * look_scale, self.camera_z)
        seek = (self.neck_x * seek_scale, self.neck_y * seek_y_scale)
        touch = (pet, tilt, ear, hair)
        posture_add = (0.0, 0.0, land_squash, 0.0)
        return look, seek, touch, tail, posture_add

    def _update_quality(self, ms: float) -> None:
        if ms <= 0:
            return
        self._ema_ms = ms if self._ema_ms <= 0 else (self._ema_ms * 0.85 + ms * 0.15)
        if self._ss == 2 and self._ema_ms > 20.0:
            self._slow_frames += 1
            self._fast_frames = 0
            if self._slow_frames >= 12:
                self._ss = 1
                self._slow_frames = 0
        elif self._ss == 1 and self._ema_ms < 10.0:
            self._fast_frames += 1
            self._slow_frames = 0
            if self._fast_frames >= 40:
                self._ss = 2
                self._fast_frames = 0

    def advance(
        self,
        action: str,
        dt: float,
        target: tuple[float, float] = (0.0, 0.0),
        view_target: tuple[float, float, float] = (0.0, 0.0, 1.0),
    ) -> bool:
        dt = max(0.0, min(float(dt), 0.1))
        self._clock += dt
        if action not in CLIPS:
            action = "calm"
        if self.action != action:
            self.action = action
            self.elapsed = 0.0
        elif not self.paused:
            self.elapsed += dt

        gain = _clamp(self.parallax_strength, 0.0, 1.0)
        tx, ty, tz = view_target
        k = min(1.0, dt * 8.0)
        self.camera_x += (tx * gain - self.camera_x) * k
        self.camera_y += (ty * gain - self.camera_y) * k
        self.camera_z += (tz - self.camera_z) * k
        self.neck_x += (target[0] - self.neck_x) * k
        self.neck_y += (target[1] - self.neck_y) * k
        return True

    def is_clip_finished(self) -> bool:
        if not self.action or self.action not in CLIPS:
            return False
        dur, _frames, loop = CLIPS[self.action]
        return (not loop) and self.elapsed >= dur

    def _poll_live(self, size: int, flip_x: bool) -> QImage | None:
        if not self._ensure_worker() or self._conn is None:
            return None
        # Collect any completed frame
        if self._inflight and self._conn.poll(0.0):
            try:
                reply = self._conn.recv()
                self._inflight = False
                if isinstance(reply, dict) and reply.get("ok") and reply.get("type") == "frame":
                    sz = int(reply["size"])
                    raw = reply["rgba"]
                    self._update_quality(float(reply.get("ms", 0.0)))
                    img = QImage(raw, sz, sz, sz * 4, QImage.Format.Format_RGBA8888).copy()
                    self._frame = img
            except Exception:
                self._worker_failed = True
                self._stop_worker()
                self.backend = "baked"
                return None

        # Dispatch next frame if idle
        if not self._inflight and self._conn is not None:
            look, seek, touch, tail, posture_add = self._interaction_uniforms()
            req = {
                "cmd": "render",
                "skin": self.skin,
                "action": self.action or "calm",
                "elapsed": self.elapsed,
                "size": int(size),
                "ss": self._ss,
                "look": look,
                "seek": seek,
                "touch": touch,
                "tail": tail,
                "posture_add": posture_add,
                "flip_x": bool(flip_x),
            }
            try:
                self._conn.send(req)
                self._inflight = True
                # For first frame wait briefly so there is zero blank flash
                if self._frame is None and self._conn.poll(2.5):
                    reply = self._conn.recv()
                    self._inflight = False
                    if isinstance(reply, dict) and reply.get("ok") and reply.get("type") == "frame":
                        sz = int(reply["size"])
                        self._frame = QImage(reply["rgba"], sz, sz, sz * 4, QImage.Format.Format_RGBA8888).copy()
            except Exception:
                self._worker_failed = True
                self._stop_worker()
                self.backend = "baked"
                return None
        return self._frame

    def _baked_frame(self, flip_x: bool) -> QImage | None:
        zf = self._ensure_archive(self.skin)
        if zf is None:
            return None
        action = self.action or "calm"
        dur, frames, loop = CLIPS.get(action, CLIPS["calm"])
        u = ((self.elapsed % dur) / dur) if loop else min(1.0, self.elapsed / max(0.001, dur))
        idx = min(frames - 1, int(u * frames))
        member = f"{action}/{idx:03d}.webp"
        try:
            raw = zf.read(member)
            with Image.open(io.BytesIO(raw)) as im:
                rgba = im.convert("RGBA")
                if flip_x:
                    rgba = rgba.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                data = rgba.tobytes()
                return QImage(data, rgba.width, rgba.height, rgba.width * 4, QImage.Format.Format_RGBA8888).copy()
        except Exception:
            return None

    def current_pixmap(self, size: int, dpr: float = 1.0, facing_right: bool = True) -> QPixmap | None:
        flip_x = (self.action == "walk") and (not facing_right)
        px_size = max(64, min(512, int(round(size * max(1.0, float(dpr))))))
        img = self._poll_live(px_size, flip_x)
        if img is None:
            self.backend = "baked"
            img = self._baked_frame(flip_x)
        if img is None:
            return None
        self.last_image = img
        pm = QPixmap.fromImage(
            img.scaled(px_size, px_size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            if img.width() != px_size
            else img
        )
        pm.setDevicePixelRatio(max(1.0, float(dpr)))
        return pm
