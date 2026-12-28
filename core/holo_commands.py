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
    "Forma",
)
MODE_LABELS = (*MODES[:-3], "Galaxy", "Research", "Forma")
FORMA_PAGES = {
    "today": "today",
    "overview": "today",
    "schedule": "schedule",
    "water": "water",
    "training": "training",
    "nutrition": "nutrition",
    "progress": "progress",
    "settings": "settings",
    "الجدول": "schedule",
    "الماء": "water",
    "التدريب": "training",
    "التغذية": "nutrition",
}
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


def video_command(text):
    controls = {
        "make the video bigger": "video:bigger",
        "make video bigger": "video:bigger",
        "make video smaller": "video:smaller",
        "make the video smaller": "video:smaller",
        "enlarge video": "video:bigger",
        "shrink video": "video:smaller",
        "pause videos": "video:pause-all",
        "pause all videos": "video:pause-all",
        "pause the videos": "video:pause-all",
        "hide videos": "video:hide",
        "show videos": "video:show",
        "show me videos": "video:show",
        "شغل الفيديو": "video:play",
        "وقف الفيديو": "video:pause",
        "كبر الفيديو": "video:bigger",
        "صغر الفيديو": "video:smaller",
    }
    if text in controls:
        return controls[text]
    if re.fullmatch(
        r"(?:show(?: me)?|put|add|bring up) (?:some |the )?(?:videos?|clips?)(?: (?:too|as well|of him|of her|about it|about him|about her))?",
        text,
    ):
        return "video:show"
    control = re.fullmatch(r"(play|pause|resume|stop) (?:the )?(?:video|clip)(?: (one|two|1|2))?", text)
    if control:
        slot = {"one": "0", "two": "1", "1": "0", "2": "1"}.get(control[2], "")
        action = "play" if control[1] in ("play", "resume") else "pause"
        return f"video{slot}:{action}"
    search = re.fullmatch(
        r"(?:(play|show(?: me)?|put|add|find|get(?: me)?|bring up|اعرض|حط|شغل|ورجيني) )?"
        r"(?:a |some |the )?(?:(?:photos|pictures|images) and )?(?:videos?|clips?|فيديوهات|فيديو)"
        r"(?: and (?:photos|pictures|images))? (?:of |about |on |for |عن )?(.+)",
        text,
    )
    if search:
        topic = re.sub(r" (?:inside|on|in) (?:it|here|the holo screen|holo screen)$", "", search[2])
        prefix = "play-video " if search[1] in ("play", "شغل") else "videos "
        if topic in ("him", "her", "it", "this", "them", "that"):
            return "video:play" if prefix == "play-video " else "video:show"
        return prefix + topic
    return None


def research_command(text):
    text = re.sub(r"^(?:and |then |please |can you |could you )+", "", text.strip().casefold())
    if video := video_command(text):
        return video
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
        r" (?:things|stuff|photos|pictures|images|videos)$",
        "",
        subject,
    )
    return "research " + subject.strip()


# Common microphone transcriptions of the wake word. Only strip at the edges
# of an otherwise complete Forma command.
FORMA_WAKE = r"(?:(?:hey|hi|ok|okay) )?(?:jarv[ieu]s|joves|javis|jar vis|(?:يا )?جار[فڤ]يس)"


def forma_target(text):
    """Match whole requests to display Forma. Never rewrite a note or a message body."""
    words = re.sub(r"[\s،,.!?:؟]+", " ", text.casefold()).strip()
    words = re.sub(rf"^{FORMA_WAKE} ", "", words)
    words = re.sub(r"^(?:please |can you |could you )+", "", words).removesuffix(" please")
    words = re.sub(r"^(?:open|start|show) (?:the )?holo ?screen (?:and )?", "", words)
    words = re.sub(r" (?:on|in) (?:the )?holo ?screen$", "", words)
    words = re.sub(r" على (?:شاشة )?الهولو$", "", words)
    brand = r"(?:forma|froma|for ma|form a|فورما)"
    # Open the water page directly instead of asking vision to read the screen.
    tracker = r"(?:water|hydration) (?:tracker|tracking|trucking|log|intake)"
    check = (r"(?:see|check|show(?: me)?|tell me) (?:what|how much)(?: water)? "
             r"(?:i (?:drink|drank|had)|i(?:'ve| have) (?:drunk|had)|did i drink)(?: today)?")
    if re.fullmatch(
        rf"(?:yeah )?(?:open|show(?: me)?|bring up|display) (?:my |the )?"
        rf"(?:{brand}(?: app)?(?: (?:on|in) (?:the )?holo ?screen)? and {check}|"
        rf"(?:{brand} )?{tracker}(?: and (?:{check}|(?:see|check) how much)(?: and tell me)?)?)",
        words,
    ):
        return "forma water"
    match = re.fullmatch(
        rf"(?:show(?: me)?|pull up|bring up|display|open|launch|edit|افتح|اعرض|ورجيني|فرجيني) "
        rf"(?:(?:my|the) )?{brand}(?: app)?(?: (.+?))?(?: (?:for )?today)?",
        words,
    )
    if match:
        name = match[1] or "schedule"
        if name in {"timetable", "daily schedule", "plan", "جدولي", "جدول"}:
            name = "schedule"
        if name in FORMA_PAGES:
            return "forma " + FORMA_PAGES[name]
    if re.fullmatch(
        rf"(?:show(?: me)?|open|display) (?:my |the )?(?:schedule|timetable) (?:on|from|in) {brand}", words
    ):
        return "forma schedule"
    if re.fullmatch(rf"(?:افتح|ورجيني|فرجيني|اعرض) (?:جدولي|جدول)(?: على| في)? {brand}", words):
        return "forma schedule"
    # Only accept homophones in an explicit request to view the planner.
    if re.fullmatch(
        r"(?:open|show(?: me)?|display) (?:my |the )?(?:former|four ma|formah|for my|pharma) (?:schedule|timetable)",
        words,
    ):
        return "forma schedule"
    return None


def phrase(text, active=False):
    if target := forma_target(text):
        return target
    text = re.sub(r"^(?:jarvis|(?:يا )?جارفيس)[، ,]+", "", text.strip().casefold().rstrip(".!?؟"))
    match = re.fullmatch(
        r"(?:(?:open|show|launch|افتح|اعرض) )?(?:my )?(?:forma|فورما)(?: (.+?))? "
        r"(?:(?:on|in) (?:the )?holo ?screen|على (?:شاشة )?الهولو)",
        text,
    )
    if match and (not match[1] or match[1] in FORMA_PAGES):
        return "forma " + FORMA_PAGES.get(match[1], "schedule")
    if text in {"افتح الهولو وفورما", "افتح شاشة الهولو وافتح فورما", "افتح الهولو وافتح فورما"}:
        return "forma"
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
        if text in {"my water", "water log", "open water", "show my water"}:
            return "forma water"
        if text in {"افتح فورما", "فورما"}:
            return "forma"
        match = re.fullmatch(r"(?:(?:open|show|افتح) )?(?:my )?(?:forma|فورما) (.+)", text)
        if match and match[1] in FORMA_PAGES:
            return "forma " + FORMA_PAGES[match[1]]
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
                r"\b(?:videos?|clips?|photos?|pictures?|images?|news|research|inside it|things|last match|last play|last time|play last|overview|صور|معلومات|ابحث|ال?فيديو|فيديوهات|فيديو)\b",
                text,
            )
            or text.startswith(("tell me about ", "look up "))
        ):
            return research_command(text) or (text if match else None)
    return None
