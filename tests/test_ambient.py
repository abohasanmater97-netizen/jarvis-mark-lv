"""Synthetic dashboard state only. No device records, network discovery or hardware."""
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from dashboard import ambient, server


class AmbientTests(unittest.TestCase):
    def test_invite_and_session_lifetimes(self):
        now = 0
        hub = ambient.Ambient(lambda: now)
        pin = hub.issue()
        for _ in range(5):
            self.assertIsNone(hub.admit("invalid!"))
        self.assertIsNone(hub.admit(pin))
        pin = hub.issue()
        now += 121
        self.assertIsNone(hub.admit(pin))
        pin = hub.issue()
        ticket = hub.admit(pin)
        self.assertTrue(hub.valid(ticket))
        self.assertIsNone(hub.admit(pin))
        now += 8 * 3600
        self.assertFalse(hub.valid(ticket))

    def test_no_untrusted_state_or_extra_fields(self):
        sample = ambient.public_sample({"cpu": 30, "ram": float("nan"), "page": "Private",
                                        "up": "Private", "disk": -2}, {"state": "Private"})
        self.assertEqual(sample, {"cpu": 30, "state": "STANDBY"})

    def test_pairings_survive_without_stored_session_key(self):
        import hashlib
        import json
        import tempfile
        import time
        from pathlib import Path

        folder = self.enterContext(tempfile.TemporaryDirectory())
        file = Path(folder) / "devices.json"
        self.enterContext(patch.object(server, "DEVICES_FILE", file))
        self.enterContext(patch.object(server, "_local_ip", return_value="127.0.0.1"))
        digest = hashlib.sha256(b"old-device").hexdigest()
        file.write_text(json.dumps({digest: {"session_key": "old-key", "expires": time.time() + 600}}))
        hub = server.DashboardServer()
        self.assertNotIn("session_key", file.read_text())
        client = self.enterContext(TestClient(hub.app))
        keys = [client.post("/api/device-login", json={"device_token": "old-device"}).json()["key"]
                for _ in range(2)]
        self.assertEqual(len(set(keys + ["old-key"])), 3)
        self.assertTrue(all(key not in file.read_text() for key in keys))
        self.assertTrue(server.DashboardServer._read_devices().get(digest))

    def test_separate_authority_lock_reconnect_and_revoke(self):
        self.enterContext(patch.object(server.DashboardServer, "_read_devices", return_value={}))
        self.enterContext(patch.object(server, "_local_ip", return_value="127.0.0.1"))
        unlocked = self.enterContext(patch.object(ambient, "desktop_unlocked", return_value=True))
        hub = server.DashboardServer()
        hub._signal = {"state": "SPEAKING", "watch": True}
        hub._history = [{"text": "private conversation"}]
        hub._tokens.add("controller")
        self.enterContext(patch.object(hub._deck_status, "sample", return_value={"cpu": 4, "page": "private"}))
        client = self.enterContext(TestClient(hub.app))
        owner = {"Authorization": "Bearer controller"}
        self.assertEqual(client.post("/api/display/invite").status_code, 401)
        pin = client.post("/api/display/invite", headers=owner).json()["code"]
        with client.websocket_connect("/ws/display") as ws:
            ws.send_text(pin)
            ticket = ws.receive_json()["resume"]
            self.assertEqual(ws.receive_json(), {"cpu": 4, "state": "SPEAKING"})
            ws.send_json({"command": "action"})
            with self.assertRaises(WebSocketDisconnect):
                ws.receive_json()
        self.assertTrue(hub._command_queue.empty())
        viewer = {"Authorization": "Bearer " + ticket}
        for path in ("/api/display/invite", "/api/display/stop", "/api/command", "/api/revoke-devices"):
            self.assertEqual(client.post(path, headers=viewer).status_code, 401)
        for path in ("/api/files", "/api/jobs", "/api/deck/status"):
            self.assertEqual(client.get(path, headers=viewer).status_code, 401)
        for path in ("/ws", "/ws/phone-audio"):
            with self.assertRaises(WebSocketDisconnect), client.websocket_connect(path + "?token=" + ticket):
                self.fail("viewer became a controller")
        unlocked.return_value = False
        self.assertEqual(client.post("/api/display/invite", headers=owner).status_code, 403)
        with client.websocket_connect("/ws/display") as ws:
            ws.send_text(ticket)
            self.assertEqual(ws.receive_json(), {"resume": ticket})
            self.assertEqual(ws.receive_json(), {"state": "LOCKED"})
            self.assertTrue(client.post("/api/display/stop", headers=owner).json()["ok"])
            with self.assertRaises(WebSocketDisconnect):
                ws.receive_json()
        self.assertFalse(hub.ambient.valid(ticket))
