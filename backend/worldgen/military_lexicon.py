"""Vocabulary for naming armed forces and military sites.

Every country forms naming habits once (how it styles its services, what it calls its barracks, whom it honours, whether it
numbers its sites or keeps its own words), so names agree within a country and differ between countries. Templates use
placeholders filled in ``military_names``:

forces       {A} country adjective, {C} country, {P} people, {H} headquarters town, {N} native name, {E} the country's emblem,
             {R} religion, {Cap} capital
installations {town}, {BW} the country's word for barracks, {Fort}, {Camp}, {hero_f} / {hero_s} a hero's family or short name,
             {ruler_s} a monarch, {feature} a river, range, lake or island nearby, {sea} the sea offshore, {native:HEAD} a
             native compound ending in HEAD, {n} a number, {A}, {C}, {Dir} a quarter of the country, {facing} the neighbour
             faced, {fam} a great house, {Royal} "Royal " or "Imperial ", {Lt} a letter, {Ord} an ordinal
"""
from __future__ import annotations

# ------------------------------------------------------------------ government families
GOV_FAMILY = {
    "feudal_monarchy": "mon", "principality": "mon", "absolute_monarchy": "mon", "constitutional_monarchy": "mon",
    "empire": "imp", "one_party_state": "left", "commune": "left", "theocracy": "theo", "military_junta": "jun",
    "warlord_state": "jun", "federal_republic": "fed", "tribal_confederation": "tribe", "chiefdom": "tribe",
    "corporate_state": "corp", "merchant_republic": "corp", "technocracy": "corp", "oligarchy": "corp", "magocracy": "mage",
    "republic": "rep", "remnant_republic": "rep", "colonial_administration": "rep", "city_state": "rep",
}
# a family may also use templates written for these others
GOV_ALSO = {"imp": {"mon"}, "tribe": {"rep"}, "mage": {"rep"}, "fed": {"rep"}, "corp": {"rep"}, "jun": {"rep"}, "theo": set(),
            "left": set(), "mon": set(), "rep": set()}

# ------------------------------------------------------------------ main services: one scheme per country
SCHEMES = {
    "classic": ("any", {"army": "{A} Army", "navy": "{A} Navy", "air_force": "{A} Air Force"}),
    "crown": ("mon", {"army": "Royal {A} Army", "navy": "Royal {A} Navy", "air_force": "Royal {A} Air Force"}),
    "crown_fleet": ("mon", {"army": "Royal Army of {C}", "navy": "Royal {A} Fleet", "air_force": "Royal {A} Air Corps"}),
    "forces": ("rep fed jun left corp", {"army": "{A} Ground Forces", "navy": "{A} Naval Forces",
                                         "air_force": "{A} Air and Air Defence Forces"}),
    "self_defence": ("rep fed corp", {"army": "{A} Land Defence Force", "navy": "{A} Maritime Defence Force",
                                      "air_force": "{A} Air Defence Force"}),
    "service": ("rep mon fed tribe", {"army": "{A} Army", "navy": "{A} Naval Service", "air_force": "{A} Air Corps"}),
    "of": ("any", {"army": "Army of {C}", "navy": "Navy of {C}", "air_force": "Air Arm of {C}"}),
    "national": ("rep jun tribe", {"army": "{A} National Army", "navy": "{A} National Navy",
                                   "air_force": "{A} National Air Force"}),
    "arms": ("rep mon jun", {"army": "{A} Land Army", "navy": "{A} War Navy", "air_force": "{A} Air Army"}),
    "people": ("left", {"army": "{A} People's Army", "navy": "{A} People's Navy", "air_force": "{A} People's Air Force"}),
    "revolution": ("left jun", {"army": "{A} Revolutionary Army", "navy": "{A} Revolutionary Navy",
                                "air_force": "{A} Revolutionary Air Force"}),
    "workers": ("left", {"army": "Workers' and Farmers' Army of {C}", "navy": "{A} Workers' Fleet",
                         "air_force": "{A} Workers' Air Arm"}),
    "imperial": ("imp", {"army": "Imperial {A} Army", "navy": "Imperial {A} Navy", "air_force": "Imperial {A} Air Service"}),
    "imperial_fleet": ("imp", {"army": "Imperial Land Forces of {C}", "navy": "Imperial {A} Fleet",
                               "air_force": "Imperial {A} Air Arm"}),
    "holy": ("theo", {"army": "Holy Army of {C}", "navy": "Holy Fleet of {C}", "air_force": "{A} Air Guard of the Faith"}),
    "faithful": ("theo", {"army": "Army of the Faithful of {C}", "navy": "{A} Fleet of the Faithful",
                          "air_force": "{A} Wings of the Faithful"}),
    "federal": ("fed", {"army": "{A} Federal Army", "navy": "{A} Federal Navy", "air_force": "{A} Federal Air Force"}),
    "guard": ("jun", {"army": "{A} National Guard", "navy": "{A} Coastal Navy", "air_force": "{A} Military Aviation"}),
    "security": ("corp", {"army": "{A} Security Forces", "navy": "{A} Maritime Security Forces",
                          "air_force": "{A} Aerial Security Forces"}),
    "conclave": ("mage", {"army": "Conclave Army of {C}", "navy": "{A} Conclave Fleet", "air_force": "{A} Conclave Air Arm"}),
    "defence_army": ("tribe rep", {"army": "{A} Defence Army", "navy": "{A} Coastal Defence Fleet", "air_force": "{A} Air Wing"}),
}

