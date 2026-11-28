import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from worldgen.config import WorldConfig  # noqa: E402
from worldgen.pipeline import generate_world  # noqa: E402


def small_config(**overrides) -> WorldConfig:
    base = dict(seed=1234, size="small", setting="medieval", inspirations=["romance", "norse"],
                continents=3, countries=10, settlements=150, history_depth=0.6)
    base.update(overrides)
    return WorldConfig(**base).validated()


@pytest.fixture(scope="session")
def world():
    return generate_world(small_config())


@pytest.fixture(scope="session")
def modern_world():
    return generate_world(small_config(seed=77, setting="modern", inspirations=["japanese", "west_african"]))
