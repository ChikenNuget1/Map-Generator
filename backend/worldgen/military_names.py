"""Names for the military: services and agencies (an official name and a name in the country's own tongue), installations,
equipment designations, honours, associations, songs and procurement programmes.

Official names hold entity tokens (``[[country:3|adj]] Navy``, ``Camp [[figure:12|family]]``), so renaming a country, town or
person renames everything called after it. Native names are compounds in the language of the country's people, with glosses.

Each country forms naming habits once (``Habits``): how it styles its services, what it calls its barracks, whether it numbers
its sites or keeps its own words, whom it honours and which emblem it takes. Sites are named after the commanders who won
battles there, the monarchs who built them, the rivers and ranges beside them, or in the country's own tongue, so names agree
within a country and differ between countries. No name is given twice.
"""
from __future__ import annotations

import math
import re
from collections import Counter

import numpy as np

from .culture.language import GLOSS
from .military_data import PREMODERN
from .military_lexicon import (AGENCIES, AGENCY_FORMS, ARCHETYPE_EMBLEM, BARRACKS_WORDS, BIOME_CONCEPT, BODIES, DIR_WORD,
                               DOMAINS, EMBLEM_ANIMALS, EMBLEM_COLOURS, EMBLEM_HERALDIC, FORCE_FORMS, GOV_ALSO, GOV_FAMILY, INST_DEFAULT,
                               INST_FORMS, INST_POST, NATIVE_HEADS, NATIVE_OPTIONS, ORDINALS, POST_BANNED, POST_FORMS, SCHEMES,
                               TERM_CONCEPTS, TRAIT_EMBLEM)
from .model import tok
from .rng import Rng, derive_seed

MAIN = ("army", "navy", "air_force")
DESIGNATION = {"mbt": "T", "ifv": "BV", "apc": "TP", "sp_howitzer": "H", "rocket_artillery": "RS", "engineer_vehicle": "IV",
               "fighter": "F", "strike_aircraft": "A", "transport_aircraft": "C", "attack_helicopter": "AH", "recon_drone": "Q",
               "combat_drone": "MQ", "air_defence": "SA", "ballistic_missile": "B", "assault_rifle": "AR", "body_armour": "BA",
               "coastal_missile": "KS", "grav_tank": "GT", "drone_swarm": "DS", "dropship": "DR", "autonomous_frame": "AX",
               "planetary_battery": "PB", "gauss_rifle": "G", "exo_armour": "EX", "technical": "", "tube_mortar": "",
               "howitzer": "QF", "machine_gun": "MG", "rifled_gun": "FK", "breechloader": "M", "bolt_rifle": "M"}
SHIPS = {"galley", "trireme", "cog", "carrack", "galleon", "ship_of_the_line", "frigate_sail", "ironclad", "battleship", "cruiser",
         "torpedo_boat", "submarine_early", "frigate", "destroyer", "attack_submarine", "carrier", "amphibious_ship", "patrol_boat",
         "orbital_corvette", "orbital_cruiser", "defence_station", "maritime_cutter", "rigid_airship", "war_airship", "river_boat"}
CREATURE_NAMED = {"fighter", "strike_aircraft", "attack_helicopter", "mbt", "ifv", "grav_tank", "combat_drone", "steam_walker",
                  "landship", "dropship"}
PREDATOR_LIKE = {"eagle", "hawk", "falcon", "owl", "wolf", "bear", "tiger", "lion", "leopard", "lynx", "shark", "boar", "viper",
                 "cobra", "jaguar", "panther", "wolverine", "crocodile", "dragon", "griffin", "wyvern", "rhino", "bison", "aurochs"}
PH = re.compile(r"\{(\w+)(?::(\w+))?\}")
TOKS = re.compile(r"\[\[(\w+):(-?\d+)(?:\|(\w+))?\]\]")
NATIVE_MODIFIERS = ["old", "high", "iron", "red", "black", "white", "grey", "deep", "long", "bright", "cold", "first"]


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:] if s else s


def _gloss(concepts) -> str:
    return " ".join(GLOSS.get(c, c) for c in concepts)


def _native(L, concepts) -> tuple[str, str]:
    return L.compound(list(concepts)), _gloss(concepts)


def _fits(tags: str, fam: str) -> bool:
    t = tags.split()
    return "any" in t or fam in t or bool(GOV_ALSO.get(fam, set()) & set(t))


def _article(name: str) -> str:
    return name if name.startswith("the ") else "the " + name


