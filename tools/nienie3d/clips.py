"""Action clip definitions for Nienie 3D live engine."""
from __future__ import annotations

# action_name -> (duration_seconds, baked_frame_count_at_30fps, loop_bool)
CLIPS: dict[str, tuple[float, int, bool]] = {
    "calm": (3.2, 48, True),
    "butterfly": (4.8, 72, False),
    "wave": (2.4, 36, False),
    "happy": (2.4, 36, False),
    "walk": (1.2, 24, True),
    "drag": (1.8, 28, True),
    "fall": (1.2, 20, True),
    "sit": (3.0, 36, True),
    "sing": (3.2, 48, True),
    "sleep": (4.0, 40, True),
    "plushie": (3.2, 36, True),
    "heart": (2.6, 40, False),
    "dance": (2.4, 48, True),
    "stretch": (2.6, 38, False),
    "shy": (2.6, 38, False),
    "peek": (2.6, 36, False),
    "crazy": (2.2, 44, True),
}

BAKED_ACTIONS = tuple(CLIPS.keys())
STYLES = ("pajama", "jk")
