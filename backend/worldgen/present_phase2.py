"""Phase 2 present-day structures derived from geography and history.

* Provinces: each country is divided around its major towns (cost-distance over its own
  land). A province whose seat was taken from a state that no longer exists keeps that
  state's name: the remains of conquered realms stay visible on the map.
* Road history: every road gets a building year and builder, is upgraded once both towns
  have grown, and may become a railway after its owner industrialised.
* Factions: political groupings whose agendas come from facts in the data (minority
  provinces, unresolved claims, rival faiths, trade partners, wars, recent revolutions).
* Output history: a country's economic output over time from its settlements' history.
"""
from __future__ import annotations

import heapq
import math
from collections import Counter, defaultdict

import numpy as np

from .geography.features import _interior_cell
from .history import History
from .rng import Rng
from .settings import GOVERNMENTS, TECH

INF = float("inf")
MONARCHY = {"feudal_monarchy", "absolute_monarchy", "constitutional_monarchy", "empire", "principality",
            "chiefdom", "warlord_state"}
PROVINCE_TERM = {
    "feudal_monarchy": "duchy", "absolute_monarchy": "province", "constitutional_monarchy": "county",
    "principality": "county", "empire": "province", "chiefdom": "territory", "warlord_state": "territory",
    "tribal_confederation": "canton", "theocracy": "diocese", "merchant_republic": "district", "city_state": "district",
    "oligarchy": "district", "republic": "region", "federal_republic": "state", "one_party_state": "region",
    "military_junta": "region", "magocracy": "province", "colonial_administration": "sector", "technocracy": "sector",
    "corporate_state": "sector", "commune": "canton", "remnant_republic": "territory",
}
CONQUEST_EVENTS = {"treaty", "union", "revolt", "submission"}


def _series(points: list, years: list[int], default=0.0) -> list:
    """Step-function lookup of [[year, value], ...] at each of `years` (both sorted)."""
    out, i, cur = [], 0, default
    for y in years:
        while i < len(points) and points[i][0] <= y:
            cur = points[i][1]
            i += 1
        out.append(cur)
    return out


# =================================================================== provinces
def build_provinces(geo, hist: History, stats: dict, territory: np.ndarray, catch: np.ndarray, rural: np.ndarray,
                    costs, T: int) -> tuple[np.ndarray, list[dict]]:
    mesh = geo.mesh
    pts, sp, nbrs = mesh.points, mesh.spacing, mesh.neighbors
    S = hist.settlements
    province_of = np.full(mesh.n, -1, dtype=np.int64)
    provinces: list[dict] = []
    river_feats = [f for f in geo.features if f.kind == "river" and len(f.cells) >= 6]
    for cid in sorted(stats):
        st = stats[cid]
        cells = np.where(territory == cid)[0]
        if not len(cells):
            st["provinces"] = []
            continue
        target = int(np.clip(round(len(cells) / 22), 1, 14))
        seats = [st["capital"]]
        for sid in st["settlements"]:
            if len(seats) >= target:
                break
            if sid not in seats and all(math.dist(pts[S[sid].cell], pts[S[o].cell]) >= sp * 3.2 for o in seats):
                seats.append(sid)
        inside = territory == cid
        dist: dict[int, float] = {}
        label: dict[int, int] = {}
        heap = []
        for i, sid in enumerate(seats):
            c = S[sid].cell
            if inside[c]:
                dist[c], label[c] = 0.0, i
                heap.append((0.0, c))
        heapq.heapify(heap)
        while heap:
            d, c = heapq.heappop(heap)
            if d > dist[c]:
                continue
            for nb, w in costs[c]:
                if inside[nb] and d + w < dist.get(nb, INF):
                    dist[nb] = d + w
                    label[nb] = label[c]
                    heapq.heappush(heap, (d + w, nb))
        seat_pts = np.array([pts[S[s].cell] for s in seats])
        for c in cells:
            if int(c) not in label:  # exclaves: nearest seat as the crow flies
                label[int(c)] = int(np.argmin(np.hypot(*(seat_pts - pts[c]).T)))
        st["provinces"] = []
        gov = st["government"]
        for i, seat in enumerate(seats):
            pcells = [int(c) for c in cells if label[int(c)] == i]
            if not pcells:
                continue
            pid = len(provinces)
            province_of[pcells] = pid
            pset = set(pcells)
            members = [sid for sid in st["settlements"] if label.get(S[sid].cell) == i]
            urban = sum(S[m].population for m in members)
            rural_pop = float(rural[pcells].sum())
            cul, rel = Counter(), Counter()
            for m in members:
                cul[S[m].culture] += S[m].population
                rel[S[m].religion] += S[m].population
            for c in pcells:
                sid = int(catch[c])
                if sid >= 0:
                    cul[S[sid].culture] += rural[c]
                    rel[S[sid].religion] += rural[c]
            tc, tr = sum(cul.values()) or 1.0, sum(rel.values()) or 1.0
            former, annexed_event, annexed_year = _former_state(hist, S[seat], cid)
            frontier = any(territory[nb] >= 0 and territory[nb] != cid for c in pcells for nb in nbrs[c])
            term = PROVINCE_TERM.get(gov, "province")
            if frontier and gov in MONARCHY and seat != st["capital"]:
                term = "march"
            river = max(river_feats, key=lambda f: sum(1 for c in f.cells if c in pset), default=None)
            river_share = sum(1 for c in river.cells if c in pset) / len(river.cells) if river else 0.0
            form = "former" if former >= 0 else ("feature" if river is not None and river_share > 0.5 and seat != st["capital"] else "seat")
            provinces.append({
                "id": pid, "country": cid, "seat": seat, "settlements": members, "cells": len(pcells),
                "area_km2": round(float(mesh.area[pcells].sum())), "population": round(urban + rural_pop),
                "urban_population": round(urban), "cultures": [[k, round(v / tc, 3)] for k, v in cul.most_common(4)],
                "religions": [[k, round(v / tr, 3)] for k, v in rel.most_common(3)], "frontier": frontier,
                "capital_province": seat == st["capital"], "former_country": former, "annexed_event": annexed_event,
                "annexed_year": annexed_year, "term": term, "label_cell": _interior_cell(mesh, pcells),
                "name_spec": {"form": form, "term": term, "seat": seat, "former": former,
                              "feature": river.id if form == "feature" else -1, "culture": S[seat].culture},
            })
            st["provinces"].append(pid)
    return province_of, provinces


