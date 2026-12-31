from core.speech_profiles import configure, LOCAL_VOICES, PROFILES, STYLES
from memory.config_manager import AVAILABLE_VOICES


def speech_style(parameters):
    return configure(profile=parameters.get("profile"), manner=parameters.get("manner"),
                     voice=parameters.get("voice"), local_voice=parameters.get("local_voice"))


TOOL = {
    "name": "speech_style",
    "description": "Change JARVIS's speaking manner, voice, or regional Arabic profile. Use manner=jarvis for a composed British assistant style, natural to restore the default, or voice for the requested Gemini Live voice. For the preview voice or JARVIS voice use local_voice=jarvis. This also enables Studio for English in Live mode. If the user explicitly asks which voices are available, call without arguments.",
    "parameters": {"type": "OBJECT", "properties": {
        "profile": {"type": "STRING", "enum": [*PROFILES, "off"]},
        "manner": {"type": "STRING", "enum": list(STYLES)},
        "voice": {"type": "STRING", "enum": AVAILABLE_VOICES},
        "local_voice": {"type": "STRING", "enum": ["system", *LOCAL_VOICES]},
    }},
    "handler": speech_style,
}
