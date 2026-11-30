import { useState } from "react";
import type { Country } from "../../types";
import { STANCE_COLOURS, fmtNum, fmtPop, titleCase } from "../../world";
import { Callout, Chip, EntityLink, Facts, Flag, RichText, Section, ShareList, Sparkline, Stat, StatGrid, Tabs, useNav } from "../common";
import Icon from "../icons";
import EntityHeader from "./EntityHeader";
import { EventList } from "./EventList";
import { FACTION_KIND } from "./PoliticsProfiles";
import { NationalSymbols } from "../wildlife/WildlifeView";
import NewsFeed from "../news/NewsFeed";
import CountryPeople from "../people/CountryPeople";
import { CountryMilitary } from "../military/MilitaryProfiles";

const ECONOMIC_EVENTS = new Set(["economic_crisis", "golden_age", "discovery", "industrialisation", "trade_pact", "famine"]);

const FACTOR_LABEL: Record<string, string> = {
  past_wars: "Past wars", lost_territory: "Lost territory", separation: "Bitter separation", past_alliance: "Past cooperation",
  past_trade: "Old trade ties", past_marriage: "Royal marriages", betrayal: "Broken alliance", shared_culture: "Shared culture",
  shared_religion: "Shared faith", sectarian_rivalry: "Sectarian split", religious_difference: "Rival faiths",
  territorial_claim: "Territorial claim", alliance: "Alliance", trade_pact: "Trade pact", dynastic_tie: "Dynastic ties",
  power_imbalance: "Power imbalance", trade: "Trade", common_enemy: "Common enemy", at_war: "At war",
};
const STANCE_LABEL: Record<string, string> = {
  war: "At war", hostile: "Hostile", tense: "Tense", neutral: "Neutral", cordial: "Cordial", friendly: "Friendly", allied: "Allied",
};

