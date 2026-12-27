// A ship in a livery (spec decision 386.1): FleetYards has a second model of most ships, with its
// paint on, and for most liveries the textures that go on that instead. Loaded only when the
// player looks at a ship painted, and let go with it: it's many times the hologram's size.

import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { askFleetYards, fileAt, FY, getJSON } from "./models";

/** A livery's pictures for the painted hull. */
export interface Coat {
  map: string;
  orm: string | null;
  /** The markings over it: none given, none on it. */
  stencil: string | null;
}
type Files = { holoTextureLite?: string | null; holoTextureOrmLite?: string | null; holoTextureStencilLite?: string | null; storeImage?: { smallUrl?: string | null } | null };
type Paint = { id?: string; media?: Files | null };

const lists = new Map<string, Promise<Map<string, { coat: Coat | null; picture: string | null }>>>();
/** A ship's liveries, by FleetYards' ids: what each is painted with, null where it has none. */
export function coatsOf(slug: string) {
  let p = lists.get(slug);
  if (!p) {
    p = askFleetYards<Paint[] | { items?: Paint[] }>(`${FY}/models/${slug}/paints?perPage=240`).then((said) => coats(Array.isArray(said) ? said : (said.items ?? [])));
    p.catch(() => lists.delete(slug));
    lists.set(slug, p);
  }
  return p;
}
export function coats(paints: Paint[]): Map<string, { coat: Coat | null; picture: string | null }> {
  return new Map(
    paints
      .filter((x) => x.id)
      .map(({ id, media }) => [
        id!,
        {
          coat: media?.holoTextureLite ? { map: media.holoTextureLite, orm: media.holoTextureOrmLite ?? null, stencil: media.holoTextureStencilLite ?? null } : null,
          picture: media?.storeImage?.smallUrl ?? null,
        },
      ]),
  );
}
/** The painted hull of a ship, null when FleetYards has none. */
export async function hullOf(slug: string): Promise<{ url: string; bytes: number } | null> {
  const m = await getJSON<{ media?: { holoTexturedLite?: { url?: string; size?: number } } }>(`${FY}/models/${slug}/`);
  const h = m.media?.holoTexturedLite;
  return h?.url ? { url: h.url, bytes: h.size ?? 0 } : null;
}

// ---------------------------------------------------------------- the file

/** The small markings all over a hull: some fifteen pictures of 2048 pixels, for a few letters. */
const DECAL = /^decal_/;
const DECAL_PX = 512;

/** A model file without its small markings: their pictures alone take 300 MB unpacked, which a
 * phone hasn't got. (A .glb is its description, then its data, each behind its length.) */
export function withoutDecals(buf: ArrayBuffer): ArrayBuffer {
  const head = new DataView(buf);
  if (buf.byteLength < 20 || head.getUint32(0, true) !== 0x46546c67) return buf;
  const size = head.getUint32(12, true);
  const j = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 20, size)));
  const drop = new Set<number>((j.materials ?? []).flatMap((m: { name?: string }, i: number) => (DECAL.test(m.name ?? "") ? [i] : [])));
  if (!drop.size) return buf;
  const none = new Set<number>();
  for (const [i, m] of (j.meshes ?? []).entries()) {
    const kept = m.primitives.filter((p: { material?: number }) => p.material === undefined || !drop.has(p.material));
    if (kept.length) m.primitives = kept;
    else none.add(i); // a mesh can't be empty, so nothing shows it
  }
  for (const n of j.nodes ?? []) if (none.has(n.mesh)) delete n.mesh;
  const text = new TextEncoder().encode(JSON.stringify(j));
  const padded = Math.ceil(text.length / 4) * 4;
  const rest = new Uint8Array(buf, 20 + size);
  const out = new Uint8Array(20 + padded + rest.length).fill(0x20, 20, 20 + padded);
  out.set(new Uint8Array(buf, 0, 20));
  out.set(text, 20);
  out.set(rest, 20 + padded);
  const view = new DataView(out.buffer);
  view.setUint32(8, out.length, true);
  view.setUint32(12, padded, true);
  return out.buffer;
}

// ---------------------------------------------------------------- the painted ship

const KINDS = ["map", "roughnessMap", "metalnessMap", "normalMap", "emissiveMap", "aoMap"] as const;
type Mat = THREE.MeshStandardMaterial;
const drop = (t: THREE.Texture | null | undefined) => {
  (t?.source?.data as ImageBitmap | null)?.close?.();
  t?.dispose();
};

export class PaintedShip {
  private atlas: Mat | null = null;
  private marks: THREE.Mesh | null = null;
  private own: { map: THREE.Texture | null; orm: THREE.Texture | null; marks: THREE.Texture | null } = { map: null, orm: null, marks: null };
  private worn: THREE.Texture[] = [];
  /** What it wears: the livery's id, "" for its own paint. */
  now = "";

  private constructor(readonly root: THREE.Object3D) {}

