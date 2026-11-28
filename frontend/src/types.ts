// Shapes of the payload served by GET /api/worlds/{id}. Text fields may contain
// entity tokens such as [[country:3]] or [[settlement:12|adj]].

export type Kind =
  | "country" | "settlement" | "figure" | "dynasty" | "event" | "landmark"
  | "culture" | "religion" | "feature" | "province" | "faction";

export interface Ref { kind: string; id: number; role?: string }
export interface Selection { kind: Kind | "world"; id: number }

export interface Flag { layout: string; colours: string[]; emblem: string; emblem_colour?: string }

export interface CountryStats {
  cells: number; area_km2: number; population: number; urban_population: number; rural_population: number;
  settlements: number[]; capital: number; government: string; government_since: number;
  head_of_state: number; head_of_state_age: number; head_since: number; dynasty: number; state_religion: number;
  biomes: [number, number][]; coastal_cells: number; landlocked: boolean;
  land_neighbors: number[]; sea_neighbors: number[];
  cultures: [number, number][]; religions: [number, number][];
  production: Record<string, number>; features: Record<string, number[]>; density: number;
  exports: string[]; imports: string[]; industries: string[]; ports: number[];
  partners: { country: number; imports?: string[]; exports?: string[] }[];
  military: {
    personnel: number; navy: string | null; naval_ports: number; composition: string[]; fortifications: number[];
    recent_wars: number[]; record: Record<string, number>; at_war: boolean; strength_index: number;
  };
  stability: number; stability_label: string; gdp: number; gdp_per_capita: number;
  provinces?: number[]; factions?: number[]; output_history?: [number, number][];
}

export interface Country {
  id: number; culture: number; founded: number; origin: string; origin_event: number; parent: number;
  ended: number | null; end_event: number; successor: number;
  governments: [string, number, number][]; capitals: [number, number, number][];
  rulers: [number, number, number | null, string][]; religions: [number, number, number][];
  claims: { settlement: number; since: number; event: number }[];
  colour: string; flag: Flag;
  name: string; adjective: string; formal_name: string; endonym: string; currency: string;
  text: Record<string, string>; stats: CountryStats | null; notes?: string;
}

export interface SettlementStats {
  tier: string; resources?: string[]; port?: boolean; capital_of?: number; hinterland_cells?: number;
  owners_count?: number; growth_100y?: number | null; trade_routes?: number; roles?: string[]; industries?: string[];
}

export interface Settlement {
  id: number; cell: number; x: number; y: number; site_score: number; factors: string[]; founded: number;
  founder_culture: number; founder_polity: number; founder_figure: number; founding_event: number;
  founding_reason: string; culture: number; religion: number; population: number;
  pop_history: [number, number][]; owners: [number, number, number][]; ruined: number | null;
  ruin_event: number; ruin_reason: string; landmarks: number[];
  name: string; etymology?: { culture: number; concepts: string[]; glosses?: string[]; words?: string[]; new_of?: number };
  text: Record<string, string>; stats: SettlementStats; notes?: string;
}

export interface Figure {
  id: number; born: number; died: number | null; gender: string; culture: number; polity: number; dynasty: number;
  parent: number; roles: string[]; deeds: Record<string, number>; death_cause: string;
  name: string; short: string; given: string; family: string; regnal: number | null; epithet: string;
  text: Record<string, string>; notes?: string;
}

export interface Dynasty {
  id: number; culture: number; polity: number; founder: number; founded: number; origin_event: number;
  name: string; display: string; notes?: string;
}

export interface WorldEvent {
  id: number; type: string; year: number; end_year: number | null; participants: Ref[];
  location: Ref | null; causes: number[]; consequences: Record<string, any>[]; parent: number;
  children: number[]; importance: number; data: Record<string, any>; title: string; summary: string;
  name?: string; notes?: string;
}

export interface Landmark {
  id: number; type: string; settlement: number; built: number; builder_polity: number; builder_figure: number;
  cause_event: number; event: number; status: string; status_event: number; status_year: number | null;
  architect?: number; name: string; notes?: string;
}

export interface Culture {
  id: number; hearth: number; landmass: number; inspirations: [string, number][]; traits: string[];
  architecture: string[]; materials: string[]; traditions: { type: string; text: string; concepts?: string[] }[];
  staples: string[]; religion: number; proto: number; name: string; adjective: string; traditionNames?: string[];
  parent?: number; founded?: number | null; origin_event?: number;
  traditions_native?: string[];
  language?: { name: string; family: number; words: Record<string, string>; sound_changes: string[]; head_first: boolean; parent?: number };
  text: Record<string, string>; notes?: string;
}

