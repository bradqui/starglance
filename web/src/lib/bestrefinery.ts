// Which refinery gives the most for some ore (spec decision 469.1): each ore's amount with its bonus there,
// by what the refined material sells for. The agent says what's known of every refinery
// (`GET /api/refineries`, from UEX's public lists); the pick is worked out here, so it follows the
// ship, and each switch of a new job, at once.

import { samePlace } from "./cargo";
import type { RefineryState, RJob } from "./refinery";

export interface Works {
  name: string;
  system: string;
  /** You're at it. */
  here: boolean;
  /** In Gm; null: not known, or in another system. */
  away: number | null;
  /** In percent, by ore. An ore that isn't there has no bonus. */
  bonus: Record<string, number>;
  /** Of those, the ones you read there yourself (decision 48V.1), each with when. */
  read?: Record<string, number>;
  /** When the oldest of its bonuses was reported. */
  t: number;
  /** Before the version that's live now came out. */
  old: boolean;
}

export interface KnownWorks {
  /** The system you're in, or null. */
  system: string | null;
  from: string | null;
  /** Distances can be told from where you are. */
  located: boolean;
  /** The live version ("5.0"), and when it came out. */
  patch: string | null;
  since: number | null;
  refineries: Works[];
  /** aUEC for 1 SCU of what's made of each ore. */
  sells: Record<string, number>;
}

export interface Load {
  what: string;
  amount: number;
}

/** Less than this apart is as good as equal, and then the closest is the one to go to. */
export const WORTH = 0.02;

export interface Ranked extends Works {
  value: number;
  /** Beside the closest, or beside a refinery with no bonuses where no distance is known: 0.09
   * for 9% more. */
  more: number;
}

export interface Best {
  pick: Ranked;
  /** null: no distance is known. */
  closest: Ranked | null;
  /** The pick over the closest; 0 when it's the same one. */
  gain: number;
  /** Every one in the system, the most first. */
  all: Ranked[];
  /** They all give the same for this. */
  same: boolean;
  /** One in another system that gives more than the pick, and how much. */
  elsewhere: { works: Works; more: number } | null;
  /** Ore with no price known. It isn't counted beside ore that has one; where none has, they're
   * compared by amount. */
  unpriced: string[];
  /** Ore no refinery has a bonus listed for. */
  unlisted: string[];
}

/** Each ore once, by its name: its quality makes no difference here. */
export function loadOf(lines: { what: string; amount: number }[]): Load[] {
  const sums = new Map<string, number>();
  for (const l of lines) sums.set(l.what, (sums.get(l.what) ?? 0) + l.amount);
  return [...sums].map(([what, amount]) => ({ what, amount })).filter((l) => l.amount > 0);
}

const bonus = (w: Works, what: string) => 1 + (w.bonus[what] ?? 0) / 100;
const least = (some: Ranked[]) => some.reduce((a, b) => ((b.away ?? Infinity) < (a.away ?? Infinity) || (b.away === a.away && b.value > a.value) ? b : a));

/** null: nothing to compare, or it isn't known which system you're in. */
export function best(known: KnownWorks, load: Load[]): Best | null {
  const there = known.refineries.filter((w) => w.system === known.system);
  if (!load.length || !there.length) return null;
  const unpriced = load.map((l) => l.what).filter((o) => !known.sells[o]);
  // What nobody buys adds nothing beside what sells; with only that, it's the amount that counts.
  const worth = (o: string) => (unpriced.length === load.length ? 1 : (known.sells[o] ?? 0));
  const value = (w: Works) => load.reduce((x, l) => x + l.amount * bonus(w, l.what) * worth(l.what), 0);
  const plain = load.reduce((x, l) => x + l.amount * worth(l.what), 0);
  const all: Ranked[] = there.map((w) => ({ ...w, value: value(w), more: 0 }));
  const near = all.filter((w) => w.away !== null);
  const closest = near.length ? least(near) : null;
  for (const w of all) w.more = w.value / (closest?.value ?? plain) - 1;
  all.sort((a, b) => b.value - a.value || (a.away ?? Infinity) - (b.away ?? Infinity) || a.name.localeCompare(b.name));
  // (Those as good as equal; of them the closest. One nobody has a distance for can still win. Where
  // the very closest isn't among them, what's picked has to be worth the way from it.)
  const most = all.filter((w) => w.value * (1 + WORTH) > all[0].value);
  const equal = closest && !most.includes(closest) ? most.filter((w) => w.value >= closest.value * (1 + WORTH)) : most;
  const pick = equal.some((w) => w.away !== null) ? least(equal) : all[0];
  const away = known.refineries
    .filter((w) => w.system !== known.system)
    .map((works) => ({ works, more: value(works) / pick.value - 1 }))
    .sort((a, b) => b.more - a.more)[0];
  return {
    pick,
    closest,
    gain: closest ? pick.value / closest.value - 1 : 0,
    all,
    same: all.every((w) => Math.abs(w.value - all[0].value) < 1e-6 * all[0].value),
    elsewhere: away && away.more >= WORTH ? away : null,
    unpriced,
    unlisted: load.map((l) => l.what).filter((o) => !known.refineries.some((w) => o in w.bonus)),
  };
}

/** Which of some ore's bonuses there you read yourself, and when the first of them was; null for
 * none. `all`: of every one of them, so nothing counts there that players reported. */
export function readBy(w: Works, load: Load[]): { ores: string[]; t: number; all: boolean } | null {
  const ores = load.map((l) => l.what).filter((o) => w.read?.[o]);
  return ores.length ? { ores, t: Math.min(...ores.map((o) => w.read![o])), all: ores.length === load.length } : null;
}

/** How much of the ore came back in your last job with every yield entered, without the bonuses
 * there: 0.45. Only of a job since the live version came out, for a new one can change it; null
 * where there's none, or it isn't known what its refinery gives. */
export function yieldOf(r: Pick<RefineryState, "jobs" | "done">, known: KnownWorks): number | null {
  const since = known.since ?? 0;
  const jobs = [...r.jobs, ...r.done].filter((j) => j.started >= since && j.lines.length > 0 && j.lines.every((l) => l.expected != null)).sort((a, b) => b.started - a.started);
  for (const j of jobs) {
    const at = placeOf(j, known);
    if (!at) continue;
    const plain = j.lines.reduce((x, l) => x + l.amount * bonus(at, l.what), 0);
    const share = j.lines.reduce((x, l) => x + (l.expected ?? 0), 0) / plain;
    if (share > 0 && share < 1.2) return share;
  }
  return null;
}
const placeOf = (j: RJob, known: KnownWorks): Works | undefined => {
  const at = known.refineries.filter((w) => samePlace(w.name, j.place));
  return at.length === 1 ? at[0] : undefined;
};

/** The refinery typed in a new job, among those in your system. */
export const worksAt = (b: Best, place: string): Ranked | undefined => b.all.find((w) => samePlace(w.name, place));
