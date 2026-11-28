import type { WorldEvent } from "../../types";
import { fmtNum, titleCase } from "../../world";
import { Chip, EntityLink, Facts, RichText, Section, useNav } from "../common";
import EntityHeader from "./EntityHeader";
import { EVENT_ICONS, EventList } from "./EventList";

function Consequence({ c }: { c: Record<string, any> }) {
  const { idx } = useNav();
  switch (c.type) {
    case "settlement_transfer":
      return <><EntityLink kind="settlement" id={c.settlement} /> passed from {c.from >= 0 ? <EntityLink kind="country" id={c.from} /> : "independence"} to {c.to >= 0 ? <EntityLink kind="country" id={c.to} /> : "no ruler"}</>;
    case "settlement_founded":
      return <><EntityLink kind="settlement" id={c.settlement} /> was founded</>;
    case "settlement_destroyed":
      return <><EntityLink kind="settlement" id={c.settlement} /> was destroyed</>;
    case "population_change":
      return <><EntityLink kind="settlement" id={c.settlement} /> lost {Math.round(-c.change * 100)}% of its people</>;
    case "polity_created":
      return <><EntityLink kind="country" id={c.country} /> came into being</>;
    case "polity_dissolved":
      return <><EntityLink kind="country" id={c.country} /> ceased to exist</>;
    case "government_changed":
      return <><EntityLink kind="country" id={c.country} />: {idx.govLabel(c.from)} → {idx.govLabel(c.to)}</>;
    case "capital_changed":
      return <><EntityLink kind="country" id={c.country} /> moved its capital to <EntityLink kind="settlement" id={c.to} /></>;
    case "claim_created":
      return <><EntityLink kind="country" id={c.country} /> began to claim <EntityLink kind="settlement" id={c.settlement} /></>;
    case "alliance_formed":
      return <>Alliance between <EntityLink kind="country" id={c.a} /> and <EntityLink kind="country" id={c.b} /></>;
    case "alliance_broken":
      return <>Alliance between <EntityLink kind="country" id={c.a} /> and <EntityLink kind="country" id={c.b} /> ended</>;
    case "religion_adopted":
      return <><EntityLink kind="country" id={c.country} /> adopted <EntityLink kind="religion" id={c.religion} /></>;
    case "landmark_built":
      return <><EntityLink kind="landmark" id={c.landmark} /> was built</>;
    case "landmark_destroyed":
      return <><EntityLink kind="landmark" id={c.landmark} /> was ruined</>;
    case "dynasty_changed":
      return <><EntityLink kind="dynasty" id={c.dynasty} /> took power in <EntityLink kind="country" id={c.country} /></>;
    default:
      return <>{titleCase(c.type)}</>;
  }
}

export default function EventProfile({ e }: { e: WorldEvent }) {
  const { idx, setYear } = useNav();
  const later = (idx.consequencesOf.get(e.id) || []).filter((i) => !e.children.includes(i)).map((i) => idx.event(i));
  const heading = (e.name || e.title).replace(/^the /, "The ");
  const children = e.children.map((i) => idx.event(i));
  const groupedParts = new Map<string, typeof e.participants>();
  for (const p of e.participants) {
    const key = p.role || p.kind;
    groupedParts.set(key, [...(groupedParts.get(key) || []), p]);
  }
  const consequences = e.consequences.slice(0, 30);
  const d = e.data;
  return (
    <div className="profile">
      <EntityHeader kind="event" id={e.id} name={heading} notes={e.notes} lore
        badge={<span className="event-badge">{EVENT_ICONS[e.type] || "•"}</span>}
        subtitle={<>
          <Chip>{titleCase(e.type)}</Chip>
          <span className="muted"> {idx.year(e.year)}{e.end_year && e.end_year !== e.year ? ` – ${idx.year(e.end_year)}` : ""}{d.ongoing ? " – ongoing" : ""}</span>
          <button className="link-button" onClick={() => setYear(e.year)}>view map in {e.year}</button>
        </>} />

      <p className="lead"><RichText text={e.summary} /></p>

      <Facts rows={[
        ["Where", e.location?.kind === "settlement" ? <EntityLink kind="settlement" id={e.location.id} /> : null],
        ["Part of", e.parent >= 0 ? <EntityLink kind="event" id={e.parent} /> : null],
        ["Importance", "★".repeat(e.importance)],
        ["Casualties", d.casualties ? fmtNum(d.casualties) : null],
        ["Deaths", d.deaths ? `~${fmtNum(d.deaths)}` : null],
        ["Cause", d.cause ? titleCase(d.cause) : null],
        ["Outcome", d.outcome ? (typeof d.outcome === "string" ? titleCase(d.outcome) : <>{titleCase(d.outcome.type || "")}{d.outcome.winner !== undefined && d.outcome.winner !== null ? <> · victor <EntityLink kind="country" id={d.outcome.winner} /></> : null}</>) : null],
        ["Terms", d.terms ? d.terms.join(", ") : null],
      ]} />

      <Section title="Participants">
        <Facts rows={[...groupedParts.entries()].map(([role, parts]) => [titleCase(role), <>{parts.map((p, i) => <span key={i}>{i ? ", " : ""}<EntityLink kind={p.kind} id={p.id} /></span>)}</>] as [string, JSX.Element])} />
      </Section>

      {e.causes.length > 0 && (
        <Section title="Caused by">
          <EventList events={e.causes.map((i) => idx.event(i))} />
        </Section>
      )}
      {children.length > 0 && (
        <Section title={e.type === "war" ? "Battles and treaty" : "Sub-events"}>
          <EventList events={children} />
        </Section>
      )}
      {consequences.length > 0 && (
        <Section title="Consequences">
          <ul className="consequences">{consequences.map((c, i) => <li key={i}><Consequence c={c} /></li>)}</ul>
          {e.consequences.length > consequences.length && <div className="muted">…and {e.consequences.length - consequences.length} more</div>}
        </Section>
      )}
      {later.length > 0 && (
        <Section title="Led to">
          <EventList events={later} />
        </Section>
      )}
    </div>
  );
}
