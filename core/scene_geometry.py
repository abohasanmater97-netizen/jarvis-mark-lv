"""Shared mesh finishing for generated and reconstructed scenes."""
from __future__ import annotations

import numpy as np


def mesh_normals(points, triangles):
    corners = points[triangles]
    face_normals = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    normals = np.zeros_like(points)
    for corner in triangles.T:
        np.add.at(normals, corner, face_normals)
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    return normals / np.maximum(lengths, 1e-12)


def finish_reconstruction(points, triangles, *, voxel_size):
    """Remove tiny detached fragments and smooth voxel noise while retaining rims and edges."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    edges = np.sort(np.concatenate((triangles[:, :2], triangles[:, 1:], triangles[:, ::2])), axis=1)
    edges = np.unique(edges, axis=0)
    size = len(points)
    adjacency = coo_matrix((np.ones(len(edges), dtype="f4"), edges.T), shape=(size, size)).tocsr()
    adjacency = adjacency + adjacency.T
    count, labels = connected_components(adjacency, directed=False)
    face_counts = np.bincount(labels[triangles[:, 0]], minlength=count)
    # The minimum stays small relative to the whole mesh so intentional detached
    # parts, such as a separate lid or a thin lever, survive.
    keep = face_counts[labels[triangles[:, 0]]] >= min(max(8, len(triangles) // 1_000), face_counts.max())
    rejected_fraction = 1.0 - float(keep.mean())
    degree = np.maximum(np.asarray(adjacency.sum(axis=1)).ravel(), 1)
    origin = points.copy()
    normals = mesh_normals(origin, triangles)
    alignment = np.einsum("ij,ij->i", normals, (adjacency @ normals) / degree[:, None])
    # Gentle steps on round surfaces, small steps across sharp corners.
    strength = np.clip((alignment - 0.45) / 0.50, 0.12, 1.0)[:, None]
    for step in (0.43, -0.45, 0.43, -0.45, 0.30, -0.31):
        laplacian = (adjacency @ points) / degree[:, None] - points
        points += step * laplacian * strength
    shift = points - origin
    length = np.maximum(np.linalg.norm(shift, axis=1, keepdims=True), 1e-12)
    points = origin + shift * np.minimum(1.0, (0.60 * voxel_size) / length)
    used, mapped = np.unique(triangles[keep], return_inverse=True)
    return points[used], mapped.reshape(-1, 3).astype("i4"), rejected_fraction
