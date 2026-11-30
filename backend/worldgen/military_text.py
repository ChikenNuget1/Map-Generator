"""Prose for the military: each country's forces, doctrine, people, money, culture and assessment; every service and
agency, installation and design; the military chronicle; the record of every war; and the careers of officers."""
from __future__ import annotations

from .military_data import (BENEFITS, DOCTRINES, EQUIPMENT, EQUIPMENT_CATEGORY_LABEL, FORCE_KINDS, INSTALLATION_KINDS,
                            INSTALLATION_PREMODERN, MANDATE, PREMODERN, RECRUITMENT_LABEL, TRADITION_BY_TRAIT, UPKEEP_LABEL)
from .model import tok


def _n(x: float) -> str:
    x = float(x)
    if x >= 1e6:
        return f"{x / 1e6:.1f} million"
    if x >= 10000:
        return f"{round(x, -3):,.0f}"
    if x >= 1000:
        return f"{round(x, -2):,.0f}"
    return f"{round(x):,.0f}"


def _list(items: list[str], conj: str = "and") -> str:
    items = [i for i in items if i]
    if not items:
        return ""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + f" {conj} " + items[-1]


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:] if s else s


def _ev(e: int | None) -> str:
    return tok("event", e) if e is not None and e >= 0 else ""


MODEL = {"centralised": "a centralised national military", "feudal": "a feudal host raised through the great vassals",
         "federated": "a federal military shared between the centre and the member states",
         "contracted": "forces largely hired under contract"}
REASON = {
    "invaded": "invasion ({e})", "lost_land": "land lost in war ({e})", "hostile_neighbours": "hostile neighbours",
    "foreign_rule": "a birth in struggle against foreign rule ({e})", "mountains": "mountain frontiers", "outnumbered": "larger neighbours",
    "colonies": "colonies to hold ({e})", "overseas": "possessions overseas", "aggressor": "a habit of carrying wars abroad ({e})",
    "great_power": "the interests of a great power", "coastline": "a long coastline", "ports": "many harbours", "island": "an island homeland",
    "seafaring": "a seafaring people", "shipbuilding": "its own shipyards", "industry": "factories that build vehicles and guns",
    "industrialised": "early industrialisation ({e})", "open_land": "open plains", "wealth": "wealth", "horses": "horse-breeding country",
    "riders": "a people of riders", "fortresses": "great fortresses", "stone": "good building stone",
    "numbers": "a population larger than its neighbours'", "authoritarian": "a government able to command mass service",
    "many_wars": "frequent wars", "small": "a small population", "culture": "a culture that values the citizen over the conscript",
    "peace": "a long peace", "poverty": "little money", "rough_land": "forests, marsh and mountains", "stronger_enemy": "a far stronger enemy",
    "people_war": "a tradition of popular resistance ({e})", "collapse": "the ruin of the old world", "means": "the means to build strategic weapons",
    "government": "its merchant government", "mercantile": "a mercantile people", "rich_and_small": "wealth but few citizens",
    "no_allies": "no allies", "insular": "an inward-looking people",
}
FOUNDING = {
    "state": "with the state itself{e}", "new_age": "in the reforms that came with a new age of war", "defeat": "after defeat in {e}",
    "victory": "after victory in {e}", "revolution": "after the revolution ({e})", "coup": "after the coup ({e})",
    "independence": "at independence ({e})", "industry": "as the country industrialised ({e})", "established": "",
    "demobilised": "from soldiers paid off after {e}", "failure": "after the state was caught unprepared by {e}",
    "holy_war": "during {e}", "civil_war": "after {e}", "faith": "after {e}",
}
CHALLENGE = {
    "pay": "Pay lags behind civilian wages, and skilled people leave early.", "draft_evasion": "Evasion of the draft is widespread.",
    "small_population": "A small population limits how many can serve.", "casualties": "The present war is thinning the ranks.",
    "morale": "Morale has not recovered from recent defeat.", "harvest": "Levies cannot be kept in the field through the harvest.",
    "loyalty": "Hired companies are loyal only while they are paid.", "politicised": "Officers are drawn into politics, and promotion follows loyalty.",
    "retention": "Keeping trained specialists is the main difficulty.", "training": "Training is uneven from one unit to the next.",
}
STRENGTH = {"size": "sheer numbers", "land": "strong land forces", "naval": "a capable navy", "air": "a strong air arm",
            "space": "orbital strength", "logistics": "good roads, depots and transport", "technology": "modern equipment",
            "readiness": "forces ready at short notice", "training": "well-trained and experienced troops",
            "industry": "an arms industry that can sustain a long war", "mobilisation": "deep reserves"}
