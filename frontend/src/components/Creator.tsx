import { ReactNode, useEffect, useState } from "react";
import { api } from "../api";
import type { Meta, Parameter, WorldListItem } from "../types";
import { fmtPop } from "../world";
import Icon from "./icons";

interface Props { meta: Meta; onOpen: (id: string) => void; theme: string; onToggleTheme: () => void }

function qualitative(v: number): string {
  return v < 0.2 ? "Very low" : v < 0.4 ? "Low" : v < 0.6 ? "Moderate" : v < 0.8 ? "High" : "Very high";
}

function randomConfig(meta: Meta): Record<string, unknown> {
  const pick = <T,>(xs: T[]) => xs[Math.floor(Math.random() * xs.length)];
  const settings = Object.keys(meta.settings);
  const insp = Object.values(meta.inspiration_groups).flat();
  const chosen = new Set<string>();
  const n = 1 + Math.floor(Math.random() * 3);
  while (chosen.size < n) chosen.add(pick(insp));
  return {
    setting: pick(settings), inspirations: [...chosen], continents: 1 + Math.floor(Math.random() * 5),
    countries: 6 + Math.floor(Math.random() * 15), ocean: Math.round((0.45 + Math.random() * 0.3) * 20) / 20,
    climate: pick(["cold", "temperate", "warm", "varied"]), blending: Math.round(Math.random() * 10) / 20,
    geo_diversity: Math.round((0.3 + Math.random() * 0.6) * 20) / 20, seed: Math.floor(Math.random() * 1e9), name: "",
  };
}

