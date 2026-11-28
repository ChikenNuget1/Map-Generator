"""History stage."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..config import WorldConfig
from ..culture.cultures import Cultures
from ..geography import Geography
from ..model import Country, Culture, Dynasty, Event, Figure, Landmark, Religion, Settlement, dump, load_list
from ..resources import Resources
from .engine import HistoryEngine

_ENTITY_LISTS = {"settlements": Settlement, "countries": Country, "figures": Figure, "dynasties": Dynasty,
                 "events": Event, "landmarks": Landmark, "religions": Religion, "cultures": Culture}
_PLAIN = ("alliances", "ended_alliances", "pacts", "ties", "ledger", "industrial", "active_wars", "present_year",
          "eras", "calendar", "price_history")


@dataclass
class History:
    settlements: list[Settlement]
    countries: list[Country]
    figures: list[Figure]
    dynasties: list[Dynasty]
    events: list[Event]
    landmarks: list[Landmark]
    religions: list[Religion]
    cultures: list[Culture] = field(default_factory=list)   # base cultures + daughter cultures
    alliances: list[dict] = field(default_factory=list)
    ended_alliances: list[dict] = field(default_factory=list)
    pacts: list[dict] = field(default_factory=list)
    ties: list[dict] = field(default_factory=list)
    ledger: list[list] = field(default_factory=list)
    industrial: dict = field(default_factory=dict)
    active_wars: list[int] = field(default_factory=list)
    present_year: int = 0
    eras: list[dict] = field(default_factory=list)
    calendar: str = "Y"
    price_history: dict = field(default_factory=dict)

    def owner_at(self, sid: int, year: int) -> int:
        owner = -1
        for pid, start, _ in self.settlements[sid].owners:
            if start <= year:
                owner = pid
            else:
                break
        return owner

    def alive_countries(self) -> list[Country]:
        return [c for c in self.countries if c.ended is None]

    def to_json(self) -> dict:
        d = {k: dump(getattr(self, k)) for k in _ENTITY_LISTS}
        d.update({k: dump(getattr(self, k)) for k in _PLAIN})
        return d

    @classmethod
    def from_json(cls, d: dict) -> "History":
        kwargs = {k: load_list(c, d.get(k, [])) for k, c in _ENTITY_LISTS.items()}
        kwargs.update({k: d[k] for k in _PLAIN if k in d})
        return cls(**kwargs)


def generate_history(cfg: WorldConfig, geo: Geography, res: Resources, cul: Cultures) -> History:
    engine = HistoryEngine(cfg, geo, res, cul)
    engine.run()
    return History(**engine.result())
