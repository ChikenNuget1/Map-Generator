import { useState } from "react";
import type { Country } from "../../types";
import { STANCE_COLOURS, fmtNum, fmtPop, titleCase } from "../../world";
import { Chip, EntityLink, Facts, Flag, RichText, Section, useNav } from "../common";
import EntityHeader from "./EntityHeader";
import { EventList } from "./EventList";

const FACTOR_LABEL: Record<string, string> = {
  past_wars: "Past wars", lost_territory: "Lost territory", separation: "Separation", past_alliance: "Past cooperation",
  past_trade: "Old trade ties", past_marriage: "Royal marriages", betrayal: "Broken alliance", shared_culture: "Shared culture",
  shared_religion: "Shared faith", sectarian_rivalry: "Sectarian split", religious_difference: "Rival faiths",
  territorial_claim: "Territorial claim", alliance: "Alliance", trade_pact: "Trade pact", dynastic_tie: "Dynastic ties",
  power_imbalance: "Power imbalance", trade: "Trade", common_enemy: "Common enemy", at_war: "At war",
};

export default function CountryProfile({ c }: { c: Country }) {
  const { idx, setYear } = useNav();
  const [showRulers, setShowRulers] = useState(false);
  const st = c.stats;
  const p = idx.p;
  const relations = p.relations.filter((r) => r.a === c.id || r.b === c.id).sort((a, b) => a.score - b.score);
  const govNow = c.governments[c.governments.length - 1][0];
  const ruler = c.rulers[c.rulers.length - 1];
  const origin = c.parent >= 0 ? <>from <EntityLink kind="country" id={c.parent} /></> : null;
  const historic = c.ended !== null;
  const tensions = p.tensions.filter((t) => t.countries.includes(c.id));

  return (
    <div className="profile">
      <EntityHeader kind="country" id={c.id} name={c.name} notes={c.notes} lore
        badge={<Flag flag={c.flag} size={54} />}
        subtitle={<>
          <div className="formal">{c.formal_name}{c.endonym ? <span className="muted"> · native: <i>{c.endonym}</i></span> : null}</div>
          {historic && <Chip colour="#7a6a5a">Historical state · {idx.year(c.founded)} – {idx.year(c.ended)}</Chip>}
        </>} />

      {c.text?.overview && <p className="lead"><RichText text={c.text.overview} /></p>}

      <Facts rows={[
        ["Capital", <EntityLink kind="settlement" id={c.capitals[c.capitals.length - 1][0]} />],
        ["Government", idx.govLabel(govNow)],
        ["Head of state", <>{idx.title(ruler[0], c.id, ruler[1])} <EntityLink kind="figure" id={ruler[0]} />{st ? <span className="muted"> (age {st.head_of_state_age}, since {idx.year(ruler[1])})</span> : null}</>],
        ["Dynasty", idx.figure(ruler[0])?.dynasty >= 0 ? <EntityLink kind="dynasty" id={idx.figure(ruler[0]).dynasty} /> : null],
        ["Population", st ? `${fmtNum(st.population)} (${Math.round((st.urban_population / st.population) * 100)}% urban)` : null],
        ["Area", st ? `${fmtNum(st.area_km2)} km² · ${st.density}/km²` : null],
        ["Founded", <>{idx.year(c.founded)} · {titleCase(c.origin)} {origin}{c.origin_event >= 0 && <> · <EntityLink kind="event" id={c.origin_event} /></>}</>],
        ["Ended", historic ? <><EntityLink kind="event" id={c.end_event} />{c.successor >= 0 && <> · succeeded by <EntityLink kind="country" id={c.successor} /></>}</> : null],
        ["Culture", st ? <>{st.cultures.map(([k, share], i) => <span key={k}>{i ? ", " : ""}<EntityLink kind="culture" id={k} /> {Math.round(share * 100)}%</span>)}</> : <EntityLink kind="culture" id={c.culture} />],
        ["State religion", <EntityLink kind="religion" id={c.religions[c.religions.length - 1][0]} />],
        ["Currency", c.currency ? <i>{c.currency}</i> : null],
        ["Stability", st ? <>{titleCase(st.stability_label)} ({st.stability}/100)</> : null],
      ]} />

      {tensions.length > 0 && (
        <Section title="Current tensions">
          <ul className="tensions">{tensions.map((t, i) => <li key={i} className={`sev-${t.severity}`}><RichText text={t.text} /></li>)}</ul>
        </Section>
      )}

      {st && (
        <Section title="Geography">
          <p><RichText text={c.text.geography} /></p>
          <div className="bar">
            {st.biomes.map(([b, sh]) => (
              <span key={b} title={`${p.biomes[b].name} ${Math.round(sh * 100)}%`} style={{ width: `${sh * 100}%`, background: p.biomes[b].color }} />
            ))}
          </div>
          <Facts rows={[
            ["Neighbours", st.land_neighbors.length ? <>{st.land_neighbors.map((n, i) => <span key={n}>{i ? ", " : ""}<EntityLink kind="country" id={n} /></span>)}</> : "none by land"],
            ["Across the sea", st.sea_neighbors.length ? <>{st.sea_neighbors.map((n, i) => <span key={n}>{i ? ", " : ""}<EntityLink kind="country" id={n} /></span>)}</> : null],
            ["Rivers", (st.features.river || []).length ? <>{st.features.river.slice(0, 5).map((f, i) => <span key={f}>{i ? ", " : ""}<EntityLink kind="feature" id={f} /></span>)}</> : null],
            ["Mountains", (st.features.mountain_range || []).length ? <>{st.features.mountain_range.map((f, i) => <span key={f}>{i ? ", " : ""}<EntityLink kind="feature" id={f} /></span>)}</> : null],
            ["Coasts", (st.features.seas || []).length ? <>{st.features.seas.map((f, i) => <span key={f}>{i ? ", " : ""}<EntityLink kind="feature" id={f} /></span>)}</> : "landlocked"],
          ]} />
        </Section>
      )}

      {st && (
        <Section title="Economy">
          <p><RichText text={c.text.economy} /></p>
          <Facts rows={[
            ["Output", `${fmtPop(st.gdp)} ${c.currency || "units"} · ${fmtNum(st.gdp_per_capita)} per head`],
            ["Industries", st.industries.join(", ")],
            ["Resources", Object.entries(st.production).slice(0, 8).map(([r, n]) => `${p.resourceTypes[r]?.label ?? r} (${n})`).join(", ")],
            ["Exports", st.exports.map((g) => p.resourceTypes[g]?.label ?? g).join(", ") || "—"],
            ["Imports", st.imports.map((g) => p.resourceTypes[g]?.label ?? g).join(", ") || "—"],
            ["Trade partners", st.partners.length ? <>{st.partners.map((pt, i) => (
              <span key={i}>{i ? "; " : ""}<EntityLink kind="country" id={pt.country} /> ({pt.imports ? "buys " : "sells "}{(pt.imports || pt.exports || []).map((g) => p.resourceTypes[g]?.label.toLowerCase() ?? g).join(", ")})</span>
            ))}</> : null],
          ]} />
        </Section>
      )}

      {st && (
        <Section title="Military">
          <p><RichText text={c.text.military} /></p>
          <Facts rows={[
            ["Personnel", fmtNum(st.military.personnel)],
            ["Relative strength", <div className="meter"><span style={{ width: `${st.military.strength_index}%` }} /><b>{st.military.strength_index}</b></div>],
            ["Forces", st.military.composition.join(", ")],
            ["Navy", st.military.navy ? `${st.military.navy}, ${st.military.naval_ports} ports` : "none"],
            ["Fortifications", st.military.fortifications.length ? <>{st.military.fortifications.map((l, i) => <span key={l}>{i ? ", " : ""}<EntityLink kind="landmark" id={l} /></span>)}</> : null],
            ["Recent wars", st.military.recent_wars.length ? <>{st.military.recent_wars.slice(0, 5).map((w, i) => <span key={w}>{i ? "; " : ""}<EntityLink kind="event" id={w} /></span>)}</> : "none in two centuries"],
          ]} />
        </Section>
      )}

      {relations.length > 0 && (
        <Section title="International relations">
          <table className="relations">
            <tbody>
              {relations.map((r) => {
                const other = r.a === c.id ? r.b : r.a;
                return (
                  <tr key={other}>
                    <td className="rel-country"><Flag flag={idx.country(other).flag} size={22} /> <EntityLink kind="country" id={other} /></td>
                    <td><Chip colour={STANCE_COLOURS[r.stance]}>{r.stance}</Chip></td>
                    <td className="rel-reasons">
                      {r.reasons.slice(0, 4).map((x, i) => (
                        <span key={i} className={x.weight >= 0 ? "pos" : "neg"} title={`${x.weight > 0 ? "+" : ""}${x.weight}`}>
                          {FACTOR_LABEL[x.factor] ?? x.factor}
                          {x.events && x.events.length > 0 && x.events[x.events.length - 1] >= 0 && <> (<EntityLink kind="event" id={x.events[x.events.length - 1]}>see</EntityLink>)</>}
                          {x.factor === "territorial_claim" && x.settlements && <> on {x.settlements.slice(0, 2).map((s: number, j: number) => <span key={s}>{j ? ", " : ""}<EntityLink kind="settlement" id={s} /></span>)}</>}
                        </span>
                      ))}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Section>
      )}

      {c.claims.length > 0 && (
        <Section title="Territorial claims">
          <ul>{c.claims.map((cl) => (
            <li key={cl.settlement}><EntityLink kind="settlement" id={cl.settlement} /> (held by <EntityLink kind="country" id={idx.settlement(cl.settlement).owners.slice(-1)[0][0]} />), claimed since {idx.year(cl.since)} after <EntityLink kind="event" id={cl.event} /></li>
          ))}</ul>
        </Section>
      )}

      {st && (
        <Section title={`Settlements (${st.settlements.length})`}>
          <div className="settlement-list">
            {st.settlements.slice(0, 24).map((sid) => {
              const s = idx.settlement(sid);
              return (
                <div key={sid}>
                  <EntityLink kind="settlement" id={sid} />
                  <span className="muted"> {s.stats.tier} · {fmtPop(s.population)}{s.stats.capital_of === c.id ? " · capital" : ""}</span>
                </div>
              );
            })}
            {st.settlements.length > 24 && <div className="muted">…and {st.settlements.length - 24} smaller places</div>}
          </div>
        </Section>
      )}

      <Section title="History" right={<button className="link-button" onClick={() => setYear(c.founded)}>view map at founding</button>}>
        <p><RichText text={c.text?.history} /></p>
        <Facts rows={[
          ["Governments", <>{c.governments.map(([g, y, e], i) => <span key={i}>{i ? " → " : ""}{e >= 0 ? <EntityLink kind="event" id={e}>{idx.govLabel(g)}</EntityLink> : idx.govLabel(g)} ({y > 0 ? y : "—"})</span>)}</>],
          ["Capitals", <>{c.capitals.map(([s, y], i) => <span key={i}>{i ? " → " : ""}<EntityLink kind="settlement" id={s} /> ({y})</span>)}</>],
        ]} />
        <button className="link-button" onClick={() => setShowRulers(!showRulers)}>{showRulers ? "Hide" : "Show"} all {c.rulers.length} rulers</button>
        {showRulers && (
          <ol className="rulers">
            {c.rulers.map(([fid, from, to, how], i) => (
              <li key={i}><EntityLink kind="figure" id={fid} /> <span className="muted">{from}–{to ?? "present"}{how && how !== "died" ? ` (${how})` : ""}</span></li>
            ))}
          </ol>
        )}
        <EventList events={idx.eventsFor("country", c.id).filter((e) => e.type !== "battle")} minImportance={2} />
      </Section>
    </div>
  );
}
