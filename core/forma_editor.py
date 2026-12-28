"""A single Holo window's read/write link to its owner's existing Forma account."""

import subprocess
import threading
import time
from datetime import date, datetime

import requests

from core import forma

SOURCE = forma.ROOT / "dashboard" / "holo_forma"
APP = SOURCE.parent / "forma"
SITE = APP / "outputs" / "holo"
TABLES = {
    "user_profiles": "settings language targets calendar_overrides current_streak best_streak lifetime_days freeze_month freeze_tokens",
    "daily_logs": "date details completed_blocks water_ml calories protein_g workout_done study_minutes morning_sleep_hours morning_energy_1_to_5 notes",
    "workout_sessions": "date split_day exercises_json completed_at prs_hit_json",
    "progress_checkins": "date month_key weight_kg waist_cm notes deleted",
}
_BUILD_LOCK = threading.Lock()


def build():
    """Build outside the public dashboard. A normal subsequent launch uses the cached bundle."""
    with _BUILD_LOCK:
        index = SITE / "index.html"
        sources = [
            *SOURCE.glob("*.*"),
            *(APP / "src").glob("*.*"),
            APP / "package-lock.json",
            APP / "index.html",
            APP / "vite.config.ts",
        ]
        if index.exists() and all(p.stat().st_mtime <= index.stat().st_mtime for p in sources):
            return index
        subprocess.run(
            ["node", str(SOURCE / "build.mjs")],
            cwd=APP,
            capture_output=True,
            check=True,
            timeout=120,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return index


class Conflict(Exception):
    pass


def identity():
    state = forma.read()[1]
    session = state.get("session")
    if not session:
        raise forma.Expired("Sign in first.")
    return session["server"], session["uid"]


class Editor:
    def __init__(self):
        self.account = identity()
        self.original = {}
        self.lock = threading.Lock()

    def session(self):
        _, state = forma.read()
        session = state.get("session")
        if session and session["expires"] < time.time() + 120:
            _, state, _ = forma.check(force=True)
            session = state.get("session")
        if not session or (session["server"], session["uid"]) != self.account:
            raise forma.Expired("Account changed.")
        return session

    def exchange(self, message):
        with self.lock, requests.Session() as http:
            session = self.session()
            url, key = forma.project()
            if session["server"] != url:
                raise forma.Expired("Project changed.")
            http.headers.update({"apikey": key, "Authorization": "Bearer " + session["access"]})
            base = url + "/rest/v1/"
            if message.get("action") == "water_total":
                # Read only today's water, without loading the planner, meals or full day history.
                response = http.get(
                    base + "daily_logs",
                    params={
                        "select": "water_ml,water:details->water",
                        "user_id": "eq." + self.account[1],
                        "date": "eq." + date.fromisoformat(message["date"]).isoformat(),
                    },
                    timeout=(3, 4),
                    allow_redirects=False,
                )
                if response.status_code in (401, 403) or identity() != self.account:
                    raise forma.Expired("Account unavailable.")
                if response.status_code != 200:
                    raise forma.SetupError("Water log unavailable.")
                return {
                    "daily_logs": [
                        {"water_ml": row["water_ml"], "details": {"water": row["water"]}}
                        for row in response.json()
                    ]
                }
            if message.get("action") == "load":
                return self.load(http, base, message.get("date"), message.get("water_only", False))
            if message.get("action") != "save":
                raise ValueError
            changes = []
            try:
                for table, row, previous in self.validate(message["writes"]):
                    changes.append(self.save(http, base, table, row, previous))
            finally:
                if changes:
                    # Do not touch the phone app's data cache. Refresh the reminder snapshot on its next tick.
                    with forma._LOCK:
                        revision, state = forma.read()
                        if state.get("session", {}).get("uid") == self.account[1]:
                            state["attempt"] = 0
                            forma.write(state, revision)
            return {"changes": changes}

    def load(self, http, base, day=None, water_only=False):
        result, original = {}, {}
        tables = TABLES
        if day is not None:
            tables = {"user_profiles": "", "daily_logs": "date details water_ml"}
            if not water_only:
                tables.update(
                    user_profiles="settings",
                    daily_logs="date details water_ml completed_blocks workout_done",
                    workout_sessions="date exercises_json completed_at",
                )
        for table, columns in tables.items():
            fields = ",".join(["updated_at", *columns.split()])
            params = {
                "select": fields,
                "user_id": "eq." + self.account[1],
                "limit": 500,
                "order": "user_id" if table == "user_profiles" else "date",
            }
            if day is not None and table != "user_profiles":
                params["date"] = "eq." + date.fromisoformat(day).isoformat()
            rows = []
            while True:
                response = http.get(
                    base + table,
                    params={**params, "offset": len(rows)},
                    timeout=(4, 10),
                    allow_redirects=False,
                )
                response.raise_for_status()
                batch = response.json()
                for row in batch:
                    original[table, row.get("date")] = row["updated_at"]
                    rows.append({**row, "user_id": "holo"})
                if len(batch) < 500:
                    break
            result[table] = rows
        if len(result["user_profiles"]) != 1 or identity() != self.account:
            raise forma.Expired("Account unavailable.")
        self.original = original
        return result

    def validate(self, writes):
        if not self.original or not isinstance(writes, list) or not 1 <= len(writes) <= 100:
            raise ValueError
        result = []
        for item in writes:
            table, raw, expected = item["table"], item["row"], item["expected"]
            if table not in TABLES or raw.get("user_id") != "holo":
                raise ValueError
            day = None if table == "user_profiles" else date.fromisoformat(raw["date"]).isoformat()
            if self.original.get((table, day)) != expected:
                raise Conflict
            if table == "user_profiles" and not expected:
                raise ValueError
            stamp = datetime.fromisoformat(raw["updated_at"])
            if stamp.tzinfo is None or (expected and stamp <= datetime.fromisoformat(expected)):
                raise Conflict
            row = {k: raw[k] for k in TABLES[table].split() if k in raw}
            row["updated_at"] = raw["updated_at"]
            if (
                table == "daily_logs"
                and expected
                and set(row) <= {"date", "updated_at", "completed_blocks", "workout_done"}
            ):
                # A checkbox patch must not rewrite the day's meals, drinks or notes.
                if not isinstance(row.get("completed_blocks"), dict) or not all(
                    type(value) is bool for value in row["completed_blocks"].values()
                ):
                    raise ValueError
            elif table == "daily_logs":
                drinks = row["details"]["water"]
                if any(type(n) not in (float, int) or n < 0 for n in drinks) or row["water_ml"] != sum(
                    drinks
                ):
                    raise ValueError
            result.append((table, row, expected))
        return result

    def save(self, http, base, table, row, expected):
        if identity() != self.account:
            raise forma.Expired("Account changed.")
        uid = self.account[1]
        params = {"select": "updated_at"}
        body = dict(row)
        if expected:
            params.update(user_id="eq." + uid, updated_at="eq." + expected)
            if "date" in row:
                params["date"] = "eq." + body.pop("date")
        else:
            body["user_id"] = uid
        response = http.request(
            "PATCH" if expected else "POST",
            base + table,
            params=params,
            json=body,
            headers={"Prefer": "return=representation"},
            timeout=(4, 10),
            allow_redirects=False,
        )
        if response.status_code == 409:
            raise Conflict
        response.raise_for_status()
        saved = response.json()
        if len(saved) != 1:
            raise Conflict
        row["updated_at"] = saved[0]["updated_at"]
        self.original[table, row.get("date")] = row["updated_at"]
        return {"table": table, "row": {**row, "user_id": "holo"}}
