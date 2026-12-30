"""Local-only, opt-in webcam head-position tracker for naked-eye 3D parallax.

No video is recorded, stored, or uploaded, and no microphone is accessed.
Detection runs at ~10 Hz in a single background daemon thread on downsampled
grayscale frames, immediately releasing the camera when disabled, entering DND,
switching to Classic 2D, or exiting the application.
"""
from __future__ import annotations

import gzip
import json
import math
from pathlib import Path
import threading
import time

import numpy as np
from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtGui import QImage
from PyQt6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
)

import paths


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else hi if v > hi else v


class _HaarDetector:
    """Fast local face rectangle detector (OpenCV if present, NumPy fallback)."""

    def __init__(self) -> None:
        self._cv2 = None
        self._cascade = None
        self._layers = None
        try:
            import cv2  # type: ignore
            xml = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
            if xml.is_file():
                det = cv2.CascadeClassifier(str(xml))
                if not det.empty():
                    self._cv2 = cv2
                    self._cascade = det
        except Exception:
            self._cv2 = None
            self._cascade = None
        if self._cascade is None:
            self._load_numpy_cascade()

    @property
    def available(self) -> bool:
        return self._cascade is not None or self._layers is not None

    def _load_numpy_cascade(self) -> None:
        cascade_path = paths.bundle_root() / "assets" / "haarcascade_frontalface.json.gz"
        if not cascade_path.is_file():
            return
        try:
            self._layers = json.loads(gzip.decompress(cascade_path.read_bytes()).decode("utf8"))
        except Exception:
            self._layers = None

    def detect(self, gray: np.ndarray) -> tuple[float, float, float] | None:
        h, w = gray.shape[:2]
        if h < 24 or w < 24:
            return None
        if self._cascade is not None and self._cv2 is not None:
            faces = self._cascade.detectMultiScale(
                gray, scaleFactor=1.18, minNeighbors=4, minSize=(28, 28)
            )
            if len(faces) == 0:
                return None
            # Choose the largest detected face (closest viewer).
            x, y, fw, fh = max(faces, key=lambda r: r[2] * r[3])
            return ((x + fw * 0.5) / w, (y + fh * 0.5) / h, fw / w)
        if self._layers is None:
            return None
        return self._detect_numpy(gray)

    def _detect_numpy(self, gray: np.ndarray) -> tuple[float, float, float] | None:
        gh, gw = gray.shape
        ratio = gh / float(gw)
        candidates: list[tuple[float, float, float]] = []
        sw = min(140, int(128 / max(ratio, 0.4)))
        while sw >= 32 and round(sw * ratio) >= 26:
            sh = max(24, round(sw * ratio))
            ys = (np.arange(sh) * gh / sh).astype(np.int32)
            xs = (np.arange(sw) * gw / sw).astype(np.int32)
            small = gray[np.ix_(ys, xs)].astype(np.float64)
            ii = np.zeros((sh + 1, sw + 1), dtype=np.float64)
            qq = np.zeros((sh + 1, sw + 1), dtype=np.float64)
            ii[1:, 1:] = small.cumsum(axis=0).cumsum(axis=1)
            qq[1:, 1:] = (small * small).cumsum(axis=0).cumsum(axis=1)
            step = 4 if sw >= 96 else 3
            for y in range(0, sh - 24 + 1, step):
                for x in range(0, sw - 24 + 1, step):
                    mean = ii[y + 23, x + 23] - ii[y + 23, x + 1] - ii[y + 1, x + 23] + ii[y + 1, x + 1]
                    sq = qq[y + 23, x + 23] - qq[y + 23, x + 1] - qq[y + 1, x + 23] + qq[y + 1, x + 1]
                    stdev = math.sqrt(max(0.0, sq * 484.0 - mean * mean))
                    if stdev < 4200.0:
                        continue
                    passed = True
                    for limit, trees in self._layers:
                        score = 0.0
                        for thresh, low, high, rects in trees:
                            s = 0.0
                            for rx, ry, rw, rh, wt in rects:
                                s += wt * (
                                    ii[y + ry + rh, x + rx + rw]
                                    - ii[y + ry + rh, x + rx]
                                    - ii[y + ry, x + rx + rw]
                                    + ii[y + ry, x + rx]
                                )
                            score += low if s < thresh * stdev else high
                        if score < limit:
                            passed = False
                            break
                    if passed:
                        candidates.append(((x + 12.0) / sw, (y + 12.0) / sh, 24.0 / sw))
            sw = int(sw * 0.80)
        best = None
        rank = 1.5
        for ax, ay, az in candidates:
            sx = sy = sz = 0.0
            n = 0
            for bx, by, bz in candidates:
                if abs(ax - bx) < az * 0.35 and abs(ay - by) < az * 0.42 and abs(az - bz) < az * 0.45:
                    sx += bx
                    sy += by
                    sz += bz
                    n += 1
            if n >= 2 and n + az > rank:
                best = (sx / n, sy / n, sz / n)
                rank = n + az
        return best


