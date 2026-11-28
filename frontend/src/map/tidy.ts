// Tidy a historical territory map with the same rules the backend applies to the present
// (backend/worldgen/territory.py): land whose town did not exist yet is taken by its neighbours,
// enclosed wilderness is claimed, spikes are smoothed and cut-off scraps rejoin a neighbour.
// Settlements never change hands here; that is history's record.

export function tidyTerritory(t: Int32Array, neighbors: number[][], water: ArrayLike<number>, anchors: Set<number>,
                              vacant: Uint8Array, opts: { spread?: number; maxHole?: number; passes?: number } = {}): Int32Array {
  const n = t.length;
  const land = (c: number) => water[c] === 0;
  const spread = opts.spread ?? 3, maxHole = opts.maxHole ?? 60, passes = opts.passes ?? 2;

  // 0. land of towns not yet founded (or already ruined) goes to whoever is nearest, a few steps deep
  let frontier: number[] = [];
  for (let c = 0; c < n; c++) {
    if (t[c] < 0 || !land(c)) continue;
    if (neighbors[c].some((v) => vacant[v] && t[v] < 0 && land(v))) frontier.push(c);
  }
  for (let step = 0; step < spread && frontier.length; step++) {
    const next: number[] = [];
    for (const u of frontier) {
      for (const v of neighbors[u]) {
        if (vacant[v] && t[v] < 0 && land(v)) {
          t[v] = t[u];
          next.push(v);
        }
      }
    }
    frontier = next;
  }

  // 1. enclosed wilderness
  const seen = new Uint8Array(n);
  for (let c = 0; c < n; c++) {
    if (seen[c] || !land(c) || t[c] >= 0) continue;
    const cells: number[] = [];
    const around = new Set<number>();
    const stack = [c];
    let town = false;
    seen[c] = 1;
    while (stack.length) {
      const u = stack.pop()!;
      cells.push(u);
      if (anchors.has(u)) town = true;
      for (const v of neighbors[u]) {
        if (!land(v)) continue;
        if (t[v] >= 0) around.add(t[v]);
        else if (!seen[v]) { seen[v] = 1; stack.push(v); }
      }
    }
    if (around.size === 1 && cells.length <= maxHole && !town) {
      const o = around.values().next().value as number;
      for (const u of cells) t[u] = o;
    }
  }

  // 2. spikes and notches (synchronous passes)
  const protectedCells = new Set<number>(anchors);
  for (const a of anchors) for (const v of neighbors[a]) if (land(v) && t[v] === t[a]) protectedCells.add(v);
  const counts = new Map<number, number>();
  for (let p = 0; p < passes; p++) {
    const flips: [number, number][] = [];
    for (let c = 0; c < n; c++) {
      if (!land(c) || protectedCells.has(c)) continue;
      counts.clear();
      let total = 0;
      for (const v of neighbors[c]) {
        if (!land(v)) continue;
        counts.set(t[v], (counts.get(t[v]) || 0) + 1);
        total++;
      }
      const own = t[c];
      let other = -1, k = 0;
      for (const [o, x] of counts) if (o !== own && o >= 0 && (x > k || (x === k && o < other))) { other = o; k = x; }
      if (other < 0) continue;
      const mine = counts.get(own) || 0;
      if (k >= 4 || (k >= 3 && mine <= 1) || (2 * k > total && mine === 0)) flips.push([c, other]);
    }
    for (const [c, o] of flips) t[c] = o;
  }

  // 3. cut-off scraps without a town of their owner
  seen.fill(0);
  for (let c = 0; c < n; c++) {
    if (seen[c] || !land(c) || t[c] < 0) continue;
    const owner = t[c];
    const cells: number[] = [];
    const border = new Map<number, number>();
    const stack = [c];
    let anchored = false;
    seen[c] = 1;
    while (stack.length) {
      const u = stack.pop()!;
      cells.push(u);
      if (anchors.has(u)) anchored = true;
      for (const v of neighbors[u]) {
        if (!land(v)) continue;
        if (t[v] === owner) { if (!seen[v]) { seen[v] = 1; stack.push(v); } }
        else if (t[v] >= 0) border.set(t[v], (border.get(t[v]) || 0) + 1);
      }
    }
    if (!anchored) {
      let best = -1, bk = 0;
      for (const [o, x] of border) if (x > bk) { best = o; bk = x; }
      for (const u of cells) t[u] = best;
    }
  }
  return t;
}
