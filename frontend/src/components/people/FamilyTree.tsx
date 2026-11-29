// A family's genealogy: the line of descent generation by generation, or the full tree of every recorded member.
import { useMemo, useState } from "react";
import type { Family, Person } from "../../types";
import { EntityLink, useNav } from "../common";
import Icon from "../icons";
import { titleOf } from "./labels";

function useRulers() {
  const { idx } = useNav();
  return useMemo(() => {
    const s = new Set<number>();
    for (const c of idx.p.entities.countries) for (const r of c.rulers) s.add(r[0]);
    return s;
  }, [idx]);
}

export function PersonChip({ p, rulers, showFamily }: { p: Person; rulers: Set<number>; showFamily?: boolean }) {
  const { idx } = useNav();
  const ruled = p.figure >= 0 && rulers.has(p.figure);
  const t = p.title && p.title !== "monarch" ? titleOf(p) : "";
  return (
    <span className={`ft-person ${p.died === null ? "alive" : ""}`}>
      {ruled && <Icon name="crown" size={13} className="ft-crown" />}
      <EntityLink kind="person" id={p.id} />
      <span className="muted small"> {p.died === null ? `b. ${p.born}` : `${p.born}–${p.died}`}</span>
      {t && <span className="ft-title small">{t}</span>}
      {showFamily && p.family >= 0 && <span className="muted small"> of <EntityLink kind="family" id={p.family} /></span>}
    </span>
  );
}

function Spouses({ p, fam, rulers }: { p: Person; fam: Family; rulers: Set<number> }) {
  const { idx } = useNav();
  if (!p.spouses.length) return null;
  return (
    <div className="ft-spouses small">
      {p.spouses.map(([s, y, ev]) => {
        const q = idx.person(s);
        if (!q) return null;
        return (
          <div key={s}><span aria-hidden="true" className="ft-ring">⚭</span> <PersonChip p={q} rulers={rulers} showFamily={q.family !== fam.id} />
            <span className="muted"> · {y}</span>{ev >= 0 && <> · <EntityLink kind="event" id={ev} /></>}</div>
        );
      })}
    </div>
  );
}

export default function FamilyTree({ fam }: { fam: Family }) {
  const { idx } = useNav();
  const rulers = useRulers();
  const members = useMemo(() => new Set(fam.members), [fam]);
  const [mode, setMode] = useState<"line" | "tree">(fam.members.length > 24 ? "line" : "tree");
  const P = (id: number) => idx.person(id)!;
  const kidsIn = (id: number) => idx.children(id).filter((c) => members.has(c.id));
  // which people have the main line among their descendants
  const lineOf = useMemo(() => {
    const memo = new Map<number, boolean>();
    const has = (id: number): boolean => {
      if (memo.has(id)) return memo.get(id)!;
      memo.set(id, false);
      const p = P(id);
      const v = p.main_line || kidsIn(id).some((c) => has(c.id));
      memo.set(id, v);
      return v;
    };
    fam.members.forEach(has);
    return memo;
  }, [fam, idx]);
  const roots = fam.members.map(P).filter((p) => !members.has(p.father) && !members.has(p.mother))
    .sort((a, b) => a.born - b.born);

  if (!roots.length) return <p className="muted">No genealogy recorded.</p>;

  // ---- the line of descent: follow the child through whom the line continues
  const line: Person[] = [];
  let cur: Person | undefined = roots.find((r) => lineOf.get(r.id)) ?? roots[0];
  const guard = new Set<number>();
  while (cur && !guard.has(cur.id)) {
    guard.add(cur.id);
    line.push(cur);
    const kids = kidsIn(cur.id);
    cur = kids.find((k) => k.main_line && lineOf.get(k.id)) ?? kids.find((k) => lineOf.get(k.id));
  }

  const node = (p: Person, depth: number): JSX.Element => {
    const kids = kidsIn(p.id);
    const open = depth < 3 || lineOf.get(p.id) || p.died === null;
    return (
      <li key={p.id}>
        <div className={`ft-node ${p.main_line ? "line" : ""}`}>
          <PersonChip p={p} rulers={rulers} />
          <Spouses p={p} fam={fam} rulers={rulers} />
          {p.issue > 0 && <div className="muted small">and {p.issue} other children, named in no record</div>}
        </div>
        {kids.length > 0 && (open
          ? <ul>{kids.map((k) => node(k, depth + 1))}</ul>
          : <details className="ft-more"><summary className="small">{kids.length} {kids.length === 1 ? "child" : "children"}</summary>
            <ul>{kids.map((k) => node(k, depth + 1))}</ul></details>)}
      </li>
    );
  };

  return (
    <div className="family-tree">
      <div className="segmented small-seg" role="radiogroup" aria-label="Genealogy view">
        <button role="radio" aria-checked={mode === "line"} onClick={() => setMode("line")}>Line of descent</button>
        <button role="radio" aria-checked={mode === "tree"} onClick={() => setMode("tree")}>Full tree ({fam.members.length})</button>
      </div>
      {mode === "line" ? (
        <ol className="ft-line">
          {line.map((p, i) => {
            const next = line[i + 1];
            const others = kidsIn(p.id).filter((k) => k.id !== next?.id);
            return (
              <li key={p.id} className={p.died === null ? "alive" : ""}>
                <span className="ft-gen small muted">{i === 0 ? "Founder" : `Gen. ${i + 1}`}</span>
                <div>
                  <PersonChip p={p} rulers={rulers} />
                  <Spouses p={p} fam={fam} rulers={rulers} />
                  {others.length > 0 && (
                    <div className="small ft-sibs">
                      <span className="muted">{next ? "Also: " : "Children: "}</span>
                      {others.map((k, j) => <span key={k.id}>{j ? ", " : ""}<EntityLink kind="person" id={k.id} />
                        <span className="muted"> ({k.died === null ? `b. ${k.born}` : `${k.born}–${k.died}`})</span></span>)}
                    </div>
                  )}
                  {p.issue > 0 && <div className="muted small">and {p.issue} other children, named in no record</div>}
                </div>
              </li>
            );
          })}
        </ol>
      ) : (
        <div className="ft-tree-wrap" tabIndex={0} aria-label="Family tree">
          <ul className="ft-tree">{roots.map((r) => node(r, 0))}</ul>
        </div>
      )}
    </div>
  );
}
