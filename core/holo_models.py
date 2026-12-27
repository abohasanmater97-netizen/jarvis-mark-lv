"""Offline models and small read-only data sources for Holo Screen."""

import math
from dataclasses import replace

from core.scene_data import Link, Part, Scene, SceneState


def engine(t=0.97):
    """Single cylinder slider-crank. The rod has constant length at every angle."""
    r, length = 0.67, 2.26
    x, z = r * math.sin(t), r * math.cos(t)
    top = z + math.sqrt(length**2 - x * x)
    angle = -math.degrees(math.asin(x / length))
    steel, blue, gold, dark = "#9dcce1", "#2accdf", "#ffb44e", "#39637d"
    parts = [
        Part(
            "piston",
            "Piston",
            0,
            0,
            top,
            "cylinder",
            1.52,
            1.52,
            1.02,
            steel,
            "Expanding gas pushes the piston down the cylinder. The connecting rod transmits this force to the crank.",
            1.05,
        ),
        Part(
            "rod",
            "Connecting rod",
            x / 2,
            0,
            (z + top) / 2,
            "box",
            0.29,
            0.28,
            length,
            blue,
            "The rod pivots at both ends. Its fixed length constrains the piston to slide as the crank turns.",
            0.12,
            ry=angle,
        ),
        Part(
            "crank",
            "Crankpin",
            x,
            0,
            z,
            "cylinder",
            0.52,
            0.52,
            1.12,
            gold,
            "This offset journal carries the big end of the connecting rod and travels in a circle.",
            -0.66,
            rx=90,
        ),
        Part(
            "axis",
            "Crankshaft",
            0,
            0,
            0,
            "cylinder",
            0.42,
            0.42,
            2.66,
            steel,
            "The main shaft delivers the turning motion to the rest of the drivetrain.",
            -0.66,
            rx=90,
        ),
        Part(
            "pin",
            "Wrist pin",
            0,
            0,
            top,
            "cylinder",
            0.32,
            0.32,
            1.64,
            gold,
            "The wrist pin makes a pivot between the connecting rod and the piston.",
            1.05,
            rx=90,
        ),
        Part(
            "wheel",
            "Flywheel",
            0,
            1.04,
            0,
            "cylinder",
            2.48,
            2.48,
            0.25,
            dark,
            "The flywheel stores rotational energy, smoothing fluctuations in crankshaft speed.",
            -0.66,
            rx=90,
        ),
        Part(
            "rim",
            "Flywheel rim",
            0,
            0.935,
            0,
            "torus",
            2.49,
            2.49,
            0.36,
            blue,
            "Mass near the rim contributes strongly to rotational inertia.",
            -0.66,
            rx=90,
        ),
    ]
    for ident, label, radius, depth, plane, tint in (
        ("crown", "Piston crown", 1.42, 0.045, 0.526, "#bdd4de"),
        ("bowl", "Crown recess", 1.05, 0.018, 0.553, dark),
        ("face", "Combustion face", 0.91, 0.014, 0.565, steel),
        ("skirt", "Lower skirt", 1.55, 0.055, -0.465, blue),
    ):
        parts.append(
            Part(
                ident,
                label,
                0,
                0,
                top + plane,
                "cylinder",
                radius,
                radius,
                depth,
                tint,
                "The crown receives gas pressure. The skirt guides the piston in the bore.",
                1.05,
            )
        )
    for ident, label, xx, yy, zz, diameter, depth, tint, layer in (
        ("bushing", "Pin bushing", 0, -0.745, top, 0.43, 0.082, dark, 1.05),
        ("retainer", "Pin retainer", 0, -0.83, top, 0.22, 0.03, steel, 1.05),
        ("bore", "Pin bore", 0, -0.85, top, 0.135, 0.02, "#132f44", 1.05),
        ("bigend", "Big end bearing", x, 0, z, 0.73, 0.36, steel, 0.12),
        ("endcap", "Bearing cap", x, -0.56, z, 0.37, 0.08, dark, -0.66),
        ("capnut", "Cap fastener", x, -0.612, z, 0.19, 0.05, steel, -0.66),
        ("collar", "Shaft collar", 0, -0.87, 0, 0.58, 0.15, dark, -0.66),
        ("seal", "Crankshaft seal", 0, -0.96, 0, 0.52, 0.05, gold, -0.66),
        ("hub", "Hub bore", 0, -1.335, 0, 0.265, 0.05, dark, -0.66),
        ("recess", "Flywheel recess", 0, 0.894, 0, 1.58, 0.08, "#152e42", -0.66),
    ):
        parts.append(
            Part(
                ident,
                label,
                xx,
                yy,
                zz,
                "cylinder",
                diameter,
                diameter,
                depth,
                tint,
                "Detail of the illustrated slider-crank assembly.",
                layer,
                rx=90,
            )
        )
    for i in range(3):
        parts.append(
            Part(
                f"ring{i}",
                ("Top compression ring", "Second ring", "Oil control ring")[i],
                0,
                0,
                top + 0.34 - i * 0.13,
                "cylinder",
                1.57,
                1.57,
                0.064,
                gold if i == 0 else dark,
                "Piston rings seal combustion gases and help regulate the oil film on the cylinder wall.",
                1.05,
            )
        )
    for sign, side in ((-1, "Front"), (1, "Rear")):
        parts.append(
            Part(
                side,
                side + " crank web",
                x * 0.17,
                sign * 0.36,
                z * 0.17,
                "box",
                0.63,
                0.22,
                1.62,
                dark,
                "The web connects the crankpin to the main shaft.",
                -0.66,
                ry=math.degrees(t),
            )
        )
        parts.append(
            Part(
                side + "hub",
                side + " bearing",
                0,
                sign * 0.52,
                0,
                "cylinder",
                0.68,
                0.68,
                0.16,
                blue,
                "A journal bearing supports the rotating shaft.",
                -0.66,
                rx=90,
            )
        )
    for i in range(8):
        a = t + i * math.pi / 4
        parts.append(
            Part(
                f"bolt{i}",
                "Flywheel fastener",
                0.69 * math.sin(a),
                0.785,
                0.69 * math.cos(a),
                "cylinder",
                0.12,
                0.12,
                0.15,
                steel,
                "The fasteners secure the wheel to its hub.",
                -0.66,
                rx=90,
            )
        )
    return Scene(
        "Single-cylinder engine",
        "Slider-crank study • illustrated moving assembly",
        tuple(parts),
        view=(-57, 19),
    )


