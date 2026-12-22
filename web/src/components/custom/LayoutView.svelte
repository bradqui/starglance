<script lang="ts">
  import { ease, move, pop, QUICK, USUAL } from "../../lib/motion";
  // One of the player's own layouts, drawn (issue 249): its parts on a grid of cells that
  // fills the box it's given. Laid out no smaller than a cell reads well at, and drawn
  // smaller as a whole when the box is (a layout made for a desktop on a laptop), as the
  // other layouts' panels are (lib/fit). A phone's may scroll: rows of a set height.
  import { untrack } from "svelte";
  import { actionsStore } from "../../lib/actions/store.svelte";
  import type { PanelCtx } from "../../lib/context";
  import { SCREENS, SCROLL_ROW, type CustomLayout } from "../../lib/custom/model";
  import type { PanelId } from "../../lib/panels";
  import Placed from "./Placed.svelte";

  let {
    layout,
    ctx,
    off = null,
    editing = false,
  }: {
    layout: CustomLayout;
    ctx: PanelCtx;
    /** Why its Actions buttons don't work here (this device, the demo). */
    off?: string | null;
    /** In the editor: nothing takes a tap. */
    editing?: boolean;
  } = $props();

  /** The least a cell is laid out at. */
  const CELL = 32;
  const PHONE_CELL = 22; // (a small phone's rows, so its buttons keep their size)

  let w = $state(0);
  let h = $state(0);
  const cell = $derived(SCREENS[layout.screen].phone ? PHONE_CELL : CELL);
  const scale = $derived(Math.min(1, w / (layout.cols * cell), layout.scroll ? 1 : h / (layout.rows * cell)) || 1);
  // What each panel may leave to the others on show (Flight's compass), as in the fixed
  // layouts; the same set until the panels change.
  const panels = $derived(layout.parts.flatMap((p) => (p.kind === "panel" ? [p.panel] : [])).join(" "));
  const shown = $derived(new Set(panels.split(" ") as PanelId[]));
  const pctx = $derived<PanelCtx>({ ...ctx, compact: false, shown, fill: true });
  // Groups first: what's in one is drawn over it.
  const parts = $derived([...layout.parts].sort((a, b) => Number(b.kind === "group") - Number(a.kind === "group")));

  const buttons = $derived(layout.parts.some((p) => p.kind === "action"));
  $effect(() => {
    if (buttons && !off) untrack(() => !actionsStore.catalog && void actionsStore.load());
  });
</script>

<div class="room" in:ease|global={{ duration: editing ? 0 : USUAL }} class:scroll={layout.scroll} style:height={layout.scroll ? `${layout.rows * SCROLL_ROW}px` : null} bind:clientWidth={w} bind:clientHeight={h}>
  {#if w && h}
    <div
      class="cells"
      inert={editing}
      style:width="{w / scale}px"
      style:height="{h / scale}px"
      style:transform={scale < 1 ? `scale(${scale})` : null}
      style:grid-template-columns="repeat({layout.cols}, minmax(0, 1fr))"
      style:grid-template-rows="repeat({layout.rows}, minmax(0, 1fr))"
    >
      {#each parts as p (p.id)}
        <div
          class="placed"
          class:under={p.kind === "group"}
          data-part={p.id}
          style:grid-area="{p.y + 1} / {p.x + 1} / span {p.h} / span {p.w}"
          animate:move={{ duration: editing ? QUICK : 0 }}
          transition:pop={{ scale: 0.8, by: 0, duration: editing ? USUAL : 0 }}
        >
          <Placed part={p} ctx={pctx} {off} {editing} />
        </div>
      {/each}
    </div>
  {/if}
</div>

<style>
  .room {
    position: relative;
    margin: calc(var(--gap) / -2);
    height: calc(100% + var(--gap));
    min-height: 0;
    overflow: hidden;
  }
  .cells {
    display: grid;
    transform-origin: 0 0;
  }
  /* The space between parts is each one's own margin, so a cell is a cell whatever's on it. */
  .placed {
    position: relative;
    z-index: 1;
    min-width: 0;
    min-height: 0;
    padding: calc(var(--gap) / 2);
    overflow: hidden;
  }
  .placed.under {
    z-index: 0;
  }
</style>
