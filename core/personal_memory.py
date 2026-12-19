"""Shared profile for laptop speech, text and Live tools. No model is needed for a fact."""
from __future__ import annotations

import hashlib
import re

from memory import memory_manager as store

# One stable key per attribute, including common UK spellings and spoken Arabic.
_FIELDS = {
    "name": ("identity", "name", "اسمي"),
    "nickname": ("identity", "nickname", "لقبي"),
    "city": ("identity", "city", "مدينتي"),
    "school": ("identity", "school", "مدرستي"),
    "birthday": ("identity", "birthday", "عيد ميلادي"),
    "age": ("identity", "age", "عمري"),
    "job": ("identity", "job", "وظيفتي"),
    "learning_style": ("preferences", "learning style", "طريقة دراستي"),
    "favorite_color": ("preferences", "favourite colour", "لوني المفضل"),
    "favorite_food": ("preferences", "favourite food", "أكلتي المفضلة"),
    "favorite_subject": ("preferences", "favourite subject", "مادتي المفضلة"),
    "favorite_game": ("preferences", "favourite game", "لعبتي المفضلة"),
    "current_project": ("projects", "current project", "مشروعي الحالي"),
}
_ALIASES = {label: key for key, (_, en, ar) in _FIELDS.items() for label in (en, ar, key.replace("_", " "))}
_ALIASES.update({"full name": "name", "home city": "city", "learning preference": "learning_style",
                 "project": "current_project", "مشروعي": "current_project", "اكلتي المفضلة": "favorite_food"})
_SECRET = re.compile(r"\b(?:password|passcode|api[ _-]?key|access[ _-]?token|secret[ _-]?key|pin code|otp|"
                     r"recovery phrase|private key|credit card|cvv)\b|كلمة (?:السر|المرور)|رمز التحقق|"
                     r"\b(?:sk-|ghp_|github_pat_|AIza)[\w-]{12,}", re.I)


def sensitive(text):
    return bool(_SECRET.search(text))


def _key(label):
    label = " ".join(label.replace("_", " ").casefold().split())
    label = label.replace("favourite", "favorite").replace("colour", "color")
    if label in _ALIASES:
        return _ALIASES[label]
    if re.fullmatch(r"favorite [a-z ]{2,36}|(?:mother|father|sister|brother|friend|dog|cat)(?:'s)? name", label):
        return label.replace("'s", "").replace(" ", "_")
    return None


def _category(key):
    if key in _FIELDS:
        return _FIELDS[key][0]
    if key.startswith("favorite_"):
        return "preferences"
    return "relationships" if key.endswith("_name") else "notes"


def _fact(key, value):
    return {"action": "save", "category": _category(key), "key": key, "value": value.strip()}


def parse(text):
    if not text or text.startswith("/"):
        return None
    phrase = re.sub(r"^(?:(?:hey )?jarvis|(?:يا )?جار[فڤ]يس)[، ,]+", "", text.strip(), flags=re.I)
    phrase = re.sub(r"^(?:please |actually[, ]+|no[, ]+|لأ، |لا، )", "", phrase, flags=re.I)
    question = phrase.endswith(("?", "؟"))
    phrase = phrase.rstrip(" .!?؟").replace("’", "'")
    lower = phrase.casefold()
    if lower in {"what do you remember about me", "what do you know about me", "show my profile",
                 "show my memories", "شو بتعرف عني", "شو بتتذكر عني", "ماذا تعرف عني"}:
        return {"action": "list"}
    lookup = re.fullmatch(r"(?:what(?:'s| is) my |do you (?:know|remember) my |tell me my |"
                          r"who is my |شو |ما هو |ما هي |بتتذكر )(.+)", lower)
    if lower in {"where do i live", "وين ساكن", "وين أنا ساكن", "وين انا ساكن"}:
        return {"action": "get", "key": "city"}
    if lower in {"what am i working on", "what project am i working on", "شو مشروعي", "على شو عم اشتغل"}:
        return {"action": "get", "key": "current_project"}
    if lower in {"how old am i", "كم عمري", "قديش عمري"}:
        return {"action": "get", "key": "age"}
    if lookup and (key := _key(lookup[1])):
        return {"action": "get", "key": key}
    forget = re.fullmatch(r"(?:forget (?:my |the fact that )?|remove my |انسى |انسَ )(.+)", lower)
    if forget:
        key = _key(forget[1])
        if key:
            return {"action": "forget", "key": key}
        if lower.startswith(("forget my ", "forget the fact that ", "انسى ")):
            return {"action": "forget", "key": forget[1]}
    explicit = re.match(r"(?:(?:(?:can|could|would) you|i want you to) )?(?:rem[eu]mber|rember|save the fact|"
                        r"don'?t forget|تذكّ?ر|احفظ)(?: (?:that|ان|أن|إنه|انه|إني|اني))?[,:، ]+", phrase, re.I)
    if explicit:
        phrase = phrase[explicit.end():].strip()
        if (subject := re.fullmatch(r"my (.+)", phrase, re.I)) and (key := _key(subject[1])):
            return {"action": "get", "key": key}
    if not phrase or (question and not explicit) or re.match(r"^(?:to |me to |when |what |how |if |why |whether )", phrase, re.I):
        return None
    if re.search(r"\b(?:and (?:can you|please|show|tell|open|send|remind|what|how|my |i )|but |because |if )", phrase, re.I):
        return None
    field = re.fullmatch(r"(?:my (.+?) is(?: now)? |(?:change|set|update) my (.+?) to )(.+)", phrase, re.I)
    if field and (key := _key(field[1] or field[2])):
        return _fact(key, field[3])
    for key, (_, _, ar) in _FIELDS.items():
        if phrase.startswith(ar + " "):
            return _fact(key, re.sub(r"^(?:هو|هي|صار) ", "", phrase[len(ar)+1:]))
    for pattern, key in (
        (r"(?:i live in |i moved to |(?:أنا |انا )?(?:ساكن|عايش) (?:في |بـ?\s*))(.+)", "city"),
        (r"(?:i study at|(?:أنا |انا )?بدرس في) (.+)", "school"),
        (r"i go to (.+ (?:school|academy|college|university))", "school"),
        (r"(?:i learn best (?:with|by)|i prefer to learn (?:with|by)) (.+)", "learning_style"),
        (r"(?:i(?:'m| am) (?:currently )?working on|عم اشتغل على) (.+)", "current_project"),
        (r"i(?:'m| am) (\d{1,3}) years old", "age"),
    ):
        if match := re.fullmatch(pattern, phrase, re.I):
            return _fact(key, match[1])
    preference = re.fullmatch(r"(?:i (?:prefer|like|love)|(?:انا |أنا )?بحب) (.+)", phrase, re.I)
    if preference or explicit:
        category = "preferences" if preference else "notes"
        key = "fact_" + hashlib.sha256(phrase.casefold().encode()).hexdigest()[:12]
        return {"action": "save", "category": category, "key": key, "value": phrase}
    return None


