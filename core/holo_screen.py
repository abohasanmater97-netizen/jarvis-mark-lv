"""Independent Holo Screen. All gestures stay inside this window until explicit handoff."""

import math
import threading
import time
from collections import deque
from dataclasses import replace

from PyQt6.QtCore import QPointF as P
from PyQt6.QtCore import QRectF as R
from PyQt6.QtCore import QSettings, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QWidget

from core import holo_models as models
from core.air_board import AirBoard, Ink
from core.globe import GlobeCanvas, geography, place_key
from core.holo_board import ResearchBoard
from core.holo_commands import ALIASES, DECKS, FORMA_PAGES, MODES
from core.holo_input import GESTURE_GAP, pair_change
from core.holo_view import BOARD, FORMA, STAGE, H, HoloView, W, background, font
from core.scene import SceneCanvas
from core.scene_data import PRESETS, preset
from core.viewport import GestureCamera

DEFAULTS = {"Library": (24, 176), "Inspect": (1140, 138), "Control": (1140, 424)}


def bound(x, a, b):
    return max(a, min(b, x))


class AssemblyCanvas(SceneCanvas):
    """Keep the machined faces. Only rigid transforms change during the crank cycle."""

    def set_scene(self, scene, *, reset):
        super().set_scene(scene, reset=reset)
        self.original = self.parts
        self.rest_mesh = self._mesh_batches

    def animate_engine(self, phase):
        import numpy as np

        self.scene = models.engine(phase)
        self.parts = {part.id: part for part in self.scene.parts}
        self._mesh_batches = []
        for ident, vertices, normals, colors in self.rest_mesh:
            start, end = self.original[ident], self.parts[ident]
            angle = math.radians(end.ry - start.ry)
            if angle:
                c, s = math.cos(angle), math.sin(angle)
                rotation = np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]])
                vertices = (vertices - start.position) @ rotation + end.position
                normals = normals @ rotation
            elif start.position != end.position:
                vertices = vertices + (np.array(end.position) - start.position)
            self._mesh_batches.append((ident, vertices, normals, colors))
        self._studio_dirty = True


class HoloBoard(AirBoard):
    def camera_rect(self, aspect):
        # The embedded board is a window onto the same image as the surrounding HUD.
        area = self.parentWidget().camera_rect(aspect)
        scale = 1280 / BOARD.width()
        return R((area.topLeft() - BOARD.topLeft()) * scale, area.size() * scale)


