// Noisy cell edges.
//
// Each Voronoi edge (between vertices A and B, separating cell centres C and D) is
// replaced by a deterministic jagged line built by recursive subdivision inside the
// quadrilateral A–C–B–D. Lines from different edges stay inside their own
// quadrilaterals, so they never cross, and both cells sharing an edge use the same
// line, so the map still tiles exactly.

export interface NoisyGeometry {
  /** Polyline per mesh edge, oriented from the edge's first vertex to its second (x, y pairs). */
  edgeLines: Float32Array[];
  /** Closed outline per cell (x, y pairs), built from the noisy edges. */
  polys: Float32Array[];
}

function lcg(seed: number) {
  let s = (seed * 2654435761) >>> 0 || 1;
  return () => {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

function subdivide(out: number[], ax: number, ay: number, bx: number, by: number, cx: number, cy: number,
                   dx: number, dy: number, depth: number, rand: () => number, amp: number) {
  if (depth === 0) return;
  const f = 0.5 + (rand() - 0.5) * 2 * amp;
  const px = cx + (dx - cx) * f, py = cy + (dy - cy) * f;
  subdivide(out, ax, ay, px, py, (ax + cx) / 2, (ay + cy) / 2, (ax + dx) / 2, (ay + dy) / 2, depth - 1, rand, amp);
  out.push(px, py);
  subdivide(out, px, py, bx, by, (bx + cx) / 2, (by + cy) / 2, (bx + dx) / 2, (by + dy) / 2, depth - 1, rand, amp);
}

export function buildNoisyGeometry(points: number[], vertices: number[], polygons: number[][], edges: number[],
                                   spacing: number): NoisyGeometry {
  const nEdges = edges.length / 4;
  const edgeLines: Float32Array[] = new Array(nEdges);
  const byPair = new Map<number, number>();
  const nv = vertices.length / 2;
  for (let i = 0; i < nEdges; i++) {
    const a = edges[i * 4], b = edges[i * 4 + 1], v1 = edges[i * 4 + 2], v2 = edges[i * 4 + 3];
    const ax = vertices[v1 * 2], ay = vertices[v1 * 2 + 1], bx = vertices[v2 * 2], by = vertices[v2 * 2 + 1];
    const cx = points[a * 2], cy = points[a * 2 + 1], dx = points[b * 2], dy = points[b * 2 + 1];
    const len = Math.hypot(bx - ax, by - ay);
    // the centres' midpoint must fall well inside the edge, or the quadrilateral is not convex
    const mx = (cx + dx) / 2, my = (cy + dy) / 2;
    const t = len > 0 ? ((mx - ax) * (bx - ax) + (my - ay) * (by - ay)) / (len * len) : -1;
    const out = [ax, ay];
    if (t > 0.1 && t < 0.9 && len > spacing * 0.08) {
      const depth = len > spacing * 0.35 ? 3 : len > spacing * 0.15 ? 2 : 1;
      subdivide(out, ax, ay, bx, by, cx, cy, dx, dy, depth, lcg(i + 1), 0.32);
    }
    out.push(bx, by);
    edgeLines[i] = new Float32Array(out);
    byPair.set(Math.min(v1, v2) * nv + Math.max(v1, v2), i);
  }
  const polys: Float32Array[] = new Array(polygons.length);
  for (let c = 0; c < polygons.length; c++) {
    const poly = polygons[c];
    const out: number[] = [];
    for (let j = 0; j < poly.length; j++) {
      const u = poly[j], w = poly[(j + 1) % poly.length];
      const e = byPair.get(Math.min(u, w) * nv + Math.max(u, w));
      if (e === undefined) {
        out.push(vertices[u * 2], vertices[u * 2 + 1]);
        continue;
      }
      const line = edgeLines[e];
      const forward = edges[e * 4 + 2] === u;
      const n = line.length / 2;
      for (let k = 0; k < n - 1; k++) {   // skip the last point: it starts the next edge
        const idx = forward ? k : n - 1 - k;
        out.push(line[idx * 2], line[idx * 2 + 1]);
      }
    }
    polys[c] = new Float32Array(out);
  }
  return { edgeLines, polys };
}