def ask_webcam_consent(parent, config) -> bool:
    """Explicit bilingual local-only privacy consent dialog before accessing camera."""
    t = config.t
    dlg = QDialog(
        parent,
        Qt.WindowType.Dialog | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowCloseButtonHint,
    )
    dlg.setWindowTitle(t("鏡頭頭部追蹤", "镜头头部追踪"))
    dlg.setMinimumWidth(370)
    dlg.setStyleSheet("""
        QDialog { background: #fff9fc; color: #473557; }
        QLabel { font-size: 13px; color: #5b466f; background: transparent; }
        QLabel#title { font-size: 17px; font-weight: 700; color: #644492; }
        QPushButton { min-height: 22px; border-radius: 10px; padding: 6px 16px;
            background: #f1e9f8; color: #624484; font-size: 13px; font-weight: 600; }
        QPushButton:hover { background: #e7d9f5; }
        QPushButton#primary { background: #7854ad; color: #fff; }
        QPushButton#primary:hover { background: #946bc8; }
    """)
    layout = QVBoxLayout(dlg)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.setSpacing(12)
    title = QLabel(t("啟用本機頭部追蹤？", "启用本地头部追踪？"))
    title.setObjectName("title")
    layout.addWidget(title)
    body = QLabel(t(
        "正對鏡頭，輕輕左右上下移動頭部即可改變裸視 3D 視角。\n\n"
        "• 影像僅在本機即時計算臉部位置，不錄影、不存檔、不上傳。\n"
        "• 不會開啟或使用麥克風。\n"
        "• 關閉此選項、進入勿擾睡眠或退出程式時立即釋放鏡頭。",
        "正对镜头，轻轻左右上下移动头部即可改变裸视 3D 视角。\n\n"
        "• 影像仅在本地实时计算脸部位置，不录像、不存档、不上传。\n"
        "• 不会开启或使用麦克风。\n"
        "• 关闭此选项、进入勿扰睡眠或退出程序时立即释放镜头。",
    ))
    body.setWordWrap(True)
    layout.addWidget(body)
    row = QHBoxLayout()
    row.addStretch(1)
    cancel = QPushButton(t("取消", "取消"))
    cancel.clicked.connect(dlg.reject)
    allow = QPushButton(t("啟用鏡頭", "启用镜头"))
    allow.setObjectName("primary")
    allow.setDefault(True)
    allow.clicked.connect(dlg.accept)
    row.addWidget(cancel)
    row.addWidget(allow)
    layout.addLayout(row)
    return dlg.exec() == QDialog.DialogCode.Accepted


