"""Prose for traditions: a description of every tradition, how each adopting people came by it, a portrait of each
people's way of life, and an account of whom they learned from and whom they taught."""
from __future__ import annotations

from .heritage_data import CATEGORY_LABEL, VIA_LABEL
from .model import tok


def _a(word: str) -> str:
    return ("An " if word[:1].lower() in "aeiou" else "A ") + word


def _name(N: dict, e: dict) -> str:
    n = (N.get(str(e["id"])) or {}).get("name")
    return n or e.get("what") or e["kind"].replace("_", " ")


def _sp(e: dict) -> str:
    return tok("species", e["species"][0]) if e.get("species") else ""


def describe(e: dict, w, N: dict, her) -> str:
    k, cat = e["kind"], e["category"]
    ev = tok("event", e["event"]) if e.get("event", -1) is not None and e.get("event", -1) >= 0 else ""
    fig = tok("figure", e["figure"]) if e.get("figure", -1) is not None and e.get("figure", -1) >= 0 else ""
    people = tok("culture", e["culture"])
    if cat == "cuisine":
        if k == "dish":
            form = e.get("form", "dish")
            main = _sp(e) if e.get("main") == "game" and e.get("species") else e.get("main", "")
            second = e.get("second") if e.get("second") and e["second"] != e.get("main") else ""
            with_sp = f", made with {_sp(e)}" if e.get("species") and e.get("main") != "game" else ""
            plural = form.endswith("s") and not form.endswith("ss")
            if e.get("main", "") and e.get("main", "") in form:          # "grilled fish", "fish sauce"
                head = (form[:1].upper() + form[1:] if plural else _a(form)) + (f" with {second}" if second else "")
            else:
                head = (form[:1].upper() + form[1:] if plural else _a(form)) + f" of {main}" + (f" and {second}" if second else "")
            s = f"{head}, {e.get('method', 'cooked slowly')}{with_sp}; {e.get('occasion', 'everyday fare')}."
            if e.get("fusion") and e.get("parents"):
                a, b = (her.elements[p] for p in e["parents"][:2])
                where = f" in {tok('settlement', e['town'])}" if e.get("town", -1) is not None and e.get("town", -1) >= 0 else ""
                s += (f" It was born{where} where {tok('culture', a['culture'])} and {tok('culture', b['culture'])} cooks met, "
                      f"marrying {_name(N, a)} with {_name(N, b)}.")
            return s
        if k == "drink":
            return f"The everyday drink: {e['what']}."
        return f"{e['what'][:1].upper() + e['what'][1:]}, used in almost every dish."
    if cat == "clothing":
        if k == "garment":
            what = e["what"]
            inherent = any(x in what for x in ("wooden", "leather", "straw", "felt", "fur", "oilskin", "bare feet", "knitted", "padded"))
            plural = what.endswith("s") and not what.endswith("ss")
            head = what[:1].upper() + what[1:] if plural else _a(what)
            material = e.get("material", "wool")
            mat = "" if inherent or material.split()[0] in what else f" of {material}"
            return f"{head}{mat}, most often {e.get('colour', 'undyed')}."
        if k == "fashion":
            return f"{e['what'][:1].upper() + e['what'][1:]}, first made by the {people} as their factories turned out cloth."
        return f"{e['what'][:1].upper() + e['what'][1:]}."
    if cat == "music":
        if k == "instrument":
            return f"A {e['what']}, of the {e.get('family', 'folk')} family."
        if k == "lament":
            return f"Laments first sung for those lost in {ev}, still sung at funerals."
        inst = her.elements[e["instrument"]] if e.get("instrument", -1) is not None and e.get("instrument", -1) >= 0 else None
        s = f"{e['what'][:1].upper() + e['what'][1:]}" + (f", usually played on the {_name(N, inst)} ({inst['what']})." if inst else ".")
        if e.get("fusion") and e.get("parents"):
            a, b = (her.elements[p] for p in e["parents"][:2])
            where = f" in {tok('settlement', e['town'])}" if e.get("town", -1) is not None and e.get("town", -1) >= 0 else ""
            s += f" It grew up{where} from {tok('culture', a['culture'])} {_name(N, a)} and {tok('culture', b['culture'])} {_name(N, b)}."
        return s
    if cat == "literature":
        if k == "work":
            return f"A {e.get('form', 'work')} by {fig}, completed in {w.year(e['born'])}." if fig else f"A {e.get('form', 'work')}."
        if k == "epic":
            return (f"The founding epic of {tok('country', e['country'])}, which turns {fig} into a hero of wonders; "
                    f"every child knows its opening lines.")
        if k == "myth":
            return f"Tells how the god of {e.get('domain', 'the sky')} of {tok('religion', e['religion'])} made the world."
        return f"{e['what'][:1].upper() + e['what'][1:]}."
    if cat == "sports":
        s = f"{e['what'][:1].upper() + e['what'][1:]}"
        return s + (", now played in organised leagues." if e.get("codified") else ".")
    if cat == "festivals":
        if k == "religious":
            return f"Honours the god of {e.get('domain', 'the sky')} of {tok('religion', e['religion'])}."
        if k == "commemoration":
            what = e.get("what", "a day of memory")
            return f"{what[:1].upper() + what[1:]}, marking {ev}." if ev else f"{what[:1].upper() + what[1:]}."
        return f"It {e['what']}." if not e.get("fusion") else f"A festival that merges the old feasts of two peoples: it {e['what']}."
    if cat == "customs":
        return f"{e['what'][:1].upper() + e['what'][1:]}."
    if cat == "architecture":
        if k == "landmark_style":
            return (f"Named after {tok('landmark', e['landmark'])}, raised in {tok('settlement', e['settlement'])} in "
                    f"{w.year(e['born'])}; its proportions were copied far and wide.")
        return f"{e['what'][:1].upper() + e['what'][1:]}."
    if cat == "folklore":
        what = e.get("what")
        if k == "legend":
            if what == "founding":
                return f"How {fig} founded {tok('settlement', e['settlement'])}, grown with every telling into a tale of wonders and omens."
            if what == "battle":
                return f"The story of {ev}, retold around the fire with heroes larger than life."
            if what == "plague":
                return f"In the tale of {ev} the plague walks the roads as a pale stranger who must not be let in."
            if what == "lost_city":
                return f"Of {tok('settlement', e['settlement'])}, abandoned long ago, it is said that its bells still ring under the earth."
            return f"Tales of {ev}, when the land itself turned against the people."
        if k == "folk_hero":
            why = {"rebel": f"the rebel who stood up to the lords, remembered as a friend of the poor",
                   "general": "the commander who, the songs say, was never truly beaten",
                   "explorer": "the explorer who sailed past the edge of the maps",
                   "prophet": "the prophet whose miracles grow with every telling"}.get(what, "a hero of the people")
            return f"{fig}, {why}" + (f"; the stories begin with {ev}." if ev else ".")
        if k == "trickster":
            return f"Tales of {_sp(e)}, who outwits the strong and the proud, told to every child."
        if k == "monster":
            return f"{_sp(e)} prowls the old stories, and children are warned not to wander after dark."
        if what == "sacred_animal" and e.get("species"):
            return f"Harming {_sp(e)}, beloved of the gods, brings ill luck on the whole household."
        return f"{(what or '')[:1].upper() + (what or '')[1:]}."
    if cat == "arts":
        if k == "work":
            return f"A {e.get('form', 'work')} by {fig}, finished in {w.year(e['born'])}." if fig else f"A {e.get('form', 'work')}."
        if k == "motif":
            return f"{_sp(e)} appears on banners, pottery, carvings and coins."
        return f"{e['what'][:1].upper() + e['what'][1:]}."
    return ""


