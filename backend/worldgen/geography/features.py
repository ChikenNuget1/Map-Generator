"""Named geographic features: continents, islands, ranges, rivers, lakes, seas."""
from __future__ import annotations

import numpy as np

from ..graph import bfs_hops, connected_components, multi_source_bfs_labels
from ..model import Feature
from ..rng import Rng
from .mesh import Mesh


def _interior_cell(mesh: Mesh, cells: list[int]) -> int:
    """Cell of a region farthest (in hops) from the region's boundary."""
    mask = np.zeros(mesh.n, dtype=bool)
    mask[cells] = True
    boundary = [c for c in cells if any(not mask[nb] for nb in mesh.neighbors[c])]
    if not boundary:
        return cells[len(cells) // 2]
    hops = bfs_hops(mesh.neighbors, boundary, mask=mask)
    return int(cells[int(np.argmax(hops[cells]))])


def build_features(mesh: Mesh, water: np.ndarray, elevation_m: np.ndarray, ranges: list[list[int]],
                   rivers: list[dict], salt_flats: list[list[int]], n_continents: int, rng: Rng) -> dict:
    n = mesh.n
    features: list[Feature] = []

    def add(kind: str, cells: list[int], label_cell: int, **data) -> Feature:
        f = Feature(id=len(features), kind=kind, cells=[int(c) for c in cells], label_cell=int(label_cell), data=data)
        features.append(f)
        return f

    land = water == 0
    landmass = np.full(n, -1, dtype=np.int32)
    comps = sorted(connected_components(mesh.neighbors, land), key=len, reverse=True)
    for i, comp in enumerate(comps):
        if i < n_continents and len(comp) >= 40:
            kind = "continent"
        elif len(comp) >= 3:
            kind = "island"
        else:
            kind = None
        if kind:
            f = add(kind, comp, _interior_cell(mesh, comp), area_km2=float(mesh.area[comp].sum()))
            landmass[comp] = f.id
    # tiny islets join no named landmass but still need an id for grouping
    for comp in comps:
        if landmass[comp[0]] < 0:
            f = add("island", comp, comp[0], area_km2=float(mesh.area[comp].sum()), minor=True)
            landmass[comp] = f.id

    for path in ranges:
        hops = bfs_hops(mesh.neighbors, path, mask=land, limit=2)
        cells = [int(c) for c in np.where(hops >= 0)[0]]
        if len(cells) < 4:
            continue
        top = max(cells, key=lambda c: elevation_m[c])
        add("mountain_range", cells, path[len(path) // 2], peak_m=float(elevation_m[top]), peak_cell=int(top),
            spine=[int(c) for c in path], landmass=int(landmass[path[0]]))

    river_feature: dict[int, int] = {}
    for r in rivers:
        cells = r["cells"]
        if len(cells) < 4:
            continue
        pts = mesh.points[cells]
        length = float(np.sum(np.hypot(*np.diff(pts, axis=0).T))) + mesh.spacing * 0.5
        f = add("river", cells, cells[len(cells) // 2], length_km=round(length), outlet=r["outlet"],
                outlet_kind=r["outlet_kind"], parent_river=r["parent"], river_index=r["id"],
                source=cells[0], mouth=cells[-1], flux=r["max_flux"])
        river_feature[r["id"]] = f.id
    for f in features:
        if f.kind == "river":
            f.data["parent"] = river_feature.get(f.data.pop("parent_river"), -1)

    lake_mask = water == 2
    lake_of = np.full(n, -1, dtype=np.int32)
    for comp in connected_components(mesh.neighbors, lake_mask):
        if len(comp) >= 2:
            f = add("lake", comp, _interior_cell(mesh, comp), area_km2=float(mesh.area[comp].sum()))
            lake_of[comp] = f.id
    for comp in salt_flats:
        add("salt_flat", comp, comp[len(comp) // 2], area_km2=float(mesh.area[comp].sum()))

    # seas: segment the ocean into basins around spread-out seeds
    ocean = water == 1
    ocean_cells = np.where(ocean)[0]
    sea_region = np.full(n, -1, dtype=np.int32)
    if len(ocean_cells):
        k = int(min(max(3, 3 + 2 * n_continents), max(1, len(ocean_cells) // 80)))
        coast_dist = bfs_hops(mesh.neighbors, np.where(~ocean)[0], mask=ocean)
        seeds: list[int] = []
        candidates = ocean_cells[coast_dist[ocean_cells] >= 2] if np.any(coast_dist[ocean_cells] >= 2) else ocean_cells
        for _ in range(k):
            best, best_d = None, -1.0
            for _ in range(40 if seeds else 1):
                c = int(candidates[int(rng.random() * len(candidates))])
                d = float(np.min(np.hypot(*(mesh.points[seeds] - mesh.points[c]).T))) if seeds else 0.0
                if d > best_d:
                    best, best_d = c, d
            seeds.append(best)
        labels = multi_source_bfs_labels(mesh.neighbors, seeds, ocean)
        W, H = mesh.width, mesh.height
        pts = mesh.points
        edge = np.minimum.reduce([pts[:, 0], W - pts[:, 0], pts[:, 1], H - pts[:, 1]]) < mesh.spacing * 1.5
        total = len(ocean_cells)
        for i in range(k):
            cells = [int(c) for c in np.where(labels == i)[0]]
            if not cells:
                continue
            coastal = sum(1 for c in cells if any(land[nb] for nb in mesh.neighbors[c])) / len(cells)
            touches_edge = bool(edge[cells].any())
            if touches_edge and len(cells) > 0.12 * total:
                kind = "ocean"
            elif coastal > 0.45 and len(cells) < 0.05 * total:
                kind = "gulf"
            else:
                kind = "sea"
            f = add(kind, cells, _interior_cell(mesh, cells), area_km2=float(mesh.area[cells].sum()))
            sea_region[cells] = f.id

    return {"features": features, "landmass": landmass, "sea_region": sea_region, "lake_of": lake_of,
            "river_feature": river_feature}
