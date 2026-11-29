"""Prose for people and families: short biographies, family histories with a line per chronicle entry, and a
paragraph on each nation's population. Every name is an entity token; the client resolves them."""
from __future__ import annotations

from .model import tok
from .rng import Rng, derive_seed

OCCUPATION_PHRASE = {
    "innkeeper": "keeps an inn in {t}", "harbourmaster": "is harbourmaster of {t}", "priest": "serves at the temple of {t}",
    "mayor": "leads the council of {t}", "healer": "tends the sick of {t}", "smith": "is a smith of {t}",
    "midwife": "has delivered half the children of {t}", "teacher": "teaches the children of {t}",
    "merchant": "trades out of {t}", "ship_captain": "captains a ship out of {t}", "ferryman": "runs the ferry at {t}",
    "miller": "grinds the grain of {t}", "mine_overseer": "oversees the mines of {t}", "guild_master": "is master of a guild in {t}",
    "factory_owner": "owns a works in {t}", "union_leader": "leads the workers' union in {t}", "professor": "teaches at the academy of {t}",
    "lighthouse_keeper": "keeps the light at {t}", "castellan": "commands the fortress of {t}", "market_warden": "keeps order in the market of {t}",
    "editor": "edits a paper in {t}", "caravan_master": "leads caravans out of {t}", "shepherd": "keeps flocks in the hills above {t}",
    "fisher": "fishes the waters off {t}", "farmer": "farms the land around {t}", "judge": "sits as a judge in {t}",
    "minister": "serves in the government at {t}", "veteran": "is an old soldier living in {t}", "broker": "deals on the exchange of {t}",
    "station_master": "runs the station at {t}", "scavenger_chief": "leads the scavengers of {t}", "hedge_mage": "sells charms and cures in {t}",
}
MOVE_PHRASE = {
    "refugees": "fled to {to} from {frm}", "exiles": "fled with the family from {frm} to {to}", "settlers": "came to {to} as a settler",
    "famine": "left {frm} for {to} in the hungry years", "faithful": "left {frm} for {to} to keep the old faith",
    "persecuted": "escaped the persecution in {frm} for {to}", "to_the_cities": "came to {to} from the countryside for work",
    "economic": "moved to {to} from {frm} for work", "war_refugees": "fled the war to {to}", "fled": "fled from {frm} to {to}",
}
TITLE_WORD = {"monarch": "the reigning monarch", "heir": "heir to the throne", "prince": "a royal child", "consort": "the royal consort",
              "pretender": "claimant to a lost throne", "lord": "head", "head": "head"}
KIND_WORD = {"royal": "royal house", "noble": "noble house", "political": "political family", "merchant": "merchant family",
             "industrial": "industrial family", "gentry": "family", "common": "family"}


def _occ(p: dict) -> str:
    return (p.get("occupation") or "").replace("_", " ")


