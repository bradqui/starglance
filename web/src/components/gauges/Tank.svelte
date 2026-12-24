<script lang="ts">
  import { pct } from "../../lib/format";
  import { t } from "../../lib/lang/lang.svelte";

  // A vertical tank for a 0-1 level. A panel can lay it on its side (FuelPanel in a short
  // box): the level is --lvl, each mark's place --m, and --tank-dir the way it fills
  // (designs draw their stripes along it); a design sets the tank's thickness as --tank-w.
  // `note` stands in for the level when there's none (default: "No data").
  let {
    value,
    label,
    note,
    tone = "auto",
    active = false,
  }: { value: number | null; label: string; note?: string; tone?: "auto" | "accent" | "good" | "warn" | "bad" | "muted"; active?: boolean } =
    $props();

  const level = $derived(value == null ? null : Math.max(0, Math.min(1, value)));
  const color = $derived(
    level == null ? "muted" : tone !== "auto" ? tone : level < 0.1 ? "bad" : level < 0.25 ? "warn" : "good",
  );
</script>

<div
  class="tank {color}"
  class:active
  role="meter"
  aria-label={label}
  aria-valuenow={level ?? undefined}
  aria-valuemin={0}
  aria-valuemax={1}
  style:--lvl={level ?? 0}
>
  <div class="glass">
    <div class="fill"></div>
    {#each [0.25, 0.5, 0.75] as m (m)}<span class="mark" style:--m={m}></span>{/each}
  </div>
  <span class="v num">{level == null ? (note ?? t("gauge.no_data")) : pct(level)}</span>
  <span class="label">{label}</span>
</div>

<style>
  .tank {
    display: grid;
    justify-items: center;
    align-content: start;
    gap: 4px;
    min-width: 0;
    --c: var(--good);
  }
  .warn {
    --c: var(--warn);
  }
  .bad {
    --c: var(--bad);
  }
  .accent {
    --c: var(--accent);
  }
  .glass {
    position: relative;
    width: var(--tank-w, 28px);
    height: var(--tank-h, 78px);
    border-radius: 3px;
    border: 1px solid var(--line-2);
    background: var(--bg-2);
    overflow: hidden;
    /* A layer of its own: a level that eases to a new reading is painted again by itself,
       not with the panel around it (spec decision 79). */
    transform: translateZ(0);
  }
  .muted .glass {
    background: repeating-linear-gradient(-45deg, var(--bg-2) 0 6px, var(--panel-2) 6px 12px);
  }
  .fill {
    position: absolute;
    inset: auto 0 0 0;
    height: calc(var(--lvl) * 100%);
    background: linear-gradient(var(--tank-dir, to top), color-mix(in srgb, var(--c) 45%, transparent), var(--c));
    box-shadow: 0 0 14px color-mix(in srgb, var(--c) 45%, transparent);
    transition:
      height 0.4s ease,
      width 0.4s ease;
  }
  .fill::after {
    content: "";
    position: absolute;
    inset: 0 0 auto 0;
    height: 2px;
    background: #ffffff88;
  }
  .active .fill {
    animation: pulse var(--look) ease-in-out infinite;
  }
  .mark {
    position: absolute;
    left: 0;
    bottom: calc(var(--m) * 100%);
    width: 8px;
    height: 1px;
    background: var(--text-3);
    opacity: 0.6;
  }
  .v {
    font-weight: 700;
    font-size: 0.95rem;
    text-align: center;
  }
  .muted .v {
    color: var(--text-3);
    font-weight: 500;
    font-size: 0.74rem;
  }
  .label {
    text-align: center;
  }
</style>
