// Small chart and table pieces for the Economy tab. Bars are HTML so labels stay crisp and
// every value is also printed next to its mark (identity never rests on colour alone).
import { ReactNode, useMemo, useState } from "react";
import type { SectorKey } from "../../types";
import { EntityLink, Flag, useNav } from "../common";

export const SECTOR_COLOUR: Record<SectorKey, string> = {
  agriculture: "var(--series-1)", extraction: "var(--series-2)", manufacturing: "var(--series-3)",
  trade: "var(--series-4)", services: "var(--series-5)", military: "var(--series-6)",
};

export function fmtMoney(v: number): string {
  const a = Math.abs(v), s = v < 0 ? "−" : "";
  if (a < 0.005) return "0";
  if (a >= 1e12) return `${s}${(a / 1e12).toFixed(a >= 1e13 ? 0 : 1)} tn`;
  if (a >= 1e9) return `${s}${(a / 1e9).toFixed(a >= 1e10 ? 0 : 1)} bn`;
  if (a >= 1e6) return `${s}${(a / 1e6).toFixed(a >= 1e7 ? 0 : 1)} m`;
  if (a >= 1e4) return `${s}${Math.round(a / 1e3)}k`;
  return `${s}${a >= 100 ? Math.round(a).toLocaleString() : a.toFixed(a >= 10 ? 0 : 2)}`;
}

