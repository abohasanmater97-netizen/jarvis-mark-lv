"""No live browser windows, radio changes, or playback during tests."""
import asyncio
import json
import tempfile
import unittest
from enum import Enum
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock, patch

from actions import browser_shortcut, media_control, windows_radio
from core import browser_shortcuts as sites, confirm, windows_sources
from core.action_loader import ActionRegistry, _validate
from core.text_assistant import TextAssistant, direct_phrase


class Shortcuts(unittest.TestCase):
    def setUp(self):
        modules = (browser_shortcut, windows_radio, media_control)
        records = {m.TOOL["name"]: _validate(m, m.__file__) for m in modules}
        self.assertTrue(all(r.valid for r in records.values()))
        registry = ActionRegistry(records, self.fail)
        with patch("core.text_assistant._local_model", return_value=False):
            self.assistant = TextAssistant(registry, Mock())

    def command(self, phrase):
        return self.assistant.command(direct_phrase(phrase) or phrase)

    def test_routing(self):
        for phrase, expected in (
            ("Jarvis, what's playing?", "/media status"),
            ("Pause music", "/media pause"), ("الأغنية التالية", "/media next"),
            ("Pause videos", "/briefing pause"), ("Is Bluetooth off?", "/radio bluetooth"),
            ("turn Wi-Fi off", "/radio wifi off"), ("شغل البلوتوث", "/radio bluetooth on"),
            ("حالة الواي فاي", "/radio wifi"), ("open my school Chrome profile", "/chrome school"),
            ("List Chrome profiles", "/chrome"), ("ابحث في أمازون عن سماعة", "/site amazon سماعة"),
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(direct_phrase(phrase), expected)
        self.assertIsNone(sites.shortcut_command("open Instagram and send a message"))

    def test_profile_discovery_and_privacy(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("Default", "Profile 1", "Profile other"):
                (root / name).mkdir()
            info = {"Default": {"name": "Alex", "user_name": "a@example.org"},
                    "Profile 48": {"name": "Old"}}
            (root / "Local State").write_text(json.dumps({"profile": {"info_cache": info}}))
            (root / "Profile 1" / "Preferences").write_text(json.dumps({
                "profile": {"name": "Alex"}, "account_info": [{"email": "b@example.org"}]}))
            profiles = sites.chrome_profiles(root)
        self.assertEqual(len(profiles), 2)
        self.assertEqual(sites.resolve_profile("B@example.org", profiles, {}), "Profile 1")
        self.assertEqual(sites.resolve_profile("school", profiles, {
            "school_chrome_profile": "Default", "school_email": "b@example.org"}), "Profile 1")
        for name in ("Alex", "Al", "Old", "../Default", "school", ""):
            with self.assertRaises(ValueError):
                sites.resolve_profile(name, profiles, {})
        with patch.object(sites, "chrome_profiles", return_value=profiles):
            result = self.command("/chrome")
            self.assertNotIn("example.org", result + str(self.assistant.player.show_content.call_args))

    @patch("actions.browser_shortcut.webbrowser.open")
    @patch("core.windows_sources.open_in_profile", return_value=True)
    @patch("core.personal_brief.settings", return_value={"school_chrome_profile": "Profile 1"})
    @patch.object(sites, "chrome_profiles", return_value=[{"dir": "Profile 1", "email": "", "name": "Sam"}])
    def test_correct_profile_or_fail_closed(self, profiles, settings, launch, default):
        for phrase in ("Open Drive in my school profile", "افتح جوجل درايف بحساب المدرسة"):
            self.command(phrase)
            launch.assert_called_with(sites.SITES["drive"], "Profile 1", require_profile=True, app_window=False)
        self.assertIn("No unique", self.command("/site gmail in profile Unknown"))
        self.assertEqual(launch.call_count, 2)
        default.assert_not_called()

    @patch("core.windows_sources.subprocess.Popen")
    @patch("pathlib.Path.is_file", return_value=True)
    def test_profile_launch_preserves_app_mode(self, exists, popen):
        with patch.dict("os.environ", {"ProgramFiles": "Apps"}):
            for app, suffix in [(False, "https://github.com/"), (True, "--app=https://github.com/")]:
                windows_sources.open_in_profile("https://github.com/", "Default", app_window=app)
                self.assertEqual(popen.call_args.args[0][1:], ["--profile-directory=Default", suffix])

    @patch("actions.browser_shortcut.webbrowser.open", return_value=True)
    def test_direct_pages_and_escaped_search(self, launch):
        for phrase, url in (
            ("Open Instagram DMs", "https://www.instagram.com/direct/inbox/"),
            ("Open Facebook Marketplace", "https://www.facebook.com/marketplace/"),
            ("Open Instagram profile @demo", "https://www.instagram.com/demo/"),
            ("Search Amazon for A&B + USB", "https://www.amazon.co.uk/s?k=A%26B+%2B+USB"),
            ("Search GitHub for 3D PCB", "https://github.com/search?type=repositories&q=3D+PCB"),
        ):
            self.command(phrase)
            launch.assert_called_with(url, new=2)
        launch.reset_mock()
        self.command("/site instagram profile ../inbox")
        self.command("/site file:///local")
        launch.assert_not_called()

    @patch.object(windows_radio.sys, "platform", "win32")
    @patch.object(windows_radio, "_execute", return_value="Wi-Fi: on.")
    def test_status_and_confirm_before_change(self, execute):
        with patch.object(confirm, "_show_cb", Mock()), patch.object(confirm, "_pending", None):
            self.assertEqual(self.command("Is WiFi on?"), "Wi-Fi: on.")
            execute.assert_called_once_with("wifi", "status")
            execute.reset_mock()
            self.assertIn("CONFIRMATION_PENDING", self.command("Turn off Bluetooth"))
            self.assertIn("existing confirmation", self.command("Switch on WiFi"))
            confirm.resolve(False)
            execute.assert_not_called()
            self.command("/radio wifi off")
            confirm._pending.run()
            execute.assert_called_once_with("wifi", "off")

    def test_radio_result_and_access(self):
        states = Enum("State", "ON OFF")
        api = NS(RadioState=states, RadioKind=NS(WI_FI=1), RadioAccessStatus=NS(ALLOWED=1),
                 Radio=NS(request_access_async=AsyncMock(return_value=0)))
        radio = NS(kind=1, state=states.ON, set_state_async=AsyncMock())
        def apply(state):
            return asyncio.run(windows_radio._apply([radio], "wifi", state, api))
        self.assertIn("already", apply("on"))
        self.assertIn("denied", apply("off"))
        radio.set_state_async.assert_not_awaited()
        api.Radio.request_access_async.return_value = 1
        def switch(state):
            radio.state = state
            return 1
        radio.set_state_async.side_effect = switch
        self.assertIn("is off", apply("off"))

    def test_playback_is_explicit(self):
        player = Mock()
        player.get_playback_info.return_value.playback_status.name = "PAUSED"
        player.try_get_media_properties_async = AsyncMock(return_value=NS(title="Song", artist="Artist"))
        player.try_play_async = AsyncMock(return_value=True)
        def act(action):
            return asyncio.run(media_control._session_action(player, action))
        self.assertEqual(act("status"), "Paused: Song — Artist")
        self.assertEqual(act("pause"), "Already paused.")
        player.try_pause_async.assert_not_called()
        self.assertIn("accepted", act("play"))
        player.try_play_async.assert_awaited_once()
