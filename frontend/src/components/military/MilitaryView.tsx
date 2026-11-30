// The Military tab: the world's armed forces as a dashboard, with drill-downs into each country's military.
import { useId, useMemo, useState } from "react";
import type { MilCountry, MilDesign, MilInstallation } from "../../types";
import { Callout, Chip, EntityLink, RichText, Section, Stat, useNav } from "../common";
import { BarList, Column, CountryName, SortTable, fmtMoney, useMoney } from "../economy/parts";
import Icon from "../icons";
import { ChronicleList, CountryMilitary, kitLabel, useMil } from "./MilitaryProfiles";
import { CATEGORY, CHRONICLE_GROUP, CHRONICLE_GROUPS, DESIGN_STATUS, DOCTRINE, DOMAIN, FORCE_KIND, INSTALLATION_KIND, INSTALLATION_STATUS,
  MODEL, PROGRAMME_STATUS, RECRUITMENT, REPUTATION, SEVERITY, fmtCount } from "./labels";

export type MilitaryTab = "overview" | "countries" | "personnel" | "equipment" | "infrastructure" | "doctrine" | "industry" | "intelligence" | "history";
export interface MilitaryFocus { tab: MilitaryTab; country: number | null }
const TABS: [MilitaryTab, string][] = [
  ["overview", "Overview"], ["countries", "Countries"], ["personnel", "Personnel"], ["equipment", "Equipment"],
  ["infrastructure", "Infrastructure"], ["doctrine", "Doctrine"], ["industry", "Industry"], ["intelligence", "Intelligence"],
  ["history", "Military history"],
];

export default function MilitaryView({ focus, setFocus, onShowMap }: { focus: MilitaryFocus; setFocus: (f: MilitaryFocus) => void; onShowMap: () => void }) {
  const M = useMil();
  const base = useId();
  if (!M) {
    return (
      <div className="economy-view"><div className="econ-empty">
        <Icon name="shield" size={40} />
        <h2>No armed forces recorded yet</h2>
        <p className="muted">Reopen this world to raise its armies, or use <b>Regenerate → New militaries</b>.</p>
      </div></div>
    );
  }
  const openCountry = (cid: number) => setFocus({ tab: "countries", country: cid });
  const onKey = (e: React.KeyboardEvent, i: number) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    e.preventDefault();
    const next = TABS[(i + (e.key === "ArrowRight" ? 1 : TABS.length - 1)) % TABS.length][0];
    setFocus({ ...focus, tab: next });
    document.getElementById(`${base}-tab-${next}`)?.focus();
  };
  return (
    <div className="economy-view military-view">
      <div className="econ-inner">
        <Header />
        <div className="tabs econ-tabs" role="tablist" aria-label="Military sections">
          {TABS.map(([k, label], i) => (
            <button key={k} id={`${base}-tab-${k}`} role="tab" aria-selected={focus.tab === k} aria-controls={`${base}-panel`}
              tabIndex={focus.tab === k ? 0 : -1} onKeyDown={(e) => onKey(e, i)}
              onClick={() => setFocus({ tab: k, country: k === "countries" ? null : focus.country })}>{label}</button>
          ))}
        </div>
        <div role="tabpanel" id={`${base}-panel`} aria-labelledby={`${base}-tab-${focus.tab}`} className="econ-panel">
          {focus.tab === "overview" && <Overview openCountry={openCountry} />}
          {focus.tab === "countries" && (focus.country !== null
            ? <CountryDetail cid={focus.country} onBack={() => setFocus({ ...focus, country: null })} />
            : <CountriesTable openCountry={openCountry} />)}
          {focus.tab === "personnel" && <PersonnelTab openCountry={openCountry} />}
          {focus.tab === "equipment" && <EquipmentTab />}
          {focus.tab === "infrastructure" && <InfrastructureTab onShowMap={onShowMap} />}
          {focus.tab === "doctrine" && <DoctrineTab openCountry={openCountry} />}
          {focus.tab === "industry" && <IndustryTab openCountry={openCountry} />}
          {focus.tab === "intelligence" && <IntelligenceTab />}
          {focus.tab === "history" && <HistoryTab />}
        </div>
      </div>
    </div>
  );
}

