"""ULTRON system_ctrl.media_control concept, using explicit Windows media session actions."""
import sys

from core.winrt_actions import run_winrt

METHODS = {
    "play": "try_play_async", "pause": "try_pause_async",
    "next": "try_skip_next_async", "previous": "try_skip_previous_async",
    "stop": "try_stop_async",
}
PHRASES = {
    "status": ("what's playing", "what is playing", "what song is playing", "now playing", "شو عم يشتغل", "شو اسم الأغنية"),
    "pause": ("pause music", "pause the music", "pause playback", "وقف الموسيقى", "وقف الأغنية"),
    "play": ("resume music", "resume the music", "resume playback", "كمل الموسيقى", "كمل الأغنية"),
    "next": ("next song", "next track", "skip song", "skip this song", "الأغنية التالية", "الاغنية اللي بعدها"),
    "previous": ("previous song", "previous track", "last track", "الأغنية السابقة", "الاغنية اللي قبلها"),
    "stop": ("stop music", "stop the music", "stop playback", "أوقف تشغيل الموسيقى"),
}
COMMANDS = {phrase: "/media " + action for action, phrases in PHRASES.items() for phrase in phrases}


async def _session_action(session, action):
    if session is None:
        return "Windows has no active media player."
    info = session.get_playback_info()
    status = info.playback_status.name.lower() if info else "unknown"
    if action == "status":
        media = await session.try_get_media_properties_async()
        label = " — ".join(part for part in (media.title, media.artist) if part) if media else ""
        return f"{status.title()}: {label or 'No title available'}"
    if (action, status) in {("pause", "paused"), ("play", "playing"), ("stop", "stopped")}:
        return f"Already {status}."
    if await getattr(session, METHODS[action])():
        return f"Windows accepted the {action} command."
    return f"The active player did not accept {action}."


async def _run(action):
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager

    manager = await GlobalSystemMediaTransportControlsSessionManager.request_async()
    return await _session_action(manager.get_current_session(), action)


def media_control(parameters, player=None):
    action = str(parameters.get("action", "status")).casefold()
    if action not in PHRASES:
        return "Try /media status, play, pause, next, previous or stop."
    if sys.platform != "win32":
        return "Media session controls require Windows."
    try:
        return run_winrt(_run, action)
    except ImportError:
        return "Install the Windows media dependency in requirements-personal.txt."
    except (OSError, RuntimeError):
        return "Windows could not reach the current media player."


TOOL = {
    "name": "media_control",
    "description": "Check what's playing or control the current Windows music or media player. For briefing previews use visual_briefing.",
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "enum": list(PHRASES)},
    }, "required": ["action"]},
    "handler": media_control,
}
