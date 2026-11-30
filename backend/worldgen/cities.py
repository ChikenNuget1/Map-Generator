"""Cities as places: an internal structure shaped by what kind of town each settlement is and by what happened to it.

For every settlement the cities stage derives

* a **type** (capital, port city, fortress town, mining town, temple city, market town, university town, industrial
  city, colony, frontier town, farming or fishing village, ruins) and a **layout** (walled and radial, strung along a
  river, a crescent round a harbour, terraced up a hill, a planned grid, a modern sprawl);
* **districts** that each owe their existence to the town's history: the old town at the founding site, a palace quarter
  from the year it became a capital, a mining district from the year ore was found, an industrial district from
  industrialisation or the railway, a quarter for the community left by a migration, a new town laid out when the
  population doubled, suburbs in the modern era. Districts also *decline*: a worked-out mine leaves a struggling district
  of empty cottages, factories close and leave a rust belt (or are renewed as lofts and markets when the town is
  growing), a plague or a sack leaves a quarter that never filled again;
* **places** in each district: the world's landmarks, minor monuments (statues of founders and rulers, memorials to
  sieges, plagues, fires and wars), public facilities suited to the era (wells and granaries, bathhouses, infirmaries
  founded after plagues, fire brigades founded after great fires, schools, gaols, courthouses, stations, power
  stations), businesses (inns, smithies, warehouses, trading houses, banks, factories, mines), many owned or run by the
  town's notable citizens and families, and the residences of its great families;
* **streets** named after its rulers, founders, victories and neighbouring towns, and a boulevard where walls came down;
* a **local history** that weaves the world's events at the town together with the town's own: walls raised, districts
  laid out, the mine opened and closed, the railway's arrival, newcomers settling;
* a **plan**: district polygons laid out around the core with the sea on the side where the coast really is, the river
  flowing the way it really flows, roads leaving towards the towns they really lead to, and walls round the districts
  that existed when they were built.

Names are given by the naming stage and prose by the narrative stage.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field

import numpy as np
from scipy.spatial import ConvexHull, Voronoi

from .config import WorldConfig
from .history import History
from .rng import Rng, derive_seed
from .settings import get_setting

MINE_RES = {"iron", "copper", "tin", "gold", "silver", "gems", "coal", "oil", "uranium", "rare_earths", "aether_crystals",
            "moonsilver", "exotic_crystals", "helium_ice", "salt", "marble", "stone"}
FINITE = {"iron", "copper", "tin", "gold", "silver", "gems", "coal", "aether_crystals", "moonsilver", "exotic_crystals", "salt"}
PREMODERN = {"ancient", "medieval", "early_modern", "post_collapse"}
INDUSTRIAL = {"industrial", "modern", "future"}

# district kinds: base wealth, ring (0 core … 3 edge), where it likes to lie, population weight
DISTRICT = {
    "village_centre": (0.4, 0, None, 1.0), "farmsteads": (0.3, 1, None, 0.7), "old_town": (0.55, 0, None, 1.2),
    "citadel": (0.75, 0, "hill", 0.25), "palace": (0.95, 1, "hill", 0.45), "temple": (0.6, 1, None, 0.55),
    "harbour": (0.45, 1, "water", 1.0), "riverside": (0.4, 1, "river", 0.9), "market": (0.6, 1, None, 0.8),
    "craft": (0.45, 1, None, 1.0), "merchant": (0.75, 1, "upwind", 0.7), "wealthy": (0.9, 2, "upwind", 0.6),
    "mining": (0.3, 2, "mine", 0.9), "industrial": (0.35, 2, "downstream", 1.2), "station": (0.45, 2, "rail", 0.7),
    "university": (0.6, 1, None, 0.6), "garrison": (0.4, 1, "frontier", 0.35), "government": (0.85, 1, None, 0.35),
    "workers": (0.25, 2, "downstream", 1.4), "slum": (0.1, 3, "downstream", 0.9), "foreign": (0.4, 2, None, 0.6),
    "refugee": (0.12, 3, None, 0.5), "new_town": (0.55, 2, None, 1.1), "suburb": (0.62, 3, None, 1.3),
    "outskirts": (0.3, 3, None, 0.5), "ruined": (0.05, 2, None, 0.05),
}
# classes leaning by district kind (multipliers on the town's class shares)
CLASS_LEAN = {
    "palace": {"elite": 12, "clergy": 1, "merchant": 2, "artisan": 1, "worker": 0.6, "peasant": 0.1},
    "citadel": {"elite": 6, "worker": 1.4, "peasant": 0.2}, "government": {"elite": 6, "merchant": 2, "artisan": 2},
    "wealthy": {"elite": 8, "merchant": 4, "artisan": 0.8, "worker": 0.3, "peasant": 0.05},
    "merchant": {"merchant": 5, "elite": 1.5, "artisan": 1.2, "peasant": 0.1},
    "temple": {"clergy": 10, "artisan": 1.2}, "university": {"clergy": 3, "artisan": 2, "merchant": 2},
    "market": {"merchant": 3, "artisan": 1.5, "peasant": 0.4}, "craft": {"artisan": 4, "worker": 1.2, "peasant": 0.2},
    "harbour": {"worker": 2.5, "merchant": 1.5, "peasant": 0.5}, "riverside": {"worker": 2, "artisan": 1.3},
    "mining": {"worker": 4, "peasant": 0.3, "elite": 0.2}, "industrial": {"worker": 5, "artisan": 1.2, "elite": 0.1},
    "workers": {"worker": 5, "peasant": 0.4, "elite": 0.05}, "slum": {"worker": 4, "peasant": 1.2, "elite": 0.01, "merchant": 0.2},
    "station": {"worker": 2, "merchant": 1.5, "artisan": 1.5}, "refugee": {"worker": 3, "peasant": 2, "elite": 0.01},
    "suburb": {"artisan": 2.5, "merchant": 1.8, "worker": 1, "peasant": 0.2}, "outskirts": {"peasant": 6, "worker": 1},
    "farmsteads": {"peasant": 8}, "garrison": {"worker": 3, "elite": 1}, "new_town": {"artisan": 1.6, "merchant": 1.4},
}

# places: key -> (category, technologies, minimum size, district kinds, base chance)
_ALL = ("ancient", "medieval", "early_modern", "industrial", "modern", "future", "post_collapse")
_PRE = ("ancient", "medieval", "early_modern", "post_collapse")
_EARLY = ("ancient", "medieval")
_IND = ("industrial", "modern", "future")
_LATE = ("early_modern", "industrial", "modern", "future")
FACILITIES = {
    "well": (_PRE, 0, ("village_centre", "old_town", "farmsteads"), 0.9),
    "fountain": (("medieval", "early_modern", "industrial", "modern", "future"), 2, ("market", "old_town", "wealthy"), 0.6),
    "aqueduct": (("ancient", "medieval", "early_modern"), 3, ("old_town",), 0.35),
    "cistern": (_PRE, 2, ("old_town", "citadel"), 0.25),
    "waterworks": (_IND, 2, ("outskirts", "industrial", "suburb", "riverside"), 0.7),
    "bathhouse": (("ancient", "medieval", "early_modern"), 2, ("old_town", "market", "temple"), 0.45),
    "granary": (_PRE, 1, ("market", "old_town", "harbour", "village_centre"), 0.55),
    "infirmary": (("medieval", "early_modern", "post_collapse"), 2, ("temple", "old_town"), 0.6),
    "hospital": (_IND, 2, ("new_town", "old_town", "suburb", "government"), 0.85),
    "temple_school": (_EARLY, 2, ("temple",), 0.5),
    "school": (_LATE, 1, ("old_town", "new_town", "workers", "suburb", "village_centre", "foreign"), 0.75),
    "library": (("medieval", "early_modern", "industrial", "modern", "future"), 3, ("university", "temple", "old_town", "government"), 0.5),
    "gaol": (_PRE, 2, ("citadel", "old_town", "garrison"), 0.6),
    "prison": (_IND, 3, ("outskirts", "garrison", "industrial"), 0.5),
    "courthouse": (_LATE, 2, ("government", "old_town", "market"), 0.6),
    "town_hall": (_ALL, 2, ("old_town", "market", "government"), 0.85),
    "guildhall": (("medieval", "early_modern"), 2, ("craft", "market"), 0.7),
    "fire_watch": (("medieval", "early_modern"), 2, ("old_town", "craft"), 0.2),
    "fire_station": (_IND, 2, ("new_town", "industrial", "suburb", "old_town"), 0.7),
    "watch_house": (_PRE, 2, ("market", "harbour", "old_town"), 0.4),
    "police_station": (_IND, 2, ("old_town", "workers", "slum", "new_town"), 0.6),
    "post_office": (_IND, 2, ("old_town", "station", "market"), 0.6),
    "railway_station": (_IND, 2, ("station",), 1.0),
    "customs_house": (_ALL, 2, ("harbour",), 0.8),
    "theatre": (_LATE, 3, ("market", "merchant", "wealthy", "old_town"), 0.6),
    "amphitheatre": (("ancient",), 3, ("old_town", "market"), 0.5),
    "park": (_IND, 2, ("wealthy", "suburb", "new_town", "government"), 0.6),
    "cemetery": (_ALL, 1, ("outskirts", "temple", "farmsteads", "suburb"), 0.7),
    "power_station": (("modern", "future"), 3, ("industrial", "outskirts"), 0.6),
    "tram_depot": (("modern", "future"), 4, ("workers", "suburb", "station"), 0.4),
    "caravanserai": (_PRE, 2, ("market", "outskirts"), 0.0),
    "barracks": (_ALL, 2, ("garrison", "citadel"), 0.8),
    "orphanage": (("early_modern", "industrial"), 3, ("workers", "temple", "slum"), 0.35),
    "almshouse": (("medieval", "early_modern"), 2, ("temple", "old_town"), 0.4),
    "relief_hall": (_IND, 2, ("mining", "industrial", "workers", "slum", "refugee"), 0.0),
    "union_hall": (_IND, 2, ("workers", "industrial", "mining"), 0.0),
    "market_hall": (_LATE, 2, ("market",), 0.6),
    "harbour_office": (_ALL, 2, ("harbour",), 0.6),
    "shrine": (_ALL, 0, ("village_centre", "foreign", "farmsteads", "outskirts", "slum", "refugee"), 0.5),
    "lamp_house": (("future",), 2, ("old_town",), 0.0),
}
BUSINESSES = {
    "inn": (_ALL, 0, ("old_town", "market", "harbour", "station", "village_centre", "riverside", "craft"), 0.9),
    "tavern": (_ALL, 1, ("harbour", "workers", "mining", "slum", "craft", "riverside", "garrison", "industrial"), 0.7),
    "cafe": (("modern", "future", "industrial"), 2, ("old_town", "university", "wealthy", "merchant", "new_town"), 0.6),
    "bakery": (_ALL, 1, ("old_town", "market", "new_town", "village_centre", "workers", "foreign"), 0.6),
    "smithy": (_PRE, 0, ("craft", "village_centre", "old_town", "garrison"), 0.6),
    "workshop": (_ALL, 1, ("craft", "workers", "industrial", "riverside"), 0.5),
    "tannery": (_PRE, 2, ("riverside", "craft"), 0.4),
    "pottery": (_PRE, 1, ("craft",), 0.35),
    "weavers_hall": (_PRE, 2, ("craft",), 0.4),
    "brewery": (_ALL, 2, ("riverside", "craft", "industrial"), 0.4),
    "mill": (_ALL, 1, ("riverside", "farmsteads", "outskirts"), 0.0),
    "apothecary": (_ALL, 2, ("old_town", "market", "temple"), 0.45),
    "chandlery": (_ALL, 2, ("harbour",), 0.6),
    "fish_market": (_ALL, 1, ("harbour",), 0.6),
    "warehouse": (_ALL, 2, ("harbour", "station", "market", "industrial"), 0.6),
    "shipyard": (_ALL, 3, ("harbour",), 0.6),
    "counting_house": (("medieval", "early_modern"), 2, ("merchant", "market"), 0.45),
    "bank": (_IND + ("early_modern",), 3, ("merchant", "government", "old_town", "new_town"), 0.6),
    "coffee_house": (("early_modern", "industrial"), 2, ("merchant", "market", "university"), 0.5),
    "department_store": (("modern", "future"), 3, ("new_town", "old_town", "merchant"), 0.5),
    "cinema": (("modern", "future"), 2, ("new_town", "suburb", "workers"), 0.45),
    "hotel": (_IND, 2, ("station", "old_town", "harbour", "merchant"), 0.5),
    "pawnshop": (_ALL, 2, ("slum", "workers", "mining", "refugee"), 0.45),
    "market_stalls": (_ALL, 1, ("market", "village_centre", "foreign", "refugee"), 0.6),
    "printing_press": (_LATE, 2, ("old_town", "university", "merchant"), 0.0),
    "caravan_yard": (_PRE, 2, ("market", "outskirts"), 0.0),
    "scrapyard": (("post_collapse",), 1, ("outskirts", "slum", "industrial"), 0.5),
}
NOTABLE_BUSINESS = {"innkeeper": "inn", "smith": "smithy", "factory_owner": "factory", "editor": "printing_press",
                    "ship_captain": "shipping_office", "miller": "mill", "broker": "exchange_house", "merchant": "trading_post",
                    "caravan_master": "caravan_yard", "fisher": "fish_market", "healer": "apothecary"}
NOTABLE_FACILITY = {"mayor": "town_hall", "judge": "courthouse", "teacher": "school", "harbourmaster": "harbour_office",
                    "station_master": "railway_station", "union_leader": "union_hall", "priest": "temple_site",
                    "professor": "university_site", "castellan": "barracks", "lighthouse_keeper": "lighthouse_site",
                    "guild_master": "guildhall", "mine_overseer": "mine", "midwife": "infirmary", "minister": "ministry"}
LANDMARK_DISTRICT = {"temple": ("temple", "old_town"), "palace": ("palace", "citadel", "old_town"), "market": ("market", "old_town"),
                     "exchange": ("market", "merchant", "old_town"), "bridge": ("riverside", "old_town"),
                     "lighthouse": ("harbour", "old_town"), "university": ("university", "old_town"),
                     "academy": ("university", "old_town"), "observatory": ("university", "citadel", "old_town"),
                     "fortress": ("citadel", "garrison", "old_town"), "walls": ("old_town",), "monument": ("old_town", "palace", "market"),
                     "assembly": ("government", "old_town"), "railway_station": ("station", "old_town"),
                     "stadium": ("suburb", "new_town", "old_town"), "tower": ("merchant", "new_town", "old_town")}


@dataclass
class Cities:
    cities: list[dict] = field(default_factory=list)

    def to_json(self) -> dict:
        return {"cities": self.cities}

    @classmethod
    def from_json(cls, d: dict) -> "Cities":
        return cls(cities=d.get("cities", []))

    def of(self, sid: int) -> dict | None:
        return self.cities[sid] if 0 <= sid < len(self.cities) else None


class _City:
    """Builds one settlement's city."""

    def __init__(self, b: "_Builder", s):
        self.b, self.s = b, s
        self.r = Rng(derive_seed(b.seed, "city", s.id))
        self.T = b.T
        self.st = b.pres.settlements.get(str(s.id), {})
        self.owner = s.owners[-1][0]
        self.districts: list[dict] = []
        self.places: list[dict] = []
        self.streets: list[dict] = []
        self.history: list[dict] = []
        self.size = b.size_of(s.population) if s.ruined is None else b.size_of(b.peak(s)[1])
        self.events = sorted(b.events_at.get(s.id, []), key=lambda e: (e.year, e.id))
        self.tech_now = b.tech
        self.landmarks = [b.hist.landmarks[l] for l in s.landmarks]
        self.rail = b.rail_year.get(s.id)
        self.peak_year, self.peak_pop = b.peak(s)

    # ------------------------------------------------------------------ helpers
    def tech(self, year: int) -> str:
        return self.b.setting.era_at(max(0, year), self.T).tech

    def pop_at(self, year: int) -> float:
        return self.b.pop_at(self.s.id, year)

    def first_year_over(self, pop: float) -> int | None:
        for y, p in self.s.pop_history:
            if p >= pop:
                return max(y, self.s.founded)
        return None

    def district(self, kind: str, founded: int, cause: dict | None = None, **kw) -> dict:
        founded = int(max(self.s.founded, min(self.T, founded)))
        wealth, ring, aff, w = DISTRICT[kind]
        d = {"id": len(self.districts), "kind": kind, "founded": founded, "status": "steady", "wealth": wealth,
             "cause": cause or {}, "decline": None, "revival": None, "events": [], "culture": self.s.culture,
             "religion": self.s.religion, "ring": ring, "affinity": aff, "weight": w}
        d.update(kw)
        self.districts.append(d)
        return d

    def find(self, *kinds: str) -> dict | None:
        for k in kinds:
            for d in self.districts:
                if d["kind"] == k:
                    return d
        return None

    def place(self, category: str, kind: str, district: dict | None, founded: int, **kw) -> dict:
        d = district or self.districts[0]
        founded = int(max(self.s.founded, d["founded"] if category != "landmark" else self.s.founded, min(self.T, founded)))
        p = {"id": len(self.places), "category": category, "kind": kind, "district": d["id"], "founded": founded,
             "status": "open", "closed": None}
        p.update(kw)
        self.places.append(p)
        return p

    def log(self, year: int, kind: str, **kw) -> None:
        self.history.append({"year": int(year), "kind": kind, **kw})

    # ------------------------------------------------------------------ type and layout
    def classify(self) -> tuple[str, str, list[str]]:
        s, st = self.s, self.st
        roles = st.get("roles", [])
        traits = []
        if "river" in s.factors or "confluence" in s.factors or "river_mouth" in s.factors:
            traits.append("river")
        if st.get("port") or "harbour" in s.factors:
            traits.append("harbour")
        if "defensible_hill" in s.factors:
            traits.append("hill")
        if "oasis" in s.factors:
            traits.append("oasis")
        if s.ruined is not None:
            return "ruins", "ruined", traits
        size = self.size
        overseas = s.founding_reason in ("overseas_colony", "overseas_settlement")
        if st.get("capital_of", -1) >= 0:
            kind = "capital"
        elif size >= 2 and "mining town" in roles and self.tech_now in INDUSTRIAL and str(self.owner) in self.b.hist.industrial:
            kind = "industrial_city" if size >= 3 else "mining_town"
        elif "mining town" in roles or s.founding_reason == "mining":
            kind = "mining_town"
        elif "seat of learning" in roles and size >= 2:
            kind = "university_town"
        elif "religious centre" in roles and size >= 2:
            kind = "temple_city"
        elif "fortress town" in roles or s.founding_reason == "frontier_fort":
            kind = "fortress_town" if size >= 2 else "frontier_outpost"
        elif ("port" in roles or "harbour" in traits) and size >= 3:
            kind = "port_city"
        elif size >= 3 and self.tech_now in INDUSTRIAL and str(self.owner) in self.b.hist.industrial:
            kind = "industrial_city"
        elif "fishing village" in roles or ("harbour" in traits and size <= 1):
            kind = "fishing_village"
        elif "trade hub" in roles or "market town" in roles:
            kind = "market_town"
        elif overseas and size <= 3:
            kind = "colony"
        elif size <= 1:
            kind = "farming_village" if size == 1 else "hamlet"
        else:
            kind = "regional_town"
        modern = self.tech_now in ("modern", "future")
        if size <= 1:
            layout = "village_cluster" if "river" not in traits else "river_linear"
        elif "hill" in traits and self.tech(s.founded) in PREMODERN:
            layout = "hill_terraces"
        elif "harbour" in traits:
            layout = "harbour_crescent"
        elif overseas or s.founding_reason in ("colonisation",) and self.r.random() < 0.5:
            layout = "planned_grid"
        elif "river" in traits and self.r.random() < 0.55:
            layout = "river_linear"
        elif self.tech(s.founded) in PREMODERN and size >= 2:
            layout = "walled_radial"
        else:
            layout = "organic"
        if modern and size >= 4:
            layout = "modern_sprawl" if layout not in ("harbour_crescent", "hill_terraces") else layout
        return kind, layout, traits

    # ------------------------------------------------------------------ districts from history
    def build_districts(self, kind: str, traits: list[str]) -> None:
        s, st, b, r, T = self.s, self.st, self.b, self.r, self.T
        size = self.size
        names_lm = {lm.type for lm in self.landmarks}
        # the founding core
        if size <= 1:
            self.district("village_centre", s.founded, {"type": "founding", "event": s.founding_event, "reason": s.founding_reason})
            if size == 1 or r.random() < 0.6:
                self.district("farmsteads", s.founded + r.randint(5, 60), {"type": "fields"})
            if "harbour" in traits:
                self.district("harbour", s.founded, {"type": "harbour"})
        else:
            core = self.district("old_town", s.founded, {"type": "founding", "event": s.founding_event, "reason": s.founding_reason})
            if "hill" in traits or "fortress" in names_lm or s.founding_reason == "frontier_fort":
                self.district("citadel", s.founded + r.randint(0, 40), {"type": "defence"})
            core["founding"] = True
        cands: list[tuple[float, dict]] = []    # (priority, spec) to choose from when the town has room

        def want(prio: float, kind_: str, founded: int, cause: dict | None = None, **kw):
            cands.append((prio, dict(kind=kind_, founded=founded, cause=cause or {}, **kw)))

        # power: the palace quarter from the year the town became a capital
        c = b.hist.countries[self.owner] if self.owner >= 0 else None
        if st.get("capital_of", -1) >= 0 and c:
            since = next((y for sid_, y, e in reversed(c.capitals) if sid_ == s.id), s.founded)
            ev = next((e for sid_, y, e in reversed(c.capitals) if sid_ == s.id), -1)
            want(9, "palace", since, {"type": "capital", "event": ev, "country": self.owner})
            if self.tech_now in INDUSTRIAL or "assembly" in names_lm:
                want(6, "government", max(since, T - r.randint(40, 160)), {"type": "capital", "country": self.owner})
        elif c is not None or s.owners:
            for cc in {o[0] for o in s.owners if o[0] >= 0}:
                caps = b.hist.countries[cc].capitals
                for (sid_, y0, e0), nxt in zip(caps, caps[1:] + [None]):
                    if sid_ == s.id and nxt is not None and nxt[1] - y0 >= 40 and st.get("capital_of", -1) < 0:
                        want(8.5, "palace", y0, {"type": "capital", "event": e0, "country": cc},
                             decline={"year": nxt[1], "reason": "capital_moved", "event": nxt[2], "to": nxt[0], "country": cc})
                        break
        # mines: opened when ore was found, worked out if the town fell from its peak
        mine_res = [x for x in st.get("resources", []) if x in MINE_RES]
        discovery = next((e for e in self.events if e.type == "discovery"), None)
        if mine_res or discovery or s.founding_reason == "mining":
            res = discovery.data.get("resource") if discovery else (mine_res[0] if mine_res else "iron")
            opened = discovery.year if discovery else (s.founded if s.founding_reason == "mining" else
                                                       min(T - 20, s.founded + r.randint(10, 160)))
            want(10 if size <= 2 else 8, "mining", opened, {"type": "mine", "resource": res, "event": discovery.id if discovery else -1})
        # industry: from industrialisation (or the railway), closed in the modern era
        ind = b.hist.industrial.get(str(self.owner))
        if ind and size >= 2 and self.tech_now in INDUSTRIAL and ind[0] < T - 5:
            start = max(ind[0], s.founded) + r.randint(0, 15)
            if self.rail and self.rail > start:
                start = min(self.rail + r.randint(0, 8), T - 3)
            want(8, "industrial", start, {"type": "industry", "event": ind[1]})
            if size >= 3:
                want(6, "workers", start + r.randint(5, 25), {"type": "industry", "event": ind[1]})
        if self.rail and size >= 2:
            want(7, "station", self.rail, {"type": "railway", "year": self.rail})
        # function
        if "harbour" in traits and size >= 2:
            want(9, "harbour", s.founded if "harbour" in s.factors else (self.first_year_over(b.size_floor(2)) or s.founded),
                 {"type": "harbour"})
        if "temple" in names_lm or any(rl.holy_city == s.id for rl in b.hist.religions) or (size >= 3 and r.random() < 0.6):
            holy = next((rl for rl in b.hist.religions if rl.holy_city == s.id), None)
            temple = next((lm for lm in self.landmarks if lm.type == "temple"), None)
            want(7 if holy or temple else 3, "temple", temple.built if temple else (holy.founded if holy and holy.founded else s.founded + r.randint(20, 120)),
                 {"type": "faith", "religion": holy.id if holy else s.religion, "landmark": temple.id if temple else -1})
        if names_lm & {"market", "exchange"} or "market town" in st.get("roles", []) or "trade hub" in st.get("roles", []) or size >= 3:
            mk = next((lm for lm in self.landmarks if lm.type in ("market", "exchange")), None)
            want(7 if mk else 5, "market", mk.built if mk else s.founded + r.randint(10, 100), {"type": "trade", "landmark": mk.id if mk else -1})
        if names_lm & {"university", "academy", "observatory", "research_station"}:
            u = next(lm for lm in self.landmarks if lm.type in ("university", "academy", "observatory", "research_station"))
            want(7, "university", u.built, {"type": "learning", "landmark": u.id})
        battles = [e for e in self.events if e.type == "battle"]
        if names_lm & {"fortress"} or s.founding_reason == "frontier_fort" or len(battles) >= 2:
            want(6 if len(battles) >= 2 else 4, "garrison", battles[0].year if battles else s.founded + r.randint(0, 50),
                 {"type": "war", "event": battles[0].id if battles else -1, "battles": len(battles)})
        if "river" in traits and size >= 2:
            br = next((lm for lm in self.landmarks if lm.type == "bridge"), None)
            want(6 if br else 4, "riverside", br.built if br else s.founded + r.randint(0, 80), {"type": "river", "landmark": br.id if br else -1})
        if size >= 2:
            want(5, "craft", s.founded + r.randint(20, 150), {"type": "crafts"})
        # people: newcomers' quarters
        for cm in b.communities_at.get(s.id, []):
            if cm["share"] >= 0.04:
                mig = min((b.soc.migrations[i] for i in cm["migrations"]), key=lambda m: (m["year"], m["id"])) if cm["migrations"] else None
                want(8.5, "foreign", cm["since"], {"type": "migration", "migration": mig["id"] if mig else -1,
                                                    "event": mig["event"] if mig else -1, "kind": mig["kind"] if mig else ""},
                     culture=cm["culture"], religion=cm["religion"] if cm["religion"] >= 0 else self.s.religion, share=cm["share"])
        refugees = [m for m in b.soc.migrations if m["to_settlement"] == s.id and m["kind"] in ("refugees", "war_refugees")
                    and m["year"] >= T - 40 and m["people"] > 0.015 * max(1, s.population)]
        if refugees:
            m = max(refugees, key=lambda m: m["people"])
            want(8, "refugee", m["year"], {"type": "migration", "migration": m["id"], "event": m["event"], "kind": m["kind"]},
                 culture=m["culture"])
        # growth spurts: a new town when the population doubled within half a century
        ph = s.pop_history
        spurts = 0
        for i in range(len(ph)):
            for j in range(i + 1, len(ph)):
                if ph[j][0] - ph[i][0] > 60:
                    break
                if ph[j][1] >= 2 * ph[i][1] and ph[j][1] >= b.size_floor(2) and ph[i][0] > s.founded + 30 and spurts < 2:
                    if not any(abs(cd["founded"] - ph[j][0]) < 80 for p_, cd in cands if cd["kind"] == "new_town"):
                        ruler = b.ruler_at(self.owner if self.owner >= 0 else -1, ph[j][0])
                        want(6.5, "new_town", ph[j][0], {"type": "growth", "from": int(ph[i][1]), "to": int(ph[j][1]),
                                                         "years": [ph[i][0], ph[j][0]], "figure": ruler})
                        spurts += 1
                    break
        # wealth and poverty
        if size >= 3:
            golden = next((e for e in b.events_by_country.get(self.owner, []) if e.type == "golden_age"), None)
            want(5, "wealthy", golden.year if golden else s.founded + r.randint(80, 300), {"type": "prosperity", "event": golden.id if golden else -1})
            if self.tech_now in PREMODERN:
                want(3.5, "merchant", s.founded + r.randint(60, 250), {"type": "trade"})
            poverty = b.econ.get(str(self.owner), {}).get("living", {}).get("poverty", 0.2)
            if poverty >= 0.18 or size >= 4:
                want(4.5, "slum", max(s.founded + 50, T - r.randint(30, 200)), {"type": "poverty", "poverty": poverty})
        if self.tech_now in ("modern", "future") and size >= 3:
            want(5.5, "suburb", T - r.randint(20, 80), {"type": "sprawl"})
            if size >= 4:
                want(4, "suburb", T - r.randint(10, 50), {"type": "sprawl"})
        if size >= 2 and "fertile_land" in s.factors:
            want(2.5, "outskirts", s.founded + r.randint(30, 200), {"type": "fields"})
        # sacks and plagues that left a quarter empty for good
        sacks = [e for e in battles if e.data.get("sacked")]
        if sacks and s.population < self.pop_at(sacks[-1].year - 1) * 0.95:
            want(5.5, "ruined", s.founded + 10, {"type": "war"}, decline={"year": sacks[-1].year, "reason": "sack", "event": sacks[-1].id})
        lo, hi = {0: (0, 1), 1: (1, 2), 2: (3, 6), 3: (5, 9), 4: (7, 12), 5: (9, 14)}[size]
        room = max(0, r.randint(lo, hi) - len(self.districts))
        cands.sort(key=lambda x: (-x[0], x[1]["kind"], x[1]["founded"]))
        for prio, spec in cands[:room]:
            k = spec.pop("kind")
            founded = spec.pop("founded")
            cause = spec.pop("cause")
            self.district(k, founded, cause, **spec)
        # the core is founded first; nothing older than the town
        self.districts.sort(key=lambda d: (d["ring"] > 0, d["founded"], d["id"]))
        for i, d in enumerate(self.districts):
            d["id"] = i

    # ------------------------------------------------------------------ fortunes: decline, renewal, calamities
    def fortunes(self) -> None:
        s, r, T, b = self.s, self.r, self.T, self.b
        growth = (s.population / max(1.0, self.pop_at(T - 100)) - 1) if s.ruined is None else -1
        for d in self.districts:
            k = d["kind"]
            if k == "mining":
                res = d["cause"].get("resource", "")
                opened = d["founded"]
                peak_y, peak_p = self.peak_after(opened)
                cur = s.population
                exhausted = None
                if peak_y and cur < 0.85 * peak_p and peak_y < T - 12 and res in FINITE | {"coal", "oil"}:
                    exhausted = min(T - 4, max(opened + 25, peak_y + r.randint(-5, 18)))
                elif res in FINITE | {"coal", "oil"}:
                    # every seam has a working life: longer for small pre-industrial diggings, shorter for industrial pits
                    life = r.randint(60, 220) if self.tech(opened) in INDUSTRIAL else r.randint(120, 420)
                    if opened + life < T - 8:
                        exhausted = opened + life
                if exhausted and exhausted > opened + 10:
                    since = T - exhausted
                    drop = 1 - cur / max(1.0, peak_p)
                    reason = "oil_ran_dry" if res == "oil" else "mine_exhausted"
                    d["decline"] = {"year": exhausted, "reason": reason, "resource": res, "peak": int(peak_p), "drop": round(drop, 2)}
                    if since > 220 and growth > 0.1:
                        d["status"] = "renewed"
                        d["revival"] = {"year": exhausted + r.randint(40, since - 10), "reason": "absorbed"}
                    elif drop > 0.4 or (since > 220 and growth <= 0.1):
                        d["status"] = "abandoned"
                    else:
                        d["status"] = "declining"
                    if r.random() < 0.35:
                        y = r.randint(opened + 5, exhausted - 1)
                        d["disaster"] = {"year": y, "deaths": r.randint(8, 140)}
                else:
                    d["status"] = "thriving" if self.tech_now in INDUSTRIAL or growth > 0.2 else "steady"
            elif k == "workers":
                ind = next((x for x in self.districts if x["kind"] == "industrial"), None)
                if ind is not None and ind.get("decline") is None and ind["status"] == "steady" and self.tech_now in ("modern", "future")                         and T - ind["founded"] > 70:
                    pass  # decided below once the works' fate is known
                d["status"] = "steady"
            elif k == "industrial" and self.tech_now in ("modern", "future") and T - d["founded"] > 70:
                if r.random() < 0.55:
                    closed = d["founded"] + r.randint(45, max(46, T - d["founded"] - 5))
                    d["decline"] = {"year": closed, "reason": "industry_closed"}
                    if growth > 0.3 and T - closed > 20 and k == "industrial":
                        d["status"] = "renewed"
                        d["revival"] = {"year": closed + r.randint(10, T - closed - 5), "reason": "converted"}
                    else:
                        d["status"] = "abandoned" if growth < -0.1 and k == "industrial" else "declining"
                else:
                    d["status"] = "thriving" if growth > 0 else "steady"
            elif k == "ruined":
                d["status"] = "ruined"
            elif k == "slum":
                d["status"] = "crowded"
            elif k == "refugee":
                d["status"] = "crowded"
            elif d["wealth"] >= 0.8:
                d["status"] = "prosperous"
            elif growth > 0.4 and T - d["founded"] < 120:
                d["status"] = "thriving"
            if s.ruined is not None:
                d["status"] = "ruined"
                d["decline"] = d["decline"] or {"year": s.ruined, "reason": s.ruin_reason or "abandoned", "event": s.ruin_event}
        ind = next((x for x in self.districts if x["kind"] == "industrial"), None)
        for d in self.districts:
            if d["kind"] == "workers" and ind is not None:
                if ind.get("decline"):
                    d["decline"] = dict(ind["decline"])
                    d["status"] = "declining" if ind["status"] in ("declining", "abandoned") else "steady"
                    if ind["status"] == "renewed":
                        d["revival"] = dict(ind["revival"]) if ind.get("revival") else None
                        d["status"] = "renewed"
                else:
                    d["status"] = ind["status"] if ind["status"] in ("thriving", "steady") else "steady"
        for d in self.districts:
            if d["kind"] == "palace" and d.get("decline"):
                d["status"] = "declining" if T - d["decline"]["year"] < 200 else "renewed"
                if d["status"] == "renewed":
                    d["revival"] = {"year": d["decline"]["year"] + r.randint(60, T - d["decline"]["year"] - 20), "reason": "absorbed"}
        for e in self.events:
            if e.type == "plague" and e.data.get("mortality", 0) >= 0.25 and s.ruined is None and r.random() < 0.45:
                before = self.pop_at(e.year - 1)
                if before > 0 and max(p for y, p in s.pop_history if y >= e.year) < before * 0.98:
                    at = self.affected(e)
                    if at and not at.get("decline") and at["kind"] not in ("old_town", "village_centre", "palace", "citadel"):
                        at["decline"] = {"year": e.year, "reason": "plague", "event": e.id}
                        at["status"] = "declining" if T - e.year < 250 else "steady"
        # the world's calamities fall on particular quarters
        for e in self.events:
            if e.type in ("great_fire", "earthquake", "flood", "plague", "battle", "beast_incursion", "famine"):
                at = self.affected(e)
                if at is None:
                    continue
                at["events"].append(e.id)
                if e.type in ("great_fire", "earthquake") and (at.get("rebuilt") is None or at["rebuilt"] < e.year):
                    at["rebuilt"] = e.year
                    at["rebuilt_event"] = e.id
                    if at["status"] in ("steady", "thriving"):
                        at["status"] = "rebuilt" if T - e.year < 150 else at["status"]

    def peak_after(self, year: int) -> tuple[int | None, float]:
        best_y, best_p = None, 0.0
        for y, p in self.s.pop_history:
            if y >= year and p > best_p:
                best_y, best_p = y, p
        return best_y, best_p

    def affected(self, e) -> dict | None:
        """Which quarter took the blow: fires and earthquakes in the crowded old town or craft quarter, floods by the river,
        sieges at the walls, plagues in the poorest streets."""
        alive_then = [d for d in self.districts if d["founded"] <= e.year]
        if not alive_then:
            return None
        pick = {"great_fire": ("craft", "old_town", "market"), "earthquake": ("old_town", "citadel", "temple"),
                "flood": ("riverside", "harbour", "old_town"), "battle": ("citadel", "garrison", "old_town"),
                "plague": ("slum", "harbour", "workers", "craft", "old_town"), "beast_incursion": ("farmsteads", "outskirts", "village_centre"),
                "famine": ("slum", "workers", "village_centre", "old_town")}[e.type]
        for k in pick:
            for d in alive_then:
                if d["kind"] == k:
                    return d
        return alive_then[0]

    # ------------------------------------------------------------------ population, classes, housing
    def people(self) -> None:
        s, b = self.s, self.b
        pop = s.population if s.ruined is None else 0
        demo = b.soc.demographics.get("settlements", {}).get(str(s.id), {})
        shares = dict(demo.get("classes", [])) or {"peasant": 0.5, "worker": 0.3, "artisan": 0.12, "merchant": 0.05, "clergy": 0.01, "elite": 0.02}
        status_w = {"abandoned": 0.15, "declining": 0.7, "ruined": 0.02, "crowded": 1.6, "renewed": 0.9, "thriving": 1.15, "prosperous": 0.8}
        weights = [d["weight"] * status_w.get(d["status"], 1.0) * (1 + 3 * d.get("share", 0)) for d in self.districts]
        tot = sum(weights) or 1
        for d, wt in zip(self.districts, weights):
            d["population"] = int(round(pop * wt / tot))
            lean = CLASS_LEAN.get(d["kind"], {})
            cl = {k: shares.get(k, 0) * lean.get(k, 1.0) for k in ("elite", "clergy", "merchant", "artisan", "worker", "peasant")}
            if d["status"] in ("declining", "abandoned"):
                cl["worker"] *= 1.4
                cl["elite"] *= 0.2
                cl["merchant"] *= 0.5
            if d["status"] == "renewed":
                cl["artisan"] *= 2
                cl["merchant"] *= 1.6
            t = sum(cl.values()) or 1
            d["classes"] = [[k, round(v / t, 3)] for k, v in cl.items() if v / t >= 0.005]
            wealth = d["wealth"] + {"declining": -0.15, "abandoned": -0.25, "renewed": 0.15, "thriving": 0.05, "crowded": -0.05}.get(d["status"], 0)
            d["wealth"] = round(max(0.02, min(0.98, wealth)), 2)
            d["housing"] = self.housing(d)

    def housing(self, d: dict) -> str:
        built = d["founded"] if not d.get("rebuilt") else d["rebuilt"]
        tech = self.tech(built) if d["kind"] not in ("suburb", "refugee") and d["status"] != "renewed" else self.tech_now
        if self.tech_now in INDUSTRIAL and tech in PREMODERN and self.size >= 3:
            d["mixed"] = "terraces" if self.tech_now == "industrial" else "apartment_blocks"
        w = d["wealth"]
        if d["kind"] in ("ruined",) or d["status"] == "abandoned":
            return "derelict"
        if d["kind"] in ("farmsteads", "outskirts"):
            return "farmhouses"
        if d["kind"] == "refugee":
            return "camp"
        if d["kind"] == "slum":
            return "shanties" if tech in PREMODERN or self.tech_now == "post_collapse" else "tenements"
        if tech in ("modern", "future") and d["kind"] in ("suburb",):
            return "detached_houses" if w > 0.5 else "estates"
        if tech in ("future",):
            return "towers" if w > 0.5 else "blocks"
        if tech in ("modern",):
            return "apartment_blocks" if w < 0.7 else "villas"
        if tech == "industrial":
            return "terraces" if w < 0.5 else "townhouses" if w < 0.8 else "mansions"
        if w >= 0.85:
            return "mansions"
        if w >= 0.55:
            return "townhouses"
        if w >= 0.3:
            return "row_houses"
        return "hovels"

    # ------------------------------------------------------------------ places
    def build_places(self) -> None:
        s, b, r, T = self.s, self.b, self.r, self.T
        size = self.size
        # the world's landmarks
        for lm in self.landmarks:
            pref = LANDMARK_DISTRICT.get(lm.type, ("old_town",))
            d = self.find(*pref) or self.districts[0]
            st = {"standing": "open", "ruined": "ruined"}.get(lm.status, lm.status)
            p = self.place("landmark", lm.type, d, lm.built, landmark=lm.id, status=st, event=lm.event,
                           figure=lm.builder_figure)
            if lm.status != "standing":
                p["closed"] = lm.status_year
                p["closed_event"] = lm.status_event
        # walls and gates
        walls = self.walls()
        # memorials
        self.memorials()
        # facilities by era and size (several are founded in answer to a disaster)
        plague = next((e for e in self.events if e.type == "plague"), None)
        fire = next((e for e in self.events if e.type == "great_fire"), None)
        famine = next((e for e in self.b.events_by_country.get(self.owner, []) if e.type == "famine"), None)
        arid = b.geo.precipitation[s.cell] < 450
        labour = any(fa["kind"] == "labour" and fa["country"] == self.owner for fa in b.pres.factions)
        for key, (techs, min_size, kinds, chance) in FACILITIES.items():
            if size < min_size or self.tech_now not in techs:
                continue
            p_ = chance
            cause = {}
            if key == "aqueduct" and not (arid or self.st.get("capital_of", -1) >= 0):
                continue
            if key == "cistern" and not arid:
                continue
            if key == "caravanserai":
                p_ = 0.8 if arid and size >= 2 else 0
            if key in ("infirmary", "hospital") and plague:
                p_, cause = 1.0, {"event": plague.id, "after": "plague"}
            if key in ("fire_watch", "fire_station") and fire:
                p_, cause = 1.0, {"event": fire.id, "after": "fire"}
            if key == "granary" and famine:
                p_, cause = 0.95, {"event": famine.id, "after": "famine"}
            if key == "union_hall":
                p_ = 0.8 if labour and self.find("industrial", "workers", "mining") else 0
            if key == "relief_hall":
                p_ = 0.9 if any(d["status"] in ("declining", "abandoned") for d in self.districts) else 0
            if key == "lamp_house":
                p_ = 0
            if r.random() >= p_:
                continue
            ds = [d for d in self.districts if d["kind"] in kinds]
            if key == "relief_hall":
                ds = [d for d in self.districts if d["status"] in ("declining", "abandoned")] or ds
            d = ds[0] if ds else (self.districts[0] if key in ("town_hall", "school", "well", "cemetery", "shrine", "granary",
                                                               "hospital", "infirmary", "fire_station", "fire_watch") else None)
            if d is None:
                continue
            founded = self.facility_year(key, d, cause)
            p = self.place("facility", key, d, founded, cause=cause)
            if key == "cemetery" and plague and plague.data.get("mortality", 0) >= 0.2:
                p["plague_pits"] = plague.id
            if d["status"] in ("abandoned",) and key not in ("cemetery", "relief_hall") and r.random() < 0.7:
                self.close(p, d)
        # a second school or clinic for big towns' new quarters
        if size >= 4:
            for d in self.districts[1:]:
                if d["kind"] in ("new_town", "suburb", "workers") and r.random() < 0.6:
                    self.place("facility", "school" if self.tech_now in _LATE else "temple_school", d, d["founded"] + r.randint(5, 40))
        # businesses
        self.businesses()
        # residences of the great families
        for fam in b.families_at.get(s.id, []):
            d = self.find("palace", "citadel", "wealthy", "merchant", "old_town", "village_centre")
            ended = fam.get("ended") if fam["status"] == "extinct" else None
            if ended is not None and ended < s.founded:
                continue
            if d["founded"] > max(fam["founded"], s.founded) and (ended is None or ended < d["founded"]):
                d = self.districts[0]          # the family's house predates the grand quarter
            kind = {"royal": "palace_residence", "noble": "castle" if self.tech(fam["founded"]) in _EARLY and "citadel" in [x["kind"] for x in self.districts] else "mansion",
                    "merchant": "townhouse_residence", "industrial": "mansion", "political": "townhouse_residence"}.get(fam["kind"], "mansion")
            if fam["kind"] == "royal" and fam["status"] != "reigning":
                kind = "mansion"
            p = self.place("residence", kind, d, max(fam["founded"], s.founded), family=fam["id"])
            if ended is not None:
                p["status"] = "closed"
                p["closed"] = max(ended, p["founded"])
        # notable citizens live and work somewhere
        self.residents()

    def facility_year(self, key: str, d: dict, cause: dict) -> int:
        r, T = self.r, self.T
        if cause.get("event", -1) >= 0:
            return min(T, self.b.hist.events[cause["event"]].year + r.randint(1, 8))
        if key == "railway_station" and self.rail:
            return self.rail
        lo = d["founded"]
        if key == "relief_hall":
            dec = next((x["decline"]["year"] for x in self.districts if x.get("decline")), T - 20)
            return min(T - 1, dec + r.randint(1, 10))
        first_tech = {"hospital": "industrial", "school": "early_modern", "fire_station": "industrial", "police_station": "industrial",
                      "post_office": "industrial", "power_station": "modern", "tram_depot": "modern", "waterworks": "industrial",
                      "park": "industrial", "prison": "industrial", "theatre": "early_modern", "courthouse": "early_modern",
                      "bank": "early_modern", "market_hall": "early_modern", "union_hall": "industrial", "orphanage": "early_modern",
                      "library": "medieval", "guildhall": "medieval", "almshouse": "medieval", "infirmary": "medieval"}.get(key)
        if first_tech:
            era = next((e for e in self.b.hist.eras if e["tech"] == first_tech), None)
            if era:
                lo = max(lo, era["start"])
            return min(T - 1, lo + r.randint(0, max(1, min(120, T - lo - 1))))
        # the basics come with the quarter itself
        return min(T - 1, lo + r.randint(0, 40))

    def closing_year(self, d: dict) -> int:
        dec = d.get("decline") or {}
        y = dec.get("year") or self.T - 20
        return min(self.T - 1, y + self.r.randint(0, 15))

    def close(self, p: dict, d: dict, status: str = "closed", year: int | None = None) -> None:
        """Close a place in a failing quarter, keeping its founding before its closing."""
        closed = year if year is not None else self.closing_year(d)
        cause = (p.get("cause") or {}).get("event", -1)
        floor = max(d["founded"], self.b.hist.events[cause].year + 1 if cause is not None and cause >= 0 else d["founded"])
        if p["founded"] >= closed:
            p["founded"] = max(floor, closed - self.r.randint(5, 60))
        if p["founded"] >= closed:
            closed = min(self.T, p["founded"] + 1)
        p["status"], p["closed"] = status, closed

    def walls(self) -> dict | None:
        s, r, T = self.s, self.r, self.T
        if self.size < 2:
            return None
        lm = next((l for l in self.landmarks if l.type in ("walls", "fortress")), None)
        town_year = self.first_year_over(self.b.size_floor(2))
        if town_year is None:
            return None
        pre = self.tech(town_year) in PREMODERN
        sieges = [e for e in self.events if e.type == "battle"]
        if not (lm or (pre and (sieges or self.st.get("capital_of", -1) >= 0 or "hill" in s.factors or r.random() < 0.55))):
            return None
        built = lm.built if lm else min(T - 5, town_year + r.randint(0, 40))
        wl = {"built": built, "status": "standing", "landmark": lm.id if lm else -1, "breached": [], "gates": []}
        for e in sieges:
            if e.year > built and e.data.get("sacked"):
                wl["breached"].append(e.id)
        ind_year = self.rail or (self.b.hist.industrial.get(str(self.owner)) or [None])[0]
        if self.tech_now in INDUSTRIAL and self.size >= 3 and ind_year and ind_year > built:
            wl["status"] = "demolished"
            wl["demolished"] = min(T - 2, ind_year + r.randint(0, 30))
        elif self.tech_now in INDUSTRIAL and r.random() < 0.6:
            wl["status"] = "fragments"
        self.wall = wl
        d = self.districts[0]
        p = self.place("landmark", "city_walls", d, built, status="open" if wl["status"] == "standing" else
                       "ruined" if wl["status"] == "fragments" else "closed", landmark=wl["landmark"])
        if wl["status"] == "demolished":
            p["closed"] = wl["demolished"]
        wl["place"] = p["id"]
        # one gate on each road out of town
        for rd in self.b.roads_at.get(s.id, [])[:5]:
            other = rd["to"] if rd["from"] == s.id else rd["from"]
            g = self.place("landmark", "gate", d, built, toward=other, status="open" if wl["status"] == "standing" else
                           "ruined" if wl["status"] == "fragments" else "closed")
            if wl["status"] == "demolished":
                g["closed"] = wl["demolished"]
            wl["gates"].append(g["id"])
        return wl

    def memorials(self) -> None:
        s, r, T, b = self.s, self.r, self.T, self.b
        core = self.districts[0]
        if s.founder_figure >= 0 and self.size >= 2:
            self.place("memorial", "statue", core, min(T - 1, s.founded + r.randint(40, 300)), figure=s.founder_figure, honours="founder")
        if self.st.get("capital_of", -1) >= 0:
            c = b.hist.countries[self.owner]
            long = sorted((rr for rr in c.rulers if ((rr[2] if rr[2] is not None else T) - rr[1]) >= 22), key=lambda rr: -(((rr[2] or T) - rr[1])))[:2]
            for rr in long:
                d = self.find("palace", "government", "old_town")
                self.place("memorial", "statue", d, min(T - 1, (rr[2] or T - 1) + r.randint(0, 10)), figure=rr[0], honours="ruler")
            if c.origin in ("secession", "independence") and c.origin_event >= 0:
                self.place("memorial", "independence_monument", self.find("government", "palace", "old_town"),
                           min(T - 1, c.founded + r.randint(1, 60)), event=c.origin_event)
            rev = next((e for e in b.events_by_country.get(self.owner, []) if e.type == "revolution"), None)
            if rev:
                self.place("memorial", "square", self.find("government", "old_town"), rev.year, event=rev.id, honours="revolution")
        for e in self.events:
            if e.type == "battle":
                kind = "siege_memorial" if e.data.get("sacked") else "battle_memorial"
                self.place("memorial", kind, self.affected(e) or core, min(T - 1, e.year + r.randint(1, 60)), event=e.id)
            elif e.type == "plague" and e.data.get("mortality", 0) >= 0.15:
                self.place("memorial", "plague_column", self.find("temple", "old_town", "market") or core,
                           min(T - 1, e.year + r.randint(2, 30)), event=e.id)
            elif e.type in ("great_fire", "earthquake", "flood"):
                if r.random() < 0.6:
                    self.place("memorial", "disaster_memorial", self.affected(e) or core, min(T - 1, e.year + r.randint(1, 25)), event=e.id)
        # war memorials of the industrial age in the bigger towns
        if self.tech_now in INDUSTRIAL and self.size >= 3:
            ind = b.hist.industrial.get(str(self.owner))
            wars = [e for e in b.events_by_country.get(self.owner, []) if e.type == "war" and ind and e.year >= ind[0]]
            if wars:
                w = max(wars, key=lambda e: len(e.children))
                self.place("memorial", "war_memorial", self.find("government", "old_town", "new_town"),
                           min(T - 1, (w.end_year or T - 1) + r.randint(1, 8)), event=w.id)
        for d in self.districts:
            if d["kind"] == "mining" and d.get("disaster"):
                self.place("memorial", "mine_memorial", d, min(T - 1, d["disaster"]["year"] + r.randint(1, 20)),
                           disaster=d["disaster"])

    def businesses(self) -> None:
        s, b, r, T = self.s, self.b, self.r, self.T
        size = self.size
        arid = b.geo.precipitation[s.cell] < 450
        for d in self.districts:
            n_max = {0: 2, 1: 3, 2: 4, 3: 5, 4: 6, 5: 7}[size]
            n = 0
            for key, (techs, min_size, kinds, chance) in BUSINESSES.items():
                if n >= n_max or d["kind"] not in kinds or size < min_size or self.tech_now not in techs:
                    continue
                p_ = chance
                if key == "mill":
                    p_ = 0.8 if "river" in s.factors or d["kind"] == "farmsteads" else 0
                if key == "caravan_yard":
                    p_ = 0.7 if arid else 0
                if key == "printing_press":
                    continue
                if r.random() >= p_:
                    continue
                p = self.place("business", key, d, d["founded"] + r.randint(0, max(1, min(200, T - d["founded"] - 1))))
                n += 1
                if d["status"] in ("declining", "abandoned") and (d["status"] == "abandoned" or r.random() < 0.45):
                    self.close(p, d)
            if d["kind"] == "mining":
                res = d["cause"].get("resource", "iron")
                p = self.place("business", "oil_field" if res == "oil" else "quarry" if res in ("stone", "marble", "salt") else "mine",
                               d, d["founded"], resource=res)
                if d.get("decline"):
                    self.close(p, d, "closed", d["decline"]["year"])
                    if d["status"] == "renewed":
                        p["status"], p["converted"] = "converted", r.choice(["museum", "park", "market"])
            if d["kind"] == "industrial":
                for k in range(1 + (size >= 4)):
                    p = self.place("business", "factory", d, d["founded"] + r.randint(0, 20))
                    if d.get("decline"):
                        self.close(p, d, "converted" if d["status"] == "renewed" else "closed", d["decline"]["year"])
                        if d["status"] == "renewed":
                            p["converted"] = r.choice(["lofts", "studios", "market hall", "gallery"])
        # the economy's firms headquartered here
        for fm in b.firms_at.get(s.id, []):
            kind = {"trading_house": "trading_house", "guild": "guildhall", "company": "factory" if fm["sector"] in ("manufacturing", "extraction") else "company_office",
                    "mint": "mint", "treasury": "treasury", "central_bank": "central_bank"}.get(fm["kind"], "company_office")
            d = self.find("merchant", "market", "harbour", "old_town") if kind in ("trading_house", "company_office") else \
                self.find("industrial", "mining", "craft", "old_town") if kind == "factory" else \
                self.find("craft", "market", "old_town") if kind == "guildhall" else self.find("government", "palace", "old_town")
            p = self.place("business" if kind not in ("mint", "treasury", "central_bank") else "facility", kind, d,
                           max(fm["founded"], s.founded), firm=fm["id"])
            if fm.get("founder", -1) >= 0:
                p["figure"] = fm["founder"]

    def residents(self) -> None:
        s, b = self.s, self.b
        notables = b.notables_at.get(s.id, [])
        for person in notables:
            occ = person["notable"]
            work = None
            if occ in NOTABLE_BUSINESS:
                kind = NOTABLE_BUSINESS[occ]
                work = next((p for p in self.places if p["kind"] == kind and p.get("person", -1) < 0 and p["status"] == "open"), None)
                if work is None:
                    d = {"inn": ("old_town", "market", "harbour", "village_centre"), "smithy": ("craft", "village_centre", "old_town"),
                         "factory": ("industrial", "workers", "old_town"), "printing_press": ("old_town", "university", "market"),
                         "shipping_office": ("harbour", "old_town"), "mill": ("riverside", "farmsteads", "old_town"),
                         "exchange_house": ("merchant", "market", "old_town"), "trading_post": ("market", "harbour", "old_town"),
                         "caravan_yard": ("market", "outskirts", "old_town"), "fish_market": ("harbour", "old_town"),
                         "apothecary": ("old_town", "market")}.get(kind, ("old_town",))
                    work = self.place("business", kind, self.find(*d) or self.districts[0],
                                      max(self.s.founded, min(self.T - 1, person["born"] + self.r.randint(20, 40))))
            elif occ in NOTABLE_FACILITY:
                kind = NOTABLE_FACILITY[occ]
                match = {"temple_site": ("landmark", "temple"), "university_site": ("landmark", "university"),
                         "lighthouse_site": ("landmark", "lighthouse")}.get(kind)
                if match:
                    work = next((p for p in self.places if p["category"] == match[0] and p["kind"] == match[1]), None)
                else:
                    work = next((p for p in self.places if p["kind"] == kind and p.get("person", -1) < 0), None)
            if work is not None and work.get("person", -1) < 0:
                work["person"] = person["id"]
            # home: the district that suits their class and trade
            want = {"elite": ("wealthy", "palace", "merchant", "old_town"), "merchant": ("merchant", "market", "harbour", "old_town"),
                    "clergy": ("temple", "old_town"), "artisan": ("craft", "old_town", "new_town"),
                    "worker": ("workers", "harbour", "industrial", "mining", "slum", "old_town"),
                    "peasant": ("farmsteads", "outskirts", "village_centre", "old_town")}.get(person["cls"], ("old_town",))
            if person.get("moves") and any(d["kind"] in ("foreign", "refugee") and d["culture"] == person["culture"] for d in self.districts):
                home = next(d for d in self.districts if d["kind"] in ("foreign", "refugee") and d["culture"] == person["culture"])
            elif work is not None:
                home = self.districts[work["district"]]
            else:
                home = self.find(*want) or self.districts[0]
            home.setdefault("residents", []).append(person["id"])

    # ------------------------------------------------------------------ streets
    def build_streets(self) -> None:
        s, b, r, T = self.s, self.b, self.r, self.T
        if self.size < 2:
            return
        core = self.districts[0]
        self.streets.append({"id": 0, "kind": "high_street", "district": core["id"], "named": s.founded, "namesake": {"type": "old"}})
        quay = self.find("harbour", "riverside")
        if quay:
            self.streets.append({"id": len(self.streets), "kind": "quay", "district": quay["id"], "named": quay["founded"],
                                 "namesake": {"type": "water"}})
        c = b.hist.countries[self.owner] if self.owner >= 0 else None
        honoured = []
        if s.founder_figure >= 0:
            honoured.append(("figure", s.founder_figure, s.founded + r.randint(20, 120)))
        if c:
            for rr in sorted(c.rulers, key=lambda rr: -(((rr[2] if rr[2] is not None else T) - rr[1])))[:2]:
                honoured.append(("figure", rr[0], (rr[2] or T - 1)))
        for e in self.b.events_by_country.get(self.owner, []):
            if e.type == "battle" and e.data.get("victor") == self.owner and e.importance >= 2:
                honoured.append(("event", e.id, e.year + r.randint(1, 30)))
                break
        for e in self.b.events_by_country.get(self.owner, []):
            if e.type == "treaty" and e.importance >= 2:
                honoured.append(("event", e.id, e.year + r.randint(1, 20)))
                break
        for f in b.learned_from.get(s.id, [])[:1]:
            honoured.append(("figure", f, b.hist.figures[f].died or T - 1))
        slots = [d for d in self.districts if d["kind"] not in ("farmsteads", "outskirts", "ruined", "refugee")]
        for i, (k, id_, year) in enumerate(honoured[: 1 + self.size]):
            d = slots[(i + 1) % len(slots)]
            year = int(min(T - 1, max(year, d["founded"])))
            kind = "avenue" if self.tech(year) in INDUSTRIAL and i % 2 == 0 else "street"
            self.streets.append({"id": len(self.streets), "kind": kind, "district": d["id"], "named": year, "namesake": {"type": k, "id": id_}})
        for rd in b.roads_at.get(s.id, [])[:2]:
            other = rd["to"] if rd["from"] == s.id else rd["from"]
            self.streets.append({"id": len(self.streets), "kind": "road", "district": core["id"], "named": rd.get("built", s.founded),
                                 "namesake": {"type": "settlement", "id": other}})
        wl = getattr(self, "wall", None)
        if wl and wl["status"] == "demolished":
            self.streets.append({"id": len(self.streets), "kind": "boulevard", "district": core["id"], "named": wl["demolished"],
                                 "namesake": {"type": "walls"}})
        for st in self.streets:
            st["named"] = int(max(s.founded, min(T, st["named"])))

    # ------------------------------------------------------------------ local history
    def build_history(self) -> None:
        s, b, T = self.s, self.b, self.T
        self.log(s.founded, "founded", event=s.founding_event, reason=s.founding_reason, figure=s.founder_figure,
                 country=s.founder_polity)
        for (o0, y0, e0), (o1, y1, e1) in zip(s.owners, s.owners[1:]):
            if o1 != o0 and o1 >= 0:
                self.log(y1, "joined" if o0 < 0 else "changed_hands", country=o1, previous=o0, event=e1)
            elif o1 < 0 <= o0:
                self.log(y1, "independent", previous=o0, event=e1)
        c = b.hist.countries[self.owner] if self.owner >= 0 else None
        if c:
            for sid_, y, e in c.capitals:
                if sid_ == s.id and y > s.founded:
                    self.log(y, "capital", country=c.id, event=e)
        wl = getattr(self, "wall", None)
        if wl:
            self.log(wl["built"], "walls_built")
            for e in wl["breached"]:
                self.log(b.hist.events[e].year, "walls_breached", event=e)
            if wl.get("demolished"):
                self.log(wl["demolished"], "walls_demolished")
        for d in self.districts[1:]:
            cause = d["cause"]
            self.log(d["founded"], "district_founded", district=d["id"], event=cause.get("event", -1), cause=cause.get("type", ""))
            if d.get("disaster"):
                self.log(d["disaster"]["year"], "mine_disaster", district=d["id"], deaths=d["disaster"]["deaths"])
            if d.get("decline"):
                dec = d["decline"]
                self.log(dec["year"], "decline", district=d["id"], reason=dec["reason"], event=dec.get("event", -1))
            if d.get("revival"):
                self.log(d["revival"]["year"], "revival", district=d["id"], reason=d["revival"]["reason"])
        told = {h.get("event") for h in self.history if h.get("event", -1) is not None and h.get("event", -1) >= 0}
        for e in self.events:
            if e.id in told:
                continue
            if e.type in ("battle", "plague", "famine", "great_fire", "earthquake", "flood", "beast_incursion", "discovery",
                          "landmark_built", "landmark_rebuilt", "treaty", "work", "religion_founded", "settlement_founded",
                          "polity_founded", "secession", "revolt", "capital_moved", "economic_crisis", "golden_age"):
                if e.id == s.founding_event:
                    continue
                at = self.affected(e) if e.type in ("battle", "plague", "great_fire", "earthquake", "flood", "beast_incursion", "famine") else None
                self.log(e.year, "event", event=e.id, district=at["id"] if at else -1)
        if self.rail:
            self.log(self.rail, "railway")
        for p in self.places:
            if p["category"] == "facility" and p.get("cause", {}).get("event", -1) >= 0:
                self.log(p["founded"], "facility_founded", place=p["id"], event=p["cause"]["event"])
            if p["category"] == "landmark" and p.get("landmark", -1) >= 0 and p["status"] == "ruined" and p.get("closed"):
                pass
        for fam in b.families_at.get(s.id, []):
            if fam["kind"] in ("royal", "noble", "merchant", "industrial") and fam["founded"] >= s.founded:
                self.log(fam["founded"], "family", family=fam["id"])
        for size_rank, label in ((2, "town"), (3, "city"), (4, "great_city")):
            y = self.first_year_over(b.size_floor(size_rank))
            if y and y > s.founded + 5:
                self.log(y, "milestone", rank=label, population=int(self.pop_at(y)))
        if self.peak_year and self.peak_year < T - 30 and s.population < 0.8 * self.peak_pop and s.ruined is None:
            self.log(self.peak_year, "peak", population=int(self.peak_pop))
        if s.ruined is not None:
            self.log(s.ruined, "ruined", event=s.ruin_event, reason=s.ruin_reason)
        # keep it readable: everything that shaped the place, then the rest, at most 30 entries
        keep = {"founded", "capital", "changed_hands", "district_founded", "decline", "revival", "ruined", "railway", "walls_built",
                "walls_demolished", "mine_disaster", "peak"}
        main = [h for h in self.history if h["kind"] in keep]
        rest = [h for h in self.history if h["kind"] not in keep]
        rest.sort(key=lambda h: (h["kind"] != "event", -h["year"]))
        self.history = sorted(main + rest[: max(0, 30 - len(main))], key=lambda h: (h["year"], h["kind"] != "founded"))

    # ------------------------------------------------------------------ plan
    def build_plan(self) -> dict:
        """District polygons in a 1000×1000 frame: the core in the middle, the sea where the coast is, the river along its
        course, roads towards real neighbours, walls round the districts that existed when they rose."""
        s, b, r = self.s, self.b, self.r
        C = np.array([500.0, 500.0])
        R = 400.0
        env = b.environment(s)
        land = self.land_clip(C, R, env)
        n = len(self.districts)
        taken: list[float] = []
        seeds = []
        spread = {0: 0.0, 1: 0.42, 2: 0.7, 3: 0.92}
        for d in self.districts:
            ring = d["ring"] if n > 1 else 0
            if d["kind"] in ("old_town", "village_centre") or (ring == 0 and not seeds):
                seeds.append(C + (env["shore"] * 0.15 * R if env["water"] is not None else 0))
                d["angle"] = 0.0
                continue
            a = self.angle_for(d, env, taken)
            taken.append(a)
            d["angle"] = round(a, 3)
            rad = spread.get(ring, 0.6) * R * (0.82 if n <= 4 else 1.0)
            if ring == 0:
                rad = 0.22 * R
            p = C + rad * np.array([math.cos(a), math.sin(a)])
            # nudge seeds out of the sea
            for _ in range(8):
                if self.inside(p, land):
                    break
                p = C + (p - C) * 0.8
            seeds.append(p)
        polys = self.voronoi(np.array(seeds), land, C)
        plan = {"r": R, "districts": [[int(round(v)) for xy in poly for v in xy] for poly in polys],
                "land": [int(round(v)) for xy in land for v in xy], "water": env["water_kind"],
                "km": round(b.radius_km(s, self.tech_now), 2)}
        if env["water"] is not None:
            plan["shore"] = [round(float(env["shore"][0]), 3), round(float(env["shore"][1]), 3)]
            w, dd = env["shore"], env["coast_offset"] * R
            box = [[0.0, 0.0], [1000.0, 0.0], [1000.0, 1000.0], [0.0, 1000.0]]
            sea = _clip(box, lambda q: (q[0] - C[0]) * w[0] + (q[1] - C[1]) * w[1] >= dd, lambda a_, b_: _cut(a_, b_, C, w, dd))
            plan["sea"] = [int(round(v)) for xy in sea for v in xy]
        if env["river"]:
            plan["river"] = self.river_line(C, R, env, land)
        plan["roads"] = [{"to": rd["to"] if rd["from"] == s.id else rd["from"], "angle": round(a, 3), "rail": rail}
                         for rd, a, rail in env["roads"]]
        wl = getattr(self, "wall", None)
        if wl:
            inside = [i for i, d in enumerate(self.districts) if d["founded"] <= wl["built"] and d["ring"] <= 1 and polys[i]]
            pts = np.array([xy for i in inside for xy in polys[i]]) if inside else np.array(polys[0] or [[500, 500]])
            if len(pts) >= 3:
                try:
                    hull = ConvexHull(pts)
                    ring_pts = (pts[hull.vertices] - C) * 0.96 + C
                    plan["walls"] = [int(round(v)) for xy in ring_pts for v in xy]
                except Exception:   # noqa: BLE001 – degenerate hulls simply get no walls drawn
                    pass
        # places as markers inside their districts
        for p in self.places:
            poly = polys[p["district"]] if p["district"] < len(polys) else None
            if poly:
                p["xy"] = self.point_in(poly, Rng(derive_seed(b.seed, "pt", s.id, p["id"])))
        return plan

    def land_clip(self, C, R, env) -> list[list[float]]:
        circle = [[C[0] + R * math.cos(t), C[1] + R * math.sin(t)] for t in np.linspace(0, 2 * math.pi, 48, endpoint=False)]
        if env["water"] is None:
            return circle
        w = env["shore"]
        d = env["coast_offset"] * R
        # keep the side of the line away from the water
        return _clip(circle, lambda p: (p[0] - C[0]) * w[0] + (p[1] - C[1]) * w[1] <= d,
                     lambda a, b_: _cut(a, b_, C, w, d))

    def inside(self, p, poly) -> bool:
        return _point_in_poly(p, poly)

    def angle_for(self, d: dict, env: dict, taken: list[float]) -> float:
        r = self.r
        aff = d.get("affinity")
        base = None
        if aff == "water" and env["water"] is not None:
            base = env["water_angle"]
        elif aff == "river" and env["river"]:
            base = env["river"][1] + r.uniform(-0.4, 0.4)
        elif aff == "downstream":
            base = env["down_angle"]
        elif aff in ("upwind", "hill"):
            base = env["up_angle"]
        elif aff == "rail":
            rails = [a for _, a, rail in env["roads"] if rail]
            base = rails[0] if rails else (env["roads"][0][1] if env["roads"] else None)
        elif aff == "mine":
            base = env["mine_angle"]
        elif aff == "frontier" and env["roads"]:
            base = env["roads"][-1][1]
        if base is None:
            base = r.uniform(0, 2 * math.pi)
        best, best_gap = base, -1.0
        for k in range(12):
            a = base + (k // 2 + 1) * (0.35 if k % 2 else -0.35) if k else base
            gap = min((abs((a - t + math.pi) % (2 * math.pi) - math.pi) for t in taken), default=math.pi)
            if env["water"] is not None and aff != "water":
                away = abs((a - env["water_angle"] + math.pi) % (2 * math.pi) - math.pi)
                gap = gap if away > 1.0 else gap * 0.3
            if gap > 0.55:
                return a
            if gap > best_gap:
                best, best_gap = a, gap
        return best

    def voronoi(self, seeds: np.ndarray, land, C) -> list[list[list[float]]]:
        if len(seeds) == 1:
            return [[[round(x, 1), round(y, 1)] for x, y in land]]
        jitter = np.array([[self.r.uniform(-1, 1), self.r.uniform(-1, 1)] for _ in seeds])
        pts = seeds + jitter
        far = np.array([[-5000, -5000], [6000, -5000], [-5000, 6000], [6000, 6000]], dtype=float)
        vor = Voronoi(np.vstack([pts, far]))
        out = []
        for i in range(len(seeds)):
            reg = vor.regions[vor.point_region[i]]
            if not reg or -1 in reg:
                out.append([])
                continue
            cell = [list(map(float, vor.vertices[v])) for v in reg]
            cx, cy = sum(q[0] for q in cell) / len(cell), sum(q[1] for q in cell) / len(cell)
            cell.sort(key=lambda q: math.atan2(q[1] - cy, q[0] - cx))        # convex cell: order its corners round it
            clipped = _clip_convex(cell, land)
            out.append([[round(x, 1), round(y, 1)] for x, y in clipped] if len(clipped) >= 3 else [])
        return out

    def river_line(self, C, R, env, land) -> dict:
        up, down = env["river"][0], env["river"][1]
        r = self.r
        a = C + 1.05 * R * np.array([math.cos(up), math.sin(up)])
        if env["water"] is not None and env["river_mouth"]:
            # the river meets the sea at the shore
            w = env["shore"]
            end = C + w * env["coast_offset"] * R * 1.05
        else:
            end = C + 1.05 * R * np.array([math.cos(down), math.sin(down)])
        mid = C + np.array([-(end - a)[1], (end - a)[0]]) / (np.linalg.norm(end - a) + 1e-9) * r.uniform(-0.12, 0.12) * R
        pts = []
        for t in np.linspace(0, 1, 9):
            p = (1 - t) ** 2 * a + 2 * (1 - t) * t * mid + t ** 2 * end
            perp = np.array([-(end - a)[1], (end - a)[0]]) / (np.linalg.norm(end - a) + 1e-9)
            p = p + perp * math.sin(t * math.pi * 3 + r.uniform(0, 1)) * 0.03 * R * (0 if t in (0, 1) else 1)
            pts.append([int(round(p[0])), int(round(p[1]))])
        return {"points": [v for xy in pts for v in xy], "width": env["river_width"]}

    def point_in(self, poly, rng: Rng) -> list[int]:
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        for _ in range(40):
            p = (rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys)))
            if _point_in_poly(p, poly):
                # keep away from edges a little: pull towards the centroid
                cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
                return [int(round(p[0] * 0.75 + cx * 0.25)), int(round(p[1] * 0.75 + cy * 0.25))]
        return [int(round(sum(xs) / len(xs))), int(round(sum(ys) / len(ys)))]

    # ------------------------------------------------------------------ all together
    def build(self) -> dict:
        kind, layout, traits = self.classify()
        self.build_districts(kind, traits)
        self.fortunes()
        self.people()
        self.build_places()
        self.build_streets()
        self.build_history()
        plan = self.build_plan()
        for d in self.districts:
            for k in ("affinity", "weight"):
                d.pop(k, None)
        trend = "growing" if (self.st.get("growth_100y") or 0) > 0.15 else "declining" if (self.st.get("growth_100y") or 0) < -0.1 else "stable"
        return {"settlement": self.s.id, "type": kind, "layout": layout, "traits": traits, "size": self.size, "trend": trend,
                "peak": [self.peak_year, int(self.peak_pop)], "walls": getattr(self, "wall", None), "districts": self.districts,
                "places": self.places, "streets": self.streets, "history": self.history, "plan": plan}


