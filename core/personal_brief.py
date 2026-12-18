"""Read-only sources for the assistant's personal briefing."""
from __future__ import annotations

import hashlib
import imaplib
import json
import os
import ssl
import subprocess
from datetime import date, datetime, timedelta
from email import policy
from email.parser import BytesParser
from pathlib import Path

import requests

from core.local_organizer import list_entries
from memory.config_manager import BASE_DIR

CONFIG = BASE_DIR / "config" / "personal.json"
STATE = BASE_DIR / "memory" / "brief-seen.json"


def settings():
    if not CONFIG.is_file():
        return {}
    value = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError("config/personal.json must contain a JSON object.")
    return value


def _clean(value):
    return " ".join(str(value or "").split())[:220]


def _git(path, *args):
    result = subprocess.run(
        ["git", "--no-pager", "-C", str(path), *args], capture_output=True,
        text=True, encoding="utf-8", errors="replace", timeout=8, check=True,
    )
    return result.stdout.strip()


def _folder_project(folder):
    ignored = {".git", ".venv", "__pycache__", "node_modules", "build", "dist", "memory", "config"}
    files = []
    for root, directories, names in os.walk(folder, followlinks=False):
        directories[:] = [name for name in directories if name not in ignored and not name.startswith(".")]
        for name in names:
            path = Path(root, name)
            if not name.startswith(".") and path.suffix not in {".pyc", ".log", ".tmp"}:
                try:
                    files.append((path.stat().st_mtime_ns, path))
                except OSError:
                    continue
        if len(files) >= 5000:
            break
    if not files:
        return None
    modified, latest = max(files)
    stamp = datetime.fromtimestamp(modified / 1e9).strftime("%Y-%m-%d %H:%M:%S")
    return f"{folder.name} · {_clean(latest.relative_to(folder))} updated {stamp}"


def projects(paths):
    rows = []
    for raw in paths[:12]:
        folder = Path(raw).expanduser()
        if not folder.is_absolute():
            folder = BASE_DIR / folder
        try:
            if not folder.is_dir():
                raise FileNotFoundError()
            revision = _git(folder, "log", "-1", "--format=%h %s")
            changes = _git(folder, "status", "--porcelain=v1", "--untracked-files=normal")
            rows.append(f"{folder.name} · {_clean(revision)} · {len(changes.splitlines())} local changes")
        except subprocess.CalledProcessError:
            try:
                row = _folder_project(folder)
                if row:
                    rows.append(row)
            except OSError:
                rows.append(f"{folder.name} · folder unavailable")
        except (OSError, subprocess.TimeoutExpired):
            rows.append(f"{folder.name} · folder unavailable")
    return rows


def school(source, today=None):
    from icalendar import Calendar

    if source.startswith("https://"):
        with requests.get(source, timeout=(5, 12), stream=True) as response:
            response.raise_for_status()
            data = bytearray()
            for chunk in response.iter_content(65536):
                data.extend(chunk)
                if len(data) > 8_000_000:
                    raise ValueError("School calendar is too large.")
    else:
        path = Path(source).expanduser()
        if not path.is_absolute():
            path = BASE_DIR / path
        with path.open("rb") as stream:
            data = stream.read(8_000_001)
        if len(data) > 8_000_000:
            raise ValueError("School calendar is too large.")
    today = today or date.today()
    entries = set()
    for event in Calendar.from_ical(bytes(data)).walk():
        if event.name not in {"VEVENT", "VTODO"} or str(event.get("STATUS", "")).upper() in {"CANCELLED", "COMPLETED"}:
            continue
        start = event.get("DUE") or event.get("DTSTART")
        if start is None:
            continue
        when = start.dt
        if isinstance(when, datetime):
            when = when.astimezone().date() if when.tzinfo else when.date()
        if isinstance(when, date) and today <= when <= today + timedelta(days=14):
            entries.add((when, _clean(event.get("SUMMARY")) or "School item"))
    return [f"{when:%a %d %b} · {title}" for when, title in sorted(entries)[:12]]


