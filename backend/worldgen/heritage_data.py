"""Tables for the heritage stage: the raw materials of food, dress, music, letters, sport, festivals, customs, building,
folklore and the arts, each with the conditions (land, climate, traits, era, faith) under which a people develops it.

Every entry is plain English; the heritage stage composes entries into a people's own traditions and the naming stage
names them in that people's language. Conditions are evaluated against a context dict (see heritage._Ctx)."""
from __future__ import annotations

CATEGORIES = ["cuisine", "clothing", "music", "literature", "sports", "festivals", "customs", "architecture", "folklore", "arts"]
CATEGORY_LABEL = {"cuisine": "Cuisine", "clothing": "Clothing", "music": "Music", "literature": "Literature", "sports": "Sports",
                  "festivals": "Festivals", "customs": "Customs", "architecture": "Architecture", "folklore": "Folklore", "arts": "Arts"}

# ------------------------------------------------------------------ cuisine
STAPLE_INGREDIENTS = {"rice": ["rice"], "wheat bread": ["wheat"], "rye and barley": ["rye", "barley"],
                      "millet and sorghum": ["millet", "sorghum"], "tubers and plantains": ["yams", "plantains"], "fish": ["fish"],
                      "dairy and mutton": ["mutton", "sheep's cheese"], "dates": ["dates"], "wine": ["grapes"], "olives": ["olives"]}
INGREDIENT_CONCEPT = {"rice": "rice", "wheat": "wheat", "rye": "rye", "barley": "barley", "millet": "millet", "sorghum": "grain",
                      "yams": "root", "plantains": "fruit", "fish": "fish", "mutton": "sheep", "sheep's cheese": "cheese", "dates": "date",
                      "grapes": "vine", "olives": "olive", "honey": "honey", "salt": "salt", "spices": "spice"}
METHODS = [
    ("smoked over smouldering wood", "smoke", lambda c: c.env["cold"] > 0.25 or c.env["forest"] > 0.4),
    ("slow-stewed in clay pots", "pot", lambda c: True),
    ("grilled over open coals", "coal", lambda c: c.env["grassland"] > 0.25 or c.has("pastoral", "nomadic")),
    ("baked in clay ovens", "oven", lambda c: c.env["desert"] > 0.1 or (c.env["warm"] > 0.4 and c.env["precipitation"] < 900)),
    ("steamed in woven baskets", "steam", lambda c: "rice" in c.ingredients),
    ("salted and sun-dried", "salt", lambda c: c.env["coast"] > 0.3 or c.env["desert"] > 0.2),
    ("fermented for months", "sour", lambda c: c.env["cold"] > 0.3 or (c.env["warm"] > 0.5 and c.env["precipitation"] > 1100)),
    ("pickled in brine", "brine", lambda c: 0.0 < c.env["temperature"] < 14),
    ("roasted in pits lined with leaves", "pit", lambda c: c.env["warm"] > 0.4 and c.env["forest"] > 0.2),
    ("fried in oil", "oil", lambda c: "olives" in c.ingredients),
]
DISH_FORMS = {
    "rice": [("porridge", "porridge"), ("cakes", "cake"), ("bowls", "bowl"), ("noodles", "noodle")],
    "wheat": [("flatbread", "bread"), ("dumplings", "dumpling"), ("pies", "pie"), ("noodles", "noodle"), ("pastries", "pastry")],
    "rye": [("dark bread", "bread"), ("porridge", "porridge")], "barley": [("porridge", "porridge"), ("soup", "soup")],
    "millet": [("porridge", "porridge"), ("flatbread", "bread")], "sorghum": [("porridge", "porridge")],
    "yams": [("mash", "mash"), ("fritters", "fritter")], "plantains": [("fritters", "fritter"), ("mash", "mash")],
    "fish": [("stew", "stew"), ("grilled fish", "fish"), ("fish sauce", "sauce")], "mutton": [("skewers", "spit"), ("stew", "stew"), ("sausages", "sausage")],
    "sheep's cheese": [("cheese", "cheese"), ("curds", "curd")], "dates": [("sweet cakes", "cake")], "olives": [("relish", "relish")],
    "grapes": [("syrup", "syrup")], "meat": [("stew", "stew"), ("roast", "roast"), ("sausages", "sausage")],
    "game": [("stew", "stew"), ("roast", "roast")], "fruit": [("preserve", "jam"), ("tart", "pie")],
}
# some dishes are made one way only
FORM_METHOD = {"skewers": "grilled over open coals", "flatbread": "baked on hot stones", "grilled fish": "grilled over open coals",
               "cheese": "aged in cool cellars", "curds": "set with rennet", "fish sauce": "fermented in the sun",
               "porridge": "simmered for hours", "stew": "slow-stewed in clay pots", "soup": "simmered with herbs",
               "dumplings": "steamed", "pies": "baked in clay ovens", "pastries": "baked in clay ovens", "sweet cakes": "baked in clay ovens",
               "cakes": "steamed", "fritters": "fried in hot fat", "mash": "boiled and pounded", "noodles": "boiled", "roast": "roasted on a spit",
               "sausages": "smoked", "dark bread": "baked in clay ovens", "syrup": "boiled down", "relish": "pickled in brine",
               "preserve": "boiled with honey", "tart": "baked"}
