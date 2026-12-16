"""Short, process-local history of tool execution in JARVIS."""
from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, replace
from datetime import datetime
from itertools import count


@dataclass(frozen=True)
class Activity:
    number: int
    tool: str
    started: str
    status: str = "Running"
    seconds: float | None = None


class ActivityLog:
    def __init__(self):
        self._ids = count(1)
        self._current = {}
        self._past = deque(maxlen=40)
        self._lock = threading.Lock()

    def start(self, tool):
        with self._lock:
            number = next(self._ids)
            event = Activity(number, tool, datetime.now().astimezone().strftime("%H:%M:%S"))
            self._current[number] = event, time.monotonic()
            return number

    def finish(self, number, status):
        with self._lock:
            event, started = self._current.pop(number)
            self._past.appendleft(replace(event, status=status, seconds=time.monotonic() - started))

    def recent(self, limit=12):
        with self._lock:
            current = [event for event, _ in reversed(self._current.values())]
            return [*current, *self._past][:limit]

    def report(self, limit=12):
        lines = []
        for event in self.recent(limit):
            duration = f" · {event.seconds:.2f}s" if event.seconds is not None else ""
            name = event.tool.replace("_", " ").capitalize()
            lines.append(f"{event.started}  {name} · {event.status}{duration}")
        return "\n".join(lines) or "No tools have run in this session yet."
