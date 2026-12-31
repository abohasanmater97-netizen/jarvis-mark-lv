"""Queue and review local tasks, project work, reminders, and meeting invitations."""

import sqlite3
from core import confirm, project_jobs


def _list(parameters, player):
    scope = parameters.get("scope", "all")
    rows = project_jobs.jobs(limit=101, scope=scope, day=parameters.get("day", ""),
                             kind=parameters.get("kind", ""), query=parameters.get("query", ""))
    if not rows:
        return ("No saved tasks match. Older jobs may have no creation date. Try /jobs."
                if scope == "created" else "No matching tasks or reminders.")
    lines = []
    for job in rows[:100]:
        line = f"#{job['id']} · {job['title']} · {job['state']} · {job['due']}"
        if scope in {"created", "latest"} and job["created"]:
            line += f" · saved {job['created']}"
        if job["approval"]:
            line += "\n" + job["approval"]
        elif job["state"] == "awaiting prompt":
            line += f"\nMissing the message. Say 'Message for job {job['id']}: ...'."
        elif job["state"] in {"expired", "failed"}:
            line += "\n" + (job["latest"][:180] or "The deadline passed. Check the job report.")
        lines.append(line)
    if len(rows) > 100:
        lines.append("Showing the first 100 matches. Search by title to narrow the list.")
    report = "\n".join(lines)
    if player:
        player.show_content("TASKS & REMINDERS", report)
    return report


def project_job(parameters, player=None):
    action = parameters.get("action", "list")
    try:
        if action == "priorities":
            from core.project_brief import priorities
            return priorities(player, arabic=parameters.get("language") == "ar")
        if action == "projects":
            projects = project_jobs.available_projects()
            report = "\n".join(f"{path.name} · {path}" for path in projects) or "No tracked project folders."
            if player:
                player.show_content("PROJECTS", report)
            return report
        if action == "list":
            return _list(parameters, player)
        if action == "done":
            ident = int(parameters.get("id") or 0)
            return (f"Marked task #{ident} done." if project_jobs.decide(ident, "done")
                    else "Choose an open to-do. I can't mark scheduled work as executed.")
        if action == "set_reminder":
            ident = int(parameters.get("id") or 0)
            ident, title, due = project_jobs.set_reminder(ident, parameters.get("when"),
                                                         recent=parameters.get("recent") is True)
            return f"Reminder #{ident} is set for {due} · {title}."
        if action in {"report", "approve", "decline", "cancel"}:
            ident = int(parameters.get("id") or 0)
            report = project_jobs.report(ident)
            if report is None:
                return "Give the job number shown by /jobs."
            if action == "report":
                if player:
                    player.show_content("PROJECT REPORT", report)
                return report

            def apply():
                return (f"Job #{ident} decision saved." if project_jobs.decide(ident, action)
                        else f"Job #{ident} cannot accept that decision.")

            return confirm.request(f"project-job-{ident}", f"{action.title()} job #{ident}", report[:700], apply)
        if action == "fill_prompt":
            ident = int(parameters.get("id") or 0)
            when = project_jobs.fill_prompt(ident, parameters.get("prompt"))
            return f"Saved the exact prompt for job #{ident}, scheduled for {when}."
        kinds = {"start": "project", "remind": "reminder", "todo": "todo", "meeting": "meeting", "prompt": "prompt", "prompt_draft": "prompt",
                 "routine": "workflow", "open_app": "workflow"}
        if action not in kinds:
            return "Use start, projects, list, report, approve, decline, cancel, remind, or meeting."
        project = parameters.get("project")
        title = parameters.get("title")
        when, until = parameters.get("when"), parameters.get("until")
        steps, url = parameters.get("steps"), parameters.get("url")
        ident = project_jobs.create(kinds[action], title, project=project, steps=steps,
                                    when=when, until=until, detail=url, guest=parameters.get("guest") is True,
                                    duration=parameters.get("duration", 60), provider=parameters.get("provider"),
                                    prompt=parameters.get("prompt"), draft=action == "prompt_draft",
                                    app=parameters.get("app"), routine=parameters.get("routine"))
        job = project_jobs.job(ident)
        if action == "todo":
            return (f"Saved task #{ident} · {job['title']}. No alert or automatic action is set. "
                    f"Say 'Remind me about task {ident} at 6 pm' to set a time.")
        if action == "remind":
            return f"Saved reminder #{ident} for {job['due']} · {job['title']}."
        if action == "prompt_draft":
            return f"Saved the time for job #{ident} at {job['due']}. Say 'Message for job {ident}:', followed by the exact prompt."
        return f"Saved job #{ident} for {job['due']}. Use /jobs or /job {ident} for progress and the report."
    except sqlite3.Error:
        return "I couldn't verify the task database. Check /jobs before retrying."
    except (TypeError, ValueError, OSError) as exc:
        return f"Job request needs attention. {exc}"


