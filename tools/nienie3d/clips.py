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
    "lounge": (3.6, 108, True),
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

# One shared order for the 3x3 atlases, live renderer, classic sprites and web player.
SHEETS = (
    ("idle/idle_01", "idle/idle_02", "idle/idle_03",
     "idle/idle_04", "special/wave", "special/happy",
     "special/heart", "special/shy", "special/stretch"),
    ("walk/walk_01", "walk/walk_02", "walk/walk_03",
     "walk/walk_04", "drag/drag_01", "drag/drag_02",
     "drag/drag_03", "fall/fall_01", "fall/fall_02"),
    ("lounge/lounge_01", "lounge/lounge_02", "special/plushie",
     "sing/sing_01", "sing/sing_02", "sing/sing_03",
     "sing/sing_04", "sleep/sleep_01", "sleep/sleep_02"),
    ("wave/wave_01", "wave/wave_02", "wave/wave_03",
     "dance/dance_01", "dance/dance_02", "dance/dance_03",
     "crazy/crazy_01", "crazy/crazy_02", "crazy/crazy_03"),
)


def _frame_paths() -> dict[str, tuple[str, ...]]:
    frames = {"sit": ["sit/sit_01.png", "sit/sit_02.png"]}
    for sheet in SHEETS:
        for name in sheet:
            group, leaf = name.split("/")
            state = f"special:{leaf}" if group == "special" else group
            frames.setdefault(state, []).append(name + ".png")
    return {key: tuple(paths) for key, paths in frames.items()}


STATE_FRAMES = _frame_paths()
