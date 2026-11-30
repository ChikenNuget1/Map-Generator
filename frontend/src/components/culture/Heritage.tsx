// A people's living culture: traditions in ten categories (their own and those they took up from others, with how and when),
// rivalries, and the map of who influenced whom. Loaded on demand per people.
import { useEffect, useState } from "react";
import { api } from "../../api";
import type { HeritageData, HeritageElement } from "../../types";
import { Chip, EntityLink, RichText, Section, useNav } from "../common";

const cache = new Map<string, HeritageData>();

export function useHeritage(cid: number): { h: HeritageData | null; error: string } {
  const { worldId } = useNav();
  const key = `${worldId}:${cid}`;
  const [h, setH] = useState<HeritageData | null>(cache.get(key) ?? null);
  const [error, setError] = useState("");
  useEffect(() => {
    if (cache.has(key)) { setH(cache.get(key)!); return; }
    let live = true;
    setH(null); setError("");
    api.heritage(worldId, cid).then((d) => { cache.set(key, d); if (live) setH(d); }).catch((e) => live && setError(String(e.message || e)));
    return () => { live = false; };
  }, [key, worldId, cid]);
  return { h, error };
}
export const clearHeritageCache = () => cache.clear();

export const CATEGORY: Record<string, string> = {
  cuisine: "Cuisine", clothing: "Clothing", music: "Music", literature: "Literature", sports: "Sports", festivals: "Festivals",
  customs: "Customs", architecture: "Architecture", folklore: "Folklore", arts: "Arts",
};
const KIND: Record<string, string> = {
  dish: "Dish", drink: "Drink", spice: "Seasoning", garment: "Garment", ornament: "Ornament", rank_dress: "Dress of rank", fashion: "Fashion",
  instrument: "Instrument", genre: "Genre", lament: "Laments", work: "Famous work", epic: "Epic", myth: "Myth", verse: "Verse form",
  prose: "Prose", sport: "Sport", seasonal: "Seasonal festival", religious: "Religious festival", commemoration: "Commemoration",
  greeting: "Greeting", hospitality: "Hospitality", marriage: "Marriage", funeral: "Funerals", coming_of_age: "Coming of age",
  tradition: "Custom", style: "Style", technique: "Technique", landmark_style: "Style", era_style: "Modern building", legend: "Legend",
  folk_hero: "Folk hero", trickster: "Trickster tales", monster: "Monster", superstition: "Superstition", painting: "Painting",
  sculpture: "Sculpture", craft: "Craft", motif: "Motif", era_art: "Modern art",
};
const VIA: Record<string, string> = {
  trade: "trade", rule: "rule", migration: "migrants", neighbours: "neighbours", colony: "colonists", marriage: "royal marriage",
  faith: "faith", war: "war", fusion: "a new people", origin: "own",
};

function ElementCard({ e, cid }: { e: HeritageElement; cid: number }) {
  const foreign = e.culture !== cid;
  const title = e.name || KIND[e.kind] || e.kind;
  return (
    <article className={`heritage-card ${foreign ? "foreign" : ""} ${e.status !== "living" ? `st-${e.status}` : ""}`}>
      <div className="heritage-meta small">
        <span className="kind">{KIND[e.kind] ?? e.kind}</span>
        {foreign ? <span className="origin">from the <EntityLink kind="culture" id={e.culture} /> · via {VIA[e.acquired?.via ?? ""] ?? e.acquired?.via}</span>
          : e.fusion ? <span className="origin">born of two peoples</span> : null}
        <span className="muted">{e.born > 0 ? `since ${foreign && e.acquired ? e.acquired.year : e.born}` : "since time out of mind"}</span>
        {e.status === "faded" && <Chip>faded {e.faded ? `c. ${e.faded}` : ""}</Chip>}
        {e.status === "revived" && <Chip>revived {e.revived ?? ""}</Chip>}
      </div>
      {e.name ? (
        <>
          <h4 className="heritage-name"><RichText text={title} />
            {e.gloss && <span className="muted small"> “{e.gloss}”{foreign && e.origin_name && e.origin_name !== e.name
              ? <> · {e.loan ? "borrowed from" : "a translation of"} <i>{e.origin_name}</i></> : null}</span>}
          </h4>
          <p className="heritage-text"><RichText text={e.text} /></p>
        </>
      ) : <p className="heritage-name plain"><RichText text={e.text} /></p>}
      {foreign && e.acquired?.text && <p className="muted small"><RichText text={e.acquired.text} /></p>}
      {!foreign && e.spread && e.spread.length > 0 && (
        <p className="muted small">Taken up by {e.spread.slice(0, 5).map(([c, y], i) => <span key={i}>{i ? ", " : ""}the <EntityLink kind="culture" id={c} /> ({y})</span>)}
          {e.spread.length > 5 ? ` and ${e.spread.length - 5} more` : ""}.</p>
      )}
    </article>
  );
}

