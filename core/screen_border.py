"""Click-through red edges on the displays JARVIS is capturing."""

from threading import Event

from PyQt6.QtCore import QObject, QRect, QThread, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QWidget


def _device(name):
    return name.casefold().removeprefix("\\\\.\\")


def matching_screen(display, screens):
    # Qt can use the monitor's friendly name. On Windows it keeps the native
    # origin and reports logical width and height, which account for scaling.
    left, top, right, bottom = display.bounds
    matches = []
    for screen in screens:
        x, y, width, height = screen.geometry().getRect()
        ratio = screen.devicePixelRatio()
        if ((x, y) == (left, top) and abs(right - left - width * ratio) <= ratio
                and abs(bottom - top - height * ratio) <= ratio):
            if _device(screen.name()) == _device(display.device):
                return screen
            matches.append(screen)
    return matches[0] if len(matches) == 1 else None


def _edges(area):
    x, y, width, height = area.getRect()
    edge = min(5, width // 2, height // 2)
    return (QRect(x, y, width, edge), QRect(x, y + height - edge, width, edge),
            QRect(x, y + edge, edge, height - 2 * edge),
            QRect(x + width - edge, y + edge, edge, height - 2 * edge))


class ScreenBorder(QObject):
    _changed = pyqtSignal(object, object, object, int)

    def __init__(self, parent):
        super().__init__(parent)
        self._pending = {}
        self._strips = {}
        self._closed = False
        self._changed.connect(self._set_targets)
        app = QGuiApplication.instance()
        app.screenAdded.connect(self._track_screen)
        app.screenRemoved.connect(self._remove_screen)
        for screen in app.screens():
            self._track_screen(screen)

    def request(self, source, displays, *, hold_ms=0):
        """Acknowledge on the UI thread after every requested edge is shown."""
        ready = Event()
        targets = frozenset(displays)
        if QThread.currentThread() == self.thread():
            self._set_targets(source, targets, ready, hold_ms)
        else:
            self._changed.emit(source, targets, ready, hold_ms)
        return ready

    def _set_targets(self, source, targets, ready, hold_ms):
        if self._closed:
            return
        if targets:
            if isinstance(source, Event) and source.is_set():
                return
            self._pending[source] = (targets, ready)
            self._refresh()
        elif source in self._pending:
            if hold_ms:
                previous = self._pending[source]
                QTimer.singleShot(hold_ms, lambda: self._clear(source, previous))
            else:
                self._clear(source, self._pending[source])

    def _clear(self, source, previous):
        if self._pending.get(source) is previous:
            self._pending.pop(source)[1].clear()
            self._refresh()

    def _track_screen(self, screen):
        screen.geometryChanged.connect(self._refresh)
        self._refresh()

    def _remove_screen(self, screen):
        self._refresh(exclude=screen)

    def _refresh(self, *_args, exclude=None):
        screens = [screen for screen in QGuiApplication.screens() if screen is not exclude]
        targets = {display for displays, _ in self._pending.values() for display in displays}
        matches = {display: matching_screen(display, screens) for display in targets}
        shown = set()
        for display in list(self._strips):
            if matches.get(display) is not self._strips[display][0]:
                self._hide(display)
        for display, screen in matches.items():
            if screen is None:
                continue
            if display not in self._strips:
                self._strips[display] = (screen, tuple(self._edge(screen) for _ in range(4)))
            _, strips = self._strips[display]
            for strip, geometry in zip(strips, _edges(screen.geometry())):
                if strip.geometry() != geometry:
                    strip.setGeometry(geometry)
                if not strip.isVisible():
                    strip.show()
                    strip.repaint()
            if all(strip.isVisible() for strip in strips):
                shown.add(display)
        for displays, ready in self._pending.values():
            if displays <= shown:
                ready.set()
            else:
                ready.clear()

    @staticmethod
    def _edge(screen):
        flags = Qt.WindowType
        strip = QWidget(flags=flags.Tool | flags.FramelessWindowHint | flags.WindowStaysOnTopHint
                        | flags.WindowTransparentForInput | flags.WindowDoesNotAcceptFocus)
        strip.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        strip.setStyleSheet("background-color: #ff1835;")
        strip.setScreen(screen)
        return strip

    def _hide(self, display):
        _, strips = self._strips.pop(display)
        for strip in strips:
            strip.hide()
            strip.deleteLater()

    def close(self):
        self._closed = True
        for _, ready in self._pending.values():
            ready.clear()
        self._pending.clear()
        for display in list(self._strips):
            self._hide(display)
