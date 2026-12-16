"""Import a self-contained binary glTF as scene parts with embedded materials."""
from __future__ import annotations

from io import BytesIO

import numpy as np

from core.scene_data import Part, Scene

_Y_UP_TO_Z_UP = np.array(((1, 0, 0), (0, 0, 1), (0, -1, 0)))


def import_glb(path):
    import trimesh
    from fast_simplification import simplify

    data = path.read_bytes()
    if data[:8] != b"glTF\x02\x00\x00\x00":
        raise ValueError("Choose a valid binary glTF 2 model (.glb).")
    # BytesIO prevents resolving references relative to another local directory.
    loaded = trimesh.load_scene(BytesIO(data), file_type="glb", allow_remote=False, process=False)
    if not 1 <= len(loaded.graph.nodes_geometry) <= 64:
        raise ValueError("The model needs between one and 64 mesh nodes.")
    meshes = []
    for label in loaded.graph.nodes_geometry:
        transform, key = loaded.graph[label]
        mesh = loaded.geometry[key]
        if not isinstance(mesh, trimesh.Trimesh) or not len(mesh.faces):
            continue
        vertices = trimesh.transform_points(mesh.vertices, transform) @ _Y_UP_TO_Z_UP
        if not np.isfinite(vertices).all():
            raise ValueError("The model contains invalid vertex coordinates.")
        faces = mesh.faces
        if np.linalg.det(transform[:3, :3]) < 0:
            faces = faces[:, ::-1]
        material = getattr(mesh.visual, "material", None)
        rgb = getattr(material, "main_color", (135, 183, 196))[:3]
        color = "#" + "".join(f"{int(value):02x}" for value in rgb)
        title = " ".join(str(label).split())[:64]
        meshes.append((title, vertices, faces, color))
    if not meshes:
        raise ValueError("The model contains no displayable triangles.")
    low = np.min([vertices.min(axis=0) for _, vertices, _, _ in meshes], axis=0)
    high = np.max([vertices.max(axis=0) for _, vertices, _, _ in meshes], axis=0)
    origin = (low + high) / 2
    extent = float(max(high - low))
    if not 1e-12 < extent < 1e14:
        raise ValueError("The model dimensions are outside the display range.")
    scale = 5 / extent
    faces_total = sum(len(faces) for _, _, faces, _ in meshes)
    if faces_total > 800_000:
        raise ValueError("Choose a GLB with up to 800,000 source triangles.")
    parts, geometry = [], []
    for i, (name, vertices, faces, color) in enumerate(meshes, 1):
        node_min, node_max = vertices.min(axis=0), vertices.max(axis=0)
        position = (node_max + node_min - 2 * origin) * (scale / 2)
        width, depth, height = np.maximum((node_max - node_min) * scale, 0.015)
        ident = f"node-{i}"
        vertex = np.ascontiguousarray((vertices - origin) * scale)
        budget = max(24, 12_000 * len(faces) // faces_total)
        if len(faces) > budget:
            vertex, faces = simplify(vertex, np.ascontiguousarray(faces, dtype=np.int32), target_count=budget)
        size = " × ".join(f"{size * 1000:.1f}" for size in node_max - node_min)
        parts.append(Part(ident, name or f"Part {i}", *map(float, position), width=float(width),
                          depth=float(depth), height=float(height), color=color, detail=f"GLB bounds {size} mm."))
        geometry.append((ident, tuple(tuple(tuple(point) for point in face) for face in vertex[faces])))
    detail = f"{len(parts)} mesh parts · embedded base material colours · dimensions from glTF scale."
    return Scene(path.stem[:72] or "Imported GLB", detail, tuple(parts), meshes=tuple(geometry))
