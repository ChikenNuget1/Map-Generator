# Procedural Worldbuilding Engine — Architecture & Design

This document is the design analysis written before implementation. It covers the
requirements analysis, the architecture, the data model, the generation pipeline,
the technical risks and the phased roadmap. Implementation status, deliberate
approximations and gaps are tracked in [STATUS.md](STATUS.md).

Where the implementation refined the design: territory catchments during history use
an incremental cost-distance Voronoi (fast, unweighted), and the present-day borders
use a separate population-weighted catchment; the historical map in the UI reuses
present-day catchments with each settlement's owner at the chosen year.

---

## 1. Requirements analysis

The product is a **world-building tool**, not a game and not a story generator. The
central requirement is *causal coherence*: the present state of the world must be
explainable by its geography and its past.

That rules out the obvious shortcut, which is to generate each layer (map, countries,
cities, lore) independently and glue them together with text. Instead:

| Requirement | Design consequence |
|---|---|
| "Every entity has a reason for existing" | Settlements store the *site factors* that made the site attractive (harbour, confluence, ford, ore, fertile floodplain…). Countries store their origin (emergence, secession, union, colonial). |
| "History influences the present" | History is **generated forwards** and the present is its *output*. Borders, claims, rivalries, landmarks and populations are consequences of recorded events, not inventions that are later explained. |
| "Geography influences everything" | Every civilisation system reads geography: site scoring, movement cost, territory catchments, resources, economy, culture traits, religion, naming. |
| "Wars are structured, not paragraphs" | Events are records with participants (entity refs + roles), location, causes (event refs), consequences (typed effects) and sub-events. Text is rendered from those records. |
| "Ordinary places exist" | Most settlements get only a founding record and an ownership history. Only notable things become events. Successions are mostly not events. |
| "LLMs only where they add value" | Everything is generated procedurally. The LLM is an optional prose layer, fed a fact sheet, and its output is checked against the facts. |
| "Reproducible, persistent, partially regenerable" | Each stage has its own derived seed. Stages form a DAG; regenerating a stage re-runs it and everything downstream. Worlds persist as stage documents in SQLite. |

### What "not a simulation" means here

The brief explicitly excludes *continuous* simulation. The engine does run a coarse,
**one-shot historical process at generation time** (yearly ticks over the world's
recorded history). It is not a running simulation the user plays or watches; it is
the method used to derive a snapshot that has a real past. Once a world is
generated, it is static data. The snapshot also contains an *implied future*:
unresolved claims, ongoing wars, ageing rulers without heirs, unrest in recently
conquered provinces. These are derived facts, not scripted hooks.

---

## 2. Architecture

