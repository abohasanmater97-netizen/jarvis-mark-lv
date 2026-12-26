"""Opt-in gestures for normal Windows app windows. Never hold a mouse button."""

import math


class Window:
    @classmethod
    def under_cursor(cls):
        import win32api
        import win32con as c
        import win32gui as gui
        import win32process

        child = gui.WindowFromPoint(win32api.GetCursorPos())
        if not child:
            return None
        hwnd = gui.GetAncestor(child, c.GA_ROOT)
        if not hwnd or not gui.IsWindowVisible(hwnd) or not gui.IsWindowEnabled(hwnd):
            return None
        style = gui.GetWindowLong(hwnd, c.GWL_STYLE)
        if (
            not gui.GetWindowText(hwnd)
            or gui.GetClassName(hwnd) in {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}
            or gui.GetWindowLong(hwnd, c.GWL_EXSTYLE) & c.WS_EX_TOOLWINDOW
            or not style & c.WS_CAPTION
            or gui.GetWindowPlacement(hwnd)[1] != c.SW_SHOWNORMAL
        ):
            return None
        window = cls()
        window.hwnd = hwnd
        window.owner = win32process.GetWindowThreadProcessId(hwnd)
        window.resizable = bool(style & c.WS_THICKFRAME)
        window.minimizable = bool(style & c.WS_MINIMIZEBOX)
        l, t, r, b = gui.GetWindowRect(hwnd)
        window.original = l, t, r - l, b - t
        monitor = win32api.MonitorFromPoint(win32api.GetCursorPos(), c.MONITOR_DEFAULTTONEAREST)
        window.area = win32api.GetMonitorInfo(monitor)["Work"]
        return window

    def place(self, dx, dy, scale, minimize=False):
        import win32con as c
        import win32gui as gui
        import win32process

        if (
            not gui.IsWindow(self.hwnd)
            or win32process.GetWindowThreadProcessId(self.hwnd) != self.owner
            or gui.GetWindowPlacement(self.hwnd)[1] != c.SW_SHOWNORMAL
        ):
            raise RuntimeError("Window changed")
        if minimize and self.minimizable:
            gui.ShowWindow(self.hwnd, c.SW_MINIMIZE)
            return
        l, t, r, b = self.area
        x, y, w, h = self.original
        nw, nh = w, h
        if self.resizable and scale != 1:
            nw = min(r - l, max(240, round(w * scale)))
            nh = min(b - t, max(140, round(h * scale)))
        x = max(l, min(max(l, r - nw), round(x + dx * (r - l) + (w - nw) / 2)))
        y = max(t, min(max(t, b - nh), round(y + dy * (b - t) + (h - nh) / 2)))
        flags = c.SWP_NOZORDER | c.SWP_NOACTIVATE | c.SWP_ASYNCWINDOWPOS
        gui.SetWindowPos(self.hwnd, 0, x, y, nw, nh, flags)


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
        self.dismiss = self.window.minimizable and y > 0.86 and y - sy > 0.22
        if not self.dismiss:
            self.window.place(*self.offset, self.scale)
        return ("dismiss" if self.dismiss else "move"), None
