"""Parse explicit single desktop actions without a model round trip."""

import re

_SCREEN = r"(?:screen|display|monitor)\s*(one|two|three|[1-9])"
_POINT = r"(-?\d+)(?:\s*,\s*|\s+)(-?\d+)"
_MOVE = r"move (?:the |my )?(?:mouse|cursor|pointer)"
_NAMES = {"one": 1, "two": 2, "three": 3}


def _display(number):
    return _NAMES.get(number) or int(number)


def input_request(text):
    raw = re.sub(r"^(?:jarvis|(?:يا )?جارفيس)[، ,]+", "", text.strip(), flags=re.IGNORECASE)
    if match := re.fullmatch(r"(?:type exactly|اكتب بالضبط)\s+(.+)", raw, re.IGNORECASE):
        return {"action": "type", "text": match[1]}
    line = raw.casefold().rstrip(".!?؟").strip()
    if line in {"press volume up", "press volume down", "press volume mute", "press play pause"}:
        return {"action": "press", "key": line[6:].replace(" ", "")}
    if match := re.fullmatch(
        r"press ((?:(?:control|ctrl|alt|shift|windows|win)(?:\s*\+\s*| ))*"
        r"(?:[a-z0-9]|f(?:[1-9]|1[0-2])|enter|return|tab|escape|esc|space|backspace|"
        r"delete|home|end|page up|page down|(?:left|right|up|down)(?: arrow)?))",
        line,
    ):
        keys = match[1].replace(" arrow", "").replace("page ", "page")
        parts = re.split(r"\s*\+\s*| ", keys)
        return {"action": "press", "key": keys} if len(parts) == 1 else {"action": "hotkey", "keys": parts}
    if match := re.fullmatch(r"scroll (up|down|left|right)(?: (\d{1,3})(?: steps?)?)?", line):
        return {"action": "scroll", "direction": match[1], "amount": int(match[2] or 3)}
    if match := re.fullmatch(_MOVE + r" (left|right|up|down) (\d{1,4})(?: pixels?)?", line):
        d = int(match[2]) * (-1 if match[1] in ("left", "up") else 1)
        return {"action": "move", "dx" if match[1] in ("left", "right") else "dy": d}
    if match := re.fullmatch(
        _MOVE + r" (?:to|onto) (?:the )?(?:(?:center|centre|middle) of )?"
        r"(?:the )?" + _SCREEN,
        line,
    ):
        return {"action": "move", "center": True, "display": _display(match[1])}
    if match := re.fullmatch(
        r"drag (?:from )?" + _POINT + r"(?: on " + _SCREEN + r")? to " + _POINT + r"(?: on " + _SCREEN + r")?",
        line,
    ):
        params = {
            "action": "drag",
            "x1": int(match[1]),
            "y1": int(match[2]),
            "x2": int(match[4]),
            "y2": int(match[5]),
        }
        if match[3]:
            params["display"] = _display(match[3])
        if match[6]:
            params["end_display"] = _display(match[6])
        return params
    if match := re.fullmatch(r"((?:double |right |left )?click)(?: here)?", line):
        return {"action": match[1].replace(" ", "_")}
    display = {}
    if match := re.search(r" on (?:the )?" + _SCREEN + "$", line):
        display = {"display": _display(match[1])}
        line = line[: match.start()]
    if match := re.fullmatch(r"(" + _MOVE + r" to|(?:double |right |left )?click)(?: at| on)? " + _POINT, line):
        action = "move" if line.startswith("move") else match[1].replace(" ", "_")
        return {"action": action, "x": int(match[2]), "y": int(match[3]), **display}
    if match := re.fullmatch(r"(point at|hover over|click on|click|اضغط على|أشر إلى) (.{1,64})", line):
        label = match[2].strip("'\"“”")
        if label and re.search(r"[^\W\d_]", label) and not re.search(r"\b(then|and|after|before)\b", label):
            mode = "screen_click" if match[1].startswith(("click", "اضغط")) else "screen_move"
            return {"action": mode, "description": label, "exact_only": True, **display}
    return None
