// Selling material, the same in every tool that has some (decisions 327.1 and 327.2): what was
// sold and which runs it came from, and what a run has really made so far. The agent's part is
// toolsales.py.

import { listed, t, when, whole } from "./lang/lang.svelte";
import { auec, scu, type MTotals } from "./mining";
import { parseAmount } from "./typed";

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
  /** An ore Capture Cargo couldn't name, and the name as it read it (`toolwords.ts`). */
  unknown?: boolean;
  read?: string;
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
  const day = (at: number) => when(at, { weekday: "short", day: "numeric", month: "short" });
  const days = [...new Set(runs.filter((r) => r.started != null).map((r) => day(r.started as number)))];
  const had = runs.some((r) => !r.id);
  if (!days.length) return had ? t("sell.runs.had") : "";
  return t(had ? "sell.runs.of_and_had" : "sell.runs.of", { n: days.length, days: listed(days) });
}

/** A sale in a line: "4.40 SCU for 26,000 aUEC at Area18 · run of Sun 20 Dec". One said in the Ledger
 * can be without a price, and then it's only how much. */
export const saleLine = (s: Sale) =>
  [
    !s.price && !s.place ? t("ledger.amount.scu", { n: scu(s.amount) }) : t(s.why === "handed in" ? "sell.line.handed" : "sell.line.sold", { amount: scu(s.amount), price: whole(s.price), placed: s.place ? "yes" : "no", place: s.place ?? "" }),
    runsLabel(s.runs),
  ]
    .filter(Boolean)
    .join(" · ");

// A typed amount of SCU or aUEC is read in one place, for every tool's fields: lib/typed.ts.
export { parseAmount };

/** What a run has made so far: what sold, and an estimate of the rest, less what it cost. */
export function made(run: MTotals): number {
  return run.money ? run.money.sold + run.money.left - run.money.costs : run.value;
}

/** Whether there's anything to say of what a run made: something rated, sold or paid. */
function known(run: MTotals): boolean {
  const m = run.money ?? { sold: 0, costs: 0, left: run.value };
  return !!(m.sold || m.costs || m.left > 0);
}

/** What several runs mined and have made, a loss too; `left`: part of it is an estimate.
 * `made` null: nothing to say of it (nothing rated, sold or paid). */
export function madeInAll(runs: MTotals[]): { ore: number; made: number | null; left: boolean } {
  const some = runs.filter(known);
  return {
    ore: runs.reduce((x, run) => x + run.ore, 0),
    made: some.length ? some.reduce((x, run) => x + made(run), 0) : null,
    left: some.some((run) => (run.money ? run.money.left : run.value) > 0),
  };
}

/** The same in words, `active` ms in the game giving an hourly rate: "≈ 84k aUEC (36k/h)",
 * "≈ 82k aUEC (36k/h): 60k sold, ≈ 24k not sold yet, less 1.9k costs"; "" with nothing to say.
 * In the language on show, so it's called where it's drawn. */
export function madeLabel(run: MTotals, active = 0): string {
  const m = run.money ?? { sold: 0, costs: 0, left: run.value, left_unrated: run.unrated };
  const total = made(run);
  const out: string[] = [];
  if (m.sold || m.costs || m.left > 0) {
    const estimate = m.left > 0 ? "yes" : "no";
    const all =
      active >= 600000
        ? t("sell.made.total_hourly", { estimate, total: auec(total), rate: auec((total * 3600000) / active) })
        : t("sell.made.total", { estimate, total: auec(total) });
    const parts =
      m.sold || m.costs
        ? [m.sold ? t("sell.made.sold", { amount: auec(m.sold) }) : "", m.left > 0 ? t("sell.made.left", { amount: auec(m.left) }) : "", m.costs ? t("sell.made.costs", { amount: auec(m.costs) }) : ""].filter(Boolean)
        : [];
    out.push(parts.length ? t("sell.made.of", { total: all, parts: parts.join(", ") }) : all);
  }
  if (m.left_unrated >= 0.005) out.push(t("sell.made.unrated", { amount: scu(m.left_unrated) }));
  return out.join(", ");
}

/** What one price covers, shared by how much there was of each, in whole aUEC that add up to it:
 * the console pays for an ore, not for each quality of it (decision 446.1). */
export function shared(price: number, amounts: number[]): number[] {
  const total = amounts.reduce((a, x) => a + x, 0);
  let seen = 0;
  let given = 0;
  return amounts.map((x) => {
    seen += x;
    const upto = total ? Math.round((price * seen) / total) : 0;
    const part = upto - given;
    given = upto;
    return part;
  });
}
