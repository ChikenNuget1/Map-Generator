// The Economy tab: the world economy as a dashboard, with drill-downs into countries and goods.
import { useId, useMemo, useState } from "react";
import type { CountryEconomy as CE, Firm, SectorKey } from "../../types";
import { fmtPop, titleCase } from "../../world";
import { Callout, Chip, EntityLink, RichText, Section, ShareList, Stat, StatGrid, useNav } from "../common";
import Icon from "../icons";
import PriceChart from "../PriceChart";
import { EventList } from "../profiles/EventList";
import CountryEconomy from "./CountryEconomy";
import { BarList, Column, CountryName, DivergingBars, SECTOR_COLOUR, SortTable, StackedBar, fmtMoney, fmtPct, fmtSigned, useMoney } from "./parts";

export type EconomyTab = "overview" | "countries" | "goods" | "trade" | "finance" | "firms";
export interface EconomyFocus { tab: EconomyTab; country: number | null; good: string | null }

const TABS: [EconomyTab, string][] = [
  ["overview", "Overview"], ["countries", "Countries"], ["goods", "Goods & prices"], ["trade", "Trade"],
  ["finance", "Public finance"], ["firms", "Firms & markets"],
];
const ECON_EVENTS = new Set(["economic_crisis", "golden_age", "discovery", "industrialisation", "trade_pact", "famine"]);
const FIRM_KIND: Record<string, string> = { trading_house: "Trading house", guild: "Guild", company: "Company",
  mint: "Mint", treasury: "Treasury", central_bank: "Central bank" };

export default function EconomyView({ focus, setFocus }: { focus: EconomyFocus; setFocus: (f: EconomyFocus) => void }) {
  const { idx } = useNav();
  const E = idx.p.economy;
  const base = useId();
  if (!E) {
    return (
      <div className="economy-view">
        <div className="econ-empty">
          <Icon name="coins" size={40} />
          <h2>No economy recorded yet</h2>
          <p className="muted">This world was generated before the economy model existed. Use <b>Regenerate → Replay history</b> to build it.</p>
        </div>
      </div>
    );
  }
  const openCountry = (cid: number) => setFocus({ tab: "countries", country: cid, good: null });
  const openGood = (g: string) => setFocus({ tab: "goods", country: null, good: g });
  const onKey = (e: React.KeyboardEvent, i: number) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    e.preventDefault();
    const next = TABS[(i + (e.key === "ArrowRight" ? 1 : TABS.length - 1)) % TABS.length][0];
    setFocus({ ...focus, tab: next });
    document.getElementById(`${base}-tab-${next}`)?.focus();
  };
  return (
    <div className="economy-view">
      <div className="econ-inner">
        <WorldHeader />
        <div className="tabs econ-tabs" role="tablist" aria-label="Economy sections">
          {TABS.map(([k, label], i) => (
            <button key={k} id={`${base}-tab-${k}`} role="tab" aria-selected={focus.tab === k} aria-controls={`${base}-panel`}
              tabIndex={focus.tab === k ? 0 : -1} onKeyDown={(e) => onKey(e, i)}
              onClick={() => setFocus({ tab: k, country: k === "countries" ? null : focus.country, good: k === "goods" ? null : focus.good })}>{label}</button>
          ))}
        </div>
        <div role="tabpanel" id={`${base}-panel`} aria-labelledby={`${base}-tab-${focus.tab}`} className="econ-panel">
          {focus.tab === "overview" && <Overview openCountry={openCountry} openGood={openGood} />}
          {focus.tab === "countries" && (focus.country !== null
            ? <CountryEconomy cid={focus.country} onBack={() => setFocus({ ...focus, country: null })} onGood={openGood} />
            : <CountriesTable openCountry={openCountry} />)}
          {focus.tab === "goods" && (focus.good
            ? <GoodDetail g={focus.good} onBack={() => setFocus({ ...focus, good: null })} openCountry={openCountry} />
            : <GoodsTable openGood={openGood} />)}
          {focus.tab === "trade" && <TradeTab openCountry={openCountry} openGood={openGood} />}
          {focus.tab === "finance" && <FinanceTab openCountry={openCountry} />}
          {focus.tab === "firms" && <FirmsTab />}
        </div>
      </div>
    </div>
  );
}