# ------------------------------------------------------------------ other services: (template, families)
FORCE_FORMS: dict[str, list[tuple[str, str]]] = {
    "marines": [("Royal Marines", "mon"), ("Royal {A} Marine Corps", "mon"), ("{A} Marine Corps", "any"),
                ("{A} Naval Infantry", "any"), ("{A} Marine Infantry", "rep jun"), ("{A} Sea Soldiers", "tribe mon"),
                ("People's Naval Infantry of {C}", "left"), ("Imperial Marines of {C}", "imp"), ("{A} Amphibious Corps", "rep fed corp"),
                ("Marine Brigade of {C}", "jun rep")],
    "special_forces": [("Special Operations Command", "any"), ("{A} Special Forces Command", "any"),
                       ("{A} Special Purpose Forces", "left jun"), ("{A} Special Service Group", "rep mon"),
                       ("the {E} Commandos", "any"), ("the {E} Regiment", "mon rep"), ("{A} Rangers", "rep fed"),
                       ("{A} Commando Corps", "any"), ("{A} Special Reconnaissance Brigade", "any"),
                       ("Deep Reconnaissance Group of {C}", "any"), ("the {N} Group", "any"), ("{A} Special Air Regiment", "mon"),
                       ("Special Tasks Directorate of {C}", "left jun"), ("{A} Special Intervention Group", "rep corp")],
    "strategic_forces": [("Strategic Forces Command", "any"), ("{A} Strategic Rocket Forces", "left jun"),
                         ("{A} Strategic Deterrent Command", "rep mon fed"), ("{A} Missile Forces", "any"),
                         ("{A} Strategic Missile Command", "any"), ("{A} Special Weapons Command", "rep corp"),
                         ("{A} Deterrence Forces", "any"), ("Strategic Arm of {C}", "any")],
    "reserve": [("Territorial Army", "mon"), ("Royal {A} Reserve", "mon"), ("{A} National Reserve", "rep"),
                ("{A} National Guard", "rep fed"), ("{A} Home Guard", "any"), ("{A} Territorial Defence Force", "rep jun"),
                ("{A} Army Reserve", "any"), ("{A} Volunteer Reserve", "mon rep"), ("People's Militia of {C}", "left"),
                ("{A} Workers' Militia", "left"), ("the {N}", "any"), ("Imperial Reserve of {C}", "imp"),
                ("{A} Reserve Forces", "any"), ("{A} Home Defence Militia", "jun tribe")],
    "gendarmerie": [("Royal Gendarmerie", "mon"), ("{A} National Gendarmerie", "rep"), ("{A} Internal Troops", "left jun"),
                    ("{A} Civil Guard", "mon rep"), ("{A} Gendarmerie Corps", "any"), ("{A} Carabiniers", "mon rep"),
                    ("{A} Rural Guard", "any"), ("{A} National Constabulary", "rep fed"), ("Republican Guard of {C}", "rep"),
                    ("{A} Internal Security Troops", "left jun"), ("{A} Mounted Constabulary", "mon tribe"),
                    ("Imperial Gendarmerie of {C}", "imp")],
    "coast_guard": [("Royal Coast Guard", "mon"), ("{A} Coast Guard", "any"), ("{A} Border Maritime Guard", "left jun"),
                    ("{A} Coastal Defence Service", "any"), ("{A} Maritime Guard", "any"), ("{A} Revenue Cutter Service", "rep mon"),
                    ("{A} Coastwatch", "rep corp"), ("{A} Maritime Rescue and Guard Service", "rep fed")],
    "border_guard": [("Royal Border Guard", "mon"), ("{A} Border Guard", "any"), ("{A} Border Troops", "left jun"),
                     ("{A} Frontier Corps", "any"), ("{A} Frontier Guard", "any"), ("{A} Border Police", "rep fed corp"),
                     ("{A} Border Security Force", "rep"), ("{A} Frontier Gendarmerie", "mon rep"),
                     ("{A} Border Rangers", "tribe rep"), ("Imperial Frontier Guard of {C}", "imp")],
    "military_police": [("Royal Military Police", "mon"), ("{A} Military Police", "any"), ("{A} Provost Corps", "mon rep"),
                        ("{A} Military Gendarmerie", "rep jun"), ("Corps of Military Police of {C}", "any"),
                        ("{A} Military Police Command", "any"), ("{A} Provost Marshal's Service", "mon rep fed"),
                        ("{A} Military Law Directorate", "left")],
    "contractors": [("{N} Security Group", "any"), ("{N} Risk Services", "any"), ("{N} Defence Systems", "any"),
                    ("{N} Strategic Services", "any"), ("{N} Guard Company", "any"), ("{N} Protective Services", "any")],
    "planetary_defence": [("{A} Planetary Defence Force", "any"), ("{A} Planetary Guard", "any"), ("{A} Home Defence Force", "any"),
                          ("World Shield Command of {C}", "any"), ("{A} Surface Defence Forces", "any")],
    "orbital_fleet": [("{A} Orbital Fleet", "any"), ("{A} Space Navy", "any"), ("{A} Void Fleet", "any"), ("{A} Orbital Navy", "any"),
                      ("{A} Space Force", "rep fed"), ("{A} Stellar Fleet", "any"), ("Royal {A} Space Fleet", "mon imp")],
    "expeditionary": [("{A} Expeditionary Force", "any"), ("{A} Rapid Reaction Force", "rep fed"), ("{A} Overseas Legion", "any"),
                      ("{A} Intervention Force", "any"), ("{A} Overseas Army", "imp mon"), ("{A} Foreign Legion", "rep mon")],
    "drop_marines": [("Drop Marine Corps", "any"), ("{A} Orbital Assault Troops", "any"), ("{A} Orbital Drop Infantry", "any"),
                     ("{A} Descent Troops", "left jun"), ("{A} Planetfall Corps", "any")],
    "autonomous_command": [("Autonomous Systems Command", "any"), ("{A} Unmanned Forces Command", "any"),
                           ("{A} Machine Corps", "any"), ("{A} Robotic Forces Directorate", "left jun corp"),
                           ("{A} Drone Forces", "any")],
    "airship_corps": [("Royal Airship Corps", "mon"), ("{A} Airship Corps", "any"), ("{A} Aerial Fleet", "any"),
                      ("{A} Aerial Navy", "any"), ("{A} Sky Fleet", "any"), ("{A} Aeronautical Corps", "rep"),
                      ("{A} Balloon and Airship Service", "rep fed"), ("Imperial {A} Air Fleet", "imp")],
    "colonial_troops": [("Royal Colonial Army", "mon"), ("{A} Colonial Army", "any"), ("{A} Colonial Infantry", "any"),
                        ("{A} Overseas Troops", "any"), ("{A} Colonial Rifles", "any"), ("{A} Frontier Legion", "any"),
                        ("Imperial Colonial Army of {C}", "imp")],
    # pre-modern
    "royal_host": [("the Royal Host", "mon"), ("the Host of {C}", "any"), ("the Crown Host of {C}", "mon"), ("the Great Host of {C}", "any"),
                   ("the {A} Host", "any"), ("the Host of the Banner", "mon tribe"), ("the Holy Host of {C}", "theo"),
                   ("the Imperial Host", "imp"), ("the Feudal Host of {C}", "mon"), ("the {N}", "any")],
    "standing_army": [("the Royal Standing Army", "mon"), ("the Standing Army of {C}", "any"), ("the {A} Ordinance Companies", "mon"),
                      ("the Crown Regiments of {C}", "mon"), ("the {A} Regulars", "any"), ("the Household Army of {C}", "mon imp"),
                      ("the Paid Companies of {C}", "rep corp"), ("the New Army of {C}", "any"), ("the {N}", "any")],
    "levy": [("the {A} Levy", "any"), ("the General Levy of {C}", "any"), ("the Muster of {C}", "any"), ("the {A} Land Muster", "any"),
             ("the Shire Levies of {C}", "mon"), ("the Common Array of {C}", "mon rep"), ("the {N}", "any")],
    "retinues": [("the Retinues of the Great Houses", "any"), ("the Household Troops of the {A} Lords", "any"),
                 ("the Banners of the {A} Nobility", "mon"), ("the Lords' Companies of {C}", "any"), ("the Knights' Muster of {C}", "mon")],
    "war_bands": [("the War Bands of the {P}", "any"), ("the {P} Warriors", "any"), ("the Spear-Bands of {C}", "any"),
                  ("the Sworn Bands of {C}", "any"), ("the {N}", "any")],
    "civic_militia": [("the Civic Militia of {H}", "any"), ("the Trained Bands of {H}", "any"), ("the Watch and Ward of {H}", "any"),
                      ("the Burgher Guard of {H}", "any"), ("the City Companies of {H}", "any"), ("the Archers of {H}", "any")],
    "fleet": [("the Royal Fleet", "mon"), ("the Fleet of {C}", "any"), ("the {A} Galley Fleet", "any"), ("the {A} Sea Host", "any"),
              ("the {A} War Fleet", "any"), ("the Admiralty Fleet of {C}", "mon rep"), ("the Imperial Fleet", "imp"), ("the {N}", "any")],
    "guard": [("the Royal Guard", "mon"), ("the Guard of {C}", "any"), ("the Palace Guard of {Cap}", "any"), ("the {A} Household Guard", "mon imp"),
              ("the {E} Guard", "any"), ("the Companions of {C}", "mon tribe"), ("the Hall Guard of {Cap}", "any"), ("the {A} Spears", "any"),
              ("the {A} Lifeguard", "mon"), ("the Bodyguard of {C}", "any"), ("the {N} Guard", "any"), ("the Sworn Guard of {C}", "any"),
              ("the {A} Halberdiers", "mon rep"), ("the Imperial Guard", "imp"), ("the Temple Guard of {C}", "theo")],
    "order": [("the Order of the {N}", "any"), ("the Knights of {H}", "any"), ("the Order of the {E}", "any"),
              ("the Brotherhood of the {E}", "any"), ("the Knights of the {N}", "any"), ("the {N} Brethren", "any"),
              ("the Hospitallers of {H}", "theo mon"), ("the Sworn Knights of {R}", "any"), ("the Wardens of {H}", "any")],
    "free_company": [("the {N} Company", "any"), ("the Company of the {E}", "any"), ("the {E} Company", "any"),
                     ("the Free Company of {H}", "any"), ("the {N} Free Lances", "any")],
    "mages": [("the {N} Circle", "any"), ("the War Conclave of {C}", "any"), ("the Battlemages of {H}", "any"),
              ("the Order of the {N}", "any"), ("the {A} Arcane Cohort", "any"), ("the College of War-Magic of {C}", "any")],
    "spymaster": [("the Secret Chancery", "mon"), ("the Office of Whispers", "any"), ("the Spymaster's Office of {C}", "any"),
                  ("the Black Cabinet of {C}", "mon imp"), ("the Cabinet of Ciphers of {C}", "any"), ("the Silent Office of {C}", "any"),
                  ("the Privy Watch of {C}", "mon imp"), ("the Office of the Secret Seal", "mon"), ("the {A} Intelligencers", "any"),
                  ("the Lantern Office of {C}", "any"), ("the Eyes of {Cap}", "any"), ("the {N}", "any")],
    "inquisition": [("the Holy Inquisition", "any"), ("the Inquisition of {R}", "any"), ("the Holy Office of {C}", "any"),
                    ("the Tribunal of the Faith of {C}", "any"), ("the Office of the Pure Faith", "theo"), ("the {N}", "any")],
    "watchers": [("the Watchers of {C}", "any"), ("the {A} Wardens", "any"), ("the Wardens of the Wild", "any"), ("the {N}", "any"),
                 ("the {E} Watch", "any"), ("the Far Scouts of {C}", "any"), ("the {A} Lookouts", "any"), ("the Wasteland Rangers of {C}", "any"),
                 ("the Signal Towers of {C}", "any"), ("the {N} Scouts", "any")],
    "militia": [("the {A} Militias", "any"), ("the {A} Free Militias", "any"), ("the Town Defence Leagues of {C}", "any"),
                ("the {A} Volunteer Bands", "any"), ("the {N}", "any"), ("the {E} Militia", "any"), ("the Citizen Musters of {C}", "any"),
                ("the {H} Defence Leagues", "any"), ("the {A} Rifle Clubs", "any"), ("the Homestead Guard of {C}", "any")],
    "raiders": [("the {N} Riders", "any"), ("the {N} Reavers", "any"), ("the {E} Riders", "any"), ("the {A} Dust Riders", "any"),
                ("the {N} Pack", "any"), ("the {E} Pack", "any"), ("the Wheels of {C}", "any"), ("the {N} Road Gang", "any")],
    "remnant": [("the Old Army of {C}", "any"), ("the Last Army of {C}", "any"), ("the {A} Remnant", "any"),
                ("the Loyal Brigades of {C}", "any"), ("the Old Guard of {C}", "any"), ("the {E} Brigade", "any"),
                ("the Restored Legions of {C}", "any"), ("the {N}", "any")],
    "caravan_guard": [("the {N} Caravan Guard", "any"), ("the Road Wardens of {C}", "any"), ("the Convoy Guard of {H}", "any"),
                      ("the {N} Outriders", "any"), ("the {E} Convoys", "any"), ("the {A} Wagon Guard", "any"),
                      ("the Trade Road Riders of {C}", "any"), ("the {H} Escort Company", "any"), ("the Salt Road Guard of {C}", "any")],
    "commune_defence": [("the Commune Defence of {C}", "any"), ("the People's Defence Committees of {C}", "any"),
                        ("the Common Shield of {C}", "any"), ("the {H} Defence Brigades", "any"), ("the {E} Brigades", "any"),
                        ("the Assembly Guard of {C}", "any"), ("the {N}", "any")],
    "irregulars": [("the {N} Irregulars", "any"), ("the {N} Partisans", "any"), ("the {A} Free Rifles", "any"),
                   ("the {A} Hill Fighters", "any"), ("the {E} Bands", "any"), ("the Scrub Fighters of {C}", "any"),
                   ("the {N} Skirmishers", "any")],
}

