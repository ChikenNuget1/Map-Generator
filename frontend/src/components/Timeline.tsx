import { useEffect, useMemo, useRef, useState } from "react";
import type { Selection, WorldEvent } from "../types";
import { useNav } from "./common";
import Icon from "./icons";

export const LANE_OF: Record<string, number> = {
  war: 0, battle: 0, treaty: 0, civil_war: 0, revolt: 0,
  polity_founded: 1, colony_founded: 1, secession: 1, independence: 1, union: 1, successor_state: 1, polity_collapse: 1,
  reform: 1, revolution: 1, coup: 1, imperial_proclamation: 1, succession_crisis: 1, alliance: 1, capital_moved: 1,
  alliance_broken: 1, marriage_alliance: 1, submission: 1, landfall: 1, border_settlement: 1,
  religion_founded: 2, conversion: 2, schism: 2, landmark_built: 2, landmark_rebuilt: 2, industrialisation: 2, trade_pact: 2,
  settlement_founded: 2, culture_emerged: 2, work: 2, discovery: 2, golden_age: 2,
  plague: 3, famine: 3, earthquake: 3, flood: 3, great_fire: 3, beast_incursion: 3, collapse: 3, witch_hunt: 3,
  economic_crisis: 3,
};
export const LANES = [
  { name: "Conflict", colour: "var(--lane-conflict)" },
  { name: "Politics", colour: "var(--lane-politics)" },
  { name: "Culture & trade", colour: "var(--lane-culture)" },
  { name: "Calamity", colour: "var(--lane-calamity)" },
  { name: "Military", colour: "var(--lane-military)" },
];
const LANE_TOP = 26;
const LANE_H = 17;

