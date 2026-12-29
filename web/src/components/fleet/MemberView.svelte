<script lang="ts">
  import { ease } from "../../lib/motion";
  import { modeOf } from "../../lib/mode";
  import { avatarUrl } from "../../lib/safe";
  import type { PanelCtx } from "../../lib/context";
  import { ago, destinationName, placeText, roleName } from "../../lib/format";
  import { asItCame, gameName } from "../../lib/gamenames.svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import type { Prefs } from "../../lib/prefs.svelte";
  import type { Trends } from "../../lib/trends.svelte";
  import type { MemberSummary, Snapshot, TelemetryEvent } from "../../lib/types";
  import Dashboard from "../Dashboard.svelte";
  import LocationChips from "../LocationChips.svelte";
  import StylePick from "../header/StylePick.svelte";
  import { footLine } from "./roster";
  import { provideDesign } from "../../lib/designs";
  import { applyTheme, forcedTheme, gaugesOf } from "../../lib/themes";
  import { canFill, pageSize } from "../../lib/fill.svelte";
  import { autoDeck, DeckHold, isLayout, type Deck, type LayoutMode } from "../../lib/layouts";
  import { COMBAT_HOLD_MS, inCombat, phaseOf } from "../../lib/phase";
  import { untrack } from "svelte";
  import { actionsStore } from "../../lib/actions/store.svelte";
  import ActionsPage from "../actions/ActionsPage.svelte";
  import { view } from "../../lib/remote.svelte";
  import LayoutView from "../custom/LayoutView.svelte";
  import Dialog from "./Dialog.svelte";
  import LooksOf from "./LooksOf.svelte";
  import Seg from "../settings/Seg.svelte";
  import { screenOf, shownLayout } from "../../lib/custom/model";
  import { layoutStore } from "../../lib/custom/store.svelte";
  import type { FleetConnection } from "../../lib/fleet.svelte";
  import { memberLook, pageLayout, type CardLook, type PageLook } from "../../lib/look/card";
  import { phone } from "../../lib/phone.svelte";
  import { crewRoleName } from "../../lib/actions/crew";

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
    theirs = null,
    page = null,
    wing = null,
    lookHub = null,
    mayAddLooks = false,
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
    /** How they made theirs look, when they let the fleet see it: the theme, */
    theirs?: CardLook | null;
    /** and the layout they have on. */
    page?: PageLook | null;
    /** The fleet, for your own page's parts that show it. */
    wing?: FleetConnection | null;
    /** Where to ask for copies of what they made: null, the hub whose page this is. */
    lookHub?: string | null;
    /** They can go into your own from here. */
    mayAddLooks?: boolean;
  } = $props();
  let taking = $state(false);

  // Their dashboard, filling the space beside the roster as your own does (decision 56): the
  // way they see it, where they let the fleet (decision 307.2), or in your own layout and
  // theme. The deck follows what they're doing; one you pick here holds only while you look.
  const hasTheirs = $derived(!isMe && (!!theirs?.theme || !!theirs?.page || !!page));
  const asTheirs = $derived(hasTheirs && prefs.theirView);
  // (Their words are `member.whose.<id>.label` and `.title`, looked up while drawing.)
  const WHOSE = ["theirs", "mine"] as const;
  const whose = $derived(WHOSE.map((id) => ({ id, label: t(`member.whose.${id}.label`), title: t(`member.whose.${id}.title`) })));
  let combatUntil = $state(0);
  $effect(() => {
    if (snap && inCombat(snap)) combatUntil = Date.now() + COMBAT_HOLD_MS;
  });
  const hold = new DeckHold();
  let pin = $state<Deck | null>(null);
  // `?layout=deck` in the address previews a layout, as in the cockpit.
  const previewLayout = new URLSearchParams(location.search).get("layout");
  const inLayout = $derived(pageLayout(prefs, isMe, theirs, page));
  const mode0 = $derived<LayoutMode>(isLayout(previewLayout) ? previewLayout : inLayout.mode);
  const deck = $derived<Deck>(pin ?? hold.next(autoDeck(phaseOf(snap, combatUntil, now), inLiveOp), now));
  // Theirs, or yours: a layout somebody made, for this kind of screen. Its buttons work on
  // your own ship only.
  const custom = $derived.by(() => {
    if (mode0 !== "custom") return null;
    const screen = screenOf(pageSize().w, pageSize().h, phone.on);
    return asTheirs && page ? shownLayout(page.layouts, page.custom, screen, deck) : shownLayout(layoutStore.all, prefs.custom, screen, deck);
  });
  // They have one of their own on, and none for this kind of screen.
  const note = $derived(inLayout.note ?? (asTheirs && mode0 === "custom" && !custom ? "standard" : null));
  const layoutMode = $derived<Exclude<LayoutMode, "custom">>(mode0 === "custom" ? "center" : mode0);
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
    const own = memberLook(prefs, shipClass, asTheirs ? theirs : null);
    return { theme: forced.theme ?? own.theme, design: forced.design ?? own.design };
  });
  provideDesign(() => pane.design, () => gaugesOf(pane.theme, pane.design));
  $effect(() => {
    if (el) applyTheme(el, pane.theme, forced.scheme ?? prefs.scheme, pane.design);
  });
  const ctx = $derived<PanelCtx | null>(
    snap ? { snap, ship, events, trends, prefs, now, who: isMe ? undefined : member.name, shares: member.shares, wing: isMe ? wing : null } : null,
  );
  const loc = $derived(snap?.location ?? null);
  // Your own game's names in its language, on this PC's pages (decision 376.1); another
  // member's as their PC sent them.
  const named = $derived(isMe ? gameName : asItCame);
  const place = $derived(
    placeText(loc, { locomotion: snap?.status?.locomotion, landed: ship?.landed, quantum: ship?.flight.quantum }, named),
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
  const noButtons = $derived(!isMe ? t("member.buttons.only", { name: member.name }) : canAct ? null : onDevice ? t("member.buttons.off_device") : t("member.buttons.not_playing"));

  const where = $derived.by(() => {
    if (member.presence === "offline") return member.last_seen ? t("member.where.offline_seen", { ago: ago(member.last_seen, now) }) : t("presence.offline");
    if (member.presence === "stale") return t("presence.stale");
    if (member.presence === "idle") return t("member.where.idle");
    if (ship) return snap?.status?.role ? t("roster.line.ship_role", { ship: named(ship.model), role: roleName(snap.status.role) }) : named(ship.model);
    return footLine({ ...member, locomotion: snap?.status?.locomotion ?? member.locomotion }, nameOf);
  });
  // (Whether it's quantum travel is asked of the ship, never of the chip's own word.)
  const quantum = $derived(!!ship?.flight.quantum);
  // The chip's mode as an id (its class), and its word.
  const mode = $derived(quantum ? "qt" : ship?.powered === false ? null : (modeOf(ship)?.toLowerCase() as "nav" | "scm" | "stealth" | undefined) ?? null);
  const modeText = $derived(mode === null ? null : mode === "stealth" ? t("member.mode.stealth") : t(`mode.${mode}`));
</script>

<div class="member" in:ease|global class:fill={filling && !!ctx && !custom?.scroll} bind:this={el}>
  <header>
    <button class="back tap" onclick={onClose} title={t("member.back.title")}>
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M10 3 5 8l5 5" /></svg>
      <span>{t("member.back.label")}</span>
    </button>
    {#if avatarUrl(member.avatar)}<img src={avatarUrl(member.avatar)} alt="" referrerpolicy="no-referrer" />{/if}
    <div class="who">
      <b class="display">{member.name}{#if isMe}<em>{t("member.you")}</em>{/if}</b>
      <!-- Beside it, when this isn't the layout they see, and why: a line it needs anyway. -->
      <small class="p-{member.presence}">{where}{#if ctx && note}<span class="inlayout"> · <span title={t(`member.layout.${note}.title`, { name: member.name })}>{t(`member.layout.${note}.label`)}</span></span>{/if}</small>
    </div>
    {#if loc}<LocationChips {loc} {place} sameServer={same} {named} />{/if}
    {#if canAct}
      <button
        class="acts tap"
        onclick={() => (actionsOpen = true)}
        title={isMe ? t("member.actions.title_own") : t("member.actions.title_crew", { name: member.name })}
      >
        {isMe ? t("member.actions.button") : t("member.actions.button_crew", { role: crewRoleName(crewRole) ?? t("member.actions.crew") })}
      </button>
    {/if}
    {#if crewRole && onDevice && member.presence === "live"}
      <small class="crewhint">{t("member.actions.crew_hint")}</small>
    {/if}
    {#if mode}
      <span class="mode {mode}" title={quantum && loc?.route?.destination ? t("topbar.quantum_to", { destination: destinationName(named(loc.route.destination)) }) : undefined}
        >{modeText}{#if quantum && loc?.route?.destination}<small>{destinationName(named(loc.route.destination))}</small>{/if}</span
      >
    {/if}
    {#if !isMe && theirs?.save}
      <button type="button" class="hd-btn" onclick={() => (taking = true)}>{t("member.save_copy")}</button>
    {/if}
    {#if hasTheirs}
      <span class="whose"><Seg label={t("member.whose.pick")} options={whose} value={prefs.theirView ? "theirs" : "mine"} onchange={(w) => (prefs.theirView = w === "theirs")} /></span>
    {/if}
    {#if ctx && !custom && layoutMode === "deck"}
      <!-- Their deck follows what they're doing; one you pick holds while you look. -->
      <span class="deckpick"><StylePick {deck} pinned={pin} onPin={(d) => (pin = d)} align="right" /></span>
    {/if}
  </header>

  {#if ctx && custom}
    <div class="made" class:scroll={custom.scroll}>{#key custom.id}<LayoutView layout={custom} {ctx} off={noButtons} />{/key}</div>
  {:else if ctx}
    <Dashboard
      {ctx}
      layout={inLayout.grid}
      mode={layoutMode}
      {deck}
      fillScreen={filling}
    />
  {:else}
    <section class="none panel-frame">
      <h2>{t("member.none.title", { presence: member.presence })}</h2>
      <p>{t("member.none.text", { presence: member.presence, name: member.name })}</p>
    </section>
  {/if}
</div>

{#if actionsOpen}
  <div class="actions-sheet">
    <ActionsPage {snap} back={member.name} onBack={() => (actionsOpen = false)} />
  </div>
{/if}

{#if taking && theirs}
  <Dialog title={t("member.looks.title", { name: member.name })} onClose={() => (taking = false)}>
    <div class="set-page"><LooksOf {member} look={theirs} hub={lookHub} {prefs} scheme={forced.scheme ?? prefs.scheme} mayAdd={mayAddLooks} before={() => (taking = false)} /></div>
    {#snippet footer()}<button type="button" class="set-btn" onclick={() => (taking = false)}>{t("kit.done")}</button>{/snippet}
  </Dialog>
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
  .whose {
    flex: none;
  }
  .who small:has(.inlayout) {
    white-space: normal;
  }
  .inlayout > span {
    white-space: nowrap;
  }
  /* A layout somebody made fills what's there: beside the roster, or on a phone or a tablet
     what the screen has left under the header. */
  .made {
    min-width: 0;
    min-height: 0;
    padding: calc(var(--gap) / 2) 0;
  }
  .member:not(.fill) > .made:not(.scroll) {
    height: calc(100dvh / var(--z, 1) - var(--safe-top) - var(--safe-bottom) - var(--phone-nav-h, 0px) - 150px);
    min-height: 260px;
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
