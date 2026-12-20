<script lang="ts">
  import { FILL_MIN_W, pageSize } from "../lib/fill.svelte";
  import { zoomOf } from "../lib/scale";
  import type { Component } from "svelte";
  import { cubicOut } from "svelte/easing";
  import type { PanelCtx } from "../lib/context";
  import { eventPanel, eventTone } from "../lib/format";
  import { arrange, type Deck, type LayoutMode } from "../lib/layouts";
  import { gridRows, PANELS, standsBy, type Layout, type PanelId, type Span } from "../lib/panels";
  import DeckRail from "./DeckRail.svelte";
  import PanelFrame from "./PanelFrame.svelte";
  import EnvironmentPanel from "./panels/EnvironmentPanel.svelte";
  import PerformancePanel from "./panels/PerformancePanel.svelte";
  import EventsPanel from "./panels/EventsPanel.svelte";
  import FlightPanel from "./panels/FlightPanel.svelte";
  import FuelPanel from "./panels/FuelPanel.svelte";
  import HeadingPanel from "./panels/HeadingPanel.svelte";
  import MissionPanel from "./panels/MissionPanel.svelte";
  import PowerPanel from "./panels/PowerPanel.svelte";
  import ShipPanel from "./panels/ShipPanel.svelte";
  import ShipStatusPanel from "./panels/ShipStatusPanel.svelte";
  import TrendsPanel from "./panels/TrendsPanel.svelte";
  import VitalsPanel from "./panels/VitalsPanel.svelte";
  import WarningsPanel from "./panels/WarningsPanel.svelte";
  import WeaponsPanel from "./panels/WeaponsPanel.svelte";
  import WingmatesPanel from "./panels/WingmatesPanel.svelte";
  import OpPanel from "./panels/OpPanel.svelte";
  import { hasBrief } from "../lib/brief";
  import { myOp } from "../lib/command";
  import { openOpTab } from "../lib/optab";
  import ActionsPanel from "./panels/ActionsPanel.svelte";

  let {
    ctx,
    layout,
    mode = "grid",
    deck = "flight",
    deckPin = null,
    onPin = () => {},
    editing = false,
    spotlight = null,
    fillScreen = false,
  }: {
    ctx: PanelCtx;
    /** Grid's arrangement. */
    layout: Layout;
    /** Center stage and the Context deck are fixed arrangements (lib/layouts). */
    mode?: LayoutMode;
    /** The Context deck: the deck showing, the pinned one, and pinning. */
    deck?: Deck;
    deckPin?: Deck | null;
    onPin?: (d: Deck | null) => void;
    editing?: boolean;
    /** Spotlight: the panels that matter in this flight phase (the rest dim). */
    spotlight?: PanelId[] | null;
    /** Fill the height the page gives it, every panel in a set box (the cockpit, when the
     * page is big enough: lib/fill). Otherwise panels take their natural heights. */
    fillScreen?: boolean;
  } = $props();

  // A fixed layout: the panels with something to show, arranged; a missing one's space
  // goes to its neighbour. Same object until what's arranged really changes.
  const fixed = $derived(mode !== "grid" && !ctx.compact);
  const aboard = $derived(!!ctx.ship || !ctx.prefs.autoHide);
  // Game.log alone (the game isn't serving telemetry): panels that need the stream hide
  // or stand by, as ship panels do on foot.
  const logOnly = $derived(!!ctx.snap.status?.log_only);
  const hasWing = $derived(!!ctx.wing);
  // On a live op, the Wingmates slot is the Op panel (decision 260.1): what needs you now.
  const opMe = $derived(ctx.wing?.me?.id ?? null);
  const liveOp = $derived.by(() => {
    if (!opMe || !ctx.wing) return null;
    const o = myOp(ctx.wing.ops, opMe, Date.now());
    return hasBrief(o, opMe) ? o : null;
  });
  const commandsLive = $derived(!!liveOp && (liveOp.commander === opMe || liveOp.deputy === opMe));
  const panelOf = (id: PanelId) => (id === "wingmates" && liveOp ? OpPanel : COMPONENTS[id]);
  const titleOf = (id: PanelId) => (id === "wingmates" && liveOp ? "Op" : PANELS[id].title);
  // Where the panels stack (a phone, a small window), the Op panel comes right after the
  // dashboard's own readings, ahead of the contract, activity and the rest.
  const DASH = new Set<PanelId>(["heading", "flight", "ship", "warnings", "status", "trends", "fuel", "power", "weapons", "vitals", "environment"]);
  function opAfterDash<T>(list: T[], idOf: (x: T) => PanelId): T[] {
    const at = list.findIndex((x) => idOf(x) === "wingmates");
    if (at < 0) return list;
    const rest = list.filter((_, i) => i !== at);
    let last = -1;
    rest.forEach((x, i) => {
      if (DASH.has(idOf(x))) last = i;
    });
    if (last + 1 === at) return list;
    return [...rest.slice(0, last + 1), list[at], ...rest.slice(last + 1)];
  }
  let lastKey = "";
  let lastArr: ReturnType<typeof arrange> | null = null;
  const arrangement = $derived.by(() => {
    if (!fixed) return null;
    const key = `${mode}|${aboard}|${deck}|${hasWing}|${logOnly}`;
    if (key === lastKey && lastArr) return lastArr;
    lastKey = key;
    lastArr = arrange(mode as "center" | "deck", {
      aboard,
      deck,
      has: (id) =>
        id === "wingmates" ? hasWing : PANELS[id].ship ? aboard : !(logOnly && PANELS[id].stream && ctx.prefs.autoHide),
    });
    return lastArr;
  });
  const shownSet = $derived(arrangement ? new Set(arrangement.panels) : undefined);
  const fixedPanels = $derived(
    arrangement ? (liveOp && !(fillScreen && !ctx.compact) ? opAfterDash(arrangement.panels, (id) => id) : arrangement.panels) : [],
  );
  // Every layout but Compact fills the screen: each panel gets a set box (lib/fit). A page
  // too small for that stacks the panels instead: one column, or two on a wide, short one.
  const filling = $derived(fillScreen && !ctx.compact);
  const stackCols = $derived(pageSize().w > FILL_MIN_W ? 2 : 1);
  const pctx = $derived(
    arrangement ? { ...ctx, shown: shownSet, fill: filling } : filling ? { ...ctx, fill: true } : ctx,
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const COMPONENTS: Record<PanelId, Component<{ ctx: any }>> = {
    heading: HeadingPanel,
    flight: FlightPanel,
    ship: ShipPanel,
    warnings: WarningsPanel,
    status: ShipStatusPanel,
    trends: TrendsPanel,
    fuel: FuelPanel,
    power: PowerPanel,
    weapons: WeaponsPanel,
    vitals: VitalsPanel,
    environment: EnvironmentPanel,
    performance: PerformancePanel,
    mission: MissionPanel,
    events: EventsPanel,
    wingmates: WingmatesPanel,
    actions: ActionsPanel,
  };

  // The same array until the set of panels really changes. A new one every frame (ctx.ship
  // is a new object each snapshot) made Svelte re-measure and restart the slide animation
  // 17 times a second, so a 220 ms move crept on for seconds after sitting down.
  let shown: Layout = [];
  const visible = $derived.by(() => {
    const inShip = !!ctx.ship;
    const next = layout.filter(
      (s) =>
        !s.hidden &&
        !(s.id === "wingmates" && ctx.wing === undefined) && // the hub's pages: not yours to show
        !(s.id === "wingmates" && ctx.wing === null && !editing) && // not in a fleet: nothing to show
        (editing || !(standsBy(s.id, inShip, logOnly) && ctx.prefs.autoHide)),
    );
    if (next.length === shown.length && next.every((s, i) => s === shown[i])) return shown;
    shown = next;
    return next;
  });

  const stackedOrder = $derived(liveOp && !filling && !editing ? opAfterDash(visible, (s) => s.id) : visible);

  // No holes: a row that doesn't reach the edge (a panel hidden on foot, Wingmates with no
  // fleet) widens its last panel to fill it. Not while arranging, so spans stay as set.
  const fill = $derived.by(() => {
    const out = new Map<PanelId, number>();
    if (editing) return out;
    let used = 0;
    let row: typeof visible = [];
    const close = () => {
      const last = row[row.length - 1];
      if (last && used < 12) out.set(last.id, last.span + (12 - used));
      row = [];
      used = 0;
    };
    for (const slot of visible) {
      if (used + slot.span > 12) close();
      row.push(slot);
      used += slot.span;
    }
    close();
    return out;
  });

  // Grid fills the screen too: its rows as laid out, each the height its tallest panel likes.
  const rowsTemplate = $derived(
    gridRows(visible.map((s) => ({ id: s.id, span: fill.get(s.id) ?? s.span })))
      .map((r) => `minmax(0, ${r.height}fr)`)
      .join(" "),
  );

  /** Slide panels to their new places; no scaling (it stretches the text mid-move). */
  function slide(node: Element, { from, to }: { from: DOMRect; to: DOMRect }) {
    const z = zoomOf(node); // the rects are on-screen; the transform is in layout px
    const dx = (from.left - to.left) / z;
    const dy = (from.top - to.top) / z;
    if (!dx && !dy) return { duration: 0 };
    return {
      duration: 220,
      easing: cubicOut,
      css: (_t: number, u: number) => `transform: translate(${u * dx}px, ${u * dy}px)`,
    };
  }

  // Flash the panel an event is about.
  let pulses = $state<Partial<Record<PanelId, { n: number; tone: string }>>>({});
  let lastEvent: unknown = null;
  let primed = false;
  $effect(() => {
    const e = ctx.events[0];
    if (e === lastEvent) return;
    lastEvent = e;
    if (!primed) {
      primed = true; // don't flash for history loaded on connect
      return;
    }
    const id = e ? (eventPanel(e.kind) as PanelId | null) : null;
    if (e && id) pulses[id] = { n: (pulses[id]?.n ?? 0) + 1, tone: eventTone(e.kind, e.data) };
  });

  // -- editing

  function setSpan(id: PanelId, span: Span) {
    const slot = layout.find((s) => s.id === id);
    if (slot) slot.span = span;
  }
  function hide(id: PanelId) {
    const slot = layout.find((s) => s.id === id);
    if (slot) slot.hidden = true;
  }
  function move(id: PanelId, dir: -1 | 1) {
    const order = layout.filter((s) => !s.hidden);
    const i = order.findIndex((s) => s.id === id);
    const other = order[i + dir];
    if (!other) return;
    const a = layout.findIndex((s) => s.id === id);
    const b = layout.findIndex((s) => s.id === other.id);
    [layout[a], layout[b]] = [layout[b], layout[a]];
  }

  let dragging = $state<PanelId | null>(null);
  let lastTarget: PanelId | null = null;
  function dragOver(e: DragEvent, target: PanelId) {
    if (!dragging) return;
    e.preventDefault();
    if (target === dragging || target === lastTarget) return;
    lastTarget = target;
    const from = layout.findIndex((s) => s.id === dragging);
    const to = layout.findIndex((s) => s.id === target);
    const [slot] = layout.splice(from, 1);
    layout.splice(to, 0, slot);
  }
</script>

{#snippet opLink()}
  <button class="set-btn small tap op-link" onclick={openOpTab} title="Open {commandsLive ? "the op's teams" : 'your team'} on the op's tab">{commandsLive ? "Teams" : "Your team"} ›</button>
{/snippet}

{#if arrangement}
  <div
    class="dash dash-grid fixed {mode}"
    class:aboard
    class:stacked={!filling}
    class:two={stackCols === 2}
    style:grid-template-areas={filling ? arrangement.areas.map((a) => `"${a}"`).join(" ") : null}
    style:grid-template-rows={filling ? arrangement.rows : null}
  >
    {#if arrangement.rail}
      <div class="cell" style:grid-area={filling ? "rail" : null}><DeckRail {deck} pinned={deckPin} {onPin} /></div>
    {/if}
    {#each fixedPanels as id (id)}
      {@const Panel = panelOf(id)}
      <div class="cell" style:grid-area={filling ? id : null}>
        <PanelFrame
          title={titleOf(id)}
          head={id === "wingmates" && liveOp ? opLink : undefined}
          span={12}
          editing={false}
          fit={filling}
          lit={!editing && !!spotlight && spotlight.includes(id)}
          dim={!editing && !!spotlight && !spotlight.includes(id)}
          pulse={pulses[id] ?? null}
        >
          {#if standsBy(id, !!ctx.ship, logOnly)}
            <p class="standby">Standby · {logOnly ? "no telemetry from the game" : "not in a ship"}</p>
          {:else}
            <Panel ctx={pctx} />
          {/if}
        </PanelFrame>
      </div>
    {/each}
  </div>
{:else}
<div
  class="dash dash-grid"
  class:editing
  class:compact={ctx.compact}
  class:filling
  style:grid-template-rows={filling ? rowsTemplate : null}
>
  {#each stackedOrder as slot (slot.id)}
    {@const Panel = panelOf(slot.id)}
    <div
      class="cell s{fill.get(slot.id) ?? slot.span}"
      class:dragging={dragging === slot.id}
      animate:slide
      draggable={editing}
      ondragstart={(e) => {
        dragging = slot.id;
        lastTarget = null;
        e.dataTransfer?.setData("text/plain", slot.id);
      }}
      ondragover={(e) => dragOver(e, slot.id)}
      ondragend={() => (dragging = null)}
      role="listitem"
    >
      <PanelFrame
        title={titleOf(slot.id)}
        head={slot.id === "wingmates" && liveOp && !editing ? opLink : undefined}
        span={slot.span}
        {editing}
        fit={filling}
        bare={slot.id === "heading"}
        lit={!editing && !!spotlight && spotlight.includes(slot.id)}
        dim={!editing && !!spotlight && !spotlight.includes(slot.id)}
        pulse={pulses[slot.id] ?? null}
        onSpan={(s) => setSpan(slot.id, s)}
        onHide={() => hide(slot.id)}
        onMove={(d) => move(slot.id, d)}
      >
        {#if standsBy(slot.id, !!ctx.ship, logOnly)}
          <p class="standby">Standby · {logOnly ? "no telemetry from the game" : "not in a ship"}</p>
        {:else}
          <Panel ctx={pctx} />
        {/if}
      </PanelFrame>
    </div>
  {/each}
</div>
{/if}

<style>
  .dash {
    container: dash / inline-size;
    display: grid;
    grid-template-columns: repeat(12, minmax(0, 1fr));
    gap: var(--gap);
    align-items: stretch;
  }
  .cell {
    min-width: 0;
  }
  .s3 {
    grid-column: span 3;
  }
  .s4 {
    grid-column: span 4;
  }
  .s6 {
    grid-column: span 6;
  }
  .s8 {
    grid-column: span 8;
  }
  .s12 {
    grid-column: span 12;
  }
  .s5 {
    grid-column: span 5;
  }
  .s7 {
    grid-column: span 7;
  }
  .s9 {
    grid-column: span 9;
  }
  .s10 {
    grid-column: span 10;
  }
  .s11 {
    grid-column: span 11;
  }
  /* Center stage, the Context deck and Grid fill the screen: the dashboard takes the
     height App gives it, and each panel's box is set, so panels lay out inside it and
     never scroll (PanelFrame's fit). */
  .fixed:not(.stacked),
  .filling {
    height: 100%;
    min-height: 0;
  }
  /* Center stage in a ship on a mid-size window: the side columns keep about 350 px, so
     Power's pills and Vitals' rings stay full size, taken from Flight, whose dial is bound
     by the height there anyway. On a big screen they're the usual quarter. */
  .fixed.center.aboard:not(.stacked) {
    --side: calc((clamp(25%, 350px, 30%) - 2 * var(--gap)) / 3);
    grid-template-columns: repeat(3, var(--side)) repeat(6, minmax(0, 1fr)) repeat(3, var(--side));
  }
  .fixed:not(.stacked) > .cell,
  .filling > .cell {
    min-height: 0;
    overflow: hidden;
  }
  .fixed:not(.stacked) > .cell > :global(.panel-frame),
  .filling > .cell > :global(.panel-frame) {
    min-height: 0;
  }
  /* Too small to fill (a phone, a small tablet; lib/fill): the panels stack and the page
     scrolls, the one place it does. */
  .fixed.stacked > .cell {
    grid-column: 1 / -1;
  }
  .fixed.stacked.two > .cell {
    grid-column: span 6;
  }
  @container page (max-width: 900px) {
    .dash:not(.compact) > .s3,
    .dash:not(.compact) > .s4,
    .dash:not(.compact) > .s5,
    .dash:not(.compact) > .s7 {
      grid-column: span 6;
    }
    .dash:not(.compact) > .s8,
    .dash:not(.compact) > .s9,
    .dash:not(.compact) > .s10,
    .dash:not(.compact) > .s11 {
      grid-column: span 12;
    }
  }
  @container page (max-width: 640px) {
    .dash:not(.compact) > .cell {
      grid-column: span 12;
    }
  }
  @container dash (max-width: 360px) {
    .cell {
      grid-column: span 12;
    }
  }
  .dragging {
    opacity: 0.4;
  }
  .standby {
    margin: 0;
    color: var(--text-3);
    font-size: 0.85rem;
    letter-spacing: 0.04em;
  }
</style>
