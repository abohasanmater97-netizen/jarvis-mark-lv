"""Synthetic audio. No network, speakers, microphone or voice downloads."""

import asyncio
import threading
import unittest
from unittest.mock import Mock, patch

import numpy as np

from core import live_voice as lv


class LiveVoiceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.enterContext(patch.object(lv.profiles, "live_studio_enabled", return_value=True))
        self.enterContext(patch.object(lv.profiles, "_piper_voice"))
        self.chunks = self.enterContext(patch.object(lv.profiles, "offline_chunks",
                                        return_value=[(np.ones(2205, dtype=np.int16), 22050)]))
        self.output = asyncio.Queue()
        self.log = Mock()
        self.voice = lv.LiveVoice(self.output, self.log)
        self.task = asyncio.create_task(self.voice.run())

    async def asyncTearDown(self):
        self.task.cancel()
        await asyncio.gather(self.task, return_exceptions=True)

    async def drain(self):
        async with asyncio.timeout(3):
            while self.voice.busy:
                await asyncio.sleep(.005)
        return b"".join(self.output.get_nowait() for _ in range(self.output.qsize()))

    async def test_studio_streams_before_end_and_excludes_original_audio(self):
        self.voice.audio(b"native")
        for fragment in ["At your", " ser", "vice", ", sir."]:
            self.voice.transcript(fragment)
        self.assertEqual(await self.drain(), b"\x01\x00" * 2400)
        self.assertEqual(self.chunks.call_args.args[:2], ("At your service, sir.", "jarvis"))
        self.voice.audio(b"original")
        self.voice.transcript(" The final thought")
        self.voice.finish()
        self.assertEqual(len(await self.drain()), 4800)
        self.assertEqual(self.chunks.call_count, 2)

    async def test_arabic_and_missing_transcript_have_one_native_output(self):
        self.voice.audio(b"first")
        self.voice.transcript("صباح الخير")
        self.voice.audio(b"second")
        self.voice.finish()
        self.voice.audio(b"third")
        self.voice.finish()
        self.assertEqual(await self.drain(), b"firstsecondthird")
        self.chunks.assert_not_called()

    async def test_engine_error_before_commit_releases_native_audio(self):
        self.chunks.side_effect = ValueError()
        self.voice.audio(b"backup")
        self.voice.transcript("First line. Second line.")
        self.voice.finish()
        self.assertEqual(await self.drain(), b"backup")
        self.log.assert_called_once()

    async def test_interrupt_discards_render_and_survives_next_turn(self):
        entered, release = threading.Event(), threading.Event()

        def render(text, stop, rate):
            if text == "Old.":
                entered.set()
                release.wait(2)
            return text.encode()

        with patch.object(lv, "render", side_effect=render):
            self.voice.transcript("Old. Still old.")
            self.voice.finish()
            self.assertTrue(await asyncio.to_thread(entered.wait, 2))
            self.voice.cancel()
            self.voice.transcript("New.")
            self.voice.finish()
            release.set()
            self.assertEqual(await self.drain(), b"New.")

    async def test_native_setting_and_next_turn_do_not_overlap(self):
        with patch.object(lv.profiles, "live_studio_enabled", return_value=False):
            self.voice.audio(b"native")
            self.voice.transcript("Hello.")
            self.voice.finish()
        self.voice.audio(b"ignored")
        self.voice.transcript("Next turn.")
        self.voice.finish()
        self.assertEqual(await self.drain(), b"native" + b"\x01\x00" * 2400)
        self.chunks.assert_called_once()

    async def test_interrupt_after_server_finished_does_not_discard_next_reply(self):
        from main import JarvisLive
        live = Mock(_live_voice=self.voice, audio_in_queue=self.output, _interrupted=False,
                    _screen_speech_stop=None, _turn_done_event=asyncio.Event())
        self.voice.transcript("First response.")
        self.voice.finish()
        live._turn_done_event.set()
        self.output.put_nowait(b"pending")
        JarvisLive.interrupt(live)
        self.assertFalse(live._interrupted)
        self.assertTrue(self.output.empty())
        self.voice.transcript("Second response.")
        self.voice.finish()
        self.assertEqual(len(await self.drain()), 4800)

    def test_breaks(self):
        self.assertEqual(lv.split_phrase("Dr. Lee measured 3.5 volts. Next"), ("Dr. Lee measured 3.5 volts.", "Next"))
        self.assertEqual(lv.split_phrase("I measured 3."), ("", "I measured 3."))
