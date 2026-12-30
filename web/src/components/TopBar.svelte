<script lang="ts">
  import { fade, pop } from "../lib/motion";
  import type { ComponentProps, Snippet } from "svelte";
  import { modeChip, modeOf } from "../lib/mode";
  import Logo from "./Logo.svelte";
  import { alertLights, chosen, defaultAlerts, type AlertPick } from "../lib/alerts";
  import { destinationName, lightName, placeText, roleName, shardLabel } from "../lib/format";
  import { gameName } from "../lib/gamenames.svelte";
  import { t } from "../lib/lang/lang.svelte";
  import { openOnHub } from "../lib/hub";
  import { markNow, openReport } from "../lib/reports";
  import { asPC, view } from "../lib/remote.svelte";
  import TipLink from "./TipLink.svelte";
  import WindowButtons from "./WindowButtons.svelte";
  import { ownWindow } from "../lib/appwin.svelte";
  import LocationChips from "./LocationChips.svelte";
  import Conn from "./header/Conn.svelte";
  import ViewSwitch, { type ViewPick } from "./header/ViewSwitch.svelte";
  import { sessionCall, type ToolsState } from "../lib/tools.svelte";
  import StylePick from "./header/StylePick.svelte";
  import ToolPick from "./header/ToolPick.svelte";
  import type { Deck, LayoutMode } from "../lib/layouts";
  import { sayOf, type Said } from "../lib/actions/said";
  import { beside } from "../lib/told";
  import type { AgentState, ReportsStatus, Snapshot, UpdaterStatus, UplinkStatus } from "../lib/types";
  import { versionName } from "../lib/version";

  let {
    socket,
    agent,
    snapshot,
    phone = false,
    replay = false,
    alerts = defaultAlerts().self,
    uplinks = [],
    updater = null,
    reports = null,
    onFleet,
    onCustomize,
    layout,
    deck = "flight",
    deckPin = null,
    onLayout,
    onPin,
    tools = null,
    toolsView = false,
    onView,
    mine,
    quick,
  }: {
    socket: "connecting" | "open" | "closed";
    agent: AgentState | null;
    snapshot: Snapshot | null;
    /** The phone layout (spec decision 67): the ship, its mode, live and any warning; the
     * rest is in the More section. */
    phone?: boolean;
    replay?: boolean;
    /** Which lights the master warning/caution shows (Customize → Header alerts). */
    alerts?: AlertPick;
    /** Sending to the fleet hub? */
    /** Each fleet's link (one per org's hub you're in). */
    uplinks?: UplinkStatus[];
    /** The app updating itself (selfupdate.py): one click instead of a download. */
    updater?: UpdaterStatus | null;
    /** Problem reports: the mark button, and how many moments are marked. */
    reports?: ReportsStatus | null;
    /** Show the fleet in this page (else the chip opens the hub's page). */
    onFleet?: () => void;
    onCustomize: () => void;
    /** The Style pick list (decision 261.1): the layout, and the Context deck's deck. None:
     * no Style list. */
    layout?: LayoutMode;
    deck?: Deck;
    deckPin?: Deck | null;
    onLayout?: (l: LayoutMode) => void;
    onPin?: (d: Deck | null) => void;
    /** Your tool records (decision 271.2): the quiet Start among the notices. */
    tools?: ToolsState | null;
    /** In the Tools view (decision 271.3): View says Tools, and there's no Style. */
    toolsView?: boolean;
    /** Another view was picked (Cockpit, Fleet, Tools). Without it, the old way. */
    onView?: (v: ViewPick) => void;
    /** The player's own layouts, for the Style list (issue 249). */
    mine?: ComponentProps<typeof StylePick>["mine"];
    /** Those layouts, one tap each, where the bar has the room for them. */
    quick?: Snippet;
  } = $props();

  // The quiet Start (decision 271.2): while the stream says you're doing an activity and no
  // session runs. Never a prompt; gone when it's no longer true. Any paired device may start
  // one (decision 271.4). A refusal is said on the button itself: a title never shows on a touch.
  const offered = $derived(tools?.offer && !tools.running && !tools.newer ? tools.activities.find((a) => a.id === tools.offer) : null);
  // (The activity's own name is the agent's word for it, for one this page has no sentence for.)
  const activity = $derived({ activity: offered?.id ?? "", name: offered?.label.toLowerCase() ?? "" });
  let starting = $state(false);
  let startError = $state.raw<Said | null>(null);
  async function startSession() {
    if (!offered) return;
    starting = true;
    startError = null;
    try {
      await sessionCall({ action: "start", activity: offered.id });
    } catch (e) {
      startError = sayOf(e);
    } finally {
      starting = false;
    }
  }

  // The connection, in a word (its details in the title).
  const connState = $derived(
    socket !== "open" ? "off" : agent?.streaming ? (replay ? "replay" : "live") : agent?.log_only ? "log" : "waiting",
  );
  /** What the agent says it's doing, by its code where it gave one (lib/told.ts). */
  const agentSays = $derived(beside(agent, "message")?.() ?? agent?.message);
  const connLabel = $derived(t(connState === "waiting" && !agent ? "conn.connecting" : `conn.${connState}`));
  const ship = $derived(snapshot?.ship ?? null);
  const status = $derived(snapshot?.status ?? null);
  // The game's mode (5.0), named only when it isn't the universe or the menus: Arena
  // Commander and the like, so nobody takes a practice flight for the real thing.
  const gameMode = $derived.by(() => {
    const m = status?.game_mode;
    if (!m || m === "SC_Default" || m === "SC_Frontend") return null;
    return m.replace(/^[A-Z]{2,3}_/, "").replace(/_/g, " ").replace(/(?<=[a-z])(?=[A-Z])/g, " ");
  });
  const loc = $derived(snapshot?.location ?? null);
  const place = $derived(
    placeText(loc, { locomotion: status?.locomotion, landed: ship?.landed, quantum: ship?.flight.quantum }, gameName),
  );

  // Cockpit | Fleet, once this PC is in a fleet (a phone has its sections instead). The
  // dot is every fleet this PC sends to: the worst of them.
  const links = $derived(uplinks.filter((u) => u.state !== "unlinked"));
  const switcher = $derived(links.length > 0 && !phone);
  const fleetState = $derived(
    links.some((u) => u.state === "rejected")
      ? "rejected"
      : links.every((u) => u.state === "connected")
        ? "connected"
        : "connecting",
  );
  const fleetTitle = $derived(
    links
      .map((u) => {
        const fleet = u.org || u.hub;
        if (u.state === "connected") return u.member ? t("topbar.fleet.sending_as", { fleet, member: u.member }) : t("topbar.fleet.sending", { fleet });
        if (u.message) return t("topbar.fleet.says", { fleet, message: beside(u, "message")?.() ?? u.message });
        return t(u.state === "rejected" ? "topbar.fleet.refused" : "topbar.fleet.connecting", { fleet });
      })
      .join("\n") + `\n${t("topbar.fleet.click")}`,
  );
  // A newer release, whoever said so: the agent's own check of GitHub (start, then every 6 h;
  // a solo player's only source) or a fleet's hub (which the updater hears too).
  // With an updater only its word counts: it knows this PC's channel, and which release a
  // hub names was withdrawn since.
  const update = $derived.by(() => {
    if (!updater) return links.find((u) => u.update)?.update ?? null;
    return updater.available ? { version: updater.available, url: updater.releases } : null;
  });
  // The packaged app updates itself in one click; from source, the releases page.
  const updating = $derived(updater && ["downloading", "checking", "installing"].includes(updater.state));
  const updateLabel = $derived.by(() => {
    if (!updater || !update) return "";
    if (updater.state === "downloading") return t("update.downloading", { percent: Math.round((updater.progress ?? 0) * 100) });
    if (updater.state === "checking") return t("update.checking");
    if (updater.state === "installing") return t("update.restarting");
    if (updater.state === "error") return t("update.failed");
    return t("update.get", { version: versionName(update.version) });
  });
  async function updateNow() {
    await fetch("/api/agent/update", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).catch(
      () => {},
    );
  }
  // Marking a moment for a problem report (docs/REPORTS.md): the flag marks; once something
  // is marked, a chip says so and opens the report. A new mark makes it pulse for a moment.
  // A paired device can mark too; the report is then made on the PC.
  const canMark = $derived(!!reports?.available && reports.keep && !replay);
  const marked = $derived(reports?.marks.length ?? 0);
  let fresh = $state(false);
  let lastMark: string | null = null;
  $effect(() => {
    const newest = reports?.marks.reduce<string | null>((a, m) => (a && a > m.id ? a : m.id), null) ?? null;
    if (newest && lastMark !== null && newest !== lastMark) {
      fresh = true;
      setTimeout(() => (fresh = false), 2500);
    }
    lastMark = newest ?? "";
  });
  let markError = $state.raw<Said | null>(null);
  /** The key that marks from inside the game, when that's switched on. */
  const markKey = $derived(
    reports?.hotkey_on && reports.hotkey ? (reports.hotkeys.find((h) => h.id === reports?.hotkey)?.label ?? reports.hotkey) : "",
  );
  async function mark() {
    markError = null;
    await markNow().catch((e: unknown) => (markError = sayOf(e)));
  }

  // The ship you're aboard on foot (its comms channel): yours, or someone else's.
  const aboard = $derived.by(() => {
    const a = loc?.aboard;
    if (!a) return null;
    const mine = !!status?.handle && a.owner.toLowerCase() === status.handle.toLowerCase();
    return mine ? t("topbar.aboard.yours", { ship: a.ship }) : t("topbar.aboard.theirs", { owner: a.owner, ship: a.ship });
  });


  const alarm = $derived.by(() => {
    if (!ship) return null;
    // THR in NAV is the quantum drive locking the thrusters, not a fault (alertLights).
    const { warning, caution } = chosen(alertLights(ship.lights, ship.master_mode), alerts);
    const names = (ls: string[]) => ls.map(lightName).join(" · ");
    if (warning.length) return { level: "warning", text: names(warning) };
    return caution.length ? { level: "caution", text: names(caution) } : null;
  });

  // What stays in view under the bar keeps clear of it: it says how tall it is (--top-h on the
  // page). On a phone the place and a warning are lines of their own, so that changes.
  let height = $state(0);
  $effect(() => {
    const root = document.documentElement.style;
    if (height) root.setProperty("--top-h", `${height}px`);
    return () => root.removeProperty("--top-h");
  });
