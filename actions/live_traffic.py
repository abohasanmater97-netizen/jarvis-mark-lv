"""Open live directions or check a traffic-aware route using a configured feed."""

from __future__ import annotations

import math
import os
import time
import webbrowser
from contextlib import closing
from urllib.parse import urlencode

import requests

from core import local_organizer


def _coordinates(value):
    try:
        latitude, longitude = (float(item.strip()) for item in str(value).split(","))
    except ValueError:
        raise ValueError("Give a latitude,longitude pair for each end of a monitored route.")
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        raise ValueError("The route coordinates are out of range.")
    return f"{latitude:.6f},{longitude:.6f}"


def directions_url(origin, destination):
    if not str(destination or "").strip():
        raise ValueError("Give a destination.")
    values = {"api": "1", "destination": str(destination)[:350], "travelmode": "driving"}
    if origin:
        values["origin"] = str(origin)[:350]
    return "https://www.google.com/maps/dir/?" + urlencode(values)


def estimate(origin, destination):
    key = os.getenv("MARK_LV_TOMTOM_KEY")
    if not key:
        raise ValueError("The automatic traffic feed needs a TomTom key. Open directions for a key-free live map.")
    route = f"{_coordinates(origin)}:{_coordinates(destination)}"
    response = requests.get("https://api.tomtom.com/routing/1/calculateRoute/" + route + "/json",
                            params={"key": key, "traffic": "true", "routeType": "fastest",
                                    "departAt": "now", "travelMode": "car"}, timeout=7)
    if response.status_code != 200:
        raise RuntimeError(f"The traffic feed returned HTTP {response.status_code}.")
    route = response.json()["routes"][0]["summary"]
    return math.ceil(route["travelTimeInSeconds"] / 60), math.ceil(route.get("trafficDelayInSeconds", 0) / 60)


def _connect():
    db = local_organizer._connect()
    db.execute("""CREATE TABLE IF NOT EXISTS traffic_watches (
        id INTEGER PRIMARY KEY, title TEXT NOT NULL, origin TEXT NOT NULL, destination TEXT NOT NULL,
        limit_minutes INTEGER NOT NULL, due REAL NOT NULL, ends REAL NOT NULL,
        last_delay INTEGER, active INTEGER NOT NULL DEFAULT 1
    )""")
    return db


def tick():
    now = time.time()
    with closing(_connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("UPDATE traffic_watches SET active=0 WHERE active=1 AND ends<=?", (now,))
        row = db.execute("SELECT * FROM traffic_watches WHERE active=1 AND due<=? ORDER BY due LIMIT 1",
                         (now,)).fetchone()
        if row is None:
            return ""
        ident, title, origin, destination, limit_minutes, _, _, previous, _ = row
        db.execute("UPDATE traffic_watches SET due=? WHERE id=?", (now + 300, ident))
    try:
        journey, delay = estimate(origin, destination)
    except (OSError, ValueError, RuntimeError, KeyError, IndexError):
        # Limit alerts and retry on the normal five-minute schedule.
        if previous is None or previous != -1:
            with closing(_connect()) as db, db:
                db.execute("UPDATE traffic_watches SET last_delay=-1 WHERE id=?", (ident,))
            return f"Traffic watch {title} could not refresh. It will retry."
        return ""
    with closing(_connect()) as db, db:
        changed = db.execute("UPDATE traffic_watches SET last_delay=? WHERE id=? AND active=1",
                             (delay, ident)).rowcount
    if changed and delay >= limit_minutes and (previous is None or previous < limit_minutes):
        return f"Traffic watch · {title} · estimated {journey} min, including {delay} min of reported delay."
    return ""


def live_traffic(parameters, player=None):
    action = parameters.get("action", "open")
    origin, destination = parameters.get("origin"), parameters.get("destination")
    try:
        if action == "open":
            if webbrowser.open(directions_url(origin, destination)):
                return "Opened the driving route in Google Maps for live traffic and directions."
            return "Windows could not open the map."
        if action == "estimate":
            journey, delay = estimate(origin, destination)
            return f"TomTom live route · estimated {journey} minutes with {delay} minutes of reported delay."
        if action == "watch":
            if not os.getenv("MARK_LV_TOMTOM_KEY"):
                return "Automatic traffic alerts need a connected traffic feed. Opening a live route is available."
            now = time.time()
            duration = int(parameters.get("hours") or 2)
            limit_minutes = int(parameters.get("delay") or 10)
            if not 1 <= duration <= 12 or not 1 <= limit_minutes <= 180:
                raise ValueError("Choose a 1–12 hour window and 1–180 minute delay threshold.")
            a, b = _coordinates(origin), _coordinates(destination)
            title = str(parameters.get("title") or f"{a} to {b}")[:100]
            with closing(_connect()) as db, db:
                ident = db.execute("INSERT INTO traffic_watches (title, origin, destination, limit_minutes, due, ends) "
                                   "VALUES (?, ?, ?, ?, ?, ?)", (title, a, b, limit_minutes, now, now + duration * 3600)).lastrowid
            return f"Traffic watch #{ident} will check every five minutes for {duration} hours."
        if action == "stop":
            ident = int(parameters.get("id") or 0)
            with closing(_connect()) as db, db:
                count = db.execute("UPDATE traffic_watches SET active=0 WHERE id=? AND active=1", (ident,)).rowcount
            return f"Stopped traffic watch #{ident}." if count else "No matching active traffic watch."
        if action == "list":
            with closing(_connect()) as db:
                rows = db.execute("SELECT id,title,limit_minutes FROM traffic_watches WHERE active=1 AND ends>? ORDER BY id",
                                  (time.time(),)).fetchall()
            return "\n".join(f"#{ident} · {title} · {delay} min delay threshold" for ident, title, delay in rows) or "No active traffic watches."
        return "Choose open, estimate, watch, list, or stop."
    except (TypeError, ValueError, RuntimeError) as exc:
        return str(exc)
    except requests.RequestException:
        return "The traffic feed could not be reached."


TOOL = {
    "name": "live_traffic",
    "description": "Open live driving directions or check and monitor current traffic using a configured data feed. "
                   "For monitoring use latitude,longitude values, a duration, and a delay threshold.",
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "enum": ["open", "estimate", "watch", "list", "stop"]},
        "origin": {"type": "STRING"}, "destination": {"type": "STRING"}, "title": {"type": "STRING"},
        "hours": {"type": "INTEGER"}, "delay": {"type": "INTEGER"}, "id": {"type": "INTEGER"},
    }, "required": ["action"]},
    "handler": live_traffic,
}
