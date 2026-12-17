"""Dimensioned meshes for recognizable objects with supported variations."""
from __future__ import annotations

import re

import numpy as np

from core.scene_data import Part, Scene, Surface
from core.scene_geometry import mesh_normals

_CERAMIC_COLORS = {
    "red": "#bc2235", "white": "#f5eee0", "cream": "#e8d5af", "ivory": "#ece0c3",
    "blue": "#285baf", "green": "#387955", "sage green": "#798e69",
    "black": "#292a33", "yellow": "#dca539", "pink": "#cc7289", "orange": "#d66a35",
    "purple": "#795189", "brown": "#774b38", "gray": "#858891", "grey": "#858891",
}
_COLOR = "|".join(sorted(_CERAMIC_COLORS, key=len, reverse=True))
_STYLE = r"realistic|photorealistic|detailed|traditional|classic|round|glossy|glazed|matte|ceramic|porcelain"
_TEAPOT = re.compile(rf"(?:(?:an?|the|{_COLOR}|{_STYLE})\s+)*tea[- ]?pot(?:\s+with\s+(.+))?", re.I)
_FEATURE = re.compile(rf"(?:(?:an?|the|curved|round|long|short|matching|{_COLOR})\s+)*(spout|lid|handle)", re.I)


def _color_from(text, default):
    match = re.search(rf"\b({_COLOR})\b", text)
    return _CERAMIC_COLORS[match[1]] if match else default


def _interpolate(points, count):
    from scipy.interpolate import PchipInterpolator

    controls = np.asarray(points, dtype="f8")
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(controls, axis=0), axis=1))]
    return PchipInterpolator(arc, controls)(np.linspace(0, arc[-1], count))


def _ring_mesh(rings):
    rows, columns, _ = rings.shape
    base = np.arange(rows * columns).reshape(rows, columns)
    following = np.roll(base, -1, axis=1)
    first = np.stack((base[:-1], following[:-1], base[1:]), axis=-1)
    second = np.stack((following[:-1], following[1:], base[1:]), axis=-1)
    triangles = np.concatenate((first.reshape(-1, 3), second.reshape(-1, 3)))
    vertices, merged = np.unique(rings.reshape(-1, 3).round(7), axis=0, return_inverse=True)
    triangles = merged[triangles]
    keep = ((triangles[:, 0] != triangles[:, 1]) & (triangles[:, 1] != triangles[:, 2])
            & (triangles[:, 2] != triangles[:, 0]))
    return vertices.astype("f4"), triangles[keep].astype("i4")


def _lathe(profile, count):
    radius, height = _interpolate(profile, count).T
    angle = np.linspace(0, 2 * np.pi, 72, endpoint=False)
    rings = np.stack((radius[:, None] * np.cos(angle), radius[:, None] * np.sin(angle),
                      np.broadcast_to(height[:, None], (count, len(angle)))), axis=-1)
    return _ring_mesh(rings)


