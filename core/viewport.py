"""Shared mouse, keyboard and camera controls for JARVIS 3D viewports."""
from __future__ import annotations

import math
import sys
import threading
import time
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from PyQt6.QtCore import QPointF, Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QImage, QPen, QPixmap
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

ASSET_DIR = Path(__file__).with_name("assets")
CONTROLS = "Drag to rotate · Right-drag to pan · Scroll to zoom · Click a part to inspect"
CAMERA_CONTROLS = "Pinch and drag to rotate · Two pinches to pan or zoom · Point and tap a pinch to inspect"


@dataclass(frozen=True)
class HandInput:
    rotate: tuple[float, float] = (0.0, 0.0)
    pan: tuple[float, float] = (0.0, 0.0)
    zoom: float = 1.0
    pointer: tuple[float, float] | None = None
    select: bool = False
    pinches: tuple[tuple[float, float], ...] = ()
    hold: bool = False
    swipe: tuple[int, int] = (0, 0)
    volume_y: float | None = None
    pinch_gap: float | None = None
    folded: bool = False
    pinch_hint: str = ""
    captured_at: float = 0.
    ink_tip: tuple[float, float] | None = None
    camera_aspect: float = 4 / 3
    interrupted: bool = False


def _open_palm(marks):
    wrist = marks[0]

    def distance(i):
        return math.hypot(marks[i].x - wrist.x, marks[i].y - wrist.y)

    return all(distance(i) > 1.12 * distance(i-2) for i in (8, 12, 16, 20))


def volume_pose(marks):
    """Index and little finger extended, middle and ring folded."""
    wrist = marks[0]

    def reach(i):
        return math.hypot(marks[i].x - wrist.x, marks[i].y - wrist.y)

    return (all(reach(i) > 1.15 * reach(i-2) for i in (8, 20))
            and all(reach(i) < reach(i-2) for i in (12, 16)))


class _HandPointerFilter:
    """Speed-adaptive filtering based on Casiez, Roussel and Vogel's 1€ filter."""

    def __init__(self):
        self.previous_time = None
        self.last_raw = None
        self.position = None
        self.velocity = (0.0, 0.0)

    @staticmethod
    def _weight(hz, delta):
        rate = 2 * math.pi * hz * delta
        return rate / (1 + rate)

    def update(self, point, now):
        previous = self.previous_time
        self.previous_time = now
        if point is None or self.last_raw is None or previous is None or now - previous > 0.24 or now <= previous:
            self.last_raw = self.position = point
            self.velocity = (0.0, 0.0)
            return point
        dt = now - previous
        speed_weight = self._weight(1.35, dt)
        velocities = ((raw - old) / dt for raw, old in zip(point, self.last_raw))
        self.velocity = tuple(smooth + speed_weight * (raw - smooth)
                              for smooth, raw in zip(self.velocity, velocities))
        cutoff = 1.65 + 8.0 * math.hypot(*self.velocity)
        weight = self._weight(cutoff, dt)
        self.position = tuple(smooth + weight * (raw - smooth) for smooth, raw in zip(self.position, point))
        self.last_raw = point
        return self.position


