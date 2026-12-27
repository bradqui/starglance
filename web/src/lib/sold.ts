// The question after a sale (spec decision 410.1): the game's log says you asked to sell something
// you have, and only you can say whether you did, how much and for what. The Ledger asks about a
// commodity, Refinery about refined material.
import { parseAmount } from "./sales";
import { parseScu } from "./shopping.svelte";

export interface SaleSeen {
  id: string;
  /** The game's id for the material. */
  item: string;
  name: string;
  t: number;
  place: string | null;
  /** aUEC, probably for all that was sold. */
  got: number;
  /** SCU of it you have, from before the sale. */
  have: number;
}

/** What's typed for some of it: how much and for what, or why that can't be. */
export function some(s: SaleSeen, amount: string, got: string): { amount: number; price: number } | string {
  const n = parseScu(amount);
  if (!(n <= s.have + 0.0005)) return `You have ${s.have.toFixed(2)} SCU of it.`;
  const price = got.trim() ? parseAmount(got) : 0;
  return price == null || Number.isNaN(price) ? "What you got is a number, 9100." : { amount: n, price: Math.round(price) };
}
