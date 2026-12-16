"""A separate desktop preview for the next JARVIS dashboard."""
from __future__ import annotations

import re
import sys
from datetime import datetime
from pathlib import Path

import psutil
from PyQt6.QtCore import QSize, Qt, QTimer, QUrl
from PyQt6.QtGui import QActionGroup, QFont, QIcon, QKeySequence, QShortcut
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
from PyQt6.QtMultimediaWidgets import QVideoWidget
from PyQt6.QtPdf import QPdfDocument, QPdfSearchModel
from PyQt6.QtPdfWidgets import QPdfView
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QFileDialog, QFrame,
                             QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                             QMainWindow, QMenu, QPushButton, QSizePolicy, QSlider, QSplitter, QStackedWidget,
                             QVBoxLayout, QWidget)

from core.globe import GlobeCanvas, geography, place_key
from core.scene import SceneCanvas
from core.scene_data import PRESETS, SceneState
from dashboard.preview_audio import PreviewAudio
from dashboard.preview_visual import PHASE, Sparkline, VoiceField, interface_icon

STYLE = """
QWidget { color: #e4ebf0; font-family: 'Segoe UI'; font-size: 13px; }
QMainWindow, QWidget#root { background: #090e16; }
QFrame#header { background: #0d141e; border-bottom: 1px solid #263543; }
QFrame#sidebar { background: #0b111a; border-right: 1px solid #202c39; }
QFrame#stage { background: #101923; border: 1px solid #273541; border-radius: 12px; }
QFrame#context { background: #0d151f; border: 1px solid #202e3c; border-radius: 12px; }
QFrame#statusStrip { background: #0b111a; border-top: 1px solid #263543; }
QFrame#tile { background: #111e29; border: 1px solid #293a48; border-radius: 8px; }
QFrame#divider { background: #263541; border: 0; }
QFrame#commandDock { background: #0b131d; border: 1px solid #2a3b48; border-radius: 9px; }
QFrame#timelineRow { border: 0; border-left: 1px solid #364b58; }
QLabel#wordmark { color: #eff8f9; font-size: 20px; font-weight: 750; }
QLabel#title { color: #f0f5f8; font-size: 29px; font-weight: 700; }
QLabel#panelTitle { color: #eef5f7; font-size: 16px; font-weight: 650; }
QLabel#caption { color: #9cadbc; font-size: 11px; font-weight: 675; }
QLabel#muted { color: #a5b6c3; }
QLabel#large { color: #eff8f8; font-size: 23px; font-weight: 600; }
QLabel#time { color: #d4e0e8; font-family: 'Cascadia Mono', 'Consolas'; font-size: 15px; }
QLabel#badge { color: #abbdc7; background: #16242e; border: 1px solid #2c3d4a;
    border-radius: 6px; padding: 4px 9px; font-size: 11px; font-weight: 650; }
QLabel#phase { color: #77e8da; font-size: 12px; font-weight: 700; }
QPushButton { background: #172531; border: 1px solid #2c414f; border-radius: 7px;
    padding: 8px 12px; color: #e1edf0; font-weight: 550; }
QPushButton:hover { background: #1e3340; border-color: #4f6779; }
QPushButton:pressed { background: #254452; }
QPushButton:focus, QLineEdit:focus { border: 1px solid #75d1c6; }
QPushButton:disabled { color: #758895; border-color: #25343e; background: #111c26; }
QPushButton#nav { text-align: left; padding: 10px 12px; background: transparent;
    border: 1px solid transparent; color: #a8bac8; }
QPushButton#nav:hover, QPushButton#quiet:hover { background: #182632; }
QPushButton#nav:checked { color: #a5f1e6; background: #172f34; border-color: #305053; }
QPushButton#nav:focus { border-color: #75d1c6; }
QPushButton#quiet, QPushButton#shortcut, QPushButton#mic {
    border-color: transparent; background: transparent; color: #b9cbd6; }
QPushButton#quiet:checked { background: #223740; border-color: #395763; color: #b9f8ed; }
QPushButton#quiet:focus, QPushButton#shortcut:focus, QPushButton#mic:focus { border-color: #75d1c6; }
QPushButton#shortcut { background: #121f2b; border-color: #2a3b48; }
QPushButton#shortcut:hover, QPushButton#mic:hover { background: #1f3541; border-color: #3b5966; }
QPushButton#primary { color: #09201e; background: #87e6d7; border-color: #87e6d7; font-weight: 750; }
QPushButton#primary:hover { background: #a8f2e5; }
QPushButton#mic:pressed { color: #dfdbff; border-color: #969dea; background: #303858; }
QLineEdit, QComboBox { background: #0d1822; border: 1px solid #2c3c48; border-radius: 7px;
    padding: 8px 10px; selection-background-color: #28504f; }
QLineEdit#commandInput { border: 1px solid transparent; background: transparent; font-size: 14px; }
QLineEdit#commandInput:focus { border-color: #497677; }
QComboBox QAbstractItemView { background: #182632; color: #e0eef1; selection-background-color: #28504e; }
QMenu { background: #15232d; border: 1px solid #3a515b; padding: 4px; }
QMenu::item { padding: 7px 20px; }
QMenu::item:selected { background: #254741; }
QSlider::groove:horizontal { background: #2d424e; height: 3px; border-radius: 1px; }
QSlider::handle:horizontal { background: #8be7d8; width: 12px; margin: -5px 0; border-radius: 6px; }
QSplitter::handle { background: #314651; width: 5px; }
"""

