"""Air Mouse training panel. Practice events never enter the system input queue."""

from __future__ import annotations

import time

from PyQt6.QtCore import QPointF, QRectF, QSettings, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from core.air_pinch import Calibration, MousePress


class PointerMap(QWidget):
    """Project the desktop layout and hand position without screen capture."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(94)
        self.desktop = None
        self.point = None
        self.held = False
        self.pulse = 0.0
        self.trail = []

    def show_position(self, point, held=False):
        self.point = point
        self.held = held
        if held and point:
            self.trail = (self.trail + [point])[-22:]
        else:
            self.trail = []
        self.update()

    def flash(self):
        self.pulse = time.monotonic() + 0.27
        self.update()
        QTimer.singleShot(280, self.update)

    def paintEvent(self, event):
        paint = QPainter(self)
        paint.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint.setPen(Qt.PenStyle.NoPen)
        paint.setBrush(QColor("#061218"))
        paint.drawRoundedRect(QRectF(self.rect()), 9, 9)
        if not self.desktop:
            paint.setPen(QColor("#8aa6b0"))
            paint.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Waiting for camera")
            return
        left, top, right, bottom = self.desktop.bounds
        scale = min((self.width() - 22) / (right - left), (self.height() - 18) / (bottom - top))
        ox = (self.width() - (right - left) * scale) / 2
        oy = (self.height() - (bottom - top) * scale) / 2

        def project(x, y):
            return QPointF(ox + (x - left) * scale, oy + (y - top) * scale)

        for monitor in self.desktop.monitors:
            l, t, r, b = monitor.bounds
            rect = QRectF(project(l, t), project(r, b)).adjusted(2, 1, -2, -1)
            active = self.point is not None and l <= self.point[0] < r and t <= self.point[1] < b
            paint.setBrush(QColor("#103438" if active else "#0d222b"))
            paint.setPen(QPen(QColor("#45b6ab" if active else "#31515e"), 1))
            paint.drawRoundedRect(rect, 4, 4)
            paint.setPen(QPen(QColor("#264952" if active else "#19363f"), 1))
            for i in range(1, 5):
                x = rect.x() + rect.width() * i / 5
                paint.drawLine(QPointF(x, rect.top() + 2), QPointF(x, rect.bottom() - 2))
            for i in range(1, 3):
                y = rect.y() + rect.height() * i / 3
                paint.drawLine(QPointF(rect.left() + 2, y), QPointF(rect.right() - 2, y))
        if self.point:
            spot = project(*self.point)
            paint.setPen(QPen(QColor("#6fd7d2"), 2))
            for a, b in zip(self.trail, self.trail[1:]):
                paint.drawLine(project(*a), project(*b))
            color = QColor("#ffc469" if self.held else "#67ffe0")
            paint.setPen(QPen(color, 1.6))
            paint.setBrush(Qt.BrushStyle.NoBrush)
            radius = 13 if self.pulse > time.monotonic() else 7
            paint.drawEllipse(spot, radius, radius)
            paint.setBrush(color)
            paint.drawEllipse(spot, 2.5, 2.5)


class AirPanel(QWidget):
    """Local numeric sensitivity per camera. No images or landmark history on disk."""

    def __init__(self, controller, camera_id):
        super().__init__()
        self.owner = controller
        self.settings = QSettings("MARK LV", "AirMouse")
        self.key = f"camera-{camera_id}/sensitivity"
        self.calibration = None
        self.count = 0
        self.simulator = MousePress(send=self._simulate)
        self.setStyleSheet("""
            QLabel {font:13px 'Segoe UI'; color:#aec8d0}
            QLabel#heading {font:600 19px 'Segoe UI';color:#f1fcff}
            QLabel#state {font:600 15px 'Segoe UI';color:#73f5d5}
            QLabel#small {font:600 11px 'Segoe UI';color:#90b8c7}
            QPushButton {font:600 13px 'Segoe UI';color:#cdf2f5;background:#102730;
                border:1px solid #254852;border-radius:7px;min-height:32px;padding:0 10px}
            QPushButton:hover {border-color:#64e3d2}
            QPushButton:checked {background:#173f40;border:1px solid #66d7bf;color:#90ffe6}
            QPushButton:disabled {background:#12232b;border-color:#25414b;color:#829eab}
            QCheckBox {color:#dae6eb;font:13px 'Segoe UI';spacing:8px}
            QCheckBox::indicator {width:16px;height:16px;background:#102730;border:1px solid #496c78;border-radius:4px}
            QCheckBox::indicator:checked {background:#64ebd1;border:3px solid #245751;width:12px;height:12px}
            QProgressBar {background:#183841;border:0;border-radius:3px;max-height:6px}
            QProgressBar::chunk {background:#5de4c5;border-radius:3px}
            QSlider::groove:horizontal {height:4px;background:#244653;border-radius:2px}
            QSlider::sub-page:horizontal {background:#419f99;border-radius:2px}
            QSlider::handle:horizontal {background:#86f4dc;width:14px;margin:-5px 0;border-radius:7px}
        """)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(9)
        header = QHBoxLayout()
        box.addLayout(header)
        heading = QLabel("Air Mouse")
        heading.setObjectName("heading")
        header.addWidget(heading, 1)
        controller.scope.setObjectName("small")
        header.addWidget(controller.scope)
        self.map = PointerMap()
        box.addWidget(self.map)
        controller.mode.setObjectName("state")
        controller.mode.setWordWrap(True)
        box.addWidget(controller.mode)
        controller.text.setMinimumHeight(40)
        box.addWidget(controller.text)
        self.meter = QProgressBar()
        self.meter.setTextVisible(False)
        self.meter.setRange(0, 100)
        self.meter.setValue(0)
        box.addWidget(self.meter)
        row = QHBoxLayout()
        box.addLayout(row)
        self.sensitivity = QLabel()
        self.sensitivity.setObjectName("small")
        row.addWidget(self.sensitivity)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(20, 66)
        self.slider.setToolTip("Slide right for easier clicks, left for fewer accidental taps")
        row.addWidget(self.slider, 1)
        try:
            saved = int(self.settings.value(self.key, 40))
        except (ValueError, TypeError):
            saved = 40
        self.slider.setValue(saved if 20 <= saved <= 66 else 40)
        # Setting the minimum (20) may not emit valueChanged on a new slider.
        self._threshold(self.slider.value())
        self.slider.valueChanged.connect(self._threshold)
        self.slider.valueChanged.connect(self._save_manual)
        self.slider.sliderReleased.connect(self.save)
        buttons = QHBoxLayout()
        box.addLayout(buttons)
        self.calibrate = QPushButton("Calibrate")
        self.calibrate.clicked.connect(self.toggle_calibration)
        self.practice = QPushButton("Practice")
        self.practice.setCheckable(True)
        self.practice.toggled.connect(self._switch)
        buttons.addWidget(self.calibrate)
        buttons.addWidget(self.practice)
        whiteboard = QPushButton("Whiteboard")
        whiteboard.clicked.connect(controller.open_board)
        buttons.addWidget(whiteboard)
        self.whole = QCheckBox("Grab windows from anywhere")
        self.whole.toggled.connect(controller._switch_mode)
        box.addWidget(self.whole)
        self.test = QPushButton("Test click or hold here")
        self.test.pressed.connect(lambda: self.test.setText("Button down · open to release"))
        self.test.released.connect(lambda: self.test.setText("Released"))
        self.test.clicked.connect(controller._practice_click)
        box.addWidget(self.test)
        self.guide = QLabel()
        self.guide.setWordWrap(True)
        self.guide.setMinimumHeight(53)
        self.guide.setStyleSheet("background:#102832;border-radius:7px;padding:6px 10px;color:#a9d5de")
        self.guide.hide()
        box.addWidget(self.guide)

    def _threshold(self, n):
        self.owner.worker.air_threshold = n / 100
        self.sensitivity.setText(f"SENSITIVITY   {n}")

    def _save_manual(self, value):
        if self.slider.isEnabled() and not self.slider.isSliderDown():
            self.save()

    def save(self):
        self.settings.setValue(self.key, self.slider.value())
        self.settings.sync()
        if self.settings.status() != QSettings.Status.NoError:
            self.owner.text.setText("Sensitivity updated for this session only.")

    def _simulate(self, down):
        self.map.show_position(self.map.point, down)
        if down:
            self.map.flash()

    def _switch(self, practice):
        self.owner._cancel_input()
        self.simulator.reset()
        self.map.show_position(None)
        self.calibration = None
        self.meter.setValue(0)
        self.slider.setEnabled(True)
        self.practice.setEnabled(True)
        self.calibrate.setText("Calibrate")
        self.test.setVisible(not practice)
        self.whole.setVisible(not practice)
        self.guide.setVisible(practice)
        self.practice.setText("Go live" if practice else "Practice")
        if practice:
            self.count = 0
            self.feedback_until = 0
            self.owner.mode.setText("Practice  /  Input paused")
            self.owner.text.setText("Try a tap or drag on the map. Your real mouse stays in place.")
            self.guide.setText("Hold a pinch until the dot turns gold. Move your palm, then open to drop.")
        else:
            self.owner._switch_mode()
            self.owner.mode.setText("Live  /  Show an open hand")

    def toggle_calibration(self):
        if self.calibration:
            self._switch(True)
            return
        self.practice.setChecked(True)
        self.simulator.reset()
        self.calibration = Calibration()
        self.calibrate.setText("Cancel")
        self.practice.setText("Input paused")
        self.practice.setEnabled(False)
        self.slider.setEnabled(False)
        self.guide.setText("Keep one hand in view. Hold each pose until the bar fills. No video is saved.")
        self.owner.mode.setText("Calibration  /  1 of 3")
        self.owner.text.setText(self.calibration.hint)
        self.meter.setValue(0)

    def set_mode(self, mode):
        if self.calibration:
            self._switch(True)
        if mode == "air_calibrate":
            self.toggle_calibration()
        else:
            self.practice.setChecked(mode == "air_practice")

    def train(self, event, layout, now):
        """Run the same press state machine with a virtual cursor and no device access."""
        if self.calibration:
            cal = self.calibration
            self.map.show_position(layout.point(event.pointer) if event.pointer else None, bool(event.pinches))
            value = cal.feed(None if event.folded else event.pinch_gap, now)
            self.meter.setValue(round(cal.progress * 100))
            if value is not None:
                self.slider.setValue(value)
                self._switch(True)
                self.owner.text.setText("Calibrated. Try a pinch here, then choose Go live to control Windows.")
                self.save()
            else:
                self.owner.mode.setText(f"Calibration  /  {len(cal.poses) + 1} of 3")
                self.owner.text.setText("Straighten your index slightly" if event.folded else cal.hint)
            return
        sim = self.simulator
        if not event.pointer:
            sim.reset()
            self.map.show_position(None)
            state = "Show one hand"
        elif event.pinches:
            action = sim.update(
                now, event.pinches[0], layout, lambda pos: self.map.show_position(pos, sim.down)
            )
            state = {
                "idle": "Open fingers first",
                "holding": "Holding",
                "pinch": "Pinching",
                "drag": "Dragging",
            }[action]
        elif sim.start is not None:
            state = "Dropped" if sim.release(now, self.map.show_position) == "released" else "Clicked"
            self.count += 1
            self.feedback_until = now + 0.55
        else:
            point = layout.point(event.pointer)
            if sim.aim(now, point):
                self.map.show_position(point)
            if event.pinch_hint:
                self.owner.mode.setText(event.pinch_hint)
                return
            if now < self.feedback_until:
                return
            state = "Pointing"
        self.owner.mode.setText(f"Practice  /  {state}   ·   {self.count} complete")
