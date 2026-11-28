"""Geography stage: mesh → terrain → climate → hydrology → biomes → features."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..config import WorldConfig
from ..model import Feature, dump, load_list
from ..noise import Noise2D
from ..rng import Rng
from .biomes import classify
from .climate import compute_climate, latitudes
from .features import build_features
from .hydrology import LAKE, LAND, OCEAN, compute_hydrology
from .mesh import Mesh, build_mesh
from .terrain import generate_terrain

_ARRAYS = ("latitude", "elevation", "elevation_m", "water", "landmass", "temperature", "precipitation",
           "biome", "flux", "downstream", "river_of", "sea_region", "coast")


@dataclass
class Geography:
    mesh: Mesh
    latitude: np.ndarray
    elevation: np.ndarray          # normalised: land (0, 1], water < 0
    elevation_m: np.ndarray
    water: np.ndarray              # 0 land, 1 ocean, 2 lake
    landmass: np.ndarray           # feature id of the landmass (land cells)
    temperature: np.ndarray        # °C annual mean
    precipitation: np.ndarray      # mm / year
    biome: np.ndarray
    flux: np.ndarray               # accumulated river discharge (relative units)
    downstream: np.ndarray
    river_of: np.ndarray           # river index per cell (-1)
    sea_region: np.ndarray         # sea/ocean feature id per ocean cell
    coast: np.ndarray              # land cell adjacent to ocean
    rivers: list[dict]
    river_threshold: float
    features: list[Feature] = field(default_factory=list)

    @property
    def land(self) -> np.ndarray:
        return self.water == LAND

    def to_json(self) -> dict:
        d = {"mesh": self.mesh.to_json(), "rivers": self.rivers, "river_threshold": self.river_threshold,
             "features": dump(self.features)}
        for name in _ARRAYS:
            arr = getattr(self, name)
            d[name] = np.round(arr, 3).tolist() if arr.dtype.kind == "f" else arr.astype(int).tolist()
        return d

    @classmethod
    def from_json(cls, d: dict) -> "Geography":
        kwargs = {name: np.array(d[name]) for name in _ARRAYS}
        kwargs["coast"] = kwargs["coast"].astype(bool)
        return cls(mesh=Mesh.from_json(d["mesh"]), rivers=d["rivers"], river_threshold=d["river_threshold"],
                   features=load_list(Feature, d["features"]), **kwargs)


def generate_geography(cfg: WorldConfig) -> Geography:
    seed = cfg.stage_seed("geography")
    rng = Rng(seed)
    noise = Noise2D(seed)
    mesh = build_mesh(cfg.cells, cfg.width_km, cfg.height_km, rng.numpy("mesh"))

    terrain = generate_terrain(mesh, n_continents=cfg.continents, ocean=cfg.ocean,
                               diversity=cfg.geo_diversity, rng=rng.child("terrain"), noise=noise)
    land = terrain["land"]
    water = np.where(land, LAND, OCEAN).astype(np.int8)
    water[terrain["inland_water"]] = LAKE
    elevation, elevation_m = terrain["elevation"], terrain["elevation_m"]

    lat = latitudes(mesh, cfg.climate, cfg.height_km)

    def precip_for(w: np.ndarray) -> np.ndarray:
        return compute_climate(mesh, elevation, elevation_m, w, lat, noise)[1]

    hydro = compute_hydrology(mesh, elevation, water, terrain["inland_water"], precip_for)
    water = hydro["water"]
    temperature, _ = compute_climate(mesh, elevation, elevation_m, water, lat, noise)
    precipitation = hydro["precipitation"]
    # lakes sit at their filled surface level
    elevation = np.where(water == LAKE, np.maximum(hydro["filled"], 0.005), elevation)
    elevation_m = np.where(water == LAKE, 5600.0 * np.maximum(elevation, 0.005) ** 1.8, elevation_m)

    land = water == LAND
    near_lake = np.array([any(water[nb] == LAKE for nb in mesh.neighbors[c]) for c in range(mesh.n)])
    wet_noise = noise.fbm(mesh.points[:, 0] / mesh.width * 7 + 300.0, mesh.points[:, 1] / mesh.width * 7, octaves=3)
    wet_lowland = (land & (elevation_m < 300) & (precipitation > 850)
                   & (near_lake | (hydro["flux"] > 5 * hydro["river_threshold"])) & (wet_noise > 0.05))
    biome = classify(water, temperature, precipitation, elevation_m, wet_lowland)

    coast = land & np.array([any(water[nb] == OCEAN for nb in mesh.neighbors[c]) for c in range(mesh.n)])
    feats = build_features(mesh, water, elevation_m, terrain["ranges"], hydro["rivers"], hydro["salt_flats"],
                           cfg.continents, rng.child("features"))

    return Geography(
        mesh=mesh, latitude=lat, elevation=elevation, elevation_m=elevation_m, water=water,
        landmass=feats["landmass"], temperature=temperature, precipitation=precipitation, biome=biome,
        flux=hydro["flux"], downstream=hydro["downstream"], river_of=hydro["river_of"],
        sea_region=feats["sea_region"], coast=coast, rivers=hydro["rivers"],
        river_threshold=hydro["river_threshold"], features=feats["features"],
    )
