"""The central JARVIS visual briefing panel."""

from __future__ import annotations

import html
import sqlite3
import time
from collections import deque
from dataclasses import replace
from textwrap import shorten
from urllib.parse import urlsplit

from PyQt6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QKeySequence, QPainter, QPen, QPixmap, QShortcut
from PyQt6.QtWidgets import (QApplication, QBoxLayout, QDialog, QFrame, QHBoxLayout, QLabel,
                             QLayout, QLineEdit, QPlainTextEdit, QPushButton, QScrollArea, QStackedWidget,
                             QVBoxLayout, QWidget)

from core import local_organizer
from core.visual_brief import Brief
from core.viewport import CAMERA_CONTROLS, GestureCamera


PHOTO_HAND_CONTROLS = (
    "Pinch thumb and index finger on both hands. Spread your hands to zoom in, bring them together "
    "to zoom out, or move both together to pan."
)
BRIEF_HAND_CONTROLS = "Swipe left or right to change briefs. Swipe up or down to scroll. Point and tap a pinch to select."


class _LeadLabel(QLabel):
    def resizeEvent(self, event):
        super().resizeEvent(event)
        if event.size().width() != event.oldSize().width():
            self.setMinimumHeight(max(0, self.heightForWidth(event.size().width())))


def _label(text="", name=None):
    label = _LeadLabel(text) if name == "briefLead" else QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    if name:
        label.setObjectName(name)
    return label


def _selectable(label):
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


