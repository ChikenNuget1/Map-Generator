import { useEffect, useMemo, useRef, useState } from "react";
import Icon from "../components/icons";
import type { Selection } from "../types";
import { WorldIndex, fmtPop, titleCase } from "../world";
import { BaseMode, MapRenderer, Overlays, View } from "./render";
import { INSTALLATION_KIND, INSTALLATION_STATUS, installationAt } from "../components/military/labels";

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

interface Hover { x: number; y: number; cell: number; settlement: number; installation: number }

const reducedMotion = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

export default function MapView({ idx, mode, overlays, year, selection, onSelect, focus, relationTint, highlightRoute }: Props) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const renderer = useMemo(() => new MapRenderer(idx), [idx]);
  const view = useRef<View>({ scale: 0.2, tx: 0, ty: 0 });
  const size = useRef({ w: 0, h: 0, dpr: 1 });
  const drag = useRef<{ x: number; y: number; tx: number; ty: number; moved: boolean } | null>(null);
  const frame = useRef(0);
  const anim = useRef(0);
  // last full-quality frame; while the user drags or zooms it is moved/scaled instead of redrawn
  const cache = useRef<{ canvas: HTMLCanvasElement; view: View; key: string } | null>(null);
  const interacting = useRef(false);
  const settleTimer = useRef(0);
  const fontVersion = useRef(0);
  const warmTimer = useRef(0);
  const [hover, setHover] = useState<Hover | null>(null);

  const state = useRef({ mode, overlays, year, selection, hover, relationTint, highlightRoute });
  state.current = { mode, overlays, year, selection, hover, relationTint, highlightRoute };

  const renderState = () => {
    const st = state.current;
    const sel = st.selection;
    return {
      mode: st.mode, overlays: st.overlays, year: st.year,
      selectedCountry: sel.kind === "country" ? sel.id : -1,
      selectedSettlement: sel.kind === "settlement" ? sel.id : -1,
      selectedFeature: sel.kind === "feature" ? sel.id : -1,
      highlightRoute: st.highlightRoute, hoverCell: st.hover?.cell ?? -1,
      hoverSettlement: st.hover?.settlement ?? -1, relationTint: st.relationTint,
      selectedInstallation: sel.kind === "installation" ? sel.id : -1, hoverInstallation: st.hover?.installation ?? -1,
    };
  };

  /** Everything that changes the full render (hover is drawn separately). */
  const stateKey = () => {
    const st = state.current;
    const { w, h, dpr } = size.current;
    const tint = st.relationTint ? [...st.relationTint].join(";") : "";
    return [st.mode, JSON.stringify(st.overlays), st.year, st.selection.kind, st.selection.id, st.highlightRoute,
      tint, w, h, dpr, fontVersion.current].join("|");
  };

  const sameView = (a: View, b: View) => a.scale === b.scale && Math.abs(a.tx - b.tx) < 0.01 && Math.abs(a.ty - b.ty) < 0.01;

  const renderFull = (key: string) => {
    const { w, h, dpr } = size.current;
    const c = cache.current?.canvas ?? document.createElement("canvas");
    const cw = Math.round(w * dpr), ch = Math.round(h * dpr);
    if (c.width !== cw || c.height !== ch) {
      c.width = cw;
      c.height = ch;
    }
    renderer.draw(c.getContext("2d")!, w, h, dpr, view.current, { ...renderState(), hoverCell: -1, hoverSettlement: -1, hoverInstallation: -1 });
    cache.current = { canvas: c, view: { ...view.current }, key };
    scheduleWarm();
  };

  const present = () => {
    const ctx = canvasRef.current?.getContext("2d");
    if (!ctx || size.current.w < 1 || size.current.h < 1) return;
    const { dpr } = size.current;
    const key = stateKey();
    const c = cache.current;
    if (!c || c.key !== key || (!interacting.current && !sameView(c.view, view.current))) renderFull(key);
    const cc = cache.current!;
    const v = view.current;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    if (sameView(cc.view, v)) {
      ctx.drawImage(cc.canvas, 0, 0);
      if (!interacting.current) renderer.drawHover(ctx, dpr, v, renderState());
      return;
    }
    // mid-interaction: reuse the cached frame, moved and scaled to the new view
    ctx.fillStyle = renderer.backgroundColour(state.current.mode);
    ctx.fillRect(0, 0, ctx.canvas.width, ctx.canvas.height);
    const k = v.scale / cc.view.scale;
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = "low";
    ctx.setTransform(k, 0, 0, k, dpr * (v.tx - cc.view.tx * k), dpr * (v.ty - cc.view.ty * k));
    ctx.drawImage(cc.canvas, 0, 0);
    ctx.setTransform(1, 0, 0, 1, 0, 0);
  };

  const draw = () => {
    cancelAnimationFrame(frame.current);
    frame.current = requestAnimationFrame(present);
  };

  /** Once the map has been still for a moment, prepare the other terrain levels in idle time. */
  const scheduleWarm = () => {
    window.clearTimeout(warmTimer.current);
    warmTimer.current = window.setTimeout(function step() {
      const idle = (cb: () => void) => {
        if (typeof window.requestIdleCallback === "function") window.requestIdleCallback(cb, { timeout: 1500 });
        else setTimeout(cb, 50);
      };
      idle(() => {
        if (interacting.current) return scheduleWarm();
        const st = renderState();
        if (renderer.prewarmStep(st.mode, st.year, st.mode === "political" && st.overlays.borders)) {
          warmTimer.current = window.setTimeout(step, 30);
        }
      });
    }, 700);
  };

  /** Mark the view as moving; a sharp frame is rendered once it has been still for a moment. */
  const interact = (settleMs = 140) => {
    interacting.current = true;
    window.clearTimeout(settleTimer.current);
    settleTimer.current = window.setTimeout(() => {
      interacting.current = false;
      draw();
    }, settleMs);
  };

  useEffect(() => {
    if (import.meta.env.DEV) (window as unknown as Record<string, unknown>).__atlas = { renderer, view, size, renderState, canvas: canvasRef, present, interacting, cache };
  });

  const minScale = () => Math.min(size.current.w / idx.p.map.width, size.current.h / idx.p.map.height);

  const fit = () => {
    const { w, h } = size.current;
    const m = idx.p.map;
    const scale = minScale() * 1.02;
    view.current = { scale, tx: (w - m.width * scale) / 2, ty: (h - m.height * scale) / 2 };
  };

  const clampView = () => {
    const v = view.current;
    const m = idx.p.map;
    const { w, h } = size.current;
    const mw = m.width * v.scale, mh = m.height * v.scale;
    v.tx = mw < w ? (w - mw) / 2 : Math.min(w * 0.3, Math.max(w * 0.7 - mw, v.tx));
    v.ty = mh < h ? (h - mh) / 2 : Math.min(h * 0.3, Math.max(h * 0.7 - mh, v.ty));
  };

  const zoomAt = (sx: number, sy: number, factor: number) => {
    const v = view.current;
    const scale = Math.max(minScale() * 0.9, Math.min(minScale() * 40, v.scale * factor));
    const wx = (sx - v.tx) / v.scale, wy = (sy - v.ty) / v.scale;
    view.current = { scale, tx: sx - wx * scale, ty: sy - wy * scale };
    clampView();
    interact(180);
    draw();
  };

  useEffect(() => {
    const el = wrapRef.current!;
    const ro = new ResizeObserver(() => {
      const rect = el.getBoundingClientRect();
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      const first = size.current.w === 0;
      size.current = { w: rect.width, h: rect.height, dpr };
      const c = canvasRef.current!;
      c.width = Math.round(rect.width * dpr);
      c.height = Math.round(rect.height * dpr);
      c.style.width = `${rect.width}px`;
      c.style.height = `${rect.height}px`;
      if (first) fit();
      else clampView();
      draw();
    });
    ro.observe(el);
    document.fonts?.ready.then(() => {
      fontVersion.current++;
      draw();
    });
    return () => ro.disconnect();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [renderer]);

  useEffect(draw); // redraw on any prop/state change

  useEffect(() => {
    if (!focus || !size.current.w) return;
    const { w, h } = size.current;
    const start = { ...view.current };
    const targetScale = focus.zoom ? Math.max(start.scale, minScale() * focus.zoom) : start.scale;
    const target = { scale: targetScale, tx: w / 2 - focus.x * targetScale, ty: h / 2 - focus.y * targetScale };
    cancelAnimationFrame(anim.current);
    if (reducedMotion()) {
      view.current = target;
      clampView();
      draw();
      return;
    }
    interacting.current = true;
    window.clearTimeout(settleTimer.current);
    const t0 = performance.now();
    const step = (t: number) => {
      const k = Math.min(1, (t - t0) / 450);
      const e = 1 - Math.pow(1 - k, 3);
      view.current = {
        scale: start.scale + (target.scale - start.scale) * e,
        tx: start.tx + (target.tx - start.tx) * e,
        ty: start.ty + (target.ty - start.ty) * e,
      };
      if (k === 1) {
        clampView();
        interacting.current = false;
      }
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
    let best = -1, bd = 10 * 10;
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

  const installationNear = (sx: number, sy: number): number => {
    const M = idx.p.military;
    if (!overlays.military || !M) return -1;
    const v = view.current;
    let best = -1, bd = 8 * 8;
    for (const i of M.installations) {
      if (!installationAt(i, year, idx.p.presentYear)) continue;
      const d = (i.x * v.scale + v.tx - sx) ** 2 + (i.y * v.scale + v.ty - sy) ** 2;
      if (d < bd) { bd = d; best = i.id; }
    }
    return best;
  };

  const selectAt = (sx: number, sy: number) => {
    const inst = installationNear(sx, sy);
    if (inst >= 0) return onSelect({ kind: "installation", id: inst });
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
    const prov = m.province?.[cell] ?? -1;
    if (overlays.provinces && year >= idx.p.presentYear && prov >= 0) return onSelect({ kind: "province", id: prov });
    if (territory[cell] >= 0) return onSelect({ kind: "country", id: territory[cell] });
    if (m.landmass[cell] >= 0) return onSelect({ kind: "feature", id: m.landmass[cell] });
  };

  const onWheel = (e: React.WheelEvent) => {
    const rect = canvasRef.current!.getBoundingClientRect();
    zoomAt(e.clientX - rect.left, e.clientY - rect.top, Math.exp(-e.deltaY * 0.0015));
  };

  const onPointerDown = (e: React.PointerEvent) => {
    drag.current = { x: e.clientX, y: e.clientY, tx: view.current.tx, ty: view.current.ty, moved: false };
    (e.target as HTMLElement).setPointerCapture?.(e.pointerId);
  };

  const onPointerMove = (e: React.PointerEvent) => {
    const rect = canvasRef.current!.getBoundingClientRect();
    const sx = e.clientX - rect.left, sy = e.clientY - rect.top;
    if (drag.current) {
      const dx = e.clientX - drag.current.x, dy = e.clientY - drag.current.y;
      if (Math.abs(dx) + Math.abs(dy) > 4) drag.current.moved = true;
      if (drag.current.moved) {
        view.current = { ...view.current, tx: drag.current.tx + dx, ty: drag.current.ty + dy };
        clampView();
        interact();
        if (hover) setHover(null);
        draw();
        return;
      }
    }
    if (interacting.current) return;
    const [wx, wy] = toWorld(sx, sy);
    const inside = wx >= 0 && wy >= 0 && wx <= idx.p.map.width && wy <= idx.p.map.height;
    const cell = inside ? renderer.cellAt(wx, wy) : -1;
    const installation = installationNear(sx, sy);
    const settlement = installation >= 0 ? -1 : settlementNear(sx, sy);
    if (!hover || hover.cell !== cell || hover.settlement !== settlement || hover.installation !== installation
        || Math.abs(hover.x - sx) + Math.abs(hover.y - sy) > 2) {
      setHover({ x: sx, y: sy, cell, settlement, installation });
    }
  };

  const onPointerUp = (e: React.PointerEvent) => {
    const d = drag.current;
    drag.current = null;
    if (d?.moved) return;
    const rect = canvasRef.current!.getBoundingClientRect();
    selectAt(e.clientX - rect.left, e.clientY - rect.top);
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    const step = 80;
    const v = view.current;
    const { w, h } = size.current;
    const moves: Record<string, [number, number]> = { ArrowLeft: [step, 0], ArrowRight: [-step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] };
    if (moves[e.key]) {
      e.preventDefault();
      view.current = { ...v, tx: v.tx + moves[e.key][0], ty: v.ty + moves[e.key][1] };
      clampView();
      interact(200);
      draw();
    } else if (e.key === "+" || e.key === "=") {
      e.preventDefault();
      zoomAt(w / 2, h / 2, 1.35);
    } else if (e.key === "-" || e.key === "_") {
      e.preventDefault();
      zoomAt(w / 2, h / 2, 1 / 1.35);
    } else if (e.key === "0") {
      e.preventDefault();
      fit();
      draw();
    } else if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      selectAt(w / 2, h / 2);
    }
  };

  const tooltip = useMemo(() => {
    if (!hover || hover.cell < 0 || drag.current) return null;
    const m = idx.p.map;
    const c = hover.cell;
    if (hover.installation >= 0 && idx.p.military) {
      const i = idx.p.military.installations[hover.installation];
      return (
        <>
          <b>{idx.plain(i.name)}</b>
          <span className="tip-row">{INSTALLATION_KIND[i.kind]} · built {i.built}</span>
          <span className="tip-row">{idx.name("country", i.country)}{i.status !== "active" ? ` · ${INSTALLATION_STATUS[i.status]}` : ""}</span>
          <span className="tip-hint">Click to open</span>
        </>
      );
    }
    if (hover.settlement >= 0) {
      const s = idx.settlement(hover.settlement);
      const owner = idx.ownerAt(s, year);
      return (
        <>
          <b>{s.name}</b>
          <span className="tip-row">{titleCase(s.stats?.tier || "")} · {fmtPop(s.population)} people</span>
          <span className="tip-row">{owner >= 0 ? idx.name("country", owner) : "Independent"}{s.stats?.capital_of === owner && owner >= 0 ? " · capital" : ""}</span>
          <span className="tip-hint">Click to open</span>
        </>
      );
    }
    const territory = renderer.territory(year);
    const biome = idx.p.biomes[m.biome[c]];
    const feature = m.water[c] !== 0 ? m.waterFeature[c] : -1;
    const res = m.resources[String(c)];
    const owner = territory[c];
    const prov = year >= idx.p.presentYear ? m.province?.[c] ?? -1 : -1;
    return (
      <>
        <b>{feature >= 0 ? idx.name("feature", feature) : owner >= 0 ? idx.name("country", owner) : m.landmass[c] >= 0 ? idx.name("feature", m.landmass[c]) : biome.name}</b>
        <span className="tip-row">{biome.name}{m.water[c] === 0 ? ` · ${Math.round(m.elevation[c]).toLocaleString()} m` : ""}</span>
        {m.water[c] === 0 && <span className="tip-row">{m.temperature[c].toFixed(0)} °C average · {m.precipitation[c].toLocaleString()} mm rain</span>}
        {res && <span className="tip-row">{res.map((r) => idx.p.resourceTypes[r]?.label || r).join(", ")}</span>}
        {prov >= 0 && owner >= 0 && <span className="tip-row">{idx.name("province", prov)}</span>}
        {m.water[c] === 0 && owner < 0 && <span className="tip-row">Unclaimed land</span>}
        {prov >= 0 && overlays.provinces && <span className="tip-hint">Click to open the province</span>}
      </>
    );
  }, [hover, idx, renderer, year, overlays.provinces]);

  const tipStyle = hover ? {
    left: Math.min(hover.x + 16, (size.current.w || 0) - 290),
    top: Math.min(hover.y + 16, (size.current.h || 0) - 120),
  } : undefined;

  return (
    <div className="map-wrap" ref={wrapRef}>
      <canvas
        ref={canvasRef}
        tabIndex={0}
        role="application"
        aria-label="World map. Arrow keys pan, plus and minus zoom, 0 fits the world, Enter opens the place at the centre."
        onWheel={onWheel}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerLeave={() => { drag.current = null; setHover(null); }}
        onKeyDown={onKeyDown}
        style={{ cursor: drag.current?.moved ? "grabbing" : (hover?.settlement ?? -1) >= 0 || (hover?.installation ?? -1) >= 0 ? "pointer" : "grab" }}
      />
      {tooltip && hover && <div className="map-tooltip floating" style={tipStyle}>{tooltip}</div>}
      <div className="map-controls floating">
        <button aria-label="Zoom in" title="Zoom in (+)" onClick={() => zoomAt(size.current.w / 2, size.current.h / 2, 1.4)}><Icon name="plus" /></button>
        <button aria-label="Zoom out" title="Zoom out (−)" onClick={() => zoomAt(size.current.w / 2, size.current.h / 2, 1 / 1.4)}><Icon name="minus" /></button>
        <button aria-label="Fit the whole world" title="Fit world (0)" onClick={() => { fit(); draw(); }}><Icon name="expand" /></button>
      </div>
    </div>
  );
}