function WorldHeader() {
  const { idx } = useNav();
  const E = idx.p.economy!;
  const { currency, refCountry } = useMoney();
  const countries = Object.entries(E.countries);
  const best = countries.reduce((a, b) => (b[1].living.index > a[1].living.index ? b : a));
  const largest = refCountry;
  return (
    <header className="econ-header">
      <div className="entity-kind"><Icon name="coins" size={14} />Economy</div>
      <h2 className="entity-title">The world economy</h2>
      <div className="entity-subtitle">{idx.p.world.era} · {E.world.regime} · all money in the <i>{currency}</i> of <EntityLink kind="country" id={refCountry} /></div>
      <div className="econ-stats">
        <Stat label="World output" icon="coins" value={fmtMoney(E.world.gdp)} sub={`${currency} a year`} />
        <Stat label="Trade" icon="link" value={fmtPct(E.world.openness, 1)} sub={`of output · ${fmtMoney(E.world.trade)}`} />
        <Stat label="Workforce" icon="users" value={fmtPop(E.world.workforce)} sub={`${countries.length} economies`} />
        <Stat label="Largest economy" icon="flag" value={<EntityLink kind="country" id={largest} />} sub={fmtMoney(idx.country(largest).stats!.gdp)} />
        <Stat label="Best living standard" icon="home" value={<EntityLink kind="country" id={Number(best[0])} />} sub={`${fmtPct(best[1].living.poverty)} in poverty`} />
      </div>
    </header>
  );
}

// ------------------------------------------------------------------ overview
function Overview({ openCountry, openGood }: { openCountry: (c: number) => void; openGood: (g: string) => void }) {
  const { idx } = useNav();
  const E = idx.p.economy!;
  const { currency } = useMoney();
  const ranked = Object.keys(E.countries).map(Number).sort((a, b) => idx.country(b).stats!.gdp - idx.country(a).stats!.gdp);
  const issues = useMemo(() => Object.entries(E.countries).flatMap(([cid, c]) => c.issues.map((i) => ({ ...i, cid: Number(cid) })))
    .sort((a, b) => b.severity - a.severity).slice(0, 8), [E]);
  const events = useMemo(() => idx.p.entities.events.filter((e) => ECON_EVENTS.has(e.type) && e.year >= idx.p.presentYear - 200 && e.importance >= 2), [idx]);
  const byPrice = Object.entries(E.goods).sort((a, b) => b[1].price - a[1].price);
  const moves = [...byPrice.filter(([, v]) => v.price > 1.02).slice(0, 5), ...byPrice.filter(([, v]) => v.price < 0.98).slice(-5)];
  return (
    <>
      <div className="econ-grid">
        <Section title="What the world works at">
          <div className="muted small" style={{ marginBottom: 4 }}>Share of world output by sector</div>
          <StackedBar label="World output by sector" parts={E.sectors.map((k: SectorKey) => ({
            key: k, label: E.sector_labels[k], value: E.world.sectors[k], colour: SECTOR_COLOUR[k] }))} />
        </Section>
        <Section title="Largest economies" right={<span className="muted small">output, {currency} a year</span>}>
          <BarList rows={ranked.slice(0, 8).map((cid) => ({
            key: cid, value: idx.country(cid).stats!.gdp, display: fmtMoney(idx.country(cid).stats!.gdp), colour: "var(--series-1)",
            label: <button type="button" className="link" onClick={() => openCountry(cid)}>{idx.name("country", cid)}</button>,
          }))} />
        </Section>
      </div>
      {issues.length > 0 && (
        <Section title="Economic pressures">
          {issues.map((i, k) => <Callout key={k} severity={i.severity}><RichText text={i.text} /></Callout>)}
        </Section>
      )}
      <div className="econ-grid">
        <Section title="Prices today" right={<span className="muted small">world price against its long-run normal</span>}>
          <DivergingBars posLabel="Dearer than normal" negLabel="Cheaper than normal"
            rows={moves.map(([g, v]) => ({ key: g, value: v.price - 1, display: `${fmtSigned((v.price - 1) * 100, 0)}%`,
              label: <button type="button" className="link" onClick={() => openGood(g)}>{v.label}</button> }))} />
        </Section>
        <Section title="Markets through history">
          {idx.p.priceHistory && idx.p.priceHistory.years.length > 2 ? <PriceChart data={idx.p.priceHistory} /> : <p className="muted small">No price records.</p>}
        </Section>
      </div>
      <Section title="Recent economic history">
        <EventList events={events} limit={14} />
      </Section>
    </>
  );
}

