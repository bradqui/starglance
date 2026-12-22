<script lang="ts">
  import type { PanelCtx } from "../../lib/context";
  import { speed } from "../../lib/format";
  import Sparkline from "../gauges/Sparkline.svelte";

  let { ctx }: { ctx: PanelCtx } = $props();
  const kmh = $derived(ctx.prefs.speedUnit === "kmh");
  const fmtAlt = (v: number) => (Math.abs(v) >= 10_000 ? `${(v / 1000).toFixed(1)}k` : Math.round(v).toLocaleString());
  // Where it can be any size (a layout of your own), the three charts share the height.
  let h = $state(0);
  const each = $derived(ctx.own && h ? Math.max(24, Math.floor((h - 12) / 3) - 20) : null);
</script>

<div class="trends" class:own={ctx.own} bind:clientHeight={h}>
  <Sparkline
    samples={ctx.trends.samples}
    pick={(s) => (s.speed == null ? null : kmh ? s.speed * 3.6 : s.speed)}
    label="Speed"
    unit={kmh ? "km/h" : "m/s"}
    format={(v) => speed(v)}
    height={each ?? 40}
  />
  <Sparkline samples={ctx.trends.samples} pick={(s) => s.alt} label="Altitude" unit="m" zero={false} format={fmtAlt} height={each ?? 40} />
  <Sparkline samples={ctx.trends.samples} pick={(s) => s.g} label="G-force" unit="g" format={(v) => v.toFixed(1)} height={each ?? 30} />
</div>

<style>
  .trends {
    display: grid;
    gap: 6px;
  }
  .trends.own {
    height: 100%;
    align-content: start;
    overflow: hidden;
  }
</style>
