"""Offline geographic globe with inspectable chat-supplied markers."""
from __future__ import annotations

import json
import math
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import QLabel, QLineEdit, QPushButton, QToolTip

from core.viewport import ASSET_DIR, OrbitCanvas, ViewportPanel


def place_key(name):
    letters = unicodedata.normalize("NFKD", name.casefold())
    return "".join(c for c in letters if not unicodedata.combining(c)).strip()


def _vectors(points):
    lon, lat = np.deg2rad(np.asarray(points).T)
    return np.column_stack((np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)))


@lru_cache(maxsize=1)
def geography():
    data = json.loads((ASSET_DIR / "globe.json").read_text(encoding="utf-8"))
    lines, grid, places = [], [], {}
    for name, alternate, rings in data["countries"]:
        vectors = [_vectors(ring) for ring in rings]
        lines.extend(vectors)
        x, y, z = max(vectors, key=len).mean(axis=0)
        center = math.degrees(math.atan2(y, x)), math.degrees(math.atan2(z, math.hypot(x, y)))
        for label in {name, alternate} - {None, ""}:
            places[place_key(label)] = (name, *center)
    for city, country, (lon, lat) in data["places"]:
        places.setdefault(place_key(city), (f"{city}, {country}", lon, lat))
        places[place_key(f"{city}, {country}")] = (f"{city}, {country}", lon, lat)
    for city, lon, lat in (("Edinburgh", -3.1884, 55.9533), ("Oxford", -1.258, 51.752)):
        label = f"{city}, United Kingdom"
        places.setdefault(place_key(city), (label, lon, lat))
        places.setdefault(place_key(label), (label, lon, lat))
    for alias, name in {"UK": "United Kingdom", "US": "United States of America",
                        "USA": "United States of America"}.items():
        places[place_key(alias)] = places[place_key(name)]
    for lat in range(-60, 61, 30):
        grid.append(_vectors([(lon, lat) for lon in range(-180, 181, 3)]))
    for lon in range(-180, 180, 30):
        grid.append(_vectors([(lon, lat) for lat in range(-90, 91, 3)]))
    return lines, grid, places


@dataclass(frozen=True)
class Marker:
    id: str
    label: str
    longitude: float
    latitude: float
    detail: str = ""

    def summary(self):
        return f"{self.label} · {self.latitude:.3f}°, {self.longitude:.3f}°" + (
            f" · {self.detail}" if self.detail else ""
        )


def marker_update(parameters):
    markers = parameters.get("markers", [])
    removed = parameters.get("remove", [])
    if not isinstance(markers, list) or not isinstance(removed, list) or len(markers) > 32 or len(removed) > 32:
        raise ValueError("Supply up to 32 markers or marker IDs.")
    updates = {}
    for item in markers:
        ident = str(item["id"]).strip()
        if not ident or len(ident) > 40 or ident in updates or ident == "focus":
            raise ValueError("Each marker needs a unique ID other than 'focus'.")
        lon, lat = float(item["longitude"]), float(item["latitude"])
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise ValueError("Longitude must be within ±180° and latitude within ±90°.")
        updates[ident] = Marker(ident, str(item.get("label") or ident)[:72], lon, lat,
                                str(item.get("detail") or "")[:360])
    return updates, [str(ident) for ident in removed]


