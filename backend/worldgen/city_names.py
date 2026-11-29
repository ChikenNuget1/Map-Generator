"""Names for city districts, places and streets.

Districts are named in the town's own language (with a gloss), or after the people who came to live there, or after the
ruler who laid them out. Inns and taverns carry native sign-names, shops their owners' names, factories their firms' or
families' names, facilities the ruler or patron of their founding or the quarter they serve, and streets honour the
town's founders, rulers, victories, peace treaties and neighbouring towns.
"""
from __future__ import annotations

from .culture.language import GLOSS
from .model import tok
from .rng import Rng, derive_seed

DISTRICT_CONCEPTS = {
    "village_centre": [["green"], ["well", "yard"], ["old", "hearth"]], "farmsteads": [["field"], ["meadow", "end"], ["low", "field"]],
    "old_town": [["old", "town"], ["first", "hearth"], ["old", "wall"]], "citadel": [["high", "fort"], ["stone", "hill"], ["king", "hill"]],
    "palace": [["king", "hill"], ["crown", "yard"], ["high", "court"]], "temple": [["holy", "gate"], ["temple", "hill"], ["bell", "yard"]],
    "harbour": [["harbor"], ["ship", "quay"], ["salt", "side"]], "riverside": [["river", "side"], ["ford"], ["bridge", "end"]],
    "market": [["market"], ["coin", "square"], ["cloth", "hall"]], "craft": [["hammer", "row"], ["smoke", "lane"], ["loom", "row"]],
    "merchant": [["gold", "row"], ["silk", "street"], ["coin", "hill"]], "wealthy": [["high", "garden"], ["rose", "hill"], ["white", "court"]],
    "mining": [["ore", "hill"], ["pit", "row"], ["black", "hill"]], "industrial": [["smoke", "yard"], ["iron", "field"], ["mill", "end"]],
    "station": [["iron", "road"], ["new", "gate"]], "university": [["book", "hill"], ["scholar", "yard"]],
    "garrison": [["shield", "yard"], ["spear", "field"]], "government": [["law", "square"], ["council", "hill"]],
    "workers": [["red", "row"], ["hammer", "field"], ["low", "town"]], "slum": [["mud", "end"], ["rag", "lane"], ["low", "marsh"]],
    "refugee": [["new", "camp"], ["far", "field"]], "new_town": [["new", "town"]], "suburb": [["green", "field"], ["oak", "meadow"], ["far", "garden"]],
    "outskirts": [["field", "end"], ["far", "field"]], "ruined": [["burnt", "wall"], ["old", "stone"], ["ash", "field"]],
}
LABEL = {
    "well": "Well", "fountain": "Fountain", "aqueduct": "Aqueduct", "cistern": "Cistern", "waterworks": "Waterworks",
    "bathhouse": "Baths", "granary": "Granary", "infirmary": "Infirmary", "hospital": "Hospital", "temple_school": "Temple School",
    "school": "School", "library": "Library", "gaol": "Gaol", "prison": "Prison", "courthouse": "Courthouse", "town_hall": "Town Hall",
    "guildhall": "Guildhall", "fire_watch": "Fire Watch", "fire_station": "Fire Station", "watch_house": "Watch House",
    "police_station": "Police Station", "post_office": "Post Office", "railway_station": "Station", "customs_house": "Customs House",
    "theatre": "Theatre", "amphitheatre": "Amphitheatre", "park": "Park", "cemetery": "Cemetery", "power_station": "Power Station",
    "tram_depot": "Tram Depot", "caravanserai": "Caravanserai", "barracks": "Barracks", "orphanage": "Orphanage",
    "almshouse": "Almshouse", "relief_hall": "Relief Hall", "union_hall": "Union Hall", "market_hall": "Market Hall",
    "harbour_office": "Harbour Office", "shrine": "Shrine", "mint": "Mint", "treasury": "Treasury", "central_bank": "Central Bank",
    "inn": "Inn", "tavern": "Tavern", "cafe": "Café", "bakery": "Bakery", "smithy": "Smithy", "workshop": "Workshop",
    "tannery": "Tannery", "pottery": "Pottery", "weavers_hall": "Weavers' Hall", "brewery": "Brewery", "mill": "Mill",
    "apothecary": "Apothecary", "chandlery": "Chandlery", "fish_market": "Fish Market", "warehouse": "Warehouse",
    "shipyard": "Shipyard", "counting_house": "Counting House", "bank": "Bank", "coffee_house": "Coffee House",
    "department_store": "Department Store", "cinema": "Cinema", "hotel": "Hotel", "pawnshop": "Pawnshop",
    "market_stalls": "Market", "printing_press": "Press", "caravan_yard": "Caravan Yard", "scrapyard": "Scrapyard",
    "mine": "Mine", "quarry": "Quarry", "oil_field": "Oil Field", "factory": "Works", "trading_house": "Trading House",
    "company_office": "Offices", "shipping_office": "Shipping Office", "exchange_house": "Exchange", "trading_post": "Store",
    "statue": "Statue", "siege_memorial": "Siege Memorial", "battle_memorial": "Battle Memorial", "plague_column": "Plague Column",
    "disaster_memorial": "Memorial", "war_memorial": "War Memorial", "independence_monument": "Independence Monument",
    "square": "Square", "mine_memorial": "Miners' Memorial", "city_walls": "Walls", "gate": "Gate",
    "palace_residence": "Palace", "castle": "Castle", "mansion": "House", "townhouse_residence": "House",
}
SIGN_ADJ = ["red", "white", "black", "golden", "silver", "green", "old", "blue", "crooked", "laughing", "drowned", "lame", "jolly"]
SIGN_NOUN = ["stag", "boar", "wolf", "bear", "swan", "ship", "anchor", "crown", "lamb", "horse", "hart", "pike", "bell", "key",
             "plough", "lantern", "barrel", "goat", "raven", "rose"]
