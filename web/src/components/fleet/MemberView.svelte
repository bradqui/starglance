<script lang="ts">
  import { ease } from "../../lib/motion";
  import { modeOf } from "../../lib/mode";
  import { avatarUrl } from "../../lib/safe";
  import type { PanelCtx } from "../../lib/context";
  import { ago, placeText, ROLE_NAMES } from "../../lib/format";
  import type { Prefs } from "../../lib/prefs.svelte";
  import type { Trends } from "../../lib/trends.svelte";
  import type { MemberSummary, Snapshot, TelemetryEvent } from "../../lib/types";
  import Dashboard from "../Dashboard.svelte";
  import LocationChips from "../LocationChips.svelte";
  import StylePick from "../header/StylePick.svelte";
  import { footLine } from "./roster";
  import { provideDesign } from "../../lib/designs";
  import { applyTheme, forcedTheme, gaugesOf, resolveLook } from "../../lib/themes";
  import { canFill, pageSize } from "../../lib/fill.svelte";
  import { autoDeck, DeckHold, isLayout, type Deck, type LayoutMode } from "../../lib/layouts";
  import { COMBAT_HOLD_MS, inCombat, phaseOf } from "../../lib/phase";
  import { untrack } from "svelte";
  import { actionsStore } from "../../lib/actions/store.svelte";
  import ActionsPage from "../actions/ActionsPage.svelte";
  import { view } from "../../lib/remote.svelte";
  import { ROLE_NAMES as CREW_ROLES, type CrewRole } from "../../lib/actions/crew";

  let {
    member,
    snap,
    events,
    trends,
    prefs,
    now,
    myShard,
    isMe,
    crewRole = null,
    local = null,
    onClose,
    nameOf = () => undefined,
    inLiveOp = false,
  }: {
    member: MemberSummary;
    snap: Snapshot | null;
    events: TelemetryEvent[];
    trends: Trends;
    prefs: Prefs;
    now: number;
    myShard: string | null;
    isMe: boolean;
    /** You're crew on this ship: the role its pilot granted you (spec decision 65). */
    crewRole?: string | null;
    /** In the app or on a paired device (the board inside the cockpit), with that fleet's
     * hub: Actions go through this PC, not straight to the hub (spec decision 66). */
    local?: { hub: string | null } | null;
    onClose: () => void;
    /** A member's display name by id (whose ship they're aboard). */
    nameOf?: (id: string) => string | undefined;
    /** They're on a live op (the Context deck shows Ops). */
    inLiveOp?: boolean;
  } = $props();

  // Their dashboard in your layout (Center stage, Grid or the Context deck), filling the
  // space beside the roster as your own does (decision 56). The deck follows what they're
  // doing; a deck you pin here holds only while you look.
  let combatUntil = $state(0);
  $effect(() => {
    if (snap && inCombat(snap)) combatUntil = Date.now() + COMBAT_HOLD_MS;
  });
  const hold = new DeckHold();
  let pin = $state<Deck | null>(null);
  // `?layout=deck` in the address previews a layout, as in the cockpit.
  const previewLayout = new URLSearchParams(location.search).get("layout");
  // (Your own custom layouts are for your own cockpit: they'd put your buttons on their ship.)
  const layoutMode = $derived.by<Exclude<LayoutMode, "custom">>(() => {
    const l = isLayout(previewLayout) ? previewLayout : prefs.layout;
    return l === "custom" ? "center" : l;
  });
  const deck = $derived<Deck>(pin ?? hold.next(autoDeck(phaseOf(snap, combatUntil, now), inLiveOp), now));
  // The roster takes 320 px: below this the page is a phone's, and the member stacks.
  const filling = $derived(canFill() && pageSize().w > 1100);

  const ship = $derived(snap?.ship ?? null);
  // Their panel wears their ship's maker and its design (Follow the ship), else yours.
  let el: HTMLDivElement;
  // A preview in the address (?theme=, ?design=, ?scheme=) shows here too.
  const forced = forcedTheme();
  // By the ship's class, not the snapshot: the look changes when the ship does, not ten
  // times a second.
  const shipClass = $derived(ship?.class);
  const pane = $derived.by(() => {
    const own = resolveLook(prefs, shipClass);
    return { theme: forced.theme ?? own.theme, design: forced.design ?? own.design };
  });
  provideDesign(() => pane.design, () => gaugesOf(pane.theme, pane.design));
  $effect(() => {
    if (el) applyTheme(el, pane.theme, forced.scheme ?? prefs.scheme, pane.design);
  });
  const ctx = $derived<PanelCtx | null>(
    snap ? { snap, ship, events, trends, prefs, compact: false, now, who: isMe ? undefined : member.name } : null,
  );
  const loc = $derived(snap?.location ?? null);
  const place = $derived(
    placeText(loc, { locomotion: snap?.status?.locomotion, landed: ship?.landed, quantum: ship?.flight.quantum }),
  );
  const same = $derived(!isMe && !!myShard && loc?.shard === myShard);
  // Your own ship's Actions, through the hub to your PC that's playing (spec decision 64),
  // or, as crew, what its pilot granted you (decision 65).
  let actionsOpen = $state(false);
  // On a paired phone or tablet (Show on other devices): your own Actions if the PC lets
  // this device use them; crew Actions only with Full control (spec decision 68), else
  // from the fleet page.
  const onDevice = $derived(!!local && view.remote && !view.full);
  const canAct = $derived(
    member.presence === "live" && (isMe ? !onDevice || view.actions : !!crewRole && !onDevice),
  );
  // Whose Actions, by who is open and how we reach them: nothing else. The store reads and
  // writes its own state as it switches, which mustn't count as a reason to switch again
  // (it did: this ran, and asked the hub, for as long as your own member was open).
  const memberId = $derived(member.id);
  const viaHub = $derived(local ? local.hub : undefined);
  $effect(() => {
    if (!canAct) return;
    const id = memberId;
    const me = isMe;
    const hub = viaHub;
    untrack(() => {
      if (hub === undefined) actionsStore.useHub(id); // the fleet page: through the hub
      else if (me) actionsStore.useAgent(); // the app: your own ship is this PC
      else actionsStore.useRelay(id, hub); // the app: a crew ship, via the hub
      void actionsStore.load();
    });
    // Leaving: the store is shared, so the cockpit's own buttons get their PC back.
    return () => untrack(() => actionsStore.useAgent(hub !== undefined));
  });
  $effect(() => {
    if (!canAct) actionsOpen = false;
  });

  const where = $derived.by(() => {
    if (member.presence === "offline") return member.last_seen ? `Offline · seen ${ago(member.last_seen, now)}` : "Offline";
    if (member.presence === "stale") return "Connection lost";
    if (member.presence === "idle") return "Agent running · not in game";
    if (ship) return `${ship.model}${snap?.status?.role ? ` · ${ROLE_NAMES[snap.status.role]}` : ""}`;
    return footLine({ ...member, locomotion: snap?.status?.locomotion ?? member.locomotion }, nameOf);
  });
  const mode = $derived(
    ship?.flight.quantum ? "QT" : ship?.powered === false ? null : modeOf(ship),
  );
