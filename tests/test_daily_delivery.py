"""Late sign-in, partial delivery and calendar timing. All data is temporary."""
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from core import daily_watch as watch
from core import local_organizer as organizer


class Delivery(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 5, 5, 8, 20).astimezone()
        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(organizer, "DATABASE", Path(directory) / "agenda.db"))
        self.data = ([], [], (50, 30, 14, False))
        self.enterContext(patch.object(watch, "snapshot", return_value=self.data))
        self.enterContext(patch("core.personal_brief.settings", return_value={}))

    def test_call_between_notices_preserves_rest(self):
        first, second = watch.pending(self.now)
        self.assertIn("Battery", first[1])
        self.assertIsNone(second[1])
        self.assertTrue(watch.claim(first[0]))
        self.assertEqual(watch.pending(self.now), [second])
        with patch.object(watch, "brief", side_effect=ValueError), self.assertRaises(ValueError):
            watch.alerts(self.now)
        self.assertIn("Good morning", watch.alerts(self.now)[0][0])
        self.assertFalse(watch.pending(self.now))

    def test_late_brief_does_not_repeat(self):
        def keys(hour):
            return [k for k, text in watch.due(self.now.replace(hour=hour), self.data) if text is None]
        self.assertEqual(keys(7), keys(9))
        self.assertEqual(keys(19), keys(21))
        self.assertFalse(keys(10) or keys(18) or keys(22))

    def test_calendar_grace_excludes_ended_and_seen(self):
        start = self.now - timedelta(minutes=5)
        organizer.save("event", "Expired", start=start, end=self.now - timedelta(minutes=1))
        organizer.save("event", "Old", start=self.now - timedelta(minutes=16))
        organizer.save("event", "Ongoing", start=start)
        ident = organizer.save("event", "Seen", start=start)
        watch.claim(f"calendar-{ident}-{int(start.timestamp())}")
        rows = [line for key, line, _ in watch.pending(self.now) if key.startswith("calendar-")]
        self.assertEqual(rows, ["Ongoing started at 08:15."])