def person_text(p: dict, soc, w) -> dict:
    """A short biography from the person's family, home, life events, moves and ties."""
    people, fams = soc.people, soc.families
    r = Rng(derive_seed(w.cfg.stage_seed("narrative"), "person", p["id"]))
    me = tok("person", p["id"])
    he = "she" if p["sex"] == "f" else "he"
    his = "her" if p["sex"] == "f" else "his"
    alive = p["died"] is None
    T = w.T
    town = tok("settlement", p["home"]) if p["home"] >= 0 else ""
    fam = fams[p["family"]] if p["family"] >= 0 else None
    parts: list[str] = []
    life = f"born {w.year(p['born'])}" if alive else f"{w.year(p['born'])}–{w.year(p['died'])}"
    # opening
    if p["title"] in ("monarch", "heir", "consort", "pretender", "lord", "head") and fam:
        parts.append(f"{me} ({life}) is {TITLE_WORD[p['title']]} of {tok('family', fam['id'])}.")
    elif p["notable"] in OCCUPATION_PHRASE and town:
        phrase = OCCUPATION_PHRASE[p["notable"]].format(t=town)
        parts.append(f"{me} ({life}) {phrase}." if alive else f"{me} ({life}) {phrase.replace('is ', 'was ', 1)}.")
    elif fam and fam["kind"] in ("royal", "noble", "political", "merchant", "industrial"):
        verb = "is" if alive else "was"
        what = f"a member of {tok('family', fam['id'])}"
        if _occ(p) and _occ(p) not in ("royal", "noble", "lord"):
            what = f"a {_occ(p)} of {tok('family', fam['id'])}"
        parts.append(f"{me} ({life}) {verb} {what}" + (f", living in {town}." if town and alive else "."))
    else:
        verb = "is" if alive else "was"
        job = _occ(p)
        parts.append(f"{me} ({life}) {verb} {'a ' + job if job else 'a native'}{' of ' + town if town else ''}.")
    # parents
    f_, m_ = p["father"], p["mother"]
    if f_ >= 0 and m_ >= 0 and (people[f_]["family"] >= 0 or people[m_]["family"] >= 0):
        parts.append(f"{'Daughter' if p['sex'] == 'f' else 'Son'} of {tok('person', f_)} and {tok('person', m_)}.")
    elif f_ >= 0 and _occ(people[f_]) and people[f_].get("ancestor") is None and fam and fam["kind"] in ("gentry", "common"):
        parts.append(f"{his.capitalize()} father, {tok('person', f_)}, was a {_occ(people[f_])}.")
    # life events
    for e in sorted(p["life"], key=lambda e: e["year"]):
        ev = tok("event", e["event"]) if e.get("event", -1) >= 0 else ""
        if e["kind"] == "fought" and ev:
            if e.get("killed"):
                parts.append(f"{he.capitalize()} fell at {ev}.")
            else:
                parts.append(r.choice([f"{he.capitalize()} fought at {ev}" + (" and came home on the winning side." if e["side"] == "victor" else ", on the losing side."),
                                       f"In {w.year(e['year'])} {he} fought at {ev}" + ("." if e["side"] == "victor" else ", where {0} side was beaten.".format(his))]))
        elif e["kind"] == "survived" and ev:
            age = e.get("age", 0)
            parts.append(f"{'As a child' if age < 13 else 'In ' + w.year(e['year'])} {he} survived {ev}.")
        elif e["kind"] == "witnessed" and ev:
            parts.append(f"{his.capitalize()} earliest memory is of {ev}.")
        elif e["kind"] == "descendant" and e.get("figure", -1) >= 0:
            parts.append(f"{he.capitalize()} is descended from {tok('figure', e['figure'])}.")
    for y, frm, to, kind, ev, mig in p["moves"][:2]:
        phrase = MOVE_PHRASE.get(kind, "moved to {to}").format(to=tok("settlement", to) if to >= 0 else "the city",
                                                                 frm=tok("settlement", frm) if frm >= 0 else "the countryside")
        tail = f" after {tok('event', ev)}" if ev >= 0 and kind in ("refugees", "exiles", "fled", "famine", "faithful", "persecuted", "war_refugees") else ""
        parts.append(f"In {w.year(y)} {he} {phrase}{tail}.")
    # marriage
    for s_, y, ev in p["spouses"][:2]:
        q = people[s_]
        qf = f" of {tok('family', q['family'])}" if q["family"] >= 0 and q["family"] != p["family"] else ""
        seal = f", a match that sealed {tok('event', ev)}" if ev >= 0 else ""
        parts.append(f"{he.capitalize()} married {tok('person', s_)}{qf} in {w.year(y)}{seal}.")
    kids = soc_children(soc).get(p["id"], [])
    if kids:
        names = ", ".join(tok("person", c) for c in kids[:4])
        more = f" and {len(kids) - 4} more" if len(kids) > 4 else ""
        parts.append(f"{his.capitalize()} children: {names}{more}.")
    # ties, grouped by kind
    by_kind: dict[str, list] = {}
    for kind, other, since, ev in p["ties"]:
        by_kind.setdefault(kind, []).append((other, ev))

    def names(xs):
        ts = [tok("person", o) for o, _ in xs[:3]]
        return ts[0] if len(ts) == 1 else ", ".join(ts[:-1]) + " and " + ts[-1]

    if by_kind.get("student"):
        o, _ = by_kind["student"][0]
        parts.append(f"{he.capitalize()} learned {his} craft from {tok('person', o)}.")
    if by_kind.get("mentor"):
        parts.append(f"{he.capitalize()} {'teaches' if alive else 'taught'} {names(by_kind['mentor'])}.")
    if by_kind.get("protégé"):
        o, ev = by_kind["protégé"][0]
        parts.append(f"{he.capitalize()} owed {his} rise to {tok('person', o)}.")
    if by_kind.get("patron"):
        parts.append(f"{he.capitalize()} was patron to {names(by_kind['patron'])}.")
    if by_kind.get("rival"):
        o, ev = by_kind["rival"][0]
        where = f", since {tok('event', ev)}" if ev >= 0 else ""
        parts.append((f"{he.capitalize()} has long been at odds with {tok('person', o)}" if alive
                      else f"{his.capitalize()} great rival was {tok('person', o)}") + where + ".")
    if by_kind.get("friend"):
        xs = by_kind["friend"]
        parts.append(f"{his.capitalize()} {'friends include' if alive else 'friends included'} {names(xs)}." if len(xs) > 1 else
                     f"{he.capitalize()} {'is' if alive else 'was'} a close friend of {names(xs)}.")
    if p.get("faction", -1) >= 0:
        parts.append(f"{he.capitalize()} is a leading voice of {tok('faction', p['faction'])}.")
    # death
    if not alive and p["death"] and p["death"] not in ("natural", "battle"):
        word = {"plague": "plague", "famine": "famine", "earthquake": "an earthquake", "flood": "a flood", "great_fire": "a great fire",
                "beast_incursion": "a beast attack", "executed": "execution"}.get(p["death"], p["death"])
        parts.append(f"{he.capitalize()} died of {word} in {w.year(p['died'])}.")
    if p["issue"]:
        parts.append(f"{his.capitalize()} line records {p['issue']} other children by name only.")
    return {"bio": " ".join(parts)}


