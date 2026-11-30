"""Heritage: the living culture of each people, and how cultures shape one another.

For every people the heritage stage develops ten kinds of tradition: **cuisine** (dishes from their own staples, crops,
herds and game, cooked the way their climate suggests, and their drinks), **clothing** (garments for their climate in
the materials their land gives, colours, ornaments and the dress of rank), **music** (instruments made from what is to
hand, and genres from their way of life and faith), **literature** (the famous works their scholars and poets actually
wrote, founding epics, myths of their gods, verse forms), **sports** (from their traits and land, with town and national
rivalries), **festivals** (seasonal, religious and commemorations of their history), **customs** (greetings, hospitality,
marriage, funerals, coming of age), **architecture** (styles, building techniques, styles named for their great
buildings), **folklore** (legends of their battles, plagues and lost cities, folk heroes drawn from real figures,
tricksters and superstitions from their wildlife) and **arts** (painting shaped by their faith, sculpture, crafts,
motifs and famous works).

Traditions then **spread**. The world's history is read as contacts between peoples (rule over another people's towns,
trade pacts, migrations, conversions to another people's faith, royal marriages, borders, colonies and wars), and each
tradition travels along them in time order with a chance set by the kind of contact and the kind of tradition: food
follows trade and migrants, fashion follows royal marriages, festivals and customs follow faith, architecture follows
rule and religion, sport follows empire. Where peoples meet (fusion peoples born in history, and towns with large
communities) **new traditions are born from old ones**: a dish of one people cooked the other's way, a music genre born
in a port. The result is an influence map between peoples.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from .config import WorldConfig
from .culture.cultures import _environment
from .heritage_data import (CARRY, CATEGORIES, COLOURS, COMING_OF_AGE, CRAFTS, DISH_FORMS, DRINKS, ERA_ARTS, ERA_BUILDING, FORM_METHOD,
                            FUNERALS, GARMENTS, GENRES, GREETINGS, HOSPITALITY, INGREDIENT_CONCEPT, INSTRUMENTS, MARRIAGE,
                            MATERIALS, METHODS, MODERN_GENRES, OCCASIONS, ORNAMENTS, PAINTING, PROSE_BY_ERA, SCULPTURE, SEASONAL,
                            SPORTS, STAPLE_INGREDIENTS, SUPERSTITIONS, TECHNIQUES, TRICKSTERS, VERSE_FORMS)
from .rng import Rng, derive_seed
from .settings import get_setting

TECH_RANK = {"ancient": 0, "medieval": 1, "early_modern": 2, "industrial": 3, "modern": 4, "future": 5, "post_collapse": 1}
ERA_ORDER = ["early_modern", "industrial", "modern", "future"]


@dataclass
class Heritage:
    elements: list[dict] = field(default_factory=list)
    profiles: list[dict] = field(default_factory=list)      # one per culture
    contacts: list[dict] = field(default_factory=list)
    rivalries: list[dict] = field(default_factory=list)

    def to_json(self) -> dict:
        return {"elements": self.elements, "profiles": self.profiles, "contacts": self.contacts, "rivalries": self.rivalries}

    @classmethod
    def from_json(cls, d: dict) -> "Heritage":
        return cls(elements=d.get("elements", []), profiles=d.get("profiles", []), contacts=d.get("contacts", []),
                   rivalries=d.get("rivalries", []))


class _Ctx:
    """What a people has to work with: land, climate, traits, faith, herds and crops, wildlife and the era."""

    def __init__(self, b: "_Builder", c):
        self.c = c
        self.env = c.environment or _environment(b.geo, b.res, c.hearth)
        self.traits = set(c.traits)
        self.materials = set(c.materials)
        self.resources = set((self.env.get("resources") or {}).keys())
        rel = b.hist.religions[c.religion] if 0 <= c.religion < len(b.hist.religions) else None
        self.religion_kind = rel.kind if rel else "folk"
        self.religion_structure = rel.structure if rel else "pantheon"
        self.kept = b.kept.get(c.id, [])                       # domestic and cultivated species this people keeps
        self.wild = b.homeland_species.get(c.id, [])
        self.tech_rank = TECH_RANK.get(b.tech, 1)
        self.ingredients: list[str] = []
        for st in c.staples:
            self.ingredients += STAPLE_INGREDIENTS.get(st, [])
        if any("honey" in sp.get("uses", []) for sp in self.wild):
            self.ingredients.append("honey")
        for r in ("salt", "spices"):
            if r in self.resources:
                self.ingredients.append(r)

    def has(self, *traits: str) -> bool:
        return any(t in self.traits for t in traits)

    def keeps(self, *words: str) -> bool:
        return any(any(w in (sp.get("archetype", "") + " " + " ".join(sp.get("tags", [])) + " " + sp.get("likeness", "")) for w in words)
                   for sp in self.kept)

    def uses(self, use: str) -> bool:
        return any(use in sp.get("uses", []) for sp in self.wild + self.kept)


class _Builder:
    def __init__(self, cfg: WorldConfig, geo, res, cul, hist, pres, wl, soc):
        self.cfg, self.geo, self.res, self.cul, self.hist, self.pres, self.wl, self.soc = cfg, geo, res, cul, hist, pres, wl, soc
        self.seed = cfg.stage_seed("heritage")
        self.setting = get_setting(cfg.setting)
        self.T = hist.present_year
        self.tech = self.setting.era_at(self.T, self.T).tech
        self.cultures = hist.cultures or cul.cultures
        self.elements: list[dict] = []
        self.holds: dict[int, dict[int, tuple]] = defaultdict(dict)    # culture -> element -> (year, via, from, event)
        self.era_start = {}
        for e in hist.eras:
            self.era_start.setdefault(e["tech"], e["start"])
        # who keeps which animals and crops; what lives in each people's homeland
        self.kept: dict[int, list] = defaultdict(list)
        self.homeland_species: dict[int, list] = defaultdict(list)
        country_culture = {c.id: c.culture for c in hist.countries}
        for sp in (wl.species if wl is not None else []):
            dom = sp.get("domestication") or {}
            for cid in dom.get("cultures", []) or []:
                self.kept[cid].append(sp)
            if sp["kind"] == "wild" and sp.get("status") not in ("EX",):
                cults = {country_culture.get(cc) for cc, share in sp.get("countries", []) if share >= 0.05}
                for cid in cults:
                    if cid is not None:
                        self.homeland_species[cid].append(sp)
        for cid in self.homeland_species:
            self.homeland_species[cid].sort(key=lambda sp: (-(sp.get("population") or 0), sp["id"]))
        self.settlements_of: dict[int, list] = defaultdict(list)
        for s in hist.settlements:
            self.settlements_of[s.culture].append(s)
        self.start = {}
        for c in self.cultures:
            towns = self.settlements_of.get(c.id, [])
            self.start[c.id] = c.founded if c.founded is not None else (min((s.founded for s in towns), default=0))
        self.countries_of: dict[int, list] = defaultdict(list)
        for c in hist.countries:
            self.countries_of[c.culture].append(c)

    # ------------------------------------------------------------------ helpers
    def el(self, category: str, kind: str, cid: int, born: int, concepts: list[str] | None = None, **data) -> dict:
        born = int(min(self.T, max(self.start[cid], born)))
        e = {"id": len(self.elements), "category": category, "kind": kind, "culture": cid, "born": born,
             "concepts": concepts or [], "spread": [], "parents": [], "status": "living", **data}
        self.elements.append(e)
        self.holds[cid][e["id"]] = (born, "origin", cid, data.get("event", -1))
        return e

    def early(self, cid: int, r: Rng, span: int = 250) -> int:
        return self.start[cid] + r.randint(0, span)

    def era_year(self, tech: str, r: Rng) -> int | None:
        y = self.era_start.get(tech)
        return None if y is None or y > self.T else y + r.randint(0, 40)

    def pick(self, rows, ctx, r: Rng, k: int, weight=None):
        ok = [row for row in rows if row[-1](ctx)] if callable(rows[0][-1]) else rows
        if not ok:
            return []
        return r.sample(ok, min(k, len(ok)))

    # ------------------------------------------------------------------ the ten categories
    def cuisine(self, c, ctx: _Ctx, r: Rng) -> None:
        methods = [m for m in METHODS if m[2](ctx)]
        mains = list(dict.fromkeys(ctx.ingredients))
        meats = [sp for sp in ctx.kept if set(sp.get("uses", [])) & {"meat", "milk", "eggs"}]
        game = [sp for sp in ctx.wild if set(sp.get("uses", [])) & {"meat", "fruit", "food"}][:6]
        dishes = 0
        for main in mains[:3]:
            forms = DISH_FORMS.get(main, DISH_FORMS["meat"])
            form, fconcept = r.choice(forms)
            m = (FORM_METHOD[form], "") if form in FORM_METHOD else r.choice(methods)
            second = r.choice([x for x in mains if x != main] or [main])
            if form in ("syrup", "relish", "preserve", "cheese", "curds", "fish sauce", "sweet cakes"):
                second = ""
            extra = {}
            if meats and r.random() < 0.5:
                extra["species"] = [r.choice(meats)["id"]]
            elif game and r.random() < 0.4:
                extra["species"] = [r.choice(game)["id"]]
            self.el("cuisine", "dish", c.id, self.early(c.id, r, 200), [INGREDIENT_CONCEPT.get(main, main.split()[0]), fconcept],
                    form=form, main=main, second=second, method=m[0], occasion=r.choice(OCCASIONS), **extra)
            dishes += 1
        if game:
            sp = game[0]
            form, fconcept = r.choice(DISH_FORMS["fruit" if "fruit" in sp.get("uses", []) else "game"])
            self.el("cuisine", "dish", c.id, self.early(c.id, r, 300), [sp.get("name_spec", {}).get("concept", "wild"), fconcept],
                    form=form, main="game", second=r.choice(mains or ["salt"]), method=FORM_METHOD.get(form) or r.choice(methods)[0],
                    occasion=r.choice(OCCASIONS), species=[sp["id"]])
        drink = next((d for d in DRINKS if d[2](ctx)), DRINKS[-1])
        self.el("cuisine", "drink", c.id, self.early(c.id, r, 150), [drink[1].split()[0], "drink"], what=drink[0])
        if "spices" in ctx.ingredients or "salt" in ctx.ingredients:
            what = "a spice blend" if "spices" in ctx.ingredients else "salt cured with herbs"
            self.el("cuisine", "spice", c.id, self.early(c.id, r, 300), ["spice", "mix"], what=what)

    def clothing(self, c, ctx: _Ctx, r: Rng) -> None:
        env = ctx.env
        climate = "cold" if env["cold"] > 0.3 else "dry" if env["desert"] > 0.1 or (env["warm"] > 0.4 and env["precipitation"] < 700) \
            else "wet" if env["warm"] > 0.45 else "temperate"
        mats = [m[0] for m in MATERIALS if m[1](ctx)] or ["wool"]
        palette = self.palette_names(c)
        garments = r.sample(GARMENTS[climate], min(2, len(GARMENTS[climate])))
        if ctx.has("pastoral", "nomadic"):
            garments.append(r.choice(GARMENTS["rider"]))
        if ctx.has("seafaring"):
            garments.append(r.choice(GARMENTS["sea"]))
        for g in garments[:3]:
            self.el("clothing", "garment", c.id, self.early(c.id, r, 200), [mats[0].split()[0], g.split()[-1]],
                    what=g, material=r.choice(mats), colour=r.choice(palette))
        orn = [o[0] for o in ORNAMENTS if o[1](ctx)]
        if orn:
            self.el("clothing", "ornament", c.id, self.early(c.id, r, 300), [orn[0].split()[0], "ring"], what=r.choice(orn))
        if ctx.has("hierarchical"):
            col = "purple" if "dyes" in ctx.resources else palette[0]
            self.el("clothing", "rank_dress", c.id, self.early(c.id, r, 300), [col, "robe"], what=f"{col} cloth reserved for the nobility",
                    colour=col)
        elif ctx.has("pious"):
            self.el("clothing", "rank_dress", c.id, self.early(c.id, r, 300), ["holy", "cloak"], what="plain undyed robes worn by the devout")
        for tech, what in (("industrial", "tailored coats and trousers"), ("modern", "ready-made everyday clothes")):
            y = self.era_year(tech, r)
            if y and self.is_first_industrial(c.id):
                self.el("clothing", "fashion", c.id, y, ["new", "cloth"], what=what)

    def music(self, c, ctx: _Ctx, r: Rng) -> None:
        inst = [i for i in INSTRUMENTS if i[3](ctx)]
        chosen = r.sample(inst, min(3, len(inst)))
        ids = []
        for name, concept, fam, _ in chosen:
            e = self.el("music", "instrument", c.id, self.early(c.id, r, 200), [name.split()[-1]], what=name, family=fam)
            ids.append(e["id"])
        genres = [g for g in GENRES if g[2](ctx)]
        for name, concept, _ in r.sample(genres, min(2, len(genres))):
            self.el("music", "genre", c.id, self.early(c.id, r, 300), [concept, "song"], what=name,
                    instrument=r.choice(ids) if ids else -1)
        # laments for the worst calamity the people suffered
        worst = self.worst_calamity(c.id)
        if worst is not None:
            self.el("music", "lament", c.id, worst.year + r.randint(1, 20), ["sorrow", "song"], what="laments", event=worst.id)
        for tech in ERA_ORDER:
            if TECH_RANK[tech] <= TECH_RANK.get(self.tech, 1) and tech in MODERN_GENRES and self.is_first_industrial(c.id, tech):
                y = self.era_year(tech, r)
                if y:
                    name, concept = MODERN_GENRES[tech]
                    self.el("music", "genre", c.id, y, [concept, "song"], what=name, instrument=-1)

    def literature(self, c, ctx: _Ctx, r: Rng) -> None:
        for ev in self.works_of(c.id):
            role = ev.data.get("role", "")
            form = ev.data.get("work") or ev.data.get("kind") or ("teaching" if role == "philosopher" else "work")
            fig = next((p["id"] for p in ev.participants if p["kind"] == "figure"), -1)
            if role in ("artist",) and any(k in form for k in ("fresco", "sculpture", "tapestry")):
                self.el("arts", "work", c.id, ev.year, [], form=form, event=ev.id, figure=fig)
            elif role in ("artist", "scholar", "philosopher", "mystic", "physician"):
                self.el("literature", "work", c.id, ev.year, [], form=form, event=ev.id, figure=fig)
        first = min(self.countries_of.get(c.id, []), key=lambda k: k.founded, default=None)
        if first is not None and first.rulers:
            founder = first.rulers[0][0]
            self.el("literature", "epic", c.id, first.founded + r.randint(30, 200), ["deed", "song"], what="the founding epic",
                    figure=founder, event=first.origin_event, country=first.id)
        rel = self.hist.religions[c.religion] if 0 <= c.religion < len(self.hist.religions) else None
        if rel and rel.deities:
            chief = rel.deities[0]
            self.el("literature", "myth", c.id, self.early(c.id, r, 100), ["first", "tale"], what="the creation myth",
                    religion=rel.id, domain=chief.get("domain", "sky"))
        forms = [v for v in VERSE_FORMS if v[2](ctx)]
        for name, concept, _ in r.sample(forms, min(2, len(forms))):
            self.el("literature", "verse", c.id, self.early(c.id, r, 300), [concept, "verse"], what=name)
        for tech, (name, concept) in PROSE_BY_ERA.items():
            if TECH_RANK[tech] <= TECH_RANK.get(self.tech, 1) and self.is_first_industrial(c.id, tech):
                y = self.era_year(tech, r)
                if y:
                    self.el("literature", "prose", c.id, y, [concept], what=name)

    def sports(self, c, ctx: _Ctx, r: Rng) -> None:
        ok = [s for s in SPORTS if s[2](ctx)]
        team = [s for s in ok if s[3] == "team"]
        picks = r.sample(ok, min(2, len(ok)))
        if team and not any(p[3] == "team" for p in picks):
            picks.append(r.choice(team))
        for name, concept, _, style in picks[:3]:
            self.el("sports", "sport", c.id, self.early(c.id, r, 250), [concept, "game"], what=name, style=style)
        if self.is_first_industrial(c.id):
            y = self.era_year("industrial", r)
            if y:
                self.el("sports", "sport", c.id, y + r.randint(10, 40), ["ball", "league"], what="a codified team ball game with leagues",
                        style="team", codified=True)

    def festivals(self, c, ctx: _Ctx, r: Rng) -> None:
        for i, t in enumerate(c.traditions):
            if t.get("type") == "festival":
                self.el("festivals", "seasonal", c.id, self.early(c.id, r, 120), list(t.get("concepts", [])), what=t["text"], tradition=i)
        seasonal = [s for s in SEASONAL if s[3](ctx)]
        for name, concepts, text, _ in r.sample(seasonal, min(2, len(seasonal))):
            self.el("festivals", "seasonal", c.id, self.early(c.id, r, 200), concepts, what=text, label=name)
        rel = self.hist.religions[c.religion] if 0 <= c.religion < len(self.hist.religions) else None
        if rel and rel.deities:
            d = r.choice(rel.deities)
            self.el("festivals", "religious", c.id, max(self.early(c.id, r, 200), rel.founded or -10 ** 6), [d.get("domain", "sky"), "feast"],
                    what=f"the feast of the {d.get('domain', 'sky')} god", religion=rel.id, domain=d.get("domain", "sky"))
        # commemorations of the people's own history
        for k in self.countries_of.get(c.id, []):
            if k.ended is not None:
                continue
            if k.origin in ("secession", "independence") and k.origin_event >= 0:
                self.el("festivals", "commemoration", c.id, k.founded + r.randint(1, 20), ["free", "day"], what="independence day",
                        event=k.origin_event, country=k.id)
            else:
                self.el("festivals", "commemoration", c.id, k.founded + r.randint(1, 60), ["first", "day"], what="founding day",
                        event=k.origin_event, country=k.id)
            win = max((e for e in self.battles_won(k.id)), key=lambda e: (e.importance, e.data.get("casualties", 0)), default=None)
            if win is not None:
                self.el("festivals", "commemoration", c.id, win.year + r.randint(1, 30), ["victory", "day"], what="victory day",
                        event=win.id, country=k.id)
            rev = next((e for e in self.events_of_country(k.id) if e.type == "revolution"), None)
            if rev is not None:
                self.el("festivals", "commemoration", c.id, rev.year + r.randint(1, 10), ["people", "day"], what="revolution day",
                        event=rev.id, country=k.id)
            break
        worst = self.worst_calamity(c.id)
        if worst is not None and worst.type == "plague":
            self.el("festivals", "commemoration", c.id, worst.year + r.randint(2, 30), ["dead", "day"], what="a day of remembrance",
                    event=worst.id)

    def customs(self, c, ctx: _Ctx, r: Rng) -> None:
        for kind, rows in (("greeting", GREETINGS), ("hospitality", HOSPITALITY), ("marriage", MARRIAGE), ("funeral", FUNERALS),
                           ("coming_of_age", COMING_OF_AGE)):
            ok = [row[0] for row in rows if row[1](ctx)]
            what = ok[0] if ok and r.random() < 0.7 else r.choice(ok or [rows[-1][0]])
            self.el("customs", kind, c.id, self.early(c.id, r, 150), [], what=what)
        for i, t in enumerate(c.traditions):
            if t.get("type") in ("custom", "law", "practice"):
                self.el("customs", "tradition", c.id, self.early(c.id, r, 200), [], what=t["text"], tradition=i)

    def architecture(self, c, ctx: _Ctx, r: Rng) -> None:
        for a in c.architecture[:3]:
            self.el("architecture", "style", c.id, self.early(c.id, r, 200), [], what=a)
        techs = [t for t in TECHNIQUES if t[2](ctx)]
        for name, concept, _ in r.sample(techs, min(2, len(techs))):
            self.el("architecture", "technique", c.id, self.early(c.id, r, 200), [concept], what=name)
        great = [lm for lm in self.hist.landmarks if lm.builder_polity >= 0 and self.hist.countries[lm.builder_polity].culture == c.id
                 and lm.type in ("temple", "palace", "monument", "assembly", "university", "fortress", "tower")]
        if great:
            lm = max(great, key=lambda l: (l.type in ("temple", "palace"), -l.built))
            self.el("architecture", "landmark_style", c.id, lm.built, [], what=lm.type, landmark=lm.id, settlement=lm.settlement)
        for tech, (name, concept) in ERA_BUILDING.items():
            if TECH_RANK[tech] <= TECH_RANK.get(self.tech, 1) and self.is_first_industrial(c.id, tech):
                y = self.era_year(tech, r)
                if y:
                    self.el("architecture", "era_style", c.id, y, [concept], what=name)

    def folklore(self, c, ctx: _Ctx, r: Rng) -> None:
        towns = [s for s in self.settlements_of.get(c.id, [])]
        oldest = min(towns, key=lambda s: s.founded, default=None)
        if oldest is not None and oldest.founder_figure >= 0:
            self.el("folklore", "legend", c.id, oldest.founded + r.randint(50, 250), [], what="founding", figure=oldest.founder_figure,
                    settlement=oldest.id, event=oldest.founding_event)
        battle = self.greatest_battle(c.id)
        if battle is not None:
            self.el("folklore", "legend", c.id, battle.year + r.randint(20, 120), [], what="battle", event=battle.id)
        worst = self.worst_calamity(c.id)
        if worst is not None:
            self.el("folklore", "legend", c.id, worst.year + r.randint(10, 80), [], what=worst.type, event=worst.id)
        lost = [s for s in towns if s.ruined is not None]
        if lost:
            s = max(lost, key=lambda s: max((p for _, p in s.pop_history), default=0))
            self.el("folklore", "legend", c.id, s.ruined + r.randint(20, 150), [], what="lost_city", settlement=s.id, event=s.ruin_event)
        hero = self.folk_hero(c.id)
        if hero is not None:
            fid, why, ev = hero
            self.el("folklore", "folk_hero", c.id, (self.hist.figures[fid].died or self.T - 10) + r.randint(5, 80), [],
                    what=why, figure=fid, event=ev)
        trick = next((sp for sp in ctx.wild if any(k in (sp.get("archetype", "") + sp.get("likeness", "")) for k in TRICKSTERS)), None)
        if trick is not None:
            key = next(k for k in TRICKSTERS if k in (trick.get("archetype", "") + trick.get("likeness", "")))
            self.el("folklore", "trickster", c.id, self.early(c.id, r, 200), [], what=TRICKSTERS[key], species=[trick["id"]])
        beast = next((sp for sp in ctx.wild if sp.get("danger", 0) >= 2 or sp.get("kind") in ("magic", "mythic")), None)
        if beast is not None:
            self.el("folklore", "monster", c.id, self.early(c.id, r, 250), [], what="beast", species=[beast["id"]])
        sacred = [sp for sp in ctx.wild if any(x.get("religion") == c.religion for x in (sp.get("sacred") or []))]
        sup = [s[0] for s in SUPERSTITIONS if s[1](ctx)]
        for what in r.sample(sup, min(2, len(sup))):
            self.el("folklore", "superstition", c.id, self.early(c.id, r, 300), [], what=what)
        if sacred:
            self.el("folklore", "superstition", c.id, self.early(c.id, r, 200), [], what="sacred_animal", species=[sacred[0]["id"]])

    def arts(self, c, ctx: _Ctx, r: Rng) -> None:
        p = [x for x in PAINTING if x[2](ctx)]
        if p:
            name, concept, _ = r.choice(p)
            self.el("arts", "painting", c.id, self.early(c.id, r, 250), [concept, "paint"], what=name)
        s = [x for x in SCULPTURE if x[2](ctx)]
        if s:
            name, concept, _ = s[0]
            self.el("arts", "sculpture", c.id, self.early(c.id, r, 250), [concept, "carve"], what=name)
        cr = [x for x in CRAFTS if x[2](ctx)]
        for name, concept, _ in r.sample(cr, min(2, len(cr))):
            self.el("arts", "craft", c.id, self.early(c.id, r, 250), [concept, "craft"], what=name)
        nat = self.national_species(c.id)
        motif = nat or (ctx.wild[0]["id"] if ctx.wild else None)
        if motif is not None:
            self.el("arts", "motif", c.id, self.early(c.id, r, 250), [], what="animal", species=[motif])
        for tech, (name, concept) in ERA_ARTS.items():
            if TECH_RANK[tech] <= TECH_RANK.get(self.tech, 1) and self.is_first_industrial(c.id, tech):
                y = self.era_year(tech, r)
                if y:
                    self.el("arts", "era_art", c.id, y, [concept], what=name)

    # ------------------------------------------------------------------ history lookups
    def palette_names(self, c) -> list[str]:
        from .culture.inspirations import get_inspiration
        pal = get_inspiration(c.inspirations[0][0]).palette or ("#b8282e", "#f2efe6")
        out = []
        for hx in pal:
            rgb = tuple(int(hx[i:i + 2], 16) for i in (1, 3, 5))
            out.append(min(COLOURS, key=lambda k: sum((a - b) ** 2 for a, b in zip(COLOURS[k], rgb))))
        return list(dict.fromkeys(out)) or ["red"]

    def works_of(self, cid: int) -> list:
        out = []
        for ev in self.hist.events:
            if ev.type == "work":
                fig = next((p["id"] for p in ev.participants if p["kind"] == "figure"), -1)
                if fig >= 0 and self.hist.figures[fig].culture == cid:
                    out.append(ev)
        return out[:6]

    def events_of_country(self, k: int) -> list:
        return self._ev_country.get(k, [])

    def battles_won(self, k: int):
        return [e for e in self.events_of_country(k) if e.type == "battle" and e.data.get("victor") == k]

    def greatest_battle(self, cid: int):
        best = None
        for k in self.countries_of.get(cid, []):
            for e in self.events_of_country(k.id):
                if e.type == "battle" and (best is None or (e.importance, e.data.get("casualties", 0)) > (best.importance, best.data.get("casualties", 0))):
                    best = e
        return best

    def worst_calamity(self, cid: int):
        best, score = None, 0.0
        for k in self.countries_of.get(cid, []):
            for e in self.events_of_country(k.id):
                if e.type in ("plague", "famine", "earthquake", "flood", "great_fire") and e.data.get("deaths", 0) > score:
                    best, score = e, e.data.get("deaths", 0)
        return best

    def folk_hero(self, cid: int):
        cands = []
        for f in self.hist.figures:
            if f.culture != cid:
                continue
            if "rebel" in f.roles:
                cands.append((3, f.id, "rebel"))
            elif f.deeds.get("battles_won", 0) >= 2:
                cands.append((2 + f.deeds["battles_won"] * 0.2, f.id, "general"))
            elif "explorer" in f.roles:
                cands.append((1.5, f.id, "explorer"))
            elif "prophet" in f.roles:
                cands.append((1.2, f.id, "prophet"))
        if not cands:
            return None
        _, fid, why = max(cands, key=lambda x: (x[0], -x[1]))
        ev = next((e.id for e in self.hist.events if any(p["kind"] == "figure" and p["id"] == fid for p in e.participants)), -1)
        return fid, why, ev

    def national_species(self, cid: int):
        for k in self.countries_of.get(cid, []):
            nat = (self.wl.national or {}).get(str(k.id)) if self.wl is not None else None
            if nat and nat.get("animal") is not None:
                return nat["animal"]
        return None

    def is_first_industrial(self, cid: int, tech: str = "industrial") -> bool:
        """Era-defining inventions of fashion, sport, music, letters and building start with the people of the first state to
        reach that era (the first to industrialise), and spread from there."""
        return cid == self._pioneer

    # ------------------------------------------------------------------ contacts
    def contacts(self) -> list[dict]:
        H, T = self.hist, self.T
        acc: dict[tuple, dict] = {}

        def add(src, dst, via, start, end, strength, event=-1):
            if src is None or dst is None or src == dst or src < 0 or dst < 0:
                return
            key = (src, dst, via)
            cur = acc.get(key)
            if cur is None:
                acc[key] = {"from": src, "to": dst, "via": via, "start": int(start), "end": int(min(T, end)),
                            "strength": float(strength), "event": event}
            else:
                cur["start"] = min(cur["start"], int(start))
                cur["end"] = max(cur["end"], int(min(T, end)))
                cur["strength"] = min(3.0, cur["strength"] + strength)
                if cur["event"] < 0 and event >= 0:
                    cur["event"] = event
        cc = {c.id: c.culture for c in H.countries}
        # rule over another people's towns
        for s in H.settlements:
            segs = s.owners
            for i, (o, y0, e0) in enumerate(segs):
                y1 = segs[i + 1][1] if i + 1 < len(segs) else (s.ruined or T)
                if o < 0 or y1 - y0 < 30:
                    continue
                rc = cc.get(o)
                if rc is not None and rc != s.culture:
                    w = min(1.0, (y1 - y0) / 150) * (0.5 + min(1.0, s.population / 20000))
                    add(rc, s.culture, "rule", y0, y1, w, e0)
                    add(s.culture, rc, "rule", y0, y1, w * 0.4, e0)
        for p in H.pacts:
            add(cc.get(p["a"]), cc.get(p["b"]), "trade", p["since"], T, 1.0, p.get("event", -1))
            add(cc.get(p["b"]), cc.get(p["a"]), "trade", p["since"], T, 1.0, p.get("event", -1))
        econ = (self.pres.economy or {}).get("countries", {})
        for k, co in econ.items():
            for pt in co.get("trade", {}).get("partners", [])[:3]:
                add(cc.get(int(k)), cc.get(pt["country"]), "trade", T - 60, T, 0.6)
        if self.soc is not None:
            for m in self.soc.migrations:
                dst = H.settlements[m["to_settlement"]].culture if m.get("to_settlement", -1) >= 0 else cc.get(m["to_country"])
                add(m["culture"], dst, "colony" if m["kind"] == "settlers" else "migration", m["year"], T,
                    min(2.0, 0.4 + m["people"] / 4000), m.get("event", -1))
        for k in H.countries:
            for (r0, y0, e0), (r1, y1, e1) in zip(k.religions, k.religions[1:]):
                rel = H.religions[r1]
                origin = rel.naming_culture if rel.naming_culture >= 0 else (H.figures[rel.founder].culture if rel.founder >= 0 else
                                                                              (rel.cultures[0] if rel.cultures else None))
                add(origin, k.culture, "faith", y1, T, 1.2, e1)
        for ev in H.events:
            parts = [p["id"] for p in ev.participants if p["kind"] == "country"]
            if ev.type == "marriage_alliance" and len(parts) >= 2:
                add(cc.get(parts[0]), cc.get(parts[1]), "marriage", ev.year, ev.year + 120, 0.8, ev.id)
                add(cc.get(parts[1]), cc.get(parts[0]), "marriage", ev.year, ev.year + 120, 0.8, ev.id)
            elif ev.type == "war":
                att, dfn = ev.data.get("attackers", []), ev.data.get("defenders", [])
                for a in att[:2]:
                    for d in dfn[:2]:
                        add(cc.get(a), cc.get(d), "war", ev.year, (ev.end_year or ev.year) + 30, 0.4, ev.id)
                        add(cc.get(d), cc.get(a), "war", ev.year, (ev.end_year or ev.year) + 30, 0.4, ev.id)
            elif ev.type in ("settlement_founded", "colony_founded") and ev.data.get("overseas") and ev.location:
                s = H.settlements[ev.location["id"]]
                lm = int(self.geo.landmass[s.cell])
                natives = {o.culture for o in H.settlements if int(self.geo.landmass[o.cell]) == lm and o.culture != s.culture
                           and o.founded < ev.year}
                for nat in sorted(natives)[:2]:
                    add(s.culture, nat, "colony", ev.year, T, 0.8, ev.id)
                    add(nat, s.culture, "colony", ev.year, T, 0.6, ev.id)
        for k, st in self.pres.countries.items():
            for nb in st.get("land_neighbors", []):
                ka, kb = H.countries[int(k)], H.countries[nb]
                add(ka.culture, kb.culture, "neighbours", max(ka.founded, kb.founded), T, 0.6)
        return sorted(acc.values(), key=lambda x: (x["start"], x["from"], x["to"], x["via"]))

    # ------------------------------------------------------------------ diffusion
    def diffuse(self, contacts: list[dict]) -> None:
        cult = {c.id: c for c in self.cultures}
        out_of: dict[int, list] = defaultdict(list)
        for ct in contacts:
            out_of[ct["from"]].append(ct)
        taken: Counter = Counter()          # (people, category) -> traditions taken up so far
        cap = {cat: 4 for cat in CATEGORIES}
        cap.update({"cuisine": 5, "music": 4, "sports": 3, "festivals": 3, "customs": 3})
        for e in sorted(self.elements, key=lambda x: (x["born"], x["id"])):     # older traditions travel first
            if e["kind"] in ("work",) and e["category"] == "literature":
                spread_factor = 0.7          # translations travel more slowly than songs
            else:
                spread_factor = 1.0
            holders = {e["culture"]: e["born"]}
            frontier = [e["culture"]]
            for _ in range(2):
                nxt = []
                for src in frontier:
                    for ct in out_of.get(src, []):
                        dst = ct["to"]
                        if dst in holders or taken[(dst, e["category"])] >= cap[e["category"]]:
                            continue
                        t0 = max(holders[src], ct["start"])
                        if t0 >= min(ct["end"], self.T):
                            continue
                        p = CARRY[e["category"]].get(ct["via"], 0.1) * min(1.5, ct["strength"]) * 0.4 * spread_factor
                        if e["kind"] in ("myth", "religious") and ct["via"] not in ("faith", "colony"):
                            p *= 0.1                     # gods and their feasts travel with the faith
                        if "insular" in cult[dst].traits:
                            p *= 0.5
                        if ct["via"] == "trade" and "mercantile" in cult[dst].traits:
                            p *= 1.25
                        if e["kind"] in ("commemoration",):
                            p = 0.0                      # a people does not celebrate another's victory day
                        r = Rng(derive_seed(self.seed, "spread", e["id"], dst, ct["via"]))
                        if r.random() < p:
                            year = int(min(ct["end"], self.T, t0 + r.randint(5, 60)))
                            holders[dst] = year
                            e["spread"].append([dst, year, ct["via"], src, ct["event"]])
                            self.holds[dst][e["id"]] = (year, ct["via"], src, ct["event"])
                            taken[(dst, e["category"])] += 1
                            nxt.append(dst)
                frontier = nxt
                if not frontier:
                    break
            e["spread"].sort(key=lambda x: (x[1], x[0]))

    def globalise(self) -> None:
        ind_year: dict[int, int] = {}
        for k, (y, _e) in self.hist.industrial.items():
            cc = self.hist.countries[int(k)].culture
            ind_year[cc] = min(ind_year.get(cc, 10 ** 9), y)
        for e in self.elements:
            global_kind = e["kind"] in ("fashion", "era_style", "era_art", "prose") or e.get("codified") or                 (e["category"] == "music" and e["kind"] == "genre" and e["what"] in ("chamber music", "music-hall songs", "radio dance music",
                                                                                  "synthesised soundscapes"))
            if not global_kind:
                continue
            for cid, y in sorted(ind_year.items()):
                if cid in self.holds and e["id"] in self.holds[cid]:
                    continue
                r = Rng(derive_seed(self.seed, "global", e["id"], cid))
                if r.random() < 0.85:
                    year = max(e["born"], y) + r.randint(5, 45)
                    if year <= self.T:
                        e["spread"].append([cid, year, "trade", e["culture"], -1])
                        self.holds[cid][e["id"]] = (year, "trade", e["culture"], -1)
            e["spread"].sort(key=lambda x: (x[1], x[0]))

    # ------------------------------------------------------------------ new traditions where peoples meet
    def fusions(self) -> None:
        by_cat = defaultdict(list)
        for e in self.elements:
            by_cat[(e["culture"], e["category"], e["kind"])].append(e)
        for c in self.cultures:
            if c.secondary < 0 or c.founded is None:
                continue
            r = Rng(derive_seed(self.seed, "fusion", c.id))
            for parent in (c.parent, c.secondary):
                for eid, (y, via, frm, ev) in sorted(self.holds.get(parent, {}).items()):
                    el = self.elements[eid]
                    if y <= c.founded and el["kind"] != "commemoration" and eid not in self.holds[c.id] and r.random() < 0.55:
                        self.holds[c.id][eid] = (c.founded, "fusion", parent, c.origin_event)
                        el["spread"].append([c.id, c.founded, "fusion", parent, c.origin_event])
            for cat, kind in (("cuisine", "dish"), ("music", "genre"), ("festivals", "seasonal")):
                a = by_cat.get((c.parent, cat, kind)) or []
                b = by_cat.get((c.secondary, cat, kind)) or []
                if a and b:
                    ea, eb = r.choice(a), r.choice(b)
                    self.blend(c.id, ea, eb, c.founded + r.randint(0, 40), r, event=c.origin_event)
        if self.soc is not None:
            for cm in self.soc.communities:
                if cm["share"] < 0.06:
                    continue
                s = self.hist.settlements[cm["settlement"]]
                if s.culture == cm["culture"]:
                    continue
                r = Rng(derive_seed(self.seed, "meeting", s.id, cm["culture"]))
                cat = r.choice([("cuisine", "dish"), ("music", "genre")])
                a = by_cat.get((s.culture, cat[0], cat[1])) or []
                b = by_cat.get((cm["culture"], cat[0], cat[1])) or []
                if a and b:
                    self.blend(s.culture, r.choice(a), r.choice(b), cm["since"] + r.randint(10, 60), r, town=s.id, community=cm["culture"])

    def blend(self, cid: int, ea: dict, eb: dict, year: int, r: Rng, **data) -> dict:
        cat, kind = ea["category"], ea["kind"]
        if cat == "cuisine":
            e = self.el(cat, "dish", cid, year, [ea["concepts"][0] if ea["concepts"] else "new", "mix"], form=ea.get("form", "stew"),
                        main=ea.get("main", ""), second=eb.get("main", ""), method=eb.get("method", ""), occasion=r.choice(OCCASIONS),
                        fusion=True, **data)
        elif cat == "music":
            e = self.el(cat, "genre", cid, year, ["new", "song"], what="a new genre", instrument=eb.get("instrument", -1), fusion=True, **data)
        else:
            e = self.el(cat, kind, cid, year, list(ea.get("concepts", []))[:1] + ["meet"], what=ea.get("what", ""), fusion=True, **data)
        e["parents"] = [ea["id"], eb["id"]]
        return e

    # ------------------------------------------------------------------ fading and revival
    def fortunes(self) -> None:
        if TECH_RANK.get(self.tech, 1) < 3:
            return
        for e in self.elements:
            if e["category"] in ("clothing", "music", "sports", "customs", "arts") and e["kind"] not in ("fashion", "era_art", "work") \
                    and self.T - e["born"] > 300:
                r = Rng(derive_seed(self.seed, "fade", e["id"]))
                x = r.random()
                if x < 0.25:
                    e["status"] = "faded"
                    e["faded"] = int(self.era_start.get("industrial", self.T - 100) + r.randint(0, 80))
                    e["faded"] = min(self.T - 1, max(e["born"] + 1, e["faded"]))
                elif x < 0.35:
                    e["status"] = "revived"
                    e["revived"] = min(self.T - 1, self.T - r.randint(5, 80))

    # ------------------------------------------------------------------ rivalries
    def rivalries(self) -> list[dict]:
        out = []
        P = self.pres.countries
        H = self.hist
        for c in self.cultures:
            teams = [self.elements[eid] for eid in sorted(self.holds.get(c.id, {}))
                     if self.elements[eid]["category"] == "sports" and self.elements[eid].get("style") == "team"]
            sport = next((e for e in teams if e["culture"] == c.id), teams[0] if teams else None)
            if sport is None:
                continue
            towns = sorted((s for s in self.settlements_of.get(c.id, []) if s.ruined is None), key=lambda s: -s.population)[:6]
            if len(towns) < 2:
                continue
            r = Rng(derive_seed(self.seed, "rival", c.id))
            a = towns[0]
            pts = self.geo.mesh.points
            b = min(towns[1:], key=lambda s: math.dist(pts[a.cell], pts[s.cell]))
            fought = next((e for e in H.events if e.type == "battle" and e.location and e.location.get("id") in (a.id, b.id)), None)
            out.append({"kind": "towns", "a": a.id, "b": b.id, "sport": sport["id"], "culture": c.id,
                        "since": max(a.founded, b.founded, sport["born"]) + r.randint(5, 80),
                        "reason": "old_war" if fought else "neighbours", "event": fought.id if fought else -1})
        # national rivalries between states that share a game and have fought
        cc = {k.id: k.culture for k in H.countries}
        for rel in self.pres.relations:
            a, b = rel["a"], rel["b"]
            if str(a) not in P or str(b) not in P or rel.get("stance") not in ("hostile", "war", "tense"):
                continue
            ca, cb = cc[a], cc[b]
            shared = [eid for eid in self.holds.get(ca, {}) if eid in self.holds.get(cb, {}) and self.elements[eid]["category"] == "sports"]
            if not shared:
                continue
            war = next((x["events"][0] for x in rel.get("reasons", []) if x.get("factor") in ("at_war", "past_wars") and x.get("events")), -1)
            out.append({"kind": "nations", "a": a, "b": b, "sport": shared[0], "since": max(self.elements[shared[0]]["born"],
                        H.countries[a].founded, H.countries[b].founded), "reason": rel["stance"], "event": war})
        return out

    # ------------------------------------------------------------------ profiles and influence
    def profiles(self) -> list[dict]:
        out = []
        for c in self.cultures:
            holds = self.holds.get(c.id, {})
            by_cat = {cat: [] for cat in CATEGORIES}
            received: Counter = Counter()
            vias: dict[int, Counter] = defaultdict(Counter)
            first: dict[int, int] = {}
            for eid, (y, via, frm, ev) in sorted(holds.items(), key=lambda kv: (kv[1][0], kv[0])):
                el = self.elements[eid]
                by_cat[el["category"]].append(eid)
                if via != "origin":
                    origin = el["culture"]
                    received[origin] += 1
                    vias[origin][via] += 1
                    first[origin] = min(first.get(origin, y), y)
            given: Counter = Counter()
            for e in self.elements:
                if e["culture"] == c.id:
                    for dst, *_ in e["spread"]:
                        given[dst] += 1
            influences = []
            for other in sorted(set(received) | set(given)):
                influences.append({"culture": other, "received": received.get(other, 0), "given": given.get(other, 0),
                                   "vias": dict(vias.get(other, {})), "first": first.get(other)})
            influences.sort(key=lambda x: -(x["received"] + x["given"]))
            own = sum(1 for eid in holds if self.elements[eid]["culture"] == c.id)
            out.append({"culture": c.id, "elements": by_cat, "holds": {str(k): list(v) for k, v in holds.items()},
                        "influences": influences, "own": own, "adopted": len(holds) - own,
                        "given": sum(given.values())})
        return out

    def build(self) -> Heritage:
        self._ev_country: dict[int, list] = defaultdict(list)
        for ev in self.hist.events:
            for p in ev.participants:
                if p["kind"] == "country":
                    self._ev_country[p["id"]].append(ev)
        ind = sorted((v[0], int(k)) for k, v in self.hist.industrial.items())
        self._pioneer = self.hist.countries[ind[0][1]].culture if ind else \
            max(self.cultures, key=lambda c: sum(s.population for s in self.settlements_of.get(c.id, []))).id
        for c in self.cultures:
            ctx = _Ctx(self, c)
            r = Rng(derive_seed(self.seed, "culture", c.id))
            for cat in CATEGORIES:
                getattr(self, cat)(c, ctx, r.child(cat))
        contacts = self.contacts()
        self.diffuse(contacts)
        self.globalise()
        self.fusions()
        self.fortunes()
        rivalries = self.rivalries()
        return Heritage(elements=self.elements, profiles=self.profiles(), contacts=contacts, rivalries=rivalries)


def generate_heritage(cfg: WorldConfig, geo, res, cul, hist, pres, wl, soc) -> Heritage:
    return _Builder(cfg, geo, res, cul, hist, pres, wl, soc).build()
