<script lang="ts">
  // One of a member's own instruments on their card (decision 307.2), in the place of the
  // card's: lib/parts draws it, as their cockpit does, smaller as a whole where the place is
  // under the size it reads well at (`fitOn`). One that shows how much without saying it has
  // the number over it.
  import type { PanelCtx } from "../../lib/context";
  import type { CardPart } from "../../lib/look/card";
  import { READINGS } from "../../lib/parts/readings";
  import Part from "../parts/Part.svelte";

  let {
    part,
    ctx,
    w,
    h,
    k = 1,
    under = h,
    left = false,
  }: {
    part: CardPart;
    ctx: PanelCtx;
    w: number;
    h: number;
    k?: number;
    /** Its own height, where the number has the rest. */
    under?: number;
    /** Starts where the words around it do. */
    left?: boolean;
  } = $props();
  const said = $derived(under < h ? READINGS[part.reading].read(ctx) : null);
</script>

<span class="own" class:left style:width="{w}px" style:height="{h}px">
  {#if said}<b class="num" style:font-size="{Math.round((h - under) * 0.72)}px" style:height="{h - under}px">{said.text}{#if said.unit}<small>{said.unit}</small>{/if}</b>{/if}
  <span class="drawn" style:width="{w / k}px" style:height="{under / k}px" style:transform={k < 1 ? `scale(${k})` : null}>
    <Part {ctx} {...part} named={false} card align={left ? "left" : "center"} />
  </span>
</span>

<style>
  .own {
    display: block;
    position: relative;
    overflow: hidden;
  }
  .left {
    --digits-at: flex-start;
  }
  .drawn {
    display: block;
    transform-origin: 0 0;
  }
  b {
    display: block;
    text-align: center;
    white-space: nowrap;
    line-height: 1.1;
    font-weight: var(--display-weight, 700);
  }
  small {
    margin-left: 0.2em;
    font-size: 0.5em;
    font-weight: 500;
    color: var(--text-3);
  }
</style>