MODELS = {"CPU": "cpu", "Graphics card": "gpu", "Motherboard": "motherboard", "Circuit board": "pcb",
          "ESP32": "esp32", "System diagram": "system", "Memory": "ram", "SSD": "ssd"}


def label(text="", style="", *, wrap=False):
    widget = QLabel(text)
    widget.setObjectName(style)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(wrap)
    return widget


def panel(name, margins=(16, 14, 16, 14), spacing=11):
    frame = QFrame()
    frame.setObjectName(name)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    return frame, layout


def button(text, handler=None, name="", *, icon=None):
    result = QPushButton(text)
    result.setObjectName(name)
    result.setCursor(Qt.CursorShape.PointingHandCursor)
    if icon:
        result.setIcon(interface_icon(icon, "#142d29" if name == "primary" else "#a7c1ca"))
        result.setIconSize(QSize(17, 17))
    if handler:
        result.clicked.connect(handler)
    return result


def heading(layout, text):
    item = label(text, "caption")
    font = item.font()
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.15)
    item.setFont(font)
    layout.addWidget(item)
    return item


class DashboardPreview(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("JARVIS | Dashboard Preview")
        self.setMinimumSize(1020, 670)
        self.resize(1420, 850)
        self.setStyleSheet(STYLE)
        self.audio = PreviewAudio()
        self._inspector_visible = True
        self._compact_navigation = None
        self.current = "Voice Console"
        self.voice = "alan"
        self._device_load = (0, 0)
        self.entries = []
        self.scene_state = SceneState()
        self.globe = None
        self.model = None
        self.pdf = None
        self.pdf_view = None
        self.pdf_search = None
        self.pdf_controls = None
        self.video = None
        self.video_widget = None
        self.audio_output = None
        self.deck = None

        root = QWidget(objectName="root")
        frame = QVBoxLayout(root)
        frame.setContentsMargins(0, 0, 0, 0)
        frame.setSpacing(0)
        self.setCentralWidget(root)
        frame.addWidget(self._header())
        workspace = QHBoxLayout()
        workspace.setContentsMargins(0, 0, 16, 0)
        workspace.setSpacing(14)
        self.sidebar = self._sidebar()
        workspace.addWidget(self.sidebar)
        middle = QVBoxLayout()
        middle.setContentsMargins(0, 15, 0, 15)
        middle.addWidget(self._stage(), 1)
        workspace.addLayout(middle, 1)
        self.context = self._context()
        inspector = QVBoxLayout()
        inspector.setContentsMargins(0, 15, 0, 15)
        inspector.addWidget(self.context, 1)
        workspace.addLayout(inspector)
        frame.addLayout(workspace, 1)
        frame.addWidget(self._status())

        self.audio.phase.connect(self._set_phase)
        self.audio.level.connect(self._set_level)
        self.audio.words.connect(self.submit)
        self.audio.error.connect(self._notice)
        self.voice_delay = QTimer(self, interval=350, singleShot=True)
        self.voice_delay.timeout.connect(self._test_sample)
        QShortcut(QKeySequence("Esc"), self, activated=self.stop_voice)
        QShortcut(QKeySequence("Ctrl+L"), self, activated=self.command.setFocus)
        QShortcut(QKeySequence("F11"), self, activated=self._toggle_fullscreen)
        QShortcut(QKeySequence("Ctrl+I"), self, activated=self.inspector_button.click)
        self.timer = QTimer(self, interval=1500)
        self.timer.timeout.connect(self._telemetry)
        self.timer.start()
        self._telemetry()
        self._log("Preview opened", "JARVIS")

    def _header(self):
        shell = QFrame(objectName="header")
        line = QHBoxLayout(shell)
        line.setContentsMargins(20, 13, 20, 13)
        line.setSpacing(12)
        mark = QLabel()
        mark.setPixmap(interface_icon("brand", "#83e7d8").pixmap(QSize(30, 30)))
        line.addWidget(mark)
        wordmark = label("JARVIS", "wordmark")
        font = wordmark.font()
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2.7)
        wordmark.setFont(font)
        line.addWidget(wordmark)
        line.addWidget(label("Preview", "badge"))
        line.addStretch()
        self.clock = label(style="time")
        self.clock.setMinimumWidth(65)
        self.clock.setAlignment(Qt.AlignmentFlag.AlignCenter)
        line.addWidget(self.clock)
        self.inspector_button = button("Inspector", self._toggle_inspector, "quiet", icon="inspector")
        self.inspector_button.setCheckable(True)
        self.inspector_button.setChecked(True)
        self.inspector_button.setToolTip("Show or hide the inspector (Ctrl+I)")
        line.addWidget(self.inspector_button)
        self.focus_button = button("Focus view", name="quiet", icon="focus")
        self.focus_button.setCheckable(True)
        self.focus_button.toggled.connect(self._focus_mode)
        line.addWidget(self.focus_button)
        self.audio_menu_button = button("Audio", name="quiet", icon="sound")
        self.audio_menu_button.hide()
        line.addWidget(self.audio_menu_button)
        line.addWidget(button("Test voice", self.test_voice, icon="sound"))
        return shell

    def _sidebar(self):
        shell, row = panel("sidebar", (11, 24, 11, 16), 6)
        shell.setFixedWidth(168)
        self.workspace_heading = heading(row, "WORKSPACE")
        row.addSpacing(6)
        self.navigation = QButtonGroup(self)
        self.modes = {}
        icons = {"Voice Console": "voice", "Globe": "globe", "3D Models": "model", "Reference": "reference"}
        for name, glyph in icons.items():
            control = button(name, lambda _, selected=name: self.set_view(selected), "nav", icon=glyph)
            control.setCheckable(True)
            control.setAccessibleName(name)
            control.setToolTip(name)
            active, idle = interface_icon(glyph, "#8de8db"), control.icon()
            control.toggled.connect(lambda checked, target=control, on=active, off=idle:
                                    target.setIcon(on if checked else off))
            self.navigation.addButton(control)
            self.modes[name] = control
            row.addWidget(control)
        self.modes[self.current].setChecked(True)
        row.addStretch()
        self.audio_controls, audio = panel("audioControls", (0, 0, 0, 0), 7)
        heading(audio, "AUDIO")
        cues = button("Cues on", name="quiet")
        cues.setCheckable(True)
        cues.setChecked(True)
        cues.toggled.connect(lambda enabled: self._toggle_audio("cues", enabled, cues))
        voice = button("Voice on", name="quiet")
        voice.setCheckable(True)
        voice.setChecked(True)
        voice.toggled.connect(lambda enabled: self._toggle_audio("voice", enabled, voice))
        toggles = QHBoxLayout()
        toggles.setSpacing(2)
        toggles.addWidget(cues)
        toggles.addWidget(voice)
        audio.addLayout(toggles)
        picker = QComboBox()
        picker.setAccessibleName("Local voice")
        picker.addItem("Alan · English", "alan")
        picker.addItem("Cori · English", "cori")
        picker.addItem("Kareem · Arabic", "kareem")
        picker.currentIndexChanged.connect(lambda: setattr(self, "voice", picker.currentData()))
        audio.addWidget(picker)
        row.addWidget(self.audio_controls)
        self._make_audio_menu(cues, voice, picker)
        return shell

    def _make_audio_menu(self, cues, voice, picker):
        menu = QMenu(self.audio_menu_button)
        for name, target in (("Interface cues", cues), ("Spoken replies", voice)):
            action = menu.addAction(name)
            action.setCheckable(True)
            action.triggered.connect(target.setChecked)
            menu.aboutToShow.connect(lambda item=action, control=target: item.setChecked(control.isChecked()))
        menu.addSeparator()
        group = QActionGroup(menu)
        group.setExclusive(True)
        for index in range(picker.count()):
            action = menu.addAction(picker.itemText(index))
            action.setCheckable(True)
            group.addAction(action)
            action.triggered.connect(lambda _, selected=index: picker.setCurrentIndex(selected))
            menu.aboutToShow.connect(lambda item=action, selected=index: item.setChecked(picker.currentIndex() == selected))
        self.audio_menu_button.setMenu(menu)

    def _stage(self):
        shell, column = panel("stage", (18, 15, 18, 15), 13)
        title = QHBoxLayout()
        self.view_title = label("Voice console", "title")
        title.addWidget(self.view_title, 1)
        title.addStretch()
        self.view_detail = label("Local voice", "badge")
        title.addWidget(self.view_detail)
        column.addLayout(title)
        self.deck = QSplitter(Qt.Orientation.Horizontal)
        self.deck.setChildrenCollapsible(False)
        self.views = QStackedWidget()
        self.hero = VoiceField()
        self.views.addWidget(self.hero)
        self.deck.addWidget(self.views)
        self.reference_dock, inner = panel("tile", (9, 8, 9, 9), 7)
        self.reference_dock.setMinimumWidth(220)
        dock_heading = QHBoxLayout()
        self.reference_name = label("Reference", "panelTitle")
        self.reference_name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        dock_heading.addWidget(self.reference_name, 1)
        dock_heading.addWidget(button("Close", self._close_reference, "quiet"))
        inner.addLayout(dock_heading)
        self.media = QStackedWidget()
        inner.addWidget(self.media, 1)
        self.reference_bottom = inner
        self.deck.addWidget(self.reference_dock)
        self.reference_dock.hide()
        column.addWidget(self.deck, 1)

        self.quick_actions = QWidget()
        shortcuts = QHBoxLayout(self.quick_actions)
        shortcuts.setContentsMargins(0, 0, 0, 0)
        shortcuts.setSpacing(7)
        for title, command, glyph in (("CPU cutaway", "Show me a CPU", "model"),
                                     ("London", "Show me a map of London", "globe"),
                                     ("System status", "Check the system", "health")):
            shortcuts.addWidget(button(title, lambda _, value=command: self.submit(value), "shortcut", icon=glyph))
        shortcuts.addStretch()
        column.addWidget(self.quick_actions)
        self.view_hint = label(style="muted", wrap=True)
        self.view_hint.hide()
        column.addWidget(self.view_hint)
        dock = QFrame(objectName="commandDock")
        prompt = QHBoxLayout(dock)
        prompt.setContentsMargins(6, 5, 5, 5)
        prompt.setSpacing(6)
        self.command = QLineEdit(placeholderText="Ask JARVIS…", objectName="commandInput")
        self.command.setAccessibleName("JARVIS command")
        self.command.setMinimumHeight(38)
        self.command.returnPressed.connect(self._submit_line)
        prompt.addWidget(self.command, 1)
        self.mic = button("Hold to talk", name="mic", icon="mic")
        self.mic.setAccessibleDescription("Keep pressed while you speak, then release to submit")
        self.mic.pressed.connect(self.audio.record)
        self.mic.released.connect(self.audio.release)
        prompt.addWidget(self.mic)
        send = button("Run", self._submit_line, "primary", icon="run")
        send.setToolTip("Run command (Enter)")
        prompt.addWidget(send)
        column.addWidget(dock)
        return shell

    def _context(self):
        shell, column = panel("context", (16, 16, 16, 14), 12)
        shell.setFixedWidth(280)
        column.addWidget(label("Inspector", "panelTitle"))
        column.addWidget(self._divider())
        heading(column, "SYSTEM")
        grid = QGridLayout()
        grid.setSpacing(8)
        self.meters = {}
        for index, title in enumerate(("CPU", "Memory")):
            tile, layout = panel("tile", (10, 7, 10, 6), 2)
            layout.addWidget(label(title, "muted"))
            reading = label("—", "large")
            layout.addWidget(reading)
            graph = Sparkline()
            layout.addWidget(graph)
            self.meters[title] = reading, graph
            grid.addWidget(tile, 0, index)
        column.addLayout(grid)
        column.addWidget(self._divider())
        heading(column, "IN VIEW")
        card, details = panel("panelContext", (0, 0, 0, 4), 4)
        self.context_title = label("Voice console", "panelTitle", wrap=True)
        self.context_text = label("Hold the microphone button while you speak.", "muted", wrap=True)
        details.addWidget(self.context_title)
        details.addWidget(self.context_text)
        column.addWidget(card)
        column.addWidget(self._divider())
        heading(column, "ACTIVITY")
        self.log_box = QVBoxLayout()
        self.log_box.setSpacing(7)
        column.addLayout(self.log_box)
        column.addStretch()
        self.corner = VoiceField(compact=True)
        self.corner.setMaximumHeight(123)
        column.addWidget(self.corner)
        self.corner.hide()
        return shell

    @staticmethod
    def _divider():
        rule = QFrame(objectName="divider")
        rule.setFixedHeight(1)
        return rule

    def _status(self):
        shell = QFrame(objectName="statusStrip")
        line = QHBoxLayout(shell)
        line.setContentsMargins(19, 6, 18, 6)
        line.setSpacing(12)
        self.phase_label = label("●   Ready", "phase")
        self.phase_label.setMinimumWidth(94)
        line.addWidget(self.phase_label)
        self.status_hint = label("Preview runs locally", "muted")
        self.status_hint.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        line.addWidget(self.status_hint, 1)
        stop = button("Stop voice", self.stop_voice, "quiet", icon="stop")
        stop.setToolTip("Stop voice (Esc)")
        line.addWidget(stop)
        return shell

    def _globe_view(self):
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 0, 0, 0)
        self.globe = GlobeCanvas(self._map_detail)
        controls = QHBoxLayout()
        finder = QLineEdit(placeholderText="Find a country or city")
        finder.returnPressed.connect(lambda: self.open_map(finder.text()))
        controls.addWidget(finder, 1)
        controls.addWidget(button("Find", lambda: self.open_map(finder.text()), icon="globe"))
        controls.addWidget(button("Reset view", self.globe.reset_view, "quiet"))
        box.addLayout(controls)
        box.addWidget(self.globe, 1)
        self._globe_page = page
        self.views.addWidget(page)
        self.globe.center(geography()[2]["london"])

    def _model_view(self):
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 0, 0, 0)
        scene, _ = self.scene_state.apply({"preset": "cpu"})
        self.model = SceneCanvas(scene)
        self.model.inspected.connect(self._part_detail)
        self.model.action.connect(self._model_action)
        controls = QHBoxLayout()
        self.model_picker = QComboBox()
        self.model_picker.addItems(MODELS)
        self.model_picker.currentTextChanged.connect(lambda title: self.open_model(MODELS[title]))
        controls.addWidget(self.model_picker)
        self.explode_label = label("Explode", "muted")
        controls.addWidget(self.explode_label)
        self.explode = QSlider(Qt.Orientation.Horizontal)
        self.explode.setRange(0, 100)
        self.explode.setMaximumWidth(150)
        self.explode.valueChanged.connect(self._explode)
        controls.addWidget(self.explode)
        controls.addStretch()
        controls.addWidget(button("Back", lambda: self._model_action("undo", None), "quiet"))
        controls.addWidget(button("Reset view", self.model.reset_view, "quiet"))
        box.addLayout(controls)
        box.addWidget(self.model, 1)
        self._model_page = page
        self.views.addWidget(page)
        self._refresh_model(scene)

    def _library(self):
        page, column = panel("tile", (22, 21, 22, 21), 13)
        column.addWidget(label("Open a file beside your workspace", "panelTitle", wrap=True))
        choices = (
            ("ESP32 schematic", "Use the Espressif reference alongside the DevKitC model.", self._open_example),
            ("Local PDF", "Open a document from this PC.", lambda: self._pick_file("pdf")),
            ("Local video", "Play a clip beside a map or model.", lambda: self._pick_file("video")),
        )
        for name, description, action in choices:
            card, body = panel("commandDock", (12, 9, 12, 9), 4)
            open_button = button(name, action, "nav", icon="reference")
            open_button.setToolTip(description)
            body.addWidget(open_button)
            column.addWidget(card)
        column.addStretch()
        self._library_page = page
        self.views.addWidget(page)

    def set_view(self, name):
        if name == "Globe" and self.globe is None:
            self._globe_view()
        elif name == "3D Models" and self.model is None:
            self._model_view()
        elif name == "Reference" and not hasattr(self, "_library_page"):
            self._library()
        self.current = name
        self.modes[name].setChecked(True)
        page, title, detail, hint = {
            "Voice Console": (self.hero, "Voice console", "Local voice", ""),
            "Globe": (getattr(self, "_globe_page", None), "Globe", "Geography",
                      "Drag to rotate · Scroll to zoom · Click a location to inspect"),
            "3D Models": (getattr(self, "_model_page", None), "3D models", "Model workspace",
                          "Drag to rotate · Scroll to zoom · Double-click a part for detail"),
            "Reference": (getattr(self, "_library_page", None), "Reference library", "PDF and video",
                          "Use the workspace buttons to switch views with your file still open."),
        }[name]
        if self.views.currentWidget() is not page:
            self.views.setCurrentWidget(page)
            self.audio.cue("focus")
        self.corner.setVisible(name != "Voice Console")
        self.view_title.setText(title)
        self.view_detail.setText(detail)
        self.quick_actions.setVisible(not hint)
        self.view_hint.setVisible(bool(hint))
        self.view_hint.setText(hint)
        if name == "3D Models":
            self._part_detail(None)
        elif name == "Globe":
            self.globe._notify()
        elif name == "Reference":
            self._set_context("Reference library", "Open a local file or the included schematic example.")
        else:
            self._set_context("Voice console", "Use Hold to talk or type a command.")

    def _set_context(self, title, detail):
        if hasattr(self, "context_title"):
            self.context_title.setText(title)
            self.context_text.setText(detail)

    def _part_detail(self, part):
        if part:
            self._set_context(part.label, part.detail or part.shape.title())
        elif self.model:
            scene = self.model.scene
            self._set_context(scene.title, scene.description)
        if (self.pdf_search is not None and self.pdf_view.isVisible() and self.model is not None
                and (part is None or self.model.selection == part.id)):
            self.pdf_search.setSearchString(part.reference if part else "")

    def _map_detail(self, detail):
        self._set_context("Location", detail)

    def _refresh_model(self, scene):
        self.model.set_scene(scene, reset=True)
        exploded = any(part.layer for part in scene.parts)
        self.explode.setVisible(exploded)
        self.explode_label.setVisible(exploded)
        self.explode.setValue(round(scene.separated * 100))
        self._part_detail(None)

    def _explode(self, value):
        self.model.exploded = value / 100
        self.model.update()

    def _model_action(self, action, ident):
        if action not in {"drill", "undo"}:
            return
        try:
            scene = self.scene_state.navigate(action, ident=ident)
        except ValueError as exc:
            self._notice(str(exc))
            return
        self._refresh_model(scene)

    def open_model(self, preset):
        self.set_view("3D Models")
        scene, _ = self.scene_state.apply({"preset": preset})
        self.model_picker.blockSignals(True)
        friendly = next((name for name, key in MODELS.items() if key == preset), "")
        if friendly:
            self.model_picker.setCurrentText(friendly)
        self.model_picker.blockSignals(False)
        self._refresh_model(scene)
        return scene.title

    def open_map(self, name):
        self.set_view("Globe")
        place = geography()[2].get(place_key(name.strip()))
        if place:
            self.globe.center(place)
            displayed = place[0]
            self._log(displayed, "Globe")
            return displayed
        self._notice(f"{name.strip()} is outside the preview's offline city index.")
        return None

    def _open_example(self):
        cached = Path(__file__).resolve().parents[1] / "memory" / "references" / "esp32-devkitc-v4.pdf"
        if cached.is_file():
            self.open_model("esp32")
            self.show_reference(cached)
        else:
            self._notice("Open the ESP32 schematic once in your main JARVIS to cache this example.")

    def _pick_file(self, kind):
        patterns = "PDF documents (*.pdf)" if kind == "pdf" else "Video files (*.mp4 *.mkv *.mov *.webm *.avi)"
        name, _ = QFileDialog.getOpenFileName(self, "Open reference", "", patterns)
        if name:
            self.show_reference(Path(name))

    def show_reference(self, path):
        if self.video:
            self.video.stop()
            self.video.setSource(QUrl())
        if self.pdf is not None:
            self.pdf.close()
        if path.suffix.lower() == ".pdf":
            if self.pdf is None:
                self.pdf_view = QPdfView(self.media)
                self.pdf = QPdfDocument(self.pdf_view)
                self.pdf_view.setDocument(self.pdf)
                self.pdf_search = QPdfSearchModel(self.pdf_view)
                self.pdf_search.setDocument(self.pdf)
                self.pdf_view.setSearchModel(self.pdf_search)
                self.pdf_view.setPageMode(QPdfView.PageMode.MultiPage)
                self.pdf_view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
                self.media.addWidget(self.pdf_view)
                self.pdf_controls = QWidget()
                zoom = QHBoxLayout(self.pdf_controls)
                zoom.setContentsMargins(0, 0, 0, 0)
                for name, factor in (("−", 0.8), ("Fit width", 1), ("+", 1.25)):
                    control = button(name, lambda _, scale=factor: self._pdf_zoom(scale), "quiet")
                    control.setAccessibleName({"−": "Zoom out", "+": "Zoom in"}.get(name, name))
                    zoom.addWidget(control)
                self.reference_bottom.addWidget(self.pdf_controls)
            if self.pdf.load(str(path)) != QPdfDocument.Error.None_:
                self._close_reference()
                self._notice("This PDF could not open in the preview.")
                return
            self.media.setCurrentWidget(self.pdf_view)
            self.pdf_controls.show()
            if self.model is not None:
                selected = self.model.parts.get(self.model.selection)
                self.pdf_search.setSearchString(selected.reference if selected else "")
        else:
            if self.video is None:
                self.video_widget = QVideoWidget(self.media)
                self.video = QMediaPlayer(self.video_widget)
                self.audio_output = QAudioOutput(self.video)
                self.audio_output.setVolume(0.35)
                self.video.setAudioOutput(self.audio_output)
                self.video.setVideoOutput(self.video_widget)
                self.video.errorOccurred.connect(lambda: self._notice("This video could not play in the preview."))
                vid, layout = panel("tile", (0, 0, 0, 0))
                layout.addWidget(self.video_widget, 1)
                transport = QHBoxLayout()
                transport.setContentsMargins(5, 0, 5, 5)
                self.play_control = button("Play", self._toggle_video, "quiet")
                transport.addWidget(self.play_control)
                self.seek = QSlider(Qt.Orientation.Horizontal)
                self.seek.setAccessibleName("Video position")
                self.seek.setRange(0, 0)
                self.seek.sliderMoved.connect(self.video.setPosition)
                self.video.durationChanged.connect(lambda duration: self.seek.setRange(0, duration))
                self.video.positionChanged.connect(self._video_position)
                self.video.playbackStateChanged.connect(self._video_state)
                transport.addWidget(self.seek, 1)
                self.video_time = label("0:00", "muted")
                transport.addWidget(self.video_time)
                mute = button("", name="quiet", icon="sound")
                mute.setCheckable(True)
                mute.setAccessibleName("Mute video")
                mute.setToolTip("Mute video")
                mute.toggled.connect(self.audio_output.setMuted)
                transport.addWidget(mute)
                layout.addLayout(transport)
                self._player_page = vid
                self.media.addWidget(vid)
            self.media.setCurrentWidget(self._player_page)
            if self.pdf_controls is not None:
                self.pdf_controls.hide()
            self.video.setSource(QUrl.fromLocalFile(str(path)))
            self.video.play()
        self.reference_name.setText(path.stem if len(path.stem) < 30 else path.stem[:29] + "…")
        self.reference_name.setToolTip(path.name)
        self.reference_dock.show()
        self.deck.setSizes([max(390, self.deck.width() * 2 // 3), max(230, self.deck.width() // 3)])
        self._log(path.name, "Reference")
        self.audio.cue("focus")

    def _pdf_zoom(self, scale):
        if scale == 1:
            self.pdf_view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        else:
            factor = self.pdf_view.zoomFactor() * scale
            self.pdf_view.setZoomMode(QPdfView.ZoomMode.Custom)
            self.pdf_view.setZoomFactor(max(0.15, min(5.0, factor)))

    def _toggle_video(self):
        if self.video.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.video.pause()
        else:
            self.video.play()

    def _video_state(self, state):
        self.play_control.setText("Pause" if state == QMediaPlayer.PlaybackState.PlayingState else "Play")

    def _video_position(self, position):
        if not self.seek.isSliderDown():
            self.seek.setValue(position)
        minutes, seconds = divmod(position // 1000, 60)
        self.video_time.setText(f"{minutes}:{seconds:02}")

    def _close_reference(self):
        self.reference_dock.hide()
        if self.video:
            self.video.stop()
            self.video.setSource(QUrl())
        if self.pdf is not None:
            self.pdf.close()

    def _set_phase(self, phase):
        self.phase_label.setText(f"●   {phase}")
        self.phase_label.setStyleSheet(f"color: {PHASE.get(phase, PHASE['Ready'])}")
        for field in (self.hero, self.corner):
            field.phase = phase
        self.mic.setText("Listening…" if phase == "Listening" else "Hold to talk")

    def _set_level(self, level):
        for field in (self.hero, self.corner):
            field.level = level

    def _toggle_audio(self, key, enabled, control):
        setattr(self.audio, key + "_on", enabled)
        control.setText(f"{key.title()} {'on' if enabled else 'off'}")
        if key == "voice" and not enabled:
            self.stop_voice()
        elif key == "cues" and enabled:
            self.audio.cue("wake")

    def _focus_mode(self, enabled):
        self.sidebar.setVisible(not enabled)
        self.context.setVisible(not enabled and self._inspector_visible)
        self.inspector_button.setEnabled(not enabled)
        self.focus_button.setText("Show workspace" if enabled else "Focus view")
        self.focus_button.setIcon(interface_icon("workspace" if enabled else "focus"))
        self.audio_menu_button.setVisible(enabled or bool(self._compact_navigation))
        self.audio.cue("focus")

    def _toggle_inspector(self, visible):
        self._inspector_visible = visible
        self.context.setVisible(visible and not self.focus_button.isChecked())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not hasattr(self, "context"):
            return
        compact = event.size().width() < 1170
        if self._compact_navigation == compact:
            return
        self._compact_navigation = compact
        self.sidebar.setFixedWidth(64 if compact else 168)
        self.workspace_heading.setVisible(not compact)
        self.audio_controls.setVisible(not compact)
        self.audio_menu_button.setVisible(compact or self.focus_button.isChecked())
        for name, control in self.modes.items():
            control.setText("" if compact else name)

    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def _reply(self, answer):
        self._notice(answer)
        if self.audio.voice_on:
            self.audio.speak(answer, self.voice)
        else:
            self._set_phase("Ready")
            self.audio.cue("ready")

    def test_voice(self):
        self.set_view("Voice Console")
        self.audio.cue("wake")
        self._log("Voice sample requested", "Voice")
        self.voice_delay.start()

    def _test_sample(self):
        samples = {
            "alan": "At your service. The dashboard is ready. You can ask me to open a map or inspect a model.",
            "cori": "The dashboard is ready. Ask me to bring up a model, a map, or a reference.",
            "kareem": "أنا جاهز. اطلب مني عرض خريطة أو نموذج ثلاثي الأبعاد.",
        }
        self._reply(samples[self.voice])

    def stop_voice(self):
        self.voice_delay.stop()
        self.audio.interrupt()
        self._set_phase("Ready")

    def _submit_line(self):
        value = self.command.text()
        self.command.clear()
        self.submit(value)

    def submit(self, command):
        value = command.strip()
        if not value:
            self._set_phase("Ready")
            return
        self.voice_delay.stop()
        text = re.sub(r"^((?:hey\s+)?jarvis)[ ,.]+", "", value.casefold()).strip(" .!?")
        self._log(value, "You")
        map_query = re.search(r"(?:map|globe) (?:of |for |at )?(.+)", text)
        switch = re.fullmatch(r"(?:switch to |go to |now (?:show me )?)(.+)", text) if self.current == "Globe" else None
        if map_query or switch:
            place = self.open_map((map_query or switch)[1])
            if place:
                self._reply(f"The map of {place.split(',')[0]} is open.")
            else:
                self._set_phase("Ready")
        elif re.search(r"(?:system check|check (?:the |my )?system|computer health)", text):
            cpu, memory = self._device_load
            self._set_context("System check", f"CPU load is {cpu:.0f}%. Memory in use is {memory:.0f}%.")
            self._reply(f"CPU use is at {cpu:.0f} percent. Memory use is {memory:.0f} percent.")
        elif "schematic" in text:
            self._open_example()
            self._set_phase("Ready")
        elif text in {"wake up", "hello", "hi", "are you there", "test voice", "jarvis", "hey jarvis", "hello jarvis"}:
            self.test_voice()
        elif text in {"stop", "quiet", "stop speaking"}:
            self.stop_voice()
        else:
            model = next((key for word, key in {**{x.casefold(): y for x, y in MODELS.items()},
                                                 "processor": "cpu", "gpu": "gpu"}.items()
                          if re.search(r"\b" + re.escape(word) + r"\b", text)), None)
            if model in PRESETS:
                title = self.open_model(model)
                self._reply(f"Opened {title.split(' · ')[0]}. Select a part to inspect it.")
            else:
                self._set_phase("Ready")
                self._notice("Try asking for a CPU, a map of London, a schematic, or a system check.")

    def _notice(self, text):
        self.status_hint.setText(text)
        self.status_hint.setToolTip(text)

    def _log(self, text, source):
        self.entries.insert(0, (datetime.now().strftime("%H:%M"), source, text))
        del self.entries[3:]
        while self.log_box.count():
            self.log_box.takeAt(0).widget().deleteLater()
        for when, kind, value in self.entries:
            card, area = panel("timelineRow", (11, 3, 0, 4), 3)
            header = QHBoxLayout()
            header.addWidget(label(kind, "caption"), 1)
            header.addWidget(label(when, "muted"))
            area.addLayout(header)
            shown = value if len(value) <= 64 else value[:61] + "…"
            body = label(shown, wrap=True)
            body.setToolTip(value)
            area.addWidget(body)
            self.log_box.addWidget(card)

    def _telemetry(self):
        moment = datetime.now()
        self.clock.setText(moment.strftime("%H:%M"))
        self.clock.setToolTip(moment.strftime("%A, %d %B %Y"))
        cpu, memory = psutil.cpu_percent(), psutil.virtual_memory().percent
        self._device_load = cpu, memory
        for title, reading in (("CPU", cpu), ("Memory", memory)):
            number, trace = self.meters[title]
            number.setText(f"{reading:.0f}%")
            trace.set_value(reading)

    def closeEvent(self, event):
        self.audio.shutdown()
        self._close_reference()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    icon = Path(__file__).resolve().parents[1] / "config" / "jarvis.ico"
    if icon.is_file():
        app.setWindowIcon(QIcon(str(icon)))
    window = DashboardPreview()
    window.show()
    app.exec()
