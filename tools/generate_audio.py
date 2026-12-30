"""Synthesize an original ~21s music-box cat lullaby WAV (NienieLullaby.wav).

Pure NumPy + stdlib wave; cozy celesta/music-box bell harmonics fitting
捏捏yoo's late-night singing & sleep-aid stream vibe.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import wave

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_RATE = 44100


def _midi_to_hz(note: float) -> float:
    return 440.0 * (2.0 ** ((note - 69.0) / 12.0))


def _music_box_note(freq: float, dur: float, amp: float = 0.25) -> np.ndarray:
    n = int(round(dur * SAMPLE_RATE))
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    attack = 1.0 - np.exp(-t / 0.004)
    # Warm celesta / music-box overtone series
    sig = (
        1.00 * np.sin(2.0 * np.pi * freq * t) * np.exp(-t * 2.2)
        + 0.34 * np.sin(2.0 * np.pi * (freq * 2.0) * t) * np.exp(-t * 4.5)
        + 0.14 * np.sin(2.0 * np.pi * (freq * 3.0) * t) * np.exp(-t * 7.2)
        + 0.06 * np.sin(2.0 * np.pi * (freq * 4.01) * t) * np.exp(-t * 11.0)
    )
    # Gentle metallic tine click at attack
    sig += 0.04 * np.sin(2.0 * np.pi * (freq * 6.0) * t) * np.exp(-t * 45.0)
    return sig * attack * amp


def _pad_chord(freqs: list[float], dur: float, amp: float = 0.045) -> np.ndarray:
    n = int(round(dur * SAMPLE_RATE))
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    env = np.sin(np.pi * np.clip(t / dur, 0.0, 1.0)) ** 0.75
    out = np.zeros(n, dtype=np.float64)
    for f in freqs:
        out += np.sin(2.0 * np.pi * f * t) + 0.2 * np.sin(2.0 * np.pi * (f * 2.0) * t)
    return (out / max(1, len(freqs))) * env * amp


def _add(buf: np.ndarray, start_s: float, clip: np.ndarray) -> None:
    i0 = int(round(start_s * SAMPLE_RATE))
    if i0 >= len(buf):
        return
    i1 = min(len(buf), i0 + len(clip))
    buf[i0:i1] += clip[: i1 - i0]


def synthesize_lullaby(output_path: Path) -> Path:
    bpm = 104.0
    beat = 60.0 / bpm
    total_beats = 36.0  # ~20.8 seconds
    total_s = total_beats * beat + 1.2
    buf_l = np.zeros(int(round(total_s * SAMPLE_RATE)), dtype=np.float64)
    buf_r = np.zeros_like(buf_l)

    # Gentle F-major / D-minor anime music-box progression (cute, slightly dreamy cat lullaby)
    # Each tuple: (beat_pos, midi_note, duration_beats, velocity)
    melody = [
        # Bar 1 (Fmaj7)
        (0.0, 77, 1.2, 0.90), (1.0, 76, 0.8, 0.82), (1.5, 72, 1.0, 0.85), (2.5, 76, 0.8, 0.78),
        (3.0, 79, 1.5, 0.94),
        # Bar 2 (Em7 / Am7)
        (4.0, 76, 1.2, 0.88), (5.0, 74, 0.8, 0.80), (5.5, 72, 1.0, 0.84), (6.5, 69, 0.8, 0.78),
        (7.0, 72, 1.5, 0.92),
        # Bar 3 (Dm7)
        (8.0, 74, 1.0, 0.88), (9.0, 77, 1.0, 0.90), (10.0, 81, 1.4, 0.96), (11.0, 79, 0.9, 0.85),
        # Bar 4 (Cmaj7)
        (12.0, 76, 1.4, 0.90), (13.5, 74, 0.8, 0.78), (14.0, 72, 2.2, 0.92),
        # Bar 5 (Fmaj7 -> higher twinkle)
        (16.0, 81, 1.0, 0.92), (17.0, 84, 1.2, 0.96), (18.0, 83, 0.8, 0.86), (18.5, 79, 1.0, 0.86),
        (19.5, 81, 1.2, 0.90),
        # Bar 6 (G6 -> Am7)
        (20.0, 79, 1.0, 0.88), (21.0, 76, 1.0, 0.84), (22.0, 74, 1.2, 0.86), (23.0, 72, 1.0, 0.82),
        # Bar 7 (Dm7 -> G7)
        (24.0, 77, 1.0, 0.92), (25.0, 76, 0.8, 0.85), (25.5, 74, 0.9, 0.86), (26.5, 72, 0.9, 0.84),
        (27.0, 74, 1.4, 0.92),
        # Bar 8 (Resolution: Cmaj9 lullaby cadence)
        (28.0, 79, 1.2, 0.94), (29.0, 76, 1.0, 0.88), (30.0, 72, 2.0, 0.92),
        # Coda twinkle
        (32.0, 76, 0.7, 0.72), (32.5, 79, 0.7, 0.76), (33.0, 84, 2.6, 0.92),
    ]

    chords = [
        (0.0, [53, 57, 60, 64]),   # Fmaj7
        (4.0, [57, 60, 64, 67]),   # Am7
        (8.0, [50, 57, 60, 65]),   # Dm7
        (12.0, [48, 55, 59, 64]),  # Cmaj7
        (16.0, [53, 60, 64, 69]),  # Fmaj7
        (20.0, [55, 59, 62, 64]),  # G6
        (24.0, [50, 57, 60, 65]),  # Dm7
        (28.0, [48, 55, 59, 62]),  # Cmaj9
        (32.0, [48, 55, 60, 64]),  # C
    ]

    for b_pos, midi, d_beats, vel in melody:
        clip = _music_box_note(_midi_to_hz(midi), d_beats * beat + 0.8, amp=0.22 * vel)
        pan = 0.5 + 0.16 * np.sin(b_pos * 0.65)
        _add(buf_l, b_pos * beat, clip * (1.0 - pan * 0.5))
        _add(buf_r, b_pos * beat, clip * (0.5 + pan * 0.5))

    for b_pos, notes in chords:
        # Soft harp-like arpeggio
        for idx, midi in enumerate(notes):
            t0 = (b_pos + idx * 0.5) * beat
            arp = _music_box_note(_midi_to_hz(midi), 2.4 * beat, amp=0.075)
            pan = 0.28 + 0.14 * idx
            _add(buf_l, t0, arp * (1.0 - pan * 0.45))
            _add(buf_r, t0, arp * (0.55 + pan * 0.45))
        # Warm velvet pad underneath
        pad = _pad_chord([_midi_to_hz(m) for m in notes[:3]], 4.0 * beat + 0.4, amp=0.04)
        _add(buf_l, b_pos * beat, pad)
        _add(buf_r, b_pos * beat, pad)

    # Subtle stereo echo/reverb tail for dreamy late-night music-box feel
    delay = int(0.19 * SAMPLE_RATE)
    rev_l = np.zeros_like(buf_l)
    rev_r = np.zeros_like(buf_r)
    rev_l[delay:] = 0.20 * buf_r[:-delay]
    rev_r[delay:] = 0.20 * buf_l[:-delay]
    delay2 = int(0.37 * SAMPLE_RATE)
    rev_l[delay2:] += 0.10 * buf_l[:-delay2]
    rev_r[delay2:] += 0.10 * buf_r[:-delay2]
    buf_l += rev_l
    buf_r += rev_r

    # Smooth fade-in/out & normalize
    fade_in = int(0.04 * SAMPLE_RATE)
    fade_out = int(1.0 * SAMPLE_RATE)
    buf_l[:fade_in] *= np.linspace(0.0, 1.0, fade_in)
    buf_r[:fade_in] *= np.linspace(0.0, 1.0, fade_in)
    buf_l[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)
    buf_r[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)

    peak = max(1e-6, float(max(np.abs(buf_l).max(), np.abs(buf_r).max())))
    scale = 0.82 / peak
    stereo = np.stack([buf_l * scale, buf_r * scale], axis=1)
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype("<i2")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "assets" / "audio" / "NienieLullaby.wav")
    args = parser.parse_args()
    out = synthesize_lullaby(args.output)
    print(f"Generated audio: {out} ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
