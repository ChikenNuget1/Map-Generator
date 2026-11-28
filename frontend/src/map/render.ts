// Canvas 2D renderer for the Voronoi world map.
//
// Cell fills are batched into one Path2D per (quantised) colour, so a frame is a
// few hundred fill calls regardless of cell count. Vector overlays are prebuilt
// Path2D objects in world coordinates; markers and labels are drawn in screen
// space so they stay crisp at any zoom.
import type { Country, Settlement } from "../types";
import { WorldIndex, hexToRgb, mix, rgb } from "../world";

export type BaseMode = "physical" | "political" | "culture" | "religion" | "elevation" | "temperature" | "precipitation";
export interface Overlays {
  borders: boolean; rivers: boolean; roads: boolean; seaLanes: boolean; tradeRoutes: boolean;
  settlements: boolean; labels: boolean; resources: boolean; ruins: boolean;
}
export interface View { scale: number; tx: number; ty: number }
export interface RenderState {
  mode: BaseMode; overlays: Overlays; year: number;
  selectedCountry: number; selectedSettlement: number; selectedFeature: number; highlightRoute: number;
  hoverCell: number; hoverSettlement: number; relationTint: Map<number, string> | null;
}

export type RGB = [number, number, number];

const OCEAN_SHALLOW: RGB = [126, 162, 188];
const OCEAN_DEEP: RGB = [58, 88, 120];
const POL_OCEAN: RGB = [182, 205, 218];
const POL_OCEAN_DEEP: RGB = [160, 188, 205];
const UNCLAIMED: RGB = [232, 226, 210];
const SERIF = `"Fraunces Variable", Georgia, serif`;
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
  roadMajor = new Path2D();
  roadMinor = new Path2D();
  seaLanes = new Path2D();
  tradePaths: Path2D[] = [];
  fillCache: { key: string; water: [string, Path2D][]; land: [string, Path2D][] } | null = null;
  borderCache: {
    key: string; path: Path2D; byCountry: Map<number, Path2D>; band: Map<number, Path2D>; territory: Int32Array;
    counts: Map<number, number>; areas: Map<number, Path2D>;
  } | null = null;
  labelCache: { key: string; labels: Map<number, number> } | null = null;
  maxFlux = 1;
  grid: Map<string, number[]> = new Map();
  grain: CanvasPattern | null = null;

  constructor(idx: WorldIndex) {
    this.idx = idx;
    const m = idx.p.map;
    const V = m.vertices;
    for (const poly of m.polygons) {
      const arr = new Float32Array(poly.length * 2);
      poly.forEach((v, i) => {
        arr[i * 2] = V[v * 2];
        arr[i * 2 + 1] = V[v * 2 + 1];
      });
      this.polys.push(arr);
    }
    this.shade = this.computeShade();
    this.buildStatic();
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
    const E = map.edges, V = map.vertices;
    for (let i = 0; i < E.length; i += 4) {
      const a = E[i], b = E[i + 1], v1 = E[i + 2], v2 = E[i + 3];
      const wa = map.water[a], wb = map.water[b];
      if ((wa === 0) !== (wb === 0)) {
        const target = wa === 2 || wb === 2 ? this.lakeShore : this.coast;
        target.moveTo(V[v1 * 2], V[v1 * 2 + 1]);
        target.lineTo(V[v2 * 2], V[v2 * 2 + 1]);
      }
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
    for (const road of map.roads) {
      this.smoothLine(road.class === "major" ? this.roadMajor : this.roadMinor, road.cells.map((c) => this.idx.point(c)));
    }
    for (const lane of map.seaLanes) this.smoothLine(this.seaLanes, lane.cells.map((c) => this.idx.point(c)));
    this.tradePaths = map.tradeRoutes.map((t) => {
      const p = new Path2D();
      for (const seg of t.segments) this.smoothLine(p, seg.cells.map((c) => this.idx.point(c)));
      return p;
    });
  }

  // ------------------------------------------------------------ fills
  private cellColour(c: number, mode: BaseMode, territory: Int32Array, countries: Country[]): RGB {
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
        return hs(mix(hexToRgb(countries[t].colour), [255, 255, 255], 0.12), 0.35);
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

  fills(mode: BaseMode, year: number) {
    const key = `${mode}:${mode === "political" ? year : 0}`;
    if (this.fillCache?.key === key) return this.fillCache;
    const territory = this.territory(year);
    const countries = this.idx.p.entities.countries;
    const water = new Map<string, Path2D>();
    const land = new Map<string, Path2D>();
    const m = this.idx.p.map;
    for (let c = 0; c < this.idx.n; c++) {
      const col = this.cellColour(c, mode, territory, countries);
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
    const E = map.edges, V = map.vertices;
    const path = new Path2D();
    const byCountry = new Map<number, Path2D>();
    const band = new Map<number, Path2D>();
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
      const x1 = V[E[i + 2] * 2], y1 = V[E[i + 2] * 2 + 1], x2 = V[E[i + 3] * 2], y2 = V[E[i + 3] * 2 + 1];
      const bothLand = map.water[a] === 0 && map.water[b] === 0;
      if (bothLand && ta >= 0 && tb >= 0) {
        path.moveTo(x1, y1);
        path.lineTo(x2, y2);
      }
      for (const t of [ta, tb]) {
        if (t < 0) continue;
        const p = get(byCountry, t);
        p.moveTo(x1, y1);
        p.lineTo(x2, y2);
        if (bothLand) {
          const q = get(band, t);
          q.moveTo(x1, y1);
          q.lineTo(x2, y2);
        }
      }
    }
    const counts = new Map<number, number>();
    for (let c = 0; c < this.idx.n; c++) if (territory[c] >= 0) counts.set(territory[c], (counts.get(territory[c]) || 0) + 1);
    this.borderCache = { key, path, byCountry, band, territory, counts, areas: new Map() };
    return territory;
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
    const s = view.scale;
    const { map } = this.idx.p;
    const sp = map.spacing;
    const zoom = s * sp; // on-screen size of an average cell, in px
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = this.backgroundColour(st.mode);
    ctx.fillRect(0, 0, w, h);
    ctx.setTransform(dpr * s, 0, 0, dpr * s, dpr * view.tx, dpr * view.ty);
    const px = (p: number) => p / s;
    const fills = this.fills(st.mode, st.year);
    const territory = this.territory(st.year);
    const bc = this.borderCache!;
    const countries = this.idx.p.entities.countries;

    for (const [col, path] of fills.water) {
      ctx.fillStyle = col;
      ctx.fill(path);
      ctx.strokeStyle = col;
      ctx.lineWidth = px(0.6);
      ctx.stroke(path);
    }
    // coastal ripples (drawn in the sea; land covers the inner half)
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    const flat = st.mode === "political" || st.mode === "culture" || st.mode === "religion";
    const ripple = flat ? "rgba(60,100,135," : "rgba(225,238,248,";
    for (const [width, alpha] of [[16, 0.07], [9, 0.09], [4, 0.14]] as const) {
      ctx.strokeStyle = `${ripple}${alpha})`;
      ctx.lineWidth = px(width);
      ctx.stroke(this.coast);
    }
    for (const [col, path] of fills.land) {
      ctx.fillStyle = col;
      ctx.fill(path);
      ctx.strokeStyle = col;
      ctx.lineWidth = px(0.6);
      ctx.stroke(path); // hides hairline seams between cells
    }

    // paper grain over everything below the vector layers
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

    if (st.mode === "political" && st.overlays.borders) {
      // atlas-style colour band inside each border
      for (const [cid, band] of bc.band) {
        const c = countries[cid];
        if (!c) continue;
        ctx.save();
        ctx.clip(this.countryArea(cid, st.year));
        ctx.strokeStyle = rgb(...darken(hexToRgb(c.colour), 0.25));
        ctx.globalAlpha = 0.55;
        ctx.lineWidth = px(Math.min(9, Math.max(4, zoom * 0.35)));
        ctx.stroke(band);
        ctx.restore();
      }
    }

    if (st.relationTint && st.mode === "political") {
      ctx.globalAlpha = 0.5;
      for (const [cid, col] of st.relationTint) {
        ctx.fillStyle = col;
        ctx.fill(this.countryArea(cid, st.year));
      }
      ctx.globalAlpha = 1;
    }

    const hoverCountry = st.hoverCell >= 0 && st.hoverSettlement < 0 ? territory[st.hoverCell] : -1;
    if (hoverCountry >= 0 && hoverCountry !== st.selectedCountry) {
      ctx.fillStyle = "rgba(255,255,255,0.18)";
      ctx.fill(this.countryArea(hoverCountry, st.year));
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

    ctx.strokeStyle = "rgba(38,52,66,0.7)";
    ctx.lineWidth = px(1.1);
    ctx.stroke(this.coast);
    ctx.strokeStyle = "rgba(60,90,120,0.6)";
    ctx.lineWidth = px(0.8);
    ctx.stroke(this.lakeShore);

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
      ctx.strokeStyle = "rgba(255,248,235,0.55)";
      ctx.lineWidth = px(3);
      ctx.stroke(this.roadMajor);
      ctx.strokeStyle = "rgba(122,78,46,0.8)";
      ctx.lineWidth = px(1.4);
      ctx.stroke(this.roadMajor);
      if (zoom > 16) {
        ctx.setLineDash([px(3), px(3)]);
        ctx.lineWidth = px(1);
        ctx.strokeStyle = "rgba(122,78,46,0.65)";
        ctx.stroke(this.roadMinor);
        ctx.setLineDash([]);
      }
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
    if (st.hoverCell >= 0 && st.mode !== "political") {
      const p = new Path2D();
      this.addPoly(p, st.hoverCell);
      ctx.strokeStyle = "rgba(255,255,255,0.9)";
      ctx.lineWidth = px(1.5);
      ctx.stroke(p);
    }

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

    // scale bar and north arrow
    drawScale(ctx, w, h, s);

    if (!st.overlays.labels) return;
    ctx.textBaseline = "middle";
    ctx.lineJoin = "round";

    // country labels (political mode)
    if (st.mode === "political") {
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
        ctx.fillStyle = cid === st.selectedCountry ? "#7a1a10" : rgb(...darken(hexToRgb(c.colour), 0.62));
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
        break;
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
