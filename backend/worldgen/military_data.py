"""Tables for the military stage: forces by era, the equipment catalogue, doctrines, installations, agencies, honours.

Everything here is vocabulary and proportion. Which country gets what is decided in ``military.py`` from the world.
"""
from __future__ import annotations

PREMODERN = {"ancient", "medieval", "early_modern", "post_collapse"}
FEUDAL_GOVS = {"feudal_monarchy", "principality", "chiefdom", "tribal_confederation", "warlord_state"}
FEDERAL_GOVS = {"federal_republic", "tribal_confederation"}
CONTRACT_GOVS = {"merchant_republic", "corporate_state", "city_state"}
AUTHORITARIAN = {"absolute_monarchy", "empire", "one_party_state", "military_junta", "warlord_state", "theocracy", "magocracy"}

# who the armed forces answer to, by form of government
AUTHORITY = {
    "chiefdom": "the chief and the elders", "tribal_confederation": "the council of chiefs", "city_state": "the town council",
    "feudal_monarchy": "the crown, through its vassals", "principality": "the prince", "empire": "the emperor",
    "absolute_monarchy": "the crown alone", "constitutional_monarchy": "parliament, in the crown's name",
    "theocracy": "the high priesthood", "merchant_republic": "the great council of merchants", "oligarchy": "the ruling council",
    "republic": "the elected government", "federal_republic": "the federal government and the member states",
    "one_party_state": "the party", "military_junta": "the junta of officers", "magocracy": "the conclave of mages",
    "colonial_administration": "the colonial governor", "technocracy": "the directorate", "corporate_state": "the board of the combine",
    "warlord_state": "the warlord", "commune": "the assembly of the commune", "remnant_republic": "the steward and the restored senate",
}

# ------------------------------------------------------------------ forces by era
# kind: (label, group, service share key, needs)  needs: port | air | rich | colonies | deterrence | fantasy | steampunk | feudal ...
FORCE_KINDS = {
    # pre-modern
    "royal_host": ("royal host", "service", "army"), "levy": ("feudal levies", "service", "levy"),
    "retinues": ("noble retinues", "service", "levy"), "war_bands": ("war bands", "service", "army"),
    "standing_army": ("standing army", "service", "army"), "civic_militia": ("civic militia", "service", "levy"),
    "fleet": ("fleet", "service", "navy"), "guard": ("guard", "service", "guard"),
    "order": ("knightly order", "order", "order"), "free_company": ("free company", "company", "mercenary"),
    "mages": ("circle of battle-mages", "service", "special"), "colonial_troops": ("colonial troops", "service", "army"),
    # industrial and modern
    "army": ("army", "service", "army"), "navy": ("navy", "service", "navy"), "air_force": ("air force", "service", "air"),
    "airship_corps": ("airship corps", "service", "air"), "marines": ("marine corps", "service", "marines"),
    "special_forces": ("special forces", "service", "special"), "strategic_forces": ("strategic forces", "service", "strategic"),
    "reserve": ("reserve forces", "service", "reserve"), "gendarmerie": ("gendarmerie", "service", "guard"),
    "coast_guard": ("coast guard", "service", "navy"), "contractors": ("private military company", "company", "mercenary"),
    # science fiction
    "planetary_defence": ("planetary defence force", "service", "army"), "orbital_fleet": ("orbital fleet", "service", "space"),
    "expeditionary": ("expeditionary force", "service", "marines"), "drop_marines": ("drop marines", "service", "marines"),
    "autonomous_command": ("autonomous systems command", "service", "special"),
    # after the collapse
    "militia": ("regional militias", "service", "levy"), "raiders": ("raider bands", "service", "army"),
    "remnant": ("remnant army", "service", "army"), "caravan_guard": ("caravan guards", "company", "mercenary"),
    "commune_defence": ("commune defence", "service", "levy"), "irregulars": ("irregulars", "service", "levy"),
    # intelligence and security
    "spymaster": ("spymaster's office", "agency", None), "inquisition": ("inquisition", "agency", None),
    "foreign_intel": ("foreign intelligence service", "agency", None), "military_intel": ("military intelligence", "agency", None),
    "internal_security": ("internal security service", "agency", None), "secret_police": ("secret police", "agency", None),
    "border_guard": ("border guard", "agency", None), "military_police": ("military police", "agency", None),
    "counterintel": ("counter-intelligence bureau", "agency", None), "watchers": ("watchers", "agency", None),
}

