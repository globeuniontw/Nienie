"""Transparent frameless desktop pet window for 捏捏yoo (Nienie)."""
from __future__ import annotations

from datetime import datetime
import math
from pathlib import Path
import random
import time

from PyQt6.QtCore import QPoint, QPointF, QRect, Qt, QTimer, QUrl
from PyQt6.QtGui import (
    QColor,
    QCursor,
    QDesktopServices,
    QGuiApplication,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QWheelEvent,
)
from PyQt6.QtWidgets import QFileDialog, QMenu, QWidget

from animator import NoteParticleSystem, SpriteAnimator, resolve_appearance
from audio import SingingAudioPlayer
import autostart
from bubble import SpeechBubble
from config_store import ConfigStore
from head_tracker import HeadTracker, ask_webcam_consent
from motion import MotionPlayer
import paths
from physics import DragVelocityTracker, PhysicsEngine, ScreenBounds
from pomodoro import PomodoroTimer
from state_machine import PetState, PetStateMachine
from tray_menu import build_pet_menu
import ui_lines
from updater import UpdateController
import window_ledges

TREAT_GLYPHS = {
    "fish": ("🐟", "哇！小鱼干！捏捏最爱你啦 yoo～", "哇！小魚乾！捏捏最愛你啦 yoo～"),
    "cake": ("🍰", "草莓蛋糕好甜！第一口分你～", "草莓蛋糕好甜！第一口分你～"),
    "catstrip": ("🍡", "喵呜～猫条是宇宙第一美味！", "喵嗚～貓條是宇宙第一美味！"),
    "milk": ("🥛", "咕嘟咕嘟～喝完牛奶准备唱歌哄睡啦♪", "咕嘟咕嘟～喝完牛奶準備唱歌哄睡啦♪"),
}


