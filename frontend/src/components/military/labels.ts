// Labels for the military: kinds of force and installation, equipment categories, doctrines, statuses, indicators.
import type { MilInstallation } from "../../types";

export const FORCE_KIND: Record<string, string> = {
  royal_host: "Royal host", levy: "Feudal levy", retinues: "Noble retinues", war_bands: "War bands", standing_army: "Standing army",
  civic_militia: "Civic militia", fleet: "Fleet", guard: "Guard", order: "Knightly order", free_company: "Mercenary company",
  mages: "Battle-mages", colonial_troops: "Colonial troops", army: "Army", navy: "Navy", air_force: "Air force",
  airship_corps: "Airship corps", marines: "Marines", special_forces: "Special forces", strategic_forces: "Strategic forces",
  reserve: "Reserve forces", gendarmerie: "Gendarmerie", coast_guard: "Coast guard", contractors: "Private military company",
  planetary_defence: "Planetary defence", orbital_fleet: "Orbital fleet", expeditionary: "Expeditionary force",
  drop_marines: "Drop marines", autonomous_command: "Autonomous systems", militia: "Regional militias", raiders: "Raider bands",
  remnant: "Remnant army", caravan_guard: "Caravan guards", commune_defence: "Commune defence", irregulars: "Irregulars",
  spymaster: "Spymaster's office", inquisition: "Inquisition", foreign_intel: "Foreign intelligence", military_intel: "Military intelligence",
  internal_security: "Internal security", secret_police: "Secret police", border_guard: "Border guard", military_police: "Military police",
  counterintel: "Counter-intelligence", watchers: "Watchers",
};
export const GROUP_LABEL: Record<string, string> = { service: "Armed service", agency: "Intelligence and security", order: "Military order",
  company: "Private force" };
export const INSTALLATION_KIND: Record<string, string> = {
  fortress: "Fortress", pass_fort: "Pass fortress", border_fort: "Border fort", castle: "Castle", naval_base: "Naval base",
  shipyard: "Naval shipyard", arsenal: "Arsenal", academy: "Military academy", airfield: "Air base", airship_base: "Airship station",
  training_ground: "Training ground", depot: "Supply depot", coastal_battery: "Coastal battery", strategic: "Strategic site",
  base: "Army base", orbital_command: "Orbital command", stronghold: "Stronghold",
};
export const INSTALLATION_GROUP: Record<string, "fort" | "naval" | "air" | "base"> = {
  fortress: "fort", pass_fort: "fort", border_fort: "fort", castle: "fort", stronghold: "fort", naval_base: "naval", shipyard: "naval",
  coastal_battery: "naval", airfield: "air", airship_base: "air", orbital_command: "air", arsenal: "base", academy: "base",
  training_ground: "base", depot: "base", strategic: "base", base: "base",
};
export const INSTALLATION_STATUS: Record<string, string> = { active: "Active", decommissioned: "Decommissioned", ruined: "Ruined",
  abandoned: "Abandoned" };
export const NOW_LABEL: Record<string, string> = { museum: "Museum", residence: "Family residence", mountain_school: "Mountain school",
  barracks: "Barracks" };
export const CATEGORY: Record<string, string> = {
  infantry_weapon: "Infantry weapons", armour: "Armour", cavalry: "Cavalry and mounts", siege: "Siege engines", artillery: "Artillery",
  armoured_vehicle: "Armoured vehicles", engineering: "Engineering", warship: "Warships", transport: "Transports", submarine: "Submarines",
  coastal_defence: "Coastal defences", aircraft: "Aircraft", helicopter: "Helicopters", airship: "Airships", drone: "Drones",
  air_defence: "Air defence", orbital_vessel: "Orbital vessels", station: "Space stations", planetary_defence: "Planetary defences",
  autonomous: "Autonomous systems", strategic: "Strategic weapons", enchanted_weapon: "Enchanted weapons", magic_armour: "Magical armour",
  war_beast: "War beasts", magic_artillery: "Magical artillery",
};
export const DOMAIN: Record<string, string> = { land: "Land", sea: "Sea", air: "Air", space: "Space", strategic: "Strategic" };
export const EQUIP_LABEL: Record<string, string> = {
  spear: "spear and shield", composite_bow: "composite bow", bronze_cuirass: "bronze cuirass", chariot: "war chariot",
  battering_ram: "siege ram", galley: "war galley", trireme: "trireme", sword: "arming sword", crossbow: "crossbow",
  polearm: "pike and halberd", mail: "mail hauberk", plate: "plate harness", warhorse: "warhorse", trebuchet: "trebuchet",
  cog: "war cog", carrack: "carrack", runeblade: "rune-forged blade", warded_plate: "warded plate", arcane_bombard: "arcane bombard",
  matchlock: "matchlock musket", flintlock: "flintlock musket", cuirass: "cavalry cuirass", dragoon_horse: "cavalry horse",
  field_gun: "field gun", siege_mortar: "siege mortar", galleon: "galleon", ship_of_the_line: "ship of the line", frigate_sail: "frigate",
  coastal_gun: "coastal gun", breechloader: "breech-loading rifle", bolt_rifle: "bolt-action rifle", machine_gun: "machine gun",
  rifled_gun: "rifled field gun", howitzer: "quick-firing howitzer", armoured_train: "armoured train", pontoon_train: "pontoon train",
  ironclad: "ironclad", battleship: "steel battleship", cruiser: "protected cruiser", torpedo_boat: "torpedo boat",
  submarine_early: "submarine", rigid_airship: "rigid airship", war_airship: "war airship", steam_walker: "steam walker",
  landship: "armoured landship", assault_rifle: "assault rifle", body_armour: "body armour", apc: "armoured personnel carrier",
  mbt: "main battle tank", ifv: "infantry fighting vehicle", sp_howitzer: "self-propelled howitzer", rocket_artillery: "rocket artillery",
  engineer_vehicle: "engineering vehicle", attack_helicopter: "attack helicopter", fighter: "fighter jet", strike_aircraft: "strike aircraft",
  transport_aircraft: "transport aircraft", recon_drone: "reconnaissance drone", combat_drone: "armed drone", air_defence: "air-defence system",
  patrol_boat: "patrol boat", frigate: "frigate", destroyer: "destroyer", attack_submarine: "attack submarine", carrier: "aircraft carrier",
  amphibious_ship: "amphibious assault ship", coastal_missile: "coastal missile battery", ballistic_missile: "ballistic missile",
  gauss_rifle: "gauss rifle", exo_armour: "exo-armour", grav_tank: "grav tank", drone_swarm: "drone swarm", dropship: "dropship",
  autonomous_frame: "autonomous combat frame", orbital_corvette: "orbital corvette", orbital_cruiser: "orbital cruiser",
  defence_station: "orbital defence station", planetary_battery: "planetary defence battery", maritime_cutter: "patrol cutter",
  salvaged_rifle: "salvaged rifle", scrap_armour: "scrap plate", technical: "armed truck", tube_mortar: "tube mortar", river_boat: "armed river boat",
};
export const DESIGN_STATUS: Record<string, string> = { "in service": "In service", "in production": "In production",
  "being replaced": "Being replaced", "in reserve": "In reserve", retired: "Retired", prototype: "Prototype", salvaged: "Salvaged", lost: "Lost" };
