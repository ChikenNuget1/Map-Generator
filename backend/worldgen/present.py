"""Present stage: the snapshot derived from geography and history.

Nothing here is invented independently. Territories come from settlement control,
populations from settlements and fertile land, economies from resources inside
borders, relations from the historical ledger plus structural factors, and
infrastructure from settlement positions and terrain. Every relation keeps its
reasons with references to the events and entities behind them.
"""
from __future__ import annotations

import heapq
import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field

import numpy as np

from .config import WorldConfig
from .culture.cultures import Cultures
from .geography import Geography
from .graph import astar
from .history import History
from .model import ref
from .economy import build_economy
from .present_phase2 import build_factions, build_provinces, output_histories, road_history
from .movement import REACH, build_costs, reach_bonus, reach_costs, weighted_catchments
from .territory import map_colours, tidy_territory
from .resources import RESOURCES, Resources
from .road_links import VERSION as ROAD_LINKS, link_country_roads, link_island_lanes
from .rng import Rng
from .settings import GOVERNMENTS, TECH, get_setting

INF = float("inf")
ESSENTIAL = ("timber", "iron", "salt", "stone")
LUXURY = ("wine", "spices", "silk", "furs", "dyes", "gems", "gold", "silver", "marble")
LEDGER_FACTORS = {"war": "past_wars", "territorial_loss": "lost_territory", "secession": "separation",
                  "independence": "separation", "alliance": "past_alliance", "trade_pact": "past_trade",
                  "dynastic_tie": "past_marriage", "broken_alliance": "betrayal"}
STRATEGIC_BY_TECH = {"industrial": ("coal", "iron"), "modern": ("oil", "coal", "rare_earths", "uranium"),
                     "future": ("rare_earths", "exotic_crystals", "helium_ice"), "post_collapse": ("salvage", "oil")}


@dataclass
class Present:
    catchment: np.ndarray
    territory: np.ndarray
    countries: dict
    settlements: dict
    relations: list
    disputes: list
    tensions: list
    roads: list
    sea_lanes: list
    trade_routes: list
    extra_resources: dict = field(default_factory=dict)
    world: dict = field(default_factory=dict)
    province_of: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int64))
    provinces: list = field(default_factory=list)
    factions: list = field(default_factory=list)
    economy: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        return {"catchment": self.catchment.astype(int).tolist(), "territory": self.territory.astype(int).tolist(),
                "countries": self.countries, "settlements": self.settlements, "relations": self.relations,
                "disputes": self.disputes, "tensions": self.tensions, "roads": self.roads,
                "sea_lanes": self.sea_lanes, "trade_routes": self.trade_routes,
                "extra_resources": self.extra_resources, "world": self.world,
                "province_of": self.province_of.astype(int).tolist(), "provinces": self.provinces,
                "factions": self.factions, "economy": self.economy}

    @classmethod
    def from_json(cls, d: dict) -> "Present":
        return cls(catchment=np.array(d["catchment"]), territory=np.array(d["territory"]),
                   countries=d["countries"], settlements=d["settlements"], relations=d["relations"],
                   disputes=d["disputes"], tensions=d["tensions"], roads=d["roads"], sea_lanes=d["sea_lanes"],
                   trade_routes=d["trade_routes"], extra_resources=d.get("extra_resources", {}),
                   world=d.get("world", {}), province_of=np.array(d.get("province_of", []), dtype=np.int64),
                   provinces=d.get("provinces", []), factions=d.get("factions", []), economy=d.get("economy", {}))


def _age(year: int | None, born: int) -> int | None:
    return None if year is None else year - born


