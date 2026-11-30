"""Client payload: merges stage outputs into one document for the atlas UI.

Structure (entities), names, narrative and present-day statistics are stored in
separate stages; the client wants one record per entity. User overrides (renames,
notes) are applied last.
"""
from __future__ import annotations

import numpy as np

from . import GENERATOR_VERSION
from .geography.biomes import BIOME_TABLE
from .model import dump
from .pipeline import World
from .resources import RESOURCES
from .settings import GOVERNMENTS, TECH, get_setting


def _merge(base: dict, *extra: dict | None) -> dict:
    for e in extra:
        if e:
            base.update(e)
    return base


def _economy(pres, N: dict) -> dict | None:
    E = getattr(pres, "economy", None) or {}
    if not E:
        return None
    firms = [dict({k: v for k, v in f.items() if k != "name_spec"}, name=N.get("firms", {}).get(str(f["id"]), {}).get("name", ""))
             for f in E.get("firms", [])]
    return dict(E, firms=firms)


def _wildlife(world, N: dict, X: dict, ov) -> dict | None:
    from .wildlife import likeness_of
    wl = world.stages.get("wildlife")
    if wl is None or not wl.species:
        return None
    species = []
    for sp in wl.species:
        d = {k: v for k, v in sp.items() if k != "name_spec"}
        d["likeness"] = likeness_of(sp)
        species.append(_merge(d, N.get("species", {}).get(str(sp["id"])), {"text": X.get("species", {}).get(str(sp["id"]), {})},
                              ov("species", sp["id"])))
    return {"species": species, "national": wl.national}


PERSON_DROP = ("wants_children", "spouse_only", "line")
# fields left out of the payload when they hold their default (the client fills them back in)
PERSON_DEFAULTS = {"figure": -1, "family": -1, "death": "", "father": -1, "mother": -1, "spouses": [], "moves": [], "ties": [],
                   "life": [], "title": "", "notable": "", "issue": 0, "died": None, "religion": -1, "faction": -1,
                   "occupation": "", "ancestor": None}


def _society(world, N: dict, X: dict, ov) -> dict | None:
    soc = world.stages.get("society")
    if soc is None:
        return None
    people = []
    for p in soc.people:
        d = {k: v for k, v in p.items() if k not in PERSON_DROP and (k not in PERSON_DEFAULTS or PERSON_DEFAULTS[k] != v)}
        if d.get("birthplace") == p["home"]:
            d.pop("birthplace")
        if p.get("line"):
            d["main_line"] = True
        n = N.get("people", {}).get(str(p["id"]), {})
        d["name"], d["given"] = n.get("name", ""), n.get("given", "")
        if p["family"] < 0:
            d["family_name"] = n.get("family_name", "")
        bio = X.get("people", {}).get(str(p["id"]))
        if bio:
            d["text"] = bio
        people.append(_merge(d, ov("person", p["id"])))
    families = [_merge(dict(f), N.get("families", {}).get(str(f["id"])), {"text": X.get("families", {}).get(str(f["id"]), {})},
                       ov("family", f["id"])) for f in soc.families]
    return {"people": people, "families": families, "migrations": soc.migrations, "communities": soc.communities,
            "demographics": soc.demographics, "classes": soc.classes,
            "text": X.get("society", {})}


def build_city(world: World, sid: int) -> dict | None:
    """One town's districts, places, streets, history and plan with their names and prose (served on demand)."""
    cit = world.stages.get("cities")
    if cit is None or not (0 <= sid < len(cit.cities)):
        return None
    city = cit.cities[sid]
    N = world.naming.data.get("cities", {}).get(str(sid), {})
    X = world.narrative.data.get("cities", {}).get(str(sid), {})

    def merged(items, names, texts, text_key="text"):
        out = []
        for i, it in enumerate(items):
            d = dict(it)
            if i < len(names):
                d.update(names[i])
            if i < len(texts):
                d[text_key] = texts[i]
            out.append(d)
        return out

    return {**{k: city[k] for k in ("settlement", "type", "layout", "traits", "size", "trend", "peak", "walls", "plan")},
            "overview": X.get("overview", ""),
            "districts": merged(city["districts"], N.get("districts", []), X.get("districts", [])),
            "places": merged(city["places"], N.get("places", []), X.get("places", [])),
            "streets": merged(city["streets"], N.get("streets", []), []),
            "history": merged(city["history"], [], X.get("history", []))}


