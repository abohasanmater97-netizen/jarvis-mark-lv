"""Air Mouse only. Stabilize the pinch separately from 3D rotation and selection.

Design reference: Johan Derick's Virtual Mouse (MIT)
https://github.com/johanderick562008/Virtual-mouse
"""

import math
import statistics
from collections import deque

from core.windows_input import left_button


class Calibration:
    """Measure open, closed and reopened fingers with stable, consecutive observations."""

    steps = (
        "Spread your thumb and index finger",
        "Touch those fingertips and hold",
        "Separate your fingertips again",
    )

    def __init__(self):
        self.samples = deque(maxlen=40)
        self.poses = []
        self.progress = 0
        self.hint = self.steps[0]

    def feed(self, gap, now):
        stage = len(self.poses)
        if gap is None or not math.isfinite(gap):
            self.samples.clear()
            self.progress = 0
            self.hint = "Show one hand to the camera"
            return None
        self.hint = self.steps[stage]
        if (
            stage == 0
            and gap < 0.55
            or stage == 1
            and gap > min(0.54, self.poses[0] - 0.24)
            or stage == 2
            and gap < max(0.55, self.poses[1] + 0.24)
        ):
            self.progress = 0
            self.samples.clear()
            return None
        if self.samples and (
            now - self.samples[-1][0] > 0.3 or abs(gap - statistics.median(v for _, v in self.samples)) > 0.11
        ):
            self.samples.clear()
        self.samples.append((now, gap))
        self.progress = min(1, (now - self.samples[0][0]) / 0.6, len(self.samples) / 6)
        if self.progress < 1:
            return None
        self.poses.append(statistics.median(v for _, v in self.samples))
        self.samples.clear()
        self.progress = 0
        if len(self.poses) != 3:
            self.hint = self.steps[stage + 1]
            return None
        spread = min(self.poses[0], self.poses[2])
        closed = self.poses[1]
        # Leave space for the separate release threshold and normal hand tremor.
        return round(100 * max(0.20, min(0.66, spread - 0.18, closed + (spread - closed) * 0.34)))


class Pinch:
    """Measure contact using the palm, even when the hand is turned sideways."""

    def __init__(self):
        self.started = None
        self.open_count = 0
        self.wide = False
        self.last = None
        self.folded = False

    def sample(self, hand, now, threshold, aspect):
        def distance(a, b):
            return math.hypot((hand[a].x - hand[b].x) * aspect, hand[a].y - hand[b].y)

        size = max(distance(0, 9), distance(0, 5), 1.35 * distance(5, 17), 1e-6)
        gap = distance(4, 8) / size
        # Use the knuckles for motion. Curling the fingertip to click should not move the target.
        center = tuple(sum(getattr(hand[i], axis) for i in (0, 5, 9, 13, 17)) / 5 for axis in ("x", "y"))
        if self.last is not None and math.dist(center, self.last) > 0.32:
            # Treat a sudden hand replacement as lost tracking, never a release-to-click.
            self.__init__()
            return None, None
        self.last = center
        open_gap = threshold + 0.15
        self.folded = distance(5, 8) < 0.31 * size and distance(0, 8) < distance(0, 6)
        if self.started is None:
            if gap >= open_gap:
                self.wide = True
            elif self.wide and not self.folded and gap <= threshold:
                self.started = now
                self.wide = False
                self.open_count = 0
        else:
            self.open_count = self.open_count + 1 if gap >= open_gap else 0
            # Ignore one blurred frame during a hold, without slowing down quick taps.
            if self.open_count >= (2 if now - self.started >= 0.23 else 1):
                self.started = None
                self.wide = True
        return gap, center if self.started is not None else None


class MousePress:
    """Own exactly one native left-button press. Cancel pending taps on any interruption."""

    def __init__(self, send=left_button):
        self.send = send
        self.down = False
        self.history = deque(maxlen=12)
        self.reset()

    def reset(self):
        self.start = None
        self.dragging = False
        self.history.clear()
        self.quiet_until = 0
        self.anchor = None
        self.filtered = None
        if self.down:
            self.send(False)
            self.down = False

    def aim(self, now, position):
        if now < self.quiet_until:
            return False
        self.history.append((now, position))
        return True

    def _press(self, move):
        move(self.anchor)
        self.send(True)
        self.down = True

    def update(self, now, center, desktop, move):
        if self.start is None:
            if not self.history:
                return "idle"
            # Restore the point just before the index began bending toward the thumb.
            recent = [p for t, p in self.history if 0.055 <= now - t <= 0.17]
            if recent:
                self.anchor = tuple(round(statistics.median(axis)) for axis in zip(*recent))
            else:
                self.anchor = self.history[-1][1]
            self.start = now, center
            move(self.anchor)
        since, origin = self.start
        delta = math.dist(origin, center)
        age = now - since
        if not self.down and (age >= 0.32 or (age >= 0.14 and delta > 0.048)):
            self._press(move)
        if self.down:
            self.dragging |= delta > 0.028
            if self.dragging:
                # Suppress jitter without slowing a large transfer between displays.
                if self.filtered is None or math.dist(center, self.filtered) >= 0.045:
                    self.filtered = center
                else:
                    self.filtered = tuple(old + 0.48 * (v - old) for old, v in zip(self.filtered, center))
                dx, dy = ((v - o) / 0.76 for v, o in zip(self.filtered, origin))
                move(desktop.drag(self.anchor, dx, dy)[1])
                return "drag"
            return "holding"
        return "pinch"

    def release(self, now, move):
        if self.start is None:
            return "idle"
        if not self.down:
            self._press(move)
        action = "released" if self.dragging else "clicked"
        anchor = self.anchor
        self.reset()
        if action == "clicked":
            self.history.append((now, anchor))
        self.quiet_until = now + 0.1
        return action
