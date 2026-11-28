// One country's economy in depth: sectors, public finance, money, goods, partners and firms.
import type { SectorKey } from "../../types";
import { fmtPop } from "../../world";
import { Callout, Chip, EntityLink, Flag, RichText, Section, ShareList, Sparkline, Stat, StatGrid, useNav } from "../common";
import Icon from "../icons";
import { BarList, ButterflyBars, Column, SECTOR_COLOUR, SortTable, StackedBar, fmtMoney, fmtPct, fmtSigned, sentence, useMoney } from "./parts";

const MONEY_KINDS = new Set(["mint", "treasury", "central_bank"]);

const ISSUE_ICON: Record<string, string> = { shortage: "alert", debt: "coins", inflation: "alert", dependency: "link",
  deficit: "coins", default: "alert" };
const FIRM_KIND: Record<string, string> = { trading_house: "Trading house", guild: "Guild", company: "Company",
  mint: "Mint", treasury: "Treasury", central_bank: "Central bank" };

export default function CountryEconomy({ cid, onBack, onGood }: { cid: number; onBack?: () => void; onGood: (g: string) => void }) {
  const { idx, select } = useNav();
  const E = idx.p.economy!;
  const ec = E.countries[String(cid)];
  const c = idx.country(cid);
  const st = c.stats!;
  const { currency, refCountry } = useMoney();
  if (!ec) return <p className="muted">No economic data for this country.</p>;
  const gdp = st.gdp;
  const sectorParts = (field: "workers" | "value") => E.sectors.map((k: SectorKey) => ({
    key: k, label: E.sector_labels[k], value: ec.sectors[k][field], colour: SECTOR_COLOUR[k],
  }));
  const b = ec.budget;
  const rev = Object.entries(b.revenue).sort((x, y) => y[1] - x[1]);
  const spend = Object.entries(b.spending).sort((x, y) => y[1] - x[1]);
  const revTotal = rev.reduce((a, [, v]) => a + v, 0) || 1;
  const spendTotal = spend.reduce((a, [, v]) => a + v, 0) || 1;
  const firms = E.firms.filter((f) => f.country === cid && !MONEY_KINDS.has(f.kind)).sort((x, y) => y.turnover - x.turnover);
  const issuer = E.firms.find((f) => f.country === cid && MONEY_KINDS.has(f.kind));
  const workersTotal = E.sectors.reduce((a, k) => a + ec.sectors[k].workers, 0) || 1;
  const valueTotal = E.sectors.reduce((a, k) => a + ec.sectors[k].value, 0) || 1;
  type GoodRow = { g: string; label: string; supply: number; demand: number; exports: number; imports: number; price: number; status: string };
  const goods: GoodRow[] = Object.entries(ec.goods).map(([g, v]) => ({
    g, label: E.goods[g]?.label ?? g, supply: v.supply, demand: v.demand, exports: v.exports, imports: v.imports, price: v.price,
    status: ec.shortages.includes(g) ? "shortage" : ec.gluts.includes(g) ? "glut" : v.exports > v.imports ? "exporter" : v.imports > 0 ? "importer" : "",
  }));
  const goodCols: Column<GoodRow>[] = [
    { key: "label", label: "Good", value: (r) => r.label, render: (r) => <button type="button" className="link" onClick={(e) => { e.stopPropagation(); onGood(r.g); }}>{r.label}</button> },
    { key: "supply", label: "Made", value: (r) => r.supply, render: (r) => fmtMoney(r.supply), align: "right" },
    { key: "demand", label: "Used", value: (r) => r.demand, render: (r) => fmtMoney(r.demand), align: "right" },
    { key: "net", label: "Net trade", value: (r) => r.exports - r.imports, render: (r) => fmtMoney(r.exports - r.imports), align: "right",
      title: "Exports minus imports" },
    { key: "price", label: "Local price", value: (r) => r.price, render: (r) => <span className={r.price >= 1.15 ? "neg-text" : r.price <= 0.87 ? "pos-text" : ""}>{fmtSigned((r.price - 1) * 100, 0)}%</span>,
      align: "right", title: "Local price compared with the world price" },
    { key: "status", label: "", value: (r) => r.status, render: (r) => r.status === "shortage" ? <Chip colour="var(--neg)">Shortage</Chip>
      : r.status === "glut" ? <Chip outline>Glut</Chip> : <span className="muted small">{r.status}</span> },
  ];
  const partners = ec.trade.partners.slice(0, 10);

  return (
    <div className="country-economy">
      <div className="ce-head">
        {onBack && <button className="icon-btn" onClick={onBack} aria-label="Back to all countries" title="All countries"><Icon name="back" /></button>}
        <Flag flag={c.flag} size={44} />
        <div style={{ minWidth: 0 }}>
          <h2 className="entity-title" style={{ fontSize: 26 }}>{c.name}</h2>
          <div className="muted small">{idx.govLabel(st.government)} · money: <i>{c.currency}</i> ({ec.currency.regime})</div>
        </div>
        <div className="spacer" />
        <button className="btn" onClick={() => select({ kind: "country", id: cid })}><Icon name="panel" size={16} />Open profile</button>
      </div>

      <StatGrid>
        <Stat label="Output" icon="coins" value={fmtMoney(gdp)} sub={`${currency} a year`} />
        <Stat label="Per person" icon="users" value={fmtMoney(st.gdp_per_capita)} sub={ec.growth !== null ? `${fmtSigned(ec.growth, 2)}% a year over 50 years` : currency} />
        <Stat label="Living standard" icon="home" value={`${ec.living.index}/100`} sub={`${fmtPct(ec.living.poverty)} live in poverty`} />
        <Stat label="Inequality" icon="scroll" value={ec.living.gini.toFixed(2)} sub="Gini index (0 = equal, 1 = one person owns all)" />
      </StatGrid>

      {ec.issues.length > 0 && (
        <Section title="Pressing matters">
          {ec.issues.map((i, k) => <Callout key={k} severity={i.severity} icon={ISSUE_ICON[i.type] || "alert"}><RichText text={i.text} /></Callout>)}
        </Section>
      )}
      {c.text?.finance && <p className="prose" style={{ marginTop: 14 }}><RichText text={c.text.finance} /></p>}

      <div className="econ-grid">
        <Section title="Who works, and what they produce">
          <div className="muted small" style={{ marginBottom: 4 }}>Share of workers ({fmtPop(ec.workforce)})</div>
          <StackedBar parts={sectorParts("workers")} label="Share of workers by sector" legend={false} />
          <div className="muted small" style={{ margin: "10px 0 4px" }}>Share of output</div>
          <StackedBar parts={sectorParts("value")} label="Share of output by sector" legend={false} />
          <table className="sector-table">
            <thead><tr><th scope="col">Sector</th><th scope="col">Workers</th><th scope="col">Output</th></tr></thead>
            <tbody>{E.sectors.map((k) => (
              <tr key={k}>
                <th scope="row"><i style={{ background: SECTOR_COLOUR[k] }} aria-hidden="true" />{E.sector_labels[k]}</th>
                <td>{fmtPct(ec.sectors[k].workers / workersTotal)}</td>
                <td className={ec.sectors[k].value / valueTotal > ec.sectors[k].workers / workersTotal * 1.2 ? "pos-text" : ""}>{fmtPct(ec.sectors[k].value / valueTotal)}</td>
              </tr>
            ))}</tbody>
          </table>
          <p className="muted small">Output shares above the workers' share (green) mark sectors whose people produce more than average.</p>
        </Section>

        <Section title="Output over time">
          {(st.output_history || []).length > 2 ? (
            <>
              <Sparkline points={st.output_history!} label={`Estimated output of ${c.name} over time`} />
              <div className="legend-ticks"><span>{st.output_history![0][0]}</span><span>{st.output_history![st.output_history!.length - 1][0]}</span></div>
            </>
          ) : <p className="muted small">Too young a state to chart.</p>}
        </Section>
      </div>

      <Section title="Public finance">
        <StatGrid>
          <Stat label="Revenue" icon="coins" value={fmtPct(b.tax_take)} sub={`of output · ${fmtMoney(revTotal)} ${currency}`} />
          <Stat label="Balance" icon="scroll" value={`${fmtSigned((b.balance / gdp) * 100)}%`} sub={b.balance >= 0 ? "surplus, share of output" : "deficit, share of output"} />
          <Stat label="Public debt" icon="alert" value={fmtPct(b.debt_ratio)} sub={`of output · ${fmtMoney(b.debt)} ${currency}`} />
          <Stat label="Borrowing cost" icon="clock" value={`${b.interest_rate}%`} sub={`rated ${b.rating}`} />
        </StatGrid>
        <div className="econ-grid">
          <div>
            <h4 className="econ-sub">Where the money comes from</h4>
            <ShareList rows={rev.map(([k, v]) => ({ label: sentence(k), share: v / revTotal, colour: "var(--series-1)" }))} />
          </div>
          <div>
            <h4 className="econ-sub">Where it goes</h4>
            <ShareList rows={spend.map(([k, v]) => ({ label: sentence(k), share: v / spendTotal, colour: "var(--series-2)" }))} />
          </div>
        </div>
        {(b.debt_events.length > 0 || b.defaults.length > 0) && (
          <p className="small" style={{ marginTop: 6 }}>
            {b.debt_events.length > 0 && <>Debts run up in {b.debt_events.slice(-3).map((e, i) => <span key={e}>{i ? ", " : ""}<EntityLink kind="event" id={e} /></span>)}. </>}
            {b.defaults.length > 0 && <>Defaults: {b.defaults.map((e, i) => <span key={e}>{i ? ", " : ""}<EntityLink kind="event" id={e} /></span>)}.</>}
          </p>
        )}
      </Section>

      <Section title="Money and prices">
        <StatGrid>
          <Stat label={`Value of the ${c.currency || "currency"}`} icon="coins"
            value={cid === refCountry ? "Reference" : ec.currency.peg !== null ? "Pegged" : ec.currency.rate.toLocaleString(undefined, { maximumSignificantDigits: 3 })}
            sub={cid === refCountry ? "other money is measured against it" : `${c.currency || "units"} per ${currency}`} />
          <Stat label="Inflation" icon="alert" value={`${ec.inflation}%`} sub="a year" />
          <Stat label="Cost of living" icon="home" value={`${fmtSigned((ec.price_level - 1) * 100, 0)}%`} sub="against world prices" />
          <Stat label="A labourer's day" icon="person" value={`${ec.living.daily_wage.toLocaleString(undefined, { maximumSignificantDigits: 3 })}`} sub={c.currency || "local money"} />
        </StatGrid>
        {issuer && (
          <p className="small">Issued by <RichText text={issuer.name} />, founded {issuer.founded}; it handles {fmtMoney(issuer.turnover)} {currency} of public money a year.</p>
        )}
        {ec.currency.debasements.length > 0 && (
          <p className="small">Debased in {ec.currency.debasements.map((e, i) => <span key={e}>{i ? ", " : ""}<EntityLink kind="event" id={e} /></span>)}.</p>
        )}
      </Section>

      <Section title={`Goods (${goods.length})`} right={<span className="muted small">values in {currency} a year</span>}>
        <SortTable rows={goods} columns={goodCols} initial="supply" rowKey={(r) => r.g} caption={`Goods made and used in ${c.name}`} />
      </Section>

      <div className="econ-grid">
        <Section title="Trade partners">
          {partners.length ? (
            <ButterflyBars leftLabel="Buys from them" rightLabel="Sells to them"
              rows={partners.map((p) => ({ key: p.country, label: <EntityLink kind="country" id={p.country} />, left: p.imports, right: p.exports }))} />
          ) : <p className="muted small">It trades with no one.</p>}
          <p className="muted small">Exports {fmtMoney(ec.trade.exports)} · imports {fmtMoney(ec.trade.imports)} · trade is {fmtPct(ec.trade.openness)} of output.</p>
        </Section>
        <Section title={`Firms and institutions (${firms.length})`}>
          {firms.length ? (
            <BarList rows={firms.slice(0, 10).map((f) => ({
              key: f.id, value: f.turnover, display: fmtMoney(f.turnover), colour: "var(--series-1)",
              title: `${FIRM_KIND[f.kind]} · ${f.industry}`,
              label: <span><RichText text={f.name} /><span className="muted small"> · {FIRM_KIND[f.kind]}</span></span>,
            }))} />
          ) : <p className="muted small">None recorded.</p>}
        </Section>
      </div>
    </div>
  );
}
