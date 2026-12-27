// Spacedock (spec decisions 378.1 and 378.2): any ship as it comes, its mounts, and what goes on
// each. The agent works it out (spacedock.py); what a mount is called, how parts are compared
// and sorted, is here.
import type { Get, Offer } from "./finder.svelte";
import type { WornPart } from "./holo/spots";
import { ask } from "./lists.svelte";
import { statOrder, statRows, type PartStats } from "./partstats";

export interface DockShips {
  ships: { cls: string; name: string; maker: string }[];
  yours: OwnShip[];
  /** How many parts each loadout still takes, by its id (decision 393.1). */
  get: Record<string, number>;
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
  /** The game's class for it: what a loadout keeps. */
  cls: string;
  name: string;
  size: number;
  /** "A", and "Military", where the game says so (decision 397.1). */
  grade: string;
  make: string;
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
  /** It isn't what the ship comes with there. */
  changed: boolean;
  /** How many of them are still to get for it. */
  get: number;
  on: DockMount[];
}
/** What tells a ship from others at a glance (decision 396.1), each only where something says so. */
export interface ShipAbout {
  maker: string;
  /** In a word: "small". */
  size?: string;
  /** In metres, and SCU. */
  length?: number;
  cargo?: number;
  /** The least a shop sells one for. */
  price: number | null;
}
export interface DockShip {
  cls: string;
  name: string;
  id: string;
  about: ShipAbout;
  /** All its mounts are here; else only what's inside it. */
  whole: boolean;
  mounts: DockMount[];
  /** What its parts come to, and what they do as it comes: `"<kind>.<figure>"`. */
  totals: Totals;
  stock: Totals;
  /** What it wears with this loadout; null: the paint it comes in (decision 386.1). */
  livery: { id: string; name: string } | null;
  /** How many are made for it. */
  liveries: number;
  /** What the loadout takes that isn't on the ship; null for a ship as it comes. */
  wants: { priced: boolean; parts: Wanted[] } | null;
  /** When this is what's on a ship of yours: how many parts the Ledger hasn't got where they are. */
  moves: number;
}
/** A part of a loadout that isn't on the ship: how many you have, are on a list for this ship, and
 * are still to get. */
export interface Wanted {
  /** The game's class for it, "" for a livery, which goes by the price lists' id. */
  cls: string;
  id: string;
  name: string;
  kind: string;
  size: number;
  have: number;
  listed: number;
  get: number;
  /** Its places on the ship. */
  spots: string[];
  /** The least a shop sells it for. */
  low: number | null;
  /** Where you have some, and the lists it's on. */
  at: string[];
  lists: string[];
}
export type Totals = Record<string, number>;
/** One of your loadouts (decision 383.2), as the live feed has it. */
export interface Loadout {
  id: string;
  cls: string;
  model: string;
  /** The ship of yours it's for; null: any of that model, or one you plan. */
  ship: string | null;
  name: string;
  fitted: boolean;
  changes: number;
  /** When it was last changed. */
  t: number;
}
export interface DockState {
  loadouts: Loadout[];
  undo: { rev: number; said: string } | null;
}
export interface FitPart extends DockPart {
  /** It's in there now. */
  now: boolean;
  /** It's what the ship comes with. */
  stock: boolean;
  /** The price lists know it: it has a page of its own in the Market. */
  listed: boolean;
  /** How many you have that nothing counts on, and how many are on a list for this ship. */
  have: number;
  wanted: number;
  sold: { near: Offer | null; low: number | null; shops: number; ways: Get[] } | null;
}
export interface Fitting {
  at: string;
  /** There are price lists, so "not sold" means something. */
  prices: boolean;
  parts: FitPart[];
}

