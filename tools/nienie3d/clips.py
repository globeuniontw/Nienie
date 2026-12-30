"""Action clip definitions for Nienie 3D live engine (full 30fps baked packs)."""
from __future__ import annotations

# action_name -> (duration_seconds, baked_frame_count_at_30fps, loop_bool)
CLIPS: dict[str, tuple[float, int, bool]] = {
    "calm": (3.2, 96, True),
    "butterfly": (4.8, 144, False),
    "wave": (2.4, 72, False),
    "happy": (2.4, 72, False),
    "walk": (0.64, 20, True),
    "drag": (1.8, 54, True),
    "fall": (1.2, 36, True),
    "sit": (3.0, 90, True),
    "sing": (3.2, 96, True),
    "sleep": (4.0, 120, True),
    "plushie": (3.2, 96, True),
    "heart": (2.6, 78, False),
    "dance": (2.4, 72, True),
    "stretch": (2.6, 78, False),
    "shy": (2.6, 78, False),
    "peek": (2.6, 78, False),
    "crazy": (2.2, 66, True),
}

BAKED_ACTIONS = tuple(CLIPS.keys())
STYLES = ("pajama", "jk")
