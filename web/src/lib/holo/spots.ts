// Where a ship's mounts are on its 3D model (spec decision 381.1): FleetYards lists every place on
// a ship by its name, on what it's on, and where it is from there. Kept apart from the engine
// so it can be checked without three.js.

import type { Angle } from "./angle";

/** A place in FleetYards' answer for a ship's loadout. */
export interface PortPlace {
  name: string;
  parent?: string | null;
  position?: number[];
}

/** Each port's path from the hull in ("left_wing/gun"), in the order they come, and whether
 * FleetYards says where it is: at the hull's own middle it doesn't. A name is used again on
 * other parts, so a parent is the last one of that name before it. */
export function portPaths(ports: PortPlace[]): { path: string; known: boolean }[] {
  const last = new Map<string, { path: string; known: boolean }>();
  return ports.map((p) => {
    const up = p.parent ? last.get(p.parent) : undefined;
    const known = !!p.position && (up ? up.known : p.position.some((v) => Math.abs(v) > 0.05));
    const out = { path: `${up ? `${up.path}/` : ""}${p.name.toLowerCase()}`, known };
    last.set(p.name, out);
    return out;
  });
}

/** From where a mount is best seen: `at` from the ship's middle, `half` its size from there. On
 * the middle line, from a bit to one side: straight on hides the ship's length. */
export function faceOn(at: { x: number; y: number; z: number }, half: { x: number; y: number; z: number }): { yaw: number; pitch: number } {
  const [x, y, z] = [at.x / (half.x || 1), at.y / (half.y || 1), at.z / (half.z || 1)];
  const yaw = Math.abs(x) < 0.15 ? (z < 0 ? Math.PI - 0.7 : 0.7) : Math.atan2(x * 1.4, z);
  return { yaw, pitch: y < -0.35 ? -0.3 : 0.42 };
}

/** How close to come to a mount: a ship of `metres` is shown whole at 1. A big ship's mounts are
 * small on it, so it comes closer to those, and never so close that the ship can't be told. */
export const closeUp = (metres: number): number => Math.max(1.45, Math.min(2.6, metres / 22));

/** What Spacedock's ship can be seen from with a click (decision 392.1): its nose toward you and to
 * the right (396.1), from above, and from the side. They leave room to be closer. */
export const VIEWS = {
  angle: { yaw: 2.45, pitch: 0.44, close: 1.08 },
  top: { yaw: Math.PI / 2, pitch: 1.5, close: 1.12 },
  side: { yaw: Math.PI / 2, pitch: 0.06, close: 1.12 },
} satisfies Record<string, Angle & { close: number }>;
export type DockLook = keyof typeof VIEWS;
/** As many times closer, within what's still a ship to look at. */
export const closer = (close: number, by: number): number => Math.max(0.6, Math.min(5, close * by));
/** How close after the wheel went this far: up is closer. */
export const zoomed = (close: number, wheel: number): number => closer(close, Math.exp(-wheel * 0.0012));

/** Two fingers on a view: how many times further apart they are than when the second came down.
 * What they do is theirs until both are up, so lifting one doesn't turn the ship. */
export class Pinch {
  private down = new Map<number, [number, number]>();
  private from = 0;

  /** Two are down. */
  get on(): boolean {
    return this.down.size === 2;
  }
  /** Two were, and one is still there. */
  get over(): boolean {
    return this.from > 0 && !this.on;
  }
  private get apart(): number {
    const [a, b] = [...this.down.values()];
    return Math.max(1, Math.hypot(a[0] - b[0], a[1] - b[1]));
  }
  /** A finger came down (`first`: no other is). Whether it's the second; a third is nobody's. */
  press(id: number, x: number, y: number, first: boolean): boolean {
    if (first) this.clear();
    if (this.on) return false;
    this.down.set(id, [x, y]);
    if (this.on) this.from = this.apart;
    return this.on;
  }
  /** One moved: how many times further apart since the last time. */
  move(id: number, x: number, y: number): number {
    if (!this.down.has(id)) return 1;
    this.down.set(id, [x, y]);
    if (!this.on) return 1;
    const was = this.from;
    this.from = this.apart;
    return this.from / was;
  }
  lift(id: number) {
    this.down.delete(id);
    if (!this.down.size) this.clear();
  }
  private clear() {
    this.down.clear();
    this.from = 0;
  }
}

