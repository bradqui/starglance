<script lang="ts">
  import { ease, shift } from "../lib/motion";
  import { FILL_MIN_W, pageSize } from "../lib/fill.svelte";
  import type { PanelCtx } from "../lib/context";
  import { eventPanel, eventTone } from "../lib/format";
  import { arrange, type Deck, type FixedLayout } from "../lib/layouts";
  import { t } from "../lib/lang/lang.svelte";
  import { gridRows, PANELS, standsBy, type Layout, type PanelId, type Span } from "../lib/panels";
  import PanelFrame from "./PanelFrame.svelte";
  import OpPanel from "./panels/OpPanel.svelte";
  import ToolsLink from "./panels/ToolsLink.svelte";
  import ToolTabs from "./panels/ToolTabs.svelte";
  import ToolsPanel from "./panels/ToolsPanel.svelte";
  import { PANEL_VIEWS } from "./panels/views";
  import { liveOpFor } from "../lib/brief";
  import { openOpTab } from "../lib/optab";
  import { nowName, onNow, shownIn, type ShowId } from "../lib/toolpanel.svelte";
  import { toolName } from "../lib/tools.svelte";

  let {
    ctx,
    layout,
    mode = "grid",
    deck = "flight",
    editing = false,
    spotlight = null,
    fillScreen = false,
  }: {
    ctx: PanelCtx;
    /** Grid's arrangement. */
    layout: Layout;
    /** Center stage and the Context deck are fixed arrangements (lib/layouts). */
    mode?: "grid" | FixedLayout;
    /** The Context deck: the deck showing (picked in the top bar's Style list). */
    deck?: Deck;
    editing?: boolean;
    /** Spotlight: the panels that matter in this flight phase (the rest dim). */
    spotlight?: PanelId[] | null;
    /** Fill the height the page gives it, every panel in a set box (the cockpit, when the
     * page is big enough: lib/fill). Otherwise panels take their natural heights. */
    fillScreen?: boolean;
  } = $props();

  // A fixed layout: the panels with something to show, arranged; a missing one's space
  // goes to its neighbour. Same object until what's arranged really changes.
  const fixed = $derived(mode !== "grid");
  const aboard = $derived(!!ctx.ship || !ctx.prefs.autoHide);
  // Game.log alone (the game isn't serving telemetry): panels that need the stream hide
  // or stand by, as ship panels do on foot.
  const logOnly = $derived(!!ctx.snap.status?.log_only);
  const hasWing = $derived(!!ctx.wing);
  // On a live op, the Wingmates slot is the Op panel (decision 260.1): what needs you now.
  const opMe = $derived(ctx.wing?.me?.id ?? null);
  const liveOp = $derived(liveOpFor(ctx.wing));
  const commandsLive = $derived(!!liveOp && (liveOp.commander === opMe || liveOp.deputy === opMe));
  // While a tool is at work, it's the Tools panel (decision 524.1), but not on a live op, whose own
  // panel has a line for it, nor where the player put the Tools panel in their Grid.
  const toolsOn = $derived(onNow(ctx.tools));
  const toolNow = $derived(toolsOn[0]);
  const toolsPlaced = $derived(mode === "grid" && layout.some((s) => s.id === "tools" && !s.hidden));
  const toolsTake = $derived(!!toolNow && !liveOp && !editing && !toolsPlaced);
  const isTools = (id: PanelId) => !!toolNow && (id === "tools" || (id === "wingmates" && toolsTake));
  // What else is on has a tab in its title bar, and so has Wingmates in its own place (decisions
  // 533.1 and 546.1).
  const allIn = (id: PanelId): ShowId[] => (id === "wingmates" && ctx.wing ? [...toolsOn, "wingmates"] : toolsOn);
  const showIn = (id: PanelId) => shownIn(id, allIn(id)) ?? toolNow;
  const tabsIn = (id: PanelId) => (isTools(id) && allIn(id).length > 1 ? (id === "tools" ? placedTabs : slotTabs) : undefined);
  const panelOf = (id: PanelId) => (id !== "wingmates" ? PANEL_VIEWS[id] : liveOp ? OpPanel : toolsTake && showIn(id) !== "wingmates" ? ToolsPanel : PANEL_VIEWS[id]);
  function titleOf(id: PanelId): string {
    if (id === "wingmates" && liveOp) return t("dash.op.title");
    const it = isTools(id) && !editing ? showIn(id) : undefined;
    return it ? nowName(it) : t(`panel.${id}.title`);
  }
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
  /** ...and the Tools panel comes first: it's what you look at while you do it. */
  function inOrder<T>(list: T[], idOf: (x: T) => PanelId): T[] {
    if (liveOp) return opAfterDash(list, idOf);
    const at = toolsTake ? list.findIndex((x) => idOf(x) === "wingmates") : -1;
    return at > 0 ? [list[at], ...list.filter((_, i) => i !== at)] : list;
  }
  let lastKey = "";
  let lastArr: ReturnType<typeof arrange> | null = null;
  const arrangement = $derived.by(() => {
    if (!fixed) return null;
    const key = `${mode}|${aboard}|${deck}|${hasWing}|${logOnly}|${toolsTake}`;
    if (key === lastKey && lastArr) return lastArr;
    lastKey = key;
    lastArr = arrange(mode as FixedLayout, {
      aboard,
      deck,
      now: toolsTake,
      has: (id) =>
        id === "wingmates" ? hasWing || toolsTake : PANELS[id].ship ? aboard : !(logOnly && PANELS[id].stream && ctx.prefs.autoHide),
    });
    return lastArr;
  });
  const shownSet = $derived(arrangement ? new Set(arrangement.panels) : undefined);
  const fixedPanels = $derived(
    arrangement ? (fillScreen ? arrangement.panels : inOrder(arrangement.panels, (id) => id)) : [],
  );
  // Every layout fills the screen: each panel gets a set box (lib/fit). A page
  // too small for that stacks the panels instead: one column, or two on a wide, short one.
  const filling = $derived(fillScreen);
  const stackCols = $derived(pageSize().w > FILL_MIN_W ? 2 : 1);
  const pctx = $derived(
    arrangement ? { ...ctx, shown: shownSet, fill: filling } : filling ? { ...ctx, fill: true } : ctx,
  );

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
        !(s.id === "wingmates" && ctx.wing === null && !editing && !toolsTake) && // not in a fleet: nothing to show
        !(s.id === "tools" && !(ctx.tools && (editing || toolNow))) && // nothing on, or not yours to show
        (editing || !(standsBy(s.id, inShip, logOnly) && ctx.prefs.autoHide)),
    );
    if (next.length === shown.length && next.every((s, i) => s === shown[i])) return shown;
    shown = next;
    return next;
  });

  const stackedOrder = $derived(!filling && !editing ? inOrder(visible, (s) => s.id) : visible);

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
  <button class="set-btn small tap op-link" onclick={openOpTab} title={t("dash.op.open", { who: commandsLive ? "commander" : "member" })}>{commandsLive ? t("dash.op.teams") : t("dash.op.team")} ›</button>
{/snippet}

