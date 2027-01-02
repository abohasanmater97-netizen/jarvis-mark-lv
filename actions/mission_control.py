"""Desktop mission timer and overnight project work."""

import sqlite3

from core import night_mission, project_jobs


def mission_control(parameters, player=None):
    if player is None or not hasattr(player, "mission"):
        return "Open the Windows dashboard for Mission Control."
    action = parameters.get("action", "status")
    try:
        if action in {"night", "codex"}:
            project = str(parameters.get("project") or "").strip()
            goal = str(parameters.get("goal") or "").strip()
            if not project:
                return "Which project should I work on? Use /projects for names."
            if action == "codex" and not goal:
                return "Give a project and one specific coding goal."
            if action == "night" and goal:
                return "For a custom draft, explicitly request a Codex mission. Selected source will go to Codex."
            result = night_mission.queue(project, goal, parameters.get("when", ""))
            player.show_content("NIGHT MISSION SAVED", result)
            return result
        if action in {"morning", "open", "cancel"}:
            ident = int(parameters.get("id") or 0)
            if action == "morning":
                return night_mission.report(player, ident or None)
            if ident <= 0 or not night_mission.rows(ident=ident):
                return "Give the overnight mission number."
            if action == "open":
                return night_mission.open_result(ident)
            if project_jobs.decide(ident, "cancel"):
                return f"Cancelled night mission #{ident}."
            return "That mission is already finished."
        if action in {"status", "debrief"} and player.mission.instrument is None:
            records = night_mission.rows()
            if records and (action == "status" or not player.mission.last):
                return night_mission.report(player, acknowledge=False)
    except (ValueError, TypeError, OverflowError, OSError, sqlite3.Error) as exc:
        if isinstance(exc, ValueError):
            return f"Mission needs attention. {exc}"
        return "I couldn't verify the mission. Check /jobs before retrying."
    result = player.mission.command(action, parameters.get("minutes", 25))
    player.refresh_mission()
    if action in {"check", "end", "debrief"}:
        player.show_content("PREFLIGHT" if action == "check" else "MISSION REPORT", result)
    return result


TOOL = {
    "name": "mission_control",
    "description": "Run a read-only laptop preflight check, or start a timed work mission only on explicit request. "
    "Default 25 minutes. Mark elapsed checkpoints, check status, end early or recall the debrief. "
    "For explicit overnight project maintenance choose night with project. For an explicit Codex mission "
    "only, choose codex with project and goal. This sends selected committed sources to Codex. "
    "Both save separate drafts. Do not claim changes were applied. Use morning for what happened overnight, "
    "open for an output folder and cancel with a specific night mission id. Report the returned job number.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "enum": [
                    "check",
                    "start",
                    "status",
                    "mark",
                    "end",
                    "debrief",
                    "night",
                    "codex",
                    "morning",
                    "open",
                    "cancel",
                ],
            },
            "minutes": {"type": "INTEGER"},
            "project": {"type": "STRING"},
            "goal": {"type": "STRING"},
            "id": {"type": "INTEGER"},
            "when": {"type": "STRING", "description": "ISO local start date and time, omit to begin now."},
        },
        "required": ["action"],
    },
    "handler": mission_control,
}
