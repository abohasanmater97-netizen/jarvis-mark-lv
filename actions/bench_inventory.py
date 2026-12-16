"""Review parts seen by the desk camera and store confirmed stock locally."""
from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "memory" / "inventory.db"


def _connect():
    DB.parent.mkdir(exist_ok=True)
    connection = sqlite3.connect(DB, timeout=5)
    connection.execute("""CREATE TABLE IF NOT EXISTS stock (
        ident TEXT NOT NULL, place TEXT NOT NULL, name TEXT NOT NULL, count INTEGER NOT NULL,
        PRIMARY KEY(ident, place))""")
    connection.execute("CREATE TABLE IF NOT EXISTS review (id INTEGER PRIMARY KEY CHECK(id=1), items TEXT)")
    return connection


def _rows(items, *, scan=False):
    if not isinstance(items, list) or len(items) > 32:
        raise ValueError("Supply up to 32 parts.")
    rows = []
    for item in items:
        name = " ".join(str(item.get("name") or "").split())[:95]
        count = item.get("count")
        location = " ".join(str(item.get("location") or ("Workbench" if scan else "Unsorted")).split())[:60]
        if not name or type(count) is not int or not 0 <= count <= 99999 or not location:
            raise ValueError("Each item needs a name, a location and a whole-number count.")
        rows.append({"name": name, "count": count, "location": location})
    return rows


def _scan(player):
    from actions.look import vision_answer
    from actions.screen_processor import _capture_camera

    data = (player.desk_snapshot(frozen=False) if player else None) or _capture_camera()[0]
    answer = vision_answer(data, "Count clearly visible, distinct electronic parts or workshop supplies. "
                           "Return only a JSON array of objects with name and integer count. "
                           "Use a general name if an exact part number is unclear. Omit uncertain counts.")
    fenced = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", answer, flags=re.DOTALL)
    return _rows(json.loads(fenced[1] if fenced else answer), scan=True)


def _summary(rows):
    return "\n".join(f'{item["count"]} × {item["name"]} · {item["location"]}' for item in rows)


def bench_inventory(parameters, player=None):
    action = parameters.get("action", "list")
    try:
        if action == "scan":
            rows = _scan(player)
            if not rows:
                return "I did not identify any countable parts in the current frame."
            with closing(_connect()) as db, db:
                db.execute("INSERT OR REPLACE INTO review VALUES (1, ?)", (json.dumps(rows),))
            reply = "Review the camera counts, then say save the bench inventory or correct a count.\n" + _summary(rows)
        elif action in {"save", "set"}:
            with closing(_connect()) as db, db:
                if action == "save":
                    # A repeated or concurrent save cannot apply an already consumed scan.
                    pending = db.execute("DELETE FROM review WHERE id=1 RETURNING items").fetchone()
                    if not pending:
                        return "There is no camera scan awaiting review."
                    rows = _rows(parameters["items"] if "items" in parameters else json.loads(pending[0]))
                else:
                    rows = _rows(parameters.get("items", []))
                for item in rows:
                    db.execute("""INSERT INTO stock VALUES (?, ?, ?, ?)
                               ON CONFLICT(ident, place) DO UPDATE SET name=excluded.name, count=excluded.count""",
                               (item["name"].casefold(), item["location"].casefold(), item["name"], item["count"]))
                reply = f"Saved stock counts for {len(rows)} parts."
        else:
            with closing(_connect()) as db:
                query = str(parameters.get("query", "")).casefold()
                rows = [{"name": name, "count": count, "location": place}
                        for name, count, place in db.execute(
                            "SELECT name, count, place FROM stock WHERE instr(ident, ?) > 0 AND count > 0 ORDER BY ident LIMIT 80",
                            (query,))]
            reply = _summary(rows) or "No matching parts are in the inventory."
        if player:
            player.show_content("WORKBENCH INVENTORY", reply)
        return reply
    except (TypeError, ValueError, AttributeError, sqlite3.Error):
        return "The inventory entries could not be read. Use a part name and a whole-number count."
    except Exception:
        return "The workbench scan could not finish. Check the camera and selected vision model."


TOOL = {
    "name": "bench_inventory",
    "description": "Scan visible workbench supplies on request, show proposed counts for review, save the latest scan only "
                   "when explicitly asked, set corrected stock totals by name and location, or list/search existing stock.",
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "enum": ["scan", "save", "set", "list"]},
        "query": {"type": "STRING"},
        "items": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "name": {"type": "STRING"}, "count": {"type": "INTEGER"}, "location": {"type": "STRING"},
        }, "required": ["name", "count"]}},
    }, "required": ["action"]},
    "handler": bench_inventory,
}
