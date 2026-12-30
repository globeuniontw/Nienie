"""Rounded speech bubble widget in 捏捏yoo's silver-pink-lavender palette."""
from __future__ import annotations

from PyQt6.QtCore import QPoint, QRect, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QMouseEvent, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QWidget


class SpeechBubble(QWidget):
    clicked = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        self._text: str = ""
        self._clickable: bool = False
        self._always_on_top: bool = True
        self._accent_color = QColor("#E25A90")
        self._border_color = QColor("#F0C2D8")
        self._bg_color = QColor(255, 249, 252, 246)
        self._text_color = QColor("#4E2F54")

        self._font = QFont()
        self._font.setFamilies(["Microsoft JhengHei UI", "Microsoft YaHei UI", "Segoe UI"])
        self._font.setPointSize(10)
        self._font.setWeight(QFont.Weight.DemiBold)

        self._max_text_width = 232
        self._pad_x = 14
        self._pad_y = 10
        self._tail_h = 9
        self._tail_offset_x: int = 0

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.dismiss)

    @property
    def text(self) -> str:
        return self._text

    @property
    def is_clickable(self) -> bool:
        return self._clickable

    def set_always_on_top(self, on_top: bool) -> None:
        if self._always_on_top == bool(on_top):
            return
        self._always_on_top = bool(on_top)
        was_visible = self.isVisible()
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        if self._always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        if was_visible:
            self.show()

    def _measure(self, text: str) -> tuple[int, int]:
        fm = QFontMetrics(self._font)
        rect = fm.boundingRect(
            QRect(0, 0, self._max_text_width, 600),
            int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap),
            text,
        )
        w = max(84, rect.width() + self._pad_x * 2 + 4)
        h = max(36, rect.height() + self._pad_y * 2) + self._tail_h
        return w, h

    def show_message(
        self,
        text: str,
        anchor_rect: QRect,
        screen_rect: QRect,
        *,
        duration_ms: int = 4200,
        clickable: bool = False,
        accent: str | None = None,
    ) -> None:
        text = str(text or "").strip()
        if not text:
            self.dismiss()
            return
        self._text = text
        self._clickable = bool(clickable)
        self._accent_color = QColor(accent or ("#D94B86" if clickable else "#A65392"))
        self.setCursor(Qt.CursorShape.PointingHandCursor if clickable else Qt.CursorShape.ArrowCursor)
        w, h = self._measure(text)
        self.resize(w, h)
        self.position_near(anchor_rect, screen_rect)
        self.show()
        self.update()
        if duration_ms > 0:
            self._hide_timer.start(int(duration_ms))
        else:
            self._hide_timer.stop()

    def position_near(self, anchor_rect: QRect, screen_rect: QRect) -> None:
        cx = anchor_rect.center().x()
        x = cx - self.width() // 2
        y = anchor_rect.top() - self.height() + 10
        if y < screen_rect.top() + 8:
            y = anchor_rect.bottom() - 8
        x = max(screen_rect.left() + 8, min(screen_rect.right() - self.width() - 8, x))
        y = max(screen_rect.top() + 8, min(screen_rect.bottom() - self.height() - 8, y))
        self._tail_offset_x = max(-self.width() // 2 + 22, min(self.width() // 2 - 22, cx - (x + self.width() // 2)))
        self.move(QPoint(int(x), int(y)))

    def dismiss(self) -> None:
        self._hide_timer.stop()
        self._clickable = False
        self.hide()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._clickable:
            self.clicked.emit()
            self.dismiss()
            event.accept()
            return
        if event.button() == Qt.MouseButton.RightButton:
            self.dismiss()
            event.accept()
            return
        super().mousePressEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        body = QRectF(2.0, 2.0, self.width() - 4.0, self.height() - self._tail_h - 3.0)
        r = 14.0
        tx = self.width() * 0.5 + self._tail_offset_x

        path = QPainterPath()
        path.addRoundedRect(body, r, r)
        tail = QPainterPath()
        tail.moveTo(tx - 8.0, body.bottom() - 1.0)
        tail.lineTo(tx, body.bottom() + self._tail_h - 1.0)
        tail.lineTo(tx + 8.0, body.bottom() - 1.0)
        tail.closeSubpath()
        path = path.united(tail)

        # Soft drop shadow
        p.save()
        p.translate(0.0, 2.0)
        p.fillPath(path, QColor(120, 62, 108, 36))
        p.restore()

        p.fillPath(path, self._bg_color)
        pen = QPen(self._accent_color if self._clickable else self._border_color, 1.8)
        p.setPen(pen)
        p.drawPath(path)

        p.setFont(self._font)
        p.setPen(self._text_color)
        text_rect = body.adjusted(self._pad_x, self._pad_y - 1, -self._pad_x, -self._pad_y + 1)
        p.drawText(text_rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap), self._text)
        p.end()