// ------------------------------------------------------------------ countries
interface CountryRow { cid: number; name: string; gdp: number; pc: number; growth: number; living: number; balance: number; debt: number; inflation: number; rating: string; ec: CE }

function useCountryRows(): CountryRow[] {
  const { idx } = useNav();
  const E = idx.p.economy!;
  return useMemo(() => Object.entries(E.countries).map(([k, ec]) => {
    const cid = Number(k), st = idx.country(cid).stats!;
    return { cid, name: idx.name("country", cid), gdp: st.gdp, pc: st.gdp_per_capita, growth: ec.growth ?? 0, living: ec.living.index,
      balance: ec.trade.balance / st.gdp, debt: ec.budget.debt_ratio, inflation: ec.inflation, rating: ec.budget.rating, ec };
  }), [E, idx]);
}

function CountriesTable({ openCountry }: { openCountry: (c: number) => void }) {
  const rows = useCountryRows();
  const { currency } = useMoney();
  const cols: Column<CountryRow>[] = [
    { key: "name", label: "Country", value: (r) => r.name, render: (r) => <CountryName id={r.cid} /> },
    { key: "gdp", label: "Output", value: (r) => r.gdp, render: (r) => fmtMoney(r.gdp), align: "right", title: `${currency} a year` },
    { key: "pc", label: "Per person", value: (r) => r.pc, render: (r) => fmtMoney(r.pc), align: "right" },
    { key: "growth", label: "Growth", value: (r) => r.growth, render: (r) => r.ec.growth === null ? "—" : `${fmtSigned(r.growth, 2)}%`, align: "right", title: "Average yearly growth of output over the last 50 years" },
    { key: "living", label: "Living", value: (r) => r.living, render: (r) => `${r.living}`, align: "right", title: "Living standard index: real income per person, best = 100" },
    { key: "balance", label: "Trade bal.", value: (r) => r.balance, render: (r) => <span className={r.balance >= 0 ? "pos-text" : "neg-text"}>{fmtSigned(r.balance * 100)}%</span>, align: "right", title: "Exports minus imports, share of output" },
    { key: "debt", label: "Debt", value: (r) => r.debt, render: (r) => fmtPct(r.debt), align: "right", title: "Public debt, share of output" },
    { key: "inflation", label: "Inflation", value: (r) => r.inflation, render: (r) => `${r.inflation}%`, align: "right" },
    { key: "rating", label: "Credit", value: (r) => r.ec.budget.interest_rate, render: (r) => r.rating, title: "Credit standing (sorted by borrowing cost)" },
    { key: "more", label: "", value: () => 0, render: (r) => <button type="button" className="text-btn" onClick={(e) => { e.stopPropagation(); openCountry(r.cid); }} aria-label={`Economy of ${r.name}`}>Details<Icon name="forward" size={13} /></button> },
  ];
  return (
    <Section title={`Economies (${rows.length})`} right={<span className="muted small">click a row for the full picture</span>}>
      <SortTable rows={rows} columns={cols} initial="gdp" rowKey={(r) => r.cid} onRow={(r) => openCountry(r.cid)} caption="Economies of the world" />
    </Section>
  );
}

