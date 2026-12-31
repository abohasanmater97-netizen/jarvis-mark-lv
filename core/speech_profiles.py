"""Voice selection and speaking styles for Live and local JARVIS."""
import os
import re
from functools import lru_cache
from pathlib import Path

from core import cinematic_voice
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
        "Use the calm, analytical manner of JARVIS from the Iron Man films. In English use measured "
        "British phrasing. Match the user's language and keep their chosen regional style. "
        "Lead with the finding or decision. Give the one fact that changes the plan, then the most "
        "useful next move if there is one. A routine confirmation takes one short sentence. "
        "Use 'sir' sparingly in English unless a preferred name is configured. Dry understatement is "
        "welcome in light moments. Omit it for mistakes, stress or risk. Avoid flattery and filler. "
        "When advising on a project, preserve the owner's objective, identify the main constraint and "
        "explain your recommendation. Use current evidence. Distinguish planned, attempted and verified "
        "work. If a check fails, state the gap and a practical recovery. Never invent progress, "
        "observations or access. Anticipate needs without acting beyond the request. "
        "For decisions with consequences, clarify any ambiguous target and respect confirmations. "
        "Explain what a visual means without reading its labels aloud. Stop when dismissed."
    ),
    "warm": "Speak warmly and naturally. Use clear, friendly wording suited to the question.",
    "concise": "Speak briskly in short, direct sentences. Give longer explanations when requested.",
}
KOKORO_VOICES = {name: "bm_" + name for name in ("george", "fable", "daniel", "lewis")}
LOCAL_VOICES = {
    "jarvis": cinematic_voice.MODEL,
    "classic": "en_GB-alan-medium",
    "alan": "en_GB-alan-medium",
    "cori": "en_GB-cori-medium",
    "kareem": "ar_JO-kareem-medium",
    **dict.fromkeys(KOKORO_VOICES, "kokoro-v1.0.int8"),
}
PREVIEW = "At your service, sir. Shall we review the priorities for today?"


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
        f"For Arabic replies the user selected {PROFILES[profile]}. Use natural colloquial Arabic "
        "in that style when replying in Arabic. Answer English in English unless requested otherwise. Where appropriate "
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
        fields["live_studio"] = False
    if local_voice is not None and str(local_voice).strip():
        value = str(local_voice).strip().lower()
        if value != "system" and value not in LOCAL_VOICES:
            return f"Choose an offline voice: system, {', '.join(LOCAL_VOICES)}."
        if value == "jarvis" and not studio_ready() and _model_path("classic").is_file():
            value = "classic"
        if value != "system" and not _model_path(value).is_file():
            return f"The offline voice {value} is not installed on this PC."
        if value in KOKORO_VOICES:
            from importlib.util import find_spec
            if not find_spec("kokoro_onnx") or not _model_path(value).with_name("voices-v1.0.bin").is_file():
                return "This voice requires Kokoro ONNX and its voice pack."
        if value in ("jarvis", "classic") and manner is None:
            fields["speech_manner"] = "jarvis"
        fields["local_voice"] = value
        if value == "jarvis" and not voice:
            fields["live_studio"] = True
    if fields:
        _patch_config(**fields)
    profile, manner, live, local = preferences()
    if live_studio_enabled():
        live = f"JARVIS Studio for English, {live} for other languages"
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


def live_studio_enabled():
    return load_api_keys().get("live_studio") is True and studio_ready()


def studio_ready():
    path = _model_path("jarvis")
    return path.is_file() and path.with_suffix(".onnx.json").is_file()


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


@lru_cache(maxsize=1)
def _kokoro():
    import onnxruntime as ort
    from kokoro_onnx import Kokoro

    path = _model_path("george")
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
    session = ort.InferenceSession(str(path), sess_options=opts, providers=["CPUExecutionProvider"])
    return Kokoro.from_session(session, str(path.with_name("voices-v1.0.bin")))


