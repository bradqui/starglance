<script lang="ts">
  // Which way and how fast: an arrow that grows, beside the number (issue 249).
  import { t } from "../../lib/lang/lang.svelte";
  let { value, text, unit, sub = "", color, label }: { /** -1 to 1. */ value: number | null; text: string; unit: string; sub?: string; color: string; label: string } = $props();
  const v = $derived(value ?? 0);
  const flat = $derived(Math.abs(v) < 0.02);
  const len = $derived(22 + Math.abs(v) * 50);
</script>

<div class="rise" style:--c={color} role="img" aria-label={t("gauge.dial.label", { label, display: text, unit })}>
  <svg viewBox="0 0 60 90" aria-hidden="true">
    {#if flat}<rect x="10" y="41" width="40" height="8" rx="2" />
    {:else}<g transform="translate(30 45) scale(1 {v > 0 ? 1 : -1})"><path d="M0 {-len / 2 - 6}L21 {-len / 2 + 17}H8V{len / 2 + 6}H-8V{-len / 2 + 17}H-21Z" /></g>{/if}
  </svg>
  <span class="t"><b class="display num">{text}<small>{unit}</small></b><em>{sub}</em></span>
</div>

<style>
  .rise {
    display: grid;
    grid-template-columns: auto auto;
    justify-content: center;
    align-items: center;
    gap: 12px;
    height: 100%;
    min-height: 0;
  }
  svg {
    height: min(100cqh, 96px);
    fill: var(--c);
    transform: translateZ(0);
  }
  .t {
    display: grid;
    min-width: 8.5em;
  }
  b {
    white-space: nowrap;
    font-size: clamp(1.1rem, 40cqh, 2.6rem);
    line-height: 1.1;
    font-weight: var(--display-weight, 600);
  }
  small {
    margin-left: 0.3em;
    font: 500 0.8rem var(--mono);
    color: var(--text-3);
  }
  em {
    font-style: normal;
    font-size: 0.8rem;
    color: var(--text-2);
  }
</style>
