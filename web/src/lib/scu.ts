// Amounts in SCU, for every tool (decision 465.1).
//
// The game counts what's under 1 SCU in thousandths (0.004 is possible), and the records keep
// three places. So under 1 SCU an amount is shown with all of them, and without zeros at its
// end: 0.004, 0.5. From 1 SCU up it has two places, as it always had, or one in a gauge: nobody
// reads thousandths of a full hold. The agent writes its own sentences the same way
// (`Scu` in agent/starglance/errors.py).
import { fixed } from "./lang/lang.svelte";

/** The least there can be of something: under it there's none. */
export const LEAST = 0.0005;

/** To the places the records keep: what a field starts from, and what's sent. */
export const exact = (n: number): number => Math.round(n * 1000) / 1000 || 0;

/** An amount as the language on show writes it, so call it while drawing: "0.004", "0.5",
 * "12.50". `places`: how many from 1 SCU up. */
export function scuText(n: number, places = 2): string {
  const x = exact(n);
  if (Math.abs(x) >= 1) return fixed(x, places);
  return fixed(x, String(x).split(".")[1]?.length ?? 0);
}

/** How far over what's there a typed amount can be and still mean all of it: what's shown has
 * two places from 1 SCU up. (The agent's rule: `toolledger.slack`.) */
export const slack = (have: number): number => (have >= 1 ? 0.006 : LEAST);
