// Public lists (spec decisions 287.1, 287.2 and 287.4): what community sites publish for
// everyone, downloaded to the PC and searched there. UEX's shops and prices are the first.
// Every tool that shows a price shares them and their one switch. Nothing here contacts UEX.

import type { ToolId } from "./tools.svelte";

export interface ListsSection {
  name: string;
  n: number;
  categories: { name: string; n: number }[];
}

export interface ListsState {
  uex: {
    on: boolean;
    fetching: boolean;
    /** Why the last download failed ("UEX can't be reached"). */
    error: string | null;
    /** UEX takes no requests from this version: only a newer one can bring new prices. */
    refused: boolean;
    /** When the oldest of the price lists was downloaded. */
    fetched: number | null;
  };
  /** There are prices to search. */
  ready: boolean;
  /** How many things are known to be crafted (decision 360.2). */
  recipes: number;
  /** How many things are known to turn up as loot (decision 369.2). */
  loot: number;
  /** How many ships it's known of what goes inside them (decision 368.1). */
  ships: number;
  sections: ListsSection[];
  /** Days until an item's price is marked old. */
  old_days: number;
  /** The live version, as players say it ("5.0"), when it's known since when. */
  patch: string | null;
}

export const UEX_URL = "https://uexcorp.space";

/** The agent's state: asked for when a tool that needs it opens, then kept by the live feed. */
export const lists = $state<{ state: ListsState | null }>({ state: null });

export async function ask<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, init);
  if (!r.ok) {
    const { error } = await r.json().catch(() => ({}));
    throw new Error(error ?? `The agent said ${r.status}.`);
  }
  // Called off while the answer was still coming: that's an AbortError, not an empty answer.
  return (await r.json()) as T;
}

/** A tool is open: the lists' state, and the PC downloads what that tool needs and is out of date. */
export async function openLists(tool: ToolId): Promise<void> {
  lists.state = await ask<ListsState>(`/api/lists?for=${tool}`, { cache: "no-store" });
}

/** On or off: whom this PC contacts, so only the PC's own page may. */
export async function switchUex(on: boolean, tool: ToolId): Promise<void> {
  lists.state = await ask<ListsState>("/api/lists", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ uex: on, for: tool }),
  });
}
