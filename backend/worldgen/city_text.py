"""Prose for cities: an overview of each town, a description of every district (why it exists, how it looks, how it is
faring, what befell it and who lives there), a line for each place, and the town's local history."""
from __future__ import annotations

from .model import tok
from .rng import Rng, derive_seed

TYPE_PHRASE = {
    "capital": "the capital of {c}", "port_city": "a port city", "fortress_town": "a fortress town", "frontier_outpost": "a frontier outpost",
    "mining_town": "a mining town", "industrial_city": "an industrial city", "temple_city": "a temple city", "university_town": "a university town",
    "market_town": "a market town", "colony": "a colonial town", "farming_village": "a farming village", "fishing_village": "a fishing village",
    "hamlet": "a hamlet", "regional_town": "a provincial town", "ruins": "a ruined town",
}
LAYOUT_PHRASE = {
    "walled_radial": "Its streets run out like spokes from the old centre to the gates.",
    "river_linear": "It is strung out along the river, its streets running parallel to the water.",
    "harbour_crescent": "It curves around its harbour, the oldest streets closest to the water.",
    "hill_terraces": "It climbs a hill in terraces, the oldest and grandest buildings at the top.",
    "planned_grid": "It was laid out on a grid by its founders, and the straight streets still show it.",
    "organic": "Its lanes wind wherever the first builders put them.",
    "modern_sprawl": "Beyond the old centre it sprawls for miles along its roads.",
    "village_cluster": "Its houses cluster around a few paths and the fields beyond.",
    "ruined": "Only foundations and broken walls mark where its streets once ran.",
}
HOUSING = {
    "mansions": "great houses of {m} behind walled gardens", "townhouses": "tall {m} townhouses",
    "row_houses": "rows of narrow {m} houses", "hovels": "huddled one-room houses of {cheap}", "terraces": "long brick terraces",
    "tenements": "crowded tenement blocks", "shanties": "shacks of scrap, reed and canvas", "apartment_blocks": "concrete apartment blocks",
    "villas": "villas with gardens", "detached_houses": "detached houses on quiet streets", "estates": "rows of identical estate houses",
    "towers": "glass residential towers", "blocks": "stacked habitation blocks", "farmhouses": "scattered farmhouses, barns and orchards",
    "camp": "tents and hastily built huts", "derelict": "empty, roofless houses",
}
STATUS_PHRASE = {"thriving": "busy and growing", "prosperous": "well-to-do", "crowded": "crowded and poor", "declining": "struggling",
                 "abandoned": "largely abandoned", "rebuilt": "rebuilt", "renewed": "reborn", "ruined": "in ruins", "steady": ""}
KIND_WORD = {"village_centre": "the heart of the village", "farmsteads": "the farmsteads", "old_town": "the old town", "citadel": "the citadel",
             "palace": "the palace quarter", "temple": "the temple quarter", "harbour": "the harbour", "riverside": "the riverside",
             "market": "the market quarter", "craft": "the craftsmen's quarter", "merchant": "the merchants' quarter", "wealthy": "the wealthy quarter",
             "mining": "the mining district", "industrial": "the industrial district", "station": "the station quarter",
             "university": "the university quarter", "garrison": "the garrison quarter", "government": "the government quarter",
             "workers": "the workers' quarter", "slum": "the slums", "foreign": "a foreign quarter", "refugee": "the refugee quarter",
             "new_town": "the new town", "suburb": "the suburbs", "outskirts": "the outskirts", "ruined": "the ruined quarter"}
RES_WORD = {"iron": "iron", "copper": "copper", "tin": "tin", "gold": "gold", "silver": "silver", "gems": "gem", "coal": "coal",
            "oil": "oil", "uranium": "uranium", "rare_earths": "rare-earth", "salt": "salt", "marble": "marble", "stone": "stone",
            "aether_crystals": "aether-crystal", "moonsilver": "moonsilver", "exotic_crystals": "crystal", "helium_ice": "helium-ice"}
REASON = {"harbour": "by the harbour", "mining": "beside the first diggings", "frontier_fort": "inside the first stockade",
          "colonisation": "on land cleared by the first settlers", "hearth": "around the old hearth of its people",
          "overseas_colony": "where the first ships landed", "overseas_settlement": "where the first ships landed"}


