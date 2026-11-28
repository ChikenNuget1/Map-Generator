// Shared labels for the bestiary and the botanical atlas.
import type { Species } from "../../types";

export const STATUS: Record<string, { label: string; short: string; tone: string; help: string }> = {
  LC: { label: "Least concern", short: "LC", tone: "good", help: "Widespread and plentiful." },
  NT: { label: "Near threatened", short: "NT", tone: "watch", help: "Declining, and close to qualifying as threatened." },
  VU: { label: "Vulnerable", short: "VU", tone: "warn", help: "Facing a high risk of disappearing from the wild." },
  EN: { label: "Endangered", short: "EN", tone: "serious", help: "Facing a very high risk of disappearing from the wild." },
  CR: { label: "Critically endangered", short: "CR", tone: "critical", help: "On the brink: only a few remain." },
  EX: { label: "Extinct", short: "EX", tone: "gone", help: "No living individuals remain." },
  UNC: { label: "Unconfirmed", short: "?", tone: "myth", help: "Reported by travellers, never confirmed by scholars." },
  DOM: { label: "Domesticated", short: "DOM", tone: "tame", help: "Bred and kept by people." },
  CULT: { label: "Cultivated", short: "CULT", tone: "tame", help: "Grown as a crop." },
  INTR: { label: "Introduced", short: "INTR", tone: "tame", help: "Brought from elsewhere by people." },
  FER: { label: "Feral", short: "FER", tone: "tame", help: "Descended from domestic animals gone wild." },
};
export const SCALE = ["LC", "NT", "VU", "EN", "CR", "EX"];

export const HABITAT: Record<string, string> = {
  polar: "Polar ice", tundra: "Tundra", boreal: "Boreal forest", steppe: "Steppe", grassland: "Grassland",
  scrub: "Dry scrub", temperate_forest: "Temperate forest", desert: "Desert", savanna: "Savanna",
  tropical_forest: "Tropical forest", wetland: "Wetland", alpine: "High mountains", coast: "Coasts",
  freshwater: "Rivers and lakes", marine_cold: "Cold seas", marine_temperate: "Temperate seas", marine_warm: "Warm seas",
};

export const CLASS_LABEL: Record<string, string> = {
  mammal: "Mammals", bird: "Birds", reptile: "Reptiles", amphibian: "Amphibians", fish: "Fish", insect: "Insects",
  arachnid: "Spiders and scorpions", crustacean: "Crustaceans", mollusc: "Molluscs", cnidarian: "Corals", worm: "Worms",
  dragon: "Dragons", beast: "Mythic beasts", serpent: "Serpents", spirit: "Spirits", hexapod: "Hexapods",
  aerostat: "Floaters", radiate: "Radiates", swimmer: "Swimmers",
  tree: "Trees", "giant tree": "Giant trees", shrub: "Shrubs", herb: "Herbs and flowers", grass: "Grasses",
  vine: "Vines", succulent: "Succulents", fern: "Ferns", moss: "Mosses and lichens", fungus: "Fungi", alga: "Seaweeds",
  aquatic: "Water plants",
};