def _link(label, text, url):
    label.setOpenExternalLinks(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
    label.setTextFormat(Qt.TextFormat.RichText)
    label.setText(f'<a style="color:#a9e6f4; text-decoration:none" href="{html.escape(url, quote=True)}">{html.escape(text)}</a>')
    label.setToolTip(url)


def _clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        widget.hide()
        widget.deleteLater()


def _pixmap(data):
    image = QPixmap()
    image.loadFromData(data)
    return image


def _photo_rect(bounds, photo):
    size = photo.size()
    size.scale(bounds.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio)
    target = QRectF(0, 0, size.width(), size.height())
    target.moveCenter(bounds.center())
    return target


def _draw_photo(painter, bounds, photo):
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.drawPixmap(_photo_rect(bounds, photo), photo, QRectF(photo.rect()))


class _Thumbnail(QPushButton):
    def __init__(self, asset, photo):
        super().__init__()
        self.photo = photo
        self.setObjectName("briefPhoto")
        self.setMinimumWidth(78)
        self.setFixedHeight(142)
        self.setToolTip(f"Enlarge {asset.title}")
        self.setAccessibleName(self.toolTip())
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        _draw_photo(painter, QRectF(self.rect().adjusted(5, 5, -5, -5)), self.photo)


class _HandReticle(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFixedSize(30, 30)
        self.targeted = False
        self.hide()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#76ece0" if self.targeted else "#e5fcff"), 2))
        painter.drawEllipse(QRectF(5, 5, 20, 20))
        painter.setBrush(QColor("#76ece0"))
        painter.drawEllipse(QRectF(13, 13, 4, 4))


class _ExpandedPhoto(QWidget):
    def __init__(self, title, photo):
        super().__init__()
        self.setMinimumHeight(160)
        self.set_photo(title, photo)

    def set_photo(self, title, photo):
        self.photo = photo
        self.setAccessibleName(title)
        self.reset_view()

    def reset_view(self):
        self._drag = None
        self.unsetCursor()
        self.zoom = 1.0
        self.offset = QPointF()
        self.update()

    def _fit(self):
        return _photo_rect(QRectF(self.rect()), self.photo)

    def _clamp_offset(self, offset, fit):
        x_limit = max(0.0, (fit.width() * self.zoom - self.width()) / 2)
        y_limit = max(0.0, (fit.height() * self.zoom - self.height()) / 2)
        return QPointF(max(-x_limit, min(x_limit, offset.x())), max(-y_limit, min(y_limit, offset.y())))

    def zoom_by(self, factor, anchor=None, translation=None):
        fit = self._fit()
        center = fit.center()
        anchor = center if anchor is None else anchor
        translation = QPointF() if translation is None else translation
        previous = self.zoom
        self.zoom = max(1.0, min(5.0, previous * factor))
        pivot = anchor - center - translation
        offset = pivot + (self.offset - pivot) * (self.zoom / previous) + translation
        self.offset = self._clamp_offset(offset, fit) if self.zoom > 1 else QPointF()
        self.update()

    def hand_motion(self, motion):
        if len(motion.pinches) == 2 and (motion.zoom != 1 or motion.pan != (0, 0)):
            first, second = motion.pinches
            anchor = QPointF((first[0] + second[0]) * self.width() / 2,
                             (first[1] + second[1]) * self.height() / 2)
            translation = QPointF(motion.pan[0] * self.width(), motion.pan[1] * self.height())
            self.zoom_by(motion.zoom, anchor, translation)

    def wheelEvent(self, event):
        steps = event.angleDelta().y() / 120
        if steps:
            self.zoom_by(1.22 ** steps, event.position())
            event.accept()
        else:
            super().wheelEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.zoom > 1:
            self._drag = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event):
        if self._drag is not None:
            self.zoom_by(1, translation=event.position() - self._drag)
            self._drag = event.position()

    def mouseReleaseEvent(self, event):
        self._drag = None
        self.unsetCursor()

    def mouseDoubleClickEvent(self, event):
        if self.zoom > 1:
            self.reset_view()
        else:
            self.zoom_by(2, event.position())

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#071017"))
        fit = self._fit()
        target = QRectF(0, 0, fit.width() * self.zoom, fit.height() * self.zoom)
        target.moveCenter(fit.center() + self._clamp_offset(self.offset, fit))
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(target, self.photo, QRectF(self.photo.rect()))


class _PhotoDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        self.view = _ExpandedPhoto("", QPixmap())
        self.source = _label(name="briefLink")
        self.status = _label("Scroll to zoom, drag to pan, or double-click to reset.", "briefDetail")
        layout.addWidget(self.view, 1)
        layout.addWidget(self.source)
        layout.addWidget(self.status)
        buttons = QHBoxLayout()
        self.hands = QPushButton("Enable hand controls")
        self.hands.clicked.connect(parent._toggle_photo_hands)
        reset = QPushButton("Reset zoom")
        reset.clicked.connect(self.view.reset_view)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        buttons.addWidget(self.hands)
        for caption, direction, key in (("Previous", -1, "Left"), ("Next", 1, "Right")):
            button = QPushButton(caption)
            button.clicked.connect(lambda checked, d=direction: parent._step_photo(d))
            button.setShortcut(QKeySequence(key))
            button.setVisible(len(parent._photos) > 1)
            buttons.addWidget(button)
        buttons.addStretch()
        buttons.addWidget(reset)
        buttons.addWidget(close)
        layout.addLayout(buttons)

    def set_photo(self, asset, photo):
        self.setWindowTitle(f"Briefing image · {asset.title}")
        self.view.set_photo(asset.title, photo)
        _link(self.source, f"{asset.title} · {asset.credit}", asset.source)


class _RecapLoop(QWidget):
    """A locally rendered recap for topics without a playable source clip."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(168)
        self.images = ()
        self.lines = ()
        self.message = ""
        self.started = time.monotonic()
        self.elapsed = 0.0
        self.clock = QTimer(self)
        self.clock.setInterval(50)
        self.clock.timeout.connect(self.update)

    def update_content(self, brief, new):
        self.lines = brief.summary or tuple(source.excerpt for source in brief.sources)
        self.images = tuple(image for asset in brief.images
                            if not (image := _pixmap(asset.image)).isNull())
        if new:
            self.elapsed = 0.0
            self.started = time.monotonic()
        self.update()

    def play(self):
        if not self.clock.isActive():
            self.started = time.monotonic() - self.elapsed
            self.clock.start()

    def pause(self):
        if self.clock.isActive():
            self.elapsed = time.monotonic() - self.started
            self.clock.stop()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor("#0b1923"))
        seconds = time.monotonic() - self.started if self.clock.isActive() else self.elapsed
        page, step = divmod(seconds, 5.5)
        progress = step / 5.5
        if self.images:
            photo = self.images[int(page) % len(self.images)]
            factor = max(self.width() / photo.width(), self.height() / photo.height()) * (1 + progress * .12)
            width, height = photo.width() * factor, photo.height() * factor
            p.drawPixmap(QRectF((self.width() - width) / 2, (self.height() - height) / 2, width, height),
                         photo, QRectF(photo.rect()))
        line = shorten(self.lines[int(page) % len(self.lines)], width=210, placeholder="…") if self.lines else self.message
        if line:
            p.fillRect(self.rect(), QColor(5, 13, 20, 195 if self.images else 105))
            body = QFont("Segoe UI", 12)
            body.setWeight(QFont.Weight.DemiBold)
            p.setFont(body)
            p.setPen(QColor("#e8f6fd"))
            p.drawText(QRectF(18, 10, max(1, self.width() - 36), max(1, self.height() - 26)),
                       int(Qt.AlignmentFlag.AlignVCenter) | int(Qt.TextFlag.TextWordWrap), line)
        if self.images or self.lines:
            p.fillRect(QRectF(0, self.height() - 3, self.width() * progress, 3), QColor("#74dfcf"))


class _VideoPreview(QWidget):
    def __init__(self):
        super().__init__()
        self.image = QPixmap()
        self.setMinimumSize(78, 132)
        self.setMaximumHeight(176)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#071017"))
        if not self.image.isNull():
            _draw_photo(painter, QRectF(self.rect()), self.image)


class _SourceLoop(QWidget):
    ready_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoSink

        self.setObjectName("briefItem")
        self._asset = None
        self._last_frame = 0.0
        self.ready = False
        self.setMinimumHeight(168)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._preview = _VideoPreview()
        layout.addWidget(self._preview, 1)
        self.caption = _label(name="briefLink")
        layout.addWidget(self.caption)
        self.credit = _label(name="briefDetail")
        layout.addWidget(self.credit)
        self._audio = QAudioOutput(self)
        self._audio.setMuted(True)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio)
        self._sink = QVideoSink(self)
        self._player.setVideoSink(self._sink)
        self._player.setLoops(QMediaPlayer.Loops.Infinite.value)
        self._sink.videoFrameChanged.connect(self._frame_ready)
        self._player.mediaStatusChanged.connect(self._media_status)
        self._player.errorOccurred.connect(self._media_failed)
        self._player.positionChanged.connect(self._clip_position)

    @property
    def has_source(self):
        return self._asset is not None

    def load(self, asset):
        if asset == self._asset:
            return
        self._asset = None
        self.ready = False
        self._last_frame = 0.0
        self._player.stop()
        self._preview.image = QPixmap()
        self._preview.update()
        self._asset = asset
        if asset:
            _link(self.caption, asset.title, asset.source)
            self.credit.setText(asset.credit)
            self._preview.setAccessibleName(asset.title)
        self._player.setSource(QUrl(asset.video) if asset else QUrl())

    def toggle(self, play):
        if self._asset:
            self._player.play() if play else self._player.pause()

    def _media_status(self, state):
        from PyQt6.QtMultimedia import QMediaPlayer

        if state == QMediaPlayer.MediaStatus.InvalidMedia:
            self._media_failed()

    def _frame_ready(self, frame):
        now = time.monotonic()
        if not self._asset or not frame.isValid() or now - self._last_frame < .05:
            return
        photo = QPixmap.fromImage(frame.toImage())
        if photo.isNull():
            return
        self._last_frame = now
        self._preview.image = photo
        self._preview.update()
        if not self.ready:
            self.ready = True
            self.ready_changed.emit()

    def _media_failed(self, *_):
        if self._asset:
            self.load(None)
            self.ready_changed.emit()

    def _clip_position(self, position):
        if self.ready and position >= 9500 and self._player.isSeekable():
            self._player.setPosition(0)


class BriefingPanel(QWidget):
    displayed = pyqtSignal(object)

    def __init__(self, accent, parent=None, *, camera_index=0, camera_ready=None, service=None):
        super().__init__(parent)
        self.setObjectName("visualBrief")
        self.setStyleSheet(f"""
            QWidget#visualBrief, QWidget#briefBody, QWidget#briefHistory, QDialog#briefDialog {{ background:#09141b; }}
            QWidget#briefItem, QWidget#briefVideoRow, QStackedWidget#briefLoops {{ background:transparent; }}
            QFrame#briefCard {{ background:#0e202a; border:1px solid #233e4b; border-radius:8px; }}
            QLabel {{ color:#d8e8ef; background:transparent; border:none; font: 10pt "Segoe UI"; }}
            QLabel#briefTitle {{ color:#f4fcff; font: 600 21pt "Segoe UI"; }}
            QLabel#briefSection {{ color:{accent}; font: 600 10pt "Segoe UI"; }}
            QLabel#briefMeta {{ color:#94b6c6; font: 9pt "Consolas"; }}
            QLabel#briefLead {{ color:#edf9ff; font: 600 12pt "Segoe UI"; }}
            QLabel#briefDetail {{ color:#b6ced9; font: 9pt "Segoe UI"; }}
            QLabel#briefLink {{ color:#9edfe7; }}
            QPushButton {{ color:#e8f8ff; background:#182f3b; border:1px solid #41616e;
                           border-radius:5px; padding:5px 9px; font: 9pt "Segoe UI"; }}
            QPushButton:hover {{ background:#234653; border-color:#64919e; }}
            QPushButton:focus {{ border-color:#a0e9e7; }}
            QPushButton:pressed {{ background:#142a34; }}
            QPushButton#briefTab {{ background:transparent; color:#b3c9d3; border:0;
                                    border-bottom:2px solid #233946; border-radius:0; padding:7px 9px; }}
            QPushButton#briefTab:hover {{ color:white; background:#142b36; }}
            QPushButton#briefTab:checked {{ color:{accent}; border-bottom:2px solid {accent}; background:#112632; }}
            QPushButton#briefTab:focus {{ border-bottom:2px solid #dbfdff; }}
            QLineEdit {{ background:#0d1e28; color:#edf9ff; border:1px solid #28434f; border-radius:5px;
                         padding:6px 10px; font:10pt "Segoe UI"; }}
            QLineEdit:focus {{ border-color:{accent}; }}
            QPushButton:disabled {{ color:#829aa6; background:#13232c; border-color:#2b414c; }}
            QPushButton#briefPhoto {{ background:#091820; padding:0; }}
            QPushButton#briefPhoto:hover, QPushButton#briefPhoto:focus {{ border:2px solid #8bddd9; }}
            QPushButton[handTarget="true"] {{ border:2px solid #76ece0; }}
            QPlainTextEdit {{ color:#e4eef5; background:#10212b; border:1px solid #41616e;
                              padding:8px; font: 11pt "Segoe UI"; }}
            QScrollBar:vertical {{ width:9px; background:#09141b; }}
            QScrollBar::handle:vertical {{ min-height:24px; background:#41616e; border-radius:4px; }}
            QScrollBar::handle:vertical:hover {{ background:#64919e; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background:transparent; }}
        """)
        self._current = None
        self._service = service
        self._saved = {}
        self._mode = "overview"
        self._photo_index = 0
        self._history = deque(maxlen=8)
        self._compact = False
        self._narrow = None
        self._paused = False
        self._source_loops = []
        self._photos = []
        self._photo_dialog = None
        self._brief_hands = False
        self._hand_target = None
        self._photo_tiles = []
        try:
            self._camera_index = max(0, int(camera_index))
        except (TypeError, ValueError):
            self._camera_index = 0
        self._camera_ready = camera_ready
        self.worker = None
        outer = QVBoxLayout(self)
        outer.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        toolbar.setContentsMargins(16, 10, 16, 4)
        self.hand_status = _label(name="briefDetail")
        self.search = QLineEdit()
        self.search.setPlaceholderText("New topic…")
        self.search.setAccessibleName("Open a new briefing topic")
        self.search.setClearButtonEnabled(True)
        self.search.setMaxLength(180)
        self.search.setMinimumWidth(54)
        self.search.returnPressed.connect(self._search)
        self.search.setVisible(service is not None)
        toolbar.addWidget(self.search, 1)
        self.hands_button = QPushButton("Hand controls")
        self.hands_button.clicked.connect(self._toggle_brief_hands)
        self.history_position = _label(name="briefMeta")
        self.history_position.setWordWrap(False)
        self.previous = QPushButton("‹")
        self.next = QPushButton("›")
        self.previous.clicked.connect(lambda: self._browse(-1))
        self.next.clicked.connect(lambda: self._browse(1))
        for button, label, key in ((self.previous, "Previous brief", "Alt+Left"), (self.next, "Next brief", "Alt+Right")):
            button.setAccessibleName(label)
            button.setToolTip(f"{label}  ({key})")
            button.setFixedSize(32, 32)
            button.setStyleSheet('font: 16pt "Segoe UI"; padding:0;')
            QShortcut(QKeySequence(key), self, activated=button.click,
                      context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        toolbar.addWidget(self.previous)
        toolbar.addWidget(self.history_position)
        toolbar.addWidget(self.next)
        outer.addLayout(toolbar)
        self._nav = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self._nav.setSpacing(6)
        self._nav.setContentsMargins(16, 0, 16, 2)
        tabs = QHBoxLayout()
        tabs.setSpacing(0)
        self.tabs = {}
        for key in ("overview", "media", "sources", "compare"):
            tab = QPushButton(key.title())
            tab.setCheckable(True)
            tab.setObjectName("briefTab")
            tab.clicked.connect(lambda checked, k=key: self.control(k))
            tabs.addWidget(tab)
            self.tabs[key] = tab
        self._nav.addLayout(tabs)
        tools = QHBoxLayout()
        tools.setSpacing(6)
        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.clicked.connect(lambda: self.control("refresh"))
        self.save_button = QPushButton("Save note")
        self.save_button.clicked.connect(lambda: self.control("save"))
        tools.addStretch()
        for button in (self.hands_button, self.refresh_button, self.save_button):
            tools.addWidget(button)
        self._nav.addLayout(tools)
        outer.addLayout(self._nav)
        self.hand_status.setContentsMargins(16, 0, 16, 0)
        outer.addWidget(self.hand_status)

        scroll = QScrollArea()
        self._scroll = scroll
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("briefBody")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(16, 12, 16, 16)
        layout.setSpacing(10)
        self.title = _label(name="briefTitle")
        self.status = _label(name="briefDetail")
        self.meta = _label(name="briefMeta")
        layout.addWidget(self.meta)
        layout.addWidget(_selectable(self.title))
        layout.addWidget(self.status)
        self._ideas, idea_layout = self._card("Explore a topic")
        self._topics = []
        for topic in ("Northern lights", "Computer processors", "Solar eclipses"):
            button = QPushButton(topic)
            button.clicked.connect(lambda checked, t=topic: self._service.present(t, manual=True))
            self._topics.append(button)
            idea_layout.addWidget(button)
        self._ideas.hide()
        layout.addWidget(self._ideas)
        self._comparison = QWidget()
        self._compare_layout = QBoxLayout(QBoxLayout.Direction.LeftToRight, self._comparison)
        self._compare_layout.setContentsMargins(0, 0, 0, 0)
        self._compare_layout.setSpacing(12)
        layout.addWidget(self._comparison)

        self._columns = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self._columns.setSpacing(12)
        layout.addLayout(self._columns)
        self._text, self._media = QWidget(), QWidget()
        text_column, media_column = QVBoxLayout(self._text), QVBoxLayout(self._media)
        for column, stretch in ((text_column, 11), (media_column, 9)):
            column.setContentsMargins(0, 0, 0, 0)
            column.setSpacing(12)
            column.setAlignment(Qt.AlignmentFlag.AlignTop)
            self._columns.addWidget(column.parentWidget(), stretch)

        self.summary_card, summary = self._card()
        answer_bar = QHBoxLayout()
        self.heading = _label("Key points", "briefSection")
        answer_bar.addWidget(self.heading, 1)
        self.full_answer = QPushButton("Read full answer")
        self.full_answer.clicked.connect(self._open_answer)
        answer_bar.addWidget(self.full_answer)
        summary.addLayout(answer_bar)
        self.summary_items = QVBoxLayout()
        self.summary_items.setSpacing(8)
        summary.addLayout(self.summary_items)
        text_column.addWidget(self.summary_card)

        self.sources_card, sources = self._card("Web sources")
        self.source_items = QVBoxLayout()
        self.source_items.setSpacing(10)
        sources.addLayout(self.source_items)
        text_column.addWidget(self.sources_card)

        self.photos_card, media = self._card("Photo gallery")
        self.photo_items = QHBoxLayout()
        self.photo_items.setSpacing(9)
        media.addLayout(self.photo_items)
        media_column.addWidget(self.photos_card)

        self.loop_card, loop_items = self._card()
        bar = QHBoxLayout()
        self.loop_title = _label("Briefing recap", "briefSection")
        self._play_button = QPushButton("Pause")
        self._play_button.clicked.connect(self._toggle)
        bar.addWidget(self.loop_title, 1)
        bar.addWidget(self._play_button)
        loop_items.addLayout(bar)
        self._loop_stack = QStackedWidget()
        self._loop_stack.setObjectName("briefLoops")
        self._recap = _RecapLoop()
        self._loop_stack.addWidget(self._recap)
        loop_items.addWidget(self._loop_stack)
        self._clip_links = QVBoxLayout()
        loop_items.addLayout(self._clip_links)
        media_column.addWidget(self.loop_card)
        layout.addStretch()
        scroll.setWidget(body)
        outer.addWidget(scroll)
        self._setup_video()
        self._hand_reticle = _HandReticle(self)

    def set_compact(self, compact):
        self._compact = compact
        self._fit_layout(self.width())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_layout(event.size().width())

    def _fit_layout(self, width):
        narrow = self._compact or width < 675
        self._nav.setDirection(QBoxLayout.Direction.TopToBottom if width < 770 else QBoxLayout.Direction.LeftToRight)
        tiny = width < 380
        for tab in self.tabs.values():
            tab.setStyleSheet("padding:6px 3px;" if tiny else "")
        self.hands_button.setText(("Hands off" if self._brief_hands else "Hands") if tiny else
                                  ("Disable hand controls" if self._brief_hands else "Hand controls"))
        self._compare_layout.setDirection(QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight)
        if self._narrow == narrow:
            return
        self._narrow = narrow
        self._columns.setDirection(QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight)
        self.title.setStyleSheet('font: 600 17pt "Segoe UI";' if narrow else "")

    def _search(self):
        topic = self.search.text().strip()
        if topic and self._service and self._service.present(topic, manual=True):
            self.search.clear()
            self.search.clearFocus()

    def _apply_view(self):
        brief = self._current
        if brief is None:
            return
        for key, tab in self.tabs.items():
            tab.setChecked(key == self._mode)
            tab.setEnabled(not brief.home)
        self._ideas.setVisible(brief.home and self._service is not None)
        compare = self._mode == "compare"
        self._comparison.setVisible(compare)
        self._text.setVisible(self._mode in ("overview", "sources") and
                              bool(brief.summary or brief.answer or brief.sources))
        self._media.setVisible(self._mode in ("overview", "media") and
                               bool(self._photos or self._recap.lines or brief.clips))
        self.summary_card.setVisible(self._mode == "overview" and bool(brief.summary or brief.answer))
        self.sources_card.setVisible(bool(brief.sources))
        for tile in self._photo_tiles:
            tile.setFixedHeight(272 if self._mode == "media" else 150)
        self.title.setVisible(not compare)
        self.full_answer.setVisible(bool(brief.answer))
        self.refresh_button.setEnabled(bool(self._service and brief.topic))
        self.tabs["compare"].setEnabled(len(self._history) > 1 and not brief.home)
        self.save_button.setEnabled(bool(brief.note()) and brief.number not in self._saved)
        self.save_button.setText("Saved" if brief.number in self._saved else "Save note")
        self.save_button.setToolTip("Save the current briefing to your private local notes")
        self.save_button.setVisible(not compare)
        self.refresh_button.setVisible(not compare)
        timestamp = time.strftime("%H:%M", time.localtime(brief.timestamp))
        counts = [f"{count} {name}" + ("s" if count != 1 else "")
                  for count, name in ((len(brief.sources), "source"), (len(self._photos), "photo"),
                                      (len(brief.clips), "clip")) if count]
        self.meta.setText("  /  ".join([("Cached " if brief.cached else "") + timestamp, *counts]))
        message = brief.status
        if brief.pending:
            message = "Looking for " + ", ".join(brief.pending) + "…"
        elif self._mode == "media" and not (self._photos or brief.clips):
            message = "No photos or source clips available for this briefing."
        elif self._mode == "sources" and not brief.sources:
            message = "No source links available for this briefing."
        if compare:
            self._show_comparison()
            self.meta.setText("BRIEF COMPARISON")
            message = ""
        self.status.setText(message)
        self.status.setVisible(bool(message))
        self._sync_playback()

    def _show_comparison(self):
        _clear(self._compare_layout)
        end = max(1, self._history_index())
        for i in (end - 1, end):
            item = self._history[i]
            card, column = self._card(f"BRIEF {i + 1:02}    /    " + time.strftime("%H:%M", time.localtime(item.timestamp)))
            column.addWidget(_selectable(_label(item.title, "briefLead")))
            if item.images:
                image = _pixmap(item.images[0].image)
                if not image.isNull():
                    thumb = _VideoPreview()
                    thumb.image = image
                    thumb.setAccessibleName(item.images[0].title)
                    column.addWidget(thumb)
                    link = _label(name="briefLink")
                    _link(link, item.images[0].credit, item.images[0].source)
                    column.addWidget(link)
            for point in item.summary[:3]:
                column.addWidget(_selectable(_label(point)))
            for source in item.sources[:3]:
                link = _label(name="briefLink")
                _link(link, source.title, source.url)
                column.addWidget(link)
                if not item.summary:
                    column.addWidget(_selectable(_label(source.excerpt, "briefDetail")))
            if not (item.summary or item.sources or item.images):
                column.addWidget(_label("No highlights available.", "briefDetail"))
            self._compare_layout.addWidget(card, 1)

    def _save_note(self):
        brief = self._current
        if self._mode == "compare":
            return "Choose Overview to save an individual briefing."
        if not brief.note():
            return "Wait for briefing content before saving."
        if brief.number not in self._saved:
            try:
                self._saved[brief.number] = local_organizer.save("note", brief.title, brief.note())
            except (OSError, sqlite3.Error, ValueError):
                self.status.setText("Could not save the local note. Try again.")
                self.status.show()
                return self.status.text()
        self._apply_view()
        self.status.setText(f"Saved local note #{self._saved[brief.number]}. Find it in /notes.")
        self.status.show()
        return self.status.text()

    @staticmethod
    def _card(title=None):
        card = QFrame()
        card.setObjectName("briefCard")
        content = QVBoxLayout(card)
        content.setContentsMargins(12, 10, 12, 12)
        content.setSpacing(8)
        content.setAlignment(Qt.AlignmentFlag.AlignTop)
        if title:
            content.addWidget(_label(title, "briefSection"))
        return card, content

    def _setup_video(self):
        self._video_row = QWidget()
        self._video_row.setObjectName("briefVideoRow")
        row = QHBoxLayout(self._video_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(9)
        self._loop_stack.addWidget(self._video_row)
        try:
            for _ in range(2):
                clip = _SourceLoop()
                clip.ready_changed.connect(self._sync_playback)
                row.addWidget(clip, 1)
                self._source_loops.append(clip)
        except ImportError:
            pass

    def _sync_playback(self):
        active = (self._current is not None and self.isVisible() and not self._paused
                  and self._mode in {"overview", "media"} and self._photo_dialog is None)
        ready = sum(clip.ready for clip in self._source_loops)
        if ready:
            self._loop_stack.setCurrentWidget(self._video_row)
            self.loop_title.setText("Muted source loops" if ready > 1 else "Muted source loop")
            self._recap.pause()
        else:
            self._loop_stack.setCurrentWidget(self._recap)
            self.loop_title.setText("Briefing recap")
            if any(clip.has_source for clip in self._source_loops):
                self._recap.message = "Video previews are paused." if self._paused else "Loading video previews…"
            else:
                self._recap.message = "Open a video source below to watch it."
            if active:
                self._recap.play()
            else:
                self._recap.pause()
            self._recap.update()
        for clip in self._source_loops:
            clip.setVisible(clip.ready)
            clip.toggle(active)
        for n in range(self._clip_links.count()):
            label = self._clip_links.itemAt(n).widget()
            label.setVisible(n >= len(self._source_loops) or not self._source_loops[n].ready)
        self._play_button.setText("Resume" if self._paused else "Pause")
        self._play_button.setEnabled(bool(
            self._recap.lines or self._recap.images or any(clip.has_source for clip in self._source_loops)
        ))

    def _toggle(self):
        self._paused = not self._paused
        self._sync_playback()

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_playback()

    def hideEvent(self, event):
        self._close_photo()
        self.stop_photo_camera()
        self._recap.pause()
        for clip in self._source_loops:
            clip.toggle(False)
        super().hideEvent(event)

    def stop(self):
        self._close_photo()
        self.stop_photo_camera()
        self._current = None
        self.displayed.emit(None)
        self._recap.pause()
        for clip in self._source_loops:
            clip.load(None)

    def shutdown(self):
        self.stop()
        if self.worker is not None:
            self.worker.wait(3000)

    def update_brief(self, brief: Brief):
        if brief.home:
            self._mode = "overview"
            if self._history and self._history[-1].pending:
                self._history[-1] = replace(self._history[-1], pending=(), status="Refresh to finish this lookup.")
            self._display(self._history[-1] if self._history else brief)
            self._update_navigation()
            self.search.setFocus()
            return
        existing = next((i for i, item in enumerate(self._history) if item.number == brief.number), None)
        refresh = next((i for i, item in enumerate(self._history) if item.number == brief.refresh_of), None)
        if existing is not None:
            self._history[existing] = brief
        elif refresh is not None:
            self._history[refresh] = brief
        else:
            for i, old in enumerate(self._history):
                if old.pending:
                    self._history[i] = replace(old, pending=(), status="Lookup interrupted. Refresh to finish.")
            self._history.append(brief)
        self._saved = {b.number: self._saved[b.number] for b in self._history if b.number in self._saved}
        if existing is None or self._current is None or self._current.number == brief.number:
            if existing is None and refresh is None:
                self._mode = "overview"
            self._display(brief)
        elif self._mode == "compare":
            self._show_comparison()
        self._update_navigation()

    def _history_index(self):
        return next((index for index, brief in enumerate(self._history)
                     if brief.number == self._current.number), len(self._history) - 1)

    def _update_navigation(self):
        count = len(self._history)
        index = self._history_index()
        self.history_position.setText(f"{index + 1:02} / {count:02}" if count else "New")
        self.history_position.setAccessibleName(f"Brief {index + 1} of {count}")
        self.previous.setEnabled(index > 0)
        self.next.setEnabled(index < count - 1)

    def _browse(self, offset):
        index = self._history_index() + offset
        if 0 <= index < len(self._history):
            self._display(self._history[index])
            self._update_navigation()
            return self._current
        return None

    def _dialog(self, title, kind=QDialog):
        dialog = kind(self)
        dialog.setObjectName("briefDialog")
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.setWindowTitle(title)
        space = self.screen().availableGeometry().size()
        dialog.resize(min(800, space.width() - 60), min(570, space.height() - 90))
        layout = dialog.layout() or QVBoxLayout(dialog)
        layout.setContentsMargins(16, 16, 16, 16)
        return dialog, layout

    def _open_answer(self):
        brief = self._current
        if brief is None or not brief.answer:
            return
        dialog, layout = self._dialog("Full JARVIS answer")
        layout.addWidget(_selectable(_label(brief.title, "briefTitle")))
        answer = QPlainTextEdit(brief.answer)
        answer.setAccessibleName("Full JARVIS answer")
        answer.setReadOnly(True)
        layout.addWidget(answer, 1)
        buttons = QHBoxLayout()
        buttons.addStretch()
        copy = QPushButton("Copy answer")
        copy.clicked.connect(lambda: QApplication.clipboard().setText(brief.answer))
        close = QPushButton("Close")
        close.clicked.connect(dialog.accept)
        buttons.addWidget(copy)
        buttons.addWidget(close)
        layout.addLayout(buttons)
        dialog.open()

    def _open_photo(self, asset, photo):
        self._photo_index = next((i for i, entry in enumerate(self._photos) if entry[0] == asset), 0)
        if self._photo_dialog is not None:
            self._photo_dialog.set_photo(asset, photo)
            return
        dialog, _ = self._dialog("Briefing image", _PhotoDialog)
        dialog.set_photo(asset, photo)
        self._hide_hand_pointer()
        if self.worker is not None and not self.worker.stop_event.is_set():
            dialog.hands.setText("Disable hand controls")
            dialog.status.setText(PHOTO_HAND_CONTROLS + " Swipe down to close.")
        dialog.finished.connect(self._photo_closed)
        self._photo_dialog = dialog
        dialog.open()
        self._sync_playback()

    def _step_photo(self, offset):
        if not self._photos:
            return "No briefing photos available."
        index = ((self._photo_index + offset) if self._photo_dialog else (0 if offset > 0 else -1)) % len(self._photos)
        self._open_photo(*self._photos[index])
        return f"Showing photo {index + 1} of {len(self._photos)}."

    def _close_photo(self):
        if self._photo_dialog is not None:
            self._photo_dialog.reject()

    def _photo_closed(self):
        self._photo_dialog = None
        self._sync_playback()
        if not self._brief_hands:
            self.stop_photo_camera()

    def _toggle_photo_hands(self):
        self._set_photo_hands(self.worker is None)

    def _toggle_brief_hands(self):
        self._set_photo_hands(not self._brief_hands, briefing=True)

    def _set_photo_hands(self, enabled, *, briefing=False):
        dialog = self._photo_dialog
        if not enabled:
            self.stop_photo_camera()
            return "Briefing hand controls are off." if briefing else "Photo hand controls are off."
        if self.worker is not None:
            if self.worker.stop_event.is_set():
                return "The camera is still closing. Try hand controls again in a moment."
            if briefing:
                self._enable_brief_hands()
                return "Briefing hand controls are on."
            return "Photo hand controls are already on."
        if not briefing and dialog is None and not self._photos:
            return "There are no photos in this briefing yet."
        if self._camera_ready and not self._camera_ready(self):
            message = "The camera is busy. Close the other camera view and try again."
            if dialog:
                dialog.status.setText(message)
            else:
                self.hand_status.setText(message)
            return message
        if not briefing and dialog is None:
            self._open_photo(*self._photos[0])
            dialog = self._photo_dialog
        self.worker = GestureCamera(self._camera_index, self)
        self.worker.navigation_enabled = True
        self.worker.movement.connect(self._photo_motion)
        self.worker.status.connect(self._photo_camera_status)
        self.worker.finished.connect(self._photo_camera_finished)
        if briefing:
            self._enable_brief_hands()
            self.hand_status.setText("Starting the hand camera…")
        if dialog:
            dialog.hands.setText("Disable hand controls")
            dialog.status.setText("Starting photo hand controls…")
        self.worker.start()
        if briefing:
            return "Starting briefing hand controls. Swipe to navigate or point and pinch to select."
        return "Starting photo hand controls. Pinch with both hands and spread them to zoom in."

    def _enable_brief_hands(self):
        self._brief_hands = True
        self._fit_layout(self.width())
        self.hand_status.setText(BRIEF_HAND_CONTROLS)

    def _photo_motion(self, movement):
        if not self.worker or self.worker.stop_event.is_set() or not self.isVisible():
            return
        dialog = self._photo_dialog
        if dialog and dialog.isVisible():
            if movement.swipe[1] > 0:
                self._close_photo()
            elif movement.swipe[0]:
                self._step_photo(-movement.swipe[0])
            else:
                dialog.view.hand_motion(movement)
        elif self._brief_hands:
            self._briefing_motion(movement)

    def _briefing_motion(self, movement):
        horizontal, vertical = movement.swipe
        if horizontal:
            self._browse(-horizontal)
        if vertical:
            bar = self._scroll.verticalScrollBar()
            bar.setValue(bar.value() - vertical * self._scroll.viewport().height() * 3 // 4)
        if movement.pointer is None or horizontal or vertical:
            self._hide_hand_pointer()
            return
        x, y = (max(0.0, min(1.0, (coordinate - .12) / .76)) for coordinate in movement.pointer)
        position = QPoint(round(x * (self.width()-1)), round(y * (self.height()-1)))
        target = next((button for button in (*self._photo_tiles, *self._topics, self._play_button, self.previous, self.next,
                                             *self.tabs.values(), self.refresh_button, self.save_button)
                       if self._hand_hit(button, position)), None)
        self._set_hand_target(target)
        self._hand_reticle.targeted = target is not None
        self._hand_reticle.move(position - QPoint(15, 15))
        self._hand_reticle.raise_()
        self._hand_reticle.show()
        self._hand_reticle.update()
        if target and movement.select:
            target.click()

    def _hand_hit(self, button, position):
        if not button.isVisible() or not button.isEnabled():
            return False
        if button in self._photo_tiles or button in self._topics or button is self._play_button:
            viewport = self._scroll.viewport()
            if not viewport.rect().contains(viewport.mapFrom(self, position)):
                return False
        return button.rect().contains(button.mapFrom(self, position))

    def _set_hand_target(self, target):
        if target is self._hand_target:
            return
        for button, selected in ((self._hand_target, False), (target, True)):
            if button is not None:
                button.setProperty("handTarget", selected)
                button.style().unpolish(button)
                button.style().polish(button)
                button.update()
        self._hand_target = target

    def _hide_hand_pointer(self):
        self._set_hand_target(None)
        self._hand_reticle.hide()

    def _photo_camera_status(self, message):
        if not self.worker or self.worker.stop_event.is_set():
            return
        if self._brief_hands:
            self.hand_status.setText(BRIEF_HAND_CONTROLS if message == CAMERA_CONTROLS else message)
        if self._photo_dialog:
            self._photo_dialog.status.setText(
                PHOTO_HAND_CONTROLS + " Swipe down to close." if message == CAMERA_CONTROLS else message)

    def stop_photo_camera(self):
        self._brief_hands = False
        self._hide_hand_pointer()
        if self.worker is not None and not self.worker.stop_event.is_set():
            self.worker.stop_event.set()
            self.hands_button.setEnabled(False)
            self.hand_status.setText("Closing the hand camera…")
            if self._photo_dialog:
                self._photo_dialog.hands.setEnabled(False)
                self._photo_dialog.status.setText("Closing the hand camera…")

    def _photo_camera_finished(self):
        worker, self.worker = self.worker, None
        if worker is not None:
            worker.deleteLater()
        self._brief_hands = False
        self._hide_hand_pointer()
        self._fit_layout(self.width())
        self.hands_button.setEnabled(True)
        if worker and worker.stop_event.is_set():
            self.hand_status.clear()
        if self._photo_dialog:
            self._photo_dialog.hands.setText("Enable hand controls")
            self._photo_dialog.hands.setEnabled(True)
            if worker and worker.stop_event.is_set():
                self._photo_dialog.status.setText("Scroll to zoom, or enable hand controls.")

    def control(self, action, photo=1):
        if self._current is None:
            return "Open a Situation Briefing first."
        if self._current.home and action not in {"brief-hands-on", "brief-hands-off"}:
            return "Choose a briefing topic first."
        if action == "save":
            return self._save_note()
        if action == "refresh":
            if self._service and self._service.refresh(self._current):
                return "Refreshing public sources and media."
            return "There is no public lookup to refresh."
        if action == "latest":
            self._mode = "overview"
            self._display(self._history[-1])
            self._update_navigation()
            return f"Showing {self._current.title}."
        if action in self.tabs:
            if action == "compare" and len(self._history) < 2:
                return "Open a second brief to compare them."
            self._close_photo()
            self._mode = action
            self._apply_view()
            self._scroll.verticalScrollBar().setValue(0)
            return f"Showing briefing {action}." if action != "compare" else "Showing two briefs side by side."
        if action in {"next-photo", "previous-photo"}:
            return self._step_photo(1 if action == "next-photo" else -1)
        if action in {"next", "previous"}:
            brief = self._browse(1 if action == "next" else -1)
            return f"Showing {brief.title}." if brief else f"There is no {action} briefing."
        if action in {"pause", "resume"}:
            if not self._play_button.isEnabled():
                return "This briefing has no video previews or recap yet."
            self._paused = action == "pause"
            self._sync_playback()
            return "Briefing playback paused." if self._paused else "Briefing playback resumed."
        if action == "photo":
            try:
                index = int(photo) - 1
            except (TypeError, ValueError, OverflowError):
                return "Say the number of the photo you want to open."
            if not 0 <= index < len(self._photos):
                return f"Photo {index + 1} is unavailable in this briefing."
            self._open_photo(*self._photos[index])
            return f"Showing photo {index + 1}."
        if action in {"hands-on", "hands-off"}:
            return self._set_photo_hands(action == "hands-on")
        if action in {"brief-hands-on", "brief-hands-off"}:
            return self._set_photo_hands(action == "brief-hands-on", briefing=True)
        if not self._photo_dialog:
            return "Open a briefing photo first."
        if action == "close-photo":
            self._close_photo()
            return "Photo closed."
        if action == "reset-photo":
            self._photo_dialog.view.reset_view()
            return "Photo zoom reset."
        if action in {"zoom-in", "zoom-out"}:
            self._photo_dialog.view.zoom_by(1.35 if action == "zoom-in" else 1 / 1.35)
            return "Photo zoomed in." if action == "zoom-in" else "Photo zoomed out."
        return "That briefing control is unavailable."

    def _display(self, brief):
        previous = self._current
        self._current = brief
        self.displayed.emit(brief)
        new = previous is None or previous.number != brief.number
        if new:
            self._close_photo()
            self._paused = False
            self._scroll.verticalScrollBar().setValue(0)
        self.title.setText(brief.title)
        if previous is None or previous.summary != brief.summary:
            _clear(self.summary_items)
            for index, highlight in enumerate(brief.summary):
                name = "briefLead" if index == 0 else None
                self.summary_items.addWidget(_selectable(_label(highlight, name)))
        self.full_answer.setVisible(bool(brief.answer))
        self.summary_card.setVisible(bool(brief.summary or brief.answer))
        if previous is None or previous.sources != brief.sources:
            _clear(self.source_items)
            for i, source in enumerate(brief.sources, 1):
                block = QWidget()
                block.setObjectName("briefItem")
                column = QVBoxLayout(block)
                column.setContentsMargins(0, 0, 0, 0)
                column.setSpacing(3)
                link = _label(name="briefLink")
                _link(link, source.title, source.url)
                host = urlsplit(source.url).hostname
                if host:
                    column.addWidget(_label(f"{i:02}   /   {host.removeprefix('www.')}", "briefMeta"))
                column.addWidget(link)
                column.addWidget(_selectable(_label(source.excerpt, "briefDetail")))
                self.source_items.addWidget(block)
        self.sources_card.setVisible(bool(brief.sources))
        if previous is None or previous.images != brief.images:
            self._hide_hand_pointer()
            _clear(self.photo_items)
            self._photos.clear()
            self._photo_tiles.clear()
            for asset in brief.images:
                photo = _pixmap(asset.image)
                if photo.isNull():
                    continue
                self._photos.append((asset, photo))
                block = QWidget()
                block.setObjectName("briefItem")
                column = QVBoxLayout(block)
                column.setContentsMargins(0, 0, 0, 0)
                button = _Thumbnail(asset, photo)
                self._photo_tiles.append(button)
                button.clicked.connect(lambda checked, asset=asset, photo=photo: self._open_photo(asset, photo))
                column.addWidget(button)
                label = _label(name="briefLink")
                _link(label, f"{len(self._photos)} · {shorten(asset.title, width=48, placeholder='…')}", asset.source)
                column.addWidget(label)
                credit = _label(shorten(asset.credit, width=52, placeholder="…"), "briefDetail")
                credit.setToolTip(asset.credit)
                column.addWidget(credit)
                column.addStretch()
                self.photo_items.addWidget(block, 1)
        self.photos_card.setVisible(bool(self.photo_items.count()))
        if new or (previous.images, previous.summary, previous.sources) != (brief.images, brief.summary, brief.sources):
            self._recap.update_content(brief, new)

        self.loop_card.setVisible(bool(self._recap.lines or self._recap.images or brief.clips))
        if previous is None or previous.clips != brief.clips:
            _clear(self._clip_links)
            for n, clip in enumerate(self._source_loops):
                clip.load(brief.clips[n] if n < len(brief.clips) else None)
            for asset in brief.clips:
                link = _label(name="briefLink")
                _link(link, f"Source video · {asset.title}", asset.source)
                self._clip_links.addWidget(link)
        self._apply_view()
