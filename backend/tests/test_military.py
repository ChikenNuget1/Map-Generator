"""Military: forces that fit their countries, equipment no older than its age and made only where it can be made,
installations on real ground, careers inside real lives, war records that agree with the history, deliberate
uncertainty in intelligence, names and prose that resolve, determinism, regeneration and the integrity checks."""
import copy
import json
import re

import pytest

from tests.conftest import small_config
from worldgen.military import generate_military
from worldgen.military_check import validate_military
from worldgen.military_data import EQUIPMENT
from worldgen.payload import build_payload
from worldgen.pipeline import World, generate_world, missing_additive_stages, refresh, regenerate

TOKEN = re.compile(r"\[\[(\w+):(-?\d+)(?:\|\w+)?\]\]")


@pytest.fixture(params=["world", "modern_world"])
def any_world(request):
    return request.getfixturevalue(request.param)


@pytest.fixture(scope="session")
def other_settings():
    return {s: generate_world(small_config(seed=91, setting=s)) for s in ("scifi", "post_apocalyptic", "steampunk")}


def test_every_living_country_has_forces_that_match_the_present(any_world):
    mil, pres = any_world.military, any_world.present
    assert set(mil.countries) == set(pres.countries)
    for cid, prof in mil.countries.items():
        st = pres.countries[cid]
        assert prof["personnel"]["active"] == st["military"]["personnel"]
        assert prof["forces"], f"country {cid} has no forces"
        services = [mil.forces[i] for i in prof["forces"] if mil.forces[i]["group"] != "agency"]
        assert services
        if not st["ports"]:
            assert not [f for f in services if f["service"] == "navy"], "a navy without a harbour"
            assert prof["doctrine"]["primary"] != "naval_supremacy"
        budget = pres.economy["countries"][cid]["budget"]["spending"]["armed forces"]
        assert abs(prof["finance"]["budget"] - budget) <= 0.01 * budget
        assert 0 < prof["personnel"]["share"] < 0.2
        a = prof["assessment"]
        assert 0 <= a["operational"] <= a["theoretical"] <= 100
        for k, v in a["indicators"].items():
            assert v is None or 0 <= v <= 100


def test_forces_suit_the_age(any_world, other_settings):
    def kinds(w):
        return {f["kind"] for f in w.military.forces}
    assert kinds(any_world)
    tech = any_world.military.world["tech"]
    if tech in ("ancient", "medieval"):
        assert not kinds(any_world) & {"air_force", "special_forces", "strategic_forces"}
    if tech == "modern":
        assert {"army", "air_force"} <= kinds(any_world)
    assert {"planetary_defence"} <= kinds(other_settings["scifi"])
    assert kinds(other_settings["post_apocalyptic"]) & {"militia", "raiders", "commune_defence"}
    assert "airship_corps" in kinds(other_settings["steampunk"])
    assert any(d["category"] == "airship" for d in other_settings["steampunk"].military.equipment)
    assert any(d["category"] == "orbital_vessel" for d in other_settings["scifi"].military.equipment)


def test_equipment_respects_technology_and_industry(any_world):
    w = any_world
    mil, hist = w.military, w.history
    starts = {}
    for e in hist.eras:
        starts.setdefault(e["tech"], e["start"])
    for d in mil.equipment:
        if d["key"] in EQUIPMENT:
            tech, good = EQUIPMENT[d["key"]][3], EQUIPMENT[d["key"]][5]
            assert d.get("line_since", d["introduced"]) >= starts[tech], "equipment older than its age"
            assert w.present.economy["countries"][str(d["country"])]["goods"][good]["supply"] > 0, "made where it cannot be made"
        assert d["introduced"] <= hist.present_year
        for u in d["users"]:
            assert u["since"] >= d["introduced"]
            assert 0 < u["operational"] <= 1
            assert u["country"] in {int(k) for k in mil.countries}
            if u["country"] != d["country"]:
                assert w.present.relations and all(
                    r["stance"] not in ("war",) for r in w.present.relations if {r["a"], r["b"]} == {u["country"], d["country"]})


