"""Simulated desktop geometry and Windows adapters. No real user input or app changes."""

import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from actions.device_hub import device_hub
from core.air_windows import AirGestures, Desktop, Monitor, Window, placement
from core.hud_tools import GesturePointer
from core.text_assistant import direct_phrase
from core.viewport import HandInput

LEFT = Monitor((-1920, 0, 0, 1080), (-1920, 0, 0, 1040))
PRIMARY = Monitor((0, 0, 1920, 1080), (0, 0, 1920, 1040))
PAIR = Desktop((LEFT, PRIMARY))


class DesktopTests(unittest.TestCase):
    def test_voice_and_hub_defaults(self):
        player = Mock()
        for phrase in (
            "start air mouse",
            "start air mouse on both screens",
            "Jarvis, enable air mouse on all monitors",
        ):
            self.assertEqual(direct_phrase(phrase), "/air mouse")
        self.assertEqual(direct_phrase("start air mouse on screen two"), "/air 2")
        for action, params, expected in [
            ("air_mouse", {}, 0),
            ("air_mouse", {"display": 2}, 2),
            ("touchpad", {}, 1),
            ("hud", {}, 2),
            ("air_stop", {}, 1),
        ]:
            device_hub({"action": action, **params}, player)
            player.display_tool.assert_called_with(action, expected)

    def test_cursor_maps_both_halves_and_avoids_fail_safe_corners(self):
        self.assertEqual(PAIR.point((0, 0)), (-1919, 1))
        self.assertEqual(PAIR.point((1, 1)), (1918, 1078))
        path = [PAIR.point((x / 100, 0.5))[0] for x in range(101)]
        self.assertEqual(path, sorted(path))
        self.assertLess(path[49], 0)
        self.assertGreater(path[51], 0)
        self.assertEqual(Desktop((LEFT,)).point((1, 1)), (-2, 1078))

    def test_offset_screen_and_empty_space(self):
        small = Monitor((1920, 400, 3200, 1120), (1920, 400, 3200, 1080))
        layout = Desktop((PRIMARY, small))
        self.assertEqual(layout.point((0.87, 0.12))[1], 401)
        self.assertEqual(layout.drag((1800, 500), 0.2, 0)[0], small)
        self.assertEqual(
            placement((150, 70, 1700, 900), (1600, 400), (2200, 505), small.work, 1, True, fit=True),
            (1920, 400, 1280, 680),
        )

    def test_partial_crossing_then_drop_on_left(self):
        args = ((120, 80, 800, 500), (520, 100), (-80, 120), LEFT.work, 1, True)
        self.assertEqual(placement(*args, fit=False), (-480, 100, 800, 500))
        self.assertEqual(placement(*args, fit=True), (-800, 100, 800, 500))

    def test_vertical_transfer_does_not_minimize(self):
        below = Monitor((0, 1080, 1920, 2160), (0, 1080, 1920, 2120))
        window = Window()
        window.desktop = Desktop((PRIMARY, below))
        window.source = PRIMARY
        window.anchor = (200, 200)
        window.minimizable = True
        self.assertFalse(window.can_dismiss(0, 0.65))
        self.assertTrue(window.can_dismiss(0, 0.1))

    def test_monitor_reconnect_resets_grab(self):
        state = SimpleNamespace(
            desktop=PAIR,
            next_layout_check=1,
            all_displays=True,
            previous=(0.2, 0.3),
            gestures=Mock(),
            scope=Mock(),
        )
        with patch.object(Desktop, "read", return_value=Desktop((PRIMARY,))) as read:
            self.assertEqual(GesturePointer._layout(state, 0.7), PAIR)
            read.assert_not_called()
            self.assertEqual(GesturePointer._layout(state, 1.2), Desktop((PRIMARY,)))
            state.gestures.reset.assert_called_once()
            self.assertIsNone(state.previous)
            state.scope.setText.assert_called_once()

    @unittest.skipUnless(sys.platform == "win32", "Windows API adapter")
    def test_window_and_cursor_cross_together(self):
        import win32con as c

        for maximized in (False, True):
            for start, end in ((0.31, 0.69), (0.69, 0.31)):
                state = c.SW_SHOWMAXIMIZED if maximized else c.SW_SHOWNORMAL
                anchor = PAIR.point((start, 0.5))
                x, y = anchor
                with patch.dict(sys.modules, win32api=Mock(), win32gui=Mock(), win32process=Mock()):
                    api, gui = sys.modules["win32api"], sys.modules["win32gui"]
                    api.GetCursorPos.return_value = anchor
                    gui.GetWindowLong.side_effect = lambda _, i: (
                        c.WS_OVERLAPPEDWINDOW if i == c.GWL_STYLE else 0
                    )
                    gui.GetWindowPlacement.return_value = (0, state)
                    gui.GetWindowRect.return_value = (x - 200, y - 50, x + 400, y + 300)
                    gui.GetAncestor.return_value = 123
                    gestures = AirGestures()
                    for now, px in ((0, start), (0.4, start), (0.8, end)):
                        gestures.update(
                            HandInput(pointer=(px, 0.5), pinches=((px, 0.5),)),
                            now,
                            lambda: Window.under_cursor(PAIR),
                        )
                    self.assertLessEqual(
                        abs(api.SetCursorPos.call_args.args[0][0] - PAIR.point((end, 0.5))[0]), 1
                    )
                    if maximized:
                        gui.SetWindowPos.assert_not_called()
                    gestures.update(HandInput(pointer=(end, 0.5), select=True), 0.95)
                    _, _, left, _, width, _, _ = gui.SetWindowPos.call_args.args
                    self.assertTrue(left + width <= 0 if end < 0.5 else left >= 0)
                    if maximized:
                        gui.ShowWindow.assert_called_with(123, c.SW_SHOWMAXIMIZED)
                    else:
                        gui.ShowWindow.assert_not_called()
                    self.assertIsNone(gestures.window)
