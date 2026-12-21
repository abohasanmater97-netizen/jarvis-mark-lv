"""No real model requests or GitHub writes. All Git endpoints in these tests are temporary files."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from actions import self_upgrade as action
from core import confirm, self_upgrade as engine, upgrade_writer as writer
from core.text_assistant import direct_phrase


TEST_PATH = "tests/test_upgrade_abc123abc123.py"
NAME = "core/sample.py"
SOURCE = "def double(n):\n    return n + 1\n"
PROPOSAL = {
    "edits": [{"path": NAME, "before": "return n + 1", "after": "return n * 2"}],
    "test": ("import unittest\nfrom core.sample import double\n\n"
             "class Double(unittest.TestCase):\n    def test_three(self):\n        self.assertEqual(double(3), 6)\n"),
}


class PatchValidation(unittest.TestCase):
    def test_routing(self):
        self.assertEqual(direct_phrase("Jarvis, upgrade yourself to add playback controls"),
                         "/upgrade add playback controls")
        self.assertEqual(direct_phrase("انشر التحديث"), "/upgrade publish")
        self.assertEqual(direct_phrase("Upgrade status"), "/upgrade status")
        self.assertEqual(action.command_args("status"), {"action": "status"})
        self.assertEqual(action.command_args("install widgets")["action"], "prepare")
        self.assertIsNone(action.upgrade_command("what does upgrade yourself mean"))

    def test_paths_syntax_and_sensitive_goals(self):
        for path in ("core/../config/test.py", "core/confirm.py", "actions/self_upgrade.py",
                     "tests/test_existing.py", "core/upgrade_writer.py", "memory/data.py", "C:/x.py"):
            self.assertFalse(writer.eligible(path))
        with self.assertRaises(writer.UpgradeError):
            writer.validate_goal("Add the password from my machine")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "core").mkdir()
            (folder / NAME).write_text(SOURCE)
            for change in ({"before": "n"}, {"before": "missing"}, {"after": "if ("}, {"path": "core/other.py"}):
                invalid = dict(PROPOSAL, edits=[PROPOSAL["edits"][0] | change])
                with self.assertRaises(writer.UpgradeError):
                    writer.apply_proposal(folder, {NAME: SOURCE}, invalid, TEST_PATH)

    def test_writer_output_contract(self):
        def fake_run(cmd, **kwargs):
            self.assertIn("read-only", cmd)
            self.assertIn("--no-subagents", cmd)
            self.assertEqual(json.loads(Path(cmd[cmd.index("--output-schema") + 1]).read_text()), writer.SCHEMA)
            Path(cmd[cmd.index("--output-last-message") + 1]).write_text(json.dumps(PROPOSAL))
            return Mock(returncode=0)
        with patch.object(writer, "codex_path", return_value="codex"), patch.object(subprocess, "run", fake_run):
            self.assertEqual(writer.propose("fix doubling", {NAME: SOURCE}), PROPOSAL)

    def test_hud_approval_required(self):
        player = Mock()
        with (patch.object(engine, "current", return_value={"phase": "review", "sha": "a" * 40}),
              patch.object(engine, "review", return_value="diff"),
              patch.object(confirm, "_show_cb", Mock()), patch.object(confirm, "_pending", None),
              patch.object(action, "_start") as start):
            self.assertIn("CONFIRMATION_PENDING", action.self_upgrade({"action": "publish"}, player))
            player.show_content.assert_called_once()
            confirm.resolve(False)
            start.assert_not_called()
            self.assertIn("Only a tested", action.self_upgrade({"action": "install"}, player))
            start.assert_not_called()


@unittest.skipUnless(shutil.which("git"), "Git is required for the local integration test")
class LocalUpgrade(unittest.TestCase):
    def setUp(self):
        try:
            tools = {key: engine._tool(key) for key in ["git", "gh", "scanner"]}
        except writer.UpgradeError:
            self.skipTest("GitHub CLI and Gitleaks are optional test dependencies")
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        root = self.root = Path(tmp) / "app"
        root.mkdir()
        remote = (Path(tmp) / "remote.git").as_posix()
        self.enterContext(patch.multiple(engine, ROOT=root, REMOTE=remote, STATE=root / ".git/upgrade.json"))
        git = engine.git
        git("init", "-q", "-b", "main")
        (root / ".git/jarvis-publish.json").write_text(json.dumps(tools), encoding="utf-8")
        git("config", "user.name", "Test")
        git("config", "user.email", "test@example.org")
        git("config", "jarvis.autoPublish", "true")
        git("init", "--bare", "-q", "-b", "main", remote)
        git("remote", "add", "origin", remote)
        (root / "core").mkdir()
        (root / "tests").mkdir()
        (root / "core/__init__.py").touch()
        (root / NAME).write_text(SOURCE)
        (root / "tests/test_smoke.py").write_text(
            "import unittest\nclass Smoke(unittest.TestCase):\n    def test_ok(self): self.assertTrue(True)\n")
        git("add", "core", "tests")
        git("commit", "-qm", "initial")
        git("push", "-qu", "origin", "main")
        self.base = git("rev-parse", "HEAD")

    def test_full_flow_against_local_remote(self):
        with patch.object(writer, "propose", side_effect=[dict(PROPOSAL, edits=[]), PROPOSAL]) as propose:
            data = engine.prepare("fix core/sample.py double function", Mock())
        self.assertEqual(propose.call_count, 2)
        self.assertIn("+    return n * 2", engine.review(data))
        self.assertEqual(engine.git("rev-parse", "HEAD"), self.base)
        self.assertEqual((self.root / NAME).read_text(), SOURCE)
        with self.assertRaises(writer.UpgradeError):
            engine.publish(data, Mock())
        self.assertEqual(engine.verify(data, Mock()), 2)
        real_run = engine._run
        def fake_pr(cmd, cwd, **kwargs):
            if cmd[1:3] == ["pr", "create"]:
                self.assertIn("--draft", cmd)
                return Mock(returncode=0, stdout=f"https://github.com/{engine.REPO}/pull/123\n")
            return real_run(cmd, cwd, **kwargs)
        with patch.object(engine, "_run", fake_pr):
            engine.publish(data, Mock())
        self.assertEqual(engine._remote("main"), self.base)
        self.assertEqual(engine.current()["phase"], "published")
        (self.root / NAME).write_text("local = True\n")
        with self.assertRaises(writer.UpgradeError):
            engine.install(data)
        self.assertEqual(engine._remote("main"), self.base)
        (self.root / NAME).write_text(SOURCE)
        engine.install(data)
        self.assertEqual(engine._remote("main"), data["sha"])
        self.assertEqual(engine.git("rev-parse", "HEAD"), data["sha"])
        self.assertEqual(engine.current()["phase"], "installed")
        self.assertIn("n * 2", (self.root / NAME).read_text())
