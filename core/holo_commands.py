"""Exact Holo Screen commands. The legacy Holo Desk stays independent."""

import re

MODES = ("Engineering", "Education", "Workshop", "Mission", "Earth", "Computer", "Whiteboard", "Memory")
MODE_LABELS = (*MODES[:-1], "Galaxy")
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


def phrase(text, active=False):
    text = re.sub(r"^(?:jarvis|(?:يا )?جارفيس)[، ,]+", "", text.strip().casefold().rstrip(".!?؟"))
    if text in ("افتح الهولو", "افتح شاشة الهولو", "شغل شاشة الهولو", "شغل الهولو"):
        return "open"
    if text in ("سكر شاشة الهولو", "أغلق شاشة الهولو", "سكر الهولو"):
        return "close"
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
        return match[3] or "open"
    if active:
        if text in ALIASES and ALIASES[text] in {"mirror_on", "studio"}:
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
    return None
