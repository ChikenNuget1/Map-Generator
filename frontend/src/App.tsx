import { useEffect, useState } from "react";
import { api } from "./api";
import Atlas from "./components/Atlas";
import Creator from "./components/Creator";
import type { Meta } from "./types";

function worldFromHash(): string | null {
  const m = window.location.hash.match(/^#\/world\/(\w+)/);
  return m ? m[1] : null;
}

export default function App() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [error, setError] = useState("");
  const [worldId, setWorldId] = useState<string | null>(worldFromHash());

  useEffect(() => {
    api.meta().then(setMeta).catch((e) => setError(`Cannot reach the backend: ${(e as Error).message}`));
    const onHash = () => setWorldId(worldFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  if (error) return <div className="center-message error">{error}<br /><span className="muted small">Start it with: uvicorn app.main:app --port 8000 (from backend/)</span></div>;
  if (!meta) return <div className="center-message">Loading…</div>;
  if (worldId) return <Atlas key={worldId} worldId={worldId} meta={meta} onExit={() => { window.location.hash = ""; }} />;
  return <Creator meta={meta} onOpen={(id) => { window.location.hash = `#/world/${id}`; }} />;
}
