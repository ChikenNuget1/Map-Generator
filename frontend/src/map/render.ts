// Canvas 2D renderer for the Voronoi world map.
//
// Cell fills are batched into one Path2D per (quantised) colour, so a frame is a
// few hundred fill calls regardless of cell count. Vector overlays are prebuilt
// Path2D objects in world coordinates; markers and labels are drawn in screen
// space so they stay crisp at any zoom.
import type { Country, Settlement } from "../types";
import { WorldIndex, hexToRgb, mix, rgb } from "../world";
import { buildNoisyGeometry } from "./noisy";
import { INSTALLATION_GROUP, installationAt } from "../components/military/labels";

export type BaseMode = "physical" | "political" | "culture" | "religion" | "elevation" | "temperature" | "precipitation";
export interface Overlays {
  borders: boolean; rivers: boolean; roads: boolean; seaLanes: boolean; tradeRoutes: boolean;
  settlements: boolean; labels: boolean; resources: boolean; ruins: boolean; provinces: boolean; military: boolean;
}
export interface View { scale: number; tx: number; ty: number }
export interface RenderState {
  mode: BaseMode; overlays: Overlays; year: number;
  selectedCountry: number; selectedSettlement: number; selectedFeature: number; highlightRoute: number;
  hoverCell: number; hoverSettlement: number; relationTint: Map<number, string> | null;
  selectedInstallation: number; hoverInstallation: number;
}

export type RGB = [number, number, number];

const OCEAN_SHALLOW: RGB = [126, 162, 188];
const OCEAN_DEEP: RGB = [58, 88, 120];
const POL_OCEAN: RGB = [182, 205, 218];
const POL_OCEAN_DEEP: RGB = [160, 188, 205];
const UNCLAIMED: RGB = [232, 226, 210];
const SERIF = `"Fraunces Variable", Georgia, serif`;
/** Coastal ripple strokes: width in km, alpha. */
const RIPPLES: [number, number][] = [[100, 0.07], [55, 0.09], [24, 0.14]];
/** Longest side of each pre-coloured terrain image level, in pixels (largest first). */
const RASTER_LEVELS = [2560, 1800, 1280, 900];

interface RasterLevel {
  W: number; H: number; k: number;            // size and pixels per km
  ids: Uint16Array | null; mask: Uint8Array | null;
  canvas: HTMLCanvasElement | null; image: ImageData | null; key: string;
}
const SANS = `"Inter Variable", system-ui, sans-serif`;

export function ramp(stops: [number, RGB][], v: number): RGB {
  if (v <= stops[0][0]) return stops[0][1];
  for (let i = 1; i < stops.length; i++) {
    if (v <= stops[i][0]) {
      const [a, ca] = stops[i - 1];
      const [b, cb] = stops[i];
      return mix(ca, cb, (v - a) / (b - a));
    }
  }
  return stops[stops.length - 1][1];
}

export const ELEV: [number, RGB][] = [[0, [104, 150, 92]], [250, [160, 180, 104]], [700, [214, 199, 136]],
  [1400, [186, 140, 90]], [2400, [140, 106, 80]], [3600, [214, 208, 200]], [5000, [246, 246, 246]]];
export const TEMP: [number, RGB][] = [[-18, [59, 91, 165]], [-2, [143, 181, 216]], [10, [238, 230, 180]],
  [20, [229, 154, 85]], [30, [184, 64, 45]]];
export const PRECIP: [number, RGB][] = [[0, [201, 164, 106]], [350, [227, 215, 160]], [900, [143, 191, 116]],
  [1800, [60, 143, 106]], [3200, [43, 95, 140]]];

export function paletteColour(i: number): RGB {
  const h = (i * 0.61803398875 + 0.13) % 1;
  const s = 0.45, l = 0.66;
  const q = l < 0.5 ? l * (1 + s) : l + s - l * s;
  const p = 2 * l - q;
  const f = (t: number) => {
    t = (t + 1) % 1;
    if (t < 1 / 6) return p + (q - p) * 6 * t;
    if (t < 1 / 2) return q;
    if (t < 2 / 3) return p + (q - p) * (2 / 3 - t) * 6;
    return p;
  };
  return [f(h + 1 / 3) * 255, f(h) * 255, f(h - 1 / 3) * 255];
}

/** Colour used for a culture or religion region on the map (and in the legend). */
export function regionColour(kind: "culture" | "religion", id: number): RGB {
  return paletteColour(kind === "culture" ? id : id + 7);
}

/** Today's states use their neighbour-aware display colour; vanished states keep their own. */
function mapColour(c: Country): string {
  return c.stats?.map_colour || c.colour;
}

function darken(c: RGB, k: number): RGB {
  return [c[0] * (1 - k), c[1] * (1 - k), c[2] * (1 - k)];
}

export class MapRenderer {
  idx: WorldIndex;
  polys: Float32Array[] = [];
  shade: Float32Array;
  coast = new Path2D();
  lakeShore = new Path2D();
  riverSegments: { width: number; path: Path2D }[] = [];
  edgeLines: Float32Array[] = [];
  roadCache: { key: number; track: Path2D; road: Path2D; rail: Path2D } | null = null;
  provinceBorderPath: Path2D | null = null;
  seaLanes = new Path2D();
  tradePaths: Path2D[] = [];
  fillCache: { key: string; water: [string, Path2D][]; land: [string, Path2D][] } | null = null;
  borderCache: {
    key: string; path: Path2D; byCountry: Map<number, Path2D>; territory: Int32Array;
    counts: Map<number, number>; areas: Map<number, Path2D>;
  } | null = null;
  labelCache: { key: string; labels: Map<number, number> } | null = null;
  maxFlux = 1;
  grid: Map<string, number[]> = new Map();
  grain: CanvasPattern | null = null;
  timings: Record<string, number> = {};
  /** Settlements given a label / a marker in the last full render (used by the hover pass). */
  lastLabeled = new Set<number>();
  // pre-coloured terrain images (one pixel → one cell) at several resolutions; each level is
  // built on first use and recoloured only when the map type or year changes
  levels: RasterLevel[] = [];
  private grainTile: Uint16Array | null = null;

  constructor(idx: WorldIndex) {
    this.idx = idx;
    const m = idx.p.map;
    // jagged, natural-looking cell outlines shared by fills, coastlines and borders
    const noisy = buildNoisyGeometry(m.points, m.vertices, m.polygons, m.edges, m.spacing);
    this.polys = noisy.polys;
    this.edgeLines = noisy.edgeLines;
    this.shade = this.computeShade();
    this.buildStatic();
    const longest = Math.max(m.width, m.height);
    this.levels = RASTER_LEVELS.map((px) => {
      const k = px / longest;
      return { W: Math.max(1, Math.round(m.width * k)), H: Math.max(1, Math.round(m.height * k)), k,
        ids: null, mask: null, canvas: null, image: null, key: "" };
    });
    const gs = m.spacing;
    for (let c = 0; c < idx.n; c++) {
      const key = `${Math.floor(m.points[c * 2] / gs)},${Math.floor(m.points[c * 2 + 1] / gs)}`;
      const arr = this.grid.get(key);
      if (arr) arr.push(c);
      else this.grid.set(key, [c]);
    }
  }

