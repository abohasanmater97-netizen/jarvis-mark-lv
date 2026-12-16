"""Queue and review local project work, timed reminders, and meeting invitations."""

from core import confirm, project_jobs


def project_job(parameters, player=None):
    action = parameters.get("action", "list")
    try:
        if action == "projects":
            projects = project_jobs.available_projects()
            report = "\n".join(f"{path.name} · {path}" for path in projects) or "No tracked project folders."
            if player:
                player.show_content("PROJECTS", report)
            return report
        if action == "list":
            rows = project_jobs.jobs()
            return "\n".join(f"#{job['id']} · {job['title']} · {job['state']} ({job['done']}/{job['total']})"
                             + (f"\n{job['approval']}" if job["approval"] else "") for job in rows) or "No project jobs or reminders yet."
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
        kinds = {"start": "project", "remind": "reminder", "meeting": "meeting"}
        if action not in kinds:
            return "Use start, projects, list, report, approve, decline, cancel, remind, or meeting."
        project = parameters.get("project")
        title = parameters.get("title")
        when, until = parameters.get("when"), parameters.get("until")
        steps, url = parameters.get("steps"), parameters.get("url")
        ident = project_jobs.create(kinds[action], title, project=project, steps=steps,
                                    when=when, until=until, detail=url, guest=parameters.get("guest") is True,
                                    duration=parameters.get("duration", 60))
        return f"Scheduled job #{ident}. Use /jobs or /job {ident} for progress and the report."
    except (TypeError, ValueError, OSError) as exc:
        return f"Job request needs attention. {exc}"


TOOL = {
    "name": "project_job",
    "description": (
        "Schedule a durable local overnight project job, reminder, or meeting invitation. Start only at the user's "
        "explicit request. Use project folder/name, local ISO dates, and review/plan/test/build/approval steps. "
        "Test and build execute the project's existing scripts or Python tooling, so only include them when requested. Approval pauses until the "
        "owner approves in the desktop confirmation or the paired phone Jobs panel. Meeting opens the specified "
        "invitation at the requested time. Set guest=true only for an explicitly requested meet.jit.si guest join as "
        "JARVIS with microphone and camera off. Only report admission if the job report confirms it."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "enum": ["start", "projects", "list", "report", "approve", "decline", "cancel", "remind", "meeting"]},
        "id": {"type": "INTEGER"},
        "title": {"type": "STRING"},
        "project": {"type": "STRING"},
        "when": {"type": "STRING", "description": "Scheduled start in local ISO format YYYY-MM-DDTHH:MM, or include the time zone."},
        "until": {"type": "STRING", "description": "Deadline in local ISO format YYYY-MM-DDTHH:MM."},
        "url": {"type": "STRING", "description": "Meeting invitation supplied by the owner."},
        "guest": {"type": "BOOLEAN", "description": "Join an invited Jitsi room as a muted JARVIS assistant."},
        "duration": {"type": "INTEGER", "description": "Jitsi guest session duration in minutes, default 60."},
        "steps": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "kind": {"type": "STRING", "enum": list(project_jobs.STEPS)},
            "detail": {"type": "STRING", "description": "The exact decision to show for an approval step."},
        }, "required": ["kind"]}},
    }, "required": ["action"]},
    "handler": project_job,
}
