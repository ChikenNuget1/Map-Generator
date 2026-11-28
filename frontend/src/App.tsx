import { useEffect, useState } from "react";
import { api } from "./api";
import Atlas from "./components/Atlas";
import Creator from "./components/Creator";
import Icon from "./components/icons";
import type { Meta } from "./types";

function worldFromHash(): string | null {
  const m = window.location.hash.match(/^#\/world\/(\w+)/);
  return m ? m[1] : null;
}

function initialTheme(): string {
  try {
    const saved = localStorage.getItem("atlas.theme");
    if (saved === "light" || saved === "dark") return saved;
  } catch {
    /* storage unavailable */
  }
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export default function App() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [error, setError] = useState("");
  const [worldId, setWorldId] = useState<string | null>(worldFromHash());
  const [theme, setTheme] = useState(initialTheme);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("atlas.theme", theme); } catch { /* storage unavailable */ }
  }, [theme]);

  useEffect(() => {
    api.meta().then(setMeta).catch((e) => setError((e as Error).message));
    const onHash = () => setWorldId(worldFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const toggleTheme = () => setTheme((t) => (t === "dark" ? "light" : "dark"));

  if (error) {
    return (
      <div className="center-message">
        <Icon name="alert" size={36} />
        <span>The atlas can't reach its backend.</span>
        <span className="muted small">Start it from the backend folder with: uvicorn app.main:app --port 8000</span>
        <span className="muted small">({error})</span>
      </div>
    );
  }
  if (!meta) return <div className="center-message"><Icon name="globe" size={40} className="globe-spin" />Loading…</div>;
  if (worldId) {
    return <Atlas key={worldId} worldId={worldId} meta={meta} theme={theme} onToggleTheme={toggleTheme}
      onExit={() => { window.location.hash = ""; }} />;
  }
  return <Creator meta={meta} theme={theme} onToggleTheme={toggleTheme} onOpen={(id) => { window.location.hash = `#/world/${id}`; }} />;
}
