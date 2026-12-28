"""Direct, whole-utterance Forma edits. Never interpret a model's reply as a command."""

import re
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from core import forma, forma_agenda, forma_editor
from core.holo_commands import FORMA_WAKE

_LOCK = threading.Lock()
_recent = {}
_last_water = {}
_BRAND = r"(?:forma|froma|for ma|form a|فورما)"
_DAY = r"today|tomorrow|اليوم|بكرا|بكرة|غدا"
_UNITS = r"m ?ls?|milli ?lit(?:er|re)s?|mills|l|lit(?:er|re)s?|مل|ملي(?: لتر)?|لتر"
_WATER = r"water|مي|مية|ماء|المي|الميه|الماء"
_WORDS = dict(
    zip(
        ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"],
        range(1, 13),
    )
)
_ALIASES = {
    "training": "gym|gym session|training|workout|gym workout|exercise|training session|الجيم|التمرين|النادي|تمرين",
    "study1": "first study|study one|study 1|first revision|first study session|first study block|الدراسة الأولى",
    "study2": "second study|study two|study 2|second revision|second study session|second study block|الدراسة الثانية",
    "bed": "bedtime|bed time|sleep|sleep time|النوم",
    "wake": "wake up|wake up time|wake time|الاستيقاظ",
    "breakfast": "breakfast|الفطور",
    "lunch": "lunch|الغداء",
    "dinner": "dinner|العشاء",
    "free": "free time",
    "shower": "shower|showering|الحمام",
    "wind": "wind down|winding down",
    "snack": "snack|pre workout meal",
    "school": "school|المدرسة",
}
_KEYS = {word: key for key, aliases in _ALIASES.items() for word in aliases.split("|")}
_STUDY = {
    "study",
    "revision",
    "study session",
    "study block",
    "studying",
    "revising",
    "الدراسة",
    "دراسة",
    "المذاكرة",
    "مذاكرة",
    "دراستي",
    "دراسه",
    "الدراسه",
}
_FINISH = re.compile(
    r"(?:(?:i(?:'ve| have)? (?:just )?(?:finished|completed|done)|i(?:'m| am) (?:all )?done(?: with)?|"
    r"خلصت|أنهيت|انهيت) (.+)|mark (.+?)(?: as)? (?:done|complete|completed)|"
    r"(?:tick|check) (.+?) off|(?:tick|check) off (.+)|(?:حط|علم|علّم) (.+?) (?:تم|خلصت))"
)
_AMOUNT_HELP = "How much water? Say 'I drank 500 millilitres of water'."
_TIME_HELP = "Which time? Say the full change with AM or PM, like 'move my workout to 6 PM tomorrow'."


@dataclass(frozen=True)
class Question:
    account: tuple
    event_id: str
    name: str
    expires: float

    @classmethod
    def asked(cls, state, event):
        session = state["session"]
        return cls((session["server"], session["uid"]), event["id"], event["name"], time.monotonic() + 45)

    def reply(self, text):
        if time.monotonic() >= self.expires:
            return
        words = re.sub(r"[\s،,.!?:؟]+", " ", text.casefold().replace("’", "'")).strip()
        words = re.sub(rf"^{FORMA_WAKE} ", "", words)
        if re.fullmatch(
            r"(?:(?:yes|yeah|yep|yup)(?: (?:i did|i have|i finished(?: it)?|i'm done|mark it done))?|"
            r"i finished it|i'm done|done|نعم|اي|إي|ايوه|خلصت|اي خلصت)",
            words,
        ):
            return Request("confirm", question=self)
        if words in {
            "no",
            "not yet",
            "no not yet",
            "still working",
            "i'm still working",
            "لا",
            "لسا",
            "لسه",
            "لسا ما خلصت",
        }:
            return Request("defer", question=self)


@dataclass(frozen=True)
class Request:
    action: str
    name: str = ""
    clock: str = ""
    tomorrow: bool = False
    ml: int = 0
    another: bool = False
    question: Question | None = None


