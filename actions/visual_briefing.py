"""Open or configure the visual situation briefing."""

import re


BRIEFING_CONTROLS = (
    "next", "previous", "pause", "resume", "photo", "close-photo",
    "hands-on", "hands-off", "brief-hands-on", "brief-hands-off", "zoom-in", "zoom-out", "reset-photo",
)
_PHRASES = {
    "next": ("next brief", "next briefing", "الموجز التالي", "الملخص التالي"),
    "previous": ("previous brief", "previous briefing", "last brief", "الموجز السابق", "الملخص السابق"),
    "pause": ("pause videos", "pause the videos", "pause briefing videos", "pause the briefing videos",
              "pause the briefing video",
              "pause video previews", "وقف الفيديوهات", "وقّف الفيديوهات"),
    "resume": ("resume videos", "resume the videos", "resume briefing videos", "resume the briefing videos",
               "resume video previews", "resume the briefing video", "play the briefing videos",
               "كمل الفيديوهات", "كمّل الفيديوهات"),
    "close-photo": ("close photo", "close the photo", "close the image", "سكر الصورة", "سكّر الصورة"),
    "hands-on": ("enable photo hand controls", "turn on photo hand controls",
                 "شغل التحكم بالصورة بالإيد", "شغّل التحكم بالصورة بالإيد"),
    "hands-off": ("disable photo hand controls", "turn off photo hand controls",
                  "وقف التحكم بالصورة بالإيد", "وقّف التحكم بالصورة بالإيد"),
    "zoom-in": ("zoom in on the photo", "zoom in on the image", "كبر الصورة", "كبّر الصورة"),
    "zoom-out": ("zoom out on the photo", "zoom out on the image", "صغر الصورة", "صغّر الصورة"),
    "reset-photo": ("reset photo zoom", "reset the photo zoom", "رجع الصورة لحجمها"),
    "brief-hands-on": ("enable briefing hand controls", "turn on briefing hand controls", "enable hand controls for the briefing"),
    "brief-hands-off": ("disable briefing hand controls", "turn off briefing hand controls", "disable hand controls for the briefing"),
}
_CONTROL_PHRASES = {phrase: action for action, phrases in _PHRASES.items() for phrase in phrases}
_PHOTO_NUMBER = {"first": 1, "one": 1, "second": 2, "two": 2}
_PHOTO_PHRASE = re.compile(
    r"(?:open|show|enlarge)(?: me)? (?:the )?(?:(first|second) (?:photo|image|picture)"
    r"|(?:photo|image|picture)(?: (?:number )?(one|two|\d+))?)"
)


def briefing_control(text):
    phrase = " ".join(str(text).casefold().strip(" .!?,؟،").split())
    phrase = re.sub(r"^(?:(?:hey )?jarvis|(?:يا )?جارفيس)[، ,]+", "", phrase)
    phrase = re.sub(r"^(?:please |can you |could you )?(?:(?:go|skip) to (?:the )?)?", "", phrase)
    phrase = phrase.removesuffix(" please")
    if action := _CONTROL_PHRASES.get(phrase):
        return action, 1
    if phrase in {"افتح الصورة الأولى", "افتح الصورة الثانية"}:
        return "photo", 1 if phrase.endswith("الأولى") else 2
    match = _PHOTO_PHRASE.fullmatch(phrase)
    if match:
        number = match[1] or match[2] or "1"
        return "photo", _PHOTO_NUMBER.get(number, number)
    return None


def visual_briefing(parameters, player=None):
    service = getattr(player, "visual_briefs", None)
    if not service:
        return "The visual briefing is available in the desktop dashboard."
    action = parameters.get("action", "show")
    if action in BRIEFING_CONTROLS:
        return player.control_visual_briefing(action, parameters.get("photo", 1))
    if action in {"on", "off"}:
        service.configure(action == "on")
        if action == "off":
            player.close_visual_briefing()
        return f"Automatic visual briefings are {action}."
    if action == "close":
        player.close_visual_briefing()
        return "Closed the situation briefing."
    if action == "status":
        return "Automatic visual briefings are on." if service.enabled else "Automatic visual briefings are off."
    topic = str(parameters.get("topic") or "").strip()
    summary = str(parameters.get("summary") or "").strip()
    if not topic:
        return "Give me a topic for the situation briefing."
    if service.present(topic, summary, manual=True):
        return f"Opening the visual briefing for {topic[:100]}."
    return "The visual briefing could not open."


TOOL = {
    "name": "visual_briefing",
    "description": (
        "Control the central visual briefing. For an explicitly requested visual briefing, use the user's public "
        "topic and optionally a short grounded answer. The panel looks up sources, images and playable media itself. "
        "Use next or previous for briefing history, pause or resume for the briefing's video previews, "
        "photo with a one-based photo number to enlarge a briefing image, and close-photo to close it. "
        "Use brief-hands-on or brief-hands-off for hands-free dashboard navigation, hands-on or hands-off for "
        "photo camera controls, and zoom-in, zoom-out or reset-photo for the enlarged image. "
        "Ordinary informational answers already get an automatic briefing."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "enum": ["show", "on", "off", "close", "status", *BRIEFING_CONTROLS]},
        "photo": {"type": "INTEGER", "description": "One-based photo number. Defaults to 1."},
        "topic": {"type": "STRING"}, "summary": {"type": "STRING"},
    }, "required": ["action"]},
    "handler": visual_briefing,
}
