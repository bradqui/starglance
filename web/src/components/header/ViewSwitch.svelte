<script lang="ts" module>
  export type ViewPick = "cockpit" | "fleet" | "tools";
  /** Tools' icon: a wrench. */
  export const TOOLS_ICON = ICONS.tools;
  /** A window of its own: the pop-out arrow Actions has. */
  export const WINDOW_ICON = "M9 2.5h4.5V7 M13.5 2.5 7.5 8.5 M11.5 9.5v4h-9v-9h4";
</script>

<script lang="ts">
  import { popOutView, type OwnView } from "../../lib/appwin.svelte";
  import { view as page } from "../../lib/remote.svelte";
  import { leaveCockpit } from "../../lib/toolpanel.svelte";
  import { showInWindow, unsaved } from "../../lib/tools.svelte";
  import { needsAll } from "../../lib/needs.svelte";
  import NeedsN from "../NeedsN.svelte";
  import { ICONS } from "../PhoneNav.svelte";
  import PickList from "./PickList.svelte";
  import { t } from "../../lib/lang/lang.svelte";
  // The View pick list (decision 261.1, in place of decision 74's Cockpit | Fleet switch and
  // the Compact button, whose view is gone: 384.1): Cockpit and, in a fleet, Fleet, in the same place in both
  // views' top bars (just after the logo). Never on a phone, which has its own sections.
  // The fleet link's dot stays on the button. Tools (decision 271.3): your own work over
  // hours and days, in this page only (not the hub's). Fleet and Tools have a button at the
  // end of their row for a window of their own (decision 382.1), on the PC only. What waits in
  // Tools is a number on the button (decision 523.1); in Tools itself the Tool list has it.
  let {
    view,
    onPick,
    withFleet = true,
    fleet = "connected",
    fleetTitle,
    withTools = true,
  }: {
    view: ViewPick;
    onPick: (v: ViewPick) => void;
    /** In a fleet: Fleet is in the list. */
    withFleet?: boolean;
    /** The link to the fleet: green when connected, amber while connecting, red if refused. */
    fleet?: "connected" | "connecting" | "rejected";
    fleetTitle?: string;
    /** Tools is in the list (the cockpit page, not the hub's). */
    withTools?: boolean;
  } = $props();

  const side = (id: "fleet" | "tools") => (withTools && !page.remote ? { name: t(`view.${id}.window`), icon: WINDOW_ICON } : undefined);
  const ICON: Record<ViewPick, string> = { cockpit: ICONS.ship, fleet: ICONS.fleet, tools: TOOLS_ICON };
  const needs = $derived(withTools ? needsAll() : undefined);
  const groups = $derived([
    {
      options: [
        { id: "cockpit", name: t("view.cockpit.name"), sub: t("view.cockpit.sub"), icon: ICONS.ship, on: view === "cockpit" },
        ...(withFleet
          ? [{ id: "fleet", name: t("view.fleet.name"), sub: t("view.fleet.sub"), icon: ICONS.fleet, on: view === "fleet", dot: fleet, side: side("fleet") }]
          : []),
        ...(withTools
          ? [{ id: "tools", name: t("view.tools.name"), sub: t("view.tools.sub"), icon: TOOLS_ICON, on: view === "tools", side: side("tools"), needs }]
          : []),
      ],
    },
  ]);
  function pick(id: string) {
    if (id !== view) onPick(id as ViewPick);
  }
  /** Beside the cockpit, on a second monitor. Looking at it here: the cockpit comes back, as
   * it's over there now, unless that would lose something typed and not saved. */
  function popOut(id: string) {
    // (Tools there has Quarry's own editor, so the cockpit's closes, or asks: decision 53C.1.)
    if (view === "cockpit" && id === "tools") leaveCockpit(() => void popOutView("tools"));
    else popOutHere(id);
  }
  function popOutHere(id: string) {
    if (view === "tools" && id === "tools") showInWindow();
    void popOutView(id as OwnView);
    if (view === id && !(id === "tools" && unsaved.what)) onPick("cockpit");
  }
</script>

<PickList
  label={t("view.label")}
  icon={ICON[view]}
  title={view === "fleet" ? (fleetTitle ?? t("view.your_fleet")) : t("view.title")}
  {groups}
  footer={view === "fleet" ? t("view.footer") : undefined}
  onPick={pick}
  onSide={popOut}
>
  {#snippet face()}{t(`view.${view}.name`)}{#if withFleet}<i class="link {fleet}" aria-hidden="true"></i>{/if}{#if needs && view !== "tools"}<NeedsN {needs} />{/if}{/snippet}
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