def generate_present(cfg: WorldConfig, geo: Geography, res: Resources, cul: Cultures, hist: History) -> Present:
    rng = Rng(cfg.stage_seed("present"))
    setting = get_setting(cfg.setting)
    T = hist.present_year
    era = setting.era_at(T, T)
    tech = TECH[era.tech]
    mesh = geo.mesh
    n = mesh.n
    land = geo.water == 0
    costs, _, cc = build_costs(geo)
    S = hist.settlements
    C = hist.countries
    alive_s = [s for s in S if s.ruined is None]
    owner = {s.id: s.owners[-1][0] for s in S}
    alive_c = [c for c in C if c.ended is None]
    alive_ids = {c.id for c in alive_c}

    # ------------------------------------------------------------ territory
    sources = [(s.cell, s.id, reach_bonus(s.population)) for s in alive_s]
    catch, _ = weighted_catchments(reach_costs(geo, costs), n, sources, REACH[era.tech])
    catch = np.where(land, catch, -1)
    territory = np.array([owner[int(s)] if s >= 0 and owner[int(s)] in alive_ids else -1 for s in catch])
    # claim enclosed wilderness, smooth spikes, return cut-off scraps (settlements never change hands here)
    capitals = {c.id: S[c.capitals[-1][0]].cell for c in alive_c}
    territory, tidy_report = tidy_territory(mesh.neighbors, land, territory, {s.cell for s in alive_s},
                                            capitals=capitals, landmass=geo.landmass)

    # derived resources from ruins (post-collapse salvage)
    extra: dict[int, list[str]] = {}
    if "scrap" in setting.resources:
        for s in S:
            if s.ruined is not None:
                extra.setdefault(s.cell, []).extend(["scrap", "salvage"] if s.pop_history and max(p for _, p in s.pop_history) > 20000 else ["scrap"])

    def cell_res(c: int) -> list[str]:
        return res.cell_resources.get(int(c), []) + extra.get(int(c), [])

    rural_mult = era.pop_mult ** 0.55
    rural = np.where(land, res.fertility * setting.rural_density * mesh.area * rural_mult, 0.0)
    rural = np.where(catch >= 0, rural, rural * 0.12)

    # ------------------------------------------------------------ settlements
    tiers = [t for t, _ in setting.tiers]
    sett_stats: dict[str, dict] = {}
    capital_of = {c.capitals[-1][0]: c.id for c in alive_c}
    hinterland: dict[int, list[int]] = defaultdict(list)
    for cell in np.where(catch >= 0)[0]:
        hinterland[int(catch[cell])].append(int(cell))
    for s in S:
        st: dict = {"tier": "ruins" if s.ruined is not None else setting.settlement_tier(s.population)}
        if s.ruined is None:
            near: Counter = Counter()
            for c in hinterland.get(s.id, [])[:40]:
                near.update(cell_res(c))
            st["resources"] = [r for r, _ in near.most_common(5)]
            st["port"] = bool(geo.coast[s.cell] and ("harbour" in s.factors or tiers.index(st["tier"]) >= 2))
            st["capital_of"] = capital_of.get(s.id, -1)
            st["hinterland_cells"] = len(hinterland.get(s.id, []))
            st["owners_count"] = len({o[0] for o in s.owners if o[0] >= 0})
            hist_pts = [p for y, p in s.pop_history if y <= T - 100]
            st["growth_100y"] = round((s.population / hist_pts[-1] - 1.0), 2) if hist_pts and hist_pts[-1] > 0 else None
        sett_stats[str(s.id)] = st

    # ------------------------------------------------------------ infrastructure
    roads = _build_roads(geo, alive_s, sett_stats, cc, tiers, rng)
    # every country's towns on a landmass joined by its own roads; its islands joined by sea
    nation_of = {s.id: owner[s.id] for s in alive_s if owner[s.id] in alive_ids}
    major_town = {s.id: (tiers.index(sett_stats[str(s.id)]["tier"]) if sett_stats[str(s.id)]["tier"] in tiers else 0) >= 2
                  for s in alive_s}
    roads += link_country_roads(geo, roads, alive_s, nation_of, territory, cc, major_town)
    sea_lanes = _build_sea_lanes(geo, alive_s, sett_stats)
    sea_lanes += link_island_lanes(geo, sea_lanes, alive_s, nation_of, {c.id: c.capitals[-1][0] for c in alive_c if c.capitals})

    # ------------------------------------------------------------ countries
    land_nb: dict[int, set[int]] = defaultdict(set)
    e = mesh.edges
    ta, tb = territory[e[:, 0]], territory[e[:, 1]]
    for a, b in zip(ta.tolist(), tb.tolist()):
        if a >= 0 and b >= 0 and a != b:
            land_nb[a].add(b)
            land_nb[b].add(a)
    sea_nb: dict[int, set[int]] = defaultdict(set)
    for lane in sea_lanes:
        a, b = owner[lane["from"]], owner[lane["to"]]
        if a in alive_ids and b in alive_ids and a != b:
            sea_nb[a].add(b)
            sea_nb[b].add(a)

    active_war_events = [hist.events[w] for w in hist.active_wars]
    at_war_pairs = set()
    for w in active_war_events:
        for a in w.data.get("attackers", []):
            for d in w.data.get("defenders", []):
                at_war_pairs.add((min(a, d), max(a, d)))

    stats: dict[int, dict] = {}
    world_pop = 0.0
    for c in alive_c:
        cells = np.where(territory == c.id)[0]
        mine = [s for s in alive_s if owner[s.id] == c.id]
        urban = sum(s.population for s in mine)
        rural_pop = float(rural[cells].sum())
        pop = urban + rural_pop
        world_pop += pop
        prod: Counter = Counter()
        for cell in cells:
            prod.update(cell_res(cell))
        biomes = Counter(int(b) for b in geo.biome[cells])
        coastal = int(geo.coast[cells].sum())
        ruler = hist.figures[c.rulers[-1][0]]
        culture_pop: Counter = Counter()
        religion_pop: Counter = Counter()
        for s in mine:
            culture_pop[s.culture] += s.population
            religion_pop[s.religion] += s.population
        for cell in cells:
            sid = int(catch[cell])
            if sid >= 0:
                culture_pop[S[sid].culture] += rural[cell]
                religion_pop[S[sid].religion] += rural[cell]
        total_cp = sum(culture_pop.values()) or 1.0
        total_rp = sum(religion_pop.values()) or 1.0
        stats[c.id] = {
            "cells": int(len(cells)), "area_km2": round(float(mesh.area[cells].sum())),
            "urban_population": round(urban), "rural_population": round(rural_pop), "population": round(pop),
            "settlements": [s.id for s in sorted(mine, key=lambda s: -s.population)],
            "capital": c.capitals[-1][0], "government": c.governments[-1][0],
            "government_since": c.governments[-1][1], "head_of_state": ruler.id,
            "head_of_state_age": T - ruler.born, "head_since": c.rulers[-1][1], "dynasty": ruler.dynasty,
            "state_religion": c.religions[-1][0],
            "biomes": [[k, round(v / max(1, len(cells)), 3)] for k, v in biomes.most_common(5)],
            "coastal_cells": coastal, "landlocked": coastal == 0,
            "land_neighbors": sorted(land_nb.get(c.id, set())), "sea_neighbors": sorted(sea_nb.get(c.id, set()) - land_nb.get(c.id, set())),
            "cultures": [[k, round(v / total_cp, 3)] for k, v in culture_pop.most_common(5)],
            "religions": [[k, round(v / total_rp, 3)] for k, v in religion_pop.most_common(4)],
            "production": dict(prod.most_common()),
            "features": _country_features(geo, cells),
            "density": round(pop / max(1.0, float(mesh.area[cells].sum())), 1),
        }

    # display colours: neighbours on today's map must be told apart at a glance
    shown = map_colours({cid: C[cid].colour for cid in stats}, land_nb, sea_nb,
                        {cid: st["area_km2"] for cid, st in stats.items()})
    for cid, st in stats.items():
        st["map_colour"] = shown[cid]

    # ------------------------------------------------------------ economy
    world_prod: Counter = Counter()
    for st in stats.values():
        world_prod.update(st["production"])
    food_keys = ("grain", "rice", "livestock", "fish")
    world_food = sum(world_prod[k] for k in food_keys) or 1
    strategic = STRATEGIC_BY_TECH.get(era.tech, ())
    for cid, st in stats.items():
        share_pop = st["population"] / max(1.0, world_pop)
        exports, imports = [], []
        for g, q in st["production"].items():
            ratio = q / max(1, world_prod[g])
            if q >= 2 and ratio > 1.4 * share_pop:
                exports.append((ratio / max(share_pop, 1e-6) * RESOURCES[g][2], g))
        food = sum(st["production"].get(k, 0) for k in food_keys)
        if food / world_food < 0.55 * share_pop:
            imports.append((3.0, "grain"))
        for g in ESSENTIAL + strategic:
            if world_prod[g] > 0 and st["production"].get(g, 0) / world_prod[g] < 0.4 * share_pop:
                imports.append((2.0 if g in strategic else 1.5, g))
        for g in LUXURY:
            if world_prod[g] > 0 and st["production"].get(g, 0) == 0 and st["urban_population"] > 0:
                imports.append((0.8 * RESOURCES[g][2], g))
        st["exports"] = [g for _, g in sorted(exports, reverse=True)[:5]]
        st["imports"] = [g for _, g in sorted(imports, reverse=True) if g not in st["exports"]][:5]
        industries: Counter = Counter()
        for g, q in st["production"].items():
            industries[RESOURCES[g][3]] += q * RESOURCES[g][2]
        ports = [s for s in st["settlements"] if sett_stats[str(s)].get("port")]
        if ports:
            industries["shipbuilding"] += 3 * len(ports)
            industries["maritime trade"] += 4 * len(ports)
        if era.tech in ("industrial", "modern", "future") and str(cid) in hist.industrial:
            industries["manufacturing"] += 25
            if "coal" in st["production"] and "iron" in st["production"]:
                industries["steelworks"] += 20
        if era.tech in ("modern", "future"):
            industries["services and finance"] += 30
            industries["technology"] += 15 if era.tech == "modern" else 30
        if era.tech in ("medieval", "early_modern", "ancient"):
            industries["crafts and guild trades"] += 8
        st["industries"] = [k for k, _ in industries.most_common(6)]
        st["ports"] = ports

    # ------------------------------------------------------------ relations
    def decayed(year: int, delta: float) -> float:
        return delta * math.exp(-(T - year) / 70.0)

    pair_ledger: dict[tuple[int, int], list] = defaultdict(list)
    for a, b, year, delta, eid, factor in hist.ledger:
        if a in alive_ids and b in alive_ids:
            pair_ledger[(a, b)].append((year, delta, eid, factor))
    alliances = {(x["a"], x["b"]): x for x in hist.alliances}
    pacts = {(x["a"], x["b"]): x for x in hist.pacts}
    ties = {(x["a"], x["b"]): x for x in hist.ties}
    contact: set[tuple[int, int]] = set()
    for a, nbs in list(land_nb.items()) + list(sea_nb.items()):
        for b in nbs:
            contact.add((min(a, b), max(a, b)))
    contact |= {k for k, v in pair_ledger.items() if any(T - y < 150 for y, *_ in v)}
    contact |= set(alliances) | set(pacts) | at_war_pairs
    claims_by: dict[tuple[int, int], list] = defaultdict(list)
    for c in alive_c:
        for cl in c.claims:
            holder = owner[cl["settlement"]]
            if holder in alive_ids:
                claims_by[(c.id, holder)].append(cl)

    relations: dict[tuple[int, int], dict] = {}
    for key in sorted(contact):
        a, b = key
        if a not in stats or b not in stats:
            continue
        reasons = []
        carry: dict[str, float] = {}
        groups: dict[str, list] = defaultdict(list)
        for year, delta, eid, factor in pair_ledger.get(key, []):
            groups[factor].append((year, delta, eid))
        for factor, items in groups.items():
            w = sum(decayed(y, d) for y, d, _ in items)
            name = LEDGER_FACTORS.get(factor, factor)
            # history behind a still-active agreement is folded into that agreement's weight
            if (factor == "alliance" and key in alliances) or (factor == "trade_pact" and key in pacts)                     or (factor == "dynastic_tie" and key in ties):
                carry[factor] = carry.get(factor, 0.0) + w
                continue
            if abs(w) >= 2:
                reasons.append({"factor": name, "weight": round(w, 1),
                                "events": [eid for _, _, eid in sorted(items)[-3:]]})
        ca, cb = C[a], C[b]
        if ca.culture == cb.culture:
            reasons.append({"factor": "shared_culture", "weight": 10.0, "culture": ca.culture})
        ra, rb = ca.religions[-1][0], cb.religions[-1][0]
        rel_a, rel_b = hist.religions[ra], hist.religions[rb]
        if ra == rb:
            reasons.append({"factor": "shared_religion", "weight": 10.0, "religion": ra})
        elif rel_a.parent == rb or rel_b.parent == ra:
            reasons.append({"factor": "sectarian_rivalry", "weight": -15.0, "religions": [ra, rb]})
        elif rel_a.kind == "organised" and rel_b.kind == "organised":
            reasons.append({"factor": "religious_difference", "weight": -8.0, "religions": [ra, rb]})
        for x, y in ((a, b), (b, a)):
            cls = claims_by.get((x, y), [])
            if cls:
                reasons.append({"factor": "territorial_claim", "weight": -min(36.0, 12.0 * len(cls)), "claimant": x,
                                "holder": y, "settlements": [cl["settlement"] for cl in cls][:6],
                                "events": sorted({cl["event"] for cl in cls})[:3]})
        if key in alliances:
            reasons.append({"factor": "alliance", "weight": round(35.0 + carry.get("alliance", 0.0), 1), "events": [alliances[key]["event"]],
                            "against": alliances[key].get("against", -1)})
        if key in pacts:
            reasons.append({"factor": "trade_pact", "weight": round(12.0 + carry.get("trade_pact", 0.0), 1), "events": [pacts[key]["event"]]})
        if key in ties:
            reasons.append({"factor": "dynastic_tie", "weight": round(8.0 + carry.get("dynastic_tie", 0.0), 1), "events": [ties[key]["event"]]})
        pa, pb = stats[a]["population"], stats[b]["population"]
        if (b in land_nb.get(a, set())) and max(pa, pb) > 3 * min(pa, pb):
            reasons.append({"factor": "power_imbalance", "weight": -5.0, "stronger": a if pa > pb else b})
        relations[key] = {"a": a, "b": b, "reasons": reasons, "land_border": b in land_nb.get(a, set())}

    # ------------------------------------------------------------ trade
    def base_score(key):
        return sum(r["weight"] for r in relations[key]["reasons"]) if key in relations else 0.0

    trade_links: list[dict] = []
    for cid, st in sorted(stats.items()):
        st["partners"] = []
    cap_pt = {cid: mesh.points[S[st["capital"]].cell] for cid, st in stats.items()}
    for imp, st in sorted(stats.items()):
        for g in st["imports"]:
            exporters = [x for x, sx in stats.items() if x != imp and g in sx["exports"]]
            if g == "grain":
                exporters = [x for x, sx in stats.items() if x != imp and any(k in sx["exports"] for k in food_keys)]
            options = []
            for x in exporters:
                key = (min(x, imp), max(x, imp))
                if key in at_war_pairs or base_score(key) < -30:
                    continue
                connected = x in land_nb.get(imp, set()) or x in sea_nb.get(imp, set())
                d = math.dist(cap_pt[x], cap_pt[imp]) / mesh.spacing
                options.append((d * (0.6 if connected else 1.0) - base_score(key) * 0.2, x))
            if options:
                _, x = min(options)
                trade_links.append({"exporter": x, "importer": imp, "good": g})
    by_pair: dict[tuple[int, int], list[str]] = defaultdict(list)
    for t in trade_links:
        by_pair[(t["exporter"], t["importer"])].append(t["good"])
    for (x, imp), goods in sorted(by_pair.items()):
        stats[imp]["partners"].append({"country": x, "imports": goods})
        stats[x]["partners"].append({"country": imp, "exports": goods})
        key = (min(x, imp), max(x, imp))
        if key not in relations:
            relations[key] = {"a": key[0], "b": key[1], "reasons": [], "land_border": False}
        existing = next((r for r in relations[key]["reasons"] if r["factor"] == "trade"), None)
        if existing:
            existing["weight"] += 5.0 * len(goods)
            existing["goods"] = sorted(set(existing["goods"]) | set(goods))
            existing["exporter"] = -1          # goods flow both ways
        else:
            relations[key]["reasons"].append({"factor": "trade", "weight": 5.0 * len(goods), "goods": goods,
                                              "exporter": x, "importer": imp})

    # common enemies
    first_pass = {k: sum(r["weight"] for r in v["reasons"]) for k, v in relations.items()}
    for key, rel in relations.items():
        a, b = key
        enemies_a = {(k[0] if k[1] == a else k[1]) for k, s in first_pass.items() if a in k and s < -30}
        enemies_b = {(k[0] if k[1] == b else k[1]) for k, s in first_pass.items() if b in k and s < -30}
        common = sorted((enemies_a & enemies_b) - {a, b})
        if common:
            rel["reasons"].append({"factor": "common_enemy", "weight": 8.0, "countries": common[:3]})
    rel_list = []
    for key in sorted(relations):
        rel = relations[key]
        score = sum(r["weight"] for r in rel["reasons"])
        if key in at_war_pairs:
            war = next((w.id for w in active_war_events if key[0] in w.data.get("attackers", []) + w.data.get("defenders", [])
                        and key[1] in w.data.get("attackers", []) + w.data.get("defenders", [])), -1)
            rel["reasons"].insert(0, {"factor": "at_war", "weight": -100.0, "events": [war]})
            score -= 100
            stance = "war"
        elif key in alliances and score > 10:
            stance = "allied"
        elif score >= 30:
            stance = "friendly"
        elif score >= 10:
            stance = "cordial"
        elif score > -10:
            stance = "neutral"
        elif score > -30:
            stance = "tense"
        else:
            stance = "hostile"
        rel["reasons"].sort(key=lambda r: -abs(r["weight"]))
        rel.update({"score": round(score, 1), "stance": stance})
        rel_list.append(rel)
    hostile = defaultdict(int)
    for r in rel_list:
        if r["stance"] in ("hostile", "war"):
            hostile[r["a"]] += 1
            hostile[r["b"]] += 1

    # ------------------------------------------------------------ military & stability
    events_by_country: dict[int, list] = defaultdict(list)
    for ev in hist.events:
        for p in ev.participants:
            if p["kind"] == "country":
                events_by_country[p["id"]].append(ev)
    max_strength = 1.0
    for cid, st in stats.items():
        gov = GOVERNMENTS[st["government"]]
        at_war = any(cid in k for k in at_war_pairs)
        threat = 1.6 if at_war else (1.25 if hostile[cid] else 1.0)
        personnel = st["population"] * tech["mobilisation"] * gov["military"] * threat
        industrial = str(cid) in hist.industrial
        strength = personnel * (tech["productivity"] ** 0.5) * (1.3 if industrial else 1.0)
        max_strength = max(max_strength, strength)
        wars = [ev for ev in events_by_country[cid] if ev.type == "war" and T - ev.year <= 200]
        record = Counter()
        for w in wars:
            out = w.data.get("outcome") or {}
            if w.data.get("ongoing"):
                record["ongoing"] += 1
            elif out.get("winner") == cid:
                record["won"] += 1
            elif out.get("loser") == cid or (out.get("type") == "annexation" and out.get("winner") != cid):
                record["lost"] += 1
            else:
                record["inconclusive"] += 1
        forts = [l.id for s in st["settlements"] for l in (hist.landmarks[i] for i in S[s].landmarks)
                 if l.type in ("fortress", "walls") and l.status == "standing"]
        composition = list(tech["military"]) + list(setting.extra_military if era.tech not in ("modern", "future", "post_collapse") else [])
        st["military"] = {
            "personnel": int(personnel), "strength_raw": strength, "navy": tech["navy"] if st["ports"] else None,
            "naval_ports": len(st["ports"]), "composition": composition, "fortifications": forts,
            "recent_wars": [w.id for w in sorted(wars, key=lambda w: -w.year)[:8]], "record": dict(record),
            "at_war": at_war,
        }
        recent = [ev for ev in events_by_country[cid] if T - ev.year <= 50]
        unrest = sum(1 for ev in recent if ev.type in ("revolt", "civil_war", "revolution", "coup", "secession",
                                                      "independence"))
        crisis = sum(1 for ev in recent if ev.type in ("plague", "famine") and T - ev.year <= 15)
        minority = 1.0 - (st["cultures"][0][1] if st["cultures"] and st["cultures"][0][0] == C[cid].culture else 0.0)
        stability = 72 - 7 * unrest - 12 * at_war - 25 * minority - 6 * crisis + (8 if T - st["government_since"] > 100 else 0)
        stability = int(max(5, min(95, stability)))
        st["stability"] = stability
        st["stability_label"] = ("stable" if stability >= 70 else "steady" if stability >= 50
                                 else "fragile" if stability >= 30 else "volatile")
        output = (st["urban_population"] * 2.2 + st["rural_population"]) * tech["productivity"]
        output *= 1.0 + 0.05 * len([g for g in st["production"] if RESOURCES[g][2] >= 1.5])
        output *= 1.0 + 0.06 * len(st["partners"])
        output *= 0.8 + 0.4 * stability / 100
        st["gdp"] = round(output * 120)
        st["gdp_per_capita"] = round(st["gdp"] / max(1, st["population"]), 1)
    for st in stats.values():
        st["military"]["strength_index"] = round(100 * st["military"].pop("strength_raw") / max_strength)

    # ------------------------------------------------------------ disputes & tensions
    disputes = []
    for (claimant, holder), cls in sorted(claims_by.items()):
        disputes.append({"claimant": claimant, "holder": holder, "settlements": [c["settlement"] for c in cls],
                         "since": min(c["since"] for c in cls), "events": sorted({c["event"] for c in cls})})
    tensions = _tensions(hist, stats, rel_list, disputes, active_war_events, T, owner, S)

    # trade routes over roads and sea lanes
    trade_routes = _trade_routes(geo, by_pair, stats, roads, sea_lanes, S, owner, res, extra)
    route_count = Counter()
    for r in trade_routes:
        for sid in r["via"]:
            route_count[sid] += 1
    for s in alive_s:
        sett_stats[str(s.id)]["trade_routes"] = route_count.get(s.id, 0)
        sett_stats[str(s.id)]["roles"] = _roles(s, sett_stats[str(s.id)], hist, tiers, stats, owner)
        sett_stats[str(s.id)]["industries"] = _settlement_industries(s, sett_stats[str(s.id)], era.tech, owner, hist)

    # phase 2: provinces, road history, output over time, factions
    province_of, provinces = build_provinces(geo, hist, stats, territory, catch, rural, costs, T)
    road_history(roads, hist, setting, rng.child("roads"), T)
    output_histories(hist, stats, setting, T)
    factions = build_factions(hist, stats, rel_list, disputes, provinces, era, T, rng.child("factions"))
    economy = build_economy(hist, stats, sett_stats, provinces, rel_list, trade_routes, geo, era, setting, T,
                            rng.child("economy"))

    world = {
        "population": round(world_pop), "countries": len(alive_c),
        "settlements": len(alive_s), "ruins": len(S) - len(alive_s), "present_year": T,
        "era": era.label, "tech": era.tech, "tech_label": tech["label"],
        "vocabulary": {"road": tech["road"], "major_road": tech["major_road"], "navy": tech["navy"]},
        "unclaimed_land_share": round(float(np.mean(territory[land] < 0)), 3) if land.any() else 0.0,
        "border_tidy": tidy_report,
        "road_links": ROAD_LINKS,
    }
    return Present(catchment=catch, territory=territory, countries={str(k): v for k, v in stats.items()},
                   settlements=sett_stats, relations=rel_list, disputes=disputes, tensions=tensions, roads=roads,
                   sea_lanes=sea_lanes, trade_routes=trade_routes,
                   extra_resources={str(k): v for k, v in extra.items()}, world=world,
                   province_of=province_of, provinces=provinces, factions=factions, economy=economy)


