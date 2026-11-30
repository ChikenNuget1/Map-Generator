"""The historical process.

History is generated *forwards*, once, at generation time. The present state of the
world is the output of this process: borders are the result of recorded treaties,
claims of recorded losses, rivalries of recorded wars, landmarks of recorded reigns.

The process works on settlements and polities, not cells. Each settlement owns a
catchment of cells (cost-distance Voronoi over terrain), and a polity's territory is
the union of its settlements' catchments, so history only tracks who controls which
settlement. Settlement adjacency (touching catchments) defines who can trade, ally
and fight.

This is intentionally not a continuous simulation: it is a one-shot, coarse process
with probabilistic, condition-driven events. Every event records participants,
location, causes (earlier events) and typed consequences.
"""
from __future__ import annotations

import colorsys
import heapq
import math
from collections import defaultdict

import numpy as np

from ..config import WorldConfig
from ..culture.cultures import Cultures
from ..culture.inspirations import get_inspiration
from ..geography import Geography
from ..geography.biomes import BIOME_ID, FOREST_BIOMES
from ..movement import build_costs, reach_costs
from ..model import Country, Culture, Dynasty, Event, Figure, Landmark, Religion, Settlement, dump, load_list, ref
from . import borders, phase2
from ..resources import Resources
from ..rng import Rng
from ..settings import GOVERNMENTS, get_setting

INF = float("inf")
CONTACT = 16.0
MONARCHIES = {"feudal_monarchy", "absolute_monarchy", "constitutional_monarchy", "empire", "principality",
              "chiefdom", "warlord_state"}
TERMS = {"republic": (4, 7), "federal_republic": (4, 6), "merchant_republic": (8, 16), "city_state": (5, 10),
         "commune": (3, 6), "remnant_republic": (5, 10), "colonial_administration": (5, 10),
         "corporate_state": (6, 12), "technocracy": (8, 14)}
STRATEGIC = ("iron", "horses", "gold", "silver", "salt", "coal", "oil", "copper", "tin", "aether_crystals",
             "moonsilver", "exotic_crystals", "rare_earths", "uranium", "helium_ice")
PLAGUE_COLOURS = ("Grey", "Red", "Black", "Sweating", "Yellow", "Pale", "Weeping", "Burning", "Silent")


class PState:
    """Transient per-polity state used while history runs."""

    def __init__(self, pid: int, culture: int, gov: str, capital: int, religion: int):
        self.id = pid
        self.culture = culture
        self.gov = gov
        self.capital = capital
        self.religion = religion
        self.settlements: set[int] = set()
        self.ruler = -1
        self.dynasty = -1
        self.term_end = 10 ** 9
        self.truce: dict[int, int] = {}
        self.claims: dict[int, dict] = {}
        self.instability = 0.0
        self.recent: list[tuple[int, int]] = []    # (year, event id) of destabilising events
        self.alive = True
        self.last_war_end = -999


class WarState:
    def __init__(self, event: Event, attackers: list[int], defenders: list[int], start: int, max_dur: int):
        self.event = event
        self.sides = [attackers, defenders]
        self.start = start
        self.max_dur = max_dur
        self.score = 0.0
        self.commanders: dict[tuple[int, int], int] = {}


