// The Tools panel (spec decision 524.1): what you're doing with a tool right now, in the cockpit. For
// now that's Quarry, while a mining session runs. It has one place in the ready-made layouts,
// whatever is on, so what comes next (another activity's session, a shopping list) is one more id in
// `onNow`, and no layout changes.

import { activeMs, type ToolsState } from "./tools.svelte";
import { inertShare, shipLines, type MBag, type MiningState, type MLine, type MShip, type MTotals } from "./mining";

/** What the panel can show, each by its tool's id. */
export type NowId = "mining";

/** What's on right now, the one to show first. `tools` undefined: not this page's to show (somebody
 * else's cockpit); null: no records. */
export function onNow(tools: ToolsState | null | undefined): NowId[] {
  return miningNow(tools) ? ["mining"] : [];
}

/** From this full on, it says so. */
export const NEARLY = 0.95;
/** Less mining than this since the last update is nothing to say. */
const DUE_MS = 60_000;

export interface MiningNow {
  state: MiningState;
  /** The ship you mine in; null: you have none in Quarry. */
  ship: MShip | null;
  bags: MBag[];
  lines: MLine[];
  /** SCU in it and, where its pods are known, what they hold. */
  have: number;
  capacity: number | null;
  nearly: boolean;
  inert: number;
  /** Mining since the last update (ms), once it's worth saying. */
  due: number | null;
  session: MTotals | null;
  /** The game closed while the session ran. */
  closed: boolean;
}

/** The running mining session, and the ship it's about. Null: none runs, or Quarry can't be shown. */
export function miningNow(tools: ToolsState | null | undefined): MiningNow | null {
  const state = tools?.parts.mining?.state as MiningState | undefined;
  if (!tools || !state || tools.running?.activity !== "mining") return null;
  const ship = minedIn(state, tools.running.ships.map((s) => s.value));
  const bags = ship ? state.bags.filter((b) => b.in === ship.id) : [];
  const lines = ship ? shipLines(state, ship) : [];
  const capacity = ship?.capacity || null;
  return {
    state,
    ship,
    bags,
    lines,
    have: ship?.fill ?? 0,
    capacity,
    nearly: !!ship && !!capacity && ship.fill >= NEARLY * capacity,
    inert: inertShare(lines),
    due: ship && ship.mined_since_ms >= DUE_MS ? ship.mined_since_ms : null,
    session: state.session,
    closed: tools.end_offer,
  };
}

/** The mining ship you're in, else the one this session was in last (`flown`: the game's names, the
 * last one last), else the one updated last. */
export function minedIn(m: MiningState, flown: string[]): MShip | null {
  const mine = m.ships.filter((s) => s.role === "mining");
  const at = (s: MShip) => flown.map((x) => x.toLowerCase()).lastIndexOf(s.type.toLowerCase());
  return mine.sort((a, b) => Number(b.aboard) - Number(a.aboard) || at(b) - at(a) || (b.updated ?? 0) - (a.updated ?? 0))[0] ?? null;
}

/** How long the session has been going, in the game (ms). */
export const playing = (tools: ToolsState, now: number): number => (tools.running ? activeMs(tools.running, now) : 0);

/** Update contents over the cockpit: which ship, and whether to capture as it opens. It's the page's
 * and not the panel's, so a layout that changes by itself never takes what's typed with it. `typed`:
 * there's something in it that isn't saved. `leave`: where the player is going, while it asks. */
export const contents = $state<{ open: { ship: string; capture: boolean } | null; typed: boolean; leave: (() => void) | null }>({ open: null, typed: false, leave: null });
export function closeContents(): void {
  contents.open = contents.leave = null;
  contents.typed = false;
}
/** Leave the cockpit for another view: Update contents goes with it, for Quarry has an editor of its
 * own in Tools (decision 53C.1). With something typed it asks first, as leaving Tools does (382.2). */
export function leaveCockpit(go: () => void): void {
  if (contents.open && contents.typed) {
    contents.leave = go;
    return;
  }
  closeContents();
  go();
}
/** The answer was to go. */
export function leaveAnyway(): void {
  const go = contents.leave;
  closeContents();
  go?.();
}

/** Where another view is, in the address. */
const VIEWS = ["#tools", "#fleet", "#ops", "#hangar", "#actions", "#more"];
/** The address changed, by a link in a panel or by going back: what the page goes by from now on.
 * While it asks, the address is put back, and the page stays. */
export function arrive(from: string, show: (hash: string) => void): void {
  const to = location.hash;
  if (!VIEWS.includes(to)) return show(to);
  const put = (hash: string) => history.replaceState(null, "", location.pathname + location.search + hash);
  leaveCockpit(() => {
    if (location.hash !== to) put(to);
    show(to);
  });
  if (contents.leave) put(from);
}