/** A livery made for a ship, by FleetYards' id for it. */
export interface Livery {
  id: string;
  name: string;
  now: boolean;
  /** The price lists' id for it, when they know one of that name for this ship. */
  thing: string | null;
  sold: FitPart["sold"];
}
/** Where the ship's livery is, among its mounts' paths. */
export const LIVERY = "livery";
/** The paint it comes in, among its liveries. */
export const FACTORY = "factory";
/** Its livery as one of its mounts, for the list; null where none are known for it. */
export function liveryBox(ship: DockShip): DockMount | null {
  if (!ship.liveries && !ship.livery) return null;
  const has = { id: "", cls: "", name: ship.livery?.name ?? "The paint it comes in", size: 0, grade: "", make: "", stats: null };
  return { at: LIVERY, n: 1, kind: "Livery", least: 0, most: 0, fixed: false, has, unknown: false, spots: [], changed: !!ship.livery, get: ship.wants?.parts.find((p) => p.kind === "Livery")?.get ?? 0, on: [] };
}
/** What the 3D ship wears: with its liveries open the one that's looked at, else its own when it's
 * shown painted, and null for the hologram. */
export function coatOf(ship: DockShip, pick: Pick<DockPick, "at" | "part" | "painted">): string | null {
  const own = ship.livery?.id ?? "";
  if (pick.at !== LIVERY) return pick.painted ? own : null;
  return pick.part === FACTORY ? "" : pick.part || own;
}

const get = <T>(path: string, signal: AbortSignal) => ask<T>(`/api/spacedock/${path}`, { signal, cache: "no-store" });
export const dockShips = (signal: AbortSignal) => get<DockShips>("ships", signal);
/** Picks a ship: the PC may then ask FleetYards for its mounts, if that's switched on. */
export const dockShip = (cls: string, loadout: string, ship: string, signal: AbortSignal) => get<DockShip>(`ship?${new URLSearchParams({ cls, loadout, ship })}`, signal);
export const dockFits = (cls: string, at: string, loadout: string, ship: string, signal: AbortSignal) => get<Fitting>(`fits?${new URLSearchParams({ cls, at, loadout, ship })}`, signal);
export const dockLiveries = (cls: string, loadout: string, signal: AbortSignal) => get<{ prices: boolean; liveries: Livery[] }>(`fits?${new URLSearchParams({ cls, at: LIVERY, loadout })}`, signal);

/** What a loadout still takes is open, where a mount's path goes. */
export const TOGET = "get";

