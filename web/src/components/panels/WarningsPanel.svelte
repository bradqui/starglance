<script lang="ts">
  import type { ShipCtx } from "../../lib/context";
  import Annunciators from "../Annunciators.svelte";
  import ShipChips from "../ShipChips.svelte";

  // status: the Ship panel, whose hologram keeps its corners clear: power and engines join
  // flying and gear in the row under the lights.
  let { ctx, status = false }: { ctx: ShipCtx; status?: boolean } = $props();
</script>

<Annunciators lights={ctx.ship.lights} />
<div class="row">
  <ShipChips ship={ctx.ship} show={status ? ["power", "engines", "flight", "gear"] : ["flight", "gear"]} />
</div>

<style>
  .row {
    margin-top: 6px;
  }
  /* In a language whose words are longer than English's, the lamps never make the panel
     wider than the lights over them do: they take the row's width and end in "…" (spec
     decision 343.1). English is as it was. */
  :global(:root:not([lang="en"])) .row {
    width: 0;
    min-width: 100%;
  }
</style>
