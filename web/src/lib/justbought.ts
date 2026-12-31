// What the game's log says you bought, looted, or picked up, beside the list that wants it (decisions 407.2 and
// 495.1). They are the Ledger's (its `bought`); a list only shows its own.

/** How long after it came Mark obtained asks whether it's meant. */
export const JUST_MS = 10 * 60_000;

/** As much of one as a list needs of it. */
export interface Purchase {
  id: string;
  /** How it came: "bought", "looted", or "picked_up"; an older agent has only purchases, and says nothing. */
  how?: string;
  t: number;
  n: number;
  unit: string;
  place: string | null;
  /** What's still yours of it: ids in the Ledger. */
  entries: string[];
  counts: { need: string; n: number }[];
  wanted: { need: string; n: number }[];
}

/** The purchases, out of the Ledger's part of the live feed. */
export function purchases(part: unknown): Purchase[] {
  const s = (part as { bought?: { rows?: Purchase[]; waiting?: Purchase[] } } | undefined)?.bought;
  return [...(s?.rows ?? []), ...(s?.waiting ?? [])];
}

/** Those a line wants, and that are asked about before they count. */
export function offered(rows: Purchase[], need: string): Purchase[] {
  return rows.filter((p) => p.wanted.some((w) => w.need === need));
}

/** What came for a line a moment ago, counted or asked about: the newest of them, and how much it
 * all comes to. `by`: only what came that way, where what's picked up is loot. Null: nothing, so what's entered now is another. */
export function justBought(rows: Purchase[], need: string, now: number, by = ""): { last: Purchase; n: number; asks: boolean } | null {
  const way = (p: Purchase) => (p.how === "picked_up" ? "looted" : (p.how ?? "bought"));
  const fresh = rows.filter((p) => now - p.t < JUST_MS && (!by || way(p) === by) && [...p.counts, ...p.wanted].some((x) => x.need === need));
  if (!fresh.length) return null;
  const last = fresh.reduce((a, b) => (b.t > a.t ? b : a));
  const n = Math.round(fresh.reduce((sum, p) => sum + p.n, 0) * 1000) / 1000;
  return { last, n, asks: !last.counts.some((x) => x.need === need) };
}
