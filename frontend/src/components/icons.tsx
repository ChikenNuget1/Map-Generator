// Small stroke icon set (24×24). Decorative by default (aria-hidden); pass a
// `label` when the icon is the only content of a control.
import type { ReactNode } from "react";

const PATHS: Record<string, ReactNode> = {
  map: <><path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2Z" /><path d="M9 4v14M15 6v14" /></>,
  layers: <><path d="m12 3 9 5-9 5-9-5 9-5Z" /><path d="m3 13 9 5 9-5" /></>,
  search: <><circle cx="11" cy="11" r="6.5" /><path d="m20 20-4.2-4.2" /></>,
  sun: <><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></>,
  moon: <path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5Z" />,
  play: <path d="M7 4.5v15l12-7.5-12-7.5Z" />,
  pause: <><path d="M8 5v14M16 5v14" /></>,
  back: <path d="M15 5 8 12l7 7" />,
  forward: <path d="m9 5 7 7-7 7" />,
  close: <path d="M6 6l12 12M18 6 6 18" />,
  pencil: <><path d="M4 20h4L19 9l-4-4L4 16v4Z" /><path d="m13.5 6.5 4 4" /></>,
  note: <><path d="M6 3h9l4 4v14H6V3Z" /><path d="M15 3v4h4M9 12h7M9 16h5" /></>,
  target: <><circle cx="12" cy="12" r="7" /><circle cx="12" cy="12" r="2.5" /><path d="M12 2v3M12 19v3M2 12h3M19 12h3" /></>,
  plus: <path d="M12 5v14M5 12h14" />,
  minus: <path d="M5 12h14" />,
  expand: <path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" />,
  help: <><circle cx="12" cy="12" r="9" /><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6V14M12 17.5v.01" /></>,
  dice: <><rect x="4" y="4" width="16" height="16" rx="3" /><circle cx="9" cy="9" r="1" /><circle cx="15" cy="15" r="1" /><circle cx="15" cy="9" r="1" /><circle cx="9" cy="15" r="1" /></>,
  crown: <><path d="M4 18h16l1-10-5 4-4-7-4 7-5-4 1 10Z" /></>,
  castle: <><path d="M4 21V9h3V6h2v3h2V6h2v3h2V6h2v3h3v12H4Z" /><path d="M10 21v-5h4v5" /></>,
  swords: <><path d="m14.5 17.5 5-5V4h-8.5l-5 5" /><path d="m3 21 6-6M5 17l2 2" /><path d="M9.5 6.5 4 4v8.5l5 5" /></>,
  scroll: <><path d="M8 4h11a2 2 0 0 1 0 4h-1v10a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-2h10v2" /><path d="M8 4a2 2 0 0 0-2 2v10M8 4a2 2 0 0 1 2 2v2h8" /></>,
  coins: <><ellipse cx="9" cy="7" rx="5" ry="2.5" /><path d="M4 7v4c0 1.4 2.2 2.5 5 2.5s5-1.1 5-2.5V7" /><path d="M10 15.5c.7 1.2 2.6 2 5 2 2.8 0 5-1.1 5-2.5v-4c0-1.2-1.6-2.2-3.8-2.4" /></>,
  shield: <path d="M12 3 4 6v6c0 4.5 3.4 8 8 9 4.6-1 8-4.5 8-9V6l-8-3Z" />,
  users: <><circle cx="9" cy="8" r="3.5" /><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6" /><path d="M16 4.5a3.5 3.5 0 0 1 0 7M18 14.3c1.8.8 3 2.6 3 4.7" /></>,
  globe: <><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3c2.5 2.8 3.8 5.8 3.8 9s-1.3 6.2-3.8 9c-2.5-2.8-3.8-5.8-3.8-9S9.5 5.8 12 3Z" /></>,
  mountain: <><path d="m2 20 7-12 4 6 2-3 7 9H2Z" /><path d="m7.5 10.5 1.5 1.5 1.5-1.5" /></>,
  droplet: <path d="M12 3c3.5 4.2 6 7.5 6 10.5a6 6 0 0 1-12 0C6 10.5 8.5 7.2 12 3Z" />,
  thermometer: <><path d="M14 14.8V5a2 2 0 0 0-4 0v9.8a4 4 0 1 0 4 0Z" /><path d="M12 9v7" /></>,
  flag: <><path d="M5 21V4" /><path d="M5 4h11l-2 4 2 4H5" /></>,
  temple: <><path d="M3 9 12 4l9 5H3Z" /><path d="M5 9v9M9.5 9v9M14.5 9v9M19 9v9M3 21h18M4 18h16" /></>,
  sparkles: <><path d="M12 3l1.8 4.8L18 9.5l-4.2 1.7L12 16l-1.8-4.8L6 9.5l4.2-1.7L12 3Z" /><path d="M19 15l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8.8-2Z" /></>,
  clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
  refresh: <><path d="M20 11a8 8 0 0 0-14.3-4.9L4 8" /><path d="M4 4v4h4M4 13a8 8 0 0 0 14.3 4.9L20 16" /><path d="M20 20v-4h-4" /></>,
  person: <><circle cx="12" cy="7.5" r="3.5" /><path d="M5 21c0-3.9 3.1-7 7-7s7 3.1 7 7" /></>,
  home: <><path d="M3 11 12 4l9 7" /><path d="M5 10v10h14V10" /><path d="M10 20v-6h4v6" /></>,
  calendar: <><rect x="3.5" y="5" width="17" height="15" rx="2" /><path d="M3.5 10h17M8 3v4M16 3v4" /></>,
  compass: <><circle cx="12" cy="12" r="9" /><path d="m15.5 8.5-2 5-5 2 2-5 5-2Z" /></>,
  ruler: <><path d="M3 17 17 3l4 4L7 21l-4-4Z" /><path d="m7 13 2 2M10 10l2 2M13 7l2 2" /></>,
  menu: <path d="M4 7h16M4 12h16M4 17h16" />,
  panel: <><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M15 4v16" /></>,
  chevronDown: <path d="m6 9 6 6 6-6" />,
  chevronLeft: <path d="m15 6-6 6 6 6" />,
  chevronRight: <path d="m9 6 6 6-6 6" />,
  trash: <><path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3" /></>,
  wave: <path d="M2 12c2.5-3 4.5-3 7 0s4.5 3 7 0 4.5-3 6 0" />,
  link: <><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1" /><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1" /></>,
  alert: <><path d="M12 3 2 20h20L12 3Z" /><path d="M12 10v4M12 17v.01" /></>,
  check: <path d="m5 12 5 5 9-10" />,
  gear: <><circle cx="12" cy="12" r="3" /><circle cx="12" cy="12" r="6.5" /><path d="M12 3v2.5M12 18.5V21M3 12h2.5M18.5 12H21M5.6 5.6l1.8 1.8M16.6 16.6l1.8 1.8M5.6 18.4l1.8-1.8M16.6 7.4l1.8-1.8" /></>,
  rocket: <><path d="M12 2c3 2 5 6 5 10l-2 4H9l-2-4c0-4 2-8 5-10Z" /><circle cx="12" cy="10" r="1.8" /><path d="m9 16-2 4 3-1M15 16l2 4-3-1" /></>,
  feather: <><path d="M20 4c-6 0-12 4-13 13l-3 3" /><path d="M7 17c4 0 9-2 12-9" /><path d="M10 14h5" /></>,
  paw: <><circle cx="7" cy="9" r="1.8" /><circle cx="11" cy="6" r="1.8" /><circle cx="15" cy="6.5" r="1.8" /><circle cx="18" cy="10" r="1.8" /><path d="M8.5 17c0-3 2-5.5 4-5.5s4 2.5 4 5.5c0 2-1.5 2.8-4 2.8s-4-.8-4-2.8Z" /></>,
  fish: <><path d="M3 12c3-4 7-6 11-6 3 0 5 2 7 6-2 4-4 6-7 6-4 0-8-2-11-6Z" /><path d="M3 12 1 8M3 12l-2 4" /><circle cx="16" cy="11" r="1" /></>,
  bug: <><ellipse cx="12" cy="14" rx="5" ry="6.5" /><path d="M12 7.5V20M9 5l1.5 2.5M15 5l-1.5 2.5M7 12H3M21 12h-4M7 16l-3 2M17 16l3 2" /></>,
  snake: <path d="M4 18c2 2 6 2 7-1s-3-4-2-7 5-3 7-1 1 4 3 4 2-3 1-4M19 9l2-1" />,
  shell: <><path d="M12 20c-5 0-8-3-8-7a8 8 0 0 1 16 0c0 4-3 7-8 7Z" /><path d="M12 20V6M8 19 9 8M16 19l-1-11" /></>,
  leaf: <><path d="M5 19c0-9 5-14 15-15-1 10-6 15-15 15Z" /><path d="M5 19 13 11" /></>,
  tree: <><path d="M12 3 6 11h3l-4 6h14l-4-6h3l-6-8Z" /><path d="M12 17v4" /></>,
  flower: <><circle cx="12" cy="9" r="2.2" /><path d="M12 6.8c0-2 1-3.8 0-3.8s-0 1.8 0 3.8M14.2 9c2 0 3.8 1 3.8 0s-1.8 0-3.8 0M12 11.2c0 2-1 3.8 0 3.8s0-1.8 0-3.8M9.8 9C7.8 9 6 10 6 9s1.8 0 3.8 0" /><path d="M12 15v6M12 18c2-2 4-2 5-2" /></>,
  mushroom: <><path d="M4 12a8 7 0 0 1 16 0H4Z" /><path d="M10 12v7a2 2 0 0 0 4 0v-7" /></>,
  flame: <path d="M12 3c1 4 5 5 5 10a5 5 0 0 1-10 0c0-3 2-4 2-6 2 1 3 3 3 5 1-2 0-5 0-9Z" />,
};

export type IconName = keyof typeof PATHS;

export default function Icon({ name, size = 18, label, className }: { name: string; size?: number; label?: string; className?: string }) {
  return (
    <svg className={`icon ${className ?? ""}`} width={size} height={size} viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round"
      aria-hidden={label ? undefined : true} role={label ? "img" : undefined} aria-label={label}>
      {PATHS[name] ?? PATHS.sparkles}
    </svg>
  );
}

export const KIND_ICON: Record<string, string> = {
  country: "flag", settlement: "home", figure: "person", dynasty: "crown", event: "scroll", landmark: "temple",
  culture: "users", religion: "sparkles", feature: "mountain", world: "globe", province: "map", faction: "flag",
  species: "paw", force: "shield", installation: "castle", equipment: "gear", firm: "coins", person: "person", family: "home",
};
