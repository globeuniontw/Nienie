"""Configuration loading, validation, bilingual text lookup, and atomic persistence."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any

import paths

VALID_LANGUAGES = ("zh_TW", "zh_CN")
VALID_APPEARANCES = ("auto", "rotate", "pajama", "jk")
VALID_MOTION_MODES = ("live3d", "classic")
PERSISTED_KEYS = (
    "language",
    "autonomous",
    "scale",
    "volume",
    "always_on_top",
    "reminder_enabled",
    "appearance",
    "motion_mode",
    "parallax_strength",
    "auto_orbit",
    "snap_to_windows",
    "auto_ui_lines",
    "free_roam",
    "opacity",
    "drink_reminder",
    "hourly_chime",
    "affection",
    "last_x",
    "last_y",
)

FALLBACK_DEFAULTS: dict[str, Any] = {
    "language": "zh_CN",
    "autonomous": True,
    "size": 200,
    "scale": 1.0,
    "fps": 60,
    "gravity": 1800.0,
    "walk_speed": 64.0,
    "max_throw_speed": 1300.0,
    "friction": 0.92,
    "sleep_after": 900.0,
    "behavior_min": 4.0,
    "behavior_max": 8.0,
    "reminder_enabled": True,
    "stream_times": ["21:20"],
    "volume": 0.4,
    "always_on_top": True,
    "appearance": "auto",
    "motion_mode": "live3d",
    "parallax_strength": 0.8,
    "auto_orbit": False,
    "snap_to_windows": True,
    "auto_ui_lines": True,
    "free_roam": False,
    "opacity": 1.0,
    "drink_reminder": False,
    "hourly_chime": False,
    "affection": 0,
    "animation_fps": {
        "idle": 4.0,
        "walk": 6.5,
        "drag": 5.0,
        "fall": 5.0,
        "sit": 1.8,
        "sing": 3.5,
        "sleep": 1.2,
    },
    "space_url": "https://space.bilibili.com/3494353171384348",
    "live_url": "https://space.bilibili.com/3494353171384348",
    "dialogues": {
        "zh_CN": {
            "greetings": [
                "报告！这里是一只可爱小猫～可以黑听 yoo～",
                "愚公是不是偷偷移走了我的靠山！",
                "拿捏拿捏～今天也要开心哦！",
            ],
            "sing": [
                "晚上好 yoo～唱歌杂谈哄睡开始啦♪",
                "把烦恼全都呼呼吹走吧～♪",
            ],
            "crazy": [
                "我们当小猫的哪有不疯的！！",
                "我给你头打歪！！",
            ],
            "reminder": "21:20 啦！捏捏小猫快营业唱歌哄睡 yoo～去 B 站看看吧♪",
        },
        "zh_TW": {
            "greetings": [
                "報告！這裡是一隻可愛小貓～可以黑聽 yoo～",
                "愚公是不是偷偷移走了我的靠山！",
                "拿捏拿捏～今天也要開心喔！",
            ],
            "sing": [
                "晚上好 yoo～唱歌雜談哄睡開始啦♪",
                "把煩惱全都呼呼吹走吧～♪",
            ],
            "crazy": [
                "我們當小貓的哪有不瘋的！！",
                "我給你頭打歪！！",
            ],
            "reminder": "21:20 啦！捏捏小貓快營業唱歌哄睡 yoo～去 B 站看看吧♪",
        },
    },
}


def _clamp_float(value: Any, low: float, high: float, default: float) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    if num != num:
        return default
    return max(low, min(high, num))


class ConfigStore:
    def __init__(self, defaults_path: Path | None = None, user_path: Path | None = None) -> None:
        self.defaults_path = Path(defaults_path) if defaults_path else (paths.config_dir() / "settings.json")
        self.user_path = Path(user_path) if user_path else paths.user_settings_path()
        self.data: dict[str, Any] = copy.deepcopy(FALLBACK_DEFAULTS)
        self.load()

    def load(self) -> None:
        base = copy.deepcopy(FALLBACK_DEFAULTS)
        if self.defaults_path.is_file():
            try:
                loaded = json.loads(self.defaults_path.read_text("utf-8"))
                if isinstance(loaded, dict):
                    base.update(loaded)
            except Exception:
                pass
        if self.user_path.is_file():
            try:
                user_data = json.loads(self.user_path.read_text("utf-8"))
                if isinstance(user_data, dict):
                    for key in PERSISTED_KEYS:
                        if key in user_data:
                            base[key] = user_data[key]
            except Exception:
                pass

        # Sanitize persisted fields
        base["language"] = base.get("language") if base.get("language") in VALID_LANGUAGES else "zh_CN"
        base["appearance"] = base.get("appearance") if base.get("appearance") in VALID_APPEARANCES else "auto"
        base["motion_mode"] = base.get("motion_mode") if base.get("motion_mode") in VALID_MOTION_MODES else "live3d"
        base["scale"] = _clamp_float(base.get("scale", 1.0), 0.5, 2.0, 1.0)
        base["volume"] = _clamp_float(base.get("volume", 0.4), 0.0, 1.0, 0.4)
        base["parallax_strength"] = _clamp_float(base.get("parallax_strength", 0.8), 0.0, 1.0, 0.8)
        base["opacity"] = _clamp_float(base.get("opacity", 1.0), 0.65, 1.0, 1.0)
        base["affection"] = max(0, int(_clamp_float(base.get("affection", 0), 0, 999999, 0)))
        for flag in ("autonomous", "always_on_top", "reminder_enabled", "auto_orbit", "snap_to_windows", "auto_ui_lines", "free_roam", "drink_reminder", "hourly_chime"):
            base[flag] = bool(base.get(flag, FALLBACK_DEFAULTS.get(flag, False)))
        self.data = base

    def save(self) -> bool:
        try:
            self.user_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {k: self.data[k] for k in PERSISTED_KEYS if k in self.data}
            tmp = self.user_path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, self.user_path)
            return True
        except Exception:
            return False

    def __getattr__(self, name: str) -> Any:
        if name in self.__dict__.get("data", {}):
            return self.data[name]
        raise AttributeError(name)

    def t(self, zh_tw: str, zh_cn: str) -> str:
        return zh_tw if self.data.get("language") == "zh_TW" else zh_cn

    @property
    def language(self) -> str:
        return str(self.data.get("language", "zh_CN"))

    def set_language(self, lang: str) -> None:
        if lang in VALID_LANGUAGES:
            self.data["language"] = lang
            self.save()

    def set_value(self, key: str, value: Any) -> None:
        self.data[key] = value
        self.load_sanitize_key(key)
        self.save()

    def load_sanitize_key(self, key: str) -> None:
        if key == "scale":
            self.data[key] = _clamp_float(self.data[key], 0.5, 2.0, 1.0)
        elif key == "volume":
            self.data[key] = _clamp_float(self.data[key], 0.0, 1.0, 0.4)
        elif key == "parallax_strength":
            self.data[key] = _clamp_float(self.data[key], 0.0, 1.0, 0.8)
        elif key == "opacity":
            self.data[key] = _clamp_float(self.data[key], 0.65, 1.0, 1.0)
        elif key == "affection":
            self.data[key] = max(0, int(_clamp_float(self.data[key], 0, 999999, 0)))

    def add_affection(self, delta: int) -> tuple[int, int, bool]:
        old_lv, _ = self.affection_level()
        self.data["affection"] = max(0, int(self.data.get("affection", 0)) + int(delta))
        self.save()
        new_lv, _ = self.affection_level()
        return self.data["affection"], new_lv, (new_lv > old_lv)

    def affection_level(self) -> tuple[int, str]:
        pts = int(self.data.get("affection", 0))
        if pts >= 200:
            return 5, self.t("命定小貓奴", "命定小猫奴")
        if pts >= 120:
            return 4, self.t("小貓靠山", "小猫靠山")
        if pts >= 60:
            return 3, self.t("專屬順毛師", "专属顺毛师")
        if pts >= 25:
            return 2, self.t("投餵鏟屎官", "投喂铲屎官")
        return 1, self.t("路過兩腳獸", "路过两脚兽")

    def dialogues(self) -> dict[str, Any]:
        lang = self.language
        return self.data.get("dialogues", {}).get(lang) or FALLBACK_DEFAULTS["dialogues"]["zh_CN"]

    def greetings(self) -> list[str]:
        return list(self.dialogues().get("greetings", []))

    def sing_lines(self) -> list[str]:
        return list(self.dialogues().get("sing", []))

    def crazy_lines(self) -> list[str]:
        return list(self.dialogues().get("crazy", ["我们当小猫的哪有不疯的！！"]))

    def ear_lines(self) -> list[str]:
        return list(self.dialogues().get("ear", ["喵呜！再摸我给你头打歪！"]))

    def tail_lines(self) -> list[str]:
        return list(self.dialogues().get("tail", ["不许抓尾巴！我把他辞辞退！"]))

    def plushie_lines(self) -> list[str]:
        return list(self.dialogues().get("plushie", ["抱紧我的大玩偶，晚安 yoo～"]))

    def reminder_text(self) -> str:
        return str(self.dialogues().get("reminder", "21:20 啦！捏捏小猫营业唱歌哄睡 yoo～"))

    def hair_line(self, skin: str) -> str:
        hair = self.dialogues().get("hair", {})
        if isinstance(hair, dict) and skin in hair:
            return str(hair[skin])
        return self.t("雙馬尾捲捲不能弄亂啦～", "双马尾卷卷不能弄乱啦～")

    def animation_fps_map(self) -> dict[str, float]:
        raw = self.data.get("animation_fps", {})
        out = dict(FALLBACK_DEFAULTS["animation_fps"])
        if isinstance(raw, dict):
            for k, v in raw.items():
                out[k] = _clamp_float(v, 0.2, 30.0, out.get(k, 3.0))
        return out

    @property
    def base_size(self) -> int:
        return int(_clamp_float(self.data.get("size", 200), 100, 400, 200))

    @property
    def pet_size(self) -> int:
        return int(round(self.base_size * float(self.data.get("scale", 1.0))))

    @property
    def stream_times(self) -> list[str]:
        raw = self.data.get("stream_times", ["21:20"])
        return [str(x).strip() for x in raw if str(x).strip()] if isinstance(raw, list) else ["21:20"]
