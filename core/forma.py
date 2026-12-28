"""Personal Forma reminders. Use the normal account login, read only timeline data."""

import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
PLANNER = ROOT / "dashboard" / "forma_schedule.mjs"
FIELDS = (
    "ar",
    "routine",
    "school",
    "schoolAr",
    "holiday",
    "synced",
    "habits",
    "scheduleChanges",
    "workouts",
    "exams",
    "ramadan",
)
_TIME = "%Y-%m-%d %H:%M"
_LOCK = threading.RLock()


class SetupError(Exception):
    """Safe to display. Never show raw network errors or credentials."""


class Expired(SetupError):
    pass


def project():
    path = ROOT / "dashboard" / "forma" / ".env.local"
    config = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, _, value = line.partition("=")
            config[key.strip()] = value.strip().strip("'\"")
    url = config.get("VITE_SUPABASE_URL", "").rstrip("/")
    key = config.get("VITE_SUPABASE_PUBLISHABLE_KEY", "")
    if not re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co", url) or not key.startswith("sb_publishable_"):
        raise SetupError("Set up Forma's local Supabase URL and publishable key first.")
    return url, key


def vault():
    return Path(os.environ["LOCALAPPDATA"]) / "JARVIS" / "forma.db"


def read():
    if sys.platform != "win32" or not vault().exists():
        return 0, {}
    import win32crypt

    with closing(sqlite3.connect(vault())) as db:
        record = db.execute("SELECT revision, sealed FROM link WHERE id=1").fetchone()
    if not record:
        return 0, {}
    return record[0], json.loads(win32crypt.CryptUnprotectData(record[1], None, None, None, 1)[1])


def write(state, revision=None):
    """Compare revisions so an in-flight refresh cannot restore a disconnected account."""
    import win32crypt

    vault().parent.mkdir(parents=True, exist_ok=True)
    sealed = win32crypt.CryptProtectData(json.dumps(state).encode(), "Forma", None, None, None, 1)
    with closing(sqlite3.connect(vault())) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS link(id INTEGER PRIMARY KEY, revision INTEGER, sealed BLOB)")
        db.execute("BEGIN IMMEDIATE")
        current = db.execute("SELECT revision FROM link WHERE id=1").fetchone()
        number = current[0] if current else 0
        if revision is not None and number != revision:
            return None
        db.execute("INSERT OR REPLACE INTO link VALUES(1,?,?)", (number + 1, sealed))
        return number + 1


def authenticate(grant, body):
    url, key = project()
    response = requests.post(
        url + "/auth/v1/token",
        params={"grant_type": grant},
        json=body,
        headers={"apikey": key},
        timeout=(4, 10),
        allow_redirects=False,
    )
    if response.status_code in (400, 401, 403, 422):
        raise Expired("Check your Forma email and password, then sign in again.")
    if response.status_code != 200:
        raise SetupError("Forma sign-in is unavailable. Please retry later.")
    result = response.json()
    if not result.get("access_token") or not result.get("refresh_token"):
        raise SetupError("Forma could not finish sign-in.")
    return {
        "server": url,
        "uid": result["user"]["id"],
        "access": result["access_token"],
        "refresh": result["refresh_token"],
        "expires": time.time() + result["expires_in"],
    }


