"""An original radial instrument panel. No network, sensors or IO in the paint path."""

import math
import time
from collections import deque

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QPixmap, QRadialGradient


def arc(p, radius, start, span, color, width=1):
    pen = QPen(QColor(color), width)
    pen.setCapStyle(Qt.PenCapStyle.FlatCap)
    p.setPen(pen)
    p.drawArc(QRectF(-radius, -radius, 2 * radius, 2 * radius), int(start * 16), int(span * 16))


def polar(r, a):
    a = math.radians(a)
    return QPointF(math.cos(a) * r, -math.sin(a) * r)


def glow(p, r, colors):
    grad = QRadialGradient(0, 0, r)
    for pos, color in colors:
        grad.setColorAt(pos, QColor(color))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(grad)
    p.drawEllipse(QPointF(0, 0), r, r)
    p.setBrush(Qt.BrushStyle.NoBrush)


def label(p, x, y, width, text, size, color, align=Qt.AlignmentFlag.AlignCenter):
    f = QFont("Consolas")
    f.setPixelSize(size)
    f.setWeight(QFont.Weight.DemiBold)
    p.setFont(f)
    p.setPen(QColor(color))
    p.drawText(QRectF(x, y - size, width, size * 2), align | Qt.AlignmentFlag.AlignVCenter, text)


