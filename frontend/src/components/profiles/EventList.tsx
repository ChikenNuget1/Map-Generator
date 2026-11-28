import { useState } from "react";
import type { WorldEvent } from "../../types";
import { RichText, useNav } from "../common";

export const EVENT_ICONS: Record<string, string> = {
  war: "⚔", battle: "✕", treaty: "✍", polity_founded: "♜", colony_founded: "♜", settlement_founded: "⌂",
  secession: "⇥", independence: "⇥", revolt: "✊", civil_war: "⚔", union: "∪", alliance: "⚭", trade_pact: "⇄",
  marriage_alliance: "♡", reform: "§", revolution: "☇", coup: "☇", imperial_proclamation: "♛", plague: "☣",
  famine: "⌀", earthquake: "≋", flood: "≈", great_fire: "♨", religion_founded: "✶", conversion: "✶", schism: "⫽",
  landmark_built: "⌂", landmark_rebuilt: "⌂", succession_crisis: "♚", capital_moved: "→", industrialisation: "⚙",
  collapse: "☠", landfall: "⊕", successor_state: "♜", alliance_broken: "⚯", beast_incursion: "❂", witch_hunt: "✠",
  polity_collapse: "☠", submission: "↓",
};

export function EventList({ events, minImportance = 1, limit = 40 }: { events: WorldEvent[]; minImportance?: number; limit?: number }) {
  const { idx, select } = useNav();
  const [all, setAll] = useState(false);
  const shown = events.filter((e) => all || e.importance >= minImportance).sort((a, b) => a.year - b.year || a.id - b.id);
  const visible = all ? shown : shown.slice(-limit);
  return (
    <div className="event-list">
      {visible.map((e) => (
        <div key={e.id} className={`event-row imp-${e.importance}`} onClick={() => select({ kind: "event", id: e.id })}>
          <span className="event-year">{e.year > 0 ? e.year : "—"}</span>
          <span className="event-icon">{EVENT_ICONS[e.type] || "•"}</span>
          <span className="event-title">{idx.plain(e.name || e.title)}</span>
        </div>
      ))}
      {events.length > visible.length && (
        <button className="link-button" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${events.length} events`}</button>
      )}
    </div>
  );
}

export function EventSummary({ e }: { e: WorldEvent }) {
  return <RichText text={e.summary} />;
}