/** What's open: kept while the page is, whichever tool is picked. */
export interface DockPick {
  cls: string;
  /** Which of your ships, when it's one. */
  ship: string;
  /** "" for the ship as it comes. */
  loadout: string;
  at: string;
  /** The place that's open, by its name: rows part and join as parts change. */
  spot: string;
  /** A part's page; for its livery, the one that's looked at. */
  part: string;
  /** The ship is shown painted, livery page or not. */
  painted: boolean;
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
  Livery: ["Livery", "Liveries"],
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
/** What's on a mount, by its name. One nobody names (a mining arm's turret) isn't empty: what's on
 * it says enough, and with nothing on it that's what's said. */
export function calledAt(m: DockMount): string {
  if (m.has?.name) return m.has.name;
  if (m.has || m.unknown) return m.on.some((x) => x.has || x.unknown) ? "" : "Something your game files don't name";
  return m.fixed && m.kind !== "MiningModifier" ? "" : "Empty";
}
/** The row a place is in now. */
export function rowOf(mounts: DockMount[], spot: string): string {
  for (const m of mounts) {
    if (m.spots.includes(spot)) return m.at;
    const deeper = rowOf(m.on, spot);
    if (deeper) return deeper;
  }
  return "";
}
/** What tells several alike apart: the side each is on when that does, else a number. */
export function sidesSaid(spots: string[]): string[] {
  const words = spots.map((s) => ["left", "right", "top", "bottom", "front", "rear"].filter((w) => s.split(/[/_\W]+/).includes(w)).join(" "));
  const good = words.every(Boolean) && new Set(words).size === words.length;
  return spots.map((_, i) => (good ? words[i][0].toUpperCase() + words[i].slice(1) : String(i + 1)));
}

/** The models you've made loadouts for and don't have: the ones you plan. */
export function planned(loadouts: Loadout[], yours: OwnShip[]): { cls: string; name: string }[] {
  const have = new Set(yours.map((y) => y.cls));
  return [...new Map(loadouts.filter((l) => !have.has(l.cls)).map((l) => [l.cls, { cls: l.cls, name: l.model }])).values()].sort((a, b) => a.name.localeCompare(b.name));
}
/** A ship's loadouts: its own, and those for any of its model. Without a ship, all of the model's. */
export const loadoutsOf = (loadouts: Loadout[], cls: string, ship: string): Loadout[] => loadouts.filter((l) => l.cls === cls && (!ship || l.ship === null || l.ship === ship));

/** Every number along the way: two wings with a gun each are two guns. */
export const howMany = (found: { mount: DockMount; around: DockMount[] }): number => [...found.around, found.mount].reduce((n, m) => n * m.n, 1);

// ---------------------------------------------------------------- where a mount is

const WHERE = ["nose", "chin", "wing", "wingtip", "body", "tail", "side", "top", "bottom", "belly", "center", "front", "rear"];
/** The one word that says where they all are ("wing"), as FleetYards names them; "" for none. */
export function whereOf(m: DockMount): string {
  const said = m.spots.map((s) => s.split("/").at(-1)!.split(/[_\W]+/));
  return WHERE.find((w) => said.length > 0 && said.every((words) => words.includes(w))) ?? "";
}

/** Each of a mount's places on the 3D ship, with what to go by when FleetYards doesn't say where
 * it is itself: what's on it, the nearest in first. */
export function placesOf(m: DockMount): string[][] {
  if (m.kind === "FlightController") return []; // in the ship's computer: nowhere on the hull
  const under = (x: DockMount): string[] => [...x.on.flatMap((y) => y.spots), ...x.on.flatMap(under)];
  const deeper = under(m);
  return m.spots.map((s) => [s, ...deeper.filter((d) => d.startsWith(`${s}/`))]);
}

/** The same for the mount that's open, and then what it's on: nobody says where a laser's modules
 * are, and they're on the laser. */
export const nearestOf = (m: DockMount): string[][] =>
  placesOf(m).map((p) => {
    const steps = p[0].split("/");
    return [...p, ...steps.slice(1).map((_, i) => steps.slice(0, steps.length - 1 - i).join("/"))];
  });

/** The places that can be picked on the 3D ship, as ``placesOf``: all but the ship's own. */
export const pickable = (mounts: DockMount[]): string[][] => mounts.flatMap((m) => [...(m.fixed ? [] : placesOf(m)), ...pickable(m.on)]);

/** What's meant by picking a place on the ship: a gimbal is picked for the gun on it, which its
 * page leads to and from. */
export function meant(mounts: DockMount[], spot: string): string {
  const m = findMount(mounts, rowOf(mounts, spot))?.mount;
  const on = m?.kind === "Turret" ? m.on.filter((x) => x.has).flatMap((x) => x.spots.filter((s) => s.startsWith(`${spot}/`))) : [];
  return on.length === 1 ? on[0] : spot;
}

/** What's on the ship that it doesn't come with, and every place on that, the outer ones first
 * (decision 385.1). */
export function wornOf(mounts: DockMount[], under = ""): WornPart[] {
  // One place on a part, or several alike: the rows are of every part alike, so each spot counts
  // those on the same one.
  const on = (spot: string) => spot.slice(0, Math.max(0, spot.lastIndexOf("/")));
  const many = new Map<string, number>();
  for (const m of mounts) for (const s of m.spots) many.set(on(s), (many.get(on(s)) ?? 0) + 1);
  return mounts.flatMap((m) => {
    const mine = m.changed || !!under;
    const here = mine ? m.spots.map((spot) => ({ spot, cls: m.has?.cls ?? "", name: m.has?.name ?? "", kind: m.kind, alone: many.get(on(spot)) === 1 })) : [];
    return [...here, ...wornOf(m.on, mine ? m.at : "")];
  });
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
function beside(key: string, a: PartStats, b: PartStats | null): -1 | 0 | 1 {
  const more = COMPARED[a.kind]?.find(([k]) => k === key)?.[1];
  const [x, y] = [a[key], b?.[key]];
  if (more === undefined || b?.kind !== a.kind || typeof x !== "number" || typeof y !== "number" || x === y) return 0;
  return x > y === more ? 1 : -1;
}

export interface Compared {
  key: string;
  label: string;
  /** What this one has, and the other; "" where it has none. */
  value: string;
  other: string;
  beside: -1 | 0 | 1;
}
/** Two parts of a kind, figure by figure (decision 397.1): what either has. */
export function compared(stats: PartStats, other: PartStats): { does: Compared[]; ship: Compared[] } {
  const [a, b] = [statRows(stats), statRows(other)];
  const both = (of: "does" | "ship") => {
    const order = statOrder(stats.kind)[of];
    const [mine, theirs] = [new Map(a[of].map((r) => [r.key, r])), new Map(b[of].map((r) => [r.key, r]))];
    return order.flatMap((key) => {
      const [x, y] = [mine.get(key), theirs.get(key)];
      return x || y ? [{ key, label: (x ?? y)!.label, value: x?.value ?? "", other: y?.value ?? "", beside: x?.value === y?.value ? 0 : beside(key, stats, other) }] : [];
    });
  };
  return { does: both("does"), ship: both("ship") };
}

/** What a list of parts can be narrowed to (decision 397.1): the kind of damage for what shoots, else
 * the class the game gives. "" for one that doesn't say. */
export function sortOf(p: DockPart): string {
  const said = p.stats?.kind === "Missile" || p.stats?.kind === "WeaponGun" ? String((p.stats.kind === "Missile" ? p.stats.follows : p.stats.kinds) ?? "").split(",")[0] : p.make;
  return ({ CrossSection: "Cross section", Electromagnetic: "EM" } as Record<string, string>)[said] ?? (said && said[0].toUpperCase() + said.slice(1));
}
/** "Military, grade C", as far as the game says. */
export const gradeSaid = (p: DockPart): string => [p.make, p.grade && `${p.make ? "grade" : "Grade"} ${p.grade}`].filter(Boolean).join(", ");
/** The choices, and what "all of them" is called; none where there's nothing to tell apart. */
export function sortsOf(parts: DockPart[]): { any: string; all: string[] } | null {
  const all = [...new Set(parts.map(sortOf).filter(Boolean))].sort((a, b) => a.localeCompare(b));
  if (all.length < 2) return null;
  // (A place that takes a gimbal or a gun lists both.)
  const kind = parts.find((p) => sortOf(p))?.stats?.kind;
  return { any: kind === "WeaponGun" ? "Any damage" : kind === "Missile" ? "Any lock" : "Any class", all };
}

/** A label that's said before its figure, not after it: "Aim assist to 978 m". */
const LEADS = /(?: to| from| in| for| after)$|^(?:Holds|Works|Lasts|Follows)$/;
/** What a part is best told by, in a few words for its mount's box: "589 damage per second". Of a
 * laser's module that's what it changes first, and how it works only when that's all there is. */
export function figureSaid(part: DockPart): string {
  if (!part.stats) return "";
  const rows: { key: string; label: string; value: string }[] = part.stats.kind === "MiningModifier" ? statRows(part.stats).does : figures(part, null);
  const f = rows.find((r) => r.key !== "works" && r.key !== "lasts") ?? rows[0];
  if (!f) return "";
  if (f.key === "kinds" || f.value.includes("Mm/s")) return f.value;
  return LEADS.test(f.label) ? `${f.label} ${f.key === "works" ? f.value[0].toLowerCase() + f.value.slice(1) : f.value}` : `${f.value} ${f.label[0].toLowerCase()}${f.label.slice(1)}`;
}

/** A figure's name where there's little room: "Damage/sec". */
export const inShort = (label: string): string => label.replace(/ per second$/, "/sec").replace(/ per /, "/");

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

// ---------------------------------------------------------------- what it all comes to

const n = (v: number) => v.toLocaleString("en-US", { maximumFractionDigits: Math.abs(v) >= 100 ? 0 : 1 });
/** What's shown of a ship's totals, and whether more is better: null when neither is. */
const TOTALS: [key: string, label: string, more: boolean | null, write?: (v: number) => string][] = [
  ["WeaponGun.dps", "Damage per second", true],
  ["WeaponGun.sustained", "Sustained", true],
  ["WeaponGun.alpha", "Damage per salvo", true],
  ["distortion", "Distortion per second", true],
  ["missiles", "Missiles", true],
  ["Missile.damage", "Their damage", true],
  ["bombs", "Bombs", true],
  ["Bomb.damage", "Their damage", true],
  ["Shield.shield", "Shield health", true],
  ["Shield.regen", "Shield regen per second", true],
  ["PowerPlant.made", "Power made", true],
  ["power", "Power used at most", false],
  ["Cooler.cooling", "Cooling", true],
  ["QuantumDrive.speed", "Quantum speed", true, (v) => `${n(v / 1e6)} Mm/s`],
  ["QuantumDrive.spool", "Spool", false, (v) => `${n(v)} s`],
  ["Container.scu", "Ore it holds", true, (v) => `${n(v)} SCU`],
];
export interface TotalRow {
  key: string;
  label: string;
  value: string;
  /** Beside the ship as it comes: "+120"; "" when it's the same. */
  diff: string;
  beside: -1 | 0 | 1;
}
export function totalRows(now: Totals, stock: Totals): TotalRow[] {
  return TOTALS.filter(([key]) => now[key] || stock[key]).map(([key, label, more, write = n]) => {
    const [a, b] = [now[key] ?? 0, stock[key] ?? 0];
    const diff = Math.round((a - b) * 1000) / 1000;
    return { key, label, value: write(a), diff: diff ? `${diff > 0 ? "+" : "−"}${write(Math.abs(diff))}` : "", beside: !diff || more === null ? 0 : diff > 0 === more ? 1 : -1 };
  });
}
/** A ship in a line, the maker first. */
export function aboutSaid(a: ShipAbout, price: (v: number) => string): string[] {
  const size = a.size ? a.size[0].toUpperCase() + a.size.slice(1) : "";
  return [a.maker, size, a.length ? `${n(a.length)} m` : "", a.cargo ? `${n(a.cargo)} SCU` : "", a.price ? `from ${price(a.price)} aUEC` : ""].filter(Boolean);
}
/** How many loadouts a ship has, for its card. */
export const loadoutsSaid = (many: number): string => (many ? `${many} loadout${many === 1 ? "" : "s"}` : "");

/** What a loadout still takes, in words: "4 parts to get, 120,000 aUEC at the least". */
export function wantsSaid(wants: DockShip["wants"], price: (v: number) => string): string {
  if (!wants) return "";
  const sum = (of: (p: Wanted) => number) => wants.parts.reduce((n, p) => n + of(p), 0);
  const [get, have, listed] = [sum((p) => p.get), sum((p) => p.have), sum((p) => p.listed)];
  const rest = [have ? `${have} you have already` : "", listed ? `${listed} on a list` : ""].filter(Boolean).join(", ");
  if (!get) return rest ? `Nothing left to get: ${rest}` : "";
  const unsold = wants.priced ? sum((p) => (p.low === null ? p.get : 0)) : 0;
  const cost = !wants.priced || unsold === get ? "" : `, ${price(sum((p) => (p.low ?? 0) * p.get))} aUEC at the least`;
  const nobody = unsold ? (unsold === get ? ", sold in no shop UEX knows" : `, and ${unsold} of them sold in no shop UEX knows`) : "";
  return `${get} part${get === 1 ? "" : "s"} to get${cost}${nobody}${rest ? `. ${rest[0].toUpperCase()}${rest.slice(1)}` : ""}`;
}

/** The parts of a loadout at some places and on what's there; all of them for none. */
export const wantedAt = (wants: DockShip["wants"], spots: string[]): Wanted[] =>
  (wants?.parts ?? []).filter((p) => !spots.length || p.spots.some((s) => spots.some((x) => s === x || s.startsWith(`${x}/`))));

/** The loadout a ship is on its way to: the last one that was changed and isn't on it. */
export function aimedFor(loadouts: Loadout[], cls: string, ship: string): Loadout | null {
  return loadoutsOf(loadouts, cls, ship)
    .filter((l) => !l.fitted && l.changes)
    .reduce<Loadout | null>((a, b) => (a && a.t >= b.t ? a : b), null);
}

/** Every mount that can be opened, in the page's order, each with how deep it is. */
export function inOrder(mounts: DockMount[]): { mount: DockMount; deep: number }[] {
  const walk = (m: DockMount, deep: number): { mount: DockMount; deep: number }[] => [...(m.fixed ? [] : [{ mount: m, deep }]), ...m.on.flatMap((x) => walk(x, m.fixed ? deep : deep + 1))];
  return mountGroups(mounts).flatMap((g) => g.mounts.flatMap((m) => walk(m, 0)));
}
