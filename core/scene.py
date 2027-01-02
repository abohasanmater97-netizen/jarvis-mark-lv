"""Rendering and inspection for structured JARVIS 3D diagrams."""
from __future__ import annotations

import math
from collections import defaultdict
from html import escape

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, QSignalBlocker, Qt, pyqtSignal
from PyQt6.QtGui import (QActionGroup, QColor, QImage, QLinearGradient, QPainter, QPainterPath,
                         QPen, QPolygonF, QRadialGradient)
from PyQt6.QtWidgets import (QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMenu,
                             QPushButton, QSlider, QStackedWidget, QToolTip, QVBoxLayout, QWidget)

from core.gesture_strings import GestureStrings
from core.reference_models import ASSETS, asset_geometry
from core.scene_data import Scene
from core.viewport import OrbitCanvas, ViewportPanel

_CORNERS = np.array([
    [-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
    [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1],
], dtype=float)
_FACES = ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4),
          (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))
_WEDGE = np.array([(-1, -1, -1), (1, -1, -1), (0, -1, 1),
                   (-1, 1, -1), (1, 1, -1), (0, 1, 1)])
_WEDGE_FACES = ((0, 1, 2), (5, 4, 3), (3, 4, 1, 0), (1, 4, 5, 2), (3, 0, 2, 5))
_LIGHT = np.array([-0.34, 0.49, 0.804])
_TRACE = QColor("#e4b467")
_LINK = QColor("#8fbad2")
_METAL = {"heat-spreader", "connector", "heatsink", "contact-array", "bracket"}


def _box(center, dimensions):
    points = _CORNERS * (np.array(dimensions) / 2) + center
    return [points[list(face)] for face in _FACES]


def _cylinder(center, dimensions, segments=18):
    angle = np.linspace(0, 2 * math.pi, segments, endpoint=False)
    offsets = np.column_stack((np.cos(angle), np.sin(angle), np.zeros(segments)))
    rim = offsets * (np.array(dimensions) / 2) + center
    upper = rim + [0, 0, dimensions[2] / 2]
    lower = rim - [0, 0, dimensions[2] / 2]
    sides = [np.array([lower[i - 1], lower[i], upper[i], upper[i - 1]]) for i in range(segments)]
    return [lower[::-1], upper, *sides]


def _beveled(center, size, bevel):
    a, b, h = np.array(size) / 2
    profile = np.array([(-a + bevel, -b), (a - bevel, -b), (a, -b + bevel),
                        (a, b - bevel), (a - bevel, b), (-a + bevel, b),
                        (-a, b - bevel), (-a, -b + bevel)])
    top = np.column_stack((profile, np.full(8, h))) + center
    bottom = top - [0, 0, 2 * h]
    return [bottom[::-1], top, *(np.array([bottom[i - 1], bottom[i], top[i], top[i - 1]])
                                for i in range(8))]


def _metal_lid(center, size):
    width, depth, height = size
    bevel = min(width, depth) * 0.07
    shell = _beveled(center, (width, depth, height * 0.78), bevel)
    upper = shell[1]
    inset = (upper - center) * [0.92, 0.92, 0] + center + [0, 0, height / 2]
    shoulder = [np.array([upper[i - 1], upper[i], inset[i], inset[i - 1]]) for i in range(8)]
    return [shell[0], *shell[2:], inset, *shoulder]


def _rounded(center, size, *, capsule=False):
    width, depth, height = (dimension / 2 for dimension in size)
    cap = min(height, max(width, depth))
    steps = np.linspace(-math.pi / 2, math.pi / 2, 12)[1:-1]
    if capsule:
        profile = [(math.cos(theta), math.sin(theta) * cap + math.copysign(height - cap, theta))
                   for theta in steps]
        if height > cap:
            profile[5:5] = [(1, cap - height), (1, height - cap)]
    else:
        profile = [(math.cos(theta), math.sin(theta) * height) for theta in steps]
    angles = np.arange(18) * math.tau / 18
    x, y = width * np.cos(angles), depth * np.sin(angles)
    rings = [np.array([x * radius, y * radius, np.full(x.size, z)]).T + center
             for radius, z in profile]
    faces = [np.array([a[i - 1], a[i], b[i], b[i - 1]]) for a, b in zip(rings, rings[1:]) for i in range(x.size)]
    low, high = center - [0, 0, height], center + [0, 0, height]
    for i in range(x.size):
        faces.extend((np.array([low, rings[0][i], rings[0][i - 1]]),
                      np.array([high, rings[-1][i - 1], rings[-1][i]])))
    return faces


def _cone(center, size):
    ring = _cylinder(center, size)[0][::-1]
    tip = center + [0, 0, size[2] / 2]
    return [ring[::-1], *(np.array([ring[i - 1], ring[i], tip]) for i in range(len(ring)))]


def _torus(center, size):
    u = np.arange(24)[:, None] * math.tau / 24
    v = np.arange(12)[None, :] * math.tau / 12
    radius = .36 + .14 * np.cos(v)
    points = np.stack((size[0] * np.cos(u) * radius, size[1] * np.sin(u) * radius,
                       np.broadcast_to(size[2] * .5 * np.sin(v), (24, 12))), axis=-1) + center
    return [points[[i - 1, i, i, i - 1], [j - 1, j - 1, j, j]]
            for i in range(24) for j in range(12)]


def _part_rotation(part):
    if not (part.rx or part.ry or part.rz):
        return None
    x, y, z = np.radians((part.rx, part.ry, part.rz))
    cx, cy, cz = np.cos((x, y, z))
    sx, sy, sz = np.sin((x, y, z))
    return np.array([[cz*cy, cz*sy*sx - sz*cx, cz*sy*cx + sz*sx],
                     [sz*cy, sz*sy*sx + cz*cx, sz*sy*cx - cz*sx],
                     [-sy, cy*sx, cy*cx]])


