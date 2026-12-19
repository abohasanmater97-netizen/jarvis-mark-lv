"""Run with python -m unittest discover -s tests. All records are temporary."""
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from actions import intelligence, project_job
from core import conversation_recall, live_memory, local_organizer, personal_memory, project_jobs
from core.action_loader import ActionRegistry, _validate
from core.scheduled_requests import prompt_request
from core.task_requests import task_request
from core.text_assistant import TextAssistant, direct_phrase
from memory import memory_manager


class TemporaryAssistant(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.enterContext(patch.object(local_organizer, "DATABASE", root / "test.db"))
        self.enterContext(patch.object(memory_manager, "MEMORY_PATH", root / "test.json"))
        self.enterContext(patch("core.llm_client.get_llm_settings", return_value=("http://localhost:11434", "test")))
        self.enterContext(patch("core.speech_profiles.instruction", return_value=""))
        self.model = self.enterContext(patch("core.llm_client.call_llm", side_effect=AssertionError("unexpected model call")))
        self.registry = ActionRegistry({tool.TOOL["name"]: _validate(tool, tool.__name__)
                                        for tool in (project_job, intelligence)}, self.fail)
        self.assistant = TextAssistant(self.registry, None)
        self.ask = self.assistant.reply


class Profile(TemporaryAssistant):
    def test_correction_across_restarts_and_languages(self):
        self.ask("Remember that my favourite colour is blue")
        self.ask("Actually, my favorite color is green.")
        self.ask("يا جارفيس، تذكر أن اسمي سام")
        other = TextAssistant(self.registry, None)
        self.assertIn("green", other.reply("What's my favourite colour?", spoken=True))
        self.assertIn("green", other.reply("شو لوني المفضل؟"))
        self.assertIn("سام", other.reply("What is my name?"))
        self.assertNotIn("blue", other.reply("/profile"))
        self.assertIn("Removed", other.reply("Forget my favourite colour"))
        self.assertNotIn("green", self.ask("What's my favorite color?"))
        self.assertEqual(conversation_recall.recent(), [])

    def test_study_and_projects(self):
        self.ask("I learn best with worked examples")
        self.ask("I am working on a sensor board")
        self.ask("I live in Bristol")
        self.assertIn("worked examples", self.ask("What is my learning style?"))
        self.assertIn("sensor board", self.ask("What is my project?"))
        self.assertIn("Bristol", self.ask("Where do I live?"))

    def test_no_unintentional_task_or_profile(self):
        self.assertIsNone(personal_memory.parse("My name is what?"))
        self.assertIsNone(personal_memory.parse("I go to sleep at 9"))
        self.assertIsNone(personal_memory.parse("I prefer blue but what do you think?"))
        self.assertIsNone(personal_memory.parse("Do not remember that my name is Sam"))
        self.assertEqual(direct_phrase("show memory galaxy"), "/galaxy")
        self.assertEqual(direct_phrase("show me a 3d CPU"), "/3d cpu")
        self.assertEqual(direct_phrase("stop watching my screen"), "/stop-screen")
        self.assertIsNone(direct_phrase("/job 4"))
        self.assertEqual(project_jobs.jobs(), [])

    def test_secret_and_long_value_are_not_saved(self):
        self.ask("Remember that my password is a test-only placeholder")
        self.ask("Remember that " + "a" * 500)
        self.assertEqual(memory_manager.all_entries_for_ui(), [])
        self.assertFalse(conversation_recall.recent())

    def test_concurrent_saves_and_session_update(self):
        with ThreadPoolExecutor(8) as pool:
            results = [pool.submit(memory_manager.remember, f"fact{i}", str(i)) for i in range(32)]
            results.append(pool.submit(memory_manager.save_session_summary, "Test session"))
            results.append(pool.submit(memory_manager.save_monitors, {"example": {}}))
            for result in results:
                result.result()
        self.assertEqual(len(memory_manager.load_memory()["notes"]), 32)
        self.assertIn("example", memory_manager.load_memory()["monitors"])
        self.assertEqual(memory_manager.pop_last_session()["summary"], "Test session")
        self.assertEqual(len(memory_manager.load_memory()["notes"]), 32)

    def test_failure_keeps_last_good_profile(self):
        self.ask("My name is Alex")
        with patch("memory.memory_manager.os.replace", side_effect=OSError):
            self.assertIn("couldn't", self.ask("My name is Jamie"))
        self.assertIn("Alex", self.ask("What is my name?"))
        memory_manager.MEMORY_PATH.write_text("{broken")
        self.assertIn("couldn't", self.ask("My name is Sky"))
        self.assertEqual(memory_manager.MEMORY_PATH.read_text(), "{broken")

    def test_relevant_facts_for_local_model_only(self):
        self.ask("My name is Avery")
        self.ask("Remember that my telescope is named Polaris")
        self.model.side_effect = None
        self.model.return_value = {"content": "OK"}
        self.ask("How can I set up my telescope?")
        messages = self.model.call_args.args[0]
        self.assertIn("Polaris", messages[0]["content"])
        self.assertIn("Avery", messages[0]["content"])
        with patch("core.llm_client.get_llm_settings", return_value=("https://example.org", "mock")):
            self.ask("Give me a tip from last time")
        self.assertNotIn("Avery", str(self.model.call_args))
        self.assertNotIn("telescope", str(self.model.call_args))

    def test_full_text_index_includes_old_and_new_turns(self):
        conversation_recall.save("Discuss solar panels", "Try a solar charger")
        self.assertIn("charger", conversation_recall.recall("solar")[0][2])
        conversation_recall.save("كيف ندرس الفيزياء", "مراجعة")
        self.assertEqual(conversation_recall.recall("الفيزياء")[0][2], "مراجعة")
        self.ask("/reset")
        self.assertEqual(conversation_recall.recent(), [])
        self.assertIn("charger", self.ask("Recall solar"))
        self.assertFalse(conversation_recall.recall("yesterday"))
        with patch("core.conversation_recall._indexed", return_value=False):
            self.assertIn("charger", conversation_recall.recall("solar")[0][2])

    def test_voice_turn_and_missing_receipt(self):
        finish = live_memory.finish
        self.assertIn("remember", finish("My name is Alex", "Okay", set(), self.assistant))
        self.assertIsNone(finish("My name is Riley", "Okay", {"save_memory"}, self.assistant))
        self.assertIn("Alex", self.ask("What's my name?"))
        finish("Explain antigravity", "Here is the explanation", set(), self.assistant)
        self.assertIn("explanation", self.ask("/recall antigravity"))
        self.assertIn("no saved job", finish("At noon ask ChatGPT: example", "Saved", set(), self.assistant))
        self.assertEqual(project_jobs.jobs(), [])
        self.assertIn("Saved reminder", finish("Remind me in ten minutes to read", "OK", set(), self.assistant))
        finish("Remind me in ten minutes to read", "OK", {"project_job"}, self.assistant)
        self.assertEqual(len(project_jobs.jobs()), 1)


class Tasks(TemporaryAssistant):
    def test_untimed_items_do_not_execute(self):
        self.assertIn("No alert", self.ask("Remember to open Notepad", spoken=True))
        self.ask("Add open Notepad to my to-do list")
        self.assertFalse(project_jobs.has_scheduled_work())
        self.assertFalse(project_jobs.run_one(threading.Event(), self.fail, projects=False))
        project_jobs.recover()
        other = TextAssistant(self.registry, None)
        self.assertIn("#1", other.reply("What do I need to do?"))
        self.assertEqual(len(project_jobs.jobs()), 1)
        self.assertIn("done", other.reply("Mark task 1 as done"))
        self.assertFalse(project_jobs.jobs(scope="open"))
        self.assertEqual(project_jobs.job(1)["state"], "completed")

    def test_schedule_and_move_existing_alert(self):
        self.ask("Add task: revise physics")
        self.assertIn("Reminder #1", self.ask("Remind me about task 1 tomorrow at 5 pm"))
        self.assertIn("17:00", self.ask("What's due tomorrow?"))
        self.ask("Reschedule reminder 1 tomorrow at 6 pm")
        self.assertIn("18:00", self.ask("Show my reminders"))
        self.assertEqual(project_jobs.job(1)["title"], "revise physics")
        self.assertFalse(project_jobs.decide(1, "done"))
        self.assertTrue(project_jobs.has_scheduled_work())

    def test_reference_resolves_only_one_recent_task(self):
        self.ask("Remumber that I have to finish the worksheet")
        restarted = TextAssistant(self.registry, None)
        reply = restarted.reply("Remind me about that in 20 minutes")
        self.assertIn("Reminder #1", reply)
        self.assertIn("worksheet", reply)
        self.ask("Remember to check the tyres")
        self.ask("Remember to wash the car")
        self.assertIn("Which task", self.ask("Remind me about that in 20 minutes"))
        self.assertEqual(len(project_jobs.jobs(kind="reminder")), 1)

    def test_phone_jobs_api_with_temporary_session(self):
        from fastapi.testclient import TestClient
        from dashboard import server
        self.ask("Remember to revise physics")
        self.ask("Remind me in 10 minutes to check the oven")
        with patch.object(server.DashboardServer, "_read_devices", return_value={}), patch.object(
                server, "_local_ip", return_value="127.0.0.1"):
            dashboard = server.DashboardServer()
        dashboard._tokens.add("mock-phone")
        with TestClient(dashboard.app) as client:
            self.assertEqual(client.get("/api/jobs").status_code, 401)
            client.headers.update({"Authorization": "Bearer mock-phone"})
            self.assertEqual(len(client.get("/api/jobs").json()["jobs"]), 2)
            self.assertEqual(client.post("/api/jobs/1/decision", json={"decision": "done"}).status_code, 200)
            self.assertEqual(client.post("/api/jobs/2/decision", json={"decision": "done"}).status_code, 409)
        self.assertEqual(project_jobs.job(1)["state"], "completed")
        self.assertEqual(project_jobs.job(2)["state"], "queued")

    def test_schedule_requires_a_real_receipt(self):
        self.model.side_effect = None
        self.model.return_value = {"content": "Sure, I scheduled it!"}
        self.assertIn("No task was saved", self.ask("Schedule a test tomorrow for me"))
        self.assertFalse(project_jobs.jobs())

    def test_completed_and_pending_not_confused(self):
        self.ask("Remember to print revision notes")
        for n in range(25):
            i = project_jobs.create("todo", f"test {n}")
            self.assertTrue(project_jobs.decide(i, "done"))
        self.assertEqual(project_jobs.jobs()[0]["id"], 1)
        self.assertIn("revision", self.ask("شو مهامي؟"))
        self.assertIn("revision", self.ask("Find tasks about revision"))
        self.assertIn("#26", self.ask("What was my last task?"))
        self.assertNotIn("#26", self.ask("Show my tasks"))
        self.assertIn("revision", self.ask("What did I ask you to do today?"))

    def test_date_submitted_vs_date_due(self):
        self.ask("Remind me tomorrow at noon to test the display")
        with closing(project_jobs._connect()) as db, db:
            db.execute("UPDATE project_jobs SET created=?", ((datetime.now()-timedelta(days=1)).timestamp(),))
        self.assertIn("display", self.ask("What did I ask you to do yesterday?"))
        self.assertNotIn("display", self.ask("What's due today?"))
        self.assertIn("display", self.ask("شو عندي بكرا؟"))

    def test_real_worker_and_notification_without_external_calls(self):
        self.ask("Remind me in 5 minutes to send a message")
        job = project_jobs.job(1)
        self.assertEqual(job["kind"], "reminder")
        self.assertFalse(project_jobs.run_one(threading.Event(), self.fail, projects=False, only_kind="reminder"))
        with patch("core.project_jobs.time.time", return_value=job["due_timestamp"] + 1):
            project_jobs.recover()
            self.assertTrue(project_jobs.run_one(threading.Event(), self.fail, projects=False, only_kind="reminder"))
            self.assertEqual(project_jobs.notifications()[0]["title"], "send a message")
            project_jobs.mark_notified(1, "completed")
            self.assertFalse(project_jobs.notifications())
            self.assertFalse(project_jobs.run_one(threading.Event(), self.fail, projects=False, only_kind="reminder"))

    def test_draft_and_restart_boundary(self):
        self.assertIn("#1", self.ask("Tomorrow at 11 am go to ChatGPT and send him this message that I will give it to you"))
        self.assertIn("Missing the message", self.ask("Show my tasks"))
        self.ask("Message for job 1: Explain the solar cycle.")
        self.assertIn("Explain the solar cycle.", self.ask("/job 1"))
        self.assertFalse(project_jobs._begin_prompt_send(1))
        due = project_jobs.job(1)["due_timestamp"]
        with patch("core.project_jobs.time.time", return_value=due-10):
            project_jobs._claim(False, "prompt")
            self.assertEqual(project_jobs.job(1)["state"], "preparing")
            project_jobs.recover()
            self.assertEqual(project_jobs.job(1)["state"], "queued")
        with patch("core.project_jobs.time.time", return_value=due+1):
            project_jobs._claim(False, "prompt")
            self.assertTrue(project_jobs._begin_prompt_send(1))
            project_jobs.recover()
            self.assertEqual(project_jobs.job(1)["state"], "failed")

    def test_concurrent_duplicate_submission(self):
        when = (datetime.now()+timedelta(days=1)).isoformat()
        with ThreadPoolExecutor(5) as pool:
            ids = list(pool.map(lambda _: project_jobs.create("reminder", "Read", when=when), range(10)))
        self.assertEqual(set(ids), {1})

    def test_existing_database_upgrade(self):
        with closing(sqlite3.connect(local_organizer.DATABASE)) as db, db:
            db.execute("""CREATE TABLE project_jobs (id INTEGER PRIMARY KEY, title TEXT, kind TEXT, project TEXT,
                       plan TEXT, state TEXT, next_step INTEGER DEFAULT 0, due REAL, deadline REAL,
                       results TEXT DEFAULT '[]', notified INTEGER DEFAULT 0,
                       updated REAL)""")
            db.execute("INSERT INTO project_jobs VALUES (1,'old job','reminder','','[]','completed',0,1000,1100,'[]',1,1000)")
        self.ask("Remember to read")
        self.assertEqual(project_jobs.job(1)["created"], "")
        self.assertTrue(project_jobs.job(2)["created"])
        self.assertIn("old job", self.ask("/jobs"))

    def test_grammar_and_clock(self):
        now = datetime(2026, 1, 2, 13, 0)
        for phrase, expected in [
            ("Remind me to read at 8 pm", "2026-01-02T20:00:00"),
            ("Jarvis, remind me in ten minutes to read", "2026-01-02T13:10:00"),
            ("ذكرني بعد عشر دقايق أدرس", "2026-01-02T13:10:00"),
            ("ذكرني بكرا الساعة ٨ الصبح أدرس", "2026-01-03T08:00:00"),
            ("At midnight remind me to read", "2026-01-03T00:00:00"),
            ("Remind me to read tomorrow at 12 pm", "2026-01-03T12:00:00"),
        ]:
            with self.subTest(phrase=phrase):
                self.assertEqual(task_request(phrase, now)["when"], expected)
        self.assertIn("error", task_request("Remind me at 28:99 to read", now))
        self.assertIn("error", task_request("Remind me today at 6 am to read", now))
        self.assertIn("error", prompt_request("At 5 am today open Chrome", now))
        self.assertEqual(prompt_request("At 12 am ask Chat GPT: Say Hello!", now)["prompt"], "Say Hello!")
        self.assertEqual(direct_phrase("remind me daily to review Gmail at 18:00"), "/mail-cleanup daily 18:00")
        self.assertIsNone(direct_phrase("Don't schedule a task"))
