"""Deterministic desktop tests with simulated battery readings and no live sensors."""

import asyncio
import os
import threading
import unittest
from unittest.mock import Mock, patch

from actions.mission_control import mission_control
from actions.show_3d import show_3d
from core.mission import Mission, Sample, sample
from core.model_controls import apply
from core.scene_data import SceneState
from core.text_assistant import TextAssistant, direct_phrase


class MissionTest(unittest.TestCase):
    def setUp(self):
        self.t = 0
        self.data = Sample(53, 10, 83, False, 7200)
        self.m = Mission(lambda: self.data, lambda: self.t)

    def test_readiness(self):
        self.assertIn("sufficient", self.m.command("check", 60))
        self.assertIn("Connect power", self.m.command("check", 120))
        self.assertIsNone(self.m.instrument)
        self.data = Sample()
        self.assertIn("can't verify", self.m.command("check"))
        self.data = Sample(94, 9, 15, True, None)
        self.assertIn("Memory above", self.m.command("check"))
        for value in (0, 721, True, -1, "5", 1.5):
            self.assertIn("whole number", self.m.command("start", value))
        self.assertIsNone(self.m.instrument)

    def test_sensor_outages(self):
        with (
            patch(
                "core.mission.psutil.sensors_battery", side_effect=NotImplementedError
            ),
            patch("core.mission.psutil.virtual_memory", side_effect=OSError),
            patch("core.mission.psutil.disk_usage", side_effect=OSError),
        ):
            self.assertEqual(Sample(), sample())

    def test_checkpoint_debrief_and_single_warning(self):
        self.m.command("start", 10)
        self.t = 120
        self.assertIn("already running", self.m.command("start", 2))
        self.assertIn("02:00", self.m.command("mark"))
        self.data = Sample(81, 9, 75, False, 700)
        self.assertIn("Connect power", self.m.poll())
        self.assertIsNone(self.m.poll())
        self.t = 540
        self.assertIn("One minute", self.m.poll())
        self.assertIsNone(self.m.poll())
        self.t = 601
        self.data = Sample(42, 9, 73, False, 3210)
        report = self.m.poll()
        for detail in ("10:00", "02:00", "81%", "83% to 73%"):
            self.assertIn(detail, report)
        self.assertEqual(report, self.m.command("debrief"))
        self.assertIsNone(self.m.instrument)
        self.assertIsNone(self.m.poll())

    def test_early_end_and_no_idle_sampling(self):
        self.m.read = Mock(return_value=self.data)
        self.m.poll()
        self.m.read.assert_not_called()
        self.m.command("start")
        self.t = 8
        self.assertIn("00:08", self.m.command("end"))
        self.assertIsNone(self.m.instrument)

    def test_routing(self):
        for request, expected in (
            ("Hey Jarvis, run a preflight check for 2 hours.", "/mission check 120"),
            ("Start a twenty five minute mission", "/mission start 25"),
            ("Will my battery last two hours?", "/mission check 120"),
            ("Start a 25-minute mission", "/mission start 25"),
            ("start mission mode for 30 minutes", "/mission start 30"),
            ("mark a checkpoint", "/mission mark"),
            ("جارفيس، بلش مهمة لمدة ١٠ دقايق", "/mission start ١٠"),
            ("Jarvis, isolate the compute die", "/view isolate compute die"),
            ("what does this part do?", "/view explain"),
            (
                "Trace connections from the microcontroller",
                "/view connections microcontroller",
            ),
            ("explode the model", "/view explode"),
            ("show the whole model", "/view whole"),
        ):
            self.assertEqual(direct_phrase(request), expected)
        for question in (
            "what is a mission",
            "explain wireframe drawing",
            "start a timer tomorrow",
        ):
            self.assertFalse(
                (direct_phrase(question) or "").startswith(("/mission", "/view"))
            )

    def test_mission_audio_guards(self):
        from main import JarvisLive

        for mute, locked, on_call, speak in (
            (True, False, False, False),
            (False, True, False, False),
            (False, False, True, False),
            (False, False, False, True),
        ):
            live = Mock(
                _awake=True,
                _phone_active=False,
                _is_speaking=False,
                _last_user_speech=-10,
                _text_lock=asyncio.Lock(),
            )
            live._tail_active.return_value = False
            live.ui.muted = mute
            live.ui.presence_mode = "normal"
            live.ui.job_stop = threading.Event()
            live.ui.mission = self.m
            self.t = 0
            self.m.command("start", 1)
            self.t = 61
            with (
                patch("core.desktop_screen.desktop_unlocked", return_value=not locked),
                patch("core.whatsapp_attendant.call_active", return_value=on_call),
                patch(
                    "main.asyncio.sleep",
                    side_effect=lambda _, stop=live.ui.job_stop: stop.set(),
                ),
            ):
                asyncio.run(JarvisLive._run_mission(live))
            self.assertEqual(live._speak_local.called, speak)
            live.ui.show_content.assert_called_once_with("MISSION REPORT", self.m.last)

    def test_local_route_without_network(self):
        registry = Mock()
        registry.get_tool_declarations.return_value = []
        registry.run.side_effect = lambda name, data, ctx: {
            "mission_control": mission_control,
            "show_3d": show_3d,
        }[name](data, **ctx)
        player = Mock(mission=self.m, holo_active=False)
        player.control_scene.return_value = "Wireframe on."
        with patch("core.text_assistant._local_model", return_value=False):
            client = TextAssistant(registry, player)
            self.assertIn(
                "started", client.reply("Start a 3 minute mission", spoken=True)
            )
            self.assertIn("03:00", client.reply("/mission status"))
            self.assertIn("ended", client.reply("end mission"))
            self.assertEqual(client.reply("wireframe mode"), "Wireframe on.")
            player.control_scene.assert_called_once_with("wireframe", "")


class DesktopModelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def panel(self, preset):
        from core.scene import ScenePanel

        state = SceneState()
        scene, _ = state.apply({"preset": preset})
        panel = ScenePanel(scene, 0, state=state)
        self.addCleanup(panel.close)
        self.addCleanup(panel.shutdown)
        return panel

    def test_inspect_without_edit(self):
        panel = self.panel("cpu")
        canvas = panel.canvas
        original = canvas.scene
        self.assertIn("Which part", apply(panel, "isolate", "die"))
        self.assertIsNone(canvas.isolated)
        self.assertIn("Compute die", apply(panel, "isolate", "compute die"))
        self.assertEqual(canvas.isolated, "compute")
        self.assertIn("cores", apply(panel, "explain"))
        apply(panel, "next")
        self.assertEqual(canvas.isolated, "io")
        self.assertIn("On-package interconnect", apply(panel, "connections"))
        self.assertIn("No explicit", apply(panel, "connections", "lid"))
        apply(panel, "explode")
        self.assertEqual(canvas.exploded, 1)
        self.assertIsNone(canvas.isolated)
        apply(panel, "wireframe")
        self.assertEqual(canvas.display_mode, "wireframe")
        self.assertTrue(panel.view_actions["wireframe"].isChecked())
        apply(panel, "unlabel")
        self.assertFalse(canvas.show_labels)
        apply(panel, "closer")
        self.assertGreater(canvas.zoom, 1)
        apply(panel, "reset")
        self.assertTrue(canvas.show_labels)
        self.assertEqual(canvas.display_mode, "shaded")
        self.assertEqual(canvas.zoom, 1)
        self.assertIs(original, panel.state.current())

    def test_pcb_trace(self):
        panel = self.panel("pcb")
        canvas = panel.canvas
        report = apply(panel, "connections", "microcontroller")
        self.assertIn("Status output", report)
        self.assertIn("led", canvas.shown_parts())
        self.assertIn("usb", canvas.shown_parts())
        self.assertNotIn("regulator", canvas.shown_parts())
        self.assertTrue(
            all("mcu" in (link.start, link.end) for _, _, link in canvas._connections())
        )
        panel.isolate_button.click()
        self.assertIsNone(canvas.shown_parts())
        self.assertIn("no separate layers", apply(panel, "explode"))
        self.assertIn("can't match", apply(panel, "select", "invented"))

    def test_strip(self):
        from core.console_hud import MissionStrip

        row = Mission(lambda: Sample(50, 3, 10, False, None))
        row.command("start")
        widget = MissionStrip()
        self.addCleanup(widget.close)
        widget.present(row.instrument)
        for width in (210, 660):
            widget.resize(width, 50)
            self.assertFalse(widget.grab().isNull())
        requests = []
        widget.requested.connect(requests.append)
        for button in widget.controls:
            button.click()
        self.assertEqual(requests, ["/mission mark", "/mission end"])
        widget.present(None)
        self.assertTrue(widget.isHidden())
        self.assertFalse(widget.timer.isActive())
