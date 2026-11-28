# Implementation status

Phase 1 (the vertical slice described in [ARCHITECTURE.md](ARCHITECTURE.md)) and Phase 2 (depth) are implemented.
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
| Tests | 40 tests over geography, history, present state, pipeline, API, the fact checker and phase 2 depth (province partition, road chronology, culture descent, works, factions, economic history, unique names, inventions happening once) |

## Phase 2 — depth

| Area | What exists | How it is derived |
|---|---|---|
| Provinces | 1–14 provinces per country with a seat, settlements, area, population, cultures and faiths; names such as "Duchy of …", "… March", "… Region" depending on government | Seats are the capital plus well-spaced large towns; cells join the nearest seat by travel cost within the country. A province is named after a vanished state when that state's heartland was conquered into it, otherwise after a river or its seat. Frontier provinces of monarchies are marches. Names are unique across the world |
| Noisy coastlines and borders | Jagged, natural cell outlines shared by fills, coasts, lake shores, country and province borders | Each mesh edge is subdivided inside the quadrilateral formed by its two vertices and the two cell centres, so neighbouring lines never cross and both cells share the same line (frontend `map/noisy.ts`) |
| Road history | Roads have a built year, a builder state and a track → paved road → railway history; the map draws the network as it stood in the chosen year | A road is built 5–40 years after the younger of its two towns is founded, by the state holding the larger one; major roads are paved once both towns reach town size and become railways after the states at both ends industrialise. The four busiest major roads are named |
| Daughter cultures | Overseas or long-separated groups become new peoples with their own name, language and partly inherited traditions (`culture_emerged` events) | Checked every 25 years: an overseas group of ≥3 settlements settled ≥180 years, or a polity ≥300 years old far from its people's hearth. Settlements, the polity and its religion adopt the new culture |
| Language families | Daughter languages descend from their parent with recorded sound changes (e.g. "t became d between vowels"); the world overview shows the family tree | Daughters inherit 90–95 % of roots and morphemes, then apply 1–2 context-sensitive regex sound changes |
| Notable people | Scholars, artists, merchants, philosophers, mystics, physicians and inventors with works (`work` events), plus architects of landmarks, explorers of overseas foundings and the inventor or engineer behind each industrialisation | Rates scale with detail; roles are weighted by culture traits, learning institutions, harbours, plagues and era. Each invention is invented once; later states import it through an engineer |
| Factions | Royalists, ruling parties, separatists, revanchists, religious minorities, clergy, merchants, war/peace parties, monarchists, reformers, labour movements and guilds, each with a structured agenda and an influence share | Built from the present: minority cultures in provinces → separatists; lost settlements → revanchists; minority faiths → fellowships; trade pacts → merchant leagues; industry → labour; a deposed dynasty → monarchists. Names are unique within each country |
| Economic history | Crises (debasement, bankruptcy, labour shortage, banking or trade collapse), resource discoveries that make towns boom, golden ages, a world price index for grain, iron, luxuries, precious metals and overall prices, and output history per country | Crises follow war load, plagues, famines and broken pacts; discoveries raise carrying capacity; price shocks come from those events and decay over time |
| Atlas UI | Provinces layer (borders, labels, click to open), railway and track symbols, province and faction pages, factions and provinces on the country Government tab, output chart and economic history on Economy, culture lineage and sound changes, world family tree, price chart with hover readout and table view, thinkers and makers | Old saved worlds have no phase 2 data; "Regenerate → Replay history" adds it |

## Map rendering performance

The map is drawn from a pre-coloured terrain image rather than thousands of cell polygons:
each pixel is assigned its cell once (edge-bucket scanline fill of the noisy cell outlines), and the
image is recoloured in a single pass when the map type or year changes. Four resolutions
(2560/1800/1280/900 px) exist so the smallest sharp one is used for the current zoom; they
are prepared in idle time. Past the largest image the renderer switches back to vector
cells. While panning, zooming or flying, the last frame is moved and scaled instead of
redrawn, with a sharp redraw ~150 ms after movement stops; hover effects are an overlay on
that cached frame. Measured in the development browser (1440×900, software rendering):
a full redraw went from ~51 ms to ~17–24 ms, a hover or drag frame reuses the cached image,
and a timeline playback step costs ~12–33 ms. With noisy outlines (~39 points per cell instead of ~6)
a raster level takes 60–150 ms to prepare, once, mostly in idle time.

## Approximations (deliberate, documented)

* **Historical maps** use present-day settlement catchments with each settlement's owner at the chosen
  year. Borders of the distant past are therefore approximate; settlements not yet founded leave gaps.
* **Road history** replays the present-day network: roads appear, are paved and become railways over
  time, but routes that were abandoned before the present are not recorded. Sea lanes are present-day only.
* **Provinces and factions** describe the present; past provinces are not reconstructed.
* **Population figures** come from a logistic model per settlement plus fertility-based rural density;
  they are plausible in scale, not demographically modelled.
* **The historical process** is coarse and probabilistic. It is run once to produce the snapshot; it is
  not a simulation the user can step through.
* **Names** come from generated phonologies. Blended inspirations occasionally produce awkward clusters.
* **Ordinary successions** are recorded in rulers' lists but are not events, by design: only crises,
  usurpations and dynastic changes become events.

## Not yet built (roadmap)

* Editing tools with consistency checks (move a border, found a city, change a government), entity
  locking across regeneration, user-authored events.
* Export (PDF atlas, Markdown wiki, JSON), background generation jobs, WebGL renderer.

## Known gaps in verification

* The LLM path is covered by unit tests of the fact sheet and validator, but no request against the
  live Anthropic API was made during development (no key was configured).