class Orbit:
    def __init__(self):
        self.key = None
        self.samples = deque(maxlen=36)

    def sample(self, snap):
        self.samples.append(dict(snap))

    def background(self, w, h, r, cx, cy, theme):
        canvas = QPixmap(w, h)
        canvas.fill(QColor("#030b13"))
        p = QPainter(canvas)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(cx, cy)
        glow(p, r * 1.8, [(0, "#143849"), (0.53, "#092031"), (1, "#030b13")])
        p.setPen(QPen(QColor("#183948"), 1))
        for x in range(-w // 72, w // 72 + 1):
            for y in range(-h // 72, h // 72 + 1):
                p.drawPoint(x * 36, y * 36)
        for radius in (0.30, 0.46, 0.63, 0.65, 0.81, 0.92, 1):
            arc(p, r * radius, 0, 360, "#245063")
        for n in range(180):
            a = n * 2
            major = n % 15 == 0
            p.setPen(QPen(QColor("#94e8ff" if major else "#37667a"), 1.6 if major else 1))
            p.drawLine(polar(r * (0.93 if major else 0.965 if n % 5 == 0 else 0.98), a), polar(r, a))
            if major:
                p.setPen(QPen(QColor("#305868"), 0.7))
                p.drawLine(polar(r * 0.5, a), polar(r * 0.79, a))
        for i in range(72):
            arc(p, r * 0.71, i * 5, 3.5, "#164355", r * 0.075)
        for i in range(12):
            arc(p, r * 0.51, i * 30 + 2, 25, "#327387", r * 0.018)
        for i in range(4):
            arc(p, r * 0.887, 9 + i * 90, 72, "#245569", 3)
        glow(
            p,
            r * 0.48,
            [(0, "#092b3c"), (0.66, "#071b2b"), (0.84, "#165469"), (0.94, "#092a3a"), (1, "#00234651")],
        )
        for i in range(48):
            arc(p, r * 0.39, 7.5 * i, 6, theme.PRI, max(2, 0.033 * r))
        p.end()
        self.base = canvas

    def paint(self, p, w, h, amplitude, muted, theme):
        p.save()
        cx, cy = w / 2, (h - 58) / 2
        # Reserve a top strip for readings when there is no room beside the ring.
        compact = w < 580 or h <= 315
        if compact:
            cy += 18
        r = max(50, min(.42 * w, cy - 56) if compact else min(cx - 144, cy - 22))
        key = (w, h, theme.PRI)
        if key != self.key:
            self.background(w, h, r, cx, cy, theme)
            self.key = key
        p.drawPixmap(0, 0, self.base)
        p.translate(cx, cy)
        now = time.monotonic()
        accent = theme.MUTED_C if muted else theme.PRI
        amber = "#ffb95b"
        phase = now * 14 % 360
        for i in range(3):
            arc(p, r * 0.59, i * 120 + phase, 78, accent, max(1.6, r * 0.012))
            arc(p, r * 0.57, i * 120 + phase + 52, 25, "#91d6eb", 1)
            arc(p, r * 0.8, i * 120 - phase * 0.7, 23, amber, 2)
            arc(p, r * 0.8, i * 120 - phase * 0.7 + 24, 63, "#44859a")
        radius = r * (0.212 + 0.012 * math.sin(now * 1.8) + 0.044 * amplitude)
        glow(
            p,
            radius * 1.7,
            [(0, "#e3ffff"), (0.19, accent), (0.34, "#26617a"), (0.59, "#062232"), (1, "#00061e29")],
        )
        arc(p, radius, 0, 360, accent, 2)
        arc(p, radius * 1.12, -phase * 3, 241, "#b0f7ff", 1)
        arc(p, r * 0.345, -phase, 289, "#64b8ce")
        p.setBrush(QColor("#d8ffff"))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(), r * 0.035, r * 0.035)
        p.setBrush(Qt.BrushStyle.NoBrush)
        metrics = self.samples[-1] if self.samples else {}
        for sign, name in ((-1, "cpu"), (1, "mem")):
            val = metrics.get(name, -1)
            if val >= 0:
                arc(
                    p,
                    r * 0.887,
                    170 if sign < 0 else 10,
                    -min(100, val) * 0.7 if sign < 0 else min(100, val) * 0.7,
                    amber if val > 80 else accent,
                    4,
                )
        room = cx - r - 38
        if not compact:
            aux = ("disk", "SYSTEM DISK")
            width = min(162, room)
            for i, (name, title) in enumerate(
                (("cpu", "PROCESSOR"), ("mem", "MEMORY"), ("net", "NETWORK"), aux)
            ):
                x = -r - width - 22 if i % 2 == 0 else r + 22
                y = (-0.46 if i < 2 else 0.46) * r
                val = metrics.get(name, -1)
                value = "—" if val < 0 else f"{val:.2f} MB/s" if name == "net" else f"{val:.0f}%"
                label(p, x, y - 24, width, title, 12, "#8dc6d9")
                label(p, x, y, width, value, (15 if width < 135 else 19) if name == "net" else 24, "#e0f9ff")
                p.setPen(QPen(QColor("#336076")))
                p.drawLine(QPointF(x, y + 35), QPointF(x + width, y + 35))
                if val >= 0:
                    scale = max(0.05, max(s[name] for s in self.samples)) if name == "net" else 100
                    p.setPen(QPen(QColor(amber if name == "mem" else accent), 2))
                    for j, sample in enumerate(reversed(self.samples)):
                        xx = x + width - (j + 0.5) * width / 36
                        p.drawLine(
                            QPointF(xx, y + 32),
                            QPointF(xx, y + 31 - max(0, sample.get(name, 0)) / scale * 13),
                        )
        elif w >= 300:
            # Keep the status line and waveform beneath the circle unobstructed.
            col = w / 4
            for i, name in enumerate(("cpu", "mem", "net", "disk")):
                value = metrics.get(name, -1)
                reading = "—" if value < 0 else f"{value:.1f} MB/s" if name == "net" else f"{value:.0f}%"
                x = -cx + i * col
                label(p, x, 16 - cy, col, ("CPU", "RAM", "NETWORK", "DISK")[i], 10, "#83bacc")
                label(p, x, 32 - cy, col, reading, 12, "#e0f9ff")
        p.restore()
        if not compact:
            label(
                p,
                20,
                24,
                155,
                "SYSTEM  /  LIVE" if self.samples else "SYSTEM  /  INIT",
                12,
                "#86c2d7",
                Qt.AlignmentFlag.AlignLeft,
            )
            label(p, w - 175, 24, 155, "ORBIT    01", 12, amber, Qt.AlignmentFlag.AlignRight)