class GestureTracker:
    def __init__(self, *, navigation=False, split_selection=False):
        self.previous = []
        self.contact = None
        self.started = 0.0
        self.moved = False
        self.pointer = None
        self.held = False
        self.pointer_filter = _HandPointerFilter()
        self.navigation = navigation
        self.split_selection = split_selection
        self.split_started = None
        self.split_latched = False
        self.air_pinch = None
        self._palm_start = None
        self._swiped = False

    def _palm_swipe(self, hands, pinches, now):
        if len(hands) != 1 or pinches:
            self._palm_start = None
            self._swiped = False
            return (0, 0)
        marks = hands[0]
        if not _open_palm(marks):
            self._palm_start = None
            self._swiped = False
            return (0, 0)
        if self._swiped:
            return (0, 0)
        palm = marks[9]
        if self._palm_start is None or now - self._palm_start[2] > .65:
            self._palm_start = palm.x, palm.y, now
            return (0, 0)
        x, y, started = self._palm_start
        dx, dy = palm.x - x, palm.y - y
        if now - started < .10 or max(abs(dx), abs(dy)) < .23:
            return (0, 0)
        if abs(dx) >= 2 * abs(dy):
            self._swiped = True
            return (1 if dx > 0 else -1, 0)
        if abs(dy) >= 2 * abs(dx):
            self._swiped = True
            return (0, 1 if dy > 0 else -1)
        return (0, 0)

    def air_input(self, hands, threshold, aspect, now=None):
        """One-hand desktop clicks use different timing and geometry from the 3D viewport."""
        from core.air_pinch import Pinch

        now = time.monotonic() if now is None else now
        if len(hands) != 1:
            self.air_pinch = None
            return replace(self.update(hands, now), captured_at=now)
        if self.air_pinch is None:
            self.air_pinch = Pinch()
        marks = hands[0]
        gap, center = self.air_pinch.sample(marks, now, threshold, aspect)
        if gap is None:
            self.pointer_filter.update(None, now)
            return HandInput(captured_at=now)
        tip = self.pointer_filter.update((marks[8].x, marks[8].y), now)
        self.previous, self.contact = [], None
        hint = ""
        if not center:
            if self.air_pinch.folded:
                hint = "Straighten your index slightly"
            elif not self.air_pinch.wide:
                hint = "Separate thumb and index first"
        ink_tip = None
        if center and not self.air_pinch.open_count:
            ink_tip = ((marks[4].x + marks[8].x) / 2, (marks[4].y + marks[8].y) / 2)
        return HandInput(pointer=tip, pinches=(center,) if center else (), ink_tip=ink_tip, camera_aspect=aspect,
                         volume_y=marks[9].y if not center and volume_pose(marks) else None,
                         pinch_gap=gap, folded=self.air_pinch.folded, pinch_hint=hint, captured_at=now)

    def update(self, hands, now=None):
        now = time.monotonic() if now is None else now
        pinches = []
        pointer = None
        aiming = []
        for marks in hands:
            wrist, thumb, index, middle = (marks[i] for i in (0, 4, 8, 9))
            palm = math.hypot(wrist.x - middle.x, wrist.y - middle.y)
            pointer = index.x, index.y
            if palm > 0 and math.hypot(thumb.x - index.x, thumb.y - index.y) < 0.33 * palm:
                pinches.append(((thumb.x + index.x) / 2, (thumb.y + index.y) / 2))
            elif self.split_selection and palm > 0 and _open_palm(marks):
                aiming.append(pointer)
        # Widget-only: the open hand aims, the opposite pinch selects once.
        # Keep both hands independent of detector ordering and 3D controls.
        if self.split_selection:
            if not pinches:
                self.split_latched = False
            if len(hands) == 2 and len(aiming) == 1:
                self.previous, self.contact, self._palm_start = [], None, None
                if not pinches:
                    self.split_started = None
                elif self.split_started is None:
                    self.split_started = now
                select = (not self.split_latched and self.split_started is not None
                          and now - self.split_started >= .12)
                self.split_latched |= select
                return HandInput(pointer=self.pointer_filter.update(aiming[0], now), select=select)
            self.split_started = None
            if self.split_latched:
                return HandInput()
        previous, self.previous = self.previous, pinches
        swipe = self._palm_swipe(hands, pinches, now) if self.navigation else (0, 0)
        if len(hands) != 1:
            pointer = None
            self.contact = None
        pointer = self.pointer_filter.update(pointer, now)
        self.pointer = pointer
        if len(pinches) == 2 and len(previous) == 2:
            width, old_width = math.dist(*pinches), math.dist(*previous)
            factor = width / old_width if old_width > 0.05 else 1.0
            dx = sum(point[0] for point in pinches) - sum(point[0] for point in previous)
            dy = sum(point[1] for point in pinches) - sum(point[1] for point in previous)
            factor = 1.0 if abs(factor - 1) < 0.015 else factor ** 0.8
            return HandInput(pan=(dx / 2 if abs(dx) > 0.003 else 0, dy / 2 if abs(dy) > 0.003 else 0),
                             zoom=min(1.12, max(0.89, factor)), pinches=tuple(pinches))
        if len(pinches) == 1:
            if len(previous) != 1 or self.contact is None:
                if len(hands) == 1:
                    self.contact, self.started, self.moved, self.held = pinches[0], now, False, False
                return HandInput(pointer=pointer, pinches=tuple(pinches))
            self.moved = self.moved or math.dist(self.contact, pinches[0]) > 0.03
            if not self.moved:
                hold = not self.held and now - self.started >= 0.9
                self.held = self.held or hold
                return HandInput(pointer=pointer, pinches=tuple(pinches), hold=hold)
            dx = (pinches[0][0] - previous[0][0]) * -180
            dy = (pinches[0][1] - previous[0][1]) * 120
            return HandInput(rotate=(min(8, max(-8, dx)), min(8, max(-8, dy))),
                             pointer=pointer, pinches=tuple(pinches))
        selection = self.contact
        self.contact = None
        if pointer and not pinches and selection and not self.moved and 0.06 < now - self.started < 0.65:
            return HandInput(pointer=selection, select=True)
        volume = hands[0][9].y if pointer and volume_pose(hands[0]) else None
        return HandInput(pointer=pointer, swipe=swipe, volume_y=volume)


