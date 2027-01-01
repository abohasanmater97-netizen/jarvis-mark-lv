"""Sample each active display and report changes using local image analysis."""

import asyncio
import os
import re
import sys
import threading
import time

from core.desktop_screen import (
    desktop_displays,
    desktop_unlocked,
    display_name,
    foreground_window,
    intersection,
    window_stack,
)
from core.display_context import Reading, describe, interpret, locate, regions, signal_phrase
from core.windows_ocr import WindowsOCR

_INTERVAL = 1.0
_CLOCK = re.compile(r"\d{1,2}:\d{2}(?::\d{2})?(?:\s*[ap]m)?", re.IGNORECASE)


def _lines(items):
    from core.personal_memory import sensitive

    visible = {}
    for item in items:
        text = " ".join(item.text.split())
        if sensitive(text) or re.search(r"\b\d{5,}\b|[A-Za-z0-9_-]{32,}", text):
            continue
        # Clocks and cursor-sized redraws should not narrate themselves all day.
        key = _CLOCK.sub("", text).strip().casefold()
        if key and any(c.isalnum() for c in key):
            visible.setdefault(key, text[:120])
    return visible


def _change(previous, current):
    import cv2
    import numpy as np

    changed = cv2.absdiff(previous, current).max(axis=2) > 20
    cells = changed.reshape(3, 60, 3, 100).mean(axis=(1, 3))
    row, col = np.unravel_index(cells.argmax(), cells.shape)
    if changed.mean() < 0.003 and cells[row, col] < 0.018:
        return changed.sum() >= 8, ""
    if (cells > 0.015).sum() >= 5:
        return True, "across the display"
    return True, (("at the top ", "in the middle ", "at the bottom ")[row]
                  + ("left", "of the display", "right")[col])


def _display_overlap(display, rect):
    overlap = intersection(display.bounds, rect) if rect is not None else None
    return (overlap[2] - overlap[0]) * (overlap[3] - overlap[1]) if overlap else 0


def _omit_jarvis(pixels, display, stack):
    """Mask visible HUD pixels so JARVIS cannot narrate its own activity log."""
    import numpy as np

    layers = [(intersection(display.bounds, bounds), own) for bounds, own in stack]
    if not any(bounds and own for bounds, own in layers):
        return pixels
    left, top, _, _ = display.bounds
    mask = np.zeros(pixels.shape[:2], dtype=bool)
    for bounds, own in reversed(layers):
        if bounds:
            x1, y1, x2, y2 = bounds
            mask[y1 - top:y2 - top, x1 - left:x2 - left] = own
    filtered = pixels.copy()
    filtered[mask] = (0, 0, 0, 255)
    return filtered


class _DisplayState:
    def __init__(self):
        self.previous = None
        self.recent_text = {}
        self.positions = None
        self.active_window = None
        self.next_read = 0.0
        self.sampled = False
        self.change = "First observed"
        self.changed_at = time.monotonic()
        self.visual = ""
        self.last_signal = ""

    def reading(self, index, name, focus):
        title = self.active_window[1] if self.active_window else ""
        activity, signal = interpret(title, self.recent_text, self.visual)
        return Reading(index, name, focus, activity, signal, self.change,
                       self.changed_at, len(self.recent_text))

    def inspect(self, pixels, active_window, ocr, runner):
        import cv2

        self.sampled = False
        handle, title = active_window
        thumbnail = cv2.resize(pixels[:, :, :3], (300, 180), interpolation=cv2.INTER_AREA)
        window_changed = self.active_window != active_window
        changed, area = _change(self.previous, thumbnail) if self.previous is not None else (True, "")
        if not changed and not window_changed:
            return "", ""

        # A fast burst coalesces animation frames into one OCR pass per second.
        # Keep the previous baseline until the pass, so the final change isn't lost.
        if not window_changed and time.monotonic() < self.next_read:
            return "", ""
        self.next_read = time.monotonic() + .95
        visible = None
        if ocr is not None:
            try:
                items = runner.run(ocr.read(pixels))
                visible = _lines(items)
                self.positions = regions(items, pixels.shape)
            except Exception:  # noqa: BLE001 - optional WinRT recognizer can fail mid-frame
                # Never keep searchable text from an old frame after an OCR failure.
                self.positions = None
        self.sampled = True
        old_text = self.recent_text
        if self.previous is not None:
            self.changed_at = time.monotonic()
            if window_changed:
                self.change = "Window focus changed"
            elif visible is not None and old_text.keys() != visible.keys():
                self.change = "Text changed"
            else:
                self.change = "Movement " + area if area else "Content changed"
        if window_changed or area == "across the display":
            self.visual = ""
        if visible is not None or window_changed or self.positions is None:
            self.recent_text = visible or {}
        self.previous, self.active_window = thumbnail, active_window

        from core.personal_memory import sensitive
        message = spoken = ""
        if window_changed and handle and title and not sensitive(title):
            message = spoken = f"Active window is {title[:100]}."
        if visible is not None:
            added = visible.keys() - old_text.keys()
            removed = old_text.keys() - visible.keys()
            if added and (not message or len(added) < 5):
                first = next(value for key, value in visible.items() if key in added)
                detail = f"Visible text appeared: “{first}”"
                if len(added) > 1:
                    detail += f" and {len(added) - 1} more lines"
                message = f"{message} {detail}.".strip()
                if not spoken:
                    spoken = f"New visible text. {first[:75]}"
            elif removed and not message:
                return f"{len(removed)} lines of visible text disappeared.", "Some visible text disappeared."
        if not message and area:
            message = spoken = f"Visual change {area}."
        return message, spoken


