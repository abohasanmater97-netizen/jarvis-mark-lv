"""Twilio transport and local call notes."""
from __future__ import annotations

import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime
from urllib.parse import urlsplit

import requests

from memory.config_manager import BASE_DIR

NOTES_DB = BASE_DIR / "memory" / "phone.db"
E164 = re.compile(r"\+[1-9][0-9]{7,14}")
CALL_SID = re.compile(r"CA[0-9a-fA-F]{32}")
CALLBACK_PROMPT = "Thank you. What number or time would be best for a callback?"
CALLER_GOODBYE = "Understood. I'll pass your message along. Goodbye."
OUTBOUND_INTRO = "Hello. This is JARVIS, an AI assistant calling on behalf of the owner."


def normalize_number(value):
    raw = str(value or "").strip()
    if not re.fullmatch(r"\+[0-9 ().-]{6,26}", raw):
        return None
    try:
        import phonenumbers
    except ImportError:
        # Keep international dialling usable on installs without the extra.
        normalized = "+" + re.sub(r"\D", "", raw)
        return normalized if E164.fullmatch(normalized) else None
    try:
        number = phonenumbers.parse(raw, None)
    except phonenumbers.NumberParseException:
        return None
    if not phonenumbers.is_possible_number(number):
        return None
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


def owner_number(settings):
    return normalize_number(os.getenv("MARK_LV_OWNER_NUMBER") or settings.get("owner_phone_number"))


def describe_readiness():
    if configured() and public_origin():
        return "A phone provider and a webhook URL are configured. Live delivery still needs a test call."
    if configured():
        return "Outgoing calls can be requested. Incoming calls and spoken replies need the public HTTPS webhook."
    return "Live calls need a connected phone provider and number. Call rehearsal is available now."


def configured():
    account = os.getenv("MARK_LV_TWILIO_ACCOUNT_SID", "")
    token = os.getenv("MARK_LV_TWILIO_AUTH_TOKEN", "")
    sender = os.getenv("MARK_LV_TWILIO_NUMBER", "")
    return (account, token, sender) if re.fullmatch(r"AC[0-9a-fA-F]{32}", account) and token and E164.fullmatch(sender) else None


def public_origin():
    base = os.getenv("MARK_LV_TWILIO_PUBLIC_URL", "").rstrip("/")
    parsed = urlsplit(base)
    if (parsed.scheme == "https" and parsed.netloc and not parsed.path and not parsed.query
            and not parsed.fragment and not parsed.username):
        return base
    return ""


def send(kind, to, text, *, take_reply=False):
    from twilio.twiml.voice_response import VoiceResponse

    account = configured()
    if not account:
        return "Twilio is not configured. See config/personal.example.json and the README."
    if not E164.fullmatch(to):
        return "Provide a phone number in international format, such as +447700900000."
    if kind not in {"call", "sms"} or not text or len(text) > 450:
        return "Provide a call or SMS message up to 450 characters."
    origin = public_origin()
    if take_reply and not origin:
        return "Configure the public Twilio webhook before asking for a spoken reply."
    sid, token, sender = account
    data = {"To": to, "From": sender}
    if kind == "call":
        twiml = VoiceResponse()
        language = os.getenv("MARK_LV_TWILIO_LANGUAGE", "en-GB")
        twiml.say(f"{OUTBOUND_INTRO} {text}", language=language)
        if take_reply:
            collector = twiml.gather(input="speech", action=origin + "/phone/reply", method="POST",
                                     speech_timeout="2", timeout=7, language=language)
            collector.say("I can save a transcript of a reply to pass back. If you want to leave one, please speak after this prompt.",
                          language=language)
        data.update(Twiml=str(twiml), Timeout=20)
        resource = "Calls"
    else:
        data["Body"] = text
        resource = "Messages"
    try:
        response = requests.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/{resource}.json",
                                 auth=(sid, token), data=data, timeout=15)
        response.raise_for_status()
    except requests.HTTPError as exc:
        return f"Twilio rejected the {kind} (HTTP {exc.response.status_code})."
    except requests.RequestException:
        return f"Could not verify whether Twilio accepted the {kind}. Check your Twilio log before retrying."
    return f"Twilio accepted the {kind} request. Check Twilio for delivery status."


def _database():
    NOTES_DB.parent.mkdir(exist_ok=True)
    return sqlite3.connect(NOTES_DB, timeout=5)


def call_mode():
    if not NOTES_DB.exists():
        return "default"
    with closing(_database()) as db:
        row = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='call_settings'").fetchone()
        if not row:
            return "default"
        value = db.execute("SELECT value FROM call_settings WHERE key='mode'").fetchone()
    return str(value[0]) if value and value[0] in {"away", "available"} else "default"


