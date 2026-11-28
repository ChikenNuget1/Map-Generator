"""Landmasses and elevation.

Continents are grown from explicit seeds (so the user's continent count is honoured)
with noise-driven frontier growth, which produces peninsulas, bays and irregular
coasts. Distinct landmasses keep at least one water cell between them. Elevation
combines distance from the coast, low-frequency noise, explicit mountain ranges
(random walks across each continent) and scattered uplands.
"""
from __future__ import annotations

import heapq
import math

import numpy as np

from ..graph import bfs_hops, connected_components
from ..noise import Noise2D
from ..rng import Rng
from .mesh import Mesh


def _spread_seeds(points: np.ndarray, candidates: np.ndarray, k: int, rng: Rng, tries: int = 48) -> list[int]:
    chosen: list[int] = []
    for _ in range(k):
        best, best_d = None, -1.0
        for _ in range(tries if chosen else 1):
            c = int(candidates[int(rng.random() * len(candidates))])
            if chosen:
                d = float(np.min(np.hypot(*(points[chosen] - points[c]).T)))
            else:
                d = 0.0
            if d > best_d:
                best, best_d = c, d
        chosen.append(best)
    return chosen


def _grow(mesh: Mesh, owner: np.ndarray, seeds: list[int], ids: list[int], targets: list[int],
          allowed: np.ndarray, shape_noise: np.ndarray, amp: float, rng: Rng) -> None:
    pts = mesh.points
    nbrs = mesh.neighbors
    mean_area = float(np.mean(mesh.area))
    params = []
    for t in targets:
        radius = math.sqrt(max(t, 1) * mean_area / math.pi)
        ang = rng.uniform(0, math.pi)
        stretch = rng.uniform(1.0, 1.9)
        params.append((radius, math.cos(ang), math.sin(ang), stretch))
    sizes = {i: 0 for i in ids}
    target_of = dict(zip(ids, targets))
    heap: list[tuple[float, int, int]] = []

    def priority(slot: int, cell: int) -> float:
        radius, ca, sa, stretch = params[slot]
        dx, dy = pts[cell] - pts[seeds[slot]]
        u = (dx * ca + dy * sa)
        v = (-dx * sa + dy * ca) * stretch
        return math.hypot(u, v) / radius + amp * shape_noise[cell]

    for slot, s in enumerate(seeds):
        heapq.heappush(heap, (0.0, slot, s))
    while heap:
        _, slot, c = heapq.heappop(heap)
        cid = ids[slot]
        if owner[c] >= 0 or not allowed[c] or sizes[cid] >= target_of[cid]:
            continue
        if any(owner[nb] >= 0 and owner[nb] != cid for nb in nbrs[c]):
            continue
        owner[c] = cid
        sizes[cid] += 1
        for nb in nbrs[c]:
            if owner[nb] < 0 and allowed[nb]:
                heapq.heappush(heap, (priority(slot, nb), slot, nb))


