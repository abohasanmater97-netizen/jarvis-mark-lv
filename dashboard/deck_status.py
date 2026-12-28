"""Small, read-only laptop status samples for paired decks."""

import os
import sys
import threading
import time
from pathlib import Path

import psutil

from core.desktop_screen import desktop_unlocked

# Return a deck page only. Never send titles, executable paths or process IDs.
_PAGES = {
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


def page_for(executable):
    name = executable.casefold().removesuffix(".exe")
    return next((key for key, names in _PAGES.items() if name in names), None)


def foreground_page():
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
                return "Home"
            return page_for(psutil.Process(pid).name())
    except (OSError, pywintypes.error, psutil.Error):
        pass
    return None


class DeckStatus:
    def __init__(self):
        self._lock = threading.Lock()
        self._sample = None
        self._traffic = None
        self._at = 0

    def sample(self, follow=False):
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
            return {**self._sample, "page": foreground_page() if follow else None}