WEAKNESS = {"size": "a small force", "land": "weak land forces", "naval": "a small navy", "air": "a weak air arm",
            "space": "little orbital strength", "logistics": "poor roads and supply", "technology": "dated equipment",
            "readiness": "low readiness", "training": "thin training and little experience",
            "industry": "little arms industry of its own", "mobilisation": "shallow reserves"}
PURPOSE = {
    "guard_town": "to guard the town", "guard_pass": "to hold the pass toward {f}", "frontier": "to watch the frontier with {f}",
    "disputed": "to hold land that {f} claims", "fleet_base": "as a base for the fleet", "build_ships": "to build and repair warships",
    "make_arms": "to make and store arms", "train_officers": "to train officers", "air_base": "as an air base",
    "train_troops": "for training troops", "supply": "to stockpile supplies", "guard_coast": "to guard the approaches to the harbour",
    "deterrent": "to house strategic weapons", "orbit": "to command the orbital forces", "garrison": "to garrison troops",
    "hold_town": "to hold the town against raiders", "seat": "as the seat of {fam}",
}
NOW = {"museum": "Today it is a museum.", "residence": "The family still lives there.", "mountain_school": "It now trains mountain troops.",
       "barracks": "It now serves as barracks."}
STATUS = {"active": "", "ruined": "It lies in ruins.", "abandoned": "It stands abandoned.", "decommissioned": ""}
HIST = {"captured": "taken by {c} ({e})", "sacked": "sacked in {e}", "besieged": "fought over in {e}", "rebuilt": "rebuilt ({e})",
        "destroyed": "destroyed{e2}", "modernised": "modernised", "decommissioned": "decommissioned", "abandoned": "abandoned"}
ATTITUDE = {"revered": "Soldiers are revered", "respected": "The forces are respected", "indifferent": "Most people are indifferent to the forces",
            "mistrusted": "The forces are mistrusted", "feared": "The forces are feared"}
WHY = {"victories": "after victory in {e}", "defeats": "after defeat in {e}", "coup": "since the coup ({e})", "martial": "in a martial culture",
       "long_peace": "after a long peace", "at_war": "in a time of war"}
HOLIDAY = {"forces_day": "Armed Forces Day marks the founding of {f}", "victory_day": "Victory Day remembers {e}",
           "remembrance": "A day of remembrance honours the dead of {e}"}
REPUTATION = {"feared": "It is feared.", "respected": "It is well regarded, at home and by rivals.",
              "discredited": "Its reputation has not recovered from recent failures.", "obscure": "Little is known of it outside government."}
POLITICS = {"instrument": "It is an instrument of the regime.", "junta": "It answers to the junta, and officers fear it too.",
            "oversight": "It works under the oversight of the legislature.", "crown": "It answers to the crown.",
            "council": "It answers to the ruling council.", "state_within_state": "It is called a state within the state, and has been suspected of plotting."}


def _named_for(nm: dict, inst: dict, events: dict) -> str:
    """Why a site bears its name: the commander who won a battle there, the monarch who built it, a river or range."""
    nf = nm.get("named_for") or {}

    def the(e: int) -> str:
        name = (events.get(str(e)) or {}).get("name", "")
        return _ev(e) if name.lower().startswith("the ") else f"the {_ev(e)}"
    if "figure" in nf:
        f = tok("figure", nf["figure"])
        e = nf.get("event", -1)
        why = nf.get("why")
        if why == "victor_here" and e is not None and e >= 0:
            return f"It is named after {f}, who won {the(e)} nearby."
        if why == "victor_war" and e is not None and e >= 0:
            return f"It is named after {f}, the victor of {the(e)} in the war that led to its building."
        if why == "ruler_built":
            return f"It is named after {f}, in whose reign it was built."
        if why == "ruler":
            return f"It is named after the monarch {f}."
        if why == "founder":
            return f"It is named after {f}, the founder of the state."
        if why == "revolutionary":
            return f"It honours {f}, a hero of the country's revolution and reforms."
        return f"It is named after the general {f}."
    if "feature" in nf:
        return f"It takes its name from {tok('feature', nf['feature'])}."
    return ""