FLAVOUR = {
    "well": ["Women and children queue here every morning.", "Its water is said to be the sweetest in town."],
    "fountain": ["Children play in its basin on hot days.", "Lovers meet beside it."],
    "granary": ["Its stores are counted twice a year.", "Rats are its oldest residents."],
    "bathhouse": ["Half the town's gossip starts in its steam rooms.", "Its hot pools are fed by a spring."],
    "gaol": ["Its cells are rarely empty.", "Debtors and drunks share its straw."],
    "prison": ["Its grey walls loom over the nearby streets.", "Its cells are overcrowded."],
    "town_hall": ["The council meets in its great chamber.", "Its bell calls the citizens to assembly."],
    "guildhall": ["The guilds settle their quarrels here.", "Its hall is hung with the banners of the trades."],
    "school": ["Its yard rings with children's voices.", "Its teachers are underpaid and overworked."],
    "temple_school": ["Novices learn their letters here.", "Its pupils copy scripture by lamplight."],
    "library": ["Its oldest books are chained to the shelves.", "Scholars travel far to read here."],
    "theatre": ["Its new plays are argued over in every tavern.", "Its galleries are packed on feast days."],
    "cemetery": ["The old families have their tombs near the gate.", "Its oldest stones can no longer be read."],
    "park": ["On fine days half the town strolls here.", "Its lawns were once a marsh."],
    "barracks": ["Drums sound from its yard at dawn.", "Its soldiers are not always welcome in the taverns."],
    "customs_house": ["Every cargo is weighed and taxed here.", "Smugglers know its clerks by name."],
    "harbour_office": ["It keeps the register of every ship in port.", "Its tide tables are posted by the door."],
    "inn": ["Travellers swear by its stew.", "Its rooms are clean, its prices less so.", "Merchants strike deals in its back room."],
    "tavern": ["Fights break out here most weekends.", "Its beer is cheap and strong.", "Dockhands crowd it after every shift."],
    "cafe": ["Students argue politics over its tables.", "It is the place to be seen."],
    "bakery": ["The smell of its ovens fills the street before dawn."],
    "smithy": ["Its hammer is heard from first light."], "warehouse": ["Its cellars are always full."],
    "pawnshop": ["Business has never been better."], "market_stalls": ["Market days bring the whole countryside in."],
    "shrine": ["Offerings are left here every evening."], "hospital": ["Its wards are always full."],
    "relief_hall": ["It hands out bread and soup to those who lost their work."],
    "union_hall": ["The union's meetings here are loud and long."],
}


def at(w, y) -> str:
    return "in " + w.year(y) if y is not None and y > 0 else "before records began"


def since(w, y) -> str:
    return "since " + w.year(y) if y is not None and y > 0 else "since before records began"


def frm(w, y) -> str:
    return "from " + w.year(y) if y is not None and y > 0 else "from before records began"


def at_cap(w, y) -> str:
    t = at(w, y)
    return t[0].upper() + t[1:]


def around(w, y) -> str:
    return f"around {w.year(y)}" if y is not None and y > 0 else "long before records began"


def _cheap(w, s) -> str:
    t = float(w.geo.temperature[s.cell])
    p = float(w.geo.precipitation[s.cell])
    if p < 450:
        return "mud brick"
    if t < 4:
        return "turf and timber"
    return "wattle and daub"


