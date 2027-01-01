// Ship holograms (spec decision 53): the real model from FleetYards, or a generic ship of our
// own, drawn as a hologram with the shield arcs on the same plane. Loaded only when a page
// shows one (it brings three.js).
//
// Browsers give a page only about 16 WebGL contexts, and the fleet page can show dozens of
// cards, so every view draws through one shared renderer and copies its frame into its own
// 2D canvas. Small views draw at a quarter of the rate; views off screen don't draw.
//
// A model is prepared once per page (parsed, thinned to what a view can show, its outlines
// worked out: lean.ts, in a worker) and every view that shows it draws the same geometry
// with materials of its own. A view gives back what it held when it lets a ship go, and
// models nobody shows are freed once the page holds too much.

import * as THREE from "three";
import { DRACOLoader } from "three/examples/jsm/loaders/DRACOLoader.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/examples/jsm/libs/meshopt_decoder.module.js";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { FRONT, START, clampPitch, tidyAngle, type Angle } from "./angle";
import { Keep, type Kept } from "./cache";
import { SLOW_EVERY, beatOf } from "../beat";
import { fixed as decimals, t } from "../lang/lang.svelte";
import { calm } from "../motion";
import { BUDGET, detailFor, driftFor, lean, leanReady, type LeanIn, type LeanOut } from "./lean";
import type { LeanAnswer } from "./lean.worker";
import { FY, fileAt, getJSON, gunHolo, keepHolo, partHolo, sizeOf, slugFor } from "./models";
import { METAL, PICKED, PaintedShip, coatsOf, dark, hullOf, studio, withoutDecals } from "./paint";
import { OUTSIDE, Pinch, VIEWS, closeUp, closer, dockDistance, faceOn, heldIn, middled, nearSide, nearest, pickableOf, placeKey, portPaths, refits, shortWay, stripUp, type DockLook, type Offset, type StockPort, type WornPart, zoomed } from "./spots";
import { filled, ringArcs, shieldTone, type RingArc } from "../shields";

export type HoloStyle = "holo" | "glass" | "screen" | "flat";
export type GunState = "ready" | "notready" | "off";
/** What became of a livery that was asked for; "" for the hologram. */
export type CoatState = "" | "on" | "none" | "big" | "failed";
export type Face = "front" | "right" | "rear" | "left";
/** Why the generic ship stands in for a real model: FleetYards has none, or it didn't load. */
export type HoloNote = "none" | "failed";

export interface HoloColors {
  hull: string;
  weapon: string;
  missile: string;
  warn: string;
  off: string;
  hit: string;
  data: string;
  ring: string;
  /** A part that's pointed out (`light`). */
  lit: string;
}

/** What to show. */
export interface HoloShip {
  /** FleetYards' model when we may (and it has one), else the generic ship. */
  source: "fleetyards" | "generic";
  /** The game's class name ("ORIG_m80"). */
  cls?: string | null;
  name?: string;
  /** On the ground: the landing pose (gear down, VTOL engines). */
  landed?: boolean;
  /** Weapons on the hull (big views). */
  weapons?: boolean;
  /** The guns fitted, from the telemetry. */
  fitted?: { cls: string; state: GunState }[] | null;
  /** Where the hull is hit ("left-rear"), or the whole hull while the HIT light is lit. */
  hit?: string | null;
  /** The shield faces as the game sends them (``lib/shields.ts``); null when it doesn't say
   * (one ring at full). */
  shields?: (number | null)[] | null;
  /** Shields down or unknown: the arcs are dim. */
  shieldsOff?: boolean;
}

export interface HoloOptions {
  style: HoloStyle;
  colors: Partial<HoloColors>;
  view?: "orbit" | "top";
  /** Small views (cards): no ring, a lower frame rate. */
  mini?: boolean;
  zoom?: number;
  /** Only when the generic ship stands in for a real model the person asked for (FleetYards
   * has none, or it didn't load); "" otherwise: which model it is goes without saying. Which
   * of the two, not words: the page says it where it's drawn (`holo.note.<note>`). */
  onNote?: (note: HoloNote | "") => void;
  /** FleetYards' model or nothing: never the generic ship (the fleet page's cards). */
  realOnly?: boolean;
  /** Whether a ship is on show, each time that's settled. */
  onShown?: (shown: boolean) => void;
  /** Turn by itself (the default), or stay at `angle` (issue 263). */
  spin?: boolean;
  /** Where it's seen from (none: the start). */
  angle?: Angle | null;
  /** The big view, held still: the angle it was dragged to, or none after a double-click
   * put it back at the start. */
  onAngle?: (angle: Angle | null) => void;
  /** Spacedock's view (decision 381.1): the ship alone, still, with where its mounts are; and an
   * opened item's (389.1), which has none. Nothing
   * in it moves by itself, so it's drawn only when something changed. */
  dock?: {
    /** Where each mark is, in the page's own pixels, after a frame that may have moved them:
     * null for a place FleetYards doesn't say. */
    onMarks: (at: Record<string, ([number, number] | null)[]>) => void;
    /** The ship is here, or was turned by hand and let go: the marks come right after. */
    onSettled: () => void;
    /** A place that can be picked was clicked or tapped, on its part or close to it (decision 388.1). */
    onPick: (spot: string) => void;
    /** The mouse is over one, and where in the view; null when it's over none. */
    onHover: (spot: string | null, at: [number, number]) => void;
    /** Which of `VIEWS` the ship is seen from now: null once it's turned by hand, and while it's
     * turned to a mount (decision 392.1). */
    onView: (view: DockLook | null) => void;
    /** What became of the livery it was to wear (decision 386.1): it's "on", or the ship is a
     * hologram since there's none for it ("none"), its file is too much for this device ("big")
     * or it didn't load ("failed"). */
    onCoat: (state: CoatState) => void;
    /** It's painted: in which livery, "" for its own paint, and the picture that is of. */
    onPainted?: (coat: string, picture: unknown) => void;
  };
}

// ---------------------------------------------------------------- loading files

/** Where parts have their own places, learned from every ship shown that comes with them. */
const learned = new Map<string, Offset>();
/** What's drawn as the hull is and not over it: the guns are what to see, and pods are big. */
const FAINT = /^(Missile|Bomb|Container)/;
const WEAPON_TYPES = ["WeaponGun", "Turret", "MissileLauncher", "Missile", "TractorBeam", "WeaponMining", "UtilityTurret"];
// The decoder works in threads of its own, which keep what they grew to (some 150 MB after
// one small ship, 1.3 GB after four big ones): once nothing has been loading for a moment
// they're closed, and the next ship starts new ones (the decoder itself comes from the
// browser's cache). A moment, not longer: beside a game that memory is the game's.
let loader: { gltf: GLTFLoader; draco: DRACOLoader } | null = null;
let parsing = 0;
let closing = 0;
const DECODER_IDLE_MS = 2_000;

// One file is turned into a model at a time, however many ships are waiting: unpacked, a
// big ship is hundreds of megabytes until it has been thinned, and four at once took the
// page to 2.5 GB for as long as it lasted. Downloads don't wait their turn.
let turn: Promise<unknown> = Promise.resolve();
function inTurn<T>(work: () => Promise<T>): Promise<T> {
  const mine = turn.then(work, work);
  turn = mine.catch(() => undefined);
  return mine;
}
function parseGlb(buf: ArrayBuffer): Promise<THREE.Object3D> {
  if (!loader) {
    // One decoder thread, not the library's four: each grows to the largest piece it is
    // given and keeps that, and what takes the time is the thinning after it, not this
    // (four ships were ready as soon with one thread as with four, at 1 GB less).
    const draco = new DRACOLoader().setWorkerLimit(1).setDecoderPath(`${import.meta.env.BASE_URL}draco/`);
    loader = { gltf: new GLTFLoader().setDRACOLoader(draco).setMeshoptDecoder(MeshoptDecoder), draco };
  }
  const { gltf } = loader;
  clearTimeout(closing);
  parsing++;
  return new Promise<{ scene: THREE.Object3D }>((res, rej) => gltf.parse(buf, "", res, rej))
    .then((g) => g.scene)
    .finally(() => {
      if (--parsing) return;
      closing = window.setTimeout(() => {
        loader?.draco.dispose();
        loader = null;
      }, DECODER_IDLE_MS);
    });
}
// Models kept in all, on show or not, before the ones nobody shows are freed: leaving Fleet
// for the cockpit and coming back shouldn't prepare every ship again, but a tablet has
// little to spare.
const coarse = typeof matchMedia === "function" && matchMedia("(pointer: coarse)").matches;
const models = new Keep<THREE.Object3D>((coarse ? 128 : 384) * 1048576, (scene, m) =>
  scene.traverse((o) => {
    const g = (o as THREE.Mesh).geometry as THREE.BufferGeometry | undefined;
    if (!g || g.userData.owner !== m.key) return;
    (g.userData.edges as THREE.BufferGeometry | undefined)?.dispose();
    g.dispose();
  }),
);
type Model = Kept<THREE.Object3D>;
/** A painted hull's file at most where there's little memory: about what a medium ship's is. */
const PAINTED_MAX = coarse ? 16 * 1048576 : Infinity;
/** How far a press may go and still be a tap. */
const TAP_PX = 6;
const PAINT_IDLE_MS = 30_000;
const UNUSED = new THREE.MeshBasicMaterial();
const pause = () => new Promise<void>((r) => setTimeout(r));

function geoBytes(g: THREE.BufferGeometry): number {
  let n = g.index?.array.byteLength ?? 0;
  for (const a of Object.values(g.attributes)) n += (a as THREE.BufferAttribute).array?.byteLength ?? 0;
  return n;
}

/** The outline of a mesh's geometry, worked out once and kept with it. */
function edgesOf(g: THREE.BufferGeometry): THREE.BufferGeometry {
  return (g.userData.edges ??= new THREE.EdgesGeometry(g, 38)) as THREE.BufferGeometry;
}

// One worker makes geometry ready (lean.worker.ts); jobs wait their turn in it. It's asked
// to answer once before it's trusted with anything (arrays handed to it can't be had back);
// where there is no worker the page's own thread does the same work. Like the decoder's
// threads it keeps what it grew to, so it's closed once it has had nothing to do for a
// while, and started again for the next ship.
let worker: Promise<Worker | null> | null = null;
let workerless = false;
let resting = 0;
let jobs = 0;
const waiting = new Map<number, { done: (o: LeanOut) => void; fail: (e: Error) => void }>();
function leanWorker(): Promise<Worker | null> {
  return (worker ??= new Promise((settle) => {
    const none = () => {
      for (const w of waiting.values()) w.fail(new Error("the worker stopped"));
      waiting.clear();
      workerless = true;
      settle(null);
    };
    if (workerless) return settle(null);
    try {
      const w = new Worker(new URL("./lean.worker.ts", import.meta.url), { type: "module" });
      const late = setTimeout(none, 5000);
      w.onmessage = (e: MessageEvent<LeanAnswer | { pong: true }>) => {
        if ("pong" in e.data) {
          clearTimeout(late);
          return settle(w);
        }
        const job = waiting.get(e.data.id);
        if (!job) return;
        waiting.delete(e.data.id);
        if (e.data.ok) job.done(e.data);
        else job.fail(new Error(e.data.error));
        if (!waiting.size)
          resting = window.setTimeout(() => {
            if (waiting.size) return;
            w.terminate();
            worker = null;
          }, DECODER_IDLE_MS);
      };
      w.onerror = () => {
        clearTimeout(late);
        none();
      };
      w.postMessage({ ping: true });
    } catch {
      none();
    }
  }));
}
async function readied(input: LeanIn): Promise<LeanOut> {
  const w = await leanWorker();
  if (!w) {
    if (input.detail < 1) await leanReady();
    await pause(); // the page gets a turn between meshes
    return lean(input);
  }
  return new Promise<LeanOut>((done, fail) => {
    const id = ++jobs;
    clearTimeout(resting);
    waiting.set(id, { done, fail });
    const buffers = new Set<ArrayBufferLike>([input.position.buffer]);
    if (input.normal) buffers.add(input.normal.buffer);
    if (input.index) buffers.add(input.index.buffer);
    w.postMessage({ id, ...input }, [...buffers] as Transferable[]);
  });
}

