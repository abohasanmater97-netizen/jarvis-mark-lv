"""Desktop communications panel. All drawing stays on the Qt thread."""

from datetime import datetime
import re
import threading
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import (
    QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF,
    QTextBlockFormat, QTextCharFormat, QTextCursor, QTextOption,
)
from PyQt6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QStackedWidget, QTextEdit, QVBoxLayout, QWidget,
)

CYAN = "#54e5ff"
AMBER = "#ffbd6b"
ICE = "#d3ecf5"
MIST = "#8fadc2"
EDGE = "#22465b"
INK = "#061421"


def font(size, bold=False, face="Consolas", spacing=0):
    f = QFont(face)
    f.setPixelSize(size)
    f.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
    f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    return f


def icon(name, color):
    """Small vector controls, drawn at twice their display resolution."""
    pix = QPixmap(40, 40)
    pix.setDevicePixelRatio(2)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(color), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    shapes = {
        "pulse": [(1, 11), (5, 11), (8, 3), (11, 17), (14, 8), (16, 11), (19, 11)],
        "send": [(2, 3), (18, 10), (2, 17), (5, 10), (2, 3), (5, 10), (12, 10)],
        "refresh": [(12, 7), (17, 7), (17, 2)],
        "upload": [(5, 8), (10, 3), (15, 8), (10, 3), (10, 13)],
        "prompt": [(3, 4), (9, 10), (3, 16)],
    }
    if name in shapes:
        p.drawPolyline(QPolygonF([QPointF(*pt) for pt in shapes[name]]))
    if name == "phone":
        path = QPainterPath(QPointF(4, 2))
        path.cubicTo(0, 3, 3, 10, 7, 14)
        path.cubicTo(12, 18, 17, 19, 18, 15)
        for x, y in [(14, 12), (11, 14), (6, 9), (8, 6), (5, 2)]:
            path.lineTo(x, y)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "upload":
        p.drawPolyline(QPolygonF([QPointF(*pt) for pt in [(3, 13), (3, 17), (17, 17), (17, 13)]]))
    elif name == "prompt":
        p.drawLine(10, 16, 17, 16)
    elif name == "refresh":
        p.drawArc(QRectF(3, 3, 14, 14), 30 * 16, 311 * 16)
    elif name == "stop":
        p.drawRoundedRect(QRectF(4, 4, 12, 12), 2, 2)
        p.fillRect(QRectF(8, 8, 4, 4), QColor(color))
    elif name in ("mic", "off"):
        p.drawRoundedRect(QRectF(7, 2, 6, 11), 3, 3)
        p.drawArc(QRectF(4, 4, 12, 12), 180 * 16, 180 * 16)
        p.drawLine(10, 16, 10, 19)
        if name == "off":
            p.drawLine(2, 2, 18, 18)
    p.end()
    return QIcon(pix)


def section(name, glyph):
    bar = QWidget()
    bar.setFixedHeight(24)
    bar.setStyleSheet("background:transparent")
    row = QHBoxLayout(bar)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(8)
    symbol = QLabel()
    symbol.setPixmap(icon(glyph, CYAN).pixmap(17, 17))
    row.addWidget(symbol)
    label = QLabel(name)
    label.setFont(font(12, True, spacing=1.4))
    label.setStyleSheet(f"color:{ICE}")
    row.addWidget(label)
    line = QWidget()
    line.setFixedHeight(1)
    line.setStyleSheet(f"background:{EDGE}")
    row.addWidget(line, 1)
    ticks = QLabel("///")
    ticks.setStyleSheet("color:#40718c")
    ticks.setFont(font(12, True, spacing=2))
    row.addWidget(ticks)
    return bar


class Rail(QWidget):
    def paintEvent(self, event):
        p = QPainter(self)
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0, QColor("#0a1e2e"))
        g.setColorAt(.5, QColor("#03111c"))
        g.setColorAt(1, QColor("#091d2b"))
        p.fillRect(self.rect(), g)
        p.fillRect(0, 0, 1, self.height(), QColor(EDGE))
        p.fillRect(0, 0, 2, 37, QColor(CYAN))
        p.end()


