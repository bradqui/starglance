// Spacedock (spec decisions 378.1 and 378.2): any ship as it comes, its mounts, and what goes on
// each. The agent works it out (spacedock.py); what a mount is called, how parts are compared
// and sorted, is here.
import type { Get, Offer } from "./finder.svelte";
import { ask } from "./lists.svelte";
import { statRows, type PartStats } from "./partstats";

export interface DockShips {
  ships: { cls: string; name: string }[];
  yours: OwnShip[];
}
/** One of your ships: two of a model are two. */
export interface OwnShip {
  id: string;
  cls: string;
  name: string;
  model: string;
  place: string | null;
  /** You're in one of these now. */
  in: boolean;
}
export interface DockPart {
  id: string;
  name: string;
  size: number;
  stats: PartStats | null;
}
/** A mount, or several alike side by side. */
export interface DockMount {
  /** Its path: "3.0" is the first place on the fourth mount. */
  at: string;
  n: number;
  /** The game's word for what's there, or for what goes there. */
  kind: string;
  least: number;
  most: number;
  /** It's part of the ship. */
  fixed: boolean;
  has: DockPart | null;
  /** Something is there that the game's files don't tell. */
  unknown: boolean;
  on: DockMount[];
}
export interface DockShip {
  cls: string;
  name: string;
  id: string;
  /** All its mounts are here; else only what's inside it. */
  whole: boolean;
  mounts: DockMount[];
}
export interface FitPart extends DockPart {
  /** It's what the ship comes with. */
  stock: boolean;
  /** The price lists know it: it has a page of its own in the Market. */
  listed: boolean;
  sold: { near: Offer | null; low: number | null; shops: number; ways: Get[] } | null;
}
export interface Fitting {
  at: string;
  /** There are price lists, so "not sold" means something. */
  prices: boolean;
  parts: FitPart[];
}

const get = <T>(path: string, signal: AbortSignal) => ask<T>(`/api/spacedock/${path}`, { signal, cache: "no-store" });
export const dockShips = (signal: AbortSignal) => get<DockShips>("ships", signal);
/** Picks a ship: the PC may then ask FleetYards for its mounts, if that's switched on. */
export const dockShip = (cls: string, signal: AbortSignal) => get<DockShip>(`ship?${new URLSearchParams({ cls })}`, signal);
export const dockFits = (cls: string, at: string, signal: AbortSignal) => get<Fitting>(`fits?${new URLSearchParams({ cls, at })}`, signal);

/** What's open: kept while the page is, whichever tool is picked. */
export interface DockPick {
  cls: string;
  at: string;
  part: string;
}

// ---------------------------------------------------------------- what a mount is called

const KINDS: Record<string, [one: string, many: string]> = {
  WeaponGun: ["Gun", "Guns"],
  Turret: ["Gun mount", "Gun mounts"],
  TurretBase: ["Turret", "Turrets"],
  MissileLauncher: ["Missile rack", "Missile racks"],
  BombLauncher: ["Bomb rack", "Bomb racks"],
  Missile: ["Missile", "Missiles"],
  Bomb: ["Bomb", "Bombs"],
  Shield: ["Shield", "Shields"],
  PowerPlant: ["Power plant", "Power plants"],
  Cooler: ["Cooler", "Coolers"],
  QuantumDrive: ["Quantum drive", "Quantum drives"],
  JumpDrive: ["Jump drive", "Jump drives"],
  Radar: ["Radar", "Radars"],
  TractorBeam: ["Tractor beam", "Tractor beams"],
  UtilityTurret: ["Utility turret", "Utility turrets"],
  ToolArm: ["Tool arm", "Tool arms"],
  WeaponMining: ["Mining laser", "Mining lasers"],
  MiningModifier: ["Laser module", "Laser modules"],
  SalvageHead: ["Salvage head", "Salvage heads"],
  SalvageModifier: ["Salvage module", "Salvage modules"],
  Container: ["Pod", "Pods"],
  Module: ["Module", "Modules"],
  EMP: ["EMP", "EMPs"],
  QuantumInterdictionGenerator: ["Interdiction device", "Interdiction devices"],
  FlightController: ["Flight blade", "Flight blades"],
};
/** The groups on the page, in order: the first kinds of each come first in it. */
const GROUPS: { name: string; kinds: string[] }[] = [
  { name: "Weapons", kinds: ["Turret", "WeaponGun", "TurretBase", "EMP", "QuantumInterdictionGenerator"] },
  { name: "Missiles and bombs", kinds: ["MissileLauncher", "BombLauncher", "Missile", "Bomb"] },
  { name: "Systems", kinds: ["Shield", "PowerPlant", "Cooler", "QuantumDrive", "JumpDrive", "Radar"] },
  { name: "Utility", kinds: ["WeaponMining", "MiningModifier", "ToolArm", "SalvageHead", "SalvageModifier", "TractorBeam", "UtilityTurret", "Container", "Module"] },
  { name: "Flight", kinds: ["FlightController"] },
];