/** An attribute as plain numbers in an array of its own (the files may pack them, or keep
 * several in one buffer). */
function plain(a: THREE.BufferAttribute | THREE.InterleavedBufferAttribute): Float32Array {
  const arr = (a as THREE.BufferAttribute).array;
  const whole = arr.byteOffset === 0 && arr.byteLength === arr.buffer.byteLength;
  if (!(a as THREE.InterleavedBufferAttribute).isInterleavedBufferAttribute && arr instanceof Float32Array && !a.normalized && a.itemSize === 3)
    return whole ? arr : arr.slice();
  const out = new Float32Array(a.count * 3);
  for (let i = 0; i < a.count; i++) {
    out[i * 3] = a.getX(i);
    out[i * 3 + 1] = a.getY(i);
    out[i * 3 + 2] = a.getZ(i);
  }
  return out;
}
const tris = (g: THREE.BufferGeometry) => (g.index ? g.index.count : g.attributes.position.count) / 3;

/** Make a model ready to draw: thinned to its view's budget of triangles (0: as it is),
 * with normals and outlines, once. The work is the worker's; a model of 3 million triangles
 * takes it a few seconds, and the page stays free. The model's own materials and textures
 * aren't used: let them go. */
async function prepare(m: Model, scene: THREE.Object3D, budget: number): Promise<void> {
  const meshes: THREE.Mesh[] = [];
  scene.traverse((o) => {
    if ((o as THREE.Mesh).isMesh) meshes.push(o as THREE.Mesh);
  });
  const own = new Set<THREE.BufferGeometry>();
  for (const me of meshes) {
    for (const mat of [me.material].flat()) {
      if (mat === UNUSED) continue;
      for (const v of Object.values(mat)) {
        const tex = v as THREE.Texture | null;
        if (!tex?.isTexture) continue;
        (tex.source?.data as ImageBitmap | null)?.close?.();
        tex.dispose();
      }
      mat.dispose();
    }
    me.material = UNUSED;
    // Not another model's (the generic ship, under its landing gear).
    if (!me.geometry.userData.owner) own.add(me.geometry);
  }
  let total = 0;
  for (const g of own) total += tris(g);
  const detail = budget ? detailFor(total, budget) : 1;
  // How far thinning may move a surface: a share of the whole model's size, in each
  // geometry's own units (a part may be drawn larger or smaller than it is kept).
  const drift = new Map<THREE.BufferGeometry, number>();
  if (detail < 1) {
    scene.updateMatrixWorld(true);
    const size = new THREE.Box3().setFromObject(scene).getSize(new THREE.Vector3());
    const across = Math.max(size.x, size.y, size.z);
    const scale = new THREE.Vector3();
    for (const me of meshes) {
      if (drift.has(me.geometry)) continue;
      me.getWorldScale(scale);
      const by = Math.max(Math.abs(scale.x), Math.abs(scale.y), Math.abs(scale.z));
      if (across > 0 && by > 0) drift.set(me.geometry, (driftFor(budget) * across) / by);
    }
  }
  const made = new Map<THREE.BufferGeometry, THREE.BufferGeometry>();
  await Promise.all(
    [...own].map(async (g) => {
      const idx = g.index?.array;
      const out = await readied({
        position: plain(g.attributes.position),
        normal: g.attributes.normal ? plain(g.attributes.normal) : null,
        index: !idx ? null : idx instanceof Uint32Array || idx instanceof Uint16Array ? idx.slice() : new Uint32Array(idx),
        detail,
        drift: drift.get(g),
      });
      const ready = new THREE.BufferGeometry();
      ready.setAttribute("position", new THREE.BufferAttribute(out.position, 3));
      ready.setAttribute("normal", new THREE.BufferAttribute(out.normal, 3));
      if (out.index) ready.setIndex(new THREE.BufferAttribute(out.index, 1));
      const edges = new THREE.BufferGeometry();
      edges.setAttribute("position", new THREE.BufferAttribute(out.edges, 3));
      ready.userData.edges = edges;
      ready.userData.owner = m.key;
      m.bytes += geoBytes(ready) + geoBytes(edges);
      made.set(g, ready);
      g.dispose();
    }),
  );
  for (const me of meshes) me.geometry = made.get(me.geometry) ?? me.geometry;
}

/** A model, made ready once and kept (cache.ts). */
const model = (key: string, make: () => Promise<THREE.Object3D>, budget = 0, pinned = false): Model =>
  models.get(
    budget ? `${key}|${budget}` : key,
    async (m) => {
      const scene = await make();
      await prepare(m, scene, budget);
      return scene;
    },
    pinned,
  );

/** What one ship on show holds of the models: taken as it loads, given back together. Each
 * take is a copy to draw: its own objects, the model's geometry. */
class Lease {
  private hold = models.hold();
  async take(m: Model): Promise<THREE.Object3D> {
    return (await this.hold.take(m)).clone(true);
  }
  release() {
    this.hold.release();
  }
}

/** How much of a file is here; `done` when it all is (what's left is our own work). */
type Progress = (got: number, total: number, done?: boolean) => void;

/** A model file, downloaded with progress (the file host sends its size). */
async function download(url: string, onProgress?: Progress): Promise<ArrayBuffer> {
  const r = await fetch(fileAt(url), { credentials: "omit", referrerPolicy: "no-referrer" });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  const total = Number(r.headers.get("content-length")) || 0;
  let buf: ArrayBuffer;
  if (r.body?.getReader) {
    const reader = r.body.getReader();
    const parts: Uint8Array[] = [];
    let got = 0;
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      parts.push(value);
      got += value.length;
      onProgress?.(got, total);
    }
    const all = new Uint8Array(got);
    let o = 0;
    for (const part of parts) {
      all.set(part, o);
      o += part.length;
    }
    buf = all.buffer;
  } else {
    buf = await r.arrayBuffer();
  }
  onProgress?.(buf.byteLength, total, true);
  return buf;
}
const fetchGlb = async (url: string): Promise<THREE.Object3D> => parseGlb(await download(url));

/** A model file from FleetYards, for a view's budget of triangles: unpacked and made ready
 * in its turn. Only the first view to ask for it hears the download. */
const glb = (url: string, budget: number, onProgress?: Progress) =>
  models.get(budget ? `${url}|${budget}` : url, async (m) => {
    const buf = await download(url, onProgress);
    return inTurn(async () => {
      const scene = await parseGlb(buf);
      await prepare(m, scene, budget);
      return scene;
    });
  });

// ---------------------------------------------------------------- the hologram material

const VS = `varying vec3 vN; varying vec3 vV; varying vec3 vW;
  void main() { vec4 wp = modelMatrix * vec4(position, 1.0); vW = wp.xyz; vN = normalize(mat3(modelMatrix) * normal);
    vV = normalize(cameraPosition - wp.xyz); gl_Position = projectionMatrix * viewMatrix * wp; }`;
const FS = `uniform vec3 uCol; uniform vec3 uHit; uniform float uTime; uniform vec3 uDmg; uniform float uDmgR;
  uniform float uFres; uniform float uBase; uniform float uScan; uniform float uAlpha;
  varying vec3 vN; varying vec3 vV; varying vec3 vW;
  void main() {
    float f = pow(1.0 - abs(dot(normalize(vN), normalize(vV))), 2.0);
    float scan = 1.0 - uScan + uScan * (0.5 + 0.5 * sin(vW.y * 90.0 - uTime * 4.0));
    float sweep = smoothstep(0.08, 0.0, abs(fract(vW.y * 0.4 - uTime * 0.1) - 0.5) - 0.42) * 0.3 * uScan;
    float d = uDmgR > 0.0 ? smoothstep(uDmgR, uDmgR * 0.35, distance(vW, uDmg)) : 0.0;
    vec3 col = mix(uCol, uHit, d);
    float a = (uBase + f * uFres + sweep) * scan + d * 0.3;
    gl_FragColor = vec4(col * (0.5 + f), a * uAlpha);
  }`;
const STYLES: Record<HoloStyle, { fres: number; base: number; scan: number; edge: number }> = {
  holo: { fres: 0.85, base: 0.06, scan: 0.22, edge: 0.4 },
  glass: { fres: 0.7, base: 0.1, scan: 0.08, edge: 0.25 },
  screen: { fres: 0.6, base: 0.12, scan: 0.45, edge: 0.3 },
  flat: { fres: 0.15, base: 0.32, scan: 0, edge: 0.12 },
};
const OCCLUDE = new THREE.MeshBasicMaterial({ colorWrite: false });

// ---------------------------------------------------------------- the generic ship

// The generic ship (spec decision 73): "SF-1 WHITE GHOST – Futuristic Starfighter" by
// ARTEL_3D_STUDIO (sketchfab.com/artel_3D), CC BY 4.0, its shape only (no paint), fewer
// triangles, compressed; landing gear ours (landingGear). Credit: generic-ship.CREDITS.md.
// Nose towards -Z, like FleetYards' models. The ship we drew ourselves (legacyShip) stands
// in only if the file can't be loaded. Kept for as long as the page is open.
const GENERIC_URL = new URL("./generic-ship.glb", import.meta.url).href;

const generic = () =>
  model(
    "generic",
    () => fetchGlb(GENERIC_URL).catch(() => legacyShip()),
    0, // 50,000 triangles: as it is, for every view
    true,
  );
// With its gear down: the same geometry, and legs of its own.
const genericLanded = () =>
  model(
    "generic|landed",
    async () => {
      const ship = (await generic().ready).clone(true);
      ship.add(landingGear(ship));
      return ship;
    },
    0,
    true,
  );

async function genericShip(landed: boolean, lease: Lease): Promise<{ root: THREE.Object3D; fitFrom: THREE.Object3D | null }> {
  if (!landed) return { root: await lease.take(generic()), fitFrom: null };
  // Fitted to the ship without its gear, so lowering the gear doesn't resize it.
  return { root: await lease.take(genericLanded()), fitFrom: await lease.take(generic()) };
}

/** Landing gear for the generic ship: a nose leg and two main legs, each a strut with a
 * piston, a brace, a footpad and the two bay doors hanging open, reaching from the hull's
 * underside (found by looking up from below) down to a common ground. */
function landingGear(ship: THREE.Object3D): THREE.Group {
  ship.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(ship);
  const size = box.getSize(new THREE.Vector3());
  const L = size.z;
  const ground = box.min.y - size.y * 0.45;
  const ray = new THREE.Raycaster();
  const under = (x: number, z: number) => {
    ray.set(new THREE.Vector3(x, box.min.y - 1, z), new THREE.Vector3(0, 1, 0));
    const hit = ray.intersectObject(ship, true)[0];
    return hit ? hit.point.y : box.min.y + size.y * 0.25;
  };
  const g = new THREE.Group();
  const up = new THREE.Vector3(0, 1, 0);
  const rod = (a: THREE.Vector3, b: THREE.Vector3, r: number) => {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, a.distanceTo(b), 10));
    m.position.copy(a).add(b).multiplyScalar(0.5);
    m.quaternion.setFromUnitVectors(up, b.clone().sub(a).normalize());
    g.add(m);
  };
  const leg = (x: number, z: number, main: boolean) => {
    const top = under(x, z) + L * 0.004;
    const len = top - ground;
    const r = L * (main ? 0.0085 : 0.0065);
    rod(new THREE.Vector3(x, top, z), new THREE.Vector3(x, ground + len * 0.4, z), r);
    rod(new THREE.Vector3(x, ground + len * 0.45, z), new THREE.Vector3(x, ground + L * 0.008, z), r * 1.6);
    rod(new THREE.Vector3(x, top - len * 0.05, z + L * (main ? 0.05 : 0.04)), new THREE.Vector3(x, ground + len * 0.5, z), r * 0.7);
    const pad = new THREE.Mesh(new THREE.CylinderGeometry(L * (main ? 0.03 : 0.022), L * (main ? 0.034 : 0.026), L * 0.009, 20));
    pad.position.set(x, ground + L * 0.0045, z);
    g.add(pad);
    for (const s of [-1, 1]) {
      const door = new THREE.Mesh(new THREE.BoxGeometry(L * 0.003, len * 0.5, L * (main ? 0.06 : 0.045)));
      door.position.set(x + s * L * (main ? 0.03 : 0.024), top - len * 0.25, z);
      door.rotation.z = s * 0.12;
      g.add(door);
    }
  };
  leg(0, box.min.z + L * 0.24, false);
  for (const s of [-1, 1]) leg(s * size.x * 0.2, box.min.z + L * 0.66, true);
  return g;
}