export interface Religion {
  id: number; kind: string; structure: string; cultures: number[]; deities: { name: string; domain: string; rank: string }[];
  sacred_features: number[]; practices: string[]; founded: number | null; founder: number; holy_city: number;
  parent: number; founding_event: number; name: string; text: Record<string, string>; notes?: string;
}

export interface Feature {
  id: number; kind: string; label_cell: number; data: Record<string, any>; size: number; cells?: number[];
  spine?: number[]; name: string; root?: string; named_by?: number; text: Record<string, string>; notes?: string;
}

export interface Relation {
  a: number; b: number; score: number; stance: string; land_border: boolean; summary: string;
  reasons: { factor: string; weight: number; events?: number[]; [k: string]: any }[];
}

export interface Tension { type: string; severity: number; countries: number[]; text: string; [k: string]: any }

export interface River { cells: number[]; outlet: number; outletKind: string; flux: number; feature: number; fluxes: number[] }
export interface Road {
  from: number; to: number; class: string; cells: number[];
  built?: number; builder?: number; history?: [number, string][]; name?: string;
}
export interface SeaLane { from: number; to: number; cells: number[] }
export interface TradeRoute {
  id: number; exporter: number; importer: number; from: number; to: number; goods: string[]; via: number[];
  segments: { kind: string; cells: number[] }[]; countries: number[];
}

export interface MapData {
  width: number; height: number; spacing: number; vertices: number[]; points: number[]; polygons: number[][];
  edges: number[]; elevation: number[]; water: number[]; biome: number[]; temperature: number[];
  precipitation: number[]; landmass: number[]; territory: number[]; catchment: number[]; fertility: number[];
  waterFeature: number[]; province?: number[]; rivers: River[]; riverThreshold: number; roads: Road[]; seaLanes: SeaLane[];
  tradeRoutes: TradeRoute[]; resources: Record<string, string[]>;
}

export interface Era { key: string; label: string; start: number; end: number; tech: string }

export interface Province {
  id: number; country: number; seat: number; settlements: number[]; cells: number; area_km2: number;
  population: number; urban_population: number; cultures: [number, number][]; religions: [number, number][];
  frontier: boolean; capital_province: boolean; former_country: number; annexed_event: number;
  annexed_year: number | null; term: string; label_cell: number; name: string; short?: string;
  text: Record<string, string>; notes?: string;
}

export interface Faction {
  id: number; country: number; kind: string; influence: number; agenda: Record<string, any>[];
  founded: number | null; founded_event: number; leader: number; base: Record<string, number>;
  name: string; text: Record<string, string>; notes?: string;
}

export interface PriceHistory {
  years: number[]; series: Record<string, number[]>;
  shocks: { year: number; good: string; change: number; event: number }[];
}

export interface WorldPayload {
  id: string; name: string; config: Record<string, any>; generator: string; presentYear: number; calendar: string;
  eras: Era[]; world: Record<string, any>; setting: { key: string; label: string; tiers: string[] };
  timings: Record<string, number>; map: MapData;
  biomes: { id: number; key: string; name: string; color: string }[];
  resourceTypes: Record<string, { label: string; category: string; value: number; industry: string }>;
  governments: Record<string, { label: string; title: [string, string]; succession: string }>;
  tech: Record<string, any>;
  entities: {
    countries: Country[]; settlements: Settlement[]; figures: Figure[]; dynasties: Dynasty[]; events: WorldEvent[];
    landmarks: Landmark[]; cultures: Culture[]; religions: Religion[]; features: Feature[];
    provinces?: Province[]; factions?: Faction[];
  };
  priceHistory?: PriceHistory;
  relations: Relation[];
  disputes: { claimant: number; holder: number; settlements: number[]; since: number; events: number[] }[];
  tensions: Tension[];
  alliances: { a: number; b: number; since: number; event: number; against?: number }[];
  pacts: { a: number; b: number; since: number; event: number }[];
  industrial: Record<string, [number, number]>;
  overrides: Record<string, Record<string, string>>;
}

export interface Meta {
  version: string;
  parameters: Parameter[];
  defaults: Record<string, any>;
  inspiration_groups: Record<string, string[]>;
  settings: Record<string, { label: string; description: string; years: number }>;
  regenerable: Record<string, string>;
  llm: { available: boolean; provider: string; model: string | null };
}

export interface Parameter {
  key: string; label: string; type: "select" | "multiselect" | "range" | "int"; group: string; help?: string;
  min?: number; max?: number; step?: number;
  options?: { value: string; label: string; help?: string; group?: string }[];
}

export interface WorldListItem {
  id: string; name: string; seed: number; setting: string; created: number; updated: number;
  summary: { countries?: number; settlements?: number; population?: number; present_year?: number; era?: string; calendar?: string };
}
