"""Desktop input tests. No real pointer events, typing or desktop captures."""

import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from core import desktop_input as di
from core.desktop_screen import Display
from core.input_commands import input_request
from core.text_assistant import TextAssistant, direct_phrase
from core.windows_ocr import _label_groups

SCREENS = [Display("primary", (0, 0, 1920, 1080), True), Display("left", (-1280, -300, 0, 724), False)]


class Commands(unittest.TestCase):
    def test_direct_commands(self):
        for command, expected in [
            ("Jarvis, move my mouse to display two.", {"action": "move", "center": True, "display": 2}),
            ("move the pointer left 5 pixels", {"action": "move", "dx": -5}),
            (
                "click on Save As on screen 2",
                {"action": "screen_click", "description": "save as", "exact_only": True, "display": 2},
            ),
            ("point at Edit", {"action": "screen_move", "description": "edit", "exact_only": True}),
            ("press control shift s", {"action": "hotkey", "keys": ["control", "shift", "s"]}),
            ("press page down", {"action": "press", "key": "pagedown"}),
            ("scroll up 5", {"action": "scroll", "direction": "up", "amount": 5}),
            ("type exactly Hello مرحبا", {"action": "type", "text": "Hello مرحبا"}),
        ]:
            with self.subTest(command=command):
                self.assertEqual(direct_phrase(command), "/input " + command)
                self.assertEqual(input_request(command), expected)

    def test_does_not_take_over_other_commands(self):
        for text in (
            "move Spotify to monitor 2",
            "please explain how to click",
            "start air mouse",
            "click Save then close",
            "at noon press enter",
            "press enter and send",
            "type this into ChatGPT",
        ):
            self.assertIsNone(input_request(text))
        self.assertTrue(direct_phrase("move Spotify to display 2").startswith("/move-window "))

    def test_dispatch_without_model_or_history(self):
        registry = Mock()
        registry.get_tool_declarations.return_value = []
        registry.run.return_value = "Typed 4 characters."
        with patch("core.text_assistant._local_model", return_value=False):
            assistant = TextAssistant(registry, None)
        with patch("core.text_assistant.conversation_recall.save") as save:
            self.assertEqual(assistant.reply("type exactly Test", spoken=True), "Typed 4 characters.")
            registry.run.assert_called_once_with(
                "computer_control", {"action": "type", "text": "Test"}, {"player": None}
            )
            save.assert_not_called()
            self.assertFalse(assistant.history)

    def test_phrase_detection(self):
        def word(text, x):
            return SimpleNamespace(text=text, bounding_rect=SimpleNamespace(x=x, width=25, height=15))

        line = SimpleNamespace(
            text="File Save As Save",
            words=[word("File", 1), word("Save", 34), word("As", 63), word("Save", 200)],
        )
        self.assertEqual(len(list(_label_groups(line, "save"))), 2)
        self.assertEqual(len(list(_label_groups(line, "Save As"))), 1)
        self.assertFalse(list(_label_groups(line, "As Save")))
        self.assertFalse(list(_label_groups(line, "Sav")))