def _open_camera(cv2, index, stop):
    # Avoid long Media Foundation startup on Windows. Explicit secondary camera
    # indices use the existing backend because device ordering can differ.
    if sys.platform == "win32" and index == 0 and hasattr(cv2, "CAP_DSHOW"):
        candidate = None
        try:
            candidate = cv2.VideoCapture(index, cv2.CAP_DSHOW)
            if candidate.isOpened() and not stop.is_set() and candidate.grab():
                return candidate
        except cv2.error:
            pass
        if candidate is not None:
            candidate.release()
    return None if stop.is_set() else cv2.VideoCapture(index)


class GestureCamera(QThread):
    _ready = pyqtSignal()
    movement = pyqtSignal(object)
    status = pyqtSignal(str)
    preview = pyqtSignal(QImage)

    def __init__(self, camera_index, parent=None):
        super().__init__(parent)
        self.stop_event = threading.Event()
        self.camera_index = camera_index
        self.preview_enabled = False
        self.navigation_enabled = False
        self.split_selection = False
        self.continuous = False
        self.air_threshold = None
        self.holo_screen = False
        self.head_tracking = False
        self._lock = threading.Lock()
        self._pending = None
        self._delivered_state = None
        self._ready.connect(self._deliver, Qt.ConnectionType.QueuedConnection)
        self._raw = None

    def frame(self):
        return self._raw

    def _state(self, movement):
        hand = movement.hand if self.holo_screen else movement
        return hand.pointer is not None, len(hand.pinches)

    def _post(self, movement, preview):
        # A busy GUI must never replay a queue of old pointers and camera images.
        with self._lock:
            pending = self._pending
            if pending is not None:
                old = pending[0].hand if self.holo_screen else pending[0]
                hand = movement.hand if self.holo_screen else movement
                # A skipped loss or pinch transition invalidates any pending click.
                # Coalescing repeated positions within one gesture is safe.
                if old.interrupted or self._state(pending[0]) not in (
                    self._delivered_state, self._state(movement)
                ):
                    hand = replace(hand, interrupted=True)
                    movement = replace(movement, hand=hand) if self.holo_screen else hand
            self._pending = movement, preview
        if pending is None:
            self._ready.emit()

    def _deliver(self):
        with self._lock:
            movement, preview = self._pending
            self._delivered_state = self._state(movement)
            self._pending = None
        if self.stop_event.is_set():
            return
        if preview is not None and self.preview_enabled:
            self.preview.emit(preview)
        self.movement.emit(movement)

    def run(self):
        cap = None
        try:
            import cv2
            import mediapipe as mp

            vision = mp.tasks.vision
            options = vision.HandLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(ASSET_DIR / "hand_landmarker.task")),
                running_mode=vision.RunningMode.VIDEO, num_hands=2,
            )
            if self.stop_event.is_set():
                return
            cap = _open_camera(cv2, self.camera_index, self.stop_event)
            if cap is None or self.stop_event.is_set():
                return
            if not cap.isOpened():
                self.status.emit("Camera unavailable. Check camera access and close other camera apps.")
                return
            with vision.HandLandmarker.create_from_options(options) as detector:
                self.status.emit(CAMERA_CONTROLS)
                tracker = GestureTracker(navigation=self.navigation_enabled, split_selection=self.split_selection)
                if self.holo_screen:
                    from core.holo_input import HoloTracker
                    tracker = HoloTracker()
                last = None
                misses = fast_frames = 0
                tracking_width = 384
                while not self.stop_event.wait(.005 if self.air_threshold is not None else .035):
                    ok, frame = cap.read()
                    if not ok:
                        misses += 1
                        if misses >= 5:
                            self.status.emit("Camera opened but delivered no frames.")
                            break
                        continue
                    misses = 0
                    captured_at = time.monotonic()
                    aspect = frame.shape[1] / frame.shape[0]
                    preview = None
                    if self.holo_screen and self.preview_enabled:
                        # Keep the native camera detail while bounding the cost of tracking.
                        video = frame
                        if frame.shape[1] > 1280:
                            video = cv2.resize(frame, (1280, round(1280 / aspect)))
                        video = cv2.flip(video, 1)
                        preview = QImage(video.data, video.shape[1], video.shape[0], video.strides[0],
                                         QImage.Format.Format_BGR888).copy()
                    if self.air_threshold is not None:
                        # Preserve fingertip geometry on widescreen webcams.
                        if frame.shape[1] > tracking_width:
                            frame = cv2.resize(frame, (tracking_width, max(1, round(tracking_width / aspect))))
                    else:
                        frame = cv2.resize(frame, (480, 360))
                        self._raw = frame
                    if self.air_threshold is not None:
                        # At webcam resolution a single copy avoids waking the
                        # OpenCV thread pool twice for each small inference frame.
                        pixels = np.ascontiguousarray(frame[:, ::-1, ::-1])
                    else:
                        pixels = cv2.cvtColor(cv2.flip(frame, 1), cv2.COLOR_BGR2RGB)
                    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=pixels)
                    result = detector.detect_for_video(image, int(captured_at * 1000))
                    if self.air_threshold is not None:
                        # Restore fine detail when inference can sustain it.
                        delay = time.monotonic() - captured_at
                        fast_frames = fast_frames + 1 if delay < .045 else 0
                        if delay > .09:
                            tracking_width = 384
                        elif fast_frames >= 12:
                            tracking_width = 640
                    if self.holo_screen:
                        movement = tracker.sample(result.hand_landmarks, self.air_threshold, aspect,
                                                  pixels, self.head_tracking, captured_at, preview)
                    elif self.air_threshold is not None:
                        movement = tracker.air_input(result.hand_landmarks, self.air_threshold, aspect, captured_at)
                    else:
                        movement = tracker.update(result.hand_landmarks)
                    if self.preview_enabled and not self.holo_screen:
                        for hand in result.hand_landmarks:
                            for point in hand:
                                cv2.circle(pixels, (round(point.x * pixels.shape[1]), round(point.y * pixels.shape[0])),
                                           3, (112, 255, 203), -1)
                        preview = QImage(pixels.data, pixels.shape[1], pixels.shape[0], pixels.strides[0],
                                         QImage.Format.Format_RGB888).copy()
                    if self.air_threshold is not None:
                        self._post(movement, None if self.holo_screen else preview)
                    else:
                        if preview is not None:
                            self.preview.emit(preview)
                        if (self.continuous or movement != last or movement.rotate != (0, 0)
                                or movement.pan != (0, 0) or movement.zoom != 1):
                            self.movement.emit(movement)
                        last = movement
        except Exception as exc:
            self.status.emit(f"Hand tracking unavailable ({type(exc).__name__}).")
        finally:
            self._raw = None
            if cap is not None:
                cap.release()


