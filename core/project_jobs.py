"""Durable, bounded local project jobs, reminders, and meeting launches."""

from __future__ import annotations

import ast
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from core import local_organizer, personal_brief

TERMINAL = ("completed", "failed", "cancelled", "expired")
STEPS = ("review", "plan", "test", "build", "approval")
MEETING_HOSTS = ("meet.google.com", "zoom.us", "zoom.com", "webex.com", "meet.jit.si")
SKIP = {".git", ".venv", "venv", "node_modules", "__pycache__", ".idea", "dist", "build", ".next"}
SOURCE = {".py", ".js", ".ts", ".tsx", ".jsx", ".rs", ".go", ".cs", ".java", ".cpp", ".c"}


_schema_lock = threading.Lock()


def _connect():
    db = local_organizer._connect()
    db.row_factory = sqlite3.Row
    db.execute("""
        CREATE TABLE IF NOT EXISTS project_jobs (
            id INTEGER PRIMARY KEY, title TEXT NOT NULL, kind TEXT NOT NULL, project TEXT NOT NULL,
            plan TEXT NOT NULL, state TEXT NOT NULL, next_step INTEGER NOT NULL DEFAULT 0,
            due REAL NOT NULL, deadline REAL NOT NULL, results TEXT NOT NULL DEFAULT '[]',
            notified INTEGER NOT NULL DEFAULT 0, updated REAL NOT NULL, created REAL
        )
    """)
    # An older job's last update is not necessarily its submission date.
    with _schema_lock:
        if not any(col[1] == "created" for col in db.execute("PRAGMA table_info(project_jobs)")):
            with db:
                db.execute("BEGIN IMMEDIATE")
                if not any(col[1] == "created" for col in db.execute("PRAGMA table_info(project_jobs)")):
                    db.execute("ALTER TABLE project_jobs ADD COLUMN created REAL")
    return db


def available_projects():
    configured = personal_brief.settings().get("projects", [])
    root = Path(__file__).resolve().parent.parent
    parents = [Path(item).expanduser() for item in configured if isinstance(item, str)]
    projects = {root}
    for parent in parents:
        try:
            if not parent.is_dir():
                continue
            projects.add(parent.resolve())
            projects.update(child.resolve() for child in parent.iterdir()
                            if child.is_dir() and not child.name.startswith(".") and child.name not in SKIP)
        except OSError:
            continue
    return sorted(projects, key=lambda item: (item.name.casefold(), str(item).casefold()))


def resolve_project(value):
    value = str(value or "").strip()
    if not value:
        raise ValueError("Give a project folder or the name of a tracked project.")
    candidate = Path(value).expanduser()
    if candidate.is_absolute():
        if candidate.is_dir():
            return candidate.resolve()
        raise ValueError("The project folder does not exist.")
    options = [p for p in available_projects() if p.name.casefold() == value.casefold()]
    if len(options) == 1:
        return options[0]
    if len(options) > 1:
        raise ValueError("There are several projects with that name. Give the full folder path.")
    raise ValueError("Project not found. Use its full directory path or list tracked projects.")


def _timestamp(value, fallback):
    return local_organizer.local_date(value).timestamp() if value else fallback


def meeting_url(value):
    url = str(value or "").strip()
    parsed = urlsplit(url)
    host = (parsed.hostname or "").casefold()
    if (parsed.scheme != "https" or parsed.username or parsed.password or parsed.port not in {None, 443}
            or not any(host == domain or host.endswith("." + domain) for domain in MEETING_HOSTS)
            or parsed.path in {"", "/"}):
        raise ValueError("Give an HTTPS invitation for Google Meet, Zoom, Webex, or Jitsi.")
    return url


