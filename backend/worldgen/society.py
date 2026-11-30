"""People and families: the population behind the history.

The society stage gives the world's population faces and kin. It

* turns every historical figure into a **person** with parents, spouses and children;
* gathers people into **families**: royal dynasties, noble houses (patrician, political or military
  families where there is no crown), merchant and industrial families, the kin of thinkers and captains,
  and ordinary townsfolk;
* ties every family to the history that made or broke it (ennoblement after a battle, a seat won in a
  war, a side taken in a civil war, a plague that carried off half the household, a flight before a
  conquering army, a marriage that sealed an alliance) and derives **rivalries** and **claims** from it;
* adds living **notable citizens** to towns (innkeepers, harbourmasters, priests, guild masters, editors,
  union leaders…), each with a hook into the town's past;
* links people by **relationships**: spouses, mentors and students, patrons, friends and rivals;
* traces **migrations** (settlers, refugees from wars and famines, the faithful fleeing persecution,
  country folk drawn to industrial cities, today's economic migrants and war refugees) and the
  **communities** they left behind;
* describes the population with **demographics**: social classes and occupations from the economy,
  an age pyramid shaped by the wars, famines and plagues of the last century, ethnic and religious
  composition, and literacy.

Names are given by the naming stage and prose by the narrative stage. Every reference points at a real
entity or event of the world.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from .config import WorldConfig
from .history import History
from .resources import RESOURCES
from .rng import Rng, derive_seed
from .settings import GOVERNMENTS, get_setting

CLASS_KEYS = ["elite", "clergy", "merchant", "artisan", "worker", "peasant"]
CLASS_LABEL = {
    "ancient": {"elite": "Nobility", "clergy": "Priesthood", "merchant": "Merchants", "artisan": "Artisans",
                "worker": "Labourers", "peasant": "Peasants"},
    "medieval": {"elite": "Nobility", "clergy": "Clergy", "merchant": "Merchants and burghers", "artisan": "Craftsfolk",
                 "worker": "Labourers and servants", "peasant": "Peasants"},
    "early_modern": {"elite": "Nobility", "clergy": "Clergy", "merchant": "Merchants", "artisan": "Artisans",
                     "worker": "Labourers", "peasant": "Peasants"},
    "industrial": {"elite": "Aristocracy", "clergy": "Clergy", "merchant": "Bourgeoisie", "artisan": "Skilled trades and clerks",
                   "worker": "Industrial workers", "peasant": "Farmers and farmhands"},
    "modern": {"elite": "Elite", "clergy": "Clergy", "merchant": "Professionals and owners", "artisan": "Middle class",
               "worker": "Working class", "peasant": "Farmers"},
    "future": {"elite": "Elite", "clergy": "Clergy", "merchant": "Executives and professionals", "artisan": "Technicians",
               "worker": "Service workers", "peasant": "Growers"},
    "post_collapse": {"elite": "Warlords and their kin", "clergy": "Preachers", "merchant": "Traders",
                      "artisan": "Smiths and menders", "worker": "Scavengers and labourers", "peasant": "Growers"},
}
ELITE_BY_GOV = {"one_party_state": "Party cadres", "military_junta": "Officer caste", "magocracy": "Mages and their houses",
                "corporate_state": "Executives", "technocracy": "Technocrats", "commune": "Council members"}
PREMODERN = {"ancient", "medieval", "early_modern", "post_collapse"}
LIFE_EXPECTANCY = {"ancient": 27, "medieval": 31, "early_modern": 35, "industrial": 45, "modern": 74, "future": 84,
                   "post_collapse": 39}
ADULT_DEATH_AGE = {"ancient": 52, "medieval": 56, "early_modern": 58, "industrial": 63, "modern": 79, "future": 86,
                   "post_collapse": 54}
CHILD_DEATH = {"ancient": 0.4, "medieval": 0.35, "early_modern": 0.3, "industrial": 0.2, "modern": 0.02, "future": 0.01,
               "post_collapse": 0.3}
CHILDREN = {"ancient": 4.5, "medieval": 4.5, "early_modern": 4.2, "industrial": 3.6, "modern": 2.0, "future": 1.7,
            "post_collapse": 3.8}
LITERACY = {"ancient": 0.04, "medieval": 0.08, "early_modern": 0.25, "industrial": 0.62, "modern": 0.95, "future": 0.99,
            "post_collapse": 0.3}
CLASS_LITERACY = {"elite": 1.0, "clergy": 1.0, "merchant": 0.7, "artisan": 0.35, "worker": 0.12, "peasant": 0.06}

RANK = {"royal": 3, "noble": 2, "political": 2, "merchant": 1, "industrial": 1, "gentry": 1, "common": 0}
LEARNED = {"scholar", "philosopher", "physician", "inventor", "engineer", "mystic", "artist", "architect"}
ROLE_CLASS = {"ruler": "elite", "heir": "elite", "founder": "elite", "usurper": "elite", "pretender": "elite",
              "general": "elite", "explorer": "elite", "merchant": "merchant", "prophet": "clergy", "reformer": "clergy",
              "mystic": "clergy", "rebel": "worker", "artist": "artisan", "architect": "artisan", "engineer": "artisan",
              "inventor": "artisan", "physician": "merchant", "scholar": "clergy", "philosopher": "clergy"}
DISASTERS = {"plague", "famine", "earthquake", "flood", "great_fire", "beast_incursion"}
GOV_CHANGE = {"revolution", "reform", "coup", "imperial_proclamation"}

# occupations by economic sector: (key, class, requirement, weight)
OCCUPATIONS = {
    "agriculture": [("farmers", "peasant", None, 1.0), ("herders", "peasant", "herd", 0.5),
                    ("fishers", "peasant", "fish", 0.35), ("plantation_hands", "worker", "plant", 0.35)],
    "extraction": [("miners", "worker", "mine", 1.0), ("woodcutters", "worker", "wood", 0.6),
                   ("quarrymen", "worker", "stone", 0.3), ("salt_workers", "worker", "salt", 0.2),
                   ("salvagers", "worker", "scrap", 0.8)],
    "manufacturing_old": [("smiths", "artisan", None, 0.25), ("weavers", "artisan", None, 0.3), ("potters", "artisan", None, 0.12),
                          ("carpenters", "artisan", None, 0.15), ("masons", "artisan", None, 0.1), ("tanners", "artisan", None, 0.08)],
    "manufacturing_new": [("factory_workers", "worker", None, 1.0), ("craftsmen", "artisan", None, 0.25),
                          ("engineers", "artisan", None, 0.12)],
    "trade": [("merchants", "merchant", None, 0.3), ("shopkeepers", "merchant", None, 0.25), ("carters", "worker", None, 0.25),
              ("sailors", "worker", "port", 0.4), ("caravaneers", "worker", "desert", 0.25)],
    "services_old": [("officials", "artisan", None, 0.18), ("servants", "worker", None, 0.4), ("healers", "artisan", None, 0.08),
                     ("teachers", "artisan", "letters", 0.06), ("innkeepers", "merchant", None, 0.08),
                     ("entertainers", "artisan", None, 0.05)],
    "services_new": [("clerks", "artisan", None, 0.25), ("teachers", "artisan", None, 0.12), ("doctors_and_nurses", "artisan", None, 0.12),
                     ("service_workers", "worker", None, 0.3), ("civil_servants", "artisan", None, 0.15),
                     ("managers_and_lawyers", "merchant", None, 0.06)],
    "military": [("soldiers", "worker", None, 1.0), ("naval_crews", "worker", "port", 0.3)],
}
OCC_LABEL = {"plantation_hands": "plantation hands", "salt_workers": "salt workers", "factory_workers": "factory workers",
             "doctors_and_nurses": "doctors and nurses", "service_workers": "shop and service workers",
             "civil_servants": "civil servants", "managers_and_lawyers": "managers and lawyers", "naval_crews": "naval crews",
             "landowners": "landowners and courtiers", "clergy": "clergy"}
HERD = {"livestock", "horses", "wool"}
PLANT = {"cotton", "spices", "silk", "dyes", "wine", "biotech_flora"}
MINE = {"iron", "copper", "tin", "gold", "silver", "gems", "coal", "oil", "uranium", "rare_earths", "aether_crystals",
        "moonsilver", "exotic_crystals", "helium_ice"}

# notable citizens: (key, requirement, class, female share, weight)
NOTABLES = [
    ("mayor", "town", "elite", 0.3, 1.0), ("innkeeper", None, "merchant", 0.45, 0.9), ("healer", None, "artisan", 0.5, 0.8),
    ("smith", None, "artisan", 0.1, 0.5), ("midwife", "premodern", "artisan", 1.0, 0.4), ("teacher", "letters", "artisan", 0.6, 0.5),
    ("merchant", None, "merchant", 0.35, 0.8), ("priest", "temple", "clergy", 0.35, 0.45), ("harbourmaster", "port", "artisan", 0.2, 0.7),
    ("ship_captain", "port", "merchant", 0.15, 0.8), ("ferryman", "river", "worker", 0.2, 0.5), ("miller", "river", "artisan", 0.3, 0.4),
    ("mine_overseer", "mine", "artisan", 0.15, 1.0), ("guild_master", "guild", "artisan", 0.3, 0.6),
    ("factory_owner", "factory", "merchant", 0.25, 1.0), ("union_leader", "labour", "worker", 0.4, 1.0),
    ("professor", "university", "artisan", 0.45, 1.1), ("lighthouse_keeper", "lighthouse", "worker", 0.3, 1.0),
    ("castellan", "fortress", "elite", 0.2, 0.9), ("market_warden", "market", "artisan", 0.3, 0.8),
    ("editor", "press", "artisan", 0.45, 1.0), ("caravan_master", "desert", "merchant", 0.15, 0.9),
    ("shepherd", "herd", "peasant", 0.3, 0.4), ("fisher", "fish", "peasant", 0.3, 0.5), ("farmer", "village", "peasant", 0.4, 0.8),
    ("judge", "capital", "elite", 0.4, 0.8), ("minister", "capital", "elite", 0.4, 0.9), ("veteran", "war", "worker", 0.15, 0.6),
    ("broker", "exchange", "merchant", 0.35, 0.8), ("station_master", "railway", "artisan", 0.2, 0.8),
    ("scavenger_chief", "salvage", "worker", 0.3, 0.9), ("hedge_mage", "magic", "artisan", 0.5, 0.7),
]


def _occ_label(key: str) -> str:
    return OCC_LABEL.get(key, key.replace("_", " "))


@dataclass
class Society:
    people: list[dict] = field(default_factory=list)
    families: list[dict] = field(default_factory=list)
    migrations: list[dict] = field(default_factory=list)
    communities: list[dict] = field(default_factory=list)
    demographics: dict = field(default_factory=dict)
    classes: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        return {"people": self.people, "families": self.families, "migrations": self.migrations,
                "communities": self.communities, "demographics": self.demographics, "classes": self.classes}

    @classmethod
    def from_json(cls, d: dict) -> "Society":
        return cls(**{k: d.get(k, [] if k in ("people", "families", "migrations", "communities") else {})
                      for k in ("people", "families", "migrations", "communities", "demographics", "classes")})


class _Builder:
    def __init__(self, cfg: WorldConfig, geo, cul, hist: History, pres):
        self.cfg, self.geo, self.cul, self.hist, self.pres = cfg, geo, cul, hist, pres
        self.setting = get_setting(cfg.setting)
        self.T = hist.present_year
        self.era = self.setting.era_at(self.T, self.T)
        self.tech = self.era.tech
        self.rng = Rng(cfg.stage_seed("society"))
        self.people: list[dict] = []
        self.families: list[dict] = []
        self.of_figure: dict[int, int] = {}
        self.alive = sorted(int(k) for k in pres.countries)
        self.S = hist.settlements
        self.F = hist.figures
        self.E = hist.events
        self.detail = 0.6 + cfg.detail * 0.8
        self.reigns: dict[int, list] = defaultdict(list)          # figure -> [(country, from, to, how)]
        for c in hist.countries:
            for r in c.rulers:
                self.reigns[r[0]].append((c.id, r[1], r[2], r[3] if len(r) > 3 else ""))
        self.events_by_country: dict[int, list] = defaultdict(list)
        self.events_at: dict[int, list] = defaultdict(list)
        for ev in self.E:
            for p in ev.participants:
                if p["kind"] == "country":
                    self.events_by_country[p["id"]].append(ev)
            if ev.location and ev.location.get("kind") == "settlement":
                self.events_at[ev.location["id"]].append(ev)
            for sid in ev.data.get("settlements", []) if ev.type == "plague" else []:
                if not ev.location or sid != ev.location.get("id"):
                    self.events_at[sid].append(ev)
        self.pending_spouse: list[tuple[int, int]] = []          # (person, year of the first child needing a partner)
        self.chron: dict[int, list] = defaultdict(list)            # family -> chronicle entries
        self._kids: dict[int, list[int]] | None = None
        self.used_figs: set[int] = set()
        self.work_loc: dict[int, int] = {}
        for ev in self.E:
            if ev.type == "work" and ev.location:
                for pp in ev.participants:
                    if pp["kind"] == "figure":
                        self.work_loc.setdefault(pp["id"], ev.location["id"])

    # ------------------------------------------------------------------ small helpers
    def era_at(self, year: int) -> str:
        return self.setting.era_at(max(0, year), self.T).tech

    def gov_at(self, cid: int, year: int) -> str:
        c = self.hist.countries[cid]
        gov = c.governments[0][0] if c.governments else "chiefdom"
        for g, y, _ in c.governments:
            if y <= year:
                gov = g
        return gov

    def capital_at(self, cid: int, year: int) -> int:
        c = self.hist.countries[cid]
        cap = c.capitals[0][0] if c.capitals else -1
        for s, y, _ in c.capitals:
            if y <= year:
                cap = s
        return cap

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

    def dist(self, a: int, b: int) -> float:
        pa, pb = self.geo.mesh.points[self.S[a].cell], self.geo.mesh.points[self.S[b].cell]
        return math.hypot(pa[0] - pb[0], pa[1] - pb[1])

    def hereditary(self, gov: str) -> bool:
        return GOVERNMENTS.get(gov, {}).get("succession") == "hereditary"

    def death_for(self, born: int, r: Rng, tech: str | None = None, adult: bool = False) -> int | None:
        tech = tech or self.era_at(born)
        if not adult and r.random() < CHILD_DEATH[tech]:
            age = r.randint(0, 12)
        else:
            age = int(r.gauss_clamped(ADULT_DEATH_AGE[tech], 13, 18 if adult else 14, 102))
        died = born + age
        return died if died < self.T else None

    def new_person(self, **kw) -> dict:
        p = {"id": len(self.people), "figure": -1, "family": -1, "sex": "m", "born": 0, "died": None, "death": "",
             "father": -1, "mother": -1, "spouses": [], "cls": "peasant", "occupation": "", "home": -1, "birthplace": -1,
             "culture": 0, "religion": -1, "country": -1, "moves": [], "ties": [], "life": [], "title": "", "notable": "",
             "issue": 0, "line": False}
        p.update(kw)
        if p["birthplace"] < 0:
            p["birthplace"] = p["home"]
        self.people.append(p)
        return p

    def new_family(self, **kw) -> dict:
        f = {"id": len(self.families), "kind": "common", "dynasty": -1, "culture": 0, "religion": -1, "country": -1,
             "seat": -1, "founded": 0, "founder": -1, "origin": {}, "members": [], "head": -1, "status": "flourishing",
             "ended": None, "rivals": [], "marriages": [], "claims": [], "holdings": [], "firm": -1, "faction": -1,
             "name_spec": {}}
        f.update(kw)
        self.families.append(f)
        return f

    def join(self, fam: dict, p: dict) -> None:
        p["family"] = fam["id"]
        fam["members"].append(p["id"])

    def adult_alive(self, p: dict, year: int, lo: int = 16) -> bool:
        return p["born"] + lo <= year and (p["died"] is None or p["died"] >= year)

    def can_die_at(self, p: dict, year: int) -> bool:
        """A person may be moved to die in ``year`` if they were alive then and no child of theirs is born later."""
        if not (p["born"] <= year and (p["died"] is None or p["died"] >= year)) or p["figure"] >= 0:
            return False
        return all(self.people[c]["born"] <= year for c in self.children.get(p["id"], []))

    @property
    def children(self) -> dict[int, list[int]]:
        if self._kids is None:
            out: dict[int, list[int]] = defaultdict(list)
            for p in self.people:
                for par in (p["father"], p["mother"]):
                    if par >= 0:
                        out[par].append(p["id"])
            self._kids = out
        return self._kids

    def set_parent(self, child: dict, parent_id: int, which: str) -> None:
        child[which] = parent_id
        self._kids = None

    def link_child(self, parent: dict, child: dict) -> None:
        self.set_parent(child, parent["id"], "father" if parent["sex"] == "m" else "mother")
        self.pending_spouse.append((parent["id"], child["born"]))

    def life(self, p: dict, year: int, kind: str, **kw) -> None:
        p["life"].append({"year": int(year), "kind": kind, **kw})

    def home_country(self, sid: int, year: int) -> int:
        return self.hist.owner_at(sid, year) if sid >= 0 else -1

    # ------------------------------------------------------------------ 1. figures become people
    def figures(self) -> None:
        for f in self.F:
            home = -1
            if self.reigns.get(f.id):
                cid, start = self.reigns[f.id][0][0], self.reigns[f.id][0][1]
                home = self.capital_at(cid, start)
            if home < 0:
                if f.id in self.work_loc:
                    home = self.work_loc[f.id]
                elif 0 <= f.polity < len(self.hist.countries):
                    home = self.capital_at(f.polity, max(f.born + 25, self.hist.countries[f.polity].founded))
            role = next((r for r in f.roles if r != "heir"), "ruler" if self.reigns.get(f.id) else "")
            cls = ROLE_CLASS.get(role, "elite" if self.reigns.get(f.id) else "artisan")
            p = self.new_person(figure=f.id, sex=f.gender, born=f.born, died=f.died, death=f.death_cause or "",
                                cls=cls, occupation=role or "ruler", home=home, culture=f.culture,
                                religion=self.S[home].religion if home >= 0 else -1,
                                country=f.polity, line=bool(self.reigns.get(f.id)))
            self.of_figure[f.id] = p["id"]

    # ------------------------------------------------------------------ 2. royal houses
    def royal(self) -> None:
        by_dyn: dict[int, list] = defaultdict(list)
        for f in self.F:
            if f.dynasty >= 0:
                by_dyn[f.dynasty].append(f)
        for d in self.hist.dynasties:
            fam = self.new_family(kind="royal", dynasty=d.id, culture=d.culture, country=d.polity,
                                  seat=self.capital_at(d.polity, d.founded), founded=d.founded,
                                  founder=self.of_figure.get(d.founder, -1),
                                  origin={"type": "dynasty", "event": d.origin_event, "figure": d.founder})
            members = sorted(by_dyn.get(d.id, []), key=lambda f: (f.born, f.id))
            for f in members:
                self.join(fam, self.people[self.of_figure[f.id]])
            r = self.rng.child("royal", d.id)
            rulers = sorted([(rg[1], f.id) for f in members for rg in self.reigns.get(f.id, [])])
            for f in members:
                p = self.people[self.of_figure[f.id]]
                if f.parent >= 0 and f.parent in self.of_figure:
                    self.link_child(self.people[self.of_figure[f.parent]], p)
                elif f.id != d.founder:
                    start = min((rg[1] for rg in self.reigns.get(f.id, [])), default=f.born + 30)
                    prev = [fid for y, fid in rulers if y < start and fid != f.id]
                    if not prev:
                        continue
                    anc = self.people[self.of_figure[prev[-1]]]
                    # a cousin succeeds: through a younger sibling of the previous ruler
                    born = min(anc["born"] + r.randint(1, 12), p["born"] - r.randint(18, 30))
                    sib = self.new_person(sex="m" if r.random() > self.setting.female_ruler_share else "f", born=born,
                                          cls="elite", occupation="royal", home=anc["home"], culture=anc["culture"],
                                          religion=anc["religion"], country=anc["country"])
                    d_ = self.death_for(born, r, adult=True)
                    sib["died"] = None if d_ is None else max(d_, p["born"])
                    self.join(fam, sib)
                    self.ensure_parents(anc, fam, r)
                    self.set_parent(sib, anc["father"], "father")
                    self.set_parent(sib, anc["mother"], "mother")
                    self.link_child(sib, p)
            # status: still on a throne, deposed, or ended with its state
            last = max(((rg[2] if rg[2] is not None else self.T + 1), rg[0], rg[3], fid)
                       for f in members for fid in [f.id] for rg in self.reigns.get(f.id, [])) if rulers else None
            if last and last[0] > self.T:
                fam["status"] = "reigning"
                fam["country"] = last[1]
                fam["seat"] = self.capital_at(last[1], self.T)
            elif last:
                fam["status"] = "deposed"
                fam["ended_reign"] = last[0]
                fam["country"] = last[1]
                cause = self.deposition_event(last[1], last[0], d.id)
                fam["deposed_by"] = cause
            fam["line_from"] = last[3] if last else -1

    def deposition_event(self, cid: int, year: int, did: int) -> int:
        """The event that ended a dynasty's rule: a succession crisis, a civil war, a union, a revolution or a conquest."""
        best, gap = -1, 99
        for ev in self.events_by_country.get(cid, []):
            if ev.type in ("succession_crisis", "civil_war", "union", "revolution", "coup", "war", "polity_collapse",
                           "collapse", "submission", "treaty", "reform") and abs(ev.year - year) < gap:
                best, gap = ev.id, abs(ev.year - year)
        return best if gap <= 3 else -1

    def ensure_parents(self, p: dict, fam: dict, r: Rng) -> None:
        if p["father"] >= 0 or p["mother"] >= 0:
            return
        par = self.new_person(sex="m" if r.random() > 0.2 else "f", born=p["born"] - r.randint(20, 36), cls=p["cls"],
                              occupation=p["occupation"] if p["figure"] < 0 else "", home=p["home"], culture=p["culture"],
                              religion=p["religion"], country=p["country"])
        par["died"] = min(self.T - 1, max(p["born"] + 1, par["born"] + int(r.gauss_clamped(55, 10, 30, 90))))
        par["ancestor"] = True
        self.join(fam, par)
        self.link_child(par, p)

    # ------------------------------------------------------------------ lines to the present
    def grow_line(self, fam: dict, start: dict, r: Rng, cls: str, occupation: str, until: int | None = None,
                  extinction: float = 0.06, seat: int | None = None) -> dict:
        """Continue a family from ``start`` by its eldest surviving child, generation by generation, to the present."""
        cur = start
        cur["line"] = True
        until = self.T if until is None else until
        gens = 0
        while True:
            lo = cur["born"] + (20 if cur["sex"] == "m" else 18)
            hi = cur["born"] + (40 if cur["sex"] == "m" else 36)
            if cur["died"] is not None:
                hi = min(hi, cur["died"])
            hi = min(hi, until - 1)
            if hi < lo:
                break
            if gens >= 2 and r.random() < extinction:
                fam["status"] = "extinct"
                fam["ended"] = cur["died"] if cur["died"] is not None else None
                break
            born = r.randint(lo, min(hi, lo + 14))
            tech = self.era_at(born)
            female = self.setting.female_ruler_share if tech in PREMODERN else 0.45
            home = seat if seat is not None else cur["home"]
            child = self.new_person(sex="f" if r.random() < female else "m", born=born, cls=cls, occupation=occupation,
                                    home=home, culture=cur["culture"], religion=cur["religion"],
                                    country=self.home_country(home, born) if home >= 0 else cur["country"], line=True)
            child["died"] = self.death_for(born, r, adult=True)
            self.join(fam, child)
            self.link_child(cur, child)
            cur = child
            gens += 1
        if fam["status"] == "extinct" and fam["ended"] is None:
            fam["status"] = "flourishing"
        return cur

    # ------------------------------------------------------------------ 3. noble houses and great families
    def nobles(self) -> None:
        P = self.pres.countries
        used_seats: set[int] = set()
        used_figs: set[int] = set()
        for fam in self.families:
            if fam["kind"] == "royal" and fam["status"] == "deposed" and str(fam["country"]) in P:
                used_seats.add(fam["seat"])
        for cid in self.alive:
            st = P[str(cid)]
            r = self.rng.child("nobles", cid)
            gov = st["government"]
            n = max(2, min(9, round((1 + len(st.get("provinces", [])) * 0.8 + len(st["settlements"]) / 25) * self.detail)))
            houses: list[dict] = []
            seats = [self.pres.provinces[pv]["seat"] for pv in st.get("provinces", [])] + st["settlements"][:12]
            seats = [s for i, s in enumerate(seats) if s not in seats[:i] and s != st["capital"] and s not in used_seats]
            # deposed native dynasties live on as noble houses
            for fam in self.families:
                if fam["kind"] == "royal" and fam["status"] == "deposed" and fam["country"] == cid and len(houses) < n:
                    houses.append(fam)
            # generals ennobled after their victories
            for f in sorted(self.F, key=lambda f: -f.deeds.get("battles_won", 0)):
                if len(houses) >= n:
                    break
                if f.polity != cid or "general" not in f.roles or f.dynasty >= 0 or not f.deeds.get("battles_won") \
                        or f.born < self.T - 450 or not seats:
                    continue
                battle = next((e for e in self.E if e.type == "battle" and any(pp["kind"] == "figure" and pp["id"] == f.id and
                               pp.get("role") == "victorious commander" for pp in e.participants)), None)
                if battle is None:
                    continue
                seat = seats.pop(0)
                p = self.people[self.of_figure[f.id]]
                fam = self.new_family(kind="noble", culture=f.culture, country=cid, seat=seat, founded=battle.year,
                                      founder=p["id"], origin={"type": "ennobled", "event": battle.id, "figure": f.id})
                self.join(fam, p)
                used_figs.add(f.id)
                houses.append(fam)
                used_seats.add(seat)
            # a cadet branch of the reigning house
            reigning = next((fam for fam in self.families if fam["kind"] == "royal" and fam["status"] == "reigning"
                             and fam["country"] == cid), None)
            if reigning and seats and len(houses) < n and r.random() < 0.8:
                rulers = [self.people[m] for m in reigning["members"] if self.people[m]["figure"] >= 0
                          and self.reigns.get(self.people[m]["figure"]) and self.people[m]["born"] < self.T - 90]
                if rulers:
                    anc = r.choice(rulers[:-1] or rulers)
                    born = anc["born"] + r.randint(22, 38)
                    if born < self.T - 40:
                        seat = seats.pop(0)
                        founder = self.new_person(sex="m", born=born, cls="elite", occupation="lord", home=seat,
                                                  culture=anc["culture"], religion=anc["religion"], country=cid)
                        founder["died"] = self.death_for(born, r, adult=True)
                        self.link_child(anc, founder)
                        fam = self.new_family(kind="noble", culture=anc["culture"], country=cid, seat=seat,
                                              founded=born + 20, founder=founder["id"],
                                              origin={"type": "cadet", "family": reigning["id"], "person": anc["id"]})
                        self.join(fam, founder)
                        houses.append(fam)
                        used_seats.add(seat)
            # seats won in war and granted to a captain
            for seat in list(seats):
                if len(houses) >= n:
                    break
                won = [(y, e) for o, y, e in self.S[seat].owners if o == cid and e >= 0
                       and self.E[e].type in ("war", "treaty", "battle", "union", "submission", "border_settlement")]
                if not won or won[-1][0] < self.T - 500 or r.random() < 0.35:
                    continue
                y, e = won[-1]
                seats.remove(seat)
                founder = self.new_person(sex="m" if r.random() > 0.15 else "f", born=y - r.randint(28, 45), cls="elite",
                                          occupation="captain", home=seat, culture=self.hist.countries[cid].culture,
                                          religion=self.S[seat].religion, country=cid)
                d_ = self.death_for(founder["born"], r, adult=True)
                founder["died"] = None if d_ is None else min(self.T - 1, max(y + 1, d_))
                fam = self.new_family(kind="noble", culture=founder["culture"], country=cid, seat=seat, founded=y,
                                      founder=founder["id"], origin={"type": "granted", "event": e})
                self.join(fam, founder)
                houses.append(fam)
                used_seats.add(seat)
            # old families of the land
            for seat in list(seats):
                if len(houses) >= n:
                    break
                s = self.S[seat]
                seats.remove(seat)
                founded = s.founded if s.founded > self.T - 650 else max(1, self.T - r.randint(250, 600))
                fig = s.founder_figure if s.founder_figure >= 0 and self.F[s.founder_figure].dynasty < 0 \
                    and s.founder_figure not in used_figs and founded == s.founded else -1
                if fig >= 0:
                    founder = self.people[self.of_figure[fig]]
                    used_figs.add(fig)
                else:
                    founder = self.new_person(sex="m" if r.random() > 0.15 else "f", born=founded - r.randint(25, 40),
                                              cls="elite", occupation="landholder", home=seat, culture=s.culture,
                                              religion=s.religion, country=self.home_country(seat, founded))
                    founder["died"] = max(founded + 1, founder["born"] + int(r.gauss_clamped(55, 10, 30, 90)))
                    if founder["died"] >= self.T:
                        founder["died"] = self.T - 1
                fam = self.new_family(kind="noble", culture=s.culture, country=cid, seat=seat, founded=founded,
                                      founder=founder["id"],
                                      origin={"type": "founders" if founded == s.founded and s.founding_event >= 0 else "ancient",
                                              "event": s.founding_event if founded == s.founded else -1})
                self.join(fam, founder)
                houses.append(fam)
                used_seats.add(seat)
            # political families around long-serving leaders of republics
            if not self.hereditary(gov):
                leaders = [(y0, fid) for fid, rgs in self.reigns.items() for (c2, y0, y1, _) in rgs
                           if c2 == cid and self.F[fid].dynasty < 0 and ((y1 or self.T) - y0 >= 8 or y0 >= self.T - 40)]
                for y0, fid in sorted(leaders, reverse=True)[:3]:
                    if fid in used_figs:
                        continue
                    p = self.people[self.of_figure[fid]]
                    fam = self.new_family(kind="political", culture=p["culture"], country=cid, seat=p["home"],
                                          founded=y0, founder=p["id"], origin={"type": "office", "figure": fid})
                    self.join(fam, p)
                    used_figs.add(fid)
                    houses.append(fam)
            for fam in houses:
                if fam["kind"] == "royal":
                    continue
                founder = self.people[fam["founder"]]
                fr = self.rng.child("line", fam["id"])
                occ = {"noble": "lord", "political": "politician"}.get(fam["kind"], "landholder")
                self.grow_line(fam, founder, fr, "elite", occ, extinction=0.04, seat=fam["seat"])
                fam["holdings"] = [fam["seat"]] if fam["seat"] >= 0 else []
        self.used_figs = used_figs

    def deposed_lines(self) -> None:
        for fam in self.families:
            if fam["kind"] != "royal" or fam["status"] != "deposed" or fam.get("line_from", -1) < 0:
                continue
            r = self.rng.child("deposed", fam["id"])
            start = self.people[self.of_figure[fam["line_from"]]]
            since = self.T - fam.get("ended_reign", self.T)
            last = self.grow_line(fam, start, r, "elite", "noble" if str(fam["country"]) in self.pres.countries else "exile",
                                  extinction=min(0.2, 0.03 + since / 4000), seat=fam["seat"])
            if last["died"] is not None and fam["status"] != "extinct" and last["died"] < self.T - 1:
                fam["status"] = "extinct"
                fam["ended"] = last["died"]

    # ------------------------------------------------------------------ 4. merchant, industrial and learned families
    def merchants(self) -> None:
        firms = (self.pres.economy or {}).get("firms", [])
        for fm in firms:
            r = self.rng.child("firm", fm["id"])
            if fm["kind"] == "trading_house" and fm.get("founder", -1) >= 0 and fm["founder"] not in self.used_figs:
                p = self.people[self.of_figure[fm["founder"]]]
                fam = self.new_family(kind="merchant", culture=p["culture"], country=fm["country"], seat=fm["hq"],
                                      founded=fm["founded"], founder=p["id"], firm=fm["id"],
                                      origin={"type": "firm", "firm": fm["id"], "event": fm.get("event", -1)})
                self.join(fam, p)
                self.used_figs.add(fm["founder"])
                self.grow_line(fam, p, r, "merchant", "merchant", extinction=0.08, seat=fm["hq"])
            elif fm["kind"] == "company" and r.random() < 0.7:
                y = fm["founded"]
                s = self.S[fm["hq"]]
                founder = self.new_person(sex="m" if r.random() > 0.25 else "f", born=y - r.randint(26, 45), cls="merchant",
                                          occupation="industrialist", home=fm["hq"], culture=s.culture, religion=s.religion,
                                          country=fm["country"])
                founder["died"] = self.death_for(founder["born"], r, adult=True)
                if founder["died"] is not None and founder["died"] <= y:
                    founder["died"] = min(self.T - 1, y + r.randint(3, 30))
                fam = self.new_family(kind="industrial", culture=s.culture, country=fm["country"], seat=fm["hq"],
                                      founded=y, founder=founder["id"], firm=fm["id"],
                                      origin={"type": "company", "firm": fm["id"], "event": fm.get("event", -1)})
                self.join(fam, founder)
                self.grow_line(fam, founder, r, "merchant", "industrialist", extinction=0.05, seat=fm["hq"])

    def learned(self) -> None:
        """Families for thinkers, captains, explorers, prophets and rebels: parents, and for some a line to today."""
        for f in self.F:
            if f.dynasty >= 0 or f.id in self.used_figs:
                continue
            p = self.people[self.of_figure[f.id]]
            notable_role = set(f.roles) & (LEARNED | {"general", "explorer", "prophet", "reformer", "rebel", "pretender", "merchant"})
            if not notable_role:
                continue
            r = self.rng.child("learned", f.id)
            kind = "gentry" if p["cls"] in ("elite", "merchant", "clergy") else "common"
            fam = self.new_family(kind=kind, culture=f.culture, country=f.polity, seat=p["home"], founded=f.born - 25,
                                  origin={"type": "kin", "figure": f.id})
            father = self.new_person(sex="m", born=f.born - r.randint(22, 40), cls=p["cls"] if kind == "gentry" else "artisan",
                                     occupation=self.parent_trade(p, r), home=p["home"], culture=f.culture,
                                     religion=p["religion"], country=p["country"])
            father["died"] = min(self.T - 1, max(f.born + 1, father["born"] + int(r.gauss_clamped(ADULT_DEATH_AGE[self.era_at(f.born)], 10, 30, 90))))
            fam["founder"] = father["id"]
            self.join(fam, father)
            self.join(fam, p)
            self.link_child(father, p)
            if f.died is not None and f.died < self.T - 40 and r.random() < 0.35 and p["home"] >= 0 \
                    and self.S[p["home"]].ruined is None:
                self.grow_line(fam, p, r, p["cls"], "", extinction=0.05, seat=p["home"])
            self.used_figs.add(f.id)

    def parent_trade(self, p: dict, r: Rng) -> str:
        tech = self.era_at(p["born"])
        if p["cls"] == "elite":
            return r.choice(["landholder", "knight", "officer"] if tech in PREMODERN else ["officer", "landowner", "official"])
        if p["cls"] == "clergy":
            return r.choice(["priest", "scribe", "teacher"])
        if p["cls"] == "merchant":
            return r.choice(["merchant", "shopkeeper", "moneylender"] if tech in PREMODERN else ["merchant", "lawyer", "doctor"])
        return r.choice(["weaver", "smith", "farmer", "potter", "carpenter", "fisher"] if tech in PREMODERN
                        else ["factory worker", "clerk", "farmer", "mechanic", "teacher"])

    # ------------------------------------------------------------------ marriages
    def alliances(self) -> None:
        dyn_family = {fam["dynasty"]: fam for fam in self.families if fam["kind"] == "royal"}
        for ev in self.E:
            if ev.type != "marriage_alliance":
                continue
            ds = ev.data.get("dynasties", [])
            monarchs = [pp["id"] for pp in ev.participants if pp["kind"] == "figure"]
            if len(ds) < 2 or len(monarchs) < 2 or ds[0] not in dyn_family or ds[1] not in dyn_family or ds[0] == ds[1]:
                continue
            r = self.rng.child("alliance", ev.id)
            fa, fb = dyn_family[ds[0]], dyn_family[ds[1]]
            ma, mb = self.people[self.of_figure[monarchs[0]]], self.people[self.of_figure[monarchs[1]]]
            a = self.bride_or_groom(fa, ma, ev.year, None, r)
            b = self.bride_or_groom(fb, mb, ev.year, "f" if a["sex"] == "m" else "m", r)
            self.marry(a, b, ev.year, ev.id)

    def bride_or_groom(self, fam: dict, monarch: dict, year: int, sex: str | None, r: Rng) -> dict:
        kids = [self.people[c] for c in self.children.get(monarch["id"], [])]
        for c in sorted(kids, key=lambda c: c["born"]):
            if (sex is None or c["sex"] == sex) and not c["spouses"] and 15 <= year - c["born"] <= 40 \
                    and (c["died"] is None or c["died"] > year):
                return c
        born = year - r.randint(16, 24)
        if born < monarch["born"] + 17:
            born = monarch["born"] + 17
        sex = sex or ("f" if r.random() < 0.5 else "m")
        c = self.new_person(sex=sex, born=born, cls="elite", occupation="royal", home=monarch["home"],
                            culture=monarch["culture"], religion=monarch["religion"], country=monarch["country"])
        c["died"] = self.death_for(born, r, adult=True)
        if c["died"] is not None and c["died"] <= year:
            c["died"] = min(self.T - 1, year + r.randint(2, 40))
        self.join(fam, c)
        self.link_child(monarch, c)
        return c

    def marry(self, a: dict, b: dict, year: int, event: int = -1) -> None:
        a["spouses"].append([b["id"], int(year), event])
        b["spouses"].append([a["id"], int(year), event])
        fa, fb = a["family"], b["family"]
        if fa >= 0 and fb >= 0 and fa != fb:
            for x, y, p, q in ((fa, fb, a, b), (fb, fa, b, a)):
                self.families[x]["marriages"].append({"family": y, "year": int(year), "event": event, "a": p["id"], "b": q["id"]})

    def marriages(self) -> None:
        """Give every parent a partner and every couple their other children, in order of time: an unmarried son or
        daughter of another family of the same rank where one is of age (so houses intermarry), otherwise someone new."""
        firsts: dict[int, int] = {}
        for pid, born in self.pending_spouse:
            firsts[pid] = min(firsts.get(pid, born), born)
        pool: dict[tuple, list[dict]] = defaultdict(list)

        def eligible(q: dict) -> bool:
            return not q["spouses"] and not q["line"] and q["figure"] < 0 and q["cls"] in ("elite", "merchant") \
                and (q["died"] is None or q["died"] - q["born"] >= 18) and not q.get("spouse_only")

        for p in self.people:
            if eligible(p):
                pool[(p["cls"], p["sex"])].append(p)
        cap: Counter = Counter()
        self.equal_match = lambda a, b: (RANK.get(a, 0) >= 3 and RANK.get(b, 0) >= 2) or (RANK.get(a, 0) == 2 and RANK.get(b, 0) >= 1) \
            or (RANK.get(a, 0) <= 1 and RANK.get(b, 0) <= 2)
        for pid in sorted(firsts, key=lambda k: (firsts[k], k)):
            p = self.people[pid]
            year = firsts[pid]
            r = self.rng.child("spouse", pid)
            partner = next((self.people[s_] for s_, _, _ in p["spouses"] if self.fits_partner(p, self.people[s_], year)), None)
            if partner is None:
                want = "f" if p["sex"] == "m" else "m"
                if p["cls"] in ("elite", "merchant") and r.random() < 0.8:
                    mine = self.families[p["family"]]["kind"] if p["family"] >= 0 else "common"
                    cands = [q for q in pool[(p["cls"], want)] if not q["spouses"] and q["family"] != p["family"]
                             and self.equal_match(mine, self.families[q["family"]]["kind"] if q["family"] >= 0 else "common")
                             and self.fits_partner(p, q, year) and (q["country"] == p["country"] or r.random() < 0.15)]
                    if cands:
                        partner = min(cands, key=lambda q: (abs(q["born"] - p["born"]), q["id"]))
                if partner is None:
                    lo = year - (44 if want == "f" else 55)
                    hi = year - (17 if want == "f" else 18)
                    born = max(lo, min(hi, p["born"] + r.randint(-8, 8) + (3 if want == "m" else -2)))
                    partner = self.new_person(sex=want, born=born, cls=p["cls"], occupation="", home=p["home"],
                                              culture=p["culture"], religion=p["religion"], country=p["country"])
                    partner["died"] = self.death_for(born, r, adult=True)
                    if partner["died"] is not None and partner["died"] < year:
                        partner["died"] = min(self.T - 1, year + r.randint(1, 30))
                    partner["spouse_only"] = True
                married = max(p["born"], partner["born"]) + 17
                married = max(married, year - r.randint(1, 4))
                married = min(married, year)
                self.marry(p, partner, married)
            self.more_children(p, partner, year, r, cap, pool, eligible)
        # a child with one recorded parent belongs to the couple
        spouse_at: dict[int, list] = defaultdict(list)
        for p in self.people:
            for s_, y, _ in p["spouses"]:
                spouse_at[p["id"]].append((y, s_))
        for c in self.people:
            if c["father"] >= 0 and c["mother"] < 0:
                self.set_parent(c, self.partner_at(c["father"], c["born"], spouse_at), "mother")
            elif c["mother"] >= 0 and c["father"] < 0:
                self.set_parent(c, self.partner_at(c["mother"], c["born"], spouse_at), "father")

    def more_children(self, p: dict, partner: dict, year: int, r: Rng, cap: Counter, pool, eligible) -> None:
        """Brothers and sisters of the recorded children; older generations keep a count only."""
        if not (p["line"] or p.get("wants_children") or (p["figure"] >= 0 and self.reigns.get(p["figure"]))):
            return
        fam = p["family"]
        if fam < 0:
            return
        mine = self.children.get(p["id"], [])
        tech = self.era_at(year)
        total = int(r.gauss_clamped(CHILDREN[tech], 1.3, 0 if p.get("wants_children") else 1, 9))
        extra = total - len(mine)
        if extra <= 0:
            return
        if year < self.T - 230 or cap[fam] > 45 * self.detail:
            p["issue"] = extra
            return
        mother = p if p["sex"] == "f" else partner
        father = partner if p["sex"] == "f" else p
        lo = max(year - 2, mother["born"] + 16)
        hi = min(mother["born"] + 44, (father["died"] + 1) if father["died"] is not None else self.T - 1,
                 mother["died"] if mother["died"] is not None else self.T - 1, self.T - 1)
        if hi < lo:
            return
        for k in range(extra):
            born = r.randint(lo, hi)
            c = self.new_person(sex="m" if r.random() < 0.5 else "f", born=born, cls=p["cls"], occupation="",
                                home=p["home"], culture=p["culture"], religion=p["religion"],
                                country=self.home_country(p["home"], born) if p["home"] >= 0 else p["country"])
            c["died"] = self.death_for(born, r)
            self.set_parent(c, father["id"], "father")
            self.set_parent(c, mother["id"], "mother")
            self.join(self.families[fam], c)
            cap[fam] += 1
            if eligible(c):
                pool[(c["cls"], c["sex"])].append(c)

    def fits_partner(self, p: dict, q: dict, year: int) -> bool:
        mother = q if q["sex"] == "f" else p
        if not (16 <= year - mother["born"] <= 44):
            return False
        return abs(q["born"] - p["born"]) <= 14 and q["born"] + 16 <= year and (q["died"] is None or q["died"] >= year)

    def partner_at(self, pid: int, year: int, spouse_at) -> int:
        best = -1
        for y, s in sorted(spouse_at.get(pid, [])):
            q = self.people[s]
            if y <= year and q["born"] + 15 <= year and (q["died"] is None or q["died"] >= year - 1):
                best = s
        if best < 0 and spouse_at.get(pid):
            best = sorted(spouse_at[pid])[0][1]
        return best

    # ------------------------------------------------------------------ 5. notable citizens
    def notables(self, migrations: list[dict]) -> None:
        P = self.pres.countries
        sett = self.pres.settlements
        outlets_at: dict[int, list] = defaultdict(list)
        factions_in: dict[int, list] = defaultdict(list)
        for fa in self.pres.factions:
            base = fa.get("base") or {}
            if "settlement" in base:
                factions_in[base["settlement"]].append(fa)
            if "province" in base:
                for sid in self.pres.provinces[base["province"]].get("settlements", []):
                    factions_in[sid].append(fa)
            if fa["kind"] in ("labour", "merchants", "reformers", "royalists", "ruling_party", "establishment"):
                factions_in[("country", fa["country"])].append(fa)
        arrivals: dict[int, list] = defaultdict(list)
        for m in migrations:
            if m.get("to_settlement", -1) >= 0 and m["year"] >= self.T - 70:
                arrivals[m["to_settlement"]].append(m)
        descendants: dict[int, list] = defaultdict(list)
        for p in self.people:
            if p["died"] is None and p["born"] <= self.T - 22 and p["figure"] < 0 and p["family"] >= 0 \
                    and self.families[p["family"]]["kind"] in ("gentry", "common") and p["home"] >= 0:
                descendants[p["home"]].append(p)
        towns = []
        for cid in self.alive:
            st = P[str(cid)]
            towns += st["settlements"][: max(3, round(len(st["settlements"]) * 0.35 * self.detail))]
        towns = sorted(set(towns), key=lambda s: -self.S[s].population)[: round(90 * self.detail)]
        wars = {cid: [e for e in self.events_by_country.get(cid, []) if e.type == "battle" and e.year >= self.T - 60]
                for cid in self.alive}
        for sid in towns:
            s = self.S[sid]
            st = sett.get(str(sid), {})
            cid = s.owners[-1][0]
            if str(cid) not in P:
                continue
            r = self.rng.child("notables", sid)
            tier = st.get("tier", "village")
            tiers = [t for t, _ in self.setting.tiers]
            rank = tiers.index(tier) if tier in tiers else 0
            k = max(1, min(6, rank + (1 if st.get("capital_of", -1) >= 0 else 0) + r.randint(0, 1)))
            have = self.requirements(sid, st, cid, wars, rank)
            rows = [row for row in NOTABLES if row[1] is None or row[1] in have]
            weights = [row[4] * (1.6 if row[1] not in (None, "town", "village", "premodern") else 1.0) for row in rows]
            chosen = [(key, cls, fem, w) for key, _, cls, fem, w in r.sample_weighted(rows, weights, k)]
            people_here: list[dict] = []
            for key, cls, fem, _ in chosen:
                age = r.randint(26, 74) if key not in ("veteran",) else r.randint(30, 80)
                born = self.T - age
                p = self.new_person(sex="f" if r.random() < fem else "m", born=born, cls=cls, occupation=key, notable=key,
                                    home=sid, culture=s.culture, religion=s.religion, country=cid)
                hooks = self.notable_hooks(p, sid, cid, r, arrivals, descendants, factions_in, wars, outlets_at)
                if p["family"] < 0:
                    fam = self.new_family(kind="common" if cls in ("worker", "peasant", "artisan") else "gentry",
                                          culture=p["culture"], country=cid, seat=sid, founded=born - 30,
                                          origin={"type": "townsfolk"})
                    self.join(fam, p)
                    fam["founder"] = p["id"]
                if hooks == 0 and r.random() < 0.6:
                    # a tie to the town's own past: born in the year of a great event there
                    evs = [e for e in self.events_at.get(sid, []) if born + 4 <= e.year <= born + 12]
                    if evs:
                        e = r.choice(evs)
                        self.life(p, e.year, "witnessed", event=e.id)
                people_here.append(p)
                if r.random() < 0.75 and age >= 24:
                    self.pending_spouse.append((p["id"], min(self.T - 1, born + r.randint(22, 34))))
                    p["wants_children"] = True
            # friends and rivals among the town's notables
            for i, a in enumerate(people_here):
                for b in people_here[i + 1:]:
                    x = r.random()
                    same = ROLE_GROUP.get(a["occupation"]) == ROLE_GROUP.get(b["occupation"])
                    if x < (0.35 if same else 0.12):
                        self.tie(a, b, "rival", max(a["born"], b["born"]) + r.randint(20, 30))
                    elif x < (0.47 if same else 0.26):
                        self.tie(a, b, "friend", max(a["born"], b["born"]) + r.randint(10, 25))
                    elif abs(a["born"] - b["born"]) >= 18 and a["occupation"] == b["occupation"]:
                        old, young = (a, b) if a["born"] < b["born"] else (b, a)
                        self.tie(old, young, "mentor", young["born"] + 18)

    def requirements(self, sid: int, st: dict, cid: int, wars, rank: int) -> set[str]:
        s = self.S[sid]
        tech = self.tech
        have = {"town"} if rank >= 1 else {"village"}
        have.add("premodern" if tech in PREMODERN else "modern")
        if st.get("port"):
            have.add("port")
        if "river" in s.factors or "confluence" in s.factors or "river_mouth" in s.factors:
            have.add("river")
        res = set(st.get("resources", []))
        if res & MINE:
            have.add("mine")
        if res & HERD:
            have.add("herd")
        if "fish" in res or "coast" in s.factors:
            have.add("fish")
        if "salvage" in res or "scrap" in res or tech == "post_collapse":
            have.add("salvage")
        if "magic" in self.setting.special:
            have.add("magic")
        if self.geo.precipitation[s.cell] < 400:
            have.add("desert")
        for lid in s.landmarks:
            lm = self.hist.landmarks[lid]
            if lm.status != "standing":
                continue
            t = lm.type
            if t in ("temple", "cathedral", "shrine", "monastery"):
                have.add("temple")
            if t in ("university", "academy", "observatory", "library", "research_station"):
                have.add("university")
            if t in ("lighthouse",):
                have.add("lighthouse")
            if t in ("fortress", "castle", "citadel"):
                have.add("fortress")
            if t in ("market",):
                have.add("market")
            if t in ("exchange",):
                have.add("exchange")
            if t in ("railway_station",):
                have.add("railway")
        if not s.landmarks or "temple" not in have:
            if self.S[sid].population > 3000:
                have.add("temple")
        if st.get("capital_of", -1) >= 0:
            have.add("capital")
        if LITERACY[tech] >= 0.2:
            have.add("letters")
        if tech in ("early_modern", "industrial", "modern", "future"):
            have.add("press")
        ind = " ".join(st.get("industries", []))
        if tech in ("ancient", "medieval", "early_modern") and rank >= 1:
            have.add("guild")
        if tech in ("industrial", "modern", "future") and ("manufactur" in ind or "industry" in ind or self.S[sid].population > 50000):
            have.add("factory")
        if any(fa["kind"] == "labour" and fa["country"] == cid for fa in self.pres.factions):
            have.add("labour")
        if wars.get(cid):
            have.add("war")
        return have

    def notable_hooks(self, p, sid, cid, r, arrivals, descendants, factions_in, wars, outlets_at) -> int:
        hooks = 0
        born = p["born"]
        # came here with a migration
        cands = [m for m in arrivals.get(sid, []) if born <= m["year"] <= born + 50]
        if cands and r.random() < 0.45:
            m = r.choice(cands)
            src = m.get("from_settlement", -1)
            p["culture"] = m["culture"]
            if m.get("religion", -1) >= 0:
                p["religion"] = m["religion"]
            if src >= 0:
                p["birthplace"] = src
            p["moves"].append([m["year"], src, sid, m["kind"], m.get("event", -1), m["id"]])
            hooks += 1
        # descended from a famous person of the town
        fits = [d for d in descendants.get(sid, []) if d["born"] + 18 <= born <= d["born"] + 42
                and (d["sex"] == "m" or born <= d["born"] + 40)]
        if fits and r.random() < 0.5:
            d = r.choice(fits)
            fam = self.families[d["family"]]
            # the notable is a child of the family's living line, not a stranger
            self.join(fam, p)
            self.link_child(d, p)
            self.life(p, born, "descendant", figure=fam["origin"].get("figure", -1))
            hooks += 1
        # survived a calamity or a siege at home
        evs = [e for e in self.events_at.get(sid, []) if (e.type in DISASTERS or (e.type == "battle" and e.data.get("sacked")))
               and born <= e.year <= self.T]
        if evs and r.random() < 0.6:
            e = r.choice(evs)
            self.life(p, e.year, "survived", event=e.id, age=e.year - born)
            hooks += 1
        # fought in the country's wars
        bts = [e for e in wars.get(cid, []) if 17 <= e.year - born <= 45]
        if bts and (p["occupation"] == "veteran" or (p["sex"] == "m" or self.tech in ("modern", "future")) and r.random() < 0.35):
            e = r.choice(bts)
            side = "victor" if e.data.get("victor") == cid else "defeated"
            self.life(p, e.year, "fought", event=e.id, side=side)
            hooks += 1
        # a voice in local politics
        fas = factions_in.get(sid, []) + factions_in.get(("country", cid), [])
        match = {"union_leader": "labour", "merchant": "merchants", "guild_master": "guild", "factory_owner": "merchants",
                 "priest": "clergy", "professor": "reformers", "minister": "ruling_party", "mayor": None}
        want = match.get(p["occupation"], "")
        fa = next((f for f in fas if want and f["kind"] == want), None) or \
            (next((f for f in fas if f["kind"] in ("separatists", "religious_minority", "revanchists", "monarchists")), None)
             if r.random() < 0.3 else None)
        if fa:
            p["faction"] = fa["id"]
            hooks += 1
        # students of a learned figure of the same country
        if p["occupation"] in ("professor", "healer", "teacher", "editor") and r.random() < 0.5:
            masters = [f for f in self.F if LEARNED & set(f.roles) and f.polity == cid and f.born + 40 <= born + 20 <= f.born + 75
                       and (f.died is None or f.died >= born + 16)]
            if masters:
                m = r.choice(masters)
                self.tie(self.people[self.of_figure[m.id]], p, "mentor", born + 18)
                hooks += 1
        return hooks

    def tie(self, a: dict, b: dict, kind: str, since: int, event: int = -1) -> None:
        back = {"mentor": "student", "patron": "protégé"}.get(kind, kind)
        if any(t[1] == b["id"] for t in a["ties"]):
            return
        a["ties"].append([kind, b["id"], int(since), event])
        b["ties"].append([back, a["id"], int(since), event])

    # ------------------------------------------------------------------ 6. relationships among historical figures
    def figure_ties(self) -> None:
        P = self.people
        seen: set[tuple] = set()
        for ev in self.E:
            if ev.type == "battle":
                w = next((pp["id"] for pp in ev.participants if pp.get("role") == "victorious commander"), -1)
                l = next((pp["id"] for pp in ev.participants if pp.get("role") == "defeated commander"), -1)
                if w >= 0 and l >= 0 and (min(w, l), max(w, l)) not in seen:
                    seen.add((min(w, l), max(w, l)))
                    self.tie(P[self.of_figure[w]], P[self.of_figure[l]], "rival", ev.year, ev.id)
            elif ev.type == "civil_war":
                inc = next((pp["id"] for pp in ev.participants if pp.get("role") == "incumbent"), -1)
                pre = next((pp["id"] for pp in ev.participants if pp.get("role") == "pretender"), -1)
                if inc >= 0 and pre >= 0:
                    self.tie(P[self.of_figure[inc]], P[self.of_figure[pre]], "rival", ev.year, ev.id)
            elif ev.type in ("landmark_built", "settlement_founded"):
                patron = next((pp["id"] for pp in ev.participants if pp["kind"] == "figure" and pp.get("role") == "patron"), -1)
                for pp in ev.participants:
                    if pp["kind"] == "figure" and pp.get("role") in ("architect", "explorer") and patron >= 0 and pp["id"] != patron:
                        self.tie(P[self.of_figure[patron]], P[self.of_figure[pp["id"]]], "patron", ev.year, ev.id)
            elif ev.type == "alliance":
                rulers = [pp["id"] for pp in ev.participants if pp["kind"] == "figure"]
                if len(rulers) >= 2:
                    self.tie(P[self.of_figure[rulers[0]]], P[self.of_figure[rulers[1]]], "friend", ev.year, ev.id)
        for lm in self.hist.landmarks:
            if lm.architect >= 0 and lm.builder_figure >= 0 and lm.architect != lm.builder_figure:
                self.tie(P[self.of_figure[lm.builder_figure]], P[self.of_figure[lm.architect]], "patron", lm.built, lm.event)
        # masters and students among the learned of one country
        learned = sorted((f for f in self.F if LEARNED & set(f.roles)), key=lambda f: f.born)
        for f in learned:
            r = self.rng.child("mentor", f.id)
            masters = [m for m in learned if m.id != f.id and m.polity == f.polity and 20 <= f.born - m.born <= 50
                       and (m.died is None or m.died >= f.born + 18) and (set(m.roles) & set(f.roles) or r.random() < 0.3)]
            if masters and r.random() < 0.55:
                m = max(masters, key=lambda m: (len(set(m.roles) & set(f.roles)), m.born))
                self.tie(P[self.of_figure[m.id]], P[self.of_figure[f.id]], "mentor", f.born + 18)
            rivals = [m for m in learned if m.id < f.id and m.polity != f.polity and abs(m.born - f.born) <= 10
                      and set(m.roles) & set(f.roles)]
            if rivals and r.random() < 0.25:
                self.tie(P[self.of_figure[f.id]], P[self.of_figure[r.choice(rivals).id]], "rival", f.born + 30)

    # ------------------------------------------------------------------ 7. families in history
    def chronicles(self, migrations: list[dict]) -> None:
        kids = self.children
        for fam in self.families:
            if fam["kind"] in ("common",) and fam["origin"].get("type") == "townsfolk":
                continue
            r = self.rng.child("chronicle", fam["id"])
            members = [self.people[m] for m in fam["members"]]
            entries = self.chron[fam["id"]]
            o = fam["origin"]
            entries.append({"year": fam["founded"], "kind": "origin", "type": o.get("type"), "event": o.get("event", -1),
                            "person": fam["founder"], "figure": o.get("figure", -1), "firm": o.get("firm", -1),
                            "family": o.get("family", -1)})
            if fam["kind"] not in ("royal", "noble", "political", "merchant", "industrial"):
                continue
            seat = fam["seat"]
            country_then = (lambda y: self.home_country(seat, y)) if seat >= 0 else (lambda y: fam["country"])
            fought = 0
            # battles of the family's country
            for ev in sorted({e.id: e for c in {country_then(y) for y in range(fam["founded"], self.T + 1, 25)} if c >= 0
                              for e in self.events_by_country.get(c, [])}.values(), key=lambda e: e.year):
                if ev.year < fam["founded"]:
                    continue
                c = country_then(ev.year)
                if ev.type == "battle" and fought < 3 and fam["kind"] in ("royal", "noble") and \
                        any(pp["kind"] == "country" and pp["id"] == c for pp in ev.participants) and r.random() < 0.18:
                    fighters = [m for m in members if self.adult_alive(m, ev.year, 17) and ev.year - m["born"] <= 50
                                and (m["sex"] == "m" or self.era_at(ev.year) in ("modern", "future"))]
                    if fighters:
                        m = r.choice(fighters)
                        side = "victor" if ev.data.get("victor") == c else "defeated"
                        killed = side == "defeated" and r.random() < 0.3 and self.can_die_at(m, ev.year) and not m["line"]
                        if killed:
                            m["died"], m["death"] = ev.year, "battle"
                        self.life(m, ev.year, "fought", event=ev.id, side=side, killed=killed)
                        entries.append({"year": ev.year, "kind": "fought", "event": ev.id, "person": m["id"], "side": side,
                                        "killed": killed})
                        fought += 1
                elif ev.type == "civil_war" and fam["kind"] in ("noble", "royal"):
                    if c < 0 or not any(pp["kind"] == "country" and pp["id"] == c for pp in ev.participants):
                        continue
                    outcome = ev.data.get("outcome", "")
                    crowned = fam["kind"] == "royal" and any(
                        cc == c and y0 <= ev.year <= (y1 if y1 is not None else self.T)
                        for m in fam["members"] if self.people[m]["figure"] >= 0
                        for cc, y0, y1, _ in self.reigns.get(self.people[m]["figure"], []))
                    if crowned:
                        side = "crown"
                    else:
                        side = "loyalist" if r.random() < 0.55 else "rebel"
                    won = (side == "rebel") == (outcome in ("usurpation", "secession"))
                    entries.append({"year": ev.year, "kind": "civil_war", "event": ev.id, "side": side, "won": won,
                                    "outcome": outcome})
                elif ev.type in GOV_CHANGE and fam["kind"] == "noble":
                    g = self.gov_at(c, ev.year)
                    prev = self.gov_at(c, ev.year - 1)
                    if self.hereditary(prev) and not self.hereditary(g):
                        entries.append({"year": ev.year, "kind": "lost_privileges", "event": ev.id})
                    elif not self.hereditary(prev) and self.hereditary(g):
                        entries.append({"year": ev.year, "kind": "restored", "event": ev.id})
                elif ev.type == "economic_crisis" and fam["kind"] in ("merchant", "industrial") and r.random() < 0.6:
                    entries.append({"year": ev.year, "kind": "crisis", "event": ev.id, "survived": r.random() < 0.8})
                elif ev.type == "discovery" and ev.location and ev.location.get("id") == seat:
                    entries.append({"year": ev.year, "kind": "enriched", "event": ev.id})
            # calamities at the seat
            if seat >= 0:
                for ev in self.events_at.get(seat, []):
                    if ev.year < fam["founded"]:
                        continue
                    if ev.type in DISASTERS:
                        victims = [m for m in members if self.can_die_at(m, ev.year) and not m["line"]
                                   and (ev.year - m["born"] < 12 or ev.year - m["born"] > 50 or r.random() < 0.3)]
                        dead = r.sample(victims, min(len(victims), r.randint(0, 2))) if victims and r.random() < 0.6 else []
                        for m in dead:
                            m["died"], m["death"] = ev.year, ev.type
                        if dead or r.random() < 0.35:
                            entries.append({"year": ev.year, "kind": "calamity", "event": ev.id, "dead": [m["id"] for m in dead]})
                    elif ev.type == "battle" and ev.data.get("sacked"):
                        entries.append({"year": ev.year, "kind": "sacked", "event": ev.id})
                # conquest of the seat: submit or flee
                owners = [(o, y, e) for o, y, e in self.S[seat].owners if y > fam["founded"]]
                prev_owner = self.home_country(seat, fam["founded"])
                for o, y, e in owners:
                    if o == prev_owner or o < 0:
                        prev_owner = o if o >= 0 else prev_owner
                        continue
                    still = sorted(sid for sid in range(len(self.S)) if sid != seat and self.S[sid].founded <= y
                                   and (self.S[sid].ruined is None or self.S[sid].ruined > y)
                                   and self.hist.owner_at(sid, y) == prev_owner) if prev_owner >= 0 else []
                    if still and r.random() < 0.4 and fam["kind"] in ("noble", "merchant", "royal"):
                        dest = min(still, key=lambda sid: (self.dist(seat, sid), sid))
                        entries.append({"year": y, "kind": "fled", "event": e, "from": seat, "to": dest, "country": prev_owner})
                        movers = [m for m in members if self.adult_alive(m, y, 0)]
                        for m in movers:
                            m["moves"].append([y, seat, dest, "fled", e, -1])
                        for m in members:
                            if m["born"] > y:
                                m["home"] = dest
                                m["birthplace"] = dest
                        migrations.append({"id": len(migrations), "kind": "exiles", "from_settlement": seat, "to_settlement": dest,
                                           "from_country": o, "to_country": prev_owner, "culture": fam["culture"],
                                           "religion": fam["religion"], "people": max(20, 10 * len(movers)), "year": y,
                                           "end_year": y, "event": e, "status": "historic", "family": fam["id"]})
                        seat = dest
                        fam["seat"] = dest
                        fam["holdings"] = [dest]
                    else:
                        entries.append({"year": y, "kind": "submitted", "event": e, "country": o})
                        prev_owner = o
                fam["country"] = self.home_country(fam["seat"], self.T) if fam["seat"] >= 0 else fam["country"]
            # endowments
            for lid in (self.S[seat].landmarks if seat >= 0 else []):
                lm = self.hist.landmarks[lid]
                if lm.built >= fam["founded"] and (self.of_figure.get(lm.builder_figure, -1) in fam["members"]
                                                   or (fam["kind"] in ("noble", "merchant") and r.random() < 0.25)):
                    patron = next((m for m in members if self.adult_alive(m, lm.built, 25)), None)
                    if patron:
                        entries.append({"year": lm.built, "kind": "endowed", "landmark": lid, "person": patron["id"],
                                        "event": lm.event})
            # marriages
            for mg in fam["marriages"]:
                entries.append({"year": mg["year"], "kind": "married", "family": mg["family"], "event": mg["event"],
                                "person": mg["a"], "spouse": mg["b"]})
            # royal end of reign
            if fam["kind"] == "royal" and fam["status"] in ("deposed", "extinct") and fam.get("ended_reign"):
                entries.append({"year": fam["ended_reign"], "kind": "lost_throne", "event": fam.get("deposed_by", -1),
                                "country": fam["country"]})
            if fam["status"] == "extinct" and fam["ended"]:
                entries.append({"year": fam["ended"], "kind": "extinct"})
        # keep the chronicles readable
        limit = {"married": 3, "civil_war": 2, "fought": 3, "calamity": 2, "endowed": 2, "submitted": 2, "crisis": 2,
                 "sacked": 1, "fled": 2, "lost_privileges": 1, "restored": 1}
        priority = {"origin": 0, "lost_throne": 1, "extinct": 1, "fled": 2, "civil_war": 3, "married": 4, "fought": 5,
                    "submitted": 5, "lost_privileges": 5, "restored": 5, "sacked": 6, "calamity": 6, "crisis": 6,
                    "enriched": 6, "endowed": 7}
        great = {"royal", "noble"}
        for fid, entries in self.chron.items():
            seen: set = set()
            uniq = []
            lost = {e.get("event", -1) for e in entries if e["kind"] == "lost_throne"}
            for e in entries:
                if e["kind"] in ("civil_war", "submitted") and e.get("event", -1) in lost and e.get("event", -1) >= 0:
                    continue
                key = (e["kind"], e.get("event", -1), e.get("person", -1), e.get("family", -1))
                if key not in seen:
                    seen.add(key)
                    uniq.append(e)

            def rank(e):
                if e["kind"] == "married":
                    other = self.families[e["family"]] if e.get("family", -1) >= 0 else None
                    return (0 if e.get("event", -1) >= 0 else 1 if other and other["kind"] in great else 2, -e["year"])
                return (0 if e.get("event", -1) >= 0 else 1, -e["year"])

            picked: list = []
            per: Counter = Counter()
            for e in sorted(uniq, key=lambda e: (priority.get(e["kind"], 8), rank(e))):
                if per[e["kind"]] >= limit.get(e["kind"], 3) or len(picked) >= 12:
                    continue
                per[e["kind"]] += 1
                picked.append(e)
            self.families[fid]["chronicle"] = sorted(picked, key=lambda e: (e["year"], e["kind"] != "origin"))
        for fam in self.families:
            fam.setdefault("chronicle", [])

    def rivalries_and_claims(self) -> None:
        fams = self.families
        by_country: dict[int, list] = defaultdict(list)
        for f in fams:
            if f["kind"] in ("royal", "noble", "political", "merchant", "industrial") and f["status"] != "extinct":
                by_country[f["country"]].append(f)
        # opposite sides of a civil war
        sides: dict[int, dict[str, list]] = defaultdict(lambda: defaultdict(list))
        for f in fams:
            for e in f.get("chronicle", []):
                if e["kind"] == "civil_war":
                    sides[e["event"]][e["side"]].append(f["id"])
        for eid, s in sorted(sides.items()):
            for a in s.get("loyalist", [])[:2]:
                for b in s.get("rebel", [])[:2]:
                    self.rival(a, b, "civil_war", eid, self.E[eid].year)
        # the house that took the throne and the one that lost it
        reigning = {f["country"]: f for f in fams if f["kind"] == "royal" and f["status"] == "reigning"}
        for f in fams:
            if f["kind"] == "royal" and f["status"] == "deposed":
                rv = reigning.get(f["country"])
                if rv and rv["id"] != f["id"]:
                    self.rival(f["id"], rv["id"], "throne", f.get("deposed_by", -1), f.get("ended_reign", self.T))
                if str(f["country"]) in self.pres.countries and self.hist.countries[f["country"]].ended is None:
                    head = self.head_of(f)
                    if head >= 0:
                        fa = next((x for x in self.pres.factions if x["kind"] == "monarchists" and x["country"] == f["country"]
                                   and (x.get("base") or {}).get("dynasty") == f["dynasty"]), None)
                        f["claims"].append({"country": f["country"], "basis": "deposed", "event": f.get("deposed_by", -1),
                                            "since": f.get("ended_reign", self.T), "claimant": head,
                                            "faction": fa["id"] if fa else -1})
                        if fa:
                            f["faction"] = fa["id"]
                elif self.hist.countries[f["country"]].ended is not None:
                    succ = self.hist.countries[f["country"]].successor
                    head = self.head_of(f)
                    if str(succ) in self.pres.countries and head >= 0:
                        f["claims"].append({"country": f["country"], "basis": "lost_crown", "event": self.hist.countries[f["country"]].end_event,
                                            "since": self.hist.countries[f["country"]].ended, "claimant": head, "holder": succ})
        # trade rivals in one city
        by_city: dict[int, list] = defaultdict(list)
        for f in fams:
            if f["kind"] in ("merchant", "industrial") and f["status"] != "extinct":
                by_city[f["seat"]].append(f["id"])
        for sid, ids in by_city.items():
            for a, b in zip(ids, ids[1:]):
                self.rival(a, b, "trade", -1, max(fams[a]["founded"], fams[b]["founded"]))
        # houses whose seats changed hands between their countries
        for f in fams:
            for e in f.get("chronicle", []):
                if e["kind"] in ("submitted", "fled") and e.get("event", -1) >= 0:
                    other = next((g for g in by_country.get(e.get("country", -1), []) if g["id"] != f["id"]
                                  and g["kind"] in ("royal", "noble")), None)
                    if other and e["kind"] == "fled":
                        self.rival(f["id"], other["id"], "lost_seat", e["event"], e["year"])
        # a faction of the house: royalists of the reigning one, monarchists of a deposed one
        for fa in self.pres.factions:
            d = (fa.get("base") or {}).get("dynasty", -1)
            if d >= 0:
                fam = next((f for f in fams if f["dynasty"] == d), None)
                if fam is not None and fam["faction"] < 0:
                    fam["faction"] = fa["id"]

    def rival(self, a: int, b: int, reason: str, event: int, since: int) -> None:
        if a == b or any(x["family"] == b for x in self.families[a]["rivals"]):
            return
        if len(self.families[a]["rivals"]) >= 4 or len(self.families[b]["rivals"]) >= 4:
            return
        self.families[a]["rivals"].append({"family": b, "reason": reason, "event": event, "since": int(since)})
        self.families[b]["rivals"].append({"family": a, "reason": reason, "event": event, "since": int(since)})

    def head_of(self, fam: dict) -> int:
        living = [self.people[m] for m in fam["members"] if self.people[m]["died"] is None and self.people[m]["born"] <= self.T - 16]
        if not living:
            return -1
        if fam["kind"] == "royal" and fam["status"] == "reigning" and str(fam["country"]) in self.pres.countries:
            ruler = self.of_figure.get(self.pres.countries[str(fam["country"])]["head_of_state"], -1)
            if ruler in fam["members"]:
                return ruler
        # the head is the senior living member of the main line
        line = [p for p in living if p["line"]]
        return min(line or living, key=lambda p: (p["born"], p["id"]))["id"]

    # ------------------------------------------------------------------ titles, classes and occupations
    def finish_people(self) -> None:
        P = self.pres.countries
        kids = self.children
        for fam in self.families:
            head = self.head_of(fam)
            fam["head"] = head
            if fam["status"] == "extinct":
                fam["head"] = -1
            living = [m for m in fam["members"] if self.people[m]["died"] is None]
            traced = any(self.people[m]["line"] and self.people[m]["figure"] < 0 for m in fam["members"]) \
                or fam["kind"] in ("royal", "noble", "political", "merchant", "industrial")
            if fam["status"] not in ("extinct", "reigning", "deposed"):
                if living:
                    fam["status"] = "flourishing" if len(living) >= 3 else "dwindling"
                else:
                    # a thinker's or captain's kin whose line the record does not follow is not 'extinct'
                    fam["status"] = "extinct" if traced else "remembered"
                if not living and fam["ended"] is None and traced:
                    fam["ended"] = max((self.people[m]["died"] or 0) for m in fam["members"]) if fam["members"] else None
            if fam["status"] == "deposed" and not living:
                fam["status"] = "extinct"
                fam["ended"] = fam["ended"] or max((self.people[m]["died"] or 0) for m in fam["members"])
            fam["living"] = len(living)
        for p in self.people:
            fam = self.families[p["family"]] if p["family"] >= 0 else None
            if p["home"] >= 0:
                p["country"] = self.home_country(p["home"], p["died"] if p["died"] is not None else self.T)
            if p["figure"] >= 0:
                continue
            if fam and not p["occupation"]:
                kind = fam["kind"]
                tech = self.era_at(p["born"] + 25)
                if kind in ("royal",):
                    p["occupation"] = "royal"
                elif kind == "noble":
                    p["occupation"] = "lord" if p["line"] else ("officer" if p["sex"] == "m" and tech not in PREMODERN else "noble")
                elif kind == "political":
                    p["occupation"] = "politician" if p["line"] else self.rng.child("occ", p["id"]).choice(["lawyer", "official", "diplomat"])
                elif kind in ("merchant", "industrial"):
                    p["occupation"] = "merchant" if kind == "merchant" else "industrialist"
                elif kind == "gentry":
                    p["occupation"] = self.parent_trade(p, self.rng.child("occ", p["id"]))
                else:
                    p["occupation"] = self.parent_trade(p, self.rng.child("occ", p["id"]))
            if p["died"] is not None and p["died"] - p["born"] < 14:
                p["occupation"] = ""
        # titles of the living great
        for fam in self.families:
            if fam["kind"] not in ("royal", "noble") or fam["status"] == "extinct":
                continue
            cid = fam["country"]
            gov = P.get(str(cid), {}).get("government", "")
            if fam["kind"] == "royal" and fam["status"] == "reigning":
                ruler = self.of_figure.get(P[str(cid)]["head_of_state"], -1) if str(cid) in P else -1
                if ruler >= 0:
                    self.people[ruler]["title"] = "monarch"
                    heirs = sorted((self.people[c] for c in kids.get(ruler, []) if self.people[c]["died"] is None),
                                   key=lambda c: (c["born"], c["id"]))
                    if heirs:
                        heirs[0]["title"] = "heir"
                        for c in heirs[1:]:
                            c["title"] = "prince"
                    for s, _, _ in self.people[ruler]["spouses"]:
                        if self.people[s]["died"] is None:
                            self.people[s]["title"] = "consort"
            elif fam["kind"] == "royal" and fam["claims"]:
                c0 = fam["claims"][0]
                if c0.get("claimant", -1) >= 0:
                    self.people[c0["claimant"]]["title"] = "pretender"
            elif fam["kind"] == "noble" and fam["head"] >= 0:
                self.people[fam["head"]]["title"] = "lord" if self.hereditary(gov) else "head"

    # ------------------------------------------------------------------ the officer corps
    def officers(self) -> None:
        """Make sure every state has enough living officers to lead its forces. Lords, knights and officers of the great
        families come first (the military stage appoints them); where there are too few, families of career officers fill
        the gap. Runs after everything else, so no earlier person or family changes."""
        from .military_data import OFFICER_POOL, officer_posts
        T = self.T
        P = self.pres.countries
        for cid in self.alive:
            st = P[str(cid)]
            need = officer_posts(self.tech, bool(st["ports"]), self.cfg.setting) + 1
            have = sum(1 for p in self.people if p["died"] is None and p["country"] == cid and 30 <= T - p["born"] <= 68
                       and p["occupation"] in OFFICER_POOL and p["title"] not in ("monarch", "heir", "consort", "pretender"))
            short = need - have
            if short <= 0:
                continue
            r = self.rng.child("officers", cid)
            culture = self.hist.countries[cid].culture
            religion = st.get("state_religion", -1)
            towns = st["settlements"][:4] or [st["capital"]]
            for k in range(short):
                home = towns[k % len(towns)]
                born = T - r.randint(36, 62)
                fam = self.new_family(kind="gentry", culture=culture, religion=religion, country=cid, seat=home,
                                      founded=born, origin={"type": "service"})
                p = self.new_person(sex="f" if r.random() < (0.3 if self.tech in ("modern", "future") else 0.08) else "m",
                                    born=born, cls="elite", occupation="officer", home=home, culture=culture, religion=religion,
                                    country=cid)
                self.join(fam, p)
                fam.update(founder=p["id"], head=p["id"], status="dwindling", living=1, chronicle=[])

    # ------------------------------------------------------------------ migrations and communities
    def migrations(self) -> list[dict]:
        out: list[dict] = []
        S, T = self.S, self.T
        P = self.pres.countries

        def add(**kw):
            kw.setdefault("status", "historic")
            kw.setdefault("end_year", kw["year"])
            kw["id"] = len(out)
            kw["people"] = int(max(10, kw["people"]))
            out.append(kw)

        # settlers of colonies and overseas foundings
        for ev in self.E:
            if ev.type in ("settlement_founded", "colony_founded") and ev.data.get("overseas"):
                sid = ev.location["id"] if ev.location else -1
                cid = next((pp["id"] for pp in ev.participants if pp["kind"] == "country"), -1)
                if sid < 0 or cid < 0:
                    continue
                src = self.capital_at(cid, ev.year)
                add(kind="settlers", from_settlement=src, to_settlement=sid, from_country=cid, to_country=cid,
                    culture=S[sid].founder_culture, religion=S[sid].religion, people=self.pop_at(sid, ev.year + 1) * 1.5 + 150,
                    year=ev.year, event=ev.id)
        # refugees from conquest, sackings and ruin
        for s in S:
            for (o0, y0, e0), (o1, y1, e1) in zip(s.owners, s.owners[1:]):
                if o0 < 0 or o1 < 0 or e1 < 0 or self.E[e1].type not in ("war", "treaty", "battle", "annexation", "submission"):
                    continue
                if self.hist.countries[o0].culture == self.hist.countries[o1].culture or y1 < T - 600:
                    continue
                dest = self.nearest_held(s.id, o0, y1)
                if dest < 0:
                    continue
                r = self.rng.child("refugee", s.id, y1)
                add(kind="refugees", from_settlement=s.id, to_settlement=dest, from_country=o1, to_country=o0,
                    culture=self.hist.countries[o0].culture, religion=s.religion,
                    people=self.pop_at(s.id, y1) * r.uniform(0.04, 0.14), year=y1, event=e1)
        for ev in self.E:
            if ev.type == "battle" and ev.data.get("sacked") and ev.location:
                sid = ev.location["id"]
                o = self.hist.owner_at(sid, ev.year)
                dest = self.nearest_held(sid, o, ev.year) if o >= 0 else -1
                if dest >= 0:
                    add(kind="refugees", from_settlement=sid, to_settlement=dest, from_country=o, to_country=o,
                        culture=S[sid].culture, religion=S[sid].religion, people=self.pop_at(sid, ev.year) * 0.1,
                        year=ev.year, event=ev.id)
            elif ev.type == "famine":
                cid = next((pp["id"] for pp in ev.participants if pp["kind"] == "country"), -1)
                if cid < 0:
                    continue
                cap = self.capital_at(cid, ev.year)
                nbs = self.richer_neighbour(cid, ev.year)
                if nbs >= 0 and cap >= 0 and self.hist.countries[nbs].founded <= ev.year and self.capital_at(nbs, ev.year) >= 0:
                    dest = self.capital_at(nbs, ev.year)
                    add(kind="famine", from_settlement=cap, to_settlement=dest, from_country=cid, to_country=nbs,
                        culture=self.hist.countries[cid].culture, religion=S[cap].religion,
                        people=ev.data.get("deaths", 1000) * 0.25, year=ev.year, end_year=ev.end_year or ev.year, event=ev.id)
            elif ev.type in ("witch_hunt", "conversion", "schism") and ev.year >= T - 500:
                cid = next((pp["id"] for pp in ev.participants if pp["kind"] == "country"), -1)
                if cid < 0:
                    continue
                old_rel = None
                c = self.hist.countries[cid]
                for (r0, y0, e0), (r1, y1, e1) in zip(c.religions, c.religions[1:]):
                    if e1 == ev.id:
                        old_rel = r0
                if ev.type != "witch_hunt" and old_rel is None:
                    continue
                host = next((x for x in sorted(self.alive) if x != cid and old_rel is not None
                             and self.hist.countries[x].founded <= ev.year and self.religion_at(x, ev.year) == old_rel), -1)
                if ev.type == "witch_hunt":
                    host = self.richer_neighbour(cid, ev.year)
                    if host >= 0 and self.hist.countries[host].founded > ev.year:
                        host = -1
                src = self.capital_at(cid, ev.year)
                if host >= 0 and src >= 0:
                    add(kind="faithful" if ev.type != "witch_hunt" else "persecuted", from_settlement=src,
                        to_settlement=self.capital_at(host, ev.year), from_country=cid, to_country=host,
                        culture=c.culture, religion=old_rel if old_rel is not None else S[src].religion,
                        people=self.pop_at(src, ev.year) * 0.03 + 200, year=ev.year, event=ev.id)
            elif ev.type == "industrialisation":
                cid = next((pp["id"] for pp in ev.participants if pp["kind"] == "country"), -1)
                if str(cid) not in P:
                    continue
                st = P[str(cid)]
                for sid in st["settlements"][:3]:
                    gain = self.pop_at(sid, T) - self.pop_at(sid, ev.year)
                    if gain > 1000:
                        add(kind="to_the_cities", from_settlement=-1, to_settlement=sid, from_country=cid, to_country=cid,
                            culture=S[sid].culture, religion=S[sid].religion, people=gain * 0.5, year=ev.year,
                            end_year=min(T, ev.year + 60), event=ev.id, from_province=self.province_of(sid))
        # today: economic migrants and war refugees
        econ = (self.pres.economy or {}).get("countries", {})
        rel = {(r["a"], r["b"]): r for r in self.pres.relations}
        for a in self.alive:
            sa = P[str(a)]
            la = econ.get(str(a), {}).get("living", {}).get("index", 50)
            for b in sorted(set(sa["land_neighbors"]) | set(sa["sea_neighbors"]) | {pt["country"] for pt in sa.get("partners", [])}):
                if b == a or str(b) not in P:
                    continue
                sb = P[str(b)]
                lb = econ.get(str(b), {}).get("living", {}).get("index", 50)
                stance = (rel.get((min(a, b), max(a, b))) or {}).get("stance", "neutral")
                if stance in ("war", "hostile"):
                    continue
                if sa["military"]["at_war"] and not sb["military"]["at_war"] and b in sa["land_neighbors"]:
                    war = next((e for e in self.events_by_country.get(a, []) if e.type == "war" and e.id in self.hist.active_wars), None)
                    add(kind="war_refugees", from_settlement=self.border_town(a, b), to_settlement=self.border_town(b, a),
                        from_country=a, to_country=b, culture=self.hist.countries[a].culture,
                        religion=sa["state_religion"], people=sa["population"] * 0.012, year=war.year if war else T - 1,
                        end_year=T, event=war.id if war else -1, status="ongoing")
                elif lb >= la * 1.35 and sb["stability"] >= 45 and self.tech not in ("ancient",):
                    rate = 0.0006 * min(3.0, lb / max(1, la) - 1) * (1.5 if b in sa["land_neighbors"] else 1.0)
                    add(kind="economic", from_settlement=sa["capital"], to_settlement=sb["capital"], from_country=a,
                        to_country=b, culture=self.hist.countries[a].culture, religion=sa["state_religion"],
                        people=sa["population"] * rate * 20, year=T - 20, end_year=T, event=-1, status="ongoing")
        return out

    def religion_at(self, cid: int, year: int) -> int:
        rel = -1
        for r, y, _ in self.hist.countries[cid].religions:
            if y <= year:
                rel = r
        return rel

    def province_of(self, sid: int) -> int:
        return int(self.pres.province_of[self.S[sid].cell]) if len(self.pres.province_of) else -1

    def nearest_held(self, sid: int, cid: int, year: int) -> int:
        best, bd = -1, 1e18
        for s in self.S:
            if s.id == sid or s.founded > year or (s.ruined is not None and s.ruined <= year):
                continue
            if self.hist.owner_at(s.id, year) != cid:
                continue
            d = self.dist(sid, s.id)
            if d < bd:
                best, bd = s.id, d
        return best

    def richer_neighbour(self, cid: int, year: int) -> int:
        st = self.pres.countries.get(str(cid))
        if not st:
            return -1
        nbs = [b for b in st["land_neighbors"] + st["sea_neighbors"] if str(b) in self.pres.countries]
        if not nbs:
            return -1
        return max(nbs, key=lambda b: (self.pres.countries[str(b)]["gdp_per_capita"], -b))

    def border_town(self, a: int, b: int) -> int:
        mine = self.pres.countries[str(a)]["settlements"]
        theirs = self.pres.countries[str(b)]["settlements"]
        if not mine or not theirs:
            return self.pres.countries[str(a)]["capital"]
        return min(mine[:30], key=lambda s: (min(self.dist(s, t) for t in theirs[:30]), s))

    def communities(self, migrations: list[dict]) -> list[dict]:
        acc: dict[tuple, dict] = {}
        for m in migrations:
            sid = m.get("to_settlement", -1)
            if sid < 0 or self.S[sid].ruined is not None:
                continue
            if m["culture"] == self.S[sid].culture and m.get("religion", -1) in (-1, self.S[sid].religion):
                continue
            age = self.T - m["end_year"]
            keep = math.exp(-age / 140)
            pop = max(1.0, self.S[sid].population)
            share = min(0.4, m["people"] * keep * (1.6 if m["status"] == "ongoing" else 1.0) / pop)
            if share < 0.015:
                continue
            key = (sid, m["culture"], m.get("religion", -1) if m["culture"] == self.S[sid].culture else -1)
            c = acc.setdefault(key, {"settlement": sid, "culture": m["culture"], "religion": m.get("religion", -1),
                                     "share": 0.0, "since": m["year"], "migrations": []})
            c["share"] = round(min(0.45, c["share"] + share), 3)
            c["since"] = min(c["since"], m["year"])
            c["migrations"].append(m["id"])
        out = sorted(acc.values(), key=lambda c: (c["settlement"], -c["share"]))
        for i, c in enumerate(out):
            c["id"] = i
        return out

    # ------------------------------------------------------------------ demographics
    def demographics(self, communities: list[dict], migrations: list[dict]) -> tuple[dict, dict]:
        P = self.pres.countries
        econ = (self.pres.economy or {}).get("countries", {})
        tech = self.tech
        comm_at: dict[int, list] = defaultdict(list)
        for c in communities:
            comm_at[c["settlement"]].append(c)
        out_c: dict[str, dict] = {}
        out_s: dict[str, dict] = {}
        world_classes: Counter = Counter()
        labels = dict(CLASS_LABEL[tech])
        for cid in self.alive:
            st = P[str(cid)]
            ec = econ.get(str(cid), {})
            gov = st["government"]
            r = self.rng.child("demo", cid)
            # ---- occupations and classes
            prod = set(st.get("production", {}))
            flags = set()
            if prod & HERD:
                flags.add("herd")
            if "fish" in prod or st["coastal_cells"]:
                flags.add("fish")
            if prod & PLANT:
                flags.add("plant")
            if prod & MINE:
                flags.add("mine")
            if "timber" in prod:
                flags.add("wood")
            if prod & {"stone", "marble"}:
                flags.add("stone")
            if "salt" in prod:
                flags.add("salt")
            if prod & {"scrap", "salvage"}:
                flags.add("scrap")
            if st.get("ports"):
                flags.add("port")
            if any(self.geo.precipitation[self.S[s].cell] < 400 for s in st["settlements"][:8]):
                flags.add("desert")
            lit = self.literacy(cid, st, ec)
            if lit >= 0.15:
                flags.add("letters")
            sectors = ec.get("sectors", {})
            workforce = max(1, sum(v["workers"] for v in sectors.values())) if sectors else max(1, st["population"] * 0.45)
            occ: Counter = Counter()
            occ_class: dict[str, str] = {}
            modern = tech in ("industrial", "modern", "future")
            for sector, data in (sectors.items() if sectors else [("agriculture", {"workers": workforce})]):
                key = {"manufacturing": "manufacturing_new" if modern else "manufacturing_old",
                       "services": "services_new" if tech in ("modern", "future") else "services_old"}.get(sector, sector)
                jobs = [(k, c, w) for k, c, need, w in OCCUPATIONS.get(key, []) if need is None or need in flags]
                tw = sum(w for _, _, w in jobs) or 1
                for k, c, w in jobs:
                    occ[k] += data["workers"] * w / tw
                    occ_class[k] = c
            # the elite and the clergy, taken from services and farming
            elite = {"ancient": 0.02, "medieval": 0.018, "early_modern": 0.015, "industrial": 0.01, "modern": 0.008,
                     "future": 0.008, "post_collapse": 0.03}[tech]
            elite *= (1.3 if self.hereditary(gov) else 0.8) * (0.7 + 0.8 * ec.get("living", {}).get("gini", 0.4))
            rel = self.hist.religions[st["state_religion"]]
            clergy = (0.012 if rel.kind == "organised" else 0.006) * (2.5 if gov == "theocracy" else 1.0) \
                * (0.4 if tech in ("modern", "future") else 1.0)
            occ["landowners"] = workforce * elite
            occ_class["landowners"] = "elite"
            occ["clergy"] = workforce * clergy
            occ_class["clergy"] = "clergy"
            take = (elite + clergy) * workforce
            for k in ("servants", "farmers", "service_workers", "officials"):
                if occ.get(k, 0) > take:
                    occ[k] -= take
                    break
            total = sum(occ.values()) or 1
            classes: Counter = Counter()
            for k, v in occ.items():
                classes[occ_class[k]] += v
            class_share = {k: round(classes.get(k, 0) / total, 3) for k in CLASS_KEYS}
            scale = st["population"] / total
            for k in CLASS_KEYS:
                world_classes[k] += classes.get(k, 0) * scale
            # literacy by class, scaled to the national rate
            lit_by = self.literacy_by_class(lit, class_share)
            # ---- age structure
            pyramid = self.pyramid(cid, st, ec)
            # ---- ethnic and religious composition, migrants
            eth: Counter = Counter()
            for k, v in st["cultures"]:
                eth[k] += st["population"] * v
            for sid in st["settlements"]:
                s = self.S[sid]
                for c in comm_at.get(sid, []):
                    if c["culture"] != s.culture:
                        moved = min(eth[s.culture], s.population * c["share"])
                        eth[c["culture"]] += moved
                        eth[s.culture] -= moved
            et = sum(eth.values()) or 1
            ethnic = [[k, round(v / et, 3)] for k, v in eth.most_common(8) if v / et >= 0.004]
            imm = sum(m["people"] for m in migrations if m["to_country"] == cid and m["from_country"] != cid and m["year"] >= self.T - 60)
            emi = sum(m["people"] for m in migrations if m["from_country"] == cid and m["to_country"] != cid and m["year"] >= self.T - 60)
            ongoing_in = sum(m["people"] / max(1, (m["end_year"] - m["year"]) or 1) for m in migrations
                             if m["status"] == "ongoing" and m["to_country"] == cid)
            ongoing_out = sum(m["people"] / max(1, (m["end_year"] - m["year"]) or 1) for m in migrations
                              if m["status"] == "ongoing" and m["from_country"] == cid)
            elite_label = ELITE_BY_GOV.get(gov) or (labels["elite"] if self.hereditary(gov) or tech not in PREMODERN
                                                     else "Patricians")
            out_c[str(cid)] = {
                "classes": [[k, class_share[k]] for k in CLASS_KEYS],
                "class_labels": {**labels, "elite": elite_label},
                "occupations": [[k, round(v * scale), occ_class[k]] for k, v in occ.most_common() if v * scale >= 1],
                "literacy": round(lit, 3), "literacy_by_class": lit_by,
                "ethnic": ethnic, "religions": st["religions"],
                "urban_share": round(st["urban_population"] / max(1, st["population"]), 3),
                "immigrants_60y": int(imm), "emigrants_60y": int(emi),
                "net_migration": round((ongoing_in - ongoing_out) / max(1, st["population"]) * 1000, 2),
                **pyramid,
            }
            # ---- towns
            for sid in st["settlements"]:
                s = self.S[sid]
                sst = self.pres.settlements.get(str(sid), {})
                ind = " ".join(sst.get("industries", []) + sst.get("roles", []))
                urban_bias = {"elite": 1.8, "clergy": 1.4, "merchant": 2.2, "artisan": 1.8, "worker": 1.4, "peasant": 0.25}
                if "port" in ind or sst.get("port"):
                    urban_bias["worker"] *= 1.3
                if "capital" in ind or sst.get("capital_of", -1) >= 0:
                    urban_bias["elite"] *= 2.5
                cl = {k: class_share[k] * urban_bias[k] for k in CLASS_KEYS}
                tot = sum(cl.values()) or 1
                comm = [[c["culture"], c["share"], c["religion"], c["since"]] for c in comm_at.get(sid, [])]
                out_s[str(sid)] = {"classes": [[k, round(cl[k] / tot, 3)] for k in CLASS_KEYS], "communities": comm,
                                   "literacy": round(min(0.995, lit * (1.25 if tech in PREMODERN else 1.02)), 3)}
        wt = sum(world_classes.values()) or 1
        return ({"countries": out_c, "settlements": out_s,
                 "world": {"classes": [[k, round(world_classes[k] / wt, 3)] for k in CLASS_KEYS]}},
                {"labels": labels, "keys": CLASS_KEYS})

    def literacy(self, cid: int, st: dict, ec: dict) -> float:
        tech = self.tech
        base = LITERACY[tech]
        bonus = 0.0
        learned = sum(1 for s in st["settlements"] for l in self.S[s].landmarks
                      if self.hist.landmarks[l].type in ("university", "academy", "library", "observatory", "research_station")
                      and self.hist.landmarks[l].status == "standing")
        works = sum(1 for e in self.events_by_country.get(cid, []) if e.type == "work" and e.year >= self.T - 200)
        rel = self.hist.religions[st["state_religion"]]
        urban = st["urban_population"] / max(1, st["population"])
        income = ec.get("living", {}).get("index", 50) / 100
        if tech in PREMODERN:
            bonus += min(0.12, 0.03 * learned) + min(0.06, 0.006 * works) + (0.03 if rel.kind == "organised" else 0)
            bonus += 0.25 * max(0.0, urban - 0.15) + 0.06 * (income - 0.5)
            return max(0.01, min(0.85, base + bonus))
        bonus += min(0.06, 0.01 * learned) + 0.12 * (income - 0.5) + 0.1 * (urban - 0.5)
        if st["military"]["at_war"]:
            bonus -= 0.03
        return max(0.2, min(0.995, base + bonus))

    def literacy_by_class(self, lit: float, shares: dict) -> dict:
        lo, hi = 0.0, 50.0
        for _ in range(40):
            k = (lo + hi) / 2
            avg = sum(shares[c] * min(0.995, CLASS_LITERACY[c] * k) for c in CLASS_KEYS)
            if avg < lit:
                lo = k
            else:
                hi = k
        return {c: round(min(0.995, CLASS_LITERACY[c] * lo), 3) for c in CLASS_KEYS}

    def pyramid(self, cid: int, st: dict, ec: dict) -> dict:
        tech = self.tech
        income = ec.get("living", {}).get("index", 50)
        e0 = LIFE_EXPECTANCY[tech] + (income - 50) * (0.12 if tech in ("modern", "future", "industrial") else 0.06)
        if st["military"]["at_war"]:
            e0 -= 2
        e0 = max(20.0, min(88.0, e0))
        lm, lf = _life_table(e0, False), _life_table(e0 + (4 if tech in ("modern", "future", "industrial") else 2), True)
        # growth over the last half century
        T = self.T
        now = sum(self.pop_at(s, T) for s in st["settlements"])
        then = sum(self.pop_at(s, T - 50) for s in st["settlements"])
        rate = math.log(now / then) / 50 if then > 0 and now > 0 else 0.005
        rate = max(-0.015, min(0.03, rate))
        men = [lm[x] * math.exp(-rate * (x + 0.5)) for x in range(100)]
        women = [lf[x] * math.exp(-rate * (x + 0.5)) * 0.97 for x in range(100)]
        notes = []
        pop = max(1.0, st["population"])
        for ev in self.events_by_country.get(cid, []):
            age_now = T - ev.year
            if not (0 <= age_now < 100):
                continue
            if ev.type == "famine":
                deficit, mort = 0.3, ev.data.get("mortality", 0.08)
                self.shock(men, women, age_now, deficit, mort, (2.0, 0.6, 0.6, 1.6))
                notes.append({"age": age_now, "kind": "births", "event": ev.id, "size": deficit})
            elif ev.type == "plague":
                affected = sum(self.S[s].population for s in ev.data.get("settlements", []) if s in st["settlements"])
                share = min(1.0, affected / pop + 0.15)
                mort = ev.data.get("mortality", 0.2) * share
                self.shock(men, women, age_now, 0.2 * share, mort, (1.4, 0.8, 0.9, 1.4))
                notes.append({"age": age_now, "kind": "deaths", "event": ev.id, "size": round(mort, 3)})
            elif ev.type == "war" and self.E[ev.id].participants:
                end = ev.end_year if ev.end_year is not None else T
                losses = 0
                for ch in ev.children:
                    b = self.E[ch]
                    if b.type != "battle":
                        continue
                    armies = b.data.get("armies", {})
                    mine = armies.get(str(cid), 0)
                    tot = sum(armies.values()) or 1
                    losses += b.data.get("casualties", 0) * (mine / tot) * (1.3 if b.data.get("victor") != cid else 0.7)
                if losses <= 0 and end - ev.year < 2:
                    continue
                fighting_age = pop * 0.17
                loss_share = min(0.35, losses * 2.5 / max(1.0, fighting_age))
                for y in range(ev.year, min(end, T) + 1):
                    a = T - y
                    if 0 <= a < 100:
                        men[a] *= 0.9
                        women[a] *= 0.9
                for x in range(100):
                    then_age = x - (T - ev.year)
                    if 18 <= then_age <= 40:
                        men[x] *= 1 - loss_share
                        women[x] *= 1 - loss_share * (0.15 if tech in ("modern", "future", "industrial") else 0.03)
                if end < T:
                    for y in range(end + 1, min(T, end + 4)):
                        a = T - y
                        if 0 <= a < 100:
                            men[a] *= 1.12
                            women[a] *= 1.12
                if loss_share >= 0.04:
                    notes.append({"age": T - ev.year, "kind": "war", "event": ev.id, "size": round(loss_share, 3),
                                  "age_then": [18, 40]})
        tot = sum(men) + sum(women)
        k = pop / tot
        bands = []
        for lo in range(0, 85, 5):
            bands.append([f"{lo}–{lo + 4}", round(sum(men[lo:lo + 5]) * k), round(sum(women[lo:lo + 5]) * k)])
        bands.append(["85+", round(sum(men[85:]) * k), round(sum(women[85:]) * k)])
        ages = [(x, (men[x] + women[x]) * k) for x in range(100)]
        half, acc, median = pop / 2, 0.0, 0
        for x, n in ages:
            acc += n
            if acc >= half:
                median = x
                break
        under15 = sum(n for x, n in ages if x < 15) / pop
        over65 = sum(n for x, n in ages if x >= 65) / pop
        working = max(1e-6, 1 - under15 - over65)
        b = 1 / sum(lm[x] * math.exp(-rate * (x + 0.5)) for x in range(100))
        notes = sorted(notes, key=lambda n: -n["size"])[:5]
        return {"pyramid": bands, "median_age": median, "under_15": round(under15, 3), "over_65": round(over65, 3),
                "dependency": round((under15 + over65) / working, 2), "life_expectancy": round(e0, 1),
                "birth_rate": round(b * 1000, 1), "death_rate": round((b - rate) * 1000, 1), "growth": round(rate * 100, 2),
                "sex_ratio": round(100 * sum(men) / max(1e-9, sum(women))), "pyramid_notes": notes}

    def shock(self, men, women, age_now, deficit, mortality, weights) -> None:
        for a in (age_now, age_now + 1):
            if 0 <= a < 100:
                men[a] *= 1 - deficit
                women[a] *= 1 - deficit
        child, young, adult, old = weights
        for x in range(100):
            then = x - age_now
            if then < 0:
                continue
            w = child if then < 5 else young if then < 15 else adult if then < 55 else old
            f = max(0.2, 1 - mortality * w)
            men[x] *= f
            women[x] *= f


