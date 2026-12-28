"""Forma account and reminder tests use fake rows, an isolated vault and no live credentials."""

import asyncio
import shutil
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from core import forma, forma_agenda

DAY = "2027-01-11"
NOW = datetime.fromisoformat(DAY + " 16:30")
EVENT = {"id": DAY + "/training/16:30", "name": "Gym", "at": DAY + " 16:30"}
SERVER = "https://example.supabase.co"


def connected():
    return {
        "session": {
            "server": SERVER,
            "uid": "one",
            "access": "example",
            "refresh": "rotate",
            "expires": time.time() + 3600,
        },
        "synced": time.time(),
        "events": [EVENT],
        "sent": [],
        "since": DAY + " 00:00",
        "paused": False,
    }


class Timeline(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "requires Node.js with TypeScript support")
    def test_actual_forma_timeline(self):
        settings = {
            "ar": False,
            "school": "School",
            "scheduleChanges": [
                {
                    "repeat": "weekly",
                    "from": "2027-01-04",
                    "blocks": {
                        "training": {"time": "17:35", "name": "Custom gym"},
                        "custom-test": {"name": "Call home", "time": "19:10"},
                        "bed": {"hidden": True},
                    },
                }
            ],
        }
        payload = {
            "settings": settings,
            "start": DAY,
            "end": DAY,
            "logs": [{"date": DAY, "subjects": {"study1": 1}, "completed_blocks": {"study2": True}}],
            "sessions": [],
        }
        rows = forma.render(payload)
        found = {e["at"][11:]: e["name"] for e in rows}
        self.assertEqual(found["17:35"], "Custom gym")
        self.assertIn("English", found["18:10"])
        self.assertEqual(found["19:10"], "Call home")
        self.assertNotIn("19:45", found)
        snapshot = forma._snapshot(forma.render(dict(payload, includeDone=True)))
        self.assertEqual(snapshot["events"], rows)
        self.assertEqual([e["at"][11:] for e in snapshot["completed"]], ["19:45"])
        self.assertNotIn("21:45", found)
        payload["logs"][0]["mode"] = "holiday"
        payload["sessions"] = [{"date": DAY, "completed_at": "done"}]
        settings["ar"] = True
        rows = forma.render(payload)
        self.assertFalse(any("/school/" in e["id"] or "/training/" in e["id"] for e in rows))
        self.assertTrue(any("الاستيقاظ" in e["name"] for e in rows))

    @unittest.skipUnless(shutil.which("node"), "requires Node.js with TypeScript support")
    def test_personal_and_overnight(self):
        routine = {
            "life": "school",
            "focus": "gcse",
            "wake": "08:00",
            "start": "09:00",
            "end": "16:00",
            "train": "18:05",
            "bed": "00:30",
            "weekly": [0] * 7,
        }
        habits = [{"id": "h1", "start": DAY, "period": "morning", "target": 7, "label": "Stretch"}]
        payload = {
            "start": DAY,
            "end": DAY,
            "settings": {"routine": routine, "habits": habits},
            "logs": [],
            "sessions": [],
        }
        rows = forma.render(payload)
        self.assertIn("Stretch", [e["name"] for e in rows])
        self.assertTrue(any(e["at"].endswith("18:05") for e in rows))
        self.assertEqual(rows[-1]["at"], "2027-01-12 00:30")
        payload["logs"] = [{"date": DAY, "habits": {"h1": True}}]
        self.assertNotIn("Stretch", [e["name"] for e in forma.render(payload)])

    def test_routing(self):
        from core.text_assistant import direct_phrase

        self.assertEqual(direct_phrase("Jarvis, what's next on Forma?"), "/forma next")
        self.assertEqual(direct_phrase("شو عندي اليوم على فورما؟"), "/forma today")
        self.assertIsNone(forma.phrase("open Forma"))

    def test_due_window(self):
        s = connected()
        self.assertFalse(forma.due(s, NOW - timedelta(seconds=1)))
        self.assertEqual(forma.due(s, NOW), [EVENT])
        self.assertFalse(forma.due(s, NOW + timedelta(minutes=11)))
        self.assertFalse(forma.due(dict(s, paused=True), NOW))
        self.assertFalse(forma.due(dict(s, since=DAY + " 16:31"), NOW))

    def test_read_plan_without_consuming_reminders(self):
        state = connected()
        done = {"name": "Lunch", "at": DAY + " 12:00", "done": True, "id": "lunch"}
        later = {"name": "Study", "at": DAY + " 17:15", "id": "study"}
        tomorrow = {"name": "Breakfast", "at": "2027-01-12 08:00", "id": "breakfast"}
        state.update(forma._snapshot([done, EVENT, later, tomorrow]))
        state["sent"] = [EVENT["id"]]
        self.assertEqual(forma_agenda.describe(state, NOW, "next"), "It's time for Gym now.")
        full = forma_agenda.describe(state, NOW, "both")
        self.assertIn("12 PM, Lunch, completed.", full)
        self.assertIn("5:15 PM, Study", full)
        self.assertNotIn("Breakfast", full)
        self.assertNotIn("Lunch", forma_agenda.describe(state, NOW, "today"))
        self.assertIn("Breakfast", forma_agenda.describe(state, NOW, "tomorrow"))
        self.assertIn("tomorrow at 8 AM", forma_agenda.describe(state, NOW + timedelta(hours=2), "next"))
        self.assertEqual(state["sent"], [EVENT["id"]])
        self.assertIn("last synced", forma_agenda.describe(dict(state, error=True), NOW, "next"))
        self.assertIn("reconnect", forma_agenda.describe({}, NOW, "next"))

    def test_agenda_refreshes_old_data_even_when_alerts_paused(self):
        state = dict(connected(), paused=True, attempt=0)
        with (
            patch.object(forma, "read", return_value=(1, state)),
            patch.object(forma, "check", return_value=(2, state, [])) as sync,
        ):
            forma_agenda.answer("full")
            sync.assert_called_once_with(force=True)
        self.assertTrue(state["paused"])

    def test_scoped_queries(self):
        with (
            patch.object(forma, "project", return_value=(SERVER, "public")),
            patch.object(forma.requests, "Session") as session,
            patch.object(forma, "render") as render,
        ):
            http = session.return_value.__enter__.return_value
            http.get.return_value.status_code = 200
            http.get.return_value.json.side_effect = [
                [{"ar": False, "school": "School", "routine": None}],
                [],
                [],
            ]
            forma.fetch(connected()["session"], NOW)
            self.assertEqual(http.get.call_count, 3)
            for call in http.get.call_args_list:
                params = call.kwargs["params"]
                self.assertEqual(params["user_id"], "eq.one")
                self.assertNotIn("*", params["select"])
                self.assertNotIn("notes", params["select"])
                self.assertNotIn("photo", params["select"])
            self.assertNotIn("routine", render.call_args.args[0]["settings"])
            http.post.assert_not_called()