OCCASIONS = ["everyday fare", "eaten at every feast", "sold by street vendors", "served to honoured guests", "a dish for the poor",
             "cooked for weddings", "taken on long journeys"]
DRINKS = [
    ("ale brewed from barley", "ale", lambda c: "barley" in c.ingredients or "rye" in c.ingredients),
    ("wine pressed from grapes", "wine", lambda c: "grapes" in c.ingredients or "wine" in c.resources),
    ("rice wine", "rice wine", lambda c: "rice" in c.ingredients),
    ("fermented mare's milk", "milk wine", lambda c: c.has("nomadic", "pastoral") and c.env["grassland"] > 0.2),
    ("mead brewed from wild honey", "mead", lambda c: "honey" in c.ingredients),
    ("millet beer", "beer", lambda c: "millet" in c.ingredients or "sorghum" in c.ingredients),
    ("palm wine", "palm wine", lambda c: c.env["warm"] > 0.5 and c.env["coast"] > 0.2),
    ("herbal infusions", "brew", lambda c: True),
]

# ------------------------------------------------------------------ clothing
GARMENTS = {
    "cold": ["fur-lined coat", "felt boots", "knitted cap", "layered wool tunic", "padded mittens"],
    "dry": ["loose flowing robe", "head wrap", "face veil against the sand", "leather sandals"],
    "wet": ["wrapped skirt-cloth", "light open tunic", "broad straw hat", "bare feet or wooden sandals"],
    "temperate": ["belted tunic", "hooded cloak", "embroidered waistcoat", "linen shirt", "wooden clogs"],
    "rider": ["riding trousers", "wide sash", "felt hat", "high boots"],
    "sea": ["oilskin coat", "thick knitted jersey"],
}
MATERIALS = [
    ("wool", lambda c: c.keeps("sheep", "goat", "livestock") or "wool" in c.resources or c.env["cold"] > 0.2),
    ("linen", lambda c: c.env["temperature"] < 20 and c.env["river"] > 0.03),
    ("cotton", lambda c: "cotton" in c.resources or c.keeps("cotton")),
    ("silk", lambda c: "silk" in c.resources or c.keeps("silkworm", "mulberry")),
    ("furs", lambda c: c.env["cold"] > 0.3 or "furs" in c.resources),
    ("leather and felt", lambda c: c.has("pastoral", "nomadic")),
    ("bark cloth", lambda c: c.env["warm"] > 0.5 and c.env["forest"] > 0.3),
    ("woven grass", lambda c: c.env["warm"] > 0.5 and c.env["grassland"] > 0.3),
]
ORNAMENTS = [
    ("gold arm-rings", lambda c: "gold" in c.resources), ("silver brooches", lambda c: "silver" in c.resources),
    ("copper bangles", lambda c: "copper" in c.resources), ("shell necklaces", lambda c: c.env["coast"] > 0.3),
    ("feathered headdresses", lambda c: c.uses("feathers")), ("glass beads", lambda c: c.tech_rank >= 2),
    ("carved bone pendants", lambda c: True), ("amber charms", lambda c: c.env["coast"] > 0.2 and c.env["cold"] > 0.1),
]
COLOURS = {"red": (200, 40, 40), "crimson": (150, 20, 40), "white": (240, 240, 230), "black": (25, 25, 25), "indigo": (40, 50, 110),
           "blue": (40, 90, 180), "green": (40, 120, 60), "gold": (200, 160, 40), "saffron": (230, 140, 30), "purple": (110, 40, 120),
           "ochre": (180, 120, 50), "grey": (128, 128, 128)}

