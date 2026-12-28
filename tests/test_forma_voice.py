"""Exercise speech through the real editor and planner with an in-memory Forma server."""

import asyncio
import shutil
import unittest
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from core import forma, forma_editor
from core import forma_voice as voice
from core.text_assistant import TextAssistant, direct_phrase

EXAMPLE = "Jarvis, I drank 500 ml of water."
STAMP = "2025-03-04T15:30:00+00:00"


class Commands(unittest.TestCase):
    def test_completed_questions(self):
        for text in (
            "Can you check what I have done today on my Forma schedule?",
            "Jervis, can you check what I have done today in my former schedule?",
            "What they have done today like my schedule.",
            "Hey Jervis, what activities have I finished on my schedule so far today?",
            "Check my Forma schedule and tell me what I've done so far.",
            "What's been checked off on my schedule today?",
            "Can I check what I have done? Today in in my former schedule.",
            "Could you please check what I've finished so far today on on my Formar schedule?",
            "Jarvis, check my Forma schedule and tell me what I've completed today.",
            "Can you check what I have done on my schedule today?",
            "Jarvis, what i have done on froma scadule today",
            "what have i done on my forma schudule today?",
            "What I have done in former schedule my former schedule today.",
            "Tell me what I've completed today on Forma",
            "شو خلصت اليوم على فورما؟",
        ):
            self.assertEqual(voice.parse(text), voice.Request("agenda", "completed"), text)
        self.assertIsNone(voice.parse("yes"))
        self.assertIsNone(voice.parse("Tell Jim what I've done on Forma today"))
        for text in (
            "Ask Jim if he can check what I've done on Forma today",
            "Can you check what I have done yesterday on Forma?",
            "Can I check off dinner on Forma?",
            "Can you check my messages about what I've done on Forma today?",
            "What have I done today?",
            "What have they finished on their schedule today?",
            "What have I not done today on my schedule?",
            "What do I have to do on my schedule today?",
        ):
            self.assertIsNone(voice.parse(text), text)

    def test_completion_phrases(self):
        for text in (
            "Jarvis, I finished studying",
            "I've just finished studying. What's next?",
            "Mark studying as done on Froma",
            "I'm done studying",
        ):
            self.assertEqual(voice.parse(text), voice.Request("complete", "studying"))
            self.assertTrue(direct_phrase(text).startswith("/forma voice "))
        for text in (
            "جارفيس، خلصت الدراسة",
            "I completed my workout",
            "I finished studying Physics",
            "Mark my first study session as done",
            "Tick off dinner",
            "Mark reading as done in Forma",
        ):
            self.assertEqual(voice.parse(text).action, "complete", text)
        for text in (
            "Tell her I finished studying",
            "I didn't finish studying",
            "I finished studying?",
            "When I finish studying",
            "Did I finish studying?",
            "I finished studying yesterday",
            "I finished task 2",
            "Mark task 3 as done",
            "Remind me to finish studying",
        ):
            self.assertIsNone(voice.parse(text), text)

    def test_study_selection_uses_time_not_first_unchecked(self):
        now = datetime(2026, 1, 1, 15)
        first = {"id": "day/study1/13:00", "at": "2026-01-01 13:00", "name": "Revision · Maths", "done": True}
        second = {"id": "day/study2/16:00", "at": "2026-01-01 16:00", "name": "Revision · Physics"}
        events = [first, second]
        self.assertIs(voice._finished_event("studying", events, now), first)
        self.assertIs(voice._finished_event("studying", events, now.replace(hour=18)), second)
        self.assertIs(voice._finished_event("studying physics", events, now), second)
        self.assertIs(voice._finished_event("second study session", events, now), second)
        self.assertIn("Which study", voice._finished_event("studying", events, now.replace(hour=8)))
        self.assertIn(
            "Which study", voice._finished_event("studying", [first, dict(second, at=first["at"])], now)
        )

    def test_spoken_agenda_is_separate_from_display_and_edits(self):
        for text, mode in [
            ("Jarvis, tell me my Forma schedule", "full"),
            ("Joves, read my Froma schedule out loud", "full"),
            ("what should I do next?", "next"),
            ("tell me my Forma schedule and what I should do next without opening Holo Screen", "both"),
            ("what's my next activity on Forma?", "next"),
            ("what's left today?", "today"),
            ("Read my schedule for tomorrow", "tomorrow"),
            ("جارفيس، شو عندي اليوم على فورما؟", "today"),
            ("شو عندي بكرا على فورما؟", "tomorrow"),
        ]:
            self.assertEqual(voice.parse(text), voice.Request("agenda", mode), text)
            self.assertTrue(direct_phrase(text).startswith("/forma "))
        for text in [
            "Tell Jim what's next on Forma",
            "show me my Forma schedule",
            "What's next in this video?",
            "What do I have tomorrow?",
            "شو عندي بكرا؟",
        ]:
            self.assertIsNone(voice.parse(text))

    def test_water_total_and_tracker_routes(self):
        for text in (
            "Joves, how much water did I drink today?",
            "Can you tell me how much water I drank today?",
            "What's my water intake so far today?",
            "How much water have I had today, Jarvis?",
            "جارفيس، قديش شربت مي اليوم؟",
        ):
            self.assertEqual(voice.parse(text), voice.Request("total"), text)
            self.assertTrue(direct_phrase(text).startswith("/forma voice "))
        for text in (
            "Open Forma on Holo Screen and see what I drink today",
            "Open the water tracker",
            "Yeah, open the water trucking and see how much and tell me.",
        ):
            self.assertEqual(direct_phrase(text), "/holoscreen forma water", text)
        for text in (
            "How much water should I drink today?",
            "How much water did I drink yesterday?",
            "Message Jim how much water did I drink today?",
        ):
            self.assertIsNone(voice.parse(text))

    def test_water_speech(self):
        for text in [
            EXAMPLE,
            "I drank half a litre of water",
            "Jarvis I drank 500 ml of water today",
            "Log 0.5 liters of water on Froma",
            "I've just drunk five hundred millilitres of water",
            "add 500ml to Forma",
            "جارفيس، شربت ٥٠٠ مل مي",
            "شربت نص لتر مي",
            "Jarvis. I drank 500 m l of water.",
        ]:
            with self.subTest(text=text):
                self.assertEqual(voice.parse(text), voice.Request("water", ml=500))
                self.assertTrue(direct_phrase(text).startswith("/forma voice "))
        self.assertEqual(voice.parse("I drank two hundred and fifty ml of water").ml, 250)

    def test_no_implicit_write(self):
        for text in [
            "I drank 500 ml of coffee",
            "Tell Jim I drank 500 ml of water",
            "I didn't drink 500 ml of water",
            "If I drank 500 ml of water",
            "Did I drink 500 ml of water?",
            "I drank 500 ml of water?",
            "Remind me to drink 500 ml of water",
            "I drank 500 ml of water yesterday",
            "Show me my Froma schedule",
            "Move the window to screen two",
            "Set my alarm for 7 am",
            "add an email at 4 pm",
            "don't move my gym to 4 pm",
            "I drank 500ml of water and 300ml of water",
        ]:
            with self.subTest(text=text):
                self.assertNotIn(getattr(voice.parse(text), "action", None), {"water", "move", "add"})
        for text in [
            "I drank water",
            "I drank 500 water",
            "I drank 6 litres of water",
            "move my gym to six",
            "move my gym to 25:15",
            "I drank -200 ml of water",
            "move my Forma workout to 5 pm daily",
        ]:
            self.assertEqual(voice.parse(text).action, "help", text)

    def test_schedule_phrasing(self):
        for text in [
            "move my gym tomorrow to six thirty PM",
            "move my gym to 18:30 tomorrow",
            "Jarvis, change my Forma gym to 6:30 p. m. tomorrow",
        ]:
            self.assertEqual(voice.parse(text), voice.Request("move", "gym", "18:30", True))
        self.assertEqual(voice.parse("غير الجيم بكرا الساعة ٦ مساء").clock, "18:00")
        self.assertEqual(
            voice.parse("add Physics at 7 am to my Forma schedule"), voice.Request("add", "Physics", "07:00")
        )