{#snippet toolsLink()}{#if toolNow}<ToolsLink id={toolNow} tools={ctx.tools} name />{/if}{/snippet}
{#snippet slotTabs(body: string)}<ToolTabs panel="wingmates" {body} id={showIn("wingmates")} all={allIn("wingmates")} tools={ctx.tools} />{/snippet}
{#snippet placedTabs(body: string)}<ToolTabs panel="tools" {body} id={showIn("tools")} all={allIn("tools")} tools={ctx.tools} />{/snippet}

{#if arrangement}
  <div
    in:ease|global
    class="dash dash-grid fixed {mode}"
    class:aboard
    class:stacked={!filling}
    class:two={stackCols === 2}
    style:grid-template-areas={filling ? arrangement.areas.map((a) => `"${a}"`).join(" ") : null}
    style:grid-template-rows={filling ? arrangement.rows : null}
  >
    {#each fixedPanels as id (id)}
      {@const Panel = panelOf(id)}
      <div class="cell" in:ease style:grid-area={filling ? id : null}>
        <PanelFrame
          title={titleOf(id)}
          head={id === "wingmates" && liveOp ? opLink : isTools(id) ? toolsLink : undefined}
          tabs={tabsIn(id)}
          span={12}
          editing={false}
          fit={filling}
          lit={!editing && !!spotlight && spotlight.includes(id)}
          dim={!editing && !!spotlight && !spotlight.includes(id) && !isTools(id)}
          pulse={pulses[id] ?? null}
        >
          {#if standsBy(id, !!ctx.ship, logOnly)}
            <p class="standby">{t("dash.standby", { why: logOnly ? "log" : "ship" })}</p>
          {:else}
            <Panel ctx={isTools(id) ? { ...pctx, show: showIn(id) } : pctx} />
          {/if}
        </PanelFrame>
      </div>
    {/each}
  </div>
{:else}
<div
  in:ease|global
  class="dash dash-grid"
  class:editing
  class:filling
  style:grid-template-rows={filling ? rowsTemplate : null}
>
  {#each stackedOrder as slot (slot.id)}
    {@const Panel = panelOf(slot.id)}
    <div
      class="cell s{fill.get(slot.id) ?? slot.span}"
      class:dragging={dragging === slot.id}
      animate:shift
      in:ease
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
        head={editing ? undefined : slot.id === "wingmates" && liveOp ? opLink : isTools(slot.id) ? toolsLink : undefined}
        tabs={editing ? undefined : tabsIn(slot.id)}
        span={slot.span}
        {editing}
        fit={filling}
        bare={slot.id === "heading"}
        lit={!editing && !!spotlight && spotlight.includes(slot.id)}
        dim={!editing && !!spotlight && !spotlight.includes(slot.id) && !isTools(slot.id)}
        pulse={pulses[slot.id] ?? null}
        onSpan={(s) => setSpan(slot.id, s)}
        onHide={() => hide(slot.id)}
        onMove={(d) => move(slot.id, d)}
      >
        {#if standsBy(slot.id, !!ctx.ship, logOnly)}
          <p class="standby">{t("dash.standby", { why: logOnly ? "log" : "ship" })}</p>
        {:else}
          <Panel ctx={isTools(slot.id) ? { ...pctx, show: showIn(slot.id) } : pctx} />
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
    .dash > .s3,
    .dash > .s4,
    .dash > .s5,
    .dash > .s7 {
      grid-column: span 6;
    }
    .dash > .s8,
    .dash > .s9,
    .dash > .s10,
    .dash > .s11 {
      grid-column: span 12;
    }
  }
  @container page (max-width: 640px) {
    .dash > .cell {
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