class _Builder:
    def __init__(self, cfg, geo, cul, hist: History, pres, soc):
        self.cfg, self.geo, self.cul, self.hist, self.pres, self.soc = cfg, geo, cul, hist, pres, soc
        self.seed = cfg.stage_seed("cities")
        self.setting = get_setting(cfg.setting)
        self.T = hist.present_year
        self.tech = self.setting.era_at(self.T, self.T).tech
        tiers = self.setting.tiers
        offset = 0 if tiers[0][0] == "hamlet" else 1
        self.floors = {i + offset: m for i, (_, m) in enumerate(tiers)}
        self.floors.setdefault(0, 0)
        self.events_at: dict[int, list] = defaultdict(list)
        self.events_by_country: dict[int, list] = defaultdict(list)
        for ev in hist.events:
            if ev.location and ev.location.get("kind") == "settlement":
                self.events_at[ev.location["id"]].append(ev)
            if ev.type == "plague":
                for sid in ev.data.get("settlements", []):
                    if not ev.location or sid != ev.location.get("id"):
                        self.events_at[sid].append(ev)
            for p in ev.participants:
                if p["kind"] == "country":
                    self.events_by_country[p["id"]].append(ev)
        self.roads_at: dict[int, list] = defaultdict(list)
        self.rail_year: dict[int, int] = {}
        for rd in pres.roads:
            for sid in (rd["from"], rd["to"]):
                self.roads_at[sid].append(rd)
                for y, cls in rd.get("history", []):
                    if cls == "rail":
                        self.rail_year[sid] = min(self.rail_year.get(sid, 10 ** 9), y)
        for sid in self.roads_at:
            self.roads_at[sid].sort(key=lambda rd: (rd["class"] != "major", rd.get("built", 0)))
        self.communities_at: dict[int, list] = defaultdict(list)
        self.notables_at: dict[int, list] = defaultdict(list)
        self.families_at: dict[int, list] = defaultdict(list)
        self.learned_from: dict[int, list] = defaultdict(list)
        if soc is not None:
            for c in soc.communities:
                self.communities_at[c["settlement"]].append(c)
            for p in soc.people:
                if p["notable"] and p["died"] is None and p["home"] >= 0:
                    self.notables_at[p["home"]].append(p)
                if p["figure"] >= 0 and p["home"] >= 0 and set(hist.figures[p["figure"]].roles) & {"scholar", "philosopher", "artist", "inventor", "physician"}:
                    self.learned_from[p["home"]].append(p["figure"])
            for f in soc.families:
                if f["seat"] >= 0 and f["kind"] in ("royal", "noble", "merchant", "industrial", "political") and f["status"] != "remembered":
                    self.families_at[f["seat"]].append(f)
        self.firms_at: dict[int, list] = defaultdict(list)
        for fm in (pres.economy or {}).get("firms", []):
            self.firms_at[fm["hq"]].append(fm)
        self.econ = (pres.economy or {}).get("countries", {})

    def size_of(self, pop: float) -> int:
        size = 0
        for rank in sorted(self.floors):
            if pop >= self.floors[rank]:
                size = rank
        return min(5, size)

    def size_floor(self, rank: int) -> float:
        return self.floors.get(rank, self.floors[max(self.floors)] * (4 ** (rank - max(self.floors))))

    def pop_at(self, sid: int, year: int) -> float:
        ph = self.hist.settlements[sid].pop_history
        last = ph[0][1] if ph else 0
        for y, p in ph:
            if y > year:
                break
            last = p
        return float(last)

    def peak(self, s) -> tuple[int, float]:
        if not s.pop_history:
            return s.founded, s.population
        y, p = max(s.pop_history, key=lambda yp: yp[1])
        return int(y), float(p)

    def ruler_at(self, cid: int, year: int) -> int:
        if cid < 0:
            return -1
        for fid, y0, y1, *_ in self.hist.countries[cid].rulers:
            if y0 <= year and (y1 is None or y1 >= year):
                return fid
        return -1

    def radius_km(self, s, tech: str) -> float:
        density = {"ancient": 15000, "medieval": 16000, "early_modern": 14000, "industrial": 11000, "modern": 5500, "future": 9000,
                   "post_collapse": 6000}[tech]
        pop = s.population if s.ruined is None else self.peak(s)[1]
        return math.sqrt(max(50.0, pop) / density / math.pi) * 1.15

    def environment(self, s) -> dict:
        """Where the water lies, which way the river runs, where the roads go, uphill and downstream."""
        geo, mesh = self.geo, self.geo.mesh
        P = mesh.points
        c = s.cell
        here = np.array(P[c], dtype=float)
        nbs = list(mesh.neighbors[c])
        wet = [n for n in nbs if geo.water[n]]
        env = {"water": None, "water_kind": None, "river": None, "roads": [], "river_mouth": False, "river_width": 0}
        if wet:
            v = np.mean([np.array(P[n]) - here for n in wet], axis=0)
            norm = np.linalg.norm(v)
            if norm > 1e-9:
                v = v / norm
                env["water"] = True
                env["shore"] = v
                env["water_angle"] = math.atan2(v[1], v[0])
                env["coast_offset"] = 0.32 + 0.25 * (1 - len(wet) / max(1, len(nbs)))
                lake = all(geo.sea_region[n] < 0 for n in wet)       # water that belongs to no sea is a lake
                env["water_kind"] = "lake" if lake else "sea"
        ri = int(geo.river_of[c]) if geo.river_of[c] >= 0 else -1
        if ri >= 0 and ri < len(geo.rivers):
            cells = geo.rivers[ri]["cells"]
            if c in cells:
                i = cells.index(c)
                prev = cells[i - 1] if i > 0 else None
                nxt = cells[i + 1] if i + 1 < len(cells) else None
                ang = lambda a, b_: math.atan2(P[b_][1] - P[a][1], P[b_][0] - P[a][0])
                down = ang(c, nxt) if nxt is not None else (env.get("water_angle") if env["water"] else None)
                up = ang(c, prev) if prev is not None else ((down + math.pi) if down is not None else None)
                if down is None and up is not None:
                    down = up + math.pi
                if up is not None and down is not None:
                    env["river"] = (up, down)
                    env["river_mouth"] = nxt is None and env["water"] is not None
                    env["river_width"] = round(min(18.0, 3 + math.sqrt(max(0.0, float(geo.flux[c]))) * 0.6), 1)
        for rd in self.roads_at.get(s.id, []):
            other = rd["to"] if rd["from"] == s.id else rd["from"]
            oc = self.hist.settlements[other].cell
            a = math.atan2(P[oc][1] - here[1], P[oc][0] - here[0])
            env["roads"].append((rd, a, any(cls == "rail" for _, cls in rd.get("history", []))))
        # uphill: towards the highest neighbour; downstream: the river's way, else away from it
        hi = max(nbs, key=lambda n: geo.elevation_m[n]) if nbs else c
        env["up_angle"] = math.atan2(P[hi][1] - here[1], P[hi][0] - here[0]) if hi != c else 0.0
        env["down_angle"] = env["river"][1] if env["river"] else env["up_angle"] + math.pi
        env["mine_angle"] = env["up_angle"] + 0.6
        return env


