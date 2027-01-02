"""Desktop HUD projection and hands-free pointer control."""

from __future__ import annotations

import sys
import time

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QCursor, QPixmap
from PyQt6.QtWidgets import QApplication, QLabel, QPushButton, QProgressBar, QVBoxLayout, QWidget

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
        self.setStyleSheet("background:#0b1c24;color:#b5eee6")
        self.relative = relative
        self.native = sys.platform == "win32" and not relative
        self.press = MousePress()
        self.board = None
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
        self.text = QLabel("Starting camera…")
        self.text.setWordWrap(True)
        self.worker = GestureCamera(camera_id, self)
        if self.native:
            from core.air_panel import AirPanel
            layout.setContentsMargins(16, 12, 16, 14)
            self.panel = AirPanel(self, camera_id)
            self.window_mode = self.panel.whole
            self.meter = self.panel.meter
            self.practice = self.panel.test
            self.click_count = 0
            layout.addWidget(self.panel)
            self.worker.finished.connect(self._cancel_input)
            self.worker.preview.connect(self._board_preview)
            QApplication.instance().aboutToQuit.connect(self._cancel_input)
        else:
            for item in (self.scope, self.text, self.mode):
                layout.addWidget(item)
        stop = QPushButton("Stop camera   ·   Ctrl + Alt + F10")
        stop.setStyleSheet("QPushButton{background:#321f26;color:#ffb6b6;border:1px solid #603642;"
                           "border-radius:7px;min-height:32px;font:600 13px 'Segoe UI'}"
                           "QPushButton:hover{background:#552633}")
        stop.clicked.connect(self.close)
        layout.addWidget(stop)
        self.resize(350, 450 if self.native else 210)
        self.set_target(screen, all_displays)
        self.worker.continuous = True
        self.worker.movement.connect(self._move)
        self.worker.status.connect(self._status)
        self.watchdog = QTimer(self)
        self.watchdog.timeout.connect(self._check_stop)
        self.watchdog.start(75)
        self.worker.start()

    def open_board(self):
        from core.air_board import AirBoard, Ink

        if self.board is None:
            self._cancel_input()
            owner = self.parentWidget() or self
            if getattr(owner, "_whiteboard_ink", None) is None:
                owner._whiteboard_ink = Ink()
            self.board = AirBoard(owner._whiteboard_ink, self.parentWidget())
            self.board.closed.connect(self.close)
            self.worker.preview_enabled = True
            self.hide()
        self.board.setScreen(self.screen_target)
        self.board.setGeometry(self.screen_target.availableGeometry())
        self.board.showMaximized()
        self.board.raise_()
        self.board.activateWindow()
        if self.worker.isFinished():
            self.board.camera_status = "Camera unavailable · use the mouse"

    def _board_preview(self, image):
        if self.board is not None and self.board.view == "Mirror" and self.board.isVisible():
            self.board.frame = image
            self.board.update()

    def leave_board(self):
        if self.board is not None:
            self.worker.preview_enabled = False
            self.board.closed.disconnect(self.close)
            self.board.finish()
            self.board.frame = None
            self.board.hide()
            self.board.deleteLater()
            self.board = None
            self._cancel_input()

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
        if self.board is not None:
            self.board.interrupt()
            self.board.frame = None
        self.previous = None
        self.scroll_delta = 0
        self.gestures.reset()
        if self.native:
            self.panel.simulator.reset()
            self.panel.map.show_position(None)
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
        if self.board is not None:
            self.board.camera_status = ("Show one hand" if "Pinch and drag" in status
                                        else "Camera unavailable · use the mouse")
            self.board.update()
            return
        if "Pinch and drag" in status:
            status = "Point to move. Pinch to click. Two pinches scroll."
            if self.native:
                if self.panel.practice.isChecked():
                    return
                status = ("Hold to grab a window. Add a second pinch to resize. Pull down to minimize."
                          if self.window_mode.isChecked() else
                          "Tap a pinch to click. Hold to press. Move your palm to drag, then open to release.")
        self.text.setText(status)

    def _check_stop(self):
        if self.native and ((self.last_frame and time.monotonic() - self.last_frame > .45)
                            or (self.press.down and not self.press.start)):
            self._cancel_input()
            self.last_frame = 0
            self.meter.setValue(0)
            if not self.worker.stop_event.is_set():
                self.mode.setText("Tracking paused · waiting for camera")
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
        now = time.monotonic()
        if event.captured_at and now - event.captured_at > .35:
            self._cancel_input()
            return
        captured = event.captured_at or now
        if event.interrupted or captured - self.last_frame > .45:
            self._cancel_input()
        self.last_frame = captured
        if self.board is not None:
            self.worker.preview_enabled = self.board.view == "Mirror" and not self.board.isMinimized()
            self.board.hand(event)
            return
        import pyautogui

        try:
            if self.native:
                import pywintypes
                import win32api
                gap = event.pinch_gap
                self.meter.setValue(0 if gap is None else max(0,min(100,round(100*(1-(gap-self.worker.air_threshold)/.6)))))
                try:
                    if self.panel.practice.isChecked():
                        layout = self._layout(now)
                        self.panel.map.desktop = layout
                        self.panel.train(event, layout, event.captured_at or now)
                        return
                    pyautogui.failSafeCheck()
                    action, value = self._desktop_motion(event, event.captured_at or now)
                    self.panel.map.desktop = self.desktop
                    self.panel.map.show_position(win32api.GetCursorPos() if event.pointer else None,
                                                 self.press.down or bool(self.gestures.window))
                    if action in {"clicked", "released"}:
                        self.panel.map.flash()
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
                    "idle": "Show an open hand", "pointer": event.pinch_hint or "Pointing", "scroll": "Scroll",
                    "pinch": "Pinch detected · open to click", "move": moving,
                    "clicked": "Click", "holding": "Holding left button", "drag": "Dragging · open to drop",
                    "released": "Dropped", "dismiss": "Release to minimize", "unavailable": "Input unavailable · retry",
                    "volume": "Volume · raise or lower your hand",
                    "resize": f"Resize · {round((value or 1)*100)}%",
                }[action]
                if action in {"clicked", "released", "unavailable"}:
                    self.feedback_until = now + .5
                if action != "pointer" or now >= self.feedback_until:
                    self.mode.setText("Live  /  " + message)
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
        self.leave_board()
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
