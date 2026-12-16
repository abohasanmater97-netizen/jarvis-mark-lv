"""Show which tools ran and how long they took."""


def action_activity(parameters, player=None, registry=None):
    if registry is None:
        return "Activity is available inside a running JARVIS session."
    try:
        limit = min(20, max(1, int(parameters.get("limit", 12))))
    except (TypeError, ValueError, OverflowError):
        limit = 12
    report = registry.activity.report(limit)
    if player:
        player.show_content("RECENT ACTIVITY", report)
    first = registry.activity.recent(1)
    if first:
        last = first[0]
        duration = f" in {last.seconds:.1f} seconds" if last.seconds is not None else ""
        return f"Opened recent activity. {last.tool.replace('_', ' ').capitalize()} · {last.status.lower()}{duration}."
    return report


TOOL = {
    "name": "action_activity",
    "description": "Show this session's recent JARVIS tool activity, with which tools ran, their duration and whether they returned or raised an error.",
    "parameters": {"type": "OBJECT", "properties": {"limit": {"type": "INTEGER"}}},
    "handler": action_activity,
}