export function HeritageCategories({ cid, cats }: { cid: number; cats: string[] }) {
  const { h, error } = useHeritage(cid);
  if (error) return <p className="error">{error}</p>;
  if (!h) return <p className="muted" style={{ marginTop: 12 }}>Gathering their ways…</p>;
  return (
    <>
      {cats.map((cat) => {
        const els = h.elements.filter((e) => e.category === cat);
        if (!els.length) return null;
        const own = els.filter((e) => e.culture === cid).length;
        return (
          <Section key={cat} title={CATEGORY[cat]} right={<span className="muted small">{own} their own · {els.length - own} borrowed</span>}>
            <div className="heritage-grid">{els.map((e) => <ElementCard key={e.id} e={e} cid={cid} />)}</div>
          </Section>
        );
      })}
      {cats.includes("sports") && h.rivalries.length > 0 && (
        <Section title="Rivalries">
          <ul className="list">{h.rivalries.map((rv, i) => (
            <li key={i}>{rv.kind === "towns" ? <><EntityLink kind="settlement" id={rv.a} /> v <EntityLink kind="settlement" id={rv.b} /></>
              : <><EntityLink kind="country" id={rv.a} /> v <EntityLink kind="country" id={rv.b} /></>}
              <span className="muted small"> · {rv.sport_name ? <RichText text={rv.sport_name} /> : "their game"} · since {rv.since}
                {rv.event >= 0 && <> · fuelled by <EntityLink kind="event" id={rv.event} /></>}
                {rv.reason === "neighbours" ? " · neighbouring towns" : rv.reason === "old_war" ? " · an old war between them" : ""}</span></li>
          ))}</ul>
        </Section>
      )}
    </>
  );
}

export function HeritagePortrait({ cid }: { cid: number }) {
  const { h } = useHeritage(cid);
  if (!h?.portrait) return null;
  return <p className="prose"><RichText text={h.portrait} /></p>;
}

export function Influences({ cid }: { cid: number }) {
  const { idx } = useNav();
  const { h, error } = useHeritage(cid);
  if (error) return <p className="error">{error}</p>;
  if (!h) return <p className="muted" style={{ marginTop: 12 }}>Tracing their ties…</p>;
  const c = idx.culture(cid);
  const max = Math.max(1, ...h.influences.map((x) => Math.max(x.received, x.given)));
  const timeline = h.elements.filter((e) => e.culture !== cid && e.acquired).sort((a, b) => a.acquired!.year - b.acquired!.year);
  return (
    <>
      <p className="lead" style={{ marginTop: 12 }}><RichText text={h.influence_text} /></p>
      {c && c.secondary !== undefined && c.secondary >= 0 && (
        <div className="callout"><b>A people born of contact.</b> The <EntityLink kind="culture" id={cid} /> formed from the <EntityLink kind="culture" id={c.parent ?? -1} /> and
          the <EntityLink kind="culture" id={c.secondary} />{c.origin_event !== undefined && c.origin_event >= 0 && <> (<EntityLink kind="event" id={c.origin_event} />)</>}.</div>
      )}
      <Section title="Ties with other peoples" right={<span className="legend-inline small"><span><span className="swatch" style={{ background: "var(--series-1)" }} />Learned from</span><span><span className="swatch" style={{ background: "var(--series-2)" }} />Taught</span></span>}>
        {h.influences.length ? (
          <div className="influence-list">{h.influences.map((x) => (
            <div key={x.culture} className="influence-row">
              <div><EntityLink kind="culture" id={x.culture} />
                <div className="muted small">{Object.entries(x.vias).sort((a, b) => b[1] - a[1]).map(([v, n]) => `${VIA[v] ?? v} ${n}`).join(" · ")}{x.first ? ` · since ${x.first}` : ""}</div></div>
              <div className="influence-bars" aria-label={`learned ${x.received}, taught ${x.given}`}>
                <span className="bar recv" style={{ width: `${(x.received / max) * 100}%` }} title={`Learned ${x.received}`} />
                <span className="bar gave" style={{ width: `${(x.given / max) * 100}%` }} title={`Taught ${x.given}`} />
              </div>
              <div className="num small">{x.received} / {x.given}</div>
            </div>
          ))}</div>
        ) : <p className="muted">No other people has left its mark on them, nor they on others.</p>}
      </Section>
      {timeline.length > 0 && (
        <Section title="What they took up, and when">
          <ol className="timeline-list">{timeline.map((e) => (
            <li key={e.id}><span className="muted">{e.acquired!.year}</span>
              <span><b><RichText text={e.name || KIND[e.kind]} /></b> <span className="muted small">({CATEGORY[e.category].toLowerCase()})</span> from the <EntityLink kind="culture" id={e.culture} />
                <span className="muted small"> · via {VIA[e.acquired!.via] ?? e.acquired!.via}{e.acquired!.event >= 0 && <> · <EntityLink kind="event" id={e.acquired!.event} /></>}</span></span></li>
          ))}</ol>
        </Section>
      )}
    </>
  );
}

/** World-wide influence matrix: how many traditions each people took from each other. */
export function InfluenceMatrix() {
  const { idx } = useNav();
  const hs = idx.p.heritage;
  if (!hs) return <p className="muted">No traditions recorded.</p>;
  const cultures = idx.p.entities.cultures.filter((c) => hs.summary[String(c.id)]);
  const cell = new Map(hs.edges.map(([a, b, n]) => [`${a}:${b}`, n]));
  const max = Math.max(1, ...hs.edges.map((e) => e[2]));
  return (
    <div className="matrix-wrap" tabIndex={0} aria-label="Traditions taken up, by people">
      <table className="matrix">
        <thead><tr><th className="corner small">took up from →</th>{cultures.map((c) => <th key={c.id} className="col"><span>{c.name}</span></th>)}</tr></thead>
        <tbody>{cultures.map((r) => (
          <tr key={r.id}><th><EntityLink kind="culture" id={r.id} />{r.secondary !== undefined && r.secondary >= 0 && <span className="muted small"> · fusion</span>}</th>
            {cultures.map((c) => {
              const n = cell.get(`${c.id}:${r.id}`) ?? 0;
              return <td key={c.id} title={`${r.name} took ${n} from ${c.name}`} style={n ? { background: `color-mix(in srgb, var(--series-1) ${Math.round(15 + 70 * n / max)}%, transparent)` } : undefined}>
                {r.id === c.id ? "·" : n || ""}</td>;
            })}</tr>
        ))}</tbody>
      </table>
    </div>
  );
}
