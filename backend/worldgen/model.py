"""Structured world entities.

All entities are plain dataclasses with JSON-compatible fields, referring to each
other by integer id. Names are *not* set by the generators that create entities:
they record a ``name_spec`` and the naming stage fills ``name`` later, which keeps
structure and naming independently regenerable.

Generated text never embeds names; it uses tokens like ``[[country:3]]`` or
``[[settlement:12|adj]]`` which the client resolves.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from typing import Any, Type, TypeVar

T = TypeVar("T")


def ref(kind: str, id_: int, role: str | None = None) -> dict:
    d = {"kind": kind, "id": int(id_)}
    if role:
        d["role"] = role
    return d


def tok(kind: str, id_: int, form: str | None = None) -> str:
    return f"[[{kind}:{int(id_)}{'|' + form if form else ''}]]"


@dataclass
class Feature:
    id: int
    kind: str                  # continent | island | mountain_range | river | lake | sea | ocean | gulf | salt_flat
    cells: list[int]
    label_cell: int
    data: dict = field(default_factory=dict)
    name_spec: dict = field(default_factory=dict)


@dataclass
class Site:
    cell: int
    score: float
    factors: list[str]


@dataclass
class Culture:
    id: int
    hearth: int
    landmass: int
    inspirations: list[list]   # [[key, weight], ...]
    traits: list[str]
    architecture: list[str]
    materials: list[str]
    traditions: list[dict]
    staples: list[str]
    religion: int
    proto: int                 # proto-language group (related languages share one)
    environment: dict = field(default_factory=dict)
    parent: int = -1           # culture this one descends from (daughter cultures)
    founded: int | None = None  # year a daughter culture emerged
    origin_event: int = -1
    secondary: int = -1        # second parent of a fusion people (the rulers, or the natives of a colony)


@dataclass
class Religion:
    id: int
    kind: str                  # folk | organised
    structure: str             # pantheon | animist | ancestor | monotheist | dualist | philosophical
    cultures: list[int]
    deities: list[dict]
    sacred_features: list[int]
    practices: list[str]
    founded: int | None = None
    founder: int = -1
    holy_city: int = -1
    parent: int = -1
    founding_event: int = -1
    naming_culture: int = -1
    name_spec: dict = field(default_factory=dict)


@dataclass
class Settlement:
    id: int
    cell: int
    site_score: float
    factors: list[str]
    founded: int
    founder_culture: int
    founder_polity: int = -1
    founder_figure: int = -1
    founding_event: int = -1
    founding_reason: str = ""
    culture: int = -1
    religion: int = -1
    population: float = 0.0
    pop_history: list[list] = field(default_factory=list)       # [[year, population], ...]
    owners: list[list] = field(default_factory=list)            # [[country | -1, from_year, event | -1], ...]
    ruined: int | None = None
    ruin_event: int = -1
    ruin_reason: str = ""
    landmarks: list[int] = field(default_factory=list)
    name_spec: dict = field(default_factory=dict)


@dataclass
class Country:
    id: int
    culture: int
    founded: int
    origin: str                # emergence | secession | independence | colony | landfall | successor
    origin_event: int = -1
    parent: int = -1
    ended: int | None = None
    end_event: int = -1
    successor: int = -1
    governments: list[list] = field(default_factory=list)       # [[gov, from_year, event], ...]
    capitals: list[list] = field(default_factory=list)          # [[settlement, from_year, event], ...]
    rulers: list[list] = field(default_factory=list)            # [[figure, from, to | None, how_ended], ...]
    religions: list[list] = field(default_factory=list)         # [[religion, from_year, event], ...]
    claims: list[dict] = field(default_factory=list)            # active claims at the end of history
    colour: str = "#888888"
    flag: dict = field(default_factory=dict)
    name_spec: dict = field(default_factory=dict)


@dataclass
class Figure:
    id: int
    born: int
    gender: str
    culture: int
    polity: int
    died: int | None = None
    dynasty: int = -1
    parent: int = -1
    roles: list[str] = field(default_factory=list)
    deeds: dict = field(default_factory=dict)
    attrs: dict = field(default_factory=dict)      # ambition, prowess (0.5-1.5)
    death_cause: str = ""
    name_spec: dict = field(default_factory=dict)


@dataclass
class Dynasty:
    id: int
    culture: int
    polity: int
    founder: int
    founded: int
    origin_event: int = -1
    pool_size: int = 6
    name_spec: dict = field(default_factory=dict)


@dataclass
class Event:
    id: int
    type: str
    year: int
    end_year: int | None = None
    participants: list[dict] = field(default_factory=list)
    location: dict | None = None
    causes: list[int] = field(default_factory=list)
    consequences: list[dict] = field(default_factory=list)
    parent: int = -1
    children: list[int] = field(default_factory=list)
    importance: int = 2
    data: dict = field(default_factory=dict)
    name_spec: dict = field(default_factory=dict)


@dataclass
class Landmark:
    id: int
    type: str
    settlement: int
    built: int
    builder_polity: int = -1
    builder_figure: int = -1
    cause_event: int = -1
    event: int = -1
    status: str = "standing"
    status_event: int = -1
    status_year: int | None = None
    architect: int = -1
    name_spec: dict = field(default_factory=dict)


ENTITY_CLASSES: dict[str, type] = {
    "feature": Feature, "site": Site, "culture": Culture, "religion": Religion, "settlement": Settlement,
    "country": Country, "figure": Figure, "dynasty": Dynasty, "event": Event, "landmark": Landmark,
}


def dump(obj: Any) -> Any:
    if dataclasses.is_dataclass(obj):
        return {f.name: dump(getattr(obj, f.name)) for f in dataclasses.fields(obj)}
    if isinstance(obj, (list, tuple)):
        return [dump(x) for x in obj]
    if isinstance(obj, dict):
        return {str(k): dump(v) for k, v in obj.items()}
    if hasattr(obj, "item"):          # numpy scalar
        return obj.item()
    return obj


def load_list(cls: Type[T], items: list[dict]) -> list[T]:
    names = {f.name for f in dataclasses.fields(cls)}
    return [cls(**{k: v for k, v in d.items() if k in names}) for d in items]
