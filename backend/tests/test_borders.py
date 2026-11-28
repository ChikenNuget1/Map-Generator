"""Borders: no unexplained enclaves or pockets, claimed interiors, and border treaties in the record."""
from collections import Counter

import pytest

from worldgen.territory import core_pieces, land_components


@pytest.fixture(params=["world", "modern_world"])
def any_world(request):
    return request.getfixturevalue(request.param)


def _pieces(w):
    geo, pres, hist = w.geography, w.present, w.history
    land = geo.water == 0
    comp, comps = land_components(geo.mesh.neighbors, land, pres.territory)
    caps = {int(k): hist.settlements[v["capital"]].cell for k, v in pres.countries.items()}
    return comp, comps, core_pieces(comp, comps, caps, geo.landmass)


def test_every_pocket_has_a_reason(any_world):
    geo, pres, hist = any_world.geography, any_world.present, any_world.history
    land, nbrs, terr = geo.water == 0, geo.mesh.neighbors, pres.territory
    wars = {(r["a"], r["b"]) for r in pres.relations if r["stance"] == "war"}
    comp, comps, core = _pieces(any_world)
    for k, (owner, cells) in enumerate(comps):
        if core[(owner, int(geo.landmass[cells[0]]))] == k:
            continue
        cellset = set(cells)
        towns = [s for s in hist.settlements if s.ruined is None and s.cell in cellset]
        assert towns, f"a piece of country {owner} with no town of its own survived the tidy-up"
        around = Counter(int(terr[v]) for u in cells for v in nbrs[u] if land[v] and terr[v] != owner)
        neighbours = [o for o in around if o >= 0]
        at_war = any((min(owner, o), max(owner, o)) in wars for o in neighbours)
        port = any("harbour" in s.factors and s.population >= 20000 for s in towns)
        frontier = not neighbours                      # separated from its core only by wide wilderness
        assert at_war or port or frontier, (
            f"country {owner} keeps an unexplained pocket of {len(cells)} cells bordering {dict(around)}")


def test_interior_wilderness_is_claimed(any_world):
    geo, pres, hist = any_world.geography, any_world.present, any_world.history
    land, nbrs, terr = geo.water == 0, geo.mesh.neighbors, pres.territory
    towns = {s.cell for s in hist.settlements if s.ruined is None}
    seen = set()
    for c in range(len(terr)):
        if c in seen or not land[c] or terr[c] >= 0:
            continue
        cells, around, stack = [], set(), [c]
        seen.add(c)
        while stack:
            u = stack.pop()
            cells.append(u)
            for v in nbrs[u]:
                if land[v] and terr[v] >= 0:
                    around.add(int(terr[v]))
                elif land[v] and v not in seen:
                    seen.add(v)
                    stack.append(v)
        small = len(cells) <= 60
        assert not (small and len(around) == 1 and not towns & set(cells)), "enclosed wilderness left unclaimed"


def test_border_treaties_are_recorded(any_world):
    hist = any_world.history
    treaties = [e for e in hist.events if e.type == "border_settlement"]
    names = any_world.naming.data["events"]
    for ev in treaties:
        giver, taker = [p["id"] for p in ev.participants if p["kind"] == "country"]
        moves = [c for c in ev.consequences if c["type"] == "settlement_transfer"]
        assert moves and all(m["from"] == giver and m["to"] == taker for m in moves)
        assert ev.data["terms"] in ("pressure", "sale", "exchange")
        for m in moves:
            s = hist.settlements[m["settlement"]]
            assert any(o[0] == taker and o[2] == ev.id for o in s.owners)
        assert names[str(ev.id)]["name"].startswith(("Treaty", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh",
                                                     "Eighth", "Ninth", "Tenth"))


def test_neighbours_are_coloured_apart(any_world):
    from worldgen.territory import _delta
    st = any_world.present.countries
    for cid, s in st.items():
        assert s["map_colour"].startswith("#") and len(s["map_colour"]) == 7
        for o in s["land_neighbors"]:
            assert _delta(s["map_colour"], st[str(o)]["map_colour"]) >= 18, "neighbours on the map must look different"