# a world after the collapse: boats and scavenged guns rather than galleys and pages
POST_FORMS: dict[str, list[tuple[str, str]]] = {
    "fleet": [("the {A} Flotilla", "any"), ("the {N} Flotilla", "any"), ("the {A} Boat Fleet", "any"), ("the River and Coast Fleet of {C}", "any"),
              ("the {E} Boats", "any"), ("the {H} Harbour Guard", "any"), ("the {N}", "any")],
    "guard": [("the Guard of {C}", "any"), ("the {E} Guard", "any"), ("the Hall Guard of {Cap}", "any"), ("the {N} Guard", "any"),
              ("the Wall Guard of {Cap}", "any")],
}
POST_BANNED = ("Galley", "Pages'", "Royal", "Knights", "Hall of Arms", "Shipwrights'", "School of Arms")

# native names: the concept pairs a service may be called by ({E} is the country's emblem)
NATIVE_OPTIONS = {
    "royal_host": [["king", "host"], ["great", "host"], ["{E}", "host"], ["banner", "host"]],
    "levy": [["land", "host"], ["folk", "host"], ["field", "muster"], ["{E}", "muster"]],
    "retinues": [["lord", "sword"], ["house", "sword"], ["oath", "band"]], "war_bands": [["war", "band"], ["spear", "band"], ["{E}", "band"]],
    "standing_army": [["iron", "host"], ["paid", "host"], ["{E}", "host"], ["standing", "spear"]],
    "civic_militia": [["town", "shield"], ["burgher", "pike"], ["wall", "guard"]],
    "fleet": [["sea", "host"], ["oar", "host"], ["{E}", "keel"], ["wave", "host"]],
    "guard": [["shield", "hall"], ["{E}", "guard"], ["throne", "guard"], ["axe", "guard"]],
    "order": [["holy", "shield"], ["{E}", "oath"], ["sun", "sword"], ["star", "shield"]],
    "free_company": [["iron", "company"], ["{E}", "company"], ["red", "lance"], ["coin", "band"]],
    "mages": [["star", "circle"], ["storm", "circle"], ["{E}", "circle"], ["fire", "conclave"]],
    "colonial_troops": [["far", "host"], ["sea", "spear"], ["{E}", "rifle"]],
    "army": [["war", "host"], ["land", "host"], ["{E}", "host"], ["folk", "host"], ["shield", "host"], ["spear", "host"]],
    "navy": [["sea", "host"], ["wave", "host"], ["{E}", "keel"], ["sea", "shield"], ["war", "keel"]],
    "air_force": [["sky", "host"], ["wing", "host"], ["{E}", "wing"], ["cloud", "spear"], ["storm", "wing"]],
    "airship_corps": [["sky", "ship"], ["cloud", "keel"], ["{E}", "sail"]],
    "marines": [["sea", "spear"], ["wave", "blade"], ["{E}", "spear"], ["shore", "host"]],
    "special_forces": [["night", "blade"], ["{E}", "claw"], ["shadow", "spear"], ["silent", "knife"], ["{E}", "fang"]],
    "strategic_forces": [["thunder", "host"], ["fire", "spear"], ["{E}", "thunder"], ["sun", "hammer"]],
    "reserve": [["home", "guard"], ["land", "guard"], ["hearth", "shield"], ["{E}", "guard"]],
    "gendarmerie": [["law", "guard"], ["road", "guard"], ["order", "rider"], ["{E}", "watch"]],
    "coast_guard": [["coast", "watch"], ["shore", "guard"], ["tide", "watch"]],
    "contractors": [["coin", "sword"], ["hired", "shield"], ["gold", "spear"], ["{E}", "contract"]],
    "planetary_defence": [["world", "shield"], ["ground", "shield"], ["{E}", "wall"]],
    "orbital_fleet": [["star", "host"], ["void", "keel"], ["{E}", "star"]],
    "expeditionary": [["far", "spear"], ["wide", "host"], ["{E}", "road"]],
    "drop_marines": [["sky", "spear"], ["falling", "star"], ["{E}", "fall"]],
    "autonomous_command": [["iron", "mind"], ["thinking", "steel"], ["{E}", "engine"]],
    "militia": [["town", "shield"], ["free", "spear"], ["{E}", "band"]], "raiders": [["dust", "rider"], ["{E}", "rider"], ["red", "wheel"]],
    "remnant": [["old", "host"], ["last", "banner"], ["{E}", "remnant"]], "caravan_guard": [["road", "guard"], ["wheel", "shield"]],
    "commune_defence": [["folk", "shield"], ["common", "spear"]], "irregulars": [["wild", "band"], ["hill", "rifle"], ["{E}", "band"]],
    "spymaster": [["hidden", "ear"], ["quiet", "hand"], ["{E}", "whisper"]], "inquisition": [["holy", "eye"], ["pure", "flame"]],
    "foreign_intel": [["far", "eye"], ["long", "ear"], ["{E}", "eye"], ["outer", "watch"], ["far", "listener"]],
    "military_intel": [["war", "eye"], ["sword", "eye"], ["{E}", "scout"], ["field", "watch"]],
    "internal_security": [["home", "eye"], ["inner", "watch"], ["hearth", "eye"], ["{E}", "watch"]],
    "secret_police": [["night", "watch"], ["grey", "coat"], ["silent", "door"], ["{E}", "shadow"]],
    "border_guard": [["border", "watch"], ["edge", "guard"], ["march", "watch"], ["{E}", "wall"]],
    "military_police": [["law", "sword"], ["order", "staff"], ["{E}", "staff"]],
    "counterintel": [["mirror", "eye"], ["second", "eye"], ["{E}", "mirror"]],
    "watchers": [["far", "watch"], ["wild", "warden"], ["{E}", "watch"]],
}

