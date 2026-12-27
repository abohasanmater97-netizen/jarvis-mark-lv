"""Foreground Windows input for the assistant. See docs/third-party for MIT notices."""

import ctypes
import math
import threading
import time
from contextlib import contextmanager

from core.desktop_screen import desktop_displays, desktop_unlocked, foreground_window
from core.windows_input import mouse_input, type_unicode

_LOCK = threading.Lock()
_MOVE_ABSOLUTE = 0x8000 | 0x4000 | 0x0001  # ABSOLUTE | VIRTUALDESK | MOVE
_BUTTONS = {"click": (2, 4), "left_click": (2, 4), "double_click": (2, 4), "right_click": (8, 16)}
ACTIONS = {
    *_BUTTONS,
    "move",
    "drag",
    "scroll",
    "type",
    "smart_type",
    "paste",
    "clear_field",
    "hotkey",
    "press",
    "screen_click",
    "screen_move",
    "screen_find",
}


def absolute(point, origin, size):
    """Port of FreeSkydive clients/windows/src/keys.rs absolute(). Aim inside the pixel."""
    pixel = math.floor(point) - origin
    if not (0 < size <= 65536 and 0 <= pixel < size):
        raise ValueError("Point outside the addressable Windows desktop.")
    return math.ceil((pixel + 0.5) * 65536 / size - 0.5)


@contextmanager
def input_session():
    """Keep coordinates in physical pixels on just this thread, including during OCR."""
    if not _LOCK.acquire(blocking=False):
        raise ValueError("Another desktop action is in progress.")
    try:
        dpi = getattr(ctypes.windll.user32, "SetThreadDpiAwarenessContext", None)
        if dpi:
            dpi.argtypes = [ctypes.c_void_p]
            dpi.restype = ctypes.c_void_p
        previous = dpi(-4) if dpi else None  # PER_MONITOR_AWARE_V2
        try:
            yield
        finally:
            if previous:
                dpi(previous)
    finally:
        _LOCK.release()


def _guard(api, gui, *, dragging=False):
    gui.failSafeCheck()
    if api.GetAsyncKeyState(0x1B) & 0x8000 or not desktop_unlocked():
        raise ValueError("Desktop input stopped by Escape or a locked desktop.")
    # Adapted from FreeSkydive modifier_guard. Avoid turning a click into e.g. Ctrl+click.
    if any(api.GetAsyncKeyState(vk) & 0x8000 for vk in (0x10, 0x11, 0x12, 0x5B, 0x5C)):
        raise ValueError("Release Shift, Ctrl, Alt and Windows before desktop input.")
    if any(api.GetAsyncKeyState(vk) & 0x8000 for vk in ((2, 4) if dragging else (1, 2, 4))):
        raise ValueError("Release the mouse buttons before desktop input.")


def _identity():
    handle, _, pid, _ = foreground_window()
    if not handle:
        raise ValueError("No focused window.")
    return handle, pid


def _keys(gui, keys):
    aliases = {"control": "ctrl", "windows": "win", "escape": "esc", "return": "enter"}
    keys = [aliases.get(k.strip().lower(), k.strip().lower()) for k in keys]
    if not keys or not all(gui.isValidKey(k) for k in keys):
        raise ValueError("Unknown or missing keyboard key.")
    gui.hotkey(*keys, _pause=False)
    return "+".join(keys)


def keyboard(params, api, gui, clipboard):
    focus = _identity()

    def ready():
        _guard(api, gui)
        if _identity() != focus:
            raise ValueError("Typing stopped because the focused window changed.")

    ready()
    action = params["action"]
    if action == "press":
        return "Pressed " + _keys(gui, [params.get("key", "")])
    if action == "hotkey":
        keys = params.get("keys", "")
        return "Pressed " + _keys(gui, keys.split("+") if isinstance(keys, str) else keys)
    if action == "clear_field":
        _keys(gui, ["ctrl", "a"])
        ready()
        _keys(gui, ["delete"])
        return "Field cleared."
    text = params.get("text")
    if not isinstance(text, str) or not text or "\0" in text:
        raise ValueError("Provide non-empty text.")
    paste = action == "paste" or any(c in text for c in "\r\n\t")
    if paste and clipboard is None:
        raise ValueError("Pasting formatted text requires clipboard support.")
    if action == "smart_type" and params.get("clear_first", True):
        _keys(gui, ["ctrl", "a"])  # Replace the selection without a separate destructive Delete.
        ready()
    if paste:
        clipboard.copy(text)
        ready()
        _keys(gui, ["ctrl", "v"])
        return f"Pasted {len(text)} characters."
    for start in range(0, len(text), 32):
        if start:
            time.sleep(0.008)
            ready()
        type_unicode(text[start : start + 32])
    return f"Typed {len(text)} characters."


