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
</style>
