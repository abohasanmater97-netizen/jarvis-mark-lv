"""Resolve common spoken scheduling requests without an LLM round trip."""
import re

from core.task_requests import resolve_time


def prompt_request(text, now=None):
    text = text.strip()
    prefix = r"^\s*(?:jarvis[ ,]+)?(?:(?:please|tomorrow|today|stay (?:a )?wake and|keep awake and|can you|i want you to)\s+)*"
    clock = re.match(prefix + r"(?:at|on)\s+(?:(today|tomorrow)\s+)?(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)?\b(?:\s+(today|tomorrow))?", text, re.I)
    relative = re.match(prefix + r"in\s+(\d+|one|two|three|four|five|ten|fifteen|twenty|thirty|an)\s+(minute|hour)s?\b", text, re.I)
    named = re.match(prefix + r"at\s+(midnight|noon)\b", text, re.I)
    match = clock or relative or named
    if match is None:
        return None
    task = text[match.end():].lstrip(". ,;")
    target = re.match(r"(?:(?:go to|open|use|ask|message|send (?:a prompt|a message) to)\s+(?:the\s+)?)(chat\s*gpt|gemini|claude|copilot)(?:\s+app)?\b", task, re.I)
    routine = re.fullmatch(r"(?:run|start) (?:the )?routine (.+?)\.?", task, re.I)
    app = re.fullmatch(r"open (?:the )?([\w .-]{1,100}?)\.?", task, re.I)
    project = re.fullmatch(r"(?:review|test|build) (?:my |the )?(?:project )?([\w .-]{1,100}?)\.?", task, re.I)
    if not any((target, routine, app, project)):
        return None
    day = re.search(r"\b(?:today|tomorrow)\b", match[0], re.I)
    if relative:
        value = f"in {relative[1]} {relative[2]}"
    else:
        value = named[1] if named else clock[2] + ":" + (clock[3] or "00") + (clock[4] or "")
        if day:
            value += " " + day[0]
    try:
        when = resolve_time(value, now)
    except ValueError as exc:
        return {"error": str(exc)}
    if routine:
        return {"action": "routine", "routine": routine[1], "when": when.isoformat()}
    if project:
        return {"action": "start", "project": project[1], "steps": [{"kind": task.split()[0].lower()}], "when": when.isoformat()}
    if not target:
        return {"action": "open_app", "app": app[1], "when": when.isoformat()}
    if app and not task[target.end():].strip():
        return {"action": "open_app", "app": app[1], "when": when.isoformat()}
    provider = "".join(target[1].casefold().split())
    message = task[target.end():].strip()
    message = re.sub(r"^(?:and\s+)?(?:send|tell|ask|write|type)\b\s*(?:(?:him|it|the ai)\s+)?(?:(?:this|the following)\s+(?:message|prompt)\s*)?", "", message, flags=re.I)
    message = message.lstrip(" :,-").strip()
    if len(message) >= 2 and (message[0], message[-1]) in {('"','"'), ("'","'"), ('“','”')}:
        message = message[1:-1]
    missing = not message or bool(re.fullmatch(r"(?:this|the|a) message(?: that i will give (?:it )?to you)?|that i will give (?:it )?to you", message, re.I))
    return {"action": "prompt_draft" if missing else "prompt", "provider": provider,
            "prompt": "" if missing else message, "when": when.isoformat()}