# ranks of the person at the head of each kind of force, by period
LEADER_TITLE = {
    "premodern": {"royal_host": "Marshal", "standing_army": "Captain-General", "war_bands": "War Leader", "levy": "Marshal of the Levy",
                  "retinues": "Constable", "civic_militia": "Captain of the Militia", "fleet": "Admiral", "guard": "Captain of the Guard",
                  "order": "Grand Master", "free_company": "Captain", "mages": "Battle-Archmage", "colonial_troops": "Captain-General",
                  "spymaster": "Spymaster", "inquisition": "Grand Inquisitor", "militia": "Militia Chief", "raiders": "Raid Chief",
                  "remnant": "Commander", "caravan_guard": "Guard Captain", "commune_defence": "Defence Speaker",
                  "irregulars": "Chief", "watchers": "First Watcher"},
    "modern": {"army": "Chief of the Army", "navy": "Chief of the Navy", "air_force": "Chief of the Air Staff",
               "airship_corps": "Commodore of the Airship Corps", "marines": "Commandant", "special_forces": "Commander",
               "strategic_forces": "Commander", "reserve": "Commander of the Reserve", "gendarmerie": "Inspector-General",
               "coast_guard": "Commandant", "contractors": "Chief Executive", "planetary_defence": "Commander",
               "orbital_fleet": "Fleet Admiral", "expeditionary": "Commander", "drop_marines": "Commandant",
               "autonomous_command": "Director", "foreign_intel": "Director", "military_intel": "Director",
               "internal_security": "Director", "secret_police": "Chief", "border_guard": "Commander",
               "military_police": "Provost Marshal", "counterintel": "Director", "army_standing": "Chief of the General Staff"},
}

MANDATE = {
    "spymaster": "gathers word of foreign courts and watches the great lords at home",
    "inquisition": "roots out heresy and forbidden arts within the realm",
    "foreign_intel": "collects intelligence abroad and runs agents in rival capitals",
    "military_intel": "studies foreign armies and supports commanders in the field",
    "internal_security": "guards the state against subversion, terrorism and foreign agents at home",
    "secret_police": "watches the population and silences opponents of the regime",
    "border_guard": "polices the frontiers and the crossing points",
    "military_police": "keeps discipline within the armed forces",
    "counterintel": "hunts foreign agents inside the state and the forces",
    "watchers": "keeps watch on the roads and the ruins for raiders and rivals",
}

RECRUITMENT_LABEL = {
    "levy": "feudal levy: vassals bring their tenants when summoned", "host": "every free fighter answers the call",
    "retainers": "a small professional core of retainers, with levies in war",
    "mercenary": "contracts with mercenary companies, paid from the treasury", "militia": "citizen militia service",
    "conscription": "conscription of young men", "universal": "universal conscription of men and women",
    "volunteer": "an all-volunteer professional force", "mixed": "volunteers with a conscripted reserve",
    "selective": "selective service by lot", "corporate": "contracted security staff",
}

# share of active strength by service (before doctrine adjustments)
SERVICE_SPLIT = {
    "ancient": {"army": 0.9, "navy": 0.1}, "medieval": {"army": 0.9, "navy": 0.1},
    "early_modern": {"army": 0.82, "navy": 0.18}, "industrial": {"army": 0.78, "navy": 0.2, "air": 0.02},
    "modern": {"army": 0.56, "navy": 0.22, "air": 0.2, "special": 0.015},
    "future": {"army": 0.5, "space": 0.28, "navy": 0.06, "marines": 0.1, "special": 0.06},
    "post_collapse": {"army": 0.94, "navy": 0.06},
}
OFFICER_SHARE = {"ancient": 0.05, "medieval": 0.06, "early_modern": 0.07, "industrial": 0.08, "modern": 0.12, "future": 0.14,
                 "post_collapse": 0.06}
