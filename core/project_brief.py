"""A short, read-only handover from the local job ledger."""

import re
from contextlib import closing
from datetime import datetime

from core import personal_memory, project_jobs


def _queue(now):
    # Select only the fields we can display. Never read prompt bodies, tool output or paths here.
    with closing(project_jobs._connect()) as db:
        return db.execute("""
            SELECT id, title, state, due, deadline FROM project_jobs
            WHERE state IN ('awaiting approval', 'awaiting prompt', 'queued', 'preparing', 'running', 'to do')
               OR (state IN ('failed', 'expired') AND updated >= :yesterday)
            ORDER BY CASE
                WHEN state IN ('awaiting approval','awaiting prompt') THEN 0
                WHEN state='queued' AND due <= :soon THEN 1
                WHEN state IN ('running','preparing') THEN 2
                WHEN state IN ('failed','expired') THEN 3
                WHEN state='queued' THEN 4 ELSE 5 END,
                CASE WHEN state='awaiting approval' THEN deadline
                     WHEN state IN ('failed','expired') THEN -updated ELSE due END, id
            LIMIT 5
        """, {"yesterday": now - 86400, "soon": now + 1800}).fetchall()


def _line(job, now, ar):
    title = " ".join(job["title"].split())
    if personal_memory.sensitive(title) or re.search(r"https?://|@|[\\/]", title):
        title = ""
    label = ("المهمة " if ar else "Job ") + str(job["id"])
    if title:
        label += " · " + title[:64].rstrip(" .")
    state = job["state"]
    if state == "queued":
        when = datetime.fromtimestamp(job["due"])
        if when <= now:
            detail = "حان موعدها ولسا بالدور" if ar else "is due and still queued"
        else:
            stamp = when.strftime("%H:%M" if when.date() == now.date() else "%d/%m/%Y %H:%M")
            detail = ("موعدها " if ar else "is scheduled for ") + stamp
    else:
        detail = {
            "awaiting approval": ("needs your approval", "بدها موافقتك"),
            "awaiting prompt": ("needs the message you want sent", "ناقصها نص الرسالة"),
            "preparing": ("is being prepared", "قيد التحضير"),
            "running": ("is in progress", "قيد التنفيذ"),
            "failed": ("failed", "ما نجحت"),
            "expired": ("expired", "انتهت مهلتها"),
            "to do": ("is open without a scheduled time", "لسا ما إلها موعد"),
        }[state][int(ar)]
    if state in {"awaiting prompt", "awaiting approval"}:
        limit = datetime.fromtimestamp(job["due"] if state == "awaiting prompt" else job["deadline"])
        if limit > now:
            stamp = limit.strftime("%H:%M" if limit.date() == now.date() else "%d/%m/%Y %H:%M")
            detail += (" قبل " if ar else " before ") + stamp
        else:
            detail = "مرّ الموعد. تحقق من الحالة" if ar else "is past the cutoff. Check its status"
    return f"{label} — {detail}."


def priorities(player=None, *, arabic=False, now=None):
    """Speak the lead item and a useful next step. Show the rest only on the local dashboard."""
    now = now or datetime.now()
    rows = _queue(now.timestamp())
    if not rows:
        return ("ما في مهام مفتوحة أو مشاكل جديدة بآخر يوم." if arabic else
                "No open jobs. No failed or expired jobs in the past 24 hours.")
    lines = [_line(row, now, arabic) for row in rows]
    if player:
        player.show_content("أولويات العمل" if arabic else "PROJECT PRIORITIES", "\n\n".join(lines))
    # Leave visual separators on the dashboard. Give the synthesizer natural pauses.
    lines = [line.replace(" · ", "، " if arabic else ", ").replace(" — ", " ") for line in lines]
    state = rows[0]["state"]
    if state in {"failed", "expired", "awaiting approval"}:
        return lines[0] + (" راجع التقرير قبل ما تقرر." if arabic else " I'd review the job report first.")
    if state == "awaiting prompt":
        return lines[0]
    return " ".join(lines[:2])
