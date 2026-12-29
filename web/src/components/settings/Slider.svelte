<script lang="ts">
  import { fold } from "../../lib/motion";
  import { fixed, t } from "../../lib/lang/lang.svelte";
  // A number between two ends (settings.css): its label and value over the slider. With
  // `onreset` it may be left to whatever it's usually set to, and says so.
  let {
    label,
    value,
    min,
    max,
    step = 1,
    unit = "",
    set = true,
    onchange,
    onreset,
  }: {
    label: string;
    value: number;
    min: number;
    max: number;
    step?: number;
    unit?: string;
    /** The player set it. */
    set?: boolean;
    onchange: (v: number) => void;
    onreset?: () => void;
  } = $props();
  // The number as it always read (1, 1.5), with the language's own decimal sign.
  const number = $derived(fixed(value, String(value).split(".")[1]?.length ?? 0));
</script>

<div class="set-row range" transition:fold>
  <span class="set-label">{label}</span>
  <span class="is">
    {#if onreset && set}<button type="button" class="back" onclick={onreset} title={t("kit.slider.back")} aria-label={t("kit.slider.back_label", { label })}>↺</button>{/if}
    <b class="num" class:own={set && !!onreset}>{number}{unit}</b>
  </span>
  <input
    class="set-range"
    type="range"
    {min}
    {max}
    {step}
    {value}
    aria-label={label}
    aria-valuetext="{number}{unit}"
    style:--at="{((value - min) / (max - min)) * 100}%"
    oninput={(e) => onchange(Number(e.currentTarget.value))}
  />
</div>

<style>
  .range {
    gap: 2px 10px;
  }
  .set-range {
    grid-column: 1 / -1;
  }
  .is {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    min-height: 22px;
  }
  b {
    font-size: 0.8rem;
    font-weight: 500;
    color: var(--text-3);
  }
  .own {
    color: var(--text);
  }
  .back {
    position: relative;
    width: 24px;
    height: 22px;
    border: 0;
    border-radius: var(--radius-sm);
    background: none;
    color: var(--text-2);
    font: inherit;
    cursor: pointer;
  }
  .back:focus-visible {
    outline: 2px solid var(--accent);
  }
  @media (hover: hover) {
    .back:hover {
      color: var(--accent);
    }
  }
  @media (pointer: coarse) {
    .back {
      width: 44px;
      height: 44px;
      margin: -11px 0;
    }
  }
</style>
