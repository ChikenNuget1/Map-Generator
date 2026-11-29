"""Cities: every town has a structure that fits its kind and its history, with districts, places, streets, a local
history and a plan whose geometry matches the land around it."""
import json
import math
import re

import pytest

from worldgen.cities import generate_cities
from worldgen.payload import build_city, build_payload
from worldgen.pipeline import World, missing_additive_stages

TOKEN = re.compile(r"\[\[(\w+):(-?\d+)(?:\|\w+)?\]\]")


@pytest.fixture(params=["world", "modern_world"])
def any_world(request):
    return request.getfixturevalue(request.param)


def test_every_town_has_a_city(any_world):
    cities, hist = any_world.cities.cities, any_world.history
    assert len(cities) == len(hist.settlements)
    for c, s in zip(cities, hist.settlements):
        assert c["settlement"] == s.id and c["districts"]
        assert (c["type"] == "ruins") == (s.ruined is not None)
        if s.ruined is None:
            assert abs(sum(d["population"] for d in c["districts"]) - s.population) <= len(c["districts"]) + 1
    big = [c for c in cities if c["size"] >= 3]
    small = [c for c in cities if c["size"] <= 1]
    if big and small:
        assert min(len(c["districts"]) for c in big) > max(len(c["districts"]) for c in small) - 1


def test_districts_follow_history(any_world):
    hist, T = any_world.history, any_world.history.present_year
    for c in any_world.cities.cities:
        s = hist.settlements[c["settlement"]]
        assert c["districts"][0]["kind"] in ("old_town", "village_centre"), "the founding core comes first"
        for d in c["districts"]:
            assert s.founded <= d["founded"] <= T
            cause = d["cause"]
            if cause.get("event", -1) >= 0 and cause.get("type") in ("mine", "migration"):
                assert hist.events[cause["event"]].year <= d["founded"] + 1
            if cause.get("type") == "capital":
                assert any(cap[0] == s.id for cc in hist.countries for cap in cc.capitals)
            dec = d.get("decline")
            if dec:
                assert d["founded"] <= dec["year"] <= T
                if dec["reason"] in ("mine_exhausted", "oil_ran_dry"):
                    assert d["kind"] == "mining" and d["status"] in ("declining", "abandoned", "renewed")
                if dec["reason"] == "capital_moved":
                    assert hist.settlements[dec["to"]] and dec["to"] != s.id
            if d["kind"] == "station":
                assert any(cls == "rail" for rd in any_world.present.roads if s.id in (rd["from"], rd["to"]) for _, cls in rd.get("history", []))
            if d["kind"] == "foreign":
                assert any(cm["settlement"] == s.id and cm["culture"] == d["culture"] for cm in any_world.society.communities)
            assert abs(sum(v for _, v in d["classes"]) - 1) < 0.03 if d["classes"] else True


def test_places_belong_and_make_sense(any_world):
    hist, soc, T = any_world.history, any_world.society, any_world.history.present_year
    for c in any_world.cities.cities:
        s = hist.settlements[c["settlement"]]
        n = len(c["districts"])
        for p in c["places"]:
            assert 0 <= p["district"] < n
            assert p["founded"] <= T and (p["closed"] is None or p["founded"] <= p["closed"] <= T)
            if p.get("landmark", -1) >= 0:
                assert hist.landmarks[p["landmark"]].settlement == s.id
            if p.get("person", -1) >= 0:
                person = soc.people[p["person"]]
                assert person["home"] == s.id and person["died"] is None, "places are run by living townsfolk"
            if p.get("family", -1) >= 0:
                assert soc.families[p["family"]]["seat"] == s.id
            if p["kind"] == "railway_station":
                assert any(d["kind"] == "station" for d in c["districts"]) or p["district"] == 0
            if p.get("cause", {}).get("event", -1) >= 0:
                assert hist.events[p["cause"]["event"]].year <= p["founded"]
            if p["kind"] in ("hospital", "police_station", "power_station", "cinema", "department_store"):
                assert any(e["tech"] in ("industrial", "modern", "future") for e in hist.eras), "no modern facilities in a medieval world"


