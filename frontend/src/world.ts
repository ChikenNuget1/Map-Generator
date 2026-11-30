// Indexes over the payload: lookups, token resolution, historical ownership and
// geometry helpers shared by the map and the profiles.
import type { Country, Family, Kind, Person, Settlement, WorldEvent, WorldPayload } from "./types";
import { tidyTerritory } from "./map/tidy";

export const TOKEN_RE = /\[\[(\w+):(-?\d+)(?:\|(\w+))?\]\]/g;

export class WorldIndex {
  p: WorldPayload;
  n: number;
  neighbors: number[][];
  eventsByEntity = new Map<string, number[]>();
  eventsAtSettlement = new Map<number, number[]>();
  consequencesOf = new Map<number, number[]>();
  cellOfSettlement = new Map<number, number>();
  countryLabelCell = new Map<number, number>();
  childrenOf = new Map<number, number[]>();
  personOfFigure = new Map<number, number>();
  familiesAtEvent = new Map<number, number[]>();
  peopleAtEvent = new Map<number, number[]>();
  notablesAt = new Map<number, number[]>();
  familyOfDynasty = new Map<number, number>();
  installationsAt = new Map<number, number[]>();
  chronicleOf = new Map<string, number[]>();

  constructor(p: WorldPayload) {
    this.p = p;
    const m = p.map;
    this.n = m.points.length / 2;
    this.neighbors = Array.from({ length: this.n }, () => [] as number[]);
    for (let i = 0; i < m.edges.length; i += 4) {
      const a = m.edges[i], b = m.edges[i + 1];
      this.neighbors[a].push(b);
      this.neighbors[b].push(a);
    }
    for (const e of p.entities.events) {
      for (const part of e.participants) this.push(this.eventsByEntity, `${part.kind}:${part.id}`, e.id);
      if (e.location?.kind === "settlement") this.push(this.eventsAtSettlement, e.location.id, e.id);
      for (const c of e.causes) this.push(this.consequencesOf, c, e.id);
    }
    for (const s of p.entities.settlements) this.cellOfSettlement.set(s.id, s.cell);
    this.indexSociety();
    this.indexMilitary();
    this.computeCountryLabels(m.territory);
  }

  /** Fill in the fields the payload leaves out at their defaults, and index kinship, events and towns. */
  private indexSociety() {
    const soc = this.p.society;
    if (!soc) return;
    const D: Partial<Person> = { figure: -1, family: -1, death: "", father: -1, mother: -1, title: "", notable: "", issue: 0,
      died: null, religion: -1, faction: -1, occupation: "", main_line: false };
    for (const p of soc.people) {
      for (const k in D) if ((p as any)[k] === undefined) (p as any)[k] = (D as any)[k];
      p.spouses ??= []; p.moves ??= []; p.ties ??= []; p.life ??= [];
      if (p.birthplace === undefined) p.birthplace = p.home;
      if (p.family_name === undefined && p.family >= 0) p.family_name = soc.families[p.family]?.name;
      if (p.father >= 0) this.push(this.childrenOf, p.father, p.id);
      if (p.mother >= 0) this.push(this.childrenOf, p.mother, p.id);
      if (p.figure >= 0) this.personOfFigure.set(p.figure, p.id);
      for (const l of p.life) if (l.event !== undefined && l.event >= 0) this.push(this.peopleAtEvent, l.event, p.id);
      for (const mv of p.moves) if (mv[4] >= 0) this.push(this.peopleAtEvent, mv[4], p.id);
      if (p.notable && p.died === null && p.home >= 0) this.push(this.notablesAt, p.home, p.id);
    }
    for (const kids of this.childrenOf.values()) kids.sort((a, b) => soc.people[a].born - soc.people[b].born);
    for (const f of soc.families) {
      if (f.dynasty >= 0) this.familyOfDynasty.set(f.dynasty, f.id);
      const seen = new Set<number>();
      for (const e of f.chronicle || []) {
        if (e.event !== undefined && e.event >= 0 && !seen.has(e.event)) { seen.add(e.event); this.push(this.familiesAtEvent, e.event, f.id); }
      }
    }
  }