def render(payload):
    node = shutil.which("node")
    if not node:
        raise SetupError("Install Node.js 24 or newer to calculate your Forma schedule.")
    result = subprocess.run(
        [node, str(PLANNER)],
        cwd=ROOT,
        input=json.dumps(payload).encode(),
        capture_output=True,
        check=False,
        timeout=12,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode:
        raise SetupError("Forma could not build this schedule. Check Node.js and Forma dependencies.")
    return json.loads(result.stdout)


def fetch(session, now):
    url, key = project()
    if session["server"] != url:
        raise Expired("The Forma project changed. Sign in again.")
    start, end = ((now.date() + timedelta(days=i)).isoformat() for i in (-1, 6))
    with requests.Session() as http:
        http.headers.update({"apikey": key, "Authorization": "Bearer " + session["access"]})

        def rows(table, select, dated=True):
            params = {"select": select, "user_id": "eq." + session["uid"]}
            if dated:
                params["and"] = f"(date.gte.{start},date.lte.{end})"
            response = http.get(
                url + "/rest/v1/" + table, params=params, timeout=(4, 7), allow_redirects=False
            )
            if response.status_code in (401, 403):
                raise Expired("Forma needs a new sign-in. Use /forma connect.")
            if response.status_code != 200:
                raise SetupError("Forma could not read the synced schedule.")
            return response.json()

        profiles = rows("user_profiles", ",".join(f"{k}:settings->{k}" for k in FIELDS), False)
        if not profiles:
            raise SetupError("No synced Forma plan found. Open Forma with this account and wait for Synced.")
        logs = rows(
            "daily_logs",
            "date,completed_blocks,workout_done,mode:details->mode,"
            "subjects:details->subjects,habits:details->habits",
        )
        sessions = rows("workout_sessions", "date,completed_at,workout:exercises_json->workout")
    settings = {k: v for k, v in profiles[0].items() if v is not None}
    if "ar" not in settings:
        raise SetupError("Incomplete Forma schedule. Check your account sync.")
    return render(
        {
            "settings": settings,
            "logs": logs,
            "sessions": sessions,
            "start": start,
            "end": end,
            "includeDone": True,
        }
    )


def _snapshot(events):
    # Keep finished activities out of all reminder paths, including older clients.
    return {
        "events": [event for event in events if not event.get("done")],
        "completed": [event for event in events if event.get("done")],
        "synced": time.time(),
    }


def connect(email, password):
    revision, prior = read()
    session = authenticate("password", {"email": email.strip(), "password": password})
    now = datetime.now()
    events = fetch(session, now)
    same = (
        prior.get("session", {}).get("uid") == session["uid"]
        and prior["session"]["server"] == session["server"]
    )
    state = {
        "session": session,
        **_snapshot(events),
        "since": now.strftime(_TIME),
        "sent": prior.get("sent", []) if same else [],
        "asked": prior.get("asked", []) if same else [],
        "paused": False,
    }
    if not write(state, revision):
        raise SetupError("The connection changed while signing in. Please retry.")
    return summary(state, now)


def due(state, now):
    if state.get("paused") or not state.get("session") or state.get("expired"):
        return []
    after = max(state["since"], (now - timedelta(minutes=10)).strftime(_TIME))
    until = now.strftime(_TIME)
    return [
        event
        for event in state["events"]
        if after <= event["at"] <= until and event["id"] not in state["sent"]
    ]


def follow_up(state, now):
    """Ask once about the previous announced slot shortly before its successor."""
    if state.get("paused") or not state.get("session") or state.get("error") or state.get("expired"):
        return None
    stamp = now.strftime(_TIME)
    end = (now + timedelta(minutes=2)).strftime(_TIME)
    start = (now - timedelta(minutes=10)).strftime(_TIME)
    sent = set(state["sent"])
    today = [event for event in state["events"] if event["at"][:10] == stamp[:10]]
    upcoming = next((e for e in today if e["id"] not in sent and start <= e["at"] <= end), None)
    if not upcoming:
        return None
    previous = [
        e
        for e in [*today, *state.get("completed", [])]
        if stamp[:10] <= e["at"] < upcoming["at"] and e["at"] <= stamp
    ]
    if not previous:
        return None
    last = max(e["at"] for e in previous)
    return next(
        (
            e
            for e in previous
            if e["at"] == last
            and not e.get("done")
            and e["id"] in sent
            and e["id"] not in state.get("asked", [])
        ),
        None,
    )


def summary(state, now, today=False):
    if not state.get("session") or state.get("expired"):
        return "Sign in on the laptop using /forma connect."
    prefix = "Forma reminders paused. " if state["paused"] else "Forma connected. "
    if state.get("error"):
        prefix += "Using the last synced schedule. "
    stamp = now.strftime(_TIME)
    upcoming = [e for e in state["events"] if e["at"] >= stamp and e["id"] not in state["sent"]]
    if today:
        items = [e["at"][11:] + " " + e["name"] for e in upcoming if e["at"][:10] == stamp[:10]]
        return prefix + ("\n".join(items) or "Nothing else scheduled today.")
    if not upcoming:
        return prefix + "No upcoming activities in the saved plan."
    event = upcoming[0]
    when = event["at"][11:] if event["at"][:10] == stamp[:10] else event["at"]
    return prefix + f"Next at {when} · {event['name']}"


def sync(revision, state, now):
    session = state["session"]
    try:
        if session["server"] != project()[0]:
            raise Expired("Forma project changed.")
        if session["expires"] < time.time() + 120:
            fresh = authenticate("refresh_token", {"refresh_token": session["refresh"]})
            if fresh["uid"] != session["uid"]:
                raise Expired("Account changed.")
            state["session"] = session = fresh
            # Persist the rotated refresh token even if the subsequent data request fails.
            revision = write(state, revision)
            if revision is None:
                return read()
        events = fetch(session, now)
        state.update(**_snapshot(events), error=False)
        for field in ("sent", "asked"):
            state[field] = [
                k for k in state.get(field, []) if k[:10] >= (now.date() - timedelta(days=2)).isoformat()
            ]
    except Expired:
        state = {"expired": True}
    except (SetupError, OSError, ValueError, subprocess.SubprocessError):
        state["error"] = True
    state["attempt"] = time.time()
    if write(state, revision) is None:
        return read()
    return revision + 1, state


def check(now=None, force=False):
    with _LOCK:
        revision, state = read()
        now = now or datetime.now()
        if not state.get("session") or (state["paused"] and not force):
            return revision, state, []
        elapsed = time.time() - state.get("attempt", state["synced"])
        # Recheck completions just before delivery, including after laptop sleep.
        if (
            force
            or elapsed >= 90
            or elapsed < 0
            or (elapsed >= 8 and (due(state, now) or follow_up(state, now)))
        ):
            revision, state = sync(revision, state, now)
        return revision, state, due(state, now)


def acknowledge(revision, events, *, question=False):
    with _LOCK:
        current, state = read()
        if revision == current and state.get("session"):
            ids = state.setdefault("asked" if question else "sent", [])
            ids.extend(e["id"] for e in events if e["id"] not in ids)
            return write(state, current) is not None
        return False


def phrase(text):
    words = text.strip().lower().rstrip(".!?؟").replace("’", "'")
    words = re.sub(r"^(?:jarvis|يا جارفيس)[,، ]+", "", words)
    if words in {
        "what's next on forma",
        "what is next on forma",
        "what's next in forma",
        "forma next",
        "شو عندي على فورما",
        "شو بعدين على فورما",
    }:
        return "/forma next"
    if words in {
        "forma today",
        "my forma schedule",
        "what's on forma today",
        "what's my forma schedule today",
        "what is my forma schedule today",
        "جدول فورما",
        "شو عندي اليوم على فورما",
        "جدولي اليوم على فورما",
    }:
        return "/forma today"
    if words in {"pause forma reminders", "وقف تذكيرات فورما"}:
        return "/forma pause"
    if words in {"resume forma reminders", "شغل تذكيرات فورما"}:
        return "/forma resume"
    if words in {"sync forma", "refresh forma"}:
        return "/forma sync"
    if words == "connect forma":
        return "/forma connect"
    return None


def status(state):
    if state.get("expired"):
        return "Forma needs a new sign-in. Use /forma connect."
    if not state.get("session"):
        return None
    if state["paused"]:
        return "Forma reminders paused."
    if state.get("error"):
        return "Forma sync unavailable. Using the last saved schedule while retrying."
    return "Forma reminders active."


def spoken(events):
    names = ", ".join(e["name"] for e in events)
    return ("حان وقت " if re.search("[\u0600-\u06ff]", names) else "It's time for ") + names + "."


def command(value):
    if value.startswith("voice "):
        from core.forma_voice import execute

        return execute(value[6:])
    if sys.platform != "win32":
        return "Forma reminders require the Windows desktop app."
    action = value.lower().strip()
    if action in {"next", "today"}:
        from core.forma_agenda import answer

        return answer(action)
    if action == "connect":
        executable = Path(sys.executable).with_name("pythonw.exe")
        subprocess.Popen([str(executable), "-m", "core.forma_login"], cwd=ROOT)
        return "Sign in to Forma in the private window on your laptop."
    if action == "sync":
        _, state, _ = check(force=True)
        return summary(state, datetime.now())
    with _LOCK:
        revision, state = read()
        now = datetime.now()
        if action == "disconnect":
            write({}, revision)
            return "Forma disconnected. Local reminders and session cleared."
        if action in ("pause", "resume") and state.get("session"):
            state["paused"] = action == "pause"
            if action == "resume":
                state.update(since=now.strftime(_TIME), attempt=0)
            write(state, revision)
        elif action not in ("", "next", "today", "pause", "resume", "status"):
            return "Use /forma with connect, next, today, sync, pause, resume or disconnect."
        return summary(state, now, action == "today")
