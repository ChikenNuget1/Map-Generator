"""HTTP API for the worldbuilding engine.

Run from the ``backend`` directory:
    uvicorn app.main:app --reload --port 8000
"""
from __future__ import annotations

import json
import os
import random
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from worldgen import GENERATOR_VERSION
from worldgen.config import PARAMETERS, WorldConfig
from worldgen.culture.inspirations import INSPIRATION_GROUPS
from worldgen.payload import build_payload, build_city, build_heritage
from worldgen.pipeline import (REGENERABLE, generate_world, missing_additive_stages, needs_name_refresh, refresh,
                               regenerate)
from worldgen.road_links import needs_road_links, upgrade_saved_roads
from worldgen.settings import SETTINGS

from .llm import LLMError, build_fact_sheet, get_provider, validate
from .storage import Store

DB_PATH = os.environ.get("WORLDGEN_DB", str(Path(__file__).resolve().parent.parent / "data" / "worlds.sqlite3"))
store = Store(DB_PATH)
provider = get_provider()
_payload_cache: dict[str, bytes] = {}
_payload_lock = threading.Lock()
ENTITY_KINDS = {"country", "settlement", "figure", "dynasty", "event", "landmark", "culture", "religion", "feature",
                "province", "faction", "species", "person", "family", "force", "installation", "equipment"}

app = FastAPI(title="Procedural Worldbuilding Engine", version=GENERATOR_VERSION)
app.add_middleware(GZipMiddleware, minimum_size=2048)


def _summary(world) -> dict:
    pres = world.present
    return {"countries": pres.world.get("countries"), "settlements": pres.world.get("settlements"),
            "population": pres.world.get("population"), "present_year": pres.world.get("present_year"),
            "era": pres.world.get("era"), "calendar": world.history.calendar, "timings": world.timings}


_world_cache: dict = {}


def _load_upgraded(world_id: str):
    """A saved world, brought up to date with anything added since it was saved (and saved again if it changed)."""
    world = store.load_world(world_id)
    if world is None:
        raise HTTPException(404, "World not found")
    if needs_name_refresh(world):
        # species named before names came from world languages: rename them in place, same seeds, nothing else moves
        world = refresh(world, ["naming", "narrative"])
        store.save_world(world_id, world, _summary(world))
    if needs_road_links(world):
        # worlds saved before every country's towns had to be joined by its own roads: add the missing roads and lanes
        upgrade_saved_roads(world)
        store.save_world(world_id, world, _summary(world))
    extra = missing_additive_stages(world)
    if extra:
        # stages added since this world was saved, which only add material (e.g. the news)
        world = refresh(world, extra)
        store.save_world(world_id, world, _summary(world))
    return world


def _keep_world(world_id: str, world) -> None:
    with _payload_lock:
        _world_cache.pop(world_id, None)
        _world_cache[world_id] = world
        while len(_world_cache) > 2:
            _world_cache.pop(next(iter(_world_cache)))


def _payload_bytes(world_id: str) -> bytes:
    with _payload_lock:
        if world_id in _payload_cache:
            return _payload_cache[world_id]
    world = _load_upgraded(world_id)
    data = json.dumps(build_payload(world, world_id, store.overrides(world_id)), separators=(",", ":")).encode()
    with _payload_lock:
        _payload_cache[world_id] = data
        while len(_payload_cache) > 4:
            _payload_cache.pop(next(iter(_payload_cache)))
    _keep_world(world_id, world)
    return data


def _invalidate(world_id: str) -> None:
    with _payload_lock:
        _payload_cache.pop(world_id, None)
        _world_cache.pop(world_id, None)


def _world(world_id: str):
    """The loaded (and upgraded) world, kept beside the payload cache for on-demand pieces such as city plans."""
    with _payload_lock:
        if world_id in _world_cache:
            return _world_cache[world_id]
    # the payload may still be cached after the world itself was dropped to make room for others: load it again
    world = _load_upgraded(world_id)
    _keep_world(world_id, world)
    return world


# ----------------------------------------------------------------------- meta
@app.get("/api/health")
def health():
    return {"ok": True, "version": GENERATOR_VERSION}


@app.get("/api/meta")
def meta():
    return {
        "version": GENERATOR_VERSION,
        "parameters": PARAMETERS,
        "defaults": WorldConfig().to_dict(),
        "inspiration_groups": INSPIRATION_GROUPS,
        "settings": {k: {"label": s.label, "description": s.description, "years": s.default_years}
                     for k, s in SETTINGS.items()},
        "regenerable": REGENERABLE,
        "llm": {"available": provider.available(), "provider": provider.name, "model": provider.model},
    }


