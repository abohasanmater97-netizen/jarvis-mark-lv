"""Holo Screen integration coverage. Synthetic camera, private data and desktop input."""

import math
import os
import time
import unittest
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtCore import QPointF as P
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QImage
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from actions.device_hub import device_hub
from core.holo_commands import phrase
from core.holo_input import HoloFrame, HoloTracker, Stabilizer, pair_change
from core.holo_models import engine, sketch_solid
from core.holo_research import Card, _video_assets, appearances
from core.holo_screen import HoloWindow
from core.holo_video import VideoTile
from core.text_assistant import direct_phrase
from core.viewport import GestureCamera, HandInput
from core.visual_brief import Asset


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

    def test_holo_inspection_preserves_model_and_wiring(self):
        from core.model_controls import apply_holo
        from core.scene_data import SceneState

        scene, _ = SceneState().apply({"preset": "pcb"})
        self.w.load(scene, "chat", "Workshop")
        self.w.tool = "connect"
        self.w.cable = "led"
        apply_holo(self.w, "connections", "mcu")
        self.assertEqual("mcu", self.w.model.trace_id)
        self.assertIs(self.w.scene, scene)
        self.assertEqual("led", self.w.cable)
        apply_holo(self.w, "whole")
        self.assertIsNone(self.w.model.shown_parts())
        apply_holo(self.w, "wireframe")
        self.assertEqual("wireframe", self.w.model.display_mode)
        self.w.mode = "Research"
        self.assertIn("Open a model", apply_holo(self.w, "reset"))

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

    def test_video_voice_and_metadata(self):
        self.assertEqual(
            direct_phrase("Jarvis, open Holo Screen and show me videos about Saturn."),
            "/holoscreen videos saturn",
        )
        self.assertEqual(phrase("Play a video of Apollo 11", True), "play-video apollo 11")
        self.assertEqual(phrase("show photos and videos of Dubai", True), "videos dubai")
        self.assertEqual(phrase("pause the video", True), "video:pause")
        self.assertEqual(phrase("play video two", True), "video1:play")
        self.assertEqual(phrase("show me videos of him", True), "video:show")
        self.assertEqual(phrase("كبر الفيديو", True), "video:bigger")
        self.assertEqual(phrase("افتح شاشة الهولو وحط فيديو عن الفضاء"), "videos الفضاء")
        self.assertIsNone(phrase("pause the video"))
        variants = [
            {
                "type": "video/webm",
                "src": f"https://upload.wikimedia.org/test-{h}.webm",
                "width": 640,
                "height": h,
            }
            for h in (240, 480, 720)
        ]
        variants.insert(0, dict(variants[1], src="https://example.org/clip.webm"))
        info = {"extmetadata": {"LicenseShortName": {"value": "CC0"}}, "derivatives": variants}
        page = {"title": "File:Demo.webm", "videoinfo": [info]}
        self.assertTrue(_video_assets([page])[0][0].video.endswith("test-480.webm"))
        info["derivatives"] = variants[:1]
        self.assertFalse(_video_assets([page]))

    def video_board(self):
        w = self.w
        w.command("research")
        b = w.research
        b.topic = "Test"
        b.receive(
            w,
            "videos",
            tuple(
                Asset(
                    "Film",
                    "Example",
                    "https://commons.wikimedia.org/",
                    video=f"https://upload.wikimedia.org/{i}.webm",
                )
                for i in (1, 2)
            ),
        )
        w.grab()
        return b

    def test_video_tap_hold_and_two_pinch_resize(self):
        b = self.video_board()
        w = self.w
        v = b.videos["video0"]
        r = b.rects["video0"]
        area = w.camera_rect(4 / 3)

        def tip(p):
            return (p.x() - area.left()) / area.width(), (p.y() - area.top()) / area.height()

        point = tip(r.center())
        with patch.object(v, "play") as play:
            self.sample(point)
            self.sample(point, (point,))
            self.sample(point)
            play.assert_called_once()
        v.playing = True
        self.sample(point, (point,))
        self.sample(point)
        self.assertFalse(v.playing)
        before = r.x()
        with patch.object(v, "play") as play:
            self.sample(point, (point,))
            self.sample(point, ((point[0] + 0.12, point[1]),))
            self.sample(point)
            self.assertGreater(r.x(), before + 100)
            w.grab()
            self.sample(tip(r.center()))
            self.sample(None, ((0.3, 0.3), (0.5, 0.3)))
            self.sample(None, ((0.2, 0.3), (0.6, 0.3)))
            self.assertGreater(r.width(), 450)
            self.assertEqual(b.rects["video1"].width(), 410)
            self.sample(None)
            play.assert_not_called()
        w.grab()
        resize = next(rect.center() for rect, key in w.targets if key == "video0:size")
        w.begin(resize)
        w.pointer_move(resize + P(110, 0))
        w.release()
        self.assertGreater(r.width(), 600)
        w.command("video:bigger")
        w.command("video:bigger")
        self.assertLessEqual(r.bottom(), 798)
        self.assertLessEqual(r.right(), 1434)
        self.assertFalse(w.grab().isNull())

    def test_video_lifecycle_and_late_results(self):
        w = self.w
        b = self.video_board()
        v = b.videos["video1"]
        v.playing = True
        with patch("core.desktop_screen.desktop_unlocked", return_value=False):
            w.tick()
        self.assertFalse(v.playing)
        v.playing = True
        w.command("video:hide")
        self.assertFalse(v.playing)
        self.assertNotIn("video1", b.order)
        w.command("video:show")
        self.assertIn("video1", b.order)
        v.playing = True
        w.command("earth")
        self.assertFalse(v.playing)
        with patch("core.holo_screen.threading.Thread"), patch.object(VideoTile, "play") as play:
            w.command("play-video Moon")
            self.assertTrue(v.disposed)
            self.assertFalse(b.videos)
            w.command("video:pause-all")
            b.receive(w, "videos", (v.asset,))
            play.assert_not_called()
            w.command("play-video Test")
            w.command("engineering")
            b.receive(w, "videos", (v.asset,))
            play.assert_not_called()
            w.command("research Neptune")
            b.receive(w, "profile", ())
            b.receive(w, "videos", (Asset("Unsafe", "", "", video="file:///invalid"),))
            self.assertFalse(b.videos)
            self.assertIn("No playable", w.command("video:play"))

    def test_research_routes_and_private_topics(self):
        self.assertEqual(
            direct_phrase("Jarvis, open Holo Screen and put cristeano ronaldo things inside it."),
            "/holoscreen research cristeano ronaldo",
        )
        self.assertEqual(phrase("show me photos of Saturn", True), "research saturn")
        self.assertEqual(phrase("افتح شاشة الهولو وحط صور عن الفضاء"), "research الفضاء")
        self.assertEqual(phrase("when did he last play?", True), "last-match")
        self.assertEqual(phrase("Open Holo Screen and show me the CPU"), "cpu")
        self.assertIsNone(phrase("Open Gmail", True))
        self.assertIsNone(phrase("tell me about Saturn"))
        with patch.object(self.w, "async_job") as job:
            for topic in ("my private photos", "https://example.org", "my password", "test@example.org"):
                self.w.command("research " + topic)
            job.assert_not_called()
            self.w.command("research")
            self.w.command("new-topic")
            QTest.keyClicks(self.w, "Sahara")
            self.w.command("run")
            self.assertEqual(self.w.research.topic.casefold(), "sahara")
            job.assert_called_once()

    def test_research_cards_hand_drag_zoom_and_swipe(self):
        from PyQt6.QtCore import QBuffer, QIODevice

        w = self.w
        board = w.research
        w.command("research")
        board.topic = "Saturn"
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image = QImage(44, 60, QImage.Format.Format_RGB888)
        image.fill(QColor("blue"))
        image.save(buffer, "PNG")
        photo = Card(
            "Planet", "Orbit", "https://commons.wikimedia.org/wiki/Test", "Example", bytes(buffer.data())
        )
        board.receive(w, "photos", (photo, photo, photo, Card("Bad", "", "", "", b"malformed")))
        self.assertEqual(len(board.images), 3)
        board.receive(w, "news", (photo,))
        w.grab()
        pos = board.rects["photo0"].center()
        rect = w.camera_rect(4 / 3)
        tip = ((pos.x() - rect.x()) / rect.width(), (pos.y() - rect.y()) / rect.height())
        self.sample(tip)
        self.sample(tip, ((0.25, 0.52),))
        self.sample(tip, ((0.35, 0.52),))
        self.sample(tip)
        self.assertFalse(w.popup)
        self.assertGreater(board.rects["photo0"].center().x(), pos.x() + 100)
        w.command("restore")
        w.grab()
        self.sample(tip)
        self.sample(tip, ((0.25, 0.52),))
        self.sample(tip)
        self.assertEqual(w.popup, "reader")
        self.sample(None, ((0.3, 0.5), (0.7, 0.5)))
        self.sample(None, ((0.23, 0.5), (0.77, 0.5)))
        self.assertGreater(board.zoom, 1)
        self.assertFalse(w.grab().isNull())
        self.sample(pose="left")
        self.assertEqual(board.index, 1)
        self.assertEqual(w.mode, "Research")
        with patch("core.holo_board.QDesktopServices.openUrl", return_value=True) as opened:
            w.command("reader-source")
            opened.assert_called_once()
        w.command("cancel")
        w.grab()
        news = board.rects["news"].center()
        w.begin(news)
        w.release()
        self.assertEqual(board.focus, "news")
        self.assertFalse(w.grab().isNull())

    def test_switch_topic_ignores_old_results_and_handles_outage(self):
        w = self.w
        with patch("core.holo_screen.threading.Thread"):
            w.command("research Astronomy")
            key = "Research/profile"
            rev = w.revisions[key]
            w.command("research Volcanoes")
            w.loaded(key, rev, (Card("Stars", "Details", "https://example.org", "Example"),))
            self.assertIn(key, w.busy)
            self.assertEqual(w.research.topic, "Volcanoes")
            w.loaded(key, w.revisions[key], "Timeout")
            for task in tuple(w.busy):
                w.loaded(task, w.revisions[task], "Timeout")
            self.assertFalse(w.research.pending)
            self.assertFalse(w.grab().isNull())
            self.assertIn("No verified", w.command("last-match"))
            w.command("engine")
            self.assertEqual(w.mode, "Engineering")

    def test_last_match_requires_real_appearance_and_score(self):
        events = {}
        stats = []
        for i, role in enumerate(["Started", "Subbed In", "Unused", "Started", "Started"], start=1):
            events[str(i)] = {
                "gameDate": f"2026-01-0{i}T12:00:00Z",
                "gameResult": "W" if i != 4 else "",
                "team": {"id": 2, "abbreviation": "B"},
                "opponent": {"id": 1, "displayName": "Alpha"},
                "homeTeamId": "1",
                "homeTeamScore": "1",
                "awayTeamScore": "2",
                "links": [{"href": "https://www.espn.com/football/match"}],
            }
            stats.append({"eventId": str(i), "stats": [role, "1"]})
        cards = appearances(
            {"events": events, "statistics": [{"names": ["appearances", "totalGoals"], "events": stats}]},
            datetime(2026, 1, 5, tzinfo=UTC),
        )
        self.assertEqual(len(cards), 2)
        self.assertEqual(cards[0].title, "Alpha  1 – 2  B")
        self.assertIn("02 Jan 2026", cards[0].body)
        self.w.command("research")
        self.w.research.receive(self.w, "matches", cards)
        self.assertIn("02 Jan 2026", self.w.command("last-match"))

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

    def test_open_palm_leaves_menu_closed_and_manual_menu_works(self):
        self.sample(pose="palm")
        self.sample(pose="palm", delay=0.68)
        self.sample(pose="palm", delay=2)
        self.assertFalse(self.w.popup)
        QTest.keyClick(self.w, Qt.Key.Key_M)
        self.assertEqual(self.w.popup, "menu")
        self.w.command("cancel")
        menu = next(rect for rect, key in self.w.targets if key == "menu")
        QTest.mouseClick(self.w, Qt.MouseButton.LeftButton, pos=menu.center().toPoint())
        self.assertEqual(self.w.popup, "menu")

    def test_palm_pause_swipe_stale_and_lock(self):
        self.sample(pose="fist")
        self.sample(pose="fist", delay=0.42)
        self.assertTrue(self.w.paused)
        self.sample(pose="palm")
        self.sample(pose="palm", delay=0.7)
        self.assertFalse(self.w.paused)
        self.sample(pose="palm", delay=0.7)
        self.sample(pose="palm", delay=0.7)
        self.assertFalse(self.w.popup)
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
            area = w.camera_rect(4 / 3)
            self.sample(((x - area.x()) / area.width(), (y - area.y()) / area.height()))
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

    def test_live_background_geometry_and_privacy(self):
        w = self.w
        self.assertTrue(w.mirror)
        w.live = True
        for width, height, aspect in ((1440, 900, 4 / 3), (1600, 900, 16 / 9), (1080, 810, 16 / 9)):
            w.resize(width, height)
            image = QImage(round(360 * aspect), 360, QImage.Format.Format_RGB888)
            image.fill(QColor("red"))
            area = w.camera_rect(aspect)
            self.assertAlmostEqual(area.width() / area.height(), aspect)
            self.assertGreaterEqual(area.width() * w.factor(), width - 1e-6)
            self.assertGreaterEqual(area.height() * w.factor(), height - 1e-6)
            tip = (0.31, 0.42)
            hand = HandInput(pointer=tip, camera_aspect=aspect, captured_at=time.monotonic())
            w.motion(HoloFrame(hand, landmarks=((tip,) * 21,), preview=image))
            expected = area.topLeft() + P(area.width() * tip[0], area.height() * tip[1])
            self.assertLess((w.pos - expected).manhattanLength(), 0.01)
            self.assertFalse(w.grab().isNull())
            self.assertEqual(image.pixelColor(0, 0), QColor("red"))
            w.command("whiteboard")
            w.motion(HoloFrame(hand, preview=image))
            self.assertIs(w.board.frame, image)
            self.assertEqual(w.board.camera_rect(aspect).topLeft(), w.board_point(area.topLeft()))
            self.assertFalse(w.grab().isNull())
        for command in ("show camera", "show camera background", "show my hands"):
            w.command(phrase(command, active=True))
            self.assertTrue(w.mirror)
        w.command(phrase("hide camera", active=True))
        self.assertFalse(w.mirror)
        self.assertIsNone(w.board.frame)
        self.assertTrue(w.live)
        self.assertEqual(w.project((0.1, 0.1), 4 / 3), P())
        w.command("mirror")
        w.motion(HoloFrame(HandInput(captured_at=time.monotonic() - 2), preview=image))
        self.assertIsNone(w.frame)
        self.assertIsNone(w._mirror_image)
        self.assertFalse(w.landmarks)

    def test_cached_controls_retain_targets_and_invalidate_on_hover(self):
        w = self.w
        w.live = True
        w.grab()
        header = w._layers["header"][3].cacheKey()
        nav = w._layers["navigation"][3].cacheKey()
        targets = list(w.targets)
        w.grab()
        self.assertEqual(w.targets, targets)
        self.assertEqual(w._layers["header"][3].cacheKey(), header)
        w.pos = next(rect.center() for rect, key in targets if key == "camera")
        w.grab()
        self.assertNotEqual(w._layers["header"][3].cacheKey(), header)
        self.assertEqual(w._layers["navigation"][3].cacheKey(), nav)
        self.assertEqual(w.target(w.pos), "camera")

    def test_watchdog_counts_from_delivery_and_expires_during_stall(self):
        w = self.w
        w.live = True
        with patch("core.holo_screen.time.monotonic", return_value=self.t):
            w.motion(HoloFrame(HandInput(pointer=(.5, .5), captured_at=self.t - .26)))
        with patch("core.holo_screen.time.monotonic", return_value=self.t + .24):
            w.tick()
        self.assertTrue(w.armed)
        with patch("core.holo_screen.time.monotonic", return_value=self.t + .50):
            w.tick()
        self.assertFalse(w.armed)
        self.assertEqual(w.status, "TRACKING LOST")

    def test_late_orbit_sample_cannot_move_or_trigger_release(self):
        w = self.w
        with patch("core.holo_screen.time.monotonic", side_effect=lambda: self.t):
            self.sample()
            self.sample(pinches=((.5, .5),))
            self.sample(pinches=((.57, .5),))
        self.assertTrue(w.drag["moved"])
        before = w.canvas.lon
        with patch("core.holo_screen.time.monotonic", return_value=self.t + .36):
            w.motion(HoloFrame(HandInput(pointer=(.6, .5), pinches=((.6, .5),), captured_at=self.t)))
            self.assertEqual(w.canvas.lon, before)
            self.assertIsNotNone(w.drag)
            w.motion(HoloFrame(HandInput(pointer=(.6, .5), captured_at=self.t)))
            self.assertIsNone(w.drag)
            self.assertEqual(w.canvas.lon, before)

    def test_slow_drag_and_brief_preview_stall(self):
        w = self.w
        self.sample()
        self.sample(pinches=((.5, .5),), delay=.30)
        grab = w.drag
        self.assertIsNotNone(grab)
        self.sample(pinches=((.52, .5),), delay=.30)
        self.assertIs(w.drag, grab)
        image = QImage(32, 24, QImage.Format.Format_RGB888)
        w.frame = image
        with patch("core.holo_screen.time.monotonic", return_value=self.t + .40):
            w.motion(HoloFrame(HandInput(captured_at=self.t, pointer=(.5, .5))))
        self.assertIsNone(w.drag)
        self.assertFalse(w.armed)
        self.assertIs(w.frame, image)
        self.assertFalse(w.landmarks)
        with patch("core.holo_screen.time.monotonic", return_value=self.t + .8):
            w.tick()
        self.assertIsNone(w.frame)

    def test_mouse_drag_survives_camera_stall(self):
        self.sample()
        self.w.mouse = True
        self.w.from_hand = False
        self.w.begin(P(750, 430))
        with patch("core.holo_screen.time.monotonic", return_value=self.t + .6):
            self.w.tick()
        self.assertTrue(self.w.mouse)
        self.assertIsNotNone(self.w.drag)

    def test_aim_before_bending_and_tracking_loss(self):
        w = self.w
        button = next(r for r, k in w.targets if k == "explode")
        area = w.camera_rect(4 / 3)
        offset = button.center() - area.topLeft()
        tip = offset.x() / area.width(), offset.y() / area.height()
        self.sample(tip)
        self.sample((tip[0], tip[1] + 0.04))
        self.sample(tip, ((0.45, 0.4),))
        self.assertEqual(w.drag["key"], "explode")
        self.sample(None)
        self.sample(tip)
        self.assertEqual(w.explode_to, 0)
        self.sample(tip, ((0.45, 0.4),))
        self.sample(tip)
        self.assertGreater(w.explode_to, 0)

    def test_jitter_fast_motion_and_two_hand_order(self):
        smooth = Stabilizer()
        self.assertEqual(smooth.update((0.5, 0.5), 1), (0.5, 0.5))
        self.assertEqual(smooth.update((0.501, 0.501), 1.03), (0.5, 0.5))
        self.assertGreater(smooth.update((0.7, 0.5), 1.06)[0], 0.69)
        self.assertIsNone(smooth.update(None, 1.09))
        self.assertEqual(smooth.update((0.1, 0.2), 1.12), (0.1, 0.2))

        def marks(x, gap):
            h = [SimpleNamespace(x=x, y=0.6) for _ in range(21)]
            h[0].y = 0.8
            h[8].y = h[4].y = 0.4
            h[4].x += gap * 0.2 / (16 / 9)
            return h

        tracker = HoloTracker()
        a, b = marks(0.2, 0.34), marks(0.8, 0.34)
        packet = tracker.sample([a, b], 0.4, 16 / 9, None, False, 1)
        self.assertEqual(len(packet.landmarks), 2)
        self.assertEqual(len(packet.hand.pinches), 2)
        self.assertEqual(packet.hand.camera_aspect, 16 / 9)
        swapped = tracker.sample([marks(0.8, 0.49), a], 0.4, 16 / 9, None, False, 1.04)
        self.assertEqual(swapped.hand.pinches, packet.hand.pinches[::-1])
        released = tracker.sample([a, marks(0.8, 0.65)], 0.4, 16 / 9, None, False, 1.08)
        self.assertFalse(released.hand.pinches)
        self.assertFalse(tracker.sample([a], 0.4, 16 / 9, None, False, 1.12).hand.pinches)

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
