"""Ephemeral, read-only interpretations of the current watch session.

No OCR strings, window titles or user file names go in these records. The same
bounded vocabulary is safe to describe to a voice model and draw on the HUD.
"""
import re
from dataclasses import dataclass

from core.screen_categories import LABELS

# Strong application cues beat a visual guess. Keep alerts separate from the
# activity so a terminal error on a code screen doesn't replace its identity.
_APPS = (
    ("Code editor", r"visual studio code|pycharm|android studio|intellij idea|notepad\+\+"),
    ("Spreadsheet", r"microsoft excel|google sheets|libreoffice calc|\.xlsx\b"),
    ("Presentation", r"powerpoint|google slides|libreoffice impress"),
    ("Document", r"microsoft word|google docs|libreoffice writer|\.docx\b"),
    ("Design", r"autodesk fusion|autocad|solidworks|\bblender\b"),
    ("Electronics", r"\bkicad\b|easyeda|altium designer"),
    ("Calendar", r"google calendar|outlook calendar"),
    ("Map", r"google maps|openstreetmap|bing maps"),
    ("Terminal", r"windows powershell|command prompt|windows terminal"),
    ("Messages", r"\bwhatsapp\b|\btelegram\b"),
    ("Browser", r"google chrome|microsoft edge|mozilla firefox"),
)
_CATEGORIES = dict(zip(LABELS, (
    "Code editor", "Spreadsheet", "Presentation", "Document", "Map", "3D model",
    "Electronics", "Music", "Messages", "Video editor", "Calendar", "Web search",
    "Dashboard", "Terminal", "Desktop", "Game", "Photo", "Blank",
), strict=True))
_SIGNALS = (
    ("Build failed", r"\b(?:build failed|compilation failed|failed to compile)\b"),
    ("Test failures", r"\b(?:[1-9]\d* failed\b|failed \(failures=[1-9]|tests? failed\b)"),
    ("Missing dependency", r"modulenotfounderror|no module named|cannot find module"),
    ("Python error", r"traceback \(most recent call last\)|\b(?:type|syntax|value|attribute|name)error:"),
    ("Connection issue", r"err_connection_|connection refused|connection timed out|no internet connection"),
    ("Build succeeded", r"\bbuild (?:succeeded|successful)\b"),
    ("Tests passed", r"\b(?:all tests passed|[1-9]\d* passed)\b"),
    ("Download complete", r"\bdownload complete\b"),
)
_WARNINGS = frozenset(key for key, _ in _SIGNALS[:5])


@dataclass(frozen=True)
class Reading:
    index: int
    name: str
    focus: bool
    activity: str
    signal: str
    change: str
    changed_at: float
    lines: int

    @property
    def warning(self):
        return self.signal in _WARNINGS


def interpret(title, lines, category):
    text = "\n".join(lines)[:12000].casefold()
    title = title.casefold()
    app = next((label for label, pattern in _APPS if re.search(pattern, title)), "")
    visual = _CATEGORIES.get(category, "")
    if not app or app == "Browser":
        if visual and visual not in {"Desktop", "Blank"}:
            app = visual
        else:
            app = next((label for label, pattern in _APPS[:-1] if re.search(pattern, text)), app)
    signal = next((label for label, pattern in _SIGNALS if re.search(pattern, text)), "")
    if not app and signal in {"Python error", "Build failed", "Missing dependency", "Test failures"}:
        app = "Development"
    return app or visual or ("Text visible" if lines else "Unclear"), signal


def signal_phrase(signal):
    return {
        "Build failed": "the build failed",
        "Test failures": "some tests failed",
        "Missing dependency": "a dependency is missing",
        "Python error": "there's a Python error",
        "Connection issue": "the connection failed",
        "Build succeeded": "the build succeeded",
        "Tests passed": "the tests passed",
        "Download complete": "a download finished",
    }[signal]