def save_fact(category, key, value):
    """Validate and canonicalize model-supplied facts as well as direct commands."""
    if not all(isinstance(part, str) and part.strip() for part in (category, key, value)):
        return "I need both a subject and a value to remember."
    if sensitive(key + " " + value):
        return "I won't add passwords, access keys or payment details to your profile."
    if len(value) > store.MAX_VALUE_LENGTH or len(key) > 80:
        return "That fact is too long. Please split it into shorter facts."
    if canonical := _key(key):
        key, category = canonical, _category(canonical)
    elif category not in {"identity", "preferences", "projects", "relationships", "wishes", "notes"}:
        category = "notes"
    store.remember(key, value.strip(), category)
    return "Saved"


def _line(key, value, ar=False):
    if key.startswith("fact_"):
        return value
    label = _FIELDS[key][2 if ar else 1] if key in _FIELDS else key.replace("_", " ")
    return f"{label.capitalize()}: {value}"


def handle(data, ar=False):
    action, key = data["action"], data.get("key", "")
    try:
        if action == "save":
            status = save_fact(data["category"], key, data["value"])
            if status != "Saved":
                return status
            return ("حفظت " if ar else "I'll remember this. ") + _line(key, data["value"], ar)
        rows = [row for row in store.all_entries_for_ui() if row["category"] != "monitors"]
        if action == "list":
            if not rows:
                return "لسه ما عندي معلومات عنك." if ar else "Your profile is empty."
            return "\n".join(_line(r["key"], r["value"], ar) for r in rows[:12]) + (
                f"\n{len(rows) - 12} more in the memory panel." if len(rows) > 12 else "")
        matches = [r for r in rows if (_key(r["key"]) or r["key"]) == key or
                   (action == "forget" and r["value"].casefold() == key.casefold())]
        if not matches:
            return "ما عندي هالمعلومة." if ar else "I don't have that in your profile yet."
        if action == "forget":
            if len(matches) != 1:
                return "Several facts match. Choose one in the memory panel."
            row = matches[0]
            result = store.forget(row["key"], row["category"])
            if not result.startswith("Forgotten:"):
                return "That fact has already changed."
            return "مسحتها من ملفك." if ar else "Removed that fact from your profile."
        return _line(key, matches[0]["value"], ar)
    except (OSError, ValueError):
        return "I couldn't access your saved profile. No changes were confirmed."


def local_context(text, budget=850):
    """Bounded, query-aware context for local models only."""
    terms = {w for w in re.findall(r"[^\W_]+", text.casefold()) if len(w) >= 3}
    terms -= {"what", "with", "this", "that", "you", "are", "and", "how", "can", "about", "the", "for"}
    rows = store.all_entries_for_ui()

    def rank(row):
        words = set(re.findall(r"[^\W_]+", (row["key"] + " " + row["value"]).casefold()))
        return (len(words & terms), row["key"] in {"name", "learning_style", "current_project"},
                row["category"] == "preferences")

    lines = []
    for row in sorted(rows, key=rank, reverse=True):
        if row["category"] == "monitors" or sensitive(row["value"]):
            continue
        line = _line(row["key"], row["value"])
        if len(line) < budget:
            lines.append(line)
            budget -= len(line) + 1
    return "\n".join(lines)
