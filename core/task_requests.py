"""Recognize personal task requests before any app, model or messaging command."""
from datetime import datetime, timedelta
import re

_NUMBERS = dict(zip("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split(), range(1, 21)))
_NUMBERS.update({"thirty": 30, "forty": 40, "forty-five": 45, "sixty": 60, "an": 1, "a": 1,
                 "خمس": 5, "عشر": 10, "نص": 0.5})
_NUMBER = r"(?:\d{1,4}|" + "|".join(_NUMBERS) + ")"
_DAY = r"(?:today|tomorrow|tonight|اليوم|بكرا|بكرة|غد[ًا]*|الليلة)"
_CLOCK = (rf"(?:(?:at|on|(?:ع|على )?الساعة)\s+)?(?:noon|midnight|{_NUMBER}(?::\d{{2}})?"
          r"(?:\s*(?:[ap]\.?m\.?|صباح[ًا]*|مسا[ءً]*|بالليل|الصبح|ص|م))?)")
_TIME = (rf"(?:(?:in|بعد) {_NUMBER} (?:minutes?|mins?|hours?|دقايق|دقائق|دقيقة|ساعة|ساعات)"
         rf"|(?:{_DAY}\s+)?{_CLOCK}(?:\s+{_DAY})?)")
_REMIND = (r"(?:remind me|set a reminder(?: for me)?|rem[eu]mber (?:to|(?:that )?i (?:need|have) to)|don['’]?t (?:let me )?forget to|"
           r"ذكّ?رني|لا تنس[ىا] تذكرني)\b")
_TODO = (r"(?:add (?:a )?(?:task|to[- ]?do)(?: to my list)?|save (?:a |this )?task|"
         r"remember (?:this |a )?task|add to my (?:to[- ]?do|task) list|ضيف مهمة|أ?ضف مهمة)\b")
_PREFIX = r"^(?:(?:(?:hey )?jarvis|(?:يا )?جار[فڤ]يس|please|can you|could you|i want you to|لو سمحت)[,، ]+)*"
_ID = r"(?:(?:task|job|reminder|to[- ]?do|المهمة|مهمة|التذكير) (?:number |رقم )?#?)(\d{1,12})"


def resolve_time(value, now=None):
    """Interpret local wall-clock times and elapsed delays separately, including DST."""
    now = now or datetime.now().astimezone()
    value = value.strip().casefold().replace(".", "")
    for word, number in _NUMBERS.items():
        value = re.sub(rf"\b{word}\b", str(number), value)
    relative = re.fullmatch(r"(?:in|بعد) (\d+|0\.5) (minutes?|mins?|hours?|دقايق|دقائق|دقيقة|ساعة|ساعات)", value)
    if relative:
        unit = 3600 if relative[2].startswith(("hour", "سا")) else 60
        delay = int(float(relative[1]) * unit)
        if not 60 <= delay <= 7 * 86400:
            raise ValueError("Choose a delay between one minute and seven days.")
        return datetime.fromtimestamp(now.timestamp() + delay).astimezone() if now.tzinfo else now + timedelta(seconds=delay)
    tomorrow = bool(re.search(r"tomorrow|بكرا|بكرة|غد", value))
    today = bool(re.search(r"today|tonight|اليوم|الليلة", value))
    clock = re.sub(rf"\b{_DAY}\b|(?:\bat\b|\bon\b|(?:ع|على )?الساعة)", "", value).strip()
    if clock in {"noon", "midnight"}:
        hour, minute = (12 if clock == "noon" else 0), 0
    else:
        match = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm|صباح[ًا]*|مسا[ءً]*|بالليل|الصبح|ص|م)?", clock)
        if not match:
            raise ValueError("Give a time such as 8 am or 17:30.")
        hour, minute = int(match[1]), int(match[2] or 0)
        suffix = match[3]
        if not suffix and ("tonight" in value or "الليلة" in value) and hour < 12:
            suffix = "pm"
        if minute > 59 or hour > 23 or (suffix and not 1 <= hour <= 12):
            raise ValueError("Give a valid time such as 8 am or 17:30.")
        if suffix:
            hour = hour % 12 + (12 if suffix.startswith(("p", "م", "بالليل")) else 0)
    when = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if tomorrow or (not today and when <= now):
        when += timedelta(days=1)
    if when <= now:
        raise ValueError("That time has already passed today. Please give a future time.")
    if now.tzinfo:
        when = when.replace(tzinfo=None).astimezone()
        if (when.hour, when.minute) != (hour, minute):
            raise ValueError("The clock changes at that time. Please choose another time.")
    return when


def _split_time(text):
    # Do not interpret the number in "task 5" or "read chapter 3" as a time.
    for pattern in (rf"^({_TIME})(?=$|[,، ]+)", rf"[,، ]+({_TIME})$"):
        match = re.search(pattern, text, re.I)
        if match and not re.fullmatch(_NUMBER, match[1], re.I):
            return match[1], (text[:match.start()] + text[match.end():]).strip(" ,،")
    return "", text


def task_request(text, now=None):
    text = re.sub(_PREFIX, "", text.strip(), flags=re.I).rstrip(".!?؟ ")
    if not text or text.startswith("/"):
        return None
    lower = text.casefold().replace("’", "'")
    if lower in {"show my tasks", "what are my tasks", "what do i need to do", "what's pending",
                 "show pending tasks", "show my pending tasks", "what's on my to-do list", "my tasks",
                 "what do i still have to do", "what tasks do you have", "شو علي", "شو عندي", "شو مهامي", "ورجيني مهامي"}:
        return {"action": "list", "scope": "open"}
    if lower in {"what did i ask you to do", "what did i tell you to do", "what tasks did i give you",
                 "what have i asked you to do", "شو طلبت منك", "شو قلتلك تعمل"}:
        return {"action": "list", "scope": "created"}
    if lower in {"what was my last task", "what was the last task i gave you", "show my last task",
                 "did you remember my last task", "شو آخر مهمة عطيتك"}:
        return {"action": "list", "scope": "latest"}
    if lower in {"what did you do last night", "what did you do while i was sleeping"}:
        return {"action": "list", "scope": "updated", "day": "last night"}
    if lower in {"what did i ask you to do last night", "what did i tell you to do last night"}:
        return {"action": "list", "scope": "created", "day": "last night"}
    if lower in {"what did you miss", "what needs my attention", "show failed jobs"}:
        return {"action": "list", "scope": "attention"}
    if lower in {"show my reminders", "list my reminders", "what are my reminders", "شو تذكيراتي"}:
        return {"action": "list", "scope": "open", "kind": "reminder"}
    by_day = re.fullmatch(rf"(.+) ({_DAY}|yesterday|امبارح|مبارح|أمس)", lower)
    if by_day:
        day = "today" if by_day[2] in {"today", "اليوم", "tonight", "الليلة"} else (
            "tomorrow" if re.match("tomorrow|بكر|غد", by_day[2]) else "yesterday")
        if by_day[1] in {"what did i ask you to do", "what did i tell you to do", "what tasks did i give you",
                         "what did i ask you", "شو طلبت منك", "شو قلتلك تعمل"}:
            return {"action": "list", "scope": "created", "day": day}
        if by_day[1] in {"what did you do", "what happened", "شو عملت"}:
            return {"action": "list", "scope": "updated", "day": day}
        if by_day[1] in {"what's due", "what do i have", "what do i need to do", "show my tasks", "show my tasks for",
                         "what are my tasks for", "what's scheduled for", "شو عندي", "شو علي"}:
            return {"action": "list", "scope": "all", "day": day}
    search = re.fullmatch(r"(?:find|show|search) (?:my )?(?:tasks|jobs|reminders) (?:about|for|with) (.+)", lower)
    if search:
        return {"action": "list", "query": search[1]}
    for pattern, action in (
        (rf"(?:show|check|what happened to|did you (?:finish|do)|status of|شو صار ب) ?{_ID}", "report"),
        (rf"mark {_ID} (?:as )?(?:done|complete|completed)", "done"),
        (rf"(?:i finished |خلصت ){_ID}", "done"),
        (rf"(?:cancel|الغ[ي]?|ألغي) {_ID}", "cancel"),
    ):
        if match := re.fullmatch(pattern, lower):
            return {"action": action, "id": int(match[1])}
    if re.search(r"\b(?:daily|weekly|every|كل يوم)\b", lower):
        return None
    if re.match(_TODO, text, re.I):
        title = re.sub(_TODO, "", text, count=1, flags=re.I).lstrip(" :،,-")
        return {"action": "todo", "title": title}
    if match := re.fullmatch(r"add (.+) to my (?:task|to[- ]?do) list", text, re.I):
        return {"action": "todo", "title": match[1]}
    if re.match(_REMIND, text, re.I):
        before, rest = "", text
    else:
        before, rest = _split_time(text)
    match = re.match(rf"(?:{_REMIND}|reschedule\b|move (?:my )?(?=reminder ))", rest, re.I)
    if not match:
        return None
    title = rest[match.end():].lstrip(" ,:،")
    if not before:
        before, title = _split_time(title)
    title = re.sub(r"^(?:(?:to|about|that|أن|اني|إنّي)\s+)", "", title, flags=re.I)
    ident = re.fullmatch(_ID, title, re.I)
    if not title:
        return {"error": "What should I remind you about?"}
    recent = title.casefold() in {"it", "that", "this", "the last task", "فيها", "بالمهمة", "بآخر مهمة"}
    if not before:
        if ident or recent or lower.startswith(("reschedule", "move ")):
            return {"error": "Please give the task number and a time, like 'Remind me about task 3 at 6 pm'."}
        return {"action": "todo", "title": title}
    try:
        when = resolve_time(before, now).isoformat()
    except ValueError as exc:
        return {"error": str(exc)}
    if ident:
        return {"action": "set_reminder", "id": int(ident[1]), "when": when}
    if recent:
        return {"action": "set_reminder", "recent": True, "when": when}
    if lower.startswith(("reschedule", "move ")):
        return {"error": "Please give the reminder number."}
    return {"action": "remind", "title": title, "when": when}
