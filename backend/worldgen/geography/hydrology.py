"""Drainage, lakes and rivers.

Priority-flood from the ocean gives every land cell a downstream neighbour (water
always reaches the sea) and identifies depressions. Wet depressions become lakes,
dry ones are recorded as salt flats. Flow is accumulated from precipitation and
rivers are traced from their mouths, main stem first, tributaries as child rivers.
"""
from __future__ import annotations

import heapq
from collections import defaultdict

import numpy as np

from ..graph import connected_components
from .mesh import Mesh

LAND, OCEAN, LAKE = 0, 1, 2


def compute_hydrology(mesh: Mesh, elevation: np.ndarray, water: np.ndarray, inland_water: np.ndarray,
                      precipitation_fn) -> dict:
    """``precipitation_fn(water)`` recomputes precipitation once lakes are known."""
    n = mesh.n
    nbrs = mesh.neighbors
    ocean = water == OCEAN
    filled = elevation.copy()
    downstream = np.full(n, -1, dtype=np.int32)
    visited = ocean.copy()
    heap = []
    for c in np.where(ocean)[0]:
        if any(not ocean[nb] for nb in nbrs[c]):
            heap.append((float(elevation[c]), int(c)))
    heapq.heapify(heap)
    while heap:
        e, c = heapq.heappop(heap)
        for nb in nbrs[c]:
            if not visited[nb]:
                visited[nb] = True
                filled[nb] = max(float(elevation[nb]), e + 1e-6)
                downstream[nb] = c
                heapq.heappush(heap, (float(filled[nb]), nb))

    # lakes: inland seas plus sufficiently deep depressions in wet climates
    water = water.copy()
    depth = filled - elevation
    candidate = (~ocean) & ((depth > 0.022) | inland_water)
    precip0 = precipitation_fn(water)
    salt_flats: list[list[int]] = []
    for comp in connected_components(nbrs, candidate):
        wet = float(np.mean(precip0[comp])) > 380 or bool(inland_water[comp].any())
        if wet:
            water[comp] = LAKE
        elif len(comp) >= 2:
            salt_flats.append(comp)
    precipitation = precipitation_fn(water)

    # flow accumulation
    nonocean = np.where(~ocean)[0]
    order = nonocean[np.argsort(-filled[nonocean], kind="stable")]
    contrib = precipitation / 1000.0 * mesh.area / 1000.0
    flux = np.where(ocean, 0.0, contrib)
    for c in order:
        d = downstream[c]
        if d >= 0 and not ocean[d]:
            flux[d] += flux[c]

    land = water == LAND
    humid = land & (precipitation > 250)
    threshold = 8.0 * float(np.median(contrib[humid if humid.any() else land])) if land.any() else 1.0
    is_river = land & (flux > threshold)

    ups: dict[int, list[int]] = defaultdict(list)
    for c in np.where(is_river)[0]:
        d = downstream[c]
        if d >= 0 and is_river[d]:
            ups[int(d)].append(int(c))
    mouths = [int(c) for c in np.where(is_river)[0] if downstream[c] < 0 or not is_river[downstream[c]]]
    mouths.sort(key=lambda c: -flux[c])

    rivers: list[dict] = []
    river_of = np.full(n, -1, dtype=np.int32)
    queue: list[tuple[int, int]] = [(m, -1) for m in mouths]
    qi = 0
    while qi < len(queue):
        mouth, parent = queue[qi]
        qi += 1
        rid = len(rivers)
        path = [mouth]
        cur = mouth
        while ups.get(cur):
            u_sorted = sorted(ups[cur], key=lambda c: -flux[c])
            for trib in u_sorted[1:]:
                queue.append((trib, rid))
            cur = u_sorted[0]
            path.append(cur)
        path.reverse()
        outlet = int(downstream[mouth])
        kind = "sea" if outlet >= 0 and water[outlet] == OCEAN else ("lake" if outlet >= 0 and water[outlet] == LAKE else "river")
        for c in path:
            river_of[c] = rid
        rivers.append({"id": rid, "cells": path, "outlet": outlet, "outlet_kind": kind, "parent": parent,
                       "max_flux": float(flux[mouth])})

    return {"filled": filled, "downstream": downstream, "flux": flux, "water": water,
            "precipitation": precipitation, "is_river": is_river, "river_of": river_of,
            "rivers": rivers, "salt_flats": salt_flats, "river_threshold": threshold}
