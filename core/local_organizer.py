"""Private notes, calendar events and call entries stored on this PC."""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from memory.config_manager import BASE_DIR

DATABASE = BASE_DIR / "memory" / "organizer.db"


def _connect():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATABASE, timeout=5)
    db.execute("""CREATE TABLE IF NOT EXISTS entries (
        id INTEGER PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL,
        detail TEXT NOT NULL, happened TEXT NOT NULL, end_at TEXT)""")
    db.execute("CREATE TABLE IF NOT EXISTS workspaces (name TEXT PRIMARY KEY COLLATE NOCASE, apps TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS routines (name TEXT PRIMARY KEY COLLATE NOCASE, steps TEXT NOT NULL)")
    return db


def local_date(value):
    when = datetime.fromisoformat(str(value).strip())
    if when.tzinfo is None:
        when = when.astimezone()
    return when


def save(kind, title, detail="", start=None, end=None):
    title = str(title or "").strip()[:160]
    detail = str(detail or "").strip()[:4000]
    if kind not in {"note", "event", "call"} or not title:
        raise ValueError("Provide a title.")
    when = start or datetime.now().astimezone()
    if end and end <= when:
        raise ValueError("The event end must be after its start.")
    with closing(_connect()) as db, db:
        row = db.execute(
            "INSERT INTO entries (kind, title, detail, happened, end_at) VALUES (?, ?, ?, ?, ?)",
            (kind, title, detail, when.astimezone(timezone.utc).isoformat(timespec="seconds"),
             end.astimezone(timezone.utc).isoformat(timespec="seconds") if end else None),
        )
        return row.lastrowid


def list_entries(kind, *, upcoming=False, limit=12):
    if not DATABASE.is_file():
        return []
    with closing(_connect()) as db:
        if upcoming:
            now = datetime.now(timezone.utc)
            return db.execute(
                "SELECT id,title,detail,happened,end_at FROM entries WHERE kind=? AND happened>=? AND happened<=? "
                "ORDER BY happened LIMIT ?", (kind, now.isoformat(timespec="seconds"),
                                              (now + timedelta(days=30)).isoformat(timespec="seconds"), limit),
            ).fetchall()
        return db.execute(
            "SELECT id,title,detail,happened,end_at FROM entries WHERE kind=? ORDER BY happened DESC,id DESC LIMIT ?",
            (kind, limit),
        ).fetchall()


def recent_events(now, minutes=15):
    """Events already in progress after a short lock, call or restart."""
    if not DATABASE.is_file():
        return []
    end = now.astimezone(timezone.utc)
    start = end - timedelta(minutes=minutes)
    with closing(_connect()) as db:
        return db.execute(
            "SELECT id,title,happened FROM entries WHERE kind='event' AND happened>=? "
            "AND happened<=? AND (end_at IS NULL OR end_at>?) ORDER BY happened DESC LIMIT 32",
            (start.isoformat(timespec="seconds"), end.isoformat(timespec="seconds"), end.isoformat(timespec="seconds")),
        ).fetchall()


def read_entry(ident):
    if not DATABASE.is_file():
        return None
    with closing(_connect()) as db:
        return db.execute("SELECT kind,title,detail,happened,end_at FROM entries WHERE id=?", (ident,)).fetchone()


def save_workspace(name, apps):
    with closing(_connect()) as db, db:
        db.execute(
            "INSERT INTO workspaces VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET apps=excluded.apps",
            (name, json.dumps(apps, ensure_ascii=False)),
        )


def workspaces(name=None):
    if not DATABASE.is_file():
        return []
    with closing(_connect()) as db:
        rows = (db.execute("SELECT name, apps FROM workspaces WHERE name=?", (name,)) if name
                else db.execute("SELECT name, apps FROM workspaces ORDER BY name LIMIT 20"))
        return [(title, json.loads(apps)) for title, apps in rows]


def save_routine(name, steps):
    with closing(_connect()) as db, db:
        db.execute("INSERT INTO routines VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET steps=excluded.steps",
                   (name, json.dumps(steps, ensure_ascii=False)))


def routines():
    if not DATABASE.is_file():
        return {}
    with closing(_connect()) as db:
        return {name: json.loads(steps) for name, steps in db.execute(
            "SELECT name, steps FROM routines ORDER BY name")}


def event_feed(path):
    from icalendar import Calendar, Event

    cal = Calendar()
    cal.add("prodid", "-//JARVIS//Local calendar//EN")
    cal.add("version", "2.0")
    for ident, title, detail, start, end in list_entries("event", upcoming=True, limit=100):
        item = Event()
        item.add("uid", f"jarvis-local-{ident}@localhost")
        item.add("summary", title)
        item.add("description", detail)
        item.add("dtstart", datetime.fromisoformat(start))
        if end:
            item.add("dtend", datetime.fromisoformat(end))
        cal.add_component(item)
    path = Path(path)
    path.write_bytes(cal.to_ical())
    return path