def test_installations_stand_on_real_ground(any_world):
    w = any_world
    geo, pres, hist = w.geography, w.present, w.history
    for i in w.military.installations:
        assert geo.water[i["cell"]] == 0
        if i["status"] == "active":
            assert int(pres.territory[i["cell"]]) == i["country"]
        assert hist.settlements[i["settlement"]].founded <= i["built"] <= hist.present_year
        if i["kind"] in ("naval_base", "shipyard"):
            assert geo.coast[i["cell"]] or any(geo.coast[x] for x in geo.mesh.neighbors[i["cell"]])
        if i["landmark"] >= 0:
            assert hist.landmarks[i["landmark"]].settlement == i["settlement"]
        years = [h["year"] for h in i["history"]]
        assert years == sorted(years) and years[0] == i["built"]


def test_people_in_command_are_real_and_alive(any_world):
    w = any_world
    soc, mil = w.society, w.military
    for f in mil.forces:
        if f["leader"] >= 0:
            p = soc.people[f["leader"]]
            assert p["died"] is None and p["country"] == f["country"]
    for pid, car in mil.careers.items():
        p = soc.people[int(pid)]
        for e in car["entries"]:
            assert p["born"] + 16 <= e["year"] <= (p["died"] if p["died"] is not None else w.history.present_year)


def test_war_records_agree_with_history(any_world):
    w = any_world
    hist, mil = w.history, w.military
    wars = [e for e in hist.events if e.type == "war"]
    assert set(mil.wars) == {str(e.id) for e in wars}
    for e in wars:
        rec = mil.wars[str(e.id)]
        assert {b["battle"] for b in rec["battles"]} == {c for c in e.children if hist.events[c].type == "battle"}
        for s in rec["sides"]:
            assert s["killed"] >= 0 and s["wounded"] >= 0 and s["disease"] >= 0
            assert s["countries"], "a war side without a country"
            for pid, fig, n in s["commanders"]:
                assert hist.figures[fig].id == fig and n >= 1
        treaty = next((hist.events[c] for c in e.children if hist.events[c].type == "treaty"), None)
        moved = [[x["settlement"], x["from"], x["to"]] for x in (treaty.consequences if treaty else []) if x["type"] == "settlement_transfer"]
        assert rec["transfers"] == moved
    for e in mil.chronicle:
        for c in e["causes"]:
            assert 0 <= c < len(hist.events) and hist.events[c].year <= e["year"] + 5


def test_doctrine_follows_from_the_record(any_world):
    for cid, prof in any_world.military.countries.items():
        doc = prof["doctrine"]
        assert doc["primary"] in doc["scores"]
        assert doc["scores"][doc["primary"]]["reasons"], "a doctrine without reasons"
        assert doc["primary"] not in doc["secondary"]
        assert doc["history"] and doc["history"][-1]["doctrine"] == doc["primary"]


def test_intelligence_is_uncertain(any_world):
    for f in any_world.military.forces:
        for est in f.get("estimates", []):
            assert est["low"] < est["high"]
            assert est["confidence"] in ("low", "moderate", "high")


def test_names_and_prose_resolve(any_world):
    p = build_payload(any_world)
    M = p["military"]
    sizes = {"force": len(M["forces"]), "installation": len(M["installations"]), "equipment": len(M["equipment"]),
             "country": len(p["entities"]["countries"]), "settlement": len(p["entities"]["settlements"]),
             "event": len(p["entities"]["events"]), "figure": len(p["entities"]["figures"]), "person": len(p["society"]["people"]),
             "family": len(p["society"]["families"]), "landmark": len(p["entities"]["landmarks"]),
             "firm": len(p["economy"]["firms"]), "species": len(p["wildlife"]["species"]) if p["wildlife"] else 0,
             "religion": len(p["entities"]["religions"]), "culture": len(p["entities"]["cultures"]),
             "faction": len(p["entities"]["factions"]), "feature": len(p["entities"]["features"])}
    blob = json.dumps(M)
    for kind, i in TOKEN.findall(blob):
        assert kind in sizes, kind
        assert 0 <= int(i) < sizes[kind], f"{kind}:{i}"
    for f in M["forces"]:
        assert f["name"] and f["text"]
    for d in M["equipment"]:
        assert d["name"] and d["text"]
    for i in M["installations"]:
        assert i["name"] and i["text"] and "x" in i
    assert all(e["text"] for e in M["chronicle"])
    for prof in M["countries"].values():
        assert {"overview", "doctrine", "personnel", "industry", "culture", "assessment"} <= set(prof["text"])


