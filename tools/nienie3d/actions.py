"""Procedural 60Hz pose & deformation solver for all 18 Nienie 3D actions."""
from __future__ import annotations

from dataclasses import dataclass
import math

from .clips import CLIPS


def _smoothstep(t: float) -> float:
    x = max(0.0, min(1.0, t))
    return x * x * (3.0 - 2.0 * x)


def _gesture(p: PoseParams, u: float, *keys: tuple[float, str, int]) -> None:
    """Hold inked poses between beats. Never dissolve two different silhouettes."""
    for start, state, idx in keys:
        if u < start:
            break
        p.sprite_state, p.frame_idx = state, idx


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
        p.tail_wag = 0.55 * math.sin(u * tau * 2.0)
        p.ear_wiggle = 0.42 * math.exp(-((u - 0.68) / 0.055) ** 2) * math.sin(64 * u)
        # Crisp discrete blink & fang expression (zero arm-pose cross-ghosting on jk idle_03)
        if 0.46 <= u < 0.51:
            p.frame_idx = 1
        elif 0.78 <= u < 0.92:
            p.frame_idx = 2
        else:
            p.frame_idx = 0
        p.next_frame_idx = p.frame_idx
        p.frame_blend = 0.0

    elif action == "butterfly":
        # Butterfly flutters in, hovers near her raised wave hand, then flies away
        _gesture(p, u, (0.12, "wave", 0), (0.23, "special:wave", 0),
                 (0.75, "wave", 1), (0.86, "wave", 0), (0.93, "idle", 0))
        p.breath = 0.5 + 0.5 * math.sin(u * tau * 2.0)
        p.bob_y = 0.012 * math.sin(u * tau * 2.0)
        p.head_tilt = -0.09 * math.sin(u * math.pi)
        p.head_yaw = -0.36 * math.sin(u * math.pi)
        p.ear_wiggle = 0.3 * math.sin(u * tau * 4.0)
        p.hair_sway = 0.03 * math.sin(u * tau * 1.5)
        p.tail_wag = 0.7 * math.sin(u * tau * 3.0)
        p.prop_kind = 1
        p.prop_phase = t * 14.0
        if u < 0.25:
            k = _smoothstep(u / 0.25)
            p.prop_x = -0.83 + k * 0.32
            p.prop_y = 0.62 - k * 0.47 + 0.06 * math.sin(t * 9.0) * (1.0 - k)
            p.prop_z = 0.18 + 0.08 * math.sin(t * 6.0)
            p.prop_alpha = min(1.0, u / 0.08)
        elif u < 0.75:
            k = (u - 0.25) / 0.50
            p.prop_x = -0.51 + 0.04 * math.sin(k * tau * 2.0)
            p.prop_y = 0.15 + 0.035 * math.sin(k * tau * 3.0)
            p.prop_z = 0.24
            p.prop_alpha = 1.0
        else:
            k = _smoothstep((u - 0.75) / 0.25)
            p.prop_x = -0.51 - k * 0.39
            p.prop_y = 0.15 + k * 0.60 + 0.05 * math.sin(t * 10.0) * k
            p.prop_z = 0.22 - k * 0.10
            p.prop_alpha = max(0.0, 1.0 - max(0.0, (k - 0.65) / 0.35))

    elif action == "wave":
        _gesture(p, u, (0.04, "wave", 0), (0.12, "special:wave", 0),
                 (0.20, "wave", 1), (0.31, "special:wave", 0), (0.40, "wave", 1),
                 (0.51, "special:wave", 0), (0.60, "wave", 1), (0.70, "wave", 2),
                 (0.87, "wave", 0), (0.95, "idle", 0))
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
        p.prop_x = 0.64 + 0.08 * math.sin(u * tau)
        p.prop_y = 0.42 + 0.38 * u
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

    elif action in ("sit", "lounge"):
        p.sprite_state = action
        p.frame_idx = int(0.55 < u < 0.76)
        p.breath = 0.5 + 0.5 * math.sin(u * tau)
        p.bob_y = 0.005 * math.sin(u * tau)
        p.head_tilt = 0.035 * math.sin(u * tau * 0.5)
        if action == "lounge":
            p.frame_idx = int(0.30 < u < 0.62)
            p.head_tilt = 0.045 * math.sin(u * tau)
            p.hair_sway = 0.02 * math.sin(u * tau - 0.6)

    elif action == "sing":
        p.sprite_state = "sing"
        idx = int((u * 4.0) % 4)
        p.frame_idx = idx
        p.next_frame_idx = idx
        p.frame_blend = 0.0
        beat = math.sin(u * tau * 2.0)
        p.bob_y = 0.026 * abs(beat)
        p.head_tilt = 0.08 * math.sin(u * tau)
        p.hair_sway = 0.055 * math.sin(u * tau * 2.0 - 0.6)
        p.tail_wag = 0.95 * math.sin(u * tau * 2.0)
        p.breath = 0.5 + 0.5 * math.sin(u * tau * 4.0)
        p.prop_kind = 3
        p.prop_x = 0.68 + 0.055 * math.cos(u * tau * 2.0)
        p.prop_y = 0.49 + 0.23 * math.sin(u * tau * 2.0)
        p.prop_z = 0.22
        p.prop_phase = u * tau * 3.0
        p.prop_alpha = 0.95

    elif action == "sleep":
        p.sprite_state = "sleep"
        p.frame_idx = int(0.35 < u < 0.72)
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
        p.prop_x = -0.61
        p.prop_y = 0.45 + 0.31 * u
        p.prop_z = 0.20
        p.prop_phase = t * 3.0
        p.prop_alpha = 0.65 * math.sin(u * math.pi)

    elif action == "heart":
        _gesture(p, u, (0.04, "special:happy", 0), (0.19, "special:heart", 0),
                 (0.86, "special:happy", 0), (0.96, "idle", 0))
        pulse = math.sin(u * tau * 2.0)
        p.bob_y = 0.032 * abs(pulse)
        p.squash_y = 1.0 + 0.055 * math.sin(u * tau * 4.0)
        p.squash_x = 1.0 / p.squash_y
        p.head_tilt = 0.05 * math.sin(u * tau)
        p.blush_boost = 0.42
        p.tail_wag = 1.3 * math.sin(u * tau * 4.0)
        p.prop_kind = 2
        rise = _smoothstep((u - 0.20) / 0.64)
        p.prop_x = 0.74 * _smoothstep(rise * 2.0)
        p.prop_y = -0.32 + 1.04 * rise ** 2
        p.prop_z = 0.30
        p.prop_phase = t * 7.0
        p.prop_alpha = _smoothstep((u - 0.19) / 0.1) * _smoothstep((0.94 - u) / 0.12)

    elif action == "dance":
        p.sprite_state = "dance"
        p.frame_idx = (0, 1, 2, 1)[int(u * 8) % 4]
        beat = u * tau * 4.0
        rock = math.cos(beat * 0.5 - 0.6)
        p.bob_y = 0.031 * math.sin(beat) ** 2
        p.shift_x = -0.036 * rock
        p.lean = -0.028 * rock
        p.head_tilt = 0.064 * rock
        p.hair_sway = 0.04 * math.sin(beat - 0.5)
        p.tail_wag = 0.95 * math.sin(beat)
        p.squash_y = 1.0 - 0.028 * math.cos(beat * 2.0)
        p.prop_kind = 3
        p.prop_x = 0.74 * (1 if rock >= 0 else -1)
        p.prop_y = 0.58 + 0.15 * math.sin(beat)
        p.prop_z = 0.24
        p.prop_phase = u * tau * 3.0
        p.prop_alpha = abs(rock)

    elif action == "stretch":
        _gesture(p, u, (0.08, "idle", 1), (0.19, "special:stretch", 0),
                 (0.79, "idle", 1), (0.91, "idle", 0))
        arc = math.sin(u * math.pi)
        p.squash_y = 1.0 + 0.034 * arc
        p.squash_x = 1.0 - 0.055 * arc
        p.bob_y = 0.025 * arc
        p.head_pitch = 0.24 * arc
        p.ear_wiggle = 0.5 * math.sin(u * tau * 3.0) * arc
        p.tail_wag = 0.8 * math.sin(u * tau * 2.0)

    elif action == "shy":
        _gesture(p, u, (0.07, "special:happy", 0), (0.17, "special:shy", 0),
                 (0.84, "special:happy", 0), (0.95, "idle", 0))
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
        p.sprite_state = "crazy"
        # Puff up, spring into the air twice, go dizzy, then settle on both feet.
        p.frame_idx = (0, 0, 1, 1, 0, 1, 1, 2, 2, 2, 1, 0)[int(u * 12)]
        frenzy = u * tau * 6.0
        airborne = p.frame_idx != 0
        p.bob_y = 0.035 * abs(math.sin(frenzy)) if airborne else 0.0
        p.shift_x = 0.025 * math.sin(u * tau * 3.0)
        p.shake_x = 0.010 * math.sin(u * tau * 18)
        p.shake_y = 0.008 * math.sin(u * tau * 15)
        p.head_tilt = 0.061 * math.sin(u * tau * 4)
        p.lean = 0.035 * math.cos(frenzy)
        p.hair_sway = 0.021 * math.sin(frenzy - 0.45)
        p.ear_wiggle = 0.44 * math.sin(frenzy * 2)
        p.tail_wag = math.sin(frenzy)
        p.squash_y = 1.0 - 0.035 * math.cos(frenzy * 2.0)
        p.tint_r = 1.06
        p.tint_g = 0.97
        p.tint_b = 0.97
        p.prop_kind = 4
        p.prop_x = 0.72 + 0.08 * math.cos(u * tau * 4)
        p.prop_y = 0.67 + 0.08 * math.sin(u * tau * 4)
        p.prop_z = 0.28
        p.prop_phase = u * tau * 6
        p.prop_alpha = 1.0

    p.next_frame_idx = p.frame_idx
    if action in ("walk", "sit", "lounge", "sleep", "plushie", "crazy", "dance"):
        p.tail_wag = 0.0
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