class GlobeCanvas(OrbitCanvas):
    def __init__(self, on_inspect):
        self.markers = {}
        self.selected = None
        self.hovered = None
        self.hits = []
        self.on_inspect = on_inspect
        super().__init__((-15.0, 22.0))
        self.transition = QTimer(self)
        self.transition.setInterval(16)
        self.transition.timeout.connect(self._animate)
        self.destination = None

    def _animate(self):
        lon, lat = self.destination
        delta = (lon - self.lon + 180) % 360 - 180
        if abs(delta) + abs(lat - self.lat) < 0.14:
            self.lon, self.lat = lon, lat
            self.transition.stop()
        else:
            self.lon = (self.lon + delta * 0.19 + 180) % 360 - 180
            self.lat += (lat - self.lat) * 0.19
        self.update()

    def center(self, place):
        label, lon, lat, *details = place
        self.markers["focus"] = Marker("focus", label, lon, lat, details[0] if details else "")
        self.orientation = (lon, lat)
        self.destination = lon, lat
        self.pan_x = self.pan_y = 0
        self.transition.start()
        self.hovered = None
        self.selected = "focus"
        self._notify()

    def move_view(self, dx, dy, factor=1.0, pan_x=0, pan_y=0):
        if self.destination and (dx or dy or pan_x or pan_y):
            self.transition.stop()
        super().move_view(dx, dy, factor, pan_x, pan_y)

    def _notify(self):
        marker = self.markers.get(self.hovered or self.selected)
        self.on_inspect(marker.summary() if marker else "Select a location to see its coordinates.")

    def inspect_at(self, point, *, select=False, tooltip=False):
        identity = next((ident for pixel, ident in reversed(self.hits)
                         if point is not None and (point - pixel).manhattanLength() <= 16), None)
        if select:
            self.selected = identity
        if identity != self.hovered or select:
            self.hovered = identity
            self._notify()
            self.update()
        if tooltip and identity in self.markers:
            # QToolTip treats markup as rich text. Escape user-provided labels.
            from html import escape
            QToolTip.showText(self.mapToGlobal(point.toPoint()), escape(self.markers[identity].summary()), self)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(self.font())
        if not getattr(self, "floating", False):
            painter.fillRect(self.rect(), QColor("#09121e"))
        center = self.center_pixel()
        radius = min(self.width(), self.height()) * 0.43 * self.zoom
        rect = QRectF(center.x() - radius, center.y() - radius, radius * 2, radius * 2)
        gradient = QRadialGradient(center - QPointF(radius * 0.25, radius * 0.3), radius * 1.35)
        gradient.setColorAt(0, QColor("#204d67"))
        gradient.setColorAt(1, QColor("#0a1a2b"))
        painter.setBrush(gradient)
        painter.setPen(QPen(QColor("#6798af"), 1.3))
        painter.drawEllipse(rect)

        projection = self.projection()
        lines, grid, _ = geography()
        for series, color, stroke in ((grid, "#355b72", 0.8), (lines, "#82c6bc", 1.15)):
            painter.setPen(QPen(QColor(color), stroke))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for line in series:
                path = QPainterPath()
                previous = None
                for x, y, z in line @ projection:
                    if previous is not None and (previous[2] >= 0) != (z >= 0):
                        ratio = previous[2] / (previous[2] - z)
                        ix = previous[0] + (x - previous[0]) * ratio
                        iy = previous[1] + (y - previous[1]) * ratio
                        limb = center + QPointF(ix * radius, -iy * radius)
                        if previous[2] >= 0:
                            path.lineTo(limb)
                        else:
                            path.moveTo(limb)
                    if z >= 0:
                        pixel = center + QPointF(x * radius, -y * radius)
                        if previous is None:
                            path.moveTo(pixel)
                        else:
                            path.lineTo(pixel)
                    previous = (x, y, z)
                painter.drawPath(path)

        if "focus" in self.markers and "comparison-destination" in self.markers:
            points = _vectors([(self.markers[ident].longitude, self.markers[ident].latitude)
                               for ident in ("focus", "comparison-destination")])
            weights = np.linspace(0, 1, 100)[:, None]
            route = (1 - weights) * points[0] + weights * points[1]
            norms = np.linalg.norm(route, axis=1)[:, None]
            route = route / np.maximum(norms, 1e-8) @ projection
            painter.setPen(QPen(QColor("#e8bd73"), 2, Qt.PenStyle.DashLine))
            for a, b in zip(route, route[1:]):
                if a[2] > 0 and b[2] > 0:
                    painter.drawLine(center + QPointF(a[0] * radius, -a[1] * radius),
                                     center + QPointF(b[0] * radius, -b[1] * radius))

        self.hits = []
        for marker in self.markers.values():
            (x, y, z), = _vectors([(marker.longitude, marker.latitude)]) @ projection
            if z < 0:
                continue
            pixel = center + QPointF(x * radius, -y * radius)
            self.hits.append((pixel, marker.id))
            emphasis = marker.id in {self.selected, self.hovered}
            painter.setBrush(QColor("#ffe29c" if emphasis else "#f6bf67"))
            painter.setPen(QPen(QColor("#fff7dd"), 2 if emphasis else 0.8))
            painter.drawEllipse(pixel, 6 if emphasis else 4.5, 6 if emphasis else 4.5)
            painter.setPen(QColor("#f3f8ff"))
            painter.drawText(pixel + QPointF(11, -5), marker.label)
        self.draw_pointer(painter)


class GlobePanel(ViewportPanel):
    def __init__(self, camera_index, parent=None, *, camera_ready=None, history=None):
        super().__init__(camera_index, parent, camera_ready=camera_ready)
        self.history = history
        self.search = QLineEdit(placeholderText="Find a country or major city")
        find = QPushButton("Find")
        find.clicked.connect(self.find_place)
        back = QPushButton("Back")
        back.clicked.connect(lambda: self.navigate("back"))
        forward = QPushButton("Forward")
        forward.clicked.connect(lambda: self.navigate("forward"))
        self.search.returnPressed.connect(self.find_place)
        self.toolbar.addWidget(self.search, 1)
        self.toolbar.addWidget(find)
        self.toolbar.addWidget(back)
        self.toolbar.addWidget(forward)
        self.details = QLabel("Select a location to see its coordinates.")
        self.details.setTextFormat(Qt.TextFormat.PlainText)
        self.details.setWordWrap(True)
        self.canvas = GlobeCanvas(self.details.setText)
        self.outer.addWidget(self.canvas, 1)
        self.outer.addWidget(self.details)
        self.finish()
        self.outer.addWidget(QLabel("Country borders and cities · Natural Earth"))

    def find_place(self):
        name = self.search.text().strip()
        place = geography()[2].get(place_key(name))
        if place:
            if self.history:
                self.history.visit(place)
            self.apply(place, {}, [], False)
        else:
            self.details.setText(f"Place not found in the offline index: {name}")

    def navigate(self, direction):
        place = self.history.visit(action=direction) if self.history else None
        if place:
            self.apply(place, {}, [], False)

    def apply(self, place, updates, remove, replace):
        canvas = self.canvas
        if replace:
            focus = canvas.markers.get("focus")
            canvas.markers = {"focus": focus} if focus else {}
        for identity in remove:
            canvas.markers.pop(identity, None)
        canvas.markers.update(updates)
        # The model can add markers over many turns. Bound the visible layer.
        while len(canvas.markers) > 65:
            oldest = next(identity for identity in canvas.markers if identity != "focus")
            canvas.markers.pop(oldest)
        if canvas.hovered not in canvas.markers:
            canvas.hovered = None
        if canvas.selected not in canvas.markers:
            canvas.selected = None
        if place:
            place = geography()[2].get(place_key(place)) if isinstance(place, str) else place
            if place:
                self.search.setText(place[0])
                canvas.center(place)
        else:
            canvas._notify()
            canvas.update()