ELEMENT_FIELDS = ("id", "category", "kind", "culture", "born", "status", "faded", "revived", "parents", "fusion", "town", "community",
                  "species", "figure", "event", "landmark", "settlement", "country", "religion", "domain", "form", "main", "second",
                  "method", "occasion", "what", "material", "colour", "family", "instrument", "style", "codified", "label")


def build_heritage(world: World, cid: int) -> dict | None:
    """One people's traditions in all ten categories, their own and those they took up, with names in their own tongue,
    descriptions, how each was acquired, and their influences (served on demand)."""
    her = world.stages.get("heritage")
    if her is None or not (0 <= cid < len(her.profiles)):
        return None
    prof = her.profiles[cid]
    N = world.naming.data.get("heritage", {})
    X = world.narrative.data.get("heritage", {})
    XE = X.get("elements", {})
    elements = []
    for key, (year, via, frm, ev) in sorted(prof["holds"].items(), key=lambda kv: (kv[1][0], int(kv[0]))):
        e = her.elements[int(key)]
        d = {k: e[k] for k in ELEMENT_FIELDS if k in e}
        n = N.get(key, {})
        local = (n.get("local") or {}).get(str(cid))
        d["name"] = local["name"] if local else n.get("name")
        d["origin_name"] = n.get("name")
        d["native"], d["gloss"] = n.get("native"), n.get("gloss")
        d["loan"] = bool(local and local.get("loan"))
        d["text"] = XE.get(key, {}).get("text", "")
        if via != "origin":
            d["acquired"] = {"year": year, "via": via, "from": frm, "event": ev,
                             "text": XE.get(key, {}).get("adoptions", {}).get(str(cid), "")}
        else:
            d["spread"] = [[x[0], x[1], x[2]] for x in e["spread"]]
        elements.append(d)
    countries = {k.id for k in world.history.countries if k.culture == cid}
    towns = {s.id for s in world.history.settlements if s.culture == cid}
    rivalries = [rv for rv in her.rivalries if (rv["kind"] == "towns" and (rv["a"] in towns or rv["b"] in towns))
                 or (rv["kind"] == "nations" and (rv["a"] in countries or rv["b"] in countries))]
    contacts = [c for c in her.contacts if c["to"] == cid or c["from"] == cid]
    ct = X.get("cultures", {}).get(str(cid), {})
    return {"culture": cid, "own": prof["own"], "adopted": prof["adopted"], "given": prof["given"],
            "influences": prof["influences"], "portrait": ct.get("portrait", ""), "influence_text": ct.get("influence", ""),
            "elements": elements, "rivalries": [dict(rv, sport_name=(N.get(str(rv["sport"]), {}) or {}).get("name")) for rv in rivalries],
            "contacts": contacts}


def _heritage_summary(world: World) -> dict | None:
    her = world.stages.get("heritage")
    if her is None:
        return None
    edges: dict[tuple, int] = {}
    for e in her.elements:
        for dst, year, via, src, ev in e["spread"]:
            key = (e["culture"], dst)
            edges[key] = edges.get(key, 0) + 1
    return {"edges": [[a, b, n] for (a, b), n in sorted(edges.items())],
            "summary": {str(p["culture"]): {"own": p["own"], "adopted": p["adopted"], "given": p["given"]} for p in her.profiles}}


FORCE_DROP = ("name_spec",)


def _military(world: World, N: dict, X: dict, ov) -> dict | None:
    """Armed forces, installations, equipment, programmes, the chronicle, war records and careers, with names, prose and
    the integrity report."""
    mil = world.stages.get("military")
    if mil is None or not mil.countries:
        return None
    from .military_check import validate_military
    NM, XM = N.get("military", {}), X.get("military", {})
    pts = world.geography.mesh.points

    def named(items, kind, names, texts):
        out = []
        for it in items:
            d = {k: v for k, v in it.items() if k not in FORCE_DROP}
            d.update(names.get(str(it["id"]), {}))
            d["text"] = texts.get(str(it["id"]), "")
            out.append(_merge(d, ov(kind, it["id"])))
        return out
    installations = named(mil.installations, "installation", NM.get("installations", {}), XM.get("installations", {}))
    for d in installations:
        d["x"], d["y"] = round(float(pts[d["cell"], 0]), 1), round(float(pts[d["cell"], 1]), 1)
    chron_text = XM.get("chronicle", [])
    countries = {}
    for cid, prof in mil.countries.items():
        p = dict(prof)
        p["text"] = XM.get("countries", {}).get(cid, {})
        cul = dict(prof["culture"])
        for key in ("decorations", "associations", "songs"):
            nm = NM.get(key, {}).get(cid, [])
            cul[key] = [dict({k: v for k, v in x.items() if k != "name_spec"}, **(nm[i] if i < len(nm) else {}))
                        for i, x in enumerate(prof["culture"].get(key, []))]
        p["culture"] = cul
        p["emblem"] = NM.get("emblems", {}).get(cid)
        countries[cid] = p
    return {
        "countries": countries,
        "forces": named(mil.forces, "force", NM.get("forces", {}), XM.get("forces", {})),
        "installations": installations,
        "equipment": named(mil.equipment, "equipment", NM.get("equipment", {}), XM.get("equipment", {})),
        "programmes": [dict(p, **NM.get("programmes", {}).get(str(p["id"]), {})) for p in mil.programmes],
        "chronicle": [dict(e, text=chron_text[e["id"]] if e["id"] < len(chron_text) else "") for e in mil.chronicle],
        "wars": {k: dict(v, text=XM.get("wars", {}).get(k, "")) for k, v in mil.wars.items()},
        "careers": {k: dict(v, text=XM.get("careers", {}).get(k, "")) for k, v in mil.careers.items()},
        "world": mil.world,
        "issues": validate_military(world),
    }


