<script lang="ts">
  import { onMount, untrack } from "svelte";
  import type { PanelCtx } from "./lib/context";
  import { FleetConnection } from "./lib/fleet.svelte";
  import { fleetPick } from "./lib/fleetpick.svelte";
  import { LiveConnection } from "./lib/live.svelte";
  import { view } from "./lib/remote.svelte";
  import { PrefsStore } from "./lib/prefs.svelte";
  import { provideDesign } from "./lib/designs";
  import { applyTheme, forcedTheme, resolveLook } from "./lib/themes";
  import { Trends } from "./lib/trends.svelte";
  import Backdrop from "./components/Backdrop.svelte";
  import Customize, { settingsTab as settingsTabOf, type SettingsTab } from "./components/Customize.svelte";
  import Dashboard from "./components/Dashboard.svelte";
  import FocusStrip from "./components/FocusStrip.svelte";
  import { COMBAT_HOLD_MS, inCombat, phaseOf, SPOTLIGHT } from "./lib/phase";
  import { autoDeck, DeckHold, isDeck, isLayout, type Deck } from "./lib/layouts";
  import { myOp } from "./lib/command";
  import LinkOffer from "./components/LinkOffer.svelte";
  import DeviceActionNotice from "./components/actions/DeviceActionNotice.svelte";
  import CrewDialog from "./components/actions/CrewDialog.svelte";
  import CrewNotice from "./components/actions/CrewNotice.svelte";
  import LocalFleet from "./components/LocalFleet.svelte";
  import ReplayBar from "./components/ReplayBar.svelte";
  import ReportProblem from "./components/ReportProblem.svelte";
  import ResizeEdges from "./components/ResizeEdges.svelte";
  import TopBar from "./components/TopBar.svelte";
  import ActionsDrawer from "./components/actions/ActionsDrawer.svelte";
  import ActionsPage from "./components/actions/ActionsPage.svelte";
  import { canFill } from "./lib/fill.svelte";
  import { usePageZoom } from "./lib/pagezoom.svelte";
  import { keepAwake } from "./lib/wakelock.svelte";

  // The demo page (GitHub Pages) passes a recording player instead of the agent's socket,
  // and demo: no agent, so no Agent settings or problem reports, but the replay bar.
  let { live = new LiveConnection(), demo = false }: { live?: LiveConnection; demo?: boolean } = $props();
  const trends = new Trends();
  const store = new PrefsStore();
  const prefs = $derived(store.value);

  let now = $state(Date.now());
  onMount(() => {
    const stop = live.start();
    const timer = setInterval(() => (now = Date.now()), 1000);
    const onHash = () => {
      fleetOpen = location.hash === "#fleet";
      actionsPage = location.hash === "#actions";
    };
    addEventListener("hashchange", onHash);
    return () => {
      stop();
      clearInterval(timer);
      removeEventListener("hashchange", onHash);
    };
  });

  // The fleet, in this page (#fleet): the agent relays the hub's fleet stream.
  let fleetOpen = $state(location.hash === "#fleet");
  // Actions on their own (#actions): a whole screen, or the pop-out window (?popout).
  // Pressing is this PC's only (spec §7): not on Show on other devices, not in the demo.
  let actionsPage = $state(location.hash === "#actions");
  const popout = new URLSearchParams(location.search).has("popout");
  // Actions: on the PC, and on a device the PC lets use them (spec decision 63).
  const canAct = $derived((!view.remote || view.actions) && !demo);
  // Crew (spec decision 65): the dialog opens from the Actions tools on this PC.
  let crewOpen = $state(false);
  $effect(() => {
    const open = () => (crewOpen = !view.remote && !demo);
    addEventListener("sg:crew", open);
    return () => removeEventListener("sg:crew", open);
  });
  function leaveActions() {
    if (history.length > 1 && !popout) history.back();
    else {
      history.replaceState(null, "", location.pathname);
      actionsPage = false;
    }
  }
  let pushed = false; // we added the #fleet entry, so Back returns to the cockpit
  function showFleet(on: boolean) {
    if (on === fleetOpen) return;
    if (on) {
      pushed = true;
      location.hash = "#fleet";
    } else if (pushed) {
      pushed = false;
      history.back();
    } else {
      history.replaceState(null, "", location.pathname + location.search);
      fleetOpen = false;
    }
  }

  // -- view mode and customizing

  function initialCompact(): boolean {
    const q = new URLSearchParams(location.search);
    if (q.has("compact")) return q.get("compact") !== "0";
    try {
      return localStorage.getItem("ft.compact") === "1";
    } catch {
      return false;
    }
  }
  let compact = $state(initialCompact());
  let customizing = $state(new URLSearchParams(location.search).has("customize"));
  // Which settings tab opens: "Join a fleet" buttons (Wingmates, the fleet view) ask for
  // the Agent tab with a "ft:settings" event.
  // (?customize=layout opens on that tab.)
  let settingsTab = $state<SettingsTab>(settingsTabOf(new URLSearchParams(location.search).get("customize")));
  function openSettings(tab: SettingsTab) {
    if (fleetOpen) showFleet(false);
    settingsTab = tab === "agent" && (view.remote || demo) ? "look" : tab; // Agent settings: on the PC only
    customizing = true;
  }
  onMount(() => {
    const onAsk = (e: Event) => openSettings(settingsTabOf((e as CustomEvent).detail));
    addEventListener("ft:settings", onAsk);
    return () => removeEventListener("ft:settings", onAsk);
  });
  // Report a problem (the header's mark chip, Settings -> Agent, the tray): this PC only.
  let reporting = $state(false);
  onMount(() => {
    const onReport = () => {
      if (view.remote || demo) return;
      if (fleetOpen) showFleet(false);
      customizing = false;
      reporting = true;
    };
    addEventListener("ft:report", onReport);
    return () => removeEventListener("ft:report", onReport);
  });
  function toggleCompact() {
    compact = !compact;
    try {
      localStorage.setItem("ft.compact", compact ? "1" : "0");
    } catch {
      /* storage unavailable: fine */
    }
  }

  // -- effects

  // Trends read and write their own state: untrack so only the inputs re-run these.
  $effect(() => {
    const seed = live.trendSeed;
    untrack(() => trends.seed(seed));
  });
  $effect(() => {
    const snap = live.snapshot;
    untrack(() => trends.push(snap));
  });
  $effect(() => {
    if (live.resets) untrack(() => trends.clear());
  });
  $effect(() => {
    JSON.stringify(store.value); // track every preference
    store.save();
  });
  $effect(() => keepAwake(store.value.awake));
  // The theme and design: following the ship, its maker's; otherwise yours.
  const forced = forcedTheme();
  const look = $derived(resolveLook(prefs, live.snapshot?.ship?.class));
  const theme = $derived(forced.theme ?? look.theme);
  const design = $derived(forced.design ?? look.design);
  provideDesign(() => design);
  $effect(() => {
    const root = document.documentElement;
    applyTheme(root, theme, forced.scheme ?? prefs.scheme, design);
    root.classList.toggle("fx", prefs.effects);
  });

  // The page's size (Settings -> Display -> Size): Auto zooms big screens to fill them like
  // 1080p does. The whole page zooms (Settings, the replay bar, the fleet view too).
  usePageZoom(() => ({ scale: prefs.scale, compact: compact && !fleetOpen }));

  // Wingmates: the fleet, relayed by the agent, only while that panel is on screen.
  // `?layout=deck&deck=combat` in the address: preview a layout (and a deck) without saving.
  const q = new URLSearchParams(location.search);
  const forcedLayout = isLayout(q.get("layout")) ? (q.get("layout") as typeof prefs.layout) : null;
  const forcedDeck = isDeck(q.get("deck")) ? (q.get("deck") as Deck) : null;
  const layoutMode = $derived(forcedLayout ?? prefs.layout);
  // (The fixed layouts always have room for it, and the Context deck needs the ops.)
  const fixedLayout = $derived(!compact && layoutMode !== "grid");
  const wingShown = $derived(
    !fleetOpen &&
      Object.keys(live.uplinks).length > 0 &&
      (fixedLayout || (compact ? prefs.compact : prefs.full).some((s) => s.id === "wingmates" && !s.hidden)),
  );
  let wing = $state<FleetConnection | null>(null);
  $effect(() => {
    fleetPick.setFrom(live.uplinks);
  });
  $effect(() => {
    if (!wingShown) return;
    const w = new FleetConnection({ local: true, hub: fleetPick.hub });
    const stop = w.start();
    wing = w;
    return () => {
      stop();
      wing = null;
    };
  });

  const snap = $derived(live.snapshot);
  // Following the flight (Settings → Flight phases): panels never move, only emphasis.
  let combatUntil = $state(0);
  $effect(() => {
    if (snap && inCombat(snap)) combatUntil = Date.now() + COMBAT_HOLD_MS;
  });
  const phaseNow = $derived(phaseOf(snap, combatUntil, now));
  const phase = $derived(prefs.focus === "off" ? null : phaseNow);
  // The Context deck: what you're doing picks it (held still for 5 s, combat at once),
  // unless you've pinned one.
  const inLiveOp = $derived.by(() => {
    const me = wing?.me?.id;
    return !!me && myOp(wing?.ops ?? [], me, now)?.state === "live";
  });
  const hold = new DeckHold();
  const deckPin = $derived(forcedDeck ?? prefs.deckPin);
  const deck = $derived<Deck>(deckPin ?? hold.next(autoDeck(phaseNow, inLiveOp), now));
  const spotlight = $derived(
    phase && (prefs.focus === "spot" || prefs.focus === "both") ? SPOTLIGHT[phase] : null,
  );
  const strip = $derived(!!phase && (prefs.focus === "strip" || prefs.focus === "both"));
  const ship = $derived(snap?.ship ?? null);
  const waiting = $derived(live.socket !== "open" || !live.agent?.streaming || !snap);
  // The Actions drawer beside the dashboard: this PC, the full view (Compact has the panel).
  const drawer = $derived(canAct && !compact);
  const ctx = $derived<PanelCtx | null>(
    snap ? { snap, ship, events: live.events, trends, prefs, compact, now, wing } : null,
  );
