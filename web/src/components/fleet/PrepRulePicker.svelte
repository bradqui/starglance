<script lang="ts">
  import { t } from "../../lib/lang/lang.svelte";
  import { PREP_RULES } from "../../lib/prep";

  // How a prep item is answered (decision 104): by the person, or by a reading the game
  // gives (the page reads it live; the person answers where the game can't tell).
  let {
    kind = $bindable(""),
    value = $bindable(""),
    label,
  }: {
    kind?: string;
    value?: string | number;
    /** What the choice is for, read out: "Prep 2 is answered". */
    label: string;
  } = $props();

  const rule = $derived(PREP_RULES.find((x) => x.kind === kind));
</script>

<span class="rule">
  <select class="set-select" data-fit="cut" bind:value={kind} aria-label={label}>
    <option value="">{t("ops.auto.by_hand")}</option>
    {#each PREP_RULES as r (r.kind)}<option value={r.kind}>{t(`prep.rule.${r.kind}.pick`)}</option>{/each}
  </select>
  {#if rule}<input class="set-input num" type="number" min="1" max={rule.max} bind:value placeholder={rule.hint} aria-label={t(`prep.rule.${rule.kind}.value`)} />{t(rule.unit)}{/if}
</span>

<style>
  /* The settings kit's controls (settings.css), as AutoRulePicker. */
  .rule {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    min-width: 0;
    font-size: 0.8rem;
    color: var(--text-3);
  }
  .set-select {
    flex: 0 1 auto;
    min-width: 0;
  }
  .num {
    width: 6em;
    flex: none;
  }
</style>
