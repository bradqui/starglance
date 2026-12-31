// What's known of the refineries (`GET /api/refineries`), for every tool that shows the best one
// for your ore: Refinery and Quarry. Asked for while one of them is open, again when you get
// somewhere else or the lists are new, and never kept.

import { sayOf, type Said } from "./actions/said";
import type { KnownWorks } from "./bestrefinery";
import { ask, lists, openLists } from "./lists.svelte";
import type { ToolId } from "./tools.svelte";

export const works = $state<{
  known: KnownWorks | null;
  /** Why it isn't here, as what to say. */
  failed: Said | null;
  /** Where to count from, typed, while the game doesn't say where you are. */
  place: string;
  /** Counted up when you read some bonuses yourself: they're asked for again. */
  again: number;
}>({ known: null, failed: null, place: "", again: 0 });

/** For a page that shows it: called while it's drawn. */
export function followWorks(tool: ToolId, host: () => { socket: string; where: string }): void {
  // By value: the host is made anew on every clock tick.
  const socket = $derived(host().socket);
  const where = $derived(host().where);
  const at = $derived(lists.state?.refineries ?? null);
  $effect(() => {
    if (socket !== "open") return;
    openLists(tool).then(
      () => (works.failed = null),
      (e: unknown) => (works.failed = sayOf(e)),
    );
  });
  $effect(() => {
    void where;
    void works.again;
    const place = works.place.trim();
    if (!at) return void (works.known = null);
    if (socket !== "open") return;
    const stop = new AbortController();
    // (Typed: once it's typed.)
    const wait = setTimeout(
      () =>
        ask<KnownWorks>(`/api/refineries?${new URLSearchParams(place ? { place } : {})}`, { signal: stop.signal, cache: "no-store" }).then(
          (k) => ((works.known = k), (works.failed = null)),
          (e: Error) => e.name !== "AbortError" && (works.failed = sayOf(e)),
        ),
      place ? 300 : 0,
    );
    return () => (clearTimeout(wait), stop.abort());
  });
}
