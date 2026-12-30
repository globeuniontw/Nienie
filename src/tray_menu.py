"""Styled right-click context menu and system tray controller for 捏捏yoo."""
from __future__ import annotations

from PyQt6.QtCore import QObject, QUrl
from PyQt6.QtGui import QAction, QActionGroup, QDesktopServices, QIcon
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon

import autostart
import paths
from state_machine import PetState
import updater

MENU_STYLE = """
QMenu {
    background-color: #FFF9FC;
    color: #4E2F54;
    border: 1px solid #EBC4D8;
    border-radius: 10px;
    padding: 6px 4px;
    font-family: "Microsoft JhengHei UI", "Microsoft YaHei UI", "Segoe UI";
    font-size: 13px;
}
QMenu::item {
    padding: 6px 22px 6px 14px;
    border-radius: 7px;
    margin: 1px 4px;
}
QMenu::item:selected {
    background-color: #F8E2EE;
    color: #9C2F66;
}
QMenu::separator {
    height: 1px;
    background: #F1DDE8;
    margin: 5px 10px;
}
QMenu::indicator {
    width: 14px;
    height: 14px;
    margin-left: 4px;
}
"""

SCALE_OPTIONS = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0)
VOLUME_OPTIONS = (0.0, 0.2, 0.4, 0.7, 1.0)
PARALLAX_OPTIONS = (0.0, 0.4, 0.6, 0.8, 1.0)
OPACITY_OPTIONS = (1.0, 0.9, 0.8, 0.65)


def load_app_icon() -> QIcon:
    ico = paths.icon_file()
    if ico.is_file():
        icon = QIcon(str(ico))
        if not icon.isNull():
            return icon
    idle_png = paths.sprites_dir() / "idle" / "idle_01.png"
    if idle_png.is_file():
        return QIcon(str(idle_png))
    return QIcon()