export default function Timeline({ year, selection }: { year: number; selection: Selection }) {
  const { idx, select, setYear } = useNav();
  const p = idx.p;
  const [minImp, setMinImp] = useState(3);
  const [onlySelected, setOnlySelected] = useState(true);
  const [playing, setPlaying] = useState(false);
  const [tip, setTip] = useState<{ e: WorldEvent; left: string } | null>(null);
  const [mtip, setMtip] = useState<{ text: string; year: number; left: string } | null>(null);
  const yearRef = useRef(year);
  yearRef.current = year;
  const span = p.presentYear;
  const focusKey = selection.kind !== "world" && selection.kind !== "event" ? `${selection.kind}:${selection.id}` : null;

  const events = useMemo(() => {
    if (onlySelected && focusKey) {
      const ids = new Set(idx.eventsByEntity.get(focusKey) || []);
      if (selection.kind === "settlement") (idx.eventsAtSettlement.get(selection.id) || []).forEach((i) => ids.add(i));
      return p.entities.events.filter((e) => ids.has(e.id) && e.year >= 1);
    }
    return p.entities.events.filter((e) => e.importance >= minImp && e.year >= 1);
  }, [p, minImp, onlySelected, focusKey, idx, selection]);
  // the military chronicle: for the selection when it has one, otherwise the most important entries
  const military = useMemo(() => {
    const M = p.military;
    if (!M) return [];
    if (onlySelected && focusKey) return (idx.chronicleOf.get(focusKey) || []).map((i) => M.chronicle[i]);
    return M.chronicle.filter((e) => e.importance >= Math.min(3, minImp));
  }, [p, minImp, onlySelected, focusKey, idx]);
  const milTarget = (e: { force?: number; agency?: number; installation?: number; design?: number; country: number }): Selection =>
    e.installation !== undefined && e.installation !== null ? { kind: "installation", id: e.installation }
      : e.design !== undefined && e.design !== null ? { kind: "equipment", id: e.design }
        : e.force !== undefined && e.force !== null ? { kind: "force", id: e.force }
          : e.agency !== undefined && e.agency !== null ? { kind: "force", id: e.agency } : { kind: "country", id: e.country };

  // playback: sweep the year forward, roughly 25 seconds for the whole history
  useEffect(() => {
    if (!playing) return;
    const stepYears = Math.max(1, Math.round(span / 300));
    const id = window.setInterval(() => {
      const next = yearRef.current >= p.presentYear ? 1 : yearRef.current + stepYears;
      setYear(Math.min(p.presentYear, next));
      if (next >= p.presentYear) setPlaying(false);
    }, 85);
    return () => window.clearInterval(id);
  }, [playing, span, p.presentYear, setYear]);

  const pct = (y: number) => `${(Math.max(0, y) / span) * 100}%`;
  const tickStep = span > 1500 ? 250 : span > 700 ? 100 : span > 300 ? 50 : 25;
  const ticks = Array.from({ length: Math.floor(span / tickStep) + 1 }, (_, i) => i * tickStep).filter((t) => t > 0);
  const present = year >= p.presentYear;

  return (
    <section className="timeline" aria-label="Timeline">
      <div className="timeline-controls">
        <button className="play" onClick={() => { if (present && !playing) setYear(1); setPlaying(!playing); }}
          aria-label={playing ? "Pause history playback" : "Play history from the beginning"} title={playing ? "Pause" : "Play history"}>
          <Icon name={playing ? "pause" : "play"} size={16} />
        </button>
        <span className="year-display" aria-live="off">{present ? "Today" : year}<small>{present ? `${p.presentYear} ${p.calendar}` : p.calendar}</small></span>
        <input type="range" min={1} max={p.presentYear} value={year} aria-label="Year shown on the map"
          aria-valuetext={`${year} ${p.calendar}`} onChange={(e) => { setPlaying(false); setYear(Number(e.target.value)); }} />
        {!present && <button className="btn" onClick={() => { setPlaying(false); setYear(p.presentYear); }}>Today</button>}
        {focusKey ? (
          <label className="switch" style={{ padding: 0 }} title="Show only events involving the selection">
            <span className="small">Only {idx.name(selection.kind, selection.id)}</span>
            <input type="checkbox" role="switch" checked={onlySelected} onChange={(e) => setOnlySelected(e.target.checked)} />
          </label>
        ) : null}
        {(!focusKey || !onlySelected) && (
          <select value={minImp} onChange={(e) => setMinImp(Number(e.target.value))} aria-label="Which events to show">
            <option value={1}>All events</option><option value={2}>Notable events</option>
            <option value={3}>Major events</option><option value={4}>Turning points</option>
          </select>
        )}
        <span className="muted small">{events.length} events{military.length ? ` · ${military.length} military` : ""}</span>
      </div>
      <div className="timeline-body">
        <div className="lane-labels" aria-hidden="true" style={{ paddingTop: LANE_TOP - 9 }}>
          {LANES.map((l) => <div key={l.name} style={{ height: LANE_H }}><i style={{ background: l.colour }} />{l.name}</div>)}
        </div>
        <div className="timeline-track" onMouseLeave={() => { setTip(null); setMtip(null); }}>
          {p.eras.map((e, i) => (
            <div key={e.key} className={`era era-${i % 2}`} style={{ left: pct(e.start), width: `${((e.end - e.start + 1) / span) * 100}%` }}>
              <span>{e.label}</span>
            </div>
          ))}
          {events.map((e) => {
            const lane = LANE_OF[e.type] ?? 2;
            const sel = selection.kind === "event" && selection.id === e.id;
            const d = 7 + e.importance * 1.6;
            return (
              <button key={e.id} className={`tl-dot ${sel ? "sel" : ""}`} tabIndex={-1}
                aria-label={`${e.year}: ${idx.plain(e.name || e.title)}`}
                onMouseEnter={() => setTip({ e, left: pct(e.year) })}
                onClick={() => select({ kind: "event", id: e.id })}
                style={{ left: pct(e.year), top: LANE_TOP + lane * LANE_H, background: LANES[lane].colour, width: d, height: d }} />
            );
          })}
          {military.map((e) => {
            const d = 5 + e.importance * 1.4;
            return (
              <button key={`m${e.id}`} className="tl-dot tl-mil" tabIndex={-1} aria-label={`${e.year}: ${idx.plain(e.text)}`}
                onMouseEnter={() => setMtip({ text: idx.plain(e.text), year: e.year, left: pct(e.year) })}
                onClick={() => select(milTarget(e))}
                style={{ left: pct(e.year), top: LANE_TOP + 4 * LANE_H, background: LANES[4].colour, width: d, height: d }} />
            );
          })}
          <div className="tl-cursor" style={{ left: pct(Math.min(year, p.presentYear)) }} />
          <div className="tl-axis" aria-hidden="true">
            {ticks.map((t) => <span key={t} style={{ left: pct(t) }}>{t}</span>)}
          </div>
          {tip && (
            <div className="tl-tip floating" style={{ left: tip.left, top: LANE_TOP + (LANE_OF[tip.e.type] ?? 2) * LANE_H - 8 }}>
              <b>{tip.e.year}</b> · {idx.plain(tip.e.name || tip.e.title)}
            </div>
          )}
          {mtip && (
            <div className="tl-tip floating" style={{ left: mtip.left, top: LANE_TOP + 4 * LANE_H - 8 }}>
              <b>{mtip.year}</b> · {mtip.text}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
