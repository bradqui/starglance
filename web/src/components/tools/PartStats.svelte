<script lang="ts">
  // What a ship's part does, in figures (decision 372.1): what it's for first, then what it is on
  // the ship, which is opened when asked for.
  import { t } from "../../lib/lang/lang.svelte";
  import { statRows, type PartStats } from "../../lib/partstats";

  let { stats }: { stats: PartStats } = $props();
  const shown = $derived(statRows(stats));
</script>

{#snippet list(rows: ReturnType<typeof statRows>["does"])}
  <dl>
    {#each rows as r (r.key)}<div><dt>{r.label}</dt><dd class="num">{r.value}</dd></div>{/each}
  </dl>
{/snippet}

{#if shown.does.length}
  <section class="stats" aria-label={t("item.stat.does")}>{@render list(shown.does)}</section>
{/if}
{#if shown.ship.length}
  <details class="stats">
    <summary class="label">{t("item.stat.on_ship")}</summary>
    {@render list(shown.ship)}
  </details>
{/if}

<style>
  .stats {
    margin: 0 0 10px;
  }
  summary {
    cursor: pointer;
  }
  summary + dl {
    margin-top: 4px;
  }
  dl {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 210px), 1fr));
    gap: 0 18px;
    margin: 0;
  }
  div {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 10px;
    padding: 4px 0;
    border-bottom: 1px solid var(--line);
    font-size: 0.82rem;
  }
  dt {
    color: var(--text-3);
  }
  dd {
    margin: 0;
    color: var(--text);
    text-align: right;
  }
</style>
