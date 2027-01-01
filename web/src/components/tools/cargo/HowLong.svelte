<script lang="ts">
  // For how long Received and Gone show something (decision 411.2): one choice for both, kept on
  // the PC. It's only about what's shown.
  import { spanSaid, SPANS } from "../../../lib/cargo";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { t } from "../../../lib/lang/lang.svelte";

  let { days, writes }: { days: number; writes: boolean } = $props();
  let picked = $derived(days);
  async function pick(e: Event & { currentTarget: HTMLSelectElement }) {
    picked = Number(e.currentTarget.value);
    if ((await changeCargo({ action: "show", days: picked })) === undefined) picked = days;
  }
</script>

{#if writes}
  <select class="set-select" aria-label={t("ledger.span.label", { bought: t("ledger.received.title"), gone: t("ledger.where.gone") })} title={t("ledger.span.title", { bought: t("ledger.received.title"), gone: t("ledger.where.gone") })} disabled={cargo.busy} value={picked} onchange={pick}>
    {#each SPANS as d (d)}<option value={d}>{spanSaid(d)}</option>{/each}
  </select>
{:else}
  <span class="note">{spanSaid(days)}</span>
{/if}
