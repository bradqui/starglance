// Making a model's geometry ready to draw (spec decision 78): fewer triangles where a view
// can't show them all, then its normals and its outline. FleetYards' models have hundreds
// of thousands to millions of triangles; a ship drawn 400 pixels wide looks the same with a
// twentieth of them. This is the slow part of showing a ship, so it runs in a worker
// (lean.worker.ts); the page's own thread runs it only if a worker can't be had.

import { BufferAttribute, BufferGeometry, EdgesGeometry } from "three";
import { toCreasedNormals } from "three/examples/jsm/utils/BufferGeometryUtils.js";
// @ts-expect-error three.js ships this without types
import { MeshoptSimplifier } from "three/examples/jsm/libs/meshopt_simplifier.module.js";

/** The angle (degrees) past which two faces meet in an edge: for the outline, and for the
 * normals of a geometry made again. */
export const CREASE = 38;

export interface LeanIn {
  position: Float32Array;
  normal: Float32Array | null;
  index: Uint32Array | Uint16Array | null;
  /** The share of its triangles to keep: 1 keeps the geometry as it is. */
  detail: number;
  /** How far thinning may move the surface, in the geometry's own units (none: `LOOSE` of
   * its size). */
  drift?: number;
}
export interface LeanOut {
  position: Float32Array;
  normal: Float32Array;
  index: Uint32Array | Uint16Array | null;
  /** The outline: pairs of points. */
  edges: Float32Array;
  triangles: number;
}

/** Below this a mesh is left alone: there is nothing to gain, and small parts lose their shape. */
export const KEEP_UNDER = 300;

function outline(g: BufferGeometry): Float32Array {
  const e = new EdgesGeometry(g, CREASE);
  const a = e.attributes.position.array as Float32Array;
  e.dispose();
  return a;
}

/** Corners with the same place and normal become one (three's mergeVertices does this with
 * text keys, too slow for millions of corners). */
function share(p: Float32Array, nm: Float32Array): { position: Float32Array; normal: Float32Array; index: Uint32Array } {
  const count = p.length / 3;
  const seen = new Map<number, number[]>();
  const index = new Uint32Array(count);
  const pos: number[] = [];
  const nor: number[] = [];
  const q = (v: number, k: number) => Math.round(v * k) | 0;
  let next = 0;
  for (let i = 0; i < count; i++) {
    const a = i * 3;
    let h = 2166136261;
    h = Math.imul(h ^ q(p[a], 1e4), 16777619);
    h = Math.imul(h ^ q(p[a + 1], 1e4), 16777619);
    h = Math.imul(h ^ q(p[a + 2], 1e4), 16777619);
    h = Math.imul(h ^ q(nm[a], 512), 16777619);
    h = Math.imul(h ^ q(nm[a + 1], 512), 16777619);
    h = Math.imul(h ^ q(nm[a + 2], 512), 16777619);
    const bucket = seen.get(h);
    let found = -1;
    if (bucket)
      for (const j of bucket) {
        const b = j * 3;
        if (
          pos[b] === p[a] &&
          pos[b + 1] === p[a + 1] &&
          pos[b + 2] === p[a + 2] &&
          Math.abs(nor[b] - nm[a]) + Math.abs(nor[b + 1] - nm[a + 1]) + Math.abs(nor[b + 2] - nm[a + 2]) < 0.006
        ) {
          found = j;
          break;
        }
      }
    if (found < 0) {
      found = next++;
      pos.push(p[a], p[a + 1], p[a + 2]);
      nor.push(nm[a], nm[a + 1], nm[a + 2]);
      if (bucket) bucket.push(found);
      else seen.set(h, [found]);
    }
    index[i] = found;
  }
  return { position: new Float32Array(pos), normal: new Float32Array(nor), index };
}

/** How far thinning may move a surface when nobody says: a share of the geometry's size. */
export const LOOSE = 0.01;
/** And the most, whatever is said: a small part of a big ship keeps its shape. */
const LOOSEST = 0.1;

/** A geometry's triangles thinned to a share of them, its surface moved no further than
 * `drift`. The files' corners aren't shared between triangles (each has its own normal),
 * so corners at one place are welded first. The careful simplifier keeps the shape; it is
 * let join what the files leave apart (borders, and edges three faces share), or it stops
 * at half of a hull like the C2's. Where it still can't reach the target within the limit
 * (two skins on one surface, thousands of loose pieces) the rough one, which merges
 * whatever is close, goes the rest of the way, within the same limit. So a model may come
 * out over its target: without the limit the C2's hull lost its back. */
