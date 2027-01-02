"""Read-only readiness checks and one in-memory, timed work session per desktop."""

from __future__ import annotations

import math
import os
import re
import threading
import time
from dataclasses import dataclass

import psutil


@dataclass(frozen=True)
class Sample:
    ram: int | None = None
    free: float | None = None
    battery: int | None = None
    plugged: bool | None = None
    seconds: int | None = None

    def warning(self, remaining):
        if self.plugged is False:
            if self.battery is not None and self.battery <= 15:
                return "Battery low. Connect power."
            if self.seconds is not None and self.seconds < remaining + 300:
                return "Power margin under five minutes. Connect power."
        if self.free is not None and self.free < 3:
            return "Less than 3 GB free. Check storage before saving large files."
        if self.ram is not None and self.ram >= 93:
            return "Memory above 92%. Close unused applications."
        return ""

    def power(self):
        if self.battery is None:
            return "Battery unavailable"
        if self.plugged:
            return f"{self.battery}% on power"
        if self.seconds is None:
            return f"{self.battery}% battery, runtime unknown"
        return f"{self.battery}% battery, about {self.seconds // 60} min left"

    def report(self):
        ram = f"{self.ram}%" if self.ram is not None else "unknown"
        disk = f"{self.free:.1f} GB free" if self.free is not None else "unknown"
        return f"{self.power()}. Memory {ram}. Storage {disk}."


def sample():
    values = {}
    for name, read in (
        ("ram", lambda: round(psutil.virtual_memory().percent)),
        ("free", lambda: psutil.disk_usage(os.path.abspath(os.sep)).free / 2**30),
    ):
        try:
            values[name] = read()
        except (OSError, psutil.Error, NotImplementedError):
            pass
    try:
        battery = psutil.sensors_battery()
        if battery:
            values.update(battery=round(battery.percent), plugged=battery.power_plugged)
            if (
                not battery.power_plugged
                and battery.secsleft is not None
                and battery.secsleft >= 0
            ):
                values["seconds"] = int(battery.secsleft)
    except (AttributeError, OSError, psutil.Error, NotImplementedError):
        pass
    return Sample(**values)


@dataclass(frozen=True)
class Instrument:
    end: float
    duration: int
    power: str
    warning: str
    marks: int


def clock(seconds):
    m, s = divmod(max(0, math.ceil(seconds)), 60)
    return f"{m:02}:{s:02}"


class Mission:
    def __init__(self, read=sample, now=time.monotonic):
        self.read, self.now = read, now
        self.lock = threading.Lock()
        self.instrument = None
        self.last = ""
        self.marks = []
        self.announced = set()

    def command(self, action, minutes=25):
        with self.lock:
            if action in ("start", "check"):
                if type(minutes) is not int or not 1 <= minutes <= 720:
                    return "Choose a whole number from 1 to 720 minutes."
                if action == "check":
                    data = self.read()
                    warning = data.warning(minutes * 60)
                    if not warning:
                        if data.plugged or data.seconds is not None:
                            warning = "Power looks sufficient at the current load."
                        else:
                            warning = "I can't verify battery endurance."
                    return f"{minutes}-minute preflight. {warning} {data.report()}"
            if action == "debrief" and not self.instrument:
                return self.last or "No mission report yet in this session."
            if not self.instrument and action != "start":
                return "No active mission. Say start a 25 minute mission."
            if self.instrument and self.now() >= self.instrument.end:
                self._finish(self.read(), True)
                if action != "start":
                    return self.last
            if action == "start":
                if self.instrument:
                    return "A mission is already running. " + self._status()
                data = self.read()
                self.initial = data
                self.peak = data.ram
                self.marks = []
                warning = data.warning(minutes * 60)
                self.announced = {warning}
                self.instrument = Instrument(
                    self.now() + minutes * 60, minutes * 60, data.power(), warning, 0
                )
                unit = "minute" if minutes == 1 else "minutes"
                return f"Mission started for {minutes} {unit}. " + (
                    warning or data.power() + "."
                )
            if action == "end":
                return self._finish(self.read(), False)
            if action == "mark":
                if len(self.marks) >= 12:
                    return "All twelve checkpoints are in use."
                elapsed = self.instrument.duration - (self.instrument.end - self.now())
                self.marks.append(clock(elapsed))
                self._update(self.read())
                return f"Checkpoint {len(self.marks)} at {self.marks[-1]} elapsed."
            if action in ("status", "debrief"):
                return self._status()
            return "Use check, start, status, mark, end or debrief."

    def _status(self):
        row = self.instrument
        return (
            f"{clock(row.end - self.now())} remaining. {row.power}. "
            f"{row.marks} checkpoints. {row.warning}"
        ).strip()

    def _update(self, data):
        row = self.instrument
        if data.ram is not None:
            self.peak = max(self.peak or 0, data.ram)
        self.instrument = Instrument(
            row.end,
            row.duration,
            data.power(),
            data.warning(row.end - self.now()),
            len(self.marks),
        )

    def _finish(self, data, complete):
        self._update(data)
        row = self.instrument
        elapsed = row.duration - max(0, row.end - self.now())
        result = [
            "Mission complete." if complete else "Mission ended.",
            clock(elapsed) + " elapsed.",
        ]
        if self.peak is not None:
            result.append(f"Peak sampled memory {self.peak}%.")
        if self.initial.battery is not None and data.battery is not None:
            result.append(f"Battery {self.initial.battery}% to {data.battery}%.")
        if self.marks:
            result.append("Checkpoints at " + ", ".join(self.marks) + ".")
        self.last = " ".join(result)
        self.instrument = None
        return self.last

    def poll(self):
        """Return at most one notice. Never hold a Qt lock or sample while idle."""
        with self.lock:
            row = self.instrument
            if row is None:
                return
            remaining = row.end - self.now()
            if remaining <= 0:
                return self._finish(self.read(), True)
            self._update(self.read())
            warning = self.instrument.warning
            if warning and warning not in self.announced:
                self.announced.add(warning)
                return warning
            if (
                45 <= remaining <= 60
                and row.duration >= 180
                and "minute" not in self.announced
            ):
                self.announced.add("minute")
                return "One minute remaining. A good time to save your work."


