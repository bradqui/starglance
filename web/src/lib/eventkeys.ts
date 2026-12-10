// Keys for lists of events (issue #204). Nothing makes an event unique: two of a member's
// events can share a time and kind, and the hub passes on whatever arrives, the same event
// twice included. A keyed list that meets two equal keys throws and the page stops
// updating, so every key a list is given here is unique: a repeat gets "#2", "#3"...

/** Each event with a key no other in the list has, in the list's order. */
export function keyedEvents<T extends { t: number; kind: string; member?: string }>(
  list: readonly T[],
): { e: T; key: string }[] {
  const seen = new Map<string, number>();
  return list.map((e) => {
    const base = `${e.member ?? ""}-${e.t}-${e.kind}`;
    const n = (seen.get(base) ?? 0) + 1;
    seen.set(base, n);
    return { e, key: n === 1 ? base : `${base}#${n}` };
  });
}
