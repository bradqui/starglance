<script lang="ts">
  // On a phone, under the ship: which of its totals the last change on this mount moved, and by how
  // much (decision 48T.1). The ship's own figures are on the main view.
  import { t } from "../../../lib/lang/lang.svelte";
  import { changedRows, type Totals } from "../../../lib/spacedock";

  let { now, was }: { now: Totals; /** Before that change. */ was: Totals } = $props();
  const rows = $derived(changedRows(now, was));
</script>

<div class="changed" role="status">
  <span class="lead">{t("spacedock.changed.label")}</span>
  {#each rows as r (r.key)}
    <span class="one"><span class="sum">{r.label}</span> <span class="num">{r.value} <span class:good={r.beside > 0} class:bad={r.beside < 0}>({r.diff})</span></span></span>
  {/each}
</div>

<style>
  .changed {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 0 8px;
    padding: 2px 0;
    font-size: 0.68rem;
    line-height: 1.4;
    background: linear-gradient(var(--panel), var(--panel)), var(--bg);
  }
  .lead {
    color: var(--text-3);
  }
  .one {
    white-space: nowrap;
  }
  .sum {
    color: var(--text-2);
  }
  .good {
    color: var(--good);
  }
  .bad {
    color: var(--warn);
  }
</style>
