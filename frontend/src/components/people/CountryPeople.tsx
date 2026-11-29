// The people of one nation: age, classes, trades, peoples and faiths, literacy, migration, great families and notables.
import type { SocialClass } from "../../types";
import { fmtNum, fmtPop } from "../../world";
import { EntityLink, RichText, Section, ShareList, Stat, StatGrid, useNav } from "../common";
import { CLASS_COLOUR, CLASS_ORDER, FAMILY_KIND, MIGRATION, occupation, titleOf } from "./labels";
import Pyramid from "./Pyramid";

export function ClassBar({ classes, labels }: { classes: [SocialClass, number][]; labels: Record<string, string> }) {
  const by = Object.fromEntries(classes);
  const order = CLASS_ORDER.filter((k) => (by[k] ?? 0) > 0);
  return (
    <div className="class-block">
      <div className="class-bar" role="img" aria-label={order.map((k) => `${labels[k] ?? k} ${Math.round(by[k] * 100)}%`).join(", ")}>
        {order.map((k) => <span key={k} title={`${labels[k] ?? k}: ${(by[k] * 100).toFixed(1)}%`}
          style={{ flexGrow: by[k], background: CLASS_COLOUR[k] }} />)}
      </div>
      <ShareList rows={order.map((k) => ({ label: labels[k] ?? k, share: by[k], colour: CLASS_COLOUR[k] }))} />
    </div>
  );
}

export default function CountryPeople({ cid, compact }: { cid: number; compact?: boolean }) {
  const { idx } = useNav();
  const soc = idx.p.society;
  const d = soc?.demographics.countries[String(cid)];
  if (!soc || !d) return <p className="muted">No census has been taken.</p>;
  const st = idx.country(cid).stats;
  const text = idx.p.society?.text?.countries?.[String(cid)];
  const gov = st ? idx.p.governments[st.government]?.title : undefined;
  const houses = soc.families.filter((f) => f.country === cid && f.status !== "extinct"
    && ["royal", "noble", "political", "merchant", "industrial"].includes(f.kind))
    .sort((a, b) => ["royal", "noble", "political", "industrial", "merchant"].indexOf(a.kind) - ["royal", "noble", "political", "industrial", "merchant"].indexOf(b.kind));
  const notables = soc.people.filter((p) => p.country === cid && p.died === null && (p.notable || p.title))
    .sort((a, b) => (b.title ? 1 : 0) - (a.title ? 1 : 0));
  const migIn = soc.migrations.filter((m) => m.to_country === cid && m.from_country !== cid).sort((a, b) => b.year - a.year);
  const migOut = soc.migrations.filter((m) => m.from_country === cid && m.to_country !== cid).sort((a, b) => b.year - a.year);
  const occTotal = d.occupations.reduce((s, o) => s + o[1], 0) || 1;
  return (
    <>
      {text && <p className="prose" style={{ marginTop: 12 }}><RichText text={text} /></p>}
      <StatGrid>
        <Stat label="Median age" icon="calendar" value={`${d.median_age} years`} sub={`${Math.round(d.under_15 * 100)}% under 15`} />
        <Stat label="Life expectancy" icon="person" value={`${Math.round(d.life_expectancy)} years`} sub={`${d.birth_rate} births per 1,000 a year`} />
        <Stat label="Literacy" icon="scroll" value={`${Math.round(d.literacy * 100)}%`} sub={`${Math.round(d.urban_share * 100)}% live in towns`} />
        <Stat label="Migration" icon="compass" value={d.net_migration > 0 ? `+${d.net_migration}‰` : `${d.net_migration}‰`}
          sub={d.net_migration < 0 ? "more leave than arrive" : d.net_migration > 0 ? "more arrive than leave" : "balanced"} />
      </StatGrid>
      <Section title="Age and sex">
        <Pyramid d={d} />
        <p className="muted small">{d.sex_ratio} men for every 100 women; {Math.round(d.over_65 * 100)}% are over 65.</p>
      </Section>
      <Section title="Social classes">
        <ClassBar classes={d.classes} labels={d.class_labels} />
      </Section>
      <Section title="What people do">
        <ShareList rows={d.occupations.slice(0, compact ? 8 : 14).map(([k, n, c]) => ({
          label: <>{occupation(k)} <span className="muted small">{fmtPop(n)}</span></>, share: n / occTotal, colour: CLASS_COLOUR[c] }))} />
      </Section>
      <Section title="Who can read">
        <ShareList rows={CLASS_ORDER.filter((k) => d.classes.find((c) => c[0] === k && c[1] > 0)).map((k) => ({
          label: d.class_labels[k], share: d.literacy_by_class[k], colour: CLASS_COLOUR[k] }))} />
      </Section>
      <Section title="Peoples and faiths">
        <ShareList rows={d.ethnic.map(([c, v]) => ({ label: <EntityLink kind="culture" id={c} />, share: v }))} />
        {d.religions.length > 1 && <ShareList rows={d.religions.map(([r, v]) => ({ label: <EntityLink kind="religion" id={r} />, share: v }))} />}
      </Section>
      {houses.length > 0 && (
        <Section title="Great families">
          <ul className="list">{houses.slice(0, compact ? 8 : 20).map((f) => (
            <li key={f.id}><EntityLink kind="family" id={f.id} /> <span className="muted small">{FAMILY_KIND[f.kind]}
              {f.seat >= 0 && <> of <EntityLink kind="settlement" id={f.seat} /></>}{f.status === "reigning" ? " · reigning" : f.status === "deposed" ? " · deposed" : ""}</span></li>
          ))}</ul>
        </Section>
      )}
      {notables.length > 0 && (
        <Section title="Notable people">
          <ul className="list">{notables.slice(0, compact ? 10 : 30).map((p) => (
            <li key={p.id}><EntityLink kind="person" id={p.id} /> <span className="muted small">
              {p.title ? titleOf(p, gov) : occupation(p.notable)}{p.home >= 0 && <> · <EntityLink kind="settlement" id={p.home} /></>}</span></li>
          ))}</ul>
        </Section>
      )}
      {(migIn.length > 0 || migOut.length > 0) && (
        <Section title="Comings and goings">
          <ul className="list">
            {[...migIn.slice(0, 5), ...migOut.slice(0, 5)].sort((a, b) => b.year - a.year).map((m) => (
              <li key={m.id}>{MIGRATION[m.kind] ?? m.kind}: about {fmtNum(m.people)}{" "}
                {m.to_country === cid ? <>from <EntityLink kind="country" id={m.from_country} /></> : <>to <EntityLink kind="country" id={m.to_country} /></>}
                <span className="muted small"> · {m.status === "ongoing" ? "ongoing" : m.year}{m.event >= 0 && <> · <EntityLink kind="event" id={m.event} /></>}</span></li>
            ))}
          </ul>
        </Section>
      )}
    </>
  );
}