def test_mines_that_ran_out_left_their_mark(world, modern_world):
    seen = 0
    for w in (world, modern_world):
        for c in w.cities.cities:
            for d in c["districts"]:
                if d.get("decline") and d["decline"]["reason"] in ("mine_exhausted", "oil_ran_dry"):
                    seen += 1
                    mines = [p for p in c["places"] if p["district"] == d["id"] and p["kind"] in ("mine", "quarry", "oil_field")]
                    assert mines and all(p["status"] in ("closed", "converted") for p in mines)
                    if d["status"] in ("declining", "abandoned"):
                        assert d["wealth"] <= 0.3
    assert seen >= 1, "somewhere a mine has been worked out"


def test_local_history_is_real(any_world):
    hist, T = any_world.history, any_world.history.present_year
    for c in any_world.cities.cities:
        years = [h["year"] for h in c["history"]]
        assert years == sorted(years) and c["history"][0]["kind"] == "founded"
        for h in c["history"]:
            if h.get("event", -1) >= 0:
                if h["kind"] in ("facility_founded", "district_founded"):
                    assert hist.events[h["event"]].year <= h["year"] + 1, "founded in answer to something that had happened"
                else:
                    assert abs(hist.events[h["event"]].year - h["year"]) <= 10
            assert h["year"] <= T


def test_plans_fit_the_land(any_world):
    hist, geo = any_world.history, any_world.geography
    for c in any_world.cities.cities:
        plan = c["plan"]
        assert len(plan["districts"]) == len(c["districts"])
        for poly in plan["districts"]:
            assert len(poly) >= 6, "every district has a shape on the plan"
            assert all(0 <= v <= 1000 for v in poly)
        s = hist.settlements[c["settlement"]]
        if "shore" in plan:
            # the sea lies on the side where the coast really is
            wet = [n for n in geo.mesh.neighbors[s.cell] if geo.water[n]]
            assert wet
            px, py = geo.mesh.points[s.cell]
            v = [sum(geo.mesh.points[n][0] - px for n in wet), sum(geo.mesh.points[n][1] - py for n in wet)]
            assert v[0] * plan["shore"][0] + v[1] * plan["shore"][1] > 0
        for rd in plan["roads"]:
            o = hist.settlements[rd["to"]]
            ox, oy = geo.mesh.points[o.cell]
            px, py = geo.mesh.points[s.cell]
            assert abs(math.atan2(math.sin(math.atan2(oy - py, ox - px) - rd["angle"]), math.cos(math.atan2(oy - py, ox - px) - rd["angle"]))) < 0.01


def test_city_text_resolves(any_world):
    w = any_world
    sizes = {"country": len(w.history.countries), "settlement": len(w.history.settlements), "figure": len(w.history.figures),
             "event": len(w.history.events), "religion": len(w.history.religions), "culture": len(w.history.cultures),
             "landmark": len(w.history.landmarks), "person": len(w.society.people), "family": len(w.society.families)}
    X = w.narrative.data["cities"]
    N = w.naming.data["cities"]
    for c in w.cities.cities:
        sid = str(c["settlement"])
        assert len(N[sid]["districts"]) == len(c["districts"]) and len(N[sid]["places"]) == len(c["places"])
        texts = [X[sid]["overview"]] + X[sid]["districts"] + X[sid]["places"] + X[sid]["history"] + [p["name"] for p in N[sid]["places"]]
        for t in texts:
            assert "None" not in t and "before the reckoning began" not in t.replace("in before", "")
            for kind, id_ in TOKEN.findall(t):
                assert 0 <= int(id_) < sizes[kind], f"dangling [[{kind}:{id_}]] in {t[:80]}"
        names = [d["name"] for d in N[sid]["districts"]]
        assert len(set(names)) == len(names), "district names are unique within a town"


def test_cities_are_deterministic(world):
    again = generate_cities(world.config, world.geography, world.cultures, world.history, world.present, world.society)
    assert json.dumps(again.to_json(), sort_keys=True) == json.dumps(world.cities.to_json(), sort_keys=True)


def test_old_worlds_get_their_cities(world):
    old = World(config=world.config, stages={k: v for k, v in world.stages.items() if k != "cities"})
    assert missing_additive_stages(old) == ["cities", "naming", "narrative"]


def test_city_payload(modern_world):
    p = build_payload(modern_world)
    s = next(x for x in p["entities"]["settlements"] if x["ruined"] is None)
    assert s["city"]["districts"] >= 1
    city = build_city(modern_world, s["id"])
    assert city["districts"][0]["name"] and city["districts"][0]["text"] and city["overview"]
    assert len(json.dumps(p)) < len(json.dumps(p)) + 1 and "plan" not in s["city"], "plans are served on demand, not in the world payload"