FACILITY_ADJ = ["bright", "high", "new", "old", "north", "south", "east", "west", "great", "little", "green", "stone"]
DISTRICT_ADJ = ["north", "south", "east", "west", "upper", "lower", "little", "long", "broad", "red", "white", "black", "ash", "oak"]
# chance combinations of syllables that spell famous real places would break the spell
REAL_PLACES = {"boston", "london", "paris", "berlin", "rome", "moscow", "madrid", "vienna", "prague", "dublin", "oslo", "kyoto",
               "tokyo", "osaka", "lima", "cairo", "delhi", "dallas", "denver", "austin", "york", "milan", "turin", "naples",
               "athens", "sparta", "troy", "lisbon", "porto", "sydney", "perth", "darwin", "toronto", "chicago", "seattle",
               "houston", "detroit", "phoenix", "orlando", "miami", "atlanta", "texas", "china", "india", "japan", "korea",
               "france", "spain", "italy", "kenya", "ghana", "mali", "chad", "peru", "chile", "cuba", "malta", "crete",
               "bali", "java", "seoul", "busan", "nagoya", "kobe", "accra", "lagos", "dakar", "tunis", "baghdad", "tehran",
               "kabul", "dubai", "doha", "riga", "minsk", "kiev", "kyiv", "sofia", "zurich", "geneva", "bern", "basel",
               "lyon", "nice", "bordeaux", "hamburg", "munich", "bonn", "essen", "leeds", "bristol", "oxford", "cambridge",
               "bath", "derby", "hull", "dover", "salem", "camden", "nara", "hanoi", "manila", "jakarta", "lahore", "agra"}


