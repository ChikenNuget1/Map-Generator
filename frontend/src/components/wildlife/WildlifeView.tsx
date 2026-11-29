// The Wildlife tab: choose the bestiary (animals) or the botanical atlas (plants and fungi),
// browse and filter its entries, and open any entry as a full page.
import { useMemo, useState } from "react";
import type { Species } from "../../types";
import { EntityLink, useNav } from "../common";
import Icon from "../icons";
import SpeciesEntry from "./SpeciesEntry";
import { CLASS_LABEL, HABITAT, SCALE, STATUS, classIcon, isFauna } from "./labels";

export type Book = "fauna" | "flora";
export interface WildlifeFocus { book: Book | null; species: number | null }

const BOOK_LABEL: Record<Book, string> = { fauna: "Bestiary", flora: "Botanical atlas" };
const STATUS_FILTERS: [string, string, (s: Species) => boolean][] = [
  ["all", "Every status", () => true],
  ["threatened", "Threatened (VU, EN, CR)", (s) => ["VU", "EN", "CR"].includes(s.status)],
  ["extinct", "Extinct", (s) => s.status === "EX"],
  ["tame", "Domestic and cultivated", (s) => ["DOM", "CULT", "INTR", "FER"].includes(s.status)],
  ["safe", "Least concern", (s) => s.status === "LC"],
  ["mythic", "Mythic and magical", (s) => s.kind === "magic"],
];
const SEVERITY: Record<string, number> = { EX: 0, CR: 1, EN: 2, VU: 3, NT: 4, LC: 5, UNC: 6, FER: 7, INTR: 8, DOM: 9, CULT: 9 };

export default function WildlifeView({ focus, setFocus, theme }: { focus: WildlifeFocus; setFocus: (f: WildlifeFocus) => void; theme: string }) {
  const { idx } = useNav();
  const W = idx.p.wildlife;
  if (!W) {
    return (
      <div className="wildlife-view">
        <div className="econ-empty">
          <Icon name="paw" size={40} />
          <h2>No wildlife recorded yet</h2>
          <p className="muted">This world was generated before the wildlife generator existed. Use <b>Regenerate → New wildlife</b> to populate it.</p>
        </div>
      </div>
    );
  }
  if (focus.species !== null && W.species[focus.species]) {
    const sp = W.species[focus.species];
    const book: Book = isFauna(sp) ? "fauna" : "flora";
    return (
      <div className="wildlife-view">
        <div className="wl-inner">
          <SpeciesEntry key={sp.id} sp={sp} theme={theme} bookLabel={BOOK_LABEL[book]} onBack={() => setFocus({ book, species: null })} />
        </div>
      </div>
    );
  }
  if (!focus.book) return <Landing onOpen={(book) => setFocus({ book, species: null })} />;
  return <Index book={focus.book} onBook={(book) => setFocus({ book, species: null })} onOpen={(id) => setFocus({ book: focus.book, species: id })} />;
}

function Landing({ onOpen }: { onOpen: (b: Book) => void }) {
  const { idx } = useNav();
  const W = idx.p.wildlife!;
  const fauna = W.species.filter(isFauna), flora = W.species.filter((s) => !isFauna(s));
  const stats = (list: Species[]) => ({
    total: list.length, threatened: list.filter((s) => ["VU", "EN", "CR"].includes(s.status)).length,
    extinct: list.filter((s) => s.status === "EX").length, tame: list.filter((s) => s.domestication).length,
    mythic: list.filter((s) => s.kind === "magic").length,
  });
  const f = stats(fauna), p = stats(flora);
  const card = (book: Book, s: ReturnType<typeof stats>, icon: string, blurb: string) => (
    <button type="button" className={`book-card book-${book}`} onClick={() => onOpen(book)}>
      <div className="book-spine" aria-hidden="true"><Icon name={icon} size={46} /></div>
      <div className="book-body">
        <div className="entity-kind">{book === "fauna" ? "Animals" : "Plants and fungi"}</div>
        <h3>{BOOK_LABEL[book]}</h3>
        <p className="muted">{blurb}</p>
        <div className="book-stats">
          <span><b>{s.total}</b> entries</span>
          {s.threatened > 0 && <span><b>{s.threatened}</b> threatened</span>}
          {s.extinct > 0 && <span><b>{s.extinct}</b> extinct</span>}
          {s.tame > 0 && <span><b>{s.tame}</b> {book === "fauna" ? "domestic" : "crops"}</span>}
          {s.mythic > 0 && <span><b>{s.mythic}</b> mythic</span>}
        </div>
        <span className="book-open">Open the {BOOK_LABEL[book].toLowerCase()} <Icon name="forward" size={14} /></span>
      </div>
    </button>
  );
  return (
    <div className="wildlife-view">
      <div className="wl-inner">
        <header className="econ-header">
          <div className="entity-kind"><Icon name="paw" size={14} />Wildlife</div>
          <h2 className="entity-title">The living world of {idx.p.name}</h2>
          <p className="entity-subtitle">Every creature and plant here belongs to the land's climate and to its peoples' history: hunted, tamed, worshipped or lost.</p>
        </header>
        <div className="book-cards">
          {card("fauna", f, "paw", "Beasts, birds, fish and crawling things: where they roam, what they eat, what people make of them and how they have fared.")}
          {card("flora", p, "leaf", "Trees, flowers, crops and fungi: how they grow, what they are good for, and which ones have been cut away.")}
        </div>
      </div>
    </div>
  );
}