def set_call_mode(mode):
    if mode not in {"away", "available"}:
        raise ValueError("Use away or available.")
    with closing(_database()) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS call_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        db.execute(
            "INSERT INTO call_settings (key, value) VALUES ('mode', ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (mode,),
        )


def incoming_greeting(mode):
    opening = "Hello. This is JARVIS, an AI assistant."
    availability = " They're out at the moment." if mode == "away" else ""
    return (f"{opening}{availability} If you leave a message, I'll save a transcript for them. "
            "Please say your name and what you'd like me to tell them.")


def rehearse_call():
    return "\n".join((
        "Call rehearsal · no call placed and no test notes saved.",
        f"JARVIS: {incoming_greeting('away')}",
        "Caller: It's Alex. Please tell them the appointment has moved to Friday.",
        f"JARVIS: {CALLBACK_PROMPT}",
        "Caller: Tomorrow afternoon is fine.",
        f"JARVIS: {CALLER_GOODBYE}",
        "Example note: Alex reported that the appointment moved to Friday. "
        "Best time for a callback: tomorrow afternoon.",
        f"Outgoing test greeting: {OUTBOUND_INTRO} This is a test of the call connection.",
    ))


def keep_note(sid, caller, turn, transcript):
    with closing(_database()) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS notes
                      (sid TEXT, turn INTEGER, at TEXT, caller TEXT, transcript TEXT,
                       PRIMARY KEY (sid, turn))""")
        db.execute("INSERT OR IGNORE INTO notes VALUES (?, ?, ?, ?, ?)",
                   (sid, turn, datetime.now().astimezone().isoformat(timespec="minutes"),
                    caller[:40], transcript[:3000]))


def record_answered_call(sid, caller, outcome="No caller message has been saved."):
    """Record an answered call separately from any decoded caller speech."""
    with closing(_database()) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS answered_calls (
            sid TEXT PRIMARY KEY, at TEXT NOT NULL, caller TEXT NOT NULL, outcome TEXT NOT NULL
        )""")
        db.execute(
            "INSERT INTO answered_calls VALUES (?, ?, ?, ?) ON CONFLICT(sid) DO UPDATE SET outcome=excluded.outcome",
            (sid, datetime.now().astimezone().isoformat(timespec="seconds"), caller[:40], outcome[:360]),
        )


def call_notes(*, whatsapp_only=False, latest=False):
    if not NOTES_DB.is_file():
        return "There are no phone notes yet."
    with closing(_database()) as db:
        tables = {name for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        condition = "WHERE sid LIKE 'whatsapp-%'" if whatsapp_only else ""
        calls = {}
        if "answered_calls" in tables:
            for sid, at, caller, outcome in db.execute(
                f"SELECT sid, at, caller, outcome FROM answered_calls {condition} ORDER BY datetime(at) DESC, rowid DESC LIMIT 12"
            ):
                calls[sid] = [at, caller, outcome, {}]
        if "notes" in tables:
            # Load all turns for the latest calls, including older transcript-only records.
            selection = ("WHERE sid IN (SELECT sid FROM notes " + condition
                         + " GROUP BY sid ORDER BY MAX(datetime(at)) DESC, MAX(rowid) DESC LIMIT 12)")
            if calls:
                placeholders = ",".join("?" for _ in calls)
                selection += f" OR sid IN ({placeholders})"
            for sid, at, caller, turn, transcript in db.execute(
                f"SELECT sid, at, caller, turn, transcript FROM notes {selection} ORDER BY rowid DESC", tuple(calls),
            ):
                entry = calls.setdefault(sid, [at, caller, "", {}])
                entry[3][turn] = transcript
    if not calls:
        return "There are no WhatsApp call notes yet." if whatsapp_only else "There are no phone notes yet."
    ordered = sorted(calls.values(), key=lambda call: datetime.fromisoformat(call[0]).timestamp(), reverse=True)
    reports = []
    for at, caller, outcome, turns in ordered[:1 if latest else 12]:
        heading = f"{datetime.fromisoformat(at).astimezone():%d %b %Y at %H:%M} · {caller}"
        lines = [heading] + [f"{'Message' if turn == 1 else 'Follow-up'} · {text}" for turn, text in sorted(turns.items())]
        if not turns and outcome:
            lines.append(outcome)
        reports.append("\n".join(lines))
    return "\n\n".join(reports)


def latest_call_message():
    if not NOTES_DB.is_file():
        return None
    with closing(_database()) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='notes'").fetchone():
            return None
        return db.execute("SELECT caller, transcript FROM notes WHERE turn=1 ORDER BY rowid DESC LIMIT 1").fetchone()
