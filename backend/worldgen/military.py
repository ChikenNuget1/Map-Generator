"""Military stage: armed forces as institutions that grew out of the world's geography, economy and history.

For every living state it derives

* **institutions**: the services (feudal hosts and levies, standing armies, navies, air forces, orbital fleets, militias…),
  knightly orders, mercenary companies and private contractors, and the intelligence and security agencies, each with a
  founding (the state's birth, a reform after a lost war, a revolution, the arrival of a new age), a headquarters, the
  authority it answers to, a leader drawn from the state's real officers, a structure and a recruitment model;
* **personnel** consistent with the present-day strength and the economy's spending on the armed forces: active, reserve,
  professional, conscript and levy strength, officers, intake, veterans of the wars in living memory, obligations and
  the problems of recruiting;
* **doctrine** scored from coastline, neighbours, invasions suffered, colonies, wealth, industry, terrain and peace, and
  evolving through the reforms that history provoked;
* **installations**: fortresses (including the fortress landmarks history built), pass and border forts facing hostile
  neighbours, naval bases and dockyards in the real ports, arsenals in the arms towns, academies, air bases, depots,
  training grounds, coastal batteries, strategic sites and the castles of the great houses — each with its own history of
  sieges, captures, ruin and decommissioning;
* **equipment** designed only by states able to make it (the economy's output of arms, ships, machinery, vehicles,
  electronics and enchanted wares), introduced no earlier than the age that made it possible, sold along friendly trade
  ties, with inventories, readiness, replacement and procurement programmes;
* **industry**: the defence budget (the economy's own figure), its split, procurement, arms trade, foreign dependence and
  embargoes;
* **intelligence**: agencies with mandates, reputations, operations and deliberately uncertain estimates of rivals;
* **war records** for every war of the history: sides, objectives, forces, commanders, battles and sieges, casualties,
  losses, cost, territory and treaty;
* **military culture**: honours, holidays, memorials and cemeteries, veterans' associations and movements, songs,
  traditions, benefits and public attitudes;
* **assessments**: separate indicators of size, land, sea, air or space power, logistics, technology, readiness, training,
  industrial staying power and mobilisation, with a theoretical and an operational strength;
* a **military chronicle** woven into the year-by-year history: establishments, reforms, academies, equipment,
  programmes, arms industries, embargoes, mutinies, purges, scandals, demobilisations, veterans' movements and
  commemorations, each pointing at the history events behind it.

Names are given by the naming stage and prose by the narrative stage; every reference points at a real entity.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from .config import WorldConfig
from .geography.biomes import BIOME_ID, FOREST_BIOMES
from .military_data import (AUTHORITARIAN, AUTHORITY, BENEFITS, CONTRACT_GOVS, DECORATION_KIND, DESIGNERS_PER_ITEM,
                            DOCTRINE_TECH, DOCTRINES, EQUIPMENT, FEDERAL_GOVS, FEUDAL_GOVS, FIRM_GOODS, FORCE_KINDS,
                            LEADER_TITLE, OFFICER_POOL, OFFICER_SHARE, PREMODERN, RELICS, SERVICE_SPLIT, SERVICE_TERM,
                            SONG_CONCEPTS, TRADITION_BY_TRAIT, VETERAN_DECAY, WAR_BEASTS, WAR_SURVIVAL, tech_group)
from .rng import Rng
from .settings import GOVERNMENTS, TECH, get_setting

MONARCHIES = {"feudal_monarchy", "principality", "empire", "absolute_monarchy", "constitutional_monarchy"}
LIFESPAN = {"ancient": 40, "medieval": 40, "early_modern": 45, "industrial": 30, "modern": 35, "future": 30, "post_collapse": 25}
GRASS = {BIOME_ID[k] for k in ("grassland", "cold_steppe", "savanna", "shrubland")}
ROUGH = FOREST_BIOMES | {BIOME_ID[k] for k in ("alpine", "wetland")}
TECH_ORDER = ["ancient", "medieval", "early_modern", "industrial", "modern", "future"]
# a newer kind of equipment that takes over from an older one
REPLACES = {"trireme": "galley", "plate": "mail", "carrack": "cog", "flintlock": "matchlock", "ship_of_the_line": "galleon",
            "bolt_rifle": "breechloader", "battleship": "ironclad", "howitzer": "rifled_gun", "war_airship": "rigid_airship",
            "landship": "steam_walker", "ifv": "apc", "orbital_cruiser": "orbital_corvette"}


@dataclass
class Military:
    countries: dict = field(default_factory=dict)
    forces: list = field(default_factory=list)
    equipment: list = field(default_factory=list)
    installations: list = field(default_factory=list)
    programmes: list = field(default_factory=list)
    chronicle: list = field(default_factory=list)
    wars: dict = field(default_factory=dict)
    careers: dict = field(default_factory=dict)
    world: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        return {k: getattr(self, k) for k in ("countries", "forces", "equipment", "installations", "programmes", "chronicle",
                                              "wars", "careers", "world")}

    @classmethod
    def from_json(cls, d: dict) -> "Military":
        return cls(**{k: d.get(k, [] if k in ("forces", "equipment", "installations", "programmes", "chronicle") else {})
                      for k in ("countries", "forces", "equipment", "installations", "programmes", "chronicle", "wars",
                                "careers", "world")})


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def _r(x: float, digits: int = 3) -> float:
    if x == 0 or not math.isfinite(x):
        return 0.0
    return round(x, max(0, digits - 1 - int(math.floor(math.log10(abs(x))))))


class _Builder:
    def __init__(self, cfg: WorldConfig, geo, res, cul, hist, pres, wl, soc):
        self.cfg, self.geo, self.res, self.cul, self.hist, self.pres, self.wl, self.soc = cfg, geo, res, cul, hist, pres, wl, soc
        self.setting = get_setting(cfg.setting)
        self.T = hist.present_year
        self.era = self.setting.era_at(self.T, self.T)
        self.tech = self.era.tech
        self.rng = Rng(cfg.stage_seed("military"))
        self.S, self.C, self.F, self.E = hist.settlements, hist.countries, hist.figures, hist.events
        self.P = pres.countries
        self.alive = sorted(int(k) for k in self.P)
        self.EC = (pres.economy or {}).get("countries", {})
        self.firms = (pres.economy or {}).get("firms", [])
        self.cultures = hist.cultures or cul.cultures
        self.people = soc.people if soc is not None else []
        self.families = soc.families if soc is not None else []
        self.person_of_fig = {p["figure"]: p["id"] for p in self.people if p["figure"] >= 0}
        self.stance: dict[tuple, str] = {}
        for r in pres.relations:
            self.stance[(r["a"], r["b"])] = self.stance[(r["b"], r["a"])] = r["stance"]
        # the first year each technology was in use in this world
        self.tech_start: dict[str, int] = {}
        for e in hist.eras or []:
            self.tech_start.setdefault(e["tech"], e["start"])
        if not self.tech_start:
            for era in self.setting.eras:
                self.tech_start.setdefault(era.tech, max(1, int(era.start * self.T)))
        self.events_by_country: dict[int, list] = defaultdict(list)
        for ev in self.E:
            for p in ev.participants:
                if p["kind"] == "country":
                    self.events_by_country[p["id"]].append(ev)
        self.wars = [ev for ev in self.E if ev.type == "war"]
        self.battles_of = {w.id: sorted((self.E[c] for c in w.children if self.E[c].type == "battle"), key=lambda e: (e.year, e.id))
                           for w in self.wars}
        self.treaty_of = {w.id: next((self.E[c] for c in w.children if self.E[c].type == "treaty"), None) for w in self.wars}
        self.active_wars = set(hist.active_wars or [])
        # people per country, living, by suitability for command
        self.used_people: set[int] = set()
        # territory, borders and distances to the border (in cells)
        self.territory = pres.territory
        self.nbrs = geo.mesh.neighbors
        self.border_dist, self.across = self._border_distance()
        # rural people per urban person (to turn town populations of the past into national populations)
        urb = sum(self.P[k]["urban_population"] for k in self.P) or 1
        self.k_pop = sum(self.P[k]["population"] for k in self.P) / urb
        self.chron: list[dict] = []
        self.forces: list[dict] = []
        self.installations: list[dict] = []
        self.designs: list[dict] = []
        self.programmes: list[dict] = []
        self.careers: dict[int, dict] = {}
        self.out: dict[str, dict] = {}
        gdps = sorted((self.P[str(c)]["gdp"] for c in self.alive), reverse=True)
        self.gdp_rank = {c: gdps.index(self.P[str(c)]["gdp"]) for c in self.alive}
        pcs = sorted((self.P[str(c)]["gdp_per_capita"] for c in self.alive), reverse=True)
        self.pc_rank = {c: pcs.index(self.P[str(c)]["gdp_per_capita"]) / max(1, len(pcs) - 1) for c in self.alive}

    # ------------------------------------------------------------------ helpers
    def sides(self, w) -> tuple[list[int], list[int]]:
        att, dfn = list(w.data.get("attackers") or []), list(w.data.get("defenders") or [])
        if not att:
            att = [p["id"] for p in w.participants if p["kind"] == "country" and p.get("role", "").startswith("attacker")]
        if not dfn:
            dfn = [p["id"] for p in w.participants if p["kind"] == "country" and p.get("role", "").startswith("defender")]
        return att, dfn

    def tech_at(self, year: int) -> str:
        return self.setting.era_at(max(0, year), self.T).tech

    def gov_at(self, cid: int, year: int) -> str:
        c = self.C[cid]
        gov = c.governments[0][0] if c.governments else "chiefdom"
        for g, y, _ in c.governments:
            if y <= year:
                gov = g
        return gov

    def ruler_at(self, cid: int, year: int) -> int:
        for fig, start, end, *_ in self.C[cid].rulers:
            if start <= year and (end is None or end >= year):
                return fig
        return -1

    def pop_at(self, sid: int, year: int) -> float:
        ph = self.S[sid].pop_history
        if not ph or year < ph[0][0]:
            return 0.0
        last = ph[0][1]
        for y, p in ph:
            if y > year:
                break
            last = p
        return float(last)

    def country_pop_at(self, cid: int, year: int) -> float:
        tot = 0.0
        for s in self.S:
            if s.founded <= year and (s.ruined is None or s.ruined > year) and self.hist.owner_at(s.id, year) == cid:
                tot += self.pop_at(s.id, year)
        return tot * self.k_pop

    def person_alive(self, pid: int, year: int, lo: int = 16) -> bool:
        p = self.people[pid]
        return p["born"] + lo <= year and (p["died"] is None or p["died"] >= year)

    def fig_person(self, fig: int) -> int:
        return self.person_of_fig.get(fig, -1)

    def chronicle(self, year: int, cid: int, kind: str, causes=(), importance: int = 2, **refs) -> dict:
        e = {"year": int(year), "country": cid, "kind": kind, "causes": [int(c) for c in causes if c is not None and c >= 0],
             "importance": importance}
        e.update({k: v for k, v in refs.items() if v is not None})
        self.chron.append(e)
        return e

    def career(self, pid: int, year: int, kind: str, **kw) -> None:
        if pid < 0 or pid >= len(self.people):
            return
        p = self.people[pid]
        if year < p["born"] + 16 or (p["died"] is not None and year > p["died"]) or year > self.T:
            return
        c = self.careers.setdefault(pid, {"post": None, "entries": []})
        c["entries"].append({"year": int(year), "kind": kind, **{k: v for k, v in kw.items() if v is not None}})

    def _border_distance(self):
        n = self.geo.mesh.n
        terr = self.territory
        dist = [-1] * n
        across = [-1] * n
        queue = []
        for c in range(n):
            t = terr[c]
            if t < 0:
                continue
            for nb in self.nbrs[c]:
                if terr[nb] >= 0 and terr[nb] != t:
                    dist[c] = 0
                    across[c] = int(terr[nb])
                    queue.append(c)
                    break
        qi = 0
        while qi < len(queue):
            c = queue[qi]
            qi += 1
            for nb in self.nbrs[c]:
                if dist[nb] < 0 and terr[nb] == terr[c]:
                    dist[nb] = dist[c] + 1
                    across[nb] = across[c]
                    queue.append(nb)
        return dist, across

    def near_cell(self, cell: int, cid: int, coastal: bool | None = None, salt: int = 0) -> int:
        """A land cell next to ``cell`` inside the same country (so a marker does not sit on the town)."""
        opts = [nb for nb in self.nbrs[cell] if self.geo.water[nb] == 0 and self.territory[nb] == cid]
        if coastal is True:
            opts = [c for c in opts if self.geo.coast[c]] or opts
        if not opts:
            return cell
        return sorted(opts)[salt % len(opts)]

    # ------------------------------------------------------------------ 1. what each country is like
    def facts(self, cid: int) -> dict:
        c, st = self.C[cid], self.P[str(cid)]
        ec = self.EC.get(str(cid), {})
        culture = self.cultures[c.culture]
        traits = set(culture.traits)
        T = self.T
        wars = []
        for w in self.wars:
            att, dfn = self.sides(w)
            if cid not in att and cid not in dfn:
                continue
            side = 0 if cid in att else 1
            out = w.data.get("outcome") or {}
            if w.id in self.active_wars or (w.end_year is None and out == {}):
                result = "ongoing"
            elif out.get("winner") is None:
                result = "drawn"
            else:
                mine = att if side == 0 else dfn
                result = "won" if out.get("winner") in mine else "lost"
            soil = sum(1 for b in self.battles_of[w.id] if b.location and self.hist.owner_at(b.location["id"], b.year) == cid)
            tr = self.treaty_of[w.id]
            lost = [x["settlement"] for x in (tr.consequences if tr else []) if x.get("type") == "settlement_transfer" and x.get("from") == cid]
            won = [x["settlement"] for x in (tr.consequences if tr else []) if x.get("type") == "settlement_transfer" and x.get("to") == cid]
            wars.append({"war": w, "side": side, "result": result, "soil": soil, "lost": lost, "won": won,
                         "end": w.end_year if w.end_year is not None else T})
        lm_id = {f.id: f for f in self.geo.features}
        landmasses = st["features"].get("landmasses", [])
        island = bool(landmasses) and all(lm_id[x].kind == "island" for x in landmasses if x in lm_id)
        cells = max(1, st["cells"])
        biome = dict((b, n) for b, n in st["biomes"])
        rough = sum(n for b, n in biome.items() if b in ROUGH) / cells
        grass = sum(n for b, n in biome.items() if b in GRASS) / cells
        cap_lm = int(self.geo.landmass[self.S[st["capital"]].cell])
        overseas = [s for s in st["settlements"] if int(self.geo.landmass[self.S[s].cell]) != cap_lm]
        colonies = [x.id for x in self.C if x.origin == "colony" and x.parent == cid]
        last_end = max((w["end"] for w in wars), default=c.founded)
        goods = ec.get("goods", {})
        produce = {g: goods[g]["supply"] for g in ("arms", "ships", "machinery", "vehicles", "electronics", "chemicals", "enchanted")
                   if g in goods and goods[g]["supply"] > 0}
        nb_pops = [self.P[str(o)]["population"] for o in st["land_neighbors"] if str(o) in self.P]
        hostile = [o for o in set(st["land_neighbors"]) | set(st["sea_neighbors"]) if self.stance.get((cid, o)) in ("hostile", "war", "tense")]
        allies = [o for o in self.alive if self.stance.get((cid, o)) == "allied"]
        spend = ec.get("budget", {}).get("spending", {})
        upheavals = [ev for ev in self.events_by_country[cid] if ev.type in ("coup", "revolution", "civil_war")]
        forts = [l for s in st["settlements"] for l in (self.hist.landmarks[i] for i in self.S[s].landmarks) if l.type in ("fortress", "walls")]
        return {
            "cid": cid, "c": c, "st": st, "ec": ec, "traits": traits, "gov": st["government"], "pop": st["population"],
            "gdp": st["gdp"], "pc_rank": self.pc_rank[cid], "gdp_rank": self.gdp_rank[cid], "ports": st["ports"],
            "coast": st["coastal_cells"] / cells, "landlocked": st["landlocked"], "island": island, "rough": rough, "grass": grass,
            "mountains": bool(st["features"].get("mountain_range")), "overseas": overseas, "colonies": colonies, "wars": wars,
            "invasions": [w for w in wars if w["side"] == 1 and w["soil"] > 0 and T - w["end"] <= 400],
            "losses": [w for w in wars if w["lost"]], "aggressions": [w for w in wars if w["side"] == 0 and T - w["end"] <= 300],
            "peace": T - last_end if not any(w["result"] == "ongoing" for w in wars) else 0,
            "industrial": (self.hist.industrial.get(str(cid)) or [None, -1]),
            "produce": produce, "resources": set(st["production"]), "hostile": hostile, "allies": allies,
            "pop_ratio": st["population"] / max(1.0, max(nb_pops, default=st["population"])),
            "budget": spend.get("armed forces", 0.0), "spending": spend, "personnel": st["military"]["personnel"],
            "at_war": st["military"]["at_war"], "upheavals": upheavals, "forts": forts,
            "occupied": c.origin in ("independence", "secession"), "stability": st["stability"],
            "model": self.model(st["government"]),
        }

    def model(self, gov: str) -> str:
        if gov in CONTRACT_GOVS:
            return "contracted"
        if gov in FEUDAL_GOVS and self.tech in ("ancient", "medieval", "early_modern"):
            return "feudal"
        if gov in FEDERAL_GOVS:
            return "federated"
        if gov == "warlord_state":
            return "feudal"
        return "centralised"

    # ------------------------------------------------------------------ 2. doctrine
    def doctrine_scores(self, F: dict, tech: str) -> dict:
        T = self.T
        out: dict[str, list] = defaultdict(list)

        def add(k, w, why, refs=()):
            if w > 0:
                out[k].append([round(w, 2), why, [int(x) for x in refs]])
        inv = F["invasions"]
        fade = lambda w, tau: math.exp(-max(0, T - w["end"]) / tau)  # noqa: E731
        add("territorial_defence", min(1.6, sum(0.9 * fade(w, 150) for w in inv)), "invaded",
            [w["war"].id for w in sorted(inv, key=lambda w: -w["end"])[:3]])
        add("territorial_defence", min(1.4, sum(0.8 * fade(w, 120) for w in F["losses"])), "lost_land",
            [w["war"].id for w in sorted(F["losses"], key=lambda w: -w["end"])[:3]])
        hostile_land = [o for o in F["hostile"] if o in F["st"]["land_neighbors"]]
        add("territorial_defence", min(1.0, 0.35 * len(hostile_land)), "hostile_neighbours")
        add("territorial_defence", 0.9 * math.exp(-max(0, T - F["c"].founded) / 250) if F["occupied"] else 0, "foreign_rule",
            [F["c"].origin_event])
        add("territorial_defence", 0.25 if F["mountains"] else 0, "mountains")
        add("territorial_defence", 0.4 if F["pop_ratio"] < 0.7 else 0, "outnumbered")
        if tech != "ancient":
            add("expeditionary", 0.9 * min(3, len(F["colonies"])), "colonies", [self.C[x].origin_event for x in F["colonies"][:3]])
            add("expeditionary", 0.5 if len(F["overseas"]) >= 2 else 0, "overseas")
            add("expeditionary", 0.3 * min(4, len(F["aggressions"])), "aggressor", [w["war"].id for w in F["aggressions"][-2:]])
            add("expeditionary", 0.5 if F["gdp_rank"] <= 1 else 0, "great_power")
        if not F["landlocked"] and F["ports"]:
            add("naval_supremacy", 2.0 * F["coast"], "coastline")
            add("naval_supremacy", 0.12 * min(10, len(F["ports"])), "ports")
            add("naval_supremacy", 1.0 if F["island"] else 0, "island")
            add("naval_supremacy", 0.6 if "seafaring" in F["traits"] else 0, "seafaring")
            add("naval_supremacy", 0.4 if {"shipbuilding", "maritime trade"} & set(F["st"]["industries"]) else 0, "shipbuilding")
        ind_year, ind_ev = F["industrial"]
        if tech in ("industrial", "modern", "future"):
            add("mechanised", 0.6 if "vehicles" in F["produce"] else 0.3 if "machinery" in F["produce"] else 0, "industry")
            firsts = sorted(int(v[0]) for v in self.hist.industrial.values())
            early = bool(ind_year) and bool(firsts) and ind_year <= firsts[min(2, len(firsts) - 1)]
            add("mechanised", 0.6 if early else 0.25 if ind_year else 0, "industrialised", [ind_ev] if ind_year else [])
            add("mechanised", 1.0 * F["grass"], "open_land")
            add("mechanised", 0.4 if F["gdp_rank"] <= 2 else 0, "wealth")
        if tech in ("ancient", "medieval", "early_modern"):
            add("shock_cavalry", 1.0 if "horses" in F["resources"] else 0, "horses")
            add("shock_cavalry", 1.2 * F["grass"], "open_land")
            add("shock_cavalry", 0.8 if F["traits"] & {"nomadic", "pastoral"} else 0, "riders")
            add("siegecraft", 0.35 * min(4, len(F["forts"])), "fortresses", [l.event for l in F["forts"][:2] if l.event >= 0])
            add("siegecraft", 0.3 * min(3, len(inv)), "invaded")
            add("siegecraft", 0.3 if "stone" in F["resources"] else 0, "stone")
        add("attrition", 0.8 if F["pop_ratio"] > 1.3 else 0, "numbers")
        add("attrition", 0.5 if F["gov"] in AUTHORITARIAN else 0, "authoritarian")
        add("attrition", 0.15 * min(6, len([w for w in F["wars"] if T - w["end"] <= 150])), "many_wars")
        add("professional", 1.0 if F["pc_rank"] <= 0.34 else 0, "wealth")
        add("professional", 0.5 if F["pop_ratio"] < 0.8 else 0, "small")
        add("professional", 0.4 if F["traits"] & {"egalitarian", "mercantile"} else 0, "culture")
        add("professional", 0.3 if F["peace"] > 60 else 0, "peace")
        add("asymmetric", 1.0 if F["pc_rank"] >= 0.66 else 0, "poverty")
        add("asymmetric", 0.9 * F["rough"], "rough_land")
        stronger = [o for o in F["hostile"] if self.P[str(o)]["military"]["personnel"] > 1.5 * F["personnel"]]
        add("asymmetric", 0.6 if stronger else 0, "stronger_enemy")
        add("asymmetric", 0.5 if F["occupied"] or any(ev.type == "revolution" for ev in F["upheavals"]) else 0, "people_war",
            [F["c"].origin_event] if F["occupied"] else [])
        add("asymmetric", 0.5 if tech == "post_collapse" else 0, "collapse")
        if tech in ("modern", "future"):
            nuclear = "uranium" in F["resources"] or ("electronics" in F["produce"] and F["gdp_rank"] <= 1)
            add("deterrence", 1.2 if nuclear else 0, "means")
            add("deterrence", 0.5 if nuclear and stronger else 0, "stronger_enemy")
            add("deterrence", 0.4 if nuclear and F["gdp_rank"] <= 1 else 0, "great_power")
        if tech in ("ancient", "medieval", "early_modern", "post_collapse"):
            add("contract", 1.3 if F["gov"] in CONTRACT_GOVS else 0, "government")
            add("contract", 0.6 if "mercantile" in F["traits"] else 0, "mercantile")
            add("contract", 0.5 if F["pc_rank"] <= 0.34 and F["pop_ratio"] < 1 else 0, "rich_and_small")
        add("armed_neutrality", 1.0 if F["peace"] > 120 else 0.4 if F["peace"] > 70 else 0, "peace")
        add("armed_neutrality", 0.4 if not F["allies"] else 0, "no_allies")
        add("armed_neutrality", 0.3 if F["mountains"] else 0, "mountains")
        add("armed_neutrality", 0.3 if "insular" in F["traits"] else 0, "insular")
        scores = {}
        for k, reasons in out.items():
            if tech not in DOCTRINE_TECH.get(k, {tech}):
                continue
            s = sum(r[0] for r in reasons)
            if k == "armed_neutrality":
                s -= 0.4 * min(3, len(F["aggressions"]))
            if s > 0:
                scores[k] = {"score": round(s, 2), "reasons": sorted(reasons, key=lambda r: -r[0])}
        return scores

    def doctrine(self, F: dict) -> dict:
        r = self.rng.child("doctrine", F["cid"])
        scores = self.doctrine_scores(F, self.tech)
        for k in scores:
            scores[k]["score"] = round(scores[k]["score"] + r.uniform(0, 0.25), 2)
        ranked = sorted(scores, key=lambda k: -scores[k]["score"])
        if not ranked:
            ranked = ["territorial_defence"]
            scores["territorial_defence"] = {"score": 0.5, "reasons": []}
        primary = ranked[0]
        top = scores[primary]["score"]
        secondary = [k for k in ranked[1:3] if scores[k]["score"] >= 0.55 * top]
        return {"primary": primary, "secondary": secondary,
                "scores": {k: scores[k] for k in ranked[:6]}, "history": []}

    # ------------------------------------------------------------------ 3. reforms (the triggers of military change)
    def reforms(self, F: dict, doc: dict) -> list[dict]:
        cid, c = F["cid"], F["c"]
        r = self.rng.child("reforms", cid)
        out = []
        for w in F["wars"]:
            if w["result"] == "lost" and r.random() < 0.65:
                y = min(self.T, w["end"] + r.randint(1, 5))
                if y >= c.founded:
                    out.append({"year": y, "trigger": "defeat", "cause": w["war"].id})
            elif w["result"] == "won" and w["war"].importance >= 4 and r.random() < 0.25:
                out.append({"year": min(self.T, w["end"] + r.randint(1, 6)), "trigger": "victory", "cause": w["war"].id})
        for ev in self.events_by_country[cid]:
            if ev.type in ("revolution", "coup", "independence") and ev.year >= c.founded and r.random() < 0.8:
                out.append({"year": ev.year + (0 if ev.type == "coup" else r.randint(0, 2)), "trigger": ev.type, "cause": ev.id})
            elif ev.type == "industrialisation" and r.random() < 0.6:
                out.append({"year": min(self.T, ev.year + r.randint(2, 15)), "trigger": "industry", "cause": ev.id})
        for tech, start in sorted(self.tech_start.items(), key=lambda kv: kv[1]):
            if start > c.founded and start < self.T and tech not in ("ancient", "post_collapse"):
                out.append({"year": min(self.T, start + r.randint(3, 25)), "trigger": "new_age", "tech": tech, "cause": -1})
        # one reform per decade at most
        out.sort(key=lambda x: (x["year"], x["trigger"] != "new_age"))
        kept = []
        for x in out:
            if x["year"] > self.T:
                continue
            if kept and x["year"] - kept[-1]["year"] < 8:
                if x["trigger"] in ("defeat", "revolution", "coup") and kept[-1]["trigger"] == "new_age":
                    kept[-1] = x
                continue
            kept.append(x)
        for x in kept:
            x["measures"] = []
            x["reformer"] = self.reformer(F, x, r)
        return kept

    def reformer(self, F: dict, x: dict, r: Rng) -> int:
        cid = F["cid"]
        if x.get("cause", -1) >= 0 and self.E[x["cause"]].type == "war":
            gens = []
            for b in self.battles_of.get(x["cause"], []):
                for p in b.participants:
                    if p["kind"] == "figure" and "commander" in p.get("role", ""):
                        f = self.F[p["id"]]
                        if f.polity == cid and (f.died is None or f.died >= x["year"]) and f.born + 25 <= x["year"]:
                            gens.append(f.id)
            if gens:
                pid = self.fig_person(Counter(gens).most_common(1)[0][0])
                if pid >= 0:
                    return pid
        ruler = self.ruler_at(cid, x["year"])
        return self.fig_person(ruler) if ruler >= 0 else -1

    # ------------------------------------------------------------------ 4. the institutions of today
    def plan(self, F: dict, doc: dict) -> list[str]:
        tech, gov, model = self.tech, F["gov"], F["model"]
        docs = {doc["primary"], *doc["secondary"]}
        ports = bool(F["ports"]) and not F["landlocked"]
        rich = F["pc_rank"] <= 0.5
        r = self.rng.child("plan", F["cid"])
        nobles = [f for f in self.families if f["country"] == F["cid"] and f["kind"] == "noble" and f["status"] != "extinct"]
        k: list[str] = []
        if tech in ("ancient", "medieval"):
            if gov in ("tribal_confederation", "chiefdom"):
                k += ["war_bands"]
            elif model == "contracted":
                k += ["civic_militia", "free_company"]
            elif model == "feudal":
                k += ["royal_host", "levy"] + (["retinues"] if len(nobles) >= 2 else [])
            else:
                k += ["standing_army", "levy"]
            if ports:
                k.append("fleet")
            if gov in MONARCHIES | {"theocracy", "magocracy", "empire"}:
                k.append("guard")
            relwar = any(w["war"].data.get("cause") == "religion" for w in F["wars"])
            if tech == "medieval" and (gov == "theocracy" or ("pious" in F["traits"] and (relwar or r.random() < 0.35))):
                k.append("order")
            if self.setting.key == "high_fantasy" and (gov == "magocracy" or r.random() < 0.55):
                k.append("mages")
            if "free_company" not in k and (rich or "contract" in docs) and r.random() < 0.6:
                k.append("free_company")
        elif tech == "early_modern":
            k += ["army"] + (["navy"] if ports else []) + ["reserve"]
            if gov in MONARCHIES:
                k.append("guard")
            if ports and docs & {"naval_supremacy", "expeditionary"} and len(F["ports"]) >= 3:
                k.append("marines")
            if F["colonies"] or len(F["overseas"]) >= 2:
                k.append("colonial_troops")
            if "contract" in docs or model == "contracted":
                k.append("free_company")
        elif tech == "industrial":
            k += ["army"] + (["navy"] if ports else []) + ["reserve"]
            if self.setting.key == "steampunk":
                k.append("airship_corps")
            if model == "centralised" or gov in MONARCHIES:
                k.append("gendarmerie")
            if F["colonies"] or len(F["overseas"]) >= 2:
                k.append("colonial_troops")
            if ports and docs & {"naval_supremacy", "expeditionary"} and len(F["ports"]) >= 3:
                k.append("marines")
        elif tech == "modern":
            k += ["army"]
            if ports:
                k.append("navy" if len(F["ports"]) >= 2 or rich else "coast_guard")
            k += ["air_force"]
            if F["gdp_rank"] <= len(self.alive) // 2 or "asymmetric" in docs:
                k.append("special_forces")
            if "deterrence" in docs:
                k.append("strategic_forces")
            k.append("reserve")
            if ports and doc["primary"] in ("expeditionary", "naval_supremacy") and (len(F["ports"]) >= 6 or F["gdp_rank"] <= 2):
                k.append("marines")
            if gov in AUTHORITARIAN or gov in MONARCHIES:
                k.append("gendarmerie")
            if gov == "corporate_state" or "contract" in docs:
                k.append("contractors")
        elif tech == "future":
            k += ["planetary_defence"]
            if "ships" in F["produce"] or rich:
                k.append("orbital_fleet")
            if ports:
                k.append("navy")
            k += ["drop_marines"]
            if "expeditionary" in docs:
                k.append("expeditionary")
            if "electronics" in F["produce"]:
                k.append("autonomous_command")
            k.append("reserve")
            if gov == "corporate_state":
                k.append("contractors")
        else:  # post-collapse
            k += {"warlord_state": ["raiders"], "commune": ["commune_defence"]}.get(gov, ["militia"])
            if self.C[F["cid"]].founded < self.tech_start.get("post_collapse", self.T):
                k.append("remnant")
            if "mercantile" in F["traits"] or F["st"]["partners"]:
                k.append("caravan_guard")
            if "asymmetric" in docs:
                k.append("irregulars")
            if ports:
                k.append("fleet")
        # intelligence and security
        if tech in ("ancient", "medieval", "early_modern"):
            if gov in ("absolute_monarchy", "empire", "merchant_republic", "oligarchy", "theocracy", "magocracy", "city_state",
                       "constitutional_monarchy") or (model == "feudal" and r.random() < 0.4):
                k.append("spymaster")
            hunts = any(ev.type == "witch_hunt" for ev in self.events_by_country[F["cid"]])
            if tech != "ancient" and (gov == "theocracy" or hunts):
                k.append("inquisition")
        elif tech == "industrial":
            k += ["military_intel"] + (["secret_police"] if gov in AUTHORITARIAN else ["internal_security"])
            if F["hostile"]:
                k.append("border_guard")
        elif tech in ("modern", "future"):
            k += ["foreign_intel", "military_intel"] + (["secret_police"] if gov in ("one_party_state", "military_junta", "absolute_monarchy") else ["internal_security"])
            if tech == "modern":
                k += ["border_guard", "military_police"]
        else:
            k.append("watchers")
        return list(dict.fromkeys(k))

    def availability(self, kind: str, c) -> int:
        """The earliest year an institution of this kind could exist in this country."""
        first = {"army": "early_modern", "navy": "early_modern", "reserve": "industrial", "marines": "early_modern",
                 "colonial_troops": "early_modern", "air_force": "modern", "airship_corps": "industrial",
                 "special_forces": "modern", "strategic_forces": "modern", "gendarmerie": "industrial", "coast_guard": "modern",
                 "contractors": "modern", "planetary_defence": "future", "orbital_fleet": "future", "drop_marines": "future",
                 "expeditionary": "future", "autonomous_command": "future", "foreign_intel": "industrial",
                 "military_intel": "industrial", "internal_security": "industrial", "secret_police": "industrial",
                 "border_guard": "industrial", "military_police": "industrial", "counterintel": "modern",
                 "remnant": "post_collapse", "militia": "post_collapse", "raiders": "post_collapse",
                 "caravan_guard": "post_collapse", "commune_defence": "post_collapse", "irregulars": "post_collapse",
                 "watchers": "post_collapse", "inquisition": "medieval", "order": "medieval", "standing_army": "ancient"}.get(kind)
        start = self.tech_start.get(first, 0) if first else 0
        if first and first not in self.tech_start:
            start = self.tech_start.get(self.tech, 0)
        return max(c.founded, start)

    def build_forces(self, F: dict, doc: dict, reforms: list[dict]) -> list[dict]:
        cid, c = F["cid"], F["c"]
        r = self.rng.child("forces", cid)
        kinds = self.plan(F, doc)
        st = F["st"]
        cap = st["capital"]
        main_port = max(F["ports"], key=lambda s: self.S[s].population) if F["ports"] else cap
        made = []
        for kind in kinds:
            label, group, service = FORCE_KINDS[kind]
            earliest = self.availability(kind, c)
            founding = {"reason": "state", "event": c.origin_event}
            year = c.founded
            native_since = kind in ("royal_host", "levy", "war_bands", "civic_militia", "guard", "retinues", "standing_army",
                                    "militia", "raiders", "commune_defence", "fleet")
            if not native_since or earliest > c.founded:
                # the first reform after it became possible creates it; otherwise a quieter founding
                ref = next((x for x in reforms if x["year"] >= earliest), None)
                if ref is not None and ref["year"] - earliest <= 60:
                    year = ref["year"]
                    ref["measures"].append(["force", kind])
                    founding = {"reason": ref["trigger"], "event": ref.get("cause", -1), "reform": True}
                else:
                    year = min(self.T - 1, earliest + r.randint(2, 30))
                    founding = {"reason": "established", "event": -1}
            if kind in ("free_company", "contractors", "caravan_guard"):
                ends = [w for w in self.wars if w.end_year is not None and w.end_year >= max(c.founded, earliest) and w.end_year < self.T - 5
                        and cid in sum(self.sides(w), [])]
                if ends:
                    w = ends[r.randint(0, len(ends) - 1)] if len(ends) > 1 else ends[0]
                    year = w.end_year + r.randint(0, 3)
                    founding = {"reason": "demobilised", "event": w.id}
            if kind in ("secret_police", "internal_security"):
                ups = [ev for ev in F["upheavals"] if ev.year >= earliest]
                if ups:
                    year = ups[-1].year + r.randint(0, 2)
                    founding = {"reason": ups[-1].type, "event": ups[-1].id}
            if kind in ("foreign_intel", "military_intel", "spymaster"):
                fails = [w for w in F["wars"] if w["side"] == 1 and w["result"] == "lost" and w["war"].year >= earliest]
                if fails and r.random() < 0.6:
                    year = min(self.T - 1, fails[0]["end"] + r.randint(1, 4))
                    founding = {"reason": "failure", "event": fails[0]["war"].id}
            if kind == "inquisition":
                hunts = [ev for ev in self.events_by_country[cid] if ev.type in ("witch_hunt", "schism", "conversion") and ev.year >= earliest]
                if hunts:
                    year = hunts[0].year + r.randint(0, 3)
                    founding = {"reason": "faith", "event": hunts[0].id}
            if kind == "order":
                rw = [w for w in F["wars"] if w["war"].data.get("cause") == "religion"]
                if rw:
                    year = rw[0]["war"].year + r.randint(0, 5)
                    founding = {"reason": "holy_war", "event": rw[0]["war"].id}
            year = int(max(c.founded, min(self.T - 1, year)))
            hq = main_port if service in ("navy", "marines") else cap
            if kind == "order":
                temples = [s for s in st["settlements"] if any(self.hist.landmarks[i].type == "temple" for i in self.S[s].landmarks)]
                hq = temples[0] if temples else cap
            parent = -1
            made.append({"id": len(self.forces), "country": cid, "kind": kind, "group": group, "service": service, "parent": parent,
                         "founded": year, "founding": founding, "hq": hq, "authority": AUTHORITY.get(F["gov"], "the state"),
                         "leader": -1, "leader_title": "", "personnel": {}, "structure": [], "recruitment": "",
                         "traditions": [], "status": "active", "name_spec": {"kind": kind, "culture": c.culture, "country": cid,
                                                                              "salt": r.randint(0, 9)}})
            self.forces.append(made[-1])
        by_kind = {f["kind"]: f for f in made}
        for f in made:
            if f["kind"] in ("marines",) and "navy" in by_kind:
                f["parent"] = by_kind["navy"]["id"]
            if f["kind"] in ("reserve", "special_forces") and "army" in by_kind:
                f["parent"] = by_kind["army"]["id"]
            if f["kind"] == "retinues" and "royal_host" in by_kind:
                f["parent"] = by_kind["royal_host"]["id"]
        return made

    # ------------------------------------------------------------------ 5. personnel
    def recruitment(self, F: dict, doc: dict) -> str:
        tech, gov, model = self.tech, F["gov"], F["model"]
        docs = {doc["primary"], *doc["secondary"]}
        if tech in ("ancient", "medieval"):
            return {"feudal": "levy", "contracted": "mercenary"}.get(model, "host" if gov in ("tribal_confederation", "chiefdom") else "retainers")
        if tech == "early_modern":
            if model == "contracted" or "contract" in docs:
                return "mercenary"
            return "conscription" if gov in ("absolute_monarchy", "empire") and docs & {"attrition", "territorial_defence"} else "volunteer"
        if tech == "industrial":
            continental = len(F["st"]["land_neighbors"]) >= 2 and doc["primary"] != "naval_supremacy"
            return "conscription" if continental or gov in AUTHORITARIAN else "volunteer"
        if tech == "modern":
            if docs & {"territorial_defence", "armed_neutrality"} and "egalitarian" in F["traits"]:
                return "universal"
            if docs & {"territorial_defence", "attrition"} or gov in ("one_party_state", "military_junta") or len(F["hostile"]) >= 2:
                return "conscription"
            if doc["primary"] in ("professional", "naval_supremacy", "expeditionary", "deterrence"):
                return "volunteer"
            return "mixed"
        if tech == "future":
            return "corporate" if gov == "corporate_state" else ("selective" if F["hostile"] else "volunteer")
        return "host" if gov == "warlord_state" else "militia"

    def personnel(self, F: dict, doc: dict, forces: list[dict]) -> dict:
        tech = self.tech
        cid = F["cid"]
        r = self.rng.child("personnel", cid)
        active = int(F["personnel"])
        rec = self.recruitment(F, doc)
        docs = {doc["primary"], *doc["secondary"]}
        split = dict(SERVICE_SPLIT.get(tech, {"army": 1.0}))
        services = {f["service"] for f in forces if f["group"] in ("service", "order")}
        if "naval_supremacy" in docs and "navy" in split:
            split["navy"] += 0.12
        if "navy" not in services:
            split.pop("navy", None)
        if "air" not in services:
            split.pop("air", None)
        if "space" not in services:
            split.pop("space", None)
        if "deterrence" in docs and "strategic" in services:
            split["strategic"] = 0.012
        tot = sum(split.values()) or 1.0
        split = {k: v / tot for k, v in split.items()}
        # who serves, and how
        if rec in ("levy", "host"):
            prof, consc, militia = 0.22, 0.0, 0.78
        elif rec == "retainers":
            prof, consc, militia = 0.45, 0.0, 0.55
        elif rec == "mercenary":
            prof, consc, militia = 0.65, 0.0, 0.35
        elif rec in ("conscription", "universal", "selective"):
            prof = r.uniform(0.25, 0.45)
            consc, militia = 1 - prof, 0.0
        elif rec == "mixed":
            prof = r.uniform(0.6, 0.8)
            consc, militia = 1 - prof, 0.0
        elif rec == "militia":
            prof, consc, militia = 0.15, 0.0, 0.85
        else:
            prof, consc, militia = 1.0, 0.0, 0.0
        officers = int(active * OFFICER_SHARE.get(tech, 0.08) * (1.15 if rec == "volunteer" else 1.0))
        if rec in ("conscription", "universal", "selective"):
            reserve = int(active * r.uniform(2.0, 4.0) * (1.3 if rec == "universal" else 1.0))
        elif rec == "mixed":
            reserve = int(active * r.uniform(0.8, 1.6))
        elif rec in ("levy", "host", "militia"):
            reserve = int(F["pop"] * TECH[tech]["mobilisation"] * r.uniform(0.8, 1.5))
        else:
            reserve = int(active * r.uniform(0.25, 0.7))
        reserve = min(reserve, int(F["pop"] * 0.12))
        months_hint = {"conscription": r.choice([12, 18, 24]), "universal": r.choice([9, 12]), "selective": 18, "mixed": 12}.get(rec)
        term = months_hint / 12 if months_hint else SERVICE_TERM.get(rec)
        intake = int(active * consc / term) if term and consc else 0
        intake += int(active * prof / (14 if tech not in PREMODERN else 10))
        # veterans of the wars in living memory
        T = self.T
        vet_wars = []
        for w in F["wars"]:
            if w["result"] == "ongoing" or T - w["end"] > 75:
                continue
            ev = w["war"]
            mob = self.country_pop_at(cid, ev.year) * TECH[self.tech_at(ev.year)]["mobilisation"]
            surv = WAR_SURVIVAL[self.tech_at(ev.year)] ** max(1, (w["end"] - ev.year) / 3)
            alive = mob * surv * (1 - VETERAN_DECAY[tech]) ** (T - w["end"])
            if alive >= 50:
                vet_wars.append([ev.id, int(alive)])
        cohorts = sorted((x[1] for x in vet_wars), reverse=True)
        vets = int(sum(c * (1.0 if i == 0 else 0.4) for i, c in enumerate(cohorts)))
        months = months_hint
        challenges = []
        if rec == "volunteer" and F["pc_rank"] <= 0.4:
            challenges.append("pay")
        if rec in ("conscription", "universal") and F["stability"] < 50:
            challenges.append("draft_evasion")
        if tech in ("modern", "future") and F["pop"] < 3_000_000:
            challenges.append("small_population")
        if F["at_war"]:
            challenges.append("casualties")
        if any(w["result"] == "lost" and T - w["end"] <= 30 for w in F["wars"]):
            challenges.append("morale")
        if tech in PREMODERN and rec == "levy":
            challenges.append("harvest")
        if rec == "mercenary":
            challenges.append("loyalty")
        if F["stability"] < 35:
            challenges.append("politicised")
        if not challenges:
            challenges.append("retention" if tech in ("modern", "future") else "training")
        out = {"active": active, "reserve": reserve, "professional": int(active * prof), "conscripts": int(active * consc),
               "militia": int(active * militia), "officers": officers, "intake": intake, "veterans": vets,
               "veteran_wars": sorted(vet_wars, key=lambda x: -x[1])[:5], "recruitment": rec, "service_months": months,
               "obligation": ("men" if rec != "universal" else "men and women") if months else None,
               "challenges": challenges[:4], "share": round(active / max(1, F["pop"]), 4), "split": {k: round(v, 3) for k, v in split.items()}}
        # strength of each service and agency
        for f in forces:
            if f["group"] == "agency":
                base = {"foreign_intel": 0.004, "military_intel": 0.006, "internal_security": 0.01, "secret_police": 0.03,
                        "border_guard": 0.04, "military_police": 0.015, "spymaster": 0.001, "inquisition": 0.002,
                        "counterintel": 0.003, "watchers": 0.01}.get(f["kind"], 0.005)
                f["personnel"] = {"active": max(12, int(active * base * r.uniform(0.7, 1.3)))}
                continue
            if f["kind"] in ("reserve",):
                f["personnel"] = {"reserve": reserve}
                continue
            if f["kind"] in ("levy", "civic_militia", "militia", "commune_defence", "irregulars"):
                f["personnel"] = {"active": int(active * militia * (0.85 if "retinues" not in {x["kind"] for x in forces} else 0.7)),
                                  "reserve": reserve}
                continue
            if f["kind"] == "retinues":
                f["personnel"] = {"active": int(active * militia * 0.3)}
                continue
            if f["kind"] in ("guard",):
                f["personnel"] = {"active": max(100, int(active * 0.02))}
                continue
            if f["kind"] in ("order",):
                f["personnel"] = {"active": max(60, int(active * r.uniform(0.01, 0.03)))}
                continue
            if f["kind"] in ("free_company", "contractors", "caravan_guard"):
                f["personnel"] = {"active": max(80, int(active * r.uniform(0.03, 0.12)))}
                continue
            if f["kind"] == "mages":
                f["personnel"] = {"active": max(12, int(active * r.uniform(0.002, 0.006)))}
                continue
            if f["kind"] == "colonial_troops":
                f["personnel"] = {"active": int(active * r.uniform(0.05, 0.12))}
                continue
            if f["kind"] == "gendarmerie":
                f["personnel"] = {"active": int(F["pop"] * r.uniform(0.0008, 0.002))}
                continue
            share = split.get(f["service"], 0.0)
            if f["service"] == "army" and militia and rec in ("levy", "host", "retainers", "mercenary", "militia"):
                share = prof * split.get("army", 1.0) * (0.6 if "retinues" in {x["kind"] for x in forces} else 1.0)
            f["personnel"] = {"active": int(active * share)}
        for f in forces:
            f["recruitment"] = ("mercenary" if f["kind"] in ("free_company", "contractors", "caravan_guard") else
                                "professional" if f["group"] == "agency" or f["kind"] in ("guard", "order", "mages", "special_forces")
                                else rec)
        return out

    def structure(self, f: dict) -> list:
        """Formations: [unit, count] from the largest to the smallest, sized from the personnel."""
        n = f["personnel"].get("active", 0) or f["personnel"].get("reserve", 0)
        tech = self.tech
        if f["group"] == "agency":
            return [["directorates", max(2, min(9, int(math.log10(max(10, n)) * 2)))]] if tech not in PREMODERN else [["agents", max(5, n // 3)]]
        if f["service"] in ("navy", "space"):
            fleets = max(1, round(n / 18000)) if tech in ("modern", "future") else max(1, round(n / 4000))
            return [["fleets", fleets], ["squadrons", max(1, fleets * 3)]]
        if f["service"] == "air":
            wings = max(1, round(n / 6000))
            return [["air wings", wings], ["squadrons", wings * 3]]
        if tech in ("ancient", "medieval") or f["kind"] in ("levy", "retinues", "war_bands", "raiders", "militia"):
            unit = {"levy": "musters", "retinues": "household companies", "war_bands": "bands", "raiders": "bands",
                    "militia": "companies"}.get(f["kind"], "companies")
            return [[unit, max(1, round(n / 400))]]
        if tech == "early_modern":
            regs = max(1, round(n / 1200))
            return [["regiments", regs], ["battalions", regs * 2]]
        div = 12000 if tech == "industrial" else 15000
        divs = max(0, round(n / div))
        if divs >= 6:
            return [["corps", max(2, divs // 3)], ["divisions", divs], ["brigades", divs * 3]]
        if divs >= 1:
            return [["divisions", divs], ["brigades", divs * 3]]
        return [["brigades", max(1, round(n / 4000))], ["battalions", max(1, round(n / 800))]]

    # ------------------------------------------------------------------ 6. installations
    def add_installation(self, kind: str, cid: int, cell: int, sid: int, built: int, **kw) -> dict:
        inst = {"id": len(self.installations), "kind": kind, "country": cid, "cell": int(cell), "settlement": sid,
                "built": int(built), "builder": kw.pop("builder", cid), "cause": kw.pop("cause", -1), "status": "active",
                "purpose": kw.pop("purpose", kind), "now": kw.pop("now", kind), "capacity": kw.pop("capacity", {}),
                "history": [], "units": [], "landmark": kw.pop("landmark", -1), "family": kw.pop("family", -1),
                "name_spec": kw.pop("name_spec", {"kind": kind, "settlement": sid})}
        inst.update(kw)
        self.installations.append(inst)
        return inst

    def acquired(self, sid: int, cid: int) -> tuple[int, int]:
        """When ``cid`` last came to hold a settlement, and the event by which it did."""
        year, ev = self.S[sid].founded, -1
        for pid, start, e in self.S[sid].owners:
            if pid == cid:
                year, ev = start, e
        return year, ev

    def installations_for(self, F: dict, doc: dict, forces: list[dict]) -> list[dict]:
        cid, st = F["cid"], F["st"]
        tech = self.tech
        r = self.rng.child("installations", cid)
        made: list[dict] = []
        kinds = {f["kind"] for f in forces}
        has_navy = bool({"navy", "fleet", "coast_guard"} & kinds)
        cap = st["capital"]
        sett = st["settlements"]
        # fortresses history built
        for l in F["forts"]:
            s = self.S[l.settlement]
            if s.ruined is not None:
                continue
            made.append(self.add_installation("fortress", cid, self.near_cell(s.cell, cid, salt=l.id), l.settlement, l.built,
                                              builder=l.builder_polity, cause=l.cause_event, landmark=l.id, purpose="guard_town",
                                              name_spec={"kind": "fortress", "landmark": l.id, "settlement": l.settlement}))
        # mountain passes and hostile borders
        border = [s for s in sett if self.border_dist[self.S[s].cell] >= 0 and self.border_dist[self.S[s].cell] <= 3]
        elev = self.geo.elevation_m
        passes = sorted((s for s in border if elev[self.S[s].cell] >= 650), key=lambda s: -elev[self.S[s].cell])[:2]
        modern_kind = tech in ("modern", "future")
        for s in passes:
            other = self.across[self.S[s].cell]
            year, ev = self.acquired(s, cid)
            war = self.first_war_with(cid, other, max(year, self.tech_start.get(tech, year) - 40) if modern_kind else year)
            built = min(self.T - 1, max(year, (war.end_year or war.year) if war else year) + r.randint(1, 12))
            made.append(self.add_installation("base" if modern_kind else "pass_fort", cid, self.near_cell(self.S[s].cell, cid, salt=1), s,
                                              built, cause=war.id if war and war.year <= built else ev, purpose="guard_pass", facing=other))
        disputed = {x for d in self.pres.disputes if d["holder"] == cid for x in d["settlements"]}
        hostile_border = [s for s in border if self.across[self.S[s].cell] in F["hostile"] and s not in passes]
        for s in sorted(hostile_border, key=lambda s: (s not in disputed, -self.S[s].population))[:2]:
            other = self.across[self.S[s].cell]
            year, ev = self.acquired(s, cid)
            war = self.first_war_with(cid, other, max(year, self.tech_start.get(tech, year) - 40) if modern_kind else year)
            built = min(self.T - 1, max(year, (war.end_year or war.year) if war else year) + r.randint(0, 10))
            made.append(self.add_installation("base" if modern_kind else "border_fort", cid,
                                              self.near_cell(self.S[s].cell, cid, salt=2), s, built,
                                              cause=war.id if war and war.year <= built else ev,
                                              purpose="disputed" if s in disputed else "frontier", facing=other))
        # ports
        ports = sorted(F["ports"], key=lambda s: -self.S[s].population)
        navy = next((f for f in forces if f["kind"] in ("navy", "fleet", "coast_guard")), None)
        if has_navy and ports and navy:
            bases = [ports[0]]
            if len(ports) >= 4 and (doc["primary"] in ("naval_supremacy", "expeditionary") or F["gdp_rank"] <= 2):
                far = max(ports[1:], key=lambda s: math.dist(self.geo.mesh.points[self.S[s].cell], self.geo.mesh.points[self.S[ports[0]].cell]))
                bases.append(far)
            for i, s in enumerate(bases):
                year, ev = self.acquired(s, cid)
                built = max(year, navy["founded"]) + (0 if i == 0 else r.randint(10, 80))
                made.append(self.add_installation("naval_base", cid, self.near_cell(self.S[s].cell, cid, coastal=True, salt=3 + i), s,
                                                  min(self.T - 2, built), cause=navy["founding"].get("event", -1) if i == 0 else ev,
                                                  purpose="fleet_base"))
        if "ships" in F["produce"] and ports:
            yard = next((s for s in ports if "shipbuilding" in self.pres.settlements.get(str(s), {}).get("industries", [])), ports[0])
            year, ev = self.acquired(yard, cid)
            made.append(self.add_installation("shipyard", cid, self.near_cell(self.S[yard].cell, cid, coastal=True, salt=4), yard,
                                              min(self.T - 1, year + r.randint(5, 60)), cause=ev, purpose="build_ships"))
        if "arms" in F["produce"] or "machinery" in F["produce"]:
            towns = [s for s in sett if "manufacturing" in self.pres.settlements.get(str(s), {}).get("industries", [])
                     or "iron" in self.pres.settlements.get(str(s), {}).get("resources", [])]
            town = (towns or [cap])[0]
            year, ev = self.acquired(town, cid)
            ind_year = F["industrial"][0]
            built = (ind_year + r.randint(0, 20)) if ind_year and tech not in PREMODERN else year + r.randint(10, 80)
            made.append(self.add_installation("arsenal", cid, self.near_cell(self.S[town].cell, cid, salt=5), town,
                                              min(self.T - 1, max(year, built)), cause=F["industrial"][1] if ind_year else ev, purpose="make_arms"))
        if tech not in ("ancient", "post_collapse") and (tech != "medieval" or F["model"] == "centralised"):
            univ = [s for s in sett if any(self.hist.landmarks[i].type in ("university", "academy") for i in self.S[s].landmarks)]
            town = cap if cap in sett else (univ or sett)[0]
            made.append(self.add_installation("academy", cid, self.near_cell(self.S[town].cell, cid, salt=6), town, self.T - 1,
                                              purpose="train_officers", undated=True))
        air = next((f for f in forces if f["kind"] in ("air_force", "airship_corps")), None)
        if air:
            masts = [s for s in sett if any(self.hist.landmarks[i].type == "airship_mast" for i in self.S[s].landmarks)]
            sites = [masts[0] if masts else cap]
            if hostile_border and tech == "modern":
                sites.append(hostile_border[0])
            for i, s in enumerate(dict.fromkeys(sites)):
                made.append(self.add_installation("airfield" if air["kind"] == "air_force" else "airship_base", cid,
                                                  self.near_cell(self.S[s].cell, cid, salt=7 + i), s,
                                                  min(self.T - 1, air["founded"] + (0 if i == 0 else r.randint(5, 40))), purpose="air_base"))
        if tech in ("early_modern", "industrial", "modern", "future"):
            interior = self.interior_cell(cid, r)
            if interior is not None:
                made.append(self.add_installation("training_ground", cid, interior, self.nearest_town(interior, cid),
                                                  self.T - 1, purpose="train_troops", undated=True))
        if tech in ("industrial", "modern", "future"):
            deg = Counter()
            for rd in self.pres.roads:
                for s in (rd["from"], rd["to"]):
                    if s in sett and s != cap:
                        deg[s] += 1
            hub = deg.most_common(1)[0][0] if deg else None
            if hub is not None:
                made.append(self.add_installation("depot", cid, self.near_cell(self.S[hub].cell, cid, salt=9), hub, self.T - 1, purpose="supply", undated=True))
        if tech in ("early_modern", "industrial", "modern") and has_navy and ports and (F["hostile"] or len(ports) >= 3):
            s = ports[0]
            made.append(self.add_installation("coastal_battery", cid, self.near_cell(self.S[s].cell, cid, coastal=True, salt=10), s,
                                              self.T - 1, purpose="guard_coast", undated=True))
        if "strategic_forces" in kinds:
            interior = self.interior_cell(cid, r, salt=1)
            if interior is not None:
                made.append(self.add_installation("strategic", cid, interior, self.nearest_town(interior, cid), self.T - 1, purpose="deterrent", undated=True))
        if tech == "future":
            ports_space = [s for s in sett if any(self.hist.landmarks[i].type == "spaceport" for i in self.S[s].landmarks)]
            s = (ports_space or [cap])[0]
            made.append(self.add_installation("orbital_command", cid, self.near_cell(self.S[s].cell, cid, salt=11), s, self.T - 1,
                                              purpose="orbit", undated=True))
        if tech in ("modern", "future", "industrial"):
            for i, s in enumerate([cap] + [x for x in sorted(sett, key=lambda x: -self.S[x].population) if x != cap][:1]):
                made.append(self.add_installation("base", cid, self.near_cell(self.S[s].cell, cid, salt=12 + i), s, self.T - 1, purpose="garrison", undated=True))
        if tech == "post_collapse":
            made.append(self.add_installation("stronghold", cid, self.near_cell(self.S[cap].cell, cid, salt=13), cap,
                                              max(self.C[cid].founded, self.T - r.randint(10, 80)), purpose="hold_town"))
        # castles of the great houses
        if F["model"] == "feudal" or tech in ("ancient", "medieval"):
            houses = [f for f in self.families if f["country"] == cid and f["kind"] == "noble" and 0 <= f["seat"] and f["seat"] in sett]
            for fam in sorted(houses, key=lambda f: (f["status"] == "extinct", f["founded"]))[:3]:
                s = fam["seat"]
                made.append(self.add_installation("castle", cid, self.near_cell(self.S[s].cell, cid, salt=14 + fam["id"]), s,
                                                  min(self.T - 1, max(self.S[s].founded, fam["founded"] + r.randint(0, 30))), family=fam["id"],
                                                  cause=(fam.get("origin") or {}).get("event", -1), purpose="seat",
                                                  name_spec={"kind": "castle", "family": fam["id"], "settlement": s}))
        # dates for the installations given placeholder years (T-1): founded with the forces that use them
        for inst in made:
            if inst.pop("undated", False):
                inst["built"] = self.date_installation(inst, forces, F, r)
        return made

    def date_installation(self, inst: dict, forces: list[dict], F: dict, r: Rng) -> int:
        kind = inst["kind"]
        sid = inst["settlement"]
        year, ev = self.acquired(sid, F["cid"]) if sid >= 0 else (self.C[F["cid"]].founded, -1)
        users = {"academy": ("army", "standing_army", "royal_host", "planetary_defence"), "training_ground": ("army", "standing_army", "planetary_defence"),
                 "depot": ("army", "planetary_defence"), "coastal_battery": ("navy", "fleet"), "strategic": ("strategic_forces",),
                 "orbital_command": ("orbital_fleet", "planetary_defence"), "base": ("army", "planetary_defence"),
                 "stronghold": ()}.get(kind, ())
        f = next((x for x in forces if x["kind"] in users), None)
        start = max(year, f["founded"] if f else year)
        if kind == "academy":
            tech_from = {"early_modern": self.tech_start.get("early_modern", start), "industrial": self.tech_start.get("industrial", start)}
            start = max(start, min(tech_from.values()) if tech_from else start)
        if kind in ("coastal_battery", "base", "depot", "training_ground"):
            start = max(start, self.tech_start.get(self.tech, start) - r.randint(0, 40))
        return int(min(self.T - 1, start + r.randint(0, 25)))

    def first_war_with(self, a: int, b: int, after: int):
        """The first war between two states that began after a year (what made a frontier worth fortifying)."""
        for w in self.wars:
            sides = self.sides(w)
            if w.year >= after and ((a in sides[0] and b in sides[1]) or (a in sides[1] and b in sides[0])):
                return w
        return None

    def interior_cell(self, cid: int, r: Rng, salt: int = 0) -> int | None:
        cells = [c for c in range(self.geo.mesh.n) if self.territory[c] == cid and self.geo.water[c] == 0]
        if not cells:
            return None
        towns = {self.S[s].cell for s in self.P[str(cid)]["settlements"]}
        cand = sorted((c for c in cells if c not in towns), key=lambda c: (-self.border_dist[c], c))
        if not cand:
            return None
        return cand[min(len(cand) - 1, salt * 3 + r.randint(0, min(4, len(cand) - 1)))]

    def nearest_town(self, cell: int, cid: int) -> int:
        pts = self.geo.mesh.points
        towns = self.P[str(cid)]["settlements"]
        return min(towns, key=lambda s: math.dist(pts[self.S[s].cell], pts[cell])) if towns else -1

    def installation_history(self, inst: dict) -> None:
        sid = inst["settlement"]
        cid = inst["country"]
        h = inst["history"]
        h.append({"year": inst["built"], "kind": "built", "event": inst["cause"], "country": inst["builder"]})
        if sid < 0:
            return
        s = self.S[sid]
        for pid, start, ev in s.owners:
            if start > inst["built"] and ev >= 0:
                h.append({"year": start, "kind": "captured", "event": ev, "country": pid})
        for ev in self.E:
            if ev.type == "battle" and ev.location and ev.location.get("id") == sid and ev.year > inst["built"]:
                h.append({"year": ev.year, "kind": "sacked" if ev.data.get("sacked") else "besieged", "event": ev.id})
        if inst["landmark"] >= 0:
            lm = self.hist.landmarks[inst["landmark"]]
            for ev in self.E:
                if ev.type == "landmark_rebuilt" and any(p["kind"] == "landmark" and p["id"] == lm.id for p in ev.participants):
                    h.append({"year": ev.year, "kind": "rebuilt", "event": ev.id})
            if lm.status != "standing":
                inst["status"] = "ruined"
                h.append({"year": lm.status_year or self.T, "kind": "destroyed", "event": lm.status_event})
        if s.ruined is not None:
            inst["status"] = "ruined"
            h.append({"year": s.ruined, "kind": "destroyed", "event": s.ruin_event})
        # obsolete kinds in later ages
        obsolete = {"fortress": "industrial", "castle": "early_modern", "pass_fort": "industrial", "border_fort": "modern"}.get(inst["kind"])
        if obsolete and inst["status"] == "active" and obsolete in self.tech_start and self.tech_start[obsolete] < self.T \
                and inst["built"] < self.tech_start[obsolete]:
            y = self.tech_start[obsolete] + self.rng.child("decom", inst["id"]).randint(5, 40)
            if y < self.T:
                inst["status"] = "decommissioned"
                inst["now"] = {"fortress": "museum", "castle": "residence" if inst["family"] >= 0 and self.families[inst["family"]]["status"] != "extinct" else "museum",
                               "pass_fort": "mountain_school", "border_fort": "barracks"}[inst["kind"]]
                h.append({"year": y, "kind": "decommissioned", "event": -1})
        elif inst["status"] == "active":
            mods = [t for t in TECH_ORDER if t in self.tech_start and inst["built"] < self.tech_start[t] < self.T]
            if mods:
                h.append({"year": self.tech_start[mods[-1]] + self.rng.child("modern", inst["id"]).randint(2, 20), "kind": "modernised", "event": -1})
        if inst["kind"] == "castle" and inst["family"] >= 0 and self.families[inst["family"]]["status"] == "extinct" and inst["status"] == "active":
            inst["status"] = "abandoned"
            ended = self.families[inst["family"]].get("ended") or self.T - 1
            h.append({"year": min(self.T, ended + 1), "kind": "abandoned", "event": -1})
        owner = self.hist.owner_at(sid, self.T)
        if owner != cid and owner >= 0:
            inst["country"] = owner
        h.sort(key=lambda x: (x["year"], x["kind"] != "built"))
        inst["history"] = [x for x in h if x["year"] <= self.T]

    # ------------------------------------------------------------------ 7. equipment
    def catalogue(self) -> list[str]:
        tech = self.tech
        keys = [k for k, v in EQUIPMENT.items() if v[3] == tech]
        if tech == "post_collapse":
            keys += list(RELICS)
        out = []
        for k in keys:
            flags = EQUIPMENT[k][10]
            if "fantasy" in flags and self.setting.key != "high_fantasy":
                continue
            if "steampunk" in flags and self.setting.key != "steampunk":
                continue
            out.append(k)
        return out

    def gen_year(self, key: str, cid: int, r: Rng, wealth: float = 1.0) -> tuple[int, int, int] | None:
        """(year the line began, year of the current model, model number) for a country's design of this kind."""
        y = self._line_start(key, cid, r)
        if y is None:
            return None
        if key in RELICS and self.tech == "post_collapse":
            return y, y, 1
        L = LIFESPAN[self.tech]
        intro = y
        if self.T - y > 0.6 * L:
            lag = r.uniform(0.05, 0.7 if wealth > 0.7 else 1.3) * L
            intro = max(y, int(self.T - lag))
        return y, intro, 1 + int((intro - y) / (0.7 * L))

    def _line_start(self, key: str, cid: int, r: Rng) -> int | None:
        label, cat, dom, tech, gen, good, *_ = EQUIPMENT[key]
        start = self.tech_start.get(tech)
        if start is None:
            return None
        if key in RELICS and self.tech == "post_collapse":
            start = self.tech_start.get("modern", start)
            end = self.tech_start.get("post_collapse", self.T)
        else:
            end = self.T
        span = max(1, end - start)
        frac = {1: 0.05, 2: 0.45, 3: 0.78}[gen] + r.uniform(0, 0.12)
        y = start + int(span * frac)
        c = self.C[cid]
        if good in ("machinery", "vehicles", "electronics", "chemicals") and tech in ("industrial", "modern", "future") \
                and "industrialisation" in self.setting.special:
            ind = self.hist.industrial.get(str(cid))
            if not ind:
                return None
            y = max(y, ind[0] + r.randint(2, 12))
        y = max(y, c.founded + 1)
        return y if y <= min(end, self.T) else None

    def maker_for(self, cid: int, good: str, prefer_state: bool) -> dict:
        firms = [f for f in self.firms if f["country"] == cid and f["kind"] in ("company", "guild")
                 and (good in FIRM_GOODS.get(f.get("industry", ""), ()) or f.get("good") == good)]
        if firms and not prefer_state:
            f = max(firms, key=lambda x: x.get("turnover", 0))
            return {"firm": f["id"]}
        ars = [i for i in self.installations if i["country"] == cid and i["kind"] in (("shipyard",) if good == "ships" else ("arsenal",))]
        if ars:
            return {"installation": ars[0]["id"]}
        if firms:
            return {"firm": max(firms, key=lambda x: x.get("turnover", 0))["id"]}
        return {}

    def equipment(self, facts: dict[int, dict], docs: dict[int, dict], forces_by: dict[int, list]) -> None:
        r = self.rng.child("equipment")
        tech = self.tech
        cat = self.catalogue()
        wages = {}
        for cid in self.alive:
            F = facts[cid]
            wages[cid] = max(1e-6, F["budget"] * (0.45 if tech not in PREMODERN else 0.6) / max(1, F["personnel"]))
        designs_by_key: dict[str, list[dict]] = defaultdict(list)
        for key in cat:
            label, ecat, dom, etech, gen, good, service, per, cost, upkeep, flags = EQUIPMENT[key]
            producers = []
            for cid in self.alive:
                F = facts[cid]
                if key in RELICS and tech == "post_collapse":
                    if self.C[cid].founded < self.tech_start.get("post_collapse", self.T):
                        producers.append((1.0, cid))
                    continue
                sup = F["produce"].get(good, 0.0)
                if sup <= 0:
                    continue
                if "horses" in flags and "horses" not in F["resources"]:
                    continue
                if "deterrence" in flags and "deterrence" not in {docs[cid]["primary"], *docs[cid]["secondary"]}:
                    continue
                if "blue_water" in flags and not (len(F["ports"]) >= 3 and (F["gdp_rank"] <= 3 or docs[cid]["primary"] == "naval_supremacy")):
                    continue
                if "great_power" in flags and F["gdp_rank"] > (2 if len(self.alive) >= 10 else 1):
                    continue
                producers.append((sup, cid))
            producers.sort(key=lambda x: (-x[0], x[1]))
            for _, cid in producers[:DESIGNERS_PER_ITEM]:
                rr = r.child(key, cid)
                g = self.gen_year(key, cid, rr, _clamp(1.25 - facts[cid]["pc_rank"], 0.35, 1.25))
                if g is None:
                    continue
                d = {"id": len(self.designs), "key": key, "category": ecat, "domain": dom, "generation": gen, "country": cid,
                     "introduced": g[1], "line_since": g[0], "model": g[2], "service": service, "upkeep": upkeep, "unit_cost": cost, "maker": self.maker_for(cid, good, tech not in PREMODERN and rr.random() < 0.35),
                     "users": [], "exports": [], "produced": 0, "status": "in service", "replaced_by": -1, "wars": [],
                     "relic": key in RELICS and tech == "post_collapse",
                     "name_spec": {"key": key, "culture": self.C[cid].culture, "country": cid, "salt": rr.randint(0, 99)}}
                self.designs.append(d)
                designs_by_key[key].append(d)
        # war beasts: trained from the country's own wildlife
        if self.wl is not None and tech in ("ancient", "medieval", "early_modern"):
            fantasy = self.setting.key in ("high_fantasy",)
            for sp in self.wl.species:
                beast = WAR_BEASTS.get(sp.get("likeness", ""))
                if not beast or (beast[1] and not fantasy) or sp.get("size", {}).get("class") not in ("large", "huge"):
                    continue
                for cid, share in (sp.get("countries") or [])[:1]:
                    if cid not in facts or share < 0.2:
                        continue
                    rr = r.child("beast", sp["id"])
                    y = max(self.C[cid].founded + rr.randint(5, 80), self.tech_start.get(self.tech_at(self.C[cid].founded), 1))
                    if y >= self.T:
                        continue
                    d = {"id": len(self.designs), "key": "war_beast", "category": "war_beast", "domain": "land", "generation": 1,
                         "country": cid, "introduced": y, "service": "army", "upkeep": 4, "unit_cost": 40.0 if sp["size"]["class"] == "huge" else 8.0,
                         "maker": {}, "users": [], "exports": [], "produced": 0, "status": "in service", "replaced_by": -1, "wars": [],
                         "species": sp["id"], "beast": beast[0], "relic": False,
                         "name_spec": {"key": "war_beast", "species": sp["id"], "culture": self.C[cid].culture, "country": cid}}
                    self.designs.append(d)
                    designs_by_key["war_beast:%d" % sp["id"]].append(d)
        # what each country fields
        for cid in self.alive:
            F = facts[cid]
            rr = r.child("inventory", cid)
            forces = forces_by[cid]
            services = {f["service"] for f in forces if f["group"] != "agency"}
            if {"levy"} & services:
                services.add("army")
            pers = self.out[str(cid)]["personnel"]
            split = pers["split"]
            wealth = _clamp(1.25 - F["pc_rank"], 0.35, 1.25)
            if F["at_war"]:
                wealth *= 1.1
            for key in list(designs_by_key):
                ds = designs_by_key[key]
                if not ds:
                    continue
                k0 = ds[0]
                if k0["service"] not in services and not (k0["service"] == "strategic" and "strategic" in services):
                    continue
                if k0["service"] == "navy" and not F["ports"]:
                    continue
                if key.startswith("war_beast:"):
                    if k0["country"] != cid:
                        continue
                    cands = ds
                else:
                    label, ecat, dom, etech, gen, good, service, per, cost, upkeep, flags = EQUIPMENT[k0["key"]]
                    if "deterrence" in flags and "deterrence" not in {docs[cid]["primary"], *docs[cid]["secondary"]}:
                        continue
                    if ("great_power" in flags or "blue_water" in flags) and not any(d["country"] == cid for d in ds):
                        if F["gdp_rank"] > 3 or len(F["ports"]) < 3:
                            continue
                    if "expeditionary" in flags and "expeditionary" not in {docs[cid]["primary"], *docs[cid]["secondary"]} and not F["colonies"]:
                        continue
                    own = [d for d in ds if d["country"] == cid]
                    if own:
                        cands = own
                    else:
                        friends = [d for d in ds if self.stance.get((cid, d["country"])) not in ("hostile", "war", "tense")]
                        friends.sort(key=lambda d: (self.stance.get((cid, d["country"])) != "allied",
                                                    not any(p.get("country") == d["country"] for p in F["st"]["partners"]),
                                                    d["country"]))
                        cands = friends[:1] or ds[:1]
                d = cands[0]
                share = split.get(d["service"], split.get("army", 0.6) if d["service"] in ("levy", "marines", "special") else 0.0)
                if d["service"] == "strategic":
                    share = 1.0
                svc = pers["active"] * share
                per = 0 if key.startswith("war_beast:") else EQUIPMENT[d["key"]][7]
                if key.startswith("war_beast:"):
                    huge = d["unit_cost"] > 20
                    qty = max(3, int(svc / 1000 * (0.15 if huge else 6) * rr.uniform(0.5, 1.2)))
                    sp = self.wl.species[d["species"]] if self.wl is not None else {}
                    qty = min(qty, (40 if sp.get("kind") == "magic" else 300) if huge else 2500)
                elif per == 0:
                    qty = int(svc * 1.25 * (0.7 if d["key"] in ("body_armour", "exo_armour") and wealth < 0.7 else 1.0))
                elif d["service"] == "strategic":
                    qty = max(4, int(per * wealth * rr.uniform(0.6, 1.4)))
                else:
                    qty = int(svc / 1000 * per * wealth * rr.uniform(0.7, 1.3))
                if qty <= 0:
                    continue
                since = max(d["introduced"] + (0 if d["country"] == cid else rr.randint(1, 8)), self.C[cid].founded + 1)
                if since > self.T:
                    continue
                age = self.T - since
                op = _clamp(0.93 - 0.04 * (d["upkeep"] - 1) - 0.2 * (1 - min(1.0, wealth)) - 0.15 * age / LIFESPAN[tech]
                            - (0.25 if d["relic"] else 0.0) + (0.05 if F["at_war"] else 0.0), 0.2, 0.97)
                source = "domestic" if d["country"] == cid else "import"
                d["users"].append({"country": cid, "quantity": qty, "operational": round(op, 2), "since": since, "source": source})
                if source == "import":
                    d["exports"].append([cid, since, qty])
            # a newer kind of equipment pushes the older one into reserve
            fielded = {d["key"]: d["id"] for d in self.designs if any(u["country"] == cid for u in d["users"])}
            for new, old in REPLACES.items():
                if new in fielded and old in fielded:
                    od, nd = self.designs[fielded[old]], self.designs[fielded[new]]
                    nu = next(x for x in nd["users"] if x["country"] == cid)
                    for u in od["users"]:
                        if u["country"] == cid and nu["since"] >= u["since"]:
                            u["reserve"] = True
                            u["quantity"] = max(1, int(u["quantity"] * 0.6))
                            u["operational"] = round(_clamp(u["operational"] - 0.25, 0.1, 0.9), 2)
                            u["replaced_by"] = nd["id"]
                            if od["replaced_by"] < 0 and od["country"] == nd["country"]:
                                od["replaced_by"] = nd["id"]
        # production, status, replacement, wars of service
        for key, ds in designs_by_key.items():
            for d in ds:
                total = sum(u["quantity"] for u in d["users"])
                d["produced"] = int(total * (1.15 + 0.05 * d["upkeep"])) if total else 0
                if not d["users"]:
                    d["status"] = "retired" if d["replaced_by"] >= 0 else "prototype"
                elif all(u.get("reserve") for u in d["users"]):
                    d["status"] = "in reserve"
                elif d["replaced_by"] >= 0 or any(u.get("replaced_by") for u in d["users"]):
                    d["status"] = "being replaced"
                elif self.T - d["introduced"] <= 10 and not d["relic"]:
                    d["status"] = "in production"
                if d["relic"]:
                    d["status"] = "salvaged" if d["users"] else "lost"
                users = {u["country"]: u["since"] for u in d["users"]}
                for w in self.wars:
                    if w.year < d["introduced"]:
                        continue
                    sides = sum(self.sides(w), [])
                    if any(c in users and users[c] <= (w.end_year or self.T) for c in sides):
                        d["wars"].append(w.id)
                d["wars"] = d["wars"][-6:]
        # procurement programmes
        for d in self.designs:
            for u in d["users"]:
                cid = u["country"]
                rr = r.child("programme", d["id"], cid)
                cause = self.programme_cause(cid, u["since"])
                dur = max(1, int(rr.uniform(2, 9) if tech not in PREMODERN else rr.uniform(1, 4)))
                cost = u["quantity"] * d["unit_cost"] * wages[cid]
                end = u["since"] + dur
                status = "completed" if end <= self.T else "under way"
                crises = [ev for ev in self.events_by_country[cid] if ev.type == "economic_crisis" and u["since"] <= ev.year <= min(end, self.T)]
                if crises and status == "under way":
                    status = "delayed"
                supplier = d["country"]
                if supplier != cid and self.stance.get((cid, supplier)) in ("hostile", "war", "tense"):
                    status = "embargoed" if status != "completed" else status
                self.programmes.append({"id": len(self.programmes), "country": cid, "design": d["id"], "supplier": supplier,
                                        "maker": d["maker"], "start": u["since"], "end": end if end <= self.T else None,
                                        "quantity": u["quantity"], "cost": _r(cost), "status": status, "cause": cause,
                                        "licence": supplier != cid and d["key"] in EQUIPMENT and bool(facts[cid]["produce"].get(EQUIPMENT[d["key"]][5])) and rr.random() < 0.7,
                                        "crisis": crises[0].id if crises else -1, "reserve": bool(u.get("reserve"))})

    def programme_cause(self, cid: int, year: int) -> int:
        best = -1
        for w in self.wars:
            if cid in sum(self.sides(w), []) and year - 12 <= (w.end_year or self.T) <= year:
                best = w.id
        return best

    # ------------------------------------------------------------------ 8. people in command
    def candidates(self, cid: int, used: set[int], agency: bool = False) -> list[int]:
        T = self.T
        lo, hi = (34, 68) if self.tech not in PREMODERN else (24, 62)
        pool = []
        for p in self.people:
            if p["died"] is not None or p["country"] != cid or p["id"] in used:
                continue
            age = T - p["born"]
            if not (lo <= age <= hi) or p["title"] in ("monarch", "heir", "consort", "pretender", "prince"):
                continue
            occ = p["occupation"]
            score = {"officer": 4, "general": 5, "captain": 4, "knight": 4, "lord": 2.5, "noble": 2, "landholder": 2, "landowner": 1.5,
                     "veteran": 1.5}.get(occ, 0)
            if agency and occ in ("official", "diplomat", "lawyer", "politician"):
                score = 3
            if score <= 0:
                continue
            pool.append((-score, -(age if age < 60 else 60), p["id"]))
        return [x[2] for x in sorted(pool)]

    def command(self, F: dict, forces: list[dict], reforms: list[dict], installs: list[dict]) -> None:
        cid = F["cid"]
        r = self.rng.child("command", cid)
        T = self.T
        group = tech_group(self.tech)
        order = sorted(forces, key=lambda f: (f["group"] == "agency", -(f["personnel"].get("active") or f["personnel"].get("reserve") or 0)))
        academy = next((i for i in installs if i["kind"] == "academy"), None)
        posts = []
        for f in order:
            agency = f["group"] == "agency"
            cands = self.candidates(cid, self.used_people, agency)
            if not cands:
                continue
            pid = cands[0] if r.random() < 0.7 or len(cands) == 1 else cands[1]
            self.used_people.add(pid)
            title = LEADER_TITLE[group].get(f["kind"], "Commander")
            if f["kind"] == "army" and group == "modern":
                title = "Chief of the General Staff" if F["model"] == "centralised" and r.random() < 0.5 else "Chief of the Army"
            f["leader"], f["leader_title"] = pid, title
            since = max(self.people[pid]["born"] + (30 if group == "modern" else 22), T - r.randint(0, 9))
            since = min(T, since)
            posts.append((pid, f, since))
        if academy is not None:
            cands = self.candidates(cid, self.used_people)
            if cands:
                pid = cands[0]
                self.used_people.add(pid)
                academy["commandant"] = pid
                posts.append((pid, {"id": -1, "kind": "academy", "academy": academy["id"]}, max(self.people[pid]["born"] + 35, T - r.randint(0, 6))))
        for pid, f, since in posts:
            p = self.people[pid]
            rr = r.child("career", pid)
            join = p["born"] + rr.randint(17, 22)
            if academy is not None and academy["built"] <= join:
                self.career(pid, join, "graduated", installation=academy["id"])
                academy.setdefault("graduates", []).append(pid)
            elif f.get("id", -1) >= 0:
                self.career(pid, join, "joined", force=f["id"])
            served = [w for w in F["wars"] if join <= w["war"].year <= T and (w["result"] != "ongoing" or True)]
            for w in served[-3:]:
                self.career(pid, w["war"].year, "served", war=w["war"].id)
                if w["result"] == "won" and rr.random() < 0.6:
                    self.career(pid, w["end"], "decorated", war=w["war"].id, decoration="campaign")
            garrisons = [i for i in installs if i["kind"] in ("fortress", "naval_base", "base", "border_fort", "pass_fort", "airfield")
                         and i["status"] == "active" and i["built"] < since - 4]
            if garrisons and since - join > 12:
                g = garrisons[rr.randint(0, len(garrisons) - 1)]
                self.career(pid, max(join + 8, since - rr.randint(3, 10)), "commanded", installation=g["id"])
            if f.get("id", -1) >= 0:
                self.career(pid, since, "appointed", force=f["id"], title=f["leader_title"])
                self.careers.setdefault(pid, {"post": None, "entries": []})["post"] = {"force": f["id"], "title": f["leader_title"], "since": since}
            else:
                self.career(pid, since, "appointed", installation=f["academy"], title="Commandant")
                self.careers.setdefault(pid, {"post": None, "entries": []})["post"] = {"installation": f["academy"], "title": "Commandant", "since": since}
        # reformers of the past
        for x in reforms:
            if x["reformer"] >= 0:
                self.career(x["reformer"], x["year"], "reformed", reform_year=x["year"], war=x.get("cause") if x.get("cause", -1) >= 0 and self.E[x["cause"]].type == "war" else None)
        # the head of state commands in chief
        head = self.P[str(cid)].get("head_of_state", -1)
        F["commander_in_chief"] = self.fig_person(head) if head >= 0 else -1

    # ------------------------------------------------------------------ 9. intelligence
    def intelligence(self, F: dict, forces: list[dict], facts: dict) -> None:
        cid = F["cid"]
        r = self.rng.child("intel", cid)
        T = self.T
        agencies = [f for f in forces if f["group"] == "agency"]
        if not agencies:
            return
        main = next((a for a in agencies if a["kind"] in ("foreign_intel", "spymaster", "military_intel", "watchers")), agencies[0])
        home = next((a for a in agencies if a["kind"] in ("internal_security", "secret_police", "inquisition")), main)
        failures, ops, scandals = [], [], []
        for w in F["wars"]:
            ev = w["war"]
            if ev.year >= main["founded"] and w["side"] == 1:
                first = self.battles_of[ev.id][:1]
                if first and first[0].data.get("victor") not in self.sides(ev)[1]:
                    failures.append(self.chronicle(ev.year, cid, "intel_failure", [ev.id], 2, agency=main["id"], war=ev.id))
        for other in F["hostile"]:
            for ev in self.events_by_country[other]:
                if ev.type in ("revolt", "civil_war", "secession") and ev.year >= main["founded"] and T - ev.year <= 250 and r.random() < 0.3:
                    ops.append(self.chronicle(ev.year, cid, "covert_op", [ev.id], 1, agency=main["id"], target=other))
        rivals = [o for o in F["hostile"] if o in facts and any(f["group"] == "agency" for f in self.forces if f["country"] == o)]
        for other in rivals:
            since = max(main["founded"], self.C[other].founded)
            span = T - since
            n = int(span / 90 + r.random())
            for k in range(min(3, n)):
                y = since + r.randint(0, max(1, span - 1))
                scandals.append(self.chronicle(y, cid, "spy_scandal", [], 1 if k else 2, agency=home["id"], target=other))
        if home is not main and home["kind"] in ("secret_police", "inquisition"):
            for ev in F["upheavals"]:
                if ev.year >= home["founded"]:
                    self.chronicle(ev.year + r.randint(0, 2), cid, "crackdown", [ev.id], 2, agency=home["id"])
        recent_bad = [x for x in failures + scandals if T - x["year"] <= 30]
        for a in agencies:
            if a["kind"] in ("secret_police", "inquisition") or (a["kind"] == "internal_security" and F["gov"] in AUTHORITARIAN):
                a["reputation"] = "feared"
            elif any(x.get("agency") == a["id"] for x in recent_bad):
                a["reputation"] = "discredited"
            elif F["pc_rank"] <= 0.4 and T - a["founded"] > 40:
                a["reputation"] = "respected"
            else:
                a["reputation"] = "obscure"
            gov = F["gov"]
            a["politics"] = ("instrument" if gov in AUTHORITARIAN else "junta" if gov == "military_junta" else
                             "oversight" if gov in ("republic", "federal_republic", "constitutional_monarchy") else "crown" if gov in MONARCHIES else "council")
            if any(ev.type == "coup" for ev in F["upheavals"]):
                a["politics"] = "state_within_state" if a["kind"] in ("military_intel", "secret_police") else a["politics"]
        # what the main agency believes about its rivals: estimates, not the truth
        quality = _clamp(0.35 + 0.4 * (1 - F["pc_rank"]) + 0.002 * (T - main["founded"]) - 0.08 * len(failures), 0.15, 0.9)
        est = []
        for other in sorted(set(F["hostile"]) | {o for o in self.alive if self.stance.get((cid, o)) == "war"})[:4]:
            if other not in facts:
                continue
            true = facts[other]["personnel"]
            sigma = 0.6 * (1 - quality) + 0.05
            err = r.gauss_clamped(0.0, sigma, -0.7, 1.5)
            mid = true * (1 + err)
            est.append({"country": other, "low": int(mid * (1 - sigma)), "high": int(mid * (1 + sigma)),
                        "confidence": "high" if sigma < 0.18 else "moderate" if sigma < 0.35 else "low"})
        main["estimates"] = est
        main["quality"] = round(quality, 2)

    # ------------------------------------------------------------------ 10. war records
    def war_record(self, w) -> dict:
        r = self.rng.child("war", w.id)
        tech = self.tech_at(w.year)
        att, dfn = self.sides(w)
        out = w.data.get("outcome") or {}
        ongoing = w.id in self.active_wars or not out
        end = w.end_year if w.end_year is not None else self.T
        battles = self.battles_of[w.id]
        sides = []
        for role, members in (("attackers", att), ("defenders", dfn)):
            forces = {}
            for c in members:
                if c >= len(self.C):
                    continue
                pop = self.country_pop_at(c, w.year)
                gov = self.gov_at(c, w.year)
                forces[str(c)] = int(pop * TECH[tech]["mobilisation"] * GOVERNMENTS.get(gov, {}).get("military", 1.0) * 1.4)
            sides.append({"role": role, "countries": members, "forces": forces, "commanders": [], "killed": 0, "wounded": 0,
                          "disease": 0, "losses": []})
        tally = [Counter(), Counter()]
        records = []
        for b in battles:
            victor = b.data.get("victor")
            vside = 0 if victor in att else 1
            cas = int(b.data.get("casualties", 0))
            loc = b.location["id"] if b.location else -1
            naval = False
            if loc >= 0 and str(loc) in self.pres.settlements and "port" in self.pres.settlements[str(loc)].get("roles", []):
                naval = r.child("naval", b.id).random() < 0.3
            kind = "siege" if b.data.get("sacked") else ("naval" if naval else "field")
            for p in b.participants:
                if p["kind"] == "figure" and "commander" in p.get("role", ""):
                    side = vside if p.get("role", "").startswith("victorious") else 1 - vside
                    tally[side][p["id"]] += 1
            sides[vside]["killed"] += int(cas * 0.35 * 0.3)
            sides[vside]["wounded"] += int(cas * 0.35 * 0.7)
            sides[1 - vside]["killed"] += int(cas * 0.65 * 0.35)
            sides[1 - vside]["wounded"] += int(cas * 0.65 * 0.65)
            records.append({"battle": b.id, "year": b.year, "kind": kind, "victor": vside, "casualties": cas})
        disease = {"ancient": 1.4, "medieval": 1.5, "early_modern": 1.2, "industrial": 0.5, "modern": 0.05, "future": 0.02,
                   "post_collapse": 0.8}[tech]
        for i, s in enumerate(sides):
            s["disease"] = int((s["killed"] + s["wounded"]) * disease * 0.5)
            s["commanders"] = [[self.fig_person(f), f, n] for f, n in tally[i].most_common(4)]
        # losses of equipment: the designs in service with each side at the time, or the arms of the age
        for i, s in enumerate(sides):
            mob = sum(s["forces"].values()) or 1
            rate = _clamp((s["killed"] + s["wounded"]) / mob, 0.01, 0.6)
            losses = []
            if tech == self.tech:
                for d in self.designs:
                    q = sum(u["quantity"] for u in d["users"] if u["country"] in s["countries"] and u["since"] <= end)
                    if q and d["category"] not in ("infantry_weapon", "armour", "strategic"):
                        n = int(q * rate * (0.6 if d["domain"] == "land" else 0.3) * r.uniform(0.5, 1.2))
                        if n > 0:
                            losses.append({"design": d["id"], "count": n})
            else:
                kit = TECH[tech]
                navals = sum(1 for x in records if x["kind"] == "naval" and x["victor"] != i)
                if navals:
                    losses.append({"label": kit["navy"], "count": max(1, int(navals * r.uniform(2, 9)))})
                if tech in ("ancient", "medieval", "early_modern"):
                    losses.append({"label": "horses", "count": int(mob * rate * 0.08)})
                if tech in ("early_modern", "industrial"):
                    losses.append({"label": "guns", "count": max(1, int(mob * rate * 0.004))})
            s["losses"] = sorted(losses, key=lambda x: -x["count"])[:6]
        civ = 0
        for b in battles:
            for cons in b.consequences:
                if cons.get("type") == "population_change":
                    civ += int(self.pop_at(cons["settlement"], b.year - 1) * -cons["change"])
        tr = self.treaty_of[w.id]
        transfers = [[x["settlement"], x["from"], x["to"]] for x in (tr.consequences if tr else []) if x.get("type") == "settlement_transfer"]
        dur = max(1, end - w.year)
        cost = {}
        for s in sides:
            for i, (c, mob) in enumerate(s["forces"].items()):
                pop = max(1.0, self.country_pop_at(int(c), w.year))
                cost[c] = round(min(2.5, dur * min(0.45, (mob / pop) * 4.0) * (1.0 if i == 0 else 0.5)), 2)
        debts = [c for c in cost if w.id in (self.EC.get(c, {}).get("budget", {}).get("debt_events") or [])]
        cause = w.data.get("cause", "")
        obj = {"claim": "claim", "succession": "succession", "religion": "faith", "resource": "resource", "conquest": "conquest",
               "border": "border", "opportunity": "opportunity"}.get(cause, "border")
        rec = {"war": w.id, "start": w.year, "end": None if ongoing else end, "tech": tech, "sides": sides, "battles": records,
               "civilians": civ, "transfers": transfers, "treaty": tr.id if tr else -1, "terms": (tr.data.get("terms") if tr else []) or [],
               "outcome": "ongoing" if ongoing else out.get("type", "dissolved"),
               "winner": 0 if out.get("winner") in att else 1 if out.get("winner") in dfn else -1,
               "objective": obj, "objective_data": {k: w.data[k] for k in ("settlements", "resource", "claimant") if k in w.data},
               "cost": cost, "debt": debts, "reforms": []}
        return rec

    # ------------------------------------------------------------------ 11. military culture
    def culture(self, F: dict, forces: list[dict], doc: dict) -> dict:
        cid, c = F["cid"], F["c"]
        r = self.rng.child("culture", cid)
        T = self.T
        tech = self.tech
        main = next((f for f in forces if f["group"] == "service"), None)
        won = [w for w in F["wars"] if w["result"] == "won"]
        lost = [w for w in F["wars"] if w["result"] == "lost"]
        big = sorted(F["wars"], key=lambda w: (-w["war"].importance, -len(self.battles_of[w["war"].id]), -w["war"].year))
        out: dict = {"decorations": [], "holidays": [], "memorials": [], "associations": [], "songs": [], "traditions": [],
                     "movements": []}
        # honours
        heroes = sorted((f for f in self.F if f.polity == cid and "general" in f.roles and f.deeds.get("battles_won", 0) >= 2),
                        key=lambda f: -f.deeds.get("battles_won", 0))
        founded = main["founded"] if main else c.founded
        if heroes:
            h = heroes[0]
            y = max(founded, (h.died or T - 1) + r.randint(1, 30))
            if y < T:
                out["decorations"].append({"kind": "valour", "founded": y, "figure": h.id, "name_spec": {"kind": "valour", "figure": h.id}})
        if not out["decorations"]:
            out["decorations"].append({"kind": "valour", "founded": min(T - 1, founded + r.randint(5, 60)),
                                       "name_spec": {"kind": "valour", "culture": c.culture, "concepts": list(DECORATION_KIND["valour"][1])}})
        ruler = self.ruler_at(cid, min(T - 1, founded + 10))
        out["decorations"].append({"kind": "merit", "founded": min(T - 1, founded + r.randint(0, 40)), "figure": ruler if ruler >= 0 else None,
                                   "name_spec": {"kind": "merit", "culture": c.culture, "country": cid, "concepts": list(DECORATION_KIND["merit"][1])}})
        for w in [x for x in big if x["result"] != "ongoing" and T - x["end"] <= 150][:2]:
            out["decorations"].append({"kind": "campaign", "founded": w["end"], "war": w["war"].id,
                                       "name_spec": {"kind": "campaign", "war": w["war"].id}})
        if tech in ("industrial", "modern", "future"):
            out["decorations"].append({"kind": "wound", "founded": max(founded, self.tech_start.get("industrial", founded) + r.randint(0, 30)),
                                       "name_spec": {"kind": "wound", "culture": c.culture, "concepts": list(DECORATION_KIND["wound"][1])}})
        out["decorations"] = [d for d in out["decorations"] if d["founded"] <= T]
        # holidays
        if main:
            out["holidays"].append({"kind": "forces_day", "since": main["founded"], "force": main["id"], "event": main["founding"].get("event", -1)})
        if won:
            best = max(won, key=lambda w: (w["war"].importance, len(w["won"]), w["war"].year))
            out["holidays"].append({"kind": "victory_day", "since": best["end"] + 1, "event": best["war"].id})
        grim = [w for w in big if w["result"] != "ongoing" and (w["war"].importance >= 4 or len(self.battles_of[w["war"].id]) >= 6)]
        if grim and tech in ("industrial", "modern", "future", "early_modern"):
            out["holidays"].append({"kind": "remembrance", "since": grim[0]["end"] + r.randint(1, 10), "event": grim[0]["war"].id})
        out["holidays"] = [h for h in out["holidays"] if h["since"] <= T]
        # memorials and cemeteries
        for l in self.hist.landmarks:
            if l.type == "monument" and l.cause_event >= 0 and self.E[l.cause_event].type in ("war", "battle", "treaty") \
                    and self.hist.owner_at(l.settlement, T) == cid:
                out["memorials"].append({"kind": "monument", "landmark": l.id, "settlement": l.settlement, "event": l.cause_event, "built": l.built})
        for w in grim[:2]:
            y = w["end"] + r.randint(2, 25)
            if y < T:
                out["memorials"].append({"kind": "memorial", "settlement": F["st"]["capital"], "event": w["war"].id, "built": y})
        soil = sorted((b for w in F["wars"] for b in self.battles_of[w["war"].id] if b.location
                       and self.hist.owner_at(b.location["id"], T) == cid and b.data.get("casualties", 0) > 2000),
                      key=lambda b: -b.data.get("casualties", 0))
        for b in soil[:2]:
            if tech in ("early_modern", "industrial", "modern", "future") or r.random() < 0.4:
                out["memorials"].append({"kind": "cemetery", "settlement": b.location["id"], "event": b.id, "built": b.year + r.randint(0, 15)})
        out["memorials"] = [m for m in out["memorials"] if m["built"] <= T]
        # veterans' associations and movements
        factions = [fa for fa in self.pres.factions if fa["country"] == cid and fa["kind"] in ("hawks", "revanchists")]
        for w in grim[:2] if tech not in ("ancient",) else []:
            y = w["end"] + r.randint(1, 8)
            if y >= T:
                continue
            kind = "brotherhood" if self.tech_at(w["war"].year) in ("ancient", "medieval", "early_modern") else "veterans"
            assoc = {"kind": kind, "founded": y, "event": w["war"].id, "result": w["result"],
                     "members": None, "stance": "revanchist" if w["result"] == "lost" else "patriotic",
                     "name_spec": {"kind": kind, "war": w["war"].id, "culture": c.culture}}
            vet = next((v for v in self.out[str(cid)]["personnel"]["veteran_wars"] if v[0] == w["war"].id), None)
            if vet:
                assoc["members"] = int(vet[1] * r.uniform(0.15, 0.4))
            out["associations"].append(assoc)
        for fa in factions:
            out["movements"].append({"faction": fa["id"], "kind": fa["kind"]})
        # songs
        songs_from = [w for w in big[:3]]
        for i, w in enumerate(songs_from[:2]):
            b = max(self.battles_of[w["war"].id], key=lambda b: b.data.get("casualties", 0), default=None)
            kind = "march" if w["result"] in ("won", "ongoing", "drawn") else "lament"
            out["songs"].append({"kind": kind, "year": w["war"].year + r.randint(0, 5), "event": b.id if b else w["war"].id,
                                 "name_spec": {"culture": c.culture, "concepts": SONG_CONCEPTS[r.randint(0, len(SONG_CONCEPTS) - 1)]}})
        if main and not out["songs"]:
            out["songs"].append({"kind": "march", "year": main["founded"] + r.randint(0, 30), "event": -1,
                                 "name_spec": {"culture": c.culture, "concepts": SONG_CONCEPTS[r.randint(0, len(SONG_CONCEPTS) - 1)]}})
        out["songs"] = [s for s in out["songs"] if s["year"] <= T]
        out["traditions"] = [t for t in sorted(F["traits"]) if t in TRADITION_BY_TRAIT][:3]
        out["benefits"] = tech
        # what people think of their soldiers
        score, why = 0.0, []
        recent_won = [w for w in won if T - w["end"] <= 80]
        recent_lost = [w for w in lost if T - w["end"] <= 60]
        coups = [ev for ev in F["upheavals"] if ev.type == "coup"]
        if recent_won:
            score += 1.0
            why.append(["victories", recent_won[-1]["war"].id])
        if recent_lost:
            score -= 1.0
            why.append(["defeats", recent_lost[-1]["war"].id])
        if coups:
            score -= 1.2
            why.append(["coup", coups[-1].id])
        if "martial" in F["traits"]:
            score += 0.8
            why.append(["martial", -1])
        if F["peace"] > 100:
            score -= 0.3
            why.append(["long_peace", -1])
        if F["at_war"]:
            score += 0.4
            why.append(["at_war", -1])
        label = ("feared" if coups and F["gov"] in ("military_junta", "one_party_state") else "revered" if score >= 1.5 else
                 "respected" if score >= 0.5 else "mistrusted" if score <= -0.8 else "indifferent")
        out["attitude"] = {"label": label, "score": round(score, 1), "reasons": why}
        return out

    # ------------------------------------------------------------------ 12. money and industry
    def finance(self, F: dict, forces: list[dict]) -> dict:
        cid = F["cid"]
        tech = self.tech
        total = F["budget"]
        gdp = max(1.0, F["gdp"])
        spending = F["spending"]
        state = sum(spending.values()) or 1.0
        if tech in PREMODERN:
            split = {"pay": 0.58, "upkeep": 0.27, "procurement": 0.12, "research": 0.0, "works": 0.03}
        elif tech == "industrial":
            split = {"pay": 0.45, "upkeep": 0.25, "procurement": 0.22, "research": 0.03, "works": 0.05}
        else:
            split = {"pay": 0.40, "upkeep": 0.28, "procurement": 0.22, "research": 0.06, "works": 0.04}
        if not F["produce"]:
            split["research"] = 0.0
        if F["pc_rank"] >= 0.66:
            split["procurement"] *= 0.7
        s = sum(split.values())
        split = {k: _r(total * v / s) for k, v in split.items()}
        progs = [p for p in self.programmes if p["country"] == cid]
        imports = Counter()
        domestic = imported = 0.0
        for p in progs:
            d = self.designs[p["design"]]
            value = p["cost"]
            if p["supplier"] == cid:
                domestic += value
            elif p["licence"]:
                domestic += value * 0.5
                imported += value * 0.5
                imports[p["supplier"]] += value * 0.5
            else:
                imported += value
                imports[p["supplier"]] += value
        exports = Counter()
        for p in self.programmes:
            if p["supplier"] == cid and p["country"] != cid:
                exports[p["country"]] += p["cost"]
        dep = imported / max(1.0, domestic + imported)
        top = imports.most_common(1)
        makers = sorted({(("firm", d["maker"]["firm"]) if "firm" in d["maker"] else ("installation", d["maker"].get("installation", -1)))
                         for d in self.designs if d["country"] == cid and d["maker"]}, key=lambda x: (x[0], x[1]))
        embargo = [p["id"] for p in progs if p["status"] == "embargoed"]
        stock_days = int({"attrition": 90, "territorial_defence": 60, "deterrence": 45}.get(self.out[str(cid)]["doctrine"]["primary"], 30)
                         * (1.3 if F["pc_rank"] <= 0.4 else 0.7 if F["pc_rank"] >= 0.66 else 1.0))
        return {"budget": _r(total), "share_gdp": round(total / gdp, 4), "share_state": round(total / state, 3), "split": split,
                "debt_events": (F["ec"].get("budget", {}).get("debt_events") or [])[-4:], "debt_ratio": F["ec"].get("budget", {}).get("debt_ratio"),
                "domestic": _r(domestic), "imported": _r(imported), "dependence": round(dep, 2),
                "top_supplier": top[0][0] if top else -1, "suppliers": [[c, _r(v)] for c, v in imports.most_common(4)],
                "customers": [[c, _r(v)] for c, v in exports.most_common(5)], "exports": _r(sum(exports.values())),
                "makers": [list(m) for m in makers if m[1] >= 0][:6], "embargoed": embargo, "stockpile_days": stock_days,
                "producer": bool(F["produce"].get("arms") or F["produce"].get("ships"))}

    # ------------------------------------------------------------------ 13. assessment
    def assess(self, facts: dict) -> None:
        tech = self.tech
        vals: dict[int, dict] = {}
        for cid in self.alive:
            F = facts[cid]
            prof = self.out[str(cid)]
            inv = [(d, u) for d in self.designs for u in d["users"] if u["country"] == cid]
            value = lambda dom: sum(u["quantity"] * d["unit_cost"] * u["operational"] for d, u in inv if d["domain"] == dom and not u.get("reserve"))  # noqa: E731
            gens = [d["generation"] for d, u in inv]
            maxgen = max((d["generation"] for d in self.designs), default=1)
            tech_level = (sum(gens) / len(gens) / maxgen) if gens else 0.3
            upkeep_need = sum(u["quantity"] * d["unit_cost"] * d["upkeep"] for d, u in inv) * 0.06 or 1.0
            upkeep_have = prof["finance"]["split"]["upkeep"] / max(1e-9, prof["finance"]["split"]["pay"] / max(1, F["personnel"]))
            debt = F["ec"].get("budget", {}).get("debt_ratio") or 0
            maint = _clamp(min(1.0, upkeep_have / upkeep_need) * (0.62 + 0.38 * (1 - F["pc_rank"])) - (0.12 if debt > 1.2 else 0)
                           - (0.1 if F["stability"] < 40 else 0), 0.15, 1.0) if inv else 0.6
            recent = [w for w in F["wars"] if self.T - w["end"] <= 40]
            academies = sum(1 for i in self.installations if i["country"] == cid and i["kind"] == "academy" and i["status"] == "active")
            pers = prof["personnel"]
            training = _clamp(0.3 + 0.12 * min(3, len(recent)) + 0.15 * academies + 0.3 * pers["professional"] / max(1, pers["active"]))
            coups = sum(1 for ev in F["upheavals"] if ev.type == "coup" and self.T - ev.year <= 40)
            purges = sum(1 for e in self.chron if e["country"] == cid and e["kind"] == "purge" and self.T - e["year"] <= 30)
            readiness = _clamp(0.35 * maint + 0.25 * training + 0.2 * F["stability"] / 100 + 0.2 * (1 - 0.3 * coups - 0.2 * purges)
                               + (0.08 if F["at_war"] else 0))
            depots = sum(1 for i in self.installations if i["country"] == cid and i["kind"] == "depot")
            roads = sum(1 for rd in self.pres.roads if rd["from"] in F["st"]["settlements"] or rd["to"] in F["st"]["settlements"])
            logistics = _clamp(0.25 + 0.03 * min(15, roads) + 0.1 * depots + 0.3 * (1 - F["pc_rank"]))
            industry = _clamp(0.15 + 0.6 * (1 - prof["finance"]["dependence"]) * (1 if F["produce"] else 0.3) + 0.25 * (1 - F["pc_rank"]))
            mobil = (pers["active"] + pers["reserve"]) / max(1, F["pop"])
            vals[cid] = {"size": pers["active"], "land": value("land") + pers["active"] * 0.05, "sea": value("sea"),
                         "air": value("air"), "space": value("space"), "logistics": logistics, "technology": tech_level,
                         "readiness": readiness, "training": training, "industry": industry, "mobilisation": mobil,
                         "maintenance": maint, "coups": coups}
        def norm(key):
            xs = [vals[c][key] for c in vals]
            hi = max(xs) if xs else 1
            for c in vals:
                vals[c][key + "_n"] = math.sqrt(vals[c][key] / hi) if hi > 0 else 0.0
        for k in ("size", "land", "sea", "air", "space", "mobilisation"):
            norm(k)
        for cid in self.alive:
            v = vals[cid]
            prof = self.out[str(cid)]
            has_air = tech in ("industrial", "modern", "future") and v["air"] > 0
            ind = {
                "size": round(100 * v["size_n"]), "land": round(100 * v["land_n"]),
                "naval": round(100 * v["sea_n"]) if v["sea"] > 0 else None,
                "air": round(100 * v["air_n"]) if has_air else None,
                "space": round(100 * v["space_n"]) if tech == "future" else None,
                "logistics": round(100 * v["logistics"]), "technology": round(100 * v["technology"]),
                "readiness": round(100 * v["readiness"]), "training": round(100 * v["training"]),
                "industry": round(100 * v["industry"]), "mobilisation": round(100 * v["mobilisation_n"]),
            }
            parts = [ind["land"], ind["naval"] or 0, ind["air"] or 0, ind["space"] or 0]
            theoretical = round(0.35 * ind["size"] + 0.35 * max(parts) + 0.15 * sum(parts) / 4 + 0.15 * ind["technology"])
            operational = round(theoretical * (0.45 + 0.55 * v["readiness"]))
            ranked = sorted(((k, x) for k, x in ind.items() if x is not None), key=lambda kv: -kv[1])
            strengths = [k for k, x in ranked[:3] if x >= 55]
            weaknesses = [k for k, x in ranked[::-1][:3] if x <= 45]
            notes = []
            if v["maintenance"] < 0.55:
                notes.append("maintenance")
            if prof["finance"]["dependence"] > 0.6 and prof["finance"]["top_supplier"] >= 0:
                notes.append("dependence")
            if prof["finance"]["embargoed"]:
                notes.append("embargo")
            if v["coups"]:
                notes.append("coups")
            old = [d for d in self.designs if any(u["country"] == cid and not u.get("reserve") for u in d["users"])
                   and self.T - d["introduced"] > LIFESPAN[tech] and d["category"] != "war_beast" and not d["relic"]]
            if old:
                notes.append("ageing")
            if prof["personnel"]["reserve"] < prof["personnel"]["active"] * 0.5:
                notes.append("few_reserves")
            if not self.out[str(cid)]["finance"]["producer"]:
                notes.append("no_industry")
            prof["assessment"] = {"indicators": ind, "theoretical": theoretical, "operational": operational,
                                  "strengths": strengths, "weaknesses": weaknesses, "notes": notes[:4],
                                  "ageing": [d["id"] for d in old[:3]]}

    # ------------------------------------------------------------------ 14. the chronicle
    def chronicle_for(self, F: dict, forces: list[dict], reforms: list[dict], installs: list[dict], doc: dict) -> None:
        cid, c = F["cid"], F["c"]
        r = self.rng.child("chronicle", cid)
        T = self.T
        for f in forces:
            self.chronicle(f["founded"], cid, "force_founded", [f["founding"].get("event", -1)], 3 if f["group"] == "service" else 2,
                           force=f["id"], reason=f["founding"]["reason"])
        conscript_now = self.out[str(cid)]["personnel"]["recruitment"] in ("conscription", "universal", "selective")
        prev_doc = None
        for x in reforms:
            tech = self.tech_at(x["year"])
            scores = self.doctrine_scores(F, tech)
            best = max(scores, key=lambda k: scores[k]["score"]) if scores else None
            if x is reforms[-1] or (reforms and x["year"] >= max(rf["year"] for rf in reforms)):
                best = doc["primary"]
            if best and best != prev_doc:
                x["measures"].append(["doctrine", best])
                doc["history"].append({"year": x["year"], "doctrine": best, "cause": x.get("cause", -1)})
                prev_doc = best
            if tech in ("early_modern", "industrial", "modern") and x["trigger"] in ("defeat", "new_age", "revolution") and r.random() < 0.5:
                x["measures"].append(["conscription", "introduced" if conscript_now or tech != "modern" else "abolished"])
            if tech in ("industrial", "modern") and x["trigger"] == "new_age" and r.random() < 0.7:
                x["measures"].append(["staff", "general staff"])
            self.chronicle(x["year"], cid, "reform", [x.get("cause", -1)], 3, person=x["reformer"] if x["reformer"] >= 0 else None,
                           trigger=x["trigger"], measures=x["measures"], tech=tech)
        if not doc["history"]:
            doc["history"].append({"year": c.founded, "doctrine": doc["primary"], "cause": c.origin_event})
        for i in installs:
            if i["kind"] in ("academy", "arsenal", "shipyard", "strategic", "naval_base", "airfield", "orbital_command"):
                self.chronicle(i["built"], cid, "installation_built", [i["cause"]], 2, installation=i["id"])
            for h in i["history"]:
                if h["kind"] in ("sacked", "destroyed", "captured") and h["year"] > i["built"]:
                    self.chronicle(h["year"], cid, "installation_" + h["kind"], [h.get("event", -1)], 1, installation=i["id"])
        for d in self.designs:
            if d["country"] == cid and d["users"]:
                self.chronicle(d["introduced"], cid, "equipment", [], 1 if d["category"] in ("infantry_weapon", "armour") else 2, design=d["id"])
        for p in self.programmes:
            if p["country"] == cid and not p["reserve"]:
                d = self.designs[p["design"]]
                major = d["category"] in ("warship", "submarine", "aircraft", "armoured_vehicle", "strategic", "orbital_vessel", "station",
                                          "airship", "war_beast", "magic_artillery", "artillery", "cavalry")
                if major or p["supplier"] != cid:
                    imp = 2 if p["supplier"] != cid or p["cost"] > F["budget"] * 0.2 else 1
                    self.chronicle(p["start"], cid, "programme", [p["cause"]], imp, programme=p["id"])
                if p["status"] == "embargoed":
                    self.chronicle(max(p["start"], T - r.randint(0, 5)), cid, "embargo", [], 3, programme=p["id"], target=p["supplier"])
                if p["status"] == "delayed" and p["crisis"] >= 0:
                    self.chronicle(self.E[p["crisis"]].year, cid, "programme_delayed", [p["crisis"]], 1, programme=p["id"])
        ind = F["industrial"]
        if ind[0]:
            arsenal = next((i for i in installs if i["kind"] == "arsenal"), None)
            self.chronicle(min(T, ind[0] + r.randint(1, 10)), cid, "arms_industry", [ind[1]], 2,
                           installation=arsenal["id"] if arsenal else None)
        for f in self.firms:
            if f["country"] == cid and f["kind"] == "company" and any(g in FIRM_GOODS.get(f.get("industry", ""), ()) for g in ("arms", "ships", "vehicles")) \
                    and any(d["maker"].get("firm") == f["id"] for d in self.designs):
                self.chronicle(f["founded"], cid, "arms_firm", [f.get("event", -1)], 1, firm=f["id"])
        for g, y, ev in self.C[cid].governments:
            if g in ("one_party_state",) and y > (ind[0] or T) and any(fm["country"] == cid and fm["kind"] == "company" for fm in self.firms):
                self.chronicle(y + r.randint(0, 3), cid, "nationalised", [ev], 2)
            if g in ("republic", "federal_republic") and any(gg == "one_party_state" and yy < y for gg, yy, _ in self.C[cid].governments) and ind[0]:
                self.chronicle(y + r.randint(1, 6), cid, "privatised", [ev], 1)
        for w in F["wars"]:
            ev = w["war"]
            dur = w["end"] - ev.year
            if w["result"] == "lost" and dur >= 4 and r.random() < 0.35:
                where = [i for i in installs if i["kind"] in ("naval_base", "base", "fortress", "border_fort") and i["built"] <= w["end"]]
                self.chronicle(ev.year + r.randint(2, max(2, dur)), cid, "mutiny", [ev.id], 2,
                               installation=where[0]["id"] if where else None, war=ev.id)
            if w["result"] in ("won", "lost", "drawn") and T - w["end"] <= 400 and (ev.importance >= 4 or len(self.battles_of[ev.id]) >= 6):
                self.chronicle(min(T, w["end"] + 1), cid, "demobilised", [ev.id], 1, war=ev.id)
            if w["result"] == "lost" and self.tech_at(ev.year) in ("industrial", "modern") and T - w["end"] <= 120 and r.random() < 0.5:
                self.chronicle(min(T, w["end"] + r.randint(1, 6)), cid, "veterans_movement", [ev.id], 2, war=ev.id)
        for ev in F["upheavals"]:
            if ev.type == "coup":
                self.chronicle(ev.year, cid, "coup", [ev.id], 3)
            if ev.type in ("coup", "revolution") and self.gov_at(cid, ev.year + 1) in ("one_party_state", "military_junta", "absolute_monarchy", "warlord_state") \
                    and r.random() < 0.6:
                self.chronicle(ev.year + r.randint(1, 4), cid, "purge", [ev.id], 2)
        if F["stability"] < 55 and any(p["country"] == cid and p["supplier"] != cid for p in self.programmes) and r.random() < 0.5:
            p = next(p for p in self.programmes if p["country"] == cid and p["supplier"] != cid)
            self.chronicle(min(T, p["start"] + r.randint(1, 4)), cid, "scandal", [], 2, programme=p["id"])
        cul = self.out[str(cid)]["culture"]
        for m in cul["memorials"]:
            if m["kind"] in ("memorial", "monument"):
                self.chronicle(m["built"], cid, "commemoration", [m["event"]], 1, settlement=m["settlement"],
                               landmark=m.get("landmark"))
        for a in cul["associations"]:
            self.chronicle(a["founded"], cid, "association", [a["event"]], 1)

    # ------------------------------------------------------------------ run
    def build(self) -> Military:
        facts = {cid: self.facts(cid) for cid in self.alive}
        docs, forces_by, reforms_by, installs_by = {}, {}, {}, {}
        for cid in self.alive:
            F = facts[cid]
            doc = self.doctrine(F)
            reforms = self.reforms(F, doc)
            forces = self.build_forces(F, doc, reforms)
            docs[cid], forces_by[cid], reforms_by[cid] = doc, forces, reforms
            self.out[str(cid)] = {"country": cid, "model": F["model"], "doctrine": doc}
            self.out[str(cid)]["personnel"] = self.personnel(F, doc, forces)
            for f in forces:
                f["structure"] = self.structure(f)
            installs = self.installations_for(F, doc, forces)
            installs_by[cid] = installs
        for inst in self.installations:
            self.installation_history(inst)
        # garrisons: the formations stationed at each installation
        for cid in self.alive:
            installs = installs_by[cid]
            for f in forces_by[cid]:
                home = {"navy": ("naval_base",), "fleet": ("naval_base",), "coast_guard": ("naval_base",), "air_force": ("airfield",),
                        "airship_corps": ("airship_base",), "strategic_forces": ("strategic",), "orbital_fleet": ("orbital_command",),
                        "order": ("fortress", "castle"), "retinues": ("castle",)}.get(f["kind"], ("base", "fortress", "border_fort", "pass_fort", "stronghold"))
                for i in installs:
                    if i["kind"] in home and i["status"] == "active":
                        i["units"].append(f["id"])
        self.equipment(facts, docs, forces_by)
        for cid in self.alive:
            F = facts[cid]
            self.command(F, forces_by[cid], reforms_by[cid], installs_by[cid])
            self.out[str(cid)]["commander_in_chief"] = F.get("commander_in_chief", -1)
        for cid in self.alive:
            self.intelligence(facts[cid], forces_by[cid], facts)
        wars = {str(w.id): self.war_record(w) for w in self.wars}
        for cid in self.alive:
            F = facts[cid]
            self.out[str(cid)]["culture"] = self.culture(F, forces_by[cid], docs[cid])
            self.out[str(cid)]["finance"] = self.finance(F, forces_by[cid])
            self.chronicle_for(F, forces_by[cid], reforms_by[cid], installs_by[cid], docs[cid])
            self.out[str(cid)]["notables"] = self.notables(F)
        self.assess(facts)
        self.capacities(forces_by)
        # the chronicle in order, with ids, and its threads
        self.chron = [e for e in self.chron if 0 < e["year"] <= self.T]
        self.chron.sort(key=lambda e: (e["year"], e["country"], -e["importance"], e["kind"]))
        for i, e in enumerate(self.chron):
            e["id"] = i
            if e["kind"] == "reform":
                for x in e["causes"]:
                    if str(x) in wars:
                        wars[str(x)]["reforms"].append(i)
        for cid in self.alive:
            self.out[str(cid)]["timeline"] = [e["id"] for e in self.chron if e["country"] == cid]
            self.out[str(cid)]["forces"] = [f["id"] for f in forces_by[cid]]
            self.out[str(cid)]["installations"] = [i["id"] for i in self.installations if i["country"] == cid]
        for f in self.forces:
            f["history"] = [e["id"] for e in self.chron if e.get("force") == f["id"] or e.get("agency") == f["id"]][:12]
        for c in self.careers.values():
            c["entries"].sort(key=lambda x: (x["year"], x["kind"] != "joined"))
        world = {
            "active": sum(self.out[str(c)]["personnel"]["active"] for c in self.alive),
            "reserve": sum(self.out[str(c)]["personnel"]["reserve"] for c in self.alive),
            "budget": _r(sum(facts[c]["budget"] for c in self.alive)),
            "tech": self.tech, "at_war": [w.id for w in self.wars if w.id in self.active_wars],
            "exporters": sorted(((c, self.out[str(c)]["finance"]["exports"]) for c in self.alive if self.out[str(c)]["finance"]["exports"] > 0),
                                key=lambda x: -x[1])[:6],
        }
        return Military(countries=self.out, forces=self.forces, equipment=self.designs, installations=self.installations,
                        programmes=self.programmes, chronicle=self.chron, wars=wars,
                        careers={str(k): v for k, v in self.careers.items()}, world=world)

    def capacities(self, forces_by: dict) -> None:
        """How many each installation holds: soldiers, ships, aircraft, cadets, workers."""
        for cid in self.alive:
            insts = [i for i in self.installations if i["country"] == cid]
            pers = self.out[str(cid)]["personnel"]
            by_kind = Counter(i["kind"] for i in insts)
            ships = sum(u["quantity"] for d in self.designs if d["domain"] == "sea" and d["category"] != "coastal_defence"
                        for u in d["users"] if u["country"] == cid and not u.get("reserve"))
            aircraft = sum(u["quantity"] for d in self.designs if d["domain"] in ("air", "space") and d["category"] not in ("air_defence",)
                           for u in d["users"] if u["country"] == cid and not u.get("reserve"))
            army = sum(f["personnel"].get("active", 0) for f in forces_by[cid] if f["service"] in ("army", "levy", "guard", "order"))
            for i in insts:
                k = i["kind"]
                if i["status"] != "active":
                    i["capacity"] = {}
                    continue
                if k == "naval_base":
                    i["capacity"] = {"ships": max(1, ships // max(1, by_kind[k])), "personnel": int(pers["split"].get("navy", 0) * pers["active"] / max(1, by_kind[k]) * 0.6)}
                elif k in ("airfield", "airship_base", "orbital_command"):
                    i["capacity"] = {"aircraft": max(1, aircraft // max(1, by_kind[k])), "personnel": int(pers["split"].get("air", pers["split"].get("space", 0.05)) * pers["active"] / max(1, by_kind[k]) * 0.5)}
                elif k == "academy":
                    i["capacity"] = {"cadets": max(20, pers["officers"] // 12)}
                elif k in ("arsenal", "shipyard"):
                    i["capacity"] = {"workers": max(200, int(pers["active"] * (0.02 if k == "arsenal" else 0.015)))}
                elif k == "training_ground":
                    i["capacity"] = {"trainees": max(100, pers["intake"] // max(1, by_kind[k]))}
                elif k == "depot":
                    i["capacity"] = {"days": self.out[str(cid)]["finance"]["stockpile_days"]}
                else:
                    garrisons = sum(by_kind[x] for x in ("base", "fortress", "border_fort", "pass_fort", "stronghold", "castle"))
                    i["capacity"] = {"personnel": max(50, int(army * 0.35 / max(1, garrisons)))}

    def notables(self, F: dict) -> dict:
        """Famous commanders of the past and decorated veterans of today."""
        cid = F["cid"]
        gens = sorted((f for f in self.F if f.polity == cid and "general" in f.roles and f.deeds.get("battles_won", 0) + f.deeds.get("battles_lost", 0) > 0),
                      key=lambda f: (-f.deeds.get("battles_won", 0), f.deeds.get("battles_lost", 0), f.id))
        vets = [p["id"] for p in self.people if p["died"] is None and p["country"] == cid and p["occupation"] == "veteran"][:5]
        for pid in vets:
            fought = [l for l in self.people[pid]["life"] if l.get("kind") == "fought" and l.get("event", -1) >= 0]
            if fought:
                self.career(pid, fought[0]["year"], "decorated", decoration="valour", battle=fought[0]["event"])
        return {"commanders": [[self.fig_person(f.id), f.id, f.deeds.get("battles_won", 0), f.deeds.get("battles_lost", 0)] for f in gens[:6]],
                "veterans": vets}


def generate_military(cfg: WorldConfig, geo, res, cul, hist, pres, wl=None, soc=None) -> Military:
    if not pres.countries:
        return Military()
    return _Builder(cfg, geo, res, cul, hist, pres, wl, soc).build()