function useRows() {
  const M = useMil()!;
  return useMemo(() => Object.values(M.countries), [M]);
}

function Header() {
  const { idx } = useNav();
  const M = useMil()!;
  const { currency } = useMoney();
  const rows = useRows();
  const biggest = rows.reduce((a, b) => (b.personnel.active > a.personnel.active ? b : a));
  const best = rows.reduce((a, b) => (b.assessment.operational > a.assessment.operational ? b : a));
  return (
    <header className="econ-header">
      <div className="entity-kind"><Icon name="shield" size={14} />Military</div>
      <h2 className="entity-title">The world's armed forces</h2>
      <div className="entity-subtitle">{idx.p.world.era} · {rows.length} states under arms · money in the <i>{currency}</i></div>
      <div className="econ-stats">
        <Stat label="Under arms" icon="shield" value={fmtCount(M.world.active)} sub={`${fmtCount(M.world.reserve)} in reserve`} />
        <Stat label="Defence spending" icon="coins" value={fmtMoney(M.world.budget)} sub={`${currency} a year`} />
        <Stat label="Largest force" icon="users" value={<EntityLink kind="country" id={biggest.country} />} sub={fmtCount(biggest.personnel.active)} />
        <Stat label="Most capable" icon="swords" value={<EntityLink kind="country" id={best.country} />} sub={`${best.assessment.operational} ready · ${best.assessment.theoretical} on paper`} />
        <Stat label="Wars under way" icon="flag" value={M.world.at_war.length} sub={M.world.at_war.length ? idx.name("event", M.world.at_war[0]) : "the world is at peace"} />
      </div>
    </header>
  );
}

// ------------------------------------------------------------------ overview
function Overview({ openCountry }: { openCountry: (c: number) => void }) {
  const { idx } = useNav();
  const M = useMil()!;
  const rows = useRows();
  const ranked = [...rows].sort((a, b) => b.assessment.theoretical - a.assessment.theoretical);
  const recent = useMemo(() => M.chronicle.filter((e) => e.importance >= 2).map((e) => e.id).slice(-60), [M]);
  const docs = rows.reduce<Record<string, number>>((acc, r) => { acc[r.doctrine.primary] = (acc[r.doctrine.primary] || 0) + 1; return acc; }, {});
  return (
    <>
      <div className="econ-grid">
        <Section title="Balance of power" right={<span className="legend-inline small"><span><span className="swatch theo" />On paper</span><span><span className="swatch" style={{ background: "var(--series-1)" }} />Ready to fight</span></span>}>
          <div className="power-list">{ranked.map((r) => (
            <div key={r.country} className="power-row">
              <button type="button" className="link" onClick={() => openCountry(r.country)}>{idx.name("country", r.country)}</button>
              <span className="bar-track" role="img" aria-label={`${r.assessment.theoretical} on paper, ${r.assessment.operational} ready`}>
                <span className="bar theo" style={{ width: `${r.assessment.theoretical}%` }} />
                <span className="bar oper" style={{ width: `${r.assessment.operational}%` }} />
              </span>
              <span className="num small">{r.assessment.operational} / {r.assessment.theoretical}</span>
            </div>
          ))}</div>
          <p className="muted small">Each state against the strongest in the world. The gap between the bars is equipment that would not leave its depots,
            training not done and officers distracted by politics.</p>
        </Section>
        <Section title="Doctrines of the world">
          <BarList rows={Object.entries(docs).sort((a, b) => b[1] - a[1]).map(([k, n]) => ({
            key: k, label: DOCTRINE[k] ?? k, value: n, display: `${n} state${n === 1 ? "" : "s"}`, colour: "var(--series-3)" }))} />
        </Section>
        <Section title="Wars under way">
          {M.world.at_war.length ? <ul className="list">{M.world.at_war.map((w) => <li key={w}><EntityLink kind="event" id={w} /></li>)}</ul>
            : <p className="muted">No war is being fought today.</p>}
          <Section title="Largest arms exporters">
            {M.world.exporters.length ? <BarList rows={M.world.exporters.map(([c, v]) => ({
              key: c, label: <CountryName id={c} flag={false} />, value: v, display: fmtMoney(v), colour: "var(--series-2)" }))} />
              : <p className="muted">No state sells arms abroad.</p>}
          </Section>
        </Section>
      </div>
      <Section title="Recent military history"><ChronicleList ids={recent} limit={12} /></Section>
      <Integrity />
    </>
  );
}

