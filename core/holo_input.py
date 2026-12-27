"""Holo-only tracking. Emit coordinates and poses, never native input."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass

from core.viewport import GestureTracker, HandInput, _open_palm


@dataclass(frozen=True)
class HoloFrame:
    hand: HandInput
    pose: str = ""
    wrist: tuple | None = None
    head: tuple | None = None


class HoloTracker:
    def __init__(self):
        self.sensor = GestureTracker(navigation=True)
        self.classifier = None
        self.next_check = 0.0
        self.head = None

    def locate(self, pixels, now):
        if now >= self.next_check:
            self.next_check = now + 0.19
            import cv2

            if self.classifier is None:
                self.classifier = cv2.CascadeClassifier(
                    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
                )
            if self.classifier.empty():
                return None
            h, w = pixels.shape[:2]
            gray = cv2.resize(cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY), (240, round(240 * h / w)))
            faces = self.classifier.detectMultiScale(gray, 1.15, 5, minSize=(32, 32))
            if len(faces):
                x, y, fw, fh = max(faces, key=lambda face: face[2] * face[3])
                self.head = ((x + 0.5 * fw) / gray.shape[1] - 0.5, (y + 0.5 * fh) / gray.shape[0] - 0.5)
            else:
                self.head = None
        return self.head

    def sample(self, hands, threshold, aspect, pixels, tracking, now=None):
        now = time.monotonic() if now is None else now
        hand = self.sensor.air_input(hands, threshold, aspect, now)
        head = self.locate(pixels, now) if tracking else None
        pose, wrist = "", None
        if len(hands) == 1:
            marks = hands[0]
            wrist = (marks[0].x, marks[0].y)

            def reach(i):
                return math.hypot((marks[i].x - wrist[0]) * aspect, marks[i].y - wrist[1])

            if _open_palm(marks) and not hand.pinches:
                pose = "palm"
            elif all(reach(i) < reach(i - 2) for i in (8, 12, 16, 20)):
                pose = "fist"
            swipe = self.sensor._palm_swipe(hands, hand.pinches, now)
            if swipe[0]:
                pose = "left" if swipe[0] < 0 else "right"
        return HoloFrame(hand, pose, wrist, head)


def pair_change(previous, current):
    """Left/right ordering in MediaPipe is unstable. Match the shortest twist."""

    def vector(pair):
        a, b = pair
        return math.dist(a, b), math.atan2(b[1] - a[1], b[0] - a[0]), (a[0] + b[0]) / 2, (a[1] + b[1]) / 2

    d, t, x, y = vector(previous)
    nd, nt, nx, ny = vector(current)
    if min(d, nd) < 0.065:
        return 1, 0, 0, 0
    angle = math.degrees(math.remainder(nt - t, math.pi))
    return min(1.22, max(0.82, nd / d)), max(-16, min(16, angle)), nx - x, ny - y