export default function Creator({ meta, onOpen, theme, onToggleTheme }: Props) {
  const [config, setConfig] = useState<Record<string, any>>({ ...meta.defaults, name: "", seed: Math.floor(Math.random() * 1e6) });
  const [worlds, setWorlds] = useState<WorldListItem[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const refresh = () => api.list().then(setWorlds).catch(() => setWorlds([]));
  useEffect(() => { refresh(); document.title = "Worldbuilding Atlas"; }, []);

  const set = (k: string, v: unknown) => setConfig((c) => ({ ...c, [k]: v }));
  const param = (key: string) => meta.parameters.find((p) => p.key === key)!;
  const settingYears = meta.settings[config.setting]?.years ?? 900;
  const years = Math.round((settingYears * config.history_depth) / 10) * 10;

  const generate = async () => {
    setBusy(true);
    setError("");
    try {
      const cfg = { ...config };
      if (!cfg.name) delete cfg.name;
      const r = await api.create(cfg);
      onOpen(r.id);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  };

  const inspLabel = (k: string) => param("inspirations").options?.find((o) => o.value === k)?.label.replace("-inspired", "") ?? k;

  return (
    <div className="creator">
      <header className="creator-top">
        <span className="logo">Worldbuilding Atlas</span>
        <button className="icon-btn" onClick={onToggleTheme} aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}>
          <Icon name={theme === "dark" ? "sun" : "moon"} />
        </button>
      </header>
      <main>
      <section className="creator-hero">
        <h1>Generate a world that existed long before you found it.</h1>
        <p>Mountains shape rivers, rivers place cities, cities found kingdoms, and kingdoms leave a recorded past
          of wars, treaties and grudges you can explore as an atlas.</p>
      </section>

      <div className="creator-grid">
        <div>
          <Step n={1} title="Setting" hint="The age and flavour of the world.">
            <div className="setting-grid" role="radiogroup" aria-label="Setting" onKeyDown={(e) => {
              // arrow keys move the choice, as in any group of radio buttons
              const keys = Object.keys(meta.settings);
              const i = keys.indexOf(config.setting);
              const d = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0;
              if (!d) return;
              e.preventDefault();
              const next = keys[(i + d + keys.length) % keys.length];
              set("setting", next);
              (e.currentTarget.querySelector(`[data-setting="${next}"]`) as HTMLElement | null)?.focus();
            }}>
              {Object.entries(meta.settings).map(([k, s]) => (
                <button key={k} type="button" className="setting-card" role="radio" aria-checked={config.setting === k} data-setting={k}
                  tabIndex={config.setting === k ? 0 : -1} onClick={() => set("setting", k)}>
                  <b>{s.label}</b>
                  <span>{s.description}</span>
                </button>
              ))}
            </div>
          </Step>

          <Step n={2} title="Peoples" hint="Cultural inspirations for names, architecture and faiths. Pick one or several.">
            {Object.entries(meta.inspiration_groups).map(([group, keys]) => (
              <div className="insp-group" key={group}>
                <span className="insp-group-label">{group}</span>
                <div className="insp-chips">
                  {keys.map((k) => {
                    const on = (config.inspirations || []).includes(k);
                    return (
                      <button key={k} type="button" className="toggle-chip" aria-pressed={on}
                        onClick={() => set("inspirations", on ? config.inspirations.filter((x: string) => x !== k) : [...config.inspirations, k])}>
                        {on && <Icon name="check" size={14} />}{inspLabel(k)}
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
            {!(config.inspirations || []).length && <p className="error" role="alert">Choose at least one inspiration.</p>}
            <div className="field-grid" style={{ marginTop: 14 }}>
              <Slider p={param("blending")} value={config.blending} onChange={(v) => set("blending", v)}
                display={config.blending < 0.15 ? "Rare" : config.blending < 0.45 ? "Occasional" : "Frequent"} />
            </div>
          </Step>

          <Step n={3} title="The land" hint="Size, shape and climate.">
            <div className="field-grid">
              <Field label="World size">
                <Segmented value={config.size} options={param("size").options!.map((o) => ({ value: o.value, label: o.label.split(" ")[0] }))} onChange={(v) => set("size", v)} label="World size" />
              </Field>
              <Field label="Continents"><Stepper value={config.continents} min={1} max={8} onChange={(v) => set("continents", v)} label="Continents" /></Field>
              <Slider p={param("ocean")} value={config.ocean} onChange={(v) => set("ocean", v)} display={`${Math.round(config.ocean * 100)}% water`} />
              <Field label="Climate">
                <Segmented value={config.climate} options={param("climate").options!.map((o) => ({ value: o.value, label: o.label }))} onChange={(v) => set("climate", v)} label="Climate" />
              </Field>
              <Slider p={param("geo_diversity")} value={config.geo_diversity} onChange={(v) => set("geo_diversity", v)} display={qualitative(config.geo_diversity)} />
            </div>
          </Step>

          <Step n={4} title="History and politics" hint="How crowded, old and turbulent the world is.">
            <div className="field-grid">
              <Field label="Countries today" help={param("countries").help}>
                <Stepper value={config.countries} min={2} max={40} onChange={(v) => set("countries", v)} label="Countries" />
              </Field>
              <Field label="Settlements"><Stepper value={config.settlements} min={30} max={700} step={10} onChange={(v) => set("settlements", v)} label="Settlements" /></Field>
              <Slider p={param("history_depth")} value={config.history_depth} onChange={(v) => set("history_depth", v)} display={`about ${years} years`} />
              <Slider p={param("political_complexity")} value={config.political_complexity} onChange={(v) => set("political_complexity", v)} display={qualitative(config.political_complexity)} />
              <Slider p={param("economic_complexity")} value={config.economic_complexity} onChange={(v) => set("economic_complexity", v)} display={qualitative(config.economic_complexity)} />
              <Slider p={param("pop_concentration")} value={config.pop_concentration} onChange={(v) => set("pop_concentration", v)} display={qualitative(config.pop_concentration)} />
              <Slider p={param("detail")} value={config.detail} onChange={(v) => set("detail", v)} display={qualitative(config.detail)} />
            </div>
          </Step>
        </div>

        <aside className="sidebar-sticky">
          <div className="card summary-card">
            <h3>Your world</h3>
            <div className="field" style={{ marginBottom: 10 }}>
              <label className="field-label" htmlFor="world-name">Name</label>
              <input id="world-name" type="text" value={config.name} placeholder="Leave blank to name it later" onChange={(e) => set("name", e.target.value)} />
            </div>
            <div className="field" style={{ marginBottom: 12 }}>
              <label className="field-label" htmlFor="world-seed">Seed <span className="help">same seed, same world</span></label>
              <div className="seed-row">
                <input id="world-seed" type="number" value={config.seed} onChange={(e) => set("seed", Number(e.target.value))} />
                <button className="btn" type="button" onClick={() => set("seed", Math.floor(Math.random() * 1e9))} aria-label="Random seed" title="Random seed"><Icon name="dice" size={16} /></button>
              </div>
            </div>
            <ul className="summary-list">
              <li><span>Setting</span><span>{meta.settings[config.setting]?.label}</span></li>
              <li><span>Peoples</span><span>{(config.inspirations || []).map(inspLabel).join(", ") || "—"}</span></li>
              <li><span>Land</span><span>{config.size}, {config.continents} continent{config.continents > 1 ? "s" : ""}</span></li>
              <li><span>History</span><span>~{years} years, ~{config.countries} states</span></li>
            </ul>
            {error && <div className="error" role="alert">{error}</div>}
            <button className="btn btn-primary btn-lg" style={{ width: "100%" }} disabled={busy || !(config.inspirations || []).length} onClick={generate}>
              Generate world
            </button>
            <button className="btn btn-ghost" style={{ width: "100%", marginTop: 6 }} onClick={() => setConfig((c) => ({ ...c, ...randomConfig(meta) }))}>
              Surprise me with settings
            </button>
            <p className="help" style={{ marginTop: 8 }}>
              {meta.llm.available ? `Optional AI prose is on (${meta.llm.model}) and is checked against the data.` : "Every description is written from the world's data; no AI service is needed."}
            </p>
          </div>

          <div className="card summary-card">
            <h3>Your worlds</h3>
            {worlds.length === 0 && <p className="muted small">Worlds you generate are saved here.</p>}
            <div className="world-cards">
              {worlds.map((w) => (
                <div key={w.id} className="world-card card">
                  <button className="open" onClick={() => onOpen(w.id)}>{w.name}</button>
                  <span className="meta">{meta.settings[w.setting]?.label ?? w.setting} · {w.summary.countries} states · {fmtPop(w.summary.population || 0)} people · {w.summary.present_year} {w.summary.calendar}</span>
                  <button className="icon-btn" aria-label={`Delete ${w.name}`} title="Delete" onClick={async () => {
                    if (confirm(`Delete "${w.name}" permanently? This cannot be undone.`)) { await api.remove(w.id); refresh(); }
                  }}><Icon name="trash" size={16} /></button>
                </div>
              ))}
            </div>
          </div>
        </aside>
      </div>
      </main>

      {busy && (
        <div className="generating" role="status" aria-live="polite">
          <div className="card generating-card">
            <Icon name="globe" size={64} className="globe-spin" />
            <h2>Building your world</h2>
            <p className="muted">Raising land, settling peoples and playing out about {years} years of history. This takes a few seconds.</p>
          </div>
        </div>
      )}
    </div>
  );
}

function Step({ n, title, hint, children }: { n: number; title: string; hint: string; children: ReactNode }) {
  return (
    <section className="card step" aria-labelledby={`step-${n}`}>
      <div className="step-head">
        <span className="step-num" aria-hidden="true">{n}</span>
        <div><h2 id={`step-${n}`}>{title}</h2><p>{hint}</p></div>
      </div>
      {children}
    </section>
  );
}

function Field({ label, help, children }: { label: string; help?: string; children: ReactNode }) {
  return (
    <div className="field" role="group" aria-label={label}>
      <span className="field-label">{label}</span>
      {children}
      {help && <span className="help">{help}</span>}
    </div>
  );
}

function Slider({ p, value, onChange, display }: { p: Parameter; value: number; onChange: (v: number) => void; display: string }) {
  const id = `f-${p.key}`;
  return (
    <div className="field">
      <label className="field-label" htmlFor={id}>{p.label}<span className="field-value">{display}</span></label>
      <input id={id} type="range" min={p.min} max={p.max} step={p.step} value={value} aria-valuetext={display}
        onChange={(e) => onChange(Number(e.target.value))} />
      {p.help && <span className="help">{p.help}</span>}
    </div>
  );
}

function Stepper({ value, min, max, step = 1, onChange, label }: { value: number; min: number; max: number; step?: number; onChange: (v: number) => void; label: string }) {
  const clamp = (v: number) => Math.max(min, Math.min(max, v));
  return (
    <div className="stepper">
      <button type="button" aria-label={`Fewer ${label.toLowerCase()}`} onClick={() => onChange(clamp(value - step))}><Icon name="minus" size={16} /></button>
      <input type="number" value={value} min={min} max={max} aria-label={label} onChange={(e) => onChange(clamp(Number(e.target.value)))} />
      <button type="button" aria-label={`More ${label.toLowerCase()}`} onClick={() => onChange(clamp(value + step))}><Icon name="plus" size={16} /></button>
    </div>
  );
}

function Segmented({ value, options, onChange, label }: { value: string; options: { value: string; label: string }[]; onChange: (v: string) => void; label: string }) {
  return (
    <div className="segmented" role="radiogroup" aria-label={label}>
      {options.map((o) => (
        <button key={o.value} type="button" role="radio" aria-checked={value === o.value} onClick={() => onChange(o.value)}>{o.label}</button>
      ))}
    </div>
  );
}
