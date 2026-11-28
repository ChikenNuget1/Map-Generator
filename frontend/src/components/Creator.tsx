import { useEffect, useState } from "react";
import { api } from "../api";
import type { Meta, Parameter, WorldListItem } from "../types";
import { fmtPop } from "../world";

interface Props { meta: Meta; onOpen: (id: string) => void }

export default function Creator({ meta, onOpen }: Props) {
  const [config, setConfig] = useState<Record<string, any>>({ ...meta.defaults, name: "", seed: Math.floor(Math.random() * 1e6) });
  const [worlds, setWorlds] = useState<WorldListItem[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const refresh = () => api.list().then(setWorlds).catch(() => setWorlds([]));
  useEffect(() => { refresh(); }, []);

  const set = (k: string, v: unknown) => setConfig((c) => ({ ...c, [k]: v }));
  const groups = [...new Set(meta.parameters.map((p) => p.group))];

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

  return (
    <div className="creator">
      <div className="creator-intro">
        <h1>Worldbuilding Atlas</h1>
        <p>
          Generate a world with geography, peoples, states and a recorded past, then explore it as an atlas.
          Everything you see is derived from the same structured data: borders come from treaties, cities from
          their sites, rivalries from wars that actually happened.
        </p>
        {meta.llm.available
          ? <p className="muted small">AI prose is enabled ({meta.llm.model}); it is optional and always checked against the data.</p>
          : <p className="muted small">AI prose is off (no API key configured). Every description is still generated from the data.</p>}
      </div>

      <div className="creator-grid">
        <div className="panel">
          <h2>Create a world</h2>
          <div className="form-row">
            <label>Name<input value={config.name} placeholder="Leave blank for a default" onChange={(e) => set("name", e.target.value)} /></label>
            <label>Seed
              <span className="seed-row">
                <input type="number" value={config.seed} onChange={(e) => set("seed", Number(e.target.value))} />
                <button type="button" onClick={() => set("seed", Math.floor(Math.random() * 1e9))} title="Random seed">⟳</button>
              </span>
            </label>
          </div>
          {groups.map((g) => (
            <fieldset key={g}>
              <legend>{g}</legend>
              {meta.parameters.filter((p) => p.group === g).map((p) => (
                <Field key={p.key} p={p} value={config[p.key]} onChange={(v) => set(p.key, v)} meta={meta} />
              ))}
            </fieldset>
          ))}
          {error && <div className="error">{error}</div>}
          <button className="primary" disabled={busy || !(config.inspirations || []).length} onClick={generate}>
            {busy ? "Generating geography, peoples and history…" : "Generate world"}
          </button>
        </div>

        <div className="panel">
          <h2>Saved worlds</h2>
          {worlds.length === 0 && <p className="muted">No worlds yet.</p>}
          <ul className="world-list">
            {worlds.map((w) => (
              <li key={w.id}>
                <a onClick={() => onOpen(w.id)}><b>{w.name}</b></a>
                <span className="muted small">
                  {meta.settings[w.setting]?.label ?? w.setting} · seed {w.seed} · {w.summary.countries} countries ·
                  {" "}{fmtPop(w.summary.population || 0)} people · year {w.summary.present_year} {w.summary.calendar}
                </span>
                <button className="icon" title="Delete world" onClick={async () => {
                  if (confirm(`Delete "${w.name}" permanently?`)) { await api.remove(w.id); refresh(); }
                }}>✕</button>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

function Field({ p, value, onChange, meta }: { p: Parameter; value: any; onChange: (v: any) => void; meta: Meta }) {
  if (p.type === "select") {
    const opt = p.options?.find((o) => o.value === value);
    return (
      <label className="field">{p.label}
        <select value={value} onChange={(e) => onChange(e.target.value)}>
          {p.options?.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </select>
        {(opt?.help || p.help) && <span className="help">{opt?.help || p.help}</span>}
      </label>
    );
  }
  if (p.type === "multiselect") {
    const selected: string[] = value || [];
    return (
      <div className="field">
        <span>{p.label}</span>
        {Object.entries(meta.inspiration_groups).map(([group, keys]) => (
          <div key={group} className="chip-group">
            <span className="chip-group-label">{group}</span>
            {keys.map((k) => {
              const o = p.options?.find((x) => x.value === k);
              const on = selected.includes(k);
              return (
                <button key={k} type="button" className={`toggle ${on ? "on" : ""}`}
                  onClick={() => onChange(on ? selected.filter((x) => x !== k) : [...selected, k])}>
                  {o?.label.replace("-inspired", "") ?? k}
                </button>
              );
            })}
          </div>
        ))}
        {p.help && <span className="help">{p.help}</span>}
      </div>
    );
  }
  if (p.type === "int") {
    return (
      <label className="field">{p.label}
        <input type="number" min={p.min} max={p.max} value={value} onChange={(e) => onChange(Number(e.target.value))} />
        {p.help && <span className="help">{p.help}</span>}
      </label>
    );
  }
  return (
    <label className="field">{p.label} <span className="muted">{Number(value).toFixed(2)}</span>
      <input type="range" min={p.min} max={p.max} step={p.step} value={value} onChange={(e) => onChange(Number(e.target.value))} />
      {p.help && <span className="help">{p.help}</span>}
    </label>
  );
}
