// Moving several of the Ledger's things at once (spec decision 500.1): what can be picked, and what
// a box for all of a ship or a place picks. Both choices are the two functions at the top.
import { aboard, around, byWhat, isFitted, runs, title, wheres, type CargoState, type Same, type Thing } from "./cargo";
import { t } from "./lang/lang.svelte";
import { toolName } from "./tools.svelte";

/** A box for all of them leaves these out: they're picked one by one. A ship isn't what's in it, and
 * nobody strips a ship of its parts by accident. */
export const apart = (x: Thing): boolean => x.kind === "ship" || isFitted(x) || x.how === "attached";

/** Why it can't be picked, "" when it can: the reasons there are for moving it by itself. */
export function stuck(x: Thing, by: Map<string, Thing>): string {
  if (!x.free) {
    const tool = runs(x) ?? x.also.tools.find((id) => !["shopping", "spacedock", "cargo"].includes(id)) ?? "mining";
    return t("ledger.detail.runs", { tool: toolName(tool) });
  }
  const pod = ["ore", "refined"].includes(x.kind) && x.in ? by.get(x.in) : undefined;
  return pod?.kind === "bag" ? t("ledger.many.stuck.pod", { pod: title(pod) }) : "";
}

const can = (xs: Thing[], by: Map<string, Thing>) => xs.filter((x) => !stuck(x, by));
/** What a row's box picks: each of its parts that can be moved. */
export const ofRow = (row: Same, by: Map<string, Thing>): string[] => can(row.parts, by).map((x) => x.id);
/** What a box for all of these rows picks. */
export const ofAll = (rows: Same[], by: Map<string, Thing>): string[] =>
  can(rows.flatMap((r) => r.parts), by)
    .filter((x) => !apart(x))
    .map((x) => x.id);

/** How a box for these stands. */
export function ticked(ids: string[], picked: ReadonlySet<string>): "all" | "some" | "" {
  const n = ids.filter((id) => picked.has(id)).length;
  return !n ? "" : n === ids.length ? "all" : "some";
}
export function tick(picked: ReadonlySet<string>, ids: string[], on: boolean): Set<string> {
  const out = new Set(picked);
  for (const id of ids) {
    if (on) out.add(id);
    else out.delete(id);
  }
  return out;
}

/** The picked ones as the page's rows are by where they are, which is how the answer counts them. */
export const rowsOf = (s: CargoState, picked: ReadonlySet<string>): Same[] => wheres({ ...s, things: s.things.filter((x) => picked.has(x.id) || x.kind === "ship") }, "").flatMap((w) => [...(w.ship && picked.has(w.ship.id) ? byWhat([w.ship]) : []), ...byWhat(w.things.filter((x) => picked.has(x.id) && x.kind !== "ship"))]);

/** What's in the ships and pods that go and wasn't picked: it goes along or stays, as the player
 * says. What's in one that goes in another goes along with it. */
export function unpicked(all: Thing[], picked: ReadonlySet<string>, into: string | null): Thing[] {
  const by = new Map(all.map((x) => [x.id, x]));
  const goes = (x: Thing) => picked.has(x.id) && x.id !== into;
  return all.filter((x) => goes(x) && ["ship", "bag"].includes(x.kind) && !around(x, by).some(goes)).flatMap((x) => aboard(x, all).filter((y) => !picked.has(y.id)));
}