def adoption(e: dict, dst: int, year: int, via: str, src: int, ev: int, w) -> str:
    origin = tok("culture", e["culture"])
    route = f" by way of the {tok('culture', src)}" if src != e["culture"] else ""
    how = VIA_LABEL.get(via, via)
    after = f" ({tok('event', ev)})" if ev is not None and ev >= 0 and via in ("rule", "faith", "marriage", "war", "colony", "fusion") else ""
    return f"Taken up from the {origin}{route} in {w.year(year)} through {how}{after}."


def portrait(c, prof: dict, her, w, N: dict) -> str:
    els = her.elements
    people = tok("culture", c.id)
    parts = []

    def first(cat, kinds=None):
        for eid in prof["elements"].get(cat, []):
            e = els[eid]
            if kinds is None or e["kind"] in kinds:
                return e
        return None

    dish, drink = first("cuisine", ("dish",)), first("cuisine", ("drink",))
    if dish:
        parts.append(f"At table the {people} favour {_name(N, dish)}, a {dish.get('form', 'dish')} of {dish.get('main', 'grain') if dish.get('main') != 'game' else 'game'}"
                     + (f", washed down with {drink['what']}" if drink else "") + ".")
    g = first("clothing", ("garment",))
    if g:
        parts.append(f"They dress in {g.get('material', 'wool')}, and the {g['what']} is the mark of their country folk.")
    inst, genre = first("music", ("instrument",)), first("music", ("genre",))
    if inst:
        parts.append(f"Their music is carried by the {inst['what']}" + (f" and their {genre['what']}" if genre else "") + ".")
    sport = first("sports")
    if sport:
        parts.append(f"Their favourite pastime is {sport['what']}.")
    fest = first("festivals", ("seasonal",))
    if fest:
        parts.append(f"The great feast of the year is {_name(N, fest)}, which {fest['what']}.")
    gr = first("customs", ("greeting",))
    if gr:
        parts.append(f"They greet one another with {gr['what']}.")
    hero = first("folklore", ("folk_hero",))
    if hero and hero.get("figure", -1) >= 0:
        parts.append(f"Their best-loved hero is {tok('figure', hero['figure'])}.")
    return " ".join(parts)


