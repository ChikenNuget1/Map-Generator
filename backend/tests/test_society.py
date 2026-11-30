"""People and families: every figure is a person, family trees are biologically possible, families are tied to real
history, towns have living notables, and the demographics add up."""
import json
import re

import pytest

from worldgen.naming import generate_names
from worldgen.payload import build_payload
from worldgen.pipeline import missing_additive_stages
from worldgen.society import generate_society

TOKEN = re.compile(r"\[\[(\w+):(-?\d+)(?:\|\w+)?\]\]")


@pytest.fixture(params=["world", "modern_world"])
def any_world(request):
    return request.getfixturevalue(request.param)


def test_every_figure_is_a_person(any_world):
    soc, hist = any_world.society, any_world.history
    by_fig = {p["figure"]: p for p in soc.people if p["figure"] >= 0}
    assert len(by_fig) == len(hist.figures)
    for f in hist.figures:
        p = by_fig[f.id]
        assert (p["born"], p["died"], p["sex"]) == (f.born, f.died, f.gender)
        if f.parent >= 0:
            assert by_fig[f.parent]["id"] in (p["father"], p["mother"]), "a ruler's recorded parent stays their parent"


def test_family_trees_are_possible(any_world):
    soc, T = any_world.society, any_world.history.present_year
    P = soc.people
    for p in P:
        assert p["born"] <= T and (p["died"] is None or p["born"] <= p["died"] <= T)
        for par in (p["father"], p["mother"]):
            if par < 0:
                continue
            q = P[par]
            assert p["born"] - q["born"] >= 14, f"{q['id']} too young to be a parent of {p['id']}"
            if q["sex"] == "f":
                assert p["born"] - q["born"] <= 46 and (q["died"] is None or q["died"] >= p["born"]), "mothers bear living children"
            else:
                assert q["died"] is None or q["died"] >= p["born"] - 1
        assert (p["father"] < 0) == (p["mother"] < 0), "children have both parents or neither"
        for s, y, _ in p["spouses"]:
            q = P[s]
            assert any(x[0] == p["id"] for x in q["spouses"]), "marriage is mutual"
            assert y >= max(p["born"], q["born"]) + 14
    # no one is their own ancestor
    for p in P[:400]:
        seen, stack = set(), [p["father"], p["mother"]]
        while stack:
            a = stack.pop()
            if a < 0 or a in seen:
                continue
            assert a != p["id"]
            seen.add(a)
            stack += [P[a]["father"], P[a]["mother"]]


def test_houses_follow_the_thrones(any_world):
    soc, pres = any_world.society, any_world.present
    fams = soc.families
    for cid, st in pres.countries.items():
        if st["dynasty"] < 0:
            continue
        fam = next(f for f in fams if f["dynasty"] == st["dynasty"])
        assert fam["kind"] == "royal" and fam["status"] == "reigning"
        head = soc.people[fam["head"]]
        assert head["figure"] == st["head_of_state"], "the reigning house is led by the monarch"
    for f in fams:
        assert f["members"], "families have members"
        assert all(soc.people[m]["family"] == f["id"] for m in f["members"])
        for c in f["claims"]:
            assert f["kind"] == "royal" and f["status"] == "deposed" and soc.people[c["claimant"]]["died"] is None
        for rv in f["rivals"]:
            assert any(x["family"] == f["id"] for x in fams[rv["family"]]["rivals"]), "rivalry is mutual"


def test_family_chronicles_are_real_history(any_world):
    soc, hist = any_world.society, any_world.history
    T = hist.present_year
    for f in soc.families:
        for e in f["chronicle"]:
            if e.get("event", -1) >= 0:
                ev = hist.events[e["event"]]
                if e["kind"] == "origin":
                    assert ev.year <= e["year"] + 1, "a family rises from something that already happened"
                else:
                    assert abs(ev.year - e["year"]) <= 1
            if e["kind"] == "fought":
                p = soc.people[e["person"]]
                assert p["born"] + 16 <= e["year"] and (p["died"] is None or p["died"] >= e["year"])
                assert hist.events[e["event"]].type == "battle"
                if e["killed"]:
                    assert p["died"] == e["year"]
            if e["kind"] == "calamity":
                for d in e.get("dead", []):
                    assert soc.people[d]["died"] == e["year"]
            assert e["year"] <= T


def test_notable_citizens(any_world):
    soc, hist, pres = any_world.society, any_world.history, any_world.present
    T = hist.present_year
    notables = [p for p in soc.people if p["notable"]]
    assert len(notables) >= 20
    for p in notables:
        s = hist.settlements[p["home"]]
        assert p["died"] is None and T - p["born"] >= 20 and s.ruined is None
        assert str(p["country"]) in pres.countries
        for kind, other, since, ev in p["ties"]:
            back = soc.people[other]
            assert any(t[1] == p["id"] for t in back["ties"])
        for y, frm, to, kind, ev, mig in p["moves"]:
            assert p["born"] <= y <= T and to == p["home"]
    kinds = {p["notable"] for p in notables}
    assert len(kinds) >= 6, "towns have a variety of notable people"


