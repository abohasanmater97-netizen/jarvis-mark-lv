"""Laptop speech preferences and small, explicit recognition hints."""
import re
import time
from collections import deque

from memory.config_manager import _patch_config, load_api_keys

LANGUAGES = {"auto": "auto", "english": "en", "arabic": "ar", "en": "en", "ar": "ar",
             "عربي": "ar", "العربية": "ar", "انجليزي": "en", "تلقائي": "auto"}
MODES = {"fast": "base", "accurate": "small"}
VOCABULARY = "Jarvis, Forma schedule, Holo Screen, فورما، GitHub, ChatGPT, Gemini, WhatsApp, Situation Briefing, 3D, PCB, ESP32, جارفيس، جوجل درايف، المدرسة"


class TurnAudio:
    """Short-lived laptop PCM for a single second pass, never written to disk."""

    def __init__(self):
        # Each input block contains 1024 mono 16 kHz samples.
        self.blocks = deque(maxlen=156)

    def append(self, pcm):
        now = time.monotonic()
        if self.blocks and now - self.blocks[-1][0] > 1:
            self.blocks.clear()
        self.blocks.append((now, pcm))

    def take(self):
        blocks, self.blocks = self.blocks, deque(maxlen=self.blocks.maxlen)
        now = time.monotonic()
        if not blocks or now - blocks[-1][0] > 5:
            return b""
        return b"".join(data for stamp, data in blocks if now - stamp < 15)


def options(config):
    mode = config.get("listening_mode")
    model = MODES.get(mode) or config.get("whisper_model") or "base"
    language = config.get("speech_language") or "auto"
    words = config.get("speech_words") or []
    hints = ", ".join([*words[-16:], VOCABULARY])[:350]
    return model, language, hints


def configure(value):
    value = value.strip()
    choice = value.casefold()
    config = load_api_keys()
    words = config.get("speech_words") or []
    if choice in LANGUAGES:
        _patch_config(speech_language=LANGUAGES[choice])
        return {"ar": "سأستمع بالعربي.", "en": "Listening in English.",
                "auto": "Automatic language detection is on."}[LANGUAGES[choice]]
    if choice in MODES:
        _patch_config(listening_mode=choice)
        return ("Accurate listening enabled. Longer processing time is possible." if choice == "accurate"
                else "Fast listening enabled.")
    action, _, term = value.partition(" ")
    if action.casefold() in ("add", "remove"):
        term = " ".join(term.split())
        if not re.fullmatch(r"[\w][\w .+#'’-]{0,38}", term) or len(term.split()) > 4:
            return "Give one short name or technical term."
        keep = [word for word in words if word.casefold() != term.casefold()]
        if action.casefold() == "remove":
            if len(keep) == len(words):
                return "That term isn't in the speech dictionary."
            _patch_config(speech_words=keep)
            return "Removed the pronunciation hint."
        if len(keep) >= 16:
            return "The speech dictionary has 16 terms. Remove one first with /hearing remove <term>."
        _patch_config(speech_words=keep + [term])
        return f"Added {term} to the local speech dictionary."
    if choice in ("", "status"):
        model, language, _ = options(config)
        return f"Laptop listening: Whisper {model}, language {language}, {len(words)} custom terms."
    return "Try /hearing auto, english, arabic, fast, accurate, add <term> or remove <term>."


def command(request):
    match = re.fullmatch(r"(?:listen in|switch listening to|اسمعني|اسمع) (.+)", request, re.I)
    if match and match[1].casefold() in LANGUAGES:
        return "/hearing " + match[1].casefold()
    match = re.fullmatch(r"(?:use|turn on) (fast|accurate|automatic) listening", request, re.I)
    if match:
        return "/hearing " + match[1].casefold().replace("automatic", "auto")
    match = re.fullmatch(r"(?:add (.+) to (?:my |the )?speech dictionary|remove (.+) from (?:my |the )?speech dictionary)", request, re.I)
    if match:
        return "/hearing " + ("add " + match[1] if match[1] else "remove " + match[2])
    return None


def clean_transcript(text):
    """Normalise only the invocation. Never rewrite names, prompt text or message bodies."""
    text = text.strip().lstrip("/").strip()
    text = re.sub(r"^(?:hey|okay|ok|hi)[ ,]+jarvis\b", "Jarvis", text, flags=re.I)
    text = re.sub(r"^(?:jarvis|(?:يا )?جارفيس)[.,!،: ]+(?=\S)", "", text, flags=re.I)
    text = re.sub(r"^[إأ]فتح\b", "افتح", text)
    text = re.sub(r"^(افتح (?:جوجل درايف|جيميل)) بحسب (المدرسة|الشخصي)(?=[.؟!،]*$)",
                  r"\1 بحساب \2", text)
    return text.lstrip("/").strip()