export default function CountryProfile({ c }: { c: Country }) {
  const { idx, setYear, openEconomy, openMilitary } = useNav();
  const st = c.stats;
  const p = idx.p;
  const relations = p.relations.filter((r) => r.a === c.id || r.b === c.id).sort((a, b) => a.score - b.score);
  const govNow = c.governments[c.governments.length - 1][0];
  const ruler = c.rulers[c.rulers.length - 1];
  const historic = c.ended !== null;
  const tensions = p.tensions.filter((t) => t.countries.includes(c.id));
  const capital = c.capitals[c.capitals.length - 1][0];
  const dynasty = idx.figure(ruler[0])?.dynasty ?? -1;
  const res = (g: string) => p.resourceTypes[g]?.label ?? g;
  // figures are measured in the reference money (the largest economy's); older worlds fall back to local money
  const money = (p.economy ? idx.country(p.economy.reference)?.currency : c.currency) || "units";

  const overview = () => (
    <>
      {c.text?.overview && <p className="lead"><RichText text={c.text.overview} /></p>}
      {tensions.length > 0 && (
        <Section title="Pressing matters">
          {tensions.map((t, i) => <Callout key={i} severity={t.severity}><RichText text={t.text} /></Callout>)}
        </Section>
      )}
      {st && (
        <Section title="People">
          <ShareList rows={st.cultures.map(([k, share]) => ({ label: <EntityLink kind="culture" id={k} />, share }))} />
          <Facts rows={[
            ["State faith", <EntityLink kind="religion" id={c.religions[c.religions.length - 1][0]} />],
            ["Other faiths", st.religions.filter(([r]) => r !== st.state_religion).length ?
              <>{st.religions.filter(([r]) => r !== st.state_religion).map(([r, sh], i) => <span key={r}>{i ? ", " : ""}<EntityLink kind="religion" id={r} /> ({Math.round(sh * 100)}%)</span>)}</> : null],
            ["Urban share", `${Math.round((st.urban_population / st.population) * 100)}% live in towns and cities`],
            ["Stability", <>{titleCase(st.stability_label)} <span className="muted">({st.stability}/100)</span></>],
            ["Symbols", idx.p.wildlife?.national[String(c.id)] ? <NationalSymbols cid={c.id} /> : null],
          ]} />
        </Section>
      )}
      {st && (
        <Section title="Land">
          <p className="prose"><RichText text={c.text.geography} /></p>
          <div className="bar" role="img" aria-label={`Landscapes: ${st.biomes.map(([b, sh]) => `${p.biomes[b].name} ${Math.round(sh * 100)}%`).join(", ")}`}>
            {st.biomes.map(([b, sh]) => <span key={b} title={`${p.biomes[b].name} ${Math.round(sh * 100)}%`} style={{ width: `${sh * 100}%`, background: p.biomes[b].color }} />)}
          </div>
          <Facts rows={[
            ["Neighbours", st.land_neighbors.length ? <>{st.land_neighbors.map((n, i) => <span key={n}>{i ? ", " : ""}<EntityLink kind="country" id={n} /></span>)}</> : "None by land"],
            ["Across the sea", st.sea_neighbors.length ? <>{st.sea_neighbors.map((n, i) => <span key={n}>{i ? ", " : ""}<EntityLink kind="country" id={n} /></span>)}</> : null],
            ["Rivers", (st.features.river || []).length ? <>{st.features.river.slice(0, 5).map((f, i) => <span key={f}>{i ? ", " : ""}<EntityLink kind="feature" id={f} /></span>)}</> : null],
            ["Mountains", (st.features.mountain_range || []).length ? <>{st.features.mountain_range.map((f, i) => <span key={f}>{i ? ", " : ""}<EntityLink kind="feature" id={f} /></span>)}</> : null],
            ["Coasts", (st.features.seas || []).length ? <>{st.features.seas.map((f, i) => <span key={f}>{i ? ", " : ""}<EntityLink kind="feature" id={f} /></span>)}</> : "Landlocked"],
          ]} />
        </Section>
      )}
      {st && (
        <Section title={`Cities and towns (${st.settlements.length})`}>
          <div className="place-grid">
            {st.settlements.slice(0, 16).map((sid) => {
              const s = idx.settlement(sid);
              return <div key={sid}><EntityLink kind="settlement" id={sid} /><span className="muted">{s.stats.capital_of === c.id ? "★ " : ""}{fmtPop(s.population)}</span></div>;
            })}
          </div>
          {st.settlements.length > 16 && <p className="muted small" style={{ marginTop: 6 }}>…and {st.settlements.length - 16} smaller places.</p>}
        </Section>
      )}
    </>
  );

  const government = () => (
    <>
      <Facts rows={[
        ["Form", idx.govLabel(govNow)],
        ["Since", <>{idx.year(c.governments[c.governments.length - 1][1])}{c.governments[c.governments.length - 1][2] >= 0 && <> · <EntityLink kind="event" id={c.governments[c.governments.length - 1][2]} /></>}</>],
        ["Head of state", <>{idx.title(ruler[0], c.id, ruler[1])} <EntityLink kind="figure" id={ruler[0]} /></>],
        ["Reigning since", <>{idx.year(ruler[1])}{st ? <span className="muted"> · age {st.head_of_state_age}</span> : null}</>],
        ["Ruling house", dynasty >= 0 ? <EntityLink kind="dynasty" id={dynasty} /> : null],
        ["Capital", <EntityLink kind="settlement" id={capital} />],
        ["Currency", c.currency ? <i>{c.currency}</i> : null],
      ]} />
      {(st?.factions || []).length > 0 && (
        <Section title="Political landscape">
          <ShareList rows={st!.factions!.map((f) => idx.faction(f)).filter(Boolean).sort((a, b) => b.influence - a.influence).map((fa) => ({
            label: <span><EntityLink kind="faction" id={fa.id}>{capitalise(idx.name("faction", fa.id))}</EntityLink>
              <span className="muted small"> · {FACTION_KIND[fa.kind] ?? titleCase(fa.kind)}</span></span>,
            share: fa.influence / 100,
          }))} />
        </Section>
      )}
      {(st?.provinces || []).length > 0 && (
        <Section title={`Provinces (${st!.provinces!.length})`}>
          <table className="country-table">
            <thead><tr><th>Province</th><th>Seat</th><th style={{ width: 90 }}>People</th></tr></thead>
            <tbody>{st!.provinces!.map((id) => idx.province(id)).filter(Boolean).map((pv) => (
              <tr key={pv.id}>
                <td><EntityLink kind="province" id={pv.id} />{pv.former_country >= 0 && <div className="muted small">once <EntityLink kind="country" id={pv.former_country} /></div>}</td>
                <td><EntityLink kind="settlement" id={pv.seat} /></td>
                <td>{fmtPop(pv.population)}</td>
              </tr>
            ))}</tbody>
          </table>
        </Section>
      )}
      <Section title="Forms of government">
        <ol className="list">
          {c.governments.map(([g, y, e], i) => (
            <li key={i}><b>{idx.govLabel(g)}</b> <span className="muted">from {idx.year(y)}</span>{e >= 0 && i > 0 && <> · <EntityLink kind="event" id={e} /></>}</li>
          ))}
        </ol>
      </Section>
      {c.capitals.length > 1 && (
        <Section title="Capitals">
          <ol className="list">{c.capitals.map(([s, y, e], i) => (
            <li key={i}><EntityLink kind="settlement" id={s} /> <span className="muted">from {idx.year(y)}</span>{e >= 0 && i > 0 && <> · <EntityLink kind="event" id={e} /></>}</li>
          ))}</ol>
        </Section>
      )}
      <Rulers c={c} />
    </>
  );

  const economy = () => st && (
    <>
      <p className="lead"><RichText text={c.text.economy} /></p>
      {c.text.finance && <p className="prose"><RichText text={c.text.finance} /></p>}
      {openEconomy && idx.p.economy?.countries[String(c.id)] && (
        <button className="btn" onClick={() => openEconomy(c.id)}><Icon name="coins" size={16} />Full economy: budget, money, goods and trade</button>
      )}
      <StatGrid>
        <Stat label="Output" icon="coins" value={fmtPop(st.gdp)} sub={`${money} a year`} />
        <Stat label="Per person" icon="users" value={fmtNum(st.gdp_per_capita)} sub={money} />
      </StatGrid>
      {(st.output_history || []).length > 2 && (
        <Section title="Output over time">
          <Sparkline points={st.output_history!} label={`Estimated yearly output of ${c.name} from ${st.output_history![0][0]} to ${st.output_history![st.output_history!.length - 1][0]}`} />
          <div className="legend-ticks"><span>{st.output_history![0][0]}</span><span>{st.output_history![st.output_history!.length - 1][0]}</span></div>
        </Section>
      )}
      <Facts rows={[
        ["Industries", st.industries.join(", ")],
        ["Exports", st.exports.map(res).join(", ") || "—"],
        ["Imports", st.imports.map(res).join(", ") || "—"],
      ]} />
      <Section title="Resources within its borders">
        <div className="reasons">{Object.entries(st.production).slice(0, 14).map(([r, n]) => <span key={r} className="reason">{res(r)} <span className="muted">×{n}</span></span>)}</div>
      </Section>
      {idx.eventsFor("country", c.id).some((e) => ECONOMIC_EVENTS.has(e.type)) && (
        <Section title="Economic history">
          <EventList events={idx.eventsFor("country", c.id).filter((e) => ECONOMIC_EVENTS.has(e.type))} limit={12} />
        </Section>
      )}
      {st.partners.length > 0 && (
        <Section title="Trading partners">
          <ul className="list">{st.partners.map((pt, i) => (
            <li key={i}><EntityLink kind="country" id={pt.country} /> — {pt.imports ? "supplies " : "buys "}
              {(pt.imports || pt.exports || []).map((g) => res(g).toLowerCase()).join(", ")}</li>
          ))}</ul>
        </Section>
      )}
    </>
  );

  const military = () => st && (idx.p.military?.countries[String(c.id)]
    ? <CountryMilitary cid={c.id} onOpen={openMilitary ? () => openMilitary(c.id) : undefined} />
    : legacyMilitary());
  const legacyMilitary = () => st && (
    <>
      <p className="lead"><RichText text={c.text.military} /></p>
      <StatGrid>
        <Stat label="Personnel" icon="shield" value={fmtNum(st.military.personnel)} />
        <Stat label="Relative strength" icon="swords" value={`${st.military.strength_index}/100`} sub="strongest state = 100" />
      </StatGrid>
      <Facts rows={[
        ["Forces", st.military.composition.join(", ")],
        ["Navy", st.military.navy ? `${st.military.navy}, ${st.military.naval_ports} ports` : "None"],
        ["War record (200 yrs)", `${st.military.record.won || 0} won · ${st.military.record.lost || 0} lost · ${st.military.record.inconclusive || 0} drawn${st.military.record.ongoing ? ` · ${st.military.record.ongoing} ongoing` : ""}`],
        ["Fortifications", st.military.fortifications.length ? <>{st.military.fortifications.map((l, i) => <span key={l}>{i ? ", " : ""}<EntityLink kind="landmark" id={l} /></span>)}</> : null],
      ]} />
      {st.military.recent_wars.length > 0 && (
        <Section title="Recent wars">
          <EventList events={st.military.recent_wars.map((w) => idx.event(w))} />
        </Section>
      )}
    </>
  );

  const diplomacy = () => (
    <>
      {relations.length === 0 && <p className="muted">No recorded relations.</p>}
      <div className="relation-list">
        {relations.map((r) => {
          const other = r.a === c.id ? r.b : r.a;
          const score = Math.max(-100, Math.min(100, r.score));
          return (
            <div key={other} className="relation card">
              <div className="relation-head">
                <Flag flag={idx.country(other).flag} size={26} />
                <EntityLink kind="country" id={other} />
                <Chip colour={STANCE_COLOURS[r.stance]}>{STANCE_LABEL[r.stance] ?? r.stance}</Chip>
              </div>
              <div className="relation-score" aria-hidden="true">
                <span style={{ left: score < 0 ? `${50 + score / 2}%` : "50%", width: `${Math.abs(score) / 2}%`, background: STANCE_COLOURS[r.stance] }} />
              </div>
              <div className="reasons">
                {r.reasons.slice(0, 5).map((x, i) => (
                  <span key={i} className={`reason ${x.weight >= 0 ? "pos" : "neg"}`} title={`${x.weight > 0 ? "+" : ""}${x.weight}`}>
                    <span aria-hidden="true">{x.weight >= 0 ? "+" : "−"}</span>
                    <span className="sr-only">{x.weight >= 0 ? "improves:" : "worsens:"}</span>
                    {FACTOR_LABEL[x.factor] ?? x.factor}
                    {x.factor === "territorial_claim" && x.settlements && <>: {x.settlements.slice(0, 2).map((s: number, j: number) => <span key={s}>{j ? ", " : ""}<EntityLink kind="settlement" id={s} /></span>)}</>}
                    {x.events && x.events.length > 0 && x.events[x.events.length - 1] >= 0 && x.factor !== "territorial_claim" && (
                      <EntityLink kind="event" id={x.events[x.events.length - 1]}><Icon name="link" size={12} /><span className="sr-only">related event</span></EntityLink>
                    )}
                  </span>
                ))}
              </div>
            </div>
          );
        })}
      </div>
      {c.claims.length > 0 && (
        <Section title="Claims on others' land">
          <ul className="list">{c.claims.map((cl) => (
            <li key={cl.settlement}><EntityLink kind="settlement" id={cl.settlement} /> (held by <EntityLink kind="country" id={idx.settlement(cl.settlement).owners.slice(-1)[0][0]} />) since <EntityLink kind="event" id={cl.event} /></li>
          ))}</ul>
        </Section>
      )}
    </>
  );

  const historyTab = () => (
    <>
      <p className="lead"><RichText text={c.text?.history} /></p>
      <button className="btn" onClick={() => setYear(c.founded)}><Icon name="clock" size={16} />See the map in {c.founded > 0 ? c.founded : 1}</button>
      <Section title="Chronicle">
        <EventList events={idx.eventsFor("country", c.id).filter((e) => e.type !== "battle")} minImportance={2} />
      </Section>
    </>
  );

  return (
    <div className="profile">
      <EntityHeader kind="country" id={c.id} name={c.name} notes={c.notes} lore kindLabel={historic ? "Former state" : "Country"}
        badge={<Flag flag={c.flag} size={60} />}
        subtitle={<>
          <div className="formal" style={{ width: "100%" }}>{c.formal_name}{c.endonym ? <> · {c.endonym}</> : null}</div>
          {historic && <Chip>{idx.year(c.founded)} – {idx.year(c.ended)}</Chip>}
          {st?.military.at_war && <Chip colour={STANCE_COLOURS.war}>At war</Chip>}
        </>} />
      {st ? (
        <StatGrid>
          <Stat label="Population" icon="users" value={fmtPop(st.population)} sub={`${st.density}/km²`} />
          <Stat label="Area" icon="map" value={`${fmtPop(st.area_km2)} km²`} sub={`${st.settlements.length} settlements`} />
          <Stat label="Capital" icon="castle" value={<EntityLink kind="settlement" id={capital} />} sub={idx.govLabel(govNow)} />
          <Stat label="Ruler" icon="crown" value={<EntityLink kind="figure" id={ruler[0]} />} sub={`${idx.title(ruler[0], c.id, ruler[1])} since ${ruler[1]}`} />
        </StatGrid>
      ) : (
        <>
          <p className="lead"><RichText text={c.text?.overview} /></p>
          <Facts rows={[
            ["Origin", <>{titleCase(c.origin)}{c.parent >= 0 && <> from <EntityLink kind="country" id={c.parent} /></>}</>],
            ["Ended", <EntityLink kind="event" id={c.end_event} />],
            ["Succeeded by", c.successor >= 0 ? <EntityLink kind="country" id={c.successor} /> : null],
            ["Last capital", <EntityLink kind="settlement" id={capital} />],
          ]} />
        </>
      )}
      <Tabs tabs={[
        { id: "overview", label: "Overview", content: overview, hidden: !st },
        { id: "government", label: "Government", content: government },
        { id: "economy", label: "Economy", content: economy, hidden: !st },
        { id: "military", label: "Military", content: military, hidden: !st },
        { id: "relations", label: `Relations${relations.length ? ` (${relations.length})` : ""}`, content: diplomacy, hidden: !st },
        { id: "people", label: "People", content: () => <CountryPeople cid={c.id} compact />, hidden: !st || !p.society },
        { id: "news", label: "News", content: () => (
          <>
            <p className="muted small" style={{ marginTop: 12 }}>What people in {c.name} are reading, hearing and whispering at the moment of the atlas.</p>
            <NewsFeed items={(p.news?.items || []).filter((it) => it.country === c.id)} />
          </>
        ), hidden: !st },
        { id: "history", label: "History", content: historyTab },
      ]} />
    </div>
  );
}

const capitalise = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

function Rulers({ c }: { c: Country }) {
  const { idx } = useNav();
  const [all, setAll] = useState(false);
  const list = all ? c.rulers : c.rulers.slice(-8);
  return (
    <Section title={`Rulers (${c.rulers.length})`} right={c.rulers.length > 8 ? <button className="text-btn" onClick={() => setAll(!all)}>{all ? "Show recent" : "Show all"}</button> : undefined}>
      <ol className="list rulers" start={all ? 1 : c.rulers.length - list.length + 1}>
        {list.map(([fid, from, to, how], i) => (
          <li key={i}><EntityLink kind="figure" id={fid} /> <span className="muted">{from}–{to ?? "today"}{how && how !== "died" ? ` · ${how}` : ""}</span></li>
        ))}
      </ol>
    </Section>
  );
}