def _amount(value):
    if value.startswith("-"):
        return Decimal(0)
    value = value.replace("-", " ")
    if value in ("half a", "half", "half of a", "نص", "نصف"):
        return Decimal("0.5")
    if value in ("a", "one", "واحد"):
        return Decimal(1)
    if re.fullmatch(r"(?:\d{0,5}\.)?\d{1,5}", value):
        return Decimal(value)
    words = value.split()
    total = 0
    if len(words) >= 2 and words[0] in _WORDS and words[1] == "hundred":
        total = 100 * _WORDS[words[0]]
        words = words[2:]
        if len(words) > 1 and words[0] == "and":
            words = words[1:]
    tens = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
    if words and words[0] in tens:
        total += (2 + tens.index(words.pop(0))) * 10
    if len(words) == 1 and words[0] in _WORDS:
        total += _WORDS[words.pop()]
    return Decimal(total if not words else 0)


def _water(text, branded):
    if re.fullmatch(r"undo (?:my |the )?last (?:water (?:entry|log)|drink)|تراجع عن آخر شربة", text):
        return Request("undo")
    if re.fullmatch(
        r"(?:(?:tell me |check |look up )?(?:how much water (?:have i (?:drunk|had|drank|consumed)|"
        r"did i (?:drink|have|consume)|i (?:drank|had|drink)|i(?:'ve| have) (?:drunk|had))|"
        r"(?:(?:what's|what is) )?(?:my )?(?:water (?:total|intake)|hydration total))"
        r"(?: so far)?(?: today)?(?: so far)?|(?:قديش|كم) (?:شربت (?:مي|ماء)|مي شربت)(?: اليوم)?)",
        text,
    ):
        return Request("total")
    match = re.fullmatch(
        r"(?:i(?:'ve| have)? (?:just )?(?:drank|drunk|had)|log|record|add|شربت|سجل|ضيف) (.+)", text
    )
    if not match:
        return
    drink = match[1].removesuffix(" today").removesuffix(" اليوم")
    another = drink.startswith("another ")
    drink = drink.removeprefix("another ")
    water = re.fullmatch(rf"(.+?) ?({_UNITS})(?: (?:(?:of|من) )?({_WATER}))?", drink)
    if water and (water[3] or (branded and text.startswith(("log ", "record ", "add ")))):
        n = _amount(water[1]) * (1000 if water[2].startswith(("l", "لتر")) else 1)
        if 1 <= n <= 5000 and n == int(n):
            return Request("water", ml=int(n), another=another)
        return Request("help", _AMOUNT_HELP)
    if re.fullmatch(rf"(?:(?:some|\d+) (?:of )?)?(?:{_WATER})", drink) or re.fullmatch(
        rf"\d+ ?(?:{_UNITS})", drink
    ):
        return Request("help", _AMOUNT_HELP)


def _clock(value):
    value = re.sub(r"\b([ap])\.? ?m\.?$", r"\1m", value.lower())
    if value in {"noon", "midday", "midnight"}:
        return "00:00" if value == "midnight" else "12:00"
    match = re.fullmatch(
        r"(\d{1,2}|[a-z]+)(?:[: ]([0-5]\d|thirty|fifteen|forty five))? ?(am|pm|صباحا?|الصبح|مساء|بالليل|ص|م)?",
        value,
    )
    if not match:
        return
    h, m, period = match.groups()
    hour = int(h) if h.isdigit() else _WORDS.get(h, 99)
    minute = {"thirty": "30", "fifteen": "15", "forty five": "45"}.get(m, m or "00")
    if period and 1 <= hour <= 12:
        hour = hour % 12 + (12 if period in ("pm", "مساء", "بالليل", "م") else 0)
    elif period or hour > 23 or (1 <= hour <= 12 and not (h.startswith("0") and m)):
        return
    return f"{hour:02}:{minute}"


