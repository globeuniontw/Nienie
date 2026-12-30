"""Procedural 60Hz pose & deformation solver for all 17 Nienie 3D actions."""
from __future__ import annotations

from dataclasses import dataclass
import math

from .clips import CLIPS


def _smoothstep(t: float) -> float:
    x = max(0.0, min(1.0, t))
    return x * x * (3.0 - 2.0 * x)


def _cycle_frame(phase: float, count: int, blend_window: float = 0.28) -> tuple[int, int, float]:
    """Return (cur_idx, next_idx, smooth_blend) for silky frame interpolation."""
    if count <= 1:
        return 0, 0, 0.0
    pos = phase % count
    idx = int(pos)
    frac = pos - idx
    start = max(0.0, 1.0 - blend_window)
    blend = _smoothstep((frac - start) / max(1e-4, blend_window)) if frac > start else 0.0
    return idx, (idx + 1) % count, blend


@dataclass
class PoseParams:
    sprite_state: str
    frame_idx: int
    next_frame_idx: int = 0
    frame_blend: float = 0.0
    bob_y: float = 0.0          # vertical shift (fraction of height, +up)
    shift_x: float = 0.0        # horizontal shift (+right)
    head_tilt: float = 0.0      # roll angle in radians
    head_yaw: float = 0.0       # synthetic yaw turn [-1..1]
    head_pitch: float = 0.0     # synthetic pitch [-1..1]
    squash_x: float = 1.0
    squash_y: float = 1.0
    breath: float = 0.0
    hair_sway: float = 0.0
    ear_wiggle: float = 0.0
    tail_wag: float = 0.0
    shake_x: float = 0.0        # high-energy jitter for crazy mode
    shake_y: float = 0.0
    lean: float = 0.0
    flip_x: float = 0.0
    tint_r: float = 1.0
    tint_g: float = 1.0
    tint_b: float = 1.0
    prop_kind: int = 0          # 0=none, 1=butterfly, 2=heart, 3=sing sparkle, 4=crazy star, 5=sleep orb
    prop_x: float = 0.0
    prop_y: float = 0.0
    prop_z: float = 0.0
    prop_phase: float = 0.0
    prop_alpha: float = 0.0
    blush_boost: float = 0.0


