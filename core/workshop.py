"""Dimensioned local CAD, immutable revisions and slicer handoff."""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

from core.scene_data import Part, Scene

ROOT = Path(__file__).resolve().parent.parent / "memory" / "workshop"
_LOCK = threading.RLock()
TEMPLATES = ("plate", "enclosure", "bracket")
DEFAULTS = {
    "plate": (80, 55, 4, 3, 4),
    "enclosure": (88, 63, 28, 3, 0),
    "bracket": (70, 48, 45, 5, 5),
}
FIELDS = ("width", "depth", "height", "wall", "hole")


def _project(name):
    key = re.sub(r"[^\w]+", "-", str(name).casefold()).strip("-_")[:65]
    if not key:
        raise ValueError("Give the CAD project a name.")
    if re.fullmatch(r"con|prn|aux|nul|com[1-9]|lpt[1-9]", key):
        key = "project-" + key
    return ROOT / key


def revisions(name):
    folder = _project(name)
    return sorted((path for path in folder.glob("r[0-9]*") if (path / "design.json").is_file()),
                  key=lambda path: int(path.name[1:]))


def revision(name, number=None):
    options = revisions(name)
    if not options:
        raise ValueError("Create the CAD project first.")
    if number is None:
        return options[-1]
    path = _project(name) / f"r{int(number):04d}"
    if path not in options:
        raise ValueError(f"CAD revision {number} could not be found.")
    return path


def _dimensions(template, data):
    if template not in TEMPLATES:
        raise ValueError("Choose a plate, enclosure or bracket.")
    dimensions = {}
    for key, default in zip(FIELDS, DEFAULTS[template]):
        raw = data.get(key, default)
        minimum = 0 if key == "hole" else 0.8
        value = float(raw)
        if isinstance(raw, bool) or not math.isfinite(value) or not minimum <= value <= 500:
            raise ValueError(f"{key.capitalize()} must be between {minimum:g} and 500 mm.")
        dimensions[key] = value
    w, d, h, wall, hole = dimensions.values()
    if template in {"enclosure", "bracket"} and (wall >= h or 2.8 * wall >= min(w, d)):
        raise ValueError("The wall is too thick for these outer dimensions.")
    if template == "enclosure" and hole:
        raise ValueError("The open-top enclosure template uses solid walls. Choose a plate or bracket for mounting holes.")
    if hole * 4 >= min(w, d - (wall if template == "bracket" else 0)):
        raise ValueError("The mounting hole diameter is too large for the base.")
    return dimensions


def _solid(template, values):
    from build123d import Align, Box, Cylinder, Pos

    w, d, h, wall, hole = (values[key] for key in FIELDS)
    align = (Align.CENTER, Align.CENTER, Align.MIN)
    if template == "enclosure":
        return Box(w, d, h, align=align) - Pos(0, 0, wall) * Box(w - 2 * wall, d - 2 * wall, h, align=align)
    thickness = wall if template == "bracket" else h
    body = Box(w, d, thickness, align=align)
    if template == "bracket":
        body += Pos(0, (d - wall) / 2, 0) * Box(w, wall, h, align=align)
    if hole:
        for x in (-w * 0.29, w * 0.29):
            for y in (-d * 0.26, d * 0.20):
                body -= Pos(x, y, -0.5) * Cylinder(hole / 2, thickness + 1, align=align)
    return body


def _preview(spec, body):
    points, triangles = body.tessellate(0.18)
    w, d, h = (spec["dimensions"][key] for key in FIELDS[:3])
    scale = 5 / max(w, d, h)
    vertices = tuple((point.X * scale, point.Y * scale, (point.Z - h / 2) * scale) for point in points)
    faces = tuple(tuple(vertices[index] for index in triangle) for triangle in triangles)
    description = f'{spec["template"].capitalize()} · {w:g} × {d:g} × {h:g} mm · revision {spec["revision"]}'
    model = Part("solid", spec["name"][:64], width=w * scale, depth=d * scale, height=h * scale,
                 color="#78b8c9", detail=description)
    return Scene(spec["name"], description, (model,), mesh=(model.id, faces))


def open_design(name, number=None):
    path = revision(name, number)
    spec = json.loads((path / "design.json").read_text(encoding="utf-8"))
    return path, _preview(spec, _solid(spec["template"], spec["dimensions"]))


