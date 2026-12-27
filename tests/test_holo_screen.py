"""Holo Screen integration coverage. Synthetic camera, private data and desktop input."""

import math
import os
import time
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtCore import QPointF as P
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from actions.device_hub import device_hub
from core.holo_commands import phrase
from core.holo_input import HoloFrame, pair_change
from core.holo_models import engine, sketch_solid
from core.holo_screen import HoloWindow
from core.text_assistant import direct_phrase
from core.viewport import GestureCamera, HandInput


class HoloTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        settings = Mock()
        settings.value.side_effect = lambda key, default: default
        for p in (
            patch("core.holo_screen.QSettings", return_value=settings),
            patch.object(GestureCamera, "start"),
            patch("core.desktop_screen.desktop_unlocked", return_value=True),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.w = HoloWindow()
        self.w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        self.w.resize(1440, 900)
        self.w.show()
        self.w.timer.stop()
        self.addCleanup(self.w.close)
        self.w.grab()
        self.t = time.monotonic()

    def sample(self, point=(0.5, 0.5), pinches=(), pose="", delay=0.05):
        self.t += delay
        self.w.live = True
        h = HandInput(pointer=point, pinches=pinches, captured_at=self.t, ink_tip=point if pinches else None)
        self.w.motion(HoloFrame(h, pose, (0.4, 0.55)))

    def test_voice_and_legacy(self):
        for text in ("Jarvis, activate Holo Screen.", "open holo screen", "افتح شاشة الهولو"):
            self.assertEqual(direct_phrase(text), "/holoscreen open")
        self.assertEqual(direct_phrase("open holo desk"), "/holo")
        self.assertEqual(direct_phrase("open holo screen on display two"), "/holoscreen display 2")
        self.assertIsNone(phrase("Explain this"))
        self.assertEqual(phrase("Explain this", True), "explain")
        player = Mock()
        device_hub({"action": "holo_screen", "target": "explode"}, player)
        player.control_holo_screen.assert_called_once_with("explode")

    def test_mechanics_and_model_controls(self):
        for t in range(15):
            parts = {p.id: p for p in engine(t).parts}
            self.assertAlmostEqual(
                math.dist(parts["crank"].position, parts["pin"].position), parts["rod"].height
            )
        w = self.w
        w.command("simulate")
        old = w.phase
        w.tick()
        self.assertGreater(w.phase, old)
        w.command("explode")
        w.last_tick -= 0.05
        w.tick()
        self.assertGreater(w.model.exploded, 0)
        w.command("xray")
        self.assertEqual(w.model.display_mode, "ghosted")
        w.command("part:rod")
        self.assertIn("Connecting rod", w.command("explain"))
        w.command("reset")
        self.assertEqual(w.explode_to, 0)

    def test_hand_orbit_two_hands_and_loss(self):
        w = self.w
        start = w.canvas.lon
        self.sample()
        self.sample(pinches=((0.5, 0.5),))
        self.sample(pinches=((0.57, 0.5),))
        self.assertNotEqual(start, w.canvas.lon)
        self.sample(None)
        self.assertIsNone(w.drag)
        self.sample(pinches=((0.57, 0.5),))
        self.assertIsNone(w.drag)
        pair = ((0.25, 0.5), (0.75, 0.5))
        self.assertAlmostEqual(pair_change(pair, pair[::-1])[1], 0)
        self.sample(None, pair)
        zoom = w.canvas.zoom
        self.sample(None, ((0.92, 0.6), (0.2, 0.48)))
        self.assertGreater(w.canvas.zoom, zoom)
        self.sample(None)
        self.assertIsNone(w.pair)

    def test_palm_pause_swipe_stale_and_lock(self):
        self.sample(pose="palm")
        self.sample(pose="palm", delay=0.68)
        self.assertEqual(self.w.popup, "menu")
        self.w.command("cancel")
        self.sample(pose="fist")
        self.sample(pose="fist", delay=0.42)
        self.assertTrue(self.w.paused)
        self.sample(pose="palm")
        self.sample(pose="palm", delay=0.7)
        self.assertFalse(self.w.paused)
        self.sample(pose="left")
        self.assertEqual(self.w.mode, "Education")
        self.sample()
        self.sample(pinches=((0.3, 0.5),))
        with patch("core.desktop_screen.desktop_unlocked", return_value=False):
            self.sample()
        self.assertIsNone(self.w.drag)
        self.t -= 6
        self.sample()
        self.assertIsNone(self.w.pos)

    def test_air_click_and_panel_throw(self):
        w = self.w

        def pinch(x, y):
            self.sample((0.1 + 0.8 * x / 1440, 0.1 + 0.8 * y / 900))
            self.sample(pinches=((0.32, 0.52),))
            self.sample()

        button = next(rect for rect, key in w.targets if key == "explode")
        pinch(button.center().x(), button.center().y())
        self.assertGreater(w.explode_to, 0)
        w.begin(P(110, 198))
        w.pointer_move(P(502, 220))
        w.release()
        self.assertIn("Library", w.hidden)
        w.command("restore")
        self.assertFalse(w.hidden)
        w.begin(P(110, 198))
        w.pointer_move(P(148, 203))
        w.release()
        w.settings.setValue.assert_called_once()

    def test_sketch_to_workshop_and_undo(self):
        w = self.w
        w.command("whiteboard")
        w.grab()
        with self.assertRaises(ValueError):
            sketch_solid(w.board.ink.images[0])
        w.begin(P(431, 330))
        for x, y in ((788, 330), (788, 540), (431, 540), (431, 330)):
            w.pointer_move(P(x, y))
        w.release()
        w.command("extrude")
        self.assertEqual(w.mode, "Workshop")
        self.assertTrue(w.scene.mesh[1])
        self.assertFalse(w.grab().isNull())
        w.command("pcb")
        w.command("connect")
        old = len(w.scene.links)
        w.select("board")
        w.select("mcu")
        self.assertEqual(len(w.scene.links), old + 1)
        w.command("undo")
        self.assertEqual(len(w.scene.links), old)

    def test_console_earth_satellites_and_mode_render(self):
        w = self.w
        w.command("keyboard")
        QTest.keyClicks(w, "London")
        QTest.keyClick(w, Qt.Key.Key_Return)
        self.assertEqual(w.mode, "Earth")
        self.assertIn("London", w.title)
        with patch.object(w, "async_job") as bg:
            for mode in (
                "satellites",
                "mission",
                "memory",
                "computer",
                "education",
                "graph",
                "whiteboard",
                "engineering",
                "keyboard",
            ):
                w.command(mode)
                self.assertFalse(w.grab().isNull())
            self.assertEqual(bg.call_count, 2)
        self.assertEqual(w.command("scan"), "Enable the camera and wait for a live frame.")

    def test_shutdown_before_explicit_desktop_handoff(self):
        w = self.w
        w.camera()
        worker = w.worker
        fired = []
        w.handoff.connect(fired.append)
        with patch.object(GestureCamera, "isRunning", return_value=True):
            w.command("desktop")
            self.assertFalse(fired)
            self.assertTrue(worker.stop_event.is_set())
        worker.finished.emit()
        self.assertEqual(fired, ["air_mouse"])

    def test_companion_skips_private_views_and_releases_ink(self):
        from core.holo_view import Companion

        w = self.w
        companion = Companion(w)
        companion.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        companion.resize(960, 600)
        companion.show()
        with patch.object(w, "async_job"), patch.object(w, "detail", wraps=w.detail) as details:
            w.command("mission")
            w.updates = [("School", "Not for presentation")]
            companion.grab()
            w.command("memory")
            companion.grab()
            details.assert_not_called()
            w.command("earth")
            w.grab()
            companion.grab()
            details.assert_called()
            w.command("whiteboard")
            w.board.ink.start(P(200, 200), "Gold", 6)
            w.command("cpu")
            self.assertIsNone(w.board.ink.current)

    def test_simulation_transform_matches_fresh_geometry(self):
        import numpy as np

        from core.scene import SceneCanvas

        c = self.w.model
        c.animate_engine(2.8)
        expected = SceneCanvas(engine(2.8))
        self.assertEqual(len(c._mesh_batches), len(expected._mesh_batches))
        for actual, reference in zip(c._mesh_batches, expected._mesh_batches):
            self.assertEqual(actual[0], reference[0])
            np.testing.assert_allclose(actual[1], reference[1], atol=1e-6)
            np.testing.assert_allclose(actual[2], reference[2], atol=1e-6)
