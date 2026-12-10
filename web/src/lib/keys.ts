// Keys for keyed lists whose items nothing makes unique (issue #204). A keyed {#each}
// that meets two equal keys throws, and the page stops updating, so a list of things
// from the game, an agent or the hub, where repeats can happen, takes its keys from
// here: the first keeps its own key, a repeat gets "#2", "#3"...

/** Each item with a key no other in the list has, in the list's order. */
export function keyed<T>(list: readonly T[], keyOf: (x: T) => string): { e: T; key: string }[] {
  const seen = new Map<string, number>();
  return list.map((e) => {
    const base = keyOf(e);
    const n = (seen.get(base) ?? 0) + 1;
    seen.set(base, n);
    return { e, key: n === 1 ? base : `${base}#${n}` };
  });
}

/** Events: two of a member's can share a time and kind, and the hub passes on
 *  whatever arrives, the same event twice included. */
export function keyedEvents<T extends { t: number; kind: string; member?: string }>(
  list: readonly T[],
): { e: T; key: string }[] {
  return keyed(list, (e) => `${e.member ?? ""}-${e.t}-${e.kind}`);
}
