// Selling material, the same in every tool that has some (decisions 327.1 and 327.2): what was
// sold and which runs it came from, and what a run has really made so far. The agent's part is
// toolsales.py.

import { auec, scu, type MTotals } from "./mining";

/** Which session some material came from; `id` null: ore you had, from none. */
export interface RRun {
  id: string | null;
  started: number | null;
  amount: number;
}

export interface Sale {
  id: string;
  what: string;
  kind: string;
  quality: number | null;
  /** Handed in: for a contract, its pay in place of a price. */
  why: "sold" | "handed in" | string;
  t: number;
  /** SCU. */
  amount: number;
  /** aUEC, for all of it. */
  price: number;
  /** Where, if it was said. */
  place: string | null;
  runs: RRun[];
}

/** The last sales, and how many there are in all. */
export interface SalesPart {
  sales: Sale[];
  sales_count: number;
}

/** "run of Sun 20 Dec", "runs of Sun 20 Dec and Mon 21 Dec, ore you had". */
export function runsLabel(runs: RRun[]): string {
  const day = (t: number) => new Date(t).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
  const days = [...new Set(runs.filter((r) => r.started != null).map((r) => day(r.started as number)))];
  const parts = days.length ? [`${days.length === 1 ? "run of" : "runs of"} ${list(days)}`] : [];
  if (runs.some((r) => !r.id)) parts.push("ore you had");
  return parts.join(", ");
}
function list(xs: string[]): string {
  return xs.length < 2 ? (xs[0] ?? "") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`;
}

/** A sale in a line: "4.40 SCU for 26,000 aUEC at Area18 · run of Sun 20 Dec". */
export const saleLine = (s: Sale) =>
  [`${scu(s.amount)} SCU ${s.why === "handed in" ? "handed in " : ""}for ${s.price.toLocaleString()} aUEC${s.place ? ` at ${s.place}` : ""}`, runsLabel(s.runs)].filter(Boolean).join(" · ");

/** A typed amount of SCU or aUEC: "4.4", "26,000", "26 000". Null for nothing typed, NaN when
 * it isn't one. "1,5" isn't: it could be 1.5 or 15. */
export function parseAmount(s: string): number | null {
  const t = s.trim();
  if (!t) return null;
  if (!/^(\d+|\d{1,3}([, ]\d{3})+)(\.\d+)?$|^\.\d+$/.test(t)) return NaN;
  return Number(t.replace(/[, ]/g, ""));
}

/** What a run has made so far: what sold, and an estimate of the rest, less what it cost. */
export function made(t: MTotals): number {
  return t.money ? t.money.sold + t.money.left - t.money.costs : t.value;
}

/** What several runs mined and have made, a loss too; `left`: part of it is an estimate.
 * `made` null: nothing to say of it (nothing rated, sold or paid). */
export function madeInAll(runs: MTotals[]): { ore: number; made: number | null; left: boolean } {
  const known = runs.filter((t) => madeLabel({ ...t, money: t.money && { ...t.money, left_unrated: 0 }, unrated: 0 }));
  return {
    ore: runs.reduce((x, t) => x + t.ore, 0),
    made: known.length ? known.reduce((x, t) => x + made(t), 0) : null,
    left: known.some((t) => (t.money ? t.money.left : t.value) > 0),
  };
}

/** The same in words, `active` ms in the game giving an hourly rate: "≈ 84k aUEC (36k/h)",
 * "≈ 82k aUEC (36k/h): 60k sold, ≈ 24k not sold yet, less 1.9k costs"; "" with nothing to say. */
export function madeLabel(t: MTotals, active = 0): string {
  const m = t.money ?? { sold: 0, costs: 0, left: t.value, left_unrated: t.unrated };
  const total = made(t);
  const out: string[] = [];
  if (m.sold || m.costs || m.left > 0) {
    const hour = active >= 600000 ? ` (${auec((total * 3600000) / active)}/h)` : "";
    const parts = m.sold || m.costs ? [m.sold ? `${auec(m.sold)} sold` : "", m.left > 0 ? `≈ ${auec(m.left)} not sold yet` : "", m.costs ? `less ${auec(m.costs)} costs` : ""].filter(Boolean) : [];
    out.push(`${m.left > 0 ? "≈ " : ""}${auec(total)} aUEC${hour}${parts.length ? `: ${parts.join(", ")}` : ""}`);
  }
  if (m.left_unrated >= 0.005) out.push(`${scu(m.left_unrated)} SCU unrated`);
  return out.join(", ");
}