TOOL = {
    "name": "project_job",
    "description": (
        "Use priorities for a situation report or what needs attention. This reads the local task ledger. "
        "Use language=ar for an Arabic priorities report. Use list for saved tasks and reminders. Use scope=created for what the user asked on a day, "
        "open for pending tasks, updated for outcomes, latest for the last submission. Default day refers to due time. "
        "Use todo for a personal task with no time. It never executes. Use done only when the user says they "
        "finished a to-do. Use remind for an alert and set_reminder to time an existing to-do or move an alert by ID. "
        "Schedule a durable local overnight project job, reminder, meeting invitation, or exact AI-app prompt. "
        "Use action=prompt for future requests to send a specific prompt to ChatGPT, Gemini, Claude or Copilot. "
        "Ask for the message if it is missing. Never send a future prompt immediately. Use routine or open_app for "
        "scheduled named routines or installed apps. Start only at the user's "
        "explicit request. Use project folder/name, local ISO dates, and review/plan/test/build/approval steps. "
        "Test and build execute the project's existing scripts or Python tooling, so only include them when requested. Approval pauses until the "
        "owner approves in the desktop confirmation or the paired phone Jobs panel. Meeting opens the specified "
        "invitation at the requested time. Set guest=true only for an explicitly requested meet.jit.si guest join as "
        "JARVIS with microphone and camera off. Only report admission if the job report confirms it."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "enum": ["start", "projects", "priorities", "list", "report", "approve", "decline", "cancel", "todo", "done", "set_reminder", "remind", "meeting", "prompt", "prompt_draft", "fill_prompt", "routine", "open_app"]},
        "language": {"type": "STRING", "enum": ["en", "ar"]},
        "scope": {"type": "STRING", "enum": ["all", "open", "created", "updated", "latest", "attention"]},
        "day": {"type": "STRING", "enum": ["yesterday", "today", "tomorrow", "last night"]},
        "kind": {"type": "STRING", "enum": ["todo", "reminder", "project", "workflow", "meeting", "prompt"]},
        "query": {"type": "STRING", "description": "Optional words from the task title."},
        "id": {"type": "INTEGER"},
        "title": {"type": "STRING"},
        "project": {"type": "STRING"},
        "when": {"type": "STRING", "description": "Scheduled start in local ISO format YYYY-MM-DDTHH:MM, or include the time zone."},
        "until": {"type": "STRING", "description": "Deadline in local ISO format YYYY-MM-DDTHH:MM."},
        "url": {"type": "STRING", "description": "Meeting invitation supplied by the owner."},
        "provider": {"type": "STRING", "enum": ["chatgpt", "gemini", "claude", "copilot"]},
        "prompt": {"type": "STRING", "description": "Exact owner-supplied prompt to send at the scheduled time."},
        "app": {"type": "STRING", "description": "Installed app to open when action=open_app."},
        "routine": {"type": "STRING", "description": "Name of an existing routine to run at the given time."},
        "guest": {"type": "BOOLEAN", "description": "Join an invited Jitsi room as a muted JARVIS assistant."},
        "duration": {"type": "INTEGER", "description": "Jitsi guest session duration in minutes, default 60."},
        "steps": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "kind": {"type": "STRING", "enum": list(project_jobs.STEPS)},
            "detail": {"type": "STRING", "description": "The exact decision to show for an approval step."},
        }, "required": ["kind"]}},
    }, "required": ["action"]},
    "handler": project_job,
}