class DesktopInput(unittest.TestCase):
    def setUp(self):
        self.pos = (50, 60)
        self.api = Mock()
        self.api.GetCursorPos.side_effect = lambda: self.pos
        self.api.GetAsyncKeyState.return_value = 0
        self.gui = Mock()
        self.events = []
        self.enterContext(patch.object(di, "desktop_displays", return_value=SCREENS))
        self.unlocked = self.enterContext(patch.object(di, "desktop_unlocked", return_value=True))
        self.focus = self.enterContext(patch.object(di, "foreground_window", return_value=(5, "app", 2, None)))
        self.sleep = self.enterContext(patch.object(di.time, "sleep"))
        self.send = self.enterContext(patch.object(di, "mouse_input", side_effect=self.record))
        self.typed = self.enterContext(patch.object(di, "type_unicode"))

    def record(self, flags, x=0, y=0, data=0):
        if flags == 0xC001:
            self.pos = (x * 3200 // 65536 - 1280, y * 1380 // 65536 - 300)
        self.events.append((flags, self.pos, data))

    def run_pointer(self, text):
        return di.Pointer(self.api, self.gui).run(input_request(text))

    def test_pixel_round_trip(self):
        for size in (1366, 1920, 3200, 3840, 7680, 65536):
            for pixel in range(size):
                units = di.absolute(pixel - 1280, -1280, size)
                self.assertEqual(units * size // 65536, pixel)
        for coordinate in (-1281, 1920):
            with self.assertRaises(ValueError):
                di.absolute(coordinate, -1280, 3200)

    def test_move_nudge_and_click(self):
        self.run_pointer("move the mouse to the centre of monitor two")
        self.assertEqual(self.pos, (-640, 212))
        self.assertLess(sum(args.args[0] for args in self.sleep.call_args_list), 0.1)
        self.run_pointer("move mouse right 3 pixels")
        self.assertEqual(self.pos, (-637, 212))
        self.run_pointer("double click at 100, 40 on screen 2")
        self.assertEqual(self.events[-4:], [(2, (-1180, -260), 0), (4, (-1180, -260), 0)] * 2)
        self.run_pointer("right click")
        self.assertEqual([e[0] for e in self.events[-2:]], [8, 16])
        self.run_pointer("scroll down 2")
        self.assertEqual(self.events[-1][2], -240)

    def test_cross_monitor_drag(self):
        self.run_pointer("drag from 101, 850 on display 1 to 20, 180 on display 2")
        self.assertEqual(
            [e for e in self.events if e[0] in (2, 4)], [(2, (101, 850), 0), (4, (-1260, -120), 0)]
        )
        self.assertLess(sum(args.args[0] for args in self.sleep.call_args_list), 0.35)

    def test_gap_and_missing_parameters_never_move(self):
        for params in [
            {"action": "drag", "x1": 12, "y1": 20},
            {"action": "click", "x": 50},
            {"action": "move"},
            {"action": "move", "x": -200, "y": 999},
            {"action": "click", "x": 1280, "y": 2, "display": 2},
            {"action": "move", "center": True, "display": 3},
        ]:
            with self.assertRaises(ValueError):
                di.Pointer(self.api, self.gui).run(params)
        self.assertFalse(self.events)

    def test_missed_target_no_click(self):
        self.send.side_effect = None  # OS accepts event but cursor stays put
        with self.assertRaisesRegex(ValueError, "Pointer moved"):
            self.run_pointer("click 80, 120")
        self.assertEqual(self.send.call_count, 1)
        self.assertEqual(self.send.call_args.args[0], 0xC001)

    def test_interrupted_drag_releases(self):
        self.api.GetAsyncKeyState.side_effect = lambda key: 0x8000 if key == 27 and self.events else 0
        with self.assertRaisesRegex(ValueError, "Escape"):
            self.run_pointer("drag from 50, 60 to 100, 200")
        self.assertEqual([e[0] for e in self.events], [2, 4])

    def test_locked_and_modifiers(self):
        self.unlocked.return_value = False
        with self.assertRaises(ValueError):
            self.run_pointer("click here")
        self.unlocked.return_value = True
        self.api.GetAsyncKeyState.side_effect = lambda vk: 0x8000 if vk == 17 else 0
        with self.assertRaises(ValueError):
            self.run_pointer("click here")
        self.send.assert_not_called()

    def test_keyboard(self):
        text = "English مرحبا 🌏" * 8
        di.keyboard({"action": "smart_type", "text": text}, self.api, self.gui, None)
        self.gui.hotkey.assert_called_once_with("ctrl", "a", _pause=False)
        self.assertEqual("".join(c.args[0] for c in self.typed.call_args_list), text)
        self.assertLess(sum(c.args[0] for c in self.sleep.call_args_list), 0.05)
        self.gui.isValidKey.return_value = False
        with self.assertRaises(ValueError):
            di.keyboard({"action": "press", "key": "invalid"}, self.api, self.gui, None)

    def test_multiline_pastes_once(self):
        clipboard = Mock()
        di.keyboard({"action": "type", "text": "A\nB"}, self.api, self.gui, clipboard)
        clipboard.copy.assert_called_once_with("A\nB")
        self.gui.hotkey.assert_called_once_with("ctrl", "v", _pause=False)
        self.typed.assert_not_called()

    def test_no_typing_after_focus_change(self):
        self.focus.side_effect = [(5, "", 2, None), (5, "", 2, None), (9, "", 3, None)]
        with self.assertRaisesRegex(ValueError, "focused window changed"):
            di.keyboard({"action": "type", "text": "A" * 64}, self.api, self.gui, None)
        self.typed.assert_called_once_with("A" * 32)

    @unittest.skipUnless(sys.platform == "win32", "Windows action routing")
    def test_windows_action_integration(self):
        import actions.computer_control as control

        with (
            patch.dict(sys.modules, {"win32api": self.api}),
            patch.object(control, "pyautogui", self.gui),
            patch.object(control, "_read_screen_label", return_value=(-600, 120)),
            patch.object(control, "foreground_window", self.focus),
        ):
            self.assertIn("Mouse at", control.computer_control(input_request("point at Save on display 2")))
            self.assertEqual(self.pos, (-600, 120))
            self.assertFalse(any(e[0] == 2 for e in self.events))
            self.assertIn("Click at", control.computer_control(input_request("click on Save on display 2")))
            self.assertEqual(self.events[-1], (4, (-600, 120), 0))
            with di.input_session(), self.assertRaisesRegex(ValueError, "in progress"), di.input_session():
                self.fail("nested session accepted")
