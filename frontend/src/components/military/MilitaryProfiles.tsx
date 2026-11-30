// Military pieces shared by the Military tab and the details panel: a country's armed forces, the profiles of services,
// installations and equipment, war records, military consequences of events, careers and the installations of a town.
import { useState } from "react";
import type { MilChronicle, MilCountry, MilDesign, MilForce, MilInstallation } from "../../types";
import { Chip, EntityLink, Facts, RichInline, RichText, Section, Stat, StatGrid, useNav } from "../common";
import { fmtMoney, StackedBar, useMoney } from "../economy/parts";
import Icon from "../icons";
import EntityHeader from "../profiles/EntityHeader";
import { CATEGORY, DESIGN_STATUS, DOCTRINE, EQUIP_LABEL, FORCE_KIND, GROUP_LABEL, INDICATOR, INSTALLATION_KIND, INSTALLATION_STATUS,
  MODEL, NOW_LABEL, PROGRAMME_STATUS, RECRUITMENT, REPUTATION, ATTITUDE, fmtCount } from "./labels";

const capFirst = (s: string) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : s);

export function useMil() {
  return useNav().idx.p.military ?? null;
}

export function kitLabel(d: MilDesign): string {
  return d.key === "war_beast" ? d.beast || "war beasts" : EQUIP_LABEL[d.key] ?? d.key.replace(/_/g, " ");
}