function Integrity() {
  const M = useMil()!;
  const [open, setOpen] = useState(false);
  const counts = { error: 0, warning: 0, note: 0 };
  for (const i of M.issues) counts[i.severity]++;
  return (
    <Section title="Integrity checks" right={<button className="text-btn" onClick={() => setOpen(!open)} aria-expanded={open}>{open ? "Hide" : "Show"} details</button>}>
      <p className="small">{counts.error === 0 ? <Chip colour="var(--tone-good)">No contradictions</Chip> : <Chip colour="var(--tone-critical)">{counts.error} contradiction{counts.error === 1 ? "" : "s"}</Chip>}
        {" "}{counts.warning} unusual feature{counts.warning === 1 ? "" : "s"} · {counts.note} note{counts.note === 1 ? "" : "s"}</p>
      <p className="muted small">Hard constraints (equipment older than its age, sites in the sea, posts outside a lifetime, budgets that disagree with the
        public accounts) are errors. Unusual but possible choices are warnings or notes, and are left as they are.</p>
      {open && (M.issues.length ? (
        <ul className="list">{M.issues.map((i, k) => <li key={k}><Chip colour={i.severity === "error" ? "var(--tone-critical)" : i.severity === "warning" ? "var(--tone-warn)" : "var(--tone-tame)"}>{SEVERITY[i.severity]}</Chip> <RichText text={i.text} /></li>)}</ul>
      ) : <p className="muted">Nothing to report.</p>)}
    </Section>
  );
}

// ------------------------------------------------------------------ countries
function CountriesTable({ openCountry }: { openCountry: (c: number) => void }) {
  const rows = useRows();
  const cols: Column<MilCountry>[] = [
    { key: "name", label: "Country", value: (r) => r.country, render: (r) => <CountryName id={r.country} /> },
    { key: "active", label: "Under arms", value: (r) => r.personnel.active, render: (r) => fmtCount(r.personnel.active), align: "right" },
    { key: "reserve", label: "Reserve", value: (r) => r.personnel.reserve, render: (r) => fmtCount(r.personnel.reserve), align: "right" },
    { key: "gdp", label: "% of output", value: (r) => r.finance.share_gdp, render: (r) => `${(r.finance.share_gdp * 100).toFixed(1)}%`, align: "right" },
    { key: "model", label: "Organisation", value: (r) => r.model, render: (r) => MODEL[r.model] },
    { key: "doctrine", label: "Doctrine", value: (r) => r.doctrine.primary, render: (r) => DOCTRINE[r.doctrine.primary] },
    { key: "ready", label: "Readiness", value: (r) => r.assessment.indicators.readiness ?? 0, align: "right" },
    { key: "power", label: "Strength", title: "ready to fight / on paper", value: (r) => r.assessment.operational,
      render: (r) => `${r.assessment.operational} / ${r.assessment.theoretical}`, align: "right" },
  ];
  return <SortTable rows={rows} columns={cols} initial="power" rowKey={(r) => r.country} onRow={(r) => openCountry(r.country)} caption="Armed forces by country" />;
}

