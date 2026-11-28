// World market price indices over time (100 = year 1), log scale.
// Lines with a crosshair readout, toggleable legend, shock markers linked to the
// events that caused them, and a table view of every sample.
import { useEffect, useMemo, useRef, useState } from "react";
import type { PriceHistory } from "../types";
import { useNav } from "./common";

// fixed slot order: a series keeps its colour whichever others are hidden
export const PRICE_GOODS: { key: string; label: string; colour: string }[] = [
  { key: "overall", label: "Overall", colour: "var(--series-1)" },
  { key: "grain", label: "Grain", colour: "var(--series-2)" },
  { key: "iron", label: "Iron", colour: "var(--series-3)" },
  { key: "luxuries", label: "Luxuries", colour: "var(--series-4)" },
  { key: "precious", label: "Precious metals", colour: "var(--series-5)" },
];

const H = 190, M = { l: 38, r: 10, t: 10, b: 34 };

function useWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [w, setW] = useState(360);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(240, Math.floor(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w] as const;
}

export default function PriceChart({ data }: { data: PriceHistory }) {
  const { idx, select } = useNav();
  const [wrapRef, W] = useWidth<HTMLDivElement>();
  const [hidden, setHidden] = useState<Set<string>>(new Set());
  const [cursor, setCursor] = useState<number | null>(null);
  const [table, setTable] = useState(false);
  const goods = PRICE_GOODS.filter((g) => data.series[g.key]);
  const shown = goods.filter((g) => !hidden.has(g.key));
  const years = data.years;
  const x0 = years[0], x1 = years[years.length - 1];

  const { lo, hi, ticks } = useMemo(() => {
    let lo = Infinity, hi = -Infinity;
    for (const g of shown) for (const v of data.series[g.key]) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
    if (!isFinite(lo)) { lo = 50; hi = 200; }
    lo = Math.min(lo, 90); hi = Math.max(hi, 110);
    const ticks: number[] = [];
    let step = 2;
    while (Math.log(hi / lo) / Math.log(step) > 5) step *= 2;
    for (let t = 100; t >= lo / step; t /= step) if (t >= lo * 0.98) ticks.unshift(t);
    for (let t = 100 * step; t <= hi * 1.02; t *= step) ticks.push(t);
    return { lo, hi, ticks };
  }, [shown, data]);

  const sx = (y: number) => M.l + ((y - x0) / Math.max(1, x1 - x0)) * (W - M.l - M.r);
  const sy = (v: number) => M.t + (1 - Math.log(v / lo) / Math.log(hi / lo)) * (H - M.t - M.b);
  const path = (vals: number[]) => vals.map((v, i) => `${i ? "L" : "M"}${sx(years[i]).toFixed(1)},${sy(v).toFixed(1)}`).join("");
  const fmt = (v: number) => (v >= 1000 ? `${Math.round(v / 100) / 10}k` : v >= 100 ? `${Math.round(v)}` : v.toFixed(v >= 10 ? 0 : 1));

  const onMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const yr = x0 + ((e.clientX - r.left - M.l) / Math.max(1, W - M.l - M.r)) * (x1 - x0);
    let best = 0;
    for (let i = 1; i < years.length; i++) if (Math.abs(years[i] - yr) < Math.abs(years[best] - yr)) best = i;
    setCursor(best);
  };
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    const step = e.shiftKey ? 10 : 1;
    setCursor((c) => Math.max(0, Math.min(years.length - 1, (c ?? years.length - 1) + (e.key === "ArrowRight" ? step : -step))));
  };
  const toggle = (k: string) => setHidden((h) => {
    const n = new Set(h);
    if (n.has(k)) n.delete(k); else if (goods.length - n.size > 1) n.add(k);
    return n;
  });

  const shocks = data.shocks.filter((s) => !hidden.has(s.good));
  const cx = cursor !== null ? sx(years[cursor]) : 0;
  const readout = cursor !== null ? [...shown].sort((a, b) => data.series[b.key][cursor] - data.series[a.key][cursor]) : [];

  return (
    <div className="price-chart" ref={wrapRef}>
      <div className="chart-head">
        <div className="chart-legend" role="group" aria-label="Goods shown">
          {goods.map((g) => (
            <button key={g.key} type="button" className="legend-toggle" aria-pressed={!hidden.has(g.key)} onClick={() => toggle(g.key)}>
              <i style={{ background: g.colour }} aria-hidden="true" />{g.label}
            </button>
          ))}
        </div>
        <button type="button" className="text-btn" aria-pressed={table} onClick={() => setTable(!table)}>{table ? "Chart" : "Table"}</button>
      </div>
      {table ? (
        <div className="chart-table-wrap" tabIndex={0} aria-label="Price index table">
          <table className="chart-table">
            <thead><tr><th scope="col">Year</th>{goods.map((g) => <th key={g.key} scope="col">{g.label}</th>)}</tr></thead>
            <tbody>{years.map((y, i) => (
              <tr key={y}><th scope="row">{y}</th>{goods.map((g) => <td key={g.key}>{fmt(data.series[g.key][i])}</td>)}</tr>
            ))}</tbody>
          </table>
        </div>
      ) : (
        <div style={{ position: "relative" }}>
          <svg width={W} height={H} role="img" tabIndex={0} onKeyDown={onKey} onFocus={() => cursor === null && setCursor(years.length - 1)}
            aria-label={`Price index from ${x0} to ${x1}, 100 = year 1, log scale. Today: ${shown.map((g) => `${g.label} ${fmt(data.series[g.key][years.length - 1])}`).join(", ")}. Use left and right arrows to read values.`}
            onPointerMove={onMove} onPointerLeave={() => setCursor(null)}>
            {ticks.map((t) => (
              <g key={t}>
                <line x1={M.l} x2={W - M.r} y1={sy(t)} y2={sy(t)} className={t === 100 ? "grid base" : "grid"} />
                <text x={M.l - 6} y={sy(t) + 4} className="tick" textAnchor="end">{fmt(t)}</text>
              </g>
            ))}
            {idx.p.eras.slice(1).map((e) => (
              <g key={e.key}>
                <line x1={sx(e.start)} x2={sx(e.start)} y1={M.t} y2={H - M.b} className="grid era" />
              </g>
            ))}
            {[x0, Math.round((x0 + x1) / 2), x1].map((y, i) => (
              <text key={y} x={sx(y)} y={H - M.b + 14} className="tick" textAnchor={i === 0 ? "start" : i === 2 ? "end" : "middle"}>{y}</text>
            ))}
            {shown.map((g) => <path key={g.key} d={path(data.series[g.key])} fill="none" stroke={g.colour} strokeWidth={2} strokeLinejoin="round" />)}
            {shocks.map((s, i) => {
              const g = PRICE_GOODS.find((x) => x.key === s.good);
              const label = `${s.year}: ${g?.label ?? s.good} ${s.change > 0 ? "+" : ""}${Math.round(s.change * 100)}%${s.event >= 0 ? ` · ${idx.name("event", s.event)}` : ""}`;
              return (
                <g key={i} className={`shock ${s.event >= 0 ? "linked" : ""}`} onClick={() => s.event >= 0 && select({ kind: "event", id: s.event })}>
                  <title>{label}</title>
                  <circle cx={sx(s.year)} cy={H - M.b + 24} r={8} fill="transparent" />
                  <path d={s.change > 0 ? `M${sx(s.year) - 4},${H - M.b + 27} L${sx(s.year) + 4},${H - M.b + 27} L${sx(s.year)},${H - M.b + 20} Z`
                    : `M${sx(s.year) - 4},${H - M.b + 21} L${sx(s.year) + 4},${H - M.b + 21} L${sx(s.year)},${H - M.b + 28} Z`}
                    fill={g?.colour ?? "var(--muted)"} stroke="var(--surface)" strokeWidth={1} />
                </g>
              );
            })}
            {cursor !== null && (
              <g pointerEvents="none">
                <line x1={cx} x2={cx} y1={M.t} y2={H - M.b} className="crosshair" />
                {shown.map((g) => <circle key={g.key} cx={cx} cy={sy(data.series[g.key][cursor])} r={4} fill={g.colour} stroke="var(--surface)" strokeWidth={2} />)}
              </g>
            )}
          </svg>
          {cursor !== null && (
            <div className="chart-tip floating" role="status" style={cx > W / 2 ? { right: W - cx + 10 } : { left: cx + 10 }}>
              <div className="chart-tip-year">{years[cursor]} {idx.p.calendar}</div>
              {readout.map((g) => (
                <div key={g.key} className="chart-tip-row"><i style={{ background: g.colour }} aria-hidden="true" /><b>{fmt(data.series[g.key][cursor])}</b><span>{g.label}</span></div>
              ))}
            </div>
          )}
        </div>
      )}
      <p className="muted small" style={{ marginTop: 4 }}>Index, 100 = prices in year 1 · log scale · ▲▼ mark price shocks (click to open the cause)</p>
    </div>
  );
}
