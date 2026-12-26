"""Local call rehearsals without a phone, audio devices or personal records."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import telephone, whatsapp_attendant as calls, whatsapp_audio as audio


class WhatsAppVoice(unittest.TestCase):
    def rehearse(self, replies):
        played = []
        def listen(*args, prompt, **kwargs):
            prompt(lambda: True)
            return next(turns)

        turns = iter(replies)
        db = Path(self.enterContext(tempfile.TemporaryDirectory())) / "calls.db"
        self.enterContext(patch.object(telephone, "NOTES_DB", db))
        with (patch.object(calls, "_connected", return_value=True),
              patch.object(calls, "_still_ours", return_value=True),
              patch.object(audio, "listen", side_effect=listen),
              patch.object(audio, "transcribe", side_effect=lambda recording: recording),
              patch.object(audio, "play", side_effect=lambda samples, *_: played.append(samples))):
            calls._take_message(1, 2, None, {key: key for key in calls.PROMPTS}, None)
        return played, telephone.call_notes(whatsapp_only=True)

    def test_callback_time_already_given(self):
        played, notes = self.rehearse(["Hello", "Tell him to call me back when he comes home.", "No thanks"])
        self.assertEqual(played, ["welcome", "message", "extra", "bye"])
        self.assertIn("when he comes home", notes)
        self.assertIn("No thanks", notes)

    def test_follows_up_and_keeps_each_turn(self):
        played, notes = self.rehearse(["Who is this?", "The delivery is here.", "Yes please", "After five"])
        self.assertEqual(played, ["welcome", "who", "callback", "time", "done"])
        self.assertIn("The delivery is here", notes)
        self.assertIn("After five", notes)

    def test_silence(self):
        played, notes = self.rehearse([None, None])
        self.assertEqual(played, ["welcome", "retry", "missed"])
        self.assertIn("No caller speech", notes)

    def test_studio_priority(self):
        with (patch("core.speech_profiles.studio_ready", return_value=True),
              patch("core.speech_profiles.preferences", return_value=("", "jarvis", "Charon", "jarvis")),
              patch.object(audio, "studio_prompts", return_value=list(calls.PROMPTS)),
              patch.object(audio, "live_prompts", side_effect=AssertionError)):
            self.assertEqual(calls._prepare_voice(True, None)[1], "JARVIS studio")