def district_text(city: dict, d: dict, w, soc, cname: str) -> str:
    s = w.hist.settlements[city["settlement"]]
    culture = w.hist.cultures[s.culture] if s.culture < len(w.hist.cultures) else None
    material = (culture.materials[0] if culture and culture.materials else "timber and stone")
    r = Rng(derive_seed(w.cfg.stage_seed("narrative"), "district", s.id, d["id"]))
    town = tok("settlement", s.id)
    cause = d.get("cause") or {}
    ct = cause.get("type")
    ev = tok("event", cause["event"]) if cause.get("event", -1) is not None and cause.get("event", -1) >= 0 else ""
    parts: list[str] = []
    # why it is there
    if ct == "founding":
        parts.append(f"The oldest part of {town}, where the first settlers built {REASON.get(cause.get('reason'), 'their homes')}"
                     + (f" ({ev})." if ev else "."))
    elif ct == "capital":
        parts.append(f"It grew up around the seat of government after {town} became capital of {tok('country', cause.get('country', -1))} {at(w, d['founded'])}.")
    elif ct == "mine":
        res = RES_WORD.get(cause.get("resource"), "ore")
        word = "wells" if cause.get("resource") == "oil" else "quarries" if cause.get("resource") in ("stone", "marble", "salt") else "mines"
        parts.append(f"It grew up around the {res} {word} opened {at(w, d['founded'])}" + (f", after {ev}." if ev else "."))
    elif ct == "industry":
        parts.append(f"It was laid out {at(w, d['founded'])} for the mills and workshops that came with {ev}." if ev else
                     f"It was laid out {at(w, d['founded'])} for mills and workshops.")
    elif ct == "railway":
        parts.append(f"It grew around the station after the railway reached {town} {at(w, d['founded'])}.")
    elif ct == "harbour":
        parts.append(r.choice([f"It lines the harbour, all quays, warehouses and rope-walks.", f"Ships tie up along its quays, and the town's trade comes ashore here."]))
    elif ct == "faith":
        lm = cause.get("landmark", -1)
        parts.append(f"It surrounds {tok('landmark', lm)}, and much of it belongs to the temple." if lm is not None and lm >= 0 else
                     f"It is the precinct of {tok('religion', cause.get('religion', s.religion))}, crowded with shrines and clergy houses.")
    elif ct == "trade":
        lm = cause.get("landmark", -1)
        parts.append(f"It grew around {tok('landmark', lm)}." if lm is not None and lm >= 0 else
                     r.choice(["Stalls, shops and counting houses crowd its squares.", "Its squares fill with stalls on market days."]))
    elif ct == "learning":
        parts.append(f"It grew around {tok('landmark', cause.get('landmark', -1))}, and students fill its lodgings and taverns.")
    elif ct == "war":
        n = cause.get("battles", 0)
        parts.append(f"It houses the garrison. {town} has seen {n} battles, the first {ev}." if n >= 2 and ev else "It houses the garrison and its stores.")
    elif ct == "river":
        lm = cause.get("landmark", -1)
        parts.append("It stretches along the riverbank" + (f" on either side of {tok('landmark', lm)}." if lm is not None and lm >= 0 else
                                                          ", with mills, tanneries and wharves."))
    elif ct == "crafts":
        parts.append(r.choice(["It is where the town's craftsfolk live and work, each lane given to a trade.",
                               "Workshops open onto every lane, and the noise of hammers and looms never stops."]))
    elif ct == "migration":
        k = cause.get("kind", "")
        adj = tok("culture", d.get("culture", s.culture), "adj")
        if k in ("refugees", "war_refugees"):
            parts.append(f"It was settled by refugees who fled here after {ev}." if ev else "It was settled by refugees.")
        elif k == "economic":
            parts.append(f"It was settled by {adj} newcomers who came looking for work.")
        elif k in ("faithful", "persecuted"):
            parts.append(f"It was settled by {adj} families who came to keep their faith after {ev}." if ev else f"It was settled by {adj} families keeping their faith.")
        else:
            parts.append(f"It was settled by {adj} newcomers" + (f" after {ev}." if ev else "."))
        if d.get("share"):
            parts.append(f"Their community is now about {round(d['share'] * 100)}% of the town.")
    elif ct == "growth":
        who = f" on the orders of {tok('figure', cause['figure'])}" if cause.get("figure", -1) >= 0 else ""
        parts.append(f"It was laid out{who} {at(w, d['founded'])}, when the town grew from about {cause.get('from', 0):,} to {cause.get('to', 0):,} "
                     f"people in a single lifetime.")
    elif ct == "prosperity":
        parts.append(f"It filled with the houses of the rich during {ev}." if ev else "The rich built here as the town prospered.")
    elif ct == "poverty":
        parts.append("It is where the town's poorest crowd together.")
    elif ct == "sprawl":
        parts.append("It spread out along the roads in recent decades.")
    elif ct == "fields":
        parts.append("Fields, orchards and farmsteads ring the town here.")
    elif ct == "defence":
        parts.append("It is the fortified heart of the town.")
    # how it looks
    look = HOUSING.get(d.get("housing", ""), "").format(m=material, cheap=_cheap(w, s))
    if look and d.get("status") != "abandoned":
        mixed = HOUSING.get(d.get("mixed", ""), "").format(m=material, cheap=_cheap(w, s))
        if mixed and mixed != look:
            parts.append(r.choice([f"Its old {look} now stand among {mixed}.", f"Between the old {look} rise {mixed}."]))
        else:
            parts.append(r.choice([f"Most people live in {look}.", f"Its homes are mostly {look}.", f"{look[0].upper() + look[1:]} line its streets."]))
    # what befell it
    by_type: dict[str, list] = {}
    told = (d.get("decline") or {}).get("event")
    for e in d.get("events", []):
        if e == told:
            continue
        by_type.setdefault(w.hist.events[e].type, []).append(e)
    for et, evs in list(by_type.items())[:3]:
        phrase = {"great_fire": "burned in", "earthquake": "was shaken down in", "flood": "was flooded in", "plague": "was ravaged by",
                  "battle": "was fought over in", "beast_incursion": "was attacked in", "famine": "went hungry in"}.get(et, "suffered")
        noun = {"great_fire": "fires", "earthquake": "earthquakes", "flood": "floods", "plague": "plagues", "battle": "battles",
                "beast_incursion": "attacks", "famine": "famines"}.get(et, "times")
        if len(evs) == 1:
            joined = tok("event", evs[0])
        else:
            more = len(evs) - 1
            joined = f"{tok('event', evs[0])} and {('one' if more == 1 else 'two' if more == 2 else str(more))} later {noun if more > 1 else noun[:-1]}"
        rebuilt = " and was rebuilt" + (" in stone" if et == "great_fire" else "") if d.get("rebuilt_event") in evs else ""
        parts.append(f"It {phrase} {joined}{rebuilt}.")
    # how it is faring
    dec = d.get("decline")
    if dec:
        y = around(w, dec["year"])
        if dec["reason"] in ("mine_exhausted", "oil_ran_dry"):
            res = RES_WORD.get(dec.get("resource"), "ore")
            what = "The wells ran dry" if dec["reason"] == "oil_ran_dry" else f"The {res} gave out"
            if d["status"] == "renewed":
                parts.append(f"{what} {y}. The old workings were swallowed by the growing town, and the pithead is kept as a reminder.")
            elif d["status"] == "abandoned":
                parts.append(f"{what} {y}, and most families left. Roofless cottages and flooded shafts remain, with a few households "
                             f"who would not go.")
            else:
                parts.append(f"{what} {y}. The headframes stand idle, many cottages are empty, and those who stayed get by on odd jobs "
                             f"and charity; the district has struggled ever since.")
        elif dec["reason"] == "industry_closed":
            rev = d.get("revival")
            if d["status"] == "renewed" and rev:
                parts.append(f"The works closed {y} as industry moved elsewhere. {since(w, rev['year'])[0].upper() + since(w, rev['year'])[1:]} the old mills have been "
                             f"turned into lofts, studios and markets, and rents are rising.")
            elif d["status"] == "abandoned":
                parts.append(f"The works closed {y}. Rusting sheds, broken windows and empty streets are what is left.")
            else:
                parts.append(f"The works closed {y}. Boarded-up mills line the streets, and work has been scarce for a generation.")
        elif dec["reason"] == "capital_moved":
            dest = tok("settlement", dec.get("to", -1))
            if d["status"] == "renewed":
                parts.append(f"The court left for {dest} {at(w, dec['year'])}; the old palaces were long ago turned into offices, schools and lodgings.")
            else:
                parts.append(f"The court left for {dest} {at(w, dec['year'])}" + (f" after {tok('event', dec['event'])}" if dec.get("event", -1) >= 0 else "")
                             + ". Its palaces stand half empty, let out room by room, and the quarter has a faded, shabby grandeur.")
        elif dec["reason"] == "plague":
            parts.append(r.choice([f"{tok('event', dec['event'])} emptied whole streets, and the quarter never filled again; many houses still stand empty.",
                                   f"Half its people died in {tok('event', dec['event'])}. Weeds grow in the empty lots, and the survivors' children moved away.",
                                   f"Since {tok('event', dec['event'])} people avoid its streets; rents are low and many doors are boarded up."]))
        elif dec["reason"] == "sack":
            parts.append(f"It was put to the torch in {tok('event', dec['event'])} and never rebuilt; grass grows over the old foundations.")
        elif d["status"] == "ruined":
            parts.append("Nothing lives here now but weeds and birds.")
    if d.get("disaster"):
        parts.append(f"{at_cap(w, d['disaster']['year'])} a collapse killed {d['disaster']['deaths']} miners.")
    if not dec and d.get("status") in ("thriving", "prosperous", "crowded"):
        parts.append(r.choice([f"Today it is {STATUS_PHRASE[d['status']]}.", f"These days it is {STATUS_PHRASE[d['status']]}."]))
    # who lives here
    res = d.get("residents") or []
    if res and soc is not None:
        names = [f"{tok('person', pid)} ({soc.people[pid]['notable'].replace('_', ' ')})" for pid in res[:3]]
        parts.append("Among its people: " + ", ".join(names) + ".")
    return " ".join(parts)