type Size = { x: number; y: number; z: number };
/** Spacedock's view: its size and how much of each side is covered, in pixels, how far down from
 * the middle the ship is drawn, and the ship's own size with how it's looked at. */
export interface DockView {
  w: number;
  h: number;
  left: number;
  right: number;
  down: number;
  half: Size;
  pitch: number;
  fov: number;
}
/** The ship's reach around its middle: far enough for it at any turn, so turning it never changes
 * its size. */
const reach = (half: Size): number => Math.hypot(half.x, half.z) * 0.98;
/** How far away the whole ship fits what isn't covered, from the side of it that's nearest. */
export function dockDistance({ w, h, left, right, half, pitch, fov }: DockView): number {
  const tan = Math.tan((fov * Math.PI) / 360);
  const free = Math.max(120, w - left - right);
  const up = half.y * Math.cos(pitch) + reach(half) * Math.abs(Math.sin(pitch));
  return Math.max((h * reach(half)) / (free * tan), up / (0.92 * tan));
}
/** How much closer still to come to a mount in a low strip (decision 470.1), as over a phone's list:
 * there it's the height that keeps the whole ship small, and with a mount open its top and its
 * bottom can be out of view. */
export function stripUp(v: Pick<DockView, "w" | "h" | "half" | "pitch" | "fov">): number {
  const whole = dockDistance({ ...v, left: 0, right: 0, down: 0 });
  const across = dockDistance({ ...v, half: { ...v.half, y: 0 }, pitch: 0, left: 0, right: 0, down: 0 });
  return Math.max(1.25, Math.min(1.9, (1.25 * whole) / across));
}
export const nearSide = (half: Size): number => reach(half) * 0.35;
/** How far down the view the ship is drawn so that it's in the middle of it: from above, what's
 * nearer is larger and lower, and it would sit low. By its reach, so turning it moves nothing. */
export function middled(v: Omit<DockView, "down">, close: number): number {
  // Closer than this only a part of it is in view, and which part is up to who looks.
  const d = dockDistance({ ...v, down: 0 }) / Math.min(close, 1.5) + nearSide(v.half);
  const [r, y] = [reach(v.half) * 0.8, v.half.y * 0.5];
  const [sin, cos] = [Math.sin(v.pitch), Math.cos(v.pitch)];
  const at = [-r, r].flatMap((z) => [-y, y].map((up) => (up * cos - z * sin) / (d - z * cos - up * sin)));
  return (((Math.max(...at) + Math.min(...at)) / 2) * v.h) / 2 / Math.tan((v.fov * Math.PI) / 360);
}
/** What keeps the ship as large and where it was on the screen when the view gets another size,
 * its left and its bottom edge staying put (what's over it wraps, what's beside it opens). */
export function heldIn(was: DockView, close: number, to: { w: number; h: number }): { left: number; right: number; down: number; close: number } {
  const right = was.right + to.w - was.w;
  const down = was.down + (to.h - was.h) / 2;
  const far = dockDistance(was) / close + nearSide(was.half);
  // As many pixels for as much of the ship: a view that's half as tall is seen from half as far.
  const near = Math.max(0.05, (far * to.h) / was.h - nearSide(was.half));
  return { left: was.left, right, down, close: dockDistance({ ...was, ...to, right }) / near };
}

/** The same turn, the short way round from `from`. */
export function shortWay(from: number, to: number): number {
  const turn = 2 * Math.PI;
  return from + ((((to - from) % turn) + 1.5 * turn) % turn) - Math.PI;
}

// ---------------------------------------------------------------- other parts than it comes with

/** What's at a place of the ship (decision 385.1): its class, "" for nothing. */
export interface WornPart {
  /** The place's path from the hull in. */
  spot: string;
  cls: string;
  name: string;
  /** The game's word for it, or for what goes there. */
  kind: string;
  /** The only place on the part it's on. */
  alone: boolean;
}
/** Where something is from what it's on: metres, and a turn. */
export interface Offset {
  position: number[];
  rotation: number[];
}
/** A place as the ship comes. */
export interface StockPort {
  cls: string;
  offset: Offset;
  /** FleetYards says where it is. */
  known: boolean;
  /** What it comes with is drawn in the hull, not as a model of its own. */
  inHull: boolean;
  /** Out of sight. */
  hidden: boolean;
}
export interface Refit {
  spot: string;
  /** The new part it's on; null: the ship's own. */
  on: string | null;
  offset: Offset;
  known: boolean;
  part: WornPart;
  /** Whether its model goes there. */
  drawn: boolean;
}