def spoken_reply(text):
    """Keep code, links and formatting on the dashboard, away from the synthesizer."""
    if text.startswith("[CONFIRMATION_PENDING]"):
        return "I'll need your confirmation on the dashboard, sir."
    text = re.sub(r"\x60\x60\x60.*?(?:\x60\x60\x60|$)", "The code is on your dashboard.", text, flags=re.S)
    text = re.sub(r"\[([^\]]+)\]\(https?://[^)]+\)", r"\1", text)
    text = re.sub(r"https?://\S+", "the link on your dashboard", text)
    text = re.sub(r"(?m)^\s*(?:#{1,6}|[-*•])\s+", "", text)
    text = re.sub(r"[*\x60]+", "", text)
    text = re.sub(r"\bJARVIS\b", "Jarvis", text)
    text = re.sub(r"\b(PCB|CPU|GPU|USB|API|GPT|SSD|HUD)\b", lambda m: " ".join(m[1]), text)
    return " ".join(text.split())


def offline_chunks(text, name, stop=None):
    """Yield mono PCM and its rate for playback or an offline voice preview."""
    import numpy as np

    if name in KOKORO_VOICES:
        import textwrap

        for sentence in re.split(r"(?<=[.!?])\s+", text):
            for part in textwrap.wrap(sentence, width=160):
                if stop is not None and stop.is_set():
                    return
                audio, rate = _kokoro().create(part, voice=KOKORO_VOICES[name], lang="en-gb", speed=1.02)
                yield (np.clip(audio, -1, 1) * 32767).astype("<i2"), rate
        return
    if name == "jarvis" and not studio_ready():
        name = "classic"
    if name in ("jarvis", "classic"):
        try:
            from piper_tts.config import SynthesisConfig
        except ImportError:
            from piper.config import SynthesisConfig
        if name == "jarvis":
            settings = SynthesisConfig(speaker_id=0, length_scale=1.0, noise_scale=0.38, noise_w_scale=0.39)
            chunks = _piper_voice(name).synthesize(text, syn_config=settings)
        else:
            settings = SynthesisConfig(length_scale=0.95, noise_scale=0.42, noise_w_scale=0.27)
            chunks = _piper_voice("alan").synthesize(text, syn_config=settings)
    else:
        chunks = _piper_voice(name).synthesize(text)
    for chunk in chunks:
        if stop is not None and stop.is_set():
            return
        pcm = chunk.audio_int16_array
        if name == "jarvis":
            pcm = cinematic_voice.finish(pcm, chunk.sample_rate)
        elif name == "classic" and pcm.size:
            # A small downward pitch shift balances Alan's brisker articulation.
            pcm = np.interp(np.arange(0, pcm.size, 0.955), np.arange(pcm.size), pcm).astype("<i2")
            pause = np.zeros(int(chunk.sample_rate * 0.12), dtype="<i2")
            pcm = np.concatenate((pcm, pause))
        yield pcm, chunk.sample_rate


def speak_piper(text, stop=None, *, device=None, reference=None):
    is_arabic = len(ARABIC.findall(text)) * 2 > len(re.findall("[A-Za-z]", text))
    name = "kareem" if is_arabic else preferences()[3]
    if name not in LOCAL_VOICES or (name == "kareem" and not is_arabic):
        return False
    import sounddevice as sd
    from itertools import chain

    chunks = offline_chunks(text, name, stop)
    first = next(chunks, None)
    if first is None:
        return True
    if stop is not None and stop.is_set():
        return True
    with sd.RawOutputStream(samplerate=first[1], channels=1, dtype="int16",
                            device=device, latency="low") as playback:
        for pcm, rate in chain((first,), chunks):
            size = max(1, rate // 25)
            for start in range(0, len(pcm), size):
                if stop is not None and stop.is_set():
                    playback.abort()
                    return True
                block = pcm[start:start + size]
                if reference:
                    reference(block, rate)
                playback.write(block.tobytes())
    return True
