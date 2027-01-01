// What a mining laser does with its modules (spec decision 531.1). Each laser by itself: they have a
// beam each, and on some ships an operator each, so nothing is added up over the ship. The agent
// says what's in each place, with each part's own figures (`Dock._heads`); what they come to is
// worked out here, since which active modules are on is picked on the page.
import { t } from "./lang/lang.svelte";
import { statRows, type PartStats } from "./partstats";
import type { DockPart } from "./spacedock";

/** What's in one place for a mining laser. A part the game's files don't tell is null. */
export interface Fitted {
  laser: DockPart | null;
  modules: (DockPart | null)[];
  /** How many of the laser's places for modules are free. */
  empty: number;
}
export interface MiningHead extends Fitted {
  /** Where it is, by FleetYards' names: several, when they're alike. */
  spots: string[];
  /** What the ship comes with there. */
  stock: Fitted;
}

/** The figures, in order, with whether more is better (null: neither is said), and for an amount
 * the module's figure that changes it. The others are a bonus in percent, a module's by the same name. */
const FIGURES: [key: string, more: boolean | null, by?: string][] = [
  ["power_most", true, "laser"],
  ["power_min", null, "laser"],
  ["extracts", true, "extraction"],
  ["best", true, ""],
  ["range", true, ""],
  ["resistance", false],
  ["instability", false],
  ["window", true],
  ["rate", true],
  ["inert", false],
  ["cluster", null],
  ["shatter", null],
  ["overcharge", false],
];
const num = (stats: PartStats | null | undefined, key: string): number => (typeof stats?.[key] === "number" ? (stats[key] as number) : 0);
const active = (m: DockPart | null): boolean => m?.stats?.works === "active";

/** One figure: its number, and when there's none to say, each bonus by itself. */
export interface Sum {
  /** null: two modules change it, or one that doesn't multiply, or a module nobody knows is on it. */
  now: number | null;
  /** The laser's own, and each module's. */
  own: number;
  each: number[];
}
/** What a laser does with its always-on modules, and the active ones that are `on` (by their
 * place in the list). **One module multiplies with the laser's own,** as the game's files have it. How
 * two that change the same figure combine isn't in the files, so that's never made up. */
export function laserSums(head: Fitted, on: number[] = []): Record<string, Sum> {
  const laser = head.laser?.stats;
  if (!laser) return {};
  const mods = head.modules.filter((m, i) => !active(m) || on.includes(i));
  const adds = (s: PartStats | null | undefined, key: string) => String(s?.adds ?? "").split(", ").includes(key);
  const out: Record<string, Sum> = {};
  for (const [key, , by = key] of FIGURES) {
    const own = num(laser, key);
    const each = by ? mods.map((m) => num(m?.stats, by)).filter(Boolean) : [];
    if (!own && (!each.length || by !== key)) continue; // an amount it hasn't got stays nothing
    const clear = !by || (mods.every((m) => m?.stats) && each.length < 2 && !(each.length && (adds(laser, key) || mods.some((m) => adds(m?.stats, key)))));
    const bonus = 1 + (each[0] ?? 0) / 100;
    const now = !clear ? null : by === key ? ((1 + own / 100) * bonus - 1) * 100 : own * bonus;
    out[key] = { now: now === null ? null : Math.round(now * 1e4) / 1e4, own, each };
  }
  return out;
}

export interface LaserRow {
  key: string;
  label: string;
  /** "" when there's no number, and the laser has none of its own. */
  value: string;
  /** "+20%, +15%": the modules' own bonuses, when the number leaves them out. */
  each: string[];
  /** Beside what the ship comes with there; "" when it's the same, or can't be said. */
  diff: string;
  beside: -1 | 0 | 1;
}
const shown = (key: string, v: number): string => statRows({ kind: "WeaponMining", size: 0, [key]: v }).does.find((r) => r.key === key)!.value;
const percent = (v: number): string => shown("resistance", v);
const isPercent = (by: string | undefined): boolean => by === undefined;
const differs = (off: number, by: string | undefined): boolean => Math.abs(off) >= (isPercent(by) ? 0.05 : 0.5);
const diffSaid = (key: string, off: number, by: string | undefined): string => (isPercent(by) ? percent(off) : `${off > 0 ? "+" : "−"}${shown(key, Math.abs(off))}`);
const label = (key: string): string => statRows({ kind: "WeaponMining", size: 0, [key]: 1 }).does.find((r) => r.key === key)!.label;

