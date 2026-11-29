// A nation's current affairs: announcements, local and foreign news, economic reports, culture,
// rumours and unverified reports, with a worldbuilder's note on what is really true.
import { Fragment, useMemo, useState } from "react";
import type { NewsItem } from "../../types";
import { EntityLink, RichText } from "../common";
import Icon from "../icons";

export const NEWS_CATEGORY: Record<string, { label: string; icon: string }> = {
  official: { label: "Official", icon: "crown" }, local: { label: "Local", icon: "home" },
  international: { label: "International", icon: "globe" }, economic: { label: "Economy", icon: "coins" },
  cultural: { label: "Culture", icon: "sparkles" }, rumour: { label: "Rumour", icon: "users" },
  unverified: { label: "Unverified", icon: "alert" },
};
const ORDER = ["official", "local", "international", "economic", "cultural", "rumour", "unverified"];
const TRUTH: Record<string, string> = { true: "True", false: "False", exaggerated: "Exaggerated", unknown: "Unknown" };

/** Text with entity tokens and *italic* native words. */
export function NewsText({ text }: { text: string }) {
  const parts = text.split(/(\*[^*]+\*)/g);
  return <>{parts.map((p, i) => p.startsWith("*") && p.endsWith("*") && p.length > 2
    ? <i key={i}>{p.slice(1, -1)}</i> : <Fragment key={i}><RichText text={p} /></Fragment>)}</>;
}

export function when(days: number): string {
  if (days < 0) return days === -1 ? "tomorrow" : days > -7 ? `in ${-days} days` : days > -14 ? "next week" : `in ${Math.round(-days / 7)} weeks`;
  if (days === 0) return "today";
  if (days === 1) return "yesterday";
  if (days < 7) return `${days} days ago`;
  if (days < 14) return "last week";
  return `${Math.round(days / 7)} weeks ago`;
}

export function NewsCard({ it, showCountry }: { it: NewsItem; showCountry?: boolean }) {
  const cat = NEWS_CATEGORY[it.category];
  const doubtful = it.category === "rumour" || it.category === "unverified";
  return (
    <article className={`news-card cat-${it.category} imp-${it.importance}`}>
      <div className="news-meta">
        <span className={`news-badge cat-${it.category}`}><Icon name={cat.icon} size={12} />{cat.label}</span>
        {showCountry && <EntityLink kind="country" id={it.country} />}
        <span className="muted">{when(it.days)}</span>
      </div>
      <h4 className="news-headline"><NewsText text={it.headline} /></h4>
      <p className="news-body"><NewsText text={it.body} /></p>
      <div className="news-source muted small">{doubtful ? "Heard from " : "Source: "}<NewsText text={it.source} /></div>
      {doubtful && it.truth && (
        <details className="news-truth">
          <summary>Worldbuilder's note</summary>
          <div><span className={`truth-badge truth-${it.truth}`}>{TRUTH[it.truth]}</span> <NewsText text={it.note || ""} /></div>
        </details>
      )}
    </article>
  );
}

export default function NewsFeed({ items, showCountry }: { items: NewsItem[]; showCountry?: boolean }) {
  const [cat, setCat] = useState("all");
  const counts = useMemo(() => {
    const c: Record<string, number> = {};
    for (const it of items) c[it.category] = (c[it.category] || 0) + 1;
    return c;
  }, [items]);
  const shown = items.filter((it) => cat === "all" || it.category === cat);
  const recent = shown.filter((it) => it.days >= 0).sort((a, b) => a.days - b.days || b.importance - a.importance);
  const coming = shown.filter((it) => it.days < 0).sort((a, b) => b.days - a.days);
  if (!items.length) return <p className="muted">No news has reached the atlas.</p>;
  return (
    <div className="news-feed">
      <div className="news-filters" role="group" aria-label="Kinds of news">
        <button type="button" className="legend-toggle" aria-pressed={cat === "all"} onClick={() => setCat("all")}>All <b>{items.length}</b></button>
        {ORDER.filter((k) => counts[k]).map((k) => (
          <button key={k} type="button" className="legend-toggle" aria-pressed={cat === k} onClick={() => setCat(k)}>
            {NEWS_CATEGORY[k].label} <b>{counts[k]}</b>
          </button>
        ))}
      </div>
      {recent.map((it) => <NewsCard key={it.id} it={it} showCountry={showCountry} />)}
      {coming.length > 0 && (
        <>
          <h4 className="news-group">Coming up</h4>
          {coming.map((it) => <NewsCard key={it.id} it={it} showCountry={showCountry} />)}
        </>
      )}
      {!recent.length && !coming.length && <p className="muted small">Nothing of this kind.</p>}
    </div>
  );
}