class PetWindow(QWidget):
    def __init__(self, config: ConfigStore, *, headless: bool = False) -> None:
        super().__init__()
        self.config = config
        self.headless = headless
        self.rng = random.Random()
        self.mouse_through = False
        self._dragging = False
        self._drag_moved = False
        self._drag_offset = QPoint(0, 0)
        self._press_global = QPoint(0, 0)
        self._perch_y: float | None = None
        self._perch_hwnd: int | None = None
        self._perch_offset_y: float = 0.0
        self._special_action: str | None = None
        self._special_until = 0.0
        self._click_combo = 0
        self._last_click_at = 0.0
        self._last_pat_at = 0.0
        self._last_hour_chime = -1
        self._last_drink_min = -1
        self._last_tick = time.monotonic()
        self._last_ledge_scan = 0.0
        self._ledges: list[window_ledges.WindowLedge] = []
        self._roam_target: tuple[float, float] | None = None
        self._manual_song_until = 0.0
        self._breath = 0
        self._last_breath = 0

        self.setWindowTitle("捏捏yoo")
        self._apply_window_flags()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setWindowOpacity(float(config.opacity))

        size = config.pet_size
        self.resize(size, size)

        self.animator = SpriteAnimator(
            paths.sprites_dir(),
            animation_fps=config.animation_fps_map(),
            appearance_mode=config.appearance,
        )
        self.motion = MotionPlayer(paths.sprites_dir())
        self.motion.set_skin(self.animator.current_skin)
        self.motion.parallax_strength = float(config.parallax_strength)

        self.particles = NoteParticleSystem(self.rng)
        self.audio = SingingAudioPlayer(paths.audio_file(), volume=float(config.volume), parent=self)
        self.bubble = SpeechBubble()
        self.bubble.set_always_on_top(bool(config.always_on_top))
        self.bubble.clicked.connect(self._on_bubble_clicked)

        now = time.monotonic()
        self.fsm = PetStateMachine(
            autonomous=bool(config.autonomous),
            behavior_min=float(config.behavior_min),
            behavior_max=float(config.behavior_max),
            sleep_after=float(config.sleep_after),
            reminder_enabled=bool(config.reminder_enabled),
            stream_times=config.stream_times,
            now=now,
            rng=self.rng,
        )
        self.physics = PhysicsEngine(
            width=size,
            height=size,
            gravity=float(config.gravity),
            walk_speed=float(config.walk_speed),
            max_throw_speed=float(config.max_throw_speed),
            friction=float(config.friction),
        )
        self.drag_tracker = DragVelocityTracker()
        self.pomodoro = PomodoroTimer()
        self.head_tracker = HeadTracker(self)
        self._head_view: tuple[float, float, float] = (0.0, 0.0, 1.0)
        self.head_tracker.position_updated.connect(self._on_head_pos)
        self.updater = UpdateController(config, self)
        self._context_menu = QMenu(self)
        self._context_menu.aboutToShow.connect(self._rebuild_menu)

        self._place_initial()

        self._timer = QTimer(self)
        self._timer.setInterval(max(14, int(round(1000.0 / max(15, int(config.fps))))))
        self._timer.timeout.connect(self._tick)
        if not headless:
            self._timer.start()
            QTimer.singleShot(380, self._greet_on_launch)

    def _apply_window_flags(self) -> None:
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self.config.always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        if self.mouse_through:
            flags |= Qt.WindowType.WindowTransparentForInput
        was_visible = self.isVisible()
        self.setWindowFlags(flags)
        if was_visible:
            self.show()

    def _screen_bounds(self) -> ScreenBounds:
        scr = QGuiApplication.screenAt(self.frameGeometry().center()) or QGuiApplication.primaryScreen()
        if scr is None:
            return ScreenBounds(0, 0, 1920, 1040)
        geo = scr.availableGeometry()
        return ScreenBounds(geo.left(), geo.top(), geo.right() + 1, geo.bottom() + 1)

    def _all_screen_bounds(self) -> ScreenBounds:
        screens = QGuiApplication.screens()
        if not screens:
            return self._screen_bounds()
        left = min(s.availableGeometry().left() for s in screens)
        top = min(s.availableGeometry().top() for s in screens)
        right = max(s.availableGeometry().right() + 1 for s in screens)
        bottom = max(s.availableGeometry().bottom() + 1 for s in screens)
        return ScreenBounds(left, top, right, bottom)

    def _place_initial(self) -> None:
        bounds = self._screen_bounds()
        lx = self.config.data.get("last_x")
        ly = self.config.data.get("last_y")
        if isinstance(lx, (int, float)) and isinstance(ly, (int, float)):
            self.physics.x = float(lx)
            self.physics.y = float(ly)
            self.physics.clamp_into_bounds(self._all_screen_bounds())
        else:
            self.physics.x = float(bounds.right - self.width() - 48)
            self.physics.y = self.physics.floor_y(bounds)
        self.move(int(round(self.physics.x)), int(round(self.physics.y)))

    def _greet_on_launch(self) -> None:
        hour = datetime.now().hour
        t = self.config.t
        if 5 <= hour < 11:
            msg = t("早安 yoo！今天也要元氣滿滿～", "早安 yoo！今天也要元气满满～")
        elif 11 <= hour < 18:
            msg = t("午安～要不要摸摸小貓放鬆一下？", "午安～要不要摸摸小猫放松一下？")
        elif 18 <= hour < 22:
            msg = t("晚上好 yoo！21:20 唱歌哄睡別錯過啦♪", "晚上好 yoo！21:20 唱歌哄睡别错过啦♪")
        else:
            msg = t("夜深啦～小貓陪你一起黑聽哄睡♪", "夜深啦～小猫陪你一起黑听哄睡♪")
        self.play_special("wave", 2.4)
        self.say(msg, duration_ms=4600)

    def _say_rect(self) -> QRect:
        return self.frameGeometry()

    def _screen_qrect(self) -> QRect:
        b = self._screen_bounds()
        return QRect(b.left, b.top, b.width, b.height)

    def say(self, text: str, *, duration_ms: int = 4200, clickable: bool = False, accent: str | None = None) -> None:
        if self.headless or not text:
            return
        self.bubble.show_message(text, self._say_rect(), self._screen_qrect(), duration_ms=duration_ms, clickable=clickable, accent=accent)

    def _on_bubble_clicked(self) -> None:
        QDesktopServices.openUrl(QUrl(str(self.config.live_url or self.config.space_url)))

    def _rebuild_menu(self) -> None:
        build_pet_menu(self, self.config, menu=self._context_menu)

    def _effective_action(self, now: float) -> str:
        if self._special_action and now < self._special_until:
            return self._special_action
        self._special_action = None
        key = self.fsm.state.animation_key
        if key == "idle":
            return "calm"
        return key

    def play_special(self, action: str, duration: float = 2.6) -> None:
        if self.fsm.dnd_locked and action not in ("plushie", "sleep"):
            return
        self._special_action = action
        self._special_until = time.monotonic() + max(0.8, float(duration))
        self.fsm.last_interaction_at = time.monotonic()

    def play_butterfly(self) -> None:
        self.play_special("butterfly", 4.8)
        self.say(self.config.t("哇～有蝴蝶！看小貓抓牠！", "哇～有蝴蝶！看小猫抓它！"))
        self.particles.spawn_burst("skin", skin=self.animator.current_skin, count=5)

    def action_sing(self) -> None:
        now = time.monotonic()
        self.fsm.force_action(PetState.SING, now)
        self._manual_song_until = now + 21.5
        self.audio.sync_state(True)
        lines = self.config.sing_lines()
        if lines:
            self.say(self.rng.choice(lines))

    def action_plushie(self) -> None:
        self._special_action = None
        self.fsm.force_action(PetState.PLUSHIE, time.monotonic())
        self.particles.spawn_burst("heart", skin=self.animator.current_skin, count=4)
        lines = self.config.plushie_lines()
        if lines:
            self.say(self.rng.choice(lines))

    def action_crazy(self) -> None:
        self._special_action = None
        self.fsm.force_action(PetState.CRAZY, time.monotonic())
        self.motion.trigger_ear_poke(1.0)
        self.motion.trigger_tail_flick()
        self.particles.spawn_burst("crazy", skin=self.animator.current_skin, count=9)
        self.say(self.rng.choice(self.config.crazy_lines()), accent="#FF4D6A")
        self._gain_affection(1)

    def action_heart(self) -> None:
        self.play_special("heart", 2.8)
        self.particles.spawn_burst("heart", skin=self.animator.current_skin, count=7)
        self.say(str(self.config.dialogues().get("heart", "♥")))
        self._gain_affection(2)

    def action_dance(self) -> None:
        self.play_special("dance", 4.2)
        self.particles.spawn_burst("skin", skin=self.animator.current_skin, count=6)
        self.say(str(self.config.dialogues().get("dance", "♪")))

    def action_stretch(self) -> None:
        self.play_special("stretch", 2.8)
        self.say(str(self.config.dialogues().get("stretch", "呼～")))

    def action_shy(self) -> None:
        self.play_special("shy", 2.8)
        self.particles.spawn_burst("heart", skin=self.animator.current_skin, count=4)
        self.say(str(self.config.dialogues().get("shy", "呜…")))

    def action_peek(self) -> None:
        self.play_special("peek", 2.8)
        self.say(str(self.config.dialogues().get("peek", "嘿嘿～")))

    def action_wave(self) -> None:
        self.play_special("wave", 2.5)
        self.say(self.config.t("哈囉 yoo！小貓在這裡～", "哈喽 yoo！小猫在这里～"))

    def action_happy(self) -> None:
        self.play_special("happy", 2.5)
        self.particles.spawn_burst("heart", skin=self.animator.current_skin, count=5)
        self.say(self.config.t("拿捏拿捏！超開心 yoo～", "拿捏拿捏！超开心 yoo～"))

    def _gain_affection(self, delta: int) -> None:
        _pts, lv, leveled = self.config.add_affection(delta)
        if leveled:
            _lv, title = self.config.affection_level()
            self.particles.spawn_burst("heart", skin=self.animator.current_skin, count=9)
            self.say(self.config.t(f"好感度升級！現在是 Lv.{lv} {title} ♥", f"好感度升级！现在是 Lv.{lv} {title} ♥"))

    def feed_treat(self, key: str = "fish") -> None:
        glyph, cn, tw = TREAT_GLYPHS.get(key, TREAT_GLYPHS["fish"])
        self.play_special("happy", 2.6)
        self.particles.spawn_burst("treat", skin=self.animator.current_skin, count=6, glyph=glyph)
        self.say(self.config.t(tw, cn))
        self._gain_affection(5)

    def toggle_pomodoro(self) -> None:
        if self.pomodoro.active:
            self.pomodoro.cancel()
            self.say(self.config.t("專注番茄鐘已取消～", "专注番茄钟已取消～"))
        else:
            self.pomodoro.start_focus(25)
            self.say(self.config.t("開始 25 分鐘專注！小貓安靜陪你～", "开始 25 分钟专注！小猫安静陪你～"))

    def toggle_drink_reminder(self) -> None:
        self.config.set_value("drink_reminder", not self.config.drink_reminder)

    def toggle_hourly_chime(self) -> None:
        self.config.set_value("hourly_chime", not self.config.hourly_chime)

    def save_snapshot(self) -> None:
        default_name = f"nienie_{self.animator.current_skin}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        path, _ = QFileDialog.getSaveFileName(self, self.config.t("保存透明美照", "保存透明美照"), default_name, "PNG (*.png)")
        if not path:
            return
        img = QImage(self.size(), QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        self._paint_pet(p)
        p.end()
        img.save(path, "PNG")
        self.say(self.config.t("美照已保存 yoo！", "美照已保存 yoo！"))

    def set_opacity(self, value: float) -> None:
        self.config.set_value("opacity", float(value))
        self.setWindowOpacity(float(self.config.opacity))

    def toggle_autostart(self) -> None:
        autostart.set_enabled(not autostart.is_enabled())

    def set_appearance(self, mode: str) -> None:
        self.config.set_value("appearance", mode)
        self.animator.set_appearance_mode(mode)
        self.motion.set_skin(self.animator.current_skin)
        self.particles.spawn_burst("skin", skin=self.animator.current_skin, count=6)
        self.update()

    def set_motion_mode(self, mode: str) -> None:
        self.config.set_value("motion_mode", mode)
        if mode != "live3d":
            self.motion.close()
        self.update()

    def set_parallax_strength(self, val: float) -> None:
        self.config.set_value("parallax_strength", float(val))
        self.motion.parallax_strength = float(self.config.parallax_strength)

    def toggle_auto_orbit(self) -> None:
        self.config.set_value("auto_orbit", not self.config.auto_orbit)

    def toggle_motion_pause(self) -> None:
        self.motion.paused = not self.motion.paused

    def reset_parallax_view(self) -> None:
        self.config.set_value("auto_orbit", False)
        self.motion.reset_view()
        if self.head_tracker.active:
            self.head_tracker.stop()

    def _on_head_pos(self, tx: float, ty: float, fz: float) -> None:
        self._head_view = (float(tx), float(ty), 1.0 + float(fz))

    def toggle_head_tracker(self) -> None:
        if self.head_tracker.active:
            self.head_tracker.stop()
        else:
            ok = False
            if ask_webcam_consent(self, self.config):
                ok = self.head_tracker.start()
            if not ok:
                self.say(self.config.t("鏡頭未啟用，繼續使用滑鼠追視～", "镜头未启用，继续使用鼠标追视～"))

    def set_scale(self, scale: float) -> None:
        old_bottom = self.physics.y + self.height()
        old_cx = self.physics.x + self.width() * 0.5
        self.config.set_value("scale", float(scale))
        sz = self.config.pet_size
        self.resize(sz, sz)
        self.physics.set_size(sz, sz)
        self.physics.x = old_cx - sz * 0.5
        self.physics.y = old_bottom - sz
        self.physics.clamp_into_bounds(self._all_screen_bounds())
        self.move(int(round(self.physics.x)), int(round(self.physics.y)))
        self.update()

    def set_volume(self, vol: float) -> None:
        self.config.set_value("volume", float(vol))
        self.audio.set_volume(float(self.config.volume))

    def toggle_autonomous(self) -> None:
        new_v = not self.config.autonomous
        self.config.set_value("autonomous", new_v)
        self.fsm.autonomous = new_v

    def toggle_snap_to_windows(self) -> None:
        self.config.set_value("snap_to_windows", not self.config.snap_to_windows)
        if not self.config.snap_to_windows:
            self._perch_hwnd = None

    def toggle_auto_ui_lines(self) -> None:
        self.config.set_value("auto_ui_lines", not self.config.auto_ui_lines)

    def toggle_free_roam(self) -> None:
        self.config.set_value("free_roam", not self.config.free_roam)
        self._roam_target = None

    def toggle_always_on_top(self) -> None:
        new_v = not self.config.always_on_top
        self.config.set_value("always_on_top", new_v)
        self._apply_window_flags()
        self.bubble.set_always_on_top(new_v)

    def set_mouse_through(self, enabled: bool) -> None:
        self.mouse_through = bool(enabled)
        self._apply_window_flags()

    def toggle_mouse_through(self) -> None:
        self.set_mouse_through(not self.mouse_through)

    def toggle_reminder(self) -> None:
        new_v = not self.config.reminder_enabled
        self.config.set_value("reminder_enabled", new_v)
        self.fsm.reminder_enabled = new_v

    def enter_dnd_sleep(self) -> None:
        self._special_action = None
        self._manual_song_until = 0.0
        self.audio.stop()
        self.fsm.force_action(PetState.SLEEP, time.monotonic(), lock_dnd=True)
        self.particles.spawn_burst("zzz", skin=self.animator.current_skin, count=4)
        self.say(self.config.t("進入勿擾睡覺模式…晚安 yoo～", "进入勿扰睡觉模式…晚安 yoo～"))

    def wake_up(self) -> None:
        self.fsm.resume_free_activity(time.monotonic())
        self.play_special("wave", 2.0)
        self.say(self.config.t("睡醒啦！繼續陪你玩～", "睡醒啦！继续陪你玩～"))

    def move_to_corner(self) -> None:
        bounds = self._screen_bounds()
        self._perch_y = None
        self._perch_hwnd = None
        self.physics.x = float(bounds.right - self.width() - 48)
        self.physics.y = self.physics.floor_y(bounds)
        self.physics.vx = 0.0
        self.physics.vy = 0.0
        self.move(int(round(self.physics.x)), int(round(self.physics.y)))

    def set_language(self, lang: str) -> None:
        self.config.set_language(lang)
        self.say(self.config.t("已切換為繁體中文 yoo～", "已切换为简体中文 yoo～"))

    def reload_assets(self) -> None:
        self.animator.reload()
        self.motion.close()
        self.say(self.config.t("素材已重新載入～", "素材已重新加载～"))
        self.update()

    def open_updater(self) -> None:
        self.updater.open_dialog(self)

    def quit_app(self) -> None:
        self.config.data["last_x"] = int(round(self.physics.x))
        self.config.data["last_y"] = int(round(self.physics.y))
        self.config.save()
        self.head_tracker.stop()
        self.audio.stop()
        self.motion.close()
        self.bubble.close()
        QGuiApplication.quit()

    def closeEvent(self, event) -> None:
        self.head_tracker.stop()
        self.audio.stop()
        self.motion.close()
        self.bubble.close()
        super().closeEvent(event)

    def _pixel_is_opaque(self, local_pos: QPointF) -> bool:
        img: QImage | None = None
        if self.config.motion_mode == "live3d":
            img = self.motion.last_image
        if img is None:
            now = time.monotonic()
            act = self._effective_action(now)
            anim_key = (
                "happy"
                if act in ("heart", "shy", "happy")
                else ("wave" if act in ("wave", "butterfly", "dance", "stretch") else self.fsm.state.animation_key)
            )
            dpr = self.devicePixelRatioF() or 1.0
            img = self.animator.current_image(anim_key, self.fsm.facing_right, self.width(), dpr=dpr)
        if img is None or img.isNull():
            return True
        ix = int(round(local_pos.x() * img.width() / max(1, self.width())))
        iy = int(round(local_pos.y() * img.height() / max(1, self.height())))
        if not (0 <= ix < img.width() and 0 <= iy < img.height()):
            return False
        return img.pixelColor(ix, iy).alpha() >= 16

    def _active_floor_y(self, bounds: ScreenBounds) -> float:
        floor = self.physics.floor_y(bounds)
        if self._perch_y is not None:
            return min(floor, self._perch_y)
        return floor

    def _view_target(self, now: float) -> tuple[float, float, float]:
        if self.config.auto_orbit:
            return (math.sin(now * 0.9) * 0.9, math.cos(now * 0.65) * 0.5, 1.0)
        if self.head_tracker.active:
            return self._head_view
        cp = QCursor.pos()
        cx = self.x() + self.width() * 0.5
        cy = self.y() + self.height() * 0.45
        nx = max(-1.0, min(1.0, (cp.x() - cx) / 520.0))
        ny = max(-1.0, min(1.0, (cy - cp.y()) / 420.0))
        return (nx, ny, 1.0)

    def _tick(self) -> None:
        now = time.monotonic()
        dt = max(0.001, min(0.05, now - self._last_tick))
        self._last_tick = now
        local_dt = datetime.now()

        # Sync time-based or rotating outfit
        if self.animator.sync_appearance(local_dt):
            self.motion.set_skin(self.animator.current_skin)

        # Pomodoro / drink reminder / hourly chime
        if self.pomodoro.poll(now):
            self.action_happy()
            self.say(self.config.t("番茄鐘完成啦！快站起來伸個懶腰喝口水～", "番茄钟完成啦！快站起来伸个懒腰喝口水～"), duration_ms=6500)
        if self.config.drink_reminder and local_dt.minute == 0 and local_dt.hour != self._last_drink_min:
            self._last_drink_min = local_dt.hour
            self.say(self.config.t("整點喝水提醒～咕嘟咕嘟補充水分 yoo！", "整点喝水提醒～咕嘟咕嘟补充水分 yoo！"), duration_ms=5500)
        if self.config.hourly_chime and local_dt.minute == 0 and local_dt.hour != self._last_hour_chime:
            self._last_hour_chime = local_dt.hour
            self.say(self.config.t(f"現在是 {local_dt.hour:02d}:00 整喔～", f"现在是 {local_dt.hour:02d}:00 整哦～"), duration_ms=4200)

        # FSM & stream reminder
        if self.fsm.update(now, local_dt):
            self.say(self.config.reminder_text(), duration_ms=12000, clickable=True)
            self.particles.spawn_burst("heart", skin=self.animator.current_skin, count=6)

        # Keep audio synced strictly to manual sing action (autonomous singing stays silent)
        self.audio.sync_state(now < self._manual_song_until and not self.fsm.dnd_locked)

        bounds = self._screen_bounds()
        all_bounds = self._all_screen_bounds()

        # Refresh Win32 window ledges occasionally when snap_to_windows is enabled
        if self.config.snap_to_windows and now - self._last_ledge_scan > 0.35:
            self._last_ledge_scan = now
            try:
                self._ledges = window_ledges.list_window_ledges()
            except Exception:
                self._ledges = []

        # Track active perched window ledge so she rides moving windows & drops if closed
        active_ledge: window_ledges.WindowLedge | None = None
        if self.config.snap_to_windows and self._perch_hwnd is not None and not self._dragging:
            try:
                active_ledge = window_ledges.get_window_ledge(self._perch_hwnd)
            except Exception:
                active_ledge = None
            if active_ledge is None:
                self._perch_hwnd = None
                self._perch_y = None
                if self.physics.is_above_floor(bounds) and self.fsm.state != PetState.FALLING:
                    self.fsm.on_drag_release(now, above_floor=True)
            else:
                self._perch_y = float(active_ledge.top - self.height())
                if self.fsm.state != PetState.FALLING:
                    self.physics.y = self._perch_y

        # Movement & physics
        moved = False
        if not self._dragging:
            prev_x, prev_y = self.physics.x, self.physics.y
            if self.fsm.state == PetState.FALLING:
                eff_floor = self._active_floor_y(bounds)
                floor_bounds = ScreenBounds(all_bounds.left, all_bounds.top, all_bounds.right, int(eff_floor + self.height()))
                res = self.physics.step_fall(dt, floor_bounds)
                if self.config.snap_to_windows and self._ledges and self.physics.vy > 0.0:
                    prev_foot = prev_y + self.height()
                    new_foot = res.y + self.height()
                    foot_x = res.x + self.width() * 0.5
                    landed_ledge = window_ledges.find_landing_ledge(
                        foot_x, prev_foot, new_foot, self._ledges, min_top=bounds.top + 8.0
                    )
                    if landed_ledge is not None:
                        self._perch_hwnd = landed_ledge.hwnd
                        self._perch_y = float(landed_ledge.top - self.height())
                        self.physics.y = self._perch_y
                        self.physics.vx = 0.0
                        self.physics.vy = 0.0
                        res.y = self._perch_y
                        res.landed = True
                if res.landed:
                    self.motion.trigger_land(res.impact_speed)
                    self.fsm.on_landed(now, res.impact_speed)
                self.move(int(round(res.x)), int(round(res.y)))
                moved = (abs(res.x - prev_x) > 0.01 or abs(res.y - prev_y) > 0.01)
            elif self.fsm.state in (PetState.WALK_LEFT, PetState.WALK_RIGHT):
                direction = -1 if self.fsm.state == PetState.WALK_LEFT else 1
                if self.config.free_roam and active_ledge is None:
                    min_x = float(bounds.left)
                    max_x = float(max(bounds.left, bounds.right - self.width()))
                    min_y = float(bounds.top + 8)
                    max_y = float(max(min_y, self.physics.floor_y(bounds)))
                    if self._roam_target is None:
                        self._roam_target = (
                            self.rng.uniform(min_x, max_x),
                            self.rng.uniform(min_y, max_y),
                        )
                    tx, ty = self._roam_target
                    dx = tx - self.physics.x
                    dy = ty - self.physics.y
                    dist = math.hypot(dx, dy)
                    step = self.physics.walk_speed * dt
                    if dist <= max(4.0, step):
                        self.physics.x = tx
                        self.physics.y = ty
                        self._roam_target = None
                        self.fsm.set_state(PetState.IDLE, now)
                    else:
                        self.physics.x += (dx / dist) * step
                        self.physics.y += (dy / dist) * step
                        self.fsm.facing_right = (dx >= 0.0)
                    self.physics.x = max(min_x, min(max_x, self.physics.x))
                    self.physics.y = max(min_y, min(max_y, self.physics.y))
                    self.move(int(round(self.physics.x)), int(round(self.physics.y)))
                    moved = True
                elif active_ledge is not None:
                    min_lx = max(float(bounds.left), active_ledge.left - self.width() * 0.35)
                    max_lx = min(float(bounds.right - self.width()), active_ledge.right - self.width() * 0.65)
                    if max_lx < min_lx:
                        min_lx = max_lx = max(float(bounds.left), min(float(bounds.right - self.width()), active_ledge.left + (active_ledge.width - self.width()) * 0.5))
                    self.physics.x += direction * self.physics.walk_speed * dt
                    self.physics.y = self._perch_y if self._perch_y is not None else float(active_ledge.top - self.height())
                    if self.physics.x <= min_lx:
                        self.physics.x = min_lx
                        self.fsm.on_wall_bounce(1, now)
                    elif self.physics.x >= max_lx:
                        self.physics.x = max_lx
                        self.fsm.on_wall_bounce(-1, now)
                    self.move(int(round(self.physics.x)), int(round(self.physics.y)))
                    moved = (abs(self.physics.x - prev_x) > 0.01 or abs(self.physics.y - prev_y) > 0.01)
                else:
                    res = self.physics.step_walk(dt, direction, bounds)
                    if res.hit_wall:
                        self.fsm.on_wall_bounce(res.new_direction, now)
                    self.move(int(round(self.physics.x)), int(round(self.physics.y)))
                    moved = (abs(self.physics.x - prev_x) > 0.01 or abs(self.physics.y - prev_y) > 0.01)
            elif active_ledge is not None:
                # Gently ride moving window even when standing/sitting
                min_lx = max(float(bounds.left), active_ledge.left - self.width() * 0.35)
                max_lx = min(float(bounds.right - self.width()), active_ledge.right - self.width() * 0.65)
                if max_lx < min_lx:
                    min_lx = max_lx = max(float(bounds.left), min(float(bounds.right - self.width()), active_ledge.left + (active_ledge.width - self.width()) * 0.5))
                self.physics.x = max(min_lx, min(max_lx, self.physics.x))
                self.physics.y = float(active_ledge.top - self.height())
                self.move(int(round(self.physics.x)), int(round(self.physics.y)))
                moved = (abs(self.physics.x - prev_x) > 0.01 or abs(self.physics.y - prev_y) > 0.01)

        if self.bubble.isVisible():
            self.bubble.position_near(self._say_rect(), self._screen_qrect())

        # Advance animation + particles
        act = self._effective_action(now)
        vt = self._view_target(now)
        particles_changed = self.particles.update(dt, active=(self.fsm.state == PetState.SING))
        if self.config.motion_mode == "live3d":
            self._breath = 0
            self.motion.advance(act, dt, target=(vt[0], vt[1]), view_target=vt)
            self.update()
        else:
            anim_key = (
                "happy"
                if act in ("heart", "shy", "happy")
                else ("wave" if act in ("wave", "butterfly", "dance", "stretch") else self.fsm.state.animation_key)
            )
            self.animator.set_state(anim_key)
            frame_changed = self.animator.advance(dt)
            new_breath = int(round(0.5 * (1.0 - math.cos(now * 2.2)))) if self.fsm.state == PetState.IDLE else 0
            breath_changed = (new_breath != self._last_breath)
            self._breath = new_breath
            self._last_breath = new_breath
            if moved or frame_changed or particles_changed or breath_changed:
                self.update()

    def _paint_pet(self, p: QPainter) -> None:
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        dpr = self.devicePixelRatioF() or 1.0
        now = time.monotonic()
        act = self._effective_action(now)
        pm = None
        if self.config.motion_mode == "live3d":
            self.motion.set_skin(self.animator.current_skin)
            pm = self.motion.current_pixmap(self.width(), dpr=dpr, facing_right=self.fsm.facing_right)
        if pm is None:
            anim_key = "happy" if act in ("heart", "shy", "happy") else ("wave" if act in ("wave", "butterfly", "dance", "stretch") else self.fsm.state.animation_key)
            pm = self.animator.current_pixmap(anim_key, self.fsm.facing_right, self.width(), dpr=dpr)
            p.drawPixmap(0, -self._breath, pm)
        else:
            p.drawPixmap(0, 0, pm)
        self.particles.paint(p, self.width(), self.height())

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        self._paint_pet(p)
        p.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if not self._pixel_is_opaque(event.position()):
            event.ignore()
            return
        if event.button() == Qt.MouseButton.RightButton:
            self._context_menu.popup(event.globalPosition().toPoint())
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._drag_moved = False
            self._press_global = event.globalPosition().toPoint()
            self._drag_offset = self._press_global - self.frameGeometry().topLeft()
            self.drag_tracker.reset(self.physics.x, self.physics.y, time.monotonic())
            self.setFocus()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging:
            gp = event.globalPosition().toPoint()
            if not self._drag_moved and (gp - self._press_global).manhattanLength() > 6:
                self._drag_moved = True
                self._perch_y = None
                self._perch_hwnd = None
                self.fsm.on_drag_start(time.monotonic())
            if self._drag_moved:
                pos = gp - self._drag_offset
                self.physics.x = float(pos.x())
                self.physics.y = float(pos.y())
                self.move(pos)
                self.drag_tracker.record(self.physics.x, self.physics.y, time.monotonic())
            event.accept()
            return

        # Gentle hover head-pat over forehead / pig mask
        nx = event.position().x() / max(1.0, self.width())
        ny = event.position().y() / max(1.0, self.height())
        now = time.monotonic()
        if 0.28 <= nx <= 0.72 and 0.14 <= ny <= 0.34 and now - self._last_pat_at > 1.8:
            self._last_pat_at = now
            self.motion.trigger_head_pat(1.0 if nx >= 0.5 else -1.0)
            self.particles.spawn_burst("sparkle", x=nx, y=ny, skin=self.animator.current_skin, count=3)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            now = time.monotonic()
            if self._drag_moved:
                bounds = self._screen_bounds()
                shift_held = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
                if shift_held or self.config.free_roam:
                    self._perch_y = self.physics.y
                    self.physics.vx = 0.0
                    self.physics.vy = 0.0
                    self.fsm.on_drag_release(now, above_floor=False)
                else:
                    vx, vy = self.drag_tracker.release_velocity(now, self.physics.max_throw_speed)
                    self.physics.vx = vx
                    self.physics.vy = vy
                    # Optional quick snap onto nearby window ledge
                    snapped = False
                    if self.config.snap_to_windows and self._ledges:
                        feet_y = self.physics.y + self.height()
                        cx = self.physics.x + self.width() * 0.5
                        for ledge in self._ledges:
                            if ledge.left <= cx <= ledge.right and abs(feet_y - ledge.top) <= 32:
                                self._perch_hwnd = ledge.hwnd
                                self._perch_y = float(ledge.top - self.height())
                                self.physics.y = self._perch_y
                                self.move(int(round(self.physics.x)), int(round(self.physics.y)))
                                snapped = True
                                break
                    if snapped:
                        self.fsm.on_drag_release(now, above_floor=False)
                    else:
                        self.fsm.on_drag_release(now, above_floor=self.physics.is_above_floor(bounds))
            else:
                self._handle_click_zone(event.position().x() / max(1.0, self.width()), event.position().y() / max(1.0, self.height()))
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.action_heart()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def _handle_click_zone(self, nx: float, ny: float) -> None:
        now = time.monotonic()
        if now - self._last_click_at < 2.2:
            self._click_combo += 1
        else:
            self._click_combo = 1
        self._last_click_at = now

        # Cat ears (top corners)
        if ny < 0.24 and (nx < 0.36 or nx > 0.64):
            self.motion.trigger_ear_poke(-1.0 if nx < 0.5 else 1.0)
            self.particles.spawn_burst("skin", x=nx, y=ny, skin=self.animator.current_skin, count=5)
            self.say(self.rng.choice(self.config.ear_lines()))
            self._gain_affection(1)
            return
        # Tail (lower right)
        if nx > 0.68 and ny > 0.60:
            self.motion.trigger_tail_flick()
            self.particles.spawn_burst("crazy", x=nx, y=ny, skin=self.animator.current_skin, count=4)
            self.say(self.rng.choice(self.config.tail_lines()))
            self._gain_affection(1)
            return
        # Twin-tails / side hair
        if 0.28 <= ny <= 0.68 and (nx < 0.26 or nx > 0.74):
            self.motion.trigger_hair_sway(-1.0 if nx < 0.5 else 1.0)
            self.particles.spawn_burst("skin", x=nx, y=ny, skin=self.animator.current_skin, count=4)
            self.say(self.config.hair_line(self.animator.current_skin))
            self._gain_affection(1)
            return
        # Cheek / face poke combo -> shy (3) or 小猫发疯 (5+)!
        if self._click_combo >= 5:
            self._click_combo = 0
            self.action_crazy()
            return
        if self._click_combo == 3:
            self.action_shy()
            return
        self.motion.trigger_cheek_poke(1.0 if nx >= 0.5 else -1.0)
        line = self.fsm.on_user_click(now, self.config.greetings(), self.config.sing_lines())
        if line:
            self.say(line)
        self.play_special("happy", 1.8)
        self.particles.spawn_burst("heart", x=nx, y=ny, skin=self.animator.current_skin, count=3)
        self._gain_affection(1)

    def wheelEvent(self, event: QWheelEvent) -> None:
        delta = 0.1 if event.angleDelta().y() > 0 else -0.1
        self.set_scale(max(0.5, min(2.0, round(self.config.scale + delta, 2))))
        event.accept()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        k = event.key()
        if k == Qt.Key.Key_1:
            self.set_appearance("pajama")
        elif k == Qt.Key.Key_2:
            self.set_appearance("jk")
        elif k == Qt.Key.Key_H:
            self.action_heart()
        elif k == Qt.Key.Key_D:
            self.action_dance()
        elif k == Qt.Key.Key_C:
            self.action_crazy()
        elif k == Qt.Key.Key_B:
            self.play_butterfly()
        elif k == Qt.Key.Key_F:
            self.feed_treat("fish")
        elif k == Qt.Key.Key_P:
            if self._perch_y is None:
                self._perch_y = self.physics.y
                self.say(self.config.t("已鎖定停靠高度！按 P 解除～", "已锁定停靠高度！按 P 解除～"))
            else:
                self._perch_y = None
                self.fsm.on_drag_release(time.monotonic(), above_floor=self.physics.is_above_floor(self._screen_bounds()))
        elif k == Qt.Key.Key_Space:
            self.toggle_motion_pause()
        elif k == Qt.Key.Key_Escape:
            self.reset_parallax_view()
        else:
            super().keyPressEvent(event)
