"""Loopback test for the phone UI. Never run a desktop command or use the owner's pairing records."""

import asyncio
import os
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from core.input_commands import input_request
from dashboard import deck_status


class DeckKeys(unittest.TestCase):
    def test_private_page_mapping(self):
        for name, expected in [
            ("Code.EXE", "Work"),
            ("spotify.exe", "Media"),
            ("explorer.exe", "Laptop"),
            ("PhoneExperienceHost.exe", "Devices"),
            ("unrecognized.exe", None),
        ]:
            self.assertEqual(deck_status.page_for(name), expected)
        sample = deck_status.DeckStatus()
        with patch.object(deck_status, "foreground_page", return_value="Work") as foreground:
            self.assertIsNone(sample.sample()["page"])
            foreground.assert_not_called()
            self.assertEqual(sample.sample(True)["page"], "Work")
            foreground.assert_called_once()

    def test_overrides_are_per_phone_and_private(self):
        sample = deck_status.DeckStatus()
        with patch.object(deck_status, "foreground_app", return_value="SpOtIfY.EXE") as active:
            self.assertIsNone(sample.sample(False, {"spotify": 0})["page"])
            active.assert_not_called()
            data = sample.sample(True, {"spotify": 0})
            self.assertEqual(data["page"], 0)
            self.assertNotIn("spotify", str(data).lower())
            self.assertEqual(sample.sample(True)["page"], "Media")
            active.return_value = None
            self.assertIsNone(sample.sample(True, {"spotify": 0})["page"])
        for invalid in [None, [], "c:/games/demo.exe", ".exe", "a\nb", "a" * 256]:
            self.assertFalse(deck_status.app_key(invalid))

    def test_media_commands(self):
        for name in ("volume up", "volume down", "volume mute", "play pause"):
            self.assertEqual(
                input_request("press " + name), {"action": "press", "key": name.replace(" ", "")}
            )


class MacroSteps(unittest.IsolatedAsyncioTestCase):
    async def test_wait_for_handler_and_skip_expired_steps(self):
        from dashboard.server import DashboardServer

        hub = DashboardServer.__new__(DashboardServer)
        hub._command_queue = asyncio.Queue()
        seen = []

        async def handle(text):
            seen.append(text)
            await asyncio.sleep(0)
            return text != "busy"

        for text in ("first", "expired", "busy"):
            done = asyncio.get_running_loop().create_future()
            if text == "expired":
                done.cancel()
            hub._command_queue.put_nowait((text, done))
            await hub.dispatch_next(handle)
            if not done.cancelled():
                self.assertEqual(done.result(), text == "first")
        hub._command_queue.put_nowait("normal")
        await hub.dispatch_next(handle)
        self.assertEqual(seen, ["first", "busy", "normal"])