_KIDS: dict[int, dict] = {}


def soc_children(soc) -> dict[int, list[int]]:
    key = id(soc)
    if key not in _KIDS:
        out: dict[int, list[int]] = {}
        for p in soc.people:
            for par in (p["father"], p["mother"]):
                if par >= 0:
                    out.setdefault(par, []).append(p["id"])
        for v in out.values():
            v.sort(key=lambda c: soc.people[c]["born"])
        _KIDS.clear()
        _KIDS[key] = out
    return _KIDS[key]


def chronicle_line(e: dict, fam: dict, soc, w, firm_name) -> str:
    people = soc.people
    me = tok("family", fam["id"])
    ev = tok("event", e["event"]) if e.get("event", -1) is not None and e.get("event", -1) >= 0 else ""
    k = e["kind"]
    if k == "origin":
        return origin_sentence(e, fam, soc, w, firm_name)
    if k == "fought":
        who = tok("person", e["person"])
        if e.get("killed"):
            return f"{who} fell at {ev}."
        return f"{who} fought at {ev}" + (" with the victors." if e["side"] == "victor" else ", on the losing side.")
    if k == "civil_war":
        if e["side"] == "crown":
            return f"Lost its crown to the rebels in {ev}." if e.get("outcome") == "usurpation" else \
                f"Lost provinces to the rebels in {ev}." if e.get("outcome") == "secession" else f"Held its throne through {ev}."
        side = "the crown" if e["side"] == "loyalist" else "the rebels"
        return f"Sided with {side} in {ev} and " + ("rose with the victors." if e["won"] else "paid for it in land and favour.")
    if k == "lost_privileges":
        return f"Lost its old privileges in {ev}."
    if k == "restored":
        return f"Had its privileges restored after {ev}."
    if k == "crisis":
        return f"Weathered {ev}." if e.get("survived") else f"Was nearly ruined in {ev}."
    if k == "enriched":
        return f"Grew rich after {ev}."
    if k == "calamity":
        dead = e.get("dead") or []
        if dead:
            return f"Lost {' and '.join(tok('person', d) for d in dead)} to {ev}."
        return f"Its seat was struck by {ev}."
    if k == "sacked":
        return f"Its seat was sacked in {ev}."
    if k == "fled":
        return f"Fled {tok('settlement', e['from'])} for {tok('settlement', e['to'])} after {ev}." if ev else \
            f"Fled {tok('settlement', e['from'])} for {tok('settlement', e['to'])}."
    if k == "submitted":
        return f"Accepted the rule of {tok('country', e['country'])}" + (f" after {ev}." if ev else ".")
    if k == "endowed":
        return f"{tok('person', e['person'])} endowed {tok('landmark', e['landmark'])}."
    if k == "married":
        other = tok("family", e["family"]) if e.get("family", -1) >= 0 else "another house"
        seal = f", sealing {ev}" if ev else ""
        return f"{tok('person', e['person'])} married {tok('person', e['spouse'])} of {other}{seal}."
    if k == "lost_throne":
        return f"Lost the throne of {tok('country', e['country'])}" + (f" in {ev}." if ev else ".")
    if k == "extinct":
        return "The line died out."
    return ""


