"""Biome classification (Whittaker-style) and per-biome properties."""
from __future__ import annotations

import numpy as np

# id, key, label, colour, habitability, fertility, movement cost
BIOME_TABLE = [
    (0, "ocean", "Ocean", "#5d7f9c", 0.0, 0.0, 9.0),
    (1, "lake", "Lake", "#6f93ad", 0.0, 0.0, 4.0),
    (2, "ice", "Ice sheet", "#eef2f3", 0.0, 0.0, 8.0),
    (3, "tundra", "Tundra", "#b9bca4", 0.12, 0.05, 2.6),
    (4, "taiga", "Boreal forest", "#62806a", 0.3, 0.2, 2.4),
    (5, "cold_steppe", "Cold steppe", "#c4bf9a", 0.3, 0.25, 1.6),
    (6, "grassland", "Temperate grassland", "#bcc584", 0.75, 0.8, 1.0),
    (7, "shrubland", "Mediterranean scrub", "#c2b276", 0.65, 0.55, 1.4),
    (8, "temperate_forest", "Temperate forest", "#7a9e60", 0.7, 0.7, 1.8),
    (9, "temperate_rainforest", "Temperate rainforest", "#55835c", 0.45, 0.5, 2.6),
    (10, "desert", "Desert", "#e3d3a0", 0.08, 0.04, 2.2),
    (11, "savanna", "Savanna", "#cdbf72", 0.55, 0.5, 1.3),
    (12, "tropical_dry_forest", "Tropical seasonal forest", "#93a85a", 0.5, 0.6, 2.2),
    (13, "tropical_rainforest", "Tropical rainforest", "#4a7c45", 0.35, 0.45, 3.2),
    (14, "wetland", "Wetland", "#80a08a", 0.3, 0.4, 3.2),
    (15, "alpine", "Alpine", "#aaa395", 0.08, 0.04, 4.5),
]
BIOME_KEYS = [b[1] for b in BIOME_TABLE]
BIOME_ID = {b[1]: b[0] for b in BIOME_TABLE}
HABITABILITY = np.array([b[4] for b in BIOME_TABLE])
FERTILITY = np.array([b[5] for b in BIOME_TABLE])
MOVE_COST = np.array([b[6] for b in BIOME_TABLE])
FOREST_BIOMES = {BIOME_ID[k] for k in ("taiga", "temperate_forest", "temperate_rainforest",
                                       "tropical_dry_forest", "tropical_rainforest")}


def classify(water: np.ndarray, temperature: np.ndarray, precipitation: np.ndarray, elevation_m: np.ndarray,
             wet_lowland: np.ndarray) -> np.ndarray:
    T, P = temperature, precipitation
    conds = [
        water == 1,
        water == 2,
        T < -9,
        (elevation_m > 2600) & (T < 4),
        T < 0,
        (T < 6) & (P < 280),
        T < 6,
        wet_lowland,
        (T < 19) & (P < 260),
        (T < 19) & (P < 520),
        (T < 19) & (T > 12) & (P < 900),
        (T < 19) & (P < 1700),
        T < 19,
        P < 300,
        P < 950,
        P < 1900,
    ]
    choices = [
        BIOME_ID["ocean"], BIOME_ID["lake"], BIOME_ID["ice"], BIOME_ID["alpine"], BIOME_ID["tundra"],
        BIOME_ID["cold_steppe"], BIOME_ID["taiga"], BIOME_ID["wetland"], BIOME_ID["desert"],
        BIOME_ID["grassland"], BIOME_ID["shrubland"], BIOME_ID["temperate_forest"],
        BIOME_ID["temperate_rainforest"], BIOME_ID["desert"], BIOME_ID["savanna"],
        BIOME_ID["tropical_dry_forest"],
    ]
    return np.select(conds, choices, default=BIOME_ID["tropical_rainforest"]).astype(np.int8)
