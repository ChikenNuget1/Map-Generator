"""Phase 2: provinces, road history, daughter cultures, notable people, factions, economy."""
import numpy as np
import pytest

from conftest import small_config
from worldgen.pipeline import generate_world


@pytest.fixture(scope="module")
def deep_world():
    # long history and several continents so daughter cultures and industrialisation appear
    return generate_world(small_config(seed=5, setting="modern", size="medium", continents=4, history_depth=1.0,
                                       inspirations=["japanese", "romance"]))


def test_provinces_partition_each_country(world):
    pres, h = world.present, world.history
    for cid_s, st in pres.countries.items():
        cid = int(cid_s)
        cells = np.where(pres.territory == cid)[0]
        provs = {pres.provinces[p]["id"] for p in st["provinces"]}
        assert provs, f"country {cid} has no provinces"
        for c in cells:
            assert pres.province_of[c] in provs, "every cell of a country lies in one of its provinces"
        owned = set(st["settlements"])
        seats = set()
        for p in st["provinces"]:
            pv = pres.provinces[p]
            assert pv["country"] == cid
            assert pv["seat"] in owned and pres.province_of[h.settlements[pv["seat"]].cell] == pv["id"]
            assert set(pv["settlements"]) <= owned
            seats.add(pv["seat"])
            if pv["former_country"] >= 0:
                assert h.countries[pv["former_country"]].ended is not None, "named after a state that no longer exists"
        assert st["capital"] in seats


def test_roads_are_built_after_their_towns(world):
    S = world.history.settlements
    ind = world.history.industrial
    for r in world.present.roads:
        assert r["built"] >= max(S[r["from"]].founded, S[r["to"]].founded, 1)
        years = [y for y, _ in r["history"]]
        assert years == sorted(years) and r["history"][0][1] == "track"
        if r["history"][-1][1] == "rail":
            assert ind, "railways only exist where industrialisation happened"


def test_daughter_cultures_descend_from_parents(deep_world):
    h = deep_world.history
    daughters = [c for c in h.cultures if c.parent >= 0]
    assert daughters, "a long multi-continent history produces at least one daughter culture"
    for c in daughters:
        assert c.parent < c.id
        ev = h.events[c.origin_event]
        assert ev.type == "culture_emerged" and ev.data["culture"] == c.id and ev.year == c.founded
    langs = deep_world.naming.data["languages"]
    assert all(str(c.id) in langs for c in h.cultures)
    assert all(langs[str(c.id)]["sound_changes"] for c in daughters), "daughter languages record their sound changes"


def test_notable_people_and_their_works(world):
    h = world.history
    works = [e for e in h.events if e.type == "work"]
    assert works
    for e in works:
        fig = next(p["id"] for p in e.participants if p["kind"] == "figure" and p.get("role") == e.data["role"])
        f = h.figures[fig]
        assert e.data["role"] in f.roles and f.born < e.year
        assert e.location and e.location["kind"] == "settlement"
        assert world.naming.data["events"][str(e.id)]["name"], "every work has a title"
    for lm in h.landmarks:
        if lm.architect >= 0:
            assert "architect" in h.figures[lm.architect].roles


def test_factions_have_grounded_agendas(world):
    pres = world.present
    by_country = {}
    for fa in pres.factions:
        by_country.setdefault(fa["country"], []).append(fa)
        for g in fa["agenda"]:
            if "province" in g:
                assert pres.provinces[g["province"]]["country"] == fa["country"]
            if g.get("goal") == "reclaim":
                for sid in g["settlements"]:
                    assert world.history.settlements[sid].owners[-1][0] == g["country"]
    for cid, items in by_country.items():
        assert 95 <= sum(f["influence"] for f in items) <= 105


def test_economic_history(deep_world):
    h = deep_world.history
    ph = h.price_history
    assert ph["years"] == sorted(ph["years"])
    for values in ph["series"].values():
        assert len(values) == len(ph["years"]) and min(values) > 0
    for shock in ph["shocks"]:
        assert 0 <= shock["event"] < len(h.events)
    crises = [e for e in h.events if e.type == "economic_crisis"]
    assert crises
    for st in deep_world.present.countries.values():
        years = [y for y, _ in st["output_history"]]
        assert years == sorted(years)


def test_names_are_unique_where_readers_compare_them(deep_world):
    N = deep_world.naming.data
    provinces = [v["name"] for v in N["provinces"].values()]
    assert len(provinces) == len(set(provinces)), "no two provinces share a name"
    seen = set()
    for fa in deep_world.present.factions:
        key = (fa["country"], N["factions"][str(fa["id"])]["name"])
        assert key not in seen, f"duplicate faction name in country {fa['country']}: {key[1]}"
        seen.add(key)
    landmarks = [v["name"] for v in N["landmarks"].values()]
    assert len(landmarks) == len(set(landmarks)), "no two landmarks share a name"


def test_each_invention_is_invented_once(deep_world):
    firsts = []
    for ev in deep_world.history.events:
        if ev.type == "work" and ev.data.get("role") == "inventor":
            firsts.append(ev.data["subject"])
        elif ev.type == "industrialisation" and ev.data.get("invention") and not ev.data.get("introduced"):
            firsts.append(ev.data["invention"])
    assert firsts, "a modern world has inventors"
    assert len(firsts) == len(set(firsts)), "later states import machines rather than reinventing them"
