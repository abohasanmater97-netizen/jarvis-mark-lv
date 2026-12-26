"""Exercise the complete Air Mouse path with landmarks and a private Qt test button."""

import ctypes
import os
import sys
import time
import unittest
from types import SimpleNamespace as Point
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from core import windows_input
from core.air_pinch import Pinch
from core.air_windows import Desktop, Monitor
from core.hud_tools import GesturePointer, screens
from core.viewport import GestureCamera, GestureTracker


def hand(gap, x=0.36, y=0.4, bend=0):
    marks = [Point(x=x, y=y + 0.14) for _ in range(21)]
    marks[0].y = y + 0.26
    marks[5].y = marks[9].y = y + 0.06
    marks[8].y = y + bend
    marks[4] = Point(x=x - gap * 0.2 / (4 / 3), y=y + bend)
    return marks


class Detection(unittest.TestCase):
    def test_requires_open_hand_then_tolerates_jitter(self):
        sensor = Pinch()
        samples = [
            sensor.sample(hand(gap), i * 0.06, 0.40, 4 / 3)[1] is not None
            for i, gap in enumerate((0.2, 0.9, 0.36, 0.42, 0.43, 0.49, 0.8, 0.38, 0.85, 0.9))
        ]
        self.assertEqual(samples, [False, False, True, True, True, True, True, True, True, False])

    def test_sendinput_flags_and_rejection(self):
        send = Mock(return_value=1)
        with patch.object(ctypes, "WinDLL", create=True, return_value=Point(SendInput=send)):
            for down, flag in ((True, 2), (False, 4)):
                windows_input.left_button(down)
                count, ptr, size = send.call_args.args
                event = ctypes.cast(ptr, ctypes.POINTER(windows_input._Input)).contents
                self.assertEqual(
                    (count, event.kind, event.data.mouse.flags, size),
                    (1, 0, flag, ctypes.sizeof(windows_input._Input)),
                )
            send.return_value = 0
            with self.assertRaises(OSError):
                windows_input.left_button(True)


@unittest.skipUnless(sys.platform == "win32", "Windows Air Mouse controller")
class Clicks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.output = []
        self.moves = []
        self.now = time.monotonic()
        self.tracker = GestureTracker()
        displays = Desktop(tuple(Monitor(b, b) for b in ((-1920, 0, 0, 1080), (0, 0, 1920, 1080))))
        for p in (
            patch.object(GestureCamera, "start"),
            patch.object(Desktop, "read", return_value=displays),
            patch("core.desktop_screen.desktop_unlocked", return_value=True),
            patch("win32api.SetCursorPos", side_effect=self.moves.append),
            patch.dict(sys.modules, pyautogui=Mock()),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.panel = GesturePointer(screens()[0], 0, all_displays=True)
        self.panel.press.send = self.send
        self.panel.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        self.panel.show()
        self.addCleanup(self.panel.close)

    def send(self, down):
        self.output.append(down)
        operation = QTest.mousePress if down else QTest.mouseRelease
        operation(self.panel.practice, Qt.MouseButton.LeftButton)

    def step(self, t, gap=None, **kw):
        hands = [hand(gap, **kw)] if gap is not None else []
        self.panel._move(self.tracker.air_input(hands, self.panel.worker.air_threshold, 4 / 3, self.now + t))

    def test_fast_and_slow_click_and_bend(self):
        self.step(0, 0.9)
        anchor = self.moves[-1]
        self.step(0.07, 0.61, bend=0.04)
        self.step(0.10, 0.25, bend=0.045)
        self.step(0.14, 0.83, bend=0.02)
        self.assertEqual(self.moves[-1], anchor)
        self.assertEqual(self.panel.click_count, 1)
        self.step(0.2, 0.25)
        self.step(0.38, 0.24, bend=0.05)
        self.step(0.41, 0.8)
        self.assertEqual(self.output, [True, False, True, False])
        self.assertEqual(self.panel.click_count, 2)

    def test_hold_and_drag_across_monitors(self):
        self.step(0, 0.9)
        self.step(0.06, 0.23)
        self.step(0.40, 0.25)
        self.assertTrue(self.panel.practice.isDown())
        self.assertLess(self.moves[-1][0], 0)
        self.step(0.46, 0.25, x=0.53)
        self.step(0.53, 0.33, x=0.72)
        self.assertGreater(self.moves[-1][0], 0)
        self.step(0.61, 0.85, x=0.72)
        self.assertTrue(self.panel.press.down)
        self.step(0.69, 0.87, x=0.72)
        self.assertFalse(self.panel.practice.isDown())
        self.assertEqual(self.output, [True, False])

    def test_no_click_after_interruption(self):
        self.step(0, 0.9)
        self.step(0.06, 0.22)
        self.step(0.10)
        self.step(0.20, 0.93)
        self.assertFalse(self.output)
        self.step(0.3, 0.2)
        self.step(0.67, 0.21)
        self.step(0.75)
        self.assertEqual(self.output, [True, False])
        self.assertFalse(self.panel.press.down)

    def test_window_mode_still_grabs_and_drops(self):
        self.panel.window_mode.setChecked(True)
        with patch("core.hud_tools.Window.under_cursor") as acquire:
            self.step(0, 0.9)
            self.step(0.05, 0.22)
            self.step(0.47, 0.23)
            self.step(0.56, 0.25, x=0.55)
            self.step(0.63, 0.86, x=0.55)
            self.step(0.71, 0.9, x=0.55)
            acquire.assert_called_once()
            acquire.return_value.place.assert_called()
            acquire.return_value.drop.assert_called_once()
            self.assertFalse(self.output)

    def test_early_drag_and_second_hand_cancel(self):
        self.step(0, 0.9)
        self.step(0.04, 0.21)
        self.step(0.21, 0.23, x=0.46)
        self.assertEqual(self.output, [True])
        two = self.tracker.air_input([hand(0.1), hand(0.1, x=0.8)], 0.4, 4 / 3, self.now + 0.3)
        self.panel._move(two)
        self.assertEqual(self.output, [True, False])
        self.assertFalse(self.panel.press.down)

    def test_camera_stall_and_close_release(self):
        self.step(0, 0.8)
        self.step(0.06, 0.2)
        self.step(0.41, 0.2)
        self.panel.last_frame -= 1
        self.panel._check_stop()
        self.assertEqual(self.output, [True, False])
        self.step(0.6, 0.93)
        self.step(0.65, 0.93)
        self.step(0.7, 0.2)
        self.step(1.1, 0.2)
        self.panel.close()
        self.assertEqual(self.output, [True, False, True, False])