/** Chronicle entries as a dated list. */
export function ChronicleList({ ids, limit = 12 }: { ids: number[]; limit?: number }) {
  const M = useMil();
  const [all, setAll] = useState(false);
  if (!M || !ids.length) return null;
  const rows = [...ids].sort((a, b) => M.chronicle[b].year - M.chronicle[a].year || M.chronicle[b].importance - M.chronicle[a].importance);
  const shown = all ? rows : rows.slice(0, limit);
  return (
    <>
      <ol className="timeline-list mil-chronicle">{shown.map((i) => {
        const e: MilChronicle = M.chronicle[i];
        return <li key={i} className={`imp-${e.importance}`}><span className="muted">{e.year}</span><span><RichText text={e.text} /></span></li>;
      })}</ol>
      {rows.length > limit && <button className="text-btn" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${rows.length}`}</button>}
    </>
  );
}

/** Separate capability indicators, and the gap between strength on paper and strength in practice. */
export function Assessment({ a }: { a: MilCountry["assessment"] }) {
  return (
    <div className="mil-assess">
      <div className="mil-paper" role="img" aria-label={`On paper ${a.theoretical} of 100, ready ${a.operational} of 100`}>
        <div className="mil-paper-row"><span>On paper</span><span className="bar-track"><span className="bar theo" style={{ width: `${a.theoretical}%` }} /></span><b className="num">{a.theoretical}</b></div>
        <div className="mil-paper-row"><span>Ready to fight</span><span className="bar-track"><span className="bar oper" style={{ width: `${a.operational}%` }} /></span><b className="num">{a.operational}</b></div>
      </div>
      <dl className="mil-indicators">
        {INDICATOR.filter(([k]) => a.indicators[k] !== null && a.indicators[k] !== undefined).map(([k, label]) => (
          <div key={k} className={a.strengths.includes(k) ? "strong" : a.weaknesses.includes(k) ? "weak" : ""}>
            <dt>{label}</dt>
            <dd><span className="bar-track"><span className="bar" style={{ width: `${a.indicators[k]}%` }} /></span><span className="num">{a.indicators[k]}</span></dd>
          </div>
        ))}
      </dl>
      <p className="muted small">Relative to the strongest state in the world (100). Judgements drawn from the record, not measurements.</p>
    </div>
  );
}

/** A country's armed forces. ``full`` shows everything (the Military tab); otherwise a summary for the details panel. */
export function CountryMilitary({ cid, full = false, onOpen }: { cid: number; full?: boolean; onOpen?: () => void }) {
  const M = useMil();
  const { currency } = useMoney();
  const prof = M?.countries[String(cid)];
  if (!M || !prof) return <p className="muted">No armed forces recorded for this country.</p>;
  const forces = prof.forces.map((i) => M.forces[i]);
  const services = forces.filter((f) => f.group !== "agency");
  const agencies = forces.filter((f) => f.group === "agency");
  const p = prof.personnel;
  const fin = prof.finance;
  const kit = M.equipment.filter((d) => d.users.some((u) => u.country === cid));
  const insts = prof.installations.map((i) => M.installations[i]);
  const byCat = new Map<string, MilDesign[]>();
  for (const d of kit) byCat.set(d.category, [...(byCat.get(d.category) || []), d]);
  return (
    <div className="mil-country">
      <p className="lead"><RichText text={prof.text.overview} /></p>
      <StatGrid>
        <Stat label="Under arms" icon="shield" value={fmtCount(p.active)} sub={`${(p.share * 100).toFixed(1)}% of the people`} />
        <Stat label="Reserves" icon="users" value={fmtCount(p.reserve)} sub={RECRUITMENT[p.recruitment] ?? p.recruitment} />
        <Stat label="Defence budget" icon="coins" value={fmtMoney(fin.budget)} sub={`${(fin.share_gdp * 100).toFixed(1)}% of output · ${currency}`} />
        <Stat label="Strength" icon="swords" value={`${prof.assessment.operational}`} sub={`ready · ${prof.assessment.theoretical} on paper`} />
      </StatGrid>
      {!full && onOpen && <button className="btn" onClick={onOpen}><Icon name="shield" size={16} />Open the full military profile</button>}
      <Section title="Forces" right={<span className="muted small">{MODEL[prof.model]} · doctrine: {DOCTRINE[prof.doctrine.primary]}</span>}>
        <ul className="list">{services.map((f) => (
          <li key={f.id}><EntityLink kind="force" id={f.id} /> <span className="muted small">· {FORCE_KIND[f.kind]} · {fmtCount(f.personnel.active || f.personnel.reserve || 0)}
            {f.personnel.active ? "" : " reservists"}{f.leader >= 0 && <> · led by <EntityLink kind="person" id={f.leader} /></>}</span></li>
        ))}</ul>
        {prof.commander_in_chief >= 0 && <p className="small">Supreme commander: <EntityLink kind="person" id={prof.commander_in_chief} /></p>}
      </Section>
      <Section title="Capability"><Assessment a={prof.assessment} /><p className="prose"><RichText text={prof.text.assessment} /></p></Section>
      <Section title="Doctrine">
        <div className="reasons" style={{ marginBottom: 6 }}>
          <Chip colour="var(--series-1)">{DOCTRINE[prof.doctrine.primary]}</Chip>
          {prof.doctrine.secondary.map((k) => <Chip key={k} outline>{DOCTRINE[k]}</Chip>)}
        </div>
        <p className="prose"><RichText text={prof.text.doctrine} /></p>
      </Section>
      {full && (
        <>
          <Section title="Personnel">
            <StackedBar label="Who serves" parts={[
              { key: "pro", label: "Professionals", value: p.professional, colour: "var(--series-1)" },
              { key: "con", label: "Conscripts", value: p.conscripts, colour: "var(--series-2)" },
              { key: "mil", label: "Levies and militia", value: p.militia, colour: "var(--series-3)" },
            ].filter((x) => x.value > 0)} />
            <p className="prose"><RichText text={prof.text.personnel} /></p>
          </Section>
          <Section title="Equipment" right={<span className="muted small">{kit.length} types in service</span>}>
            {[...byCat.entries()].map(([cat, ds]) => (
              <div key={cat} className="mil-kit-group">
                <h4>{CATEGORY[cat] ?? cat}</h4>
                <ul className="list">{ds.map((d) => {
                  const u = d.users.find((x) => x.country === cid)!;
                  return <li key={d.id}><EntityLink kind="equipment" id={d.id} /> <span className="muted small">· {kitLabel(d)} · {fmtCount(u.quantity)}
                    {u.reserve ? " in reserve" : ""} · {Math.round(u.operational * 100)}% serviceable · {d.country === cid ? "made at home" : <>from <EntityLink kind="country" id={d.country} /></>}</span></li>;
                })}</ul>
              </div>
            ))}
          </Section>
          <Section title="Installations" right={<span className="muted small">{insts.length}</span>}>
            <ul className="list">{insts.map((i) => (
              <li key={i.id}><EntityLink kind="installation" id={i.id} /> <span className="muted small">· {INSTALLATION_KIND[i.kind]} · since {i.built}
                {i.status !== "active" ? ` · ${INSTALLATION_STATUS[i.status]}` : ""}</span></li>
            ))}</ul>
          </Section>
          <Section title="Money and industry">
            <StackedBar label="Defence budget" parts={Object.entries(fin.split).filter(([, v]) => v > 0).map(([k, v], i) => ({
              key: k, label: { pay: "Pay", upkeep: "Upkeep & operations", procurement: "New equipment", research: "Research", works: "Building" }[k] ?? k,
              value: v, colour: `var(--series-${i + 1})` }))} />
            <p className="prose"><RichText text={prof.text.industry} /></p>
            {M.programmes.some((x) => x.country === cid && x.status !== "completed") && (
              <ul className="list">{M.programmes.filter((x) => x.country === cid && x.status !== "completed").slice(0, 8).map((x) => (
                <li key={x.id}>{x.name ? <b>{x.name}: </b> : null}{fmtCount(x.quantity)} <EntityLink kind="equipment" id={x.design} />
                  <span className="muted small"> · {PROGRAMME_STATUS[x.status]} · since {x.start}{x.supplier !== cid && <> · from <EntityLink kind="country" id={x.supplier} /></>}</span></li>
              ))}</ul>
            )}
          </Section>
          {agencies.length > 0 && (
            <Section title="Intelligence and security">
              <ul className="list">{agencies.map((f) => (
                <li key={f.id}><EntityLink kind="force" id={f.id} /> <span className="muted small">· {FORCE_KIND[f.kind]}
                  {f.reputation ? ` · ${REPUTATION[f.reputation]}` : ""}{f.leader >= 0 && <> · <EntityLink kind="person" id={f.leader} /></>}</span></li>
              ))}</ul>
            </Section>
          )}
          <Section title="Military culture" right={<span className="muted small">{ATTITUDE[prof.culture.attitude.label]}</span>}>
            <p className="prose"><RichText text={prof.text.culture} /></p>
          </Section>
          {prof.notables.commanders.length > 0 && (
            <Section title="Famous commanders">
              <ul className="list">{prof.notables.commanders.map(([pid, fig, won, lost]) => (
                <li key={fig}>{pid >= 0 ? <EntityLink kind="person" id={pid} /> : <EntityLink kind="figure" id={fig} />}
                  <span className="muted small"> · {won} battle{won === 1 ? "" : "s"} won{lost ? `, ${lost} lost` : ""}</span></li>
              ))}</ul>
            </Section>
          )}
          <Section title="Military history"><ChronicleList ids={prof.timeline} limit={20} /></Section>
        </>
      )}
      {!full && (
        <Section title="Recent military history"><ChronicleList ids={prof.timeline} limit={6} /></Section>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ profiles in the details panel
export function ForceProfile({ f }: { f: MilForce }) {
  const { idx } = useNav();
  const M = useMil()!;
  const subs = M.forces.filter((x) => x.parent === f.id);
  const bases = M.installations.filter((i) => i.units.includes(f.id));
  return (
    <div className="profile">
      <EntityHeader kind="force" id={f.id} name={capFirst(f.name)} notes={f.notes} kindLabel={`${FORCE_KIND[f.kind]} · ${GROUP_LABEL[f.group]}`}
        subtitle={<><span>since {f.founded}</span><span><EntityLink kind="country" id={f.country} /></span></>} />
      {f.official && <p className="muted small">Officially <RichInline text={f.official} /></p>}
      {f.native && <p className="muted small">In {idx.culture(idx.country(f.country).culture)?.language?.name || "its own tongue"}: <i>{f.native}</i> “{f.gloss}”</p>}
      <p className="lead"><RichText text={f.text} /></p>
      <Facts rows={[
        ["Founded", <>{f.founded}{f.founding.event >= 0 && <> · <EntityLink kind="event" id={f.founding.event} /></>}</>],
        ["Headquarters", <EntityLink kind="settlement" id={f.hq} />],
        ["Answers to", f.authority],
        ["Leader", f.leader >= 0 ? <><EntityLink kind="person" id={f.leader} /> <span className="muted">· {f.leader_title}</span></> : null],
        ["Strength", f.personnel.active ? fmtCount(f.personnel.active) : f.personnel.reserve ? `${fmtCount(f.personnel.reserve)} reservists` : null],
        ["Structure", f.structure.length ? f.structure.map(([u, n]) => `${n} ${u}`).join(" · ") : null],
        ["Recruitment", RECRUITMENT[f.recruitment] ?? f.recruitment],
        ["Part of", f.parent >= 0 ? <EntityLink kind="force" id={f.parent} /> : null],
        ["Includes", subs.length ? <>{subs.map((x, i) => <span key={x.id}>{i ? ", " : ""}<EntityLink kind="force" id={x.id} /></span>)}</> : null],
        ["Reputation", f.reputation ? REPUTATION[f.reputation] : null],
      ]} />
      {f.estimates && f.estimates.length > 0 && (
        <Section title="What it believes about rivals" right={<span className="muted small">estimates, not facts</span>}>
          <ul className="list">{f.estimates.map((e) => (
            <li key={e.country}><EntityLink kind="country" id={e.country} /> <span className="muted small">· {fmtCount(e.low)}–{fmtCount(e.high)} under arms · {e.confidence} confidence</span></li>
          ))}</ul>
        </Section>
      )}
      {bases.length > 0 && (
        <Section title="Stationed at">
          <ul className="list">{bases.map((i) => <li key={i.id}><EntityLink kind="installation" id={i.id} /> <span className="muted small">· {INSTALLATION_KIND[i.kind]}</span></li>)}</ul>
        </Section>
      )}
      <Section title="History"><ChronicleList ids={idx.chronicleOf.get(`force:${f.id}`) || []} /></Section>
    </div>
  );
}

export function InstallationProfile({ i }: { i: MilInstallation }) {
  const { idx, setYear } = useNav();
  return (
    <div className="profile">
      <EntityHeader kind="installation" id={i.id} name={capFirst(i.name)} notes={i.notes} kindLabel={INSTALLATION_KIND[i.kind]}
        subtitle={<><span>built {i.built}</span><span><EntityLink kind="country" id={i.country} /></span>
          <Chip>{i.status === "decommissioned" && NOW_LABEL[i.now] ? NOW_LABEL[i.now] : INSTALLATION_STATUS[i.status]}</Chip></>} />
      {i.native && <p className="muted small"><i>{i.native}</i> “{i.gloss}”</p>}
      <p className="lead"><RichText text={i.text} /></p>
      <button className="btn" onClick={() => setYear(i.built)}><Icon name="clock" size={16} />See the map in {i.built}</button>
      <Facts rows={[
        ["Near", <EntityLink kind="settlement" id={i.settlement} />],
        ["Built by", i.builder >= 0 ? <EntityLink kind="country" id={i.builder} /> : null],
        ["Built after", i.cause >= 0 ? <EntityLink kind="event" id={i.cause} /> : null],
        ["Landmark", i.landmark >= 0 ? <EntityLink kind="landmark" id={i.landmark} /> : null],
        ["Seat of", i.family >= 0 ? <EntityLink kind="family" id={i.family} /> : null],
        ["Facing", i.facing !== undefined && i.facing >= 0 ? <EntityLink kind="country" id={i.facing} /> : null],
        ["Holds", Object.keys(i.capacity).length ? Object.entries(i.capacity).map(([k, v]) => `${fmtCount(v)} ${k}`).join(" · ") : null],
        ["Commandant", i.commandant !== undefined && i.commandant >= 0 ? <EntityLink kind="person" id={i.commandant} /> : null],
        ["Home to", i.units.length ? <>{i.units.map((u, k) => <span key={u}>{k ? ", " : ""}<EntityLink kind="force" id={u} /></span>)}</> : null],
      ]} />
      {i.graduates && i.graduates.length > 0 && (
        <Section title="Notable graduates">
          <ul className="list">{i.graduates.map((p) => <li key={p}><EntityLink kind="person" id={p} /></li>)}</ul>
        </Section>
      )}
      <Section title="Through the years">
        <ol className="timeline-list">{i.history.map((h, k) => (
          <li key={k}><span className="muted">{h.year}</span><span>{h.kind[0].toUpperCase() + h.kind.slice(1)}
            {h.country !== undefined && h.country >= 0 && h.kind === "captured" && <> by <EntityLink kind="country" id={h.country} /></>}
            {h.event !== undefined && h.event >= 0 && <> · <EntityLink kind="event" id={h.event} /></>}</span></li>
        ))}</ol>
      </Section>
      <p className="muted small">{idx.name("settlement", i.settlement)} lies {i.status === "active" ? "within" : "near"} the lands of {idx.name("country", i.country)}.</p>
    </div>
  );
}

export function EquipmentProfile({ d }: { d: MilDesign }) {
  const M = useMil()!;
  const progs = M.programmes.filter((p) => p.design === d.id);
  return (
    <div className="profile">
      <EntityHeader kind="equipment" id={d.id} name={capFirst(d.name)} notes={d.notes} kindLabel={`${CATEGORY[d.category] ?? d.category} · ${kitLabel(d)}`}
        subtitle={<><span>since {d.introduced}</span><span><EntityLink kind="country" id={d.country} /></span><Chip>{DESIGN_STATUS[d.status] ?? d.status}</Chip></>} />
      {d.native && <p className="muted small"><i>{d.native}</i> “{d.gloss}”</p>}
      <p className="lead"><RichText text={d.text} /></p>
      <Facts rows={[
        ["Made by", d.maker.firm !== undefined ? <EntityLink kind="firm" id={d.maker.firm} /> : d.maker.installation !== undefined ? <EntityLink kind="installation" id={d.maker.installation} /> : null],
        ["Line since", d.line_since && d.line_since !== d.introduced ? d.line_since : null],
        ["Current model", d.introduced],
        ["Built", d.produced ? fmtCount(d.produced) : null],
        ["Upkeep", ["", "Light", "Moderate", "Heavy", "Very heavy"][d.upkeep]],
        ["Replaced by", d.replaced_by >= 0 ? <EntityLink kind="equipment" id={d.replaced_by} /> : null],
        ["Animal", d.species !== undefined ? <EntityLink kind="species" id={d.species} /> : null],
      ]} />
      {d.users.length > 0 && (
        <Section title="In service with">
          <table className="data-table compact">
            <thead><tr><th>Country</th><th className="num">Number</th><th className="num">Serviceable</th><th>Since</th></tr></thead>
            <tbody>{[...d.users].sort((a, b) => b.quantity - a.quantity).map((u, k) => (
              <tr key={k}><td><EntityLink kind="country" id={u.country} />{u.reserve && <span className="muted small"> · reserve</span>}</td>
                <td className="num">{fmtCount(u.quantity)}</td><td className="num">{Math.round(u.operational * 100)}%</td><td>{u.since}</td></tr>
            ))}</tbody>
          </table>
        </Section>
      )}
      {progs.length > 0 && (
        <Section title="Procurement">
          <ul className="list">{progs.map((p) => (
            <li key={p.id}>{p.name ? <b>{p.name}: </b> : null}<EntityLink kind="country" id={p.country} /> ordered {fmtCount(p.quantity)}
              <span className="muted small"> · {p.start}{p.end ? `–${p.end}` : ""} · {PROGRAMME_STATUS[p.status]}{p.licence ? " · licence-built" : ""}
                {p.cause >= 0 && <> · after <EntityLink kind="event" id={p.cause} /></>}</span></li>
          ))}</ul>
        </Section>
      )}
      {d.wars.length > 0 && (
        <Section title="Used in">
          <ul className="list">{d.wars.map((w) => <li key={w}><EntityLink kind="event" id={w} /></li>)}</ul>
        </Section>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ in other profiles
export function WarRecord({ eid }: { eid: number }) {
  const M = useMil();
  const rec = M?.wars[String(eid)];
  if (!M || !rec) return null;
  return (
    <Section title="War record">
      <p className="prose"><RichText text={rec.text} /></p>
      <div className="war-sides">
        {rec.sides.map((s, k) => (
          <div key={k} className={`war-side ${rec.winner === k ? "won" : rec.winner >= 0 ? "lost" : ""}`}>
            <h4>{s.role === "attackers" ? "Attackers" : "Defenders"}{rec.winner === k && <Chip colour="var(--tone-good)">won</Chip>}</h4>
            <ul className="list">{s.countries.map((c) => <li key={c}><EntityLink kind="country" id={c} /> <span className="muted small">· {fmtCount(s.forces[String(c)] || 0)} raised
              {rec.cost[String(c)] ? ` · cost ${Math.round(rec.cost[String(c)] * 100)}% of a year's output` : ""}</span></li>)}</ul>
            {s.commanders.length > 0 && <p className="small">Commanders: {s.commanders.map(([pid, fig], i) => <span key={fig}>{i ? ", " : ""}{pid >= 0 ? <EntityLink kind="person" id={pid} /> : <EntityLink kind="figure" id={fig} />}</span>)}</p>}
            <p className="small muted">{fmtCount(s.killed)} killed · {fmtCount(s.wounded)} wounded{s.disease ? ` · ${fmtCount(s.disease)} dead of disease` : ""}</p>
            {s.losses.length > 0 && <p className="small">Lost: {s.losses.map((l, i) => <span key={i}>{i ? ", " : ""}{fmtCount(l.count)} {l.design !== undefined ? <EntityLink kind="equipment" id={l.design} /> : l.label}</span>)}</p>}
          </div>
        ))}
      </div>
      {rec.battles.length > 0 && (
        <p className="small muted">{[["field", "field battle", "field battles"], ["siege", "siege", "sieges"], ["naval", "battle at sea", "battles at sea"]]
          .map(([k, one, many]) => [rec.battles.filter((b) => b.kind === k).length, one, many] as [number, string, string]).filter(([n]) => n > 0)
          .map(([n, one, many]) => `${n} ${n === 1 ? one : many}`).join(" · ")}{rec.civilians ? ` · ${fmtCount(rec.civilians)} townspeople killed` : ""}</p>
      )}
      {rec.reforms.length > 0 && <><div className="chain-label">Reforms it provoked</div><ChronicleList ids={rec.reforms} /></>}
    </Section>
  );
}

