<script lang="ts">
  import { pct } from "../lib/format";
  import { t } from "../lib/lang/lang.svelte";

  type Tone = "auto" | "accent" | "good" | "warn" | "bad" | "muted";

  let {
    label,
    value,
    tone = "auto",
    empty,
    detail = "",
    text = "",
  }: {
    label: string;
    value: number | null;
    tone?: Tone;
    /** Shown in place of the level when there's none. Default: "No data". */
    empty?: string;
    detail?: string;
    /** Shown instead of the percentage (a count, say). */
    text?: string;
  } = $props();

  const resolved = $derived.by(() => {
    if (tone !== "auto") return tone;
    if (value == null) return "muted";
    if (value < 0.25) return "bad";
    if (value < 0.5) return "warn";
    return "good";
  });
  const width = $derived(value == null ? 0 : Math.max(0, Math.min(1, value)) * 100);
</script>

<div class="bar" class:unknown={value == null}>
  <div class="head">
    <span class="label">{label}</span>
    <span class="val num">{value == null ? (empty ?? t("gauge.no_data")) : text || pct(value)}{#if detail}<small>{detail}</small>{/if}</span>
  </div>
  <div class="track {resolved}">
    <div class="fill" style:width="{width}%"></div>
  </div>
</div>

<style>
  .bar {
    display: grid;
    gap: 4px;
  }
  .head {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 8px;
  }
  .val {
    font-weight: 650;
    font-size: 0.92rem;
  }
  .val small {
    margin-left: 6px;
    font-size: 0.75rem;
    color: var(--text-3);
    font-weight: 500;
  }
  .unknown .val {
    color: var(--text-3);
    font-size: 0.74rem;
    font-weight: 500;
  }
  .track {
    height: 7px;
    border-radius: 1px;
    background: var(--bg-2);
    border: 1px solid var(--line);
    overflow: hidden;
    position: relative;
    /* A layer of its own: a level that eases to a new reading is painted again by itself,
       not with the panel around it (spec decision 79). */
    transform: translateZ(0);
  }
  .unknown .track {
    background: repeating-linear-gradient(-45deg, var(--bg-2) 0 6px, var(--panel-2) 6px 12px);
  }
  .fill {
    height: 100%;
    border-radius: inherit;
    transition: width 0.25s linear;
  }
  .good .fill {
    background: linear-gradient(90deg, color-mix(in srgb, var(--good) 70%, var(--bg)), var(--good));
  }
  .warn .fill {
    background: linear-gradient(90deg, color-mix(in srgb, var(--warn) 70%, var(--bg)), var(--warn));
  }
  .bad .fill {
    background: linear-gradient(90deg, color-mix(in srgb, var(--bad) 70%, var(--bg)), var(--bad));
  }
  .accent .fill {
    background: linear-gradient(90deg, color-mix(in srgb, var(--accent) 70%, var(--bg)), var(--accent));
  }
  .muted .fill {
    background: var(--line-2);
  }
</style>