</script>

<header class="top topbar pywebview-drag-region {alarm ? `alarm-${alarm.level}` : ''}" class:phone bind:offsetHeight={height}>
  <div class="brand pywebview-drag-region">
    <Logo />
  </div>

  {#if !phone}
    <!-- View (decision 261.1), where there's more than one: not in the Tools window
         (decision 382.2), which is only that, nor in the demo, which has only this. -->
    {#if !ownWindow && (switcher || onView)}
      <ViewSwitch
        view={toolsView ? "tools" : "cockpit"}
        withFleet={switcher}
        withTools={!!onView}
        onPick={(v) =>
          onView ? onView(v) : v === "fleet" && (onFleet ? onFleet() : openOnHub())}
        fleet={fleetState}
        {fleetTitle}
      />
    {/if}
    <div class="own">{#if toolsView}<ToolPick />{:else}{@render quick?.()}{/if}</div>
  {/if}

  <i class="line" aria-hidden="true"></i>
  <!-- Who you are: the ship (its mode in a chip of its own width), maker and seat. -->
  <div class="who">
    {#if ship}
      <span class="ship display" data-fit="cut">{gameName(ship.model)}</span>
      {#if ship.flight.quantum}
        <span class="mode qt" title={loc?.route?.destination ? t("topbar.quantum_to", { destination: destinationName(gameName(loc.route.destination)) }) : t("topbar.quantum")}>{t("mode.qt")}</span>
      {:else if modeOf(ship)}
        {@const chip = modeChip(modeOf(ship)!)}
        <span class="mode {chip.cls}">{chip.text}</span>
      {:else if ship.powered === false}
        <span class="mode off" title={t("topbar.powered_down")}>{t("mode.off")}</span>
      {/if}
      {#if !phone && ship.manufacturer}<span class="maker">{ship.manufacturer}</span>{/if}
      {#if status?.role}<span class="seat">{roleName(status.role)}</span>{/if}
      {#if gameMode}<span class="seat" title={t("topbar.game_mode")}>{gameMode}</span>{/if}
    {:else if status?.locomotion === "seated"}
      <span class="ship">{t("topbar.boarding")}</span>
    {:else if status?.log_only}
      <!-- Game.log alone: in the universe, and whether on foot or seated isn't known. -->
      <span class="ship muted">{t("topbar.in_game")}{#if aboard}<span class="aboard"> · {aboard}</span>{/if}</span>
    {:else if status}
      <span class="ship muted"
        >{t(status.locomotion === "eva" ? "topbar.eva" : "topbar.on_foot")}{#if aboard}<span class="aboard"> · {aboard}</span>{/if}</span
      >
    {/if}
  </div>

  <!-- Where you are, against the right; a master warning or caution takes its place while
       it's on. One slot, so nothing else in the bar moves when either changes. -->
  <div class="mid" class:alarmed={!!alarm}>
    {#if loc}<LocationChips {loc} {place} route={status?.log_only ? loc.route : null} bar server={phone} named={gameName} />{/if}
    {#if alarm}
      <div class="alarm {alarm.level}" in:fade role="alert">
        <span class="tag">{t(alarm.level === "warning" ? "alarm.warning" : "alarm.caution")}</span>
        <span class="what" data-fit="cut">{alarm.text}</span>
      </div>
    {/if}
  </div>

  <!-- The same order in both views (decision 312.1): notices, then what this view shows
       (Style), a gap, and the app's own: Tip, the marks and their flag, settings, and the
       connection last, as wide as its word. A notice goes first: it moves only the location. -->
  <div class="right">
    {#if offered}
      <button
        in:pop
        class="hd-btn note"
        class:busy={starting}
        disabled={starting}
        onclick={startSession}
        title={startError?.() || t("topbar.session.title", activity)}
        >{startError ? t("topbar.session.failed") : t("topbar.session.start", activity)}</button
      >
    {/if}
    {#if update && view.remote}
      <!-- Another device: updating is the PC's business. -->
    {:else if update && updater?.can}
      <button
        in:pop
        class="hd-btn note"
        class:busy={updating}
        disabled={!!updating}
        onclick={updateNow}
        title={updater.state === "error"
          ? t("update.title.again", { error: beside(updater, "error")?.() ?? updater.error ?? t("update.failed_why") })
          : t("update.title.app", { version: versionName(update.version) })}
        >{updateLabel}</button
      >
    {:else if update}
      <a
        in:pop
        class="hd-btn note"
        href={update.url}
        target="_blank"
        rel="noopener noreferrer"
        title={t("update.title.source", { version: versionName(update.version) })}
        >{t("update.get", { version: versionName(update.version) })}</a
      >
    {/if}
    {#if layout && !phone && onPin && !toolsView}
      <!-- Style (decision 261.1): the layout and the deck, with the settings, in place of the
           deck's rail; last before the gap. -->
      <StylePick {layout} {deck} pinned={deckPin} {onLayout} {onPin} {mine} align="right" />
    {/if}
    <TipLink />
    {#if canMark}
      {#if marked && !asPC()}
        <span
          in:pop
          class="hd-btn marked"
          class:fresh
          title={t("topbar.marked.title_device")}
          >⚑ {t("topbar.marked.count", { n: marked })}</span
        >
      {:else if marked}
        <button
          in:pop
          class="hd-btn marked"
          class:fresh
          onclick={openReport}
          title={t("topbar.marked.title")}>⚑ {t("topbar.marked.count", { n: marked })}</button
        >
      {/if}
      <button
        class="hd-btn hd-icon"
        onclick={mark}
        title={markError?.() || (markKey ? t("topbar.mark.title_key", { key: markKey }) : t("topbar.mark.title"))}
        aria-label={t("topbar.mark.label")}
      >
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 14.5V2 M3.5 2.5h9l-2 3 2 3h-9" /></svg>
      </button>
    {/if}
    <button class="hd-btn hd-icon" onclick={onCustomize} title={t("topbar.settings.title")} aria-label={t("topbar.settings.label")}>
      <svg viewBox="0 0 16 16" aria-hidden="true"
        ><path d="M2 4h7M13 4h1M2 12h1M7 12h7M11 2.5v3M5 10.5v3M2 8h3M9 8h5M7 6.5v3" /></svg
      >
    </button>
    <!-- The server is here, not in the location (decision 278.1). A phone's dot opens
         nothing: its location line is the place for the server. -->
    <Conn state={connState} label={connLabel} title={agentSays ?? ""} details={phone ? undefined : connDetails} />
    <WindowButtons />
  </div>
</header>

{#snippet connDetails()}
  {@const server = shardLabel(loc?.shard)}
  <div class="cd-row">
    <span class="cd-k">{t("conn.game")}</span><span class="cd-v">{connLabel}</span>
    {#if agentSays}<span class="cd-h">{agentSays}</span>{/if}
  </div>
  <div class="cd-row">
    <span class="cd-k">{t("conn.server")}</span>
    {#if server}
      <span class="cd-v mono" title={loc?.shard ?? ""}>{server}</span>
    {:else}
      <span class="cd-v none">{t("conn.server_unknown")}</span>
      <span class="cd-h">{t("conn.server_hint")}</span>
    {/if}
  </div>
{/snippet}

<style>
  /* The Live indicator's panel (Conn's details, decision 278.1): a row a fact. */
  .cd-row {
    display: grid;
    grid-template-columns: 64px minmax(0, 1fr);
    gap: 2px 10px;
    align-items: baseline;
    padding: 8px 10px;
  }
  .cd-row + .cd-row {
    border-top: 1px solid var(--line);
  }
  .cd-k {
    font-size: 0.6rem;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--text-3);
  }
  .cd-v {
    font-weight: 650;
    color: var(--text);
  }
  .cd-v.mono {
    font-family: var(--mono);
    font-size: 0.78rem;
  }
  .cd-v.none {
    font-weight: 400;
    color: var(--text-2);
  }
  .cd-h {
    grid-column: 2;
    font-size: 0.74rem;
    line-height: 1.35;
    color: var(--text-3);
  }

  /* The top bar (both views share its shape: FleetBar.svelte): logo, Cockpit | Fleet, who,
     a middle slot that takes what comes and goes, then the controls on the right. */
  .top {
    display: flex;
    align-items: center;
    gap: 12px;
    min-height: 44px;
    padding: 5px 10px 5px 12px;
    border: var(--border-w) solid var(--line);
    border-radius: var(--radius);
    background: color-mix(in srgb, var(--panel) 85%, transparent);
    backdrop-filter: blur(8px);
    position: sticky;
    top: calc(10px + var(--safe-top));
    z-index: 5;
    min-width: 0;
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 9px;
    font-weight: 700;
    letter-spacing: 0.02em;
    flex: none;
  }
  .who {
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 0;
    flex: 0 1 auto;
    overflow: hidden;
    white-space: nowrap;
  }
  /* When it's tight, the maker gives way first, then the seat; the ship's name last. */
  .ship {
    font-size: 1.15rem;
    font-weight: 700;
    flex: none;
    max-width: 22ch;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .maker,
  .seat {
    color: var(--text-2);
    font-size: 0.9rem;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .maker {
    flex: 0 100 auto;
  }
  .seat {
    flex: 0 30 auto;
  }
  .seat::before {
    content: "·";
    margin-right: 10px;
    color: var(--text-3);
  }
  .muted {
    color: var(--text-2);
  }
  /* The flight mode: one width whatever it says, so the maker and seat never shift. */
  .mode {
    flex: none;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    box-sizing: border-box;
    min-width: 3.6rem;
    height: 22px;
    padding: 0 6px;
    font-family: var(--mono);
    font-weight: 800;
    letter-spacing: 0.12em;
    font-size: 0.74rem;
    text-transform: uppercase;
    border-radius: var(--radius-chip);
    border: 1px solid currentColor;
  }
  .mode.scm {
    color: var(--scm);
    background: color-mix(in srgb, var(--scm) 10%, transparent);
  }
  .mode.nav {
    color: var(--nav);
    background: color-mix(in srgb, var(--nav) 10%, transparent);
  }
  .mode.qt {
    color: var(--nav);
    background: color-mix(in srgb, var(--nav) 16%, transparent);
    animation: pulse var(--going) ease-in-out infinite;
  }
  .mode.off {
    color: var(--text-3);
  }
  /* The middle: the location against the right, the alarm in the same place. */
  .mid {
    flex: 1 1 0;
    min-width: 0;
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    align-items: center;
  }
  .mid > :global(*) {
    grid-area: 1 / 1;
    min-width: 0;
    max-width: 100%;
  }
  .mid > :global(.where) {
    justify-self: end;
  }
  .mid.alarmed > :global(.where) {
    visibility: hidden;
  }
  .right {
    display: flex;
    align-items: center;
    gap: 8px;
    flex: none;
  }
  /* The gap between what's shown and the app's own buttons. */
  .top:not(.phone) .right > :global(.tip) {
    margin-left: 26px;
  }
  .note {
    min-width: 9.2em; /* "Updating 100%" fits: the label changing moves nothing */
    color: var(--accent);
    border-color: color-mix(in srgb, var(--accent) 60%, transparent);
  }
  .note.busy {
    cursor: progress;
    opacity: 0.85;
  }
  .marked {
    color: var(--warn);
    border-color: color-mix(in srgb, var(--warn) 60%, transparent);
    cursor: default;
  }
  button.marked {
    cursor: pointer;
  }
  .marked.fresh {
    animation: pulse var(--look) ease-in-out 3;
    background: color-mix(in srgb, var(--warn) 18%, transparent);
  }
  .alarm {
    display: flex;
    align-items: center;
    gap: 8px;
    justify-self: start;
    overflow: hidden;
    font-size: 0.82rem;
    font-weight: 650;
  }
  .tag {
    flex: none;
    font-family: var(--mono);
    font-size: 0.7rem;
    font-weight: 800;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    padding: 3px 7px;
    border-radius: var(--radius-sm);
  }
  .what {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .alarm.caution {
    color: var(--warn);
  }
  .alarm.caution .tag {
    background: var(--warn);
    color: var(--bg);
  }
  .alarm.warning {
    color: color-mix(in srgb, var(--bad) 35%, var(--text));
  }
  .alarm.warning .tag {
    background: var(--bad);
    color: var(--on-bad);
    animation: flash var(--alarm) steps(1) infinite;
  }
  .top.alarm-caution {
    --frame-edge: var(--warn);
    border-color: var(--warn);
    box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--warn) 40%, transparent);
  }
  .top.alarm-warning {
    --frame-edge: var(--bad);
    border-color: var(--bad);
    animation: alarm var(--alarm) steps(1) infinite;
  }
  @keyframes alarm {
    50% {
      background: color-mix(in srgb, var(--bad) 22%, var(--panel));
    }
  }
  /* Narrower windows drop things in order (the ship's name stays): the maker, the Tip's
     word, the location chips, then (on a phone) the seat. */
  @container page (max-width: 960px) {
    .maker {
      display: none;
    }
    .top:not(.phone) .right > :global(.tip) {
      margin-left: 6px;
    }
  }
  @container page (max-width: 760px) {
    .mid.mid > :global(.where) {
      display: none;
    }
  }
  @container page (max-width: 480px) {
    .seat {
      display: none;
    }
  }
  .line {
    display: none;
  }
  /* What this view adds beside the View list: the tool, or the row of your layouts. */
  .own {
    display: contents;
  }
  /* A thin window (decision 384.1): two lines, so nothing runs off the edge. The app's own
     buttons and the window's stay on the first, with the connection as a dot; the tool or
     your layouts, the ship, where you are (or the alarm in its place), notices and the Style
     list go on the second. A phone has its own. */
  @container page (max-width: 720px) {
    .top:not(.phone) {
      flex-wrap: wrap;
      gap: 6px 8px;
    }
    .top:not(.phone) .right {
      display: contents;
    }
    .top:not(.phone) .right > :global(.tip) {
      margin-left: auto;
    }
    .top:not(.phone) .right > :global(.conn) {
      font-size: 0;
      gap: 0;
    }
    /* What starts the second line. */
    .top:not(.phone) .line {
      display: block;
      order: 1;
      flex: 0 0 100%;
      margin-top: -6px;
    }
    .top:not(.phone) .own:not(:empty) {
      display: flex;
      align-items: center;
      gap: 8px;
      min-width: 0;
    }
    .top:not(.phone) .own,
    .top:not(.phone) .who,
    .top:not(.phone) .mid,
    .top:not(.phone) .right > .note,
    .top:not(.phone) .right > :global(.pick-box) {
      order: 2;
    }
    .top:not(.phone) .mid.mid > :global(.where) {
      display: flex;
    }
    .top:not(.phone) .what {
      display: inline;
    }
  }
  /* The phone layout: one line (logo, ship, mode, live), the location under it, scrolling
     sideways if it must, and a warning on a line of its own. The rest is in More. */
  .phone.top {
    flex-wrap: wrap;
    gap: 6px 10px;
    padding: 6px 10px;
    top: calc(4px + var(--safe-top));
  }
  .phone .right {
    margin-left: auto;
  }
  .phone .right > :global(:not(.conn)) {
    display: none;
  }
  .phone .right > :global(.conn) {
    font-size: 0;
    gap: 0;
  }
  .phone .mid {
    display: flex;
    flex-direction: column;
    align-items: stretch;
    gap: 6px;
    order: 5;
    flex: 1 0 100%;
  }
  .phone .mid.mid > :global(.where) {
    display: flex;
    visibility: visible;
    overflow-x: auto;
    scrollbar-width: none;
  }
  .phone .what {
    display: inline;
  }
  /* The title bar's job when it's hidden: drag by the bar or the logo, not their text. */
  .brand > :global(*) {
    pointer-events: none;
  }
</style>
