"""Playable strings in the dashboard using mouse or camera hand input."""
from __future__ import annotations

import math
import threading
import time

import numpy as np
from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QWidget


class GestureStrings(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumHeight(150)
        self.strings = [
            ((0.13, y), (right, y))
            for y, right in ((0.23, 0.88), (0.34, 0.81), (0.45, 0.76), (0.56, 0.71), (0.67, 0.65), (0.78, 0.58))
        ]
        self.drawing = None
        self.pointer = None
        self.last_note = 0.0
        self.audio_lock = threading.Lock()
        self.timbre = "strings"

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#0a1825"))
        painter.setPen(QColor("#9ebccc"))
        painter.drawText(16, 24, "Sweep across a string. Make a new one by stretching two pinches.")
        for index, (a, b) in enumerate([*self.strings, *([self.drawing] if self.drawing else [])]):
            color = QColor.fromHsv((165 + index * 13) % 360, 143, 235)
            painter.setPen(QPen(color.darker(210), 7))
            painter.drawLine(self._point(a), self._point(b))
            painter.setPen(QPen(color, 2))
            painter.drawLine(self._point(a), self._point(b))
            painter.setBrush(color)
            for point in (a, b):
                painter.drawEllipse(self._point(point), 4, 4)
        if self.pointer:
            painter.setPen(QPen(QColor("#ffe897"), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(self._point(self.pointer), 7, 7)

    def _point(self, value):
        return QPointF(value[0] * self.width(), value[1] * self.height())

    def hand_motion(self, motion):
        if len(motion.pinches) == 2:
            self.drawing = motion.pinches
            self.pointer = None
        else:
            if self.drawing is not None:
                if math.dist(*self.drawing) > 0.08:
                    self.strings = [*self.strings, self.drawing][-12:]
                self.drawing = None
            self._move(motion.pointer)
        self.update()

    def mouseMoveEvent(self, event):
        self._move((event.position().x() / self.width(), event.position().y() / self.height()))

    def leaveEvent(self, _event):
        self.pointer = None

    def _move(self, point):
        previous, self.pointer = self.pointer, point
        if previous and point:
            ab = np.asarray(point) - previous
            for start, end in self.strings:
                origin = np.asarray(start) - previous
                cd = np.asarray(end) - start
                divisor = ab[0] * cd[1] - ab[1] * cd[0]
                if abs(divisor) < 1e-6:
                    continue
                t = (origin[0] * cd[1] - origin[1] * cd[0]) / divisor
                u = (origin[0] * ab[1] - origin[1] * ab[0]) / divisor
                if 0 < t <= 1 and 0 <= u <= 1:
                    length = math.dist(start, end)
                    self._pluck(min(1046.5, 135 / length))
                    break
        self.update()

    def _pluck(self, frequency):
        now = time.monotonic()
        if now - self.last_note < 0.075 or not self.audio_lock.acquire(blocking=False):
            return
        self.last_note = now
        timbre = self.timbre

        def play():
            try:
                import sounddevice as sd

                rate = 24000
                timebase = np.arange(int(rate * 0.21)) / rate
                wave = np.sin(math.tau * frequency * timebase)
                wave += 0.29 * np.sin(math.tau * frequency * 2 * timebase)
                if timbre == "synth":
                    wave = np.tanh(wave * 2.5) + 0.18 * np.sin(math.tau * frequency * 4 * timebase)
                envelope = np.minimum(timebase * 400, 1) * np.exp(-22 * timebase)
                with sd.RawOutputStream(samplerate=rate, channels=1, dtype="int16", latency="low") as speaker:
                    speaker.write((wave * envelope * 5100).astype("<i2").tobytes())
            except (ImportError, OSError, RuntimeError, ValueError):
                pass
            finally:
                self.audio_lock.release()

        threading.Thread(target=play, name="gesture-string", daemon=True).start()
