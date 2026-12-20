"""Open a known page in a specific browser profile without exposing account metadata."""
import webbrowser

from core import browser_shortcuts as shortcuts, personal_brief, windows_sources


def browser_shortcut(parameters, player=None):
    site = str(parameters.get("site", "")).strip().casefold()
    profile = str(parameters.get("profile") or "").strip()
    query = str(parameters.get("query") or "").strip()
    try:
        if site == "profiles":
            profiles = shortcuts.chrome_profiles()
            if not profiles:
                return "No local Chrome profiles found."
            if player:
                player.show_content("CHROME PROFILES", "\n".join(
                    f"{p['dir']}   •   {p['name']}" for p in profiles))
                return f"Showing {len(profiles)} Chrome profiles on the laptop."
            return ", ".join(p["dir"] for p in profiles)
        url = "" if site == "chrome" else shortcuts.destination(site, query)
        if profile:
            config = personal_brief.settings() if profile.casefold() in ("school", "personal") else {}
            directory = shortcuts.resolve_profile(profile, shortcuts.chrome_profiles(), config)
            opened = windows_sources.open_in_profile(url, directory, require_profile=True, app_window=False)
        elif not url:
            return "Specify a Chrome profile, or use /chrome to list them."
        else:
            opened = webbrowser.open(url, new=2)
    except ValueError as exc:
        return str(exc)
    except (OSError, webbrowser.Error):
        opened = False
    if not opened:
        return "Could not open the requested browser page."
    label = {"github": "GitHub", "youtube": "YouTube", "chatgpt": "ChatGPT"}.get(site, site.title())
    return f"Opened {label}" + (" in the requested Chrome profile." if profile else ".")


TOOL = {
    "name": "browser_shortcut",
    "description": "Open a social page or named site, or search Amazon UK/US, GitHub, YouTube, Instagram or Facebook Marketplace. "
                   "Use profiles to display local Chrome profiles, chrome with profile to launch one. "
                   "Only set profile when requested. Opens pages only. Does not send, post, or buy.",
    "parameters": {"type": "OBJECT", "properties": {
        "site": {"type": "STRING", "enum": sorted(shortcuts.SITES.keys() | shortcuts.SEARCH.keys()
                  | {"instagram profile", "facebook profile", "profiles", "chrome"})},
        "query": {"type": "STRING", "description": "Search terms or username for a social profile."},
        "profile": {"type": "STRING", "description": "Exact Chrome profile name, directory, school or personal."},
    }, "required": ["site"]},
    "handler": browser_shortcut,
}
