// A town as a place: its plan (districts round the core, the sea where the coast is, the river along its course, roads
// towards real neighbours, walls round the districts that existed when they rose), each district's story, and its
// landmarks, facilities, businesses, great houses, streets and local history.
import { useEffect, useMemo, useState } from "react";
import { api } from "../../api";
import type { City, CityDistrict, CityPlace } from "../../types";
import { fmtNum } from "../../world";
import { Chip, EntityLink, RichText, Section, Stat, StatGrid, useNav } from "../common";
import Icon from "../icons";
import { ClassBar } from "../people/CountryPeople";
import { occupation } from "../people/labels";
import { CITY_TYPE, DISTRICT_GROUP, DISTRICT_KIND, DISTRICT_STATUS, GROUP_LABEL, HOUSING, LAYOUT, PLACE_CATEGORY, placeKind } from "./labels";

type Tab = "districts" | "places" | "streets" | "history";
const pairs = (flat: number[]) => {
  const out: [number, number][] = [];
  for (let i = 0; i + 1 < flat.length; i += 2) out.push([flat[i], flat[i + 1]]);
  return out;
};
const ptsAttr = (flat: number[]) => pairs(flat).map(([x, y]) => `${x},${y}`).join(" ");
const centroid = (flat: number[]): [number, number] => {
  const p = pairs(flat);
  let a = 0, cx = 0, cy = 0;
  for (let i = 0; i < p.length; i++) {
    const [x0, y0] = p[i], [x1, y1] = p[(i + 1) % p.length];
    const f = x0 * y1 - x1 * y0;
    a += f; cx += (x0 + x1) * f; cy += (y0 + y1) * f;
  }
  if (Math.abs(a) < 1e-6) return p[0] ?? [500, 500];
  return [cx / (3 * a), cy / (3 * a)];
};
const DOUBTFUL = new Set(["declining", "abandoned", "ruined"]);

