"""Naming stage: languages and names for every entity.

Runs after history, from the ``name_spec`` each entity recorded when it was created.
Because names never feed back into structure, the stage can be re-rolled on its own
("new names") without changing a single border, date or relationship.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from .config import WorldConfig
from .culture.cultures import Cultures
from .culture.language import GLOSS, Language, cap
from .geography import Geography
from .history import History
from .model import tok
from .rng import Rng, derive_seed
from .settings import GOVERNMENTS, get_setting

NUMBER_WORDS = ["Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven",
                "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen", "Twenty",
                "Twenty-One", "Twenty-Two", "Twenty-Three", "Twenty-Four", "Twenty-Five"]
ORDINALS = ["", "", "Second ", "Third ", "Fourth ", "Fifth ", "Sixth ", "Seventh ", "Eighth "]
FEATURE_MODS = ["white", "black", "red", "green", "long", "bright", "deep", "cold", "swift", "great", "silver",
                "gold", "grey", "blue", "dark", "still", "high", "old"]
REALM_CONCEPT = {"empire": "great", "theocracy": "holy", "republic": "people", "federal_republic": "people",
                 "merchant_republic": "coin", "city_state": "town", "commune": "people", "magocracy": "star"}
PLURAL_SCHISM = {"new": "Reformed", "true": "True", "old": "Old", "pure": "Pure", "north": "Northern",
                 "south": "Southern", "east": "Eastern", "west": "Western"}


def roman(n: int) -> str:
    vals = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
            (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, s in vals:
        while n >= v:
            out += s
            n -= v
    return out


@dataclass
class Names:
    data: dict

    def to_json(self) -> dict:
        return self.data

    @classmethod
    def from_json(cls, d: dict) -> "Names":
        return cls(data=d)

    def get(self, kind: str, id_: int, field: str = "name", default: str = "") -> str:
        return self.data.get(kind, {}).get(str(id_), {}).get(field, default)


def build_languages(cfg: WorldConfig, cul: Cultures, hist: History):
    """The world's languages, rebuilt deterministically from the naming seed (other stages use them too)."""
    seed = cfg.stage_seed("naming")
    cultures = hist.cultures or cul.cultures
    protos: dict[int, Language] = {}
    langs: dict[int, Language] = {}
    for c in cultures:   # parents always precede their daughter cultures
        if c.parent >= 0 and c.parent in langs:
            donor = langs.get(getattr(c, "secondary", -1))
            langs[c.id] = Language(c.inspirations, derive_seed(seed, "lang", c.id), proto=langs[c.parent], daughter=True,
                                   donor=donor)
            continue
        if c.proto not in protos:
            protos[c.proto] = Language(c.inspirations, derive_seed(seed, "proto", c.proto))
        langs[c.id] = Language(c.inspirations, derive_seed(seed, "lang", c.id), proto=protos[c.proto])

    def lang(cid: int) -> Language:
        return langs.get(cid) or next(iter(langs.values()))
    return lang


