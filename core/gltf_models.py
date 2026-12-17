"""Turn glTF meshes and their material colors into inspectable scene parts."""
from __future__ import annotations

from io import BytesIO

import numpy as np

from core.scene_data import Part, Scene, Surface
from core.scene_geometry import mesh_normals

_Y_UP_TO_Z_UP = np.array(((1, 0, 0), (0, 0, 1), (0, -1, 0)))


def import_glb(path):
    import trimesh

    data = path.read_bytes()
    if data[:8] != b"glTF\x02\x00\x00\x00":
        raise ValueError("Choose a valid binary glTF 2 model (.glb).")
    # BytesIO prevents resolving references relative to another local directory.
    loaded = trimesh.load_scene(BytesIO(data), file_type="glb", allow_remote=False, process=False)
    return mesh_scene(loaded, path.stem[:72] or "Imported GLB")


def mesh_scene(loaded, title, *, source=""):
    import trimesh
    from fast_simplification import simplify
    from scipy.spatial import cKDTree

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
        visual = mesh.visual.to_color() if mesh.visual.kind == "texture" else mesh.visual
        if visual.kind in {"vertex", "face"}:
            colors = np.asarray(visual.vertex_colors[:, :3], dtype="f4") / 255
        else:
            colors = np.broadcast_to(np.asarray((135, 183, 196), dtype="f4") / 255, vertices.shape)
        name = " ".join(str(label).split())[:64]
        meshes.append((name, vertices, faces, colors))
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
    parts, surfaces = [], []
    for i, (name, vertices, faces, colors) in enumerate(meshes, 1):
        node_min, node_max = vertices.min(axis=0), vertices.max(axis=0)
        position = (node_max + node_min - 2 * origin) * (scale / 2)
        width, depth, height = np.maximum((node_max - node_min) * scale, 0.015)
        ident = f"node-{i}"
        vertex = np.ascontiguousarray((vertices - origin) * scale - position)
        budget = max(24, 35_000 * len(faces) // faces_total)
        if len(faces) > budget:
            originals = vertex
            vertex, faces = simplify(vertex, np.ascontiguousarray(faces, dtype=np.int32), target_count=budget)
            _, indices = cKDTree(originals).query(vertex)
            colors = colors[indices]
        rgb = np.uint8(np.clip(np.median(colors, axis=0), 0, 1) * 255)
        color = "#" + "".join(f"{value:02x}" for value in rgb)
        size = " × ".join(f"{size * 1000:.1f}" for size in node_max - node_min)
        parts.append(Part(ident, name or f"Part {i}", *map(float, position), width=float(width),
                          depth=float(depth), height=float(height), color=color, detail=f"glTF bounds {size} mm."))
        points = vertex.astype("f4")
        surfaces.append((ident, Surface(points, faces.astype("i4"), mesh_normals(points, faces), colors)))
    detail = f"{len(parts)} mesh parts · surface colors from the glTF material · dimensions from glTF scale."
    if source:
        detail = f"{source} {detail}"
    return Scene(title, detail, tuple(parts), surfaces=tuple(surfaces))
