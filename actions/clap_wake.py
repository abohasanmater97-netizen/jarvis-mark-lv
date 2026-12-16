"""Configure a local double-clap wake or a saved desktop workspace."""
from core.local_organizer import workspaces
from memory.config_manager import get_plugin_config, save_plugin_config


def clap_wake(parameters, player=None):
    action = parameters.get("action", "status")
    name = str(parameters.get("workspace") or "").strip()
    settings = {"enabled": True} | get_plugin_config("clap")
    if action == "sleep" and player and getattr(player, "on_clap_sleep", None):
        return player.on_clap_sleep()
    if action in {"enable", "disable", "workspace", "strings"}:
        if action == "workspace" and (not name or not workspaces(name)):
            return "Choose a saved desktop workspace for the double clap."
        settings = {"enabled": action != "disable", "workspace": name if action == "workspace" else "",
                    "strings": action == "strings"}
        save_plugin_config("clap", settings)
        if player and getattr(player, "on_clap_setting", None):
            player.on_clap_setting(settings)
    if settings.get("enabled"):
        label = settings.get("workspace")
        if settings.get("strings"):
            return "Double clap opens the gesture strings."
        return f"Double clap opens {label}." if label else "Double clap can now wake JARVIS."
    return "Double-clap wake is off."


TOOL = {
    "name": "clap_wake",
    "description": "Put the assistant to sleep on request, enable or disable local double-clap wake, report its status, "
                   "or bind it to the gesture strings or a named saved workspace when explicitly requested.",
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "enum": ["enable", "disable", "workspace", "strings", "sleep", "status"]},
        "workspace": {"type": "STRING"},
    }, "required": ["action"]},
    "handler": clap_wake,
}