function CountryDetail({ cid, onBack }: { cid: number; onBack: () => void }) {
  const { idx, select } = useNav();
  return (
    <div className="mil-detail">
      <div className="detail-head">
        <button className="btn" onClick={onBack}><Icon name="back" size={16} />All countries</button>
        <h3><EntityLink kind="country" id={cid} /></h3>
        <button className="text-btn" onClick={() => select({ kind: "country", id: cid })}>Open the country</button>
      </div>
      <CountryMilitary cid={cid} full />
      <p className="muted small">{idx.name("country", cid)} · all figures are generated from the world's history and economy.</p>
    </div>
  );
}

// ------------------------------------------------------------------ personnel
function PersonnelTab({ openCountry }: { openCountry: (c: number) => void }) {
  const M = useMil()!;
  const rows = useRows();
  const cols: Column<MilCountry>[] = [
    { key: "name", label: "Country", value: (r) => r.country, render: (r) => <CountryName id={r.country} /> },
    { key: "active", label: "Active", value: (r) => r.personnel.active, render: (r) => fmtCount(r.personnel.active), align: "right" },
    { key: "pro", label: "Professional", value: (r) => r.personnel.professional, render: (r) => fmtCount(r.personnel.professional), align: "right" },
    { key: "con", label: "Conscripts", value: (r) => r.personnel.conscripts, render: (r) => fmtCount(r.personnel.conscripts), align: "right" },
    { key: "mil", label: "Levies & militia", value: (r) => r.personnel.militia, render: (r) => fmtCount(r.personnel.militia), align: "right" },
    { key: "off", label: "Officers", value: (r) => r.personnel.officers, render: (r) => fmtCount(r.personnel.officers), align: "right" },
    { key: "res", label: "Reserve", value: (r) => r.personnel.reserve, render: (r) => fmtCount(r.personnel.reserve), align: "right" },
    { key: "vet", label: "Veterans", value: (r) => r.personnel.veterans, render: (r) => fmtCount(r.personnel.veterans), align: "right" },
    { key: "rec", label: "Recruitment", value: (r) => r.personnel.recruitment, render: (r) => <>{RECRUITMENT[r.personnel.recruitment] ?? r.personnel.recruitment}{r.personnel.service_months ? <span className="muted small"> · {r.personnel.service_months} months</span> : null}</> },
  ];
  const leaders = M.forces.filter((f) => f.leader >= 0);
  return (
    <>
      <SortTable rows={rows} columns={cols} initial="active" rowKey={(r) => r.country} onRow={(r) => openCountry(r.country)} caption="Military personnel by country" />
      <div className="econ-grid">
        <Section title="Commanders today">
          <ul className="list">{leaders.filter((f) => f.group !== "agency").slice(0, 40).map((f) => (
            <li key={f.id}><EntityLink kind="person" id={f.leader} /> <span className="muted small">· {f.leader_title}, <EntityLink kind="force" id={f.id} /></span></li>
          ))}</ul>
        </Section>
        <Section title="Famous commanders of the past">
          <ul className="list">{rows.flatMap((r) => r.notables.commanders.slice(0, 2).map((c) => ({ c, cid: r.country })))
            .sort((a, b) => b.c[2] - a.c[2]).slice(0, 24).map(({ c: [pid, fig, won, lost], cid }) => (
              <li key={fig}>{pid >= 0 ? <EntityLink kind="person" id={pid} /> : <EntityLink kind="figure" id={fig} />}
                <span className="muted small"> · <EntityLink kind="country" id={cid} /> · {won} won{lost ? `, ${lost} lost` : ""}</span></li>
            ))}</ul>
        </Section>
      </div>
    </>
  );
}