def place_text(city: dict, p: dict, w, soc) -> str:
    T = w.T
    bits: list[str] = []
    k, cat = p["kind"], p["category"]
    cause = p.get("cause") or {}
    if p.get("landmark", -1) is not None and p.get("landmark", -1) >= 0:
        lm = w.hist.landmarks[p["landmark"]]
        bits.append(f"Built {at(w, lm.built)}" + (f" by {tok('figure', lm.builder_figure)}" if lm.builder_figure >= 0 else "")
                    + (f" after {tok('event', lm.cause_event)}" if lm.cause_event >= 0 else "") + ".")
        if lm.status != "standing" and lm.status_event >= 0:
            bits.append(f"{lm.status.capitalize()} in {tok('event', lm.status_event)}.")
    elif k == "city_walls":
        wl = city.get("walls") or {}
        bits.append(f"Raised {at(w, wl.get('built', p['founded']))}.")
        if wl.get("breached"):
            bits.append(f"Breached in {tok('event', wl['breached'][0])}.")
        if wl.get("status") == "demolished":
            bits.append(f"Pulled down {at(w, wl['demolished'])} to make room for the growing town; a boulevard follows their line.")
        elif wl.get("status") == "fragments":
            bits.append("Only fragments survive among later buildings.")
    elif k == "gate":
        bits.append(f"Where the road to {tok('settlement', p.get('toward', -1))} leaves the town.")
    elif k == "statue":
        who = tok("figure", p.get("figure", -1))
        bits.append(f"Erected {at(w, p['founded'])} in honour of {who}, " + ("founder of the town." if p.get("honours") == "founder" else "who ruled here."))
    elif k in ("siege_memorial", "battle_memorial", "plague_column", "disaster_memorial", "war_memorial", "independence_monument"):
        bits.append(f"Remembers {tok('event', p.get('event', -1))}; set up {at(w, p['founded'])}.")
    elif k == "square" and p.get("event", -1) >= 0:
        bits.append(f"Named for {tok('event', p['event'])}.")
    elif k == "mine_memorial":
        ds = p.get("disaster") or {}
        bits.append(f"Remembers the {ds.get('deaths', 'many')} miners killed in the collapse {at(w, ds.get('year', p['founded']))}.")
    elif k in ("mine", "quarry", "oil_field"):
        res = RES_WORD.get(p.get("resource"), "ore")
        bits.append(f"Worked for {res} {frm(w, p['founded'])}" + (f" until {w.year(p['closed'])}." if p.get("closed") and p["closed"] > 0 else " until long ago." if p.get("closed") else "."))
    elif p.get("family", -1) is not None and p.get("family", -1) >= 0:
        bits.append(f"The seat of {tok('family', p['family'])}.")
    elif p.get("firm", -1) is not None and p.get("firm", -1) >= 0:
        bits.append(f"Headquarters {since(w, p['founded'])}" + (f", founded by {tok('figure', p['figure'])}." if p.get("figure", -1) >= 0 else "."))
    elif cause.get("event", -1) is not None and cause.get("event", -1) >= 0:
        bits.append(f"Founded {at(w, p['founded'])} after {tok('event', cause['event'])}.")
    else:
        flavour = FLAVOUR.get(k)
        r = Rng(derive_seed(w.cfg.stage_seed("narrative"), "place", city["settlement"], p["id"]))
        bits.append(((r.choice(flavour) + " " if flavour else "") + (f"{since(w, p['founded'])[0].upper() + since(w, p['founded'])[1:]}." if p["founded"] > 0 else "")).strip())
    if p.get("plague_pits", -1) is not None and p.get("plague_pits", -1) >= 0:
        bits.append(f"Its plague pits hold the dead of {tok('event', p['plague_pits'])}.")
    if p.get("person", -1) is not None and p.get("person", -1) >= 0 and soc is not None:
        who = soc.people[p["person"]]
        verb = "Run by" if cat == "business" else "Kept by" if k in ("lighthouse",) else "In the charge of"
        bits.append(f"{verb} {tok('person', who['id'])}.")
    if p["status"] == "closed" and p.get("closed"):
        bits.append(f"Closed {since(w, p['closed'])}.")
    elif p["status"] == "converted":
        bits.append(f"Now a {p.get('converted', 'place put to other use')}" + (f", since its closure {at(w, p['closed'])}." if p.get("closed") and p["closed"] > 0 else "."))
    elif p["status"] == "ruined":
        bits.append("In ruins.")
    return " ".join(b for b in bits if b)


