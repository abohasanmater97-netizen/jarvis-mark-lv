"""Resolution-independent Holo Screen presentation. No desktop capture."""

import math
import time
from datetime import datetime

from PyQt6.QtCore import QPointF as P
from PyQt6.QtCore import QRectF as R
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor as C
from PyQt6.QtGui import (
    QFont,
    QFontMetrics,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)
from PyQt6.QtWidgets import QWidget

from core.holo_commands import DECKS, MODE_LABELS, MODES

W, H = 1440, 900
FORMA = R(200, 85, 1218, 708)
STAGE = R(300, 143, 840, 574)
BOARD = R(125, 97, 1190, 669.375)
ICE = "#75f4fc"
GOLD = "#ffba66"
WHITE = "#dff8ff"
DIM = "#8ebacb"
CENTER = Qt.AlignmentFlag.AlignCenter
LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
NONE = Qt.PenStyle.NoPen


def font(px, mono=False):
    f = QFont("Consolas" if mono else "Segoe UI")
    f.setPixelSize(px)
    f.setWeight(QFont.Weight.DemiBold)
    return f


def text(p, r, value, px=16, color=WHITE, align=LEFT, mono=False, wrap=False):
    p.setPen(C(color))
    f = font(px, mono)
    p.setFont(f)
    if wrap:
        align = Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap
    else:
        value = QFontMetrics(f).elidedText(str(value), Qt.TextElideMode.ElideRight, int(r.width()))
    p.drawText(r, align, str(value))


def segment(p, a, b, c, width=1):
    p.setPen(QPen(C(c), width))
    p.drawLine(P(*a), P(*b))


def plate(p, r, edge="#26627a", fill="#e20a2333", cut=10):
    x, y, w, h = r.getRect()
    p.setPen(QPen(C(edge), 1))
    p.setBrush(C(fill))
    p.drawPolygon(
        QPolygonF(
            [
                P(x, y + cut),
                P(x + cut, y),
                P(x + w, y),
                P(x + w, y + h - cut),
                P(x + w - cut, y + h),
                P(x, y + h),
            ]
        )
    )


def background():
    pix = QPixmap(W, H)
    pix.fill(C("#030c16"))
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    grad = QRadialGradient(P(720, 420), 820)
    for t, tone in ((0, "#104150"), (0.42, "#092332"), (0.82, "#051322"), (1, "#030c16")):
        grad.setColorAt(t, C(tone))
    p.fillRect(R(0, 0, W, H), grad)
    for i in range(0, W, 40):
        segment(p, (i, 0), (i, H), "#101f90b0")
    for i in range(0, H, 40):
        segment(p, (0, i), (W, i), "#111f90b0")
    for i in range(-15, 16):
        segment(p, (720 + i * 19, 500), (720 + i * 104, 824), "#233595ac")
    for i in range(1, 14):
        y = 500 + 1.8 * i * i
        segment(p, (0, y), (W, y), "#233595ac")
    for i in range(138):
        x, y = (i * 97) % W, (i * i * 43 + 91) % H
        p.fillRect(R(x, y, 2, 2), C("#475fc9de"))
    p.end()
    return pix


