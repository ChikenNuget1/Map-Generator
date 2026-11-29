"""Wildlife stage: the animals, plants and fungi of the world.

Species are drawn from archetypes (``wildlife_data``) so that every landmass has a working ecosystem for
its climate: grazers and the predators that hunt them, trees, undergrowth, fungi, fish in its rivers and
the creatures of its seas. Settings shape the cast: mythic beasts where magic is real (or rumoured), the
native life of a colonised alien world in science fiction, mutated and feral animals after a collapse.

Everything else follows from the world that already exists:

* **Ranges** are the cells of a landmass whose habitat suits the species (biome, mountains, coasts,
  rivers, coastal seas by water temperature, climate limits).
* **Fortunes** come from history. Each settlement converts land around it as it grows (more in the
  industrial and modern eras); hunting follows the era and the demand for what a species provides (furs
  priced by the economy model, ivory, whale oil); predators are persecuted where people keep herds. A
  species whose remaining habitat and numbers fall too low goes extinct in that year, and the cause is
  traced to the country and town behind it. Its present status (least concern to critically endangered)
  is read off the same curve.
* **Domestic animals and crops** come from the peoples' staple foods and the world's resources, with
  the culture that first tamed or planted them, the countries that raise them and their wild ancestors.
* **Lore**: species sacred to a religion's god of matching domain, national animals and plants, towns
  named after them (sharing the same word in the local language), scholars who first described them,
  beast incursions, locust swarms before famines and rats blamed for plagues.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field

import numpy as np

from .config import WorldConfig
from .culture.cultures import Cultures
from .geography import Geography
from .history import History
from .resources import Resources
from .rng import Rng
from .settings import get_setting
from .wildlife_data import (ALIEN_FAUNA, ALIEN_FLORA, BIOME_GROUP, DENSITY, DESCRIPTORS, DOMESTIC, FAUNA, FLORA,
                            HABITAT_DESCRIPTORS, MAGIC_FAUNA, MAGIC_FLORA, MUTATIONS, PLANT_HEIGHT, SACRED, SIZES)

STATUS_ORDER = ["LC", "NT", "VU", "EN", "CR", "EW", "EX"]
# plain, widely understood words for what an archetype is, where its first noun is too specific or invented
LIKENESS = {
    "river_horse": "hippopotamus", "camelopard": "giraffe", "glutton": "wolverine", "dye_insect": "scale insect",
    "songbird": "songbird", "junglefowl": "jungle fowl", "flightless_bird": "flightless bird", "tigerfish": "predatory river fish",
    "herd_reindeer": "reindeer", "silverhorn": "unicorn", "great_spider": "giant spider", "great_wolf": "giant wolf",
    "wisp": "will-o'-the-wisp", "drake": "lesser dragon", "wyrm": "dragon", "roc": "giant bird of prey",
    "basilisk": "basilisk", "kraken": "giant octopus",
    "mushroom": "mushroom", "toadstool": "poisonous toadstool", "bracket": "bracket fungus", "hardwood": "tropical hardwood",
    "giant_conifer": "giant conifer", "fruit_tree": "wild apple", "berry_bush": "berry bush", "aromatic": "aromatic herb",
    "creosote": "desert shrub", "dye_plant": "dye plant", "spice_vine": "spice plant", "cottongrass": "sedge",
    "starflower": "alpine flower", "moss": "lichen", "tuber": "root crop", "pitcher_plant": "carnivorous plant",
    "herb": "herb", "feather_grass": "tall grass", "reed": "reed", "palm": "palm", "fever_tree": "fever tree",
    "moonpetal": "night-blooming flower", "glowcap": "glowing mushroom", "bloodthorn": "thorny shrub",
    "aetherbloom": "crystal flower", "silverleaf": "silver-leaved tree", "witchwood": "witch tree", "liana": "liana",
}
ERA_USE = {"ancient": 0.8, "medieval": 0.9, "early_modern": 1.0, "industrial": 1.15, "modern": 1.3, "future": 1.2,
           "post_collapse": 0.55}
ERA_HUNT = {"ancient": 0.35, "medieval": 0.45, "early_modern": 0.7, "industrial": 1.0, "modern": 0.75, "future": 0.45,
            "post_collapse": 0.6}
MIN_CELLS = {"tiny": 4, "small": 5, "medium": 8, "large": 12, "huge": 20}
CAP_FAUNA, CAP_FLORA = 105, 85
PRICE_GOOD = {"fur": "furs", "ivory": "luxuries", "oil": "luxuries", "pearls": "precious", "feathers": "luxuries",
              "timber": "timber", "dye": "dyes", "spice": "spices", "silk": "silk"}


@dataclass
class Wildlife:
    species: list = field(default_factory=list)
    national: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        return {"species": self.species, "national": self.national}

    @classmethod
    def from_json(cls, d: dict) -> "Wildlife":
        return cls(species=d.get("species", []), national=d.get("national", {}))


def rle(cells) -> list[list[int]]:
    """Sorted cell ids as [start, length] runs: compact, since mesh cells are numbered row by row."""
    out: list[list[int]] = []
    for c in sorted(int(x) for x in cells):
        if out and out[-1][0] + out[-1][1] == c:
            out[-1][1] += 1
        else:
            out.append([c, 1])
    return out


def _sig(x: float, digits: int = 2) -> int:
    if x <= 0:
        return 0
    k = max(0, int(math.floor(math.log10(x))) - digits + 1)
    return int(round(x / 10 ** k) * 10 ** k)


def generate_wildlife(cfg: WorldConfig, geo: Geography, res: Resources, cul: Cultures, hist: History, pres) -> Wildlife:
    rng = Rng(cfg.stage_seed("wildlife"))
    setting = get_setting(cfg.setting)
    T = hist.present_year
    tech = setting.era_at(T, T).tech
    mesh = geo.mesh
    n = mesh.n
    nbrs = mesh.neighbors
    land = geo.water == 0
    S = hist.settlements
    cultures = hist.cultures or cul.cultures
    magic = setting.key == "high_fantasy"
    rumoured = setting.key == "low_fantasy"
    alien = setting.key == "scifi"
    wasteland = setting.key == "post_apocalyptic"
    world_resources = {r for v in res.cell_resources.values() for r in v}

    # ------------------------------------------------------------ habitats per cell
    masks: dict[str, np.ndarray] = defaultdict(lambda: np.zeros(n, dtype=bool))
    for c in range(n):
        if land[c]:
            g = BIOME_GROUP.get(int(geo.biome[c]))
            if g:
                masks[g][c] = True
            if geo.elevation_m[c] > 1700:
                masks["alpine"][c] = True
            if geo.coast[c]:
                masks["coast"][c] = True
            if geo.river_of[c] >= 0:
                masks["freshwater"][c] = True
        elif geo.water[c] == 2:
            masks["freshwater"][c] = True
    # coastal seas: ocean cells within 4 steps of land, banded by water temperature
    dist = np.full(n, 99, dtype=np.int16)
    frontier = [c for c in range(n) if land[c]]
    for c in frontier:
        dist[c] = 0
    for step in range(1, 5):
        nxt = []
        for u in frontier:
            for v in nbrs[u]:
                if dist[v] == 99 and geo.water[v] == 1:
                    dist[v] = step
                    nxt.append(v)
        frontier = nxt
    for c in range(n):
        if geo.water[c] == 1 and dist[c] <= 4:
            t = geo.temperature[c]
            masks["marine_cold" if t < 6 else "marine_temperate" if t < 19 else "marine_warm"][c] = True
    # lakes belong to the landmass around them
    landmass = geo.landmass.copy()
    for c in range(n):
        if geo.water[c] == 2:
            near = [int(geo.landmass[v]) for v in nbrs[c] if land[v]]
            landmass[c] = Counter(near).most_common(1)[0][0] if near else -1
    lm_cells = Counter(int(landmass[c]) for c in range(n) if land[c] and landmass[c] >= 0)

    # ------------------------------------------------------------ human land use through time
    years = list(range(25, T + 1, 25))
    if years[-1] != T:
        years.append(T)
    catch = np.asarray(pres.catchment)
    hop = np.full(n, 99, dtype=np.int16)
    q = [s.cell for s in S if s.ruined is None and catch[s.cell] == s.id]
    for c in q:
        hop[c] = 0
    while q:
        nq = []
        for u in q:
            for v in nbrs[u]:
                if hop[v] == 99 and catch[v] == catch[u] and catch[v] >= 0:
                    hop[v] = hop[u] + 1
                    nq.append(v)
        q = nq
    fert = np.asarray(res.fertility)
    cellw = np.where(catch >= 0, (0.4 + 0.6 * fert) / (1.0 + np.minimum(hop, 30) / 4.0), 0.0)
    inten = np.zeros((len(S) + 1, len(years)))
    for s in S:
        ph = s.pop_history
        for k, y in enumerate(years):
            if s.founded > y or (s.ruined is not None and s.ruined <= y):
                continue
            pop = _pop_at(ph, y, s.population)
            era_k = ERA_USE[setting.era_at(y, T).tech]
            inten[s.id, k] = min(1.0, math.log10(1 + pop / 2000.0) / 3.0 * era_k)
    U = cellw[:, None] * inten[np.where(catch >= 0, catch, len(S)), :]       # (cells, years) land converted
    hunt_era = np.array([ERA_HUNT[setting.era_at(y, T).tech] for y in years])
    econ = getattr(pres, "economy", None) or {}
    world_price = {g: v["price"] for g, v in econ.get("goods", {}).items()}

    # ------------------------------------------------------------ candidate wild species
    fauna_pool = (ALIEN_FAUNA if alien else FAUNA) + (MAGIC_FAUNA if (magic or rumoured) else [])
    flora_pool = (ALIEN_FLORA if alien else FLORA) + (MAGIC_FLORA if (magic or rumoured) else [])
    temp = geo.temperature
    precip = geo.precipitation
    candidates = []
    lms = [lm for lm, k in lm_cells.most_common() if k >= 6]
    for arch in fauna_pool + flora_pool:
        if arch["kind"] == "crop" or arch.get("p", 0) <= 0 and not arch.get("needs_resource"):
            continue
        if arch.get("eras") and tech not in arch["eras"]:
            continue
        if arch.get("needs_resource") and arch["needs_resource"] not in world_resources:
            continue
        hab = np.zeros(n, dtype=bool)
        for h in arch["habitats"]:
            hab |= masks[h]
        if arch.get("climate"):
            lo, hi = arch["climate"]
            hab &= (temp >= lo) & (temp <= hi)
        if arch.get("wet"):
            hab &= precip >= arch["wet"]
        size = arch.get("size", "small")
        marine_only = all(h.startswith("marine") for h in arch["habitats"])
        p = arch["p"] if arch.get("p") else 0.6
        if arch["kind"] == "magic":
            p *= 1.0 if magic else 0.45
        if marine_only:
            cells = np.where(hab & (geo.water == 1))[0]
            if len(cells) >= 30 and rng.random() < p:
                candidates.append((arch, -1, cells, p))
            continue
        for lm in lms:
            if arch.get("island") and lm_cells[lm] > 320:
                continue
            parts = [hab & (landmass == lm)]
            if alien and arch["kind"] == "alien":
                parts = []
                for h in arch["habitats"]:
                    part = masks[h] & (landmass == lm)
                    if arch.get("climate"):
                        part &= (temp >= arch["climate"][0]) & (temp <= arch["climate"][1])
                    parts.append(part)
            for on in parts:
                cells = np.where(on)[0]
                if len(cells) < MIN_CELLS.get(size, 5):
                    continue
                sf = max(0.3, min(1.0, math.log10(lm_cells[lm]) / 2.8))
                if rng.random() < p * sf * (1.25 if arch.get("island") else 1.0):
                    candidates.append((arch, lm, cells, p))
    # keep the most characteristic species within the caps
    fauna_c = [c for c in candidates if c[0]["kingdom"] == "animal"]
    flora_c = [c for c in candidates if c[0]["kingdom"] != "animal"]
    def keep(lst, cap):
        if len(lst) <= cap:
            return lst
        scored = sorted(lst, key=lambda c: -(c[3] * math.log10(len(c[2]) + 10) * c[0]["charisma"] ** 0.5 + rng.random() * 0.2))
        return scored[:cap]
    candidates = keep(fauna_c, CAP_FAUNA) + keep(flora_c, CAP_FLORA)

    species: list[dict] = []
    used_names: set[tuple[str, str]] = set()

    def new_species(arch: dict, lm: int, cells, kind: str | None = None) -> dict:
        r = rng.child("species", arch["key"], lm, len(species))
        cells = np.asarray(sorted(int(c) for c in cells))
        groups = Counter()
        for h in arch["habitats"]:
            groups[h] = int(masks[h][cells].sum())
        main = groups.most_common(1)[0][0] if groups else arch["habitats"][0]
        noun = r.choice(arch["nouns"])
        pool = list(HABITAT_DESCRIPTORS.get(main, ("common",))) + ["red", "grey", "black", "spotted", "great", "lesser", "banded",
                                                                   "crested", "golden", "pale", "long-tailed", "royal"]
        if arch["kingdom"] != "animal":
            pool = list(HABITAT_DESCRIPTORS.get(main, ("common",))) + ["sweet", "bitter", "fragrant", "broad-leaved", "starry",
                                                                       "thorny", "dwarf", "scarlet", "golden", "weeping", "common"]
        pool = [d for d in pool if d.split("-")[0] not in noun.split()] or pool     # no "great great whale"
        descriptor = None
        for _ in range(12):
            d = r.choice(pool)
            if (noun, d) not in used_names:
                descriptor = d
                break
        descriptor = descriptor or r.choice(pool)
        used_names.add((noun, descriptor))
        island = lm >= 0 and lm_cells.get(lm, 0) < 150
        sp = {
            "id": len(species), "archetype": arch["key"], "kingdom": arch["kingdom"], "cls": arch["cls"], "kin": arch["kin"],
            "role": arch["role"], "kind": kind or arch["kind"], "habitats": [h for h, k in groups.most_common() if k > 0],
            "landmass": int(lm), "range": cells, "danger": arch.get("danger", 0), "tags": list(arch.get("tags", ())),
            "charisma": arch["charisma"], "island": bool(island), "uses_keys": list(arch["uses"]),
            # what it is, in plain words, for descriptions and search (alien life has no earthly likeness)
            "likeness": None if arch["kind"] == "alien" else LIKENESS.get(arch["key"], arch["nouns"][0]),
            "name_spec": {"noun": noun, "descriptor": descriptor, "concept": arch.get("concept") or arch["key"],
                          "habitat": main,
                          "mod_concept": DESCRIPTORS.get(descriptor, ("vulgaris", "old"))[1],
                          "epithet": DESCRIPTORS.get(descriptor, ("vulgaris", "old"))[0], "genus": arch["key"]},
        }
        if arch["kingdom"] == "animal":
            (l0, l1), (m0, m1) = SIZES[arch["size"]]
            f = r.uniform(0.8, 1.25) * (0.6 if island and arch["size"] in ("large", "huge") else 1.4 if island and arch["size"] in ("tiny", "small") else 1.0)
            span = r.uniform(0.3, 0.7)
            L = l0 + (l1 - l0) * span
            sp["size"] = {"class": arch["size"], "length": [round(L * 0.8 * f, 2), round(L * 1.15 * f, 2)],
                          "mass": [_round_mass((m0 + (m1 - m0) * span ** 2) * 0.75 * f ** 3), _round_mass((m0 + (m1 - m0) * span ** 2) * 1.3 * f ** 3)]}
            sp["social"] = r.choice(arch["social"])
            sp["activity"] = r.choice(arch["active"])
            sp["diet"] = arch["diet"]
        else:
            h0, h1 = PLANT_HEIGHT.get(arch["form"], (0.3, 2))
            span = r.uniform(0.3, 0.8)
            sp["form"] = arch["form"]
            sp["height"] = [round(h0 + (h1 - h0) * span * 0.6, 2), round(h0 + (h1 - h0) * span, 2)]
            sp["flowers"] = r.choice(arch["flowers"])
            sp["season"] = r.choice(arch["season"])
            sp["fruit"] = arch["fruit"]
            sp["leaf"] = arch["leaf"]
            sp["toxic"] = arch.get("toxic", 0)
        lo, hi = arch.get("life") or (None, None)
        if lo is not None:
            sp["lifespan"] = [lo, hi] if hi < 1 else [max(1, round(lo * r.uniform(0.85, 1.1))), max(1, round(hi * r.uniform(0.95, 1.15)))]
        sp["looks"] = list(arch.get("looks", ()))
        if arch.get("magic"):
            sp["magic"] = arch["magic"]
        species.append(sp)
        return sp

    for arch, lm, cells, _ in candidates:
        sp = new_species(arch, lm, cells)
        if wasteland and sp["kingdom"] == "animal" and rng.random() < 0.2:
            m = rng.choice(MUTATIONS)
            sp["mutation"] = m
            sp["name_spec"]["descriptor"] = m
            sp["name_spec"]["mod_concept"] = "new"
            sp["looks"] = sp["looks"] + [f"{m} since the Collapse"]

    # ------------------------------------------------------------ domestic animals and crops
    staples = Counter(st for c in cultures for st in c.staples)
    traits = Counter(t for c in cultures for t in c.traits)
    needs_met = set(staples) | world_resources | set(traits)
    settled = catch >= 0
    by_culture_cells: dict[int, np.ndarray] = {}
    for c in cultures:
        mask = np.zeros(n, dtype=bool)
        sids = [s.id for s in S if s.ruined is None and s.culture == c.id]
        if sids:
            mask = np.isin(catch, sids) & land
        by_culture_cells[c.id] = mask

    def culture_fits(c, needs) -> bool:
        return not needs or any(nd in c.staples or nd in c.traits or nd in _culture_resources(c) for nd in needs)

    landfall = next((e.id for e in hist.events if e.type == "landfall"), -1)
    wild_by_key: dict[str, list[dict]] = defaultdict(list)
    for sp in species:
        wild_by_key[sp["archetype"]].append(sp)
    for arch in DOMESTIC + [a for a in FLORA if a["kind"] == "crop"]:
        if arch.get("eras") and tech not in arch["eras"]:
            continue
        needs = tuple(arch.get("needs", ()))
        if arch["kingdom"] != "animal":
            # staple crops follow what peoples eat; cash crops follow the resources of the land
            if arch.get("staple"):
                needs = (arch["staple"],) + ((arch["resource"],) if arch["key"] in ("rice", "grapevine") else ())
            else:
                needs = (arch["resource"],) if arch.get("resource") else ()
            if arch["key"] in ("tea", "coffee", "cacao", "tobacco", "sugarcane") and masks["tropical_forest"].sum() < 40:
                continue
            if arch["key"] in ("tea", "coffee", "cacao") and rng.random() > 0.55:
                continue
            if arch["key"] == "flax":
                needs = ()
        if needs and not any(nd in needs_met for nd in needs):
            continue
        users = [c for c in cultures if culture_fits(c, needs)] if needs else list(cultures)
        if arch["key"] == "cat":
            users = [c for c in cultures if "agrarian" in c.traits or "wheat bread" in c.staples] or users[:1]
        if not users:
            continue
        mask = np.zeros(n, dtype=bool)
        for c in users:
            mask |= by_culture_cells[c.id]
        hab = np.zeros(n, dtype=bool)
        for h in arch["habitats"]:
            hab |= masks[h]
        grown = mask & (hab if arch["kingdom"] != "animal" else land)
        if grown.sum() < 3:
            grown = mask
        if grown.sum() < 3:
            continue
        first = min(users, key=lambda c: (_hearth_year(c, S), c.id))
        kind = "introduced" if alien else ("cultivated" if arch["kingdom"] != "animal" else "domestic")
        sp = new_species(arch, int(Counter(int(landmass[c]) for c in np.where(grown)[0]).most_common(1)[0][0]),
                         np.where(grown)[0], kind=kind)
        year = _hearth_year(first, S)
        sp["domestication"] = {"culture": first.id, "year": None if alien else (year if year > 0 else None),
                               "cultures": [c.id for c in users][:6], "landfall": landfall if alien else -1}
        anc = arch.get("ancestor")
        wild = wild_by_key.get(anc, []) if anc else []
        if wild:
            hearth_lm = landmass[first.hearth] if first.hearth >= 0 else -1
            w = next((x for x in wild if x["landmass"] == hearth_lm), wild[0])
            sp["ancestor"] = w["id"]
            w.setdefault("descendants", []).append(sp["id"])
        if wasteland and arch["key"] in ("dog", "cattle", "pig", "goat", "horse", "cat"):
            sp["kind"] = "feral"

    # ------------------------------------------------------------ introductions along colonial routes
    introduced_on: dict[int, int] = {}
    if not alien and tech in ("early_modern", "industrial", "modern", "future", "post_collapse"):
        overseas = [e for e in hist.events if e.type == "settlement_founded" and e.data.get("overseas")]
        movers = [sp for sp in species if "commensal" in sp["tags"] and sp["kind"] == "wild"]
        done = 0
        for ev in overseas:
            if done >= 4 or not movers:
                break
            sid = ev.location["id"] if ev.location else -1
            if sid < 0:
                continue
            target_lm = int(landmass[S[sid].cell])
            founder = next((p["id"] for p in ev.participants if p["kind"] == "country"), -1)
            home_lm = int(landmass[S[hist.countries[founder].capitals[0][0]].cell]) if founder >= 0 else -1
            cand = [sp for sp in movers if sp["landmass"] == home_lm and target_lm != home_lm
                    and not any(x["archetype"] == sp["archetype"] and x["landmass"] == target_lm for x in species)]
            if not cand:
                continue
            sp = cand[0]
            hab = np.zeros(n, dtype=bool)
            for h in sp["habitats"]:
                hab |= masks[h]
            extra = np.where(hab & (landmass == target_lm))[0]
            if len(extra) < 4:
                continue
            sp["range"] = np.unique(np.concatenate([sp["range"], extra]))
            sp.setdefault("introduced", []).append({"landmass": target_lm, "year": ev.year, "settlement": sid})
            introduced_on[target_lm] = min(introduced_on.get(target_lm, ev.year), ev.year)
            done += 1

    # ------------------------------------------------------------ fortunes through history
    collapse = next((e for e in hist.events if e.type == "collapse"), None)
    coast_land = np.where(masks["coast"])[0]
    sea_presence = (U[coast_land, :] > 0.05).mean(axis=0) if len(coast_land) else np.zeros(len(years))
    pastoral = np.zeros(n, dtype=bool)
    for c in cultures:
        if {"pastoral", "nomadic"} & set(c.traits) or "dairy and mutton" in c.staples:
            pastoral |= by_culture_cells[c.id]
    for sp in species:
        cells = sp["range"]
        arch = _arch(sp["archetype"])
        if sp["kind"] in ("domestic", "cultivated", "introduced", "feral"):
            sp["status"] = {"domestic": "DOM", "cultivated": "CULT", "introduced": "INTR", "feral": "FER"}[sp["kind"]]
            sp["current"] = cells
            continue
        sens = arch.get("sens", 0.5)
        hunt = arch.get("hunt", 0.15)
        if sp.get("descendants"):
            hunt += 0.15
        pers = arch.get("persecute", 0.0)
        good = arch.get("resource") or next((PRICE_GOOD[u] for u in sp["uses_keys"] if u in PRICE_GOOD), None)
        demand = min(2.0, max(0.6, world_price.get(good, 1.0))) if good else 1.0
        Ur = U[cells, :] if len(cells) else np.zeros((0, len(years)))
        H = 1.0 - sens * (np.power(Ur, 0.8).mean(axis=0) if len(cells) else 0)
        presence = (Ur > 0.05).mean(axis=0) if len(cells) else np.zeros(len(years))
        if sp["island"]:
            presence = np.minimum(1.0, presence * 2.5)
        if sp["landmass"] < 0:          # sea creatures are hunted from every settled coast
            presence = sea_presence
        past = float(pastoral[cells].mean()) if len(cells) else 0.0
        hunting = hunt * hunt_era * presence * np.where(np.array(years) > T - 120, demand, 1.0)
        persecution = 0.5 * pers * presence * (0.4 + 0.6 * past)
        pressure = hunting + persecution
        if sp["island"] and sp["landmass"] in introduced_on:
            pressure = pressure + np.where(np.array(years) >= introduced_on[sp["landmass"]], 0.45, 0.0)
        N = np.clip(H, 0, 1) * np.power(1 - np.clip(pressure, 0, 0.92), 1.7)
        eff, prev, extinct_k = [], 1.0, None
        for k, v in enumerate(N):
            cur = min(float(v), prev + 0.15)
            if collapse is not None and wasteland and years[k] >= collapse.year and years[k] - collapse.year <= 25:
                cur *= 0.6 if sens > 0.5 else 0.9
            eff.append(cur)
            prev = cur
            if extinct_k is None and (cur * len(cells) < 4 or cur < 0.09) and arch["kind"] != "magic":
                extinct_k = k
        if extinct_k is not None:
            eff = eff[:extinct_k] + [0.0] * (len(eff) - extinct_k)
        n_now = eff[-1]
        if sp["kind"] == "magic" and rumoured:
            status = "UNC"
        elif extinct_k is not None:
            status = "EX"
        else:
            status = "LC" if n_now >= 0.6 else "NT" if n_now >= 0.47 else "VU" if n_now >= 0.32 else "EN" if n_now >= 0.17 else "CR"
            if len(cells) < 12:
                status = max(status, "VU", key=STATUS_ORDER.index)
            if len(cells) < 6:
                status = max(status, "EN", key=STATUS_ORDER.index)
        sp["status"] = status
        sp["abundance"] = [[years[k], round(v, 3)] for k, v in enumerate(eff) if k % 2 == 0 or k == len(eff) - 1]
        retained = 1.0 - sens * np.power(U[cells, -1], 0.8) if len(cells) else np.zeros(0)
        current = cells[retained >= 0.55] if status != "EX" else np.zeros(0, dtype=int)
        sp["current"] = current
        threats = []
        h_loss = 1 - float(H[-1])
        p_now = float(pressure[-1])
        if h_loss > 0.12:
            threats.append("habitat")
        if hunt * hunt_era[-1] * presence[-1] > 0.08:
            threats.append("hunting")
        if persecution[-1] > 0.06:
            threats.append("persecution")
        if sp["island"] and sp["landmass"] in introduced_on:
            threats.append("introduced")
        sp["threats"] = threats
        trend_ref = eff[-3] if len(eff) >= 3 else eff[0]
        sp["trend"] = "extinct" if status == "EX" else "declining" if n_now < trend_ref - 0.04 else "increasing" if n_now > trend_ref + 0.04 else "stable"
        area = float(mesh.area[current].sum()) if len(current) else 0.0
        if sp["kingdom"] == "animal" and status not in ("EX", "UNC"):
            dens = DENSITY[arch["size"]] * (0.08 if arch["role"] == "apex predator" else 0.3 if "predator" in arch["role"] else 1.0)
            if sp["kind"] == "magic":
                dens *= 0.002
            sp["population"] = _sig(area * dens * max(0.05, n_now))
        if status == "EX":
            y = years[extinct_k]
            sp["extinct"] = _extinction(sp, y, cells, U[:, extinct_k], float(hunting[extinct_k]), float(persecution[extinct_k]),
                                         1 - float(H[extinct_k]), hist, catch, collapse, introduced_on, arch)
        if tech in ("modern", "future") and status in ("VU", "EN", "CR"):
            protectors = sorted({int(pres.territory[c]) for c in current if pres.territory[c] >= 0
                                 and pres.countries.get(str(int(pres.territory[c])), {}).get("stability", 0) >= 55})
            if protectors:
                sp["protected_in"] = protectors[:4]
                if sp["trend"] == "declining":
                    sp["trend"] = "stable"

    # ------------------------------------------------------------ where they live today
    terr = np.asarray(pres.territory)
    for sp in species:
        cur = sp["current"] if len(sp["current"]) else sp["range"]
        owners = Counter(int(terr[c]) for c in cur if c < len(terr) and terr[c] >= 0)
        tot = sum(owners.values()) or 1
        sp["countries"] = [[cid, round(k / tot, 3)] for cid, k in owners.most_common(8)]
        cells_land = [c for c in cur if land[c]] or list(cur)
        if cells_land:
            el = geo.elevation_m[cells_land]
            sp["elevation"] = [int(max(0, np.percentile(el, 5)) // 50 * 50), int(np.percentile(el, 95) // 50 * 50)]
        sp["biomes"] = [[int(b), round(k / max(1, len(cells_land)), 3)] for b, k in Counter(int(geo.biome[c]) for c in cells_land).most_common(4)]
        # peoples who know it: cultures of the towns within its range
        cs = Counter(S[int(catch[c])].culture for c in sp["range"] if c < n and catch[c] >= 0 and S[int(catch[c])].ruined is None)
        if not cs and sp["landmass"] < 0:     # sea creatures: the coastal peoples
            cs = Counter(s.culture for s in S if s.ruined is None and geo.coast[s.cell])
        sp["name_spec"]["cultures"] = [c for c, _ in cs.most_common(3)]

    # ------------------------------------------------------------ links to history and culture
    _uses(species, pres, hist, econ)
    _named_places(species, S, catch, nbrs)
    _incidents(species, hist, S, landmass)
    _sacred(species, hist, S, catch, cultures)
    national = _national(species, pres, terr)
    _described(species, hist, rng.child("described"))
    _place_features(species, geo)

    for sp in species:
        sp["range"] = rle(sp["range"])
        cur = sp.pop("current")
        sp["current"] = rle(cur) if len(cur) != sum(r[1] for r in sp["range"]) else None
        sp.pop("charisma", None)
    return Wildlife(species=species, national=national)


# ------------------------------------------------------------------ helpers
_ARCH = {a["key"]: a for a in FAUNA + FLORA + DOMESTIC + MAGIC_FAUNA + MAGIC_FLORA + ALIEN_FAUNA + ALIEN_FLORA}


def _arch(key: str) -> dict:
    return _ARCH[key]


def likeness_of(sp: dict) -> str | None:
    """Plain words for what a species is (also for species saved before this was stored)."""
    if "likeness" in sp:
        return sp["likeness"]
    arch = _ARCH.get(sp["archetype"])
    if arch is None or arch["kind"] == "alien":
        return None
    return LIKENESS.get(arch["key"], arch["nouns"][0])


def _round_mass(m: float) -> float:
    if m < 0.01:
        return round(m, 4)
    if m < 1:
        return round(m, 2)
    if m < 100:
        return round(m, 1)
    return float(_sig(m))


def _pop_at(ph: list, year: int, default: float) -> float:
    if not ph:
        return default
    prev = ph[0]
    for p in ph:
        if p[0] > year:
            break
        prev = p
    return float(prev[1])


def _hearth_year(c, S) -> int:
    ys = [s.founded for s in S if s.founder_culture == c.id]
    return min(ys) if ys else 1


def _culture_resources(c) -> set:
    env = getattr(c, "environment", None) or {}
    return set((env.get("resources") or {}).keys())


def _extinction(sp, year, cells, u_col, hunt_p, pers_p, habitat_loss, hist, catch, collapse, introduced_on, arch) -> dict:
    out = {"year": int(year)}
    if collapse is not None and collapse.year <= year <= collapse.year + 25:
        out.update(cause="collapse", event=collapse.id)
        return out
    if sp["island"] and sp["landmass"] in introduced_on and year >= introduced_on[sp["landmass"]]:
        out["cause"] = "introduced"
        return out
    # the town whose growth cost it most, and who held that town at the time
    loss = Counter()
    for c in cells:
        if catch[c] >= 0:
            loss[int(catch[c])] += float(u_col[c])
    town = loss.most_common(1)[0][0] if loss else -1
    owner = hist.owner_at(town, year) if town >= 0 else -1
    if pers_p > max(hunt_p, habitat_loss):
        out.update(cause="persecuted", country=owner, settlement=town)
    elif hunt_p > habitat_loss:
        prized = ("fur", "ivory", "oil", "horn", "feathers", "pearls", "timber", "shell", "hide", "meat")
        use = next((u for u in prized if u in sp["uses_keys"]), (sp["uses_keys"] or ["sport"])[0])
        out.update(cause="hunted" if sp["kingdom"] == "animal" else "harvested", use=use, country=owner, settlement=town)
    else:
        out.update(cause="habitat", country=owner, settlement=town)
    return out


def _uses(species, pres, hist, econ) -> None:
    goods = econ.get("goods", {})
    for sp in species:
        arch = _arch(sp["archetype"])
        good = arch.get("resource")
        out = list(sp.pop("uses_keys", []))
        if good and good in goods:
            g = goods[good]
            sp["trade"] = {"good": good, "label": g["label"], "price": g["price"],
                           "producers": [int(p[0]) for p in g["producers"][:4]]}
        elif good:
            producers = sorted(((int(k), st["production"].get(good, 0)) for k, st in pres.countries.items()
                                if st["production"].get(good, 0)), key=lambda t: -t[1])[:4]
            if producers:
                sp["trade"] = {"good": good, "label": good.replace("_", " ").title(), "price": None,
                               "producers": [p for p, _ in producers]}
        sp["uses"] = out


def _named_places(species, S, catch, nbrs) -> None:
    by_concept: dict[str, list[dict]] = defaultdict(list)
    for sp in species:
        by_concept[sp["name_spec"]["concept"]].append(sp)
    for s in S:
        concepts = (s.name_spec or {}).get("concepts", [])
        for c in concepts:
            cands = by_concept.get(c)
            if not cands:
                continue
            near = [s.cell, *nbrs[s.cell]]
            best = None
            for sp in cands:
                if any(_contains(sp["range"], v) for v in near):
                    if best is None or sp["charisma"] > best["charisma"]:
                        best = sp
            if best is not None:
                best.setdefault("named_places", []).append(s.id)


def _contains(cells: np.ndarray, v: int) -> bool:
    i = int(np.searchsorted(cells, v))
    return i < len(cells) and int(cells[i]) == v


def _incidents(species, hist, S, landmass) -> None:
    in_range = lambda sp, cell: _contains(sp["range"], cell)
    beasts = [sp for sp in species if sp["kind"] == "magic" and sp["danger"] >= 3 and sp["landmass"] >= 0]
    locusts = [sp for sp in species if "locust" in sp["tags"]]
    rats = [sp for sp in species if "rat" in sp["tags"]]
    for ev in hist.events:
        loc = ev.location["id"] if ev.location and ev.location.get("kind") == "settlement" else -1
        if loc < 0:
            continue
        cell = S[loc].cell
        if ev.type == "beast_incursion" and beasts:
            cand = [sp for sp in beasts if in_range(sp, cell)] or [sp for sp in beasts if sp["landmass"] == landmass[cell]]
            if cand:
                sp = max(cand, key=lambda x: x["charisma"])
                sp.setdefault("incursions", []).append(ev.id)
        elif ev.type == "famine" and locusts:
            cand = [sp for sp in locusts if in_range(sp, cell)]
            if cand and len(cand[0].setdefault("famines", [])) < 4:
                cand[0]["famines"].append(ev.id)
        elif ev.type == "plague" and rats:
            cand = [sp for sp in rats if sp["landmass"] == landmass[cell]]
            if cand and len(cand[0].setdefault("plagues", [])) < 3:
                cand[0]["plagues"].append(ev.id)


def _sacred(species, hist, S, catch, cultures) -> None:
    tagged: dict[str, list[dict]] = defaultdict(list)
    for sp in species:
        if sp["status"] == "EX":
            continue
        for t in set(sp["tags"]) | {sp["archetype"]}:
            tagged[t].append(sp)
    already = Counter()
    for r in hist.religions:
        towns = [s for s in S if s.ruined is None and s.religion == r.id]
        if not towns:
            towns = [s for s in S if s.ruined is None and s.culture in set(r.cultures)]
        region = set(int(c) for c in np.where(np.isin(catch, [s.id for s in towns]))[0]) if towns else set()
        if not region:
            continue
        taken = set()
        for i, d in enumerate(r.deities):
            tags = SACRED.get(d["domain"], ())
            best, best_score = None, 0.0
            for t in tags:
                for sp in tagged.get(t, []):
                    if sp["id"] in taken:
                        continue
                    cur = sp["current"] if len(sp["current"]) else sp["range"]
                    overlap = len(region.intersection(int(c) for c in cur))
                    score = sp["charisma"] * min(1.0, overlap / max(6, 0.15 * len(region))) * 0.45 ** already[sp["id"]]
                    if score > best_score:
                        best, best_score = sp, score
            if best is not None and best_score > 0.15:
                best.setdefault("sacred", []).append({"religion": r.id, "deity": i})
                taken.add(best["id"])
                already[best["id"]] += 1


def _national(species, pres, terr) -> dict:
    national = {}
    by_country_cells = defaultdict(set)
    for c, t in enumerate(terr):
        if t >= 0:
            by_country_cells[int(t)].add(c)
    taken_animal, taken_plant = Counter(), Counter()
    for cid_s, st in sorted(pres.countries.items(), key=lambda kv: -kv[1]["area_km2"]):
        cid = int(cid_s)
        cells = by_country_cells.get(cid, set())
        if not cells:
            continue
        best = {"animal": (None, 0.0), "plant": (None, 0.0)}
        for sp in species:
            if sp["status"] in ("EX", "UNC") or sp["kind"] in ("introduced", "feral"):
                continue
            kingdom = "animal" if sp["kingdom"] == "animal" else "plant"
            if kingdom == "animal" and (sp["charisma"] < 1.2 or sp["cls"] in ("insect", "worm", "arachnid")):
                continue
            if kingdom == "plant" and (sp["charisma"] < 1.0 or sp.get("form") in ("moss", "fungus", "alga", "grass")):
                continue
            cur = sp["current"] if len(sp["current"]) else sp["range"]
            overlap = len(cells.intersection(int(c) for c in cur))
            if not overlap:
                continue
            score = sp["charisma"] * min(1.0, overlap / max(10, 0.25 * len(cells))) * (0.6 if sp["kind"] in ("domestic", "cultivated") else 1.0)
            score *= 0.75 ** (taken_animal if kingdom == "animal" else taken_plant)[sp["id"]]
            if score > best[kingdom][1]:
                best[kingdom] = (sp, score)
        entry = {}
        for kingdom, (sp, _) in best.items():
            if sp is not None:
                entry[kingdom] = sp["id"]
                sp.setdefault("national_of", []).append(cid)
                (taken_animal if kingdom == "animal" else taken_plant)[sp["id"]] += 1
        if entry:
            national[str(cid)] = entry
    return national


def _described(species, hist, rng) -> None:
    works = [e for e in hist.events if e.type == "work" and e.data.get("role") in ("scholar", "philosopher")]
    plant_works = [e for e in works if e.data.get("subject") == "plants"]
    if not works:
        return
    culture_of = {}
    for e in works:
        fid = next((p["id"] for p in e.participants if p["kind"] == "figure"), -1)
        if fid >= 0:
            culture_of[e.id] = (fid, hist.figures[fid].culture)
    for sp in species:
        if sp["kind"] in ("domestic", "cultivated", "introduced") or rng.random() > 0.4:
            continue
        pool = plant_works if sp["kingdom"] != "animal" and plant_works else works
        local = [e for e in pool if e.id in culture_of and culture_of[e.id][1] in sp["name_spec"].get("cultures", [])]
        choice = rng.choice(local or pool)
        if choice.id not in culture_of:
            continue
        fid, _ = culture_of[choice.id]
        sp["described"] = {"figure": fid, "event": choice.id, "year": choice.year}
        if rng.random() < 0.45:
            sp["name_spec"]["epithet_person"] = fid


def _place_features(species, geo) -> None:
    """The feature a species is commonly named after: its landmass, mountain range or sea."""
    ranges = [f for f in geo.features if f.kind == "mountain_range" and f.cells]
    seas = [f for f in geo.features if f.kind in ("sea", "ocean", "gulf") and f.cells]
    for sp in species:
        cells = set(int(c) for c in sp["range"])
        feat = sp["landmass"]
        if "alpine" in sp["habitats"][:1] and ranges:
            best = max(ranges, key=lambda f: len(cells.intersection(f.cells)))
            if cells.intersection(best.cells):
                feat = best.id
        if sp["landmass"] < 0 and seas:
            best = max(seas, key=lambda f: len(cells.intersection(f.cells)))
            feat = best.id if cells.intersection(best.cells) else -1
        sp["name_spec"]["place"] = int(feat)