def _primitives(part):
    center = np.array(part.position)
    size = part.width, part.depth, part.height
    color = QColor(part.color)
    if part.shape == "sphere":
        return []
    if part.shape in {"ellipsoid", "capsule"}:
        return [(face, color) for face in _rounded(center, size, capsule=part.shape == "capsule")]
    if part.shape == "cone":
        return [(face, color) for face in _cone(center, size)]
    if part.shape == "torus":
        return [(face, color) for face in _torus(center, size)]
    if part.shape == "wedge":
        points = _WEDGE * (np.asarray(size) / 2) + center
        return [(points[list(face)], color) for face in _WEDGE_FACES]
    if part.shape == "cylinder":
        return [(face, color) for face in _cylinder(center, size)]
    if part.shape == "fan":
        result = [(face, color.darker(195)) for face in _cylinder(
            center, (part.width, part.depth, part.height * 0.32), 40)]
        upper = center + [0, 0, part.height * 0.39]
        result.extend((face, color.lighter(120)) for face in _cylinder(
            upper, (part.width * 0.30, part.depth * 0.30, part.height * 0.40), 24))
        for angle in np.arange(11) * math.tau / 11:
            profile = ((0.14, 0.00, 0.18), (0.30, 0.14, 0.20), (0.46, 0.45, 0.10),
                       (0.46, 0.69, -0.12), (0.32, 0.40, -0.15), (0.14, 0.28, -0.08))
            blade = np.array([(r * part.width * math.cos(angle + a), r * part.depth * math.sin(angle + a),
                               z * part.height) for r, a, z in profile]) + upper
            result.extend((blade[list(indices)], color) for indices in ((0, 1, 4), (0, 4, 5), (1, 2, 3), (1, 3, 4)))
        return result
    if part.shape == "heatsink":
        result = [(face, color.darker(120)) for face in _box(center - [0, 0, part.height * 0.23],
                                                           (part.width, part.depth, part.height * 0.54))]
        for x in np.linspace(-0.47, 0.47, 27):
            fin = center + [x * part.width, 0, part.height * 0.12]
            result.extend((face, color) for face in _box(fin, (part.width * 0.024, part.depth, part.height * 0.75)))
        return result
    if part.shape == "header":
        result = [(face, color) for face in _beveled(center, size, part.width * 0.12)]
        for y in np.linspace(-0.445, 0.445, 19):
            pos = center + [0, y * part.depth, part.height * 0.515]
            trim = _box(pos, (part.width * 0.62, part.depth * 0.034, 0.011))[1]
            opening = _box(pos + [0, 0, 0.008], (part.width * 0.41, part.depth * 0.023, 0.005))[1]
            result.extend(((trim, QColor("#766b53")), (opening, QColor("#11141c"))))
        return result
    if part.shape == "passive-bank":
        result = []
        for n, x in enumerate(np.linspace(-0.44, 0.44, 14)):
            pos = center + [x * part.width, (n % 2 - 0.5) * part.depth * 0.38, 0]
            dims = (part.width * 0.038, part.depth * 0.59, part.height)
            result.extend((face, color.lighter(97 + n % 4 * 4)) for face in _box(pos, dims))
            for end in (-0.48, 0.48):
                pad = pos + [dims[0] * end, 0, 0]
                result.extend((face, QColor("#b6c5ce")) for face in _box(pad, (dims[0] * 0.14, dims[1], dims[2] * 1.04)))
        return result
    if part.shape in {"heat-spreader", "substrate", "die", "contact-array", "bracket"}:
        body_color = color.darker(230) if part.shape == "contact-array" else color
        mesh = _metal_lid(center, size) if part.shape == "heat-spreader" else _beveled(center, size, min(size[:2]) * 0.075)
        result = [(face, body_color) for face in mesh]
        decorations = []
        if part.shape == "heat-spreader":
            decorations = [(part.width * (index / 29 - 0.5) * 0.84, 0, part.width * 0.009,
                            part.depth * 0.79, color.lighter(105 + index % 4))
                           for index in range(30)]
        elif part.shape == "die":
            decorations = [(x * part.width, y * part.depth, part.width * 0.19,
                            part.depth * 0.25, color.lighter(98 + i * 6))
                           for i, (x, y) in enumerate(((-0.33, -0.28), (-0.11, -0.28), (0.11, -0.28),
                                                       (0.33, -0.28), (-0.33, 0.28), (-0.11, 0.28),
                                                       (0.11, 0.28), (0.33, 0.28)))]
        elif part.shape == "substrate":
            decorations = [(x * part.width, y * part.depth, part.width * 0.022,
                            part.depth * 0.036, QColor("#c3a270" if index % 3 else "#8f7754"))
                           for x in (-0.45, -0.41, 0.41, 0.45)
                           for index, y in enumerate(np.linspace(-0.37, 0.37, 15))]
        elif part.shape == "contact-array":
            decorations = [(x * part.width, y * part.depth, part.width * 0.047,
                            part.depth * 0.042, color.lighter(142))
                           for x in np.linspace(-0.43, 0.43, 17) for y in np.linspace(-0.42, 0.42, 15)
                           if abs(x) > 0.15 or abs(y) > 0.13]
        for x, y, width, depth, tint in decorations:
            face = _box(center + [x, y, part.height / 2 + 0.008], (width, depth, 0.009))[1]
            result.append((face, tint))
            if part.shape == "contact-array":
                face = face[::-1] - [0, 0, part.height + 0.026]
                result.append((face, tint))
        return result
    result = [(face, color) for face in _box(center, size)]
    if part.shape == "chip":
        # Add visible metal pins in opposite rows on the package.
        for y in np.linspace(-part.depth * 0.38, part.depth * 0.38, 6):
            for sign in (-1, 1):
                pin_center = center + [sign * part.width * 0.56, y, -part.height * 0.3]
                pins = _box(pin_center, (part.width * 0.22, part.depth * 0.065, part.height * 0.16))
                result.extend((face, QColor("#bcb8a6")) for face in pins)
    elif part.shape == "connector":
        pad = center + [0, 0, part.height * 0.49]
        insert = _box(pad, (part.width * 0.65, part.depth * 0.62, part.height * 0.08))
        result.extend((face, color.darker(180)) for face in insert)
    elif part.shape == "area":
        wall_height = min(part.width, part.depth) * 0.22
        z = part.height / 2 + wall_height / 2
        for offset, dimensions in (
            ((0, part.depth / 2, z), (part.width, 0.07, wall_height)),
            ((part.width / 2, 0, z), (0.07, part.depth, wall_height)),
        ):
            result.extend((face, color.lighter(125)) for face in _box(center + offset, dimensions))
    elif part.shape == "board":
        for u in (-0.43, 0.43):
            for v in (-0.42, 0.42):
                hole = center + [part.width * u, part.depth * v, part.height * 0.55]
                result.extend((face, color.darker(235)) for face in _cylinder(hole, (0.14, 0.14, 0.015), 9))
    return result


