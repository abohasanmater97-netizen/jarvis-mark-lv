"""Natural-language and Live tool entry for desktop widgets."""

import re


def widget_request(text):
    text = re.sub(
        r"^(?:(?:please|can you|could you|would you) )+", "", text.strip().rstrip(".!?؟"), flags=re.IGNORECASE
    )
    if match := re.fullmatch(
        r"(enable|start|disable|stop) widget (?:hand controls|gestures)", text, re.IGNORECASE
    ):
        return {"action": "hands-on" if match[1].lower() in ("enable", "start") else "hands-off"}
    match = re.fullmatch(
        r"(?:(?:show|find|get|give|compare|recommend)(?: me)? )?(?:(?:the )?(?:best |top )?(?:three |3 )?)"
        r"(?:(?:digital|mirrorless) )?cameras? (?:for )?(?:under|below|less than) "
        r"([$£]|usd|gbp)?\s*(\d{1,3}(?:,\d{3})+|\d+|one thousand|a thousand)(?: (dollars|pounds|usd|gbp))?",
        text,
        re.IGNORECASE,
    )
    if match:
        unit = (match[1] or match[3] or "usd").casefold()
        budget = match[2].replace(",", "")
        return {
            "action": "cameras",
            "currency": "GBP" if unit in ("gbp", "£", "pounds") else "USD",
            "budget": int(budget[:8]) if budget.isdecimal() else 1000,
        }
    if match := re.fullmatch(
        r"(?:show|open|select|inspect)(?: me)? (?:the )?(?:(?:camera|option|card) )?"
        r"(first|second|third|one|two|three|[123])(?: one| option| camera| card)?",
        text,
        re.IGNORECASE,
    ):
        index = next(
            n
            for n, group in enumerate(
                (("first", "one", "1"), ("second", "two", "2"), ("third", "three", "3")), 1
            )
            if match[1].casefold() in group
        )
        if re.search(r"\b(?:camera|card|option)\b", text, re.IGNORECASE):
            return {"action": "select", "index": index}
    if re.fullmatch(
        r"(?:show|open|import|load|chart)(?: me)? (?:my )?(?:instagram (?:analytics|insights|stats)|"
        r"(?:daily |instagram )?analytics widget)(?: (?:for|from) (?:the )?last (?:7|seven) days)?",
        text,
        re.IGNORECASE,
    ):
        return {"action": "analytics"}
    if text.casefold() in {
        "show my habits",
        "show my daily habits",
        "open my habits",
        "اعرض عاداتي",
        "افتح عاداتي",
    }:
        return {"action": "tracker"}
    if match := re.fullmatch(
        r"(?:(?:make|create|build)(?: me)? a widget to )?track (?:my )?(?:daily )?habits"
        r"(?:[\s:,]+(.+))?",
        text,
        re.IGNORECASE,
    ):
        return {"action": "tracker", "items": match[1] or ""}
    if match := re.fullmatch(
        r"(?:create|make|build|add|open|show|start)(?: me)? (?:a |my |the )?"
        r"(?:(?:daily )?habits? tracker|(?:daily )?tracker|checklist)(?: widget)?"
        r"(?: (?:called|named) (.{1,56}?))?(?:(?:\s*[:,]\s*| (?:for|with|to track) )(.+))?",
        text,
        re.IGNORECASE,
    ):
        return {"action": "tracker", "name": match[1] or "", "items": match[2] or ""}
    if match := re.fullmatch(r"(?:add (?:a )?habit|أضف عادة) (.+)", text, re.IGNORECASE):
        return {"action": "tracker", "items": match[1]}
    if match := re.fullmatch(
        r"(mark|check off|check|uncheck|complete|أنجزت) (?:habit |item |العادة )"
        r"(.+?)(?: (?:as )?(?:done|complete|completed))?(?: today)?",
        text,
        re.IGNORECASE,
    ):
        label = match[2].strip()
        return {
            "action": "undo" if match[1].lower() == "uncheck" else "done",
            "item": {"one": "1", "two": "2", "three": "3"}.get(label.casefold(), label),
        }
    if text.casefold() in ("close widget", "close the widget", "close tracker", "close camera comparison"):
        return {"action": "close"}
    return None


def dashboard_widget(parameters, player=None):
    if not hasattr(player, "show_widget"):
        return "Open the desktop dashboard to use widgets."
    return player.show_widget(parameters)


TOOL = {
    "name": "dashboard_widget",
    "description": (
        "Open a daily habit tracker or named checklist. Supply optional comma-separated items to append. "
        "Use done/undo with the exact item or one-based item number on the current tracker. "
        "Compare cameras under the requested budget in USD or GBP. Select a comparison card by index. "
        "Analytics charts a CSV the user chooses locally. Enable hands-on only on explicit request for widget "
        "camera gestures, hands-off to stop. Close hides the widget."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "enum": [
                    "tracker",
                    "done",
                    "undo",
                    "cameras",
                    "select",
                    "analytics",
                    "close",
                    "hands-on",
                    "hands-off",
                ],
            },
            "name": {"type": "STRING"},
            "items": {"type": "STRING"},
            "item": {"type": "STRING"},
            "index": {"type": "INTEGER"},
            "budget": {"type": "INTEGER"},
            "currency": {"type": "STRING", "enum": ["GBP", "USD"]},
        },
        "required": ["action"],
    },
    "handler": dashboard_widget,
}