def _former_state(hist: History, seat, cid: int) -> tuple[int, int, int | None]:
    """The vanished state a province was taken from, if any (country, event, year)."""
    owners = [o for o in seat.owners if o[0] >= 0]
    if len(owners) < 2 or owners[-1][0] != cid:
        return -1, -1, None
    prev, (_, year, eid) = owners[-2][0], owners[-1]
    if prev == cid or eid < 0 or hist.events[eid].type not in CONQUEST_EVENTS:
        return -1, eid, year
    if hist.countries[prev].ended is None:
        return -1, eid, year
    return prev, eid, year


# ================================================================= road history
def road_history(roads: list[dict], hist: History, setting, rng: Rng, T: int) -> None:
    S = hist.settlements
    town = setting.tiers[2][1] if len(setting.tiers) > 2 else 2500
    ind_year = {int(k): v[0] for k, v in hist.industrial.items()}
    rail_era = any(e.tech in ("industrial", "modern", "future") for e in setting.eras)
    for r in roads:
        a, b = S[r["from"]], S[r["to"]]
        built = min(T, max(a.founded, b.founded, 1) + rng.randint(5, 40))
        big = a if a.population >= b.population else b
        r["built"] = built
        r["builder"] = hist.owner_at(big.id, built)
        hist_classes = [[built, "track"]]
        if r["class"] == "major":
            years = sorted({y for y, _ in a.pop_history} | {y for y, _ in b.pop_history})
            years = [y for y in years if y >= built]
            pa, pb = _series(a.pop_history, years), _series(b.pop_history, years)
            up = next((y for y, x, z in zip(years, pa, pb) if x >= town and z >= town), None)
            if up is not None and up <= T:
                hist_classes.append([max(up, built + 10), "road"])
            if rail_era:
                oa, ob = hist.owner_at(a.id, T), hist.owner_at(b.id, T)
                if oa in ind_year and ob in ind_year:
                    rail = max(ind_year[oa], ind_year[ob]) + rng.randint(5, 30)
                    if rail <= T and rail > hist_classes[-1][0]:
                        hist_classes.append([rail, "rail"])
        r["history"] = hist_classes
    majors = sorted((r for r in roads if r["class"] == "major"), key=lambda r: -len(r["cells"]))[:4]
    for r in majors:
        builder = r["builder"]
        culture = hist.countries[builder].culture if builder >= 0 else S[r["from"]].culture
        r["name_spec"] = {"culture": culture,
                          "concept": rng.choice(["great", "king", "sun", "salt", "silver", "old", "high", "long", "iron"])}