class ScreenWatch:
    def __init__(self, on_update, on_state, on_displays):
        self._on_update = on_update
        self._on_state = on_state
        self._on_displays = on_displays
        self._lock = threading.Lock()
        self._session = None
        self._phase = "off"
        self._display_count = 0
        self._readings = {}
        self._labels = {}
        self._positions = {}
        self._vision = None
        self._last_scan = 0

    def _clear(self):
        self._readings.clear()
        self._positions.clear()
        self._labels.clear()
        self._display_count = 0
        if self._vision:
            self._vision.close()
            self._vision = None

    def readings(self):
        with self._lock:
            if self._phase != "on" or time.monotonic() - self._last_scan > 8:
                return ()
            return tuple(self._readings.values())

    def summary(self, monitor=0, changes=False):
        rows = self.readings()
        if not rows:
            return self.status() if not self.active() else "No recent readings. Check that the red borders are visible."
        if not desktop_unlocked():
            return "Screen watch is paused."
        return describe(rows, monitor, changes, time.monotonic())

    def find(self, query):
        if not desktop_unlocked():
            return "Screen watch is paused."
        with self._lock:
            if self._phase != "on":
                return self._status()
            if time.monotonic() - self._last_scan > 8:
                return "No recent readings."
            return locate(self._positions, query)

    def _classified(self, source, name, label):
        with self._lock:
            if self._vision is source and name in self._readings:
                self._labels[name] = label

    def start(self):
        if sys.platform != "win32":
            return "Continuous screen watch currently requires Windows."
        with self._lock:
            if self._session is not None:
                return self._status()
            session = threading.Event()
            self._session = session
            self._set_phase("starting")
            threading.Thread(target=self._run, args=(session,), name="screen-watch", daemon=True).start()
        return "Starting screen watch. I’ll check every active display once a second until you tell me to stop."

    def stop(self):
        with self._lock:
            if self._session is None:
                return "Screen watch is already off."
            self._session.set()
            self._clear()
            self._on_displays(self._session, ())
            self._session = None
            self._set_phase("off")
        return "Screen watch stopped."

    def status(self):
        with self._lock:
            return self._status()

    def _status(self):
        displays = "one active display" if self._display_count == 1 else f"{self._display_count} active displays"
        return {
            "off": "Screen watch is off.",
            "starting": "Screen watch is starting.",
            "paused": "Screen watch is paused while the Windows desktop or its red indicator is unavailable.",
            "on": f"I’m watching {displays} and checking for changes every second.",
        }[self._phase]

    def can_speak(self, session):
        with self._lock:
            return self._session is session and self._phase == "on"

    def active(self):
        with self._lock:
            return self._session is not None

    def _set_phase(self, phase):
        if self._phase != phase:
            self._phase = phase
            self._on_state(phase)

    def _run(self, session):
        try:
            import mss
            import numpy as np
            import pywintypes
            from mss.exception import ScreenShotError

            with asyncio.Runner() as runner, mss.mss() as capture:
                try:
                    ocr = WindowsOCR()
                except Exception:  # noqa: BLE001 - missing WinRT or language pack
                    ocr = None
                if ocr is None and not session.is_set():
                    self._on_update(session, "Windows text recognition is unavailable. Visual changes still work.", "")

                from core.local_vision import LocalVision
                from core.screen_categories import installed
                from memory.config_manager import load_api_keys

                default = "clip-local" if installed() else ""
                model = str(load_api_keys().get("local_vision_model", default) or "")

                def make_vision():
                    # Bind callbacks to this exact monitor layout. Delayed results
                    # from an unplugged display cannot populate its replacement.
                    observer = LocalVision(
                        model, lambda: ready.wait(.5) and self.can_speak(session),
                        lambda text: self._on_update(session, text, ""),
                        lambda name, label: self._classified(observer, name, label),
                    )
                    return observer

                layout = ()
                history = {}
                burst_until = 0
                deadline = time.monotonic()
                while not session.is_set():
                    displays = []
                    if desktop_unlocked():
                        try:
                            displays = desktop_displays(capture)
                        except pywintypes.error:
                            pass
                    with self._lock:
                        if self._session is not session:
                            break
                        ready = self._on_displays(session, displays)
                    if displays and (not ready.wait(0.5) or not desktop_unlocked()):
                        displays = []
                    # Grab all displays before OCR so each sample reflects the same interval.
                    frames = []
                    for index, display in enumerate(displays, 1):
                        if session.is_set() or not ready.is_set() or not desktop_unlocked():
                            break
                        try:
                            frames.append((index, display, np.asarray(capture.grab(display.region))))
                        except ScreenShotError:
                            # One display can disappear while the other stays active.
                            continue
                    reports, narration = [], []
                    candidates, readings, positions = [], {}, {}
                    current = tuple((i, display) for i, display, _ in frames)
                    with self._lock:
                        if self._session is not session:
                            break
                        if current != layout:
                            self._clear()
                            history.clear()
                            layout = current
                        if current and self._vision is None:
                            self._vision = make_vision()
                        vision = self._vision
                        labels = dict(self._labels)
                        self._labels.clear()
                    if frames and not session.is_set():
                        handle, title, pid, rect = foreground_window()
                        stack = window_stack(os.getpid())
                        overlap = [_display_overlap(display, rect) for _, display, _ in frames]
                        focus = max(range(len(frames)), key=overlap.__getitem__)
                        active = (handle, title) if overlap[focus] and pid != os.getpid() else (0, "")
                        history = {display: history.get(display) or _DisplayState() for _, display, _ in frames}
                        for n, (index, display, pixels) in enumerate(frames):
                            if session.is_set():
                                break
                            pixels = _omit_jarvis(pixels, display, stack)
                            state = history[display]
                            name = display_name(index, display)
                            if name in labels:
                                state.visual = labels[name]
                            message, spoken = state.inspect(
                                pixels, active if n == focus else (0, ""), ocr, runner,
                            )
                            if state.sampled:
                                candidates.append((name, pixels))
                            readings[name] = state.reading(index, name, n == focus and bool(active[0]))
                            positions[index] = state.positions
                            signal = readings[name].signal
                            if signal and signal != state.last_signal:
                                message = spoken = f"It looks like {signal_phrase(signal)}."
                            state.last_signal = signal
                            if message:
                                burst_until = time.monotonic() + 2
                                reports.append(f"{display_name(index, display)} — {message}")
                                narration.append(f"Display {index}. {spoken}")
                    else:
                        history.clear()
                    with self._lock:
                        if self._session is session:
                            if frames and (not ready.is_set() or not desktop_unlocked()):
                                self._clear()
                                layout = ()
                                history.clear()
                                frames.clear()
                                candidates.clear()
                                readings.clear()
                                reports.clear()
                            self._positions = positions if frames else {}
                            self._readings = readings
                            self._last_scan = time.monotonic()
                            self._display_count = len(frames)
                            self._set_phase("on" if frames else "paused")
                            if not frames:
                                self._on_displays(session, ())
                            if reports:
                                self._on_update(session, "\n".join(reports), " ".join(narration))
                    # The first frame is eligible only after the border is live and
                    # the session is marked on. Never invoke the model under _lock.
                    for name, masked in candidates:
                        if not ready.is_set() or not self.can_speak(session):
                            break
                        vision.offer(name, masked)
                    candidates.clear()
                    interval = .35 if frames and time.monotonic() < burst_until else _INTERVAL
                    frames.clear()
                    deadline = max(deadline + interval, time.monotonic())
                    session.wait(max(0.0, deadline - time.monotonic()))
        except Exception as exc:  # noqa: BLE001 - fail closed at the capture thread boundary
            if not session.is_set():
                self._on_update(session, f"Screen watch stopped because capture failed ({type(exc).__name__}).", "")
        finally:
            with self._lock:
                if self._session is session:
                    self._clear()
                    self._session = None
                    self._on_displays(session, ())
                    self._set_phase("off")
