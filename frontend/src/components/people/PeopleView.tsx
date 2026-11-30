// The People tab: the population of the world. Families and houses, notable people, migrations, and a census of
// each nation. People and families open in the details panel.
import { useMemo, useState } from "react";
import type { Family } from "../../types";
import { fmtNum } from "../../world";
import { EntityLink, Section, Stat, StatGrid, useNav } from "../common";
import Icon from "../icons";
import CountryPeople, { ClassBar } from "./CountryPeople";
import { InfluenceMatrix } from "../culture/Heritage";
import { FAMILY_KIND, MIGRATION, STATUS, occupation, titleOf } from "./labels";

type Tab = "overview" | "families" | "people" | "migration" | "census" | "cultures";
const TABS: [Tab, string][] = [["overview", "Overview"], ["families", "Families"], ["people", "Notable people"],
  ["migration", "Migration"], ["census", "Census"], ["cultures", "Cultures"]];
const KIND_ORDER: Family["kind"][] = ["royal", "noble", "political", "industrial", "merchant", "gentry", "common"];

export default function PeopleView() {
  const { idx, select } = useNav();
  const soc = idx.p.society;
  const [tab, setTab] = useState<Tab>("overview");
  const alive = useMemo(() => idx.p.entities.countries.filter((c) => c.ended === null && c.stats).sort((a, b) => a.name.localeCompare(b.name)), [idx]);
  const [country, setCountry] = useState<number>(-1);
  const [kind, setKind] = useState<string>("great");
  const [q, setQ] = useState("");
  const [living, setLiving] = useState(true);
  const [ongoing, setOngoing] = useState(false);
  if (!soc) return <div className="center-message">This world has no census yet. Reopen it to gather its people.</div>;
  const needle = q.trim().toLowerCase();

  const families = soc.families.filter((f) =>
    (country < 0 || f.country === country)
    && (kind === "all" || (kind === "great" ? ["royal", "noble", "political", "merchant", "industrial"].includes(f.kind) : f.kind === kind))
    && (!living || f.status !== "extinct" && f.status !== "remembered")
    && (!needle || (f.display || f.name).toLowerCase().includes(needle)))
    .sort((a, b) => KIND_ORDER.indexOf(a.kind) - KIND_ORDER.indexOf(b.kind) || b.members.length - a.members.length);
  const careers = idx.p.military?.careers ?? {};
  const notables = soc.people.filter((p) => p.died === null && (p.notable || p.title || careers[String(p.id)]?.post)
    && (country < 0 || p.country === country) && (!needle || p.name.toLowerCase().includes(needle) || occupation(p.notable || p.occupation).includes(needle)))
    .sort((a, b) => (b.title ? 1 : 0) - (a.title ? 1 : 0) || a.name.localeCompare(b.name));
  const migrations = soc.migrations.filter((m) => (country < 0 || m.to_country === country || m.from_country === country)
    && (!ongoing || m.status === "ongoing")).sort((a, b) => b.year - a.year);
  const living_n = soc.people.filter((p) => p.died === null).length;
  const countrySelect = (
    <label className="field-inline small">Country{" "}
      <select value={country} onChange={(e) => setCountry(Number(e.target.value))}>
        <option value={-1}>{tab === "census" ? "Choose a country" : "All countries"}</option>
        {alive.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
      </select>
    </label>
  );
  const search = (placeholder: string) => (
    <input type="search" className="input small" placeholder={placeholder} value={q} onChange={(e) => setQ(e.target.value)} aria-label={placeholder} />
  );

  return (
    <div className="people-view">
      <div className="people-head">
        <h2><Icon name="users" size={20} /> People of {idx.p.name}</h2>
        <div className="segmented" role="tablist" aria-label="People sections">
          {TABS.map(([k, label]) => <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}>{label}</button>)}
        </div>
      </div>
      <div className="people-body">
        {tab === "overview" && (
          <>
            <StatGrid>
              <Stat label="People recorded" icon="person" value={fmtNum(soc.people.length)} sub={`${fmtNum(living_n)} living`} />
              <Stat label="Families" icon="home" value={fmtNum(soc.families.length)}
                sub={`${soc.families.filter((f) => f.kind === "royal" || f.kind === "noble").length} royal and noble`} />
              <Stat label="Migrations" icon="compass" value={fmtNum(soc.migrations.length)}
                sub={`${soc.migrations.filter((m) => m.status === "ongoing").length} under way`} />
              <Stat label="Communities" icon="users" value={fmtNum(soc.communities.length)} sub="minorities left by migration" />
            </StatGrid>
            <Section title="The world's classes">
              <ClassBar classes={soc.demographics.world.classes} labels={soc.classes.labels} />
            </Section>
            <Section title="Crowned heads and pretenders">
              <ul className="list">{soc.people.filter((p) => p.died === null && (p.title === "monarch" || p.title === "heir" || p.title === "pretender")).map((p) => (
                <li key={p.id}><EntityLink kind="person" id={p.id} /> <span className="muted small">{titleOf(p)}
                  {p.family >= 0 && <> · <EntityLink kind="family" id={p.family} /></>}{p.country >= 0 && <> · <EntityLink kind="country" id={p.country} /></>}</span></li>
              ))}</ul>
            </Section>
            <Section title="Feuds">
              <ul className="list">{soc.families.filter((f) => f.status !== "extinct").flatMap((f) => f.rivals.filter((r) => r.family > f.id
                && soc.families[r.family].status !== "extinct").map((r) => ({ f, r }))).slice(0, 12).map(({ f, r }) => (
                <li key={`${f.id}-${r.family}`}><EntityLink kind="family" id={f.id} /> <span className="muted">vs</span> <EntityLink kind="family" id={r.family} />
                  {r.event >= 0 && <span className="muted small"> · since <EntityLink kind="event" id={r.event} /></span>}</li>
              ))}</ul>
            </Section>
          </>
        )}
        {tab === "families" && (
          <>
            <div className="filter-row">
              {countrySelect}
              <div className="news-filters" role="group" aria-label="Kinds of family">
                {[["great", "Great families"], ["royal", "Royal"], ["noble", "Noble"], ["merchant", "Merchant"], ["industrial", "Industrial"],
                  ["political", "Political"], ["gentry", "Kin of the famous"], ["common", "Townsfolk"], ["all", "All"]].map(([k, label]) => (
                  <button key={k} type="button" className="legend-toggle" aria-pressed={kind === k} onClick={() => setKind(k)}>{label}</button>
                ))}
              </div>
              <label className="switch small inline"><span>Living lines only</span>
                <input type="checkbox" role="switch" checked={living} onChange={(e) => setLiving(e.target.checked)} /></label>
              {search("Find a family")}
            </div>
            <div className="card-grid">
              {families.slice(0, 120).map((f) => (
                <button key={f.id} type="button" className="family-card" onClick={() => select({ kind: "family", id: f.id })}>
                  <b>{f.display || f.name}</b>
                  <span className="muted small">{FAMILY_KIND[f.kind]}{f.seat >= 0 ? ` · ${idx.name("settlement", f.seat)}` : ""}</span>
                  <span className="small">{STATUS[f.status] ?? f.status} · {f.members.length} recorded · since {f.founded > 0 ? f.founded : "ancient times"}</span>
                </button>
              ))}
            </div>
            {families.length > 120 && <p className="muted small">Showing 120 of {families.length}. Narrow the search to see more.</p>}
            {!families.length && <p className="muted">No family matches.</p>}
          </>
        )}
        {tab === "people" && (
          <>
            <div className="filter-row">{countrySelect}{search("Find a person or a trade")}</div>
            <div className="card-grid">
              {notables.slice(0, 150).map((p) => (
                <button key={p.id} type="button" className="family-card" onClick={() => select({ kind: "person", id: p.id })}>
                  <b>{p.name}</b>
                  <span className="muted small">{p.title ? titleOf(p) : careers[String(p.id)]?.post ? careers[String(p.id)].post!.title : occupation(p.notable)}{p.home >= 0 ? ` · ${idx.name("settlement", p.home)}` : ""}</span>
                  <span className="small">aged {idx.p.presentYear - p.born}{p.family >= 0 ? ` · ${idx.name("family", p.family)}` : ""}</span>
                </button>
              ))}
            </div>
            {notables.length > 150 && <p className="muted small">Showing 150 of {notables.length}.</p>}
          </>
        )}
        {tab === "migration" && (
          <>
            <div className="filter-row">{countrySelect}
              <label className="switch small inline"><span>Under way only</span>
                <input type="checkbox" role="switch" checked={ongoing} onChange={(e) => setOngoing(e.target.checked)} /></label>
            </div>
            <table className="data-table">
              <thead><tr><th>When</th><th>Who</th><th>From</th><th>To</th><th className="num">People</th><th>Why</th></tr></thead>
              <tbody>{migrations.slice(0, 200).map((m) => (
                <tr key={m.id}>
                  <td>{m.status === "ongoing" ? <span className="chip">ongoing</span> : m.year}</td>
                  <td>{MIGRATION[m.kind] ?? m.kind}{m.family !== undefined && m.family >= 0 && <> · <EntityLink kind="family" id={m.family} /></>}
                    <div className="muted small"><EntityLink kind="culture" id={m.culture} /></div></td>
                  <td>{m.from_settlement >= 0 ? <EntityLink kind="settlement" id={m.from_settlement} /> : m.from_province !== undefined && m.from_province >= 0
                    ? <>countryside of <EntityLink kind="province" id={m.from_province} /></> : "the countryside"}
                    <div className="muted small"><EntityLink kind="country" id={m.from_country} /></div></td>
                  <td>{m.to_settlement >= 0 ? <EntityLink kind="settlement" id={m.to_settlement} /> : "—"}
                    <div className="muted small"><EntityLink kind="country" id={m.to_country} /></div></td>
                  <td className="num">{fmtNum(m.people)}</td>
                  <td>{m.event >= 0 ? <EntityLink kind="event" id={m.event} /> : <span className="muted">wages and peace</span>}</td>
                </tr>
              ))}</tbody>
            </table>
            {soc.communities.length > 0 && (
              <Section title="Communities left behind">
                <ul className="list">{soc.communities.filter((c) => country < 0 || idx.settlement(c.settlement).owners.at(-1)?.[0] === country).map((c) => (
                  <li key={c.id}><EntityLink kind="culture" id={c.culture} form="adj" /> community in <EntityLink kind="settlement" id={c.settlement} />
                    <span className="muted small"> · {Math.round(c.share * 100)}% of the town · since {c.since}</span></li>
                ))}</ul>
              </Section>
            )}
          </>
        )}
        {tab === "cultures" && (
          <>
            <p className="prose" style={{ marginTop: 12 }}>Every people keeps its own cuisine, dress, music, letters, sport, festivals, customs,
              building, folklore and arts, and takes up others' through rule, trade, migrants, faith, royal marriages, neighbours, colonists
              and war. Each cell counts the traditions a people (row) took up from another (column).</p>
            <InfluenceMatrix />
            {idx.p.entities.cultures.some((c) => c.secondary !== undefined && c.secondary >= 0) && (
              <Section title="Peoples born of contact">
                <ul className="list">{idx.p.entities.cultures.filter((c) => c.secondary !== undefined && c.secondary >= 0).map((c) => (
                  <li key={c.id}><EntityLink kind="culture" id={c.id} /> <span className="muted small">from the <EntityLink kind="culture" id={c.parent ?? -1} /> and
                    the <EntityLink kind="culture" id={c.secondary!} />{c.founded ? `, around ${c.founded}` : ""}</span></li>
                ))}</ul>
              </Section>
            )}
          </>
        )}
        {tab === "census" && (
          <>
            <div className="filter-row">{countrySelect}</div>
            {country >= 0 ? <div className="census"><CountryPeople cid={country} /></div>
              : <div className="card-grid">{alive.map((c) => {
                const d = soc.demographics.countries[String(c.id)];
                return (
                  <button key={c.id} type="button" className="family-card" onClick={() => setCountry(c.id)}>
                    <b>{c.name}</b>
                    {d && <span className="small">median age {d.median_age} · life expectancy {Math.round(d.life_expectancy)} · {Math.round(d.literacy * 100)}% literate</span>}
                  </button>
                );
              })}</div>}
          </>
        )}
      </div>
    </div>
  );
}