@unittest.skipUnless(sys.platform == "win32", "Windows DPAPI")
class Reminders(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(tmp) / "vault.db"
        self.enterContext(patch.object(forma, "vault", return_value=self.path))
        self.enterContext(patch.object(forma, "project", return_value=(SERVER, "public")))

    def test_saved_link_disconnect_and_dedup(self):
        with (
            patch.object(forma, "authenticate", return_value=connected()["session"]),
            patch.object(forma, "fetch", return_value=[EVENT]),
        ):
            forma.connect("person@example.invalid", "example-pass")
        self.assertNotIn(b"example-pass", self.path.read_bytes())
        self.assertNotIn(b"training", self.path.read_bytes())
        rev, s = forma.read()
        s["since"] = DAY + " 00:00"
        forma.write(s, rev)
        rev, _, events = forma.check(NOW)
        self.assertEqual(events, [EVENT])
        forma.acknowledge(rev, events)
        self.assertFalse(forma.check(NOW)[2])
        forma.command("disconnect")
        self.assertIsNone(forma.write(s, rev))
        self.assertEqual(forma.read()[1], {})

    def test_sync_skips_completions_and_offline_fallback(self):
        state = connected()
        state["synced"] -= 12
        forma.write(state)
        with patch.object(forma, "fetch", return_value=[]):
            self.assertFalse(forma.check(NOW)[2])
        forma.write(state)
        with patch.object(forma, "fetch", side_effect=OSError()):
            self.assertEqual(forma.check(NOW)[2], [EVENT])
        with patch.object(forma, "fetch", side_effect=forma.Expired()):
            self.assertFalse(forma.check(NOW, force=True)[2])
        self.assertNotIn("session", forma.read()[1])

    def test_session_rotation_and_pause(self):
        state = connected()
        state["session"]["expires"] = 0
        forma.write(state)
        with (
            patch.object(forma, "authenticate", return_value=dict(connected()["session"], refresh="rotated")),
            patch.object(forma, "fetch", side_effect=OSError()),
        ):
            forma.check(NOW, force=True)
        self.assertEqual(forma.read()[1]["session"]["refresh"], "rotated")
        forma.command("pause")
        self.assertFalse(forma.check(NOW)[2])
        forma.command("resume")
        self.assertFalse(forma.read()[1]["paused"])


class Announce(unittest.IsolatedAsyncioTestCase):
    async def test_dashboard_and_voice(self):
        from main import JarvisLive

        ui = SimpleNamespace(muted=False, job_stop=threading.Event(), write_log=Mock(), show_content=Mock())
        live = SimpleNamespace(
            ui=ui,
            _dashboard=SimpleNamespace(broadcast=AsyncMock()),
            _phone_active=False,
            _is_speaking=False,
            _tail_active=lambda: False,
            _text_lock=asyncio.Lock(),
            _local_stt_lock=threading.Lock(),
            _last_user_speech=0,
            _local_speech_stop=threading.Event(),
            set_speaking=Mock(),
            _speak_local=Mock(),
            session=None,
            _local_idle_state=Mock(),
        )

        async def finish(_):
            ui.job_stop.set()

        with (
            patch.object(forma, "check", return_value=(1, connected(), [EVENT])),
            patch.object(forma, "acknowledge") as ack,
            patch("asyncio.sleep", finish),
            patch("core.desktop_screen.desktop_unlocked", return_value=True),
            patch("core.whatsapp_attendant.call_active", return_value=False),
        ):
            await JarvisLive._run_forma_reminders(live)
            ui.show_content.assert_called_once_with("FORMA REMINDER", "16:30 · Gym")
            live._dashboard.broadcast.assert_awaited_once()
            live._speak_local.assert_called_once_with("It's time for Gym.")
            ack.assert_called_once_with(1, [EVENT])
            ui.job_stop.clear()
            ui.muted = True
            await JarvisLive._run_forma_reminders(live)
            self.assertEqual(live._speak_local.call_count, 1)
            self.assertEqual(ui.show_content.call_count, 2)