def build_payload(world: World, world_id: str | None = None, overrides: dict | None = None) -> dict:
    cfg = world.config
    geo, res, cul, hist = world.geography, world.resources, world.cultures, world.history
    pres, names, nar = world.present, world.naming, world.narrative
    mesh = geo.mesh
    N, X = names.data, nar.data
    overrides = overrides or {}

    cities = world.stages.get("cities")

    def ov(kind: str, id_: int) -> dict:
        return overrides.get(f"{kind}:{id_}", {})

    countries = []
    for c in hist.countries:
        d = _merge(dump(c), N.get("countries", {}).get(str(c.id)), {"text": X["countries"].get(str(c.id), {})},
                   {"stats": pres.countries.get(str(c.id))}, ov("country", c.id))
        countries.append(d)
    settlements = []
    for s in hist.settlements:
        d = dump(s)
        d["x"], d["y"] = round(float(mesh.points[s.cell, 0]), 1), round(float(mesh.points[s.cell, 1]), 1)
        _merge(d, N.get("settlements", {}).get(str(s.id)), {"text": X["settlements"].get(str(s.id), {})},
               {"stats": pres.settlements.get(str(s.id), {})}, ov("settlement", s.id))
        if cities is not None and s.id < len(cities.cities):
            cc = cities.cities[s.id]
            d["city"] = {"type": cc["type"], "layout": cc["layout"], "districts": len(cc["districts"]),
                         "places": len(cc["places"]), "trend": cc["trend"]}
        settlements.append(d)
    figures = [_merge(dump(f), N.get("figures", {}).get(str(f.id)), {"text": X["figures"].get(str(f.id), {})},
                      ov("figure", f.id)) for f in hist.figures]
    dynasties = [_merge(dump(d), N.get("dynasties", {}).get(str(d.id)), ov("dynasty", d.id)) for d in hist.dynasties]
    events = []
    for e in hist.events:
        d = dump(e)
        d.update(X["events"].get(str(e.id), {}))
        if str(e.id) in N.get("events", {}):
            d["name"] = N["events"][str(e.id)]["name"]
        _merge(d, ov("event", e.id))
        events.append(d)
    landmarks = [_merge(dump(l), N.get("landmarks", {}).get(str(l.id)), ov("landmark", l.id)) for l in hist.landmarks]
    cultures = [_merge(dump(c), N.get("cultures", {}).get(str(c.id)), {"language": N.get("languages", {}).get(str(c.id))},
                       {"text": X["cultures"].get(str(c.id), {})}, ov("culture", c.id)) for c in (hist.cultures or cul.cultures)]
    religions = [_merge(dump(r), N.get("religions", {}).get(str(r.id)), {"text": X["religions"].get(str(r.id), {})},
                        ov("religion", r.id)) for r in hist.religions]
    features = []
    for f in geo.features:
        d = dump(f)
        d.pop("cells")
        d["size"] = len(f.cells)
        if f.kind == "river":
            d["cells"] = f.cells
        if f.kind == "mountain_range":
            d["spine"] = f.data.get("spine", [])
        _merge(d, N.get("features", {}).get(str(f.id)), {"text": X["features"].get(str(f.id), {})}, ov("feature", f.id))
        features.append(d)

    provinces = [_merge(dict(pv), N.get("provinces", {}).get(str(pv["id"])), {"text": X.get("provinces", {}).get(str(pv["id"]), {})},
                        ov("province", pv["id"])) for pv in pres.provinces]
    factions = [_merge(dict(fa), N.get("factions", {}).get(str(fa["id"])), {"text": X.get("factions", {}).get(str(fa["id"]), {})},
                       ov("faction", fa["id"])) for fa in pres.factions]
    roads = [dict(r, name=N.get("roads", {}).get(str(i), {}).get("name", "")) for i, r in enumerate(pres.roads)]
    relations = [dict(r, summary=X["relations"][i] if i < len(X["relations"]) else "") for i, r in enumerate(pres.relations)]
    tensions = [dict(t, text=X["tensions"][i] if i < len(X["tensions"]) else "") for i, t in enumerate(pres.tensions)]

    flat = lambda a, nd=1: np.round(np.asarray(a, dtype=float).ravel(), nd).tolist()  # noqa: E731
    cell_res = {str(k): v for k, v in res.cell_resources.items()}
    for k, v in pres.extra_resources.items():
        cell_res.setdefault(k, [])
        cell_res[k] = cell_res[k] + [x for x in v if x not in cell_res[k]]
    setting = get_setting(cfg.setting)
    river_feature = {f.data.get("river_index"): f.id for f in geo.features if f.kind == "river"}
    water_feature = np.where(geo.water == 1, geo.sea_region, -1).astype(int)
    for f in geo.features:
        if f.kind in ("lake", "salt_flat"):
            water_feature[f.cells] = f.id

    return {
        "id": world_id, "name": cfg.name, "config": cfg.to_dict(), "generator": GENERATOR_VERSION,
        "presentYear": hist.present_year, "calendar": hist.calendar, "eras": hist.eras, "world": pres.world,
        "setting": {"key": setting.key, "label": setting.label, "tiers": [t for t, _ in setting.tiers]},
        "timings": world.timings,
        "map": {
            "width": mesh.width, "height": mesh.height, "spacing": mesh.spacing,
            "vertices": flat(mesh.vertices), "points": flat(mesh.points), "polygons": mesh.polygons,
            "edges": mesh.edges.ravel().tolist(),
            "elevation": np.round(geo.elevation_m).astype(int).tolist(), "water": geo.water.astype(int).tolist(),
            "biome": geo.biome.astype(int).tolist(), "temperature": np.round(geo.temperature, 1).tolist(),
            "precipitation": np.round(geo.precipitation).astype(int).tolist(),
            "landmass": geo.landmass.astype(int).tolist(), "territory": pres.territory.astype(int).tolist(),
            "waterFeature": water_feature.tolist(),
            "catchment": pres.catchment.astype(int).tolist(), "fertility": np.round(res.fertility, 2).tolist(),
            "rivers": [{"cells": r["cells"], "outlet": r["outlet"], "outletKind": r["outlet_kind"],
                        "flux": round(r["max_flux"], 2), "feature": river_feature.get(r["id"], -1),
                        "fluxes": [round(float(geo.flux[c]), 2) for c in r["cells"]]} for r in geo.rivers],
            "riverThreshold": geo.river_threshold,
            "roads": roads, "seaLanes": pres.sea_lanes, "tradeRoutes": pres.trade_routes,
            "province": pres.province_of.astype(int).tolist() if len(pres.province_of) else [-1] * mesh.n,
            "resources": cell_res,
        },
        "biomes": [{"id": b[0], "key": b[1], "name": b[2], "color": b[3]} for b in BIOME_TABLE],
        "resourceTypes": {k: {"label": v[0], "category": v[1], "value": v[2], "industry": v[3]} for k, v in RESOURCES.items()},
        "governments": {k: {"label": v["label"], "title": list(v["title"]), "succession": v["succession"]}
                        for k, v in GOVERNMENTS.items()},
        "tech": TECH,
        "entities": {"countries": countries, "settlements": settlements, "figures": figures, "dynasties": dynasties,
                     "events": events, "landmarks": landmarks, "cultures": cultures, "religions": religions,
                     "features": features, "provinces": provinces, "factions": factions},
        "priceHistory": hist.price_history,
        "economy": _economy(pres, N),
        "wildlife": _wildlife(world, N, X, ov),
        "news": world.stages["news"].to_json() if "news" in world.stages else None,
        "society": _society(world, N, X, ov),
        "heritage": _heritage_summary(world),
        "military": _military(world, N, X, ov),
        "relations": relations, "disputes": pres.disputes, "tensions": tensions,
        "alliances": hist.alliances, "pacts": hist.pacts, "industrial": hist.industrial,
        "overrides": overrides,
    }
