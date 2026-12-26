"""Opt-in gestures for normal Windows app windows. Never hold a mouse button."""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Monitor:
    bounds: tuple[int, int, int, int]
    work: tuple[int, int, int, int]

    def nearest(self, x, y):
        # Stay inside real pixels, including around gaps and fail-safe corners.
        left, top, right, bottom = self.bounds
        return max(left + 1, min(right - 2, round(x))), max(top + 1, min(bottom - 2, round(y)))


@dataclass(frozen=True)
class Desktop:
    """Use the same native coordinates for the pointer, monitor bounds and HWNDs."""

    monitors: tuple[Monitor, ...]

    @classmethod
    def read(cls, origin=None):
        import win32api

        unique = {}
        for handle, _, _ in win32api.EnumDisplayMonitors():
            info = win32api.GetMonitorInfo(handle)
            bounds = tuple(info["Monitor"])
            # Qt may use the display's product name instead of its Windows device ID.
            if origin is not None and bounds[:2] != origin:
                continue
            unique.setdefault(bounds, Monitor(bounds, tuple(info["Work"])))
        if not unique:
            raise RuntimeError("Display unavailable")
        return cls(tuple(unique[key] for key in sorted(unique)))

    @property
    def bounds(self):
        left, top, right, bottom = zip(*(m.bounds for m in self.monitors))
        return min(left), min(top), max(right), max(bottom)

    def nearest(self, x, y):
        def distance(monitor):
            px, py = monitor.nearest(x, y)
            return (px - x) ** 2 + (py - y) ** 2

        monitor = min(self.monitors, key=distance)
        return monitor, monitor.nearest(x, y)

    def point(self, pointer):
        left, top, right, bottom = self.bounds
        x, y = pointer
        return self.nearest(
            left + (x - 0.12) / 0.76 * (right - left - 1), top + (y - 0.12) / 0.76 * (bottom - top - 1)
        )[1]

    def drag(self, anchor, dx, dy):
        left, top, right, bottom = self.bounds
        return self.nearest(anchor[0] + dx * (right - left - 1), anchor[1] + dy * (bottom - top - 1))


def placement(original, anchor, cursor, area, scale, resizable, *, fit):
    """Keep the grabbed point under the hand until release, then fit the destination work area."""
    x, y, w, h = original
    l, t, r, b = area
    nw, nh = w, h
    if resizable:
        if scale != 1:
            nw, nh = max(240, round(w * scale)), max(140, round(h * scale))
        if fit or scale != 1:
            nw, nh = min(r - l, nw), min(b - t, nh)
    x = round(cursor[0] - (anchor[0] - x) * nw / max(w, 1))
    y = round(cursor[1] - (anchor[1] - y) * nh / max(h, 1))
    if fit:
        x = max(l, min(r - nw, x))
        y = max(t, min(b - nh, y))
    return x, y, nw, nh


