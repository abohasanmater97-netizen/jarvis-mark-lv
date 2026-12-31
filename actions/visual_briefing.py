"""Open or configure the visual situation briefing."""

import re


BRIEFING_CONTROLS = (
    "stage", "stage-off", "stage-auto", "stage-manual", "orb",
    "next", "previous", "pause", "resume", "photo", "close-photo",
    "hands-on", "hands-off", "brief-hands-on", "brief-hands-off", "zoom-in", "zoom-out", "reset-photo",
    "overview", "sources", "media", "compare", "save", "refresh", "next-photo", "previous-photo", "latest",
)
_PHRASES = {
    "stage-auto": ("enable auto stage", "turn on auto stage", "enable automatic stage",
                   "open stage automatically", "شغل العرض التلقائي"),
    "stage-manual": ("disable auto stage", "turn off auto stage", "disable automatic stage",
                     "stop opening stage automatically", "وقف العرض التلقائي"),
    "stage": ("open stage", "open the stage", "stage mode", "open stage mode", "open cinema mode",
              "open the big screen", "افتح شاشة العرض", "افتح وضع العرض"),
    "stage-off": ("close stage", "close the stage", "exit stage mode", "close stage mode", "سكر شاشة العرض"),
    "orb": ("back to the orb", "back to orb", "that'll be all", "that will be all", "ارجع للكرة"),
    "overview": ("briefing overview", "show the briefing overview", "back to the overview", "ارجع للموجز", "عرض الملخص"),
    "sources": ("show briefing sources", "show the sources", "show sources", "briefing sources", "ورجيني المصادر", "اعرض المصادر"),
    "media": ("show briefing media", "show the media", "show the photos and videos", "ورجيني الصور والفيديوهات", "اعرض الوسائط"),
    "compare": ("compare briefs", "compare briefings", "compare the briefings", "compare with the previous brief",
                "compare the last two briefs", "قارن الموجزين", "قارن الملخصين"),
    "refresh": ("refresh briefing", "refresh this brief", "refresh the briefing", "update this briefing", "حدث الموجز", "حدّث الموجز"),
    "save": ("save this brief", "save this briefing", "save the briefing", "save briefing to notes",
             "save this briefing to notes", "احفظ الموجز", "احفظ الملخص", "احفظ الموجز بالملاحظات"),
    "latest": ("latest brief", "go to latest briefing", "latest briefing", "آخر موجز"),
    "next-photo": ("next photo", "next picture", "next image", "الصورة التالية", "الصورة اللي بعدها"),
    "previous-photo": ("previous photo", "previous picture", "previous image", "الصورة السابقة", "الصورة اللي قبلها"),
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
    "brief-hands-on": ("enable briefing hand controls", "turn on briefing hand controls", "enable hand controls for the briefing",
                       "شغل التحكم بالموجز بالإيد", "شغل التحكم باليد"),
    "brief-hands-off": ("disable briefing hand controls", "turn off briefing hand controls", "disable hand controls for the briefing",
                        "وقف التحكم بالموجز بالإيد", "وقف التحكم باليد"),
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
    phrase = phrase.replace("’", "'")
    phrase = re.sub(r"[, .!]+(?:thanks|thank you)(?: jarvis)?$", "", phrase)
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
        return "Opening the situation briefing." if service.open_panel() else "The briefing panel is unavailable."
    if service.present(topic, summary, manual=True):
        return f"Opening the visual briefing for {topic[:100]}."
    return "The visual briefing could not open."


TOOL = {
    "name": "visual_briefing",
    "description": (
        "Control the central visual briefing. For an explicitly requested visual briefing, use the user's public "
        "topic and optionally a short grounded answer. The panel looks up sources, images and playable media itself. "
        "Use stage to open the full-screen orb and cards, orb to clear the stage and stage-off to exit it. "
        "Use stage-auto or stage-manual only for an explicit request to enable or disable automatic Stage. "
        "Use next or previous for briefing history, pause or resume for the briefing's video previews, "
        "latest for the newest brief, overview, media or sources to focus, compare for adjacent briefs, "
        "refresh to repeat the public lookup, save only when explicitly asked to save this brief to local notes, "
        "next-photo and previous-photo to browse photos, "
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