export default function CityView({ sid, onBack }: { sid: number; onBack: () => void }) {
  const { idx, worldId, select } = useNav();
  const [city, setCity] = useState<City | null>(null);
  const [error, setError] = useState("");
  const [sel, setSel] = useState(0);
  const [place, setPlace] = useState<number | null>(null);
  const [tab, setTab] = useState<Tab>("districts");
  const [cat, setCat] = useState<string>("all");
  const [show, setShow] = useState<Record<string, boolean>>({ landmark: true, memorial: true, facility: false, business: false, residence: true });
  const s = idx.settlement(sid);

  useEffect(() => {
    let live = true;
    setCity(null); setError(""); setSel(0); setPlace(null);
    api.city(worldId, sid).then((c) => live && setCity(c)).catch((e) => live && setError(String(e.message || e)));
    return () => { live = false; };
  }, [worldId, sid]);

  if (error) return <div className="center-message"><span className="error">{error}</span><button className="btn" onClick={onBack}>Back to the map</button></div>;
  if (!city) return <div className="center-message"><Icon name="map" size={36} className="globe-spin" />Walking the streets of {s.name}…</div>;

  const d = city.districts[sel] ?? city.districts[0];
  const selPlace = place !== null ? city.places[place] : null;
  const counts = city.places.reduce<Record<string, number>>((acc, p) => { acc[p.category] = (acc[p.category] || 0) + 1; return acc; }, {});
  return (
    <div className="city-view">
      <div className="city-head">
        <button type="button" className="text-btn" onClick={onBack}><Icon name="back" size={14} />Back to the map</button>
        <div className="city-title">
          <h2>{s.name}</h2>
          <div className="city-sub">
            <Chip>{CITY_TYPE[city.type] ?? city.type}</Chip>
            <span className="muted">{LAYOUT[city.layout] ?? city.layout}</span>
            {s.ruined === null && <span className="muted">· {fmtNum(s.population)} people · {city.trend}</span>}
            <button type="button" className="text-btn" onClick={() => select({ kind: "settlement", id: sid })}>Town profile</button>
          </div>
        </div>
        <p className="prose"><RichText text={city.overview} /></p>
      </div>
      <div className="city-main">
        <div className="city-plan-col">
          <div className="news-filters" role="group" aria-label="Show on the plan">
            {(["landmark", "memorial", "facility", "business", "residence"] as const).map((k) => counts[k] ? (
              <button key={k} type="button" className="legend-toggle" aria-pressed={show[k]} onClick={() => setShow({ ...show, [k]: !show[k] })}>
                {PLACE_CATEGORY[k]} <b>{counts[k]}</b>
              </button>
            ) : null)}
          </div>
          <CityPlan city={city} sel={d.id} place={place} show={show}
            onDistrict={(i) => { setSel(i); setPlace(null); }} onPlace={(i) => { setPlace(i); setSel(city.places[i].district); }} />
          <div className="plan-legend small">
            {GROUP_LABEL.filter(([g]) => city.districts.some((x) => DISTRICT_GROUP[x.kind]?.[0] === g)).map(([g, label, colour]) => (
              <span key={g}><span className="swatch" style={{ background: colour }} />{label}</span>
            ))}
            {city.districts.some((x) => DOUBTFUL.has(x.status)) && <span><span className="swatch hatch" />Declining or abandoned</span>}
          </div>
        </div>
        <aside className="city-panel">
          {selPlace ? <PlacePanel p={selPlace} city={city} onDistrict={(i) => { setPlace(null); setSel(i); }} onClose={() => setPlace(null)} />
            : <DistrictPanel d={d} city={city} onPlace={setPlace} />}
        </aside>
      </div>
      <div className="city-tabs">
        <div className="segmented" role="tablist" aria-label="Town sections">
          {([["districts", `Districts (${city.districts.length})`], ["places", `Places (${city.places.length})`],
            ["streets", `Streets (${city.streets.length})`], ["history", `Local history (${city.history.length})`]] as [Tab, string][]).map(([k, label]) => (
            <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}>{label}</button>
          ))}
        </div>
        {tab === "districts" && (
          <table className="data-table">
            <thead><tr><th>District</th><th>Kind</th><th>Since</th><th>State</th><th className="num">People</th><th>Homes</th></tr></thead>
            <tbody>{city.districts.map((x) => (
              <tr key={x.id} className={x.id === d.id ? "selected" : ""} onClick={() => { setSel(x.id); setPlace(null); }}>
                <td><button type="button" className="link" onClick={() => { setSel(x.id); setPlace(null); }}>{x.name}</button>
                  {x.gloss && <div className="muted small">“{x.gloss}”</div>}</td>
                <td>{DISTRICT_KIND[x.kind] ?? x.kind}</td><td>{x.founded > 0 ? x.founded : "ancient"}</td>
                <td><span className={`status-dot st-${x.status}`} />{DISTRICT_STATUS[x.status] ?? x.status}</td>
                <td className="num">{fmtNum(x.population)}</td><td>{HOUSING[x.housing] ?? x.housing}</td>
              </tr>
            ))}</tbody>
          </table>
        )}
        {tab === "places" && (
          <>
            <div className="news-filters" role="group" aria-label="Kinds of place">
              <button type="button" className="legend-toggle" aria-pressed={cat === "all"} onClick={() => setCat("all")}>All <b>{city.places.length}</b></button>
              {Object.keys(PLACE_CATEGORY).filter((k) => counts[k]).map((k) => (
                <button key={k} type="button" className="legend-toggle" aria-pressed={cat === k} onClick={() => setCat(k)}>{PLACE_CATEGORY[k]} <b>{counts[k]}</b></button>
              ))}
            </div>
            <div className="card-grid">
              {city.places.filter((p) => cat === "all" || p.category === cat).map((p) => (
                <button key={p.id} type="button" className={`family-card place-card ${p.status !== "open" ? "closed" : ""}`} onClick={() => { setPlace(p.id); setSel(p.district); }}>
                  <b>{idx.plain(p.name)}</b>
                  <span className="muted small">{placeKind(p.kind)} · {city.districts[p.district]?.name}</span>
                  <span className="small">{p.status === "open" ? (p.founded > 0 ? `since ${p.founded}` : "since time out of mind") : p.status === "converted" ? `now ${p.converted ?? "converted"}` : `${p.status}${p.closed ? ` ${p.closed}` : ""}`}</span>
                </button>
              ))}
            </div>
          </>
        )}
        {tab === "streets" && (
          city.streets.length ? <ul className="list">{city.streets.map((st) => (
            <li key={st.id}><b>{st.name}</b>{st.gloss && <span className="muted"> “{st.gloss}”</span>}
              <span className="muted small"> · {city.districts[st.district]?.name} · named {st.named > 0 ? st.named : "long ago"}
                {st.namesake.type === "figure" && st.namesake.id !== undefined && <> · after <EntityLink kind="figure" id={st.namesake.id} /></>}
                {st.namesake.type === "event" && st.namesake.id !== undefined && <> · for <EntityLink kind="event" id={st.namesake.id} /></>}
                {st.namesake.type === "settlement" && st.namesake.id !== undefined && <> · towards <EntityLink kind="settlement" id={st.namesake.id} /></>}
                {st.namesake.type === "walls" && <> · on the line of the old walls</>}</span></li>
          ))}</ul> : <p className="muted">Its lanes have no names worth recording.</p>
        )}
        {tab === "history" && (
          <ol className="timeline-list city-history">{city.history.map((h, i) => (
            <li key={i}><span className="muted">{h.year > 0 ? h.year : h.year}</span><span><RichText text={h.text} />
              {h.district !== undefined && h.district >= 0 && h.kind !== "district_founded" && h.kind !== "event" ? null : null}</span></li>
          ))}</ol>
        )}
      </div>
    </div>
  );
}