class Companion(QWidget):
    """Presentation-only output. No camera frames, notes or mailbox cards."""

    def __init__(self, owner):
        super().__init__(owner, Qt.WindowType.Window)
        self.setWindowTitle("JARVIS • Presentation display")
        self.owner = owner

    def paintEvent(self, event):
        p = QPainter(self)
        w = self.owner
        p.fillRect(self.rect(), C("#040e19"))
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        scale = min(self.width() / W, self.height() / H)
        p.translate(self.width() / 2, self.height() / 2)
        p.scale(scale, scale)
        p.translate(-W / 2, -H / 2)
        p.drawPixmap(0, 0, w.bg)
        if w.mode == "Whiteboard":
            p.drawImage(R(80, 90, 1280, 720), w.board.ink.images[0])
        elif (
            w.mode in {"Engineering", "Education", "Workshop", "Earth"}
            and w.cache_key
            and w.cache_key[0] == id(w.canvas)
        ):
            text(p, R(100, 22, 1240, 56), w.title, 32, ICE, CENTER)
            p.save()
            p.translate(W / 2, 445)
            p.scale(1.27, 1.27)
            p.translate(-STAGE.center())
            w.ring(p)
            p.drawPixmap(STAGE.topLeft(), w.cache)
            if w.mode == "Earth" and w.satellites:
                w.orbits(p)
            p.restore()
            text(p, R(110, 824, 1220, 44), w.detail()[0], 21, GOLD, CENTER)
        else:
            text(p, R(100, 390, 1240, 120), "Presentation paused", 32, ICE, CENTER)
        p.end()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)


