import { createContext, ReactNode, useCallback, useContext, useEffect, useId, useRef, useState } from "react";
import Icon from "./icons";
import type { Flag as FlagSpec, Kind, Selection } from "../types";
import { TOKEN_RE, WorldIndex } from "../world";

export interface Nav {
  idx: WorldIndex;
  select: (s: Selection) => void;
  setYear: (y: number) => void;
  worldId: string;
  llm: boolean;
  refresh: () => void;
  focusOn: (s: Selection) => void;
  /** Switch to the Economy tab, optionally straight to one country's economy. */
  openEconomy?: (country?: number) => void;
  /** Open a town's plan, districts and places in the main view. */
  openCity?: (settlement: number) => void;
  /** Switch to the Military tab, optionally straight to one country's armed forces. */
  openMilitary?: (country?: number) => void;
}
export const NavContext = createContext<Nav | null>(null);
export const useNav = () => useContext(NavContext)!;

export function EntityLink({ kind, id, form, children }: { kind: string; id: number; form?: string; children?: ReactNode }) {
  const { idx, select } = useNav();
  if (id === undefined || id === null || id < 0) return <span className="muted">—</span>;
  let target: Selection = { kind: kind as Kind, id };
  if (kind === "landmark") {
    const lm = idx.landmark(id);
    if (!lm) return <span>{kind}</span>;
    target = { kind: "settlement", id: lm.settlement };
  }
  const label = children ?? idx.name(kind, id, form);
  return (
    <button type="button" className={`link link-${kind}`} onClick={(e) => { e.stopPropagation(); select(target); }}>
      {label}
    </button>
  );
}

/** Renders text containing [[kind:id]] tokens as clickable entity links. */
export function RichText({ text, className }: { text?: string; className?: string }) {
  const { idx } = useNav();
  if (!text) return null;
  const parts: ReactNode[] = [];
  let last = 0;
  let key = 0;
  for (const m of text.matchAll(TOKEN_RE)) {
    const i = m.index ?? 0;
    if (i > last) parts.push(text.slice(last, i));
    const kind = m[1], id = Number(m[2]), form = m[3];
    if (kind === "landmark") {
      parts.push(<EntityLink key={key++} kind={kind} id={id}><RichInline text={idx.landmark(id)?.name || ""} /></EntityLink>);
    } else if (kind === "event") {
      parts.push(<EntityLink key={key++} kind={kind} id={id}><RichInline text={idx.event(id)?.name || idx.event(id)?.title || ""} plain /></EntityLink>);
    } else {
      const startsSentence = i === 0 || /[.!?]\s+$/.test(text.slice(Math.max(0, i - 3), i));
      const label = idx.name(kind, id, form);
      parts.push(<EntityLink key={key++} kind={kind} id={id} form={form}>
        {startsSentence && /^[a-z]/.test(label) ? label.charAt(0).toUpperCase() + label.slice(1) : undefined}
      </EntityLink>);
    }
    last = i + m[0].length;
  }
  if (last < text.length) parts.push(text.slice(last));
  return <span className={className}>{parts}</span>;
}

/** Inline resolution of tokens inside a name (no nested links). */
export function RichInline({ text, plain }: { text: string; plain?: boolean }) {
  const { idx } = useNav();
  const out = idx.plain(text);
  return <>{plain ? out.charAt(0).toUpperCase() + out.slice(1) : out}</>;
}

export function Section({ title, children, right }: { title: string; children: ReactNode; right?: ReactNode }) {
  return (
    <section className="section">
      <div className="section-head"><h3>{title}</h3>{right}</div>
      {children}
    </section>
  );
}

export function Facts({ rows }: { rows: [string, ReactNode][] }) {
  const shown = rows.filter(([, v]) => v !== null && v !== undefined && v !== "" && v !== false);
  if (!shown.length) return null;
  return (
    <dl className="facts">
      {shown.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}
    </dl>
  );
}

export function Chip({ children, colour, title, outline }: { children: ReactNode; colour?: string; title?: string; outline?: boolean }) {
  return (
    <span className={`chip ${colour ? "chip-solid" : ""} ${outline ? "chip-outline" : ""}`} title={title}
      style={colour ? { background: colour } : undefined}>{children}</span>
  );
}

/** A key figure: label, value and a short note, laid out as a row of a ruled table. */
export function Stat({ label, value, sub }: { label: string; value: ReactNode; sub?: ReactNode }) {
  return (
    <div className="stat">
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
      {sub && <div className="stat-sub">{sub}</div>}
    </div>
  );
}

export function StatGrid({ children }: { children: ReactNode }) {
  return <div className="stat-grid">{children}</div>;
}

