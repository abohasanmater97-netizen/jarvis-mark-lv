"""Resolve common spoken scheduling requests without an LLM round trip."""
from datetime import datetime, timedelta
import re


def prompt_request(text, now=None):
    text = text.strip()
    prefix = r"^\s*(?:jarvis[ ,]+)?(?:(?:please|tomorrow|today|stay (?:a )?wake and|keep awake and|can you|i want you to)\s+)*"
    clock = re.match(prefix + r"(?:at|on)\s+(?:(today|tomorrow)\s+)?(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)?\b(?:\s+(today|tomorrow))?", text, re.I)
    relative = re.match(prefix + r"in\s+(\d+|one|two|three|five|ten)\s+(minute|hour)s?\b", text, re.I)
    named = re.match(prefix + r"at\s+(midnight|noon)\b", text, re.I)
    match = clock or relative or named
    if match is None:
        return None
    task = text[match.end():].lstrip(" ,;")
    target = re.match(r"(?:(?:go to|open|use|ask|message|send (?:a prompt|a message) to)\s+(?:the\s+)?)(chatgpt|gemini|claude|copilot)(?:\s+app)?\b", task, re.I)
    routine = re.fullmatch(r"(?:run|start) (?:the )?routine (.+?)\.?", task, re.I)
    app = re.fullmatch(r"open (?:the )?([\w .-]{1,100}?)\.?", task, re.I)
    project = re.fullmatch(r"(?:review|test|build) (?:my |the )?(?:project )?([\w .-]{1,100}?)\.?", task, re.I)
    if not any((target, routine, app, project)):
        return None
    now = now or datetime.now().astimezone()
    if relative:
        word = relative[1].casefold()
        amount = int(word) if word.isdecimal() else {"one": 1, "two": 2, "three": 3, "five": 5, "ten": 10}[word]
        minutes = amount * (60 if relative[2].casefold() == "hour" else 1)
        if not 1 <= minutes <= 7 * 1440:
            return {"error": "Choose a delay between one minute and seven days."}
        when = now + timedelta(minutes=minutes)
    else:
        if named:
            hour, minute, day = (0 if named[1].casefold() == "midnight" else 12), 0, ""
        else:
            hour, minute = int(clock[2]), int(clock[3] or 0)
            suffix = (clock[4] or "").replace(".", "").casefold()
            if minute > 59 or (suffix and not 1 <= hour <= 12) or (not suffix and hour > 23):
                return {"error": "Give a valid local time, for example 11 am or 23:30."}
            if suffix:
                hour = hour % 12 + (12 if suffix == "pm" else 0)
            day = (clock[1] or clock[5] or "").casefold()
        if not day:
            before_time = text[:re.search(r"\b(?:at|on)\b", match[0], re.I).start()]
            day = "tomorrow" if "tomorrow" in before_time.casefold() else "today" if "today" in before_time.casefold() else ""
        when = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if day == "tomorrow" or (not day and when <= now):
            when += timedelta(days=1)
        # Resolve the Windows offset for the date, including a daylight-saving change.
        when = when.replace(tzinfo=None).astimezone() if now.tzinfo else when
    if routine:
        return {"action": "routine", "routine": routine[1], "when": when.isoformat()}
    if project:
        return {"action": "start", "project": project[1], "steps": [{"kind": task.split()[0].lower()}], "when": when.isoformat()}
    if not target:
        return {"action": "open_app", "app": app[1], "when": when.isoformat()}
    if app and not task[target.end():].strip():
        return {"action": "open_app", "app": app[1], "when": when.isoformat()}
    provider = target[1].casefold()
    message = task[target.end():].strip()
    message = re.sub(r"^(?:and\s+)?(?:send|tell|ask|write|type)\b\s*(?:(?:him|it|the ai)\s+)?(?:(?:this|the following)\s+(?:message|prompt)\s*)?", "", message, flags=re.I)
    message = message.lstrip(" :,-").strip()
    if len(message) >= 2 and (message[0], message[-1]) in {('"','"'), ("'","'"), ('“','”')}:
        message = message[1:-1]
    missing = not message or bool(re.fullmatch(r"(?:this|the|a) message(?: that i will give (?:it )?to you)?|that i will give (?:it )?to you", message, re.I))
    return {"action": "prompt_draft" if missing else "prompt", "provider": provider,
            "prompt": "" if missing else message, "when": when.isoformat()}
