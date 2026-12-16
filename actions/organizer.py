from datetime import datetime, timedelta

from core import local_organizer as store
from memory.config_manager import BASE_DIR


def organizer(parameters, player=None):
    action = str(parameters.get("action", "notes")).lower()
    title = parameters.get("title", "")
    detail = parameters.get("detail", "")
    try:
        if action == "note":
            ident = store.save("note", title, detail)
            return f"Saved local note #{ident}: {title}"
        if action == "event":
            start = store.local_date(parameters.get("start"))
            end = store.local_date(parameters["end"]) if parameters.get("end") else start + timedelta(hours=1)
            ident = store.save("event", title, detail, start, end)
            return f"Saved local event #{ident}: {title}, {start:%a %d %b %H:%M}."
        if action == "call_note":
            ident = store.save("call", title, detail)
            return f"Saved call note #{ident}: {title}"
        if action == "export":
            path = store.event_feed(BASE_DIR / "memory" / "calendar.ics")
            return f"Saved your next 30 days of local events to {path}."
        if action == "read":
            ident = int(parameters["id"])
            item = store.read_entry(ident)
            if item is None:
                return f"No entry #{ident}."
            _, title, details, _, _ = item
            result = f"#{ident} {title}\n{details}"
        else:
            kind = {"notes": "note", "calendar": "event", "calls": "call"}.get(action)
            if not kind:
                return "Choose notes, note, calendar, event, calls, call_note, read, or export."
            rows = store.list_entries(kind, upcoming=kind == "event")
            result = "\n".join(f"#{ident} {label} · {datetime.fromisoformat(when).astimezone():%d %b %H:%M}"
                               for ident, label, _, when, _ in rows)
            result = result or f"No local {action} saved yet."
    except (TypeError, KeyError, ValueError):
        return "Provide a title and valid dates (YYYY-MM-DDTHH:MM), or use an existing numeric entry ID."
    if player:
        player.show_content("LOCAL ORGANIZER", result)
    return result


TOOL = {
    "name": "organizer",
    "description": "Keep notes, call notes, and calendar events in the private local organizer. List notes, read a specific entry by ID, add an event with an ISO date and time, or export the upcoming calendar as an ICS file. No external account required.",
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "enum": ["notes", "note", "read", "calendar", "event", "calls", "call_note", "export"]},
        "title": {"type": "STRING"}, "detail": {"type": "STRING"}, "id": {"type": "INTEGER"},
        "start": {"type": "STRING"}, "end": {"type": "STRING"},
    }, "required": ["action"]},
    "handler": organizer,
}