# --------------------------------------------------------------------- worlds
class CreateWorld(BaseModel):
    config: dict = {}


class Regenerate(BaseModel):
    stage: str
    seed: int | None = None


class EntityEdit(BaseModel):
    name: str | None = None
    notes: str | None = None


@app.get("/api/worlds")
def list_worlds():
    return store.list_worlds()


@app.post("/api/worlds")
def create_world(body: CreateWorld):
    cfg_dict = dict(body.config or {})
    if not cfg_dict.get("seed"):
        cfg_dict["seed"] = random.randint(1, 2 ** 31)
    cfg = WorldConfig.from_dict(cfg_dict)
    world = generate_world(cfg)
    world_id = store.new_id()
    store.save_world(world_id, world, _summary(world))
    return {"id": world_id, "name": cfg.name, "seed": cfg.seed, "summary": _summary(world)}


@app.get("/api/worlds/{world_id}")
def get_world(world_id: str):
    return Response(content=_payload_bytes(world_id), media_type="application/json")


@app.get("/api/worlds/{world_id}/cities/{settlement_id}")
def get_city(world_id: str, settlement_id: int):
    world = _world(world_id)
    if world is None:
        raise HTTPException(404, "World not found")
    city = build_city(world, settlement_id)
    if city is None:
        raise HTTPException(404, "No such town")
    return city


@app.get("/api/worlds/{world_id}/cultures/{culture_id}/heritage")
def get_heritage(world_id: str, culture_id: int):
    world = _world(world_id)
    if world is None:
        raise HTTPException(404, "World not found")
    her = build_heritage(world, culture_id)
    if her is None:
        raise HTTPException(404, "No such people")
    return her


@app.delete("/api/worlds/{world_id}")
def delete_world(world_id: str):
    _invalidate(world_id)
    if not store.delete_world(world_id):
        raise HTTPException(404, "World not found")
    return {"deleted": world_id}


@app.post("/api/worlds/{world_id}/regenerate")
def regenerate_world(world_id: str, body: Regenerate):
    world = store.load_world(world_id)
    if world is None:
        raise HTTPException(404, "World not found")
    if body.stage not in REGENERABLE:
        raise HTTPException(400, f"Stage must be one of {sorted(REGENERABLE)}")
    world, redone = regenerate(world, body.stage, body.seed)
    store.save_world(world_id, world, _summary(world))
    store.clear_lore(world_id)           # cached prose was checked against facts that no longer hold
    _invalidate(world_id)
    return {"id": world_id, "regenerated": redone, "summary": _summary(world)}


@app.patch("/api/worlds/{world_id}/entities/{kind}/{eid}")
def edit_entity(world_id: str, kind: str, eid: int, body: EntityEdit):
    if kind not in ENTITY_KINDS:
        raise HTTPException(400, "Unknown entity kind")
    if store.load_world(world_id) is None:
        raise HTTPException(404, "World not found")
    data = store.set_override(world_id, f"{kind}:{eid}", body.model_dump())
    _invalidate(world_id)
    return {"entity": f"{kind}:{eid}", "override": data}


# ----------------------------------------------------------------------- lore
@app.get("/api/worlds/{world_id}/lore/{kind}/{eid}")
def get_lore(world_id: str, kind: str, eid: int):
    cached = store.get_lore(world_id, f"{kind}:{eid}")
    return {"available": provider.available(), "cached": cached}


@app.post("/api/worlds/{world_id}/lore/{kind}/{eid}")
def make_lore(world_id: str, kind: str, eid: int):
    if not provider.available():
        raise HTTPException(503, "No LLM provider is configured; templated descriptions remain available.")
    payload = json.loads(_payload_bytes(world_id))
    try:
        sheet = build_fact_sheet(payload, kind, eid)
        text = provider.write(sheet)
    except (StopIteration, KeyError):
        raise HTTPException(404, "Entity not found")
    except LLMError as e:
        raise HTTPException(502, str(e))
    report = validate(text, sheet)
    store.set_lore(world_id, f"{kind}:{eid}", text, report, provider.model or "")
    return {"text": text, "report": report, "model": provider.model}


# ------------------------------------------------------------ static frontend
_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if _DIST.exists():
    app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        target = _DIST / path
        if path and target.is_file():
            return FileResponse(target)
        return FileResponse(_DIST / "index.html")
