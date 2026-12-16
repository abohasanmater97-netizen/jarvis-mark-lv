"""The preview's instrument graphics, using the existing JARVIS avatar."""
from __future__ import annotations

import math
import random
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QBrush, QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PyQt6.QtWidgets import QWidget

from core.avatar import HoloAvatar

CYAN = QColor("#77e8da")
PALE = QColor("#d0ecec")
PHASE = {
    "Ready": "#77e8da",
    "Listening": "#9babff",
    "Working": "#e7ba80",
    "Speaking": "#8ee7fa",
}


def _color(color, opacity):
    value = QColor(color)
    value.setAlpha(opacity)
    return value


def interface_icon(name, color="#9baebc"):
    """Draw small dashboard controls at the device's natural pixel density."""
    image = QPixmap(48, 48)
    image.fill(Qt.GlobalColor.transparent)
    image.setDevicePixelRatio(2)
    paint = QPainter(image)
    paint.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), 1.45, cap=Qt.PenCapStyle.RoundCap, join=Qt.PenJoinStyle.RoundJoin)
    paint.setPen(pen)

    def rect(x, y, w, h, radius=1.4):
        paint.drawRoundedRect(QRectF(x, y, w, h), radius, radius)

    def line(*points):
        path = QPainterPath(QPointF(*points[0]))
        for point in points[1:]:
            path.lineTo(QPointF(*point))
        paint.drawPath(path)

    if name in {"voice", "brand"}:
        size = 8 if name == "brand" else 6.8
        paint.drawEllipse(QPointF(12, 12), size, size)
        if name == "brand":
            paint.drawArc(QRectF(1.7, 1.7, 20.6, 20.6), 28 * 16, 62 * 16)
            paint.drawArc(QRectF(1.7, 1.7, 20.6, 20.6), 208 * 16, 62 * 16)
        line((8, 12), (10, 12), (11.5, 8.8), (13, 15.3), (14.25, 12), (16, 12))
    elif name == "globe":
        paint.drawEllipse(QRectF(4, 4, 16, 16))
        paint.drawEllipse(QRectF(8.6, 4, 6.8, 16))
        line((4.5, 12), (19.5, 12))
    elif name == "model":
        line((12, 3.7), (19.5, 8), (19.5, 16), (12, 20.2), (4.5, 16), (4.5, 8), (12, 3.7))
        line((4.5, 8), (12, 12.3), (19.5, 8))
        line((12, 12.3), (12, 20.2))
    elif name == "reference":
        line((7, 3.5), (14, 3.5), (18.5, 8), (18.5, 20.5), (7, 20.5), (7, 3.5))
        line((14, 3.5), (14, 8), (18.5, 8))
        line((10, 12), (15.5, 12))
        line((10, 15.7), (15.5, 15.7))
    elif name in {"workspace", "focus", "inspector"}:
        if name == "focus":
            line((9, 4), (4, 4), (4, 9))
            line((15, 4), (20, 4), (20, 9))
            line((4, 15), (4, 20), (9, 20))
            line((15, 20), (20, 20), (20, 15))
        else:
            rect(3.8, 5.2, 16.4, 13.6)
            split = 14.5 if name == "inspector" else 9.5
            line((split, 5.2), (split, 18.8))
    elif name == "mic":
        rect(9.2, 3.5, 5.6, 11.8, 2.7)
        paint.drawArc(QRectF(6.3, 7.2, 11.4, 11), 180 * 16, 180 * 16)
        line((12, 18.4), (12, 21))
    elif name == "run":
        line((4, 12), (19, 12))
        line((13, 6.5), (19, 12), (13, 17.5))
    elif name == "sound":
        line((4.5, 9.5), (8.3, 9.5), (12.8, 5.4), (12.8, 18.6), (8.3, 14.5), (4.5, 14.5), (4.5, 9.5))
        paint.drawArc(QRectF(10, 7, 9, 10), -63 * 16, 126 * 16)
    elif name == "health":
        line((3.8, 12), (7.5, 12), (9.8, 7), (13.2, 17), (15.7, 12), (20.2, 12))
    elif name == "stop":
        rect(6.7, 6.7, 10.6, 10.6)
    paint.end()
    return QIcon(image)


