// Population pyramid: men left, women right, five-year bands; the dents are numbered and explained by the
// wars, famines and plagues that made them. Hover a band for its numbers, or switch to the table.
import { useState } from "react";
import type { CountryDemographics } from "../../types";
import { fmtPop } from "../../world";
import { EntityLink } from "../common";

const ROW = 12, GAP = 2, MID = 46, W = 440, TOP = 4, AXIS = 22;

function bandOf(age: number) {
  return Math.min(17, Math.floor(age / 5));
}

export default function Pyramid({ d }: { d: CountryDemographics }) {
  const [hover, setHover] = useState<number | null>(null);
  const [table, setTable] = useState(false);
  const bands = d.pyramid;
  const max = Math.max(1, ...bands.map(([, m, f]) => Math.max(m, f)));
  const half = (W - MID) / 2;
  const scale = (v: number) => (v / max) * (half - 6);
  const H = TOP + bands.length * (ROW + GAP) + AXIS;
  // rows touched by each note (a war marks the generation that fought; a famine or plague the cohort it struck)
  const marks = new Map<number, number>();
  d.pyramid_notes.forEach((n, i) => {
    if (n.kind === "war") {
      for (let a = n.age + 18; a <= n.age + 40; a += 5) if (!marks.has(bandOf(a))) marks.set(bandOf(a), i + 1);
    } else if (!marks.has(bandOf(n.age))) marks.set(bandOf(n.age), i + 1);
  });
  const rows = bands.map((b, i) => ({ b, i, y: TOP + (bands.length - 1 - i) * (ROW + GAP) }));
  const tick = [0, max / 2, max];
  const barPath = (x0: number, len: number, y: number, left: boolean) => {
    const r = Math.min(4, len, ROW / 2);
    if (len <= 0.5) return "";
    if (left) {
      const x1 = x0 - len;
      return `M${x0},${y} H${x1 + r} Q${x1},${y} ${x1},${y + r} V${y + ROW - r} Q${x1},${y + ROW} ${x1 + r},${y + ROW} H${x0} Z`;
    }
    const x1 = x0 + len;
    return `M${x0},${y} H${x1 - r} Q${x1},${y} ${x1},${y + r} V${y + ROW - r} Q${x1},${y + ROW} ${x1 - r},${y + ROW} H${x0} Z`;
  };
  const hv = hover !== null ? bands[hover] : null;
  return (
    <div className="pyramid">
      <div className="chart-head">
        <div className="legend-inline small">
          <span><span className="swatch" style={{ background: "var(--series-1)" }} />Men</span>
          <span><span className="swatch" style={{ background: "var(--series-2)" }} />Women</span>
        </div>
        <button type="button" className="text-btn" aria-pressed={table} onClick={() => setTable(!table)}>{table ? "Chart" : "Table"}</button>
      </div>
      {table ? (
        <div className="chart-table-wrap" tabIndex={0} aria-label="Population by age">
          <table className="chart-table">
            <thead><tr><th>Age</th><th>Men</th><th>Women</th></tr></thead>
            <tbody>{[...bands].reverse().map(([a, m, f]) => <tr key={a}><td>{a}</td><td>{m.toLocaleString()}</td><td>{f.toLocaleString()}</td></tr>)}</tbody>
          </table>
        </div>
      ) : (
        <div className="pyramid-plot" onMouseLeave={() => setHover(null)}>
          <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Population by age and sex; median age ${d.median_age}`}>
            {tick.map((t, k) => (
              <g key={k}>
                <line x1={half - scale(t)} x2={half - scale(t)} y1={TOP} y2={H - AXIS} className="grid" />
                <line x1={half + MID + scale(t)} x2={half + MID + scale(t)} y1={TOP} y2={H - AXIS} className="grid" />
                <text x={half - scale(t)} y={H - 6} textAnchor={k === 2 ? "start" : k === 0 ? "end" : "middle"} className="axis-label">{fmtPop(t)}</text>
                <text x={half + MID + scale(t)} y={H - 6} textAnchor={k === 2 ? "end" : k === 0 ? "start" : "middle"} className="axis-label">{fmtPop(t)}</text>
              </g>
            ))}
            {rows.map(({ b: [label, m, f], i, y }) => (
              <g key={label} className={hover === i ? "hovered" : ""}>
                <path d={barPath(half, scale(m), y, true)} fill="var(--series-1)" opacity={hover === null || hover === i ? 1 : 0.55} />
                <path d={barPath(half + MID, scale(f), y, false)} fill="var(--series-2)" opacity={hover === null || hover === i ? 1 : 0.55} />
                <text x={half + MID / 2} y={y + ROW - 3.5} textAnchor="middle" className="axis-label">{label}</text>
                {marks.has(i) && <text x={W - 2} y={y + ROW - 3.5} textAnchor="end" className="pyramid-num">{marks.get(i)}</text>}
                <rect x={0} y={y - GAP / 2} width={W} height={ROW + GAP} fill="transparent"
                  onMouseEnter={() => setHover(i)} onFocus={() => setHover(i)} tabIndex={-1} />
              </g>
            ))}
          </svg>
          {hv && hover !== null && (
            <div className="chart-tip" style={{ top: `${((TOP + (bands.length - 1 - hover) * (ROW + GAP)) / H) * 100}%` }}>
              <b>Ages {hv[0]}</b>
              <div><span className="swatch" style={{ background: "var(--series-1)" }} />Men {hv[1].toLocaleString()}</div>
              <div><span className="swatch" style={{ background: "var(--series-2)" }} />Women {hv[2].toLocaleString()}</div>
              {marks.has(hover) && <div className="muted">See note {marks.get(hover)}</div>}
            </div>
          )}
        </div>
      )}
      {d.pyramid_notes.length > 0 && (
        <ol className="pyramid-notes small">
          {d.pyramid_notes.map((n, i) => (
            <li key={i}><b>{i + 1}</b>{" "}
              {n.kind === "births" && <>Few people aged about {n.age}: they were born during <EntityLink kind="event" id={n.event} />.</>}
              {n.kind === "deaths" && <>Everyone over {n.age} lived through <EntityLink kind="event" id={n.event} />, which thinned every generation.</>}
              {n.kind === "war" && <>Men aged {n.age + 18}–{n.age + 40} are fewer: their generation fought in <EntityLink kind="event" id={n.event} />.</>}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