class _Names:
    def __init__(self, mil, out, lang, hist, wl, seed, setting, geo):
        self.mil, self.out, self.lang, self.hist, self.wl, self.seed, self.setting, self.geo = mil, out, lang, hist, wl, seed, setting, geo
        self.C = hist.countries
        self.T = hist.present_year
        self.tech = mil.world.get("tech") or setting.era_at(self.T, self.T).tech
        self.premodern = self.tech in PREMODERN
        self.era = "p" if self.premodern else "m"
        self.post = self.tech == "post_collapse"
        self.used_names: set[str] = set()        # every official name given, world-wide
        self.used_native: set[str] = set()       # every native name given, world-wide
        self.used_plain: set[str] = set()        # the same, as they read
        self.used_heroes: set[int] = set()
        self.world_tpl: Counter = Counter()      # how often each template has been used anywhere
        self.world_choice: Counter = Counter()   # how often each habit has been chosen
        self.habits: dict[int, dict] = {}
        self.last_template = ""
        self._heroes()
        self._places()

    # ------------------------------------------------------------------ basics
    def plain(self, text: str, depth: int = 0) -> str:
        """A name as it reads, from the names given so far (for telling apart names that read the same)."""
        O = self.out

        def one(m):
            kind, i, form = m.group(1), m.group(2), m.group(3)
            table = {"settlement": "settlements", "figure": "figures", "landmark": "landmarks", "feature": "features",
                     "country": "countries", "culture": "cultures", "religion": "religions", "event": "events",
                     "species": "species", "family": "families"}.get(kind)
            rec = (O.get(table) or {}).get(i, {}) if table else {}
            if form == "adj" and rec.get("adjective"):
                return rec["adjective"]
            if kind == "figure" and form in ("short", "family"):
                v = (rec.get("family") if form == "family" else None) or rec.get("short")
                if v:
                    return v
            v = rec.get("name") or rec.get("title") or f"{kind}{i}"
            return self.plain(v, depth + 1) if depth < 3 else v

        return TOKS.sub(one, text).strip().lower().removeprefix("the ")

    def taken(self, name: str) -> bool:
        return name in self.used_names or self.plain(name) in self.used_plain

    def take(self, name: str) -> None:
        self.used_names.add(name)
        self.used_plain.add(self.plain(name))

    def fam(self, cid: int) -> str:
        c = self.C[cid]
        return GOV_FAMILY.get(c.governments[-1][0] if c.governments else "chiefdom", "rep")

    def L(self, cid: int):
        return self.lang(self.C[cid].culture)

    def capital(self, cid: int) -> int:
        caps = self.C[cid].capitals
        return caps[-1][0] if caps else -1

    def traits(self, cid: int) -> set:
        cul = self.hist.cultures
        ci = self.C[cid].culture
        return set(cul[ci].traits) if cul and 0 <= ci < len(cul) else set()

    def pick(self, r: Rng, items: list, weights: list):
        if not items:
            return None
        return r.weighted(items, weights)

    def native_unique(self, L, options: list[list[str]], r: Rng, emblem: str) -> tuple[str, str]:
        """The first of ``options`` (shuffled) whose compound is not yet taken; failing that, one with an extra modifier."""
        opts = [[emblem if c == "{E}" else c for c in o] for o in options]
        order = sorted(range(len(opts)), key=lambda i: r.random())
        for i in order:
            n = L.compound(opts[i])
            if n not in self.used_native:
                self.used_native.add(n)
                return n, _gloss(opts[i])
        base = opts[order[0]] if opts else ["war"]
        for m in sorted(NATIVE_MODIFIERS, key=lambda _: r.random()):
            c = [m] + base[-1:] if len(base) >= 2 else [m] + base
            n = L.compound(c)
            if n not in self.used_native:
                self.used_native.add(n)
                return n, _gloss(c)
        n = L.compound(base)
        return n, _gloss(base)

    # ------------------------------------------------------------------ habits
    def habit(self, cid: int) -> dict:
        if cid in self.habits:
            return self.habits[cid]
        r = Rng(derive_seed(self.seed, "mil-habit", cid))
        fam = self.fam(cid)
        tr = self.traits(cid)
        L = self.L(cid)

        def choose(group: str, items: list, base: list) -> str:
            w = [b / (1 + 1.3 * self.world_choice[(group, it)]) for it, b in zip(items, base)]
            it = self.pick(r, items, w)
            self.world_choice[(group, it)] += 1
            return it

        schemes = [k for k, (tags, _) in SCHEMES.items() if _fits(tags, fam)]
        scheme = choose("scheme", schemes, [0.7 if k == "classic" else 1.6 if fam in SCHEMES[k][0].split() else 1.0 for k in schemes])
        bodies = BODIES.get(fam, BODIES["rep"])
        bureau = choose("body", bodies, [1.0] * len(bodies))
        forms = [f for f, tags in AGENCY_FORMS if _fits(tags, fam)]
        agency_form = choose("aform", forms, [1.4 if tags != "any" else 1.0 for f, tags in AGENCY_FORMS if _fits(tags, fam)])
        native_lead = 0.12 + 0.2 * ("insular" in tr) + 0.12 * ("hierarchical" in tr) + 0.08 * ("martial" in tr) + 0.08 * ("pious" in tr)
        native_terms = r.random() < 0.14 + 0.22 * ("insular" in tr) + 0.1 * ("nomadic" in tr) + 0.08 * ("pious" in tr)
        bw_pool = BARRACKS_WORDS["premodern" if self.premodern else "modern"]
        bw = choose("bw", bw_pool, [1.0] * len(bw_pool))
        term_native, term_gloss = {}, {}
        if native_terms:
            for k, opts in TERM_CONCEPTS.items():
                c = opts[int(r.random() * len(opts))]
                term_native[k], term_gloss[k] = L.compound(c), _gloss(c)
        mon = fam in ("mon", "imp")
        left = fam in ("left", "jun")
        numbers = (2.4 if left else 1.0 if fam == "corp" else 0.15) * (1.8 if self.tech == "future" else 1.0) * r.uniform(0.6, 1.4)
        weights = {
            "town": r.uniform(0.7, 1.3),
            "hero": r.uniform(0.4, 1.6) * (1.5 if "martial" in tr else 1.0) * (0.6 if left else 1.0),
            "ruler": r.uniform(0.6, 1.8) if mon else 0.0,
            "royal": r.uniform(0.6, 1.6) if mon else 0.0,
            "feature": r.uniform(0.3, 1.5) * (1.4 if {"highland", "pastoral", "agrarian"} & tr else 1.0),
            "native": r.uniform(0.4, 1.4) * (1.8 if "insular" in tr else 1.0) * (1.4 if self.premodern else 1.0),
            "num": numbers if not self.premodern else 0.0,
            "dir": r.uniform(0.2, 0.9),
            "nation": r.uniform(0.6, 1.3),
            "facing": r.uniform(0.5, 1.2),
            "family": 1.2,
            "emblem": r.uniform(0.4, 1.2),
        }
        h = {"fam": fam, "scheme": scheme, "bureau": bureau, "agency_form": agency_form, "native_lead": native_lead,
             "native_services": r.random() < native_lead, "native_agencies": r.random() < native_lead + 0.12,
             "bw": bw, "terms": term_native, "term_gloss": term_gloss, "weights": weights, "emblem": self.emblem(cid, r, tr),
             "numbers": {}, "tpl": Counter(), "features": set(), "mods": Counter(), "rng": r}
        self.habits[cid] = h
        return h

    def emblem(self, cid: int, r: Rng, tr: set) -> str:
        cands: dict[str, float] = {}
        if self.wl is not None:
            for sp in self.wl.species:
                like = sp.get("likeness") or sp.get("archetype")
                like = ARCHETYPE_EMBLEM.get(like, like)
                if like in EMBLEM_ANIMALS and any(c == cid for c, _ in sp.get("countries") or []):
                    cands[like] = cands.get(like, 0) + 3.0
        for t in sorted(tr):
            for e in TRAIT_EMBLEM.get(t, []):
                cands[e] = cands.get(e, 0) + 2.0
        for c in EMBLEM_COLOURS:
            cands.setdefault(c, 0.6)
        taken = {h["emblem"] for h in self.habits.values()}
        items = sorted(cands)
        free = [e for e in items if e not in taken] or items
        return self.pick(r, free, [cands[e] for e in free])

    # ------------------------------------------------------------------ people worth naming things after
    def _heroes(self):
        H = self.hist
        self.generals: dict[int, list[int]] = {}
        self.founders: dict[int, list[int]] = {}
        self.revolutionaries: dict[int, list[int]] = {}
        for f in H.figures:
            if f.polity < 0 or f.died is None:
                continue
            if "general" in f.roles and f.deeds.get("battles_won", 0) >= 1:
                self.generals.setdefault(f.polity, []).append(f.id)
            if "founder" in f.roles:
                self.founders.setdefault(f.polity, []).append(f.id)
            if {"revolutionary", "reformer"} & set(f.roles):
                self.revolutionaries.setdefault(f.polity, []).append(f.id)
        for d in (self.generals,):
            for k in d:
                d[k].sort(key=lambda i: (-H.figures[i].deeds.get("battles_won", 0), i))
        # commanders who won battles at a town, and in a war, for a country
        self.victor_at: dict[tuple[int, int], list[tuple[int, int]]] = {}
        self.victor_in: dict[tuple[int, int], list[tuple[int, int]]] = {}
        for e in H.events:
            if e.type != "battle" or not e.data:
                continue
            victor = e.data.get("victor")
            if victor is None:
                continue
            for p in e.participants:
                if p["kind"] == "figure" and p.get("role") == "victorious commander":
                    fig = H.figures[p["id"]]
                    if fig.died is None:
                        continue
                    if e.location and e.location.get("kind") == "settlement":
                        self.victor_at.setdefault((victor, e.location["id"]), []).append((fig.id, e.id))
                    if e.parent >= 0:
                        self.victor_in.setdefault((victor, e.parent), []).append((fig.id, e.id))

    def hero_for(self, cid: int, inst: dict | None, r: Rng, peek: bool = False):
        """A hero to name a site after: (figure, why, event) — the victor of a battle fought there, a commander of the war that
        caused it, a famous general, then founders and revolutionaries."""
        cands: list[tuple[int, str, int]] = []
        if inst is not None:
            cands += [(f, "victor_here", e) for f, e in self.victor_at.get((cid, inst["settlement"]), [])]
            if inst.get("cause", -1) >= 0:
                cands += [(f, "victor_war", e) for f, e in self.victor_in.get((cid, inst["cause"]), [])]
        gens = self.generals.get(cid, [])
        top = gens[:6]
        cands += [(f, "general", -1) for f in sorted(top, key=lambda _: r.random())] if not peek else [(f, "general", -1) for f in top]
        cands += [(f, "founder", -1) for f in self.founders.get(cid, [])]
        if self.fam(cid) in ("left", "rep", "fed"):
            cands += [(f, "revolutionary", -1) for f in self.revolutionaries.get(cid, [])]
        for c in cands:
            if c[0] not in self.used_heroes:
                if not peek:
                    self.used_heroes.add(c[0])
                return c
        return None

    def ruler_for(self, cid: int, built: int, peek: bool = False):
        """The monarch who reigned when a site was built, else the most recent dead one not yet honoured."""
        rulers = [x for x in self.C[cid].rulers if 0 <= x[0] < len(self.hist.figures)]
        dead = [x for x in rulers if self.hist.figures[x[0]].died is not None and x[0] not in self.used_heroes]
        at = [x for x in dead if x[1] <= built <= (x[2] if x[2] is not None else self.T)]
        pick = (at or sorted(dead, key=lambda x: -x[1]))[:1]
        if not pick:
            return None
        f = pick[0][0]
        if not peek:
            self.used_heroes.add(f)
        return (f, "ruler_built" if at else "ruler", -1)

    # ------------------------------------------------------------------ places
    def _places(self):
        self.features = []
        geo = self.geo
        if geo is None:
            return
        P = geo.mesh.points
        self.P = P
        self.spacing = float(getattr(geo.mesh, "spacing", 0) or math.sqrt(geo.mesh.width * geo.mesh.height / max(1, geo.mesh.n)))
        for f in geo.features:
            if f.kind in ("river", "mountain_range", "lake", "island", "sea") and f.cells:
                pts = P[np.asarray(f.cells[:4000], dtype=int)]
                self.features.append((f.id, f.kind, pts))

    def feature_near(self, cell: int, kinds: tuple, reach: float = 2.6):
        if self.geo is None or cell is None or cell < 0:
            return None
        p = self.P[cell]
        best, bd = None, reach * self.spacing
        for fid, kind, pts in self.features:
            if kind not in kinds:
                continue
            d = float(np.min(np.hypot(pts[:, 0] - p[0], pts[:, 1] - p[1])))
            if kind == "mountain_range":
                d *= 0.8
            if d < bd:
                best, bd = fid, d
        return best

    def direction(self, cid: int, cell: int) -> str | None:
        cap = self.capital(cid)
        if self.geo is None or cap < 0:
            return None
        a = self.P[self.hist.settlements[cap].cell]
        b = self.P[cell]
        dx, dy = float(b[0] - a[0]), float(b[1] - a[1])
        if math.hypot(dx, dy) < 3.5 * self.spacing:
            return "centre"
        if abs(dx) > abs(dy):
            return "east" if dx > 0 else "west"
        return "south" if dy > 0 else "north"

    def biome_concept(self, cell: int) -> str | None:
        if self.geo is None or cell is None or cell < 0:
            return None
        from .geography.biomes import BIOME_KEYS
        b = int(self.geo.biome[cell])
        return BIOME_CONCEPT.get(BIOME_KEYS[b]) if 0 <= b < len(BIOME_KEYS) else None

    # ------------------------------------------------------------------ services and agencies
    def force_names(self, res: dict):
        for f in self.mil.forces:
            cid = f["country"]
            h = self.habit(cid)
            fam = h["fam"]
            L = self.L(cid)
            r = Rng(derive_seed(self.seed, "mil-force", f["id"]))
            kind = f["kind"]
            native, gloss = self.native_unique(L, NATIVE_OPTIONS.get(kind, [["war", "host"]]), r, h["emblem"])
            ctx = {"A": tok("country", cid, "adj"), "C": tok("country", cid), "P": tok("culture", self.C[cid].culture),
                   "H": tok("settlement", f["hq"]), "N": native,
                   "E": _cap(h["emblem"]) if h["emblem"] in EMBLEM_HERALDIC else None,
                   "R": tok("religion", self.C[cid].religions[-1][0]) if self.C[cid].religions else None,
                   "Cap": tok("settlement", self.capital(cid)) if self.capital(cid) >= 0 else None}
            if kind in MAIN:
                tpl = SCHEMES[h["scheme"]][1][kind]
                official = _article(tpl.format(**{k: v for k, v in ctx.items() if v is not None}))
            elif kind in AGENCIES:
                official = self.agency_name(f, h, ctx, r)
            else:
                self.last_template = ""
                official = self.from_forms(kind, fam, ctx, h, r)
                if "{E}" in self.last_template and "{N}" not in self.last_template and h["emblem"] not in gloss.split():
                    head = (NATIVE_OPTIONS.get(kind) or [["war", "host"]])[0][-1]
                    n2, g2 = self.native_unique(L, [[h["emblem"], head]], r, h["emblem"])
                    if n2 != native:
                        self.used_native.discard(native)
                        native, gloss = n2, g2
            if self.taken(official):
                official = _article(f"{ctx['A']} " + official.removeprefix("the "))
            self.take(official)
            rec = {"name": official, "native": native, "gloss": gloss}
            lead = (kind in MAIN and h["native_services"] and r.random() < 0.65) or \
                   (kind in AGENCIES and h["native_agencies"] and r.random() < 0.55) or \
                   (kind in ("guard", "special_forces", "secret_police", "spymaster") and h["native_services"] and r.random() < 0.5)
            if lead and native not in official:
                rec = {"name": f"the {native}", "official": official, "native": native, "gloss": gloss}
            res["forces"][str(f["id"])] = rec

    def from_forms(self, kind: str, fam: str, ctx: dict, h: dict, r: Rng) -> str:
        table = POST_FORMS.get(kind) if self.post and kind in POST_FORMS else FORCE_FORMS.get(kind, [])
        forms = [t for t, tags in table if _fits(tags, fam) and not (self.post and any(b in t for b in POST_BANNED))] or \
                [f"{{A}} {kind.replace('_', ' ').title()}"]
        out = []
        for t in forms:
            need = {m.group(1) for m in PH.finditer(t)}
            if any(ctx.get(n) is None for n in need):
                continue
            name = _article(t.format(**{k: v for k, v in ctx.items() if v is not None}))
            if fam == "imp":
                name = name.replace("Royal", "Imperial")
            if self.taken(name):
                continue
            w = r.uniform(0.5, 1.5) / (1 + 3.0 * self.world_tpl[("force", t)])
            w *= 1.5 if fam in dict(table).get(t, "").split() else 1.0
            out.append((t, name, w))
        if not out:
            return _article(f"{ctx['A']} {kind.replace('_', ' ').title()}")
        t, name, _ = self.pick(r, out, [w for *_, w in out])
        self.world_tpl[("force", t)] += 1
        self.last_template = t
        return name

    def agency_name(self, f: dict, h: dict, ctx: dict, r: Rng) -> str:
        kind, fam = f["kind"], h["fam"]
        domains = DOMAINS[kind]
        dw = [1.0 / (1 + 1.5 * self.world_tpl[("domain", d)]) for d in domains]
        D = self.pick(r, domains, dw)
        bodies = BODIES.get(fam, BODIES["rep"])
        B = h["bureau"] if r.random() < 0.7 else self.pick(r, bodies, [1.0] * len(bodies))
        if kind in ("military_intel", "counterintel") and B in ("Bureau", "Office", "Department", "Directorate") and r.random() < 0.3:
            for o in sorted(ORDINALS[:5], key=lambda _: r.random()):
                name = f"the {o} {B} of the {ctx['A']} General Staff" if kind == "military_intel" else f"the {o} {B} of {ctx['C']}"
                if not self.taken(name):
                    return name
        forms = [t for t, tags in AGENCY_FORMS if _fits(tags, fam)]
        if kind not in ("internal_security", "secret_police"):
            forms = [t for t in forms if not t.startswith("Ministry")]
        if B != "Committee":
            forms = [t for t in forms if not t.startswith("Committee")] or forms
        first = D.split()[0]
        forms = [t for t in forms if not t.startswith(first)] or forms
        order = [h["agency_form"]] if h["agency_form"] in forms and r.random() < 0.65 else []
        order += sorted(forms, key=lambda _: r.random())
        for t in order:
            name = _article(t.format(D=D, B=B, A=ctx["A"]))
            if not self.taken(name):
                self.world_tpl[("domain", D)] += 1
                return name
        return _article(f"{ctx['A']} {D} {B}")

    # ------------------------------------------------------------------ installations
    def installation_names(self, res: dict):
        fam_names = self.out.get("families", {})
        for i in self.mil.installations:
            cid = i["country"]
            h = self.habit(cid)
            r = Rng(derive_seed(self.seed, "mil-inst", i["id"]))
            k = i["kind"]
            if k == "fortress" and i["landmark"] >= 0:
                res["installations"][str(i["id"])] = {"name": tok("landmark", i["landmark"]), "native": None, "gloss": None}
                self.take(tok("landmark", i["landmark"]))
                continue
            builder = i["builder"] if 0 <= i["builder"] < len(self.C) else cid
            L = self.L(builder)
            fam_name = fam_names.get(str(i["family"]), {}).get("name") if i["family"] >= 0 else None
            ctx = _InstCtx(self, i, cid, h, L, r, fam_name)
            forms = INST_FORMS.get(k, INST_DEFAULT)
            if self.post:
                forms = [f for f in forms if not any(b in f[0] for b in POST_BANNED)] + INST_POST.get(k, [])
            cands = []
            tags = {}
            for t, tag, era, w in forms:
                tags[t] = tag
                if era == "x" and not self.post:
                    continue
                if era not in ("a", "x") and era != self.era:
                    continue
                tw = h["weights"].get(tag, 1.0)
                if tw <= 0:
                    continue
                if not ctx.available(t):
                    continue
                w *= tw / (1 + 2.2 * h["tpl"][(k, t)]) / (1 + 0.9 * h["tpl"][("tag", tag)]) / (1 + 0.8 * self.world_tpl[("inst", k, t)])
                cands.append((t, w))
            rec = None
            for _ in range(8):
                if not cands:
                    break
                t = self.pick(r, [c[0] for c in cands], [c[1] for c in cands])
                cands = [c for c in cands if c[0] != t]
                name = ctx.fill(t)
                if name and not self.taken(name):
                    h["tpl"][(k, t)] += 1
                    h["tpl"][("tag", tags[t])] += 1
                    self.world_tpl[("inst", k, t)] += 1
                    if ctx._mod:
                        h["mods"][ctx._mod] += 1
                    for fk in ("feature", "sea"):
                        if "{" + fk + "}" in t:
                            h["features"].add(getattr(ctx, fk))
                    rec = {"name": name, "native": ctx.native, "gloss": ctx.gloss}
                    if ctx.named_for:
                        rec["named_for"] = ctx.named_for
                    break
                ctx.release()
            if rec is None:
                kind_word = k.replace("_", " ").title()
                name = f"{tok('settlement', i['settlement'])} {kind_word}"
                n = 2
                while self.taken(name):
                    name = f"{tok('settlement', i['settlement'])} {kind_word} No. {n}"
                    n += 1
                rec = {"name": name, "native": None, "gloss": None}
            self.take(rec["name"])
            res["installations"][str(i["id"])] = rec