def describe(rows, monitor, changes, now):
    if monitor:
        rows = [row for row in rows if row.index == monitor]
        if not rows:
            return f"Display {monitor} isn't reporting. Check the Windows display layout."
    if not rows:
        return "I'm still checking the displays."
    sentences = []
    for row in rows:
        label = f"Display {row.index}"
        if row.focus:
            label += ", currently in focus,"
        detail = {"Unclear": "is hard to identify", "Text visible": "contains text"}.get(
            row.activity, "appears to show " + {
                "Electronics": "an electronics design", "Messages": "a conversation",
                "Development": "development tools", "Desktop": "the desktop",
                "Music": "a music player",
            }.get(row.activity, "a " + row.activity.lower())
        )
        sentence = f"{label} {detail}."
        if row.signal:
            sentence += f" It looks like {signal_phrase(row.signal)}."
        if changes:
            age = max(0, int(now - row.changed_at))
            sentence += f" {row.change} " + ("just now." if age < 2 else f"{age} seconds ago.")
        sentences.append(sentence)
    if len(rows) > 1 and not changes:
        issue = next((row for row in rows if row.warning), None)
        if issue:
            sentences.append(f"I'd check display {issue.index} first.")
    return " ".join(sentences)


def regions(items, shape):
    """Index coarse text positions in RAM. Suppress credential and long numeric lines."""
    from core.personal_memory import sensitive

    height, width = shape[:2]
    result = []
    for item in items[:400]:
        if sensitive(item.text) or re.search(r"\d{5}|[A-Za-z0-9_-]{32}", item.text):
            continue
        text = " ".join(item.text.casefold().split())[:160]
        x = max(0, min(2, int(3 * (item.x + item.width / 2) / width)))
        y = max(0, min(2, int(3 * (item.y + item.height / 2) / height)))
        result.append((text, y * 3 + x))
    return tuple(result)


def locate(index, query):
    query = " ".join(query.casefold().split()).strip("'“”\"")
    if not 2 <= len(query) <= 80:
        return "Give me a short label to find."
    targets = ("top left", "top centre", "top right", "middle left", "centre",
               "middle right", "bottom left", "bottom centre", "bottom right")
    matches = []
    for number, entries in index.items():
        if entries is None:
            continue
        positions = dict.fromkeys(pos for text, pos in entries if query in text)
        if positions:
            names = [targets[pos] for pos in positions][:3]
            matches.append(f"Display {number}, " + " and ".join(names))
    if matches:
        return ". ".join(matches) + "."
    if not index or all(values is None for values in index.values()):
        return "I don't have a current text reading."
    return "I couldn't locate that label in the readable text."


def command(phrase):
    """Reading an existing session must never start a new one."""
    phrase = " ".join(phrase.casefold().replace("’", "'").split()).rstrip(" .!?؟")
    phrase = re.sub(r"^(?:(?:hey )?jarvis|(?:يا )?جار[فڤ]يس)[، ,]+", "", phrase)
    phrase = re.sub(r"^(?:please |can you |could you )", "", phrase)
    if phrase in {"شو شايف على الشاشتين", "شو عم تشوف عالشاشتين", "شو في على الشاشتين"}:
        return "/screens"
    if phrase in {"شو تغير على الشاشتين", "شو تغير عالشاشتين"}:
        return "/screens changes"
    group = (r"(?:(?:each of |both of )?(?:(?:both|all|my|the|two|these|your|of|each) )*"
             r"(?:screens|monitors|displays)|(?:my |the )?laptop(?: screen)? and (?:my |the )?"
             r"(?:second |external )?(?:monitor|display|screen))")
    if re.fullmatch(r"(?:compare|summarise|summarize|describe|explain) " + group, phrase):
        return "/screens"
    if re.fullmatch(r"(?:what(?:'s| is| has)? changed|what changed|what has been changing)"
                    r"(?: (?:on|across) " + group + ")", phrase):
        return "/screens changes"
    prefix = (r"(?:what (?:can |do )?you see (?:on|across)|what(?:'s| is) (?:happening |open )?on|"
              r"what am i (?:doing|working on) (?:on|across)|tell me what you see on|describe)")
    if re.fullmatch(prefix + " " + group, phrase):
        return "/screens"
    search = re.fullmatch(r"(?:which (?:screen|monitor|display) (?:has|shows|contains|is showing) (.{2,80})|"
                          r"(?:find|locate|where is) (.+?) (?:on|across) " + group + ")", phrase)
    if search:
        return "/screen-find " + (search[1] or search[2])
    single = re.fullmatch(prefix + r" (?:my |the )?(?:(first|second|third) (?:screen|monitor|display)|"
                          r"(?:screen|monitor|display) (?:number )?(one|two|three|[1-9]))", phrase)
    if single:
        word = single[1] or single[2]
        number = {"first": 1, "second": 2, "third": 3, "one": 1, "two": 2, "three": 3}.get(word, word)
        return f"/screens {number}"
    return None
