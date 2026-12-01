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
| Interface design | Reads like a printed reference work rather than a dashboard (rules are set out at the top of `frontend/src/styles.css`): serif titles and sans text from one type scale; quiet sentence-case labels; flat surfaces with hairline rules, shadows only on things that float; key figures as a ruled table; one rust accent for the primary action, the current tab and selections; one link colour; icons only where there is no text; one data colour for single-series bars and the validated palette for categorical charts; one tab style for every set of sections | Same look in light and dark themes; the top bar folds into rows and the map keeps its room on a phone |
| Accessibility | Text meets WCAG AA in both themes; one focus ring everywhere; a skip link to the details panel; a page heading and labelled landmarks; tabs with arrow, Home and End keys; a real menu for Regenerate (arrow keys, Escape returns to its button); the help dialog keeps focus inside and returns it; the layers panel takes and returns focus; the details panel announces what it shows in one line instead of reading the whole page; seriousness of notes said in words, not colour alone; reduced motion respected | Checked with an automated sweep (named controls, labelled fields, unique ids, labelled tab lists) on every view |
| Tests | 156 tests over geography, history, present state, pipeline, API, the fact checker and phase 2 depth (province partition, road chronology, culture descent, works, factions, economic history, unique names, inventions happening once) and the economy (accounts that sum to output, world trade that balances, no trade across front lines, market-clearing prices, debts and defaults traced to history, firms rooted in the world) and borders (every pocket explained, interior wilderness claimed, border treaties recorded, neighbours coloured apart) and wildlife (ecosystems on every landmass, ranges within habitat, extinctions traced to existing towns, tame species following peoples, lore links, setting-specific casts, native naming) and news (every kind of story for every nation, well-formed links, truth for every rumour, stories that follow the world) and society (every figure a person, biologically possible family trees, reigning houses led by their monarchs, chronicles that are real history, living notables in every nation, migrations and communities that point at real places, demographics that add up, stable names for older worlds) and cities (a structure for every town, districts that follow history, places that belong, worked-out mines that left their mark, real local history, plans that face the real coast and roads, resolvable prose) and heritage (ten kinds of tradition for every people, traditions that fit land and history, diffusion only along real contacts, peoples born of contact keeping both parents' ways, stable names for older worlds) and the military (forces that match the present strength and the public accounts, forces fit for the age and setting, equipment no older than its age and made only where it can be made, installations on real ground, commanders alive and at home, careers inside lifetimes, war records that agree with the history, doctrines with reasons, uncertain intelligence, resolvable names and prose, integrity checks that catch planted mistakes, determinism, regeneration that leaves the rest alone, older worlds that gain a military without changing) |

## Phase 2 — depth

| Area | What exists | How it is derived |
|---|---|---|
| Provinces | 1–14 provinces per country with a seat, settlements, area, population, cultures and faiths; names such as "Duchy of …", "… March", "… Region" depending on government | Seats are the capital plus well-spaced large towns; cells join the nearest seat by travel cost within the country. A province is named after a vanished state when that state's heartland was conquered into it, otherwise after a river or its seat. Frontier provinces of monarchies are marches. Names are unique across the world |
| Noisy coastlines and borders | Jagged, natural cell outlines shared by fills, coasts, lake shores, country and province borders | Each mesh edge is subdivided inside the quadrilateral formed by its two vertices and the two cell centres, so neighbouring lines never cross and both cells share the same line (frontend `map/noisy.ts`) |
| National roads | Every country's towns on a landmass are joined by roads between its own towns, not only through a neighbour's; a cut-off part is linked to the nearest part of the network, keeping to the country's own land and crossing foreign land only where there is no other way (`backend/worldgen/road_links.py`). Parts of a country on other islands are reached by a sea lane, from the nearest shore when the island's towns lie inland | Worlds saved earlier gain the missing roads and lanes the first time they open; nothing that exists changes |
| Road history | Roads have a built year, a builder state and a track → paved road → railway history; the map draws the network as it stood in the chosen year | A road is built 5–40 years after the younger of its two towns is founded, by the state holding the larger one; major roads are paved once both towns reach town size and become railways after the states at both ends industrialise. The four busiest major roads are named |
| Daughter cultures | Overseas or long-separated groups become new peoples with their own name, language and partly inherited traditions (`culture_emerged` events) | Checked every 25 years: an overseas group of ≥3 settlements settled ≥180 years, or a polity ≥300 years old far from its people's hearth. Settlements, the polity and its religion adopt the new culture |
| Language families | Daughter languages descend from their parent with recorded sound changes (e.g. "t became d between vowels"); the world overview shows the family tree | Daughters inherit 90–95 % of roots and morphemes, then apply 1–2 context-sensitive regex sound changes |
| Notable people | Scholars, artists, merchants, philosophers, mystics, physicians and inventors with works (`work` events), plus architects of landmarks, explorers of overseas foundings and the inventor or engineer behind each industrialisation | Rates scale with detail; roles are weighted by culture traits, learning institutions, harbours, plagues and era. Each invention is invented once; later states import it through an engineer |
| Factions | Royalists, ruling parties, separatists, revanchists, religious minorities, clergy, merchants, war/peace parties, monarchists, reformers, labour movements and guilds, each with a structured agenda and an influence share | Built from the present: minority cultures in provinces → separatists; lost settlements → revanchists; minority faiths → fellowships; trade pacts → merchant leagues; industry → labour; a deposed dynasty → monarchists. Names are unique within each country |
| Economic history | Crises (debasement, bankruptcy, labour shortage, banking or trade collapse), resource discoveries that make towns boom, golden ages, a world price index for grain, iron, luxuries, precious metals and overall prices, and output history per country | Crises follow war load, plagues, famines and broken pacts; discoveries raise carrying capacity; price shocks come from those events and decay over time |
| Atlas UI | Provinces layer (borders, labels, click to open), railway and track symbols, province and faction pages, factions and provinces on the country Government tab, output chart and economic history on Economy, culture lineage and sound changes, world family tree, price chart with hover readout and table view, thinkers and makers | Old saved worlds have no phase 2 data; "Regenerate → Replay history" adds it |

## Military

A `military` stage (`backend/worldgen/military.py`, tables in `military_data.py`, names in `military_names.py` (vocabulary in `military_lexicon.py`), prose in
`military_text.py`, checks in `military_check.py`) gives every living state armed forces that grew out of its world. A
**Military** tab (key **M**) has Overview (balance of power on paper and ready to fight, doctrines, wars under way, arms
exporters, recent military history, integrity checks), Countries (a full military profile per state), Personnel, Equipment,
Infrastructure, Doctrine, Industry, Intelligence and Military history. Country pages show the armed forces in their Military
tab; war events show a **war record**; other events list their **military consequences**; people show their **military
career**; towns list their **military sites**. Forces, installations and designs open in the details panel, can be renamed
and annotated, and appear in search. The atlas has a **Military sites** layer (forts as squares, naval sites and air bases as
triangles, other bases as diamonds, shown only in the years they stood) and the timeline a **Military** lane.

| Part | What exists | Drawn from |
|---|---|---|
| Institutions | Feudal hosts, levies and noble retinues, standing armies, fleets, guards, knightly orders, free companies, battle-mages; armies, navies, air forces, airship corps, marines, special and strategic forces, reserves, gendarmeries, coast guards, private contractors; planetary defence forces, orbital fleets, drop marines, autonomous commands; militias, raiders, remnant armies, caravan guards; spymasters, inquisitions, foreign and military intelligence, internal security, secret police, border guards, military police | The era and setting, the form of government (centralised, feudal, federal or contracted), harbours, colonies, doctrine, wealth, witch hunts and holy wars |
| Foundings | With the state, in the reform that followed a lost war, after a revolution, coup or independence, as the country industrialised, in the reforms of a new age of war, from soldiers paid off after a war (free companies), after the state was caught unprepared (intelligence) | The history's wars, upheavals, industrialisation and eras |
| People | A leader for every service and agency, the academy's commandant, the supreme commander (head of state), reformers of the past, famous commanders (the history's generals), decorated veterans, academy graduates. Careers: graduation, wars served in, decorations, commands, appointment | Existing people first (officers and lords of the great families); society adds career officers only where a state has too few |
| Personnel | Active (the present strength, which the economy already pays for), reserve, professionals, conscripts, levies and militia, officers, yearly intake, veterans of the wars in living memory, service obligation, recruiting problems | Population, recruitment model, wars |
| Doctrine | Territorial defence, expeditionary, naval supremacy, mechanised, shock cavalry, siegecraft, attrition, professional, asymmetric, deterrence, contract warfare, armed neutrality; primary, secondary, reasons with the events behind them, practical consequences, weaknesses, and how it changed through reforms | Invasions and lost land (fading with time), hostile neighbours, foreign rule, mountains, colonies, coastline and harbours, islands, seafaring, industry, open plains, horses, fortresses, numbers, wealth, poverty, rough land, stronger enemies, uranium, long peace |
| Names | Each country forms its own naming habits: a style for its services (Army, Navy and Air Force; Ground, Naval and Air Forces; Land, Maritime and Air Defence Forces; People's, Revolutionary, Royal, Imperial, Holy or Federal forces), a way of naming its agencies (the Directorate of External Security, the Second Bureau of the General Staff), a word for its barracks (Barracks, Cantonment, Lines or a word of its own tongue), whether it numbers its sites (Air Base 117, Arms Plant No. 34), and an emblem from its own animals or traits (the Lynx Commandos). Some services are known abroad by their native names, with the official one kept. Sites are named after the commander who won a battle there, the monarch who built them, a famous general, the river, range, lake or sea beside them, the neighbour they face, or in the native tongue, and say why. No two services or sites in a world share a name, and native names are each country's own | Government, culture traits, wildlife, history's battles and rulers, geography |
| Installations | Fortresses (the history's fortress landmarks), pass and border forts facing hostile neighbours and disputed land, castles of the great houses, naval bases and dockyards, arsenals, academies, air bases and airship stations, training grounds, depots, coastal batteries, strategic sites, orbital commands, strongholds; each with a history of building, captures, sieges, ruin, modernisation and decommissioning, a capacity and the forces stationed there | Real cells next to real towns, ports, arms towns, borders and roads |
| Equipment | About ninety kinds from spears and war galleys to main battle tanks, carriers, airships, steam walkers, orbital cruisers, armed trucks, rune-forged blades and arcane bombards; war beasts trained from the world's own large animals. Designs have makers (firms or state arsenals), model lines, users with numbers and serviceable shares, exports, replacements, the wars they served in, and procurement programmes (licence production, delays from economic crises, embargoes from hostile suppliers) | The economy's output of arms, ships, machinery, vehicles, electronics and enchanted wares; the eras of the history; industrialisation; relations |
| Money | The defence budget (the armed-forces line of the public accounts), its split, share of output and of state spending, war debts, domestic and imported equipment, suppliers and customers, stockpiles | The economy |
| Intelligence | Mandates, reputation, political standing, failures, suspected covert backing of revolts abroad, spy scandals, crackdowns, and estimates of rivals given as ranges with a confidence | Wars, upheavals, hostile neighbours |
| War records | Sides and allies, objective, forces raised, commanders, field battles, sieges and battles at sea, killed, wounded and dead of disease, townspeople killed, equipment or horses and guns lost, cost as a share of output, debt, land that changed hands, treaty, reforms it provoked | The history's wars, battles and treaties |
| Culture | Honours (named after real heroes and wars), Armed Forces Day, Victory Day and days of remembrance, memorials and cemeteries, veterans' associations and political movements (the hawks and revanchists of the present), songs, traditions from the people's traits, benefits, public attitudes | History, culture, factions |
| Assessment | Separate indicators (size, land, navy, air, space, logistics, technology, readiness, training, industrial staying power, mobilisation), strength on paper and ready to fight, strengths, weaknesses and notes (maintenance, dependence, embargo, coups, ageing equipment, few reserves) | All of the above, relative to the strongest state |

The chronicle records establishments, reforms, academies and other installations, equipment entering service, procurement,
arms industries and firms, nationalisation and privatisation, embargoes, mutinies, coups, purges, scandals, demobilisation,
veterans' movements, commemorations and intelligence affairs, each citing the history events behind it.

**Integrity checks** (`validate_military`) report errors for contradictions (equipment older than its age or made without
the industry for it, installations in the water or abroad, naval sites far from the sea, institutions older than their
state, dead or foreign leaders, posts outside a lifetime, defence budgets that disagree with the public accounts, navies
without harbours) and warnings or notes for what is unusual but allowed (very large or small forces, naval doctrine from one
harbour, ageing equipment, reforms since undone, near-total dependence on one supplier). They are shown under Military →
Overview.

Worlds saved before this stage gain their military the first time they open (society tops up officers where needed; every
existing person, family and name stays as it was). *Regenerate → New militaries* re-rolls the military on the same history.

## Heritage and cultural diffusion

A `heritage` stage (`backend/worldgen/heritage.py`, tables in `heritage_data.py`, names in `heritage_names.py`, prose in
`heritage_text.py`) gives every people a living culture, and lets cultures shape one another. Culture pages gain tabs for
**Way of life** (cuisine, clothing, customs), **Arts & letters** (music, literature, arts, architecture), **Festivals & sport**
(with rivalries), **Folklore** and **Influences**; the People tab gains **Cultures**, a matrix of who took up whose
traditions, and the peoples born of contact. Traditions are served one people at a time.

| Category | What exists | Drawn from |
|---|---|---|
| Cuisine | Dishes (form, main and second ingredient, method, occasion), drinks, seasonings | Staple foods, the herds and crops the people keep, the game and fruit of their homeland, spices and salt; methods from climate and way of life (smoking in the cold, clay ovens in dry lands, steaming with rice, grilling for herders) |
| Clothing | Garments, ornaments, the dress of rank, modern fashion | Climate (furs and felt, loose robes and head wraps, light wraps, tunics and cloaks), materials from herds, crops and resources, colours from the people's palette and dyes, jewellery from local metals and shells |
| Music | Instruments, genres, laments, the genres of later eras | Materials to hand (hide drums, reed and bone flutes, lyres, horsehair fiddles, bronze gongs, bagpipes…), way of life (sea songs, harvest songs, herding calls), faith (temple chant), rank (court ensembles), the people's worst calamity |
| Literature | The famous works its scholars, poets and philosophers wrote (the history's `work` events), the founding epic of its first state, the creation myth of its faith, verse forms, prose of later eras | History, religion, traits |
| Sports | Two or three sports and a team game; rivalries between neighbouring towns or towns that fought, and between hostile states that share a game | Traits and land (wrestling, archery, horse racing, boat races, stone lifting, skating, ball games, board games, falconry) |
| Festivals | The people's old festivals (with their existing native names), seasonal feasts, a feast of one of their gods, founding or independence day, victory day, revolution day, a day of remembrance | Traditions, climate, religion, the history of their states |
| Customs | Greeting, hospitality, marriage, funerals, coming of age, old customs and laws | Traits, land and faith (guest-right for herders, water before words in the desert, sky burial in treeless mountains, sea burial for seafarers, ancestor shrines) |
| Architecture | Styles, building techniques, a style named after the people's greatest building, the building of later eras | Inspirations, materials and environment (post-and-beam, adobe, brick domes, stilt houses, wind towers, turf roofs, courtyard houses) and landmarks |
| Folklore | Legends of the founding, the greatest battle, the worst calamity and lost cities; a folk hero drawn from a real rebel, general, explorer or prophet; trickster tales and monsters from local wildlife; superstitions, including one about a sacred animal | History, wildlife, religion |
| Arts | Painting shaped by faith, sculpture from local materials, crafts, a motif from the national animal, famous works of art, the arts of later eras | Religion, materials, resources, wildlife, history |

**Diffusion.** Contacts between peoples are read from history: rule over another people's towns (strongest from rulers to
ruled, weaker in return), trade pacts and today's trade, migrations and settlers, conversion to another people's faith, royal
marriages, shared borders, colonies beside native towns, and wars. Each tradition travels along contacts in time order (two
steps), with a chance set by the kind of contact and the kind of tradition: food follows trade and migrants, fashion follows
royal marriages, festivals and customs follow faith, architecture follows rule and religion, sport follows empire and
colonists. Gods and their feasts travel only with faith; a people never takes up another's national days. Each people takes
up at most a few traditions of each kind, so its own character survives. The inventions of the industrial and modern ages
(tailored clothes, league sport, novels, photography and cinema, iron-and-glass and concrete building) start with the first
people to industrialise and reach every industrialised people. Adopters either borrow a tradition's name (respelt in their
own sounds) or translate it.

**New peoples.** History now produces **fusion peoples** as well as daughter peoples: a people ruled by another state's
people for 150 years or more in three or more towns, and colonists living beside natives for 120 years or more, may become a
new people (`culture_emerged`, reason `fusion` or `creole`) whose language borrows about a third of its words from the second
parent. They inherit traditions of both parents, and new blended traditions are born where peoples meet: in fusion peoples,
and in towns with large communities (a dish of one people cooked the other's way, a music genre born in a port).

Worlds saved before this stage gain their traditions the first time they open, with no other change; fusion peoples need
*Regenerate → Replay history*. *Regenerate → New traditions* re-rolls traditions and their spread on the same history.

## Cities

A `cities` stage (`backend/worldgen/cities.py`, names in `city_names.py`, prose in `city_text.py`) gives every settlement an
internal structure. Each town page has an **Explore the town** button that opens the city view: a plan of the town, a
panel for the chosen district or place, and tabs for districts, places, streets and local history. Cities are served one at
a time (`GET /api/worlds/{id}/cities/{sid}`, about 20 KB each), so they do not weigh down the world payload.

| Area | What exists | How it is derived |
|---|---|---|
| Type and layout | Capital, port city, fortress town, frontier outpost, mining town, industrial city, temple city, university town, market town, colony, farming or fishing village, hamlet, provincial town, ruins; walled and radial, strung along a river, crescent round a harbour, terraced up a hill, planned grid, winding lanes, modern sprawl | From the town's roles, founding reason, size, era, industrialisation and site (harbour, river, hill) |
| Districts | Old town or village centre, citadel, palace and government quarters, temple and university quarters, harbour, riverside, market, craftsmen's and merchants' quarters, wealthy quarter, mining and industrial districts, workers' quarter, station quarter, garrison, slums, foreign and refugee quarters, new towns, suburbs, outskirts and farmsteads, ruined quarters — 1 or 2 in a hamlet up to 14 in a metropolis | Each has a founding year and a cause from history: the founding, the year the town became a capital, a resource discovery, industrialisation or the railway's arrival, a migration that left a community, a doubling of the population (sometimes on a ruler's orders), a golden age, poverty, modern sprawl |
| Decline and renewal | Mines are worked out after their working life or when the town falls from its peak: the district struggles (empty cottages, idle headframes, a relief hall) or is abandoned, and long-closed workings are absorbed into growing towns. Modern works close as industry moves away: rust belt, or lofts and studios where the town is growing (workers' quarters share their works' fate). A former capital keeps an emptied palace quarter; a severe plague can leave a quarter that never filled again; a sack can leave one in ruins | Status (thriving, prosperous, steady, crowded, declining, abandoned, rebuilt, renewed, ruined) changes wealth, classes, housing, businesses (closed or converted) and facilities |
| Calamities | Fires and earthquakes fall on the crowded old town or craft quarter (which is rebuilt), floods on the riverside, sieges on the citadel, plagues on the poorest streets | The world's events at the town |
| Places | The world's landmarks; walls and a gate on each road out; statues of founders and long-reigning rulers, memorials to sieges, battles, plagues, fires, wars and mine disasters, independence monuments and revolution squares; facilities by era and size (wells, granaries, bathhouses, aqueducts, infirmaries and hospitals founded after plagues, fire watches and stations founded after great fires, granaries after famines, schools, libraries, gaols, courthouses, town halls, guildhalls, customs houses, stations, theatres, parks, power stations, relief and union halls…); businesses (inns and taverns with native sign-names, bakeries, smithies, mills, warehouses, shipyards, banks, coffee houses, department stores, mines, factories, the economy's trading houses and companies); the great families' palaces, castles and mansions | Notable citizens run the inn, the harbour office, the guildhall or the town hall; families live in their mansions; firms keep their headquarters |
| Housing | Mansions, townhouses, row houses, hovels, brick terraces, tenements, shanties, apartment blocks, villas, estates, towers, farmhouses, camps | By the era a district was built in and its wealth, in the people's own building materials; old quarters of modern cities mix the old with the new |
| Streets and local history | A high street, a quay, streets named after founders, rulers, victories and peace treaties, roads named for the towns they lead to, a boulevard on the line of demolished walls; a timeline of foundings, conquests, walls raised and breached, districts laid out, mines opened, disasters, the railway, the town's growth and peak | All from the world's record |
| Plan | District polygons round the core; the sea on the side where the coast is; the river along its real course; roads (and railways) towards the towns they really reach; walls round the districts that existed when they rose; landmarks and places as markers; a scale bar from the town's population and era | Voronoi cells of district seeds placed by kind (harbours by the water, industry downstream, wealth uphill), clipped to the land |

Worlds saved before this stage gain their cities the first time they open, with no other change; *Regenerate → New city
plans* re-rolls districts, places and streets on the same history.

## People and families

A `society` stage (`backend/worldgen/society.py`, prose in `society_text.py`) runs after wildlife and gives the
population faces and kin. The atlas's **People** tab (top bar, or press <kbd>P</kbd>) has an overview, an index of
families, notable people, migrations and a census of each nation; people and families open in the details panel. Countries
gain a **People** tab, towns a **People** tab (notable townsfolk, families seated there, communities, classes), events a list of
the families and people they touched, and figures their kin and relationships.

| Area | What exists | How it is derived |
|---|---|---|
| People | Every historical figure becomes a person; families add parents, spouses, brothers and sisters, cousins through whom thrones passed, and descendants down to the living | Children are born when parents are 16–45 (mothers) and alive; child mortality, family size and lifespan follow the era. Older generations keep a count of unnamed children so trees stay readable |
| Royal houses | Each dynasty is a family: its rulers, the cousin lines behind collateral successions, the spouses that sealed `marriage_alliance` events, and, for deposed houses, the line down to a living pretender with a claim (and the monarchists who back it) | Status is reigning, deposed or extinct; the head of a reigning house is the monarch |
| Noble and great families | Houses founded by generals ennobled after a victory, cadet branches of the crown, captains granted towns won in war, old families of the founders, political families of long-serving leaders, merchant houses behind trading firms, industrial families behind companies, and the kin of thinkers and captains | Lines grow generation by generation to the present, with a small chance of dying out; houses marry their equals, so the families of one country are linked by marriage |
| Chronicles | Up to a dozen entries per family: origin, battles fought (some fell there), sides taken in civil wars (and whether they rose or fell), privileges lost in revolutions, seats sacked, members lost to plagues and disasters, flight before a conquering state (recorded as a migration) or submission to it, landmarks endowed, marriages, a lost throne, extinction | Every entry points at a real event; deaths move to the event's year only when no child is born later |
| Rivalries and claims | Houses on opposite sides of a civil war, the house that took a throne and the one that lost it, trading rivals in one city, houses that lost their seats; claims of deposed houses and of houses whose state was swallowed | Claimants are living heads; factions are linked when they back the house |
| Notable citizens | Living townsfolk in the larger towns: mayors, innkeepers, healers, priests, harbourmasters, captains, ferrymen, millers, mine overseers, guild masters, factory owners, union leaders, professors, lighthouse keepers, castellans, editors, caravan masters, judges, ministers, veterans… | Trades follow the town (port, river, mines, landmarks, guilds or factories, labour movement, capital, era). Each may have arrived with a migration, descend from a famous figure, have survived a calamity or siege there, fought in the nation's wars, speak for a faction, or have studied under a scholar; they have friends, rivals and mentors among the town's notables |
| Relationships | Spouses, mentors and students among the learned, rival commanders of each battle, pretender and incumbent, patrons of architects and explorers, allied rulers | From events and lifetimes; ties are mutual |
| Migration | Settlers of overseas foundings, refugees from conquest and sackings, families fleeing famine, the faithful leaving after a conversion or persecution, country folk drawn to industrial cities, today's economic migrants (towards higher wages and stable neighbours) and war refugees | Each flow names its places, people, years and cause; flows that bring another people leave a community (a share of the town, fading over generations) |
| Demographics | Per nation: social classes (labels by era and government), occupations from the economy's sectors, literacy overall and by class, peoples and faiths including communities, migration balance, and an age pyramid with median age, life expectancy, birth and death rates and sex ratio; per town: classes, communities, literacy | The pyramid is a life table for the era's life expectancy and the country's growth, dented by famines and plagues (birth deficits and deaths) and wars (men who were of fighting age, from their battles' casualties), each dent explained by its event |

Worlds saved before this stage gain their people the first time they open, and no existing name changes;
*Regenerate → New people* re-rolls families, notables and migrations on the same history.

## News and current affairs

A `news` stage (`backend/worldgen/news.py`) runs last and gives every nation, at the moment of the snapshot, at least one
story of each kind: **official announcements, local news, international developments, economic reports, cultural events,
rumours and gossip, and unverified reports** (about 14–19 per nation). They appear in a **News** tab on each country
(filterable by kind, upcoming events listed separately), in **Around the world** on the world overview (one story per
nation, no two alike), and under **In the news** on town pages.

| Kind | Drawn from |
|---|---|
| Official | Recent accessions (coronations for hereditary rulers, inaugurations for elected ones), heirs named, new constitutions, mobilisation and victories in ongoing wars, newly ratified alliances, tax rises to cover deficits, price controls and rationing for shortages, protection of endangered species, governors sent to restless provinces |
| Local | Rebuilding after recent disasters, newly built roads and railways, booming and dwindling towns, dangerous wildlife and locusts near towns, weather true to each town's climate |
| International | Wars between neighbours, claims and counter-claims, envoys of friendly states, border incidents with hostile ones, new rulers among neighbours and partners |
| Economic | Inflation, trade balance and chief partner, shortages and gluts, public debt and its causes, the largest firms, mines from recent discoveries |
| Cultural | The peoples' festivals (by their native names), the state religion's holy days, round-number anniversaries of great events and landmarks, scholars' new works, the national animal |
| Rumours | The ruler's health, an empty succession, plots by restless factions, gold in the hills, extinct creatures "seen again", troops massing across the border, an empty treasury |
| Unverified | Upheaval in far-off lands, towns said to have fallen in ongoing wars, hushed-up fevers, mythic beasts in fantasy settings |

Every rumour and unverified report carries its **truth** (true, false, exaggerated or unknown) and a worldbuilder's note
explaining what the world's data says (e.g. the ruler is 62 and in fair health; the treasury really is in deficit). Sources
follow the era and the government: royal proclamations, temple edicts, party bulletins or press offices; town criers,
merchants' letters and minstrels before print; broadsheets, newspapers, feeds or caravan radio after, each named in its
city's language with a gloss. When nothing in the data calls for a story of some kind, a routine but grounded one fills
the gap. Worlds saved before this stage get their news generated the first time they open; *Regenerate → Fresh news*
re-rolls it.

## Wildlife

A `wildlife` stage runs after the present (`backend/worldgen/wildlife.py`, archetypes in `wildlife_data.py`).
The atlas's **Wildlife** tab (top bar, or press <kbd>W</kbd>) opens into a **bestiary** (animals) or a **botanical
atlas** (plants and fungi), each with search and filters (group, habitat, land, status) and a full page per species.

| Area | What exists | How it is derived |
|---|---|---|
| Cast | About 95 animal and 75 plant and fungus archetypes (grazers, predators, birds, reptiles, fish, insects, sea life; trees, shrubs, flowers, grasses, crops, fungi, seaweeds); mythic beasts and plants in high fantasy (rumoured, "Unconfirmed", in low fantasy); native alien life plus introduced Earth species in science fiction; mutated and feral animals after a collapse | Each landmass draws species from the archetypes whose habitats it has, so every large landmass has plants, grazers and predators; a species of the same kind on another landmass is its own species of the same genus. Island forms shrink or grow |
| Habitat and range | Range map per species (today's range, plus range lost since earlier times), habitats, elevation, countries where found, population estimate | Biome groups, mountains above 1700 m, coasts, rivers and lakes, coastal seas banded by water temperature, climate limits; populations from body-size densities over today's range |
| Status | Least concern to critically endangered, extinct (with year, cause, town and country), domesticated, cultivated, introduced, feral; trend and numbers through history | Every settlement converts land around it as it grows (more in industrial and modern eras); hunting follows the era and the price of what a species provides; predators are persecuted where people keep herds; settlers' rats doom island birds. A species falling too low goes extinct in that year |
| Tame species | Livestock, horses, camels, yaks, reindeer, dogs, cats, bees, silkworms; wheat, barley, millet, rice, roots, plantains, dates, olives, vines, cotton, dye plants, spices, mulberry, flax, tea, coffee, cacao, sugar, tobacco | From the peoples' staple foods, traits and the world's resources; the first people to tame or plant each, the peoples who keep it, breeds named after them, and its wild ancestor (often hunted out) |
| Names | Every species is named in a language of the world: the tongue of the scholar who first described it, of the people who first tamed or planted it, or of the main people of its range; entries show the etymology (e.g. *ti* 'lesser' + *iol* 'tiger'), what other peoples call it, breeds in each keeper's tongue, and a two-part scholarly name built from world words (genus from the word for that kind of creature, then the describer, the land or its quality). Descriptions say in plain words what it is ("Much like a bison, the Telte is…", "In the temperate forest grows the Dalseld, a birch"), with openings and phrasing varied from entry to entry, and search finds species by kind | Native words use the same morphemes as the local languages' place names, so a town called "Wolfhold" in the local tongue is named after the local wolf. Worlds saved with older English-style names are renamed in place the next time they open (same seeds; nothing else changes) |
| Lore | Sacred to religions (matched to their gods' domains), national animals and plants, towns named after them, the scholar who first described them, beast incursions blamed on monsters, locust swarms before famines, rats blamed for plagues, introductions by settlers, extinctions, legal protection | All references point at real entities and events |

## Borders

Borders are kept contiguous and shaped by the land, at three levels:

| Level | What happens | Where |
|---|---|---|
| Terrain | A settlement's reach pays a toll to enter a river (more for big rivers) and to climb (per 500 m), so catchments, and therefore borders, settle on rivers and watersheds. A riverside town still holds both banks | `movement.reach_costs`, used by history catchments and the present territory |
| History | Every decade, a state's towns are grouped by land contact. On each landmass the group with the capital (or else the largest) is the core; any other group there is a pocket. Pockets are settled by a `border_settlement` event (sold, exchanged, or pressed out of the weaker party) unless the two states are at war; a harbour pocket holds out longer. A final pass before the snapshot uses exactly the present-day territory rule, so the present map needs no unexplained pockets. Overseas colonies keep their own core | `history/borders.py` |
| Present | Enclosed wilderness (up to 60 cells, no independent town) is claimed by the state around it; narrow wilderness gaps (up to 10 cells) between parts of one state are bridged; cells jutting into a neighbour are smoothed (settlements and their immediate surroundings never move); scraps left without a town rejoin a neighbour, or become unclaimed in the wilderness | `territory.tidy_territory` |
| Historical maps | The timeline applies the same tidy-up to past years in the browser (towns not yet founded leave their land to their neighbours), in 1–6 ms per year | `frontend/src/map/tidy.ts` |
| Colours | Today's states get display colours that stay close to their historical hue but differ clearly from every land neighbour (colour difference ΔE ≥ 22 where possible); the band inside each border fades over two cells | `territory.map_colours`, `map/render.ts` |

Measured on five medium worlds (modern, medieval, high fantasy, steampunk, low fantasy): true enclaves went
from 0–1 to 0 per world, inland exclaves from 0–2 to 0, same-continent coastal pockets from 1–4 to 0–1 (each
with a reason: an active war, a fortified port, or wide wilderness), enclosed wilderness patches from 0–5 to
0; the worst colour contrast between neighbours rose from ΔE 6 to 22.

## Economy

The present stage ends with an economy model (`backend/worldgen/economy.py`), shown in the atlas's
**Economy** tab (top bar, or press <kbd>E</kbd>). All money is measured in the currency of the largest
economy, the reference currency.

| Area | What exists | How it is derived |
|---|---|---|
| Goods | Every raw resource in the world plus era-appropriate manufactures (tools, cloth, arms, ships; machinery, vehicles, electronics, chemicals in later eras; enchanted wares where exotic resources exist) | Raw output splits each country's farming and extraction value across the resources inside its borders; manufactures need inputs the country makes or a partner exports |
| Prices | A world price for each good against its long-run normal, a local price in every country, a cost-of-living level | Demand comes from each era's spending shares (food, materials, metals, energy, luxuries…) allocated by population, wealth, industry and armies, leaning towards plentiful goods. Demand is elastic, so world prices clear the market; local prices add unmet shortages, unsold gluts and transport for landlocked or isolated states |
| Trade | Bilateral flows with values and goods, trade balances, partners, the share of output traded; country export/import lists now come from this model | Exporters share their surplus among buyers by distance, relations and established partnerships. War stops trade; hostility makes it four times as costly; before the modern era trade only reaches so far. Unfilled demand becomes a shortage with a stated cause (war, distance or scarcity) |
| Sectors | Workers and value added in farming and fishing, mining and forestry, crafts and manufacturing, trade and transport, services and administration, and the armed forces | Workforce shares follow the era, urbanisation, resources, ports and industrialisation; value added is scaled so the sectors sum exactly to the country's output |
| Public finance | Revenue by source (land tax, customs, royalties, income taxes, temple dues), spending by purpose (armed forces, administration, works, court, temples, welfare, interest), balance, debt, interest rate, credit rating | The tax take follows the era and form of government. Debt accumulates from the wars, crises and plagues of the last two centuries, shrinks with golden ages, debasements and revolutions, and is cut by defaults (bankruptcies in history). Interest depends on debt, stability, war and past defaults |
| Money | Currency regime by era (coinage, gold standard, floating, pegged, digital credit, scrip), exchange rate to the reference currency, inflation, debasements | Exchange rates follow price levels, debasements and debt; inflation follows the era, debasements, deficits, war and shortages |
| Living standards | Real income index, a labourer's daily wage in local money, Gini index, poverty share | Real income is output per person over the local price level; inequality follows the form of government, industrialisation and resource dependence |
| Firms and markets | Trading houses founded by merchants in history, craft guilds, companies of industrial economies, each state's mint, treasury or central bank, all with seat, founding and turnover; the world's great markets | Houses come from merchant `work` events and survive if their city still trades; guilds follow the crafts a country makes; companies follow its leading industries; markets rank cities by size, trade routes, harbours and capital status |
| Text | A public-finance paragraph for every country, and economic pressures (shortages, debt, inflation, deficits, dependency on one supplier, recent defaults) | Generated from the model's numbers with links to the events behind them |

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
  year, tidied with the present's rules. Borders of the distant past are therefore approximate; land of
  towns not yet founded goes to the nearest state a few cells deep, the rest stays unclaimed.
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

* **People**: only a fraction of the population is named — the great families, the kin of the famous and a few notables
  in each larger town. Demographics describe the rest statistically. Families of past states that never ruled today's
  countries appear only through their rulers.

## Not yet built (roadmap)

* An economic history per country beyond output and events (budgets, prices and debts over time).
* Editing tools with consistency checks (move a border, found a city, change a government), entity
  locking across regeneration, user-authored events.
* Export (PDF atlas, Markdown wiki, JSON), background generation jobs, WebGL renderer.

## Known gaps in verification

* The LLM path is covered by unit tests of the fact sheet and validator, but no request against the
  live Anthropic API was made during development (no key was configured).
