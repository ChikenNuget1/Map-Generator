"""Temperature and precipitation.

Temperature follows latitude with a lapse rate for altitude. Precipitation is a
wind-driven moisture transport: oceans evaporate moisture, prevailing winds (trade
winds, westerlies, polar easterlies by latitude band) carry it inland, rising terrain
wrings it out (orographic rain), which leaves rain shadows in the lee of ranges.
A latitude factor imitates the equatorial rain belt and the dry subtropics.
"""
from __future__ import annotations

import numpy as np

from ..noise import Noise2D
from .mesh import Mesh


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def latitudes(mesh: Mesh, climate: str, height_km: float) -> np.ndarray:
    centre = {"cold": 56.0, "temperate": 40.0, "warm": 24.0, "varied": 34.0}.get(climate, 40.0)
    span = float(np.clip(height_km / 111.0 * 1.4, 30, 70))
    if climate == "varied":
        span = max(span, 64.0)
    return centre + span / 2 - (mesh.points[:, 1] / mesh.height) * span


def compute_climate(mesh: Mesh, elevation: np.ndarray, elevation_m: np.ndarray, water: np.ndarray,
                    lat: np.ndarray, noise: Noise2D) -> tuple[np.ndarray, np.ndarray]:
    n = mesh.n
    pts = mesh.points
    W = mesh.width
    ocean = water == 1
    land = water == 0
    alat = np.abs(lat)
    tn = noise.fbm(pts[:, 0] / W * 5 + 101.0, pts[:, 1] / W * 5 + 7.0, octaves=3)
    t_sea = 28.0 - 0.004 * alat ** 2 - 0.15 * alat
    temperature = t_sea - 6.5 * np.maximum(elevation_m, 0) / 1000.0 + 1.5 * tn

    # prevailing wind per cell
    hemi = np.where(lat >= 0, 1.0, -1.0)
    u = -1.0 + 2.0 * _sigmoid((alat - 30) / 4) - 2.0 * _sigmoid((alat - 60) / 4)
    v = 0.35 * hemi * np.where(alat < 30, 1.0, np.where(alat < 60, -1.0, 1.0))
    wind = np.stack([u, v], 1)
    wind /= np.linalg.norm(wind, axis=1, keepdims=True) + 1e-9

    e = mesh.edges
    src = np.concatenate([e[:, 0], e[:, 1]])
    dst = np.concatenate([e[:, 1], e[:, 0]])
    d = pts[dst] - pts[src]
    d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
    w = np.maximum(0.0, np.einsum("ij,ij->i", d, wind[dst])) ** 1.5
    wsum = np.bincount(dst, weights=w, minlength=n) + 1e-9

    elev_pos = np.maximum(elevation, 0)
    evap = np.clip(0.35 + t_sea / 25.0, 0.15, 1.5)
    carried = np.where(ocean, evap, 0.0)
    rain = np.zeros(n)
    upwind_elev = np.bincount(dst, weights=w * elev_pos[src], minlength=n) / wsum
    uplift = np.clip(elev_pos - upwind_elev, 0, None)
    rain_frac = np.clip(0.045 + 1.0 * uplift, 0, 0.35)
    iterations = int(mesh.width / mesh.spacing * 1.2)
    for _ in range(iterations):
        incoming = np.bincount(dst, weights=w * carried[src], minlength=n) / wsum
        rain = incoming * rain_frac
        land_carry = incoming - 0.5 * rain
        carried = np.where(ocean, evap, np.where(water == 2, np.maximum(land_carry, 0.6 * evap), land_carry))

    lat_factor = (0.55 + 0.75 * np.exp(-(lat / 10.0) ** 2)
                  - 0.22 * np.exp(-((alat - 27.0) / 8.0) ** 2)
                  + 0.25 * np.exp(-((alat - 50.0) / 12.0) ** 2))
    pn = noise.fbm(pts[:, 0] / W * 6 + 55.0, pts[:, 1] / W * 6 + 23.0, octaves=3)
    precipitation = 26000.0 * rain * lat_factor * (1.0 + 0.25 * pn)
    precipitation = np.where(land | (water == 2), np.clip(precipitation, 20, 6000), 0.0)
    return temperature, precipitation
