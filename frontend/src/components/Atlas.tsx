import { memo, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { BaseMode, Overlays } from "../map/render";
import MapView from "../map/MapView";
import type { Meta, Selection, WorldPayload } from "../types";
import { STANCE_COLOURS, WorldIndex } from "../world";
import { NavContext } from "./common";
import Icon, { KIND_ICON } from "./icons";
import Legend from "./Legend";
import CountryProfile from "./profiles/CountryProfile";
import EventProfile from "./profiles/EventProfile";
import { CultureProfile, DynastyProfile, FeatureProfile, FigureProfile, ReligionProfile } from "./profiles/OtherProfiles";
import { FactionProfile, ProvinceProfile } from "./profiles/PoliticsProfiles";
import SettlementProfile from "./profiles/SettlementProfile";
import WorldOverview from "./profiles/WorldOverview";
import EconomyView, { EconomyFocus } from "./economy/EconomyView";
import WildlifeView, { WildlifeFocus } from "./wildlife/WildlifeView";
import PeopleView from "./people/PeopleView";
import MilitaryView, { MilitaryFocus } from "./military/MilitaryView";
import { EquipmentProfile, ForceProfile, InstallationProfile } from "./military/MilitaryProfiles";
import CityView from "./city/CityView";
import { FamilyProfile, PersonProfile } from "./profiles/PeopleProfiles";
import Timeline from "./Timeline";

const MODES: [BaseMode, string, string][] = [
  ["political", "Political", "flag"], ["physical", "Physical", "mountain"], ["culture", "Peoples", "users"],
  ["religion", "Faiths", "sparkles"], ["elevation", "Elevation", "ruler"], ["temperature", "Climate", "thermometer"],
  ["precipitation", "Rainfall", "droplet"],
];
const OVERLAYS: [keyof Overlays, string, string][] = [
  ["borders", "Borders", "#3e2a1e"], ["provinces", "Provinces", "#8a6a52"], ["rivers", "Rivers", "#4a7aa8"], ["roads", "Roads", "#7a4e2e"],
  ["seaLanes", "Sea lanes", "#7d93a8"], ["tradeRoutes", "Trade routes", "#c48010"], ["settlements", "Settlements", "#2a231d"],
  ["ruins", "Ruins", "#6d5644"], ["military", "Military sites", "#7a1a10"], ["resources", "Resources", "#56606e"],
  ["labels", "Labels", "#8a8174"],
];

interface Props { worldId: string; meta: Meta; onExit: () => void; theme: string; onToggleTheme: () => void }

export default function Atlas({ worldId, meta, onExit, theme, onToggleTheme }: Props) {
  const [payload, setPayload] = useState<WorldPayload | null>(null);
  const [error, setError] = useState("");
  const [selection, setSelection] = useState<Selection>({ kind: "world", id: 0 });
  const [history, setHistory] = useState<Selection[]>([]);
  const [mode, setMode] = useState<BaseMode>("political");
  const [overlays, setOverlays] = useState<Overlays>({ borders: true, rivers: true, roads: true, seaLanes: false,
    tradeRoutes: false, settlements: true, labels: true, resources: false, ruins: true, provinces: false, military: false });
  const [year, setYearState] = useState(0);
  const [focus, setFocus] = useState<{ x: number; y: number; zoom?: number; nonce: number } | null>(null);
  const [showRelations, setShowRelations] = useState(false);
  const [busy, setBusy] = useState("");
  const [layersOpen, setLayersOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [inspectorOpen, setInspectorOpen] = useState(true);
  const [view, setView] = useState<"map" | "economy" | "wildlife" | "people" | "city" | "military">("map");
  const [mil, setMil] = useState<MilitaryFocus>({ tab: "overview", country: null });
  const [citySid, setCitySid] = useState<number | null>(null);
  const [wl, setWl] = useState<WildlifeFocus>({ book: null, species: null });
  const [econ, setEcon] = useState<EconomyFocus>({ tab: "overview", country: null, good: null });
  const searchRef = useRef<HTMLInputElement>(null);
  const inspectorRef = useRef<HTMLDivElement>(null);

  const load = useCallback(async (keepYear = false) => {
    try {
      const p = await api.load(worldId);
      setPayload(p);
      if (!keepYear) setYearState(p.presentYear);
      document.title = `${p.name} · Worldbuilding Atlas`;
    } catch (e) {
      setError((e as Error).message);
    }
  }, [worldId]);

  useEffect(() => { load(); }, [load]);

  const idx = useMemo(() => (payload ? new WorldIndex(payload) : null), [payload]);

  const focusOn = useCallback((s: Selection) => {
    if (!idx) return;
    let target: [number, number] | null = null;
    let zoom: number | undefined;
    if (s.kind === "settlement") { const st = idx.settlement(s.id); target = [st.x, st.y]; zoom = 3; }
    else if (s.kind === "country") {
      const cell = idx.countryLabelCell.get(s.id) ?? idx.cellOfSettlement.get(idx.country(s.id).capitals.slice(-1)[0][0]);
      if (cell !== undefined) target = idx.point(cell);
    } else if (s.kind === "feature") { target = idx.point(idx.feature(s.id).label_cell); }
    else if (s.kind === "province") { const pv = idx.province(s.id); if (pv) { target = idx.point(pv.label_cell); zoom = 2; } }
    else if (s.kind === "event") {
      const ev = idx.event(s.id);
      if (ev.location?.kind === "settlement") { const st = idx.settlement(ev.location.id); target = [st.x, st.y]; zoom = 2; }
    } else if (s.kind === "installation") {
      const i = idx.p.military?.installations[s.id];
      if (i) { target = [i.x, i.y]; zoom = 3; }
    } else if (s.kind === "force") {
      const f = idx.p.military?.forces[s.id];
      if (f) { const st = idx.settlement(f.hq); target = [st.x, st.y]; zoom = 2; }
    }
    if (target) setFocus({ x: target[0], y: target[1], zoom, nonce: Date.now() });
  }, [idx]);

  const select = useCallback((s: Selection) => {
    if (s.kind === "species") {        // species live in the Wildlife tab, not the details panel
      setView("wildlife");
      setWl({ book: null, species: s.id });
      return;
    }
    if (s.kind === "firm") {           // firms live in the Economy tab
      setView("economy");
      setEcon({ tab: "firms", country: null, good: null });
      return;
    }
    setSelection((cur) => {
      if (cur.kind !== s.kind || cur.id !== s.id) setHistory((h) => [...h.slice(-50), cur]);
      return s;
    });
    setInspectorOpen(true);
    inspectorRef.current?.scrollTo({ top: 0 });
    focusOn(s);
  }, [focusOn]);

  const back = useCallback(() => {
    setHistory((h) => {
      if (!h.length) return h;
      setSelection(h[h.length - 1]);
      return h.slice(0, -1);
    });
  }, []);

  // the layers panel takes focus when it opens and gives it back to its button when it closes
  const layersButton = useRef<HTMLButtonElement>(null);
  const layersPanel = useRef<HTMLDivElement>(null);
  const layersWasOpen = useRef(false);
  useEffect(() => {
    if (layersOpen) layersPanel.current?.querySelector<HTMLElement>("input")?.focus();
    else if (layersWasOpen.current && layersPanel.current === null && document.activeElement === document.body) layersButton.current?.focus();
    layersWasOpen.current = layersOpen;
  }, [layersOpen]);

  // global keyboard shortcuts
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = (e.target as HTMLElement)?.closest("input, textarea, select");
      if (e.key === "Escape") {
        if (helpOpen) return setHelpOpen(false);
        if (layersOpen) { setLayersOpen(false); layersButton.current?.focus(); return; }
        if (!typing) select({ kind: "world", id: 0 });
        return;
      }
      if (typing) return;
      if (e.key === "/") { e.preventDefault(); searchRef.current?.focus(); }
      else if (e.key === "?") setHelpOpen(true);
      else if (e.altKey && e.key === "ArrowLeft") { e.preventDefault(); back(); }
      else if (e.key === "l" || e.key === "L") setLayersOpen((o) => !o);
      else if ((e.key === "e" || e.key === "E") && !e.ctrlKey && !e.metaKey && !e.altKey) setView((v) => (v === "economy" ? "map" : "economy"));
      else if ((e.key === "w" || e.key === "W") && !e.ctrlKey && !e.metaKey && !e.altKey) setView((v) => (v === "wildlife" ? "map" : "wildlife"));
      else if ((e.key === "p" || e.key === "P") && !e.ctrlKey && !e.metaKey && !e.altKey) setView((v) => (v === "people" ? "map" : "people"));
      else if ((e.key === "m" || e.key === "M") && !e.ctrlKey && !e.metaKey && !e.altKey) setView((v) => (v === "military" ? "map" : "military"));
      else if (e.key >= "1" && e.key <= "7" && !e.altKey && !e.ctrlKey && !e.metaKey) setMode(MODES[Number(e.key) - 1][0]);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [helpOpen, layersOpen, select, back]);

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
    if (!confirm(`${meta.regenerable[stage]}?\n\nYour renames and notes are kept.`)) return;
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

  // stable navigation context: consumers (the details panel) must not re-render when only the year changes
  const presentYear = payload?.presentYear ?? 1;
  const setYear = useCallback((y: number) => setYearState(Math.max(1, Math.min(presentYear, Math.round(y)))), [presentYear]);
  const refresh = useCallback(() => load(true), [load]);
  const openEconomy = useCallback((country?: number) => {
    setView("economy");
    setEcon(country !== undefined ? { tab: "countries", country, good: null } : { tab: "overview", country: null, good: null });
  }, []);
  const openCity = useCallback((sid: number) => { setCitySid(sid); setView("city"); }, []);
  const openMilitary = useCallback((country?: number) => {
    setView("military");
    setMil(country !== undefined ? { tab: "countries", country } : { tab: "overview", country: null });
  }, []);
  const nav = useMemo(() => (idx ? { idx, select, focusOn, worldId, llm: meta.llm.available, refresh, setYear, openEconomy, openCity, openMilitary } : null),
    [idx, select, focusOn, worldId, meta.llm.available, refresh, setYear, openEconomy, openCity, openMilitary]);

  if (error) return <div className="center-message"><span className="error">{error}</span><button className="btn" onClick={onExit}>Back to worlds</button></div>;
  if (!payload || !idx || !nav) return <div className="center-message"><Icon name="globe" size={40} className="globe-spin" />Opening the atlas…</div>;

  const crumb = selection.kind === "world" ? "World overview" : `${selection.kind[0].toUpperCase()}${selection.kind.slice(1)} · ${idx.name(selection.kind, selection.id)}`;

  return (
    <NavContext.Provider value={nav}>
      <div className="atlas">
        <a className="skip-link" href="#details" onClick={(e) => { e.preventDefault(); inspectorRef.current?.focus(); }}>Skip to details</a>
        <h1 className="sr-only">{payload.name}: an atlas of a generated world</h1>
        <header className="topbar">
          <button className="icon-btn" onClick={onExit} aria-label="All worlds" title="All worlds"><Icon name="menu" /></button>
          <div className="brand">
            <button className="world-title" onClick={() => select({ kind: "world", id: 0 })} title="World overview">{payload.name}</button>
            <span className="chip pill">{payload.setting.label} · {payload.presentYear} {payload.calendar}</span>
          </div>
          <nav className="segmented view-switch" aria-label="Views">
            {([["map", "Atlas", "Atlas map"], ["economy", "Economy", "Economy (E)"], ["wildlife", "Wildlife", "Wildlife (W)"],
              ["people", "People", "People (P)"], ["military", "Military", "Military (M)"]] as const).map(([k, label, title]) => (
              <button key={k} type="button" aria-current={view === k ? "page" : undefined} onClick={() => setView(k)} title={title}>{label}</button>
            ))}
          </nav>
          <div className="spacer" />
          <Search inputRef={searchRef} />
          <div className="spacer" />
          <div className="topbar-actions">
            {busy && <span className="muted small" role="status">{busy}</span>}
            <RegenerateMenu meta={meta} onPick={regenerate} />
            <button className="icon-btn" onClick={onToggleTheme} aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
              title={theme === "dark" ? "Light theme" : "Dark theme"}><Icon name={theme === "dark" ? "sun" : "moon"} /></button>
            <button className="icon-btn" onClick={() => setHelpOpen(true)} aria-label="Help and keyboard shortcuts" title="Help (?)"><Icon name="help" /></button>
            <button className="icon-btn" onClick={() => setInspectorOpen(!inspectorOpen)} aria-pressed={inspectorOpen}
              aria-label={inspectorOpen ? "Hide details panel" : "Show details panel"} title="Details panel"><Icon name="panel" /></button>
          </div>
        </header>

        <div className={`workspace ${inspectorOpen ? "" : "inspector-closed"}`}>
          {view === "economy" && (
            <main className="stage">
              <EconomyView focus={econ} setFocus={setEcon} />
            </main>
          )}
          {view === "wildlife" && (
            <main className="stage">
              <WildlifeView focus={wl} setFocus={setWl} theme={theme} />
            </main>
          )}
          {view === "people" && (
            <main className="stage">
              <PeopleView />
            </main>
          )}
          {view === "military" && (
            <main className="stage">
              <MilitaryView focus={mil} setFocus={setMil} onShowMap={() => { setOverlays((o) => ({ ...o, military: true })); setView("map"); }} />
            </main>
          )}
          {view === "city" && citySid !== null && (
            <main className="stage">
              <CityView sid={citySid} onBack={() => setView("map")} />
            </main>
          )}
          <main className="stage" hidden={view !== "map"}>
            <div className="map-area">
              <MapView idx={idx} mode={mode} overlays={overlays} year={year} selection={selection} onSelect={select}
                focus={focus} relationTint={relationTint} highlightRoute={-1} />
              <div className="map-toolbar">
                <div className="segmented" role="group" aria-label="Map type">
                  {MODES.map(([k, label], i) => (
                    <button key={k} type="button" aria-pressed={mode === k} onClick={() => setMode(k)} title={`${label} (${i + 1})`}>{label}</button>
                  ))}
                </div>
                <div style={{ position: "relative" }}>
                  <button ref={layersButton} className="btn floating" aria-expanded={layersOpen} aria-controls="layers-panel" onClick={() => setLayersOpen(!layersOpen)} title="Layers (L)">
                    Layers<Icon name="chevronDown" size={14} />
                  </button>
                  {layersOpen && (
                    <div className="layers-panel floating" role="dialog" aria-label="Map layers" id="layers-panel" ref={layersPanel}>
                      <h4>Show on map</h4>
                      {OVERLAYS.map(([k, label, colour]) => (
                        <label key={k} className="switch">
                          <span><span className="swatch" style={{ background: colour }} />{label}</span>
                          <input type="checkbox" role="switch" checked={overlays[k]} onChange={(e) => setOverlays({ ...overlays, [k]: e.target.checked })} />
                        </label>
                      ))}
                      <h4 style={{ marginTop: 10 }}>Diplomacy</h4>
                      <label className="switch" title="Tint countries by their relations with the selected country">
                        <span>Colour by relations</span>
                        <input type="checkbox" role="switch" checked={showRelations} onChange={(e) => setShowRelations(e.target.checked)} />
                      </label>
                      {showRelations && selection.kind !== "country" && <p className="muted small">Select a country to see its friends and rivals.</p>}
                      {showRelations && (
                        <div className="legend-items">{Object.entries(STANCE_COLOURS).map(([k, c]) => (
                          <div key={k} className="legend-item"><span className="legend-swatch" style={{ background: c }} /><span>{k}</span></div>
                        ))}</div>
                      )}
                    </div>
                  )}
                </div>
              </div>
              <Legend mode={mode} />
              {year < payload.presentYear && (
                <div className="history-banner" role="status">
                  <span>The world in <b>{year} {payload.calendar}</b></span>
                  <button className="btn" onClick={() => setYearState(payload.presentYear)}>Back to present</button>
                </div>
              )}
            </div>
            <Timeline year={year} selection={selection} />
          </main>

          <aside className="inspector" aria-label="Details">
            <div className="inspector-nav">
              <button className="icon-btn" disabled={!history.length} onClick={back} aria-label="Back" title="Back (Alt+←)"><Icon name="back" /></button>
              <button className="icon-btn" onClick={() => select({ kind: "world", id: 0 })} aria-label="World overview" title="World overview (Esc)"><Icon name="globe" /></button>
              <span className="crumb">{crumb}</span>
              {selection.kind !== "world" && (
                <button className="icon-btn" onClick={() => focusOn(selection)} aria-label="Show on map" title="Show on map"><Icon name="target" /></button>
              )}
            </div>
            <p className="sr-only" aria-live="polite">{`Showing ${crumb}`}</p>
            <div className="inspector-body" id="details" tabIndex={-1} ref={inspectorRef} key={`${selection.kind}:${selection.id}`}>
              <Inspector selection={selection} />
            </div>
          </aside>
        </div>
        {helpOpen && <HelpDialog onClose={() => setHelpOpen(false)} />}
      </div>
    </NavContext.Provider>
  );
}

function useNavSafe() {
  return useContext(NavContext);
}

const Inspector = memo(function Inspector({ selection: s }: { selection: Selection }) {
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
    case "province": return idx.province(s.id) ? <ProvinceProfile pv={idx.province(s.id)} /> : <WorldOverview />;
    case "faction": return idx.faction(s.id) ? <FactionProfile fa={idx.faction(s.id)} /> : <WorldOverview />;
    case "person": {
      const p = idx.person(s.id);
      if (!p) return <WorldOverview />;
      return p.figure >= 0 ? <FigureProfile f={idx.figure(p.figure)} /> : <PersonProfile p={p} />;
    }
    case "family": return idx.family(s.id) ? <FamilyProfile f={idx.family(s.id)!} /> : <WorldOverview />;
    case "force": return idx.p.military?.forces[s.id] ? <ForceProfile f={idx.p.military.forces[s.id]} /> : <WorldOverview />;
    case "installation": return idx.p.military?.installations[s.id] ? <InstallationProfile i={idx.p.military.installations[s.id]} /> : <WorldOverview />;
    case "equipment": return idx.p.military?.equipment[s.id] ? <EquipmentProfile d={idx.p.military.equipment[s.id]} /> : <WorldOverview />;
    default: return <WorldOverview />;
  }
});

