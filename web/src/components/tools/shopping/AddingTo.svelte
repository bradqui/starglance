<script lang="ts">
  // The Market's "Adding to": the open lists, and the one + Add goes to. It's the list
  // Requisitions shows, so the two always agree. Or a new one, named when something goes on it.
  import { t } from "../../../lib/lang/lang.svelte";
  import { addsTo, shopping, workOn } from "../../../lib/shopping.svelte";
  const open = $derived((shopping.part?.lists ?? []).filter((l) => !l.done));
  const to = $derived(addsTo());
  const NEW = "new";
</script>

<label class="to">
  <span class="label">{t("req.adding.to")}</span>
  <select class="set-select" value={to?.id ?? NEW} onchange={(e) => (e.currentTarget.value === NEW ? (shopping.fresh = true) : workOn(e.currentTarget.value))}>
    {#each open as l (l.id)}<option value={l.id}>{l.name} ({l.lines.length})</option>{/each}
    <option value={NEW}>{t("req.adding.new")}</option>
  </select>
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