class _InstCtx:
    """Fills an installation template's placeholders, holding back heroes and native names until a name is accepted."""

    def __init__(self, N: _Names, inst: dict, cid: int, h: dict, L, r: Rng, fam_name: str | None):
        self.N, self.i, self.cid, self.h, self.L, self.r, self.fam_name = N, inst, cid, h, L, r, fam_name
        self.native = self.gloss = None
        self.named_for = None
        self._taken: list[int] = []
        self._native_taken: list[str] = []
        self._mod = None
        cell = inst["cell"]
        kind = inst["kind"]
        naval = kind in ("naval_base", "shipyard", "coastal_battery")
        self.feature = N.feature_near(cell, ("island", "lake", "river", "mountain_range") if not naval else ("island", "lake"))
        self.sea = N.feature_near(cell, ("sea",), reach=3.5) if naval else None
        if self.feature in h["features"]:
            self.feature = None
        if self.sea in h["features"]:
            self.sea = None
        self.dir = N.direction(cid, cell)
        self.biome = N.biome_concept(cell)

    def available(self, t: str) -> bool:
        N, i = self.N, self.i
        for m in PH.finditer(t):
            p = m.group(1)
            if p in ("hero_f", "hero_s") and N.hero_for(self.cid, i, self.r, peek=True) is None:
                return False
            if p == "ruler_s" and N.ruler_for(self.cid, i["built"], peek=True) is None:
                return False
            if p == "feature" and self.feature is None:
                return False
            if p == "sea" and self.sea is None:
                return False
            if p == "Dir" and self.dir is None:
                return False
            if p == "Dir2" and self.dir in (None, "centre"):
                return False
            if p == "facing" and i.get("facing", -1) < 0:
                return False
            if p == "fam" and not self.fam_name:
                return False
            if p == "Royal" and self.h["fam"] not in ("mon", "imp"):
                return False
            if p == "E" and self.h["emblem"] not in EMBLEM_HERALDIC:
                return False
        return True

    def release(self):
        for f in self._taken:
            self.N.used_heroes.discard(f)
        for n in self._native_taken:
            self.N.used_native.discard(n)
        self._taken, self._native_taken = [], []
        self._mod = None
        self.native = self.gloss = None
        self.named_for = None

    def native_word(self, head: str) -> str:
        N, h = self.N, self.h
        head_c = NATIVE_HEADS.get(head, head)
        ctxm = [m for m in (self.dir if self.dir not in (None, "centre") else None, self.biome, h["emblem"]) if m]
        extra = sorted(NATIVE_MODIFIERS, key=lambda _: self.r.random())[:3]
        used = h["mods"]
        mods = sorted(ctxm + extra, key=lambda m: self.r.random() * (0.55 if m in ctxm else 1.0) * (1 + 1.5 * used[m]))
        for m in mods:
            if m == head_c:
                continue
            n = self.L.compound([m, head_c])
            if n not in N.used_native:
                N.used_native.add(n)
                self._native_taken.append(n)
                self._mod = m
                self.native, self.gloss = n, _gloss([m, head_c])
                return n
        n = self.L.compound([mods[0], head_c])
        self.native, self.gloss = n, _gloss([mods[0], head_c])
        return n

    def number(self) -> int:
        k = self.i["kind"]
        state = self.h["numbers"]
        lo, hi = {"airfield": (101, 190), "strategic": (100, 900), "naval_base": (1, 30), "shipyard": (100, 600)}.get(k, (2, 60))
        cur = state.get(k)
        nxt = self.r.randint(lo, hi) if cur is None else cur + self.r.randint(1, 9)
        state[k] = nxt
        return nxt

    def fill(self, t: str) -> str | None:
        N, i, h = self.N, self.i, self.h
        vals: dict[str, str] = {}
        terms = h["terms"]
        for m in PH.finditer(t):
            p, arg = m.group(1), m.group(2)
            key = m.group(0)
            if key in vals:
                continue
            if p == "town":
                v = tok("settlement", i["settlement"])
            elif p in ("hero_f", "hero_s"):
                c = N.hero_for(self.cid, i, self.r)
                if c is None:
                    return None
                self._taken.append(c[0])
                v = tok("figure", c[0], "family" if p == "hero_f" else "short")
                self.named_for = {"figure": c[0], "why": c[1], "event": c[2]}
            elif p == "ruler_s":
                c = N.ruler_for(self.cid, i["built"])
                if c is None:
                    return None
                self._taken.append(c[0])
                v = tok("figure", c[0], "short")
                self.named_for = {"figure": c[0], "why": c[1], "event": -1}
            elif p == "feature":
                v = tok("feature", self.feature)
                self.named_for = self.named_for or {"feature": self.feature}
            elif p == "sea":
                v = tok("feature", self.sea)
                self.named_for = self.named_for or {"feature": self.sea}
            elif p == "native":
                v = self.native_word(arg or "hold")
            elif p == "BW":
                if "barracks" in terms:
                    v = terms["barracks"]
                    self.native, self.gloss = v, h["term_gloss"]["barracks"]
                else:
                    v = h["bw"]
            elif p in ("Fort", "Camp"):
                key2 = p.lower()
                if key2 in terms:
                    v = terms[key2]
                    self.native, self.gloss = self.native or v, self.gloss or h["term_gloss"][key2]
                else:
                    v = p
            elif p == "n":
                v = str(self.number())
            elif p == "A":
                v = tok("country", self.cid, "adj")
            elif p == "C":
                v = tok("country", self.cid)
            elif p == "Dir":
                v = DIR_WORD[self.dir]
            elif p == "Dir2":
                v = self.dir.capitalize()
            elif p == "facing":
                v = tok("country", i["facing"], "adj")
            elif p == "fam":
                v = self.fam_name
            elif p == "Royal":
                v = "Imperial " if h["fam"] == "imp" else "Royal "
            elif p == "Lt":
                v = "ABCDEFGHKLMNPRSTVXZ"[int(self.r.random() * 19)]
            elif p == "E":
                v = _cap(h["emblem"])
            elif p == "Kind":
                v = i["kind"].replace("_", " ").title()
            else:
                return None
            vals[key] = v
        out = t
        for key, v in vals.items():
            out = out.replace(key, v)
        words = N.plain(out).split()
        if any(a == b for a, b in zip(words, words[1:])):
            return None
        # "the Royal Barracks at …" and similar read without a doubled word; "Camp Camp" never happens
        return out.replace("  ", " ").strip()


