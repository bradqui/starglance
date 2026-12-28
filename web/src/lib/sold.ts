// The question after a sale (spec decisions 410.1 and 410.3). The game's log says you asked to sell a
// material, and never that it went through: the Ledger asks about a commodity, Refinery about refined
// material. Of an item it says it was sold, but not which of yours it was, so the Ledger asks too.
import { whereSaid, isFitted, type Thing } from "./cargo";
import { parseAmount } from "./sales";
import { parseScu } from "./shopping.svelte";

export interface SaleSeen {
  id: string;
  /** The game's id for it. */
  item: string;
  name: string;
  t: number;
  place: string | null;
  /** aUEC: of a material, probably for all that was sold. */
  got: number;
  /** How much of it you have, from before the sale: SCU, or how many. */
  have: number;
  /** Items only: how many of yours the log says were sold. */
  n?: number;
  /** Items only: which of your things it can have been, the likeliest first. */
  lots?: string[];
}

/** An item's sale that was recorded without asking, and not seen yet. */
export interface SoldAlone {
  id: string;
  name: string;
  t: number;
  place: string | null;
  got: number;
  n: number;
}

/** What's typed for some of it: how much and for what, or why that can't be. */
export function some(s: SaleSeen, amount: string, got: string): { amount: number; price: number } | string {
  const n = s.n ? Number(amount) : parseScu(amount);
  if (s.n && !(Number.isInteger(n) && n >= 1 && n <= s.n)) return `A whole number, up to ${s.n}.`;
  if (!(n <= s.have + 0.0005)) return `You have ${s.have.toFixed(2)} SCU of it.`;
  const price = got.trim() ? parseAmount(got) : 0;
  return price == null || Number.isNaN(price) ? "What you got is a number, 9100." : { amount: n, price: Math.round(price) };
}

/** Where the ones it can have been are, each place once: `id` stands for all that's there. */
export function spots(s: SaleSeen, by: Map<string, Thing>): { id: string; label: string }[] {
  const out = new Map<string, { id: string; label: string }>();
  for (const id of s.lots ?? []) {
    const t = by.get(id);
    if (!t) continue;
    const label = [whereSaid(t, by), isFitted(t) ? "fitted" : "", t.counted ? "on a list" : ""].filter(Boolean).join(", ");
    if (!out.has(label)) out.set(label, { id, label });
  }
  return [...out.values()];
}

/** Why it's asked about while sales are recorded by themselves; "" when nobody can say. */
export function whyAsked(s: SaleSeen, by: Map<string, Thing>): string {
  const lots = (s.lots ?? []).flatMap((id) => by.get(id) ?? []);
  if (lots.some(isFitted)) return "You're asked because one is fitted to a ship.";
  if (lots.some((t) => t.counted)) return "You're asked because a list counts on it.";
  return spots(s, by).length > 1 ? "You're asked because you have it in more than one place." : "";
}
