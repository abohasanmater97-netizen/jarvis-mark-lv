"""Read the visible WhatsApp Desktop Calls list using local Windows OCR."""
from __future__ import annotations

import asyncio
import os
import re
import subprocess
import sys
from pathlib import Path
from threading import Event, Lock

from core.windows_ocr import TextLine, WindowsOCR


PACKAGE = "5319275a.whatsappdesktop_"
APP_ID = "5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App"
MISSED = re.compile(r"missed(?:\s*\((\d+)\))?", re.IGNORECASE)
TIME = re.compile(
    r"(?:\d{1,2}:\d{2}(?:\s*[ap]\.?m\.?)?|\d{3,4}\s*[ap]\.?m\.?|today|yesterday|monday|tuesday|wednesday|"
    r"thursday|friday|saturday|sunday|\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4})",
    re.IGNORECASE,
)
OPEN_CALLS = "Open the Calls tab in WhatsApp Desktop and leave its Recent list in view."
_capture_lock = Lock()


def open_desktop():
    if sys.platform != "win32":
        return False
    try:
        explorer = Path(os.environ.get("WINDIR", "C:/Windows")) / "explorer.exe"
        subprocess.Popen([str(explorer), f"shell:AppsFolder\\{APP_ID}"])
        return True
    except OSError:
        return False


def app_windows(title=None):
    import psutil
    import win32gui
    import win32process

    candidates = []

    def collect(handle, _):
        if ((title is None or win32gui.GetWindowText(handle) == title) and win32gui.IsWindowVisible(handle)
                and not win32gui.IsIconic(handle)):
            try:
                pid = win32process.GetWindowThreadProcessId(handle)[1]
                exe = Path(psutil.Process(pid).exe())
            except (OSError, psutil.Error):
                return True
            if exe.parent.name.casefold().startswith(PACKAGE) and exe.name.casefold() == "whatsapp.root.exe":
                candidates.append((handle, pid))
        return True

    win32gui.EnumWindows(collect, None)
    return candidates


def _window():
    candidates = app_windows("WhatsApp")
    return candidates[0][0] if len(candidates) == 1 else None


def _capture(handle):
    from windows_capture import WindowsCapture

    ready = Event()
    pixels = None
    capture = WindowsCapture(window_hwnd=handle, cursor_capture=False)

    @capture.event
    def on_frame_arrived(frame, control):
        nonlocal pixels
        pixels = frame.frame_buffer[:1100, :1200].copy()
        control.stop()
        ready.set()

    @capture.event
    def on_closed():
        ready.set()

    control = capture.start_free_threaded()
    if not ready.wait(2):
        control.stop()
    control.wait()
    return pixels


async def _recognize(pixels):
    return await WindowsOCR(english=True).read(pixels)


def window_frame(handle, *, magnify=False):
    with _capture_lock:
        pixels = _capture(handle)
        if pixels is None:
            return None
        if not magnify:
            return asyncio.run(_recognize(pixels)), pixels
        import cv2

        upscaled = cv2.resize(pixels, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        lines = asyncio.run(_recognize(upscaled))
        return [TextLine(item.text, item.x / 2, item.y / 2, item.height / 2, item.width / 2)
                for item in lines], pixels


def window_text(handle, *, magnify=False):
    frame = window_frame(handle, magnify=magnify)
    return (frame[0], frame[1].shape[:2]) if frame else None


def _missed_rows(lines):
    heading = next((line for line in lines if line.text.casefold() == "calls"
                    and 0 < line.x < 180 and line.y < 140), None)
    if heading is None:
        return None
    scale = max(0.7, heading.height / 15)
    recent = next((line for line in lines if line.text.casefold() == "recent"
                   and abs(line.x - heading.x) <= 15 * scale and line.y > heading.y), None)
    if recent is None:
        return None
    rows = []
    for label in sorted(lines, key=lambda line: line.y):
        missed = MISSED.fullmatch(label.text.strip())
        if (not missed or label.y <= recent.y
                or not 50 * scale < label.x - heading.x < 130 * scale):
            continue
        names = [line for line in lines if 6 * scale < label.y - line.y < 36 * scale
                 and abs(label.x - line.x) <= 35 * scale and not TIME.fullmatch(line.text)]
        name = min(names, key=lambda line: abs(label.y - 19 * scale - line.y), default=None)
        if name is None:
            continue
        times = [line for line in lines if line.x > label.x + 100 * scale
                 and abs(line.y - name.y) < 8 * scale and TIME.fullmatch(line.text)]
        when = min(times, key=lambda line: line.x, default=None)
        timestamp = re.sub(r"^(\d{1,2})(\d{2})(?=\s*[ap]\.?m)", r"\1:\2", when.text, flags=re.I) if when else ""
        rows.append((name.text[:120], timestamp, missed[1] or "1"))
    return rows[:6]


def missed_calls():
    if sys.platform != "win32":
        return "The WhatsApp missed-call reader works with WhatsApp Desktop on Windows."
    try:
        handle = _window()
        if handle is None:
            return f"I couldn't find the active WhatsApp Desktop window. {OPEN_CALLS}"
        snapshot = window_text(handle)
        if snapshot is None:
            return f"I couldn't read the WhatsApp window. {OPEN_CALLS}"
        rows = _missed_rows(snapshot[0])
    except ImportError:
        return "The Windows OCR packages for WhatsApp call history are missing. Install requirements-personal.txt."
    except (OSError, RuntimeError, ValueError):
        return f"Windows couldn't read the WhatsApp call list. {OPEN_CALLS}"
    if rows is None:
        return OPEN_CALLS
    if not rows:
        return "I found no missed calls in the visible WhatsApp Recent list."
    return "Missed calls in WhatsApp's visible Recent list:\n" + "\n".join(
        f"• {name}" + (f" · {when}" if when else "") + (f" · {count} missed" if count != "1" else "")
        for name, when, count in rows
    )
