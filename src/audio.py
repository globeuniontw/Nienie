"""Plays NienieLullaby.wav while 捏捏yoo is in SING state, respecting volume & mute."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QObject, QUrl

try:
    from PyQt6.QtMultimedia import QSoundEffect
except Exception:
    QSoundEffect = None  # type: ignore[assignment]


class SingingAudioPlayer:
    def __init__(self, wav_path: Path, volume: float = 0.4, parent: QObject | None = None) -> None:
        self.wav_path = Path(wav_path)
        self._volume = max(0.0, min(1.0, float(volume)))
        self._playing_wanted = False
        self._effect = None
        if QSoundEffect is not None and self.wav_path.is_file():
            try:
                effect = QSoundEffect(parent)
                effect.setSource(QUrl.fromLocalFile(str(self.wav_path)))
                effect.setLoopCount(1)
                effect.setVolume(self._volume)
                self._effect = effect
            except Exception:
                self._effect = None

    @property
    def available(self) -> bool:
        return self._effect is not None

    def set_volume(self, volume: float) -> None:
        self._volume = max(0.0, min(1.0, float(volume)))
        if self._effect is None:
            return
        try:
            self._effect.setVolume(self._volume)
            if self._volume <= 0.001:
                self._effect.stop()
            elif self._playing_wanted and not self._effect.isPlaying():
                self._effect.play()
        except Exception:
            pass

    def sync_state(self, is_singing: bool) -> None:
        if self._playing_wanted == is_singing:
            return
        self._playing_wanted = bool(is_singing)
        if self._effect is None:
            return
        try:
            if is_singing and self._volume > 0.001:
                if not self._effect.isPlaying():
                    self._effect.play()
            else:
                if self._effect.isPlaying():
                    self._effect.stop()
        except Exception:
            pass

    def stop(self) -> None:
        self._playing_wanted = False
        if self._effect is not None:
            try:
                self._effect.stop()
            except Exception:
                pass