def import_model(source):
    path = Path(source).expanduser().resolve()
    suffix = path.suffix.casefold()
    if suffix not in {".step", ".stp", ".brep", ".stl", ".glb"} or not path.is_file():
        raise ValueError("Choose a local STEP, STL, BREP or GLB model.")
    if path.stat().st_size > 30_000_000:
        raise ValueError("Choose a CAD file smaller than 30 MB for the in-dashboard preview.")
    if suffix == ".glb":
        from core.gltf_models import import_glb

        return import_glb(path)
    from build123d import import_brep, import_step, import_stl

    loader = {".step": import_step, ".stp": import_step, ".brep": import_brep, ".stl": import_stl}[suffix]
    body = loader(path)
    bounds = body.bounding_box()
    width, depth, height = tuple(bounds.size)
    origin = tuple(bounds.center())
    points, triangles = body.tessellate(max(width, depth, height, 1) / 500)
    if not triangles or len(triangles) > 20000:
        raise ValueError("The CAD preview needs a model with 1 to 20,000 display triangles.")
    size = max(width, depth, height, 0.01)
    scale = 5 / size
    vertices = tuple(tuple((value - mid) * scale for value, mid in zip(point, origin)) for point in points)
    faces = tuple(tuple(vertices[index] for index in triangle) for triangle in triangles)
    info = f"{path.suffix[1:].upper()} model · {width:.2f} × {depth:.2f} × {height:.2f} model units"
    part = Part("imported", path.stem[:64], width=max(0.01, width * scale), depth=max(0.01, depth * scale),
                height=max(0.01, height * scale), color="#80acc0", detail=info)
    return Scene(path.stem[:72], info, (part,), mesh=(part.id, faces))


def save_design(name, template="", dimensions=None, *, update=False, restore=None):
    from build123d import export_step, export_stl

    name = " ".join(str(name).split())[:72]
    folder = _project(name)
    with _LOCK:
        previous = revisions(name)
        if update or restore is not None:
            source = revision(name, restore)
            old = json.loads((source / "design.json").read_text(encoding="utf-8"))
            template = template or old["template"]
            dimensions = old["dimensions"] | (dimensions or {})
        template = template or "plate"
        values = _dimensions(template, dimensions or {})
        number = (int(previous[-1].name[1:]) + 1) if previous else 1
        spec = {"name": name, "template": template, "dimensions": values, "revision": number}
        solid = _solid(template, values)
        if not solid.is_valid or solid.volume <= 0 or len(solid.solids()) != 1:
            raise ValueError("The design did not produce one valid solid.")
        preview = _preview(spec, solid)
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"r{number:04d}"
        with tempfile.TemporaryDirectory(dir=folder) as temporary:
            stage = Path(temporary) / "revision"
            stage.mkdir()
            if not export_step(solid, stage / "model.step") or not export_stl(solid, stage / "model.stl"):
                raise ValueError("The CAD library could not export the revision.")
            if any((stage / filename).stat().st_size == 0 for filename in ("model.step", "model.stl")):
                raise ValueError("The CAD export was empty.")
            (stage / "design.json").write_text(json.dumps(spec, indent=2), encoding="utf-8")
            stage.rename(target)
    return target, preview


def _find_slicer(executables):
    roots = [Path(os.environ[key]) for key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA") if os.environ.get(key)]
    folders = ("Prusa3D/PrusaSlicer", "PrusaSlicer", "Programs/Prusa3D/PrusaSlicer", "Programs/PrusaSlicer",
               "OrcaSlicer", "Bambu Studio", "UltiMaker Cura")
    for exe in executables:
        command = shutil.which(exe) or next(
            (str(root / folder / exe) for root in roots for folder in folders if (root / folder / exe).is_file()), "")
        if not command and exe.startswith("prusa-slicer") and os.environ.get("LOCALAPPDATA"):
            portable = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "PrusaSlicer"
            command = next(iter(sorted(portable.glob(f"PrusaSlicer-*/{exe}"), reverse=True)), "")
        if command:
            return Path(command)
    return None


def open_slicer(path):
    """Launch a locally installed slicer with the exported STL loaded."""
    command = _find_slicer(("prusa-slicer.exe", "orca-slicer.exe", "bambu-studio.exe", "UltiMaker-Cura.exe"))
    if command:
        subprocess.Popen([str(command), str(path)])
        return command.stem
    raise ValueError(f"The STL is ready at {path}. Install or connect a slicer to prepare a printer job.")


def slice_preview(name, number=None):
    """Run only a local, generic slice for visualization and estimated time."""
    from core.print_preview import read_toolpath

    path = revision(name, number)
    command = _find_slicer(("prusa-slicer-console.exe", "prusa-slicer.exe"))
    if not command:
        raise ValueError("The print preview needs the local PrusaSlicer executable.")
    with tempfile.TemporaryDirectory() as temp:
        generated = Path(temp) / "preview.gcode"
        try:
            result = subprocess.run([str(command), "--datadir", str(Path(temp) / "profile"),
                                     "--export-gcode", "--output", str(generated), str(path / "model.stl")],
                                    cwd=temp, capture_output=True, timeout=120, check=False)
        except subprocess.TimeoutExpired:
            raise ValueError("The local print preview timed out.") from None
        if result.returncode or not generated.is_file():
            raise ValueError("PrusaSlicer could not estimate this model using the generic preview profile.")
        return read_toolpath(generated, name)