type Section = { z: number; w: number; h: number; x?: number; y?: number; p?: number };

/** A smooth hull lofted from superellipse sections along Z (nose towards -Z, metres). */
function loft(sections: Section[], seg = 28, flip = false): THREE.BufferGeometry {
  const pos: number[] = [];
  const idx: number[] = [];
  for (const s of sections) {
    const e = 2 / (s.p ?? 2.4);
    for (let i = 0; i < seg; i++) {
      const a = (i / seg) * Math.PI * 2;
      const c = Math.cos(a);
      const sn = Math.sin(a);
      pos.push((s.x ?? 0) + Math.sign(c) * Math.abs(c) ** e * s.w, (s.y ?? 0) + Math.sign(sn) * Math.abs(sn) ** e * s.h, s.z);
    }
  }
  const quad = (a: number, b: number, c: number, d: number) => (flip ? idx.push(a, c, b, b, c, d) : idx.push(a, b, c, b, d, c));
  for (let k = 0; k < sections.length - 1; k++)
    for (let i = 0; i < seg; i++) {
      const a = k * seg + i;
      const b = k * seg + ((i + 1) % seg);
      quad(a, b, a + seg, b + seg);
    }
  const cap = (k: number, first: boolean) => {
    const c = pos.length / 3;
    const s = sections[k];
    pos.push(s.x ?? 0, s.y ?? 0, s.z);
    for (let i = 0; i < seg; i++) {
      const a = k * seg + i;
      const b = k * seg + ((i + 1) % seg);
      if (first !== flip) idx.push(c, b, a);
      else idx.push(c, a, b);
    }
  };
  cap(0, true);
  cap(sections.length - 1, false);
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}

/** A thin surface along +X: rows of [span, half chord, half thickness, chord centre z, y]. */
function blade(rows: number[][], flip: boolean): THREE.BufferGeometry {
  const g = loft(
    rows.map(([s, c, h, z, y]) => ({ z: s, w: h, h: c, x: y, y: z, p: 2 })),
    20,
    flip,
  );
  g.applyMatrix4(new THREE.Matrix4().set(0, 0, 1, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1));
  g.computeVertexNormals();
  return g;
}

function legacyShip(): THREE.Group {
  const g = new THREE.Group();
  const add = (geo: THREE.BufferGeometry, x = 0, y = 0, z = 0) => {
    const m = new THREE.Mesh(geo);
    m.position.set(x, y, z);
    g.add(m);
  };
  add(
    loft([
      { z: -8.2, w: 0.04, h: 0.03 },
      { z: -7.4, w: 0.32, h: 0.2, y: -0.02, p: 2 },
      { z: -6.0, w: 0.66, h: 0.42, y: 0.02 },
      { z: -4.2, w: 0.98, h: 0.6, y: 0.06 },
      { z: -1.8, w: 1.2, h: 0.72, y: 0.08, p: 2.6 },
      { z: 1.2, w: 1.28, h: 0.7, y: 0.05, p: 2.8 },
      { z: 4.0, w: 1.12, h: 0.6, p: 2.8 },
      { z: 6.4, w: 0.86, h: 0.46, p: 2.6 },
      { z: 7.5, w: 0.7, h: 0.38, p: 2.4 },
    ]),
  );
  add(
    loft([
      { z: -5.3, w: 0.05, h: 0.04, y: 0.42 },
      { z: -4.5, w: 0.38, h: 0.24, y: 0.55, p: 2 },
      { z: -3.1, w: 0.52, h: 0.36, y: 0.63, p: 2 },
      { z: -1.7, w: 0.44, h: 0.28, y: 0.6, p: 2 },
      { z: -0.7, w: 0.06, h: 0.05, y: 0.52 },
    ]),
  );
  const wing = [
    [0.8, 2.7, 0.16, 1.0, -0.12],
    [3.0, 2.0, 0.13, 2.1, -0.1],
    [5.6, 1.15, 0.08, 3.3, -0.02],
    [7.1, 0.55, 0.05, 4.0, 0.04],
    [7.25, 0.08, 0.02, 4.1, 0.05],
  ];
  add(blade(wing, false));
  const left = blade(wing, false);
  left.scale(-1, 1, 1);
  (left.index!.array as Uint32Array | Uint16Array).reverse();
  left.computeVertexNormals();
  add(left);
  for (const s of [1, -1]) {
    const lathe = new THREE.LatheGeometry(
      [
        [0.5, -2.8],
        [0.74, -2.45],
        [0.9, -1.4],
        [0.94, 0.4],
        [0.86, 2.1],
        [0.7, 2.75],
        [0.58, 2.85],
      ].map(([rr, y]) => new THREE.Vector2(rr, y)),
      28,
    );
    lathe.rotateX(Math.PI / 2);
    add(lathe, s * 1.95, 0.05, 4.3);
  }
  const fin = [
    [0, 1.4, 0.07, 0.2, 0],
    [1.6, 0.85, 0.05, 1.1, 0],
    [2.2, 0.35, 0.03, 1.6, 0],
    [2.3, 0.05, 0.01, 1.7, 0],
  ];
  for (const s of [1, -1]) {
    const f = blade(fin, false);
    f.rotateZ(Math.PI / 2 - s * 0.32);
    add(f, s * 0.75, 0.45, 5.6);
  }
  for (const s of [1, -1]) {
    const gun = new THREE.CylinderGeometry(0.08, 0.11, 2.0, 10);
    gun.rotateX(Math.PI / 2);
    add(gun, s * 2.9, -0.24, 0.9);
  }
  return g;
}

// ---------------------------------------------------------------- the shared renderer

let renderer: THREE.WebGLRenderer | null = null;
let lost = false;
const views = new Set<HoloView>();
let raf = 0;

function shared(): THREE.WebGLRenderer | null {
  if (renderer) return renderer;
  try {
    const canvas = document.createElement("canvas");
    canvas.addEventListener("webglcontextlost", (e) => {
      e.preventDefault();
      lost = true;
    });
    canvas.addEventListener("webglcontextrestored", () => {
      lost = false;
      dark();
      for (const v of views) v.wake();
    });
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: false });
    renderer.setPixelRatio(1);
    renderer.setClearColor(0x000000, 0);
    renderer.autoClear = true;
  } catch {
    renderer = null;
  }
  return renderer;
}

// A slow turn doesn't need every frame: a big view draws 30 times a second and small ones
// 15, all on the page's beat (beat.ts), so that views, and the gauges' needles, change in
// the same frames and the browser puts the page together no more often than it must
// (decision 79).
let lastBeat = -1;

function loop(now: number) {
  raf = views.size ? requestAnimationFrame(loop) : 0;
  if (document.hidden || lost) return;
  const n = beatOf(now);
  const beat = n !== lastBeat;
  lastBeat = n;
  for (const v of views) v.frame(now, beat, beat && n % SLOW_EVERY === 0);
}

// ---------------------------------------------------------------- a view

const FACES: Record<Face, number> = { front: 90, right: 0, rear: 270, left: 180 };

type Root = THREE.Object3D;
type Fit = { k: number; c: THREE.Vector3; half: THREE.Vector3; floor: number };
/** `gun`: which of the fitted guns this draws (its state sets the colour). */
type ShaderMat = THREE.ShaderMaterial & { userData: { role: string; gun?: number; spot?: string; lit?: boolean } };
type LineMat = THREE.LineBasicMaterial & { userData: { role: string; edge: boolean; gun?: number; spot?: string; lit?: boolean } };
/** Where Spacedock's view is seen from, how close, how much of each side is covered, how far down
 * from the middle it's drawn, and the point it looks at. */
type Aim = { yaw: number; pitch: number; close: number; left: number; right: number; down: number; x: number; y: number; z: number };
/** What one loaded ship owns in a view: its hold on the models and its materials. */
type Bag = { lease: Lease; mats: (ShaderMat | LineMat)[]; /** Of the parts put on it since. */ worn?: Bag; /** Its painted hull. */ painted?: PaintedShip };
/** One shield face's piece of the ring: its faint track (full strength), its bar and the
 * bar's halo. */
type Arc = {
  bar: THREE.Mesh;
  mat: THREE.MeshBasicMaterial;
  glow: THREE.Mesh;
  glowMat: THREE.MeshBasicMaterial;
  track: THREE.Mesh;
  trackMat: THREE.MeshBasicMaterial;
  span: string;
};
type Ring = { fixed: THREE.ShaderMaterial; arcs: Arc[]; layout: string };

function disposeArc(base: THREE.Group, arc: Arc) {
  base.remove(arc.bar, arc.glow, arc.track);
  for (const m of [arc.bar, arc.glow, arc.track]) m.geometry.dispose();
  for (const m of [arc.mat, arc.glowMat, arc.trackMat]) m.dispose();
}

// The shield ring's fixed parts (the ring and its 72 ticks): one geometry for every view,
// drawn in one go, each part's strength in its corners. The faces' tracks and bars are
// each view's own, as many as the ship has faces.
const RING_R = 1.2;
/** How far a bar's halo reaches past it, inside and out. */
const GLOW = 0.035;
/** A piece of the ring from ``a`` to ``b``, degrees clockwise from the nose (-Z); ``out``
 * widens it on both edges. */
