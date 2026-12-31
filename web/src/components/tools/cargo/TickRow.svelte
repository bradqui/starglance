<script lang="ts">
  // A row while several things are picked (decision 500.1): a tap anywhere on it ticks it, and
  // never opens it. One that can't be moved has no box, and says why.
  import type { Snippet } from "svelte";
  import type { ticked } from "../../../lib/many";

  let { key, state: is, why, ontick, children }: { key: string; state: ReturnType<typeof ticked>; why: string; ontick: (on: boolean) => void; children: Snippet } = $props();
</script>

{#if why}
  <div class="item pictured stuck" data-row={key}>
    <span class="box"></span>
    {@render children()}
    <span class="sub why">{why}</span>
  </div>
{:else}
  <label class="item pictured tick" class:on={!!is} data-row={key}>
    <span class="box"><input class="set-check" type="checkbox" checked={is === "all"} indeterminate={is === "some"} onchange={(e) => ontick(e.currentTarget.checked)} /></span>
    {@render children()}
  </label>
{/if}

<style>
  /* (more to go by than the shop's own rule for a row with its tile) */
  .item.pictured.tick,
  .item.pictured.stuck {
    grid-template-columns: 30px auto minmax(0, 1fr) auto;
  }
  .stuck {
    cursor: default;
  }
  .stuck > :global(:not(.why)) {
    opacity: 0.55;
  }
  .box {
    display: inline-grid;
    place-items: center;
  }
  .why {
    grid-column: 3 / -1;
  }
</style>
