"""Presentation surface for public briefings. No additional capture, searches or players."""

import math
import re
import time

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap, QRadialGradient
from PyQt6.QtWidgets import QWidget

from core.visual_brief import _public_topic, information_request

CYAN = "#66defe"
ICE = "#e9f7ff"
DIM = "#8baec9"
AMBER = "#ffc479"


def sentences(answer):
    plain = re.sub(r"[\x60*#]", "", answer or "")
    return [s.strip() for s in re.split(r"(?<=[.!?؟])\s+|\n+", plain) if s.strip()]


def public_question(question):
    if not information_request(question) or not _public_topic(question):
        return False
    return not re.search(
        r"\b(?:are you there|can you hear me|can you hear|you there|how are you)\b", question, re.IGNORECASE
    )


def panels(w, h, count=5):
    """Centre-first composition that reflows below the ultra-wide breakpoint."""
    if w <= 0 or h <= 0:
        return [QRectF() for _ in range(count)]
    gap = max(9, int(w * 0.011))
    x, y = 0.044 * w, 0.18 * h
    width, height = w - 2 * x, h * 0.625
    if count == 1:
        return [QRectF(w * 0.2, y, w * 0.6, height)]
    if count in (2, 3) and w / h >= 1.23:
        hero = width * 0.55
        step = (height + gap) / (count - 1)
        return [QRectF(x, y, hero, height)] + [
            QRectF(x + hero + gap, y + n * step, width - hero - gap, step - gap) for n in range(count - 1)
        ]
    if w / h < 1.23:
        half = (width - gap) / 2
        top = height * 0.45
        step = (height - top) / 2
        return [QRectF(x, y, width, top)] + [
            QRectF(x + (n % 2) * (half + gap), y + top + gap + (n // 2) * step, half, step - gap)
            for n in range(4)
        ]
    if w / h > 2.12:
        # Additional horizontal room allows two side columns flanking a larger centre image.
        side = (width - 3 * gap) * 0.204
        hero = width - 3 * (side + gap)
        half = (height - gap) / 2
        left = x + side + gap
        right = left + hero + gap
        return [
            QRectF(left, y, hero, height),
            QRectF(x, y + height * 0.11, side, height * 0.78),
            QRectF(right, y, side, half),
            QRectF(right, y + half + gap, side, half),
            QRectF(right + side + gap, y + height * 0.11, side, height * 0.78),
        ]
    hero = width * 0.435
    side = (width - hero - 2 * gap) / 2
    half = (height - gap) / 2
    return [QRectF(x, y, hero, height)] + [
        QRectF(x + hero + gap + (n % 2) * (side + gap), y + (n // 2) * (half + gap), side, half)
        for n in range(4)
    ]


class Cloud:
    """Project a rotating Fibonacci sphere onto an additive light buffer."""

    def __init__(self):
        n = np.arange(5200, dtype=np.float32)
        self.y = 1 - 2 * (n + 0.5) / len(n)
        self.theta = n * 2.399963
        self.r = np.sqrt(1 - self.y**2)
        self.phase = np.random.default_rng(17).normal(0, 1, len(n)).astype(np.float32)
        ramp = np.arange(256, dtype=float)[:, None]
        self.colors = np.clip(ramp * [2.5, 1.55, 0.78], 0, 255).astype(np.uint8)
        self.cached = None
        self.at = 0

    def image(self, now, level, small):
        if self.cached is not None and now - self.at < (0.06 if small else 0.014):
            return self.cached
        import cv2

        self.at = now
        angle = self.theta + now % (2 * math.pi / 0.38) * 0.38
        noise = np.sin(5 * self.y + now * 2 + self.phase) * np.cos(angle * 4 - now)
        radius = 90 + 5 * noise + self.phase * 2.7 + level * (10 + 11 * noise)
        z = self.r * np.cos(angle)
        x = self.r * np.sin(angle)
        y = self.y * 0.94 + z * 0.342
        # The particles expand towards a ring on the leading edge of speech.
        pulse = min(1, level * 1.7)
        radius *= 1 + pulse * 0.65 * (1 / np.maximum(0.15, np.sqrt(x * x + y * y)) - 1)
        x = np.clip(144 + x * radius, 1, 286).astype(np.int32)
        y = np.clip(144 + y * radius, 1, 286).astype(np.int32)
        points = np.zeros((288, 288), dtype=np.float32)
        np.add.at(points, (y, x), (102 + z * 64 + noise * 30))
        blur = cv2.GaussianBlur(points, (5, 5), 0.86)
        haze = cv2.resize(
            cv2.GaussianBlur(cv2.resize(points, (72, 72), interpolation=cv2.INTER_AREA), (11, 11), 2),
            (288, 288),
        )
        light = np.clip(points + blur * 1.8 + haze * 1.7, 0, 255).astype(np.uint8)
        rgb = self.colors[light]
        self.cached = QImage(rgb.data, 288, 288, rgb.strides[0], QImage.Format.Format_BGR888).copy()
        return self.cached


def text(p, box, value, pixels, color=ICE, centre=False, bold=False):
    font = QFont("Segoe UI" if not bold else "Segoe UI Semibold")
    font.setPixelSize(max(10, int(pixels)))
    p.setFont(font)
    p.setPen(QColor(color))
    flags = Qt.TextFlag.TextWordWrap.value | (
        Qt.AlignmentFlag.AlignCenter.value if centre else Qt.AlignmentFlag.AlignLeft.value
    )
    p.save()
    p.setClipRect(box)
    p.drawText(box, flags, value)
    p.restore()


def cover(p, box, image):
    if image is None or image.isNull() or box.height() <= 0:
        return
    w, h = image.width(), image.height()
    scale = min(box.width() / w, box.height() / h)
    fitted = QRectF(0, 0, w * scale, h * scale)
    fitted.moveCenter(box.center())
    p.fillRect(box, QColor("#02080f"))
    p.drawPixmap(fitted, image, QRectF(image.rect()))


class Stage(QWidget):
    def __init__(self, owner):
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setWindowTitle("JARVIS • Stage")
        self.owner = owner
        self.cloud = Cloud()
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.update)
        self.background = None
        self.dismiss()

    def dismiss(self):
        self.question = ""
        self.lines = []
        self.brief = None
        self.photos = []
        self.focus = self.hover = self.expanded = -1
        self.started = time.monotonic()
        self.manual_until = 0
        self.focus_from = time.monotonic()
        self.spoken_until = 0
        self.last_focus = -1
        self.update()

    def showEvent(self, event):
        if getattr(self.owner, "_visual_briefs", None):
            self.owner._visual_briefs.stage(True)
        self.timer.start(16)

    def hideEvent(self, event):
        self.timer.stop()
        if getattr(self.owner, "_visual_briefs", None):
            self.owner._visual_briefs.stage(False)
        self.dismiss()

    def preview(self, question, answer):
        if not self.isVisible() or not public_question(question):
            return
        if _public_topic(question) != _public_topic(self.question):
            self.dismiss()
            self.question = question
        self.lines = sentences(answer)
        self.spoken_until = time.monotonic() + 3
        if time.monotonic() >= self.manual_until:
            self.focus = min(4, max(0, len(self.lines) - 1))

    def present(self, brief):
        if not self.isVisible():
            return
        if not brief or brief.home or not brief.topic:
            self.dismiss()
            return
        if self.brief and self.brief.number != brief.number:
            self.dismiss()
        if not self.question:
            self.started = time.monotonic()
        self.question = brief.title
        self.lines = sentences(brief.answer or " ".join(brief.summary))
        if not self.brief or self.brief.images != brief.images:
            self.photos = []
            for asset in brief.images[:5]:
                image = QPixmap()
                if image.loadFromData(asset.image):
                    self.photos.append((image, asset))
        self.brief = brief

    def _background(self):
        w, h = self.width(), self.height()
        if self.background and self.background.size() == self.size():
            return self.background
        self.background = QPixmap(self.size())
        self.background.fill(QColor("#020814"))
        p = QPainter(self.background)
        g = QRadialGradient(w * 0.5, h * 0.5, max(w, h) * 0.7)
        g.setColorAt(0, QColor("#0b1c33"))
        g.setColorAt(1, QColor("#01050c"))
        p.fillRect(self.rect(), g)
        rng = np.random.default_rng(19)
        for _ in range(270):
            p.setPen(QColor(121, 193, 250, int(rng.integers(20, 135))))
            p.drawPoint(int(rng.integers(w)), int(rng.integers(h)))
        p.end()
        return self.background

    def _clip(self):
        panel = getattr(self.owner, "_brief_panel", None)
        if panel and panel._current is self.brief and self.brief:
            for loop in panel._source_loops:
                if loop.ready and not loop._preview.image.isNull():
                    return loop._preview.image
        return None

    def _cards(self):
        media = [(pix, asset.title) for pix, asset in self.photos]
        clip = self._clip()
        if clip:
            media.insert(0, (clip, "VIDEO"))
        lines = list(self.lines)
        if len(lines) > 5:
            lines = [lines[0], *lines[-4:]]
        refs = self.brief.sources if self.brief else ()
        cards = []
        for i in range(5):
            picture, title = media[i] if i < len(media) else (None, "")
            if i < len(lines):
                copy = lines[i]
                tag = "Overview" if not i else f"Finding   /   {i:02}"
                if copy.endswith(("?", "؟")):
                    tag = "Explore next"
            elif i - len(lines) < len(refs):
                ref = refs[i - len(lines)]
                tag, copy = "Source", ref.title + "\n" + ref.excerpt
            elif picture:
                tag, copy = "Media", title
            else:
                continue
            if i == 0 and clip:
                paused = getattr(self.owner._brief_panel, "_paused", False)
                tag = "Video   /   Paused" if paused else "Video   /   Muted"
            cards.append((tag, copy, picture))
        return cards

    def paintEvent(self, event):
        if self.width() < 2 or self.height() < 2:
            return
        with QPainter(self) as p:
            if p.isActive():
                self._paint_stage(p)

    def _paint_stage(self, p):
        w, h = self.width(), self.height()
        now = time.monotonic()
        waiting = bool(self.question and not self.lines and not self.photos
                       and not (self.brief and (self.brief.sources or self._clip())))
        active = bool(self.question and not waiting)
        level = self.owner.hud._amp_disp if not self.owner.hud.muted else 0
        fps = 16 if not active and (level > 0.025 or self.owner.hud.speaking) else 33 if not active else 48
        if self.timer.interval() != fps:
            self.timer.setInterval(fps)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(0, 0, self._background())
        age = now - self.started
        t = min(1, age / 0.64) if active else 0
        t = t * t * (3 - 2 * t)
        side = min(w, h) * (0.52 - 0.39 * t)
        orb = QRectF(0, 0, side, side)
        orb.moveCenter(QPointF(w * (0.5 + 0.44 * t), h * (0.465 + 0.435 * t)))
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        p.drawImage(orb, self.cloud.image(now, min(level, 1), t == 1))
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        size = max(14, min(27, h * 0.025))
        if not active:
            state = "MIC OFF" if self.owner.hud.muted else self.owner.hud.state
            title = self.question if waiting else "J  A  R  V  I  S"
            if waiting:
                state = "GATHERING MEDIA" if self.brief and self.brief.pending else "AWAITING ANSWER"
                self.started = now
            text(p, QRectF(w * .08, h * 0.758, w * .84, 32), title, size, ICE, True, True)
            text(p, QRectF(0, h * 0.758 + 33, w, 25), state, size * 0.75, CYAN, True)
        else:
            text(
                p,
                QRectF(w * 0.045, h * 0.05, w * 0.7, h * 0.035),
                "S I T U A T I O N    /    B R I E F I N G",
                size * 0.68,
                CYAN,
                bold=True,
            )
            text(
                p,
                QRectF(w * 0.044, h * 0.089, w * 0.88, h * 0.082),
                self.question,
                size * 1.55,
                ICE,
                bold=True,
            )
            cards = self._cards()
            boxes = panels(w, h, len(cards))
            focus = self.hover if self.hover >= 0 else self.focus
            if self.brief and now > max(self.spoken_until, self.manual_until) and self.hover < 0 and cards:
                focus = int(age / 5.5) % len(cards)
            if focus != self.last_focus:
                self.focus_from, self.last_focus = now, focus
            order = [i for i in range(len(cards)) if i != focus]
            if 0 <= focus < len(cards):
                order.append(focus)
            for i in order:
                enter = min(1, max(0, (age - i * 0.11) / 0.45))
                if not enter:
                    continue
                p.save()
                p.setOpacity(enter)
                box = QRectF(boxes[i])
                box.translate(0, (1 - enter) ** 2 * h * 0.12)
                zoom = 0.065 * (1 - math.exp(-8 * (now - self.focus_from))) if i == focus else 0
                box.adjust(-box.width() * zoom, -box.height() * zoom, box.width() * zoom, box.height() * zoom)
                tag, copy, photo = cards[i]
                self._card(p, box, tag, copy, photo, size, i == focus, i == 0)
                p.restore()
            if 0 <= self.expanded < len(cards):
                p.fillRect(self.rect(), QColor(0, 5, 13, 195))
                box = QRectF(w * 0.16, h * 0.12, w * 0.68, h * 0.695)
                self._card(p, box, *cards[self.expanded], size, True, True)
                text(p, QRectF(w - 149, 13, 132, 26), "ESC   /   BACK", 12, DIM, True)
            caption = (self.lines[-1] if self.lines else "Gathering references…")[-145:]
            if self.brief and now > self.spoken_until and 0 <= focus < len(cards):
                caption = cards[focus][1][:145]
            text(p, QRectF(w * 0.12, h * 0.851, w * 0.76, h * 0.086), caption, size, "#c7e3fa", True)
        if self.expanded < 0:
            text(p, QRectF(w - 149, 13, 132, 26), "ESC   /   EXIT", 12, DIM, True)
        text(
            p,
            QRectF(20, h - 32, w - 40, 22),
            "←   →   Focus     /    Enter   Expand     /    Space   Video     /    R   Orb"
            if active
            else "STAGE    /    F9    Move display",
            12,
            DIM,
        )

    def _card(self, p, box, tag, copy, photo, size, focus, hero):
        p.fillRect(box.translated(1, 6), QColor(0, 4, 13, 160))
        p.fillRect(box, QColor("#10263c" if focus else "#09182b"))
        p.setPen(QPen(QColor(CYAN if focus else "#39546b"), 1.5 if focus else 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(box)
        p.fillRect(QRectF(box.x(), box.y() - 3, box.width() * 0.24, 4), QColor(CYAN if focus else "#3786ac"))
        pad = max(9, min(22, box.width() * 0.045))
        text(p, box.adjusted(pad, pad, -pad, 0), tag.upper(), size * 0.72, CYAN, bold=True)
        content = box.adjusted(pad, pad + size * 1.45, -pad, -pad)
        if photo and content.height() > 75:
            cut = content.height() * (0.76 if hero and len(copy) < 90 else 0.60 if hero else 0.5)
            cover(p, QRectF(content.x(), content.y(), content.width(), cut), photo)
            content.setTop(content.y() + cut + 8)
        if not photo and not hero and content.height() > size * 5:
            fact = re.search(
                r"\b(?:\d[\d,.]*(?:%| km| million| billion)?|one|two|three|four|five|six|seven|eight|nine|ten)\b",
                copy,
                re.IGNORECASE,
            )
            if fact and len(copy) < 95:
                text(
                    p,
                    QRectF(content.x(), content.y(), content.width(), size * 3.2),
                    fact[0].upper(),
                    size * 2.35,
                    CYAN,
                    bold=True,
                )
                content.setTop(content.top() + size * 3.2)
            elif len(copy) < 90:
                text(p, content, copy, size * 1.23, ICE, bold=True)
                return
        if not photo and hero:
            text(
                p,
                QRectF(content.x(), content.y(), content.width(), size * 2),
                "01   /   KEY FINDING",
                size * 0.9,
                AMBER,
            )
            content.setTop(content.top() + size * 2.4)
        text(p, content, copy, size * (1.15 if hero else 0.92), ICE, bold=hero)

    def mouseMoveEvent(self, event):
        self.hover = next(
            (
                i
                for i, b in enumerate(
                    panels(self.width(), self.height(), len(self._cards()))[: len(self._cards())]
                )
                if b.contains(event.position())
            ),
            -1,
        )

    def mousePressEvent(self, event):
        if self.expanded >= 0:
            self.expanded = -1
        elif event.position().x() > self.width() - 154 and event.position().y() < 50:
            self.close()
        else:
            self.mouseMoveEvent(event)
            if 0 <= self.hover < len(self._cards()):
                self.focus = self.expanded = self.hover
                self.manual_until = time.monotonic() + 20

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Escape and self.expanded >= 0:
            self.expanded = -1
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self._cards():
            self.expanded = -1 if self.expanded >= 0 else max(0, self.last_focus)
        elif key in (Qt.Key.Key_Escape, Qt.Key.Key_F10):
            self.close()
        elif key == Qt.Key.Key_F9:
            from PyQt6.QtWidgets import QApplication

            screens = QApplication.screens()
            if not screens:
                return
            current = self.screen()
            index = screens.index(current) if current in screens else -1
            target = screens[(index + 1) % len(screens)]
            self.setScreen(target)
            self.setGeometry(target.geometry())
            self.showFullScreen()
        elif key == Qt.Key.Key_R:
            self.owner._close_visual_brief()
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            self.hover = -1
            self.focus = (max(0, self.focus) + (1 if key == Qt.Key.Key_Right else -1)) % max(
                1, len(self._cards())
            )
            if self.expanded >= 0:
                self.expanded = self.focus
            self.manual_until = time.monotonic() + 20
        elif key == Qt.Key.Key_Space:
            panel = getattr(self.owner, "_brief_panel", None)
            if panel and self.brief:
                panel.control("resume" if panel._paused else "pause")
        else:
            super().keyPressEvent(event)
