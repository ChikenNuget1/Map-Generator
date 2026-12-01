"""National road networks.

The first pass of road building links neighbouring towns on a landmass regardless of borders, so a town can be left with no
road to the rest of its own country (its nearest neighbours lie abroad, or the link was too long to build). Here every
country's towns on each landmass are joined into one network of roads between its own towns: the cut-off parts are linked
to the nearest part of the network, the road keeping to the country's own land where it can (it crosses foreign land only
when there is no other way, as a corridor to an exclave would). Parts of a country on other islands are joined by a sea lane
when no lane already reaches them.

``upgrade_saved_roads`` does the same for a world saved before this rule, adding roads (with their own history) and lanes
without touching anything that exists.
"""
from __future__ import annotations

import heapq
import math
from collections import defaultdict

import numpy as np

from .graph import astar

INF = float("inf")
VERSION = 1
FOREIGN = 3.0       # a road through another country's land costs this much more
WILD = 1.6          # through unclaimed land


class _Sets:
    def __init__(self, items):
        self.p = {x: x for x in items}

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        self.p[ra] = rb
        return True


def link_country_roads(geo, roads: list[dict], alive_s, owner: dict, territory: np.ndarray, cc: np.ndarray,
                       major_town: dict) -> list[dict]:
    """Roads that join each country's towns on a landmass into one network. ``major_town[sid]`` says whether a town is
    large enough for a major road."""
    mesh = geo.mesh
    land = geo.water == 0
    sp = mesh.spacing
    has_road = np.zeros(mesh.n, dtype=bool)
    for r in roads:
        has_road[r["cells"]] = True
    min_cc = float(cc[land].min()) if land.any() else 1.0
    groups: dict[tuple[int, int], list] = defaultdict(list)
    for s in alive_s:
        c = owner.get(s.id, -1)
        if c >= 0:
            groups[(c, int(geo.landmass[s.cell]))].append(s)
    added: list[dict] = []
    for (c, _lm), towns in sorted(groups.items()):
        if len(towns) < 2:
            continue
        ids = {s.id for s in towns}
        sets = _Sets(ids)
        for r in roads + added:
            if r["from"] in ids and r["to"] in ids:
                sets.union(r["from"], r["to"])
        pts = {s.id: mesh.points[s.cell] for s in towns}
        by_id = {s.id: s for s in towns}

        def step(a, b, c=c):
            if not land[b]:
                return INF
            w = math.dist(mesh.points[a], mesh.points[b]) / sp * (cc[a] + cc[b]) / 2
            t = territory[b]
            w *= 1.0 if t == c else WILD if t < 0 else FOREIGN
            return w * (0.45 if has_road[a] and has_road[b] else 1.0)

        failed: set[tuple[int, int]] = set()
        while True:
            comps = defaultdict(list)
            for i in ids:
                comps[sets.find(i)].append(i)
            if len(comps) < 2:
                break
            # the closest pair of towns in different parts of the network
            best = None
            for a in sorted(ids):
                for b in sorted(ids):
                    if a < b and sets.find(a) != sets.find(b) and (a, b) not in failed:
                        d = math.dist(pts[a], pts[b])
                        if best is None or d < best[0]:
                            best = (d, a, b)
            if best is None:
                break
            _, a, b = best
            sa, sb = by_id[a], by_id[b]
            path = astar(mesh.neighbors, mesh.points, sa.cell, sb.cell, step, 0.45 * min_cc / sp, max_expansions=80000)
            if not path:
                failed.add((a, b))
                continue
            has_road[path] = True
            sets.union(a, b)
            added.append({"from": sa.id, "to": sb.id, "class": "major" if major_town[a] and major_town[b] else "minor",
                          "cells": [int(x) for x in path], "link": "national"})
    return added


def link_island_lanes(geo, sea_lanes: list[dict], alive_s, owner: dict, capital: dict) -> list[dict]:
    """Sea lanes that join the parts of a country on other islands to the rest of it, when no lane does already."""
    mesh = geo.mesh
    ocean = geo.water == 1
    sp = mesh.spacing
    by_country: dict[int, list] = defaultdict(list)
    for s in alive_s:
        c = owner.get(s.id, -1)
        if c >= 0:
            by_country[c].append(s)
    added: list[dict] = []
    for c, towns in sorted(by_country.items()):
        lm_of = {s.id: int(geo.landmass[s.cell]) for s in towns}
        parts = sorted(set(lm_of.values()))
        if len(parts) < 2:
            continue
        sets = _Sets(parts)
        for ln in sea_lanes + added:
            if ln["from"] in lm_of and ln["to"] in lm_of:
                sets.union(lm_of[ln["from"]], lm_of[ln["to"]])
        cap = capital.get(c)
        home = lm_of.get(cap, parts[0]) if cap is not None else parts[0]
        coastal = [s for s in towns if any(ocean[nb] for nb in mesh.neighbors[s.cell])]
        for part in parts:
            if sets.find(part) == sets.find(home):
                continue
            starts = [(s, [s.cell]) for s in coastal if sets.find(lm_of[s.id]) == sets.find(part)]
            if not starts:
                # an island whose towns all lie inland: the lane leaves from the shore nearest its largest town
                inland = sorted((s for s in towns if lm_of[s.id] == part), key=lambda s: -s.population)
                way = _to_shore(geo, ocean, inland[0].cell) if inland else None
                starts = [(inland[0], way)] if way else []
            targets = [s for s in coastal if sets.find(lm_of[s.id]) != sets.find(part)]
            if not starts or not targets:
                continue
            lane = _sea_path(mesh, ocean, sp, starts, targets)
            if lane is None:
                continue
            a, b, cells = lane
            sets.union(lm_of[a], lm_of[b])
            added.append({"from": a, "to": b, "cells": cells, "link": "national"})
    return added