SERVICE_TERM = {"conscription": 1.5, "universal": 1.0, "selective": 1.5, "mixed": 1.0, "militia": 0.3, "levy": 0.2, "host": 0.2}
WAR_SURVIVAL = {"ancient": 0.75, "medieval": 0.78, "early_modern": 0.82, "industrial": 0.86, "modern": 0.95, "future": 0.97,
                "post_collapse": 0.8}
VETERAN_DECAY = {"ancient": 0.05, "medieval": 0.045, "early_modern": 0.04, "industrial": 0.03, "modern": 0.018, "future": 0.012,
                 "post_collapse": 0.04}

# ------------------------------------------------------------------ equipment catalogue
# key: (label, category, domain, tech, generation, good, service, per_1000, unit_cost, upkeep, flags)
#   per_1000: units per 1000 personnel of the service (0 = issued to every soldier)
#   unit_cost: in years of one soldier's pay;  upkeep: 1 (light) .. 4 (very heavy);  flags: setting tags / requirements
EQUIPMENT = {
    # ancient
    "spear": ("spear and shield", "infantry_weapon", "land", "ancient", 1, "arms", "army", 0, 0.08, 1, ()),
    "composite_bow": ("composite bow", "infantry_weapon", "land", "ancient", 2, "arms", "army", 250, 0.2, 1, ()),
    "bronze_cuirass": ("bronze cuirass", "armour", "land", "ancient", 1, "arms", "army", 300, 0.4, 1, ()),
    "chariot": ("war chariot", "cavalry", "land", "ancient", 1, "arms", "army", 12, 3.0, 3, ("horses",)),
    "battering_ram": ("siege ram and towers", "siege", "land", "ancient", 2, "arms", "army", 0.8, 6.0, 2, ()),
    "galley": ("war galley", "warship", "sea", "ancient", 1, "ships", "navy", 6, 12.0, 3, ()),
    "trireme": ("trireme", "warship", "sea", "ancient", 2, "ships", "navy", 5, 18.0, 3, ()),
    # medieval
    "sword": ("arming sword", "infantry_weapon", "land", "medieval", 1, "arms", "army", 0, 0.15, 1, ()),
    "crossbow": ("crossbow", "infantry_weapon", "land", "medieval", 2, "arms", "army", 220, 0.3, 1, ()),
    "polearm": ("pike and halberd", "infantry_weapon", "land", "medieval", 2, "arms", "army", 0, 0.12, 1, ()),
    "mail": ("mail hauberk", "armour", "land", "medieval", 1, "arms", "army", 350, 0.8, 1, ()),
    "plate": ("plate harness", "armour", "land", "medieval", 2, "arms", "army", 90, 3.0, 2, ()),
    "warhorse": ("warhorse", "cavalry", "land", "medieval", 1, "arms", "army", 70, 2.5, 3, ("horses",)),
    "trebuchet": ("trebuchet", "siege", "land", "medieval", 2, "arms", "army", 0.6, 8.0, 2, ()),
    "cog": ("war cog", "warship", "sea", "medieval", 1, "ships", "navy", 6, 15.0, 3, ()),
    "carrack": ("carrack", "warship", "sea", "medieval", 2, "ships", "navy", 4, 28.0, 3, ()),
    "runeblade": ("rune-forged blade", "enchanted_weapon", "land", "medieval", 1, "enchanted", "army", 6, 12.0, 2, ("fantasy",)),
    "warded_plate": ("warded plate", "magic_armour", "land", "medieval", 2, "enchanted", "army", 4, 25.0, 3, ("fantasy",)),
    "arcane_bombard": ("arcane bombard", "magic_artillery", "land", "medieval", 2, "enchanted", "army", 0.4, 60.0, 4, ("fantasy",)),
    # early modern
    "matchlock": ("matchlock musket", "infantry_weapon", "land", "early_modern", 1, "arms", "army", 0, 0.4, 1, ()),
    "flintlock": ("flintlock musket and bayonet", "infantry_weapon", "land", "early_modern", 2, "arms", "army", 0, 0.5, 1, ()),
    "cuirass": ("cavalry cuirass", "armour", "land", "early_modern", 1, "arms", "army", 60, 1.2, 1, ()),
    "dragoon_horse": ("cavalry horse", "cavalry", "land", "early_modern", 1, "arms", "army", 90, 2.0, 3, ("horses",)),
    "field_gun": ("field gun", "artillery", "land", "early_modern", 1, "arms", "army", 3, 10.0, 2, ()),
    "siege_mortar": ("siege mortar", "artillery", "land", "early_modern", 2, "arms", "army", 0.8, 14.0, 2, ()),
    "galleon": ("galleon", "warship", "sea", "early_modern", 1, "ships", "navy", 3, 60.0, 3, ()),
    "ship_of_the_line": ("ship of the line", "warship", "sea", "early_modern", 2, "ships", "navy", 1.6, 140.0, 4, ()),
    "frigate_sail": ("frigate", "warship", "sea", "early_modern", 2, "ships", "navy", 3, 70.0, 3, ()),
    "coastal_gun": ("coastal gun", "coastal_defence", "sea", "early_modern", 1, "arms", "navy", 6, 12.0, 2, ()),
    # industrial
    "breechloader": ("breech-loading rifle", "infantry_weapon", "land", "industrial", 1, "arms", "army", 0, 0.6, 1, ()),
    "bolt_rifle": ("bolt-action magazine rifle", "infantry_weapon", "land", "industrial", 2, "arms", "army", 0, 0.7, 1, ()),
    "machine_gun": ("machine gun", "infantry_weapon", "land", "industrial", 2, "arms", "army", 12, 3.0, 2, ()),
    "rifled_gun": ("rifled field gun", "artillery", "land", "industrial", 1, "arms", "army", 4, 18.0, 2, ()),
    "howitzer": ("quick-firing howitzer", "artillery", "land", "industrial", 2, "machinery", "army", 3, 30.0, 2, ()),
    "armoured_train": ("armoured train", "armoured_vehicle", "land", "industrial", 2, "machinery", "army", 0.05, 400.0, 4, ()),
    "pontoon_train": ("pontoon bridging train", "engineering", "land", "industrial", 1, "machinery", "army", 0.3, 40.0, 2, ()),
    "ironclad": ("ironclad", "warship", "sea", "industrial", 1, "ships", "navy", 1.2, 500.0, 4, ()),
    "battleship": ("steel battleship", "warship", "sea", "industrial", 2, "ships", "navy", 0.4, 2400.0, 4, ()),
    "cruiser": ("protected cruiser", "warship", "sea", "industrial", 2, "ships", "navy", 1.0, 900.0, 3, ()),
    "torpedo_boat": ("torpedo boat", "warship", "sea", "industrial", 2, "ships", "navy", 4, 90.0, 2, ()),
    "submarine_early": ("submarine", "submarine", "sea", "industrial", 3, "machinery", "navy", 1.0, 300.0, 3, ()),
    "rigid_airship": ("rigid airship", "airship", "air", "industrial", 1, "machinery", "air", 6, 600.0, 4, ("steampunk",)),
    "war_airship": ("armoured war airship", "airship", "air", "industrial", 2, "machinery", "air", 3, 1500.0, 4, ("steampunk",)),
    "steam_walker": ("steam walker", "armoured_vehicle", "land", "industrial", 2, "machinery", "army", 1.0, 120.0, 4, ("steampunk",)),
    "landship": ("armoured landship", "armoured_vehicle", "land", "industrial", 3, "machinery", "army", 0.5, 300.0, 4, ("steampunk",)),
    # modern
    "assault_rifle": ("assault rifle", "infantry_weapon", "land", "modern", 1, "arms", "army", 0, 1.0, 1, ()),
    "body_armour": ("body armour", "armour", "land", "modern", 2, "arms", "army", 0, 0.8, 1, ()),
    "apc": ("armoured personnel carrier", "armoured_vehicle", "land", "modern", 1, "vehicles", "army", 9, 25.0, 2, ()),
    "mbt": ("main battle tank", "armoured_vehicle", "land", "modern", 1, "vehicles", "army", 5, 90.0, 3, ()),
    "ifv": ("infantry fighting vehicle", "armoured_vehicle", "land", "modern", 2, "vehicles", "army", 7, 60.0, 3, ()),
    "sp_howitzer": ("self-propelled howitzer", "artillery", "land", "modern", 1, "vehicles", "army", 2, 70.0, 3, ()),
    "rocket_artillery": ("rocket artillery", "artillery", "land", "modern", 2, "vehicles", "army", 1, 80.0, 3, ()),
    "engineer_vehicle": ("armoured engineering vehicle", "engineering", "land", "modern", 1, "vehicles", "army", 0.8, 50.0, 2, ()),
    "attack_helicopter": ("attack helicopter", "helicopter", "air", "modern", 2, "electronics", "army", 0.8, 300.0, 4, ()),
    "fighter": ("fighter jet", "aircraft", "air", "modern", 1, "electronics", "air", 3, 900.0, 4, ()),
    "strike_aircraft": ("strike aircraft", "aircraft", "air", "modern", 2, "electronics", "air", 1.5, 1100.0, 4, ()),
    "transport_aircraft": ("transport aircraft", "aircraft", "air", "modern", 1, "vehicles", "air", 1.0, 700.0, 3, ()),
    "recon_drone": ("reconnaissance drone", "drone", "air", "modern", 2, "electronics", "air", 4, 30.0, 2, ()),
    "combat_drone": ("armed drone", "drone", "air", "modern", 3, "electronics", "air", 2, 120.0, 2, ()),
    "air_defence": ("air-defence system", "air_defence", "land", "modern", 2, "electronics", "air", 0.6, 400.0, 3, ()),
    "patrol_boat": ("patrol boat", "warship", "sea", "modern", 1, "ships", "navy", 2, 60.0, 2, ()),
    "frigate": ("frigate", "warship", "sea", "modern", 1, "ships", "navy", 0.25, 4000.0, 3, ()),
    "destroyer": ("destroyer", "warship", "sea", "modern", 2, "ships", "navy", 0.12, 9000.0, 4, ("blue_water",)),
    "attack_submarine": ("attack submarine", "submarine", "sea", "modern", 2, "ships", "navy", 0.12, 7000.0, 4, ("blue_water",)),
    "carrier": ("aircraft carrier", "warship", "sea", "modern", 3, "ships", "navy", 0.02, 60000.0, 4, ("blue_water", "great_power")),
    "amphibious_ship": ("amphibious assault ship", "transport", "sea", "modern", 2, "ships", "navy", 0.05, 12000.0, 3, ("expeditionary",)),
    "coastal_missile": ("coastal missile battery", "coastal_defence", "land", "modern", 2, "electronics", "navy", 0.5, 350.0, 2, ()),
    "ballistic_missile": ("ballistic missile", "strategic", "land", "modern", 2, "electronics", "strategic", 20, 1500.0, 4, ("deterrence",)),
    # science fiction
    "gauss_rifle": ("gauss rifle", "infantry_weapon", "land", "future", 1, "arms", "army", 0, 2.0, 1, ()),
    "exo_armour": ("powered exo-armour", "armour", "land", "future", 2, "machinery", "army", 0, 6.0, 2, ()),
    "grav_tank": ("grav tank", "armoured_vehicle", "land", "future", 1, "vehicles", "army", 4, 220.0, 3, ()),
    "drone_swarm": ("drone swarm", "drone", "air", "future", 1, "electronics", "army", 3, 150.0, 2, ()),
    "dropship": ("dropship", "transport", "air", "future", 1, "vehicles", "marines", 2, 900.0, 3, ()),
    "autonomous_frame": ("autonomous combat frame", "autonomous", "land", "future", 2, "electronics", "special", 30, 180.0, 3, ()),
    "orbital_corvette": ("orbital corvette", "orbital_vessel", "space", "future", 1, "ships", "space", 0.8, 12000.0, 4, ()),
    "orbital_cruiser": ("orbital cruiser", "orbital_vessel", "space", "future", 2, "ships", "space", 0.15, 60000.0, 4, ("great_power",)),
    "defence_station": ("orbital defence station", "station", "space", "future", 2, "machinery", "space", 0.04, 90000.0, 4, ()),
    "planetary_battery": ("planetary defence battery", "planetary_defence", "land", "future", 1, "electronics", "army", 0.4, 2000.0, 3, ()),
    "maritime_cutter": ("maritime patrol cutter", "warship", "sea", "future", 1, "ships", "navy", 1.5, 800.0, 2, ()),
    # after the collapse
    "salvaged_rifle": ("salvaged rifle", "infantry_weapon", "land", "post_collapse", 1, "arms", "army", 0, 0.5, 2, ()),
    "scrap_armour": ("scrap plate", "armour", "land", "post_collapse", 1, "arms", "army", 250, 0.3, 1, ()),
    "technical": ("armed truck", "armoured_vehicle", "land", "post_collapse", 1, "arms", "army", 10, 4.0, 3, ()),
    "tube_mortar": ("tube mortar", "artillery", "land", "post_collapse", 2, "arms", "army", 3, 2.0, 1, ()),
    "river_boat": ("armed river boat", "warship", "sea", "post_collapse", 1, "arms", "navy", 6, 6.0, 2, ()),
}
# equipment of the fallen old world kept running after the collapse
RELICS = ("mbt", "apc", "attack_helicopter", "patrol_boat", "sp_howitzer")
EQUIPMENT_CATEGORY_LABEL = {
    "infantry_weapon": "Infantry weapons", "armour": "Armour", "cavalry": "Cavalry and mounts", "siege": "Siege engines",
    "artillery": "Artillery", "armoured_vehicle": "Armoured vehicles", "engineering": "Engineering equipment",
    "warship": "Warships", "transport": "Transports", "submarine": "Submarines", "coastal_defence": "Coastal defences",
    "aircraft": "Aircraft", "helicopter": "Helicopters", "airship": "Airships", "drone": "Drones", "air_defence": "Air defence",
    "orbital_vessel": "Orbital vessels", "station": "Space stations", "planetary_defence": "Planetary defences",
    "autonomous": "Autonomous systems", "strategic": "Strategic weapons", "enchanted_weapon": "Enchanted weapons",
    "magic_armour": "Magical armour", "war_beast": "War beasts", "magic_artillery": "Magical artillery",
}
DOMAIN_OF = {"infantry_weapon": "land", "armour": "land", "cavalry": "land", "siege": "land", "artillery": "land",
             "armoured_vehicle": "land", "engineering": "land", "warship": "sea", "transport": "sea", "submarine": "sea",
             "coastal_defence": "sea", "aircraft": "air", "helicopter": "air", "airship": "air", "drone": "air",
             "air_defence": "air", "orbital_vessel": "space", "station": "space", "planetary_defence": "space",
             "autonomous": "land", "strategic": "strategic", "enchanted_weapon": "land", "magic_armour": "land",
             "war_beast": "land", "magic_artillery": "land"}
