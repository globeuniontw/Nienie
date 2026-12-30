"""Sprite frame loader, day/night appearance resolver, HiDPI scaling, mirroring, and particles."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import importlib.util
import math
from pathlib import Path
import random
import sys

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPixmap, QTransform

import paths

PALETTES = ("pajama", "jk")
STATES = ("idle", "walk", "drag", "fall", "sit", "sing", "sleep")
SPECIAL = ("plushie", "wave", "happy")
MIRROR_STATES = frozenset({"walk"})


def resolve_appearance(mode: str, now_dt: datetime | None = None) -> str:
    if mode in PALETTES:
        return mode
    moment = now_dt or datetime.now()
    if mode == "rotate":
        return PALETTES[(moment.minute // 5) % len(PALETTES)]
    # Auto matches 捏捏yoo's real stream schedule:
    # 21:20 - 07:20 -> pajama (晚间唱歌哄睡小猫); 07:20 - 21:20 -> jk (白天水手服小猫)
    mins = moment.hour * 60 + moment.minute
    if mins >= 21 * 60 + 20 or mins < 7 * 60 + 20:
        return "pajama"
    return "jk"


def mirror_image(image: QImage) -> QImage:
    return image.transformed(QTransform().scale(-1, 1), Qt.TransformationMode.SmoothTransformation)


def ensure_sprites_exist(sprites_root: Path) -> int:
    sprites_root = Path(sprites_root)
    idle_dir = sprites_root / "idle"
    if idle_dir.is_dir() and any(idle_dir.glob("*.png")):
        return 0
    target = paths.writable_sprites_dir() if paths.is_frozen() else sprites_root
    if (target / "idle").is_dir() and any((target / "idle").glob("*.png")):
        return 0
    gen_script = paths.bundle_root() / "tools" / "generate_placeholder_sprites.py"
    if not gen_script.is_file():
        return 0
    spec = importlib.util.spec_from_file_location("generate_placeholder_sprites", gen_script)
    if spec is None or spec.loader is None:
        return 0
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return int(module.generate(target))


@dataclass
class _Particle:
    x: float
    y: float
    vx: float
    vy: float
    age: float
    lifetime: float
    glyph: str
    color: str
    phase: float
    size_ratio: float


class NoteParticleSystem:
    GLYPHS = ("♪", "♫", "♬")
    COLORS = ("#A65392", "#E25A90", "#6FAEE8", "#D46CA8")
    SKIN_MOTIFS = {
        "pajama": (("🐾", "✿", "✦"), ("#FF7EAA", "#F25A7E", "#FFB4CE")),
        "jk": (("✦", "✧", "♪"), ("#7AC8F0", "#B084E8", "#FF8EB8")),
    }
    SPARKLE_COLORS = {
        "pajama": ("#FF8EB6", "#FFD26E", "#FF6B9C"),
        "jk": ("#7CD0FF", "#B89CFF", "#FF92C0"),
    }

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self.particles: list[_Particle] = []
        self._spawn_timer: float = 0.0

    def spawn_burst(
        self,
        kind: str,
        x: float = 0.5,
        y: float = 0.36,
        skin: str = "pajama",
        count: int = 5,
        glyph: str | None = None,
    ) -> None:
        count = max(1, min(int(count), 12))
        if kind == "heart":
            glyphs, colors = ("♥", "♡"), ("#FF6B9C", "#FF8EB6", "#E85D88")
        elif kind == "crazy":
            glyphs, colors = ("⚡", "💢", "✦", "🐾"), ("#FF4D6A", "#FF9F33", "#E83E8C")
        elif kind == "treat":
            glyphs = (glyph,) if glyph else ("🐟", "🍰", "🍡", "♥")
            colors = ("#FF82B2", "#F5B85B", "#7AC8F0")
        elif kind == "zzz":
            glyphs, colors = ("z", "Z"), ("#9E82CE", "#7CA8E8", "#B89CE0")
        elif kind == "skin":
            glyphs, colors = self.SKIN_MOTIFS.get(skin, self.SKIN_MOTIFS["pajama"])
        else:
            glyphs, colors = ("✦", "✧"), self.SPARKLE_COLORS.get(skin, self.SPARKLE_COLORS["pajama"])
        for _ in range(count):
            if len(self.particles) >= 26:
                self.particles.pop(0)
            spread = 0.06 if kind == "zzz" else 0.18
            vy_lo, vy_hi = (-0.16, -0.10) if kind == "zzz" else (-0.30, -0.14)
            self.particles.append(
                _Particle(
                    x=max(0.1, min(0.9, x + self.rng.uniform(-spread, spread))),
                    y=max(0.1, min(0.9, y + self.rng.uniform(-0.08, 0.08))),
                    vx=self.rng.uniform(-0.10, 0.10) if kind != "zzz" else self.rng.uniform(0.02, 0.06),
                    vy=self.rng.uniform(vy_lo, vy_hi),
                    age=0.0,
                    lifetime=self.rng.uniform(1.0, 1.85),
                    glyph=self.rng.choice(glyphs),
                    color=self.rng.choice(colors),
                    phase=self.rng.uniform(0.0, math.tau),
                    size_ratio=self.rng.uniform(0.072, 0.108),
                )
            )

    def update(self, dt: float, active: bool) -> bool:
        dt = max(0.0, min(float(dt), 0.05))
        changed = False
        if active:
            self._spawn_timer -= dt
            if self._spawn_timer <= 0.0 and len(self.particles) < 8:
                side = self.rng.choice((-1.0, 1.0))
                self.particles.append(
                    _Particle(
                        x=0.5 + side * self.rng.uniform(0.24, 0.36),
                        y=self.rng.uniform(0.32, 0.56),
                        vx=side * self.rng.uniform(0.015, 0.04),
                        vy=-self.rng.uniform(0.12, 0.20),
                        age=0.0,
                        lifetime=self.rng.uniform(1.6, 2.2),
                        glyph=self.rng.choice(self.GLYPHS),
                        color=self.rng.choice(self.COLORS),
                        phase=self.rng.uniform(0.0, math.tau),
                        size_ratio=self.rng.uniform(0.072, 0.098),
                    )
                )
                self._spawn_timer = self.rng.uniform(0.38, 0.65)
                changed = True
        alive: list[_Particle] = []
        for pt in self.particles:
            pt.age += dt
            if pt.age < pt.lifetime:
                pt.x += (pt.vx + 0.03 * math.sin(pt.age * 4.5 + pt.phase)) * dt
                pt.y += pt.vy * dt
                alive.append(pt)
                changed = True
        self.particles = alive
        return changed

    def paint(self, painter: QPainter, width: int, height: int) -> None:
        if not self.particles:
            return
        painter.save()
        for pt in self.particles:
            u = pt.age / max(0.001, pt.lifetime)
            alpha = int(255 * (1.0 - max(0.0, (u - 0.55) / 0.45)))
            col = QColor(pt.color)
            col.setAlpha(max(0, min(255, alpha)))
            font = QFont()
            font.setFamilies(["Segoe UI Emoji", "Microsoft JhengHei UI", "Segoe UI Symbol"])
            font.setPixelSize(max(12, int(round(min(width, height) * pt.size_ratio))))
            painter.setFont(font)
            painter.setPen(col)
            painter.drawText(QPointF(pt.x * width, pt.y * height), pt.glyph)
        painter.restore()


class SpriteAnimator:
    def __init__(
        self,
        sprites_root: Path,
        animation_fps: dict[str, float] | None = None,
        appearance_mode: str = "auto",
    ) -> None:
        self.sprites_root = Path(sprites_root)
        self.animation_fps = dict(animation_fps or {})
        self.appearance_mode = appearance_mode
        self.current_skin = resolve_appearance(appearance_mode)
        self._images: dict[str, dict[str, list[QImage]]] = {}
        self._pixmaps: dict[tuple[str, str, int, bool, int, int], QPixmap] = {}
        self._state = "idle"
        self._frame_time = 0.0
        self._frame_index = 0
        self.reload()

    def reload(self) -> None:
        self._images.clear()
        self._pixmaps.clear()
        for skin in PALETTES:
            base = self.sprites_root if skin == "pajama" else (self.sprites_root / skin)
            skin_map: dict[str, list[QImage]] = {}
            for state in STATES:
                folder = base / state
                imgs: list[QImage] = []
                if folder.is_dir():
                    for png in sorted(folder.glob("*.png")):
                        im = QImage(str(png))
                        if not im.isNull():
                            imgs.append(im.convertToFormat(QImage.Format.Format_ARGB32))
                skin_map[state] = imgs
            spec_dir = base / "special"
            for name in SPECIAL:
                p = spec_dir / f"{name}.png"
                if p.is_file():
                    im = QImage(str(p))
                    if not im.isNull():
                        skin_map[name] = [im.convertToFormat(QImage.Format.Format_ARGB32)]
            if not skin_map.get("idle"):
                skin_map["idle"] = [self._fallback_blank()]
            self._images[skin] = skin_map

    def _fallback_blank(self) -> QImage:
        im = QImage(256, 256, QImage.Format.Format_ARGB32)
        im.fill(Qt.GlobalColor.transparent)
        return im

    def set_appearance_mode(self, mode: str, now_dt: datetime | None = None) -> bool:
        self.appearance_mode = mode
        return self.sync_appearance(now_dt)

    def sync_appearance(self, now_dt: datetime | None = None) -> bool:
        target = resolve_appearance(self.appearance_mode, now_dt)
        if target != self.current_skin:
            self.current_skin = target
            self._pixmaps.clear()
            return True
        return False

    def set_state(self, state_key: str) -> None:
        if state_key != self._state:
            self._state = state_key
            self._frame_time = 0.0
            self._frame_index = 0
            self._frame_frac = 0.0

    def advance(self, dt: float) -> None:
        dt = max(0.0, float(dt))
        self._elapsed = getattr(self, "_elapsed", 0.0) + dt
        if self._state == "crazy":
            fps = 10.0
            frames = self._frames_for("crazy")
        else:
            fps = float(self.animation_fps.get(self._state, 4.5))
            frames = self._frames_for(self._state)
        if len(frames) <= 1 or fps <= 0.0:
            self._frame_frac = 0.0
            return
        self._frame_time += dt
        period = 1.0 / fps
        if self._frame_time >= period:
            steps = int(self._frame_time // period)
            self._frame_time -= steps * period
            self._frame_index = (self._frame_index + steps) % len(frames)
        self._frame_frac = max(0.0, min(1.0, self._frame_time / period))

    def _base_pixmap(self, state_key: str, idx: int, mirror: bool, px_size: int) -> QPixmap:
        cache_key = (self.current_skin, state_key, idx, mirror, px_size)
        cached = self._pixmaps.get(cache_key)
        if cached is not None:
            return cached
        frames = self._frames_for(state_key)
        img = frames[idx % len(frames)]
        if mirror:
            img = mirror_image(img)
        scaled = img.scaled(px_size, px_size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        pm = QPixmap.fromImage(scaled)
        if len(self._pixmaps) > 256:
            self._pixmaps.clear()
        self._pixmaps[cache_key] = pm
        return pm

    def _frames_for(self, key: str) -> list[QImage]:
        skin_map = self._images.get(self.current_skin) or self._images.get("pajama") or {}
        if key == "crazy":
            out: list[QImage] = []
            for k in ("drag", "fall", "idle", "happy"):
                f = skin_map.get(k) or []
                if f:
                    out.append(f[-1] if k == "idle" and len(f) >= 4 else f[0])
            return out or skin_map.get("idle", [self._fallback_blank()])
        frames = skin_map.get(key)
        if frames:
            return frames
        return skin_map.get("idle", [self._fallback_blank()])

    def current_pixmap(self, state_key: str, facing_right: bool, size: int, dpr: float = 1.0) -> QPixmap:
        self.set_state(state_key)
        frames = self._frames_for(state_key)
        n = len(frames)
        idx = self._frame_index % n
        nxt = (idx + 1) % n
        mirror = (state_key in MIRROR_STATES) and (not facing_right)
        px_size = max(32, int(round(size * max(1.0, float(dpr)))))
        pm0 = self._base_pixmap(state_key, idx, mirror, px_size)

        # Smooth 60fps continuous motion + subtle frame crossfade during last 26% of each frame
        t = getattr(self, "_elapsed", 0.0)
        frac = getattr(self, "_frame_frac", 0.0)
        blend = 0.0
        if n > 1 and frac > 0.74:
            u = (frac - 0.74) / 0.26
            blend = u * u * (3.0 - 2.0 * u)

        bob_y = 0.0
        shift_x = 0.0
        rot_deg = 0.0
        sx = 1.0
        sy = 1.0
        if state_key == "walk":
            bob_y = -0.024 * px_size * abs(math.sin(t * 10.5))
            rot_deg = 2.0 * math.sin(t * 5.25)
        elif state_key in ("idle", "sit", "plushie"):
            sy = 1.0 + 0.012 * math.sin(t * 2.4)
            sx = 1.0 / sy
        elif state_key in ("sing", "dance"):
            bob_y = -0.022 * px_size * abs(math.sin(t * 7.0))
            rot_deg = 2.6 * math.sin(t * 3.5)
        elif state_key == "drag":
            rot_deg = 4.0 * math.sin(t * 5.5)
        elif state_key == "sleep":
            sy = 1.0 + 0.016 * math.sin(t * 1.6)
            sx = 1.0 / sy
        elif state_key == "crazy":
            bob_y = -0.030 * px_size * abs(math.sin(t * 16.0))
            shift_x = 0.012 * px_size * math.sin(t * 28.0)
            rot_deg = 4.2 * math.sin(t * 14.0)

        out = QPixmap(px_size, px_size)
        out.fill(Qt.GlobalColor.transparent)
        p = QPainter(out)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.translate(px_size * 0.5 + shift_x, px_size + bob_y)
        p.rotate(rot_deg)
        p.scale(sx, sy)
        p.translate(-px_size * 0.5, -px_size)
        if blend > 0.005:
            pm1 = self._base_pixmap(state_key, nxt, mirror, px_size)
            p.setOpacity(1.0 - blend)
            p.drawPixmap(0, 0, pm0)
            p.setOpacity(blend)
            p.drawPixmap(0, 0, pm1)
        else:
            p.drawPixmap(0, 0, pm0)
        p.end()
        out.setDevicePixelRatio(max(1.0, float(dpr)))
        return out
