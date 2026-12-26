// Spacedock (spec decisions 378.1 and 378.2): any ship as it comes, its mounts, and what goes on
// each. The agent works it out (spacedock.py); what a mount is called, how parts are compared
// and sorted, is here.
import type { Get, Offer } from "./finder.svelte";
import { maybe, t, wants, type Key } from "./lang/lang.svelte";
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
  /** Where each of them is on the 3D ship, by FleetYards' names from the hull in. */
  spots: string[];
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

// The words are the page's own, by the game's word for the part (`spacedock.kind.<it, in small
// letters>`, one or many) and by the group's id (`spacedock.group.<id>`): looked up when these
// are called, so call them while drawing.

/** The groups on the page, in order: the first kinds of each come first in it. */
const GROUPS: { id: string; kinds: string[] }[] = [
  { id: "weapons", kinds: ["Turret", "WeaponGun", "TurretBase", "EMP", "QuantumInterdictionGenerator"] },
  { id: "missiles", kinds: ["MissileLauncher", "BombLauncher", "Missile", "Bomb"] },
  { id: "systems", kinds: ["Shield", "PowerPlant", "Cooler", "QuantumDrive", "JumpDrive", "Radar"] },
  { id: "utility", kinds: ["WeaponMining", "MiningModifier", "ToolArm", "SalvageHead", "SalvageModifier", "TractorBeam", "UtilityTurret", "Container", "Module"] },
  { id: "flight", kinds: ["FlightController"] },
];

/** "Gun" or "Guns": what goes there, for one or for several alike. One the page has no word for is a "Mount". */
export const kindName = (kind: string, n: number): string => maybe(`spacedock.kind.${kind.toLowerCase()}`, { n }) ?? t("spacedock.kind.other", { n });
/** A group's heading: "Weapons". */
export const groupName = (id: string): string => maybe(`spacedock.group.${id}`) ?? id;

/** "Guns, S3", "Missile rack, S1 to S2"; no size where none is known. */
export function mountName(m: DockMount): string {
  const name = kindName(m.kind, m.n);
  if (!m.most || m.kind === "FlightController") return name;
  return m.least < m.most ? t("spacedock.mount.sized_range", { name, least: m.least, most: m.most }) : t("spacedock.mount.sized", { name, size: m.most });
}
/** "2 × Guns, S3" for several, and the name alone for one. */
export const timesName = (n: number, name: string): string => (n > 1 ? t("spacedock.mount.times", { n, name }) : name);

export function mountGroups(mounts: DockMount[]): { id: string; mounts: DockMount[] }[] {
  const known = GROUPS.flatMap((g) => g.kinds);
  const rank = (m: DockMount) => known.indexOf(m.kind);
  const out = GROUPS.map((g) => ({ id: g.id, mounts: mounts.filter((m) => g.kinds.includes(m.kind)).sort((a, b) => rank(a) - rank(b) || b.most - a.most) }));
  return [...out, { id: "other", mounts: mounts.filter((m) => rank(m) < 0) }].filter((g) => g.mounts.length);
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

// ---------------------------------------------------------------- where a mount is

const WHERE = ["nose", "chin", "wing", "wingtip", "body", "tail", "side", "top", "bottom", "belly", "center", "front", "rear"];
/** The one word that says where they all are ("wing"), as FleetYards names them; "" for none.
 * It's found in FleetYards' names and is an id here: the page says it with `whereName`. */
export function whereOf(m: DockMount): string {
  const said = m.spots.map((s) => s.split("/").at(-1)!.split(/[_\W]+/));
  return WHERE.find((w) => said.length > 0 && said.every((words) => words.includes(w))) ?? "";
}

/** That word in the language on show (`spacedock.where.<word>`). */
export const whereName = (where: string): string => maybe(`spacedock.where.${where}`) ?? where;

/** Each of a mount's places on the 3D ship, with what to go by when FleetYards doesn't say where
 * it is itself: what's on it, the nearest in first. */
export function placesOf(m: DockMount): string[][] {
  if (m.kind === "FlightController") return []; // in the ship's computer: nowhere on the hull
  const under = (x: DockMount): string[] => [...x.on.flatMap((y) => y.spots), ...x.on.flatMap(under)];
  const deeper = under(m);
  return m.spots.map((s) => [s, ...deeper.filter((d) => d.startsWith(`${s}/`))]);
}

export type Marks = Record<string, ([number, number] | null)[]>;
/** Which side of the ship each box goes, from where its mounts are on the screen: about as much on
 * each, from the top down, so few lines cross. One with no known place goes last. */
export function sidesOf(mounts: DockMount[], at: Marks): { left: DockMount[]; right: DockMount[] } {
  const size = (m: DockMount): number => 1 + m.on.reduce((n, x) => n + size(x), 0);
  const middle = (m: DockMount): [number, number] | null => {
    const known = (at[m.at] ?? []).filter((p) => p !== null);
    return known.length ? [known.reduce((n, p) => n + p[0], 0) / known.length, known.reduce((n, p) => n + p[1], 0) / known.length] : null;
  };
  const placed = mounts.map((m) => ({ m, p: middle(m), n: size(m) }));
  const across = placed.filter((x) => x.p).sort((a, b) => a.p![0] - b.p![0]);
  const half = across.reduce((n, x) => n + x.n, 0) / 2;
  const sides = { left: [] as typeof across, right: [] as typeof across };
  const taken = { left: 0, right: 0 };
  const put = (side: "left" | "right", x: (typeof across)[number]) => (sides[side].push(x), (taken[side] += x.n));
  for (const x of across) put(taken.left + x.n / 2 <= half ? "left" : "right", x);
  for (const side of [sides.left, sides.right]) side.sort((a, b) => a.p![1] - b.p![1]);
  for (const x of placed.filter((y) => !y.p)) put(taken.left <= taken.right ? "left" : "right", x);
  return { left: sides.left.map((x) => x.m), right: sides.right.map((x) => x.m) };
}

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
/** The message that says a figure after its number, in a mount's row ("350 damage a second"):
 * `spacedock.fig.<its key>`, with the number as `<n>{value}</n>`. One the page has no such
 * words for is said by its name as it comes (`{label}`). */
export function figureKey(f: Pick<Figure, "key">): Key {
  const key = `spacedock.fig.${f.key}`;
  return wants(key) ? (key as Key) : "spacedock.fig.other";
}
function beside(key: string, a: PartStats, b: PartStats | null): -1 | 0 | 1 {
  const more = COMPARED[a.kind]?.find(([k]) => k === key)?.[1];
  const [x, y] = [a[key], b?.[key]];
  if (more === undefined || b?.kind !== a.kind || typeof x !== "number" || typeof y !== "number" || x === y) return 0;
  return x > y === more ? 1 : -1;
}

/** What the parts can be sorted by: the figures any of them has, then price and name (the
 * Market's own three, in its words). */
export function sortsFor(parts: FitPart[]): { id: string; label: string }[] {
  const seen = new Map<string, string>();
  for (const p of parts) for (const f of figures(p, null)) if (p.stats && COMPARED[p.stats.kind]) seen.set(f.key, f.label);
  return [
    ...[...seen].map(([id, label]) => ({ id, label })),
    ...(parts.some((p) => p.sold?.near) ? [{ id: "near", label: t("market.sort.near") }, { id: "price", label: t("market.sort.price") }] : []),
    { id: "name", label: t("market.sort.name") },
  ];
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