# ------------------------------------------------------------------ agencies
AGENCIES = {"foreign_intel", "military_intel", "internal_security", "secret_police", "counterintel"}
BODIES = {
    "mon": ["Service", "Office", "Bureau", "Directorate", "Department"], "imp": ["Chancery", "Office", "Directorate", "Bureau"],
    "left": ["Directorate", "Committee", "Department", "Administration"], "jun": ["Directorate", "Department", "Command", "Bureau"],
    "corp": ["Division", "Office", "Department", "Bureau"], "theo": ["Office", "Congregation", "Bureau", "Directorate"],
    "rep": ["Service", "Agency", "Bureau", "Office", "Directorate", "Institute"], "fed": ["Service", "Agency", "Office", "Bureau"],
    "tribe": ["Office", "Service", "Bureau"], "mage": ["Office", "Bureau", "Chancery"],
}
DOMAINS = {
    "foreign_intel": ["Foreign Intelligence", "External Intelligence", "External Security", "Foreign Information",
                      "Strategic Intelligence", "Overseas Research", "Intelligence and Special Tasks", "External Affairs Research",
                      "General Intelligence", "Foreign Studies"],
    "military_intel": ["Military Intelligence", "Defence Intelligence", "Armed Forces Intelligence", "General Staff Intelligence",
                       "Military Information", "Operational Intelligence", "Military Security and Intelligence"],
    "internal_security": ["State Security", "National Security", "Internal Security", "Public Security",
                          "Constitutional Protection", "Domestic Intelligence", "General Security", "Homeland Security"],
    "secret_police": ["State Protection", "Political Security", "Public Order", "Protection of the State", "Special Investigations",
                      "Internal Affairs", "Political Investigations", "Order and Security"],
    "counterintel": ["Counter-Intelligence", "Counter-Espionage", "Security Inspection", "Military Counter-Intelligence",
                     "Protective Security"],
}
# how a country puts an agency's name together: (form, families)
AGENCY_FORMS = [
    ("{D} {B}", "any"), ("{B} of {D}", "any"), ("General {B} for {D}", "any"), ("{A} {D} {B}", "any"),
    ("Main {B} of {D}", "left jun"), ("Royal {D} {B}", "mon"), ("Imperial {B} of {D}", "imp"), ("Central {D} {B}", "rep fed corp"),
    ("Ministry of {D}", "left jun"), ("Committee for {D}", "left"), ("Holy {B} of {D}", "theo"), ("Federal {D} {B}", "fed"),
]
ORDINALS = ["First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh"]