def _to_shore(geo, ocean, cell: int) -> list[int] | None:
    """Cells overland from ``cell`` to the nearest cell on the open sea's shore."""
    mesh = geo.mesh
    land = geo.water == 0
    prev = {cell: -1}
    queue = [cell]
    for c in queue:
        if any(ocean[nb] for nb in mesh.neighbors[c]):
            path = [c]
            while prev[path[-1]] >= 0:
                path.append(prev[path[-1]])
            return [int(x) for x in path[::-1]]
        for nb in mesh.neighbors[c]:
            if land[nb] and nb not in prev:
                prev[nb] = c
                queue.append(nb)
    return None


def _sea_path(mesh, ocean, sp, starts, targets):
    """The shortest way by sea from any of ``starts`` ((town, cells from the town to its shore)) to any town in
    ``targets``: (from, to, cells)."""
    target_at: dict[int, int] = {}
    for t in sorted(targets, key=lambda s: -s.population):
        for nb in mesh.neighbors[t.cell]:
            if ocean[nb]:
                target_at.setdefault(int(nb), t.id)
    cell_of = {s.id: s.cell for s in targets}
    lead = {s.id: way for s, way in starts}
    dist: dict[int, float] = {}
    origin: dict[int, int] = {}
    prev: dict[int, int] = {}
    heap = []
    for s, way in sorted(starts, key=lambda x: -x[0].population):
        for nb in mesh.neighbors[way[-1]]:
            if ocean[nb] and nb not in dist:
                dist[int(nb)] = 0.0
                origin[int(nb)] = s.id
                heapq.heappush(heap, (0.0, int(nb)))
    while heap:
        d, c = heapq.heappop(heap)
        if d > dist.get(c, INF):
            continue
        if c in target_at:
            path = [c]
            while path[-1] in prev:
                path.append(prev[path[-1]])
            path.reverse()
            a, b = origin[path[0]], target_at[c]
            return a, b, [int(x) for x in lead[a]] + [int(x) for x in path] + [int(cell_of[b])]
        for nb in mesh.neighbors[c]:
            if ocean[nb]:
                nd = d + math.dist(mesh.points[c], mesh.points[nb]) / sp
                if nd < dist.get(nb, INF):
                    dist[int(nb)] = nd
                    origin[int(nb)] = origin[c]
                    prev[int(nb)] = c
                    heapq.heappush(heap, (nd, int(nb)))
    return None


# ------------------------------------------------------------------ worlds saved before national road networks
def needs_road_links(world) -> bool:
    pres = world.stages.get("present")
    return pres is not None and pres.world.get("road_links", 0) < VERSION


def upgrade_saved_roads(world) -> int:
    """Add the missing national roads and island lanes to a saved world in place; returns how many were added."""
    from .movement import build_costs
    from .present_phase2 import road_history
    from .rng import Rng, derive_seed
    from .settings import get_setting

    pres, geo, hist = world.present, world.geography, world.history
    alive_s = [s for s in hist.settlements if s.ruined is None]
    living = {int(k) for k in pres.countries}
    owner = {s.id: s.owners[-1][0] for s in alive_s if s.owners and s.owners[-1][0] in living}
    _, _, cc = build_costs(geo)
    setting = get_setting(world.config.setting)
    tiers = [t for t, _ in setting.tiers]
    major = {s.id: (tiers.index(pres.settlements[str(s.id)]["tier"]) if pres.settlements[str(s.id)]["tier"] in tiers else 0) >= 2
             for s in alive_s}
    new_roads = link_country_roads(geo, pres.roads, alive_s, owner, np.asarray(pres.territory), cc, major)
    if new_roads:
        rng = Rng(derive_seed(world.config.stage_seed("present"), "national-roads"))
        road_history(new_roads, hist, setting, rng, hist.present_year)
        for r in new_roads:
            r.pop("name_spec", None)        # only the great roads of the first pass carry names
        pres.roads.extend(new_roads)
    capital = {c: hist.countries[c].capitals[-1][0] for c in living if hist.countries[c].capitals}
    new_lanes = link_island_lanes(geo, pres.sea_lanes, alive_s, owner, capital)
    pres.sea_lanes.extend(new_lanes)
    pres.world["road_links"] = VERSION
    return len(new_roads) + len(new_lanes)