/** The words are looked up when it's called, so call it while drawing. */
export function laserRows(head: MiningHead, on: number[] = []): LaserRow[] {
  const [now, stock] = [laserSums(head, on), laserSums(head.stock)];
  return FIGURES.flatMap(([key, more, by]) => {
    const a = now[key] ?? (isPercent(by) && stock[key] && head.laser?.stats ? { now: 0, own: 0, each: [] } : null);
    if (!a || (a.now === null && !a.each.length)) return []; // something nobody knows is on it
    const b = head.stock.laser?.stats ? (stock[key] ?? (isPercent(by) ? { now: 0 } : null)) : null;
    const off = a.now === null || !b || b.now === null ? 0 : a.now - b.now;
    const small = !differs(off, by);
    return {
      key,
      label: label(key),
      value: a.now !== null ? shown(key, a.now) : a.own ? shown(key, a.own) : "",
      each: a.now === null ? a.each.map(percent) : [],
      diff: small ? "" : diffSaid(key, off, by),
      beside: small || more === null ? 0 : off > 0 === more ? 1 : -1,
    };
  });
}

/** It isn't as the ship comes, in the laser or a module, whether or not a figure says by how much. */
export function headChanged(h: MiningHead): boolean {
  const parts = (f: Fitted) => [f.laser?.cls ?? "", ...f.modules.map((m) => m?.cls ?? "?").sort()].join();
  return parts(h) !== parts(h.stock);
}
/** All of them in a line, for where they're folded: one by its name and power, several by name. */
export function lasersSaid(heads: MiningHead[]): string {
  const many = new Map<string, number>();
  for (const h of heads) {
    const name = h.laser?.name ?? t("spacedock.mining.none");
    many.set(name, (many.get(name) ?? 0) + h.spots.length);
  }
  const names = [...many].map(([name, n]) => (n > 1 ? t("spacedock.mount.times", { n, name }) : name));
  const power = heads.length === 1 ? laserRows(heads[0]).find((r) => r.key === "power_most") : undefined;
  const more = power ? [`${power.label} ${power.value}`, ...(power.each.length ? [t("spacedock.mining.modules", { bonuses: power.each.join(", ") })] : [])] : [];
  return [...names, ...more].join(" · ");
}

/** Its modules that only work when they're switched on: where each is in the list, and what to say of it. */
export function activeModules(head: Fitted): { i: number; name: string; said: string }[] {
  return head.modules.flatMap((m, i) => {
    if (!active(m)) return [];
    const rows = statRows(m!.stats!).does;
    const said = ["lasts", "works"].map((key) => rows.find((r) => r.key === key)?.value);
    return [{ i, name: m!.name, said: said.filter(Boolean).join(" · ") }];
  });
}
/** What's always on: the names of its other modules. */
export const alwaysOn = (head: Fitted): string[] => head.modules.filter((m) => !active(m)).map((m) => m?.name || t("spacedock.mount.unknown"));

/** The same figures among a ship's totals, for what one change moved (decision 487.1): one for
 * each place, as rows part and join when one of several alike changes. Active modules aren't in them,
 * and one there's no number for is NaN. */
export const headSums = (heads: MiningHead[]): Record<string, number> =>
  Object.fromEntries(heads.flatMap((h) => h.spots.flatMap((spot) => Object.entries(laserSums(h)).map(([key, s]) => [`${MINING}${key}:${spot}`, s.now ?? NaN]))));
const MINING = "mining:";
/** The figures of a laser that say the most, for where there's little room. */
const FIRST = ["power_most", "extracts", "resistance", "instability"];
/** What one change moved, short enough to leave the ship in view on a phone: of the lasers' figures
 * the first four that say the most, or four of the others when it's only those, and how many more. */
export function inShortOf<T extends { key: string }>(rows: T[]): { shown: T[]; more: number } {
  const lasers = rows.filter((r) => r.key.startsWith(MINING));
  const first = lasers.filter((r) => FIRST.includes(r.key.slice(MINING.length).split(" ")[0]));
  const kept = new Set((first.length ? first : lasers).slice(0, 4));
  const shown = rows.filter((r) => !r.key.startsWith(MINING) || kept.has(r));
  return { shown, more: rows.length - shown.length };
}
/** And those that differ: one said once, when several lasers changed alike. */
export function headChanges(now: Record<string, number>, was: Record<string, number>): LaserRow[] {
  const out = new Map<string, LaserRow>();
  // (The least power goes with the most, and the line is short.)
  for (const [key, more, by] of FIGURES.filter(([k]) => k !== "power_min"))
    for (const at of new Set([...Object.keys(now), ...Object.keys(was)])) {
      if (!at.startsWith(`${MINING}${key}:`)) continue;
      const other = at.replace(`:${key}:`, ":power_most:"); // a laser was there before, and is now
      if (now[other] === undefined || was[other] === undefined) continue;
      if (!isPercent(by) && (now[at] === undefined || was[at] === undefined)) continue;
      const [a, b] = [now[at] ?? 0, was[at] ?? 0];
      const off = a - b;
      if (Number.isNaN(off) || !differs(off, by)) continue;
      const row: LaserRow = { key: `${MINING}${key}`, label: label(key), value: shown(key, a), each: [], diff: diffSaid(key, off, by), beside: more === null ? 0 : off > 0 === more ? 1 : -1 };
      out.set(`${row.key} ${row.value} ${row.diff}`, { ...row, key: `${row.key} ${row.value} ${row.diff}` });
    }
  return [...out.values()];
}