function CityPlan({ city, sel, place, show, onDistrict, onPlace }: {
  city: City; sel: number; place: number | null; show: Record<string, boolean>;
  onDistrict: (i: number) => void; onPlace: (i: number) => void;
}) {
  const { idx } = useNav();
  const [hover, setHover] = useState<number | null>(null);
  const plan = city.plan;
  const centres = useMemo(() => plan.districts.map((p) => (p.length >= 6 ? centroid(p) : null)), [plan]);
  const unit = plan.km / plan.r;          // km per plan unit
  const bar = (() => {
    const target = unit * 200;
    const nice = [0.05, 0.1, 0.2, 0.25, 0.5, 1, 2, 2.5, 5, 10, 20].find((v) => v >= target * 0.5) ?? 1;
    return { km: nice, len: nice / unit };
  })();
  const wallsDash = city.walls?.status === "demolished" ? "4 14" : city.walls?.status === "fragments" ? "26 18" : undefined;
  return (
    <div className="city-plan">
      <svg viewBox="0 0 1000 1000" role="img" aria-label={`Plan of ${idx.name("settlement", city.settlement)}`}>
        <defs>
          <pattern id="hatch" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <line x1="0" y1="0" x2="0" y2="14" className="hatch-line" />
          </pattern>
        </defs>
        <rect x="0" y="0" width="1000" height="1000" className="plan-country" />
        {plan.sea && <polygon points={ptsAttr(plan.sea)} className="plan-water" />}
        <polygon points={ptsAttr(plan.land)} className="plan-land" />
        {plan.roads.map((r, i) => {
          const x = 500 + 520 * Math.cos(r.angle), y = 500 + 520 * Math.sin(r.angle);
          return <line key={i} x1={500} y1={500} x2={x} y2={y} className={r.rail ? "plan-rail" : "plan-road"} />;
        })}
        {plan.districts.map((poly, i) => poly.length >= 6 && (
          <g key={i} className="plan-district" onClick={() => onDistrict(i)} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
            <polygon points={ptsAttr(poly)} fill={DISTRICT_GROUP[city.districts[i].kind]?.[1] ?? "var(--rule-strong)"}
              className={`plan-fill ${i === sel ? "sel" : ""} ${hover === i ? "hov" : ""}`} />
            {DOUBTFUL.has(city.districts[i].status) && <polygon points={ptsAttr(poly)} fill="url(#hatch)" pointerEvents="none" />}
            <title>{city.districts[i].name}: {DISTRICT_KIND[city.districts[i].kind]} · {DISTRICT_STATUS[city.districts[i].status]}</title>
          </g>
        ))}
        {plan.river && <polyline points={ptsAttr(plan.river.points)} className="plan-river" style={{ strokeWidth: 6 + plan.river.width * 2.2 }} />}
        {plan.walls && <polygon points={ptsAttr(plan.walls)} className="plan-walls" strokeDasharray={wallsDash} />}
        {plan.districts.map((poly, i) => poly.length >= 6 && i === sel && (
          <polygon key={`sel-${i}`} points={ptsAttr(poly)} className="plan-sel" pointerEvents="none" />
        ))}
        {city.places.map((p) => p.xy && show[p.category] && (
          <g key={p.id} className={`plan-marker cat-${p.category} ${p.id === place ? "sel" : ""} ${p.status !== "open" ? "closed" : ""}`}
            transform={`translate(${p.xy[0]},${p.xy[1]})`} onClick={(e) => { e.stopPropagation(); onPlace(p.id); }}>
            <circle r={p.category === "landmark" ? 11 : 8} />
            <circle r={18} className="hit" />
            <title>{idx.plain(p.name)} ({placeKind(p.kind)}{p.status !== "open" ? `, ${p.status}` : ""})</title>
          </g>
        ))}
        {centres.map((c, i) => c && (
          <text key={`l-${i}`} x={c[0]} y={c[1]} className={`plan-label ${i === sel ? "sel" : ""}`} textAnchor="middle" pointerEvents="none">
            {city.districts[i].name}
          </text>
        ))}
        {plan.roads.map((r, i) => {
          const x = 500 + 455 * Math.cos(r.angle), y = 500 + 455 * Math.sin(r.angle);
          return <text key={`rl-${i}`} x={x} y={y} className="plan-road-label" textAnchor="middle" pointerEvents="none">
            {r.rail ? "rail · " : ""}to {idx.name("settlement", r.to)}</text>;
        })}
        <g transform="translate(40, 950)" className="plan-scale">
          <line x1={0} y1={0} x2={bar.len} y2={0} />
          <line x1={0} y1={-8} x2={0} y2={8} /><line x1={bar.len} y1={-8} x2={bar.len} y2={8} />
          <text x={bar.len / 2} y={-14} textAnchor="middle">{bar.km >= 1 ? `${bar.km} km` : `${Math.round(bar.km * 1000)} m`}</text>
        </g>
      </svg>
    </div>
  );
}