def explode_layers(scene):
    if not any(part.layer for part in scene.parts) and len(scene.parts) > 1:
        parts = sorted(scene.parts, key=lambda p: p.z)
        layers = {p.id: 3 * (n / (len(parts) - 1) - 0.5) for n, p in enumerate(parts)}
        return replace(scene, parts=tuple(replace(p, layer=layers[p.id]) for p in scene.parts))
    return scene


def connect(scene, a, b):
    if a == b or any({edge.start, edge.end} == {a, b} for edge in scene.links):
        return scene
    return replace(scene, links=scene.links + (Link(f"holo-{len(scene.links)}", a, b, "Concept link"),))


def sketch_solid(image):
    """Extrude the largest drawn outline with closed sides and triangulated caps."""
    import cv2
    import numpy as np

    image = image.convertToFormat(image.Format.Format_RGBA8888)
    mask = np.frombuffer(image.constBits().asstring(image.sizeInBytes()), np.uint8).reshape(
        image.height(), image.width(), 4
    )[:, :, 3]
    outlines, _ = cv2.findContours((mask > 90).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not outlines:
        raise ValueError("Draw a closed outline first.")
    outer = max(outlines, key=cv2.contourArea)
    points = cv2.approxPolyDP(outer, max(2, cv2.arcLength(outer, True) * 0.004), True)[:, 0].astype(float)
    if len(points) < 3 or len(points) > 160 or cv2.contourArea(outer) < 450:
        raise ValueError("Try a larger, simpler closed shape.")
    points[:, 1] *= -1
    points -= (points.max(axis=0) + points.min(axis=0)) / 2
    points *= 4 / max(np.ptp(points, axis=0))
    if cv2.contourArea(points.astype("f"), oriented=True) < 0:
        points = points[::-1]

    def cross(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    low = [(x, y, -0.46) for x, y in points]
    high = [(x, y, 0.46) for x, y in points]
    faces = [(low[i - 1], low[i], high[i], high[i - 1]) for i in range(len(low))]
    ids = list(range(len(low)))
    while len(ids) > 2:
        for i, b in enumerate(ids):
            a, c = ids[i - 1], ids[(i + 1) % len(ids)]
            if cross(high[a], high[b], high[c]) <= 1e-8:
                continue
            if any(
                all(cross(high[u], high[v], high[j]) >= -1e-8 for u, v in ((a, b), (b, c), (c, a)))
                for j in ids
                if j not in (a, b, c)
            ):
                continue
            faces.extend(((high[a], high[b], high[c]), (low[c], low[b], low[a])))
            ids.pop(i)
            break
        else:
            raise ValueError("Try a closed shape without crossings.")
    width, depth = np.ptp(points, axis=0)
    part = Part(
        "solid",
        "Extruded outline",
        width=width,
        depth=depth,
        height=0.92,
        color="#42c7da",
        detail="This solid follows the largest outer silhouette on the whiteboard. Holes are filled.",
    )
    return Scene("Sketch extrusion", "Whiteboard • outer silhouette", (part,), mesh=("solid", tuple(faces)))


def memory_map():
    from actions.intelligence import memory_graph

    return SceneState().apply(memory_graph())[0]


def mission():
    from core import personal_brief

    sections, errors = personal_brief.collect(personal_brief.settings())
    return [(str(title), str(entry)) for title, items in sections.items() for entry in items[:8]] + list(
        errors.items()
    )


def scan_objects(image):
    """Only model weights are fetched. The input image stays on this machine."""
    import hashlib
    import os
    from pathlib import Path

    import mediapipe as mp
    import numpy as np
    import requests

    url = "https://storage.googleapis.com/mediapipe-models/object_detector/efficientdet_lite0/float32/1/efficientdet_lite0.tflite"
    digest = "40338edf5ec70d43e318b0a716a84d4564cd1802759a7a07170c7e43796dbf58"
    path = (
        Path(os.getenv("LOCALAPPDATA", str(Path.home() / ".cache")))
        / "MARK LV"
        / "Holo"
        / "efficientdet_lite0.tflite"
    )
    if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        response = requests.get(url, timeout=18)
        response.raise_for_status()
        if hashlib.sha256(response.content).hexdigest() != digest:
            raise ValueError("Model verification failed")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.content)
    rgb = image.convertToFormat(image.Format.Format_RGB888)
    raw = np.frombuffer(rgb.constBits().asstring(rgb.sizeInBytes()), np.uint8).reshape(
        rgb.height(), rgb.bytesPerLine()
    )
    data = np.ascontiguousarray(raw[:, : rgb.width() * 3].reshape(rgb.height(), rgb.width(), 3))
    options = mp.tasks.vision.ObjectDetectorOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(path)), max_results=6, score_threshold=0.42
    )
    with mp.tasks.vision.ObjectDetector.create_from_options(options) as detector:
        detections = detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=data)).detections
    result = []
    for d in detections:
        b, c = d.bounding_box, d.categories[0]
        result.append(
            (
                c.category_name,
                c.score,
                b.origin_x / rgb.width(),
                b.origin_y / rgb.height(),
                b.width / rgb.width(),
                b.height / rgb.height(),
            )
        )
    return result
