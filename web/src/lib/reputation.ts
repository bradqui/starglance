// The reputation you gained with each faction, in the Ledger (spec decisions 401.1 to 402.2).
import { toolCall } from "./tools.svelte";

/** A faction's kind of work, which has ranks of its own. */
export interface Track {
  id: string;
  by: string;
  work: string;
}
export interface Rank {
  name: string;
  /** The reputation it starts at. */
  min: number;
}
/** With its ranks, the lowest first. */
export interface Faction extends Track {
  ranks: Rank[];
}
/** Your rank or reputation as you said it, and what you gained since (402.1, 402.2). */
export interface Standing {
  rank: number;
  t: number;
  gained: number;
  n: number;
  /** About the reputation you have; null when only a rank below 0 was said. */
  now: number | null;
  /** You said the reputation itself, not only the rank. */
  typed: boolean;
  /** And nothing came since, so what's left isn't an estimate. */
  exact: boolean;
  /** About how much there is to the next; null when that can't be said. */
  left: number | null;
  /** What you gained since is enough for this one. */
  should: number | null;
}
/** A contract that's over, for one of them. */
export interface Over {
  id: string;
  title: string;
  t: number;
  how: "complete" | "failed" | "abandoned";
  rep: number;
  shared: boolean;
}
export interface Gained extends Track {
  ranks?: Rank[];
  standing?: Standing | null;
  /** What the contracts you did gave, without those shared with you. */
  gained: number;
  n: number;
  shared: number;
  /** The last one, or when you said your rank. */
  t: number;
  /** The last ones, the last first. */
  contracts: Over[];
}
/** A title that's for any of `which`, or for none the files have. */
export interface Untold {
  title: string;
  n: number;
  t: number;
  rep: number | null;
  which: Track[];
}
export interface ReputationState {
  /** The game's files were read, so they say who a contract is for. */
  read: boolean;
  /** Contracts that are kept and can't be told before they are. */
  waiting: number;
  tracks: Gained[];
  unsure: Untold[];
}

export const askFactions = () => toolCall<{ all: Faction[]; reads: boolean }>("cargo", { action: "factions" });

/** The titles that wait for an answer, of which a search leaves these. */
export function findUntold(all: Untold[], q: string): Untold[] {
  const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  return words.length ? all.filter((u) => words.every((w) => u.title.toLowerCase().includes(w))) : all;
}
/** The ones with every word of a search in the faction or its work. */
export function findTracks<T extends Track>(all: T[], q: string): T[] {
  const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  return words.length ? all.filter((x) => words.every((w) => `${x.by} ${x.work}`.toLowerCase().includes(w))) : all;
}

export const count = (n: number) => n.toLocaleString("en-US").replace("-", "−");
/** "+150", "−40", "0". */
export const signed = (n: number) => (n > 0 ? `+${count(n)}` : n < 0 ? `−${count(-n)}` : "0");
/** What one contract came to: "+150", "+150, shared", "Failed", "Failed, −40". */
export function cameTo(x: Over): string {
  if (x.how === "complete") return x.shared ? `${signed(x.rep)}, shared` : signed(x.rep);
  const how = x.how === "failed" ? "Failed" : "Abandoned";
  return x.rep ? `${how}, ${signed(x.rep)}` : how;
}
/** How much is left, "~350", or "350" when you typed where you are and nothing came since. */
const left = (n: number, at: Standing) => `${at.exact ? "" : "~"}${count(n)}`;
/** "~350 to Trusted", "Should be Trusted by now", "The highest rank"; "" when there's nothing to say. */
export function toNext(ranks: Rank[], at: Standing): string {
  if (at.should !== null) return `Should be ${ranks[at.should].name} by now`;
  if (at.rank === ranks.length - 1) return "The highest rank";
  return at.left === null ? "" : `${left(at.left, at)} to ${ranks[at.rank + 1].name}`;
}
/** How much of the way to the next rank is done, from 0 to 1; null when that can't be said. */
export function way(ranks: Rank[], at: Standing): number | null {
  if (at.left === null) return null;
  const whole = ranks[at.rank + 1].min - ranks[at.rank].min;
  return whole > 0 ? Math.min(1, Math.max(0, 1 - at.left / whole)) : 1;
}
/** What's left to each rank ahead of yours, "~1,350 to go"; "" for the others, for one you should
 * have by now, and when that can't be said. */
export function toGo(ranks: Rank[], at: Standing | null | undefined): string[] {
  return ranks.map((r, i) => (at && at.now !== null && i > at.rank && r.min > at.now ? `${left(r.min - at.now, at)} to go` : ""));
}
/** What a reputation was typed as: "1,360", "1 360", "-300". Null: nothing typed; NaN: not one. */
export function parseRep(s: string): number | null {
  const v = s.trim().replace("−", "-");
  if (!v) return null;
  return /^-?(\d+|\d{1,3}([,. ]\d{3})+)$/.test(v) ? Number(v.replace(/[,. ]/g, "")) : NaN;
}
/** One you have nothing of yet, to say your rank on. */
export const nothing = (f: Faction): Gained => ({ ...f, standing: null, gained: 0, n: 0, shared: 0, t: 0, contracts: [] });

export const contracts = (n: number) => `${count(n)} contract${n === 1 ? "" : "s"}`;
