<script lang="ts" module>
  export type ViewPick = "cockpit" | "compact" | "fleet" | "tools";
  /** Compact's icon: one narrow column. */
  export const COMPACT_ICON = "M5.5 1.5h5v13h-5z M7 12.5h2";
  /** Tools' icon: a wrench. */
  export const TOOLS_ICON = ICONS.tools;
  /** A window of its own: the pop-out arrow Actions has. */
  export const WINDOW_ICON = "M9 2.5h4.5V7 M13.5 2.5 7.5 8.5 M11.5 9.5v4h-9v-9h4";
</script>

<script lang="ts">
  import { popOutFleet } from "../../lib/appwin.svelte";
  import { view as page } from "../../lib/remote.svelte";
  import { ICONS } from "../PhoneNav.svelte";
  import PickList from "./PickList.svelte";
  // The View pick list (decision 261.1, in place of decision 74's Cockpit | Fleet switch and
  // the Compact button): Cockpit, Compact and, in a fleet, Fleet, in the same place in both
  // views' top bars (just after the logo). Never on a phone, which has its own sections.
  // The fleet link's dot stays on the button. Tools (decision 271.3): your own work over
  // hours and days, in this page only (not the hub's).
  let {
    view,
    onPick,
    withFleet = true,
    fleet = "connected",
    fleetTitle = "Your fleet",
    icons = false,
    withTools = true,
  }: {
    view: ViewPick;
    onPick: (v: ViewPick) => void;
    /** In a fleet: Fleet is in the list. */
    withFleet?: boolean;
    /** The link to the fleet: green when connected, amber while connecting, red if refused. */
    fleet?: "connected" | "connecting" | "rejected";
    fleetTitle?: string;
    /** Icon only (Compact's narrow bar); the words are still read out. */
    icons?: boolean;
    /** Tools is in the list (the cockpit page, not the hub's). */
    withTools?: boolean;
  } = $props();

  const WINDOW = "fleet-window";
  const NAMES: Record<ViewPick, string> = { cockpit: "Cockpit", compact: "Compact", fleet: "Fleet", tools: "Tools" };
  const ICON: Record<ViewPick, string> = { cockpit: ICONS.ship, compact: COMPACT_ICON, fleet: ICONS.fleet, tools: TOOLS_ICON };
  const groups = $derived([
    {
      options: [
        { id: "cockpit", name: "Cockpit", sub: "Your ship's instruments", icon: ICONS.ship, on: view === "cockpit" },
        { id: "compact", name: "Compact", sub: "One narrow column, beside the game", icon: COMPACT_ICON, on: view === "compact" },
        ...(withFleet
          ? [{ id: "fleet", name: "Fleet", sub: "Everyone in your fleet, and the op's tab", icon: ICONS.fleet, on: view === "fleet", dot: fleet }]
          : []),
        ...(withTools
          ? [{ id: "tools", name: "Tools", sub: "Your runs and records, over days", icon: TOOLS_ICON, on: view === "tools" }]
          : []),
      ],
    },
    // The fleet beside the cockpit, on a second monitor (decision 364.2): on the PC only.
    ...(withFleet && withTools && !page.remote
      ? [{ options: [{ id: WINDOW, name: "Fleet in its own window", sub: "For a second monitor", icon: WINDOW_ICON, on: false }] }]
      : []),
  ]);
  function pick(id: string) {
    if (id === WINDOW) {
      void popOutFleet();
      if (view === "fleet") onPick("cockpit"); // it's over there now
    } else if (id !== view) onPick(id as ViewPick);
  }
</script>

<PickList
  label="View"
  icon={ICON[view]}
  {icons}
  title={view === "fleet" ? fleetTitle : "Pick a view"}
  {groups}
  footer={view === "fleet" ? "Esc comes back to the cockpit" : undefined}
  onPick={pick}
>
  {#snippet face()}{NAMES[view]}{#if withFleet}<i class="link {fleet}" aria-hidden="true"></i>{/if}{/snippet}
</PickList>

<style>
  .link {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    margin-left: 1px;
    background: var(--good);
  }
  .link.connecting {
    background: var(--warn);
  }
  .link.rejected {
    background: var(--bad);
  }
</style>
