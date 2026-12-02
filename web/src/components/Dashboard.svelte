<script lang="ts">
  import { zoomOf } from "../lib/scale";
  import type { Component } from "svelte";
  import { cubicOut } from "svelte/easing";
  import type { PanelCtx } from "../lib/context";
  import { eventPanel, eventTone } from "../lib/format";
  import { arrange, type Deck, type LayoutMode } from "../lib/layouts";
  import { PANELS, type Layout, type PanelId, type Span } from "../lib/panels";
  import DeckRail from "./DeckRail.svelte";
  import PanelFrame from "./PanelFrame.svelte";
  import EnvironmentPanel from "./panels/EnvironmentPanel.svelte";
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

  let {
    ctx,
    layout,
    mode = "grid",
    deck = "flight",
    deckPin = null,
    onPin = () => {},
    editing = false,
    spotlight = null,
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
  } = $props();

  // A fixed layout: the panels with something to show, arranged; a missing one's space
  // goes to its neighbour. Same object until what's arranged really changes.
  const fixed = $derived(mode !== "grid" && !ctx.compact);
  const aboard = $derived(!!ctx.ship || !ctx.prefs.autoHide);
  const hasWing = $derived(!!ctx.wing);
  let lastKey = "";
  let lastArr: ReturnType<typeof arrange> | null = null;
  const arrangement = $derived.by(() => {
    if (!fixed) return null;
    const key = `${mode}|${aboard}|${deck}|${hasWing}`;
    if (key === lastKey && lastArr) return lastArr;
    lastKey = key;
    lastArr = arrange(mode as "center" | "deck", {
      aboard,
      deck,
      has: (id) => (id === "wingmates" ? hasWing : PANELS[id].ship ? aboard : true),
    });
    return lastArr;
  });
  const shownSet = $derived(arrangement ? new Set(arrangement.panels) : undefined);
  const pctx = $derived(arrangement ? { ...ctx, shown: shownSet, fill: true } : ctx);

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
    mission: MissionPanel,
    events: EventsPanel,
    wingmates: WingmatesPanel,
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
        (editing || !(PANELS[s.id].ship && !inShip && ctx.prefs.autoHide)),
    );
    if (next.length === shown.length && next.every((s, i) => s === shown[i])) return shown;
    shown = next;
    return next;
  });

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

{#if arrangement}
  <div
    class="dash dash-grid fixed {mode}"
    style:grid-template-areas={arrangement.areas.map((a) => `"${a}"`).join(" ")}
    style:grid-template-rows={arrangement.rows}
  >
    {#if arrangement.rail}
      <div class="cell" style:grid-area="rail"><DeckRail {deck} pinned={deckPin} {onPin} /></div>
    {/if}
    {#each arrangement.panels as id (id)}
      {@const info = PANELS[id]}
      {@const Panel = COMPONENTS[id]}
      <div class="cell" style:grid-area={id}>
        <PanelFrame
          title={info.title}
          span={12}
          editing={false}
          lit={!editing && !!spotlight && spotlight.includes(id)}
          dim={!editing && !!spotlight && !spotlight.includes(id)}
          pulse={pulses[id] ?? null}
        >
          {#if info.ship && !ctx.ship}
            <p class="standby">Standby · not in a ship</p>
          {:else}
            <Panel ctx={pctx} />
          {/if}
        </PanelFrame>
      </div>
    {/each}
  </div>
{:else}
<div class="dash dash-grid" class:editing class:compact={ctx.compact}>
  {#each visible as slot (slot.id)}
    {@const info = PANELS[slot.id]}
    {@const Panel = COMPONENTS[slot.id]}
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
        title={info.title}
        span={slot.span}
        {editing}
        bare={slot.id === "heading"}
        lit={!editing && !!spotlight && spotlight.includes(slot.id)}
        dim={!editing && !!spotlight && !spotlight.includes(slot.id)}
        pulse={pulses[slot.id] ?? null}
        onSpan={(s) => setSpan(slot.id, s)}
        onHide={() => hide(slot.id)}
        onMove={(d) => move(slot.id, d)}
      >
        {#if info.ship && !ctx.ship}
          <p class="standby">Standby · not in a ship</p>
        {:else}
          <Panel {ctx} />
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
  /* Narrower screens: small panels grow so nothing gets cramped. */
  @container dash (max-width: 1100px) {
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
  @container dash (max-width: 640px) {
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
  /* Center stage and the Context deck: fixed areas filling the page's height (App gives
     it one); each panel's box is set, so panels lay out inside it. */
  .fixed {
    height: 100%;
    min-height: 0;
  }
  .fixed > .cell {
    min-height: 0;
    overflow: hidden;
  }
  .fixed > .cell > :global(.panel-frame) {
    min-height: 0;
  }
  .fixed > .cell > :global(.panel-frame > .body) {
    min-height: 0;
    container-type: size;
    display: flex;
    flex-direction: column;
    /* Panels are laid out to fit; on a small screen one may still run over, and then it
       scrolls inside itself rather than losing its last lines. */
    overflow-y: auto;
    scrollbar-width: thin;
  }
  /* Too narrow or too short for it: the panels stack, as Grid does on a phone. */
  @container page (max-width: 1100px) {
    .fixed {
      grid-template-areas: none !important;
      grid-template-rows: none !important;
      height: auto;
    }
    .fixed > .cell {
      grid-area: auto / 1 / auto / -1 !important;
      overflow: visible;
    }
    .fixed > .cell > :global(.panel-frame > .body) {
      container-type: inline-size;
      display: block;
    }
  }
  @media (max-height: 640px) {
    .fixed {
      grid-template-areas: none !important;
      grid-template-rows: none !important;
      height: auto;
    }
    .fixed > .cell {
      grid-area: auto / auto / auto / span 6 !important;
      overflow: visible;
    }
    .fixed > .cell > :global(.panel-frame > .body) {
      container-type: inline-size;
      display: block;
    }
  }
  .standby {
    margin: 0;
    color: var(--text-3);
    font-size: 0.85rem;
    letter-spacing: 0.04em;
  }
</style>
