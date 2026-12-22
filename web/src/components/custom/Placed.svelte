<script lang="ts">
  // One part of a custom layout (issue 249), filling the cells it has: a reading, a whole
  // panel, an Actions button, a line of text, or the panel around a group. What's drawn is
  // the page's own: lib/parts' instruments, the dashboard's panels and ActionItem, in
  // PanelFrame, so every design and theme draws a custom layout as it draws the rest.
  import { liveOpFor } from "../../lib/brief";
  import type { PanelCtx } from "../../lib/context";
  import { framed, type LayoutPart } from "../../lib/custom/model";
  import { PANELS, standsBy } from "../../lib/panels";
  import ActionItem from "../actions/ActionItem.svelte";
  import PanelFrame from "../PanelFrame.svelte";
  import OpPanel from "../panels/OpPanel.svelte";
  import { PANEL_VIEWS } from "../panels/views";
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
  const logOnly = $derived(!!ctx.snap.status?.log_only);
  const why = $derived.by(() => {
    if (part.kind !== "panel") return null;
    if (standsBy(part.panel, !!ctx.ship, logOnly)) return `Standby · ${logOnly ? "no telemetry from the game" : "not in a ship"}`;
    if (part.panel === "wingmates" && !ctx.wing) return "Not in a fleet";
    return null;
  });
</script>

{#snippet inside()}
  {#if part.kind === "reading"}
    <Part {ctx} reading={part.reading} display={part.display} title={part.title} named={!part.unnamed} />
  {:else if why}
    <p class="standby">{why}</p>
  {:else if Panel}
    <Panel {ctx} />
  {/if}
{/snippet}

{#if part.kind === "action"}
  <div class="button" class:editing>
    <ActionItem
      item={{ id: part.id, kind: part.button, x: 0, y: 0, w: part.w, h: part.h, action: part.action, action2: part.action2, label: part.title, icon: part.icon, treatment: part.treatment }}
      snap={ctx.snap}
      {editing}
      {off}
      alone
    />
  </div>
{:else if part.kind === "note"}
  {#if frame}
    <PanelFrame title={title || "Text"} span={12} plain><span class="note">{title}</span></PanelFrame>
  {:else}
    <span class="note">{title}</span>
  {/if}
{:else if part.kind === "group"}
  {#if frame}
    <PanelFrame title={title || "Group"} span={12} plain={!title} />
  {:else if title}
    <span class="label heading">{title}</span>
  {/if}
{:else if frame}
  <PanelFrame {title} span={12} plain={part.kind === "reading"} bare={part.kind === "panel" && part.panel === "heading"} fit={part.kind === "panel"}>
    {@render inside()}
  </PanelFrame>
{:else if part.kind === "panel"}
  <PanelFrame {title} span={12} plain drawn={false} fit>{@render inside()}</PanelFrame>
{:else}
  {@render inside()}
{/if}

<style>
  .button {
    display: grid;
    grid-template: minmax(0, 1fr) / minmax(0, 1fr);
    height: 100%;
  }
  .note {
    display: flex;
    align-items: center;
    height: 100%;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    color: var(--text-2);
    font-size: 0.86rem;
    font-weight: 600;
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
