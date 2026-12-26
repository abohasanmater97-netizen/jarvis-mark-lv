"""Desktop HUD projection and hands-free pointer control."""

from __future__ import annotations

import sys
import time

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QCursor, QPixmap
from PyQt6.QtWidgets import QApplication, QCheckBox, QLabel, QPushButton, QProgressBar, QSlider, QVBoxLayout, QWidget

from core.air_pinch import MousePress
from core.viewport import GestureCamera
from core.air_windows import AirGestures, Desktop, Window


def screens():
    primary = QApplication.primaryScreen()
    return sorted(QApplication.screens(), key=lambda screen: (screen != primary, screen.name()))


def pointer_position(movement, previous, position, bounds, relative):
    x, y, width, height = bounds
    if movement is None:
        return position
    if relative:
        if previous is None:
            return position
        px = position[0] + (movement[0] - previous[0]) * width * 1.65
        py = position[1] + (movement[1] - previous[1]) * height * 1.65
    else:
        px = x + (movement[0] - .12) / .76 * (width - 1)
        py = y + (movement[1] - .12) / .76 * (height - 1)
    return round(max(x, min(x + width - 1, px))), round(max(y, min(y + height - 1, py)))


class GesturePointer(QWidget):
    def __init__(self, screen, camera_id, relative=False, parent=None, *, all_displays=False):
        super().__init__(parent, Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.setWindowTitle("JARVIS Air Mouse" if not relative else "JARVIS Virtual Touchpad")
        self.setStyleSheet("background:#06131a;color:#b5eee6")
        self.relative = relative
        self.native = sys.platform == "win32" and not relative
        self.press = MousePress()
        self.feedback_until = 0
        self.gestures = AirGestures()
        self.last_frame = 0
        self.mode = QLabel("Waiting for a hand")
        self.desktop = None
        self.next_layout_check = 0
        self.scope = QLabel()
        self.previous = None
        self.last_click = 0.0
        self.scroll_delta = 0.0
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        layout = QVBoxLayout(self)
        self.scope.setStyleSheet("color:#5ceec4;font-weight:600")
        layout.addWidget(self.scope)
        self.text = QLabel("Starting camera…")
        self.text.setWordWrap(True)
        layout.addWidget(self.text)
        self.mode.setStyleSheet("color:#5ceec4;font-weight:600")
        layout.addWidget(self.mode)
        self.worker = GestureCamera(camera_id, self)
        if self.native:
            self.worker.air_threshold = .40
            self.meter = QProgressBar()
            self.meter.setRange(0, 100)
            self.meter.setFormat("Pinch  %p%")
            self.meter.setStyleSheet("QProgressBar{border:1px solid #28605a;text-align:center}"
                                     "QProgressBar::chunk{background:#206958}")
            layout.addWidget(self.meter)
            layout.addWidget(QLabel("Pinch sensitivity    ·    slide right for easier taps"))
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(24, 60)
            slider.setValue(40)
            slider.valueChanged.connect(lambda n: setattr(self.worker, "air_threshold", n/100))
            layout.addWidget(slider)
            self.window_mode = QCheckBox("Grab windows from anywhere")
            self.window_mode.toggled.connect(self._switch_mode)
            layout.addWidget(self.window_mode)
            self.practice = QPushButton("Test click or hold here")
            self.click_count = 0
            self.practice.pressed.connect(lambda: self.practice.setText("Button down · open to release"))
            self.practice.released.connect(lambda: self.practice.setText("Released"))
            self.practice.clicked.connect(self._practice_click)
            layout.addWidget(self.practice)
            self.worker.finished.connect(self._cancel_input)
            QApplication.instance().aboutToQuit.connect(self._cancel_input)
        stop = QPushButton("Stop camera control")
        stop.clicked.connect(self.close)
        layout.addWidget(stop)
        self.resize(332, 355 if self.native else 210)
        self.set_target(screen, all_displays)
        self.worker.continuous = True
        self.worker.movement.connect(self._move)
        self.worker.status.connect(self._status)
        self.watchdog = QTimer(self)
        self.watchdog.timeout.connect(self._check_stop)
        self.watchdog.start(75)
        self.worker.start()

    def set_target(self, screen, all_displays):
        self._cancel_input()
        self.screen_target = screen
        self.all_displays = all_displays
        self.desktop = self.previous = None
        self.next_layout_check = 0
        self.scope.setText("All displays" if all_displays else "Single display")
        area = screen.availableGeometry()
        self.move(area.right() - self.width() - 15, area.top() + 20)

    def _cancel_input(self):
        self.previous = None
        self.gestures.reset()
        try:
            self.press.reset()
        except OSError:
            self.mode.setText("Windows blocked release · use the physical mouse")

    def _practice_click(self):
        self.click_count += 1
        self.practice.setText(f"Clicks received   ·   {self.click_count}")

    def _switch_mode(self):
        self._cancel_input()
        self._status("Pinch and drag")

    def _layout(self, now):
        if self.desktop is None or now >= self.next_layout_check:
            origin = None if self.all_displays else self.screen_target.geometry().getRect()[:2]
            layout = Desktop.read(origin)
            if self.desktop != layout:
                self.gestures.reset()
                self.previous = None
                self.desktop = layout
                if self.all_displays:
                    self.scope.setText(f"All displays   ·   {len(layout.monitors)} active")
            self.next_layout_check = now + .5
        return self.desktop

    def _status(self, status):
        if "Pinch and drag" in status:
            status = "Point to move · Tap pinch to click · Two pinches scroll. "
            if self.native:
                status += ("Hold to grab a window. Add a second pinch to resize. Pull down to minimize. "
                           if self.window_mode.isChecked() else
                           "Hold to press. Move to drag. Grab a title bar to move an app. Open fingers to release. ")
            status += "Ctrl+Alt+F10 stops camera control."
        self.text.setText(status)

    def _check_stop(self):
        if self.native and (time.monotonic() - self.last_frame > .45 or (self.press.down and not self.press.start)):
            self._cancel_input()
        if not self.all_displays and self.screen_target not in QApplication.screens():
            self.close()
        elif sys.platform == "win32":
            import ctypes

            pressed = ctypes.windll.user32.GetAsyncKeyState
            if all(pressed(key) & 0x8000 for key in (0x11, 0x12, 0x79)):
                self.close()

    def _desktop_motion(self, event, now):
        import win32api

        before = self.desktop
        layout = self._layout(now)
        if before != layout:
            self._cancel_input()
        move = win32api.SetCursorPos
        gap = event.pinch_gap
        self.meter.setValue(0 if gap is None else max(0, min(100, round(100*(1-(gap-self.worker.air_threshold)/.6)))))
        if event.pointer is None:
            self.press.reset()
        elif not event.pinches and self.gestures.blocked and self.gestures.window is None:
            # An open hand re-arms pointing immediately after a camera interruption.
            self.gestures.reset()
        if event.pointer is not None and not self.gestures.blocked:
            if len(event.pinches) == 1 and self.gestures.volume is None:
                if self.previous is None and self.gestures.start is None:
                    self.gestures.blocked = True
                elif not self.window_mode.isChecked():
                    return self.press.update(now, event.pinches[0], layout, move), None
            elif not event.pinches and self.press.start is not None:
                return self.press.release(now, move), None
        pending_grab = self.gestures.start is not None and not self.gestures.window
        action, value = self.gestures.update(event, now, lambda: Window.under_cursor(layout))
        if action == "pointer" and event.pointer is not None:
            if pending_grab and self.window_mode.isChecked() and self.press.history:
                self.press.update(now, event.pointer, layout, move)
                return self.press.release(now, move), None
            point = layout.point(event.pointer)
            if self.press.aim(now, point):
                move(point)
        return action, value

    def _move(self, event):
        if self.worker.stop_event.is_set():
            return
        from core.desktop_screen import desktop_unlocked

        if not desktop_unlocked():
            self._cancel_input()
            return
        import pyautogui

        try:
            now = time.monotonic()
            if event.captured_at and now - event.captured_at > .35:
                self._cancel_input()
                return
            if now - self.last_frame > .5:
                self._cancel_input()
            self.last_frame = now
            if self.native:
                import pywintypes
                pyautogui.failSafeCheck()
                try:
                    action, value = self._desktop_motion(event, event.captured_at or now)
                except (pywintypes.error, RuntimeError, OSError):
                    self._cancel_input()
                    self.gestures.blocked = True
                    action, value = "unavailable", None
                window = self.gestures.window
                moving = "Grabbed · release to drop"
                if window and window.maximized:
                    moving = ("Release to transfer maximized app" if window.target != window.source
                              else "Move to another screen and release")
                message = {
                    "idle": "Ready", "pointer": "Pointing", "scroll": "Scroll",
                    "pinch": "Pinch detected · open to click", "move": moving,
                    "clicked": "Click", "holding": "Holding left button", "drag": "Dragging · open to drop",
                    "released": "Dropped", "dismiss": "Release to minimize", "unavailable": "Input unavailable · retry",
                    "volume": "Volume · raise or lower your hand",
                    "resize": f"Resize · {round((value or 1)*100)}%",
                }[action]
                if action in {"clicked", "released", "unavailable"}:
                    self.feedback_until = now + .5
                if action != "pointer" or now >= self.feedback_until:
                    self.mode.setText(message)
                if action == "volume" and value:
                    pyautogui.press("volumeup" if value > 0 else "volumedown", _pause=False)
                if action not in {"pointer", "scroll"}:
                    if event.pointer is None and not event.pinches:
                        self.previous = None
                    self.scroll_delta = 0.0
                    return
            else:
                self.mode.setText("Touchpad" if event.pointer else "Ready")
            if event.pointer is not None and (self.relative or sys.platform != "win32"):
                pos = QCursor.pos()
                area = self.screen_target.geometry()
                x, y = pointer_position(event.pointer, self.previous, (pos.x(), pos.y()),
                                        area.getRect(), self.relative)
                # Keep ordinary PyAutoGUI failsafe corners available to a physical mouse.
                pyautogui.failSafeCheck()
                if not event.select or self.relative or self.previous is None:
                    # Never park on a fail-safe corner from a camera gesture.
                    QCursor.setPos(max(area.left()+1, min(area.right()-1, x)),
                                   max(area.top()+1, min(area.bottom()-1, y)))
            self.previous = event.pointer
            if not self.native and event.select and time.monotonic() - self.last_click > .42:
                pyautogui.click(_pause=False)
                self.last_click = time.monotonic()
            if len(event.pinches) == 2:
                self.scroll_delta += event.pan[1] * 26
                steps = int(self.scroll_delta)
                if steps:
                    pyautogui.scroll(steps, _pause=False)
                    self.scroll_delta -= steps
            else:
                self.scroll_delta = 0.0
        except pyautogui.FailSafeException:
            self.close()

    def closeEvent(self, event):
        self._cancel_input()
        self.worker.stop_event.set()
        self.watchdog.stop()
        if self.worker.isRunning():
            # Keep the thread owner alive while a camera driver finishes reading.
            self.hide()
            self.worker.finished.connect(self.deleteLater)
            event.ignore()
        else:
            super().closeEvent(event)


class BootStatus(QWidget):
    def __init__(self, parent):
        super().__init__(parent, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setStyleSheet(
            "QWidget{background:#07141b;color:#a9f4e3} QLabel{font-size:15px;padding:10px}"
            "QProgressBar{border:1px solid #32685e;background:#102831} QProgressBar::chunk{background:#67ddbb}"
        )
        layout = QVBoxLayout(self)
        self.message = QLabel("JARVIS · Starting dashboard")
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        layout.addWidget(self.message)
        layout.addWidget(self.progress)
        self.resize(350, 82)
        center = parent.frameGeometry().center()
        self.move(center.x() - 175, center.y() - 41)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._advance)
        self.timer.start(25)

    def _advance(self):
        value = max(0, self.progress.value()) + 2
        self.progress.setValue(value)
        if value >= 100:
            self.close()


class DeskFeed(QLabel):
    def __init__(self):
        super().__init__("Starting desk camera…")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("background:#07141b;color:#98e7d7")

    def show_frame(self, data):
        pixmap = QPixmap()
        if pixmap.loadFromData(data):
            self.setPixmap(pixmap.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                         Qt.TransformationMode.SmoothTransformation))


def projection(screen, title, canvas, parent):
    window = QWidget(parent, Qt.WindowType.Tool)
    window.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    window.setWindowTitle(title)
    layout = QVBoxLayout(window)
    layout.addWidget(canvas, stretch=1)
    close = QPushButton("Close projected HUD")
    close.clicked.connect(window.close)
    layout.addWidget(close)
    window.setGeometry(screen.availableGeometry())
    return window