// ------------------------------------------------------------------ equipment
function EquipmentTab() {
  const { idx, select } = useNav();
  const M = useMil()!;
  const [domain, setDomain] = useState("all");
  const [country, setCountry] = useState(-1);
  const [q, setQ] = useState("");
  const domains = [...new Set(M.equipment.map((d) => d.domain))];
  const needle = q.trim().toLowerCase();
  const rows = M.equipment.filter((d) => (domain === "all" || d.domain === domain)
    && (country < 0 || d.country === country || d.users.some((u) => u.country === country))
    && (!needle || idx.plain(d.name).toLowerCase().includes(needle) || kitLabel(d).includes(needle)));
  const cols: Column<MilDesign>[] = [
    { key: "name", label: "Design", value: (d) => idx.plain(d.name), render: (d) => <EntityLink kind="equipment" id={d.id} /> },
    { key: "type", label: "Type", value: (d) => kitLabel(d), render: (d) => <>{kitLabel(d)}<span className="muted small"> · {CATEGORY[d.category]}</span></> },
    { key: "origin", label: "Made in", value: (d) => idx.name("country", d.country), render: (d) => <EntityLink kind="country" id={d.country} /> },
    { key: "year", label: "Model of", value: (d) => d.introduced, align: "right" },
    { key: "users", label: "Users", value: (d) => d.users.length, align: "right" },
    { key: "qty", label: "In service", value: (d) => d.users.reduce((a, u) => a + u.quantity, 0), render: (d) => fmtCount(d.users.reduce((a, u) => a + u.quantity, 0)), align: "right" },
    { key: "status", label: "Status", value: (d) => d.status, render: (d) => DESIGN_STATUS[d.status] ?? d.status },
  ];
  return (
    <>
      <div className="filter-row">
        <div className="news-filters" role="group" aria-label="Domain">
          {["all", ...domains].map((k) => <button key={k} type="button" className="legend-toggle" aria-pressed={domain === k} onClick={() => setDomain(k)}>{k === "all" ? "All" : DOMAIN[k] ?? k}</button>)}
        </div>
        <CountrySelect value={country} onChange={setCountry} />
        <input type="search" className="input small" placeholder="Find a design" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Find a design" />
      </div>
      <SortTable rows={rows} columns={cols} initial="qty" rowKey={(d) => d.id} onRow={(d) => select({ kind: "equipment", id: d.id })} caption="Military equipment" />
      {!rows.length && <p className="muted">No design matches.</p>}
    </>
  );
}

function CountrySelect({ value, onChange }: { value: number; onChange: (v: number) => void }) {
  const { idx } = useNav();
  const M = useMil()!;
  const ids = Object.keys(M.countries).map(Number).sort((a, b) => idx.name("country", a).localeCompare(idx.name("country", b)));
  return (
    <label className="field-inline small">Country{" "}
      <select value={value} onChange={(e) => onChange(Number(e.target.value))}>
        <option value={-1}>All countries</option>
        {ids.map((c) => <option key={c} value={c}>{idx.name("country", c)}</option>)}
      </select>
    </label>
  );
}

// ------------------------------------------------------------------ infrastructure
function InfrastructureTab({ onShowMap }: { onShowMap: () => void }) {
  const { idx, select } = useNav();
  const M = useMil()!;
  const [kind, setKind] = useState("all");
  const [country, setCountry] = useState(-1);
  const kinds = [...new Set(M.installations.map((i) => i.kind))];
  const rows = M.installations.filter((i) => (kind === "all" || i.kind === kind) && (country < 0 || i.country === country));
  const cols: Column<MilInstallation>[] = [
    { key: "name", label: "Installation", value: (i) => idx.plain(i.name), render: (i) => <EntityLink kind="installation" id={i.id} /> },
    { key: "kind", label: "Kind", value: (i) => INSTALLATION_KIND[i.kind] },
    { key: "country", label: "Country", value: (i) => idx.name("country", i.country), render: (i) => <EntityLink kind="country" id={i.country} /> },
    { key: "near", label: "Near", value: (i) => idx.name("settlement", i.settlement), render: (i) => <EntityLink kind="settlement" id={i.settlement} /> },
    { key: "built", label: "Built", value: (i) => i.built, align: "right" },
    { key: "status", label: "Status", value: (i) => i.status, render: (i) => INSTALLATION_STATUS[i.status] ?? i.status },
  ];
  return (
    <>
      <div className="filter-row">
        <label className="field-inline small">Kind{" "}
          <select value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="all">All kinds</option>
            {kinds.map((k) => <option key={k} value={k}>{INSTALLATION_KIND[k]}</option>)}
          </select>
        </label>
        <CountrySelect value={country} onChange={setCountry} />
        <button className="btn" onClick={onShowMap}><Icon name="map" size={16} />Show military sites on the map</button>
      </div>
      <SortTable rows={rows} columns={cols} initial="built" rowKey={(i) => i.id} onRow={(i) => select({ kind: "installation", id: i.id })} caption="Military installations" />
    </>
  );
}

