"""Spoken Forma agenda, using the same signed-in, local-time snapshot as reminders."""

import re
import time
from datetime import datetime, timedelta

from core import forma
from core.holo_commands import FORMA_WAKE

_BRAND = r"(?:forma|froma|form a|for ma|four ma|former|formar|formah|pharma|فورما)"
_NEXT = (
    r"(?:what(?:'s| is) next(?: for me)?|what (?:should|do|can) i (?:need to )?do next|"
    r"what i (?:should|need to) do next|what do i have next|what have i got next|"
    r"what(?:'s| is) my next (?:task|activity|event|class|session)|my next (?:task|activity)|"
    r"what am i supposed to do next|شو عندي بعدين|شو (?:لازم )?أ?عمل (?:بعدها|بعدين)|شو بعدين)"
)
_PLAN = (
    r"(?:(?:what's|what is|what's on|what is on) )?(?:my |the )?"
    r"(?:(?:today's|tomorrow's|full|whole|daily) )?(?:schedule|timetable|agenda|plan)"
    r"(?: (?:for )?(?:today|tomorrow))?"
)


def _completed_question(words, branded, forma_context):
    """Allow speech errors only inside a read-only question about today's activities."""
    if not (branded or forma_context or "schedule" in words.split()):
        return False
    # An ambiguous pronoun is only safe to interpret as the owner's progress
    # when the speaker explicitly says "my schedule".
    if "my schedule" in words:
        words = re.sub(r"\bwhat they have\b", "what i have", words)
    words = re.sub(r"\b(?:(?:on|in|from|like|for) )?(?:(?:my|the) )?schedule\b", "", words)
    words = re.sub(r"\b(?:so far|today|اليوم)\b", "", words)
    words = re.sub(
        r"^(?:(?:can|could|may) i )?(?:please )?(?:check|look up|see|confirm)"
        r"(?: and (?:tell|read to) me)? ",
        "",
        " ".join(words.split()),
    )
    return bool(
        re.fullmatch(
            r"(?:what (?:(?:tasks|activities|things) )?(?:(?:have i|i have|i've|i) "
            r"(?:already )?(?:done|completed|finished|checked off)|did i (?:do|finish|complete|check off))|"
            r"what(?:'s| is| has) (?:been )?(?:done|completed|finished|checked off)|"
            r"(?:list |read )?(?:my )?(?:finished|completed) (?:tasks|activities)|"
            r"شو (?:خلصت|عملت|أنجزت)|ايش خلصت)",
            words,
        )
    )


def intent(text, *, forma_context=False):
    """Only match complete questions. Never turn quoted requests or messages into lookups."""
    words = re.sub(r"[\s،,.!?:؟]+", " ", text.casefold().replace("’", "'")).strip()
    words = re.sub(rf"^(?:{FORMA_WAKE}|(?:(?:hey|hi|ok|okay) )?jerv[ie]s) ", "", words)
    words = re.sub(r"^(?:please |can you |could you |would you |لو سمحت )+", "", words)
    words = re.sub(rf" (?:please|{FORMA_WAKE})$", "", words)
    words = re.sub(r" (?:without (?:opening|using) (?:the )?holo ?screen|بدون (?:فتح )?الهولو)$", "", words)
    words = re.sub(r" (?:by voice|out loud|aloud|to me|بالصوت)(?: too)?$", "", words)
    if re.match(r"^(?:open|show|display|launch|افتح|اعرض|فرجيني|ورجيني)\b", words):
        return
    if forma_context:
        words = re.sub(r"\bfra ma\b", "forma", words)
    branded = bool(re.search(rf"\b{_BRAND}\b", words))
    words = re.sub(r"\b(?:scadule|schudule|shedule|schedual|schedul|skedule|scheduel)\b", "schedule", words)
    words = re.sub(r"\b(in|on|from|my|the)(?: \1)+\b", r"\1", words)
    words = re.sub(rf"\b(?:(?:on|from|in|according to|على|في|من) (?:my |the )?)?{_BRAND}\b", "", words)
    words = " ".join(words.split())
    # General day queries belong to JARVIS tasks unless Forma was named.
    if not branded and re.fullmatch(
        r"(?:what do i have (?:today|tomorrow)|شو عندي (?:اليوم|بكرا|بكرة|غدا))", words
    ):
        return
    words = re.sub(
        r"^(?:tell me (?:about )?|read (?:me |out )?|say |what is on |احكيلي |قلي |اقرألي |اقرأ لي )",
        "",
        words,
    )
    if _completed_question(words, branded, forma_context):
        return "completed"
    if re.fullmatch(rf"{_NEXT}(?: on my (?:schedule|agenda))?", words) or (
        branded and words in {"next", "شو عندي"}
    ):
        return "next"
    if re.fullmatch(rf"{_PLAN} and (?:tell me )?{_NEXT}", words):
        return "both"
    if re.fullmatch(
        r"(?:what(?:'s| is) left(?: (?:on|in) my schedule)?|(?:my )?remaining (?:schedule|activities|tasks)|شو ضل عندي)(?: today| اليوم)?",
        words,
    ):
        return "today"
    if branded and words in {"today", "what's today", "what's on today", "شو عندي اليوم", "جدولي اليوم"}:
        return "today"
    if (
        re.fullmatch(_PLAN, words)
        or (branded and words in {"tomorrow", "what's tomorrow"})
        or re.fullmatch(r"(?:شو )?(?:جدول|جدولي|عندي)(?: اليوم| بكرا| بكرة| غدا)?", words)
        or re.fullmatch(r"what (?:do i have|have i got) (?:scheduled |planned )?(?:today|tomorrow)", words)
    ):
        if not branded and words in {"plan", "agenda", "schedule", "timetable", "عندي", "جدول"}:
            return
        return "tomorrow" if re.search("tomorrow|بكرا|بكرة|غدا", words) else "full"


