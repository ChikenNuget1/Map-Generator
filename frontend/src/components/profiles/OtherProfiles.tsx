import type { Culture, Dynasty, Feature, Figure, Religion } from "../../types";
import { fmtNum, titleCase } from "../../world";
import { Chip, EntityLink, Facts, RichText, Section, useNav } from "../common";
import EntityHeader from "./EntityHeader";
import { EventList } from "./EventList";

export function FigureProfile({ f }: { f: Figure }) {
  const { idx } = useNav();
  const reigns = idx.p.entities.countries.flatMap((c) => c.rulers.filter((r) => r[0] === f.id).map((r) => ({ c, r })));
  const children = idx.p.entities.figures.filter((x) => x.parent === f.id);
  return (
    <div className="profile">
      <EntityHeader kind="figure" id={f.id} name={f.name} notes={f.notes} lore
        subtitle={<>{f.roles.filter((r) => r !== "heir").map((r) => <Chip key={r}>{r}</Chip>)}
          <span className="muted"> {idx.year(f.born)} – {f.died !== null ? idx.year(f.died) : "living"}</span></>} />
      <p className="lead"><RichText text={f.text?.description} /></p>
      <Facts rows={[
        ["Reign", reigns.length ? <>{reigns.map(({ c, r }, i) => <span key={i}>{idx.title(f.id, c.id, r[1])} of <EntityLink kind="country" id={c.id} />, {r[1]}–{r[2] ?? "present"}</span>)}</> : null],
        ["Dynasty", f.dynasty >= 0 ? <EntityLink kind="dynasty" id={f.dynasty} /> : null],
        ["Parent", f.parent >= 0 ? <EntityLink kind="figure" id={f.parent} /> : null],
        ["Children", children.length ? <>{children.map((x, i) => <span key={x.id}>{i ? ", " : ""}<EntityLink kind="figure" id={x.id} /></span>)}</> : null],
        ["Culture", <EntityLink kind="culture" id={f.culture} />],
        ["Served", f.polity >= 0 && !reigns.length ? <EntityLink kind="country" id={f.polity} /> : null],
        ["Deeds", Object.entries(f.deeds).filter(([, v]) => v).map(([k, v]) => `${titleCase(k)}: ${v}`).join(" · ")],
        ["Death", f.death_cause && f.death_cause !== "natural" ? f.death_cause : null],
      ]} />
      <Section title="Events">
        <EventList events={idx.eventsFor("figure", f.id)} />
      </Section>
    </div>
  );
}

export function DynastyProfile({ d }: { d: Dynasty }) {
  const { idx } = useNav();
  const members = idx.p.entities.figures.filter((f) => f.dynasty === d.id);
  const rulers = idx.p.entities.countries.flatMap((c) => c.rulers.filter((r) => idx.figure(r[0])?.dynasty === d.id).map((r) => ({ c, r })));
  return (
    <div className="profile">
      <EntityHeader kind="dynasty" id={d.id} name={d.display || d.name} notes={d.notes}
        subtitle={<span className="muted">founded {idx.year(d.founded)} in <EntityLink kind="country" id={d.polity} /></span>} />
      <Facts rows={[
        ["Founder", <EntityLink kind="figure" id={d.founder} />],
        ["Origin", d.origin_event >= 0 ? <EntityLink kind="event" id={d.origin_event} /> : null],
        ["Culture", <EntityLink kind="culture" id={d.culture} />],
        ["Members recorded", members.length],
      ]} />
      <Section title={`Rulers of the house (${rulers.length})`}>
        <ol className="rulers">{rulers.map(({ c, r }, i) => (
          <li key={i}><EntityLink kind="figure" id={r[0]} /> <span className="muted">{idx.title(r[0], c.id, r[1])} of {c.name}, {r[1]}–{r[2] ?? "present"}</span></li>
        ))}</ol>
      </Section>
    </div>
  );
}

export function CultureProfile({ c }: { c: Culture }) {
  const { idx } = useNav();
  const countries = idx.p.entities.countries.filter((x) => x.culture === c.id);
  const settlements = idx.p.entities.settlements.filter((s) => s.culture === c.id && s.ruined === null);
  const lang = c.language;
  return (
    <div className="profile">
      <EntityHeader kind="culture" id={c.id} name={c.name} notes={c.notes} lore
        subtitle={<>{c.traits.map((t) => <Chip key={t}>{t}</Chip>)}</>} />
      <p className="lead"><RichText text={c.text?.description} /></p>
      <Facts rows={[
        ["Inspired by", c.inspirations.map(([k, w]) => `${titleCase(k)}${c.inspirations.length > 1 ? ` (${Math.round(w * 100)}%)` : ""}`).join(" + ")],
        ["Homeland", <EntityLink kind="feature" id={c.landmass} />],
        ["Folk religion", <EntityLink kind="religion" id={c.religion} />],
        ["Architecture", `${c.materials.join(", ")}; ${c.architecture.join(", ")}`],
        ["Staples", c.staples.join(", ")],
        ["Settlements today", `${settlements.length} (${fmtNum(settlements.reduce((a, s) => a + s.population, 0))} townsfolk)`],
      ]} />
      {lang && (
        <Section title={`Language: ${lang.name}`}>
          <p className="muted small">Language family {lang.family + 1}{lang.sound_changes.length ? ` · sound changes from the proto-language: ${lang.sound_changes.join(", ")}` : ""} · word order: {lang.head_first ? "head before modifier" : "modifier before head"}</p>
          <div className="lexicon">{Object.entries(lang.words).map(([k, v]) => <span key={k}><i>{v}</i> {k}</span>)}</div>
        </Section>
      )}
      <Section title="States of this people">
        <ul>{countries.map((x) => <li key={x.id}><EntityLink kind="country" id={x.id} /> <span className="muted">{x.founded}–{x.ended ?? "present"}</span></li>)}</ul>
      </Section>
    </div>
  );
}

