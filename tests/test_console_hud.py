"""Synthetic dashboard events and voice signals only."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from core import cinematic_voice
from core.console_hud import Channels, Timeline
from core.live_voice import split_phrase


class ConsoleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_tabs_and_late_notes(self):
        log = Timeline()
        channels = Channels(log)
        self.addCleanup(channels.close)
        channels.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        channels.resize(315, 340)
        channels.show()
        log.append_log("You: <b>literal text</b>")
        self.assertIn("<b>literal text</b>", log.toPlainText())
        sample = "30 Dec 2026 at 12:00 · Example\nMessage · Test only"
        with patch("actions.phone.phone", return_value=sample) as reader:
            channels.tabs[1].click()
            for _ in range(50):
                if channels.report:
                    break
                QTest.qWait(10)
            reader.assert_called_once_with({"action": "notes"})
        self.assertIn("Test only", channels.notes.toPlainText())
        log.append_log("SYS: New activity")
        self.assertEqual(channels.unseen, 1)
        expanded = []
        channels.expand.connect(expanded.append)
        channels.open_button.click()
        self.assertEqual(expanded, [sample])
        old = channels.serial
        channels.tabs[0].click()
        channels.display(old, "Stale")
        self.assertIs(channels.pages.currentWidget(), log)
        self.assertEqual(channels.unseen, 0)
        self.assertIn("New activity", log.toPlainText())
        self.assertFalse(channels.grab().isNull())

    def test_attachment_and_detach(self):
        from ui import FileDropZone
        zone = FileDropZone()
        self.addCleanup(zone.close)
        zone.resize(315, 84)
        selected = []
        zone.file_selected.connect(selected.append)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "diagram.txt"
            zone._set_file(str(path))
            self.assertFalse(selected)
            path.write_text("test")
            zone._set_file(str(path))
            self.assertEqual(selected, [str(path)])
            self.assertIn("4 B", zone.metadata[1])
            self.assertFalse(zone.grab().isNull())
            QTest.keyClick(zone, Qt.Key.Key_Delete)
            self.assertIsNone(zone.current_file())
            self.assertEqual(zone.metadata, ("", ""))


class VoiceTiming(unittest.TestCase):
    def test_keeps_internal_pauses_and_shortens_model_padding(self):
        rate = 22050
        gap = np.zeros(rate // 4)
        tone = .35 * np.sin(np.arange(rate // 5) * (2 * np.pi * 190 / rate))
        pcm = np.concatenate((gap, tone, gap, tone, gap))
        trimmed = cinematic_voice.trim_padding(pcm, rate)
        voiced = np.flatnonzero(abs(trimmed) > .1)
        self.assertLess(voiced[0], rate * .06)
        self.assertLess(len(trimmed) - voiced[-1], rate * .12)
        self.assertGreater(np.max(np.diff(voiced)), rate * .24)
        self.assertTrue(np.isfinite(cinematic_voice.finish(np.zeros(100), rate)).all())

    def test_can_start_at_a_breath(self):
        self.assertEqual(split_phrase("The battery is ready, but"), ("The battery is ready,", "but"))
        self.assertFalse(split_phrase("The estimated total is 1,")[0])