  /** Installations by town, and military chronicle entries by the entities and history events they concern. */
  private indexMilitary() {
    const M = this.p.military;
    if (!M) return;
    for (const i of M.installations) this.push(this.installationsAt, i.settlement, i.id);
    for (const e of M.chronicle) {
      for (const [k, v] of [["force", e.force], ["force", e.agency], ["installation", e.installation], ["equipment", e.design],
        ["person", e.person], ["country", e.country]] as [string, number | undefined][]) {
        if (v !== undefined && v !== null && v >= 0) this.push(this.chronicleOf, `${k}:${v}`, e.id);
      }
      for (const c of e.causes) this.push(this.chronicleOf, `event:${c}`, e.id);
    }
  }

  private push<K>(map: Map<K, number[]>, key: K, v: number) {
    const arr = map.get(key);
    if (arr) arr.push(v);
    else map.set(key, [v]);
  }

  // ------------------------------------------------------------ lookups
  country = (id: number) => this.p.entities.countries[id];
  settlement = (id: number) => this.p.entities.settlements[id];
  figure = (id: number) => this.p.entities.figures[id];
  event = (id: number) => this.p.entities.events[id];
  culture = (id: number) => this.p.entities.cultures[id];
  religion = (id: number) => this.p.entities.religions[id];
  feature = (id: number) => this.p.entities.features[id];
  dynasty = (id: number) => this.p.entities.dynasties[id];
  landmark = (id: number) => this.p.entities.landmarks[id];
  province = (id: number) => (this.p.entities.provinces || [])[id];
  faction = (id: number) => (this.p.entities.factions || [])[id];
  species = (id: number) => this.p.wildlife?.species[id];
  person = (id: number): Person | undefined => this.p.society?.people[id];
  family = (id: number): Family | undefined => this.p.society?.families[id];
  children = (id: number) => (this.childrenOf.get(id) || []).map((c) => this.p.society!.people[c]);

  entity(kind: string, id: number): any {
    const E = this.p.entities as any;
    const plural: Record<string, string> = { country: "countries", dynasty: "dynasties" };
    if (kind === "province" || kind === "faction") return (E[kind + "s"] || [])[id];
    if (kind === "species") return this.p.wildlife?.species[id];
    if (kind === "person") return this.p.society?.people[id];
    if (kind === "family") return this.p.society?.families[id];
    if (kind === "force") return this.p.military?.forces[id];
    if (kind === "installation") return this.p.military?.installations[id];
    if (kind === "equipment") return this.p.military?.equipment[id];
    if (kind === "firm") return this.p.economy?.firms[id];
    const list = E[plural[kind] ?? kind + "s"];
    return list ? list[id] : undefined;
  }

  name(kind: string, id: number, form?: string): string {
    if (id < 0) return "—";
    const e = this.entity(kind, id);
    if (!e) return `${kind} ${id}`;
    if (form === "adj" && e.adjective) return e.adjective;
    // a figure's short or family name (Camp Nakra), unless the user has renamed the figure
    if (kind === "figure" && (form === "short" || form === "family") && !this.p.overrides?.[`figure:${id}`]?.name) {
      const v = form === "family" ? e.family || e.short : e.short;
      if (v) return this.plain(v);
    }
    if (kind === "event") return this.plain(e.name || e.title || `event ${id}`);
    if (kind === "dynasty" || kind === "family") return e.display || e.name;
    if (kind === "person" && e.figure >= 0) return this.plain(this.figure(e.figure)?.name || e.name);
    return this.plain(e.name || `${kind} ${id}`);
  }

  plain(text: string): string {
    return (text || "").replace(TOKEN_RE, (_m, k, i, f) => this.name(k, Number(i), f));
  }

  eventsFor(kind: Kind, id: number): WorldEvent[] {
    return (this.eventsByEntity.get(`${kind}:${id}`) || []).map((i) => this.event(i));
  }

  year(y: number | null | undefined): string {
    if (y === null || y === undefined) return "present";
    if (y <= 0) return "before records";
    return `${y} ${this.p.calendar}`;
  }

  govLabel(g: string): string {
    return this.p.governments[g]?.label ?? g;
  }

  title(figureId: number, countryId: number, year: number): string {
    const c = this.country(countryId);
    if (!c) return "";
    let gov = c.governments[0]?.[0];
    for (const [g, y] of c.governments) if (y <= year) gov = g;
    const t = this.p.governments[gov]?.title;
    if (!t) return "";
    return this.figure(figureId)?.gender === "f" ? t[1] : t[0];
  }