class HoloView:
    def factor(self):
        return min(self.width() / W, self.height() / H)

    def local(self, point):
        return (point - P(self.width() / 2, self.height() / 2)) / self.factor() + P(W / 2, H / 2)

    def camera_rect(self, aspect):
        """Fill the window, including the margins outside the fixed HUD."""
        scale = max(self.width() / aspect, self.height()) / self.factor()
        w, h = scale * aspect, scale
        return R((W - w) / 2, (H - h) / 2, w, h)

    def project(self, point, aspect):
        x, y = point
        if self.mirror:
            area = self.camera_rect(aspect)
            return area.topLeft() + P(x * area.width(), y * area.height())
        return P(max(0, min(1, (x - 0.1) / 0.8)) * W, max(0, min(1, (y - 0.1) / 0.8)) * H)

    def draw_hands(self, p):
        """Draw only the current frame's joints, even over an opaque model."""
        p.save()
        color = C(GOLD if self.drag or self.pair else ICE)
        for hand in self.landmarks:
            points = [self.project(pt, self.frame.width() / self.frame.height()) for pt in hand]
            skeleton = QPainterPath()
            for chain in (
                (0, 1, 2, 3, 4),
                (0, 5, 9, 13, 17, 0),
                (5, 6, 7, 8),
                (9, 10, 11, 12),
                (13, 14, 15, 16),
                (17, 18, 19, 20),
            ):
                skeleton.moveTo(points[chain[0]])
                for i in chain[1:]:
                    skeleton.lineTo(points[i])
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(C("#90052030"), 4))
            p.drawPath(skeleton)
            p.setPen(QPen(color, 1.4))
            p.drawPath(skeleton)
            p.setBrush(C("#071c2a"))
            for i, pt in enumerate(points):
                r = 4 if i in (0, 4, 8, 12, 16, 20) else 2
                p.drawEllipse(pt, r, r)
            if self.pose == "fist":
                fraction = (time.monotonic() - self.pose_at) / 0.32
                p.setPen(QPen(C(GOLD), 3))
                p.drawArc(
                    R(points[0].x() - 18, points[0].y() - 18, 36, 36),
                    1440,
                    -round(5760 * min(1, max(0, fraction))),
                )
        p.restore()

    def button(self, p, r, name, key, active=False, accent=False, px=15):
        self.targets.append((r, key))
        hover = self.pos is not None and r.contains(self.pos)
        glow = GOLD if accent else ICE
        plate(
            p, r, glow if active or hover else "#2a5c71", "#de124759" if active or hover else "#df091d2c", 7
        )
        if active:
            p.fillRect(R(r.x() + 7, r.bottom() - 2, r.width() - 14, 2), C(glow))
        text(p, r, name, px, glow if active or accent or hover else WHITE, CENTER)

    def _layer(self, p, name, area, state, draw):
        """Reuse unchanged HUD artwork and its hit boxes. Never cache webcam pixels here."""
        if not self.live:
            draw(p)
            return
        if not hasattr(self, "_layers"):
            self._layers = {}
        scale = self.factor() * self.devicePixelRatioF()
        key = (area, state, scale)
        cached = self._layers.get(name)

        def hover(targets):
            if self.pos is not None:
                return tuple(i for i, (rect, _) in enumerate(targets) if rect.contains(self.pos))
            return ()

        if cached and cached[0] == key and cached[1] == hover(cached[2]):
            _, _, targets, pix = cached
            self.targets.extend(targets)
        else:
            start = len(self.targets)
            pix = QPixmap(math.ceil(area.width() * scale), math.ceil(area.height() * scale))
            pix.setDevicePixelRatio(scale)
            pix.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pix)
            try:
                painter.setRenderHints(p.renderHints())
                painter.translate(-area.topLeft())
                draw(painter)
            finally:
                painter.end()
            targets = self.targets[start:]
            self._layers[name] = key, hover(targets), targets, pix
        p.drawPixmap(area.topLeft(), pix)

    def _ticks(self, p):
        p.save()
        p.setClipRect(R(300, 155, 840, 553))
        p.translate(STAGE.center() + self.shift * 0.5)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for r, color in ((241, "#22498c9d"), (265, "#4864cce3"), (274, "#4246a3bd"), (308, "#263e8fa5")):
            p.setPen(QPen(C(color), 1))
            p.drawEllipse(P(), r, r)
        for i in range(144):
            if i % 36 not in (0, 1, 35):
                segment(
                    p,
                    (0, 277),
                    (0, 290 if i % 6 == 0 else 281),
                    "#6094d9e4" if i % 6 == 0 else "#403ebabf",
                    1.3,
                )
            p.rotate(2.5)
        p.restore()

    def ring(self, p):
        if self.shift.isNull():
            self._layer(p, "ticks", STAGE, (), self._ticks)
        else:
            self._ticks(p)
        p.save()
        p.setClipRect(R(300, 155, 840, 553))
        p.translate(STAGE.center() + self.shift * 0.5)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.rotate((time.monotonic() - self.started) * 3 % 360)
        for i in range(4):
            for r, start, angle, color, width in (
                (265, 4, 22, "#70c9df", 2.2),
                (298, 12, 41, "#2d819b", 1.2),
                (298, 53, 6, GOLD, 3),
                (249, 26, 32, "#227495", 1),
            ):
                p.setPen(QPen(C(color), width))
                p.drawArc(R(-r, -r, 2 * r, 2 * r), start * 16, angle * 16)
            p.rotate(90)
        p.restore()

    def orbits(self, p):
        import numpy as np

        center = STAGE.topLeft() + self.shift + self.globe.center_pixel()
        radius = 0.43 * self.globe.height() * self.globe.zoom
        p.save()
        p.setClipRect(STAGE)
        p.translate(center)
        for i, inclination in enumerate((0.35, 1.15)):
            angle = np.linspace(0, math.tau, 151)
            points = np.column_stack(
                (np.cos(angle), np.sin(angle) * math.cos(inclination), np.sin(angle) * math.sin(inclination))
            )
            xyz = (points @ self.globe.projection()) * radius * (1.23 + 0.12 * i)
            visible = (xyz[:, 2] >= 0) | (np.hypot(xyz[:, 0], xyz[:, 1]) >= radius)
            p.setPen(QPen(C(ICE if i else GOLD), 1.6, Qt.PenStyle.DashLine))
            for a, b, valid in zip(xyz, xyz[1:], visible):
                if valid:
                    p.drawLine(P(a[0], -a[1]), P(b[0], -b[1]))
            n = int((time.monotonic() - self.started) * (12 - 3 * i) + 42 * i) % 150
            if visible[n]:
                x, y, _ = xyz[n]
                p.setBrush(C(ICE if i else GOLD))
                p.drawEllipse(P(x, -y), 6, 6)
                text(p, R(x + 10, -y - 14, 102, 26), f"SIM • 0{i + 1}", 13, WHITE, LEFT, True)
        p.restore()

    def render_stage(self, p):
        if self.mode == "Forma":
            plate(p, R(20, 85, 166, 708), "#327888", "#ec061c2c")
            text(p, R(30, 99, 146, 44), "F O R M A", 20, ICE, CENTER)
            status = (
                self.forma_view.bridge.status
                if self.forma_view
                else "Offline"
                if self.forma_error
                else "Loading"
            )
            text(
                p, R(26, 140, 154, 30), status.upper(), 14, ICE if status == "Synced" else GOLD, CENTER, True
            )
            for i, (dest, label) in enumerate(
                (
                    ("today", "Overview"),
                    ("schedule", "Schedule"),
                    ("water", "Water"),
                    ("training", "Training"),
                    ("nutrition", "Nutrition"),
                    ("progress", "Progress"),
                    ("settings", "Settings"),
                )
            ):
                active = self.forma_view and self.forma_view.bridge.section_name == dest
                self.button(
                    p, R(33, 190 + i * 70, 140, 56), label, "forma " + dest, active, dest == "water", 17
                )
            self.button(p, R(33, 707, 140, 61), "Refresh", "forma:refresh", px=16)
            plate(p, FORMA.adjusted(-3, -3, 3, 3), "#327888", "#d4081826")
            if not self.forma_view:
                text(p, FORMA, self.forma_error or "Opening your Forma workspace…", 21, WHITE, CENTER)
                if self.forma_error:
                    self.button(p, R(685, 505, 250, 56), "Try again", "forma", px=18)
            return
        if self.mode == "Research":
            self.research.draw(self, p)
            return
        if self.mode == "Whiteboard":
            pixmap = self.board.grab()
            p.drawPixmap(BOARD, pixmap, R(pixmap.rect()))
            self.button(p, R(1341, 358, 82, 55), "To 3D", "extrude", accent=True)
            self.button(p, R(1341, 424, 82, 48), "Save", "save")
            return
        if self.mode in {"Mission", "Computer"}:
            self.information(p)
            return
        self.ring(p)
        canvas = self.canvas
        key = (id(canvas), canvas.lon, canvas.lat, canvas.zoom, canvas.pan_x, canvas.pan_y)
        if self.dirty or self.cache_key != key:
            self.cache = QWidget.grab(canvas)
            self.cache_key = key
            self.dirty = False
        p.drawPixmap(STAGE.topLeft() + self.shift, self.cache)
        if self.mode == "Earth" and self.satellites:
            self.orbits(p)
        if self.mode == "Education" and self.graph:
            self.plot(p)
        title = self.title
        if self.mirror and self.frame is not None:
            plate(p, R(354, 74, 732, 80), "#70408191", "#bd051420")
            plate(p, R(466, 716, 508, 32), "#70408191", "#bd051420")
        text(p, R(352, 79, 736, 48), title, 27, WHITE, CENTER)
        if self.mode != "Earth":
            text(
                p,
                R(400, 126, 640, 22),
                f"{len(self.scene.parts):02} PARTS    /    {len(self.scene.links):02} LINKS    /    {self.model.display_mode.upper()}",
                14,
                ICE,
                CENTER,
                True,
            )
        else:
            text(p, R(400, 126, 640, 22), "LOCAL ATLAS    /    TYPE A CITY OR COUNTRY", 14, ICE, CENTER, True)
        strip = R(329, 714, 782, 36)
        text(
            p,
            strip,
            f"AZ {canvas.lon:+06.1f}°     EL {canvas.lat:+05.1f}°     ZOOM {canvas.zoom:.2f}×",
            15,
            DIM,
            CENTER,
            True,
        )
        for name in ("Library", "Inspect", "Control"):
            if name not in self.hidden:
                x, y = self.layout_pos[name]
                bounds = R(x - 2, y - 2, 280, self.height_for(name) + 4)
                if name == "Library":
                    state = (self.mode, self.page, self.model.selection, self.globe_label, id(self.scene))
                elif name == "Inspect":
                    state = self.detail()
                else:
                    state = self.tool_rows()
                self._layer(p, name, bounds, state, lambda painter: self.card(painter, name))
        if self.hidden:
            self.button(p, R(20, 710, 146, 40), "Restore panels", "restore")
        if self.mode in DECKS:
            buttons = DECKS[self.mode]
            for i, (name, key) in enumerate(buttons):
                self.button(p, R(416 + i * 154, 752, 146, 41), name, key, self.subject == key)
        elif self.mode == "Earth":
            for i, key in enumerate(("London", "Tokyo", "Cairo", "New York")):
                self.button(p, R(416 + i * 154, 752, 146, 41), key, "place:" + key)
        elif self.mode == "Memory":
            self.button(p, R(622, 752, 196, 41), "Refresh memory", "memory")

    def card(self, p, name):
        x, y = self.layout_pos[name]
        height = {"Library": 439, "Inspect": 266, "Control": 270}[name]
        r = R(x, y, 276, height)
        self.targets.append((r, "block"))
        plate(p, r, "#376c81", "#ed071b2b", 15)
        cap = R(x, y, 276, 48)
        self.targets.append((cap, "drag:" + name))
        segment(p, (x + 12, y + 48), (x + 263, y + 48), "#28546a")
        segment(p, (x + 16, y), (x + 91, y), ICE, 2)
        label = {"Library": "01   /   INDEX", "Inspect": "02   /   INTEL", "Control": "03   /   TOOLS"}[name]
        text(p, R(x + 18, y, 225, 48), label, 16, ICE, LEFT, True)
        for j in range(3):
            segment(p, (x + 239, y + 19 + 5 * j), (x + 257, y + 19 + 5 * j), DIM)
        if name == "Library":
            rows = self.rows()
            self.page = min(self.page, max(0, (len(rows) - 1) // 7))
            for i, (title, key, selected) in enumerate(rows[self.page * 7 : self.page * 7 + 7]):
                rect = R(x + 10, y + 55 + 46 * i, 256, 43)
                self.targets.append((rect, key))
                hovered = self.pos is not None and rect.contains(self.pos)
                if selected or hovered:
                    p.fillRect(rect, C("#184658"))
                    p.fillRect(R(rect.x(), rect.y(), 3, 43), C(GOLD if selected else ICE))
                text(
                    p,
                    rect.adjusted(11, 0, 0, 0),
                    f"{self.page * 7 + i + 1:02}",
                    14,
                    GOLD if selected else DIM,
                    LEFT,
                    True,
                )
                text(p, rect.adjusted(44, 0, -6, 0), title, 16, WHITE)
            self.button(p, R(x + 15, y + 387, 68, 38), "‹", "prevpage", px=24)
            self.button(p, R(x + 193, y + 387, 68, 38), "›", "nextpage", px=24)
            text(
                p,
                R(x + 82, y + 387, 110, 38),
                f"{self.page + 1} / {max(1, math.ceil(len(rows) / 7))}",
                16,
                DIM,
                CENTER,
                True,
            )
        elif name == "Inspect":
            title, body = self.detail()
            text(p, R(x + 18, y + 58, 242, 34), title, 19, GOLD)
            text(p, R(x + 18, y + 99, 241, 111), body, 16, WHITE, wrap=True)
            self.button(p, R(x + 15, y + 214, 246, 38), "Explain this", "explain")
        else:
            for i, (label, key, on) in enumerate(self.tool_rows()):
                self.button(p, R(x + 12 + (i % 2) * 129, y + 60 + (i // 2) * 50, 122, 43), label, key, on)

    def plot(self, p):
        r = R(362, 226, 716, 414)
        plate(p, r, "#308aa1", "#fb071926")
        text(p, R(400, 238, 640, 40), f"y = sin({self.frequency}x)     /     0 to 2π", 21, ICE)
        for i in range(9):
            segment(p, (400 + i * 80, 300), (400 + i * 80, 556), "#255064")
        for i in range(5):
            segment(p, (400, 300 + i * 64), (1040, 300 + i * 64), DIM if i == 2 else "#255064")
        path = QPainterPath(P(400, 428))
        for i in range(641):
            path.lineTo(400 + i, 428 - 120 * math.sin(self.frequency * i * math.tau / 640))
        p.setPen(QPen(C(GOLD), 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        self.button(p, R(415, 581, 142, 42), "−  Frequency", "slower")
        self.button(p, R(565, 581, 142, 42), "+  Frequency", "faster")
        self.button(p, R(893, 581, 142, 42), "Back to 3D", "graph")

    def information(self, p):
        if self.mode == "Mission":
            text(p, R(100, 106, 1140, 60), "Mission control", 36)
            self.button(p, R(1150, 113, 192, 44), "Refresh sources", "mission")
            rows = self.updates
            for i, (title, body) in enumerate(rows[self.page * 6 : self.page * 6 + 6]):
                r = R(96, 185 + i * 91, 1248, 82)
                plate(p, r)
                text(p, r.adjusted(22, 0, -964, 0), title, 18, ICE)
                text(p, r.adjusted(293, 13, -24, -9), body, 17, WHITE, wrap=True)
            if not rows:
                text(p, STAGE, "No updates yet. Refresh to check configured sources.", 21, DIM, CENTER)
            self.button(p, R(573, 755, 140, 40), "Previous", "prevpage")
            self.button(p, R(726, 755, 140, 40), "Next", "nextpage")
        else:
            self.ring(p)
            plate(p, R(396, 228, 648, 401))
            text(p, R(440, 255, 560, 52), "Extended desktop", 31, WHITE, CENTER)
            text(
                p,
                R(436, 326, 568, 117),
                "Air Mouse controls Windows across your displays. Pinch to click or hold to drag. Starting it closes Holo Screen and hands the camera to the desktop.",
                19,
                DIM,
                wrap=True,
            )
            self.button(p, R(460, 467, 248, 58), "Practice first", "practice")
            self.button(p, R(725, 467, 251, 58), "Start Air Mouse", "desktop", accent=True)
            text(p, R(440, 550, 560, 41), "CTRL + ALT + F10    /    STOP CAMERA", 17, GOLD, CENTER, True)

    def overlays(self, p):
        if self.popup == "reader":
            self.research.reader(self, p)
        elif self.popup == "keyboard":
            plate(p, R(290, 331, 860, 438), "#51b6c7", "#fc071822")
            label = (
                "PUBLIC WEB SEARCH   /   ENTER A TOPIC"
                if self.mode == "Research"
                else "LOCAL CONSOLE   /   MODEL, CITY OR WORKSPACE"
            )
            text(p, R(325, 349, 785, 40), label, 16, ICE, LEFT, True)
            plate(p, R(325, 400, 790, 55))
            text(p, R(345, 400, 745, 55), self.typed[-48:] + "▏", 20)
            for i, row in enumerate(("1234567890", "QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM")):
                for j, c in enumerate(row):
                    self.button(p, R(720 - len(row) * 38 + j * 76, 467 + 57 * i, 70, 50), c, "type:" + c)
            for i, (s, k) in enumerate(
                (("Close", "keyboard"), ("Space", "type: "), ("Backspace", "delete"), ("Run", "run"))
            ):
                self.button(p, R(334 + i * 196, 696, 188, 53), s, k, k == "run")
        elif self.popup == "menu":
            x, y = 507, 261
            plate(p, R(x, y, 426, 296), ICE, "#fa081e2b")
            text(p, R(x + 18, y + 6, 396, 37), "QUICK CONTROLS", 16, GOLD, LEFT, True)
            for i, (s, k) in enumerate(
                (
                    ("Keyboard", "keyboard"),
                    ("Reset", "reset"),
                    ("Scan", "scan"),
                    ("Whiteboard", "whiteboard"),
                    ("Earth", "earth"),
                    ("Pause", "pause"),
                    ("Restore", "restore"),
                    ("Dual display", "dual"),
                    ("Close", "menu"),
                )
            ):
                self.button(p, R(x + 12 + i % 3 * 135, y + 51 + i // 3 * 79, 129, 68), s, k)
        elif self.popup == "scan":
            plate(p, R(246, 117, 948, 635), ICE, "#fa071926")
            text(p, R(270, 126, 688, 40), "LOCAL OBJECT SCAN   /   " + self.scan_status, 17, ICE, LEFT, True)
            self.button(p, R(956, 125, 105, 40), "Rescan", "scan")
            self.button(p, R(1070, 125, 98, 40), "Close", "cancel")
            if self.snapshot is not None:
                img = self.snapshot
                factor = min(884 / img.width(), 550 / img.height())
                w, h = img.width() * factor, img.height() * factor
                area = R(720 - w / 2, 450 - h / 2, w, h)
                p.drawImage(area, img)
                for label, score, x, y, bw, bh in self.detections:
                    r = R(area.left() + x * w, area.top() + y * h, bw * w, bh * h)
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.setPen(QPen(C(GOLD), 2))
                    p.drawRect(r)
                    tag = R(r.left(), r.top(), 185, 29)
                    p.fillRect(tag, C("#e4081d27"))
                    text(p, tag, f"{label}  {score:.0%}", 15, GOLD, CENTER)
        elif self.popup == "lesson":
            plate(p, R(310, 178, 820, 542), ICE, "#fc071a2c")
            text(
                p,
                R(346, 196, 720, 48),
                f"STUDY SESSION    /    {self.lesson_page + 1} of {len(self.lesson)}",
                19,
                GOLD,
            )
            text(p, R(346, 262, 742, 361), self.lesson[self.lesson_page], 19, WHITE, wrap=True)
            for i, (name, key) in enumerate(
                (("Back", "lessonback"), ("Next", "lessonnext"), ("Close", "cancel"))
            ):
                self.button(p, R(352 + i * 245, 640, 224, 48), name, key)
        elif self.popup == "detail":
            plate(p, R(340, 250, 760, 374), ICE, "#fc071a2c")
            title, body = self.detail()
            text(p, R(372, 271, 685, 50), title, 24, GOLD)
            text(p, R(372, 340, 691, 206), body, 19, WHITE, wrap=True)
            self.button(p, R(622, 562, 196, 44), "Back", "cancel")

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        mirror = self.mirror and self.frame is not None and not self.paused
        if not mirror:
            p.fillRect(self.rect(), C("#040d16"))
        p.translate(self.width() / 2, self.height() / 2)
        p.scale(self.factor(), self.factor())
        p.translate(-W / 2, -H / 2)
        if mirror:
            # The camera covers the whole window. Shade at webcam resolution
            # instead of blending two full-screen backgrounds on every paint.
            area = self.camera_rect(self.frame.width() / self.frame.height())
            if getattr(self, "_mirror_key", None) != (self.frame.cacheKey(), area):
                image = self.frame.convertToFormat(QImage.Format.Format_RGB32)
                shade = QRadialGradient(P(image.width() / 2, image.height() / 2), 920 * image.width() / area.width())
                shade.setColorAt(0, C("#16051b2b"))
                shade.setColorAt(1, C("#b0021323"))
                painter = QPainter(image)
                painter.fillRect(image.rect(), shade)
                painter.end()
                self._mirror_key = self.frame.cacheKey(), area
                self._mirror_image = image
            # Use an opaque blit on a loaded laptop. Restore filtering as soon
            # as camera processing recovers its frame budget.
            if self.last_preview_update - self.last_frame > 0.09:
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
            p.drawImage(area, self._mirror_image)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.fillRect(R(0, 804, W, 96), C("#d9051420"))
        else:
            p.drawPixmap(0, 0, self.bg)
        p.setClipRect(R(0, 0, W, H))
        self.targets = []
        self.render_stage(p)
        self._layer(p, "header", R(0, 0, W, 70),
                    (self.live, self.mirror, self.tracking, self.paused), self._header)
        text(p, R(377, 0, 218, 68), self.status, 15, GOLD if self.paused else ICE, LEFT, True)
        self._layer(p, "navigation", R(0, 810, W, 54), self.mode, self._navigation)
        self._foreground(p, mirror)
        p.end()

    def _header(self, p):
        p.fillRect(R(0, 0, W, 68), C("#ef051420"))
        segment(p, (0, 68), (W, 68), "#28586b")
        p.setPen(QPen(C(ICE), 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for radius, offset, length in ((22, 28, 120), (22, 208, 120), (15, 110, 260), (8, 0, 360)):
            p.drawArc(R(44 - radius, 34 - radius, 2 * radius, 2 * radius), offset * 16, length * 16)
        text(p, R(84, 0, 289, 68), "J A R V I S    /    HOLO", 22, WHITE)
        for i, (s, k, on) in enumerate(
            (
                ("Camera", "camera", self.live),
                ("Mirror", "mirror", self.mirror),
                ("Parallax", "track", self.tracking),
                ("Scan", "scan", False),
                ("Console", "keyboard", False),
                ("Menu", "menu", False),
                ("Display", "display", False),
                ("Resume" if self.paused else "Pause", "pause", self.paused),
                ("Exit", "close", False),
            )
        ):
            self.button(p, R(595 + i * 93, 14, 87, 40), s, k, on, k == "close", 14)

    def _navigation(self, p):
        pitch = (W - 39) / len(MODES)
        for i, mode in enumerate(MODES):
            r = R(23 + i * pitch, 812, pitch - 7, 49)
            self.button(p, r, MODE_LABELS[i], mode.lower(), mode == self.mode, px=16)

    def _foreground(self, p, mirror):
        line = (
            self.hint
            if self.until > time.monotonic()
            else "Pinch to grab    /    Two pinches to zoom + twist    /    M for menu    /    Fist to pause"
        )
        if self.mode == "Forma" and self.until <= time.monotonic():
            line = "Pinch to select   /   Pinch and drag to scroll   /   Tap a field to type   /   Wait for Synced before closing"
        if self.mode == "Research" and self.until <= time.monotonic():
            line = "Pinch and drag a card to move it    /    Tap to inspect    /    Two pinches on an open photo to zoom"
            if self.research.videos and self.research.show_videos and not self.popup:
                line = "Tap video to play or pause    /    Pinch and drag to move    /    Spread two pinches to resize"
                if self.pos is not None:
                    target = self.target(self.pos).removeprefix("research-card:").split(":")[0]
                    if target in self.research.videos:
                        asset = self.research.videos[target].asset
                        line = asset.credit + "    /    " + asset.title
        text(p, R(27, 864, 1190, 34), line, 15, GOLD if self.until > time.monotonic() else DIM)
        text(p, R(1210, 864, 203, 34), datetime.now().strftime("%H:%M:%S   LOCAL"), 15, ICE, RIGHT, True)
        if self.popup:
            self.targets = []
            p.fillRect(R(0, 0, W, H), C("#a0000a13"))
            self.overlays(p)
        if mirror and self.landmarks:
            self.draw_hands(p)
        if self.pos is not None and self.from_hand:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(C("#b2061522"), 6))
            p.drawEllipse(self.pos, 14, 14)
            p.setPen(QPen(C(GOLD if self.drag else ICE), 2.5))
            p.drawEllipse(self.pos, 14, 14)
            p.drawEllipse(self.pos, 3, 3)
