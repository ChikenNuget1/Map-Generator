// Shapes of the payload served by GET /api/worlds/{id}. Text fields may contain
// entity tokens such as [[country:3]] or [[settlement:12|adj]].

export type Kind =
  | "country" | "settlement" | "figure" | "dynasty" | "event" | "landmark"
  | "culture" | "religion" | "feature" | "province" | "faction" | "species" | "person" | "family"
  | "force" | "installation" | "equipment" | "firm";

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
  provinces?: number[]; factions?: number[]; output_history?: [number, number][]; map_colour?: string;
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
  market?: string;
}

export interface Settlement {
  id: number; cell: number; x: number; y: number; site_score: number; factors: string[]; founded: number;
  founder_culture: number; founder_polity: number; founder_figure: number; founding_event: number;
  founding_reason: string; culture: number; religion: number; population: number;
  pop_history: [number, number][]; owners: [number, number, number][]; ruined: number | null;
  ruin_event: number; ruin_reason: string; landmarks: number[];
  name: string; etymology?: { culture: number; concepts: string[]; glosses?: string[]; words?: string[]; new_of?: number };
  text: Record<string, string>; stats: SettlementStats; notes?: string;
  city?: { type: string; layout: string; districts: number; places: number; trend: string };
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
  parent?: number; founded?: number | null; origin_event?: number; secondary?: number;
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

export type SectorKey = "agriculture" | "extraction" | "manufacturing" | "trade" | "services" | "military";

export interface EconomyGoodPosition {
  supply: number; demand: number; exports: number; imports: number; price: number; shortage: number; unsold: number;
}

export interface CountryEconomy {
  workforce: number;
  sectors: Record<SectorKey, { workers: number; value: number }>;
  goods: Record<string, EconomyGoodPosition>;
  trade: { exports: number; imports: number; balance: number; openness: number;
    partners: { country: number; exports: number; imports: number }[] };
  price_level: number; inflation: number;
  currency: { regime: string; rate: number; peg: number | null; debasements: number[] };
  budget: { revenue: Record<string, number>; spending: Record<string, number>; balance: number; tax_take: number;
    debt: number; debt_ratio: number; interest_rate: number; rating: string; defaults: number[]; debt_events: number[] };
  living: { real_income: number; daily_wage: number; gini: number; poverty: number; index: number };
  growth: number | null; shortages: string[]; gluts: string[];
  issues: { type: string; severity: number; text: string; good?: string; country?: number; reason?: string }[];
}

export interface EconomyGood {
  label: string; category: string; base: number; price: number; supply: number; demand: number; traded: number;
  producers: [number, number][]; cheapest: number; dearest: number; price_range: [number, number];
}

export interface Firm {
  id: number; kind: string; sector: SectorKey; industry: string; country: number; hq: number; founded: number;
  founder: number; event: number; turnover: number; name: string; good?: string;
}

export interface Economy {
  reference: number; sectors: SectorKey[]; sector_labels: Record<SectorKey, string>;
  goods: Record<string, EconomyGood>; countries: Record<string, CountryEconomy>;
  flows: { exporter: number; importer: number; value: number; goods: Record<string, number>; route: boolean }[];
  markets: { settlement: number; country: number; tier: string; score: number; goods: string[]; routes: number; port: boolean }[];
  firms: Firm[];
  world: { gdp: number; trade: number; openness: number; sectors: Record<SectorKey, number>; workforce: number; regime: string };
}

export type Runs = [number, number][];

export interface Species {
  id: number; archetype: string; kingdom: "animal" | "plant" | "fungus"; cls: string; kin: string; role: string;
  kind: "wild" | "magic" | "alien" | "domestic" | "cultivated" | "introduced" | "feral";
  habitats: string[]; landmass: number; range: Runs; current: Runs | null; danger: number; tags: string[];
  island: boolean; uses: string[]; status: string; trend?: string; threats?: string[]; population?: number;
  abundance?: [number, number][]; extinct?: { year: number; cause: string; use?: string; country?: number; settlement?: number; event?: number };
  protected_in?: number[]; countries: [number, number][]; elevation?: [number, number]; biomes: [number, number][];
  size?: { class: string; length: [number, number]; mass: [number, number] }; height?: [number, number];
  lifespan?: [number, number]; social?: string; activity?: string; diet?: string; looks: string[];
  form?: string; flowers?: string; season?: string; fruit?: string; leaf?: string; toxic?: number; magic?: string; mutation?: string;
  domestication?: { culture: number; year: number | null; cultures: number[]; landfall: number };
  ancestor?: number; descendants?: number[]; sacred?: { religion: number; deity: number }[]; national_of?: number[];
  named_places?: number[]; described?: { figure: number; event: number; year: number }; incursions?: number[];
  famines?: number[]; plagues?: number[]; introduced?: { landmass: number; year: number; settlement: number }[];
  trade?: { good: string; label: string; price: number | null; producers: number[] };
  name: string; name_culture?: number; etymology?: { culture: number; words: string[]; glosses: string[] };
  likeness?: string | null; scientific: string; native: [number, string][]; breeds?: string[];
  text: { summary?: string; lore?: string }; notes?: string;
}

export interface Wildlife { species: Species[]; national: Record<string, { animal?: number; plant?: number }> }

export interface NewsItem {
  id: number; country: number; category: "official" | "local" | "international" | "economic" | "cultural" | "rumour" | "unverified";
  days: number; headline: string; body: string; source: string; refs: [string, number][]; importance: number;
  reliability: string; topic?: string; truth?: "true" | "false" | "exaggerated" | "unknown"; note?: string;
}
export interface NewsOutlet { id: number; country: number; kind: string; settlement: number; native: string | null; gloss: string | null; label: string }

// ------------------------------------------------------------ people and families
export type SocialClass = "elite" | "clergy" | "merchant" | "artisan" | "worker" | "peasant";
export interface LifeEvent { year: number; kind: string; event?: number; side?: string; killed?: boolean; age?: number; figure?: number }
export interface Person {
  id: number; figure: number; family: number; sex: "m" | "f"; born: number; died: number | null; death: string;
  father: number; mother: number; spouses: [number, number, number][]; cls: SocialClass; occupation: string;
  home: number; birthplace: number; culture: number; religion: number; country: number;
  moves: [number, number, number, string, number, number][]; ties: [string, number, number, number][];
  life: LifeEvent[]; title: string; notable: string; issue: number; main_line: boolean; faction: number;
  ancestor?: boolean; name: string; given: string; family_name?: string; text?: { bio?: string }; notes?: string;
}
export interface ChronicleEntry {
  year: number; kind: string; event?: number; person?: number; family?: number; side?: string; won?: boolean;
  killed?: boolean; dead?: number[]; from?: number; to?: number; country?: number; landmark?: number; spouse?: number;
  type?: string; figure?: number; firm?: number; outcome?: string; survived?: boolean;
}
export interface Family {
  id: number; kind: "royal" | "noble" | "political" | "merchant" | "industrial" | "gentry" | "common";
  dynasty: number; culture: number; religion: number; country: number; seat: number; founded: number; founder: number;
  origin: { type?: string; event?: number; figure?: number; firm?: number; family?: number; person?: number };
  members: number[]; head: number; status: string; ended: number | null; living: number;
  rivals: { family: number; reason: string; event: number; since: number }[];
  marriages: { family: number; year: number; event: number; a: number; b: number }[];
  claims: { country: number; basis: string; event: number; since: number; claimant: number; faction?: number; holder?: number }[];
  holdings: number[]; firm: number; faction: number; chronicle: ChronicleEntry[];
  name: string; display: string; etymology: { culture?: number; words?: string[]; glosses?: string[]; figure?: number; seat?: number } | null;
  text?: { summary?: string; chronicle?: string[] }; notes?: string;
}
export interface Migration {
  id: number; kind: string; from_settlement: number; to_settlement: number; from_country: number; to_country: number;
  culture: number; religion: number; people: number; year: number; end_year: number; event: number;
  status: "historic" | "ongoing"; family?: number; from_province?: number;
}
export interface Community { id: number; settlement: number; culture: number; religion: number; share: number; since: number; migrations: number[] }
export interface CountryDemographics {
  classes: [SocialClass, number][]; class_labels: Record<SocialClass, string>;
  occupations: [string, number, SocialClass][]; literacy: number; literacy_by_class: Record<SocialClass, number>;
  ethnic: [number, number][]; religions: [number, number][]; urban_share: number;
  immigrants_60y: number; emigrants_60y: number; net_migration: number;
  pyramid: [string, number, number][]; median_age: number; under_15: number; over_65: number; dependency: number;
  life_expectancy: number; birth_rate: number; death_rate: number; growth: number; sex_ratio: number;
  pyramid_notes: { age: number; kind: "births" | "deaths" | "war"; event: number; size: number }[];
}
export interface Society {
  people: Person[]; families: Family[]; migrations: Migration[]; communities: Community[];
  demographics: {
    countries: Record<string, CountryDemographics>;
    settlements: Record<string, { classes: [SocialClass, number][]; communities: [number, number, number, number][]; literacy: number }>;
    world: { classes: [SocialClass, number][] };
  };
  classes: { labels: Record<SocialClass, string>; keys: SocialClass[] };
  text?: { countries?: Record<string, string> };
}

// ------------------------------------------------------------ cities (served on demand)
export interface CityDistrict {
  id: number; kind: string; founded: number; status: string; wealth: number; population: number;
  classes: [SocialClass, number][]; housing: string; mixed?: string; culture: number; religion: number; share?: number;
  cause: { type?: string; event?: number; resource?: string; landmark?: number; figure?: number; migration?: number; kind?: string };
  decline: { year: number; reason: string; event?: number; resource?: string; to?: number } | null;
  revival: { year: number; reason: string } | null; events: number[]; residents?: number[]; rebuilt?: number;
  disaster?: { year: number; deaths: number }; ring: number; angle: number;
  name: string; native: string | null; gloss: string | null; text: string;
}
export interface CityPlace {
  id: number; category: "landmark" | "facility" | "business" | "residence" | "memorial"; kind: string; district: number;
  founded: number; status: string; closed: number | null; landmark?: number; event?: number; figure?: number; person?: number;
  family?: number; firm?: number; converted?: string; xy?: [number, number]; name: string; gloss?: string; text: string;
  cause?: { event?: number; after?: string };
}
export interface CityStreet { id: number; kind: string; district: number; named: number; namesake: { type: string; id?: number }; name: string; gloss?: string }
export interface CityHistory { year: number; kind: string; event?: number; district?: number; place?: number; text: string }
export interface City {
  settlement: number; type: string; layout: string; traits: string[]; size: number; trend: string; peak: [number, number];
  walls: { built: number; status: string; demolished?: number; breached: number[] } | null;
  plan: { r: number; districts: number[][]; land: number[]; sea?: number[]; water: string | null; km: number;
    river?: { points: number[]; width: number }; roads: { to: number; angle: number; rail: boolean }[]; walls?: number[]; shore?: [number, number] };
  overview: string; districts: CityDistrict[]; places: CityPlace[]; streets: CityStreet[]; history: CityHistory[];
}

// ------------------------------------------------------------ heritage (served on demand per people)
export interface HeritageElement {
  id: number; category: string; kind: string; culture: number; born: number; status: string; faded?: number; revived?: number;
  parents?: number[]; fusion?: boolean; town?: number; species?: number[]; figure?: number; event?: number; landmark?: number;
  settlement?: number; country?: number; religion?: number; domain?: string; form?: string; main?: string; second?: string;
  method?: string; occasion?: string; what?: string; material?: string; colour?: string; family?: string; instrument?: number;
  style?: string; codified?: boolean; label?: string;
  name: string | null; origin_name: string | null; native: string | null; gloss: string | null; loan: boolean; text: string;
  acquired?: { year: number; via: string; from: number; event: number; text: string }; spread?: [number, number, string][];
}
export interface HeritageData {
  culture: number; own: number; adopted: number; given: number; portrait: string; influence_text: string;
  influences: { culture: number; received: number; given: number; vias: Record<string, number>; first: number | null }[];
  elements: HeritageElement[];
  rivalries: { kind: "towns" | "nations"; a: number; b: number; sport: number; sport_name?: string | null; since: number; reason: string; event: number }[];
  contacts: { from: number; to: number; via: string; start: number; end: number; strength: number; event: number }[];
}

// ------------------------------------------------------------ military
export interface MilForce {
  id: number; country: number; kind: string; group: "service" | "agency" | "order" | "company"; service: string | null; parent: number;
  founded: number; founding: { reason: string; event: number; reform?: boolean }; hq: number; authority: string; leader: number;
  leader_title: string; personnel: { active?: number; reserve?: number }; structure: [string, number][]; recruitment: string;
  status: string; history: number[]; reputation?: string; politics?: string; quality?: number;
  estimates?: { country: number; low: number; high: number; confidence: string }[];
  name: string; official?: string; native?: string | null; gloss?: string | null; text: string; notes?: string;
}
export interface MilInstallation {
  id: number; kind: string; country: number; cell: number; settlement: number; built: number; builder: number; cause: number;
  status: string; purpose: string; now: string; capacity: Record<string, number>; units: number[]; landmark: number; family: number;
  facing?: number; commandant?: number; graduates?: number[];
  history: { year: number; kind: string; event?: number; country?: number }[];
  name: string; native?: string | null; gloss?: string | null; text: string; x: number; y: number; notes?: string;
  named_for?: { figure?: number; why?: string; event?: number; feature?: number };
}
export interface MilUser { country: number; quantity: number; operational: number; since: number; source: string; reserve?: boolean; replaced_by?: number }
export interface MilDesign {
  id: number; key: string; category: string; domain: string; generation: number; country: number; introduced: number; line_since?: number;
  model?: number; service: string; upkeep: number; unit_cost: number; maker: { firm?: number; installation?: number };
  users: MilUser[]; exports: [number, number, number][]; produced: number; status: string; replaced_by: number; wars: number[];
  relic: boolean; species?: number; beast?: string;
  name: string; native?: string | null; gloss?: string | null; text: string; notes?: string;
}
export interface MilProgramme {
  id: number; country: number; design: number; supplier: number; maker: { firm?: number; installation?: number }; start: number;
  end: number | null; quantity: number; cost: number; status: string; cause: number; licence: boolean; crisis: number; reserve: boolean;
  name?: string; gloss?: string;
}
export interface MilChronicle {
  id: number; year: number; country: number; kind: string; causes: number[]; importance: number; text: string;
  force?: number; agency?: number; installation?: number; design?: number; programme?: number; person?: number; war?: number;
  target?: number; firm?: number; settlement?: number; landmark?: number; measures?: [string, string][]; trigger?: string;
}
export interface MilWarSide {
  role: string; countries: number[]; forces: Record<string, number>; commanders: [number, number, number][];
  killed: number; wounded: number; disease: number; losses: { design?: number; label?: string; count: number }[];
}
export interface MilWar {
  war: number; start: number; end: number | null; tech: string; sides: MilWarSide[];
  battles: { battle: number; year: number; kind: string; victor: number; casualties: number }[];
  civilians: number; transfers: [number, number, number][]; treaty: number; terms: string[]; outcome: string; winner: number;
  objective: string; objective_data: Record<string, any>; cost: Record<string, number>; debt: string[]; reforms: number[]; text: string;
}
export interface MilCountry {
  emblem?: string | null;
  country: number; model: string; commander_in_chief: number; forces: number[]; installations: number[]; timeline: number[];
  doctrine: { primary: string; secondary: string[]; scores: Record<string, { score: number; reasons: [number, string, number[]][] }>;
    history: { year: number; doctrine: string; cause: number }[] };
  personnel: { active: number; reserve: number; professional: number; conscripts: number; militia: number; officers: number;
    intake: number; veterans: number; veteran_wars: [number, number][]; recruitment: string; service_months: number | null;
    obligation: string | null; challenges: string[]; share: number; split: Record<string, number> };
  finance: { budget: number; share_gdp: number; share_state: number; split: Record<string, number>; debt_events: number[];
    debt_ratio?: number; domestic: number; imported: number; dependence: number; top_supplier: number; suppliers: [number, number][];
    customers: [number, number][]; exports: number; makers: [string, number][]; embargoed: number[]; stockpile_days: number; producer: boolean };
  culture: {
    decorations: { kind: string; founded: number; figure?: number | null; war?: number; name?: string; native?: string | null; gloss?: string | null }[];
    holidays: { kind: string; since: number; force?: number; event: number }[];
    memorials: { kind: string; settlement: number; event: number; built: number; landmark?: number }[];
    associations: { kind: string; founded: number; event: number; result: string; members: number | null; stance: string; name?: string }[];
    songs: { kind: string; year: number; event: number; name?: string; gloss?: string }[];
    traditions: string[]; movements: { faction: number; kind: string }[];
    attitude: { label: string; score: number; reasons: [string, number][] }; benefits: string;
  };
  assessment: { indicators: Record<string, number | null>; theoretical: number; operational: number; strengths: string[];
    weaknesses: string[]; notes: string[]; ageing: number[] };
  notables: { commanders: [number, number, number, number][]; veterans: number[] };
  text: { overview?: string; doctrine?: string; personnel?: string; industry?: string; culture?: string; assessment?: string };
}
export interface MilCareer {
  post: { force?: number; installation?: number; title: string; since: number } | null;
  entries: { year: number; kind: string; force?: number; installation?: number; war?: number; battle?: number; title?: string; decoration?: string }[];
  text: string;
}
export interface MilIssue { severity: "error" | "warning" | "note"; code: string; text: string; country?: number; equipment?: number;
  installation?: number; force?: number; person?: number }
export interface Military {
  countries: Record<string, MilCountry>; forces: MilForce[]; installations: MilInstallation[]; equipment: MilDesign[];
  programmes: MilProgramme[]; chronicle: MilChronicle[]; wars: Record<string, MilWar>; careers: Record<string, MilCareer>;
  world: { active: number; reserve: number; budget: number; tech: string; at_war: number[]; exporters: [number, number][] };
  issues: MilIssue[];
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
  economy?: Economy | null;
  wildlife?: Wildlife | null;
  news?: { items: NewsItem[]; outlets: NewsOutlet[] } | null;
  society?: Society | null;
  heritage?: { edges: [number, number, number][]; summary: Record<string, { own: number; adopted: number; given: number }> } | null;
  military?: Military | null;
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
