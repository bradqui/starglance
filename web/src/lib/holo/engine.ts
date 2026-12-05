// Ship holograms (spec decision 53): the real model from FleetYards, or a generic ship of our
// own, drawn as a hologram with the shield arcs on the same plane. Loaded only when a page
// shows one (it brings three.js).
//
// Browsers give a page only about 16 WebGL contexts, and the fleet page can show dozens of
// cards, so every view draws through one shared renderer and copies its frame into its own
// 2D canvas. Small views draw at a quarter of the rate; views off screen don't draw.

import * as THREE from "three";
import { DRACOLoader } from "three/examples/jsm/loaders/DRACOLoader.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { FY, getJSON, gunHolo, sizeOf, slugFor } from "./models";

export type HoloStyle = "holo" | "glass" | "screen" | "flat";
export type GunState = "ready" | "notready" | "off";
export type Face = "front" | "right" | "rear" | "left";

export interface HoloColors {
  hull: string;
  weapon: string;
  missile: string;
  warn: string;
  off: string;
  hit: string;
  data: string;
  ring: string;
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
  /** Each shield face 0..1; null when the game doesn't say (all four at full). */
  shields?: Partial<Record<Face, number>> | null;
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
   * has none, or it didn't load); "" otherwise: which model it is goes without saying. */
  onNote?: (note: string) => void;
  /** FleetYards' model or nothing: never the generic ship (the fleet page's cards). */
  realOnly?: boolean;
  /** Whether a ship is on show, each time that's settled. */
  onShown?: (shown: boolean) => void;
}

// ---------------------------------------------------------------- loading files

const WEAPON_TYPES = ["WeaponGun", "Turret", "MissileLauncher", "Missile", "TractorBeam", "WeaponMining", "UtilityTurret"];
let loader: GLTFLoader | null = null;
const getLoader = () =>
  (loader ??= new GLTFLoader().setDRACOLoader(new DRACOLoader().setDecoderPath(`${import.meta.env.BASE_URL}draco/`)));
const glbs = new Map<string, Promise<THREE.Object3D>>();

/** A model file: downloaded with progress (the file host sends its size), parsed once per
 * page, a copy each time. */
function getGlb(url: string, onProgress?: (got: number, total: number) => void): Promise<THREE.Object3D> {
  let p = glbs.get(url);
  if (!p) {
    p = (async () => {
      const r = await fetch(url, { credentials: "omit", referrerPolicy: "no-referrer" });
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
        onProgress?.(buf.byteLength, buf.byteLength);
      }
      const g = await new Promise<{ scene: THREE.Object3D }>((res, rej) => getLoader().parse(buf, "", res, rej));
      return g.scene;
    })();
    p.catch(() => glbs.delete(url));
    glbs.set(url, p);
  }
  return p.then((s) => s.clone(true));
}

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
// in only if the file can't be loaded.
const GENERIC_URL = new URL("./generic-ship.glb", import.meta.url).href;

async function genericShip(landed: boolean): Promise<{ root: THREE.Object3D; fitFrom: THREE.Object3D | null }> {
  try {
    const ship = await getGlb(GENERIC_URL);
    if (!landed) return { root: ship, fitFrom: null };
    // Fitted to the ship without its gear, so lowering the gear doesn't resize it.
    const plain = await getGlb(GENERIC_URL);
    ship.add(landingGear(ship));
    return { root: ship, fitFrom: plain };
  } catch {
    return { root: legacyShip(), fitFrom: null };
  }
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
    canvas.addEventListener("webglcontextrestored", () => (lost = false));
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: false });
    renderer.setPixelRatio(1);
    renderer.setClearColor(0x000000, 0);
    renderer.autoClear = true;
  } catch {
    renderer = null;
  }
  return renderer;
}

function loop(now: number) {
  raf = views.size ? requestAnimationFrame(loop) : 0;
  if (document.hidden || lost) return;
  for (const v of views) v.frame(now);
}

// ---------------------------------------------------------------- a view

const FACES: Record<Face, number> = { front: 90, right: 0, rear: 270, left: 180 };
const reducedMotion = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;