/** "Guns, S3", "Missile rack, S1 to S2"; no size where none is known. */
export function mountName(m: DockMount): string {
  const name = (KINDS[m.kind] ?? ["Mount", "Mounts"])[m.n > 1 ? 1 : 0];
  if (!m.most || m.kind === "FlightController") return name;
  return `${name}, ${m.least < m.most ? `S${m.least} to S${m.most}` : `S${m.most}`}`;
}

export function mountGroups(mounts: DockMount[]): { name: string; mounts: DockMount[] }[] {
  const known = GROUPS.flatMap((g) => g.kinds);
  const rank = (m: DockMount) => known.indexOf(m.kind);
  const out = GROUPS.map((g) => ({ name: g.name, mounts: mounts.filter((m) => g.kinds.includes(m.kind)).sort((a, b) => rank(a) - rank(b) || b.most - a.most) }));
  return [...out, { name: "Other", mounts: mounts.filter((m) => rank(m) < 0) }].filter((g) => g.mounts.length);
}

/** One mount of a ship, by its path, with what it's on, from the outside in. */
export function findMount(mounts: DockMount[], at: string): { mount: DockMount; around: DockMount[] } | null {
  for (const m of mounts) {
    if (m.at === at) return { mount: m, around: [] };
    const deeper = findMount(m.on, at);
    if (deeper) return { mount: deeper.mount, around: [m, ...deeper.around] };
  }
  return null;
}
/** Every number along the way: two wings with a gun each are two guns. */
export const howMany = (found: { mount: DockMount; around: DockMount[] }): number => [...found.around, found.mount].reduce((n, m) => n * m.n, 1);

// ---------------------------------------------------------------- comparing parts

/** What tells parts of a kind apart, the first first; and whether more is better. */
const COMPARED: Record<string, [key: string, more: boolean][]> = {
  WeaponGun: [["dps", true], ["alpha", true], ["range", true]],
  Missile: [["damage", true], ["lock", false], ["speed", true]],
  Bomb: [["damage", true], ["blast", true]],
  Shield: [["shield", true], ["regen", true], ["delay", false]],
  PowerPlant: [["made", true]],
  Cooler: [["cooling", true]],
  QuantumDrive: [["speed", true], ["spool", false], ["fuel", false]],
  Radar: [["aim", true]],
  WeaponMining: [["power_most", true], ["extracts", true], ["best", true]],
  TractorBeam: [["force", true], ["range", true]],
  Container: [["scu", true]],
};

export interface Figure {
  key: string;
  label: string;
  value: string;
  /** Beside what the ship comes with: 1 better, -1 worse, 0 the same, or not to be said. */
  beside: -1 | 0 | 1;
}
/** A part's few figures to compare, each beside the ship's own part's. */
export function figures(part: DockPart, own: DockPart | null): Figure[] {
  const stats = part.stats;
  if (!stats) return [];
  const all = statRows(stats).does;
  const rows = COMPARED[stats.kind]?.map(([key]) => all.find((r) => r.key === key)).filter((r) => r !== undefined) ?? all.slice(0, 3);
  return rows.map((r) => ({ ...r, beside: beside(r.key, stats, own?.stats ?? null) }));
}
function beside(key: string, a: PartStats, b: PartStats | null): -1 | 0 | 1 {
  const more = COMPARED[a.kind]?.find(([k]) => k === key)?.[1];
  const [x, y] = [a[key], b?.[key]];
  if (more === undefined || b?.kind !== a.kind || typeof x !== "number" || typeof y !== "number" || x === y) return 0;
  return x > y === more ? 1 : -1;
}

/** What the parts can be sorted by: the figures any of them has, then price and name. */
export function sortsFor(parts: FitPart[]): { id: string; label: string }[] {
  const seen = new Map<string, string>();
  for (const p of parts) for (const f of figures(p, null)) if (p.stats && COMPARED[p.stats.kind]) seen.set(f.key, f.label);
  return [...[...seen].map(([id, label]) => ({ id, label })), ...(parts.some((p) => p.sold?.near) ? [{ id: "near", label: "Nearest" }, { id: "price", label: "Cheapest" }] : []), { id: "name", label: "A–Z" }];
}
export function sortParts(parts: FitPart[], by: string): FitPart[] {
  const value = (p: FitPart): number => {
    if (by === "name") return 0;
    if (by === "price") return p.sold?.low ?? Infinity;
    if (by === "near") return p.sold?.near ? (p.sold.near.ring ?? 9) * 1e12 + p.sold.near.price : Infinity;
    const v = p.stats?.[by];
    if (typeof v !== "number") return Infinity;
    return COMPARED[p.stats!.kind]?.find(([k]) => k === by)?.[1] === false ? v : -v;
  };
  // Infinity less Infinity is no number, so the same are told apart first.
  return [...parts].sort((a, b) => (value(a) === value(b) ? a.name.localeCompare(b.name) : value(a) - value(b)));
}
