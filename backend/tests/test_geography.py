"""Geography: physical plausibility and internal consistency."""
import numpy as np

from conftest import small_config
from worldgen.geography import generate_geography


def test_land_fraction_close_to_requested(world):
    geo = world.geography
    land_share = float(np.mean(geo.water == 0))
    assert abs(land_share - (1 - world.config.ocean)) < 0.1


def test_map_edges_are_water(world):
    geo = world.geography
    pts, m = geo.mesh.points, geo.mesh
    edge = np.minimum.reduce([pts[:, 0], m.width - pts[:, 0], pts[:, 1], m.height - pts[:, 1]]) < m.spacing
    assert not np.any(geo.water[edge] == 0)


def test_continent_count_respects_parameter():
    for n in (1, 2, 4):
        geo = generate_geography(small_config(continents=n, seed=50 + n))
        continents = [f for f in geo.features if f.kind == "continent"]
        assert 1 <= len(continents) <= n


def test_rivers_flow_downhill_to_water(world):
    geo = world.geography
    for r in geo.rivers:
        cells = r["cells"]
        for a, b in zip(cells, cells[1:]):
            assert geo.downstream[a] == b, "river path must follow the drainage graph"
        outlet = r["outlet"]
        assert outlet >= 0
        assert geo.water[outlet] != 0 or geo.river_of[outlet] >= 0, "rivers end in a sea, a lake or another river"


def test_drainage_reaches_the_ocean(world):
    geo = world.geography
    land = np.where(geo.water != 1)[0]
    for start in land[:: max(1, len(land) // 200)]:
        c, steps = int(start), 0
        while geo.water[c] != 1 and steps < geo.mesh.n:
            c = int(geo.downstream[c])
            steps += 1
        assert geo.water[c] == 1


def test_biomes_follow_climate(world):
    geo = world.geography
    from worldgen.geography.biomes import BIOME_ID
    deserts = geo.biome == BIOME_ID["desert"]
    rainforest = np.isin(geo.biome, [BIOME_ID["tropical_rainforest"], BIOME_ID["temperate_rainforest"]])
    if deserts.any():
        assert np.median(geo.precipitation[deserts]) < 400
    if rainforest.any():
        assert np.median(geo.precipitation[rainforest]) > 1200
    assert np.all(geo.biome[geo.water == 1] == BIOME_ID["ocean"])