def _engineering_faces(part):
    points, faces, colors, _ = asset_geometry(part.asset)
    vertices = points * (part.width, part.depth, part.height) + part.position
    palette = {tuple(rgb): QColor(*map(int, rgb)) for rgb in np.unique(colors, axis=0)}
    return [(triangle, palette[tuple(rgb)]) for triangle, rgb in zip(vertices[faces], colors)]


class SceneCanvas(OrbitCanvas):
    inspected = pyqtSignal(object)
    action = pyqtSignal(str, object)
    revealed = pyqtSignal()

    def __init__(self, scene):
        super().__init__((-62, 51))
        self.scene = None
        self.parts = {}
        self.mesh = []
        self._mesh_batches = []
        self._studio = None
        self._studio_dirty = True
        self._studio_picks = []
        self._studio_transform = None
        self.isolated = None
        self.display_mode = "shaded"
        self.show_labels = True
        self.hits = []
        self.selection = None
        self.hovered = None
        self.target = np.zeros(3)
        self.extent = 3.0
        self.exploded = 0.0
        self.visible_parts = None
        self.edit_parts = False
        self.grab = None
        self.grab_pose = None
        self.pair_target = None
        self.last_pinch = False
        self.pair_spent = False
        self.backdrop = QImage()
        self.set_scene(scene, reset=True)

    def reset_view(self):
        super().reset_view()
        if not getattr(self, "scene", None) or not (self.parts or self.scene.guides):
            return
        upper, lower = [], []
        for part in self.parts.values():
            dimensions = np.array((part.width, part.depth, part.height))
            if part.shape == "sphere":
                dimensions[:] = part.width
            elif (rotation := _part_rotation(part)) is not None:
                dimensions = np.abs(rotation) @ dimensions
            center = np.array(part.position)
            center[2] += part.layer * self.exploded
            upper.append(center + dimensions / 2)
            lower.append(center - dimensions / 2)
        for guide in self.scene.guides:
            upper.append(np.max(guide, axis=0))
            lower.append(np.min(guide, axis=0))
        hi = np.max(upper, axis=0)
        lo = np.min(lower, axis=0)
        self.target = (hi + lo) / 2
        self.extent = max(float(max(hi - lo)), 1.2)

    def set_scene(self, scene, *, reset):
        self.scene = scene
        self.trace_id = None
        if reset:
            self.exploded = scene.separated
            self.visible_parts = None
            self.isolated = None
            self.orientation = scene.view or ((-62, 39) if any(part.layer for part in scene.parts) else (-62, 51))
        self.grab = self.grab_pose = None
        self.parts = {part.id: part for part in scene.parts}
        self.mesh = []
        groups = defaultdict(list)
        self.solid_mesh_ids = set()
        self._surfaces = {}
        sources = dict(scene.meshes)
        self._surface_data = dict(scene.surfaces)
        if scene.mesh:
            sources.setdefault(*scene.mesh)
        for part in scene.parts:
            if (surface := self._surface_data.get(part.id)) is not None:
                triangles, vertex_normals = surface.vertices[surface.triangles], surface.normals[surface.triangles]
                if (rotation := _part_rotation(part)) is not None:
                    triangles = triangles @ rotation.T
                    vertex_normals = vertex_normals @ rotation.T
                triangles += np.asarray(part.position)
                vertex_colors = surface.colors[surface.triangles]
                normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
                normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-10)
                self._surfaces[part.id] = (triangles, normals, vertex_normals, vertex_colors)
                self.solid_mesh_ids.add(part.id)
                continue
            if part.id in sources:
                faces = [(np.asarray(face), QColor(part.color)) for face in sources[part.id]]
                self.solid_mesh_ids.add(part.id)
            elif part.asset:
                try:
                    faces = _engineering_faces(part)
                except (OSError, ValueError, KeyError):
                    faces = _primitives(part)
                else:
                    self.solid_mesh_ids.add(part.id)
            else:
                faces = _primitives(part)
            rotation = _part_rotation(part)
            center = np.asarray(part.position)
            for face, color in faces:
                if rotation is not None:
                    face = (face - center) @ rotation.T + center
                normal = np.cross(face[1] - face[0], face[2] - face[0])
                length = float(np.linalg.norm(normal))
                if length:
                    normal = normal / length
                    entry = (face, normal, color, part.id)
                    self.mesh.append(entry)
                    groups[(part.id, len(face))].append(entry)
        self._mesh_batches = []
        for (ident, _), entries in groups.items():
            faces, normals, colors, _ = zip(*entries)
            self._mesh_batches.append((ident, np.stack(faces), np.stack(normals), colors))
        self._mesh_batches.extend((ident, vertices, normals, colors.mean(axis=1))
                                  for ident, (vertices, normals, _, colors) in self._surfaces.items())
        self._studio_dirty = True
        self._studio_picks.clear()
        if self.isolated not in self.parts:
            self.isolated = None
        self.hits = []
        self.selection = self.selection if not reset and self.selection in self.parts else None
        self.hovered = None
        if reset:
            self.reset_view()
        self.inspected.emit(self.parts.get(self.selection))
        self.update()

    def select(self, ident):
        if self.trace_id != ident:
            self.trace_id = None
        self.selection = ident if ident in self.parts else None
        self.hovered = None
        self.inspected.emit(self.parts.get(self.selection))
        self.update()

    def inspect_at(self, point, *, select=False, tooltip=False):
        ident = self.hit_at(point)
        old_hover = self.hovered
        if select:
            self.select(ident)
        elif ident != old_hover:
            self.hovered = ident
            self.inspected.emit(self.parts.get(self.hovered or self.selection))
            self.update()
        if tooltip and ident and ident != old_hover:
            part = self.parts[ident]
            QToolTip.showText(self.mapToGlobal(point.toPoint()),
                              escape(part.label + (" · " + part.detail if part.detail else "")), self)

    def hit_at(self, point):
        if point is None:
            return None
        label = next((ident for path, ident in reversed(self.hits) if path.contains(point)), None)
        if label is not None or self._studio_transform is None:
            return label
        center, scale = self._studio_transform
        x, y = (point.x() - center.x()) / scale, (center.y() - point.y()) / scale
        nearest, identity = -float("inf"), None
        for ident, polys, depths in self._studio_picks:
            low, high = polys[:, :, :2].min(axis=1), polys[:, :, :2].max(axis=1)
            viable = np.flatnonzero((low[:, 0] <= x) & (high[:, 0] >= x)
                                    & (low[:, 1] <= y) & (high[:, 1] >= y) & (depths > nearest))
            for i in viable:
                if depths[i] <= nearest:
                    continue
                path = QPainterPath()
                path.addPolygon(QPolygonF([QPointF(px, py) for px, py, _ in polys[i]]))
                path.closeSubpath()
                if path.contains(QPointF(x, y)):
                    nearest, identity = float(depths[i]), ident
        return identity

    def shown_parts(self):
        if self.isolated:
            return {self.isolated}
        if self.trace_id:
            return {endpoint for link in self.scene.links if self.trace_id in (link.start, link.end)
                    for endpoint in (link.start, link.end)} | {self.trace_id}
        return self.visible_parts

    def show_part_only(self, ident=None):
        self.trace_id = None
        self.isolated = ident if ident in self.parts else None
        self.update()

    def _begin_grab(self, point):
        ident = self.hit_at(point)
        if ident and self.edit_parts:
            self.select(ident)
            self.grab, self.grab_pose = ident, (point, point)
            return True
        return False

    def _end_grab(self, point):
        ident, (start, _) = self.grab, self.grab_pose
        delta = point - start
        offset = self._grab_offset()
        self.grab = self.grab_pose = None
        if delta.manhattanLength() >= 5:
            if self._trash().contains(point) and len(self.parts) > 1:
                self.action.emit("remove", ident)
            else:
                part = self.parts[ident]
                target = np.clip(np.asarray(part.position) + offset, -20, 20)
                self.action.emit("move", dict(zip(("x", "y", "z"), map(float, target))) | {"id": ident})
        self.update()

    def _scale(self):
        fit = 0.67 if any(part.layer for part in self.parts.values()) else 0.73
        return min(self.width(), self.height()) * fit * self.zoom / self.extent

    def _grab_offset(self):
        if self.grab_pose is None:
            return np.zeros(3)
        start, point = self.grab_pose
        return self.projection() @ np.array([point.x() - start.x(), start.y() - point.y(), 0]) / self._scale()

    def _trash(self):
        return QRectF(self.width() - 122, 12, 110, 34)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._begin_grab(event.position()):
            self.setFocus()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.grab:
            self.grab_pose = self.grab_pose[0], event.position()
            self.update()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.grab:
            self.grab_pose = self.grab_pose[0], event.position()
            self._end_grab(event.position())
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        ident = self.hit_at(event.position())
        if ident and not self.edit_parts:
            self.action.emit("drill", ident)

    def hand_motion(self, motion):
        pinches = [QPointF(x * self.width(), y * self.height()) for x, y in motion.pinches]
        began = bool(pinches) and not self.last_pinch
        self.last_pinch = bool(pinches)
        if len(pinches) != 2:
            self.pair_target, self.pair_spent = None, False
        if self.grab:
            if len(pinches) == 1:
                self.grab_pose = self.grab_pose[0], pinches[0]
                self.pointer = pinches[0]
                self.update()
            elif motion.pointer is not None and not pinches:
                self._end_grab(self.grab_pose[1])
            else:
                self.grab = self.grab_pose = None
                self.update()
            return
        if began and len(pinches) == 1 and self._begin_grab(pinches[0]):
            return
        if len(pinches) == 2 and not self.edit_parts:
            a, b = pinches
            spread = (b - a).manhattanLength()
            if self.pair_spent:
                return
            if self.pair_target is None:
                ident = self.hit_at(a) or self.hit_at(b)
                if ident and self.selection == ident:
                    self.pair_target = ident, spread
            if self.pair_target:
                ident, original = self.pair_target
                if spread - original > min(self.width(), self.height()) * 0.13:
                    self.pair_spent = True
                    self.action.emit("drill", ident)
                return
        if motion.hold and self.visible_parts is not None:
            self.revealed.emit()
        super().hand_motion(motion)

    def _offset(self, ident):
        return np.array([0, 0, self.parts[ident].layer * self.exploded]) + (
            self._grab_offset() if ident == self.grab else 0
        )

    def _connections(self):
        for link in self.scene.links:
            if self.isolated or (self.trace_id and self.trace_id not in (link.start, link.end)):
                continue
            if self.visible_parts is not None and not {link.start, link.end} <= self.visible_parts:
                continue
            start, end = self.parts[link.start], self.parts[link.end]
            a, b = np.array(start.position) + self._offset(start.id), np.array(end.position) + self._offset(end.id)
            if link.waypoints:
                yield (a, *link.waypoints, b), _TRACE if link.style == "trace" else _LINK, link
                continue
            if link.style == "trace":
                base = max((part.z + part.height / 2 for part in self.scene.parts if part.shape == "board"),
                           default=min(start.z, end.z))
                z = base + 0.025
                middle = (a[0] + b[0]) / 2
                yield (a, (a[0], a[1], z), (middle, a[1], z),
                       (middle, b[1], z), (b[0], b[1], z), b), _TRACE, link
            else:
                yield (a, b), _LINK, link

    def _studio_geometry(self, identities):
        data = []
        for identity, faces, normals, colors in self._mesh_batches:
            if identity in self._surfaces:
                triangles, _, surface_normals, surface_colors = self._surfaces[identity]
                count = triangles.shape[0] * 3
                data.append(np.column_stack((triangles.reshape(-1, 3), surface_normals.reshape(-1, 3),
                                             surface_colors.reshape(-1, 3), np.full(count, 0.02),
                                             np.full(count, self._surface_data[identity].gloss),
                                             np.full(count, identities[identity]))))
                continue
            shape = self.parts[identity].shape
            metallic = 0.75 if shape in _METAL else 0.54 if self.parts[identity].asset else 0.07
            angles = np.arange(1, faces.shape[1] - 1)
            fan = np.column_stack((np.zeros_like(angles), angles, angles + 1)).reshape(-1)
            triangles = faces[:, fan].reshape(-1, 3)
            per_face = len(fan)
            rgb = np.array([color.getRgbF()[:3] for color in colors])
            data.append(np.column_stack((triangles, np.repeat(normals, per_face, axis=0),
                                         np.repeat(rgb, per_face, axis=0),
                                         np.full(len(triangles), metallic),
                                         np.zeros(len(triangles)),
                                         np.full(len(triangles), identities[identity]))))
        return np.concatenate(data, axis=0)

    def _studio_image(self, projection, center, scale, offsets, shown, connections):
        if (self._studio is False or self.display_mode != "shaded" or not self._mesh_batches
                or any(part.shape == "sphere" for part in self.parts.values())):
            return None
        try:
            if self._studio is None:
                from core.model_studio import ModelStudio

                self._studio = ModelStudio()
            width, height = max(self.width(), 1), max(self.height(), 1)
            quality = min(self.devicePixelRatioF(), 1440 / max(width, height))
            dimensions = max(1, round(width * quality)), max(1, round(height * quality))
            identities = {identity: index for index, identity in enumerate(self.parts)}
            placements = np.zeros((65, 4), dtype="f4")
            for identity, index in identities.items():
                placements[index, :3] = offsets[identity]
                placements[index, 3] = shown is None or identity in shown
            placements[64, 3] = 1
            lines = []
            for points, color, link in connections:
                if self.selection in (link.start, link.end):
                    color = color.lighter(130)
                rgb = color.getRgbF()[:3]
                lines.extend((a, b, rgb) for a, b in zip(points, points[1:]))
            for guide in self.scene.guides:
                lines.extend((a, b, (0.38, 0.49, 0.57)) for a, b in zip(guide, guide[1:]))
            geometry = self._studio_geometry(identities) if self._studio_dirty else None
            frame = self._studio.render(dimensions, (width, height), projection, self.target,
                                        (center.x(), center.y()), scale, self.extent,
                                        placements, geometry, lines)
            self._studio_dirty = False
            return frame
        except Exception as error:
            if self._studio:
                try:
                    self._studio.close()
                except Exception:
                    pass
            self._studio = False
            print(f"[3D] Studio rendering unavailable ({type(error).__name__}). Using the local painter.")
            return None

    def release_studio(self):
        if self._studio:
            self._studio.close()
            self._studio = None
            self._studio_dirty = True

    def paintEvent(self, event):
        if self.scene is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(self.font())
        focus = self.center_pixel()
        studio = QRadialGradient(focus - QPointF(0, self.height() * 0.11), self.width() * 0.66)
        studio.setColorAt(0, QColor("#192c3c"))
        studio.setColorAt(0.53, QColor("#101e2d"))
        studio.setColorAt(1, QColor("#0a121e"))
        if not getattr(self, "floating", False):
            painter.fillRect(self.rect(), studio)
        if not self.backdrop.isNull():
            painter.setOpacity(0.33)
            painter.drawImage(self.rect(), self.backdrop)
            painter.setOpacity(1.0)
        center = focus
        scale = self._scale()
        projection = self.projection()

        def project(points):
            return (np.asarray(points) - self.target) @ projection

        def pixel(point):
            return center + QPointF(point[0] * scale, -point[1] * scale)

        commands, label_anchors, link_labels = [], {}, []
        if self.scene.parts and self.lat > 1 and not getattr(self, "floating", False):
            lower_z = min(part.z + part.layer * self.exploded - part.height / 2 for part in self.scene.parts) - 0.06 * self.extent
            span = self.extent * 0.71
            x, y, _ = self.target
            if self.backdrop.isNull() and self.display_mode == "shaded":
                ground = pixel(project((x, y, lower_z)))
                radius = min(self.width(), self.height()) * 0.30 * min(self.zoom, 1.4)
                shadow = QRadialGradient(ground, radius)
                shadow.setColorAt(0, QColor(0, 0, 0, 130))
                shadow.setColorAt(0.60, QColor(0, 0, 0, 87))
                shadow.setColorAt(1, QColor(0, 0, 0, 0))
                painter.save()
                painter.translate(ground)
                painter.scale(1, max(0.20, math.sin(math.radians(self.lat))))
                shadow.setCenter(QPointF())
                shadow.setFocalPoint(QPointF())
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(shadow)
                painter.drawEllipse(QPointF(), radius, radius)
                painter.restore()
            painter.setPen(QPen(QColor("#213749"), 0.8))
            for delta in np.linspace(-span, span, 13):
                for start, end in (((x + delta, y - span, lower_z), (x + delta, y + span, lower_z)),
                                   ((x - span, y + delta, lower_z), (x + span, y + delta, lower_z))):
                    painter.drawLine(pixel(project(start)), pixel(project(end)))
        offsets = {ident: self._offset(ident) for ident in self.parts}
        shown = self.shown_parts()
        connections = list(self._connections())
        studio = self._studio_image(projection, center, scale, offsets, shown, connections)
        self._studio_picks = []
        self._studio_transform = (center, scale) if studio is not None else None
        if studio is not None:
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawImage(self.rect(), studio)
        half_light = _LIGHT + projection[:, 2]
        half_light /= max(0.001, np.linalg.norm(half_light))
        for ident, faces, normals, colors in self._mesh_batches:
            if shown is not None and ident not in shown:
                continue
            front = np.flatnonzero(normals @ projection[:, 2] >= -0.009)
            if not front.size:
                continue
            mesh_face = ident in self.solid_mesh_ids
            shape = self.parts[ident].shape
            vertices = project(faces[front] + offsets[ident])
            depths = vertices[:, :, 2].mean(axis=1)
            if studio is not None:
                self._studio_picks.append((ident, vertices, depths))
                continue
            direct = np.maximum(0, normals[front] @ _LIGHT)
            reflected = np.maximum(0, normals[front] @ half_light) ** 11
            shades = (73 + 45 * direct + 19 * reflected * (shape in _METAL or mesh_face)).astype(int)
            ghosted = self.display_mode == "ghosted" and self.selection and self.selection != ident
            if shape in {"board", "area"}:
                depths += 100 if self.lat < 0 else -100
            for index, points, depth, shade in zip(front, vertices, depths, shades):
                color = QColor.fromRgbF(*colors[index]) if ident in self._surfaces else colors[index]
                fill = color.lighter(int(shade))
                if ghosted:
                    fill.setAlpha(55)
                commands.append((depth, "face", points, fill, ident))
        for part in self.scene.parts:
            if shown is not None and part.id not in shown:
                continue
            if part.shape == "sphere":
                projected = project(part.position + offsets[part.id])
                color = QColor(part.color)
                if self.display_mode == "ghosted" and self.selection and self.selection != part.id:
                    color.setAlpha(55)
                commands.append((float(projected[2]), "sphere", projected, color, part.id))
            top = part.width if part.shape == "sphere" else part.height
            x, y = part.x, part.y
            if part.shape in {"board", "area"}:
                x -= part.width * 0.30
                y -= part.depth * 0.35
            label_anchors[part.id] = pixel(project(np.array((x, y, part.z + top / 2)) + offsets[part.id]))
        for points, color, link in connections:
            vertices = project(points)
            active = self.selection in (link.start, link.end) or self.hovered in (link.start, link.end)
            if active and link.label:
                middle = pixel(vertices[len(vertices) // 2] if len(vertices) > 2 else vertices.mean(axis=0))
                link_labels.append((middle, color, link.label))
            if studio is not None:
                continue
            for a, b in zip(vertices, vertices[1:]):
                depth = float((a[2] + b[2]) / 2)
                if link.style == "trace":
                    depth += -50 if self.lat >= 0 else 50
                commands.append((depth, "line", (a, b), color.lighter(130) if active else color, ""))
        for guide in self.scene.guides if studio is None else ():
            points = project(guide)
            for a, b in zip(points, points[1:]):
                commands.append((float((a[2] + b[2]) / 2), "line", (a, b), QColor("#5d728b"), ""))

        self.hits = []
        for _, kind, points, color, ident in sorted(commands, key=lambda command: command[0]):
            if kind == "line":
                painter.setPen(QPen(color, 1.9 if color == _TRACE else 1.4))
                painter.drawLine(pixel(points[0]), pixel(points[1]))
                continue
            active = ident in {self.selection, self.hovered}
            if self.display_mode == "wireframe":
                painter.setPen(QPen(QColor("#ffdb87") if active else QColor("#709cb4"), 1 if active else 0.7))
            elif ident in self.solid_mesh_ids:
                painter.setPen(Qt.PenStyle.NoPen)
            else:
                edge = QColor("#edc975") if active else color.darker(128)
                painter.setPen(QPen(edge, 0.95 if active else 0.55))
            hit = QPainterPath()
            if kind == "sphere":
                origin = pixel(points)
                radius = max(3.5, self.parts[ident].width * scale / 2)
                gradient = QRadialGradient(origin - QPointF(radius * 0.25, radius * 0.3), radius * 1.45)
                gradient.setColorAt(0, color.lighter(138))
                gradient.setColorAt(1, color.darker(213))
                painter.setBrush(Qt.BrushStyle.NoBrush if self.display_mode == "wireframe" else gradient)
                painter.drawEllipse(origin, radius, radius)
                hit.addEllipse(origin, radius + 2.5, radius + 2.5)
            else:
                polygon = QPolygonF([pixel(point) for point in points])
                painter.setBrush(Qt.BrushStyle.NoBrush if self.display_mode == "wireframe" else color)
                painter.drawPolygon(polygon)
                hit.addPolygon(polygon)
                hit.closeSubpath()
            self.hits.append((hit, ident))

        occupied = []
        ordered = sorted(self.scene.parts, key=lambda part: part.id not in {self.selection, self.hovered})
        fm = painter.fontMetrics()
        for part in ordered:
            if part.id not in label_anchors or (not self.show_labels and part.id not in {self.selection, self.hovered}):
                continue
            origin = label_anchors[part.id]
            anchor = origin + QPointF(13, -21)
            fonts = fm.horizontalAdvance(part.label)
            rect = QRectF(anchor.x(), anchor.y(), fonts + 11, fm.height() + 5)
            if not self.rect().contains(rect.toAlignedRect()) or any(rect.intersects(old) for old in occupied):
                continue
            occupied.append(rect)
            painter.setPen(QPen(QColor("#daba76" if part.id in {self.selection, self.hovered} else "#527080"), 0.9))
            painter.drawLine(origin, QPointF(rect.left(), rect.center().y()))
            painter.setBrush(QColor("#111e2e"))
            painter.drawRoundedRect(rect, 3, 3)
            painter.setPen(QColor("#fff0a6" if part.id in {self.selection, self.hovered} else "#d8ebf4"))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, part.label)
            path = QPainterPath()
            path.addRect(rect)
            self.hits.append((path, part.id))
        for anchor, color, label in link_labels:
            rect = QRectF(anchor.x() + 8, anchor.y() - 18, fm.horizontalAdvance(label) + 10, fm.height() + 4)
            if self.rect().contains(rect.toAlignedRect()) and not any(rect.intersects(old) for old in occupied):
                occupied.append(rect)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#102338"))
                painter.drawRoundedRect(rect, 4, 4)
                painter.setPen(color)
                painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)
        self.draw_pointer(painter)
        if self.grab and len(self.parts) > 1:
            painter.setBrush(QColor("#552931"))
            painter.setPen(QColor("#ffd4d6"))
            painter.drawRoundedRect(self._trash(), 6, 6)
            painter.drawText(self._trash(), Qt.AlignmentFlag.AlignCenter, "Remove")


