// Pages for a person and for a family.
import type { Family, Person } from "../../types";
import { MilitaryCareer } from "../military/MilitaryProfiles";
import { Chip, EntityLink, Facts, RichText, Section, Stat, StatGrid, Tabs, useNav } from "../common";
import FamilyTree from "../people/FamilyTree";
import { FAMILY_KIND, MIGRATION, RIVALRY, STATUS, occupation, titleOf } from "../people/labels";
import EntityHeader from "./EntityHeader";

const TIE_LABEL: Record<string, string> = { mentor: "Taught", student: "Learned from", rival: "Rivals", friend: "Friends",
  patron: "Patron of", protégé: "Protégé of" };

function linkList(ids: number[], kind = "person") {
  if (!ids.length) return null;
  return <>{ids.map((id, i) => <span key={id}>{i ? ", " : ""}<EntityLink kind={kind} id={id} /></span>)}</>;
}

/** Family facts shared by person pages and figure pages. */
export function KinFacts({ p }: { p: Person }) {
  const { idx } = useNav();
  const kids = idx.children(p.id);
  const sibs = [p.father, p.mother].filter((x) => x >= 0).flatMap((x) => idx.children(x)).filter((s, i, a) => s.id !== p.id && a.findIndex((t) => t.id === s.id) === i);
  return (
    <Facts rows={[
      ["Family", p.family >= 0 ? <EntityLink kind="family" id={p.family} /> : p.family_name ? <span className="muted">{p.family_name} (no further record)</span> : null],
      ["Father", p.father >= 0 ? <EntityLink kind="person" id={p.father} /> : null],
      ["Mother", p.mother >= 0 ? <EntityLink kind="person" id={p.mother} /> : null],
      [p.spouses.length > 1 ? "Spouses" : "Spouse", p.spouses.length ? <>{p.spouses.map(([s, y, ev], i) => (
        <span key={s}>{i ? "; " : ""}<EntityLink kind="person" id={s} /> <span className="muted">({y}{ev >= 0 ? <>, <EntityLink kind="event" id={ev} /></> : null})</span></span>
      ))}</> : null],
      ["Children", kids.length ? <>{linkList(kids.map((k) => k.id))}{p.issue ? <span className="muted"> and {p.issue} more</span> : null}</> : p.issue ? `${p.issue}, unnamed in the record` : null],
      ["Siblings", sibs.length ? linkList(sibs.map((s) => s.id)) : null],
    ]} />
  );
}

