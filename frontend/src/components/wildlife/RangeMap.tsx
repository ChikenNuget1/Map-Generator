// A small range map for a species: land in neutral tones, today's range in colour and range lost
// since earlier times in a faded warm tone, cropped to where the species lives.
import { useEffect, useRef, useState } from "react";
import type { Species } from "../../types";
import { useNav } from "../common";
import { runsToCells } from "./labels";

export default function RangeMap({ sp, theme }: { sp: Species; theme: string }) {
  const { idx } = useNav();
  const wrap = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [w, setW] = useState(360);

  useEffect(() => {
    const el = wrap.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(200, Math.floor(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    const cv = canvas.current;
    if (!cv) return;
    const m = idx.p.map;
    const pts = m.points, V = m.vertices;
    const historic = runsToCells(sp.range);
    const current = new Set(sp.current ? runsToCells(sp.current) : sp.status === "EX" ? [] : historic);
    const lost = historic.filter((c) => !current.has(c));
    // crop to the range, with a margin and a minimum extent so small ranges keep their context
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const c of historic) {
      const x = pts[c * 2], y = pts[c * 2 + 1];
      if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
    }
    if (!isFinite(x0)) { x0 = 0; y0 = 0; x1 = m.width; y1 = m.height; }
    const minW = m.width * 0.28;
    let bw = Math.max(minW, (x1 - x0) * 1.3), bh = Math.max(minW * (m.height / m.width), (y1 - y0) * 1.3);
    const aspect = Math.min(1.1, Math.max(0.45, bh / bw));
    bh = Math.max(bh, bw * aspect);
    bw = Math.max(bw, bh / aspect);
    const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
    const bx = Math.max(0, Math.min(m.width - bw, cx - bw / 2)), by = Math.max(0, Math.min(m.height - bh, cy - bh / 2));
    const H = Math.round(w * (bh / bw));
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    cv.width = Math.round(w * dpr);
    cv.height = Math.round(H * dpr);
    cv.style.width = `${w}px`;
    cv.style.height = `${H}px`;
    const ctx = cv.getContext("2d")!;
    const k = (w / bw) * dpr;
    ctx.setTransform(k, 0, 0, k, -bx * k, -by * k);
    const css = getComputedStyle(document.documentElement);
    const col = (name: string, fallback: string) => css.getPropertyValue(name).trim() || fallback;
    ctx.fillStyle = col("--range-water", "#c9d8e2");
    ctx.fillRect(bx, by, bw, bh);
    const land = new Path2D(), here = new Path2D(), gone = new Path2D(), sea = new Path2D();
    const lostSet = new Set(lost);
    const poly = (path: Path2D, c: number) => {
      const p = m.polygons[c];
      path.moveTo(V[p[0] * 2], V[p[0] * 2 + 1]);
      for (let i = 1; i < p.length; i++) path.lineTo(V[p[i] * 2], V[p[i] * 2 + 1]);
      path.closePath();
    };
    const pad = m.spacing * 2;
    for (let c = 0; c < idx.n; c++) {
      const x = pts[c * 2], y = pts[c * 2 + 1];
      if (x < bx - pad || x > bx + bw + pad || y < by - pad || y > by + bh + pad) continue;
      const water = m.water[c] !== 0;
      if (current.has(c)) poly(water ? sea : here, c);
      else if (lostSet.has(c)) poly(gone, c);
      else if (!water) poly(land, c);
    }
    ctx.fillStyle = col("--range-land", "#e6dfcf");
    ctx.fill(land);
    ctx.strokeStyle = col("--range-land", "#e6dfcf");
    ctx.lineWidth = 0.8 / (k / dpr);
    ctx.stroke(land);
    for (const [path, name, fb] of [[gone, "--range-lost", "#e3a58c"], [here, "--range-current", "#3f8f5a"], [sea, "--range-sea", "#3c7fb0"]] as const) {
      ctx.fillStyle = col(name, fb);
      ctx.fill(path);
      ctx.strokeStyle = col(name, fb);
      ctx.stroke(path);
    }
  }, [sp, w, theme, idx]);

  const marine = sp.landmass < 0;
  const hasLost = sp.status === "EX" || (sp.current !== null && sp.current !== undefined);
  return (
    <figure className="range-map" ref={wrap}>
      <canvas ref={canvas} role="img" aria-label={`Range map of the ${sp.name}${hasLost ? ", showing range lost over time" : ""}`} />
      <figcaption className="range-legend">
        {sp.status !== "EX" && <span><i style={{ background: marine ? "var(--range-sea)" : "var(--range-current)" }} />Range today</span>}
        {hasLost && <span><i style={{ background: "var(--range-lost)" }} />{sp.status === "EX" ? "Former range" : "Lost since earlier times"}</span>}
      </figcaption>
    </figure>
  );
}