# ------------------------------------------------------------------ emblems: a country's beast, colour or sign
EMBLEM_ANIMALS = {"wolf", "bear", "eagle", "lion", "owl", "raven", "fox", "falcon", "lynx", "tiger", "boar", "leopard", "viper",
                  "hawk", "shark", "crane", "elephant", "bison", "dragon", "griffin", "wyvern", "jaguar", "panther", "cobra",
                  "crocodile", "rhino", "aurochs", "stag", "horse", "ram", "heron", "swan", "badger", "wolverine", "scorpion"}
ARCHETYPE_EMBLEM = {"deer": "stag", "elk": "stag", "goat": "ram", "sheep": "ram", "big_cat": "lion", "hound": "wolf"}
TRAIT_EMBLEM = {"martial": ["spear", "sword"], "seafaring": ["wave", "anchor"], "pious": ["sun", "flame"], "highland": ["peak", "crag"],
                "nomadic": ["horse", "arrow"], "scholarly": ["lamp", "star"], "mercantile": ["coin", "scale"], "agrarian": ["sheaf", "plough"],
                "pastoral": ["ram", "horn"], "insular": ["tower", "rock"], "expansionist": ["banner", "crown"],
                "hierarchical": ["crown", "throne"], "egalitarian": ["oak", "torch"], "artisanal": ["hammer", "anvil"]}
