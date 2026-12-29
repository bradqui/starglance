<script lang="ts">
  import type { PanelCtx } from "../../lib/context";
  import { num } from "../../lib/format";
  import { fixed, t } from "../../lib/lang/lang.svelte";
  import Readout from "../Readout.svelte";
  import T from "../T.svelte";

  // How the game runs (Star Citizen 5.0): only while Game Telemetry Debug Info is on in the
  // game's Options, and only on this PC's own pages; it never goes to a fleet.
  let { ctx }: { ctx: PanelCtx } = $props();
  const p = $derived(ctx.snap.performance ?? null);
  const vram = $derived(p?.vram_used != null && p.vram_budget ? p.vram_used / p.vram_budget : null);
  const gb = (mb: number) => fixed(mb / 1024, 1);
</script>

{#if ctx.who}
  <p class="muted">{t("perf.own")}</p>
{:else if !p}
  <p class="muted"><T id="perf.turn_on" /></p>
{:else}
  <div class="readouts">
    <Readout label={t("perf.fps")} value={num(p.fps)} />
    <Readout label={t("perf.ping")} value={num(p.ping)} unit={t("unit.millis")} tone={p.ping != null && p.ping > 200 ? "warn" : ""} />
    <Readout label={t("perf.server_fps")} value={num(p.server_fps)} tone={p.server_fps != null && p.server_fps < 10 ? "warn" : ""} />
    <Readout label={t("perf.loss")} value={num(p.loss, 1)} unit={t("unit.percent")} tone={p.loss ? "warn" : ""} />
    <Readout label={t("perf.cpu")} value={num(p.main_ms, 1)} unit={t("unit.millis")} />
    <Readout label={t("perf.gpu")} value={num(p.gpu_ms, 1)} unit={t("unit.millis")} />
    <Readout
      label={t("perf.vram")}
      value={p.vram_used == null ? "—" : gb(p.vram_used)}
      unit={p.vram_budget ? t("perf.vram_of", { budget: gb(p.vram_budget) }) : t("unit.gb")}
      tone={vram != null && vram > 0.95 ? "warn" : ""}
    />
  </div>
{/if}

<style>
  .readouts {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(86px, 1fr));
    gap: 6px 10px;
    align-items: end;
  }
  .muted {
    color: var(--text-3);
    margin: 0;
    font-size: 0.8rem;
  }
</style>