// ------------------------------------------------------------------ goods
interface GoodRow { g: string; label: string; category: string; price: number; supply: number; traded: number; top: [number, number][]; lo: number; hi: number }

function GoodsTable({ openGood }: { openGood: (g: string) => void }) {
  const { idx } = useNav();
  const E = idx.p.economy!;
  const { currency } = useMoney();
  const rows: GoodRow[] = Object.entries(E.goods).map(([g, v]) => ({ g, label: v.label, category: v.category, price: v.price,
    supply: v.supply, traded: v.supply > 0 ? v.traded / v.supply : 0, top: v.producers.slice(0, 3), lo: v.price_range[0], hi: v.price_range[1] }));
  const cols: Column<GoodRow>[] = [
    { key: "label", label: "Good", value: (r) => r.label, render: (r) => <button type="button" className="link" onClick={(e) => { e.stopPropagation(); openGood(r.g); }}>{r.label}</button> },
    { key: "category", label: "Kind", value: (r) => r.category, render: (r) => <span className="muted small">{titleCase(r.category)}</span> },
    { key: "price", label: "World price", value: (r) => r.price, render: (r) => <span className={r.price >= 1.15 ? "neg-text" : r.price <= 0.87 ? "pos-text" : ""}>{fmtSigned((r.price - 1) * 100, 0)}%</span>, align: "right", title: "Against its long-run normal price" },
    { key: "supply", label: "Produced", value: (r) => r.supply, render: (r) => fmtMoney(r.supply), align: "right", title: `${currency} a year` },
    { key: "traded", label: "Traded", value: (r) => r.traded, render: (r) => fmtPct(r.traded), align: "right", title: "Share of production sold abroad" },
    { key: "top", label: "Main producers", value: (r) => r.top[0]?.[1] ?? 0, render: (r) => (
      <span className="small">{r.top.map(([c, sh], i) => <span key={c}>{i ? ", " : ""}<EntityLink kind="country" id={c} /> {fmtPct(sh)}</span>)}</span>) },
    { key: "spread", label: "Price spread", value: (r) => r.hi / r.lo, render: (r) => <span className="small">{fmtSigned((r.lo - 1) * 100, 0)}% … {fmtSigned((r.hi - 1) * 100, 0)}%</span>, align: "right", title: "Cheapest and dearest local price against the world price" },
  ];
  return (
    <Section title={`Goods (${rows.length})`} right={<span className="muted small">prices: 0% = long-run normal</span>}>
      <SortTable rows={rows} columns={cols} initial="supply" rowKey={(r) => r.g} onRow={(r) => openGood(r.g)} caption="Goods of the world economy" />
    </Section>
  );
}