  /** `scene`: the painted hull's file, unpacked. */
  static async of(scene: THREE.Object3D): Promise<PaintedShip> {
    const ship = new PaintedShip(scene);
    const small = new Map<THREE.Texture, Promise<void>>();
    scene.traverse((o) => {
      const me = o as THREE.Mesh;
      if (!me.isMesh) return;
      const m = me.material as Mat;
      if (/_atlas$/.test(m.name)) ship.atlas = m;
      else if (/_stencil$/.test(m.name)) {
        ship.marks = me;
        // It lies on the hull: a little nearer, or the two flicker.
        Object.assign(m, { polygonOffset: true, polygonOffsetFactor: -1 });
      } else if (DECAL.test(m.name)) for (const k of KINDS) if (m[k] && !small.has(m[k])) small.set(m[k], shrink(m[k]));
    });
    await Promise.all(small.values());
    ship.own = { map: ship.atlas?.map ?? null, orm: ship.atlas?.roughnessMap ?? null, marks: ship.marks ? (ship.marks.material as Mat).map : null };
    return ship;
  }

  /** The picture of the paint it's in now. */
  get paint(): unknown {
    return this.atlas?.map?.source.data;
  }

  /** In a livery; null: its own paint. False when it was let go, or another came, meanwhile. */
  async wear(id: string, coat: Coat | null, still: () => boolean): Promise<boolean> {
    const { atlas, marks, own } = this;
    if (!atlas) throw new Error("no hull to paint");
    if (this.now === id) return true;
    const got = await Promise.allSettled([texture(coat?.map, own.map), texture(coat?.orm, own.orm), texture(coat?.stencil, own.marks)]);
    const fresh = got.map((g) => (g.status === "fulfilled" ? g.value : null));
    if (got.some((g) => g.status === "rejected") || !still()) {
      fresh.forEach(drop);
      if (!still()) return false;
      throw new Error("a picture didn't load");
    }
    const [map, orm, over] = fresh;
    this.worn.forEach(drop);
    this.worn = fresh.filter((t) => t !== null);
    atlas.map = map ?? own.map;
    atlas.roughnessMap = atlas.metalnessMap = orm ?? own.orm;
    if (marks) {
      marks.visible = !coat || !!over;
      (marks.material as Mat).map = over ?? own.marks;
    }
    this.now = id;
    return true;
  }

  dispose() {
    this.worn.forEach(drop);
    Object.values(this.own).forEach(drop);
    const seen = new Set<Mat>();
    this.root.traverse((o) => {
      const me = o as THREE.Mesh;
      if (!me.isMesh) return;
      me.geometry.dispose();
      seen.add(me.material as Mat);
    });
    for (const m of seen) {
      for (const k of KINDS) drop(m[k]);
      m.dispose();
    }
    this.root.removeFromParent();
  }
}

async function shrink(t: THREE.Texture): Promise<void> {
  const from = t.source.data as ImageBitmap | null;
  if (!from?.width || Math.max(from.width, from.height) <= DECAL_PX || typeof createImageBitmap !== "function") return;
  const k = DECAL_PX / Math.max(from.width, from.height);
  t.source.data = await createImageBitmap(from, { resizeWidth: Math.round(from.width * k), resizeHeight: Math.round(from.height * k), resizeQuality: "medium", colorSpaceConversion: "none", premultiplyAlpha: "none" });
  t.needsUpdate = true;
  from.close?.();
}

/** A livery's picture, read as the hull reads its own. */
async function texture(url: string | null | undefined, like: THREE.Texture | null): Promise<THREE.Texture | null> {
  if (!url) return null;
  const r = await fetch(fileAt(url), { credentials: "omit", referrerPolicy: "no-referrer" });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  const t = new THREE.Texture(await createImageBitmap(await r.blob(), { colorSpaceConversion: "none", premultiplyAlpha: "none" }));
  t.flipY = false;
  if (like) {
    const { wrapS, wrapT, magFilter, minFilter, anisotropy, colorSpace, channel } = like;
    Object.assign(t, { wrapS, wrapT, magFilter, minFilter, anisotropy, colorSpace, channel });
  }
  t.needsUpdate = true;
  return t;
}

// ---------------------------------------------------------------- the light on it

let room: { for: THREE.WebGLRenderer; map: THREE.Texture } | null = null;
/** What a painted ship reflects: a plain bright room, made once for the page's renderer. */
export function studio(r: THREE.WebGLRenderer): THREE.Texture {
  if (room?.for !== r) {
    const make = new THREE.PMREMGenerator(r);
    const scene = new RoomEnvironment();
    room = { for: r, map: make.fromScene(scene, 0.04).texture };
    scene.dispose();
    make.dispose();
  }
  return room.map;
}
/** The graphics card forgot it. */
export function dark() {
  room = null;
}
/** The parts on a painted ship, and one that's picked. */
export const METAL = new THREE.MeshStandardMaterial({ color: "#8d959d", roughness: 0.5, metalness: 0.55, side: THREE.DoubleSide });
export const PICKED = new THREE.MeshStandardMaterial({ color: "#8d959d", roughness: 0.5, metalness: 0.55, side: THREE.DoubleSide });
