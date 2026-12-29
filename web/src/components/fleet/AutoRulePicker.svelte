<script lang="ts">
  import { t } from "../../lib/lang/lang.svelte";
  import { AUTO_KINDS } from "../../lib/ops";

  // How an objective gets ticked (decision 49): by hand, or by one of the rules the hub
  // offers, with its value. The planner's objectives and the Command view's new ones.
  let {
    kind = $bindable(""),
    value = $bindable(""),
    label,
    disabled = false,
  }: {
    kind?: string;
    value?: string | number;
    /** What the choice is for, read out: "Objective 2 ticks itself when". */
    label: string;
    disabled?: boolean;
  } = $props();

  const asks = $derived(AUTO_KINDS.find((x) => x.kind === kind)?.value);
</script>

<span class="rule">
  <select class="set-select" data-fit="cut" bind:value={kind} aria-label={label} {disabled}>
    <option value="">{t("ops.auto.by_hand")}</option>
    {#each AUTO_KINDS as a (a.kind)}<option value={a.kind}>{t(`ops.auto.pick.${a.kind}`)}</option>{/each}
  </select>
  {#if asks === "percent"}<input class="set-input num" type="number" min="1" max="100" bind:value placeholder="90" aria-label={t("ops.auto.value.fuel")} {disabled} />{t("unit.percent")}{/if}
  {#if asks === "count"}<input class="set-input num" type="number" min="1" max="999" bind:value placeholder="2" aria-label={t("ops.auto.value.kills")} {disabled} />{/if}
  {#if asks === "text"}<input class="set-input" type="text" maxlength="60" bind:value placeholder={t("ops.auto.value.contract_hint")} aria-label={t("ops.auto.value.contract")} {disabled} />{/if}
</span>

<style>
  /* The settings kit's controls (settings.css). */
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
  input[type="text"] {
    flex: 1 1 160px;
  }
  .num {
    width: 6em;
    flex: none;
  }
</style>
