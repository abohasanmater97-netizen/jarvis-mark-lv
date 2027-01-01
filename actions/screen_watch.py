"""Start or stop ongoing screen observation with no input automation."""


def lookup_request(command):
    name, _, value = command.partition(" ")
    if name == "/screen-find":
        return {"action": "find", "query": value}
    if name != "/screens" or (value and value != "changes" and not (value.isascii() and value.isdigit() and len(value) <= 2)):
        return None
    if value == "changes":
        return {"action": "changes"}
    return {"action": "summary", "display": int(value or 0)}


def screen_watch(parameters, player=None):
    watcher = getattr(player, "screen_watch", None)
    if watcher is None:
        return "Screen watch is available from the running Windows app."
    action = parameters.get("action")
    if action == "start":
        return watcher.start()
    if action == "stop":
        return watcher.stop()
    if action == "find":
        return watcher.find(str(parameters.get("query", "")))
    if action in {"summary", "changes"}:
        monitor = parameters.get("display", 0)
        if type(monitor) is not int or not 0 <= monitor <= 32:
            return "Which display number should I check?"
        return watcher.summary(monitor, action == "changes")
    return watcher.status()


TOOL = {
    "name": "screen_watch",
    "description": (
        "When the user asks to look at, watch, or keep looking at their screen or display, "
        "start ongoing observation. JARVIS checks all active displays every second and reports "
        "changes locally until told to stop. Call stop for 'stop watching', 'stop looking', "
        "or 'stop watching my screen'. If asked for a one-time screenshot, use the existing "
        "one-frame screen tool. For questions about both monitors or a specific display, call summary "
        "or changes with optional display number. These only read existing local observations. "
        "Use find with query to locate visible text across monitors. It returns approximate positions only. "
        "Never guess, start capture or click anything to answer a summary request."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "enum": ["start", "stop", "status", "summary", "changes", "find"]},
            "query": {"type": "STRING", "description": "Short visible text label to locate."},
            "display": {"type": "INTEGER", "description": "Display number, starting at 1. Omit for all."},
        },
        "required": ["action"],
    },
    "handler": screen_watch,
}
