<script lang="ts">
  // The Finder's "Adding to": the open lists, and the one + Add goes to. It's the list
  // Shopping shows, so the two always agree.
  import { loadShopping, shopping, target, workOn } from "../../../lib/shopping.svelte";
  const open = $derived((shopping.state?.lists ?? []).filter((l) => !l.done));
  const to = $derived(target(shopping.state, shopping.list));
</script>

<label class="to">
  <span class="label">Adding to</span>
  {#if open.length}
    <select
      class="set-select"
      value={to?.id}
      onchange={(e) => {
        workOn(e.currentTarget.value);
        void loadShopping().catch(() => {});
      }}
    >
      {#each open as l (l.id)}<option value={l.id}>{l.name} ({l.lines})</option>{/each}
    </select>
  {:else}
    <span class="none">a new list</span>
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
