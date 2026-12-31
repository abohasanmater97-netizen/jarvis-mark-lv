"""Use synthetic briefings and images only. Do not open hardware or external services."""

import asyncio
import os
import time
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from core import daily_watch, local_organizer
from core import visual_brief as vb
from core.local_vision import LocalVision
from core.text_assistant import direct_phrase


class StageRouting(unittest.TestCase):
    def test_stage_routes(self):
        self.assertEqual(direct_phrase("Jarvis, open stage"), "/briefing stage")
        self.assertEqual(direct_phrase("That’ll be all. Thanks Jarvis."), "/briefing orb")
        self.assertEqual(direct_phrase("افتح شاشة العرض"), "/briefing stage")
        self.assertEqual(direct_phrase("Give me my daily briefing"), "/daily")
        self.assertEqual(vb._public_topic("What do we know about the solar system?"), "solar system")
        self.assertFalse(vb._public_topic("What do we know about my emails?"))

    def test_stream_merges_answer_and_media_only_once(self):
        output = []
        with patch.object(vb, "get_visual_brief_enabled", return_value=False):
            service = vb.VisualBriefs(output.append)
        self.addCleanup(service.shutdown)
        question = "What do we know about Mars?"
        with (
            patch.object(vb, "public_images", return_value=()) as images,
            patch.object(vb, "public_sources", return_value=()),
            patch.object(vb, "public_clips", return_value=()),
        ):
            service.stage(True)
            rev = service.revision
            service.narrate("What do we know about my account?", "Private data must never be searched.", rev)
            self.assertFalse(output)
            service.narrate(question, "Mars is the fourth planet from the Sun.", rev)
            service.narrate(question, "Mars is the fourth planet from the Sun. Two moons.", rev)
            final = "Mars is the fourth planet from the Sun. It has two moons."
            self.assertTrue(service.present(question, final, revision=rev))
            for _ in range(100):
                if not output[-1].pending:
                    break
                time.sleep(0.02)
            images.assert_called_once_with("Mars")
            self.assertFalse(output[-1].pending)
            self.assertEqual({b.number for b in output}, {1})
            self.assertEqual(output[-1].answer, final)
            service.stage(False)
            self.assertFalse(service.enabled)
            self.assertFalse(service.present(question, final, revision=rev))

    def test_automatic_topics_and_switches(self):
        self.assertEqual(direct_phrase("Jarvis, enable auto stage"), "/briefing stage-auto")
        self.assertEqual(direct_phrase("Disable auto stage"), "/briefing stage-manual")
        for q, topic in (
            ("Jarvis, what do we know about Bruce Wayne?", "Bruce Wayne"),
            ("How do solar panels work?", "solar panels"),
            ("Who is Cristiano Ronaldo?", "Cristiano Ronaldo"),
            ("Show me photos and videos of Mars", "Mars"),
            ("مين هو كريستيانو رونالدو؟", "كريستيانو رونالدو"),
        ):
            self.assertEqual(vb.auto_stage_topic(q), topic)
        for q in ("Who is calling?", "What is my account?", "What time is it?",
                  "What did I finish on Forma?", "Show me my screen", "How are you?", "Explain this file",
                  "What is a verification code?", "افتح شاشة العرض", "شو عندي اليوم؟",
                  "Can you open calculator?", "Tell me about user@example.org", "Close stage"):
            self.assertFalse(vb.auto_stage_topic(q), q)

    def test_auto_window_is_opened_once_and_only_for_current_public_turn(self):
        output = []
        question = "Tell me about Mars"
        with (patch.object(vb, "get_auto_stage", return_value=False),
              patch.object(vb, "save_auto_stage") as save,
              patch.object(vb, "get_visual_brief_enabled", return_value=False),
              patch.object(vb, "public_images", return_value=()) as images,
              patch.object(vb, "public_clips", return_value=()) as clips,
              patch.object(vb, "public_sources", return_value=())):
            service = vb.VisualBriefs(output.append)
            self.addCleanup(service.shutdown)
            self.assertFalse(service.begin_stage(question, 0))
            service.configure_stage(True)
            save.assert_called_once_with(True)
            self.assertTrue(service.begin_stage(question, 0))
            self.assertEqual(output[0].answer, "")
            self.assertTrue(service.take_open(1))
            service.stage(True)
            self.assertFalse(service.take_open(1))
            self.assertFalse(service.begin_stage(question, 0))
            self.assertTrue(service.can_preview(question, 0))
            service.narrate(question, "Mars is red.", 0)
            for _ in range(100):
                if not output[-1].pending:
                    break
                time.sleep(.01)
            self.assertTrue(service.present(question, "Mars is red. It has two moons.", revision=0))
            self.assertFalse(service.begin_stage("Who is calling?", 1))
            self.assertFalse(service.can_preview("Who is calling?", 1))
            self.assertFalse(service.present("Who is calling?", "A private answer.", revision=1))
            service.stage(False)
            self.assertFalse(service.begin_stage(question, 0))
            self.assertFalse(service.present(question, "A late chunk.", revision=0))
            self.assertEqual(output[-1].answer, "Mars is red. It has two moons.")
            images.assert_called_once_with("Mars")
            clips.assert_called_once_with("Mars")

    def test_ogg_video_gets_a_small_webm_preview(self):
        page = {"title": "File:Test.ogv", "imageinfo": [{
            "mime": "application/ogg", "url": "https://upload.wikimedia.org/test.ogv",
            "size": 100_000_000, "extmetadata": {"LicenseShortName": {"value": "CC BY"}},
        }]}
        preview = "https://upload.wikimedia.org/preview.webm"
        derivative = {"videoinfo": [{"derivatives": [{"type": "video/webm", "src": preview, "width": 426}]}]}
        with patch.object(vb, "_api", side_effect=[[page], [derivative]]):
            self.assertEqual(vb.public_clips("sample")[0].video, preview)

    def test_live_opens_before_speech_and_handles_missing_final_flag(self):
        from main import JarvisLive

        def message(text=None, finished=False, output=None):
            sc = SimpleNamespace(
                input_transcription=SimpleNamespace(text=text, finished=finished) if text is not None else None,
                output_transcription=SimpleNamespace(text=output) if output else None, turn_complete=False,
            )
            return SimpleNamespace(server_content=sc, tool_call=None, data=None)

        for final in (True, False):
            live = Mock(_dashboard=None, _interrupted=False, _typed_visual_turn=None, _turn_done_event=None)
            live.ui.holo_active = False
            live.ui.visual_briefs.revision = 7
            live._begin_stage = JarvisLive._begin_stage.__get__(live)
            start = live.ui.visual_briefs.begin_stage

            async def receive():
                yield message("Tell me")
                start.assert_not_called()
                yield message("about Mars")
                start.assert_not_called()
                if final:
                    yield message("", finished=True)
                    start.assert_called_once_with("Tell me about Mars", 7)
                yield message(output="Mars is red.")
                start.assert_called_once_with("Tell me about Mars", 7)
                live.ui.stage_preview.assert_called_once_with("Tell me about Mars", "Mars is red.", 7, True)
                yield message(output="It has two moons.")
                start.assert_called_once()
                raise asyncio.CancelledError

            live.session.receive = receive
            with (patch("core.desktop_screen.desktop_unlocked", return_value=True),
                  patch("core.whatsapp_attendant.call_active", return_value=False),
                  self.assertRaises(asyncio.CancelledError)):
                asyncio.run(JarvisLive._receive_audio(live))
            start.reset_mock()
            with patch("core.desktop_screen.desktop_unlocked", return_value=False):
                live._begin_stage("Explain gravity", 8)
                start.assert_not_called()

    def test_day_and_call_gate(self):
        now = datetime(2026, 1, 5, 7, 30)
        data = ([(now.timestamp() + 300, "calendar-1", "Revision")], [], (40, 80, 10, False))
        with (
            TemporaryDirectory() as root,
            patch.object(local_organizer, "DATABASE", Path(root) / "test.db"),
            patch.object(daily_watch, "snapshot", return_value=data),
            patch("core.personal_brief.settings", return_value={}),
        ):
            alerts = daily_watch.alerts(now)
            self.assertEqual(len(alerts), 3)
            self.assertIn("Revision", alerts[-1][0])
            self.assertFalse(daily_watch.alerts(now))
        with patch("core.confirm.request") as gate, patch("core.telephone.send") as send:
            daily_watch.approve_call("sample", "Daily summary")
            send.assert_not_called()
            gate.call_args.args[3]()
            send.assert_called_once_with("call", "sample", "Daily summary")

    def test_no_vision_upload_to_remote_models(self):
        report = Mock()
        with (
            patch("requests.Session") as factory,
            patch("core.local_vision.desktop_unlocked", return_value=True),
        ):
            agent = LocalVision("test", lambda: True, report)
            client = factory.return_value.__enter__.return_value
            client.post.return_value.status_code = 200
            client.post.return_value.json.return_value = {
                "remote_host": "elsewhere",
                "capabilities": ["vision"],
            }
            agent.busy.acquire()
            agent._analyse("test", np.zeros((2, 2, 3), dtype=np.uint8))
            client.post.assert_called_once()
            self.assertFalse(client.trust_env)
            self.assertFalse(client.post.call_args.kwargs["allow_redirects"])
            self.assertNotIn("images", str(client.post.call_args))
            self.assertFalse(LocalVision("model:cloud", lambda: True, report).model)

    def test_vector_fallback_respects_privacy_and_date(self):
        from core import conversation_recall as recall
        from core import semantic_recall as sem

        with TemporaryDirectory() as root, patch.object(local_organizer, "DATABASE", Path(root) / "test.db"):

            def encode(texts):
                vectors = np.zeros((len(texts), 384), dtype="<f4")
                vectors[:, 0] = 1
                return vectors

            with patch.object(sem, "ROOT", Path(root)), patch.object(sem, "embed", side_effect=encode):
                recall.save("Car service", "Mechanic")
                self.assertEqual(recall.recall("automobile")[0][2], "Mechanic")
                self.assertEqual(recall.recall("yesterday automobile"), [])
                self.assertEqual(recall.recall("my private key"), [])