def _plain(p, text):
    E = p["entities"]
    figs = {f["id"]: f for f in E["figures"]}

    def one(m):
        kind, i, form = m.group(1), int(m.group(2)), m.group(3)
        if kind == "figure" and form in ("short", "family"):
            return figs[i].get(form if form == "family" else "short") or figs[i].get("short") or figs[i]["name"]
        lists = {"settlement": E["settlements"], "country": E["countries"], "landmark": E["landmarks"], "feature": E["features"],
                 "figure": E["figures"], "culture": E["cultures"], "religion": E["religions"]}
        rec = lists[kind][i] if kind in lists else {}
        if form == "adj" and rec.get("adjective"):
            return rec["adjective"]
        return _plain(p, rec.get("name", f"{kind}{i}"))
    return re.sub(r"\[\[(\w+):(-?\d+)(?:\|(\w+))?\]\]", one, text)


def test_names_are_varied_and_belong_to_their_countries(any_world, other_settings):
    for w in [any_world] + list(other_settings.values()):
        p = build_payload(w)
        M = p["military"]
        forces = [_plain(p, f["name"]) for f in M["forces"]]
        assert len(forces) == len(set(forces)), "two services share a name"
        sites = [i for i in M["installations"] if not (i["kind"] == "fortress" and i["landmark"] >= 0)]
        names = [_plain(p, i["name"]) for i in sites]
        assert len(names) == len(set(names)), "two sites share a name"
        # many ways of naming, not one pattern per kind
        shapes = {re.sub(r"\[\[\w+:-?\d+(?:\|\w+)?\]\]", "#", i["name"]) for i in sites}
        assert len(shapes) >= 0.35 * len(sites), (len(shapes), len(sites))
        # native names are each country's own
        natives = [f["native"] for f in M["forces"] if f.get("native")]
        assert len(natives) == len(set(natives)), "two services share a native name"
        # a site named after a person honours someone of that country who has died
        figs = {f["id"]: f for f in p["entities"]["figures"]}
        for i in sites:
            nf = i.get("named_for") or {}
            if "figure" in nf:
                f = figs[nf["figure"]]
                assert f["died"] is not None
                assert f["polity"] == i["country"] or nf["why"] in ("victor_here", "victor_war"), (i["name"], nf)
        # a service known by its own name still has its official one
        for f in M["forces"]:
            if f.get("official"):
                assert f["native"] in f["name"] and f["official"] != f["name"]
        assert all(prof.get("emblem") for prof in M["countries"].values())


def test_integrity_checks_pass_and_catch_mistakes(world):
    assert not [i for i in validate_military(world) if i["severity"] == "error"]
    broken = World(config=world.config, stages=dict(world.stages))
    mil = copy.deepcopy(world.military)
    broken.stages["military"] = mil
    d = next(d for d in mil.equipment if d["key"] in EQUIPMENT)
    d["line_since"] = 0
    water = next(c for c in range(world.geography.mesh.n) if world.geography.water[c] != 0)
    mil.installations[0]["cell"] = water
    codes = {i["code"] for i in validate_military(broken) if i["severity"] == "error"}
    assert {"equipment_before_age", "installation_in_water"} <= codes


def test_deterministic(world):
    w = world
    a = generate_military(w.config, w.geography, w.resources, w.cultures, w.history, w.present, w.wildlife, w.society)
    assert json.dumps(a.to_json(), sort_keys=True) == json.dumps(w.military.to_json(), sort_keys=True)


def test_regenerating_the_military_leaves_the_rest_alone():
    w = generate_world(small_config(seed=4321, countries=8, settlements=110))
    before = {k: json.dumps(w.stages[k].to_json(), sort_keys=True, default=str) for k in ("history", "present", "society", "heritage")}
    old = json.dumps(w.military.to_json(), sort_keys=True)
    w, redone = regenerate(w, "military")
    assert redone == ["military", "naming", "narrative", "news"]
    assert json.dumps(w.military.to_json(), sort_keys=True) != old
    for k, v in before.items():
        assert json.dumps(w.stages[k].to_json(), sort_keys=True, default=str) == v


def test_older_worlds_gain_a_military_without_changing(world):
    w = World(config=world.config, stages=dict(world.stages))
    w.stages.pop("military")
    names = copy.deepcopy(w.naming.data)
    people = len(w.society.people)
    assert missing_additive_stages(w) == ["society", "military", "naming", "narrative"]
    w = refresh(w, missing_additive_stages(w))
    assert w.society.people[:people] == world.society.people[:people]
    for k in ("countries", "settlements", "people", "families", "events"):
        assert all(w.naming.data[k].get(i) == v for i, v in names[k].items())
    assert w.military.countries
