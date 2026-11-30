"""Phase 2 history processes, run inside the main historical loop.

* Cultural drift: long-separated branches of a people become daughter cultures.
* Notable people: scholars, artists, merchants, philosophers, mystics, physicians and
  inventors with structured works; architects, explorers and inventors are attached to
  the landmarks, overseas colonies and industrialisation events they belong to.
* Economic history: crises (caused by war, plague or overreach), resource discoveries,
  golden ages, and a world price index whose shocks are all traceable to events.

Every function takes the running :class:`HistoryEngine` and only uses its public
state, so the core engine stays readable.
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

from ..culture.cultures import _environment, _materials, _staples, _traditions, _traits
from ..culture.inspirations import get_inspiration
from ..model import Culture, ref

if TYPE_CHECKING:  # pragma: no cover
    from .engine import HistoryEngine

LEARNING = {"university", "academy", "observatory", "research_station", "mage_tower"}
PRECIOUS = ("gold", "silver", "gems", "aether_crystals", "moonsilver", "exotic_crystals")
ENERGY = ("coal", "oil", "uranium", "aether_gas", "helium_ice")
PRICE_GOODS = ("grain", "iron", "luxuries", "precious", "overall")


def init(e: "HistoryEngine") -> None:
    e.base_culture_count = len(e.cultures)
    e.daughter_keys = set()
    e.boom = {}                 # settlement id -> carrying-capacity multiplier
    e.discovered = set()        # settlement ids whose deposits have been "discovered"
    e.war_load = {}             # polity -> decaying count of recent war years
    e.econ_scan = 0             # events already scanned for price shocks
    e.price_shocks = []         # (year, good, size, persistent fraction, event id)
    e.invented = {}             # invention -> year it was first built (each is invented once)


def _recent(e: "HistoryEngine", ps, year: int, window: int) -> list:
    """(year, event) pairs from a polity's destabilising events within `window` years (newest last)."""
    out = []
    for y, eid in reversed(ps.recent):
        if year - y > window:
            break
        out.append((y, e.events[eid]))
    return out[::-1]