def military_text(mil, w, names) -> dict:
    N = names.data.get("military", {})
    hist = w.hist
    T = hist.present_year
    tech = mil.world.get("tech", "medieval")
    premodern = tech in PREMODERN
    forces = mil.forces
    X: dict = {"countries": {}, "forces": {}, "installations": {}, "equipment": {}, "chronicle": [], "wars": {}, "careers": {}}

    def F(i):
        return tok("force", i)

    def Fq(i):
        """A force, with its country named when its own name does not say whose it is (for world-wide lists)."""
        name = N.get("forces", {}).get(str(i), {}).get("name", "")
        return F(i) if "[[country:" in name else f"{F(i)} of {tok('country', forces[i]['country'])}"

    def I(i):
        return tok("installation", i)

    def D(i):
        return tok("equipment", i)

    def label(d):
        if d["key"] == "war_beast":
            return d.get("beast", "war beasts")
        return EQUIPMENT[d["key"]][0]

    def maker(m: dict) -> str:
        if "firm" in m:
            return tok("firm", m["firm"])
        if "installation" in m:
            return I(m["installation"])
        return ""

    # ------------------------------------------------------------ services and agencies
    for f in forces:
        kind_label = FORCE_KINDS[f["kind"]][0]
        bits = []
        reason = FOUNDING.get(f["founding"]["reason"], "")
        e = _ev(f["founding"].get("event"))
        reason = reason.format(e=(f" ({e})" if reason.startswith("with") and e else e)) if "{e}" in reason else reason
        bits.append(f"The {kind_label} of {tok('country', f['country'])}, founded in {f['founded']}{(' ' + reason) if reason else ''}.")
        if f["group"] == "agency":
            bits.append(f"It {MANDATE.get(f['kind'], 'serves the state')}.")
            if f.get("reputation"):
                bits.append(REPUTATION[f["reputation"]])
            if f.get("politics"):
                bits.append(POLITICS[f["politics"]])
            if f.get("estimates"):
                ests = [f"{tok('country', x['country'])} at {_n(x['low'])} to {_n(x['high'])} under arms ({x['confidence']} confidence)"
                        for x in f["estimates"][:3]]
                bits.append(f"Its latest estimates put {_list(ests)}; these are its beliefs, not certainties.")
        else:
            p = f["personnel"]
            if p.get("active"):
                bits.append(f"It has about {_n(p['active'])} {'members' if f['group'] in ('order', 'company') else 'personnel'}"
                            + (f", with {_n(p['reserve'])} more who can be called up" if p.get("reserve") else "") + ".")
            elif p.get("reserve"):
                bits.append(f"It holds about {_n(p['reserve'])} trained reservists.")
            if f["structure"]:
                bits.append(f"It is organised in {_list([f'{c} {u}' for u, c in f['structure']])}.")
        bits.append(f"Headquarters: {tok('settlement', f['hq'])}. It answers to {f['authority']}.")
        if f["leader"] >= 0:
            bits.append(f"It is led by {tok('person', f['leader'])}, {f['leader_title']}.")
        if f["parent"] >= 0:
            bits.append(f"It is part of {F(f['parent'])}.")
        nf = N.get("forces", {}).get(str(f["id"]), {})
        if nf.get("official"):
            bits.append(f"Its official name is {nf['official']}; at home and abroad it is known by its own name, "
                        f"{nf['native']} (“{nf['gloss']}”).")
        X["forces"][str(f["id"])] = " ".join(bits)

    # ------------------------------------------------------------ installations
    for i in mil.installations:
        kl = (INSTALLATION_PREMODERN.get(i["kind"]) if premodern else None) or INSTALLATION_KINDS[i["kind"]][0]
        s = i["settlement"]
        bits = [f"{kl} near {tok('settlement', s)}" + (f", the seat of {tok('family', i['family'])}" if i["family"] >= 0 else "") + "."]
        cause = _ev(i["cause"])
        by = tok("country", i["builder"]) if i["builder"] >= 0 else ""
        purpose = PURPOSE.get(i["purpose"], "").format(f=tok("country", i.get("facing", -1)) if i.get("facing", -1) >= 0 else "a neighbour",
                                                      fam=tok("family", i["family"]) if i["family"] >= 0 else "a great house")
        bits.append(f"Built in {i['built']}{(' by ' + by) if by else ''}{(' ' + purpose) if purpose else ''}" +
                    (f", after {cause}" if cause and i["purpose"] not in ("guard_town",) else "") + ".")
        hs = []
        for h in i["history"][1:]:
            if h["kind"] in HIST:
                e = _ev(h.get("event"))
                t = HIST[h["kind"]].format(c=tok("country", h.get("country", -1)) if h.get("country", -1) >= 0 else "an enemy",
                                           e=e or "war", e2=f" ({e})" if e else "")
                hs.append(f"{t} in {h['year']}")
        if hs:
            bits.append(f"It was {_list(hs[-5:])}.")
        if i["status"] == "decommissioned":
            bits.append(NOW.get(i["now"], ""))
        else:
            bits.append(STATUS.get(i["status"], ""))
        cap = i.get("capacity") or {}
        if cap:
            bits.append("It can hold " + _list([f"{_n(v)} {k}" for k, v in cap.items() if k != "days"]) + "." if any(k != "days" for k in cap)
                        else f"It holds about {cap['days']} days of supplies for the army.")
        if i.get("commandant", -1) >= 0:
            bits.append(f"Its commandant is {tok('person', i['commandant'])}.")
        if i.get("graduates"):
            bits.append(f"Graduates include {_list([tok('person', p) for p in i['graduates'][:4]])}.")
        if i["units"]:
            bits.append(f"Home to {_list([F(u) for u in i['units'][:3]])}.")
        bits.append(_named_for(N.get("installations", {}).get(str(i["id"]), {}), i, names.data.get("events", {})))
        X["installations"][str(i["id"])] = " ".join(b for b in bits if b)

    # ------------------------------------------------------------ equipment
    for d in mil.equipment:
        lab = label(d)
        cat = EQUIPMENT_CATEGORY_LABEL.get(d["category"], d["category"]).lower()
        mk = maker(d["maker"])
        bits = []
        if d["key"] == "war_beast":
            bits.append(f"{_cap(lab)} trained from the {tok('species', d['species'])} of {tok('country', d['country'])}'s wilds, "
                        f"first broken to war in {d['introduced']}.")
        else:
            bits.append(f"{'An' if lab[:1] in 'aeiou' else 'A'} {lab} of {tok('country', d['country'])}" + (f", made by {mk}" if mk else "") + ".")
            if d.get("line_since") and d["line_since"] < d["introduced"] and premodern:
                bits.append(f"Its makers have turned it out since {d['line_since']}; the present pattern dates from {d['introduced']}.")
            elif d.get("line_since") and d["line_since"] < d["introduced"]:
                bits.append(f"The line goes back to {d['line_since']}; the current model, the {_ordinal(d['model'])}, entered service in {d['introduced']}.")
            elif d["relic"]:
                bits.append(f"Built before the Collapse, around {d['introduced']}; the survivors are kept running with salvaged parts.")
            else:
                bits.append(f"It entered service in {d['introduced']}.")
        users = sorted(d["users"], key=lambda u: -u["quantity"])
        if users:
            us = [f"{tok('country', u['country'])} ({_n(u['quantity'])}{', in reserve' if u.get('reserve') else ''}, "
                  f"{round(u['operational'] * 100)}% serviceable)" for u in users[:5]]
            bits.append(f"In service with {_list(us)}.")
        if d["produced"]:
            bits.append(f"About {_n(d['produced'])} have been built.")
        if d["exports"]:
            bits.append(f"Sold abroad to {_list(sorted({tok('country', c) for c, _, _ in d['exports']}))}.")
        bits.append(f"Upkeep is {UPKEEP_LABEL[d['upkeep']]}.")
        if d["wars"]:
            bits.append(f"Used in {_list([_ev(x) for x in d['wars'][-3:]])}.")
        if d["replaced_by"] >= 0:
            bits.append(f"It is giving way to the {D(d['replaced_by'])}.")
        X["equipment"][str(d["id"])] = " ".join(bits)

    # ------------------------------------------------------------ chronicle
    force_of = {(f["country"], f["kind"]): f["id"] for f in forces}
    war_rec = mil.wars
    for e in mil.chronicle:
        k = e["kind"]
        c = tok("country", e["country"])
        cause = _ev(e["causes"][0]) if e["causes"] else ""
        t = ""
        if k == "force_founded":
            f = forces[e["force"]]
            r = FOUNDING.get(e.get("reason", ""), "")
            ev = _ev(f["founding"].get("event"))
            r = r.format(e=(f" ({ev})" if r.startswith("with") and ev else ev)) if "{e}" in r else r
            t = f"{Fq(f['id'])} was founded{(' ' + r) if r else ''}."
        elif k == "reform":
            who = tok("person", e["person"]) if e.get("person", -1) is not None and e.get("person", -1) >= 0 else None
            ms = []
            for m in e.get("measures", []):
                if m[0] == "force" and (e["country"], m[1]) in force_of:
                    ms.append(f"created {Fq(force_of[(e['country'], m[1])])}")
                elif m[0] == "doctrine":
                    ms.append(f"adopted a doctrine of {DOCTRINES[m[1]][0].lower()}")
                elif m[0] == "conscription":
                    ms.append("introduced conscription" if m[1] == "introduced" else "abolished conscription")
                elif m[0] == "staff":
                    ms.append("set up a general staff")
            trig = {"defeat": f"after defeat in {cause}", "victory": f"after victory in {cause}", "revolution": f"after {cause}",
                    "coup": f"after {cause}", "independence": f"at independence ({cause})", "industry": f"as industry grew ({cause})",
                    "new_age": "to meet a new age of war"}.get(e.get("trigger"), "")
            t = (f"{who} reformed the forces of {c}" if who else f"The forces of {c} were reformed") + (f" {trig}" if trig else "") + \
                (f": {_list(ms)}" if ms else "") + "."
        elif k == "installation_built":
            t = f"{I(e['installation'])} was built."
        elif k == "installation_captured":
            t = f"{I(e['installation'])} fell to the enemy{(' in ' + cause) if cause else ''}."
        elif k == "installation_sacked":
            t = f"{I(e['installation'])} was sacked{(' in ' + cause) if cause else ''}."
        elif k == "installation_destroyed":
            t = f"{I(e['installation'])} was destroyed{(' in ' + cause) if cause else ''}."
        elif k == "equipment":
            d = mil.equipment[e["design"]]
            t = f"The {D(d['id'])} ({label(d)}) entered service."
        elif k == "programme":
            p = mil.programmes[e["programme"]]
            d = mil.equipment[p["design"]]
            pname = N.get("programmes", {}).get(str(p["id"]), {}).get("name")
            src = ("built at home" if p["supplier"] == p["country"] else
                   f"built under licence from {tok('country', p['supplier'])}" if p["licence"] else f"bought from {tok('country', p['supplier'])}")
            t = (f"{pname + ': ' if pname else ''}{c} ordered {_n(p['quantity'])} {D(d['id'])} ({label(d)}), {src}" +
                 (f", after {cause}" if cause else "") + ".")
        elif k == "embargo":
            p = mil.programmes[e["programme"]]
            t = f"{tok('country', p['supplier'])} stopped deliveries of the {D(p['design'])} to {c}."
        elif k == "programme_delayed":
            p = mil.programmes[e["programme"]]
            t = f"{cause} delayed deliveries of the {D(p['design'])}."
        elif k == "arms_industry":
            t = f"An arms industry grew up in {c}" + (f" around {I(e['installation'])}" if e.get("installation") is not None else "") + \
                (f" after {cause}" if cause else "") + "."
        elif k == "arms_firm":
            t = f"{tok('firm', e['firm'])} began making arms for {c}."
        elif k == "nationalised":
            t = f"The arms industry of {c} was nationalised{(' after ' + cause) if cause else ''}."
        elif k == "privatised":
            t = f"The state arms works of {c} were sold off{(' after ' + cause) if cause else ''}."
        elif k == "mutiny":
            where = f" at {I(e['installation'])}" if e.get("installation") is not None else ""
            t = f"Soldiers of {c} mutinied{where} during {cause}."
        elif k == "demobilised":
            rec = war_rec.get(str(e.get("war")), {})
            n = sum(int(s["forces"].get(str(e["country"]), 0)) for s in rec.get("sides", []))
            t = f"After {cause}, {c} sent its soldiers home" + (f": about {_n(n * 0.7)} were demobilised." if n else ".")
        elif k == "veterans_movement":
            t = f"Veterans of {cause} organised into a political movement in {c}."
        elif k == "coup":
            t = f"The army of {c} seized power in {cause}."
        elif k == "purge":
            t = f"A purge of the officer corps of {c} followed {cause}."
        elif k == "scandal":
            p = mil.programmes[e["programme"]]
            t = f"A corruption scandal over the {D(p['design'])} contract shook {c}."
        elif k == "commemoration":
            t = f"A memorial to {cause} was raised" + (f" in {tok('settlement', e['settlement'])}" if e.get("settlement") is not None else "") + "."
        elif k == "association":
            t = f"Veterans of {cause} formed an association in {c}."
        elif k == "intel_failure":
            t = f"{Fq(e['agency'])} failed to warn of the attack that opened {cause}."
        elif k == "covert_op":
            t = f"{Fq(e['agency'])} was suspected, never proven, of backing {cause} in {tok('country', e['target'])}."
        elif k == "spy_scandal":
            t = f"{Fq(e['agency'])} uncovered a spy ring working for {tok('country', e['target'])}."
        elif k == "crackdown":
            t = f"{Fq(e['agency'])} rounded up opponents after {cause}."
        X["chronicle"].append(t)

    # ------------------------------------------------------------ war records
    for wid, rec in mil.wars.items():
        sides = rec["sides"]

        def side_name(s):
            cs = s["countries"]
            return tok("country", cs[0]) + (f" and {len(cs) - 1} {'ally' if len(cs) == 2 else 'allies'}" if len(cs) > 1 else "")
        bits = []
        obj = {"claim": "to take land it claimed", "succession": "over a disputed succession", "faith": "over faith",
               "resource": "for control of valuable land", "conquest": "for conquest", "border": "over the border",
               "opportunity": "against a weakened neighbour"}.get(rec["objective"], "")
        if rec["objective"] == "claim" and rec["objective_data"].get("settlements"):
            obj = f"to take {tok('settlement', rec['objective_data']['settlements'][0])}"
        a, b = sides
        fa, fb = sum(a["forces"].values()), sum(b["forces"].values())
        bits.append(f"{side_name(a)} went to war {obj} against {side_name(b)}, fielding perhaps {_n(fa)} against {_n(fb)}.")
        kinds = {}
        for x in rec["battles"]:
            kinds[x["kind"]] = kinds.get(x["kind"], 0) + 1
        if rec["battles"]:
            parts = ([f"{kinds['siege']} siege{'s' if kinds['siege'] != 1 else ''}"] if kinds.get("siege") else []) +                 ([f"{kinds['naval']} at sea"] if kinds.get("naval") else [])
            bits.append(f"It saw {len(rec['battles'])} recorded engagement{'s' if len(rec['battles']) != 1 else ''}" +
                        (f" ({_list(parts)})" if parts else "") + ".")
        cmd = []
        for s in sides:
            if s["commanders"]:
                cmd.append(tok("figure", s["commanders"][0][1]))
        if len(cmd) == 2:
            bits.append(f"The leading commanders were {cmd[0]} and {cmd[1]}.")
        dead = [s["killed"] + s["disease"] for s in sides]
        if sum(dead):
            bits.append(f"Perhaps {_n(dead[0])} died on the side of {tok('country', a['countries'][0])} and {_n(dead[1])} on the side of "
                        f"{tok('country', b['countries'][0])}" + (", more of them from disease than wounds" if sides[0]["disease"] > sides[0]["killed"] else "") + ".")
        if rec["civilians"]:
            bits.append(f"About {_n(rec['civilians'])} townspeople died when towns were sacked.")
        if rec["outcome"] == "ongoing":
            bits.append("The war is still being fought.")
        else:
            res = {"victory": "ended in victory for", "annexation": "ended with the annexation of the defeated by",
                   "white_peace": "ended without a victor", "dissolved": "petered out"}.get(rec["outcome"], "ended")
            winner = tok("country", sides[rec["winner"]]["countries"][0]) if rec["winner"] >= 0 else ""
            bits.append(f"It {res}{(' ' + winner) if winner and rec['outcome'] in ('victory', 'annexation') else ''}" +
                        (f" ({_ev(rec['treaty'])})" if rec["treaty"] >= 0 else "") + ".")
        if rec["transfers"]:
            bits.append(f"{_list([tok('settlement', s) for s, _, _ in rec['transfers'][:4]])} changed hands.")
        top = max(rec["cost"].items(), key=lambda kv: kv[1]) if rec["cost"] else None
        if top and top[1] >= 0.05:
            bits.append(f"It cost {tok('country', int(top[0]))} about {round(top[1] * 100)}% of a year's output" +
                        (" and left it in debt" if top[0] in rec["debt"] else "") + ".")
        X["wars"][wid] = " ".join(bits)

    # ------------------------------------------------------------ countries
    for cid_s, prof in mil.countries.items():
        cid = int(cid_s)
        c = tok("country", cid)
        pers, doc, fin, cul, a = prof["personnel"], prof["doctrine"], prof["finance"], prof["culture"], prof.get("assessment", {})
        mine = [forces[i] for i in prof["forces"]]
        services = [f for f in mine if f["group"] != "agency"]
        out: dict = {}
        svc = [f"{F(f['id'])} ({_n(f['personnel']['active'])})" if f["personnel"].get("active")
               else f"{F(f['id'])} ({_n(f['personnel'].get('reserve', 0))} reservists)" for f in services[:6]]
        out["overview"] = (f"{_cap(c)} keeps {MODEL[prof['model']]}: {_n(pers['active'])} under arms and {_n(pers['reserve'])} in reserve, "
                           f"about {pers['share'] * 100:.1f}% of its people. Its forces are {_list(svc)}. They answer to "
                           f"{services[0]['authority'] if services else 'the state'}" +
                           (f"; the supreme commander is {tok('person', prof['commander_in_chief'])}" if prof.get("commander_in_chief", -1) >= 0 else "") + ".")
        # doctrine
        p = doc["primary"]
        why = []
        for wgt, key, refs in doc["scores"].get(p, {}).get("reasons", [])[:3]:
            why.append(REASON.get(key, key).format(e=_list([_ev(x) for x in refs[:2]]) or "its history").replace(" ()", ""))
        sec = [DOCTRINES[k][0].lower() for k in doc["secondary"]]
        hist_bits = [f"{DOCTRINES[h['doctrine']][0].lower()} ({h['year']})" for h in doc["history"][-3:]]
        out["doctrine"] = (f"{DOCTRINES[p][0]}. {DOCTRINES[p][1]} It grows out of {_list(why) or 'its history'}." +
                           (f" Secondary doctrines: {_list(sec)}." if sec else "") +
                           f" In practice this means {DOCTRINES[p][2]}; its weakness is {DOCTRINES[p][3]}." +
                           (f" Doctrine has moved through {_list(hist_bits)}." if len(hist_bits) > 1 else ""))
        # personnel
        rec = pers["recruitment"]
        out["personnel"] = (f"Recruitment: {RECRUITMENT_LABEL.get(rec, rec)}" +
                            (f", {pers['service_months']} months for {pers['obligation']}" if pers.get("service_months") else "") + ". " +
                            f"Of {_n(pers['active'])} serving, {_n(pers['professional'])} are professionals" +
                            (f", {_n(pers['conscripts'])} conscripts" if pers["conscripts"] else "") +
                            (f", {_n(pers['militia'])} levies and militia" if pers["militia"] else "") +
                            f" and {_n(pers['officers'])} officers; about {_n(pers['intake'])} join each year." +
                            (f" Some {_n(pers['veterans'])} veterans of {_list([_ev(x[0]) for x in pers['veteran_wars'][:3]])} are still alive."
                             if pers["veterans"] else "") + " " + " ".join(CHALLENGE.get(x, "") for x in pers["challenges"]))
        # money and industry
        sp = fin["split"]
        tot = sum(sp.values()) or 1
        parts = [f"{round(sp[k] / tot * 100)}% on {lab}" for k, lab in (("pay", "pay"), ("upkeep", "upkeep and operations"),
                                                                        ("procurement", "new equipment"), ("research", "research"),
                                                                        ("works", "building")) if sp.get(k)]
        makers = [tok("firm", m[1]) if m[0] == "firm" else I(m[1]) for m in fin["makers"][:3]]
        sup = [f"{tok('country', s)}" for s, _ in fin["suppliers"][:3]]
        out["industry"] = (f"Defence takes {fin['share_gdp'] * 100:.1f}% of output and {round(fin['share_state'] * 100)}% of state spending, "
                           f"split {_list(parts)}." +
                           (f" Arms are made at home by {_list(makers)}." if makers else " Almost nothing heavier than small arms is made at home.") +
                           (f" About {round(fin['dependence'] * 100)}% of new equipment comes from abroad, chiefly from {_list(sup)}." if sup else "") +
                           (f" It sells arms to {_list([tok('country', x[0]) for x in fin['customers'][:4]])}." if fin["customers"] else "") +
                           (f" Deliveries are blocked by an embargo." if fin["embargoed"] else "") +
                           (f" War debts run up in {_list([_ev(x) for x in fin['debt_events'][-2:]])} still weigh on the budget."
                            if fin["debt_events"] and (fin.get("debt_ratio") or 0) > 0.8 else "") +
                           f" Stockpiles would last about {fin['stockpile_days']} days of heavy fighting.")
        # culture
        dn = N.get("decorations", {}).get(cid_s, [])
        an = N.get("associations", {}).get(cid_s, [])
        sn = N.get("songs", {}).get(cid_s, [])
        bits = []
        emb = N.get("emblems", {}).get(cid_s)
        if emb:
            bits.append(f"The armed forces take the {emb} as their emblem.")
        if dn:
            bits.append(f"Its honours include {_list([d['name'] for d in dn[:3]])}.")
        hol = []
        for h in cul["holidays"]:
            if h["kind"] == "forces_day":
                hol.append(HOLIDAY["forces_day"].format(f=F(h["force"])))
            elif h.get("event", -1) >= 0:
                hol.append(HOLIDAY[h["kind"]].format(e=_ev(h["event"])))
        if hol:
            bits.append(". ".join(hol) + ".")
        mem = [f"{'a cemetery' if m['kind'] == 'cemetery' else 'a memorial'} at {tok('settlement', m['settlement'])} for {_ev(m['event'])}"
               if m["kind"] != "monument" else f"{tok('landmark', m['landmark'])}" for m in cul["memorials"][:3]]
        if mem:
            bits.append(f"The dead are remembered at {_list(mem)}.")
        if an:
            bits.append(f"Veterans gather in {_list([x['name'] for x in an[:2]])}.")
        if sn:
            bits.append(f"Soldiers sing “{sn[0]['name']}” ({sn[0]['gloss']}).")
        bits += [TRADITION_BY_TRAIT[t] for t in cul["traditions"][:2]]
        bits.append(BENEFITS.get(cul.get("benefits", tech), ""))
        att = cul["attitude"]
        reasons = [WHY.get(r[0], "").format(e=_ev(r[1]) if r[1] >= 0 else "") for r in att["reasons"][:2]]
        bits.append(f"{ATTITUDE[att['label']]}" + (f", {_list(reasons)}" if reasons else "") + ".")
        if cul.get("movements"):
            bits.append(f"Veterans and hawks find a political voice in {_list([tok('faction', m['faction']) for m in cul['movements'][:2]])}.")
        out["culture"] = " ".join(b for b in bits if b)
        # assessment
        if a:
            st = [STRENGTH[k] for k in a["strengths"]]
            wk = [WEAKNESS[k] for k in a["weaknesses"]]
            notes = []
            for nkey in a["notes"]:
                if nkey == "maintenance":
                    notes.append("Much of the equipment is poorly kept, and a share would never leave its depots.")
                elif nkey == "dependence":
                    notes.append(f"It depends on {tok('country', fin['top_supplier'])} for most of its arms.")
                elif nkey == "embargo":
                    notes.append("An embargo has cut off some deliveries.")
                elif nkey == "coups":
                    notes.append("The officer corps has made coups within living memory.")
                elif nkey == "ageing":
                    notes.append(f"Some equipment is old" + (f", such as the {D(a['ageing'][0])}" if a.get("ageing") else "") + ".")
                elif nkey == "few_reserves":
                    notes.append("There are few trained reserves to replace losses.")
                elif nkey == "no_industry":
                    notes.append("It cannot make its own heavy weapons.")
            gap = a["theoretical"] - a["operational"]
            out["assessment"] = (f"On paper the forces rate {a['theoretical']} of 100 against the strongest in the world; in practice nearer "
                                 f"{a['operational']}" + (", because readiness is low" if gap >= 15 else "") + ". " +
                                 " ".join(x for x in [f"Strengths: {_list(st)}." if st else "", f"Weaknesses: {_list(wk)}." if wk else "",
                                                       *notes, "These are judgements drawn from the record, not measurements."] if x))
        X["countries"][cid_s] = out

    # ------------------------------------------------------------ careers
    for pid_s, car in mil.careers.items():
        bits = []
        for e in car["entries"]:
            k = e["kind"]
            y = e["year"]
            if k == "graduated":
                bits.append(f"graduated from {I(e['installation'])} in {y}")
            elif k == "joined":
                bits.append(f"joined {F(e['force'])} in {y}")
            elif k == "served":
                bits.append(f"served in {_ev(e['war'])}")
            elif k == "decorated":
                bits.append(f"was decorated" + (f" for {_ev(e['war'])}" if e.get("war") is not None else
                                               f" for bravery at {_ev(e['battle'])}" if e.get("battle") is not None else "") + f" ({y})")
            elif k == "commanded":
                bits.append(f"commanded {I(e['installation'])} from {y}")
            elif k == "appointed":
                target = F(e["force"]) if e.get("force") is not None else I(e["installation"])
                bits.append(f"became {e.get('title', 'commander')} of {target} in {y}")
            elif k == "reformed":
                bits.append(f"led the military reforms of {y}" + (f" after {_ev(e['war'])}" if e.get("war") is not None else ""))
        if bits:
            X["careers"][pid_s] = _cap(_list(bits)) + "."
    return X


def _ordinal(n: int) -> str:
    return {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth"}.get(n, f"{n}th")
