"""Voice selection and speaking styles for Live and local JARVIS."""
import os
import re
from functools import lru_cache
from pathlib import Path

from memory.config_manager import AVAILABLE_VOICES, DEFAULT_VOICE, _patch_config, load_api_keys

PROFILES = {
    "druze": "colloquial Levantine Arabic with Druze speech features",
    "druze-suweida": "Druze Arabic from the Suwayda and Jabal al-Druze area in southern Syria",
    "druze-chouf": "Druze Lebanese Arabic from the Chouf",
    "druze-galilee": "Druze Arabic from the Galilee",
}
EXAMPLE = "يا هلا، كيف حالك؟ قول لي شو بدّك نعمل اليوم."
ARABIC = re.compile(r"[\u0621-\u064a]")
STYLES = {
    "natural": "",
    "jarvis": (
        "Use a composed British assistant manner. When speaking English, aim for measured British "
        "pronunciation and an even pace. Put the answer or action first. Use spare, precise wording, "
        "with the occasional dry observation. Use 'sir' sparingly if appropriate. Keep matching the "
        "user's requested language and adapt your tone to urgent or sensitive situations."
    ),
    "warm": "Speak warmly and naturally. Use clear, friendly wording suited to the question.",
    "concise": "Speak briskly in short, direct sentences. Give longer explanations when requested.",
}
LOCAL_VOICES = {
    "alan": "en_GB-alan-medium",
    "cori": "en_GB-cori-medium",
    "kareem": "ar_JO-kareem-medium",
}


def preferences():
    config = load_api_keys()
    return (
        config.get("speech_profile", ""),
        config.get("speech_manner", "natural"),
        config.get("voice_name") or DEFAULT_VOICE,
        config.get("local_voice", "system"),
    )


def current():
    value = load_api_keys().get("speech_profile")
    return value if value in PROFILES else ""


def instruction():
    profile, manner, _, _ = preferences()
    style = STYLES.get(manner, "")
    if not profile:
        return style
    if profile not in PROFILES:
        return style
    regional = (
        f"The user explicitly selected {PROFILES[profile]}. Speak and write in natural "
        "colloquial Arabic in that style, even when an earlier rule says to match the input "
        "language, unless the user requests another language for this turn. Where appropriate "
        "keep a clear uvular qāf (ق) rather than replacing it with a glottal stop. Follow the "
        "user's phrasing and avoid exaggerating regional features. This is a regional "
        "approximation and should never be presented as a verified native accent."
    )
    return "\n".join(filter(None, (style, regional)))


def configure(*, profile=None, manner=None, voice=None, local_voice=None):
    fields = {}
    if profile is not None and str(profile).strip():
        value = str(profile).strip().lower()
        if value != "off" and value not in PROFILES:
            return f"Choose {', '.join(PROFILES)}, or off."
        fields["speech_profile"] = "" if value == "off" else value
    if manner is not None and str(manner).strip():
        value = str(manner).strip().lower()
        if value not in STYLES:
            return f"Choose a speaking style: {', '.join(STYLES)}."
        fields["speech_manner"] = value
    if voice is not None and str(voice).strip():
        value = next((name for name in AVAILABLE_VOICES if name.lower() == str(voice).strip().lower()), None)
        if value is None:
            return f"Choose a Gemini Live voice: {', '.join(AVAILABLE_VOICES)}."
        fields["voice_name"] = value
    if local_voice is not None and str(local_voice).strip():
        value = str(local_voice).strip().lower()
        if value != "system" and value not in LOCAL_VOICES:
            return f"Choose an offline voice: system, {', '.join(LOCAL_VOICES)}."
        if value != "system" and not _model_path(value).is_file():
            return f"The offline voice {value} is not installed on this PC."
        fields["local_voice"] = value
    if fields:
        _patch_config(**fields)
    profile, manner, live, local = preferences()
    status = f"Live voice {live}. Speaking style {manner}. Offline voice {local}."
    if profile in PROFILES:
        status += f" Regional profile: {PROFILES[profile]}."
    if not fields:
        status += f" Live choices: {', '.join(AVAILABLE_VOICES)}. Offline choices: system, {', '.join(LOCAL_VOICES)}."
    return status


def change(profile):
    profile = str(profile or "").strip().lower()
    options = ", ".join(PROFILES)
    if not profile:
        return f"Speech style: {PROFILES.get(current(), 'automatic')}. Available profiles: {options}, off."
    if profile == "off":
        _patch_config(speech_profile="")
        return "Speech style set to automatic."
    if profile not in PROFILES:
        return f"Choose {options}, or off."
    _patch_config(speech_profile=profile)
    return f"Selected {PROFILES[profile]}. Your local Arabic voice is an approximation."


def _model_path(name):
    data_dir = Path(os.getenv("LOCALAPPDATA") or Path.home() / ".local" / "share")
    return data_dir / "MARK LV" / "voices" / (LOCAL_VOICES[name] + ".onnx")


@lru_cache(maxsize=2)
def _piper_voice(name):
    try:
        from piper_tts import PiperVoice
    except ImportError:
        from piper import PiperVoice

    model = _model_path(name)
    if not model.is_file():
        raise FileNotFoundError(f"The local Piper voice {name} is not installed.")
    return PiperVoice.load(str(model))


def speak_piper(text, stop=None, *, device=None, reference=None):
    is_arabic = bool(ARABIC.search(text))
    name = "kareem" if is_arabic else preferences()[3]
    if name not in LOCAL_VOICES or (name == "kareem" and not is_arabic):
        return False
    import sounddevice as sd
    from itertools import chain

    voice = _piper_voice(name)
    chunks = iter(voice.synthesize(text))
    first = next(chunks, None)
    if first is None:
        return True
    if stop is not None and stop.is_set():
        return True
    with sd.RawOutputStream(samplerate=first.sample_rate, channels=1, dtype="int16",
                            device=device, latency="low") as playback:
        for chunk in chain((first,), chunks):
            pcm = chunk.audio_int16_array
            size = max(1, chunk.sample_rate // 25)
            for start in range(0, len(pcm), size):
                if stop is not None and stop.is_set():
                    playback.abort()
                    return True
                block = pcm[start:start + size]
                if reference:
                    reference(block, chunk.sample_rate)
                playback.write(block.tobytes())
    return True
