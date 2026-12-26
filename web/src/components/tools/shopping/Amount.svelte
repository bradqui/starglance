<script lang="ts">
  // How many: a number with a button each side. `onchange` once it's a whole number of 1 or
  // more; anything else goes back to what it was.
  import { t } from "../../../lib/lang/lang.svelte";

  let {
    value = $bindable(1),
    label,
    max = 9999,
    disabled = false,
    onchange,
  }: { value: number; label: string; max?: number; disabled?: boolean; onchange?: (n: number) => void } = $props();
  let field: HTMLInputElement;
  function set(n: number) {
    if (Number.isInteger(n) && n >= 1 && n <= max && n !== value) {
      value = n;
      onchange?.(n);
    }
    field.value = String(value);
  }
</script>

<span class="amount" role="group" aria-label={label}>
  <button type="button" class="set-btn small" aria-label={t("req.amount.fewer")} disabled={disabled || value <= 1} onclick={() => set(value - 1)}>−</button>
  <input bind:this={field} class="set-input num" type="number" inputmode="numeric" min="1" {max} step="1" aria-label={label} {disabled} {value} onchange={(e) => set(e.currentTarget.valueAsNumber)} />
  <button type="button" class="set-btn small" aria-label={t("req.amount.more")} disabled={disabled || value >= max} onclick={() => set(value + 1)}>+</button>
</span>

<style>
  .amount {
    display: inline-flex;
    align-items: stretch;
    gap: 4px;
  }
  .amount input {
    width: 4.6em;
    text-align: center;
    appearance: textfield;
    -moz-appearance: textfield;
  }
  .amount input::-webkit-inner-spin-button {
    display: none;
  }
  .amount button {
    min-width: 30px;
    justify-content: center;
  }
</style>
