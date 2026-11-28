import { useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { BaseMode, Overlays } from "../map/render";
import MapView from "../map/MapView";
import type { Meta, Selection, WorldPayload } from "../types";
import { STANCE_COLOURS, WorldIndex } from "../world";
import { NavContext } from "./common";
import CountryProfile from "./profiles/CountryProfile";
import EventProfile from "./profiles/EventProfile";
import { CultureProfile, DynastyProfile, FeatureProfile, FigureProfile, ReligionProfile } from "./profiles/OtherProfiles";
import SettlementProfile from "./profiles/SettlementProfile";
import WorldOverview from "./profiles/WorldOverview";
import Timeline from "./Timeline";

const MODES: [BaseMode, string][] = [
  ["political", "Political"], ["physical", "Physical"], ["culture", "Cultures"], ["religion", "Religions"],
  ["elevation", "Elevation"], ["temperature", "Temperature"], ["precipitation", "Rainfall"],
];
const OVERLAYS: [keyof Overlays, string][] = [
  ["borders", "Borders"], ["rivers", "Rivers"], ["roads", "Roads"], ["seaLanes", "Sea lanes"], ["tradeRoutes", "Trade routes"],
  ["settlements", "Settlements"], ["ruins", "Ruins"], ["resources", "Resources"], ["labels", "Labels"],
];

interface Props { worldId: string; meta: Meta; onExit: () => void }

export default function Atlas({ worldId, meta, onExit }: Props) {
  const [payload, setPayload] = useState<WorldPayload | null>(null);
  const [error, setError] = useState("");
  const [selection, setSelection] = useState<Selection>({ kind: "world", id: 0 });
  const [history, setHistory] = useState<Selection[]>([]);
  const [mode, setMode] = useState<BaseMode>("political");
  const [overlays, setOverlays] = useState<Overlays>({ borders: true, rivers: true, roads: true, seaLanes: false,
    tradeRoutes: false, settlements: true, labels: true, resources: false, ruins: true });
  const [year, setYearState] = useState(0);
  const [focus, setFocus] = useState<{ x: number; y: number; zoom?: number; nonce: number } | null>(null);
  const [showRelations, setShowRelations] = useState(false);
  const [busy, setBusy] = useState("");

  const load = useCallback(async (keepYear = false) => {
    try {
      const p = await api.load(worldId);
      setPayload(p);
      if (!keepYear) setYearState(p.presentYear);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [worldId]);

  useEffect(() => { load(); }, [load]);

  const idx = useMemo(() => (payload ? new WorldIndex(payload) : null), [payload]);

  const select = useCallback((s: Selection) => {
    setSelection((cur) => {
      if (cur.kind !== s.kind || cur.id !== s.id) setHistory((h) => [...h.slice(-50), cur]);
      return s;
    });
    if (!idx) return;
    let target: [number, number] | null = null;
    let zoom: number | undefined;
    if (s.kind === "settlement") { const st = idx.settlement(s.id); target = [st.x, st.y]; zoom = 3; }
    else if (s.kind === "country") { const cell = idx.countryLabelCell.get(s.id) ?? idx.cellOfSettlement.get(idx.country(s.id).capitals.slice(-1)[0][0]); if (cell !== undefined) target = idx.point(cell); }
    else if (s.kind === "feature") { target = idx.point(idx.feature(s.id).label_cell); }
    else if (s.kind === "event") { const ev = idx.event(s.id); if (ev.location?.kind === "settlement") { const st = idx.settlement(ev.location.id); target = [st.x, st.y]; zoom = 2; } }
    if (target) setFocus({ x: target[0], y: target[1], zoom, nonce: Date.now() });
  }, [idx]);

  const back = () => {
    setHistory((h) => {
      if (!h.length) return h;
      setSelection(h[h.length - 1]);
      return h.slice(0, -1);
    });
  };

  const relationTint = useMemo(() => {
    if (!showRelations || !idx || selection.kind !== "country") return null;
    const m = new Map<number, string>();
    for (const r of idx.p.relations) {
      if (r.a === selection.id) m.set(r.b, STANCE_COLOURS[r.stance]);
      if (r.b === selection.id) m.set(r.a, STANCE_COLOURS[r.stance]);
    }
    return m;
  }, [showRelations, idx, selection]);

  const regenerate = async (stage: string) => {
    if (!confirm(`${meta.regenerable[stage]}?\n\nRenames and notes are kept; cached AI text is cleared.`)) return;
    setBusy(`Regenerating ${stage}…`);
    try {
      await api.regenerate(worldId, stage);
      setSelection({ kind: "world", id: 0 });
      setHistory([]);
      await load();
    } finally {
      setBusy("");
    }
  };

  if (error) return <div className="center-message error">{error} <button onClick={onExit}>Back</button></div>;
  if (!payload || !idx) return <div className="center-message">Opening the atlas…</div>;

  const nav = { idx, select, setYear: (y: number) => setYearState(Math.max(1, Math.min(payload.presentYear, y))),
    worldId, llm: meta.llm.available, refresh: () => load(true) };

  return (
    <NavContext.Provider value={nav}>
      <div className="atlas">
        <header className="topbar">
          <button className="ghost" onClick={onExit} title="All worlds">☰</button>
          <div className="world-name" onClick={() => select({ kind: "world", id: 0 })}>{payload.name}</div>
          <span className="muted small">{payload.setting.label} · {payload.world.era}</span>
          <Search />
          <div className="spacer" />
          {busy && <span className="muted small">{busy}</span>}
          <select value="" onChange={(e) => e.target.value && regenerate(e.target.value)} title="Regenerate part of the world">
            <option value="">Regenerate…</option>
            {Object.entries(meta.regenerable).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </header>
        <div className="main">
          <aside className="layers">
            <h4>Map</h4>
            {MODES.map(([k, label]) => (
              <label key={k} className="radio"><input type="radio" checked={mode === k} onChange={() => setMode(k)} /> {label}</label>
            ))}
            <h4>Layers</h4>
            {OVERLAYS.map(([k, label]) => (
              <label key={k} className="check"><input type="checkbox" checked={overlays[k]} onChange={(e) => setOverlays({ ...overlays, [k]: e.target.checked })} /> {label}</label>
            ))}
            <label className="check" title="Tint countries by their relations with the selected country">
              <input type="checkbox" checked={showRelations} onChange={(e) => setShowRelations(e.target.checked)} /> Relations
            </label>
            {showRelations && (
              <div className="legend">{Object.entries(STANCE_COLOURS).map(([k, c]) => <div key={k}><i style={{ background: c }} />{k}</div>)}</div>
            )}
          </aside>
          <div className="map-column">
            {year < payload.presentYear && (
              <div className="history-banner">
                Viewing the world in <b>{year} {payload.calendar}</b> — borders are reconstructed from who held each settlement.
                <button onClick={() => setYearState(payload.presentYear)}>Return to present</button>
              </div>
            )}
            <MapView idx={idx} mode={mode} overlays={overlays} year={year} selection={selection} onSelect={select}
              focus={focus} relationTint={relationTint} highlightRoute={-1} />
            <Timeline year={year} selection={selection} />
          </div>
          <aside className="inspector">
            <div className="inspector-nav">
              <button className="ghost" disabled={!history.length} onClick={back}>← Back</button>
              <button className="ghost" onClick={() => select({ kind: "world", id: 0 })}>World</button>
            </div>
            <div className="inspector-body" key={`${selection.kind}:${selection.id}`}>
              <Inspector selection={selection} />
            </div>
          </aside>
        </div>
      </div>
    </NavContext.Provider>
  );
}

function Inspector({ selection: s }: { selection: Selection }) {
  const nav = useNavSafe();
  if (!nav) return null;
  const { idx } = nav;
  switch (s.kind) {
    case "country": return <CountryProfile c={idx.country(s.id)} />;
    case "settlement": return <SettlementProfile s={idx.settlement(s.id)} />;
    case "event": return <EventProfile e={idx.event(s.id)} />;
    case "figure": return <FigureProfile f={idx.figure(s.id)} />;
    case "culture": return <CultureProfile c={idx.culture(s.id)} />;
    case "religion": return <ReligionProfile r={idx.religion(s.id)} />;
    case "feature": return <FeatureProfile f={idx.feature(s.id)} />;
    case "dynasty": return <DynastyProfile d={idx.dynasty(s.id)} />;
    case "landmark": return <SettlementProfile s={idx.settlement(idx.landmark(s.id).settlement)} />;
    default: return <WorldOverview />;
  }
}

function useNavSafe() {
  return useContext(NavContext);
}

function Search() {
  const nav = useNavSafe()!;
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const results = useMemo(() => {
    if (q.trim().length < 2) return [];
    const needle = q.toLowerCase();
    const E = nav.idx.p.entities;
    const out: { kind: Selection["kind"]; id: number; label: string; sub: string }[] = [];
    const add = (kind: Selection["kind"], id: number, label: string, sub: string) => {
      if (label.toLowerCase().includes(needle)) out.push({ kind, id, label, sub });
    };
    E.countries.forEach((c) => add("country", c.id, c.name, c.ended === null ? "country" : `former state ${c.founded}–${c.ended}`));
    E.settlements.forEach((s) => add("settlement", s.id, s.name, s.ruined === null ? s.stats.tier : "ruins"));
    E.features.forEach((f) => f.name && add("feature", f.id, f.name, f.kind.replace("_", " ")));
    E.cultures.forEach((c) => add("culture", c.id, c.name, "culture"));
    E.religions.forEach((r) => add("religion", r.id, r.name, "religion"));
    E.figures.forEach((f) => add("figure", f.id, f.name, f.roles.filter((r) => r !== "heir").join(", ") || "figure"));
    E.events.forEach((e) => e.name && add("event", e.id, nav.idx.plain(e.name), `event ${e.year}`));
    return out.sort((a, b) => (a.label.toLowerCase().startsWith(needle) ? 0 : 1) - (b.label.toLowerCase().startsWith(needle) ? 0 : 1)).slice(0, 14);
  }, [q, nav.idx]);
  return (
    <div className="search">
      <input placeholder="Search places, people, events…" value={q} onChange={(e) => { setQ(e.target.value); setOpen(true); }}
        onFocus={() => setOpen(true)} onBlur={() => setTimeout(() => setOpen(false), 150)} />
      {open && results.length > 0 && (
        <div className="search-results">
          {results.map((r) => (
            <div key={`${r.kind}:${r.id}`} onMouseDown={() => { nav.select({ kind: r.kind, id: r.id }); setQ(""); setOpen(false); }}>
              <b>{r.label}</b> <span className="muted small">{r.sub}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