  private computeShade(): Float32Array {
    const { map } = this.idx.p;
    const n = this.idx.n;
    const out = new Float32Array(n);
    const lx = -0.7071, ly = -0.7071;
    for (let c = 0; c < n; c++) {
      if (map.water[c] !== 0) {
        out[c] = 0.5;
        continue;
      }
      const [cx, cy] = this.idx.point(c);
      const e = Math.max(0, map.elevation[c]);
      let lit = 0;
      for (const nb of this.idx.neighbors[c]) {
        const [nx, ny] = this.idx.point(nb);
        const d = Math.hypot(nx - cx, ny - cy) || 1;
        const dot = ((nx - cx) / d) * lx + ((ny - cy) / d) * ly;
        lit += (Math.max(0, map.elevation[nb]) - e) * dot;
      }
      lit /= Math.max(1, this.idx.neighbors[c].length);
      out[c] = 0.5 - Math.max(-0.5, Math.min(0.5, lit / 900));
    }
    return out;
  }

  private addPoly(path: Path2D, c: number) {
    const a = this.polys[c];
    if (a.length < 6) return;
    path.moveTo(a[0], a[1]);
    for (let i = 2; i < a.length; i += 2) path.lineTo(a[i], a[i + 1]);
    path.closePath();
  }

  private smoothLine(path: Path2D, pts: [number, number][]) {
    if (pts.length < 2) return;
    path.moveTo(pts[0][0], pts[0][1]);
    if (pts.length === 2) {
      path.lineTo(pts[1][0], pts[1][1]);
      return;
    }
    for (let i = 1; i < pts.length - 1; i++) {
      const mx = (pts[i][0] + pts[i + 1][0]) / 2, my = (pts[i][1] + pts[i + 1][1]) / 2;
      path.quadraticCurveTo(pts[i][0], pts[i][1], mx, my);
    }
    const last = pts[pts.length - 1];
    path.lineTo(last[0], last[1]);
  }

