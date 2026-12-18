"""Access the interactive desktop and individual display coordinates."""

import sys
from contextlib import contextmanager
from dataclasses import dataclass


_capture_indicator = None


def bind_capture_indicator(indicator):
    global _capture_indicator
    _capture_indicator = indicator


@dataclass(frozen=True)
class Display:
    device: str
    bounds: tuple[int, int, int, int]
    primary: bool

    @property
    def region(self):
        left, top, right, bottom = self.bounds
        return {"left": left, "top": top, "width": right - left, "height": bottom - top}


def desktop_displays(capture=None):
    if sys.platform == "win32":
        import win32api

        monitors = [win32api.GetMonitorInfo(handle) for handle, _, _ in win32api.EnumDisplayMonitors()]
        monitors.sort(key=lambda item: (not item["Flags"] & 1, item["Device"]))
        # Mirrored output has one desktop area, even when several panels show it.
        displays = {}
        for item in monitors:
            bounds = tuple(item["Monitor"])
            displays.setdefault(bounds, Display(item["Device"], bounds, bool(item["Flags"] & 1)))
        return list(displays.values())

    return [
        Display(str(i), (m["left"], m["top"], m["left"] + m["width"], m["top"] + m["height"]),
                m.get("is_primary", i == 1))
        for i, m in enumerate(capture.monitors[1:], 1)
    ]


@contextmanager
def signal_screen_capture(displays=None, *, primary=False):
    """Keep the desktop HUD's red indicator on during a one-time Windows grab."""
    if sys.platform != "win32":
        yield
        return
    if not desktop_unlocked():
        raise ValueError("Unlock Windows before capturing the screen.")
    indicator = _capture_indicator
    if indicator is None:
        yield
        return
    targets = desktop_displays() if displays is None else displays
    targets = tuple(display for display in targets if not primary or display.primary)
    if not targets:
        raise ValueError("No active display is available for screen capture.")
    source = object()
    capturing = False
    try:
        ready = indicator(source, targets)
        if not ready.wait(1) or not desktop_unlocked():
            raise ValueError("Screen capture paused because its red indicator or the desktop is unavailable.")
        capturing = True
        yield
    finally:
        indicator(source, (), hold_ms=650 if capturing else 0)


def display_name(index, display):
    return f"Display {index}" + (" (primary)" if display.primary else "")


def desktop_point(number, x, y):
    displays = desktop_displays()
    if not 1 <= number <= len(displays):
        raise ValueError(f"Display {number} is unavailable.")
    left, top, right, bottom = displays[number - 1].bounds
    if not 0 <= x < right - left or not 0 <= y < bottom - top:
        raise ValueError("The point is outside the selected display.")
    return left + x, top + y


def intersection(a, b):
    left, top = max(a[0], b[0]), max(a[1], b[1])
    right, bottom = min(a[2], b[2]), min(a[3], b[3])
    if left < right and top < bottom:
        return left, top, right, bottom
    return None


def desktop_unlocked():
    if sys.platform != "win32":
        return True
    import pywintypes
    import win32con
    import win32service

    try:
        desktop = win32service.OpenInputDesktop(0, False, win32con.DESKTOP_READOBJECTS)
        try:
            return win32service.GetUserObjectInformation(desktop, 2).casefold() == "default"
        finally:
            desktop.CloseDesktop()
    except pywintypes.error:
        return False


def foreground_window():
    if sys.platform != "win32":
        return 0, "", 0, None
    import pywintypes
    import win32gui
    import win32process

    try:
        handle = win32gui.GetForegroundWindow()
        if handle:
            return (handle, win32gui.GetWindowText(handle),
                    win32process.GetWindowThreadProcessId(handle)[1], win32gui.GetWindowRect(handle))
    except pywintypes.error:
        pass
    return 0, "", 0, None


def window_stack(own_pid):
    """Return visible Windows rectangles in front-to-back order for screen watch."""
    import ctypes
    from ctypes import wintypes

    import pywintypes
    import win32gui
    import win32process

    stack = []
    window_attribute = ctypes.windll.dwmapi.DwmGetWindowAttribute
    window_attribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]

    def visit(handle, _):
        if not win32gui.IsWindowVisible(handle) or win32gui.IsIconic(handle):
            return
        try:
            cloaked = wintypes.DWORD()
            if window_attribute(handle, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked)) == 0 and cloaked.value:
                return
            pid = win32process.GetWindowThreadProcessId(handle)[1]
            bounds = win32gui.GetWindowRect(handle)
            stack.append((bounds, pid == own_pid))
        except pywintypes.error:
            pass

    win32gui.EnumWindows(visit, None)
    return stack
