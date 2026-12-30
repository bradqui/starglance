// The question after a sale (spec decisions 410.1 and 410.3). The game's log says you asked to sell a
// material, and never that it went through: the Ledger asks about any commodity, and Refinery about
// refined ones too (484.2). Of an item it says it was sold, but not which of yours it was, so the Ledger asks too.
import { whereSaid, isFitted, type Thing } from "./cargo";
import { t } from "./lang/lang.svelte";
import { parseAmount } from "./sales";
import { scuText, slack } from "./scu";
import { parseScu } from "./shopping.svelte";
import type { ToolId } from "./tools.svelte";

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

/** What the Ledger asks about: its own, and Refinery's, which asks there as well (decision 484.2). The
 * tool that runs it takes the answer, so a sale is recorded once. The last first. */
export function everySale(ledger: SaleSeen[], refinery: SaleSeen[]): { seen: SaleSeen[]; asker: (id: string) => ToolId } {
  const metal = new Set(refinery.map((s) => s.id));
  return { seen: [...ledger, ...refinery].sort((a, b) => b.t - a.t), asker: (id) => (metal.has(id) ? "refinery" : "cargo") };
}

/** Raw ore was sold, by the game's log, which doesn't say what, how much or for what (decision 446.1). */
export interface OreSeen {
  id: string;
  t: number;
  place: string | null;
  /** The ships in Quarry that have ore from before it, the likeliest first. */
  ships: string[];
}

/** An item's sale that was recorded without asking, and not seen yet. */
export interface SoldAlone {
  id: string;
  name: string;
  /** Beside "An item", the app's name for one whose name isn't known (`madeName`). */
  name_told?: unknown;
  t: number;
  place: string | null;
  got: number;
  n: number;
}

/** What's typed for some of it: how much and for what, or why that can't be, in the language on
 * show (so ask while drawing). */
export function some(s: SaleSeen, amount: string, got: string): { amount: number; price: number } | string {
  const n = s.n ? Number(amount) : parseScu(amount);
  if (s.n && !(Number.isInteger(n) && n >= 1 && n <= s.n)) return t("sell.after.bad.count", { n: String(s.n) });
  if (!(n <= s.have + slack(s.have))) return t("sell.after.bad.scu", { amount: scuText(s.have) });
  const price = got.trim() ? parseAmount(got) : 0;
  return price == null || Number.isNaN(price) ? t("sell.after.bad.price") : { amount: n, price: Math.round(price) };
}

/** Where the ones it can have been are, each place once: `id` stands for all that's there. A
 * place is one by what it's in, else by where it is, and by whether it's fitted or on a list,
 * never by the words for it; the label is in the language on show (so ask while drawing). */
export function spots(s: SaleSeen, by: Map<string, Thing>): { id: string; label: string }[] {
  const out = new Map<string, { id: string; label: string }>();
  for (const id of s.lots ?? []) {
    const thing = by.get(id);
    if (!thing) continue;
    const fitted = isFitted(thing);
    const counted = !!thing.counted;
    const at = JSON.stringify([thing.in ?? null, thing.in ? null : thing.place, fitted, counted]);
    if (!out.has(at)) out.set(at, { id, label: t("sell.after.spot", { where: whereSaid(thing, by), fitted: fitted ? "yes" : "no", counted: counted ? "yes" : "no" }) });
  }
  return [...out.values()];
}

/** Why it's asked about while sales are recorded by themselves; "" when nobody can say. */
export function whyAsked(s: SaleSeen, by: Map<string, Thing>): string {
  const lots = (s.lots ?? []).flatMap((id) => by.get(id) ?? []);
  if (lots.some(isFitted)) return t("sell.after.why.fitted");
  if (lots.some((lot) => lot.counted)) return t("sell.after.why.counted");
  return spots(s, by).length > 1 ? t("sell.after.why.places") : "";
}