def _country_features(geo: Geography, cells: np.ndarray) -> dict:
    cellset = set(int(c) for c in cells)
    out: dict[str, list] = defaultdict(list)
    for f in geo.features:
        if f.kind in ("river", "mountain_range", "lake", "salt_flat"):
            inside = sum(1 for c in f.cells if c in cellset)
            if inside and inside / len(f.cells) >= 0.2:
                out[f.kind].append(f.id)
        elif f.kind in ("sea", "ocean", "gulf"):
            pass
    # coasts: which seas border the territory
    seas = Counter()
    for c in cellset:
        if geo.coast[c]:
            for nb in geo.mesh.neighbors[c]:
                if geo.sea_region[nb] >= 0:
                    seas[int(geo.sea_region[nb])] += 1
    out["seas"] = [s for s, _ in seas.most_common(3)]
    lm = Counter(int(geo.landmass[c]) for c in cellset)
    out["landmasses"] = [k for k, _ in lm.most_common(3)]
    return dict(out)


def _build_roads(geo: Geography, alive_s, sett_stats, cc: np.ndarray, tiers, rng: Rng) -> list[dict]:
    from scipy.spatial import Delaunay

    if len(alive_s) < 3:
        return []
    mesh = geo.mesh
    pts = np.array([mesh.points[s.cell] for s in alive_s])
    land = geo.water == 0
    try:
        tri = Delaunay(pts)
    except Exception:  # degenerate layouts
        return []
    cand: set[tuple[int, int]] = set()
    for simplex in tri.simplices:
        for i in range(3):
            a, b = sorted((int(simplex[i]), int(simplex[(i + 1) % 3])))
            cand.add((a, b))
    edges = []
    max_len = mesh.spacing * 6.5
    for a, b in sorted(cand):
        sa, sb = alive_s[a], alive_s[b]
        if geo.landmass[sa.cell] != geo.landmass[sb.cell]:
            continue
        length = math.dist(pts[a], pts[b])
        if length > max_len:
            continue
        edges.append((length, a, b))
    # minimum spanning forest + short extra links
    parent = list(range(len(alive_s)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    chosen = []
    for length, a, b in sorted(edges):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
            chosen.append((a, b))
        elif length < mesh.spacing * 3.2 and rng.random() < 0.45:
            chosen.append((a, b))

    def rank(s):
        return tiers.index(sett_stats[str(s.id)]["tier"]) if sett_stats[str(s.id)]["tier"] in tiers else 0

    chosen.sort(key=lambda ab: -(alive_s[ab[0]].population * alive_s[ab[1]].population))
    has_road = np.zeros(mesh.n, dtype=bool)
    sp = mesh.spacing
    min_cc = float(cc[land].min()) if land.any() else 1.0

    def step(a, b):
        if not land[b]:
            return INF
        w = math.dist(mesh.points[a], mesh.points[b]) / sp * (cc[a] + cc[b]) / 2
        return w * (0.45 if has_road[a] and has_road[b] else 1.0)

    roads = []
    for a, b in chosen:
        sa, sb = alive_s[a], alive_s[b]
        path = astar(mesh.neighbors, mesh.points, sa.cell, sb.cell, step, 0.45 * min_cc / sp, max_expansions=6000)
        if not path:
            continue
        has_road[path] = True
        major = rank(sa) >= 2 and rank(sb) >= 2
        roads.append({"from": sa.id, "to": sb.id, "class": "major" if major else "minor", "cells": [int(c) for c in path]})
    return roads


def _build_sea_lanes(geo: Geography, alive_s, sett_stats) -> list[dict]:
    mesh = geo.mesh
    ocean = geo.water == 1
    ports = [s for s in alive_s if sett_stats[str(s.id)].get("port")]
    port_at: dict[int, list[int]] = defaultdict(list)
    for s in ports:
        for nb in mesh.neighbors[s.cell]:
            if ocean[nb]:
                port_at[nb].append(s.id)
    lanes: dict[tuple[int, int], list[int]] = {}
    limit = 30.0
    sp = mesh.spacing
    for s in ports:
        starts = [nb for nb in mesh.neighbors[s.cell] if ocean[nb]]
        dist = {c: 0.0 for c in starts}
        prev: dict[int, int] = {}
        heap = [(0.0, c) for c in starts]
        heapq.heapify(heap)
        found: list[tuple[float, int, int]] = []
        seen_ports = set()
        while heap and len(found) < 3:
            d, c = heapq.heappop(heap)
            if d > dist.get(c, INF) or d > limit:
                continue
            for other in port_at.get(c, []):
                if other != s.id and other not in seen_ports:
                    seen_ports.add(other)
                    found.append((d, other, c))
            for nb in mesh.neighbors[c]:
                if ocean[nb]:
                    nd = d + math.dist(mesh.points[c], mesh.points[nb]) / sp * (1.2 if geo.elevation[nb] < -0.45 else 1.0)
                    if nd < dist.get(nb, INF):
                        dist[nb] = nd
                        prev[nb] = c
                        heapq.heappush(heap, (nd, nb))
        for d, other, end in found[:2 if sett_stats[str(s.id)]["tier"] not in ("city", "great city", "major city", "metropolis") else 3]:
            key = (min(s.id, other), max(s.id, other))
            if key in lanes:
                continue
            path = [end]
            while path[-1] in prev:
                path.append(prev[path[-1]])
            path.reverse()
            if path[0] not in starts:
                continue
            cells = [s.cell] + path + [next(p.cell for p in ports if p.id == other)]
            lanes[key] = cells if key[0] == s.id else cells[::-1]
    return [{"from": a, "to": b, "cells": [int(c) for c in cells]} for (a, b), cells in sorted(lanes.items())]


def _trade_routes(geo, by_pair, stats, roads, sea_lanes, S, owner, res, extra) -> list[dict]:
    graph: dict[int, list[tuple[int, float, str, int]]] = defaultdict(list)
    for i, r in enumerate(roads):
        w = len(r["cells"]) * (0.7 if r["class"] == "major" else 1.0)
        graph[r["from"]].append((r["to"], w, "road", i))
        graph[r["to"]].append((r["from"], w, "road", i))
    for i, lane in enumerate(sea_lanes):
        w = len(lane["cells"]) * 0.55 + 2.0
        graph[lane["from"]].append((lane["to"], w, "sea", i))
        graph[lane["to"]].append((lane["from"], w, "sea", i))

    def best_source(cid: int, goods: list[str]) -> int:
        settlements = stats[cid]["settlements"]
        best, best_v = stats[cid]["capital"], -1.0
        for sid in settlements[:12]:
            cell = S[sid].cell
            cells = [cell] + list(geo.mesh.neighbors[cell])
            v = sum(1 for c in cells for r in res.cell_resources.get(int(c), []) + extra.get(int(c), []) if r in goods)
            v += S[sid].population / 1e7
            if v > best_v:
                best, best_v = sid, v
        return best

    routes = []
    for (x, imp), goods in sorted(by_pair.items()):
        src = best_source(x, goods)
        dst = stats[imp]["capital"]
        ports = stats[imp].get("ports") or []
        dist = {src: 0.0}
        prev: dict[int, tuple[int, str, int]] = {}
        heap = [(0.0, src)]
        while heap:
            d, u = heapq.heappop(heap)
            if u == dst:
                break
            if d > dist.get(u, INF):
                continue
            for v, w, kind, idx in graph.get(u, []):
                nd = d + w
                if nd < dist.get(v, INF):
                    dist[v] = nd
                    prev[v] = (u, kind, idx)
                    heapq.heappush(heap, (nd, v))
        if dst not in dist and ports:
            dst = min(ports, key=lambda p: dist.get(p, INF))
        if dst not in dist:
            continue
        via, segments = [dst], []
        cur = dst
        while cur != src:
            u, kind, idx = prev[cur]
            cells = roads[idx]["cells"] if kind == "road" else sea_lanes[idx]["cells"]
            segments.append({"kind": kind, "cells": cells})
            via.append(u)
            cur = u
        via.reverse()
        segments.reverse()
        countries = sorted({owner[s] for s in via if owner[s] >= 0})
        routes.append({"id": len(routes), "exporter": x, "importer": imp, "from": src, "to": dst, "goods": goods,
                       "via": via, "segments": segments, "countries": countries})
    return routes


def _roles(s, st, hist: History, tiers, stats, owner) -> list[str]:
    roles = []
    if st.get("capital_of", -1) >= 0:
        roles.append("capital")
    if st.get("port"):
        roles.append("port")
    if st.get("trade_routes", 0) >= 3:
        roles.append("trade hub")
    lm_types = {hist.landmarks[l].type for l in s.landmarks if hist.landmarks[l].status == "standing"}
    if lm_types & {"fortress", "walls"} or s.founding_reason == "frontier_fort":
        roles.append("fortress town")
    if any(r.holy_city == s.id for r in hist.religions) or "temple" in lm_types:
        roles.append("religious centre")
    if lm_types & {"university", "academy", "observatory", "research_station"}:
        roles.append("seat of learning")
    if s.founding_reason == "mining" or any(r in ("iron", "gold", "silver", "copper", "tin", "gems", "coal")
                                            for r in st.get("resources", [])[:2]):
        roles.append("mining town")
    if "confluence" in s.factors or lm_types & {"market", "exchange"}:
        roles.append("market town")
    if "fertile_land" in s.factors and tiers.index(st["tier"]) <= 2:
        roles.append("agricultural centre")
    if st.get("port") and tiers.index(st["tier"]) <= 1:
        roles.append("fishing village")
    if not roles:
        roles.append("farming community" if tiers.index(st["tier"]) <= 1 else "regional town")
    return roles


def _settlement_industries(s, st, tech: str, owner, hist: History) -> list[str]:
    out = []
    for r in st.get("resources", [])[:3]:
        out.append(RESOURCES[r][3])
    roles = st.get("roles", [])
    if "port" in roles:
        out.append("shipping")
    if "trade hub" in roles or "market town" in roles:
        out.append("commerce")
    if tech in ("industrial", "modern", "future") and st["tier"] in ("city", "great city", "major city", "metropolis"):
        out.append("manufacturing")
    if tech in ("modern", "future") and st["tier"] in ("major city", "metropolis"):
        out.append("finance and services")
    return list(dict.fromkeys(out))[:5] or ["subsistence farming"]


def _tensions(hist: History, stats, rel_list, disputes, active_wars, T, owner, S) -> list[dict]:
    out = []
    for w in active_wars:
        out.append({"type": "active_war", "severity": 3, "event": w.id,
                    "countries": w.data.get("attackers", []) + w.data.get("defenders", []), "since": w.year})
    for d in disputes:
        out.append({"type": "irredentism", "severity": 2 if len(d["settlements"]) < 3 else 3,
                    "countries": [d["claimant"], d["holder"]], "settlements": d["settlements"][:5],
                    "events": d["events"], "since": d["since"]})
    for cid, st in stats.items():
        c = hist.countries[cid]
        gov = st["government"]
        age = st["head_of_state_age"]
        if GOVERNMENTS[gov]["succession"] == "hereditary":
            if age >= 68:
                out.append({"type": "ageing_ruler", "severity": 2, "countries": [cid], "figure": st["head_of_state"],
                            "age": age})
            elif age < 16:
                out.append({"type": "regency", "severity": 2, "countries": [cid], "figure": st["head_of_state"],
                            "age": age})
        main_culture = c.culture
        minority = [(k, share) for k, share in st["cultures"] if k != main_culture and share >= 0.18]
        for k, share in minority:
            conquered = [s for s in st["settlements"] if S[s].culture == k and S[s].owners[-1][2] >= 0
                         and T - S[s].owners[-1][1] < 200]
            if conquered:
                out.append({"type": "separatism", "severity": 2 if share < 0.35 else 3, "countries": [cid],
                            "culture": k, "share": share, "settlements": conquered[:5],
                            "events": sorted({S[s].owners[-1][2] for s in conquered})[:3]})
        state_rel = st["state_religion"]
        others = [(r, sh) for r, sh in st["religions"] if r != state_rel and sh >= 0.25]
        for r, sh in others:
            out.append({"type": "religious_divide", "severity": 2, "countries": [cid], "religion": r, "share": sh})
        recent = [ev for ev in hist.events if T - ev.year <= 12 and ev.type in ("revolution", "coup", "civil_war")
                  and any(p["kind"] == "country" and p["id"] == cid for p in ev.participants)]
        if recent:
            out.append({"type": "aftermath", "severity": 2, "countries": [cid], "events": [e.id for e in recent[-2:]]})
        crises = [ev for ev in hist.events if T - ev.year <= 4 and ev.type in ("plague", "famine")
                  and any(p["kind"] == "country" and p["id"] == cid for p in ev.participants)]
        if crises:
            out.append({"type": "crisis", "severity": 2, "countries": [cid], "events": [e.id for e in crises[-2:]]})
    growth = []
    for cid, st in stats.items():
        then = sum(next((p for y, p in reversed(S[s].pop_history) if y <= T - 100), 0) for s in st["settlements"])
        now = st["urban_population"]
        if then > 0:
            growth.append((now / then, cid))
    if len(growth) >= 3:
        g, cid = max(growth)
        if g > 1.4:
            out.append({"type": "rising_power", "severity": 1, "countries": [cid], "growth": round(g - 1, 2)})
    out.sort(key=lambda t: -t["severity"])
    return out