@unittest.skipUnless(os.environ.get("JARVIS_TEST_DECK") == "1", "requires Playwright and Chrome")
class PhoneDeck(unittest.TestCase):
    def test_paired_phone(self):
        import uvicorn
        from playwright.sync_api import sync_playwright

        from dashboard import server

        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(server, "DEVICES_FILE", Path(folder) / "devices.json"))
        self.enterContext(patch.object(server, "_local_ip", return_value="127.0.0.1"))
        pointer = self.enterContext(patch("core.phone_pointer.PhonePointer.move"))
        foreground = self.enterContext(patch.object(deck_status, "foreground_app", return_value=None))
        hub = server.DashboardServer()
        sock = self.enterContext(socket.socket())
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        web = uvicorn.Server(uvicorn.Config(hub.app, log_level="error", access_log=False))
        worker = threading.Thread(target=web.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        self.addCleanup(worker.join, 5)
        self.addCleanup(setattr, web, "should_exit", True)
        for _ in range(100):
            if web.started:
                break
            time.sleep(0.05)
        self.assertTrue(web.started)
        p = self.enterContext(sync_playwright())
        browser = p.chromium.launch(channel="chrome", headless=True)
        self.addCleanup(browser.close)
        phone = browser.new_page(viewport={"width": 740, "height": 360}, has_touch=True, is_mobile=True)
        phone.set_default_timeout(12000)
        errors = []
        phone.on("pageerror", lambda e: errors.append(str(e)))
        self.assertEqual(phone.request.get(url + "/api/deck/status").status, 401)
        self.assertEqual(phone.request.post(url + "/api/deck/status?follow=true", data=["code"]).status, 401)
        self.assertEqual(phone.request.get(url + "/api/deck/active-app").status, 401)
        foreground.assert_not_called()
        phone.goto(url + "/login")
        phone.fill("#key", hub.new_key())
        phone.wait_for_selector("#deck-link.online")
        phone.wait_for_selector("#deck-grid button")
        phone.wait_for_function("document.querySelector('#deck-cpu').textContent.includes('%')")
        for width, height in [(360, 740), (320, 568), (640, 270), (740, 360)]:
            phone.set_viewport_size({"width": width, "height": height})
            self.assertTrue(
                phone.evaluate("""() => {
                const pads = Array.from(document.querySelectorAll('#deck-grid button'));
                return pads.length === 12 && pads.every(b => {
                    const r = b.getBoundingClientRect();
                    return r.top >= 0 && r.left >= 0 && r.bottom <= innerHeight && r.right <= innerWidth &&
                        r.height >= 44 && b.scrollHeight <= b.clientHeight + 1;
                })
            }"""),
                (width, height),
            )
            if os.environ.get("JARVIS_DECK_PREVIEW") and width in (740, 360):
                phone.screenshot(path=str(Path(tempfile.gettempdir()) / f"jarvis-deck-{width}.png"))

        def tap(name):
            phone.get_by_role("button", name=name, exact=True).tap()

        def gesture(x, y, end):
            phone.mouse.move(x, y)
            phone.mouse.down()
            phone.mouse.move(end, y, steps=10)
            phone.mouse.up()

        def expect(command):
            for _ in range(60):
                if not hub._command_queue.empty():
                    break
                phone.wait_for_timeout(50)
            self.assertEqual(hub._command_queue.get_nowait(), command)

        tap("Volume +")
        expect("press volume up")
        gesture(620, 82, 90)
        self.assertEqual(phone.locator("#deck-grid").get_attribute("aria-label"), "Laptop")
        self.assertTrue(hub._command_queue.empty())
        tap("Calculator")
        expect("/open calculator")
        tap("Home")
        tap("Touchpad")
        phone.locator("#pointer-panel").get_by_text("Click", exact=True).tap()
        phone.wait_for_timeout(150)
        pointer.assert_called_once_with({"type": "pointer", "op": "click"})
        phone.tap("#deck-back")
        phone.once("dialog", lambda dialog: dialog.accept("Test"))
        tap("Keyboard")
        expect("/input type exactly Test")
        tap("Edit buttons")
        gesture(80, 82, 280)
        self.assertEqual(phone.locator(".pad").first.inner_text(), "Touchpad")
        tap("Touchpad")
        phone.select_option("#deck-action", "-1")
        phone.fill("#deck-label", "Quick")
        phone.fill("#deck-custom", "/help")
        phone.tap("#deck-form button[type=submit]")
        phone.reload()
        phone.wait_for_selector("#deck-link.online")
        phone.once("dialog", lambda dialog: dialog.accept())
        tap("Quick")
        expect("/help")
        tap("Open chat")
        phone.fill("#inp", "/health")
        phone.tap(".btn-send[onclick]")
        expect("/health")
        phone.tap("#deck-back")
        phone.evaluate("sessionStorage.setItem('jarvis_token','expired')")
        phone.reload()
        phone.wait_for_selector("#deck-link.online", timeout=12000)
        self.assertTrue(phone.locator(".pad").first.inner_text() == "Quick")
        tap("Live laptop stats")
        phone.wait_for_selector("#deck-monitor")
        self.assertIn("%", phone.locator("#metric-ram b").inner_text())
        # A second browser receives only allowlisted telemetry, never the controller session.
        self.enterContext(patch("dashboard.ambient.desktop_unlocked", return_value=True))
        with patch.object(hub._deck_status, "sample", return_value={
            "cpu": 28, "ram": 62, "disk": 39, "battery": 87, "down": 2058120, "up": 256000,
        }):
            tap("Pair display")
            phone.wait_for_function("document.querySelector('#display-code').textContent.includes('Code')")
            text = phone.locator("#display-code").inner_text()
            code = text.split("Code")[-1].split()[0]
            television = browser.new_page(viewport={"width": 1366, "height": 768})
            television.set_default_timeout(8000)
            television.on("pageerror", lambda e: errors.append(str(e)))
            television.goto(url + "/display")
            television.fill("#pin", code)
            television.click("form button")
            television.wait_for_selector(".live #hud")
            self.assertEqual(television.locator("article b").first.inner_text(), "28%")
            self.assertTrue(television.evaluate("!localStorage.length && !sessionStorage.length"))
            for width, height in ((1366, 768), (360, 740), (640, 360)):
                television.set_viewport_size({"width": width, "height": height})
                self.assertTrue(television.evaluate("document.body.scrollWidth <= innerWidth && document.body.scrollHeight <= innerHeight + 1"))
            television.evaluate("socket.close()")
            television.wait_for_selector("body:not(.live) #hud")
            television.wait_for_selector(".live #hud")
            tap("Stop displays")
            television.wait_for_selector("#pair")
            self.assertEqual(television.locator("article b").first.inner_text(), "—")
            television.close()
        tap("Orbit")
        phone.wait_for_selector("#orbit-stage")
        for width, height in ((360, 740), (740, 360), (1366, 768), (1920, 1080)):
            phone.set_viewport_size({"width": width, "height": height})
            self.assertTrue(phone.evaluate("document.getElementById('deck-monitor').getBoundingClientRect().right <= innerWidth"))
        phone.set_viewport_size({"width": 740, "height": 360})
        tap("Compact")
        self.assertTrue(phone.locator("#orbit-stage").is_hidden())
        tap("Done")
        foreground.return_value = "spotify.exe"
        phone.wait_for_selector('#deck-grid[aria-label="Media"]')
        tap("Follow the active laptop app")
        foreground.return_value = "explorer.exe"
        tap("Home")
        tap("Edit buttons")
        tap("Quick")
        tap("+ Macro")
        self.assertEqual(phone.locator("#macro-steps li").count(), 3)
        phone.select_option("#macro-preset", "study")
        phone.select_option("#macro-preset", "coding")
        tap("Amber")
        phone.tap("#deck-form button[type=submit]")
        tap("Edit buttons")
        phone.reload()
        phone.wait_for_selector("#deck-link.online")
        self.assertEqual(phone.locator("#deck-auto").get_attribute("aria-pressed"), "false")
        tap("Coding")

        def step(expected):
            for _ in range(100):
                if not hub._command_queue.empty():
                    break
                phone.wait_for_timeout(40)
            text, future = hub._command_queue.get_nowait()
            self.assertEqual(text, expected)
            phone.wait_for_timeout(130)
            self.assertTrue(hub._command_queue.empty())
            return future

        def finish_step(future, result=True):
            future.get_loop().call_soon_threadsafe(future.set_result, result)

        for command in ["/open visual studio code", "/site github", "/site chatgpt"]:
            finish_step(step(command))
        phone.wait_for_selector("#deck-progress", state="hidden")
        tap("Coding")
        first = step("/open visual studio code")
        tap("Stop macro")
        finish_step(first)
        phone.wait_for_selector("#deck-progress", state="hidden")
        self.assertTrue(hub._command_queue.empty())
        tap("Coding")
        finish_step(step("/open visual studio code"), False)
        phone.wait_for_selector("#deck-progress", state="hidden")
        phone.set_viewport_size({"width": 360, "height": 740})
        tap("Pages")
        phone.fill("#page-name", "Studio")
        phone.select_option("#page-source", "Home")
        tap("Create page")
        self.assertEqual(phone.locator(".pad").first.inner_text(), "Coding")
        tap("Pages")
        phone.fill("#page-name", "Study")
        tap("Create page")
        self.assertEqual(phone.locator('.pad[data-icon="plus"]').count(), 12)
        phone.locator(".pad").first.tap()
        phone.select_option("#deck-action", label="Calculator")
        phone.tap("#deck-form button[type=submit]")
        tap("Calculator")
        expect("/open calculator")
        tap("Pages")
        tap("App rules")
        phone.check("#rules-only")
        foreground.return_value = "Spotify.EXE"
        tap("Use active app")
        phone.wait_for_function("document.querySelector('#rule-app').value === 'Spotify.EXE'")
        phone.select_option("#rule-page", label="Open Study")
        tap("Save rule")
        phone.fill("#rule-app", "explorer")
        tap("Save rule")
        tap("My pages")
        phone.locator(".manager-row").filter(has_text="Study").get_by_text("Edit").tap()
        phone.fill("#page-name", "Focus")
        tap("Save page")
        phone.reload()
        phone.wait_for_selector("#deck-link.online")
        self.assertEqual(phone.locator("#deck-auto").inner_text(), "Manual")
        self.assertEqual(phone.locator("#deck-grid").get_attribute("aria-label"), "Home")
        self.assertEqual(phone.locator(".pad").first.inner_text(), "Coding")
        tap("Follow the active laptop app")
        phone.wait_for_selector('#deck-grid[aria-label="Focus"]')
        self.assertEqual(phone.locator(".pad").first.inner_text(), "Calculator")
        foreground.return_value = "explorer.exe"
        for _ in range(3):
            with phone.expect_response(lambda res: "/api/deck/status?follow=true" in res.url):
                pass
        self.assertEqual(phone.locator("#deck-grid").get_attribute("aria-label"), "Focus")
        tap("Pages")
        phone.once("dialog", lambda dialog: dialog.accept())
        tap("Remove Focus")
        tap("App rules")
        self.assertTrue(phone.is_checked("#rules-only"))
        self.assertEqual(phone.locator("#rule-list .manager-row").count(), 1)
        phone.tap("#rule-list button:last-child")
        tap("Done")
        self.assertEqual(phone.locator("#deck-grid").get_attribute("aria-label"), "Home")
        with phone.expect_response(lambda res: res.url.endswith("/api/deck/status")):
            pass
        tap("Pages")
        tap("App rules")
        phone.uncheck("#rules-only")
        tap("Done")
        phone.wait_for_selector('#deck-grid[aria-label="Laptop"]')
        self.assertEqual(phone.locator("#deck-pages button").count(), 6)
        phone.reload()
        phone.wait_for_selector("#deck-link.online")
        tap("Studio")
        self.assertEqual(phone.locator(".pad").first.inner_text(), "Coding")
        self.assertTrue(hub._command_queue.empty())
        self.assertFalse(errors, errors)