/** The server's description without the title it repeats ("Fresh news: new headlines…" → "New headlines…"). */
function describe(text: string): string {
  const rest = text.replace(/^[^:—]{2,40}(?::| —)\s*/, "");
  return rest.charAt(0).toUpperCase() + rest.slice(1);
}

function RegenerateMenu({ meta, onPick }: { meta: Meta; onPick: (stage: string) => void }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    ref.current?.querySelector<HTMLElement>("[role=menuitem]")?.focus();
    const close = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    window.addEventListener("mousedown", close);
    return () => window.removeEventListener("mousedown", close);
  }, [open]);
  const onMenuKey = (e: React.KeyboardEvent) => {
    const items = [...(ref.current?.querySelectorAll<HTMLElement>("[role=menuitem]") ?? [])];
    const i = items.indexOf(document.activeElement as HTMLElement);
    const j = e.key === "ArrowDown" ? (i + 1) % items.length : e.key === "ArrowUp" ? (i - 1 + items.length) % items.length
      : e.key === "Home" ? 0 : e.key === "End" ? items.length - 1 : -1;
    if (j >= 0) { e.preventDefault(); items[j]?.focus(); }
    else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); setOpen(false); buttonRef.current?.focus(); }
    else if (e.key === "Tab") setOpen(false);
  };
  const order = ["news", "naming", "heritage", "military", "cities", "society", "wildlife", "history", "cultures", "resources", "geography"];
  const titles: Record<string, string> = { news: "Fresh news", naming: "New names", cities: "New city plans", heritage: "New traditions", military: "New militaries", society: "New people", wildlife: "New wildlife",
    history: "Replay history", cultures: "New peoples", resources: "New resources", geography: "New world" };
  return (
    <div className="menu" ref={ref}>
      <button ref={buttonRef} className="btn btn-ghost" aria-expanded={open} aria-haspopup="menu" aria-controls="regenerate-menu" onClick={() => setOpen(!open)}>
        Regenerate<Icon name="chevronDown" size={14} />
      </button>
      {open && (
        <div className="menu-panel" role="menu" id="regenerate-menu" aria-label="Re-roll part of this world" onKeyDown={onMenuKey}>
          <div className="menu-title" aria-hidden="true">Re-roll part of this world</div>
          {order.filter((k) => meta.regenerable[k]).map((k) => (
            <button key={k} role="menuitem" tabIndex={-1} className="menu-item" onClick={() => { setOpen(false); onPick(k); }}>
              <div><b>{titles[k]}</b><span>{describe(meta.regenerable[k])}</span></div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function HelpDialog({ onClose }: { onClose: () => void }) {
  const closeRef = useRef<HTMLButtonElement>(null);
  const boxRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null;
    closeRef.current?.focus();
    return () => opener?.focus?.();
  }, []);
  // a modal dialog keeps the keyboard inside it
  const trap = (e: React.KeyboardEvent) => {
    if (e.key !== "Tab" || !boxRef.current) return;
    const items = [...boxRef.current.querySelectorAll<HTMLElement>("button, a[href], input, select, textarea, [tabindex]:not([tabindex='-1'])")];
    if (!items.length) return;
    const first = items[0], last = items[items.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  };
  return (
    <div className="dialog-backdrop" onMouseDown={onClose}>
      <div className="dialog card" role="dialog" aria-modal="true" aria-labelledby="help-title" ref={boxRef} onKeyDown={trap}
        onMouseDown={(e) => e.stopPropagation()}>
        <h2 id="help-title">Exploring the atlas
          <button ref={closeRef} className="icon-btn" onClick={onClose} aria-label="Close help"><Icon name="close" /></button>
        </h2>
        <p className="prose">Everything here is generated from one consistent body of data. Names in the text are links:
          follow them to move between countries, cities, people and events. Drag the timeline to see the map in an earlier year,
          or press play to watch borders change.</p>
        <div className="shortcut-list">
          <span className="kbd">/</span><span>Search places, people and events</span>
          <span className="kbd">1</span><span>…<span className="kbd">7</span> switch map type</span>
          <span className="kbd">L</span><span>Open or close the layers panel</span>
          <span className="kbd">E</span><span>Switch between the atlas and the economy</span>
          <span className="kbd">W</span><span>Open the bestiary and botanical atlas</span>
          <span className="kbd">P</span><span>Open the people: families, notables, migration and census</span>
          <span className="kbd">M</span><span>Open the military: forces, equipment, bases, doctrine and military history</span>
          <span className="kbd">Esc</span><span>Back to the world overview</span>
          <span className="kbd">Alt + ←</span><span>Go back</span>
          <span className="kbd">← ↑ → ↓</span><span>Pan the map (when it has focus)</span>
          <span className="kbd">+ / −</span><span>Zoom in and out; <span className="kbd">0</span> fits the world</span>
          <span className="kbd">Enter</span><span>Open the place at the centre of the map</span>
          <span className="kbd">?</span><span>Show this help</span>
        </div>
      </div>
    </div>
  );
}

function Search({ inputRef }: { inputRef: React.RefObject<HTMLInputElement> }) {
  const nav = useNavSafe()!;
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const results = useMemo(() => {
    if (q.trim().length < 2) return [];
    const needle = q.toLowerCase();
    const E = nav.idx.p.entities;
    const out: { kind: Selection["kind"]; id: number; label: string; sub: string }[] = [];
    const add = (kind: Selection["kind"], id: number, label: string, sub: string) => {
      if (label && label.toLowerCase().includes(needle)) out.push({ kind, id, label, sub });
    };
    E.countries.forEach((c) => add("country", c.id, c.name, c.ended === null ? "Country" : `Former state · ${c.founded}–${c.ended}`));
    E.settlements.forEach((s) => add("settlement", s.id, s.name, s.ruined === null ? (s.stats.tier || "Settlement") : "Ruins"));
    E.features.forEach((f) => add("feature", f.id, f.name, f.kind.replace("_", " ")));
    (E.provinces || []).forEach((pv) => add("province", pv.id, pv.name, `Province of ${nav.idx.name("country", pv.country)}`));
    (E.factions || []).forEach((fa) => add("faction", fa.id, nav.idx.plain(fa.name), `Faction in ${nav.idx.name("country", fa.country)}`));
    (nav.idx.p.wildlife?.species || []).forEach((sp) => {
      const book = sp.kingdom === "animal" ? "Bestiary" : "Botanical atlas";
      add("species", sp.id, sp.name, sp.likeness ? `${book} · ${sp.likeness}` : book);
      if (needle.length > 2 && (sp.likeness || "").toLowerCase().includes(needle) && !sp.name.toLowerCase().includes(needle)) {
        out.push({ kind: "species", id: sp.id, label: sp.name, sub: `${book} · ${sp.likeness}` });
      }
      if (needle.length > 3 && sp.scientific.toLowerCase().includes(needle) && !sp.name.toLowerCase().includes(needle)) {
        out.push({ kind: "species", id: sp.id, label: sp.scientific, sub: sp.name });
      }
    });
    E.cultures.forEach((c) => add("culture", c.id, c.name, "People"));
    E.religions.forEach((r) => add("religion", r.id, r.name, "Faith"));
    E.figures.forEach((f) => add("figure", f.id, f.name, f.roles.filter((r) => r !== "heir").join(", ") || "Person"));
    const soc = nav.idx.p.society;
    if (soc) {
      soc.families.forEach((f) => (f.kind !== "common" && f.kind !== "gentry" || f.status !== "remembered")
        && add("family", f.id, f.display || f.name, `${f.kind === "royal" ? "Royal house" : f.kind === "noble" ? "Noble house" : "Family"}`));
      const careers = nav.idx.p.military?.careers ?? {};
      soc.people.forEach((p) => p.figure < 0 && (p.notable || p.title || p.main_line || careers[String(p.id)]?.post)
        && add("person", p.id, p.name, careers[String(p.id)]?.post ? careers[String(p.id)].post!.title
          : `${(p.notable || p.occupation || "person").replace(/_/g, " ")}${p.died === null ? "" : ` · ${p.born}–${p.died}`}`));
    }
    E.events.forEach((e) => e.name && add("event", e.id, nav.idx.plain(e.name), `Event · ${e.year}`));
    const M = nav.idx.p.military;
    if (M) {
      M.forces.forEach((f) => add("force", f.id, nav.idx.plain(f.name) + (f.official ? ` (${nav.idx.plain(f.official)})` : ""),
        `${f.group === "agency" ? "Agency" : "Armed force"} · ${nav.idx.name("country", f.country)}`));
      M.installations.forEach((i) => add("installation", i.id, nav.idx.plain(i.name), `Military site · ${nav.idx.name("country", i.country)}`));
      M.equipment.forEach((d) => add("equipment", d.id, nav.idx.plain(d.name), `Equipment · ${nav.idx.name("country", d.country)}`));
    }
    return out.sort((a, b) => (a.label.toLowerCase().startsWith(needle) ? 0 : 1) - (b.label.toLowerCase().startsWith(needle) ? 0 : 1)).slice(0, 12);
  }, [q, nav.idx]);
  const choose = (r: (typeof results)[number]) => {
    nav.select({ kind: r.kind, id: r.id });
    setQ("");
    setOpen(false);
    inputRef.current?.blur();
  };
  return (
    <div className="search">
      <Icon name="search" size={16} />
      <input ref={inputRef} type="search" placeholder="Search places, people, events…" value={q}
        role="combobox" aria-expanded={open && results.length > 0} aria-controls="search-results" aria-autocomplete="list"
        aria-activedescendant={open && results[active] ? `sr-${active}` : undefined} aria-label="Search the world"
        onChange={(e) => { setQ(e.target.value); setOpen(true); setActive(0); }}
        onFocus={() => setOpen(true)} onBlur={() => setTimeout(() => setOpen(false), 150)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(results.length - 1, a + 1)); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(0, a - 1)); }
          else if (e.key === "Enter" && results[active]) choose(results[active]);
          else if (e.key === "Escape") { setQ(""); inputRef.current?.blur(); }
        }} />
      {!q && <span className="kbd">/</span>}
      {open && results.length > 0 && (
        <div className="search-results" role="listbox" id="search-results">
          {results.map((r, i) => (
            <div key={`${r.kind}:${r.id}`} id={`sr-${i}`} role="option" aria-selected={i === active}
              onMouseEnter={() => setActive(i)} onMouseDown={() => choose(r)}>
              <Icon name={KIND_ICON[r.kind] || "sparkles"} size={16} />
              <span>{r.label}</span>
              <span className="result-sub">{r.sub}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
