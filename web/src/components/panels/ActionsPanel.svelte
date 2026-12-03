<script lang="ts">
  import type { PanelCtx } from "../../lib/context";
  import { view } from "../../lib/remote.svelte";
  import ActionsDeck from "../actions/ActionsDeck.svelte";

  // Actions as a dashboard panel (spec decision 60). Pressing is this PC's only (spec §7).
  let { ctx }: { ctx: PanelCtx } = $props();
</script>

{#if view.remote || ctx.who}
  <p class="note">Actions are pressed from the cockpit on the PC.</p>
{:else}
  <div class="wrap" class:fill={!!ctx.fill}>
    <ActionsDeck snap={ctx.snap} fill={!!ctx.fill} where="panel" onWhole={() => (location.hash = "#actions")} />
  </div>
{/if}

<style>
  .wrap.fill {
    height: 100%;
  }
  .note {
    margin: 0;
    color: var(--text-3);
    font-size: 0.85rem;
  }
</style>