EMBLEM_COLOURS = ["red", "black", "white", "gold", "grey", "silver", "blue", "green"]
# emblems that read well in an English unit name ("the Wolf Commandos", not "the Sheaf Commandos")
EMBLEM_HERALDIC = EMBLEM_ANIMALS | set(EMBLEM_COLOURS) | {"sun", "star", "flame", "crown", "spear", "sword", "hammer", "wave",
                                                         "anchor", "peak", "crag", "banner", "oak", "tower", "rock", "arrow",
                                                         "throne", "anvil", "torch"}

# ------------------------------------------------------------------ installations
BARRACKS_WORDS = {"modern": ["Barracks", "Garrison", "Cantonment", "Lines", "Military Station", "Camp"],
                  "premodern": ["Barracks", "Garrison", "Guardhouse", "Hall of Arms"]}
# native words a country may keep instead of English ones
TERM_CONCEPTS = {"barracks": [["war", "house"], ["soldier", "hall"], ["spear", "house"]],
                 "fort": [["stone", "watch"], ["wall", "hold"], ["guard", "tower"]],
                 "camp": [["war", "camp"], ["tent", "field"], ["host", "camp"]]}
BIOME_CONCEPT = {"tundra": "frost", "taiga": "pine", "cold_steppe": "steppe", "grassland": "meadow", "shrubland": "thorn",
                 "temperate_forest": "oak", "temperate_rainforest": "moss", "desert": "sand", "savanna": "grass",
                 "tropical_dry_forest": "palm", "tropical_rainforest": "vine", "wetland": "marsh", "alpine": "peak", "ice": "ice"}
DIR_WORD = {"north": "Northern", "south": "Southern", "east": "Eastern", "west": "Western", "centre": "Central"}