def origin_sentence(e: dict, fam: dict, soc, w, firm_name) -> str:
    me = tok("family", fam["id"])
    o = fam.get("origin") or {}
    t = o.get("type")
    ev = tok("event", o["event"]) if o.get("event", -1) is not None and o.get("event", -1) >= 0 else ""
    founder = tok("person", fam["founder"]) if fam.get("founder", -1) >= 0 else ""
    seat = tok("settlement", fam["seat"]) if fam.get("seat", -1) >= 0 else ""
    fig = tok("figure", o["figure"]) if o.get("figure", -1) is not None and o.get("figure", -1) >= 0 else founder
    if t == "dynasty":
        return (f"Founded by {fig}, the house came to power" if fig else "The house came to power") + (f" in {ev}." if ev else ".")
    if t == "ennobled":
        return f"{fig} was raised to the nobility after winning {ev}, and given {seat} as a seat." if seat else \
            f"{fig} was raised to the nobility after winning {ev}."
    if t == "cadet":
        return f"A cadet branch of {tok('family', o['family'])}, founded by {founder}, a younger child of {tok('person', o['person'])}" + \
            (f", who was given {seat}." if seat else ".")
    if t == "granted":
        return f"{founder} was granted {seat} after it was won in {ev}." if ev else f"{founder} was granted {seat}."
    if t == "founders":
        return f"Descends from the first settlers of {seat}" + (f" ({ev})." if ev else ".")
    if t == "ancient":
        return f"An old family that has held land around {seat} since {w.year(fam['founded'])}."
    if t == "office":
        return f"Rose to prominence when {fig} led {tok('country', fam['country'])}."
    if t == "firm":
        return f"Founded by the merchant {fig}, who set up {firm_name(o.get('firm', -1))} in {seat} in {w.year(fam['founded'])}."
    if t == "company":
        return f"{founder} founded {firm_name(o.get('firm', -1))} in {seat} in {w.year(fam['founded'])}."
    if t == "kin":
        return f"The family of {fig}."
    if t == "townsfolk":
        return f"A family of {seat}." if seat else ""
    return ""


