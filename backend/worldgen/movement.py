"""Terrain movement costs shared by catchments, history and road building."""
from __future__ import annotations

import heapq
import math

import numpy as np

from .geography import Geography
from .geography.biomes import MOVE_COST

INF = float("inf")

# how far (in flat-cell steps) a settlement's control reaches in the present, by technology
REACH = {"ancient": 9, "medieval": 11, "early_modern": 15, "industrial": 24, "modern": 40, "future": 40,
         "post_collapse": 8}


def reach_bonus(population: float) -> float:
    """Head start of a settlement's reach: larger places control more of the land around them."""
    return 2.4 * math.log10(max(population, 100.0) / 400.0 + 1.0)


def cell_costs(geo: Geography) -> np.ndarray:
    land = geo.water == 0
    cc = np.where(land, MOVE_COST[geo.biome] * (1 + np.maximum(geo.elevation_m, 0) / 1500.0),
                  np.where(geo.water == 2, 1.6, np.where(geo.elevation < -0.45, 3.4, 2.2)))
    return cc + np.where(geo.river_of >= 0, 0.3, 0.0)


def build_costs(geo: Geography) -> tuple[list[list[tuple[int, float]]], np.ndarray, np.ndarray]:
    """Per-cell neighbour cost lists, per-edge weights aligned with ``mesh.edges``, and cell costs.

    Costs are in "flat grassland cell steps": crossing one average grassland cell costs ~1.
    Moving between land and water adds an embarkation penalty.
    """
    mesh = geo.mesh
    pts, sp = mesh.points, mesh.spacing
    land = geo.water == 0
    cc = cell_costs(geo)
    costs: list[list[tuple[int, float]]] = []
    for c in range(mesh.n):
        row = []
        for nb in mesh.neighbors[c]:
            w = math.dist(pts[c], pts[nb]) / sp * (cc[c] + cc[nb]) / 2
            if land[c] != land[nb]:
                w += 1.5
            row.append((nb, w))
        costs.append(row)
    e = mesh.edges
    if len(e):
        d = np.hypot(*(pts[e[:, 0]] - pts[e[:, 1]]).T) / sp
        edge_w = d * (cc[e[:, 0]] + cc[e[:, 1]]) / 2 + np.where(land[e[:, 0]] != land[e[:, 1]], 1.5, 0.0)
    else:
        edge_w = np.zeros(0)
    return costs, edge_w, cc


def reach_costs(geo: Geography, costs: list[list[tuple[int, float]]]) -> list[list[tuple[int, float]]]:
    """Costs for a settlement's reach over land: movement costs plus a toll for crossing a river and for
    climbing. Catchments (and so borders) then tend to stop at rivers and on watersheds, as real borders do.

    Entering a river cell from a bank costs 0.8–2.4 extra steps depending on the river's size; moving along
    a river or leaving it is free, so a riverside town still holds both banks. Climbing costs 0.9 steps per
    500 m, so two valleys' reaches meet near the crest between them.
    """
    land = geo.water == 0
    elev = np.maximum(geo.elevation_m, 0.0)
    river = (geo.river_of >= 0) & land
    thr = max(1e-9, float(geo.river_threshold))
    size = np.clip(np.log10(np.maximum(geo.flux, thr) / thr) / 2.0, 0.0, 1.0)
    toll = np.where(river, 1.4 + 2.6 * size, 0.0)
    out: list[list[tuple[int, float]]] = []
    for c, row in enumerate(costs):
        new = []
        for nb, w in row:
            if land[nb]:
                if river[nb] and not river[c]:
                    w += toll[nb]
                climb = elev[nb] - elev[c]
                if climb > 0:
                    w += 1.3 * climb / 500.0
            new.append((nb, w))
        out.append(new)
    return out


def weighted_catchments(costs, n: int, sources: list[tuple[int, int, float]], reach: float,
                        ) -> tuple[np.ndarray, np.ndarray]:
    """Additively weighted cost-distance Voronoi. ``sources`` are (cell, label, head start)."""
    dist = np.full(n, INF)
    label = np.full(n, -1, dtype=np.int64)
    heap = []
    for cell, lab, bonus in sources:
        d0 = -bonus
        if d0 < dist[cell]:
            dist[cell] = d0
            label[cell] = lab
            heap.append((d0, cell))
    heapq.heapify(heap)
    while heap:
        d, c = heapq.heappop(heap)
        if d > dist[c]:
            continue
        lab = label[c]
        for nb, w in costs[c]:
            nd = d + w
            if nd < dist[nb] and nd < reach:
                dist[nb] = nd
                label[nb] = lab
                heapq.heappush(heap, (nd, nb))
    return label, dist
