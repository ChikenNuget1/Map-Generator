"""Narrative stage: templated descriptions derived from structured data.

Every sentence here is a rendering of facts already in the world data. Entity
references are emitted as tokens (``[[country:3]]``) and resolved by the client, so
renaming an entity never invalidates text. This stage is deterministic and always
available; LLM prose (optional) is layered on top by the app, never instead.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from .config import WorldConfig
from .culture.cultures import Cultures
from .culture.inspirations import get_inspiration
from .geography import Geography
from .geography.biomes import BIOME_TABLE
from .history import History
from .model import tok
from .naming import Names
from .present import Present
from .resources import RESOURCES
from .rng import Rng, derive_seed
from .settings import GOVERNMENTS, get_setting

FACTOR_PHRASES = {
    "harbour": "a sheltered natural harbour", "river_mouth": "the mouth of a river", "confluence": "the meeting of two rivers",
    "lakeshore": "a lakeshore", "coast": "the coast", "defensible_hill": "a defensible hilltop",
    "oasis": "an oasis in the desert", "fertile_land": "rich farmland", "resources": "valuable mineral deposits",
    "river": "a river crossing",
}
REASON_PHRASES = {
    "colonisation": "", "mining": "to exploit nearby deposits",
    "frontier_fort": "as a frontier stronghold", "harbour": "around its harbour",
    "overseas_colony": "as an overseas colony", "overseas_settlement": "by settlers who crossed the sea",
    "hearth": "", "landfall": "by the first colonists",
}
CRISIS_LABEL = {"debasement": "Debasement of the coinage", "bankruptcy": "Royal bankruptcy",
                "labour_shortage": "Labour shortage", "banking_collapse": "Banking collapse",
                "trade_collapse": "Collapse of trade"}
STANCE_WORDS = {"war": "at war", "allied": "allied", "friendly": "friendly", "cordial": "cordial",
                "neutral": "neutral", "tense": "tense", "hostile": "hostile"}
FACTOR_TEXT = {
    "past_wars": "a history of war", "lost_territory": "territory lost in past treaties",
    "separation": "a bitter separation", "past_alliance": "past cooperation", "past_trade": "old trading ties",
    "past_marriage": "past royal marriages", "betrayal": "a broken alliance", "shared_culture": "a shared culture",
    "shared_religion": "a shared faith", "sectarian_rivalry": "a sectarian split", "religious_difference": "rival faiths",
    "territorial_claim": "an unresolved territorial claim", "alliance": "a formal alliance", "trade_pact": "a trade pact",
    "dynastic_tie": "dynastic ties", "power_imbalance": "an imbalance of power", "trade": "mutual trade",
    "common_enemy": "a common enemy", "at_war": "open war",
}


def fmt_pop(p: float) -> str:
    p = float(p)
    if p >= 1e9:
        return f"{p / 1e9:.1f} billion"
    if p >= 1e6:
        return f"{p / 1e6:.1f} million"
    if p >= 10000:
        return f"{round(p, -3):,.0f}"
    if p >= 1000:
        return f"{round(p, -2):,.0f}"
    return f"{round(p, -1):,.0f}"


def article(word: str) -> str:
    return "an" if word[:1].lower() in "aeiou" else "a"


def count_word(n: int) -> str:
    return "none" if n == 0 else str(n)


def listing(items: list[str], conj: str = "and") -> str:
    items = [i for i in items if i]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + f" {conj} " + items[-1]


@dataclass
class Narrative:
    data: dict

    def to_json(self) -> dict:
        return self.data

    @classmethod
    def from_json(cls, d: dict) -> "Narrative":
        return cls(data=d)


class _Writer:
    def __init__(self, cfg, geo, cul, hist: History, pres: Present, names: Names):
        self.cfg, self.geo, self.cul, self.hist, self.pres, self.names = cfg, geo, cul, hist, pres, names
        self.setting = get_setting(cfg.setting)
        self.cal = hist.calendar
        self.T = hist.present_year

    def year(self, y: int | None) -> str:
        if y is None:
            return "the present"
        if y <= 0:
            return "before the reckoning began"
        return f"{y} {self.cal}"

    def part(self, ev, role: str | None = None, kind: str = "country") -> list[int]:
        return [p["id"] for p in ev.participants if p["kind"] == kind and (role is None or p.get("role") == role)]

    def gov_label(self, g: str) -> str:
        return GOVERNMENTS.get(g, {"label": g})["label"].lower()

    def title_of(self, fid: int, pid: int, year: int) -> str:
        c = self.hist.countries[pid]
        gov = c.governments[0][0]
        for g, y, _ in c.governments:
            if y <= year:
                gov = g
        f = self.hist.figures[fid]
        t = GOVERNMENTS[gov]["title"]
        return t[1] if f.gender == "f" else t[0]

    # -------------------------------------------------------------- events
    def event_title(self, ev) -> str:
        named = self.names.get("events", ev.id)
        if named:
            return named[:1].upper() + named[1:]
        c = self.part(ev)
        loc = ev.location
        s = tok("settlement", loc["id"]) if loc and loc["kind"] == "settlement" else ""
        t = ev.type
        a = tok("country", c[0]) if c else ""
        b = tok("country", c[1]) if len(c) > 1 else ""
        titles = {
            "settlement_founded": lambda: f"Founding of {s}", "polity_founded": lambda: f"Rise of {a}", "colony_founded": lambda: f"Founding of {a}",
            "landfall": lambda: "Landfall", "succession_crisis": lambda: f"Succession crisis in {a}", "civil_war": lambda: f"Civil war in {a}",
            "secession": lambda: f"Secession of {a}", "independence": lambda: f"Independence of {a}", "revolt": lambda: f"Revolt at {s}",
            "union": lambda: f"Union of {a} and {b}", "alliance": lambda: f"Alliance of {a} and {b}",
            "alliance_broken": lambda: f"End of the {a}–{b} alliance", "trade_pact": lambda: f"Trade pact between {a} and {b}",
            "marriage_alliance": lambda: f"Marriage alliance of {a} and {b}", "reform": lambda: f"Reform in {a}",
            "revolution": lambda: f"Revolution in {a}", "coup": lambda: f"Coup in {a}", "imperial_proclamation": lambda: f"{a} proclaimed an empire",
            "capital_moved": lambda: f"Capital of {a} moved to {s}", "famine": lambda: f"Famine in {a}", "earthquake": lambda: f"Earthquake at {s}",
            "flood": lambda: f"Flood at {s}", "great_fire": lambda: f"Great fire of {s}", "beast_incursion": lambda: f"Beast incursion at {s}",
            "witch_hunt": lambda: f"Witch hunts in {a}", "conversion": lambda: f"{a} adopts {tok('religion', ev.data.get('to', 0))}",
            "religion_founded": lambda: f"Founding of {tok('religion', ev.data.get('religion', 0))}",
            "schism": lambda: f"Schism of {tok('religion', ev.data.get('parent', 0))}",
            "landmark_built": lambda: f"Construction of {tok('landmark', ev.data.get('landmark', 0))}",
            "landmark_rebuilt": lambda: f"Rebuilding of {tok('landmark', ev.data.get('landmark', 0))}",
            "industrialisation": lambda: f"Industrialisation of {a}", "collapse": lambda: "The Collapse",
            "successor_state": lambda: f"Rise of {a}", "polity_collapse": lambda: f"Fall of {a}", "submission": lambda: f"{s} submits to {b or a}",
            "culture_emerged": lambda: f"Rise of the {tok('culture', ev.data.get('culture', 0))}",
            "border_settlement": lambda: f"Border treaty between {tok('country', c[0])} and {tok('country', c[-1])}" if len(c) > 1 else "Border treaty",
            "economic_crisis": lambda: f"{CRISIS_LABEL.get(ev.data.get('kind'), 'Economic crisis')} in {a}",
            "discovery": lambda: f"Discovery of {RESOURCES.get(ev.data.get('resource', ''), ('Riches',))[0].lower()} at {s}",
            "golden_age": lambda: f"Golden age of {a}",
        }
        fn = titles.get(t)
        return fn() if fn else t.replace("_", " ").capitalize()

    def event_summary(self, ev) -> str:
        t = ev.type
        h = self.hist
        d = ev.data
        c = self.part(ev)
        loc = ev.location
        s = tok("settlement", loc["id"]) if loc and loc["kind"] == "settlement" else "an unrecorded place"
        figs = self.part(ev, kind="figure")
        if t == "settlement_founded":
            sid = loc["id"]
            st = h.settlements[sid]
            who = f"Settlers from {tok('country', st.founder_polity)}" if st.founder_polity >= 0 else \
                f"{tok('culture', st.founder_culture, 'adj')} settlers"
            site = listing([FACTOR_PHRASES[f] for f in d.get("factors", [])[:2] if f in FACTOR_PHRASES])
            reason = REASON_PHRASES.get(d.get("reason", ""), "")
            out = f"{who} founded {s}{' ' + reason if reason else ''}"
            out += f", drawn by {site}." if site else "."
            if st.founder_figure >= 0:
                out += f" The foundation was sponsored by {tok('figure', st.founder_figure)}."
            return out
        if t in ("polity_founded", "colony_founded", "successor_state"):
            pid = c[0]
            ruler = figs[0] if figs else -1
            gov = h.countries[pid].governments[0][0]
            out = f"{tok('figure', ruler)} founded {tok('country', pid)} as a {self.gov_label(gov)} centred on {s}."
            if d.get("epoch"):
                out += f" It was the first state recorded in the chronicles; the reckoning of years ({self.cal}) begins with its founding."
            if t == "successor_state" and len(c) > 1:
                out = f"{tok('country', pid)} rose from the ruins of {tok('country', c[1])}, keeping {s} as its seat under {tok('figure', ruler)}."
            if t == "colony_founded":
                out = f"After Landfall, {tok('culture', h.countries[pid].culture, 'adj')} colonists established {tok('country', pid)} at {s}."
            members = [x["settlement"] for x in ev.consequences if x["type"] == "settlement_transfer" and x["settlement"] != loc["id"]]
            if members:
                out += f" Neighbouring communities such as {listing([tok('settlement', m) for m in members[:3]])} joined it."
            return out
        if t == "landfall":
            return (f"Colony ships carrying {listing([tok('culture', x) for x in d.get('cultures', [])])} settlers made "
                    f"landfall. The calendar ({self.cal}) counts the years since.")
        if t == "war":
            att, dfn = d.get("attackers", []), d.get("defenders", [])
            a, b = tok("country", att[0]) if att else "?", tok("country", dfn[0]) if dfn else "?"
            cause = d.get("cause")
            phrase = {
                "claim": f"to recover {listing([tok('settlement', x) for x in d.get('settlements', [])[:2]])}",
                "rivalry": "after years of rivalry", "religion": "over religious differences",
                "resource": f"to seize its {RESOURCES.get(d.get('resource', ''), ('resources',))[0].lower()}",
                "opportunity": f"taking advantage of turmoil in {b}", "succession": f"pressing a claim to the throne of {b}",
                "conquest": "driven by its ruler's ambitions", "border": "over a disputed border",
            }.get(cause, "")
            out = f"{a} went to war with {b} {phrase}.".replace("  ", " ")
            if ev.causes:
                out += f" The war grew out of {tok('event', ev.causes[-1])}."
            allies = [tok("country", x) for x in att[1:] + dfn[1:]]
            if allies:
                out += f" {listing(allies)} joined through their alliances."
            n_battles = sum(1 for ch in ev.children if h.events[ch].type == "battle")
            if n_battles:
                out += f" {n_battles} battle{'s were' if n_battles > 1 else ' was'} recorded."
            out += " " + self._war_outcome(ev)
            return out.strip()
        if t == "battle":
            winner, loser = (self.part(ev, "victor") or [-1])[0], (self.part(ev, "defeated") or [-1])[0]
            wc = self.part(ev, "victorious commander", "figure")
            out = f"{tok('country', winner)} defeated {tok('country', loser)} near {s}"
            out += f" under the command of {tok('figure', wc[0])}." if wc else "."
            if d.get("casualties"):
                out += f" Some {fmt_pop(d['casualties'])} soldiers were killed or wounded."
            if d.get("sacked"):
                out += f" {s} was sacked."
            if d.get("commander_killed") is not None:
                out += f" {tok('figure', d['commander_killed'])} fell in the fighting."
            return out
        if t == "treaty":
            war = ev.parent
            terms = d.get("terms", [])
            ceded = [x for x in ev.consequences if x["type"] == "settlement_transfer"]
            out = f"Signed at {s}, the treaty ended {tok('event', war)}."
            if "annexation" in terms and ceded:
                out += f" {tok('country', ceded[0]['from'])} was annexed by {tok('country', ceded[0]['to'])}."
            elif ceded:
                out += f" {tok('country', ceded[0]['from'])} ceded {listing([tok('settlement', x['settlement']) for x in ceded])} to {tok('country', ceded[0]['to'])}."
            if "status quo" in terms:
                out += " Neither side gained territory."
            if any(x["type"] == "claim_created" for x in ev.consequences):
                out += " The losing side never renounced its claim."
            return out
        if t == "succession_crisis":
            pid = c[0]
            late = (self.part(ev, "late ruler", "figure") or [-1])[0]
            out = f"The death of {tok('figure', late)} left {tok('country', pid)} without a clear heir."
            succ = self.part(ev, "successor", "figure")
            outcome = d.get("outcome")
            out += {"collateral": f" A distant relative, {tok('figure', succ[0]) if succ else 'a cousin'}, took the throne.",
                    "new_dynasty": f" {tok('figure', succ[0]) if succ else 'A noble'} seized power and founded a new dynasty.",
                    "civil_war": " Rival claimants plunged the realm into civil war.",
                    "union": " The crown passed to a neighbouring house through an earlier marriage alliance.",
                    "succession_war": " A neighbouring house invaded to press its own claim."}.get(outcome, "")
            return out
        if t == "civil_war":
            pid = c[0]
            rebel = (self.part(ev, "pretender", "figure") or [-1])[0]
            inc = (self.part(ev, "incumbent", "figure") or [-1])[0]
            out = f"{tok('figure', rebel)} rose against {tok('figure', inc)} of {tok('country', pid)}."
            outcome = d.get("outcome")
            if outcome == "secession":
                new = next((x["country"] for x in ev.consequences if x["type"] == "polity_created"), None)
                out += f" The rebels broke away and formed {tok('country', new)}." if new is not None else ""
            elif outcome == "usurpation":
                out += f" {tok('figure', rebel)} won and took the throne."
            else:
                out += " The rebellion was crushed."
            return out
        if t in ("secession", "independence"):
            pid = c[0]
            parent = c[1] if len(c) > 1 else -1
            leader = figs[0] if figs else -1
            out = f"{tok('country', pid)} broke away from {tok('country', parent)}, with {s} as its capital, led by {tok('figure', leader)}."
            if ev.causes:
                out += f" The break followed {listing([tok('event', x) for x in ev.causes[-2:]])}."
            return out
        if t == "revolt":
            pid = c[0]
            leader = (self.part(ev, "rebel leader", "figure") or [-1])[0]
            n = len(d.get("settlements", []))
            what = "a minority region" if d.get("kind") == "independence" else "distant provinces"
            out = f"{tok('figure', leader)} led {what} of {tok('country', pid)} ({n} settlement{'s' if n != 1 else ''} around {s}) in revolt."
            if ev.causes:
                out += f" Grievances dated back to {tok('event', ev.causes[0])}."
            out += {"suppressed": " The revolt was suppressed.",
                    "independence": " It succeeded, and a new state was proclaimed.",
                    "reunification": f" The rebels joined their kin in {tok('country', c[-1])}."}.get(d.get("outcome"), "")
            return out
        if t == "union":
            kind = d.get("kind", "union")
            return (f"{tok('country', c[1])} was absorbed into {tok('country', c[0])} through a {kind}."
                    + (f" It followed {tok('event', ev.causes[0])}." if ev.causes else ""))
        if t == "alliance":
            rival = d.get("against", -1)
            return f"{tok('country', c[0])} and {tok('country', c[1])} formed an alliance against {tok('country', rival)}."
        if t == "alliance_broken":
            return f"The alliance between {tok('country', c[0])} and {tok('country', c[1])} ({tok('event', ev.causes[0]) if ev.causes else ''}) collapsed."
        if t == "trade_pact":
            ex = d.get("exports", {})
            parts = []
            for k, goods in ex.items():
                if goods:
                    parts.append(f"{tok('country', int(k))} supplying {listing([RESOURCES[g][0].lower() for g in goods])}")
            return f"{tok('country', c[0])} and {tok('country', c[1])} agreed a trade pact" + (f", with {listing(parts)}." if parts else ".")
        if t == "marriage_alliance":
            return f"A royal marriage joined the ruling houses of {tok('country', c[0])} and {tok('country', c[1])}."
        if t in ("reform", "revolution", "coup", "imperial_proclamation"):
            pid = c[0]
            fr, to = self.gov_label(d.get("from", "")), self.gov_label(d.get("to", ""))
            leader = self.part(ev, "new leader", "figure")
            old = (self.part(ev, "deposed", "figure") or self.part(ev, "reformer", "figure") or [-1])[0]
            if t == "imperial_proclamation":
                out = f"{tok('figure', old)} proclaimed {tok('country', pid)} an empire."
            elif t == "reform":
                out = f"{tok('country', pid)} reformed from a {fr} into a {to}."
            elif t == "coup":
                out = f"The army overthrew {tok('figure', old)} and {tok('country', pid)} became a {to}."
            else:
                out = f"Revolution swept away {tok('figure', old)}; {tok('country', pid)} changed from a {fr} into a {to}."
            if leader:
                out += f" {tok('figure', leader[0])} became its new leader."
            if ev.causes:
                out += f" Discontent had been building since {tok('event', ev.causes[-1])}."
            return out
        if t == "capital_moved":
            pid = c[0]
            why = " after losing its former capital" if d.get("reason") == "lost" else " as the new city outgrew the old"
            return f"{tok('country', pid)} moved its capital from {tok('settlement', d.get('from', 0))} to {tok('settlement', d.get('to', 0))}{why}."
        if t == "plague":
            n = len(d.get("settlements", []))
            return (f"Plague broke out in {s} and spread to {n - 1} other settlement{'s' if n != 2 else ''}, "
                    f"killing an estimated {fmt_pop(d.get('deaths', 0))} people.")
        if t == "famine":
            return f"Failed harvests brought famine to {tok('country', c[0])}; an estimated {fmt_pop(d.get('deaths', 0))} died."
        if t in ("earthquake", "flood", "great_fire", "beast_incursion"):
            what = {"earthquake": "An earthquake struck", "flood": "Floodwaters inundated", "great_fire": "A great fire swept through",
                    "beast_incursion": "Monstrous beasts attacked"}[t]
            out = f"{what} {s}, killing about {fmt_pop(d.get('deaths', 0))}."
            destroyed = [x["landmark"] for x in ev.consequences if x["type"] == "landmark_destroyed"]
            if destroyed:
                out += f" {listing([tok('landmark', x) for x in destroyed])} {'was' if len(destroyed) == 1 else 'were'} left in ruins."
            if any(x["type"] == "settlement_destroyed" for x in ev.consequences):
                out += f" {s} was abandoned."
            return out
        if t == "witch_hunt":
            return f"Fear of witchcraft gripped {tok('country', c[0])}, and trials spread from {s}."
        if t == "religion_founded":
            prophet = (self.part(ev, "prophet", "figure") or [-1])[0]
            return f"{tok('figure', prophet)} began preaching {tok('religion', d.get('religion', 0))} in {s}."
        if t == "conversion":
            return (f"{tok('country', c[0])} adopted {tok('religion', d.get('to', 0))} as its state faith, "
                    f"turning from {tok('religion', d.get('from', 0))}.")
        if t == "schism":
            leader = (self.part(ev, "reformer", "figure") or [-1])[0]
            return (f"{tok('figure', leader)} broke with {tok('religion', d.get('parent', 0))} in {s}, "
                    f"founding {tok('religion', d.get('religion', 0))}.")
        if t == "landmark_built":
            lm = h.landmarks[d.get("landmark", 0)]
            out = f"{tok('figure', lm.builder_figure)} of {tok('country', lm.builder_polity)} commissioned {tok('landmark', lm.id)} in {s}."
            if lm.cause_event >= 0 and lm.type in ("monument", "fortress", "walls", "temple", "assembly", "palace"):
                why = {"monument": "to commemorate", "fortress": "after", "walls": "after", "temple": "following",
                       "assembly": "following", "palace": "following"}[lm.type]
                out += f" It was built {why} {tok('event', lm.cause_event)}."
            return out
        if t == "landmark_rebuilt":
            return f"{tok('landmark', d.get('landmark', 0))} in {s} was rebuilt by {tok('country', c[0])}."
        if t == "industrialisation":
            src = self.part(ev, "source")
            out = (f"Industrialisation began in {tok('country', c[0])}" +
                   (f", spreading from {tok('country', src[0])}." if src else (" — the first state to industrialise." if d.get("first") else ".")))
            if d.get("invention") and d.get("inventor", -1) >= 0:
                machine = re.sub(r"^(a|an|the) ", "", d["invention"])
                out += (f" {tok('figure', d['inventor'])} brought in the {machine} from abroad." if d.get("introduced")
                        else f" {tok('figure', d['inventor'])} built the first {machine}.")
            return out
        if t == "collapse":
            return (f"The old world collapsed in {d.get('cause', 'catastrophe')}. Cities emptied, states dissolved and "
                    f"most great works fell into ruin.")
        if t == "polity_collapse":
            return f"{tok('country', c[0])} ceased to exist after losing its last settlement."
        if t == "submission":
            return f"{s} accepted the rule of {tok('country', c[-1])}."
        if t == "border_settlement":
            ceded = [x["settlement"] for x in ev.consequences if x["type"] == "settlement_transfer"]
            giver, taker = (c[0], c[-1]) if len(c) > 1 else (-1, -1)
            places = listing([tok("settlement", x) for x in ceded]) or s
            how = {"pressure": f"Pressed by its stronger neighbour, {tok('country', giver)} gave up",
                   "sale": f"{tok('country', giver)} sold",
                   "exchange": f"In an exchange of claims, {tok('country', giver)} handed over"}.get(d.get("terms"), f"{tok('country', giver)} ceded")
            cut = ("an enclave wholly surrounded by" if d.get("enclave") else "land cut off from the rest of its territory and bordering")
            return f"{how} {places}, {cut} {tok('country', taker)}, to {tok('country', taker)}."
        if t == "culture_emerged" and d.get("reason") in ("fusion", "creole"):
            new, parent, other = d.get("culture", 0), d.get("parent", 0), d.get("secondary", 0)
            n = len(d.get("settlements", []))
            if d["reason"] == "creole":
                out = (f"Generations after the {tok('culture', parent)} settled {s}, the colonists and their {tok('culture', other)} "
                       f"neighbours had married, traded and worshipped together for so long that the people of {s} and {n - 1} other "
                       f"town{'s' if n != 2 else ''} had become a new people: the {tok('culture', new)}, speaking a creole tongue "
                       f"that borrows freely from both.")
            else:
                out = (f"After generations under the rule of {tok('country', c[0]) if c else 'foreign lords'}, the "
                       f"{tok('culture', parent)} of {s} and {n - 1} other town{'s' if n != 2 else ''} had absorbed so much of their "
                       f"{tok('culture', other)} rulers' ways and words that they had become a people of their own: the "
                       f"{tok('culture', new)}.")
            return out
        if t == "culture_emerged":
            new, parent = d.get("culture", 0), d.get("parent", 0)
            n = len(d.get("settlements", []))
            where = "across the sea from their homeland" if d.get("reason") == "overseas" else \
                f"under the long rule of {tok('country', c[0])}" if c else "far from their homeland"
            out = (f"Long separated from their kin {where}, the people of {s} and {n - 1} other settlement"
                   f"{'s' if n != 2 else ''} had become a people of their own: the {tok('culture', new)}, "
                   f"descended from the {tok('culture', parent)}. Their speech had drifted into a language of its own.")
            if ev.causes:
                out += f" Their story began with {tok('event', ev.causes[0])}."
            return out
        if t == "work":
            fig = (self.part(ev, d.get("role"), "figure") or [-1])[0]
            patron = self.part(ev, "patron", "figure")
            title = self.names.get("events", ev.id) or "a celebrated work"
            role = d.get("role", "scholar")
            text = {
                "scholar": f"The scholar {tok('figure', fig)} of {s} completed {title}.",
                "artist": f"{tok('figure', fig)} of {s} created {title}, admired for generations.",
                "merchant": f"{tok('figure', fig)} founded {title}, a trading house based in {s}.",
                "philosopher": f"{tok('figure', fig)} taught in {s}; followers wrote down the {title}.",
                "mystic": f"{tok('figure', fig)} of {s} recorded the {title}, drawing pilgrims to the city.",
                "physician": f"{tok('figure', fig)} of {s} wrote {title}, the first careful account of the disease.",
                "inventor": f"{tok('figure', fig)} of {s} built the first {re.sub(r'^(a|an|the) ', '', d.get('subject', 'machine'))}.",
            }.get(role, f"{tok('figure', fig)} of {s} completed {title}.")
            if d.get("institution") is not None:
                text += f" The work came out of {tok('landmark', d['institution'])}."
            if patron:
                text += f" {tok('figure', patron[0])} was its patron."
            return text
        if t == "economic_crisis":
            country = tok("country", c[0]) if c else "the realm"
            cause = tok("event", ev.causes[0]) if ev.causes else None
            text = {
                "debasement": f"Years of war emptied the treasury of {country}, and its coinage was debased.",
                "bankruptcy": f"War debts drove the crown of {country} into bankruptcy.",
                "labour_shortage": f"So many died that the fields of {country} lay untended and wages soared.",
                "banking_collapse": f"The great banking houses of {s} collapsed, ruining merchants across {country}.",
                "trade_collapse": f"Trade in {country} collapsed and the markets of {s} emptied.",
            }.get(d.get("kind"), f"An economic crisis struck {country}.")
            if cause:
                text += f" It followed {cause}."
            return text
        if t == "discovery":
            res = RESOURCES.get(d.get("resource", ""), ("Riches",))[0].lower()
            return (f"Deposits of {res} were discovered near {s}"
                    f"{' in ' + tok('country', c[0]) if c else ''}. Prospectors flocked to the town, which grew quickly.")
        if t == "golden_age":
            return (f"Peace and trade brought a golden age to {tok('country', c[0])}, centred on {s}"
                    f"{', lasting until ' + self.year(ev.end_year) if ev.end_year else ''}."
                    + (f" It rested on {tok('event', ev.causes[-1])}." if ev.causes else ""))
        return ""

    def _war_outcome(self, ev) -> str:
        d = ev.data
        if d.get("ongoing"):
            return "The war is still being fought."
        out = d.get("outcome") or {}
        treaty = next((ch for ch in ev.children if self.hist.events[ch].type == "treaty"), None)
        tt = f" under {tok('event', treaty)}" if treaty is not None else ""
        end = self.year(ev.end_year)
        if out.get("type") == "annexation":
            return f"It ended in {end} with {tok('country', out['winner'])} annexing {tok('country', out['loser'])}{tt}."
        if out.get("type") == "victory":
            ceded = [x["settlement"] for x in self.hist.events[treaty].consequences
                     if x["type"] == "settlement_transfer"] if treaty is not None else []
            gain = f", gaining {listing([tok('settlement', x) for x in ceded])}" if ceded else ""
            return f"It ended in {end} with victory for {tok('country', out['winner'])}{gain}{tt}."
        if out.get("type") == "white_peace":
            return f"It ended in {end} without a victor{tt}."
        return f"It petered out by {end}."

    # ------------------------------------------------------------ countries
    def country(self, c) -> dict:
        h, pres = self.hist, self.pres
        st = pres.countries.get(str(c.id))
        origin = {"emergence": "as one of the early states", "secession": f"when it broke away from {tok('country', c.parent)}",
                  "independence": f"when it won independence from {tok('country', c.parent)}",
                  "successor": f"from the ruins of {tok('country', c.parent)}", "landfall": "in the first years after Landfall",
                  "colony": "as a colony"}.get(c.origin, "")
        out = {}
        if st is None:
            gov = c.governments[-1][0]
            succ = f" It was succeeded by {tok('country', c.successor)}." if c.successor >= 0 else ""
            out["overview"] = (f"{tok('country', c.id)} was a {self.gov_label(gov)} founded in {self.year(c.founded)} {origin}, "
                               f"ruled from {tok('settlement', c.capitals[-1][0])}. It ended in {self.year(c.ended)} "
                               f"with {tok('event', c.end_event)}.{succ}")
            out["history"] = self.country_history(c)
            return out
        top_biome = BIOME_TABLE[st["biomes"][0][0]][2].lower() if st["biomes"] else "varied land"
        lm = st["features"].get("landmasses", [])
        where = f" on {tok('feature', lm[0])}" if lm else ""
        seas = st["features"].get("seas", [])
        coast = f", with coasts on {listing([tok('feature', x) for x in seas[:2]])}" if seas else " and has no coastline"
        ruler = st["head_of_state"]
        title = self.title_of(ruler, c.id, c.rulers[-1][1])
        main_culture = st["cultures"][0][0] if st["cultures"] else c.culture
        overview = (f"{tok('country', c.id)} is a {self.gov_label(st['government'])}{where}, governed from "
                    f"{tok('settlement', st['capital'])}. Its {fmt_pop(st['population'])} inhabitants live across "
                    f"{st['area_km2']:,} km² of mostly {top_biome}{coast}. The state was founded in {self.year(c.founded)} "
                    f"{origin}. It is ruled by {title} {tok('figure', ruler)}, and its people are predominantly "
                    f"{tok('culture', main_culture, 'adj')} and follow {tok('religion', st['state_religion'])}.")
        out["overview"] = overview
        rivers = st["features"].get("river", [])
        ranges = st["features"].get("mountain_range", [])
        geo_bits = []
        if ranges:
            geo_bits.append(f"the {listing([tok('feature', x) for x in ranges[:2]])}")
        if rivers:
            geo_bits.append(f"the valley{'s' if len(rivers) > 1 else ''} of the {listing([tok('feature', x) for x in rivers[:3]])}")
        biomes = listing([f"{BIOME_TABLE[b][2].lower()} ({round(sh * 100)}%)" for b, sh in st["biomes"][:3]])
        out["geography"] = (f"The territory is made up of {biomes}." +
                            (f" Its landscape is shaped by {listing(geo_bits)}." if geo_bits else "") +
                            (" It is landlocked." if st["landlocked"] else f" It has {len(st['ports'])} port{'s' if len(st['ports']) != 1 else ''}."))
        exp = listing([RESOURCES[g][0].lower() for g in st["exports"][:4]])
        imp = listing([RESOURCES[g][0].lower() for g in st["imports"][:4]])
        out["economy"] = (f"The economy rests on {listing(st['industries'][:4])}." +
                          (f" It exports {exp}" if exp else "") + (f" and imports {imp}." if imp and exp else (f" It imports {imp}." if imp else ".")))
        m = st["military"]
        rec = m.get("record", {})
        out["military"] = (f"The armed forces number around {fmt_pop(m['personnel'])}, chiefly {listing(m['composition'][:3])}." +
                           (f" Its navy of {m['navy']} is based in {m['naval_ports']} port{'s' if m['naval_ports'] != 1 else ''}." if m["navy"] else "") +
                           (f" In the past two centuries it has won {count_word(rec.get('won', 0))} war{'s' if rec.get('won', 0) != 1 else ''} "
                            f"and lost {count_word(rec.get('lost', 0))}." if rec else "") +
                           (" It is currently at war." if m["at_war"] else ""))
        fin = self.finance(c.id)
        if fin:
            out["finance"] = fin
        out["history"] = self.country_history(c)
        return out

    def finance(self, cid: int) -> str:
        """Public finance, money and trade, read straight from the economy model."""
        E = self.pres.economy or {}
        ec = E.get("countries", {}).get(str(cid))
        st = self.pres.countries.get(str(cid))
        if not ec or not st:
            return ""
        b = ec["budget"]
        gdp = max(1, st["gdp"])
        rev = sorted(b["revenue"].items(), key=lambda kv: -kv[1])
        spend = sorted(b["spending"].items(), key=lambda kv: -kv[1])
        phrase = {"armed forces": "the armed forces", "debt interest": "interest on its debts",
                  "court and household": "the court", "temples and clergy": "the temples and clergy",
                  "roads and public works": "roads and public works", "administration": "administration",
                  "schools, health and welfare": "schools, health and welfare"}
        out = (f"{tok('country', cid)} raises about {round(b['tax_take'] * 100)}% of its output in revenue, "
               f"chiefly from {rev[0][0]}" + (f", followed by {rev[1][0]}" if len(rev) > 1 and rev[1][1] > 0.2 * rev[0][1] else "") +
               f". Most of it goes on {phrase.get(spend[0][0], spend[0][0])}" +
               (f", then {phrase.get(spend[1][0], spend[1][0])}" if len(spend) > 1 else "") + ". ")
        bal = b["balance"] / gdp * 100
        out += (f"The treasury runs a surplus of {bal:.1f}% of output. " if bal > 0.3 else
                f"The treasury runs a deficit of {-bal:.1f}% of output. " if bal < -0.3 else "The budget roughly balances. ")
        debt = round(b["debt_ratio"] * 100)
        cause = f", much of it from {tok('event', b['debt_events'][-1])}" if b["debt_events"] and debt > 60 else ""
        out += f"Public debt stands at {debt}% of output{cause}; lenders charge {b['interest_rate']}% ({b['rating']}). "
        if b["defaults"]:
            out += f"It last defaulted in {tok('event', b['defaults'][-1])}. "
        cur = ec["currency"]
        name = self.names.get("countries", cid, "currency") or None
        ref = E.get("reference", cid)
        money = f"the {name}" if name else "its currency"
        if cid == ref:
            out += f"{money[0].upper() + money[1:]} ({cur['regime']}) is the money other states measure themselves against"
        elif cur.get("peg") is not None:
            out += f"{money[0].upper() + money[1:]} is pegged to the money of {tok('country', cur['peg'])}"
        else:
            ref_name = self.names.get("countries", ref, "currency")
            out += (f"{money[0].upper() + money[1:]} ({cur['regime']}) trades at {cur['rate']} to the "
                    f"{ref_name + ' of ' if ref_name else 'money of '}{tok('country', ref)}")
        out += f", and prices rise {ec['inflation']}% a year. " if ec["inflation"] >= 0 else f", and prices fall {-ec['inflation']}% a year. "
        tr = ec["trade"]
        if tr["exports"] + tr["imports"] > 0:
            top = tr["partners"][0]["country"] if tr["partners"] else -1
            out += (f"Trade is worth {round(tr['openness'] * 100)}% of output, with a "
                    f"{'surplus' if tr['balance'] >= 0 else 'deficit'}" + (f"; its main partner is {tok('country', top)}." if top >= 0 else "."))
        return out.strip()

    def country_history(self, c) -> str:
        h = self.hist
        evs = [e for e in h.events if any(p["kind"] == "country" and p["id"] == c.id for p in e.participants)
               and e.importance >= 3 and e.type != "battle"]
        evs.sort(key=lambda e: (e.year, e.id))
        bits = []
        for e in evs[:1] + [e for e in evs[1:] if e.importance >= 3][-6:]:
            bits.append(f"{tok('event', e.id)} ({self.year(e.year)})")
        govs = [g for g, _, _ in c.governments]
        n_rulers = len(c.rulers)
        out = f"Defining moments: {'; '.join(bits)}." if bits else ""
        out += f" It has had {n_rulers} ruler{'s' if n_rulers != 1 else ''}"
        if len(govs) > 1 and govs[0] == govs[-1]:
            out += f" and passed through {len(govs)} changes of government before returning to being a {self.gov_label(govs[-1])}."
        elif len(govs) > 1:
            out += f" and passed through {len(govs)} forms of government, from {self.gov_label(govs[0])} to {self.gov_label(govs[-1])}."
        else:
            out += "."
        return out.strip()

    # ---------------------------------------------------------- settlements
    def settlement(self, s) -> dict:
        h, pres = self.hist, self.pres
        st = pres.settlements.get(str(s.id), {})
        site = [FACTOR_PHRASES[f] for f in s.factors[:3] if f in FACTOR_PHRASES]
        river = self.geo.river_of[s.cell]
        river_feat = next((f.id for f in self.geo.features if f.kind == "river" and f.data.get("river_index") == int(river)), None) if river >= 0 else None
        why = f"{tok('settlement', s.id)} grew up around {listing(site) or 'unremarkable farmland'}"
        if river_feat is not None:
            why += f" on the {tok('feature', river_feat)}"
        why += "."
        ety = self.names.data.get("settlements", {}).get(str(s.id), {}).get("etymology", {})
        if ety.get("new_of") is not None:
            why += f" Its name honours {tok('settlement', ety['new_of'])}, the home its founders left behind."
        elif ety.get("glosses"):
            why += (f" The name comes from {tok('culture', ety['culture'], 'adj')} words meaning "
                    f"'{' '.join(ety['glosses'])}'.")
        if s.founded <= 0:
            origin = f"Its origins predate written records; it was a heartland of the {tok('culture', s.founder_culture, 'adj')} people."
        else:
            founder = f"settlers from {tok('country', s.founder_polity)}" if s.founder_polity >= 0 else \
                f"{tok('culture', s.founder_culture, 'adj')} settlers"
            reason = REASON_PHRASES.get(s.founding_reason, "")
            origin = f"It was founded in {self.year(s.founded)} by {founder}{' ' + reason if reason else ''}."
        owners = [o for o in s.owners if o[0] >= 0]
        dev = ""
        distinct = []
        for o in owners:
            if not distinct or distinct[-1][0] != o[0]:
                distinct.append(o)
        if len(distinct) > 1:
            parts = []
            for i, (pid, y, eid) in enumerate(distinct[-4:]):
                parts.append(f"{tok('country', pid)} from {self.year(y)}" + (f" ({tok('event', eid)})" if eid >= 0 and i > 0 else ""))
            dev = f"It has changed hands {len(distinct) - 1} time{'s' if len(distinct) > 2 else ''}: {listing(parts, 'then')}. "
        elif distinct:
            dev = f"It has belonged to {tok('country', distinct[0][0])} since {self.year(distinct[0][1])}. "
        calamities = [e for e in h.events if e.location and e.location.get("kind") == "settlement" and e.location["id"] == s.id
                      and e.type in ("plague", "earthquake", "great_fire", "flood", "battle", "beast_incursion")]
        if calamities:
            dev += f"It suffered {listing([tok('event', e.id) for e in calamities[-3:]])}. "
        if s.ruined is not None:
            dev += f"It was {s.ruin_reason or 'abandoned'} in {self.year(s.ruined)} and survives only as ruins."
        else:
            roles = st.get("roles", [])
            dev += f"Today it is a {st.get('tier', 'settlement')} of about {fmt_pop(s.population)} people"
            if roles:
                dev += f", known as a {listing(roles[:3])}"
            dev += "."
        return {"why": why, "origin": origin, "development": dev.strip()}

    # ----------------------------------------------------------- others
    def culture(self, c) -> str:
        insp = listing([get_inspiration(k).label for k, _ in c.inspirations])
        nm = self.names.data.get("cultures", {}).get(str(c.id), {})
        traditions = []
        for i, t in enumerate(c.traditions):
            native = (nm.get("traditions") or [""] * len(c.traditions))[i] if i < len(nm.get("traditions", [])) else ""
            if t["type"] == "festival" and native:
                traditions.append(f"the festival of {native} ('{' '.join(t.get('concepts', []))}'), which {t['text']}")
            elif t["type"] == "practice":
                traditions.append(t["text"])
            else:
                traditions.append(f"a custom by which the community {t['text']}")
        landmass = self.geo.landmass[c.hearth]
        hearth_s = next((s.id for s in self.hist.settlements if s.cell == c.hearth), None)
        lineage = ""
        if c.parent >= 0 and getattr(c, "secondary", -1) >= 0:
            lineage = (f"The {tok('culture', c.id)} were born in {self.year(c.founded)} from the meeting of the {tok('culture', c.parent)} "
                       f"and the {tok('culture', c.secondary)}" + (f" ({tok('event', c.origin_event)})" if c.origin_event >= 0 else "")
                       + "; their language borrows from both. ")
        elif c.parent >= 0:
            lineage = (f"The {tok('culture', c.id)} descend from the {tok('culture', c.parent)}, from whom they separated "
                       f"in {self.year(c.founded)}" + (f" ({tok('event', c.origin_event)})" if c.origin_event >= 0 else "") + ". ")
        out = lineage + (f"The {tok('culture', c.id)} are {article(c.traits[0])} {listing(c.traits)} people whose homeland lies around "
               f"{tok('settlement', hearth_s) if hearth_s is not None else 'their ancestral valleys'}"
               f"{' on ' + tok('feature', int(landmass)) if landmass >= 0 else ''}. Their culture is {insp}. ")
        out += (f"They build in {listing(c.materials)}, favouring {listing(c.architecture[:3])}. "
                f"Staple foods include {listing(c.staples)}. ")
        if traditions:
            out += f"Notable traditions include {listing(traditions, 'and')}."
        return out

    def province(self, pv: dict) -> str:
        term = pv["term"]
        out = (f"{tok('province', pv['id'])} is {article(term)} {term} of {tok('country', pv['country'])}, governed from "
               f"{tok('settlement', pv['seat'])}. It is home to about {fmt_pop(pv['population'])} people across "
               f"{pv['area_km2']:,} km²")
        if pv["cultures"]:
            k, share = pv["cultures"][0]
            out += f", {round(share * 100)}% of them {tok('culture', k, 'adj')}"
        out += "."
        if pv["former_country"] >= 0:
            out += (f" It was once the heart of {tok('country', pv['former_country'])}, absorbed in "
                    f"{tok('event', pv['annexed_event'])}.")
        elif pv["annexed_event"] >= 0 and pv["annexed_year"] and not pv["capital_province"]:
            out += f" Its seat came under its current rulers in {self.year(pv['annexed_year'])} ({tok('event', pv['annexed_event'])})."
        if pv["capital_province"]:
            out += " It contains the national capital."
        elif pv["frontier"]:
            out += " It lies on the frontier."
        return out

    def faction(self, fa: dict) -> str:
        parts = []
        for g in fa["agenda"]:
            goal = g.get("goal")
            if goal == "status_quo":
                parts.append(f"supports the rule of {tok('figure', g['figure'])}" +
                             (f" and {tok('dynasty', g['dynasty'])}" if g.get("dynasty", -1) >= 0 else ""))
            elif goal == "independence":
                parts.append(f"seeks independence for {tok('province', g['province'])}")
            elif goal == "union":
                parts.append(f"wants {tok('province', g['province'])} to join {tok('country', g['country'])}")
            elif goal == "reclaim":
                parts.append(f"demands the return of {listing([tok('settlement', x) for x in g['settlements']])} "
                             f"from {tok('country', g['country'])}")
            elif goal == "faith":
                parts.append(f"champions {tok('religion', g['religion'])}")
            elif goal == "trade":
                parts.append(f"presses for open trade with {tok('country', g['country'])}" if g.get("country", -1) >= 0
                             else "defends the interests of trade")
            elif goal == "war":
                parts.append(f"calls for war against {tok('country', g['country'])}")
            elif goal == "peace":
                parts.append(f"seeks peace with {tok('country', g['country'])}")
            elif goal == "restore":
                parts.append(f"wants to restore {tok('dynasty', g['dynasty']) if g.get('dynasty', -1) >= 0 else 'the old crown'}"
                             f" and the {self.gov_label(g.get('government', 'feudal_monarchy'))}")
            elif goal == "reform":
                parts.append("calls for reform of the state")
            elif goal == "labour":
                parts.append("organises the workers of the factories and mines")
            elif goal == "monopoly":
                parts.append(f"guards the guilds' monopolies in {tok('settlement', g['settlement'])}")
        out = f"{tok('faction', fa['id'])} {listing(parts)}." if parts else ""
        if fa.get("founded"):
            out += f" It took shape around {self.year(fa['founded'])}"
            out += f", after {tok('event', fa['founded_event'])}." if fa.get("founded_event", -1) >= 0 else "."
        if fa.get("leader", -1) >= 0:
            out += f" It is led by {tok('figure', fa['leader'])}."
        out += f" It commands about {fa['influence']}% of political influence."
        return out.strip()

    def religion(self, r) -> str:
        h = self.hist
        nm = self.names.data.get("religions", {}).get(str(r.id), {})
        deities = nm.get("deities", [])
        structure = {"pantheon": "polytheistic", "animist": "animist", "ancestor": "ancestor-venerating",
                     "dualist": "dualist", "philosophical": "philosophical", "monotheist": "monotheistic"}.get(r.structure, r.structure)
        if r.kind == "folk":
            out = f"{tok('religion', r.id)} is the {structure} folk faith of the {listing([tok('culture', c) for c in r.cultures])}."
        else:
            out = (f"{tok('religion', r.id)} is a {structure} faith founded by {tok('figure', r.founder)} in "
                   f"{tok('settlement', r.holy_city)} in {self.year(r.founded)}.")
            if r.parent >= 0:
                out += f" It split from {tok('religion', r.parent)}."
        if deities:
            chief = deities[0]
            rank = {"principle": "its central principle", "spirit": "a revered spirit"}.get(chief["rank"], "its foremost deity")
            out += f" {chief['name']}, associated with {chief['domain']}, is {rank}"
            if len(deities) > 1:
                out += f"; others include {listing([f'{d['name']} ({d['domain']})' for d in deities[1:4]])}"
            out += "."
        if r.sacred_features:
            out += f" Sacred sites include {listing([tok('feature', f) for f in r.sacred_features])}."
        out += f" Practices include {listing(r.practices)}."
        followers = [c.id for c in h.countries if c.ended is None and c.religions and c.religions[-1][0] == r.id]
        if followers:
            out += f" It is the state religion of {listing([tok('country', x) for x in followers])}."
        return out

    def figure(self, f) -> str:
        h = self.hist
        span = f"({self.year(f.born)} – {self.year(f.died) if f.died is not None else 'living'})"
        reigns = [(c.id, r) for c in h.countries for r in c.rulers if r[0] == f.id]
        out = f"{tok('figure', f.id)} {span}"
        if reigns:
            pid, r = reigns[0]
            title = self.title_of(f.id, pid, r[1])
            end = f"until {self.year(r[2])}" if r[2] is not None else "to the present day"
            out += f" ruled {tok('country', pid)} as {title} from {self.year(r[1])} {end}"
            if f.dynasty >= 0:
                out += f", of {tok('dynasty', f.dynasty)}"
            out += "."
            if r[3] and r[3] not in ("died", ""):
                out += f" The reign ended when the ruler was {r[3]}."
        else:
            roles = [x for x in f.roles if x not in ("heir",)]
            out += f" was a {listing(roles) or 'notable'} of {tok('country', f.polity) if f.polity >= 0 else 'their people'}."
        d = f.deeds
        deeds = []
        if d.get("wars_won"):
            deeds.append(f"won {d['wars_won']} war{'s' if d['wars_won'] > 1 else ''}")
        if d.get("wars_lost"):
            deeds.append(f"lost {d['wars_lost']} war{'s' if d['wars_lost'] > 1 else ''}")
        if d.get("battles_won"):
            deeds.append(f"won {d['battles_won']} battle{'s' if d['battles_won'] > 1 else ''}")
        if d.get("landmarks"):
            deeds.append(f"commissioned {d['landmarks']} great work{'s' if d['landmarks'] > 1 else ''}")
        if d.get("reforms"):
            deeds.append("carried out reforms")
        if deeds:
            out += f" Over a lifetime they {listing(deeds)}."
        if f.death_cause and f.death_cause != "natural":
            out += f" Cause of death: {f.death_cause}."
        return out

    def feature(self, f) -> str:
        nm = self.names.data.get("features", {}).get(str(f.id), {})
        namer = nm.get("named_by")
        gloss = " ".join(nm.get("glosses", []))
        named = f" Its name was given by the {tok('culture', namer)} ('{gloss}')." if namer is not None else ""
        if f.kind == "river":
            dest = {"sea": "the sea", "lake": "a lake"}.get(f.data.get("outlet_kind"), "a larger river")
            if f.data.get("parent", -1) >= 0:
                dest = tok("feature", f.data["parent"])
            return f"{tok('feature', f.id)} runs about {f.data.get('length_km', 0):,} km to {dest}.{named}"
        if f.kind == "mountain_range":
            return f"{tok('feature', f.id)} rise to about {round(f.data.get('peak_m', 0)):,} m.{named}"
        if f.kind in ("lake", "salt_flat", "sea", "ocean", "gulf", "continent", "island"):
            return f"{tok('feature', f.id)} covers roughly {round(f.data.get('area_km2', 0)):,} km².{named}"
        return named.strip()

    def tension(self, t) -> str:
        k = t["type"]
        c = t.get("countries", [])
        if k == "active_war":
            return f"{tok('event', t['event'])} has been raging since {self.year(t['since'])}."
        if k == "irredentism":
            return (f"{tok('country', c[0])} still claims {listing([tok('settlement', s) for s in t['settlements'][:3]])} "
                    f"from {tok('country', c[1])}, lost in {tok('event', t['events'][0]) if t['events'] else 'an old war'}.")
        if k == "ageing_ruler":
            return f"{tok('figure', t['figure'])} of {tok('country', c[0])} is {t['age']} years old; the succession is approaching."
        if k == "regency":
            return f"{tok('country', c[0])} is ruled by a child, {tok('figure', t['figure'])}, aged {t['age']}; regents hold real power."
        if k == "separatism":
            return (f"{round(t['share'] * 100)}% of {tok('country', c[0])} is {tok('culture', t['culture'], 'adj')}, "
                    f"concentrated in lands such as {listing([tok('settlement', s) for s in t['settlements'][:2]])} taken in living memory of the chronicles.")
        if k == "religious_divide":
            return f"{round(t['share'] * 100)}% of {tok('country', c[0])} follows {tok('religion', t['religion'])} rather than the state faith."
        if k == "aftermath":
            return f"{tok('country', c[0])} is still unsettled after {listing([tok('event', e) for e in t['events']])}."
        if k == "crisis":
            return f"{tok('country', c[0])} is reeling from {listing([tok('event', e) for e in t['events']])}."
        if k == "rising_power":
            return f"{tok('country', c[0])}'s cities have grown by {round(t['growth'] * 100)}% in the last century."
        return ""

    def relation(self, r) -> str:
        a, b = tok("country", r["a"]), tok("country", r["b"])
        out = f"Relations between {a} and {b} are {STANCE_WORDS[r['stance']]}"
        pos = [x for x in r["reasons"] if x["weight"] > 0][:2]
        neg = [x for x in r["reasons"] if x["weight"] < 0][:2]
        def phr(x):
            base = FACTOR_TEXT.get(x["factor"], x["factor"].replace("_", " "))
            if x.get("events"):
                base += f" ({tok('event', x['events'][-1])})"
            return base
        if neg and pos:
            out += f": {listing([phr(x) for x in neg])} weigh against {listing([phr(x) for x in pos])}."
        elif neg:
            out += f", soured by {listing([phr(x) for x in neg])}."
        elif pos:
            out += f", built on {listing([phr(x) for x in pos])}."
        else:
            out += "."
        return out


def generate_narrative(cfg: WorldConfig, geo: Geography, cul: Cultures, hist: History, pres: Present,
                       names: Names, wl=None, soc=None, cit=None, her=None, mil=None) -> Narrative:
    w = _Writer(cfg, geo, cul, hist, pres, names)
    data: dict[str, dict] = {"events": {}, "countries": {}, "settlements": {}, "cultures": {}, "religions": {},
                             "figures": {}, "features": {}, "tensions": [], "relations": []}
    for ev in hist.events:
        data["events"][str(ev.id)] = {"title": w.event_title(ev), "summary": w.event_summary(ev)}
    for c in hist.countries:
        data["countries"][str(c.id)] = w.country(c)
    for s in hist.settlements:
        data["settlements"][str(s.id)] = w.settlement(s)
    for c in (hist.cultures or cul.cultures):
        data["cultures"][str(c.id)] = {"description": w.culture(c)}
    for r in hist.religions:
        data["religions"][str(r.id)] = {"description": w.religion(r)}
    for f in hist.figures:
        data["figures"][str(f.id)] = {"description": w.figure(f)}
    for f in geo.features:
        data["features"][str(f.id)] = {"description": w.feature(f)}
    data["tensions"] = [w.tension(t) for t in pres.tensions]
    data["relations"] = [w.relation(r) for r in pres.relations]
    data["provinces"] = {str(pv["id"]): {"description": w.province(pv)} for pv in pres.provinces}
    data["factions"] = {str(fa["id"]): {"description": w.faction(fa)} for fa in pres.factions}
    if wl is not None:
        data["species"] = {str(sp["id"]): species_text(sp, w) for sp in wl.species}
    if soc is not None:
        from .society_text import society_text
        data.update(society_text(soc, w, names))
    if her is not None:
        from .heritage_text import heritage_text
        data["heritage"] = heritage_text(her, w, names)
    if cit is not None:
        from .city_text import city_text
        data["cities"] = city_text(cit, w, names, soc)
    if mil is not None and mil.countries:
        from .military_text import military_text
        data["military"] = military_text(mil, w, names)
    return Narrative(data=data)


SIZE_WORD = {"tiny": "tiny", "small": "small", "medium": "medium-sized", "large": "large", "huge": "huge"}
CLASS_WORD = {"mammal": "mammal", "bird": "bird", "reptile": "reptile", "amphibian": "amphibian", "fish": "fish",
              "insect": "insect", "arachnid": "arachnid", "crustacean": "crustacean", "mollusc": "mollusc",
              "cnidarian": "reef-building animal", "worm": "worm", "dragon": "dragon", "beast": "beast",
              "serpent": "serpent", "spirit": "creature", "hexapod": "six-legged animal", "aerostat": "floating animal",
              "radiate": "radial animal", "swimmer": "swimmer"}
ROLE_PHRASE = {"apex predator": "It is the top predator of its range", "predator": "It is a hunter",
               "grazer": "It grazes", "browser": "It browses", "omnivore": "It eats almost anything",
               "insectivore": "It feeds on small invertebrates", "scavenger": "It lives by scavenging",
               "filter feeder": "It feeds by straining the water", "pollinator": "It is an important pollinator",
               "frugivore": "It lives on fruit", "decomposer": "It breaks down dead matter", "parasite": "It is a parasite",
               "herbivore": "It feeds on plants", "unknown": "What it lives on is disputed"}
MASS_NOUNS = {"rice", "wheat", "barley", "millet", "flax", "cotton", "sugar cane", "tobacco", "cacao", "cattle", "sheep"}
ACTIVE_PHRASE = {"diurnal": "", "crepuscular": "active at dawn and dusk", "nocturnal": "active by night",
                 "day and night": "active by day and night", "dusk": "active at dusk"}
CAUSE = {"hunted": "hunted out for its {use}", "harvested": "cut and gathered until none were left",
         "habitat": "its last haunts cleared for fields and pasture", "persecuted": "killed off as a danger to herds and people",
         "collapse": "lost in the upheaval of the Collapse", "introduced": "wiped out by rats and other animals brought by settlers"}


def species_text(sp: dict, w) -> dict:
    """Field-guide prose for a species: what it is and where it lives, then its place in the world's story."""
    from .wildlife_data import HABITAT_LABEL
    hist = w.hist
    name = w.names.get("species", sp["id"]) or "This species"
    from .wildlife import likeness_of
    like = likeness_of(sp)
    r = Rng(derive_seed(w.cfg.stage_seed("narrative"), "species", sp["id"]))
    pick = r.choice
    prose = {"coast": "coastal lands", "polar": "polar ice"}
    where = listing([prose.get(h) or HABITAT_LABEL.get(h, h) for h in sp["habitats"][:3]]) or "the settled lands"
    wild = sp["kind"] not in ("domestic", "cultivated", "introduced")
    land_name = tok("feature", sp["landmass"]) if sp["landmass"] >= 0 and wild else ""
    land = f" of {land_name}" if land_name else ""
    kin = (sp.get("kin") or "").lower()
    if sp["kingdom"] == "animal":
        size = SIZE_WORD.get(sp.get("size", {}).get("class", "small"), "")
        cls = CLASS_WORD.get(sp["cls"], sp["cls"])
        if like and sp["kind"] in ("domestic", "feral", "introduced"):
            tame = {"domestic": "domestic", "feral": "feral", "introduced": "introduced"}[sp["kind"]]
            openings = [
                f"The {name} is the {tame} {like} of these lands, {article(size)} {size} {cls} of {where}.",
                (f"{tame.capitalize()} {like}" if like in MASS_NOUNS else f"{article(tame).capitalize()} {tame} {like}")
                + f", the {name} is kept across {where}.",
                f"Across {where}, people keep the {name} as their {like}: {article(size)} {size} {cls} bred over long generations.",
            ]
        elif like:
            openings = [
                f"The {name} is {article(like)} {like} of {where}{land}.",
                f"{article(size).capitalize()} {size} {like} of {where}{land}, the {name} is one of the {kin} of this world.",
                f"Found in {where}{land}, the {name} is {article(size)} {size} {like}.",
                f"The {name} belongs to the {kin}: {article(like)} {like} of {where}{land}.",
                f"Much like {article(like)} {like}, the {name} is {article(size)} {size} {cls} of {where}{land}.",
                f"Travellers in the {where.split(',')[0].split(' and ')[0]}{land} know the {name}, {article(like)} {like}.",
            ]
        else:
            openings = [
                f"The {name} is {article(size)} {size} {cls} of {where}{land}.",
                f"{article(size).capitalize()} {size} {cls} of {where}{land}, the {name} has no counterpart on old Earth.",
                f"Found in {where}{land}, the {name} is {article(size)} {size} {cls}.",
            ]
        summary = pick(openings)
        if sp.get("looks"):
            looks = listing(sp["looks"][:2])
            phrasings = [f"It is known by {looks}.", f"Look for {looks}.", f"It is easily told by {looks}.", f"Its marks are {looks}."]
            if wild:
                phrasings.append(f"Those who have seen it speak of {looks}.")
            summary += " " + pick(phrasings)
        diet = sp.get("diet") or ""
        if sp["role"] == "unknown":
            summary += " No one knows what it lives on." if diet.startswith("unknown") else f" It is said to live on {diet}."
        elif diet:
            role = ROLE_PHRASE.get(sp["role"], "It feeds")
            summary += f" {role}, {pick(['taking', 'living on', 'feeding on'])} {diet}."
        social, act = sp.get("social"), ACTIVE_PHRASE.get(sp.get("activity", ""), "")
        if social and social != "solitary":
            summary += f" {pick(['It lives in', 'It gathers in', 'It keeps to'])} {social}" + (f", {act}." if act else ".")
        elif social == "solitary":
            summary += " " + pick(["It lives alone outside the breeding season", "It keeps to itself except when breeding",
                                   "It is a solitary creature"]) + (f", {act}." if act else ".")
    else:
        form = sp.get("form", "plant")
        if like and sp["kind"] in ("cultivated", "introduced"):
            np_ = f"a {like} crop" if like in MASS_NOUNS else f"{article(like)} {like}"
            openings = [
                f"The {name} is {np_} grown across {where}.",
                f"Farmers raise the {name}, {np_}, in fields across {where}.",
                f"{np_[0].upper() + np_[1:]} long tended by people, the {name} is {article(form)} {form} of {where}.",
            ]
        elif like:
            openings = [
                f"The {name} is {article(like)} {like} of {where}{land}.",
                f"{article(like).capitalize()} {like} of {where}{land}, the {name} is one of the {kin} of this world.",
                f"Found in {where}{land}, the {name} is {article(form)} {form} much like {article(like)} {like}.",
                f"The {name} belongs to the {kin}: {article(like)} {like} of {where}{land}.",
                f"In the {where.split(',')[0].split(' and ')[0]}{land} grows the {name}, {article(like)} {like}.",
            ]
        else:
            openings = [
                f"The {name} is {article(form)} {form} of {where}{land}.",
                f"Found in {where}{land}, the {name} is {article(form)} {form} with no counterpart on old Earth.",
            ]
        summary = pick(openings)
        bits = []
        if sp.get("leaf"):
            bits.append(sp["leaf"][0].upper() + sp["leaf"][1:])
        fl = sp.get("flowers") or ""
        if fl and not fl.startswith("none"):
            bits.append(f"{fl} flowers in {sp.get('season', 'summer')}" if " " not in fl else f"{fl} in {sp.get('season', 'summer')}")
        elif fl.startswith("none"):
            bits.append("it bears no flowers" if fl == "none" else fl.replace("none; ", ""))
        if sp.get("fruit"):
            bits.append(sp["fruit"])
        if bits:
            summary += " " + "; ".join(bits) + "."
    if sp.get("magic"):
        summary += f" {sp['magic'][0].upper() + sp['magic'][1:]}."
    if sp.get("mutation"):
        summary += f" Since the Collapse many are born {sp['mutation']}."

    lore: list[str] = []
    dom = sp.get("domestication")
    if dom:
        verb = "planted" if sp["kingdom"] != "animal" else "tamed"
        if dom.get("landfall", -1) >= 0:
            lore.append(f"It was brought to this world by the colonists at {tok('event', dom['landfall'])}.")
        else:
            when = f" around {w.year(dom['year'])}" if dom.get("year") else " before records began"
            lore.append(f"The {tok('culture', dom['culture'])} first {verb} it{when}.")
        if sp.get("ancestor") is not None:
            lore.append(f"It descends from the wild {tok('species', sp['ancestor'])}.")
    for d in sp.get("descendants", []):
        lore.append(f"It is the wild ancestor of the domestic {tok('species', d)}.")
    for sa in sp.get("sacred", []):
        r = hist.religions[sa["religion"]]
        domain = r.deities[sa["deity"]]["domain"] if sa["deity"] < len(r.deities) else "sacred things"
        deities = w.names.get("religions", r.id, "deities") or []
        dname = deities[sa["deity"]].get("name", "") if sa["deity"] < len(deities) and isinstance(deities[sa["deity"]], dict) else ""
        lore.append(f"It is sacred to {tok('religion', r.id)}" + (f" as the creature of {dname}, keeper of the {domain}" if dname else "") + ".")
    if sp.get("national_of"):
        kind = "animal" if sp["kingdom"] == "animal" else "plant"
        lore.append(f"It is the national {kind} of {listing([tok('country', c) for c in sp['national_of']])}.")
    if sp.get("named_places"):
        towns = sp["named_places"][:4]
        verb = "takes its name" if len(towns) == 1 else "take their names"
        lore.append(f"{listing([tok('settlement', t) for t in towns])} {verb} from it.")
    if sp.get("described"):
        d = sp["described"]
        lore.append(f"It was first described by {tok('figure', d['figure'])} in {tok('event', d['event'])}.")
    for e in sp.get("incursions", [])[:3]:
        lore.append(f"It was blamed for {tok('event', e)}.")
    if sp.get("famines"):
        lore.append(f"Swarms of it went before {listing([tok('event', e) for e in sp['famines'][:3]])}.")
    if sp.get("plagues"):
        lore.append(f"Its fleas were blamed for spreading {listing([tok('event', e) for e in sp['plagues'][:2]])}.")
    for intro in sp.get("introduced", []):
        lore.append(f"Settlers of {tok('settlement', intro['settlement'])} carried it to {tok('feature', intro['landmass'])} "
                    f"around {w.year(intro['year'])}.")
    ex = sp.get("extinct")
    if ex:
        cause = CAUSE.get(ex.get("cause"), "for reasons no one recorded").format(use=ex.get("use", "meat"))
        near = f" near {tok('settlement', ex['settlement'])}" if ex.get("settlement", -1) >= 0 else ""
        who = (f" under {tok('country', ex['country'])}" if ex.get("country", -1) >= 0
               and ex.get("cause") in ("hunted", "habitat", "persecuted", "harvested") else "")
        lore.append(f"It was last seen{near} around {w.year(ex['year'])}, {cause}{who}.")
    if sp.get("protected_in"):
        lore.append(f"It is protected by law in {listing([tok('country', c) for c in sp['protected_in']])}.")
    return {"summary": summary, "lore": " ".join(lore)}