function GoodDetail({ g, onBack, openCountry }: { g: string; onBack: () => void; openCountry: (c: number) => void }) {
  const { idx } = useNav();
  const E = idx.p.economy!;
  const v = E.goods[g];
  const { currency } = useMoney();
  if (!v) return <p className="muted">Unknown good.</p>;
  const local = Object.entries(E.countries).filter(([, c]) => c.goods[g]).map(([cid, c]) => ({ cid: Number(cid), pos: c.goods[g] }))
    .sort((a, b) => b.pos.price - a.pos.price);
  const flows = E.flows.filter((f) => f.goods[g]).sort((a, b) => b.goods[g] - a.goods[g]).slice(0, 10);
  const short = local.filter((l) => l.pos.shortage > 0.25 * l.pos.demand && l.pos.demand > 0);
  const firms = E.firms.filter((f) => f.good === g || (idx.p.resourceTypes[g] && f.industry === idx.p.resourceTypes[g].industry));
  return (
    <div>
      <div className="ce-head">
        <button className="icon-btn" onClick={onBack} aria-label="Back to all goods" title="All goods"><Icon name="back" /></button>
        <div>
          <h2 className="entity-title" style={{ fontSize: 26 }}>{v.label}</h2>
          <div className="muted small">{titleCase(v.category)} · base value {v.base}</div>
        </div>
      </div>
      <StatGrid>
        <Stat label="World price" icon="coins" value={`${fmtSigned((v.price - 1) * 100, 0)}%`} sub="against its long-run normal" />
        <Stat label="Produced" icon="gear" value={fmtMoney(v.supply)} sub={`${currency} a year`} />
        <Stat label="Traded" icon="link" value={fmtPct(v.supply > 0 ? v.traded / v.supply : 0)} sub="of production crosses a border" />
        <Stat label="Going short" icon="alert" value={short.length} sub={short.length === 1 ? "country" : "countries"} />
      </StatGrid>
      <div className="econ-grid">
        <Section title="Who makes it">
          <ShareList rows={v.producers.map(([cid, sh]) => ({ label: <button type="button" className="link" onClick={() => openCountry(cid)}>{idx.name("country", cid)}</button>, share: sh, colour: "var(--series-1)" }))} />
        </Section>
        <Section title="What it costs where" right={<span className="muted small">local price against world price</span>}>
          <DivergingBars posLabel="Dearer" negLabel="Cheaper"
            rows={local.slice(0, 12).map((l) => ({ key: l.cid, value: l.pos.price - 1, display: `${fmtSigned((l.pos.price - 1) * 100, 0)}%`,
              label: <button type="button" className="link" onClick={() => openCountry(l.cid)}>{idx.name("country", l.cid)}</button> }))} />
        </Section>
      </div>
      {flows.length > 0 && (
        <Section title="Where it travels">
          <BarList rows={flows.map((f) => ({ key: `${f.exporter}-${f.importer}`, value: f.goods[g], display: fmtMoney(f.goods[g]), colour: "var(--series-1)",
            label: <span><EntityLink kind="country" id={f.exporter} /> → <EntityLink kind="country" id={f.importer} /></span> }))} />
        </Section>
      )}
      {firms.length > 0 && (
        <Section title="Firms in this trade">
          <ul className="list">{firms.slice(0, 10).map((f) => <li key={f.id}><RichText text={f.name} /> <span className="muted small">· {FIRM_KIND[f.kind]} in <EntityLink kind="settlement" id={f.hq} /></span></li>)}</ul>
        </Section>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ trade
function TradeTab({ openCountry, openGood }: { openCountry: (c: number) => void; openGood: (g: string) => void }) {
  const { idx } = useNav();
  const E = idx.p.economy!;
  const { currency } = useMoney();
  const balances = Object.entries(E.countries).map(([cid, c]) => ({ cid: Number(cid), v: c.trade.balance }))
    .filter((b) => b.v !== 0).sort((a, b) => b.v - a.v);
  const byGood = Object.entries(E.goods).filter(([, v]) => v.traded > 0).sort((a, b) => b[1].traded - a[1].traded).slice(0, 10);
  type FlowRow = (typeof E.flows)[number] & { k: string };
  const cols: Column<FlowRow>[] = [
    { key: "exporter", label: "From", value: (r) => idx.name("country", r.exporter), render: (r) => <CountryName id={r.exporter} /> },
    { key: "importer", label: "To", value: (r) => idx.name("country", r.importer), render: (r) => <CountryName id={r.importer} /> },
    { key: "goods", label: "Mainly", value: (r) => Object.keys(r.goods).length, render: (r) => (
      <span className="small">{Object.keys(r.goods).slice(0, 3).map((g, i) => <span key={g}>{i ? ", " : ""}<button type="button" className="link" onClick={() => openGood(g)}>{E.goods[g]?.label.toLowerCase() ?? g}</button></span>)}</span>) },
    { key: "value", label: "Value", value: (r) => r.value, render: (r) => fmtMoney(r.value), align: "right", title: `${currency} a year` },
    { key: "route", label: "", value: (r) => (r.route ? 1 : 0), render: (r) => r.route ? <Chip outline title="Shown as a trade route on the map">on map</Chip> : null },
  ];
  return (
    <>
      <div className="econ-grid">
        <Section title="Trade balances" right={<span className="muted small">exports minus imports, {currency}</span>}>
          <DivergingBars posLabel="Surplus" negLabel="Deficit"
            rows={balances.map((b) => ({ key: b.cid, value: b.v, display: fmtMoney(b.v),
              label: <button type="button" className="link" onClick={() => openCountry(b.cid)}>{idx.name("country", b.cid)}</button> }))} />
        </Section>
        <Section title="Most traded goods" right={<span className="muted small">{currency} a year</span>}>
          <BarList rows={byGood.map(([g, v]) => ({ key: g, value: v.traded, display: fmtMoney(v.traded), colour: "var(--series-1)",
            label: <button type="button" className="link" onClick={() => openGood(g)}>{v.label}</button> }))} />
        </Section>
      </div>
      <Section title={`Trade flows (${E.flows.length})`} right={<span className="muted small">states at war do not trade</span>}>
        <SortTable rows={E.flows.map((f) => ({ ...f, k: `${f.exporter}-${f.importer}` }))} columns={cols} initial="value" rowKey={(r) => r.k} caption="Trade flows between countries" />
      </Section>
    </>
  );
}

// ------------------------------------------------------------------ public finance
function FinanceTab({ openCountry }: { openCountry: (c: number) => void }) {
  const { idx } = useNav();
  const rows = useCountryRows();
  const cols: Column<CountryRow>[] = [
    { key: "name", label: "Country", value: (r) => r.name, render: (r) => <CountryName id={r.cid} /> },
    { key: "take", label: "Revenue", value: (r) => r.ec.budget.tax_take, render: (r) => fmtPct(r.ec.budget.tax_take), align: "right", title: "Revenue as a share of output" },
    { key: "bal", label: "Balance", value: (r) => r.ec.budget.balance / r.gdp, render: (r) => <span className={r.ec.budget.balance >= 0 ? "pos-text" : "neg-text"}>{fmtSigned((r.ec.budget.balance / r.gdp) * 100)}%</span>, align: "right", title: "Budget surplus or deficit, share of output" },
    { key: "debt", label: "Debt", value: (r) => r.debt, render: (r) => fmtPct(r.debt), align: "right", title: "Public debt, share of output" },
    { key: "rate", label: "Interest", value: (r) => r.ec.budget.interest_rate, render: (r) => `${r.ec.budget.interest_rate}%`, align: "right" },
    { key: "rating", label: "Credit", value: (r) => r.ec.budget.interest_rate, render: (r) => r.rating },
    { key: "money", label: "Money", value: (r) => idx.country(r.cid).currency || "", render: (r) => <span className="small"><i>{idx.country(r.cid).currency}</i> <span className="muted">· {r.ec.currency.regime}</span></span> },
    { key: "fx", label: "Rate", value: (r) => r.ec.currency.rate, render: (r) => r.ec.currency.rate.toLocaleString(undefined, { maximumSignificantDigits: 3 }), align: "right", title: "Units of local money per unit of the reference money" },
    { key: "inflation", label: "Inflation", value: (r) => r.inflation, render: (r) => `${r.inflation}%`, align: "right" },
  ];
  const debtRows = [...rows].sort((a, b) => b.debt - a.debt).slice(0, 10);
  return (
    <>
      <div className="econ-grid">
        <Section title="Public debt" right={<span className="muted small">share of output</span>}>
          <BarList rows={debtRows.map((r) => ({ key: r.cid, value: r.debt, display: fmtPct(r.debt), colour: "var(--series-2)",
            label: <button type="button" className="link" onClick={() => openCountry(r.cid)}>{r.name}</button> }))} />
        </Section>
        <Section title="Tax take" right={<span className="muted small">revenue as share of output</span>}>
          <BarList rows={[...rows].sort((a, b) => b.ec.budget.tax_take - a.ec.budget.tax_take).slice(0, 10).map((r) => ({
            key: r.cid, value: r.ec.budget.tax_take, display: fmtPct(r.ec.budget.tax_take), colour: "var(--series-1)",
            label: <button type="button" className="link" onClick={() => openCountry(r.cid)}>{r.name}</button> }))} />
        </Section>
      </div>
      <Section title="Treasuries and money">
        <SortTable rows={rows} columns={cols} initial="debt" rowKey={(r) => r.cid} onRow={(r) => openCountry(r.cid)} caption="Public finance by country" />
      </Section>
    </>
  );
}

// ------------------------------------------------------------------ firms & markets
function FirmsTab() {
  const { idx } = useNav();
  const E = idx.p.economy!;
  const { currency } = useMoney();
  const [kind, setKind] = useState("all");
  const kinds = [...new Set(E.firms.map((f) => f.kind))];
  const rows = E.firms.filter((f) => kind === "all" || f.kind === kind);
  const cols: Column<Firm>[] = [
    { key: "name", label: "Name", value: (r) => idx.plain(r.name), render: (r) => <RichText text={r.name} /> },
    { key: "kind", label: "Kind", value: (r) => FIRM_KIND[r.kind] ?? r.kind, render: (r) => <span className="small">{FIRM_KIND[r.kind] ?? r.kind}<span className="muted"> · {r.industry}</span></span> },
    { key: "hq", label: "Seat", value: (r) => idx.name("settlement", r.hq), render: (r) => <span className="small"><EntityLink kind="settlement" id={r.hq} />, <EntityLink kind="country" id={r.country} /></span> },
    { key: "founded", label: "Founded", value: (r) => r.founded, render: (r) => (
      <span className="small">{r.founded}{r.founder >= 0 && <> by <EntityLink kind="figure" id={r.founder} /></>}</span>), align: "left" },
    { key: "turnover", label: "Turnover", value: (r) => r.turnover, render: (r) => fmtMoney(r.turnover), align: "right", title: `${currency} a year (for a mint or bank, the revenue it handles)` },
  ];
  return (
    <>
      <Section title="Great markets" right={<span className="muted small">ranked by size, trade routes and harbours</span>}>
        <div className="market-grid">
          {E.markets.slice(0, 12).map((m) => (
            <div key={m.settlement} className="market card">
              <div className="market-head"><EntityLink kind="settlement" id={m.settlement} />{m.port && <Icon name="wave" size={14} label="Port" />}</div>
              <div className="muted small market-meta"><Chip outline>{m.tier}</Chip><span><EntityLink kind="country" id={m.country} /> · {m.routes} trade route{m.routes === 1 ? "" : "s"}</span></div>
              {m.goods.length > 0 && <div className="small market-goods">{m.goods.map((g) => E.goods[g]?.label ?? idx.p.resourceTypes[g]?.label ?? g).join(", ")}</div>}
            </div>
          ))}
        </div>
      </Section>
      <Section title={`Firms and institutions (${rows.length})`} right={
        <select value={kind} onChange={(e) => setKind(e.target.value)} aria-label="Kind of firm">
          <option value="all">All kinds</option>
          {kinds.map((k) => <option key={k} value={k}>{FIRM_KIND[k] ?? k}</option>)}
        </select>}>
        <SortTable rows={rows} columns={cols} initial="turnover" rowKey={(r) => r.id} caption="Firms and institutions" />
      </Section>
    </>
  );
}
