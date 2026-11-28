"""Cultures stage: hearths, inspirations, traits, traditions and folk religions.

A culture's traits are read from the environment around its hearth (coastal peoples
become seafarers, steppe peoples pastoralists, valley peoples agrarian). Traits later
bias the historical process, so the environment shapes behaviour, and behaviour
shapes the present.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..config import WorldConfig
from ..geography import Geography
from ..geography.biomes import BIOME_ID, FOREST_BIOMES
from ..graph import bfs_hops
from ..model import Culture, Religion, dump, load_list
from ..resources import Resources
from ..rng import Rng
from .inspirations import get_inspiration

TRAITS = ("seafaring", "pastoral", "highland", "agrarian", "mercantile", "martial", "pious", "scholarly",
          "artisanal", "expansionist", "insular", "nomadic", "egalitarian", "hierarchical")


@dataclass
class Cultures:
    cultures: list[Culture]
    religions: list[Religion]

    def to_json(self) -> dict:
        return {"cultures": dump(self.cultures), "religions": dump(self.religions)}

    @classmethod
    def from_json(cls, d: dict) -> "Cultures":
        return cls(cultures=load_list(Culture, d["cultures"]), religions=load_list(Religion, d["religions"]))


def _environment(geo: Geography, res: Resources, hearth: int) -> dict:
    hops = bfs_hops(geo.mesh.neighbors, [hearth], mask=geo.land, limit=4)
    cells = np.where(hops >= 0)[0]
    B, E = geo.biome[cells], geo.elevation_m[cells]
    frac = lambda m: float(np.mean(m)) if len(cells) else 0.0  # noqa: E731
    resources: dict[str, int] = {}
    for c in cells:
        for r in res.cell_resources.get(int(c), []):
            resources[r] = resources.get(r, 0) + 1
    return {
        "coast": frac(geo.coast[cells]),
        "forest": frac(np.isin(B, list(FOREST_BIOMES))),
        "grassland": frac(np.isin(B, [BIOME_ID["grassland"], BIOME_ID["cold_steppe"], BIOME_ID["savanna"]])),
        "mountain": frac(E > 1000),
        "hills": frac(E > 400),
        "desert": frac(B == BIOME_ID["desert"]),
        "wetland": frac(B == BIOME_ID["wetland"]),
        "river": frac(geo.river_of[cells] >= 0),
        "cold": frac(geo.temperature[cells] < 3),
        "warm": frac(geo.temperature[cells] > 19),
        "fertility": float(np.mean(res.fertility[cells])) if len(cells) else 0.0,
        "temperature": float(geo.temperature[hearth]),
        "precipitation": float(geo.precipitation[hearth]),
        "resources": resources,
    }


def _traits(env: dict, island: bool, rng: Rng) -> list[str]:
    w = {
        "seafaring": 0.2 + 3.0 * env["coast"] + (1.0 if island else 0.0),
        "pastoral": 0.1 + 3.0 * env["grassland"],
        "highland": 0.05 + 3.0 * env["mountain"],
        "agrarian": 0.2 + 2.0 * env["fertility"] + 2.0 * env["river"],
        "mercantile": 0.3 + 1.5 * env["coast"] + 1.5 * env["river"],
        "martial": 0.6 + 1.0 * env["grassland"] + 1.0 * env["mountain"],
        "pious": 0.6, "scholarly": 0.5, "artisanal": 0.5, "expansionist": 0.5,
        "insular": 0.1 + (1.2 if island else 0.0),
        "nomadic": 0.05 + 2.0 * env["desert"] + 1.0 * env["grassland"] * (1 - env["fertility"]),
        "egalitarian": 0.35, "hierarchical": 0.45,
    }
    picked = rng.sample_weighted(list(w.keys()), list(w.values()), 3)
    if "egalitarian" in picked and "hierarchical" in picked:
        picked.remove("egalitarian")
    return picked


def _materials(env: dict) -> list[str]:
    out = []
    if env["mountain"] + env["hills"] > 0.4:
        out.append("dressed stone")
    if env["forest"] > 0.3:
        out.append("timber")
    if env["desert"] > 0.2 or (env["warm"] > 0.5 and env["river"] > 0.05):
        out.append("sun-dried mudbrick")
    if env["river"] > 0.05 and env["warm"] < 0.5 and "dressed stone" not in out:
        out.append("fired brick")
    if env["wetland"] > 0.1:
        out.append("reed and thatch")
    if env["coast"] > 0.3 and env["warm"] > 0.4:
        out.append("coral stone")
    return out or ["fieldstone and timber"]


def _staples(env: dict) -> list[str]:
    t, p, r = env["temperature"], env["precipitation"], env["resources"]
    out = []
    if "rice" in r or (t > 17 and p > 1100):
        out.append("rice")
    elif t < 6:
        out.append("rye and barley")
    elif t > 20 and p < 900:
        out.append("millet and sorghum")
    elif t > 21:
        out.append("tubers and plantains")
    else:
        out.append("wheat bread")
    if env["coast"] > 0.25 or "fish" in r:
        out.append("fish")
    if env["grassland"] > 0.3 or "livestock" in r:
        out.append("dairy and mutton")
    if env["desert"] > 0.2:
        out.append("dates")
    if "wine" in r:
        out.append("wine")
    if t > 13 and p < 900 and env["hills"] > 0.2:
        out.append("olives")
    return out[:3]


def _traditions(env: dict, traits: list[str], insp, rng: Rng) -> list[dict]:
    pool: list[tuple[float, dict]] = [
        (1.2, {"type": "festival", "concepts": ["harvest", "moon"], "text": "marks the end of the harvest with a night of lanterns and shared bread"}),
        (0.8, {"type": "festival", "concepts": ["sun", "dawn"], "text": "greets the longest day with processions to the high places"}),
        (0.6, {"type": "custom", "text": "names children only after their first winter"}),
        (0.6, {"type": "custom", "text": "seals every agreement with an exchange of salt"}),
    ]
    if env["coast"] > 0.25:
        pool.append((2.0, {"type": "festival", "concepts": ["sea"], "text": "blesses the fishing fleets before the spring sailing"}))
    if env["cold"] > 0.3:
        pool.append((2.0, {"type": "festival", "concepts": ["snow", "fire"], "text": "keeps great fires burning through the darkest night of winter"}))
    if env["river"] > 0.06:
        pool.append((1.6, {"type": "festival", "concepts": ["river", "water"], "text": "honours the flood that waters the fields"}))
    if "pastoral" in traits or "nomadic" in traits:
        pool.append((2.0, {"type": "rite", "text": "measures a family's standing by its herds, and gifts of animals bind clans together"}))
    if "highland" in traits:
        pool.append((1.8, {"type": "rite", "text": "sends the young on a solitary climb to a mountain shrine before they are counted as adults"}))
    if "martial" in traits:
        pool.append((1.6, {"type": "custom", "text": "holds wrestling and archery contests at every gathering"}))
    if "mercantile" in traits:
        pool.append((1.6, {"type": "custom", "text": "regards a merchant's word as binding as a written oath"}))
    if "scholarly" in traits:
        pool.append((1.6, {"type": "custom", "text": "keeps chronicles in every major temple, recited aloud each year"}))
    if "egalitarian" in traits:
        pool.append((1.6, {"type": "law", "text": "settles disputes in open assemblies of household heads"}))
    if "hierarchical" in traits:
        pool.append((1.6, {"type": "law", "text": "ranks families by ancient lineage, recorded in carefully kept genealogies"}))
    if "artisanal" in traits:
        pool.append((1.6, {"type": "craft", "text": "is renowned for its metalwork and fine textiles"}))
    for custom in insp.customs:
        pool.append((1.4, {"type": "practice", "text": custom}))
    return rng.sample_weighted([p[1] for p in pool], [p[0] for p in pool], 3)


DOMAINS_BASE = ["sky", "sun", "moon", "harvest", "hearth", "death", "storm", "wisdom", "craft"]


def _folk_religion(rid: int, cultures: list[Culture], geo: Geography, rng: Rng) -> Religion:
    lead = cultures[0]
    insp = get_inspiration(lead.inspirations[0][0])
    env = lead.environment
    weights = dict(insp.deity_weights) or {"pantheon": 1}
    if env["forest"] > 0.4 or env["wetland"] > 0.1:
        weights["animist"] = weights.get("animist", 0) + 1.5
    structure = rng.weighted(list(weights.keys()), list(weights.values()))
    if structure == "monotheist" and rng.random() < 0.5:
        structure = "pantheon"          # folk faiths rarely start monotheistic

    domain_w = {d: 1.0 for d in DOMAINS_BASE}
    if env["coast"] > 0.2:
        domain_w["sea"] = 3.0
    if env["river"] > 0.05:
        domain_w["river"] = 2.5
    if env["mountain"] > 0.15:
        domain_w["mountain"] = 2.5
    if env["forest"] > 0.3:
        domain_w["forest"] = 2.5
    if env["grassland"] > 0.3:
        domain_w["horses"] = 2.0
    if "martial" in lead.traits:
        domain_w["war"] = 2.5
    if "mercantile" in lead.traits:
        domain_w["trade"] = 2.0
    if env["desert"] > 0.2:
        domain_w["sun"] = 3.0
    domains = list(domain_w.keys())
    dweights = list(domain_w.values())

    deities: list[dict] = []
    if structure == "pantheon":
        for i, d in enumerate(rng.sample_weighted(domains, dweights, rng.randint(4, 7))):
            deities.append({"domain": d, "rank": "chief" if i == 0 else "major" if i < 3 else "minor"})
    elif structure == "animist":
        for d in rng.sample_weighted(domains, dweights, 3):
            deities.append({"domain": d, "rank": "spirit"})
    elif structure == "ancestor":
        deities = [{"domain": "ancestors", "rank": "chief"}, {"domain": "sky", "rank": "major"},
                   {"domain": "earth", "rank": "major"}]
    elif structure == "dualist":
        deities = [{"domain": "light", "rank": "chief"}, {"domain": "darkness", "rank": "adversary"}]
    elif structure == "philosophical":
        deities = [{"domain": "harmony", "rank": "principle"}, {"domain": "heaven", "rank": "major"}]
    else:
        deities = [{"domain": "creation", "rank": "chief"}]

    sacred: list[int] = []
    hx, hy = geo.mesh.points[lead.hearth]
    candidates = [f for f in geo.features if f.kind in ("mountain_range", "river", "lake")]
    candidates.sort(key=lambda f: (geo.mesh.points[f.label_cell][0] - hx) ** 2 + (geo.mesh.points[f.label_cell][1] - hy) ** 2)
    for f in candidates[:2]:
        d = ((geo.mesh.points[f.label_cell][0] - hx) ** 2 + (geo.mesh.points[f.label_cell][1] - hy) ** 2) ** 0.5
        if d < geo.mesh.spacing * 9:
            sacred.append(f.id)

    practice_pool = {
        "pantheon": ["festival sacrifices of grain and wine", "temple oracles consulted before war", "household shrines to the hearth god"],
        "animist": ["offerings left at springs and great trees", "shamans who mediate with the spirits", "taboos on felling certain groves"],
        "ancestor": ["ancestor tablets kept in every household", "annual tomb-sweeping days", "genealogies recited at funerals"],
        "dualist": ["sacred fires that must never go out", "purity rites before entering temples", "the struggle of light against darkness re-enacted each year"],
        "philosophical": ["contemplative retreats", "codes of conduct taught to every child", "rites of balance at the solstices"],
        "monotheist": ["daily communal prayer", "a written canon of law", "pilgrimage to the holy city"],
    }
    practices = rng.sample(practice_pool.get(structure, practice_pool["pantheon"]), 2)
    if sacred:
        practices.append("pilgrimage to a sacred site")
    return Religion(id=rid, kind="folk", structure=structure, cultures=[c.id for c in cultures], deities=deities,
                    sacred_features=sacred, practices=practices, naming_culture=lead.id)


def generate_cultures(cfg: WorldConfig, geo: Geography, res: Resources) -> Cultures:
    rng = Rng(cfg.stage_seed("cultures"))
    landmasses = [f for f in geo.features if f.kind in ("continent", "island") and len(f.cells) >= 25]
    landmasses.sort(key=lambda f: -len(f.cells))
    total = sum(len(f.cells) for f in landmasses) or 1
    scifi = cfg.setting == "scifi"
    n_cultures = int(np.clip(round(cfg.countries * 0.5 + 1), 3, 14))

    # allocate hearths to landmasses (largest remainder), every continent gets one
    alloc = {f.id: 0 for f in landmasses}
    if scifi:
        alloc[landmasses[0].id] = min(n_cultures, 5)
    else:
        for f in landmasses:
            if f.kind == "continent":
                alloc[f.id] = 1
        remaining = max(0, n_cultures - sum(alloc.values()))
        shares = {f.id: len(f.cells) / total * n_cultures - alloc[f.id] for f in landmasses}
        for fid in sorted(shares, key=lambda k: -shares[k])[:remaining]:
            alloc[fid] += 1

    sites_by_lm: dict[int, list] = {}
    for s in res.sites:
        sites_by_lm.setdefault(int(geo.landmass[s.cell]), []).append(s)

    insp_list = list(cfg.inspirations)
    rng.shuffle(insp_list)
    cultures: list[Culture] = []
    pts = geo.mesh.points
    for li, f in enumerate(landmasses):
        k = alloc[f.id]
        sites = sites_by_lm.get(f.id, [])
        if k <= 0 or not sites:
            continue
        primary = insp_list[li % len(insp_list)]
        hearths: list[int] = []
        landing = sites[0].cell
        for _ in range(k):
            best, best_v = None, -1.0
            for s in sites[:max(12, len(sites))]:
                if s.cell in hearths:
                    continue
                if hearths:
                    d = min(float(np.hypot(*(pts[h] - pts[s.cell]))) for h in hearths)
                    if scifi:
                        d = min(d, geo.mesh.spacing * 6) - 0.2 * float(np.hypot(*(pts[landing] - pts[s.cell])))
                    v = (d + 1.0) * (0.3 + s.score)
                else:
                    v = s.score
                if v > best_v:
                    best, best_v = s.cell, v
            if best is None:
                break
            hearths.append(best)
        for h in hearths:
            cid = len(cultures)
            if scifi:
                main = insp_list[cid % len(insp_list)]
            else:
                main = primary if (len(insp_list) == 1 or rng.random() < 0.72) else rng.pick(insp_list)
            inspirations = [[main, 1.0]]
            others = [i for i in insp_list if i != main]
            if others and rng.random() < cfg.blending:
                inspirations = [[main, 0.68], [rng.pick(others), 0.32]]
            env = _environment(geo, res, h)
            island = f.kind == "island"
            traits = _traits(env, island, rng)
            insp = get_inspiration(main)
            arch = rng.sample(list(insp.architecture), min(3, len(insp.architecture)))
            if len(inspirations) > 1:
                arch.append(rng.pick(list(get_inspiration(inspirations[1][0]).architecture)))
            cultures.append(Culture(
                id=cid, hearth=int(h), landmass=f.id, inspirations=inspirations, traits=traits,
                architecture=arch, materials=_materials(env), traditions=_traditions(env, traits, insp, rng),
                staples=_staples(env), religion=-1, proto=-1, environment=env))

    # related languages: cultures sharing landmass and primary inspiration share a proto-language
    protos: dict[tuple[int, str], int] = {}
    for c in cultures:
        key = (c.landmass, c.inspirations[0][0])
        c.proto = protos.setdefault(key, len(protos))

    # folk religions: related cultures often share one
    religions: list[Religion] = []
    groups: dict[int, list[Culture]] = {}
    for c in cultures:
        groups.setdefault(c.proto, []).append(c)
    for proto in sorted(groups):
        members = groups[proto]
        clusters: list[list[Culture]] = []
        for c in members:
            if clusters and rng.random() < 0.6:
                clusters[-1].append(c)
            else:
                clusters.append([c])
        for cl in clusters:
            rel = _folk_religion(len(religions), cl, geo, rng)
            religions.append(rel)
            for c in cl:
                c.religion = rel.id
    return Cultures(cultures=cultures, religions=religions)