def family_text(fam: dict, soc, w, firm_name) -> dict:
    people, fams = soc.people, soc.families
    me = tok("family", fam["id"])
    chron = [chronicle_line(e, fam, soc, w, firm_name) for e in fam.get("chronicle", [])]
    parts = [origin_sentence({}, fam, soc, w, firm_name)]
    highlights, kinds = [], set()
    for c, e in zip(chron, fam.get("chronicle", [])):
        if e["kind"] in ("fled", "civil_war", "lost_throne", "married", "sacked") and e["kind"] not in kinds:
            kinds.add(e["kind"])
            highlights.append(c)
    parts += highlights[:3]
    for rv in fam["rivals"][:2]:
        why = {"civil_war": "since they took opposite sides in " + tok("event", rv["event"]) if rv["event"] >= 0 else "since an old civil war",
               "throne": "over the throne", "trade": "over the same trade", "lost_seat": "since its seat was lost"}.get(rv["reason"], "")
        parts.append(f"It has been at odds with {tok('family', rv['family'])} {why}.")
    for c in fam["claims"][:1]:
        if c["basis"] == "deposed":
            parts.append(f"{tok('person', c['claimant'])} claims the throne of {tok('country', c['country'])}"
                         + (f", supported by {tok('faction', c['faction'])}." if c.get("faction", -1) >= 0 else "."))
        elif c["basis"] == "lost_crown":
            parts.append(f"{tok('person', c['claimant'])} still styles {'herself' if people[c['claimant']]['sex'] == 'f' else 'himself'} "
                         f"heir to the crown of {tok('country', c['country'])}, now ruled by {tok('country', c['holder'])}.")
    if fam["status"] == "extinct":
        parts.append(f"The line died out in {w.year(fam['ended'])}." if fam.get("ended") else "The line has died out.")
    elif fam.get("head", -1) >= 0:
        n = fam.get("living", 0)
        parts.append(f"Today it is led by {tok('person', fam['head'])}" + (f" and counts {n} living members." if n > 1 else "."))
    if fam.get("faction", -1) >= 0 and fam["kind"] == "royal" and fam["status"] == "reigning":
        parts.append(f"Its supporters are {tok('faction', fam['faction'])}.")
    return {"summary": " ".join(x for x in parts if x), "chronicle": chron}


def country_people_text(cid: int, d: dict, soc, w) -> str:
    """A paragraph on the population of a nation: who they are, how old, how many can read, who came and left."""
    c = tok("country", cid)
    labels = d.get("class_labels", {})
    classes = sorted(d.get("classes", []), key=lambda x: -x[1])
    parts = []
    if classes:
        k, v = classes[0]
        parts.append(f"{labels.get(k, k)} make up {round(v * 100)}% of the people of {c}"
                     + (f", followed by {labels.get(classes[1][0], classes[1][0]).lower()} ({round(classes[1][1] * 100)}%)." if len(classes) > 1 else "."))
    occ = d.get("occupations", [])[:3]
    if occ:
        parts.append("The commonest trades are " + ", ".join(o[0].replace("_", " ") for o in occ) + ".")
    parts.append(f"Half the population is younger than {d['median_age']}; life expectancy at birth is about {round(d['life_expectancy'])} years, "
                 f"and {round(d['literacy'] * 100)}% can read.")
    for n in d.get("pyramid_notes", [])[:2]:
        ev = tok("event", n["event"])
        a = n["age"]
        if n["kind"] == "births":
            parts.append(f"Few people are aged about {a}: they were born during {ev}.")
        elif n["kind"] == "deaths":
            parts.append(f"Everyone over {a} lived through {ev}, which thinned every generation.")
        elif n["kind"] == "war":
            parts.append(f"Men now aged {a + 18}–{a + 40} are scarce: their generation fought in {ev}.")
    eth = d.get("ethnic", [])
    if len(eth) > 1 and eth[1][1] >= 0.03:
        parts.append(f"Besides the {tok('culture', eth[0][0], 'adj')} majority, {round(eth[1][1] * 100)}% are {tok('culture', eth[1][0], 'adj')}.")
    if d.get("net_migration", 0) <= -0.5:
        parts.append(f"More people leave {c} than arrive.")
    elif d.get("net_migration", 0) >= 0.5:
        parts.append(f"More people arrive in {c} than leave.")
    return " ".join(parts)


def society_text(soc, w, names) -> dict:
    firms = names.data.get("firms", {})

    def firm_name(fid: int) -> str:
        return firms.get(str(fid), {}).get("name", "a trading house") if fid is not None and fid >= 0 else "a trading house"

    out = {"people": {}, "families": {}, "society": {"countries": {}}}
    for p in soc.people:
        # a biography where there is a story to tell; everyone else is described by their facts
        if p["figure"] < 0 and (p["notable"] or p["title"] or p["life"] or p["moves"] or p["ties"] or p.get("faction", -1) >= 0
                                or (p["line"] and p["died"] is None)):
            out["people"][str(p["id"])] = person_text(p, soc, w)
    for f in soc.families:
        out["families"][str(f["id"])] = family_text(f, soc, w, firm_name)
    for cid, d in (soc.demographics.get("countries") or {}).items():
        out["society"]["countries"][cid] = country_people_text(int(cid), d, soc, w)
    return out
