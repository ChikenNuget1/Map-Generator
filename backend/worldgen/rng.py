"""Deterministic randomness.

Every stage gets its own seed derived from the world seed and the stage name, so
re-rolling one stage never perturbs the random streams of the others. Never iterate
over unordered collections of strings when drawing random numbers: str hashing is
randomised per process and would break reproducibility.
"""
from __future__ import annotations

import hashlib
import random
from typing import Sequence, TypeVar

import numpy as np

T = TypeVar("T")


def derive_seed(*parts: object) -> int:
    digest = hashlib.sha256("|".join(str(p) for p in parts).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "little") & ((1 << 62) - 1)


class Rng(random.Random):
    """``random.Random`` plus a few helpers used throughout the generators."""

    def __init__(self, seed: int):
        super().__init__(seed)
        self.base_seed = seed

    def child(self, *parts: object) -> "Rng":
        return Rng(derive_seed(self.base_seed, *parts))

    def numpy(self, *parts: object) -> np.random.Generator:
        return np.random.default_rng(derive_seed(self.base_seed, "np", *parts))

    def chance(self, p: float) -> bool:
        return self.random() < p

    def pick(self, items: Sequence[T]) -> T:
        return items[int(self.random() * len(items))]

    def weighted(self, items: Sequence[T], weights: Sequence[float]) -> T:
        total = float(sum(weights))
        if total <= 0:
            return self.pick(items)
        r = self.random() * total
        acc = 0.0
        for item, w in zip(items, weights):
            acc += w
            if r < acc:
                return item
        return items[-1]

    def sample_weighted(self, items: Sequence[T], weights: Sequence[float], k: int) -> list[T]:
        """k distinct items, weighted, without replacement."""
        pool = list(zip(items, weights))
        out: list[T] = []
        while pool and len(out) < k:
            choice = self.weighted([p[0] for p in pool], [p[1] for p in pool])
            out.append(choice)
            pool = [p for p in pool if p[0] is not choice and p[0] != choice]
        return out

    def gauss_clamped(self, mu: float, sigma: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, self.gauss(mu, sigma)))
