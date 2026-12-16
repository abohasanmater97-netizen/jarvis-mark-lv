"""Control a named, connected Android phone through the local Device Hub."""

import subprocess

from core.android_devices import control, describe_screen


def android_phone(parameters, player=None):
    action = parameters.get("action", "list")
    if action == "pair":
        if player:
            player.show_android_pairing()
            return "Opened the local Android pairing window."
        return "Use the desktop Device Hub for one-time Android pairing."
    try:
        result = describe_screen(parameters) if action == "look" else control(parameters)
    except subprocess.TimeoutExpired:
        return "Android did not respond in time. Check the connection and try again."
    except (ValueError, OSError) as exc:
        return str(exc)
    if player and action in {"list", "apps", "status", "look"}:
        player.show_content("ANDROID DEVICE HUB", result)
    return result


TOOL = {
    "name": "android_phone",
    "description": (
        "List locally connected Android devices; open the desktop wireless pairing window; give an authorized device "
        "a name; show status or launchable apps; mirror a named device; answer a question about its screen with local "
        "vision; open an app; or send a specific tap, swipe, "
        "Home, Back, Overview, volume, or text input when the user asks. Require the user's named phone whenever "
        "more than one is connected. Use the local pairing window for codes and never request the code in chat. "
        "Text input types into the focused field without submitting it."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "enum": ["list", "pair", "name", "status", "apps", "mirror", "look", "open",
                                               "key", "tap", "swipe", "type"]},
        "phone": {"type": "STRING", "description": "Saved phone name, for example old phone."},
        "name": {"type": "STRING", "description": "Name to assign to a device."},
        "number": {"type": "INTEGER", "description": "Device number shown when listing Android devices."},
        "app": {"type": "STRING", "description": "Android package name or supported common app name."},
        "key": {"type": "STRING", "enum": ["home", "back", "overview", "volume up", "volume down"]},
        "x": {"type": "INTEGER"}, "y": {"type": "INTEGER"}, "to_x": {"type": "INTEGER"}, "to_y": {"type": "INTEGER"},
        "text": {"type": "STRING"},
        "question": {"type": "STRING"},
    }, "required": ["action"]},
    "handler": android_phone,
}
