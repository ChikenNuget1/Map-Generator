import { useMemo, useState } from "react";
import { BaseMode, ELEV, PRECIP, RGB, TEMP, regionColour } from "../map/render";
import { rgb } from "../world";
import { EntityLink, useNav } from "./common";
import Icon from "./icons";

const TITLES: Record<BaseMode, string> = {
  political: "Political map", physical: "Landscapes", culture: "Peoples", religion: "Faiths",
  elevation: "Elevation", temperature: "Average temperature", precipitation: "Yearly rainfall",
};

function rampCss(stops: [number, RGB][]) {
  const lo = stops[0][0], hi = stops[stops.length - 1][0];
  return `linear-gradient(90deg, ${stops.map(([v, c]) => `${rgb(...c)} ${((v - lo) / (hi - lo)) * 100}%`).join(", ")})`;
}

function Ramp({ stops, unit, ticks }: { stops: [number, RGB][]; unit: string; ticks: number[] }) {
  return (
    <>
      <div className="legend-ramp" style={{ background: rampCss(stops) }} aria-hidden="true" />
      <div className="legend-ticks">{ticks.map((t) => <span key={t}>{t.toLocaleString()}{unit}</span>)}</div>
    </>
  );
}

export default function Legend({ mode }: { mode: BaseMode }) {
  const { idx } = useNav();
  // on a phone the legend starts folded so the map stays visible
  const [open, setOpen] = useState(() => typeof window === "undefined" || window.innerWidth > 760);
  const [symbols, setSymbols] = useState(false);

  const biomes = useMemo(() => {
    const counts = new Map<number, number>();
    idx.p.map.biome.forEach((b, i) => { if (idx.p.map.water[i] === 0) counts.set(b, (counts.get(b) || 0) + 1); });
    return [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 10).map(([b]) => idx.p.biomes[b]);
  }, [idx]);

  const regions = useMemo(() => {
    if (mode !== "culture" && mode !== "religion") return [];
    const counts = new Map<number, number>();
    for (const s of idx.p.entities.settlements) {
      if (s.ruined !== null) continue;
      const k = mode === "culture" ? s.culture : s.religion;
      counts.set(k, (counts.get(k) || 0) + 1);
    }
    return [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 12).map(([id]) => id);
  }, [idx, mode]);

  return (
    <section className="legend floating" aria-label="Map legend">
      <div className="legend-head">
        <span>{TITLES[mode]}</span>
        <button className="icon-btn" aria-expanded={open} aria-label={open ? "Collapse legend" : "Expand legend"} onClick={() => setOpen(!open)}>
          <Icon name="chevronDown" size={16} className={open ? "" : "rot"} />
        </button>
      </div>
      {open && (
        <>
          {mode === "political" && <div className="muted small" style={{ marginTop: 4 }}>Click a country to read its profile. Pale land is unclaimed.</div>}
          {mode === "physical" && (
            <div className="legend-items">
              {biomes.map((b) => (
                <div className="legend-item" key={b.id}><span className="legend-swatch" style={{ background: b.color }} /><span>{b.name}</span></div>
              ))}
            </div>
          )}
          {(mode === "culture" || mode === "religion") && (
            <div className="legend-items">
              {regions.map((id) => (
                <div className="legend-item" key={id}>
                  <span className="legend-swatch" style={{ background: rgb(...regionColour(mode, id)) }} />
                  <EntityLink kind={mode} id={id} />
                </div>
              ))}
            </div>
          )}
          {mode === "elevation" && <Ramp stops={ELEV} unit=" m" ticks={[0, 1500, 3000, 5000]} />}
          {mode === "temperature" && <Ramp stops={TEMP} unit=" °C" ticks={[-18, -2, 10, 20, 30]} />}
          {mode === "precipitation" && <Ramp stops={PRECIP} unit=" mm" ticks={[0, 900, 1800, 3200]} />}
          <button className="text-btn" style={{ marginTop: 8 }} aria-expanded={symbols} onClick={() => setSymbols(!symbols)}>
            {symbols ? "Hide map symbols" : "Show map symbols"}
          </button>
          {symbols && (
            <div className="legend-symbols">
              <div className="legend-item"><svg width="16" height="16" viewBox="0 0 16 16"><polygon points="8,0.8 10,6 15.5,6.2 11.2,9.6 12.7,15 8,11.8 3.3,15 4.8,9.6 0.5,6.2 6,6" fill="#b23a26" stroke="#fff" /></svg><span>Capital</span></div>
              <div className="legend-item"><svg width="16" height="16" viewBox="0 0 16 16"><circle cx="8" cy="8" r="5" fill="#fffaf0" stroke="#2a231d" strokeWidth="2" /><circle cx="8" cy="8" r="1.8" fill="#2a231d" /></svg><span>City</span></div>
              <div className="legend-item"><svg width="16" height="16" viewBox="0 0 16 16"><circle cx="8" cy="8" r="3.4" fill="#2a231d" stroke="#fff" /></svg><span>Town or village</span></div>
              <div className="legend-item"><svg width="16" height="16" viewBox="0 0 16 16"><path d="M4 4l8 8M12 4l-8 8" stroke="#6d5644" strokeWidth="2" /></svg><span>Ruins</span></div>
              <div className="legend-item"><svg width="16" height="16" viewBox="0 0 16 16"><path d="M1 8h14" stroke="#3e2a1e" strokeWidth="1.6" /></svg><span>Border</span></div>
              <div className="legend-item"><svg width="16" height="16" viewBox="0 0 16 16"><path d="M1 8h14" stroke="#4a7aa8" strokeWidth="2.4" /></svg><span>River</span></div>
              <div className="legend-item"><svg width="16" height="16" viewBox="0 0 16 16"><path d="M1 8h14" stroke="#8a6a52" strokeWidth="1.2" strokeDasharray="4 2.5" /></svg><span>Province border (today)</span></div>
              <div className="legend-item"><svg width="16" height="16" viewBox="0 0 16 16"><path d="M1 8h14" stroke="#7a4e2e" strokeWidth="1.6" /></svg><span>Road</span></div>
              <div className="legend-item"><svg width="16" height="16" viewBox="0 0 16 16"><path d="M1 8h14" stroke="#7a4e2e" strokeWidth="1" strokeDasharray="3 3" /></svg><span>Track</span></div>
              <div className="legend-item"><svg width="16" height="16" viewBox="0 0 16 16"><path d="M1 8h14" stroke="#221e1c" strokeWidth="3" /><path d="M1 8h14" stroke="#fffaf0" strokeWidth="1.2" strokeDasharray="3 3" /></svg><span>Railway</span></div>
              <div className="legend-item"><svg width="16" height="16" viewBox="0 0 16 16"><path d="M1 8h14" stroke="#c48010" strokeWidth="2" strokeDasharray="4 2" /></svg><span>Trade route</span></div>
            </div>
          )}
        </>
      )}
    </section>
  );
}