export function PersonProfile({ p }: { p: Person }) {
  const { idx } = useNav();
  const soc = idx.p.society!;
  const T = idx.p.presentYear;
  const age = (p.died ?? T) - p.born;
  const labels = soc.demographics.countries[String(p.country)]?.class_labels ?? soc.classes.labels;
  const gov = p.country >= 0 ? idx.country(p.country)?.stats?.government : undefined;
  const t = titleOf(p, gov ? idx.p.governments[gov]?.title : undefined);
  const ties = Object.entries(p.ties.reduce<Record<string, number[]>>((acc, [k, o]) => { (acc[k] ||= []).push(o); return acc; }, {}));
  const life = [
    ...p.life.map((l) => ({ year: l.year, node: lifeLine(l) })),
    ...p.moves.map(([y, frm, to, kind, ev]) => ({ year: y, node: <>{MIGRATION[kind] ?? "Moved"}: {frm >= 0 ? <EntityLink kind="settlement" id={frm} /> : "the countryside"} → <EntityLink kind="settlement" id={to} />{ev >= 0 && <> (<EntityLink kind="event" id={ev} />)</>}</> })),
    ...p.spouses.map(([s, y, ev]) => ({ year: y, node: <>Married <EntityLink kind="person" id={s} />{ev >= 0 && <>, sealing <EntityLink kind="event" id={ev} /></>}</> })),
  ].sort((a, b) => a.year - b.year);
  return (
    <div className="profile">
      <EntityHeader kind="person" id={p.id} name={p.name} notes={p.notes}
        kindLabel={t || (p.notable ? occupation(p.notable) : p.occupation ? occupation(p.occupation) : "Person")}
        subtitle={<>
          <span>{p.born > 0 ? p.born : "?"} – {p.died !== null ? p.died : "living"} {idx.p.calendar}</span>
          {p.home >= 0 && <span>{p.died === null ? "lives in" : "of"} <EntityLink kind="settlement" id={p.home} /></span>}
        </>} />
      <StatGrid>
        <Stat label={p.died === null ? "Age" : "Lived"} icon="calendar" value={`${age} years`}
          sub={p.died !== null && p.death && p.death !== "natural" ? p.death.replace(/_/g, " ") : undefined} />
        <Stat label="Class" icon="users" value={labels[p.cls] ?? p.cls} sub={p.occupation ? occupation(p.occupation) : undefined} />
        {p.family >= 0 && <Stat label="Family" icon="home" value={<EntityLink kind="family" id={p.family} />}
          sub={["gentry", "common"].includes(idx.family(p.family)!.kind) ? undefined : FAMILY_KIND[idx.family(p.family)!.kind]} />}
        {p.birthplace >= 0 && p.birthplace !== p.home && <Stat label="Born in" icon="flag" value={<EntityLink kind="settlement" id={p.birthplace} />} />}
      </StatGrid>
      {p.text?.bio && <p className="lead"><RichText text={p.text.bio} /></p>}
      <KinFacts p={p} />
      <Facts rows={[
        ["People", <EntityLink kind="culture" id={p.culture} />],
        ["Faith", p.religion >= 0 ? <EntityLink kind="religion" id={p.religion} /> : null],
        ["Country", p.country >= 0 ? <EntityLink kind="country" id={p.country} /> : null],
        ["Faction", p.faction >= 0 ? <EntityLink kind="faction" id={p.faction} /> : null],
      ]} />
      {idx.p.military && <MilitaryCareer pid={p.id} />}
      {ties.length > 0 && (
        <Section title="Relationships">
          <Facts rows={ties.map(([k, ids]) => [TIE_LABEL[k] ?? k, linkList(ids)] as [string, JSX.Element | null])} />
        </Section>
      )}
      {life.length > 0 && (
        <Section title="Life">
          <ol className="timeline-list">{life.map((l, i) => <li key={i}><span className="muted">{l.year}</span><span>{l.node}</span></li>)}</ol>
        </Section>
      )}
    </div>
  );
}

function lifeLine(l: Person["life"][number]) {
  const ev = l.event !== undefined && l.event >= 0 ? <EntityLink kind="event" id={l.event} /> : null;
  switch (l.kind) {
    case "fought": return <>{l.killed ? "Fell at" : "Fought at"} {ev}{!l.killed && <span className="muted"> ({l.side === "victor" ? "won" : "lost"})</span>}</>;
    case "survived": return <>Survived {ev}</>;
    case "witnessed": return <>Witnessed {ev} as a child</>;
    case "descendant": return <>Born a descendant of <EntityLink kind="figure" id={l.figure ?? -1} /></>;
    default: return <>{l.kind} {ev}</>;
  }
}

