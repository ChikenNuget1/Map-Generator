"""Reproducibility, partial regeneration, persistence round trips."""
import copy
import hashlib
import json

from conftest import small_config
from worldgen.pipeline import World, downstream, generate_world, regenerate


def _digest(world) -> str:
    return hashlib.sha256(json.dumps(world.to_documents(), sort_keys=True).encode()).hexdigest()


def test_same_seed_same_world():
    a = generate_world(small_config(seed=42, history_depth=0.4))
    b = generate_world(small_config(seed=42, history_depth=0.4))
    assert _digest(a) == _digest(b)


def test_different_seed_different_world():
    a = generate_world(small_config(seed=42, history_depth=0.4))
    b = generate_world(small_config(seed=43, history_depth=0.4))
    assert _digest(a) != _digest(b)


def test_downstream_order():
    assert downstream("naming") == ["naming", "narrative", "news"]
    assert downstream("history") == ["history", "present", "wildlife", "society", "heritage", "cities", "military", "naming", "narrative",
                                     "news"]
    assert downstream("society") == ["society", "heritage", "cities", "military", "naming", "narrative", "news"]
    assert downstream("cities") == ["cities", "naming", "narrative", "news"]
    assert downstream("wildlife") == ["wildlife", "heritage", "military", "naming", "narrative", "news"]
    assert downstream("military") == ["military", "naming", "narrative", "news"]
    assert downstream("news") == ["news"]
    assert downstream("geography")[0] == "geography" and len(downstream("geography")) == 13


def test_new_names_keep_structure(world):
    w = World(config=copy.deepcopy(world.config), stages=dict(world.stages))
    before_history = json.dumps(w.history.to_json(), sort_keys=True)
    before_names = w.naming.data["settlements"]
    w, redone = regenerate(w, "naming")
    assert redone == ["naming", "narrative", "news"]
    assert json.dumps(w.history.to_json(), sort_keys=True) == before_history
    after = w.naming.data["settlements"]
    changed = sum(1 for k in before_names if before_names[k]["name"] != after[k]["name"])
    assert changed > len(before_names) * 0.8


def test_replayed_history_keeps_geography(world):
    w = World(config=copy.deepcopy(world.config), stages=dict(world.stages))
    geo_before = json.dumps(w.geography.to_json(), sort_keys=True)
    cultures_before = json.dumps(w.cultures.to_json(), sort_keys=True)
    w, _ = regenerate(w, "history")
    assert json.dumps(w.geography.to_json(), sort_keys=True) == geo_before
    assert json.dumps(w.cultures.to_json(), sort_keys=True) == cultures_before


def test_documents_round_trip(world):
    docs = json.loads(json.dumps(world.to_documents()))
    restored = World.from_documents(world.config, docs)
    assert _digest(restored) == _digest(world)
