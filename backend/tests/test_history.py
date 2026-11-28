"""History: causality, structural references and the consistency of ownership."""
from worldgen.geography.hydrology import LAKE

KIND_LISTS = {"country": "countries", "settlement": "settlements", "figure": "figures", "religion": "religions",
              "dynasty": "dynasties", "landmark": "landmarks", "event": "events", "culture": "cultures"}


def test_causes_precede_effects(world):
    events = world.history.events
    for e in events:
        for c in e.causes:
            assert c < e.id
            assert events[c].year <= e.year, f"event {e.id} caused by later event {c}"
        if e.parent >= 0:
            assert e.id in events[e.parent].children


def test_participants_reference_existing_entities(world):
    h = world.history
    for e in h.events:
        for p in e.participants:
            lst = getattr(h, KIND_LISTS[p["kind"]])
            assert 0 <= p["id"] < len(lst), f"event {e.id} references missing {p}"


def test_ownership_history_matches_event_consequences(world):
    h = world.history
    for s in h.settlements:
        years = [o[1] for o in s.owners]
        assert years == sorted(years), f"settlement {s.id} owners out of order"
    for e in h.events:
        for c in e.consequences:
            if c["type"] == "settlement_transfer":
                s = h.settlements[c["settlement"]]
                assert any(o[0] == c["to"] and o[2] == e.id for o in s.owners), \
                    f"transfer in event {e.id} not recorded on settlement {s.id}"


def test_living_countries_hold_their_capitals(world):
    h = world.history
    for c in h.countries:
        if c.ended is None:
            capital = c.capitals[-1][0]
            assert h.settlements[capital].owners[-1][0] == c.id
            assert h.settlements[capital].ruined is None
        else:
            assert c.end_event >= 0 and c.ended >= c.founded


def test_reigns_are_sequential_and_rulers_alive(world):
    h = world.history
    for c in h.countries:
        prev_end = None
        for fid, start, end, _ in c.rulers:
            f = h.figures[fid]
            assert f.born <= start, f"ruler {fid} reigns before birth"
            if prev_end is not None:
                assert start >= prev_end
            prev_end = end if end is not None else start
        if c.ended is None:
            assert c.rulers[-1][2] is None
            assert h.figures[c.rulers[-1][0]].died is None


def test_figure_lifespans(world):
    for f in world.history.figures:
        if f.died is not None:
            assert f.died >= f.born


def test_claims_point_to_lost_settlements(world):
    h = world.history
    for c in h.countries:
        for cl in c.claims:
            s = h.settlements[cl["settlement"]]
            assert s.owners[-1][0] != c.id, "a country cannot claim what it holds"
            assert h.events[cl["event"]].year <= h.present_year


def test_settlement_sites_explain_themselves(world):
    geo, h = world.geography, world.history
    nb = geo.mesh.neighbors
    for s in h.settlements:
        assert geo.water[s.cell] == 0, "settlements stand on land"
        if "harbour" in s.factors or "coast" in s.factors:
            assert geo.coast[s.cell]
        if "river" in s.factors:
            assert geo.river_of[s.cell] >= 0
        if "lakeshore" in s.factors:
            assert any(geo.water[x] == LAKE for x in nb[s.cell])


def test_wars_have_structure(world):
    h = world.history
    wars = [e for e in h.events if e.type == "war"]
    assert wars, "a world of this length should have wars"
    for w in wars:
        assert w.data["attackers"] and w.data["defenders"]
        assert w.data.get("cause")
        if w.end_year is not None and w.data.get("outcome", {}).get("type") in ("victory", "annexation", "white_peace"):
            assert any(h.events[ch].type == "treaty" for ch in w.children)
