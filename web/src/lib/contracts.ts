// The fleet's contracts done this session (spec decision 83). A contract shared in a group
// is completed by each of them, so it counts once: the most times anyone completed it, where
// any of them says it was shared (whoever shared it doesn't). Other contracts count for
// each player. A player whose agent doesn't name its contracts counts as before.
import type { Session } from "./types";

export function fleetContracts(sessions: Session[]): number {
  let total = 0;
  const shared = new Set<string>();
  const counts: Map<string, number>[] = [];
  for (const s of sessions) {
    const done = s.done ?? [];
    total += Math.max(0, s.contracts - done.length);
    const mine = new Map<string, number>();
    for (const c of done) {
      const key = (c.title ?? "").toLowerCase();
      if (!key) {
        total += 1;
        continue;
      }
      if (c.shared) shared.add(key);
      mine.set(key, (mine.get(key) ?? 0) + 1);
    }
    counts.push(mine);
  }
  const most = new Map<string, number>();
  for (const mine of counts) {
    for (const [key, n] of mine) {
      if (shared.has(key)) most.set(key, Math.max(most.get(key) ?? 0, n));
      else total += n;
    }
  }
  for (const n of most.values()) total += n;
  return total;
}
