"""Resources stage: fertility, natural resources and candidate settlement sites.

Sites are scored purely from geography (water, fertility, harbours, confluences,
defensible ground, nearby deposits). Each site keeps the factors that made it
attractive; those factors become a settlement's "reason for existing".
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .config import WorldConfig
from .geography import Geography
from .geography.biomes import BIOME_ID, FERTILITY, FOREST_BIOMES, HABITABILITY
from .graph import bfs_hops
from .model import Site, dump, load_list
from .rng import Rng
from .settings import get_setting

# label, category, base value, industry
RESOURCES: dict[str, tuple[str, str, float, str]] = {
    "grain": ("Grain", "food", 1.0, "grain farming"),
    "rice": ("Rice", "food", 1.0, "rice cultivation"),
    "livestock": ("Livestock", "food", 1.0, "herding"),
    "horses": ("Horses", "strategic", 1.6, "horse breeding"),
    "fish": ("Fish", "food", 0.9, "fishing"),
    "timber": ("Timber", "material", 1.0, "forestry"),
    "furs": ("Furs", "luxury", 1.5, "fur trapping"),
    "salt": ("Salt", "material", 1.4, "salt works"),
    "stone": ("Building stone", "material", 0.8, "quarrying"),
    "marble": ("Marble", "luxury", 1.6, "marble quarrying"),
    "iron": ("Iron", "metal", 1.8, "iron mining"),
    "copper": ("Copper", "metal", 1.5, "copper mining"),
    "tin": ("Tin", "metal", 1.6, "tin mining"),
    "gold": ("Gold", "precious", 3.0, "gold mining"),
    "silver": ("Silver", "precious", 2.4, "silver mining"),
    "gems": ("Gemstones", "precious", 2.8, "gem cutting"),
    "wine": ("Wine", "luxury", 1.6, "viticulture"),
    "spices": ("Spices", "luxury", 2.4, "spice growing"),
    "cotton": ("Cotton", "material", 1.3, "cotton growing"),
    "wool": ("Wool", "material", 1.2, "wool and weaving"),
    "silk": ("Silk", "luxury", 2.6, "silk production"),
    "dyes": ("Dyes", "luxury", 2.0, "dye works"),
    "coal": ("Coal", "energy", 1.6, "coal mining"),
    "oil": ("Oil", "energy", 2.6, "oil extraction"),
    "uranium": ("Uranium", "energy", 3.0, "uranium mining"),
    "rare_earths": ("Rare earths", "strategic", 2.8, "rare-earth mining"),
    "aether_crystals": ("Aether crystals", "exotic", 3.2, "crystal mining"),
    "moonsilver": ("Moonsilver", "exotic", 3.0, "moonsilver mining"),
    "witchwood": ("Witchwood", "exotic", 2.2, "witchwood harvesting"),
    "aether_gas": ("Aether gas", "energy", 2.8, "aether-gas extraction"),
    "exotic_crystals": ("Exotic crystals", "exotic", 3.2, "crystal extraction"),
    "helium_ice": ("Helium ice", "energy", 2.8, "helium-ice mining"),
    "biotech_flora": ("Biotech flora", "exotic", 2.6, "biotech cultivation"),
    "scrap": ("Scrap metal", "material", 1.2, "scavenging"),
    "salvage": ("Old-world salvage", "strategic", 2.2, "salvage"),
}
DERIVED_RESOURCES = {"scrap", "salvage"}   # placed from ruins during the present stage


@dataclass
class Resources:
    fertility: np.ndarray
    cell_resources: dict[int, list[str]]
    sites: list[Site]
    harbour: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=bool))

    def to_json(self) -> dict:
        return {"fertility": np.round(self.fertility, 3).tolist(),
                "cell_resources": {str(k): v for k, v in self.cell_resources.items()},
                "sites": dump(self.sites), "harbour": self.harbour.astype(int).tolist()}

    @classmethod
    def from_json(cls, d: dict) -> "Resources":
        return cls(fertility=np.array(d["fertility"]),
                   cell_resources={int(k): v for k, v in d["cell_resources"].items()},
                   sites=load_list(Site, d["sites"]), harbour=np.array(d["harbour"], dtype=bool))


def _place_clusters(geo: Geography, mask: np.ndarray, n_clusters: int, size: tuple[int, int], rng: Rng,
                    weights: np.ndarray | None = None) -> list[int]:
    cand = np.where(mask)[0]
    if not len(cand) or n_clusters <= 0:
        return []
    w = weights[cand] if weights is not None else np.ones(len(cand))
    out: list[int] = []
    for _ in range(n_clusters):
        centre = int(rng.weighted(list(cand), list(w)))
        cluster = [centre]
        target = rng.randint(*size)
        frontier = list(geo.mesh.neighbors[centre])
        while frontier and len(cluster) < target:
            c = frontier.pop(int(rng.random() * len(frontier)))
            if mask[c] and c not in cluster:
                cluster.append(c)
                frontier.extend(geo.mesh.neighbors[c])
        out.extend(cluster)
    return out


def generate_resources(cfg: WorldConfig, geo: Geography) -> Resources:
    rng = Rng(cfg.stage_seed("resources"))
    setting = get_setting(cfg.setting)
    mesh = geo.mesh
    n = mesh.n
    land = geo.land
    T, P, E, B = geo.temperature, geo.precipitation, geo.elevation_m, geo.biome
    river = geo.river_of >= 0
    near_river = river | np.array([any(river[nb] for nb in mesh.neighbors[c]) for c in range(n)])
    lake_shore = land & np.array([any(geo.water[nb] == 2 for nb in mesh.neighbors[c]) for c in range(n)])
    biome_in = lambda *keys: np.isin(B, [BIOME_ID[k] for k in keys])  # noqa: E731

    # ---------------------------------------------------------------- fertility
    fert = FERTILITY[B] * (0.6 + 0.4 * np.minimum(1.0, P / 800.0))
    fert *= 1.0 - np.clip((E - 800.0) / 2000.0, 0.0, 0.8)
    fert *= np.where(near_river, 1.25, 1.0)
    fert = np.where(land, fert, 0.0)

    # ---------------------------------------------------------------- resources
    allowed = [r for r in setting.resources if r in RESOURCES and r not in DERIVED_RESOURCES]
    land_n = int(land.sum())
    scale = land_n / 2800.0 * (0.7 + 0.6 * cfg.economic_complexity)
    hills = land & (E > 450)
    mountains = land & (E > 1100)
    cell_res: dict[int, list[str]] = {}

    def put(cells, res):
        for c in cells:
            lst = cell_res.setdefault(int(c), [])
            if res not in lst and len(lst) < 3:
                lst.append(res)

    def sample(mask, p, res):
        cand = np.where(mask)[0]
        put([c for c in cand if rng.random() < p], res)

    for res in allowed:
        if res == "grain":
            sample(land & (fert > 0.62) & (T < 21) & (T > 3), 0.5, res)
        elif res == "rice":
            sample(land & (T > 16) & (P > 1000) & (E < 600) & (near_river | biome_in("wetland") | geo.coast), 0.55, res)
        elif res == "livestock":
            sample(biome_in("grassland", "savanna", "cold_steppe", "shrubland"), 0.2, res)
        elif res == "horses":
            put(_place_clusters(geo, biome_in("grassland", "cold_steppe", "savanna") & (E < 900), int(5 * scale), (2, 6), rng), res)
        elif res == "fish":
            sample((geo.coast | lake_shore) & land, 0.45, res)
        elif res == "timber":
            sample(np.isin(B, list(FOREST_BIOMES)), 0.3, res)
        elif res == "furs":
            sample(biome_in("taiga", "tundra"), 0.3, res)
        elif res == "salt":
            put(_place_clusters(geo, (biome_in("desert") & geo.coast) | (hills & (P < 500)), int(4 * scale), (1, 3), rng), res)
        elif res == "stone":
            sample(hills & ~mountains, 0.08, res)
        elif res == "marble":
            put(_place_clusters(geo, hills & (T > 10), int(3 * scale), (1, 3), rng), res)
        elif res in ("iron", "copper", "tin", "silver", "gold", "gems", "rare_earths", "uranium",
                     "aether_crystals", "moonsilver", "exotic_crystals"):
            rarity = {"iron": 9, "copper": 6, "tin": 4, "silver": 4, "gold": 3, "gems": 3, "rare_earths": 3,
                      "uranium": 2, "aether_crystals": 3, "moonsilver": 2, "exotic_crystals": 4}[res]
            mask = hills | (biome_in("desert") & (res in ("gems", "uranium", "exotic_crystals")))
            put(_place_clusters(geo, mask, int(rarity * scale), (1, 4), rng, weights=np.maximum(E, 1.0)), res)
        elif res == "wine":
            sample(land & (T > 11) & (T < 20) & (P > 350) & (P < 950) & (E < 1200), 0.3, res)
        elif res == "spices":
            sample(land & (T > 20) & (P > 900), 0.25, res)
        elif res == "cotton":
            sample(land & (T > 16) & (P > 450) & (P < 1300) & near_river, 0.35, res)
        elif res == "wool":
            sample(biome_in("cold_steppe", "grassland", "shrubland") & (E > 200), 0.18, res)
        elif res == "silk":
            put(_place_clusters(geo, land & (T > 12) & (T < 23) & (P > 700), int(3 * scale), (2, 5), rng), res)
        elif res == "dyes":
            put(_place_clusters(geo, land & (T > 18), int(3 * scale), (1, 3), rng), res)
        elif res in ("coal", "oil", "aether_gas"):
            mask = land & (E < 900) & (E > 30)
            if res == "oil":
                mask = land & (biome_in("desert", "wetland", "cold_steppe", "tundra") | geo.coast) & (E < 600)
            put(_place_clusters(geo, mask, int({"coal": 6, "oil": 5, "aether_gas": 4}[res] * scale), (2, 5), rng), res)
        elif res == "witchwood":
            put(_place_clusters(geo, np.isin(B, list(FOREST_BIOMES)), int(3 * scale), (2, 4), rng), res)
        elif res == "helium_ice":
            put(_place_clusters(geo, biome_in("tundra", "ice", "alpine"), int(3 * scale), (1, 4), rng), res)
        elif res == "biotech_flora":
            put(_place_clusters(geo, biome_in("tropical_rainforest", "wetland", "temperate_rainforest", "tropical_dry_forest"),
                                int(4 * scale), (2, 5), rng), res)

    # ---------------------------------------------------------------- sites
    nbrs = mesh.neighbors
    ocean = geo.water == 1
    flux_ratio = np.where(river, geo.flux / max(geo.river_threshold, 1e-9), 0.0)
    ups_count = np.zeros(n, dtype=int)
    for c in np.where(river)[0]:
        d = geo.downstream[c]
        if d >= 0 and river[d]:
            ups_count[d] += 1
    land_within2 = np.zeros(n)
    harbour = np.zeros(n, dtype=bool)
    for c in np.where(geo.coast)[0]:
        ring = set(nbrs[c])
        for nb in list(ring):
            ring.update(nbrs[nb])
        ring.discard(c)
        land_within2[c] = sum(1 for x in ring if not ocean[x]) / max(1, len(ring))
        ocean_nb = sum(1 for nb in nbrs[c] if ocean[nb])
        harbour[c] = ocean_nb <= 3 and land_within2[c] > 0.62
    fert_nb = np.array([(fert[c] + sum(fert[nb] for nb in nbrs[c])) / (1 + len(nbrs[c])) for c in range(n)])
    hill_top = np.array([land[c] and 120 < E[c] < 1600 and all(E[c] >= E[nb] for nb in nbrs[c]) for c in range(n)])

    score = 0.55 * HABITABILITY[B] + 0.9 * fert_nb
    factor_lists: list[list[tuple[float, str]]] = [[] for _ in range(n)]

    def bonus(mask, value, label):
        nonlocal score
        score = score + np.where(mask, value, 0.0)
        for c in np.where(mask & land)[0]:
            factor_lists[c].append((float(value if np.isscalar(value) else value[c]), label))

    river_val = 0.18 + 0.12 * np.minimum(np.log1p(flux_ratio), 2.0)
    bonus(river, river_val, "river")
    mouth = river & np.array([geo.downstream[c] >= 0 and ocean[geo.downstream[c]] for c in range(n)])
    bonus(mouth, 0.32, "river_mouth")
    bonus(ups_count >= 2, 0.25, "confluence")
    bonus(lake_shore, 0.22, "lakeshore")
    bonus(geo.coast & ~harbour, 0.16, "coast")
    bonus(harbour, 0.36, "harbour")
    bonus(hill_top, 0.14, "defensible_hill")
    bonus(fert_nb > 0.7, 0.12, "fertile_land")
    oasis = biome_in("desert") & (near_river | lake_shore)
    bonus(oasis, 0.45, "oasis")
    valuable = {"iron", "copper", "tin", "gold", "silver", "gems", "salt", "coal", "oil", "marble",
                "aether_crystals", "moonsilver", "exotic_crystals", "rare_earths", "uranium", "helium_ice"}
    res_cells = [c for c, lst in cell_res.items() if any(r in valuable for r in lst)]
    if res_cells:
        hops = bfs_hops(nbrs, res_cells, mask=land, limit=1)
        bonus(hops >= 0, 0.16, "resources")
    score = score - np.where(T < 0, 0.3, 0.0) - np.where(E > 2200, 0.35, 0.0) - np.where(T > 27, 0.08, 0.0)
    score = np.where(land, np.maximum(score, 0.0), 0.0)

    # ------------------------------------------------- spaced site selection
    n_sites = int(cfg.settlements * 1.3)
    land_area = float(mesh.area[land].sum())
    min_dist = math.sqrt(land_area / (n_sites * math.pi)) * 1.05
    jitter = np.array([rng.random() for _ in range(n)])
    order = np.argsort(-(score * (0.85 + 0.3 * jitter)), kind="stable")
    chosen: list[int] = []
    taken: set[int] = set()
    pts = mesh.points
    cell_size = min_dist * 0.5
    grid: dict[tuple[int, int], list[int]] = {}
    for pass_dist in (min_dist, min_dist * 0.75, min_dist * 0.55):
        reach = int(math.ceil(pass_dist / cell_size))
        for c in order:
            if len(chosen) >= n_sites:
                break
            if not land[c] or score[c] < 0.12 or int(c) in taken:
                continue
            gx, gy = int(pts[c, 0] // cell_size), int(pts[c, 1] // cell_size)
            ok = all(math.dist(pts[o], pts[c]) >= pass_dist
                     for dx in range(-reach, reach + 1) for dy in range(-reach, reach + 1)
                     for o in grid.get((gx + dx, gy + dy), ()))
            if ok:
                chosen.append(int(c))
                taken.add(int(c))
                grid.setdefault((gx, gy), []).append(int(c))

    sites = []
    for c in chosen:
        factors = [lab for _, lab in sorted(factor_lists[c], key=lambda x: -x[0])]
        sites.append(Site(cell=c, score=round(float(score[c]), 4), factors=factors))
    sites.sort(key=lambda s: -s.score)
    return Resources(fertility=fert, cell_resources=cell_res, sites=sites, harbour=harbour)