def _life_table(e0: float, female: bool) -> list[float]:
    """Survivorship l(x), x = 0..100, with child and adult mortality scaled to a life expectancy at birth."""
    C = (0.00018 if e0 < 55 else 0.00006 if e0 < 80 else 0.00004) * (0.8 if female else 1.0)

    def table(k: float) -> list[float]:
        out, s = [1.0], 1.0
        for x in range(100):
            h = k * (0.07 * math.exp(-x / 2.0) + 0.0045) + C * math.exp(0.088 * x)
            s *= math.exp(-h)
            out.append(s)
        return out

    lo, hi = 0.0, 40.0
    for _ in range(36):
        k = (lo + hi) / 2
        t = table(k)
        e = sum((t[i] + t[i + 1]) / 2 for i in range(100))
        if e > e0:
            lo = k
        else:
            hi = k
    return table((lo + hi) / 2)


ROLE_GROUP = {"merchant": "trade", "broker": "trade", "caravan_master": "trade", "ship_captain": "trade",
              "factory_owner": "trade", "union_leader": "labour", "guild_master": "craft", "smith": "craft",
              "priest": "faith", "professor": "learning", "teacher": "learning", "editor": "learning",
              "mayor": "power", "judge": "power", "minister": "power", "castellan": "power", "healer": "care",
              "midwife": "care", "innkeeper": "hospitality", "harbourmaster": "harbour", "market_warden": "trade"}


def generate_society(cfg: WorldConfig, geo, cul, hist: History, pres) -> Society:
    b = _Builder(cfg, geo, cul, hist, pres)
    b.figures()
    b.royal()
    b.nobles()
    b.deposed_lines()
    b.merchants()
    b.learned()
    migrations = b.migrations()
    b.notables(migrations)
    b.alliances()
    b.marriages()
    b.chronicles(migrations)
    b.figure_ties()
    b.rivalries_and_claims()
    b.finish_people()
    b.officers()
    communities = b.communities(migrations)
    demo, classes = b.demographics(communities, migrations)
    return Society(people=b.people, families=b.families, migrations=migrations, communities=communities,
                   demographics=demo, classes=classes)