def unread(host, user):
    password = os.getenv("MARK_LV_IMAP_PASSWORD")
    if not password:
        raise ValueError("Set MARK_LV_IMAP_PASSWORD for the configured mailbox.")
    rows = []
    with imaplib.IMAP4_SSL(host, ssl_context=ssl.create_default_context(), timeout=12) as inbox:
        inbox.login(user, password)
        status, _ = inbox.select("INBOX", readonly=True)
        if status != "OK":
            raise ValueError("Inbox unavailable.")
        status, result = inbox.uid("search", None, "UNSEEN")
        if status != "OK":
            raise ValueError("Could not check for unread mail.")
        for uid in reversed(result[0].split()[-12:]):
            status, parts = inbox.uid("fetch", uid, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])")
            if status != "OK":
                continue
            raw = next((part[1] for part in parts if isinstance(part, tuple)), None)
            if raw is not None:
                item = BytesParser(policy=policy.default).parsebytes(raw)
                rows.append(f"{_clean(item.get('From'))} · {_clean(item.get('Subject')) or '(no subject)'}")
    return rows


def collect(config):
    from core.project_updates import latest_releases

    enabled = {
        "Projects": (projects, [config["projects"]]) if config.get("projects") else None,
        "School": (school, [config["school_calendar"]]) if config.get("school_calendar") else None,
        "Unread email": (unread, [config["imap_host"], config["imap_user"]])
        if config.get("imap_host") and config.get("imap_user") else None,
        "Project technology news": (latest_releases, [config["project_release_sources"]]) if config.get("project_release_sources") else None,
    }
    sections, errors = {}, {}
    for name, source in enabled.items():
        if source is None:
            continue
        function, args = source
        try:
            sections[name] = function(*args)
        except Exception as exc:
            errors[name] = f"Source unavailable ({type(exc).__name__})"
            # Do not include URLs, credentials, or mailbox server responses in logs.
    if config.get("windows_sources") or config.get("ai_chat_sources"):
        from core.windows_sources import observed_sources

        try:
            windows_sections, windows_errors = observed_sources(config)
            sections.update(windows_sections)
            errors.update(windows_errors)
        except Exception as exc:
            errors["Windows sources"] = f"Browser views unavailable ({type(exc).__name__})"
    events = list_entries("event", upcoming=True)
    if events:
        sections["Local calendar"] = [
            f"{datetime.fromisoformat(when).astimezone():%a %d %b %H:%M} · {title}"
            for _, title, _, when, _ in events
        ]
    from core import project_jobs

    queued = [job for job in project_jobs.jobs(limit=40) if job["state"] in {"queued", "preparing", "running", "awaiting approval"}]
    if queued:
        sections["Scheduled work"] = [f"#{job['id']} · {job['title']} · {job['state']} · {job['due']}" for job in queued[:12]]
    return sections, errors


def digest(sections):
    body = []
    for name, entries in sections.items():
        lines = "\n".join(f"• {entry}" for entry in entries) or "Nothing to report."
        body.append(f"{name}\n{lines}")
    return "\n\n".join(body)


def check_changes(config):
    sections, errors = collect(config)
    try:
        previous = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        previous = None
    current = {name: [hashlib.sha256(row.encode()).hexdigest() for row in rows]
               for name, rows in sections.items()}
    changes = {}
    if previous is not None:
        changes = {
            name: [row for row, mark in zip(rows, current[name]) if mark not in previous[name]]
            for name, rows in sections.items() if name in previous
        }
        current = {**previous, **current}
    return {name: rows for name, rows in changes.items() if rows}, current, errors


def remember_seen(current):
    STATE.parent.mkdir(exist_ok=True)
    temporary = STATE.with_suffix(".tmp")
    temporary.write_text(json.dumps(current), encoding="utf-8")
    temporary.replace(STATE)
