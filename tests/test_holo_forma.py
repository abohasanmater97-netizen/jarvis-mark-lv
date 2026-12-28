"""Read/write boundary tests. No real session, personal data, desktop mouse or camera."""

import asyncio
import os
import subprocess
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from core import forma_editor as panel
from core.holo_commands import phrase

ACCOUNT = ("https://example.invalid", "owner")
DAY = "2026-09-02"
STAMP = DAY + "T12:00:00+00:00"


class EditorTests(unittest.TestCase):
    def setUp(self):
        self.identity = self.enterContext(patch.object(panel, "identity", return_value=ACCOUNT))
        self.editor = panel.Editor()
        self.editor.original = {("user_profiles", None): STAMP}
        self.http = Mock()
        self.http.request.return_value.status_code = 200
        self.http.request.return_value.json.return_value = [{"updated_at": STAMP}]
        self.drink = {
            "table": "daily_logs",
            "expected": None,
            "row": {
                "date": DAY,
                "updated_at": STAMP,
                "user_id": "holo",
                "details": {"water": [250]},
                "water_ml": 250,
            },
        }

    def test_new_drink_and_edit_guard(self):
        def save():
            args = self.editor.validate([self.drink])[0]
            return self.editor.save(self.http, "https://example.invalid/", *args)

        self.assertEqual(save()["row"]["user_id"], "holo")
        first = self.http.request.call_args
        self.assertEqual(first.args[0], "POST")
        self.assertEqual(first.kwargs["json"]["user_id"], "owner")
        with self.assertRaises(panel.Conflict):
            save()
        self.drink.update(expected=STAMP)
        self.drink["row"].update(updated_at=DAY + "T12:01:00Z", details={"water": [350]}, water_ml=350)
        self.http.request.return_value.json.return_value = []
        with self.assertRaises(panel.Conflict):
            save()
        edit = self.http.request.call_args
        self.assertEqual(edit.args[0], "PATCH")
        self.assertEqual(
            edit.kwargs["params"],
            {"select": "updated_at", "user_id": "eq.owner", "date": "eq." + DAY, "updated_at": "eq." + STAMP},
        )
        self.assertNotIn("user_id", edit.kwargs["json"])

    def test_scope_and_account_switch(self):
        for invalid in ["user_profiles?user_id=other", "other", "../../auth"]:
            with self.assertRaises(ValueError):
                self.editor.validate([dict(self.drink, table=invalid)])
        for row in [dict(self.drink["row"], user_id="other"), dict(self.drink["row"], water_ml=500)]:
            with self.assertRaises(ValueError):
                self.editor.validate([dict(self.drink, row=row)])
        self.identity.return_value = (ACCOUNT[0], "other")
        with self.assertRaises(panel.forma.Expired):
            self.editor.save(self.http, "", *self.editor.validate([self.drink])[0])
        self.http.request.assert_not_called()

    def test_holo_phrases(self):
        self.assertEqual(phrase("Open Forma on Holo Screen"), "forma schedule")
        self.assertEqual(phrase("Jarvis, open Holo Screen and show my Forma water"), "forma water")
        self.assertEqual(phrase("افتح فورما على شاشة الهولو"), "forma schedule")
        self.assertEqual(phrase("Open Forma", True), "forma schedule")
        from core.text_assistant import direct_phrase

        for request in (
            "jarvis, show me my froma schedule",
            "Show my Forma schedule.",
            "Hey Jarvis, show me my Forma schedule!",
            "Show me my former schedule",
            "Can you show me my schedule in Forma?",
            "فرجيني جدولي على فورما",
        ):
            self.assertEqual(direct_phrase(request), "/holoscreen forma schedule", request)
        self.assertEqual(direct_phrase("What's next on Forma?"), "/forma next")
        self.assertIsNone(phrase("text my friend show me my Forma schedule"))
        self.assertIsNone(phrase("I drank water"))

    def test_live_voice_opens_the_panel_without_model_tool_choice(self):
        from main import JarvisLive

        async def receive():
            for chunk, last in [("Jarvis, show me", False), ("my Froma schedule.", True)]:
                sc = SimpleNamespace(
                    output_transcription=None,
                    input_transcription=SimpleNamespace(text=chunk, finished=last),
                    turn_complete=last,
                )
                yield SimpleNamespace(data=None, tool_call=None, server_content=sc)
            raise asyncio.CancelledError

        live = Mock(_dashboard=None, _interrupted=False, _vision_close_pending=False, _turn_done_event=None)
        live.session.receive = receive
        live._screen_watch.active.return_value = False
        live._stop_screen_requested.return_value = False
        with self.assertRaises(asyncio.CancelledError):
            asyncio.run(JarvisLive._receive_audio(live))
        live.ui.control_holo_screen.assert_called_once_with("forma schedule")
        live.ui.visual_briefs.present.assert_not_called()

    @unittest.skipUnless(
        os.getenv("JARVIS_TEST_HOLO_FORMA"), "requires installed Forma packages and Qt WebEngine"
    )
    def test_hand_editor(self):
        # Chromium needs its own QApplication with a nonempty argv and a GUI platform.
        env = os.environ.copy()
        env.pop("QT_QPA_PLATFORM", None)
        subprocess.run(
            [sys.executable, "-m", "tests.holo_forma_probe"],
            env=env,
            check=True,
            cwd=panel.forma.ROOT,
            timeout=110,
        )
