"""Persistent morning receipts for overnight project work."""

from __future__ import annotations

import os
import re
import time
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

from core import night_work, project_jobs, upgrade_writer


def validate(root, goal):
    if root == Path(root.anchor) or root == Path.home() or not root.is_dir():
        raise ValueError("Choose a single project directory.")
    if goal:
        try:
            upgrade_writer.validate_goal(goal)
        except upgrade_writer.UpgradeError as exc:
            raise ValueError(str(exc)) from None


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS mission_receipts (
        job INTEGER PRIMARY KEY, morning REAL NOT NULL, delivered REAL)""")


def register(db, ident, due):
    start = datetime.fromtimestamp(due)
    morning = start.replace(hour=6, minute=0, second=0, microsecond=0)
    if morning <= start:
        morning += timedelta(days=1)
    schema(db)
    db.execute("INSERT INTO mission_receipts(job,morning) VALUES (?,?)", (ident, morning.timestamp()))


def queue(project, goal="", when=""):
    project = project.strip().strip('"')
    if project.casefold() in {"jarvis", "جارڤيس", "جارفيس"}:
        project = str(night_work.ROOT)
    elif project.casefold() in {"forma", "فورما"} and (night_work.ROOT / "dashboard/forma").is_dir():
        project = str(night_work.ROOT / "dashboard/forma")
    ident = project_jobs.create("project", "", project=project, when=when, night_goal=goal)
    row = project_jobs.job(ident)
    return (
        f"Night mission #{ident} · {Path(str(project)).name} · {row['state']} · {row['due']}. "
        + ("Codex draft requested. " if goal else "Local maintenance. ")
        + f"Originals stay untouched. Ask for your morning report or use /job {ident}."
    )


def rows(*, pending=False, now=None, ident=None):
    stamp = time.time() if now is None else now
    with closing(project_jobs._connect()) as db, db:
        schema(db)
        query = (
            "SELECT j.*, r.morning FROM project_jobs j JOIN mission_receipts r ON j.id=r.job "
            "WHERE j.kind='project'"
        )
        args = []
        if pending:
            query += (
                " AND r.delivered IS NULL AND r.morning<=? AND j.updated>=? "
                "AND j.state IN ('completed','failed','expired','cancelled','awaiting approval')"
            )
            args.extend([stamp, stamp - 7 * 86400])
        if ident is not None:
            query += " AND j.id=?"
            args.append(ident)
        return db.execute(query + " ORDER BY j.updated DESC LIMIT 8", args).fetchall()


def delivered(records):
    with closing(project_jobs._connect()) as db, db:
        db.executemany(
            "UPDATE mission_receipts SET delivered=? WHERE job=? "
            "AND EXISTS (SELECT 1 FROM project_jobs WHERE id=? AND state=? AND updated=?)",
            [
                (time.time(), row["id"], row["id"], row["state"], row["updated"])
                for row in records
                if row["state"] in project_jobs.TERMINAL or row["state"] == "awaiting approval"
            ],
        )


def briefing(records):
    cards, spoken = [], []
    for row in records:
        state, ident = row["state"], row["id"]
        latest = project_jobs.public(row)["latest"]
        name = Path(row["project"]).name
        title = f"#{ident}   {name}   /   {state.upper()}"
        if state == "completed":
            detail = latest.splitlines()[0] if latest else "Open the full report."
            lines = latest.splitlines()
            detail += "\n" + "\n".join(lines[1:4])[:260]
            detail += f"\n/mission open {ident}   ·   Review the output folder"
            speech = f"{name}. {latest.splitlines()[0]}" if latest else f"{name} finished."
        else:
            detail = (latest[:240] or "Waiting for the project worker.") + f"\n/job {ident}"
            speech = f"{name} is {state}. See job {ident}."
        cards.append(title + "\n" + detail.strip())
        spoken.append(speech)
    if not cards:
        return "No overnight missions yet.", "No overnight missions yet."
    voice = " ".join(spoken[:3])
    if any(row["state"] == "completed" for row in records):
        voice += " The originals are unchanged."
    if len(spoken) > 3:
        voice += f" Plus {len(spoken) - 3} more on the dashboard."
    return "\n\n".join(cards), voice


def report(player, ident=None, *, acknowledge=True):
    records = rows(ident=ident)
    if not records and ident is None:
        return "No overnight project missions yet. Use /jobs for other saved work."
    if not records:
        return "No overnight mission matches that job number."
    text, line = briefing(records)
    player.show_content("NIGHT MISSIONS", text)
    if acknowledge:
        delivered(records)
    return line


def open_result(ident):
    records = rows(ident=ident)
    folder = night_work.OUTPUT / str(ident)
    if not records or records[0]["state"] != "completed" or not (folder / "REPORT.txt").is_file():
        return "No finished output folder for that mission. Check the job report."
    if os.name == "nt":
        os.startfile(folder)
        return f"Opened the local review folder for mission {ident}."
    return str(folder)


def recent_input():
    """Use only elapsed Windows idle time. Never read keys or screen content."""
    if os.name != "nt":
        return False
    import ctypes
    from ctypes import wintypes

    class Info(ctypes.Structure):
        _fields_ = [("size", wintypes.UINT), ("stamp", wintypes.DWORD)]

    info = Info(ctypes.sizeof(Info), 0)
    return (
        bool(ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)))
        and ((ctypes.windll.kernel32.GetTickCount() - info.stamp) & 0xFFFFFFFF) < 90000
    )


def phrase(text):
    clean = re.sub(r"^(?:please |can you )", "", text)
    if clean in {
        "morning mission report",
        "morning report",
        "give me my morning report",
        "what did you do last night",
        "what did you do while i was sleeping",
        "what did you do overnight",
        "what did you do while i slept",
        "i'm awake",
        "i am awake",
        "شو عملت وأنا نايم",
        "شو عملت وانا نايم",
        "تقرير الصبح",
    }:
        return "/mission morning"
    match = re.fullmatch(
        r"(?:(?:start|run) (?:an? )?(?:overnight|night) mission (?:on|for)|"
        r"work on|اشتغل على) (?:my project |project )?(.+?)"
        r" (?:while i sleep|overnight|tonight|وانا نايم|وأنا نايم)",
        clean,
    )
    if not match:
        match = re.fullmatch(r"(?:start|run) (?:an? )?(?:overnight|night) mission (?:on|for) (.+)", clean)
    if match:
        return "/mission night " + match[1]
    match = re.fullmatch(
        r"(?:start |run )?(?:an? )?codex (?:overnight )?mission (?:on|for) (.+?)[,:] (.+)", clean
    )
    if match:
        return "/mission codex " + match[1] + " | " + match[2]
    if match := re.fullmatch(
        r"(?:open|show) (?:the )?(?:output|files|results) for (?:mission|job) #?(\d+)", clean
    ):
        return "/mission open " + match[1]
    if match := re.fullmatch(r"(?:stop|cancel) (?:night |overnight )?mission #?(\d+)", clean):
        return "/mission cancel " + match[1]
