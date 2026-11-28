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
  hoverCell: number; relationTint: Map<number, string> | null;
}

type RGB = [number, number, number];

const OCEAN_SHALLOW: RGB = [120, 154, 178];
const OCEAN_DEEP: RGB = [62, 94, 124];
const POL_OCEAN: RGB = [176, 199, 212];
const UNCLAIMED: RGB = [228, 222, 206];

function ramp(stops: [number, RGB][], v: number): RGB {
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

const ELEV: [number, RGB][] = [[0, [104, 150, 92]], [250, [160, 180, 104]], [700, [214, 199, 136]],
  [1400, [186, 140, 90]], [2400, [140, 106, 80]], [3600, [214, 208, 200]], [5000, [246, 246, 246]]];
const TEMP: [number, RGB][] = [[-18, [59, 91, 165]], [-2, [143, 181, 216]], [10, [238, 230, 180]],
  [20, [229, 154, 85]], [30, [184, 64, 45]]];
const PRECIP: [number, RGB][] = [[0, [201, 164, 106]], [350, [227, 215, 160]], [900, [143, 191, 116]],
  [1800, [60, 143, 106]], [3200, [43, 95, 140]]];

export function paletteColour(i: number): RGB {
  const h = (i * 0.61803398875 + 0.13) % 1;
  const s = 0.42, l = 0.66;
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
  fillCache: { key: string; groups: [string, Path2D][] } | null = null;
  borderCache: { key: string; path: Path2D; byCountry: Map<number, Path2D>; territory: Int32Array;
    counts: Map<number, number>; areas: Map<number, Path2D> } | null = null;
  labelCache: { key: string; labels: Map<number, number> } | null = null;
  maxFlux = 1;
  grid: Map<string, number[]> = new Map();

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
    // rivers: per-segment width buckets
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
    if (w === 1) {
      if (mode === "political" || mode === "culture" || mode === "religion") return POL_OCEAN;
      return mix(OCEAN_SHALLOW, OCEAN_DEEP, Math.min(1, -elev / 4500));
    }
    if (w === 2) return mode === "political" ? [160, 190, 206] : [122, 160, 186];
    const hs = (col: RGB, k: number): RGB => {
      const f = 1 + (shade - 0.5) * k;
      return [col[0] * f, col[1] * f, col[2] * f];
    };
    switch (mode) {
      case "physical":
        return hs(hexToRgb(this.idx.p.biomes[m.biome[c]].color), 0.9);
      case "political": {
        const t = territory[c];
        if (t < 0) return hs(UNCLAIMED, 0.3);
        return hs(hexToRgb(countries[t].colour), 0.3);
      }
      case "culture":
      case "religion": {
        const sid = m.catchment[c];
        if (sid < 0) return hs(UNCLAIMED, 0.3);
        const s = this.idx.settlement(sid);
        return hs(paletteColour(mode === "culture" ? s.culture : s.religion + 7), 0.3);
      }
      case "elevation":
        return hs(ramp(ELEV, elev), 0.7);
      case "temperature":
        return ramp(TEMP, m.temperature[c]);
      case "precipitation":
        return ramp(PRECIP, m.precipitation[c]);
    }
  }

  fills(mode: BaseMode, year: number): [string, Path2D][] {
    const key = `${mode}:${mode === "political" ? year : 0}`;
    if (this.fillCache?.key === key) return this.fillCache.groups;
    const territory = this.territory(year);
    const countries = this.idx.p.entities.countries;
    const groups = new Map<string, Path2D>();
    for (let c = 0; c < this.idx.n; c++) {
      const col = this.cellColour(c, mode, territory, countries);
      const k = rgb(Math.round(col[0] / 4) * 4, Math.round(col[1] / 4) * 4, Math.round(col[2] / 4) * 4);
      let path = groups.get(k);
      if (!path) {
        path = new Path2D();
        groups.set(k, path);
      }
      this.addPoly(path, c);
    }
    this.fillCache = { key, groups: [...groups.entries()] };
    return this.fillCache.groups;
  }

  territory(year: number): Int32Array {
    const key = `t:${year}`;
    if (this.borderCache?.key === key) return this.borderCache.territory;
    const territory = this.idx.territoryAt(year);
    const { map } = this.idx.p;
    const E = map.edges, V = map.vertices;
    const path = new Path2D();
    const byCountry = new Map<number, Path2D>();
    for (let i = 0; i < E.length; i += 4) {
      const a = E[i], b = E[i + 1];
      const ta = territory[a], tb = territory[b];
      if (ta === tb) continue;
      if (map.water[a] !== 0 && map.water[b] !== 0) continue;
      const x1 = V[E[i + 2] * 2], y1 = V[E[i + 2] * 2 + 1], x2 = V[E[i + 3] * 2], y2 = V[E[i + 3] * 2 + 1];
      if (map.water[a] === 0 && map.water[b] === 0 && ta >= 0 && tb >= 0) {
        path.moveTo(x1, y1);
        path.lineTo(x2, y2);
      }
      for (const t of [ta, tb]) {
        if (t < 0) continue;
        let p = byCountry.get(t);
        if (!p) {
          p = new Path2D();
          byCountry.set(t, p);
        }
        p.moveTo(x1, y1);
        p.lineTo(x2, y2);
      }
    }
    const counts = new Map<number, number>();
    for (let c = 0; c < this.idx.n; c++) if (territory[c] >= 0) counts.set(territory[c], (counts.get(territory[c]) || 0) + 1);
    this.borderCache = { key, path, byCountry, territory, counts, areas: new Map() };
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

  // ------------------------------------------------------------ drawing
  draw(ctx: CanvasRenderingContext2D, w: number, h: number, dpr: number, view: View, st: RenderState) {
    const s = view.scale;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = "#3e5e7c";
    ctx.fillRect(0, 0, w, h);
    ctx.setTransform(dpr * s, 0, 0, dpr * s, dpr * view.tx, dpr * view.ty);
    for (const [col, path] of this.fills(st.mode, st.year)) {
      ctx.fillStyle = col;
      ctx.fill(path);
      ctx.strokeStyle = col;
      ctx.lineWidth = 0.6 / s;
      ctx.stroke(path); // hides hairline seams between cells
    }
    const px = (p: number) => p / s;
    const territory = this.territory(st.year);
    const { map } = this.idx.p;

    if (st.relationTint && st.mode === "political") {
      ctx.globalAlpha = 0.55;
      for (const [cid, col] of st.relationTint) {
        ctx.fillStyle = col;
        ctx.fill(this.countryArea(cid, st.year));
      }
      ctx.globalAlpha = 1;
    }

    if (st.selectedCountry >= 0) {
      ctx.fillStyle = "rgba(255,248,225,0.28)";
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
        ctx.fillStyle = "rgba(255,240,180,0.3)";
        ctx.fill(p);
      }
    }

    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    ctx.strokeStyle = "rgba(40,52,64,0.75)";
    ctx.lineWidth = px(1.1);
    ctx.stroke(this.coast);
    ctx.strokeStyle = "rgba(60,90,120,0.6)";
    ctx.lineWidth = px(0.8);
    ctx.stroke(this.lakeShore);

    const sp = map.spacing;
    if (st.overlays.rivers) {
      ctx.strokeStyle = st.mode === "physical" || st.mode === "elevation" ? "#4b77a3" : "rgba(70,110,150,0.8)";
      for (const r of this.riverSegments) {
        ctx.lineWidth = Math.max(px(0.5 + r.width * 0.25), r.width * sp * 0.035);
        ctx.stroke(r.path);
      }
      if (st.selectedFeature >= 0 && this.idx.feature(st.selectedFeature)?.kind === "river") {
        const f = this.idx.feature(st.selectedFeature);
        const p = new Path2D();
        this.smoothLine(p, (f.cells || []).map((c) => this.idx.point(c)));
        ctx.strokeStyle = "#e0a030";
        ctx.lineWidth = px(4);
        ctx.stroke(p);
      }
    }
    if (st.overlays.roads) {
      ctx.strokeStyle = "rgba(110,72,44,0.75)";
      ctx.lineWidth = px(1.4);
      ctx.stroke(this.roadMajor);
      ctx.setLineDash([px(3), px(2.5)]);
      ctx.lineWidth = px(0.9);
      ctx.stroke(this.roadMinor);
      ctx.setLineDash([]);
    }
    if (st.overlays.seaLanes) {
      ctx.strokeStyle = "rgba(225,235,245,0.55)";
      ctx.setLineDash([px(1.5), px(4)]);
      ctx.lineWidth = px(1.1);
      ctx.stroke(this.seaLanes);
      ctx.setLineDash([]);
    }
    if (st.overlays.tradeRoutes || st.highlightRoute >= 0) {
      this.idx.p.map.tradeRoutes.forEach((t, i) => {
        const related = st.highlightRoute === i ||
          (st.selectedCountry >= 0 && (t.exporter === st.selectedCountry || t.importer === st.selectedCountry));
        if (!st.overlays.tradeRoutes && !related) return;
        ctx.strokeStyle = related ? "rgba(214,150,30,0.95)" : "rgba(214,160,60,0.5)";
        ctx.lineWidth = px(related ? 3 : 1.8);
        ctx.setLineDash([px(6), px(3)]);
        ctx.stroke(this.tradePaths[i]);
      });
      ctx.setLineDash([]);
    }
    if (st.overlays.borders) {
      const bc = this.borderCache!;
      ctx.strokeStyle = "rgba(70,48,36,0.85)";
      ctx.lineWidth = px(1.3);
      ctx.stroke(bc.path);
      if (st.selectedCountry >= 0 && bc.byCountry.get(st.selectedCountry)) {
        ctx.strokeStyle = "#8c2f22";
        ctx.lineWidth = px(2.6);
        ctx.stroke(bc.byCountry.get(st.selectedCountry)!);
      }
    }
    if (st.hoverCell >= 0) {
      const p = new Path2D();
      this.addPoly(p, st.hoverCell);
      ctx.strokeStyle = "rgba(255,255,255,0.8)";
      ctx.lineWidth = px(1.2);
      ctx.stroke(p);
    }

    // ---------------------------------------------- screen-space layer
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const toScreen = (x: number, y: number): [number, number] => [x * s + view.tx, y * s + view.ty];
    const placed: [number, number, number, number][] = [];
    const fits = (x: number, y: number, ww: number, hh: number) => {
      if (x < 0 || y < 0 || x + ww > w || y + hh > h) return false;
      for (const r of placed) if (x < r[0] + r[2] && x + ww > r[0] && y < r[1] + r[3] && y + hh > r[1]) return false;
      placed.push([x, y, ww, hh]);
      return true;
    };

    if (st.overlays.resources && s * sp > 14) {
      const colours: Record<string, string> = { food: "#6b8f3a", material: "#8a6a44", metal: "#5d6470", precious: "#c99a2e",
        luxury: "#9a4f8f", energy: "#2f2f2f", strategic: "#a3312a", exotic: "#3a7fa8" };
      for (const [cell, list] of Object.entries(map.resources)) {
        const [x, y] = toScreen(...this.idx.point(Number(cell)));
        if (x < -5 || y < -5 || x > w + 5 || y > h + 5) continue;
        list.forEach((r, i) => {
          const def = this.idx.p.resourceTypes[r];
          if (!def || def.category === "food") return;
          ctx.fillStyle = colours[def.category] || "#555";
          ctx.fillRect(x - 6 + i * 5, y + 5, 4, 4);
        });
      }
    }

    const tiers = this.idx.p.setting.tiers;
    const settlements = this.idx.p.entities.settlements;
    type Mark = { s: Settlement; rank: number; x: number; y: number; capital: boolean; state: number };
    const marks: Mark[] = [];
    if (st.overlays.settlements || st.overlays.ruins) {
      for (const sett of settlements) {
        const owner = this.idx.ownerAt(sett, st.year);
        if (owner === -2) continue;
        const ruined = owner === -3;
        if (ruined && !st.overlays.ruins) continue;
        if (!ruined && !st.overlays.settlements) continue;
        const pop = st.year >= this.idx.p.presentYear ? sett.population : popAt(sett, st.year);
        const tier = ruined ? -1 : tierIndex(tiers, pop, this.idx.p.setting.key);
        const [x, y] = toScreen(sett.x, sett.y);
        if (x < -20 || y < -20 || x > w + 20 || y > h + 20) continue;
        const capital = !ruined && isCapitalAt(this.idx, sett.id, owner, st.year);
        const minTierVisible = s * sp > 30 ? 0 : s * sp > 16 ? 1 : 2;
        if (!capital && tier < minTierVisible && sett.id !== st.selectedSettlement && !ruined) continue;
        if (ruined && s * sp < 20) continue;
        marks.push({ s: sett, rank: capital ? 10 : tier, x, y, capital, state: ruined ? 1 : 0 });
      }
    }
    marks.sort((a, b) => b.rank - a.rank);
    for (const mk of marks) {
      const { x, y } = mk;
      ctx.lineWidth = 1;
      if (mk.state === 1) {
        ctx.strokeStyle = "rgba(60,50,40,0.7)";
        ctx.beginPath();
        ctx.moveTo(x - 3, y - 3); ctx.lineTo(x + 3, y + 3); ctx.moveTo(x + 3, y - 3); ctx.lineTo(x - 3, y + 3);
        ctx.stroke();
        continue;
      }
      const r = mk.capital ? 4.5 : [1.8, 2.4, 3.2, 3.8, 4.4][Math.max(0, Math.min(4, mk.rank))];
      ctx.fillStyle = mk.s.id === st.selectedSettlement ? "#b02a1c" : "#2b2622";
      ctx.strokeStyle = "#f8f3e6";
      if (mk.capital) {
        ctx.beginPath();
        ctx.rect(x - r, y - r, r * 2, r * 2);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = "#f8f3e6";
        ctx.fillRect(x - 1.5, y - 1.5, 3, 3);
      } else {
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.fill();
        if (mk.rank >= 2) ctx.stroke();
      }
      if (mk.s.id === st.selectedSettlement) {
        ctx.strokeStyle = "#b02a1c";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(x, y, r + 5, 0, Math.PI * 2);
        ctx.stroke();
      }
    }

    if (!st.overlays.labels) return;
    ctx.textBaseline = "middle";
    // country labels
    if (st.mode === "political") {
      const labels = this.countryLabels(st.year);
      const countries = this.idx.p.entities.countries;
      for (const [cid, cell] of labels) {
        const c = countries[cid];
        if (!c) continue;
        const cells = this.borderCache!.counts.get(cid) || 0;
        const size = Math.max(10, Math.min(30, Math.sqrt(cells) * sp * s * 0.18));
        if (size < 10.5 && cells < 3) continue;
        const [x, y] = toScreen(...this.idx.point(cell));
        ctx.font = `600 ${size}px "Iowan Old Style", Georgia, serif`;
        const text = c.name.toUpperCase().split("").join(" ");
        const tw = ctx.measureText(text).width;
        if (!fits(x - tw / 2, y - size / 2, tw, size)) continue;
        ctx.lineWidth = 3;
        ctx.strokeStyle = "rgba(248,243,230,0.75)";
        ctx.strokeText(text, x - tw / 2, y);
        ctx.fillStyle = cid === st.selectedCountry ? "#7a2018" : "rgba(52,38,30,0.88)";
        ctx.fillText(text, x - tw / 2, y);
      }
    }
    // settlement labels
    for (const mk of marks) {
      if (mk.state === 1 && s * sp < 40) continue;
      if (!mk.capital && mk.rank < (s * sp > 40 ? 0 : s * sp > 22 ? 1 : 2)) continue;
      const size = mk.capital ? 12.5 : [10, 10.5, 11, 12, 13][Math.max(0, Math.min(4, mk.rank))];
      ctx.font = `${mk.capital || mk.rank >= 3 ? "600 " : ""}${size}px "Iowan Old Style", Georgia, serif`;
      const label = mk.state === 1 ? `${mk.s.name} (ruins)` : mk.s.name;
      const tw = ctx.measureText(label).width;
      const lx = mk.x + 6, ly = mk.y - 1;
      if (!fits(lx, ly - size / 2, tw, size)) continue;
      ctx.lineWidth = 3;
      ctx.strokeStyle = "rgba(248,243,230,0.85)";
      ctx.strokeText(label, lx, ly);
      ctx.fillStyle = mk.state === 1 ? "#6d6256" : "#221d19";
      ctx.fillText(label, lx, ly);
    }
    // physical feature labels
    for (const f of this.idx.p.entities.features) {
      if (!f.name) continue;
      const showMountains = f.kind === "mountain_range" && (st.mode === "physical" || st.mode === "elevation");
      const sea = f.kind === "sea" || f.kind === "ocean" || f.kind === "gulf";
      const cont = f.kind === "continent" && s * sp < 14;
      if (!showMountains && !sea && !cont && !(f.kind === "lake" && s * sp > 18)) continue;
      const [x, y] = toScreen(...this.idx.point(f.label_cell));
      const size = cont ? 20 : f.kind === "ocean" ? 16 : sea ? 13 : 11;
      ctx.font = `italic ${cont ? "600 " : ""}${size}px "Iowan Old Style", Georgia, serif`;
      const text = cont ? f.name.toUpperCase().split("").join(" ") : f.name;
      const tw = ctx.measureText(text).width;
      if (!fits(x - tw / 2, y - size / 2, tw, size)) continue;
      ctx.fillStyle = sea || f.kind === "lake" ? "rgba(225,236,244,0.9)" : cont ? "rgba(60,50,40,0.35)" : "rgba(92,62,40,0.9)";
      if (!sea && !cont) {
        ctx.lineWidth = 2.5;
        ctx.strokeStyle = "rgba(248,243,230,0.6)";
        ctx.strokeText(text, x - tw / 2, y);
      }
      ctx.fillText(text, x - tw / 2, y);
    }
  }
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