def city_names(cit, out: dict, lang, hist, seed: int, setting) -> None:
    S = hist.settlements
    sett = out["settlements"]
    figs = out["figures"]
    cult = out["cultures"]
    fams = out.get("families", {})
    firms = out.get("firms", {})
    cities_out = out["cities"]

    def fig_short(fid: int) -> str:
        f = figs.get(str(fid), {})
        return f.get("short") or f.get("given") or "the Founder"

    for city in cit.cities:
        sid = city["settlement"]
        s = S[sid]
        L = lang(s.culture)
        rng = Rng(derive_seed(seed, "citynames", sid))
        town = sett.get(str(sid), {}).get("name", "the town")
        used: set[str] = {town}
        d_out = []
        for d in city["districts"]:
            kind = d["kind"]
            cause = d.get("cause") or {}
            if kind == "foreign" and str(d.get("culture")) in cult:
                adj = cult[str(d["culture"])]["adjective"]
                name, native, gloss = f"the {adj} Quarter", None, None
            elif kind == "new_town" and cause.get("figure", -1) >= 0 and rng.random() < 0.45:
                given = figs.get(str(cause["figure"]), {}).get("given", "")
                native = (given + L.morpheme("town")) if given else L.compound(["new", "town"])
                name, gloss = native, f"{given}'s town" if given else "new town"
            else:
                options = DISTRICT_CONCEPTS.get(kind, [["quarter"]])
                concepts = list(options[rng.randint(0, len(options) - 1)])
                if kind not in ("old_town", "harbour", "market") and rng.random() < 0.45:
                    concepts = [rng.choice(DISTRICT_ADJ)] + concepts[-1:]     # each town words its quarters its own way
                native = L.compound(concepts)
                tries = 0
                while (native in used or native.lower() in REAL_PLACES) and tries < 6:
                    concepts = [rng.choice(FACILITY_ADJ)] + concepts[-1:]
                    native = L.compound(concepts)
                    tries += 1
                name, gloss = native, " ".join(GLOSS.get(c, c) for c in concepts)
            k = 0
            base = name
            while name in used and k < 6:
                name = f"{['Upper', 'Lower', 'Outer', 'New', 'Little', 'Far'][k]} {base}"
                k += 1
            used.add(name)
            d_out.append({"name": name, "native": native, "gloss": gloss})
        p_out = []
        for p in city["places"]:
            kind, cat = p["kind"], p["category"]
            label = LABEL.get(kind, kind.replace("_", " ").title())
            dname = d_out[p["district"]]["name"] if p["district"] < len(d_out) else town
            name, gloss = None, None
            if p.get("landmark", -1) >= 0 and str(p["landmark"]) in out.get("landmarks", {}):
                name = out["landmarks"][str(p["landmark"])]["name"]
            elif kind == "city_walls":
                name = f"the walls of {town}"
            elif kind == "gate":
                other = sett.get(str(p.get("toward", -1)), {}).get("name")
                name = f"the {other} Gate" if other else "the Old Gate"
            elif kind == "statue":
                name = f"Statue of {figs.get(str(p.get('figure', -1)), {}).get('name', 'the Founder')}"
            elif kind in ("siege_memorial", "battle_memorial", "plague_column", "disaster_memorial", "war_memorial",
                          "independence_monument") and p.get("event", -1) >= 0:
                name = f"{label} of {tok('event', p['event'])}" if kind != "plague_column" else f"the Plague Column of {tok('event', p['event'])}"
            elif kind == "square":
                name = f"Revolution Square" if p.get("honours") == "revolution" else f"{dname} Square"
            elif kind == "mine_memorial":
                name = f"the {dname} Miners' Memorial"
            elif p.get("firm", -1) >= 0 and str(p["firm"]) in firms:
                name = firms[str(p["firm"])]["name"]
            elif p.get("family", -1) >= 0 and str(p["family"]) in fams:
                fam = fams[str(p["family"])]["name"]
                name = {"palace_residence": f"the {fam} Palace", "castle": f"Castle {fam}", "mansion": f"{fam} House",
                        "townhouse_residence": f"the {fam} House"}.get(kind, f"{fam} House")
            elif kind in ("inn", "tavern"):
                a, n = rng.choice(SIGN_ADJ), rng.choice(SIGN_NOUN)
                native = L.compound([a, n])
                name, gloss = f"the {native}", f"the {a.title()} {n.title()}"
            elif cat == "business" and p.get("person", -1) >= 0 and kind not in ("mine", "quarry", "oil_field"):
                pn = out.get("people", {}).get(str(p["person"]), {})
                name = f"{pn.get('given', 'Old')}'s {label}" if kind != "factory" else f"{pn.get('family_name', pn.get('given', ''))} {label}"
            elif kind in ("mine", "quarry", "oil_field"):
                concepts = [rng.choice(["deep", "black", "old", "red", "king", "new"]), "pit"]
                native = L.compound(concepts)
                name, gloss = f"the {native} {label}", " ".join(GLOSS.get(c, c) for c in concepts)
            elif kind == "factory":
                concepts = [rng.choice(["iron", "smoke", "star", "sun", "river", "steam"]), "mill"]
                native = L.compound(concepts)
                name, gloss = f"the {native} {label}", " ".join(GLOSS.get(c, c) for c in concepts)
            elif cat == "facility":
                cause = p.get("cause") or {}
                year = p["founded"]
                ruler = _ruler_at(hist, s.owners[-1][0], year)
                roll = rng.random()
                if kind in ("hospital", "infirmary", "school", "library", "theatre", "park", "almshouse", "orphanage") and ruler >= 0 and roll < 0.35:
                    name = f"the {fig_short(ruler)} {label}"
                elif roll < 0.7 and kind not in ("well", "shrine", "cemetery", "railway_station"):
                    name = f"the {dname} {label}"
                elif kind == "railway_station":
                    name = f"{town} {label}" if p["district"] == 0 or rng.random() < 0.6 else f"{dname} {label}"
                else:
                    a = rng.choice(FACILITY_ADJ)
                    native = L.compound([a, {"well": "well", "shrine": "holy", "cemetery": "rest"}.get(kind, "house")])
                    name, gloss = f"the {native} {label}" if kind not in ("well", "shrine") else f"the {native}", None
            else:
                name = f"the {dname} {label}"
            n = 2
            base = name
            while name in used and n < 9:
                name = f"{base} ({['', '', 'Upper', 'Lower', 'New', 'Old', 'Little', 'Great', 'Second'][n]})" if not base.startswith("the walls") else base
                n += 1
            used.add(name)
            p_out.append({"name": name, "gloss": gloss} if gloss else {"name": name})
        s_out = []
        for st in city["streets"]:
            ns = st["namesake"]
            kind = st["kind"]
            word = {"high_street": "", "quay": "", "avenue": "Avenue", "street": "Street", "road": "Road", "boulevard": ""}.get(kind, "Street")
            if kind == "high_street":
                native = L.compound(["high", "street"])
                name, gloss = native, "high street"
            elif kind == "quay":
                native = L.compound(["harbor" if city["districts"][st["district"]]["kind"] == "harbour" else "river", "street"])
                name, gloss = native, "the quay"
            elif kind == "boulevard":
                native = L.compound(["wall", "way"])
                name, gloss = f"the {native}", "wall way"
            elif ns.get("type") == "figure":
                name, gloss = f"{fig_short(ns['id'])} {word}", None
            elif ns.get("type") == "event":
                ev = hist.events[ns["id"]]
                at = ev.location["id"] if ev.location and ev.location.get("kind") == "settlement" else None
                place = sett.get(str(at), {}).get("name") if at is not None else None
                name = f"{place} {word}" if place and ev.type == "battle" else f"{place or 'Concord'} Peace {word}" if ev.type == "treaty" else f"Victory {word}"
                gloss = None
            elif ns.get("type") == "settlement":
                name, gloss = f"{sett.get(str(ns['id']), {}).get('name', 'Far')} {word}", None
            else:
                name, gloss = f"Old {word}", None
            if name in used:
                name = f"{name} {['North', 'South', 'East', 'West'][st['id'] % 4]}"
            used.add(name)
            s_out.append({"name": name, "gloss": gloss} if gloss else {"name": name})
        cities_out[str(sid)] = {"districts": d_out, "places": p_out, "streets": s_out}


def _ruler_at(hist, cid: int, year: int) -> int:
    if cid < 0:
        return -1
    for fid, y0, y1, *_ in hist.countries[cid].rulers:
        if y0 <= year and (y1 is None or y1 >= year):
            return fid
    return -1
