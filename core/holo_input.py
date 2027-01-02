"""Holo-only tracking. Emit coordinates and poses, never native input."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, replace

from PyQt6.QtGui import QImage

from core.air_pinch import Pinch
from core.viewport import GestureTracker, HandInput, _open_palm


# Sampling jitter is independent from the maximum age of an actionable frame.
GESTURE_GAP = 0.42


@dataclass(frozen=True)
class HoloFrame:
    hand: HandInput
    pose: str = ""
    wrist: tuple | None = None
    head: tuple | None = None
    landmarks: tuple = ()
    preview: QImage | None = None


class Stabilizer:
    """Damp camera noise at rest and catch up quickly to intentional motion."""

    def __init__(self):
        self.last = None
        self.at = 0
        self.aspect = 1

    def update(self, point, now):
        dt = now - self.at
        if self.last is not None and point is not None and 0 < dt < 0.22:
            dx, dy = point[0] - self.last[0], point[1] - self.last[1]
            travel = math.hypot(dx * self.aspect, dy)
            if travel < 0.002:
                point = self.last
            else:
                weight = 1 - math.exp(-10 * dt - (travel / 0.026) ** 2)
                point = (self.last[0] + weight * dx, self.last[1] + weight * dy)
        self.at, self.last = now, point
        return point


class HoloTracker:
    def __init__(self):
        self.sensor = GestureTracker(navigation=True)
        self.sensor.pointer_filter = Stabilizer()
        self.grip = Stabilizer()
        self.pair = None
        self.last_sample = 0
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

    def two_hands(self, hands, threshold, aspect, now):
        wrists = [(h[0].x, h[0].y) for h in hands]
        if self.pair is None:
            controls = [(Pinch(), Stabilizer()) for _ in hands]
            for pinch, _ in controls:
                # A second hand can enter already pinched. This cannot activate a button.
                pinch.wide = True
        else:
            previous, controls = self.pair

            def cost(order):
                return sum(math.dist(a, b) for a, b in zip(previous, order))

            if cost(wrists[::-1]) < cost(wrists):
                controls = controls[::-1]
        self.pair = wrists, controls
        centers = []
        for marks, (pinch, smooth) in zip(hands, controls):
            _, center = pinch.sample(marks, now, threshold, aspect)
            smooth.aspect = aspect
            centers.append(smooth.update(center, now))
        return tuple(centers) if all(centers) else ()

    def sample(self, hands, threshold, aspect, pixels, tracking, now=None, preview=None):
        now = time.monotonic() if now is None else now
        if now - self.last_sample > GESTURE_GAP:
            self.sensor.air_pinch = self.pair = None
            self.sensor._palm_swipe([], (), now)
        self.last_sample = now
        self.sensor.pointer_filter.aspect = self.grip.aspect = aspect
        points = tuple(tuple((m.x, m.y) for m in marks) for marks in hands)
        if len(hands) == 2:
            self.sensor.air_pinch = None
            self.sensor.pointer_filter.update(None, now)
            self.sensor._palm_swipe([], (), now)
            hand = HandInput(pinches=self.two_hands(hands, threshold, aspect, now), captured_at=now)
        else:
            self.pair = None
            hand = self.sensor.air_input(hands, threshold, aspect, now)
        center = self.grip.update(hand.pinches[0] if len(hand.pinches) == 1 else None, now)
        if center:
            hand = replace(hand, pinches=(center,))
        head = self.locate(pixels, now) if tracking else None
        pose, wrist = "", None
        if len(hands) == 1:
            marks = hands[0]
            wrist = (marks[0].x, marks[0].y)

            def reach(i):
                return math.hypot((marks[i].x - wrist[0]) * aspect, marks[i].y - wrist[1])

            if _open_palm(marks) and not hand.pinches:
                pose = "palm"
            elif not hand.pinches and all(reach(i) < reach(i - 2) for i in (8, 12, 16, 20)):
                pose = "fist"
            swipe = self.sensor._palm_swipe(hands, hand.pinches, now)
            if swipe[0]:
                pose = "left" if swipe[0] < 0 else "right"
        return HoloFrame(replace(hand, camera_aspect=aspect), pose, wrist, head, points, preview)


def pair_change(previous, current, aspect=1):
    """Left/right ordering in MediaPipe is unstable. Match the shortest twist."""

    def vector(pair):
        a, b = pair
        dx, dy = (b[0] - a[0]) * aspect, b[1] - a[1]
        return math.hypot(dx, dy), math.atan2(dy, dx), (a[0] + b[0]) / 2, (a[1] + b[1]) / 2

    d, t, x, y = vector(previous)
    nd, nt, nx, ny = vector(current)
    if min(d, nd) < 0.065:
        return 1, 0, 0, 0
    angle = math.degrees(math.remainder(nt - t, math.pi))
    return min(1.22, max(0.82, nd / d)), max(-16, min(16, angle)), nx - x, ny - y
