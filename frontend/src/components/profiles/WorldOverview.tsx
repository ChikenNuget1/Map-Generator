import { useMemo, useState } from "react";
import { fmtPop } from "../../world";
import type { Culture } from "../../types";
import { Callout, EntityLink, Flag, RichText, Section, Stat, StatGrid, useNav } from "../common";
import PriceChart from "../PriceChart";
import { NewsCard } from "../news/NewsFeed";
import Icon from "../icons";
import { EventList } from "./EventList";

function readTipsDismissed(): boolean {
  try {
    return localStorage.getItem("atlas.tips.dismissed") === "1";
  } catch {
    return false;
  }
}

function CultureNode({ c, kidsOf }: { c: Culture; kidsOf: (id: number) => Culture[] }) {
  const kids = kidsOf(c.id);
  return (
    <li>
      <EntityLink kind="culture" id={c.id} />
      {c.language?.name && <span className="muted"> · {c.language.name}</span>}
      {c.founded ? <span className="muted"> · from {c.founded}</span> : null}
      {kids.length > 0 && <ul>{kids.map((k) => <CultureNode key={k.id} c={k} kidsOf={kidsOf} />)}</ul>}
    </li>
  );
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
  const works = useMemo(() => {
    const perRole = new Map<string, number>();
    const picked = p.entities.events.filter((e) => e.type === "work")
      .sort((a, b) => b.importance - a.importance || b.year - a.year)
      .filter((e) => {
        const n = perRole.get(e.data.role) || 0;
        if (n >= 2) return false;
        perRole.set(e.data.role, n + 1);
        return true;
      })
      .slice(0, 10);
    return picked.sort((a, b) => a.year - b.year);
  }, [p]);
  const families = useMemo(() => {
    const roots = p.entities.cultures.filter((c) => c.parent === undefined || c.parent < 0);
    const byFamily = new Map<number, Culture[]>();
    for (const c of roots) {
      const fam = c.language?.family ?? c.id;
      byFamily.set(fam, [...(byFamily.get(fam) || []), c]);
    }
    return [...byFamily.entries()].sort((a, b) => a[0] - b[0]);
  }, [p]);
  const children = (id: number) => p.entities.cultures.filter((c) => c.parent === id);
  // the most important story of each nation this week, official or international first
  const headlines = useMemo(() => {
    // one story per nation, and never two of the same kind: the front page should read like a world, not a template
    const shape = (h: string) => h.replace(/\[\[[^\]]+\]\]/g, "X").replace(/\*[^*]+\*/g, "N");
    const pool = (p.news?.items || []).filter((it) => it.days >= 0 && ["official", "international", "economic", "local"].includes(it.category))
      .sort((a, b) => b.importance - a.importance || a.days - b.days);
    const seenCountry = new Set<number>(), seenShape = new Set<string>(), seenTopic = new Set<string>(), out: typeof pool = [];
    for (const it of pool) {
      const topic = it.topic && it.topic !== it.category ? it.topic : "";
      if (seenCountry.has(it.country) || seenShape.has(shape(it.headline)) || (topic && seenTopic.has(topic))) continue;
      seenCountry.add(it.country);
      seenShape.add(shape(it.headline));
      if (topic) seenTopic.add(topic);
      out.push(it);
      if (out.length >= 6) break;
    }
    return out;
  }, [p]);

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

      {headlines.length > 0 && (
        <Section title="Around the world">
          {headlines.map((it) => <NewsCard key={it.id} it={it} showCountry />)}
        </Section>
      )}

      <Section title="Peoples and their languages">
        <ul className="lineage">
          {families.map(([fam, roots]) => (
            <li key={fam}>
              <span className="muted small">Language family {fam + 1}</span>
              <ul>{roots.map((c) => <CultureNode key={c.id} c={c} kidsOf={children} />)}</ul>
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Faiths">
        <div className="reasons">
          {p.entities.religions.map((r) => <span key={`r${r.id}`} className="reason"><Icon name="sparkles" size={12} /><EntityLink kind="religion" id={r.id} /></span>)}
        </div>
      </Section>

      {p.priceHistory && p.priceHistory.years.length > 2 && (
        <Section title="Markets through history">
          <PriceChart data={p.priceHistory} />
        </Section>
      )}

      {works.length > 0 && (
        <Section title="Thinkers, artists and makers">
          <ul className="list">{works.map((e) => {
            const author = e.participants.find((x) => x.kind === "figure");
            return (
              <li key={e.id}>
                <EntityLink kind="event" id={e.id} /> <span className="muted">· {e.year}</span>
                {author && <div className="muted small"><EntityLink kind="figure" id={author.id} />, {e.data.role}</div>}
              </li>
            );
          })}</ul>
        </Section>
      )}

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