def military_names(mil, out: dict, lang, hist, wl, seed: int, setting, geo=None) -> None:
    res: dict = {"forces": {}, "installations": {}, "equipment": {}, "programmes": {}, "decorations": {}, "associations": {},
                 "songs": {}, "emblems": {}}
    C = hist.countries
    premodern = setting.era_at(hist.present_year, hist.present_year).tech in PREMODERN
    T = hist.present_year
    NB = _Names(mil, out, lang, hist, wl, seed, setting, geo)
    for cid_s in sorted(mil.countries, key=int):
        NB.habit(int(cid_s))

    NB.force_names(res)
    NB.installation_names(res)
    for cid, h in NB.habits.items():
        res["emblems"][str(cid)] = h["emblem"]

    # ------------------------------------------------------------ equipment
    species_by_country: dict[int, list] = {}
    if wl is not None:
        for sp in wl.species:
            if (sp.get("likeness") or sp.get("archetype")) in PREDATOR_LIKE:
                for c, share in sp.get("countries") or []:
                    species_by_country.setdefault(c, []).append(sp["id"])
    ship_names: set[str] = set()
    for d in mil.equipment:
        cid = d["country"]
        L = lang(C[cid].culture)
        r = Rng(derive_seed(seed, "mil-kit", d["id"]))
        key = d["key"]
        y = d["introduced"]
        native, gloss = None, None
        if key == "war_beast":
            name = f"{tok('species', d['species'])} of {tok('country', cid)}"
        elif key in SHIPS:
            hc = NB.hero_for(cid, None, r) if r.random() < 0.5 else None
            if hc is not None:
                cls = tok("figure", hc[0], "short")
            else:
                towns = C[cid].capitals
                sids = [t[0] for t in towns] or [0]
                cls = tok("settlement", sids[min(len(sids) - 1, int(r.random() * len(sids)))])
            if cls in ship_names:
                native, gloss = NB.native_unique(L, [[m, "ship"] for m in ("storm", "star", "wave", "iron", "dawn", "wolf",
                                                                           NB.habit(cid)["emblem"])], r, NB.habit(cid)["emblem"])
                cls = native
            ship_names.add(cls)
            name = f"{cls} class"
        elif d["relic"]:
            native, gloss = _native(L, ["old", r.choice(["iron", "thunder", "beast", "hammer"])])
            name = native
        elif key in DESIGNATION and not premodern and key not in ("technical", "tube_mortar"):
            prefix = DESIGNATION[key]
            num = d["model"] * 10 + (d["name_spec"].get("salt", 0) % 9) + (y % 7)
            if setting.key == "scifi" or key in ("gauss_rifle", "exo_armour"):
                name = f"Mk {d['model'] + 1} {prefix}-{num}"
            elif key in ("breechloader", "bolt_rifle", "machine_gun", "rifled_gun", "howitzer"):
                name = f"{prefix}/{y % 100:02d}"
            else:
                name = f"{prefix}-{num}"
            if key in CREATURE_NAMED and species_by_country.get(cid) and r.random() < 0.7:
                sp = species_by_country[cid][int(r.random() * len(species_by_country[cid]))]
                name = f"{name} {tok('species', sp)}"
            else:
                native, gloss = _native(L, [r.choice(["storm", "thunder", "spear", "hammer", "arrow", "shield", "wolf", "hawk"])])
                if key not in ("assault_rifle", "body_armour", "air_defence", "ballistic_missile", "breechloader", "bolt_rifle"):
                    name = f"{name} {native}"
        elif setting.era_at(y, T).tech == "early_modern":
            name = f"Pattern {y}"
        else:
            native, gloss = _native(L, [r.choice(["iron", "bright", "long", "red", "black", "storm", "wolf", "oak"]), key.split("_")[0]])
            name = native
        res["equipment"][str(d["id"])] = {"name": name, "native": native, "gloss": gloss}

    # ------------------------------------------------------------ procurement programmes: modern names for big ones
    for p in mil.programmes:
        d = mil.equipment[p["design"]]
        if premodern or p["reserve"] or d["category"] in ("infantry_weapon", "armour"):
            continue
        r = Rng(derive_seed(seed, "mil-prog", p["id"]))
        if r.random() < 0.6:
            L = lang(C[p["country"]].culture)
            native, gloss = _native(L, [r.choice(["new", "far", "sharp", "high", "swift", "steel"]), r.choice(["shield", "spear", "eye", "wing", "keel"])])
            res["programmes"][str(p["id"])] = {"name": f"Project {native}", "gloss": gloss}

    # ------------------------------------------------------------ honours, associations, songs
    for cid_s, prof in mil.countries.items():
        cid = int(cid_s)
        L = lang(C[cid].culture)
        cul = prof.get("culture", {})
        decs = []
        for i, d in enumerate(cul.get("decorations", [])):
            r = Rng(derive_seed(seed, "mil-dec", cid, i))
            k = d["kind"]
            spec = d.get("name_spec", {})
            if k == "valour" and spec.get("figure") is not None:
                noun = "Spurs" if premodern and setting.era_at(d["founded"], T).tech in ("ancient", "medieval") else "Cross"
                decs.append({"name": f"the {noun} of {tok('figure', spec['figure'])}", "native": None, "gloss": None})
            elif k == "campaign" and spec.get("war") is not None:
                decs.append({"name": f"{tok('event', spec['war'])} Medal", "native": None, "gloss": None})
            else:
                native, gloss = _native(L, spec.get("concepts") or ["honour"])
                noun = {"valour": "Star", "merit": "Order", "wound": "Heart", "service": "Medal"}.get(k, "Medal")
                name = f"the Order of the {native}" if k == "merit" else f"the {native} {noun}"
                decs.append({"name": name, "native": native, "gloss": gloss})
        res["decorations"][cid_s] = decs
        assoc = []
        for a in cul.get("associations", []):
            if a["kind"] == "brotherhood":
                assoc.append({"name": f"the Brotherhood of {tok('event', a['event'])}"})
            else:
                assoc.append({"name": f"the League of Veterans of {tok('event', a['event'])}" if a["stance"] != "revanchist"
                              else f"the {tok('event', a['event'])} Veterans' Front"})
        res["associations"][cid_s] = assoc
        songs = []
        for s in cul.get("songs", []):
            native, gloss = _native(L, s["name_spec"]["concepts"])
            songs.append({"name": native, "gloss": gloss})
        res["songs"][cid_s] = songs
    out["military"] = res
