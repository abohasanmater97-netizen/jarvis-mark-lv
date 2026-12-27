"""Exact Holo Screen commands. The legacy Holo Desk stays independent."""

import re

MODES = (
    "Engineering",
    "Education",
    "Workshop",
    "Mission",
    "Earth",
    "Computer",
    "Whiteboard",
    "Memory",
    "Research",
)
MODE_LABELS = (*MODES[:-2], "Galaxy", "Research")
DECKS = {
    "Engineering": (("Engine", "engine"), ("CPU", "cpu"), ("GPU", "gpu"), ("Mainboard", "motherboard")),
    "Education": (
        ("Solar system", "solar-system"),
        ("Atom", "atom"),
        ("Pyramid", "pyramid"),
        ("Hand", "human-hand"),
    ),
    "Workshop": (("PCB", "pcb"), ("ESP32", "esp32"), ("System", "system"), ("Layout", "floor-plan")),
}
ALIASES = {
    "mission control": "mission",
    "memory galaxy": "memory",
    "dual display": "dual",
    "use both screens": "dual",
    "galaxy": "memory",
    "map": "earth",
    "car engine": "engine",
    "piston": "part:piston",
    "separate the components": "explode",
    "exploded view": "explode",
    "explode the model": "explode",
    "x-ray": "xray",
    "x ray": "xray",
    "x-ray mode": "xray",
    "turn on x-ray": "xray",
    "put it back together": "assemble",
    "explain this": "explain",
    "explain that": "explain",
    "what is this": "explain",
    "explain this part": "explain",
    "reset view": "reset",
    "turn this into 3d": "extrude",
    "convert drawing to 3d": "extrude",
    "draw": "whiteboard",
    "next workspace": "next",
    "previous workspace": "previous",
    "scan object": "scan",
    "identify object": "scan",
    "open keyboard": "keyboard",
    "hide keyboard": "keyboard",
    "pause gestures": "pause",
    "resume gestures": "resume",
    "show menu": "menu",
    "show camera": "mirror_on",
    "show my hands": "mirror_on",
    "camera background": "mirror_on",
    "show camera background": "mirror_on",
    "hide camera background": "studio",
    "hide camera": "studio",
    "enable head tracking": "track",
    "disable head tracking": "untrack",
    "open": "open",
    "start": "open",
    "activate": "open",
    "stop": "close",
    "exit": "close",
    "solar system": "solar-system",
    "human hand": "human-hand",
    "floor plan": "floor-plan",
}


def research_command(text):
    text = re.sub(r"^(?:and |then |please |can you |could you )+", "", text.strip().casefold())
    followups = {
        "next photo": "photo-next",
        "previous photo": "photo-back",
        "close photo": "cancel",
        "refresh research": "refresh-research",
        "read the overview": "read-overview",
        "when did he last play": "last-match",
        "when did she last play": "last-match",
        "when did he play last": "last-match",
        "when was the last time he played": "last-match",
        "when was the last time she played": "last-match",
        "when was the last time he play": "last-match",
        "when was his last match": "last-match",
        "when was her last match": "last-match",
        "show the last match": "last-match",
        "show his last match": "last-match",
    }
    if text in followups:
        return followups[text]
    match = re.fullmatch(
        r"(?:(?:show(?: me)?|put|bring up|display|find|get(?: me)?|add|give me) (?:some |the |all |a |an )?"
        r"(?:(?:pictures?|photos?|images?|information|research|everything|things|news|details)"
        r"(?: and (?:research|information|news|photos))? (?:of |about |on |for )?)?"
        r"|research (?:on |about )?|look up |tell me about |(?:photos|pictures|images) (?:of |about )"
        r"|(?:اعرض|حط|ورجيني|جيب) (?:لي )?(?:صور |معلومات )?(?:عن |لـ)?|ابحث عن )(.+)",
        text,
    )
    if not match:
        return None
    subject = re.sub(r" (?:inside|in|on|into) (?:it|here|there|the holo screen|holo screen)$", "", match[1])
    subject = re.sub(
        r" and (?:tell me |show me )?(?:when (?:he|she) (?:last played|played last)|(?:his |her )?(?:last match|last game|latest news|research))$",
        "",
        subject,
    )
    subject = re.sub(
        r" (?:things|stuff|photos|pictures|images)$",
        "",
        subject,
    )
    return "research " + subject.strip()


def phrase(text, active=False):
    text = re.sub(r"^(?:jarvis|(?:يا )?جارفيس)[، ,]+", "", text.strip().casefold().rstrip(".!?؟"))
    if text in ("افتح الهولو", "افتح شاشة الهولو", "شغل شاشة الهولو", "شغل الهولو"):
        return "open"
    if text in ("سكر شاشة الهولو", "أغلق شاشة الهولو", "سكر الهولو"):
        return "close"
    arabic = re.fullmatch(r"(?:افتح|شغل) (?:شاشة )?الهولو[، ,]+و?(.+)", text)
    if arabic:
        return research_command(arabic[1])
    match = re.fullmatch(
        r"(?:(open|start|show|activate|launch|close|stop|exit|turn on|turn off) )?"
        r"(?:the )?(?:holo ?screen|holographic (?:workspace|screen)|holo workspace)"
        r"(?: on (?:display|screen|monitor) (one|two|[1-9]))?(?:[, ]+(.+))?",
        text,
    )
    if match:
        if match[1] in {"stop", "close", "exit", "turn off"}:
            return "close"
        if match[2]:
            return "display " + {"one": "1", "two": "2"}.get(match[2], match[2])
        if not match[3]:
            return "open"
        text = re.sub(r"^and ", "", match[3])
        active = True
    if active:
        if text in ALIASES:
            return ALIASES[text]
        key = re.sub(r"^(?:open |switch to |show me |show |activate )(?:a |the )?", "", text)
        if (
            key in ALIASES
            or key in (m.lower() for m in MODES)
            or key
            in {
                "engine",
                "explode",
                "assemble",
                "xray",
                "whiteboard",
                "isolate",
                "wireframe",
                "recenter",
                "simulate",
                "reset layout",
                "play",
                "explain",
                "separate",
                "extrude",
                "pause",
                "resume",
                "keyboard",
                "satellites",
                "graph",
                "cpu",
                "gpu",
                "esp32",
                "pcb",
                "motherboard",
                "undo",
                "redo",
            }
        ):
            return ALIASES.get(key, key)
        if (
            match
            or re.search(
                r"\b(?:photos?|pictures?|images?|news|research|inside it|things|last match|last play|last time|play last|overview|صور|معلومات|ابحث)\b",
                text,
            )
            or text.startswith(("tell me about ", "look up "))
        ):
            return research_command(text) or (text if match else None)
    return None