def history_line(city: dict, h: dict, w, cn: dict) -> str:
    town = tok("settlement", city["settlement"])
    k = h["kind"]
    ev = tok("event", h["event"]) if h.get("event", -1) is not None and h.get("event", -1) >= 0 else ""
    dname = lambda i: (cn.get("districts") or [{}] * 99)[i].get("name", "a new quarter") if i is not None and i >= 0 and i < len(cn.get("districts") or []) else "a new quarter"
    if k == "founded":
        who = f" by {tok('figure', h['figure'])}" if h.get("figure", -1) >= 0 else ""
        return f"{town} is founded{who}" + (f" ({ev})." if ev else ".")
    if k == "changed_hands":
        return f"{town} passes to {tok('country', h['country'])}" + (f" after {ev}." if ev else ".")
    if k == "joined":
        return f"{town} becomes part of {tok('country', h['country'])}" + (f" ({ev})." if ev else ".")
    if k == "independent":
        return f"{town} slips out of the hands of {tok('country', h['previous'])}" + (f" ({ev})." if ev else ".")
    if k == "capital":
        return f"{town} becomes capital of {tok('country', h['country'])}."
    if k == "walls_built":
        return "Walls are raised around the town."
    if k == "walls_breached":
        return f"The walls are breached in {ev}."
    if k == "walls_demolished":
        return "The old walls are pulled down to make room for the growing town."
    if k == "district_founded":
        d = city["districts"][h["district"]]
        what = {"mine": "around the new mines", "industry": "for the new mills", "railway": "around the new station",
                "migration": "by newcomers", "growth": "as the town outgrows its old streets", "capital": "around the seat of government",
                "prosperity": "as the rich build new houses", "poverty": "as the poor crowd in", "sprawl": "as the town spreads along its roads",
                "faith": "around the temple", "trade": "around the market", "learning": "around the new seat of learning",
                "war": "for the garrison", "harbour": "along the harbour", "river": "along the river", "crafts": "for the craftsfolk",
                "fields": "among the fields", "defence": "on the high ground"}.get(h.get("cause"), "")
        return f"{dname(h['district'])} grows up {what}" + (f" after {ev}." if ev and h.get("cause") in ("mine", "industry", "migration") else ".")
    if k == "decline":
        reason = {"mine_exhausted": "the mine is worked out", "oil_ran_dry": "the oil runs dry", "industry_closed": "the works close",
                  "sack": "it is sacked", "capital_moved": "the court moves away", "plague": "plague empties its streets"}.get(h.get("reason"), "it declines")
        return f"{dname(h['district'])} falls on hard times: {reason}" + (f" ({ev})." if ev else ".")
    if k == "revival":
        return f"{dname(h['district'])} finds new life" + (" as the old mills are converted." if h.get("reason") == "converted" else " as the town grows over it.")
    if k == "mine_disaster":
        return f"A collapse in the mines of {dname(h['district'])} kills {h['deaths']} miners."
    if k == "railway":
        return f"The railway reaches {town}."
    if k == "facility_founded":
        pn = (cn.get("places") or [{}] * 999)[h["place"]].get("name", "a new institution") if h["place"] < len(cn.get("places") or []) else "a new institution"
        return f"{pn[0].upper() + pn[1:]} is founded after {ev}."
    if k == "family":
        return f"{tok('family', h['family'])} is established here."
    if k == "milestone":
        word = {"town": "a town", "city": "a city", "great_city": "a great city"}[h["rank"]]
        return f"{town} grows into {word} of some {h['population']:,} people."
    if k == "peak":
        return f"{town} reaches its peak of about {h['population']:,} people."
    if k == "ruined":
        return f"{town} is abandoned" + (f" after {ev}." if ev else ".")
    if k == "event" and ev:
        et = w.hist.events[h["event"]].type
        where = f" in {dname(h['district'])}" if h.get("district", -1) is not None and h.get("district", -1) >= 0 and h["district"] < len(cn.get("districts") or []) else ""
        return {"battle": f"{ev} is fought at the town{where}.", "plague": f"{ev} strikes the town, worst{where or ' in the poorer streets'}.",
                "famine": f"Hunger: {ev}.", "great_fire": f"{ev} sweeps through the town{where}.",
                "earthquake": f"{ev} shakes the town{where}.", "flood": f"{ev} floods the town{where}.",
                "beast_incursion": f"{ev}: beasts attack the town.", "discovery": f"{ev} brings prospectors flocking.",
                "landmark_built": f"{ev}.", "landmark_rebuilt": f"{ev}.", "treaty": f"{ev} is signed here.",
                "work": f"{ev} is completed here.", "religion_founded": f"{ev}: a new faith is preached here.",
                "economic_crisis": f"{ev} hits the town's merchants.", "golden_age": f"{ev} brings the town wealth.",
                "revolt": f"{ev} breaks out here.", "secession": f"{ev}.", "polity_founded": f"{ev}.", "capital_moved": f"{ev}."
                }.get(et, f"{ev}.")
    return ""


