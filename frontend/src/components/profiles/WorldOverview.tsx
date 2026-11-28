import { useMemo, useState } from "react";
import { fmtPop } from "../../world";
import { Callout, EntityLink, Flag, RichText, Section, Stat, StatGrid, useNav } from "../common";
import Icon from "../icons";
import { EventList } from "./EventList";

function readTipsDismissed(): boolean {
  try {
    return localStorage.getItem("atlas.tips.dismissed") === "1";
  } catch {
    return false;
  }
}

export default function WorldOverview() {
  const { idx, select } = useNav();
  const p = idx.p;
  const [sort, setSort] = useState<"population" | "area" | "name">("population");
  const [tips, setTips] = useState(!readTipsDismissed());
  const alive = p.entities.countries.filter((c) => c.ended === null && c.stats);
  alive.sort((a, b) => sort === "name" ? a.name.localeCompare(b.name) :
    sort === "area" ? b.stats!.area_km2 - a.stats!.area_km2 : b.stats!.population - a.stats!.population);
  const maxPop = Math.max(1, ...alive.map((c) => c.stats!.population));
  const fallen = p.entities.countries.filter((c) => c.ended !== null);
  const cities = p.entities.settlements.filter((s) => s.ruined === null).sort((a, b) => b.population - a.population).slice(0, 8);
  const major = p.entities.events.filter((e) => e.importance >= 4);

  const interesting = useMemo(() => {
    const picks: { kind: "settlement" | "event" | "figure"; id: number }[] = [];
    p.entities.settlements.forEach((s) => { if (s.landmarks.length || s.owners.length > 3) picks.push({ kind: "settlement", id: s.id }); });
    p.entities.events.forEach((e) => { if (e.importance >= 3) picks.push({ kind: "event", id: e.id }); });
    p.entities.figures.forEach((f) => { if (f.epithet) picks.push({ kind: "figure", id: f.id }); });
    return picks;
  }, [p]);

  const dismissTips = () => {
    setTips(false);
    try { localStorage.setItem("atlas.tips.dismissed", "1"); } catch { /* storage unavailable */ }
  };

  return (
    <div className="profile">
      <div className="entity-kind"><Icon name="globe" size={14} />World</div>
      <h2 className="entity-title" style={{ marginTop: 6 }}>{p.name}</h2>
      <div className="entity-subtitle">{p.setting.label} · {p.world.era} · {p.presentYear} {p.calendar}</div>

      {tips && (
        <div className="tips card">
          <h3><Icon name="compass" size={18} />Start exploring</h3>
          <ul>
            <li>Click any country or town on the map, or a name in the text.</li>
            <li>Press <b>play</b> on the timeline to watch {p.presentYear} years of borders unfold.</li>
            <li>Switch map types above the map: peoples, faiths, terrain, climate.</li>
            <li>Press <span className="kbd">/</span> to search, <span className="kbd">?</span> for all shortcuts.</li>
          </ul>
          <button className="text-btn" style={{ marginTop: 8 }} onClick={dismissTips}>Got it, hide this</button>
        </div>
      )}

      <StatGrid>
        <Stat label="People" icon="users" value={fmtPop(p.world.population)} sub={`${p.world.settlements} settlements`} />
        <Stat label="States" icon="flag" value={p.world.countries} sub={`${fallen.length} have vanished`} />
        <Stat label="Recorded history" icon="scroll" value={`${p.presentYear} yrs`} sub={`${p.entities.events.length.toLocaleString()} events`} />
        <Stat label="Era" icon="clock" value={p.world.era} sub={p.world.tech_label} />
      </StatGrid>
      <button className="btn" style={{ marginTop: 10 }} onClick={() => select(interesting[Math.floor(Math.random() * interesting.length)])}
        disabled={!interesting.length}>
        <Icon name="dice" size={16} />Take me somewhere interesting
      </button>

      <Section title="The world today">
        {p.tensions.slice(0, 6).map((t, i) => <Callout key={i} severity={t.severity}><RichText text={t.text} /></Callout>)}
        {p.tensions.length === 0 && <p className="muted">An unusually quiet age.</p>}
        {p.tensions.length > 6 && <p className="muted small">…and {p.tensions.length - 6} more simmering issues, listed on each country's page.</p>}
      </Section>

      <Section title={`Countries (${alive.length})`} right={
        <select value={sort} onChange={(e) => setSort(e.target.value as typeof sort)} aria-label="Sort countries">
          <option value="population">By population</option><option value="area">By area</option><option value="name">By name</option>
        </select>}>
        <table className="country-table">
          <thead><tr><th style={{ width: 34 }}><span className="sr-only">Flag</span></th><th>Country</th><th style={{ width: 120 }}>Population</th></tr></thead>
          <tbody>
            {alive.map((c) => (
              <tr key={c.id}>
                <td><Flag flag={c.flag} size={26} /></td>
                <td><EntityLink kind="country" id={c.id} /><div className="muted small">{p.governments[c.stats!.government]?.label}</div></td>
                <td>{fmtPop(c.stats!.population)}<div className="pop-bar" aria-hidden="true"><span style={{ width: `${(c.stats!.population / maxPop) * 100}%` }} /></div></td>
              </tr>
            ))}
          </tbody>
        </table>
      </Section>

      <Section title="Great cities">
        <div className="place-grid">{cities.map((s) => (
          <div key={s.id}><EntityLink kind="settlement" id={s.id} /><span className="muted">{fmtPop(s.population)}</span></div>
        ))}</div>
      </Section>

      <Section title="Peoples and faiths">
        <div className="reasons">
          {p.entities.cultures.map((c) => <span key={`c${c.id}`} className="reason"><Icon name="users" size={12} /><EntityLink kind="culture" id={c.id} /></span>)}
          {p.entities.religions.map((r) => <span key={`r${r.id}`} className="reason"><Icon name="sparkles" size={12} /><EntityLink kind="religion" id={r.id} /></span>)}
        </div>
      </Section>

      <Section title="Turning points">
        <EventList events={major} />
      </Section>

      <Section title={`Vanished states (${fallen.length})`}>
        <div className="place-grid">{fallen.slice(0, 24).map((c) => (
          <div key={c.id}><EntityLink kind="country" id={c.id} /><span className="muted">{c.founded}–{c.ended}</span></div>
        ))}</div>
      </Section>
    </div>
  );
}
