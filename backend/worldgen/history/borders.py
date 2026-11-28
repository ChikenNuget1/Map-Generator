"""Border consolidation: states tidy up pockets of territory cut off from the rest of their land.

Real states rarely keep enclaves for long. Every decade, a polity's settlements are grouped by land
contact (their catchments touching over land). A group cut off from the capital's group on the same
landmass is a pocket:

* surrounded by one neighbour (an enclave, or a coastal pocket on that neighbour's shore), it is
  usually sold, exchanged or pressed out of the weaker party by a border treaty;
* touching several neighbours, it goes to the one it borders most;
* overseas holdings (on another landmass) are colonies, not pockets, and are left alone, and a coastal
  pocket of a seafaring state can linger for generations as a fortified port.

Each settlement is recorded as a ``border_settlement`` event with the transfers as consequences, so the
present-day map stays explainable from history.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import TYPE_CHECKING

from ..model import ref

if TYPE_CHECKING:
    from .engine import HistoryEngine


def land_adjacency(e: "HistoryEngine") -> dict[int, set[int]]:
    """Settlements whose catchments touch across a land edge."""
    geo = e.geo
    edges = geo.mesh.edges
    land = geo.water == 0
    ca, cb = e.catch[edges[:, 0]], e.catch[edges[:, 1]]
    mask = land[edges[:, 0]] & land[edges[:, 1]] & (ca >= 0) & (cb >= 0) & (ca != cb)
    adj: dict[int, set[int]] = defaultdict(set)
    for a, b in zip(ca[mask].tolist(), cb[mask].tolist()):
        adj[a].add(b)
        adj[b].add(a)
    return adj


def consolidate(e: "HistoryEngine", year: int) -> None:
    rng = e.rng
    adj = land_adjacency(e)
    landmass = e.geo.landmass
    for pid in e.alive_ids():
        ps = e.ps[pid]
        if len(ps.settlements) < 2 or ps.capital < 0:
            continue
        # group the polity's settlements by land contact
        groups, seen = [], set()
        for sid in sorted(ps.settlements):
            if sid in seen:
                continue
            group, stack = [], [sid]
            seen.add(sid)
            while stack:
                u = stack.pop()
                group.append(u)
                for v in adj.get(u, ()):
                    if v not in seen and e.owner[v] == pid:
                        seen.add(v)
                        stack.append(v)
            groups.append(group)
        # on each landmass the group with the capital (or else the most populous) is the core; colonies
        # overseas therefore keep their own core, and only fragments beside a core count as pockets
        core: dict[int, list[int]] = {}
        for group in groups:
            lm = landmass[e.settlements[group[0]].cell]
            pop = sum(e.settlements[s].population for s in group)
            cur = core.get(lm)
            if ps.capital in group or cur is None or (ps.capital not in cur and
                                                     pop > sum(e.settlements[s].population for s in cur)):
                core[lm] = group
        for group in groups:
            if core[landmass[e.settlements[group[0]].cell]] is group:
                continue
            contact = Counter(e.owner[o] for s in group for o in adj.get(s, ()) if e.owner[o] != pid)
            if not contact or set(contact) == {-1}:
                continue                                   # a frontier outpost in unclaimed land
            neighbours = [o for o in contact if o >= 0 and e.ps[o].alive]
            if not neighbours:
                continue
            taker = max(neighbours, key=lambda o: (contact[o], -o))
            if e.at_war(pid, taker):
                continue
            enclave = len(neighbours) == 1 and -1 not in contact
            coastal = any(e.geo.coast[e.settlements[s].cell] for s in group)
            p = 0.35 if enclave else 0.22
            if coastal and any("harbour" in e.settlements[s].factors for s in group):
                p *= 0.35                                   # a fortified port can hold out for generations
            if rng.random() > p:
                continue
            _settle(e, pid, taker, sorted(group), year, enclave)


def _settle(e: "HistoryEngine", giver: int, taker: int, group: list[int], year: int, enclave: bool) -> None:
    rng = e.rng
    sg, st = e.strength(giver), e.strength(taker)
    if st > 1.6 * sg:
        terms = "pressure"          # the stronger neighbour pressed the weaker into giving it up
    elif rng.random() < 0.5:
        terms = "sale"
    else:
        terms = "exchange"
    loc = max(group, key=lambda s: e.settlements[s].population)
    parts = [ref("country", giver, "ceding"), ref("country", taker, "receiving"),
             ref("figure", e.ps[giver].ruler, "signatory"), ref("figure", e.ps[taker].ruler, "signatory")]
    causes = sorted({e.settlements[s].owners[-1][2] for s in group if e.settlements[s].owners[-1][2] >= 0})[-2:]
    ev = e.event("border_settlement", year, participants=parts, location=ref("settlement", loc), causes=causes,
                 importance=2 if sum(e.settlements[s].population for s in group) > 20000 else 1,
                 data={"terms": terms, "enclave": enclave, "settlements": group},
                 name_spec={"pattern": "place", "settlement": loc})
    for sid in group:
        e.transfer(sid, taker, year, ev.id, ev)
        e.ps[giver].claims.pop(sid, None)
    if terms == "pressure":
        e.add_opinion(giver, taker, -10, year, ev.id, "territorial_loss")
    e.ps[giver].recent.append((year, ev.id))


def final_consolidation(e: "HistoryEngine", T: int) -> None:
    """Last pass before the snapshot, using exactly the territory rule of the present day.

    Decade checks work on raw catchments; the present map weights reach by town size and limits it by
    era, which can still cut a state's small towns off from its core. This pass computes that present
    territory, finds pockets on the home landmass that wilderness does not explain, and settles them by
    border treaty in the final years (after each town's last change of hands, so the record stays in
    order). A large fortified port may survive as an exclave.
    """
    import numpy as np

    from ..movement import REACH, reach_bonus, weighted_catchments
    from ..territory import land_components, wilderness_band

    geo = e.geo
    land = geo.water == 0
    nbrs = geo.mesh.neighbors
    rng = e.rng
    tech = e.era(T).tech
    for _ in range(2):                         # a settled pocket can expose another
        alive = [s for s in e.settlements if s.ruined is None]
        sources = [(s.cell, s.id, reach_bonus(s.population)) for s in alive]
        catch, _ = weighted_catchments(e.reach, geo.mesh.n, sources, REACH[tech])
        owner = np.array([e.owner[int(c)] if c >= 0 and land[i] and e.owner[int(c)] >= 0
                          and e.ps[e.owner[int(c)]].alive else -1 for i, c in enumerate(catch)])
        comp, comps = land_components(nbrs, land, owner)
        # core piece of each state on each landmass: the capital's, else the largest
        core: dict[tuple[int, int], int] = {}
        for k, (pid, cells) in enumerate(comps):
            ps = e.ps[pid]
            key = (pid, int(geo.landmass[cells[0]]))
            cap = e.settlements[ps.capital].cell if ps.capital >= 0 else -1
            if cap >= 0 and comp[cap] == k:
                core[key] = k
            elif key not in core or (comp[cap] != core[key] and len(cells) > len(comps[core[key]][1])):
                core[key] = k
        changed = False
        for k, (pid, cells) in enumerate(comps):
            target = core[(pid, int(geo.landmass[cells[0]]))]
            if target == k:
                continue
            cellset = set(cells)
            group = sorted(s.id for s in alive if s.cell in cellset and e.owner[s.id] == pid)
            if not group or wilderness_band(nbrs, land, owner, comp, k, target):
                continue
            border = Counter(int(owner[v]) for u in cells for v in nbrs[u] if land[v] and owner[v] != pid)
            takers = [o for o in border if o >= 0 and not e.at_war(pid, o)]
            if not takers:
                continue
            taker = max(takers, key=lambda o: (border[o], -o))
            biggest = max(group, key=lambda s: e.settlements[s].population)
            if "harbour" in e.settlements[biggest].factors and e.settlements[biggest].population >= 20000 \
                    and rng.random() < 0.3:
                continue                       # a fortified port the old state will not let go
            last = max(e.settlements[s].owners[-1][1] for s in group)
            year = min(T, max(last + 1, T - rng.randint(0, 12)))
            _settle(e, pid, taker, group, year, enclave=set(border) == {taker})
            changed = True
        if not changed:
            break
