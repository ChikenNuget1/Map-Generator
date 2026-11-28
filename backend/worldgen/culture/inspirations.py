"""Cultural inspiration profiles.

An inspiration is a *style source*, not a template. It contributes a sound inventory
(used to generate a fresh language, never real words), architectural motifs, flag
palette tendencies and religious-structure tendencies. Cultures can blend several
inspirations, and every culture's language is a random mutation of its sources, so
two cultures with the same inspiration still sound distinct.

Phoneme lists are ordered roughly by frequency; earlier entries are drawn more often.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Inspiration:
    key: str
    label: str
    region: str
    onsets: str                      # space separated; "_" = empty onset
    vowels: str
    codas: str = ""
    patterns: str = "CV CV CVC"      # syllable shapes, repeated entries weigh more
    root_syllables: tuple[int, int] = (2, 3)
    morpheme_syllables: tuple[int, int] = (1, 2)
    head_first: bool = False         # compound order: "river white" vs "white river"
    orthography: tuple[tuple[str, str], ...] = ()
    forbidden: tuple[str, ...] = ()
    onset_requires: dict = field(default_factory=dict)   # onset -> allowed vowel prefixes
    onset_forbids: dict = field(default_factory=dict)    # onset -> forbidden vowel prefixes
    architecture: tuple[str, ...] = ()
    customs: tuple[str, ...] = ()
    palette: tuple[str, ...] = ()
    deity_weights: dict = field(default_factory=dict)


_J_ORTHO = (("si", "shi"), ("ti", "chi"), ("tu", "tsu"), ("hu", "fu"), ("zi", "ji"), ("di", "ji"),
            ("du", "zu"), ("yi", "i"), ("ye", "e"), ("wu", "u"), ("wi", "i"), ("we", "e"), ("wo", "o"))

INSPIRATIONS: dict[str, Inspiration] = {}


def _add(i: Inspiration) -> None:
    INSPIRATIONS[i.key] = i


_add(Inspiration(
    "japanese", "Japanese-inspired", "East Asia",
    onsets="k t s n m r h y _ g w z d b p", vowels="a o i u e", codas="n",
    patterns="CV CV CV CV CV CVC", root_syllables=(2, 4), morpheme_syllables=(1, 2),
    orthography=_J_ORTHO, forbidden=("nn",),
    architecture=("sweeping tiled roofs", "timber post-and-beam halls", "raked gravel gardens",
                  "tiered pagoda towers", "sliding screen walls"),
    customs=("seasonal flower-viewing gatherings", "formal etiquette of gift exchange", "household ancestral shrines"),
    palette=("#b8282e", "#f2efe6", "#1f2a44", "#111111", "#c9a227"),
    deity_weights={"animist": 3, "ancestor": 2, "pantheon": 2, "philosophical": 1}))

_add(Inspiration(
    "chinese", "Chinese-inspired", "East Asia",
    onsets="_ zh ch sh j q x b p m f d t n l g k h r z c s",
    vowels="a ao an ang ai e en eng ei ou ong o i in ing ian iang iao ie iu u un uan uo ui ua",
    codas="", patterns="CV", root_syllables=(2, 2), morpheme_syllables=(1, 1),
    onset_requires={"j": ("i",), "q": ("i",), "x": ("i",)},
    onset_forbids={"zh": ("i",), "ch": ("i",), "sh": ("i",), "r": ("i",), "z": ("i",), "c": ("i",), "s": ("i",),
                   "g": ("i",), "k": ("i",), "h": ("i",), "f": ("i", "ua", "uo", "ui", "uan", "un", "ong"),
                   "b": ("ua", "uo", "ui", "uan", "un", "ong"), "p": ("ua", "uo", "ui", "uan", "un", "ong"),
                   "m": ("ua", "uo", "ui", "uan", "un", "ong")},
    architecture=("upturned eaves on glazed-tile roofs", "walled courtyard compounds", "lacquered timber columns",
                  "multi-storey pagodas", "moon gates and garden pavilions"),
    customs=("examinations for public office", "lantern festivals at the turn of the year", "ancestral halls kept by each clan"),
    palette=("#c0262d", "#e8b923", "#111111", "#1d5c4b", "#f4efe1"),
    deity_weights={"ancestor": 3, "philosophical": 3, "pantheon": 2, "animist": 1}))

_add(Inspiration(
    "korean", "Korean-inspired", "East Asia",
    onsets="_ g n d s j h m b ch k t p r", vowels="a eo o u i ae e eu yeo yo yu ya",
    codas="n ng l m k", patterns="CV CV CVC CVC", root_syllables=(2, 3), morpheme_syllables=(1, 1),
    forbidden=("ngng", "rr"),
    architecture=("gently curved tile roofs", "heated-floor timber houses", "brightly painted eave brackets",
                  "stone fortress walls along ridgelines"),
    customs=("harvest-moon remembrance rites", "lineage registers kept by every family", "mountain hermitages for study"),
    palette=("#c8102e", "#0047a0", "#f5f3ee", "#111111", "#2e7d4f"),
    deity_weights={"ancestor": 3, "animist": 2, "philosophical": 2, "pantheon": 1}))

_add(Inspiration(
    "south_asian", "South Asian-inspired", "South Asia",
    onsets="k r v s m n d t p b h g j y l ch sh bh dh kh th", vowels="a a i u e o a ai",
    codas="n m r s l t", patterns="CV CV CVC CV", root_syllables=(2, 4), morpheme_syllables=(1, 2),
    architecture=("carved sandstone temples with tiered towers", "stepwells", "pillared audience halls",
                  "latticed stone screens", "domed pavilions"),
    customs=("festivals of lamps", "pilgrimages to river crossings", "elaborate wedding processions"),
    palette=("#ff9933", "#138808", "#7b1e3b", "#f2c14e", "#1b3a6b"),
    deity_weights={"pantheon": 4, "philosophical": 2, "animist": 1}))

_add(Inspiration(
    "middle_eastern", "Middle Eastern-inspired", "West Asia",
    onsets="_ q k h s sh z d t r l m n b f j y kh", vowels="a i u a a ai",
    codas="r l m n s d b q h", patterns="CV CVC CV CVC", root_syllables=(2, 3), morpheme_syllables=(1, 2),
    head_first=True, forbidden=("hh", "qq"),
    architecture=("domes over arcaded courtyards", "geometric tilework", "slender towers",
                  "wind-catcher towers", "covered market streets"),
    customs=("hospitality customs binding host and guest", "calligraphy as the highest art", "caravan fairs"),
    palette=("#006c35", "#ce1126", "#111111", "#f4f1e8", "#c8a24b"),
    deity_weights={"monotheist": 3, "pantheon": 2, "dualist": 1}))

_add(Inspiration(
    "persian", "Persian-inspired", "West Asia",
    onsets="_ k s d r b m n f sh z t g kh v h p j ch", vowels="a o e i u a",
    codas="r n d sh z m", patterns="CV CVC CVC", root_syllables=(2, 3), morpheme_syllables=(1, 2),
    architecture=("monumental arched portals", "turquoise-tiled domes", "terraced gardens with water channels",
                  "columned audience halls"),
    customs=("new-year fire festivals", "poetry recitals at court", "walled paradise gardens"),
    palette=("#239f40", "#da0000", "#f4f1e8", "#1c6ea4", "#c8a24b"),
    deity_weights={"dualist": 3, "monotheist": 2, "pantheon": 1}))

_add(Inspiration(
    "west_african", "West African-inspired", "Africa",
    onsets="_ b k m s d t n g f l y w gb kp ny", vowels="a o e i u",
    codas="n", patterns="CV CV CV V CVC", root_syllables=(2, 4), morpheme_syllables=(1, 2),
    architecture=("sculpted mudbrick walls with projecting timber beams", "conical thatched roofs",
                  "palace compounds of linked courtyards", "carved wooden doors and house posts"),
    customs=("griots who keep genealogies in song", "masquerade festivals", "market days that set the week"),
    palette=("#009e49", "#fcd116", "#ce1126", "#111111", "#7b3f00"),
    deity_weights={"pantheon": 3, "ancestor": 3, "animist": 2}))

_add(Inspiration(
    "east_african", "East African-inspired", "Africa",
    onsets="m k t n w b s l j z ch y d g mb nd sh", vowels="a i u e o",
    codas="", patterns="CV CV CV V", root_syllables=(2, 4), morpheme_syllables=(1, 2),
    head_first=True,
    architecture=("coral-stone townhouses", "intricately carved wooden doors", "thatched round houses",
                  "rock-hewn sanctuaries"),
    customs=("age-set initiations", "monsoon trading fairs", "cattle as bride-wealth"),
    palette=("#006600", "#bb0000", "#111111", "#00a3dd", "#f4c430"),
    deity_weights={"monotheist": 2, "ancestor": 3, "animist": 2}))

_add(Inspiration(
    "romance", "Latin/Romance-inspired", "Europe",
    onsets="_ c t r s m l v d p n b f g br tr cr pr fl gr", vowels="a e i o u ia io",
    codas="n r l s", patterns="CV CV CVC V", root_syllables=(2, 3), morpheme_syllables=(1, 2),
    head_first=True, forbidden=("ii", "uu"),
    architecture=("arcaded piazzas", "terracotta roofs", "domed basilicas", "colonnaded forums", "fortified hill towns"),
    customs=("saints' day processions", "guild-sponsored carnival", "wine-harvest feasts"),
    palette=("#009246", "#ce2b37", "#f4f1e8", "#0055a4", "#f2c14e"),
    deity_weights={"pantheon": 3, "monotheist": 3}))

_add(Inspiration(
    "germanic", "Germanic-inspired", "Europe",
    onsets="b d h l m r s w g k t f n st br gr fr dr kr", vowels="a e i o u ei au",
    codas="n r l d t k st ld rn ng rg", patterns="CVC CVC CV CVC", root_syllables=(1, 3), morpheme_syllables=(1, 1),
    architecture=("half-timbered houses", "steep slate roofs", "brick-gothic guildhalls", "stone keeps on river bluffs"),
    customs=("midwinter fire festivals", "guild apprenticeship rites", "beer-brewing fairs"),
    palette=("#111111", "#dd0000", "#ffce00", "#f4f1e8", "#1f4e9c"),
    deity_weights={"pantheon": 3, "monotheist": 2, "animist": 1}))

_add(Inspiration(
    "norse", "Norse-inspired", "Europe",
    onsets="h s b d g k t r v f l m n sk st th hr", vowels="a e i o u y ei",
    codas="r n l d k ld rn rd", patterns="CVC CV CVC", root_syllables=(1, 3), morpheme_syllables=(1, 1),
    architecture=("turf-roofed longhouses", "carved stave halls", "timber palisades", "standing runestones"),
    customs=("law-speaking assemblies", "midsummer bonfires", "ship burials for the honoured dead"),
    palette=("#00205b", "#ba0c2f", "#f4f1e8", "#006aa7", "#fecc00"),
    deity_weights={"pantheon": 4, "animist": 1}))

_add(Inspiration(
    "slavic", "Slavic-inspired", "Europe",
    onsets="v b g d z k l m n p r s t ch sh zh br gr dr st sl kr pr", vowels="a o e i u y ia",
    codas="v k n r l sk", patterns="CV CV CVC", root_syllables=(2, 3), morpheme_syllables=(1, 2),
    architecture=("onion-domed churches", "log-built timber halls", "white-stone citadels", "painted wooden gables"),
    customs=("spring renewal festivals", "bread-and-salt welcomes", "name-day feasts"),
    palette=("#f4f1e8", "#0039a6", "#d52b1e", "#1f7a3a", "#f2c14e"),
    deity_weights={"pantheon": 3, "animist": 2, "monotheist": 2}))

_add(Inspiration(
    "celtic", "Celtic-inspired", "Europe",
    onsets="b c d g l m n r s t br cl gl dr gw", vowels="a e i o u ae ea",
    codas="n r l th s ch dd", patterns="CVC CV CVC", root_syllables=(1, 3), morpheme_syllables=(1, 1),
    head_first=True,
    architecture=("stone ringforts", "thatched roundhouses", "carved standing stones", "hillforts with earthen ramparts"),
    customs=("seasonal fire festivals at the quarter days", "bardic contests", "fosterage between families"),
    palette=("#169b62", "#ff883e", "#f4f1e8", "#00247d", "#7a1f2b"),
    deity_weights={"pantheon": 3, "animist": 3}))

_add(Inspiration(
    "hellenic", "Hellenic-inspired", "Europe",
    onsets="k t p d l m n r s th ph ch g b kr tr pr", vowels="a e i o y ai eo",
    codas="s n r", patterns="CV CV CVC", root_syllables=(2, 4), morpheme_syllables=(1, 2),
    architecture=("marble colonnaded temples", "open-air theatres", "public assembly squares", "hilltop citadels"),
    customs=("athletic games in honour of the gods", "theatre festivals", "oracle consultations"),
    palette=("#0d5eaf", "#f4f1e8", "#8a1c1c", "#c8a24b"),
    deity_weights={"pantheon": 4, "philosophical": 2}))

_add(Inspiration(
    "mesoamerican", "Mesoamerican-inspired", "Americas",
    onsets="t tl tz ch k x m n p y w h l c", vowels="a e i o",
    codas="l n x k tl", patterns="CV CV CVC", root_syllables=(2, 4), morpheme_syllables=(1, 2),
    forbidden=("tltl", "xx"),
    architecture=("stepped pyramid temples", "plastered ceremonial plazas", "carved stone stelae", "ball courts"),
    customs=("calendar-round ceremonies", "ritual ball games", "feathered-cloak investitures"),
    palette=("#006847", "#ce1126", "#e8b923", "#1a5e9a", "#111111"),
    deity_weights={"pantheon": 4, "animist": 1}))

_add(Inspiration(
    "polynesian", "Polynesian-inspired", "Oceania",
    onsets="_ k t m n p h w r l v f ng", vowels="a e i o u",
    codas="", patterns="CV CV V", root_syllables=(2, 4), morpheme_syllables=(1, 2),
    head_first=True,
    architecture=("carved meeting houses", "raised stone platforms", "outrigger boathouses", "thatched pavilions"),
    customs=("star-path navigation lore", "genealogy recitations", "communal feasting after the voyaging season"),
    palette=("#ce1126", "#f4f1e8", "#002b7f", "#111111", "#f2c14e"),
    deity_weights={"pantheon": 3, "ancestor": 3, "animist": 2}))


INSPIRATION_GROUPS = {
    "East Asia": ["japanese", "chinese", "korean"],
    "South & West Asia": ["south_asian", "middle_eastern", "persian"],
    "Africa": ["west_african", "east_african"],
    "Europe": ["romance", "germanic", "norse", "slavic", "celtic", "hellenic"],
    "Americas & Oceania": ["mesoamerican", "polynesian"],
}


def get_inspiration(key: str) -> Inspiration:
    return INSPIRATIONS.get(key, INSPIRATIONS["romance"])