# (template, tag, era, weight); era: m modern (industrial and later), p pre-modern, a any
INST_FORMS: dict[str, list[tuple[str, str, str, float]]] = {
    "base": [
        ("{town} {BW}", "town", "a", 1.4), ("{Camp} {hero_f}", "hero", "m", 1.2), ("{Fort} {hero_f}", "hero", "m", 0.8),
        ("{hero_f} {BW}", "hero", "a", 1.0), ("{hero_s} {BW}", "hero", "m", 0.5), ("{ruler_s} {BW}", "ruler", "a", 1.0),
        ("{feature} {BW}", "feature", "a", 0.9), ("{Camp} {feature}", "feature", "m", 0.5), ("{BW} No. {n}", "num", "m", 1.0),
        ("Garrison Town {n}", "num", "m", 0.6), ("the {Dir} {BW}", "dir", "a", 0.5), ("{native:camp} {BW}", "native", "a", 0.9),
        ("{Fort} {native:hold}", "native", "a", 0.8), ("the Garrison of {town}", "town", "p", 1.0), ("the Citadel of {town}", "town", "p", 0.5),
        ("the {Royal}{BW} at {town}", "royal", "a", 0.6), ("{town} {Fort}", "town", "m", 0.3), ("{town} Military Town", "town", "m", 0.4),
        ("the {facing} Watch", "facing", "a", 0.6), ("{Camp} {native:field}", "native", "m", 0.5),
    ],
    "naval_base": [
        ("{town} Naval Base", "town", "m", 1.0), ("Naval Station {town}", "town", "m", 0.9), ("{town} Naval Station", "town", "m", 0.7),
        ("Fleet Base {Dir2}", "dir", "m", 0.6), ("{sea} Naval Base", "feature", "m", 0.6), ("{feature} Naval Base", "feature", "m", 0.4),
        ("Naval Base {hero_f}", "hero", "m", 0.7), ("{native:haven} Naval Station", "native", "m", 0.8),
        ("{Royal}Naval Base {town}", "royal", "m", 0.9), ("Naval Base No. {n}", "num", "m", 0.9), ("{town} Fleet Anchorage", "town", "m", 0.4),
        ("the Harbour of {town}", "town", "p", 1.0), ("the War Harbour at {town}", "town", "p", 0.8), ("the Galley Port of {town}", "town", "p", 0.7),
        ("the {town} Roads", "town", "p", 0.6), ("the {Royal}Harbour at {town}", "royal", "p", 0.7), ("the {native:haven}", "native", "p", 0.7),
        ("the {sea} Station", "feature", "a", 0.4), ("the {ruler_s} Basin", "ruler", "a", 0.5),
    ],
    "shipyard": [
        ("{town} Naval Yard", "town", "m", 1.0), ("{town} Navy Yard", "town", "m", 0.7), ("{town} Dockyard", "town", "a", 0.9),
        ("{Royal}Dockyard {town}", "royal", "m", 0.9), ("Shipyard No. {n}", "num", "m", 0.9), ("the {town} Shipworks", "town", "m", 0.7),
        ("the {native:yard} Yards", "native", "a", 0.8), ("the {hero_f} Yard", "hero", "m", 0.4), ("the {A} State Shipyard", "nation", "m", 0.6),
        ("the Dockyard at {town}", "town", "p", 1.0), ("the Arsenal of {town}", "town", "p", 0.8), ("the {Royal}Dockyard at {town}", "royal", "p", 1.0),
        ("the Shipwrights' Yard of {town}", "town", "p", 0.7), ("the {native:slip} Slips", "native", "p", 0.6),
    ],
    "arsenal": [
        ("the {town} Arsenal", "town", "a", 1.0), ("the State Arms Works at {town}", "nation", "m", 0.8), ("{town} Ordnance Factory", "town", "m", 0.8),
        ("Arms Plant No. {n}", "num", "m", 1.0), ("the {town} Gun Works", "town", "m", 0.7), ("the {A} Ordnance Works", "nation", "m", 0.7),
        ("the {native:forge} Works", "native", "a", 0.8), ("the {Royal}Ordnance Factory at {town}", "royal", "m", 0.8),
        ("the {town} Gun Foundry", "town", "m", 0.5), ("the {hero_f} Arms Works", "hero", "m", 0.3),
        ("the {town} Armoury", "town", "p", 1.0), ("the Armoury of {town}", "town", "p", 0.8), ("the {Royal}Armoury", "royal", "p", 0.7),
        ("the Forges of {town}", "town", "p", 0.7), ("the {native:forge}", "native", "p", 0.7),
    ],
    "academy": [
        ("the {A} Military Academy", "nation", "m", 1.0), ("the {Royal}Military College", "royal", "m", 1.0),
        ("the War College at {town}", "town", "m", 0.8), ("the {hero_s} Military Academy", "hero", "m", 1.0),
        ("the {A} Defence Academy", "nation", "m", 0.8), ("the National Defence University of {C}", "nation", "m", 0.6),
        ("the {town} Military School", "town", "m", 0.7), ("the Officers' School at {town}", "town", "m", 0.6),
        ("the {native:school} Academy", "native", "a", 0.8), ("the Academy of the {A} General Staff", "nation", "m", 0.5),
        ("the School of Arms of {town}", "town", "p", 1.0), ("the {native:school}", "native", "p", 0.8), ("the Pages' School at {town}", "town", "p", 0.5),
        ("the Hall of Arms at {town}", "town", "p", 0.7), ("the {Royal}Academy of Arms", "royal", "p", 0.9), ("the {ruler_s} Academy", "ruler", "a", 0.6),
    ],
    "airfield": [
        ("{town} Air Base", "town", "m", 1.0), ("{town} Air Station", "town", "m", 0.7), ("{hero_f} Field", "hero", "m", 1.0),
        ("{hero_f} Air Base", "hero", "m", 0.7), ("Air Base {n}", "num", "m", 1.0), ("{town} Airfield", "town", "m", 0.6),
        ("{feature} Air Base", "feature", "m", 0.6), ("{native:wing} Air Base", "native", "m", 0.8), ("Air Station {town}", "town", "m", 0.5),
        ("{Royal}Air Station {town}", "royal", "m", 0.8), ("the {Dir} Air Base", "dir", "m", 0.4),
    ],
    "airship_base": [
        ("{town} Airship Station", "town", "m", 1.0), ("{town} Aerodrome", "town", "m", 0.8), ("the {town} Mooring Masts", "town", "m", 0.7),
        ("{hero_f} Airship Field", "hero", "m", 0.8), ("the {native:mast} Masts", "native", "m", 0.8), ("the {town} Airship Sheds", "town", "m", 0.6),
        ("Airship Station No. {n}", "num", "m", 0.7), ("{Royal}Airship Station {town}", "royal", "m", 0.8),
    ],
    "training_ground": [
        ("the {native:field} Training Area", "native", "m", 1.0), ("{town} Range", "town", "m", 0.8), ("{feature} Range", "feature", "m", 0.9),
        ("the {feature} Training Area", "feature", "m", 0.6), ("{town} Proving Ground", "town", "m", 0.6),
        ("the {native:field} Exercise Area", "native", "m", 0.6), ("{Camp} {hero_f}", "hero", "m", 0.7), ("Range {n}", "num", "m", 0.8),
        ("the {town} Manoeuvre Area", "town", "m", 0.6), ("the {Dir} Training Ground", "dir", "m", 0.4),
        ("the Muster Field of {town}", "town", "p", 1.0), ("the {native:field} Field", "native", "p", 0.8), ("the Drill Field at {town}", "town", "p", 0.7),
    ],
    "depot": [
        ("the {town} Depot", "town", "a", 1.0), ("the Central Depot of {C}", "nation", "m", 0.6), ("{town} Supply Base", "town", "m", 0.7),
        ("{town} Logistics Base", "town", "m", 0.6), ("Depot No. {n}", "num", "m", 0.9), ("the {town} Ordnance Depot", "town", "m", 0.7),
        ("the {town} Stores", "town", "a", 0.5), ("the {native:store} Stores", "native", "a", 0.7), ("the {Royal}Stores at {town}", "royal", "a", 0.6),
        ("the {town} Magazine", "town", "p", 0.9), ("the Storehouses of {town}", "town", "p", 0.7),
    ],
    "coastal_battery": [
        ("the {town} Batteries", "town", "a", 1.0), ("the {town} Sea Fort", "town", "a", 0.8), ("Battery {hero_f}", "hero", "m", 0.9),
        ("the {native:gun} Battery", "native", "a", 0.8), ("{Fort} {native:cliff}", "native", "a", 0.6), ("the {sea} Batteries", "feature", "a", 0.6),
        ("Coastal Battery {n}", "num", "m", 0.8), ("the {town} Coastal Artillery Fort", "town", "m", 0.5), ("the {Royal}Battery at {town}", "royal", "a", 0.6),
    ],
    "strategic": [
        ("the {native:stone} Complex", "native", "m", 1.0), ("Site {Lt}-{n}", "num", "m", 0.9), ("Object {n}", "num", "m", 0.8),
        ("the {feature} Complex", "feature", "m", 0.8), ("{town} Launch Site", "town", "m", 0.6), ("the {native:stone} Facility", "native", "m", 0.7),
        ("{town} Special Weapons Site", "town", "m", 0.5),
    ],
    "stronghold": [
        ("the {native:hold}", "native", "a", 1.0), ("{native:hold} Hold", "native", "a", 0.7), ("the {town} Bastion", "town", "a", 0.8),
        ("{Fort} {native:wall}", "native", "a", 0.8), ("the Hold of {town}", "town", "a", 0.7), ("the {E} Hold", "emblem", "a", 0.7),
        ("{hero_f}'s Hold", "hero", "a", 0.5),
    ],
    "pass_fort": [
        ("{Fort} {native:gate}", "native", "a", 1.0), ("the {feature} Gate", "feature", "a", 1.0), ("the {native:watch} Watch", "native", "a", 0.7),
        ("the {facing} Gate", "facing", "a", 0.8), ("the {town} Pass Fort", "town", "a", 0.6), ("{Fort} {hero_f}", "hero", "a", 0.7),
        ("the Redoubt of {town}", "town", "a", 0.5), ("the {E} Gate", "emblem", "a", 0.5),
    ],
    "border_fort": [
        ("{Fort} {native:march}", "native", "a", 1.0), ("the {facing} Watch", "facing", "a", 0.9), ("{Fort} {hero_f}", "hero", "a", 0.8),
        ("the {town} Border Fort", "town", "a", 0.6), ("the {town} Blockhouse", "town", "m", 0.5), ("Frontier Post {n}", "num", "m", 0.7),
        ("the {Dir} March Castle", "dir", "p", 0.6), ("the {feature} Fort", "feature", "a", 0.6), ("the {ruler_s} Tower", "ruler", "p", 0.6),
    ],
    "castle": [
        ("{fam} Castle", "family", "a", 1.4), ("the Castle of {town}", "town", "a", 0.8), ("{fam} Keep", "family", "a", 0.9),
        ("the Keep of {town}", "town", "a", 0.6), ("{fam} Hall", "family", "a", 0.6), ("Castle {native:hold}", "native", "a", 0.7),
        ("the {native:tower} Tower", "native", "a", 0.5), ("{fam} Tower", "family", "a", 0.5),
    ],
    "orbital_command": [
        ("Orbital Command {town}", "town", "m", 1.0), ("{native:star} Station", "native", "m", 0.9), ("{hero_s} Orbital Station", "hero", "m", 0.8),
        ("Platform {native:star}", "native", "m", 0.7), ("High Guard {town}", "town", "m", 0.6), ("Orbital Station {n}", "num", "m", 0.7),
    ],
}
# sites in a world after the collapse
INST_POST: dict[str, list[tuple[str, str, str, float]]] = {
    "naval_base": [("the {town} Boat Pens", "town", "x", 1.0), ("the {native:haven} Moorings", "native", "x", 0.9),
                   ("the {town} Salvage Docks", "town", "x", 0.8), ("the Old Harbour of {town}", "town", "x", 0.7)],
    "arsenal": [("the {town} Scrapworks", "town", "x", 1.0), ("the {town} Salvage Yards", "town", "x", 0.8),
                ("the {native:forge} Gunworks", "native", "x", 0.8), ("the Old Factory at {town}", "town", "x", 0.7)],
    "border_fort": [("the {town} Checkpoint", "town", "x", 0.9), ("the {facing} Wall", "facing", "x", 0.7), ("the {town} Barricade", "town", "x", 0.6)],
    "stronghold": [("the {town} Compound", "town", "x", 0.9), ("the Old Bunker at {town}", "town", "x", 0.7), ("the {native:hold} Redoubt", "native", "x", 0.7)],
    "shipyard": [("the {town} Boatworks", "town", "x", 1.0), ("the {native:slip} Slipways", "native", "x", 0.7)],
}
INST_DEFAULT = [("{town} {Kind}", "town", "a", 1.0), ("the {native:hold} {Kind}", "native", "a", 0.6)]
# what each native head means, and the modifiers that suit it
NATIVE_HEADS = {"camp": "camp", "hold": "hold", "field": "field", "haven": "harbor", "yard": "yard", "slip": "slip", "forge": "forge",
                "school": "school", "wing": "wing", "mast": "mast", "store": "store", "gun": "gun", "cliff": "cliff", "stone": "stone",
                "wall": "wall", "gate": "gate", "watch": "watch", "march": "march", "tower": "tower", "star": "star"}
