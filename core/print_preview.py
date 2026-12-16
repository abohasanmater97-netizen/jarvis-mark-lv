"""Render representative extrusion paths and the slicer's estimated time."""
import math
import re
from collections import defaultdict

from core.scene_data import Scene

WORD = re.compile(r"([XYZE])(-?(?:\d+(?:\.\d*)?|\.\d+))")


def read_toolpath(path, name):
    if path.stat().st_size > 30_000_000:
        raise ValueError("This slice is too large for the dashboard preview. Open it in the slicer.")
    points = {axis: 0.0 for axis in "XYZE"}
    layers = defaultdict(list)
    eta = "unavailable"
    relative_xyz = relative_e = False
    segments = 0
    with path.open(encoding="utf-8", errors="replace") as source:
        for line in source:
            line = line.strip()
            if line.startswith("; estimated printing time (normal mode) = "):
                eta = line.split("=", 1)[-1].strip()[:45]
            code, _, _ = line.partition(";")
            command = code.split(maxsplit=1)[0] if code else ""
            if command == "M82":
                relative_e = False
            elif command == "M83":
                relative_e = True
            elif command in {"G90", "G91"}:
                relative_xyz = command == "G91"
                relative_e = relative_xyz
            elif command == "G92":
                points.update((axis, float(value)) for axis, value in WORD.findall(code))
            elif command in {"G0", "G1"}:
                before = tuple(points[axis] for axis in "XYZ")
                e = points["E"]
                for axis, value in WORD.findall(code):
                    relative = relative_e if axis == "E" else relative_xyz
                    points[axis] = float(value) + (points[axis] if relative else 0)
                after = tuple(points[axis] for axis in "XYZ")
                if points["E"] - e > 0.0001 and before[:2] != after[:2] and before[2] == after[2]:
                    layers[round(after[2], 3)].append((before, after))
                    segments += 1
                    if segments >= 300_000:
                        raise ValueError("This slice is too complex for the dashboard preview. Open it in the slicer.")
    if not segments:
        raise ValueError("The slice does not contain any printable extrusion paths.")
    points = [point for layer in layers.values() for edge in layer for point in edge]
    low, high = (tuple(f(column) for column in zip(*points)) for f in (min, max))
    scale = 5 / max(1, *(b - a for a, b in zip(low, high)))
    center = tuple((a + b) / 2 for a, b in zip(low, high))
    selected = sorted(layers)
    step = max(1, math.ceil(len(selected) / 20))
    selected = sorted(set([*selected[::step], selected[-1]]))
    guides = []
    for layer in selected:
        edges = layers[layer]
        for edge in edges[::max(1, math.ceil(len(edges) / 85))]:
            guides.append(tuple(tuple((value - center[axis]) * scale for axis, value in enumerate(point))
                                for point in edge))
    detail = (f"{len(layers)} layers · slicer estimate {eta}. Generic preview profile. "
              "Select your real printer and material in the slicer before printing.")
    return Scene(f"Print preview · {name}", detail, (), guides=tuple(guides)), eta