_NUMBERS = {
    word: i
    for i, word in enumerate(
        [
            "zero",
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "eleven",
            "twelve",
            "thirteen",
            "fourteen",
            "fifteen",
            "sixteen",
            "seventeen",
            "eighteen",
            "nineteen",
        ]
    )
}
_TENS = {
    word: i * 10
    for i, word in enumerate(
        ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"],
        2,
    )
}


def _minutes(match):
    words = match[0].replace("-", " ").split()
    value = _NUMBERS.get(words[0], _TENS.get(words[0]))
    if words[0] in _TENS and len(words) == 2 and 0 < _NUMBERS.get(words[1], 10) < 10:
        return str(value + _NUMBERS[words[1]])
    return str(value) if value is not None and len(words) == 1 else match[0]


def phrase(text):
    text = re.sub(r"^(?:please |can you )", "", text)
    if "mission" in text or "flight" in text or "battery" in text:
        text = re.sub(
            r"\b(?:(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)[ -])?[a-z]+(?=[ -](?:minute|hour)s?\b)",
            _minutes,
            text,
        )
    if match := re.fullmatch(
        r"(?:will (?:my|the) battery last|can i work on battery for) (\d{1,4}) (minutes?|hours?)",
        text,
    ):
        return "/mission check " + str(
            int(match[1]) * (60 if match[2].startswith("hour") else 1)
        )
    if match := re.fullmatch(
        r"(?:run |do |give me )?(?:a |the )?pre[ -]?flight(?: check)?"
        r"(?: for (\d{1,4}) (minutes?|hours?))?",
        text,
    ):
        return "/mission check " + str(
            int(match[1] or 25) * (60 if (match[2] or "").startswith("hour") else 1)
        )
    if match := re.fullmatch(
        r"(?:start|begin) (?:a |the )?(?:(\d{1,4})[ -](minutes?|hours?) )?mission"
        r"(?: mode)?(?: for (\d{1,4}) (minutes?|hours?))?",
        text,
    ):
        if match[1] and match[3]:
            return "/mission start invalid"
        units = match[2] or match[4] or ""
        return "/mission start " + str(
            int(match[1] or match[3] or 25) * (60 if units.startswith("hour") else 1)
        )
    if match := re.fullmatch(
        r"(?:ابدأ|ابدا|بلش) (?:مهمة|المهمة)(?: لمدة)? (\d{1,4}) (?:دقيقة|دقايق|دقائق)",
        text,
    ):
        return "/mission start " + match[1]
    return {
        "mission status": "/mission status",
        "how much time is left on my mission": "/mission status",
        "mark a checkpoint": "/mission mark",
        "mark checkpoint": "/mission mark",
        "end mission": "/mission end",
        "end the mission": "/mission end",
        "stop mission": "/mission end",
        "mission debrief": "/mission debrief",
        "give me a mission debrief": "/mission debrief",
        "فحص الجاهزية": "/mission check",
        "حالة المهمة": "/mission status",
        "انهي المهمة": "/mission end",
        "تقرير المهمة": "/mission debrief",
        "سجل نقطة": "/mission mark",
    }.get(text)