export function ReligionProfile({ r }: { r: Religion }) {
  const { idx } = useNav();
  const followers = idx.p.entities.countries.filter((c) => c.ended === null && c.religions[c.religions.length - 1][0] === r.id);
  const settlements = idx.p.entities.settlements.filter((s) => s.religion === r.id && s.ruined === null);
  const children = idx.p.entities.religions.filter((x) => x.parent === r.id);
  return (
    <div className="profile">
      <EntityHeader kind="religion" id={r.id} name={r.name} notes={r.notes} lore
        subtitle={<><Chip>{r.kind}</Chip><Chip>{r.structure}</Chip></>} />
      <p className="lead"><RichText text={r.text?.description} /></p>
      <Facts rows={[
        ["Founder", r.founder >= 0 ? <EntityLink kind="figure" id={r.founder} /> : null],
        ["Holy city", r.holy_city >= 0 ? <EntityLink kind="settlement" id={r.holy_city} /> : null],
        ["Founded", r.founding_event >= 0 ? <EntityLink kind="event" id={r.founding_event} /> : "time immemorial"],
        ["Split from", r.parent >= 0 ? <EntityLink kind="religion" id={r.parent} /> : null],
        ["Offshoots", children.length ? <>{children.map((x, i) => <span key={x.id}>{i ? ", " : ""}<EntityLink kind="religion" id={x.id} /></span>)}</> : null],
        ["State religion of", followers.length ? <>{followers.map((c, i) => <span key={c.id}>{i ? ", " : ""}<EntityLink kind="country" id={c.id} /></span>)}</> : "none today"],
        ["Followed in", `${settlements.length} settlements`],
      ]} />
      <Section title="Deities and principles">
        <ul>{r.deities.map((d, i) => <li key={i}><b>{d.name}</b> <span className="muted">— {d.domain} ({d.rank})</span></li>)}</ul>
      </Section>
      <Section title="Events">
        <EventList events={idx.eventsFor("religion", r.id)} />
      </Section>
    </div>
  );
}

export function FeatureProfile({ f }: { f: Feature }) {
  const { idx } = useNav();
  const m = idx.p.map;
  const near = idx.p.entities.settlements.filter((s) => {
    if (s.ruined !== null) return false;
    if (f.kind === "river") return (f.cells || []).includes(s.cell);
    if (f.kind === "continent" || f.kind === "island") return m.landmass[s.cell] === f.id;
    if (f.kind === "lake" || f.kind === "sea" || f.kind === "ocean" || f.kind === "gulf")
      return idx.neighbors[s.cell].some((nb) => m.waterFeature[nb] === f.id);
    return false;
  }).sort((a, b) => b.population - a.population);
  const tributaries = idx.p.entities.features.filter((x) => x.kind === "river" && x.data.parent === f.id);
  const sacred = idx.p.entities.religions.filter((r) => r.sacred_features.includes(f.id));
  return (
    <div className="profile">
      <EntityHeader kind="feature" id={f.id} name={f.name} notes={f.notes}
        subtitle={<Chip>{titleCase(f.kind)}</Chip>} />
      <p className="lead"><RichText text={f.text?.description} /></p>
      <Facts rows={[
        ["Length", f.data.length_km ? `${fmtNum(f.data.length_km)} km` : null],
        ["Area", f.data.area_km2 ? `${fmtNum(f.data.area_km2)} km²` : null],
        ["Highest point", f.data.peak_m ? `${fmtNum(f.data.peak_m)} m` : null],
        ["Flows into", f.kind === "river" ? (f.data.parent >= 0 ? <EntityLink kind="feature" id={f.data.parent} /> : f.data.outlet_kind) : null],
        ["Tributaries", tributaries.length ? <>{tributaries.map((t, i) => <span key={t.id}>{i ? ", " : ""}<EntityLink kind="feature" id={t.id} /></span>)}</> : null],
        ["Named by", f.named_by !== undefined ? <EntityLink kind="culture" id={f.named_by} /> : null],
        ["Sacred to", sacred.length ? <>{sacred.map((r, i) => <span key={r.id}>{i ? ", " : ""}<EntityLink kind="religion" id={r.id} /></span>)}</> : null],
      ]} />
      {near.length > 0 && (
        <Section title={f.kind === "river" ? "Settlements on its banks" : "Settlements"}>
          <div className="settlement-list">{near.slice(0, 20).map((s) => (
            <div key={s.id}><EntityLink kind="settlement" id={s.id} /> <span className="muted">{s.stats.tier}</span></div>
          ))}</div>
        </Section>
      )}
    </div>
  );
}
