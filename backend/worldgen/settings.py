"""Setting profiles, eras, technology vocabulary and government types.

Settings are data, not code branches: a new setting is a new :class:`SettingProfile`.
Generators read eras (carrying capacity, available governments, landmark types),
resource lists, event weights and vocabulary from here.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Era:
    key: str
    label: str
    start: float                    # fraction of the history span at which the era begins
    tech: str                       # key into TECH
    pop_mult: float                 # carrying-capacity multiplier
    governments: tuple[str, ...]
    landmarks: tuple[str, ...]


@dataclass(frozen=True)
class SettingProfile:
    key: str
    label: str
    description: str
    default_years: int
    eras: tuple[Era, ...]
    resources: tuple[str, ...]
    base_capacity: float            # population a perfect site supports at pop_mult 1
    rural_density: float            # people per km² per unit fertility at pop_mult 1
    tiers: tuple[tuple[str, int], ...]
    special: tuple[str, ...] = ()
    event_weights: dict = field(default_factory=dict)
    extra_military: tuple[str, ...] = ()
    female_ruler_share: float = 0.3
    calendar: str = "Y"

    def era_at(self, year: int, total_years: int) -> Era:
        frac = year / max(1, total_years)
        current = self.eras[0]
        for era in self.eras:
            if frac >= era.start:
                current = era
        return current

    def settlement_tier(self, population: float) -> str:
        tier = self.tiers[0][0]
        for name, minimum in self.tiers:
            if population >= minimum:
                tier = name
        return tier


TECH: dict[str, dict] = {
    "ancient": {"label": "Bronze/Iron Age", "military": ["spear levies", "archers", "chariots"],
                "navy": "galleys", "road": "track", "major_road": "road", "productivity": 1.0,
                "mobilisation": 0.025},
    "medieval": {"label": "Medieval", "military": ["feudal levies", "men-at-arms", "mounted knights", "archers"],
                 "navy": "cogs and galleys", "road": "track", "major_road": "road", "productivity": 1.4,
                 "mobilisation": 0.02},
    "early_modern": {"label": "Early modern", "military": ["musketeers", "pike regiments", "cavalry", "artillery"],
                     "navy": "sailing warships", "road": "road", "major_road": "post road", "productivity": 2.2,
                     "mobilisation": 0.018},
    "industrial": {"label": "Industrial", "military": ["line infantry", "cavalry", "field artillery", "ironclads"],
                   "navy": "steam fleet", "road": "road", "major_road": "railway", "productivity": 6.0,
                   "mobilisation": 0.015},
    "modern": {"label": "Modern", "military": ["mechanised infantry", "armoured divisions", "air force", "missile forces"],
               "navy": "blue-water navy", "road": "road", "major_road": "highway", "productivity": 30.0,
               "mobilisation": 0.008},
    "future": {"label": "Interstellar colonial", "military": ["exo-armoured infantry", "drone wings", "orbital defence batteries"],
               "navy": "orbital and maritime squadrons", "road": "road", "major_road": "maglev line",
               "productivity": 60.0, "mobilisation": 0.006},
    "post_collapse": {"label": "Post-collapse", "military": ["militia", "raider bands", "salvaged armour"],
                      "navy": "salvaged boats", "road": "trail", "major_road": "old highway",
                      "productivity": 0.9, "mobilisation": 0.04},
}

# succession: hereditary | elective | appointed
GOVERNMENTS: dict[str, dict] = {
    "chiefdom": {"label": "Chiefdom", "title": ("Chief", "Chief"), "succession": "hereditary",
                 "form": "Chiefdom of {n}", "military": 1.0, "next": ["feudal_monarchy", "tribal_confederation", "theocracy", "city_state"]},
    "tribal_confederation": {"label": "Tribal confederation", "title": ("High Chief", "High Chief"), "succession": "elective",
                             "form": "{a} Confederation", "military": 1.15, "next": ["feudal_monarchy", "chiefdom", "republic"]},
    "city_state": {"label": "City-state", "title": ("Archon", "Archon"), "succession": "elective",
                   "form": "Free City of {n}", "military": 0.9, "next": ["merchant_republic", "oligarchy", "feudal_monarchy", "republic"]},
    "feudal_monarchy": {"label": "Feudal monarchy", "title": ("King", "Queen"), "succession": "hereditary",
                        "form": "Kingdom of {n}", "military": 1.1, "next": ["absolute_monarchy", "empire", "theocracy", "constitutional_monarchy", "magocracy", "republic"]},
    "principality": {"label": "Principality", "title": ("Prince", "Princess"), "succession": "hereditary",
                     "form": "Principality of {n}", "military": 1.0, "next": ["feudal_monarchy", "absolute_monarchy", "constitutional_monarchy"]},
    "empire": {"label": "Imperial monarchy", "title": ("Emperor", "Empress"), "succession": "hereditary",
               "form": "{a} Empire", "military": 1.25, "next": ["absolute_monarchy", "constitutional_monarchy", "republic", "federal_republic"]},
    "absolute_monarchy": {"label": "Absolute monarchy", "title": ("King", "Queen"), "succession": "hereditary",
                          "form": "Kingdom of {n}", "military": 1.15, "next": ["constitutional_monarchy", "republic", "military_junta", "empire"]},
    "constitutional_monarchy": {"label": "Constitutional monarchy", "title": ("King", "Queen"), "succession": "hereditary",
                                "form": "Kingdom of {n}", "military": 1.0, "next": ["republic", "federal_republic"]},
    "theocracy": {"label": "Theocracy", "title": ("High Priest", "High Priestess"), "succession": "appointed",
                  "form": "Holy Realm of {n}", "military": 1.05, "next": ["feudal_monarchy", "absolute_monarchy", "republic"]},
    "merchant_republic": {"label": "Merchant republic", "title": ("First Magistrate", "First Magistrate"), "succession": "elective",
                          "form": "Serene Republic of {n}", "military": 0.95, "next": ["oligarchy", "republic", "constitutional_monarchy"]},
    "oligarchy": {"label": "Oligarchy", "title": ("Chancellor", "Chancellor"), "succession": "appointed",
                  "form": "Commonwealth of {n}", "military": 1.0, "next": ["republic", "military_junta", "absolute_monarchy"]},
    "republic": {"label": "Republic", "title": ("President", "President"), "succession": "elective",
                 "form": "Republic of {n}", "military": 1.0, "next": ["federal_republic", "military_junta", "one_party_state"]},
    "federal_republic": {"label": "Federal republic", "title": ("President", "President"), "succession": "elective",
                         "form": "Federal Republic of {n}", "military": 1.05, "next": ["republic"]},
    "one_party_state": {"label": "One-party state", "title": ("Chair", "Chair"), "succession": "appointed",
                        "form": "{a} Union", "military": 1.2, "next": ["republic", "military_junta"]},
    "military_junta": {"label": "Military junta", "title": ("Marshal", "Marshal"), "succession": "appointed",
                       "form": "State of {n}", "military": 1.3, "next": ["republic", "one_party_state"]},
    "magocracy": {"label": "Magocracy", "title": ("Archmage", "Archmage"), "succession": "appointed",
                  "form": "Arcane Dominion of {n}", "military": 1.15, "next": ["feudal_monarchy", "oligarchy", "republic"]},
    "colonial_administration": {"label": "Colonial administration", "title": ("Governor", "Governor"), "succession": "appointed",
                                "form": "{n} Colony", "military": 0.9, "next": ["technocracy", "corporate_state", "republic", "federal_republic"]},
    "technocracy": {"label": "Technocracy", "title": ("Director", "Director"), "succession": "appointed",
                    "form": "{a} Directorate", "military": 1.05, "next": ["republic", "corporate_state"]},
    "corporate_state": {"label": "Corporate state", "title": ("Chief Executive", "Chief Executive"), "succession": "appointed",
                        "form": "{n} Combine", "military": 1.0, "next": ["technocracy", "republic"]},
    "warlord_state": {"label": "Warlord state", "title": ("Warlord", "Warlord"), "succession": "hereditary",
                      "form": "{n} Dominion", "military": 1.35, "next": ["feudal_monarchy", "theocracy", "commune", "city_state"]},
    "commune": {"label": "Commune", "title": ("Speaker", "Speaker"), "succession": "elective",
                "form": "{n} Commune", "military": 0.9, "next": ["remnant_republic", "warlord_state"]},
    "remnant_republic": {"label": "Restored republic", "title": ("Steward", "Steward"), "succession": "elective",
                         "form": "{a} Restoration", "military": 1.0, "next": ["republic", "warlord_state"]},
}

_ANCIENT = ("chiefdom", "tribal_confederation", "city_state", "theocracy")
_MEDIEVAL = ("feudal_monarchy", "principality", "theocracy", "merchant_republic", "city_state", "empire", "oligarchy")
_EARLY_MODERN = ("absolute_monarchy", "constitutional_monarchy", "merchant_republic", "empire", "republic", "oligarchy", "theocracy", "principality")
_INDUSTRIAL = ("constitutional_monarchy", "republic", "empire", "absolute_monarchy", "federal_republic", "oligarchy")
_MODERN = ("republic", "federal_republic", "constitutional_monarchy", "one_party_state", "military_junta", "absolute_monarchy")

_LM_ANCIENT = ("temple", "fortress", "palace", "monument", "walls")
_LM_MEDIEVAL = ("temple", "fortress", "palace", "monument", "walls", "bridge", "market", "lighthouse")
_LM_EARLY_MODERN = ("temple", "fortress", "palace", "monument", "bridge", "market", "lighthouse", "university", "observatory")
_LM_INDUSTRIAL = ("temple", "palace", "monument", "bridge", "exchange", "university", "assembly", "railway_station", "lighthouse")
_LM_MODERN = ("temple", "monument", "bridge", "exchange", "university", "assembly", "stadium", "tower")

SETTINGS: dict[str, SettingProfile] = {}


def _register(p: SettingProfile) -> None:
    SETTINGS[p.key] = p


_STANDARD_RES = ("grain", "rice", "livestock", "horses", "fish", "timber", "furs", "salt", "stone", "marble",
                 "iron", "copper", "tin", "gold", "silver", "gems", "wine", "spices", "cotton", "wool", "silk", "dyes")
_MED_TIERS = (("hamlet", 0), ("village", 400), ("town", 2500), ("city", 15000), ("great city", 80000))
_MODERN_TIERS = (("village", 0), ("town", 8000), ("city", 60000), ("major city", 500000), ("metropolis", 2500000))

_register(SettingProfile(
    key="high_fantasy", label="High fantasy",
    description="Kingdoms, mage-councils and ancient wonders; magic is a resource and a political force.",
    default_years=1200,
    eras=(Era("myth", "Age of Myth", 0.0, "ancient", 0.45, _ANCIENT + ("magocracy",), _LM_ANCIENT + ("shrine",)),
          Era("kingdoms", "Age of Kingdoms", 0.3, "medieval", 1.0, _MEDIEVAL + ("magocracy",), _LM_MEDIEVAL + ("mage_tower",)),
          Era("wonders", "Age of Wonders", 0.75, "medieval", 1.3, _MEDIEVAL + ("magocracy", "absolute_monarchy"), _LM_MEDIEVAL + ("mage_tower", "academy"))),
    resources=_STANDARD_RES + ("aether_crystals", "moonsilver"),
    base_capacity=40000, rural_density=22, tiers=_MED_TIERS,
    special=("magic",), event_weights={"plague": 0.8, "beast_incursion": 1.0, "arcane": 1.0},
    extra_military=("battle-mages",), female_ruler_share=0.45, calendar="AR"))

_register(SettingProfile(
    key="low_fantasy", label="Low fantasy",
    description="A grounded medieval world where magic is rare, feared and rumoured.",
    default_years=1000,
    eras=(Era("early", "Early Age", 0.0, "ancient", 0.5, _ANCIENT, _LM_ANCIENT),
          Era("high", "High Age", 0.35, "medieval", 1.0, _MEDIEVAL, _LM_MEDIEVAL),
          Era("late", "Late Age", 0.78, "medieval", 1.25, _MEDIEVAL, _LM_MEDIEVAL + ("university",))),
    resources=_STANDARD_RES + ("witchwood",),
    base_capacity=36000, rural_density=22, tiers=_MED_TIERS,
    special=("occult",), event_weights={"plague": 1.1, "occult": 1.0}, female_ruler_share=0.3, calendar="AR"))

_register(SettingProfile(
    key="medieval", label="Medieval",
    description="Feudal realms, merchant cities and religious powers without magic.",
    default_years=900,
    eras=(Era("early", "Early Age", 0.0, "ancient", 0.5, _ANCIENT, _LM_ANCIENT),
          Era("high", "High Age", 0.35, "medieval", 1.0, _MEDIEVAL, _LM_MEDIEVAL),
          Era("late", "Late Age", 0.78, "medieval", 1.25, _MEDIEVAL, _LM_MEDIEVAL + ("university",))),
    resources=_STANDARD_RES,
    base_capacity=36000, rural_density=22, tiers=_MED_TIERS,
    event_weights={"plague": 1.2}, female_ruler_share=0.25, calendar="AR"))

_register(SettingProfile(
    key="historical", label="Historical-inspired",
    description="An early-modern world of sail, gunpowder, courts and overseas colonies.",
    default_years=1100,
    eras=(Era("ancient", "Ancient Era", 0.0, "ancient", 0.5, _ANCIENT, _LM_ANCIENT),
          Era("middle", "Middle Era", 0.3, "medieval", 1.0, _MEDIEVAL, _LM_MEDIEVAL),
          Era("early_modern", "Age of Sail", 0.72, "early_modern", 1.9, _EARLY_MODERN, _LM_EARLY_MODERN)),
    resources=_STANDARD_RES + ("coal",),
    base_capacity=40000, rural_density=26, tiers=_MED_TIERS,
    event_weights={"plague": 1.0, "colonial": 1.0}, female_ruler_share=0.2, calendar="AR"))

_register(SettingProfile(
    key="steampunk", label="Steampunk",
    description="Monarchies and republics remade by coal, steam, airships and the factory.",
    default_years=1000,
    eras=(Era("ancient", "Ancient Era", 0.0, "ancient", 0.5, _ANCIENT, _LM_ANCIENT),
          Era("middle", "Middle Era", 0.25, "medieval", 1.0, _MEDIEVAL, _LM_MEDIEVAL),
          Era("early_modern", "Age of Sail", 0.6, "early_modern", 1.8, _EARLY_MODERN, _LM_EARLY_MODERN),
          Era("steam", "Age of Steam", 0.85, "industrial", 4.0, _INDUSTRIAL, _LM_INDUSTRIAL + ("airship_mast",))),
    resources=_STANDARD_RES + ("coal", "aether_gas"),
    base_capacity=40000, rural_density=26, tiers=_MED_TIERS[:-1] + (("great city", 60000), ("metropolis", 400000)),
    special=("industrialisation",), event_weights={"plague": 0.9}, extra_military=("airship squadrons",),
    female_ruler_share=0.3, calendar="AR"))

_register(SettingProfile(
    key="modern", label="Modern",
    description="Nation-states, industrial economies and a long pre-modern past behind them.",
    default_years=1200,
    eras=(Era("ancient", "Ancient Era", 0.0, "ancient", 0.5, _ANCIENT, _LM_ANCIENT),
          Era("middle", "Middle Era", 0.25, "medieval", 1.0, _MEDIEVAL, _LM_MEDIEVAL),
          Era("early_modern", "Early Modern Era", 0.6, "early_modern", 1.8, _EARLY_MODERN, _LM_EARLY_MODERN),
          Era("industrial", "Industrial Era", 0.8, "industrial", 5.0, _INDUSTRIAL, _LM_INDUSTRIAL),
          Era("modern", "Modern Era", 0.91, "modern", 14.0, _MODERN, _LM_MODERN)),
    resources=_STANDARD_RES + ("coal", "oil", "uranium", "rare_earths"),
    base_capacity=40000, rural_density=24, tiers=_MODERN_TIERS,
    special=("industrialisation",), event_weights={"plague": 0.7}, female_ruler_share=0.35, calendar="CE"))

_register(SettingProfile(
    key="scifi", label="Science fiction",
    description="A colonised world: centuries since Landfall, rival colonies, corporations and directorates.",
    default_years=420,
    eras=(Era("landfall", "Landfall Era", 0.0, "future", 0.9, ("colonial_administration",), ("landing_monument", "habitat_dome", "spaceport")),
          Era("expansion", "Expansion Era", 0.15, "future", 1.6, ("colonial_administration", "technocracy", "corporate_state", "republic", "federal_republic"),
              ("habitat_dome", "spaceport", "research_station", "monument", "assembly")),
          Era("consolidation", "Consolidation Era", 0.6, "future", 3.0, ("technocracy", "corporate_state", "republic", "federal_republic", "one_party_state"),
              ("arcology", "spaceport", "research_station", "monument", "assembly", "orbital_elevator"))),
    resources=("grain", "rice", "livestock", "fish", "timber", "salt", "stone", "iron", "copper", "gold", "rare_earths",
               "uranium", "exotic_crystals", "helium_ice", "biotech_flora"),
    base_capacity=120000, rural_density=8, tiers=_MODERN_TIERS,
    special=("landfall",), event_weights={"plague": 0.5}, female_ruler_share=0.5, calendar="AL"))

_register(SettingProfile(
    key="post_apocalyptic", label="Post-apocalyptic",
    description="Survivor states built in the ruins of a fallen industrial civilisation.",
    default_years=1000,
    eras=(Era("ancient", "Ancient Era", 0.0, "ancient", 0.5, _ANCIENT, _LM_ANCIENT),
          Era("middle", "Middle Era", 0.25, "medieval", 1.0, _MEDIEVAL, _LM_MEDIEVAL),
          Era("early_modern", "Early Modern Era", 0.55, "early_modern", 1.8, _EARLY_MODERN, _LM_EARLY_MODERN),
          Era("old_world", "Old World", 0.72, "modern", 12.0, _MODERN, _LM_MODERN),
          Era("aftermath", "Aftermath", 0.88, "post_collapse", 0.35, ("warlord_state", "commune", "remnant_republic", "theocracy", "city_state"),
              ("walls", "fortress", "shrine", "market"))),
    resources=_STANDARD_RES[:12] + ("coal", "oil", "uranium", "scrap", "salvage"),
    base_capacity=40000, rural_density=24, tiers=_MED_TIERS,
    special=("industrialisation", "collapse"), event_weights={"plague": 1.0}, female_ruler_share=0.4, calendar="CE"))


def get_setting(key: str) -> SettingProfile:
    return SETTINGS.get(key, SETTINGS["medieval"])
