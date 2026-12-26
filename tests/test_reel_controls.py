"""Tests use synthetic gestures, temporary records and mock catalog results."""

import os
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication, QPushButton

from actions import dashboard_widget as widget
from core import camera_offers as shop
from core import dashboard_widgets as data
from core.action_loader import ActionRegistry, _validate
from core.air_windows import AirGestures
from core.text_assistant import TextAssistant, direct_phrase
from core.viewport import GestureTracker, HandInput
from core.widget_panel import WidgetPanel


def pinch(x=0.3, y=0.4):
    return HandInput(pointer=(x, y), pinches=((x, y),))


class AirTests(unittest.TestCase):
    def setUp(self):
        self.air = AirGestures()
        self.window = Mock(minimizable=True)
        self.acquire = Mock(return_value=self.window)

    def feed(self, event, t):
        return self.air.update(event, t, self.acquire)[0]

    def test_short_tap_and_failed_grab(self):
        tap = HandInput(pointer=(0.3, 0.4), select=True)
        self.assertEqual(self.feed(pinch(), 0), "pinch")
        self.assertEqual(self.feed(tap, 0.19), "pointer")
        self.acquire.assert_not_called()
        self.acquire.return_value = None
        self.feed(pinch(), 1)
        self.assertEqual(self.feed(pinch(), 1.4), "unavailable")
        self.assertEqual(self.feed(tap, 1.5), "idle")

    def test_grab_resize_and_release(self):
        self.feed(pinch(), 0)
        self.assertEqual(self.feed(pinch(0.4), 0.5), "move")
        self.assertEqual(self.feed(HandInput(pinches=((0.2, 0.4), (0.6, 0.4))), 0.6), "resize")
        self.feed(HandInput(pinches=((0.1, 0.4), (0.7, 0.4))), 0.7)
        self.assertAlmostEqual(self.window.place.call_args.args[2], 1.5)
        self.assertEqual(self.feed(pinch(), 0.8), "resize")
        self.assertEqual(self.feed(HandInput(pointer=(0.2, 0.4)), 0.9), "idle")
        self.acquire.assert_called_once()

    def test_minimize_only_on_deliberate_release(self):
        for end, expected in [(HandInput(), False), (HandInput(pointer=(0.3, 0.9)), True)]:
            self.window.reset_mock()
            self.feed(pinch(), 0)
            self.assertEqual(self.feed(pinch(0.3, 0.9), 0.6), "dismiss")
            self.feed(end, 0.7)
            self.assertEqual(
                any(call.kwargs.get("minimize") for call in self.window.place.call_args_list), expected
            )
            self.assertIsNone(self.air.window)

    def test_scroll_does_not_grab(self):
        self.assertEqual(self.feed(HandInput(pinches=((0.2, 0.3), (0.5, 0.2))), 0), "scroll")
        self.feed(pinch(), 0.1)
        self.feed(pinch(), 0.6)
        self.acquire.assert_not_called()

    def test_opposite_hand_selects_once_even_when_order_changes(self):
        palm = [SimpleNamespace(x=0.3, y=0.7) for _ in range(21)]
        palm[9].y = 0.5
        for i in (8, 12, 16, 20):
            palm[i].y = 0.2
            palm[i - 2].y = 0.4
        pinch_hand = [SimpleNamespace(x=0.8, y=0.7) for _ in range(21)]
        pinch_hand[9].y = 0.5
        pinch_hand[4].y = pinch_hand[8].y = 0.35
        tracker = GestureTracker(navigation=True, split_selection=True)
        self.assertFalse(tracker.update([palm, pinch_hand], 0).select)
        pick = tracker.update([pinch_hand, palm], 0.16)
        self.assertTrue(pick.select)
        self.assertEqual(pick.pointer, (0.3, 0.2))
        self.assertFalse(tracker.update([palm, pinch_hand], 0.4).select)
        self.assertFalse(tracker.update([pinch_hand], 0.5).select)
        self.assertFalse(tracker.update([palm], 0.6).select)
        self.assertIsNone(GestureTracker().update([palm, pinch_hand], 0.8).pointer)

    def test_volume_landmarks_and_rate_limit(self):
        marks = [SimpleNamespace(x=0.5, y=0.7) for _ in range(21)]
        for i in (6, 9, 10, 14, 18):
            marks[i].y = 0.5
        marks[8].y = marks[20].y = 0.25
        tracker = GestureTracker()
        first = tracker.update([marks], 0)
        self.assertEqual(first.volume_y, 0.5)
        self.assertEqual(self.air.update(first, 0), ("volume", 0))
        for p in marks:
            p.y -= 0.10
        self.assertEqual(self.air.update(tracker.update([marks], 0.3), 0.3), ("volume", 1))
        self.assertEqual(self.air.update(first, 0.31), ("volume", 0))
        self.assertEqual(self.air.update(first, 0.5), ("volume", -1))
        marks[12].y = 0.1
        self.assertIsNone(tracker.update([marks], 0.6).volume_y)