class Timeline(QTextEdit):
    """Selectable, bounded activity history. Incoming text is never interpreted as HTML."""
    _sig = pyqtSignal(str)
    received = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ai_name_lc = "jarvis"
        self.setReadOnly(True)
        self.setMinimumHeight(60)
        self.setFont(font(14, face="Segoe UI"))
        self.setStyleSheet(f"""
            QTextEdit {{background:{INK}; color:{ICE}; border:none; padding:4px 8px;
                        selection-background-color:#216683}}
            QScrollBar:vertical {{background:#0b2637; width:4px; border:none}}
            QScrollBar::handle:vertical {{background:#34708f; min-height:20px}}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{height:0}}
        """)
        self.document().setMaximumBlockCount(600)
        self._sig.connect(self._entry)
        self._arrival = QVariantAnimation(self)
        self._arrival.setDuration(580)
        self._arrival.setStartValue(1.0)
        self._arrival.setEndValue(0.0)
        self._arrival.valueChanged.connect(lambda _: self.viewport().update())

    def paintEvent(self, event):
        super().paintEvent(event)
        # Follow Qt's laid-out blocks rather than estimating line heights. Only
        # decorate visible entries, including wrapped messages and Arabic text.
        if self.document().isEmpty():
            return
        p = QPainter(self.viewport())
        block = self.cursorForPosition(self.viewport().rect().topLeft()).block()
        while block.isValid():
            top = self.cursorRect(QTextCursor(block)).top()
            if top > self.viewport().height():
                break
            fmt = block.blockFormat()
            if fmt.leftMargin() > 0:
                end = QTextCursor(block)
                end.movePosition(QTextCursor.MoveOperation.EndOfBlock)
                bottom = self.cursorRect(end).bottom()
                p.fillRect(9, top + 2, 1, max(1, bottom - top - 3), QColor(EDGE))
            elif fmt.topMargin() > 0:
                if block != self.document().begin():
                    p.fillRect(5, top - 4, self.viewport().width() - 11, 1, QColor("#122e40"))
                if block.next() == self.document().lastBlock():
                    level = self._arrival.currentValue() or 0.0
                    c = QColor(CYAN)
                    c.setAlpha(int(level * 84))
                    p.fillRect(6, top - 4, int(self.viewport().width() * (1 - level)), 1, c)
            block = block.next()
        p.end()

    def append_log(self, text):
        self._sig.emit(text)

    def _entry(self, text):
        tag, sep, body = text.partition(":")
        if not sep or len(tag) > 20 or "\n" in tag:
            tag, body = "System", text
        tag = tag.strip().upper()
        key = tag.casefold()
        if key in ("jarvis", self._ai_name_lc):
            color, marker = CYAN, "◈"
        elif key in ("you", "[web]", "user"):
            color, marker = AMBER, "◆"
        elif key in ("err", "error", "warning"):
            color, marker = "#ff8584", "▲"
        elif key in ("file", "jobs", "agenda"):
            color, marker = "#68e1be", "▣"
        else:
            color, marker = MIST, "◇"
        self.add_record("SYSTEM" if key == "sys" else tag, body.strip(), datetime.now().strftime("%H:%M:%S"),
                        color, marker)
        self.received.emit()
        if self.isVisible():
            self._arrival.stop()
            self._arrival.start()

    def add_record(self, label, body, stamp, color, marker="◈"):
        scroll = self.verticalScrollBar()
        follow = scroll.maximum() - scroll.value() < 6
        cursor = QTextCursor(self.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.beginEditBlock()
        block = QTextBlockFormat()
        block.setTopMargin(11)
        block.setBottomMargin(3)
        tab = QTextOption.Tab()
        tab.position = max(170, self.viewport().width() - 20)
        tab.type = QTextOption.TabType.RightTab
        block.setTabPositions([tab])
        if self.document().isEmpty():
            cursor.setBlockFormat(block)
        else:
            cursor.insertBlock(block)
        style = QTextCharFormat()
        style.setForeground(QColor(color))
        style.setFont(font(12, True, spacing=.75))
        cursor.insertText(f"{marker}  {label}", style)
        if stamp:
            style.setForeground(QColor("#7899ae"))
            style.setFont(font(11))
            cursor.insertText("\t" + stamp, style)
        block = QTextBlockFormat()
        block.setLeftMargin(19)
        block.setBottomMargin(9)
        cursor.insertBlock(block)
        style.setForeground(QColor(ICE if color != MIST else "#adc9d7"))
        style.setFont(font(14, face="Segoe UI"))
        cursor.insertText(body, style)
        cursor.endEditBlock()
        if follow:
            scroll.setValue(scroll.maximum())


class Channels(QWidget):
    loaded = pyqtSignal(int, str)
    expand = pyqtSignal(str)

    def __init__(self, log):
        super().__init__()
        self.serial = 0
        self.setMinimumHeight(145)
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        tabs = QHBoxLayout()
        tabs.setSpacing(0)
        col.addLayout(tabs)
        self.toolbar = QWidget()
        tools = QHBoxLayout(self.toolbar)
        tools.setContentsMargins(8, 6, 5, 6)
        self.heading = QLabel("SAVED CALLS")
        self.heading.setFont(font(11, True, spacing=.6))
        self.heading.setStyleSheet(f"color:{AMBER};background:transparent")
        tools.addWidget(self.heading)
        tools.addStretch()
        self.report = ""
        self.open_button = QPushButton("EXPAND")
        self.open_button.clicked.connect(lambda: self.expand.emit(self.report))
        refresh = QPushButton(icon("refresh", CYAN), "")
        refresh.setAccessibleName("Refresh notes")
        refresh.setToolTip("Refresh saved calls")
        refresh.clicked.connect(self.fetch)
        for button in (self.open_button, refresh):
            button.setFont(font(11, True))
            button.setFixedHeight(24)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setStyleSheet(f"""
                QPushButton {{color:{CYAN};background:#0c2334;border:1px solid {EDGE};padding:0 8px}}
                QPushButton:hover {{border-color:{CYAN}}}
            """)
            tools.addWidget(button)
        col.addWidget(self.toolbar)
        self.pages = QStackedWidget()
        col.addWidget(self.pages, 1)
        self.pages.addWidget(log)
        self.notes = Timeline()
        self.pages.addWidget(self.notes)
        self.tabs = []
        self.unseen = 0
        for name, symbol, color in (("ACTIVITY LOG", "pulse", CYAN), ("CALL NOTES", "phone", AMBER)):
            button = QPushButton(icon(symbol, color), " " + name)
            button.setCheckable(True)
            button.setFixedHeight(38)
            button.setFont(font(12, True, spacing=.5))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setStyleSheet(f"""
                QPushButton {{background:#061522;color:{MIST};border:none;border-bottom:1px solid {EDGE}}}
                QPushButton:hover {{color:white;background:#103144}}
                QPushButton:checked {{background:#0c2a3c;color:{color};border-bottom:2px solid {color}}}
            """)
            tabs.addWidget(button, 1)
            self.tabs.append(button)
        self.tabs[0].clicked.connect(self.activity)
        self.tabs[1].clicked.connect(self.fetch)
        self.tabs[1].setToolTip("View saved call notes · click again to refresh")
        self.loaded.connect(self.display)
        log.received.connect(self._notify)
        self.activity()

    def _notify(self):
        if self.pages.currentIndex() == 1:
            self.unseen += 1
            self.tabs[0].setText(f" ACTIVITY  +{self.unseen}")

    def _select(self, page):
        self.pages.setCurrentIndex(page)
        self.toolbar.setVisible(page == 1)
        for i, button in enumerate(self.tabs):
            button.setChecked(i == page)

    def activity(self):
        self.serial += 1
        self.unseen = 0
        self.tabs[0].setText(" ACTIVITY LOG")
        self._select(0)

    def fetch(self):
        self.serial += 1
        serial = self.serial
        self._select(1)
        self.open_button.setEnabled(False)
        self.notes.setPlainText("Reading saved notes…")

        def read():
            try:
                from actions.phone import phone
                text = phone({"action": "notes"})
            except Exception:
                text = "Call notes unavailable. Select Call Notes to retry."
            try:
                self.loaded.emit(serial, text)
            except RuntimeError:
                pass  # Dashboard closed during the read.

        threading.Thread(target=read, daemon=True, name="call-notes").start()

    def display(self, serial, text):
        if serial != self.serial:
            return
        self.serial += 1
        self._select(1)
        self.report = text
        self.open_button.setEnabled(True)
        self.notes.clear()
        for record in re.split(r"\n\s*\n", text.strip()):
            header, _, detail = record.partition("\n")
            stamp, sep, caller = header.partition(" · ")
            if sep and re.match(r"^\d{2} \w+ \d{4} at ", stamp):
                self.notes.add_record("CALL", caller + "\n" + detail, stamp.replace(" at ", "  "), AMBER, "◇")
            else:
                self.notes.add_record("NOTES", record, "", AMBER, "◇")
        self.notes.verticalScrollBar().setValue(0)


def paint_transfer(canvas, zone):
    p = QPainter(canvas)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    w, h = canvas.width(), canvas.height()
    active = zone._hovering or zone._drag_over or zone.hasFocus()
    loaded = zone._current_file and not zone._drag_over
    accent = QColor("#6fe5be" if loaded else CYAN)
    r = QRectF(.5, .5, w - 1, h - 1)
    g = QLinearGradient(0, 0, w, h)
    g.setColorAt(0, QColor("#0b394c" if active else "#09283a"))
    g.setColorAt(1, QColor("#071725"))
    p.fillRect(r, g)
    p.setPen(QPen(accent if active else QColor(EDGE), 1))
    p.drawRect(r)
    for x, dx in ((1, 1), (w - 1, -1)):
        for y, dy in ((1, 1), (h - 1, -1)):
            p.setPen(QPen(accent, 1.5))
            p.drawLine(x, y, x + dx * 11, y)
            p.drawLine(x, y, x, y + dy * 8)
    p.save()
    p.translate(44, h / 2)
    p.setPen(QPen(QColor("#16475a"), 1))
    for k in range(-2, 3):
        p.drawLine(-28, 8 * k, 28, 8 * k)
        p.drawLine(8 * k, -25, 8 * k, 25)
    p.setPen(QPen(accent, 1))
    for a in range(0, 360, 120):
        p.drawArc(QRectF(-28, -28, 56, 56), int((a + zone._dash_offset * 6) * 16), 47 * 16)
    for pts, fill in (
        ([(0, -18), (16, -9), (0, 0), (-16, -9)], 70),
        ([(-16, -9), (0, 0), (0, 18), (-16, 9)], 14),
        ([(0, 0), (16, -9), (16, 9), (0, 18)], 41),
    ):
        shade = QColor(accent)
        shade.setAlpha(fill)
        p.setBrush(shade)
        p.drawPolygon(QPolygonF([QPointF(*pt) for pt in pts]))
    p.restore()
    if loaded:
        title, sub = zone.metadata
        p.setPen(QPen(QColor(ICE), 1.5))
        p.drawLine(w - 24, h // 2 - 4, w - 16, h // 2 + 4)
        p.drawLine(w - 16, h // 2 - 4, w - 24, h // 2 + 4)
    else:
        title = "Release to attach" if zone._drag_over else "Drop a file or browse"
        sub = "Media  /  Documents  /  Code"
    tw = w - 83 - (36 if loaded else 9)
    for text, offset, color, face in ((title, -21, ICE, font(15, True, "Segoe UI")),
                                       (sub, 3, "#88bace", font(12))):
        p.setFont(face)
        p.setPen(QColor(color))
        p.drawText(QRectF(83, h / 2 + offset, tw, 20), Qt.AlignmentFlag.AlignVCenter,
                   p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideMiddle, tw))
    p.end()


def control(button, glyph, text, color, bg):
    button.setText(" " + text)
    button.setFont(font(12, True, spacing=.4))
    button.setIcon(icon(glyph, color))
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setStyleSheet(f"""
        QPushButton {{background:{bg}; border:1px solid {QColor(color).darker(205).name()}; color:{color}; border-radius:3px}}
        QPushButton:hover, QPushButton:focus {{border:1px solid {color};background:#132e40}}
        QPushButton:pressed {{background:#17445b}}
    """)


class MonitorStrip(QWidget):
    """Compact instrument row. Accept immutable summaries, never screenshots."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(72)
        self.setAccessibleName("Display observations")
        self.rows = ()
        self.hide()

    def present(self, rows):
        self.rows = rows
        self.setVisible(bool(rows))
        if rows:
            self.setAccessibleDescription(" · ".join(f"{r.name} {r.activity} {r.signal}" for r in rows))
            self.update()
        else:
            self.setAccessibleDescription("")

    def paintEvent(self, event):
        if not self.rows:
            return
        with QPainter(self) as p:
            p.fillRect(self.rect(), QColor("#030e18"))
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            cell = self.width() / len(self.rows)
            for i, row in enumerate(self.rows):
                p.save()
                p.translate(i * cell, 0)
                p.setClipRect(QRectF(0, 0, cell, self.height()))
                self._instrument(p, row, cell)
                p.restore()

    @staticmethod
    def _instrument(p, row, width):
        color = QColor(AMBER if row.warning else CYAN if row.focus else "#75bbd2")
        p.setPen(QColor(EDGE))
        p.drawLine(0, 0, int(width), 0)
        p.drawLine(0, 10, 0, 60)
        p.fillRect(12, 0, 42, 2, color)
        p.setPen(color)
        left = 14
        if width >= 226:
            p.drawRoundedRect(QRectF(14, 19, 38, 27), 3, 3)
            p.drawLine(33, 46, 33, 51)
            p.drawLine(23, 51, 43, 51)
            p.setFont(font(15, True))
            p.drawText(QRectF(14, 19, 38, 27), Qt.AlignmentFlag.AlignCenter, f"{row.index:02}")
            left = 65
        age = max(0, int(time.monotonic() - row.changed_at))
        recent = "NOW" if age < 2 else f"{age}s" if age < 60 else f"{age // 60}m"
        room = max(1, int(width - left - 12))
        align = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        for y, label, ink, face in (
            (8, f"DISPLAY {row.index}" + ("   /   FOCUS" if row.focus else ""), color, font(11, True)),
            (24, row.activity, QColor(ICE), font(15, True, "Segoe UI")),
            (47, row.signal or row.change, color if row.signal else QColor(MIST), font(11)),
        ):
            p.setPen(ink)
            p.setFont(face)
            span = room - 40 if y == 47 and width >= 220 else room
            text = p.fontMetrics().elidedText(label, Qt.TextElideMode.ElideRight, span)
            p.drawText(QRectF(left, y, span, 20), align, text)
        if width >= 220:
            p.setPen(QColor(MIST))
            p.drawText(QRectF(width - 52, 47, 40, 20),
                       Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, recent)

def night_cards(title, text):
    """Render only escaped local job summaries. Never embed file or web links."""
    from html import escape

    sections = []
    for card in text.split("\n\n"):
        heading, *lines = card.splitlines()
        if title == "NIGHT MISSION SAVED":
            heading, _, body = card.partition(". ")
            lines = [body, "QUEUE   /   /jobs       REPORT   /   /mission morning"]
        label, _, state = heading.partition("   /   ")
        status = state or "SCHEDULED"
        color = CYAN if status == "COMPLETED" else AMBER
        body = []
        for i,line in enumerate(lines):
            tone = ICE if i == 0 else CYAN if line.startswith("/") else MIST
            body.append(f'<span style="color:{tone}">{escape(line)}</span>')
        sections.append(
            '<table width="100%" cellpadding="7" cellspacing="0" bgcolor="#071d2c">'
            f'<tr><td><b style="color:{CYAN}">{escape(label)}</b></td>'
            f'<td align="right"><b style="color:{color}">{escape(status)}</b></td></tr>'
            '<tr><td colspan="2" bgcolor="#061421">' + "<br>".join(body) + '</td></tr></table>'
        )
    return '<div style="font-family:Consolas;font-size:13px">' + "<br>".join(sections) + "</div>"


class MissionStrip(QWidget):
    """A live countdown independent of the model, monitor strip and microphone."""

    requested = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        from PyQt6.QtCore import QTimer
        self.setFixedHeight(50)
        self.setAccessibleName("Mission timer")
        self.controls = []
        for title, action in (("+ MARK", "mark"), ("END", "end")):
            button = QPushButton(title, self)
            button.setAccessibleName("Record checkpoint" if action == "mark" else "End mission")
            button.setToolTip(button.accessibleName())
            button.setFont(font(12, True))
            tone = CYAN if action == "mark" else AMBER
            button.setStyleSheet(f"QPushButton {{color:{tone};border:1px solid {EDGE};background:#0a202e;"
                                 f"border-radius:4px}} QPushButton:hover {{border-color:{tone}}}")
            button.clicked.connect(lambda checked, key=action: self.requested.emit("/mission " + key))
            self.controls.append(button)
        self.timer = QTimer(self)
        self.timer.setInterval(250)
        self.timer.timeout.connect(self.update)
        self.row = None
        self.hide()

    def present(self, row):
        self.row = row
        self.setVisible(row is not None)
        if row:
            self.setAccessibleDescription(row.warning or row.power)
            self.setToolTip(row.warning or row.power)
            self.timer.start()
        else:
            self.timer.stop()
        self.update()

    def resizeEvent(self, event):
        for i, button in enumerate(self.controls):
            button.setVisible(self.width() >= 470)
            button.setGeometry(self.width() - 152 + i * 77, 9, 69, 31)

    def paintEvent(self, event):
        from core.mission import clock
        row = self.row
        if not row:
            return
        left = min(row.duration, max(0, row.end - time.monotonic()))
        tone = QColor(AMBER if row.warning or left <= 60 else CYAN)
        with QPainter(self) as p:
            w = self.width()
            p.fillRect(self.rect(), QColor(INK))
            p.fillRect(0, 0, w, 1, QColor(EDGE))
            p.setFont(font(11, True, spacing=1))
            p.setPen(tone)
            p.drawText(12, 19, "MISSION")
            p.setFont(font(18, True))
            p.drawText(12, 40, clock(left))
            x = 107
            space = w - x - (165 if w >= 470 else 12)
            p.setPen(QColor(ICE))
            p.setFont(font(13, True))
            line = row.warning or row.power
            p.drawText(x, 20, p.fontMetrics().elidedText(line, Qt.TextElideMode.ElideRight, max(1, space)))
            p.setFont(font(11))
            p.setPen(QColor(MIST))
            detail = f"{row.marks:02} CHECKPOINT{'S' if row.marks != 1 else ''}   /   {row.duration // 60} MIN"
            if space > 490 and row.warning:
                detail += "   /   " + row.power
            p.drawText(x, 38, p.fontMetrics().elidedText(detail, Qt.TextElideMode.ElideRight, max(1, space)))
            p.fillRect(0, 47, w, 3, QColor(EDGE))
            p.fillRect(0, 47, round(w * (1 - left / row.duration)), 3, tone)
