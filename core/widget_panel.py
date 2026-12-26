"""Interactive desktop widgets in the existing central visual stack."""

import csv
import re
import sqlite3
from datetime import date, timedelta

from PyQt6.QtCore import QPoint, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core import camera_offers
from core import dashboard_widgets as data
from core.viewport import CAMERA_CONTROLS, GestureCamera
from core.visual_brief_ui import _HandReticle


def label(text="", role=""):
    view = QLabel()
    view.setTextFormat(Qt.TextFormat.PlainText)
    view.setText(text)
    view.setWordWrap(True)
    view.setObjectName(role)
    return view


def button(title, action):
    view = QPushButton(title)
    view.setCursor(Qt.CursorShape.PointingHandCursor)
    view.clicked.connect(lambda: action())
    return view


class WidgetPanel(QWidget):
    loaded = pyqtSignal(int, object, str)

    def __init__(self, parent=None, camera_ready=None, camera_index=0):
        super().__init__(parent)
        self.setObjectName("widgets")
        self.setStyleSheet("""
            QWidget#widgets, QWidget#sheet, QScrollArea {background:#051519;border:none}
            QWidget#widgets QLabel {color:#b4cfce;font:14px 'Segoe UI';background:transparent}
            QWidget#widgets QLabel#title {color:#ecfffa;font:600 24px 'Segoe UI'}
            QWidget#widgets QLabel#accent {color:#66edd0;font:600 14px 'Segoe UI'}
            QWidget#widgets QLabel#muted {color:#819f9f;font:12px 'Segoe UI'}
            QWidget#widgets QLabel#dot {color:#476065;font:16px 'Segoe UI'}
            QWidget#widgets QPushButton, QWidget#widgets QLineEdit {
                padding:9px 12px;border:1px solid #275258;background:#0a252b;
                color:#dff9f5;border-radius:7px;font:14px 'Segoe UI';min-height:23px}
            QWidget#widgets QPushButton:hover, QWidget#widgets QPushButton:checked {
                border-color:#5de6ca;background:#123c3d;color:#81ffdc}
            QWidget#widgets QProgressBar {border:none;border-radius:3px;background:#18373c;max-height:7px}
            QWidget#widgets QProgressBar::chunk {background:#52dab7;border-radius:3px}
            QWidget#widgets QFrame#detail {border:1px solid #28585b;border-radius:9px;background:#0a2026}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 15, 20, 14)
        layout.setSpacing(12)
        self.title = label("", "title")
        self.worker = None
        self.camera_ready, self.camera_index = camera_ready, camera_index
        self.reticle = _HandReticle(self)
        header = QHBoxLayout()
        header.addWidget(self.title, 1)
        self.hands = button("Enable hand controls", lambda: self.set_hands(not self.worker))
        header.addWidget(self.hands)
        layout.addLayout(header)
        self.hint = label("", "muted")
        self.hint.hide()
        layout.addWidget(self.hint)
        self.status = label("", "accent")
        layout.addWidget(self.status)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        layout.addWidget(self.scroll, 1)
        self.kind = ""
        self.name = data.DEFAULT
        self.offers = []
        self.revision = 0
        self.loaded.connect(self._offers_ready)
        self.clock = QTimer(self)
        self.clock.timeout.connect(self._midnight)
        self.clock.start(15000)

    def set_hands(self, enable):
        if not enable:
            if self.worker:
                self.worker.stop_event.set()
            self.hint.hide()
            self.reticle.hide()
            return "Stopped widget gestures."
        if not self.isVisible():
            return "Open a widget first."
        if self.worker:
            return "The widget camera is already active or stopping."
        self.hint.show()
        if self.camera_ready and not self.camera_ready(self):
            self.hint.setText("Stop the other camera control first.")
            return self.hint.text()
        self.hint.setText("Starting camera…")
        self.worker = GestureCamera(self.camera_index, self)
        self.worker.navigation_enabled = True
        self.worker.split_selection = True
        self.worker.status.connect(self._camera_status)
        self.worker.movement.connect(self._motion)
        self.worker.finished.connect(self._finished)
        self.hands.setText("Stop hand controls")
        self.worker.start()
        return "Starting widget gestures."

    def _camera_status(self, message):
        self.hint.setText(
            "Point and pinch · Or aim with an open hand and pinch the other · Swipe to browse"
            if message == CAMERA_CONTROLS
            else message
        )

    def _finished(self):
        self.worker.deleteLater()
        self.worker = None
        self.hands.setText("Enable hand controls")
        self.reticle.hide()

    def hideEvent(self, event):
        self.set_hands(False)
        super().hideEvent(event)

    def shutdown(self):
        self.set_hands(False)
        if self.worker:
            self.worker.wait(3000)

    def _motion(self, event):
        if not self.isVisible() or not self.worker or self.worker.stop_event.is_set():
            return
        dx, dy = event.swipe
        if dx and self.kind == "cameras" and self.offers:
            self.select(1 + (self.selected - 1 - dx) % len(self.offers))
        if dy:
            bar = self.scroll.verticalScrollBar()
            bar.setValue(bar.value() - dy * bar.pageStep() // 2)
        if dx or dy or event.pointer is None:
            self.reticle.hide()
            return
        x, y = [max(0, min(1, (axis - 0.12) / 0.76)) for axis in event.pointer]
        point = QPoint(round(x * (self.width() - 1)), round(y * (self.height() - 1)))
        target = self.childAt(point)
        self.reticle.targeted = isinstance(target, QPushButton) and target.isEnabled()
        self.reticle.move(point - QPoint(15, 15))
        self.reticle.raise_()
        self.reticle.show()
        self.reticle.update()
        if event.select and self.reticle.targeted:
            target.click()

    def _page(self, title, status):
        self.title.setText(title)
        self.status.setText(status)
        sheet = QWidget()
        sheet.setObjectName("sheet")
        self.body = QVBoxLayout(sheet)
        self.body.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.body.setContentsMargins(2, 4, 12, 4)
        self.body.setSpacing(12)
        old = self.scroll.takeWidget()
        if old:
            old.hide()
            old.deleteLater()
        self.scroll.setWidget(sheet)

    def control(self, args):
        action = args.get("action")
        if action in ("hands-on", "hands-off"):
            return self.set_hands(action == "hands-on")
        if action == "select":
            return self.select(int(args.get("index", 0)))
        if action in ("tracker", "done", "undo"):
            name = (args.get("name") or (self.name if action != "tracker" else data.DEFAULT)).strip()
            items = re.split(r"\s*(?:[,،;]|\band\b)\s*", args.get("items") or "", flags=re.IGNORECASE)
            change = None
            if action != "tracker":
                change = (str(args.get("item") or "").strip(), action == "done")
            return self._habits(name or data.DEFAULT, items, change)
        if action == "analytics":
            self.kind = action
            self._page("Daily insights", "Choose a local CSV export to see the last seven days in the file.")
            self.body.addWidget(button("Open analytics CSV", self._import))
            self.body.addWidget(
                label(
                    "Date first, then numeric columns such as views, reach and net followers. "
                    "Your file stays on this PC."
                )
            )
            return "Select your analytics export on the dashboard."
        if action == "cameras":
            unit, limit = args.get("currency", "USD"), int(args.get("budget", 1000))
            if unit not in camera_offers.STORES or not 0 < limit <= 1000000:
                raise ValueError("Choose a positive budget up to one million USD or GBP.")
            self._search(unit, limit)
            return f"Checking camera prices under {limit:,} {unit}."
        raise ValueError("Unknown widget command.")

    def _midnight(self):
        if self.isVisible() and self.kind == "tracker" and self.day != date.today():
            self._habits(self.name)

    def _habits(self, name, items=(), change=None):
        day = date.today()
        rows = data.tracker(name, add=items, change=change, today=day)
        self.kind, self.day, self.name = "tracker", day, name
        done = sum(values[-1] for _, values in rows)
        self._page(name, f"{day:%A, %d %B}    /    {done} of {len(rows)} complete today")
        progress = QProgressBar()
        progress.setRange(0, max(len(rows), 1))
        progress.setValue(done)
        progress.setTextVisible(False)
        self.body.addWidget(progress)
        edit = QLineEdit()
        edit.setPlaceholderText("New habit or checklist item")
        edit.setMaxLength(100)

        def add():
            if edit.text().strip():
                self._update([edit.text()])

        edit.returnPressed.connect(add)
        bar = QHBoxLayout()
        bar.addWidget(edit, 1)
        bar.addWidget(button("+  Add", add))
        self.body.addLayout(bar)
        grid = QGridLayout()
        grid.setHorizontalSpacing(11)
        grid.setVerticalSpacing(7)
        grid.setColumnStretch(0, 1)
        self.body.addLayout(grid)
        grid.addWidget(label("TODAY", "muted"), 0, 0)
        for i in range(7):
            grid.addWidget(
                label((day - timedelta(days=6 - i)).strftime("%a"), "accent" if i == 6 else "muted"), 0, i + 1
            )
        for n, (item, history) in enumerate(rows, 1):
            checked = history[-1]
            tick = button(
                f"{'✓' if checked else n}    {item.replace('&', '&&')}",
                lambda n=n, checked=checked: self._update(change=(str(n), not checked)),
            )
            tick.setCheckable(True)
            tick.setChecked(checked)
            tick.setStyleSheet("text-align:left")
            grid.addWidget(tick, n, 0)
            for i, value in enumerate(history, 1):
                cell = label("●" if value else "·", "accent" if value else "dot")
                cell.setAlignment(Qt.AlignmentFlag.AlignCenter)
                grid.addWidget(cell, n, i)
        self.body.addWidget(
            label("Say “Check habit one” or tap a row. Each new day starts unchecked.", "muted")
        )
        return (
            f"{done} of {len(rows)} done today."
            if rows
            else "What habits should I track? Say add habit followed by its name."
        )

    def _update(self, items=(), change=None):
        try:
            position = self.scroll.verticalScrollBar().value()
            self._habits(self.name, items, change)
            self.scroll.verticalScrollBar().setValue(position)
        except (ValueError, OSError, sqlite3.Error):
            self.status.setText("Couldn't update this tracker. Check the item or local storage.")

    def _search(self, unit, limit):
        from threading import Thread

        self.revision += 1
        revision = self.revision
        self.kind, self.offers, self.unit = "cameras", [], unit
        self._page(f"Cameras under {unit} {limit:,}", "Checking " + camera_offers.STORES[unit] + " …")
        self.refresh = button("Refresh prices", lambda: self._search(unit, limit))
        self.refresh.setEnabled(False)
        self.body.addWidget(self.refresh)

        def fetch():
            try:
                result = camera_offers.compare(unit, limit)
                message = "" if result else "No matching cameras in this shop’s current search results."
            except (OSError, TypeError, KeyError, ValueError, AttributeError):
                result, message = [], "Shop unavailable. Check your connection or refresh."
            try:
                self.loaded.emit(revision, result, message)
            except RuntimeError:
                pass  # Dashboard already closed.

        Thread(target=fetch, daemon=True, name="widget-prices").start()

    def _offers_ready(self, revision, offers, message):
        if revision != self.revision or self.kind != "cameras":
            return
        self.refresh.setEnabled(True)
        self.offers = offers
        if not offers:
            self.status.setText(message)
            return
        self.status.setText(f"{camera_offers.STORES[self.unit]}   /   Select a card or say “Show camera two”.")
        self.cards = []
        grid = QGridLayout()
        self.body.addLayout(grid)
        for n, item in enumerate(offers, 1):
            tile = button(f"{n}   ·   {self.unit} {item.price:,.2f}", lambda n=n: self.select(n))
            tile.setCheckable(True)
            image = QPixmap()
            if item.image and image.loadFromData(item.image):
                image = image.scaled(
                    116, 104, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                )
                tile.setIcon(QIcon(image))
                tile.setIconSize(image.size())
            self.cards.append(tile)
            grid.addWidget(tile, 0, n - 1)
            grid.addWidget(label(item.title), 1, n - 1)
            grid.setColumnStretch(n - 1, 1)
        self.detail = QFrame()
        self.detail.setObjectName("detail")
        self.body.addWidget(self.detail)
        box = QVBoxLayout(self.detail)
        self.detail_title, self.description = label("", "accent"), label()
        self.photo = QLabel()
        line = QHBoxLayout()
        line.addWidget(self.photo)
        line.addWidget(self.description, 1)
        box.addWidget(self.detail_title)
        box.addLayout(line)
        box.addWidget(button("View listing in browser ↗", lambda: QDesktopServices.openUrl(QUrl(self.link))))
        self.body.addWidget(
            label(
                "Advertised prices for one shop. Confirm condition, stock, tax and shipping on the listing.",
                "muted",
            )
        )
        self.select(1)

    def select(self, index):
        if self.kind != "cameras" or not 1 <= index <= len(self.offers):
            return "Select a card number from an open camera comparison."
        item = self.offers[index - 1]
        self.selected = index
        self.link = item.link
        for n, tile in enumerate(self.cards, 1):
            tile.setChecked(n == index)
        self.detail_title.setText(item.title)
        self.description.setText(item.description or "See listing for specifications.")
        image = QPixmap()
        self.photo.setVisible(bool(item.image and image.loadFromData(item.image)))
        if not image.isNull():
            self.photo.setPixmap(
                image.scaled(
                    215, 175, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                )
            )
        return f"{item.title}, listed at {item.price:,.2f} {self.unit}."

    def _import(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose a daily export", "", "Daily figures (*.csv)")
        if not path or self.kind != "analytics":
            return
        try:
            with open(path, "rb") as source:
                self.chart(data.daily_metrics(source.read(2_000_001)))
        except (OSError, UnicodeError, csv.Error):
            self.status.setText("Could not read this file. Choose a UTF-8 or UTF-16 CSV.")
        except ValueError as exc:
            self.status.setText(str(exc))

    def chart(self, days):
        self._page("Daily insights", f"{min(days):%d %b} – {max(days):%d %b %Y}   /   Local export")
        self.body.addWidget(button("Choose another CSV", self._import))
        grid = QGridLayout()
        self.body.addLayout(grid)
        for i, day in enumerate(days, 1):
            grid.addWidget(label(f"{day:%a %d}", "muted"), 0, i)
            grid.setColumnStretch(i, 1)
        keys = dict.fromkeys(key for row in days.values() for key in row)
        for n, key in enumerate(keys, 1):
            grid.addWidget(label(key, "accent"), n, 0)
            maximum = max(abs(row.get(key, 0)) for row in days.values()) or 1
            for i, row in enumerate(days.values(), 1):
                box = QVBoxLayout()
                grid.addLayout(box, n, i)
                if key not in row:
                    box.addWidget(label("—", "muted"))
                    continue
                value = row[key]
                box.addWidget(label(f"{value:,.2f}".rstrip("0").rstrip(".")))
                bar = QProgressBar()
                bar.setTextVisible(False)
                bar.setValue(round(abs(value) * 100 / maximum))
                if value < 0:
                    bar.setStyleSheet("QProgressBar::chunk {background:#ff976a}")
                box.addWidget(bar)
        self.body.addWidget(
            label(
                "Each row uses its own scale. Orange indicates a decrease below zero. A dash means missing data.",
                "muted",
            )
        )
