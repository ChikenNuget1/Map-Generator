"""News: every nation has current affairs of every kind, drawn from the world, and rumours know their truth."""
import re

import pytest

from worldgen.payload import build_payload

TOKEN = re.compile(r"\[\[(\w+):(-?\d+)(?:\|\w+)?\]\]")
CATEGORIES = {"official", "local", "international", "economic", "cultural", "rumour", "unverified"}


@pytest.fixture(params=["world", "modern_world"])
def any_world(request):
    return request.getfixturevalue(request.param)


def test_every_nation_has_every_kind_of_news(any_world):
    news, pres = any_world.news, any_world.present
    by = {}
    for it in news.items:
        by.setdefault(it["country"], set()).add(it["category"])
    for cid in pres.countries:
        assert by.get(int(cid)) == CATEGORIES, f"country {cid} is missing {CATEGORIES - by.get(int(cid), set())}"


def test_items_are_well_formed_and_linked(any_world):
    hist, pres, wl = any_world.history, any_world.present, any_world.wildlife
    sizes = {"country": len(hist.countries), "settlement": len(hist.settlements), "figure": len(hist.figures),
             "event": len(hist.events), "religion": len(hist.religions), "culture": len(hist.cultures),
             "feature": len(any_world.geography.features), "landmark": len(hist.landmarks), "dynasty": len(hist.dynasties),
             "province": len(pres.provinces), "faction": len(pres.factions), "species": len(wl.species),
             "person": len(any_world.society.people), "family": len(any_world.society.families)}
    for it in any_world.news.items:
        assert it["category"] in CATEGORIES and it["headline"] and it["body"] and it["source"]
        assert -40 <= it["days"] <= 60
        if it["category"] in ("rumour", "unverified"):
            assert it["truth"] in ("true", "false", "exaggerated", "unknown") and it["note"], "rumours carry their truth"
        else:
            assert "truth" not in it
        for text in (it["headline"], it["body"], it["source"], it.get("note") or ""):
            for kind, id_ in TOKEN.findall(text):
                assert 0 <= int(id_) < sizes[kind], f"dangling [[{kind}:{id_}]] in {text[:60]}"
        for kind, id_ in it["refs"]:
            assert 0 <= id_ < sizes[kind]


def test_news_follows_the_world(any_world):
    hist, pres = any_world.history, any_world.present
    T = hist.present_year
    for it in any_world.news.items:
        st = pres.countries[str(it["country"])]
        h = it["headline"]
        if "takes the throne" in h or "A new reign" in h:
            assert T - st["head_since"] <= 2, "an accession is only news when it is recent"
        if it["category"] == "rumour" and "ill?" in h:
            assert (it["truth"] == "true") == (st["head_of_state_age"] >= 74), "the ruler's illness rumour matches their age"
        if "Mobilisation" in h or "Levies called up" in h:
            assert st["military"]["at_war"], "only nations at war mobilise"
    # local papers belong to their nation's cities
    for o in any_world.news.outlets:
        assert hist.settlements[o["settlement"]].owners[-1][0] == o["country"]


def test_news_in_the_payload(modern_world):
    p = build_payload(modern_world)
    assert p["news"]["items"] and p["news"]["outlets"]
