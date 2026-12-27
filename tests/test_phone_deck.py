"""Loopback test for the phone UI. Never run a desktop command or use the owner's pairing records."""

import os
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from core.input_commands import input_request


class DeckKeys(unittest.TestCase):
    def test_media_commands(self):
        for name in ("volume up", "volume down", "volume mute", "play pause"):
            self.assertEqual(input_request("press " + name), {"action": "press", "key": name.replace(" ", "")})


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
        phone.set_default_timeout(5500)
        errors = []
        phone.on("pageerror", lambda e: errors.append(str(e)))
        self.assertEqual(phone.request.get(url + "/api/deck/status").status, 401)
        phone.goto(url + "/login")
        phone.fill("#key", hub.new_key())
        phone.wait_for_selector("#deck-link.online")
        phone.wait_for_selector("#deck-grid button")
        phone.wait_for_function("document.querySelector('#deck-stats').textContent.includes('CPU')")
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
            phone.wait_for_timeout(120)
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
        self.assertFalse(errors, errors)
