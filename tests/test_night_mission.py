"""Overnight worker integration with disposable projects, a private ledger and simulated wake."""

import asyncio
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

from actions.mission_control import mission_control
from core import local_organizer as organizer
from core import night_mission as night
from core import night_work as work
from core import project_jobs as jobs
from core.mission import Mission
from core.text_assistant import direct_phrase


class Overnight(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root = self.base / "OrbitLab"
        self.root.mkdir()
        self.enterContext(patch.object(organizer, "DATABASE", self.base / "jobs.db"))
        self.enterContext(patch.object(work, "OUTPUT", self.base / "deliveries"))
        self.enterContext(patch.object(jobs, "available_projects", return_value=[self.root]))
        self.player = Mock(mission=Mission())
        self.src = self.root / "tools.py"
        self.original = b"import math\r\n\r\ndef double(n):\r\n    return n + n\r\n"
        self.src.write_bytes(self.original)
        self.stop = threading.Event()

    def queue(self, goal=""):
        return jobs.create("project", "", project="OrbitLab", night_goal=goal)

    def run_job(self):
        return jobs.run_one(self.stop, self.fail, only_kind="project")

    def test_phrases(self):
        for text, command in (
            ("Jarvis, work on OrbitLab while I sleep.", "/mission night orbitlab"),
            ("Jarvis, start an overnight mission on OrbitLab", "/mission night orbitlab"),
            ("What did you do while I was sleeping?", "/mission morning"),
            (
                "Start a Codex mission on OrbitLab: Add CamelCase to tools.py",
                "/mission codex OrbitLab | Add CamelCase to tools.py",
            ),
            ("Open the results for mission 17", "/mission open 17"),
            ("Cancel mission 14", "/mission cancel 14"),
            ("اشتغل على فورما وانا نايم", "/mission night فورما"),
        ):
            self.assertEqual(direct_phrase(text), command)

    @unittest.skipUnless(
        shutil.which("git")
        and (
            shutil.which("ruff")
            or Path(sys.executable).with_name("ruff.exe" if os.name == "nt" else "ruff").exists()
        ),
        "Requires Git and Ruff",
    )
    def test_local_delivery_and_morning(self):
        ident = self.queue()
        self.assertEqual(ident, self.queue())
        self.assertTrue(jobs.has_scheduled_work())
        self.assertTrue(self.run_job())
        self.assertFalse(jobs.has_scheduled_work())
        self.assertIn("Patch applies cleanly", jobs.report(ident))
        self.assertIn("Removed 1 unused import.", jobs.report(ident))
        dest = work.OUTPUT / str(ident)
        self.assertIn("double:3", (dest / "PROJECT_MAP.txt").read_text())
        self.assertNotIn("import math", (dest / "draft/tools.py").read_text())
        self.assertEqual(self.original, self.src.read_bytes())
        self.assertFalse(self.run_job())
        self.assertEqual("completed", jobs.job(ident)["state"])
        morning = night.rows()[0]["morning"]
        self.assertFalse(night.rows(pending=True, now=morning - 1))
        jobs.recover()
        records = night.rows(pending=True, now=morning + 1)
        self.assertEqual(1, len(records))
        self.assertIn("Drafted changes", night.report(self.player))
        self.assertFalse(night.rows(pending=True, now=morning + 3))
        self.assertIn("Drafted changes", night.report(self.player))
        self.assertFalse(self.run_job())

    def test_no_python_and_no_secrets(self):
        self.src.unlink()
        (self.root / "notes.ts").write_text("export function countdown() {}\n// TODO add a clock")
        (self.root / "secrets.js").write_text("hidden")
        (self.root / "config").mkdir()
        (self.root / "config/skip.js").write_text("hidden")
        ident = self.queue()
        self.run_job()
        report = jobs.report(ident)
        self.assertIn("No automatic changes", report)
        folder = work.OUTPUT / str(ident)
        self.assertFalse((folder / "changes.patch").exists())
        index = (folder / "PROJECT_MAP.txt").read_text()
        self.assertIn("countdown", index)
        self.assertNotIn("hidden", index)
        self.assertNotIn("skip.js", index)
        self.assertNotIn("secrets.js", index)

    def test_explicit_codex_only_and_no_unrelated_cancellation(self):
        todo = jobs.create("todo", "example")
        self.assertIn("Give the overnight", mission_control({"action": "cancel", "id": todo}, self.player))
        self.assertEqual(jobs.job(todo)["state"], "to do")
        self.assertIn(
            "explicitly",
            mission_control({"action": "night", "project": "OrbitLab", "goal": "edit"}, self.player),
        )
        self.assertFalse(night.rows())
        self.assertIn(
            "attention",
            mission_control(
                {"action": "codex", "project": "OrbitLab", "goal": "test my password"}, self.player
            ),
        )
        self.assertFalse(night.rows())

    def test_recovery_and_cancel(self):
        ident = self.queue()
        jobs._claim(True)
        jobs.recover()
        self.assertEqual("awaiting approval", jobs.job(ident)["state"])
        self.assertFalse(self.run_job())
        self.assertIn("Cancelled", mission_control({"action": "cancel", "id": ident}, self.player))
        self.assertFalse(self.run_job())
        self.assertEqual("cancelled", jobs.job(ident)["state"])
        self.assertFalse(work.OUTPUT.exists())

    @unittest.skipUnless(shutil.which("git"), "Requires Git")
    def test_codex_synthetic_reply_retry_and_dirty_exclusion(self):
        def git(*args):
            subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

        git("init")
        dirty = self.root / "dirty.py"
        dirty.write_text("def double(n): return n")
        git("add", "tools.py", "dirty.py")
        git("-c", "user.name=Demo", "-c", "user.email=demo@example.invalid", "commit", "-m", "fixture")
        dirty.write_text("def double(n): return 0")
        ident = self.queue("Simplify double in tools.py")
        edits = [{"path": "tools.py", "before": "return n + n", "after": "return n * 2"}]
        with patch.object(work, "propose", side_effect=[[dict(edits[0], after="return (")], edits]) as model:
            self.run_job()
        self.assertEqual(2, model.call_count)
        self.assertEqual(["tools.py"], list(model.call_args.args[1]))
        self.assertEqual("completed", jobs.job(ident)["state"], jobs.report(ident))
        self.assertIn("n * 2", (work.OUTPUT / str(ident) / "draft/tools.py").read_text())
        self.assertEqual(self.original, self.src.read_bytes())

    def test_no_outside_edits(self):
        files = {"tools.py": "x=0"}
        with self.assertRaises(ValueError):
            work.edit_sources(files, files, [{"path": "../outside.py", "before": "x=0", "after": "x=1"}])
        self.assertFalse((self.base / "outside.py").exists())

    def test_worker_error_does_not_report_success(self):
        ident = self.queue()
        with patch.object(work, "work", side_effect=TimeoutError("Time limit reached.")):
            self.run_job()
        self.assertEqual(jobs.job(ident)["state"], "failed")
        self.assertIn("failed", night.report(self.player))
        self.assertIn("No finished", night.open_result(ident))

    def test_idle_locked_and_voice_delivery_once(self):
        from main import JarvisLive

        ident = self.queue()
        with patch.object(work, "work", return_value="Mapped 1 file."):
            self.run_job()
        with closing(jobs._connect()) as db, db:
            db.execute("UPDATE mission_receipts SET morning=0 WHERE job=?", (ident,))
        live = Mock(
            _awake=True,
            _phone_active=False,
            _is_speaking=False,
            _last_user_speech=-20,
            _text_lock=asyncio.Lock(),
        )
        live.ui = self.player
        live.ui.job_stop = self.stop
        live.ui.presence_mode = "normal"
        live.ui.muted = False
        live._tail_active.return_value = False
        with (
            patch("main.datetime") as dt,
            patch("core.desktop_screen.desktop_unlocked") as unlocked,
            patch.object(night, "recent_input") as active,
            patch("core.whatsapp_attendant.call_active", return_value=False),
        ):
            dt.now.return_value = datetime(2027, 1, 1, 7, 30)
            for un, inp in ((False, True), (True, False)):
                unlocked.return_value = un
                active.return_value = inp
                asyncio.run(JarvisLive._morning_missions(live))
            live.ui.show_content.assert_not_called()
            active.return_value = True
            asyncio.run(JarvisLive._morning_missions(live))
            asyncio.run(JarvisLive._morning_missions(live))
            live._speak_local.assert_called_once()
            live.ui.show_content.assert_called_once()
            self.assertFalse(night.rows(pending=True))
