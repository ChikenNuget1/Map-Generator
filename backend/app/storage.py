"""SQLite persistence.

A world is generated and read as a whole, so each stage's output is stored as one
compressed JSON document. User edits (renames, notes) live in a separate overlay
table keyed by entity reference, and LLM lore is cached per entity, so neither is
lost when the payload is rebuilt.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
import zlib
from collections import OrderedDict
from pathlib import Path

from worldgen.config import WorldConfig
from worldgen.pipeline import World

SCHEMA = """
CREATE TABLE IF NOT EXISTS worlds (
    id TEXT PRIMARY KEY, name TEXT, seed INTEGER, setting TEXT,
    created REAL, updated REAL, config TEXT, summary TEXT
);
CREATE TABLE IF NOT EXISTS world_stages (
    world_id TEXT, stage TEXT, data BLOB, PRIMARY KEY (world_id, stage)
);
CREATE TABLE IF NOT EXISTS overrides (
    world_id TEXT, entity TEXT, data TEXT, PRIMARY KEY (world_id, entity)
);
CREATE TABLE IF NOT EXISTS lore (
    world_id TEXT, entity TEXT, text TEXT, report TEXT, model TEXT, created REAL,
    PRIMARY KEY (world_id, entity)
);
"""


def _pack(obj) -> bytes:
    return zlib.compress(json.dumps(obj, separators=(",", ":")).encode("utf-8"), 6)


def _unpack(blob: bytes):
    return json.loads(zlib.decompress(blob).decode("utf-8"))


class Store:
    def __init__(self, path: str | Path, cache_size: int = 4):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.executescript(SCHEMA)
        self._cache: OrderedDict[str, World] = OrderedDict()
        self._cache_size = cache_size

    # --------------------------------------------------------------- worlds
    def new_id(self) -> str:
        return uuid.uuid4().hex[:12]

    def save_world(self, world_id: str, world: World, summary: dict) -> None:
        cfg = world.config
        docs = world.to_documents()
        now = time.time()
        with self._lock, self._db:
            row = self._db.execute("SELECT created FROM worlds WHERE id=?", (world_id,)).fetchone()
            created = row[0] if row else now
            self._db.execute(
                "INSERT OR REPLACE INTO worlds VALUES (?,?,?,?,?,?,?,?)",
                (world_id, cfg.name, cfg.seed, cfg.setting, created, now, json.dumps(cfg.to_dict()), json.dumps(summary)))
            for stage, doc in docs.items():
                self._db.execute("INSERT OR REPLACE INTO world_stages VALUES (?,?,?)", (world_id, stage, _pack(doc)))
            self._remember(world_id, world)

    def load_world(self, world_id: str) -> World | None:
        with self._lock:
            if world_id in self._cache:
                self._cache.move_to_end(world_id)
                return self._cache[world_id]
            row = self._db.execute("SELECT config FROM worlds WHERE id=?", (world_id,)).fetchone()
            if not row:
                return None
            cfg = WorldConfig.from_dict(json.loads(row[0]))
            docs = {stage: _unpack(blob) for stage, blob in
                    self._db.execute("SELECT stage, data FROM world_stages WHERE world_id=?", (world_id,))}
            world = World.from_documents(cfg, docs)
            self._remember(world_id, world)
            return world

    def _remember(self, world_id: str, world: World) -> None:
        self._cache[world_id] = world
        self._cache.move_to_end(world_id)
        while len(self._cache) > self._cache_size:
            self._cache.popitem(last=False)

    def list_worlds(self) -> list[dict]:
        with self._lock:
            rows = self._db.execute(
                "SELECT id, name, seed, setting, created, updated, summary FROM worlds ORDER BY updated DESC").fetchall()
        return [{"id": r[0], "name": r[1], "seed": r[2], "setting": r[3], "created": r[4], "updated": r[5],
                 "summary": json.loads(r[6] or "{}")} for r in rows]

    def delete_world(self, world_id: str) -> bool:
        with self._lock, self._db:
            n = self._db.execute("DELETE FROM worlds WHERE id=?", (world_id,)).rowcount
            for table in ("world_stages", "overrides", "lore"):
                self._db.execute(f"DELETE FROM {table} WHERE world_id=?", (world_id,))
            self._cache.pop(world_id, None)
        return n > 0

    # ------------------------------------------------------------ overrides
    def overrides(self, world_id: str) -> dict:
        with self._lock:
            rows = self._db.execute("SELECT entity, data FROM overrides WHERE world_id=?", (world_id,)).fetchall()
        return {r[0]: json.loads(r[1]) for r in rows}

    def set_override(self, world_id: str, entity: str, data: dict) -> dict:
        with self._lock, self._db:
            current = self.overrides(world_id).get(entity, {})
            current.update({k: v for k, v in data.items() if v is not None})
            for k in [k for k, v in data.items() if v == ""]:
                current.pop(k, None)
            if current:
                self._db.execute("INSERT OR REPLACE INTO overrides VALUES (?,?,?)", (world_id, entity, json.dumps(current)))
            else:
                self._db.execute("DELETE FROM overrides WHERE world_id=? AND entity=?", (world_id, entity))
            self._db.execute("UPDATE worlds SET updated=? WHERE id=?", (time.time(), world_id))
        return current

    # ----------------------------------------------------------------- lore
    def get_lore(self, world_id: str, entity: str) -> dict | None:
        with self._lock:
            r = self._db.execute("SELECT text, report, model, created FROM lore WHERE world_id=? AND entity=?",
                                 (world_id, entity)).fetchone()
        if not r:
            return None
        return {"text": r[0], "report": json.loads(r[1]), "model": r[2], "created": r[3]}

    def set_lore(self, world_id: str, entity: str, text: str, report: dict, model: str) -> None:
        with self._lock, self._db:
            self._db.execute("INSERT OR REPLACE INTO lore VALUES (?,?,?,?,?,?)",
                             (world_id, entity, text, json.dumps(report), model, time.time()))

    def clear_lore(self, world_id: str) -> None:
        with self._lock, self._db:
            self._db.execute("DELETE FROM lore WHERE world_id=?", (world_id,))
