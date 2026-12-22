<script lang="ts">
  // Ship: Hull & shields and the warning lights together, beside Flight in the built-in
  // layouts. The two parts are the same as the separate panels (still in Customize).
  import type { ShipCtx } from "../../lib/context";
  import ShipPanel from "./ShipPanel.svelte";
  import WarningsPanel from "./WarningsPanel.svelte";

  let { ctx }: { ctx: ShipCtx } = $props();
</script>

<div class="status" class:fill={ctx.fill} class:own={ctx.own}>
  <ShipPanel {ctx} chips={false} />
  <div class="lights"><WarningsPanel {ctx} status /></div>
</div>

<style>
  .status {
    display: grid;
    grid-template-rows: auto minmax(0, 1fr);
    gap: 10px;
    height: 100%;
  }
  .lights {
    border-top: 1px solid var(--line);
    padding-top: 10px;
    display: grid;
    align-content: start;
  }
  /* A fixed layout: the hologram takes the room, the lights their own height. */
  .status.fill {
    grid-template-rows: minmax(110px, 1fr) auto;
  }
  .status.fill :global(.stage) {
    min-height: 0;
  }
  .status.fill .lights {
    --tile-h: 56px;
  }
  /* (at any size, the drawn ship and its bars keep the height they need) */
  .status.own {
    grid-template-rows: 1fr auto;
  }
  .status.own :global(.stage) {
    min-height: 110px;
  }
  /* A short panel: lower lights, so the hologram keeps some room. */
  @container panel (max-height: 380px) {
    .status.fill {
      gap: 6px;
    }
    .status.fill .lights {
      --tile-h: 38px;
      --tile-code: 0.85rem;
      padding-top: 6px;
    }
  }
  /* A wide, short box (Grid's half-width row): the hologram beside the lights. */
  @container panel (min-aspect-ratio: 2 / 1) {
    .status.fill {
      grid-template-rows: minmax(0, 1fr);
      grid-template-columns: minmax(0, 1fr) minmax(0, 1.25fr);
      gap: 12px;
    }
    .status.fill .lights {
      border-top: 0;
      border-left: 1px solid var(--line);
      padding: 0 0 0 12px;
      align-content: center;
    }
  }
  /* More room than the Warnings panel alone: taller lights, easier to read. */
  .lights {
    --tile-h: 74px;
    --tile-code: 1rem;
  }
</style>
