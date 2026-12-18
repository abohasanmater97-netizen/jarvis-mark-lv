"""Daily public release news for technologies used in the owner's projects."""
import re
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import requests

from core import local_organizer


def _connect():
    db = local_organizer._connect()
    db.execute("CREATE TABLE IF NOT EXISTS release_watch (repo TEXT PRIMARY KEY, checked REAL NOT NULL, summary TEXT NOT NULL)")
    return db


def _latest(repo):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        return ""
    with closing(_connect()) as db:
        cached = db.execute("SELECT checked, summary FROM release_watch WHERE repo=?", (repo,)).fetchone()
    if cached and time.time() - cached[0] < 12 * 3600:
        return cached[1]
    checked = time.time()
    try:
        response = requests.get(f"https://api.github.com/repos/{repo}/releases/latest",
                                headers={"Accept": "application/vnd.github+json", "User-Agent": "JARVIS-Mark-LV"}, timeout=(4, 8))
        response.raise_for_status()
        release = response.json()
        version = release["tag_name"]
        published = release.get("published_at", "")[:10]
        row = f"{repo} · {version} · {published} · {release['html_url']}"
    except (requests.RequestException, ValueError, KeyError, TypeError):
        row = cached[1] if cached else ""
        checked -= 11.5 * 3600  # Retry a failed source in half an hour.
    with closing(_connect()) as db, db:
        db.execute("INSERT INTO release_watch VALUES (?, ?, ?) ON CONFLICT(repo) DO UPDATE SET "
                   "checked=excluded.checked, summary=excluded.summary", (repo, checked, row))
    return row


def latest_releases(repositories):
    repos = list(dict.fromkeys(repo for repo in repositories if isinstance(repo, str)))[:8]
    with ThreadPoolExecutor(max_workers=4) as pool:
        return [row for row in pool.map(_latest, repos) if row]
