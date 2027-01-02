import type { FleetConnection } from "./fleet.svelte";
import { showing, type PanelId } from "./panels";
import type { Prefs } from "./prefs.svelte";
import type { ShowId } from "./toolpanel.svelte";
import type { ToolsState } from "./tools.svelte";
import type { Trends } from "./trends.svelte";
import type { Ship, Snapshot, TelemetryEvent } from "./types";

/** Everything a panel may draw from. */
export interface PanelCtx {
  snap: Snapshot;
  ship: Ship | null;
  events: TelemetryEvent[];
  trends: Trends;
  prefs: Prefs;
  /** Wall clock, ticking once a second (for "12s ago"). */
  now: number;
  /** Whose data this is, when it isn't yours (the fleet page): labels say their name. */
  who?: string;
  /** Your cockpit view, linked to a fleet: the fleet, relayed by the agent (Wingmates). */
  wing?: FleetConnection | null;
  /** Your own cockpit: your tool records, for the Tools panel (null: none). Absent from any other
   * view, which has none to show. */
  tools?: ToolsState | null;
  /** On a member's page: the categories they share, so what they don't says so. */
  shares?: string[];
  /** The panels on screen in a fixed layout (Center stage, Context deck); the dashboard
   * sets it. In Grid, `prefs.full` says. */
  shown?: ReadonlySet<PanelId>;
  /** A fixed layout: the panel's box has a set height, so instruments fill it. */
  fill?: boolean;
  /** What the Tools panel shows, where more than one thing is on (lib/toolpanel, `shownIn`). */
  show?: ShowId;
  /** In a layout the player made, where a panel can be any size (components/custom/Placed). */
  own?: boolean;
}

/** Is this panel on screen? Panels take over a job when its own panel isn't: Flight draws
 * the compass and the history, Activity shows the contract. */
export function onScreen(ctx: PanelCtx, id: PanelId): boolean {
  return ctx.shown ? ctx.shown.has(id) : showing(ctx.prefs, id);
}

/** The same, for panels that only render in a ship. */
export type ShipCtx = PanelCtx & { ship: Ship };
