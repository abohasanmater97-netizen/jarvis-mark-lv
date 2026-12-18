"""Discover and focus ordinary Windows application windows by title."""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppWindow:
    handle: int
    title: str
    executable: str


def desktop_folder():
    from win32com.shell import shell, shellcon

    return Path(shell.SHGetFolderPath(0, shellcon.CSIDL_DESKTOPDIRECTORY, None, 0))


def windows():
    if sys.platform != "win32":
        return []
    import psutil
    import win32gui
    import win32process

    result = []

    def add(handle, _):
        title = " ".join(win32gui.GetWindowText(handle).split())
        if not title or not win32gui.IsWindowVisible(handle):
            return True
        if win32gui.GetClassName(handle) in {"Progman", "WorkerW", "Shell_TrayWnd"}:
            return True
        pid = win32process.GetWindowThreadProcessId(handle)[1]
        try:
            name = Path(psutil.Process(pid).name()).stem
        except psutil.Error:
            name = ""
        result.append(AppWindow(handle, title[:200], name))
        return True

    win32gui.EnumWindows(add, None)
    return result


def matching_windows(title):
    query = " ".join(str(title or "").split()).casefold()
    if not query:
        return []
    available = windows()
    exact = [window for window in available if query == window.title.casefold()]
    matches = exact or [window for window in available if query == window.executable.casefold()]
    if not matches:
        matches = [window for window in available if query in window.title.casefold()]
    return matches


def focus(title):
    if sys.platform != "win32":
        return "Window switching is available on Windows."
    import pywintypes
    import win32con
    import win32gui

    matches = matching_windows(title)
    if len(matches) != 1:
        if matches:
            return "Which window should I focus? " + " | ".join(match.title for match in matches[:6])
        return "No matching open window. Ask me to open the app or list open windows."
    window = matches[0]
    try:
        if win32gui.IsIconic(window.handle):
            win32gui.ShowWindow(window.handle, win32con.SW_RESTORE)
        if win32gui.GetForegroundWindow() != window.handle:
            win32gui.SetForegroundWindow(window.handle)
    except pywintypes.error:
        pass
    if win32gui.GetForegroundWindow() == window.handle:
        return f"Focused {window.title}."
    return f"Windows did not switch focus to {window.title}."


def move_window(title, display_number):
    if sys.platform != "win32":
        return "Window movement is available on Windows."
    import win32api
    import win32con
    import win32gui
    from core.desktop_screen import desktop_displays, desktop_unlocked

    if not desktop_unlocked():
        return "Unlock Windows before moving an app."
    matches = matching_windows(title)
    if len(matches) != 1:
        return ("Which window should I move? " + " | ".join(item.title for item in matches[:6])
                if matches else "No matching open app window.")
    window = matches[0]
    displays = desktop_displays()
    handles = {win32api.GetMonitorInfo(handle)["Device"]: handle for handle, _, _ in win32api.EnumDisplayMonitors()}
    source = win32api.MonitorFromWindow(window.handle, win32con.MONITOR_DEFAULTTONEAREST)
    if display_number == 0:
        choices = [n for n, item in enumerate(displays, 1) if handles.get(item.device) != source]
        if len(choices) != 1:
            return "Specify the destination display number."
        display_number = choices[0]
    if not 1 <= display_number <= len(displays):
        return f"Display {display_number} is unavailable. There are {len(displays)} active displays."
    target = handles[displays[display_number - 1].device]
    if target == source:
        return f"{window.title} is already on display {display_number}."
    maximized = win32gui.GetWindowPlacement(window.handle)[1] == win32con.SW_SHOWMAXIMIZED
    if maximized or win32gui.IsIconic(window.handle):
        win32gui.ShowWindow(window.handle, win32con.SW_RESTORE)
    left, top, right, bottom = win32gui.GetWindowRect(window.handle)
    sx, sy, _, _ = win32api.GetMonitorInfo(source)["Work"]
    tx, ty, tr, tb = win32api.GetMonitorInfo(target)["Work"]
    width, height = min(right-left, tr-tx), min(bottom-top, tb-ty)
    x = max(tx, min(tx + left - sx, tr - width))
    y = max(ty, min(ty + top - sy, tb - height))
    win32gui.SetWindowPos(window.handle, 0, x, y, width, height, win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE)
    if maximized:
        win32gui.ShowWindow(window.handle, win32con.SW_MAXIMIZE)
    if win32api.MonitorFromWindow(window.handle, win32con.MONITOR_DEFAULTTONEAREST) == target:
        return f"Moved {window.title} to display {display_number}."
    return f"Windows did not move {window.title} to display {display_number}."