// ------------------------------------------------------------------ doctrine
function DoctrineTab({ openCountry }: { openCountry: (c: number) => void }) {
  const { idx } = useNav();
  const rows = useRows();
  return (
    <div className="card-grid wide">
      {rows.map((r) => (
        <article key={r.country} className="doctrine-card">
          <h4><button type="button" className="link" onClick={() => openCountry(r.country)}>{idx.name("country", r.country)}</button></h4>
          <div className="reasons">
            <Chip colour="var(--series-1)">{DOCTRINE[r.doctrine.primary]}</Chip>
            {r.doctrine.secondary.map((k) => <Chip key={k} outline>{DOCTRINE[k]}</Chip>)}
          </div>
          <p className="small"><RichText text={(r.text.doctrine || "").split(". ").slice(2, 3).join(". ")} /></p>
          {r.doctrine.history.length > 1 && (
            <p className="muted small">Over time: {r.doctrine.history.map((h) => `${DOCTRINE[h.doctrine]} (${h.year})`).join(" → ")}</p>
          )}
        </article>
      ))}
    </div>
  );
}

// ------------------------------------------------------------------ industry
function IndustryTab({ openCountry }: { openCountry: (c: number) => void }) {
  const { idx } = useNav();
  const M = useMil()!;
  const rows = useRows();
  const cols: Column<MilCountry>[] = [
    { key: "name", label: "Country", value: (r) => r.country, render: (r) => <CountryName id={r.country} /> },
    { key: "budget", label: "Budget", value: (r) => r.finance.budget, render: (r) => fmtMoney(r.finance.budget), align: "right" },
    { key: "gdp", label: "% of output", value: (r) => r.finance.share_gdp, render: (r) => `${(r.finance.share_gdp * 100).toFixed(1)}%`, align: "right" },
    { key: "state", label: "% of state spending", value: (r) => r.finance.share_state, render: (r) => `${Math.round(r.finance.share_state * 100)}%`, align: "right" },
    { key: "dep", label: "Bought abroad", value: (r) => r.finance.dependence, render: (r) => `${Math.round(r.finance.dependence * 100)}%`, align: "right" },
    { key: "sup", label: "Main supplier", value: (r) => r.finance.top_supplier, render: (r) => r.finance.top_supplier >= 0 ? <EntityLink kind="country" id={r.finance.top_supplier} /> : <span className="muted">—</span> },
    { key: "exp", label: "Arms exports", value: (r) => r.finance.exports, render: (r) => r.finance.exports ? fmtMoney(r.finance.exports) : "—", align: "right" },
  ];
  const open = M.programmes.filter((p) => p.status !== "completed" && !p.reserve).sort((a, b) => b.start - a.start);
  return (
    <>
      <SortTable rows={rows} columns={cols} initial="budget" rowKey={(r) => r.country} onRow={(r) => openCountry(r.country)} caption="Defence budgets and arms industry" />
      {open.some((p) => p.status === "embargoed") && (
        <Callout severity={3}>Embargoes: {open.filter((p) => p.status === "embargoed").map((p, i) => <span key={p.id}>{i ? "; " : ""}
          <EntityLink kind="country" id={p.supplier} /> withholds the <EntityLink kind="equipment" id={p.design} /> from <EntityLink kind="country" id={p.country} /></span>)}.</Callout>
      )}
      <Section title="Procurement programmes under way" right={<span className="muted small">{open.length}</span>}>
        <table className="data-table">
          <thead><tr><th>Programme</th><th>Buyer</th><th>Supplier</th><th className="num">Number</th><th className="num">Cost</th><th>Since</th><th>Status</th></tr></thead>
          <tbody>{open.slice(0, 60).map((p) => (
            <tr key={p.id}>
              <td>{p.name ? <><b>{p.name}</b> · </> : null}<EntityLink kind="equipment" id={p.design} /></td>
              <td><EntityLink kind="country" id={p.country} /></td>
              <td>{p.supplier === p.country ? <span className="muted">home</span> : <EntityLink kind="country" id={p.supplier} />}{p.licence ? <span className="muted small"> · licence</span> : null}</td>
              <td className="num">{fmtCount(p.quantity)}</td><td className="num">{fmtMoney(p.cost)}</td><td>{p.start}</td>
              <td>{PROGRAMME_STATUS[p.status]}{p.crisis >= 0 && <span className="muted small"> · <EntityLink kind="event" id={p.crisis} /></span>}</td>
            </tr>
          ))}</tbody>
        </table>
        {!open.length && <p className="muted">Every order has been delivered.</p>}
      </Section>
      <p className="muted small">Defence budgets are the armed-forces line of each state's public accounts ({idx.p.economy ? "see the Economy tab" : ""}); war debts
        are the ones its wars ran up.</p>
    </>
  );
}