export const USE_LABEL: Record<string, string> = {
  meat: "Meat", hide: "Hides", antler: "Antler", milk: "Milk", draught: "Draught work", horn: "Horn", riding: "Riding",
  wool: "Wool", bristles: "Bristles", hair: "Hair", ivory: "Ivory", fur: "Fur", castoreum: "Castoreum", fat: "Fat",
  guano: "Guano", pet: "Kept as pets", scales: "Scales", oil: "Oil", whalebone: "Whalebone", pest: "Pest",
  feathers: "Feathers", falconry: "Falconry", down: "Down", eggs: "Eggs", venom: "Venom", poison: "Poison",
  medicine: "Medicine", roe: "Roe", isinglass: "Isinglass", fins: "Fins", skin: "Skin", honey: "Honey", wax: "Wax",
  pollination: "Pollination", ornament: "Ornament", dye: "Dye", food: "Food", silk: "Silk", pearls: "Pearls",
  shell: "Shell", ink: "Ink", blood: "Blood", bone: "Bone", war: "War mounts", caravans: "Caravans",
  hunting: "Hunting", herding: "Herding", guarding: "Guarding", companionship: "Companionship", "pest control": "Pest control",
  lard: "Lard", leather: "Leather", gas: "Lifting gas",
  timber: "Timber", acorns: "Acorns (fodder)", tannin: "Tannin", cork: "Cork", nuts: "Nuts", fuel: "Fuel", resin: "Resin",
  tar: "Tar", "pine nuts": "Pine nuts", pitch: "Pitch", "boat-building": "Boat-building", bark: "Bark", sap: "Sap",
  "tool handles": "Tool handles", "spear shafts": "Spear shafts", basketry: "Basketry", charcoal: "Charcoal",
  syrup: "Syrup", instruments: "Instruments", incense: "Incense", temples: "Temple building", bows: "Bows",
  hedging: "Hedging", fruit: "Fruit", fibre: "Fibre", thatch: "Thatch", shade: "Shade", carving: "Carving",
  water: "Water", gum: "Gum", fodder: "Fodder", latex: "Latex", "silkworm fodder": "Silkworm fodder", cider: "Cider",
  perfume: "Perfume", beverage: "Drink", bedding: "Bedding", spice: "Spice", bitters: "Bitters", rosehips: "Rosehips",
  wine: "Wine", rope: "Rope", furniture: "Furniture", grain: "Grain", straw: "Straw", beer: "Beer", tuber: "Starchy roots",
  sugar: "Sugar", rum: "Rum", building: "Building", paper: "Paper", boats: "Boats", tinder: "Tinder", stuffing: "Stuffing",
  charms: "Charms", seeds: "Seeds", sweetener: "Sweetener", drink: "Drink", smoking: "Smoking", visions: "Visions",
  fertiliser: "Fertiliser", iodine: "Iodine", seasoning: "Seasoning", potions: "Potions", light: "Light",
  "arcane reagent": "Arcane reagent", wands: "Wands", glass: "Glass", "industrial compounds": "Industrial compounds",
};

export const DANGER = ["Harmless", "Can injure", "Dangerous", "Deadly"];
export const TOXIC = ["Not poisonous", "Mildly poisonous", "Poisonous", "Deadly poisonous"];

export const isFauna = (s: Species) => s.kingdom === "animal";

export function classIcon(s: Species): string {
  if (s.kind === "magic") return "flame";
  switch (s.cls) {
    case "bird": case "aerostat": return "feather";
    case "fish": case "swimmer": return "fish";
    case "reptile": case "serpent": case "amphibian": return "snake";
    case "insect": case "arachnid": case "hexapod": return "bug";
    case "mollusc": case "crustacean": case "cnidarian": case "radiate": return "shell";
    case "tree": case "giant tree": return "tree";
    case "herb": case "succulent": case "aquatic": return "flower";
    case "fungus": return "mushroom";
    case "grass": case "vine": case "fern": case "moss": case "alga": case "shrub": return "leaf";
    default: return "paw";
  }
}

export function runsToCells(runs: [number, number][] | null | undefined): number[] {
  const out: number[] = [];
  for (const [s, l] of runs || []) for (let i = 0; i < l; i++) out.push(s + i);
  return out;
}

export function fmtLength(m: number): string {
  if (m < 0.01) return `${(m * 1000).toFixed(0)} mm`;
  if (m < 1) return `${(m * 100).toFixed(m < 0.1 ? 1 : 0)} cm`;
  return `${m.toFixed(m < 10 ? 1 : 0)} m`;
}

export function fmtMass(kg: number): string {
  if (kg < 0.001) return `${(kg * 1000).toFixed(2)} g`;
  if (kg < 1) return `${(kg * 1000).toFixed(0)} g`;
  if (kg >= 1000) return `${(kg / 1000).toFixed(kg >= 10000 ? 0 : 1)} t`;
  return `${kg >= 100 ? Math.round(kg) : kg.toFixed(1)} kg`;
}

export function fmtLife(y: [number, number]): string {
  if (y[1] < 1) {
    const w = (v: number) => (v * 52 < 8 ? `${Math.max(1, Math.round(v * 52))} weeks` : `${Math.round(v * 12)} months`);
    return `${w(y[0])} – ${w(y[1])}`;
  }
  const r = (v: number) => (v >= 500 ? Math.round(v / 100) * 100 : v >= 100 ? Math.round(v / 10) * 10 : v);
  return `${r(y[0])}–${r(y[1])} years`;
}

export function fmtCount(n: number): string {
  if (n >= 1e9) return `${(n / 1e9).toFixed(1)} billion`;
  if (n >= 1e6) return `${(n / 1e6).toFixed(n >= 1e7 ? 0 : 1)} million`;
  if (n >= 1e4) return `${Math.round(n / 1000)} thousand`;
  return n.toLocaleString();
}