class Window:
    @classmethod
    def under_cursor(cls, desktop=None):
        import win32api
        import win32con as c
        import win32gui as gui
        import win32process

        desktop = desktop or Desktop.read()
        anchor = win32api.GetCursorPos()
        if not any(
            l <= anchor[0] < r and t <= anchor[1] < b for l, t, r, b in (m.bounds for m in desktop.monitors)
        ):
            return None
        child = gui.WindowFromPoint(anchor)
        if not child:
            return None
        hwnd = gui.GetAncestor(child, c.GA_ROOT)
        if not hwnd or not gui.IsWindowVisible(hwnd) or not gui.IsWindowEnabled(hwnd):
            return None
        style = gui.GetWindowLong(hwnd, c.GWL_STYLE)
        state = gui.GetWindowPlacement(hwnd)[1]
        maximized = state == c.SW_SHOWMAXIMIZED and len(desktop.monitors) > 1
        if (
            not gui.GetWindowText(hwnd)
            or gui.GetClassName(hwnd) in {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}
            or gui.GetWindowLong(hwnd, c.GWL_EXSTYLE) & c.WS_EX_TOOLWINDOW
            or not style & c.WS_CAPTION
            or (state != c.SW_SHOWNORMAL and not maximized)
        ):
            return None
        window = cls()
        window.hwnd = hwnd
        window.owner = win32process.GetWindowThreadProcessId(hwnd)
        window.resizable = bool(style & c.WS_THICKFRAME)
        window.desktop = desktop
        window.state = state
        window.maximized = maximized
        window.minimizable = bool(style & c.WS_MINIMIZEBOX) and not maximized
        window.anchor = window.cursor = anchor
        window.source = window.target = desktop.nearest(*anchor)[0]
        l, t, r, b = gui.GetWindowRect(hwnd)
        window.original = l, t, r - l, b - t
        return window

    def _check(self):
        import win32gui as gui
        import win32process

        if (
            not gui.IsWindow(self.hwnd)
            or win32process.GetWindowThreadProcessId(self.hwnd) != self.owner
            or gui.GetWindowPlacement(self.hwnd)[1] != self.state
        ):
            raise RuntimeError("Window changed")

    def can_dismiss(self, dx, dy):
        # A downward transfer to a lower screen must never minimize on release.
        return self.minimizable and self.desktop.drag(self.anchor, dx, dy)[0] == self.source

    def place(self, dx, dy, scale, minimize=False):
        import win32api
        import win32con as c
        import win32gui as gui

        self._check()
        if minimize and self.minimizable:
            gui.ShowWindow(self.hwnd, c.SW_MINIMIZE)
            return
        self.target, self.cursor = self.desktop.drag(self.anchor, dx, dy)
        win32api.SetCursorPos(self.cursor)
        if not self.maximized:
            self._position(scale, fit=len(self.desktop.monitors) == 1)

    def _position(self, scale, *, fit):
        import win32con as c
        import win32gui as gui

        rect = placement(
            self.original, self.anchor, self.cursor, self.target.work, scale, self.resizable, fit=fit
        )
        flags = c.SWP_NOZORDER | c.SWP_NOACTIVATE | c.SWP_ASYNCWINDOWPOS
        gui.SetWindowPos(self.hwnd, 0, *rect, flags)

    def drop(self, scale):
        import win32con as c
        import win32gui as gui

        self._check()
        if not self.maximized:
            self._position(scale, fit=True)
        elif self.target != self.source:
            # Keep a maximized app intact until the hand actually releases.
            gui.ShowWindow(self.hwnd, c.SW_RESTORE)
            try:
                x, y, right, bottom = gui.GetWindowRect(self.hwnd)
                l, t, r, b = self.target.work
                w, h = min(right - x, r - l), min(bottom - y, b - t)
                gui.SetWindowPos(
                    self.hwnd, 0, (l + r - w) // 2, (t + b - h) // 2, w, h, c.SWP_NOZORDER | c.SWP_NOACTIVATE
                )
            finally:
                gui.ShowWindow(self.hwnd, c.SW_SHOWMAXIMIZED)


class AirGestures:
    """Disjoint tap, grab, two-hand and volume states with release hysteresis."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.volume = None
        self.window = self.start = self.span = None
        self.blocked = False
        self.scale = 1
        self.offset = (0, 0)
        self.dismiss = False

    def update(self, event, now, acquire=Window.under_cursor):
        # Return UI action + value. A missing hand cancels without clicking or minimizing.
        count = len(event.pinches)
        if not count and event.pointer is None:
            if self.window and not self.window.maximized:
                # A lost hand should not leave a title bar stranded outside the desktop.
                self.window.drop(self.scale)
            self.reset()
            return "idle", None
        if self.volume or (event.volume_y is not None and self.start is None):
            if event.volume_y is None:
                self.reset()
                self.blocked = bool(count)
                return "idle", None
            if self.volume is None:
                self.volume = now, event.volume_y
            ready, anchor = self.volume
            delta = anchor - event.volume_y
            if now - ready >= 0.24 and abs(delta) >= 0.048:
                self.volume = now - 0.12, event.volume_y
                return "volume", 1 if delta > 0 else -1
            return "volume", 0
        if count == 2 and self.window:
            span = math.dist(*event.pinches)
            if self.span is None:
                self.span = max(0.08, span)
            self.scale = min(2.5, max(0.45, span / self.span))
            self.window.place(*self.offset, self.scale)
            self.dismiss = False
            return "resize", self.scale
        if not count:
            consumed = self.blocked or self.window is not None
            dismiss = self.dismiss and self.window is not None
            if dismiss:
                self.window.place(0, 0, 1)
                self.window.place(0, 0, 1, minimize=True)
            elif self.window:
                self.window.drop(self.scale)
            self.reset()
            return ("idle" if consumed else "pointer"), None
        if self.span is not None:
            return "resize", self.scale
        if count == 2 or event.pointer is None or self.blocked:
            self.blocked = True
            return ("scroll" if count == 2 else "idle"), None
        x, y = event.pinches[0]
        if self.start is None:
            self.start = now, x, y
        since, sx, sy = self.start
        if not self.window and now - since < 0.36:
            return "pinch", None
        if not self.window:
            self.window = acquire()
            if not self.window:
                self.blocked = True
                return "unavailable", None
        self.offset = (x - sx) / 0.76, (y - sy) / 0.76
        self.dismiss = y > 0.86 and y - sy > 0.22 and self.window.can_dismiss(*self.offset)
        if not self.dismiss:
            self.window.place(*self.offset, self.scale)
        return ("dismiss" if self.dismiss else "move"), None
