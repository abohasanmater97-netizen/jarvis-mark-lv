"""Check JARVIS services and recover the audio connection on demand."""

import importlib.util
import sqlite3
from contextlib import closing

from core import local_organizer, maintenance, telephone


def assistant_health(parameters, player=None):
    action = parameters.get("action", "status")
    if action in {"inspect", "duplicates"}:
        try:
            report = (maintenance.inspect_application(parameters.get("target")) if action == "inspect"
                      else maintenance.duplicates(parameters.get("path")))
        except (ValueError, OSError) as exc:
            return str(exc)
        if player:
            player.show_content("APPLICATION INSPECTOR" if action == "inspect" else "DUPLICATE HUNTER", report)
        return report
    if action == "audio":
        refresh = getattr(player, "recover_audio", None)
        if refresh:
            refresh()
            return "Requested an audio stream restart. The local job queue keeps its progress."
        return "Audio restart is available in the running assistant."
    details = list(maintenance.system_snapshot())
    for feature, module in (("Hand tracking", "mediapipe"), ("Windows OCR", "winrt"),
                            ("Cast discovery", "pychromecast"), ("PJLink", "pypjlink")):
        details.append(f"{feature} · {'installed' if importlib.util.find_spec(module) else 'dependency missing'}")
    try:
        with closing(local_organizer._connect()) as db:
            check = db.execute("PRAGMA quick_check").fetchone()[0]
        details.append("Local organizer · " + ("healthy" if check == "ok" else "needs attention"))
    except sqlite3.Error:
        details.append("Local organizer · unable to open the database")
    details.append("Phone · " + telephone.describe_readiness())
    report = "\n".join(details)
    if player:
        player.show_content("JARVIS HEALTH", report)
    return report


TOOL = {
    "name": "assistant_health",
    "description": "Check PC CPU, memory, storage, and JARVIS health, restart audio, inspect a named running app "
                   "or report exact duplicate files inside a specified local folder.",
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "enum": ["status", "audio", "inspect", "duplicates"]},
        "target": {"type": "STRING"}, "path": {"type": "STRING"},
    }},
    "handler": assistant_health,
}
