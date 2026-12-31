"""Use synthetic pixels only. Do not capture the desktop or download anything."""
import unittest
from unittest.mock import Mock, patch

import numpy as np

from core import screen_categories as categories
from core.local_vision import LocalVision


class ScreenCategoryTests(unittest.TestCase):
    def test_corrupt_model_stays_offline(self):
        with self.assertRaises(ValueError):
            categories.checked("tokenizer.json", b"invalid")
        report = Mock()
        observer = LocalVision("clip-local", lambda: True, report)
        with (patch("requests.Session") as client, patch("core.local_vision.desktop_unlocked", return_value=True),
              patch.object(categories, "ScreenClassifier", side_effect=RuntimeError)):
            observer.busy.acquire()
            observer._analyse("one", np.zeros((10, 10, 3), dtype=np.uint8))
        self.assertIn("OCR", report.call_args.args[0])
        self.assertFalse(observer.busy.locked())
        client.assert_not_called()

    def test_no_repeat_or_late_private_frame(self):
        active = Mock(return_value=True)
        report = Mock()
        observer = LocalVision("clip-local", active, report)
        observer.classifier = Mock()
        observer.classifier.classify.return_value = "a street map"
        with patch("requests.Session") as client, patch("core.local_vision.desktop_unlocked", return_value=True):
            for name in ("one", "one", "two"):
                observer.busy.acquire()
                observer._analyse(name, None)
            active.side_effect = [True, True, False]
            observer.busy.acquire()
            observer._analyse("three", None)
            self.assertEqual(report.call_count, 2)
            self.assertFalse(observer.busy.locked())
            client.assert_not_called()

    @unittest.skipUnless(categories.installed(), "requires provisioned offline CLIP files")
    def test_cpu_inference_on_generated_grid(self):
        import cv2

        with patch("requests.Session") as client:
            model = categories.ScreenClassifier()
            sheet = np.full((630, 1000, 3), 254, np.uint8)
            for j in range(10):
                for i in range(25):
                    x, y = j * 100, i * 25
                    cv2.rectangle(sheet, (x, y), (x + 100, y + 25), (200, 200, 200), 1)
                    cv2.putText(sheet, str((j+i)*475), (x+8, y+18), 0, .46, (36, 42, 40), 1, cv2.LINE_AA)
            self.assertIn("spreadsheet", model.classify(sheet))
            self.assertEqual(model.classify(np.full_like(sheet, 79)), "")
            self.assertEqual(model.classify(np.random.default_rng(72).integers(0, 255, sheet.shape, dtype="uint8")), "")
            client.assert_not_called()
