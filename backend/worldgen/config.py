"""World configuration: user-facing parameters, validation and per-stage seeds."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .culture.inspirations import INSPIRATIONS
from .rng import derive_seed
from .settings import SETTINGS

SIZES = {
    # map units are kilometres
    "small": {"cells": 4000, "width_km": 4400, "label": "Small (~4k cells)"},
    "medium": {"cells": 8000, "width_km": 6400, "label": "Medium (~8k cells)"},
    "large": {"cells": 14000, "width_km": 9000, "label": "Large (~14k cells)"},
}
ASPECT = 0.5625  # height / width
CLIMATES = {"cold": 56.0, "temperate": 40.0, "warm": 24.0}

STAGES = ("geography", "resources", "cultures", "history", "present", "wildlife", "society", "heritage", "cities", "military", "naming",
          "narrative", "news")


@dataclass
class WorldConfig:
    name: str = ""
    seed: int = 1
    setting: str = "medieval"
    inspirations: list[str] = field(default_factory=lambda: ["romance", "germanic", "norse"])
    blending: float = 0.25
    size: str = "medium"
    continents: int = 3
    ocean: float = 0.6
    countries: int = 12
    settlements: int = 220
    history_depth: float = 1.0
    geo_diversity: float = 0.5
    climate: str = "temperate"
    pop_concentration: float = 0.5
    political_complexity: float = 0.5
    economic_complexity: float = 0.5
    detail: float = 0.5
    stage_seeds: dict = field(default_factory=dict)

    # ------------------------------------------------------------------ helpers
    def stage_seed(self, stage: str) -> int:
        return int(self.stage_seeds.get(stage) or derive_seed(self.seed, stage))

    @property
    def cells(self) -> int:
        return SIZES[self.size]["cells"]

    @property
    def width_km(self) -> float:
        return float(SIZES[self.size]["width_km"])

    @property
    def height_km(self) -> float:
        return self.width_km * ASPECT

    @property
    def history_years(self) -> int:
        base = SETTINGS[self.setting].default_years
        return int(round(base * self.history_depth / 10.0) * 10)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "WorldConfig":
        known = {k: v for k, v in (d or {}).items() if k in cls.__dataclass_fields__}
        return cls(**known).validated()

    def validated(self) -> "WorldConfig":
        def clamp(v, lo, hi):
            return max(lo, min(hi, v))

        self.seed = int(self.seed) & ((1 << 62) - 1)
        if self.setting not in SETTINGS:
            self.setting = "medieval"
        self.inspirations = [i for i in dict.fromkeys(self.inspirations or []) if i in INSPIRATIONS] or ["romance"]
        if self.size not in SIZES:
            self.size = "medium"
        if self.climate not in CLIMATES and self.climate != "varied":
            self.climate = "temperate"
        self.continents = int(clamp(int(self.continents), 1, 8))
        self.countries = int(clamp(int(self.countries), 2, 40))
        max_settlements = {"small": 220, "medium": 420, "large": 700}[self.size]
        self.settlements = int(clamp(int(self.settlements), 30, max_settlements))
        self.ocean = float(clamp(float(self.ocean), 0.3, 0.85))
        for f in ("blending", "geo_diversity", "pop_concentration", "political_complexity",
                  "economic_complexity", "detail"):
            setattr(self, f, float(clamp(float(getattr(self, f)), 0.0, 1.0)))
        self.history_depth = float(clamp(float(self.history_depth), 0.3, 2.0))
        self.stage_seeds = {k: int(v) for k, v in (self.stage_seeds or {}).items() if k in STAGES}
        if not self.name:
            self.name = f"World {self.seed}"
        return self


# Parameter schema served to the frontend so the creation form is data-driven.
PARAMETERS = [
    {"key": "setting", "label": "Setting", "type": "select", "group": "Setting",
     "options": [{"value": k, "label": s.label, "help": s.description} for k, s in SETTINGS.items()]},
    {"key": "inspirations", "label": "Cultural inspirations", "type": "multiselect", "group": "Culture",
     "help": "Sound patterns, architecture and religious tendencies. Combine several; cultures may blend them.",
     "options": [{"value": k, "label": i.label, "group": i.region} for k, i in INSPIRATIONS.items()]},
    {"key": "blending", "label": "Cultural blending", "type": "range", "min": 0, "max": 1, "step": 0.05, "group": "Culture",
     "help": "How often a culture mixes two inspirations."},
    {"key": "size", "label": "World size", "type": "select", "group": "Geography",
     "options": [{"value": k, "label": v["label"]} for k, v in SIZES.items()]},
    {"key": "continents", "label": "Continents", "type": "int", "min": 1, "max": 8, "group": "Geography"},
    {"key": "ocean", "label": "Ocean coverage", "type": "range", "min": 0.3, "max": 0.85, "step": 0.05, "group": "Geography"},
    {"key": "climate", "label": "Climate band", "type": "select", "group": "Geography",
     "options": [{"value": "cold", "label": "Cold"}, {"value": "temperate", "label": "Temperate"},
                 {"value": "warm", "label": "Warm"}, {"value": "varied", "label": "Pole to tropics"}]},
    {"key": "geo_diversity", "label": "Geographic diversity", "type": "range", "min": 0, "max": 1, "step": 0.05, "group": "Geography"},
    {"key": "countries", "label": "Countries (target)", "type": "int", "min": 2, "max": 40, "group": "Civilisation",
     "help": "History is steered toward this count; the result emerges from wars, unions and secessions."},
    {"key": "settlements", "label": "Settlements", "type": "int", "min": 30, "max": 700, "group": "Civilisation"},
    {"key": "pop_concentration", "label": "Population concentration", "type": "range", "min": 0, "max": 1, "step": 0.05,
     "group": "Civilisation", "help": "Low: many similar towns. High: a few dominant cities."},
    {"key": "history_depth", "label": "Historical depth", "type": "range", "min": 0.3, "max": 2, "step": 0.1,
     "group": "History", "help": "Multiplier on the setting's default span of recorded history."},
    {"key": "political_complexity", "label": "Political complexity", "type": "range", "min": 0, "max": 1, "step": 0.05, "group": "History"},
    {"key": "economic_complexity", "label": "Economic complexity", "type": "range", "min": 0, "max": 1, "step": 0.05, "group": "History"},
    {"key": "detail", "label": "Level of detail", "type": "range", "min": 0, "max": 1, "step": 0.05, "group": "History",
     "help": "More figures, landmarks and minor events."},
]