# ------------------------------------------------------------------ music
INSTRUMENTS = [
    ("frame drum", "drum", "percussion", lambda c: True),
    ("goblet drum", "drum", "percussion", lambda c: c.env["warm"] > 0.3 or c.env["desert"] > 0.1),
    ("talking drum", "drum", "percussion", lambda c: c.env["warm"] > 0.5 and c.env["forest"] > 0.2),
    ("reed flute", "reed", "wind", lambda c: c.env["river"] > 0.04 or c.env["wetland"] > 0.05),
    ("bone flute", "bone", "wind", lambda c: c.env["cold"] > 0.2),
    ("bamboo flute", "reed", "wind", lambda c: c.env["warm"] > 0.4 and c.env["precipitation"] > 1100),
    ("lyre", "string", "strings", lambda c: c.env["temperature"] > 8),
    ("long-necked lute", "string", "strings", lambda c: c.env["grassland"] > 0.2 or c.env["desert"] > 0.1),
    ("harp", "string", "strings", lambda c: c.env["forest"] > 0.2),
    ("zither", "string", "strings", lambda c: c.has("scholarly") or c.env["river"] > 0.06),
    ("horsehair fiddle", "horse", "strings", lambda c: c.keeps("horse") or c.has("nomadic")),
    ("ram's-horn trumpet", "horn", "brass", lambda c: c.has("pastoral", "martial")),
    ("bronze gong", "bell", "percussion", lambda c: "copper" in c.resources or "tin" in c.resources),
    ("bagpipe", "bag", "wind", lambda c: c.has("pastoral") and c.env["cold"] > 0.1),
    ("wooden xylophone", "wood", "percussion", lambda c: c.env["warm"] > 0.5 and c.env["forest"] > 0.3),
    ("conch trumpet", "shell", "wind", lambda c: c.env["coast"] > 0.3 and c.env["warm"] > 0.3),
]
GENRES = [
    ("sea songs sung at the oars", "sea", lambda c: c.has("seafaring") or c.env["coast"] > 0.35),
    ("harvest songs", "harvest", lambda c: c.has("agrarian") or c.env["fertility"] > 0.5),
    ("herding calls and songs", "herd", lambda c: c.has("pastoral", "nomadic")),
    ("sung epics", "deed", lambda c: c.has("martial", "scholarly")),
    ("temple chant", "holy", lambda c: c.has("pious") or c.religion_kind == "organised"),
    ("court ensembles", "court", lambda c: c.has("hierarchical")),
    ("circle dances", "ring", lambda c: True),
    ("mountain yodelling", "echo", lambda c: c.env["mountain"] > 0.2),
]
MODERN_GENRES = {"early_modern": ("chamber music", "hall"), "industrial": ("music-hall songs", "street"),
                 "modern": ("radio dance music", "beat"), "future": ("synthesised soundscapes", "light")}

# ------------------------------------------------------------------ literature
VERSE_FORMS = [
    ("praise poems for warriors and rulers", "praise", lambda c: c.has("martial", "hierarchical")),
    ("strict four-line verses", "verse", lambda c: c.has("scholarly")),
    ("hymns to the gods", "hymn", lambda c: c.has("pious")),
    ("riddle contests", "riddle", lambda c: True),
    ("love lyrics", "heart", lambda c: True),
    ("proverbs", "word", lambda c: True),
]
PROSE_BY_ERA = {"early_modern": ("printed romances", "book"), "industrial": ("novels in instalments", "tale"),
                "modern": ("novels and films", "screen"), "future": ("interactive sagas", "dream")}