def pose(action: str, elapsed: float) -> PoseParams:
    dur, _frames, loop = CLIPS.get(action, CLIPS["calm"])
    t = (elapsed % dur) if loop else min(elapsed, dur)
    u = t / max(0.001, dur)
    tau = math.tau
    p = PoseParams(sprite_state="idle", frame_idx=0)

    if action == "calm":
        p.breath = 0.5 + 0.5 * math.sin(u * tau)
        p.bob_y = 0.008 * math.sin(u * tau)
        p.head_tilt = 0.025 * math.sin(u * tau * 0.5)
        p.hair_sway = 0.020 * math.sin(u * tau - 0.6)
        p.tail_wag = 0.35 * math.sin(u * tau * 1.5)
        # Smooth blink around u = 0.44..0.54 and gentle fang tilt around u = 0.78..0.92
        if 0.44 < u < 0.54:
            p.frame_idx = 0
            p.next_frame_idx = 1
            p.frame_blend = math.sin(((u - 0.44) / 0.10) * math.pi)
        elif 0.78 < u < 0.92:
            p.frame_idx = 0
            p.next_frame_idx = 2
            p.frame_blend = math.sin(((u - 0.78) / 0.14) * math.pi)
        else:
            p.frame_idx = 0

    elif action == "butterfly":
        # Butterfly flutters in, hovers near her raised wave hand, then flies away
        p.sprite_state = "special:wave" if 0.20 < u < 0.80 else "idle"
        p.frame_idx = 0
        p.breath = 0.5 + 0.5 * math.sin(u * tau * 2.0)
        p.bob_y = 0.012 * math.sin(u * tau * 2.0)
        p.head_tilt = -0.09 * math.sin(u * math.pi)
        p.head_yaw = 0.32 * math.sin(u * math.pi)
        p.ear_wiggle = 0.3 * math.sin(u * tau * 4.0)
        p.hair_sway = 0.03 * math.sin(u * tau * 1.5)
        p.tail_wag = 0.7 * math.sin(u * tau * 3.0)
        p.prop_kind = 1
        p.prop_phase = t * 14.0
        if u < 0.25:
            k = _smoothstep(u / 0.25)
            p.prop_x = -0.78 + k * 0.46
            p.prop_y = 0.52 - k * 0.40 + 0.06 * math.sin(t * 9.0)
            p.prop_z = 0.18 + 0.08 * math.sin(t * 6.0)
            p.prop_alpha = min(1.0, u / 0.08)
        elif u < 0.75:
            k = (u - 0.25) / 0.50
            p.prop_x = -0.32 + 0.04 * math.sin(k * tau * 2.0)
            p.prop_y = 0.12 + 0.035 * math.sin(k * tau * 3.0)
            p.prop_z = 0.24
            p.prop_alpha = 1.0
        else:
            k = _smoothstep((u - 0.75) / 0.25)
            p.prop_x = -0.32 + k * 1.05
            p.prop_y = 0.12 + k * 0.58 + 0.05 * math.sin(t * 10.0)
            p.prop_z = 0.22 - k * 0.10
            p.prop_alpha = max(0.0, 1.0 - max(0.0, (k - 0.65) / 0.35))

    elif action == "wave":
        p.sprite_state = "special:wave"
        env = math.sin(u * math.pi)
        p.bob_y = 0.025 * abs(math.sin(u * tau * 2.0)) * env
        p.head_tilt = 0.07 * math.sin(u * tau * 2.5)
        p.hair_sway = 0.045 * math.sin(u * tau * 2.5 - 0.5)
        p.tail_wag = 0.9 * math.sin(u * tau * 3.5)
        p.ear_wiggle = 0.45 * math.sin(u * tau * 4.0)

    elif action == "happy":
        p.sprite_state = "special:happy"
        p.bob_y = 0.035 * abs(math.sin(u * tau * 2.0))
        p.squash_y = 1.0 + 0.045 * math.sin(u * tau * 4.0)
        p.squash_x = 1.0 / p.squash_y
        p.head_tilt = 0.06 * math.sin(u * tau * 2.0)
        p.tail_wag = 1.2 * math.sin(u * tau * 4.0)
        p.blush_boost = 0.32
        p.prop_kind = 2
        p.prop_x = 0.28 * math.sin(u * tau)
        p.prop_y = 0.32 + 0.12 * u
        p.prop_z = 0.22
        p.prop_phase = t * 5.0
        p.prop_alpha = math.sin(u * math.pi)

    elif action == "walk":
        p.sprite_state = "walk"
        idx = int((u * 4.0) % 4)
        p.frame_idx = idx
        p.next_frame_idx = idx
        p.frame_blend = 0.0
        p.bob_y = 0.016 * (math.sin(u * tau) ** 2)
        p.lean = 0.016
        p.head_tilt = 0.015 * math.sin(u * tau)
        p.hair_sway = 0.018 * math.sin(u * tau - 0.6)
        p.tail_wag = 0.55 * math.sin(u * tau * 2.0)
        p.squash_y = 1.0
        p.squash_x = 1.0

    elif action == "drag":
        p.sprite_state = "drag"
        idx = int((u * 3.0) % 3)
        p.frame_idx = idx
        p.next_frame_idx = idx
        p.frame_blend = 0.0
        p.lean = 0.08 * math.sin(u * tau * 2.0)
        p.head_tilt = 0.07 * math.sin(u * tau * 2.0 - 0.4)
        p.hair_sway = 0.08 * math.sin(u * tau * 3.0)
        p.ear_wiggle = 0.45 * math.sin(u * tau * 5.0)
        p.squash_y = 1.03
        p.squash_x = 0.97

    elif action == "fall":
        p.sprite_state = "fall"
        idx = int((u * 2.0) % 2)
        p.frame_idx = idx
        p.next_frame_idx = idx
        p.frame_blend = 0.0
        p.squash_y = 1.03 + 0.01 * math.sin(u * tau * 4.0)
        p.squash_x = 0.97
        p.hair_sway = 0.08 * math.sin(u * tau * 5.0)
        p.head_pitch = -0.20

    elif action == "sit":
        p.sprite_state = "sit"
        if 0.55 < u < 0.85:
            p.frame_idx = 0
            p.next_frame_idx = 1
            p.frame_blend = math.sin(((u - 0.55) / 0.30) * math.pi)
        else:
            p.frame_idx = 0
        p.breath = 0.5 + 0.5 * math.sin(u * tau)
        p.bob_y = 0.005 * math.sin(u * tau)
        p.head_tilt = 0.035 * math.sin(u * tau * 0.5)
        p.tail_wag = 0.4 * math.sin(u * tau)

    elif action == "sing":
        p.sprite_state = "sing"
        p.frame_idx, p.next_frame_idx, p.frame_blend = _cycle_frame(u * 4.0, 4, 0.32)
        beat = math.sin(u * tau * 2.0)
        p.bob_y = 0.026 * abs(beat)
        p.head_tilt = 0.08 * math.sin(u * tau)
        p.hair_sway = 0.055 * math.sin(u * tau * 2.0 - 0.6)
        p.tail_wag = 0.95 * math.sin(u * tau * 2.0)
        p.breath = 0.5 + 0.5 * math.sin(u * tau * 4.0)
        p.prop_kind = 3
        p.prop_x = 0.34 * math.cos(u * tau * 1.5)
        p.prop_y = 0.25 + 0.16 * math.sin(u * tau * 2.0)
        p.prop_z = 0.22
        p.prop_phase = t * 6.0
        p.prop_alpha = 0.95

    elif action == "sleep":
        p.sprite_state = "sleep"
        p.frame_idx = 0
        p.next_frame_idx = 1
        p.frame_blend = 0.5 - 0.5 * math.cos(u * tau)
        breathe = math.sin(u * tau)
        p.breath = 0.5 + 0.5 * breathe
        p.squash_y = 1.0 + 0.022 * breathe
        p.squash_x = 1.0 - 0.01 * breathe
        p.tint_r = 0.94
        p.tint_g = 0.94
        p.tint_b = 1.03
        p.prop_kind = 5
        p.prop_x = 0.26
        p.prop_y = 0.20 + 0.24 * u
        p.prop_z = 0.22
        p.prop_phase = t * 2.2
        p.prop_alpha = math.sin(u * math.pi) * 0.85

    elif action == "plushie":
        p.sprite_state = "special:plushie"
        sway = math.sin(u * tau)
        p.bob_y = 0.010 * abs(sway)
        p.head_tilt = 0.055 * sway
        p.hair_sway = 0.03 * math.sin(u * tau - 0.5)
        p.tail_wag = 0.65 * math.sin(u * tau * 2.0)
        p.squash_y = 1.0 + 0.018 * math.sin(u * tau * 2.0)
        p.blush_boost = 0.18
        p.prop_kind = 2
        p.prop_x = -0.30
        p.prop_y = 0.26 + 0.10 * u
        p.prop_z = 0.20
        p.prop_phase = t * 3.0
        p.prop_alpha = 0.65 * math.sin(u * math.pi)

    elif action == "heart":
        p.sprite_state = "special:happy"
        pulse = math.sin(u * tau * 2.0)
        p.bob_y = 0.032 * abs(pulse)
        p.squash_y = 1.0 + 0.055 * math.sin(u * tau * 4.0)
        p.squash_x = 1.0 / p.squash_y
        p.head_tilt = 0.05 * math.sin(u * tau)
        p.blush_boost = 0.42
        p.tail_wag = 1.3 * math.sin(u * tau * 4.0)
        p.prop_kind = 2
        p.prop_x = 0.0
        p.prop_y = 0.34 + 0.10 * math.sin(u * math.pi)
        p.prop_z = 0.30
        p.prop_phase = t * 7.0
        p.prop_alpha = math.sin(u * math.pi)

    elif action == "dance":
        p.sprite_state = "special:wave" if (int(u * 4) % 2 == 0) else "idle"
        p.frame_idx = 2 if (int(u * 4) % 2 == 1) else 0
        beat = u * tau * 3.0
        p.bob_y = 0.045 * abs(math.sin(beat))
        p.shift_x = 0.045 * math.sin(beat * 0.5)
        p.lean = 0.095 * math.sin(beat * 0.5)
        p.head_tilt = -0.10 * math.sin(beat * 0.5)
        p.hair_sway = 0.10 * math.sin(beat - 0.5)
        p.tail_wag = 1.45 * math.sin(beat)
        p.squash_y = 1.0 + 0.05 * math.cos(beat * 2.0)
        p.squash_x = 1.0 / p.squash_y
        p.prop_kind = 3
        p.prop_x = 0.38 * math.sin(beat)
        p.prop_y = 0.28 + 0.10 * math.cos(beat * 2.0)
        p.prop_z = 0.24
        p.prop_phase = t * 8.0
        p.prop_alpha = 0.9

    elif action == "stretch":
        p.sprite_state = "special:wave" if u < 0.72 else "idle"
        p.frame_idx = 1 if (0.20 < u < 0.75) else 0
        arc = math.sin(u * math.pi)
        p.squash_y = 1.0 + 0.095 * arc
        p.squash_x = 1.0 - 0.055 * arc
        p.bob_y = 0.025 * arc
        p.head_pitch = 0.24 * arc
        p.ear_wiggle = 0.5 * math.sin(u * tau * 3.0) * arc
        p.tail_wag = 0.8 * math.sin(u * tau * 2.0)

    elif action == "shy":
        p.sprite_state = "special:happy"
        wobble = math.sin(u * tau * 3.0)
        p.bob_y = -0.015 * math.sin(u * math.pi)
        p.head_tilt = 0.11 * math.sin(u * math.pi)
        p.head_yaw = -0.25 * math.sin(u * math.pi)
        p.shake_x = 0.008 * wobble * math.sin(u * math.pi)
        p.squash_y = 0.96
        p.squash_x = 1.03
        p.blush_boost = 0.55
        p.ear_wiggle = 0.7 * abs(wobble)
        p.tint_r = 1.05
        p.tint_g = 0.95
        p.tint_b = 0.99

    elif action == "peek":
        p.sprite_state = "idle"
        # Iconic playful head tilt + half-lidded deadpan / fang peek
        p.frame_idx = 3 if (0.30 < u < 0.72) else 2
        arc = math.sin(u * math.pi)
        p.head_tilt = 0.16 * arc
        p.head_yaw = 0.28 * arc
        p.lean = 0.08 * arc
        p.bob_y = 0.012 * arc
        p.hair_sway = 0.06 * arc
        p.ear_wiggle = 0.55 * math.sin(u * tau * 3.0)

    elif action == "crazy":
        # 小猫发疯!! Chaotic high-energy bounce, wiggle, rage/lightning stars!
        seq = ("drag", "idle", "fall", "special:happy")
        idx = int(u * 10.0) % len(seq)
        p.sprite_state = seq[idx]
        p.frame_idx = 3 if p.sprite_state == "idle" else (idx % 2)
        p.next_frame_idx = p.frame_idx
        p.frame_blend = 0.0
        frenzy = u * tau * 7.0
        p.bob_y = 0.068 * abs(math.sin(frenzy))
        p.shift_x = 0.042 * math.sin(frenzy * 0.8)
        p.shake_x = 0.018 * math.sin(t * 58.0)
        p.shake_y = 0.014 * math.cos(t * 64.0)
        p.head_tilt = 0.18 * math.sin(frenzy * 0.9)
        p.lean = 0.12 * math.cos(frenzy * 0.7)
        p.hair_sway = 0.16 * math.sin(frenzy * 1.2)
        p.ear_wiggle = 1.15 * math.sin(t * 42.0)
        p.tail_wag = 1.8 * math.sin(t * 28.0)
        p.squash_y = 1.0 + 0.11 * math.sin(frenzy * 1.5)
        p.squash_x = 1.0 / p.squash_y
        p.blush_boost = 0.35
        p.tint_r = 1.06
        p.tint_g = 0.97
        p.tint_b = 0.97
        p.prop_kind = 4
        p.prop_x = 0.62 + 0.08 * math.cos(t * 10.0)
        p.prop_y = 0.62 + 0.08 * math.sin(t * 12.0)
        p.prop_z = 0.28
        p.prop_phase = t * 18.0
        p.prop_alpha = 1.0

    # Gentle safety clamps so animations stay crisp and never rubber-warp the character.
    p.squash_y = max(0.96, min(1.04, p.squash_y))
    p.squash_x = 1.0 / p.squash_y
    p.bob_y = max(-0.012, min(0.036, p.bob_y))
    p.head_tilt = max(-0.085, min(0.085, p.head_tilt))
    p.lean = max(-0.035, min(0.035, p.lean))
    p.hair_sway = max(-0.04, min(0.04, p.hair_sway))
    p.ear_wiggle = max(-0.45, min(0.45, p.ear_wiggle))
    p.shake_x = max(-0.012, min(0.012, p.shake_x))
    p.shake_y = max(-0.012, min(0.012, p.shake_y))
    # Preserve exact original sprite colors (no pink/blue/red wash across actions).
    p.tint_r = 1.0
    p.tint_g = 1.0
    p.tint_b = 1.0
    p.blush_boost = 0.0
    return p
