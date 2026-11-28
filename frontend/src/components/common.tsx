import { createContext, ReactNode, useContext } from "react";
import type { Flag as FlagSpec, Kind, Selection } from "../types";
import { TOKEN_RE, WorldIndex } from "../world";

export interface Nav {
  idx: WorldIndex;
  select: (s: Selection) => void;
  setYear: (y: number) => void;
  worldId: string;
  llm: boolean;
  refresh: () => void;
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
    <a className={`link link-${kind}`} onClick={(e) => { e.stopPropagation(); select(target); }}>
      {label}
    </a>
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
      parts.push(<EntityLink key={key++} kind={kind} id={id} form={form} />);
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
      <h3>{title}{right && <span className="section-right">{right}</span>}</h3>
      {children}
    </section>
  );
}

export function Facts({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="facts">
      {rows.filter(([, v]) => v !== null && v !== undefined && v !== "").map(([k, v]) => (
        <div key={k}><dt>{k}</dt><dd>{v}</dd></div>
      ))}
    </dl>
  );
}

export function Chip({ children, colour, title }: { children: ReactNode; colour?: string; title?: string }) {
  return <span className="chip" title={title} style={colour ? { background: colour, color: "#fff" } : undefined}>{children}</span>;
}

export function Sparkline({ points, width = 260, height = 48 }: { points: [number, number][]; width?: number; height?: number }) {
  if (points.length < 2) return null;
  const xs = points.map((p) => p[0]), ys = points.map((p) => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y1 = Math.max(...ys, 1);
  const sx = (x: number) => ((x - x0) / Math.max(1, x1 - x0)) * (width - 4) + 2;
  const sy = (y: number) => height - 2 - (y / y1) * (height - 6);
  const d = points.map((p, i) => `${i ? "L" : "M"}${sx(p[0]).toFixed(1)},${sy(p[1]).toFixed(1)}`).join(" ");
  return (
    <svg className="sparkline" width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
      <path d={`${d} L${sx(x1)},${height - 2} L${sx(x0)},${height - 2} Z`} fill="rgba(140,59,46,0.12)" />
      <path d={d} fill="none" stroke="#8c3b2e" strokeWidth={1.5} />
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
    <svg className="flag" width={size} height={(size * 2) / 3} viewBox={`0 0 ${w} ${h}`}>
      {body}
      {emblem && <g transform="translate(0,10)">{emblem(ec)}</g>}
      <rect width={w} height={h} fill="none" stroke="rgba(0,0,0,0.25)" />
    </svg>
  );
}
