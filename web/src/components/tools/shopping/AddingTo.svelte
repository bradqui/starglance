<script lang="ts">
  // The Market's "Adding to": the open lists, and the one + Add goes to. It's the list
  // Requisitions shows, so the two always agree.
  import { t } from "../../../lib/lang/lang.svelte";
  import { shopping, target, workOn } from "../../../lib/shopping.svelte";
  const open = $derived((shopping.part?.lists ?? []).filter((l) => !l.done));
  const to = $derived(target(shopping.part, shopping.list));
</script>

<label class="to">
  <span class="label">{t("req.adding.to")}</span>
  {#if open.length}
    <select
      class="set-select"
      value={to?.id}
      onchange={(e) => workOn(e.currentTarget.value)}
    >
      {#each open as l (l.id)}<option value={l.id}>{l.name} ({l.lines.length})</option>{/each}
    </select>
  {:else}
    <span class="none">{t("req.adding.new")}</span>
  {/if}
</label>

<style>
  .to {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 0.82rem;
    color: var(--text-2);
  }
  select {
    max-width: 14em;
  }
</style>