def _clock(stamp):
    moment = datetime.fromisoformat(stamp)
    clock = str(moment.hour % 12 or 12)
    if moment.minute:
        clock += f":{moment.minute:02}"
    return clock + (" AM" if moment.hour < 12 else " PM")


def next_activity(events, now):
    # An announcement is not a completed activity. Include the current minute.
    if not events:
        return "No more upcoming activities in your synced Forma schedule."
    first = events[0]["at"]
    names = " and ".join(e["name"] for e in events if e["at"] == first)
    when = datetime.fromisoformat(first)
    if when == now.replace(second=0, microsecond=0):
        return f"It's time for {names} now."
    days = (when.date() - now.date()).days
    day = "" if days == 0 else " tomorrow" if days == 1 else " on " + when.strftime("%A")
    if names.casefold() == "wake up":
        return f"Your next wake-up time is{day} at {_clock(first)}."
    return f"Next up is {names}{day} at {_clock(first)}."


def describe(state, now, mode):
    if not state.get("session") or state.get("expired"):
        return "Please reconnect Forma on the laptop using /forma connect."
    stamp = now.strftime("%Y-%m-%d %H:%M")
    prefix = "Using your last synced plan. " if state.get("error") else ""
    if mode == "completed":
        if "completed" not in state:
            return "I couldn't verify your completed activities. Please sync Forma and ask again."
        finished = sorted(
            (e for e in state["completed"] if e["at"][:10] == stamp[:10]),
            key=lambda e: e["at"],
        )
        if not finished:
            return prefix + "Nothing is marked done in Forma today."
        count = len(finished)
        names = ". ".join(e["name"].replace(" · ", ", ") for e in finished)
        return (
            prefix
            + f"You've completed {count} {'activity' if count == 1 else 'activities'} on Forma today. {names}."
        )
    upcoming = [e for e in state["events"] if e["at"] >= stamp]
    if mode == "next":
        return prefix + next_activity(upcoming, now)
    if mode == "both":
        prefix += next_activity(upcoming, now) + " "
    tomorrow = mode == "tomorrow"
    day = (now.date() + timedelta(days=int(tomorrow))).isoformat()
    label = "tomorrow" if tomorrow else "today"
    if mode == "today":
        items = [e for e in upcoming if e["at"][:10] == day]
        heading = "Still ahead today"
    else:
        items = sorted(
            (e for e in [*state["events"], *state.get("completed", [])] if e["at"][:10] == day),
            key=lambda e: e["at"],
        )
        heading = f"Your Forma schedule for {label}"
    if not items:
        return prefix + (
            "Nothing else scheduled today." if mode == "today" else f"Nothing scheduled for {label}."
        )
    lines = [f"{_clock(e['at'])}, {e['name']}" + (", completed." if e.get("done") else ".") for e in items]
    return prefix + heading + ". " + " ".join(lines)


def answer(mode):
    """Refresh old snapshots on demand, even when alerts are paused. Never acknowledge a reminder."""
    try:
        _, state = forma.read()
        if state.get("session"):
            age = time.time() - state.get("synced", 0)
            if "completed" not in state or not state.get("attempt", 1) or not 0 <= age < 30:
                _, state, _ = forma.check(force=True)
        return describe(state, datetime.now(), mode)
    except (OSError, ValueError, KeyError, forma.SetupError):
        return "I couldn't read your Forma schedule. Please try again."