class Widgets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        db = patch.object(data, "DATABASE", Path(folder.name) / "test.db")
        db.start()
        self.addCleanup(db.stop)
        self.panel = WidgetPanel()
        self.panel.resize(1000, 680)
        self.panel.show()
        self.addCleanup(self.panel.close)
        registry = ActionRegistry({"dashboard_widget": _validate(widget, widget.__file__)}, self.fail)
        with patch("core.text_assistant._local_model", return_value=False):
            self.chat = TextAssistant(registry, SimpleNamespace(show_widget=self.panel.control))

    def test_voice_routing(self):
        for phrase, result in (
            ("Jarvis, start air mouse", "/air mouse"),
            ("start air mouse on display two", "/air 2"),
            ("stop air mouse", "/air stop"),
            ("unfold Tokyo", "/globe Tokyo"),
            ("create a new focus timer widget", "/upgrade create a new focus timer widget"),
        ):
            self.assertEqual(direct_phrase(phrase), result)
        self.assertFalse(widget.widget_request("show me the first file"))
        self.assertEqual(
            widget.widget_request("show my Instagram analytics for the last seven days")["action"], "analytics"
        )
        self.assertEqual(widget.widget_request("find me three cameras under $1,000")["budget"], 1000)
        self.assertEqual(widget.widget_request("compare cameras under 600 pounds")["currency"], "GBP")

    def test_persist_reopen_and_toggle(self):
        send = self.chat.reply
        self.assertIn("0 of 3", send("Build me a daily habit tracker for gym, reading and coding"))
        self.assertIn("1 of 3", send("Check habit two"))
        self.assertIn("0 of 2", send("Make a tracker called School with maths and history"))
        self.assertIn("1 of 2", send("Mark habit maths done"))
        self.assertIn("1 of 3", send("Show my habits"))
        self.assertIn("0 of 3", send("Uncheck habit reading"))
        self.assertIn("0 of 3", send("Add habit Coding"))
        self.assertEqual(len(data.tracker("school")), 2)

    def test_midnight_and_week(self):
        data.tracker(add=["run"], change=("1", True), today=date(2026, 12, 31))
        row = data.tracker(today=date(2027, 1, 1))[0]
        self.assertEqual(row[1][-2:], [True, False])
        self.assertFalse(any(data.tracker(today=date(2027, 1, 7))[0][1]))

    def test_csv_limits_missing_days_and_negative_values(self):
        values = data.daily_metrics(
            'Report\nDate,Views,Net\n2026-01-03,1,0\n2026-01-09,"2,400",-5\n'.encode("utf-16")
        )
        self.assertEqual(len(values), 7)
        self.assertEqual(values[date(2026, 1, 9)], {"Views": 2400, "Net": -5})
        self.assertEqual(values[date(2026, 1, 4)], {})
        self.panel.chart(values)
        for raw in [b"invalid", b"Date,x\n2026-01-01,1\n2026-01-01,2", b"X" * 2000001]:
            with self.assertRaises(ValueError):
                data.daily_metrics(raw)

    @patch("core.camera_offers.requests.get")
    def test_prices_and_image_allowlist(self, get):
        get.return_value.json.return_value = {
            "resources": {
                "results": {
                    "products": [
                        {
                            "title": title,
                            "price": price,
                            "handle": handle,
                            "available": True,
                            "image": "https://example.com/image",
                        }
                        for title, price, handle in [
                            ("A Camera", "599", "a"),
                            ("Camera case", "12", "case"),
                            ("B Camera", "1000", "b"),
                            ("C Camera", "399", "c"),
                            ("D Camera", "100", "//wrong"),
                            ("E Camera", "nan", "e"),
                        ]
                    ]
                }
            }
        }
        self.assertEqual([o.price for o in shop.compare("USD", 1000)], [399, 599])
        get.assert_called_once()

    def test_hand_targets_and_stale_results(self):
        panel = self.panel
        panel.worker = Mock()
        panel.worker.stop_event.is_set.return_value = False
        with patch("threading.Thread.start"):
            panel.control({"action": "cameras", "currency": "USD", "budget": 1000})
        offers = [shop.Offer(name, Decimal(50), "", "Detail", b"") for name in ("A", "B", "C")]
        panel._offers_ready(panel.revision, offers, "")
        panel._motion(HandInput(swipe=(-1, 0)))
        self.assertEqual(panel.selected, 2)
        self.assertIn("A,", self.chat.reply("Show camera one"))
        self.assertIn("0 of 2", self.chat.reply("Make a habit tracker with run and read"))
        panel._offers_ready(panel.revision, offers, "")
        self.assertEqual(panel.kind, "tracker")
        self.app.processEvents()
        target = next(b for b in panel.scroll.widget().findChildren(QPushButton) if "read" in b.text())
        pos = target.mapTo(panel, target.rect().center())
        point = (0.12 + 0.76 * pos.x() / (panel.width() - 1), 0.12 + 0.76 * pos.y() / (panel.height() - 1))
        panel._motion(HandInput(pointer=point))
        panel._motion(HandInput(pointer=point, select=True))
        self.assertTrue(data.tracker()[1][1][-1])
        panel.hide()
        panel.worker.stop_event.set.assert_called_once()
        panel.worker = None
