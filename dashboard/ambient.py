"""Read-only ambient displays. No command socket, transcripts or saved credentials."""
import asyncio
import math
import secrets
import time

from fastapi import Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse

from core.desktop_screen import desktop_unlocked
from core.runtime_guard import PAUSE

STATES = {"PHONE", "SLEEPING", "SPEAKING", "MIC OFF", "RECONNECTING", "PUSH TO TALK", "READY"}
METRICS = ("cpu", "ram", "disk", "down", "up", "battery")


def public_sample(values, signal):
    """Only bounded numbers and known activity labels can leave this endpoint."""
    state = (signal or {}).get("state")
    data = {"state": state if state in STATES else "STANDBY"}
    for key in METRICS:
        value = values.get(key)
        if type(value) in (int, float) and math.isfinite(value) and 0 <= value <= (
            10**12 if key in {"up", "down"} else 100
        ):
            data[key] = round(value)
    return data


class Ambient:
    """Owned by the dashboard event loop. One short-lived invitation at a time."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.sessions = {}
        self.pin = None
        self.expires = 0
        self.attempts = 0

    def issue(self):
        self.pin = f"{secrets.randbelow(100_000_000):08d}"
        self.expires = self.clock() + 120
        self.attempts = 0
        return self.pin

    def valid(self, token):
        return bool(token and self.sessions.get(token, 0) > self.clock())

    def admit(self, code):
        now = self.clock()
        if not self.pin or now >= self.expires or self.attempts >= 5:
            return None
        self.attempts += 1
        if not code.isascii() or not secrets.compare_digest(code, self.pin):
            return None
        self.pin = None
        self.sessions = {key: until for key, until in self.sessions.items() if until > now}
        if len(self.sessions) >= 8:
            del self.sessions[next(iter(self.sessions))]
        token = secrets.token_urlsafe(32)
        self.sessions[token] = now + 8 * 3600
        return token

    def revoke(self):
        self.pin = None
        self.sessions.clear()

    def mount(self, app, auth, dashboard, page):
        @app.get("/display", response_class=HTMLResponse)
        async def display():
            return page()

        @app.post("/api/display/invite")
        async def invite(req: Request):
            if not auth(req):
                return JSONResponse({"error": "Unauthorized"}, status_code=401)
            if PAUSE.exists() or not desktop_unlocked():
                return JSONResponse({"error": "Unlock the laptop first"}, status_code=403)
            return {"code": self.issue()}

        @app.post("/api/display/stop")
        async def stop(req: Request):
            if not auth(req):
                return JSONResponse({"error": "Unauthorized"}, status_code=401)
            self.revoke()
            return {"ok": True}

        @app.websocket("/ws/display")
        async def stream(ws: WebSocket):
            await ws.accept()
            try:
                # Never put the code or a reconnect ticket in a URL, cookie or log.
                hello = await asyncio.wait_for(ws.receive_text(), 6)
                if len(hello) > 64 or PAUSE.exists():
                    await ws.close(code=4001)
                    return
                token = hello if self.valid(hello) else None
                if not token and len(hello) == 8 and desktop_unlocked():
                    token = self.admit(hello)
                if not token:
                    await ws.close(code=4001)
                    return
                await asyncio.wait_for(ws.send_json({"resume": token}), 2)
                while self.valid(token) and not PAUSE.exists():
                    data = {"state": "LOCKED"}
                    if desktop_unlocked():
                        try:
                            values = await asyncio.wait_for(asyncio.to_thread(dashboard._deck_status.sample), 2)
                            if desktop_unlocked():
                                data = public_sample(values, dashboard._signal)
                        except (OSError, RuntimeError, TimeoutError):
                            data = {"state": "UNAVAILABLE"}
                    if not self.valid(token) or PAUSE.exists():
                        break
                    await asyncio.wait_for(ws.send_json(data), 2)
                    # This is an output-only channel. Even a valid ticket grants no commands.
                    try:
                        event = await asyncio.wait_for(ws.receive(), 1)
                    except TimeoutError:
                        continue
                    if event["type"] == "websocket.disconnect":
                        return
                    await ws.close(code=1008)
                    return
                await ws.close(code=4001)
            except (WebSocketDisconnect, OSError):
                return
            except (KeyError, RuntimeError, TimeoutError):
                try:
                    await ws.close(code=1008)
                except (RuntimeError, OSError, WebSocketDisconnect):
                    pass
