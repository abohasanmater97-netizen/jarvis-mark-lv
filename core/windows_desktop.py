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


def focus(title):
    if sys.platform != "win32":
        return "Window switching is available on Windows."
    import pywintypes
    import win32con
    import win32gui

    query = " ".join(str(title or "").split()).casefold()
    if not query:
        return "Give the app or window title to switch to."
    available = windows()
    exact = [window for window in available if query == window.title.casefold()]
    matches = exact or [window for window in available if query == window.executable.casefold()]
    if not matches:
        matches = [window for window in available if query in window.title.casefold()]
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
