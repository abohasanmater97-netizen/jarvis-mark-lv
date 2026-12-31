"""Local calendar, task and machine briefings with durable once-only alert keys."""

import os
import time
from contextlib import closing
from datetime import datetime

import psutil

from core import local_organizer, project_jobs


def health():
    ram = round(psutil.virtual_memory().percent)
    disk = round(psutil.disk_usage(os.path.abspath(os.sep)).free / 2**30, 1)
    power = psutil.sensors_battery()
    battery = round(power.percent) if power is not None else None
    return ram, disk, battery, bool(power and power.power_plugged)


def snapshot(now):
    from core import forma

    events = []
    for ident, title, _, when, _ in local_organizer.list_entries("event", upcoming=True, limit=32):
        stamp = datetime.fromisoformat(when).astimezone()
        events.append((stamp.timestamp(), f"calendar-{ident}", title))
    jobs = project_jobs.jobs(limit=64, scope="open")
    for job in jobs:
        if job["state"] == "queued" and job["due_timestamp"] and job["kind"] in ("meeting", "project", "workflow"):
            events.append((job["due_timestamp"], f"job-{job['id']}", job["title"]))
    try:
        _, state = forma.read()
        if state.get("session") and not state.get("paused") and 0 <= now.timestamp() - state["synced"] < 3600:
            for item in state.get("events", []):
                when = datetime.fromisoformat(item["at"])
                events.append((when.timestamp(), None, item["name"]))
    except Exception as exc:  # noqa: BLE001 - optional Windows vault or SQLite errors
        print(f"[Agenda] Planner unavailable ({type(exc).__name__})")
    return sorted((e for e in events if e[0] >= now.timestamp()), key=lambda e: e[0]), jobs, health()


def brief(now=None, data=None):
    from core import map_layers, personal_brief

    now = now or datetime.now()
    events, jobs, (ram, free, battery, plugged) = data or snapshot(now)
    greeting = "Good morning" if now.hour < 12 else "Good afternoon" if now.hour < 18 else "Good evening"
    lines = [greeting + "."]
    if events:
        for stamp, _, title in events[:3]:
            when = datetime.fromtimestamp(stamp)
            day = "" if when.date() == now.date() else when.strftime("%a ")
            lines.append(f"{day}{when:%H:%M} · {title[:90]}")
    else:
        lines.append("No upcoming events found in linked calendars.")
    pending = [j["title"][:75] for j in jobs if j["kind"] in {"todo", "reminder"}]
    if pending:
        lines.append("Tasks · " + " / ".join(pending[:3]))
    machine = f"Memory {ram}% · {free:g} GB free"
    if battery is not None:
        machine += f" · Battery {battery}%" + (" on power" if plugged else "")
    lines.append(machine)
    try:
        city = personal_brief.settings().get("weather_city", "")
        if city:
            place = map_layers.geocode(city)
            lines.append(
                place[0] + " · " + map_layers.report(place, "weather")
                if place
                else "Weather location unavailable."
            )
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        lines.append("Weather unavailable.")
    return "\n".join(lines)


def due(now, data):
    events, jobs, (_, free, battery, plugged) = data
    day = now.date().isoformat()
    for job in jobs:
        if job.get("state") not in ("awaiting approval", "awaiting prompt"):
            continue
        needs_text = job["state"] == "awaiting prompt"
        cutoff = job["due_timestamp"] if needs_text else job["deadline_timestamp"]
        if cutoff and 0 < cutoff - now.timestamp() <= 1800:
            action = "the message to send" if needs_text else "your approval"
            key = f"blocked-{job['id']}-{job['state']}-{int(cutoff)}"
            yield key, f"Job {job['id']} needs {action} before {datetime.fromtimestamp(cutoff):%H:%M}."
    for stamp, key, title in events:
        minutes = (stamp - now.timestamp()) / 60
        if key and 0 < minutes <= 10:
            yield f"{key}-{int(stamp)}", f"{title[:95]} starts at {datetime.fromtimestamp(stamp):%H:%M}."
    if battery is not None and battery <= 15 and not plugged:
        yield day + "-battery", f"Battery at {battery}%. Connect power before starting a long task."
    if free < 5:
        yield day + "-disk", f"Only {free:g} GB free on the system drive."
    # Keep the same key after a short sleep or a late sign-in.
    for hour in (7, 19):
        if hour <= now.hour < hour + 3:
            yield f"{day}-brief-{hour}", None


def claim(key):
    with closing(local_organizer._connect()) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS watch_alerts (id TEXT PRIMARY KEY, stamp REAL)")
        db.execute("DELETE FROM watch_alerts WHERE stamp < ?", (time.time() - 7 * 86400,))
        return bool(
            db.execute("INSERT OR IGNORE INTO watch_alerts VALUES (?,?)", (key, time.time())).rowcount
        )


def pending(now):
    """Build notices without consuming them. One desktop dispatcher owns delivery."""
    data = snapshot(now)
    items = dict(due(now, data))
    for ident, title, start in local_organizer.recent_events(now):
        when = datetime.fromisoformat(start).astimezone()
        key = f"calendar-{ident}-{int(when.timestamp())}"
        items[key] = f"{title[:95]} started at {when:%H:%M}."
    if not items:
        return []
    with closing(local_organizer._connect()) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS watch_alerts (id TEXT PRIMARY KEY, stamp REAL)")
        seen = {row[0] for row in db.execute("SELECT id FROM watch_alerts WHERE stamp >= ?", (time.time() - 7 * 86400,))}
    return [(key, line, data) for key, line in items.items() if key not in seen]


def alerts(now):
    """Synchronous consumer for callers that take immediate receipt."""
    result = []
    for key, line, data in pending(now):
        message = line or brief(now, data)
        if claim(key):
            result.append((message, line is not None))
    return result


def approve_call(destination, message):
    from core import confirm, telephone

    return confirm.request(
        "personal-call", f"Call {destination}?", message, lambda: telephone.send("call", destination, message)
    )
