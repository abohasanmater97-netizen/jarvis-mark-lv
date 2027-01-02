"""Exercise double-clap wake without accessing a microphone or personal settings."""
import asyncio
import unittest
from unittest.mock import Mock, patch

import numpy as np

from core.clap import ClapDetector


def clap(size):
    # A short broadband burst inside each kind of microphone frame.
    pcm = np.zeros(size, dtype=np.int16)
    pcm[30:58] = np.random.default_rng(5).integers(-23000, 23000, 28)
    return pcm


class ClapWake(unittest.TestCase):
    def test_only_two_distinct_claps(self):
        for size in (320, 1024):
            detector = ClapDetector()
            self.assertFalse(detector.feed(clap(size), 0.3))
            self.assertFalse(detector.feed(clap(size), 0.34))
            self.assertTrue(detector.feed(clap(size), 0.65))
            self.assertFalse(detector.feed(clap(size), 0.68))
            self.assertFalse(detector.feed(clap(size), 1.05))
            self.assertFalse(detector.feed(clap(size), 1.90))

    def test_reset_and_continuous_tone(self):
        detector = ClapDetector()
        self.assertFalse(detector.feed(clap(320), 1))
        detector.reset()
        self.assertFalse(detector.feed(clap(320), 1.3))
        tone = (np.sin(np.arange(320) * 0.25) * 12000).astype(np.int16)
        for i in range(25):
            self.assertFalse(detector.feed(tone, 1.32 + i * 0.02))

    def test_sleeping_local_push_to_talk_still_hears_claps(self):
        from main import JarvisLive

        j = JarvisLive.__new__(JarvisLive)
        j.ui = Mock(muted=False)
        j._clap_settings = {"enabled": True}
        j._clap = ClapDetector()
        j._awake = j._phone_active = j._is_speaking = j._ptt_held = False
        j._ptt_enabled = True
        j._local_listen_until = j._local_audio_version = j._tail_until = 0
        j._wake_detector = None
        j._echo = Mock(_hist=[])
        j._local_idle_state = Mock()
        j._handle_laptop_voice = Mock()

        def stream(**kwargs):
            loop = asyncio.get_running_loop()
            for delay in (0.02, 0.34):
                loop.call_later(delay, kwargs["callback"], clap(320).tobytes(), 320, None, None)
            return Mock()

        async def listen():
            task = asyncio.create_task(j._listen_local())
            try:
                for _ in range(100):
                    await asyncio.sleep(0.02)
                    if task.done():
                        await task
                    if j._awake:
                        break
                self.assertTrue(j._awake)
                j._handle_laptop_voice.assert_not_called()
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

        with (patch("main.sd.RawInputStream", side_effect=stream),
              patch("main.get_input_device", return_value=None),
              patch("main.audio_devices.resolve", return_value=None),
              patch("core.whatsapp_attendant.call_active", return_value=False)):
            asyncio.run(listen())

    def test_wake_and_queued_mute_or_call(self):
        from main import JarvisLive

        j = JarvisLive.__new__(JarvisLive)
        j.ui = Mock(muted=True)
        j._clap_settings = {"enabled": True}
        j._awake = j._phone_active = False
        with patch("core.whatsapp_attendant.call_active", return_value=False) as active:
            j._on_double_clap()
            j.ui.muted = False
            active.return_value = True
            j._on_double_clap()
            active.return_value = False
            j._clap_settings["enabled"] = False
            j._on_double_clap()
            self.assertFalse(j._awake)
            j.ui.open_dashboard.assert_not_called()
            j._clap_settings["enabled"] = True
            j._on_double_clap()
            self.assertTrue(j._awake)
            j.ui.open_dashboard.assert_called_once()
            j.ui.set_state.assert_called_once_with("LISTENING")

    def test_restore_clap_while_asleep_without_waking(self):
        from main import JarvisLive

        j = JarvisLive.__new__(JarvisLive)
        j.ui = Mock()
        j._loop = Mock()
        j._awake = j._local_mode = False
        j._screen_watch = Mock()
        j._screen_watch.active.return_value = False
        j._text_assistant = Mock()
        j._on_text_command("/clap enable")
        j._text_assistant.command.assert_called_once_with("/clap enable")
        j._on_text_command("/clap workspace lab")
        j._text_assistant.command.assert_called_once()
        self.assertFalse(j._awake)
