"""Air Mouse whiteboard. Keep camera pixels out of the drawing and its history."""

from __future__ import annotations

import math
import time
from collections import deque
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, QStandardPaths, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QWidget

W, H = 1280, 720
PAPER = "#f7fafc"
NIGHT = "#081722"
COLORS = {
    "Ice": ("#67e8ff", "#057398"),
    "Mint": ("#63ffc6", "#078461"),
    "Gold": ("#ffcb60", "#b35809"),
    "Coral": ("#ff8285", "#cb3045"),
    "Lilac": ("#b89bff", "#7144ce"),
    "Chalk": ("#ffffff", "#14243b"),
}
GUIDES = {
    "Free": [],
    "Hourglass": [(443, 189), (837, 189), (443, 583), (837, 583)],
    "Star": [
        (640 + 230 * math.sin(i * math.tau * 2 / 5), 400 - 230 * math.cos(i * math.tau * 2 / 5))
        for i in range(5)
    ],
    "Triangle": [(640, 169), (410, 567), (870, 567)],
    "Circle": [
        (640 + 208 * math.cos(i * math.tau / 64), 385 + 208 * math.sin(i * math.tau / 64)) for i in range(64)
    ],
}
CENTER = Qt.AlignmentFlag.AlignCenter
ROUND = Qt.PenCapStyle.RoundCap


def layer():
    image = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    return image


class Ink:
    """A bounded vector undo stack over two transparent, incrementally painted layers."""

    def __init__(self):
        self.base = [layer(), layer()]
        self.images = [layer(), layer()]
        self.past = deque()
        self.future = []
        self.current = None

    @staticmethod
    def render(images, stroke):
        if stroke is None:
            for image in images:
                image.fill(Qt.GlobalColor.transparent)
            return
        color, width, points = stroke
        for paper, image in enumerate(images):
            painter = QPainter(image)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            if color is None:
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            tint = QColor(COLORS[color][paper] if color else "#000000")
            painter.setPen(QPen(tint, width, Qt.PenStyle.SolidLine, ROUND, Qt.PenJoinStyle.RoundJoin))
            path = QPainterPath(points[0])
            for point in points[1:]:
                path.lineTo(point)
            if len(points) == 1:
                painter.drawPoint(points[0])
            else:
                painter.drawPath(path)
            painter.end()

    def commit(self, stroke):
        self.past.append(stroke)
        self.future.clear()
        if len(self.past) > 80:
            self.render(self.base, self.past.popleft())

    def start(self, point, color, width):
        self.end()
        self.current = (color, width, [])
        self.extend(point)

    def extend(self, point):
        color, width, points = self.current
        last = points[-1] if points else point
        if points and (point - last).manhattanLength() < 0.8:
            return
        self.render(self.images, (color, width, [last, point] if points else [point]))
        points.append(point)

    def end(self):
        if self.current:
            self.commit(self.current)
            self.current = None

    def edit(self, action):
        self.end()
        if action == "Clear":
            self.commit(None)
            self.render(self.images, None)
        elif action == "Undo" and self.past:
            self.future.append(self.past.pop())
            self.images = [image.copy() for image in self.base]
            for stroke in self.past:
                self.render(self.images, stroke)
        elif action == "Redo" and self.future:
            stroke = self.future.pop()
            self.past.append(stroke)
            self.render(self.images, stroke)

    def export(self, folder, paper):
        folder = Path(folder) / "JARVIS Whiteboards"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / datetime.now().strftime("Board %Y-%m-%d %H-%M-%S-%f.png")
        image = QImage(W, H, QImage.Format.Format_RGB32)
        image.fill(QColor(PAPER if paper else NIGHT))
        painter = QPainter(image)
        painter.drawImage(0, 0, self.images[paper])
        painter.end()
        if not image.save(str(path), "PNG"):
            raise OSError("PNG export failed")
        return path


