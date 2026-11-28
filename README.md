# Procedural Worldbuilding Engine

A prototype that generates **coherent fictional worlds** — geography, peoples, states, cities,
religions, economies and a recorded past — and presents them as an interactive atlas.

The guiding idea: *the world existed before the snapshot.* History is generated forwards and the
present is its output, so borders come from treaties, claims from lost wars, cities from their sites,
rivalries from conflicts that actually happened, and every description is rendered from structured
data rather than invented as free text.

![pipeline](docs/pipeline.svg)

## Quick start

Requirements: Python 3.11+ and Node 18+.

```bash
# backend
cd backend
python -m venv .venv
.venv/Scripts/activate          # Windows; use `source .venv/bin/activate` on macOS/Linux
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

```bash
# frontend (second terminal)
cd frontend
npm install
npm run dev                      # http://localhost:5173 (proxies /api to :8000)
```

Single-process mode: run `npm run build` in `frontend/` once; the backend then serves the built UI at
http://localhost:8000.

### Optional: AI-written prose

Every description works without an LLM. To enable the optional "encyclopedia entry" button, set an
Anthropic API key before starting the backend:

| Variable | Meaning |
|---|---|
| `ANTHROPIC_API_KEY` | Enables the Anthropic provider (`WORLDGEN_LLM=auto`, the default) |
| `WORLDGEN_LLM` | `auto` (default), `anthropic` (force on, e.g. with `ant auth login`), or `off` |
| `WORLDGEN_LLM_MODEL` | Model id, default `claude-opus-5-5` |
| `WORLDGEN_DB` | SQLite path, default `backend/data/worlds.sqlite3` |

The model receives a fact sheet built from the world data and must cite entities with the same
`[[kind:id]]` tokens the app uses. Its output is checked automatically — unknown entities, numbers
not in the facts, and unrecognised proper nouns are flagged in the UI. Server-side refusal
fallbacks are enabled on the request (`fallbacks: "default"`).

### Tests

```bash
cd backend
.venv/Scripts/python -m pytest -q
```

The suite checks reproducibility, partial regeneration, physical plausibility (drainage, climate,
biomes), causality of events, consistency of ownership with treaties, present-day statistics, trade
and road validity, narrative token integrity, the API lifecycle and the LLM fact checker.

## Using the atlas

* **Create** a world: setting, cultural inspirations (combine several), size, continents, ocean
  coverage, climate band, target country count, settlement count, historical depth, political and
  economic complexity, level of detail. The seed makes every world reproducible.
* **Map modes**: political, physical (hillshaded biomes), cultures, religions, elevation, temperature,
  rainfall. **Layers**: borders, rivers, roads, sea lanes, trade routes, settlements, ruins, resources,
  labels, and relation tinting for the selected country.
* **Click** a country, settlement, sea, lake or landmass to open its profile; every name in every text
  is a link. **Search** finds places, people, faiths and named events.
* **Timeline**: events in four lanes (conflict, politics, culture & economy, calamity). Drag the year
  slider to see the map as it was — borders are reconstructed from who held each settlement.
* **Customise**: rename any entity and attach notes (stored as an overlay that survives regeneration).
  **Regenerate** a single stage: new names only, replay history on the same land, re-roll cultures,
  re-roll resources, or new geography.

## Project layout

```
backend/
  worldgen/            generation library (no web dependencies)
    geography/         mesh, terrain, climate, hydrology, biomes, named features
    culture/           inspiration profiles, cultures & folk religions, procedural languages
    history/           the historical process (settlements, polities, wars, rulers, faiths…)
    resources.py       fertility, deposits, settlement sites and their reasons
    present.py         territories, populations, economy, military, relations, roads, trade
    naming.py          names and etymologies for every entity
    narrative.py       templated descriptions with entity tokens
    pipeline.py        stage DAG, per-stage seeds, regeneration
    payload.py         merged document for the client
  app/                 FastAPI app, SQLite storage, optional LLM layer + fact checker
  tests/
frontend/src/
  map/                 Canvas renderer and interactive map
  components/          atlas shell, creator, timeline, profiles
docs/
  ARCHITECTURE.md      requirements analysis, architecture, data model, pipeline, risks, roadmap
  STATUS.md            what is implemented, approximated or not yet built
```