# ------------------------------------------------------------------ sports
SPORTS = [
    ("wrestling", "grip", lambda c: c.has("martial") or c.env["grassland"] > 0.2, "strength"),
    ("archery contests", "bow", lambda c: c.has("martial", "nomadic"), "skill"),
    ("horse racing", "horse", lambda c: c.keeps("horse") or c.has("nomadic", "pastoral"), "speed"),
    ("a mounted ball game", "horse", lambda c: c.has("nomadic") and c.keeps("horse"), "team"),
    ("boat races", "oar", lambda c: c.has("seafaring") or c.env["coast"] > 0.3 or c.env["river"] > 0.08, "team"),
    ("stone lifting", "stone", lambda c: c.env["mountain"] > 0.15 or c.has("highland"), "strength"),
    ("hill running", "hill", lambda c: c.env["hills"] > 0.3, "speed"),
    ("skating and sledge races", "ice", lambda c: c.env["cold"] > 0.35, "speed"),
    ("a kicked-ball game between villages", "ball", lambda c: c.has("agrarian") or c.env["fertility"] > 0.45, "team"),
    ("a stick-and-ball game", "stick", lambda c: c.env["grassland"] > 0.15 or c.env["forest"] > 0.3, "team"),
    ("a strategy board game", "board", lambda c: c.has("scholarly", "hierarchical"), "mind"),
    ("tug-of-war", "rope", lambda c: True, "team"),
    ("diving for shells", "deep", lambda c: c.env["coast"] > 0.3 and c.env["warm"] > 0.3, "skill"),
    ("falconry", "hawk", lambda c: c.uses("falconry"), "skill"),
]

# ------------------------------------------------------------------ festivals
SEASONAL = [
    ("the sowing festival", ["seed", "spring"], "blesses the fields before the first sowing", lambda c: c.has("agrarian") or c.env["fertility"] > 0.4),
    ("the festival of first snow", ["snow"], "greets the first snowfall with bonfires and hot drinks", lambda c: c.env["cold"] > 0.3),
    ("the coming of the rains", ["rain"], "dances the rains in after the dry season", lambda c: c.env["warm"] > 0.4),
    ("the moving of the herds", ["herd", "road"], "sends the herds to the summer pastures with music", lambda c: c.has("pastoral", "nomadic")),
    ("the new year", ["new", "year"], "turns the year with feasting, gifts and a cleaning of every house", lambda c: True),
    ("the night of the dead", ["dead", "night"], "remembers the ancestors with lamps on every grave", lambda c: c.religion_structure in ("ancestor", "animist")),
]

# ------------------------------------------------------------------ customs
GREETINGS = [
    ("a bow, deeper to elders and superiors", lambda c: c.has("hierarchical")),
    ("a clasp of forearms between equals", lambda c: c.has("egalitarian", "martial")),
    ("a blessing spoken with a touch of the brow", lambda c: c.has("pious")),
    ("a firm handshake", lambda c: c.has("mercantile")),
    ("a hand laid on the heart", lambda c: c.has("nomadic", "pastoral")),
    ("touching foreheads", lambda c: c.env["coast"] > 0.3 and c.env["warm"] > 0.3),
    ("a kiss on each cheek", lambda c: True),
]
HOSPITALITY = [
    ("guest-right: any stranger is owed three days of food and shelter", lambda c: c.has("nomadic", "pastoral")),
    ("water is offered before any word is spoken", lambda c: c.env["desert"] > 0.1),
    ("guests are greeted with bread and salt", lambda c: c.has("agrarian") or "salt" in c.resources),
    ("visitors take off their shoes and are seated by rank", lambda c: c.has("hierarchical")),
    ("no guest leaves without a gift", lambda c: c.has("mercantile", "seafaring")),
    ("a guest's cup is never allowed to stand empty", lambda c: True),
]
MARRIAGE = [
    ("marriages are arranged between families and sealed with a bride-price", lambda c: c.has("hierarchical")),
    ("couples choose freely and are joined by handfasting before witnesses", lambda c: c.has("egalitarian")),
    ("the bride brings a dowry, and the couple are blessed at the temple", lambda c: c.has("pious")),
    ("a husband moves into his wife's household", lambda c: c.has("seafaring", "agrarian") and c.has("egalitarian")),
    ("weddings last three days and the whole village is fed", lambda c: True),
    ("the couple leap a fire together to seal the match", lambda c: c.env["cold"] > 0.15),
]
FUNERALS = [
    ("the dead are given to the birds on high platforms", lambda c: c.env["mountain"] > 0.3 and c.env["forest"] < 0.2),
    ("the dead are sent out to sea on burning boats", lambda c: c.has("seafaring") and c.env["cold"] > 0.1),
    ("the dead are laid in dry rock tombs", lambda c: c.env["desert"] > 0.15),
    ("the dead are burned on pyres and their ashes scattered on the river", lambda c: c.env["river"] > 0.05),
    ("the dead join the household shrine as honoured ancestors", lambda c: c.religion_structure == "ancestor"),
    ("the dead are buried under great earth mounds", lambda c: c.has("martial", "hierarchical")),
    ("the dead are buried in the village graveyard and mourned for forty days", lambda c: True),
]
COMING_OF_AGE = [
    ("at fifteen the young spend a night alone in the wild", lambda c: c.env["forest"] > 0.3 or c.has("martial")),
    ("the young receive their adult names at the spring festival", lambda c: True),
    ("the young recite their lineage before the elders", lambda c: c.has("hierarchical", "scholarly")),
    ("the young sail out alone and return with a catch", lambda c: c.has("seafaring")),
]

