"""Air Mouse only. Stabilize the pinch separately from 3D rotation and selection.

Design reference: Johan Derick's Virtual Mouse (MIT)
https://github.com/johanderick562008/Virtual-mouse
"""

import math
from collections import deque

from core.windows_input import left_button


class Pinch:
    """Measure contact using the palm, even when the hand is turned sideways."""

    def __init__(self):
        self.started = None
        self.open_count = 0
        self.wide = False
        self.last = None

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
        folded = distance(5, 8) < 0.31 * size and distance(0, 8) < distance(0, 6)
        if self.started is None:
            if gap >= open_gap:
                self.wide = True
            elif self.wide and not folded and gap <= threshold:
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
            _, self.anchor = min(self.history, key=lambda sample: abs(now - 0.105 - sample[0]))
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
                dx, dy = ((v - o) / 0.76 for v, o in zip(center, origin))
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
