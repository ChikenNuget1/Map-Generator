import type { WorldEvent } from "../../types";
import { fmtNum, titleCase } from "../../world";
import { Chip, EntityLink, Facts, RichText, Section, useNav } from "../common";
import Icon, { KIND_ICON } from "../icons";
import EntityHeader from "./EntityHeader";
import { EVENT_ICONS, EventList, eventColour } from "./EventList";
import { MilitaryConsequences, WarRecord } from "../military/MilitaryProfiles";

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
  const consequences = e.consequences.slice(0, 24);
  const d = e.data;
  const colour = eventColour(e.type);
  const OUTCOME: Record<string, string> = { victory: "Victory", annexation: "Annexation", white_peace: "No victor", dissolved: "Petered out" };
  // a war touches the families whose members fought in its battles
  const touched = [e.id, ...e.children];
  const families = [...new Set(touched.flatMap((i) => idx.familiesAtEvent.get(i) || []))];
  const people = [...new Set(touched.flatMap((i) => idx.peopleAtEvent.get(i) || []))];
  return (
    <div className="profile">
      <EntityHeader kind="event" id={e.id} name={heading} notes={e.notes} lore kindLabel={titleCase(e.type)}
        badge={<span className="event-dot" style={{ background: colour, width: 40, height: 40, fontSize: 20 }} aria-hidden="true">{EVENT_ICONS[e.type] || "•"}</span>}
        subtitle={<>
          <Chip>{"★".repeat(e.importance)}<span className="sr-only"> importance {e.importance} of 5</span></Chip>
          <span>{idx.year(e.year)}{e.end_year && e.end_year !== e.year ? ` – ${idx.year(e.end_year)}` : ""}</span>
          {d.ongoing && <Chip colour="var(--neg)">Ongoing</Chip>}
        </>} />

      <p className="lead"><RichText text={e.summary} /></p>
      <button className="btn" onClick={() => setYear(e.year)}><Icon name="clock" size={16} />See the map in {e.year}</button>

      <Facts rows={[
        ["Where", e.location?.kind === "settlement" ? <EntityLink kind="settlement" id={e.location.id} /> : null],
        ["Part of", e.parent >= 0 ? <EntityLink kind="event" id={e.parent} /> : null],
        ["Cause", d.cause ? titleCase(d.cause) : null],
        ["Outcome", d.outcome ? (typeof d.outcome === "string" ? titleCase(d.outcome) : <>{OUTCOME[d.outcome.type] ?? titleCase(d.outcome.type || "")}{d.outcome.winner !== undefined && d.outcome.winner !== null ? <> for <EntityLink kind="country" id={d.outcome.winner} /></> : null}</>) : null],
        ["Terms", d.terms ? d.terms.join(", ") : null],
        ["Casualties", d.casualties ? fmtNum(d.casualties) : null],
        ["Deaths", d.deaths ? `about ${fmtNum(d.deaths)}` : null],
      ]} />

      <Section title="Who was involved">
        <div className="participants">
          {e.participants.map((p, i) => (
            <span key={i} className="participant">
              <Icon name={KIND_ICON[p.kind] || "sparkles"} size={14} />
              <EntityLink kind={p.kind} id={p.id} />
              {p.role && <span className="role">{p.role}</span>}
            </span>
          ))}
        </div>
      </Section>

      {e.type === "war" && idx.p.military && <WarRecord eid={e.id} />}
      {idx.p.military && <MilitaryConsequences eid={e.id} />}
      {(e.causes.length > 0 || children.length > 0 || later.length > 0) && (
        <Section title="Chain of events">
          {e.causes.length > 0 && <><div className="chain-label">Because of</div><EventList events={e.causes.map((i) => idx.event(i))} /></>}
          {children.length > 0 && <><div className="chain-label">{e.type === "war" ? "Battles and peace" : "Within it"}</div><EventList events={children} /></>}
          {later.length > 0 && <><div className="chain-label">Which led to</div><EventList events={later} /></>}
        </Section>
      )}
      {(families.length > 0 || people.length > 0) && (
        <Section title="Families and people touched">
          {families.length > 0 && <div className="reasons">{families.slice(0, 12).map((fid) => <span key={fid} className="reason"><EntityLink kind="family" id={fid} /></span>)}</div>}
          {people.length > 0 && <ul className="list">{people.slice(0, 10).map((pid) => <li key={pid}><EntityLink kind="person" id={pid} />
            <span className="muted small"> · {idx.person(pid)?.notable ? idx.person(pid)!.notable.replace(/_/g, " ") : "of " + idx.name("family", idx.person(pid)?.family ?? -1)}</span></li>)}</ul>}
        </Section>
      )}
      {consequences.length > 0 && (
        <Section title="What changed">
          <ul className="list">{consequences.map((c, i) => <li key={i}><Consequence c={c} /></li>)}</ul>
          {e.consequences.length > consequences.length && <p className="muted small">…and {e.consequences.length - consequences.length} more changes.</p>}
        </Section>
      )}
    </div>
  );
}
