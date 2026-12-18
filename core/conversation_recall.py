"""Persistent local conversation history and lightweight relevant-turn retrieval."""
import re
import time
from contextlib import closing

from core import local_organizer


def _connect():
    db = local_organizer._connect()
    db.execute("CREATE TABLE IF NOT EXISTS conversation_turns (id INTEGER PRIMARY KEY, "
               "happened REAL NOT NULL, request TEXT NOT NULL, reply TEXT NOT NULL)")
    return db


def save(request, reply):
    if not request or not reply:
        return
    with closing(_connect()) as db, db:
        db.execute("INSERT INTO conversation_turns (happened, request, reply) VALUES (?, ?, ?)",
                   (time.time(), request[:12000], reply[:12000]))


def recent(limit=8):
    with closing(_connect()) as db:
        rows = db.execute("SELECT request, reply FROM conversation_turns WHERE id > COALESCE("
                          "(SELECT MAX(id) FROM conversation_turns WHERE request=''), 0) ORDER BY id DESC LIMIT ?",
                          (limit,)).fetchall()
    return [message for request, reply in reversed(rows) for message in
            ({"role": "user", "content": request}, {"role": "assistant", "content": reply})]


def recall(query, limit=5):
    stop = {"about", "what", "where", "when", "which", "that", "this", "remember", "jarvis", "recall", "please", "tell", "with", "from"}
    terms = list(dict.fromkeys(word for word in re.findall(r"[^\W_]+", query.casefold())
                               if len(word) >= 3 and word not in stop))[:8]
    if not terms:
        with closing(_connect()) as db:
            return db.execute("SELECT happened, request, reply FROM conversation_turns WHERE request<>'' "
                              "ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    clauses = " OR ".join("(request LIKE ? OR reply LIKE ?)" for _ in terms)
    arguments = [f"%{word}%" for word in terms for _ in range(2)]
    with closing(_connect()) as db:
        rows = db.execute(f"SELECT happened, request, reply FROM conversation_turns WHERE {clauses} "
                          "ORDER BY id DESC LIMIT 100", arguments).fetchall()
    rows.sort(key=lambda row: sum(word in (row[1] + " " + row[2]).casefold() for word in terms), reverse=True)
    return rows[:limit]


def reset_context():
    with closing(_connect()) as db, db:
        db.execute("INSERT INTO conversation_turns (happened, request, reply) VALUES (?, '', '')", (time.time(),))