```
┌──────────────────────── frontend (React + TypeScript, Vite) ────────────────────────┐
│ WorldCreator ── Atlas ─┬─ MapView (Canvas 2D renderer, layers, pan/zoom, picking)   │
│                        ├─ Profiles (country, settlement, event, figure, culture…)    │
│                        └─ Timeline (events, historical border scrubber)             │
└──────────────────────────────────────┬──────────────────────────────────────────────┘
                                       │ JSON over HTTP (/api)
┌──────────────────────────── backend (Python, FastAPI) ──────────────────────────────┐
│ app/      HTTP API · SQLite storage · optional LLM provider + fact checker          │
│ worldgen/ pure generation library, no web dependencies                              │
│   geography/  mesh · terrain · climate · hydrology · biomes · features              │
│   resources   deposits · fertility · settlement sites                               │
│   culture/    inspirations · cultures · folk religions · languages · naming         │
│   history/    historical process: settlements, polities, rulers, wars, events…      │
│   present/    territory · population · economy · military · relations · roads/trade │
│   narrative   templated descriptions from structured data                           │
│   pipeline    stage DAG, seeds, regeneration                                        │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Key decisions

* **Python generation core, separate from the web layer.** `worldgen` is a plain
  library: it can be tested, scripted and reused without FastAPI. numpy/scipy give
  fast mesh and field operations.
* **Voronoi cell mesh, not a raster.** Each cell is a node in a graph. Rivers,
  borders, catchments, road pathfinding and adjacency are all graph operations, and
  a few thousand polygons are cheap to render and to send to the browser.
* **Territory is derived from settlement control.** Every settlement owns a
  catchment of cells (a cost-distance Voronoi over terrain). A country's territory is
  the union of the catchments of the settlements it controls. History only needs to
  track *who controls which settlement*, and borders follow natural barriers
  (ridges, rivers, straits) automatically. Wars transfer settlements, so border
  changes always have a recorded cause.
* **Text never stores names.** Generated text uses entity tokens such as
  `[[country:3]]` or `[[settlement:12|adj]]`. The frontend resolves them to current
  names and makes them clickable. Renaming an entity (by the user or by regenerating
  names) never invalidates any text.
* **Names are a late, separate stage.** History creates entities with *name specs*
  (concepts such as "white + river + fort" and the culture that names it). The
  naming stage turns specs into words using each culture's generated language. This
  gives etymologies for free and lets "new names" re-roll every name without
  touching structure.
* **Document storage in SQLite.** A world is generated and read as a whole, so each
  stage's output is stored as a compressed JSON document (`world_stages` table) and
  user edits as an overlay (`world_overrides`). A normalised relational schema would
  add ORM code without benefiting the prototype; the stage documents map cleanly to
  tables later if cross-world querying is needed.
* **Canvas 2D map renderer, no mapping library.** Mapping libraries assume
  geographic coordinates and tiles. The world is a fictional plane; a small custom
  renderer with batched `Path2D` fills is simpler and fast enough for ~15k cells.
* **Setting profiles as data.** High fantasy, modern, sci-fi etc. are entries in a
  registry that parameterise eras, governments, resources, event weights, landmark
  types, population scales and vocabulary. Adding a setting means adding a profile,
  not branching code.

---

## 3. Data model

All entities are plain dataclasses that serialise to JSON. Entities refer to each
other by integer id within a world. The `kind` + `id` pair is the universal reference
(`EntityRef`), used by events, relations and text tokens.

### Geography (stage `geography`)

| Entity | Key fields |
|---|---|
| `Mesh` | points, vertices, cell polygons, neighbours, edges (cellA, cellB, v1, v2), cell area |
| Cell fields (arrays) | elevation (m), water (land/ocean/lake), temperature (°C), precipitation (mm), biome, river flux, downstream cell, continent id |
| `Feature` | kind (continent, mountain range, river, lake, sea), cells, stats (length, area, peak), parent (tributary of), name spec |

### Resources (stage `resources`)

| Entity | Key fields |
|---|---|
| Cell resources | sparse map cell → resource ids; fertility per cell |
| `Site` | candidate settlement cell, score, factors (harbour, river mouth, confluence, ford, fertile, ore, defensible hill, oasis…) |

### Civilisation (stages `cultures`, `history`, `present`)

| Entity | Key fields | Relationships |
|---|---|---|
| `Culture` | inspirations (weighted), hearth cell, traits, architecture, traditions, staple foods | → folk `Religion`, → language |
| `Religion` | kind (folk/organised), deity structure, deities, sacred features, founder, holy city, parent (schism) | → `Figure`, → `Settlement`, → `Feature` |
| `Settlement` | cell, founded year, founder (culture/polity/figure), site factors, population history, owner history, culture, religion, ruined year, landmarks | → `Country` (owners over time), → `Event`s |
| `Country` (polity) | culture, government history, capital history, founded/ended, origin (+ parent polity), rulers (reigns), dynasties, claims, flag spec, colour | → `Settlement`s, `Figure`s, `Event`s |
| `Figure` | born/died, roles (ruler, general, prophet, founder, reformer, rebel), polity, dynasty, deeds | → `Event`s |
| `Dynasty` | founder, polity, origin event, name pool | → `Figure`s |
| `Event` | type, year (+ end year), participants (ref + role), location, causes (event ids), consequences (typed effects), parent event, importance, data | → any entity |
| `Landmark` | type, settlement, built year, builder, architect, cause event, status (standing/ruined) | → `Settlement`, `Event`, `Figure` |

Phase 2 additions: `Culture` gains `parent`, `founded` and `origin_event` (daughter
cultures are created during history, so the history stage owns the final culture list);
`Figure` roles include scholar, artist, merchant, philosopher, mystic, physician, inventor,
engineer, architect and explorer; new event types `culture_emerged`, `work`,
`economic_crisis`, `discovery` and `golden_age`; the history result carries a world
`price_history` (indices per good plus the shocks that moved them).

Present-day derived entities (stage `present`):

| Entity | Key fields |
|---|---|
| Country stats | territory cells, area, urban/rural population, economy (GDP, industries, exports, imports, partners), military, stability |
| `Relation` | country pair, score, stance, reasons (factor, weight, refs) |
| `Dispute` | claimant, holder, settlement, origin event, since |
| `Tension` | derived "implied future" hooks (ageing heirless ruler, separatism, active war, regency…) |
| `Road`, `SeaLane`, `TradeRoute` | cell paths, class, endpoints, goods, countries; roads add built year, builder and a track → road → rail history |
| `Province` | country, seat, settlements, cells, area, population, cultures, religions, frontier, former state (if it was once another country's heartland), annexing event, term (duchy, march, region…) |
| `Faction` | country, kind (royalists, separatists, merchants, labour…), agenda (structured goals with refs), influence share, founding event, leader, base of support |
| Species (stage `wildlife`) | kingdom, class, family group, role, kind (wild, magic, alien, domestic, cultivated, introduced, feral), habitats, landmass, range and today's range (run-length cell lists), status and trend, abundance through history, extinction (year, cause, town, country), size or height, lifespan, behaviour, uses, trade good, domestication (people, year, wild ancestor), sacred to, national symbol of, places named after it, first description, incursions, famines, plagues, introductions |
| Person (stage `society`) | figure (if historical), family, sex, born, died and cause, father, mother, spouses (with year and the alliance it sealed), class, occupation, home and birthplace, culture, religion, country, moves (migrations), ties (mentor, student, rival, friend, patron), life events (fought, survived, witnessed, descended from), title, notable trade, faction |
| Family | kind, dynasty, culture, seat, founded, founder, origin (event, figure, firm), members, head, status, chronicle (structured entries with event refs), rivals, marriages, claims, holdings, firm, faction |
| Tradition (stage `heritage`) | category, kind, origin people, year, status (living, faded, revived), category-specific facts (ingredients, method, garment and material, instrument family, the work and its author, the event it commemorates, the species of a legend or motif…), parent traditions of a blend, adoptions [people, year, contact, from, event]; per people: traditions held with how they were acquired, influences received and given; contacts; rivalries |
| Force (stage `military`) | country, kind, group (service, agency, order, company), service, parent, founded and founding (reason, event), headquarters, authority, leader (person) and title, personnel, structure, recruitment, reputation, politics and estimates of rivals (agencies), history |
| Installation | kind, country, cell, nearest town, built, builder, cause event, original and current purpose, status, capacity, units, landmark or family seat, facing neighbour, commandant, graduates, history [year, kind, event, country] |
| Equipment design | key, category, domain, country, maker (firm or arsenal), line start, current model, users [country, quantity, serviceable share, since, source, reserve], exports, produced, status, replaced by, wars |
| Military record | per country: model, doctrine (primary, secondary, scored reasons, history), personnel, finance, culture, assessment, notables, timeline; programmes; chronicle entries; war records; careers |
| City (stage `cities`) | type, layout, traits, size, trend, peak; walls (built, breached, demolished, gates); districts (kind, founded, cause with event, status, decline and revival, wealth, population, classes, housing, culture, residents, calamities); places (category, kind, district, founded, closed or converted, landmark, event, cause, person, family, firm, plan position); streets (namesake); local history; plan (district polygons, land, sea, river, roads, walls, scale) |
| Migration, community | kind (settlers, refugees, exiles, famine, faith, persecution, to the cities, economic, war refugees), from/to settlement and country, culture, religion, people, years, cause event, status; communities: town, culture, share, since |
| Economy | goods with world prices; per country: sectors (workers, value added), goods (supply, demand, exports, imports, local price), trade, budget (revenue, spending, debt, interest, rating, defaults), currency (regime, rate, debasements), living standards, issues; trade flows; markets; firms (trading houses, guilds, companies, mints/treasuries/central banks) |

### Consequence types (structured event effects)

`settlement_founded`, `settlement_transfer`, `settlement_destroyed`, `population_change`,
`polity_created`, `polity_dissolved`, `ruler_changed`, `dynasty_changed`,
`government_changed`, `capital_changed`, `claim_created`, `claim_dropped`,
`alliance_formed`, `alliance_broken`, `religion_adopted`, `landmark_built`,
`landmark_destroyed`, `opinion_change`. Border treaties (`border_settlement` events) record their
transfers as `settlement_transfer` consequences like any other cession.

---

## 4. Generation pipeline

Stages form a DAG. Each stage has its own seed derived from the world seed and the
stage name (or an explicit override after regeneration), so re-rolling one stage
does not disturb the random streams of the others.

```
geography ──► resources ──► cultures ──► history ──► present ──► wildlife ──► society ──► heritage ──► cities ──► military ──► naming ──► narrative ──► news
```

| Stage | Reads | Produces |
|---|---|---|
| **geography** | config | Voronoi mesh → continents grown from seeds (count is a user parameter) → elevation (coast distance, noise, explicit mountain ranges) → climate (latitude temperature with lapse rate, wind-driven moisture transport with rain shadows, Hadley-cell banding) → hydrology (priority-flood drainage, lakes, flow accumulation, rivers) → biomes (Whittaker) → named features |
| **resources** | geography | Fertility, mineral deposits clustered by geology, biological resources by biome, coastal fisheries; settlement *sites* scored by water, fertility, harbour, confluence, defensibility, resources |
| **cultures** | geography, resources | Culture hearths (per continent, on good sites), inspirations assigned per continent with optional blending, traits from hearth environment, architecture, traditions, staples, folk religions with deities drawn from local geography |
| **history** | all above | Yearly process over the world's history: settlement foundings (expansion from hearths over cost-distance), polity formation, growth, rulers and successions, dynasties, wars (casus belli, alliances, battles, treaties, annexation), claims, rebellions and independence, unions, reforms and revolutions, plagues and famines, organised religions and their spread, landmarks, setting-specific events (Collapse, Landfall, industrialisation) |
| **present** | history | Final territories (weighted catchments), populations, economy, military, relations with reasons, disputes, tensions, roads (every country's towns joined by its own roads, its islands by sea lanes), sea lanes, trade routes |
| **wildlife** | geography, resources, cultures, history, present | Species per landmass from habitat archetypes (mythic, alien or mutated by setting), ranges, fortunes through history (land use from settlement growth, hunting priced by the economy, persecution), extinctions, domestic animals and crops from staples, lore links (sacred, national, place names, scholars, incursions, famines, plagues) |
| **society** | geography, cultures, history, present | Every figure as a person with parents, spouses and children; families (royal dynasties, noble, political, merchant, industrial, kin of the famous, townsfolk) with lines traced to the present, chronicles tied to history (ennoblement, civil wars, conquests and flight, calamities, marriages that sealed alliances), rivalries and claims; living notable citizens with hooks into their towns' past; mentors, rivals, friends and patrons; migrations and the communities they leave; demographics per nation and town (classes, occupations, age pyramid shaped by wars, famines and plagues, ethnic make-up, literacy) |
| **heritage** | geography, resources, cultures, history, present, wildlife, society | Each people's cuisine, clothing, music, literature, sports, festivals, customs, architecture, folklore and arts, from their land, climate, herds and crops, wildlife, faith, traits and history; contacts between peoples read from history (rule, trade, migration, faith, royal marriage, borders, colonies, war); diffusion of traditions along those contacts in time order; blended traditions where peoples meet; rivalries; influence summaries. Served per people by `GET /api/worlds/{id}/cultures/{cid}/heritage` |
| **cities** | geography, cultures, history, present, society | Each town's type and layout; districts that owe their existence to its history (founding core, palace quarter, mines, industry, station, newcomers' quarters, new towns, suburbs) and decline (worked-out mines, closed works, a departed court, plague, sack) or renewal; landmarks, memorials, era-appropriate facilities (several founded in answer to disasters), businesses run by notables and families, great houses; streets; local history; a plan oriented to the real coast, river and roads. Served per town by `GET /api/worlds/{id}/cities/{sid}` |
| **military** | geography, resources, cultures, history, present, wildlife, society | Armed forces as institutions: services, orders, mercenary companies and agencies with foundings tied to history, leaders drawn from society, structure and recruitment; personnel consistent with the present strength and the economy's armed-forces spending; doctrine scored from geography, wars, colonies, wealth and industry and evolving through reforms; installations on real cells (fortress landmarks, passes and borders facing hostile neighbours, real ports, arms towns) with histories of sieges and captures; equipment designed only where the economy makes the goods and no earlier than the age allows, sold along friendly ties, with procurement programmes; budgets, arms trade and embargoes; intelligence with deliberately uncertain estimates; a record for every war; military culture; capability indicators; a military chronicle citing history events. `military_check.validate_military` separates hard contradictions from plausibility notes |
| **naming** | all above | Per-culture languages (phonology from inspiration profiles, related languages derived from shared proto-languages, lexicon of concepts) and names for every entity from its name spec |
| **narrative** | all above | Templated descriptions and event summaries using entity tokens |
| **news** | all above | Current affairs per nation (official, local, international, economic, cultural, rumours, unverified) drawn from the snapshot and recent history, with era-appropriate sources named in local languages and the truth behind every rumour |

### Consistency mechanisms

* Sites are scored from geography, and settlement founding order follows site
  quality and reachability, so cities sit at harbours, confluences and fertile land.
* Culture traits come from the hearth's environment and modify behaviour
  (seafaring cultures colonise across water, martial ones go to war more often).
* War targets are chosen by casus belli (claims, resources, succession, religion).
  Treaties transfer specific frontier settlements and create claims, which later
  cause reconquest wars, and which surface in the present as disputes and bad
  relations.
* Country count is steered by modulating fragmentation and consolidation rates in
  the last third of history, not by deleting or inventing countries afterwards.
* Present-day relations are computed from a ledger of historical interactions with
  time decay plus structural factors (shared faith, claims, trade dependence), and
  every component is kept as a reason with references.

---

## 5. AI integration

* `app/llm.py` defines a minimal provider interface with an Anthropic implementation
  (enabled by `ANTHROPIC_API_KEY`) and a null provider.
* For an entity, the backend builds a **fact sheet** from structured data (names,
  numbers, dates, relations, events), asks the model for prose that uses only those
  facts, then **validates** the result: years and numbers must appear in the fact
  sheet, capitalised proper nouns must be known names or ordinary words. The
  validation report is returned with the text and cached.
* No world feature depends on the LLM. Templated descriptions are always available.

---

## 6. Technical risks

| Risk | Mitigation |
|---|---|
| History generation becomes incoherent or degenerate (one empire swallows everything, or endless fragmentation) | Steering toward the target country count, truces, alliances, overextension penalties, tests on invariants |
| Generation time in Python | Vectorised numpy for fields, incremental Dijkstra for catchments, A* with heuristics for roads, era-based rather than per-cell history |
| Determinism (set iteration, float drift, library versions) | All randomness via seeded generators per stage; no iteration over unordered string sets; determinism test compares world hashes |
| Payload size for the browser | Shared vertex array, compact arrays, gzip; ~1–3 MB for a medium world |
| Names that read as caricatures or real places | Phonology profiles *inspired by* sound patterns, concept-based compounding, no real-world name lists |
| LLM contradicting the data | Fact-sheet prompting + automatic validation + always-available templated fallback |
| Regeneration invalidating user edits | User edits stored as an overlay keyed by entity ref; structure-preserving stages (names) keep ids stable |

---

## 7. Roadmap

**Phase 1 — vertical slice (this prototype)**
World creation form, seeded geography, cultures, history, present state, naming,
narrative, atlas with layers, profiles, timeline, historical border scrubber,
persistence, partial regeneration, optional LLM lore with validation, tests.

**Phase 2 — depth (implemented)**
Provinces and administrative divisions, noisy coastlines/borders, road history (roads
built during history), cultural drift into daughter cultures, language families with
sound changes, notable non-ruler figures (scholars, artists), guilds/factions/political
parties, economic history (prices, crises). See [STATUS.md](STATUS.md#phase-2--depth)
for what each piece does and how it is derived.

**Phase 3 — customisation**
Editing tools (move a border, found a city, change a government) with downstream
consistency checks, locking entities across regeneration, user-authored events,
export (PDF atlas, JSON, Markdown wiki).

**Phase 4 — scale & polish**
Larger worlds with level-of-detail rendering, WebGL renderer, background generation
jobs, multiple worlds compare view.
