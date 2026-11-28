import { useState } from "react";
import { fmtNum, fmtPop, titleCase } from "../../world";
import { EntityLink, Facts, Flag, RichText, Section, useNav } from "../common";
import { EventList } from "./EventList";

export default function WorldOverview() {
  const { idx } = useNav();
  const p = idx.p;
  const [sort, setSort] = useState<"population" | "area" | "name">("population");
  const alive = p.entities.countries.filter((c) => c.ended === null && c.stats);
  alive.sort((a, b) => sort === "name" ? a.name.localeCompare(b.name) :
    sort === "area" ? b.stats!.area_km2 - a.stats!.area_km2 : b.stats!.population - a.stats!.population);
  const fallen = p.entities.countries.filter((c) => c.ended !== null);
  const cities = p.entities.settlements.filter((s) => s.ruined === null).sort((a, b) => b.population - a.population).slice(0, 8);
  const major = p.entities.events.filter((e) => e.importance >= 4);

  return (
    <div className="profile">
      <header className="entity-header">
        <div className="entity-kind">world</div>
        <h2 className="entity-title">{p.name}</h2>
        <div className="entity-subtitle muted">{p.setting.label} · {p.world.era} · year {p.presentYear} {p.calendar}</div>
      </header>
      <p className="lead">
        A snapshot of a world in the year {p.presentYear} {p.calendar}, after {p.presentYear} years of recorded history.
        {" "}{fmtPop(p.world.population)} people live in {p.world.countries} states and {p.world.settlements} settlements;
        {" "}{p.world.ruins} ruined towns and {fallen.length} vanished states belong to the past.
      </p>
      <Facts rows={[
        ["Technology", p.world.tech_label],
        ["Eras", <>{p.eras.map((e, i) => <span key={e.key}>{i ? " → " : ""}{e.label} ({e.start})</span>)}</>],
        ["Cultures", <>{p.entities.cultures.map((c, i) => <span key={c.id}>{i ? ", " : ""}<EntityLink kind="culture" id={c.id} /></span>)}</>],
        ["Faiths", <>{p.entities.religions.map((r, i) => <span key={r.id}>{i ? ", " : ""}<EntityLink kind="religion" id={r.id} /></span>)}</>],
        ["Unclaimed land", `${Math.round(p.world.unclaimed_land_share * 100)}%`],
        ["Seed", String(p.config.seed)],
      ]} />

      <Section title="The world today">
        <ul className="tensions">
          {p.tensions.slice(0, 10).map((t, i) => <li key={i} className={`sev-${t.severity}`}><RichText text={t.text} /></li>)}
          {p.tensions.length === 0 && <li className="muted">An unusually quiet age.</li>}
        </ul>
      </Section>

      <Section title={`Countries (${alive.length})`} right={
        <select value={sort} onChange={(e) => setSort(e.target.value as typeof sort)}>
          <option value="population">by population</option><option value="area">by area</option><option value="name">by name</option>
        </select>}>
        <table className="country-table">
          <thead><tr><th></th><th>Country</th><th>Government</th><th>Population</th><th>Area km²</th></tr></thead>
          <tbody>
            {alive.map((c) => (
              <tr key={c.id}>
                <td><Flag flag={c.flag} size={24} /></td>
                <td><EntityLink kind="country" id={c.id} /></td>
                <td className="muted">{titleCase(p.governments[c.stats!.government]?.label || "")}</td>
                <td>{fmtPop(c.stats!.population)}</td>
                <td>{fmtNum(c.stats!.area_km2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Section>

      <Section title="Largest cities">
        <div className="settlement-list">{cities.map((s) => (
          <div key={s.id}><EntityLink kind="settlement" id={s.id} /> <span className="muted">{fmtPop(s.population)} · <EntityLink kind="country" id={s.owners[s.owners.length - 1][0]} /></span></div>
        ))}</div>
      </Section>

      <Section title="Turning points">
        <EventList events={major} />
      </Section>

      <Section title={`Vanished states (${fallen.length})`}>
        <div className="settlement-list">{fallen.slice(0, 30).map((c) => (
          <div key={c.id}><EntityLink kind="country" id={c.id} /> <span className="muted">{c.founded}–{c.ended}</span></div>
        ))}</div>
      </Section>
    </div>
  );
}