export function FamilyProfile({ f }: { f: Family }) {
  const { idx } = useNav();
  const soc = idx.p.society!;
  const firms = idx.p.economy?.firms || [];
  const firm = f.firm >= 0 ? firms.find((x) => x.id === f.firm) : undefined;
  const ety = f.etymology;
  const allied = [...new Map(f.marriages.map((m) => [m.family, m])).values()];
  const living = f.members.map((m) => soc.people[m]).filter((p) => p.died === null).sort((a, b) => a.born - b.born);
  const chron = f.chronicle || [];
  const overview = () => (
    <>
      {f.text?.summary && <p className="lead"><RichText text={f.text.summary} /></p>}
      <Facts rows={[
        ["Name", ety ? (ety.figure !== undefined ? <>after <EntityLink kind="figure" id={ety.figure} /></> :
          ety.seat !== undefined ? <>after <EntityLink kind="settlement" id={ety.seat} /></> :
          ety.words ? <><EntityLink kind="culture" id={ety.culture ?? f.culture} form="adj" /> <i>{ety.words.join("·")}</i> — “{(ety.glosses || []).join(" ")}”</> : null) : null],
        ["Ruling house", f.dynasty >= 0 ? <EntityLink kind="dynasty" id={f.dynasty} /> : null],
        ["People", <EntityLink kind="culture" id={f.culture} />],
        ["Seat", f.seat >= 0 ? <EntityLink kind="settlement" id={f.seat} /> : null],
        ["Country", f.country >= 0 ? <EntityLink kind="country" id={f.country} /> : null],
        ["Business", firm ? <RichText text={firm.name} /> : null],
        ["Supporters", f.faction >= 0 ? <EntityLink kind="faction" id={f.faction} /> : null],
      ]} />
      {f.claims.length > 0 && (
        <Section title="Claims">
          <ul className="list">{f.claims.map((c, i) => (
            <li key={i}><EntityLink kind="person" id={c.claimant} /> claims {c.basis === "deposed" ? "the throne" : "the old crown"} of <EntityLink kind="country" id={c.country} />
              <span className="muted small"> since {c.since}{c.event >= 0 && <>, <EntityLink kind="event" id={c.event} /></>}</span></li>
          ))}</ul>
        </Section>
      )}
      {f.rivals.length > 0 && (
        <Section title="Rivals">
          <ul className="list">{f.rivals.map((r) => (
            <li key={r.family}><EntityLink kind="family" id={r.family} /> <span className="muted small">over {RIVALRY[r.reason] ?? r.reason} · since {r.since}
              {r.event >= 0 && <>, <EntityLink kind="event" id={r.event} /></>}</span></li>
          ))}</ul>
        </Section>
      )}
      {allied.length > 0 && (
        <Section title="Joined by marriage to">
          <div className="reasons">{allied.slice(0, 16).map((m) => <span key={m.family} className="reason"><EntityLink kind="family" id={m.family} /> <b>{m.year}</b></span>)}</div>
        </Section>
      )}
      {living.length > 0 && (
        <Section title={`Living members (${living.length})`}>
          <ul className="list">{living.slice(0, 16).map((p) => (
            <li key={p.id}><EntityLink kind="person" id={p.id} /> <span className="muted small">b. {p.born}
              {p.title ? ` · ${titleOf(p)}` : p.notable ? ` · ${occupation(p.notable)}` : p.occupation ? ` · ${occupation(p.occupation)}` : ""}</span></li>
          ))}</ul>
        </Section>
      )}
    </>
  );
  return (
    <div className="profile">
      <EntityHeader kind="family" id={f.id} name={f.display || f.name} notes={f.notes} kindLabel={FAMILY_KIND[f.kind]}
        subtitle={<>
          <Chip>{STATUS[f.status] ?? f.status}</Chip>
          {f.seat >= 0 && <span>seat: <EntityLink kind="settlement" id={f.seat} /></span>}
        </>} />
      <StatGrid>
        <Stat label="Founded" icon="calendar" value={f.founded > 0 ? f.founded : "Ancient"} sub={f.founder >= 0 ? <>by <EntityLink kind="person" id={f.founder} /></> : undefined} />
        <Stat label="Members" icon="users" value={f.members.length} sub={`${f.living ?? living.length} living`} />
        <Stat label="Head" icon="crown" value={f.head >= 0 ? <EntityLink kind="person" id={f.head} /> : "—"}
          sub={f.status === "extinct" && f.ended ? `line ended ${f.ended}` : undefined} />
      </StatGrid>
      <Tabs tabs={[
        { id: "overview", label: "Overview", content: overview },
        { id: "chronicle", label: `Chronicle (${chron.length})`, content: () => (
          <ol className="timeline-list chronicle">{chron.map((e, i) => (
            <li key={i}><span className="muted">{e.year > 0 ? e.year : "—"}</span><RichText text={f.text?.chronicle?.[i]} /></li>
          ))}</ol>
        ) },
        { id: "tree", label: "Family tree", content: () => <FamilyTree fam={f} /> },
      ]} />
    </div>
  );
}