def overview_text(city: dict, w, cn: dict) -> str:
    s = w.hist.settlements[city["settlement"]]
    town = tok("settlement", s.id)
    owner = s.owners[-1][0]
    tp = TYPE_PHRASE.get(city["type"], "a town").format(c=tok("country", owner) if owner >= 0 else "its people")
    parts = []
    if city["type"] == "ruins":
        parts.append(f"{town} was {tp[2:] if tp.startswith('a ') else tp}, home to some {city['peak'][1]:,} people at its height.")
    else:
        parts.append(f"{town} is {tp}, home to about {int(s.population):,} people in {len(city['districts'])} "
                     f"{'districts' if len(city['districts']) != 1 else 'district'}.")
    parts.append(LAYOUT_PHRASE.get(city["layout"], ""))
    wl = city.get("walls")
    if wl:
        parts.append({"standing": "Its walls still stand.", "fragments": "Fragments of its old walls survive.",
                      "demolished": "Its walls came down long ago; a boulevard follows their line."}.get(wl["status"], ""))
    down = [d for d in city["districts"] if d.get("decline") and d["status"] in ("declining", "abandoned")]
    up = [d for d in city["districts"] if d["status"] in ("thriving", "renewed")]
    names = cn.get("districts") or []
    if down:
        d = down[0]
        nm = names[d["id"]]["name"] if d["id"] < len(names) else "One quarter"
        why = {"mine_exhausted": "its mine closed", "oil_ran_dry": "its wells ran dry", "industry_closed": "its works closed",
               "capital_moved": "the court moved away", "plague": "the plague"}.get(d["decline"]["reason"], "it fell")
        parts.append(f"{nm} has never recovered since {why}.")
    if up and city["trend"] == "growing":
        d = up[0]
        nm = names[d["id"]]["name"] if d["id"] < len(names) else "The newer quarters"
        parts.append(f"{nm} is where the town is growing fastest.")
    if city["trend"] == "declining" and city["type"] != "ruins":
        parts.append(f"It has lost people over the last century; its peak was about {city['peak'][1]:,} {at(w, city['peak'][0])}.")
    return " ".join(x for x in parts if x)


def city_text(cit, w, names, soc) -> dict:
    out = {}
    N = names.data.get("cities", {})
    for city in cit.cities:
        sid = city["settlement"]
        cn = N.get(str(sid), {})
        out[str(sid)] = {
            "overview": overview_text(city, w, cn),
            "districts": [district_text(city, d, w, soc, cn) for d in city["districts"]],
            "places": [place_text(city, p, w, soc) for p in city["places"]],
            "history": [history_line(city, h, w, cn) for h in city["history"]],
        }
    return out