function DistrictPanel({ d, city, onPlace }: { d: CityDistrict; city: City; onPlace: (i: number) => void }) {
  const { idx } = useNav();
  const places = city.places.filter((p) => p.district === d.id);
  const streets = city.streets.filter((s) => s.district === d.id);
  const hist = city.history.filter((h) => h.district === d.id);
  const labels = idx.p.society?.demographics.countries[String(idx.settlement(city.settlement).owners.at(-1)?.[0])]?.class_labels
    ?? idx.p.society?.classes.labels;
  const byCat = Object.entries(places.reduce<Record<string, CityPlace[]>>((acc, p) => { (acc[p.category] ||= []).push(p); return acc; }, {}));
  return (
    <div className="district-panel">
      <div className="kind-label"><span className="swatch" style={{ background: DISTRICT_GROUP[d.kind]?.[1] }} />{DISTRICT_KIND[d.kind] ?? d.kind}</div>
      <h3 className="district-name">{d.name}</h3>
      {d.gloss && <div className="muted small">{d.native && d.native !== d.name ? <i>{d.native}</i> : null} “{d.gloss}”</div>}
      <div className="city-sub"><span className={`status-dot st-${d.status}`} />{DISTRICT_STATUS[d.status] ?? d.status}
        <span className="muted">· since {d.founded > 0 ? d.founded : "time out of mind"}</span></div>
      <StatGrid>
        <Stat label="People" icon="users" value={fmtNum(d.population)} />
        <Stat label="Homes" icon="home" value={HOUSING[d.housing] ?? d.housing} sub={d.mixed ? `with ${(HOUSING[d.mixed] ?? d.mixed).toLowerCase()}` : undefined} />
      </StatGrid>
      <div className="wealth-row small"><span>Wealth</span>
        <span className="wealth-bar" aria-label={`wealth ${Math.round(d.wealth * 100)} of 100`}><span style={{ width: `${Math.max(3, d.wealth * 100)}%` }} /></span>
        <span className="muted">{d.wealth >= 0.8 ? "rich" : d.wealth >= 0.55 ? "comfortable" : d.wealth >= 0.3 ? "modest" : "poor"}</span></div>
      <p className="prose"><RichText text={d.text} /></p>
      {d.classes.length > 0 && labels && <Section title="Who lives here"><ClassBar classes={d.classes} labels={labels} /></Section>}
      {(d.residents || []).length > 0 && (
        <Section title="Notable residents">
          <ul className="list">{(d.residents || []).map((pid) => (
            <li key={pid}><EntityLink kind="person" id={pid} /> <span className="muted small">{occupation(idx.person(pid)?.notable || "")}</span></li>
          ))}</ul>
        </Section>
      )}
      {byCat.map(([k, ps]) => (
        <Section key={k} title={PLACE_CATEGORY[k] ?? k}>
          <ul className="list">{ps.map((p) => (
            <li key={p.id}><button type="button" className="link" onClick={() => onPlace(p.id)}>{idx.plain(p.name)}</button>
              <span className="muted small"> {placeKind(p.kind).toLowerCase()}{p.status !== "open" ? ` · ${p.status === "converted" ? `now ${p.converted ?? "converted"}` : p.status}` : ""}</span></li>
          ))}</ul>
        </Section>
      ))}
      {streets.length > 0 && <Section title="Streets"><div className="reasons">{streets.map((s) => <span key={s.id} className="reason">{s.name}</span>)}</div></Section>}
      {hist.length > 0 && (
        <Section title="Here in the past">
          <ol className="timeline-list">{hist.map((h, i) => <li key={i}><span className="muted">{h.year}</span><RichText text={h.text} /></li>)}</ol>
        </Section>
      )}
    </div>
  );
}