class HeadTracker(QObject):
    """QtMultimedia camera wrapper with bounded 1-frame async local detection."""

    position_updated = pyqtSignal(float, float, float)  # (tx, ty, focus_zoom)
    status_changed = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.active = False
        self._camera = None
        self._session = None
        self._sink = None
        self._detector = None
        self._worker: threading.Thread | None = None
        self._stop_evt = threading.Event()
        self._frame_evt = threading.Event()
        self._lock = threading.Lock()
        self._pending_gray: np.ndarray | None = None
        self._last_scan = 0.0
        self._neutral: tuple[float, float, float] | None = None
        self._last_pos: tuple[float, float, float] | None = None
        self._last_seen = 0.0
        self._smooth = (0.0, 0.0, 0.0)

    def start(self) -> bool:
        if self.active:
            return True
        if self._detector is None:
            self._detector = _HaarDetector()
        if not self._detector.available:
            self.failed.emit("detector_unavailable")
            return False
        try:
            from PyQt6.QtMultimedia import QCamera, QMediaCaptureSession, QMediaDevices, QVideoSink
            devices = QMediaDevices.videoInputs()
            if not devices:
                self.failed.emit("no_camera")
                return False
            camera = QCamera(devices[0], self)
            session = QMediaCaptureSession(self)
            sink = QVideoSink(self)
            session.setCamera(camera)
            session.setVideoSink(sink)
            sink.videoFrameChanged.connect(self._on_video_frame)
            camera.errorOccurred.connect(self._on_camera_error)
        except Exception:
            self.failed.emit("camera_init_failed")
            return False

        self._camera = camera
        self._session = session
        self._sink = sink
        self._neutral = None
        self._last_pos = None
        self._last_seen = 0.0
        self._smooth = (0.0, 0.0, 0.0)
        self._last_scan = 0.0
        self._stop_evt.clear()
        self._frame_evt.clear()
        with self._lock:
            self._pending_gray = None
        self._worker = threading.Thread(target=self._run_worker, daemon=True)
        self._worker.start()
        self.active = True
        self.status_changed.emit("searching")
        try:
            camera.start()
        except Exception:
            self.stop()
            self.failed.emit("camera_start_failed")
            return False
        return True

    def recenter(self) -> None:
        with self._lock:
            if self._last_pos is not None:
                self._neutral = self._last_pos
                self._smooth = (0.0, 0.0, 0.0)

    def stop(self) -> None:
        was_active = self.active
        self.active = False
        self._stop_evt.set()
        self._frame_evt.set()
        if self._sink is not None:
            try:
                self._sink.videoFrameChanged.disconnect(self._on_video_frame)
            except Exception:
                pass
        if self._camera is not None:
            try:
                self._camera.stop()
            except Exception:
                pass
            self._camera.deleteLater()
        if self._session is not None:
            self._session.setCamera(None)
            self._session.setVideoSink(None)
            self._session.deleteLater()
        if self._sink is not None:
            self._sink.deleteLater()
        self._camera = self._session = self._sink = None
        if self._worker is not None and self._worker.is_alive():
            self._worker.join(0.25)
        self._worker = None
        with self._lock:
            self._pending_gray = None
            self._neutral = None
            self._last_pos = None
            self._smooth = (0.0, 0.0, 0.0)
        if was_active:
            self.status_changed.emit("stopped")

    def _on_camera_error(self, *_args) -> None:
        self.stop()
        self.failed.emit("camera_error")

    def _on_video_frame(self, frame) -> None:
        if not self.active:
            return
        now = time.monotonic()
        if now - self._last_scan < 0.095:
            return
        if not frame.isValid():
            return
        try:
            img = frame.toImage()
        except Exception:
            return
        if img.isNull():
            return
        self._last_scan = now
        gray_img = img.scaled(
            200, 150,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.FastTransformation,
        ).convertToFormat(QImage.Format.Format_Grayscale8)
        w, h = gray_img.width(), gray_img.height()
        bpl = gray_img.bytesPerLine()
        ptr = gray_img.constBits()
        ptr.setsize(h * bpl)
        arr = np.frombuffer(ptr, dtype=np.uint8).reshape((h, bpl))[:, :w].copy()
        with self._lock:
            self._pending_gray = arr
        self._frame_evt.set()

    def _run_worker(self) -> None:
        while not self._stop_evt.is_set():
            self._frame_evt.wait(0.15)
            self._frame_evt.clear()
            if self._stop_evt.is_set():
                break
            with self._lock:
                gray = self._pending_gray
                self._pending_gray = None
            now = time.monotonic()
            if gray is not None and self._detector is not None:
                pos = self._detector.detect(gray)
                if pos is not None:
                    with self._lock:
                        if self._neutral is None:
                            self._neutral = pos
                            self.status_changed.emit("tracking")
                        self._last_pos = pos
                        self._last_seen = now
                        nx, ny, nz = self._neutral
                        raw_tx = _clamp((nx - pos[0]) * 5.2, -1.0, 1.0)
                        raw_ty = _clamp((pos[1] - ny) * 5.8, -1.0, 1.0)
                        raw_fz = _clamp((pos[2] - nz) * 0.50, -0.07, 0.09)
                        if abs(raw_tx) < 0.015:
                            raw_tx = 0.0
                        if abs(raw_ty) < 0.015:
                            raw_ty = 0.0
                        sx, sy, sz = self._smooth
                        self._smooth = (
                            sx + (raw_tx - sx) * 0.42,
                            sy + (raw_ty - sy) * 0.42,
                            sz + (raw_fz - sz) * 0.35,
                        )
                    self.position_updated.emit(*self._smooth)
                    continue
            # Smoothly decay back to center when face leaves frame (>0.9s).
            with self._lock:
                lost = self._last_seen > 0.0 and (now - self._last_seen) > 0.9
                if lost:
                    sx, sy, sz = self._smooth
                    self._smooth = (sx * 0.86, sy * 0.86, sz * 0.86)
                    if max(abs(self._smooth[0]), abs(self._smooth[1]), abs(self._smooth[2])) < 0.005:
                        self._smooth = (0.0, 0.0, 0.0)
                    emit = self._smooth
                else:
                    emit = None
            if emit is not None:
                self.position_updated.emit(*emit)