def generate_terrain(mesh: Mesh, *, n_continents: int, ocean: float, diversity: float, rng: Rng,
                     noise: Noise2D) -> dict:
    n = mesh.n
    pts = mesh.points
    W, H = mesh.width, mesh.height
    edge_dist = np.minimum.reduce([pts[:, 0], W - pts[:, 0], pts[:, 1], H - pts[:, 1]])
    allowed = edge_dist > mesh.spacing * 2.2

    sx, sy = pts[:, 0] / W * 3.2, pts[:, 1] / W * 3.2
    shape_noise = noise.fbm(sx + 11.3, sy + 5.1, octaves=6)
    # domain-warped detail noise gives ragged coasts, peninsulas and bays
    warp = noise.fbm(sx * 2.0 + 71.0, sy * 2.0 + 13.0, octaves=3)
    detail = noise.fbm(sx * 3.0 + warp * 1.5 + 29.0, sy * 3.0 - warp * 1.5 + 3.0, octaves=4)
    shape_noise = shape_noise / (shape_noise.std() + 1e-9) + 0.6 * detail / (detail.std() + 1e-9)
    amp = 0.35 + 0.35 * diversity

    total_land = (1.0 - ocean) * allowed.sum()
    island_budget = total_land * (0.04 + 0.06 * diversity)
    cont_budget = total_land - island_budget
    weights = np.array([rng.uniform(0.45, 1.55) for _ in range(n_continents)])
    targets = [int(t) for t in weights / weights.sum() * cont_budget]

    interior = np.where(edge_dist > 0.16 * min(W, H))[0]
    seeds = _spread_seeds(pts, interior, n_continents, rng)
    owner = np.full(n, -1, dtype=np.int32)
    _grow(mesh, owner, seeds, list(range(n_continents)), targets, allowed, shape_noise, amp, rng)

    # islands and archipelagos
    land_hops = bfs_hops(mesh.neighbors, np.where(owner >= 0)[0])
    n_islands = int(round((3 + 12 * diversity) * n / 8000))
    shelf = np.where(allowed & (owner < 0) & (land_hops >= 3) & (land_hops <= 9))[0]
    open_sea = np.where(allowed & (owner < 0) & (land_hops > 9))[0]
    island_seeds, island_targets = [], []
    remaining = island_budget
    for i in range(n_islands):
        pool = shelf if (rng.random() < 0.7 and len(shelf)) else open_sea
        if not len(pool) or remaining <= 2:
            break
        c = int(pool[int(rng.random() * len(pool))])
        size = int(min(remaining, min(45, 2 + rng.paretovariate(1.3) * 2.5)))
        island_seeds.append(c)
        island_targets.append(max(2, size))
        remaining -= size
    if island_seeds:
        ids = list(range(n_continents, n_continents + len(island_seeds)))
        _grow(mesh, owner, island_seeds, ids, island_targets, allowed, shape_noise, amp * 0.6, rng)

    # fill tiny enclosed water bodies; larger ones become inland seas
    water_mask = owner < 0
    inland_water = np.zeros(n, dtype=bool)
    for comp in connected_components(mesh.neighbors, water_mask):
        if any(not allowed[c] for c in comp):
            continue
        if len(comp) < 4:
            for c in comp:
                land_nb = [owner[nb] for nb in mesh.neighbors[c] if owner[nb] >= 0]
                owner[c] = land_nb[0] if land_nb else 0
        else:
            inland_water[comp] = True
    land = owner >= 0

    # ------------------------------------------------------------- elevation
    coast_land = bfs_hops(mesh.neighbors, np.where(~land)[0], mask=land)
    coast_sea = bfs_hops(mesh.neighbors, np.where(land)[0], mask=~land)
    n1 = noise.fbm(pts[:, 0] / W * 4.0 + 3.7, pts[:, 1] / W * 4.0 + 1.9, octaves=5)
    n2 = noise.fbm(pts[:, 0] / W * 9.0 + 41.0, pts[:, 1] / W * 9.0 + 17.0, octaves=4)
    base = 1.0 - np.exp(-np.maximum(coast_land, 0) / 6.0)
    elev = 0.035 + 0.2 * base + 0.07 * n1 + 0.02 * n2

    ranges: list[list[int]] = []
    ridge = np.zeros(n)
    mean_area = float(np.mean(mesh.area))
    for cid in range(n_continents):
        cells = np.where(owner == cid)[0]
        size = len(cells)
        if size < 50:
            continue
        n_ranges = int(np.clip(round(size / 420 * (0.6 + diversity)), 1, 4))
        radius_cells = math.sqrt(size * mean_area / math.pi) / mesh.spacing
        for _ in range(n_ranges):
            inner = cells[coast_land[cells] >= 2]
            if not len(inner):
                break
            cur = int(inner[int(rng.random() * len(inner))])
            path = [cur]
            angle = rng.uniform(0, 2 * math.pi)
            length = int(radius_cells * rng.uniform(0.8, 1.7))
            for _ in range(length):
                angle += rng.gauss(0, 0.28)
                d = np.array([math.cos(angle), math.sin(angle)])
                best, best_dot = None, 0.25
                for nb in mesh.neighbors[cur]:
                    if not land[nb] or nb in path:
                        continue
                    v = pts[nb] - pts[cur]
                    dot = float(v @ d) / (np.hypot(*v) + 1e-9)
                    if dot > best_dot:
                        best, best_dot = nb, dot
                if best is None:
                    break
                path.append(best)
                cur = best
                if coast_land[cur] <= 0:
                    break
            if len(path) < 4:
                continue
            hops = bfs_hops(mesh.neighbors, path, mask=land, limit=7)
            peak = rng.uniform(0.45, 0.9) * (0.75 + 0.35 * diversity)
            width = rng.uniform(1.0, 1.9)
            along = 0.55 + 0.45 * (0.5 + 0.5 * noise(pts[:, 0] / W * 14 + 7.0 * len(ranges), pts[:, 1] / W * 14))
            contrib = np.where(hops >= 0, peak * along * np.exp(-(np.maximum(hops, 0) / width) ** 2), 0.0)
            ridge = np.maximum(ridge, contrib)
            ranges.append(path)

    roughness = 0.65 + 0.35 * (1.0 - np.abs(n2))
    elev = elev + ridge * roughness

    # scattered uplands and plateaus
    for cid in range(n_continents):
        cells = np.where(owner == cid)[0]
        for _ in range(int(len(cells) / 260 * (0.5 + diversity))):
            centre = int(cells[int(rng.random() * len(cells))])
            hops = bfs_hops(mesh.neighbors, [centre], mask=land, limit=4)
            height = rng.uniform(0.08, 0.2)
            radius = rng.uniform(1.5, 3.5)
            elev = elev + np.where(hops >= 0, height * np.exp(-(np.maximum(hops, 0) / radius) ** 2), 0.0)

    elev_land = np.clip(elev, 0.01, 1.0)
    depth = 0.05 + 0.85 * (1.0 - np.exp(-np.maximum(coast_sea, 0) / 3.5)) + 0.05 * n1
    elevation = np.where(land, elev_land, -np.clip(depth, 0.02, 1.0))
    elevation = np.where(inland_water, -0.04, elevation)
    elevation_m = np.where(land, 5600.0 * np.abs(elevation) ** 1.8, -6000.0 * np.abs(elevation) ** 1.3)

    return {
        "owner": owner, "land": land, "inland_water": inland_water, "elevation": elevation,
        "elevation_m": elevation_m, "ranges": ranges, "ridge": ridge, "n_continents": n_continents,
    }
