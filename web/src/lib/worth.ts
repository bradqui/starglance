// What you have and where to sell it (spec decision 535.1). The agent matches the Ledger with the
// price lists on the PC; nothing about what you have goes anywhere else.
import type { Offer } from "./finder.svelte";
import { toolCall } from "./tools.svelte";
import type { Sentence } from "./told";

/** One thing you have, wherever it is, and how much of it. */
export interface Owned {
  key: string;
  /** The Market's id for it; null: it isn't there. */
  id: string | null;
  name: string;
  section: string;
  category: string;
  twin?: boolean;
  /** "SCU", or "count": its price is for one. */
  unit: string;
  n: number;
  /** Where you have some, in the agent's words, and the same as codes. */
  at: string[];
  at_told?: Sentence[][];
  /** The most anybody pays; null: no sell price is listed. */
  top: Offer | null;
}
export interface Outlet {
  place: string;
  system: string;
  ring: number | null;
  total: number;
  /** What it pays for each, by `Owned.key`. */
  pays: Record<string, Offer>;
}
export interface Worth {
  rows: Owned[];
  /** They're in the system you're in. */
  near: boolean;
  /** What pays the most for it all first. */
  places: Outlet[];
}
export const askWorth = () => toolCall<Worth>("cargo", { action: "worth" });

/** A place in a list of them. */
export const outletKey = (p: Outlet): string => `${p.system}/${p.place}`;
/** What you have by what becomes of it at one place: sold there, the most first; only elsewhere;
 * and with no price anywhere. `q`: only those with this in their names. */
export function sortedAt(w: Worth, place: Outlet | null, q = ""): { here: { row: Owned; offer: Offer; sum: number }[]; elsewhere: Owned[]; unlisted: Owned[] } {
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  const rows = w.rows.filter((r) => words.every((x) => r.name.toLowerCase().includes(x)));
  const here = rows.flatMap((row) => {
    const offer = place?.pays[row.key];
    return offer ? [{ row, offer, sum: Math.round(offer.price * row.n) }] : [];
  });
  here.sort((a, b) => b.sum - a.sum);
  const rest = rows.filter((r) => !place?.pays[r.key]);
  return { here, elsewhere: rest.filter((r) => r.top), unlisted: rest.filter((r) => !r.top) };
}
