// The reputation you gained with each faction, in the Ledger (spec decisions 401.1 to 401.3).
import { toolCall } from "./tools.svelte";

/** A faction's kind of work, which has ranks of its own. */
export interface Track {
  id: string;
  by: string;
  work: string;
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
  /** What the contracts you did gave, without those shared with you. */
  gained: number;
  n: number;
  shared: number;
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

export const askFactions = () => toolCall<{ all: Track[]; reads: boolean }>("cargo", { action: "factions" });

/** The ones with every word of a search in the faction or its work. */
export function findTracks<T extends Track>(all: T[], q: string): T[] {
  const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  return words.length ? all.filter((x) => words.every((w) => `${x.by} ${x.work}`.toLowerCase().includes(w))) : all;
}

export const count = (n: number) => n.toLocaleString("en-US");
/** "+150", "−40", "0". */
export const signed = (n: number) => (n > 0 ? `+${count(n)}` : n < 0 ? `−${count(-n)}` : "0");
/** What one contract came to: "+150", "+150, shared", "Failed", "Failed, −40". */
export function cameTo(x: Over): string {
  if (x.how === "complete") return x.shared ? `${signed(x.rep)}, shared` : signed(x.rep);
  const how = x.how === "failed" ? "Failed" : "Abandoned";
  return x.rep ? `${how}, ${signed(x.rep)}` : how;
}
export const contracts = (n: number) => `${count(n)} contract${n === 1 ? "" : "s"}`;