# ================================================================ output history
def output_histories(hist: History, stats: dict, setting, T: int) -> None:
    years = list(range(25, T + 1, 25))
    if not years or years[-1] != T:
        years.append(T)
    prod = [TECH[setting.era_at(y, T).tech]["productivity"] for y in years]
    totals: dict[int, list[float]] = defaultdict(lambda: [0.0] * len(years))
    for s in hist.settlements:
        pops = _series(s.pop_history, years)
        owners = _series([[o[1], o[0]] for o in s.owners], years, default=-1)
        for i, y in enumerate(years):
            if s.founded > y or (s.ruined is not None and s.ruined <= y) or owners[i] not in stats:
                continue
            totals[owners[i]][i] += pops[i] * prod[i]
    for cid, st in stats.items():
        vals = totals.get(cid, [0.0] * len(years))
        st["output_history"] = [[y, round(v)] for y, v in zip(years, vals) if y >= hist.countries[cid].founded]


# ===================================================================== factions
def build_factions(hist: History, stats: dict, relations: list[dict], disputes: list[dict], provinces: list[dict],
                   era, T: int, rng: Rng) -> list[dict]:
    factions: list[dict] = []
    alive_by_culture: dict[int, list[int]] = defaultdict(list)
    for cid in stats:
        alive_by_culture[hist.countries[cid].culture].append(cid)
    living = defaultdict(list)
    for f in hist.figures:
        if f.died is None and f.polity in stats:
            living[f.polity].append(f)
    for cid, st in sorted(stats.items()):
        c = hist.countries[cid]
        gov = st["government"]
        items: list[dict] = []

        def add(kind, weight, agenda, founded=None, event=-1, leader=-1, base=None):
            items.append({"kind": kind, "weight": max(1.0, weight), "agenda": agenda, "founded": founded,
                          "founded_event": event, "leader": leader, "base": base or {}})

        gov_event = c.governments[-1][2] if c.governments else -1
        if gov in MONARCHY:
            add("royalists", 30, [{"goal": "status_quo", "figure": st["head_of_state"], "dynasty": st["dynasty"]}],
                founded=st["government_since"], event=gov_event, base={"dynasty": st["dynasty"]})
        elif GOVERNMENTS[gov]["succession"] == "elective":
            add("ruling_party", 30, [{"goal": "status_quo", "figure": st["head_of_state"]}],
                founded=st["government_since"], event=gov_event)
        else:
            add("establishment", 30, [{"goal": "status_quo", "figure": st["head_of_state"]}],
                founded=st["government_since"], event=gov_event)
        # separatists in provinces dominated by another people
        for pvid in st.get("provinces", []):
            pv = provinces[pvid]
            k, share = pv["cultures"][0] if pv["cultures"] else (c.culture, 1.0)
            if k == c.culture or share < 0.5:
                continue
            kin = [x for x in alive_by_culture.get(k, []) if x != cid]
            goal = {"goal": "union", "country": kin[0], "province": pvid} if kin else {"goal": "independence", "province": pvid}
            seat = hist.settlements[pv["seat"]]
            add("separatists", 100 * share * pv["population"] / max(1, st["population"]) + 5, [goal],
                founded=pv["annexed_year"] or seat.owners[-1][1], event=pv["annexed_event"] if pv["annexed_event"] >= 0 else seat.owners[-1][2],
                base={"culture": k, "province": pvid})
        # revanchists: one per neighbour holding claimed land
        for d in disputes:
            if d["claimant"] == cid:
                add("revanchists", 8 + 4 * len(d["settlements"]),
                    [{"goal": "reclaim", "country": d["holder"], "settlements": d["settlements"][:3]}],
                    founded=d["since"], event=d["events"][0] if d["events"] else -1, base={"country": d["holder"]})
        # faith
        for r, share in st["religions"]:
            if r != st["state_religion"] and share >= 0.2:
                rel = hist.religions[r]
                add("religious_minority", 50 * share, [{"goal": "faith", "religion": r}],
                    founded=rel.founded, event=rel.founding_event, base={"religion": r})
        state_rel = hist.religions[st["state_religion"]]
        if gov == "theocracy" or (state_rel.kind == "organised" and "pious" in hist.cultures[c.culture].traits):
            conv = next((e for r, y, e in reversed(c.religions) if r == st["state_religion"]), -1)
            add("clergy", 14, [{"goal": "faith", "religion": st["state_religion"]}],
                founded=c.religions[-1][1], event=conv, base={"religion": st["state_religion"]})
        # merchants
        if len(st.get("ports", [])) >= 2 or len(st.get("partners", [])) >= 2:
            partner = st["partners"][0]["country"] if st.get("partners") else -1
            pacts = [x for x in hist.pacts if cid in (x["a"], x["b"])]
            leader = next((f.id for f in living[cid] if "merchant" in f.roles), -1)
            add("merchants", 10 + 2 * len(st.get("partners", [])),
                [{"goal": "trade", "country": partner}] if partner >= 0 else [{"goal": "trade"}],
                founded=min((x["since"] for x in pacts), default=None), event=pacts[0]["event"] if pacts else -1,
                leader=leader, base={"settlement": (st.get("ports") or [st["capital"]])[0]})
        # war and peace
        mine = [r for r in relations if cid in (r["a"], r["b"])]
        enemies = [r for r in mine if r["stance"] == "war"]
        hostile = [r for r in mine if r["stance"] == "hostile"]
        if enemies:
            other = enemies[0]["a"] if enemies[0]["b"] == cid else enemies[0]["b"]
            war = next((x["events"][0] for x in enemies[0]["reasons"] if x["factor"] == "at_war" and x.get("events")), -1)
            add("war_party", 16, [{"goal": "war", "country": other}], founded=hist.events[war].year if war >= 0 else None, event=war)
            add("peace_party", 10, [{"goal": "peace", "country": other}], founded=hist.events[war].year if war >= 0 else None, event=war)
        elif hostile:
            other = hostile[0]["a"] if hostile[0]["b"] == cid else hostile[0]["b"]
            add("hawks", 9, [{"goal": "war", "country": other}])
        # monarchists after the fall of a monarchy
        if gov not in MONARCHY:
            for (g0, _, _), (g1, y1, e1) in zip(c.governments, c.governments[1:]):
                if g0 in MONARCHY and g1 not in MONARCHY and T - y1 <= 200:
                    dyn = next((hist.figures[r[0]].dynasty for r in reversed(c.rulers) if r[1] < y1 and hist.figures[r[0]].dynasty >= 0), -1)
                    add("monarchists", 10, [{"goal": "restore", "dynasty": dyn, "government": g0}], founded=y1, event=e1,
                        base={"dynasty": dyn})
        # reformers led by living thinkers under autocratic rule
        if gov in MONARCHY or gov in ("military_junta", "one_party_state", "theocracy"):
            thinker = next((f.id for f in living[cid] if {"scholar", "philosopher"} & set(f.roles)), -1)
            if thinker >= 0:
                add("reformers", 7, [{"goal": "reform"}], leader=thinker, founded=hist.figures[thinker].born + 30)
        # labour movements in industrial economies
        if str(cid) in hist.industrial and era.tech in ("industrial", "modern", "future"):
            y0, e0 = hist.industrial[str(cid)]
            founded = min(T, y0 + rng.randint(15, 50))
            add("labour", 14, [{"goal": "labour"}], founded=founded, event=e0)
        # guilds in the main trading town
        market = next((sid for sid in st["settlements"][:6]
                       if hist.settlements[sid].landmarks and any(hist.landmarks[l].type in ("market", "exchange")
                                                                  for l in hist.settlements[sid].landmarks)), None)
        if market is not None and era.tech in ("ancient", "medieval", "early_modern"):
            add("guild", 6, [{"goal": "monopoly", "settlement": market}], founded=hist.settlements[market].founded + 50,
                base={"settlement": market})
        total = sum(x["weight"] for x in items)
        for x in items:
            fid = len(factions)
            influence = round(100 * x.pop("weight") / total)
            factions.append({"id": fid, "country": cid, "influence": influence, **x,
                             "name_spec": {"kind": x["kind"], "culture": c.culture,
                                           "concept": rng.choice(["unity", "order", "liberty", "progress", "tradition",
                                                                  "concord", "dawn", "iron", "crown", "people"])}})
        st["factions"] = [f["id"] for f in factions if f["country"] == cid]
    return factions