def create(kind, title, *, project="", steps=None, when="", until="", detail="", guest=False, duration=60,
           provider="", prompt="", draft=False, app="", routine="", night_goal=None):
    now = time.time()
    due = _timestamp(when, now)
    if due < now - 60:
        raise ValueError("The scheduled time has already passed.")
    deadline = _timestamp(until, due + (12 * 3600 if kind == "project" else 900 if kind == "meeting" else 86400))
    if deadline <= max(due, now) or deadline - due > 7 * 86400:
        raise ValueError("The deadline must be after the start and within seven days.")
    title = " ".join(str(title or "").split())
    if kind in {"todo", "reminder"} and len(title) > 500:
        raise ValueError("Please shorten the task to 500 characters or split it into smaller tasks.")
    if kind not in {"todo", "reminder"}:
        title = title[:140]
    project = project or ""
    if kind == "project":
        project = str(resolve_project(project))
        if night_goal is not None:
            from core.night_mission import validate
            validate(Path(project), night_goal)
            title = "Night mission · " + Path(project).name
            steps = [{"kind": "night", "detail": night_goal}]
        elif steps is None:
            steps = [{"kind": "review"}]
        if not isinstance(steps, list) or not 1 <= len(steps) <= 12:
            raise ValueError("A project job needs one to twelve steps.")
        plan = []
        for step in steps:
            if night_goal is not None:
                plan.append(step)
                continue
            if not isinstance(step, dict) or step.get("kind") not in STEPS:
                raise ValueError("Project steps can review, plan, test, build, or pause for approval.")
            instruction = str(step.get("detail") or "").strip()[:280]
            plan.append({"kind": step["kind"], "detail": instruction})
        title = title or Path(project).name
    elif kind == "meeting":
        if not when:
            raise ValueError("Give the date and time of the meeting.")
        title = title or "Meeting"
        plan = [{"kind": "meeting", "detail": meeting_url(detail)}]
        if guest:
            from core.jitsi_guest import room_name

            room_name(detail)
            duration = int(duration)
            if not 1 <= duration <= 240:
                raise ValueError("Choose a meeting duration from one to 240 minutes.")
            plan[0].update(guest=True, duration=duration)
    elif kind == "todo":
        if not title or when or until:
            raise ValueError("Give a task without a time, or use a timed reminder.")
        plan = [{"kind": "todo", "detail": title}]
    elif kind == "reminder":
        if not title or not when:
            raise ValueError("Give a reminder and a date and time.")
        plan = [{"kind": "reminder", "detail": title}]
    elif kind == "prompt":
        from core.ai_chat_windows import PROVIDERS

        provider = str(provider or "").casefold()
        if (not when or provider not in PROVIDERS or not isinstance(prompt, str)
                or (not draft and not 1 <= len(prompt.strip()) <= 16000)):
            raise ValueError("Give a scheduled local time, AI service, and the exact message to send.")
        title = title or f"Send prompt to {provider}"
        plan = [{"kind": "prompt", "provider": provider, "detail": prompt}]
    elif kind == "workflow":
        if not when:
            raise ValueError("Give the date and time to run the workflow.")
        if routine:
            from actions.routines import BUILT_INS, _action, _plan

            saved = next(((name, steps) for name, steps in (BUILT_INS | local_organizer.routines()).items()
                          if name.casefold() == routine.casefold()), None)
            if saved is None:
                raise ValueError("Choose an existing named routine.")
            title = title or saved[0]
            plan = [{"kind": "action", "tool": tool, "parameters": parameters}
                    for tool, parameters in (_action(key, value) for key, value in _plan(saved[1]))]
        elif isinstance(app, str) and re.fullmatch(r"[\w .-]{1,100}", app):
            title = title or f"Open {app}"
            plan = [{"kind": "action", "tool": "open_app", "parameters": {"app_name": app}}]
        else:
            raise ValueError("Choose a named routine or installed application.")
    else:
        raise ValueError("Unknown job type.")
    state = "to do" if kind == "todo" else "awaiting prompt" if kind == "prompt" and draft else "queued"
    encoded = json.dumps(plan, ensure_ascii=False)
    with closing(_connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        # A repeated transcript or tool call should only queue one copy.
        if night_goal is not None and kind == "project":
            duplicate = db.execute(
                "SELECT id FROM project_jobs WHERE kind='project' AND project=? AND plan=? "
                "AND (state IN ('queued','running','awaiting approval') OR created>?) ORDER BY id DESC LIMIT 1",
                (project, encoded, now - 30),
            ).fetchone()
            if duplicate:
                return duplicate["id"]
        if kind == "todo" or when:
            duplicate = db.execute(
                "SELECT id FROM project_jobs WHERE kind=? AND project=? AND plan=? AND state=? "
                "AND (kind='todo' OR (due=? AND deadline=?)) LIMIT 1",
                (kind, project, encoded, state, due, deadline),
            ).fetchone()
            if duplicate:
                return duplicate["id"]
        row = db.execute(
            "INSERT INTO project_jobs (title, kind, project, plan, state, due, deadline, updated, created) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (title, kind, project, encoded, state, due, deadline, now, now),
        )
        if night_goal is not None and kind == "project":
            from core.night_mission import register
            register(db, row.lastrowid, due)
        return int(row.lastrowid)


def set_reminder(ident, when, *, recent=False):
    """Attach or move an alert. A task title can never become executable code."""
    due = _timestamp(when, 0)
    with closing(_connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if recent:
            candidates = db.execute("SELECT id FROM project_jobs WHERE state='to do' AND created>=? "
                                    "ORDER BY id DESC LIMIT 2", (time.time()-600,)).fetchall()
            if len(candidates) != 1 or candidates[0]["id"] != db.execute("SELECT max(id) FROM project_jobs").fetchone()[0]:
                raise ValueError("Which task? Say 'Remind me about task 3 at 6 pm' using the number in /jobs.")
            ident = candidates[0]["id"]
        row = db.execute("SELECT * FROM project_jobs WHERE id=? AND "
                         "((kind='todo' AND state='to do') OR (kind='reminder' AND state='queued'))",
                         (ident,)).fetchone()
        if not row:
            raise ValueError("Choose an open to-do or a queued reminder by number.")
        now = time.time()
        if due <= now:
            raise ValueError("Choose a future date and time.")
        plan = json.dumps([{"kind": "reminder", "detail": row["title"]}], ensure_ascii=False)
        db.execute("UPDATE project_jobs SET kind='reminder', plan=?, state='queued', due=?, deadline=?, "
                   "updated=?, notified=0, results=? WHERE id=?",
                   (plan, due, due + 86400, now, _result(row, f"Reminder set for {_fmt(due)}."), ident))
    return ident, row["title"], _fmt(due)


def fill_prompt(ident, prompt):
    if not isinstance(prompt, str) or not 1 <= len(prompt.strip()) <= 16000:
        raise ValueError("Provide the exact message to send.")
    with closing(_connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM project_jobs WHERE id=? AND state='awaiting prompt'", (ident,)).fetchone()
        if row is None or row["due"] <= time.time():
            raise ValueError("This job is not waiting for a message at a future time. Create a new scheduled job.")
        plan = json.loads(row["plan"])
        plan[0]["detail"] = prompt
        db.execute("UPDATE project_jobs SET plan=?, state='queued', updated=?, notified=0 WHERE id=?",
                   (json.dumps(plan, ensure_ascii=False), time.time(), ident))
        return public(row)["due"]


def _fmt(timestamp):
    return datetime.fromtimestamp(timestamp, timezone.utc).astimezone().strftime("%d %b %Y at %H:%M:%S %Z")


def job(ident):
    with closing(_connect()) as db:
        row = db.execute("SELECT * FROM project_jobs WHERE id=?", (ident,)).fetchone()
        return public(row) if row else None


def jobs(limit=20, *, scope="all", kind="", day="", query=""):
    """Filter before applying the limit so recent history cannot hide active work."""
    filters, args = [], []
    active = "state NOT IN ('completed','failed','expired','cancelled')"
    order = f"({active}) DESC, CASE WHEN {active} THEN (kind='todo') END, CASE WHEN {active} THEN due END, id DESC"
    if scope == "open":
        filters.append(active)
    elif scope in {"created", "latest"}:
        order = "id DESC"
    elif scope == "updated":
        order = "updated DESC"
    elif scope == "attention":
        filters.append("state IN ('expired','failed','awaiting approval','awaiting prompt')")
        order = "updated DESC"
    if kind in {"todo", "reminder", "project", "workflow", "prompt", "meeting"}:
        filters.append("kind=?")
        args.append(kind)
    if day in {"today", "yesterday", "tomorrow", "last night"}:
        start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        start += timedelta(days={"today": 0, "tomorrow": 1, "yesterday": -1, "last night": -1}[day])
        if day == "last night":
            start += timedelta(hours=18)
        end = start + timedelta(hours=18 if day == "last night" else 24)
        column = "created" if scope == "created" else "updated" if scope == "updated" else "due"
        if column == "due":
            filters.append("kind!='todo'")
        filters.append(f"{column}>=? AND {column}<?")
        args.extend([start.timestamp(), end.timestamp()])
    if query:
        filters.append("instr(lower(title),lower(?))>0")
        args.append(query)
    where = " WHERE " + " AND ".join(filters) if filters else ""
    if scope == "latest":
        limit = 1
    with closing(_connect()) as db:
        return [public(row) for row in db.execute(
            f"SELECT * FROM project_jobs{where} ORDER BY {order} LIMIT ?", [*args, limit])]


def public(row):
    plan = json.loads(row["plan"])
    results = json.loads(row["results"])
    step = row["next_step"]
    approval = ""
    if row["state"] == "awaiting approval":
        approval = (f"A restart interrupted {plan[step]['kind']}. Approve to retry it."
                    if plan[step]["kind"] != "approval" else plan[step]["detail"] or "Continue the project job?")
    return {
        "id": row["id"], "title": row["title"], "kind": row["kind"], "state": row["state"],
        "done": step, "total": len(plan), "due": "No time set" if row["kind"] == "todo" else _fmt(row["due"]),
        "due_timestamp": None if row["kind"] == "todo" else row["due"],
        "created": _fmt(row["created"]) if row["created"] is not None else "",
        "deadline": "" if row["kind"] == "todo" else _fmt(row["deadline"]),
        "deadline_timestamp": None if row["kind"] == "todo" else row["deadline"],
        "approval": approval, "latest": results[-1]["summary"] if results else "",
    }


def report(ident):
    with closing(_connect()) as db:
        row = db.execute("SELECT * FROM project_jobs WHERE id=?", (ident,)).fetchone()
    if row is None:
        return None
    results = json.loads(row["results"])
    heading = f"#{row['id']} · {row['title']} · {row['state'].title()}"
    lines = [heading]
    if row["created"] is not None:
        lines.append(f"Saved {_fmt(row['created'])}")
    lines.append("No time set" if row["kind"] == "todo" else
                 f"Scheduled {_fmt(row['due'])} · Deadline {_fmt(row['deadline'])}")
    lines.extend(f"{n}. {item['summary']}" for n, item in enumerate(results, 1))
    if public(row)["approval"]:
        lines.append(public(row)["approval"])
    if row["kind"] == "project" and json.loads(row["plan"])[0]["kind"] == "night":
        goal = json.loads(row["plan"])[0]["detail"]
        lines.insert(1, "Codex goal · " + goal if goal else "Offline maintenance")
        if row["state"] == "completed":
            lines.append(f"Open the report and any draft files with /mission open {ident}.")
    if row["kind"] == "prompt":
        step = json.loads(row["plan"])[0]
        lines.append(f"Scheduled message to {step['provider']}\n{step['detail']}")
    return "\n\n".join(lines)


def _result(row, summary):
    results = json.loads(row["results"])
    results.append({"summary": summary[:3000]})
    return json.dumps(results, ensure_ascii=False)


def decide(ident, decision):
    if decision not in {"approve", "decline", "cancel", "done"}:
        return False
    with closing(_connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM project_jobs WHERE id=?", (ident,)).fetchone()
        if row is None or row["state"] in TERMINAL:
            return False
        if decision == "done":
            if row["kind"] != "todo" or row["state"] != "to do":
                return False
            state, step, note = "completed", 1, "Marked done by the owner."
        elif decision == "cancel":
            state, step, note = "cancelled", row["next_step"], "Cancelled by the owner."
        else:
            if row["state"] != "awaiting approval" or time.time() >= row["deadline"]:
                return False
            plan = json.loads(row["plan"])
            advance = plan[row["next_step"]]["kind"] == "approval"
            step = row["next_step"] + int(advance and decision == "approve")
            state = ("completed" if step == len(plan) else "queued") if decision == "approve" else "cancelled"
            note = "Owner approved the next step." if decision == "approve" else "Owner declined the requested step."
        if row["kind"] == "project" and json.loads(row["plan"])[0]["kind"] == "night":
            db.execute("UPDATE mission_receipts SET delivered=NULL WHERE job=?", (ident,))
        db.execute("UPDATE project_jobs SET state=?, next_step=?, results=?, updated=?, notified=0 WHERE id=?",
                   (state, step, _result(row, note), time.time(), ident))
        return True


def recover():
    with closing(_connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        prepared = db.execute("SELECT * FROM project_jobs WHERE state='preparing'").fetchall()
        for row in prepared:
            db.execute("UPDATE project_jobs SET state='queued', results=?, notified=0, updated=? WHERE id=?",
                       (_result(row, "Resumed after a restart before submitting the prompt."), time.time(), row["id"]))
        rows = db.execute("SELECT * FROM project_jobs WHERE state='running'").fetchall()
        for row in rows:
            kind = json.loads(row["plan"])[row["next_step"]]["kind"]
            retry = kind in {"review", "plan", "reminder"}
            state = "queued" if retry else "awaiting approval" if row["kind"] == "project" else "failed"
            note = "Resumed after a restart." if retry else "JARVIS restarted during this step. Its result is unknown."
            db.execute("UPDATE project_jobs SET state=?, results=?, notified=0, updated=? WHERE id=?",
                       (state, _result(row, note), time.time(), row["id"]))


def _claim(projects, only_kind=None):
    now = time.time()
    with closing(_connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("UPDATE project_jobs SET state='expired', notified=0, updated=? "
                   "WHERE (state IN ('queued','awaiting approval') AND deadline<=?) OR (state='awaiting prompt' AND due<=?)",
                   (now, now, now))
        prepare_until = now + 40 if only_kind == "prompt" else now
        row = db.execute("SELECT * FROM project_jobs WHERE state='queued' AND due<=? "
                         "AND (kind='project')=? AND (? IS NULL OR kind=?) ORDER BY due, id LIMIT 1",
                         (prepare_until, projects, only_kind, only_kind)).fetchone()
        if row is None:
            return None
        state = "preparing" if row["kind"] == "prompt" else "running"
        db.execute("UPDATE project_jobs SET state=?, updated=? WHERE id=?", (state, now, row["id"]))
        return row


def has_scheduled_work():
    with closing(_connect()) as db:
        return bool(db.execute("SELECT 1 FROM project_jobs WHERE state IN ('queued','preparing','running') "
                               "AND deadline>? LIMIT 1", (time.time(),)).fetchone())


def notifications():
    with closing(_connect()) as db:
        return [public(row) for row in db.execute(
            "SELECT * FROM project_jobs WHERE notified=0 AND state IN "
            "('completed','failed','cancelled','expired','awaiting approval') ORDER BY id LIMIT 20",
        )]


def mark_notified(ident, state):
    with closing(_connect()) as db, db:
        db.execute("UPDATE project_jobs SET notified=1 WHERE id=? AND state=?", (ident, state))


def review(project):
    """Review project source locally without executing it or writing to it."""
    counts, issues, todos = {}, [], []
    seen = 0
    for directory, dirs, names in os.walk(project):
        base = Path(directory)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP and not (base / d).is_junction())
        for name in sorted(names):
            path = base / name
            if path.suffix.lower() not in SOURCE or path.is_symlink():
                continue
            if seen >= 600:
                break
            seen += 1
            counts[path.suffix] = counts.get(path.suffix, 0) + 1
            try:
                if path.stat().st_size > 500_000:
                    continue
                content = path.read_text(encoding="utf-8-sig", errors="replace")
            except OSError:
                continue
            relative = path.relative_to(project)
            if path.suffix == ".py":
                try:
                    ast.parse(content, filename=str(relative))
                except (ValueError, SyntaxError) as exc:
                    if len(issues) < 12:
                        issues.append(f"{relative}:{getattr(exc, 'lineno', '?')} · {getattr(exc, 'msg', str(exc))}")
            if len(todos) < 14:
                for number, line in enumerate(content.splitlines(), 1):
                    if re.match(r"^\s*(?:#|//|/\*|\*)\s*(?:TODO|FIXME)\b", line) and len(todos) < 14:
                        todos.append(f"{relative}:{number} · {line.strip()[:130]}")
        if seen >= 600:
            break
    types = ", ".join(f"{count} {ext}" for ext, count in sorted(counts.items())) or "no recognized source files"
    lines = [f"Project review · {seen} source files ({types}).",
             "Python syntax findings\n" + "\n".join(issues) if issues else "No Python syntax errors found in the reviewed files."]
    if todos:
        lines.append("Open TODOs\n" + "\n".join(todos))
    return "\n".join(lines)


def _project_command(project, kind):
    manifest = project / "package.json"
    if manifest.is_file() and manifest.stat().st_size < 500_000:
        package = json.loads(manifest.read_text(encoding="utf-8-sig"))
        if isinstance(package, dict) and kind in (package.get("scripts") or {}):
            if os.name == "nt":
                node = shutil.which("node.exe")
                npm = Path(node).parent / "node_modules" / "npm" / "bin" / "npm-cli.js" if node else None
                if npm and npm.is_file():
                    return [node, str(npm), "run", kind]
            elif shutil.which("npm"):
                return ["npm", "run", kind]
            raise ValueError("This project declares an npm script, but a usable Node/npm installation was not found.")
    exe_name = "python.exe" if os.name == "nt" else "python"
    app_python = project / ".venv" / ("Scripts" if os.name == "nt" else "bin") / exe_name
    executable = str(app_python) if app_python.is_file() else sys.executable
    if kind == "build":
        if (project / "pyproject.toml").is_file() or (project / "setup.py").is_file():
            return [executable, "-m", "build", "--no-isolation"]
        raise ValueError("No npm build script or Python package configuration was found.")
    if (project / "pyproject.toml").is_file() or (project / "tests").is_dir():
        return [executable, "-m", "unittest", "discover",
                *(["-s", "tests"] if (project / "tests").is_dir() else []), "-v"]
    if any(project.glob("test_*.py")):
        return [executable, "-m", "unittest", "discover", "-v"]
    raise ValueError("No npm test script or Python unittest layout was found.")


def _own_process_tree(process):
    if os.name != "nt":
        return None
    import pywintypes
    import win32api
    import win32con
    import win32job

    job = win32job.CreateJobObject(None, "")
    try:
        settings = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
        settings["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, settings)
        with closing(win32api.OpenProcess(win32con.PROCESS_SET_QUOTA | win32con.PROCESS_TERMINATE, False, process.pid)) as handle:
            win32job.AssignProcessToJobObject(job, handle)
        return job
    except pywintypes.error:
        job.Close()
        return None


def run_command(project, kind, timeout, cancelled):
    command = _project_command(project, kind)
    started = time.monotonic()
    with tempfile.TemporaryFile() as output:
        process = subprocess.Popen(command, cwd=project, stdout=output, stderr=subprocess.STDOUT,
                                   stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        job = None
        try:
            job = _own_process_tree(process)
            while process.poll() is None:
                if cancelled():
                    raise TimeoutError(f"The {kind} step was stopped.")
                if time.monotonic() - started >= timeout:
                    raise TimeoutError(f"The {kind} step reached its time limit.")
                time.sleep(0.25)
        finally:
            if job is not None:
                job.Close()
            if process.poll() is None:
                if os.name == "nt" and job is None:
                    try:
                        subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"], timeout=5,
                                       capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
                    except (OSError, subprocess.TimeoutExpired):
                        pass
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=5)
        output.seek(max(0, output.seek(0, os.SEEK_END) - 2200))
        tail = output.read().decode("utf-8", errors="replace").strip()
    if "Ran 0 tests" in tail:
        return False, "No unittest tests were discovered.\n" + tail
    return not process.returncode, f"{kind.title()} finished with exit code {process.returncode}.\n{tail}"


def plan_project(project, objective):
    from core import knowledge

    evidence = [("Local project review", review(project))]
    for readme in (project / "README.md", project / "readme.md", project / "README.txt"):
        if readme.is_file() and readme.stat().st_size < 300_000:
            evidence.append((readme.name, readme.read_text(encoding="utf-8-sig", errors="replace")[:3000]))
            break
    return knowledge.analyze("decide", objective or "What are the next three verifiable steps for this project?", evidence)


def _running(ident):
    with closing(_connect()) as db:
        row = db.execute("SELECT state FROM project_jobs WHERE id=?", (ident,)).fetchone()
        return row is not None and row["state"] in {"preparing", "running"}


def _begin_prompt_send(ident):
    now = time.time()
    with closing(_connect()) as db, db:
        # Persist the irreversible boundary before invoking Send. A restart
        # before this point can resume; after it the receipt may be uncertain.
        changed = db.execute("UPDATE project_jobs SET state='running', updated=? WHERE id=? AND "
                             "state='preparing' AND due<=? AND deadline>?", (now, ident, now, now))
        return changed.rowcount == 1


def run_one(stop_event, open_meeting, *, projects=True, only_kind=None, run_action=None):
    if stop_event.is_set():
        return False
    if only_kind in {"prompt", "workflow"}:
        from core.desktop_screen import desktop_unlocked

        if not desktop_unlocked():
            return False
    row = _claim(projects, only_kind)
    if row is None:
        return False
    ident, step_index = row["id"], row["next_step"]
    plan = json.loads(row["plan"])
    step = plan[step_index]
    state, note = "completed", ""
    try:
        kind = step["kind"]
        if kind == "approval":
            state = "awaiting approval"
            note = "Waiting for the owner's decision."
        elif kind == "night":
            from core.night_work import work
            note = work(Path(row["project"]), ident, step["detail"],
                        lambda: stop_event.is_set() or time.time() >= row["deadline"] or not _running(ident))
        elif kind == "review":
            note = review(Path(row["project"]))
        elif kind == "plan":
            note = plan_project(Path(row["project"]), step["detail"])
        elif kind in {"test", "build"}:
            ok, note = run_command(Path(row["project"]), kind, max(1, min(900, row["deadline"] - time.time())),
                                   lambda: stop_event.is_set() or not _running(ident))
            state = "completed" if ok else "failed"
        elif kind == "meeting":
            if step.get("guest"):
                from core import jitsi_guest

                ok, note = jitsi_guest.join(step["detail"], open_meeting,
                                            lambda: stop_event.is_set() or not _running(ident),
                                            duration=step["duration"])
                state = "completed" if ok else "failed"
            else:
                if not open_meeting(step["detail"]):
                    raise RuntimeError("The browser did not open the invitation.")
                note = "Opened the meeting invitation. Admission is handled by the meeting platform."
        elif kind == "reminder":
            note = step["detail"]
        elif kind == "prompt":
            from core.ai_chat_windows import send_prompt

            note = send_prompt(step["provider"], step["detail"], lambda: stop_event.is_set()
                               or not _running(ident) or time.time() >= row["deadline"],
                               not_before=row["due"], begin_send=lambda: _begin_prompt_send(ident))
        elif kind == "action":
            if run_action is None:
                raise RuntimeError("The desktop action runner is unavailable.")
            note = run_action(step["tool"], step["parameters"])
            if (note.startswith(("Tool '", "Action '", "Could not", "Failed", "No matching"))
                    or step["tool"] == "open_app" and not note.startswith("Opened ")):
                state = "failed"
    except Exception as exc:
        from core.ai_chat_windows import PromptDeferred

        state = "queued" if isinstance(exc, PromptDeferred) else "failed"
        note = str(exc) if isinstance(exc, (ValueError, TimeoutError, RuntimeError)) else f"{type(exc).__name__} during {step['kind']}."
    if stop_event.is_set():
        return True
    if time.time() >= row["deadline"] and state != "completed":
        state = "expired"
    if state == "completed":
        step_index += 1
        if step_index < len(plan):
            state = "queued"
    with closing(_connect()) as db, db:
        db.execute("UPDATE project_jobs SET state=?, next_step=?, results=?, notified=0, updated=? "
                   "WHERE id=? AND state IN ('preparing','running')", (state, step_index, _result(row, note), time.time(), ident))
    return True
