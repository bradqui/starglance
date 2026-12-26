<script lang="ts">
  import type { ShipCtx } from "../lib/context";
  import { t } from "../lib/lang/lang.svelte";

  // The ship's state as a row of lamps, one rule for all of them, like the warning lights
  // above: a lamp is lit when that thing is on (power, engines, flying, gear down: green,
  // as a cockpit's gear lights are when they're down and locked), dark when it's off, and
  // amber while the gear is moving. Short words, so the row fits on one line.
  type Which = "power" | "engines" | "flight" | "gear";
  // column: stacked at the right (a corner of the hologram); otherwise one row.
  let { ship, show, column = false }: { ship: ShipCtx["ship"]; show: Which[]; column?: boolean } = $props();

  type Lamp = { key: Which; text: string; title: string; lit: boolean; moving?: boolean };
  const lamps = $derived.by(() => {
    const out: Lamp[] = [];
    for (const key of show) {
      if (key === "power") {
        const p = ship.powered;
        out.push({ key, text: p == null ? t("ship.power.chip_unknown") : t("ship.power.chip"), title: t("ship.power.title", { state: p ? "on" : p === false ? "off" : "unknown" }), lit: p === true });
      } else if (key === "engines") {
        const e = ship.power.engines;
        out.push({ key, text: e == null ? t("ship.engines.chip_unknown") : t("ship.engines.chip"), title: t("ship.engines.title", { state: e ? "on" : e === false ? "off" : "unknown" }), lit: e === true });
      } else if (key === "flight") {
        const l = ship.landed;
        out.push({ key, text: l ? t("ship.flight.landed") : l === false ? t("ship.flight.flying") : t("ship.flight.chip_unknown"), title: l ? t("ship.flight.landed") : l === false ? t("ship.flight.flying") : t("ship.flight.unknown"), lit: l === false });
      } else if (key === "gear" && ship.gear) {
        const g = ship.gear;
        const down = g === "deployed" || g === "deploying";
        const moving = g === "deploying" || g === "retracting";
        out.push({ key, text: down ? t("ship.gear.down") : t("ship.gear.up"), title: t("ship.gear.title", { state: g }), lit: g === "deployed", moving });
      }
    }
    return out;
  });
</script>

<div class="lamps" class:column>
  {#each lamps as l (l.key)}
    <span class="chip" class:on={l.lit} class:warn={l.moving} class:pulse={l.moving} title={l.title} data-fit="cut">{l.text}</span>
  {/each}
</div>

<style>
  .lamps {
    display: flex;
    flex-wrap: nowrap;
    gap: 4px;
    min-width: 0;
  }
  .lamps .chip {
    flex: 0 1 auto;
    min-width: 0;
    justify-content: center;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .lamps.column {
    flex-direction: column;
    align-items: flex-end;
  }
  .pulse {
    animation: pulse var(--look) ease-in-out infinite;
  }
</style>