export function MilitaryConsequences({ eid }: { eid: number }) {
  const { idx } = useNav();
  const ids = (idx.chronicleOf.get(`event:${eid}`) || []).filter((i) => idx.p.military!.chronicle[i].kind !== "reform" || !idx.p.military!.wars[String(eid)]);
  if (!ids.length) return null;
  return <Section title="Military consequences"><ChronicleList ids={ids} limit={8} /></Section>;
}

export function MilitaryCareer({ pid }: { pid: number }) {
  const M = useMil();
  const car = M?.careers[String(pid)];
  if (!car) return null;
  return (
    <Section title="Military career">
      {car.post && <p className="small"><b>{car.post.title}</b> of {car.post.force !== undefined ? <EntityLink kind="force" id={car.post.force} /> : <EntityLink kind="installation" id={car.post.installation!} />} since {car.post.since}</p>}
      <p className="prose"><RichText text={car.text} /></p>
    </Section>
  );
}

export function InstallationsHere({ sid }: { sid: number }) {
  const { idx } = useNav();
  const ids = idx.installationsAt.get(sid) || [];
  if (!ids.length) return null;
  const M = idx.p.military!;
  return (
    <Section title="Military sites">
      <ul className="list">{ids.map((i) => <li key={i}><EntityLink kind="installation" id={i} /> <span className="muted small">· {INSTALLATION_KIND[M.installations[i].kind]}
        {M.installations[i].status !== "active" ? ` · ${INSTALLATION_STATUS[M.installations[i].status]}` : ""}</span></li>)}</ul>
    </Section>
  );
}