class Pointer:
    def __init__(self, api, gui):
        self.api, self.gui = api, gui
        self.displays = [d.bounds for d in desktop_displays()]
        if not self.displays:
            raise ValueError("No active display.")
        self.left = min(d[0] for d in self.displays)
        self.top = min(d[1] for d in self.displays)
        self.width = max(d[2] for d in self.displays) - self.left
        self.height = max(d[3] for d in self.displays) - self.top
        self.last = api.GetCursorPos()

    def visible(self, x, y):
        return any(l <= x < r and t <= y < b for l, t, r, b in self.displays)

    def target(self, params, suffix=""):
        display = params.get("display")
        if suffix == "2":
            display = params.get("end_display", display)
        x, y = params.get("x" + suffix), params.get("y" + suffix)
        if params["action"] == "move" and ("dx" in params or "dy" in params):
            if display is not None or x is not None or y is not None or params.get("center"):
                raise ValueError("Use either relative movement or an absolute point.")
            x, y = self.last[0] + int(params.get("dx", 0)), self.last[1] + int(params.get("dy", 0))
        if params.get("center") and params["action"] == "move":
            display = 1 if display is None else display
        if display is not None:
            if not 1 <= int(display) <= len(self.displays):
                raise ValueError(f"Display {display} is unavailable.")
            l, t, r, b = self.displays[int(display) - 1]
            if params.get("center") and params["action"] == "move":
                return (l + r) // 2, (t + b) // 2
        if x is None or y is None:
            if x is y is None and params["action"] in _BUTTONS and display is None:
                return self.last
            raise ValueError("Both x and y are required for each point.")
        x, y = int(x), int(y)
        if display is not None:
            if not (0 <= x < r - l and 0 <= y < b - t):
                raise ValueError("Point outside the selected display.")
            x, y = x + l, y + t
        if not self.visible(x, y):
            raise ValueError("Point is not on an active display.")
        return x, y

    def check(self, dragging=False):
        _guard(self.api, self.gui, dragging=dragging)
        if self.api.GetCursorPos() != self.last:
            raise ValueError("Pointer moved unexpectedly. Stopping desktop input.")

    def glide(self, end, *, dragging=False):
        # Adapted from FreeSky Sources/Input.swift drag(). Keep 14 drag segments
        # and a short pickup/drop dwell, with faster distance-based ordinary moves.
        x, y = self.last
        dx, dy = end[0] - x, end[1] - y
        steps = 14 if dragging else min(9, max(1, math.ceil(math.hypot(dx, dy) / 160)))
        for i in range(1, steps + 1):
            p = i / steps
            if not dragging:
                p = p * p * (3 - 2 * p)
            point = round(x + dx * p), round(y + dy * p)
            if not self.visible(*point) or point == self.last:
                continue  # Skip gaps between offset monitors.
            self.check(dragging)
            mouse_input(
                _MOVE_ABSOLUTE,
                absolute(point[0], self.left, self.width),
                absolute(point[1], self.top, self.height),
            )
            self.last = point
            time.sleep(0.012 if dragging else 0.008)
        self.check(dragging)

    def run(self, params, *, window=None):
        action = params["action"]
        self.check()
        if action == "scroll":
            direction = params.get("direction", "down").lower()
            amount = int(params.get("amount", 3))
            if direction not in ("up", "down", "left", "right") or not 1 <= amount <= 100:
                raise ValueError("Specify up, down, left or right and 1–100 steps.")
            mouse_input(
                0x0800 if direction in ("up", "down") else 0x1000,
                data=amount * (120 if direction in ("up", "right") else -120),
            )
            return f"Scrolled {direction} ×{amount}"
        if action == "drag":
            start, end = self.target(params, "1"), self.target(params, "2")
            if start == end:
                raise ValueError("Specify two different drag points.")
            self.glide(start)
            mouse_input(2)
            try:
                time.sleep(0.045)
                self.glide(end, dragging=True)
                time.sleep(0.024)
                self.check(dragging=True)
            finally:
                mouse_input(4)
            return f"Dragged {start} to {end}"
        point = self.target(params)
        self.glide(point)
        if action == "move":
            return f"Mouse at {point}"
        down, up = _BUTTONS[action]
        if window is not None and window != foreground_window():
            raise ValueError("Active window changed before the click.")
        for i in range(2 if action == "double_click" else 1):
            if i:
                time.sleep(0.055)
            self.check()
            mouse_input(down)
            try:
                time.sleep(0.015)
            finally:
                mouse_input(up)
        return f"{action.replace('_', ' ').capitalize()} at {point}"