class VoiceField(QWidget):
    def __init__(self, parent=None, *, compact=False):
        super().__init__(parent)
        self.compact = compact
        self.setMinimumSize(90 if compact else 300, 90 if compact else 265)
        self.avatar = HoloAvatar()
        self.phase = "Ready"
        self.level = 0.0
        self.last = time.monotonic()
        self.phase_time = 0.0
        rng = random.Random(16)
        self.specks = [(rng.random(), rng.random(), rng.randrange(12, 58)) for _ in range(46)]
        self.timer = QTimer(self, interval=44)
        self.timer.timeout.connect(self.tick)

    def showEvent(self, event):
        self.last = time.monotonic()
        self.timer.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def tick(self):
        now = time.monotonic()
        dt, self.last = min(0.1, now - self.last), now
        self.phase_time += dt
        self.avatar.step(dt, self.level, speaking=self.phase == "Speaking", state=self.phase.upper())
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width, height = self.width(), self.height()
        x, y = width / 2, height * (0.48 if self.compact else 0.435)
        unit = min(width, height)
        radius = unit * (0.36 if self.compact else 0.326)
        center = QPointF(x, y)
        accent = QColor(PHASE.get(self.phase, PHASE["Ready"]))
        gradient = QRadialGradient(center, radius * 2.15)
        gradient.setColorAt(0, QColor("#182b31"))
        gradient.setColorAt(0.47, QColor("#101c25"))
        gradient.setColorAt(1, QColor("#0b111b"))
        painter.fillRect(self.rect(), gradient)
        t = self.phase_time
        if not self.compact:
            self._ambience(painter, width, height, x, y, radius)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for ratio, opacity in ((1.03, 43), (0.94, 67), (0.80, 22)):
            painter.setPen(QPen(_color(accent, opacity), 1))
            painter.drawEllipse(center, radius * ratio, radius * ratio)
        on = self.phase != "Ready"
        flare = int(10 + 11 * (1 + math.sin(t * 1.4)) + self.level * 75)
        painter.setPen(QPen(_color(accent, flare), 5 if not self.compact else 2))
        painter.drawEllipse(center, radius * 0.945, radius * 0.945)
        for ratio, offset, sweep in ((0.94, 33, 62), (1.03, 206, 23), (0.94, 245, 29)):
            r = radius * ratio
            painter.setPen(QPen(_color(accent, 231 if on else 149), 1.8 if not self.compact else 1))
            painter.drawArc(QRectF(x - r, y - r, r * 2, r * 2), int((offset + t * 7) * 16) % 5760, sweep * 16)
        if not self.compact:
            for index in range(60):
                a = math.tau * index / 60
                b = 1.16 if index % 5 == 0 else 1.13
                painter.setPen(QPen(_color(accent, 108 if index % 5 == 0 else 32), 1))
                painter.drawLine(QPointF(x + radius * 1.105 * math.cos(a), y + radius * 1.105 * math.sin(a)),
                                 QPointF(x + radius * b * math.cos(a), y + radius * b * math.sin(a)))
        self.avatar.paint(painter, x, y - unit * 0.020, unit * (0.201 if not self.compact else 0.215),
                          QColor("#8cd7df"), accent, QColor("#142630"))
        if not self.compact:
            base = min(height - 35, y + radius * 1.28)
            painter.setPen(PALE)
            font = QFont("Segoe UI", 12, QFont.Weight.DemiBold)
            painter.setFont(font)
            title = "Ready for a command" if self.phase == "Ready" else self.phase
            painter.drawText(QRectF(0, base - 10, width, 24), Qt.AlignmentFlag.AlignCenter, title)
            self._wave(painter, x, min(height - 15, base + 28), t, accent)

    def _ambience(self, painter, width, height, x, y, radius):
        for sx, sy, strength in self.specks:
            painter.setPen(QPen(_color(CYAN, strength), 1.0))
            painter.drawPoint(QPointF(sx * width, sy * height * 0.77))
        horizon = y + radius * 0.78
        ink = QLinearGradient(0, horizon, 0, height)
        ink.setColorAt(0, _color(CYAN, 0))
        ink.setColorAt(0.55, _color(CYAN, 25))
        ink.setColorAt(1, _color(CYAN, 0))
        painter.setPen(QPen(QBrush(ink), 1))
        for offset in range(-12, 13):
            painter.drawLine(QPointF(x + offset * radius * 0.09, horizon),
                             QPointF(x + offset * width * 0.13, height))
        for row in range(1, 7):
            line = horizon + (height - horizon) * (row / 7) ** 1.6
            painter.drawLine(QPointF(0, line), QPointF(width, line))
        painter.setPen(QPen(_color(CYAN, 37), 1))
        for sign in (-1, 1):
            inner = x + sign * radius * 1.32
            outer = x + sign * min(width * 0.43, radius * 1.82)
            painter.drawLine(QPointF(inner, y), QPointF(outer, y))
            painter.drawLine(QPointF(outer, y - 3), QPointF(outer, y + 3))

    def _wave(self, painter, x, y, t, accent):
        painter.setPen(QPen(accent, 1.2, cap=Qt.PenCapStyle.RoundCap))
        for index in range(-22, 23):
            envelope = max(0, 1 - abs(index) / 23)
            amount = 0.9 + (1 + math.sin(index * 0.91 + t * 4)) * (1.6 + self.level * 10) * envelope
            painter.setOpacity(0.21 + 0.76 * envelope)
            painter.drawLine(QPointF(x + index * 3.7, y - amount), QPointF(x + index * 3.7, y + amount))
        painter.setOpacity(1)


class Sparkline(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(24)
        self.values = []

    def set_value(self, reading):
        self.values = [*self.values[-33:], reading]
        self.update()

    def paintEvent(self, event):
        if len(self.values) < 2:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        height = self.height()
        width = self.width() - 1
        for index, value in enumerate(self.values):
            point = QPointF(index / (len(self.values) - 1) * width,
                            height - 2 - (height - 4) * min(100, max(value, 0)) / 100)
            (path.lineTo if index else path.moveTo)(point)
        fill = QPainterPath(path)
        fill.lineTo(width, height)
        fill.lineTo(0, height)
        fill.closeSubpath()
        gradient = QLinearGradient(0, 0, 0, height)
        gradient.setColorAt(0, _color(CYAN, 66))
        gradient.setColorAt(1, _color(CYAN, 2))
        painter.fillPath(fill, gradient)
        painter.setPen(QPen(_color(CYAN, 187), 1.55))
        painter.drawPath(path)
