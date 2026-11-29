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


def build_payload(world: World, world_id: str | None = None, overrides: dict | None = None) -> dict:
    cfg = world.config
    geo, res, cul, hist = world.geography, world.resources, world.cultures, world.history
    pres, names, nar = world.present, world.naming, world.narrative
    mesh = geo.mesh
    N, X = names.data, nar.data
    overrides = overrides or {}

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
        "relations": relations, "disputes": pres.disputes, "tensions": tensions,
        "alliances": hist.alliances, "pacts": hist.pacts, "industrial": hist.industrial,
        "overrides": overrides,
    }
