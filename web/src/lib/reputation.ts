// The reputation you gained with each faction, in the Ledger (spec decisions 401.1 to 402.2).
import { fixed, t, whole } from "./lang/lang.svelte";
import type { Sentence } from "./told";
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
  /** It's an estimate from the bar in the game's Rep app, which can be this far off (498.1). */
  off?: number | null;
  /** You haven't said: it's as if these contracts were your first (525.1). */
  guess?: boolean;
  /** And nothing came since, so what's left isn't an estimate. */
  exact: boolean;
  /** About how much there is to the next; null when that can't be said. */
  left: number | null;
  /** What you gained since is enough for this one. */
  should: number | null;
  /** Only the rank was said, so it's counted from where that starts. */
  start?: boolean;
  /** Some of it is by an even split (529.1). */
  split?: boolean;
  /** What you'd have with all that the shared contracts gave whose split isn't said; null without
   * any. */
  most?: number | null;
  /** The rank that comes to, when it's past yours. */
  reach?: number | null;
}
/** A contract that's over, for one of them. */
export interface Over {
  id: string;
  title: string;
  t: number;
  how: "complete" | "failed" | "abandoned";
  /** What the game's files say it gives. */
  rep: number;
  shared: boolean;
  /** What of that is yours; null when it was shared with you and the split isn't said. */
  yours?: number | null;
  /** How many of you did it, as you said. */
  people?: number | null;
}
export interface Gained extends Track {
  ranks?: Rank[];
  standing?: Standing | null;
  /** What the contracts gave, without those shared with you whose split isn't said. */
  gained: number;
  n: number;
  /** What those gave in all, since you said where you stand. */
  shared: number;
  /** The last of those, with the ones that ended together with it: one answer is for all. */
  ask?: { ids: string[]; t: number };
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
  /** How many of you there were, as you said the last time. */
  people?: number | null;
}

/** Your rank as the game's Rep app has it (decision 479.1): a suggestion, never saved by itself. */
export interface RankRead {
  track: string;
  /** By its place among the ranks; null when it isn't clear which one is yours. */
  rank: number | null;
  /** About the reputation, by how full that rank's bar is, and how far off it can be. */
  estimate?: { rep: number; off: number } | null;
  notes: string[];
  notes_told?: Sentence[][];
  taken: number;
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

/** A reputation as the language writes it, its minus a real one: "1,360", "−300". */
export const count = (n: number) => whole(n).replace("-", "−");
/** "+150", "−40", "0". */
export const signed = (n: number) => (n > 0 ? `+${count(n)}` : n < 0 ? `−${count(-n)}` : "0");
/** How many of you did a contract: "" is null (not known, or only you), and NaN isn't a number of
 * people it can be split by. */
export function parsePeople(s: string): number | null {
  const v = s.trim();
  if (!v) return null;
  const n = /^\d+$/.test(v) ? Number(v) : NaN;
  return n >= 2 && n <= 100 ? n : NaN;
}
/** What one contract came to: "+150", "Up to +150, shared", "~+75, split by 2", "Failed",
 * "Failed, −40". */
export function cameTo(x: Over): string {
  if (x.how === "complete" && x.people && x.yours != null) return t("ledger.reputation.came.split", { rep: signed(x.yours), n: String(x.people) });
  if (x.how === "complete") return x.shared ? t("ledger.reputation.came.shared", { rep: signed(x.rep) }) : signed(x.rep);
  return x.rep ? t("ledger.reputation.came.over_rep", { how: x.how, rep: signed(x.rep) }) : t("ledger.reputation.came.over", { how: x.how });
}
/** What's left is "~350", or "350" when you typed where you are and nothing came since: the
 * message has the "~", so a language can say "about" its own way. */
const exact = (at: Standing) => (at.exact ? "yes" : "no");
/** "Regular or Trusted", "Regular to Chief": where shared contracts can have put you; "" when
 * that's no further than your rank. */
export function between(ranks: Rank[], at: Standing): string {
  const low = at.should ?? at.rank;
  return at.reach == null ? "" : t("ledger.reputation.shared.rank", { next: at.reach === low + 1 ? "yes" : "no", low: ranks[low].name, high: ranks[at.reach].name });
}
/** The rank a reputation comes to, by its place; -1 below the lowest. */
export const rankAt = (ranks: Rank[], rep: number): number => ranks.reduce((n, r, i) => (r.min <= rep ? i : n), -1);
/** "~350 to Trusted", "Estimated: Trusted", "Highest rank"; "" when there's nothing to say. */
export function toNext(ranks: Rank[], at: Standing): string {
  if (at.should !== null) return t("ledger.reputation.next.should", { rank: ranks[at.should].name });
  if (at.rank === ranks.length - 1) return t("ledger.reputation.next.highest");
  return at.left === null ? "" : t("ledger.reputation.next.to", { exact: exact(at), left: count(at.left), rank: ranks[at.rank + 1].name });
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
  return ranks.map((r, i) => (at && at.now !== null && i > at.rank && r.min > at.now ? t("ledger.reputation.ranks.to_go", { exact: exact(at), left: count(r.min - at.now) }) : ""));
}
/** What a reputation was typed as: "1,360", "1 360", "-300". Null: nothing typed; NaN: not one.
 * A language that writes 1,5 for one and a half has "." or a space between its thousands and
 * never ",", as every typed number does (lib/typed.ts); the space may be the one `count` writes. */
export function parseRep(s: string): number | null {
  const v = s.trim().replace("−", "-");
  if (!v) return null;
  const marks = fixed(0.5, 1).charAt(1) === "." ? /^-?(\d+|\d{1,3}([,.\s]\d{3})+)$/ : /^-?(\d+|\d{1,3}([.\s]\d{3})+)$/;
  return marks.test(v) ? Number(v.replace(/[,.\s]/g, "")) : NaN;
}
/** One you have nothing of yet, to say your rank on. */
export const nothing = (f: Faction): Gained => ({ ...f, standing: null, gained: 0, n: 0, shared: 0, t: 0, contracts: [] });

export const contracts = (n: number) => t("ledger.reputation.contracts", { n });
