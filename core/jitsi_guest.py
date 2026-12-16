"""Join an invited Jitsi room as a muted, identified assistant."""

import json
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


def room_name(url):
    parsed = urlsplit(url)
    room = parsed.path.strip("/")
    if (parsed.scheme != "https" or parsed.hostname != "meet.jit.si" or parsed.username or parsed.password
            or parsed.port not in {None, 443} or not re.fullmatch(r"[A-Za-z0-9_-]{3,160}", room)):
        raise ValueError("Assistant guest mode requires a meet.jit.si room invitation.")
    return room


def join(url, open_browser, cancelled, *, timeout=40, duration=60):
    room = room_name(url)
    endpoint = "/" + secrets.token_urlsafe(24)
    joined = threading.Event()
    options = json.dumps({
        "roomName": room, "width": "100%", "height": "100%",
        "userInfo": {"displayName": "JARVIS assistant"},
        "configOverwrite": {
            "startWithAudioMuted": True, "startWithVideoMuted": True,
            "prejoinConfig": {"enabled": False}, "disableDeepLinking": True,
        },
    })
    page = f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>JARVIS Meeting Guest</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<body style="margin:0;background:#08131b;color:#b2eada;font:16px system-ui">
<p id="status" style="margin:12px">JARVIS assistant · Waiting for meeting admission</p>
<div id="meeting" style="height:calc(100vh - 56px)"></div>
<script src="https://meet.jit.si/external_api.js"></script>
<script>
const status = document.getElementById('status');
if (typeof JitsiMeetExternalAPI !== 'function') {{
  status.textContent = 'Could not load the Jitsi guest client.';
}} else {{
  const options = {options};
  options.parentNode = document.getElementById('meeting');
  const api = new JitsiMeetExternalAPI('meet.jit.si', options);
  api.addListener('videoConferenceJoined', () => {{
    status.textContent = 'JARVIS assistant · Admitted · Microphone and camera off';
    fetch(location.pathname + '/joined', {{method:'POST'}}).catch(() => {{}});
  }});
  api.addListener('readyToClose', () => {{
    api.dispose();
    status.textContent = 'JARVIS left the meeting.';
  }});
  setTimeout(() => api.executeCommand('hangup'), {duration * 60000});
}}
</script></body></html>""".encode("utf-8")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            if self.path != endpoint:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Permissions-Policy", "microphone=(), camera=(), display-capture=()")
            self.end_headers()
            self.wfile.write(page)

        def do_POST(self):
            port = self.server.server_address[1]
            if self.path != endpoint + "/joined" or self.headers.get("Origin") != f"http://127.0.0.1:{port}":
                self.send_error(404)
                return
            joined.set()
            self.send_response(204)
            self.end_headers()

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            if not open_browser(f"http://127.0.0.1:{server.server_address[1]}{endpoint}"):
                return False, "The Jitsi guest page could not be opened."
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline and not cancelled():
                if joined.wait(.2):
                    return True, "Jitsi confirmed admission as JARVIS assistant. Camera and microphone are off."
            return False, "Opened the muted Jitsi guest page. Admission has not been verified."
        finally:
            server.shutdown()
            worker.join(timeout=2)