/** Accessible tabs (arrow keys move between tabs). */
export function Tabs({ tabs, initial, label = "Sections" }: { tabs: { id: string; label: string; content: () => ReactNode; hidden?: boolean }[]; initial?: string; label?: string }) {
  const visible = tabs.filter((t) => !t.hidden);
  const [active, setActive] = useState(initial && visible.some((t) => t.id === initial) ? initial : visible[0]?.id);
  const base = useId();
  const current = visible.find((t) => t.id === active) ?? visible[0];
  const strip = useRef<HTMLDivElement>(null);
  // which ends of the strip have tabs hidden past them
  const [more, setMore] = useState({ left: false, right: false });
  const measure = useCallback(() => {
    const el = strip.current;
    if (!el) return;
    const left = el.scrollLeft > 1, right = el.scrollLeft + el.clientWidth < el.scrollWidth - 1;
    setMore((m) => (m.left === left && m.right === right ? m : { left, right }));
  }, []);
  useEffect(() => {
    const el = strip.current;
    if (!el) return;
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    // a mouse wheel scrolls the strip sideways while there are hidden tabs that way; otherwise the page scrolls
    const onWheel = (e: WheelEvent) => {
      if (Math.abs(e.deltaX) > Math.abs(e.deltaY) || el.scrollWidth <= el.clientWidth) return;
      const d = e.deltaY * (e.deltaMode === 1 ? 16 : 1);
      if ((d < 0 && el.scrollLeft <= 0) || (d > 0 && el.scrollLeft + el.clientWidth >= el.scrollWidth - 1)) return;
      e.preventDefault();
      el.scrollLeft += d;
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => { ro.disconnect(); el.removeEventListener("wheel", onWheel); };
  }, [measure, visible.length]);
  // keep the chosen tab in view (sideways only: the page itself must not jump)
  useEffect(() => {
    const el = strip.current, tab = document.getElementById(`${base}-tab-${current?.id}`);
    if (!el || !tab) return;
    const pad = 40, l = tab.offsetLeft - el.offsetLeft, r = l + tab.offsetWidth;
    if (l - pad < el.scrollLeft) el.scrollTo({ left: Math.max(0, l - pad), behavior: "smooth" });
    else if (r + pad > el.scrollLeft + el.clientWidth) el.scrollTo({ left: r + pad - el.clientWidth, behavior: "smooth" });
  }, [base, current?.id]);
  const page = (dir: 1 | -1) => {
    const el = strip.current;
    if (el) el.scrollBy({ left: dir * el.clientWidth * 0.7, behavior: "smooth" });
  };
  const onKey = (e: React.KeyboardEvent, i: number) => {
    const j = tabKey(e, i, visible.length);
    if (j < 0) return;
    const next = visible[j];
    setActive(next.id);
    document.getElementById(`${base}-tab-${next.id}`)?.focus();
  };
  return (
    <>
      <div className={`tabs-bar${more.left ? " more-left" : ""}${more.right ? " more-right" : ""}`}>
        <div className="tabs" role="tablist" aria-label={label} ref={strip} onScroll={measure}>
          {visible.map((t, i) => (
            <button key={t.id} id={`${base}-tab-${t.id}`} role="tab" aria-selected={t.id === current?.id}
              aria-controls={`${base}-panel`} tabIndex={t.id === current?.id ? 0 : -1}
              onClick={() => setActive(t.id)} onKeyDown={(e) => onKey(e, i)}>{t.label}</button>
          ))}
        </div>
        {more.left && <button type="button" className="tabs-scroll left" aria-label="Show earlier tabs" tabIndex={-1} onClick={() => page(-1)}><Icon name="chevronLeft" size={16} /></button>}
        {more.right && <button type="button" className="tabs-scroll right" aria-label="Show more tabs" tabIndex={-1} onClick={() => page(1)}><Icon name="chevronRight" size={16} /></button>}
      </div>
      <div className="tab-panel" role="tabpanel" id={`${base}-panel`} aria-labelledby={`${base}-tab-${current?.id}`}>
        {current?.content()}
      </div>
    </>
  );
}

/** Arrow keys move between tabs, Home and End jump to the ends; returns the tab to move to, or -1. */
function tabKey(e: React.KeyboardEvent, i: number, n: number): number {
  const j = e.key === "ArrowRight" ? (i + 1) % n : e.key === "ArrowLeft" ? (i - 1 + n) % n : e.key === "Home" ? 0 : e.key === "End" ? n - 1 : -1;
  if (j >= 0) e.preventDefault();
  return j;
}

/** Section tabs whose choice lives with the caller (views that remember their tab). Pair with ``tabPanel``. */
export function TabStrip<T extends string>({ tabs, active, onChange, label, base }: {
  tabs: readonly (readonly [T, string])[]; active: T; onChange: (t: T) => void; label: string; base: string;
}) {
  return (
    <div className="tabs" role="tablist" aria-label={label}>
      {tabs.map(([k, text], i) => (
        <button key={k} type="button" id={`${base}-tab-${k}`} role="tab" aria-selected={active === k} aria-controls={`${base}-panel`}
          tabIndex={active === k ? 0 : -1} onClick={() => onChange(k)}
          onKeyDown={(e) => {
            const j = tabKey(e, i, tabs.length);
            if (j < 0) return;
            onChange(tabs[j][0]);
            document.getElementById(`${base}-tab-${tabs[j][0]}`)?.focus();
          }}>{text}</button>
      ))}
    </div>
  );
}

/** Props for the panel that a ``TabStrip`` controls. */
export function tabPanel(base: string, active: string) {
  return { role: "tabpanel", id: `${base}-panel`, "aria-labelledby": `${base}-tab-${active}`, tabIndex: 0 } as const;
}

export function ShareList({ rows }: { rows: { label: ReactNode; share: number; colour?: string }[] }) {
  return (
    <div className="share-list">
      {rows.map((r, i) => (
        <div className="share-row" key={i}>
          <div style={{ minWidth: 0 }}>{r.label}</div>
          <div className="share-bar" aria-hidden="true"><span style={{ width: `${Math.max(2, r.share * 100)}%`, background: r.colour }} /></div>
          <div className="pct">{Math.round(r.share * 100)}%</div>
        </div>
      ))}
    </div>
  );
}

const SEVERITY_LABEL: Record<number, string> = { 3: "Serious", 2: "Concern" };

/** A note set off by a rule in the margin; how serious it is is said in words, not by colour alone. */
export function Callout({ severity = 1, children }: { severity?: number; icon?: string; children: ReactNode }) {
  return (
    <div className={`callout sev-${severity}`}>
      {SEVERITY_LABEL[severity] && <span className="sev">{SEVERITY_LABEL[severity]}</span>}
      <div>{children}</div>
    </div>
  );
}

export function Sparkline({ points, height = 70, label }: { points: [number, number][]; height?: number; label?: string }) {
  if (points.length < 2) return null;
  const width = 400;
  const xs = points.map((p) => p[0]), ys = points.map((p) => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y1 = Math.max(...ys, 1);
  const sx = (x: number) => ((x - x0) / Math.max(1, x1 - x0)) * (width - 4) + 2;
  const sy = (y: number) => height - 2 - (y / y1) * (height - 8);
  const d = points.map((p, i) => `${i ? "L" : "M"}${sx(p[0]).toFixed(1)},${sy(p[1]).toFixed(1)}`).join(" ");
  return (
    <svg className="sparkline" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={label ?? "Population over time"} preserveAspectRatio="none">
      <path d={`${d} L${sx(x1)},${height - 2} L${sx(x0)},${height - 2} Z`} fill="var(--data)" opacity={0.14} />
      <path d={d} fill="none" stroke="var(--data)" strokeWidth={2} vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

const STAR = Array.from({ length: 10 }, (_, i) => {
  const r = i % 2 ? 3.8 : 9;
  const t = ((-90 + i * 36) * Math.PI) / 180;
  return `${(45 + r * Math.cos(t)).toFixed(2)},${(20 + r * Math.sin(t)).toFixed(2)}`;
}).join(" ");

const EMBLEMS: Record<string, (c: string) => ReactNode> = {
  star: (c) => <polygon fill={c} points={STAR} />,
  sun: (c) => <g fill={c}><circle cx="45" cy="20" r="6" />{Array.from({ length: 12 }, (_, i) => <rect key={i} x="44.2" y="8" width="1.6" height="4" transform={`rotate(${i * 30} 45 20)`} />)}</g>,
  moon: (c) => <path fill={c} d="M48 11 a9 9 0 1 0 0 18 a7 7 0 1 1 0 -18z" />,
  crown: (c) => <path fill={c} d="M35 26 L37 15 L41 21 L45 13 L49 21 L53 15 L55 26 Z" />,
  tower: (c) => <path fill={c} d="M40 28 V16 H42 V13 H44 V16 H46 V13 H48 V16 H50 V28 Z" />,
  circle: (c) => <circle cx="45" cy="20" r="7" fill="none" stroke={c} strokeWidth="2.5" />,
  tree: (c) => <g fill={c}><polygon points="45,9 53,24 37,24" /><rect x="43.5" y="24" width="3" height="5" /></g>,
  mountain: (c) => <polygon fill={c} points="34,28 42,14 46,20 49,16 57,28" />,
  wave: (c) => <path fill="none" stroke={c} strokeWidth="2.5" d="M34 20 q3 -5 6 0 t6 0 t6 0 t6 0" />,
  eye: (c) => <g><path fill={c} d="M34 20 Q45 9 56 20 Q45 31 34 20Z" /><circle cx="45" cy="20" r="3.5" fill="#222" /></g>,
  wheel: (c) => <g fill="none" stroke={c} strokeWidth="2"><circle cx="45" cy="20" r="7" />{[0, 45, 90, 135].map((a) => <line key={a} x1="38" y1="20" x2="52" y2="20" transform={`rotate(${a} 45 20)`} />)}</g>,
  blade: (c) => <path fill={c} d="M44 8 L46 8 L46.5 26 L49 26 L49 28 L46 28 L46 32 L44 32 L44 28 L41 28 L41 26 L43.5 26 Z" />,
  orbit: (c) => <g fill="none" stroke={c} strokeWidth="1.8"><circle cx="45" cy="20" r="3" fill={c} /><ellipse cx="45" cy="20" rx="10" ry="4" transform="rotate(-20 45 20)" /></g>,
  hexagon: (c) => <polygon fill="none" stroke={c} strokeWidth="2.5" points="45,12 52,16 52,24 45,28 38,24 38,16" />,
};

export function Flag({ flag, size = 60 }: { flag?: FlagSpec; size?: number }) {
  if (!flag) return null;
  const [a, b, c] = [flag.colours[0] || "#888", flag.colours[1] || "#eee", flag.colours[2] || "#444"];
  const w = 90, h = 60;
  let body: ReactNode;
  switch (flag.layout) {
    case "tricolor_v": body = <><rect width={30} height={h} fill={a} /><rect x={30} width={30} height={h} fill={b} /><rect x={60} width={30} height={h} fill={c} /></>; break;
    case "tricolor_h": body = <><rect width={w} height={20} fill={a} /><rect y={20} width={w} height={20} fill={b} /><rect y={40} width={w} height={20} fill={c} /></>; break;
    case "bicolor_h": body = <><rect width={w} height={30} fill={a} /><rect y={30} width={w} height={30} fill={b} /></>; break;
    case "bicolor_v": body = <><rect width={45} height={h} fill={a} /><rect x={45} width={45} height={h} fill={b} /></>; break;
    case "cross": body = <><rect width={w} height={h} fill={a} /><rect x={38} width={14} height={h} fill={b} /><rect y={23} width={w} height={14} fill={b} /></>; break;
    case "nordic": body = <><rect width={w} height={h} fill={a} /><rect x={24} width={14} height={h} fill={b} /><rect y={23} width={w} height={14} fill={b} /><rect x={28} width={6} height={h} fill={c} /><rect y={27} width={w} height={6} fill={c} /></>; break;
    case "saltire": body = <><rect width={w} height={h} fill={a} /><path d="M0 0 L90 60 M90 0 L0 60" stroke={b} strokeWidth={11} /></>; break;
    case "canton": body = <><rect width={w} height={h} fill={a} /><rect width={40} height={30} fill={b} /></>; break;
    case "chevron": body = <><rect width={w} height={30} fill={a} /><rect y={30} width={w} height={30} fill={b} /><polygon points="0,0 36,30 0,60" fill={c} /></>; break;
    case "border": body = <><rect width={w} height={h} fill={b} /><rect x={6} y={6} width={78} height={48} fill={a} /></>; break;
    case "quartered": body = <><rect width={45} height={30} fill={a} /><rect x={45} width={45} height={30} fill={b} /><rect y={30} width={45} height={30} fill={b} /><rect x={45} y={30} width={45} height={30} fill={a} /></>; break;
    case "diagonal": body = <><rect width={w} height={h} fill={a} /><polygon points="90,0 90,60 0,60" fill={b} /></>; break;
    case "stripes": body = <>{Array.from({ length: 5 }, (_, i) => <rect key={i} y={i * 12} width={w} height={12} fill={i % 2 ? b : a} />)}</>; break;
    default: body = <rect width={w} height={h} fill={a} />;
  }
  const emblem = EMBLEMS[flag.emblem];
  const ec = flag.emblem_colour || (b.toLowerCase() === "#f4f1e8" ? "#e8b923" : "#f4f1e8");
  return (
    <svg className="flag" width={size} height={(size * 2) / 3} viewBox={`0 0 ${w} ${h}`} aria-hidden="true">
      {body}
      {emblem && <g transform="translate(0,10)">{emblem(ec)}</g>}
      <rect width={w} height={h} fill="none" stroke="rgba(0,0,0,0.25)" />
    </svg>
  );
}
