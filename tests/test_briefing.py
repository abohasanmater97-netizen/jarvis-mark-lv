"""Headless tests. No microphone, camera, network, or personal records."""
import asyncio
import os
import tempfile
import threading
import unittest
from dataclasses import replace
from pathlib import Path
from queue import Queue
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QBuffer, QIODevice
from PyQt6.QtGui import QColor, QImage
from PyQt6.QtWidgets import QApplication

from core import local_organizer, visual_brief as vb
from core.text_assistant import direct_phrase
from core.visual_brief_ui import BriefingPanel


class Briefs(unittest.TestCase):
    def setUp(self):
        self.q = Queue()
        self.service = vb.VisualBriefs(self.q.put)
        self.addCleanup(self.service.shutdown)

    def test_intents(self):
        for phrase, expected in [
            ("Open situation briefing", "/briefing"),
            ("Show a situation briefing on Mars", "/briefing Mars"),
            ("افتح موجز عن المريخ", "/briefing المريخ"),
            ("قارن الموجزين", "/briefing compare"),
            ("Show the sources", "/briefing sources"),
            ("Save this briefing", "/briefing save"),
            ("Next photo", "/briefing next-photo"),
            ("Refresh the briefing", "/briefing refresh"),
            ("Enable briefing hand controls", "/briefing brief-hands-on"),
        ]:
            self.assertEqual(direct_phrase(phrase), expected)

    def test_private_and_home_no_web(self):
        self.service.open_panel()
        self.assertTrue(self.q.get().home)
        for topic in ("Explain my notes", "شو اسمي", "what is my API key", "explain this C:\\notes.pdf"):
            self.service.present(topic, "Local response", manual=True)
            self.assertFalse(self.service.refresh(self.q.get()))
        self.assertIsNone(self.service._worker)

    def test_switch_while_busy_cache_and_refresh(self):
        started, release = threading.Event(), threading.Event()

        def sources(query):
            if query == "slow":
                started.set()
                release.wait(4)
            return (vb.Source(query, "Excerpt", "https://example.org"),)

        def final():
            while True:
                item = self.q.get(timeout=2)
                if not item.pending:
                    return item

        with patch.object(vb, "public_sources", side_effect=sources) as calls, \
                patch.object(vb, "public_images", return_value=()), patch.object(vb, "public_clips", return_value=()):
            try:
                self.service.present("slow", manual=True)
                self.assertTrue(started.wait(1))
                self.service.present("new", manual=True)
                self.assertEqual(final().sources[0].title, "new")
                self.service.present("new", "Fresh local answer", manual=True)
                cached = final()
                self.assertTrue(cached.cached)
                self.assertEqual(cached.answer, "Fresh local answer")
                self.assertEqual(calls.call_count, 2)
                self.service.refresh(cached)
                self.assertEqual(final().refresh_of, cached.number)
                self.assertEqual(calls.call_count, 3)
            finally:
                release.set()


class Panel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.panel = BriefingPanel("#00d4ff", service=Mock())
        self.panel.resize(960, 640)
        self.panel.show()
        self.addCleanup(self.panel.close)
        self.addCleanup(self.panel.shutdown)
        self.first = vb.Brief(1, "First", ("Overview",), answer="Full text")
        self.second = vb.Brief(2, "Second", ("Details",), sources=(vb.Source("Reference", "Quote", "https://example.org"),))

    def test_views_and_refresh(self):
        p = self.panel
        p.update_brief(vb.Brief(0, "Start", (), home=True))
        self.assertTrue(p._ideas.isVisible())
        p.update_brief(self.first)
        p.update_brief(self.second)
        p.control("compare")
        self.assertEqual(p._compare_layout.count(), 2)
        p.control("sources")
        self.assertFalse(p._media.isVisible())
        p.control("previous")
        p.update_brief(replace(self.second, status="updated"))
        self.assertEqual(p._current, self.first)
        p.control("latest")
        self.assertEqual(p._current.status, "updated")
        p.update_brief(replace(self.second, number=3, refresh_of=2))
        self.assertEqual(len(p._history), 2)
        p.resize(342, 660)
        self.app.processEvents()
        self.assertTrue(p._narrow)
        self.assertTrue(p.save_button.geometry().right() < p.width())

    def test_note_saved_once(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(local_organizer, "DATABASE", Path(tmp)/"test.db"):
            self.panel.update_brief(replace(self.second, answer="a"*6000))
            self.panel.control("save")
            self.panel.control("save")
            rows = local_organizer.list_entries("note")
            self.assertEqual(len(rows), 1)
            self.assertIn("https://example.org", rows[0][2])

    def test_photo_navigation_and_swipe(self):
        images = []
        for colour in ("red", "blue"):
            img = QImage(64, 64, QImage.Format.Format_RGB32)
            img.fill(QColor(colour))
            buf = QBuffer()
            buf.open(QIODevice.OpenModeFlag.WriteOnly)
            img.save(buf, "PNG")
            images.append(vb.Asset(colour, "Test", "https://example.org", bytes(buf.data())))
        p = self.panel
        p.update_brief(replace(self.first, images=tuple(images)))
        p.control("photo")
        p.control("zoom-in")
        self.assertGreater(p._photo_dialog.view.zoom, 1)
        p.worker = SimpleNamespace(stop_event=threading.Event())
        try:
            p._photo_motion(SimpleNamespace(swipe=(-1, 0)))
            self.assertEqual(p._photo_index, 1)
            self.assertEqual(p._photo_dialog.view.zoom, 1)
        finally:
            p.worker = None
        p.control("close-photo")
        self.assertIsNone(p._photo_dialog)


class Mute(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from main import JarvisLive
        j = self.j = JarvisLive.__new__(JarvisLive)
        j.ui = Mock(muted=True)
        j._awake = j._ptt_enabled = j._is_speaking = False
        j._screen_watch = Mock()
        j._screen_watch.active.return_value = False
        j._wake_enabled = True
        j._wake_sleep_timeout = 120
        j._speaking_lock = threading.Lock()
        j._out_latency = 0

    async def tick(self):
        with patch("main.asyncio.sleep", new=AsyncMock(side_effect=[None, asyncio.CancelledError()])):
            with self.assertRaises(asyncio.CancelledError):
                await self.j._run_sleep_watch()

    async def test_stays_awake_while_muted(self):
        j = self.j
        self.assertEqual(j._on_mute_change(True, True), "MUTED")
        j._last_user_speech -= 3600
        await self.tick()
        self.assertTrue(j._awake)
        j._local_idle_state()
        j.ui.set_state.assert_called_with("MUTED")
        j.ui.muted = False
        self.assertEqual(j._on_mute_change(False, True), "LISTENING")
        await self.tick()
        self.assertTrue(j._awake)
        j._last_user_speech -= 121
        await self.tick()
        self.assertFalse(j._awake)

    async def test_manual_sleep_and_video(self):
        j = self.j
        self.assertEqual(j._on_mute_change(True, False), "SLEEPING")
        j._on_mute_change(True, True)
        j.sleep("manual")
        self.assertFalse(j._awake)
        self.assertEqual(j._on_mute_change(False, True), "SLEEPING")

    async def test_muted_queue_drops_audio(self):
        j = self.j
        j.session = AsyncMock()
        j.out_queue = Mock(get=AsyncMock(side_effect=[{"data": b"audio"}, asyncio.CancelledError()]))
        with self.assertRaises(asyncio.CancelledError):
            await j._send_realtime()
        j.session.send_realtime_input.assert_not_called()