class AccountTests(unittest.TestCase):
    def setUp(self):
        self.day = date.today().isoformat()
        self.session = {
            "server": "https://example.invalid",
            "uid": "owner",
            "expires": 10**11,
            "access": "mock",
        }
        self.profile = {"updated_at": STAMP, "settings": {"ar": False, "theme": "mint", "school": "School"}}
        self.logs = []
        self.sessions = []
        self.enterContext(patch.dict(voice._recent, clear=True))
        self.enterContext(patch.dict(voice._last_water, clear=True))
        self.enterContext(patch.object(forma, "project", return_value=(self.session["server"], "mock")))
        self.read = self.enterContext(
            patch.object(forma, "read", return_value=(1, {"session": self.session}))
        )
        self.write = self.enterContext(patch.object(forma, "write"))
        self.http = self.enterContext(
            patch.object(forma_editor.requests, "Session")
        ).return_value.__enter__.return_value

        def load(url, **kwargs):
            rows = {
                "user_profiles": [self.profile],
                "daily_logs": self.logs,
                "workout_sessions": self.sessions,
            }
            response = Mock()
            response.status_code = 200
            response.json.return_value = rows[url.rsplit("/", 1)[1]]
            if kwargs["params"]["select"] == "water_ml,water:details->water":
                response.json.return_value = [
                    {"water_ml": row["water_ml"], "water": row["details"]["water"]} for row in self.logs
                ]
            return response

        self.http.get.side_effect = load
        self.http.request.return_value.status_code = 200
        self.http.request.return_value.json.return_value = [{"updated_at": STAMP}]

    def test_live_completed_study_and_next_activity(self):
        self.logs.append(
            {
                "date": self.day,
                "updated_at": STAMP,
                "completed_blocks": {"breakfast": True},
                "details": {"water": [250], "meals": [{"name": "Soup"}]},
                "water_ml": 250,
            }
        )
        events = [
            {"id": self.day + "/study1/00:00", "at": self.day + " 00:00", "name": "Revision · Maths"},
            {"id": self.day + "/dinner/23:59", "at": self.day + " 23:59", "name": "Dinner"},
        ]
        with patch.object(forma, "render", return_value=events):
            live = self.live_turn(["Joves, I finished", " studying."], "Checking Forma.")
        self.http.request.assert_called_once()
        call = self.http.request.call_args
        self.assertEqual(call.args[0], "PATCH")
        self.assertEqual(call.kwargs["params"]["updated_at"], "eq." + STAMP)
        self.assertEqual(call.kwargs["json"]["completed_blocks"], {"breakfast": True, "study1": True})
        self.assertEqual(set(call.kwargs["json"]), {"updated_at", "completed_blocks"})
        spoken = live._speak_local.call_args.args[0]
        self.assertIn("Maths done", spoken)
        self.assertIn("Dinner", spoken)
        live.ui.control_holo_screen.assert_not_called()
        live.ui.refresh_forma.assert_called_once()
        events[0]["done"] = True
        with patch.object(forma, "render", return_value=events):
            self.assertIn("already done", voice.execute("I finished studying"))
        self.http.request.assert_called_once()

    @unittest.skipUnless(shutil.which("node"), "Node is required for the Forma timeline")
    def test_real_plan_checks_custom_activity_and_preserves_water(self):
        self.profile["settings"]["scheduleChanges"] = [
            {
                "from": self.day,
                "repeat": "once",
                "blocks": {"custom-abc": {"name": "Read a book", "time": "10:00"}},
            }
        ]
        self.assertIn("Read a book done", voice.execute("Mark read a book as done on Forma"))
        call = self.http.request.call_args
        self.assertEqual(call.args[0], "POST")
        body = call.kwargs["json"]
        self.assertEqual(body["completed_blocks"], {"custom-abc": True})
        self.assertEqual(body["details"]["water"], [])
        self.logs.append(dict(body, updated_at=STAMP))
        self.assertIn("already done", voice.execute("Mark read a book as done on Forma"))
        self.http.request.assert_called_once()

    def test_habit_completion_preserves_day_details(self):
        self.profile["settings"]["habits"] = [{"id": "h1", "amount": 20, "unit": "pages"}]
        details = {"water": [350], "habits": {"h2": True}, "amounts": {"h2": 10}}
        self.logs.append({"date": self.day, "updated_at": STAMP, "details": details, "water_ml": 350})
        event = {"id": self.day + "/habit-h1/11:00", "at": self.day + " 11:00", "name": "Reading"}
        with patch.object(forma, "render", return_value=[event]):
            self.assertIn("Reading done", voice.execute("Mark reading as done on Forma"))
        changed = self.http.request.call_args.kwargs["json"]["details"]
        self.assertEqual(
            changed, {"water": [350], "habits": {"h1": True, "h2": True}, "amounts": {"h1": 20, "h2": 10}}
        )

    def test_gym_completion_and_conflict(self):
        self.sessions.append(
            {
                "date": self.day,
                "updated_at": STAMP,
                "exercises_json": {"weights": {"lift": 20}, "timer": {"end": 1}, "active": True},
            }
        )
        event = {"id": self.day + "/training/10:00", "at": self.day + " 10:00", "name": "Gym"}
        with patch.object(forma, "render", return_value=[event]):
            self.assertIn("Gym done", voice.execute("I finished my workout"))
            workout, log = self.http.request.call_args_list
            self.assertTrue(workout.args[1].endswith("workout_sessions"))
            data = workout.kwargs["json"]
            self.assertTrue(data["completed_at"])
            self.assertNotIn("timer", data["exercises_json"])
            self.assertEqual(data["exercises_json"]["weights"], {"lift": 20})
            self.assertTrue(log.kwargs["json"]["workout_done"])
            self.http.request.return_value.json.return_value = []
            self.assertIn("couldn't confirm", voice.execute("I finished my workout"))

    def test_local_voice_insert_and_echo(self):
        assistant = TextAssistant.__new__(TextAssistant)
        assistant.player = Mock(holo_active=True)
        self.assertIn("Logged 500", assistant.reply(EXAMPLE, spoken=True))
        self.assertIn("skipped", voice.execute("log half a litre of water"))
        self.assertEqual(self.http.request.call_count, 1)
        call = self.http.request.call_args
        self.assertEqual(call.args[0], "POST")
        self.assertEqual(call.kwargs["json"]["date"], self.day)
        self.assertEqual(call.kwargs["json"]["user_id"], "owner")
        self.assertEqual(call.kwargs["json"]["details"], {"subjects": {}, "meals": [], "water": [500]})
        self.assertEqual(self.write.call_args.args[0]["attempt"], 0)
        self.assertEqual(self.http.get.call_args_list[1].kwargs["params"]["date"], "eq." + self.day)
        self.assertEqual(self.http.get.call_count, 2)
        self.assertEqual(self.http.get.call_args_list[0].kwargs["params"]["select"], "updated_at")

    def test_undo_only_own_last_entry(self):
        undo = "Jarvis, undo my last water entry."
        self.assertIn("couldn't verify", voice.execute(undo))
        self.assertIn("Logged", voice.execute(EXAMPLE))
        self.logs.append(
            {"updated_at": STAMP, "date": self.day, "details": {"water": [500]}, "water_ml": 500}
        )
        self.assertIn("Undid 500", voice.execute(undo))
        self.assertEqual(self.http.request.call_args.kwargs["json"]["water_ml"], 0)
        self.assertIn("couldn't verify", voice.execute(undo))
        self.assertIn("Logged", voice.execute(EXAMPLE))
        self.logs[0].update(updated_at="2026-05-04T00:00:00Z", details={"water": [500, 500]}, water_ml=1000)
        self.assertIn("couldn't verify", voice.execute(undo))
        self.assertEqual(self.http.request.call_count, 3)

    def test_add_preserves_food_and_concurrent_fields(self):
        details = {"water": [250], "meals": [{"name": "Toast"}], "custom": True}
        self.logs.append({"updated_at": STAMP, "date": self.day, "details": details, "water_ml": 250})
        self.assertIn("250", voice.execute("how much water have I drunk today?"))
        self.http.request.assert_not_called()
        self.assertIn("750", voice.execute(EXAMPLE))
        call = self.http.request.call_args
        self.assertEqual(call.args[0], "PATCH")
        self.assertEqual(call.kwargs["params"]["updated_at"], "eq." + STAMP)
        body = call.kwargs["json"]
        self.assertEqual(body["details"], {**details, "water": [250, 500]})
        self.assertEqual(body["water_ml"], 750)
        self.assertEqual(set(body), {"water_ml", "details", "updated_at"})

    @unittest.skipUnless(shutil.which("node"), "Node is required for the Forma timeline")
    def test_moves_adds_and_disambiguates(self):
        self.profile["settings"]["scheduleChanges"] = [
            {
                "repeat": "daily",
                "from": "2020-01-01",
                "blocks": {"training": {"time": "16:15", "name": "Weights"}},
            }
        ]
        self.assertIn("Which study", voice.execute("move my study session to 7 pm"))
        self.http.request.assert_not_called()
        self.assertIn("Weights", voice.execute("move my gym to 6 pm tomorrow"))
        body = self.http.request.call_args.kwargs["json"]
        self.assertEqual(set(body), {"settings", "updated_at"})
        settings = body["settings"]
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        self.assertEqual(settings["theme"], "mint")
        self.assertEqual(
            settings["scheduleChanges"][-1],
            {"from": tomorrow, "repeat": "once", "blocks": {"training": {"time": "18:00"}}},
        )
        self.assertEqual(len(settings["scheduleChanges"]), 2)
        self.assertIn("Saved", voice.execute("add Physics revision to my Forma schedule at 5:45 pm"))
        settings = self.http.request.call_args.kwargs["json"]["settings"]
        events = voice._timeline(settings, self.day, {"daily_logs": [], "workout_sessions": []})
        self.assertTrue(any(e["name"] == "Physics revision" and e["at"].endswith("17:45") for e in events))

    def test_conflicts_and_missing_link(self):
        self.http.request.return_value.json.return_value = []
        self.assertIn("didn't overwrite", voice.execute(EXAMPLE))
        self.http.request.side_effect = TimeoutError("private info")
        self.assertIn("couldn't confirm", voice.execute(EXAMPLE))
        self.assertEqual(self.http.request.call_count, 2)
        self.read.return_value = (2, {})
        self.assertIn("/forma connect", voice.execute(EXAMPLE))
        self.write.assert_not_called()

    def test_local_panel_reads_water_once(self):
        assistant = TextAssistant.__new__(TextAssistant)
        assistant.player = Mock(holo_active=False)
        assistant.registry = Mock()
        assistant.registry.run.return_value = "Opening Forma in Holo Screen."
        answer = assistant.reply("Open Forma on Holo Screen and see what I drink today", spoken=True)
        self.assertIn("0 millilitres", answer)
        self.assertEqual(assistant.registry.run.call_args.args[1]["target"], "forma water")
        self.http.get.assert_called_once()
        self.http.request.assert_not_called()

    def test_water_read_failure_is_spoken(self):
        self.http.get.side_effect = TimeoutError("secret")
        live = self.live_turn(["Water total"])
        self.assertIn("couldn't reach", live._speak_local.call_args.args[0])
        self.http.request.assert_not_called()

    def test_live_misheard_wake_word(self):
        self.logs.append({"water_ml": 750, "details": {"water": [250, 500]}})
        live = self.live_turn(["joves", " How much water did I drink today?"], "Checking Forma.")
        self.http.get.assert_called_once()
        params = self.http.get.call_args.kwargs["params"]
        self.assertEqual(
            params,
            {"date": "eq." + self.day, "user_id": "eq.owner", "select": "water_ml,water:details->water"},
        )
        self.http.request.assert_not_called()
        live._speak_local.assert_called_once_with("Forma shows 750 millilitres of water today.")
        live.ui.refresh_forma.assert_not_called()
        live.ui.control_holo_screen.assert_not_called()

    def test_live_tracker_without_vision(self):
        live = self.live_turn(["Open Forma on Holo Screen", " and see what I drink today."])
        live.ui.control_holo_screen.assert_called_once_with("forma water")
        live._speak_local.assert_called_once_with("Forma shows 0 millilitres of water today.")
        self.http.request.assert_not_called()

    def test_unknown_command_does_not_leave_a_pending_check(self):
        live = self.live_turn(["Check fra ma"], "Checking Forma.")
        self.assertIn("missed", live._speak_local.call_args.args[0])
        self.assertNotIn("water", live._speak_local.call_args.args[0].lower())
        self.http.get.assert_not_called()
        self.http.request.assert_not_called()

    def test_live_complete_transcript_only(self):
        live = self.live_turn(["Jarvis, I drank 5", "00 ml of water."])
        self.assertEqual(self.http.request.call_count, 1)
        self.assertIn("Logged 500", live._speak_local.call_args.args[0])
        live.ui.refresh_forma.assert_called_once()
        live.ui.control_holo_screen.assert_not_called()
        live._session_log.append.assert_not_called()

    def test_agenda_prevents_early_model_panel_and_still_speaks(self):
        with patch("core.forma_agenda.answer", return_value="Next up is Gym at 6 PM.") as read:
            live = self.live_turn(["Joves, what should I", " do next?"], "Checking Forma.", early_panel=True)
        read.assert_called_once_with("next")
        live._speak_local.assert_called_once_with("Next up is Gym at 6 PM.")
        live.ui.control_holo_screen.assert_not_called()
        live._execute_tool.assert_not_called()
        live.ui.refresh_forma.assert_not_called()
        live.ui.visual_briefs.present.assert_not_called()
        live._session_log.append.assert_not_called()
        self.http.request.assert_not_called()

    def test_explicit_panel_still_opens_once(self):
        live = self.live_turn(["Show me my", " Forma schedule"], early_panel=True)
        live.ui.control_holo_screen.assert_called_once_with("forma schedule")
        live._speak_local.assert_not_called()

    def test_live_history_with_transcription_errors(self):
        for chunks in (
            ["Jervis, can you check what I have", " done today in my former schedule?"],
            ["What they have done today", " like my schedule."],
            ["Can you check what I've", " done today?"],
            ["What have I fin", "ished today on fra ma?"],
            ["Can I check what I have done?", " Today in in my former schedule."],
            ["Can you check what I have done today on my For", "ma schedule?"],
        ):
            with (
                self.subTest(chunks=chunks),
                patch("core.forma_agenda.answer", return_value="Two activities done.") as answer,
            ):
                live = self.live_turn(chunks, "Checking Forma.")
                answer.assert_called_once_with("completed")
                live._speak_local.assert_called_once_with("Two activities done.")
                live.ui.control_holo_screen.assert_not_called()
                self.http.request.assert_not_called()

    def test_checking_forma_does_not_guess_actions_or_unrelated_history(self):
        for text in (
            "What have I done yesterday?",
            "Message Sam what I've finished today",
            "I haven't finished studying",
            "What has Sam finished today?",
            "Add some water for me",
        ):
            with self.subTest(text=text), patch("core.forma_agenda.answer") as answer:
                live = self.live_turn([text], "Checking Forma.")
                answer.assert_not_called()
                self.http.request.assert_not_called()
                live.ui.refresh_forma.assert_not_called()

    def test_live_spoken_history_and_checkin(self):
        with patch(
            "core.forma_agenda.answer", return_value="You've completed 1 activity on Forma today. Gym."
        ) as answer:
            live = self.live_turn(["what i have done on froma", " scadule today"], "Checking Forma.")
        answer.assert_called_once_with("completed")
        live._speak_local.assert_called_once_with("You've completed 1 activity on Forma today. Gym.")
        live.ui.control_holo_screen.assert_not_called()
        first = {"id": self.day + "/study1/10:00", "at": self.day + " 10:00", "name": "Biology"}
        later = {"id": self.day + "/study2/11:00", "at": self.day + " 11:00", "name": "Physics"}
        question = voice.Question.asked({"session": self.session}, first)
        live = self.live_turn(["Not yet."], pending=question)
        self.assertIn("unchecked", live._speak_local.call_args.args[0])
        self.http.request.assert_not_called()
        with patch.object(forma, "render", return_value=[first, later]):
            live = self.live_turn(["Jarvis, yes."], pending=question)
        self.assertIsNone(live._forma_question)
        self.assertIn("Biology done", live._speak_local.call_args.args[0])
        self.assertEqual(self.http.request.call_args.kwargs["json"]["completed_blocks"], {"study1": True})

    def test_expired_or_changed_question_cannot_complete_another_activity(self):
        event = {"id": self.day + "/study1/10:00", "at": self.day + " 10:00", "name": "Biology"}
        q = voice.Question.asked({"session": self.session}, event)
        self.assertIsNone(q.reply("yes tell him I finished"))
        with patch.object(forma, "render", return_value=[dict(event, name="History")]):
            self.assertIn("changed", voice.execute(q.reply("yes")))
        other = voice.Question.asked({"session": dict(self.session, uid="other")}, event)
        self.assertIn("no longer active", voice.execute(other.reply("yes")))
        with patch("time.monotonic", return_value=q.expires + 1):
            self.assertIsNone(q.reply("yes"))
        self.http.request.assert_not_called()

    def test_local_whisper_second_pass_is_read_only(self):
        self.assertEqual(voice.recovered_lookup("How much water did I drink today?"), voice.Request("total"))
        self.assertIsNone(voice.recovered_lookup("I finished studying"))
        self.assertIsNone(voice.recovered_lookup("Add gym at 5 pm on Forma"))
        with patch("core.forma_agenda.answer", return_value="Two activities done.") as answer:
            live = self.live_turn(["Check fra ma"], "Checking Forma.", retry="What have I done today?")
            answer.assert_called_once_with("completed")
            live._speak_local.assert_called_once_with("Two activities done.")
            live._transcribe_local.assert_called_once()
            self.assertTrue(live._transcribe_local.call_args.kwargs["cached_only"])
            live.ui.control_holo_screen.assert_not_called()
        for retry in ("Mark studying done", "I drank 500 ml", "Undo my last drink", RuntimeError()):
            live = self.live_turn(["Check fra ma"], "Checking Forma.", retry=retry)
            self.assertIn("missed", live._speak_local.call_args.args[0])
            live.ui.refresh_forma.assert_not_called()
        with patch("core.forma_agenda.answer", return_value="Two activities done."):
            live = self.live_turn(["What have I done on Forma?"], "Checking Forma.", retry="Water total")
        live._transcribe_local.assert_not_called()
        live = self.live_turn(["Tell me a joke"], "Sure", retry="Water total")
        live._transcribe_local.assert_not_called()
        self.http.request.assert_not_called()

    def test_new_speech_cancels_slow_retry(self):
        from main import JarvisLive

        live = Mock(_last_user_speech=1, _awake=True, _phone_active=False, _interrupted=False)
        live.ui.muted = False

        def interrupted(*args, **kwargs):
            live._last_user_speech = 2
            return "What have I done today?"

        live._transcribe_local.side_effect = interrupted
        with (
            patch("core.whatsapp_attendant.call_active", return_value=False),
            patch.object(voice, "execute") as run,
        ):
            asyncio.run(JarvisLive._forma_voice_receipt(live, "", 1, b"\x00\x18" * 16000))
            live._transcribe_local.assert_called_once()
            run.assert_not_called()
            live._speak_local.assert_not_called()

    def live_turn(self, chunks, reply="", early_panel=False, pending=None, retry=None):
        from main import JarvisLive
        from core.speech_input import TurnAudio

        live = Mock(
            _dashboard=None,
            _interrupted=False,
            _vision_close_pending=False,
            _turn_done_event=None,
            _awake=True,
            _is_speaking=False,
            _phone_active=False,
        )
        live.ui.muted = False
        live._mic_turn = TurnAudio()
        if retry is not None:
            live._mic_turn.append(b"\x00\x18" * 16000)
            if isinstance(retry, Exception):
                live._transcribe_local.side_effect = retry
            else:
                live._transcribe_local.return_value = retry
        live._forma_question = pending
        live._text_lock = asyncio.Lock()
        live._screen_watch.active.return_value = False
        live._stop_screen_requested.return_value = False
        live._tail_active.return_value = False
        live._forma_voice_receipt = JarvisLive._forma_voice_receipt.__get__(live)
        live.session.send_tool_response = AsyncMock()
        live._flush_pending_vision = AsyncMock()

        async def receive():
            for index, chunk in enumerate(chunks):
                last = index == len(chunks) - 1
                sc = SimpleNamespace(
                    output_transcription=SimpleNamespace(text=reply) if last and reply else None,
                    input_transcription=SimpleNamespace(text=chunk, finished=last),
                    turn_complete=last,
                )
                yield SimpleNamespace(data=None, tool_call=None, server_content=sc)
                if early_panel and not index:
                    call = SimpleNamespace(
                        id="1", name="device_hub", args={"action": "holo_screen", "target": "forma schedule"}
                    )
                    yield SimpleNamespace(
                        data=None, tool_call=SimpleNamespace(function_calls=[call]), server_content=None
                    )
            await asyncio.gather(*(t for t in asyncio.all_tasks() if t != asyncio.current_task()))
            raise asyncio.CancelledError

        live.session.receive = receive
        with (
            patch("core.desktop_screen.desktop_unlocked", return_value=True),
            patch("core.whatsapp_attendant.call_active", return_value=False),
            patch("main.live_memory.finish", return_value=None),
            self.assertRaises(asyncio.CancelledError),
        ):
            asyncio.run(JarvisLive._receive_audio(live))
        return live
