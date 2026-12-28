"""Small, read-only laptop status samples for paired decks."""

import os
import sys
import threading
import time
from pathlib import Path

import psutil

from core.desktop_screen import desktop_unlocked

# Match executable names only. Never send titles, paths or process IDs.
_PAGES = {
    "Home": {"jarvis"},
    "Laptop": {"explorer", "taskmgr", "systemsettings", "calculator", "calculatorapp", "control"},
    "Media": {
        "vlc",
        "spotify",
        "music.ui",
        "video.ui",
        "wmplayer",
        "mediaplayer",
        "mpv",
        "itunes",
        "applemusic",
        "obs64",
        "audacity",
        "premiere pro",
        "adobe premiere pro",
        "resolve",
    },
    "Work": {
        "code",
        "code - insiders",
        "cursor",
        "devenv",
        "pycharm64",
        "idea64",
        "notepad",
        "notepad++",
        "winword",
        "excel",
        "powerpnt",
        "onenote",
        "outlook",
        "olk",
        "chatgpt",
        "windowsterminal",
        "cmd",
        "powershell",
        "pwsh",
        "acrobat",
        "acrord32",
    },
    "Devices": {"phoneexperiencehost", "yourphone", "scrcpy", "remoteplay", "psremoteplay"},
}


def app_key(executable):
    if not isinstance(executable, str) or len(executable) > 255:
        return ""
    if not executable.isprintable() or any(c in executable for c in "/\\:"):
        return ""
    return executable.strip().casefold().removesuffix(".exe").strip()


def page_for(executable):
    name = app_key(executable)
    return next((key for key, names in _PAGES.items() if name in names), None)


def foreground_app():
    if sys.platform != "win32" or not desktop_unlocked():
        return None
    import pywintypes
    import win32gui
    import win32process

    try:
        handle = win32gui.GetForegroundWindow()
        if handle:
            _, pid = win32process.GetWindowThreadProcessId(handle)
            if pid == os.getpid():
                return "jarvis"
            name = psutil.Process(pid).name()
            return name if app_key(name) else None
    except (OSError, pywintypes.error, psutil.Error):
        pass
    return None


def foreground_page(overrides=None):
    app = foreground_app()
    name = app_key(app)
    if overrides and name in overrides:
        return overrides[name]
    return page_for(app)


class DeckStatus:
    def __init__(self):
        self._lock = threading.Lock()
        self._sample = None
        self._traffic = None
        self._at = 0

    def sample(self, follow=False, overrides=None):
        with self._lock:
            now = time.monotonic()
            if self._sample is None or now - self._at >= 1:
                ram = psutil.virtual_memory()
                data = {
                    # This runs off the event loop. A timed sample also works when
                    # consecutive requests land on different pool threads.
                    "cpu": round(psutil.cpu_percent(interval=0.1)),
                    "ram": round(ram.percent),
                    "memory_gb": round(ram.total / 2**30, 1),
                    "uptime": max(0, int(time.time() - psutil.boot_time())),
                }
                try:
                    disk = psutil.disk_usage(Path(sys.executable).anchor)
                    data.update(disk=round(disk.percent), free_gb=round(disk.free / 2**30, 1))
                except (OSError, psutil.Error):
                    pass
                try:
                    battery = psutil.sensors_battery()
                    if battery is not None:
                        data.update(battery=round(battery.percent), plugged=battery.power_plugged)
                except (OSError, psutil.Error, NotImplementedError):
                    pass
                try:
                    traffic = psutil.net_io_counters()
                except (OSError, psutil.Error):
                    traffic = None
                if traffic and self._traffic and now - self._at < 15:
                    for key, field in (("down", "bytes_recv"), ("up", "bytes_sent")):
                        delta = getattr(traffic, field) - getattr(self._traffic, field)
                        data[key] = max(0, round(delta / (now - self._at)))
                self._sample, self._traffic, self._at = data, traffic, now
            return {**self._sample, "page": foreground_page(overrides) if follow else None}