UPKEEP_LABEL = {1: "light", 2: "moderate", 3: "heavy", 4: "very heavy"}
# animals that can be trained for war (wildlife likeness -> how they serve); fantasy beasts only where magic is real
WAR_BEASTS = {"elephant": ("war elephants", False), "mammoth": ("war mammoths", False), "rhino": ("armoured rhinos", True),
              "camel": ("camel cavalry", False), "bear": ("war bears", True), "wolf": ("war wolves", True),
              "dragon": ("war dragons", True), "wyvern": ("wyvern riders", True), "griffin": ("griffin riders", True),
              "giant lizard": ("war lizards", True), "aurochs": ("war aurochs", True)}

# the manufacturing good each kind of firm can supply
FIRM_GOODS = {"shipbuilding": ("ships",), "manufacturing": ("arms", "machinery", "vehicles", "electronics"),
              "metalworking": ("arms", "machinery"), "heavy industry": ("arms", "machinery", "vehicles"),
              "technology": ("electronics",), "engineering": ("machinery", "vehicles"), "armourers": ("arms",),
              "shipwrights": ("ships",), "smiths": ("arms",), "enchanters": ("enchanted",)}
DESIGNERS_PER_ITEM = 4

# ------------------------------------------------------------------ doctrines
DOCTRINES = {
    "territorial_defence": ("Defensive territorial warfare",
                            "Hold the homeland: fortified lines, local forces and an enemy bled at every river and pass.",
                            "an army built around fixed defences and local brigades",
                            "little ability to fight beyond its own borders"),
    "expeditionary": ("Expeditionary warfare", "Project force far from home, to hold distant possessions and protect interests abroad.",
                      "transports, marines and forces kept ready to embark",
                      "expensive to sustain, and the homeland is thinly held while the forces are away"),
    "naval_supremacy": ("Naval supremacy", "Command of the sea: the fleet keeps the trade lanes open and the enemy off the coast.",
                        "the navy takes the largest share of money and the best recruits",
                        "a small army that cannot hold against a strong land power"),
    "mechanised": ("Mechanised warfare", "Decision through speed and armour: massed vehicles, guns and aircraft working together.",
                   "armoured and motorised formations, and a heavy demand for fuel and spare parts",
                   "depends on fuel, factories and roads; it stalls in mountains, forests and marsh"),
    "shock_cavalry": ("Shock cavalry", "Battles are won by the charge: mounted warriors break the enemy line.",
                      "horse-breeding estates and a warrior class trained from childhood",
                      "helpless before walls, and costly to raise again once the horses are lost"),
    "attrition": ("Attrition warfare", "Outlast the enemy: numbers, depth and the patience to trade space for time.",
                  "a mass army of conscripts and deep reserves of men and material",
                  "heavy casualties, and slow to strike first"),
    "professional": ("Professional military doctrine", "A small, well-paid and well-trained force rather than a mass army.",
                     "long-service volunteers, high spending per soldier, careful training",
                     "few reserves: losses are hard to replace in a long war"),
    "asymmetric": ("Asymmetric warfare", "Never fight the stronger enemy on its terms: ambush, raids and the people's war.",
                   "light units, local militias and caches in the hills and forests",
                   "cannot take or hold ground against a modern army; the land itself pays the price"),
    "deterrence": ("Strategic deterrence", "Make any attack too costly to contemplate.",
                   "strategic forces kept apart, guarded and ready at all times",
                   "ruinously expensive, and useless in the small wars that actually happen"),
    "contract": ("Contract warfare", "Hire the army: mercenary companies paid from the treasury fight the wars.",
                 "a war chest, contracts with captains of companies, and a small civic militia",
                 "loyal only while paid; companies desert or change sides when the money runs out"),
    "armed_neutrality": ("Armed neutrality", "Threaten no one, and make the country too costly to invade.",
                         "a small standing force, militia reserves and well-kept defences",
                         "allies are few, and the forces have little experience of war"),
    "siegecraft": ("Fortification and siegecraft", "Wars are won and lost at walls: build strong ones, and break the enemy's.",
                   "masons and engineers, siege trains and garrisons in every important town",
                   "slow campaigns; field armies are small and fragile"),
}
DOCTRINE_TECH = {
    "shock_cavalry": {"ancient", "medieval", "early_modern"}, "siegecraft": {"ancient", "medieval", "early_modern"},
    "contract": {"ancient", "medieval", "early_modern", "post_collapse"},
    "mechanised": {"industrial", "modern", "future"}, "deterrence": {"modern", "future"},
}

