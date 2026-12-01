"""Present-day state: derived quantities agree with history and geography."""
import re

from worldgen.history import History

TOKEN = re.compile(r"\[\[(\w+):(-?\d+)(?:\|(\w+))?\]\]")


def _alive(h: History):
    return {c.id for c in h.countries if c.ended is None}


def test_territory_belongs_to_living_countries(world):
    alive = _alive(world.history)
    terr = world.present.territory
    assert set(int(t) for t in terr if t >= 0) <= alive
    assert all(world.geography.water[i] == 0 for i, t in enumerate(terr) if t >= 0)


def test_country_statistics_add_up(world):
    for cid, st in world.present.countries.items():
        assert abs(st["population"] - st["urban_population"] - st["rural_population"]) <= 2
        owned = [s for s in world.history.settlements if s.ruined is None and s.owners[-1][0] == int(cid)]
        assert sorted(st["settlements"]) == sorted(s.id for s in owned)
        assert st["capital"] in st["settlements"]


def test_relations_are_unique_and_explained(world):
    seen = set()
    for r in world.present.relations:
        key = (r["a"], r["b"])
        assert r["a"] < r["b"] and key not in seen
        seen.add(key)
        assert abs(r["score"] - sum(x["weight"] for x in r["reasons"])) < 0.6
        if r["stance"] == "war":
            assert any(x["factor"] == "at_war" for x in r["reasons"])


def test_disputes_match_ownership(world):
    h = world.history
    alive = _alive(h)
    for d in world.present.disputes:
        assert d["claimant"] in alive
        for sid in d["settlements"]:
            assert h.settlements[sid].owners[-1][0] == d["holder"]


def test_trade_routes_avoid_enemies(world):
    war_pairs = {(r["a"], r["b"]) for r in world.present.relations if r["stance"] == "war"}
    for t in world.present.trade_routes:
        pair = (min(t["exporter"], t["importer"]), max(t["exporter"], t["importer"]))
        assert pair not in war_pairs
        assert t["via"][0] == t["from"] and t["via"][-1] == t["to"]


def test_roads_run_over_land_between_settlements(world):
    geo, h = world.geography, world.history
    for r in world.present.roads:
        assert h.settlements[r["from"]].cell == r["cells"][0]
        assert h.settlements[r["to"]].cell == r["cells"][-1]
        assert all(geo.water[c] == 0 for c in r["cells"])


def _joined(towns, links):
    parent = {t: t for t in towns}

    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x
    for a, b in links:
        if a in parent and b in parent:
            parent[find(a)] = find(b)
    return len({find(t) for t in towns}) <= 1


def test_every_country_is_joined_by_its_own_roads(world, modern_world):
    """Towns of a country on one landmass are linked by roads between its own towns (not only through foreign ones);
    its parts on other islands are reached by sea lanes."""
    for w in (world, modern_world):
        h, p, geo = w.history, w.present, w.geography
        alive = _alive(h)
        owner = {s.id: s.owners[-1][0] for s in h.settlements if s.ruined is None and s.owners[-1][0] in alive}
        roads = [(r["from"], r["to"]) for r in p.roads]
        lanes = [(l["from"], l["to"]) for l in p.sea_lanes]
        for c in alive:
            towns = [s for s, o in owner.items() if o == c]
            by_land: dict[int, list[int]] = {}
            for t in towns:
                by_land.setdefault(int(geo.landmass[h.settlements[t].cell]), []).append(t)
            for part in by_land.values():
                assert _joined(part, roads), f"country {c} has towns no road of its own reaches: {part}"
            land_of = {t: int(geo.landmass[h.settlements[t].cell]) for t in towns}
            assert _joined(list(by_land), [(land_of[a], land_of[b]) for a, b in lanes + roads if a in land_of and b in land_of])
        for r in p.roads:
            if r.get("link") == "national":
                assert owner.get(r["from"]) == owner.get(r["to"])
        assert p.world.get("road_links")


def test_narrative_tokens_resolve(world):
    h = world.history
    sizes = {"country": len(h.countries), "settlement": len(h.settlements), "figure": len(h.figures),
             "event": len(h.events), "religion": len(h.religions), "culture": len(h.cultures),
             "feature": len(world.geography.features), "landmark": len(h.landmarks), "dynasty": len(h.dynasties),
             "province": len(world.present.provinces), "faction": len(world.present.factions),
             "species": len(world.wildlife.species), "person": len(world.society.people),
             "family": len(world.society.families), "force": len(world.military.forces),
             "installation": len(world.military.installations), "equipment": len(world.military.equipment),
             "firm": len(world.present.economy.get("firms", []))}
    texts = []

    def walk(x):
        if isinstance(x, str):
            texts.append(x)
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(world.narrative.data)
    assert texts
    for text in texts:
        for kind, id_, _ in TOKEN.findall(text):
            assert 0 <= int(id_) < sizes[kind], f"dangling token [[{kind}:{id_}]] in: {text[:80]}"


def test_every_entity_is_named(world):
    names = world.naming.data
    assert all(names["countries"][str(c.id)]["name"] for c in world.history.countries)
    assert all(names["settlements"][str(s.id)]["name"] for s in world.history.settlements)
    settlement_names = [names["settlements"][str(s.id)]["name"] for s in world.history.settlements]
    assert len(set(settlement_names)) == len(settlement_names), "settlement names are unique"


def test_modern_world_is_industrial(modern_world):
    assert modern_world.present.world["tech"] == "modern"
    assert modern_world.history.industrial, "a modern world records its industrialisation"
    first = [e for e in modern_world.history.events if e.type == "industrialisation" and e.data.get("first")]
    assert len(first) == 1