/** Kinds that are outside, so they're drawn. */
export const OUTSIDE = ["WeaponGun", "Turret", "MissileLauncher", "Missile", "BombLauncher", "Bomb", "TractorBeam", "WeaponMining", "UtilityTurret", "SalvageHead", "Container"];
const HERE: Offset = { position: [0, 0, 0], rotation: [0, 0, 0, 1] };

/** What to change on a ship drawn as it comes: the first of each changed branch hides what was
 * there, with all that was on it. Nobody lists where a part's own places are, so they're
 * `learned` from the ships that come with it; else as on the part it takes the place of, or in its
 * middle, when it's the only one. Of several nobody places, none is drawn: they'd be in a heap. */
export function refits(stock: Map<string, StockPort>, worn: WornPart[], learned: Map<string, Offset>): Refit[] {
  const out = new Map<string, Refit>();
  for (const part of [...worn].sort((a, b) => a.spot.split("/").length - b.spot.split("/").length)) {
    if (!OUTSIDE.includes(part.kind)) continue;
    const { spot } = part;
    const cut = spot.lastIndexOf("/");
    const under = cut < 0 ? undefined : out.get(spot.slice(0, cut));
    const was = stock.get(spot);
    if (!under) {
      if (!was || was.cls.toLowerCase() === part.cls.toLowerCase()) continue;
      // A gun mount in the hull stays: another one there would be drawn over it.
      const drawn = !!part.cls && !was.hidden && !(was.inHull && part.kind === "Turret");
      out.set(spot, { spot, on: null, offset: was.offset, known: was.known, part, drawn });
      continue;
    }
    const at = learned.get(placeKey(under.part.cls, spot.slice(cut + 1))) ?? (part.alone ? (was?.offset ?? HERE) : null);
    out.set(spot, { spot, on: under.spot, offset: at ?? HERE, known: under.known, part, drawn: !!part.cls && !!at });
  }
  return [...out.values()];
}
/** A part's place, whichever ship it's on. */
export const placeKey = (cls: string, name: string): string => `${cls}/${name}`.toLowerCase();

// ---------------------------------------------------------------- picking on the ship

/** The place to pick for a part: its own, or the nearest one out that can be (decision 388.1). */
export function pickableOf(spot: string, can: Set<string>): string | null {
  for (let s = spot; s; s = s.slice(0, Math.max(0, s.lastIndexOf("/")))) if (can.has(s)) return s;
  return null;
}
/** Right on a mark's own dot, in pixels. */
const DOT = 5;
/** What's meant by a click or a tap: a mark's own dot; the part right there, which may be behind
 * the hull, since those show through; else a place marked very near; else a
 * part around it, then a mark, within `reach` pixels, since a gun is a few pixels wide on a phone.
 * `on`: the place of the part so far from the point. Of two in one place, a gimbal and the gun on
 * it, the gun. */
export function nearest(on: (dx: number, dy: number) => string | null, marks: { spot: string; away: number }[], reach: number): string | null {
  const mark = (within: number): string | null => {
    const near = marks.filter((m) => m.away <= within);
    const least = Math.min(...near.map((m) => m.away));
    const same = near.filter((m) => m.away <= least + 4);
    return same.sort((a, b) => b.spot.split("/").length - a.spot.split("/").length)[0]?.spot ?? null;
  };
  const around = (r: number): string | null => {
    for (let i = 0; i < 8; i++) {
      const hit = on(Math.cos((i * Math.PI) / 4) * r, Math.sin((i * Math.PI) / 4) * r);
      if (hit) return hit;
    }
    return null;
  };
  return mark(DOT) ?? on(0, 0) ?? mark(reach / 3) ?? around(reach / 2) ?? around(reach) ?? mark(reach);
}
