"""Tidy a territory map so borders read like real ones.

Catchment unions are a good first approximation of who controls the land, but they leave artefacts
that real states would not tolerate:

1. **Enclosed wilderness**: small patches of unclaimed land wholly surrounded by one state are claimed
   by it (states claim their interior; only genuine frontier stays empty).
2. **Wilderness gaps**: when two parts of a state on the same landmass are separated only by a narrow
   stretch of unclaimed land, the state claims a band across it.
3. **Spikes and notches**: a cell that juts into a neighbour (most of its land neighbours belong to one
   other state) passes to that neighbour. Settlement cells, and a town's own neighbourhood, never change.
4. **Cut-off scraps**: a piece of a state's land with none of its settlements on it (left behind by
   step 3) goes to the neighbour it borders most.

Ownership of settlements is never changed here: that is history's business (see
``history/borders.py``, which uses the same helpers to find pockets worth a border treaty).
"""
from __future__ import annotations

from collections import Counter, deque

import numpy as np

GAP_STEPS = 10      # widest stretch of wilderness a state will claim to join its parts


def land_components(neighbors: list, land: np.ndarray, t: np.ndarray) -> tuple[np.ndarray, list[tuple[int, list[int]]]]:
    """Connected pieces of each owner's land (unclaimed land is ignored)."""
    n = len(t)
    comp = np.full(n, -1, dtype=np.int64)
    comps: list[tuple[int, list[int]]] = []
    for c in range(n):
        if comp[c] >= 0 or not land[c] or t[c] < 0:
            continue
        k = len(comps)
        owner = int(t[c])
        cells, stack = [], [c]
        comp[c] = k
        while stack:
            u = stack.pop()
            cells.append(u)
            for v in neighbors[u]:
                if comp[v] < 0 and land[v] and t[v] == owner:
                    comp[v] = k
                    stack.append(v)
        comps.append((owner, cells))
    return comp, comps


def core_pieces(comp: np.ndarray, comps: list[tuple[int, list[int]]], capitals: dict[int, int],
                landmass: np.ndarray) -> dict[tuple[int, int], int]:
    """For each (owner, landmass): the piece holding the capital, else the largest piece there."""
    core: dict[tuple[int, int], int] = {}
    for k, (owner, cells) in enumerate(comps):
        key = (owner, int(landmass[cells[0]]))
        cap = capitals.get(owner, -1)
        if cap >= 0 and comp[cap] == k:
            core[key] = k
        elif key not in core or (comp[cap] != core[key] if cap >= 0 else True) and len(cells) > len(comps[core[key]][1]):
            core[key] = k
    return core


def wilderness_band(neighbors: list, land: np.ndarray, t: np.ndarray, comp: np.ndarray, piece: int, target: int,
                    max_steps: int = GAP_STEPS) -> list[int] | None:
    """Unclaimed cells forming a band from component ``piece`` to component ``target`` across wilderness only,
    or None when the gap is wider than ``max_steps`` (or crosses someone else's land)."""
    def bfs(src: int) -> dict[int, int]:
        dist: dict[int, int] = {}
        q = deque()
        for u in np.where(comp == src)[0]:
            for v in neighbors[u]:
                if land[v] and t[v] < 0 and v not in dist:
                    dist[v] = 1
                    q.append(v)
        while q:
            u = q.popleft()
            if dist[u] >= max_steps:
                continue
            for v in neighbors[u]:
                if land[v] and t[v] < 0 and v not in dist:
                    dist[v] = dist[u] + 1
                    q.append(v)
        return dist

    da = bfs(piece)
    if not da:
        return None
    db = bfs(target)
    common = [c for c in da if c in db]
    if not common:
        return None
    best = min(da[c] + db[c] for c in common)
    if best - 1 > max_steps:
        return None
    return [c for c in common if da[c] + db[c] <= best + 1]