class HistoryEngine:
    def __init__(self, cfg: WorldConfig, geo: Geography, res: Resources, cul: Cultures):
        self.cfg, self.geo, self.res = cfg, geo, res
        self.rng = Rng(cfg.stage_seed("history"))
        self.setting = get_setting(cfg.setting)
        self.T = cfg.history_years
        self.pcf = 0.6 + 0.8 * cfg.political_complexity
        self.detail = cfg.detail
        # copies: daughter cultures are appended during history without touching the cultures stage
        self.cultures: list[Culture] = load_list(Culture, dump(cul.cultures))
        self.religions: list[Religion] = load_list(Religion, dump(cul.religions))
        self.settlements: list[Settlement] = []
        self.countries: list[Country] = []
        self.figures: list[Figure] = []
        self.dynasties: list[Dynasty] = []
        self.events: list[Event] = []
        self.landmarks: list[Landmark] = []
        self.ps: dict[int, PState] = {}
        self.owner: list[int] = []
        self.wars: list[WarState] = []
        self.alliances: dict[tuple[int, int], dict] = {}
        self.pacts: dict[tuple[int, int], dict] = {}
        self.ties: dict[tuple[int, int], dict] = {}
        self.ended_alliances: list[dict] = []
        self.opinion: dict[tuple[int, int], float] = defaultdict(float)
        self.ledger: list[list] = []
        self.industrial: dict[int, tuple[int, int]] = {}
        self.sites = list(res.sites)
        self.site_used = [False] * len(self.sites)
        self.max_score = max((s.score for s in self.sites), default=1.0)
        self.gamma = 1.0 + 2.0 * cfg.pop_concentration
        self._nb_cache: dict[int, set[int]] = {}
        self._strength_cache: dict[int, float] = {}
        self.steer = {"war": 1.0, "revolt": 1.0, "formation": 1.0, "annex": 1.0}
        n = geo.mesh.n
        self.dist = np.full(n, INF)
        self.catch = np.full(n, -1, dtype=np.int64)
        self.adj: dict[int, dict[int, float]] = {}
        self.adj_dirty = False
        self.catch_dirty = False
        self._build_costs()
        self.eras = [(int(e.start * self.T), e) for e in self.setting.eras]
        self.ind_start = next((y for y, e in self.eras if e.tech in ("industrial", "modern")), None) \
            if "industrialisation" in self.setting.special else None
        self.collapse_year = next((y for y, e in self.eras if e.tech == "post_collapse"), None) \
            if "collapse" in self.setting.special else None
        self.org_target = int(np.clip(len(self.cultures) // 3, 1, 4))
        phase2.init(self)
        mountainous = geo.elevation_m > 1100
        self.cell_mountain_near = np.array([any(mountainous[nb] for nb in geo.mesh.neighbors[c]) or mountainous[c]
                                            for c in range(n)])

    # ================================================================= setup
    def _build_costs(self) -> None:
        self.costs, self.edge_w, _ = build_costs(self.geo)
        self.reach = reach_costs(self.geo, self.costs)      # catchments stop at rivers and watersheds

    # ============================================================== catchments
    def _propagate(self, heap: list) -> None:
        dist, catch, costs = self.dist, self.catch, self.reach
        while heap:
            d, c = heapq.heappop(heap)
            if d > dist[c]:
                continue
            owner = catch[c]
            for nb, w in costs[c]:
                nd = d + w
                if nd < dist[nb]:
                    dist[nb] = nd
                    catch[nb] = owner
                    heapq.heappush(heap, (nd, nb))
        self.adj_dirty = True

    def _catch_add(self, sid: int, cell: int) -> None:
        self.dist[cell] = 0.0
        self.catch[cell] = sid
        self._propagate([(0.0, cell)])

    def _catch_rebuild(self) -> None:
        self.dist[:] = INF
        self.catch[:] = -1
        heap = []
        for s in self.settlements:
            if s.ruined is None:
                self.dist[s.cell] = 0.0
                self.catch[s.cell] = s.id
                heap.append((0.0, s.cell))
        heapq.heapify(heap)
        self._propagate(heap)
        self.catch_dirty = False

    def _rebuild_adj(self) -> None:
        e = self.geo.mesh.edges
        oa, ob = self.catch[e[:, 0]], self.catch[e[:, 1]]
        cost = self.dist[e[:, 0]] + self.edge_w + self.dist[e[:, 1]]
        mask = (oa >= 0) & (ob >= 0) & (oa != ob) & (cost < CONTACT)
        adj: dict[int, dict[int, float]] = defaultdict(dict)
        for a, b, c in zip(oa[mask].tolist(), ob[mask].tolist(), cost[mask].tolist()):
            if c < adj[a].get(b, INF):
                adj[a][b] = c
                adj[b][a] = c
        self.adj = adj
        self.adj_dirty = False
        self._nb_cache.clear()

    # ================================================================ helpers
    def era(self, year: int):
        cur = self.eras[0][1]
        for y, e in self.eras:
            if year >= y:
                cur = e
        return cur

    def alive_ids(self) -> list[int]:
        return [pid for pid in sorted(self.ps) if self.ps[pid].alive]

    def event(self, etype: str, year: int, participants=(), location=None, causes=(), importance: int = 2,
              data: dict | None = None, parent: int = -1, name_spec: dict | None = None,
              end_year: int | None = None) -> Event:
        ev = Event(id=len(self.events), type=etype, year=int(year), end_year=end_year,
                   participants=list(participants), location=location,
                   causes=sorted({int(c) for c in causes if c is not None and 0 <= c < len(self.events)}),
                   importance=int(importance), data=data or {}, parent=parent, name_spec=name_spec or {})
        self.events.append(ev)
        if parent >= 0:
            self.events[parent].children.append(ev.id)
        return ev

    def op(self, a: int, b: int) -> float:
        return self.opinion[(min(a, b), max(a, b))]

    def add_opinion(self, a: int, b: int, delta: float, year: int, eid: int, factor: str) -> None:
        if a == b:
            return
        self.opinion[(min(a, b), max(a, b))] += delta
        self.ledger.append([int(min(a, b)), int(max(a, b)), int(year), float(delta), int(eid), factor])

    def neighbors(self, pid: int) -> set[int]:
        if pid in self._nb_cache:
            return self._nb_cache[pid]
        out: set[int] = set()
        for sid in self.ps[pid].settlements:
            for o in self.adj.get(sid, {}):
                op = self.owner[o]
                if op >= 0 and op != pid:
                    out.add(op)
        self._nb_cache[pid] = out
        return out

    def strength(self, pid: int) -> float:
        if pid in self._strength_cache:
            return self._strength_cache[pid]
        ps = self.ps[pid]
        pop = sum(self.settlements[s].population for s in ps.settlements)
        traits = self.cultures[ps.culture].traits
        val = pop * GOVERNMENTS[ps.gov]["military"] * (1.25 if "martial" in traits else 1.0)
        if pid in self.industrial:
            val *= 1.8
        val *= self.figures[ps.ruler].attrs.get("prowess", 1.0) ** 0.5 if ps.ruler >= 0 else 1.0
        val *= 1.0 - 0.3 * ps.instability
        self._strength_cache[pid] = val
        return val

    def at_war(self, a: int, b: int) -> bool:
        for w in self.wars:
            if (a in w.sides[0] and b in w.sides[1]) or (a in w.sides[1] and b in w.sides[0]):
                return True
        return False

    def in_war(self, pid: int) -> bool:
        return any(pid in w.sides[0] or pid in w.sides[1] for w in self.wars)

    def recent_causes(self, pid: int, year: int, window: int = 25) -> list[int]:
        return [e for y, e in self.ps[pid].recent if year - y <= window][-3:]

    def polity_resources(self, pid: int) -> set[str]:
        out: set[str] = set()
        for sid in self.ps[pid].settlements:
            cell = self.settlements[sid].cell
            for c in [cell] + list(self.geo.mesh.neighbors[cell]):
                out.update(self.res.cell_resources.get(int(c), []))
        return out

    def capacity(self, s: Settlement, year: int) -> float:
        era = self.era(year)
        mult = era.pop_mult
        pid = self.owner[s.id]
        if era.tech in ("industrial", "modern") and self.ind_start is not None and pid not in self.industrial:
            prev = [e for y, e in self.eras if y < self.ind_start]
            mult = prev[-1].pop_mult if prev else mult
        site = (max(s.site_score, 0.05) / self.max_score) ** self.gamma
        k = self.setting.base_capacity * mult * site * self.boom.get(s.id, 1.0)
        if pid >= 0 and self.ps[pid].capital == s.id:
            k *= 1.5 + 0.6 * self.cfg.pop_concentration
        if "harbour" in s.factors and era.tech != "ancient":
            k *= 1.2
        return max(k, 150.0)

    # ======================================================= entity creation
    def new_figure(self, born: int, culture: int, polity: int, roles: list[str], year: int, gender: str | None = None,
                   dynasty: int = -1, parent: int = -1, mortal: bool = True) -> Figure:
        rng = self.rng
        if gender is None:
            gender = "f" if rng.random() < self.setting.female_ruler_share else "m"
        f = Figure(id=len(self.figures), born=int(born), gender=gender, culture=culture, polity=polity,
                   dynasty=dynasty, parent=parent, roles=list(roles), deeds={},
                   attrs={"ambition": round(rng.uniform(0.5, 1.5), 2), "prowess": round(rng.uniform(0.5, 1.5), 2),
                          "last_active": int(year)})
        spec = {"culture": culture}
        if dynasty >= 0:
            d = self.dynasties[dynasty]
            spec["dynasty"] = dynasty
            if rng.random() < 0.72:
                spec["pool"] = min(int(rng.paretovariate(1.2)) - 1, d.pool_size - 1)
        f.name_spec = spec
        if mortal:
            died = born + rng.randint(48, 86)
            f.died = died if died < self.T else None
            if f.died is not None and f.died <= year:
                f.died = year + 1 if year + 1 < self.T else None
        self.figures.append(f)
        return f

    def new_dynasty(self, founder: Figure, polity: int, year: int, origin_event: int) -> Dynasty:
        d = Dynasty(id=len(self.dynasties), culture=founder.culture, polity=polity, founder=founder.id,
                    founded=int(year), origin_event=origin_event, pool_size=self.rng.randint(4, 8))
        seat = self.ps[polity].capital if polity in self.ps else -1
        d.name_spec = {"culture": founder.culture, "seat": seat, "style": self.rng.choice(["house", "line", "clan"])}
        self.dynasties.append(d)
        founder.dynasty = d.id
        founder.name_spec["dynasty"] = d.id
        founder.name_spec["pool"] = 0
        return d

    def _settlement_name_spec(self, s: Settlement, polity: int, reason: str, year: int, overseas: bool) -> dict:
        rng = self.rng
        geo = self.geo
        c = s.cell
        heads = {"harbour": ["harbor", "bay"], "river_mouth": ["bay", "river"], "confluence": ["meeting", "river"],
                 "lakeshore": ["lake", "shore"], "coast": ["shore", "cape"], "defensible_hill": ["hill", "fort"],
                 "oasis": ["spring", "well"], "river": ["ford", "bridge", "river"], "fertile_land": ["field", "meadow"]}
        pool: list[str] = []
        for f in s.factors[:2]:
            pool += heads.get(f, [])
        if geo.elevation_m[c] > 900:
            pool += ["peak", "pass", "hill"]
        if int(geo.biome[c]) in FOREST_BIOMES:
            pool += ["forest"]
        if reason == "frontier_fort":
            pool = ["fort", "tower", "gate"]
        if reason == "mining":
            pool = ["mine", "camp", "hill"]
        pool = pool or ["town", "home", "hold", "field", "valley"]
        head = rng.choice(pool + ["town"] * (1 if rng.random() < 0.3 else 0))
        mods = ["white", "black", "red", "green", "great", "little", "high", "old", "bright", "long"]
        if int(geo.biome[c]) in FOREST_BIOMES:
            mods += ["oak", "pine", "wolf", "bear", "deer", "ash"]
        if geo.biome[c] in (BIOME_ID["grassland"], BIOME_ID["cold_steppe"], BIOME_ID["savanna"]):
            mods += ["horse", "eagle", "wind", "grain"]
        if geo.coast[c]:
            mods += ["sea", "salt", "storm"]
        if geo.temperature[c] < 3:
            mods += ["snow", "ice"]
        if geo.biome[c] == BIOME_ID["desert"]:
            mods += ["sand", "sun", "gold"]
        for r in self.res.cell_resources.get(int(c), []):
            if r in ("iron", "salt", "gold", "silver", "copper", "stone", "amber"):
                mods += [r, r]
        if year > self.T * 0.3:
            mods += ["new", "new"]
        concepts = [head]
        if rng.random() < 0.68:
            concepts = [rng.choice(mods), head]
        spec = {"culture": s.culture, "concepts": concepts}
        if overseas and polity >= 0 and rng.random() < 0.45:
            spec["new_of"] = self.ps[polity].capital
        return spec

    def found(self, site_idx: int, year: int, founder_sid: int, polity: int, reason: str, notable: bool,
              causes=(), culture: int | None = None, overseas: bool = False) -> Settlement:
        site = self.sites[site_idx]
        self.site_used[site_idx] = True
        sid = len(self.settlements)
        if culture is None:
            culture = self.settlements[founder_sid].culture if founder_sid >= 0 else 0
        religion = self.ps[polity].religion if polity >= 0 else (
            self.settlements[founder_sid].religion if founder_sid >= 0 else self.cultures[culture].religion)
        start_pop = float(self.rng.uniform(120, 320)) * (3.0 if self.setting.key == "scifi" else 1.0)
        s = Settlement(id=sid, cell=site.cell, site_score=site.score, factors=list(site.factors), founded=int(year),
                       founder_culture=culture, founder_polity=polity, founding_reason=reason, culture=culture,
                       religion=religion, population=start_pop, pop_history=[[int(year), round(start_pop)]],
                       owners=[[polity, int(year), -1]])
        self.settlements.append(s)
        self.owner.append(polity)
        s.name_spec = self._settlement_name_spec(s, polity, reason, year, overseas)
        if polity >= 0:
            self.ps[polity].settlements.add(sid)
            self._nb_cache.clear()
        self._catch_add(sid, site.cell)
        if notable:
            parts = [ref("settlement", sid, "founded")]
            if polity >= 0:
                parts.append(ref("country", polity, "founder"))
                ruler = self.ps[polity].ruler
                if ruler >= 0 and self.rng.random() < 0.5:
                    parts.append(ref("figure", ruler, "patron"))
                    s.founder_figure = ruler
            ev = self.event("settlement_founded", year, participants=parts, location=ref("settlement", sid),
                            causes=causes, importance=2 if overseas or site.score > self.max_score * 0.7 else 1,
                            data={"reason": reason, "factors": s.factors[:3], "overseas": overseas})
            ev.consequences.append({"type": "settlement_founded", "settlement": sid})
            s.founding_event = ev.id
            s.owners[0][2] = ev.id
            if overseas and polity >= 0:
                phase2.attach_explorer(self, ev, s, polity, year)
        return s

    def transfer(self, sid: int, pid: int, year: int, eid: int, ev: Event | None = None) -> None:
        old = self.owner[sid]
        if old == pid:
            return
        if old >= 0:
            self.ps[old].settlements.discard(sid)
        if pid >= 0:
            self.ps[pid].settlements.add(sid)
            self.ps[pid].claims.pop(sid, None)
        self.owner[sid] = pid
        self.settlements[sid].owners.append([pid, int(year), int(eid)])
        if ev is not None:
            ev.consequences.append({"type": "settlement_transfer", "settlement": sid, "from": old, "to": pid})
        self._nb_cache.clear()
        self._strength_cache.pop(old, None)
        self._strength_cache.pop(pid, None)

    def set_ruler(self, pid: int, fig: Figure, year: int, prev_end: str = "died") -> None:
        c = self.countries[pid]
        ps = self.ps[pid]
        if c.rulers and c.rulers[-1][2] is None:
            c.rulers[-1][2] = int(year)
            c.rulers[-1][3] = prev_end
            prev = self.figures[c.rulers[-1][0]]
            prev.attrs["last_active"] = int(year)
            if prev_end != "died" and prev.died is not None and prev.died < year:
                prev.died = None
        c.rulers.append([fig.id, int(year), None, ""])
        ps.ruler = fig.id
        fig.polity = pid
        if "ruler" not in fig.roles:
            fig.roles.append("ruler")
        fig.died = None          # rulers die through the mortality process
        lo_hi = TERMS.get(ps.gov)
        ps.term_end = year + self.rng.randint(*lo_hi) if lo_hi else 10 ** 9
        self._strength_cache.pop(pid, None)

    def _colour(self, pid: int, parent: int) -> str:
        if parent >= 0 and self.rng.random() < 0.6:
            h, l, s = colorsys.rgb_to_hls(*[int(self.countries[parent].colour[i:i + 2], 16) / 255 for i in (1, 3, 5)])
            h = (h + self.rng.uniform(0.06, 0.14) * self.rng.choice([-1, 1])) % 1.0
        else:
            h = (pid * 0.61803398875 + self.rng.random() * 0.1) % 1.0
            l, s = self.rng.uniform(0.62, 0.74), self.rng.uniform(0.35, 0.55)
        r, g, b = colorsys.hls_to_rgb(h, l, s)
        return "#{:02x}{:02x}{:02x}".format(int(r * 255), int(g * 255), int(b * 255))

    def _flag(self, pid: int, parent: int) -> dict:
        rng = self.rng
        c = self.countries[pid]
        culture = self.cultures[c.culture]
        palette = list(get_inspiration(culture.inspirations[0][0]).palette)
        env = culture.environment
        if env["coast"] > 0.3:
            palette.append("#1f4e8c")
        if env["forest"] > 0.3:
            palette.append("#2f6b3a")
        if env["desert"] > 0.2:
            palette.append("#d2a54a")
        layouts = ["tricolor_v", "tricolor_h", "bicolor_h", "bicolor_v", "cross", "nordic", "saltire", "canton",
                   "chevron", "border", "quartered", "diagonal", "plain", "stripes"]
        if parent >= 0 and self.countries[parent].flag and rng.random() < 0.7:
            base = dict(self.countries[parent].flag)
            cols = list(base["colours"])
            mutation = rng.choice(["swap", "emblem", "layout", "colour"])
            if mutation == "swap":
                cols = cols[::-1]
            elif mutation == "layout":
                base["layout"] = rng.choice(layouts)
            elif mutation == "colour":
                cols[rng.randrange(len(cols))] = rng.choice(palette)
            base["colours"] = cols
            base["emblem"] = self._emblem(pid) if mutation == "emblem" else base.get("emblem", "none")
            return base
        cols = rng.sample(palette, min(3, len(palette)))
        while len(cols) < 3:
            cols.append(rng.choice(["#f4f1e8", "#111111"]))
        return {"layout": rng.choice(layouts), "colours": cols, "emblem": self._emblem(pid),
                "emblem_colour": rng.choice(["#f4f1e8", "#e8b923", "#111111"])}

    def _emblem(self, pid: int) -> str:
        ps = self.ps[pid]
        culture = self.cultures[ps.culture]
        g = ps.gov
        options = ["none", "circle"]
        if g in MONARCHIES:
            options += ["crown", "crown", "tower"]
        if g in ("republic", "federal_republic", "merchant_republic", "one_party_state", "military_junta", "remnant_republic"):
            options += ["star", "star"]
        if g == "theocracy":
            options += ["sun", "moon", "star"]
        if g in ("magocracy", "technocracy"):
            options += ["eye", "star"]
        if g in ("colonial_administration", "corporate_state"):
            options += ["orbit", "hexagon"]
        if g in ("commune", "tribal_confederation"):
            options += ["wheel"]
        if g == "warlord_state":
            options += ["blade"]
        env = culture.environment
        if env["coast"] > 0.3:
            options.append("wave")
        if env["mountain"] > 0.15:
            options.append("mountain")
        if env["forest"] > 0.3:
            options.append("tree")
        return self.rng.choice(options)

    def _choose_gov(self, year: int, culture: int, n_settlements: int) -> str:
        era = self.era(year)
        traits = self.cultures[culture].traits
        opts = list(era.governments)
        w = []
        for g in opts:
            x = 1.0
            if g == "city_state":
                x = 2.5 if n_settlements <= 2 else 0.15
            elif g == "empire":
                x = 0.05 if n_settlements < 10 else 1.5
            elif g == "principality":
                x = 1.5 if n_settlements <= 4 else 0.3
            if g == "theocracy":
                x *= 2.5 if "pious" in traits else 0.35
            if g in ("merchant_republic", "oligarchy") and "mercantile" in traits:
                x *= 2.5
            if g in ("republic", "federal_republic", "commune", "tribal_confederation") and "egalitarian" in traits:
                x *= 2.0
            if g in MONARCHIES and "hierarchical" in traits:
                x *= 2.0
            if g in ("magocracy", "military_junta", "one_party_state"):
                x *= 0.4
            w.append(x)
        return self.rng.weighted(opts, w)

    def _country_name_spec(self, pid: int, seat: int, origin: str) -> dict:
        rng = self.rng
        culture = self.ps[pid].culture
        used_people = any(c.name_spec.get("form") == "people" and c.culture == culture and self.ps[c.id].alive
                          for c in self.countries if c.id != pid)
        forms = ["capital", "region", "people"]
        weights = [0.45, 0.25, 0.0 if used_people else 0.45]
        if origin in ("secession", "independence"):
            weights = [0.5, 0.4, 0.0 if used_people else 0.2]
        form = rng.weighted(forms, weights)
        spec = {"culture": culture, "form": form, "capital": seat}
        if form == "region":
            cell = self.settlements[seat].cell
            feats = [f for f in self.geo.features if f.kind in ("river", "mountain_range", "lake")]
            pts = self.geo.mesh.points
            feats.sort(key=lambda f: math.dist(pts[f.label_cell], pts[cell]))
            if feats and math.dist(pts[feats[0].label_cell], pts[cell]) < self.geo.mesh.spacing * 8:
                spec["feature"] = feats[0].id
            else:
                spec["form"] = "capital"
        return spec

    def create_polity(self, year: int, seat: int, origin: str, parent: int = -1, members=(), gov: str | None = None,
                      causes=(), etype: str = "polity_founded", ruler: Figure | None = None, importance: int = 3,
                      data: dict | None = None) -> tuple[Country, Event]:
        pid = len(self.countries)
        s = self.settlements[seat]
        culture = s.culture
        members = [m for m in members if m != seat]
        gov = gov or self._choose_gov(year, culture, len(members) + 1)
        religion = s.religion
        c = Country(id=pid, culture=culture, founded=int(year), origin=origin, parent=parent)
        self.countries.append(c)
        ps = PState(pid, culture, gov, seat, religion)
        self.ps[pid] = ps
        parts = [ref("country", pid, "founded")]
        if parent >= 0:
            parts.append(ref("country", parent, "former ruler"))
        ev = self.event(etype, year, participants=parts, location=ref("settlement", seat), causes=causes,
                        importance=importance, data=data or {})
        ev.consequences.append({"type": "polity_created", "country": pid})
        c.origin_event = ev.id
        c.governments.append([gov, int(year), ev.id])
        c.capitals.append([seat, int(year), ev.id])
        c.religions.append([religion, int(year), ev.id])
        for sid in [seat] + members:
            self.transfer(sid, pid, year, ev.id, ev)
        if ruler is None:
            ruler = self.new_figure(year - self.rng.randint(24, 46), culture, pid, ["founder"], year, mortal=False)
        else:
            ruler.polity = pid
        if gov in MONARCHIES or GOVERNMENTS[gov]["succession"] == "hereditary":
            ps.dynasty = self.new_dynasty(ruler, pid, year, ev.id).id
        self.set_ruler(pid, ruler, year)
        ev.participants.append(ref("figure", ruler.id, "founder"))
        c.colour = self._colour(pid, parent)
        c.flag = self._flag(pid, parent)
        c.name_spec = self._country_name_spec(pid, seat, origin)
        self._strength_cache.clear()
        return c, ev

    def end_polity(self, pid: int, year: int, eid: int, successor: int = -1, how: str = "deposed") -> None:
        c = self.countries[pid]
        ps = self.ps[pid]
        if not ps.alive:
            return
        ps.alive = False
        c.ended = int(year)
        c.end_event = int(eid)
        c.successor = successor
        if c.rulers and c.rulers[-1][2] is None:
            c.rulers[-1][2] = int(year)
            c.rulers[-1][3] = how
            self.figures[c.rulers[-1][0]].attrs["last_active"] = int(year)
        self.events[eid].consequences.append({"type": "polity_dissolved", "country": pid})
        for key in [k for k in self.alliances if pid in k]:
            self.ended_alliances.append({**self.alliances.pop(key), "a": key[0], "b": key[1], "ended": int(year)})
        for d in (self.pacts, self.ties):
            for key in [k for k in d if pid in k]:
                d.pop(key)
        for w in self.wars:
            for side in w.sides:
                if pid in side:
                    side.remove(pid)
        ps.claims.clear()
        self._nb_cache.clear()

    def ensure_capital(self, pid: int, year: int, cause: int) -> None:
        ps = self.ps[pid]
        if not ps.alive or ps.capital in ps.settlements:
            return
        if not ps.settlements:
            ev = self.event("polity_collapse", year, participants=[ref("country", pid, "collapsed")], causes=[cause],
                            importance=2)
            self.end_polity(pid, year, ev.id)
            return
        new = max(ps.settlements, key=lambda s: self.settlements[s].population)
        ev = self.event("capital_moved", year, participants=[ref("country", pid, "")], location=ref("settlement", new),
                        causes=[cause], importance=2, data={"from": ps.capital, "to": new, "reason": "lost"})
        ev.consequences.append({"type": "capital_changed", "country": pid, "from": ps.capital, "to": new})
        ps.capital = new
        self.countries[pid].capitals.append([new, int(year), ev.id])

    def ruin(self, sid: int, year: int, eid: int, reason: str, fix_capital: bool = True) -> None:
        s = self.settlements[sid]
        if s.ruined is not None:
            return
        s.ruined = int(year)
        s.ruin_event = int(eid)
        s.pop_history.append([int(year), 0])
        s.population = 0.0
        s.ruin_reason = reason
        pid = self.owner[sid]
        if eid >= 0:
            self.events[eid].consequences.append({"type": "settlement_destroyed", "settlement": sid})
        for o in self.adj.pop(sid, {}):
            self.adj.get(o, {}).pop(sid, None)
        if pid >= 0:
            self.ps[pid].settlements.discard(sid)
            self._nb_cache.clear()
            self._strength_cache.pop(pid, None)
            if fix_capital:
                self.ensure_capital(pid, year, eid)
        for lid in s.landmarks:
            if self.landmarks[lid].status == "standing":
                self.landmarks[lid].status = "ruined"
                self.landmarks[lid].status_event = int(eid)
                self.landmarks[lid].status_year = int(year)
        self.catch_dirty = True

    # =============================================================== process
    def run(self) -> None:
        self._seed_prehistory()
        T = self.T
        for year in range(1, T + 1):
            self._strength_cache.clear()
            if self.collapse_year is not None and year == self.collapse_year:
                self._collapse(year)
            if year % 5 == 0 or year == 1:
                if self.catch_dirty:
                    self._catch_rebuild()
                self._found_settlements(year)
                self._grow(year, 5)
                self._integrate(year)
                if self.adj_dirty:
                    self._rebuild_adj()
            if self.adj_dirty:
                self._rebuild_adj()
            self._steering(year)
            self._form_polities(year)
            self._mortality(year)
            self._war_tick(year)
            self._consider_wars(year)
            self._diplomacy(year)
            if year % 10 == 0:
                borders.consolidate(self, year)
            self._internal(year)
            self._calamities(year)
            self._religion(year)
            self._landmarks(year)
            self._industry(year)
            phase2.notables(self, year)
            phase2.economy(self, year)
            if year % 5 == 0:
                self._drift(year)
            if year % 25 == 0:
                self._assimilate(year)
                phase2.cultural_drift(self, year)
                phase2.cultural_fusion(self, year)
                for s in self.settlements:
                    if s.ruined is None:
                        s.pop_history.append([year, round(s.population)])
        borders.final_consolidation(self, T)
        for s in self.settlements:
            if s.ruined is None and (not s.pop_history or s.pop_history[-1][0] != T):
                s.pop_history.append([T, round(s.population)])
        self._finalise()

    # ------------------------------------------------------------ prehistory
    def _seed_prehistory(self) -> None:
        rng = self.rng
        cell_site = {s.cell: i for i, s in enumerate(self.sites)}
        scifi = self.setting.key == "scifi"
        landfall = None
        if scifi:
            hearth = self.cultures[0].hearth
            landfall = self.event("landfall", 1, location={"kind": "cell", "id": int(hearth)}, importance=5,
                                  data={"cultures": [c.id for c in self.cultures]})
        hearths = []
        for cul in self.cultures:
            idx = cell_site.get(cul.hearth)
            if idx is None:
                continue
            year = 1 if scifi else -rng.randint(80, 420)
            s = self.found(idx, year, -1, -1, "landfall" if scifi else "hearth", False, culture=cul.id)
            s.population = self.setting.base_capacity * (0.05 if not scifi else 0.03) * rng.uniform(0.7, 1.3)
            s.pop_history = [[year, round(s.population * 0.3)]]
            hearths.append(s)
            if not scifi:
                for _ in range(rng.randint(1, 2)):
                    self._found_one(year + rng.randint(20, 70), forced_founder=s.id)
        if scifi:
            for s in hearths:
                self.create_polity(1, s.id, "landfall", gov="colonial_administration", causes=[landfall.id],
                                   etype="colony_founded", importance=4)
        elif hearths:
            first = max(hearths, key=lambda s: s.population * s.site_score)
            members = [o for o in self.adj_neighbors_of(first.id) if self.owner[o] < 0
                       and self.settlements[o].culture == first.culture]
            self.create_polity(1, first.id, "emergence", members=members, importance=4, data={"epoch": True})

    def adj_neighbors_of(self, sid: int) -> list[int]:
        if self.adj_dirty:
            self._rebuild_adj()
        return sorted(self.adj.get(sid, {}).keys())

    # -------------------------------------------------------------- founding
    def _found_one(self, year: int, forced_founder: int | None = None) -> Settlement | None:
        rng = self.rng
        reach = 7.0 + 30.0 * min(1.0, max(year, 0) / (self.T * 0.6))
        if self.setting.key == "scifi":
            reach *= 1.6
        cand, weights = [], []
        for i, site in enumerate(self.sites):
            if self.site_used[i]:
                continue
            d = self.dist[site.cell]
            if forced_founder is not None:
                fs = self.settlements[forced_founder]
                d = math.dist(self.geo.mesh.points[site.cell], self.geo.mesh.points[fs.cell]) / self.geo.mesh.spacing * 1.3
                if d > 9:
                    continue
            elif d > reach:
                continue
            cand.append(i)
            weights.append((site.score + 0.05) ** 2 * math.exp(-d / 7.0))
        if not cand:
            return None
        idx = rng.weighted(cand, weights)
        cell = self.sites[idx].cell
        founder = forced_founder if forced_founder is not None else int(self.catch[cell])
        if founder < 0:
            return None
        fs = self.settlements[founder]
        polity = self.owner[founder]
        overseas = self.geo.landmass[cell] != self.geo.landmass[fs.cell]
        if polity >= 0 and not self.ps[polity].alive:
            polity = -1
        if polity >= 0 and self.dist[cell] > 14 and not overseas:
            polity = -1      # beyond the state's reach: settlers found an independent community
        reason = "colonisation"
        res = self.res.cell_resources.get(int(cell), [])
        if any(r in ("iron", "gold", "silver", "copper", "tin", "gems", "coal", "aether_crystals", "moonsilver",
                     "exotic_crystals", "rare_earths", "uranium") for r in res):
            reason = "mining"
        elif polity >= 0 and self.in_war(polity) and rng.random() < 0.5:
            reason = "frontier_fort"
        elif "harbour" in self.sites[idx].factors:
            reason = "harbour"
        if overseas:
            reason = "overseas_colony" if polity >= 0 else "overseas_settlement"
        notable = overseas or rng.random() < 0.12 + 0.25 * self.detail
        causes = []
        if reason == "frontier_fort" and polity >= 0:
            causes = [w.event.id for w in self.wars if polity in w.sides[0] or polity in w.sides[1]][:1]
        return self.found(idx, year, founder, polity, reason, notable and year > 0, causes=causes, overseas=overseas)

    def _found_settlements(self, year: int) -> None:
        target_total = self.cfg.settlements * 1.06
        speed = 5.0 if self.setting.key == "scifi" else 3.2
        frac = min(1.0, 1.05 * (1 - math.exp(-speed * year / self.T)))
        active = sum(1 for s in self.settlements)
        want = int(frac * target_total) - active
        for _ in range(max(0, min(want, 25))):
            if self._found_one(year) is None:
                break

    # ---------------------------------------------------------------- growth
    def _grow(self, year: int, dt: int) -> None:
        r = 0.022
        for s in self.settlements:
            if s.ruined is not None:
                continue
            k = self.capacity(s, year)
            if s.population < k:
                s.population += r * s.population * (1 - s.population / k) * dt
            else:
                s.population -= (s.population - k) * 0.05 * dt
            if s.population < 40 and year - s.founded > 30:
                self.ruin(s.id, year, -1, "abandoned")

    def _integrate(self, year: int) -> None:
        rng = self.rng
        for s in self.settlements:
            if s.ruined is not None or self.owner[s.id] >= 0:
                continue
            cands = [self.owner[o] for o in self.adj.get(s.id, {}) if self.owner[o] >= 0]
            if not cands:
                continue
            pid = max(set(cands), key=lambda p: (cands.count(p), -p))
            ps = self.ps[pid]
            p = 0.1 * (1.6 if ps.culture == s.culture else 0.5) * (1.0 + 0.6 * self.cfg.political_complexity)
            if self.era(year).tech in ("industrial", "modern", "future"):
                p *= 3
            if rng.random() < p:
                threshold = self.setting.base_capacity * 0.04
                if s.population > threshold:
                    ev = self.event("submission", year, participants=[ref("settlement", s.id, "submitted"),
                                                                      ref("country", pid, "overlord")],
                                    location=ref("settlement", s.id), importance=1)
                    self.transfer(s.id, pid, year, ev.id, ev)
                else:
                    self.transfer(s.id, pid, year, -1)

    def _form_polities(self, year: int) -> None:
        rng = self.rng
        threshold = self.setting.base_capacity * 0.035
        for s in self.settlements:
            if s.ruined is not None or self.owner[s.id] >= 0 or s.population < threshold:
                continue
            if rng.random() > 0.06 * self.steer["formation"]:
                continue
            members = [o for o in self.adj.get(s.id, {}) if self.owner[o] < 0
                       and self.settlements[o].ruined is None
                       and self.settlements[o].culture == s.culture
                       and self.settlements[o].population < s.population]
            self.create_polity(year, s.id, "emergence", members=members, importance=3 if year < self.T * 0.3 else 2)

    # ---------------------------------------------------------------- rulers
    def _mortality(self, year: int) -> None:
        rng = self.rng
        for pid in self.alive_ids():
            ps = self.ps[pid]
            f = self.figures[ps.ruler]
            age = year - f.born
            p = 0.004 + 0.0001 * math.exp(0.085 * min(age, 110))
            if rng.random() < p:
                f.died = year
                f.death_cause = "natural"
                f.attrs["last_active"] = year
                self.succession(pid, year, "died")
            elif year >= ps.term_end:
                self.succession(pid, year, "term ended")

    def _make_heir(self, old: Figure, year: int, pid: int) -> Figure:
        rng = self.rng
        born = max(old.born + rng.randint(18, 42), year - 62)
        if born > year:
            born = year - rng.randint(0, 4)
        return self.new_figure(born, old.culture, pid, ["heir"], year, dynasty=self.ps[pid].dynasty,
                               parent=old.id, mortal=False)

    def succession(self, pid: int, year: int, cause: str, cause_events=()) -> None:
        ps = self.ps[pid]
        mode = GOVERNMENTS[ps.gov]["succession"]
        old = self.figures[ps.ruler]
        rng = self.rng
        if mode == "hereditary" and ps.dynasty >= 0:
            if rng.random() < 0.84:
                heir = self._make_heir(old, year, pid)
                self.set_ruler(pid, heir, year, cause)
            else:
                self.succession_crisis(pid, year, old, cause, cause_events)
        else:
            leader = self.new_figure(year - rng.randint(38, 66), ps.culture, pid, [], year, mortal=False)
            self.set_ruler(pid, leader, year, cause)
            if cause == "term ended":
                old.died = None
                end = old.born + rng.randint(60, 88)
                old.died = end if year < end < self.T else (None if end >= self.T else year + 1)

    def succession_crisis(self, pid: int, year: int, old: Figure, cause: str, cause_events=()) -> None:
        rng = self.rng
        ps = self.ps[pid]
        ev = self.event("succession_crisis", year,
                        participants=[ref("country", pid, ""), ref("figure", old.id, "late ruler")],
                        causes=cause_events, importance=3, data={})
        ps.instability = min(1.0, ps.instability + 0.3)
        ps.recent.append((year, ev.id))
        tied = [q for q in sorted(self.neighbors(pid) | {k[0] if k[1] == pid else k[1] for k in self.ties if pid in k})
                if q != pid and self.ps[q].alive and (min(pid, q), max(pid, q)) in self.ties]
        r = rng.random()
        if tied and r < 0.4:
            q = max(tied, key=self.strength)
            tie_ev = self.ties[(min(pid, q), max(pid, q))]["event"]
            if self.op(pid, q) > -5 and self.strength(q) > self.strength(pid) * 0.5:
                u = self.event("union", year, participants=[ref("country", q, "inheritor"), ref("country", pid, "inherited")],
                               location=ref("settlement", ps.capital), causes=[ev.id, tie_ev], importance=4,
                               data={"kind": "personal union"})
                for sid in sorted(ps.settlements):
                    self.transfer(sid, q, year, u.id, u)
                self.end_polity(pid, year, u.id, successor=q, how="died")
                ev.data["outcome"] = "union"
                return
            ev.data["outcome"] = "succession_war"
            self.start_war(q, pid, year, "succession", [ev.id, tie_ev], {"claimant_dynasty": self.ps[q].dynasty})
            heir = self.new_figure(year - rng.randint(16, 40), ps.culture, pid, [], year, dynasty=ps.dynasty, mortal=False)
            self.set_ruler(pid, heir, year, cause)
            return
        if r < 0.62:
            heir = self.new_figure(year - rng.randint(18, 50), ps.culture, pid, [], year, dynasty=ps.dynasty, mortal=False)
            self.set_ruler(pid, heir, year, cause)
            ev.data["outcome"] = "collateral"
            ev.participants.append(ref("figure", heir.id, "successor"))
        elif r < 0.82 or len(ps.settlements) < 3:
            noble = self.new_figure(year - rng.randint(25, 50), ps.culture, pid, ["usurper"], year, mortal=False)
            d = self.new_dynasty(noble, pid, year, ev.id)
            ps.dynasty = d.id
            self.set_ruler(pid, noble, year, cause)
            ev.data["outcome"] = "new_dynasty"
            ev.participants.append(ref("figure", noble.id, "successor"))
            ev.consequences.append({"type": "dynasty_changed", "country": pid, "dynasty": d.id})
        else:
            ev.data["outcome"] = "civil_war"
            self.civil_war(pid, year, [ev.id])

    def _split_region(self, pid: int) -> tuple[int, list[int]] | None:
        ps = self.ps[pid]
        pts = self.geo.mesh.points
        cap = self.settlements[ps.capital]
        others = [s for s in sorted(ps.settlements) if s != ps.capital]
        if len(others) < 2:
            return None
        seat = max(others, key=lambda s: self.settlements[s].population *
                   math.dist(pts[self.settlements[s].cell], pts[cap.cell]))
        sc = pts[self.settlements[seat].cell]
        cc = pts[cap.cell]
        region = [s for s in others if math.dist(pts[self.settlements[s].cell], sc) <
                  math.dist(pts[self.settlements[s].cell], cc)]
        if seat not in region:
            region.append(seat)
        if not region or len(region) >= len(ps.settlements):
            return None
        return seat, region

    def civil_war(self, pid: int, year: int, causes) -> None:
        rng = self.rng
        ps = self.ps[pid]
        split = self._split_region(pid)
        rebel = self.new_figure(year - rng.randint(25, 50), ps.culture, pid, ["pretender"], year, mortal=False)
        dur = rng.randint(1, 6)
        ev = self.event("civil_war", year, end_year=min(year + dur, self.T),
                        participants=[ref("country", pid, "loyalists"), ref("figure", ps.ruler, "incumbent"),
                                      ref("figure", rebel.id, "pretender")],
                        causes=causes, importance=3, data={})
        ps.instability = min(1.0, ps.instability + 0.3)
        ps.recent.append((year, ev.id))
        r = rng.random()
        if split and r < (0.45 if len(ps.settlements) < 20 else 0.7):
            seat, region = split
            new, sec = self.create_polity(year, seat, "secession", parent=pid, members=region, causes=[ev.id],
                                          etype="secession", ruler=rebel, importance=3)
            ev.data["outcome"] = "secession"
            ev.consequences.append({"type": "polity_created", "country": new.id})
            self.add_opinion(pid, new.id, -40, year, sec.id, "secession")
            new_ps = self.ps[new.id]
            for sid in sorted(region, key=lambda s: -self.settlements[s].population)[:3]:
                ps.claims[sid] = {"since": year, "event": sec.id}
        elif r < 0.75:
            d = self.new_dynasty(rebel, pid, year, ev.id) if ps.gov in MONARCHIES else None
            if d:
                ps.dynasty = d.id
                ev.consequences.append({"type": "dynasty_changed", "country": pid, "dynasty": d.id})
            old = self.figures[ps.ruler]
            if rng.random() < 0.5:
                old.died = year
                old.death_cause = "killed in civil war"
            self.set_ruler(pid, rebel, year, "overthrown")
            ev.data["outcome"] = "usurpation"
        else:
            rebel.died = year + rng.randint(0, dur) if year + dur < self.T else None
            rebel.death_cause = "executed"
            ev.data["outcome"] = "loyalist victory"

    # ------------------------------------------------------------------ wars
    def _steering(self, year: int) -> None:
        self.steer = {"war": 1.0, "revolt": 1.0, "formation": 1.0, "annex": 1.0}
        if year < self.T * 0.5:
            return
        active = sum(1 for pid in self.alive_ids() if self.ps[pid].settlements)
        ratio = active / max(1, self.cfg.countries)
        if ratio > 1.25:
            k = min(2.5, ratio)
            self.steer = {"war": 1.0 + 0.6 * k, "revolt": 0.4, "formation": 0.3, "annex": 1.5}
        elif ratio < 0.8:
            k = min(3.0, 1 / max(ratio, 0.2))
            self.steer = {"war": 0.6, "revolt": 1.0 + 1.2 * k, "formation": 2.0, "annex": 0.5}

    def _consider_wars(self, year: int) -> None:
        rng = self.rng
        for pid in self.alive_ids():
            ps = self.ps[pid]
            if not ps.settlements or self.in_war(pid) or year - ps.last_war_end < 5:
                continue
            ruler = self.figures[ps.ruler]
            traits = self.cultures[ps.culture].traits
            p = 0.02 * self.pcf * self.steer["war"] * (1.5 if "martial" in traits else 1.0) * ruler.attrs["ambition"]
            if year < self.T * 0.08:
                p *= 0.5
            if rng.random() > p:
                continue
            pick = self._pick_target(pid, year)
            if pick:
                target, cause, causes, data = pick
                self.start_war(pid, target, year, cause, causes, data)

    def _pick_target(self, pid: int, year: int):
        rng = self.rng
        ps = self.ps[pid]
        my_res = self.polity_resources(pid)
        best = None
        for q in sorted(self.neighbors(pid)):
            qs = self.ps[q]
            key = (min(pid, q), max(pid, q))
            if key in self.alliances or ps.truce.get(q, -1) > year or not qs.settlements:
                continue
            reasons: list[tuple[float, str, list[int], dict]] = []
            claims = [sid for sid in ps.claims if self.owner[sid] == q]
            if claims:
                reasons.append((2.5 + 0.5 * len(claims), "claim", [ps.claims[s]["event"] for s in claims],
                                {"settlements": claims}))
            op = self.op(pid, q)
            if op < -15:
                last = [e for a, b, y, d, e, f in self.ledger if (a, b) == key and f == "war"]
                reasons.append((min(2.0, -op / 25), "rivalry", last[-1:], {}))
            r1, r2 = self.religions[ps.religion], self.religions[qs.religion]
            if ps.religion != qs.religion and (r1.kind == "organised" or r2.kind == "organised"):
                pious = "pious" in self.cultures[ps.culture].traits
                reasons.append((0.8 * (2 if pious else 1), "religion",
                                [x for x in (r1.founding_event, r2.founding_event) if x >= 0][:1],
                                {"religions": [ps.religion, qs.religion]}))
            wanted = [r for r in STRATEGIC if r not in my_res and r in self.polity_resources(q)]
            if wanted:
                reasons.append((0.9, "resource", [], {"resource": wanted[0]}))
            if qs.instability > 0.5:
                reasons.append((1.0, "opportunity", self.recent_causes(q, year)[-1:], {}))
            ratio = self.strength(pid) / max(1.0, self.strength(q))
            ambition = self.figures[ps.ruler].attrs["ambition"]
            if ambition > 0.95 and ratio > 1.1:
                expansionist = "expansionist" in self.cultures[ps.culture].traits
                reasons.append(((ambition - 0.85) * 2.2 + (0.6 if expansionist else 0.0), "conquest", [], {}))
            reasons.append((0.35, "border", [], {}))
            score = sum(r[0] for r in reasons) + max(-2.0, min(1.5, ratio - 1.0)) + rng.uniform(-0.5, 0.5)
            if best is None or score > best[0]:
                main = max(reasons, key=lambda r: r[0])
                best = (score, q, main[1], main[2], main[3])
        if best is None or best[0] < 1.3:
            return None
        return best[1], best[2], best[3], best[4]

    def start_war(self, a: int, d: int, year: int, cause: str, causes, data: dict | None = None) -> WarState:
        rng = self.rng
        attackers, defenders = [a], [d]
        for key in sorted(self.alliances):
            if d in key:
                ally = key[0] if key[1] == d else key[1]
                if ally != a and ally not in attackers and not self.in_war(ally) and rng.random() < 0.7:
                    defenders.append(ally)
        for key in sorted(self.alliances):
            if a in key:
                ally = key[0] if key[1] == a else key[1]
                if ally not in defenders and ally not in attackers and not self.in_war(ally) and rng.random() < 0.35:
                    attackers.append(ally)
        parts = [ref("country", a, "attacker"), ref("country", d, "defender")]
        parts += [ref("country", x, "attacker ally") for x in attackers[1:]]
        parts += [ref("country", x, "defender ally") for x in defenders[1:]]
        n = len(attackers) + len(defenders)
        ev = self.event("war", year, participants=parts, causes=causes, importance=4 if n >= 4 else 3,
                        data={"cause": cause, **(data or {}), "attackers": attackers, "defenders": defenders})
        pattern = rng.choice(["belligerents", "belligerents", "years"])
        if cause == "succession":
            pattern = "succession"
        elif cause == "claim" and data and data.get("settlements") and rng.random() < 0.4:
            pattern = "place"
            ev.name_spec["settlement"] = data["settlements"][0]
        ev.name_spec["pattern"] = pattern
        w = WarState(ev, attackers, defenders, year, rng.randint(2, 12))
        self.wars.append(w)
        for x in attackers:
            for y in defenders:
                self.add_opinion(x, y, -35, year, ev.id, "war")
        return w

    def frontier(self, a: int, b: int) -> list[int]:
        out = []
        for sid in self.ps[a].settlements:
            costs = [c for o, c in self.adj.get(sid, {}).items() if self.owner[o] == b]
            if costs:
                out.append((min(costs), sid))
        return [s for _, s in sorted(out)]

    def _commander(self, w: WarState, side: int, year: int) -> int:
        leader = w.sides[side][0]
        key = (side, leader)
        if key in w.commanders:
            f = self.figures[w.commanders[key]]
            if f.died is None or f.died > year:
                return f.id
        ps = self.ps[leader]
        ruler = self.figures[ps.ruler]
        if 18 <= year - ruler.born <= 60 and self.rng.random() < 0.35:
            cid = ruler.id
        else:
            g = self.new_figure(year - self.rng.randint(28, 55), ps.culture, leader, ["general"], year)
            cid = g.id
        w.commanders[key] = cid
        return cid

    def _war_tick(self, year: int) -> None:
        rng = self.rng
        for w in list(self.wars):
            w.sides = [[p for p in side if self.ps[p].alive and self.ps[p].settlements] for side in w.sides]
            if not w.sides[0] or not w.sides[1]:
                self.end_war(w, year, dissolved=True)
                continue
            if rng.random() < 0.6:
                self._battle(w, year)
            if w not in self.wars:
                continue
            dur = year - w.start
            if abs(w.score) >= 60 or (dur >= w.max_dur and rng.random() < 0.4) or dur > 25:
                self.end_war(w, year)

    def _battle(self, w: WarState, year: int) -> None:
        rng = self.rng
        a, d = w.sides[0][0], w.sides[1][0]
        ca, cd = self._commander(w, 0, year), self._commander(w, 1, year)
        fa, fd = self.figures[ca], self.figures[cd]
        sa = sum(self.strength(p) for p in w.sides[0])
        sd = sum(self.strength(p) for p in w.sides[1])
        ra = sa * rng.uniform(0.6, 1.4) * fa.attrs["prowess"] ** 0.5
        rd = sd * rng.uniform(0.6, 1.4) * fd.attrs["prowess"] ** 0.5 * 1.1
        win = 0 if ra > rd else 1
        margin = abs(ra - rd) / max(ra, rd, 1.0)
        w.score += (8 + 22 * margin) * (1 if win == 0 else -1)
        front_owner, other = (d, a) if rng.random() < 0.75 else (a, d)
        front = self.frontier(front_owner, other) or sorted(self.ps[front_owner].settlements)
        if not front:
            return
        loc = rng.choice(front[:5])
        mob = 0.02 if self.era(year).tech in ("ancient", "medieval") else 0.012
        army_a = int(sa * mob * rng.uniform(0.25, 0.6))
        army_d = int(sd * mob * rng.uniform(0.25, 0.6))
        loss = rng.uniform(0.05, 0.22)
        winner, loser = (a, d) if win == 0 else (d, a)
        cw, cl = (fa, fd) if win == 0 else (fd, fa)
        ev = self.event("battle", year, parent=w.event.id,
                        participants=[ref("country", winner, "victor"), ref("country", loser, "defeated"),
                                      ref("figure", cw.id, "victorious commander"),
                                      ref("figure", cl.id, "defeated commander")],
                        location=ref("settlement", loc), importance=2 if army_a + army_d > 20000 else 1,
                        data={"victor": winner, "armies": {str(a): army_a, str(d): army_d},
                              "casualties": int((army_a + army_d) * loss)})
        ev.causes = [w.event.id]
        river = self.geo.river_of[self.settlements[loc].cell]
        ev.name_spec = {"pattern": "place", "settlement": loc}
        if river >= 0 and rng.random() < 0.3:
            fid = next((f.id for f in self.geo.features if f.kind == "river" and f.data.get("river_index") == int(river)), None)
            if fid is not None:
                ev.name_spec = {"pattern": "feature", "feature": fid}
        for f, k in ((cw, "battles_won"), (cl, "battles_lost")):
            f.deeds[k] = f.deeds.get(k, 0) + 1
            f.attrs["last_active"] = year
        if rng.random() < 0.07:
            cl.died = year
            cl.death_cause = "battle"
            ev.data["commander_killed"] = cl.id
            pl = self.ps[loser]
            if pl.ruler == cl.id:
                self.succession(loser, year, "killed in battle", [ev.id])
        s = self.settlements[loc]
        if self.owner[loc] == loser and rng.random() < 0.25:
            frac = rng.uniform(0.12, 0.3)
            s.population *= 1 - frac
            ev.consequences.append({"type": "population_change", "settlement": loc, "change": -round(frac, 2)})
            ev.data["sacked"] = True
            ev.name_spec = {"pattern": "siege", "settlement": loc}
            if s.population < 700 and rng.random() < 0.2:
                self.ruin(loc, year, ev.id, "destroyed in war")

    def end_war(self, w: WarState, year: int, dissolved: bool = False) -> None:
        rng = self.rng
        ev = w.event
        ev.end_year = int(year)
        self.wars.remove(w)
        everyone = w.sides[0] + w.sides[1]
        for p in everyone:
            self.ps[p].last_war_end = year
        if dissolved or not w.sides[0] or not w.sides[1]:
            ev.data["outcome"] = {"type": "dissolved"}
            return
        a, d = w.sides[0][0], w.sides[1][0]
        if abs(w.score) < 18:
            outcome = {"type": "white_peace", "winner": None}
            winner = loser = None
        else:
            winner, loser = (a, d) if w.score > 0 else (d, a)
            outcome = {"type": "victory", "winner": winner, "loser": loser}
        loc = self.ps[loser].capital if loser is not None else self.ps[d].capital
        parts = [ref("country", p, "victor" if winner is not None and p in w.sides[0 if w.score > 0 else 1]
                     else ("vanquished" if winner is not None else "signatory")) for p in everyone]
        parts += [ref("figure", self.ps[p].ruler, "signatory") for p in (a, d)]
        treaty = self.event("treaty", year, participants=parts, location=ref("settlement", loc), causes=[ev.id],
                            parent=ev.id, importance=max(1, ev.importance - 1), data={"terms": []},
                            name_spec={"pattern": "place", "settlement": loc})
        if winner is not None:
            lps, wps = self.ps[loser], self.ps[winner]
            annex = ((len(lps.settlements) <= 2 and abs(w.score) >= 50)
                     or (self.strength(loser) < 0.2 * self.strength(winner) * self.steer["annex"] and abs(w.score) >= 70))
            if annex:
                treaty.data["terms"].append("annexation")
                for sid in sorted(lps.settlements):
                    self.transfer(sid, winner, year, treaty.id, treaty)
                outcome["type"] = "annexation"
                self.end_polity(loser, year, treaty.id, successor=winner)
                ev.importance = max(ev.importance, 4 if len(lps.settlements) > 4 else 3)
            else:
                n = int(max(1, min(4, (abs(w.score) - 10) // 20 + 1)))
                front = self.frontier(loser, winner)
                claimed = [s for s in front if s in wps.claims]
                order = claimed + [s for s in front if s not in claimed]
                taken = [s for s in order if s != lps.capital][:n]
                for sid in taken:
                    self.transfer(sid, winner, year, treaty.id, treaty)
                    if lps.alive:
                        lps.claims[sid] = {"since": int(year), "event": treaty.id}
                        treaty.consequences.append({"type": "claim_created", "country": loser, "settlement": sid})
                if taken:
                    treaty.data["terms"].append("cession")
                    self.add_opinion(loser, winner, -25, year, treaty.id, "territorial_loss")
                treaty.data["terms"].append("reparations" if rng.random() < 0.5 else "recognition")
            wr = self.figures[wps.ruler]
            wr.deeds["wars_won"] = wr.deeds.get("wars_won", 0) + 1
            gained = sum(1 for c in treaty.consequences if c["type"] == "settlement_transfer")
            wr.deeds["conquests"] = wr.deeds.get("conquests", 0) + gained
            if lps.ruler >= 0:
                lr = self.figures[lps.ruler]
                lr.deeds["wars_lost"] = lr.deeds.get("wars_lost", 0) + 1
            lps.instability = min(1.0, lps.instability + 0.25)
            lps.recent.append((year, treaty.id))
            if lps.alive:
                self.ensure_capital(loser, year, treaty.id)
        else:
            treaty.data["terms"].append("status quo")
        truce = rng.randint(12, 30)
        for x in w.sides[0]:
            for y in w.sides[1]:
                if self.ps[x].alive and self.ps[y].alive:
                    self.ps[x].truce[y] = year + truce
                    self.ps[y].truce[x] = year + truce
        ev.data["outcome"] = outcome
        ev.data["warscore"] = round(w.score)

    # ------------------------------------------------------------ diplomacy
    def _diplomacy(self, year: int) -> None:
        rng = self.rng
        ec = 0.5 + self.cfg.economic_complexity
        for pid in self.alive_ids():
            ps = self.ps[pid]
            if not ps.settlements:
                continue
            traits = self.cultures[ps.culture].traits
            allies = [k for k in self.alliances if pid in k]
            nbs = self.neighbors(pid)
            if len(allies) < 2 and rng.random() < 0.012 * self.pcf * (0.4 if "insular" in traits else 1.0):
                mine = self.strength(pid)
                rivals = [q for q in sorted(nbs) if self.op(pid, q) < -20
                          or (self.strength(q) > 1.6 * mine and self.op(pid, q) < 10)]
                if rivals:
                    rival = rng.choice(rivals)
                    cands = [x for x in self.alive_ids() if x not in (pid, rival)
                             and (min(pid, x), max(pid, x)) not in self.alliances
                             and self.op(x, rival) < 10 and self.op(pid, x) > -10 and not self.at_war(pid, x)
                             and (x in nbs or x in self.neighbors(rival))]
                    if cands:
                        x = max(cands, key=lambda c: (self.op(pid, c), -c))
                        last = [e for a, b, y, d, e, f in self.ledger
                                if f == "war" and rival in (a, b) and (pid in (a, b) or x in (a, b))]
                        ev = self.event("alliance", year,
                                        participants=[ref("country", pid, "signatory"), ref("country", x, "signatory"),
                                                      ref("country", rival, "common rival")],
                                        causes=last[-1:], importance=2, data={"against": rival})
                        ev.consequences.append({"type": "alliance_formed", "a": pid, "b": x})
                        self.alliances[(min(pid, x), max(pid, x))] = {"since": year, "event": ev.id, "against": rival}
                        self.add_opinion(pid, x, 30, year, ev.id, "alliance")
            if rng.random() < 0.008 * ec * (2.0 if "mercantile" in traits else 1.0):
                mine = self.polity_resources(pid)
                cands = []
                for q in sorted(nbs):
                    if (min(pid, q), max(pid, q)) in self.pacts or self.op(pid, q) < -10 or self.at_war(pid, q):
                        continue
                    theirs = self.polity_resources(q)
                    give, get = sorted(mine - theirs), sorted(theirs - mine)
                    if give or get:
                        cands.append((len(give) + len(get), q, give, get))
                if cands:
                    _, q, give, get = max(cands)
                    ev = self.event("trade_pact", year, participants=[ref("country", pid, "signatory"),
                                                                       ref("country", q, "signatory")],
                                    importance=1, data={"exports": {str(pid): give[:3], str(q): get[:3]}})
                    self.pacts[(min(pid, q), max(pid, q))] = {"since": year, "event": ev.id}
                    self.add_opinion(pid, q, 15, year, ev.id, "trade_pact")
            if ps.gov in MONARCHIES and rng.random() < 0.005:
                cands = [q for q in sorted(nbs) if self.ps[q].gov in MONARCHIES
                         and (min(pid, q), max(pid, q)) not in self.ties and self.op(pid, q) > -20
                         and not self.at_war(pid, q)]
                if cands:
                    q = rng.choice(cands)
                    ev = self.event("marriage_alliance", year,
                                    participants=[ref("country", pid, "house"), ref("country", q, "house"),
                                                  ref("figure", ps.ruler, "monarch"),
                                                  ref("figure", self.ps[q].ruler, "monarch")], importance=1,
                                    data={"dynasties": [ps.dynasty, self.ps[q].dynasty]})
                    self.ties[(min(pid, q), max(pid, q))] = {"since": year, "event": ev.id}
                    self.add_opinion(pid, q, 20, year, ev.id, "dynastic_tie")
        for key in sorted(self.alliances):
            al = self.alliances[key]
            if self.op(*key) < -20 or rng.random() < 0.003:
                ev = self.event("alliance_broken", year, participants=[ref("country", key[0], ""),
                                                                       ref("country", key[1], "")],
                                causes=[al["event"]], importance=1)
                ev.consequences.append({"type": "alliance_broken", "a": key[0], "b": key[1]})
                self.ended_alliances.append({**self.alliances.pop(key), "a": key[0], "b": key[1], "ended": year})
                self.add_opinion(key[0], key[1], -15, year, ev.id, "broken_alliance")

    def _drift(self, year: int) -> None:
        for pid in self.alive_ids():
            for q in self.neighbors(pid):
                if q <= pid:
                    continue
                a, b = self.ps[pid], self.ps[q]
                delta = 0.0
                if a.culture == b.culture:
                    delta += 1.0
                if a.religion == b.religion:
                    delta += 0.8
                elif self.religions[a.religion].kind == "organised" and self.religions[b.religion].kind == "organised":
                    delta -= 1.0
                self.opinion[(pid, q)] += delta
        for k in list(self.opinion):
            self.opinion[k] *= 0.93     # 5-year decay toward neutral

    # ------------------------------------------------------------- internal
    def _internal(self, year: int) -> None:
        rng = self.rng
        era = self.era(year)
        for pid in self.alive_ids():
            ps = self.ps[pid]
            if not ps.alive or not ps.settlements:
                continue
            ps.instability = max(0.0, ps.instability - 0.03)
            n = len(ps.settlements)
            # revolts by minority regions or distant provinces
            if n >= 3 and rng.random() < 0.004 * self.pcf * self.steer["revolt"] * (1 + 2 * ps.instability):
                self._revolt(pid, year)
                if not ps.alive:
                    continue
            # overextension: very large realms fracture
            if n > 12 and rng.random() < 0.003 * (n - 12) / 10 * self.steer["revolt"] * (1 + ps.instability):
                self.civil_war(pid, year, self.recent_causes(pid, year))
                if not ps.alive:
                    continue
            # government change; small-state forms are outgrown, large monarchies drift toward empire
            outdated = (ps.gov not in era.governments or (ps.gov == "city_state" and n > 4)
                        or (ps.gov == "principality" and n > 8) or (ps.gov == "chiefdom" and n > 6)
                        or (ps.gov in ("feudal_monarchy", "absolute_monarchy") and n >= 14 and "empire" in era.governments))
            p = (0.0012 + (0.025 if outdated else 0.0) + 0.008 * ps.instability) * self.pcf
            if rng.random() < p:
                self._change_government(pid, year)
            # voluntary capital move
            if rng.random() < 0.0008:
                cap = self.settlements[ps.capital]
                big = max(ps.settlements, key=lambda s: self.settlements[s].population)
                if big != ps.capital and self.settlements[big].population > 2 * cap.population:
                    ev = self.event("capital_moved", year, participants=[ref("country", pid, ""),
                                                                         ref("figure", ps.ruler, "ruler")],
                                    location=ref("settlement", big), importance=2,
                                    data={"from": ps.capital, "to": big, "reason": "growth"})
                    ev.consequences.append({"type": "capital_changed", "country": pid, "from": ps.capital, "to": big})
                    ps.capital = big
                    self.countries[pid].capitals.append([big, year, ev.id])
            # federation / voluntary union of kindred states
            if era.tech in ("industrial", "modern", "future") and rng.random() < 0.0015 * self.steer["annex"]:
                for q in sorted(self.neighbors(pid)):
                    qs = self.ps[q]
                    if qs.culture == ps.culture and self.op(pid, q) > 35 and len(qs.settlements) < n:
                        u = self.event("union", year, participants=[ref("country", pid, "union"),
                                                                    ref("country", q, "joined")],
                                       location=ref("settlement", qs.capital), importance=4,
                                       data={"kind": "federation"})
                        for sid in sorted(qs.settlements):
                            self.transfer(sid, pid, year, u.id, u)
                        self.end_polity(q, year, u.id, successor=pid, how="union")
                        break

    def _region_cluster(self, seeds: list[int], allowed: set[int]) -> list[int]:
        out, stack = set(seeds[:1]), list(seeds[:1])
        while stack:
            s = stack.pop()
            for o in self.adj.get(s, {}):
                if o in allowed and o not in out:
                    out.add(o)
                    stack.append(o)
        return sorted(out)

    def _revolt(self, pid: int, year: int) -> None:
        rng = self.rng
        ps = self.ps[pid]
        minority = [s for s in sorted(ps.settlements) if s != ps.capital and self.settlements[s].culture != ps.culture]
        if minority:
            by_culture: dict[int, list[int]] = defaultdict(list)
            for s in minority:
                by_culture[self.settlements[s].culture].append(s)
            culture = max(by_culture, key=lambda c: (sum(self.settlements[s].population for s in by_culture[c]), -c))
            members = by_culture[culture]
            seat = max(members, key=lambda s: self.settlements[s].population)
            region = self._region_cluster([seat], set(members))
            kind = "independence"
        else:
            if len(ps.settlements) < 8:
                return
            split = self._split_region(pid)
            if not split:
                return
            seat, region = split
            kind = "secession"
        acquisition = [self.settlements[s].owners[-1][2] for s in region if self.settlements[s].owners[-1][2] >= 0]
        causes = sorted(set(acquisition))[-2:] + self.recent_causes(pid, year)
        leader = self.new_figure(year - rng.randint(22, 50), self.settlements[seat].culture, pid, ["rebel"], year,
                                 mortal=False)
        region_pop = sum(self.settlements[s].population for s in region)
        total = sum(self.settlements[s].population for s in ps.settlements) or 1
        success = rng.random() < 0.35 + 0.35 * ps.instability + 0.4 * (region_pop / total) - 0.1
        ev = self.event("revolt", year, participants=[ref("country", pid, "suppressor"),
                                                      ref("figure", leader.id, "rebel leader")],
                        location=ref("settlement", seat), causes=causes, importance=2,
                        data={"kind": kind, "settlements": region})
        if not success:
            ev.data["outcome"] = "suppressed"
            ps.instability = min(1.0, ps.instability + 0.1)
            if rng.random() < 0.6:
                leader.died = year
                leader.death_cause = "executed"
            else:
                leader.died = year + rng.randint(5, 40)
                leader.died = leader.died if leader.died < self.T else None
            return
        # kin state with claims may absorb the region instead
        kin = [q for q in sorted(self.neighbors(pid)) if self.ps[q].culture == self.settlements[seat].culture
               and any(s in self.ps[q].claims for s in region)]
        if kin:
            q = kin[0]
            ev.data["outcome"] = "reunification"
            ev.participants.append(ref("country", q, "kin state"))
            for sid in region:
                self.transfer(sid, q, year, ev.id, ev)
            ps.claims.update({s: {"since": year, "event": ev.id}
                              for s in sorted(region, key=lambda s: -self.settlements[s].population)[:3]})
            self.ensure_capital(pid, year, ev.id)
            leader.polity = q
            return
        ev.data["outcome"] = "independence"
        ev.importance = 3
        new, ind = self.create_polity(year, seat, kind, parent=pid, members=region, causes=[ev.id], etype=kind,
                                      ruler=leader, importance=3)
        self.add_opinion(pid, new.id, -40, year, ind.id, kind)
        for sid in sorted(region, key=lambda s: -self.settlements[s].population)[:3]:
            ps.claims[sid] = {"since": year, "event": ind.id}
        ps.instability = min(1.0, ps.instability + 0.15)
        ps.recent.append((year, ind.id))
        self.ensure_capital(pid, year, ind.id)

    def _change_government(self, pid: int, year: int) -> None:
        rng = self.rng
        ps = self.ps[pid]
        era = self.era(year)
        traits = self.cultures[ps.culture].traits
        n = len(ps.settlements)
        old = ps.gov
        opts = [g for g in GOVERNMENTS[old]["next"] if g in era.governments and g != old]
        if not opts:
            opts = [g for g in era.governments if g != old]
        if not opts:
            return
        w = []
        for g in opts:
            x = 1.0
            if g == "empire":
                x = 0.0 if n < 10 else 2.0
            if g == "city_state":
                x = 0.0 if n > 2 else 1.5
            if g == "principality":
                x = 0.0 if n > 5 else 1.0
            if g in ("republic", "federal_republic") and "egalitarian" in traits:
                x *= 2
            if g in MONARCHIES and "hierarchical" in traits:
                x *= 2
            if g == "theocracy":
                x *= 2 if "pious" in traits else 0.3
            if g == "federal_republic" and n < 8:
                x *= 0.3
            w.append(x)
        if sum(w) <= 0:
            return
        new = rng.weighted(opts, w)
        violent = ps.instability > 0.45 or rng.random() < 0.25
        etype = "revolution" if violent else "reform"
        if new == "military_junta":
            etype = "coup"
        if new == "empire" and old in MONARCHIES:
            etype = "imperial_proclamation"
            violent = False
        ruler = self.figures[ps.ruler]
        ev = self.event(etype, year,
                        participants=[ref("country", pid, ""), ref("figure", ruler.id, "deposed" if violent else "reformer")],
                        causes=self.recent_causes(pid, year), importance=3 if violent else 2,
                        data={"from": old, "to": new})
        ev.consequences.append({"type": "government_changed", "country": pid, "from": old, "to": new})
        self.countries[pid].governments.append([new, int(year), ev.id])
        ps.gov = new
        hereditary_now = new in MONARCHIES or GOVERNMENTS[new]["succession"] == "hereditary"
        if violent or (old in MONARCHIES) != (new in MONARCHIES):
            leader = self.new_figure(year - rng.randint(30, 60), ps.culture, pid,
                                     ["revolutionary" if violent else "reformer"], year, mortal=False)
            if hereditary_now:
                ps.dynasty = self.new_dynasty(leader, pid, year, ev.id).id
            else:
                ps.dynasty = -1
            if violent and rng.random() < 0.35:
                ruler.died = year
                ruler.death_cause = "executed"
            self.set_ruler(pid, leader, year, "deposed" if violent else "abdicated")
            ev.participants.append(ref("figure", leader.id, "new leader"))
        else:
            ruler.deeds["reforms"] = ruler.deeds.get("reforms", 0) + 1
            lo_hi = TERMS.get(new)
            ps.term_end = year + rng.randint(*lo_hi) if lo_hi else 10 ** 9
        if violent:
            ps.instability = min(1.0, ps.instability + 0.1)
            ps.recent.append((year, ev.id))
        else:
            ps.instability = max(0.0, ps.instability - 0.1)
        flag = self.countries[pid].flag
        if flag and rng.random() < 0.6:
            flag["emblem"] = self._emblem(pid)

    # ----------------------------------------------------------- calamities
    def _calamities(self, year: int) -> None:
        rng = self.rng
        tech = self.era(year).tech
        weights = self.setting.event_weights
        alive = [s for s in self.settlements if s.ruined is None]
        if not alive:
            return
        if rng.random() < 0.012 * weights.get("plague", 1.0) * (0.35 if tech in ("modern", "future") else 1.0):
            self._plague(year, alive)
        for pid in self.alive_ids():
            ps = self.ps[pid]
            if not ps.settlements:
                continue
            setts = [self.settlements[s] for s in ps.settlements]
            arid = sum(1 for s in setts if self.geo.precipitation[s.cell] < 500) / len(setts)
            if rng.random() < 0.0025 * (0.4 + arid) * (0.3 if tech in ("modern", "future") else 1.0):
                loss = rng.uniform(0.05, 0.14)
                ev = self.event("famine", year, end_year=min(self.T, year + rng.randint(1, 3)),
                                participants=[ref("country", pid, "afflicted")],
                                location=ref("settlement", ps.capital), importance=2,
                                data={"mortality": round(loss, 2),
                                      "deaths": int(sum(s.population for s in setts) * loss * 3)})
                for s in setts:
                    s.population *= 1 - loss
                ps.instability = min(1.0, ps.instability + 0.2)
                ps.recent.append((year, ev.id))
        if rng.random() < 0.005:
            cands = [s for s in alive if self.cell_mountain_near[s.cell]]
            if cands:
                self._disaster(year, rng.choice(cands), "earthquake", (0.04, 0.15), 0.45)
        if rng.random() < 0.004:
            cands = [s for s in alive if self.geo.river_of[s.cell] >= 0]
            if cands:
                self._disaster(year, rng.choice(cands), "flood", (0.02, 0.08), 0.1)
        if rng.random() < 0.003:
            big = [s for s in alive if s.population > self.setting.base_capacity * 0.3]
            if big:
                self._disaster(year, rng.choice(big), "great_fire", (0.02, 0.06), 0.35)
        if "magic" in self.setting.special and rng.random() < 0.004 * weights.get("beast_incursion", 1.0):
            small = [s for s in alive if s.population < self.setting.base_capacity * 0.2]
            if small:
                self._disaster(year, rng.choice(small), "beast_incursion", (0.1, 0.35), 0.3)
        if "occult" in self.setting.special and rng.random() < 0.003:
            pids = [p for p in self.alive_ids() if self.ps[p].settlements]
            if pids:
                pid = rng.choice(pids)
                ev = self.event("witch_hunt", year, participants=[ref("country", pid, "")],
                                location=ref("settlement", self.ps[pid].capital), importance=1)
                self.ps[pid].instability = min(1.0, self.ps[pid].instability + 0.1)
                self.ps[pid].recent.append((year, ev.id))

    def _plague(self, year: int, alive: list[Settlement]) -> None:
        rng = self.rng
        big = [s for s in alive if s.population > 800] or alive
        origin = rng.weighted(big, [s.population * (2.0 if "harbour" in s.factors else 1.0) for s in big])
        affected = {origin.id: 0}
        frontier = [origin.id]
        for hop, p in enumerate((0.65, 0.4, 0.2), start=1):
            nxt = []
            for sid in frontier:
                for o in sorted(self.adj.get(sid, {})):
                    if o not in affected and self.settlements[o].ruined is None and rng.random() < p:
                        affected[o] = hop
                        nxt.append(o)
            frontier = nxt
        base = rng.uniform(0.12, 0.35)
        deaths = 0
        cons = []
        for sid, hop in sorted(affected.items()):
            s = self.settlements[sid]
            m = min(0.6, base * rng.uniform(0.6, 1.1) * (1.3 if hop == 0 else 1.0))
            deaths += s.population * m
            s.population *= 1 - m
            cons.append({"type": "population_change", "settlement": sid, "change": -round(m, 2)})
        polities = sorted({self.owner[s] for s in affected if self.owner[s] >= 0})
        ev = self.event("plague", year, end_year=min(self.T, year + rng.randint(1, 4)),
                        participants=[ref("country", p, "afflicted") for p in polities],
                        location=ref("settlement", origin.id), importance=3 if len(affected) > 6 else 2,
                        data={"settlements": sorted(affected), "deaths": int(deaths * 4), "mortality": round(base, 2)},
                        name_spec={"pattern": "colour", "colour": rng.choice(PLAGUE_COLOURS)})
        ev.consequences = cons
        for p in polities:
            self.ps[p].instability = min(1.0, self.ps[p].instability + 0.15)
            self.ps[p].recent.append((year, ev.id))

    def _disaster(self, year: int, s: Settlement, kind: str, loss_range, landmark_p: float) -> None:
        rng = self.rng
        loss = rng.uniform(*loss_range)
        pid = self.owner[s.id]
        parts = [ref("settlement", s.id, "struck")] + ([ref("country", pid, "")] if pid >= 0 else [])
        ev = self.event(kind, year, participants=parts, location=ref("settlement", s.id), importance=1,
                        data={"loss": round(loss, 2), "deaths": int(s.population * loss)})
        s.population *= 1 - loss
        ev.consequences.append({"type": "population_change", "settlement": s.id, "change": -round(loss, 2)})
        for lid in s.landmarks:
            lm = self.landmarks[lid]
            if lm.status == "standing" and rng.random() < landmark_p:
                lm.status, lm.status_event, lm.status_year = "ruined", ev.id, year
                ev.consequences.append({"type": "landmark_destroyed", "landmark": lid})
        if kind == "beast_incursion" and s.population < 300:
            self.ruin(s.id, year, ev.id, "overrun")

    # -------------------------------------------------------------- religion
    def _religion(self, year: int) -> None:
        rng = self.rng
        organised = [r for r in self.religions if r.kind == "organised"]
        if (len(organised) < self.org_target and self.T * 0.12 < year < self.T * 0.85
                and rng.random() < 0.006):
            self._found_religion(year)
        for pid in self.alive_ids():
            ps = self.ps[pid]
            if not ps.settlements:
                continue
            nbs = sorted(self.neighbors(pid))
            org_nb = [self.ps[q].religion for q in nbs if self.religions[self.ps[q].religion].kind == "organised"
                      and self.ps[q].religion != ps.religion]
            if org_nb and rng.random() < 0.03 * len(org_nb) / max(1, len(nbs)) * (2.0 if self.religions[ps.religion].kind == "folk" else 0.3):
                new = max(set(org_nb), key=lambda r: (org_nb.count(r), -r))
                self._convert(pid, new, year, [self.religions[new].founding_event])
        if year % 10 == 0:
            for r in organised:
                adherents = [p for p in self.alive_ids() if self.ps[p].religion == r.id]
                if len(adherents) >= 3 and r.parent < 0 and rng.random() < 0.02:
                    self._schism(r, adherents, year)

    def _found_religion(self, year: int) -> None:
        rng = self.rng
        cands = [s for s in self.settlements if s.ruined is None and self.owner[s.id] >= 0]
        if not cands:
            return
        cands.sort(key=lambda s: -s.population)
        cands = cands[:12]
        w = [s.population * (2.5 if "pious" in self.cultures[s.culture].traits else 1.0)
             * (1.8 if "scholarly" in self.cultures[s.culture].traits else 1.0) for s in cands]
        city = rng.weighted(cands, w)
        pid = self.owner[city.id]
        insp = get_inspiration(self.cultures[city.culture].inspirations[0][0])
        dw = {k: v for k, v in insp.deity_weights.items() if k in ("monotheist", "dualist", "philosophical", "pantheon")}
        dw.setdefault("monotheist", 1.0)
        structure = rng.weighted(list(dw.keys()), list(dw.values()))
        prophet = self.new_figure(year - rng.randint(28, 45), city.culture, pid, ["prophet"], year)
        deities = {"monotheist": [{"domain": "creation", "rank": "chief"}],
                   "dualist": [{"domain": "light", "rank": "chief"}, {"domain": "darkness", "rank": "adversary"}],
                   "philosophical": [{"domain": "harmony", "rank": "principle"}],
                   "pantheon": [{"domain": "sky", "rank": "chief"}, {"domain": "sun", "rank": "major"},
                                {"domain": "wisdom", "rank": "major"}]}[structure]
        practices = rng.sample(["daily communal prayer", "a written scripture", "pilgrimage to the holy city",
                                "a priesthood with a single head", "charity as a sacred duty", "fasting seasons",
                                "monastic orders"], 3)
        rel = Religion(id=len(self.religions), kind="organised", structure=structure, cultures=[city.culture],
                       deities=deities, sacred_features=[], practices=practices, founded=year, founder=prophet.id,
                       holy_city=city.id, naming_culture=city.culture)
        ev = self.event("religion_founded", year, participants=[ref("figure", prophet.id, "prophet"),
                                                                ref("religion", rel.id, "founded"),
                                                                ref("country", pid, "")],
                        location=ref("settlement", city.id), importance=4,
                        data={"religion": rel.id, "structure": structure})
        rel.founding_event = ev.id
        rel.name_spec = {"culture": city.culture, "pattern": rng.choice(["prophet", "concept", "concept"]),
                         "figure": prophet.id, "concepts": [rng.choice(["light", "way", "truth", "law", "sun", "star",
                                                                       "harmony", "heaven", "dawn"])]}
        self.religions.append(rel)
        city.religion = rel.id
        if rng.random() < 0.55:
            self._convert(pid, rel.id, year, [ev.id])

    def _convert(self, pid: int, rid: int, year: int, causes) -> None:
        ps = self.ps[pid]
        old = ps.religion
        ev = self.event("conversion", year, participants=[ref("country", pid, "converted"), ref("religion", rid, "adopted"),
                                                          ref("figure", ps.ruler, "ruler")],
                        location=ref("settlement", ps.capital), causes=causes, importance=3,
                        data={"from": old, "to": rid})
        ev.consequences.append({"type": "religion_adopted", "country": pid, "religion": rid})
        ps.religion = rid
        self.countries[pid].religions.append([rid, int(year), ev.id])
        self.settlements[ps.capital].religion = rid
        if ps.culture not in self.religions[rid].cultures:
            self.religions[rid].cultures.append(ps.culture)
        self.ps[pid].recent.append((year, ev.id))

    def _schism(self, r: Religion, adherents: list[int], year: int) -> None:
        rng = self.rng
        holy = self.settlements[r.holy_city].cell if r.holy_city >= 0 else None
        pts = self.geo.mesh.points
        far = max(adherents, key=lambda p: math.dist(pts[self.settlements[self.ps[p].capital].cell], pts[holy])
                  if holy is not None else p)
        city = self.settlements[self.ps[far].capital]
        leader = self.new_figure(year - rng.randint(30, 55), city.culture, far, ["reformer"], year)
        new = Religion(id=len(self.religions), kind="organised", structure=r.structure, cultures=[city.culture],
                       deities=[dict(d) for d in r.deities], sacred_features=list(r.sacred_features),
                       practices=rng.sample(r.practices, min(2, len(r.practices))) + ["a rival reading of scripture"],
                       founded=year, founder=leader.id, holy_city=city.id, parent=r.id, naming_culture=city.culture)
        ev = self.event("schism", year, participants=[ref("religion", r.id, "parent faith"), ref("religion", new.id, "new faith"),
                                                      ref("figure", leader.id, "reformer"), ref("country", far, "")],
                        location=ref("settlement", city.id), causes=[r.founding_event], importance=3,
                        data={"religion": new.id, "parent": r.id})
        new.founding_event = ev.id
        new.name_spec = {"culture": city.culture, "pattern": "reform", "parent": r.id, "figure": leader.id,
                         "concepts": [rng.choice(["new", "true", "old", "pure", "north", "south", "east", "west"])]}
        self.religions.append(new)
        self._convert(far, new.id, year, [ev.id])

    # ------------------------------------------------------------ landmarks
    def _landmarks(self, year: int) -> None:
        rng = self.rng
        era = self.era(year)
        for pid in self.alive_ids():
            ps = self.ps[pid]
            if not ps.settlements:
                continue
            cap = self.settlements[ps.capital]
            prosperity = min(1.5, cap.population / max(1.0, self.capacity(cap, year)))
            if rng.random() > 0.007 * (0.4 + 1.2 * self.detail) * prosperity * (1 - 0.6 * ps.instability):
                continue
            ruined = [l for s in ps.settlements for l in self.settlements[s].landmarks
                      if self.landmarks[l].status == "ruined"]
            if ruined and rng.random() < 0.25:
                lm = self.landmarks[rng.choice(sorted(ruined))]
                ev = self.event("landmark_rebuilt", year, participants=[ref("country", pid, "patron"),
                                                                        ref("figure", ps.ruler, "patron")],
                                location=ref("settlement", lm.settlement), causes=[lm.status_event], importance=1,
                                data={"landmark": lm.id})
                lm.status, lm.status_event, lm.status_year = "standing", ev.id, year
                continue
            choice = self._choose_landmark(pid, year, era)
            if not choice:
                continue
            ltype, sid, cause = choice
            lm = Landmark(id=len(self.landmarks), type=ltype, settlement=sid, built=year, builder_polity=pid,
                          builder_figure=ps.ruler, cause_event=cause if cause is not None else -1)
            major = ltype in ("palace", "temple", "assembly", "university", "academy", "orbital_elevator", "arcology")
            ev = self.event("landmark_built", year, participants=[ref("country", pid, "patron"),
                                                                  ref("figure", ps.ruler, "patron")],
                            location=ref("settlement", sid), causes=[cause] if cause is not None else [],
                            importance=2 if major else 1, data={"landmark": lm.id, "type": ltype})
            ev.consequences.append({"type": "landmark_built", "landmark": lm.id})
            lm.event = ev.id
            lm.name_spec = {"culture": self.settlements[sid].culture, "type": ltype,
                            "figure": ps.ruler if rng.random() < 0.3 else -1,
                            "event": cause if (cause is not None and ltype in ("monument",)) else -1,
                            "concept": rng.choice(["great", "high", "white", "golden", "old", "sun", "star", "stone",
                                                   "moon", "dawn", "holy", "iron", "silver"])}
            self.landmarks.append(lm)
            self.settlements[sid].landmarks.append(lm.id)
            phase2.attach_architect(self, ev, lm, pid, year)
            f = self.figures[ps.ruler]
            f.deeds["landmarks"] = f.deeds.get("landmarks", 0) + 1

    def _choose_landmark(self, pid: int, year: int, era):
        rng = self.rng
        ps = self.ps[pid]
        types = set(era.landmarks)
        cap = ps.capital
        has = lambda sid, t: any(self.landmarks[l].type == t for l in self.settlements[sid].landmarks)  # noqa: E731
        opts: list[tuple[float, str, int, int | None]] = []
        recent_wars = [e for e in self.events[-400:] if e.type == "war" and e.end_year is not None
                       and year - e.end_year <= 20 and any(p["kind"] == "country" and p["id"] == pid for p in e.participants)]
        won = [e for e in recent_wars if isinstance(e.data.get("outcome"), dict) and e.data["outcome"].get("winner") == pid]
        if "palace" in types and not has(cap, "palace"):
            opts.append((2.0, "palace", cap, self.countries[pid].capitals[-1][2]))
        if "temple" in types:
            conv = [r for r in self.countries[pid].religions if year - r[1] <= 40]
            target = cap
            rel = self.religions[ps.religion]
            if rel.holy_city in ps.settlements:
                target = rel.holy_city
            if not has(target, "temple"):
                opts.append((3.0 if conv else 1.0, "temple", target, conv[-1][2] if conv else None))
        if won and "monument" in types:
            opts.append((3.0, "monument", cap, won[-1].id))
        if recent_wars:
            for t in ("fortress", "walls"):
                if t in types:
                    q = [p["id"] for p in recent_wars[-1].participants if p["kind"] == "country" and p["id"] != pid]
                    front = self.frontier(pid, q[0]) if q and self.ps[q[0]].alive else []
                    if front and not has(front[0], t):
                        opts.append((2.5, t, front[0], recent_wars[-1].id))
        setts = sorted(ps.settlements, key=lambda s: -self.settlements[s].population)
        for sid in setts[:4]:
            s = self.settlements[sid]
            if "bridge" in types and "river" in s.factors and not has(sid, "bridge"):
                opts.append((1.2, "bridge", sid, None))
            if "lighthouse" in types and "harbour" in s.factors and not has(sid, "lighthouse"):
                opts.append((1.2, "lighthouse", sid, None))
            for t in ("market", "exchange"):
                if t in types and not has(sid, t) and ("harbour" in s.factors or "confluence" in s.factors):
                    opts.append((1.0, t, sid, None))
        traits = self.cultures[ps.culture].traits
        for t in ("university", "academy", "observatory", "research_station"):
            if t in types and not has(setts[0], t):
                opts.append((1.6 if "scholarly" in traits else 0.6, t, setts[0], None))
        if "assembly" in types and ps.gov in ("republic", "federal_republic", "constitutional_monarchy",
                                              "merchant_republic", "commune", "remnant_republic") and not has(cap, "assembly"):
            opts.append((2.5, "assembly", cap, self.countries[pid].governments[-1][2]))
        if "mage_tower" in types:
            opts.append((2.0 if ps.gov == "magocracy" else 0.6, "mage_tower", rng.choice(setts[:3]), None))
        for t in ("railway_station", "stadium", "tower", "airship_mast", "habitat_dome", "spaceport", "arcology",
                  "orbital_elevator", "shrine", "landing_monument"):
            if t in types and not has(setts[0], t):
                weight = {"orbital_elevator": 0.15, "arcology": 0.5, "landing_monument": 0.0}.get(t, 0.8)
                if t == "landing_monument" and self.events and self.events[0].type == "landfall":
                    weight = 1.5 if not any(l.type == t for l in self.landmarks) else 0.0
                if weight:
                    opts.append((weight, t, setts[0], self.events[0].id if t == "landing_monument" else None))
        if not opts:
            return None
        pick = rng.weighted(opts, [o[0] for o in opts])
        return pick[1], pick[2], pick[3]

    # ------------------------------------------------------- industrialisation
    def _industry(self, year: int) -> None:
        if self.ind_start is None or year < self.ind_start or self.collapse_year and year >= self.collapse_year:
            return
        rng = self.rng
        alive = [p for p in self.alive_ids() if self.ps[p].settlements]
        if not alive:
            return
        if not self.industrial:
            def potential(p):
                res = self.polity_resources(p)
                pop = sum(self.settlements[s].population for s in self.ps[p].settlements)
                return pop * (1.6 if "coal" in res else 1.0) * (1.4 if "iron" in res else 1.0)
            lead = max(alive, key=lambda p: (potential(p), -p))
            ev = self.event("industrialisation", year, participants=[ref("country", lead, "pioneer")],
                            location=ref("settlement", self.ps[lead].capital), importance=4, data={"first": True})
            phase2.attach_inventor(self, ev, lead, year)
            self.industrial[lead] = (year, ev.id)
            return
        for p in alive:
            if p in self.industrial:
                continue
            src = [q for q in sorted(self.neighbors(p)) if q in self.industrial]
            if rng.random() < (0.05 if src else 0.012):
                causes = [self.industrial[src[0]][1]] if src else [next(iter(self.industrial.values()))[1]]
                parts = [ref("country", p, "")] + ([ref("country", src[0], "source")] if src else [])
                ev = self.event("industrialisation", year, participants=parts,
                                location=ref("settlement", self.ps[p].capital), causes=causes, importance=2)
                self.industrial[p] = (year, ev.id)

    # --------------------------------------------------------------- collapse
    def _collapse(self, year: int) -> None:
        rng = self.rng
        alive = [p for p in self.alive_ids() if self.ps[p].settlements]
        ev = self.event("collapse", year, participants=[ref("country", p, "fallen") for p in alive], importance=5,
                        data={"cause": rng.choice(["a cascade of wars and plagues", "the failure of the old machines",
                                                   "a catastrophe whose cause is disputed"])})
        for s in self.settlements:
            if s.ruined is None:
                s.population *= rng.uniform(0.03, 0.14)
                if s.population < 70 or rng.random() < 0.42:
                    self.ruin(s.id, year, ev.id, "abandoned in the Collapse", fix_capital=False)
        for lm in self.landmarks:
            if lm.status == "standing" and rng.random() < 0.85:
                lm.status, lm.status_event, lm.status_year = "ruined", ev.id, year
        for w in list(self.wars):
            w.event.end_year = year
            w.event.data["outcome"] = {"type": "dissolved"}
            self.wars.remove(w)
        for pid in alive:
            ps = self.ps[pid]
            if not ps.alive:
                continue
            survivors = sorted(ps.settlements)
            successor = -1
            if ps.capital in survivors and rng.random() < 0.35:
                near = [o for o in self.adj.get(ps.capital, {}) if o in survivors][:3]
                new, _ = self.create_polity(year, ps.capital, "successor", parent=pid, members=near, causes=[ev.id],
                                            etype="successor_state", importance=3,
                                            gov=rng.choice(list(self.era(year).governments)))
                successor = new.id
            for sid in sorted(self.ps[pid].settlements):
                self.transfer(sid, -1, year, ev.id)
            self.end_polity(pid, year, ev.id, successor=successor, how="collapse")
        self.alliances.clear()
        self.pacts.clear()
        self.ties.clear()
        self.opinion.clear()
        self.catch_dirty = True

    # ------------------------------------------------------------ assimilation
    def _assimilate(self, year: int) -> None:
        rng = self.rng
        for s in self.settlements:
            pid = self.owner[s.id]
            if s.ruined is not None or pid < 0:
                continue
            ps = self.ps[pid]
            held_since = s.owners[-1][1]
            if s.culture != ps.culture:
                p = 0.05 if year - held_since < 100 else 0.12
                if rng.random() < p:
                    s.culture = ps.culture
            if s.religion != ps.religion and rng.random() < 0.3:
                s.religion = ps.religion
        for pid in self.alive_ids():
            ps = self.ps[pid]
            for sid in list(ps.claims):
                claim = ps.claims[sid]
                age = year - claim["since"]
                kin = self.settlements[sid].culture == ps.culture
                if (age > 120 and not kin) or age > 280 or self.settlements[sid].ruined is not None:
                    del ps.claims[sid]

    # --------------------------------------------------------------- finalise
    def _finalise(self) -> None:
        T = self.T
        for pid, ps in self.ps.items():
            self.countries[pid].claims = [{"settlement": int(s), "since": c["since"], "event": c["event"]}
                                          for s, c in sorted(ps.claims.items())
                                          if self.settlements[s].ruined is None and self.owner[s] != pid]
        current_rulers = {self.ps[p].ruler for p in self.alive_ids()}
        rng = self.rng
        for f in self.figures:
            last = f.attrs.get("last_active", f.born)
            if f.id in current_rulers:
                f.died = None
                continue
            if f.died is None:
                end = f.born + rng.randint(55, 88)
                if end < T:
                    f.died = max(end, last)
                    if f.died >= T:
                        f.died = None
            elif f.died < last:
                f.died = last
        for w in self.wars:
            w.event.data["ongoing"] = True
            w.event.data["warscore"] = round(w.score)

    def result(self) -> dict:
        return {
            "settlements": self.settlements, "countries": self.countries, "figures": self.figures,
            "dynasties": self.dynasties, "events": self.events, "landmarks": self.landmarks,
            "religions": self.religions,
            "alliances": [{"a": k[0], "b": k[1], **v} for k, v in sorted(self.alliances.items())],
            "ended_alliances": self.ended_alliances,
            "pacts": [{"a": k[0], "b": k[1], **v} for k, v in sorted(self.pacts.items())],
            "ties": [{"a": k[0], "b": k[1], **v} for k, v in sorted(self.ties.items())],
            "ledger": self.ledger,
            "industrial": {str(k): list(v) for k, v in sorted(self.industrial.items())},
            "active_wars": [w.event.id for w in self.wars],
            "present_year": self.T,
            "cultures": self.cultures,
            "price_history": phase2.price_history(self),
            "eras": [{"key": e.key, "label": e.label, "start": max(1, y),
                      "end": (self.eras[i + 1][0] - 1 if i + 1 < len(self.eras) else self.T), "tech": e.tech}
                     for i, (y, e) in enumerate(self.eras)],
            "calendar": self.setting.calendar,
        }
