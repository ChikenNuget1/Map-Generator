"""Voronoi cell mesh.

Points are laid out on a jittered hexagonal grid (even spacing without the cost of
Lloyd relaxation). A frame of ghost points outside the map bounds guarantees every
real cell is a closed polygon.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.spatial import Voronoi


@dataclass
class Mesh:
    width: float
    height: float
    points: np.ndarray          # (n, 2) cell centres
    vertices: np.ndarray        # (m, 2) polygon vertices, shared between cells
    polygons: list[list[int]]   # vertex indices per cell, ordered around the centre
    neighbors: list[list[int]]
    edges: np.ndarray           # (e, 4) int32: cell_a, cell_b, vertex_1, vertex_2
    area: np.ndarray            # (n,) in map units²
    spacing: float

    @property
    def n(self) -> int:
        return len(self.points)

    def to_json(self) -> dict:
        return {
            "width": self.width, "height": self.height, "spacing": self.spacing,
            "points": np.round(self.points, 3).tolist(),
            "vertices": np.round(self.vertices, 3).tolist(),
            "polygons": self.polygons,
            "neighbors": self.neighbors,
            "edges": self.edges.tolist(),
            "area": np.round(self.area, 4).tolist(),
        }

    @classmethod
    def from_json(cls, d: dict) -> "Mesh":
        return cls(
            width=d["width"], height=d["height"], spacing=d["spacing"],
            points=np.array(d["points"], dtype=float),
            vertices=np.array(d["vertices"], dtype=float),
            polygons=d["polygons"], neighbors=d["neighbors"],
            edges=np.array(d["edges"], dtype=np.int32).reshape(-1, 4),
            area=np.array(d["area"], dtype=float),
        )


def build_mesh(n_cells: int, width: float, height: float, rng: np.random.Generator) -> Mesh:
    spacing = math.sqrt(width * height / (n_cells * 0.8660254))
    cols = max(4, int(round(width / spacing)))
    rows = max(4, int(round(height / (spacing * 0.8660254))))
    dx, dy = width / cols, height / rows

    r, c = np.meshgrid(np.arange(rows), np.arange(cols), indexing="ij")
    x = (c + 0.25 + 0.5 * (r % 2)) * dx
    y = (r + 0.5) * dy
    pts = np.stack([x.ravel(), y.ravel()], axis=1).astype(float)
    pts += rng.uniform(-0.33, 0.33, pts.shape) * np.array([dx, dy])
    pts[:, 0] = np.clip(pts[:, 0], 0.01 * dx, width - 0.01 * dx)
    pts[:, 1] = np.clip(pts[:, 1], 0.01 * dy, height - 0.01 * dy)
    n = len(pts)

    gx = np.arange(-1, cols + 2) * dx
    gy = np.arange(-1, rows + 2) * dy
    ghosts = np.concatenate([
        np.stack([gx, np.full_like(gx, -0.9 * dy)], 1),
        np.stack([gx, np.full_like(gx, height + 0.9 * dy)], 1),
        np.stack([np.full_like(gy, -0.9 * dx), gy], 1),
        np.stack([np.full_like(gy, width + 0.9 * dx), gy], 1),
    ])
    vor = Voronoi(np.concatenate([pts, ghosts]))

    remap: dict[int, int] = {}
    new_vertices: list[tuple[float, float]] = []

    def vid(v: int) -> int:
        if v not in remap:
            vx, vy = vor.vertices[v]
            remap[v] = len(new_vertices)
            new_vertices.append((min(max(vx, 0.0), width), min(max(vy, 0.0), height)))
        return remap[v]

    polygons: list[list[int]] = []
    for i in range(n):
        region = [v for v in vor.regions[vor.point_region[i]] if v >= 0]
        polygons.append([vid(v) for v in region])
    vertices = np.array(new_vertices, dtype=float)

    # order vertices by angle around the cell centre (robust against clamping)
    for i, poly in enumerate(polygons):
        if len(poly) < 3:
            continue
        cx, cy = pts[i]
        ang = np.arctan2(vertices[poly, 1] - cy, vertices[poly, 0] - cx)
        polygons[i] = [poly[j] for j in np.argsort(ang)]

    neighbors: list[list[int]] = [[] for _ in range(n)]
    edges: list[tuple[int, int, int, int]] = []
    for (a, b), (v1, v2) in zip(vor.ridge_points, vor.ridge_vertices):
        if a >= n or b >= n or v1 < 0 or v2 < 0:
            continue
        neighbors[a].append(int(b))
        neighbors[b].append(int(a))
        edges.append((int(a), int(b), vid(v1), vid(v2)))
    if len(new_vertices) != len(vertices):
        vertices = np.array(new_vertices, dtype=float)
    for nb in neighbors:
        nb.sort()

    area = np.zeros(n)
    for i, poly in enumerate(polygons):
        if len(poly) >= 3:
            px, py = vertices[poly, 0], vertices[poly, 1]
            area[i] = 0.5 * abs(np.dot(px, np.roll(py, 1)) - np.dot(py, np.roll(px, 1)))

    return Mesh(width=width, height=height, points=pts, vertices=vertices, polygons=polygons,
                neighbors=neighbors, edges=np.array(edges, dtype=np.int32).reshape(-1, 4),
                area=area, spacing=spacing)
