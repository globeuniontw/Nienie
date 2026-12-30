"""Opt-in GitHub Releases update checker for Nienie (捏捏yoo) desktop pet."""
from __future__ import annotations

from dataclasses import dataclass
import json
import re
from urllib.request import Request, urlopen

from PyQt6.QtCore import QObject, QSettings, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout,
)

VERSION = "1.0.0"
DEFAULT_REPO = "globeuniontw/Nienie"
ASSET = "Nienie.exe"
_SETTINGS_KEY = "updates/repository"


def normalize_repo(raw: str) -> str:
    raw = raw.strip().rstrip("/")
    raw = re.sub(r"^https://github[.]com/", "", raw, flags=re.I).removesuffix(".git")
    if ".." in raw or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,99}", raw):
        raise ValueError("Invalid GitHub repository format (expected owner/repo)")
    return raw


def parse_version(tag: str) -> tuple[int, ...]:
    if not isinstance(tag, str) or not re.fullmatch(r"v?[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}", tag):
        raise ValueError(f"Invalid version tag: {tag}")
    return tuple(map(int, tag.removeprefix("v").split(".")))


@dataclass(frozen=True)
class Release:
    repo: str
    tag: str
    notes: str
    size: int = 0
    digest: str = ""

    @property
    def newer(self) -> bool:
        return parse_version(self.tag) > parse_version(VERSION)

    @property
    def page(self) -> str:
        return f"https://github.com/{self.repo}/releases/tag/{self.tag}"


def parse_release(repo: str, data: dict) -> Release:
    repo = normalize_repo(repo)
    if not isinstance(data, dict) or data.get("draft") or data.get("prerelease"):
        raise ValueError("Not a stable release")
    tag = str(data.get("tag_name") or "")
    parse_version(tag)
    notes = str(data.get("body") or "").strip()[:8000]
    for asset in data.get("assets") or []:
        size, sha = asset.get("size"), asset.get("digest")
        if (
            asset.get("name") == ASSET
            and asset.get("state") == "uploaded"
            and type(size) is int
            and size > 0
            and isinstance(sha, str)
            and re.fullmatch(r"sha256:[0-9a-fA-F]{64}", sha)
        ):
            return Release(repo, tag, notes, size, sha[7:].lower())
    return Release(repo, tag, notes)


def fetch_latest_release(repo: str, timeout: float = 8.0) -> Release:
    norm = normalize_repo(repo)
    url = f"https://api.github.com/repos/{norm}/releases/latest"
    req = Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": f"NieniePet/{VERSION}"})
    with urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return parse_release(norm, data)


class UpdateDialog(QDialog):
    def __init__(self, config, parent=None) -> None:
        super().__init__(parent)
        self.config = config
        t = config.t
        self.setWindowTitle(t("檢查版本更新", "检查版本更新"))
        self.setMinimumWidth(420)
        self._settings = QSettings("NieniePet", "DesktopPet")
        saved_repo = str(self._settings.value(_SETTINGS_KEY, DEFAULT_REPO) or DEFAULT_REPO)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"{t('目前版本', '当前版本')}: v{VERSION}"))
        self.repo_edit = QLineEdit(saved_repo)
        layout.addWidget(QLabel(t("GitHub 儲存庫來源（owner/repo）：", "GitHub 仓库来源（owner/repo）：")))
        layout.addWidget(self.repo_edit)

        self.notes = QPlainTextEdit()
        self.notes.setReadOnly(True)
        self.notes.setPlaceholderText(t("尚未檢查更新。", "尚未检查更新。"))
        layout.addWidget(self.notes)

        row = QHBoxLayout()
        btn_check = QPushButton(t("儲存並檢查更新", "保存并检查更新"))
        btn_open = QPushButton(t("打開 B 站主頁", "打开 B 站主页"))
        btn_close = QPushButton(t("關閉", "关闭"))
        btn_check.clicked.connect(self._check)
        btn_open.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(str(config.space_url))))
        btn_close.clicked.connect(self.accept)
        row.addWidget(btn_check)
        row.addWidget(btn_open)
        row.addWidget(btn_close)
        layout.addLayout(row)

    def _check(self) -> None:
        t = self.config.t
        try:
            repo = normalize_repo(self.repo_edit.text())
        except ValueError as exc:
            self.notes.setPlainText(str(exc))
            return
        self._settings.setValue(_SETTINGS_KEY, repo)
        try:
            rel = fetch_latest_release(repo)
            if rel.newer:
                self.notes.setPlainText(f"{t('發現新版本', '发现新版本')}: {rel.tag}\n{rel.page}\n\n{rel.notes}")
            else:
                self.notes.setPlainText(f"{t('目前已是最新版本', '目前已是最新版本')} ({rel.tag})\n\n{rel.notes}")
        except Exception as exc:
            self.notes.setPlainText(f"{t('無法檢查更新', '无法检查更新')}: {exc}")


class UpdateController(QObject):
    finished = pyqtSignal()

    def __init__(self, config, parent=None) -> None:
        super().__init__(parent)
        self.config = config
        self._dialog: UpdateDialog | None = None

    def open_dialog(self, parent=None) -> None:
        if self._dialog is None:
            self._dialog = UpdateDialog(self.config, parent)
        self._dialog.show()
        self._dialog.raise_()
        self._dialog.activateWindow()