class HoloWindow(HoloView, QWidget):
    result = pyqtSignal(str, int, object)
    handoff = pyqtSignal(str)
    say = pyqtSignal(str)
    stopped = pyqtSignal()

    def __init__(self, camera_id=0, ink=None, parent=None):
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle("JARVIS — Holo Screen")
        self.setMinimumSize(864, 540)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.settings = QSettings("MARK LV", "HoloScreen")
        self.layout_pos = {}
        for name, (x, y) in DEFAULTS.items():
            try:
                a, b = self.settings.value(name, [x, y])
                self.layout_pos[name] = (
                    bound(int(a), 6, W - 282),
                    bound(int(b), 74, 795 - self.height_for(name)),
                )
            except (ValueError, TypeError, OverflowError):
                self.layout_pos[name] = (x, y)
        self.hidden = set()
        self.camera_id = camera_id
        self.worker = None
        self.closing = False
        self.next_action = None
        self.companion = None
        self.status = "MOUSE READY"
        self.live = self.tracking = self.paused = False
        self.mirror = True
        self.landmarks = ()
        self.aim = deque(maxlen=12)
        self.frame = self.snapshot = None
        self.scan_status = ""
        self.detections = []
        self.last_frame = 0
        self.preview_until = 0.0
        self.last_preview_update = self.last_idle_update = 0.0
        self.shift = P()
        self.started = self.last_tick = time.monotonic()
        self.until = 0.0
        self.hint = self.typed = self.popup = ""
        self.targets = []
        self.pos = self.drag = self.pair = None
        self.from_hand = self.armed = False
        self.pose = ""
        self.pose_at = 0
        self.mouse = False
        self.bg = background()
        self.mode = "Engineering"
        self.research = ResearchBoard()
        self.forma_view = None
        self.forma_error = ""
        self.forma_dest = "schedule"
        self.subject = "engine"
        self.phase = 0.97
        self.playing = False
        self.frequency = 2
        self.satellites = False
        self.lesson = []
        self.lesson_page = 0
        self.graph = False
        self.model = AssemblyCanvas(models.engine(self.phase))
        self.globe = GlobeCanvas(self._globe_text)
        for canvas in (self.model, self.globe):
            canvas.setParent(self)
            canvas.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            canvas.floating = True
            canvas.resize(int(STAGE.width()), int(STAGE.height()))
            canvas.setFont(font(14))
            canvas.hide()
        self.board = HoloBoard(ink or Ink())
        self.board.setParent(self)
        self.board.resize(1280, 720)
        self.board.hide()
        self.board.closed.connect(lambda: self.mode_to("Engineering"))
        self.model.show_labels = False
        self.model.select("piston")
        self.model.zoom = 1.11
        self.globe_label = "Earth"
        self.globe_info = (
            "Use Console to find a city or country. Drag to orbit or spread two pinches to zoom."
        )
        self.page = 0
        self.dirty = True
        self.cache_key = None
        self.updates = []
        self.revisions = {}
        self.busy = set()
        self.history = []
        self.cable = None
        self.tool = "orbit"
        self.explode_to = 0
        self.result.connect(self.loaded)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(40)

    @staticmethod
    def height_for(name):
        return {"Library": 439, "Inspect": 266, "Control": 270}[name]

    @property
    def scene(self):
        return self.model.scene

    @property
    def canvas(self):
        return self.globe if self.mode == "Earth" else self.model

    @property
    def title(self):
        return self.globe_label if self.mode == "Earth" else self.scene.title

    def _globe_text(self, value):
        self.globe_info = value
        self.dirty = True

    def notice(self, msg):
        self.hint = msg
        self.until = time.monotonic() + 4
        self.update()
        return msg

    def rows(self):
        if self.mode == "Earth":
            return [
                (name, "place:" + name, self.globe_label.startswith(name))
                for name in (
                    "London",
                    "Oxford",
                    "Cairo",
                    "Tokyo",
                    "New York",
                    "Paris",
                    "Sydney",
                    "Berlin",
                    "Rome",
                    "Beijing",
                    "Toronto",
                    "Madrid",
                )
            ]
        return [(part.label, "part:" + part.id, self.model.selection == part.id) for part in self.scene.parts]

    def detail(self):
        if self.mode == "Earth":
            return self.globe_label, self.globe_info
        if self.graph:
            return (
                "Sine wave",
                f"The graph completes {self.frequency} full cycles from 0 to 2π. Increasing the frequency compresses each cycle horizontally.",
            )
        if self.mode == "Whiteboard":
            return "Air Whiteboard", "Draw a closed outline. Choose To 3D to extrude the largest silhouette."
        if self.mode in {"Mission", "Computer"}:
            return self.mode, "Use the visible controls to continue."
        part = self.model.parts.get(self.model.hovered or self.model.selection)
        if part:
            return part.label, part.detail or f"{part.label} is a {part.shape} in {self.scene.title}."
        return self.title, self.scene.description or "Pinch a component to inspect it."

    def tool_rows(self):
        c = self.canvas
        tools = [
            ("Orbit", "orbit", self.tool == "orbit"),
            ("Move", "move", self.tool == "move"),
            ("Zoom +", "in", False),
            ("Zoom −", "out", False),
        ]
        if self.mode == "Earth":
            return tools + [
                ("Find city", "keyboard", False),
                ("Reset", "reset", False),
                ("Satellites", "satellites", self.satellites),
                ("Centre", "centre", False),
            ]
        tools += [
            ("Assemble" if self.explode_to else "Explode", "explode", bool(self.explode_to)),
            ("X-ray", "xray", c.display_mode == "ghosted"),
        ]
        if self.mode == "Workshop":
            return tools + [("Connect", "connect", self.tool == "connect"), ("Undo", "undo", False)]
        if self.mode == "Education":
            return tools + [("Graph", "graph", self.graph), ("Reset", "reset", False)]
        if self.subject == "engine":
            return tools + [
                ("Stop" if self.playing else "Simulate", "simulate", self.playing),
                ("Reset", "reset", False),
            ]
        return tools + [("Isolate", "isolate", bool(c.isolated)), ("Reset", "reset", False)]

    def start_when_ready(self, attempt=0):
        if self.closing or self.worker:
            return
        owner = self.parentWidget()
        if owner and not owner._gesture_camera_ready(self):
            if attempt < 50:
                QTimer.singleShot(120, lambda: self.start_when_ready(attempt + 1))
            else:
                self.notice("Another tool has the camera. Stop its hand controls and select Camera here.")
            return
        self.camera()

    def camera(self):
        if self.worker is not None:
            self.worker.stop_event.set()
            self.live = False
            self.cancel()
            self.clear_preview()
            return
        if self.parentWidget() and not self.parentWidget()._gesture_camera_ready(self):
            self.notice("The camera is busy. Finish the other camera tool first.")
            return
        worker = GestureCamera(self.camera_id, self)
        worker.holo_screen = True
        worker.preview_enabled = True
        worker.continuous = True
        worker.head_tracking = self.tracking
        try:
            sensitivity = int(
                QSettings("MARK LV", "AirMouse").value(f"camera-{self.camera_id}/sensitivity", 40)
            )
        except (ValueError, TypeError):
            sensitivity = 40
        worker.air_threshold = bound(sensitivity, 20, 66) / 100
        worker.movement.connect(self.motion)
        worker.finished.connect(self.camera_finished)
        worker.status.connect(self.camera_message)
        self.worker = worker
        self.status = "CAMERA STARTING"
        self.live = True
        worker.start()

    def camera_message(self, msg):
        if "Pinch and drag" not in msg:
            self.notice(msg + " Mouse controls are available.")

    def clear_preview(self):
        self.preview_until = 0.0
        self._mirror_key = self._mirror_image = None
        self.frame = self.board.frame = None
        self.landmarks = ()

    def camera_finished(self):
        if not self.worker:
            return
        self.status = "MOUSE READY"
        self.clear_preview()
        self.live = False
        self.worker.deleteLater()
        self.worker = None
        self.cancel()
        if self.closing:
            self.close()

    def tick(self):
        if self.forma_view:
            visible = self.mode == "Forma" and not self.popup and not self.isMinimized()
            if not visible and not self.forma_view.isHidden():
                self.forma_view.hide()
            elif visible:
                if self.forma_view.isHidden():
                    self.forma_view.check_account()
                if self.forma_view:
                    self.forma_view.pointer(self.pos if self.from_hand else None, bool(self.drag))
        now = time.monotonic()
        if any(v.playing for v in self.research.videos.values()):
            from core.desktop_screen import desktop_unlocked

            if (
                self.mode != "Research"
                or self.isMinimized()
                or not self.isVisible()
                or not desktop_unlocked()
            ):
                self.research.pause_videos()
        dt = min(0.12, now - self.last_tick)
        self.last_tick = now
        # Do not count inference time twice. The motion handler independently
        # checks the capture age and resets interrupted gestures before any action.
        if self.last_frame and now - self.last_preview_update > 0.45:
            self.tracking_lost()
            self.update()
        if self.preview_until and now >= self.preview_until:
            self.clear_preview()
            self.update()
        if self.isMinimized():
            return
        if self.companion and self.companion.isVisible():
            self.companion.update()
        if self.playing and self.subject == "engine" and not self.paused and self.mode == "Engineering":
            self.phase += dt * 1.85
            self.model.animate_engine(self.phase)
            self.dirty = True
        if abs(self.model.exploded - self.explode_to) > 0.001:
            self.model.exploded += bound(self.explode_to - self.model.exploded, -dt * 2, dt * 2)
            self.dirty = True
        # A slow camera leaves the same full-screen image on multiple timer ticks.
        # Render new packets immediately and skip redundant idle repaints.
        idle = now - max(self.last_preview_update, self.last_idle_update)
        if (not self.live or self.mouse or idle >= 0.30 or self.playing
                or abs(self.model.exploded - self.explode_to) > 0.001
                or self.mode == "Research" and any(v.playing for v in self.research.videos.values())):
            self.last_idle_update = now
            self.update()

    def async_job(self, key, fn):
        if key in self.busy:
            return
        self.busy.add(key)
        rev = self.revisions[key] = self.revisions.get(key, 0) + 1

        def work():
            try:
                value = fn()
            except Exception as exc:  # noqa: BLE001 - optional providers must not take down the window
                value = type(exc).__name__
            try:
                self.result.emit(key, rev, value)
            except RuntimeError:
                pass

        threading.Thread(target=work, daemon=True).start()

    def loaded(self, key, rev, value):
        if self.closing or self.revisions.get(key) != rev:
            return
        self.busy.discard(key)
        if key == "Forma":
            if isinstance(value, str):
                self.forma_error = (
                    "Sign in with /forma connect on the laptop."
                    if value == "Expired"
                    else "Forma build unavailable. Check Node.js and the Forma installation."
                )
            elif self.mode == "Forma":
                try:
                    from core.holo_forma import FormaView

                    self.forma_view = FormaView(self, value)
                    self.forma_view.next_page = self.forma_dest
                    self.forma_view.check_account()
                except Exception as exc:  # noqa: BLE001 - allow other Holo modes without Qt WebEngine
                    self.forma_error = f"Forma viewer could not open ({type(exc).__name__})."
            return
        if key.startswith("Research/"):
            self.research.receive(self, key.split("/", 1)[1], value)
            return
        if isinstance(value, str):
            self.scan_status = "UNAVAILABLE"
            self.notice(f"{key} unavailable ({value}).")
        elif key == "Memory" and self.mode == "Memory":
            self.load(value, "memory", "Memory")
        elif key == "Mission":
            self.updates = value
            self.page = 0
            self.notice(f"Mission control • {len(value)} items")
        elif key == "Scan" and self.popup == "scan":
            self.detections = value
            self.scan_status = f"{len(value)} MATCHES" if value else "NO CONFIDENT MATCH"

    def load(self, scene, subject, mode, reset=True):
        if self.forma_view:
            self.forma_view.hide()
        self.research.pause_videos()
        self.cancel()
        self.cache_key = None
        self.snapshot = self.board.frame = None
        self.graph = self.playing = False
        self.tool = "orbit"
        self.cable = None
        self.popup = ""
        self.page = 0
        self.history.clear()
        self.mode, self.subject = mode, subject
        self.model.display_mode = "shaded"
        self.model.set_scene(scene, reset=reset)
        if scene.parts and not self.model.selection:
            self.model.select(scene.parts[0].id)
        self.explode_to = self.model.exploded
        self.dirty = True
        self.update()
        return scene.title

    def show_map(self, place="", updates=None, remove=(), clear=False):
        self.mode_to("Earth")
        if clear:
            self.globe.markers.clear()
        for key in remove:
            self.globe.markers.pop(key, None)
        self.globe.markers.update(updates or {})
        if place:
            match = geography()[2].get(place_key(place)) if isinstance(place, str) else place
            if not match:
                return self.notice("Place not found in the local atlas.")
            self.globe.center(match)
            self.globe_label = match[0]
        self.dirty = True
        return self.globe_label

    def mode_to(self, mode, dest="schedule"):
        self.research.pause_videos()
        self.cancel()
        if self.mode == "Research" or mode == "Research":
            self.typed = ""
        self.cache_key = None
        self.popup = ""
        self.graph = self.playing = False
        self.mode = mode
        self.board.frame = None
        self.snapshot = None
        self.page = 0
        self.tool = "orbit"
        self.dirty = True
        if self.forma_view and mode != "Forma":
            self.forma_view.hide()
        if mode == "Forma":
            self.forma_dest = dest
            self.forma_error = ""
            if self.forma_view:
                self.forma_view.next_page = dest
                self.forma_view.check_account()
                if self.forma_view:
                    self.forma_view.navigate()
            else:

                def open_editor():
                    from core.forma_editor import Editor, build

                    editor = Editor()
                    build()
                    return editor

                self.async_job("Forma", open_editor)
            return "Opening Forma in Holo Screen."
        if mode in DECKS:
            return self.command(DECKS[mode][0][1])
        if mode == "Memory":
            self.load(
                models.Scene("Memory Galaxy", "Loading local projects, notes, jobs and documents…", ()),
                "memory",
                mode,
            )
            self.async_job("Memory", models.memory_map)
        if mode == "Mission":
            self.notice("Checking your configured briefing sources…")
            self.async_job("Mission", models.mission)
        if mode == "Whiteboard":
            self.board.camera_status = "Pinch to draw" if self.live else "Mouse ready"
        return mode

    def select(self, ident):
        if ident not in self.model.parts:
            return "Select a part first."
        self.model.select(ident)
        self.dirty = True
        if self.tool == "connect":
            if self.cable is None:
                self.cable = ident
                return self.notice("Choose another component to connect.")
            scene = models.connect(self.scene, self.cable, ident)
            self.cable = None
            if scene != self.scene:
                self.edit(scene)
                return self.notice("Concept link added. No circuit simulation.")
        return self.model.parts[ident].label

    def edit(self, scene):
        self.history = (self.history + [self.scene])[-24:]
        self.model.set_scene(scene, reset=False)
        self.dirty = True

    def command(self, value):
        key = value.strip().casefold()
        key = ALIASES.get(key, key)
        c = self.canvas
        old = self.popup
        self.popup = ""
        self.dirty = True
        if key not in ("scan",):
            self.snapshot = None
        if key in ("", "open"):
            return "Holo Screen ready."
        if key.startswith("forma ") and key[6:] in FORMA_PAGES:
            return self.mode_to("Forma", FORMA_PAGES[key[6:]])
        if key == "forma:refresh":
            if self.forma_view:
                self.forma_view.page().runJavaScript(
                    "document.querySelector('.sync-label, .access button')?.click()"
                )
                return "Refreshing Forma."
            return self.mode_to("Forma")
        if key.startswith("research "):
            return self.research.start(self, value.strip().split(maxsplit=1)[1])
        if key.startswith(("videos ", "play-video ")):
            return self.research.start(
                self, value.strip().split(maxsplit=1)[1], play=key.startswith("play-video ")
            )
        if self.mode == "Research":
            message = self.research.command(self, key, old)
            if message is not None:
                return message
        if key == "close":
            if not self.close() and not self.closing:
                return "Forma has unsaved changes. Check sync before closing."
            return "Closed Holo Screen."
        if key == "dual":
            from core.holo_view import Companion
            from core.hud_tools import screens

            if self.companion and self.companion.isVisible():
                self.companion.close()
                return self.notice("Presentation stopped.")
            other = next((s for s in screens() if s != self.screen()), None)
            if not other:
                return self.notice("Connect a second display in Extend mode.")
            if not self.companion:
                self.companion = Companion(self)
            self.companion.setScreen(other)
            self.companion.setGeometry(other.availableGeometry())
            self.companion.showMaximized()
            self.activateWindow()
            return self.notice(
                "Second display shows the model or ink. Private workspaces stay on this display."
            )
        if key == "display" or key.startswith("display "):
            from core.hud_tools import screens

            choices = screens()
            if key == "display":
                index = (choices.index(self.screen()) + 1) % len(choices)
            elif key[8:].isdigit() and 1 <= int(key[8:]) <= len(choices):
                index = int(key[8:]) - 1
            else:
                return self.notice("Display unavailable.")
            if self.companion:
                self.companion.close()
            self.showNormal()
            self.setScreen(choices[index])
            self.setGeometry(choices[index].availableGeometry())
            self.showMaximized()
            return self.notice(f"Display {index + 1} of {len(choices)}")
        if key in ("next", "previous"):
            return self.mode_to(MODES[(MODES.index(self.mode) + (1 if key == "next" else -1)) % len(MODES)])
        for mode in MODES:
            if key == mode.lower():
                return self.mode_to(mode)
        if key == "engine":
            return self.load(models.engine(self.phase), "engine", "Engineering")
        if key in PRESETS:
            mode = next((m for m, items in DECKS.items() if key in dict(items).values()), "Engineering")
            return self.load(preset(key), key, mode)
        if key.startswith("place:"):
            return self.show_map(value.split(":", 1)[1])
        if key.startswith("part:"):
            return self.select(next((i for i in self.model.parts if i.casefold() == key[5:]), ""))
        if key in ("nextpage", "prevpage"):
            count, size = (len(self.updates), 6) if self.mode == "Mission" else (len(self.rows()), 7)
            self.page = (self.page + (1 if key == "nextpage" else -1)) % max(1, math.ceil(count / size))
        elif key in ("camera", "mirror", "mirror_on", "studio", "track", "untrack"):
            if key == "camera":
                self.camera()
            elif key in ("mirror", "mirror_on", "studio"):
                self.mirror = not self.mirror if key == "mirror" else key == "mirror_on"
                self._mirror_key = self._mirror_image = None
                self.board.frame = None
                self.cancel()
            else:
                self.tracking = key != "untrack" and not self.tracking
                self.shift = P()
                if self.worker:
                    self.worker.head_tracking = self.tracking
            if not self.live and key != "camera":
                return self.notice("Enable Camera to use this setting.")
        elif key == "scan":
            if self.frame is None or self.paused or time.monotonic() - self.last_frame > 0.5:
                return self.notice("Enable the camera and wait for a live frame.")
            if "Scan" in self.busy:
                return self.notice("Scan already in progress.")
            frame = self.snapshot = self.frame.copy()
            self.popup = "scan"
            self.scan_status = "PROCESSING"
            self.detections = []
            self.async_job("Scan", lambda: models.scan_objects(frame))
        elif key == "explain":
            self.popup = "detail"
            name, detail = self.detail()
            return name + ". " + detail
        elif key in {"pause", "resume"}:
            self.paused = key != "resume" and not self.paused
            self.cancel()
            self.clear_preview()
            self.status = "PAUSED" if self.paused else ("READY" if self.live else "MOUSE READY")
        elif key == "menu":
            self.popup = "" if old == "menu" else "menu"
        elif key == "keyboard":
            self.popup = "" if old == "keyboard" else "keyboard"
        elif key.startswith("type:") or key == "delete":
            self.typed = self.typed[:-1] if key == "delete" else (self.typed + value[5:])[:64]
            self.popup = "keyboard"
        elif key == "run":
            typed, self.typed = self.typed.strip(), ""
            if self.mode == "Research" and typed:
                return self.research.start(self, typed)
            if typed.casefold() in ("desktop", "practice"):
                return self.command("computer")
            if typed and typed.casefold() != "run":
                return self.command(typed)
        elif key in ("in", "out"):
            c.move_view(0, 0, 1.2 if key == "in" else 1 / 1.2)
        elif key in ("move", "orbit", "connect"):
            self.tool = key if self.tool != key else "orbit"
            self.cable = None
            if self.tool == "connect":
                self.notice("Select two different components to draw a concept link.")
        elif key in ("explode", "assemble", "separate"):
            if len(self.scene.parts) < 2 or self.mode == "Earth":
                return self.notice("Open a multi-part model to separate components.")
            if not any(p.layer for p in self.scene.parts):
                self.model.set_scene(models.explode_layers(self.scene), reset=False)
            self.explode_to = 0 if key == "assemble" or (key == "explode" and self.explode_to) else 0.85
            self.model.zoom = 0.82 if self.explode_to else 1
        elif key in ("xray", "wireframe"):
            style = "ghosted" if key == "xray" else "wireframe"
            if key == "xray" and not self.model.selection:
                self.model.select(next(iter(self.model.parts), None))
            self.model.display_mode = "shaded" if self.model.display_mode == style else style
        elif key == "isolate":
            self.model.show_part_only(None if self.model.isolated else self.model.selection)
        elif key in ("reset", "recenter", "centre"):
            c.reset_view()
            if c == self.model:
                c.display_mode = "shaded"
                c.show_part_only()
                self.explode_to = 0
            self.shift = P()
        elif key == "satellites":
            if self.mode != "Earth":
                self.mode_to("Earth")
            self.satellites = not self.satellites
            if self.satellites:
                self.globe.zoom = 0.79
                self.globe_info = "Illustrative satellite paths. The dashed tracks show orbital inclinations. Positions and speeds are simulated."
            else:
                self.globe.zoom = 1
                self.globe._notify()
        elif key == "nextcity":
            choices = self.rows()
            index = next((i for i, row in enumerate(choices) if row[2]), -1)
            return self.show_map(choices[(index + 1) % len(choices)][0])
        elif key in ("restore", "reset layout"):
            self.hidden.clear()
            self.layout_pos = DEFAULTS.copy()
            self.settings.clear()
        elif key in ("lessonback", "lessonnext"):
            self.lesson_page = (self.lesson_page + (1 if key == "lessonnext" else -1)) % max(
                1, len(self.lesson)
            )
            self.popup = "lesson"
        elif key in ("play", "simulate"):
            if self.subject != "engine" or self.mode != "Engineering":
                self.command("engine")
            self.playing = not self.playing
        elif key in ("graph", "slower", "faster"):
            if self.mode != "Education":
                self.mode_to("Education")
            self.graph = not self.graph if key == "graph" else True
            self.frequency = bound(self.frequency + {"slower": -1, "faster": 1}.get(key, 0), 1, 10)
        elif key == "extrude":
            self.board.finish()
            try:
                return self.load(models.sketch_solid(self.board.ink.images[0]), "sketch", "Workshop")
            except ValueError as error:
                return self.notice(str(error))
        elif key in ("undo", "redo", "save", "clear") and self.mode == "Whiteboard":
            self.board.action(key.title())
        elif key == "undo" and self.history:
            self.model.set_scene(self.history.pop(), reset=False)
        elif key in ("desktop", "practice"):
            self.next_action = "air_mouse" if key == "desktop" else "air_practice"
            self.close()
        elif key not in ("block", "cancel"):
            if place_key(value) in geography()[2]:
                return self.show_map(value)
            return self.notice("Try Engine, CPU, Earth, Graph, Whiteboard or a city name.")
        self.update()
        return self.mode + " • " + key

    def cancel(self):
        self.aim.clear()
        self.board.finish()
        self.model.grab = self.model.grab_pose = None
        self.drag = self.pair = self.pos = None
        self.mouse = self.armed = False
        self.pose = ""
        self.dirty = True

    def target(self, p):
        for rect, key in reversed(self.targets):
            if rect.contains(p):
                return key
        if self.popup:
            return "cancel"
        if self.mode == "Forma":
            return "forma:touch" if self.forma_view and FORMA.contains(p) else "block"
        if self.mode == "Whiteboard" and BOARD.contains(p):
            return "board"
        if (
            self.mode not in ("Mission", "Computer", "Whiteboard", "Research")
            and not self.graph
            and STAGE.contains(p)
        ):
            return "stage"
        return "block"

    def board_point(self, p):
        return (p - BOARD.topLeft()) * (1280 / BOARD.width())

    def begin(self, p, pan=False):
        key = self.target(p)
        ident = None
        if key == "stage" and self.canvas == self.model:
            ident = self.model.hit_at(p - STAGE.topLeft() - self.shift)
        self.drag = {
            "key": key,
            "start": p,
            "last": p,
            "time": time.monotonic(),
            "moved": False,
            "pan": pan,
            "part": ident,
        }
        if key.startswith("research-card:"):
            board = self.research
            name = key.split(":")[1]
            if name not in board.order:
                self.drag = None
                return
            board.selected = name
            if name in board.videos:
                board.active_video = name
            board.order.remove(name)
            board.order.append(name)
            self.drag["origin"] = board.rects[name].topLeft()
        if key.endswith(":size") and key.split(":")[0] in self.research.videos:
            name = key.split(":")[0]
            self.research.select_video(name)
            self.drag["width"] = self.research.rects[name].width()
        if key == "board":
            bp = self.board_point(p)
            if self.board.tools["Exit"].contains(bp):
                self.command("engineering")
                return
            else:
                self.board.point(bp, True, True, "hand")
        if key.startswith("drag:"):
            name = key[5:]
            self.drag["origin"] = P(*self.layout_pos[name])
        self.pos = p

    def pointer_move(self, p):
        self.pos = p
        d = self.drag
        if not d:
            if self.target(p) == "stage" and self.canvas == self.model:
                ident = self.model.hit_at(p - STAGE.topLeft() - self.shift)
                if ident != self.model.hovered:
                    self.model.hovered = ident
                    self.dirty = True
            return
        key = d["key"]
        delta = p - d["last"]
        total = p - d["start"]
        d["last"] = p
        if key == "forma:touch":
            if total.manhattanLength() > 28:
                d["moved"] = True
            if d["moved"] and self.forma_view:
                self.forma_view.touch(d["start"], -delta.y())
            return
        if key == "board":
            self.board.point(self.board_point(p), True, False, "hand")
            return
        if total.manhattanLength() > (13 if self.from_hand else 4):
            d["moved"] = True
        if not d["moved"]:
            return
        if "width" in d:
            board = self.research
            name = key.split(":")[0]
            if name in board.rects:
                self.research.resize_video(
                    (d["width"] + total.x() + total.y() * 0.5) / board.rects[name].width()
                )
        elif key.startswith("research-card:"):
            if key.split(":")[1] in self.research.rects:
                self.research.move(key.split(":")[1], d["origin"] + total)
        elif key == "reader-pan":
            self.research.pinch(1, delta)
        elif key.startswith("drag:"):
            name = key[5:]
            v = d["origin"] + total
            self.layout_pos[name] = (
                bound(round(v.x()), 6, W - 282),
                bound(round(v.y()), 74, 795 - self.height_for(name)),
            )
        elif key == "stage":
            c = self.canvas
            if (
                self.tool == "move"
                and self.mode == "Workshop"
                and self.subject != "sketch"
                and d["part"]
                and not d["pan"]
            ):
                c.grab = d["part"]
                c.grab_pose = d["start"], p
                self.dirty = True
            elif d["pan"] or self.tool == "move":
                c.move_view(0, 0, 1, delta.x(), delta.y())
            else:
                c.move_view(-delta.x() * 0.36, delta.y() * 0.32)

    def release(self):
        d, self.drag = self.drag, None
        if not d:
            return
        key = d["key"]
        distance = (d["last"] - d["start"]).manhattanLength()
        if key == "forma:touch":
            if not d["moved"] and self.forma_view and self.mode == "Forma" and not self.popup:
                self.forma_view.touch(d["start"])
            return
        if key.startswith("research-card:"):
            if not d["moved"]:
                name = key.split(":")[1]
                if name in self.research.videos:
                    self.command(name + ":toggle")
                elif name.startswith("photo"):
                    if int(name[-1]) < len(self.research.images):
                        self.research.inspect(self, "photos", int(name[-1]))
                else:
                    self.research.inspect(self, name)
        elif key == "reader-pan" or ("width" in d and d["moved"]):
            pass
        elif key == "board":
            self.board.finish()
        elif key.startswith("drag:"):
            name = key[5:]
            if distance > 210 and time.monotonic() - d["time"] < 0.44:
                self.hidden.add(name)
                self.notice("Panel dismissed. Select Restore panels to bring it back.")
            else:
                self.settings.setValue(name, list(self.layout_pos[name]))
        elif key == "stage":
            if self.model.grab:
                ident = self.model.grab
                offset = self.model._grab_offset()
                self.model.grab = self.model.grab_pose = None
                parts = tuple(
                    replace(part, x=part.x + offset[0], y=part.y + offset[1], z=part.z + offset[2])
                    if part.id == ident
                    else part
                    for part in self.scene.parts
                )
                self.edit(replace(self.scene, parts=parts))
            elif not d["moved"]:
                if self.mode == "Earth":
                    self.globe.inspect_at(d["start"] - STAGE.topLeft() - self.shift, select=True)
                elif d["part"]:
                    self.select(d["part"])
        elif distance < 46 and key != "block":
            if key in ("explain", "read-overview"):
                self.say.emit(self.command(key))
            else:
                self.command(key)
        self.update()

    def tracking_lost(self):
        if not self.mouse and (self.last_frame or self.armed or self.drag or self.pair):
            self.cancel()
        self.landmarks = ()
        self.last_frame = 0.0
        if self.live:
            self.status = "TRACKING LOST"

    def motion(self, packet):
        from core.desktop_screen import desktop_unlocked

        hand = packet.hand
        received = time.monotonic()
        now = hand.captured_at or received
        if not self.live or self.closing or self.isMinimized() or not desktop_unlocked():
            self.cancel()
            self.clear_preview()
            return
        age = received - now
        if age > 0.32:
            # A delayed sample cannot act. Keep an already moving orbit anchored
            # until the watchdog expires, but never preserve a tap, tool or release.
            if (not self.mouse and not hand.interrupted and self.drag and self.drag["moved"]
                    and self.drag["key"] == "stage" and self.tool == "orbit"
                    and hand.pointer and len(hand.pinches) == 1 and self.last_frame
                    and received - self.last_preview_update <= 0.45):
                return
            self.tracking_lost()
            if age >= 0.75 or received >= self.preview_until:
                self.clear_preview()
            return
        if not self.mouse and (hand.interrupted or (
            (self.drag or self.pair) and now - self.last_frame > GESTURE_GAP
        )):
            self.cancel()
        self.last_frame = now
        self.last_preview_update = received
        self.update()
        if not self.paused:
            self.preview_until = now + 0.75
            self.frame = packet.preview
            self.landmarks = packet.landmarks
            if self.mode == "Whiteboard":
                self.board.frame = self.frame if self.mirror and self.board.view == "Mirror" else None
        if self.mouse:
            return
        self.from_hand = True
        if self.tracking and not self.paused:
            change = ((P(*packet.head) * 110 if packet.head else P()) - self.shift) * 0.16
            self.shift += change
            if (
                self.mode not in {"Mission", "Computer", "Whiteboard", "Research", "Forma"}
                and change.manhattanLength() > 0.13
            ):
                self.canvas.move_view(-change.x() * 0.16, change.y() * 0.14)
        pose = packet.pose
        if pose != self.pose:
            self.pose, self.pose_at = pose, now
        if self.paused:
            if pose == "palm" and now - self.pose_at > 0.6:
                self.command("resume")
            else:
                self.status = "PALM TO RESUME"
            return
        if pose == "fist" and now - self.pose_at > 0.32:
            self.command("pause")
            return
        if pose in ("left", "right") and self.popup == "reader" and not self.drag:
            self.command("reader-next" if pose == "left" else "reader-previous")
            return
        if pose in ("left", "right") and not self.popup and not self.drag:
            self.command("next" if pose == "left" else "previous")
            return
        photo = self.popup == "reader" and self.research.focus == "photos"
        videos = (
            self.mode == "Research"
            and not self.popup
            and self.research.show_videos
            and bool(self.research.videos)
        )
        can_zoom = (
            photo
            or videos
            or (
                not self.popup and self.mode not in ("Computer", "Whiteboard", "Mission", "Research", "Forma")
            )
        )
        if len(hand.pinches) == 2 and can_zoom:
            if videos and not self.pair:
                # Keep the grabbed clip locked even when the two hands cross.
                target = self.target(self.pos) if self.pos is not None else ""
                if self.drag:
                    target = self.drag["key"]
                name = target.removeprefix("research-card:").split(":")[0]
                if name not in self.research.videos:
                    center = self.project(
                        tuple((a + b) / 2 for a, b in zip(*hand.pinches)), hand.camera_aspect
                    )
                    name = next(
                        (
                            k
                            for k in reversed(self.research.order)
                            if k in self.research.videos and self.research.rects[k].contains(center)
                        ),
                        self.research.active_video,
                    )
                self.research.select_video(name)
            self.aim.clear()
            self.drag = None
            self.model.grab = self.model.grab_pose = None
            self.armed = False
            self.pos = None
            if self.pair:
                zoom, twist, x, y = pair_change(self.pair, hand.pinches, hand.camera_aspect)
                if photo:
                    self.research.pinch(zoom, P(x * W, y * H))
                elif videos:
                    origin = self.project((0, 0), hand.camera_aspect)
                    delta = (
                        self.project((x, y), hand.camera_aspect) - origin
                        if self.mirror
                        else P(x * W / 0.8, y * H / 0.8)
                    )
                    self.research.resize_video(zoom, delta)
                else:
                    self.canvas.move_view(twist * 1.6, 0, zoom, x * 800, y * 540)
            self.pair = hand.pinches
            self.status = "RESIZE VIDEO" if videos else "TWO HANDS"
            return
        self.pair = None
        if not hand.pointer:
            if self.armed or self.drag or self.pos is not None:
                self.cancel()
            self.status = "PINCH BOTH HANDS" if len(packet.landmarks) == 2 and can_zoom else "SHOW ONE HAND"
            return
        self.status = "PINCH" if hand.pinches else ("OPEN FINGERS" if hand.pinch_hint else "TRACKING")

        if not hand.pinches:
            self.armed = True
            self.release()
            if self.live and not self.closing and not self.paused:
                point = self.project(hand.pointer, hand.camera_aspect)
                self.pointer_move(point)
                self.aim.append((now, point))
                if not (0 <= point.x() <= W and 0 <= point.y() <= H):
                    self.armed = False
                    self.aim.clear()
                    self.status = "MOVE TOWARD CENTRE"
        elif self.armed and hand.ink_tip:
            center = self.project(hand.pinches[0], hand.camera_aspect)
            contact = self.project(hand.ink_tip, hand.camera_aspect)
            if not self.drag:
                p = self.pos if self.pos is not None else contact
                # Use the aim just before the index bent, only for nearby controls.
                for t, pt in reversed(self.aim):
                    if 0.075 <= now - t <= 0.18:
                        if (pt - p).manhattanLength() < 75 and self.target(pt) not in (
                            "block",
                            "cancel",
                            "stage",
                            "board",
                            "close",
                            "desktop",
                        ):
                            p = pt
                        break
                self.aim.clear()
                if self.target(p) == "board" and self.board_point(p).y() > 130:
                    p = contact
                self.begin(p)
                if self.drag:
                    self.drag["palm"] = center
            elif self.drag["key"] == "board":
                self.pointer_move(self.pos + (contact - self.pos) * 0.78)
            elif "palm" in self.drag:
                delta = center - self.drag["palm"]
                self.pointer_move(self.drag["start"] + delta)

    def mousePressEvent(self, event):
        if event.button() not in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            return
        self.cancel()
        self.mouse = True
        self.from_hand = False
        self.begin(self.local(event.position()), event.button() == Qt.MouseButton.RightButton)

    def mouseMoveEvent(self, event):
        if not self.from_hand or not self.drag:
            self.from_hand = False
            self.pointer_move(self.local(event.position()))
            self.update()

    def mouseReleaseEvent(self, event):
        if self.mouse:
            self.pointer_move(self.local(event.position()))
            self.release()
            self.mouse = False

    def wheelEvent(self, event):
        if self.mode == "Research" and not self.popup:
            name = self.target(self.local(event.position())).removeprefix("research-card:").split(":")[0]
            if name in self.research.videos:
                self.research.select_video(name)
                self.research.resize_video(1.12 if event.angleDelta().y() > 0 else 1 / 1.12)
                self.update()
            return
        if not self.popup or (self.popup == "reader" and self.research.focus == "photos"):
            self.command("in" if event.angleDelta().y() > 0 else "out")

    def keyPressEvent(self, event):
        k = event.key()
        if k == Qt.Key.Key_Escape:
            self.command("cancel" if self.popup else "close")
        elif self.popup == "keyboard":
            if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.command("run")
            elif k == Qt.Key.Key_Backspace:
                self.command("delete")
            elif event.text().isprintable():
                self.command("type:" + event.text())
        elif self.mode == "Whiteboard" and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.board.keyPressEvent(event)
        else:
            key = {
                Qt.Key.Key_Space: "pause",
                Qt.Key.Key_K: "keyboard",
                Qt.Key.Key_Left: "previous",
                Qt.Key.Key_Right: "next",
                Qt.Key.Key_R: "reset",
                Qt.Key.Key_X: "xray",
                Qt.Key.Key_E: "explode",
                Qt.Key.Key_M: "menu",
                Qt.Key.Key_F: "display",
            }.get(k)
            if key:
                self.command(key)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.forma_view:
            self.forma_view.reposition()

    def closeEvent(self, event):
        if self.forma_view and not self.forma_view.can_close():
            event.ignore()
            return
        self.research.clear_videos()
        self.timer.stop()
        self.closing = True
        if self.companion:
            self.companion.close()
        self.live = False
        self.cancel()
        self.snapshot = None
        self.clear_preview()
        if self.worker and self.worker.isRunning():
            self.worker.stop_event.set()
            self.hide()
            event.ignore()
            return
        self.model.release_studio()
        self.stopped.emit()
        if self.next_action:
            self.handoff.emit(self.next_action)
        super().closeEvent(event)