type Root = THREE.Object3D;
type Fit = { k: number; c: THREE.Vector3; half: THREE.Vector3; floor: number };
type ShaderMat = THREE.ShaderMaterial & { userData: { role: string } };
type LineMat = THREE.LineBasicMaterial & { userData: { role: string; edge: boolean } };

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
  private yaw = 0.8;
  private pitch = 0.42;
  private spin = reducedMotion() ? 0 : 0.18;
  private drag: { x: number; y: number } | null = null;
  private ship: HoloShip | null = null;
  private key = "";
  private token = 0;
  private roots: Partial<Record<"flight" | "landed", Root>> = {};
  private active: Root | null = null;
  private fade: { obj: Root; from: number; to: number; remove?: boolean }[] = [];
  private fadeT = 0;
  private mats = new Set<ShaderMat | LineMat>();
  private lowShield: THREE.MeshBasicMaterial[] = [];
  private fit: Fit | null = null;
  private labels: Partial<Record<Face, HTMLElement>> | null = null;
  private v3 = new THREE.Vector3();
  private w = 0;
  private h = 0;
  private visible = true;
  private lastDraw = 0;
  private lastT = performance.now();
  private ro: ResizeObserver | null = null;
  private io: IntersectionObserver | null = null;

  constructor(host: HTMLElement, opts: HoloOptions) {
    this.host = host;
    this.opts = opts;
    this.style = opts.style;
    this.view = opts.view ?? "orbit";
    this.colors = {
      hull: "#5fd4e8",
      weapon: "#e8f6ff",
      missile: "#5fd4e8",
      warn: "#ffb020",
      off: "#4a5562",
      hit: "#ff4d5e",
      data: "#5fd4e8",
      ring: "#5fd4e8",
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

    if (!opts.mini) {
      this.canvas.addEventListener("pointerdown", (e) => {
        if (this.view !== "orbit") return;
        this.drag = { x: e.clientX, y: e.clientY };
        this.canvas.setPointerCapture(e.pointerId);
      });
      this.canvas.addEventListener("pointermove", (e) => {
        if (!this.drag) return;
        this.yaw -= (e.clientX - this.drag.x) * 0.008;
        this.pitch = Math.max(-0.15, Math.min(1.25, this.pitch + (e.clientY - this.drag.y) * 0.006));
        this.drag = { x: e.clientX, y: e.clientY };
      });
      this.canvas.addEventListener("pointerup", () => (this.drag = null));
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

  private mat(role: string): ShaderMat {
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
    return m;
  }
  private edge(role: string): LineMat {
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
    return e;
  }
  /** A model as a hologram: depth first (only the nearest surface glows), then the glow
   * and the edges. Guns are drawn over the hull: some stow inside it (the M80's nose
   * cannons) until weapons are out, and their state must show. */
  private holo(obj: Root, role: string): Root {
    const meshes: THREE.Mesh[] = [];
    obj.traverse((o) => {
      if ((o as THREE.Mesh).isMesh) meshes.push(o as THREE.Mesh);
    });
    const m = this.mat(role);
    const e = this.edge(role);
    const over = role === "weapon" || role === "warn" || role === "off";
    if (over) {
      m.depthTest = false;
      e.depthTest = false;
    }
    for (const me of meshes) {
      if (!me.geometry.attributes.normal) me.geometry.computeVertexNormals();
      if (!over) {
        const occ = new THREE.Mesh(me.geometry, OCCLUDE);
        occ.renderOrder = 0;
        me.add(occ);
      }
      me.material = m;
      me.renderOrder = over ? 3 : 1;
      const l = new THREE.LineSegments(new THREE.EdgesGeometry(me.geometry, 38), e);
      l.renderOrder = over ? 4 : 2;
      me.add(l);
    }
    return obj;
  }

  // -- the shield ring

  private buildBase() {
    this.base.clear();
    this.lowShield = [];
    if (this.opts.mini) return;
    const R = 1.2;
    const y = this.fit ? this.fit.floor : -0.4;
    const basic = (col: string, op: number) =>
      new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: op, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false });
    const flat = (geo: THREE.BufferGeometry, m: THREE.MeshBasicMaterial) => {
      const me = new THREE.Mesh(geo, m);
      me.rotation.x = -Math.PI / 2;
      me.position.y = y;
      this.base.add(me);
      return me;
    };
    flat(new THREE.RingGeometry(R - 0.1, R - 0.075, 128), basic(this.colors.ring, 0.35));
    for (let i = 0; i < 72; i++) {
      const a = (i / 72) * Math.PI * 2;
      const t = flat(new THREE.PlaneGeometry(0.01, i % 6 ? 0.03 : 0.07), basic(this.colors.ring, 0.4));
      t.position.x = Math.cos(a) * (R - 0.16);
      t.position.z = -Math.sin(a) * (R - 0.16);
      t.rotation.z = a - Math.PI / 2;
    }
    // An arc's length is its strength; low ones pulse in the warning colour.
    const sh = this.ship?.shields ?? null;
    const off = !!this.ship?.shieldsOff;
    for (const [k, c] of Object.entries(FACES) as [Face, number][]) {
      const span = (76 * Math.PI) / 180;
      const v = Math.max(0, Math.min(1, sh?.[k] ?? 1));
      const len = span * v;
      const ctr = (c * Math.PI) / 180;
      flat(new THREE.RingGeometry(R, R + 0.09, 48, 1, ctr - span / 2, span), basic(this.colors.ring, 0.06));
      const low = !!sh && v < 0.5;
      const arc = flat(
        new THREE.RingGeometry(R, R + 0.09, 48, 1, ctr - len / 2, Math.max(0.001, len)),
        basic(low ? this.colors.warn : this.colors.data, off ? 0.18 : 0.85),
      );
      if (low && !off) this.lowShield.push(arc.material as THREE.MeshBasicMaterial);
    }
  }

  // -- fitting: the flight model sets the scale; the nose stays towards -Z

  private fitOf(obj: Root): Fit {
    const box = new THREE.Box3().setFromObject(obj);
    const size = box.getSize(new THREE.Vector3());
    const c = box.getCenter(new THREE.Vector3());
    const k = 1.75 / Math.max(size.x, size.y, size.z, 1e-6);
    return { k, c, half: size.clone().multiplyScalar(k / 2), floor: (box.min.y - c.y) * k - 0.06 };
  }
  private place(obj: Root, fit: Fit): Root {
    const holder = new THREE.Group();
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

  private progress(label: string, got: number, total: number) {
    this.loadEl.hidden = false;
    const mb = (n: number) => (n / 1048576).toFixed(1);
    if (total) {
      this.barEl.classList.remove("busy");
      this.barI.style.width = `${Math.min(100, (got / total) * 100).toFixed(1)}%`;
      this.loadTxt.textContent = this.opts.mini ? "" : `${label} · ${mb(got)} of ${mb(total)} MB`;
    } else {
      this.barEl.classList.add("busy");
      this.loadTxt.textContent = this.opts.mini ? "" : label;
    }
  }
  private loaded() {
    this.loadEl.hidden = true;
    this.barI.style.width = "0";
  }

  private async fromFleetYards(ship: HoloShip, slug: string, landed: boolean, token: number): Promise<{ root: Root; fitFrom: Root | null } | null> {
    const name = ship.name || slug;
    this.progress(`Finding ${name}`, 0, 0);
    const model = await getJSON<{ media?: Record<string, { url?: string } | undefined> }>(`${FY}/models/${slug}/`);
    if (token !== this.token) return null;
    const media = model.media ?? {};
    const mine = (got: number, total: number) => token === this.token && this.progress(`Loading ${name}`, got, total);
    if (landed) {
      const url = (media.landedHoloLite ?? media.landedHolo)?.url;
      if (!url) throw new Error("no landed model");
      return { root: this.holo(await getGlb(url, mine), "hull"), fitFrom: null };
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
      const hull = await getGlb(lp.holoHull.url, mine);
      if (token !== this.token) return null;
      const root = new THREE.Group();
      root.add(this.holo(hull, "hull"));
      // The ports: position and rotation in the model's frame (metres), nested ones relative
      // to their parent. The guns are the ones fitted (from the telemetry), placed on mounts
      // of their size, since the telemetry doesn't say which mount.
      const items = new Map((lp.items ?? []).map((i) => [i.scKey, i.holoUrl]));
      const nodes = new Map<string, THREE.Object3D>();
      const fitted = ship.fitted ? ship.fitted.map((f) => ({ ...f, used: false })) : null;
      const mounts: { node: THREE.Object3D; url: Promise<string | null | undefined> | string | undefined; role: string }[] = [];
      for (const p of lp.ports ?? []) {
        const n = new THREE.Object3D();
        n.position.fromArray(p.position ?? [0, 0, 0]);
        n.quaternion.fromArray(p.rotation ?? [0, 0, 0, 1]);
        (p.parent ? (nodes.get(p.parent) ?? root) : root).add(n);
        nodes.set(p.name, n);
        const types = (p.types ?? []).map((t) => t.type);
        if (!p.defaultItem || !p.stripped || p.inParentHolo || p.geometry === false || !types.some((t) => WEAPON_TYPES.includes(t))) continue;
        const missile = types.includes("Missile") || types.includes("MissileLauncher");
        const gunSlot = !missile && types.includes("WeaponGun") && !/^mount_/.test(p.defaultItem);
        let url: Promise<string | null> | string | undefined = items.get(p.defaultItem);
        let state: GunState = "ready";
        if (gunSlot && fitted) {
          const size = sizeOf(p.defaultItem);
          const k = fitted.findIndex((f) => !f.used && (sizeOf(f.cls) === size || !size));
          if (k < 0) continue; // a mount with no gun on it stays empty
          fitted[k].used = true;
          state = fitted[k].state;
          url = gunHolo(fitted[k].cls);
        }
        if (!url) continue;
        mounts.push({ node: n, url, role: missile ? "missile" : state === "notready" ? "warn" : state === "off" ? "off" : "weapon" });
      }
      let n = 0;
      await Promise.all(
        mounts.map(async (mt) => {
          try {
            const u = await mt.url;
            if (!u) throw new Error("no model");
            const part = await getGlb(u);
            if (token !== this.token) return;
            mt.node.add(this.holo(part, mt.role));
          } catch {
            /* a part we can't find just isn't drawn */
          }
          if (token === this.token) this.progress(`Mounting weapons ${++n} of ${mounts.length}`, n, mounts.length);
        }),
      );
      return { root, fitFrom: hull };
    }
    const url = (media.holoLite ?? media.holo)?.url;
    if (!url) throw new Error("no model");
    return { root: this.holo(await getGlb(url, mine), "hull"), fitFrom: null };
  }

  /** Show a ship (or the same one in a new state: landed, its guns, a hit, its shields). */
  async show(ship: HoloShip): Promise<void> {
    const key = `${ship.source}|${ship.cls}|${!!ship.weapons}|${JSON.stringify(ship.fitted ?? null)}`;
    const prevKey = this.key;
    this.ship = ship;
    this.key = key;
    const want = ship.landed ? "landed" : "flight";
    if (prevKey === key && this.roots[want]) {
      // Same model: only the pose, the shields or the hit changed.
      this.swapTo(this.roots[want]!);
      this.buildBase();
      this.applyDamage();
      return;
    }
    if (prevKey !== key) {
      this.roots = {};
      this.fit = null;
    }
    const token = ++this.token;
    const say = (n: string) => this.opts.onNote?.(n);
    const none = () => {
      if (token !== this.token) return;
      this.empty();
      this.opts.onShown?.(false);
    };
    if (this.opts.realOnly && ship.source !== "fleetyards") return none();
    try {
      let got: { root: Root; fitFrom: Root | null } | null = null;
      const slug = ship.source === "fleetyards" ? await slugFor(ship.cls, ship.name) : null;
      if (token !== this.token) return;
      if (slug) {
        got = await this.fromFleetYards(ship, slug, !!ship.landed, token);
        if (!got) return;
        say("");
      } else {
        if (this.opts.realOnly) return none();
        const gen = await genericShip(!!ship.landed);
        if (token !== this.token) return;
        got = { root: this.holo(gen.root, "hull"), fitFrom: gen.fitFrom };
        say(ship.source === "fleetyards" ? "FleetYards has no model of this ship" : "");
      }
      if (token !== this.token) return;
      if (!this.fit || !ship.landed) this.fit = this.fitOf(got.fitFrom ?? got.root);
      this.roots[want] = this.place(got.root, this.fit);
    } catch {
      if (token !== this.token) return;
      if (this.opts.realOnly) return none();
      // FleetYards unreachable, or without this ship's files: the generic ship, same effect.
      this.roots = {};
      const gen = await genericShip(!!ship.landed);
      if (token !== this.token) return;
      const g = this.holo(gen.root, "hull");
      this.fit = this.fitOf(gen.fitFrom ?? g);
      this.roots[want] = this.place(g, this.fit);
      say(ship.source === "fleetyards" ? "Couldn't load the model from FleetYards" : "");
    }
    this.loaded();
    this.swapTo(this.roots[want]!);
    this.buildBase();
    this.applyDamage();
    this.opts.onShown?.(true);
  }

  /** Nothing on show: the ship fades out. */
  private empty() {
    this.loaded();
    this.roots = {};
    this.fit = null;
    if (!this.active) return;
    this.fade = [{ obj: this.active, from: 1, to: 0, remove: true }];
    this.fadeT = 0;
    this.active = null;
  }

  private swapTo(root: Root) {
    if (this.active === root) return;
    const old = this.active;
    this.active = root;
    this.world.add(root);
    this.fade = [{ obj: root, from: 0, to: 1 }];
    if (old) this.fade.push({ obj: old, from: 1, to: 0, remove: true });
    this.fadeT = 0;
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

  /** The design changed: new tints and a new effect. */
  setStyle(style: HoloStyle, colors: Partial<HoloColors>) {
    this.style = style;
    Object.assign(this.colors, colors);
    const s = STYLES[style];
    for (const m of this.mats) {
      const c = this.colors[m.userData.role as keyof HoloColors] ?? this.colors.hull;
      if ((m as ShaderMat).uniforms) {
        const u = (m as ShaderMat).uniforms;
        u.uCol.value.set(c);
        u.uHit.value.set(this.colors.hit);
        u.uFres.value = s.fres;
        u.uBase.value = s.base;
        u.uScan.value = s.scan;
      } else {
        (m as LineMat).color.set(c);
        (m as LineMat).opacity = s.edge;
      }
    }
    if (this.fit) this.buildBase();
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
  }

  /** One frame, through the shared renderer, copied into this view's canvas. */
  frame(now: number) {
    const dt = Math.min(0.05, (now - this.lastT) / 1000);
    this.lastT = now;
    if (!this.visible || !this.w || !this.h || !this.ctx2d) return;
    if (this.opts.mini && now - this.lastDraw < 66 && !this.fade.length) return;
    this.lastDraw = now;
    const r = shared();
    if (!r) return;
    const t = now / 1000;
    for (const m of this.mats) if ((m as ShaderMat).uniforms) (m as ShaderMat).uniforms.uTime.value = t;
    if (this.fade.length) {
      this.fadeT = Math.min(1, this.fadeT + dt / 0.45);
      for (const f of this.fade) this.setAlpha(f.obj, f.from + (f.to - f.from) * this.fadeT);
      if (this.fadeT >= 1) {
        for (const f of this.fade) if (f.remove) this.world.remove(f.obj);
        this.fade = [];
      }
    }
    for (const m of this.lowShield) m.opacity = 0.45 + 0.4 * (0.5 + 0.5 * Math.sin(t * 3));
    let cam: THREE.Camera;
    if (this.view === "top") {
      this.ortho.position.set(0, 20, 0);
      this.ortho.up.set(0, 0, -1);
      this.ortho.lookAt(0, 0, 0);
      cam = this.ortho;
    } else {
      if (!this.drag) this.yaw += this.spin * (this.opts.mini ? Math.max(dt, 0.066) : dt);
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
    r.render(this.scene, cam);
    this.ctx2d.clearRect(0, 0, this.w, this.h);
    this.ctx2d.drawImage(r.domElement, 0, full.y - this.h, this.w, this.h, 0, 0, this.w, this.h);
    if (this.labels) this.placeLabels(cam);
  }

  private placeLabels(cam: THREE.Camera) {
    const w = this.host.clientWidth;
    const h = this.host.clientHeight;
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
      el.style.transform = `translate(${x.toFixed(1)}px, ${yy.toFixed(1)}px) translate(-50%, -50%)`;
      el.style.visibility = this.active ? "visible" : "hidden";
    }
  }

  dispose() {
    views.delete(this);
    this.token++;
    this.ro?.disconnect();
    this.io?.disconnect();
    this.scene.traverse((o) => {
      const m = o as THREE.Mesh;
      if (m.isMesh && m.material !== OCCLUDE) (m.material as THREE.Material).dispose?.();
    });
    this.mats.clear();
    this.host.innerHTML = "";
  }
}