def _plain_label(text="", *, wrap=False):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(wrap)
    return label


class ScenePanel(ViewportPanel):
    scene_changed = pyqtSignal(str)

    def __init__(self, scene, camera_index, parent=None, *, camera_ready=None, state=None):
        super().__init__(camera_index, parent, camera_ready=camera_ready)
        self.state = state
        self.saved_views = {}
        self.toolbar.addStretch(1)
        self.description = _plain_label(wrap=True)
        self.outer.addWidget(self.description)

        row = QHBoxLayout()
        self.canvas = SceneCanvas(scene)
        self.canvas.action.connect(self._change)
        self.canvas.revealed.connect(self._next_step)
        self.work_area = QStackedWidget()
        self.work_area.addWidget(self.canvas)
        self.instrument = GestureStrings()
        self.work_area.addWidget(self.instrument)
        row.addWidget(self.work_area, 1)
        sidebar = QWidget()
        sidebar.setMinimumWidth(152)
        sidebar.setMaximumWidth(265)
        info = QVBoxLayout(sidebar)
        self.parts_label = _plain_label()
        self.parts_label.setStyleSheet("font-weight: 650;")
        self.part_list = QListWidget()
        self.part_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.part_list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.part_list.currentItemChanged.connect(self._select_row)
        self.part_title = _plain_label("Part details")
        self.part_title.setStyleSheet("font-size: 16px; font-weight: 650;")
        self.part_info = _plain_label("Select or hover a part.", wrap=True)
        self.part_info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.canvas.inspected.connect(self._inspect)
        info.addWidget(self.parts_label)
        info.addWidget(self.part_list, 1)
        info.addWidget(self.part_title)
        info.addWidget(self.part_info)
        self.drill_button = QPushButton("Open part")
        self.drill_button.clicked.connect(lambda: self._change("drill", self.canvas.selection))
        info.addWidget(self.drill_button)
        self.isolate_button = QPushButton("Isolate selected part")
        self.isolate_button.setEnabled(False)
        self.isolate_button.clicked.connect(self._isolate)
        info.addWidget(self.isolate_button)
        self.camera_preview.setMinimumSize(145, 110)
        self.camera_preview.setMaximumHeight(130)
        info.addWidget(self.camera_preview)
        row.addWidget(sidebar)
        self.outer.addLayout(row, 1)
        parts = QPushButton("Parts")
        parts.setCheckable(True)
        parts.setChecked(True)
        parts.toggled.connect(sidebar.setVisible)
        top = QPushButton("Top view")
        top.clicked.connect(self._top_view)
        self.toolbar.addWidget(parts)
        self.toolbar.addWidget(top)
        self.music = QPushButton("Strings")
        self.music.setCheckable(True)
        self.music.toggled.connect(self._music_mode)
        self.toolbar.addWidget(self.music)
        display = QPushButton("Display")
        menu = QMenu(display)
        modes = QActionGroup(menu)
        self.view_actions = {}
        for title, mode in (("Studio shading", "shaded"), ("Wireframe", "wireframe"), ("Ghost unselected parts", "ghosted")):
            option = menu.addAction(title)
            option.setCheckable(True)
            option.setChecked(mode == "shaded")
            modes.addAction(option)
            self.view_actions[mode] = option
            option.triggered.connect(lambda _, style=mode: self._display_mode(style))
        menu.addSeparator()
        labels = menu.addAction("Show all part labels")
        self.label_action = labels
        labels.setCheckable(True)
        labels.setChecked(True)
        labels.toggled.connect(self._show_labels)
        display.setMenu(menu)
        self.toolbar.addWidget(display)
        tools = QHBoxLayout()
        self.outer.insertLayout(1, tools)
        for label, action in (("Undo", "undo"), ("Redo", "redo"), ("Clear", "clear")):
            button = QPushButton(label)
            button.clicked.connect(lambda _checked, name=action: self._change(name))
            tools.addWidget(button)
        move = QPushButton("Move parts")
        move.setCheckable(True)
        move.toggled.connect(self._enable_move)
        tools.addWidget(move)
        self.study = QPushButton("Step mode")
        self.study.setCheckable(True)
        self.study.toggled.connect(self._study)
        tools.addWidget(self.study)
        self.next_step = QPushButton("Next")
        self.next_step.clicked.connect(self._next_step)
        tools.addWidget(self.next_step)
        self.timbre = QPushButton("Synth sound")
        self.timbre.setCheckable(True)
        self.timbre.toggled.connect(lambda enabled: setattr(self.instrument, "timbre", "synth" if enabled else "strings"))
        self.timbre.hide()
        tools.addWidget(self.timbre)
        desk = QPushButton("Holo Desk")
        desk.setCheckable(True)
        desk.toggled.connect(self.show_camera_preview)
        desk.toggled.connect(lambda enabled: parts.setChecked(True) if enabled else None)
        self.desk_button = desk
        self.camera_button.clicked.connect(self._sync_preview)
        tools.addWidget(desk)
        self.explode_label = _plain_label("Explode")
        self.explode = QSlider(Qt.Orientation.Horizontal)
        self.explode.setMaximum(100)
        self.explode.setMaximumWidth(120)
        self.explode.valueChanged.connect(self._explode)
        tools.addWidget(self.explode_label)
        tools.addWidget(self.explode)
        tools.addStretch()
        self.finish()
        self.update_scene(scene, reset=True)

    def _display_mode(self, style):
        self.canvas.display_mode = style
        self.canvas.update()

    def shutdown(self):
        super().shutdown()
        self.canvas.release_studio()

    def _show_labels(self, enabled):
        self.canvas.show_labels = enabled
        self.canvas.update()

    def _isolate(self):
        active = None if self.canvas.isolated or self.canvas.trace_id else self.canvas.selection
        self.canvas.show_part_only(active)
        self._inspect(self.canvas.parts.get(self.canvas.selection))

    def _sync_preview(self):
        if self.worker is not None and self.worker.stop_event.is_set():
            self.desk_button.setChecked(False)

    def _preview_frame(self, image):
        super()._preview_frame(image)
        if self.desk_button.isChecked():
            self.canvas.backdrop = image
            self.canvas.update()

    def show_camera_preview(self, enabled):
        super().show_camera_preview(enabled)
        if not enabled:
            self.canvas.backdrop = QImage()
            self.canvas.update()

    def hideEvent(self, event):
        self.desk_button.setChecked(False)
        super().hideEvent(event)

    def _music_mode(self, enabled):
        self.work_area.setCurrentWidget(self.instrument if enabled else self.canvas)
        self.instrument.pointer = None
        self.timbre.setVisible(enabled)

    def _on_hand_motion(self, motion):
        if self.music.isChecked() and self.worker and not self.worker.stop_event.is_set() and self.isVisible():
            self.instrument.hand_motion(motion)
        else:
            super()._on_hand_motion(motion)

    def _enable_move(self, enabled):
        self.canvas.edit_parts = enabled
        if enabled:
            self.status.setText("Drag or pinch a part to move it. Drop it on Remove to delete it. Undo restores the previous scene.")
        else:
            self.status.setText("Drag to rotate · Right-drag to pan · Scroll to zoom · Double-click a part to open it")

    def _study(self, enabled):
        self.canvas.show_part_only(None)
        self.canvas.visible_parts = {self.canvas.scene.parts[0].id} if enabled and self.canvas.scene.parts else None
        self.next_step.setVisible(enabled)
        self.next_step.setEnabled(enabled and len(self.canvas.parts) > 1)
        self.canvas.select(None)

    def _next_step(self):
        visible = self.canvas.visible_parts
        if visible is None:
            return
        part = next((part for part in self.canvas.scene.parts if part.id not in visible), None)
        if part:
            visible.add(part.id)
            self.canvas.select(part.id)
        self.next_step.setEnabled(len(visible) < len(self.canvas.parts))

    def _explode(self, value):
        self.canvas.exploded = value / 100
        self.canvas.update()

    def _change(self, action, payload=None):
        if self.state is None:
            return
        revision = self.canvas.scene.revision
        try:
            if action == "clear":
                scene = self.state.navigate("install", expected=revision,
                                            scene=Scene("Empty workspace", "Open a model or undo to restore your scene.", ()))
            elif action in {"move", "remove"}:
                data = {"parts": [payload]} if action == "move" else {"remove_parts": [payload]}
                scene, _ = self.state.apply({"operation": "update", "base_revision": revision, **data})
            else:
                scene = self.state.navigate(action, ident=payload, expected=revision)
        except ValueError as exc:
            self.status.setText(str(exc))
            return
        self.update_scene(scene, reset=action in {"clear", "drill", "undo", "redo"})
        self.scene_changed.emit(scene.title)

    def _top_view(self):
        self.canvas.lon, self.canvas.lat = -90.0, 89.9
        self.canvas.update()

    def update_scene(self, scene, *, reset=False):
        if scene.revision < self.canvas.scene.revision:
            return
        old = self.canvas.scene
        if reset and old.revision != scene.revision:
            self.saved_views[(old.title, tuple(self.canvas.parts))] = (
                self.canvas.lon, self.canvas.lat, self.canvas.zoom, self.canvas.pan_x,
                self.canvas.pan_y, self.canvas.exploded, self.canvas.selection,
            )
            if len(self.saved_views) > 32:
                self.saved_views.pop(next(iter(self.saved_views)))
        self.canvas.set_scene(scene, reset=reset)
        previous_view = self.saved_views.get((scene.title, tuple(self.canvas.parts))) if reset else None
        if previous_view:
            (self.canvas.lon, self.canvas.lat, self.canvas.zoom, self.canvas.pan_x,
             self.canvas.pan_y, self.canvas.exploded, selected) = previous_view
            self.canvas.select(selected)
        with QSignalBlocker(self.explode):
            self.explode.setValue(round(self.canvas.exploded * 100))
        has_layers = any(part.layer for part in scene.parts)
        self.explode.setVisible(has_layers)
        self.explode_label.setVisible(has_layers)
        if reset or self.study.isChecked():
            with QSignalBlocker(self.study):
                self.study.setChecked(False)
            self._study(False)
        if reset:
            self.music.setChecked(False)
        self.description.setText(scene.description)
        self.description.setVisible(bool(scene.description))
        self.parts_label.setText(f"Parts ({len(scene.parts)})")
        scroll = self.part_list.verticalScrollBar().value()
        with QSignalBlocker(self.part_list):
            self.part_list.clear()
            for part in scene.parts:
                item = QListWidgetItem(part.label, self.part_list)
                item.setData(Qt.ItemDataRole.UserRole, part.id)
                if self.canvas.selection == part.id:
                    self.part_list.setCurrentItem(item)
        if not reset:
            self.part_list.verticalScrollBar().setValue(scroll)
        self._inspect(self.canvas.parts.get(self.canvas.selection))

    def _select_row(self, current, previous):
        self.canvas.select(current.data(Qt.ItemDataRole.UserRole) if current else None)

    def _inspect(self, part):
        self.drill_button.setEnabled(self.canvas.selection is not None)
        self.isolate_button.setEnabled(self.canvas.selection is not None or self.canvas.isolated is not None)
        filtered = self.canvas.isolated or self.canvas.trace_id
        self.isolate_button.setText("Show whole model" if filtered else "Isolate selected part")
        if part is None:
            self.part_title.setText("Part details")
            self.part_info.setText("Select or hover a part.")
        else:
            links = [link.label or self.canvas.parts[link.end if link.start == part.id else link.start].label
                     for link in self.canvas.scene.links if part.id in (link.start, link.end)]
            shape = "reconstructed mesh" if part.id in self.canvas._surfaces else part.shape
            info = [part.detail, f"{part.id} · {shape}", f"Position  {part.x:g}, {part.y:g}, {part.z:g}"]
            if part.asset:
                info.append(ASSETS[part.asset])
                try:
                    size = asset_geometry(part.asset)[3]
                except (OSError, ValueError, KeyError):
                    pass
                else:
                    info.append("Source CAD  " + " × ".join(f"{value:.2f}" for value in size) + " mm")
            if links:
                info.append("Connections  " + ", ".join(links[:6]))
            self.part_title.setText(part.label)
            self.part_info.setText("\n\n".join(row for row in info if row))
        with QSignalBlocker(self.part_list):
            for index in range(self.part_list.count()):
                item = self.part_list.item(index)
                if item.data(Qt.ItemDataRole.UserRole) == self.canvas.selection:
                    self.part_list.setCurrentItem(item)
                    break
            else:
                self.part_list.setCurrentRow(-1)
