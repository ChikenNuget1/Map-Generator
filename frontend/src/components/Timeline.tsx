import { useMemo, useState } from "react";
import type { Selection } from "../types";
import { useNav } from "./common";
import { EVENT_ICONS } from "./profiles/EventList";

const LANES: Record<string, number> = {
  war: 0, battle: 0, treaty: 0, civil_war: 0, revolt: 0,
  polity_founded: 1, colony_founded: 1, secession: 1, independence: 1, union: 1, successor_state: 1, polity_collapse: 1,
  reform: 1, revolution: 1, coup: 1, imperial_proclamation: 1, succession_crisis: 1, alliance: 1, capital_moved: 1,
  religion_founded: 2, conversion: 2, schism: 2, landmark_built: 2, landmark_rebuilt: 2, industrialisation: 2, trade_pact: 2,
  plague: 3, famine: 3, earthquake: 3, flood: 3, great_fire: 3, beast_incursion: 3, collapse: 3, witch_hunt: 3,
};
const LANE_NAMES = ["Conflict", "Politics", "Culture & economy", "Calamity"];
const LANE_COLOURS = ["#a3312a", "#2f5f8f", "#6b7f3a", "#7a5a3a"];

export default function Timeline({ year, selection }: { year: number; selection: Selection }) {
  const { idx, select, setYear } = useNav();
  const p = idx.p;
  const [minImp, setMinImp] = useState(3);
  const [onlySelected, setOnlySelected] = useState(true);
  const start = Math.min(0, ...p.entities.settlements.map((s) => s.founded).filter((y) => y > -2000)) > -1 ? 0 : 0;
  const span = p.presentYear - start;
  const focusKey = selection.kind !== "world" ? `${selection.kind}:${selection.id}` : null;

  const events = useMemo(() => {
    let list = p.entities.events.filter((e) => e.importance >= minImp && e.year >= 1);
    if (onlySelected && focusKey && selection.kind !== "event") {
      const ids = new Set(idx.eventsByEntity.get(focusKey) || []);
      if (selection.kind === "settlement") (idx.eventsAtSettlement.get(selection.id) || []).forEach((i) => ids.add(i));
      list = p.entities.events.filter((e) => ids.has(e.id) && e.year >= 1);
    }
    return list;
  }, [p, minImp, onlySelected, focusKey, idx, selection]);

  const pct = (y: number) => `${((y - start) / span) * 100}%`;
  return (
    <div className="timeline">
      <div className="timeline-controls">
        <span className="year-display">{year >= p.presentYear ? `Present · ${p.presentYear} ${p.calendar}` : `${year} ${p.calendar}`}</span>
        <input type="range" min={1} max={p.presentYear} value={year} onChange={(e) => setYear(Number(e.target.value))} />
        {year < p.presentYear && <button onClick={() => setYear(p.presentYear)}>Return to present</button>}
        <label title="Minimum importance"><select value={minImp} onChange={(e) => setMinImp(Number(e.target.value))}>
          <option value={1}>all events</option><option value={2}>notable</option><option value={3}>major</option><option value={4}>turning points</option>
        </select></label>
        {focusKey && <label className="check"><input type="checkbox" checked={onlySelected} onChange={(e) => setOnlySelected(e.target.checked)} /> only {idx.name(selection.kind, selection.id)}</label>}
        <span className="muted small">{events.length} events</span>
      </div>
      <div className="timeline-track">
        {p.eras.map((e, i) => (
          <div key={e.key} className={`era era-${i % 2}`} style={{ left: pct(e.start), width: `${((e.end - e.start) / span) * 100}%` }}>
            <span>{e.label}</span>
          </div>
        ))}
        {LANE_NAMES.map((n, i) => <div key={n} className="lane-label" style={{ top: 18 + i * 17 }}>{n}</div>)}
        {events.map((e) => {
          const lane = LANES[e.type] ?? 2;
          const sel = selection.kind === "event" && selection.id === e.id;
          return (
            <div key={e.id} className={`tl-dot ${sel ? "sel" : ""}`} title={`${e.year}: ${idx.plain(e.name || e.title)}`}
              onClick={() => { select({ kind: "event", id: e.id }); }}
              style={{ left: pct(e.year), top: 18 + lane * 17, background: LANE_COLOURS[lane], width: 4 + e.importance * 1.5, height: 4 + e.importance * 1.5 }}>
              {e.importance >= 5 && <span className="tl-icon">{EVENT_ICONS[e.type]}</span>}
            </div>
          );
        })}
        <div className="tl-cursor" style={{ left: pct(Math.min(year, p.presentYear)) }} />
      </div>
    </div>
  );
}
