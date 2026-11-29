"""Wildlife: species fit their climate and setting, and their fortunes follow the world's history."""
from collections import Counter

import pytest

from conftest import small_config
from worldgen.payload import build_payload
from worldgen.pipeline import generate_world
from worldgen.wildlife_data import BIOME_GROUP


@pytest.fixture(params=["world", "modern_world"])
def any_world(request):
    return request.getfixturevalue(request.param)


def _cells(runs):
    return [c for start, length in runs for c in range(start, start + length)]


def test_every_landmass_has_an_ecosystem(any_world):
    geo, wl = any_world.geography, any_world.wildlife
    big = Counter(int(l) for l in geo.landmass[geo.water == 0] if l >= 0)
    for lm, cells in big.items():
        if cells < 200:
            continue
        here = [s for s in wl.species if s["landmass"] == lm and s["kind"] == "wild"]
        roles = {s["role"] for s in here}
        assert any(s["kingdom"] == "plant" for s in here), f"landmass {lm} has no plants"
        assert roles & {"grazer", "browser"}, f"landmass {lm} has no grazers"
        assert roles & {"predator", "apex predator"}, f"landmass {lm} has no predators"


def test_species_live_where_their_habitat_is(any_world):
    geo, wl = any_world.geography, any_world.wildlife
    for s in wl.species:
        if s["kind"] != "wild":
            continue
        cells = _cells(s["range"])
        assert cells, f"species {s['id']} has no range"
        if s["landmass"] >= 0:
            assert all(geo.landmass[c] == s["landmass"] or geo.water[c] == 2 for c in cells[:200]), "ranges stay on their landmass"
        land_cells = [c for c in cells if geo.water[c] == 0]
        if s["habitats"] and land_cells and not set(s["habitats"]) & {"alpine", "coast", "freshwater"}:
            groups = {BIOME_GROUP.get(int(geo.biome[c])) for c in land_cells}
            assert groups & set(s["habitats"]), f"{s['archetype']} lives outside its habitats"
        if s.get("current"):
            assert set(_cells(s["current"])) <= set(cells), "today's range lies within the historic range"


def test_extinctions_and_status_come_from_history(any_world):
    hist, wl = any_world.history, any_world.wildlife
    for s in wl.species:
        assert s["status"] in ("LC", "NT", "VU", "EN", "CR", "EX", "UNC", "DOM", "CULT", "INTR", "FER")
        ex = s.get("extinct")
        if s["status"] == "EX":
            assert ex and 1 <= ex["year"] <= hist.present_year
            assert ex["cause"] in ("hunted", "harvested", "habitat", "persecuted", "collapse", "introduced")
            if ex.get("settlement", -1) >= 0:
                assert hist.settlements[ex["settlement"]].founded <= ex["year"], "blamed town existed at the time"
            assert not s.get("current") and not s.get("national_of"), "extinct species are not in today's range or symbols"
        else:
            assert ex is None


def test_tame_species_follow_peoples(any_world):
    hist, wl = any_world.history, any_world.wildlife
    staples = {st for c in hist.cultures for st in c.staples}
    tame = [s for s in wl.species if s["kind"] in ("domestic", "cultivated", "introduced", "feral")]
    assert any(s["archetype"] == "dog" for s in tame), "every world keeps dogs"
    if "wheat bread" in staples:
        assert any(s["archetype"] == "wheat" for s in tame)
    for s in tame:
        assert 0 <= s["domestication"]["culture"] < len(hist.cultures)
        if s.get("ancestor") is not None:
            assert s["id"] in wl.species[s["ancestor"]].get("descendants", [])


def test_lore_links_are_real(any_world):
    hist, wl = any_world.history, any_world.wildlife
    for s in wl.species:
        for sa in s.get("sacred", []):
            assert sa["deity"] < len(hist.religions[sa["religion"]].deities)
        for e in s.get("incursions", []):
            assert hist.events[e].type == "beast_incursion"
        for e in s.get("famines", []):
            assert hist.events[e].type == "famine"
        if s.get("described"):
            ev = hist.events[s["described"]["event"]]
            assert ev.type == "work" and any(p["id"] == s["described"]["figure"] for p in ev.participants)
        for sid in s.get("named_places", []):
            assert s["name_spec"]["concept"] in hist.settlements[sid].name_spec.get("concepts", [])
    for cid, entry in wl.national.items():
        assert str(cid) in any_world.present.countries
        for sid in entry.values():
            assert int(cid) in wl.species[sid]["national_of"]


def test_settings_shape_the_cast():
    fantasy = generate_world(small_config(seed=3, setting="high_fantasy"))
    scifi = generate_world(small_config(seed=3, setting="scifi"))
    assert any(s["kind"] == "magic" for s in fantasy.wildlife.species), "magic is real in high fantasy"
    assert all(s["kind"] in ("alien", "introduced") for s in scifi.wildlife.species), "a colony world has native alien life"
    assert any(s["kind"] == "introduced" for s in scifi.wildlife.species)


def test_payload_entries_read_like_a_field_guide(modern_world):
    p = build_payload(modern_world)
    species = p["wildlife"]["species"]
    names = [s["name"] for s in species]
    assert len(set(names)) == len(names), "common names are unique"
    for s in species:
        assert s["scientific"].count(" ") == 1 and s["scientific"][0].isupper()
        assert s["name"] in s["text"]["summary"], "the description names the species"
        assert "name_spec" not in s


def test_names_come_from_world_languages(any_world):
    hist, wl = any_world.history, any_world.wildlife
    names = any_world.naming.data["species"]
    texts = any_world.narrative.data["species"]
    for s in wl.species:
        n = names[str(s["id"])]
        word = n["name"].lower()
        assert " " not in word and "'" not in word, f"'{n['name']}' reads like an English name"
        if s.get("likeness"):
            assert s["likeness"].split()[-1] not in word.split(), "the name does not give the creature away"
            assert s["likeness"].split()[-1] in texts[str(s["id"])]["summary"].lower(), "the description says what it is"
        ety = n["etymology"]
        assert ety["words"] and len(ety["words"]) == len(ety["glosses"])
        if s.get("described"):
            assert ety["culture"] == hist.figures[s["described"]["figure"]].culture, "named in the describer's tongue"
        elif s.get("domestication"):
            assert ety["culture"] == s["domestication"]["culture"], "named by the people who first tamed or planted it"
        assert all(c != ety["culture"] for c, _ in n["native"]), "other names come from other peoples"