def parse(text):
    if not text or len(text) > 260 or text.startswith("/"):
        return
    if agenda := forma_agenda.intent(text):
        return Request("agenda", agenda)
    text = text.replace("’", "'").replace("٫", ".")
    if re.search(r"\b(?:finished|completed|done|mark|خلصت|أنهيت|انهيت)\b", text, re.IGNORECASE):
        text = re.sub(
            r"[.,،! ]+(?:and )?(?:tell me )?(?:what(?:'s| is) next|what (?:should i|i should) do next|شو بعدين)[.?!؟ ]*$",
            "",
            text,
            flags=re.IGNORECASE,
        )
    if (
        text.rstrip().endswith(("?", "؟"))
        and re.search(r"\b(?:i|i've|شربت|خلصت|أنهيت|انهيت)\b", text, re.IGNORECASE)
        and not re.search(r"\b(?:how much|قديش)\b", text, re.IGNORECASE)
    ):
        return
    text = re.sub(r"(?<=\d),(?=\d{1,2} ?(?:l|litre|liter|لتر)\b)", ".", text, flags=re.IGNORECASE)
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    text = re.sub(r"[\s،,]+", " ", text).strip(" .!؟?")
    text = re.sub(
        rf"^(?:(?:{FORMA_WAKE}|please|can you|could you|لو سمحت)[.:!؟?]? )+",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(rf" (?:please|{FORMA_WAKE})$", "", text, flags=re.IGNORECASE).rstrip(".?!؟")
    branded = bool(re.search(rf"\b{_BRAND}\b", text, re.IGNORECASE))
    text = re.sub(rf"^(?:(?:on|in|على|في) )?{_BRAND} ", "", text, flags=re.IGNORECASE)
    text = re.sub(
        rf" (?:in|on|to|into|على|في) (?:my )?{_BRAND}(?: account| app)?$", "", text, flags=re.IGNORECASE
    )
    if water := _water(text.casefold(), branded):
        return water
    if finished := _FINISH.fullmatch(text.casefold()):
        name = next(part for part in finished.groups() if part)
        name = re.sub(rf"^(?:my |the )?(?:{_BRAND} )?", "", name).removesuffix(" today")
        if re.search(r"\b(?:tomorrow|yesterday|not|never|last night|بكرا|مبارح|امبارح)\b", name):
            return
        if name == "working out":
            name = "workout"
        if name and (
            branded or name in _KEYS or name in _STUDY or name.startswith(("studying ", "revising "))
        ):
            return Request("complete", name)
    verb = re.match(r"(move|change|reschedule|shift|set|add|انقل|غير|حرك|ضيف|أضف) ", text, re.IGNORECASE)
    if not verb:
        return
    adding = verb[1].lower() in ("add", "ضيف", "أضف")
    body = text[verb.end() :]
    scoped = branded or bool(re.search(r"\b(?:schedule|timetable|جدولي)\b", body, re.IGNORECASE))
    if adding and not scoped:
        return
    body = re.sub(
        rf" (?:to|in|on|into|على|في) (?:my )?(?:{_BRAND} )?(?:schedule|timetable|جدولي|{_BRAND})(?= |$)",
        "",
        body,
        flags=re.IGNORECASE,
    )
    body = re.sub(rf"^(?:my |the )?(?:{_BRAND} )?", "", body, flags=re.IGNORECASE)
    days = re.findall(rf"\b({_DAY})\b", body, re.IGNORECASE)
    if len(days) > 1 or re.search(
        r"\b(?:daily|weekly|every|yesterday|next|monday|tuesday|wednesday|thursday|friday|saturday|sunday|and then|كل)\b",
        body,
        re.IGNORECASE,
    ):
        return (
            Request("help", "Specify just today or tomorrow. Use Forma's schedule editor for repeats.")
            if scoped
            else None
        )
    body = re.sub(rf"\b(?:for )?(?:{_DAY})\b", "", body, flags=re.IGNORECASE)
    body = " ".join(body.split())
    parts = re.fullmatch(
        r"(.{1,100}?) (?:to|at|for|للساعة|الساعة|على الساعة|ع الساعة|إلى) (.+)", body, re.IGNORECASE
    )
    if not parts:
        return
    name, when = parts.groups()
    if not scoped and name.casefold() not in _KEYS and name.casefold() not in _STUDY:
        return
    clock = _clock(when)
    if not clock:
        return Request("help", _TIME_HELP)
    tomorrow = bool(days and days[0].casefold() not in ("today", "اليوم"))
    return Request("add" if adding else "move", name, clock, tomorrow)


def _timeline(settings, day, rows, *, completion=False):
    log = next(iter(rows["daily_logs"]), {})
    session = next(iter(rows["workout_sessions"]), {})
    details = log.get("details", {})
    return forma.render(
        {
            "start": day,
            "end": day,
            "includeDone": True,
            "forCompletion": completion,
            "settings": {k: settings[k] for k in forma.FIELDS if k in settings},
            "logs": [
                {
                    "date": day,
                    "subjects": details.get("subjects"),
                    "mode": details.get("mode"),
                    "habits": details.get("habits"),
                    "completed_blocks": log.get("completed_blocks"),
                    "workout_done": log.get("workout_done"),
                }
            ],
            "sessions": [
                {
                    "date": day,
                    "workout": session.get("exercises_json", {}).get("workout"),
                    "completed_at": session.get("completed_at"),
                }
            ]
            if session
            else [],
        }
    )


def _schedule(req, day, rows):
    profile = rows["user_profiles"][0]
    settings = profile["settings"]
    events = _timeline(settings, day, rows)
    label = "tomorrow" if req.tomorrow else "today"
    name = req.name.casefold()
    patch = {"time": req.clock}
    if req.action == "add":
        if any(e["name"].casefold() == name and e["at"].endswith(req.clock) for e in events):
            return f"{req.name} is already on Forma at {req.clock} {label}."
        key = "custom-" + uuid.uuid4().hex
        patch["name"] = req.name
        title = req.name
    else:

        def matches(event):
            key = event["id"].split("/")[1]
            return (
                key == _KEYS.get(name)
                or event["name"].casefold() == name
                or (name in _STUDY and key in ("study1", "study2"))
            )

        found = [e for e in events if matches(e)]
        if len(found) > 1:
            if name in _STUDY:
                return "Which study session? Repeat the change with 'first study session' or 'second study session'."
            return "Several activities match. Please choose one in your Forma schedule."
        if not found:
            return f"I couldn't find {req.name} on Forma {label}. Try its exact name."
        key = found[0]["id"].split("/")[1]
        title = found[0]["name"]
        if found[0]["at"].endswith(req.clock):
            return f"{title} is already at {req.clock} {label}."
    change = {"from": day, "repeat": "once", "blocks": {key: patch}}
    settings = {**settings, "scheduleChanges": [*settings.get("scheduleChanges", []), change]}
    return (
        "user_profiles",
        profile,
        {"settings": settings},
        f"Saved to Forma. {title} at {req.clock} {label}.",
    )


def _drink(req, day, rows):
    log = next(iter(rows["daily_logs"]), {})
    details = log["details"] if log else {"water": [], "subjects": {}, "meals": []}
    drinks = details["water"]
    total = sum(drinks)
    if total != log.get("water_ml", 0):
        return "Your water entries and total disagree. Check Forma before logging more."
    if req.action == "total":
        return f"Forma shows {total} millilitres of water today."
    if req.action == "undo":
        amount = drinks[-1]
        fields = {"date": day, "details": {**details, "water": drinks[:-1]}, "water_ml": total - amount}
        return (
            "daily_logs",
            log,
            fields,
            f"Undid {amount} millilitres. Today's total is {total - amount} millilitres.",
        )
    fields = {"date": day, "details": {**details, "water": [*drinks, req.ml]}, "water_ml": total + req.ml}
    if not log:
        fields.update(
            completed_blocks={}, workout_done=False, calories=0, protein_g=0, study_minutes=0, notes=""
        )
    return (
        "daily_logs",
        log,
        fields,
        f"Logged {req.ml} millilitres in Forma. Today's total is {total + req.ml} millilitres.",
    )


def _write(table, old, fields):
    previous = old.get("updated_at")
    now = datetime.now(UTC)
    if previous:
        now = max(now, datetime.fromisoformat(previous) + timedelta(milliseconds=1))
    row = {**fields, "updated_at": now.isoformat(timespec="milliseconds"), "user_id": "holo"}
    return {"table": table, "row": row, "expected": previous}


def _finished_event(name, events, now):
    """Use the latest started block even when checked, so repeats never advance to a future one."""
    found = []
    subject = re.sub(r"^(?:studying|revising) ", "", name).removesuffix(" revision")
    for event in events:
        key = event["id"].split("/")[1]
        title = event["name"].casefold()
        study = key in {"study1", "study2"} or key.startswith("exam-")
        if (
            key == _KEYS.get(name)
            or title == name
            or (study and (name in _STUDY or subject == title.split(" · ")[-1]))
        ):
            found.append(event)
    if not found:
        return "I couldn't match that activity in today's Forma schedule. Say 'mark' and the exact name, then 'as done on Forma'."
    if len(found) > 1 and name in _STUDY:
        started = [e for e in found if e["at"] <= now.strftime("%Y-%m-%d %H:%M")]
        if started:
            found = [e for e in started if e["at"] == started[-1]["at"]]
        if len(found) > 1:
            return "Which study session? Say 'I finished my first study session' or name the subject."
    if len(found) > 1:
        return "Several Forma activities match. Please use a more specific name."
    return found[0]


def _completion_writes(event, day, rows):
    key = event["id"].split("/")[1]
    log = next(iter(rows["daily_logs"]), {})
    fields = {"date": day}
    writes = []
    if not log:
        fields.update(
            completed_blocks={},
            workout_done=False,
            calories=0,
            protein_g=0,
            study_minutes=0,
            notes="",
            details={"water": [], "meals": [], "subjects": {}},
            water_ml=0,
        )
    if key.startswith("habit-"):
        ident = key[6:]
        habits = rows["user_profiles"][0]["settings"]["habits"]
        habit = next(h for h in habits if h["id"] == ident)
        details = dict(log["details"] if log else fields["details"])
        details["habits"] = {**details.get("habits", {}), ident: True}
        if habit.get("unit"):
            details["amounts"] = {**details.get("amounts", {}), ident: habit.get("amount", 1)}
        fields.update(details=details, water_ml=log.get("water_ml", 0))
    else:
        fields["completed_blocks"] = {**log.get("completed_blocks", {}), key: True}
    if key == "training":
        # The workout session is authoritative in Forma. Keep weights and exercise ticks.
        prior = next(iter(rows["workout_sessions"]), {})
        exercises = {"weights": {}, "exercises": {}, **prior.get("exercises_json", {}), "active": False}
        exercises.pop("timer", None)
        if event.get("workout"):
            exercises.setdefault("workout", event["workout"])
        session = _write("workout_sessions", prior, {"date": day, "exercises_json": exercises})
        session["row"]["completed_at"] = session["row"]["updated_at"]
        if not prior:
            session["row"]["split_day"] = date.fromisoformat(day).isoweekday()
        writes.append(session)
        fields["workout_done"] = True
    writes.append(_write("daily_logs", log, fields))
    return writes


def _complete(editor, req, rows, day):
    events = _timeline(rows["user_profiles"][0]["settings"], day, rows, completion=True)
    now = datetime.now()
    if day != now.date().isoformat():
        return "The date changed. Please repeat the activity for today."
    if req.question:
        event = next(
            (e for e in events if e["id"] == req.question.event_id and e["name"] == req.question.name), None
        )
        if not event:
            return "That activity changed in Forma. I left the schedule untouched."
    else:
        event = _finished_event(req.name, events, now)
    if isinstance(event, str):
        return event
    title = event["name"]
    if event.get("done"):
        receipt = f"{title} is already done in Forma."
    else:
        writes = _completion_writes(event, day, rows)
        try:
            result = editor.exchange({"action": "save", "writes": writes})
            if len(result["changes"]) != len(writes):
                raise forma_editor.Conflict
        except (forma_editor.Conflict, OSError):
            if len(writes) > 1:
                return (
                    "I couldn't confirm both workout records. Please check the workout and schedule in Forma."
                )
            raise
        receipt = f"Marked {title} done in Forma."
    remaining = [
        e
        for e in events
        if e["id"] != event["id"] and not e.get("done") and e["at"] >= now.strftime("%Y-%m-%d %H:%M")
    ]
    if remaining:
        return receipt + " " + forma_agenda.next_activity(remaining, now)
    # No more items in this day's timeline. Only consult the same account for tomorrow.
    try:
        _, state = forma.read()
        session = state.get("session") or {}
        if (session.get("server"), session.get("uid")) == editor.account and not state.get("error"):
            later = [e for e in state.get("events", []) if e["at"][:10] > day and e["id"].split("/")[0] > day]
            if later and 0 <= time.time() - state.get("synced", 0) < 120:
                return receipt + " " + forma_agenda.next_activity(later, now)
    except (OSError, ValueError, KeyError):
        pass
    return receipt + " Nothing else is scheduled today."


def recovered_lookup(text):
    """A second recognizer can answer a question, never authorize an edit."""
    if not text or len(text) > 260:
        return
    if agenda := forma_agenda.intent(text, forma_context=True):
        return Request("agenda", agenda)
    request = parse(text)
    if request and request.action == "total":
        return request


def execute(text):
    req = text if isinstance(text, Request) else parse(text)
    if not req or req.action == "help":
        return req.name if req else "I missed part of your Forma request. What would you like me to check?"
    day = (date.today() + timedelta(days=int(req.tomorrow))).isoformat()
    with _LOCK:
        try:
            if req.action == "defer":
                return "Okay. I'll leave it unchecked."
            if req.action == "agenda":
                return forma_agenda.answer(req.name)
            editor = forma_editor.Editor()
            if req.action == "confirm":
                question = req.question
                if (
                    not question
                    or editor.account != question.account
                    or time.monotonic() >= question.expires
                    or forma.read()[1].get("paused")
                    or question.event_id.split("/")[0] != day
                ):
                    return "That check-in is no longer active. Please name the activity you finished."
            if req.action == "total":
                rows = editor.exchange({"action": "water_total", "date": day})
                return _drink(req, day, rows)
            key = (editor.account, day, req)
            for old, stamp in list(_recent.items()):
                if time.monotonic() - stamp > 20:
                    del _recent[old]
            if key in _recent:
                return "I just saved that in Forma. I skipped the repeat."
            hydration = req.action in ("water", "undo")
            rows = editor.exchange({"action": "load", "date": day, "water_only": hydration})
            if req.action in {"complete", "confirm"}:
                return _complete(editor, req, rows, day)
            if req.action == "undo":
                # Undo only our own last confirmed write, never a later phone/Holo edit.
                recent = _last_water.get((editor.account, day))
                log = next(iter(rows["daily_logs"]), {})
                if (
                    not recent
                    or time.monotonic() - recent[0] > 600
                    or log.get("updated_at") != recent[1]
                    or log["details"]["water"] != recent[2]
                ):
                    return "I couldn't verify a recent voice entry to undo. Check your water log in Forma."
            change = (_drink if hydration else _schedule)(req, day, rows)
            if isinstance(change, str):
                return change
            table, old, fields, receipt = change
            result = editor.exchange({"action": "save", "writes": [_write(table, old, fields)]})
            if len(result["changes"]) != 1:
                raise forma_editor.Conflict
            if req.action == "undo":
                _recent.pop(_last_water.pop((editor.account, day))[3], None)
            else:
                _recent[key] = time.monotonic()
                if req.action == "water":
                    _last_water.clear()
                    _last_water[editor.account, day] = (
                        _recent[key],
                        result["changes"][0]["row"]["updated_at"],
                        fields["details"]["water"],
                        key,
                    )
            return receipt
        except forma.Expired:
            return "Reconnect your Forma account using /forma connect on the laptop."
        except forma_editor.Conflict:
            return "Forma changed on another device. I didn't overwrite it. Check the latest entry."
        except Exception:  # noqa: BLE001 — never leak a network URL, account ID or server error to speech.
            if req.action == "total":
                return "I couldn't reach today's water log. Please ask for your water total again."
            # A write may have reached the server even if we lost the response.
            return "I couldn't confirm this with Forma. Check the app before trying again."
