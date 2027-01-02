"""Gesture camera delivery without a physical camera or native mouse events."""

import os
import sys
import threading
import unittest
from unittest.mock import MagicMock, Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtWidgets import QApplication

from core.holo_input import HoloFrame, HoloTracker
from core.viewport import GestureCamera, HandInput, _open_camera
from tests.test_air_clicks import hand


class CameraTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    @patch("core.viewport.sys.platform", "win32")
    def test_fast_open_and_driver_fallback(self):
        stop = threading.Event()
        cv = Mock(CAP_DSHOW=700, error=RuntimeError)
        for result in [True, False, RuntimeError("camera unavailable")]:
            fast, standard = Mock(), Mock()
            fast.grab.side_effect = [result]
            cv.VideoCapture.side_effect = [fast, standard]
            camera = _open_camera(cv, 0, stop)
            self.assertIs(camera, fast if result is True else standard)
            self.assertEqual(fast.release.call_count, int(result is not True))
            cv.VideoCapture.assert_any_call(0, 700)
            cv.reset_mock()
        cv.VideoCapture.side_effect = [standard]
        self.assertIs(_open_camera(cv, 1, stop), standard)
        cv.VideoCapture.assert_called_once_with(1)

    def test_air_input_clock_starts_before_inference(self):
        import numpy as np

        worker = GestureCamera(0)
        worker.air_threshold = .4
        camera = Mock()
        camera.read.return_value = True, np.zeros((540, 960, 3), dtype=np.uint8)
        cv, mp = Mock(), MagicMock()
        cv.resize.return_value = np.zeros((216, 384, 3), dtype=np.uint8)
        cv.resize.return_value[0, -1] = (1, 2, 3)
        engine = mp.tasks.vision.HandLandmarker.create_from_options.return_value
        detector = engine.__enter__.return_value
        clock = Mock(return_value=5.)

        def detect(image, timestamp):
            self.assertEqual(timestamp, 5000)
            clock.return_value = 5.5
            return Mock(hand_landmarks=[hand(.8)])

        detector.detect_for_video.side_effect = detect
        with (
            patch.dict(sys.modules, cv2=cv, mediapipe=mp),
            patch("core.viewport._open_camera", return_value=camera),
            patch("core.viewport.time.monotonic", clock),
            patch.object(worker, "_post", side_effect=lambda *_: worker.stop_event.set()) as post,
        ):
            worker.run()
        self.assertEqual(post.call_args.args[0].captured_at, 5.)
        self.assertEqual(cv.resize.call_args.args[1], (384, 216))
        pixels = mp.Image.call_args.kwargs["data"]
        self.assertEqual(pixels[0, 0].tolist(), [3, 2, 1])
        self.assertTrue(pixels.flags.c_contiguous)
        camera.release.assert_called_once()

    def test_holo_delivers_latest_and_preserves_loss(self):
        worker = GestureCamera(0)
        worker.holo_screen = True
        results = []
        worker.movement.connect(results.append)
        for i in range(20):
            worker._post(HoloFrame(HandInput(pointer=(.4, .6), captured_at=i)), None)
        self.app.processEvents()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].hand.captured_at, 19)
        self.assertFalse(results[0].hand.interrupted)
        worker._post(HoloFrame(HandInput()), None)
        worker._post(HoloFrame(HandInput(pointer=(.4, .6))), None)
        worker._post(HoloFrame(HandInput(pointer=(.4, .6))), None)
        self.app.processEvents()
        self.assertEqual(len(results), 2)
        self.assertTrue(results[-1].hand.interrupted)
        worker._post(HoloFrame(HandInput()), None)
        worker.stop_event.set()
        self.app.processEvents()
        self.assertEqual(len(results), 2)

    def test_tracker_accepts_slow_samples_and_rearms_after_stall(self):
        tracker = HoloTracker()

        def sample(t, gap):
            return tracker.sample([hand(gap)], .40, 4 / 3, None, False, t).hand

        sample(1, .9)
        self.assertTrue(sample(1.30, .2).pinches)
        self.assertTrue(sample(1.60, .2).pinches)
        self.assertFalse(sample(2.2, .2).pinches)
        sample(2.3, .9)
        self.assertTrue(sample(2.4, .2).pinches)
