import type { Culture, Dynasty, Feature, Figure, Religion } from "../../types";
import { fmtNum, fmtPop, titleCase } from "../../world";
import { regionColour } from "../../map/render";
import { rgb } from "../../world";
import { Chip, EntityLink, Facts, RichText, Section, Stat, StatGrid, Tabs, useNav } from "../common";
import EntityHeader from "./EntityHeader";
import { KinFacts } from "./PeopleProfiles";
import { HeritageCategories, HeritagePortrait, Influences } from "../culture/Heritage";
import { MilitaryCareer } from "../military/MilitaryProfiles";
import { EventList } from "./EventList";

export function FigureProfile({ f }: { f: Figure }) {
  const { idx } = useNav();
  const pid = idx.personOfFigure.get(f.id);
  const person = pid !== undefined ? idx.person(pid) : undefined;
  const reigns = idx.p.entities.countries.flatMap((c) => c.rulers.filter((r) => r[0] === f.id).map((r) => ({ c, r })));
  const children = idx.p.entities.figures.filter((x) => x.parent === f.id);
  const age = (f.died ?? idx.p.presentYear) - f.born;
  const roles = f.roles.filter((r) => r !== "heir");
  return (
    <div className="profile">
      <EntityHeader kind="figure" id={f.id} name={f.name} notes={f.notes} lore kindLabel={roles.length ? titleCase(roles.join(" · ")) : "Person"}
        subtitle={<span>{f.born > 0 ? f.born : "?"} – {f.died !== null ? f.died : "living"} {idx.p.calendar}</span>} />
      <StatGrid>
        {reigns.length > 0 && <Stat label="Ruled" icon="crown" value={<EntityLink kind="country" id={reigns[0].c.id} />}
          sub={`${idx.title(f.id, reigns[0].c.id, reigns[0].r[1])}, ${reigns[0].r[1]}–${reigns[0].r[2] ?? "today"}`} />}
        {reigns.length === 0 && f.polity >= 0 && <Stat label="Served" icon="flag" value={<EntityLink kind="country" id={f.polity} />} />}
        <Stat label={f.died !== null ? "Lived" : "Age"} icon="calendar" value={`${age} years`} sub={f.death_cause && f.death_cause !== "natural" ? f.death_cause : undefined} />
      </StatGrid>
      <p className="lead"><RichText text={f.text?.description} /></p>
      {person ? <KinFacts p={person} /> : (
        <Facts rows={[
          ["House", f.dynasty >= 0 ? <EntityLink kind="dynasty" id={f.dynasty} /> : null],
          ["Parent", f.parent >= 0 ? <EntityLink kind="figure" id={f.parent} /> : null],
          ["Children", children.length ? <>{children.map((x, i) => <span key={x.id}>{i ? ", " : ""}<EntityLink kind="figure" id={x.id} /></span>)}</> : null],
        ]} />
      )}
      <Facts rows={[["People", <EntityLink kind="culture" id={f.culture} />]]} />
      {person && person.ties.length > 0 && (
        <Section title="Relationships">
          <ul className="list">{person.ties.map(([k, o, since, ev], i) => (
            <li key={i}><span className="muted">{({ mentor: "Taught", student: "Learned from", rival: "Rival of", friend: "Friend of", patron: "Patron of", protégé: "Protégé of" } as Record<string, string>)[k] ?? k}</span>{" "}
              <EntityLink kind="person" id={o} />{ev >= 0 && <span className="muted small"> · <EntityLink kind="event" id={ev} /></span>}</li>
          ))}</ul>
        </Section>
      )}
      {pid !== undefined && idx.p.military && <MilitaryCareer pid={pid} />}
      {Object.values(f.deeds).some(Boolean) && (
        <Section title="Deeds">
          <div className="reasons">{Object.entries(f.deeds).filter(([, v]) => v).map(([k, v]) => <span key={k} className="reason">{titleCase(k)} <b>{v}</b></span>)}</div>
        </Section>
      )}
      <Section title="In the chronicles">
        <EventList events={idx.eventsFor("figure", f.id)} />
      </Section>
    </div>
  );
}

