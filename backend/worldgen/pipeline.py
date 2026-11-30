"""Generation pipeline: stage DAG, seeds, persistence documents and regeneration.

    geography → resources → cultures → history → present → wildlife → society → heritage, cities, military
                                          └──→ naming ──→ narrative ──→ news (all read present, wildlife and society)

Each stage has its own seed (derived from the world seed, or overridden after a
re-roll), so regenerating one stage leaves the random streams of every other stage
untouched. Regenerating a stage re-runs it and everything downstream of it.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from .config import STAGES, WorldConfig
from .culture.cultures import Cultures, generate_cultures
from .geography import Geography, generate_geography
from .history import History, generate_history
from .naming import Names, generate_names
from .narrative import Narrative, generate_narrative
from .present import Present, generate_present
from .resources import Resources, generate_resources
from .wildlife import Wildlife, generate_wildlife
from .society import Society, generate_society
from .cities import Cities, generate_cities
from .heritage import Heritage, generate_heritage
from .military import Military, generate_military
from .news import News, generate_news
from .rng import derive_seed

DEPENDS = {
    "geography": (),
    "resources": ("geography",),
    "cultures": ("geography", "resources"),
    "history": ("geography", "resources", "cultures"),
    "present": ("geography", "resources", "cultures", "history"),
    "wildlife": ("geography", "resources", "cultures", "history", "present"),
    "society": ("geography", "cultures", "history", "present"),
    "heritage": ("geography", "resources", "cultures", "history", "present", "wildlife", "society"),
    "cities": ("geography", "cultures", "history", "present", "society"),
    "military": ("geography", "resources", "cultures", "history", "present", "wildlife", "society"),
    "naming": ("geography", "cultures", "history", "present", "wildlife", "society", "heritage", "cities", "military"),
    "narrative": ("geography", "cultures", "history", "present", "wildlife", "society", "heritage", "cities", "military", "naming"),
    "news": ("geography", "cultures", "history", "present", "wildlife", "society", "naming"),
}
CLASSES = {"geography": Geography, "resources": Resources, "cultures": Cultures, "history": History,
           "present": Present, "wildlife": Wildlife, "society": Society, "heritage": Heritage, "cities": Cities, "military": Military, "naming": Names, "narrative": Narrative, "news": News}
REGENERABLE = {
    "geography": "New geography (regenerates the whole world)",
    "resources": "Re-roll resources and settlement sites (and everything built on them)",
    "cultures": "Re-roll cultures and religions, then replay history",
    "history": "Replay history on the same land and peoples",
    "wildlife": "New wildlife: re-roll the animals and plants for the same land and history",
    "society": "New people: re-roll families, notable citizens and migrations on the same history",
    "cities": "New city plans: re-roll districts, places and streets on the same history",
    "heritage": "New traditions: re-roll each people's cuisine, dress, music, letters, sport, festivals, customs, building, folklore and arts",
    "military": "New militaries: re-roll forces, doctrine, bases, equipment, intelligence and the military chronicle on the same history",
    "naming": "New names only — structure, dates and borders stay identical",
    "news": "Fresh news: new headlines, rumours and reports from the same moment",
}


def downstream(stage: str) -> list[str]:
    """``stage`` plus every stage that depends on it, in pipeline order."""
    affected = {stage}
    for s in STAGES:
        if any(d in affected for d in DEPENDS[s]):
            affected.add(s)
    return [s for s in STAGES if s in affected]


def _run(stage: str, cfg: WorldConfig, st: dict):
    if stage == "geography":
        return generate_geography(cfg)
    if stage == "resources":
        return generate_resources(cfg, st["geography"])
    if stage == "cultures":
        return generate_cultures(cfg, st["geography"], st["resources"])
    if stage == "history":
        return generate_history(cfg, st["geography"], st["resources"], st["cultures"])
    if stage == "present":
        return generate_present(cfg, st["geography"], st["resources"], st["cultures"], st["history"])
    if stage == "wildlife":
        return generate_wildlife(cfg, st["geography"], st["resources"], st["cultures"], st["history"], st["present"])
    if stage == "society":
        return generate_society(cfg, st["geography"], st["cultures"], st["history"], st["present"])
    if stage == "heritage":
        return generate_heritage(cfg, st["geography"], st["resources"], st["cultures"], st["history"], st["present"],
                                 st.get("wildlife"), st.get("society"))
    if stage == "cities":
        return generate_cities(cfg, st["geography"], st["cultures"], st["history"], st["present"], st.get("society"))
    if stage == "military":
        return generate_military(cfg, st["geography"], st["resources"], st["cultures"], st["history"], st["present"],
                                 st.get("wildlife"), st.get("society"))
    if stage == "naming":
        return generate_names(cfg, st["geography"], st["cultures"], st["history"], st["present"], st.get("wildlife"),
                              st.get("society"), st.get("cities"), st.get("heritage"), st.get("military"))
    if stage == "narrative":
        return generate_narrative(cfg, st["geography"], st["cultures"], st["history"], st["present"], st["naming"],
                                  st.get("wildlife"), st.get("society"), st.get("cities"), st.get("heritage"), st.get("military"))
    if stage == "news":
        return generate_news(cfg, st["geography"], st["cultures"], st["history"], st["present"], st.get("wildlife"),
                             st["naming"], st.get("society"))
    raise ValueError(stage)


@dataclass
class World:
    config: WorldConfig
    stages: dict = field(default_factory=dict)
    timings: dict = field(default_factory=dict)

    def __getattr__(self, item):
        stages = self.__dict__.get("stages", {})
        if item in stages:
            return stages[item]
        raise AttributeError(item)

    def to_documents(self) -> dict:
        return {name: self.stages[name].to_json() for name in STAGES if name in self.stages}

    @classmethod
    def from_documents(cls, config: WorldConfig, docs: dict) -> "World":
        return cls(config=config, stages={name: CLASSES[name].from_json(docs[name]) for name in STAGES if name in docs})


def generate_world(cfg: WorldConfig, progress=None) -> World:
    cfg = cfg.validated()
    world = World(config=cfg)
    for stage in STAGES:
        t = time.perf_counter()
        if progress:
            progress(stage)
        world.stages[stage] = _run(stage, cfg, world.stages)
        world.timings[stage] = round(time.perf_counter() - t, 3)
    return world


def refresh(world: World, stages: list[str]) -> World:
    """Re-run stages with their existing seeds (no re-roll), e.g. after the generator learned to name things
    better. Deterministic stages give identical output for everything they produced before."""
    for s in STAGES:
        if s in stages:
            t = time.perf_counter()
            world.stages[s] = _run(s, world.config, world.stages)
            world.timings[s] = round(time.perf_counter() - t, 3)
    return world


def missing_additive_stages(world: World) -> list[str]:
    """Stages added after a world was saved that only add new material (nothing else changes when they run)."""
    if "naming" not in world.stages:
        return []
    if "society" not in world.stages:
        # people and families are new: name them, write about them and let the news mention them
        return ["society", "heritage", "cities", "military", "naming", "narrative", "news"]
    missing = [s for s in ("heritage", "cities", "military") if s not in world.stages]
    if missing:
        # traditions, districts and places, or armed forces are new: name and describe them. The military needs officers,
        # which society (re-run with its own seed, so every existing person and family stays as it was) tops up.
        return (["society"] if "military" in missing else []) + missing + ["naming", "narrative"]
    return ["news"] if "news" not in world.stages else []


def needs_name_refresh(world: World) -> bool:
    """Worlds saved while species still had English common names (before names came from world languages)."""
    names = world.stages.get("naming")
    if "wildlife" not in world.stages or names is None:
        return False
    from .naming import SPECIES_NAMING_VERSION
    species = names.data.get("species") or {}
    return bool(species) and names.data.get("wildlife_naming", {}).get("version") != SPECIES_NAMING_VERSION


def regenerate(world: World, stage: str, seed: int | None = None) -> tuple[World, list[str]]:
    if stage not in REGENERABLE:
        raise ValueError(f"stage '{stage}' cannot be regenerated on its own")
    cfg = world.config
    current = cfg.stage_seed(stage)
    cfg.stage_seeds[stage] = int(seed) if seed is not None else derive_seed(current, "reroll")
    redo = downstream(stage)
    for s in redo:
        t = time.perf_counter()
        world.stages[s] = _run(s, cfg, world.stages)
        world.timings[s] = round(time.perf_counter() - t, 3)
    return world, redo