class StageLayout(unittest.TestCase):
    def test_screens_and_dismissal(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt6.QtCore import Qt
        from PyQt6.QtTest import QTest
        from PyQt6.QtWidgets import QApplication

        from core.stage import Stage, panels

        app = QApplication.instance() or QApplication([])
        hud = SimpleNamespace(_amp_disp=0.35, muted=False, state="LISTENING", speaking=True)
        stage = Stage(SimpleNamespace(hud=hud))
        stage.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        stage.show()
        try:
            self.assertFalse(stage.grab().isNull())
            stage.preview("What do we know about Mars?", "One. Two. Three. Four. Five.")
            stage.started -= 3
            for w, h in ((1280, 720), (1920, 1080), (2560, 1080), (768, 1024)):
                stage.resize(w, h)
                app.processEvents()
                self.assertFalse(stage.grab().isNull())
                rects = panels(w, h)
                for n, box in enumerate(rects):
                    self.assertTrue(stage.rect().contains(box.toRect()))
                    self.assertFalse(any(box.intersects(old) for old in rects[:n]))
            QTest.keyClick(stage, Qt.Key.Key_Left)
            self.assertIn(stage.focus, range(5))
            stage.present(vb.Brief(1, "private", ("hidden",)))
            self.assertFalse(stage.question)
            QTest.keyClick(stage, Qt.Key.Key_Escape)
            self.assertFalse(stage.timer.isActive())
        finally:
            stage.close()
