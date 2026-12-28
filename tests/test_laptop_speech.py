"""Synthetic audio only. No microphone access, model downloads or real settings."""
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from core import cinematic_voice, speech_input, speech_profiles as profiles
from core.local_voice import FRAME_BYTES, Utterance
from core.stt import WhisperSTT
from core.text_assistant import direct_phrase


class LaptopSpeech(unittest.TestCase):
    def test_only_recent_mic_audio_can_be_retried_once(self):
        turn = speech_input.TurnAudio()
        with patch("core.speech_input.time.monotonic", return_value=10) as clock:
            turn.append(b"old")
            clock.return_value = 12
            turn.append(b"new")
            self.assertEqual(turn.take(), b"new")
            self.assertEqual(turn.take(), b"")
            for _ in range(200):
                turn.append(b"x")
            self.assertEqual(len(turn.take()), 156)
            turn.append(b"stale")
            clock.return_value = 18
            self.assertEqual(turn.take(), b"")

    def test_pause_in_a_long_question(self):
        turn = Utterance()
        turn.vad = Mock()
        def feed(speaking, count):
            turn.vad.is_speech.return_value = speaking
            return [turn.accept(bytes(FRAME_BYTES)) for _ in range(count)]
        self.assertTrue(all(s is None for s in feed(True, 95) + feed(False, 50) + feed(True, 30)))
        samples = feed(False, 61)[-1]
        self.assertEqual(len(samples), (95 + 50 + 30 + 10) * 320)
        self.assertFalse(turn.frames)
        self.assertTrue(all(s is None for s in feed(True, 4) + feed(False, 60)))

    def test_transcript_and_command(self):
        for utterance, command in [
            ("Hey, Jarvis. Next track!", "/media next"),
            ("Jarvis, use the George voice", "/voice george"),
            ("Use your Jarvis voice.", "/voice jarvis"),
            ("Sound like Jarvis from Iron Man", "/voice jarvis"),
            ("Use the classic voice", "/voice classic"),
            ("Listen in Arabic.", "/hearing arabic"),
            ("Use accurate listening.", "/hearing accurate"),
            ("إفتح جوجل درايف بحساب المدرسة", "/site جوجل درايف بحساب المدرسة"),
            ("افتح جوجل درايف بحسب المدرسة", "/site جوجل درايف بحساب المدرسة"),
            ("Add KiCad to my speech dictionary.", "/hearing add KiCad"),
            ("Preview your voice.", "/say " + profiles.PREVIEW),
        ]:
            with self.subTest(utterance=utterance):
                self.assertEqual(direct_phrase(speech_input.clean_transcript(utterance)), command)
        self.assertEqual(speech_input.clean_transcript("Hey Jarvis, tell Sam: Hi Jarvis!"), "tell Sam: Hi Jarvis!")
        self.assertFalse(speech_input.clean_transcript("Jarvis, /send").startswith("/"))

    def test_custom_words_and_language(self):
        config = {}
        with patch.object(speech_input, "load_api_keys", return_value=config), \
             patch.object(speech_input, "_patch_config", side_effect=config.update):
            for change in ("english", "accurate", "add KiCad", "add KiCad", "add /send"):
                speech_input.configure(change)
            self.assertEqual(config["speech_words"], ["KiCad"])
            self.assertEqual(speech_input.options(config)[:2], ("small", "en"))
            self.assertIn("KiCad", speech_input.options(config)[2])
            speech_input.configure("remove kicad")
            self.assertEqual(config["speech_words"], [])
            speech_input.configure("auto")
            self.assertEqual(speech_input.options(config)[1], "auto")

    def test_uncertain_turn_rejected_as_a_whole(self):
        tool = WhisperSTT.__new__(WhisperSTT)
        tool._language = None
        tool._model = Mock()
        tool._model.transcribe.return_value = ([
            SimpleNamespace(text="send", avg_logprob=-0.1, no_speech_prob=0.01),
            SimpleNamespace(text="something", avg_logprob=-1.7, no_speech_prob=0.02)], None)
        self.assertEqual(tool.transcribe(np.zeros(500), hints="Jarvis"), "")
        tool._model.transcribe.assert_not_called()
        self.assertEqual(tool.transcribe(np.ones(500) / 100, hints="Jarvis"), "")
        self.assertEqual(tool._model.transcribe.call_args.kwargs["hotwords"], "Jarvis")

    def test_one_model_per_mode_and_no_second_vad(self):
        from main import JarvisLive
        laptop = JarvisLive.__new__(JarvisLive)
        laptop._local_stt_lock = threading.Lock()
        laptop._local_stt = None
        config = {}
        with patch("memory.config_manager.load_api_keys", return_value=config), patch("core.stt.WhisperSTT") as model:
            model.return_value.transcribe.return_value = "Hey Jarvis, next track."
            self.assertEqual(laptop._transcribe_local(None, segmented=True), "next track.")
            self.assertFalse(model.return_value.transcribe.call_args.kwargs["vad_filter"])
            config["speech_words"] = ["KiCad"]
            laptop._transcribe_local(None)
            self.assertEqual(model.call_count, 1)
            self.assertIn("KiCad", model.return_value.transcribe.call_args.kwargs["hints"])
            config["speech_language"] = "ar"
            laptop._transcribe_local(None)
            model.assert_called_with("base", "ar")

    def test_speech_output_and_interruption(self):
        reply = profiles.spoken_reply("**CPU** details [here](https://example.org).\n" + chr(96)*3 + "code" + chr(96)*3)
        self.assertEqual(reply, "C P U details here. The code is on your dashboard.")
        with patch.object(profiles, "preferences", return_value=("druze", "jarvis", "Charon", "george")), \
             patch.object(profiles, "offline_chunks", return_value=iter([(np.ones(32), 24000)])) as chunks:
            self.assertIn("Answer English in English", profiles.instruction())
            stop = threading.Event()
            stop.set()
            self.assertTrue(profiles.speak_piper("صباح الخير", stop))
            chunks.assert_called_once_with("صباح الخير", "kareem", stop)

    def test_studio_voice_has_headroom_and_no_dc_on_silence(self):
        rate = 22050
        samples = (32767 * np.sin(np.arange(rate // 4) * (2 * np.pi * 170 / rate))).astype("<i2")
        result = cinematic_voice.finish(samples, rate)
        self.assertEqual(result.dtype, np.dtype("<i2"))
        self.assertGreater(result.size, samples.size)
        self.assertLess(result.size, samples.size + rate // 5)
        self.assertTrue(10000 < np.abs(result.astype(float)).max() <= 30000)
        self.assertFalse(cinematic_voice.finish(np.zeros_like(samples), rate).any())

    def test_studio_selection_and_fallback(self):
        with patch.object(profiles, "studio_ready", return_value=True), \
             patch.object(profiles, "_piper_voice") as voice:
            voice.return_value.synthesize.return_value = [
                SimpleNamespace(audio_int16_array=np.ones(2000, dtype="<i2"), sample_rate=22050)]
            blocks = list(profiles.offline_chunks("Ready.", "jarvis"))
            voice.assert_called_once_with("jarvis")
            self.assertEqual(voice.return_value.synthesize.call_args.kwargs["syn_config"].speaker_id, 0)
            self.assertEqual(blocks[0][1], 22050)
        with patch.object(profiles, "studio_ready", return_value=False), \
             patch.object(profiles, "_piper_voice") as voice:
            list(profiles.offline_chunks("Ready.", "jarvis"))
            voice.assert_called_once_with("alan")


class Replay(unittest.IsolatedAsyncioTestCase):
    async def test_replay_never_runs_the_previous_command(self):
        import asyncio
        from main import JarvisLive

        laptop = JarvisLive.__new__(JarvisLive)
        laptop.ui = Mock(muted=False)
        laptop._screen_watch = Mock()
        laptop._screen_watch.active.return_value = False
        laptop._local_mode = True
        laptop._local_speech_stop = threading.Event()
        laptop._text_lock = asyncio.Lock()
        laptop._last_spoken_reply = "Your reminder is set."
        laptop._speak_local = Mock()
        laptop._text_assistant = Mock()
        laptop.set_speaking = laptop._local_idle_state = Mock()
        await laptop._submit_text("Say that again", voice=True)
        laptop._speak_local.assert_called_once_with("Your reminder is set.")
        await laptop._submit_text("Say that again", remote=True)
        self.assertEqual(laptop._speak_local.call_count, 1)
        laptop._text_assistant.reply.assert_not_called()
