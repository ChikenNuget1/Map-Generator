import { useEffect, useMemo, useRef, useState } from "react";
import type { Selection } from "../types";
import { WorldIndex, fmtPop, titleCase } from "../world";
import { BaseMode, MapRenderer, Overlays, View } from "./render";

interface Props {
  idx: WorldIndex;
  mode: BaseMode;
  overlays: Overlays;
  year: number;
  selection: Selection;
  onSelect: (s: Selection) => void;
  focus: { x: number; y: number; zoom?: number; nonce: number } | null;
  relationTint: Map<number, string> | null;
  highlightRoute: number;
}

interface Hover { x: number; y: number; cell: number; settlement: number }

export default function MapView({ idx, mode, overlays, year, selection, onSelect, focus, relationTint, highlightRoute }: Props) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const renderer = useMemo(() => new MapRenderer(idx), [idx]);
  const view = useRef<View>({ scale: 0.2, tx: 0, ty: 0 });
  const size = useRef({ w: 800, h: 600, dpr: 1 });
  const drag = useRef<{ x: number; y: number; tx: number; ty: number; moved: boolean } | null>(null);
  const frame = useRef(0);
  const [hover, setHover] = useState<Hover | null>(null);
  const anim = useRef(0);

  const state = useRef({ mode, overlays, year, selection, hover: -1, relationTint, highlightRoute });
  state.current = { mode, overlays, year, selection, hover: hover?.cell ?? -1, relationTint, highlightRoute };

  const draw = () => {
    cancelAnimationFrame(frame.current);
    frame.current = requestAnimationFrame(() => {
      const ctx = canvasRef.current?.getContext("2d");
      if (!ctx) return;
      const st = state.current;
      const sel = st.selection;
      renderer.draw(ctx, size.current.w, size.current.h, size.current.dpr, view.current, {
        mode: st.mode, overlays: st.overlays, year: st.year,
        selectedCountry: sel.kind === "country" ? sel.id : -1,
        selectedSettlement: sel.kind === "settlement" ? sel.id : -1,
        selectedFeature: sel.kind === "feature" ? sel.id : -1,
        highlightRoute: st.highlightRoute, hoverCell: st.hover, relationTint: st.relationTint,
      });
    });
  };

  const fit = () => {
    const { w, h } = size.current;
    const m = idx.p.map;
    const scale = Math.min(w / m.width, h / m.height) * 0.98;
    view.current = { scale, tx: (w - m.width * scale) / 2, ty: (h - m.height * scale) / 2 };
  };

  useEffect(() => {
    const el = wrapRef.current!;
    const ro = new ResizeObserver(() => {
      const rect = el.getBoundingClientRect();
      const dpr = window.devicePixelRatio || 1;
      const first = size.current.w === 800 && size.current.h === 600;
      size.current = { w: rect.width, h: rect.height, dpr };
      const c = canvasRef.current!;
      c.width = Math.round(rect.width * dpr);
      c.height = Math.round(rect.height * dpr);
      c.style.width = `${rect.width}px`;
      c.style.height = `${rect.height}px`;
      if (first) fit();
      draw();
    });
    ro.observe(el);
    return () => ro.disconnect();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [renderer]);

  useEffect(() => {
    fit();
    draw();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [renderer]);

  useEffect(draw); // redraw on any prop/state change

  useEffect(() => {
    if (!focus) return;
    const { w, h } = size.current;
    const start = { ...view.current };
    const minScale = Math.min(w / idx.p.map.width, h / idx.p.map.height);
    const targetScale = focus.zoom ? Math.max(start.scale, minScale * focus.zoom) : start.scale;
    const target = { scale: targetScale, tx: w / 2 - focus.x * targetScale, ty: h / 2 - focus.y * targetScale };
    const t0 = performance.now();
    cancelAnimationFrame(anim.current);
    const step = (t: number) => {
      const k = Math.min(1, (t - t0) / 450);
      const e = 1 - Math.pow(1 - k, 3);
      view.current = {
        scale: start.scale + (target.scale - start.scale) * e,
        tx: start.tx + (target.tx - start.tx) * e,
        ty: start.ty + (target.ty - start.ty) * e,
      };
      draw();
      if (k < 1) anim.current = requestAnimationFrame(step);
    };
    anim.current = requestAnimationFrame(step);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [focus?.nonce]);

  const toWorld = (sx: number, sy: number) => {
    const v = view.current;
    return [(sx - v.tx) / v.scale, (sy - v.ty) / v.scale] as const;
  };

  const settlementNear = (sx: number, sy: number): number => {
    const v = view.current;
    let best = -1, bd = 9 * 9;
    for (const s of idx.p.entities.settlements) {
      const owner = idx.ownerAt(s, year);
      if (owner === -2 || owner === -3) continue;
      const x = s.x * v.scale + v.tx, y = s.y * v.scale + v.ty;
      const d = (x - sx) ** 2 + (y - sy) ** 2;
      if (d < bd) {
        bd = d;
        best = s.id;
      }
    }
    return best;
  };

  const onWheel = (e: React.WheelEvent) => {
    const rect = canvasRef.current!.getBoundingClientRect();
    const sx = e.clientX - rect.left, sy = e.clientY - rect.top;
    const v = view.current;
    const minScale = Math.min(size.current.w / idx.p.map.width, size.current.h / idx.p.map.height) * 0.6;
    const factor = Math.exp(-e.deltaY * 0.0015);
    const scale = Math.max(minScale, Math.min(minScale * 40, v.scale * factor));
    const [wx, wy] = toWorld(sx, sy);
    view.current = { scale, tx: sx - wx * scale, ty: sy - wy * scale };
    draw();
  };

  const onMouseDown = (e: React.MouseEvent) => {
    drag.current = { x: e.clientX, y: e.clientY, tx: view.current.tx, ty: view.current.ty, moved: false };
  };

  const onMouseMove = (e: React.MouseEvent) => {
    const rect = canvasRef.current!.getBoundingClientRect();
    const sx = e.clientX - rect.left, sy = e.clientY - rect.top;
    if (drag.current) {
      const dx = e.clientX - drag.current.x, dy = e.clientY - drag.current.y;
      if (Math.abs(dx) + Math.abs(dy) > 3) drag.current.moved = true;
      if (drag.current.moved) {
        view.current = { ...view.current, tx: drag.current.tx + dx, ty: drag.current.ty + dy };
        setHover(null);
        draw();
        return;
      }
    }
    const [wx, wy] = toWorld(sx, sy);
    const cell = wx >= 0 && wy >= 0 && wx <= idx.p.map.width && wy <= idx.p.map.height ? renderer.cellAt(wx, wy) : -1;
    setHover({ x: sx, y: sy, cell, settlement: settlementNear(sx, sy) });
  };

  const onMouseUp = (e: React.MouseEvent) => {
    const d = drag.current;
    drag.current = null;
    if (d?.moved) return;
    const rect = canvasRef.current!.getBoundingClientRect();
    const sx = e.clientX - rect.left, sy = e.clientY - rect.top;
    const sid = settlementNear(sx, sy);
    if (sid >= 0) return onSelect({ kind: "settlement", id: sid });
    const [wx, wy] = toWorld(sx, sy);
    const cell = renderer.cellAt(wx, wy);
    if (cell < 0) return;
    const m = idx.p.map;
    if (m.water[cell] !== 0) {
      const f = m.waterFeature[cell];
      return onSelect(f >= 0 ? { kind: "feature", id: f } : { kind: "world", id: 0 });
    }
    const territory = renderer.territory(year);
    if (territory[cell] >= 0) return onSelect({ kind: "country", id: territory[cell] });
    if (m.landmass[cell] >= 0) return onSelect({ kind: "feature", id: m.landmass[cell] });
  };

  const tooltip = useMemo(() => {
    if (!hover || hover.cell < 0) return null;
    const m = idx.p.map;
    const c = hover.cell;
    if (hover.settlement >= 0) {
      const s = idx.settlement(hover.settlement);
      const owner = idx.ownerAt(s, year);
      return (
        <>
          <b>{s.name}</b>
          <span>{titleCase(s.stats?.tier || "")} · {fmtPop(s.population)}</span>
          <span>{owner >= 0 ? idx.name("country", owner) : "Independent"}</span>
        </>
      );
    }
    const territory = renderer.territory(year);
    const biome = idx.p.biomes[m.biome[c]];
    const feature = m.water[c] !== 0 ? m.waterFeature[c] : -1;
    const res = m.resources[String(c)];
    return (
      <>
        <b>{feature >= 0 ? idx.name("feature", feature) : territory[c] >= 0 ? idx.name("country", territory[c]) : biome.name}</b>
        <span>{biome.name}{m.water[c] === 0 ? ` · ${Math.round(m.elevation[c])} m` : ""}</span>
        {m.water[c] === 0 && <span>{m.temperature[c].toFixed(0)} °C · {m.precipitation[c]} mm/yr</span>}
        {res && <span>{res.map((r) => idx.p.resourceTypes[r]?.label || r).join(", ")}</span>}
      </>
    );
  }, [hover, idx, renderer, year]);

  return (
    <div className="map-wrap" ref={wrapRef}>
      <canvas
        ref={canvasRef}
        onWheel={onWheel}
        onMouseDown={onMouseDown}
        onMouseMove={onMouseMove}
        onMouseUp={onMouseUp}
        onMouseLeave={() => { drag.current = null; setHover(null); }}
        style={{ cursor: hover?.settlement !== undefined && hover.settlement >= 0 ? "pointer" : "grab" }}
      />
      {tooltip && hover && (
        <div className="map-tooltip" style={{ left: hover.x + 14, top: hover.y + 14 }}>{tooltip}</div>
      )}
      <div className="map-controls">
        <button title="Zoom in" onClick={() => { zoomBy(1.4); }}>+</button>
        <button title="Zoom out" onClick={() => { zoomBy(1 / 1.4); }}>−</button>
        <button title="Fit world" onClick={() => { fit(); draw(); }}>⤢</button>
      </div>
    </div>
  );

  function zoomBy(f: number) {
    const { w, h } = size.current;
    const v = view.current;
    const [wx, wy] = toWorld(w / 2, h / 2);
    const scale = v.scale * f;
    view.current = { scale, tx: w / 2 - wx * scale, ty: h / 2 - wy * scale };
    draw();
  }
}
