import unittest
from contextlib import closing
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from actions import project_job
from core import daily_watch, local_organizer, project_jobs, speech_profiles
from core.action_loader import ActionRegistry, _validate
from core.text_assistant import TextAssistant, direct_phrase
from core.visual_brief import auto_stage_topic


class ProjectBriefTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(local_organizer, "DATABASE", Path(folder) / "jobs.db"))
        self.registry = ActionRegistry({"project_job": _validate(project_job, project_job.__name__)}, self.fail)
        self.player = Mock(holo_active=False)
        self.assistant = TextAssistant(self.registry, self.player)
        self.now = datetime.now().timestamp()

    def insert(self, name, state, offset=0):
        with closing(project_jobs._connect()) as db, db:
            db.execute("""INSERT INTO project_jobs (title, state, kind, project, plan, due, deadline, updated)
                          VALUES (?,?, 'project', '', '[{"kind":"approval","detail":"Review"}]', ?, ?, ?)""",
                       (name, state, self.now + offset, self.now + offset + 1200, self.now + offset))

    def test_report_is_local_and_does_not_approve(self):
        self.insert("Old failure", "failed", -90000)
        self.insert("Design review", "queued", 600)
        self.insert("Package build", "awaiting approval")
        self.insert("private key", "to do")
        with patch("core.llm_client.call_llm", side_effect=AssertionError("must stay local")):
            answer = self.assistant.reply("Jarvis, what needs my attention?", spoken=True)
        self.assertIn("Package build", answer)
        self.assertIn("approval", answer)
        panel = self.player.show_content.call_args.args[1]
        self.assertIn("Design review", panel)
        self.assertNotIn("private key", panel)
        self.assertNotIn("Old failure", panel)
        self.assertEqual(project_jobs.job(3)["state"], "awaiting approval")
        self.assertIn("موافقتك", self.assistant.reply("يا جارفيس، شو أولوياتي؟", spoken=True))

    def test_priorities_are_not_public_topics(self):
        for request in ("Give me a situation report", "What needs attention?", "What should I work on next?"):
            self.assertEqual(direct_phrase(request), "/priorities")
            self.assertFalse(auto_stage_topic(request))
        self.assertIsNone(direct_phrase("Explain black holes"))
        self.assertIn("No open jobs", self.assistant.reply("/priorities"))

    def test_blocker_notices_are_private_and_deduplicated(self):
        self.insert("Sensitive title", "awaiting prompt", 600)
        self.insert("Build", "awaiting approval")
        self.insert("Later", "awaiting approval", 3600)
        data = ([], project_jobs.jobs(), (32, 50, 100, True))
        with patch.object(daily_watch, "snapshot", return_value=data), patch.object(daily_watch, "brief", return_value="test"):
            now = datetime.fromtimestamp(self.now)
            alerts = [line for line, urgent in daily_watch.alerts(now) if urgent]
            self.assertEqual(len(alerts), 2)
            self.assertNotIn("Sensitive title", str(alerts))
            self.assertIn("approval", str(alerts))
            self.assertFalse(daily_watch.alerts(now))

    def test_live_and_offline_share_the_manner(self):
        from main import JarvisLive
        live = Mock(_enhanced_live=False, _tuned_live=False, _resume_handle=None)
        live._action_registry = self.registry
        live._plugin_registry.get_tool_declarations.return_value = []
        with (patch.object(speech_profiles, "preferences", return_value=("druze", "jarvis", "Charon", "jarvis")),
              patch("main.load_memory", return_value={}),
              patch("main.API_CONFIG_PATH", "/missing/fixture.json")):
            system = JarvisLive._build_config(live).system_instruction
            self.assertIn(speech_profiles.instruction(), system)
            self.assertIn("action=priorities", system)
            self.assertIn("Druze", system)
            self.assertIn("British", system)
