"""Vectorised 2-D gradient noise (Perlin-style) and fractal Brownian motion."""
from __future__ import annotations

import numpy as np


def _fade(t: np.ndarray) -> np.ndarray:
    return t * t * t * (t * (t * 6 - 15) + 10)


class Noise2D:
    def __init__(self, seed: int):
        rng = np.random.default_rng(seed)
        perm = rng.permutation(256)
        self.perm = np.concatenate([perm, perm])
        angles = rng.random(256) * 2 * np.pi
        self.grad = np.stack([np.cos(angles), np.sin(angles)], axis=1)

    def _corner(self, ix, iy, dx, dy):
        h = self.perm[(self.perm[ix & 255] + iy) & 255]
        g = self.grad[h]
        return g[..., 0] * dx + g[..., 1] * dy

    def __call__(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        x = np.asarray(x, dtype=float)
        y = np.asarray(y, dtype=float)
        xi = np.floor(x).astype(np.int64)
        yi = np.floor(y).astype(np.int64)
        xf = x - xi
        yf = y - yi
        u = _fade(xf)
        v = _fade(yf)
        n00 = self._corner(xi, yi, xf, yf)
        n10 = self._corner(xi + 1, yi, xf - 1, yf)
        n01 = self._corner(xi, yi + 1, xf, yf - 1)
        n11 = self._corner(xi + 1, yi + 1, xf - 1, yf - 1)
        nx0 = n00 + u * (n10 - n00)
        nx1 = n01 + u * (n11 - n01)
        return np.clip((nx0 + v * (nx1 - nx0)) * 1.41, -1.0, 1.0)

    def fbm(self, x, y, octaves: int = 5, lacunarity: float = 2.0, gain: float = 0.5) -> np.ndarray:
        total = np.zeros_like(np.asarray(x, dtype=float))
        amp, freq, norm = 1.0, 1.0, 0.0
        for o in range(octaves):
            # offset each octave to avoid lattice alignment artefacts
            total += amp * self(x * freq + o * 17.31, y * freq + o * 9.73)
            norm += amp
            amp *= gain
            freq *= lacunarity
        return total / norm