export function sentence(s: string): string {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

export function fmtPct(v: number, digits = 0): string {
  return `${(v * 100).toFixed(digits)}%`;
}

export function fmtSigned(v: number, digits = 1): string {
  return `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(digits)}`;
}

/** The reference money every value is expressed in. */
export function useMoney() {
  const { idx } = useNav();
  const E = idx.p.economy!;
  const ref = idx.country(E.reference);
  return { currency: ref?.currency || "units", refCountry: E.reference };
}

export function CountryName({ id, flag = true }: { id: number; flag?: boolean }) {
  const { idx } = useNav();
  const c = idx.country(id);
  return (
    <span className="econ-country">
      {flag && c && <Flag flag={c.flag} size={20} />}
      <EntityLink kind="country" id={id} />
    </span>
  );
}

/** One 100% bar split into parts, with a legend that repeats every value. */
export function StackedBar({ parts, label, legend = true, height = 14 }: {
  parts: { key: string; label: string; value: number; colour: string }[]; label: string; legend?: boolean; height?: number;
}) {
  const total = parts.reduce((a, p) => a + Math.max(0, p.value), 0) || 1;
  const shown = parts.filter((p) => p.value > 0);
  return (
    <div className="stacked">
      <div className="stacked-bar" style={{ height }} role="img"
        aria-label={`${label}: ${shown.map((p) => `${p.label} ${Math.round((p.value / total) * 100)}%`).join(", ")}`}>
        {shown.map((p) => (
          <span key={p.key} style={{ width: `${(p.value / total) * 100}%`, background: p.colour }}
            title={`${p.label}: ${((p.value / total) * 100).toFixed(1)}%`} />
        ))}
      </div>
      {legend && (
        <div className="stacked-legend">
          {shown.map((p) => (
            <span key={p.key}><i style={{ background: p.colour }} aria-hidden="true" />{p.label} <b>{Math.round((p.value / total) * 100)}%</b></span>
          ))}
        </div>
      )}
    </div>
  );
}

/** Horizontal bars for one measure, each labelled with its value. */
export function BarList({ rows, max }: { rows: { key: string | number; label: ReactNode; value: number; display: string; colour?: string; title?: string }[]; max?: number }) {
  const top = max ?? Math.max(1e-9, ...rows.map((r) => Math.abs(r.value)));
  return (
    <div className="bar-list">
      {rows.map((r) => (
        <div className="bar-row" key={r.key} title={r.title}>
          <div className="bar-label">{r.label}</div>
          <div className="bar-track" aria-hidden="true"><span style={{ width: `${Math.max(1.5, (Math.abs(r.value) / top) * 100)}%`, background: r.colour }} /></div>
          <div className="bar-value">{r.display}</div>
        </div>
      ))}
    </div>
  );
}

/** Bars either side of zero: surplus (blue) right, deficit (red) left. Signs are printed too. */
export function DivergingBars({ rows, posLabel, negLabel }: {
  rows: { key: string | number; label: ReactNode; value: number; display: string }[]; posLabel: string; negLabel: string;
}) {
  const top = Math.max(1e-9, ...rows.map((r) => Math.abs(r.value)));
  return (
    <div className="div-bars">
      <div className="div-legend" aria-hidden="true">
        <span><i style={{ background: "var(--div-neg)" }} />{negLabel}</span>
        <span><i style={{ background: "var(--div-pos)" }} />{posLabel}</span>
      </div>
      {rows.map((r) => {
        const w = (Math.abs(r.value) / top) * 50;
        return (
          <div className="div-row" key={r.key}>
            <div className="bar-label">{r.label}</div>
            <div className="div-track" aria-hidden="true">
              <span className="div-axis" />
              <span className="div-bar" style={r.value >= 0 ? { left: "50%", width: `${w}%`, background: "var(--div-pos)" }
                : { right: "50%", width: `${w}%`, background: "var(--div-neg)" }} />
            </div>
            <div className="bar-value">{r.display}</div>
          </div>
        );
      })}
    </div>
  );
}

/** Two bars per row from a shared centre line: left (red) and right (blue), both values printed. */
export function ButterflyBars({ rows, leftLabel, rightLabel }: {
  rows: { key: string | number; label: ReactNode; left: number; right: number }[]; leftLabel: string; rightLabel: string;
}) {
  const top = Math.max(1e-9, ...rows.flatMap((r) => [r.left, r.right]));
  return (
    <div className="div-bars">
      <div className="div-legend" aria-hidden="true">
        <span><i style={{ background: "var(--div-neg)" }} />{leftLabel}</span>
        <span><i style={{ background: "var(--div-pos)" }} />{rightLabel}</span>
      </div>
      {rows.map((r) => (
        <div className="div-row butterfly" key={r.key}>
          <div className="bar-label">{r.label}</div>
          <div className="bar-value left">{fmtMoney(r.left)}</div>
          <div className="div-track" aria-hidden="true">
            <span className="div-axis" />
            <span className="div-bar" style={{ right: "50%", width: `${(r.left / top) * 50}%`, background: "var(--div-neg)" }} />
            <span className="div-bar" style={{ left: "50%", width: `${(r.right / top) * 50}%`, background: "var(--div-pos)" }} />
          </div>
          <div className="bar-value">{fmtMoney(r.right)}</div>
        </div>
      ))}
    </div>
  );
}

export interface Column<T> {
  key: string; label: string; value: (row: T) => number | string; render?: (row: T) => ReactNode;
  align?: "left" | "right"; width?: number | string; title?: string;
}

/** Sortable table: click a column heading to sort (again to reverse). */
export function SortTable<T>({ rows, columns, initial, rowKey, onRow, selected, caption }: {
  rows: T[]; columns: Column<T>[]; initial: string; rowKey: (row: T) => string | number; onRow?: (row: T) => void;
  selected?: string | number | null; caption: string;
}) {
  const [sort, setSort] = useState<{ key: string; desc: boolean }>({ key: initial, desc: true });
  const sorted = useMemo(() => {
    const col = columns.find((c) => c.key === sort.key) ?? columns[0];
    return [...rows].sort((a, b) => {
      const va = col.value(a), vb = col.value(b);
      const cmp = typeof va === "number" && typeof vb === "number" ? va - vb : String(va).localeCompare(String(vb));
      return sort.desc ? -cmp : cmp;
    });
  }, [rows, columns, sort]);
  return (
    <div className="econ-table-wrap">
      <table className="econ-table">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c.key} scope="col" style={{ width: c.width, textAlign: c.align ?? "left" }} title={c.title}
                aria-sort={sort.key === c.key ? (sort.desc ? "descending" : "ascending") : "none"}>
                <button type="button" onClick={() => setSort((s) => ({ key: c.key, desc: s.key === c.key ? !s.desc : typeof rows[0] !== "undefined" && typeof c.value(rows[0]) === "number" }))}>
                  {c.label}{sort.key === c.key ? (sort.desc ? " ↓" : " ↑") : ""}
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sorted.map((r) => {
            const k = rowKey(r);
            return (
              <tr key={k} className={`${onRow ? "clickable" : ""} ${selected === k ? "selected" : ""}`}
                onClick={onRow ? () => onRow(r) : undefined}>
                {columns.map((c) => (
                  <td key={c.key} style={{ textAlign: c.align ?? "left" }}>{c.render ? c.render(r) : String(c.value(r))}</td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function PriceTag({ index }: { index: number }) {
  const pct = Math.round((index - 1) * 100);
  const cls = pct >= 15 ? "dear" : pct <= -15 ? "cheap" : "";
  return <span className={`price-tag ${cls}`}>{index.toFixed(2)}<small>{pct === 0 ? "" : ` (${pct > 0 ? "+" : "−"}${Math.abs(pct)}%)`}</small></span>;
}