def test_migrations_and_communities(any_world):
    soc, hist = any_world.society, any_world.history
    S, C = hist.settlements, hist.countries
    for m in soc.migrations:
        assert m["people"] >= 10 and m["year"] <= m["end_year"] <= hist.present_year
        for k in ("from_settlement", "to_settlement"):
            assert -1 <= m[k] < len(S)
        assert 0 <= m["from_country"] < len(C) and 0 <= m["to_country"] < len(C)
        if m.get("event", -1) >= 0:
            assert abs(hist.events[m["event"]].year - m["year"]) <= 1
    for c in soc.communities:
        assert 0 < c["share"] <= 0.45 and S[c["settlement"]].ruined is None
        assert all(soc.migrations[i]["to_settlement"] == c["settlement"] for i in c["migrations"])


def test_demographics_add_up(any_world):
    soc, pres, hist = any_world.society, any_world.present, any_world.history
    T = hist.present_year
    for cid, st in pres.countries.items():
        d = soc.demographics["countries"][cid]
        total = sum(m + f for _, m, f in d["pyramid"])
        assert abs(total - st["population"]) <= max(50, 0.02 * st["population"])
        assert abs(sum(v for _, v in d["classes"]) - 1) < 0.02
        assert 0 < d["literacy"] <= 1 and all(0 <= v <= 1 for v in d["literacy_by_class"].values())
        assert abs(sum(v for _, v in d["ethnic"]) - 1) < 0.05
        assert 15 <= d["life_expectancy"] <= 90 and 0 < d["median_age"] < 60
        for n in d["pyramid_notes"]:
            ev = hist.events[n["event"]]
            assert T - ev.year == n["age"] and any(p["kind"] == "country" and p["id"] == int(cid) for p in ev.participants)


def test_society_text_links_resolve(any_world):
    soc, hist, pres, wl = any_world.society, any_world.history, any_world.present, any_world.wildlife
    sizes = {"country": len(hist.countries), "settlement": len(hist.settlements), "figure": len(hist.figures),
             "event": len(hist.events), "religion": len(hist.religions), "culture": len(hist.cultures),
             "landmark": len(hist.landmarks), "dynasty": len(hist.dynasties), "province": len(pres.provinces),
             "faction": len(pres.factions), "species": len(wl.species), "person": len(soc.people), "family": len(soc.families)}
    X = any_world.narrative.data
    texts = [t["bio"] for t in X["people"].values()] + [t["summary"] for t in X["families"].values()]
    texts += [line for t in X["families"].values() for line in t["chronicle"]] + list(X["society"]["countries"].values())
    assert texts
    for text in texts:
        assert "None" not in text
        for kind, id_ in TOKEN.findall(text):
            assert 0 <= int(id_) < sizes[kind], f"dangling [[{kind}:{id_}]] in {text[:80]}"


def test_society_is_deterministic(world):
    again = generate_society(world.config, world.geography, world.cultures, world.history, world.present)
    assert json.dumps(again.to_json(), sort_keys=True) == json.dumps(world.society.to_json(), sort_keys=True)


def test_adding_people_keeps_every_other_name(world):
    """Older worlds gain people and families without renaming anything they already had."""
    w = world
    before = generate_names(w.config, w.geography, w.cultures, w.history, w.present, w.wildlife, None).data
    after = w.naming.data
    for section in ("figures", "settlements", "countries", "dynasties", "events", "species", "factions", "provinces"):
        assert before.get(section) == after.get(section), section
    assert after["people"] and after["families"]


def test_old_worlds_get_their_people(world):
    from worldgen.pipeline import World
    old = World(config=world.config, stages={k: v for k, v in world.stages.items() if k not in ("society", "news")})
    assert missing_additive_stages(old) == ["society", "heritage", "cities", "military", "naming", "narrative", "news"]


def test_society_in_the_payload(modern_world):
    p = build_payload(modern_world)
    soc = p["society"]
    assert soc["people"] and soc["families"] and soc["demographics"]["countries"]
    named = [x for x in soc["people"] if x.get("name")]
    assert len(named) == len(soc["people"])
    # compaction only drops fields at their defaults: ids and years of 0 survive
    for x, p in zip(soc["people"], modern_world.society.people):
        for k in ("born", "country", "culture", "home", "cls", "sex"):
            assert x[k] == p[k], k
