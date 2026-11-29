"""News stage: what each nation is talking about at the moment of the snapshot.

Every story is drawn from the world as it stands and the history behind it, never invented apart
from it: rulers' ages and recent accessions, wars and battles, treaties and alliances, claims and
disputes, factions and restless provinces, the economy model (inflation, debt, shortages, prices,
firms), recent disasters, new railways, festivals of the peoples, anniversaries of great events,
scholars' new works, sacred and dangerous wildlife.

Each item has a category (official, local, international, economic, cultural, rumour, unverified),
a date relative to the present (positive: days ago; negative: an event still to come), a source in
keeping with the era and the form of government (royal proclamations and town criers, broadsheets,
newspapers, feeds, caravan radio), and links to the entities involved. Rumours and unverified
reports carry their **truth** (true, false, exaggerated or unknown) and a note for the worldbuilder
explaining what the world's data actually says.

Local papers are named in the language of their city, with a gloss, so the press sounds like it
belongs to the place.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field

from .config import WorldConfig
from .culture.cultures import Cultures
from .geography import Geography
from .history import History
from .model import tok
from .naming import Names, build_languages
from .rng import Rng
from .settings import GOVERNMENTS, get_setting

PRESS = {"ancient": "crier", "medieval": "crier", "early_modern": "broadsheet", "industrial": "newspaper",
         "modern": "newspaper", "future": "feed", "post_collapse": "radio"}
OFFICIAL = {
    "feudal_monarchy": "a royal proclamation", "principality": "a princely proclamation", "absolute_monarchy": "a royal decree",
    "constitutional_monarchy": "the court circular", "empire": "an imperial edict", "theocracy": "a temple edict",
    "republic": "the council's gazette", "federal_republic": "the federal gazette", "merchant_republic": "the signoria's notice",
    "oligarchy": "a notice of the ruling council", "one_party_state": "the party bulletin", "military_junta": "an order of the military council",
    "city_state": "the archons' notice", "chiefdom": "the chief's messengers", "tribal_confederation": "the council fires' messengers",
    "magocracy": "a decree of the mage-council", "colonial_administration": "the governor's gazette", "technocracy": "the directorate bulletin",
    "corporate_state": "a board directive", "warlord_state": "the warlord's heralds", "commune": "the assembly's notice",
    "remnant_republic": "the remnant council's broadcast",
}
MODERN_OFFICIAL = {"republic": "the government press office", "federal_republic": "the federal press office",
                   "constitutional_monarchy": "the palace press office"}
PAPER_WORDS = [("morning", "word"), ("town", "bell"), ("voice", "people"), ("star", "news"), ("river", "word"),
               ("true", "voice"), ("new", "letter"), ("watch", "tower"), ("free", "word"), ("eye", "town")]
GLOSS = {"morning word": "the morning word", "town bell": "the town bell", "voice people": "the people's voice",
         "star news": "the news-star", "river word": "word from the river", "true voice": "the true voice",
         "new letter": "the new letter", "watch tower": "the watchtower", "free word": "the free word", "eye town": "the town's eye"}
DOMAIN_FESTIVAL = {"harvest": "the harvest rites", "sun": "the sun festival", "moon": "the moon vigil", "sea": "the blessing of the fleets",
                   "storm": "the storm vigil", "death": "the feast of the dead", "sky": "the sky festival", "hearth": "the hearth feast",
                   "wisdom": "the day of learning", "craft": "the guild festival", "war": "the war games", "trade": "the great fair",
                   "river": "the river festival", "mountain": "the mountain pilgrimage", "forest": "the forest rites", "horses": "the horse fair"}
ANNIVERSARIES = (50, 100, 150, 200, 250, 300, 400, 500, 600, 700, 750, 800, 900, 1000)
ORDINAL_YEARS = {50: "fiftieth", 100: "hundredth", 150: "hundred-and-fiftieth", 200: "two-hundredth", 250: "two-hundred-and-fiftieth",
                 300: "three-hundredth", 400: "four-hundredth", 500: "five-hundredth", 600: "six-hundredth", 700: "seven-hundredth",
                 750: "seven-hundred-and-fiftieth", 800: "eight-hundredth", 900: "nine-hundredth", 1000: "thousandth"}


@dataclass
class News:
    items: list = field(default_factory=list)
    outlets: list = field(default_factory=list)

    def to_json(self) -> dict:
        return {"items": self.items, "outlets": self.outlets}

    @classmethod
    def from_json(cls, d: dict) -> "News":
        return cls(items=d.get("items", []), outlets=d.get("outlets", []))


def _contains(runs, cell: int) -> bool:
    for start, length in runs or []:
        if start <= cell < start + length:
            return True
    return False


def generate_news(cfg: WorldConfig, geo: Geography, cul: Cultures, hist: History, pres, wl, names: Names, soc=None) -> News:
    rng = Rng(cfg.stage_seed("news"))
    setting = get_setting(cfg.setting)
    T = hist.present_year
    tech = setting.era_at(T, T).tech
    lang = build_languages(cfg, cul, hist)
    N = names.data
    S, C = hist.settlements, hist.countries
    alive = sorted(int(k) for k in pres.countries)
    econ = getattr(pres, "economy", None) or {}
    species = (wl.species if wl is not None else []) or []
    cultures = hist.cultures or cul.cultures
    items: list[dict] = []
    outlets: list[dict] = []

    # ------------------------------------------------------------ the press of each nation
    press_of: dict[int, list[dict]] = defaultdict(list)
    kind = PRESS[tech]
    for cid in alive:
        st = pres.countries[str(cid)]
        towns = [s for s in st["settlements"] if S[s].ruined is None][:2] or [st["capital"]]
        for sid in towns:
            r = rng.child("outlet", cid, sid)
            L = lang(S[sid].culture)
            a, b = r.choice(PAPER_WORDS)
            native = L.compound([a, b])
            gloss = GLOSS.get(f"{a} {b}", f"{a} {b}")
            label = {"crier": f"the town criers of {tok('settlement', sid)}",
                     "broadsheet": f"*{native}* ({gloss}), a broadsheet printed in {tok('settlement', sid)}",
                     "newspaper": f"*{native}* ({gloss}), a newspaper of {tok('settlement', sid)}",
                     "feed": f"the *{native}* feed ({gloss}) of {tok('settlement', sid)}",
                     "radio": f"Radio *{native}* ({gloss}), broadcasting from {tok('settlement', sid)}"}[kind]
            o = {"id": len(outlets), "country": cid, "kind": kind, "settlement": sid, "native": native if kind != "crier" else None,
                 "gloss": gloss if kind != "crier" else None, "label": label}
            outlets.append(o)
            press_of[cid].append(o)

    def official_source(cid: int) -> str:
        gov = pres.countries[str(cid)]["government"]
        if tech in ("modern", "future") and gov in MODERN_OFFICIAL:
            return MODERN_OFFICIAL[gov]
        return OFFICIAL.get(gov, "an official notice")

    def add(cid, category, headline, body, refs, importance=2, days=None, source=None, truth=None, note=None, r=None, topic=None):
        r = r or rng
        span = {"official": (0, 30), "local": (0, 14), "international": (0, 21), "economic": (0, 30), "cultural": (-30, 10),
                "rumour": (0, 7), "unverified": (0, 10)}[category]
        if source is None:
            source = pick_source(cid, category, r)
        item = {"id": len(items), "country": cid, "category": category, "days": days if days is not None else r.randint(*span),
                "headline": headline, "body": body, "source": source, "refs": refs, "importance": importance, "topic": topic or category,
                "reliability": {"official": "official", "rumour": "rumour", "unverified": "unverified"}.get(category, "report")}
        if truth is not None:
            item["truth"], item["note"] = truth, note
        items.append(item)

    def pick_source(cid: int, category: str, r) -> str:
        """Where a story reaches people, in keeping with the era: criers and letters before print, papers after."""
        st = pres.countries[str(cid)]
        if category == "official":
            return official_source(cid)
        towns = [x for x in st["settlements"] if S[x].ruined is None][:6] or [st["capital"]]
        town = tok("settlement", r.choice(towns))
        ports = [x for x in st.get("ports", []) if S[x].ruined is None] or towns
        port = tok("settlement", r.choice(ports))
        printed = kind != "crier"
        if category == "local":
            return r.choice(press_of[cid])["label"] if press_of[cid] else f"the town criers of {town}"
        if category == "international":
            return r.choice([r.choice(press_of[cid])["label"], f"travellers at the docks of {port}"] if printed else
                            [f"letters from merchants abroad, read in {town}", "an envoy's report", f"travellers at the docks of {port}"])
        if category == "economic":
            return r.choice([r.choice(press_of[cid])["label"], f"the exchange of {town}"] if printed else
                            [f"the merchants' exchange of {town}", f"the guild hall of {town}", "the treasury's tally"])
        if category == "cultural":
            rel_id = st["state_religion"]
            temple = f"notices at the temples of {tok('religion', rel_id)}" if rel_id >= 0 else f"the guild halls of {town}"
            return r.choice([r.choice(press_of[cid])["label"], temple] if printed else [temple, f"the minstrels of {town}", f"the guild halls of {town}"])
        if category == "rumour":
            return r.choice([f"tavern talk in {town}", f"market gossip in {town}", f"dockside talk in {port}",
                             f"servants' gossip in {tok('settlement', st['capital'])}", f"a pedlar on the road to {town}",
                             f"washerwomen's talk in {town}"])
        return r.choice(["an anonymous pamphlet" if printed else "a nameless letter nailed to a church door", f"a sailor just in at {port}",
                         "a traveller's tale", "a garbled dispatch", "a fortune-teller's warning"])

    # events touching each nation, newest first
    by_country: dict[int, list] = defaultdict(list)
    for ev in hist.events:
        if T - ev.year > 60:
            continue
        for p in ev.participants:
            if p["kind"] == "country" and p["id"] in pres.countries and str(p["id"]) in pres.countries:
                by_country[p["id"]].append(ev)
    for cid in by_country:
        by_country[cid].sort(key=lambda e: -e.year)
    wars = [hist.events[w] for w in hist.active_wars]
    rel = {(r_["a"], r_["b"]): r_ for r_ in pres.relations}
    heirs = defaultdict(list)
    for f in hist.figures:
        if f.died is None and "heir" in f.roles and str(f.polity) in pres.countries:
            heirs[f.polity].append(f)
    # with people and families known, the heir is the monarch's eldest living child
    heir_person: dict[int, dict] = {}
    if soc is not None:
        for p in soc.people:
            if p["title"] == "heir" and p["country"] in alive:
                heir_person[p["country"]] = p

    def towns_of(cid):
        return [s for s in pres.countries[str(cid)]["settlements"] if S[s].ruined is None]

    def pick_town(cid, r):
        ts = towns_of(cid)
        return r.choice(ts[: max(1, min(8, len(ts)))]) if ts else pres.countries[str(cid)]["capital"]

    def other(key, cid):
        return key[1] if key[0] == cid else key[0]

    for cid in alive:
        st = pres.countries[str(cid)]
        r = rng.child("nation", cid)
        cap = st["capital"]
        ruler = st["head_of_state"]
        age = st["head_of_state_age"]
        recent = by_country.get(cid, [])
        ec = econ.get("countries", {}).get(str(cid))
        cur = N.get("countries", {}).get(str(cid), {}).get("currency") or "the coin"

        # ======================================================== official announcements
        if T - st["head_since"] <= 2:
            gov = st["government"]
            g = GOVERNMENTS.get(gov, {})
            title = (g.get("title") or ("Ruler", "Ruler"))[1 if hist.figures[ruler].gender == "f" else 0]
            fig = tok("figure", ruler)
            if g.get("succession") == "hereditary":
                heads = [f"{fig} takes the throne of {tok('country', cid)}", f"A new reign begins: {fig}", f"Long live {fig}!",
                         f"{fig} crowned in {tok('settlement', cap)}"]
                bodies = [f"{official_source(cid).capitalize()} confirms that {fig} now rules {tok('country', cid)}, and calls the provinces "
                          f"to swear loyalty in {tok('settlement', cap)}.",
                          f"Bells rang across {tok('settlement', cap)} as {fig} was proclaimed {title}; envoys are expected from every court."]
            else:
                heads = [f"{fig} sworn in as {title}", f"New {title} takes office", f"{fig} chosen to lead {tok('country', cid)}",
                         f"Inauguration of {fig}"]
                bodies = [f"{official_source(cid).capitalize()} announces that {fig} has taken office as {title} of {tok('country', cid)}.",
                          f"In {tok('settlement', cap)}, {fig} swore the oath of office before the assembled officials."]
            add(cid, "official", r.choice(heads), r.choice(bodies), [["figure", ruler]], 3, days=r.randint(5, 60), topic="accession")
        if cid in heir_person and age >= 55:
            h = heir_person[cid]
            add(cid, "official", f"{tok('person', h['id'])} confirmed as heir", f"The succession is settled on {tok('person', h['id'])}, "
                f"{'eldest daughter' if h['sex'] == 'f' else 'eldest son'} of {tok('figure', ruler)}.",
                [["person", h["id"]], ["figure", ruler]], 2)
        elif heirs.get(cid) and age >= 55 and soc is None:
            h = max(heirs[cid], key=lambda f: -f.born)
            add(cid, "official", f"{tok('figure', h.id)} named heir", f"The succession is settled on {tok('figure', h.id)}, "
                f"who will follow {tok('figure', ruler)}.", [["figure", h.id], ["figure", ruler]], 2)
        if T - st["government_since"] <= 5:
            ev = next((e for e in recent if e.type in ("reform", "revolution", "coup")), None)
            add(cid, "official", "The new order takes shape", f"Offices are being filled under the {C[cid].governments[-1][0].replace('_', ' ')} "
                f"proclaimed {T - st['government_since'] or 'this'} year{'s' if T - st['government_since'] > 1 else ''} ago"
                + (f" in {tok('event', ev.id)}" if ev else "") + ".", [["event", ev.id]] if ev else [], 2)
        my_wars = [w for w in wars if cid in w.data.get("attackers", []) + w.data.get("defenders", [])]
        for w in my_wars[:1]:
            foes = [x for x in w.data.get("attackers", []) + w.data.get("defenders", []) if x != cid and str(x) in pres.countries]
            prov = st.get("provinces") or []
            where = tok("province", r.choice(prov)) if prov else tok("settlement", cap)
            add(cid, "official", r.choice([f"Levies called up in {where}", "The realm calls its sons to arms",
                                           f"Mobilisation ordered against {tok('country', foes[0])}" if foes else "Mobilisation ordered"]),
                f"With {tok('event', w.id)} unresolved, {official_source(cid)} orders every district to send men and supplies"
                + (f" against {tok('country', foes[0])}" if foes else "") + ".", [["event", w.id]] + [["country", x] for x in foes[:2]], 3, topic="war")
            battles = [hist.events[b] for b in w.children if hist.events[b].type == "battle"][-1:]
            for b in battles:
                won = b.data.get("victor")
                if won == cid:
                    add(cid, "official", f"Victory at {tok('event', b.id)}", f"Our forces carried the field at {tok('event', b.id)}; "
                        "the bells are rung in thanks.", [["event", b.id]], 3, days=r.randint(3, 40))
        for key in [k for k in rel if cid in k]:
            ev = None
            for a in hist.alliances:
                if {a["a"], a["b"]} == set(key) and T - a["since"] <= 4:
                    ev = a.get("event", -1)
            if ev is not None and ev >= 0:
                add(cid, "official", f"Alliance with {tok('country', other(key, cid))} ratified",
                    f"{official_source(cid).capitalize()} announces that {tok('event', ev)} binds {tok('country', cid)} "
                    f"and {tok('country', other(key, cid))} in common defence.", [["event", ev], ["country", other(key, cid)]], 2)
        if ec:
            b = ec["budget"]
            if b["balance"] < -0.03 * st["gdp"]:
                src = max(b["revenue"], key=b["revenue"].get)
                add(cid, "official", r.choice([f"New levy on {src}", f"Treasury raises {src}"]),
                    f"To meet a shortfall of {round(-b['balance'] / st['gdp'] * 100, 1)}% of the realm's output, "
                    f"the treasury increases {src}. Merchants grumble.", [], 2)
            for g in ec["shortages"][:1]:
                label = econ["goods"].get(g, {}).get("label", g).lower()
                add(cid, "official", r.choice([f"Price of {label} fixed by decree", f"{label.capitalize()} rationed", f"Export of {label} forbidden",
                                               f"Hoarding of {label} outlawed"]),
                    r.choice([f"With {label} scarce, {official_source(cid)} sets a ceiling on its price and forbids hoarding.",
                              f"Every household may buy only a fixed measure of {label} until supplies recover."]), [], 2)
        for sp in species:
            if cid in (sp.get("protected_in") or []):
                spx = tok("species", sp["id"])
                add(cid, "official", r.choice([f"Protection for the {spx}", f"Hunting ban on the {spx}", f"Reserve set aside for the {spx}",
                                               f"The {spx} declared a protected creature"]),
                    r.choice([f"Taking the {spx} is now punishable by fine; its numbers have fallen across {tok('country', cid)}.",
                              f"Wardens will patrol the last haunts of the {spx}, and its trade is forbidden."]),
                    [["species", sp["id"]]], 1)
                break
        for f_ in (st.get("factions") or []):
            fa = pres.factions[f_]
            if fa["kind"] == "separatists" and fa["influence"] >= 12:
                pv = next((g.get("province") for g in fa["agenda"] if g.get("province") is not None), None)
                if pv is not None:
                    add(cid, "official", f"New governor for {tok('province', pv)}", f"Hoping to calm {tok('faction', fa['id'])}, "
                        f"the government sends a new governor to {tok('province', pv)}.", [["province", pv], ["faction", fa["id"]]], 2)
                break

        # ======================================================== local news
        for ev in recent:
            if ev.type in ("flood", "great_fire", "earthquake", "famine", "plague", "beast_incursion") and T - ev.year <= 3 \
                    and ev.location and ev.location.get("kind") == "settlement":
                sid = ev.location["id"]
                add(cid, "local", r.choice([f"{tok('settlement', sid)} rebuilds", f"Life returns to {tok('settlement', sid)}",
                                            f"Scars of {tok('event', ev.id)} still visible", f"Help sent to {tok('settlement', sid)}"]),
                    f"{'Months' if T == ev.year else f'{T - ev.year} year' + ('s' if T - ev.year > 1 else '')} after {tok('event', ev.id)}, "
                    f"{tok('settlement', sid)} is {r.choice(['clearing the last of the ruins', 'counting its losses', 'raising new walls and roofs'])}.",
                    [["event", ev.id], ["settlement", sid]], 2)
                break
        for ri, road in enumerate(pres.roads):
            hist_ = road.get("history") or []
            if not hist_ or T - hist_[-1][0] > 3:
                continue
            a_, b_ = road["from"], road["to"]
            if S[a_].owners[-1][0] != cid:
                continue
            what = {"rail": "railway", "road": "paved road", "track": "track"}[hist_[-1][1]]
            rname = N.get("roads", {}).get(str(ri), {}).get("name")
            add(cid, "local", f"New {what} joins {tok('settlement', a_)} and {tok('settlement', b_)}",
                f"The {what}" + (f", {rname}," if rname else "") + f" now runs between {tok('settlement', a_)} and {tok('settlement', b_)}"
                + (", cutting the journey to hours." if what == "railway" else "."), [["settlement", a_], ["settlement", b_]], 2)
            break
        grow = sorted(towns_of(cid)[:12], key=lambda s: -(pres.settlements[str(s)].get("growth_100y") or 0))
        if grow and (pres.settlements[str(grow[0])].get("growth_100y") or 0) > 0.6 and r.random() < 0.7:
            sid = grow[0]
            edge = "walls" if tech in ("ancient", "medieval", "early_modern") else "districts"
            add(cid, "local", r.choice([f"{tok('settlement', sid)} bursts at the seams", f"Newcomers pour into {tok('settlement', sid)}",
                                        f"Rents soar in {tok('settlement', sid)}", f"Building boom in {tok('settlement', sid)}"]),
                r.choice([f"{tok('settlement', sid)} keeps growing; new streets climb beyond the old {edge}.",
                          f"Carpenters and masons cannot keep up: {tok('settlement', sid)} has doubled within living memory.",
                          f"Lodging houses in {tok('settlement', sid)} turn away newcomers every night."]),
                [["settlement", sid]], 1)
        shrink = [s for s in towns_of(cid)[:15] if (pres.settlements[str(s)].get("growth_100y") or 0) < -0.3]
        if shrink and r.random() < 0.7:
            sid = shrink[0]
            add(cid, "local", r.choice([f"Empty houses in {tok('settlement', sid)}", f"{tok('settlement', sid)} dwindles",
                                        f"Shutters close in {tok('settlement', sid)}"]),
                r.choice([f"Families keep leaving {tok('settlement', sid)}; the market is half as busy as in grandparents' days.",
                          f"Weeds grow in the lanes of {tok('settlement', sid)}, and the young leave for the cities.",
                          f"The council of {tok('settlement', sid)} offers free plots to anyone who will stay."]), [["settlement", sid]], 1)
        # wildlife near towns
        for sp in species:
            if sp.get("danger", 0) >= 2 and sp["status"] not in ("EX", "UNC") and sp["kind"] in ("wild", "magic", "alien"):
                cand = [s for s in towns_of(cid)[:20] if _contains(sp.get("current") or sp["range"], S[s].cell)]
                if cand:
                    sid = r.choice(cand)
                    add(cid, "local", r.choice([f"{tok('species', sp['id'])} seen near {tok('settlement', sid)}",
                                                f"Shepherds of {tok('settlement', sid)} warned", f"Beware the {tok('species', sp['id'])}",
                                                f"Livestock lost near {tok('settlement', sid)}"]),
                        f"Herders near {tok('settlement', sid)} report a {tok('species', sp['id'])} on the hillsides; "
                        "the watch advises travellers to keep to the roads by night.", [["species", sp["id"]], ["settlement", sid]], 1)
                    break
        locust = next((sp for sp in species if "locust" in sp.get("tags", []) and sp["status"] != "EX"), None)
        if locust and r.random() < 0.4:
            cand = [s for s in towns_of(cid)[:20] if _contains(locust.get("current") or locust["range"], S[s].cell)]
            if cand:
                sid = cand[0]
                add(cid, "local", f"Swarms feared around {tok('settlement', sid)}", f"Farmers around {tok('settlement', sid)} watch the skies: "
                    f"the {tok('species', locust['id'])} has been seen in the fields.", [["species", locust["id"]], ["settlement", sid]], 1)
        if r.random() < 0.75:
            sid = pick_town(cid, r)
            t = geo.temperature[S[sid].cell]
            p = geo.precipitation[S[sid].cell]
            town = tok("settlement", sid)
            if t < 3:
                head, body = r.choice([(f"Hard frost grips {town}", "Wells freeze and wood-sellers double their prices."),
                                       (f"Snow cuts off {town}", "No cart has got through the passes for a week.")])
            elif p < 400:
                head, body = r.choice([(f"Drought around {town}", "The wells run low and farmers pray for rain."),
                                       (f"Dust storms over {town}", "Shutters stay closed and the market moves indoors.")])
            elif p > 1800:
                head, body = r.choice([(f"Floodwaters rise near {town}", "Low fields lie under water; boats ply the lanes."),
                                       (f"Weeks of rain soak {town}", "Roads have turned to mud and the harvest is late.")])
            else:
                head, body = r.choice([(f"A golden harvest around {town}", "Barns overflow and the price of bread is falling."),
                                       (f"Storm damage in {town}", "Roofs were torn off and a mill was flattened in the night."),
                                       (f"Fair weather for {town}'s fairs", "Traders from the countryside crowd the squares.")])
            add(cid, "local", head, body, [["settlement", sid]], 1)

        # ======================================================== international developments
        for w in wars:
            sides = w.data.get("attackers", []) + w.data.get("defenders", [])
            if cid in sides:
                continue
            near = set(st["land_neighbors"]) | set(st["sea_neighbors"])
            if near & set(sides):
                a_ = [x for x in w.data.get("attackers", []) if str(x) in pres.countries]
                d_ = [x for x in w.data.get("defenders", []) if str(x) in pres.countries]
                if a_ and d_:
                    add(cid, "international", f"Fighting goes on between {tok('country', a_[0])} and {tok('country', d_[0])}",
                        f"Refugees and rumours cross the border as {tok('event', w.id)} drags on; our government urges calm.",
                        [["event", w.id], ["country", a_[0]], ["country", d_[0]]], 2)
                    break
        for d in pres.disputes:
            if d["holder"] == cid and str(d["claimant"]) in pres.countries:
                add(cid, "international", f"{tok('country', d['claimant'])} presses its claim to {tok('settlement', d['settlements'][0])}",
                    f"Envoys of {tok('country', d['claimant'])} again demand {tok('settlement', d['settlements'][0])}, lost in "
                    f"{tok('event', d['events'][-1])}; our ministers reject the note." if d["events"] else
                    f"Envoys of {tok('country', d['claimant'])} again demand {tok('settlement', d['settlements'][0])}.",
                    [["country", d["claimant"]], ["settlement", d["settlements"][0]]], 2)
                break
            if d["claimant"] == cid and str(d["holder"]) in pres.countries:
                add(cid, "international", f"Our claim to {tok('settlement', d['settlements'][0])} renewed",
                    f"{tok('country', cid)} reminds {tok('country', d['holder'])} that {tok('settlement', d['settlements'][0])} "
                    "was never lawfully given up.", [["country", d["holder"]], ["settlement", d["settlements"][0]]], 2)
                break
        friends = sorted((r_ for k, r_ in rel.items() if cid in k and r_["stance"] in ("allied", "friendly")), key=lambda x: -x["score"])
        for r_ in friends[:1]:
            o = other((r_["a"], r_["b"]), cid)
            add(cid, "international", r.choice([f"Envoys of {tok('country', o)} received in {tok('settlement', cap)}",
                                                f"Friendship with {tok('country', o)} toasted"]),
                f"A delegation from {tok('country', o)} was received with honour; talk turned to "
                f"{r.choice(['trade', 'a royal marriage', 'the common danger', 'new roads between the two realms'])}.",
                [["country", o]], 1)
        foes = sorted((r_ for k, r_ in rel.items() if cid in k and r_["stance"] in ("hostile", "tense")), key=lambda x: x["score"])
        for r_ in foes[:1]:
            o = other((r_["a"], r_["b"]), cid)
            add(cid, "international", r.choice([f"Border incident with {tok('country', o)}", f"Envoy of {tok('country', o)} expelled",
                                                f"Tariffs raised against {tok('country', o)}"]),
                r.choice([f"Patrols of {tok('country', cid)} and {tok('country', o)} exchanged {r.choice(['shots', 'insults', 'arrows', 'blows'])} "
                          "at the frontier; both sides blame the other.",
                          f"Relations with {tok('country', o)}, already {r_['stance']}, worsen after harsh words at court.",
                          f"Merchants from {tok('country', o)} complain of new duties at our customs posts."]), [["country", o]], 2)
        # a change of ruler among neighbours and partners
        known = set(st["land_neighbors"]) | set(st["sea_neighbors"]) | {pt["country"] for pt in st.get("partners", [])}
        for o in sorted(known):
            so = pres.countries.get(str(o))
            if so and T - so["head_since"] <= 1:
                nr = tok("figure", so["head_of_state"])
                add(cid, "international", r.choice([f"New ruler in {tok('country', o)}", f"{nr} rules {tok('country', o)}",
                                                    f"Our envoy congratulates {nr}"]),
                    r.choice([f"Word arrives that {nr} now rules {tok('country', o)}.",
                              f"Our ambassador in {tok('country', o)} has presented gifts to {nr}, its new ruler."]),
                    [["country", o], ["figure", so["head_of_state"]]], 1)
                break

        # ======================================================== economic reports
        if ec:
            infl = ec["inflation"]
            if infl > 6:
                add(cid, "economic", r.choice([f"Prices climb {infl:.0f}% in a year", f"The {cur} buys less and less", "Bread riots feared as prices rise"]),
                    f"Bread and rent cost more each month; prices are up {infl:.0f}% on last year."
                    + (f" The debasement of {tok('event', ec['currency']['debasements'][-1])} is still felt." if ec["currency"]["debasements"] else ""), [], 2)
            elif infl < 0.5 and r.random() < 0.6:
                add(cid, "economic", r.choice(["Prices steady, even falling", f"A strong {cur}"]),
                    f"Shopkeepers report the {cur} holding its value; some goods are cheaper than last year.", [], 1)
            tr = ec["trade"]
            if tr["partners"] and r.random() < 0.7:
                top = tr["partners"][0]["country"]
                up = tr["balance"] > 0
                add(cid, "economic", r.choice([f"Trade with {tok('country', top)} {'booms' if up else 'leaves us in deficit'}",
                                               f"{'Exports outpace imports' if up else 'Imports outpace exports'}",
                                               f"Quarterly trade figures {'cheer' if up else 'worry'} the exchange",
                                               f"{tok('country', top)} remains our chief customer" if up else f"We buy more from {tok('country', top)} than ever"]),
                    f"Exports reached {_share(tr['exports'], st['gdp'])} of output and imports {_share(tr['imports'], st['gdp'])}; "
                    f"{tok('country', top)} remains the chief partner.", [["country", top]], 1)
            for g in ec["shortages"][:1] or ec["gluts"][:1]:
                label = econ["goods"].get(g, {}).get("label", g).lower()
                short = g in ec["shortages"]
                add(cid, "economic", f"{label.capitalize()} {'scarce and dear' if short else 'piles up unsold'}",
                    (f"Buyers queue for {label}; supplies run short and prices have risen sharply." if short else
                     f"Warehouses overflow with {label}; prices fall as traders look for buyers abroad."), [], 2)
            b = ec["budget"]
            if b["debt_ratio"] > 1.0:
                add(cid, "economic", f"Debt passes {round(b['debt_ratio'] * 100)}% of output", f"Lenders now charge {b['interest_rate']}% "
                    f"to {tok('country', cid)}" + (f", the burden of {tok('event', b['debt_events'][-1])}." if b["debt_events"] else "."), [], 2)
            firms = [f for f in econ.get("firms", []) if f["country"] == cid and f["kind"] in ("trading_house", "company", "guild")]
            if firms:
                f = max(firms, key=lambda x: x["turnover"])
                fname = N.get("firms", {}).get(str(f["id"]), {}).get("name", "a great house")
                big = fname[0].upper() + fname[1:]
                if r.random() < 0.6:
                    add(cid, "economic", r.choice([f"{big} opens new premises", f"Good year for {fname}", f"{big} hires hands", f"{big} expands abroad"]),
                        r.choice([f"{big} of {tok('settlement', f['hq'])} reports brisk business in {f['industry']}.",
                                  f"Ledgers at {fname} show its best year in a generation, thanks to {f['industry']}."]),
                        [["settlement", f["hq"]]], 1)
        for e in recent:
            if e.type == "discovery" and T - e.year <= 15:
                add(cid, "economic", f"{e.data.get('resource', 'ore').replace('_', ' ').capitalize()} fields still yield",
                    f"Years after {tok('event', e.id)}, prospectors still crowd the diggings.", [["event", e.id]], 1)
                break

        # ======================================================== cultural events
        culture = C[cid].culture
        trads = cultures[culture].traditions if culture < len(cultures) else []
        tnames = N.get("cultures", {}).get(str(culture), {}).get("traditions", [])
        fest = [(i, t_) for i, t_ in enumerate(trads) if t_.get("type") == "festival"]
        if fest:
            i, t_ = r.choice(fest)
            fname = tnames[i] if i < len(tnames) and tnames[i] else "the festival"
            sid = pick_town(cid, r)
            add(cid, "cultural", r.choice([f"Preparations for *{fname}* in {tok('settlement', sid)}", f"*{fname}* draws near",
                                           f"{tok('settlement', sid)} decks its streets for *{fname}*"]),
                f"{tok('settlement', sid)} readies for *{fname}*, when the {tok('culture', culture)} {t_['text']}.",
                [["culture", culture], ["settlement", sid]], 1, days=-r.randint(3, 40))
        rel_id = st["state_religion"]
        if rel_id >= 0 and r.random() < 0.65:
            rg = hist.religions[rel_id]
            if rg.deities:
                d = rg.deities[0]
                fest_name = DOMAIN_FESTIVAL.get(d["domain"], "the holy days")
                dname = (N.get("religions", {}).get(str(rel_id), {}).get("deities") or [{}])[0].get("name", "")
                add(cid, "cultural", r.choice([f"Pilgrims gather for {fest_name}", f"Temples fill for {fest_name}", f"Roads crowded before {fest_name}"]),
                    f"Temples of {tok('religion', rel_id)} fill for {fest_name}"
                    + (f" in honour of {dname}." if dname else "."), [["religion", rel_id]], 1, days=-r.randint(1, 25))
        for e in sorted(recent, key=lambda x: -x.importance):
            age_ = T - e.year
            if age_ in ANNIVERSARIES and e.importance >= 3:
                add(cid, "cultural", f"The {ORDINAL_YEARS[age_]} anniversary of {tok('event', e.id)}",
                    f"Speeches, processions and old songs recall {tok('event', e.id)}, {age_} years ago.", [["event", e.id]], 2, days=-r.randint(0, 20))
                break
        for ev in hist.events:
            if ev.type == "work" and T - ev.year <= 8 and any(p_["kind"] == "country" and p_["id"] == cid for p_ in ev.participants):
                author = next((p_["id"] for p_ in ev.participants if p_["kind"] == "figure"), -1)
                add(cid, "cultural", f"Everyone is talking about {tok('event', ev.id)}",
                    f"{tok('figure', author)}'s {ev.data.get('work', 'work')} is read aloud in every tavern and salon.",
                    [["event", ev.id], ["figure", author]], 1)
                break
        for lid in sorted({l for s in towns_of(cid)[:10] for l in S[s].landmarks}):
            lm = hist.landmarks[lid]
            if lm.status == "standing" and (T - lm.built) in ANNIVERSARIES:
                add(cid, "cultural", f"{tok('landmark', lid)} turns {T - lm.built}", f"Crowds gather at {tok('landmark', lid)} in "
                    f"{tok('settlement', lm.settlement)}, raised {T - lm.built} years ago.", [["settlement", lm.settlement]], 1, days=-r.randint(0, 15))
                break
        nat = (wl.national.get(str(cid)) if wl is not None else None) or {}
        if nat.get("animal") is not None and r.random() < 0.35:
            sp = species[nat["animal"]]
            emblem = tok("species", sp["id"])
            head, body = r.choice([(f"The {emblem} on show in {tok('settlement', cap)}", f"An exhibition celebrates the {emblem}, emblem of the nation."),
                                   (f"New coins bear the {emblem}", f"The mint strikes a new issue showing the {emblem}."),
                                   (f"Children's pageant of the {emblem}", f"Schoolchildren in {tok('settlement', cap)} parade in masks of the {emblem}.")])
            add(cid, "cultural", head, body, [["species", sp["id"]]], 1, days=-r.randint(0, 20))

        # ======================================================== rumours and gossip (with the truth)
        court = f"courtiers in {tok('settlement', cap)}"
        if age >= 62:
            sick = age >= 74
            add(cid, "rumour", r.choice([f"Is {tok('figure', ruler)} ill?", f"Physicians seen at the palace of {tok('figure', ruler)}",
                                         f"Empty throne at the feast"]),
                r.choice([f"They say the {age}-year-old {tok('figure', ruler)} has not been seen in public for weeks.",
                          f"Servants whisper that {tok('figure', ruler)}, now {age}, can barely climb the stairs."]), [["figure", ruler]], 2,
                source=court, truth="true" if sick else "false",
                note=(f"{tok('figure', ruler)} is {age}: the illness is real." if sick else f"{tok('figure', ruler)} is {age} and in fair health; the absence is a hunting trip."), r=r)
        if not heirs.get(cid) and cid not in heir_person \
                and C[cid].governments[-1][0] in ("feudal_monarchy", "absolute_monarchy", "empire", "principality", "constitutional_monarchy"):
            add(cid, "rumour", "Who will inherit?", f"With no heir named, the great families of {tok('country', cid)} are said to be choosing sides.",
                [["figure", ruler]], 2, source=court, truth="true", note="There is indeed no recorded heir; a succession crisis is plausible.", r=r)
        for f_ in (st.get("factions") or []):
            fa = pres.factions[f_]
            if fa["kind"] in ("separatists", "revanchists", "monarchists", "war_party") and fa["influence"] >= 10:
                truth = "true" if st["stability"] < 40 else "exaggerated"
                add(cid, "rumour", r.choice([f"A plot by {tok('faction', fa['id'])}?", f"Secret meetings of {tok('faction', fa['id'])}",
                                             f"Weapons found in a cellar"]),
                    r.choice([f"Talk in the taverns is of secret meetings of {tok('faction', fa['id'])}.",
                              f"A cellar full of weapons, they say, belonged to friends of {tok('faction', fa['id'])}."]),
                    [["faction", fa["id"]]], 2, truth=truth,
                    note=(f"Stability is {st['stability']}/100: the plot is real." if truth == "true" else
                          f"{tok('faction', fa['id'])} holds about {fa['influence']}% of influence and grumbles, but no plot exists."), r=r)
                break
        sid = pick_town(cid, r)
        rich = [g for g in ("gold", "silver", "gems") if g in pres.settlements[str(sid)].get("resources", [])]
        if rich or r.random() < 0.3:
            metal = rich[0] if rich else r.choice(["gold", "silver"])
            add(cid, "rumour", r.choice([f"{metal.capitalize()} in the hills above {tok('settlement', sid)}?", f"A strike near {tok('settlement', sid)}?"]),
                r.choice([f"A shepherd swears he found {metal} in a stream near {tok('settlement', sid)}; half the town is buying shovels.",
                          f"Strangers with picks have been seen asking about the old workings near {tok('settlement', sid)}."]),
                [["settlement", sid]], 1, truth="true" if rich else "false",
            note=(f"There really are {rich[0]} deposits near {tok('settlement', sid)}." if rich else f"There are no precious deposits near {tok('settlement', sid)}."), r=r)
        if ec and r.random() < 0.6:
            b = ec["budget"]
            broke = b["debt_ratio"] > 0.9 or b["balance"] < -0.03 * st["gdp"]
            add(cid, "rumour", r.choice(["Is the treasury empty?", "Unpaid soldiers, unpaid clerks?", "The crown jewels pawned?"]),
                r.choice(["Clerks complain their wages are weeks late, and moneylenders are seen leaving the treasury.",
                          f"They say the treasury of {tok('country', cid)} has had to borrow just to pay the guards."]),
                [], 2, truth="true" if broke else "false",
                note=(f"Public debt is {round(b['debt_ratio'] * 100)}% of output and the budget "
                      f"{'runs a deficit' if b['balance'] < 0 else 'barely balances'}: the money troubles are real." if broke
                      else f"The budget runs a surplus and debt is a modest {round(b['debt_ratio'] * 100)}% of output."), r=r)
        gone = [sp for sp in species if sp["status"] == "EX" and any(c_ == cid for c_, _ in sp.get("countries", []))]
        if gone and r.random() < 0.5:
            sp = r.choice(gone)
            add(cid, "rumour", r.choice([f"The {tok('species', sp['id'])} seen again?", f"Is the {tok('species', sp['id'])} back?",
                                         f"Hunters say the {tok('species', sp['id'])} lives"]), f"Hunters claim to have seen a {tok('species', sp['id'])} in the "
                f"wilds of {tok('country', cid)}, though none has been recorded in generations.", [["species", sp["id"]]], 1, source="hunters' tales",
                truth="false", note=f"The {tok('species', sp['id'])} died out around {sp['extinct']['year']}; the sighting is mistaken.", r=r)
        for r_ in foes[:1]:
            o = other((r_["a"], r_["b"]), cid)
            so = pres.countries[str(o)]
            strong = so["military"]["strength_index"] > st["military"]["strength_index"] * 0.8 and r_["stance"] == "hostile"
            add(cid, "rumour", r.choice([f"{tok('country', o)} massing troops?", f"Camp fires across the border", f"Is {tok('country', o)} arming?"]),
                r.choice([f"Carters back from the border say {tok('country', o)} is gathering soldiers.",
                          f"Shepherds report the glow of many camp fires on the {tok('country', o, 'adj')} side of the frontier."]),
                [["country", o]], 2, truth="true" if strong else "exaggerated",
                note=(f"{tok('country', o)} is hostile and strong enough (strength {so['military']['strength_index']} to our {st['military']['strength_index']})."
                      if strong else f"Relations are {r_['stance']}, but {tok('country', o)} has no forces gathering."), r=r)

        # ======================================================== unverified reports
        far = [o for o in alive if o != cid and o not in st["land_neighbors"]]
        if far and r.random() < 0.6:
            o = r.choice(far)
            so = pres.countries[str(o)]
            changed = T - so["head_since"] <= 3
            add(cid, "unverified", r.choice([f"Upheaval in {tok('country', o)}?", f"Strange news from {tok('country', o)}"]),
                f"It is claimed that the ruler of {tok('country', o)} has fallen.",
                [["country", o]], 1, truth="true" if changed else "false",
                note=(f"{tok('figure', so['head_of_state'])} did come to power recently ({so['head_since']})." if changed
                      else f"{tok('figure', so['head_of_state'])} has ruled {tok('country', o)} since {so['head_since']}; nothing has happened."), r=r)
        for w in my_wars[:1]:
            enemy_towns = [s for x in w.data.get("attackers", []) + w.data.get("defenders", []) if x != cid and str(x) in pres.countries
                           for s in pres.countries[str(x)]["settlements"][:6]]
            if enemy_towns:
                t_ = r.choice(enemy_towns)
                add(cid, "unverified", f"Has {tok('settlement', t_)} fallen?", f"An unconfirmed dispatch says our army has taken {tok('settlement', t_)}.",
                    [["settlement", t_], ["event", w.id]], 2, truth="unknown",
                    note=f"{tok('settlement', t_)} is still held by {tok('country', S[t_].owners[-1][0])} at the moment of the snapshot; the war is undecided.", r=r)
        plague = next((e for e in recent if e.type == "plague" and T - e.year <= 3), None)
        if plague or r.random() < 0.4:
            sid = plague.location["id"] if plague and plague.location and plague.location.get("kind") == "settlement" else pick_town(cid, r)
            add(cid, "unverified", r.choice([f"Fever in {tok('settlement', sid)}?", f"Sickness hushed up in {tok('settlement', sid)}?"]),
                f"It is said a sickness is spreading in {tok('settlement', sid)} and the authorities hide it.",
                [["settlement", sid]], 1, truth="true" if plague else "false",
                note=(f"{tok('event', plague.id)} is real and recent." if plague else "There is no epidemic; the story is scaremongering."), r=r)
        if setting.key in ("low_fantasy", "high_fantasy"):
            beasts = [sp for sp in species if sp["kind"] == "magic" and any(c_ == cid for c_, _ in sp.get("countries", []))]
            if beasts:
                sp = r.choice(beasts)
                add(cid, "unverified", f"A {tok('species', sp['id'])} over the hills?", f"Villagers swear they saw a {tok('species', sp['id'])} at dusk.",
                    [["species", sp["id"]]], 1, truth="unknown" if sp["status"] == "UNC" else "true",
                    note=(f"Scholars have never confirmed the {tok('species', sp['id'])}." if sp["status"] == "UNC"
                          else f"The {tok('species', sp['id'])} does live here, though very few remain."), r=r)

    # ------------------------------------------------------------ people and families in the news
    if soc is not None:
        _society_news(soc, hist, pres, alive, add, rng, T, tech)

    # every nation hears something of each kind: routine but grounded stories fill any gap
    have = defaultdict(set)
    for it in items:
        have[it["country"]].add(it["category"])
    for cid in alive:
        st = pres.countries[str(cid)]
        r = rng.child("routine", cid)
        cap, ruler = tok("settlement", st["capital"]), tok("figure", st["head_of_state"])
        town_id = pick_town(cid, r)
        town = tok("settlement", town_id)
        prov = st.get("provinces") or []
        cur = N.get("countries", {}).get(str(cid), {}).get("currency") or "coin"
        missing = [c for c in ("official", "local", "international", "economic", "cultural", "rumour", "unverified") if c not in have[cid]]
        for cat in missing:
            if cat == "official":
                head, body = r.choice([
                    (f"Census ordered in {tok('province', r.choice(prov))}" if prov else "Census ordered", "Clerks will count every household before the year is out."),
                    (f"Road from {cap} to {town} to be repaired", "Gangs of labourers are being hired for the season."),
                    ("New coins to be struck", f"The mint will strike a fresh issue of the {cur}."),
                    (f"{ruler} to hear petitions", f"On the next audience day in {cap}, {ruler} will hear complaints from all comers.")])
                add(cid, cat, head, body, [["figure", st["head_of_state"]]], 1, r=r)
            elif cat == "local":
                head, body = r.choice([
                    (f"Market day draws crowds in {town}", "Stalls of cloth, spices and livestock filled the square from dawn."),
                    (f"New well dug in {town}", "The neighbourhood will no longer queue at the river."),
                    (f"Night watch praised in {town}", "A fire in the tanners' quarter was put out before it could spread.")])
                add(cid, cat, head, body, [["settlement", town_id]], 1, r=r)
            elif cat == "international":
                partners = [pt["country"] for pt in st.get("partners", [])] or st["land_neighbors"] or st["sea_neighbors"] \
                    or [o for o in alive if o != cid]
                if partners:
                    o = r.choice(partners)
                    add(cid, cat, r.choice([f"Merchants from {tok('country', o)} arrive", f"Letters from {tok('country', o)}"]),
                        r.choice([f"A train of traders from {tok('country', o)} has reached {town}, with news and goods.",
                                  f"Our envoy in {tok('country', o)} writes that all is quiet there."]), [["country", o]], 1, r=r)
            elif cat == "economic":
                where = tok("province", r.choice(prov)) if prov else town
                add(cid, cat, r.choice([f"Harvest report from {where}", f"Steady trade in {town}"]),
                    r.choice([f"Yields in {where} are close to the ten-year average; granaries are adequate.",
                              f"Merchants in {town} report an ordinary season, neither boom nor bust."]), [], 1, r=r)
            elif cat == "cultural":
                add(cid, cat, r.choice([f"Players open a new piece in {cap}", f"Wedding of the season in {cap}", f"Poetry contest in {town}"]),
                    r.choice(["Crowds spill out of the doors every night.", "Half the great families are said to be invited.",
                              "Rhymers from across the land compete for a purse of silver."]), [], 1, days=-r.randint(0, 20), r=r)
            elif cat == "rumour":
                add(cid, cat, r.choice([f"{ruler}'s new favourite?", "A scandal among the great families"]),
                    r.choice([f"Gossips say {ruler} has a new favourite at court.", f"Two great houses of {cap} are said to be feuding over a broken betrothal."]),
                    [["figure", st["head_of_state"]]], 1, truth="unknown",
                    note="Court intrigues like this are not part of the recorded world; use or discard as you wish.", r=r)
            elif cat == "unverified":
                add(cid, cat, r.choice([f"Lights in the sky over {town}?", f"A two-headed calf born near {town}?"]),
                    "Several people swear to it, but no one of standing has seen it.", [["settlement", town_id]], 1, truth="false",
                    note="Nothing in the world's record supports this; it is a tall tale.", r=r)

    items.sort(key=lambda it: (it["country"], it["days"]))
    for i, it in enumerate(items):
        it["id"] = i
    return News(items=items, outlets=outlets)


def _share(v: float, total: float) -> str:
    return f"{round(100 * v / max(1, total))}%"


NOTABLE_STORY = {
    "innkeeper": ("{p} marks {n} years behind the bar", "Regulars of the inn in {t} drank to {p}, who has kept it for {n} years."),
    "harbourmaster": ("Harbourmaster {p} warns of silting", "{p} says the harbour of {t} will need dredging before the autumn fleets."),
    "priest": ("{p} preaches to a packed temple", "Crowds in {t} came to hear {p}, whose sermons are the talk of the town."),
    "guild_master": ("Guild master {p} raises dues", "Members of the guild in {t} grumble at the new dues set by {p}."),
    "union_leader": ("{p} threatens a strike", "Workers in {t} will down tools unless wages rise, says {p}."),
    "factory_owner": ("{p} opens a new works", "{p} has opened a larger works in {t}, hiring hundreds."),
    "mayor": ("{p} promises new paving", "{p} told the council of {t} that the main streets will be paved by spring."),
    "healer": ("{p} praised for tireless work", "In {t}, {p} has been seeing the sick day and night during a spell of fever."),
    "professor": ("{p} publishes a new treatise", "Scholars in {t} are arguing over the latest work of {p}."),
    "editor": ("Editor {p} summoned by officials", "{p}, who runs a paper in {t}, was questioned about a critical article."),
    "ship_captain": ("Captain {p} back from a long voyage", "{p} has returned to {t} with a hold full of foreign goods and stories."),
    "mine_overseer": ("New seam found under {t}", "{p}, who oversees the mines of {t}, says the find will keep the pits busy for years."),
    "teacher": ("{p} opens a school for the poor", "Children of {t} who cannot pay will be taught by {p} for free."),
    "merchant": ("{p} wins a rich contract", "The merchant {p} of {t} will supply the garrison for the coming year."),
    "castellan": ("{p} inspects the walls", "{p}, commander of the fortress at {t}, has ordered repairs to the gatehouse."),
    "judge": ("Judge {p} hands down a famous verdict", "The ruling by {p} in {t} has divided opinion across the land."),
    "minister": ("Minister {p} under fire", "Critics in {t} blame {p} for the price of bread."),
}


def _society_news(soc, hist, pres, alive, add, rng, T, tech) -> None:
    people, fams = soc.people, soc.families
    by_country: dict[int, list] = defaultdict(list)
    for p in people:
        if p["died"] is None and p["country"] in alive:
            by_country[p["country"]].append(p)
    fam_by_country: dict[int, list] = defaultdict(list)
    for f in fams:
        if f["status"] != "extinct" and f["country"] in alive:
            fam_by_country[f["country"]].append(f)
    for cid in alive:
        r = rng.child("society", cid)
        st = pres.countries[str(cid)]
        living = by_country.get(cid, [])
        # a birth in the reigning house
        royal_babies = [p for p in living if p["born"] >= T - 1 and p["family"] >= 0 and fams[p["family"]]["kind"] == "royal"
                        and fams[p["family"]]["status"] == "reigning"]
        if royal_babies:
            b = royal_babies[0]
            par = b["father"] if b["father"] >= 0 else b["mother"]
            add(cid, "official", f"A {'daughter' if b['sex'] == 'f' else 'son'} for {tok('person', par)}",
                f"{tok('person', b['id'])} was born to {tok('person', par)} of {tok('family', b['family'])}; the bells will ring for three days.",
                [["person", b["id"]], ["family", b["family"]]], 2, days=r.randint(1, 40), topic="royal birth")
        # weddings of the great families
        wed = [(p, s_, y, e) for p in living for s_, y, e in p["spouses"] if y >= T - 1 and p["family"] >= 0
               and fams[p["family"]]["kind"] in ("royal", "noble", "merchant", "industrial", "political") and p["id"] < s_]
        if wed:
            p, s_, y, e = wed[0]
            q = people[s_]
            add(cid, "cultural", f"Wedding of the season: {tok('person', p['id'])} and {tok('person', q['id'])}",
                f"{tok('family', p['family'])}" + (f" and {tok('family', q['family'])}" if q["family"] >= 0 else "")
                + " celebrate the match" + (f", which seals {tok('event', e)}" if e >= 0 else "") + ".",
                [["person", p["id"]], ["person", q["id"]]], 2, days=-r.randint(0, 20), topic="wedding")
        # a notable citizen in the local news
        notables = [p for p in living if p["notable"] in NOTABLE_STORY]
        if notables and r.random() < 0.75:
            p = r.choice(notables)
            head, body = NOTABLE_STORY[p["notable"]]
            n = max(5, min(40, (T - p["born"]) - 25))
            fmt = {"p": tok("person", p["id"]), "t": tok("settlement", p["home"]), "n": n}
            add(cid, "local", head.format(**fmt), body.format(**fmt), [["person", p["id"]], ["settlement", p["home"]]], 1, topic="townsfolk")
        # feuds between the great houses
        houses = fam_by_country.get(cid, [])
        feud = next(((f, x) for f in houses for x in f["rivals"] if fams[x["family"]]["status"] != "extinct"
                     and fams[x["family"]]["country"] == cid and f["id"] < x["family"]), None)
        if feud and r.random() < 0.8:
            f, x = feud
            g = fams[x["family"]]
            why = {"civil_war": f"they took opposite sides in {tok('event', x['event'])}" if x["event"] >= 0 else "an old civil war",
                   "throne": "one house took the throne the other lost", "trade": "they fight over the same trade",
                   "lost_seat": "one lost its seat to the other's state"}.get(x["reason"], "old grievances")
            add(cid, "rumour", r.choice([f"Bad blood between {tok('family', f['id'])} and {tok('family', g['id'])}",
                                         f"Swords drawn at a feast?"]),
                f"Guests say members of {tok('family', f['id'])} and {tok('family', g['id'])} nearly came to blows at a banquet.",
                [["family", f["id"]], ["family", g["id"]]], 2, truth="exaggerated",
                note=f"The rivalry is real ({why}), but no blows were struck.", r=r, topic="feud")
        # a pretender abroad or at home
        claim = next(((f, c) for f in fams for c in f["claims"] if c["country"] == cid and c.get("claimant", -1) >= 0
                      and people[c["claimant"]]["died"] is None), None)
        if claim and r.random() < 0.85:
            f, c = claim
            pr = c["claimant"]
            truth = "true" if c.get("faction", -1) >= 0 and st["stability"] < 45 else "unknown" if c.get("faction", -1) >= 0 else "false"
            add(cid, "rumour", f"Is {tok('person', pr)} planning a return?",
                f"Talk is that {tok('person', pr)} of {tok('family', f['id'])}, heir of the old rulers, has been meeting friends of the cause.",
                [["person", pr], ["family", f["id"]]], 2, truth=truth,
                note={"true": f"Stability is {st['stability']}/100 and the monarchists are organised: a bid is being prepared.",
                      "unknown": "The monarchists exist, but nothing in the record shows a plan; use it as you like.",
                      "false": f"{tok('person', pr)} has no faction behind them and lives quietly."}[truth], r=r, topic="pretender")
    # refugees and emigrants
    for m in soc.migrations:
        if m["status"] != "ongoing" or m["to_country"] not in alive or m["from_country"] not in alive:
            continue
        r = rng.child("migration", m["id"])
        yearly = max(10, m["people"] // max(1, m["end_year"] - m["year"] or 1))
        if m["kind"] == "war_refugees" and r.random() < 0.9:
            add(m["to_country"], "international", f"Refugees from {tok('country', m['from_country'])} reach {tok('settlement', m['to_settlement'])}",
                f"Families fleeing the fighting in {tok('country', m['from_country'])} are camped outside {tok('settlement', m['to_settlement'])}; "
                f"officials count about {yearly:,} a year.", [["country", m["from_country"]], ["settlement", m["to_settlement"]]], 2,
                topic="refugees")
        elif m["kind"] == "economic" and r.random() < 0.35:
            add(m["from_country"], "economic", f"The young leave for {tok('country', m['to_country'])}",
                f"Some {yearly:,} people a year now seek work in {tok('country', m['to_country'])}, where wages are higher.",
                [["country", m["to_country"]]], 1, topic="emigration")
