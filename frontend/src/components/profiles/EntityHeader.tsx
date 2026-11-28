import { ReactNode, useEffect, useState } from "react";
import { api, LoreResult } from "../../api";
import { RichText, useNav } from "../common";
import Icon, { KIND_ICON } from "../icons";

interface Props {
  kind: string;
  id: number;
  name: string;
  kindLabel?: string;
  subtitle?: ReactNode;
  badge?: ReactNode;
  notes?: string;
  lore?: boolean;
}

/** Profile header with rename, user notes and (optional) LLM-written prose. */
export default function EntityHeader({ kind, id, name, kindLabel, subtitle, badge, notes, lore }: Props) {
  const { worldId, refresh, llm } = useNav();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(name);
  const [noteDraft, setNoteDraft] = useState(notes || "");
  const [showNotes, setShowNotes] = useState(!!notes);

  useEffect(() => {
    setDraft(name);
    setNoteDraft(notes || "");
    setShowNotes(!!notes);
    setEditing(false);
  }, [kind, id, name, notes]);

  const save = async (data: { name?: string; notes?: string }) => {
    await api.edit(worldId, kind, id, data);
    refresh();
  };

  return (
    <header>
      <div className="entity-kind"><Icon name={KIND_ICON[kind] || "sparkles"} size={14} />{kindLabel ?? kind}</div>
      <div className="entity-title-row">
        {badge}
        {editing ? (
          <form onSubmit={(e) => { e.preventDefault(); save({ name: draft }); setEditing(false); }} className="rename">
            <input autoFocus value={draft} onChange={(e) => setDraft(e.target.value)} aria-label="New name" />
            <button className="btn btn-primary" type="submit">Save</button>
            <button className="btn" type="button" onClick={() => { save({ name: "" }); setEditing(false); }} title="Restore the generated name">Reset</button>
          </form>
        ) : (
          <h2 className="entity-title"><RichText text={name} /></h2>
        )}
        <div className="entity-actions">
          {!editing && <button className="icon-btn" title="Rename" aria-label="Rename" onClick={() => setEditing(true)}><Icon name="pencil" size={17} /></button>}
          <button className="icon-btn" title="Your notes" aria-label="Your notes" aria-pressed={showNotes} onClick={() => setShowNotes(!showNotes)}><Icon name="note" size={17} /></button>
        </div>
      </div>
      {subtitle && <div className="entity-subtitle">{subtitle}</div>}
      {showNotes && (
        <div className="notes">
          <textarea placeholder="Your notes — saved with the world" value={noteDraft} aria-label="Your notes"
            onChange={(e) => setNoteDraft(e.target.value)} onBlur={() => noteDraft !== (notes || "") && save({ notes: noteDraft })} />
        </div>
      )}
      {lore && llm && <LorePanel kind={kind} id={id} />}
    </header>
  );
}

function LorePanel({ kind, id }: { kind: string; id: number }) {
  const { worldId } = useNav();
  const [state, setState] = useState<{ loading: boolean; result: LoreResult | null; error: string }>({ loading: false, result: null, error: "" });

  useEffect(() => {
    let alive = true;
    setState({ loading: false, result: null, error: "" });
    api.lore(worldId, kind, id).then((r) => alive && r.cached && setState({ loading: false, result: r.cached, error: "" })).catch(() => {});
    return () => { alive = false; };
  }, [worldId, kind, id]);

  const run = async () => {
    setState({ loading: true, result: null, error: "" });
    try {
      setState({ loading: false, result: await api.makeLore(worldId, kind, id), error: "" });
    } catch (e) {
      setState({ loading: false, result: null, error: (e as Error).message });
    }
  };

  const r = state.result;
  return (
    <div className="lore">
      {!r && (
        <button className="btn" disabled={state.loading} onClick={run}>
          <Icon name="feather" size={16} />{state.loading ? "Writing from the facts…" : "Write an encyclopedia entry"}
        </button>
      )}
      {state.error && <div className="error" role="alert">{state.error}</div>}
      {r && (
        <div className="lore-text">
          <div className={`lore-check ${r.report.ok ? "ok" : "warn"}`}>
            <Icon name={r.report.ok ? "check" : "alert"} size={15} />
            {r.report.ok ? "Consistent with the world data" : "Some statements could not be matched to the data"}
            {!r.report.ok && (
              <span className="muted">
                {r.report.unknown_entities.length > 0 && ` · unknown: ${r.report.unknown_entities.join(", ")}`}
                {r.report.unsupported_numbers.length > 0 && ` · numbers: ${r.report.unsupported_numbers.join(", ")}`}
                {r.report.unrecognised_names.length > 0 && ` · names: ${r.report.unrecognised_names.join(", ")}`}
              </span>
            )}
            <button className="text-btn" onClick={run}>Rewrite</button>
          </div>
          {r.text.split(/\n\n+/).map((para, i) => <p key={i}><RichText text={para} /></p>)}
          <div className="muted small">Written by {r.model} from this entry's facts. The data shown elsewhere remains authoritative.</div>
        </div>
      )}
    </div>
  );
}