class OrbitCanvas(QWidget):
    def __init__(self, orientation=(35.0, 28.0)):
        super().__init__()
        self.setMinimumSize(230, 185)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.orientation = orientation
        self._press = None
        self._drag = None
        self._panning = False
        self._moved = False
        self.pointer = None
        self.reset_view()

    def reset_view(self):
        self.lon, self.lat = self.orientation
        self.zoom = 1.0
        self.pan_x = self.pan_y = 0.0
        self.update()

    def move_view(self, dx, dy, factor=1.0, pan_x=0, pan_y=0):
        self.lon = (self.lon + dx / self.zoom + 180) % 360 - 180
        self.lat = min(89.9, max(-89.9, self.lat + dy / self.zoom))
        self.zoom = min(8.0, max(0.45, self.zoom * factor))
        self.pan_x = min(self.width() * 1.5, max(-self.width() * 1.5, self.pan_x + pan_x))
        self.pan_y = min(self.height() * 1.5, max(-self.height() * 1.5, self.pan_y + pan_y))
        self.update()

    def center_pixel(self):
        return QPointF(self.width() / 2 + self.pan_x, self.height() / 2 + self.pan_y)

    def projection(self):
        lon, lat = np.deg2rad([self.lon, self.lat])
        sn, cs, sl, cl = np.sin(lon), np.cos(lon), np.sin(lat), np.cos(lat)
        return np.array([[-sn, -sl * cs, cl * cs], [cs, -sl * sn, cl * sn], [0, cl, sl]])

    def hand_motion(self, motion):
        self.move_view(*motion.rotate, motion.zoom,
                       motion.pan[0] * self.width(), motion.pan[1] * self.height())
        self.pointer = None if motion.pointer is None else QPointF(
            motion.pointer[0] * self.width(), motion.pointer[1] * self.height()
        )
        self.inspect_at(self.pointer, select=motion.select)
        self.update()

    def draw_pointer(self, painter):
        if self.pointer is not None:
            painter.setPen(QPen(QColor("#fff08a"), 1.7))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(self.pointer, 9, 9)

    def inspect_at(self, point, *, select=False, tooltip=False):
        """Optional hit test implemented by a particular viewport."""

    def mousePressEvent(self, event):
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton):
            self._drag = self._press = event.position()
            self._panning = (event.button() != Qt.MouseButton.LeftButton or
                             bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier))
            self._moved = False
            self.setFocus()

    def mouseMoveEvent(self, event):
        current = event.position()
        if self._drag is None:
            self.inspect_at(current, tooltip=True)
            return
        self._moved = self._moved or (current - self._press).manhattanLength() > 3
        if not self._moved:
            return
        delta = current - self._drag
        self._drag = current
        if self._panning:
            self.move_view(0, 0, pan_x=delta.x(), pan_y=delta.y())
        else:
            self.move_view(-delta.x() * 0.45, delta.y() * 0.45)

    def mouseReleaseEvent(self, event):
        if self._drag is not None and not self._panning and not self._moved:
            self.inspect_at(event.position(), select=True)
        self._press = self._drag = None

    def leaveEvent(self, event):
        if self._drag is None:
            self.inspect_at(None)

    def wheelEvent(self, event):
        self.move_view(0, 0, 1.18 ** (event.angleDelta().y() / 120))

    def keyPressEvent(self, event):
        left, right, up, down = Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down
        direction = {left: (-1, 0), right: (1, 0), up: (0, 1), down: (0, -1)}.get(event.key())
        if direction:
            x, y = direction
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self.move_view(0, 0, pan_x=x * 20, pan_y=-y * 20)
            else:
                self.move_view(x * 7, y * 7)
        elif event.key() in {Qt.Key.Key_Plus, Qt.Key.Key_Equal, Qt.Key.Key_Minus}:
            self.move_view(0, 0, 1.16 if event.key() != Qt.Key.Key_Minus else 1 / 1.16)
        elif event.key() == Qt.Key.Key_Home:
            self.reset_view()
        else:
            super().keyPressEvent(event)


