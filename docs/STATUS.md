# Implementation status

Phase 1 (the vertical slice described in [ARCHITECTURE.md](ARCHITECTURE.md)) is implemented.
Nothing in the generated worlds is mock data: every value comes from the generation pipeline.
This page lists what exists, what is approximated, and what is not built yet.

## Implemented

| Area | What exists |
|---|---|
| Configuration | 8 setting profiles (high/low fantasy, medieval, historical, steampunk, modern, sci-fi, post-apocalyptic), 16 cultural inspirations with blending, size, continents, ocean, climate band, countries, settlements, historical depth, political/economic complexity, population concentration, detail, seed |
| Geography | Jittered-hex Voronoi mesh; continents grown from seeds (count honoured); islands; explicit mountain ranges; latitude temperature with lapse rate; wind-driven moisture transport with rain shadows; priority-flood drainage; lakes and salt flats; rivers with tributaries; 16 biomes; named continents, islands, ranges, rivers, lakes, seas, oceans, gulfs |
| Resources | Fertility; ~35 resource types placed by geology/biome and filtered by setting; settlement sites scored with recorded reasons (harbour, confluence, river mouth, oasis, defensible hill, deposits…) |
| Cultures | Hearths per landmass; traits from the hearth environment; architecture, materials, staples, traditions (with native festival names); folk religions with deities drawn from local geography; related cultures share a proto-language |
| History | Yearly process: foundings and colonisation, polity formation and integration, population growth with era carrying capacities, rulers, dynasties with regnal names, heirs and succession crises, civil wars, secessions, revolts, unions and federations, wars with casus belli, alliances, battles, sieges, treaties, annexations and claims, reforms/revolutions/coups, capital moves, plagues, famines, earthquakes, floods, fires, organised religions with spread and schisms, landmarks (and their ruin and rebuilding), industrialisation diffusion, Landfall (sci-fi), the Collapse (post-apocalyptic), steering toward the target country count |
| Present | Weighted catchment territories, urban + rural population, biome composition, neighbours, economy (production, industries, exports/imports, partners, output), military (personnel, strength, navy, fortifications, war record), stability, relations with reasons, disputes, tensions ("implied future"), roads (MST + extra links, A* with road reuse), sea lanes, trade routes over the road/sea network, settlement roles and industries |
| Naming | Per-culture languages with sound changes, concept compounds with etymologies, unique settlement names, country names/formal names/endonyms/currencies, dynasties, figures with regnal numbers and deed-based epithets, religions and deities, named wars, battles, sieges, treaties, plagues, landmarks |
| Narrative | Templated overview/geography/economy/military/history text for countries; why/origin/development for settlements; summaries for every event type; culture, religion, figure, feature, tension and relation text — all with entity tokens |
| Persistence | SQLite stage documents, user overlay (renames, notes), lore cache; partial regeneration of geography, resources, cultures, history, names |
| AI | Optional Anthropic provider, fact sheets, automatic validation report; app fully usable without it |
| Atlas UI | Canvas map with 7 modes and 9 layers, pan/zoom/fly-to, hover tooltips, click picking, search, profiles for every entity kind, world overview, timeline with historical border scrubber, rename/notes, regeneration menu, flags rendered from structured specs |
| Tests | 32 tests over geography, history, present state, pipeline, API and the fact checker |

## Approximations (deliberate, documented)

* **Historical maps** use present-day settlement catchments with each settlement's owner at the chosen
  year. Borders of the distant past are therefore approximate; settlements not yet founded leave gaps.
* **Roads and sea lanes** are generated for the present only; there is no road history yet.
* **Population figures** come from a logistic model per settlement plus fertility-based rural density;
  they are plausible in scale, not demographically modelled.
* **The historical process** is coarse and probabilistic. It is run once to produce the snapshot; it is
  not a simulation the user can step through.
* **Names** come from generated phonologies. Blended inspirations occasionally produce awkward clusters.
* **Ordinary successions** are recorded in rulers' lists but are not events, by design: only crises,
  usurpations and dynastic changes become events.

## Not yet built (roadmap)

* Provinces / administrative divisions and their capitals.
* Noisy coastlines and borders (polygons are visible at high zoom).
* Cultural drift into daughter cultures; language families with deeper sound change.
* Non-ruler notable figures (scholars, artists, merchants), factions and political parties.
* Economic history (prices, crises, guilds) beyond trade pacts and industrialisation.
* Editing tools with consistency checks (move a border, found a city, change a government), entity
  locking across regeneration, user-authored events.
* Export (PDF atlas, Markdown wiki, JSON), background generation jobs, WebGL renderer.

## Known gaps in verification

* The LLM path is covered by unit tests of the fact sheet and validator, but no request against the
  live Anthropic API was made during development (no key was configured).
