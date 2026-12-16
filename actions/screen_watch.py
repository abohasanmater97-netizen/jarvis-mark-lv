"""Start or stop ongoing screen observation with no input automation."""


def screen_watch(parameters, player=None):
    watcher = getattr(player, "screen_watch", None)
    if watcher is None:
        return "Screen watch is available from the running Windows app."
    action = parameters.get("action")
    if action == "start":
        return watcher.start()
    if action == "stop":
        return watcher.stop()
    return watcher.status()


TOOL = {
    "name": "screen_watch",
    "description": (
        "When the user asks to look at, watch, or keep looking at their screen or display, "
        "start ongoing observation. JARVIS checks all active displays every second and reports "
        "changes locally until told to stop. Call stop for 'stop watching', 'stop looking', "
        "or 'stop watching my screen'. If asked for a one-time screenshot, use the existing "
        "one-frame screen tool. Screen watch does not click or type."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {"action": {"type": "STRING", "enum": ["start", "stop", "status"]}},
        "required": ["action"],
    },
    "handler": screen_watch,
}