</script>

<ResizeEdges />
{#if design === "holo" && prefs.effects}<Backdrop />{/if}

{#if actionsPage && canAct}
  <ActionsPage snap={live.snapshot} {popout} replay={live.replay && !popout} onBack={leaveActions} />
{:else if fleetOpen}
  <LocalFleet {store} onBack={() => showFleet(false)} />
{:else}
<main class:compact class:replay={live.replay} class:fit={!compact && canFill() && !waiting && !!ctx}>
  <TopBar
    socket={live.socket}
    agent={live.agent}
    snapshot={snap}
    {compact}
    replay={live.replay}
    alerts={prefs.alerts.self}
    uplinks={Object.values(live.uplinks)}
    updater={live.updater}
    reports={live.reports}
    onToggleCompact={toggleCompact}
    onCustomize={() => (customizing ? (customizing = false) : openSettings("look"))}
    onFleet={() => showFleet(true)}
  />

  {#if waiting || !ctx}
    <section class="waiting">
      <div class="radar" aria-hidden="true"><span></span><i></i></div>
      {#if live.socket !== "open"}
        {#if view.remote}
          <h1>Can't reach the PC</h1>
          <p>Is Starglance running there, with Show on other devices on? This page reconnects by itself.</p>
        {:else}
          <h1>Can't reach the agent</h1>
          <p>Start it with <code>python -m starglance run</code>. This page reconnects by itself.</p>
        {/if}
      {:else if live.agent?.connected}
        <h1>Connected to Star Citizen</h1>
        <p>Load into the game and your telemetry will appear here.</p>
      {:else}
        <h1>Waiting for Star Citizen</h1>
        <p>{live.agent?.message ?? "Starting"}. Telemetry must be switched on and the game running.</p>
      {/if}
    </section>
  {:else}
    {#if strip && phase && !customizing}<FocusStrip {ctx} {phase} />{/if}
    <div class="dash-row dock-{prefs.actionsDock}" class:with-actions={drawer} class:open={drawer && prefs.actionsOpen}>
      <Dashboard
        {ctx}
        layout={compact ? prefs.compact : prefs.full}
        mode={layoutMode}
        {deck}
        {deckPin}
        onPin={(d) => (prefs.deckPin = d)}
        editing={customizing}
        {spotlight}
        fillScreen={canFill()}
      />
      {#if drawer}
        <ActionsDrawer
          snap={snap}
          open={prefs.actionsOpen}
          fill={canFill()}
          dock={prefs.actionsDock}
          cols={prefs.actionsCols}
          rows={prefs.actionsRows}
          align={prefs.actionsAlign}
          onToggle={() => (prefs.actionsOpen = !prefs.actionsOpen)}
          onDock={(to) => {
            if (to.dock) prefs.actionsDock = to.dock;
            if (to.cols) prefs.actionsCols = to.cols;
            if (to.rows) prefs.actionsRows = to.rows;
            if (to.align) prefs.actionsAlign = to.align;
          }}
          onWhole={() => (location.hash = "#actions")}
        />
      {/if}
    </div>
  {/if}

</main>

{/if}

{#if live.replay && !fleetOpen && (demo || !view.remote)}
  <ReplayBar {live} />
{/if}

{#if live.offer && !view.remote && !demo}
  <LinkOffer offer={live.offer} />
{/if}

{#if !view.remote && !demo}
  <DeviceActionNotice latest={live.deviceAction} />
  <CrewNotice notice={live.crewNotice} />
  {#if crewOpen}
    <CrewDialog live={live.crew} onClose={() => (crewOpen = false)} />
  {/if}
{/if}

{#if reporting}
  <ReportProblem reports={live.reports} onClose={() => (reporting = false)} />
{/if}

{#if customizing && !fleetOpen}
  <Customize {store} {compact} agent={!view.remote && !demo} uplinks={live.uplinks} updater={live.updater} tab={settingsTab} onClose={() => (customizing = false)} />
{/if}

<style>
  main {
    max-width: 1920px;
    margin: 0 auto;
    padding: 8px clamp(8px, calc(1.2vw / var(--z, 1)), 16px) 12px;
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: var(--gap);
  }
  /* The dashboard fills the screen: it takes what the top bar (and the Focus strip) leave.
     Not in Compact, or when the page is too small for it (lib/fill). */
  main.fit {
    height: calc(100dvh / var(--z, 1) - var(--safe-top) - var(--safe-bottom));
    grid-template-rows: auto auto minmax(0, 1fr);
    align-content: stretch;
  }
  main.fit:not(:has(:global(.focus-strip))) {
    grid-template-rows: auto minmax(0, 1fr);
  }
  /* The dashboard and, docked to one of its edges, the Actions drawer (folded to a rail, or
     open: as wide or tall as its columns or rows of buttons). */
  .dash-row {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: minmax(0, 1fr);
    gap: var(--gap);
    min-height: 0;
  }
  .dash-row.with-actions.dock-right {
    grid-template-columns: minmax(0, 1fr) auto;
  }
  .dash-row.with-actions.dock-left {
    grid-template-columns: auto minmax(0, 1fr);
  }
  .dash-row.with-actions.dock-top {
    grid-template-rows: auto minmax(0, 1fr);
  }
  .dash-row.with-actions.dock-bottom {
    grid-template-rows: minmax(0, 1fr) auto;
  }
  .dash-row.with-actions.dock-left > :global(:last-child),
  .dash-row.with-actions.dock-top > :global(:last-child) {
    order: -1;
  }
  main.compact {
    max-width: 540px;
    padding: 6px 10px 12px;
    gap: 10px;
  }
  /* Room for the replay bar (it says how tall it is). */
  main.replay {
    padding-bottom: calc(var(--dock, 108px) + 18px);
  }
  .waiting {
    display: grid;
    justify-items: center;
    text-align: center;
    padding: 72px 24px;
    gap: 6px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
  }
  .waiting h1 {
    margin: 22px 0 0;
    font-size: 1.5rem;
  }
  .waiting p {
    margin: 0;
    color: var(--text-2);
    max-width: 46ch;
  }
  code {
    font-family: var(--mono);
    background: var(--bg-2);
    border: 1px solid var(--line);
    border-radius: 6px;
    padding: 1px 6px;
    font-size: 0.9em;
  }
  .radar {
    width: 110px;
    height: 110px;
    border-radius: 50%;
    border: 1px solid var(--line-2);
    background:
      radial-gradient(circle, transparent 54%, var(--line) 55%, transparent 56%),
      radial-gradient(circle, transparent 26%, var(--line) 27%, transparent 28%),
      linear-gradient(90deg, transparent 49.5%, var(--line) 50%, transparent 50.5%),
      linear-gradient(0deg, transparent 49.5%, var(--line) 50%, transparent 50.5%);
    position: relative;
    overflow: hidden;
  }
  .radar span {
    position: absolute;
    inset: 0;
    background: conic-gradient(from 0deg, var(--accent-dim), transparent 25%);
    animation: spin 2.4s linear infinite;
  }
  .radar i {
    position: absolute;
    width: 6px;
    height: 6px;
    border-radius: 50%;
    left: 66%;
    top: 30%;
    background: var(--accent);
    box-shadow: 0 0 10px var(--accent);
    animation: pulse 2.4s ease-in-out infinite;
  }
  @keyframes spin {
    to {
      transform: rotate(360deg);
    }
  }
</style>
