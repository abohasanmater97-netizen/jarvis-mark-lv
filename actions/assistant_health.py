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
    from core import runtime_guard, windows_startup

    details = list(maintenance.system_snapshot())
    details.append(runtime_guard.recovery_status())
    from core.screen_categories import installed
    from memory.config_manager import load_api_keys

    available = installed()
    model = load_api_keys().get("local_vision_model", "clip-local" if available else "")
    if model == "clip-local":
        vision = "offline categories installed" if available else "missing CLIP files"
    else:
        vision = "local model configured, availability unverified" if model else "OCR and change detection only"
    details.append("Screen watch · " + vision)
    if runtime_guard.PAUSE.exists():
        details.append("Startup · privacy stop active")
    else:
        try:
            details.append("Windows sign-in · " + ("enabled" if windows_startup.enabled() else "disabled"))
        except Exception:
            details.append("Windows sign-in · check unavailable")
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