def tidy_territory(neighbors: list, land: np.ndarray, territory: np.ndarray, anchors: set[int],
                   capitals: dict[int, int] | None = None, landmass: np.ndarray | None = None,
                   max_hole: int = 60, passes: int = 2) -> tuple[np.ndarray, dict]:
    t = territory.copy()
    n = len(t)
    report = Counter()

    # 1. enclosed wilderness
    seen = np.zeros(n, dtype=bool)
    for c in range(n):
        if seen[c] or not land[c] or t[c] >= 0:
            continue
        cells, around, stack, has_town = [], set(), [c], False
        seen[c] = True
        while stack:
            u = stack.pop()
            cells.append(u)
            has_town |= u in anchors
            for v in neighbors[u]:
                if not land[v]:
                    continue
                if t[v] >= 0:
                    around.add(int(t[v]))
                elif not seen[v]:
                    seen[v] = True
                    stack.append(v)
        if len(around) == 1 and len(cells) <= max_hole and not has_town:
            t[cells] = around.pop()
            report["holes_filled"] += 1

    # 2. wilderness gaps between parts of one state
    if capitals and landmass is not None:
        comp, comps = land_components(neighbors, land, t)
        core = core_pieces(comp, comps, capitals, landmass)
        for k, (owner, cells) in enumerate(comps):
            target = core[(owner, int(landmass[cells[0]]))]
            if target == k:
                continue
            band = wilderness_band(neighbors, land, t, comp, k, target)
            if band:
                t[band] = owner
                report["gaps_bridged"] += 1

    # 3. spikes and notches (synchronous passes, so cell order cannot bias the result)
    protected = set(anchors)
    for a in anchors:
        protected.update(v for v in neighbors[a] if land[v] and t[v] == t[a])
    for _ in range(passes):
        flips = []
        for c in range(n):
            if not land[c] or c in protected:
                continue
            counts = Counter(int(t[v]) for v in neighbors[c] if land[v])
            if not counts:
                continue
            own = int(t[c])
            other, k = max(((o, x) for o, x in counts.items() if o != own and o >= 0),
                           key=lambda ox: (ox[1], -ox[0]), default=(-1, 0))
            if other < 0:
                continue
            total = sum(counts.values())
            mine = counts.get(own, 0)
            if k >= 4 or (k >= 3 and mine <= 1) or (2 * k > total and mine == 0):
                flips.append((c, other))
        for c, o in flips:
            t[c] = o
        report["cells_smoothed"] += len(flips)

    # 4. cut-off scraps without a settlement of their owner
    owner_of_anchor = {c: int(t[c]) for c in anchors}
    seen[:] = False
    for c in range(n):
        if seen[c] or not land[c] or t[c] < 0:
            continue
        owner = int(t[c])
        cells, stack, anchored, border = [], [c], False, Counter()
        seen[c] = True
        while stack:
            u = stack.pop()
            cells.append(u)
            anchored |= owner_of_anchor.get(u) == owner
            for v in neighbors[u]:
                if not land[v]:
                    continue
                if t[v] == owner:
                    if not seen[v]:
                        seen[v] = True
                        stack.append(v)
                elif t[v] >= 0:
                    border[int(t[v])] += 1
        if not anchored:
            # a scrap goes to the neighbour it borders most; one lost in the wilderness is simply unclaimed
            t[cells] = border.most_common(1)[0][0] if border else -1
            report["scraps_merged"] += 1
    return t, dict(report)


# ---------------------------------------------------------------- map colours
def _lab(hexcol: str) -> tuple[float, float, float]:
    r, g, b = (int(hexcol[i:i + 2], 16) / 255 for i in (1, 3, 5))

    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = lin(r), lin(g), lin(b)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def _delta(a: str, b: str) -> float:
    la, lb = _lab(a), _lab(b)
    return sum((p - q) ** 2 for p, q in zip(la, lb)) ** 0.5


def map_colours(colours: dict[int, str], land_nb: dict[int, set[int]], sea_nb: dict[int, set[int]],
                areas: dict[int, float], min_land: float = 22.0, min_sea: float = 12.0) -> dict[int, str]:
    """Display colours for today's political map: each state keeps its historical hue where it can, but
    neighbours are pushed apart until they differ clearly (ΔE ≥ ``min_land`` across a land border,
    ``min_sea`` across a strait), as a real atlas would colour them. Large states are placed first."""
    import colorsys

    out: dict[int, str] = {}
    for cid in sorted(colours, key=lambda c: (-areas.get(c, 0), c)):
        orig = colours[cid]
        r, g, b = (int(orig[i:i + 2], 16) / 255 for i in (1, 3, 5))
        h, l, s = colorsys.rgb_to_hls(r, g, b)
        placed_land = [out[o] for o in land_nb.get(cid, ()) if o in out]
        placed_sea = [out[o] for o in sea_nb.get(cid, ()) if o in out]
        best, best_score = orig, None
        for dh in (0, 0.04, -0.04, 0.08, -0.08, 0.13, -0.13, 0.2, -0.2, 0.3, -0.3, 0.42, -0.42, 0.5):
            for dl in (0, 0.06, -0.06, 0.11, -0.11):
                cand_hls = ((h + dh) % 1.0, min(0.8, max(0.5, l + dl)), s)
                cr, cg, cb = colorsys.hls_to_rgb(*cand_hls)
                cand = "#{:02x}{:02x}{:02x}".format(int(cr * 255), int(cg * 255), int(cb * 255))
                shortfall = sum(max(0.0, min_land - _delta(cand, o)) for o in placed_land) * 3 + \
                    sum(max(0.0, min_sea - _delta(cand, o)) for o in placed_sea)
                score = shortfall * 10 + _delta(cand, orig)          # clear borders first, faithful hue second
                if best_score is None or score < best_score:
                    best, best_score = cand, score
            if best_score is not None and best_score < 1e-9:
                break
        out[cid] = best
    return out
