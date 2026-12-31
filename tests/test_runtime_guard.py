import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from core import credential_store as keys
from core import runtime_guard as guard


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for key in ("LOG", "PAUSE"):
            setting = patch.object(guard, key, self.root / key)
            setting.start()
            self.addCleanup(setting.stop)

    def test_callback_recovery_budget_and_private_diagnostics(self):
        import sys
        import threading

        restart = threading.Event()
        with patch.object(sys, "excepthook", Mock()), patch.object(sys, "stderr", None):
            guard.install_callback_guard(restart)
            for number in range(5):
                try:
                    raise ValueError("private example sentence")
                except ValueError:
                    sys.excepthook(*sys.exc_info())
                self.assertEqual(restart.is_set(), number >= 2)
        self.assertNotIn("private", guard.LOG.read_text())
        self.assertNotIn("test_runtime_guard", guard.LOG.read_text())
        guard.event("retry")
        self.assertIn("restart attempts 1 · callback errors 3", guard.recovery_status())

    def test_failure_budget_and_intentional_exit(self):
        wait = Mock()
        run = Mock(return_value=9)
        self.assertEqual(guard.supervise(run, sleep=wait), 9)
        self.assertEqual(run.call_count, 6)
        self.assertEqual([c.args[0] for c in wait.call_args_list], [3, 6, 12, 24, 48])
        self.assertEqual(json.loads(guard.LOG.read_text().splitlines()[-1])["event"], "crash_limit")
        run = Mock(return_value=0)
        self.assertEqual(guard.supervise(run, sleep=wait), 0)
        run.assert_called_once()

    def test_healthy_run_resets_delay_and_pause_suppresses_restart(self):
        wait = Mock()
        clock = Mock(side_effect=[0, 1, 2, 302, 303, 304])
        guard.supervise(Mock(side_effect=[1, 1, 0]), sleep=wait, clock=clock)
        self.assertEqual([c.args[0] for c in wait.call_args_list], [3, 3])
        guard.hold()
        run = Mock(return_value=1)
        guard.supervise(run, sleep=wait)
        run.assert_called_once()

    @unittest.skipUnless(os.name == "nt", "Windows DPAPI")
    def test_windows_migration_and_rotation(self):
        path = self.root / "test.json"
        path.write_text(json.dumps({"gemini_api_key": "dummy-value", "theme": "existing"}))
        self.assertTrue(keys.update(path))
        self.assertNotIn("dummy-value", path.read_text())
        self.assertFalse(keys.update(path))
        self.assertEqual(keys.reveal(json.loads(path.read_text())["gemini_api_key"]), "dummy-value")
        keys.update(path, "new-value")
        cfg = json.loads(path.read_text())
        self.assertEqual(cfg["theme"], "existing")
        self.assertEqual(keys.reveal(cfg["gemini_api_key"]), "new-value")
        with patch.object(keys, "protect", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            keys.update(path, "rejected")
        self.assertEqual(json.loads(path.read_text()), cfg)

    def test_mqtt_named_outputs_only(self):
        from core import device_topics

        cfg = {"outputs": {"desk": {"topic": "room/light", "on": "1", "off": "0"}}}
        with patch("core.device_topics.publish") as send, patch("core.confirm.request") as approval:
            device_topics.command(cfg, "unknown", "on")
            approval.assert_not_called()
            device_topics.command(cfg, "desk", "on")
            send.assert_not_called()
            approval.call_args.args[3]()
            send.assert_called_once_with("127.0.0.1", 1883, False, "room/light", "1")
            with self.assertRaises(ValueError):
                device_topics.command(dict(cfg, host="8.8.8.8"), "desk", "on")
            cfg["outputs"]["desk"]["topic"] = "room/#"
            with self.assertRaises(ValueError):
                device_topics.command(cfg, "desk", "on")