function arcGeo(a: number, b: number, out = 0): THREE.RingGeometry {
  const len = Math.max(0.001, ((b - a) * Math.PI) / 180);
  return new THREE.RingGeometry(RING_R - out, RING_R + 0.09 + out, Math.max(6, Math.round((b - a) / 3)), 1, ((90 - b) * Math.PI) / 180, len);
}
let ringFixed: THREE.BufferGeometry | null = null;
function ringGeo(): THREE.BufferGeometry {
  if (ringFixed) return ringFixed;
  const R = RING_R;
  const parts: THREE.BufferGeometry[] = [];
  const at = new THREE.Object3D();
  const add = (g: THREE.BufferGeometry, strength: number, place?: (o: THREE.Object3D) => void) => {
    at.position.set(0, 0, 0);
    at.rotation.set(-Math.PI / 2, 0, 0);
    place?.(at);
    at.updateMatrix();
    g.applyMatrix4(at.matrix);
    g.setAttribute("aOp", new THREE.BufferAttribute(new Float32Array(g.attributes.position.count).fill(strength), 1));
    parts.push(g);
  };
  add(new THREE.RingGeometry(R - 0.1, R - 0.075, 128), 0.35);
  for (let i = 0; i < 72; i++) {
    const a = (i / 72) * Math.PI * 2;
    add(new THREE.PlaneGeometry(0.01, i % 6 ? 0.03 : 0.07), 0.4, (o) => {
      o.position.x = Math.cos(a) * (R - 0.16);
      o.position.z = -Math.sin(a) * (R - 0.16);
      o.rotation.z = a - Math.PI / 2;
    });
  }
  ringFixed = mergeGeometries(parts);
  for (const g of parts) g.dispose();
  return ringFixed;
}
// A plain colour, each corner's own strength: what three's basic material does with one
// strength for the whole mesh.
const RING_VS = `attribute float aOp; varying float vOp;
  void main() { vOp = aOp; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;
const RING_FS = `uniform vec3 uCol; varying float vOp;
  void main() { gl_FragColor = vec4(uCol, vOp);
    #include <colorspace_fragment>
  }`;

export class HoloView {
  private host: HTMLElement;
  private canvas: HTMLCanvasElement;
  private ctx2d: CanvasRenderingContext2D | null;
  private loadEl: HTMLElement;
  private barEl: HTMLElement;
  private barI: HTMLElement;
  private loadTxt: HTMLElement;
  private scene = new THREE.Scene();
  private persp = new THREE.PerspectiveCamera(30, 1, 0.01, 100);
  private ortho = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.01, 100);
  private world = new THREE.Group();
  private base = new THREE.Group();
  private opts: HoloOptions;
  private style: HoloStyle;
  private colors: HoloColors;
  private view: "orbit" | "top";
  private yaw = START.yaw;
  private pitch = START.pitch;
  private spinning: boolean;
  private spin = calm() ? 0 : 0.18;
  private drag: { x: number; y: number } | null = null;
  /** The last press, for telling a double-click or double-tap. */
  private press = { t: 0, x: 0, y: 0 };
  private ship: HoloShip | null = null;
  private key = "";
  private token = 0;
  private roots: Partial<Record<"flight" | "landed", Root>> = {};
  private active: Root | null = null;
  private fade: { obj: Root; from: number; to: number; remove?: boolean }[] = [];
  private fadeT = 0;
  private mats = new Set<ShaderMat | LineMat>();
  private lowShield: THREE.MeshBasicMaterial[] = [];
  private ring: Ring | null = null;
  private loadTimer = 0;
  private fit: Fit | null = null;
  private labels: Partial<Record<Face, HTMLElement>> | null = null;
  /** The labels' largest half-width and half-height, and the host's size, in CSS pixels:
   * measured in resize(), never per frame (docs/PERFORMANCE.md). */
  private labelHalf: [number, number] = [0, 0];
  private cssW = 0;
  private cssH = 0;
  private v3 = new THREE.Vector3();
  private w = 0;
  private h = 0;
  private visible = true;
  private lastDraw = 0;
  private lastT = performance.now();
  private ro: ResizeObserver | null = null;
  private io: IntersectionObserver | null = null;
  // Spacedock's view only.
  /** Something changed since the last frame. */
  private stale = true;
  /** What's asked about, by its id: for each of its places, the paths to look for in turn. */
  private marks: Record<string, string[][]> = {};
  private lit: string[] = [];
  private worn: WornPart[] = [];
  /** The parts on the ship now that it doesn't come with, and what they took the place of. */
  private dressed: { key: string; hidden: THREE.Object3D[]; tops: THREE.Object3D[]; spots: Map<string, THREE.Object3D> } | null = null;
  private dressing = 0;
  /** Where the whole ship is seen from, and by which of the views, null by hand. */
  private view_: DockLook | null = null;
  /** The whole ship is looked at, though a mount is open. */
  private whole = false;
  private wheels = false;
  private pinch = new Pinch();
  private places: string[][] = [];
  private ray = new THREE.Raycaster();
  /** What's pressed hasn't gone anywhere yet. */
  private tap = false;
  private pointer: [number, number] | null = null;
  private hovered: string | null = null;
  private looking = 0;
  private sun: THREE.DirectionalLight | null = null;
  private coat: string | null = null;
  private painting = 0;
  private washing = 0;
  /** The painted hull on its way, and of which ship. */
  private hull: { ship: Root; ready: Promise<void> } | null = null;
  /** The ship on show is painted, not a hologram. */
  private solid = false;
  /** How much of each side is covered, in the page's pixels: the ship keeps to the rest. */
  private room = { left: 0, right: 0, down: 0 };
  private close = 1;
  /** Where the player left it, to go back to from a mount. */
  private left = VIEWS.angle;
  /** An item's: where it's first seen from, and again after a double-click. A ship has `VIEWS`. */
  private start: typeof VIEWS.angle | null = null;
  private settling = false;
  /** The mount it's turned to, by its places; null: the whole ship. */
  private mount: string[] | null = null;
  private eye = { x: 0, y: 0, z: 0 };
  private going: { from: Aim; to: Aim; t: number } | null = null;

  constructor(host: HTMLElement, opts: HoloOptions) {
    this.host = host;
    this.opts = opts;
    this.style = opts.style;
    this.view = opts.view ?? "orbit";
    this.spinning = opts.spin ?? true;
    if (opts.angle) ({ yaw: this.yaw, pitch: this.pitch } = opts.angle);
    this.colors = {
      hull: "#5fd4e8",
      weapon: "#e8f6ff",
      missile: "#5fd4e8",
      warn: "#ffb020",
      off: "#4a5562",
      hit: "#ff4d5e",
      data: "#5fd4e8",
      ring: "#5fd4e8",
      lit: "#f0b45c",
      ...opts.colors,
    } as HoloColors;
    host.classList.add("hv");
    host.dataset.view = this.view;
    host.innerHTML = `<canvas></canvas><div class="hv-load" hidden><div class="hv-bar"><i></i></div><span></span></div>`;
    this.canvas = host.querySelector("canvas")!;
    this.ctx2d = this.canvas.getContext("2d");
    this.loadEl = host.querySelector(".hv-load")!;
    this.barEl = host.querySelector(".hv-bar")!;
    this.barI = this.barEl.querySelector("i")!;
    this.loadTxt = this.loadEl.querySelector("span")!;
    this.scene.add(this.world, this.base);
    if (opts.dock) {
      this.sun = new THREE.DirectionalLight("#fff4e6", 2.2);
      this.sun.position.set(3, 6, 4);
      this.scene.add(this.sun);
    }

    if (!opts.mini) {
      this.canvas.addEventListener("pointerdown", (e) => {
        if (this.view !== "orbit") return;
        if (this.opts.dock && e.pointerType === "touch") {
          const second = this.pinch.press(e.pointerId, e.clientX, e.clientY, e.isPrimary);
          if (second) {
            this.press = { t: 0, x: 0, y: 0 };
            if (this.tap) this.drag = null;
            letGo(); // what one finger turned stays as it is
            this.canvas.setPointerCapture(e.pointerId);
          }
          if (!e.isPrimary) return;
        }
        // Twice in the same spot, quickly: back to the start (a mouse's double-click and a
        // finger's double-tap alike, which browsers don't all report as one).
        const again = e.timeStamp - this.press.t < 350 && Math.hypot(e.clientX - this.press.x, e.clientY - this.press.y) < 24;
        this.press = again ? { t: 0, x: 0, y: 0 } : { t: e.timeStamp, x: e.clientX, y: e.clientY };
        if (again) {
          this.drag = null;
          if (this.opts.dock) {
            if (this.mount) return this.turnTo(this.mount, this.strip);
            this.settling = true;
            if (!this.start) return this.look("angle");
            this.left = this.start;
            return this.goBack();
          }
          ({ yaw: this.yaw, pitch: this.pitch } = START);
          this.opts.onAngle?.(null);
          return;
        }
        this.drag = { x: e.clientX, y: e.clientY };
        this.tap = !again;
        this.hover(null);
        this.canvas.setPointerCapture(e.pointerId);
      });
      this.canvas.addEventListener("pointermove", (e) => {
        if (this.opts.dock && e.pointerType === "touch") {
          const by = this.pinch.move(e.pointerId, e.clientX, e.clientY);
          if (by !== 1 && this.active) this.bring(closer(this.close, by));
          if (this.pinch.on || this.pinch.over) return;
        }
        if (!this.drag) {
          if (this.opts.dock && e.pointerType === "mouse") this.hover([e.offsetX, e.offsetY]);
          return;
        }
        // A finger shakes: until it has gone somewhere it's a tap, and nothing turns.
        if (this.tap && this.opts.dock && Math.hypot(e.clientX - this.press.x, e.clientY - this.press.y) < TAP_PX) return;
        this.tap = false;
        this.going = null;
        this.yaw -= (e.clientX - this.drag.x) * 0.008;
        const pitch = this.pitch + (e.clientY - this.drag.y) * 0.006;
        // A mount can be under the ship.
        this.pitch = this.opts.dock ? Math.max(-1.2, Math.min(1.5, pitch)) : clampPitch(pitch);
        this.relevel();
        this.drag = { x: e.clientX, y: e.clientY };
      });
      const letGo = () => {
        if (!this.drag) return;
        this.drag = null;
        if (this.opts.dock) {
          // Turned while a mount is open: that's for looking, and the whole ship is as it was.
          if (this.mount) {
            this.whole = false;
            return this.sayView();
          }
          this.left = { yaw: this.yaw, pitch: this.pitch, close: this.close };
          this.view_ = null;
          this.sayView();
          this.stale = true;
          return this.opts.dock.onSettled();
        }
        // Held still, where it was left is the angle every still ship shows.
        if (!this.spinning) this.opts.onAngle?.(tidyAngle({ yaw: this.yaw, pitch: this.pitch }));
      };
      this.canvas.addEventListener("pointerup", (e) => {
        this.pinch.lift(e.pointerId);
        const tapped = this.opts.dock && this.drag && this.tap;
        if (!tapped) return letGo();
        this.drag = null;
        const spot = this.placeAt(e.offsetX, e.offsetY, e.pointerType === "mouse" ? 10 : 26);
        if (spot) this.opts.dock!.onPick(spot);
      });
      this.canvas.addEventListener("pointerleave", () => this.hover(null));
      this.canvas.addEventListener(
        "wheel",
        (e) => {
          // Only where the page has nothing to scroll; with Ctrl it's the browser's own zoom.
          if (!this.opts.dock || !this.wheels || e.ctrlKey || !this.active) return;
          e.preventDefault();
          this.bring(zoomed(this.close, e.deltaMode ? e.deltaY * 16 : e.deltaY));
        },
        { passive: false },
      );
      this.canvas.addEventListener("pointercancel", (e) => {
        this.pinch.lift(e.pointerId);
        letGo();
      });
      // Two fingers are for the ship: the page neither zooms nor scrolls along.
      const ours = (e: TouchEvent) => {
        if (this.opts.dock && e.targetTouches.length > 1 && e.cancelable) e.preventDefault();
      };
      this.canvas.addEventListener("touchstart", ours, { passive: false });
      this.canvas.addEventListener("touchmove", ours, { passive: false });
    }
    this.ro = typeof ResizeObserver === "function" ? new ResizeObserver(() => this.resize()) : null;
    this.ro?.observe(host);
    this.io =
      typeof IntersectionObserver === "function"
        ? new IntersectionObserver((es) => (this.visible = es.some((e) => e.isIntersecting)))
        : null;
    this.io?.observe(host);
    this.resize();
    views.add(this);
    if (!raf) raf = requestAnimationFrame(loop);
  }

  // -- materials

  private mat(role: string, bag: Bag): ShaderMat {
    const s = STYLES[this.style];
    const m = new THREE.ShaderMaterial({
      uniforms: {
        uCol: { value: new THREE.Color(this.colors[role as keyof HoloColors] ?? this.colors.hull) },
        uHit: { value: new THREE.Color(this.colors.hit) },
        uTime: { value: 0 },
        uDmg: { value: new THREE.Vector3() },
        uDmgR: { value: 0 },
        uFres: { value: s.fres },
        uBase: { value: s.base },
        uScan: { value: s.scan },
        uAlpha: { value: 1 },
      },
      vertexShader: VS,
      fragmentShader: FS,
      transparent: true,
      depthWrite: false,
      depthFunc: THREE.LessEqualDepth,
      blending: THREE.AdditiveBlending,
      polygonOffset: true,
      polygonOffsetFactor: -1,
      polygonOffsetUnits: -1,
    }) as ShaderMat;
    m.userData.role = role;
    this.mats.add(m);
    bag.mats.push(m);
    return m;
  }
  private edge(role: string, bag: Bag): LineMat {
    const e = new THREE.LineBasicMaterial({
      color: this.colors[role as keyof HoloColors] ?? this.colors.hull,
      transparent: true,
      opacity: STYLES[this.style].edge,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    }) as LineMat;
    e.userData.role = role;
    e.userData.edge = true;
    this.mats.add(e);
    bag.mats.push(e);
    return e;
  }
  private tint(m: ShaderMat | LineMat) {
    const c = this.colors[(m.userData.lit ? "lit" : m.userData.role) as keyof HoloColors] ?? this.colors.hull;
    if ((m as ShaderMat).uniforms) (m as ShaderMat).uniforms.uCol.value.set(c);
    else (m as LineMat).color.set(c);
  }
  /** A ship's materials and its hold on the models, given back. */
  private discard(bag: Bag | undefined) {
    if (!bag) return;
    bag.painted?.dispose();
    bag.painted = undefined;
    this.discard(bag.worn);
    bag.worn = undefined;
    bag.lease.release();
    for (const m of bag.mats) {
      m.dispose();
      this.mats.delete(m);
    }
    bag.mats = [];
  }
  /** A model as a hologram: depth first (only the nearest surface glows), then the glow
   * and the edges. Guns are drawn over the hull: some stow inside it (the M80's nose
   * cannons) until weapons are out, and their state must show. The geometry and its outline
   * are the model's, shared with every other view; only the materials are this view's. */
  private holo(obj: Root, role: string, bag: Bag, gun?: number, spot?: string): Root {
    const meshes: THREE.Mesh[] = [];
    obj.traverse((o) => {
      if ((o as THREE.Mesh).isMesh) meshes.push(o as THREE.Mesh);
    });
    const m = this.mat(role, bag);
    const e = this.edge(role, bag);
    if (gun !== undefined) m.userData.gun = e.userData.gun = gun;
    if (spot !== undefined) m.userData.spot = e.userData.spot = spot;
    const over = role === "weapon" || role === "warn" || role === "off";
    if (over) {
      m.depthTest = false;
      e.depthTest = false;
    }
    for (const me of meshes) {
      if (role !== "hull") me.userData.holo = m;
      if (!me.geometry.attributes.normal) me.geometry.computeVertexNormals();
      if (!over) {
        const occ = new THREE.Mesh(me.geometry, OCCLUDE);
        occ.renderOrder = 0;
        me.add(occ);
      }
      me.material = m;
      me.renderOrder = over ? 3 : 1;
      const l = new THREE.LineSegments(edgesOf(me.geometry), e);
      l.renderOrder = over ? 4 : 2;
      me.add(l);
    }
    return obj;
  }

  // -- the shield ring

  /** Built once (the fixed parts in one piece, shared by every view); after that only what
   * changed: where the floor is, the tints, and the faces (``lib/shields.ts``: as many as the
   * ship has, each bar as long as its level, coloured as a health meter; low ones pulse). */
  private updateBase() {
    if (this.opts.mini || this.opts.dock) return;
    if (!this.ring) {
      const fixed = new THREE.ShaderMaterial({
        uniforms: { uCol: { value: new THREE.Color() } },
        vertexShader: RING_VS,
        fragmentShader: RING_FS,
        transparent: true,
        side: THREE.DoubleSide,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      });
      this.base.add(new THREE.Mesh(ringGeo(), fixed));
      this.ring = { fixed, arcs: [], layout: "" };
    }
    this.base.position.y = this.fit ? this.fit.floor : -0.4;
    (this.ring.fixed.uniforms.uCol.value as THREE.Color).set(this.colors.ring);
    const off = !!this.ship?.shieldsOff;
    const pieces = ringArcs(this.ship?.shields);
    const layout = pieces.map((p) => `${p.from}:${p.to}`).join(",");
    if (layout !== this.ring.layout) this.layRing(pieces, layout);
    this.lowShield = [];
    pieces.forEach((p, i) => {
      const arc = this.ring!.arcs[i];
      // To half a percent: less than a pixel of arc.
      const [a, b] = filled({ ...p, level: p.level == null ? null : Math.round(p.level * 200) / 200 });
      const span = `${a}:${b}`;
      if (arc.span !== span) {
        arc.bar.geometry.dispose();
        arc.bar.geometry = arcGeo(a, b);
        arc.glow.geometry.dispose();
        arc.glow.geometry = arcGeo(a, b, GLOW);
        arc.span = span;
      }
      const tone = shieldTone(p.level);
      const col = tone === "bad" ? this.colors.hit : tone === "warn" ? this.colors.warn : this.colors.data;
      arc.mat.color.set(col);
      arc.mat.opacity = off ? 0.25 : 1;
      arc.glowMat.color.set(col);
      arc.glowMat.opacity = off ? 0 : 0.22;
      arc.trackMat.color.set(this.colors.ring);
      if ((tone === "bad" || tone === "warn") && !off) this.lowShield.push(arc.mat);
    });
  }

  /** The faces' tracks and bars for a new layout of shields (another ship, or the first
   * reading of this one's faces). */
  private layRing(pieces: RingArc[], layout: string) {
    const ring = this.ring!;
    for (const arc of ring.arcs) disposeArc(this.base, arc);
    const basic = (op: number, blending: THREE.Blending = THREE.AdditiveBlending) =>
      new THREE.MeshBasicMaterial({ transparent: true, opacity: op, side: THREE.DoubleSide, blending, depthWrite: false });
    ring.arcs = pieces.map((p) => {
      const trackMat = basic(0.08);
      const track = new THREE.Mesh(arcGeo(p.from, p.to), trackMat);
      // The bar in its own colour, solid (added light washes out on a light page), over a
      // soft halo as the drawing's bars have.
      const glowMat = basic(0.22, THREE.NormalBlending);
      const glow = new THREE.Mesh(new THREE.BufferGeometry(), glowMat);
      const mat = basic(1, THREE.NormalBlending);
      const bar = new THREE.Mesh(new THREE.BufferGeometry(), mat);
      track.rotation.x = glow.rotation.x = bar.rotation.x = -Math.PI / 2;
      track.renderOrder = 1;
      glow.renderOrder = 2;
      bar.renderOrder = 3;
      this.base.add(track, glow, bar);
      return { bar, mat, glow, glowMat, track, trackMat, span: "" };
    });
    ring.layout = layout;
  }

  // -- fitting: the flight model sets the scale; the nose stays towards -Z

  private fitOf(obj: Root): Fit {
    const box = new THREE.Box3().setFromObject(obj);
    const size = box.getSize(new THREE.Vector3());
    const c = box.getCenter(new THREE.Vector3());
    const k = 1.75 / Math.max(size.x, size.y, size.z, 1e-6);
    return { k, c, half: size.clone().multiplyScalar(k / 2), floor: (box.min.y - c.y) * k - 0.06 };
  }
  private place(obj: Root, fit: Fit, bag: Bag): Root {
    const holder = new THREE.Group();
    holder.userData.bag = bag;
    holder.add(obj);
    obj.position.set(-fit.c.x, -fit.c.y, -fit.c.z);
    holder.scale.setScalar(fit.k);
    return holder;
  }
  private damageAt(): { at: THREE.Vector3; r: number } | null {
    const side = this.ship?.hit;
    if (!side || !this.fit) return null;
    if (side === "all") return { at: new THREE.Vector3(), r: 2.5 };
    const h = this.fit.half;
    const v = new THREE.Vector3();
    if (side.includes("left")) v.x = -h.x * 0.55;
    if (side.includes("right")) v.x = h.x * 0.55;
    if (side.includes("front")) v.z = -h.z * 0.6;
    if (side.includes("rear")) v.z = h.z * 0.6;
    return { at: v, r: 0.24 };
  }

  // -- loading

  /** Where a load has got to. The bar comes up only for a load that takes a moment: a ship
   * the page already holds is on show before anyone could read it. `unit` "" for a count. */
  private progress(label: string, got = 0, total = 0, unit: "MB" | "" = "MB") {
    if (this.loadEl.hidden && !this.loadTimer)
      this.loadTimer = window.setTimeout(() => {
        this.loadTimer = 0;
        this.loadEl.hidden = false;
      }, 250);
    const mb = (n: number) => decimals(n / 1048576, 1);
    if (total) {
      this.barEl.classList.remove("busy");
      this.barI.style.width = `${Math.min(100, (got / total) * 100).toFixed(1)}%`;
      this.loadTxt.textContent = this.opts.mini ? "" : unit ? t("holo.load.size", { label, got: mb(got), total: mb(total) }) : label;
    } else {
      this.barEl.classList.add("busy");
      this.loadTxt.textContent = this.opts.mini ? "" : label;
    }
  }
  private loaded() {
    clearTimeout(this.loadTimer);
    this.loadTimer = 0;
    this.loadEl.hidden = true;
    this.barI.style.width = "0";
  }

  private async fromFleetYards(ship: HoloShip, slug: string, landed: boolean, token: number, bag: Bag): Promise<{ root: Root; fitFrom: Root | null } | null> {
    const name = ship.name || slug;
    // (The bar's words are written as they're set, in the language the page is in.)
    this.progress(t("holo.load.finding", { name }));
    const model = await getJSON<{ media?: Record<string, { url?: string } | undefined> }>(`${FY}/models/${slug}/`);
    if (token !== this.token) return null;
    const media = model.media ?? {};
    // Downloading, then our own work on it (the bar says which).
    const mine: Progress = (got, total, done) => {
      if (token !== this.token) return;
      if (done) this.progress(t("holo.load.preparing", { name }));
      else this.progress(t("holo.load.loading", { name }), got, total);
    };
    // One model of a ship for every view of it, small ones too (lean.ts says why).
    const budget = BUDGET.ship;
    const get = (url: string) => bag.lease.take(glb(url, budget, mine));
    this.progress(t("holo.load.loading", { name })); // (another view may already be fetching it)
    if (landed) {
      const url = (media.landedHoloLite ?? media.landedHolo)?.url;
      if (!url) throw new Error("no landed model");
      return { root: this.holo(await get(url), "hull", bag), fitFrom: null };
    }
    type Port = {
      name: string;
      parent?: string | null;
      position?: number[];
      rotation?: number[];
      defaultItem?: string | null;
      stripped?: boolean;
      inParentHolo?: boolean;
      geometry?: boolean;
      types?: { type: string }[];
    };
    type Loadout = { holoHull?: { url?: string }; ports?: Port[]; items?: { scKey: string; holoUrl?: string }[] };
    const lp = ship.weapons ? await getJSON<Loadout>(`${FY}/models/${slug}/loadout-preview`).catch(() => null) : null;
    if (token !== this.token) return null;
    if (lp?.holoHull?.url) {
      const hull = await get(lp.holoHull.url);
      if (token !== this.token) return null;
      const root = new THREE.Group();
      root.add(this.holo(hull, "hull", bag));
      root.userData.slug = slug;
      // The ports: position and rotation in the model's frame (metres), nested ones relative
      // to their parent. The guns are the ones fitted (from the telemetry), placed on mounts
      // of their size, since the telemetry doesn't say which mount.
      const items = new Map((lp.items ?? []).map((i) => [i.scKey, i.holoUrl]));
      const nodes = new Map<string, THREE.Object3D>();
      const fitted = ship.fitted ? ship.fitted.map((f) => ({ ...f, used: false })) : null;
      const mounts: { node: THREE.Object3D; url: Promise<string | null | undefined> | string | undefined; role: string; gun?: number; spot: string }[] = [];
      const paths = portPaths(lp.ports ?? []);
      const spots = (root.userData.spots = new Map<string, THREE.Object3D>());
      const stock = (root.userData.stock = new Map<string, StockPort & { node: THREE.Object3D }>());
      const outside = this.opts.dock ? OUTSIDE : WEAPON_TYPES;
      const holds = new Map<string, string>();
      for (const [cls, url] of items) if (url) keepHolo(cls, url);
      for (const [i, p] of (lp.ports ?? []).entries()) {
        const n = new THREE.Object3D();
        n.position.fromArray(p.position ?? [0, 0, 0]);
        n.quaternion.fromArray(p.rotation ?? [0, 0, 0, 1]);
        (p.parent ? (nodes.get(p.parent) ?? root) : root).add(n);
        nodes.set(p.name, n);
        const { path: spot, known } = paths[i];
        if (known && !spots.has(spot)) spots.set(spot, n);
        const offset = { position: p.position ?? [0, 0, 0], rotation: p.rotation ?? [0, 0, 0, 1] };
        const carrier = p.parent ? holds.get(p.parent) : undefined;
        if (carrier && p.position) learned.set(placeKey(carrier, p.name), offset);
        holds.set(p.name, p.defaultItem ?? "");
        if (!stock.has(spot)) stock.set(spot, { cls: p.defaultItem ?? "", offset, known, inHull: !!p.defaultItem && !p.stripped, hidden: p.geometry === false, node: n });
        const types = (p.types ?? []).map((t) => t.type);
        if (!p.defaultItem || !p.stripped || p.inParentHolo || p.geometry === false || !types.some((t) => outside.includes(t))) continue;
        const missile = types.some((t) => FAINT.test(t));
        const gunSlot = !missile && types.includes("WeaponGun") && !/^mount_/.test(p.defaultItem);
        let url: Promise<string | null> | string | undefined = items.get(p.defaultItem);
        let state: GunState = "ready";
        let gun: number | undefined;
        if (gunSlot && fitted) {
          const size = sizeOf(p.defaultItem);
          const k = fitted.findIndex((f) => !f.used && (sizeOf(f.cls) === size || !size));
          if (k < 0) continue; // a mount with no gun on it stays empty
          fitted[k].used = true;
          gun = k;
          state = fitted[k].state;
          url = gunHolo(fitted[k].cls);
        }
        if (!url) continue;
        mounts.push({ node: n, url, gun, spot, role: missile ? "missile" : state === "notready" ? "warn" : state === "off" ? "off" : "weapon" });
      }
      let n = 0;
      await Promise.all(
        mounts.map(async (mt) => {
          try {
            const u = await mt.url;
            if (!u) throw new Error("no model");
            const part = await bag.lease.take(glb(u, BUDGET.part));
            if (token !== this.token) return;
            mt.node.add(this.holo(part, mt.role, bag, mt.gun, mt.spot));
          } catch {
            /* a part we can't find just isn't drawn */
          }
          if (token === this.token) this.progress(t("holo.load.weapons", { n: String(++n), total: String(mounts.length) }), n, mounts.length, "");
        }),
      );
      return { root, fitFrom: hull };
    }
    const url = (media.holoLite ?? media.holo)?.url;
    if (!url) throw new Error("no model");
    return { root: this.holo(await get(url), "hull", bag), fitFrom: null };
  }

  /** Show a ship (or the same one in a new state: landed, its guns, a hit, its shields). */
  async show(ship: HoloShip): Promise<void> {
    // Which guns, not their state: a gun that powers down only changes colour.
    const key = `${ship.source}|${ship.cls}|${!!ship.weapons}|${JSON.stringify(ship.fitted ? ship.fitted.map((f) => f.cls) : null)}`;
    const prevKey = this.key;
    this.ship = ship;
    this.key = key;
    const want = ship.landed ? "landed" : "flight";
    if (prevKey === key && this.roots[want]) {
      // Same model: only the pose, the guns' state, the shields or the hit changed.
      this.swapTo(this.roots[want]!);
      this.settle();
      return;
    }
    if (prevKey !== key) {
      this.dropRoots();
      this.fit = null;
    }
    const token = ++this.token;
    const say = (n: HoloNote | "") => this.opts.onNote?.(n);
    const none = () => {
      if (token !== this.token) return;
      this.empty();
      this.opts.onShown?.(false);
    };
    if (this.opts.realOnly && ship.source !== "fleetyards") return none();
    let bag: Bag = { lease: new Lease(), mats: [] };
    let kept = false;
    try {
      try {
        let got: { root: Root; fitFrom: Root | null } | null = null;
        const slug = ship.source === "fleetyards" ? await slugFor(ship.cls, ship.name) : null;
        if (token !== this.token) return;
        if (slug) {
          got = await this.fromFleetYards(ship, slug, !!ship.landed, token, bag);
          if (!got) return;
          say("");
        } else {
          if (this.opts.realOnly) return none();
          const gen = await genericShip(!!ship.landed, bag.lease);
          if (token !== this.token) return;
          got = { root: this.holo(gen.root, "hull", bag), fitFrom: gen.fitFrom };
          say(ship.source === "fleetyards" ? "none" : "");
        }
        if (token !== this.token) return;
        if (!this.fit || !ship.landed) this.fit = this.fitOf(got.fitFrom ?? got.root);
        this.roots[want] = this.place(got.root, this.fit, bag);
        kept = true;
      } catch {
        if (token !== this.token) return;
        if (this.opts.realOnly) return none();
        // FleetYards unreachable, or without this ship's files: the generic ship, same effect.
        this.dropRoots();
        this.discard(bag);
        bag = { lease: new Lease(), mats: [] };
        const gen = await genericShip(!!ship.landed, bag.lease);
        if (token !== this.token) return;
        const g = this.holo(gen.root, "hull", bag);
        this.fit = this.fitOf(gen.fitFrom ?? g);
        this.roots[want] = this.place(g, this.fit, bag);
        kept = true;
        say(ship.source === "fleetyards" ? "failed" : "");
      }
    } finally {
      // A load that was overtaken or failed gives back what it took.
      if (!kept) this.discard(bag);
    }
    this.loaded();
    this.swapTo(this.roots[want]!);
    this.settle();
    if (this.opts.dock) {
      this.light(this.lit);
      void this.dress();
      void this.paint();
      this.going = null;
      this.eye = { x: 0, y: 0, z: 0 };
      this.mount = null;
      this.whole = false;
      this.view_ ??= "angle"; // the next ship is seen from where the last one was
      this.left = VIEWS[this.view_];
      ({ yaw: this.yaw, pitch: this.pitch, close: this.close } = this.left);
      this.room.down = this.level(this.now);
      this.sayView();
      this.stale = true;
      this.opts.dock.onSettled();
    }
    this.opts.onShown?.(true);
  }

  /** Show an item from its model's file (decision 389.1), in a `dock` view. */
  async showItem(url: string, name: string, ship: boolean): Promise<void> {
    if (this.key === url) return;
    this.key = url;
    this.dropRoots();
    this.fit = null;
    const token = ++this.token;
    const bag: Bag = { lease: new Lease(), mats: [] };
    const mine: Progress = (got, total, done) => {
      if (token !== this.token) return;
      if (done) this.progress(t("holo.load.preparing", { name }));
      else this.progress(t("holo.load.loading", { name }), got, total);
    };
    this.progress(t("holo.load.loading", { name }));
    try {
      const got = await bag.lease.take(glb(url, ship ? BUDGET.ship : BUDGET.item, mine));
      if (token !== this.token) return this.discard(bag);
      const root = new THREE.Group();
      root.add(this.holo(got, "hull", bag));
      this.fit = this.fitOf(root);
      this.roots.flight = this.place(root, this.fit, bag);
    } catch {
      this.discard(bag);
      if (token !== this.token) return;
      this.key = "";
      this.empty();
      return this.opts.onShown?.(false);
    }
    this.loaded();
    ({ yaw: this.yaw, pitch: this.pitch, close: this.close } = this.left = this.start = { ...FRONT, close: 1 });
    this.room.down = this.level(this.now);
    this.swapTo(this.roots.flight);
    this.stale = true;
    this.opts.onShown?.(true);
  }

  /** The ship on show in its present state: shields, guns, the hit. */
  private settle() {
    this.updateBase();
    this.applyGuns();
    this.applyDamage();
  }

  /** Nothing on show: the ship fades out. */
  private empty() {
    this.loaded();
    this.dropRoots();
    this.fit = null;
    if (!this.active) return;
    this.fadeTo([{ obj: this.active, from: 1, to: 0, remove: true }]);
    this.active = null;
  }

  /** The ships kept for this model aren't wanted any more. One still on show is let go when
   * it has faded out (unshow). */
  private dropRoots() {
    this.lay(false); // a hologram fades, a painted hull can't
    for (const r of Object.values(this.roots)) if (r && r.parent !== this.world) this.discard(r.userData.bag as Bag);
    this.roots = {};
    this.dressed = null;
  }
  /** Off the stage; and let go, unless it's kept for a change of pose. */
  private unshow(obj: Root) {
    this.world.remove(obj);
    if (!Object.values(this.roots).includes(obj)) this.discard(obj.userData.bag as Bag);
  }
  private fadeTo(next: { obj: Root; from: number; to: number; remove?: boolean }[]) {
    // A fade cut short mustn't leave what was going behind.
    for (const f of this.fade) if (f.remove && !next.some((n) => n.obj === f.obj && !n.remove)) this.unshow(f.obj);
    this.fade = next;
    this.fadeT = 0;
  }

  private swapTo(root: Root) {
    if (this.active === root) return;
    const old = this.active;
    this.active = root;
    this.world.add(root);
    const next: { obj: Root; from: number; to: number; remove?: boolean }[] = [{ obj: root, from: 0, to: 1 }];
    if (old) next.push({ obj: old, from: 1, to: 0, remove: true });
    this.fadeTo(next);
  }
  private setAlpha(obj: Root, a: number) {
    obj.traverse((o) => {
      const m = (o as THREE.Mesh).material as ShaderMat | LineMat | undefined;
      if (!m) return;
      if ((m as ShaderMat).uniforms) (m as ShaderMat).uniforms.uAlpha.value = a;
      else if ((m as LineMat).userData?.edge) (m as LineMat).opacity = STYLES[this.style].edge * a;
    });
  }
  private applyDamage() {
    const d = this.damageAt();
    for (const m of this.mats)
      if ((m as ShaderMat).uniforms) {
        const u = (m as ShaderMat).uniforms;
        u.uDmgR.value = d && m.userData.role === "hull" ? d.r : 0;
        if (d) u.uDmg.value.copy(d.at);
      }
  }
  /** Each fitted gun in its state's colour: ready, not ready, off. */
  private applyGuns() {
    const fitted = this.ship?.fitted;
    for (const m of this.mats) {
      const k = m.userData.gun;
      if (k === undefined) continue;
      const state = fitted?.[k]?.state ?? "ready";
      m.userData.role = state === "notready" ? "warn" : state === "off" ? "off" : "weapon";
      this.tint(m);
    }
  }

  /** The design changed: new tints and a new effect. Nothing is rebuilt. */
  setStyle(style: HoloStyle, colors: Partial<HoloColors>) {
    this.style = style;
    Object.assign(this.colors, colors);
    const s = STYLES[style];
    for (const m of this.mats) {
      this.tint(m);
      if ((m as ShaderMat).uniforms) {
        const u = (m as ShaderMat).uniforms;
        u.uHit.value.set(this.colors.hit);
        u.uFres.value = s.fres;
        u.uBase.value = s.base;
        u.uScan.value = s.scan;
      } else {
        (m as LineMat).opacity = s.edge;
      }
    }
    if (this.ring) this.updateBase();
    this.stale = true;
  }

  // -- Spacedock's view

  /** Draw again: something changed. */
  wake() {
    this.stale = true;
  }

  /** The places to say the screen's point of, each with others to go by when it has none. */
  setMarks(marks: Record<string, string[][]>) {
    this.marks = marks;
    this.stale = true;
  }

  /** What's on the ship that it doesn't come with (decision 385.1). */
  setParts(worn: WornPart[]) {
    this.worn = worn;
    void this.dress();
  }

  /** The parts that are wanted onto the ship that's here. What's there stays until all of them
   * are ready, so nothing blinks out; a change that comes meanwhile goes instead. */
  private async dress() {
    const ship = this.active;
    const root = ship?.children[0];
    const stock = root?.userData.stock as Map<string, StockPort & { node: THREE.Object3D }> | undefined;
    // (One that's fading out keeps what it had: the next one is on its way.)
    if (!ship || !stock || !Object.values(this.roots).includes(ship)) return;
    const want = refits(stock, this.worn, learned);
    const key = want.map((w) => `${w.spot}=${w.part.cls}`).join("|");
    const turn = ++this.dressing;
    if (key === (this.dressed?.key ?? "")) return;
    const bag: Bag = { lease: new Lease(), mats: [] };
    const made = new Map<string, THREE.Object3D>();
    await Promise.all(
      want.map(async (w) => {
        const n = new THREE.Object3D();
        n.position.fromArray(w.offset.position);
        n.quaternion.fromArray(w.offset.rotation);
        made.set(w.spot, n);
        if (!w.drawn) return;
        try {
          const url = await partHolo(w.part.cls, w.part.name);
          if (!url || turn !== this.dressing) return;
          const model = await bag.lease.take(glb(url, BUDGET.part));
          if (turn === this.dressing) n.add(this.holo(model, FAINT.test(w.part.kind) ? "missile" : "weapon", bag, undefined, w.spot));
        } catch {
          /* a part we can't find just isn't drawn */
        }
      }),
    );
    if (turn !== this.dressing || this.active !== ship) return this.discard(bag);
    this.undress();
    (ship.userData.bag as Bag).worn = bag; // let go with the ship
    const hidden: THREE.Object3D[] = [];
    for (const w of want) {
      const n = made.get(w.spot)!;
      if (w.on !== null) made.get(w.on)!.add(n);
      else {
        const { node } = stock.get(w.spot)!;
        node.visible = false;
        hidden.push(node);
        node.parent!.add(n);
      }
    }
    this.dressed = { key, hidden, spots: new Map(want.filter((w) => w.known).map((w) => [w.spot, made.get(w.spot)!])), tops: want.filter((w) => w.on === null).map((w) => made.get(w.spot)!) };
    this.light(this.lit);
    if (this.mount && !this.whole) this.turnTo(this.mount, this.strip);
  }

  /** In a livery, by FleetYards' id for it, "" for the paint it comes in, or as the hologram:
   * null (decision 386.1). */
  setCoat(coat: string | null) {
    if (coat === this.coat) return;
    this.coat = coat;
    void this.paint();
  }
  private async paint() {
    const ship = this.active;
    if (!ship || !Object.values(this.roots).includes(ship)) return;
    const turn = ++this.painting;
    const coat = this.coat;
    const still = () => turn === this.painting && this.active === ship;
    const say = (state: CoatState) => {
      this.loaded();
      this.lay(state === "on");
      this.opts.dock?.onCoat(state);
    };
    const bag = ship.userData.bag as Bag;
    clearTimeout(this.washing);
    if (coat === null) {
      // Beside a game its memory is the game's, unless it's only a moment.
      this.washing = window.setTimeout(() => {
        bag.painted?.dispose();
        bag.painted = undefined;
        this.hull = null;
      }, PAINT_IDLE_MS);
      return say("");
    }
    const slug = ship.children[0].userData.slug as string | undefined;
    try {
      const file = slug ? await hullOf(slug) : null;
      const has = slug && coat ? (await coatsOf(slug)).get(coat)?.coat : null;
      if (!still()) return;
      if (!file || (coat && !has)) return say("none");
      if (file.bytes > PAINTED_MAX) return say("big");
      if (!bag.painted) {
        // Once, however many liveries are tried while it loads.
        if (this.hull?.ship !== ship) this.hull = { ship, ready: this.paintable(file.url, ship) };
        const { hull } = this;
        try {
          await hull.ready;
        } catch (e) {
          if (this.hull === hull) this.hull = null;
          throw e;
        }
        if (!still()) return;
      }
      if (bag.painted!.now !== coat) this.progress(t("holo.load.painting"));
      if ((await bag.painted!.wear(coat, has ?? null, still)) && still()) {
        this.opts.dock?.onPainted?.(coat, bag.painted!.paint);
        say("on");
      }
    } catch {
      if (still()) say("failed");
    }
  }
  /** Its painted hull, on the ship and out of sight, unless the ship went meanwhile. */
  private async paintable(url: string, ship: Root): Promise<void> {
    const here = () => this.active === ship;
    const buf = await download(url, (got, total, done) => here() && this.coat !== null && this.progress(t(done ? "holo.load.paint_preparing" : "holo.load.paint_loading"), got, total));
    const painted = await inTurn(async () => {
      if (!here()) throw new Error("another ship");
      return PaintedShip.of(await parseGlb(coarse ? withoutDecals(buf) : buf));
    });
    if (!here()) {
      painted.dispose();
      throw new Error("another ship");
    }
    painted.root.visible = false;
    (ship.userData.bag as Bag).painted = painted;
    ship.children[0].add(painted.root);
  }
  /** The ship painted, with its parts in metal; or the hologram again. */
  private lay(on: boolean) {
    const ship = this.active;
    const painted = (ship?.userData.bag as Bag | undefined)?.painted;
    if (!ship || (on && !painted)) return;
    this.solid = on;
    const root = ship.children[0];
    if (root.userData.slug) root.children[0].visible = !on;
    if (painted) painted.root.visible = on;
    PICKED.emissive.set(this.colors.lit ?? "#8a5a12").multiplyScalar(0.45);
    root.traverse((o) => {
      const own = o.userData.holo as ShaderMat | undefined;
      if (!own) return;
      (o as THREE.Mesh).material = on ? (own.userData.lit ? PICKED : METAL) : own;
      for (const c of o.children) if (c instanceof THREE.LineSegments || (c as THREE.Mesh).material === OCCLUDE) c.visible = !on;
    });
    this.stale = true;
  }
  /** As it comes again. */
  private undress() {
    const was = this.dressed;
    this.dressed = null;
    if (!was) return;
    for (const n of was.tops) n.removeFromParent();
    for (const n of was.hidden) n.visible = true;
    const own = this.active?.userData.bag as Bag | undefined;
    this.discard(own?.worn);
    if (own) own.worn = undefined;
  }

  /** These places' parts, and what's on them, stand out. */
  light(spots: string[]) {
    this.lit = spots;
    for (const m of this.mats) {
      const at = m.userData.spot;
      if (at === undefined) continue;
      m.userData.lit = [...spots, ...(this.hovered === null ? [] : [this.hovered])].some((s) => at === s || at.startsWith(`${s}/`));
      // Over the hull while it's picked: some racks are stowed in it.
      m.depthTest = !m.userData.lit && !["weapon", "warn", "off"].includes(m.userData.role);
      this.tint(m);
    }
    if (this.solid) this.lay(true);
    this.stale = true;
  }

  /** The places that can be picked, each with others to go by when nobody says where it is. */
  setPlaces(places: string[][]) {
    this.places = places;
    this.hover(null);
  }

  /** What's drawn of the ship's parts now, each with its place. */
  private partsShown(): { mesh: THREE.Mesh; spot: string }[] {
    const out: { mesh: THREE.Mesh; spot: string }[] = [];
    const walk = (o: THREE.Object3D) => {
      if (!o.visible) return;
      const spot = (o.userData.holo as ShaderMat | undefined)?.userData.spot;
      if (spot !== undefined) out.push({ mesh: o as THREE.Mesh, spot });
      o.children.forEach(walk);
    };
    if (this.active) walk(this.active);
    return out;
  }

  /** The place at a point of the view, by `nearest`: a part there, or one within `reach` pixels. */
  private placeAt(x: number, y: number, reach: number): string | null {
    if (!this.active || !this.places.length) return null;
    const can = new Set(this.places.map((p) => p[0]));
    const parts = this.partsShown();
    const on = (dx: number, dy: number): string | null => {
      this.ray.setFromCamera(new THREE.Vector2(((x + dx) / this.cssW) * 2 - 1, 1 - ((y + dy) / this.cssH) * 2), this.persp);
      let best: { spot: string; far: number } | null = null;
      for (const { mesh, spot } of parts) {
        const hit = this.ray.intersectObject(mesh, false)[0];
        if (hit && (!best || hit.distance < best.far)) best = { spot, far: hit.distance };
      }
      return best && pickableOf(best.spot, can);
    };
    const marks = this.places.flatMap((paths) => {
      const node = paths.map((p) => this.spot(p)).find((n) => n);
      if (!node) return [];
      const v = node.getWorldPosition(this.v3).project(this.persp);
      return [{ spot: paths[0], away: Math.hypot(((v.x + 1) / 2) * this.cssW - x, ((1 - v.y) / 2) * this.cssH - y) }];
    });
    return nearest(on, marks, reach);
  }

  /** The mouse is at a point, or gone: what's under it lights up, and the page hears of it. Looked
   * for once a frame at most. */
  private hover(at: [number, number] | null) {
    this.pointer = at;
    if (!at) return this.over(null);
    if (this.looking) return;
    this.looking = requestAnimationFrame(() => {
      this.looking = 0;
      const p = this.pointer;
      if (p && !this.drag) this.over(this.placeAt(p[0], p[1], 10));
    });
  }
  private over(spot: string | null) {
    if (spot === this.hovered) return;
    this.hovered = spot;
    this.canvas.style.cursor = spot ? "pointer" : "";
    this.light(this.lit);
    this.opts.dock?.onHover(spot, this.pointer ?? [0, 0]);
  }

  /** The low strip a mount is shown in, if it is. */
  private strip: { w: number; h: number } | null = null;

  /** How much of the left and the right is covered. */
  setRoom(left: number, right: number) {
    if (this.aim.left !== left || this.aim.right !== right) this.go({ left, right });
  }

  /** Close to the first of these places that's known, which faces the viewer; null: the whole
   * ship, as it was left. ``strip``: it's shown in a low strip of this size. */
  turnTo(spots: string[] | null, strip: { w: number; h: number } | null = null) {
    this.strip = strip;
    const node = spots?.map((s) => this.spot(s)).find((n) => n);
    this.mount = node ? spots : null;
    this.whole = false;
    this.sayView();
    // Nobody says where it is: the whole ship, which is as near as it gets.
    if (!node || !this.fit) return this.goBack();
    const at = node.getWorldPosition(this.v3);
    const { yaw, pitch } = faceOn(at, this.fit.half);
    const near = 0.8; // of the way to it, so it's seen on the ship and not in the very middle
    this.go({ yaw: shortWay(this.yaw, yaw), pitch, close: closeUp(1.75 / this.fit.k) * (strip ? stripUp({ ...strip, half: this.fit.half, pitch, fov: this.persp.fov }) : 1), x: at.x * near, y: at.y * near, z: at.z * near });
  }

  /** The whole ship from one side. With a mount open that stays so, its part still lit. */
  look(view: DockLook) {
    this.view_ = view;
    this.left = VIEWS[view];
    this.whole = !!this.mount;
    this.sayView();
    this.goBack();
  }
  private goBack() {
    this.go({ yaw: shortWay(this.yaw, this.left.yaw), pitch: this.left.pitch, close: this.left.close, x: 0, y: 0, z: 0 });
  }
  private sayView() {
    this.opts.dock?.onView(this.mount && !this.whole ? null : this.view_);
  }
  /** The mouse's wheel brings the ship closer: only where that takes no scrolling away. */
  setWheel(on: boolean) {
    this.wheels = on;
  }

  private spot(path: string): THREE.Object3D | undefined {
    // (The holder's only child is the ship.)
    return this.dressed?.spots.get(path) ?? (this.active?.children[0]?.userData.spots as Map<string, THREE.Object3D> | undefined)?.get(path);
  }

  /** Where the view is, or where it's on its way to. */
  private get aim(): Aim {
    return this.going?.to ?? this.now;
  }

  private get now(): Aim {
    return { yaw: this.yaw, pitch: this.pitch, close: this.close, ...this.room, ...this.eye };
  }

  /** On to somewhere else, from wherever it is now: what isn't said stays as it was wanted. */
  private go(change: Partial<Aim>) {
    const to = { ...this.aim, ...change };
    this.going = { from: this.now, to: { ...to, down: this.level(to) }, t: calm() || !this.active ? 1 : 0 };
    this.lastDraw = performance.now(); // it was still until now: the way there starts here
    this.stale = true;
  }

  /** How far down it's drawn: the whole ship in the middle, a mount where it's looked at. */
  private level({ x, y, z, left, right, pitch, close }: Aim): number {
    if (!this.fit || x || y || z) return 0;
    return middled({ w: this.cssW, h: this.cssH, half: this.fit.half, fov: this.persp.fov, left, right, pitch }, close);
  }

  /** This close, by the wheel or two fingers. */
  private bring(close: number) {
    this.going = null;
    this.close = close;
    if (!this.mount) this.left = { ...this.left, close };
    this.relevel();
    this.stale = true;
  }

  /** Turned or brought closer by hand: it stays in the middle. Close to a mount, or on the way
   * from one, what's looked at is there already. */
  private relevel() {
    const { x, y, z } = this.eye;
    if (this.opts.dock && !x && !y && !z) this.room.down = this.level(this.now);
  }

  private step(dt: number) {
    const g = this.going;
    if (!g) return;
    g.t = Math.min(1, g.t + dt / 0.42);
    const e = 1 - (1 - g.t) ** 3;
    const at = (k: keyof Aim) => g.from[k] + (g.to[k] - g.from[k]) * e;
    [this.yaw, this.pitch, this.close] = [at("yaw"), at("pitch"), at("close")];
    this.room = { left: at("left"), right: at("right"), down: at("down") };
    this.eye = { x: at("x"), y: at("y"), z: at("z") };
    if (g.t < 1) return;
    this.going = null;
    if (!this.settling) return;
    this.settling = false;
    this.opts.dock!.onSettled(); // the marks of this very frame come next
  }

  /** Where the camera is for a ship alone, in the part of the view nothing covers. */
  private aimDock() {
    const [w, h] = [this.cssW, this.cssH];
    const half = this.fit?.half ?? this.v3.set(0.8, 0.3, 0.8);
    const d = dockDistance({ w, h, half, pitch: this.pitch, fov: this.persp.fov, ...this.room }) / this.close + nearSide(half);
    const { x, y, z } = this.eye;
    this.persp.position.set(x + Math.sin(this.yaw) * Math.cos(this.pitch) * d, y + Math.sin(this.pitch) * d, z + Math.cos(this.yaw) * Math.cos(this.pitch) * d);
    this.persp.up.set(0, 1, 0);
    this.persp.lookAt(x, y, z);
    this.persp.setViewOffset(w, h, -(this.room.left - this.room.right) / 2, -this.room.down, w, h);
    this.persp.updateMatrixWorld();
  }

  private sayMarks() {
    const out: Record<string, ([number, number] | null)[]> = {};
    for (const [id, places] of Object.entries(this.marks))
      out[id] = places.map((paths) => {
        const node = paths.map((p) => this.spot(p)).find((n) => n);
        if (!node) return null;
        const v = node.getWorldPosition(this.v3).project(this.persp);
        return [((v.x + 1) / 2) * this.cssW, ((1 - v.y) / 2) * this.cssH];
      });
    this.opts.dock!.onMarks(out);
  }

  /** Turn by itself, or stay where it's put. */
  setSpin(on: boolean) {
    this.spinning = on;
  }

  /** Seen from here (none: the start), unless it's being dragged. */
  setAngle(a: Angle | null) {
    if (this.drag) return;
    ({ yaw: this.yaw, pitch: this.pitch } = a ?? START);
  }

  setView(v: "orbit" | "top") {
    this.view = v;
    this.host.dataset.view = v;
    this.resize();
  }

  /** Each shield face's value, placed beside its arc as the ship turns. */
  setLabels(map: Partial<Record<Face, HTMLElement>> | null) {
    this.labels = map;
    this.resize();
  }

  private resize() {
    const w = this.host.clientWidth;
    const h = this.host.clientHeight;
    if (!w || !h) return;
    // Spacedock gave the ship more room or less as it opened or closed a mount: it's on its way
    // to where it goes in that, and starts from where it was on the screen.
    if (this.going && this.going.t < 1 && this.fit && this.cssW && (w !== this.cssW || h !== this.cssH)) {
      const was = { w: this.cssW, h: this.cssH, half: this.fit.half, pitch: this.pitch, fov: this.persp.fov, ...this.room };
      const held = heldIn(was, this.close, { w, h });
      this.room = { left: held.left, right: held.right, down: held.down };
      this.close = held.close;
      this.going = { ...this.going, from: this.now, t: 0 };
      this.lastDraw = performance.now();
    }
    this.cssW = w;
    this.cssH = h;
    if (this.going) this.going.to.down = this.level(this.going.to);
    else this.relevel();
    this.stale = true;
    let hw = 0;
    let hh = 0;
    for (const el of Object.values(this.labels ?? {})) {
      if (!el?.isConnected) continue;
      hw = Math.max(hw, el.offsetWidth / 2);
      hh = Math.max(hh, el.offsetHeight / 2);
    }
    this.labelHalf = [hw, hh];
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    this.w = Math.round(w * dpr);
    this.h = Math.round(h * dpr);
    this.canvas.width = this.w;
    this.canvas.height = this.h;
    const a = w / h;
    this.persp.aspect = a;
    this.persp.updateProjectionMatrix();
    // Top view: the ring fits, with room around it (in pixels) for the shield labels.
    const pad = this.labels ? 44 : 10;
    const need = (px: number) => (1.34 * (px / 2)) / Math.max(20, px / 2 - pad);
    const s = (a >= 1 ? Math.max(need(h), need(w) / a) : Math.max(need(w), need(h) * a)) / (this.opts.zoom ?? 1);
    if (a >= 1) Object.assign(this.ortho, { left: -s * a, right: s * a, top: s, bottom: -s });
    else Object.assign(this.ortho, { left: -s, right: s, top: s / a, bottom: -s / a });
    this.ortho.updateProjectionMatrix();
    // A canvas of another size is empty until it's drawn, which would be a blink.
    if (this.opts.dock && this.active) this.frame(performance.now(), true, true);
  }

  /** One frame, through the shared renderer, copied into this view's canvas. */
  frame(now: number, beat: boolean, slowBeat: boolean) {
    const dt = Math.min(0.05, (now - this.lastT) / 1000);
    this.lastT = now;
    if (!this.visible || !this.w || !this.h || !this.ctx2d) return;
    // On the shared beats (a big view every one, a small view every other), and every frame
    // while it's dragged or a ship fades in.
    if (this.opts.dock) {
      if (!(this.stale || this.fade.length || this.drag || (this.going && beat))) return;
      this.stale = false;
    } else if (!(this.fade.length || this.drag || (this.opts.mini ? slowBeat : beat))) return;
    const since = Math.min(0.1, (now - this.lastDraw) / 1000);
    this.lastDraw = now;
    const r = shared();
    if (!r) return;
    const t = this.opts.dock ? 0 : now / 1000; // its lines don't run: it's drawn now and then
    for (const m of this.mats) if ((m as ShaderMat).uniforms) (m as ShaderMat).uniforms.uTime.value = t;
    if (this.fade.length) {
      this.fadeT = Math.min(1, this.fadeT + dt / 0.45);
      for (const f of this.fade) this.setAlpha(f.obj, f.from + (f.to - f.from) * this.fadeT);
      if (this.fadeT >= 1) {
        for (const f of this.fade) if (f.remove) this.unshow(f.obj);
        this.fade = [];
      }
    }
    for (const m of this.lowShield) m.opacity = 0.6 + 0.4 * (0.5 + 0.5 * Math.sin(t * 3));
    let cam: THREE.Camera;
    if (this.opts.dock) {
      this.step(since);
      this.aimDock();
      cam = this.persp;
    } else if (this.view === "top") {
      this.ortho.position.set(0, 20, 0);
      this.ortho.up.set(0, 0, -1);
      this.ortho.lookAt(0, 0, 0);
      cam = this.ortho;
    } else {
      if (!this.drag && this.spinning) this.yaw += this.spin * (this.opts.mini ? Math.max(dt, 0.066) : since);
      // Fit the ring and the ship's height inside the frame, whatever its shape.
      const a = this.persp.aspect || 1;
      const vf = (this.persp.fov * Math.PI) / 360;
      const hf = Math.atan(Math.tan(vf) * a);
      const rh = this.opts.mini ? 0.95 : this.labels ? 1.55 : 1.36;
      const rv = rh * Math.sin(this.pitch) + (this.labels ? 0.62 : 0.5);
      const d = Math.max(rh / Math.sin(hf), rv / Math.sin(vf)) / (this.opts.zoom ?? 1);
      this.persp.position.set(
        Math.sin(this.yaw) * Math.cos(this.pitch) * d,
        Math.sin(this.pitch) * d,
        Math.cos(this.yaw) * Math.cos(this.pitch) * d,
      );
      this.persp.up.set(0, 1, 0);
      this.persp.lookAt(0, (this.fit ? this.fit.floor : -0.4) * 0.35, 0);
      cam = this.persp;
    }
    // Draw at this view's size in the corner of the shared canvas, then copy it out.
    const size = r.getSize(new THREE.Vector2());
    if (size.x < this.w || size.y < this.h) r.setSize(Math.max(size.x, this.w), Math.max(size.y, this.h), false);
    const full = r.getSize(new THREE.Vector2());
    r.setViewport(0, 0, this.w, this.h);
    // Only a painted ship has light on it: every view shares the renderer, not the scene.
    this.scene.environment = this.solid ? studio(r) : null;
    if (this.sun) this.sun.visible = this.solid;
    r.toneMapping = this.solid ? THREE.NeutralToneMapping : THREE.NoToneMapping;
    r.render(this.scene, cam);
    this.ctx2d.clearRect(0, 0, this.w, this.h);
    this.ctx2d.drawImage(r.domElement, 0, full.y - this.h, this.w, this.h, 0, 0, this.w, this.h);
    if (this.labels) this.placeLabels(cam);
    if (this.opts.dock) this.sayMarks();
  }

  private placeLabels(cam: THREE.Camera) {
    const w = this.cssW;
    const h = this.cssH;
    const [hw, hh] = this.labelHalf;
    const y = this.fit ? this.fit.floor : -0.4;
    const R = 1.3;
    const px = (v: THREE.Vector3): [number, number] => [((v.x + 1) / 2) * w, ((1 - v.y) / 2) * h];
    const [cx, cy] = px(this.v3.set(0, y, 0).project(cam));
    for (const [face, el] of Object.entries(this.labels ?? {}) as [Face, HTMLElement][]) {
      if (!el?.isConnected) continue;
      const a = (FACES[face] * Math.PI) / 180;
      let [x, yy] = px(this.v3.set(Math.cos(a) * R, y, -Math.sin(a) * R).project(cam));
      const dx = x - cx;
      const dy = yy - cy;
      const l = Math.hypot(dx, dy) || 1;
      x += (dx / l) * 24;
      yy += (dy / l) * 20;
      // Kept inside the stage: a label past its edge is cut off, and counts as the panel
      // overflowing, so PanelFrame's fit would draw the whole panel smaller (issue #284).
      x = Math.min(Math.max(x, hw), Math.max(hw, w - hw));
      yy = Math.min(Math.max(yy, hh), Math.max(hh, h - hh));
      el.style.transform = `translate(${x.toFixed(1)}px, ${yy.toFixed(1)}px) translate(-50%, -50%)`;
      el.style.visibility = this.active ? "visible" : "hidden";
    }
  }

  /** The view is going: everything it made is freed, and its models given back. */
  dispose() {
    views.delete(this);
    this.token++;
    clearTimeout(this.loadTimer);
    clearTimeout(this.washing);
    cancelAnimationFrame(this.looking);
    this.ro?.disconnect();
    this.io?.disconnect();
    for (const r of new Set([...Object.values(this.roots), ...this.world.children])) this.discard(r?.userData.bag as Bag | undefined);
    this.roots = {};
    this.world.clear();
    this.active = null;
    this.fade = [];
    this.mats.clear();
    if (this.ring) {
      this.ring.fixed.dispose();
      for (const arc of this.ring.arcs) disposeArc(this.base, arc);
      this.ring = null;
    }
    this.base.clear();
    this.lowShield = [];
    // A canvas keeps its pixels until it's collected, and Safari counts them against the page.
    this.canvas.width = this.canvas.height = 0;
    this.host.innerHTML = "";
  }
}