function Index({ book, onBook, onOpen }: { book: Book; onBook: (b: Book) => void; onOpen: (id: number) => void }) {
  const { idx } = useNav();
  const W = idx.p.wildlife!;
  const all = useMemo(() => W.species.filter((s) => (book === "fauna") === isFauna(s)), [W, book]);
  const [q, setQ] = useState("");
  const [group, setGroup] = useState("all");
  const [habitat, setHabitat] = useState("all");
  const [status, setStatus] = useState("all");
  const [land, setLand] = useState("all");
  const [sort, setSort] = useState<"name" | "status" | "group">("group");
  const groups = useMemo(() => [...new Set(all.map((s) => s.cls))].sort((a, b) => (CLASS_LABEL[a] ?? a).localeCompare(CLASS_LABEL[b] ?? b)), [all]);
  const habitats = useMemo(() => [...new Set(all.flatMap((s) => s.habitats))].sort(), [all]);
  const lands = useMemo(() => [...new Set(all.map((s) => s.landmass).filter((l) => l >= 0))], [all]);
  const needle = q.trim().toLowerCase();
  const filter = STATUS_FILTERS.find((f) => f[0] === status)![2];
  const shown = all.filter((s) => (group === "all" || s.cls === group) && (habitat === "all" || s.habitats.includes(habitat))
    && filter(s) && (land === "all" || String(s.landmass) === land)
    && (!needle || s.name.toLowerCase().includes(needle) || s.scientific.toLowerCase().includes(needle) || s.kin.toLowerCase().includes(needle)
      || (s.likeness || "").toLowerCase().includes(needle) || s.native.some(([, w]) => w.toLowerCase().includes(needle))))
    .sort((a, b) => sort === "name" ? a.name.localeCompare(b.name) : sort === "status" ? (SEVERITY[a.status] - SEVERITY[b.status]) || a.name.localeCompare(b.name)
      : (CLASS_LABEL[a.cls] ?? a.cls).localeCompare(CLASS_LABEL[b.cls] ?? b.cls) || a.kin.localeCompare(b.kin) || a.name.localeCompare(b.name));
  return (
    <div className="wildlife-view">
      <div className="wl-inner">
        <div className="wl-indexhead">
          <div>
            <div className="entity-kind"><Icon name={book === "fauna" ? "paw" : "leaf"} size={14} />Wildlife</div>
            <h2 className="entity-title">{BOOK_LABEL[book]}</h2>
          </div>
          <div className="segmented" role="tablist" aria-label="Book">
            {(["fauna", "flora"] as Book[]).map((b) => (
              <button key={b} role="tab" aria-selected={book === b} aria-pressed={book === b} onClick={() => onBook(b)}>
                <Icon name={b === "fauna" ? "paw" : "leaf"} size={15} />{BOOK_LABEL[b]}
              </button>
            ))}
          </div>
        </div>
        <div className="wl-filters" role="search">
          <label className="wl-search"><Icon name="search" size={15} />
            <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={book === "fauna" ? "Search by name or kind, e.g. wolf…" : "Search by name or kind, e.g. oak…"} aria-label="Search entries" />
          </label>
          <select value={group} onChange={(e) => setGroup(e.target.value)} aria-label="Group">
            <option value="all">All groups</option>
            {groups.map((g) => <option key={g} value={g}>{CLASS_LABEL[g] ?? g}</option>)}
          </select>
          <select value={habitat} onChange={(e) => setHabitat(e.target.value)} aria-label="Habitat">
            <option value="all">All habitats</option>
            {habitats.map((h) => <option key={h} value={h}>{HABITAT[h] ?? h}</option>)}
          </select>
          <select value={land} onChange={(e) => setLand(e.target.value)} aria-label="Native to">
            <option value="all">Every land and sea</option>
            {lands.map((l) => <option key={l} value={String(l)}>{idx.name("feature", l)}</option>)}
          </select>
          <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status">
            {STATUS_FILTERS.filter(([k]) => k !== "mythic" || all.some((s) => s.kind === "magic")).map(([k, label]) => <option key={k} value={k}>{label}</option>)}
          </select>
          <select value={sort} onChange={(e) => setSort(e.target.value as typeof sort)} aria-label="Sort">
            <option value="group">Sort by group</option><option value="name">Sort by name</option><option value="status">Most threatened first</option>
          </select>
        </div>
        <p className="muted small" aria-live="polite">{shown.length} of {all.length} entries</p>
        <div className="species-grid">
          {shown.map((s) => {
            const st = STATUS[s.status] ?? STATUS.LC;
            return (
              <button key={s.id} type="button" className="species-card" onClick={() => onOpen(s.id)}>
                <span className={`card-icon tone-${st.tone}`} aria-hidden="true"><Icon name={classIcon(s)} size={22} /></span>
                <span className="card-text">
                  <span className="card-name">{s.name}</span>
                  <i className="card-sci">{s.scientific}</i>
                  <span className="card-meta">{s.likeness ? s.likeness.charAt(0).toUpperCase() + s.likeness.slice(1) : s.kin} · {s.habitats.slice(0, 2).map((h) => HABITAT[h] ?? h).join(", ")}</span>
                </span>
                <span className={`status-chip tone-${st.tone}`} title={st.label}>{SCALE.includes(s.status) ? s.status : st.label}</span>
              </button>
            );
          })}
          {shown.length === 0 && <p className="muted">No entries match. Try clearing a filter.</p>}
        </div>
      </div>
    </div>
  );
}

/** National animal and plant of a country, for its profile. */
export function NationalSymbols({ cid }: { cid: number }) {
  const { idx } = useNav();
  const entry = idx.p.wildlife?.national[String(cid)];
  if (!entry) return null;
  return (
    <>
      {entry.animal !== undefined && <>National animal: <EntityLink kind="species" id={entry.animal} /></>}
      {entry.animal !== undefined && entry.plant !== undefined && " · "}
      {entry.plant !== undefined && <>National plant: <EntityLink kind="species" id={entry.plant} /></>}
    </>
  );
}
