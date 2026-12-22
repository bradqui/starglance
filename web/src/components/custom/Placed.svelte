<script lang="ts">
  // One part of a custom layout (issue 249), filling the cells it has: a reading, a whole
  // panel, an Actions button, a line of text, or the panel around a group. What's drawn is
  // the page's own: lib/parts' instruments, the dashboard's panels and ActionItem, in
  // PanelFrame, so every design and theme draws a custom layout as it draws the rest.
  import { liveOpFor } from "../../lib/brief";
  import type { PanelCtx } from "../../lib/context";
  import { framed, type LayoutPart } from "../../lib/custom/model";
  import { GROWN } from "../../lib/fit";
  import { PANELS, standsBy, type PanelId } from "../../lib/panels";
  import { drawnFor } from "../../lib/parts/size";
  import ActionItem from "../actions/ActionItem.svelte";
  import PanelFrame from "../PanelFrame.svelte";
  import OpPanel from "../panels/OpPanel.svelte";
  import { PANEL_VIEWS } from "../panels/views";
  import Figure from "../parts/Figure.svelte";
  import Part from "../parts/Part.svelte";

  let {
    part,
    ctx,
    off = null,
    editing = false,
  }: {
    part: LayoutPart;
    ctx: PanelCtx;
    /** Why its buttons don't work here. */
    off?: string | null;
    editing?: boolean;
  } = $props();

  const frame = $derived(framed(part));
  // The Wingmates panel's place is the Op panel while you're on a live op (decision 260.1).
  const isOp = $derived(part.kind === "panel" && part.panel === "wingmates" && !!liveOpFor(ctx.wing));
  const Panel = $derived(part.kind === "panel" ? (isOp ? OpPanel : PANEL_VIEWS[part.panel]) : null);
  const title = $derived(part.title || (part.kind === "panel" ? (isOp ? "Op" : PANELS[part.panel].title) : ""));
  // Panels of a set size are drawn larger in a bigger box: instruments up to GROWN, words
  // less, since bigger letters don't say more. The rest fill theirs already: Flight's dials,
  // the ship, a list with room for more rows. Some are rows of short words that touch before
  // they'd overflow, so those grow no further than their width has room for (`needs`).
  const GROW: Partial<Record<PanelId, { most: number; needs?: number }>> = {
    power: { most: GROWN, needs: 270 },
    vitals: { most: GROWN, needs: 260 },
    warnings: { most: GROWN, needs: 250 },
    status: { most: GROWN, needs: 250 },
    weapons: { most: 1.5 },
    environment: { most: 1.5 },
    performance: { most: 1.5 },
    mission: { most: 1.2 },
  };
  const grows = $derived(part.kind === "panel" && !isOp ? GROW[part.panel] : undefined);
  const most = $derived(grows?.most ?? 1);
  const needs = $derived(grows?.needs);
  const own = $derived<PanelCtx>(part.kind === "panel" ? { ...ctx, own: true } : ctx);
  // A button is drawn for about 105 by 80 pixels, and larger as a whole in a bigger box.
  let bw = $state(0);
  let bh = $state(0);
  const zoom = $derived(drawnFor(bw, bh, 105, 80, 2));
  const logOnly = $derived(!!ctx.snap.status?.log_only);
  const why = $derived.by(() => {
    if (part.kind !== "panel") return null;
    if (standsBy(part.panel, !!ctx.ship, logOnly)) return `Standby · ${logOnly ? "no telemetry from the game" : "not in a ship"}`;
    if (part.panel === "wingmates" && !ctx.wing) return "Not in a fleet";
    return null;
  });
</script>

{#snippet line()}<Figure label="Text" text={title} words plain size={part.text} align={part.align} />{/snippet}
{#snippet inside()}
  {#if part.kind === "reading"}
    <Part {ctx} reading={part.reading} display={part.display} title={part.title} named={!part.unnamed} size={part.text} align={part.align} />
  {:else if why}
    <p class="standby">{why}</p>
  {:else if Panel}
    <Panel ctx={own} />
  {/if}
{/snippet}

{#if part.kind === "action"}
  <div class="button" class:editing bind:clientWidth={bw} bind:clientHeight={bh}>
    <div class="key" style:zoom={zoom === 1 ? null : zoom}><ActionItem
      item={{ id: part.id, kind: part.button, x: 0, y: 0, w: part.w, h: part.h, action: part.action, action2: part.action2, label: part.title, icon: part.icon, treatment: part.treatment }}
      snap={ctx.snap}
      {editing}
      {off}
      room={{ w: bw / zoom, h: bh / zoom }}
    /></div>
  </div>
{:else if part.kind === "note"}
  {#if frame}
    <PanelFrame title={title || "Text"} span={12} plain>{@render line()}</PanelFrame>
  {:else}
    {@render line()}
  {/if}
{:else if part.kind === "group"}
  {#if frame}
    <PanelFrame title={title || "Group"} span={12} plain={!title} />
  {:else if title}
    <span class="label heading">{title}</span>
  {/if}
{:else if frame}
  <PanelFrame {title} span={12} plain={part.kind === "reading"} bare={part.kind === "panel" && part.panel === "heading"} fit={part.kind === "panel"} {most} {needs} middle={most > 1 && part.kind === "panel" && part.panel !== "mission"}>
    {@render inside()}
  </PanelFrame>
{:else if part.kind === "panel"}
  <PanelFrame {title} span={12} plain drawn={false} fit {most} {needs} middle={most > 1 && part.kind === "panel" && part.panel !== "mission"}>{@render inside()}</PanelFrame>
{:else}
  {@render inside()}
{/if}

<style>
  .button {
    height: 100%;
  }
  .button,
  .key {
    display: grid;
    grid-template: minmax(0, 1fr) / minmax(0, 1fr);
    min-width: 0;
    min-height: 0;
  }
  /* Any shape of box: a name keeps the tails of its letters, takes a second line where the
     switch is stacked, and on a two-way button is as wide as it needs. */
  .key :global(.act-label) {
    line-height: 1.24;
  }
  .key :global(.act.compact .act-label.act-label) {
    -webkit-line-clamp: 2;
    line-clamp: 2;
    text-wrap: balance;
  }
  .key :global(.act-rocker .act-rocker-label.act-rocker-label) {
    width: max-content;
    max-width: 96%;
    letter-spacing: 0.06em;
  }
  .key :global(.act-rocker.across:not(.over) .act-rocker-label.act-rocker-label) {
    max-width: 60cqw;
  }
  .key :global(.act-rocker.over.over.over) {
    grid-template: auto minmax(0, 1fr) / minmax(0, 1fr) minmax(0, 1fr);
  }
  .key :global(.act-rocker.over .act-rocker-label.act-rocker-label) {
    position: static;
    transform: none;
  }
  .heading {
    display: block;
    padding: 4px 6px;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  .standby {
    margin: 0;
    color: var(--text-3);
    font-size: 0.85rem;
  }
</style>