def influence_text(c, prof: dict, w) -> str:
    people = tok("culture", c.id)
    infl = prof["influences"]
    recv = sorted((x for x in infl if x["received"]), key=lambda x: -x["received"])
    gave = sorted((x for x in infl if x["given"]), key=lambda x: -x["given"])
    parts = []
    if recv:
        top = recv[0]
        via = max(top["vias"].items(), key=lambda kv: kv[1])[0] if top["vias"] else "contact"
        parts.append(f"The {people} owe most to the {tok('culture', top['culture'])}: {top['received']} of their traditions came from them, "
                     f"mostly through {VIA_LABEL.get(via, via)}, beginning in {w.year(top['first'])}.")
        if len(recv) > 1:
            others = ", ".join(f"the {tok('culture', x['culture'])}" for x in recv[1:3])
            parts.append(f"They have also learned from {others}.")
    else:
        parts.append(f"The {people} have kept their ways largely to themselves.")
    if gave:
        top = gave[0]
        parts.append(f"In turn they have given {sum(x['given'] for x in gave)} traditions to others, above all to the "
                     f"{tok('culture', top['culture'])}.")
    if getattr(c, "secondary", -1) >= 0:
        parts.append(f"As a people born of the {tok('culture', c.parent)} and the {tok('culture', c.secondary)}, they keep traditions of both.")
    return " ".join(parts)


def heritage_text(her, w, names) -> dict:
    N = names.data.get("heritage", {})
    cultures = w.hist.cultures or w.cul.cultures
    out = {"elements": {}, "cultures": {}}
    for e in her.elements:
        out["elements"][str(e["id"])] = {
            "text": describe(e, w, N, her),
            "adoptions": {str(dst): adoption(e, dst, year, via, src, ev, w) for dst, year, via, src, ev in e.get("spread", [])},
        }
    for c, prof in zip(cultures, her.profiles):
        out["cultures"][str(c.id)] = {"portrait": portrait(c, prof, her, w, N), "influence": influence_text(c, prof, w)}
    return out


CATEGORY_TITLES = CATEGORY_LABEL
