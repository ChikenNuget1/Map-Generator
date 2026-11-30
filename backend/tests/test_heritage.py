"""Heritage: every people has traditions of all ten kinds that fit their land and history; traditions spread only along
real contacts; peoples born of contact keep both parents' ways; names and prose resolve."""
import json
import re

import pytest

from worldgen.heritage import _Builder, _Ctx, generate_heritage
from worldgen.heritage_data import CATEGORIES
from worldgen.naming import generate_names
from worldgen.payload import build_heritage, build_payload
from worldgen.pipeline import World, missing_additive_stages

TOKEN = re.compile(r"\[\[(\w+):(-?\d+)(?:\|\w+)?\]\]")


@pytest.fixture(params=["world", "modern_world"])
def any_world(request):
    return request.getfixturevalue(request.param)


def test_every_people_has_every_kind_of_tradition(any_world):
    her, cultures = any_world.heritage, any_world.history.cultures
    assert len(her.profiles) == len(cultures)
    for c, prof in zip(cultures, her.profiles):
        for cat in CATEGORIES:
            assert prof["elements"][cat], f"culture {c.id} has no {cat}"
        own = [e for e in her.elements if e["culture"] == c.id]
        assert {e["category"] for e in own} >= {"cuisine", "clothing", "music", "customs", "architecture"}


def test_traditions_fit_land_and_history(any_world):
    w = any_world
    her, hist = w.heritage, w.history
    b = _Builder(w.config, w.geography, w.resources, w.cultures, hist, w.present, w.wildlife, w.society)
    species = {sp["id"] for sp in w.wildlife.species}
    for e in her.elements:
        c = hist.cultures[e["culture"]]
        assert e["born"] <= hist.present_year
        for sp in e.get("species", []):
            assert sp in species
        if e["kind"] == "dish" and not e.get("fusion"):
            ctx = _Ctx(b, c)
            assert e["main"] in ctx.ingredients or e["main"] == "game", f"{e['main']} is not a food of culture {c.id}"
        if e["kind"] == "work":
            ev = hist.events[e["event"]]
            assert ev.type == "work" and hist.figures[e["figure"]].culture == c.id and ev.year == e["born"]
        if e["kind"] == "commemoration" and e.get("country") is not None:
            assert hist.countries[e["country"]].culture == c.id
            if e.get("event", -1) >= 0:
                assert hist.events[e["event"]].year <= e["born"]
            assert not [s for s in e["spread"] if s[2] != "fusion"], "a people does not celebrate another's national days"
        if e["kind"] == "folk_hero":
            assert hist.figures[e["figure"]].culture == c.id
        if e["kind"] == "garment" and c.environment.get("cold", 0) > 0.3:
            assert e["what"] not in ("loose flowing robe", "light open tunic", "wrapped skirt-cloth")


def test_traditions_spread_along_real_contacts(any_world):
    her, T = any_world.heritage, any_world.history.present_year
    links = {(c["from"], c["to"], c["via"]): c for c in her.contacts}
    for e in her.elements:
        holders = {e["culture"]: e["born"]}
        for dst, year, via, src, ev in e["spread"]:
            assert dst != e["culture"] and year >= e["born"] and year <= T
            if via == "fusion":
                c = any_world.history.cultures[dst]
                assert src in (c.parent, c.secondary)
                continue
            if via == "trade" and ev == -1 and (e["kind"] in ("fashion", "era_style", "era_art", "prose", "genre") or e.get("codified")):
                continue                     # the inventions of the age travel with world trade
            assert (src, dst, via) in links, f"no {via} contact from {src} to {dst}"
            ct = links[(src, dst, via)]
            assert ct["start"] <= year <= ct["end"] + 1
            holders[dst] = year


def test_peoples_born_of_contact_keep_both_ways():
    from conftest import small_config
    from worldgen.pipeline import generate_world
    w = generate_world(small_config(seed=5, size="medium", setting="historical", countries=12, settlements=220))
    fused = [c for c in w.history.cultures if c.secondary >= 0]
    assert fused, "a long contact produced a new people"
    for c in fused:
        prof = w.heritage.profiles[c.id]
        origins = {w.heritage.elements[int(k)]["culture"] for k in prof["holds"]}
        assert c.parent in origins and c.secondary in origins
        langs = w.naming.data["languages"]
        assert langs[str(c.id)]["donor"] == c.secondary
        ev = w.history.events[c.origin_event]
        assert ev.type == "culture_emerged" and ev.data["reason"] in ("fusion", "creole")
    blends = [e for e in w.heritage.elements if e.get("fusion")]
    for e in blends:
        a, b = (w.heritage.elements[p] for p in e["parents"])
        assert a["culture"] != b["culture"]


def test_heritage_names_and_text(any_world):
    w = any_world
    N, X = w.naming.data["heritage"], w.narrative.data["heritage"]
    sizes = {"country": len(w.history.countries), "settlement": len(w.history.settlements), "figure": len(w.history.figures),
             "event": len(w.history.events), "religion": len(w.history.religions), "culture": len(w.history.cultures),
             "landmark": len(w.history.landmarks), "species": len(w.wildlife.species)}
    for e in w.heritage.elements:
        n = N[str(e["id"])]
        if e.get("concepts"):
            assert n["name"] or n["native"]
        for dst, *_ in e["spread"]:
            if n.get("native") and not str(n.get("name", "")).startswith(("the ", "[[")):
                assert str(dst) in n["local"]
        texts = [X["elements"][str(e["id"])]["text"]] + list(X["elements"][str(e["id"])]["adoptions"].values()) + [n.get("name") or ""]
        for t in texts:
            assert "None" not in t
            for kind, id_ in TOKEN.findall(t):
                assert 0 <= int(id_) < sizes[kind], f"dangling [[{kind}:{id_}]] in {t[:60]}"
    for cid, ct in X["cultures"].items():
        assert ct["portrait"] and ct["influence"]


def test_heritage_is_deterministic(world):
    again = generate_heritage(world.config, world.geography, world.resources, world.cultures, world.history, world.present,
                              world.wildlife, world.society)
    assert json.dumps(again.to_json(), sort_keys=True) == json.dumps(world.heritage.to_json(), sort_keys=True)


def test_adding_heritage_keeps_every_other_name(world):
    w = world
    before = generate_names(w.config, w.geography, w.cultures, w.history, w.present, w.wildlife, w.society, w.cities, None).data
    for section in ("figures", "settlements", "countries", "species", "people", "families", "cities", "languages"):
        assert before.get(section) == w.naming.data.get(section), section


def test_old_worlds_get_their_heritage(world):
    old = World(config=world.config, stages={k: v for k, v in world.stages.items() if k != "heritage"})
    assert missing_additive_stages(old) == ["heritage", "naming", "narrative"]


def test_heritage_payload(modern_world):
    p = build_payload(modern_world)
    assert p["heritage"]["summary"] and "edges" in p["heritage"]
    h = build_heritage(modern_world, 0)
    assert h["elements"] and h["portrait"]
    cats = {e["category"] for e in h["elements"]}
    assert cats == set(CATEGORIES)
    for e in h["elements"]:
        assert e["text"]
        if e["culture"] != 0:
            assert e["acquired"]["text"]