export function DynastyProfile({ d }: { d: Dynasty }) {
  const { idx } = useNav();
  const members = idx.p.entities.figures.filter((f) => f.dynasty === d.id);
  const rulers = idx.p.entities.countries.flatMap((c) => c.rulers.filter((r) => idx.figure(r[0])?.dynasty === d.id).map((r) => ({ c, r })));
  const last = rulers[rulers.length - 1];
  return (
    <div className="profile">
      <EntityHeader kind="dynasty" id={d.id} name={d.display || d.name} notes={d.notes} kindLabel="Ruling house"
        subtitle={<span>Founded {idx.year(d.founded)} in <EntityLink kind="country" id={d.polity} /></span>} />
      <StatGrid>
        <Stat label="Founder" icon="person" value={<EntityLink kind="figure" id={d.founder} />} />
        <Stat label="Rulers" icon="crown" value={rulers.length} sub={last ? `last: ${last.r[1]}–${last.r[2] ?? "today"}` : undefined} />
      </StatGrid>
      <Facts rows={[
        ["Rose through", d.origin_event >= 0 ? <EntityLink kind="event" id={d.origin_event} /> : null],
        ["People", <EntityLink kind="culture" id={d.culture} />],
        ["Members recorded", members.length],
        ["Family tree", idx.familyOfDynasty.has(d.id) ? <EntityLink kind="family" id={idx.familyOfDynasty.get(d.id)!}>Genealogy, marriages and claims</EntityLink> : null],
      ]} />
      <Section title="Rulers of the house">
        <ol className="list rulers">{rulers.map(({ c, r }, i) => (
          <li key={i}><EntityLink kind="figure" id={r[0]} /> <span className="muted">{idx.title(r[0], c.id, r[1])} of {c.name}, {r[1]}–{r[2] ?? "today"}</span></li>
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
  const daughters = idx.p.entities.cultures.filter((x) => x.parent === c.id || x.secondary === c.id);
  const parent = c.parent !== undefined && c.parent >= 0 ? c.parent : -1;
  const second = c.secondary !== undefined && c.secondary >= 0 ? c.secondary : -1;
  const hs = idx.p.heritage?.summary[String(c.id)];
  const overview = () => (
    <>
      <p className="lead"><RichText text={c.text?.description} /></p>
      <HeritagePortrait cid={c.id} />
      <Facts rows={[
        [second >= 0 ? "Born of" : "Descended from", parent >= 0 ? <><EntityLink kind="culture" id={parent} />{second >= 0 && <> and <EntityLink kind="culture" id={second} /></>}{c.founded ? <span className="muted"> · became distinct around {c.founded}</span> : null}</> : null],
        ["Emerged through", c.origin_event !== undefined && c.origin_event >= 0 ? <EntityLink kind="event" id={c.origin_event} /> : null],
        ["Daughter peoples", daughters.length ? <>{daughters.map((x, i) => <span key={x.id}>{i ? ", " : ""}<EntityLink kind="culture" id={x.id} /></span>)}</> : null],
        ["Inspired by", c.inspirations.map(([k, w]) => `${titleCase(k)}${c.inspirations.length > 1 ? ` (${Math.round(w * 100)}%)` : ""}`).join(" + ")],
        ["Homeland", <EntityLink kind="feature" id={c.landmass} />],
        ["Old faith", <EntityLink kind="religion" id={c.religion} />],
        ["Traditions", hs ? `${hs.own} of their own, ${hs.adopted} taken up from others, ${hs.given} passed on` : null],
      ]} />
      {lang && (
        <Section title={`The ${lang.name} language`}>
          <p className="muted small">Language family {lang.family + 1}{parent >= 0 && <> · descends from <EntityLink kind="culture" id={parent}>{idx.culture(parent)?.language?.name || idx.name("culture", parent)}</EntityLink></>}
            {second >= 0 && <> · borrows heavily from <EntityLink kind="culture" id={second}>{idx.culture(second)?.language?.name || idx.name("culture", second)}</EntityLink></>} · {lang.head_first ? "nouns before adjectives" : "adjectives before nouns"}</p>
          {lang.sound_changes.length > 0 && (
            <div className="reasons" style={{ margin: "6px 0 10px" }} aria-label="Sound changes from its ancestor">
              <span className="muted small">Sound changes:</span>
              {lang.sound_changes.map((sc) => <span key={sc} className="reason">{sc}</span>)}
            </div>
          )}
          <div className="lexicon">{Object.entries(lang.words).map(([k, v]) => <div key={k}><i>{v}</i>{k}</div>)}</div>
        </Section>
      )}
      <Section title="States of this people">
        <ul className="list">{countries.map((x) => <li key={x.id}><EntityLink kind="country" id={x.id} /> <span className="muted">{x.founded}–{x.ended ?? "today"}</span></li>)}</ul>
      </Section>
    </>
  );
  return (
    <div className="profile">
      <EntityHeader kind="culture" id={c.id} name={c.name} notes={c.notes} lore kindLabel="People"
        badge={<span className="legend-swatch" style={{ width: 22, height: 22, marginTop: 8, background: rgb(...regionColour("culture", c.id)) }} aria-hidden="true" />}
        subtitle={<>{c.traits.map((t) => <Chip key={t}>{t}</Chip>)}</>} />
      <StatGrid>
        <Stat label="Townsfolk" icon="users" value={fmtPop(settlements.reduce((a, s) => a + s.population, 0))} sub={`${settlements.length} settlements`} />
        <Stat label="States" icon="flag" value={countries.filter((x) => x.ended === null).length} sub={`${countries.length} in all of history`} />
      </StatGrid>
      <Tabs tabs={[
        { id: "overview", label: "Overview", content: overview },
        { id: "life", label: "Way of life", content: () => <HeritageCategories cid={c.id} cats={["cuisine", "clothing", "customs"]} /> },
        { id: "arts", label: "Arts & letters", content: () => <HeritageCategories cid={c.id} cats={["music", "literature", "arts", "architecture"]} /> },
        { id: "feasts", label: "Festivals & sport", content: () => <HeritageCategories cid={c.id} cats={["festivals", "sports"]} /> },
        { id: "folklore", label: "Folklore", content: () => <HeritageCategories cid={c.id} cats={["folklore"]} /> },
        { id: "influences", label: "Influences", content: () => <Influences cid={c.id} /> },
      ]} />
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
      <EntityHeader kind="religion" id={r.id} name={r.name} notes={r.notes} lore kindLabel={r.kind === "folk" ? "Folk faith" : "Organised faith"}
        badge={<span className="legend-swatch" style={{ width: 22, height: 22, marginTop: 8, background: rgb(...regionColour("religion", r.id)) }} aria-hidden="true" />}
        subtitle={<Chip>{r.structure}</Chip>} />
      <StatGrid>
        <Stat label="Followed in" icon="home" value={settlements.length} sub="settlements" />
        <Stat label="State faith of" icon="flag" value={followers.length} sub="countries" />
      </StatGrid>
      <p className="lead"><RichText text={r.text?.description} /></p>
      <Facts rows={[
        ["Founder", r.founder >= 0 ? <EntityLink kind="figure" id={r.founder} /> : null],
        ["Holy city", r.holy_city >= 0 ? <EntityLink kind="settlement" id={r.holy_city} /> : null],
        ["Founded", r.founding_event >= 0 ? <EntityLink kind="event" id={r.founding_event} /> : "Time immemorial"],
        ["Split from", r.parent >= 0 ? <EntityLink kind="religion" id={r.parent} /> : null],
        ["Offshoots", children.length ? <>{children.map((x, i) => <span key={x.id}>{i ? ", " : ""}<EntityLink kind="religion" id={x.id} /></span>)}</> : null],
        ["Countries", followers.length ? <>{followers.map((c, i) => <span key={c.id}>{i ? ", " : ""}<EntityLink kind="country" id={c.id} /></span>)}</> : "None today"],
      ]} />
      <Section title="Deities and principles">
        <div className="lexicon">{r.deities.map((d, i) => <div key={i}><i>{d.name}</i>{d.domain} · {d.rank}</div>)}</div>
      </Section>
      <Section title="In the chronicles">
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
  const measure = f.data.length_km ? ["Length", `${fmtNum(f.data.length_km)} km`] : f.data.peak_m ? ["Highest peak", `${fmtNum(f.data.peak_m)} m`]
    : f.data.area_km2 ? ["Area", `${fmtPop(f.data.area_km2)} km²`] : null;
  return (
    <div className="profile">
      <EntityHeader kind="feature" id={f.id} name={f.name} notes={f.notes} kindLabel={titleCase(f.kind)} />
      <StatGrid>
        {measure && <Stat label={measure[0]} icon={f.kind === "river" ? "wave" : "ruler"} value={measure[1]} />}
        <Stat label="Settlements" icon="home" value={near.length} sub={f.kind === "river" ? "on its banks" : undefined} />
      </StatGrid>
      <p className="lead"><RichText text={f.text?.description} /></p>
      <Facts rows={[
        ["Flows into", f.kind === "river" ? (f.data.parent >= 0 ? <EntityLink kind="feature" id={f.data.parent} /> : f.data.outlet_kind === "sea" ? "the sea" : "a lake") : null],
        ["Tributaries", tributaries.length ? <>{tributaries.map((t, i) => <span key={t.id}>{i ? ", " : ""}<EntityLink kind="feature" id={t.id} /></span>)}</> : null],
        ["Named by", f.named_by !== undefined ? <EntityLink kind="culture" id={f.named_by} /> : null],
        ["Sacred to", sacred.length ? <>{sacred.map((r, i) => <span key={r.id}>{i ? ", " : ""}<EntityLink kind="religion" id={r.id} /></span>)}</> : null],
      ]} />
      {near.length > 0 && (
        <Section title={f.kind === "river" ? "Along its course" : "Settlements"}>
          <div className="place-grid">{near.slice(0, 20).map((s) => (
            <div key={s.id}><EntityLink kind="settlement" id={s.id} /><span className="muted">{fmtPop(s.population)}</span></div>
          ))}</div>
        </Section>
      )}
    </div>
  );
}
