"""Exercise the complete Air Mouse path with landmarks and a private Qt test button."""

import ctypes
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as Point
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QSettings, Qt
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
    def test_training_commands(self):
        from actions.device_hub import device_hub
        from core.text_assistant import TextAssistant, direct_phrase

        assistant = Point(registry=Mock(), player=Mock())
        TextAssistant.command(assistant, "/air praactice")
        assistant.registry.run.assert_not_called()

        for prompt, mode in (
            ("Jarvis, calibrate air mouse.", "calibrate"),
            ("Jarvis, practice air mouse", "practice"),
            ("عاير التحكم باليد", "calibrate"),
        ):
            command = direct_phrase(prompt)
            self.assertEqual(command, "/air " + mode)
            TextAssistant.command(assistant, command)
            assistant.registry.run.assert_called_with(
                "device_hub", {"action": "air_" + mode}, {"player": assistant.player}
            )
            player = Mock()
            device_hub({"action": "air_" + mode}, player)
            player.display_tool.assert_called_once_with("air_" + mode, 0)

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
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.settings = QSettings(str(Path(directory.name) / "air.ini"), QSettings.Format.IniFormat)
        displays = Desktop(tuple(Monitor(b, b) for b in ((-1920, 0, 0, 1080), (0, 0, 1920, 1080))))
        for p in (
            patch.object(GestureCamera, "start"),
            patch("core.air_panel.QSettings", return_value=self.settings, Status=QSettings.Status),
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

    def test_minimum_saved_sensitivity_initialises_detector(self):
        self.settings.setValue("camera-0/sensitivity", 20)
        other = GesturePointer(screens()[0], 0, all_displays=True)
        self.addCleanup(other.close)
        self.assertEqual(other.worker.air_threshold, .20)

    def test_delayed_release_cannot_click(self):
        self.step(0, .9)
        self.step(.10, .2)
        with patch("core.hud_tools.time.monotonic", return_value=self.now + .60):
            self.step(.18, .9)
        self.assertIsNone(self.panel.press.start)
        self.assertFalse(self.output)

    def test_camera_queue_preserves_tap_across_repeated_poses(self):
        for pairs in (((0, .9),), ((.04, .9), (.08, .2)), ((.12, .2), (.16, .9))):
            for t, gap in pairs:
                event = self.tracker.air_input([hand(gap)], .40, 4 / 3, self.now + t)
                self.panel.worker._post(event, None)
            self.app.processEvents()
        self.assertEqual(self.output, [True, False])

    def test_camera_queue_cancels_click_across_missing_hand(self):
        self.step(0, .9)
        self.step(.10, .2)
        self.assertIsNotNone(self.panel.press.start)
        for i, hands in enumerate(([], [hand(.9)])):
            event = self.tracker.air_input(hands, .40, 4 / 3, self.now + .15 + i * .04)
            self.panel.worker._post(event, None)
        self.app.processEvents()
        self.assertIsNone(self.panel.press.start)
        self.assertEqual(self.output, [])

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

    def test_training_and_calibration_never_move_desktop(self):
        panel = self.panel.panel
        panel.set_mode("air_calibrate")
        self.assertFalse(panel.practice.isEnabled())
        for stage, gap in enumerate((0.9, 0.32, 0.87)):
            for frame in range(10):
                self.step(stage * 0.8 + frame * 0.08, gap)
        self.assertIsNone(panel.calibration)
        self.assertTrue(panel.practice.isChecked() and panel.practice.isEnabled())
        self.assertEqual(int(self.settings.value(panel.key)), 51)
        self.assertEqual(self.panel.worker.air_threshold, 0.51)
        self.step(2.4, 0.9)
        self.step(2.5, 0.47)
        self.step(2.6, 0.86)
        self.step(2.8, 0.9)
        self.step(2.9, 0.32)
        self.step(3.3, 0.34)
        self.assertTrue(panel.map.held)
        self.assertLess(panel.map.point[0], 0)
        self.step(3.4, 0.32, x=0.57)
        self.step(3.5, 0.32, x=0.72)
        self.assertGreater(panel.map.point[0], 0)
        self.step(3.6, 0.9, x=0.72)
        self.step(3.7, 0.9, x=0.72)
        self.assertFalse(panel.map.held)
        self.assertEqual(panel.count, 2)
        for t, y in ((3.71, 0.4), (3.75, 0.6)):
            hands = [hand(0.2, x=x, y=y) for x in (0.3, 0.7)]
            self.panel._move(self.tracker.air_input(hands, 0.51, 4 / 3, self.now + t))
        self.assertFalse(self.moves or self.output)
        sys.modules["pyautogui"].scroll.assert_not_called()
        sys.modules["pyautogui"].press.assert_not_called()
        panel.practice.click()
        self.step(3.8, 0.9, x=0.72)
        self.step(3.9, 0.42, x=0.72)
        self.step(4.3, 0.42, x=0.72)
        self.assertEqual(self.output, [True])
        panel.set_mode("air_practice")
        self.assertEqual(self.output, [True, False])

    def test_training_discard_incomplete_or_unstable_poses(self):
        panel = self.panel.panel
        panel.set_mode("air_calibrate")
        for frame in range(8):
            self.step(frame * 0.08, 0.93)
        self.step(0.64)
        self.assertEqual(panel.meter.value(), 0)
        for frame in range(16):
            self.step(0.72 + frame * 0.08, 0.94 if frame % 2 else 0.61)
        self.assertFalse(panel.calibration.poses)
        panel.calibrate.click()
        self.assertIsNone(panel.calibration)
        self.assertTrue(panel.practice.isChecked())
        self.assertFalse(self.settings.contains(panel.key))
        self.assertFalse(self.moves or self.output)

    def test_saved_sensitivity_is_camera_specific(self):
        self.panel.panel.slider.setValue(58)
        for camera, expected in ((0, 0.58), (1, 0.40)):
            another = GesturePointer(screens()[0], camera, all_displays=True)
            self.addCleanup(another.close)
            self.assertEqual(another.worker.air_threshold, expected)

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

    def test_whiteboard_uses_calibrated_worker_and_never_sends_input(self):
        self.step(0, 0.93)
        self.step(0.1, 0.21)
        self.step(0.5, 0.21)
        self.panel.open_board()
        board = self.panel.board
        self.assertEqual(self.output, [True, False])
        self.moves.clear()
        self.assertTrue(self.panel.worker.preview_enabled)
        self.step(0.6, 0.93)
        self.step(0.68, 0.93)
        self.step(0.73, 0.27)
        self.step(0.83, 0.23, x=0.43)
        self.step(1.1, 0.24, x=0.51)
        last = board.ink.current[2][-1]
        self.step(1.16, 0.88, x=0.51)
        self.step(1.22, 0.9, x=0.51)
        self.assertEqual(len(board.ink.past), 1)
        self.assertEqual(board.ink.past[0][2][-1], last)
        self.assertFalse(self.moves)
        self.assertEqual(self.output, [True, False])
        self.assertFalse(sys.modules["pyautogui"].scroll.called)
        board.close()
        self.assertTrue(self.panel.worker.stop_event.is_set())
        self.assertFalse(self.panel.worker.preview_enabled)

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
