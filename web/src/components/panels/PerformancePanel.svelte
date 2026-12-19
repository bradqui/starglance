<script lang="ts">
  import type { PanelCtx } from "../../lib/context";
  import { num } from "../../lib/format";
  import Readout from "../Readout.svelte";

  // How the game runs (Star Citizen 5.0): only while Game Telemetry Debug Info is on in the
  // game's Options, and only on this PC's own pages; it never goes to a fleet.
  let { ctx }: { ctx: PanelCtx } = $props();
  const p = $derived(ctx.snap.performance ?? null);
  const vram = $derived(p?.vram_used != null && p.vram_budget ? p.vram_used / p.vram_budget : null);
  const gb = (mb: number) => (mb / 1024).toFixed(1);
</script>

{#if ctx.who}
  <p class="muted">Only your own cockpit shows this.</p>
{:else if !p}
  <p class="muted">Turn on <b>Game Telemetry Debug Info</b> in the game, under Options › Comms. It needs Star Citizen 5.0.</p>
{:else}
  <div class="readouts">
    <Readout label="FPS" value={num(p.fps)} />
    <Readout label="Ping" value={num(p.ping)} unit="ms" tone={p.ping != null && p.ping > 200 ? "warn" : ""} />
    <Readout label="Server FPS" value={num(p.server_fps)} tone={p.server_fps != null && p.server_fps < 10 ? "warn" : ""} />
    <Readout label="Packet loss" value={num(p.loss, 1)} unit="%" tone={p.loss ? "warn" : ""} />
    <Readout label="CPU" value={num(p.main_ms, 1)} unit="ms" />
    <Readout label="GPU" value={num(p.gpu_ms, 1)} unit="ms" />
    <Readout
      label="Video memory"
      value={p.vram_used == null ? "—" : gb(p.vram_used)}
      unit={p.vram_budget ? `/ ${gb(p.vram_budget)} GB` : "GB"}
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