# ------------------------------------------------------------------ installations
# kind: (label, icon, premodern label)
INSTALLATION_KINDS = {
    "fortress": ("Fortress", "castle"), "pass_fort": ("Pass fortress", "castle"), "border_fort": ("Border fort", "castle"),
    "castle": ("Castle", "castle"), "naval_base": ("Naval base", "anchor"), "shipyard": ("Naval shipyard", "anchor"),
    "arsenal": ("Arsenal", "factory"), "academy": ("Military academy", "school"), "airfield": ("Air base", "plane"),
    "airship_base": ("Airship station", "plane"), "training_ground": ("Training ground", "flag"), "depot": ("Supply depot", "box"),
    "coastal_battery": ("Coastal battery", "castle"), "strategic": ("Strategic site", "target"), "base": ("Army base", "flag"),
    "border_post": ("Border post", "flag"), "orbital_command": ("Orbital command", "rocket"), "headquarters": ("Headquarters", "flag"),
    "commandery": ("Commandery", "castle"), "stronghold": ("Stronghold", "castle"),
}
INSTALLATION_PREMODERN = {"naval_base": "Naval harbour", "shipyard": "Royal dockyard", "arsenal": "Armoury",
                          "academy": "School of arms", "base": "Barracks", "depot": "Granary and magazine",
                          "training_ground": "Muster field", "headquarters": "Hall of war"}

