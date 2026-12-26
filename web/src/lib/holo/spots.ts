// Where a ship's mounts are on its 3D model (spec decision 381.1): FleetYards lists every place on
// a ship by its name, on what it's on, and where it is from there. Kept apart from the engine
// so it can be checked without three.js.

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

/** The same turn, the short way round from `from`. */
export function shortWay(from: number, to: number): number {
  const turn = 2 * Math.PI;
  return from + ((((to - from) % turn) + 1.5 * turn) % turn) - Math.PI;
}
