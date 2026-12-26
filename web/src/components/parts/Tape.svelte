<script lang="ts">
  // A moving tape for any number (issue 249): the scale slides past a fixed window, as the
  // speed and altitude tapes of a glass cockpit do.
  import { t, whole } from "../../lib/lang/lang.svelte";
  import { glide } from "../../lib/parts/glide.svelte";
  let { value, step, text, unit = "", color = "var(--accent)", label }: { value: number | null; /** Between numbers. */ step: number; text: string; unit?: string; color?: string; label: string } = $props();
  let h = $state(0);
  const at = glide(() => value ?? 0);
  const GAP = 38; // pixels between numbers
  // The marks stay where they are in the tape, and the tape moves: only those near are made.
  const mid = $derived(Math.round(at.at / step));
  const n = $derived(Math.ceil(h / GAP / 2) + 2);
  const marks = $derived(Array.from({ length: n * 2 + 1 }, (_, i) => mid - n + i).filter((i) => i >= 0));
</script>

<div class="tape" data-fit="cut" style:--c={color} bind:clientHeight={h} role="img" aria-label={t("gauge.dial.label", { label, display: text, unit })}>
  {#if value != null}
    <div class="run" style:transform="translate3d(0, {((at.at / step) * GAP).toFixed(1)}px, 0)">
      {#each marks as i (i)}<span class="m num" style:top="{-i * GAP}px">{whole(i * step)}</span><i style:top="{-(i + 0.5) * GAP}px"></i>{/each}
    </div>
  {/if}
  <span class="now num">{text}</span>
  {#if unit}<span class="unit">{unit}</span>{/if}
</div>

<style>
  .tape {
    position: relative;
    width: min(100%, 84px);
    height: 100%;
    margin: auto;
    overflow: hidden;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    background: color-mix(in srgb, var(--bg-2) 70%, transparent);
  }
  .run {
    position: absolute;
    inset: 50% 0 auto;
  }
  .m {
    position: absolute;
    right: 18px;
    transform: translateY(-50%);
    font-size: 0.68rem;
    color: var(--text-2);
  }
  .m::after,
  .run i {
    content: "";
    position: absolute;
    right: -18px;
    top: 50%;
    width: 13px;
    height: 1.5px;
    background: var(--text-3);
  }
  .run i {
    right: 0;
    width: 7px;
  }
  .now {
    position: absolute;
    inset: 50% 3px auto;
    transform: translateY(-50%);
    padding: 3px 4px;
    text-align: center;
    font-size: 1.05rem;
    font-weight: 700;
    background: var(--bg);
    border: 1.5px solid var(--c);
    border-radius: var(--radius-chip);
  }
  .unit {
    position: absolute;
    inset: auto 0 0;
    padding: 8px 0 3px;
    text-align: center;
    font-size: 0.62rem;
    color: var(--text-3);
    background: linear-gradient(transparent, var(--bg-2) 45%);
  }
</style>