def toolbar():
    groups = [
        [("Pen", 62), ("Eraser", 80), ("Size", 83)],
        [(name, 44) for name in COLORS],
        [("Undo", 70), ("Redo", 70), ("Clear", 70)],
        [("Guide", 105), ("View", 96), ("Save", 78), ("Exit", 59)],
    ]
    x = (W - sum(width + 4 for group in groups for _, width in group) - 16 * (len(groups) - 1)) / 2
    items = {}
    for group in groups:
        for key, width in group:
            items[key] = QRectF(x, 65, width, 50)
            x += width + 4
        x += 16
    return items


class AirBoard(QWidget):
    """A local camera mirror and a mouse/hand canvas in one coordinate system."""

    closed = pyqtSignal()
    tools = toolbar()

    def __init__(self, ink, parent=None):
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle("JARVIS  /  Air Whiteboard")
        self.setMinimumSize(780, 460)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.ink = ink
        self.view = "Mirror"
        self.color = "Ice"
        self.erase = False
        self.size = 6
        self.guide = "Free"
        self.coverage = 0
        self.frame = None
        self.cursor_pos = self.hover = None
        self.pointer_source = None
        self.armed = False
        self.contact = False
        self.last_seen = 0.0
        self.notice = ""
        self.until = 0.0
        self.camera_status = "Starting camera"
        self.mouse_down = False
        self.glow_key = None

    def camera_rect(self, aspect):
        # Uniform center crop. The fingertip must use exactly this transform too.
        w, h = max(W, H * aspect), max(H, W / aspect)
        return QRectF((W - w) / 2, (H - h) / 2, w, h)

    def scale(self):
        return min(self.width() / W, self.height() / H)

    def from_mouse(self, point):
        return (point - QPointF(self.width() / 2, self.height() / 2)) / self.scale() + QPointF(W / 2, H / 2)

    def message(self, text):
        self.notice = text
        self.until = time.monotonic() + 3
        self.update()

    def finish(self):
        if self.ink.current:
            self.ink.end()
            self.score()
        self.pointer_source = None

    def interrupt(self):
        if self.pointer_source != "mouse":
            self.finish()
            self.cursor_pos = self.hover = None
        self.armed = self.contact = False
        self.last_seen = 0.0
        self.update()

    def score(self):
        shape = GUIDES[self.guide]
        self.coverage = 0
        if not shape:
            return
        samples = hits = 0
        image = self.ink.images[0]
        for start, end in zip(shape, shape[1:] + shape[:1]):
            a, b = QPointF(*start), QPointF(*end)
            count = max(1, round(math.dist(start, end) / 9))
            for i in range(count):
                p = a + (b - a) * (i / count)
                samples += 1
                # A small neighbourhood lets thin strokes trace a dashed guide.
                x, y = round(p.x()), round(p.y())
                if any(
                    image.pixel(x + dx, y + dy) >> 24 for dx in range(-16, 17, 4) for dy in range(-16, 17, 4)
                ):
                    hits += 1
        self.coverage = round(100 * hits / samples)

    def action(self, name):
        self.finish()
        if name in COLORS:
            self.color, self.erase = name, False
        elif name in ("Pen", "Eraser"):
            self.erase = name == "Eraser"
        elif name == "Size":
            self.size = {3: 6, 6: 11, 11: 17, 17: 3}[self.size]
        elif name == "View":
            self.view = {"Mirror": "Paper", "Paper": "Night", "Night": "Mirror"}[self.view]
            self.frame = None
        elif name == "Guide":
            names = list(GUIDES)
            self.guide = names[(names.index(self.guide) + 1) % len(names)]
            self.score()
        elif name in ("Undo", "Redo", "Clear"):
            self.ink.edit(name)
            self.score()
            if name == "Clear":
                self.message("Cleared   ·   Undo brings it back")
        elif name == "Save":
            try:
                folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)
                if not folder:
                    raise OSError("No Pictures folder")
                self.ink.export(folder, self.view == "Paper")
                self.message("Saved to Pictures / JARVIS Whiteboards")
            except OSError:
                self.message("Could not save to Pictures")
        elif name == "Exit":
            self.close()
            return
        self.update()

    def point(self, p, down, first, source):
        self.cursor_pos = p
        self.hover = next((key for key, rect in self.tools.items() if rect.contains(p)), None)
        if not down:
            self.finish()
        elif first and self.hover:
            self.action(self.hover)
        elif not QRectF(0, 130, W, 540).contains(p):
            self.finish()
        elif first:
            self.ink.start(
                p, None if self.erase else self.color, self.size * 4 + 16 if self.erase else self.size
            )
            self.pointer_source = source
        elif self.pointer_source == source:
            self.ink.extend(p)
        self.update()

    def hand(self, event):
        now = event.captured_at or time.monotonic()
        if self.mouse_down:
            return
        if self.isMinimized() or not self.isVisible():
            self.interrupt()
            self.frame = None
            return
        self.camera_status = "Show one hand"
        if not event.pointer or len(event.pinches) > 1:
            self.interrupt()
            return
        if now - self.last_seen > 0.32:
            self.interrupt()
        self.last_seen = now
        down = bool(event.pinches)
        if not down:
            self.armed = True
        if not self.armed:
            self.camera_status = "Open fingers first"
            self.update()
            return
        if down and event.ink_tip is None:
            # A tentative release frame must not pull the end of a line sideways.
            return
        rect = self.camera_rect(event.camera_aspect)
        x, y = event.ink_tip or event.pointer
        p = rect.topLeft() + QPointF(x * rect.width(), y * rect.height())
        first = down and not self.contact
        # Keep tool selection steady when the index bends towards the thumb.
        if (
            first
            and self.hover
            and self.cursor_pos is not None
            and (p - self.cursor_pos).manhattanLength() < 90
        ):
            p = self.cursor_pos
        if down and self.contact and self.cursor_pos is not None:
            delta = p - self.cursor_pos
            if delta.manhattanLength() > 260:
                self.interrupt()
                return
            p = self.cursor_pos + delta * min(0.94, 0.32 + delta.manhattanLength() / 95)
        self.contact = down
        self.point(p, down, first, "hand")
        self.camera_status = "Drawing" if self.pointer_source else "Hand tracked"

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.interrupt()
            self.mouse_down = True
            self.point(self.from_mouse(event.position()), True, True, "mouse")

    def mouseMoveEvent(self, event):
        if not self.contact:
            self.point(self.from_mouse(event.position()), self.mouse_down, False, "mouse")

    def mouseReleaseEvent(self, event):
        if self.mouse_down and event.button() == Qt.MouseButton.LeftButton:
            self.mouse_down = False
            self.finish()
            self.update()

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.close()
            return
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            action = {Qt.Key.Key_Z: "Undo", Qt.Key.Key_Y: "Redo", Qt.Key.Key_S: "Save"}.get(key)
        else:
            action = {
                Qt.Key.Key_P: "Pen",
                Qt.Key.Key_E: "Eraser",
                Qt.Key.Key_G: "Guide",
                Qt.Key.Key_B: "View",
            }.get(key)
        if action and not event.isAutoRepeat():
            self.action(action)
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        self.finish()
        self.frame = None
        self.closed.emit()
        super().closeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#050e15"))
        painter.translate(self.width() / 2, self.height() / 2)
        painter.scale(self.scale(), self.scale())
        painter.translate(-W / 2, -H / 2)
        canvas = QRectF(0, 0, W, H)
        painter.setClipRect(canvas)
        paper = self.view == "Paper"
        painter.fillRect(canvas, QColor(PAPER if paper else NIGHT))
        if self.view == "Mirror" and self.frame is not None:
            painter.drawImage(self.camera_rect(self.frame.width() / self.frame.height()), self.frame)
            painter.fillRect(canvas, QColor(1, 15, 26, 79))
        else:
            painter.setPen(QPen(QColor("#ccdce4" if paper else "#20404c"), 2))
            for y in range(144, 670, 32):
                for x in range(16, W, 32):
                    painter.drawPoint(x, y)
        if shape := GUIDES[self.guide]:
            path = QPainterPath(QPointF(*shape[0]))
            for point in shape[1:]:
                path.lineTo(QPointF(*point))
            path.closeSubpath()
            painter.setPen(QPen(QColor("#926636" if paper else "#ffda90"), 3, Qt.PenStyle.DashLine, ROUND))
            painter.drawPath(path)
        ink = self.ink.images[paper]
        if not paper:
            if self.glow_key != ink.cacheKey():
                self.glow = ink.scaled(
                    W // 10,
                    H // 10,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                self.glow_key = ink.cacheKey()
            painter.save()
            painter.setOpacity(0.68)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawImage(canvas, self.glow)
            painter.restore()
        painter.drawImage(0, 0, ink)
        painter.fillRect(QRectF(0, 0, W, 130), QColor("#0b202d"))
        painter.fillRect(QRectF(0, 670, W, 50), QColor("#0b202d"))

        def label(rect, text, color="#d5e6ed", px=16, align=CENTER):
            font = QFont("Segoe UI")
            font.setPixelSize(px)
            font.setWeight(QFont.Weight.DemiBold)
            painter.setFont(font)
            painter.setPen(QColor(color))
            painter.drawText(rect, align, text)

        left = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
        right = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight
        label(QRectF(30, 0, 190, 56), "J A R V I S", "#66efd7", 17, left)
        label(QRectF(134, 0, 280, 56), "/   Air Whiteboard", "#f2fafc", 21, left)
        label(QRectF(401, 0, 478, 56), self.camera_status, "#8de8dd", 16)
        label(
            QRectF(892, 0, 358, 56),
            "LOCAL    /    " + self.view.upper() + "    •    ESC TO EXIT",
            "#9fbcc9",
            14,
            right,
        )
        painter.fillRect(QRectF(30, 53, 1220, 1), QColor("#223c49"))
        for name, r in self.tools.items():
            chosen = (
                name == ("Eraser" if self.erase else "Pen")
                or (name == self.color and not self.erase)
                or (name == "Guide" and shape)
            )
            active = name == self.hover
            line = "#ffcd78" if active else "#5ae4d0" if chosen else "#294754"
            fill = "#264755" if active else "#124345" if chosen else "#142f3e"
            painter.setPen(QPen(QColor(line), 2 if active or chosen else 1))
            painter.setBrush(QColor(fill))
            painter.drawRoundedRect(r, 10, 10)
            if name in COLORS:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(COLORS[name][False]))
                painter.drawEllipse(r.center(), 13, 13)
                if chosen:
                    painter.setBrush(QColor(fill))
                    painter.drawEllipse(r.center(), 5, 5)
            else:
                value = {
                    "View": self.view,
                    "Size": f"{self.size} px",
                    "Guide": self.guide if shape else "Guide",
                    "Save": "PNG ↓",
                }.get(name, name)
                label(r, value, "#ffadb2" if name == "Exit" else "#c2fff1" if chosen else "#e1f1f6")
        tip = "Pinch to draw   /   Open to lift   /   Pinch a tool to select"
        if time.monotonic() < self.until:
            tip = self.notice
        elif self.hover:
            tip = {
                "Guide": "Next tracing guide",
                "View": "Switch mirror, paper or night",
                "Save": "Save ink only to Pictures",
                "Size": "Change stroke width",
                "Exit": "Close board and stop Air Mouse",
            }.get(self.hover, self.hover)
        label(QRectF(30, 670, 820, 50), tip, "#c5dfe9", 16, left)
        status = (
            f"{self.guide}    /    {self.coverage}% traced"
            if shape
            else "Free draw    /    " + ("Eraser" if self.erase else self.color)
        )
        label(QRectF(826, 670, 424, 50), status, "#ffda90" if shape else "#91eadf", 16, right)
        if self.cursor_pos is not None:
            p = self.cursor_pos
            radius = self.size * 2 + 8 if self.erase and not self.hover else 12
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for color, width in (("#102433", 4), ("#ffdf77" if self.contact else "#66ffdc", 2)):
                painter.setPen(QPen(QColor(color), width))
                painter.drawEllipse(p, radius, radius)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#ffcf62" if self.contact else "#55eddd"))
            painter.drawEllipse(p, 3.5, 3.5)
        painter.end()