function thin(position: Float32Array, index: Uint32Array | Uint16Array | null, detail: number, drift?: number): { position: Float32Array; index: Uint32Array } {
  const corners = position.length / 3;
  const same = MeshoptSimplifier.generatePositionRemap(position, 3) as Uint32Array;
  const n = index ? index.length : corners;
  const idx = new Uint32Array(n);
  for (let i = 0; i < n; i++) idx[i] = same[index ? index[i] : i];
  const target = Math.min(n, Math.max(36, Math.floor((n / 3) * detail) * 3));
  const size = MeshoptSimplifier.getScale(position, 3) as number;
  const limit = drift && size > 0 ? Math.min(LOOSEST, drift / size) : LOOSE;
  let [out] = MeshoptSimplifier.simplify(idx, position, 3, target, limit, ["Permissive"]) as [Uint32Array, number];
  if (out.length > target * 1.25) {
    const careful = out;
    let lo = 0;
    let hi = limit;
    for (let k = 0; k < 12; k++) {
      const mid = (lo + hi) / 2;
      const [o] = MeshoptSimplifier.simplifySloppy(careful, position, 3, null, 0, mid) as [Uint32Array, number];
      if (o.length > target) lo = mid;
      else hi = mid;
      // Never to nothing: a part that would all but vanish keeps what the careful one left.
      if (o.length >= target * 0.5 && Math.abs(o.length - target) < Math.abs(out.length - target)) out = o;
    }
  }
  // Only the corners still used.
  const slot = new Int32Array(corners).fill(-1);
  const kept: number[] = [];
  for (let i = 0; i < out.length; i++) {
    const v = out[i];
    if (slot[v] < 0) {
      slot[v] = kept.length / 3;
      kept.push(position[v * 3], position[v * 3 + 1], position[v * 3 + 2]);
    }
    out[i] = slot[v];
  }
  return { position: new Float32Array(kept), index: out };
}

/** Ready the simplifier (it's WebAssembly, built into three.js's copy). */
export const leanReady = (): Promise<void> => MeshoptSimplifier.ready as Promise<void>;

/** One geometry, ready to draw. Call `leanReady()` first when `detail` is under 1. */
export function lean(input: LeanIn): LeanOut {
  const { detail } = input;
  const triangles = (input.index ? input.index.length : input.position.length / 3) / 3;
  if (detail >= 1 || triangles < KEEP_UNDER) {
    const g = new BufferGeometry();
    g.setAttribute("position", new BufferAttribute(input.position, 3));
    if (input.index) g.setIndex(new BufferAttribute(input.index, 1));
    if (input.normal) g.setAttribute("normal", new BufferAttribute(input.normal, 3));
    else g.computeVertexNormals();
    const edges = outline(g);
    const normal = g.attributes.normal.array as Float32Array;
    g.dispose();
    return { position: input.position, normal, index: input.index, edges, triangles };
  }
  const t = thin(input.position, input.index, detail, input.drift);
  const thinned = new BufferGeometry();
  thinned.setAttribute("position", new BufferAttribute(t.position, 3));
  thinned.setIndex(new BufferAttribute(t.index, 1));
  // Normals again, creased where the outline is; then corners that still match are shared.
  const creased = toCreasedNormals(thinned, (CREASE * Math.PI) / 180);
  const s = share(creased.attributes.position.array as Float32Array, creased.attributes.normal.array as Float32Array);
  thinned.dispose();
  creased.dispose();
  const g = new BufferGeometry();
  g.setAttribute("position", new BufferAttribute(s.position, 3));
  g.setIndex(new BufferAttribute(s.index, 1));
  const edges = outline(g);
  g.dispose();
  return { position: s.position, normal: s.normal, index: s.index, edges, triangles: s.index.length / 3 };
}

/** What a view can show of a model file: its triangle budget. A ship is some 400 pixels
 * across in the Ship panel and 150 on a card; a gun is a few pixels. One budget for a ship
 * wherever it's drawn: a smaller one for cards (60,000) was tried, and every FleetYards
 * model checked against its full self from eight sides: at 60,000 a few large ships lost
 * whole panels (the Galaxy, the RAFT, the Kraken, the Hull E), at this one none does, and a
 * card's ship costs the graphics card next to nothing either way (decision 78). An opened item
 * by itself is as large as a ship on a card, and simpler (389.1). */
export const BUDGET = { ship: 150_000, item: 40_000, part: 5_000 } as const;

/** How far thinning may move a surface for a budget, as a share of the model's size: under
 * a pixel in the Ship panel for a ship, more of a gun's own size for a gun. */
export function driftFor(budget: number): number {
  return budget >= BUDGET.ship ? 0.0025 : 0.006;
}

/** The share of a file's triangles to keep for a budget (1: all of them). A file a little
 * over its budget is left alone. */
export function detailFor(triangles: number, budget: number): number {
  return triangles > budget * 1.2 ? budget / triangles : 1;
}