# ------------------------------------------------------------------ honours and culture
DECORATION_KIND = {
    "valour": ("the highest award for valour", ("valour", "star")), "merit": ("an order of merit", ("honour", "crown")),
    "campaign": ("a campaign medal", ("war", "iron")), "wound": ("for wounds received in battle", ("blood", "heart")),
    "service": ("for long and faithful service", ("faith", "years")),
}
TRADITION_BY_TRAIT = {
    "martial": "Young officers still settle disputes of honour with a formal bout before their regiment.",
    "seafaring": "New sailors cross the bar of their home port at dawn and pour a cup of wine into the sea.",
    "pious": "Every regiment's colours are blessed by a priest before they are carried in the field.",
    "hierarchical": "Precedence between regiments follows the year each was raised, and is jealously kept.",
    "egalitarian": "Officers and soldiers eat at the same table on the anniversary of the army's founding.",
    "nomadic": "Riders swear their oath on horseback, and a fallen soldier's horse is led riderless in the funeral column.",
    "highland": "Mountain units march to the sound of horns and carry a stone from their home valley.",
    "scholarly": "Officers must pass written examinations in history and mathematics before each promotion.",
    "insular": "The forces keep old customs of dress and speech that outsiders find impenetrable.",
    "expansionist": "Each regiment carries the names of the lands it has conquered on its standard.",
    "mercantile": "Pay day is a ceremony: the paymaster counts out the wages in front of the whole company.",
    "pastoral": "Each unit keeps a mascot animal from the herds of its home province.",
    "agrarian": "Units help bring in the harvest of the districts where they are garrisoned.",
    "artisanal": "Every regiment keeps its own armourers and its own pattern of insignia.",
}
SONG_CONCEPTS = [["march", "dawn"], ["iron", "song"], ["banner", "wind"], ["home", "road"], ["blood", "river"], ["glory", "field"],
                 ["drum", "hill"], ["sword", "night"]]
