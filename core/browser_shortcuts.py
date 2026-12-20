"""Chrome profile discovery and site shortcuts adapted from ULTRON web_productivity.py.

Copyright (c) 2026 Ayush Agarwal. See docs/third-party/ULTRON-MIT.txt.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from urllib.parse import quote, quote_plus

SITES = {
    "instagram": "https://www.instagram.com/",
    "instagram inbox": "https://www.instagram.com/direct/inbox/",
    "instagram reels": "https://www.instagram.com/reels/",
    "facebook": "https://www.facebook.com/",
    "facebook messenger": "https://www.facebook.com/messages/",
    "facebook marketplace": "https://www.facebook.com/marketplace/",
    "facebook notifications": "https://www.facebook.com/notifications/",
    "github": "https://github.com/",
    "youtube": "https://www.youtube.com/",
    "gmail": "https://mail.google.com/",
    "drive": "https://drive.google.com/",
    "classroom": "https://classroom.google.com/",
    "chatgpt": "https://chatgpt.com/",
    "gemini": "https://gemini.google.com/",
}
SEARCH = {
    "amazon": "https://www.amazon.co.uk/s?k=",
    "amazon us": "https://www.amazon.com/s?k=",
    "github": "https://github.com/search?type=repositories&q=",
    "youtube": "https://www.youtube.com/results?search_query=",
    "instagram": "https://www.instagram.com/explore/search/keyword/?q=",
    "facebook marketplace": "https://www.facebook.com/marketplace/search/?query=",
}
ALIASES = {
    "instagram dms": "instagram inbox", "instagram messages": "instagram inbox",
    "messenger": "facebook messenger", "facebook messages": "facebook messenger",
    "google drive": "drive", "google classroom": "classroom", "amazon uk": "amazon",
    "رسائل انستغرام": "instagram inbox", "رسائل إنستغرام": "instagram inbox",
    "ريلز انستغرام": "instagram reels", "ماسنجر": "facebook messenger",
    "أمازون": "amazon", "امازون": "amazon", "جيت هاب": "github", "يوتيوب": "youtube",
    "جيميل": "gmail", "جوجل درايف": "drive",
}


def _read_json(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def chrome_profiles(user_data=None):
    if user_data is None:
        if not os.environ.get("LOCALAPPDATA"):
            return []
        user_data = Path(os.environ["LOCALAPPDATA"]) / "Google/Chrome/User Data"
    profile = _read_json(user_data / "Local State").get("profile")
    cache = profile.get("info_cache") if isinstance(profile, dict) else None
    profiles = []
    for sub in [user_data / "Default", *sorted(user_data.glob("Profile *"))]:
        if not re.fullmatch(r"Default|Profile [0-9]+", sub.name) or not sub.is_dir():
            continue
        info = cache.get(sub.name) if isinstance(cache, dict) else None
        if not isinstance(info, dict) or not info:
            prefs = _read_json(sub / "Preferences")
            if not prefs:
                continue
            accounts = prefs.get("account_info")
            first = accounts[0] if isinstance(accounts, list) and accounts else {}
            account = first if isinstance(first, dict) else {}
            details = prefs.get("profile")
            info = {"name": details.get("name") if isinstance(details, dict) else "",
                    "gaia_name": account.get("full_name"), "user_name": account.get("email")}
        profiles.append({"dir": sub.name, "name": str(info.get("name") or sub.name),
                         "gaia_name": str(info.get("gaia_name") or ""),
                         "email": str(info.get("user_name") or "")})
    return profiles


def resolve_profile(query, profiles, settings):
    """Never guess between accounts or fall back to the default browser."""
    q = query.strip().casefold()
    if q in ("personal", "school"):
        directory = settings.get(q + "_chrome_profile")
        email = str(settings.get(q + "_email") or "").strip().casefold()
        matches = [p for p in profiles if p["dir"] == directory
                   and (not email or not p["email"] or p["email"].casefold() == email)]
        if not matches and email:
            matches = [p for p in profiles if p["email"].casefold() == email]
    else:
        matches = [p for p in profiles if q and q == p["dir"].casefold()]
        if not matches:
            matches = [p for p in profiles if q and q in {v.casefold() for v in p.values()}]
    if len(matches) != 1:
        raise ValueError("No unique Chrome profile matched. Try /chrome and use the exact directory name.")
    return matches[0]["dir"]


def destination(site, query):
    if site in ("instagram profile", "facebook profile"):
        handle = query.lstrip("@")
        if not re.fullmatch(r"[\w.]{1,64}", handle) or handle in (".", ".."):
            raise ValueError("Give a social profile username.")
        return SITES[site.split()[0]] + quote(handle) + "/"
    if query and site in SEARCH:
        return SEARCH[site] + quote_plus(query)
    if not query and site in SITES:
        return SITES[site]
    raise ValueError("Choose a supported page or give a search term, e.g. /site amazon USB microphone.")


def shortcut_command(text):
    """Fast path for spoken commands. Leave unrelated commands to the normal router."""
    text = re.sub(r"^(?:please |لو سمحت )", "", text, flags=re.I)
    if re.fullmatch(r"(?:(?:list|show) (?:my )?chrome profiles|اعرض حسابات كروم)", text, re.I):
        return "/chrome"
    profile = re.fullmatch(r"open (?:my )?chrome profile (.+)|open (?:my )?(school|personal) chrome(?: profile)?|افتح حساب كروم (.+)", text, re.I)
    if profile:
        return "/chrome " + next(v for v in profile.groups() if v)
    search = re.fullmatch(r"search (.+?) for (.+)|(?:ابحث|دور) (?:في|على) (.+?) عن (.+)", text, re.I)
    if search:
        site, term = search.groups()[:2] if search[1] else search.groups()[2:]
        site = ALIASES.get(site.casefold(), site.casefold())
        return f"/site {site} {term}" if site in SEARCH else None
    opened = re.fullmatch(r"(?:open (?:my )?|افتح )(.+)", text, re.I)
    if opened:
        args = parse_site(opened[1])
        if args and args["query"] and not args["site"].endswith(" profile"):
            return None
        if args and (args["profile"] or args["site"].startswith(("instagram", "facebook"))):
            return "/site " + opened[1]
    return None


def parse_site(value):
    body, *profile = re.split(r" (?:in (?:my )?(?:chrome )?profile |in (?:my )?(?=(?:school|personal)(?: profile)?$)|بحساب )",
                              value, maxsplit=1, flags=re.I)
    name = re.sub(r"^(school|personal) profile$", r"\1", profile[0], flags=re.I) if profile else ""
    name = {"المدرسة": "school", "الشخصي": "personal"}.get(name, name)
    if profile and not name.strip():
        return None
    for key in sorted(SITES.keys() | SEARCH.keys() | ALIASES.keys() | {"instagram profile", "facebook profile"},
                      key=len, reverse=True):
        if body.casefold() == key or body.casefold().startswith(key + " "):
            site = ALIASES.get(key, key)
            query = body[len(key):].strip()
            if query and site not in SEARCH and not site.endswith(" profile"):
                return None
            return {"site": site, "query": query, "profile": name}
    return None