# ------------------------------------------------------------------ architecture
TECHNIQUES = [
    ("post-and-beam timber framing", "beam", lambda c: "timber" in c.materials),
    ("corbelled and arched stonework", "arch", lambda c: "dressed stone" in c.materials or "fieldstone and timber" in c.materials),
    ("rammed earth and adobe with flat roofs", "earth", lambda c: "sun-dried mudbrick" in c.materials),
    ("fired-brick vaults and domes", "dome", lambda c: "fired brick" in c.materials),
    ("houses on stilts above the floods", "stilt", lambda c: c.env["wetland"] > 0.05 or "reed and thatch" in c.materials),
    ("coral-stone walls bound with lime", "coral", lambda c: "coral stone" in c.materials),
    ("wind towers that draw cool air into the house", "wind", lambda c: c.env["desert"] > 0.1),
    ("turf roofs and thick walls against the cold", "turf", lambda c: c.env["cold"] > 0.3),
    ("courtyard houses turned inward from the street", "court", lambda c: c.env["warm"] > 0.3),
]
ERA_BUILDING = {"early_modern": ("domed halls with painted ceilings", "dome"), "industrial": ("cast-iron and glass halls", "glass"),
                "modern": ("concrete and steel towers", "tower"), "future": ("grown and printed habitats", "grow")}

# ------------------------------------------------------------------ folklore
SUPERSTITIONS = [
    ("never whistle after dark, or the dead will answer", lambda c: c.env["cold"] > 0.1 or c.env["forest"] > 0.3),
    ("spilled salt must be thrown over the left shoulder", lambda c: True),
    ("a red sky at dawn means a storm before night", lambda c: c.env["coast"] > 0.2),
    ("never speak the name of the sandstorm", lambda c: c.env["desert"] > 0.1),
    ("a house must not be built facing the mountain", lambda c: c.env["mountain"] > 0.15),
    ("doorways are hung with iron to keep out spirits", lambda c: "iron" in c.resources),
    ("an odd number of guests brings bad luck", lambda c: c.has("hierarchical")),
    ("whoever sees the first swallow of spring will be rich", lambda c: True),
]
TRICKSTERS = {"fox": "the clever {s}", "crow": "the thieving {s}", "raven": "the thieving {s}", "spider": "the cunning {s}",
              "hare": "the quick {s}", "jackal": "the sly {s}", "monkey": "the mischievous {s}", "coyote": "the sly {s}",
              "magpie": "the thieving {s}", "weasel": "the sly {s}", "otter": "the playful {s}"}