export const DOCTRINE: Record<string, string> = {
  territorial_defence: "Territorial defence", expeditionary: "Expeditionary", naval_supremacy: "Naval supremacy", mechanised: "Mechanised",
  shock_cavalry: "Shock cavalry", attrition: "Attrition", professional: "Professional", asymmetric: "Asymmetric", deterrence: "Deterrence",
  contract: "Contract warfare", armed_neutrality: "Armed neutrality", siegecraft: "Siegecraft",
};
export const MODEL: Record<string, string> = { centralised: "Centralised", feudal: "Feudal", federated: "Federal", contracted: "Contracted" };
export const RECRUITMENT: Record<string, string> = {
  levy: "Feudal levy", host: "Warrior host", retainers: "Retainers and levies", mercenary: "Mercenaries", militia: "Militia",
  conscription: "Conscription", universal: "Universal service", volunteer: "Volunteers", mixed: "Volunteers and conscripts",
  selective: "Selective service", corporate: "Contracted staff", professional: "Professional",
};
export const INDICATOR: [string, string][] = [
  ["size", "Size"], ["land", "Land forces"], ["naval", "Navy"], ["air", "Air power"], ["space", "Space"], ["logistics", "Logistics"],
  ["technology", "Technology"], ["readiness", "Readiness"], ["training", "Training & experience"], ["industry", "Industrial staying power"],
  ["mobilisation", "Mobilisation"],
];
export const PROGRAMME_STATUS: Record<string, string> = { completed: "Delivered", "under way": "Under way", delayed: "Delayed",
  embargoed: "Embargoed" };
export const CHRONICLE_GROUP: Record<string, string> = {
  force_founded: "forces", reform: "forces", equipment: "industry", programme: "industry", programme_delayed: "industry",
  embargo: "industry", arms_industry: "industry", arms_firm: "industry", nationalised: "industry", privatised: "industry",
  installation_built: "bases", installation_captured: "bases", installation_sacked: "bases", installation_destroyed: "bases",
  mutiny: "unrest", coup: "unrest", purge: "unrest", scandal: "unrest", demobilised: "aftermath", veterans_movement: "aftermath",
  commemoration: "aftermath", association: "aftermath", intel_failure: "intelligence", covert_op: "intelligence",
  spy_scandal: "intelligence", crackdown: "intelligence",
};
export const CHRONICLE_GROUPS: [string, string][] = [["all", "Everything"], ["forces", "Forces & reforms"], ["industry", "Equipment & industry"],
  ["bases", "Bases"], ["unrest", "Mutinies, coups & scandals"], ["intelligence", "Intelligence"], ["aftermath", "Veterans & memory"]];
export const ATTITUDE: Record<string, string> = { revered: "Revered", respected: "Respected", indifferent: "Indifferent",
  mistrusted: "Mistrusted", feared: "Feared" };
export const REPUTATION: Record<string, string> = { feared: "Feared", respected: "Respected", discredited: "Discredited", obscure: "Obscure" };
export const SEVERITY: Record<string, string> = { error: "Error", warning: "Warning", note: "Note" };

/** Whether an installation existed (and stood) in a given year. */
export function installationAt(i: MilInstallation, year: number, present: number): boolean {
  if (i.built > year) return false;
  if (year >= present) return i.status !== "ruined";
  const gone = i.history.find((h) => h.kind === "destroyed" || h.kind === "abandoned");
  return !gone || gone.year > year;
}

export function fmtCount(n: number): string {
  if (n >= 1e6) return `${(n / 1e6).toFixed(1)} m`;
  if (n >= 1e4) return `${Math.round(n / 1000)}k`;
  return Math.round(n).toLocaleString();
}