BENEFITS = {
    "ancient": "Veterans are given land on the frontier in return for service in war.",
    "medieval": "Old soldiers may claim a place at the almshouses of the crown, and lords grant land to the men who served them well.",
    "early_modern": "A veterans' hospital in the capital houses the invalids of the old wars; pensions are small and irregular.",
    "industrial": "Pensions are paid to the wounded and to widows, and veterans are favoured for posts in the railways and the post.",
    "modern": "Veterans receive pensions, health care and help with education and housing.",
    "future": "Veterans are guaranteed medical rehabilitation, retraining and a lifetime stipend.",
    "post_collapse": "Those who fought for the settlement eat first when food is short.",
}


def tech_group(tech: str) -> str:
    return "premodern" if tech in PREMODERN else "modern"


def officer_posts(tech: str, ports: bool, setting: str) -> int:
    """How many senior officers a state of this kind needs (the society stage makes sure enough people exist)."""
    n = 3                                   # head of the forces, a second commander, a chief of intelligence
    if ports:
        n += 1
    if tech in ("modern", "future") or (tech == "industrial" and setting == "steampunk"):
        n += 1
    if tech in ("industrial", "modern", "future"):
        n += 1                               # commandant of the academy
    return n


OFFICER_POOL = {"officer", "general", "captain", "knight", "lord", "noble", "landholder", "landowner", "veteran"}
