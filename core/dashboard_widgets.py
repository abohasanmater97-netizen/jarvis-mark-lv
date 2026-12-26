"""Local dashboard data. Each named tracker owns its own daily history."""

from __future__ import annotations

import csv
import io
import os
import re
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path

DATABASE = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "MARK LV" / "widgets.db"
DEFAULT = "Daily habits"


def tracker(name=DEFAULT, *, add=(), change=None, today=None):
    today = today or date.today()
    days = [(today - timedelta(days=d)).isoformat() for d in reversed(range(7))]
    name = " ".join(name.split()) or DEFAULT
    items = [" ".join(i.split()) for i in add if i.strip()]
    if len(name) > 56 or len(items) > 30 or any(len(i) > 100 for i in items):
        raise ValueError("Use up to 30 short labels and a short tracker title.")
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DATABASE, timeout=1)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS habits (
                   id INTEGER PRIMARY KEY, board TEXT, label TEXT, key TEXT, UNIQUE(board,key))""")
        db.execute("CREATE TABLE IF NOT EXISTS checks (id INTEGER, day TEXT, PRIMARY KEY(id,day))")
        key = name.casefold()
        for label in items:
            db.execute(
                "INSERT OR IGNORE INTO habits(board,label,key) VALUES(?,?,?)", (key, label, label.casefold())
            )
        rows = db.execute("SELECT id,label FROM habits WHERE board=? ORDER BY id", (key,)).fetchall()
        if len(rows) > 50:
            raise ValueError("This tracker is full. Create another named tracker.")
        if change:
            label, checked = change
            matches = [
                i
                for n, (i, text) in enumerate(rows, 1)
                if (str(n) == label if label.isdecimal() else text.casefold() == label.casefold())
            ]
            if len(matches) != 1:
                raise ValueError("Use the item number or its exact name from the tracker.")
            db.execute(
                "INSERT OR IGNORE INTO checks VALUES(?,?)"
                if checked
                else "DELETE FROM checks WHERE id=? AND day=?",
                (matches[0], days[-1]),
            )
        history = set(
            db.execute(
                """SELECT id,day FROM checks JOIN habits USING(id)
                                 WHERE board=? AND day BETWEEN ? AND ?""",
                (key, days[0], days[-1]),
            )
        )
    return [(label, [(i, day) in history for day in days]) for i, label in rows]


def daily_metrics(raw):
    """Read date-by-metric exports including Excel UTF-16 and a leading report title."""
    if len(raw) > 2_000_000:
        raise ValueError("Choose a CSV export smaller than 2 MB.")
    text = raw.decode("utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")
    for delimiter in (",", ";", "\t"):
        rows = csv.reader(io.StringIO(text), delimiter=delimiter)
        header = next((r for r in rows if len(r) > 1 and r[0].strip().casefold() in ("date", "day")), None)
        if header:
            break
    if not header:
        raise ValueError("Choose a daily CSV with Date first, followed by numeric columns.")
    values = {}
    for row in rows:
        if not row:
            continue
        for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
            try:
                day = datetime.strptime(row[0].strip()[:10], fmt).date()
                break
            except ValueError:
                continue
        else:
            continue
        metrics = {}
        for field, value in zip(header[1:13], row[1:13]):
            value = value.strip().replace(",", "")
            if field.strip() and re.fullmatch(r"-?\d{1,14}(?:\.\d+)?", value):
                metrics[field.strip()[:48]] = float(value)
        if metrics:
            if day in values:
                raise ValueError("Choose an export with one row per day.")
            values[day] = metrics
    if not values:
        raise ValueError("No daily figures found. Use YYYY-MM-DD dates and numeric values.")
    last = max(values)
    return {last - timedelta(days=i): values.get(last - timedelta(days=i), {}) for i in reversed(range(7))}