# ------------------------------------------------------------------ geometry helpers
def _point_in_poly(p, poly) -> bool:
    x, y = p[0], p[1]
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def _clip(poly, keep, cut):
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ka, kb = keep(a), keep(b)
        if ka:
            out.append(a)
        if ka != kb:
            out.append(cut(a, b))
    return out


def _cut(a, b, C, w, d):
    fa = (a[0] - C[0]) * w[0] + (a[1] - C[1]) * w[1] - d
    fb = (b[0] - C[0]) * w[0] + (b[1] - C[1]) * w[1] - d
    t = fa / (fa - fb + 1e-12)
    return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]


def _clip_convex(subject, clip):
    """Sutherland–Hodgman: clip a polygon by a convex polygon (counter-clockwise or clockwise)."""
    def area(p):
        return sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))
    sign = 1 if area(clip) > 0 else -1
    out = subject
    for i in range(len(clip)):
        if not out:
            break
        A, B = clip[i], clip[(i + 1) % len(clip)]

        def keep(p, A=A, B=B):
            return sign * ((B[0] - A[0]) * (p[1] - A[1]) - (B[1] - A[1]) * (p[0] - A[0])) >= 0

        def cut(p, q, A=A, B=B):
            x1, y1, x2, y2 = p[0], p[1], q[0], q[1]
            x3, y3, x4, y4 = A[0], A[1], B[0], B[1]
            den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
            if abs(den) < 1e-12:
                return [x1, y1]
            t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
            return [x1 + t * (x2 - x1), y1 + t * (y2 - y1)]

        out = _clip(out, keep, cut)
    return out


def generate_cities(cfg: WorldConfig, geo, cul, hist: History, pres, soc) -> Cities:
    b = _Builder(cfg, geo, cul, hist, pres, soc)
    out = []
    for s in hist.settlements:
        out.append(_City(b, s).build())
    return Cities(cities=out)
