"""Graph helpers over the cell adjacency structure."""
from __future__ import annotations

import heapq
from collections import deque
from typing import Callable, Iterable, Sequence

import numpy as np

INF = float("inf")


def bfs_hops(neighbors: Sequence[Sequence[int]], sources: Iterable[int], mask: np.ndarray | None = None,
             limit: int | None = None) -> np.ndarray:
    """Hop distance from any source; cells outside ``mask`` are not traversed."""
    n = len(neighbors)
    dist = np.full(n, -1, dtype=np.int32)
    q: deque[int] = deque()
    for s in sources:
        if dist[s] < 0:
            dist[s] = 0
            q.append(s)
    while q:
        c = q.popleft()
        d = dist[c] + 1
        if limit is not None and d > limit:
            continue
        for nb in neighbors[c]:
            if dist[nb] < 0 and (mask is None or mask[nb]):
                dist[nb] = d
                q.append(nb)
    return dist


def multi_source_bfs_labels(neighbors: Sequence[Sequence[int]], seeds: Sequence[int],
                            mask: np.ndarray) -> np.ndarray:
    """Assign every reachable masked cell the index of the nearest seed (in hops)."""
    n = len(neighbors)
    label = np.full(n, -1, dtype=np.int32)
    q: deque[int] = deque()
    for i, s in enumerate(seeds):
        label[s] = i
        q.append(s)
    while q:
        c = q.popleft()
        for nb in neighbors[c]:
            if label[nb] < 0 and mask[nb]:
                label[nb] = label[c]
                q.append(nb)
    return label


def connected_components(neighbors: Sequence[Sequence[int]], mask: np.ndarray) -> list[list[int]]:
    n = len(neighbors)
    seen = np.zeros(n, dtype=bool)
    comps: list[list[int]] = []
    for start in range(n):
        if not mask[start] or seen[start]:
            continue
        comp = [start]
        seen[start] = True
        q = deque([start])
        while q:
            c = q.popleft()
            for nb in neighbors[c]:
                if mask[nb] and not seen[nb]:
                    seen[nb] = True
                    comp.append(nb)
                    q.append(nb)
        comps.append(comp)
    return comps


def astar(neighbors: Sequence[Sequence[int]], points: np.ndarray, start: int, goal: int,
          step_cost: Callable[[int, int], float], min_cost_per_unit: float,
          max_expansions: int = 200_000) -> list[int] | None:
    """A* with a Euclidean heuristic scaled by the cheapest possible cost per unit distance."""
    if start == goal:
        return [start]
    gx, gy = points[goal]
    g = {start: 0.0}
    came: dict[int, int] = {}
    heap = [(0.0, start)]
    closed: set[int] = set()
    expansions = 0
    while heap:
        _, c = heapq.heappop(heap)
        if c == goal:
            path = [c]
            while c in came:
                c = came[c]
                path.append(c)
            return path[::-1]
        if c in closed:
            continue
        closed.add(c)
        expansions += 1
        if expansions > max_expansions:
            return None
        gc = g[c]
        for nb in neighbors[c]:
            if nb in closed:
                continue
            cost = step_cost(c, nb)
            if cost == INF:
                continue
            ng = gc + cost
            if ng < g.get(nb, INF):
                g[nb] = ng
                came[nb] = c
                px, py = points[nb]
                h = ((px - gx) ** 2 + (py - gy) ** 2) ** 0.5 * min_cost_per_unit
                heapq.heappush(heap, (ng + h, nb))
    return None