  private buildStatic() {
    const { map } = this.idx.p;
    const E = map.edges;
    for (let i = 0; i < E.length; i += 4) {
      const a = E[i], b = E[i + 1];
      const wa = map.water[a], wb = map.water[b];
      if ((wa === 0) !== (wb === 0)) this.addLine(wa === 2 || wb === 2 ? this.lakeShore : this.coast, i / 4);
    }
    this.maxFlux = Math.max(1e-6, ...map.rivers.map((r) => r.flux));
    const buckets = new Map<number, Path2D>();
    for (const r of map.rivers) {
      const pts = r.cells.map((c) => this.idx.point(c));
      if (r.outlet >= 0) {
        const op = this.idx.point(r.outlet);
        if (r.outletKind === "river") pts.push(op);
        else {
          const last = pts[pts.length - 1];
          pts.push([(last[0] + op[0]) / 2, (last[1] + op[1]) / 2]);
        }
      }
      for (let i = 0; i < pts.length - 1; i++) {
        const f = r.fluxes[Math.min(i, r.fluxes.length - 1)];
        const w = Math.min(5, Math.round((0.4 + 3.2 * Math.sqrt(f / this.maxFlux)) * 2) / 2);
        let path = buckets.get(w);
        if (!path) {
          path = new Path2D();
          buckets.set(w, path);
        }
        const a = i > 0 ? [(pts[i - 1][0] + pts[i][0]) / 2, (pts[i - 1][1] + pts[i][1]) / 2] : pts[i];
        const b = [(pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2];
        path.moveTo(a[0], a[1]);
        path.quadraticCurveTo(pts[i][0], pts[i][1], b[0], b[1]);
        if (i === pts.length - 2) path.lineTo(pts[i + 1][0], pts[i + 1][1]);
      }
    }
    this.riverSegments = [...buckets.entries()].sort((a, b) => a[0] - b[0]).map(([width, path]) => ({ width, path }));
    for (const lane of map.seaLanes) this.smoothLine(this.seaLanes, lane.cells.map((c) => this.idx.point(c)));
    this.tradePaths = map.tradeRoutes.map((t) => {
      const p = new Path2D();
      for (const seg of t.segments) this.smoothLine(p, seg.cells.map((c) => this.idx.point(c)));
      return p;
    });
  }

  // ------------------------------------------------------------ fills
  private bandCache: { territory: Int32Array; depth: Uint8Array } | null = null;

  /** Steps from each land cell to the nearest land border (1 = on the border, 0 = farther than 2). */
  private borderDepth(territory: Int32Array): Uint8Array {
    if (this.bandCache?.territory === territory) return this.bandCache.depth;
    const n = this.idx.n, water = this.idx.p.map.water, nbrs = this.idx.neighbors;
    const depth = new Uint8Array(n);
    let frontier: number[] = [];
    for (let c = 0; c < n; c++) {
      if (water[c] !== 0 || territory[c] < 0) continue;
      for (const nb of nbrs[c]) if (water[nb] === 0 && territory[nb] !== territory[c]) { depth[c] = 1; frontier.push(c); break; }
    }
    const next: number[] = [];
    for (const u of frontier) for (const v of nbrs[u]) {
      if (depth[v] === 0 && water[v] === 0 && territory[v] === territory[u]) { depth[v] = 2; next.push(v); }
    }
    frontier = next;
    this.bandCache = { territory, depth };
    return depth;
  }

  private cellColour(c: number, mode: BaseMode, territory: Int32Array, countries: Country[], bands = false): RGB {
    const m = this.idx.p.map;
    const w = m.water[c];
    const elev = m.elevation[c];
    const shade = this.shade[c];
    const flat = mode === "political" || mode === "culture" || mode === "religion";
    if (w === 1) {
      const depth = Math.min(1, -elev / 4500);
      return flat ? mix(POL_OCEAN, POL_OCEAN_DEEP, depth) : mix(OCEAN_SHALLOW, OCEAN_DEEP, depth);
    }
    if (w === 2) return flat ? [168, 196, 212] : [122, 162, 190];
    const hs = (col: RGB, k: number): RGB => {
      const f = 1 + (shade - 0.5) * k;
      return [col[0] * f, col[1] * f, col[2] * f];
    };
    switch (mode) {
      case "physical":
        return hs(hexToRgb(this.idx.p.biomes[m.biome[c]].color), 0.9);
      case "political": {
        const t = territory[c];
        if (t < 0) return hs(UNCLAIMED, 0.35);
        const base = hexToRgb(mapColour(countries[t]));
        // atlas-style band: a deeper shade just inside the border, fading over two cells
        const d = bands ? this.borderDepth(territory)[c] : 0;
        const col = d === 1 ? mix(base, darken(base, 0.3), 0.42) : d === 2 ? mix(mix(base, [255, 255, 255], 0.12), darken(base, 0.3), 0.16)
          : mix(base, [255, 255, 255], 0.12);
        return hs(col, 0.35);
      }
      case "culture":
      case "religion": {
        const sid = m.catchment[c];
        if (sid < 0) return hs(UNCLAIMED, 0.3);
        const s = this.idx.settlement(sid);
        return hs(regionColour(mode, mode === "culture" ? s.culture : s.religion), 0.3);
      }
      case "elevation":
        return hs(ramp(ELEV, elev), 0.7);
      case "temperature":
        return ramp(TEMP, m.temperature[c]);
      case "precipitation":
        return ramp(PRECIP, m.precipitation[c]);
    }
  }

  fills(mode: BaseMode, year: number, bands = false) {
    const key = `${mode}:${mode === "political" ? year : 0}:${bands}`;
    if (this.fillCache?.key === key) return this.fillCache;
    const territory = this.territory(year);
    const countries = this.idx.p.entities.countries;
    const water = new Map<string, Path2D>();
    const land = new Map<string, Path2D>();
    const m = this.idx.p.map;
    for (let c = 0; c < this.idx.n; c++) {
      const col = this.cellColour(c, mode, territory, countries, bands);
      const k = rgb(Math.round(col[0] / 4) * 4, Math.round(col[1] / 4) * 4, Math.round(col[2] / 4) * 4);
      const groups = m.water[c] === 0 ? land : water;
      let path = groups.get(k);
      if (!path) {
        path = new Path2D();
        groups.set(k, path);
      }
      this.addPoly(path, c);
    }
    this.fillCache = { key, water: [...water.entries()], land: [...land.entries()] };
    return this.fillCache;
  }

  territory(year: number): Int32Array {
    const key = `t:${year}`;
    if (this.borderCache?.key === key) return this.borderCache.territory;
    const territory = this.idx.territoryAt(year);
    const { map } = this.idx.p;
    const E = map.edges;
    const path = new Path2D();
    const byCountry = new Map<number, Path2D>();
    const get = (m: Map<number, Path2D>, t: number) => {
      let p = m.get(t);
      if (!p) {
        p = new Path2D();
        m.set(t, p);
      }
      return p;
    };
    for (let i = 0; i < E.length; i += 4) {
      const a = E[i], b = E[i + 1];
      const ta = territory[a], tb = territory[b];
      if (ta === tb) continue;
      if (map.water[a] !== 0 && map.water[b] !== 0) continue;
      const bothLand = map.water[a] === 0 && map.water[b] === 0;
      if (bothLand && ta >= 0 && tb >= 0) this.addLine(path, i / 4);
      for (const t of [ta, tb]) {
        if (t < 0) continue;
        this.addLine(get(byCountry, t), i / 4);
      }
    }
    const counts = new Map<number, number>();
    for (let c = 0; c < this.idx.n; c++) if (territory[c] >= 0) counts.set(territory[c], (counts.get(territory[c]) || 0) + 1);
    this.borderCache = { key, path, byCountry, territory, counts, areas: new Map() };
    return territory;
  }

  private addLine(path: Path2D, edge: number) {
    const line = this.edgeLines[edge];
    path.moveTo(line[0], line[1]);
    for (let k = 2; k < line.length; k += 2) path.lineTo(line[k], line[k + 1]);
  }

  /** Internal province boundaries (present day only). */
  provinceBorders(): Path2D | null {
    const { map } = this.idx.p;
    if (!map.province) return null;
    if (this.provinceBorderPath) return this.provinceBorderPath;
    const path = new Path2D();
    const E = map.edges, prov = map.province, terr = map.territory;
    for (let i = 0; i < E.length; i += 4) {
      const a = E[i], b = E[i + 1];
      if (map.water[a] !== 0 || map.water[b] !== 0 || terr[a] < 0 || terr[a] !== terr[b]) continue;
      if (prov[a] !== prov[b]) this.addLine(path, i / 4);
    }
    this.provinceBorderPath = path;
    return path;
  }

  /** Road network as it stood in a given year: tracks, paved roads and railways. */
  roadLayers(year: number) {
    if (this.roadCache?.key === year) return this.roadCache;
    const layers = { key: year, track: new Path2D(), road: new Path2D(), rail: new Path2D() };
    for (const road of this.idx.p.map.roads) {
      if ((road.built ?? 0) > year) continue;
      let cls = road.class === "major" ? "road" : "track";
      if (road.history) {
        cls = "track";
        for (const [y, c] of road.history) if (y <= year) cls = c;
      }
      this.smoothLine(layers[cls as "track" | "road" | "rail"] ?? layers.track, road.cells.map((c) => this.idx.point(c)));
    }
    this.roadCache = layers;
    return layers;
  }

  countryArea(cid: number, year: number): Path2D {
    const territory = this.territory(year);
    const bc = this.borderCache!;
    let p = bc.areas.get(cid);
    if (!p) {
      p = new Path2D();
      for (let c = 0; c < this.idx.n; c++) if (territory[c] === cid) this.addPoly(p, c);
      bc.areas.set(cid, p);
    }
    return p;
  }

  countryLabels(year: number): Map<number, number> {
    const key = `l:${year}`;
    if (this.labelCache?.key === key) return this.labelCache.labels;
    const labels = this.idx.computeCountryLabels(this.territory(year));
    this.labelCache = { key, labels };
    return labels;
  }

  backgroundColour(mode: BaseMode): string {
    const flat = mode === "political" || mode === "culture" || mode === "religion";
    const c = flat ? POL_OCEAN_DEEP : OCEAN_DEEP;
    return rgb(c[0], c[1], c[2]);
  }

  // ------------------------------------------------------------ picking
  cellAt(x: number, y: number): number {
    const gs = this.idx.p.map.spacing;
    const gx = Math.floor(x / gs), gy = Math.floor(y / gs);
    let best = -1, bd = Infinity;
    for (let dx = -1; dx <= 1; dx++)
      for (let dy = -1; dy <= 1; dy++) {
        for (const c of this.grid.get(`${gx + dx},${gy + dy}`) || []) {
          const [px, py] = this.idx.point(c);
          const d = (px - x) ** 2 + (py - y) ** 2;
          if (d < bd) {
            bd = d;
            best = c;
          }
        }
      }
    return best;
  }

  /** Smallest level that is still sharp for a map drawn `neededPx` device pixels across; null → draw vectors. */
  pickLevel(neededPx: number): RasterLevel | null {
    for (let i = this.levels.length - 1; i >= 0; i--) if (this.levels[i].W >= neededPx * 0.95) return this.levels[i];
    return neededPx <= this.levels[0].W * 1.3 ? this.levels[0] : null;
  }

  /**
   * One slice of background work: build or recolour the next terrain level so that zooming
   * in later needs no on-the-spot work. Returns false when every level is ready.
   */
  prewarmStep(mode: BaseMode, year: number, bands: boolean): boolean {
    const key = `${mode}:${mode === "political" ? year : 0}:${bands}`;
    const order = [1, 0, 2, 3].map((i) => this.levels[i]).filter(Boolean);
    const unbuilt = order.find((L) => !L.ids);
    if (unbuilt) {
      this.ensureLevel(unbuilt);
      return true;
    }
    const stale = order.find((L) => L.key !== key);
    if (stale) {
      this.raster(mode, year, bands, stale);
      return true;
    }
    return false;
  }

  private ensureLevel(L: RasterLevel) {
    if (L.ids) return;
    const { W, H, k } = L;
    L.ids = rasterizePolygons(this.polys, W, H, k);
    // coastal ripple intensity, computed once per level from the coastline
    const c = document.createElement("canvas");
    c.width = W;
    c.height = H;
    const g = c.getContext("2d", { willReadFrequently: true })!;
    g.setTransform(k, 0, 0, k, 0, 0);
    g.lineJoin = "round";
    g.lineCap = "round";
    for (const [km, alpha] of RIPPLES) {
      g.strokeStyle = `rgba(0,0,0,${Math.min(1, alpha * 3.6)})`;
      g.lineWidth = km;
      g.stroke(this.coast);
    }
    const data = g.getImageData(0, 0, W, H).data;
    const mask = new Uint8Array(W * H);
    for (let i = 0; i < mask.length; i++) mask[i] = data[i * 4 + 3];
    L.mask = mask;
    if (!this.grainTile) {
      // paper grain: a small deterministic tile of multipliers (×256)
      const tile = new Uint16Array(128 * 128);
      let seed = 1234567;
      for (let i = 0; i < tile.length; i++) {
        seed = (seed * 16807) % 2147483647;
        tile[i] = 245 + (seed % 12);
      }
      this.grainTile = tile;
    }
    L.canvas = document.createElement("canvas");
    L.canvas.width = W;
    L.canvas.height = H;
    L.image = new ImageData(W, H);
  }

  /** The terrain image for a mode/year at one level, recoloured per pixel only when colours change. */
  raster(mode: BaseMode, year: number, bands: boolean, L: RasterLevel = this.levels[0]): HTMLCanvasElement {
    const key = `${mode}:${mode === "political" ? year : 0}:${bands}`;
    this.ensureLevel(L);
    if (key === L.key) return L.canvas!;
    const t0 = performance.now();
    const territory = this.territory(year);
    const countries = this.idx.p.entities.countries;
    const water = this.idx.p.map.water;
    const n = this.idx.n;
    const R = new Uint8ClampedArray(n + 1), G = new Uint8ClampedArray(n + 1), B = new Uint8ClampedArray(n + 1);
    const isWater = new Uint8Array(n + 1);
    for (let c = 0; c < n; c++) {
      const col = this.cellColour(c, mode, territory, countries, bands);
      R[c + 1] = col[0];
      G[c + 1] = col[1];
      B[c + 1] = col[2];
      isWater[c + 1] = water[c] !== 0 ? 1 : 0;
    }
    const flat = mode === "political" || mode === "culture" || mode === "religion";
    const [rr, rg, rb] = flat ? [60, 100, 135] : [225, 238, 248];
    const bgc = flat ? POL_OCEAN_DEEP : OCEAN_DEEP;
    const bg = (255 << 24) | (bgc[2] << 16) | (bgc[1] << 8) | bgc[0];
    const { W, H } = L;
    const ids = L.ids!, mask = L.mask!, tile = this.grainTile!;
    const out = new Uint32Array(L.image!.data.buffer);
    let p = 0;
    for (let y = 0; y < H; y++) {
      const ty = (y & 127) << 7;
      for (let x = 0; x < W; x++, p++) {
        const id = ids[p];
        if (id === 0) {
          out[p] = bg;
          continue;
        }
        let r = R[id], g = G[id], b = B[id];
        const m = mask[p];
        if (m !== 0 && isWater[id] === 1) {
          const a = m * 0.0011; // up to ~0.28 at the shoreline
          r += (rr - r) * a;
          g += (rg - g) * a;
          b += (rb - b) * a;
        }
        const gr = tile[ty + (x & 127)];
        out[p] = (255 << 24) | (((b * gr) >> 8) << 16) | (((g * gr) >> 8) << 8) | ((r * gr) >> 8);
      }
    }
    const lctx = L.canvas!.getContext("2d")!;
    lctx.putImageData(L.image!, 0, 0);
    // coastlines baked in, so frames drawn from this image need no coastline stroke
    lctx.save();
    lctx.setTransform(L.k, 0, 0, L.k, 0, 0);
    lctx.lineJoin = "round";
    lctx.lineCap = "round";
    lctx.strokeStyle = "rgba(38,52,66,0.7)";
    lctx.lineWidth = 1.1 / L.k;
    lctx.stroke(this.coast);
    lctx.strokeStyle = "rgba(60,90,120,0.6)";
    lctx.lineWidth = 0.8 / L.k;
    lctx.stroke(this.lakeShore);
    lctx.restore();
    L.key = key;
    this.timings.rasterBuild = performance.now() - t0;
    return L.canvas!;
  }

  private grainPattern(ctx: CanvasRenderingContext2D): CanvasPattern | null {
    if (this.grain) return this.grain;
    const c = document.createElement("canvas");
    c.width = c.height = 160;
    const g = c.getContext("2d");
    if (!g) return null;
    const img = g.createImageData(160, 160);
    let seed = 1234567;
    for (let i = 0; i < img.data.length; i += 4) {
      seed = (seed * 16807) % 2147483647;
      const v = 200 + ((seed % 1000) / 1000) * 55;
      img.data[i] = img.data[i + 1] = img.data[i + 2] = v;
      img.data[i + 3] = 255;
    }
    g.putImageData(img, 0, 0);
    this.grain = ctx.createPattern(c, "repeat");
    return this.grain;
  }

  // ------------------------------------------------------------ drawing
  draw(ctx: CanvasRenderingContext2D, w: number, h: number, dpr: number, view: View, st: RenderState) {
    const t0 = performance.now();
    const mark = (k: string) => { this.timings[k] = performance.now() - t0; };
    const s = view.scale;
    const { map } = this.idx.p;
    const sp = map.spacing;
    const zoom = s * sp; // on-screen size of an average cell, in px
    this.lastLabeled = new Set();
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = this.backgroundColour(st.mode);
    ctx.fillRect(0, 0, w, h);
    const px = (p: number) => p / s;
    const territory = this.territory(st.year);
    const bc = this.borderCache!;
    const flat = st.mode === "political" || st.mode === "culture" || st.mode === "religion";
    const bands = st.mode === "political" && st.overlays.borders;
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    const level = this.pickLevel(dpr * s * Math.max(map.width, map.height));
    if (level) {
      // one textured blit instead of thousands of polygons
      const raster = this.raster(st.mode, st.year, bands, level);
      const k = (dpr * s) / level.k;
      ctx.imageSmoothingEnabled = true;
      ctx.imageSmoothingQuality = "high";
      ctx.setTransform(k, 0, 0, k, dpr * view.tx, dpr * view.ty);
      ctx.drawImage(raster, 0, 0);
      ctx.setTransform(dpr * s, 0, 0, dpr * s, dpr * view.tx, dpr * view.ty);
    } else {
      // zoomed in past the image's resolution: vector cells (most are off-screen and culled)
      ctx.setTransform(dpr * s, 0, 0, dpr * s, dpr * view.tx, dpr * view.ty);
      const fills = this.fills(st.mode, st.year, bands);
      for (const [col, path] of fills.water) {
        ctx.fillStyle = col;
        ctx.fill(path);
        ctx.strokeStyle = col;
        ctx.lineWidth = px(0.6);
        ctx.stroke(path);
      }
      const ripple = flat ? "rgba(60,100,135," : "rgba(225,238,248,";
      for (const [km, alpha] of RIPPLES) {
        ctx.strokeStyle = `${ripple}${alpha})`;
        ctx.lineWidth = km;
        ctx.stroke(this.coast);
      }
      for (const [col, path] of fills.land) {
        ctx.fillStyle = col;
        ctx.fill(path);
        ctx.strokeStyle = col;
        ctx.lineWidth = px(0.6);
        ctx.stroke(path); // hides hairline seams between cells
      }
      const grain = this.grainPattern(ctx);
      if (grain) {
        ctx.save();
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.globalCompositeOperation = "multiply";
        ctx.globalAlpha = 0.18;
        ctx.fillStyle = grain;
        ctx.fillRect(0, 0, w, h);
        ctx.restore();
      }
    }
    mark("terrain");

    if (st.relationTint && st.mode === "political") {
      ctx.globalAlpha = 0.5;
      for (const [cid, col] of st.relationTint) {
        ctx.fillStyle = col;
        ctx.fill(this.countryArea(cid, st.year));
      }
      ctx.globalAlpha = 1;
    }

    if (st.selectedCountry >= 0) {
      ctx.fillStyle = "rgba(255,250,232,0.22)";
      ctx.fill(this.countryArea(st.selectedCountry, st.year));
    }
    if (st.selectedFeature >= 0) {
      const f = this.idx.feature(st.selectedFeature);
      if (f && f.kind !== "river") {
        const p = new Path2D();
        for (let c = 0; c < this.idx.n; c++) {
          if ((f.kind === "continent" || f.kind === "island") && map.landmass[c] === f.id) this.addPoly(p, c);
          else if (map.waterFeature[c] === f.id) this.addPoly(p, c);
        }
        ctx.fillStyle = "rgba(255,236,170,0.35)";
        ctx.fill(p);
      }
    }

    if (!level) {
      ctx.strokeStyle = "rgba(38,52,66,0.7)";
      ctx.lineWidth = px(1.1);
      ctx.stroke(this.coast);
      ctx.strokeStyle = "rgba(60,90,120,0.6)";
      ctx.lineWidth = px(0.8);
      ctx.stroke(this.lakeShore);
    }

    if (st.overlays.rivers) {
      ctx.strokeStyle = flat ? "rgba(74,118,158,0.85)" : "#4a7aa8";
      for (const r of this.riverSegments) {
        ctx.lineWidth = Math.max(px(0.6 + r.width * 0.3), r.width * sp * 0.035);
        ctx.stroke(r.path);
      }
      if (st.selectedFeature >= 0 && this.idx.feature(st.selectedFeature)?.kind === "river") {
        const f = this.idx.feature(st.selectedFeature);
        const p = new Path2D();
        this.smoothLine(p, (f.cells || []).map((c) => this.idx.point(c)));
        ctx.strokeStyle = "#e0a030";
        ctx.lineWidth = px(5);
        ctx.stroke(p);
      }
    }
    if (st.overlays.roads && zoom > 9) {
      const roads = this.roadLayers(st.year);
      if (zoom > 16) {
        ctx.setLineDash([px(3), px(3)]);
        ctx.lineWidth = px(1);
        ctx.strokeStyle = "rgba(122,78,46,0.65)";
        ctx.stroke(roads.track);
        ctx.setLineDash([]);
      }
      ctx.strokeStyle = "rgba(255,248,235,0.55)";
      ctx.lineWidth = px(3);
      ctx.stroke(roads.road);
      ctx.strokeStyle = "rgba(122,78,46,0.85)";
      ctx.lineWidth = px(1.4);
      ctx.stroke(roads.road);
      // railways: dark line with light ties
      ctx.strokeStyle = "rgba(34,30,28,0.9)";
      ctx.lineWidth = px(2.6);
      ctx.stroke(roads.rail);
      ctx.strokeStyle = "rgba(255,250,240,0.95)";
      ctx.lineWidth = px(1.1);
      ctx.setLineDash([px(4), px(4)]);
      ctx.stroke(roads.rail);
      ctx.setLineDash([]);
    }
    if (st.overlays.seaLanes) {
      ctx.strokeStyle = flat ? "rgba(40,80,120,0.45)" : "rgba(230,240,250,0.6)";
      ctx.setLineDash([px(1.5), px(5)]);
      ctx.lineWidth = px(1.4);
      ctx.stroke(this.seaLanes);
      ctx.setLineDash([]);
    }
    if (st.overlays.tradeRoutes || st.highlightRoute >= 0 || st.selectedCountry >= 0) {
      this.idx.p.map.tradeRoutes.forEach((t, i) => {
        const related = st.highlightRoute === i ||
          (st.selectedCountry >= 0 && (t.exporter === st.selectedCountry || t.importer === st.selectedCountry));
        if (!st.overlays.tradeRoutes && !related) return;
        ctx.strokeStyle = related ? "rgba(196,128,16,0.95)" : "rgba(196,140,40,0.55)";
        ctx.lineWidth = px(related ? 3 : 2);
        ctx.setLineDash([px(7), px(4)]);
        ctx.stroke(this.tradePaths[i]);
      });
      ctx.setLineDash([]);
    }
    if (st.overlays.borders) {
      ctx.strokeStyle = "rgba(255,255,255,0.5)";
      ctx.lineWidth = px(3);
      ctx.stroke(bc.path);
      ctx.strokeStyle = "rgba(62,42,30,0.85)";
      ctx.lineWidth = px(1.2);
      ctx.setLineDash(st.mode === "political" ? [] : [px(4), px(3)]);
      ctx.stroke(bc.path);
      ctx.setLineDash([]);
      if (st.selectedCountry >= 0 && bc.byCountry.get(st.selectedCountry)) {
        ctx.strokeStyle = "#9a2a1c";
        ctx.lineWidth = px(2.8);
        ctx.stroke(bc.byCountry.get(st.selectedCountry)!);
      }
    }
    const provBorders = st.overlays.provinces && st.year >= this.idx.p.presentYear ? this.provinceBorders() : null;
    if (provBorders) {
      ctx.strokeStyle = "rgba(62,42,30,0.55)";
      ctx.lineWidth = px(0.9);
      ctx.setLineDash([px(4), px(2.5)]);
      ctx.stroke(provBorders);
      ctx.setLineDash([]);
    }

    mark("vectors");
    // ---------------------------------------------- screen-space layer
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const toScreen = (x: number, y: number): [number, number] => [x * s + view.tx, y * s + view.ty];
    const placed: [number, number, number, number][] = [];
    const fits = (x: number, y: number, ww: number, hh: number, pad = 2) => {
      if (x < 0 || y < 0 || x + ww > w || y + hh > h) return false;
      for (const r of placed) if (x - pad < r[0] + r[2] && x + ww + pad > r[0] && y - pad < r[1] + r[3] && y + hh + pad > r[1]) return false;
      placed.push([x, y, ww, hh]);
      return true;
    };
    const setSpacing = (v: string) => {
      if ("letterSpacing" in ctx) (ctx as unknown as { letterSpacing: string }).letterSpacing = v;
    };

    if (st.overlays.resources && zoom > 14) {
      const colours: Record<string, string> = { food: "#5f8a2e", material: "#8a6a44", metal: "#56606e", precious: "#c99a2e",
        luxury: "#9a4f8f", energy: "#2f2f2f", strategic: "#b4402f", exotic: "#2f86b8" };
      for (const [cell, list] of Object.entries(map.resources)) {
        const [x, y] = toScreen(...this.idx.point(Number(cell)));
        if (x < -5 || y < -5 || x > w + 5 || y > h + 5) continue;
        let i = 0;
        for (const r of list) {
          const def = this.idx.p.resourceTypes[r];
          if (!def || def.category === "food") continue;
          ctx.fillStyle = colours[def.category] || "#555";
          ctx.strokeStyle = "rgba(255,255,255,0.9)";
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(x - 6 + i * 7, y + 9);
          ctx.lineTo(x - 2.5 + i * 7, y + 4);
          ctx.lineTo(x + 1 + i * 7, y + 9);
          ctx.closePath();
          ctx.fill();
          ctx.stroke();
          i++;
        }
      }
    }

    const tiers = this.idx.p.setting.tiers;
    const settlements = this.idx.p.entities.settlements;
    type Mark = { s: Settlement; rank: number; x: number; y: number; capital: boolean; ruined: boolean };
    const marks: Mark[] = [];
    if (st.overlays.settlements || st.overlays.ruins) {
      for (const sett of settlements) {
        const owner = this.idx.ownerAt(sett, st.year);
        if (owner === -2) continue;
        const ruined = owner === -3;
        if (ruined ? !st.overlays.ruins : !st.overlays.settlements) continue;
        const pop = st.year >= this.idx.p.presentYear ? sett.population : popAt(sett, st.year);
        const tier = ruined ? -1 : tierIndex(tiers, pop, this.idx.p.setting.key);
        const [x, y] = toScreen(sett.x, sett.y);
        if (x < -20 || y < -20 || x > w + 20 || y > h + 20) continue;
        const capital = !ruined && isCapitalAt(this.idx, sett.id, owner, st.year);
        const minTier = zoom > 30 ? 0 : zoom > 18 ? 1 : zoom > 11 ? 2 : 3;
        const special = sett.id === st.selectedSettlement || sett.id === st.hoverSettlement;
        if (!capital && !special && !ruined && tier < minTier) continue;
        if (ruined && zoom < 20 && !special) continue;
        marks.push({ s: sett, rank: capital ? 10 : tier, x, y, capital, ruined });
      }
    }
    marks.sort((a, b) => b.rank - a.rank);
    for (const mk of marks) {
      const { x, y } = mk;
      const selected = mk.s.id === st.selectedSettlement;
      const hovered = mk.s.id === st.hoverSettlement;
      ctx.lineWidth = 1.5;
      if (mk.ruined) {
        ctx.strokeStyle = "rgba(255,255,255,0.8)";
        ctx.lineWidth = 3.5;
        ctx.beginPath();
        ctx.moveTo(x - 3.5, y - 3.5); ctx.lineTo(x + 3.5, y + 3.5); ctx.moveTo(x + 3.5, y - 3.5); ctx.lineTo(x - 3.5, y + 3.5);
        ctx.stroke();
        ctx.strokeStyle = "#6d5644";
        ctx.lineWidth = 1.6;
        ctx.stroke();
      } else if (mk.capital) {
        drawStar(ctx, x, y, 7.5, 3.4);
        ctx.fillStyle = selected ? "#7a1a10" : "#b23a26";
        ctx.strokeStyle = "#fffaf0";
        ctx.lineWidth = 1.6;
        ctx.fill();
        ctx.stroke();
      } else if (mk.rank >= 3) {
        ctx.beginPath();
        ctx.arc(x, y, 4.6, 0, Math.PI * 2);
        ctx.fillStyle = "#fffaf0";
        ctx.fill();
        ctx.strokeStyle = "#2a231d";
        ctx.lineWidth = 2;
        ctx.stroke();
        ctx.beginPath();
        ctx.arc(x, y, 1.7, 0, Math.PI * 2);
        ctx.fillStyle = "#2a231d";
        ctx.fill();
      } else {
        const r = mk.rank >= 2 ? 3.2 : mk.rank >= 1 ? 2.4 : 1.9;
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.fillStyle = "#2a231d";
        ctx.fill();
        ctx.strokeStyle = "rgba(255,250,240,0.95)";
        ctx.lineWidth = 1.2;
        ctx.stroke();
      }
      if (selected || hovered) {
        ctx.strokeStyle = selected ? "#b02a1c" : "rgba(30,26,22,0.6)";
        ctx.lineWidth = selected ? 2.5 : 1.5;
        ctx.beginPath();
        ctx.arc(x, y, mk.capital ? 12 : 9, 0, Math.PI * 2);
        ctx.stroke();
      }
    }

    // military installations: forts as squares, naval sites and air bases as triangles, other bases as diamonds
    const M = this.idx.p.military;
    if (st.overlays.military && M && zoom > 7) {
      for (const inst of M.installations) {
        const sel = inst.id === st.selectedInstallation, hov = inst.id === st.hoverInstallation;
        if (!sel && !installationAt(inst, st.year, this.idx.p.presentYear)) continue;
        const [x, y] = toScreen(inst.x, inst.y);
        if (x < -10 || y < -10 || x > w + 10 || y > h + 10) continue;
        drawInstallation(ctx, x, y, INSTALLATION_GROUP[inst.kind] ?? "base", inst.status, sel, hov);
      }
    }

    mark("markers");
    // scale bar and north arrow
    drawScale(ctx, w, h, s);

    if (!st.overlays.labels) return;
    ctx.textBaseline = "middle";
    ctx.lineJoin = "round";

    // country labels (political mode)
    if (st.mode === "political") {
      const countries = this.idx.p.entities.countries;
      const labels = this.countryLabels(st.year);
      const entries = [...labels.entries()].sort((a, b) => (bc.counts.get(b[0]) || 0) - (bc.counts.get(a[0]) || 0));
      for (const [cid, cell] of entries) {
        const c = countries[cid];
        if (!c) continue;
        const cells = bc.counts.get(cid) || 0;
        const size = Math.max(11, Math.min(30, Math.sqrt(cells) * zoom * 0.16));
        if (cells < 3 && zoom < 25) continue;
        const [x, y] = toScreen(...this.idx.point(cell));
        ctx.font = `600 ${size}px ${SERIF}`;
        const text = c.name.toUpperCase();
        setSpacing(`${Math.round(size * 0.18)}px`);
        const tw = ctx.measureText(text).width;
        if (!fits(x - tw / 2, y - size / 2, tw, size, 6)) {
          setSpacing("0px");
          continue;
        }
        ctx.lineWidth = 4;
        ctx.strokeStyle = "rgba(255,252,244,0.8)";
        ctx.strokeText(text, x - tw / 2, y);
        ctx.fillStyle = cid === st.selectedCountry ? "#7a1a10" : rgb(...darken(hexToRgb(mapColour(c)), 0.62));
        ctx.fillText(text, x - tw / 2, y);
        setSpacing("0px");
      }
    }
    // settlement labels
    for (const mk of marks) {
      const special = mk.s.id === st.selectedSettlement || mk.s.id === st.hoverSettlement;
      if (mk.ruined && zoom < 40 && !special) continue;
      const minTier = zoom > 42 ? 0 : zoom > 26 ? 1 : zoom > 15 ? 2 : 3;
      if (!mk.capital && !special && mk.rank < minTier) continue;
      const size = mk.capital ? 13 : mk.rank >= 3 ? 12.5 : mk.rank >= 2 ? 11.5 : 11;
      const weight = mk.capital ? 650 : mk.rank >= 3 ? 600 : 500;
      ctx.font = `${weight} ${size}px ${SANS}`;
      const label = mk.ruined ? `${mk.s.name} (ruins)` : mk.s.name;
      const tw = ctx.measureText(label).width;
      const off = mk.capital ? 10 : 7;
      const candidates: [number, number][] = [[mk.x + off, mk.y], [mk.x - off - tw, mk.y], [mk.x - tw / 2, mk.y - off - 4], [mk.x - tw / 2, mk.y + off + 4]];
      for (const [lx, ly] of candidates) {
        if (!fits(lx, ly - size / 2, tw, size)) continue;
        ctx.lineWidth = 3.5;
        ctx.strokeStyle = "rgba(255,252,244,0.92)";
        ctx.strokeText(label, lx, ly);
        ctx.fillStyle = mk.ruined ? "#6d5644" : "#1d1813";
        ctx.fillText(label, lx, ly);
        this.lastLabeled.add(mk.s.id);
        break;
      }
    }
    // province labels (present day, when the layer is on and zoomed in)
    if (provBorders && zoom > 13) {
      for (const pv of this.idx.p.entities.provinces || []) {
        const [x, y] = toScreen(...this.idx.point(pv.label_cell));
        const size = 11;
        ctx.font = `italic 500 ${size}px ${SERIF}`;
        const text = pv.short || pv.name;
        setSpacing("1px");
        const tw = ctx.measureText(text).width;
        if (fits(x - tw / 2, y - size / 2, tw, size, 3)) {
          ctx.lineWidth = 3;
          ctx.strokeStyle = "rgba(255,252,244,0.75)";
          ctx.strokeText(text, x - tw / 2, y);
          ctx.fillStyle = "rgba(78,54,40,0.85)";
          ctx.fillText(text, x - tw / 2, y);
        }
        setSpacing("0px");
      }
    }
    // physical feature labels
    for (const f of this.idx.p.entities.features) {
      if (!f.name) continue;
      const showMountains = f.kind === "mountain_range" && (st.mode === "physical" || st.mode === "elevation") && zoom > 8;
      const sea = f.kind === "sea" || f.kind === "ocean" || f.kind === "gulf";
      const cont = f.kind === "continent" && zoom < 14 && st.mode !== "political";
      const lake = f.kind === "lake" && zoom > 18;
      if (!showMountains && !sea && !cont && !lake) continue;
      const [x, y] = toScreen(...this.idx.point(f.label_cell));
      const size = cont ? 22 : f.kind === "ocean" ? 17 : sea ? 14 : 12;
      ctx.font = `italic ${cont ? 600 : 500} ${size}px ${SERIF}`;
      const text = cont ? f.name.toUpperCase() : f.name;
      setSpacing(cont ? "6px" : sea ? "1.5px" : "0.5px");
      const tw = ctx.measureText(text).width;
      if (!fits(x - tw / 2, y - size / 2, tw, size, 4)) {
        setSpacing("0px");
        continue;
      }
      if (sea || lake) {
        ctx.fillStyle = flat ? "rgba(40,78,110,0.75)" : "rgba(232,242,250,0.92)";
      } else if (cont) {
        ctx.fillStyle = "rgba(50,40,30,0.42)";
      } else {
        ctx.lineWidth = 3;
        ctx.strokeStyle = "rgba(255,250,240,0.7)";
        ctx.strokeText(text, x - tw / 2, y);
        ctx.fillStyle = "rgba(86,56,34,0.95)";
      }
      ctx.fillText(text, x - tw / 2, y);
      setSpacing("0px");
    }
    mark("labels");
  }

  /** Cheap overlay drawn over a cached frame: hovered country / cell / settlement. */
  drawHover(ctx: CanvasRenderingContext2D, dpr: number, view: View, st: RenderState) {
    const s = view.scale;
    const territory = this.territory(st.year);
    ctx.save();
    ctx.setTransform(dpr * s, 0, 0, dpr * s, dpr * view.tx, dpr * view.ty);
    ctx.lineJoin = "round";
    const onMarker = st.hoverSettlement >= 0 || st.hoverInstallation >= 0;
    const hoverCountry = st.hoverCell >= 0 && !onMarker ? territory[st.hoverCell] : -1;
    if (st.mode === "political" && hoverCountry >= 0 && hoverCountry !== st.selectedCountry) {
      ctx.fillStyle = "rgba(255,255,255,0.2)";
      ctx.fill(this.countryArea(hoverCountry, st.year));
      const outline = this.borderCache!.byCountry.get(hoverCountry);
      if (outline) {
        ctx.strokeStyle = "rgba(255,255,255,0.85)";
        ctx.lineWidth = 2 / s;
        ctx.stroke(outline);
      }
    } else if (st.mode !== "political" && st.hoverCell >= 0 && !onMarker) {
      const p = new Path2D();
      this.addPoly(p, st.hoverCell);
      ctx.strokeStyle = "rgba(255,255,255,0.9)";
      ctx.lineWidth = 1.5 / s;
      ctx.stroke(p);
    }
    ctx.restore();
    const inst = st.hoverInstallation >= 0 ? this.idx.p.military?.installations[st.hoverInstallation] : undefined;
    if (inst) {
      ctx.save();
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.strokeStyle = "rgba(30,26,22,0.7)";
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      ctx.arc(inst.x * s + view.tx, inst.y * s + view.ty, 9, 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();
      return;
    }
    if (st.hoverSettlement < 0) return;
    const sett = this.idx.settlement(st.hoverSettlement);
    const x = sett.x * s + view.tx, y = sett.y * s + view.ty;
    ctx.save();
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.beginPath();
    ctx.arc(x, y, 2.6, 0, Math.PI * 2);
    ctx.fillStyle = "#2a231d";
    ctx.fill();
    ctx.strokeStyle = "rgba(30,26,22,0.7)";
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.arc(x, y, 9, 0, Math.PI * 2);
    ctx.stroke();
    if (!this.lastLabeled.has(sett.id)) {
      ctx.font = `600 12px ${SANS}`;
      ctx.textBaseline = "middle";
      ctx.lineJoin = "round";
      ctx.lineWidth = 3.5;
      ctx.strokeStyle = "rgba(255,252,244,0.95)";
      ctx.strokeText(sett.name, x + 12, y);
      ctx.fillStyle = "#1d1813";
      ctx.fillText(sett.name, x + 12, y);
    }
    ctx.restore();
  }
}

/**
 * Scanline-fill simple polygons (even-odd) into a cell-id buffer (id + 1; 0 = no cell).
 * Edge-bucket fill: each edge drops its crossings into per-row buckets, so a row costs
 * only its own crossings instead of a pass over every vertex of the outline.
 */
const MAX_HITS = 24;
function rasterizePolygons(polys: Float32Array[], W: number, H: number, k: number): Uint16Array {
  const ids = new Uint16Array(W * H);
  let count = new Int32Array(256), xs = new Float64Array(256 * MAX_HITS);
  for (let c = 0; c < polys.length; c++) {
    const p = polys[c];
    const nv = p.length >> 1;
    if (nv < 3) continue;
    let minY = Infinity, maxY = -Infinity;
    for (let i = 1; i < p.length; i += 2) {
      if (p[i] < minY) minY = p[i];
      if (p[i] > maxY) maxY = p[i];
    }
    const r0 = Math.max(0, Math.ceil(minY * k - 0.5)), r1 = Math.min(H - 1, Math.ceil(maxY * k - 0.5) - 1);
    if (r1 < r0) continue;
    const rows = r1 - r0 + 1;
    if (rows > count.length) {
      count = new Int32Array(rows * 2);
      xs = new Float64Array(rows * 2 * MAX_HITS);
    }
    count.fill(0, 0, rows);
    for (let i = 0, j = nv - 1; i < nv; j = i++) {
      const xa = p[2 * j] * k, ya = p[2 * j + 1] * k, xb = p[2 * i] * k, yb = p[2 * i + 1] * k;
      if (ya === yb) continue;
      const lo = Math.min(ya, yb), hi = Math.max(ya, yb);
      // rows whose centre (y + 0.5) lies in [lo, hi)
      const a = Math.max(r0, Math.ceil(lo - 0.5)), b = Math.min(r1, Math.ceil(hi - 0.5) - 1);
      const slope = (xb - xa) / (yb - ya);
      for (let y = a; y <= b; y++) {
        const r = y - r0;
        const n = count[r];
        if (n < MAX_HITS) {
          xs[r * MAX_HITS + n] = xa + (y + 0.5 - ya) * slope;
          count[r] = n + 1;
        }
      }
    }
    const id = c + 1;
    for (let r = 0; r < rows; r++) {
      const n = count[r];
      if (n < 2) continue;
      const base = r * MAX_HITS;
      for (let i = 1; i < n; i++) {   // insertion sort: rows hold only a handful of crossings
        const v = xs[base + i];
        let j = i - 1;
        while (j >= 0 && xs[base + j] > v) { xs[base + j + 1] = xs[base + j]; j--; }
        xs[base + j + 1] = v;
      }
      const row = (r + r0) * W;
      for (let h = 0; h + 1 < n; h += 2) {
        const a = Math.max(0, Math.ceil(xs[base + h] - 0.5)), b = Math.min(W - 1, Math.ceil(xs[base + h + 1] - 0.5) - 1);
        if (b >= a) ids.fill(id, row + a, row + b + 1);
      }
    }
  }
  // close hairline gaps on shared edges by borrowing the neighbouring pixel
  for (let i = 1; i < ids.length; i++) if (ids[i] === 0) ids[i] = ids[i - 1];
  return ids;
}

function drawInstallation(ctx: CanvasRenderingContext2D, x: number, y: number, group: string, status: string, selected: boolean, hovered: boolean) {
  const r = 4.6;
  ctx.beginPath();
  if (group === "fort") ctx.rect(x - r * 0.85, y - r * 0.85, r * 1.7, r * 1.7);
  else if (group === "naval") { ctx.moveTo(x - r, y - r * 0.7); ctx.lineTo(x + r, y - r * 0.7); ctx.lineTo(x, y + r); ctx.closePath(); }
  else if (group === "air") { ctx.moveTo(x, y - r); ctx.lineTo(x + r, y + r * 0.7); ctx.lineTo(x - r, y + r * 0.7); ctx.closePath(); }
  else { ctx.moveTo(x, y - r); ctx.lineTo(x + r, y); ctx.lineTo(x, y + r); ctx.lineTo(x - r, y); ctx.closePath(); }
  const active = status === "active";
  ctx.fillStyle = active ? (selected ? "#4a0d06" : "#7a1a10") : status === "decommissioned" ? "#8a8174" : "rgba(255,250,240,0.9)";
  ctx.strokeStyle = active || status === "decommissioned" ? "#fffaf0" : "#6d5644";
  ctx.lineWidth = 1.5;
  ctx.fill();
  ctx.stroke();
  if (selected || hovered) {
    ctx.strokeStyle = selected ? "#b02a1c" : "rgba(30,26,22,0.6)";
    ctx.lineWidth = selected ? 2.4 : 1.4;
    ctx.beginPath();
    ctx.arc(x, y, 9, 0, Math.PI * 2);
    ctx.stroke();
  }
}

function drawStar(ctx: CanvasRenderingContext2D, x: number, y: number, r1: number, r2: number) {
  ctx.beginPath();
  for (let i = 0; i < 10; i++) {
    const r = i % 2 ? r2 : r1;
    const a = (-90 + i * 36) * (Math.PI / 180);
    const px = x + r * Math.cos(a), py = y + r * Math.sin(a);
    if (i === 0) ctx.moveTo(px, py);
    else ctx.lineTo(px, py);
  }
  ctx.closePath();
}

function drawScale(ctx: CanvasRenderingContext2D, w: number, h: number, s: number) {
  const target = 120 / s;
  const nice = [10, 20, 50, 100, 200, 250, 500, 1000, 2000, 5000].find((v) => v >= target * 0.6) ?? 5000;
  const len = nice * s;
  const x1 = w - 18, x0 = x1 - len, y = h - 22;
  ctx.save();
  ctx.lineCap = "butt";
  ctx.strokeStyle = "rgba(255,252,244,0.85)";
  ctx.lineWidth = 6;
  ctx.beginPath();
  ctx.moveTo(x0, y); ctx.lineTo(x1, y);
  ctx.stroke();
  ctx.strokeStyle = "#2a231d";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(x0, y - 4); ctx.lineTo(x0, y); ctx.lineTo(x1, y); ctx.lineTo(x1, y - 4);
  ctx.moveTo((x0 + x1) / 2, y - 3); ctx.lineTo((x0 + x1) / 2, y);
  ctx.stroke();
  ctx.font = `600 12px ${SANS}`;
  ctx.textBaseline = "alphabetic";
  const label = `${nice.toLocaleString()} km`;
  const tw = ctx.measureText(label).width;
  ctx.lineWidth = 3.5;
  ctx.strokeStyle = "rgba(255,252,244,0.9)";
  ctx.strokeText(label, x1 - tw, y - 8);
  ctx.fillStyle = "#2a231d";
  ctx.fillText(label, x1 - tw, y - 8);
  // north arrow
  const nx = x1 - 10, ny = y - 46;
  ctx.beginPath();
  ctx.moveTo(nx, ny - 12); ctx.lineTo(nx + 6, ny + 6); ctx.lineTo(nx, ny + 2); ctx.lineTo(nx - 6, ny + 6);
  ctx.closePath();
  ctx.fillStyle = "#2a231d";
  ctx.strokeStyle = "rgba(255,252,244,0.9)";
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.fill();
  ctx.font = `700 11px ${SANS}`;
  ctx.lineWidth = 3;
  ctx.strokeText("N", nx - 4, ny - 15);
  ctx.fillText("N", nx - 4, ny - 15);
  ctx.restore();
}

export function popAt(s: Settlement, year: number): number {
  let pop = s.pop_history[0]?.[1] ?? s.population;
  for (const [y, p] of s.pop_history) {
    if (y <= year) pop = p;
    else break;
  }
  return pop;
}

export function tierIndex(tiers: string[], pop: number, setting: string): number {
  const modern = ["modern", "scifi"].includes(setting);
  const th = modern ? [0, 8000, 60000, 500000, 2500000] : [0, 400, 2500, 15000, 80000];
  let t = 0;
  th.forEach((v, i) => {
    if (pop >= v) t = i;
  });
  return Math.min(t, tiers.length - 1);
}

export function isCapitalAt(idx: WorldIndex, sid: number, owner: number, year: number): boolean {
  if (owner < 0) return false;
  const c = idx.country(owner);
  if (!c) return false;
  let cap = -1;
  for (const [s, y] of c.capitals) if (y <= year) cap = s;
  return cap === sid;
}
