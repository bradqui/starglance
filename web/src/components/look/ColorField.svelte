<script lang="ts">
  import { t } from "../../lib/lang/lang.svelte";
  import { alphaOf, parseColor, solidOf, withAlpha } from "../../lib/look/color";
  import { fold } from "../../lib/motion";
  import Slider from "../settings/Slider.svelte";

  // One color of a theme: a row with the color on it that opens its picker, its value to type
  // or paste, and how solid it is where it may be see-through.
  let {
    label,
    hint,
    value,
    clear = false,
    set = true,
    open = false,
    onopen,
    onchange,
    onreset,
  }: {
    label: string;
    hint?: string;
    /** As it's shown now: #rrggbb, or #rrggbbaa. */
    value: string;
    /** May be see-through. */
    clear?: boolean;
    /** The player set it; else it's the usual one. */
    set?: boolean;
    open?: boolean;
    onopen: () => void;
    onchange: (hex: string) => void;
    onreset?: () => void;
  } = $props();

  let typed = $state<string | null>(null);
  const wrong = $derived(typed != null && !parseColor(typed));
  function type(v: string) {
    typed = v;
    const c = parseColor(v.startsWith("#") ? v : `#${v}`, !clear);
    if (c) onchange(c);
  }
</script>

<div class="set-row color" transition:fold class:open>
  <button type="button" class="head" aria-expanded={open} onclick={onopen}>
    <i style:--c={value}></i>
    <span class="set-label">{label}</span>
    <span class="is num" class:own={set}>{set || !onreset ? value : t("lookedit.color.usual")}</span>
    <svg viewBox="0 0 12 12" aria-hidden="true"><path d="M4 2l4 4-4 4" /></svg>
  </button>
  {#if open}
    <div class="wrap" transition:fold>
      {#if hint}<p class="set-hint">{hint}</p>{/if}
      <div class="pick">
        <input type="color" aria-label={t("lookedit.color.pick", { label })} value={solidOf(value)} oninput={(e) => onchange(withAlpha(e.currentTarget.value, alphaOf(value)))} />
        <input
          class="set-input num"
          aria-label={t("lookedit.color.hex", { label })}
          aria-invalid={wrong}
          maxlength={9}
          spellcheck="false"
          autocomplete="off"
          value={typed ?? value}
          oninput={(e) => type(e.currentTarget.value.trim())}
          onblur={() => (typed = null)}
        />
        {#if onreset}<button type="button" class="set-btn" disabled={!set} onclick={onreset}>{t("lookedit.color.usual")}</button>{/if}
      </div>
      {#if clear}
        <Slider label={t("lookedit.color.solid")} value={Math.round(alphaOf(value) * 100)} min={0} max={100} unit={t("unit.percent")} onchange={(v) => onchange(withAlpha(value, v / 100))} />
      {/if}
    </div>
  {/if}
</div>

<style>
  .color {
    grid-template-columns: minmax(0, 1fr);
    gap: 0;
    padding: 0;
  }
  .head {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 7px 12px;
    border: 0;
    background: none;
    color: var(--text);
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  /* The color, on a checkerboard where it's see-through. */
  i {
    flex: none;
    width: 34px;
    height: 22px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background:
      linear-gradient(var(--c) 0 0),
      repeating-conic-gradient(var(--text-3) 0 25%, var(--bg) 0 50%) 0 0 / 10px 10px;
  }
  .set-label {
    flex: 1;
    min-width: 0;
  }
  .is {
    font-size: 0.76rem;
    color: var(--text-3);
  }
  .is.own {
    color: var(--text-2);
  }
  svg {
    flex: none;
    width: 12px;
    height: 12px;
    fill: none;
    stroke: var(--text-3);
    stroke-width: 1.8;
    stroke-linecap: round;
    stroke-linejoin: round;
    transition: transform var(--usual);
  }
  .open svg {
    transform: rotate(90deg);
  }
  .wrap .set-hint {
    margin: 0;
    padding: 0 12px 8px;
  }
  .pick {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 0 12px 10px;
  }
  .pick .set-input {
    flex: 1;
    min-width: 0;
  }
  .pick [aria-invalid="true"] {
    border-color: var(--warn);
  }
  input[type="color"] {
    flex: none;
    width: 52px;
    height: 32px;
    padding: 2px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    cursor: pointer;
  }
  .head:focus-visible,
  input[type="color"]:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -1px;
  }
  @media (hover: hover) {
    .head:hover .is {
      color: var(--text);
    }
  }
  @media (pointer: coarse) {
    .head {
      min-height: 44px;
    }
    input[type="color"] {
      width: 64px;
      height: 44px;
    }
  }
</style>
