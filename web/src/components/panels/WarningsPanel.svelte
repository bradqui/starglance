<script lang="ts">
  import type { ShipCtx } from "../../lib/context";
  import Annunciators from "../Annunciators.svelte";

  // status: the Ship panel, whose hologram keeps its corners clear: power and engines join
  // flying and gear in the row under the lights.
  let { ctx, status = false }: { ctx: ShipCtx; status?: boolean } = $props();
  const ship = $derived(ctx.ship);
  const engines = $derived(ship.power.engines === true);
  const gearMoving = $derived(ship.gear === "deploying" || ship.gear === "retracting");
</script>

<Annunciators lights={ship.lights} />
<div class="chips">
  {#if status}
    <span class="chip" class:on={ship.powered} class:off={ship.powered !== true}>
      <span class="dot"></span>{ship.powered ? "Powered" : ship.powered === false ? "Powered down" : "Power ?"}
    </span>
    <span class="chip" class:on={engines}>Engines {engines ? "on" : "off"}</span>
  {/if}
  <span class="chip" class:on={ship.landed} class:off={!ship.landed}>
    <span class="dot"></span>{ship.landed ? "Landed" : ship.landed === false ? "Flying" : "Landed ?"}
  </span>
  {#if ship.gear}
    <span class="chip" class:warn={gearMoving} class:pulse={gearMoving} class:on={ship.gear === "deployed"}>
      Gear {ship.gear}
    </span>
  {/if}
</div>

<style>
  .chips {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    margin-top: 6px;
  }
  .pulse {
    animation: pulse 0.9s ease-in-out infinite;
  }
</style>
