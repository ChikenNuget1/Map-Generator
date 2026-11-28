import { useState } from "react";
import type { WorldEvent } from "../../types";
import { useNav } from "../common";
import { LANES, LANE_OF } from "../Timeline";

export const EVENT_ICONS: Record<string, string> = {
  war: "⚔", battle: "✕", treaty: "✍", polity_founded: "♜", colony_founded: "♜", settlement_founded: "⌂",
  secession: "⇥", independence: "⇥", revolt: "✊", civil_war: "⚔", union: "∪", alliance: "⚭", trade_pact: "⇄",
  marriage_alliance: "♡", reform: "§", revolution: "☇", coup: "☇", imperial_proclamation: "♛", plague: "☣",
  famine: "⌀", earthquake: "≋", flood: "≈", great_fire: "♨", religion_founded: "✶", conversion: "✶", schism: "⫽",
  landmark_built: "⌂", landmark_rebuilt: "⌂", succession_crisis: "♚", capital_moved: "→", industrialisation: "⚙",
  collapse: "☠", landfall: "⊕", successor_state: "♜", alliance_broken: "⚯", beast_incursion: "❂", witch_hunt: "✠",
  polity_collapse: "☠", submission: "↓", culture_emerged: "❦", work: "✎", discovery: "◆", golden_age: "☼",
  economic_crisis: "↘", border_settlement: "⇌",
};

export function eventColour(type: string): string {
  return LANES[LANE_OF[type] ?? 2].colour;
}

export function EventList({ events, minImportance = 1, limit = 30 }: { events: WorldEvent[]; minImportance?: number; limit?: number }) {
  const { idx, select } = useNav();
  const [all, setAll] = useState(false);
  const sorted = [...events].sort((a, b) => a.year - b.year || a.id - b.id);
  const filtered = all ? sorted : sorted.filter((e) => e.importance >= minImportance);
  const visible = all ? filtered : filtered.slice(-limit);
  if (!events.length) return <p className="muted small">Nothing recorded.</p>;
  return (
    <div className="event-list">
      {visible.map((e) => (
        <button key={e.id} type="button" className={`event-row imp-${e.importance}`} onClick={() => select({ kind: "event", id: e.id })}>
          <span className="event-year">{e.year > 0 ? e.year : "—"}</span>
          <span className="event-dot" style={{ background: eventColour(e.type) }} aria-hidden="true">
            <span style={{ fontSize: 11, lineHeight: 1 }}>{EVENT_ICONS[e.type] || "•"}</span>
          </span>
          <span className="event-title">{(() => { const t = idx.plain(e.name || e.title); return t.charAt(0).toUpperCase() + t.slice(1); })()}</span>
        </button>
      ))}
      {events.length > visible.length && (
        <button className="text-btn" style={{ marginTop: 6 }} onClick={() => setAll(true)}>Show all {events.length} events</button>
      )}
      {all && events.length > limit && (
        <button className="text-btn" style={{ marginTop: 6 }} onClick={() => setAll(false)}>Show fewer</button>
      )}
    </div>
  );
}
