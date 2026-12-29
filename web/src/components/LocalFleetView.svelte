<script lang="ts">
  import { fade, USUAL } from "../lib/motion";
  // One fleet in the cockpit page: that hub's fleet board, fed by this PC's agent (it signs
  // in to the hub with the PC's link and relays the stream). Same board as the hub's page.
  import { onMount, type Snippet } from "svelte";
  import type { ActionsDock } from "../lib/actions/dock";
  import { api } from "../lib/api";
  import { FleetConnection } from "../lib/fleet.svelte";
  import { fleetPick } from "../lib/fleetpick.svelte";
  import { openOnHub, openSettings } from "../lib/hub";
  import { asPC, view } from "../lib/remote.svelte";
  import type { PrefsStore } from "../lib/prefs.svelte";
  import type { Account, HubMode } from "../lib/types";
  import Board from "./fleet/Board.svelte";
  import { t } from "../lib/lang/lang.svelte";
  import T from "./T.svelte";

  let {
    store,
    onBack,
    hub = null,
    section,
    onSection,
    actions,
    actionsDock,
  }: {
    /** Roster or Ops, picked inside Fleet on a phone (decision 292.1). */
    onSection?: (s: "roster" | "ops") => void;
    store: PrefsStore;
    onBack?: () => void;
    /** The phone layout's section (spec decision 67): the roster, Ops or the Hangar. */
    section?: "roster" | "ops" | "hangar";
    /** Which of this PC's fleets (its hub); LocalFleet remakes this view to switch. */
    hub?: string | null;
    /** Your Actions, docked to an edge under the top bar (decision 364.3). */
    actions?: Snippet;
    actionsDock?: ActionsDock;
  } = $props();

  // svelte-ignore state_referenced_locally (a new view per fleet: see LocalFleet)
  const fleet = new FleetConnection({ local: true, hub });
  onMount(() => fleet.start());

  const me = $derived<Account | null>(
    fleet.me ? { ...fleet.me, role: fleet.me.role ?? "member", active: true, discord: false, created_at: 0 } : null,
  );
  // Your own wings, through this PC's key (spec decision 34): join, leave, fly with. On
  // other devices only with Full control (spec decision 68).
  function wingAction(action: "join" | "leave" | "fly", wing: number): Promise<unknown> {
    return api("POST", `/api/fleet/wing${hub ? `?hub=${encodeURIComponent(hub)}` : ""}`, { action, wing });
  }

  // Your sign-up for an op, the same way (spec decision 36).
  function opAction(body: Record<string, unknown>): Promise<unknown> {
    return api("POST", `/api/fleet/op${hub ? `?hub=${encodeURIComponent(hub)}` : ""}`, body);
  }

  const mode = $derived<HubMode>({
    mode: "fleet",
    hub_version: "",
    org: fleet.org ?? t("app.fleet.unnamed"),
    me,
    discord: false,
    dev_login: false,
    setup: false,
    officer_can: fleet.officerCan,
  });
</script>

<div class="local-fleet" in:fade|global={{ duration: USUAL }}>
  {#if me}
    <Board
      {mode}
      {me}
      source={fleet}
      {store}
      embedded
      localHub={hub}
      viewOnly={!asPC()}
      defaultView="cards"
      {onBack}
      {section}
      {onSection}
      {actions}
      {actionsDock}
      onHub={asPC() ? () => openOnHub(hub) : undefined}
      wingAction={asPC() ? wingAction : undefined}
      opAction={asPC() ? opAction : undefined}
      hangarUrl={`/api/fleetyards${hub ? `?hub=${encodeURIComponent(hub)}` : ""}`}
      onSettings={!asPC() ? undefined : (section) => openSettings(hub, section, t("app.fleet.settings", { org: fleet.org ?? t("app.fleet.unnamed") }))}
      fleets={fleetPick.choices}
      fleetHub={hub}
      onPickFleet={(h) => fleetPick.pick(h)}
    />
  {:else}
    <section class="waiting">
      {#if onBack}<button class="back" onclick={onBack}>{t("app.fleet.back")}</button>{/if}
      {#if fleet.unlinked}
        <h1>{t("app.fleet.unlinked.title")}</h1>
        <p><T id={asPC() ? "app.fleet.unlinked.how_pc" : "app.fleet.unlinked.how_device"} values={{ link: t("link.this_pc") }} /></p>
        {#if asPC()}<button class="join" onclick={() => dispatchEvent(new CustomEvent("ft:settings", { detail: "agent" }))}
          >{t("app.fleet.unlinked.more")}</button
        >{/if}
      {:else if fleet.problem}
        <h1>{t("app.fleet.problem.title")}</h1>
        <p>{t("app.fleet.problem.again", { problem: fleet.problem })}</p>
      {:else if fleet.socket === "closed"}
        <h1>{t(view.remote ? "app.fleet.closed.title_pc" : "app.fleet.closed.title_agent")}</h1>
        <p><T id={view.remote ? "app.fleet.closed.how_pc" : "app.fleet.closed.how_agent"} /></p>
      {:else}
        <h1>{t("app.fleet.connecting")}</h1>
      {/if}
    </section>
  {/if}
</div>

<style>
  .local-fleet {
    height: calc(100dvh / var(--z, 1) - var(--safe-top) - var(--safe-bottom));
  }
  /* On a phone the page scrolls (spec decision 67): as tall as what it shows, so the end of
     a long page (an op's Sign up) scrolls clear of the sections' bar. */
  :global(html.phone) .local-fleet {
    display: grid; /* the board stretches to it, so a short section still fills the screen */
    height: auto;
    min-height: calc(100dvh / var(--z, 1) - var(--safe-top) - var(--safe-bottom) - var(--phone-nav-h, 0px));
  }
  .waiting {
    max-width: 560px;
    margin: calc(12vh / var(--z, 1)) auto 0;
    padding: 0 16px;
    text-align: center;
    color: var(--text-2);
  }
  .waiting h1 {
    font-size: 1.3rem;
    color: var(--text);
  }
  .back {
    border: 1px solid var(--line-2);
    background: var(--bg-2);
    color: var(--text-2);
    border-radius: var(--radius-chip);
    padding: 3px 10px;
    cursor: pointer;
  }
  /* (Drawn by T.svelte, so it's reached from here.) */
  .waiting :global(code) {
    font-family: var(--mono);
    font-size: 0.85em;
  }
  .join {
    border: 0;
    border-radius: var(--radius-sm);
    padding: 7px 16px;
    font-weight: 700;
    background: var(--accent);
    color: var(--bg);
    cursor: pointer;
  }
</style>