// ------------------------------------------------------------------ intelligence
function IntelligenceTab() {
  const M = useMil()!;
  const agencies = M.forces.filter((f) => f.group === "agency");
  const ops = M.chronicle.filter((e) => CHRONICLE_GROUP[e.kind] === "intelligence").map((e) => e.id);
  return (
    <>
      <div className="card-grid wide">
        {agencies.map((f) => (
          <article key={f.id} className="doctrine-card">
            <h4><EntityLink kind="force" id={f.id} /></h4>
            <p className="muted small">{FORCE_KIND[f.kind]} · <EntityLink kind="country" id={f.country} /> · since {f.founded}{f.reputation ? ` · ${REPUTATION[f.reputation]}` : ""}</p>
            {f.leader >= 0 && <p className="small">Led by <EntityLink kind="person" id={f.leader} /></p>}
            {f.estimates && f.estimates.length > 0 && (
              <p className="small">Believes {f.estimates.map((e, i) => <span key={e.country}>{i ? "; " : ""}<EntityLink kind="country" id={e.country} /> has {fmtCount(e.low)}–{fmtCount(e.high)} under arms <span className="muted">({e.confidence} confidence)</span></span>)}.</p>
            )}
          </article>
        ))}
      </div>
      <Section title="Operations, failures and scandals"><ChronicleList ids={ops} limit={20} /></Section>
      <p className="muted small">Agencies see their rivals through estimates. The ranges are what each one believes; some are wrong.</p>
    </>
  );
}

// ------------------------------------------------------------------ history
function HistoryTab() {
  const M = useMil()!;
  const [group, setGroup] = useState("all");
  const [country, setCountry] = useState(-1);
  const [minImp, setMinImp] = useState(2);
  const ids = M.chronicle.filter((e) => (group === "all" || CHRONICLE_GROUP[e.kind] === group) && (country < 0 || e.country === country)
    && e.importance >= minImp).map((e) => e.id);
  return (
    <>
      <div className="filter-row">
        <div className="news-filters" role="group" aria-label="Kind of event">
          {CHRONICLE_GROUPS.map(([k, label]) => <button key={k} type="button" className="legend-toggle" aria-pressed={group === k} onClick={() => setGroup(k)}>{label}</button>)}
        </div>
        <CountrySelect value={country} onChange={setCountry} />
        <select value={minImp} onChange={(e) => setMinImp(Number(e.target.value))} aria-label="Which events to show">
          <option value={1}>Everything</option><option value={2}>Notable</option><option value={3}>Turning points</option>
        </select>
        <span className="muted small">{ids.length} entries</span>
      </div>
      <ChronicleList ids={ids} limit={60} />
    </>
  );
}