def generate_names(cfg: WorldConfig, geo: Geography, cul: Cultures, hist: History, pres=None, wl=None, soc=None,
                   cit=None, her=None, mil=None) -> Names:
    seed = cfg.stage_seed("naming")
    setting = get_setting(cfg.setting)
    cultures = hist.cultures or cul.cultures
    lang = build_languages(cfg, cul, hist)

    out: dict[str, dict] = defaultdict(dict)
    used: set[str] = set()

    # ------------------------------------------------------------ cultures & languages
    for c in cultures:
        L = lang(c.id)
        name = L.root("people")
        salt = 0
        while name in used and salt < 10:
            salt += 1
            name = L.root("people", salt)
        used.add(name)
        adj = L.adjective(name)
        traditions = [L.compound(t["concepts"]) if t.get("concepts") else "" for t in c.traditions]
        out["cultures"][str(c.id)] = {"name": name, "adjective": adj, "traditions": traditions}
        sample = ["river", "mountain", "town", "fort", "sea", "sun", "moon", "white", "great", "new", "holy", "harbor"]
        out["languages"][str(c.id)] = {
            "name": adj, "family": c.proto, "inspirations": c.inspirations, "head_first": L.head_first,
            "words": {k: L.morpheme(k) for k in sample},
            "sound_changes": L.describe_changes(), "parent": c.parent, "donor": getattr(c, "secondary", -1),
        }

    # ------------------------------------------------------------ settlements
    alt_mods = ["old", "high", "low", "great", "little", "north", "south", "east", "west", "red", "white", "green"]
    for s in hist.settlements:
        spec = s.name_spec or {}
        cid = spec.get("culture", s.culture)
        L = lang(cid)
        concepts = list(spec.get("concepts", ["town"]))
        if "new_of" in spec and str(spec["new_of"]) in out["settlements"]:
            base = out["settlements"][str(spec["new_of"])]["name"]
            new = cap(L.morpheme("new"))
            name = f"{new} {base}" if not L.head_first else f"{base} {new}"
            ety = {"culture": cid, "new_of": spec["new_of"], "words": [L.morpheme("new")], "concepts": ["new"]}
        else:
            name = L.compound(concepts)
            ety = {"culture": cid, "concepts": concepts, "words": [L.morpheme(c) for c in concepts]}
        rng = Rng(derive_seed(seed, "settlement", s.id))
        if len(name) < 5 and "new_of" not in spec:
            concepts = [rng.choice(alt_mods)] + concepts[-1:]
            name = L.compound(concepts)
            ety = {"culture": cid, "concepts": concepts, "words": [L.morpheme(c) for c in concepts]}
        tries = 0
        while name in used and tries < 8:
            concepts = [rng.choice(alt_mods)] + concepts[-1:]
            name = L.compound(concepts)
            ety = {"culture": cid, "concepts": concepts, "words": [L.morpheme(c) for c in concepts]}
            tries += 1
        if name in used:
            name = f"{name} {roman(tries)}"
        used.add(name)
        ety["glosses"] = [GLOSS.get(c, c) for c in ety["concepts"]]
        out["settlements"][str(s.id)] = {"name": name, "etymology": ety}

    # ------------------------------------------------------------ features
    pts = geo.mesh.points
    founded_cell: dict[int, tuple[int, int]] = {}
    for s in hist.settlements:
        founded_cell[s.cell] = (s.founded, s.founder_culture)

    def namer_for(cells: list[int], label_cell: int) -> int:
        best = None
        for c in cells:
            for x in [c] + list(geo.mesh.neighbors[c]):
                if x in founded_cell and (best is None or founded_cell[x][0] < best[0]):
                    best = founded_cell[x]
        if best is not None:
            return best[1]
        lx, ly = pts[label_cell]
        if not hist.settlements:
            return cultures[0].id if cultures else 0
        near = min(hist.settlements, key=lambda s: (pts[s.cell][0] - lx) ** 2 + (pts[s.cell][1] - ly) ** 2)
        return near.founder_culture

    biggest_port: dict[int, int] = {}
    for f in geo.features:
        rng = Rng(derive_seed(seed, "feature", f.id))
        mod = rng.choice(FEATURE_MODS)
        if f.kind == "island" and f.data.get("minor"):
            continue
        cells = f.cells if len(f.cells) < 400 else f.cells[:: max(1, len(f.cells) // 400)]
        if f.kind in ("sea", "ocean", "gulf"):
            coast = [c for c in f.cells if any(geo.water[nb] == 0 for nb in geo.mesh.neighbors[c])]
            land_cells = {nb for c in coast for nb in geo.mesh.neighbors[c] if geo.water[nb] == 0}
            cid = namer_for(sorted(land_cells), f.label_cell)
        else:
            cid = namer_for(cells, f.label_cell)
        L = lang(cid)
        if f.kind == "river":
            root = L.compound([mod, "river"])
            name = f"{root} River"
        elif f.kind == "mountain_range":
            root = L.compound([mod, "mountain"])
            peak = f.data.get("peak_m", 0)
            name = f"{root} Mountains" if peak > 2400 else (f"{root} Hills" if peak < 1400 else f"{root} Range")
        elif f.kind == "lake":
            root = L.compound([mod, "lake"])
            name = f"Lake {root}"
        elif f.kind == "salt_flat":
            root = L.compound([mod, "salt"])
            name = f"{root} Salt Flats"
        elif f.kind == "ocean":
            root = L.compound([mod, "sea"])
            name = f"{root} Ocean"
        elif f.kind == "sea":
            root = L.compound([mod, "sea"])
            name = f"{root} Sea"
        elif f.kind == "gulf":
            root = L.compound([mod, "bay"])
            name = f"Gulf of {root}"
        elif f.kind == "continent":
            root = L.compound([mod, "land"])
            name = root
        else:
            root = L.compound([mod, "island"])
            name = root if len(f.cells) > 30 else f"{root} Island"
        tries = 0
        while name in used and tries < 5:
            mod = rng.choice(FEATURE_MODS)
            root2 = L.compound([mod, f.kind.split("_")[0] if f.kind != "mountain_range" else "peak"])
            name = name.replace(root, root2)
            root = root2
            tries += 1
        used.add(name)
        out["features"][str(f.id)] = {"name": name, "root": root, "named_by": cid,
                                      "glosses": [mod, f.kind.replace("_", " ")]}

    # ------------------------------------------------------------ countries
    for c in hist.countries:
        spec = c.name_spec or {}
        L = lang(spec.get("culture", c.culture))
        form = spec.get("form", "capital")
        rng = Rng(derive_seed(seed, "country", c.id))
        people = out["cultures"].get(str(spec.get("culture", c.culture)), {}).get("name", L.root("people"))
        if form == "people":
            name = cap(people.lower() + L.morpheme("land"))
            if len(name) > 10:
                name = people
        elif form == "region" and str(spec.get("feature")) in out["features"]:
            name = cap(out["features"][str(spec["feature"])]["root"].lower() + L.morpheme("land"))
            name = cap(name)
        else:
            name = out["settlements"].get(str(spec.get("capital", -1)), {}).get("name", L.compound(["realm"]))
        taken = {v["name"] for v in out["countries"].values()}
        if name in taken:
            name = cap(people.lower() + L.morpheme("land")) if form != "people" else L.compound([rng.choice(alt_mods), "land"])
            if name in taken:
                name = f"{cap(L.morpheme('new'))} {name}"
        gov = c.governments[-1][0] if c.governments else "feudal_monarchy"
        adj = L.adjective(name.split()[-1]) if " " in name else L.adjective(name)
        formal = GOVERNMENTS[gov]["form"].format(n=name, a=adj)
        realm_word = cap(L.morpheme(REALM_CONCEPT.get(gov, "realm")))
        endonym = f"{realm_word} {name}" if L.head_first else f"{name} {realm_word}"
        currency = L.morpheme(rng.choice(["coin", "silver", "gold"]))
        if len(currency) < 4:
            currency = L.root("coin").lower()
        out["countries"][str(c.id)] = {"name": name, "adjective": adj, "formal_name": formal, "endonym": endonym,
                                       "currency": currency}

    # ------------------------------------------------------------ dynasties
    for d in hist.dynasties:
        L = lang(d.culture)
        rng = Rng(derive_seed(seed, "dynasty", d.id))
        seat = d.name_spec.get("seat", -1)
        if seat >= 0 and rng.random() < 0.35 and str(seat) in out["settlements"]:
            base = out["settlements"][str(seat)]["name"]
        else:
            base = L.compound(rng.sample(["stone", "oak", "wolf", "eagle", "iron", "river", "hill", "gold", "silver",
                                          "sun", "star", "bear", "ash", "red", "white", "black"], 2))
            if len(base) < 5:
                base = L.root("house", d.id)
        style = d.name_spec.get("style", "house")
        display = {"house": f"House {base}", "line": f"the {base} dynasty", "clan": f"Clan {base}"}.get(style, f"House {base}")
        pool = [lang(d.culture).given_name(Rng(derive_seed(seed, "pool", d.id, i))) for i in range(d.pool_size)]
        out["dynasties"][str(d.id)] = {"name": base, "display": display, "pool": pool}

    # ------------------------------------------------------------ figures
    givens: dict[int, str] = {}
    for f in hist.figures:
        spec = f.name_spec or {}
        L = lang(spec.get("culture", f.culture))
        d = spec.get("dynasty", -1)
        if d >= 0 and "pool" in spec and str(d) in out["dynasties"]:
            pool = out["dynasties"][str(d)]["pool"]
            given = pool[min(spec["pool"], len(pool) - 1)]
        else:
            given = L.given_name(Rng(derive_seed(seed, "figure", f.id)))
        givens[f.id] = given
    reign_len: dict[int, int] = {}
    regnal: dict[int, int] = {}
    for c in hist.countries:
        counts: Counter = Counter()
        totals: Counter = Counter()
        monarchic = [r for r in c.rulers if hist.figures[r[0]].dynasty >= 0]
        for r in monarchic:
            totals[givens[r[0]]] += 1
        for r in c.rulers:
            fid, start, end = r[0], r[1], r[2]
            reign_len[fid] = (end if end is not None else hist.present_year) - start
        for r in monarchic:
            g = givens[r[0]]
            counts[g] += 1
            if totals[g] > 1:
                regnal[r[0]] = counts[g]
    for f in hist.figures:
        rng = Rng(derive_seed(seed, "epithet", f.id))
        L = lang(f.culture)
        given = givens[f.id]
        family = out["dynasties"][str(f.dynasty)]["name"] if f.dynasty >= 0 and str(f.dynasty) in out["dynasties"] \
            else L.compound(rng.sample(["stone", "oak", "hill", "river", "field", "ash", "wolf", "brook", "star"], 2))
        epithet = _epithet(f, reign_len.get(f.id), rng)
        if f.id in regnal:
            name = f"{given} {roman(regnal[f.id])}"
        elif "ruler" in f.roles and f.dynasty >= 0:
            name = given
        else:
            name = f"{given} {family}"
        full = f"{name} {epithet}" if epithet else name
        out["figures"][str(f.id)] = {"name": full, "short": name, "given": given, "family": family,
                                     "regnal": regnal.get(f.id), "epithet": epithet}

    # ------------------------------------------------------------ religions
    for r in hist.religions:
        cid = r.naming_culture if r.naming_culture >= 0 else (r.cultures[0] if r.cultures else 0)
        L = lang(cid)
        cname = out["cultures"].get(str(cid), {}).get("adjective", "Old")
        spec = r.name_spec or {}
        if r.kind == "folk":
            name = {"pantheon": f"the {cname} Pantheon", "animist": f"the {cname} Spirit Ways",
                    "ancestor": f"the {cname} Ancestor Rites", "dualist": f"the Faith of {L.compound(['light'])}",
                    "philosophical": f"the Way of {L.compound(['harmony'])}",
                    "monotheist": f"the Worship of {L.compound(['creation'])}"}.get(r.structure, f"the {cname} Faith")
        elif spec.get("pattern") == "reform" and str(spec.get("parent")) in out["religions"]:
            parent = out["religions"][str(spec["parent"])]["name"]
            base = parent[4:] if parent.startswith("the ") else parent
            name = f"the {PLURAL_SCHISM.get(spec.get('concepts', ['new'])[0], 'Reformed')} {base}"
        elif spec.get("pattern") == "prophet" and str(spec.get("figure")) in out["figures"]:
            name = f"the Faith of {givens[spec['figure']]}"
        else:
            concept = (spec.get("concepts") or ["light"])[0]
            name = f"the {L.compound([concept])} Faith"
        deities = [{"name": L.given_name(Rng(derive_seed(seed, "deity", r.id, i))), "domain": d["domain"],
                    "rank": d["rank"]} for i, d in enumerate(r.deities)]
        out["religions"][str(r.id)] = {"name": name, "deities": deities}

    # ------------------------------------------------------------ events
    ordinal_seen: Counter = Counter()
    for ev in hist.events:
        spec = ev.name_spec or {}
        name = None
        if ev.type == "war":
            att = ev.data.get("attackers", [])
            dfn = ev.data.get("defenders", [])
            pattern = spec.get("pattern", "belligerents")
            dur = (ev.end_year - ev.year) if ev.end_year is not None else None
            if pattern == "succession" and dfn:
                name = f"War of the {tok('country', dfn[0], 'adj')} Succession"
            elif pattern == "years" and dur is not None and 2 <= dur < len(NUMBER_WORDS):
                name = f"the {NUMBER_WORDS[dur]} Years' War"
            elif pattern == "place" and "settlement" in spec:
                name = f"the {tok('settlement', spec['settlement'])} War"
            elif att and dfn:
                name = f"the {tok('country', att[0], 'adj')}–{tok('country', dfn[0], 'adj')} War"
        elif ev.type in ("battle", "treaty", "border_settlement"):
            if spec.get("pattern") == "feature":
                key = ("feature", ev.type, spec["feature"])
                base = f"of the {tok('feature', spec['feature'])}"
            else:
                kind = "treaty" if ev.type == "border_settlement" else ev.type   # one sequence of treaties per town
                key = ("settlement", kind, spec.get("pattern"), spec.get("settlement"))
                base = f"of {tok('settlement', spec.get('settlement', -1))}"
            ordinal_seen[key] += 1
            k = ordinal_seen[key]
            label = "Battle" if ev.type == "battle" else "Treaty"
            if spec.get("pattern") == "siege":
                label = "Siege"
            name = f"{ORDINALS[k] if k < len(ORDINALS) else ''}{label} {base}"
        elif ev.type == "plague":
            name = f"the {spec.get('colour', 'Great')} Plague of {ev.year}"
        elif ev.type == "work":
            name = _work_title(ev, lang, out, hist)
        if name:
            out["events"][str(ev.id)] = {"name": name}

    # ------------------------------------------------------------ landmarks
    # the first built keeps a name; a later one that would share it takes a word from its own town, or the town's name
    landmark_names: set[str] = set()
    for lm in hist.landmarks:
        spec = lm.name_spec or {}
        L = lang(spec.get("culture", 0))
        native = L.compound([spec.get("concept", "great")])
        rel = hist.settlements[lm.settlement].religion
        chief = (out["religions"].get(str(rel), {}).get("deities") or [{"name": native}])[0]["name"]
        s = tok("settlement", lm.settlement)
        fig = spec.get("figure", -1)
        evn = spec.get("event", -1)
        t = lm.type
        names = {
            "palace": f"the {native} Palace", "temple": f"the Temple of {chief}", "shrine": f"the Shrine of {chief}",
            "fortress": f"{native} Castle" if setting.key not in ("scifi", "modern") else f"Fort {native}",
            "walls": f"the Walls of {s}", "bridge": f"the {native} Bridge", "market": f"the {native} Market",
            "exchange": f"the {s} Exchange", "lighthouse": f"the {native} Light", "university": f"the University of {s}",
            "academy": f"the {native} Academy", "observatory": f"the {native} Observatory",
            "assembly": f"the {native} Assembly", "railway_station": f"{s} Central Station",
            "stadium": f"the {native} Stadium", "tower": f"the {native} Tower", "mage_tower": f"the Tower of {native}",
            "spaceport": f"{s} Spaceport", "habitat_dome": f"the {native} Dome", "arcology": f"the {native} Arcology",
            "research_station": f"the {native} Research Station", "orbital_elevator": f"the {native} Elevator",
            "landing_monument": "the Landfall Monument", "airship_mast": f"the {native} Airship Mast",
            "monument": f"the {native} Monument",
        }
        name = names.get(t, f"the {native} {t.replace('_', ' ').title()}")
        if t == "monument" and evn >= 0:
            name = f"the Monument to {tok('event', evn)}"
        elif t in ("bridge", "palace", "tower") and fig >= 0:
            name = f"{tok('figure', fig)}'s {t.replace('_', ' ').title()}"
        if name in landmark_names:
            name = _distinct_landmark(name, native, spec.get("concept", "great"), t, s, L,
                                      out["settlements"].get(str(lm.settlement), {}), landmark_names,
                                      Rng(derive_seed(seed, "landmark-name", lm.id)))
        landmark_names.add(name)
        out["landmarks"][str(lm.id)] = {"name": name}

    # ------------------------------------------------------------ provinces, factions, roads
    if pres is not None:
        used: set[str] = set()
        # the most populous province keeps a contested name (old state, river); the rest fall back
        for pv in sorted(pres.provinces, key=lambda p: -p["population"]):
            spec = pv["name_spec"]
            seat = out["settlements"].get(str(spec["seat"]), {}).get("name", "Province")
            if spec["form"] == "former" and str(spec["former"]) in out["countries"]:
                n = out["countries"][str(spec["former"])]["name"]
            elif spec["form"] == "feature" and str(spec["feature"]) in out["features"]:
                n = out["features"][str(spec["feature"])]["root"]
            else:
                n = seat
            if n in used:
                n = seat
            if n in used:
                x, y = pts[pv["label_cell"]]
                cx, cy = pts[next(p for p in pres.provinces if p["id"] != pv["id"]
                                  and out["provinces"].get(str(p["id"]), {}).get("short") == n)["label_cell"]]
                n = f"{('East' if x > cx else 'West') if abs(x - cx) > abs(y - cy) else ('South' if y > cy else 'North')} {n}"
            used.add(n)
            out["provinces"][str(pv["id"])] = {"name": PROVINCE_FORMS.get(spec["term"], "{n} Province").format(n=n), "short": n}
        modern = setting.key in ("modern", "scifi", "steampunk", "post_apocalyptic")
        taken: set[tuple[int, str]] = set()
        for fa in pres.factions:
            name = _faction_name(fa, out, modern)
            if (fa["country"], name) in taken:
                pv = fa.get("base", {}).get("province", -1)
                short = out["provinces"].get(str(pv), {}).get("short") if pv is not None and pv >= 0 else None
                if fa["kind"] == "separatists" and short:
                    name = f"the {short} {'Liberation Front' if modern else 'League'}"
                elif short:
                    name = f"{name} of {short}"
                else:
                    name = name.replace("the ", "the New ", 1)
            taken.add((fa["country"], name))
            out["factions"][str(fa["id"])] = {"name": name}
        for i, r in enumerate(pres.roads):
            if r.get("name_spec"):
                L = lang(r["name_spec"]["culture"])
                out["roads"][str(i)] = {"name": f"the {L.compound([r['name_spec']['concept'], 'way'])} Road"}
        firm_names: set[str] = set()
        for f in (pres.economy or {}).get("firms", []):
            name = _firm_name(f, out, lang, setting.key)
            if name in firm_names:          # two houses of the same name: tell them apart by their seat
                name = f"{name} of {tok('settlement', f['hq'])}"
            firm_names.add(name)
            out["firms"][str(f["id"])] = {"name": name}

    # ------------------------------------------------------------ wildlife
    if wl is not None:
        _species_names(wl, out, lang, hist, seed)

    # ------------------------------------------------------------ people and families
    if soc is not None:
        _society_names(soc, out, lang, hist, seed, setting)

    # ------------------------------------------------------------ traditions, in every language that keeps them
    if her is not None:
        from .heritage_names import heritage_names
        heritage_names(her, out, lang, hist, seed)

    # ------------------------------------------------------------ city districts, places and streets
    if cit is not None:
        from .city_names import city_names
        city_names(cit, out, lang, hist, seed, setting)

    # ------------------------------------------------------------ armed forces, bases, equipment, honours
    if mil is not None and mil.countries:
        from .military_names import military_names
        military_names(mil, out, lang, hist, wl, seed, setting, geo=geo)

    out["calendar"] = {"abbr": hist.calendar, "epoch_event": 0 if hist.events else -1}
    return Names(data=dict(out))


LANDMARK_MODIFIERS = ["high", "old", "new", "red", "white", "black", "grey", "stone", "golden", "little", "long", "bright"]


def _distinct_landmark(name: str, native: str, concept: str, kind: str, town: str, L, town_names: dict, taken: set,
                       r: Rng) -> str:
    """Another name for a landmark whose usual name is already taken: a native word built on its town's own roots (the
    town of West Bay gives a West Bridge), then generic ones, then the town's name, then New, then ordinals."""
    cands: list[str] = []
    if native and native in name and kind not in ("temple", "shrine"):
        mods = [c for c in ((town_names.get("etymology") or {}).get("concepts") or []) if c != concept]
        mods += sorted((m for m in LANDMARK_MODIFIERS if m != concept and m not in mods), key=lambda _: r.random())
        cands += [name.replace(native, L.compound([m, concept]), 1) for m in mods]
    if town not in name:
        cands.append(f"{name} at {town}")
    stem = name[4:] if name.startswith("the ") else name
    cands += [f"the New {stem}", f"the New {stem} at {town}"]
    cands += [f"the {o.strip()} {stem}" for o in ORDINALS[2:]]
    for c in cands:
        if c not in taken:
            return c
    return f"{name} ({len(taken)})"


HOUSE_CONCEPTS = ["stone", "oak", "wolf", "eagle", "iron", "river", "hill", "gold", "silver", "sun", "star", "bear", "ash",
                  "red", "white", "black", "tower", "hawk", "stag", "rose"]
TRADE_CONCEPTS = ["gold", "ship", "salt", "silver", "bridge", "market", "cloth", "coin", "sea", "road", "spice", "wine"]
LAND_CONCEPTS = ["hill", "brook", "stone", "oak", "ash", "field", "ford", "marsh", "well", "thorn", "meadow", "wood"]
TRADE_WORD = {"smith": "iron", "weaver": "loom", "farmer": "field", "potter": "clay", "carpenter": "wood", "fisher": "fish",
              "miller": "mill", "shepherd": "sheep", "ferryman": "ford", "merchant": "coin", "innkeeper": "hearth",
              "healer": "herb", "priest": "temple", "harbourmaster": "harbor", "ship_captain": "ship", "mine_overseer": "ore",
              "teacher": "book", "castellan": "tower", "caravan_master": "camel", "lighthouse_keeper": "light"}


def _society_names(soc, out: dict, lang, hist, seed: int, setting) -> None:
    """Family names in the families' own tongues (or the surname of the figure who founded them), and given names."""
    used: set[tuple[int, str]] = set()
    fam_out = out["families"]
    figs = out["figures"]
    modern = setting.era_at(hist.present_year, hist.present_year).tech not in ("ancient", "medieval", "early_modern", "post_collapse")
    for fam in soc.families:
        L = lang(fam["culture"])
        rng = Rng(derive_seed(seed, "family", fam["id"]))
        o = fam.get("origin") or {}
        ety = None
        founder_fig = soc.people[fam["founder"]]["figure"] if fam.get("founder", -1) >= 0 else -1
        fig = o.get("figure", -1) if o.get("type") in ("kin", "ennobled", "office") else founder_fig
        if fam["kind"] == "royal" and str(fam["dynasty"]) in out["dynasties"]:
            d = out["dynasties"][str(fam["dynasty"])]
            fam_out[str(fam["id"])] = {"name": d["name"], "display": d["display"], "etymology": None}
            used.add((fam["culture"], d["name"]))
            continue
        if fig is not None and fig >= 0 and str(fig) in figs and figs[str(fig)].get("family"):
            name = figs[str(fig)]["family"]
            ety = {"figure": fig}
        elif fam["kind"] == "noble" and fam["seat"] >= 0 and rng.random() < 0.35 and str(fam["seat"]) in out["settlements"]:
            name = out["settlements"][str(fam["seat"])]["name"]
            ety = {"seat": fam["seat"]}
        else:
            if fam["kind"] in ("noble", "political"):
                concepts = rng.sample(HOUSE_CONCEPTS, 2)
            elif fam["kind"] in ("merchant", "industrial"):
                concepts = [rng.choice(TRADE_CONCEPTS), rng.choice(LAND_CONCEPTS + ["house"])]
            else:
                founder = soc.people[fam["founder"]] if fam.get("founder", -1) >= 0 else None
                trade = TRADE_WORD.get((founder or {}).get("occupation", ""), None)
                concepts = [trade or rng.choice(LAND_CONCEPTS), rng.choice(LAND_CONCEPTS)]
                if concepts[0] == concepts[1]:
                    concepts = concepts[:1]
            name = L.compound(concepts)
            tries = 0
            while ((fam["culture"], name) in used or len(name) < 4) and tries < 6:
                concepts = [rng.choice(HOUSE_CONCEPTS + LAND_CONCEPTS), concepts[-1]]
                name = L.compound(concepts)
                tries += 1
            ety = {"culture": fam["culture"], "words": [L.morpheme(c) for c in concepts],
                   "glosses": [GLOSS.get(c, c) for c in concepts]}
        used.add((fam["culture"], name))
        house = fam["kind"] in ("noble",) and (not modern or fam["status"] in ("reigning", "deposed"))
        display = f"House {name}" if house else f"the {name} family"
        fam_out[str(fam["id"])] = {"name": name, "display": display, "etymology": ety}
    # given names: from the dynasty's pool for royals, otherwise in the person's own tongue
    people_out = out["people"]
    for p in soc.people:
        if p["figure"] >= 0 and str(p["figure"]) in figs:
            f = figs[str(p["figure"])]
            people_out[str(p["id"])] = {"name": f["name"], "given": f["given"], "family_name": f.get("family", "")}
            continue
        rng = Rng(derive_seed(seed, "person", p["id"]))
        L = lang(p["culture"])
        fam = soc.families[p["family"]] if p["family"] >= 0 else None
        pool = out["dynasties"].get(str(fam["dynasty"]), {}).get("pool") if fam and fam["kind"] == "royal" else None
        if pool and rng.random() < 0.8:
            given = pool[min(int(rng.paretovariate(1.3)) - 1, len(pool) - 1)]
        else:
            given = L.given_name(rng)
        if p["sex"] == "f" and given[-1] not in "aeiouy" and rng.random() < 0.7:
            given += L.vowels[0][0] if getattr(L, "vowels", None) else "a"
        if fam is not None:
            family_name = fam_out[str(fam["id"])]["name"]
        else:
            family_name = L.compound(rng.sample(LAND_CONCEPTS, 2))
        royal = fam is not None and fam["kind"] == "royal"
        people_out[str(p["id"])] = {"name": given if royal else f"{given} {family_name}", "given": given,
                                    "family_name": family_name}


PROVINCE_FORMS = {
    "duchy": "Duchy of {n}", "county": "County of {n}", "province": "{n} Province", "region": "{n} Region",
    "state": "State of {n}", "diocese": "Diocese of {n}", "district": "{n} District", "sector": "{n} Sector",
    "canton": "Canton of {n}", "march": "{n} March", "territory": "{n} Territory",
}
CONCEPT_WORDS = {"unity": "Unity", "order": "Order", "liberty": "Liberty", "progress": "Progress", "tradition": "Tradition",
                 "concord": "Concord", "dawn": "Dawn", "iron": "Iron", "crown": "Crown", "people": "People's"}


def _title(subject: str, first: bool = False) -> str:
    """Title-case a phrase; small words stay lower-case unless they open a standalone title."""
    small = {"the", "of", "and", "a", "an", "on"}
    words = subject.split()
    return " ".join(w if (w in small and not (first and i == 0)) else w[:1].upper() + w[1:] for i, w in enumerate(words))


def _work_title(ev, lang, out, hist) -> str:
    d = ev.data
    work = d.get("work", "")
    figure = next((p["id"] for p in ev.participants if p["kind"] == "figure" and p.get("role") == d.get("role")), -1)
    culture = hist.figures[figure].culture if figure >= 0 else 0
    if "country" in d:
        subj = tok("country", d["country"])
    elif "figure" in d:
        subj = tok("figure", d["figure"])
    elif "war" in d:
        subj = tok("event", d["war"])
    elif "religion" in d:
        subj = tok("religion", d["religion"])
    elif "plague" in d:
        subj = tok("event", d["plague"])
    else:
        subj = _title(d.get("subject", "the world"))
    if work == "treatise":
        return f"On {subj}"
    if work == "encyclopedia":
        return f"The Great Book of {subj}"
    if work == "grammar":
        return "A Grammar of the Common Tongue"
    if work == "atlas":
        return f"Atlas of {subj}"
    if work == "chronicle":
        return f"Chronicle of {subj}"
    if work == "epic poem":
        return f"The Song of {subj}"
    if work in ("fresco cycle", "hymn cycle", "song cycle"):
        return f"{work.split()[0].title()}s of {subj}" if work != "song cycle" else f"Songs of {subj}"
    if work == "sculpture":
        return f"Sculptures of {subj}"
    if work == "tapestry":
        return f"Tapestry of {subj}"
    if work == "trading house":
        L = lang(culture)
        return f"House {L.compound(d.get('house', ['gold']))}"
    if work == "teaching":
        return f"Discourses on {subj}"
    if work == "visions":
        return f"Visions of {subj}"
    if work == "treatise on plague":
        return f"On {subj}"
    if work == "invention":
        machine = re.sub(r"^(a|an|the) ", "", d.get("subject", "a machine"))
        return f"Invention of the {_title(machine)}"
    return _title(work, first=True)


COMPANY_SUFFIX = {
    "steelworks": "Steelworks", "manufacturing": "Manufacturing Works", "shipbuilding": "Shipyards",
    "maritime trade": "Shipping Line", "services and finance": "Banking Company", "technology": "Technologies",
    "forestry": "Timber Company", "fishing": "Fisheries", "herding": "Livestock Company",
    "grain farming": "Grain Company", "rice cultivation": "Rice Company", "viticulture": "Vineyards",
    "oil extraction": "Petroleum", "coal mining": "Collieries", "salt works": "Salt Works", "quarrying": "Quarries",
    "wool and weaving": "Mills", "cotton growing": "Cotton Company", "horse breeding": "Stud Company",
}


def _firm_name(f: dict, out: dict, lang, setting_key: str) -> str:
    spec = f["name_spec"]
    kind = f["kind"]
    if kind == "trading_house":
        return out["events"].get(str(spec["from_event"]), {}).get("name") or "a trading house"
    if kind == "guild":
        return f"the {spec['craft']}' Guild of {tok('settlement', spec['settlement'])}"
    if kind == "mint":
        return f"the {'Royal ' if spec['monarchy'] else ''}Mint of {tok('country', spec['country'])}"
    if kind == "treasury":
        return f"the {'Royal ' if spec['monarchy'] else ''}Treasury of {tok('country', spec['country'])}"
    if kind == "central_bank":
        return f"the {'Bank' if spec['monarchy'] else 'National Bank'} of {tok('country', spec['country'])}"
    industry = spec.get("industry", "manufacturing")
    suffix = COMPANY_SUFFIX.get(industry) or (f"{industry.split()[0].title()} Company" if industry.endswith("mining")
                                              else f"{_title(industry)} Company")
    if f["id"] % 2 == 0:
        return f"{tok('settlement', spec['settlement'])} {suffix}"
    L = lang(spec.get("culture", 0))
    return f"{L.compound([spec.get('concept', 'great'), 'town'])} {suffix}"


def _faction_name(fa: dict, out: dict, modern: bool) -> str:
    kind = fa["kind"]
    spec = fa["name_spec"]
    concept = CONCEPT_WORDS.get(spec.get("concept", "unity"), "Unity")
    base = fa.get("base", {})
    goal = fa["agenda"][0] if fa["agenda"] else {}
    culture_adj = out["cultures"].get(str(base.get("culture", spec.get("culture", 0))), {}).get("adjective", "")
    country_adj = out["countries"].get(str(fa["country"]), {}).get("adjective", "")
    if kind == "royalists":
        dyn = out["dynasties"].get(str(base.get("dynasty", -1)), {}).get("name")
        return f"the {dyn} Loyalists" if dyn else "the Crown Party"
    if kind == "ruling_party":
        return f"the {concept} Party"
    if kind == "establishment":
        return f"the {concept} Council"
    if kind == "separatists":
        return f"the {culture_adj} {'Liberation Front' if modern else 'League'}"
    if kind == "revanchists":
        return f"the League of {tok('settlement', goal.get('settlements', [0])[0])}"
    if kind == "religious_minority":
        return f"the Fellowship of {tok('religion', base.get('religion', 0))}"
    if kind == "clergy":
        return "the Temple Party" if modern else f"the Clergy of {tok('religion', base.get('religion', 0))}"
    if kind == "merchants":
        return f"the Merchant League of {tok('settlement', base.get('settlement', 0))}"
    if kind == "war_party":
        return "the Iron Party" if concept != "Iron" else "the Sword Party"
    if kind == "peace_party":
        return "the Concord Party"
    if kind == "hawks":
        return "the Sword Faction"
    if kind == "monarchists":
        dyn = base.get("dynasty", -1)
        return f"the Partisans of {tok('dynasty', dyn)}" if dyn >= 0 else "the Restorationists"
    if kind == "reformers":
        return "the Reform Circle"
    if kind == "labour":
        return f"the {country_adj} Labour Movement"
    if kind == "guild":
        return f"the Guilds of {tok('settlement', base.get('settlement', 0))}"
    return f"the {concept} Faction"


def _epithet(f, reign: int | None, rng: Rng) -> str:
    d = f.deeds
    roles = f.roles
    if "prophet" in roles:
        return "the Prophet"
    if "ruler" in roles:
        if d.get("conquests", 0) >= 4 and d.get("landmarks", 0) >= 2:
            return "the Great"
        if d.get("conquests", 0) >= 3 or d.get("wars_won", 0) >= 3:
            return "the Conqueror"
        if d.get("wars_lost", 0) >= 2:
            return rng.choice(["the Unlucky", "the Lackland"])
        if d.get("landmarks", 0) >= 2:
            return "the Builder"
        if d.get("reforms", 0) >= 1:
            return rng.choice(["the Reformer", "the Lawgiver"])
        if d.get("battles_won", 0) >= 3:
            return rng.choice(["the Bold", "the Victorious"])
        if f.death_cause == "battle":
            return "the Fallen"
        if reign is not None and reign >= 40:
            return "the Long-Reigning"
        if reign is not None and reign <= 1:
            return "the Brief"
        if "usurper" in roles:
            return "the Usurper"
        if "founder" in roles:
            return "the Founder"
        if rng.random() < 0.12:
            return rng.choice(["the Wise", "the Just", "the Fair", "the Stern", "the Quiet", "the Pious", "the Elder"])
    if "rebel" in roles and rng.random() < 0.4:
        return "the Liberator"
    if "general" in roles and d.get("battles_won", 0) >= 3:
        return "the Undefeated" if not d.get("battles_lost") else "the Hammer"
    return ""


LATIN_SYL = ["ca", "lo", "ri", "ta", "ne", "mo", "sa", "vi", "pe", "lu", "dra", "phy", "the", "cy", "xe", "ro", "pha", "ste",
             "mi", "ar", "on", "el", "ul", "bra", "cto", "gla", "nu", "po", "sci", "tri", "cha", "rhy", "my", "zo"]
GENUS_END = {
    "mammal": ["us", "ops", "therium", "ictis", "odon"], "bird": ["ornis", "ops", "ula", "ix"],
    "reptile": ["saurus", "ophis", "ops"], "amphibian": ["triton", "batrachus"], "fish": ["ichthys", "odus", "us"],
    "insect": ["ptera", "us", "ella"], "arachnid": ["arachne", "ops"], "crustacean": ["caris", "ops"],
    "mollusc": ["conchus", "ella", "teuthis"], "cnidarian": ["actis", "phyllia"], "worm": ["helmis"],
    "tree": ["dendron", "us", "ia"], "giant tree": ["dendron"], "shrub": ["thamnus", "ia"], "herb": ["anthus", "ia", "phyllum"],
    "grass": ["ochloa", "agrostis"], "vine": ["vitis", "ia"], "succulent": ["cactus", "ia"], "fern": ["pteris"],
    "moss": ["bryum", "lichen"], "fungus": ["myces", "ella"], "alga": ["phycus"], "aquatic": ["nymphaea", "ia"],
    "dragon": ["draco"], "beast": ["thera"], "serpent": ["ophis"], "spirit": ["lumen"], "hexapod": ["pedes", "ops"],
    "aerostat": ["aeris"], "radiate": ["aster"], "swimmer": ["nectes"],
}


def _latin_word(word: str) -> str:
    return "".join(ch for ch in word.lower() if ch.isalpha()) or "ignota"


SPECIES_NAMING_VERSION = 7       # bump when species names or their texts change, so saved worlds refresh

HABITAT_CONCEPT = {"polar": "snow", "tundra": "snow", "boreal": "north", "steppe": "field", "grassland": "field",
                   "scrub": "dry", "temperate_forest": "forest", "desert": "sand", "savanna": "field",
                   "tropical_forest": "forest", "wetland": "marsh", "alpine": "high", "coast": "sea", "freshwater": "river",
                   "marine_cold": "sea", "marine_temperate": "sea", "marine_warm": "sea"}


def _naming_culture(sp: dict, hist) -> int:
    """Whose word becomes the species' name: the scholar who described it, the people who first tamed or planted
    it, or else the people living across most of its range."""
    d = sp.get("described")
    if d and d.get("figure", -1) >= 0:
        return hist.figures[d["figure"]].culture
    dom = sp.get("domestication")
    if dom:
        return dom["culture"]
    cultures = sp["name_spec"].get("cultures") or []
    return cultures[0] if cultures else 0


# real words a generated scholarly name must not collide with
AWKWARD = {"fetus", "anus", "penis", "pus", "virus", "status", "bonus", "census", "campus", "genus", "focus", "sinus",
           "venus", "uterus", "cactus", "onus", "minus", "fungus", "humus", "corpus", "rectus", "mucus", "bogus",
           "taurus", "versus", "lotus", "canis", "felis", "homo", "ursus", "equus", "lupus"}


def _latinate(root: str, ending: str) -> str:
    root = _latin_word(root)
    if root and ending and root[-1] in "aeiouy" and ending[0] in "aeiouy":
        root = root[:-1]
    return (root + ending).capitalize()


def _species_names(wl, out: dict, lang, hist, seed: int) -> None:
    """Every species is named in a language of this world.

    * **Name**: a word in the tongue of whoever named it (see ``_naming_culture``), compounded from the same
      morphemes the language uses for place names: a quality (its colour, size or habitat) and the creature or
      plant itself. Its etymology is kept, so readers learn what the word means rather than seeing an English name.
    * **Other names**: what the other peoples of its range call it.
    * **Scholarly name**: a two-part name in the world's own scholarly style. The genus is built from the word for
      that kind of creature in the language of whoever named the first species of it; the second part honours the
      describing scholar, the land it comes from, or its quality in the naming language.
    """
    from .wildlife import likeness_of
    out["wildlife_naming"] = {"version": SPECIES_NAMING_VERSION}
    used: set[str] = set()
    namer = {sp["id"]: _naming_culture(sp, hist) for sp in wl.species}
    genus_root: dict[str, str] = {}
    for sp in wl.species:
        key = sp["name_spec"]["genus"]
        if key not in genus_root:
            L0 = lang(namer[sp["id"]])
            root = L0.morpheme(sp["name_spec"]["concept"])
            genus_root[key] = root if len(root) >= 3 else L0.root(sp["name_spec"]["concept"]).lower()
    genus_of: dict[str, str] = {}
    for sp in wl.species:
        spec = sp["name_spec"]
        r = Rng(derive_seed(seed, "species", sp["id"]))
        cid = namer[sp["id"]]
        L = lang(cid)
        head, mod = spec["concept"], spec.get("mod_concept", "old")
        hab = HABITAT_CONCEPT.get(spec.get("habitat", ""), "land")
        what = likeness_of(sp) or spec["noun"]
        candidates = [([mod, head], [spec.get("descriptor", ""), what]), ([hab, head], [hab, what]), ([head], [what]),
                      ([head, mod], [what, spec.get("descriptor", "")]), (["great", head], ["great", what]),
                      (["little", head], ["little", what])]
        name, ety = None, None
        for concepts, glosses in candidates:
            word = L.compound(concepts)
            if len(word) >= 4 and word.lower() not in used:
                parts = [L.morpheme(c) for c in concepts]
                if L.head_first and len(parts) > 1:
                    parts, glosses = parts[::-1], glosses[::-1]
                name, ety = word, {"culture": cid, "words": parts, "glosses": glosses}
                break
        salt = 1
        while name is None:                      # an old, unanalysable word, as many animal names are
            word = L.root(head, salt)
            if word.lower() not in used:
                name, ety = word, {"culture": cid, "words": [word.lower()], "glosses": [f"an old word for the {what}"]}
            salt += 1
        used.add(name.lower())
        # what the other peoples of its range call it
        others, seen = [], {name.lower()}
        for oc in list(spec.get("cultures", [])) + list((sp.get("domestication") or {}).get("cultures", [])):
            if oc == cid:
                continue
            w = lang(oc).compound([mod, head])
            if w.lower() not in seen:
                others.append([oc, w])
                seen.add(w.lower())
            if len(others) >= 3:
                break
        # scholarly name
        key = spec["genus"]
        if key not in genus_of:
            g = Rng(derive_seed(seed, "genus", key))
            ends = GENUS_END.get(sp["cls"], GENUS_END.get(sp.get("form", ""), ["us"]))
            genus = _latinate(genus_root[key], g.choice(ends))
            k = 1
            while genus.lower() in AWKWARD:
                genus = _latinate(lang(namer[sp["id"]]).root(spec["concept"], k).lower(), g.choice(ends))
                k += 1
            genus_of[key] = genus
        person = spec.get("epithet_person")
        family = out["figures"].get(str(person), {}).get("family", "") if person is not None and person >= 0 else ""
        place = out["features"].get(str(spec.get("place", -1)), {}).get("root") or ""
        if family:
            epithet = _latin_word(family) + "i"
        elif place and r.random() < 0.3:
            epithet = _latin_word(place) + "ensis"
        else:
            q = _latin_word(L.morpheme(mod))
            if len(q) < 4:                       # short morphemes make stubby names; use the fuller word
                q = _latin_word(L.root(mod))
            epithet = q + ("" if q[-1] in "aeiou" else "us") if len(q) >= 4 else q + "ensis"
        entry = {"name": name, "name_culture": cid, "etymology": ety, "scientific": f"{genus_of[key]} {epithet}",
                 "native": others}
        dom = sp.get("domestication")
        if dom:
            entry["breeds"] = [f"{out['cultures'].get(str(c), {}).get('adjective', '')} {lang(c).compound([head])}".strip()
                               for c in dom.get("cultures", [])[:4]]
        out["species"][str(sp["id"])] = entry
