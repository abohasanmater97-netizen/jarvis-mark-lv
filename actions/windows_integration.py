import re
import subprocess
import sys
from datetime import datetime, timedelta
from urllib.parse import quote

from core import personal_brief, windows_sources

_MAIL_QUERY = "category:promotions is:read older_than:180d larger:5M -is:starred -is:important -in:sent -in:trash"
_REVIEW_TASK = "JARVIS-Personal-Gmail-Review"


def _mail_review(source, parameters, config):
    if source == "mail_cleanup":
        profile = str(config.get("personal_chrome_profile", ""))
        if not profile or not config.get("personal_email"):
            return "Set the personal Gmail account and Chrome profile before reviewing cleanup candidates."
        email = quote(str(config["personal_email"]), safe="")
        query = quote(_MAIL_QUERY, safe="")
        url = f"https://mail.google.com/mail/u/{email}/#search/{query}"
        if windows_sources.open_in_profile(url, profile, require_profile=True):
            return "Opened a review of old, large promotional emails in your personal Gmail. Check the results before moving anything to Trash."
        return "The personal Gmail review could not open in Chrome."
    if sys.platform != "win32":
        return "The recurring Gmail review reminder is available on Windows."
    if source == "mail_cleanup_off":
        result = subprocess.run(["schtasks", "/Delete", "/TN", _REVIEW_TASK, "/F"],
                                capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=10)
        return "Daily Gmail review reminder turned off." if result.returncode == 0 else "No active Gmail review reminder was found."
    from actions.reminder import _schedule_windows, _write_notify_script

    value = str(parameters.get("time") or "").strip()
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value):
        return "What time should I remind you each day? Use HH:MM, for example 18:00."
    now = datetime.now()
    hour, minute = map(int, value.split(":"))
    start = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if start <= now:
        start += timedelta(days=1)
    message = "Review personal Gmail storage. Ask JARVIS to review Gmail cleanup."
    script = _write_notify_script(_REVIEW_TASK, message, "windows")
    if _schedule_windows(start, _REVIEW_TASK, script, message, daily=True):
        return f"Daily Gmail cleanup review reminder set for {value}."
    return "Windows could not schedule the Gmail review reminder."


def windows_integration(parameters, player=None):
    source = str(parameters.get("source", "status")).lower()
    config = personal_brief.settings()
    if source in {"mail_cleanup", "mail_cleanup_daily", "mail_cleanup_off"}:
        return _mail_review(source, parameters, config)
    if source == "status":
        try:
            sections, unavailable = windows_sources.observed_sources(config)
        except Exception:
            return "Windows browser status is temporarily unavailable."
        lines = [f"{label}: {', '.join(items)}" for label, items in sections.items()]
        lines.extend(f"{label}: {reason}" for label, reason in unavailable.items())
        result = "\n".join(lines) or "No Windows browser views configured."
        if player:
            player.show_content("WINDOWS CONNECTIONS", result)
        return result
    if source not in windows_sources.PAGES:
        return "Choose personal mail, school mail, Bromcom, Classroom, calendar, or status."
    try:
        opened = windows_sources.open_page(source, config)
    except OSError:
        opened = False
    return "Opened the account's page in Chrome." if opened else "The browser page could not open."


TOOL = {
    "name": "windows_integration",
    "description": "Open supported services in the matching Chrome profile. Use status to check local monitoring. "
                   "Use mail_cleanup for a review of old large personal Gmail promotions, mail_cleanup_daily "
                   "with a local HH:MM reminder time, or mail_cleanup_off to cancel the reminder.",
    "parameters": {"type": "OBJECT", "properties": {
        "source": {"type": "STRING", "enum": ["status", "personal_mail", "school_mail", "school_portal", "classroom", "calendar",
                                                "mail_cleanup", "mail_cleanup_daily", "mail_cleanup_off"]},
        "time": {"type": "STRING", "description": "Local reminder time in HH:MM format."},
    }, "required": ["source"]},
    "handler": windows_integration,
}