</script>

<div class="member" in:ease|global class:fill={filling && !!ctx} bind:this={el}>
  <header>
    <button class="back tap" onclick={onClose} title="Back to the fleet (Esc)">
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M10 3 5 8l5 5" /></svg>
      <span>Fleet</span>
    </button>
    {#if avatarUrl(member.avatar)}<img src={avatarUrl(member.avatar)} alt="" referrerpolicy="no-referrer" />{/if}
    <div class="who">
      <b class="display">{member.name}{#if isMe}<em>you</em>{/if}</b>
      <small class="p-{member.presence}">{where}</small>
    </div>
    {#if loc}<LocationChips {loc} {place} sameServer={same} />{/if}
    {#if canAct}
      <button
        class="acts tap"
        onclick={() => (actionsOpen = true)}
        title={isMe ? "Use Actions on your ship" : `Use the Actions ${member.name} granted you`}
      >
        {isMe ? "Actions" : `Actions · ${CREW_ROLES[crewRole as CrewRole] ?? "Crew"}`}
      </button>
    {/if}
    {#if crewRole && onDevice && member.presence === "live"}
      <small class="crewhint">Crew Actions: open your fleet's page</small>
    {/if}
    {#if mode}
      <span class="mode {mode.toLowerCase()}" title={mode === "QT" && loc?.route?.destination ? `Quantum to ${loc.route.destination}` : undefined}
        >{mode}{#if mode === "QT" && loc?.route?.destination}<small>{loc.route.destination}</small>{/if}</span
      >
    {/if}
    {#if ctx && layoutMode === "deck"}
      <!-- Their deck follows what they're doing; one you pick holds while you look. -->
      <span class="deckpick"><StylePick {deck} pinned={pin} onPin={(d) => (pin = d)} align="right" /></span>
    {/if}
  </header>

  {#if ctx}
    <Dashboard
      {ctx}
      layout={prefs.full}
      mode={layoutMode}
      {deck}
      fillScreen={filling}
    />
  {:else}
    <section class="none panel-frame">
      <h2>{member.presence === "offline" ? "Offline" : member.presence === "idle" ? "Not in game" : "Waiting for telemetry"}</h2>
      <p>
        {#if member.presence === "offline"}
          {member.name} isn't running the agent right now.
        {:else if member.presence === "idle"}
          {member.name}'s agent is running; their telemetry appears here once they load into the game.
        {:else}
          Their next update will show here.
        {/if}
      </p>
    </section>
  {/if}
</div>

{#if actionsOpen}
  <div class="actions-sheet">
    <ActionsPage {snap} back={member.name} onBack={() => (actionsOpen = false)} />
  </div>
{/if}

<style>
  .acts {
    margin-left: auto;
    flex: none;
    padding: 4px 12px;
    border: 1px solid var(--accent);
    border-radius: var(--radius-sm);
    background: color-mix(in srgb, var(--accent) 14%, var(--panel));
    color: var(--text);
    font: inherit;
    font-size: 0.82rem;
    font-weight: 700;
    cursor: pointer;
  }
  .crewhint {
    margin-left: auto;
    color: var(--text-3);
    font-size: 0.76rem;
  }
  .acts + .mode {
    margin-left: 0;
  }
  .deckpick {
    margin-left: auto;
  }
  .mode + .deckpick {
    margin-left: 0;
  }
  .actions-sheet {
    position: fixed;
    inset: 0;
    z-index: 45;
    background: var(--bg);
  }
  .member {
    background: var(--bg);
    color: var(--text);
    font-family: var(--font);
    border-radius: var(--radius);
    padding: 6px;
    display: grid;
    gap: var(--gap);
    align-content: start;
    min-width: 0;
  }
  .member.fill {
    height: 100%;
    grid-template-rows: auto minmax(0, 1fr);
    align-content: stretch;
  }
  header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 10px;
    padding: 6px 10px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
    min-width: 0;
  }
  .back {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    height: 26px;
    padding: 0 9px 0 5px;
    font-size: 0.74rem;
    font-weight: 700;
    letter-spacing: var(--label-spacing);
    text-transform: var(--label-case);
    color: var(--text-2);
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    cursor: pointer;
    flex: none;
  }
  .back svg {
    width: 14px;
    height: 14px;
    fill: none;
    stroke: currentColor;
    stroke-width: 2;
  }
  .back:focus-visible {
    border-color: var(--accent);
    color: var(--text);
  }
  @media (hover: hover) {
    .back:hover {
      border-color: var(--accent);
      color: var(--text);
    }
  }
  img {
    width: 28px;
    height: 28px;
    border-radius: var(--radius-sm);
    flex: none;
  }
  .who {
    display: grid;
    min-width: 0;
    flex: 1 1 120px;
    line-height: 1.2;
  }
  .who b {
    font-size: 1.05rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .who em {
    font-style: normal;
    font-size: 0.6rem;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--accent);
    border: 1px solid currentColor;
    border-radius: var(--radius-sm);
    padding: 0 4px;
    margin-left: 7px;
    vertical-align: 2px;
  }
  .who small {
    color: var(--text-2);
    font-size: 0.78rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .who .p-offline,
  .who .p-stale {
    color: var(--warn);
  }
  .mode {
    margin-left: auto;
    display: inline-flex;
    align-items: center;
    gap: 7px;
    font-family: var(--mono);
    font-weight: 800;
    letter-spacing: 0.12em;
    font-size: 0.82rem;
    padding: 3px 9px;
    border-radius: var(--radius-sm);
    border: 1px solid currentColor;
    flex: none;
  }
  .mode small {
    font-family: var(--font);
    letter-spacing: 0.02em;
    font-weight: 650;
    font-size: 0.74rem;
  }
  .mode.scm {
    color: var(--scm);
    background: color-mix(in srgb, var(--scm) 12%, transparent);
  }
  .mode.nav,
  .mode.qt {
    color: var(--nav);
    background: color-mix(in srgb, var(--nav) 14%, transparent);
  }
  .mode.qt {
    animation: pulse var(--going) ease-in-out infinite;
  }
  .none {
    padding: 48px 24px;
    text-align: center;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
  }
  .none h2 {
    margin: 0 0 6px;
    font-size: 1.2rem;
  }
  .none p {
    margin: 0 auto;
    color: var(--text-2);
    max-width: 46ch;
  }
</style>
