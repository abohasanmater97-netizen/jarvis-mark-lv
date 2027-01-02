"""Desktop mission timer, resource checks and debriefs."""


def mission_control(parameters, player=None):
    if player is None or not hasattr(player, "mission"):
        return "Open the Windows dashboard for Mission Control."
    action = parameters.get("action", "status")
    result = player.mission.command(action, parameters.get("minutes", 25))
    player.refresh_mission()
    if action in {"check", "end", "debrief"}:
        player.show_content(
            "PREFLIGHT" if action == "check" else "MISSION REPORT", result
        )
    return result


TOOL = {
    "name": "mission_control",
    "description": "Run a read-only laptop preflight check, or start a timed work mission only on explicit request. "
    "Default 25 minutes. Mark elapsed checkpoints, check status, end early or recall the debrief. "
    "This is a timer, not a task executor. No apps are closed.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "enum": ["check", "start", "status", "mark", "end", "debrief"],
            },
            "minutes": {"type": "INTEGER"},
        },
        "required": ["action"],
    },
    "handler": mission_control,
}