function PlacePanel({ p, city, onDistrict, onClose }: { p: CityPlace; city: City; onDistrict: (i: number) => void; onClose: () => void }) {
  return (
    <div className="district-panel">
      <button type="button" className="text-btn" onClick={onClose}><Icon name="back" size={14} />{city.districts[p.district]?.name}</button>
      <div className="kind-label">{placeKind(p.kind)} · {PLACE_CATEGORY[p.category]}</div>
      <h3 className="district-name"><RichText text={p.name} /></h3>
      {p.gloss && <div className="muted small">“{p.gloss}”</div>}
      <div className="city-sub">
        <Chip>{p.status === "open" ? "Open" : p.status === "converted" ? `Now ${p.converted ?? "converted"}` : p.status[0].toUpperCase() + p.status.slice(1)}</Chip>
        <span className="muted">since {p.founded > 0 ? p.founded : "time out of mind"}{p.closed ? ` · until ${p.closed}` : ""}</span>
      </div>
      <p className="prose"><RichText text={p.text} /></p>
      <ul className="list small">
        <li>In <button type="button" className="link" onClick={() => onDistrict(p.district)}>{city.districts[p.district]?.name}</button></li>
        {p.person !== undefined && p.person >= 0 && <li>Run by <EntityLink kind="person" id={p.person} /></li>}
        {p.family !== undefined && p.family >= 0 && <li>Seat of <EntityLink kind="family" id={p.family} /></li>}
        {p.figure !== undefined && p.figure >= 0 && <li>Linked to <EntityLink kind="figure" id={p.figure} /></li>}
        {p.event !== undefined && p.event >= 0 && <li>Remembers <EntityLink kind="event" id={p.event} /></li>}
        {p.cause?.event !== undefined && p.cause.event >= 0 && <li>Founded after <EntityLink kind="event" id={p.cause.event} /></li>}
      </ul>
    </div>
  );
}