# ------------------------------------------------------------------ arts
PAINTING = [
    ("figurative wall paintings of gods and heroes", "wall", lambda c: c.religion_structure in ("pantheon", "animist", "dualist")),
    ("geometric and floral decoration without images of people", "line", lambda c: c.religion_structure == "monotheist"),
    ("ink landscapes on scrolls", "ink", lambda c: c.religion_structure == "philosophical" or c.has("scholarly")),
    ("painted ancestor tablets", "face", lambda c: c.religion_structure == "ancestor"),
    ("icons painted on wood", "icon", lambda c: c.religion_kind == "organised"),
]
SCULPTURE = [
    ("stone statuary", "stone", lambda c: "dressed stone" in c.materials or "marble" in c.resources),
    ("woodcarving", "wood", lambda c: "timber" in c.materials or c.env["forest"] > 0.3),
    ("bronze casting", "bronze", lambda c: "copper" in c.resources or "tin" in c.resources),
    ("terracotta figures", "clay", lambda c: True),
]
CRAFTS = [
    ("painted pottery", "clay", lambda c: True),
    ("patterned weaving", "loom", lambda c: True),
    ("ironwork", "iron", lambda c: "iron" in c.resources),
    ("goldsmithing", "gold", lambda c: "gold" in c.resources or "silver" in c.resources),
    ("glassblowing", "glass", lambda c: c.env["coast"] > 0.2 and c.tech_rank >= 2),
    ("lacquerware", "lacquer", lambda c: c.env["warm"] > 0.3 and c.env["forest"] > 0.3),
    ("tooled leatherwork", "leather", lambda c: c.has("pastoral", "nomadic")),
    ("basketry", "reed", lambda c: c.env["wetland"] > 0.03 or c.env["river"] > 0.05),
    ("embroidery", "thread", lambda c: True),
    ("calligraphy", "brush", lambda c: c.has("scholarly")),
]
ERA_ARTS = {"early_modern": ("oil painting on canvas", "oil"), "industrial": ("photography", "light"), "modern": ("cinema", "screen"),
            "future": ("light sculpture", "light")}

# how readily each kind of contact carries each kind of tradition
CARRY = {
    "cuisine": {"trade": 0.5, "rule": 0.4, "migration": 0.65, "neighbours": 0.25, "colony": 0.5, "marriage": 0.15, "faith": 0.05, "war": 0.15},
    "clothing": {"trade": 0.25, "rule": 0.35, "migration": 0.3, "neighbours": 0.15, "colony": 0.45, "marriage": 0.45, "faith": 0.15, "war": 0.05},
    "music": {"trade": 0.2, "rule": 0.2, "migration": 0.5, "neighbours": 0.25, "colony": 0.35, "marriage": 0.3, "faith": 0.3, "war": 0.05},
    "literature": {"trade": 0.15, "rule": 0.3, "migration": 0.2, "neighbours": 0.1, "colony": 0.35, "marriage": 0.2, "faith": 0.4, "war": 0.0},
    "sports": {"trade": 0.15, "rule": 0.35, "migration": 0.25, "neighbours": 0.3, "colony": 0.6, "marriage": 0.05, "faith": 0.0, "war": 0.1},
    "festivals": {"trade": 0.05, "rule": 0.25, "migration": 0.3, "neighbours": 0.15, "colony": 0.4, "marriage": 0.1, "faith": 0.6, "war": 0.0},
    "customs": {"trade": 0.05, "rule": 0.2, "migration": 0.3, "neighbours": 0.2, "colony": 0.3, "marriage": 0.2, "faith": 0.45, "war": 0.0},
    "architecture": {"trade": 0.15, "rule": 0.45, "migration": 0.15, "neighbours": 0.15, "colony": 0.6, "marriage": 0.1, "faith": 0.5, "war": 0.05},
    "folklore": {"trade": 0.1, "rule": 0.2, "migration": 0.45, "neighbours": 0.35, "colony": 0.25, "marriage": 0.1, "faith": 0.1, "war": 0.2},
    "arts": {"trade": 0.4, "rule": 0.3, "migration": 0.25, "neighbours": 0.15, "colony": 0.35, "marriage": 0.2, "faith": 0.3, "war": 0.05},
}
VIA_LABEL = {"trade": "trade", "rule": "rule", "migration": "migrants", "neighbours": "neighbours", "colony": "colonists",
             "marriage": "royal marriage", "faith": "shared faith", "war": "war", "fusion": "a new people", "community": "a community"}
