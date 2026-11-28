"""Economy: goods, sectors, prices, trade flows, state finances, currencies, living standards and firms.

Everything is derived from the present snapshot and the historical ledger:

* **Production** comes from the resources inside a country's borders and the workers available to
  work them; manufactures need inputs the country makes or can buy.
* **Demand** comes from population (food), wealth (luxuries), industry (metals and energy) and armies
  (strategic goods). World prices follow the world balance of demand and supply; local prices add
  shortages, gluts and transport.
* **Trade** fills each importer's shortfall from exporters with surplus, by distance, relations and
  established trade partnerships; states at war or hostile do not trade.
* **Sectors** split the workforce into farming, extraction, manufacturing, trade, services and the
  army; their value added is scaled to the country's output so every figure agrees with the profile.
* **Finances**: taxes follow the shape of the economy and the form of government; spending follows the
  army, the court, roads and (in modern eras) welfare. **Debt** is the residue of the wars, crises,
  defaults and golden ages a state lived through.
* **Currencies** take their regime from the era and their value from prices, debasements and debt.
* **Firms** are the trading houses founded by merchants in history, the guilds of craft towns, the
  companies of industrial economies and each state's mint, treasury or central bank.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict

from .model import tok
from .resources import RESOURCES
from .rng import Rng
from .settings import GOVERNMENTS, TECH

SECTORS = ["agriculture", "extraction", "manufacturing", "trade", "services", "military"]
SECTOR_LABEL = {"agriculture": "Farming and fishing", "extraction": "Mining and forestry",
                "manufacturing": "Crafts and manufacturing", "trade": "Trade and transport",
                "services": "Services and administration", "military": "Armed forces"}

AGRI = {"grain", "rice", "livestock", "horses", "fish", "wine", "spices", "cotton", "wool", "silk", "dyes",
        "biotech_flora"}
FOOD = ("grain", "rice", "livestock", "fish")

# manufactured goods: label, base value, input families, eras
MANUFACTURES: dict[str, tuple[str, float, tuple[str, ...]]] = {
    "tools": ("Tools and hardware", 2.0, ("metal",)),
    "cloth": ("Cloth and garments", 1.8, ("fibre",)),
    "arms": ("Arms and armour", 2.4, ("metal",)),
    "ships": ("Ships", 3.0, ("timber",)),
    "machinery": ("Machinery", 3.2, ("metal", "energy")),
    "vehicles": ("Vehicles", 3.4, ("metal", "energy")),
    "electronics": ("Electronics", 3.6, ("rare", "metal")),
    "chemicals": ("Chemicals", 2.6, ("energy",)),
    "enchanted": ("Enchanted wares", 3.5, ("exotic",)),
}
INPUTS = {"metal": ("iron", "copper", "tin", "scrap", "salvage"), "fibre": ("wool", "cotton", "silk"),
          "timber": ("timber", "witchwood"), "energy": ("coal", "oil", "uranium", "aether_gas", "helium_ice"),
          "rare": ("rare_earths", "exotic_crystals", "salvage"),
          "exotic": ("aether_crystals", "moonsilver", "witchwood", "exotic_crystals", "biotech_flora")}
TECH_MANUFACTURES = {
    "ancient": ["tools", "cloth", "arms", "ships"], "medieval": ["tools", "cloth", "arms", "ships"],
    "early_modern": ["tools", "cloth", "arms", "ships"],
    "industrial": ["tools", "cloth", "arms", "ships", "machinery"],
    "modern": ["cloth", "machinery", "vehicles", "electronics", "chemicals", "arms", "ships"],
    "future": ["machinery", "vehicles", "electronics", "arms", "ships"],
    "post_collapse": ["tools", "arms", "cloth"],
}

# share of output spent on each category of goods, by technology
SPEND = {
    "ancient": {"food": 0.42, "material": 0.07, "metal": 0.04, "energy": 0.0, "luxury": 0.03, "precious": 0.02,
                "strategic": 0.02, "exotic": 0.02, "manufactured": 0.10},
    "medieval": {"food": 0.40, "material": 0.07, "metal": 0.05, "energy": 0.0, "luxury": 0.035, "precious": 0.02,
                 "strategic": 0.02, "exotic": 0.02, "manufactured": 0.12},
    "early_modern": {"food": 0.34, "material": 0.07, "metal": 0.05, "energy": 0.005, "luxury": 0.04,
                     "precious": 0.025, "strategic": 0.02, "exotic": 0.02, "manufactured": 0.15},
    "industrial": {"food": 0.22, "material": 0.06, "metal": 0.07, "energy": 0.05, "luxury": 0.03, "precious": 0.02,
                   "strategic": 0.02, "exotic": 0.02, "manufactured": 0.22},
    "modern": {"food": 0.04, "material": 0.03, "metal": 0.035, "energy": 0.05, "luxury": 0.012, "precious": 0.01,
               "strategic": 0.02, "exotic": 0.01, "manufactured": 0.20},
    "future": {"food": 0.03, "material": 0.02, "metal": 0.03, "energy": 0.05, "luxury": 0.012, "precious": 0.01,
               "strategic": 0.03, "exotic": 0.03, "manufactured": 0.22},
    "post_collapse": {"food": 0.50, "material": 0.08, "metal": 0.04, "energy": 0.03, "luxury": 0.01,
                      "precious": 0.01, "strategic": 0.04, "exotic": 0.0, "manufactured": 0.08},
}
CATEGORY_OF = {"food": "food", "material": "material", "metal": "metal", "energy": "energy", "luxury": "luxury",
               "precious": "precious", "strategic": "strategic", "exotic": "exotic"}

PARTICIPATION = {"ancient": 0.42, "medieval": 0.42, "early_modern": 0.43, "industrial": 0.46, "modern": 0.50,
                 "future": 0.50, "post_collapse": 0.45}
AGRI_BASE = {"ancient": 0.80, "medieval": 0.74, "early_modern": 0.64, "industrial": 0.40, "modern": 0.07,
             "future": 0.04, "post_collapse": 0.68}
MANU_BASE = {"ancient": 0.05, "medieval": 0.07, "early_modern": 0.10, "industrial": 0.24, "modern": 0.17,
             "future": 0.12, "post_collapse": 0.06}
SERV_BASE = {"ancient": 0.04, "medieval": 0.05, "early_modern": 0.07, "industrial": 0.12, "modern": 0.50,
             "future": 0.62, "post_collapse": 0.05}
SECTOR_PRODUCTIVITY = {"agriculture": 1.0, "extraction": 1.5, "manufacturing": 2.0, "trade": 2.2,
                       "services": 1.8, "military": 1.0}
TAX_TAKE = {"ancient": 0.06, "medieval": 0.07, "early_modern": 0.10, "industrial": 0.13, "modern": 0.32,
            "future": 0.34, "post_collapse": 0.05}
GOV_TAX = {"absolute_monarchy": 0.02, "empire": 0.02, "theocracy": 0.01, "merchant_republic": -0.01,
           "one_party_state": 0.06, "military_junta": 0.02, "commune": 0.10, "corporate_state": -0.05,
           "tribal_confederation": -0.02, "chiefdom": -0.02, "warlord_state": 0.03, "technocracy": 0.03,
           "federal_republic": 0.0, "republic": 0.0}
GINI = {"chiefdom": 0.34, "tribal_confederation": 0.30, "city_state": 0.45, "feudal_monarchy": 0.55,
        "principality": 0.52, "empire": 0.56, "absolute_monarchy": 0.56, "constitutional_monarchy": 0.42,
        "theocracy": 0.50, "merchant_republic": 0.50, "oligarchy": 0.58, "republic": 0.40, "federal_republic": 0.38,
        "one_party_state": 0.36, "military_junta": 0.54, "magocracy": 0.55, "colonial_administration": 0.58,
        "technocracy": 0.40, "corporate_state": 0.60, "warlord_state": 0.60, "commune": 0.28,
        "remnant_republic": 0.44}
MONARCHIES = {"feudal_monarchy", "principality", "empire", "absolute_monarchy", "constitutional_monarchy"}
BASE_INFLATION = {"ancient": 0.5, "medieval": 0.6, "early_modern": 1.2, "industrial": 1.5, "modern": 2.5,
                  "future": 2.0, "post_collapse": 7.0}
PREMODERN = {"ancient", "medieval", "early_modern", "post_collapse"}
CRAFTS = {"cloth": "Weavers", "tools": "Smiths", "arms": "Armourers", "ships": "Shipwrights",
          "enchanted": "Enchanters"}
INDUSTRY_SECTOR = {"grain farming": "agriculture", "rice cultivation": "agriculture", "herding": "agriculture",
                   "fishing": "agriculture", "viticulture": "agriculture", "forestry": "extraction"}


def good_info(g: str) -> tuple[str, str, float]:
    """label, category, base value."""
    if g in MANUFACTURES:
        label, value, _ = MANUFACTURES[g]
        return label, "manufactured", value
    label, cat, value, _ = RESOURCES[g]
    return label, cat, value


def _r(x: float, digits: int = 3) -> float:
    """Round to a few significant figures (keeps payloads small and numbers honest)."""
    if x == 0 or not math.isfinite(x):
        return 0.0
    return round(x, max(0, digits - 1 - int(math.floor(math.log10(abs(x))))))


def build_economy(hist, stats: dict, sett_stats: dict, provinces: list, relations: list, trade_routes: list,
                  geo, era, setting, T: int, rng: Rng) -> dict:
    tech = era.tech
    S = hist.settlements
    C = hist.countries
    cids = sorted(stats)
    if not cids:
        return {}
    spend = SPEND[tech]
    pts = geo.mesh.points
    spacing = geo.mesh.spacing

    # ------------------------------------------------------------ goods in this world
    raw_goods = sorted({g for st in stats.values() for g in st["production"]})
    exotic_world = any(RESOURCES[g][1] == "exotic" for g in raw_goods)
    manufactures = list(TECH_MANUFACTURES[tech]) + (["enchanted"] if exotic_world and tech in PREMODERN | {"industrial"} else [])
    goods = raw_goods + manufactures

    # ------------------------------------------------------------ sectors and value added
    world_gdp = sum(st["gdp"] for st in stats.values()) or 1.0
    world_pop = sum(st["population"] for st in stats.values()) or 1.0
    world_pc = world_gdp / world_pop
    C_out: dict[int, dict] = {}
    supply: dict[int, Counter] = {}
    for cid in cids:
        st = stats[cid]
        P, U = st["population"], st["urban_population"]
        urban = U / max(1, P)
        industrial = str(cid) in hist.industrial and tech in ("industrial", "modern", "future")
        prod = st["production"]
        cells = max(1, st["cells"])
        extr_cells = sum(q for g, q in prod.items() if g not in AGRI)
        mfg_access = _input_access(prod, st["partners"], stats)
        workforce = P * PARTICIPATION[tech]
        military = min(workforce * 0.25, st["military"]["personnel"])
        civil = max(1.0, workforce - military)
        shares = {
            "agriculture": AGRI_BASE[tech] * (1.15 - 0.6 * urban),
            "extraction": min(0.2, 0.02 + 0.3 * extr_cells / cells) * (1.6 if tech in ("industrial", "modern") else 1.0),
            "manufacturing": MANU_BASE[tech] * (1.5 if industrial else 1.0) * (0.6 + 0.6 * mfg_access),
            "trade": min(0.2, 0.03 + 0.012 * len(st["ports"]) + 0.01 * len(st["partners"]) + 0.05 * urban),
            "services": SERV_BASE[tech] * (0.7 + 0.8 * urban) + (0.02 if st["government"] in MONARCHIES else 0.0),
        }
        total = sum(shares.values())
        workers = {k: civil * v / total for k, v in shares.items()}
        workers["military"] = military
        fert = 0.7 + 0.6 * min(1.0, sum(q for g, q in prod.items() if g in FOOD) / cells * 3)
        extr_value = (sum(RESOURCES[g][2] * q for g, q in prod.items() if g not in AGRI) /
                      max(1, extr_cells)) if extr_cells else 1.0
        productivity = dict(SECTOR_PRODUCTIVITY)
        productivity["agriculture"] *= fert
        productivity["extraction"] *= extr_value
        productivity["manufacturing"] *= 1.7 if industrial else 1.0
        productivity["services"] *= 1.5 if tech in ("modern", "future") else 1.0
        raw = {k: workers[k] * productivity[k] for k in SECTORS}
        scale = st["gdp"] / max(1e-9, sum(raw.values()))
        value = {k: raw[k] * scale for k in SECTORS}

        # what the land and workshops produce, in value at base prices
        sup: Counter = Counter()
        agri_w = {g: q * RESOURCES[g][2] for g, q in prod.items() if g in AGRI}
        extr_w = {g: q * RESOURCES[g][2] for g, q in prod.items() if g not in AGRI}
        if not agri_w:
            agri_w = {"grain": 1.0}      # subsistence farming even without a notable crop
        for weights, sector in ((agri_w, "agriculture"), (extr_w, "extraction")):
            tot = sum(weights.values())
            for g, w in weights.items():
                sup[g] += value[sector] * w / tot
        options = []
        for m in manufactures:
            if m == "ships" and not st["ports"]:
                continue
            access = min(_family_access(fam, prod, st["partners"], stats) for fam in MANUFACTURES[m][2])
            if access > 0:
                options.append((m, access * MANUFACTURES[m][1]))
        tot = sum(w for _, w in options)
        for m, w in options:
            sup[m] += value["manufacturing"] * 0.6 * w / tot    # the rest is local repair and household craft
        supply[cid] = sup
        C_out[cid] = {"workforce": round(workforce), "workers": workers, "value": value, "urban": urban,
                      "industrial": industrial, "mfg_access": mfg_access}

    # ------------------------------------------------------------ demand and world prices
    weights_by_cat: dict[str, dict[int, float]] = defaultdict(dict)
    for cid in cids:
        st, co = stats[cid], C_out[cid]
        gdp, P = st["gdp"], st["population"]
        rich = (gdp / max(1, P)) / world_pc
        weights_by_cat["food"][cid] = P * (0.75 + 0.25 * min(3.0, rich))
        weights_by_cat["material"][cid] = math.sqrt(max(1.0, gdp) * P)
        weights_by_cat["metal"][cid] = co["value"]["manufacturing"] + 0.5 * co["value"]["military"] + 0.05 * gdp
        weights_by_cat["energy"][cid] = co["value"]["manufacturing"] + 0.3 * gdp
        weights_by_cat["luxury"][cid] = gdp * math.sqrt(rich)
        weights_by_cat["precious"][cid] = gdp * math.sqrt(rich)
        weights_by_cat["strategic"][cid] = co["value"]["military"] + 0.05 * gdp
        weights_by_cat["exotic"][cid] = gdp
        weights_by_cat["manufactured"][cid] = gdp
    world_supply = Counter()
    for sup in supply.values():
        world_supply.update(sup)
    by_cat: dict[str, list[str]] = defaultdict(list)
    for g in goods:
        if world_supply[g] > 0:
            by_cat[good_info(g)[1]].append(g)
    demand: dict[int, Counter] = {cid: Counter() for cid in cids}
    world_demand = Counter()
    for cat, gs in by_cat.items():
        cat_demand = world_gdp * spend.get(cat, 0.02)
        # buyers lean towards what is plentiful: scarce goods still cost more, but substitutes take up the slack
        mean_s = sum(world_supply[g] for g in gs) / len(gs)
        pref = {g: good_info(g)[2] * (world_supply[g] / mean_s) ** 0.6 for g in gs}
        ptot = sum(pref.values())
        wtot = sum(weights_by_cat[cat].values()) or 1.0
        for g in gs:
            dg = cat_demand * pref[g] / ptot
            world_demand[g] = dg
            for cid in cids:
                demand[cid][g] = dg * weights_by_cat[cat][cid] / wtot
    world_price = {}
    for g in goods:
        if world_supply[g] <= 0:
            continue
        ratio = world_demand[g] / world_supply[g]
        world_price[g] = max(0.25, min(4.0, ratio ** 0.5))     # index: 1.0 = long-run normal price
        # demand is elastic (ε = 2): at the clearing price buyers want exactly what is produced
        k = world_price[g] ** -2
        world_demand[g] *= k
        for cid in cids:
            demand[cid][g] *= k

    # ------------------------------------------------------------ trade
    rel_score = {(r["a"], r["b"]): r for r in relations}
    blocked = {k for k, r in rel_score.items() if r["stance"] == "war"}          # war stops trade outright
    hostile = {k for k, r in rel_score.items() if r["stance"] == "hostile"}      # hostility makes it costly
    partners = set()
    for cid in cids:
        for pt in stats[cid]["partners"]:
            partners.add((min(cid, pt["country"]), max(cid, pt["country"])))
    cap = {cid: pts[S[stats[cid]["capital"]].cell] for cid in cids}
    near = {cid: set(stats[cid]["land_neighbors"]) | set(stats[cid]["sea_neighbors"]) for cid in cids}

    reach = {"ancient": 45, "medieval": 70, "early_modern": 140, "industrial": 320, "modern": 1e9, "future": 1e9,
             "post_collapse": 40}[tech]

    def can_trade(a: int, b: int) -> bool:
        key = (min(a, b), max(a, b))
        if key in blocked:
            return False
        return key in partners or b in near[a] or friction(a, b) < reach

    def friction(a: int, b: int) -> float:
        key = (min(a, b), max(a, b))
        d = math.dist(cap[a], cap[b]) / spacing + 3.0
        if b not in near[a]:
            d *= 1.6 if (stats[a]["ports"] and stats[b]["ports"]) else 2.4
        f = d ** 1.2
        r = rel_score.get(key)
        if r:
            f /= 1.0 + max(-0.6, min(1.5, r["score"] / 60))
        if key in partners:
            f /= 2.5
        if key in hostile:
            f *= 4.0
        return f

    surplus = {cid: {g: max(0.0, supply[cid][g] - demand[cid][g]) for g in goods} for cid in cids}
    deficit = {cid: {g: max(0.0, demand[cid][g] - supply[cid][g]) for g in goods} for cid in cids}
    flows: dict[tuple[int, int], Counter] = defaultdict(Counter)
    unmet = {cid: Counter() for cid in cids}
    unsold = {cid: Counter() for cid in cids}
    cut_off: dict[int, dict[str, str]] = {cid: {} for cid in cids}   # why a shortage could not be filled
    for g in goods:
        left = {x: surplus[x][g] for x in cids if surplus[x][g] > 0}
        need = {i: deficit[i][g] for i in cids if deficit[i][g] > 0}
        links = {x: [(i, 1.0 / friction(x, i)) for i in need if i != x and can_trade(x, i)] for x in left}
        for _ in range(4):        # exporters share out their surplus; buyers left short ask again
            asks: dict[int, list[tuple[int, float]]] = defaultdict(list)
            for x, cand in links.items():
                if left[x] <= 1e-9:
                    continue
                live = [(i, w * need[i]) for i, w in cand if need[i] > 1e-9]
                tot = sum(w for _, w in live)
                for i, w in live:
                    asks[i].append((x, left[x] * w / tot))
            if not asks:
                break
            for i, offers in asks.items():
                offered = sum(a for _, a in offers)
                take = min(1.0, need[i] / offered) if offered > 0 else 0.0
                for x, a in offers:
                    amt = a * take
                    left[x] -= amt
                    need[i] -= amt
                    flows[(x, i)][g] += amt * world_price[g]
        for i, rem in need.items():
            unmet[i][g] = max(0.0, rem)
            if rem > 0.25 * deficit[i][g]:
                sellers = [x for x in cids if surplus[x][g] > 0 and x != i]
                key = lambda x: (min(x, i), max(x, i))
                if sellers and all(key(x) in blocked for x in sellers):
                    cut_off[i][g] = "war"
                elif sellers and not any(can_trade(x, i) for x in sellers):
                    cut_off[i][g] = "distance"
                else:
                    cut_off[i][g] = "scarcity"
        for x, rem in left.items():
            unsold[x][g] = rem

    # local prices: shortages bite, gluts depress, and landlocked or isolated states pay for transport
    local_price: dict[int, dict[str, float]] = {}
    price_level: dict[int, float] = {}
    for cid in cids:
        st = stats[cid]
        transport = 1.0 + (0.08 if st["landlocked"] else 0.0) + (0.1 if not near[cid] else 0.0)
        lp = {}
        for g, wp in world_price.items():
            d, s = demand[cid][g], supply[cid][g]
            short = unmet[cid][g] / d if d > 0 else 0.0
            glut = unsold[cid][g] / s if s > 0 else 0.0
            imported = deficit[cid][g] > 0
            lp[g] = wp * (1 + 0.9 * short) * (1 - 0.35 * glut) * (transport if imported else 1.0)
        local_price[cid] = lp
        basket = sum(demand[cid][g] for g in lp) or 1.0
        price_level[cid] = sum(demand[cid][g] * lp[g] / world_price[g] for g in lp) / basket

    # ------------------------------------------------------------ history: debts, debasements, defaults
    events_of: dict[int, list] = defaultdict(list)
    for ev in hist.events:
        if T - ev.year > 220:
            continue
        for p in ev.participants:
            if p["kind"] == "country" and p["id"] in stats:
                events_of[p["id"]].append(ev)
    ref_cid = max(cids, key=lambda c: stats[c]["gdp"])
    countries_out: dict[str, dict] = {}
    for cid in cids:
        st, co = stats[cid], C_out[cid]
        gdp = st["gdp"]
        gov = st["government"]
        evs = sorted(events_of[cid], key=lambda e: (e.year, e.id))
        debt, last, defaults, debasements, debt_events = 0.0, T - 220, [], [], []
        for ev in evs:
            debt *= math.exp(-(ev.year - last) / 70.0)
            last = ev.year
            if ev.type == "war":
                out = (ev.data.get("outcome") or {})
                debt += 0.22 + (0.12 if out.get("loser") == cid else 0.0)
                debt_events.append(ev.id)
            elif ev.type == "economic_crisis":
                kind = ev.data.get("kind")
                if kind == "bankruptcy":
                    debt *= 0.3
                    defaults.append(ev.id)
                elif kind == "debasement":
                    debt *= 0.75
                    debasements.append(ev.id)
                elif kind == "banking_collapse":
                    debt += 0.3
                    debt_events.append(ev.id)
                else:
                    debt += 0.12
                    debt_events.append(ev.id)
            elif ev.type == "golden_age":
                debt *= 0.6
            elif ev.type in ("revolution", "coup") and gov not in MONARCHIES:
                debt *= 0.6
            elif ev.type in ("plague", "famine"):
                debt += 0.05
        debt *= math.exp(-(T - last) / 70.0)
        debt_scale = {"ancient": 0.15, "medieval": 0.3, "early_modern": 0.6, "industrial": 0.9, "modern": 1.25,
                      "future": 1.2, "post_collapse": 0.15}[tech]
        debt_ratio = debt * debt_scale + (0.25 if tech in ("modern", "future") else 0.05)
        at_war = st["military"]["at_war"]

        # revenue: the tax take follows the form of government; its sources follow the economy
        v = co["value"]
        trade_value = sum(sum(f.values()) for k, f in flows.items() if cid in k)
        take = max(0.03, TAX_TAKE[tech] + GOV_TAX.get(gov, 0.0))
        bases = {
            "land tax": v["agriculture"] * (1.0 if tech in PREMODERN else 0.25),
            "customs and tolls": trade_value * (0.8 if gov == "merchant_republic" else 1.4),
            "mining royalties": v["extraction"] * 1.2,
            "income and business taxes": (v["manufacturing"] + v["services"] + v["trade"]) *
                                         (1.4 if tech in ("industrial", "modern", "future") else 0.25),
        }
        if gov == "theocracy":
            bases["temple dues"] = gdp * 0.15
        btot = sum(bases.values()) or 1.0
        revenue_total = gdp * take
        revenue = {k: revenue_total * b / btot for k, b in bases.items() if b > 0}

        # spending
        wage = gdp / max(1, st["population"]) * 1.1
        interest_rate = ((5.5 if tech in PREMODERN else 3.0) + 8.0 * max(0.0, debt_ratio - 0.6)
                         + (100 - st["stability"]) / 30.0 + (2.5 if at_war else 0.0)
                         + 2.5 * sum(1 for e in defaults if T - hist.events[e].year <= 100))
        spending = {
            "armed forces": st["military"]["personnel"] * wage * (1.6 if tech in ("modern", "future") else 1.0),
            "administration": revenue_total * (0.10 + 0.006 * len(st.get("provinces", []))),
            "roads and public works": revenue_total * (0.04 + 0.001 * min(60, len(st["settlements"]))),
            "debt interest": debt_ratio * gdp * interest_rate / 100,
        }
        if gov in MONARCHIES or gov in ("magocracy",):
            spending["court and household"] = revenue_total * (0.10 if gov in ("absolute_monarchy", "empire") else 0.06)
        if gov == "theocracy" or st["state_religion"] >= 0:
            spending["temples and clergy"] = revenue_total * (0.18 if gov == "theocracy" else 0.03)
        if tech in ("industrial", "modern", "future"):
            welfare = {"modern": 0.10, "future": 0.12, "industrial": 0.02}[tech]
            welfare *= 1.4 if gov in ("republic", "federal_republic", "constitutional_monarchy", "commune") else 0.7
            spending["schools, health and welfare"] = gdp * welfare
        balance = revenue_total - sum(spending.values())
        if tech in PREMODERN:
            labels = [(13, "Doubtful"), (10, "Strained"), (7.5, "Trusted"), (0, "Sound")]
            rating = "Bankrupt" if any(T - hist.events[e].year <= 10 for e in defaults) else next(
                lab for th, lab in labels if interest_rate >= th)
        else:
            scale_r = [(14, "CCC"), (11, "B"), (8.5, "BB"), (6.5, "BBB"), (5, "A"), (4, "AA"), (0, "AAA")]
            rating = "D" if any(T - hist.events[e].year <= 10 for e in defaults) else next(
                lab for th, lab in scale_r if interest_rate >= th)

        # currency
        recent_debase = [e for e in debasements if T - hist.events[e].year <= 40]
        short_share = sum(unmet[cid].values()) / max(1e-9, sum(demand[cid].values()))
        inflation = (BASE_INFLATION[tech] + 5.0 * len(recent_debase) + (2.0 if at_war else 0.0)
                     + max(0.0, -balance / gdp) * 30 + short_share * 10 - (0.5 if balance > 0 else 0.0))
        inflation = max(-2.0, min(60.0, inflation))
        if tech in ("ancient", "medieval"):
            silverish = stats[cid]["production"].get("silver", 0) >= stats[cid]["production"].get("gold", 0)
            regime = f"{'silver' if silverish else 'gold'} coinage"
        elif tech == "early_modern":
            regime = "bimetallic coinage"
        elif tech == "industrial":
            regime = "gold standard" if debt_ratio < 0.9 and not recent_debase else "paper currency"
        elif tech == "post_collapse":
            regime = "barter and scrip"
        elif tech == "future":
            regime = "digital credit"
        else:
            regime = "floating currency"
        cr = rng.child("currency", cid)
        unit = 1.0 if cid == ref_cid else cr.choice([0.2, 0.5, 1, 2, 2.5, 5, 10, 20, 50, 100] if tech in ("modern", "future", "industrial")
                                                     else [0.25, 0.5, 1, 1, 2, 3, 4, 6, 8, 12])
        rate = unit * price_level[cid] / price_level[ref_cid] * (1.15 ** len(debasements)) * (1 + max(0.0, debt_ratio - 0.8) * 0.4)
        if cid == ref_cid:
            rate = 1.0
        peg = None
        if tech == "modern" and cid != ref_cid and gdp < 0.15 * stats[ref_cid]["gdp"] and \
                any(pt["country"] == ref_cid for pt in st["partners"]):
            regime, peg = "pegged currency", ref_cid

        # living standards
        real_pc = gdp / max(1, st["population"]) / price_level[cid]
        gini = GINI.get(gov, 0.45) + (0.05 if co["industrial"] and tech == "industrial" else 0.0) \
            + (0.04 if v["extraction"] > 0.2 * gdp else 0.0) - (0.05 if tech in ("modern", "future") and gov in
                                                                ("republic", "federal_republic", "constitutional_monarchy") else 0.0)
        gini = max(0.22, min(0.68, gini))
        poverty = max(0.02, min(0.85, 0.55 - 0.32 * math.log10(1 + real_pc / world_pc * 3) + (gini - 0.4) * 0.9))
        daily_wage = gdp / max(1, st["population"]) * 0.5 / 300 * rate

        # goods and trade positions
        exp_by_good, imp_by_good = Counter(), Counter()
        partners_out: dict[int, dict] = defaultdict(lambda: {"exports": 0.0, "imports": 0.0})
        for (x, i), f in flows.items():
            if x == cid:
                exp_by_good.update(f)
                partners_out[i]["exports"] += sum(f.values())
            elif i == cid:
                imp_by_good.update(f)
                partners_out[x]["imports"] += sum(f.values())
        exports_value, imports_value = sum(exp_by_good.values()), sum(imp_by_good.values())
        goods_out = {}
        for g in goods:
            sp, dm = supply[cid][g], demand[cid][g]
            if sp < 1e-6 and dm < 1e-6:
                continue
            wp = world_price.get(g, 1.0)
            goods_out[g] = {"supply": _r(sp * wp), "demand": _r(dm * wp), "exports": _r(exp_by_good[g]),
                            "imports": _r(imp_by_good[g]), "price": _r(local_price[cid].get(g, wp) / wp, 3),
                            "shortage": _r(unmet[cid][g] * wp), "unsold": _r(unsold[cid][g] * wp)}
        shortages = [g for g, _ in sorted(((g, unmet[cid][g] / demand[cid][g]) for g in goods
                                           if demand[cid][g] > 0 and unmet[cid][g] / demand[cid][g] > 0.25
                                           and demand[cid][g] * world_price.get(g, 1) > 0.002 * gdp),
                                          key=lambda t: -t[1])][:4]
        gluts = [g for g, _ in sorted(((g, unsold[cid][g] / supply[cid][g]) for g in goods
                                       if supply[cid][g] > 0 and unsold[cid][g] / supply[cid][g] > 0.4
                                       and supply[cid][g] > 0.003 * gdp), key=lambda t: -t[1])][:4]
        top_partner = max(partners_out.items(), key=lambda kv: kv[1]["imports"], default=None)
        hist_out = st.get("output_history") or []
        past = next((val for y, val in reversed(hist_out) if y <= T - 50), None)
        growth = ((hist_out[-1][1] / past) ** (1 / 50) - 1) * 100 if past and hist_out[-1][1] > 0 else None

        issues = []
        for g in shortages[:2]:
            share = round(unmet[cid][g] / demand[cid][g] * 100)
            why = {"war": "war cuts it off from every producer",
                   "distance": "no producer lies within reach of its traders",
                   "scarcity": "the world produces too little to go round"}[cut_off[cid].get(g, "scarcity")]
            issues.append({"type": "shortage", "severity": 2, "good": g, "reason": cut_off[cid].get(g, "scarcity"),
                           "text": f"{tok('country', cid)} goes short of {good_info(g)[0].lower()}: {why}, so "
                                   f"{share}% of demand goes unmet and prices are high."})
        if debt_ratio > 1.0:
            cause = f", run up in {tok('event', debt_events[-1])}" if debt_events else ""
            issues.append({"type": "debt", "severity": 3 if debt_ratio > 1.6 else 2,
                           "text": f"{tok('country', cid)} owes {round(debt_ratio * 100)}% of its output{cause}; lenders charge "
                                   f"{interest_rate:.1f}% a year."})
        if inflation > 8:
            why = f" since {tok('event', recent_debase[-1])}" if recent_debase else (" to pay for the war" if at_war else "")
            issues.append({"type": "inflation", "severity": 3 if inflation > 20 else 2,
                           "text": f"Prices in {tok('country', cid)} are rising {inflation:.0f}% a year{why}."})
        if top_partner and imports_value > 0 and top_partner[1]["imports"] / imports_value > 0.55 and imports_value > 0.03 * gdp:
            issues.append({"type": "dependency", "severity": 1, "country": top_partner[0],
                           "text": f"{tok('country', cid)} buys {round(top_partner[1]['imports'] / imports_value * 100)}% of its imports from "
                                   f"{tok('country', top_partner[0])}."})
        if balance < -0.04 * gdp:
            issues.append({"type": "deficit", "severity": 2,
                           "text": f"The treasury of {tok('country', cid)} spends {round(-balance / gdp * 100, 1)}% of output more than it collects"
                                   + (", mostly on the war." if at_war else ".")})
        if defaults and T - hist.events[defaults[-1]].year <= 30:
            issues.append({"type": "default", "severity": 2,
                           "text": f"Memories of {tok('event', defaults[-1])} still make lenders wary of {tok('country', cid)}."})

        countries_out[str(cid)] = {
            "workforce": co["workforce"],
            "sectors": {k: {"workers": round(co["workers"][k]), "value": _r(co["value"][k])} for k in SECTORS},
            "goods": goods_out,
            "trade": {"exports": _r(exports_value), "imports": _r(imports_value), "balance": _r(exports_value - imports_value),
                      "openness": _r((exports_value + imports_value) / max(1, gdp), 3),
                      "partners": sorted(({"country": k, "exports": _r(p["exports"]), "imports": _r(p["imports"])}
                                          for k, p in partners_out.items()), key=lambda p: -(p["exports"] + p["imports"]))},
            "price_level": _r(price_level[cid], 3),
            "inflation": round(inflation, 1),
            "currency": {"regime": regime, "rate": _r(rate, 3), "peg": peg, "debasements": debasements[-5:]},
            "budget": {"revenue": {k: _r(x) for k, x in revenue.items()},
                       "spending": {k: _r(x) for k, x in spending.items()},
                       "balance": _r(balance), "tax_take": round(take, 3),
                       "debt": _r(debt_ratio * gdp), "debt_ratio": round(debt_ratio, 3),
                       "interest_rate": round(interest_rate, 1), "rating": rating,
                       "defaults": defaults[-3:], "debt_events": debt_events[-4:]},
            "living": {"real_income": _r(real_pc), "daily_wage": _r(daily_wage), "gini": round(gini, 2),
                       "poverty": round(poverty, 2)},
            "growth": round(growth, 2) if growth is not None else None,
            "shortages": shortages, "gluts": gluts, "issues": issues,
        }
    # living-standard index relative to the richest country
    best = max(c["living"]["real_income"] for c in countries_out.values()) or 1.0
    for c in countries_out.values():
        c["living"]["index"] = round(100 * c["living"]["real_income"] / best)

    # export/import summaries on the country stats follow the trade model so every page agrees
    for cid in cids:
        g_out = countries_out[str(cid)]["goods"]
        exp = sorted(((v["exports"], g) for g, v in g_out.items() if v["exports"] > 0 and g in RESOURCES), reverse=True)
        imp = sorted(((v["imports"], g) for g, v in g_out.items() if v["imports"] > 0 and g in RESOURCES), reverse=True)
        if exp:
            stats[cid]["exports"] = [g for _, g in exp[:5]]
        if imp:
            stats[cid]["imports"] = [g for _, g in imp[:5] if g not in stats[cid]["exports"]][:5]

    # ------------------------------------------------------------ world goods table
    goods_out = {}
    for g in goods:
        if world_supply[g] <= 0:
            continue
        label, cat, base = good_info(g)
        wp = world_price[g]
        producers = sorted(((cid, supply[cid][g]) for cid in cids if supply[cid][g] > 0), key=lambda t: -t[1])
        traded = sum(f[g] for f in flows.values())
        lp = [(local_price[cid][g] / wp, cid) for cid in cids if demand[cid][g] > 0 or supply[cid][g] > 0]
        goods_out[g] = {
            "label": label, "category": cat, "base": base, "price": _r(wp, 3),
            "supply": _r(world_supply[g] * wp), "demand": _r(world_demand[g] * wp), "traded": _r(traded),
            "producers": [[cid, round(v / world_supply[g], 3)] for cid, v in producers[:6]],
            "cheapest": min(lp)[1] if lp else -1, "dearest": max(lp)[1] if lp else -1,
            "price_range": [_r(min(lp)[0], 3), _r(max(lp)[0], 3)] if lp else [1.0, 1.0],
        }

    # ------------------------------------------------------------ flows
    flows_out = []
    for (x, i), f in sorted(flows.items(), key=lambda kv: -sum(kv[1].values())):
        total = sum(f.values())
        if total < 0.0005 * world_gdp:
            continue
        flows_out.append({"exporter": x, "importer": i, "value": _r(total),
                          "goods": {g: _r(val) for g, val in f.most_common(6) if val > 0.05 * total},
                          "route": any(r["exporter"] == x and r["importer"] == i for r in trade_routes)})

    # ------------------------------------------------------------ markets
    route_goods: dict[int, set] = defaultdict(set)
    for r in trade_routes:
        for sid in r["via"]:
            route_goods[sid].update(r["goods"])
    markets = []
    for sid_s, sst in sett_stats.items():
        sid = int(sid_s)
        s = S[sid]
        if s.ruined is not None:
            continue
        owner = s.owners[-1][0]
        if owner not in stats:
            continue
        score = s.population * (1 + 0.4 * sst.get("trade_routes", 0)) * (1.5 if sst.get("port") else 1.0) * \
            (1.3 if sst.get("capital_of", -1) >= 0 else 1.0)
        markets.append((score, sid, owner))
    markets.sort(reverse=True)
    markets_out = []
    for rank, (score, sid, owner) in enumerate(markets[:16]):
        tier = "world market" if rank < 3 else "great market" if rank < 8 else "regional market"
        gs = sorted(route_goods.get(sid, set()) | set(sett_stats[str(sid)].get("resources", [])[:3]))
        markets_out.append({"settlement": sid, "country": owner, "tier": tier, "score": _r(score),
                            "goods": gs[:8], "routes": sett_stats[str(sid)].get("trade_routes", 0),
                            "port": bool(sett_stats[str(sid)].get("port"))})
        sett_stats[str(sid)]["market"] = tier

    # ------------------------------------------------------------ firms
    firms = _firms(hist, stats, sett_stats, countries_out, C_out, era, setting, T, rng.child("firms"))

    world_trade = sum(sum(f.values()) for f in flows.values())
    world_sectors = {k: _r(sum(C_out[c]["value"][k] for c in cids)) for k in SECTORS}
    return {
        "reference": ref_cid, "sectors": SECTORS, "sector_labels": SECTOR_LABEL,
        "goods": goods_out, "countries": countries_out, "flows": flows_out, "markets": markets_out,
        "firms": firms,
        "world": {"gdp": _r(world_gdp), "trade": _r(world_trade), "openness": round(world_trade / world_gdp, 3),
                  "sectors": world_sectors, "workforce": round(sum(c["workforce"] for c in C_out.values())),
                  "regime": countries_out[str(ref_cid)]["currency"]["regime"]},
    }


def _family_access(fam: str, prod: dict, partners: list, stats: dict) -> float:
    """1.0 if a country produces an input family, 0.6 if a trading partner exports it, else 0."""
    goods = INPUTS[fam]
    if any(prod.get(g, 0) for g in goods):
        return 1.0
    for pt in partners:
        if any(g in stats[pt["country"]]["exports"] or stats[pt["country"]]["production"].get(g, 0) >= 3 for g in goods):
            return 0.6
    return 0.0


def _input_access(prod: dict, partners: list, stats: dict) -> float:
    fams = ("metal", "fibre", "timber", "energy")
    return sum(_family_access(f, prod, partners, stats) for f in fams) / len(fams)


def _firms(hist, stats: dict, sett_stats: dict, econ: dict, C_out: dict, era, setting, T: int, rng: Rng) -> list[dict]:
    tech = era.tech
    S = hist.settlements
    firms: list[dict] = []

    def add(**kw):
        kw["id"] = len(firms)
        firms.append(kw)

    alive = {cid for cid in stats}
    # trading houses founded by merchants during history
    for ev in hist.events:
        if ev.type != "work" or ev.data.get("role") != "merchant":
            continue
        city = ev.location["id"] if ev.location else -1
        if city < 0 or S[city].ruined is not None:
            continue
        owner = S[city].owners[-1][0]
        if owner not in alive:
            continue
        age = T - ev.year
        r = rng.child("house", ev.id)
        if age > 260 and not (sett_stats[str(city)].get("trade_routes", 0) and r.random() < 0.5):
            continue
        founder = next((p["id"] for p in ev.participants if p["kind"] == "figure" and p.get("role") == "merchant"), -1)
        trade = econ[str(owner)]["trade"]
        routes = sum(sett_stats[str(x)].get("trade_routes", 0) for x in stats[owner]["settlements"]) + 1
        size = (trade["exports"] + trade["imports"]) * 0.25 * (1 + sett_stats[str(city)].get("trade_routes", 0)) / routes             * (0.5 + r.random()) + S[city].population * 2
        add(kind="trading_house", sector="trade", industry="long-distance trade", country=owner, hq=city,
            founded=ev.year, founder=founder, event=ev.id, size=size,
            name_spec={"from_event": ev.id})
    # guilds in craft towns before the factories
    if tech in ("ancient", "medieval", "early_modern") or (tech == "industrial" and rng.random() < 0.3):
        for cid in sorted(stats):
            towns = [s for s in stats[cid]["settlements"][:6] if S[s].population > 8000]
            goods = [g for g, v in econ[str(cid)]["goods"].items() if g in CRAFTS and v["supply"] > 0]
            for s in towns[:3]:
                if not goods:
                    break
                g = goods[(s + cid) % len(goods)]
                r = rng.child("guild", s)
                add(kind="guild", sector="manufacturing", industry=CRAFTS[g].lower(), good=g, country=cid, hq=s,
                    founded=max(S[s].founded + 30, S[s].founded + r.randint(30, 200)), founder=-1, event=-1,
                    size=econ[str(cid)]["sectors"]["manufacturing"]["value"] * 0.5 * S[s].population
                    / max(1, stats[cid]["urban_population"]) * (0.6 + 0.6 * r.random()),
                    name_spec={"craft": CRAFTS[g], "settlement": s})
    # companies of industrial economies
    if tech in ("industrial", "modern", "future"):
        for cid in sorted(stats):
            st = stats[cid]
            ind = hist.industrial.get(str(cid))
            start = ind[0] if ind else max(1, T - 60)
            inds = [i for i in st["industries"] if i not in ("crafts and guild trades",)][:3 if C_out[cid]["industrial"] else 1]
            for k, industry in enumerate(inds):
                r = rng.child("company", cid, k)
                res_goods = [g for g, v in RESOURCES.items() if v[3] == industry]
                hq = next((s for s in st["settlements"] if set(sett_stats[str(s)].get("resources", [])) & set(res_goods)),
                          st["capital"] if k == 0 or not st["settlements"] else st["settlements"][min(k, len(st["settlements"]) - 1)])
                sector = INDUSTRY_SECTOR.get(industry) or ("extraction" if res_goods else
                                                          "services" if industry in ("services and finance", "technology") else
                                                          "trade" if industry == "maritime trade" else "manufacturing")
                share = 0.08 + 0.25 * r.random()
                add(kind="company", sector=sector, industry=industry, country=cid, hq=hq,
                    founded=min(T - 3, start + r.randint(0, max(1, T - start))), founder=-1, event=ind[1] if ind and k == 0 else -1,
                    size=econ[str(cid)]["sectors"][sector]["value"] * share,
                    name_spec={"industry": industry, "settlement": hq, "culture": S[hq].culture,
                               "concept": r.choice(["great", "new", "sun", "iron", "river", "star", "high", "united"])})
    # each state's money: a mint, a treasury or a central bank
    for cid in sorted(stats):
        c = hist.countries[cid]
        st = stats[cid]
        if tech in ("ancient", "medieval"):
            kind, founded = "mint", c.founded
        elif tech in ("early_modern", "post_collapse"):
            kind, founded = "treasury", max(c.founded, T - rng.child("treasury", cid).randint(40, 250))
        else:
            kind, founded = "central_bank", max(c.founded, T - rng.child("bank", cid).randint(20, 180))
        add(kind=kind, sector="services", industry="money and credit", country=cid, hq=st["capital"], founded=founded,
            founder=-1, event=-1, size=sum(econ[str(cid)]["budget"]["revenue"].values()),
            name_spec={"country": cid, "monarchy": st["government"] in MONARCHIES})
    # turnover a year in the reference currency (for a mint or bank: the revenue it handles)
    for f in firms:
        f["turnover"] = _r(f.pop("size"))
    return firms