# ======================================================================= cultures
def cultural_drift(e: "HistoryEngine", year: int) -> None:
    if len(e.cultures) - e.base_culture_count >= max(2, e.base_culture_count // 2 + 1):
        return
    rng = e.rng
    geo = e.geo
    pts, sp = geo.mesh.points, geo.mesh.spacing
    for cul in list(e.cultures):
        hearth_lm = int(geo.landmass[cul.hearth])
        groups: dict[int, list] = {}
        for s in e.settlements:
            if s.ruined is None and s.culture == cul.id:
                groups.setdefault(int(geo.landmass[s.cell]), []).append(s)
        for lm, members in sorted(groups.items()):
            key = ("landmass", cul.id, lm)
            if lm == hearth_lm or len(members) < 3 or key in e.daughter_keys:
                continue
            oldest = min(members, key=lambda s: s.founded)
            if year - oldest.founded < 180 or rng.random() > 0.3:
                continue
            _emerge(e, cul, members, year, [oldest.founding_event], "overseas", key)
            return
    hearth_owner = {}
    for s in e.settlements:
        hearth_owner[s.cell] = e.owner[s.id]
    for pid in e.alive_ids():
        ps = e.ps[pid]
        c = e.countries[pid]
        cul = e.cultures[ps.culture]
        key = ("polity", pid)
        if year - c.founded < 300 or key in e.daughter_keys or not ps.settlements:
            continue
        cap = e.settlements[ps.capital]
        if math.dist(pts[cap.cell], pts[cul.hearth]) < sp * 11 or hearth_owner.get(cul.hearth) == pid:
            continue
        if rng.random() > 0.08:
            continue
        members = [e.settlements[s] for s in sorted(ps.settlements) if e.settlements[s].culture == cul.id]
        if len(members) < 3:
            continue
        _emerge(e, cul, members, year, [c.origin_event], "separation", key, polity=pid)
        return


def cultural_fusion(e: "HistoryEngine", year: int) -> None:
    """New peoples born of long contact: a people ruled for generations by another state's people blend into a third,
    and colonists who live among natives become a creole people. Each fusion speaks a language that borrows from both."""
    fusions = sum(1 for c in e.cultures if c.secondary >= 0)
    if fusions >= max(1, e.base_culture_count // 3) or len(e.cultures) - e.base_culture_count >= e.base_culture_count:
        return
    r = e.rng.child("fusion", year)
    cands = []
    # under foreign rule: at least three towns of one people held by a state of another for 150 years or more
    for pid in e.alive_ids():
        ps = e.ps[pid]
        groups: dict[int, list] = {}
        for sid in sorted(ps.settlements):
            s = e.settlements[sid]
            if s.ruined is None and s.culture != ps.culture and year - s.owners[-1][1] >= 150:
                groups.setdefault(s.culture, []).append(s)
        for local, members in sorted(groups.items()):
            key = ("fusion", local, ps.culture)
            if len(members) >= 3 and key not in e.daughter_keys:
                cands.append((0.12, "fusion", e.cultures[local], e.cultures[ps.culture], members, key, pid))
    # creoles: colonists' towns overseas, next to the natives' towns, for 120 years or more
    by_land: dict[tuple, list] = {}
    for s in e.settlements:
        if s.ruined is None and s.founding_reason in ("overseas_colony", "overseas_settlement") and year - s.founded >= 120:
            by_land.setdefault((s.culture, int(e.geo.landmass[s.cell])), []).append(s)
    for (colonist, lm), members in sorted(by_land.items()):
        natives = {e.settlements[o].culture for s in members for o in e.adj.get(s.id, {})
                   if e.settlements[o].ruined is None and e.settlements[o].culture != colonist
                   and e.settlements[o].founding_reason not in ("overseas_colony", "overseas_settlement")}
        if not natives or len(members) < 3:
            continue
        native = min(natives)
        key = ("creole", colonist, native, lm)
        if key not in e.daughter_keys:
            cands.append((0.18, "creole", e.cultures[colonist], e.cultures[native], members, key, -1))
    for p, reason, parent, other, members, key, pid in cands:
        if r.random() < p:
            _fuse(e, parent, other, members, year, reason, key, pid)
            return


def _fuse(e: "HistoryEngine", parent: Culture, other: Culture, members: list, year: int, reason: str, key, polity: int) -> None:
    r = e.rng.child("fuse", year, parent.id, other.id)
    seat = max(members, key=lambda s: s.population)
    env = _environment(e.geo, e.res, seat.cell)
    traits = r.sample(parent.traits, min(2, len(parent.traits)))
    traits += [t for t in other.traits if t not in traits][:1]
    a, b = parent.inspirations[0][0], other.inspirations[0][0]
    inspirations = [[a, 0.6], [b, 0.4]] if a != b else [list(x) for x in parent.inspirations]
    arch = parent.architecture[:2] + [x for x in other.architecture if x not in parent.architecture][:1]
    known = {t["text"] for t in parent.traditions}
    traditions = parent.traditions[:2] + [t for t in other.traditions if t["text"] not in known][:1]
    staples = list(dict.fromkeys(parent.staples[:2] + other.staples[:2]))[:4]
    religions = sorted({s.religion for s in members})
    religion = max(religions, key=lambda rl: sum(1 for s in members if s.religion == rl))
    cid = len(e.cultures)
    culture = Culture(id=cid, hearth=seat.cell, landmass=int(e.geo.landmass[seat.cell]), inspirations=inspirations,
                      traits=traits, architecture=arch, materials=_materials(env), traditions=traditions, staples=staples,
                      religion=religion, proto=parent.proto, environment=env, parent=parent.id, founded=year,
                      secondary=other.id)
    parts = [ref("culture", cid, "new people"), ref("culture", parent.id, "parent people"), ref("culture", other.id, "parent people")]
    if polity >= 0:
        parts.append(ref("country", polity, "rulers"))
    causes = sorted({s.owners[-1][2] for s in members if s.owners[-1][2] >= 0})[:2]
    if not causes and seat.founding_event >= 0:
        causes = [seat.founding_event]
    ev = e.event("culture_emerged", year, participants=parts, location=ref("settlement", seat.id), causes=causes,
                 importance=3, data={"reason": reason, "settlements": [s.id for s in members], "culture": cid,
                                     "parent": parent.id, "secondary": other.id})
    culture.origin_event = ev.id
    e.cultures.append(culture)
    for s in members:
        s.culture = cid
    rel = e.religions[religion]
    if cid not in rel.cultures:
        rel.cultures.append(cid)
    e.daughter_keys.add(key)


def _emerge(e: "HistoryEngine", parent: Culture, members: list, year: int, causes, reason: str, key, polity: int = -1):
    rng = e.rng
    seat = max(members, key=lambda s: s.population)
    env = _environment(e.geo, e.res, seat.cell)
    island = any(f.kind == "island" and f.id == int(e.geo.landmass[seat.cell]) for f in e.geo.features)
    kept = rng.sample(parent.traits, min(2, len(parent.traits)))
    fresh = [t for t in _traits(env, island, rng) if t not in kept]
    traits = kept + fresh[:1]
    inspirations = [list(x) for x in parent.inspirations]
    neighbours = {e.settlements[o].culture for s in members for o in e.adj.get(s.id, {})} - {parent.id}
    if neighbours and rng.random() < 0.4:
        other = e.cultures[min(neighbours)].inspirations[0][0]
        if other not in [i[0] for i in inspirations]:
            inspirations = [[inspirations[0][0], 0.7], [other, 0.3]]
    insp = get_inspiration(inspirations[0][0])
    arch = parent.architecture[:2] + [m for m in insp.architecture if m not in parent.architecture][:1]
    known = {t["text"] for t in parent.traditions}
    traditions = parent.traditions[:2] + [t for t in _traditions(env, traits, insp, rng) if t["text"] not in known][:1]
    cid = len(e.cultures)
    culture = Culture(id=cid, hearth=seat.cell, landmass=int(e.geo.landmass[seat.cell]), inspirations=inspirations,
                      traits=traits, architecture=arch, materials=_materials(env), traditions=traditions,
                      staples=_staples(env), religion=parent.religion, proto=parent.proto, environment=env,
                      parent=parent.id, founded=year)
    parts = [ref("culture", cid, "new people"), ref("culture", parent.id, "parent people")]
    if polity >= 0:
        parts.append(ref("country", polity, ""))
    ev = e.event("culture_emerged", year, participants=parts, location=ref("settlement", seat.id), causes=causes,
                 importance=3, data={"reason": reason, "settlements": [s.id for s in members], "culture": cid,
                                     "parent": parent.id})
    culture.origin_event = ev.id
    e.cultures.append(culture)
    for s in members:
        s.culture = cid
    switched = {polity} if polity >= 0 else {p for p in e.alive_ids() if e.ps[p].capital in {s.id for s in members}
                                              and e.ps[p].culture == parent.id}
    for p in sorted(switched):
        e.ps[p].culture = cid
        e.countries[p].culture = cid
        ev.consequences.append({"type": "culture_changed", "country": p, "culture": cid})
    rel = e.religions[parent.religion]
    if cid not in rel.cultures:
        rel.cultures.append(cid)
    e.daughter_keys.add(key)


# ================================================================ notable people
WORKS = {
    "scholar": (["treatise", "encyclopedia", "atlas", "chronicle", "grammar"],
                ["the stars", "the tides", "numbers", "the body", "law", "plants", "metals", "the calendar", "the winds"]),
    "artist": (["epic poem", "fresco cycle", "hymn cycle", "sculpture", "tapestry", "song cycle"],
               ["the sea", "the seasons", "the founding", "the ruler", "the last war"]),
    "merchant": (["trading house"], [""]),
    "philosopher": (["teaching"], ["virtue", "harmony", "justice", "the good life", "the nature of the soul", "duty"]),
    "mystic": (["visions"], ["the faith"]),
    "physician": (["treatise on plague"], ["the plague"]),
    "inventor": (["invention"], []),
}
INVENTIONS = {
    "ancient": ["a water clock", "an arched aqueduct"], "medieval": ["a windmill", "a mechanical clock", "a printing press"],
    "early_modern": ["a telescope", "a printing press", "a pendulum clock"],
    "industrial": ["a steam engine", "a power loom", "an electric telegraph", "a steel furnace"],
    "modern": ["a radio transmitter", "a vaccine", "a jet engine", "a computing machine"],
    "future": ["a fusion lattice", "a gravity sail", "a neural interface"],
    "post_collapse": ["a scrap-iron turbine", "a water still"],
}


def notables(e: "HistoryEngine", year: int) -> None:
    rng = e.rng
    era = e.era(year)
    for pid in e.alive_ids():
        ps = e.ps[pid]
        if not ps.settlements or rng.random() > 0.0045 * (0.5 + e.detail):
            continue
        cities = sorted(ps.settlements, key=lambda s: -e.settlements[s].population)[:5]
        city = e.settlements[rng.weighted(cities, [e.settlements[s].population + 1 for s in cities])]
        traits = e.cultures[city.culture].traits
        learning = any(e.landmarks[l].type in LEARNING for l in city.landmarks)
        recent = _recent(e, ps, year, 10)
        plague = next((ev for _, ev in recent if ev.type == "plague"), None)
        weights = {
            "scholar": 1.0 + 2 * ("scholarly" in traits) + 2 * learning,
            "artist": 1.0 + 2 * ("artisanal" in traits),
            "merchant": 0.6 + 2 * ("mercantile" in traits) + 1.5 * ("harbour" in city.factors),
            "philosopher": 0.6 + ("scholarly" in traits) + ("pious" in traits),
            "mystic": 0.4 + 2 * ("pious" in traits),
            "physician": 2.5 if plague else 0.15,
            "inventor": 2.5 if era.tech in ("industrial", "modern", "future", "early_modern") else 0.2,
        }
        options = [i for i in INVENTIONS.get(era.tech, INVENTIONS["medieval"]) if i not in e.invented]
        if not options:
            weights["inventor"] = 0.0
        role = rng.weighted(list(weights), list(weights.values()))
        kinds, subjects = WORKS[role]
        kind = rng.choice(kinds)
        data: dict = {"role": role, "work": kind}
        causes: list[int] = []
        if role == "inventor":
            data["subject"] = rng.choice(options)
            e.invented[data["subject"]] = year
        elif role == "physician" and plague:
            data["plague"] = plague.id
            causes.append(plague.id)
        elif role == "mystic":
            data["religion"] = ps.religion
        elif role == "merchant":
            data["house"] = rng.sample(["gold", "silver", "ship", "salt", "star", "oak", "river", "coin"], 2)
            pacts = [v["event"] for k, v in e.pacts.items() if pid in k]
            causes += pacts[-1:]
        elif kind in ("atlas", "chronicle"):
            data["country"] = pid
        else:
            subject = rng.choice(subjects)
            if subject == "the founding":
                data["country"] = pid
            elif subject == "the ruler":
                data["figure"] = ps.ruler
            elif subject == "the last war":
                last = next((ev.id for ev in reversed(e.events[-300:]) if ev.type == "war"
                             and any(p["kind"] == "country" and p["id"] == pid for p in ev.participants)), None)
                if last is None:
                    subject = "the sea"
                else:
                    data["war"] = last
                    causes.append(last)
            data["subject"] = subject
        if learning and role in ("scholar", "philosopher"):
            lm = next(e.landmarks[l] for l in city.landmarks if e.landmarks[l].type in LEARNING)
            data["institution"] = lm.id
            causes.append(lm.event)
        f = e.new_figure(year - rng.randint(28, 52), city.culture, pid, [role], year)
        f.attrs["city"] = city.id
        f.deeds["works"] = f.deeds.get("works", 0) + 1
        parts = [ref("figure", f.id, role), ref("country", pid, "home"), ref("settlement", city.id, "city")]
        if rng.random() < 0.5:
            parts.append(ref("figure", ps.ruler, "patron"))
        ev = e.event("work", year, participants=parts, location=ref("settlement", city.id), causes=causes,
                     importance=2 if (learning or role == "inventor") else 1, data=data)
        f.attrs["work_event"] = ev.id


def attach_architect(e: "HistoryEngine", ev, lm, pid: int, year: int) -> None:
    if e.rng.random() > (0.65 if ev.importance >= 2 else 0.3):
        return
    culture = e.settlements[lm.settlement].culture
    f = e.new_figure(year - e.rng.randint(30, 55), culture, pid, ["architect"], year)
    f.deeds["landmarks_designed"] = 1
    lm.architect = f.id
    ev.participants.append(ref("figure", f.id, "architect"))


def attach_explorer(e: "HistoryEngine", ev, s, polity: int, year: int) -> None:
    culture = s.culture
    f = e.new_figure(year - e.rng.randint(25, 45), culture, polity, ["explorer"], year)
    f.deeds["colonies_founded"] = 1
    s.founder_figure = f.id
    ev.participants = [p for p in ev.participants if p.get("role") != "patron"]
    ev.participants.append(ref("figure", f.id, "explorer"))


def attach_inventor(e: "HistoryEngine", ev, pid: int, year: int) -> None:
    era = e.era(year)
    culture = e.ps[pid].culture
    pool = INVENTIONS.get(era.tech, INVENTIONS["industrial"])
    fresh = [i for i in pool if i not in e.invented]
    # the first state to build a machine gets an inventor; later ones import it through an engineer
    role = "inventor" if fresh else "engineer"
    invention = e.rng.choice(fresh or pool)
    if fresh:
        e.invented[invention] = year
    f = e.new_figure(year - e.rng.randint(30, 50), culture, pid, [role], year)
    f.deeds["works"] = 1
    ev.participants.append(ref("figure", f.id, role))
    ev.data["invention"] = invention
    ev.data["inventor"] = f.id
    ev.data["introduced"] = not fresh


# ================================================================ economic history
def economy(e: "HistoryEngine", year: int) -> None:
    rng = e.rng
    era = e.era(year)
    for pid in e.alive_ids():
        ps = e.ps[pid]
        if not ps.settlements:
            continue
        load = e.war_load.get(pid, 0.0) * 0.93 + (1.0 if e.in_war(pid) else 0.0)
        e.war_load[pid] = load
        recent = _recent(e, ps, year, 12)
        plague = next((ev for y, ev in recent if ev.type == "plague"), None)
        mercantile = "mercantile" in e.cultures[ps.culture].traits
        late = era.tech not in ("ancient", "medieval", "post_collapse")
        p = 0.0006 + 0.004 * max(0.0, load - 4.0) + (0.004 if plague else 0.0) + (0.0012 if mercantile and late else 0.0)
        if rng.random() < p:
            if load > 4:
                kind = "bankruptcy" if late else "debasement"
                causes = [w.event.id for w in e.wars if pid in w.sides[0] or pid in w.sides[1]][:1]
                if not causes:
                    causes = [ev.id for y, ev in recent if ev.type in ("treaty", "war")][-1:]
            elif plague:
                kind, causes = "labour_shortage", [plague.id]
            else:
                kind, causes = ("banking_collapse" if late else "trade_collapse"), []
            ev = e.event("economic_crisis", year, participants=[ref("country", pid, "afflicted"), ref("figure", ps.ruler, "ruler")],
                         location=ref("settlement", ps.capital), causes=causes, importance=2, data={"kind": kind})
            for sid in ps.settlements:
                e.settlements[sid].population *= 1 - rng.uniform(0.01, 0.04)
            ps.instability = min(1.0, ps.instability + 0.2)
            ps.recent.append((year, ev.id))
            e.war_load[pid] = load * 0.5
            continue
        pacts = sum(1 for k in e.pacts if pid in k)
        if pacts >= 2 and ps.instability < 0.2 and not e.in_war(pid) and rng.random() < 0.0015:
            cap = ps.capital
            ev = e.event("golden_age", year, end_year=min(e.T, year + rng.randint(25, 60)),
                         participants=[ref("country", pid, "prosperous"), ref("figure", ps.ruler, "ruler")],
                         location=ref("settlement", cap), importance=2,
                         causes=[v["event"] for k, v in e.pacts.items() if pid in k][-2:], data={"pacts": pacts})
            e.boom[cap] = max(e.boom.get(cap, 1.0), 1.25)
    # resource discoveries (world-wide, rare)
    if rng.random() < 0.004 * (0.6 + e.cfg.economic_complexity):
        wanted = PRECIOUS + (ENERGY if era.tech in ("industrial", "modern", "future") else ())
        cands = []
        for s in e.settlements:
            if s.ruined is not None or s.id in e.discovered or e.owner[s.id] < 0:
                continue
            cells = [s.cell] + list(e.geo.mesh.neighbors[s.cell])
            found = [r for c in cells for r in e.res.cell_resources.get(int(c), []) if r in wanted]
            if found:
                cands.append((s, found[0]))
        if cands:
            s, res = rng.choice(cands)
            pid = e.owner[s.id]
            ev = e.event("discovery", year, participants=[ref("settlement", s.id, "site"), ref("country", pid, "")],
                         location=ref("settlement", s.id), importance=3 if res in PRECIOUS else 2,
                         data={"resource": res})
            e.discovered.add(s.id)
            e.boom[s.id] = max(e.boom.get(s.id, 1.0), 1.7)
            s.population *= 1.15
            ev.consequences.append({"type": "population_change", "settlement": s.id, "change": 0.15})
    _scan_price_shocks(e)


def _scan_price_shocks(e: "HistoryEngine") -> None:
    """Translate new events into price shocks: (year, good, relative size, persistence, event)."""
    for ev in e.events[e.econ_scan:]:
        t, d = ev.type, ev.data
        n_parts = sum(1 for p in ev.participants if p["kind"] == "country")
        if t == "famine":
            e.price_shocks.append((ev.year, "grain", 0.6, 0.0, ev.id))
        elif t == "plague" and len(d.get("settlements", [])) > 4:
            e.price_shocks.append((ev.year, "grain", -0.2, 0.0, ev.id))
            e.price_shocks.append((ev.year, "overall", 0.1, 0.1, ev.id))
        elif t == "war" and (n_parts >= 4 or ev.importance >= 4):
            e.price_shocks.append((ev.year, "iron", 0.35, 0.0, ev.id))
        elif t == "discovery" and d.get("resource") in PRECIOUS:
            e.price_shocks.append((ev.year, "precious", -0.3, 0.5, ev.id))
            e.price_shocks.append((ev.year, "overall", 0.15, 0.6, ev.id))
        elif t == "economic_crisis":
            size = {"debasement": 0.25, "bankruptcy": 0.15, "banking_collapse": 0.12}.get(d.get("kind"), 0.08)
            e.price_shocks.append((ev.year, "overall", size, 0.4, ev.id))
        elif t == "trade_pact":
            e.price_shocks.append((ev.year, "luxuries", -0.04, 1.0, ev.id))
        elif t == "industrialisation" and d.get("first"):
            e.price_shocks.append((ev.year, "iron", -0.45, 1.0, ev.id))
        elif t == "collapse":
            for g in PRICE_GOODS:
                e.price_shocks.append((ev.year, g, 1.5, 0.5, ev.id))
    e.econ_scan = len(e.events)


def price_history(e: "HistoryEngine") -> dict:
    """World market price indices (100 = year 1), sampled every 5 years."""
    rng = e.rng
    years = list(range(1, e.T + 1, 5))
    if years[-1] != e.T:
        years.append(e.T)
    tau = {"grain": 7.0, "iron": 15.0, "luxuries": 40.0, "precious": 30.0, "overall": 35.0}
    series: dict[str, list[float]] = {}
    for g in PRICE_GOODS:
        shocks = [s for s in e.price_shocks if s[1] == g]
        level, noise, values = 100.0, 1.0, []
        for y in years:
            noise *= math.exp(rng.gauss(0, 0.012))
            mult = 1.0
            for sy, _, size, persist, _ in shocks:
                if sy <= y:
                    dt = y - sy
                    mult *= 1.0 + size * (persist + (1 - persist) * math.exp(-dt / tau[g]))
            values.append(round(max(5.0, level * mult * noise), 1))
        series[g] = values
    top = sorted(e.price_shocks, key=lambda s: -abs(s[2]))[:30]
    return {"years": years, "series": series,
            "shocks": [{"year": s[0], "good": s[1], "change": round(s[2], 2), "event": s[4]} for s in sorted(top)]}