def build_pet_menu(pet_window, config, parent=None, *, menu=None) -> QMenu:
    t = config.t
    if menu is None:
        menu = QMenu(parent)
    else:
        for old in menu.actions():
            if old.menu() is not None:
                old.menu().deleteLater()
        menu.clear()
    menu.setStyleSheet(MENU_STYLE)

    lv, lv_title = config.affection_level()
    aff_header = menu.addAction(f"♥ Lv.{lv} {lv_title}  ({config.affection})")
    aff_header.setEnabled(False)
    menu.addSeparator()

    # --- 互动动作 ---
    act_crazy = menu.addAction(t("小貓發瘋！⚡", "小猫发疯！⚡"))
    act_crazy.setEnabled(not pet_window.fsm.dnd_locked)
    act_crazy.triggered.connect(pet_window.action_crazy)

    act_butterfly = menu.addAction(t("逗貓蝴蝶", "逗猫蝴蝶"))
    act_butterfly.setEnabled(config.motion_mode == "live3d" and not pet_window.fsm.dnd_locked)
    act_butterfly.triggered.connect(pet_window.play_butterfly)

    act_sing = menu.addAction(t("唱首歌吧 ♪", "唱首歌吧 ♪"))
    act_sing.triggered.connect(pet_window.action_sing)

    act_plushie = menu.addAction(t("抱抱大鮪魚", "抱抱大鲔鱼"))
    act_plushie.triggered.connect(pet_window.action_plushie)

    more_menu = menu.addMenu(t("更多互動動作", "更多互动动作"))
    more_menu.setStyleSheet(MENU_STYLE)
    more_enabled = not pet_window.fsm.dnd_locked
    more_menu.setEnabled(more_enabled)
    for label, handler in (
        (t("乖乖跪坐", "乖乖跪坐"), pet_window.action_sit),
        (t("伸腿坐坐", "伸腿坐坐"), pet_window.action_lounge),
        (t("雙手比心 ♥", "双手比心 ♥"), pet_window.action_heart),
        (t("輕快跳舞 ♪", "轻快跳舞 ♪"), pet_window.action_dance),
        (t("伸個懶腰", "伸个懒腰"), pet_window.action_stretch),
        (t("害羞遮臉", "害羞遮脸"), pet_window.action_shy),
        (t("歪頭探看", "歪头探看"), pet_window.action_peek),
        (t("揮手打招呼", "挥手打招呼"), pet_window.action_wave),
        (t("捧臉微笑", "捧脸微笑"), pet_window.action_happy),
    ):
        act = more_menu.addAction(label)
        act.setEnabled(more_enabled)
        act.triggered.connect(handler)

    treat_menu = menu.addMenu(t("餵小點心 (F)", "喂小点心 (F)"))
    treat_menu.setStyleSheet(MENU_STYLE)
    for key, label in (
        ("fish", t("小魚乾 🐟", "小鱼干 🐟")),
        ("cake", t("草莓蛋糕 🍰", "草莓蛋糕 🍰")),
        ("catstrip", t("貓條零食 🍡", "猫条零食 🍡")),
        ("milk", t("溫熱牛奶 🥛", "温热牛奶 🥛")),
    ):
        act = treat_menu.addAction(label)
        act.setEnabled(not pet_window.fsm.dnd_locked)
        act.triggered.connect(lambda _c=False, k=key: pet_window.feed_treat(k))

    daily_menu = menu.addMenu(t("日常陪伴工具", "日常陪伴工具"))
    daily_menu.setStyleSheet(MENU_STYLE)
    pomo_running = pet_window.pomodoro.active
    act_pomo = daily_menu.addAction(
        t("取消番茄鐘", "取消番茄钟") if pomo_running else t("開啟 25 分鐘專注番茄鐘", "开启 25 分钟专注番茄钟")
    )
    act_pomo.triggered.connect(pet_window.toggle_pomodoro)

    act_drink = daily_menu.addAction(t("每小時喝水提醒", "每小时喝水提醒"))
    act_drink.setCheckable(True)
    act_drink.setChecked(config.drink_reminder)
    act_drink.triggered.connect(pet_window.toggle_drink_reminder)

    act_chime = daily_menu.addAction(t("整點報時", "整点报时"))
    act_chime.setCheckable(True)
    act_chime.setChecked(config.hourly_chime)
    act_chime.triggered.connect(pet_window.toggle_hourly_chime)

    daily_menu.addSeparator()
    daily_menu.addAction(t("保存透明美照 PNG", "保存透明美照 PNG")).triggered.connect(pet_window.save_snapshot)

    op_menu = daily_menu.addMenu(t("視窗透明度", "窗口透明度"))
    op_menu.setStyleSheet(MENU_STYLE)
    op_grp = QActionGroup(op_menu)
    for op in OPACITY_OPTIONS:
        a = op_menu.addAction(f"{int(round(op * 100))}%")
        a.setCheckable(True)
        a.setChecked(abs(config.opacity - op) < 0.02)
        op_grp.addAction(a)
        a.triggered.connect(lambda _c=False, v=op: pet_window.set_opacity(v))

    if autostart.is_supported():
        act_auto = daily_menu.addAction(t("開機自動啟動", "开机自动启动"))
        act_auto.setCheckable(True)
        act_auto.setChecked(autostart.is_enabled())
        act_auto.triggered.connect(pet_window.toggle_autostart)

    menu.addSeparator()

    # --- 角色造型 ---
    app_menu = menu.addMenu(t("角色造型 (1/2)", "角色造型 (1/2)"))
    app_menu.setStyleSheet(MENU_STYLE)
    app_grp = QActionGroup(app_menu)
    for key, label in (
        ("auto", t("按時段切換（晚睡衣 / 白JK）", "按时段切换（晚睡衣 / 白JK）")),
        ("rotate", t("每 5 分鐘輪換", "每 5 分钟轮换")),
        ("pajama", t("豬鼻睡衣小貓 (1)", "猪鼻睡衣小猫 (1)")),
        ("jk", t("水手服 JK 小貓 (2)", "水手服 JK 小猫 (2)")),
    ):
        a = app_menu.addAction(label)
        a.setCheckable(True)
        a.setChecked(config.appearance == key)
        app_grp.addAction(a)
        a.triggered.connect(lambda _c=False, k=key: pet_window.set_appearance(k))

    # --- 动画模式 ---
    mode_menu = menu.addMenu(t("動畫模式", "动画模式"))
    mode_menu.setStyleSheet(MENU_STYLE)
    mode_grp = QActionGroup(mode_menu)
    for key, label in (
        ("live3d", t("裸視 3D（推薦）", "裸视 3D（推荐）")),
        ("classic", t("經典 2D", "经典 2D")),
    ):
        a = mode_menu.addAction(label)
        a.setCheckable(True)
        a.setChecked(config.motion_mode == key)
        mode_grp.addAction(a)
        a.triggered.connect(lambda _c=False, k=key: pet_window.set_motion_mode(k))

    # --- 裸视 3D 视角 ---
    view_menu = menu.addMenu(t("裸視 3D 視角", "裸视 3D 视角"))
    view_menu.setStyleSheet(MENU_STYLE)
    par_menu = view_menu.addMenu(t("視差強度", "视差强度"))
    par_menu.setStyleSheet(MENU_STYLE)
    par_grp = QActionGroup(par_menu)
    for pv in PARALLAX_OPTIONS:
        a = par_menu.addAction(f"{int(round(pv * 100))}%")
        a.setCheckable(True)
        a.setChecked(abs(config.parallax_strength - pv) < 0.05)
        par_grp.addAction(a)
        a.triggered.connect(lambda _c=False, v=pv: pet_window.set_parallax_strength(v))

    act_orbit = view_menu.addAction(t("自動環視", "自动环视"))
    act_orbit.setCheckable(True)
    act_orbit.setChecked(config.auto_orbit)
    act_orbit.triggered.connect(pet_window.toggle_auto_orbit)

    act_pause = view_menu.addAction(t("暫停動作觀察視差 (Space)", "暂停动作观察视差 (Space)"))
    act_pause.setCheckable(True)
    act_pause.setChecked(pet_window.motion.paused)
    act_pause.triggered.connect(pet_window.toggle_motion_pause)

    view_menu.addAction(t("視角回正 (Esc)", "视角回正 (Esc)")).triggered.connect(pet_window.reset_parallax_view)

    act_cam = view_menu.addAction(t("本機鏡頭頭部追蹤（預設關閉）", "本机镜头头部追踪（默认关闭）"))
    act_cam.setCheckable(True)
    act_cam.setChecked(pet_window.head_tracker.active)
    act_cam.triggered.connect(pet_window.toggle_head_tracker)

    menu.addSeparator()

    # --- 缩放 & 音量 ---
    sc_menu = menu.addMenu(t("縮放大小", "缩放大小"))
    sc_menu.setStyleSheet(MENU_STYLE)
    sc_grp = QActionGroup(sc_menu)
    for sc in SCALE_OPTIONS:
        a = sc_menu.addAction(f"{int(round(sc * 100))}%")
        a.setCheckable(True)
        a.setChecked(abs(config.scale - sc) < 0.02)
        sc_grp.addAction(a)
        a.triggered.connect(lambda _c=False, v=sc: pet_window.set_scale(v))

    vol_menu = menu.addMenu(t("音樂盒音量", "音乐盒音量"))
    vol_menu.setStyleSheet(MENU_STYLE)
    vol_grp = QActionGroup(vol_menu)
    for vol in VOLUME_OPTIONS:
        label = t("靜音", "静音") if vol <= 0.001 else f"{int(round(vol * 100))}%"
        a = vol_menu.addAction(label)
        a.setCheckable(True)
        a.setChecked(abs(config.volume - vol) < 0.05)
        vol_grp.addAction(a)
        a.triggered.connect(lambda _c=False, v=vol: pet_window.set_volume(v))

    # --- 行为与窗口停靠 ---
    act_auton = menu.addAction(t("自主活動", "自主活动"))
    act_auton.setCheckable(True)
    act_auton.setChecked(config.autonomous)
    act_auton.triggered.connect(pet_window.toggle_autonomous)

    act_snap = menu.addAction(t("自動停靠視窗上緣", "自动停靠窗口上缘"))
    act_snap.setCheckable(True)
    act_snap.setChecked(config.snap_to_windows)
    act_snap.triggered.connect(pet_window.toggle_snap_to_windows)

    act_ui = menu.addAction(t("自動偵測 UI 橫線", "自动检测 UI 横线"))
    act_ui.setCheckable(True)
    act_ui.setChecked(config.auto_ui_lines)
    act_ui.triggered.connect(pet_window.toggle_auto_ui_lines)

    act_roam = menu.addAction(t("全螢幕自由遊走", "全屏幕自由游走"))
    act_roam.setCheckable(True)
    act_roam.setChecked(config.free_roam)
    act_roam.triggered.connect(pet_window.toggle_free_roam)

    act_top = menu.addAction(t("視窗置頂", "窗口置顶"))
    act_top.setCheckable(True)
    act_top.setChecked(config.always_on_top)
    act_top.triggered.connect(pet_window.toggle_always_on_top)

    act_pass = menu.addAction(t("滑鼠穿透", "鼠标穿透"))
    act_pass.setCheckable(True)
    act_pass.setChecked(pet_window.mouse_through)
    act_pass.triggered.connect(pet_window.toggle_mouse_through)

    act_rem = menu.addAction(t("開播提醒 (21:20)", "开播提醒 (21:20)"))
    act_rem.setCheckable(True)
    act_rem.setChecked(config.reminder_enabled)
    act_rem.triggered.connect(pet_window.toggle_reminder)

    if pet_window.fsm.dnd_locked or pet_window.fsm.state == PetState.SLEEP:
        menu.addAction(t("恢復自由活動", "恢复自由活动")).triggered.connect(pet_window.wake_up)
    else:
        menu.addAction(t("睡覺 / 勿擾模式", "睡觉 / 勿扰模式")).triggered.connect(pet_window.enter_dnd_sleep)

    menu.addAction(t("回到右下角", "回到右下角")).triggered.connect(pet_window.move_to_corner)
    menu.addSeparator()

    # --- 语言与系统 ---
    lang_menu = menu.addMenu(t("界面語言", "界面语言"))
    lang_menu.setStyleSheet(MENU_STYLE)
    l_grp = QActionGroup(lang_menu)
    for code, lbl in (("zh_CN", "简体中文"), ("zh_TW", "繁體中文")):
        a = lang_menu.addAction(lbl)
        a.setCheckable(True)
        a.setChecked(config.language == code)
        l_grp.addAction(a)
        a.triggered.connect(lambda _c=False, c=code: pet_window.set_language(c))

    menu.addAction(t("打開 B 站主頁", "打开 B 站主页")).triggered.connect(
        lambda: QDesktopServices.openUrl(QUrl(str(config.space_url)))
    )
    menu.addAction(t("重新載入素材", "重新加载素材")).triggered.connect(pet_window.reload_assets)
    menu.addAction(t("檢查版本更新…", "检查版本更新…")).triggered.connect(pet_window.open_updater)
    menu.addSeparator()
    menu.addAction(t("退出", "退出")).triggered.connect(pet_window.quit_app)
    return menu


class TrayController(QObject):
    def __init__(self, pet_window, config, parent=None) -> None:
        super().__init__(parent)
        self.pet_window = pet_window
        self.config = config
        self.tray = QSystemTrayIcon(load_app_icon(), self)
        self.tray.setToolTip("捏捏yoo · 桌面小猫")
        self._menu = QMenu()
        self._menu.aboutToShow.connect(self._rebuild)
        self.tray.setContextMenu(self._menu)
        self.tray.activated.connect(self._on_activated)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()

    def _rebuild(self) -> None:
        build_pet_menu(self.pet_window, self.config, menu=self._menu)

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            if self.pet_window.mouse_through:
                self.pet_window.set_mouse_through(False)
            self.pet_window.show()
            self.pet_window.raise_()
            self.pet_window.activateWindow()

    def hide(self) -> None:
        self.tray.hide()