  // ----------------------------------------------------- historical state
  ownerAt(s: Settlement, year: number): number {
    if (s.founded > year) return -2; // not yet founded
    if (s.ruined !== null && s.ruined <= year) return -3;
    let owner = -1;
    for (const [pid, start] of s.owners) {
      if (start <= year) owner = pid;
      else break;
    }
    return owner;
  }

  /**
   * Per-cell owner at a given year. The present comes straight from the backend; past years use
   * present-day catchments with each town's owner at that year, tidied with the same rules as the
   * present (see map/tidy.ts) so old borders do not dissolve into enclaves and gaps.
   */
  territoryAt(year: number): Int32Array {
    const m = this.p.map;
    const out = new Int32Array(this.n).fill(-1);
    if (year >= this.p.presentYear) {
      for (let c = 0; c < this.n; c++) out[c] = m.territory[c];
      return out;
    }
    const S = this.p.entities.settlements;
    const owners = S.map((s) => this.ownerAt(s, year));
    const vacant = new Uint8Array(this.n);
    for (let c = 0; c < this.n; c++) {
      const sid = m.catchment[c];
      if (sid < 0) continue;
      if (owners[sid] >= 0) out[c] = owners[sid];
      else if (owners[sid] <= -2) vacant[c] = 1;      // its town is not founded yet, or already ruined
    }
    const anchors = new Set<number>();
    S.forEach((s, i) => { if (owners[i] >= -1) anchors.add(s.cell); });
    return tidyTerritory(out, this.neighbors, m.water, anchors, vacant);
  }

  countryExistsAt(c: Country, year: number): boolean {
    return c.founded <= year && (c.ended === null || c.ended > year);
  }

  computeCountryLabels(territory: ArrayLike<number>) {
    // label each country at its cell farthest from any border (multi-source BFS)
    const dist = new Int32Array(this.n).fill(-1);
    const queue: number[] = [];
    for (let c = 0; c < this.n; c++) {
      const t = territory[c];
      if (t < 0) continue;
      if (this.neighbors[c].some((nb) => territory[nb] !== t)) {
        dist[c] = 0;
        queue.push(c);
      }
    }
    for (let qi = 0; qi < queue.length; qi++) {
      const c = queue[qi];
      for (const nb of this.neighbors[c]) {
        if (dist[nb] < 0 && territory[nb] === territory[c]) {
          dist[nb] = dist[c] + 1;
          queue.push(nb);
        }
      }
    }
    const best = new Map<number, number>();
    for (let c = 0; c < this.n; c++) {
      const t = territory[c];
      if (t < 0) continue;
      const cur = best.get(t);
      if (cur === undefined || dist[c] > dist[cur]) best.set(t, c);
    }
    this.countryLabelCell = best;
    return best;
  }

  point(cell: number): [number, number] {
    return [this.p.map.points[cell * 2], this.p.map.points[cell * 2 + 1]];
  }
}

export function fmtPop(p: number): string {
  if (p >= 1e9) return `${(p / 1e9).toFixed(1)} bn`;
  if (p >= 1e6) return `${(p / 1e6).toFixed(1)} m`;
  if (p >= 1e4) return `${Math.round(p / 1000)}k`;
  return Math.round(p).toLocaleString();
}

export function fmtNum(n: number): string {
  return Math.round(n).toLocaleString();
}

export function titleCase(s: string): string {
  return s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export function hexToRgb(hex: string): [number, number, number] {
  const h = hex.replace("#", "");
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}

export function rgb(r: number, g: number, b: number): string {
  return `rgb(${Math.round(Math.max(0, Math.min(255, r)))},${Math.round(Math.max(0, Math.min(255, g)))},${Math.round(Math.max(0, Math.min(255, b)))})`;
}

export function mix(a: [number, number, number], b: [number, number, number], t: number): [number, number, number] {
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
}

export const STANCE_COLOURS: Record<string, string> = {
  war: "#a3312a", hostile: "#c4553f", tense: "#d29a52", neutral: "#9a978d", cordial: "#7ea36a",
  friendly: "#4f8f5b", allied: "#2f6f8f",
};