class ViewportPanel(QWidget):
    """Controls and camera ownership shared by the embedded 3D views."""

    def __init__(self, camera_index, parent=None, *, camera_ready=None):
        super().__init__(parent)
        self.setFont(QFont("Segoe UI", 10))
        self.setObjectName("sceneViewport")
        self.camera_ready = camera_ready
        self.setStyleSheet("""
            QWidget#sceneViewport { background: #09121e; }
            QLabel { color: #d3e0eb; }
            QPushButton, QLineEdit, QListWidget { color: #edf5fb; background: #142538;
                padding: 5px; border: 1px solid #37526b; border-radius: 4px; }
            QPushButton:hover { border-color: #80d8c4; }
            QListWidget::item { padding: 6px 4px; }
            QListWidget::item:selected { background: #245b64; color: white; }
            QScrollBar:vertical { background: #142538; width: 8px; margin: 0; }
            QScrollBar::handle:vertical { background: #547187; border-radius: 3px; min-height: 16px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        """)
        try:
            self.camera_index = max(0, int(camera_index))
        except (TypeError, ValueError):
            self.camera_index = 0
        self.worker = None
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(10, 8, 10, 8)
        self.outer.setSpacing(7)
        self.toolbar = QHBoxLayout()
        self.outer.addLayout(self.toolbar)
        self.camera_button = QPushButton("Enable hand controls")
        self.camera_button.clicked.connect(self.toggle_camera)
        self.reset_button = QPushButton("Reset view")
        self.status = QLabel(CONTROLS)
        self.status.setWordWrap(True)
        self.camera_preview = QLabel()
        self.camera_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.camera_preview.hide()

    def finish(self):
        self.toolbar.addWidget(self.reset_button)
        self.toolbar.addWidget(self.camera_button)
        self.outer.addWidget(self.status)
        self.reset_button.clicked.connect(self.canvas.reset_view)

    def toggle_camera(self):
        if self.worker is not None:
            self.stop_camera()
            return
        if self.camera_ready and not self.camera_ready(self):
            self.status.setText("The camera is switching views. Try hand controls again in a moment.")
            return
        self.worker = GestureCamera(self.camera_index, self)
        self.worker.movement.connect(self._on_hand_motion)
        self.worker.status.connect(self._on_camera_status)
        self.worker.preview.connect(self._preview_frame)
        self.worker.preview_enabled = self.camera_preview.isVisible()
        self.worker.finished.connect(self._camera_finished)
        self.camera_button.setText("Disable hand controls")
        self.status.setText("Starting camera…")
        self.worker.start()

    def _preview_frame(self, image):
        if self.camera_preview.isVisible():
            self.camera_preview.setPixmap(QPixmap.fromImage(image).scaled(
                self.camera_preview.size(), Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))

    def show_camera_preview(self, enabled):
        self.camera_preview.setVisible(enabled)
        if not enabled:
            self.camera_preview.clear()
        if self.worker is not None:
            self.worker.preview_enabled = enabled
        elif enabled:
            self.toggle_camera()

    def _on_hand_motion(self, motion):
        if self.worker and not self.worker.stop_event.is_set() and self.isVisible():
            self.canvas.hand_motion(motion)

    def _on_camera_status(self, message):
        if self.worker and not self.worker.stop_event.is_set():
            self.status.setText(message)

    def stop_camera(self):
        if self.worker is not None and not self.worker.stop_event.is_set():
            self.worker.stop_event.set()
            self.camera_button.setEnabled(False)
            self.canvas.hand_motion(HandInput())
            self.status.setText(CONTROLS)

    def _camera_finished(self):
        worker, self.worker = self.worker, None
        if worker:
            worker.deleteLater()
        self.camera_button.setText("Enable hand controls")
        self.camera_button.setEnabled(True)

    def hideEvent(self, event):
        self.stop_camera()
        super().hideEvent(event)

    def shutdown(self):
        self.stop_camera()
        if self.worker is not None:
            self.worker.wait(3000)