def _tube_rings(centers, radius):
    tangent = np.gradient(centers, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    transverse = np.array([0.0, 1.0, 0.0])
    frame = np.cross(tangent, transverse)
    angle = np.linspace(0, 2 * np.pi, 44, endpoint=False)
    circle = np.cos(angle)[None, :, None] * transverse + np.sin(angle)[None, :, None] * frame[:, None]
    return centers[:, None, :] + radius[:, None, None] * circle


def _spout(length):
    from scipy.interpolate import PchipInterpolator

    centers = _interpolate([
        (.97, 0, .58), (1.19, 0, .67), (1.45, 0, .79), (1.64, 0, 1.01),
        (1.77, 0, 1.32), (1.95, 0, 1.55), (2.10, 0, 1.63),
    ], 48)
    centers[:, 0] = .97 + (centers[:, 0] - .97) * length
    path = np.linspace(0.0, 1.0, len(centers))
    radius = PchipInterpolator([0, .25, .52, .78, .94, 1], [.23, .21, .18, .137, .14, .168])(path)
    outer = _tube_rings(centers, radius)
    inner = _tube_rings(centers, radius - .043)
    return _ring_mesh(np.concatenate((outer, inner[::-1], outer[:1])))


def _handle():
    angle = np.linspace(0, np.pi, 58)
    centers = np.column_stack((-.94 - .90 * np.sin(angle), np.zeros(len(angle)), .77 + .46 * np.cos(angle)))
    radius = .115 + .046 * (1 - np.sin(angle))
    rings = _tube_rings(centers, radius)
    start = np.broadcast_to(centers[0], rings[:1].shape)
    end = np.broadcast_to(centers[-1], rings[-1:].shape)
    return _ring_mesh(np.concatenate((start, rings, end)))


def _component(ident, label, mesh, color, gloss, description):
    vertices, triangles = mesh
    low, high = vertices.min(axis=0), vertices.max(axis=0)
    center = (low + high) / 2
    size = high - low
    rgb = np.asarray([int(color[i:i + 2], 16) for i in (1, 3, 5)], dtype="f4") / 255
    part = Part(ident, label, *map(float, center), width=float(size[0]), depth=float(size[1]),
                height=float(size[2]), color=color, detail=description)
    surface = Surface(vertices - center, triangles, mesh_normals(vertices, triangles),
                      np.broadcast_to(rgb, vertices.shape).copy(), gloss=gloss)
    return part, (ident, surface)


def model_template(subject):
    """Match requests the available geometry can represent, including their color and finish."""
    text = " ".join(str(subject or "").casefold().split()).rstrip(".!?")
    match = _TEAPOT.fullmatch(text)
    if not match:
        return None
    features = {}
    if match[1]:
        for requested in re.split(r",\s*(?:and\s+)?|\s+and\s+", match[1]):
            feature = _FEATURE.fullmatch(requested.strip())
            if not feature:
                return None
            features[feature[1]] = requested
    body_color = _color_from(text.split(" with ", 1)[0], _CERAMIC_COLORS["red"])
    gloss = 0.14 if re.search(r"\bmatte\b", text) else 0.95
    body = _lathe([
        (0, .06), (.65, .06), (.70, .018), (.78, .018), (.80, .092), (.89, .15),
        (1.05, .31), (1.17, .55), (1.20, .82), (1.15, 1.06), (1.01, 1.27),
        (.84, 1.40), (.73, 1.45), (.70, 1.55), (.66, 1.58), (.61, 1.55),
        (.60, 1.45), (.80, 1.33), (.97, 1.15), (1.06, .93), (1.08, .67),
        (1.00, .42), (.83, .27), (.60, .23), (0, .23),
    ], 90)
    lid = _lathe([
        (0, 1.53), (.58, 1.53), (.62, 1.51), (.66, 1.53), (.73, 1.57),
        (.74, 1.61), (.70, 1.65), (.61, 1.68), (.45, 1.74), (.28, 1.79),
        (.16, 1.81), (.115, 1.86), (.145, 1.90), (.19, 1.94), (.19, 1.99),
        (.155, 2.025), (.095, 2.044), (0, 2.05),
    ], 75)
    spout = features.get("spout", "")
    length = 1.23 if "long" in spout else 0.82 if "short" in spout else 1.0
    parts, surfaces = zip(
        _component("body", "Ceramic body", body, body_color, gloss, "Rounded vessel with a foot ring and an inner wall."),
        _component("lid", "Lid and knob", lid, _color_from(features.get("lid", ""), body_color), gloss, "Seated lid with a raised ceramic knob."),
        _component("spout", "Open pouring spout", _spout(length), _color_from(spout, body_color), gloss, "Tapered curved spout with an open lip and an inner wall."),
        _component("handle", "Loop handle", _handle(), _color_from(features.get("handle", ""), body_color), gloss, "Curved grip joined at the shoulder and lower body."),
    )
    finish = "Matte" if gloss < 0.2 else "Glazed"
    return Scene("Ceramic teapot", f"{finish} ceramic study with an inspectable body, lid, pouring spout and handle.",
                 parts, view=(-69, 16), surfaces=surfaces)
