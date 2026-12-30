"""Persistent local conversation history and lightweight relevant-turn retrieval."""
import re
import time
import sqlite3
from datetime import datetime, timedelta
from contextlib import closing

from core import local_organizer, personal_memory


def _connect():
    db = local_organizer._connect()
    db.execute("CREATE TABLE IF NOT EXISTS conversation_turns (id INTEGER PRIMARY KEY, "
               "happened REAL NOT NULL, request TEXT NOT NULL, reply TEXT NOT NULL)")
    return db


def save(request, reply):
    if (not request or not reply or personal_memory.sensitive(request) or personal_memory.sensitive(reply)
            or request.startswith(("/profile", "/schedule-ai", "/recall", "/job", "/send ", "/learning-profile"))
            or personal_memory.parse(request)):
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


def _indexed(db):
    """Build the optional SQLite full-text index once, including pre-upgrade turns."""
    if not db.execute("SELECT sqlite_compileoption_used('ENABLE_FTS5')").fetchone()[0]:
        return False
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='turn_search'").fetchone():
        return True
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='turn_search'").fetchone():
            db.execute("CREATE VIRTUAL TABLE turn_search USING fts5(request,reply,content='conversation_turns', content_rowid='id')")
            db.execute("CREATE TRIGGER index_turn AFTER INSERT ON conversation_turns BEGIN "
                       "INSERT INTO turn_search(rowid,request,reply) VALUES(new.id,new.request,new.reply); END")
            db.execute("INSERT INTO turn_search(turn_search) VALUES('rebuild')")
    return True


def recall(query, limit=5):
    results = _lexical(query, limit)
    # Keep exact matches first. Don't broaden date filters or Arabic queries
    # with an English embedding model.
    if (len(results) >= limit or not re.search(r"[a-zA-Z]{3}", query)
            or re.search(r"\b(today|yesterday)\b|[\u0600-\u06ff]", query, re.I)):
        return results
    try:
        from core.semantic_recall import search
        with closing(_connect()) as db:
            related = search(db, query, limit)
        for row in related:
            if row not in results:
                results.append(row)
    except Exception as exc:
        print(f"[Recall] Semantic search unavailable ({type(exc).__name__})")
    return results[:limit]


def _lexical(query, limit=5):
    stop = {"about", "what", "where", "when", "which", "that", "this", "remember", "jarvis", "recall",
            "please", "tell", "with", "from", "did", "the", "you", "talk", "discuss", "discussed",
            "last", "time", "our", "earlier", "previous", "شو", "حكينا", "عن", "قبل"}
    words = re.findall(r"[^\W_]+", query.casefold())
    days = {"yesterday": 1, "امبارح": 1, "مبارح": 1, "أمس": 1, "today": 0, "اليوم": 0}
    day = next((days[w] for w in words if w in days), None)
    terms = list(dict.fromkeys(w for w in words if len(w) >= 2 and w not in stop and w not in days))[:10]
    filters = ["request<>''"]
    args = []
    if day is not None:
        start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=day)
        filters.append("happened>=? AND happened<?")
        args.extend([start.timestamp(), (start + timedelta(days=1)).timestamp()])
    where = " AND ".join(filters)
    columns = "SELECT happened, t.request, t.reply FROM conversation_turns AS t"
    with closing(_connect()) as db:
        if not terms:
            return db.execute(f"{columns} WHERE {where} ORDER BY t.id DESC LIMIT ?", [*args, limit]).fetchall()
        try:
            if _indexed(db):
                # Only tokenized words enter the FTS syntax. Prefer the user's words.
                match = " OR ".join(f'"{term}"*' for term in terms)
                return db.execute(
                    f"{columns} JOIN turn_search ON turn_search.rowid=t.id WHERE t.{where} AND turn_search MATCH ? "
                    "ORDER BY bm25(turn_search, 3, 1), t.id DESC LIMIT ?", [*args, match, limit]).fetchall()
        except sqlite3.OperationalError:
            pass
        clauses = " OR ".join("(request LIKE ? OR reply LIKE ?)" for _ in terms)
        args.extend(f"%{word}%" for word in terms for _ in range(2))
        rows = db.execute(f"{columns} WHERE {where} AND ({clauses}) ORDER BY id DESC LIMIT 100", args).fetchall()
    rows.sort(key=lambda row: sum(word in (row[1] + " " + row[2]).casefold() for word in terms), reverse=True)
    return rows[:limit]


def reset_context():
    with closing(_connect()) as db, db:
        db.execute("INSERT INTO conversation_turns (happened, request, reply) VALUES (?, '', '')", (time.time(),))
